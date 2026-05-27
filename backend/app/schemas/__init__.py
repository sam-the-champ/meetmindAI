"""MeetMind API Schemas - All Pydantic models for request/response."""

from __future__ import annotations
from typing import Any, Dict, List, Optional
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, field_validator, model_validator
import re


# ─── Auth ─────────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    org_name: str

    @field_validator("password")
    @classmethod
    def password_strength(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class RefreshRequest(BaseModel):
    refresh_token: str

class GoogleOAuthRequest(BaseModel):
    code: str
    state: Optional[str] = None


# ─── User ─────────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: Optional[str]
    avatar_url: Optional[str]
    timezone: str
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True

class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    timezone: Optional[str] = None
    language: Optional[str] = None
    notification_settings: Optional[Dict[str, Any]] = None
    preferences: Optional[Dict[str, Any]] = None


# ─── Organization ─────────────────────────────────────────────────────────────

class OrgOut(BaseModel):
    id: UUID
    name: str
    slug: str
    domain: Optional[str]
    logo_url: Optional[str]
    subscription_tier: str
    subscription_status: str
    meeting_minutes_used: int
    created_at: datetime

    class Config:
        from_attributes = True

class OrgUpdateRequest(BaseModel):
    name: Optional[str] = None
    domain: Optional[str] = None

class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: str = "member"


# ─── Meeting ──────────────────────────────────────────────────────────────────

class MeetingCreateRequest(BaseModel):
    meeting_url: str
    title: Optional[str] = None
    workspace_id: Optional[UUID] = None
    scheduled_at: Optional[datetime] = None
    platform: str = "google_meet"
    auto_send_summary: bool = True

    @field_validator("meeting_url")
    @classmethod
    def validate_meet_url(cls, v):
        patterns = [
            r"https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}",
            r"https://zoom\.us/j/\d+",
            r"https://teams\.microsoft\.com/",
        ]
        if not any(re.match(p, v) for p in patterns):
            # Allow any URL in dev mode
            if not v.startswith("http"):
                raise ValueError("Invalid meeting URL")
        return v

class MeetingOut(BaseModel):
    id: UUID
    title: Optional[str]
    platform: str
    meeting_url: str
    status: str
    meeting_type: str
    scheduled_at: Optional[datetime]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    duration_seconds: Optional[int]
    short_summary: Optional[str]
    summary: Optional[str]
    key_topics: Optional[List[str]]
    action_items: Optional[List[Dict]]
    decisions: Optional[List[Dict]]
    blockers: Optional[List[Dict]]
    sentiment_score: Optional[float]
    engagement_score: Optional[float]
    effectiveness_score: Optional[float]
    speaker_stats: Optional[Dict]
    is_private: bool
    created_at: datetime

    class Config:
        from_attributes = True

class MeetingListItem(BaseModel):
    id: UUID
    title: Optional[str]
    platform: str
    status: str
    meeting_type: str
    started_at: Optional[datetime]
    duration_seconds: Optional[int]
    short_summary: Optional[str]
    key_topics: Optional[List[str]]
    effectiveness_score: Optional[float]
    participant_count: Optional[int] = 0
    created_at: datetime

    class Config:
        from_attributes = True

class MeetingUpdateRequest(BaseModel):
    title: Optional[str] = None
    workspace_id: Optional[UUID] = None
    is_private: Optional[bool] = None


# ─── Transcript ───────────────────────────────────────────────────────────────

class TranscriptSegmentOut(BaseModel):
    id: UUID
    speaker_label: Optional[str]
    speaker_name: Optional[str]
    text: str
    start_time: float
    end_time: float
    confidence: Optional[float]
    segment_index: int

    class Config:
        from_attributes = True


# ─── Task ─────────────────────────────────────────────────────────────────────

class TaskOut(BaseModel):
    id: UUID
    title: str
    description: Optional[str]
    status: str
    priority: str
    due_date: Optional[datetime]
    ai_generated: bool
    context_quote: Optional[str]
    jira_issue_url: Optional[str]
    github_issue_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

class TaskCreateRequest(BaseModel):
    title: str
    description: Optional[str] = None
    priority: str = "medium"
    due_date: Optional[datetime] = None
    meeting_id: Optional[UUID] = None

class TaskUpdateRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    due_date: Optional[datetime] = None
    assigned_to: Optional[UUID] = None


# ─── Chat ─────────────────────────────────────────────────────────────────────

class ChatMessageRequest(BaseModel):
    message: str
    conversation_id: Optional[UUID] = None
    meeting_id: Optional[UUID] = None
    context_type: str = "general"

class ChatMessageOut(BaseModel):
    id: UUID
    role: str
    content: str
    sources: Optional[List[Dict]]
    created_at: datetime

    class Config:
        from_attributes = True

class ConversationOut(BaseModel):
    id: UUID
    title: Optional[str]
    context_type: str
    meeting_id: Optional[UUID]
    message_count: Optional[int] = 0
    updated_at: datetime

    class Config:
        from_attributes = True


# ─── Search ───────────────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    query: str
    meeting_id: Optional[UUID] = None
    source_types: Optional[List[str]] = None
    limit: int = 10

class SearchResultItem(BaseModel):
    id: str
    meeting_id: Optional[str]
    meeting_title: Optional[str]
    meeting_date: Optional[str]
    source_type: str
    content: str
    metadata: Optional[Dict]
    similarity: float


# ─── Analytics ────────────────────────────────────────────────────────────────

class AnalyticsOverview(BaseModel):
    total_meetings: int
    total_minutes: int
    avg_effectiveness: float
    avg_engagement: float
    total_action_items: int
    total_decisions: int
    meetings_this_week: int
    minutes_used: int
    minutes_limit: int
    top_topics: List[str]
    meeting_type_breakdown: Dict[str, int]

class RecurringIssue(BaseModel):
    issue: str
    frequency: str
    severity: str
    recommendation: str


# ─── Bot Schedule ─────────────────────────────────────────────────────────────

class BotScheduleRequest(BaseModel):
    meeting_url: str
    scheduled_at: datetime
    title: Optional[str] = None
    workspace_id: Optional[UUID] = None

class BotScheduleOut(BaseModel):
    id: UUID
    meeting_url: str
    scheduled_at: datetime
    title: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Automation ───────────────────────────────────────────────────────────────

class AutomationRuleRequest(BaseModel):
    name: str
    description: Optional[str] = None
    trigger: str = "meeting_ended"
    conditions: Dict[str, Any] = {}
    actions: List[Dict[str, Any]] = []

class AutomationRuleOut(BaseModel):
    id: UUID
    name: str
    trigger: str
    conditions: Dict
    actions: List[Dict]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Billing ──────────────────────────────────────────────────────────────────

class CheckoutRequest(BaseModel):
    tier: str
    success_url: str
    cancel_url: str

class CheckoutResponse(BaseModel):
    checkout_url: str


# ─── Workspace ────────────────────────────────────────────────────────────────

class WorkspaceOut(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    color: Optional[str]
    is_default: bool

    class Config:
        from_attributes = True

class WorkspaceCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    color: Optional[str] = None


# ─── Generic ──────────────────────────────────────────────────────────────────

class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
    has_more: bool

class SuccessResponse(BaseModel):
    success: bool = True
    message: str = "OK"

class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
