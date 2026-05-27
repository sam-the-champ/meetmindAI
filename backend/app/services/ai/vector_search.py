"""
MeetMind Vector Search & RAG Service
Handles:
- Embedding storage in pgvector
- Semantic search across meetings
- Knowledge retrieval for AI chat
- Cross-meeting context building
"""

from typing import List, Optional, Dict, Any
import uuid

from sqlalchemy import text, select, and_
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.db.models import TranscriptSegment, KnowledgeChunk, MeetingEmbedding, Meeting
from app.services.ai.intelligence import ai_service

logger = structlog.get_logger()


class VectorSearchService:

    SIMILARITY_THRESHOLD = 0.75
    MAX_RESULTS = 20

    async def index_meeting(
        self,
        db: AsyncSession,
        meeting_id: str,
        organization_id: str,
        segments: List[Any],
        analysis: Any,
    ):
        """
        Index a completed meeting into the vector store.
        Creates embeddings for:
        1. Individual transcript segments
        2. Meeting-level summary
        3. Knowledge chunks (decisions, action items)
        """
        logger.info("Indexing meeting vectors", meeting_id=meeting_id)

        # 1. Embed transcript segments (batch)
        segment_texts = [s.text for s in segments if len(s.text.strip()) > 20]
        if segment_texts:
            embeddings = await ai_service.generate_embeddings(segment_texts)

            seg_idx = 0
            for segment in segments:
                if len(segment.text.strip()) > 20 and seg_idx < len(embeddings):
                    result = await db.execute(
                        select(TranscriptSegment).where(
                            and_(
                                TranscriptSegment.meeting_id == uuid.UUID(meeting_id),
                                TranscriptSegment.start_time == segment.start,
                            )
                        )
                    )
                    db_seg = result.scalar_one_or_none()
                    if db_seg:
                        db_seg.embedding = embeddings[seg_idx]
                    seg_idx += 1

        # 2. Create meeting-level embedding
        summary_text = f"{analysis.title}\n{analysis.summary}"
        summary_embedding = await ai_service.generate_embeddings([summary_text])

        meeting_emb = MeetingEmbedding(
            meeting_id=uuid.UUID(meeting_id),
            organization_id=uuid.UUID(organization_id),
            summary_embedding=summary_embedding[0] if summary_embedding else None,
        )
        db.add(meeting_emb)

        # 3. Create knowledge chunks
        chunks_to_embed = []
        chunk_records = []

        # Add decisions
        for decision in (analysis.decisions or []):
            content = f"Decision: {decision.get('decision', '')}\nContext: {decision.get('context', '')}"
            chunks_to_embed.append(content)
            chunk_records.append({
                "source_type": "decision",
                "content": content,
                "metadata": decision,
            })

        # Add action items
        for action in (analysis.action_items or []):
            content = f"Action Item: {action.get('title', '')}\nAssignee: {action.get('assignee', 'TBD')}\nContext: {action.get('context', '')}"
            chunks_to_embed.append(content)
            chunk_records.append({
                "source_type": "action_item",
                "content": content,
                "metadata": action,
            })

        # Add key topics
        topics_content = f"Topics discussed: {', '.join(analysis.key_topics or [])}"
        chunks_to_embed.append(topics_content)
        chunk_records.append({
            "source_type": "topics",
            "content": topics_content,
            "metadata": {"topics": analysis.key_topics},
        })

        if chunks_to_embed:
            chunk_embeddings = await ai_service.generate_embeddings(chunks_to_embed)
            for i, record in enumerate(chunk_records):
                chunk = KnowledgeChunk(
                    organization_id=uuid.UUID(organization_id),
                    meeting_id=uuid.UUID(meeting_id),
                    source_type=record["source_type"],
                    content=record["content"],
                    metadata=record["metadata"],
                    embedding=chunk_embeddings[i] if i < len(chunk_embeddings) else None,
                )
                db.add(chunk)

        await db.commit()
        logger.info("Meeting indexed successfully", meeting_id=meeting_id)

    async def semantic_search(
        self,
        db: AsyncSession,
        query: str,
        organization_id: str,
        limit: int = 10,
        meeting_id: Optional[str] = None,
        source_types: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Semantic search across organizational knowledge.
        Returns ranked results with context.
        """
        # Generate query embedding
        query_embeddings = await ai_service.generate_embeddings([query])
        if not query_embeddings:
            return []

        query_vector = query_embeddings[0]

        # Search knowledge chunks
        filter_clauses = [f"organization_id = '{organization_id}'"]
        if meeting_id:
            filter_clauses.append(f"meeting_id = '{meeting_id}'")
        if source_types:
            types_str = "', '".join(source_types)
            filter_clauses.append(f"source_type IN ('{types_str}')")

        where_clause = " AND ".join(filter_clauses)

        # pgvector cosine similarity search
        sql = text(f"""
            SELECT
                kc.id,
                kc.meeting_id,
                kc.source_type,
                kc.content,
                kc.metadata,
                kc.created_at,
                m.title as meeting_title,
                m.started_at as meeting_date,
                1 - (kc.embedding <=> :query_vector::vector) as similarity
            FROM knowledge_chunks kc
            LEFT JOIN meetings m ON kc.meeting_id = m.id
            WHERE {where_clause}
                AND kc.embedding IS NOT NULL
                AND 1 - (kc.embedding <=> :query_vector::vector) > :threshold
            ORDER BY kc.embedding <=> :query_vector::vector
            LIMIT :limit
        """)

        result = await db.execute(
            sql,
            {
                "query_vector": f"[{','.join(str(v) for v in query_vector)}]",
                "threshold": self.SIMILARITY_THRESHOLD,
                "limit": limit,
            }
        )

        rows = result.fetchall()
        results = []
        for row in rows:
            results.append({
                "id": str(row.id),
                "meeting_id": str(row.meeting_id) if row.meeting_id else None,
                "meeting_title": row.meeting_title,
                "meeting_date": row.meeting_date.isoformat() if row.meeting_date else None,
                "source_type": row.source_type,
                "content": row.content,
                "metadata": row.metadata,
                "similarity": float(row.similarity),
            })

        return results

    async def search_transcripts(
        self,
        db: AsyncSession,
        query: str,
        organization_id: str,
        meeting_id: Optional[str] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        Search within transcript segments for specific content.
        Uses both semantic (vector) and keyword (pg_trgm) search.
        """
        query_embeddings = await ai_service.generate_embeddings([query])
        query_vector = query_embeddings[0] if query_embeddings else None

        if query_vector:
            # Hybrid search: combine vector similarity with keyword match
            meeting_filter = f"AND ts.meeting_id = '{meeting_id}'" if meeting_id else ""

            sql = text(f"""
                SELECT
                    ts.id,
                    ts.meeting_id,
                    ts.speaker_name,
                    ts.speaker_label,
                    ts.text,
                    ts.start_time,
                    ts.end_time,
                    m.title as meeting_title,
                    m.started_at as meeting_date,
                    1 - (ts.embedding <=> :query_vector::vector) as semantic_score,
                    similarity(ts.text, :query_text) as keyword_score
                FROM transcript_segments ts
                JOIN meetings m ON ts.meeting_id = m.id
                WHERE m.organization_id = :org_id
                    {meeting_filter}
                    AND ts.embedding IS NOT NULL
                    AND (
                        1 - (ts.embedding <=> :query_vector::vector) > 0.6
                        OR similarity(ts.text, :query_text) > 0.2
                    )
                ORDER BY (
                    0.7 * (1 - (ts.embedding <=> :query_vector::vector)) +
                    0.3 * similarity(ts.text, :query_text)
                ) DESC
                LIMIT :limit
            """)

            result = await db.execute(sql, {
                "query_vector": f"[{','.join(str(v) for v in query_vector)}]",
                "query_text": query,
                "org_id": organization_id,
                "limit": limit,
            })

            rows = result.fetchall()
            return [
                {
                    "id": str(row.id),
                    "meeting_id": str(row.meeting_id),
                    "meeting_title": row.meeting_title,
                    "meeting_date": row.meeting_date.isoformat() if row.meeting_date else None,
                    "speaker": row.speaker_name or row.speaker_label,
                    "text": row.text,
                    "start_time": row.start_time,
                    "end_time": row.end_time,
                    "score": float(row.semantic_score),
                }
                for row in rows
            ]

        return []

    async def find_similar_meetings(
        self,
        db: AsyncSession,
        meeting_id: str,
        organization_id: str,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Find meetings with similar content/topics."""
        sql = text("""
            SELECT
                me2.meeting_id,
                m.title,
                m.started_at,
                m.short_summary,
                1 - (me1.summary_embedding <=> me2.summary_embedding) as similarity
            FROM meeting_embeddings me1
            JOIN meeting_embeddings me2 ON
                me2.organization_id = me1.organization_id
                AND me2.meeting_id != me1.meeting_id
            JOIN meetings m ON me2.meeting_id = m.id
            WHERE me1.meeting_id = :meeting_id
                AND me1.summary_embedding IS NOT NULL
                AND me2.summary_embedding IS NOT NULL
            ORDER BY me1.summary_embedding <=> me2.summary_embedding
            LIMIT :limit
        """)

        result = await db.execute(sql, {"meeting_id": meeting_id, "limit": limit})
        rows = result.fetchall()

        return [
            {
                "meeting_id": str(row.meeting_id),
                "title": row.title,
                "date": row.started_at.isoformat() if row.started_at else None,
                "summary": row.short_summary,
                "similarity": float(row.similarity),
            }
            for row in rows
        ]


vector_search_service = VectorSearchService()
