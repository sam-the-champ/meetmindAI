"""
WebSocket Connection Manager
Handles real-time updates for:
- Live meeting transcription
- Meeting status changes
- AI insight generation
- Org-wide notifications
"""

import json
import asyncio
from typing import Dict, Set, Optional
from fastapi import WebSocket, WebSocketDisconnect
import structlog

from app.core.redis_client import get_redis

logger = structlog.get_logger()


class ConnectionManager:
    def __init__(self):
        # meeting_id -> set of WebSocket connections
        self.meeting_connections: Dict[str, Set[WebSocket]] = {}
        # user_id -> set of WebSocket connections
        self.user_connections: Dict[str, Set[WebSocket]] = {}
        # org_id -> set of WebSocket connections
        self.org_connections: Dict[str, Set[WebSocket]] = {}

    async def connect_to_meeting(self, websocket: WebSocket, meeting_id: str, user_id: str):
        await websocket.accept()
        if meeting_id not in self.meeting_connections:
            self.meeting_connections[meeting_id] = set()
        self.meeting_connections[meeting_id].add(websocket)
        logger.info("WS connected to meeting", meeting_id=meeting_id, user_id=user_id)

    async def connect_to_org(self, websocket: WebSocket, org_id: str, user_id: str):
        await websocket.accept()
        if org_id not in self.org_connections:
            self.org_connections[org_id] = set()
        self.org_connections[org_id].add(websocket)
        if user_id not in self.user_connections:
            self.user_connections[user_id] = set()
        self.user_connections[user_id].add(websocket)
        logger.info("WS connected to org", org_id=org_id, user_id=user_id)

    def disconnect_from_meeting(self, websocket: WebSocket, meeting_id: str):
        if meeting_id in self.meeting_connections:
            self.meeting_connections[meeting_id].discard(websocket)
            if not self.meeting_connections[meeting_id]:
                del self.meeting_connections[meeting_id]

    def disconnect_from_org(self, websocket: WebSocket, org_id: str, user_id: str):
        if org_id in self.org_connections:
            self.org_connections[org_id].discard(websocket)
        if user_id in self.user_connections:
            self.user_connections[user_id].discard(websocket)

    async def broadcast_to_meeting(self, meeting_id: str, event: dict):
        """Broadcast event to all subscribers of a meeting."""
        if meeting_id not in self.meeting_connections:
            return
        dead = set()
        for ws in self.meeting_connections[meeting_id]:
            try:
                await ws.send_json(event)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.meeting_connections[meeting_id].discard(ws)

    async def broadcast_to_org(self, org_id: str, event: dict):
        """Broadcast event to all org members connected."""
        if org_id not in self.org_connections:
            return
        dead = set()
        for ws in self.org_connections[org_id]:
            try:
                await ws.send_json(event)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.org_connections[org_id].discard(ws)

    async def send_to_user(self, user_id: str, event: dict):
        if user_id not in self.user_connections:
            return
        dead = set()
        for ws in self.user_connections[user_id]:
            try:
                await ws.send_json(event)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.user_connections[user_id].discard(ws)

    async def start_redis_subscriber(self):
        """Listen to Redis pub/sub and relay to WebSocket clients."""
        try:
            r = await get_redis()
        except Exception as exc:
            logger.warning("Unable to connect to Redis pub/sub", error=str(exc))
            return

        pubsub = r.pubsub()
        await pubsub.psubscribe("meeting:live:*", "org:events:*")

        async for message in pubsub.listen():
            if message["type"] not in ("pmessage", "message"):
                continue
            try:
                channel = message.get("channel", "")
                data = json.loads(message["data"])
                if channel.startswith("meeting:live:"):
                    meeting_id = channel.split("meeting:live:")[1]
                    await self.broadcast_to_meeting(meeting_id, data)
                elif channel.startswith("org:events:"):
                    org_id = channel.split("org:events:")[1]
                    await self.broadcast_to_org(org_id, data)
            except Exception as e:
                logger.error("Redis pub/sub relay error", error=str(e))


manager = ConnectionManager()
