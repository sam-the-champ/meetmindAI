"""
MeetMind AI Intelligence Service
Handles all LLM-powered meeting analysis:
- Meeting summaries
- Action item extraction
- Decision detection
- Topic classification
- Meeting coaching
- Cross-meeting insights
- RAG-powered Q&A
"""

import json
import asyncio
from typing import List, Optional, Dict, Any, AsyncIterator
from dataclasses import dataclass

import structlog
from openai import AsyncOpenAI

from app.core.config import settings

logger = structlog.get_logger()

client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


@dataclass
class MeetingAnalysis:
    title: str
    summary: str
    short_summary: str
    meeting_type: str
    key_topics: List[str]
    action_items: List[Dict[str, Any]]
    decisions: List[Dict[str, Any]]
    blockers: List[Dict[str, Any]]
    deadlines: List[Dict[str, Any]]
    sentiment_score: float
    engagement_score: float
    effectiveness_score: float
    speaker_insights: Dict[str, Any]
    coaching_tips: List[str]


class AIIntelligenceService:

    ANALYSIS_SYSTEM_PROMPT = """You are MeetMind, an expert AI meeting analyst. 
You analyze meeting transcripts and extract structured intelligence.
Always respond with valid JSON matching the exact schema requested.
Be concise, specific, and actionable. Avoid generic filler content."""

    CHAT_SYSTEM_PROMPT = """You are MeetMind, an AI organizational memory assistant.
You have access to meeting transcripts and organizational knowledge.
Answer questions accurately based on the provided context.
Cite specific meetings or transcript segments when relevant.
If you don't have enough information, say so clearly."""

    async def analyze_meeting(
        self,
        transcript: str,
        participant_names: List[str],
        duration_minutes: int,
        meeting_title: Optional[str] = None,
    ) -> MeetingAnalysis:
        """
        Full AI analysis of a meeting transcript.
        Returns structured intelligence.
        """
        logger.info("Starting meeting analysis", duration=duration_minutes)

        prompt = f"""Analyze this meeting transcript and return a JSON object with the following structure:

{{
  "title": "concise meeting title (if not provided: {meeting_title or 'infer from content'})",
  "summary": "detailed 3-5 paragraph summary covering all important discussion points",
  "short_summary": "1-2 sentence executive summary",
  "meeting_type": "one of: standup, planning, retrospective, one_on_one, all_hands, sales, interview, workshop, general",
  "key_topics": ["topic1", "topic2", ...],
  "action_items": [
    {{
      "title": "specific action item",
      "assignee": "person name or null",
      "due_date": "date mentioned or null",
      "priority": "high/medium/low",
      "context": "quote or context from transcript"
    }}
  ],
  "decisions": [
    {{
      "decision": "what was decided",
      "rationale": "why this decision was made",
      "impact": "what this affects",
      "context": "relevant transcript quote"
    }}
  ],
  "blockers": [
    {{
      "issue": "blocker description",
      "owner": "who mentioned it",
      "severity": "high/medium/low"
    }}
  ],
  "deadlines": [
    {{
      "item": "what has a deadline",
      "date": "deadline date/period mentioned",
      "owner": "responsible person"
    }}
  ],
  "sentiment_score": 0.0-1.0 (0=very negative, 1=very positive),
  "engagement_score": 0.0-1.0 (participation quality),
  "effectiveness_score": 0.0-1.0 (was the meeting effective/productive),
  "speaker_insights": {{
    "speaker_name": {{
      "talk_percentage": 25.5,
      "key_contributions": ["contribution1"],
      "sentiment": "positive/neutral/negative",
      "engagement_level": "high/medium/low"
    }}
  }},
  "coaching_tips": ["specific tip1", "specific tip2"]
}}

Meeting participants: {', '.join(participant_names) if participant_names else 'Unknown'}
Meeting duration: {duration_minutes} minutes

TRANSCRIPT:
{transcript[:12000]}"""  # Truncate for token limits

        try:
            response = await client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": self.ANALYSIS_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
                max_tokens=4000,
            )

            raw = response.choices[0].message.content
            data = json.loads(raw)

            return MeetingAnalysis(
                title=data.get("title", "Untitled Meeting"),
                summary=data.get("summary", ""),
                short_summary=data.get("short_summary", ""),
                meeting_type=data.get("meeting_type", "general"),
                key_topics=data.get("key_topics", []),
                action_items=data.get("action_items", []),
                decisions=data.get("decisions", []),
                blockers=data.get("blockers", []),
                deadlines=data.get("deadlines", []),
                sentiment_score=float(data.get("sentiment_score", 0.7)),
                engagement_score=float(data.get("engagement_score", 0.7)),
                effectiveness_score=float(data.get("effectiveness_score", 0.7)),
                speaker_insights=data.get("speaker_insights", {}),
                coaching_tips=data.get("coaching_tips", []),
            )

        except Exception as e:
            logger.error("Meeting analysis failed", error=str(e))
            raise

    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate vector embeddings for semantic search."""
        if not texts:
            return []

        # Batch in groups of 100 (OpenAI limit)
        all_embeddings = []
        batch_size = 100

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            try:
                response = await client.embeddings.create(
                    model=settings.OPENAI_EMBEDDING_MODEL,
                    input=batch,
                )
                embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(embeddings)
            except Exception as e:
                logger.error("Embedding generation failed", error=str(e))
                # Return zero vectors as fallback
                all_embeddings.extend([[0.0] * 3072] * len(batch))

        return all_embeddings

    async def chat_with_meetings(
        self,
        user_message: str,
        conversation_history: List[Dict[str, str]],
        retrieved_context: List[Dict[str, Any]],
        org_context: str = "",
    ) -> AsyncIterator[str]:
        """
        RAG-powered chat that answers questions about meetings.
        Streams response chunks for real-time UI.
        """
        # Build context from retrieved chunks
        context_text = ""
        if retrieved_context:
            context_text = "\n\n--- RELEVANT MEETING CONTEXT ---\n"
            for i, chunk in enumerate(retrieved_context[:10], 1):
                meeting_date = chunk.get("meeting_date", "Unknown date")
                meeting_title = chunk.get("meeting_title", "Untitled")
                context_text += f"\n[{i}] From: {meeting_title} ({meeting_date})\n"
                context_text += f"{chunk.get('content', '')}\n"

        if org_context:
            context_text += f"\n\n--- ORGANIZATION CONTEXT ---\n{org_context}\n"

        # Build messages
        messages = [{"role": "system", "content": self.CHAT_SYSTEM_PROMPT}]

        if context_text:
            messages.append({
                "role": "system",
                "content": f"Use this context to answer questions accurately:{context_text}"
            })

        # Add conversation history (last 10 turns)
        messages.extend(conversation_history[-20:])
        messages.append({"role": "user", "content": user_message})

        try:
            stream = await client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                temperature=0.3,
                max_tokens=2000,
                stream=True,
            )

            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield delta.content

        except Exception as e:
            logger.error("Chat stream error", error=str(e))
            yield f"I encountered an error: {str(e)}"

    async def generate_meeting_report(
        self,
        meetings: List[Dict[str, Any]],
        report_type: str = "weekly",
        date_range: str = "",
    ) -> str:
        """Generate a comprehensive report across multiple meetings."""
        meetings_summary = json.dumps([
            {
                "title": m.get("title"),
                "date": m.get("date"),
                "participants": m.get("participants", []),
                "summary": m.get("short_summary"),
                "action_items": m.get("action_items", [])[:5],
                "decisions": m.get("decisions", [])[:3],
                "topics": m.get("key_topics", []),
                "duration": m.get("duration_minutes"),
                "effectiveness": m.get("effectiveness_score"),
            }
            for m in meetings[:20]
        ], indent=2)

        prompt = f"""Generate a comprehensive {report_type} meeting report for the period: {date_range}

Meeting data:
{meetings_summary}

The report should include:
1. Executive summary
2. Key themes across meetings
3. Important decisions made
4. Open action items
5. Recurring blockers/issues
6. Team productivity insights
7. Recommendations

Format as clean markdown with headers."""

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a strategic business analyst creating executive meeting reports."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=3000,
        )

        return response.choices[0].message.content

    async def detect_recurring_issues(
        self,
        recent_meetings: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Detect patterns and recurring issues across meetings."""
        if len(recent_meetings) < 3:
            return []

        summaries = "\n\n".join([
            f"Meeting: {m.get('title', 'Untitled')} ({m.get('date', '')})\n"
            f"Issues: {json.dumps(m.get('blockers', []))}\n"
            f"Topics: {json.dumps(m.get('key_topics', []))}"
            for m in recent_meetings[-20:]
        ])

        prompt = f"""Analyze these meeting summaries and identify recurring issues, themes, and patterns.

{summaries}

Return JSON:
{{
  "recurring_issues": [
    {{
      "issue": "description",
      "frequency": "how often it appears",
      "severity": "high/medium/low",
      "first_seen": "approximate date",
      "recommendation": "suggested resolution"
    }}
  ],
  "trending_topics": ["topic1", "topic2"],
  "team_health_indicators": ["indicator1"]
}}"""

        try:
            response = await client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "You are an expert at identifying organizational patterns from meeting data."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                response_format={"type": "json_object"},
                max_tokens=2000,
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            logger.error("Recurring issue detection failed", error=str(e))
            return []


# Singleton
ai_service = AIIntelligenceService()
