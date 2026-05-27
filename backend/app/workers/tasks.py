"""
MeetMind Celery Workers
All background tasks for:
- Meeting processing pipeline
- AI analysis
- Automation execution
- Notification delivery
- Analytics computation
"""

import asyncio
import os
import uuid
from datetime import datetime, timedelta
from typing import Optional

import structlog
from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

logger = structlog.get_logger()

# ─── Celery App Configuration ─────────────────────────────────────────────────
celery_app = Celery(
    "meetmind",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.workers.tasks.*transcribe*": {"queue": "transcription"},
        "app.workers.tasks.*analyze*": {"queue": "ai"},
        "app.workers.tasks.*bot*": {"queue": "ai"},
        "app.workers.tasks.*notify*": {"queue": "notifications"},
        "app.workers.tasks.*automate*": {"queue": "automation"},
        "app.workers.tasks.*embed*": {"queue": "ai"},
    },
    beat_schedule={
        # Check for scheduled bot sessions every minute
        "check-scheduled-bots": {
            "task": "app.workers.tasks.check_and_launch_scheduled_bots",
            "schedule": 60.0,
        },
        # Compute daily analytics
        "compute-daily-analytics": {
            "task": "app.workers.tasks.compute_daily_analytics",
            "schedule": crontab(hour=0, minute=30),
        },
        # Cleanup old audio files
        "cleanup-audio-files": {
            "task": "app.workers.tasks.cleanup_old_audio_files",
            "schedule": crontab(hour=3, minute=0),
        },
        # Reset monthly usage quotas
        "reset-monthly-quotas": {
            "task": "app.workers.tasks.reset_monthly_quotas",
            "schedule": crontab(day_of_month=1, hour=0, minute=0),
        },
    },
)


def run_async(coro):
    """Run async coroutine in sync celery task."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ─── Meeting Processing Pipeline ─────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="app.workers.tasks.process_meeting_complete",
    max_retries=3,
    default_retry_delay=60,
    queue="ai",
)
def process_meeting_complete(self, meeting_id: str, organization_id: str):
    """
    Main meeting processing pipeline after bot leaves.
    Steps:
    1. Transcribe audio file
    2. AI analysis
    3. Generate embeddings
    4. Save to database
    5. Trigger automations
    6. Send notifications
    """
    logger.info("Starting meeting processing pipeline", meeting_id=meeting_id)

    async def _run():
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
        from app.db.models import Meeting, TranscriptSegment, MeetingParticipant, Task
        from app.services.ai.transcription import transcription_service
        from app.services.ai.intelligence import ai_service
        from app.services.ai.vector_search import vector_search_service
        from app.core.redis_client import publish_event
        from sqlalchemy import select
        import uuid as uuid_lib

        engine = create_async_engine(settings.DATABASE_URL)
        SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with SessionLocal() as db:
            # 1. Load meeting
            result = await db.execute(
                select(Meeting).where(Meeting.id == uuid_lib.UUID(meeting_id))
            )
            meeting = result.scalar_one_or_none()
            if not meeting:
                logger.error("Meeting not found", meeting_id=meeting_id)
                return

            # Update status
            meeting.status = "processing"
            await db.commit()

            # 2. Transcribe audio
            segments = []
            if meeting.audio_file_path and os.path.exists(meeting.audio_file_path):
                try:
                    raw_segments = await transcription_service.transcribe_file(
                        meeting.audio_file_path,
                        language="en",
                    )

                    # Save transcript segments
                    for idx, seg in enumerate(raw_segments):
                        db_seg = TranscriptSegment(
                            meeting_id=meeting.id,
                            speaker_label=seg.speaker,
                            speaker_name=seg.speaker,
                            text=seg.text,
                            start_time=seg.start,
                            end_time=seg.end,
                            confidence=seg.confidence,
                            is_final=True,
                            segment_index=idx,
                        )
                        db.add(db_seg)
                        segments.append(db_seg)

                    await db.commit()
                    logger.info("Transcription saved", segment_count=len(segments))
                except Exception as e:
                    logger.error("Transcription failed", error=str(e))

            # 3. AI Analysis
            if segments:
                full_transcript = "\n".join(
                    f"[{s.speaker_label}] {s.text}" for s in segments
                )

                # Get participant names
                participants_result = await db.execute(
                    select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)
                )
                participants = participants_result.scalars().all()
                participant_names = [p.display_name for p in participants]

                duration_minutes = 0
                if meeting.started_at and meeting.ended_at:
                    duration_minutes = int(
                        (meeting.ended_at - meeting.started_at).total_seconds() / 60
                    )

                try:
                    analysis = await ai_service.analyze_meeting(
                        transcript=full_transcript,
                        participant_names=participant_names,
                        duration_minutes=duration_minutes,
                        meeting_title=meeting.title,
                    )

                    # Save analysis to meeting
                    meeting.title = meeting.title or analysis.title
                    meeting.summary = analysis.summary
                    meeting.short_summary = analysis.short_summary
                    meeting.meeting_type = analysis.meeting_type
                    meeting.key_topics = analysis.key_topics
                    meeting.action_items = analysis.action_items
                    meeting.decisions = analysis.decisions
                    meeting.blockers = analysis.blockers
                    meeting.deadlines = analysis.deadlines
                    meeting.sentiment_score = analysis.sentiment_score
                    meeting.engagement_score = analysis.engagement_score
                    meeting.effectiveness_score = analysis.effectiveness_score
                    meeting.speaker_stats = analysis.speaker_insights
                    meeting.ai_metadata = {"coaching_tips": analysis.coaching_tips}

                    # Create Task records for action items
                    for action in analysis.action_items:
                        task = Task(
                            organization_id=meeting.organization_id,
                            meeting_id=meeting.id,
                            created_by=meeting.created_by,
                            title=action.get("title", ""),
                            description=action.get("context", ""),
                            priority=action.get("priority", "medium"),
                            ai_generated=True,
                            context_quote=action.get("context"),
                        )
                        db.add(task)

                    await db.commit()
                    logger.info("AI analysis saved")

                    # 4. Generate and store embeddings
                    await vector_search_service.index_meeting(
                        db=db,
                        meeting_id=meeting_id,
                        organization_id=organization_id,
                        segments=segments,
                        analysis=analysis,
                    )

                except Exception as e:
                    logger.error("AI analysis failed", error=str(e))

            # 5. Mark complete
            meeting.status = "completed"
            meeting.processing_completed_at = datetime.utcnow()
            await db.commit()

            # 6. Publish completion event
            await publish_event(f"org:events:{organization_id}", {
                "type": "meeting_processed",
                "meeting_id": meeting_id,
                "status": "completed",
                "title": meeting.title,
                "timestamp": datetime.utcnow().isoformat(),
            })

            # 7. Trigger post-meeting automations
            run_automations.delay(meeting_id, organization_id)

        await engine.dispose()
        logger.info("Meeting processing complete", meeting_id=meeting_id)

    try:
        run_async(_run())
    except Exception as exc:
        logger.error("Processing pipeline failed", meeting_id=meeting_id, error=str(exc))
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.workers.tasks.launch_meeting_bot",
    queue="ai",
)
def launch_meeting_bot(
    meeting_id: str,
    meeting_url: str,
    organization_id: str,
    audio_output_path: str,
):
    """Launch the Playwright bot for a meeting."""
    logger.info("Launching meeting bot", meeting_id=meeting_id)

    async def _run():
        from app.services.meeting.bot import GoogleMeetBot

        bot = GoogleMeetBot(
            meeting_id=meeting_id,
            meeting_url=meeting_url,
            organization_id=organization_id,
            audio_output_path=audio_output_path,
        )
        await bot.start()

        # After bot finishes, queue processing
        process_meeting_complete.delay(meeting_id, organization_id)

    run_async(_run())


@celery_app.task(
    name="app.workers.tasks.run_automations",
    queue="automation",
)
def run_automations(meeting_id: str, organization_id: str):
    """Execute all automation rules for a completed meeting."""
    logger.info("Running automations", meeting_id=meeting_id)

    async def _run():
        from app.services.automation.runner import AutomationRunner
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

        engine = create_async_engine(settings.DATABASE_URL)
        SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with SessionLocal() as db:
            runner = AutomationRunner(db)
            await runner.execute_for_meeting(meeting_id, organization_id)

        await engine.dispose()

    run_async(_run())


@celery_app.task(
    name="app.workers.tasks.send_meeting_summary_email",
    queue="notifications",
)
def send_meeting_summary_email(meeting_id: str, recipient_emails: list):
    """Send meeting summary email to participants."""
    logger.info("Sending summary email", meeting_id=meeting_id, recipients=len(recipient_emails))

    async def _run():
        from app.services.automation.email_service import email_service
        await email_service.send_meeting_summary(meeting_id, recipient_emails)

    run_async(_run())


@celery_app.task(
    name="app.workers.tasks.check_and_launch_scheduled_bots",
    queue="ai",
)
def check_and_launch_scheduled_bots():
    """Check for meetings scheduled in the next 5 minutes and launch bots."""
    async def _run():
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
        from sqlalchemy import select, and_
        from app.db.models import BotSchedule
        import uuid as uuid_lib

        engine = create_async_engine(settings.DATABASE_URL)
        SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        now = datetime.utcnow()
        launch_window = now + timedelta(minutes=5)

        async with SessionLocal() as db:
            result = await db.execute(
                select(BotSchedule).where(
                    and_(
                        BotSchedule.status == "scheduled",
                        BotSchedule.scheduled_at <= launch_window,
                        BotSchedule.scheduled_at >= now,
                    )
                )
            )
            schedules = result.scalars().all()

            for schedule in schedules:
                audio_path = f"{settings.STORAGE_LOCAL_PATH}/audio/{schedule.id}.wav"

                # Create meeting record
                from app.db.models import Meeting
                from app.db.models import MeetingStatus, MeetingPlatform

                meeting = Meeting(
                    id=uuid_lib.uuid4(),
                    organization_id=schedule.organization_id,
                    workspace_id=schedule.workspace_id,
                    created_by=schedule.owner_id,
                    title=schedule.title,
                    meeting_url=schedule.meeting_url,
                    platform=MeetingPlatform.GOOGLE_MEET,
                    status=MeetingStatus.JOINING,
                    scheduled_at=schedule.scheduled_at,
                    audio_file_path=audio_path,
                )
                db.add(meeting)
                schedule.status = "launched"
                await db.commit()

                # Launch bot
                launch_meeting_bot.delay(
                    str(meeting.id),
                    schedule.meeting_url,
                    str(schedule.organization_id),
                    audio_path,
                )
                logger.info("Launched scheduled bot", meeting_id=str(meeting.id))

        await engine.dispose()

    run_async(_run())


@celery_app.task(
    name="app.workers.tasks.compute_daily_analytics",
    queue="automation",
)
def compute_daily_analytics():
    """Compute daily analytics snapshots for all organizations."""
    async def _run():
        from app.services.meeting.analytics_service import compute_org_analytics
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
        from sqlalchemy import select
        from app.db.models import Organization

        engine = create_async_engine(settings.DATABASE_URL)
        SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with SessionLocal() as db:
            result = await db.execute(select(Organization).where(Organization.is_active == True))
            orgs = result.scalars().all()
            for org in orgs:
                await compute_org_analytics(db, str(org.id), period_type="daily")

        await engine.dispose()

    run_async(_run())


@celery_app.task(
    name="app.workers.tasks.cleanup_old_audio_files",
    queue="automation",
)
def cleanup_old_audio_files():
    """Delete audio files older than 30 days to save storage."""
    import glob
    cutoff = datetime.utcnow() - timedelta(days=30)
    audio_dir = f"{settings.STORAGE_LOCAL_PATH}/audio"

    if not os.path.exists(audio_dir):
        return

    for audio_file in glob.glob(f"{audio_dir}/*.wav"):
        try:
            file_mtime = datetime.fromtimestamp(os.path.getmtime(audio_file))
            if file_mtime < cutoff:
                os.remove(audio_file)
                logger.info("Deleted old audio file", path=audio_file)
        except Exception as e:
            logger.error("Failed to delete audio file", path=audio_file, error=str(e))


@celery_app.task(
    name="app.workers.tasks.reset_monthly_quotas",
    queue="automation",
)
def reset_monthly_quotas():
    """Reset monthly meeting minute usage for all organizations."""
    async def _run():
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
        from sqlalchemy import select, update
        from app.db.models import Organization

        engine = create_async_engine(settings.DATABASE_URL)
        SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with SessionLocal() as db:
            await db.execute(
                update(Organization).values(
                    meeting_minutes_used=0,
                    meeting_minutes_reset_at=datetime.utcnow(),
                )
            )
            await db.commit()
            logger.info("Monthly quotas reset")

        await engine.dispose()

    run_async(_run())
