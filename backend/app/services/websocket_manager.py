"""PitchBox Real-Time WebSocket Manager for Caretaker Mobile PWA.

Achieves < 300ms UI update broadcast latency across connected ground terminals.
"""
import json
import logging
from typing import Dict, Set, Any, Optional, List
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class CaretakerWebSocketManager:
    """Manages active WebSocket connections partitioned by turf_id and scoped by assigned grounds."""

    def __init__(self):
        # turf_id -> Set of active WebSocket connections
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # WebSocket -> {"turf_id": str, "assigned_grounds": Optional[Set[str]]}
        self.connection_meta: Dict[WebSocket, Dict[str, Any]] = {}

    @staticmethod
    def _normalize_ground(value: Any) -> Optional[str]:
        """Normalizes a ground identifier for consistent comparison."""
        if value is None:
            return None
        normalized = str(value).strip().lower()
        return normalized or None

    @classmethod
    def _extract_event_ground(cls, data: Dict[str, Any]) -> Optional[str]:
        """Extracts and normalizes the ground identifier from event data."""
        if not isinstance(data, dict):
            return None
        for key in ("ground_id", "ground", "ground_code"):
            normalized = cls._normalize_ground(data.get(key))
            if normalized:
                return normalized
        return None

    @classmethod
    def _is_ground_permitted(cls, assigned_grounds: Set[str], event_ground: str) -> bool:
        """Determines if an event ground falls within the staff member's assigned grounds."""
        norm_ev = event_ground.lower()
        norm_assigned = {g.lower() for g in assigned_grounds}
        if "full_7s" in norm_assigned:
            norm_assigned.update({"mcga", "mcgb"})

        if norm_ev == "full_7s":
            # Event touches both MCGA and MCGB
            return bool({"mcga", "mcgb"}.intersection(norm_assigned)) or "full_7s" in norm_assigned
        return norm_ev in norm_assigned

    async def connect(
        self,
        turf_id: str,
        websocket: WebSocket,
        assigned_grounds: Optional[List[str]] = None,
    ):
        """Accepts and registers a new caretaker connection with optional ground scoping."""
        turf_key = str(turf_id)
        await websocket.accept()
        if turf_key not in self.active_connections:
            self.active_connections[turf_key] = set()
        self.active_connections[turf_key].add(websocket)

        normalized_grounds = (
            {
                norm
                for ground in assigned_grounds
                if (norm := self._normalize_ground(ground))
            }
            if assigned_grounds is not None
            else None
        )
        self.connection_meta[websocket] = {
            "turf_id": turf_key,
            "assigned_grounds": normalized_grounds,
        }
        logger.info(
            "Caretaker connected for turf %s (grounds=%s). Total: %d",
            turf_key,
            sorted(normalized_grounds) if normalized_grounds is not None else "all",
            len(self.active_connections[turf_key]),
        )

    def disconnect(self, turf_id: str, websocket: WebSocket):
        """Removes a disconnected caretaker client and its metadata."""
        turf_key = str(turf_id)
        if turf_key in self.active_connections:
            self.active_connections[turf_key].discard(websocket)
            if not self.active_connections[turf_key]:
                del self.active_connections[turf_key]
        self.connection_meta.pop(websocket, None)
        logger.info("Caretaker disconnected from turf %s.", turf_key)

    async def broadcast_event(self, turf_id: str, event_type: str, data: Dict[str, Any]):
        """Broadcasts a slot state event to matching connected caretakers of that turf."""
        turf_key = str(turf_id)
        connections = self.active_connections.get(turf_key)
        if not connections:
            return

        event_ground = self._extract_event_ground(data)
        payload = {
            "event": event_type,
            "event_type": event_type,
            "turf_id": turf_key,
            "payload": data,
            "data": data,
        }
        serialized_payload = json.dumps(payload, default=str)
        dead_connections = set()

        for connection in list(connections):
            meta = self.connection_meta.get(connection, {})
            assigned_grounds = meta.get("assigned_grounds")
            if assigned_grounds is not None and event_ground:
                if not self._is_ground_permitted(assigned_grounds, event_ground):
                    continue

            try:
                await connection.send_text(serialized_payload)
            except Exception as e:
                logger.warning("Failed to send WebSocket payload to caretaker: %s", e)
                dead_connections.add(connection)

        for dead in dead_connections:
            self.disconnect(turf_key, dead)

    async def broadcast_slot_update(
        self,
        turf_id: Any,
        slot_id: Any,
        status: str,
        hold_expires_at: Optional[Any] = None,
        customer_phone: Optional[str] = None,
        ground_id: Optional[str] = None,
    ):
        """Broadcasts a standardized slot state update to connected caretakers."""
        data = {
            "slot_id": str(slot_id),
            "status": status,
            "hold_expires_at": hold_expires_at,
            "customer_phone": customer_phone,
        }
        if ground_id:
            data["ground_id"] = ground_id
        await self.broadcast_event(
            turf_id=str(turf_id),
            event_type="SLOT_HELD" if status == "HELD" else "SLOT_UPDATE",
            data=data,
        )


ws_manager = CaretakerWebSocketManager()
