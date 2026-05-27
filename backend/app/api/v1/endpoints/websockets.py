"""WebSocket endpoints for real-time meeting and org events."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
import structlog

from app.core.websocket_manager import manager
from app.core.security import decode_access_token

router = APIRouter(tags=["websocket"])
logger = structlog.get_logger()


@router.websocket("/ws/meeting/{meeting_id}")
async def meeting_websocket(
    websocket: WebSocket,
    meeting_id: str,
    token: str = Query(...),
):
    """
    WebSocket for live meeting events:
    - transcript segments (real-time)
    - participant updates
    - meeting status changes
    - AI insight flashes
    """
    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    user_id = payload.get("sub")
    await manager.connect_to_meeting(websocket, meeting_id, user_id)
    logger.info("WS client connected to meeting", meeting_id=meeting_id, user_id=user_id)

    try:
        # Send initial connection ack
        await websocket.send_json({
            "type": "connected",
            "meeting_id": meeting_id,
            "message": "Connected to live meeting feed",
        })

        # Keep connection alive, listen for client messages
        while True:
            data = await websocket.receive_json()
            # Handle ping
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info("WS client disconnected from meeting", meeting_id=meeting_id)
        manager.disconnect_from_meeting(websocket, meeting_id)
    except Exception as e:
        logger.error("WS meeting error", error=str(e))
        manager.disconnect_from_meeting(websocket, meeting_id)


@router.websocket("/ws/org/{org_id}")
async def org_websocket(
    websocket: WebSocket,
    org_id: str,
    token: str = Query(...),
):
    """
    WebSocket for org-wide events:
    - meeting started/completed notifications
    - new action items
    - processing status updates
    """
    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    user_id = payload.get("sub")
    await manager.connect_to_org(websocket, org_id, user_id)

    try:
        await websocket.send_json({
            "type": "connected",
            "org_id": org_id,
        })

        while True:
            data = await websocket.receive_json()
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect_from_org(websocket, org_id, user_id)
    except Exception as e:
        logger.error("WS org error", error=str(e))
        manager.disconnect_from_org(websocket, org_id, user_id)
