"""Email service for meeting summaries and notifications."""

import uuid
from typing import List
from jinja2 import Environment, BaseLoader
import structlog

from app.core.config import settings

logger = structlog.get_logger()

SUMMARY_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; color: #1a1a2e; margin: 0; background: #f8f9fa; }
  .container { max-width: 640px; margin: 32px auto; background: white; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 24px rgba(0,0,0,0.08); }
  .header { background: linear-gradient(135deg, #0f0f23 0%, #1a1a3e 100%); padding: 32px; }
  .header h1 { color: white; margin: 0; font-size: 22px; }
  .header .meta { color: rgba(255,255,255,0.6); font-size: 13px; margin-top: 8px; }
  .badge { display: inline-block; background: rgba(139,92,246,0.3); color: #c4b5fd; padding: 4px 12px; border-radius: 20px; font-size: 12px; margin-top: 12px; }
  .body { padding: 32px; }
  .section { margin-bottom: 28px; }
  .section h2 { font-size: 14px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: #6b7280; margin: 0 0 12px 0; }
  .summary-text { font-size: 15px; line-height: 1.7; color: #374151; }
  .score-row { display: flex; gap: 16px; margin-bottom: 20px; }
  .score { flex: 1; background: #f9fafb; border-radius: 12px; padding: 16px; text-align: center; }
  .score .value { font-size: 28px; font-weight: 800; color: #7c3aed; }
  .score .label { font-size: 12px; color: #9ca3af; margin-top: 4px; }
  .action-item { display: flex; align-items: flex-start; padding: 12px 0; border-bottom: 1px solid #f3f4f6; }
  .action-item:last-child { border-bottom: none; }
  .bullet { width: 8px; height: 8px; background: #7c3aed; border-radius: 50%; margin-top: 6px; flex-shrink: 0; margin-right: 12px; }
  .action-text { flex: 1; font-size: 14px; color: #374151; }
  .assignee { color: #7c3aed; font-size: 12px; margin-top: 4px; }
  .topic-pill { display: inline-block; background: #ede9fe; color: #5b21b6; padding: 4px 12px; border-radius: 20px; font-size: 12px; margin: 3px; }
  .cta { text-align: center; padding: 24px 0 0 0; }
  .cta a { background: #7c3aed; color: white; text-decoration: none; padding: 14px 32px; border-radius: 10px; font-weight: 600; font-size: 14px; display: inline-block; }
  .footer { background: #f9fafb; padding: 20px 32px; text-align: center; font-size: 12px; color: #9ca3af; }
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>{{ meeting.title or 'Meeting Summary' }}</h1>
    <div class="meta">{{ meeting.started_at.strftime('%B %d, %Y at %I:%M %p') if meeting.started_at else '' }} · {{ duration }} minutes</div>
    <div class="badge">{{ meeting.meeting_type | title }}</div>
  </div>
  <div class="body">
    {% if meeting.short_summary %}
    <div class="section">
      <h2>Summary</h2>
      <div class="summary-text">{{ meeting.short_summary }}</div>
    </div>
    {% endif %}

    <div class="score-row">
      <div class="score">
        <div class="value">{{ (meeting.effectiveness_score * 100) | int }}%</div>
        <div class="label">Effectiveness</div>
      </div>
      <div class="score">
        <div class="value">{{ (meeting.engagement_score * 100) | int }}%</div>
        <div class="label">Engagement</div>
      </div>
      <div class="score">
        <div class="value">{{ participants_count }}</div>
        <div class="label">Participants</div>
      </div>
    </div>

    {% if meeting.key_topics %}
    <div class="section">
      <h2>Key Topics</h2>
      {% for topic in meeting.key_topics[:8] %}
        <span class="topic-pill">{{ topic }}</span>
      {% endfor %}
    </div>
    {% endif %}

    {% if meeting.action_items %}
    <div class="section">
      <h2>Action Items ({{ meeting.action_items | length }})</h2>
      {% for item in meeting.action_items[:7] %}
      <div class="action-item">
        <div class="bullet"></div>
        <div>
          <div class="action-text">{{ item.title }}</div>
          {% if item.assignee %}
          <div class="assignee">→ {{ item.assignee }}{% if item.due_date %} by {{ item.due_date }}{% endif %}</div>
          {% endif %}
        </div>
      </div>
      {% endfor %}
    </div>
    {% endif %}

    <div class="cta">
      <a href="{{ app_url }}/dashboard/meetings/{{ meeting.id }}">View Full Transcript & Analysis →</a>
    </div>
  </div>
  <div class="footer">
    Sent by MeetMind · <a href="{{ app_url }}/settings/notifications" style="color: #7c3aed;">Manage notifications</a>
  </div>
</div>
</body>
</html>
"""


class EmailService:
    def __init__(self):
        self.env = Environment(loader=BaseLoader())

    async def send_meeting_summary(self, meeting_id: str, recipients: List[str]):
        """Send meeting summary email."""
        # REQUIRES: SMTP credentials configured
        if not settings.SMTP_PASSWORD:
            logger.warning("SMTP not configured, skipping email")
            return

        try:
            from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
            from sqlalchemy import select
            from app.db.models import Meeting, MeetingParticipant
            import uuid as uuid_lib

            engine = create_async_engine(settings.DATABASE_URL)
            SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

            async with SessionLocal() as db:
                result = await db.execute(
                    select(Meeting).where(Meeting.id == uuid_lib.UUID(meeting_id))
                )
                meeting = result.scalar_one_or_none()
                if not meeting:
                    return

                participants_result = await db.execute(
                    select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)
                )
                participants = participants_result.scalars().all()
                participants_count = len(participants)

                if not recipients:
                    # Default to participants with emails
                    recipients = [p.email for p in participants if p.email]

                if not recipients:
                    return

                duration = meeting.duration_seconds // 60 if meeting.duration_seconds else 0

                template = self.env.from_string(SUMMARY_TEMPLATE)
                html_content = template.render(
                    meeting=meeting,
                    duration=duration,
                    participants_count=participants_count,
                    app_url=settings.ALLOWED_ORIGINS.split(",")[0],
                )

                await self._send_smtp(
                    to=recipients,
                    subject=f"Meeting Summary: {meeting.title or 'Untitled'}",
                    html=html_content,
                )

            await engine.dispose()

        except Exception as e:
            logger.error("Email send failed", error=str(e))

    async def _send_smtp(self, to: List[str], subject: str, html: str):
        """Send email via SMTP."""
        import aiosmtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = ", ".join(to)
        msg.attach(MIMEText(html, "html"))

        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            start_tls=True,
        )
        logger.info("Email sent", to=to, subject=subject)


email_service = EmailService()
