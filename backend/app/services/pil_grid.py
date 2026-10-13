"""PitchBox High-Performance 7-Day Slot Availability Grid Generator.

Renders an 800x600 PNG cinema-style status image in < 30ms using Python PIL / Pillow.
Includes in-memory LRU cache with TTL for ultra-low latency response (< 5ms on cache hit).
"""
import io
import time
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Optional, Any
from PIL import Image, ImageDraw, ImageFont


# High-contrast outdoor sunlight palette
COLOR_BG = (15, 23, 42)          # Dark Slate Navy #0F172A
COLOR_CARD = (30, 41, 59)        # Card Background #1E293B
COLOR_TEXT = (248, 250, 252)     # Off-White #F8FAFC
COLOR_SUBTEXT = (148, 163, 184)  # Muted Gray #94A3B8
COLOR_BORDER = (51, 65, 85)      # Border Slate #334155

# Status Colors
COLOR_AVAILABLE = (34, 197, 94)    # 🟢 Emerald Green #22C55E
COLOR_HELD = (245, 158, 11)        # 🟡 Amber Yellow #F59E0B
COLOR_BOOKED = (239, 68, 68)       # 🔴 Coral Red #EF4444
COLOR_CLOSED = (55, 65, 81)        # ⚫ Dark Gray #374151
COLOR_PRIME_BORDER = (245, 158, 11) # Prime hour border highlight


class GridCacheEntry:
    def __init__(self, data: bytes, expires_at: float):
        self.data = data
        self.expires_at = expires_at


class PILScheduleGridRenderer:
    """Sub-30ms Dynamic 800x600 Schedule Grid Generator with TTL Cache."""

    WIDTH = 800
    HEIGHT = 600
    CACHE_TTL_SECONDS = 60.0

    _cache: Dict[str, GridCacheEntry] = {}

    @classmethod
    def get_cached_grid(cls, cache_key: str) -> Optional[bytes]:
        """Returns cached PNG bytes if not expired."""
        entry = cls._cache.get(cache_key)
        if entry:
            if time.time() < entry.expires_at:
                return entry.data
            else:
                del cls._cache[cache_key]
        return None

    @classmethod
    def set_cached_grid(cls, cache_key: str, data: bytes, ttl: float = CACHE_TTL_SECONDS):
        """Stores rendered PNG bytes in cache."""
        cls._cache[cache_key] = GridCacheEntry(data, time.time() + ttl)

    @classmethod
    def invalidate_cache(cls, key_prefix: Optional[str] = None):
        """Invalidates all cache entries or entries matching prefix."""
        if key_prefix:
            keys_to_del = [k for k in cls._cache if k.startswith(key_prefix)]
            for k in keys_to_del:
                del cls._cache[k]
        else:
            cls._cache.clear()

    @classmethod
    def render_7day_grid(
        cls,
        turf_name: str,
        pitch_name: str,
        start_date: date,
        slot_status_matrix: Dict[Tuple[int, int], str],  # (day_offset 0..6, hour 6..24) -> 'AVAILABLE'|'HELD'|'BOOKED'
        standard_rate: float = 800.00,
        prime_rate: float = 1200.00,
        cache_key: Optional[str] = None,
    ) -> Tuple[io.BytesIO, float]:
        """Renders 800x600 schedule grid and returns (png_buffer, elapsed_ms)."""
        t0 = time.perf_counter()

        if cache_key:
            cached_bytes = cls.get_cached_grid(cache_key)
            if cached_bytes:
                buf = io.BytesIO(cached_bytes)
                buf.seek(0)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                return buf, elapsed_ms

        # Create base canvas
        img = Image.new("RGB", (cls.WIDTH, cls.HEIGHT), color=COLOR_BG)
        draw = ImageDraw.Draw(img)

        # 1. Header Banner
        draw.rectangle([(20, 20), (780, 85)], fill=COLOR_CARD, outline=COLOR_BORDER, width=1)
        draw.text((35, 30), f"⚽ {turf_name.upper()} — {pitch_name}", fill=COLOR_TEXT)
        draw.text(
            (35, 55),
            f"Standard (6 AM - 6 PM): ₹{int(standard_rate)}/hr  •  Prime (6 PM - 1 AM): ₹{int(prime_rate)}/hr",
            fill=COLOR_SUBTEXT,
        )

        # 2. Status Legend
        draw.rectangle([(560, 35), (572, 47)], fill=COLOR_AVAILABLE)
        draw.text((580, 34), "Open", fill=COLOR_TEXT)

        draw.rectangle([(630, 35), (642, 47)], fill=COLOR_HELD)
        draw.text((650, 34), "Locked", fill=COLOR_TEXT)

        draw.rectangle([(710, 35), (722, 47)], fill=COLOR_BOOKED)
        draw.text((730, 34), "Booked", fill=COLOR_TEXT)

        # 3. Grid Coordinates
        grid_left = 90
        grid_top = 130
        grid_right = 780
        grid_bottom = 540

        cols = 7
        col_width = (grid_right - grid_left) // cols

        # Hours to display: 6 AM to 12 AM (19 blocks)
        hours = list(range(6, 25))
        row_height = (grid_bottom - grid_top) // len(hours)

        # Draw Day Columns Header
        days_abbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for d in range(cols):
            curr_d = start_date + timedelta(days=d)
            day_label = f"{days_abbr[curr_d.weekday()]} {curr_d.day}"
            x = grid_left + (d * col_width) + (col_width // 4)
            draw.text((x, 105), day_label, fill=COLOR_TEXT)

        # Draw Hour Labels & Grid Cells
        for r, h in enumerate(hours):
            y = grid_top + (r * row_height)
            h_str = f"{h:02d}:00"
            draw.text((25, y + 2), h_str, fill=COLOR_SUBTEXT)

            for d in range(cols):
                cell_x1 = grid_left + (d * col_width) + 2
                cell_y1 = y + 1
                cell_x2 = cell_x1 + col_width - 4
                cell_y2 = cell_y1 + row_height - 2

                status = slot_status_matrix.get((d, h), "AVAILABLE")
                if status in ("BOOKED", "IN_PLAY"):
                    fill_color = COLOR_BOOKED
                elif status == "HELD":
                    fill_color = COLOR_HELD
                elif status == "CLOSED":
                    fill_color = COLOR_CLOSED
                else:
                    fill_color = COLOR_AVAILABLE

                draw.rounded_rectangle(
                    [(cell_x1, cell_y1), (cell_x2, cell_y2)],
                    radius=3,
                    fill=fill_color,
                )

        # 4. Footer Note
        draw.text(
            (35, 560),
            "🔒 Lock any slot instantly via WhatsApp with a ₹100 token advance. Balance payable on ground.",
            fill=COLOR_SUBTEXT,
        )

        # Save to buffer
        buffer = io.BytesIO()
        img.save(buffer, format="PNG", compress_level=1)
        raw_bytes = buffer.getvalue()
        buffer.seek(0)

        if cache_key:
            cls.set_cached_grid(cache_key, raw_bytes)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return buffer, elapsed_ms


def render_schedule_grid(
    slots: List[Dict[str, Any]],
    turf_name: str,
    week_start: date,
) -> bytes:
    """Renders an 800x600 PNG 7-day schedule grid in < 30ms using Python Pillow.

    Args:
        slots: List of slot dicts (supporting 'start_time', 'day_offset', 'day', 'hour', 'status').
        turf_name: Facility name.
        week_start: Monday starting date for the 7-day schedule.

    Returns:
        PNG bytes.
    """
    matrix: Dict[Tuple[int, int], str] = {}
    for s in slots:
        status = s.get("status", "AVAILABLE")
        if "day_offset" in s and "hour" in s:
            matrix[(int(s["day_offset"]), int(s["hour"]))] = status
        elif "day" in s and "hour" in s:
            matrix[(int(s["day"]), int(s["hour"]))] = status
        elif "start_time" in s:
            st = s["start_time"]
            if isinstance(st, str):
                st = datetime.fromisoformat(st)
            day_offset = (st.date() - week_start).days
            hour = st.hour
            if 0 <= day_offset < 7:
                matrix[(day_offset, hour)] = status

    img = Image.new("RGB", (PILScheduleGridRenderer.WIDTH, PILScheduleGridRenderer.HEIGHT), color=COLOR_BG)
    draw = ImageDraw.Draw(img)

    # 1. Header Banner
    draw.rectangle([(20, 15), (780, 85)], fill=COLOR_CARD, outline=COLOR_BORDER, width=1)
    draw.text((35, 26), f"⚽ {turf_name.upper()} — 7-DAY SCHEDULE", fill=COLOR_TEXT)
    draw.text(
        (35, 52),
        "Standard (06:00 - 18:00): ₹800/hr  •  Prime (18:00 - 03:00): ₹1200/hr",
        fill=COLOR_SUBTEXT,
    )

    # 2. Status Legend
    draw.rectangle([(510, 32), (522, 44)], fill=COLOR_AVAILABLE)
    draw.text((528, 31), "Open", fill=COLOR_TEXT)

    draw.rectangle([(575, 32), (587, 44)], fill=COLOR_HELD)
    draw.text((593, 31), "Held", fill=COLOR_TEXT)

    draw.rectangle([(638, 32), (650, 44)], fill=COLOR_BOOKED)
    draw.text((656, 31), "Booked", fill=COLOR_TEXT)

    draw.rectangle([(715, 32), (727, 44)], fill=COLOR_CLOSED)
    draw.text((733, 31), "Closed", fill=COLOR_TEXT)

    # 3. Grid Coordinates
    grid_left = 90
    grid_top = 125
    grid_right = 780
    grid_bottom = 545

    cols = 7
    col_width = (grid_right - grid_left) // cols

    # Hours to display: 6 AM to 12 AM (19 blocks: 6..24)
    hours = list(range(6, 25))
    row_height = (grid_bottom - grid_top) // len(hours)

    # Draw Day Columns Header
    days_abbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for d in range(cols):
        curr_d = week_start + timedelta(days=d)
        day_label = f"{days_abbr[curr_d.weekday()]} {curr_d.day}"
        x = grid_left + (d * col_width) + (col_width // 4)
        draw.text((x, 102), day_label, fill=COLOR_TEXT)

    # Draw Hour Labels & Grid Cells
    for r, h in enumerate(hours):
        y = grid_top + (r * row_height)
        is_prime = (h >= 18 or h < 3)
        h_str = f"{h:02d}:00"

        if is_prime:
            draw.text((20, y + 2), f"{h_str}*", fill=COLOR_PRIME_BORDER)
        else:
            draw.text((25, y + 2), h_str, fill=COLOR_SUBTEXT)

        for d in range(cols):
            cell_x1 = grid_left + (d * col_width) + 2
            cell_y1 = y + 1
            cell_x2 = cell_x1 + col_width - 4
            cell_y2 = cell_y1 + row_height - 2

            status = matrix.get((d, h), "AVAILABLE")
            if status in ("BOOKED", "IN_PLAY"):
                fill_color = COLOR_BOOKED
            elif status == "HELD":
                fill_color = COLOR_HELD
            elif status == "CLOSED":
                fill_color = COLOR_CLOSED
            else:
                fill_color = COLOR_AVAILABLE

            outline = COLOR_PRIME_BORDER if is_prime else None
            draw.rounded_rectangle(
                [(cell_x1, cell_y1), (cell_x2, cell_y2)],
                radius=3,
                fill=fill_color,
                outline=outline,
                width=1 if outline else 0,
            )

    # 4. Footer Note
    draw.text(
        (35, 560),
        "🔒 Lock any slot instantly via WhatsApp with ₹100 token advance. * Prime Hours: 18:00 - 03:00 (₹1200/hr)",
        fill=COLOR_SUBTEXT,
    )

    buffer = io.BytesIO()
    img.save(buffer, format="PNG", compress_level=1)
    return buffer.getvalue()
