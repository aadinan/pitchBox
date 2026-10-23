import asyncio
import uuid
from backend.app.core.database import async_session_factory
from backend.app.fixtures.seed_data import get_seed_fixtures
from backend.app.models.turf import Turf

DEFAULT_TURF_ID = uuid.UUID('11111111-2222-3333-4444-555555555555')

async def main():
    fixtures = get_seed_fixtures()
    # Override turf ID to default
    fixtures["turf"].id = DEFAULT_TURF_ID
    for p in fixtures["pitches"]:
        p.turf_id = DEFAULT_TURF_ID
    for s in fixtures["slots"]:
        s.turf_id = DEFAULT_TURF_ID
    for b in fixtures["bookings"]:
        b.turf_id = DEFAULT_TURF_ID
    for v in fixtures["vouchers"]:
        v.turf_id = DEFAULT_TURF_ID
    for e in fixtures["escrow_entries"]:
        e.turf_id = DEFAULT_TURF_ID
    fixtures["balance"].turf_id = DEFAULT_TURF_ID

    async with async_session_factory() as session:
        # Check if already exists
        existing = await session.get(Turf, DEFAULT_TURF_ID)
        if not existing:
            session.add(fixtures["turf"])
            await session.flush()

            for pitch in fixtures["pitches"]:
                session.add(pitch)
            await session.flush()

            for slot in fixtures["slots"]:
                session.add(slot)
            await session.flush()

            for booking in fixtures["bookings"]:
                session.add(booking)
            await session.flush()

            for payment in fixtures["payments"]:
                session.add(payment)

            for voucher in fixtures["vouchers"]:
                session.add(voucher)

            for escrow in fixtures["escrow_entries"]:
                session.add(escrow)

            session.add(fixtures["balance"])
            await session.commit()
            print("Successfully seeded DEFAULT_TURF_ID into database!")
        else:
            print("DEFAULT_TURF_ID already seeded.")

if __name__ == "__main__":
    asyncio.run(main())
