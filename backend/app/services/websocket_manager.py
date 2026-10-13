"""PitchBox Real-Time WebSocket Manager for Caretaker Mobile PWA.

Achieves < 300ms UI update broadcast latency across connected ground terminals.
"""
import json
import logging
from typing import Dict, Set, Any
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class CaretakerWebSocketManager:
    """Manages active WebSocket connections partitioned by turf_id."""

    def __init__(self):
        # turf_id -> Set of active WebSocket connections
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, turf_id: str, websocket: WebSocket):
        """Accepts and registers a new caretaker connection."""
        await websocket.accept()
        if turf_id not in self.active_connections:
            self.active_connections[turf_id] = set()
        self.active_connections[turf_id].add(websocket)
        logger.info("Caretaker connected for turf %s. Total: %d", turf_id, len(self.active_connections[turf_id]))

    def disconnect(self, turf_id: str, websocket: WebSocket):
        """Removes a disconnected caretaker client."""
        if turf_id in self.active_connections:
            self.active_connections[turf_id].discard(websocket)
            if not self.active_connections[turf_id]:
                del self.active_connections[turf_id]
        logger.info("Caretaker disconnected from turf %s.", turf_id)

    async def broadcast_event(self, turf_id: str, event_type: str, data: Dict[str, Any]):
        """Broadcasts a slot state event to all connected caretakers of that turf."""
        if turf_id not in self.active_connections:
            return

        payload = {
            "event": event_type,
            "turf_id": turf_id,
            "payload": data,
        }
        dead_connections = set()

        for connection in self.active_connections[turf_id]:
            try:
                await connection.send_text(json.dumps(payload))
            except Exception as e:
                logger.warning("Failed to send WebSocket payload to caretaker: %s", e)
                dead_connections.add(connection)

        for dead in dead_connections:
            self.disconnect(turf_id, dead)


ws_manager = CaretakerWebSocketManager()
