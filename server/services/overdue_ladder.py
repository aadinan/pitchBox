"""PitchBox 4-Stage Overdue Check-In Protocol & Ladder Engine."""
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from server.db.models import Booking, TurfSlot
from server.services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)


class OverdueLadderMonitor:
    """Evaluates upcoming and active matches against the 4-stage overdue ladder."""

    @classmethod
    async def evaluate_overdue_matches(
        cls,
        session: AsyncSession,
        current_time: datetime,
    ) -> List[Dict[str, Any]]:
        """Evaluates all booked slots past kickoff time without check-in.
        Stages:
        - T0 to T+5m: On ground check-in window
        - T+5m to T+10m: Stage 1 SOS ([📞 Call Captain])
        - T+10m to T+15m: Stage 2 Mandatory Prompt ([📞 Second Call Attempt]) -> Auto-release
        - T+15m+: Final in-transit resolution
        """
        stmt = (
            select(Booking, TurfSlot)
            .join(TurfSlot, Booking.slot_id == TurfSlot.slot_id)
            .where(
                and_(
                    TurfSlot.status == "BOOKED",
                    Booking.checkin_status == "PENDING",
                    TurfSlot.start_time <= current_time,
                )
            )
        )
        result = await session.execute(stmt)
        rows = result.all()

        actions = []
        for booking, slot in rows:
            elapsed_minutes = (current_time - slot.start_time).total_seconds() / 60.0

            # Stage 1: T+5m
            if 5.0 <= elapsed_minutes < 10.0:
                actions.append({
                    "booking_id": str(booking.id),
                    "stage": 1,
                    "action": "PROMPT_FIRST_CALL",
                    "elapsed": int(elapsed_minutes),
                })
                await ws_manager.broadcast_event(
                    turf_id=str(slot.turf_id),
                    event_type="OVERDUE_LADDER_STAGE_1",
                    data={
                        "booking_id": str(booking.id),
                        "booking_ref": booking.booking_ref,
                        "customer_phone": booking.customer_phone,
                        "overdue_minutes": int(elapsed_minutes),
                    },
                )

            # Stage 2: T+10m
            elif 10.0 <= elapsed_minutes < 15.0:
                actions.append({
                    "booking_id": str(booking.id),
                    "stage": 2,
                    "action": "PROMPT_SECOND_CALL_OR_RELEASE",
                    "elapsed": int(elapsed_minutes),
                })
                await ws_manager.broadcast_event(
                    turf_id=str(slot.turf_id),
                    event_type="OVERDUE_LADDER_STAGE_2",
                    data={
                        "booking_id": str(booking.id),
                        "booking_ref": booking.booking_ref,
                        "customer_phone": booking.customer_phone,
                        "overdue_minutes": int(elapsed_minutes),
                    },
                )

            # Stage 3: Auto-Release past T+15m if ghosted
            elif elapsed_minutes >= 15.0 and booking.checkin_status != "IN_TRANSIT":
                slot.status = "AVAILABLE"
                booking.checkin_status = "NO_SHOW"
                actions.append({
                    "booking_id": str(booking.id),
                    "stage": 3,
                    "action": "AUTO_RELEASE_FLASH_FILL",
                    "elapsed": int(elapsed_minutes),
                })
                await ws_manager.broadcast_event(
                    turf_id=str(slot.turf_id),
                    event_type="SLOT_RELEASED",
                    data={
                        "slot_id": str(slot.slot_id),
                        "reason": "NO_SHOW_FORFEIT",
                    },
                )

        await session.commit()
        return actions
