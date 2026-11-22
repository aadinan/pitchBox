"""PitchBox Monday 9:00 AM Automated Auto-Offset Ledger & Financial Reconciliation.

Reconciles platform fee liabilities accrued from full upfront payments.
Offsets outstanding ₹20 platform dues against pending escrow balances.
Implements PB-PASSA-03: Pure Decimal financial arithmetic & explicit escrow row settlement.
"""
import asyncio
import logging
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import select, and_

from backend.app.core.database import async_session_factory
from backend.app.models.turf import Turf
from backend.app.models.ledger import AutoOffsetLedger, TurfEscrowLedger, TurfBalance

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")


async def run_monday_audit():
    """Runs automated reconciliation across all active venue ledgers."""
    async with async_session_factory() as session:
        now = datetime.now(timezone.utc)

        # 1. Fetch all venues
        stmt = select(Turf)
        result = await session.execute(stmt)
        turfs = result.scalars().all()

        for turf in turfs:
            # Query outstanding offsets locked for update
            stmt_offsets = (
                select(AutoOffsetLedger)
                .where(
                    and_(
                        AutoOffsetLedger.turf_id == turf.id,
                        AutoOffsetLedger.offset_status == "OUTSTANDING",
                    )
                )
                .order_by(AutoOffsetLedger.created_at.asc())
                .with_for_update()
            )
            result_offsets = await session.execute(stmt_offsets)
            outstanding_offsets = result_offsets.scalars().all()
            total_dues = sum(
                (Decimal(str(o.platform_fee_due)) for o in outstanding_offsets),
                start=ZERO,
            )

            # Query pending escrow payouts locked for update
            stmt_escrow = (
                select(TurfEscrowLedger)
                .where(
                    and_(
                        TurfEscrowLedger.turf_id == turf.id,
                        TurfEscrowLedger.settlement_status == "PENDING_KYC",
                    )
                )
                .order_by(TurfEscrowLedger.created_at.asc())
                .with_for_update()
            )
            result_escrow = await session.execute(stmt_escrow)
            escrow_entries = list(result_escrow.scalars().all())
            total_escrow_owner = sum(
                (Decimal(str(e.turf_owner_share)) for e in escrow_entries),
                start=ZERO,
            )

            logger.info(
                "Venue: %s | Outstanding Platform Dues: ₹%s | Escrow Owner Balance: ₹%s",
                turf.name,
                f"{total_dues:.2f}",
                f"{total_escrow_owner:.2f}",
            )

            # Reconcile: offset outstanding dues against pending escrow entries
            recovered_amount = ZERO
            escrow_pool = [
                {
                    "entry": e,
                    "remaining": Decimal(str(e.turf_owner_share)),
                    "touched": False,
                }
                for e in escrow_entries
                if Decimal(str(e.turf_owner_share)) > ZERO
            ]

            for offset in outstanding_offsets:
                fee_due = Decimal(str(offset.platform_fee_due))
                available_escrow = sum(
                    (item["remaining"] for item in escrow_pool), start=ZERO
                )

                if available_escrow >= fee_due:
                    needed = fee_due
                    source_booking_id = None

                    for item in escrow_pool:
                        if item["remaining"] <= ZERO:
                            continue

                        if source_booking_id is None:
                            source_booking_id = item["entry"].booking_id

                        deduct = min(item["remaining"], needed)
                        item["remaining"] -= deduct
                        item["touched"] = True
                        needed -= deduct

                        if needed == ZERO:
                            break

                    offset.offset_status = "RECOVERED"
                    offset.recovered_at = now
                    if hasattr(offset, "recovered_from_booking_id"):
                        offset.recovered_from_booking_id = source_booking_id

                    recovered_amount += fee_due

            # Mark consumed TurfEscrowLedger rows as OFFSET_RECOVERED
            for item in escrow_pool:
                if item["touched"]:
                    escrow_entry = item["entry"]
                    escrow_entry.turf_owner_share = item["remaining"]
                    escrow_entry.settlement_status = "OFFSET_RECOVERED"
                    escrow_entry.settled_at = now

            # Update TurfBalance record
            bal_stmt = (
                select(TurfBalance)
                .where(TurfBalance.turf_id == turf.id)
                .with_for_update()
            )
            bal_res = await session.execute(bal_stmt)
            bal = bal_res.scalar_one_or_none()
            if bal:
                current_dues = Decimal(str(bal.platform_dues))
                bal.platform_dues = max(ZERO, current_dues - recovered_amount)
                if hasattr(bal, "pending_escrow_balance"):
                    current_escrow = Decimal(str(bal.pending_escrow_balance))
                    bal.pending_escrow_balance = max(ZERO, current_escrow - recovered_amount)
                bal.updated_at = now

            await session.commit()
            remaining_dues = max(ZERO, total_dues - recovered_amount)
            print(
                f"[{turf.name}] Reconciled ₹{recovered_amount:.2f}. "
                f"Remaining dues: ₹{remaining_dues:.2f}"
            )


if __name__ == "__main__":
    asyncio.run(run_monday_audit())
