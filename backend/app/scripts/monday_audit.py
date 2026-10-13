"""PitchBox Monday 9:00 AM Automated Auto-Offset Ledger & Financial Reconciliation.

Reconciles platform fee liabilities accrued from full upfront payments.
Offsets outstanding ₹20 platform dues against pending escrow balances.
"""
import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select, and_

from backend.app.core.database import async_session_factory
from backend.app.models.turf import Turf
from backend.app.models.ledger import AutoOffsetLedger, TurfEscrowLedger, TurfBalance

logger = logging.getLogger(__name__)


async def run_monday_audit():
    """Runs automated reconciliation across all active venue ledgers."""
    async with async_session_factory() as session:
        now = datetime.now(timezone.utc)

        # 1. Fetch all venues
        stmt = select(Turf).where(Turf.is_active == True)
        result = await session.execute(stmt)
        turfs = result.scalars().all()

        for turf in turfs:
            # Query outstanding offsets
            stmt_offsets = (
                select(AutoOffsetLedger)
                .where(
                    and_(
                        AutoOffsetLedger.turf_id == turf.id,
                        AutoOffsetLedger.offset_status == "OUTSTANDING",
                    )
                )
            )
            result_offsets = await session.execute(stmt_offsets)
            outstanding_offsets = result_offsets.scalars().all()
            total_dues = sum(float(o.platform_fee_due) for o in outstanding_offsets)

            # Query pending escrow payouts
            stmt_escrow = (
                select(TurfEscrowLedger)
                .where(
                    and_(
                        TurfEscrowLedger.turf_id == turf.id,
                        TurfEscrowLedger.settlement_status == "PENDING_KYC",
                    )
                )
            )
            result_escrow = await session.execute(stmt_escrow)
            escrow_entries = result_escrow.scalars().all()
            total_escrow_owner = sum(float(e.turf_owner_share) for e in escrow_entries)

            logger.info(
                "Venue: %s | Outstanding Platform Dues: ₹%.2f | Escrow Owner Balance: ₹%.2f",
                turf.name, total_dues, total_escrow_owner
            )

            # Reconcile: offset outstanding dues against pending escrow
            recovered_amount = 0.0
            for offset in outstanding_offsets:
                if total_escrow_owner >= float(offset.platform_fee_due):
                    total_escrow_owner -= float(offset.platform_fee_due)
                    offset.offset_status = "RECOVERED"
                    offset.recovered_at = now
                    recovered_amount += float(offset.platform_fee_due)

            # Update TurfBalance record
            bal_stmt = select(TurfBalance).where(TurfBalance.turf_id == turf.id).with_for_update()
            bal_res = await session.execute(bal_stmt)
            bal = bal_res.scalar_one_or_none()
            if bal:
                bal.platform_dues = max(0.0, float(bal.platform_dues) - recovered_amount)
                bal.updated_at = now

            await session.commit()
            print(f"[{turf.name}] Reconciled ₹{recovered_amount:.2f}. Remaining dues: ₹{max(0.0, total_dues - recovered_amount):.2f}")


if __name__ == "__main__":
    asyncio.run(run_monday_audit())
