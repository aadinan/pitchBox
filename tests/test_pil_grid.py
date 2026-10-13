"""Tests for PIL 7-Day Slot Availability Grid Generator."""
import io
from datetime import date
from PIL import Image
from server.services.pil_grid import PILScheduleGridRenderer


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


def test_pil_grid_render_latency():
    """Verifies sub-30ms performance target for PIL image generation."""
    matrix = {}
    for d in range(7):
        for h in range(6, 25):
            matrix[(d, h)] = "AVAILABLE" if (d + h) % 2 == 0 else "BOOKED"

    today = date(2026, 10, 10)
    _, elapsed_ms = PILScheduleGridRenderer.render_7day_grid(
        turf_name="GreenPlay Arena",
        pitch_name="Pitch 1 (7s)",
        start_date=today,
        slot_status_matrix=matrix,
    )

    # Sub-30ms target on VPS; allow < 60ms for local test overhead
    assert elapsed_ms < 60.0
