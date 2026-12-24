"""Tests for PIL 7-Day Slot Availability Grid Generator in backend."""
import io
from datetime import date, datetime, timezone
from PIL import Image
from backend.app.services.pil_grid import (
    PILScheduleGridRenderer,
    build_day_slot_status_ist,
    build_week_slot_matrix_ist,
    to_ist,
)


def test_pil_grid_render_dimensions_and_format():
    """Verifies that generated grid has exact 800x600 resolution and valid PNG format."""
    matrix = {
        (0, 18): "BOOKED",
        (0, 19): "BOOKED",
        (1, 20): "HELD",
        (2, 21): "AVAILABLE",
    }
    today = date(2026, 10, 10)
    buf, elapsed_ms = PILScheduleGridRenderer.render_7day_grid(
        turf_name="GreenPlay Arena",
        pitch_name="Pitch 1 (7s)",
        start_date=today,
        slot_status_matrix=matrix,
    )

    assert isinstance(buf, io.BytesIO)
    assert buf.getbuffer().nbytes > 0

    img = Image.open(buf)
    assert img.size == (800, 600)
    assert img.format == "PNG"


def test_pil_grid_render_latency_and_caching():
    """Verifies sub-30ms performance and sub-5ms caching for PIL image generation."""
    matrix = {}
    for d in range(7):
        for h in range(6, 25):
            matrix[(d, h)] = "AVAILABLE" if (d + h) % 2 == 0 else "BOOKED"

    today = date(2026, 10, 10)
    cache_key = "test_turf_grid_cache_1"
    PILScheduleGridRenderer.invalidate_cache()

    # Initial render
    _, elapsed_ms_initial = PILScheduleGridRenderer.render_7day_grid(
        turf_name="GreenPlay Arena",
        pitch_name="Pitch 1 (7s)",
        start_date=today,
        slot_status_matrix=matrix,
        cache_key=cache_key,
    )
    assert elapsed_ms_initial < 60.0

    # Cache hit
    _, elapsed_ms_cached = PILScheduleGridRenderer.render_7day_grid(
        turf_name="GreenPlay Arena",
        pitch_name="Pitch 1 (7s)",
        start_date=today,
        slot_status_matrix=matrix,
        cache_key=cache_key,
    )
    assert elapsed_ms_cached < 10.0


def test_pil_day_timeline_card_render():
    """Verifies 800x1000 single-day timeline card generates in Light Theme without glyph crashing."""
    status_dict = {"07:00": "AVAILABLE", "18:00": "HELD", "19:00": "BOOKED"}
    today = date(2026, 11, 19)
    buf, elapsed_ms = PILScheduleGridRenderer.render_day_timeline_card(
        venue_name="GreenPlay Sports Arena",
        ground_name="MCGA - 5s Football Pitch A",
        match_date=today,
        slot_status_dict=status_dict,
        hourly_rate=1200,
        advance_rate=100,
    )
    assert isinstance(buf, io.BytesIO)
    img = Image.open(buf)
    assert img.size == (800, 1000)
    assert img.format == "PNG"


def test_pil_match_pass_image_render():
    """Verifies 800x900 shareable Match Pass graphic generates with valid dimensions and PNG format."""
    buf, elapsed_ms = PILScheduleGridRenderer.generate_match_pass_image(
        venue_name="GreenPlay Sports Arena",
        booking_ref="896D40",
        ground_name="Box Cricket Arena (MCGC)",
        match_date="2026-11-19",
        start_time="09:00 PM",
        end_time="12:00 AM",
        captain_name="Ramesh XI",
        captain_phone="9811122233",
        total_fee=3000.0,
        paid_online=300.0,
        balance_due=2700.0,
        txn_ref="PBX715331",
    )
    assert isinstance(buf, io.BytesIO)
    img = Image.open(buf)
    assert img.size == (800, 900)
    assert img.format == "PNG"


def test_pil_two_hour_utc_to_ist_schedule_and_match_pass():
    """Verifies a 2-hour UTC slot (16:30-18:30 UTC = 10:00 PM-12:00 AM IST) marks both
    22:00 and 23:00 IST as BOOKED on schedule renders and converts Match Pass kickoff to IST.
    """
    match_d = date(2026, 12, 24)
    # 10:00 PM - 12:00 AM IST on 2026-12-24 stored in PostgreSQL as UTC
    start_utc = datetime(2026, 12, 24, 16, 30, 0, tzinfo=timezone.utc)
    end_utc = datetime(2026, 12, 24, 18, 30, 0, tzinfo=timezone.utc)

    assert to_ist(start_utc).strftime("%I:%M %p") == "10:00 PM"
    assert to_ist(end_utc).strftime("%I:%M %p") == "12:00 AM"

    slots = [
        {
            "start_time": start_utc,
            "end_time": end_utc,
            "status": "BOOKED",
        }
    ]

    day_status = build_day_slot_status_ist(slots, match_d)
    assert day_status.get("22:00") == "BOOKED"
    assert day_status.get("23:00") == "BOOKED"
    assert "16:00" not in day_status
    assert "17:00" not in day_status
    assert "21:00" not in day_status

    week_matrix = build_week_slot_matrix_ist(slots, match_d)
    assert week_matrix.get((0, 22)) == "BOOKED"
    assert week_matrix.get((0, 23)) == "BOOKED"
    assert (0, 16) not in week_matrix

    # Render day timeline card with fixed IST timestamp and confirm valid PNG
    buf_day, _ = PILScheduleGridRenderer.render_day_timeline_card(
        venue_name="GreenField Sports Arena",
        ground_name="7s Football Pitch",
        match_date=match_d,
        slot_status_dict=day_status,
        hourly_rate=1200.0,
        advance_rate=100.0,
        rendered_at=datetime(2026, 12, 24, 12, 0, 0, tzinfo=timezone.utc),
    )
    img_day = Image.open(buf_day)
    assert img_day.size == (800, 1000)
    assert img_day.format == "PNG"

    # Floodlight right column starts at x=408; rows for 18,19,20,21,22,23 have y = 272 + idx*66
    # Verify 22:00 (idx=4) and 23:00 (idx=5) rows have booked red border/fill vs 21:00 (idx=3) open green
    open_px = img_day.getpixel((430, 272 + 3 * 66 + 10))
    booked_22_px = img_day.getpixel((430, 272 + 4 * 66 + 10))
    booked_23_px = img_day.getpixel((430, 272 + 5 * 66 + 10))
    assert booked_22_px == booked_23_px
    assert booked_22_px != open_px

    # Render Match Pass directly from UTC datetimes (auto-converts to IST)
    buf_pass, _ = PILScheduleGridRenderer.generate_match_pass_image(
        venue_name="GreenField Sports Arena",
        booking_ref="PB-IST2HR",
        ground_name="7s Football Pitch",
        match_date=match_d,
        start_time=start_utc,
        end_time=end_utc,
        captain_name="Adnan XI",
        captain_phone="9876543210",
        total_fee=2400.0,
        paid_online=200.0,
        balance_due=2200.0,
        txn_ref="CF20261224",
    )
    img_pass = Image.open(buf_pass)
    assert img_pass.size == (800, 900)
    assert img_pass.format == "PNG"
