"""PitchBox Monday 9:00 AM Automated Auto-Offset Ledger & Financial Reconciliation.
Reconciles platform fee liabilities accrued from full upfront payments.
"""
import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from server.db.session import async_session_factory
from server.db.models import OwnerAutoOffsetLedger, TurfEscrowLedger, Turf

logger = logging.getLogger(__name__)


async def run_monday_audit():
    """Runs automated reconciliation across all active venue ledgers."""
    async with async_session_factory() as session:
        now = datetime.now(timezone.utc)
        
        # 1. Fetch all venues
        stmt = select(Turf)
        result = await session.execute(stmt)
        turfs = result.scalars().all()
        
        for turf in turfs:
            # Query outstanding offsets
            stmt_offsets = (
                select(OwnerAutoOffsetLedger)
                .where(
                    and_(
                        OwnerAutoOffsetLedger.turf_id == turf.id,
                        OwnerAutoOffsetLedger.offset_status == "OUTSTANDING",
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
                    
            await session.commit()
            print(f"[{turf.name}] Reconciled ₹{recovered_amount:.2f}. Remaining dues: ₹{max(0.0, total_dues - recovered_amount):.2f}")


if __name__ == "__main__":
    asyncio.run(run_monday_audit())
