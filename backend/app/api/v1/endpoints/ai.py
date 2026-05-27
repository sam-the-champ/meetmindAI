"""AI chat, semantic search, and analytics endpoints."""

import uuid
from typing import List, Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
import structlog

from app.db.database import get_db
from app.db.models import (
    Meeting, MeetingStatus, ChatConversation, ChatMessage,
    Task, TaskStatus, KnowledgeChunk
)
from app.schemas import (
    ChatMessageRequest, ChatMessageOut, ConversationOut,
    SearchRequest, SearchResultItem, AnalyticsOverview,
    TaskOut, TaskCreateRequest, TaskUpdateRequest
)
from app.api.deps import get_current_user, get_current_org
from app.services.ai.intelligence import ai_service
from app.services.ai.vector_search import vector_search_service

router = APIRouter(tags=["ai"])
logger = structlog.get_logger()


# ─── Chat ─────────────────────────────────────────────────────────────────────

@router.post("/chat/send")
async def send_chat_message(
    body: ChatMessageRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    """Send a message to the AI and get a streaming response."""
    user, org, member = ctx

    # Check Pro tier for AI chat
    from app.services.billing.stripe_service import billing_service
    allowed, reason = billing_service.check_quota(org, "ai_chat")
    if not allowed:
        raise HTTPException(status_code=402, detail=reason)

    # Get or create conversation
    conversation = None
    if body.conversation_id:
        result = await db.execute(
            select(ChatConversation).where(
                ChatConversation.id == body.conversation_id,
                ChatConversation.user_id == user.id,
            )
        )
        conversation = result.scalar_one_or_none()

    if not conversation:
        conversation = ChatConversation(
            organization_id=org.id,
            user_id=user.id,
            title=body.message[:50],
            context_type=body.context_type,
            meeting_id=body.meeting_id,
        )
        db.add(conversation)
        await db.flush()

    # Load conversation history
    history_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at)
        .limit(20)
    )
    history = [
        {"role": msg.role, "content": msg.content}
        for msg in history_result.scalars().all()
    ]

    # Semantic search for context
    retrieved_context = []
    if len(body.message) > 5:
        scope_meeting_id = str(body.meeting_id) if body.meeting_id else None
        retrieved_context = await vector_search_service.semantic_search(
            db=db,
            query=body.message,
            organization_id=str(org.id),
            limit=8,
            meeting_id=scope_meeting_id,
        )

    # Save user message
    user_msg = ChatMessage(
        conversation_id=conversation.id,
        meeting_id=body.meeting_id,
        role="user",
        content=body.message,
    )
    db.add(user_msg)
    await db.commit()

    # Stream AI response
    full_response = []

    async def generate():
        async for chunk in ai_service.chat_with_meetings(
            user_message=body.message,
            conversation_history=history,
            retrieved_context=retrieved_context,
        ):
            full_response.append(chunk)
            yield f"data: {chunk}\n\n"

        # Save assistant response
        complete = "".join(full_response)
        sources = [
            {
                "meeting_id": r.get("meeting_id"),
                "meeting_title": r.get("meeting_title"),
                "content_preview": r.get("content", "")[:150],
                "similarity": r.get("similarity"),
            }
            for r in retrieved_context[:5]
        ]
        assistant_msg = ChatMessage(
            conversation_id=conversation.id,
            meeting_id=body.meeting_id,
            role="assistant",
            content=complete,
            sources=sources,
        )
        db.add(assistant_msg)
        # Update conversation title
        if not conversation.title or conversation.title == body.message[:50]:
            conversation.title = body.message[:60]
        await db.commit()

        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/chat/conversations", response_model=List[ConversationOut])
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(ChatConversation)
        .where(
            ChatConversation.organization_id == org.id,
            ChatConversation.user_id == user.id,
        )
        .order_by(desc(ChatConversation.updated_at))
        .limit(50)
    )
    convos = result.scalars().all()
    out = []
    for c in convos:
        count_r = await db.execute(
            select(func.count()).where(ChatMessage.conversation_id == c.id)
        )
        item = ConversationOut.model_validate(c)
        item.message_count = count_r.scalar()
        out.append(item)
    return out


@router.get("/chat/conversations/{conversation_id}/messages", response_model=List[ChatMessageOut])
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(ChatMessage)
        .join(ChatConversation)
        .where(
            ChatMessage.conversation_id == conversation_id,
            ChatConversation.user_id == user.id,
        )
        .order_by(ChatMessage.created_at)
    )
    return result.scalars().all()


@router.delete("/chat/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(ChatConversation).where(
            ChatConversation.id == conversation_id,
            ChatConversation.user_id == user.id,
        )
    )
    convo = result.scalar_one_or_none()
    if convo:
        await db.delete(convo)
        await db.commit()


# ─── Search ───────────────────────────────────────────────────────────────────

@router.post("/search", response_model=List[SearchResultItem])
async def semantic_search(
    body: SearchRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    results = await vector_search_service.semantic_search(
        db=db,
        query=body.query,
        organization_id=str(org.id),
        limit=body.limit,
        meeting_id=str(body.meeting_id) if body.meeting_id else None,
        source_types=body.source_types,
    )
    return [SearchResultItem(**r) for r in results]


@router.get("/search/transcripts")
async def search_transcripts(
    q: str = Query(..., min_length=2),
    meeting_id: Optional[uuid.UUID] = None,
    limit: int = Query(20, le=50),
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    results = await vector_search_service.search_transcripts(
        db=db,
        query=q,
        organization_id=str(org.id),
        meeting_id=str(meeting_id) if meeting_id else None,
        limit=limit,
    )
    return results


@router.get("/meetings/{meeting_id}/similar")
async def get_similar_meetings(
    meeting_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    return await vector_search_service.find_similar_meetings(
        db=db,
        meeting_id=str(meeting_id),
        organization_id=str(org.id),
    )


# ─── Analytics ────────────────────────────────────────────────────────────────

@router.get("/analytics/overview", response_model=AnalyticsOverview)
async def get_analytics_overview(
    days: int = Query(30, ge=7, le=365),
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    since = datetime.utcnow() - timedelta(days=days)

    conditions = [
        Meeting.organization_id == org.id,
        Meeting.status == MeetingStatus.COMPLETED,
        Meeting.created_at >= since,
    ]

    # Aggregates
    agg = await db.execute(
        select(
            func.count(Meeting.id).label("total"),
            func.coalesce(func.sum(Meeting.duration_seconds), 0).label("total_secs"),
            func.coalesce(func.avg(Meeting.effectiveness_score), 0).label("avg_eff"),
            func.coalesce(func.avg(Meeting.engagement_score), 0).label("avg_eng"),
        ).where(and_(*conditions))
    )
    row = agg.first()

    # Week count
    week_ago = datetime.utcnow() - timedelta(days=7)
    week_count = (await db.execute(
        select(func.count(Meeting.id)).where(
            Meeting.organization_id == org.id,
            Meeting.status == MeetingStatus.COMPLETED,
            Meeting.created_at >= week_ago,
        )
    )).scalar()

    # Top topics (flatten arrays)
    meetings_with_topics = await db.execute(
        select(Meeting.key_topics).where(and_(*conditions)).limit(50)
    )
    all_topics: dict = {}
    for (topics,) in meetings_with_topics:
        for t in (topics or []):
            all_topics[t] = all_topics.get(t, 0) + 1
    top_topics = sorted(all_topics, key=all_topics.get, reverse=True)[:10]

    # Meeting type breakdown
    type_result = await db.execute(
        select(Meeting.meeting_type, func.count(Meeting.id))
        .where(and_(*conditions))
        .group_by(Meeting.meeting_type)
    )
    type_breakdown = {t: c for t, c in type_result.all()}

    # Count action items across meetings
    ai_count = await db.execute(
        select(func.count(Task.id)).where(
            Task.organization_id == org.id,
            Task.created_at >= since,
        )
    )

    from app.services.billing.stripe_service import billing_service
    features = billing_service.get_tier_features(org.subscription_tier)
    minutes_limit = features["meeting_minutes"]

    return AnalyticsOverview(
        total_meetings=row.total or 0,
        total_minutes=int((row.total_secs or 0) / 60),
        avg_effectiveness=round(float(row.avg_eff or 0), 2),
        avg_engagement=round(float(row.avg_eng or 0), 2),
        total_action_items=ai_count.scalar() or 0,
        total_decisions=0,
        meetings_this_week=week_count or 0,
        minutes_used=int(org.meeting_minutes_used / 60),
        minutes_limit=minutes_limit,
        top_topics=top_topics,
        meeting_type_breakdown=type_breakdown,
    )


@router.get("/analytics/recurring-issues")
async def get_recurring_issues(
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    since = datetime.utcnow() - timedelta(days=90)

    result = await db.execute(
        select(Meeting).where(
            Meeting.organization_id == org.id,
            Meeting.status == MeetingStatus.COMPLETED,
            Meeting.created_at >= since,
        ).order_by(desc(Meeting.created_at)).limit(30)
    )
    meetings = result.scalars().all()

    meetings_data = [
        {
            "title": m.title,
            "date": m.started_at.isoformat() if m.started_at else "",
            "blockers": m.blockers or [],
            "key_topics": m.key_topics or [],
        }
        for m in meetings
    ]
    return await ai_service.detect_recurring_issues(meetings_data)


@router.get("/analytics/timeline")
async def get_meetings_timeline(
    days: int = Query(30, ge=7, le=365),
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    """Daily meeting count and minutes for charting."""
    user, org, member = ctx
    since = datetime.utcnow() - timedelta(days=days)

    result = await db.execute(
        select(
            func.date(Meeting.started_at).label("day"),
            func.count(Meeting.id).label("count"),
            func.coalesce(func.sum(Meeting.duration_seconds), 0).label("total_secs"),
            func.coalesce(func.avg(Meeting.effectiveness_score), 0).label("avg_eff"),
        )
        .where(
            Meeting.organization_id == org.id,
            Meeting.status == MeetingStatus.COMPLETED,
            Meeting.started_at >= since,
        )
        .group_by(func.date(Meeting.started_at))
        .order_by(func.date(Meeting.started_at))
    )
    rows = result.all()
    return [
        {
            "date": str(r.day),
            "meetings": r.count,
            "minutes": int(r.total_secs / 60),
            "effectiveness": round(float(r.avg_eff), 2),
        }
        for r in rows
    ]


@router.post("/reports/generate")
async def generate_report(
    report_type: str = "weekly",
    days: int = 7,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    since = datetime.utcnow() - timedelta(days=days)

    result = await db.execute(
        select(Meeting).where(
            Meeting.organization_id == org.id,
            Meeting.status == MeetingStatus.COMPLETED,
            Meeting.created_at >= since,
        ).order_by(desc(Meeting.started_at)).limit(30)
    )
    meetings = result.scalars().all()

    meetings_data = [
        {
            "title": m.title,
            "date": m.started_at.isoformat() if m.started_at else "",
            "participants": [],
            "short_summary": m.short_summary,
            "action_items": m.action_items or [],
            "decisions": m.decisions or [],
            "key_topics": m.key_topics or [],
            "duration_minutes": m.duration_seconds // 60 if m.duration_seconds else 0,
            "effectiveness_score": m.effectiveness_score,
        }
        for m in meetings
    ]

    report = await ai_service.generate_meeting_report(
        meetings=meetings_data,
        report_type=report_type,
        date_range=f"Last {days} days",
    )
    return {"report": report, "meeting_count": len(meetings)}


# ─── Tasks ────────────────────────────────────────────────────────────────────

@router.get("/tasks", response_model=List[TaskOut])
async def list_tasks(
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    conditions = [Task.organization_id == org.id]
    if status:
        conditions.append(Task.status == status)

    result = await db.execute(
        select(Task).where(and_(*conditions)).order_by(desc(Task.created_at))
    )
    return result.scalars().all()


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def create_task(
    body: TaskCreateRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    task = Task(
        organization_id=org.id,
        created_by=user.id,
        meeting_id=body.meeting_id,
        title=body.title,
        description=body.description,
        priority=body.priority,
        due_date=body.due_date,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: uuid.UUID,
    body: TaskUpdateRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(Task).where(Task.id == task_id, Task.organization_id == org.id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(task, field, value)

    await db.commit()
    await db.refresh(task)
    return task
