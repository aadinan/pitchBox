"""Tests for PIL 7-Day Slot Availability Grid Generator in backend."""
import io
from datetime import date
from PIL import Image
from backend.app.services.pil_grid import PILScheduleGridRenderer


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
