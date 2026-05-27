"""Computes and stores period analytics snapshots for an organization."""

from datetime import datetime, timedelta
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.db.models import Meeting, MeetingStatus, MeetingAnalytics, Task

logger = structlog.get_logger()


async def compute_org_analytics(db: AsyncSession, org_id: str, period_type: str = "daily"):
    """Compute and upsert analytics for an org."""
    import uuid

    now = datetime.utcnow()
    if period_type == "daily":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
    elif period_type == "weekly":
        start = now - timedelta(days=now.weekday())
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(weeks=1)
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = (start + timedelta(days=32)).replace(day=1)

    conditions = [
        Meeting.organization_id == uuid.UUID(org_id),
        Meeting.status == MeetingStatus.COMPLETED,
        Meeting.started_at >= start,
        Meeting.started_at < end,
    ]

    agg = await db.execute(
        select(
            func.count(Meeting.id).label("total"),
            func.coalesce(func.sum(Meeting.duration_seconds), 0).label("total_secs"),
            func.coalesce(func.avg(Meeting.effectiveness_score), 0).label("avg_eff"),
            func.coalesce(func.avg(Meeting.engagement_score), 0).label("avg_eng"),
        ).where(and_(*conditions))
    )
    row = agg.first()

    # Meeting type breakdown
    type_q = await db.execute(
        select(Meeting.meeting_type, func.count(Meeting.id))
        .where(and_(*conditions))
        .group_by(Meeting.meeting_type)
    )
    type_breakdown = {t: c for t, c in type_q.all()}

    # Action items count
    ai_count = (await db.execute(
        select(func.count(Task.id)).where(
            Task.organization_id == uuid.UUID(org_id),
            Task.created_at >= start,
            Task.created_at < end,
        )
    )).scalar()

    record = MeetingAnalytics(
        organization_id=uuid.UUID(org_id),
        period_start=start,
        period_end=end,
        period_type=period_type,
        total_meetings=row.total or 0,
        total_duration_minutes=int((row.total_secs or 0) / 60),
        avg_meeting_duration=float(row.total_secs or 0) / max(row.total or 1, 1) / 60,
        avg_effectiveness_score=float(row.avg_eff or 0),
        total_action_items=ai_count or 0,
        meeting_type_breakdown=type_breakdown,
    )
    db.add(record)
    await db.commit()
    logger.info("Analytics computed", org_id=org_id, period=period_type, meetings=row.total)
