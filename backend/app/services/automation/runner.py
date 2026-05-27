"""
MeetMind Automation Runner
Executes post-meeting automations:
- Slack notifications
- Jira ticket creation
- Notion page updates
- GitHub issue creation
- Email summaries
"""

import json
from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import structlog

from app.db.models import Meeting, AutomationRule, AutomationLog, AutomationStatus
from app.core.config import settings

logger = structlog.get_logger()


class AutomationRunner:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute_for_meeting(self, meeting_id: str, organization_id: str):
        """Run all applicable automation rules for a completed meeting."""
        import uuid

        # Load meeting with full data
        result = await self.db.execute(
            select(Meeting).where(Meeting.id == uuid.UUID(meeting_id))
        )
        meeting = result.scalar_one_or_none()
        if not meeting:
            return

        # Load active automation rules
        rules_result = await self.db.execute(
            select(AutomationRule).where(
                AutomationRule.organization_id == uuid.UUID(organization_id),
                AutomationRule.is_active == True,
            )
        )
        rules = rules_result.scalars().all()

        for rule in rules:
            if self._rule_matches(rule, meeting):
                for action in rule.actions:
                    await self._execute_action(action, meeting, rule.id)

        # Always run default post-meeting actions
        await self._run_default_actions(meeting)

    def _rule_matches(self, rule: AutomationRule, meeting: Meeting) -> bool:
        """Check if rule conditions match the meeting."""
        if rule.trigger != "meeting_ended":
            return True

        conditions = rule.conditions or {}

        # Check meeting type filter
        if "meeting_type" in conditions:
            if meeting.meeting_type not in conditions["meeting_type"]:
                return False

        # Check workspace filter
        if "workspace_id" in conditions:
            if str(meeting.workspace_id) != conditions["workspace_id"]:
                return False

        return True

    async def _execute_action(
        self,
        action: Dict[str, Any],
        meeting: Meeting,
        rule_id: Any,
    ):
        """Execute a single automation action."""
        action_type = action.get("type")
        log = AutomationLog(
            meeting_id=meeting.id,
            automation_rule_id=rule_id,
            action_type=action_type,
            status=AutomationStatus.RUNNING,
        )
        self.db.add(log)
        await self.db.commit()

        try:
            result = None

            if action_type == "slack_notify":
                result = await self._send_slack_notification(meeting, action)
            elif action_type == "create_jira_ticket":
                result = await self._create_jira_tickets(meeting, action)
            elif action_type == "update_notion":
                result = await self._update_notion_page(meeting, action)
            elif action_type == "create_github_issues":
                result = await self._create_github_issues(meeting, action)
            elif action_type == "send_email_summary":
                result = await self._send_email_summary(meeting, action)

            log.status = AutomationStatus.SUCCESS
            log.result = result or {}

        except Exception as e:
            logger.error("Automation action failed", action_type=action_type, error=str(e))
            log.status = AutomationStatus.FAILED
            log.error_message = str(e)

        await self.db.commit()

    async def _run_default_actions(self, meeting: Meeting):
        """Default post-meeting actions for all meetings."""
        if meeting.auto_send_summary:
            # Queue email to meeting creator
            from app.workers.tasks import send_meeting_summary_email
            send_meeting_summary_email.delay(str(meeting.id), [])

    async def _send_slack_notification(
        self,
        meeting: Meeting,
        config: Dict[str, Any],
    ) -> Dict:
        """Send meeting summary to Slack channel."""
        # REQUIRES: SLACK_BOT_TOKEN
        if not settings.SLACK_BOT_TOKEN:
            logger.warning("Slack not configured")
            return {"skipped": "Slack not configured"}

        try:
            from slack_sdk.web.async_client import AsyncWebClient

            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            channel = config.get("channel", "#general")

            # Build Slack blocks
            blocks = self._build_slack_blocks(meeting)

            response = await client.chat_postMessage(
                channel=channel,
                blocks=blocks,
                text=f"Meeting Summary: {meeting.title}",
            )
            return {"slack_ts": response["ts"], "channel": channel}

        except Exception as e:
            raise RuntimeError(f"Slack error: {e}")

    def _build_slack_blocks(self, meeting: Meeting) -> list:
        """Build rich Slack message blocks for meeting summary."""
        action_items_text = ""
        if meeting.action_items:
            items = meeting.action_items[:5]
            action_items_text = "\n".join(
                f"• {item.get('title', '')} → {item.get('assignee', 'TBD')}"
                for item in items
            )

        return [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f"📋 {meeting.title or 'Meeting Summary'}"}
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": meeting.short_summary or "Meeting completed."}
            },
            {
                "type": "divider"
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Duration:*\n{meeting.duration_seconds // 60 if meeting.duration_seconds else 0} min"},
                    {"type": "mrkdwn", "text": f"*Effectiveness:*\n{int((meeting.effectiveness_score or 0) * 100)}%"},
                ]
            },
            *(
                [{
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*Action Items:*\n{action_items_text}"}
                }] if action_items_text else []
            ),
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "View Full Summary"},
                        "url": f"{settings.ALLOWED_ORIGINS.split(',')[0]}/dashboard/meetings/{meeting.id}",
                        "style": "primary",
                    }
                ]
            }
        ]

    async def _create_jira_tickets(
        self,
        meeting: Meeting,
        config: Dict[str, Any],
    ) -> Dict:
        """Create Jira issues from meeting action items."""
        if not settings.JIRA_API_TOKEN:
            return {"skipped": "Jira not configured"}

        try:
            from jira import JIRA

            jira = JIRA(
                server=settings.JIRA_BASE_URL,
                basic_auth=(settings.JIRA_EMAIL, settings.JIRA_API_TOKEN),
            )

            project_key = config.get("project_key", "")
            if not project_key:
                return {"skipped": "No Jira project key configured"}

            created_issues = []
            for action in (meeting.action_items or [])[:10]:
                issue = jira.create_issue(
                    project=project_key,
                    summary=action.get("title", ""),
                    description=f"From meeting: {meeting.title}\n\n{action.get('context', '')}",
                    issuetype={"name": "Task"},
                )
                created_issues.append({"key": issue.key, "url": issue.permalink()})

            return {"jira_issues": created_issues}

        except Exception as e:
            raise RuntimeError(f"Jira error: {e}")

    async def _update_notion_page(
        self,
        meeting: Meeting,
        config: Dict[str, Any],
    ) -> Dict:
        """Create/update Notion page with meeting notes."""
        if not settings.NOTION_API_KEY:
            return {"skipped": "Notion not configured"}

        try:
            from notion_client import AsyncClient

            notion = AsyncClient(auth=settings.NOTION_API_KEY)
            database_id = config.get("database_id", "")
            if not database_id:
                return {"skipped": "No Notion database ID configured"}

            page = await notion.pages.create(
                parent={"database_id": database_id},
                properties={
                    "Name": {
                        "title": [{"text": {"content": meeting.title or "Meeting Notes"}}]
                    },
                    "Date": {
                        "date": {
                            "start": meeting.started_at.isoformat() if meeting.started_at else ""
                        }
                    },
                },
                children=[
                    {
                        "object": "block",
                        "type": "heading_2",
                        "heading_2": {"rich_text": [{"text": {"content": "Summary"}}]}
                    },
                    {
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {"rich_text": [{"text": {"content": meeting.summary or ""}}]}
                    },
                ],
            )
            return {"notion_page_id": page["id"], "url": page["url"]}

        except Exception as e:
            raise RuntimeError(f"Notion error: {e}")

    async def _create_github_issues(
        self,
        meeting: Meeting,
        config: Dict[str, Any],
    ) -> Dict:
        """Create GitHub issues from action items."""
        if not settings.GITHUB_TOKEN:
            return {"skipped": "GitHub not configured"}

        try:
            from github import Github

            g = Github(settings.GITHUB_TOKEN)
            repo_name = config.get("repo", "")
            if not repo_name:
                return {"skipped": "No GitHub repo configured"}

            repo = g.get_repo(repo_name)
            created = []
            for action in (meeting.action_items or [])[:5]:
                issue = repo.create_issue(
                    title=action.get("title", ""),
                    body=f"**From meeting:** {meeting.title}\n\n{action.get('context', '')}",
                    labels=["meeting-action-item"],
                )
                created.append({"number": issue.number, "url": issue.html_url})

            return {"github_issues": created}

        except Exception as e:
            raise RuntimeError(f"GitHub error: {e}")

    async def _send_email_summary(
        self,
        meeting: Meeting,
        config: Dict[str, Any],
    ) -> Dict:
        """Send meeting summary email."""
        from app.services.automation.email_service import email_service
        recipients = config.get("recipients", [])
        await email_service.send_meeting_summary(str(meeting.id), recipients)
        return {"sent_to": recipients}
