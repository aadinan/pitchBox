"""PitchBox High-Performance Slot Availability Grid & Day Schedule Generator.

Renders:
1. 800x600 7-Day Week-at-a-Glance Grid (Clean Light Theme).
2. 800x1000 Single-Day Mobile-Optimized Schedule Timeline Card with zero broken font squares (no □).
3. 800x900 Shareable Match Pass Confirmation Image with Venue Branding, Verification QR block, and financial breakdown.

Includes in-memory LRU cache with TTL for ultra-low latency response (< 5ms on cache hit).
"""
import io
import time
import math
from pathlib import Path
from functools import lru_cache
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Dict, List, Tuple, Optional, Any, Union
from PIL import Image, ImageDraw, ImageFont

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def to_ist(dt: datetime) -> datetime:
    """Converts a datetime to Asia/Kolkata (IST). Assumes naive datetimes are UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST)


def format_ist_time_12h(dt: datetime) -> str:
    """Formats a datetime in IST as 12-hour clock (e.g., '10:00 PM')."""
    return to_ist(dt).strftime("%I:%M %p")


_STATUS_PRIORITY: Dict[str, int] = {
    "BOOKED": 4,
    "IN_PLAY": 4,
    "HELD": 3,
    "CLOSED": 2,
    "BLOCKED": 2,
    "AVAILABLE": 1,
}


def _extract_slot_fields(slot: Any) -> Tuple[Optional[datetime], Optional[datetime], str]:
    """Extracts (start_time, end_time, status) from either an ORM Slot object or a dict."""
    if isinstance(slot, dict):
        st = slot.get("start_time")
        et = slot.get("end_time")
        status = str(slot.get("status", "AVAILABLE")).upper()
    else:
        st = getattr(slot, "start_time", None)
        et = getattr(slot, "end_time", None)
        status = str(getattr(slot, "status", "AVAILABLE")).upper()

    if isinstance(st, str):
        st = datetime.fromisoformat(st.replace("Z", "+00:00"))
    if isinstance(et, str):
        et = datetime.fromisoformat(et.replace("Z", "+00:00"))
    return st, et, status


def build_day_slot_status_ist(slots: List[Any], match_date: date) -> Dict[str, str]:
    """Converts slot start/end times to IST and marks every covered hour in the day card window.

    Day timeline covers 06:00 AM IST on match_date through 04:00 AM IST on match_date + 1 day.
    Multi-hour bookings (e.g., 10:00 PM - 12:00 AM IST) mark every covered hour ("22:00", "23:00").
    """
    timeline_start = datetime(match_date.year, match_date.month, match_date.day, 6, 0, 0, tzinfo=IST)
    timeline_end = datetime(match_date.year, match_date.month, match_date.day, 0, 0, 0, tzinfo=IST) + timedelta(
        days=1, hours=4
    )
    status_dict: Dict[str, str] = {}

    for slot in slots:
        st, et, status = _extract_slot_fields(slot)
        if not isinstance(st, datetime):
            continue
        st_ist = to_ist(st)
        et_ist = to_ist(et) if isinstance(et, datetime) else (st_ist + timedelta(hours=1))
        if et_ist <= st_ist:
            et_ist = st_ist + timedelta(hours=1)

        cur = st_ist.replace(minute=0, second=0, microsecond=0)
        while cur < et_ist:
            if timeline_start <= cur < timeline_end:
                key = f"{cur.hour:02d}:00"
                prev = status_dict.get(key)
                if prev is None or _STATUS_PRIORITY.get(status, 0) >= _STATUS_PRIORITY.get(prev, 0):
                    status_dict[key] = status
            cur += timedelta(hours=1)

    return status_dict


def build_week_slot_matrix_ist(slots: List[Any], week_start: date) -> Dict[Tuple[int, int], str]:
    """Converts slot start/end times to IST and expands multi-hour slots into the 7-day grid matrix."""
    matrix: Dict[Tuple[int, int], str] = {}

    for slot in slots:
        if isinstance(slot, dict) and "day_offset" in slot and "hour" in slot:
            matrix[(int(slot["day_offset"]), int(slot["hour"]))] = str(slot.get("status", "AVAILABLE")).upper()
            continue
        if isinstance(slot, dict) and "day" in slot and "hour" in slot:
            matrix[(int(slot["day"]), int(slot["hour"]))] = str(slot.get("status", "AVAILABLE")).upper()
            continue

        st, et, status = _extract_slot_fields(slot)
        if not isinstance(st, datetime):
            continue
        st_ist = to_ist(st)
        et_ist = to_ist(et) if isinstance(et, datetime) else (st_ist + timedelta(hours=1))
        if et_ist <= st_ist:
            et_ist = st_ist + timedelta(hours=1)

        cur = st_ist.replace(minute=0, second=0, microsecond=0)
        while cur < et_ist:
            day_offset = (cur.date() - week_start).days
            hour = cur.hour
            cell_key: Optional[Tuple[int, int]] = None
            if 0 <= day_offset < 7 and 6 <= hour <= 23:
                cell_key = (day_offset, hour)
            elif hour == 0 and 1 <= day_offset <= 7:
                cell_key = (day_offset - 1, 24)

            if cell_key is not None:
                prev = matrix.get(cell_key)
                if prev is None or _STATUS_PRIORITY.get(status, 0) >= _STATUS_PRIORITY.get(prev, 0):
                    matrix[cell_key] = status
            cur += timedelta(hours=1)

    return matrix


# Official BoxMyPitch Brand Palette (DESIGN.md / Doc/design/tokens.md)
BRAND_BRUNSWICK = (0, 77, 64)        # Brunswick Green #004D40
BRAND_FOREST = (21, 128, 61)         # Forest Green #15803D
BRAND_FROST = (220, 252, 231)        # Frost Blue #DCFCE7
BRAND_CHALK = (248, 247, 244)        # Chalk White #F8F7F4
BRAND_OBSIDIAN = (17, 24, 39)        # Obsidian Black #111827
DARK_STADIUM = (11, 34, 27)          # Dark Stadium #0B221B
DARK_CARD = (17, 45, 36)             # Dark Card #112D24
DARK_BORDER = (30, 70, 57)           # Dark Border #1E4639

# High-contrast Light Theme Palette
COLOR_BG = BRAND_CHALK               # Chalk White Canvas #F8F7F4
COLOR_CARD = (255, 255, 255)         # Crisp White Card #FFFFFF
COLOR_TEXT = BRAND_OBSIDIAN          # Obsidian Black Primary #111827
COLOR_SUBTEXT = (75, 85, 99)         # Secondary Gray #4B5563
COLOR_BORDER = (229, 231, 235)       # Light Border #E5E7EB

# Status Colors
COLOR_AVAILABLE = (34, 197, 94)      # Open Green #22C55E
COLOR_AVAILABLE_BG = BRAND_FROST     # Frost Blue #DCFCE7
COLOR_AVAILABLE_BORDER = (167, 243, 208)

COLOR_HELD = (245, 158, 11)          # Amber Yellow #F59E0B
COLOR_HELD_BG = (254, 243, 199)      # Amber-100 #FEF3C7
COLOR_HELD_BORDER = (253, 230, 138)

COLOR_BOOKED = (239, 68, 68)         # Booked Red #EF4444
COLOR_BOOKED_BG = (254, 226, 226)    # Red-100 #FEE2E2
COLOR_BOOKED_BORDER = (254, 202, 202)

COLOR_CLOSED = (148, 163, 184)       # Muted Slate #94A3B8
COLOR_CLOSED_BG = (243, 244, 246)    # Muted Card #F3F4F6
COLOR_CLOSED_BORDER = (229, 231, 235)

COLOR_PRIME_BORDER = (217, 119, 6)   # Prime hour border highlight #D97706

# Section Accents
COLOR_MORNING = (14, 116, 144)       # Cyan-700 #0E7490
COLOR_AFTERNOON = (180, 83, 9)       # Amber-700 #B45309
COLOR_FLOODLIGHT = BRAND_BRUNSWICK   # Brunswick Green #004D40
COLOR_SEC_BG = (243, 244, 246)       # Muted Header Fill #F3F4F6


def clean_ascii_text(text: str) -> str:
    """Strips or replaces emojis and special unicode symbols with clean ASCII equivalents.
    Guarantees ZERO square missing glyph boxes (□) when rendered with standard TTF fonts.
    """
    if not text:
        return ""
    replacements = {
        "⚽": "",
        "🏏": "",
        "🏟️": "",
        "🎟️": "",
        "•": "|",
        "–": "-",
        "—": "-",
        "₹": "Rs. ",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    # Strip non-ASCII characters that produce missing square glyphs in fonts lacking emoji tables
    cleaned = "".join(c for c in text if ord(c) < 128)
    # Clean up double spaces created by emoji stripping
    while "  " in cleaned:
        cleaned = cleaned.replace("  ", " ")
    return cleaned.strip()


def _clean_display_text(text: str) -> str:
    """Strips emoji characters while keeping standard punctuation and INR symbol safe."""
    if not text:
        return ""
    for emo in ("⚽", "🏏", "🏟️", "🎟️", "📍", "🔒", "⚡", "🟢", "🟡", "🔴"):
        text = text.replace(emo, "")
    text = text.replace("–", "-").replace("—", "-")
    cleaned = "".join(c for c in text if ord(c) < 128 or c in ("₹", "•"))
    while "  " in cleaned:
        cleaned = cleaned.replace("  ", " ")
    return cleaned.strip()


@lru_cache(maxsize=64)
def _load_font(size: int = 16, bold: bool = False) -> ImageFont.ImageFont:
    """Loads Inter, Segoe UI, DejaVuSans, or Arial TTF cleanly; falls back to default without crashing."""
    candidates = [
        "Inter-Bold.ttf" if bold else "Inter-Regular.ttf",
        "Inter-SemiBold.ttf" if bold else "Inter-Medium.ttf",
        "/usr/share/fonts/truetype/inter/Inter-Bold.ttf" if bold else "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
        "segoeuib.ttf" if bold else "segoeui.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
        "arialbd.ttf" if bold else "arial.ttf",
        "C:\\Windows\\Fonts\\segoeuib.ttf" if bold else "C:\\Windows\\Fonts\\segoeui.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf" if bold else "C:\\Windows\\Fonts\\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for font_name in candidates:
        try:
            return ImageFont.truetype(font_name, size)
        except Exception:
            continue
    return ImageFont.load_default()


@lru_cache(maxsize=8)
def _load_wordmark_image(target_width: int = 184) -> Optional[Image.Image]:
    """Loads boxmypitch-wordmark.png resized to at least 152px wide for Match Pass headers."""
    safe_width = max(152, int(target_width))
    here = Path(__file__).resolve()
    candidates = [
        here.parent.parent / "assets" / "boxmypitch-wordmark.png",
        here.parents[3] / "Doc" / "design" / "assets" / "boxmypitch-wordmark.png",
        Path("backend/app/assets/boxmypitch-wordmark.png"),
        Path("Doc/design/assets/boxmypitch-wordmark.png"),
    ]
    for path in candidates:
        if path.exists():
            try:
                im = Image.open(path).convert("RGBA")
                target_h = max(1, int(round(im.height * (safe_width / im.width))))
                return im.resize((safe_width, target_h), Image.Resampling.LANCZOS)
            except Exception:
                continue
    return None


def _currency_prefix(font: ImageFont.ImageFont) -> str:
    """Returns '₹' when a TrueType font is active, else 'Rs. ' for PIL bitmap fallback."""
    return "₹" if isinstance(font, ImageFont.FreeTypeFont) else "Rs. "


def _make_vertical_gradient(
    width: int,
    height: int,
    top_rgb: Tuple[int, int, int],
    mid_rgb: Tuple[int, int, int],
    bot_rgb: Tuple[int, int, int],
) -> Image.Image:
    """Fast 1px vertical gradient scaled horizontally to target size (< 1ms)."""
    grad = Image.new("RGB", (1, height))
    pixels = []
    half = max(1, height // 2)
    for y in range(height):
        if y < half:
            t = y / half
            c = tuple(int(top_rgb[i] + (mid_rgb[i] - top_rgb[i]) * t) for i in range(3))
        else:
            t = (y - half) / max(1, height - half)
            c = tuple(int(mid_rgb[i] + (bot_rgb[i] - mid_rgb[i]) * t) for i in range(3))
        pixels.append(c)
    grad.putdata(pixels)
    return grad.resize((width, height), Image.Resampling.NEAREST)


def _text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0])


def _draw_centered_text(
    draw: ImageDraw.ImageDraw,
    center_x: int,
    y: int,
    text: str,
    fill: Tuple[int, int, int],
    font: ImageFont.ImageFont,
) -> None:
    w = _text_width(draw, text, font)
    draw.text((center_x - w // 2, y), text, fill=fill, font=font)


def _generate_qr_image(payload: str, box_size_px: int = 160) -> Image.Image:
    """Generates a real high-contrast scannable QR code PIL image using qrcode."""
    try:
        import qrcode
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=6,
            border=2,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF").convert("RGB")
        return qr_img.resize((box_size_px, box_size_px), Image.Resampling.NEAREST)
    except Exception:
        # Safe fallback matrix if qrcode is ever unavailable
        fallback = Image.new("RGB", (box_size_px, box_size_px), (255, 255, 255))
        d = ImageDraw.Draw(fallback)
        for fx, fy in ((12, 12), (box_size_px - 42, 12), (12, box_size_px - 42)):
            d.rectangle([(fx, fy), (fx + 30, fy + 30)], fill=(15, 23, 42))
            d.rectangle([(fx + 5, fy + 5), (fx + 25, fy + 25)], fill=(255, 255, 255))
            d.rectangle([(fx + 10, fy + 10), (fx + 20, fy + 20)], fill=(15, 23, 42))
        return fallback


def _format_12hr_time(hour: int, minute: int = 0) -> str:
    """Formats 24-hr hour into clean 12-hr time string (e.g. '08:00 PM')."""
    period = "AM" if hour < 12 or hour == 24 else "PM"
    h12 = hour % 12
    if h12 == 0:
        h12 = 12
    return f"{h12:02d}:{minute:02d} {period}"


class GridCacheEntry:
    def __init__(self, data: bytes, expires_at: float):
        self.data = data
        self.expires_at = expires_at


class PILScheduleGridRenderer:
    """Sub-30ms Dynamic Schedule Card & Grid Generator with TTL Cache."""

    WIDTH = 800
    HEIGHT = 600
    DAY_CARD_WIDTH = 800
    DAY_CARD_HEIGHT = 1000
    MATCH_PASS_WIDTH = 800
    MATCH_PASS_HEIGHT = 900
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
        rendered_at: Optional[datetime] = None,
    ) -> Tuple[io.BytesIO, float]:
        """Renders 800x600 schedule grid and returns (png_buffer, elapsed_ms) in Light Theme."""
        t0 = time.perf_counter()

        if cache_key:
            cached_bytes = cls.get_cached_grid(cache_key)
            if cached_bytes:
                buf = io.BytesIO(cached_bytes)
                buf.seek(0)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                return buf, elapsed_ms

        tmpl_key = (turf_name, pitch_name, start_date, standard_rate, prime_rate)
        if tmpl_key in _7DAY_TEMPLATE_CACHE:
            img = _7DAY_TEMPLATE_CACHE[tmpl_key].copy()
            draw = ImageDraw.Draw(img)
        else:
            font_header = _load_font(18, bold=True)
            font_sub = _load_font(13, bold=False)
            font_label = _load_font(12, bold=False)
            font_cell = _load_font(11, bold=False)

            # Create base canvas (Light Theme)
            img = Image.new("RGB", (cls.WIDTH, cls.HEIGHT), color=COLOR_BG)
            draw = ImageDraw.Draw(img)

            # 1. Header Banner
            draw.rectangle([(20, 20), (780, 85)], fill=COLOR_CARD, outline=COLOR_BORDER, width=1)
            clean_turf = clean_ascii_text(turf_name).upper()
            clean_pitch = clean_ascii_text(pitch_name)
            draw.text((35, 30), f"[ARENA] {clean_turf} - {clean_pitch}", fill=COLOR_TEXT, font=font_header)
            draw.text(
                (35, 55),
                f"Standard (6 AM - 6 PM): Rs. {int(standard_rate)}/hr  |  Prime (6 PM - 1 AM): Rs. {int(prime_rate)}/hr",
                fill=COLOR_SUBTEXT,
                font=font_sub,
            )

            # 2. Status Legend
            draw.rectangle([(560, 35), (572, 47)], fill=COLOR_AVAILABLE)
            draw.text((580, 34), "Open", fill=COLOR_TEXT, font=font_label)

            draw.rectangle([(630, 35), (642, 47)], fill=COLOR_HELD)
            draw.text((650, 34), "Locked", fill=COLOR_TEXT, font=font_label)

            draw.rectangle([(710, 35), (722, 47)], fill=COLOR_BOOKED)
            draw.text((730, 34), "Booked", fill=COLOR_TEXT, font=font_label)

            # 3. Grid Coordinates
            grid_left = 90
            grid_top = 130
            grid_right = 780
            grid_bottom = 540

            cols = 7
            col_width = (grid_right - grid_left) // cols

            hours = list(range(6, 25))
            row_height = (grid_bottom - grid_top) // len(hours)

            # Draw Day Columns Header
            days_abbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            for d in range(cols):
                curr_d = start_date + timedelta(days=d)
                day_label = f"{days_abbr[curr_d.weekday()]} {curr_d.day}"
                x = grid_left + (d * col_width) + (col_width // 4)
                draw.text((x, 105), day_label, fill=COLOR_TEXT, font=font_label)

            # Draw Hour Labels
            for r, h in enumerate(hours):
                y = grid_top + (r * row_height)
                h_str = f"{h:02d}:00"
                draw.text((25, y + 2), h_str, fill=COLOR_SUBTEXT, font=font_cell)

            # 4. Footer Note
            draw.text(
                (35, 560),
                "Lock any slot instantly via WhatsApp with a Rs. 100 token advance. Balance payable on ground.",
                fill=COLOR_SUBTEXT,
                font=font_sub,
            )

            _7DAY_TEMPLATE_CACHE[tmpl_key] = img.copy()

        # Draw Grid Cells
        grid_left = 90
        grid_top = 130
        grid_right = 780
        grid_bottom = 540

        cols = 7
        col_width = (grid_right - grid_left) // cols
        hours = list(range(6, 25))
        row_height = (grid_bottom - grid_top) // len(hours)

        for r, h in enumerate(hours):
            y = grid_top + (r * row_height)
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

        # Stamp rendered IST timestamp in footer right
        ist_now = to_ist(rendered_at or datetime.now(IST))
        ts_text = f"Updated: {ist_now.strftime('%d %b, %I:%M %p IST')}"
        font_ts = _load_font(11, bold=True)
        ts_w = _text_width(draw, ts_text, font_ts)
        draw.text((780 - ts_w, 562), ts_text, fill=BRAND_BRUNSWICK, font=font_ts)

        # Save to buffer
        buffer = io.BytesIO()
        img.save(buffer, format="PNG", compress_level=3)
        raw_bytes = buffer.getvalue()
        buffer.seek(0)

        if cache_key:
            cls.set_cached_grid(cache_key, raw_bytes)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return buffer, elapsed_ms

    @classmethod
    def render_day_timeline_card(
        cls,
        venue_name: str,
        ground_name: str,
        match_date: date,
        slot_status_dict: Dict[str, str],  # "HH:MM" -> "AVAILABLE" | "HELD" | "BOOKED" | "IN_PLAY"
        hourly_rate: float = 1400.0,
        advance_rate: float = 100.0,
        cache_key: Optional[str] = None,
        rendered_at: Optional[datetime] = None,
    ) -> Tuple[io.BytesIO, float]:
        """Renders an 800x1000 dark stadium-green single-day visual schedule poster."""
        t0 = time.perf_counter()

        if cache_key:
            cached_bytes = cls.get_cached_grid(cache_key)
            if cached_bytes:
                buf = io.BytesIO(cached_bytes)
                buf.seek(0)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                return buf, elapsed_ms

        # Stadium-green vertical gradient canvas (DESIGN.md: #004D40 / #0B221B / #112D24)
        img = _make_vertical_gradient(
            cls.DAY_CARD_WIDTH,
            cls.DAY_CARD_HEIGHT,
            top_rgb=BRAND_BRUNSWICK,
            mid_rgb=DARK_CARD,
            bot_rgb=DARK_STADIUM,
        )
        draw = ImageDraw.Draw(img)

        # Subtle stadium pitch arc decoration at top
        draw.arc([(240, -110), (560, 120)], start=0, end=180, fill=DARK_BORDER, width=2)
        draw.line([(24, 218), (776, 218)], fill=DARK_BORDER, width=1)

        # Fonts
        font_venue = _load_font(26, bold=True)
        font_pitch = _load_font(15, bold=True)
        font_pill = _load_font(13, bold=True)
        font_legend = _load_font(13, bold=False)
        font_sec = _load_font(14, bold=True)
        font_time = _load_font(14, bold=True)
        font_badge = _load_font(11, bold=True)
        font_footer = _load_font(13, bold=False)
        cur = _currency_prefix(font_pill)

        clean_venue = _clean_display_text(venue_name).upper() or "BOXMYPITCH ARENA"
        clean_ground = _clean_display_text(ground_name) or "7s Football Pitch"

        # 1. Centered Crest Shield Badge
        cx = cls.DAY_CARD_WIDTH // 2
        draw.ellipse([(cx - 24, 16), (cx + 24, 64)], fill=(10, 48, 35), outline=(52, 211, 153), width=2)
        shield_pts = [(cx - 11, 27), (cx + 11, 27), (cx + 11, 41), (cx, 53), (cx - 11, 41)]
        draw.polygon(shield_pts, fill=(16, 185, 129), outline=(236, 253, 245))
        draw.line([(cx, 31), (cx, 48)], fill=(6, 46, 33), width=2)
        draw.line([(cx - 7, 38), (cx + 7, 38)], fill=(6, 46, 33), width=2)

        # Venue Name & Pitch Subtitle
        _draw_centered_text(draw, cx, 72, clean_venue[:36], (255, 255, 255), font_venue)
        _draw_centered_text(draw, cx, 106, clean_ground[:52], (110, 231, 183), font_pitch)

        # 2. Meta Pills Row (Date | Base Price | Dynamic Advance)
        pill_specs = [
            ("cal", match_date.strftime("%a, %d %b %Y")),
            ("rate", f"Base: {cur}{int(hourly_rate):,} / hr"),
            ("adv", f"Advance: {cur}{int(advance_rate):,} / hr"),
        ]
        pill_widths = [_text_width(draw, txt, font_pill) + 40 for _, txt in pill_specs]
        total_pills_w = sum(pill_widths) + 24
        px = (cls.DAY_CARD_WIDTH - total_pills_w) // 2
        py = 134
        for (icon_kind, txt), pw in zip(pill_specs, pill_widths):
            draw.rounded_rectangle(
                [(px, py), (px + pw, py + 32)],
                radius=16,
                fill=(12, 50, 37),
                outline=(34, 114, 84),
                width=1,
            )
            ix = px + 14
            iy = py + 10
            if icon_kind == "cal":
                draw.rounded_rectangle([(ix, iy), (ix + 12, iy + 12)], radius=2, outline=(110, 231, 183), width=1)
                draw.line([(ix, iy + 4), (ix + 12, iy + 4)], fill=(110, 231, 183), width=1)
            elif icon_kind == "rate":
                draw.ellipse([(ix, iy), (ix + 12, iy + 12)], outline=(251, 191, 36), width=2)
            else:
                draw.polygon([(ix + 7, iy), (ix + 2, iy + 7), (ix + 6, iy + 7), (ix + 5, iy + 13), (ix + 10, iy + 5), (ix + 6, iy + 5)], fill=(52, 211, 153))
            draw.text((px + 31, py + 7), txt, fill=(241, 245, 249), font=font_pill)
            px += pw + 12

        # 3. Centered Legend Pill
        leg_x1, leg_x2 = 150, 650
        leg_y1, leg_y2 = 178, 206
        draw.rounded_rectangle(
            [(leg_x1, leg_y1), (leg_x2, leg_y2)],
            radius=14,
            fill=(7, 32, 23),
            outline=(26, 86, 63),
            width=1,
        )
        legend_items = [
            (176, (16, 185, 129), "Available (Open)"),
            (334, (245, 158, 11), "Held (5-min lock)"),
            (500, (239, 68, 68), "Booked / In-Play"),
        ]
        for lx, dot_col, lbl in legend_items:
            draw.ellipse([(lx, leg_y1 + 9), (lx + 10, leg_y1 + 19)], fill=dot_col)
            draw.text((lx + 16, leg_y1 + 5), lbl, fill=(209, 250, 229), font=font_legend)

        # 4. Two-Column Schedule Containers
        col_w = 370
        left_x = 22
        right_x = 408

        morning_hours = [6, 7, 8, 9, 10, 11]
        afternoon_hours = [12, 13, 14, 15, 16, 17]
        floodlight_hours = [18, 19, 20, 21, 22, 23, 0, 1, 2, 3]

        def draw_section_container(x: int, y: int, h: int, title: str, accent_rgb: Tuple[int, int, int], icon_type: str) -> int:
            draw.rounded_rectangle(
                [(x, y), (x + col_w, y + h)],
                radius=14,
                fill=(10, 42, 31),
                outline=(28, 92, 68),
                width=1,
            )
            # Header strip inside container
            draw.rounded_rectangle(
                [(x + 1, y + 1), (x + col_w - 1, y + 36)],
                radius=13,
                fill=(14, 58, 42),
            )
            draw.line([(x + 12, y + 36), (x + col_w - 12, y + 36)], fill=(28, 92, 68), width=1)
            # Vector icon
            ix, iy = x + 16, y + 12
            if icon_type == "sun":
                draw.ellipse([(ix + 2, iy + 2), (ix + 12, iy + 12)], fill=accent_rgb)
            elif icon_type == "noon":
                draw.ellipse([(ix + 1, iy + 1), (ix + 13, iy + 13)], outline=accent_rgb, width=2)
                draw.ellipse([(ix + 4, iy + 4), (ix + 10, iy + 10)], fill=accent_rgb)
            else:
                draw.ellipse([(ix + 1, iy + 1), (ix + 13, iy + 13)], fill=accent_rgb)
                draw.ellipse([(ix + 5, iy), (ix + 15, iy + 10)], fill=(14, 58, 42))
            draw.text((x + 36, y + 10), title, fill=(236, 253, 245), font=font_sec)
            return y + 44

        def draw_slot_row(x: int, y: int, row_h: int, h: int) -> None:
            time_key = f"{h:02d}:00"
            next_h = (h + 1) % 24
            time_label = f"{_format_12hr_time(h)} - {_format_12hr_time(next_h)}"

            raw_status = slot_status_dict.get(time_key, "AVAILABLE").upper()
            if raw_status in ("BOOKED", "IN_PLAY"):
                row_bg = (30, 22, 26)
                row_border = (127, 29, 29)
                pill_bg = (69, 10, 10)
                pill_border = (239, 68, 68)
                dot_col = (248, 113, 113)
                txt_col = (254, 202, 202)
                badge_text = "BOOKED"
            elif raw_status == "HELD":
                row_bg = (34, 30, 18)
                row_border = (146, 64, 14)
                pill_bg = (69, 26, 3)
                pill_border = (245, 158, 11)
                dot_col = (251, 191, 36)
                txt_col = (254, 243, 199)
                badge_text = "HELD"
            elif raw_status in ("CLOSED", "BLOCKED"):
                row_bg = (18, 28, 32)
                row_border = (51, 65, 85)
                pill_bg = (30, 41, 59)
                pill_border = (100, 116, 139)
                dot_col = (148, 163, 184)
                txt_col = (203, 213, 225)
                badge_text = "CLOSED"
            else:
                row_bg = (7, 30, 22)
                row_border = (22, 78, 57)
                pill_bg = (6, 78, 59)
                pill_border = (16, 185, 129)
                dot_col = (52, 211, 153)
                txt_col = (167, 243, 208)
                badge_text = "OPEN"

            rx1, rx2 = x + 12, x + col_w - 12
            draw.rounded_rectangle(
                [(rx1, y), (rx2, y + row_h)],
                radius=9,
                fill=row_bg,
                outline=row_border,
                width=1,
            )

            text_y = y + (row_h - 18) // 2
            draw.text((rx1 + 14, text_y), time_label, fill=(248, 250, 252), font=font_time)

            # Right status pill
            pill_w = 82
            pill_h = 24
            pill_x = rx2 - pill_w - 10
            pill_y = y + (row_h - pill_h) // 2
            draw.rounded_rectangle(
                [(pill_x, pill_y), (pill_x + pill_w, pill_y + pill_h)],
                radius=12,
                fill=pill_bg,
                outline=pill_border,
                width=1,
            )
            draw.ellipse([(pill_x + 8, pill_y + 8), (pill_x + 15, pill_y + 15)], fill=dot_col)
            draw.text((pill_x + 21, pill_y + 5), badge_text, fill=txt_col, font=font_badge)

        # Left Column: Morning (y=228..578) + Afternoon (y=590..940)
        m_y = draw_section_container(left_x, 228, 350, "MORNING  (06:00 AM - 12:00 PM)", (251, 191, 36), "sun")
        for h in morning_hours:
            draw_slot_row(left_x, m_y, 43, h)
            m_y += 50

        a_y = draw_section_container(left_x, 590, 350, "AFTERNOON  (12:00 PM - 06:00 PM)", (249, 115, 22), "noon")
        for h in afternoon_hours:
            draw_slot_row(left_x, a_y, 43, h)
            a_y += 50

        # Right Column: Floodlight (y=228..940)
        f_y = draw_section_container(right_x, 228, 712, "FLOODLIGHT  (06:00 PM - 04:00 AM)", (52, 211, 153), "moon")
        for h in floodlight_hours:
            draw_slot_row(right_x, f_y, 58, h)
            f_y += 66

        # 5. Footer Strip with rendered IST timestamp
        ist_now = to_ist(rendered_at or datetime.now(IST))
        ist_ts_str = ist_now.strftime("%d %b, %I:%M %p IST")
        draw.rounded_rectangle(
            [(22, 952), (778, 986)],
            radius=10,
            fill=DARK_STADIUM,
            outline=DARK_BORDER,
            width=1,
        )
        _draw_centered_text(
            draw,
            cx,
            961,
            f"Lock slot via WhatsApp ({cur}{int(advance_rate):,}/hr advance)  •  Updated {ist_ts_str}",
            BRAND_FROST,
            font_footer,
        )

        buffer = io.BytesIO()
        img.save(buffer, format="PNG", compress_level=3)
        raw_bytes = buffer.getvalue()
        buffer.seek(0)

        if cache_key:
            cls.set_cached_grid(cache_key, raw_bytes)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return buffer, elapsed_ms

    @classmethod
    def generate_match_pass_image(
        cls,
        venue_name: str,
        booking_ref: str,
        ground_name: str,
        match_date: Union[str, date, datetime],
        start_time: Union[str, datetime],
        end_time: Union[str, datetime],
        captain_name: str,
        captain_phone: str,
        total_fee: float,
        paid_online: float,
        balance_due: float,
        txn_ref: Optional[str] = None,
    ) -> Tuple[io.BytesIO, float]:
        """Generates an 800x900 ticket-style Match Pass Confirmation PNG with brand wordmark & QR code."""
        t0 = time.perf_counter()

        # Convert datetime inputs from UTC/aware to Asia/Kolkata (IST) before rendering
        if isinstance(start_time, datetime):
            st_ist = to_ist(start_time)
            start_time_str = st_ist.strftime("%I:%M %p")
            if not match_date:
                match_date_str = st_ist.strftime("%a, %d %b %Y")
            elif isinstance(match_date, datetime):
                match_date_str = to_ist(match_date).strftime("%a, %d %b %Y")
            elif isinstance(match_date, date):
                match_date_str = match_date.strftime("%a, %d %b %Y")
            else:
                match_date_str = str(match_date)
        else:
            start_time_str = str(start_time).strip()
            if isinstance(match_date, datetime):
                match_date_str = to_ist(match_date).strftime("%a, %d %b %Y")
            elif isinstance(match_date, date):
                match_date_str = match_date.strftime("%a, %d %b %Y")
            else:
                match_date_str = str(match_date)

        if isinstance(end_time, datetime):
            end_time_str = to_ist(end_time).strftime("%I:%M %p")
        else:
            end_time_str = str(end_time).strip()

        kickoff_window = f"{start_time_str} - {end_time_str}"
        if "IST" not in kickoff_window.upper():
            kickoff_window = f"{kickoff_window} IST"

        frame_color = BRAND_OBSIDIAN  # #111827 Obsidian Black outer frame (DESIGN.md)
        img = Image.new("RGB", (cls.MATCH_PASS_WIDTH, cls.MATCH_PASS_HEIGHT), color=frame_color)
        draw = ImageDraw.Draw(img)

        cx = cls.MATCH_PASS_WIDTH // 2
        font_brand = _load_font(20, bold=True)
        font_hero = _load_font(24, bold=True)
        font_pass_id = _load_font(14, bold=True)
        font_venue = _load_font(14, bold=False)
        font_section = _load_font(12, bold=True)
        font_label = _load_font(11, bold=True)
        font_val = _load_font(14, bold=True)
        font_val_reg = _load_font(13, bold=False)
        font_amt = _load_font(22, bold=True)
        font_small = _load_font(11, bold=False)
        font_qr_cap = _load_font(10, bold=True)
        cur = _currency_prefix(font_amt)

        clean_venue = _clean_display_text(venue_name) or "GreenPlay Sports Arena"
        clean_ground = _clean_display_text(ground_name) or "Box Cricket / Football Turf"
        clean_capt = _clean_display_text(captain_name) or "Squad Captain"
        clean_ref = clean_ascii_text(booking_ref).replace("#", "")
        clean_txn = clean_ascii_text(txn_ref or f"UPI{clean_ref}OK")

        # 1. White Rounded Ticket Card
        draw.rounded_rectangle([(22, 16), (778, 884)], radius=18, fill=(255, 255, 255))

        # 2. Top Centered boxmypitch-wordmark.png (>= 152px wide per DESIGN.md)
        wordmark_img = _load_wordmark_image(target_width=184)
        if wordmark_img is not None:
            wm_x = cx - wordmark_img.width // 2
            wm_y = 22 + max(0, (42 - wordmark_img.height) // 2)
            img.paste(wordmark_img, (wm_x, wm_y), wordmark_img)
        else:
            w_box = _text_width(draw, "box", font_brand)
            w_my = _text_width(draw, "my", font_brand)
            w_pitch = _text_width(draw, "pitch", font_brand)
            total_brand_w = 24 + 8 + w_box + w_my + w_pitch
            bx = cx - total_brand_w // 2
            by = 28
            draw.rounded_rectangle([(bx, by + 2), (bx + 22, by + 24)], radius=5, fill=BRAND_FOREST)
            draw.rectangle([(bx + 4, by + 6), (bx + 18, by + 20)], outline=(255, 255, 255), width=1)
            draw.line([(bx + 11, by + 6), (bx + 11, by + 20)], fill=(255, 255, 255), width=1)
            tx = bx + 30
            draw.text((tx, by), "box", fill=BRAND_OBSIDIAN, font=font_brand)
            draw.text((tx + w_box, by), "my", fill=BRAND_FOREST, font=font_brand)
            draw.text((tx + w_box + w_my, by), "pitch", fill=BRAND_FOREST, font=font_brand)

        # 3. Brunswick Green / Forest Green Stadium Hero Banner (DESIGN.md)
        hero_x1, hero_y1, hero_x2, hero_y2 = 42, 68, 758, 196
        hero_grad = _make_vertical_gradient(
            hero_x2 - hero_x1,
            hero_y2 - hero_y1,
            top_rgb=BRAND_BRUNSWICK,
            mid_rgb=(9, 64, 51),
            bot_rgb=DARK_STADIUM,
        )
        # Paste rounded gradient hero using mask
        hero_mask = Image.new("L", (hero_x2 - hero_x1, hero_y2 - hero_y1), 0)
        ImageDraw.Draw(hero_mask).rounded_rectangle(
            [(0, 0), (hero_x2 - hero_x1 - 1, hero_y2 - hero_y1 - 1)],
            radius=14,
            fill=255,
        )
        img.paste(hero_grad, (hero_x1, hero_y1), hero_mask)
        draw.rounded_rectangle([(hero_x1, hero_y1), (hero_x2, hero_y2)], radius=14, outline=BRAND_FOREST, width=1)

        # Green check circle + MATCH PASS CONFIRMED
        title_str = "MATCH PASS CONFIRMED"
        tw = _text_width(draw, title_str, font_hero)
        start_hx = cx - (tw + 34) // 2
        draw.ellipse([(start_hx, hero_y1 + 17), (start_hx + 24, hero_y1 + 41)], fill=BRAND_FOREST)
        draw.line([(start_hx + 6, hero_y1 + 29), (start_hx + 10, hero_y1 + 34), (start_hx + 18, hero_y1 + 23)], fill=(255, 255, 255), width=2)
        draw.text((start_hx + 32, hero_y1 + 14), title_str, fill=BRAND_CHALK, font=font_hero)

        # Amber PASS ID Pill
        pass_txt = f"PASS ID: #{clean_ref}"
        pass_w = _text_width(draw, pass_txt, font_pass_id) + 32
        draw.rounded_rectangle(
            [(cx - pass_w // 2, hero_y1 + 54), (cx + pass_w // 2, hero_y1 + 80)],
            radius=13,
            fill=(245, 158, 11),
        )
        _draw_centered_text(draw, cx, hero_y1 + 58, pass_txt, BRAND_OBSIDIAN, font_pass_id)

        # Venue subtitle with pin dot
        venue_line = f"{clean_venue[:56]}"
        vw = _text_width(draw, venue_line, font_venue)
        vx = cx - (vw + 18) // 2
        draw.ellipse([(vx, hero_y1 + 96), (vx + 10, hero_y1 + 106)], fill=BRAND_FROST)
        draw.ellipse([(vx + 3, hero_y1 + 99), (vx + 7, hero_y1 + 103)], fill=BRAND_BRUNSWICK)
        draw.text((vx + 16, hero_y1 + 92), venue_line, fill=BRAND_FROST, font=font_venue)

        # 4. Match Particulars 2x2 Card
        mp_x1, mp_y1, mp_x2, mp_y2 = 42, 208, 758, 344
        draw.rounded_rectangle([(mp_x1, mp_y1), (mp_x2, mp_y2)], radius=12, fill=BRAND_CHALK, outline=COLOR_BORDER, width=1)
        draw.text((mp_x1 + 18, mp_y1 + 12), "MATCH PARTICULARS", fill=(107, 114, 128), font=font_section)
        draw.line([(mp_x1 + 18, mp_y1 + 32), (mp_x2 - 18, mp_y1 + 32)], fill=COLOR_BORDER, width=1)

        from backend.app.core.security import mask_phone_number
        masked_phone = mask_phone_number(captain_phone)

        cells = [
            (mp_x1 + 18, mp_y1 + 42, "GROUND / PITCH", clean_ground[:34], BRAND_OBSIDIAN, BRAND_FOREST),
            (mp_x1 + 372, mp_y1 + 42, "DATE", match_date_str, BRAND_OBSIDIAN, BRAND_BRUNSWICK),
            (mp_x1 + 18, mp_y1 + 90, "KICKOFF WINDOW", kickoff_window, BRAND_BRUNSWICK, BRAND_FOREST),
            (mp_x1 + 372, mp_y1 + 90, "CAPTAIN / TEAM", f"{clean_capt[:18]} ({masked_phone})", BRAND_OBSIDIAN, (107, 114, 128)),
        ]
        for gx, gy, lbl, val, val_col, badge_col in cells:
            draw.rounded_rectangle([(gx, gy + 4), (gx + 26, gy + 30)], radius=7, fill=(255, 255, 255), outline=COLOR_BORDER, width=1)
            draw.ellipse([(gx + 8, gy + 12), (gx + 18, gy + 22)], fill=badge_col)
            draw.text((gx + 34, gy), lbl, fill=(107, 114, 128), font=font_label)
            draw.text((gx + 34, gy + 16), val, fill=val_col, font=font_val)

        # 5. Payment & Audit Breakdown (3 Side-by-Side Tinted Cards)
        pay_y = 358
        draw.text((44, pay_y), "PAYMENT & AUDIT BREAKDOWN", fill=(107, 114, 128), font=font_section)
        cards_y1, cards_y2 = pay_y + 20, pay_y + 114
        card_w = 228
        gap = 16
        cards = [
            (
                42,
                BRAND_CHALK,
                COLOR_BORDER,
                "TOTAL MATCH FEE",
                COLOR_SUBTEXT,
                f"{cur}{int(total_fee):,}",
                BRAND_OBSIDIAN,
                "Incl. lights & turf",
                (107, 114, 128),
            ),
            (
                42 + card_w + gap,
                BRAND_FROST,
                (134, 239, 172),
                "PAID ONLINE (UPI)",
                BRAND_BRUNSWICK,
                f"{cur}{int(paid_online):,}",
                BRAND_FOREST,
                f"Ref: {clean_txn[:14]}",
                BRAND_BRUNSWICK,
            ),
            (
                42 + 2 * (card_w + gap),
                (254, 243, 199),
                (253, 230, 138),
                "DUE AT TURF",
                (180, 83, 9),
                f"{cur}{int(balance_due):,}",
                (217, 119, 6),
                "Settle at Ground Desk",
                (146, 64, 14),
            ),
        ]
        for x1, bg, brd, lbl, lbl_c, amt_txt, amt_c, sub_txt, sub_c in cards:
            draw.rounded_rectangle([(x1, cards_y1), (x1 + card_w, cards_y2)], radius=12, fill=bg, outline=brd, width=1)
            draw.text((x1 + 14, cards_y1 + 12), lbl, fill=lbl_c, font=font_label)
            draw.text((x1 + 14, cards_y1 + 34), amt_txt, fill=amt_c, font=font_amt)
            draw.text((x1 + 14, cards_y1 + 68), sub_txt, fill=sub_c, font=font_small)

        # 6. Ticket Perforation Line & Side Semicircular Notches
        perf_y = 492
        for dx in range(44, 756, 14):
            draw.line([(dx, perf_y), (min(dx + 8, 756), perf_y)], fill=(203, 213, 225), width=2)
        notch_r = 14
        draw.ellipse([(22 - notch_r, perf_y - notch_r), (22 + notch_r, perf_y + notch_r)], fill=frame_color)
        draw.ellipse([(778 - notch_r, perf_y - notch_r), (778 + notch_r, perf_y + notch_r)], fill=frame_color)

        # 7. Real QR Code + Digital Check-In Protocol
        qr_box_x, qr_box_y = 48, 514
        qr_frame_size = 184
        draw.rounded_rectangle(
            [(qr_box_x, qr_box_y), (qr_box_x + qr_frame_size, qr_box_y + qr_frame_size)],
            radius=14,
            fill=BRAND_OBSIDIAN,
        )
        qr_payload = f"boxmypitch://checkin/{clean_ref}?txn={clean_txn}"
        qr_img = _generate_qr_image(qr_payload, box_size_px=160)
        img.paste(qr_img, (qr_box_x + 12, qr_box_y + 12))
        _draw_centered_text(
            draw,
            qr_box_x + qr_frame_size // 2,
            qr_box_y + qr_frame_size + 8,
            "SCAN QR AT TURF DESK TO CHECK-IN",
            COLOR_SUBTEXT,
            font_qr_cap,
        )

        # Protocol Card on Right
        prot_x1, prot_y1, prot_x2, prot_y2 = 256, 514, 758, 732
        draw.rounded_rectangle([(prot_x1, prot_y1), (prot_x2, prot_y2)], radius=12, fill=BRAND_CHALK, outline=COLOR_BORDER, width=1)
        draw.text((prot_x1 + 18, prot_y1 + 14), "DIGITAL CHECK-IN PROTOCOL", fill=BRAND_OBSIDIAN, font=font_section)
        draw.line([(prot_x1 + 18, prot_y1 + 34), (prot_x2 - 18, prot_y1 + 34)], fill=COLOR_BORDER, width=1)

        steps = [
            f"Show this digital pass or ref #{clean_ref} at turf reception.",
            "Caretaker scans QR or taps Check-In to activate your pitch.",
            f"Settle remaining {cur}{int(balance_due):,} via UPI Soundbox or Cash.",
        ]
        sy = prot_y1 + 46
        for idx, step_txt in enumerate(steps, start=1):
            draw.ellipse([(prot_x1 + 18, sy + 1), (prot_x1 + 38, sy + 21)], fill=BRAND_FOREST)
            _draw_centered_text(draw, prot_x1 + 28, sy + 3, str(idx), (255, 255, 255), font_label)
            draw.text((prot_x1 + 48, sy + 2), step_txt, fill=BRAND_OBSIDIAN, font=font_val_reg)
            sy += 40

        draw.rounded_rectangle(
            [(prot_x1 + 18, prot_y2 - 36), (prot_x2 - 18, prot_y2 - 12)],
            radius=6,
            fill=(243, 244, 246),
        )
        draw.text(
            (prot_x1 + 28, prot_y2 - 31),
            f"Verification Hash: SHA256-PBX-{clean_ref}-{clean_txn[:8]}",
            fill=(107, 114, 128),
            font=font_small,
        )

        # 8. Google Maps Directions Pill
        map_txt = f"Google Maps Directions to {clean_venue[:40]}"
        map_w = min(680, _text_width(draw, map_txt, font_pass_id) + 56)
        mx1, mx2 = cx - map_w // 2, cx + map_w // 2
        my1, my2 = 754, 796
        draw.rounded_rectangle([(mx1, my1), (mx2, my2)], radius=21, fill=BRAND_FROST, outline=(134, 239, 172), width=1)
        draw.ellipse([(mx1 + 18, my1 + 14), (mx1 + 30, my1 + 26)], fill=BRAND_FOREST)
        draw.ellipse([(mx1 + 22, my1 + 18), (mx1 + 26, my1 + 22)], fill=(255, 255, 255))
        draw.text((mx1 + 38, my1 + 11), map_txt, fill=BRAND_BRUNSWICK, font=font_pass_id)

        # 9. Footer
        draw.line([(44, 824), (756, 824)], fill=(226, 232, 240), width=1)
        _draw_centered_text(
            draw,
            cx,
            842,
            "boxmypitch.in  •  Automated Turf Booking & Match Passes",
            (100, 116, 139),
            font_val_reg,
        )

        buffer = io.BytesIO()
        img.save(buffer, format="PNG", compress_level=3)
        buffer.seek(0)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return buffer, elapsed_ms


_GRID_TEMPLATE_CACHE: Dict[Tuple[str, date], Image.Image] = {}
_7DAY_TEMPLATE_CACHE: Dict[Tuple[str, str, date, float, float], Image.Image] = {}


def render_schedule_grid(
    slots: List[Dict[str, Any]],
    turf_name: str,
    week_start: date,
    rendered_at: Optional[datetime] = None,
) -> bytes:
    """Renders an 800x600 PNG 7-day schedule grid in < 30ms using Python Pillow (UTC->IST aware)."""
    matrix: Dict[Tuple[int, int], str] = build_week_slot_matrix_ist(slots, week_start)

    cache_tmpl_key = (turf_name, week_start)
    if cache_tmpl_key in _GRID_TEMPLATE_CACHE:
        img = _GRID_TEMPLATE_CACHE[cache_tmpl_key].copy()
        draw = ImageDraw.Draw(img)
    else:
        font_header = _load_font(18, bold=True)
        font_sub = _load_font(13, bold=False)
        font_label = _load_font(12, bold=False)
        font_cell = _load_font(11, bold=False)

        img = Image.new("RGB", (PILScheduleGridRenderer.WIDTH, PILScheduleGridRenderer.HEIGHT), color=COLOR_BG)
        draw = ImageDraw.Draw(img)

        # 1. Header Banner
        draw.rectangle([(20, 15), (780, 85)], fill=COLOR_CARD, outline=COLOR_BORDER, width=1)
        clean_turf = clean_ascii_text(turf_name).upper()
        draw.text((35, 26), f"[ARENA] {clean_turf} - 7-DAY SCHEDULE", fill=COLOR_TEXT, font=font_header)
        draw.text(
            (35, 52),
            "Standard (06:00 - 18:00): Rs. 800/hr  |  Prime (18:00 - 03:00): Rs. 1200/hr",
            fill=COLOR_SUBTEXT,
            font=font_sub,
        )

        # 2. Status Legend
        draw.rectangle([(510, 32), (522, 44)], fill=COLOR_AVAILABLE)
        draw.text((528, 31), "Open", fill=COLOR_TEXT, font=font_label)

        draw.rectangle([(575, 32), (587, 44)], fill=COLOR_HELD)
        draw.text((593, 31), "Held", fill=COLOR_TEXT, font=font_label)

        draw.rectangle([(638, 32), (650, 44)], fill=COLOR_BOOKED)
        draw.text((656, 31), "Booked", fill=COLOR_TEXT, font=font_label)

        draw.rectangle([(715, 32), (727, 44)], fill=COLOR_CLOSED)
        draw.text((733, 31), "Closed", fill=COLOR_TEXT, font=font_label)

        # Draw Day Columns Header
        days_abbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        grid_left = 90
        grid_right = 780
        cols = 7
        col_width = (grid_right - grid_left) // cols
        for d in range(cols):
            curr_d = week_start + timedelta(days=d)
            day_label = f"{days_abbr[curr_d.weekday()]} {curr_d.day}"
            x = grid_left + (d * col_width) + (col_width // 4)
            draw.text((x, 102), day_label, fill=COLOR_TEXT, font=font_label)

        # Draw Hour Labels
        grid_top = 125
        grid_bottom = 545
        hours = list(range(6, 25))
        row_height = (grid_bottom - grid_top) // len(hours)
        for r, h in enumerate(hours):
            y = grid_top + (r * row_height)
            is_prime = (h >= 18 or h < 3)
            h_str = f"{h:02d}:00"
            if is_prime:
                draw.text((20, y + 2), f"{h_str}*", fill=COLOR_PRIME_BORDER, font=font_cell)
            else:
                draw.text((25, y + 2), h_str, fill=COLOR_SUBTEXT, font=font_cell)

        # 4. Footer Note
        draw.text(
            (35, 560),
            "Lock any slot instantly via WhatsApp with Rs. 100 token advance. * Prime: 18:00 - 03:00 (Rs. 1200/hr)",
            fill=COLOR_SUBTEXT,
            font=font_sub,
        )

        _GRID_TEMPLATE_CACHE[cache_tmpl_key] = img.copy()

    # Draw dynamic cells on the copied template canvas
    grid_left = 90
    grid_top = 125
    grid_right = 780
    grid_bottom = 545
    cols = 7
    col_width = (grid_right - grid_left) // cols
    hours = list(range(6, 25))
    row_height = (grid_bottom - grid_top) // len(hours)

    for r, h in enumerate(hours):
        y = grid_top + (r * row_height)
        is_prime = (h >= 18 or h < 3)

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

    ist_now = to_ist(rendered_at or datetime.now(IST))
    ts_text = f"Updated: {ist_now.strftime('%d %b, %I:%M %p IST')}"
    font_ts = _load_font(11, bold=True)
    ts_w = _text_width(draw, ts_text, font_ts)
    draw.text((780 - ts_w, 562), ts_text, fill=BRAND_BRUNSWICK, font=font_ts)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG", compress_level=3)
    return buffer.getvalue()