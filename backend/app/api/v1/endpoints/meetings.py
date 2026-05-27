"""Meeting management endpoints."""

import uuid
import os
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from sqlalchemy.orm import selectinload
import structlog

from app.db.database import get_db
from app.db.models import (
    Meeting, MeetingStatus, MeetingPlatform,
    TranscriptSegment, MeetingParticipant, Task, BotSchedule
)
from app.schemas import (
    MeetingCreateRequest, MeetingOut, MeetingListItem,
    MeetingUpdateRequest, TranscriptSegmentOut,
    TaskOut, BotScheduleRequest, BotScheduleOut,
    PaginatedResponse
)
from app.api.deps import get_current_user, get_current_org
from app.core.config import settings

router = APIRouter(prefix="/meetings", tags=["meetings"])
logger = structlog.get_logger()


@router.post("", response_model=MeetingOut, status_code=201)
async def create_meeting(
    body: MeetingCreateRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    """Create a meeting and optionally launch the bot immediately."""
    user, org, member = ctx

    audio_path = f"{settings.STORAGE_LOCAL_PATH}/audio/{uuid.uuid4()}.wav"
    os.makedirs(os.path.dirname(audio_path), exist_ok=True)

    meeting = Meeting(
        organization_id=org.id,
        workspace_id=body.workspace_id,
        created_by=user.id,
        title=body.title,
        meeting_url=str(body.meeting_url),
        platform=MeetingPlatform(body.platform),
        status=MeetingStatus.SCHEDULED if body.scheduled_at else MeetingStatus.JOINING,
        scheduled_at=body.scheduled_at,
        audio_file_path=audio_path,
        auto_send_summary=body.auto_send_summary,
    )
    db.add(meeting)
    await db.commit()
    await db.refresh(meeting)

    # Launch bot immediately if no schedule
    if not body.scheduled_at:
        background_tasks.add_task(
            _launch_bot_task,
            str(meeting.id),
            str(body.meeting_url),
            str(org.id),
            audio_path,
        )

    return meeting


async def _launch_bot_task(meeting_id: str, url: str, org_id: str, audio_path: str):
    from app.workers.tasks import launch_meeting_bot
    launch_meeting_bot.delay(meeting_id, url, org_id, audio_path)


@router.get("", response_model=PaginatedResponse)
async def list_meetings(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    workspace_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    offset = (page - 1) * page_size

    conditions = [Meeting.organization_id == org.id]
    if status:
        conditions.append(Meeting.status == status)
    if workspace_id:
        conditions.append(Meeting.workspace_id == workspace_id)
    if search:
        conditions.append(Meeting.title.ilike(f"%{search}%"))

    # Count total
    count_q = select(func.count()).select_from(Meeting).where(and_(*conditions))
    total = (await db.execute(count_q)).scalar()

    # Fetch with participant count
    q = (
        select(Meeting)
        .where(and_(*conditions))
        .options(selectinload(Meeting.participants))
        .order_by(desc(Meeting.created_at))
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(q)
    meetings = result.scalars().all()

    items = []
    for m in meetings:
        item = MeetingListItem.model_validate(m)
        item.participant_count = len(m.participants)
        items.append(item)

    return PaginatedResponse(
        items=[i.model_dump() for i in items],
        total=total,
        page=page,
        page_size=page_size,
        has_more=(offset + page_size) < total,
    )


@router.get("/{meeting_id}", response_model=MeetingOut)
async def get_meeting(
    meeting_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.organization_id == org.id,
        )
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@router.patch("/{meeting_id}", response_model=MeetingOut)
async def update_meeting(
    meeting_id: uuid.UUID,
    body: MeetingUpdateRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.organization_id == org.id)
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    if body.title is not None:
        meeting.title = body.title
    if body.workspace_id is not None:
        meeting.workspace_id = body.workspace_id
    if body.is_private is not None:
        meeting.is_private = body.is_private

    await db.commit()
    await db.refresh(meeting)
    return meeting


@router.delete("/{meeting_id}", status_code=204)
async def delete_meeting(
    meeting_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.organization_id == org.id)
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Clean up audio file
    if meeting.audio_file_path and os.path.exists(meeting.audio_file_path):
        try:
            os.remove(meeting.audio_file_path)
        except Exception:
            pass

    await db.delete(meeting)
    await db.commit()


@router.get("/{meeting_id}/transcript", response_model=List[TranscriptSegmentOut])
async def get_transcript(
    meeting_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    # Verify meeting belongs to org
    meeting_result = await db.execute(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.organization_id == org.id)
    )
    if not meeting_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Meeting not found")

    result = await db.execute(
        select(TranscriptSegment)
        .where(TranscriptSegment.meeting_id == meeting_id)
        .order_by(TranscriptSegment.start_time)
    )
    return result.scalars().all()


@router.get("/{meeting_id}/tasks", response_model=List[TaskOut])
async def get_meeting_tasks(
    meeting_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(Task).where(
            Task.meeting_id == meeting_id,
            Task.organization_id == org.id,
        )
    )
    return result.scalars().all()


@router.post("/{meeting_id}/reprocess", status_code=202)
async def reprocess_meeting(
    meeting_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    """Rerun AI analysis on a completed meeting."""
    user, org, member = ctx
    result = await db.execute(
        select(Meeting).where(Meeting.id == meeting_id, Meeting.organization_id == org.id)
    )
    meeting = result.scalar_one_or_none()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    meeting.status = MeetingStatus.PROCESSING
    await db.commit()

    background_tasks.add_task(
        _reprocess_task, str(meeting_id), str(org.id)
    )
    return {"message": "Reprocessing started"}


async def _reprocess_task(meeting_id: str, org_id: str):
    from app.workers.tasks import process_meeting_complete
    process_meeting_complete.delay(meeting_id, org_id)


@router.post("/{meeting_id}/participants/sync")
async def sync_participants(
    meeting_id: uuid.UUID,
    participants: List[dict],
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    """Update participant list from bot."""
    user, org, member = ctx
    for p in participants:
        participant = MeetingParticipant(
            meeting_id=meeting_id,
            display_name=p.get("name", "Unknown"),
            email=p.get("email"),
        )
        db.add(participant)
    await db.commit()
    return {"synced": len(participants)}


# ─── Bot Scheduling ───────────────────────────────────────────────────────────

@router.post("/schedule", response_model=BotScheduleOut, status_code=201)
async def schedule_bot(
    body: BotScheduleRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    schedule = BotSchedule(
        organization_id=org.id,
        owner_id=user.id,
        meeting_url=str(body.meeting_url),
        scheduled_at=body.scheduled_at,
        title=body.title,
        workspace_id=body.workspace_id,
    )
    db.add(schedule)
    await db.commit()
    await db.refresh(schedule)
    return schedule


@router.get("/schedule/list", response_model=List[BotScheduleOut])
async def list_scheduled_bots(
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(BotSchedule)
        .where(
            BotSchedule.organization_id == org.id,
            BotSchedule.status == "scheduled",
        )
        .order_by(BotSchedule.scheduled_at)
    )
    return result.scalars().all()
