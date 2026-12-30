"""Pillow-based Farmer ID Card generator preserving template/front.jpeg and template/back.jpeg.

Supports customizable physical card dimensions (mm, cm, in, px), DPI, bleed, and
corner radius while rendering vector elements (text, QR code, dividers) cleanly at
full target resolution to avoid quality loss.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.models import FarmerRecord
from app.paths import (
    AGRI_TEMPLATE_DIR,
    PROJECT_ROOT,
    RATION_TEMPLATE_DIR,
    TEMPLATE_DIR,
)

FRONT_TEMPLATE = AGRI_TEMPLATE_DIR / "front.jpeg"
BACK_TEMPLATE = AGRI_TEMPLATE_DIR / "back.jpeg"
RATION_FRONT_TEMPLATE = RATION_TEMPLATE_DIR / "front.jpeg"
RATION_BACK_TEMPLATE = RATION_TEMPLATE_DIR / "back.jpeg"

BASE_W = 1280
BASE_H = 866

# Colors matching the AgriRecord template
DARK_GREEN = (10, 77, 46)
TEXT_GREEN = (20, 92, 32)
TEXT_DARK = (18, 42, 24)
LINE_MUTED = (200, 218, 204)
BANNER_YELLOW = (255, 218, 0)
WHITE = (255, 255, 255)


@dataclass
class CardDimensions:
    """Target physical/pixel dimensions and print settings for exported ID cards."""

    width: float = 85.6
    height: float = 54.0
    unit: str = "mm"  # "mm", "cm", "in", "px"
    dpi: int = 300
    corner_radius_mm: float = 0.0
    bleed_mm: float = 0.0
    font_scale: float = 1.0  # Text size multiplier (e.g., 1.0 = 100%, 1.2 = 120%)

    def to_mm(self, value: float) -> float:
        if self.unit == "mm":
            return value
        if self.unit == "cm":
            return value * 10.0
        if self.unit == "in":
            return value * 25.4
        # "px"
        return (value / max(72, self.dpi)) * 25.4

    @property
    def width_mm(self) -> float:
        return self.to_mm(self.width)

    @property
    def height_mm(self) -> float:
        return self.to_mm(self.height)

    @property
    def bleed_px(self) -> int:
        if self.bleed_mm <= 0:
            return 0
        return max(0, round((self.bleed_mm / 25.4) * max(72, self.dpi)))

    @property
    def corner_radius_px(self) -> int:
        if self.corner_radius_mm <= 0:
            return 0
        return max(0, round((self.corner_radius_mm / 25.4) * max(72, self.dpi)))

    @property
    def card_pixel_size(self) -> tuple[int, int]:
        """Exact pixel size of the trimmed card body (excluding bleed)."""
        dpi = max(72, self.dpi)
        if self.unit == "px":
            return max(64, round(self.width)), max(64, round(self.height))
        w_px = round((self.width_mm / 25.4) * dpi)
        h_px = round((self.height_mm / 25.4) * dpi)
        return max(64, w_px), max(64, h_px)

    @property
    def output_pixel_size(self) -> tuple[int, int]:
        """Final exported pixel size including optional print bleed on all sides."""
        cw, ch = self.card_pixel_size
        b = self.bleed_px
        return cw + 2 * b, ch + 2 * b


# Ready-to-use standard card presets: (label, width, height, unit, dpi)
CARD_PRESETS: list[tuple[str, float, float, str, int]] = [
    ("CR80 Standard ID (85.6 × 54.0 mm)", 85.6, 54.0, "mm", 300),
    ("Large Pocket / Laminated (91 × 61 mm)", 91.0, 61.0, "mm", 300),
    ("Template Native (1280 × 866 px)", 1280.0, 866.0, "px", 300),
    ("Credit Card Inches (3.37 × 2.13 in)", 3.37, 2.13, "in", 300),
    ("High-Print CR80 (85.6 × 54.0 mm @ 600 DPI)", 85.6, 54.0, "mm", 600),
]


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=max(8, size))
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    """Word-wrap text to fit within max_width pixels."""
    if not text:
        return []
    lines: list[str] = []
    for paragraph in text.splitlines():
        words = paragraph.split()
        if not words:
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if (bbox[2] - bbox[0]) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    """Truncate text with ellipsis if it exceeds max_width."""
    text = text.strip()
    if not text:
        return ""
    bbox = draw.textbbox((0, 0), text, font=font)
    if (bbox[2] - bbox[0]) <= max_width:
        return text
    while len(text) > 1:
        text = text[:-1]
        candidate = text.rstrip() + "…"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return candidate
    return text


def _build_qr_image(record: FarmerRecord, size: int) -> Image.Image:
    """Generate a sharp QR code directly at the target pixel size."""
    import qrcode

    payload_lines = []
    if record.farmer_id:
        payload_lines.append(f"Farmer ID: {record.farmer_id}")
    if record.name:
        payload_lines.append(f"Name: {record.name}")
    if record.gender:
        payload_lines.append(f"Gender: {record.gender}")
    if record.dob:
        payload_lines.append(f"DOB: {record.dob}")
    if record.mobile:
        payload_lines.append(f"Mobile: {record.mobile}")
    if record.aadhaar:
        payload_lines.append(f"Aadhaar: {record.aadhaar}")
    payload = "\n".join(payload_lines) if payload_lines else "Farmer ID Card"

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img.resize((max(32, size), max(32, size)), Image.Resampling.NEAREST)


def _apply_bleed_and_corners(card: Image.Image, dims: CardDimensions, keep_alpha: bool = False) -> Image.Image:
    """Apply optional rounded corners and print bleed margin cleanly."""
    radius = dims.corner_radius_px
    bleed = dims.bleed_px

    if radius > 0:
        # Antialiased 4x supersampled rounded mask
        scale = 4
        mask_hi = Image.new("L", (card.width * scale, card.height * scale), 0)
        mdraw = ImageDraw.Draw(mask_hi)
        mdraw.rounded_rectangle(
            (0, 0, card.width * scale - 1, card.height * scale - 1),
            radius=min(radius, min(card.width, card.height) // 2) * scale,
            fill=255,
        )
        mask = mask_hi.resize(card.size, Image.Resampling.LANCZOS)
        if keep_alpha:
            rgba = card.convert("RGBA")
            rgba.putalpha(mask)
            card = rgba
        else:
            bg = Image.new("RGB", card.size, WHITE)
            bg.paste(card, mask=mask)
            card = bg

    if bleed > 0:
        mode = card.mode
        fill_color = (255, 255, 255, 0) if mode == "RGBA" else WHITE
        canvas = Image.new(mode, (card.width + 2 * bleed, card.height + 2 * bleed), fill_color)
        canvas.paste(card, (bleed, bleed))
        card = canvas

    return card


def _prepare_canvas(template_path: Path, dims: CardDimensions) -> tuple[Image.Image, float, float]:
    """Load template and scale to exact target pixel dimensions using high-quality LANCZOS."""
    base = Image.open(template_path).convert("RGB")
    tw, th = dims.card_pixel_size
    if (tw, th) != base.size:
        base = base.resize((tw, th), Image.Resampling.LANCZOS)
    return base, tw / BASE_W, th / BASE_H


def _paste_cover_photo(card: Image.Image, draw: ImageDraw.ImageDraw, photo_bytes: bytes, box: tuple[int, int, int, int], border_px: int = 2) -> None:
    """Paste a portrait image into box (x1, y1, x2, y2), center-cropped with a clean border."""
    if not photo_bytes:
        return
    try:
        from io import BytesIO

        photo = Image.open(BytesIO(photo_bytes)).convert("RGB")
        x1, y1, x2, y2 = box
        tw, th = max(1, x2 - x1), max(1, y2 - y1)
        src_w, src_h = photo.size
        target_ratio = tw / float(th)
        src_ratio = src_w / float(src_h)

        if src_ratio > target_ratio:
            crop_w = int(round(src_h * target_ratio))
            cx = (src_w - crop_w) // 2
            photo = photo.crop((cx, 0, cx + crop_w, src_h))
        else:
            crop_h = int(round(src_w / target_ratio))
            cy = (src_h - crop_h) // 2
            photo = photo.crop((0, cy, src_w, cy + crop_h))

        photo = photo.resize((tw, th), Image.Resampling.LANCZOS)
        # Subtle white outer mat + crisp dark-green hairline border
        pad = max(2, border_px * 2)
        draw.rectangle((x1 - pad, y1 - pad, x2 + pad, y2 + pad), fill=WHITE, outline=DARK_GREEN, width=max(1, border_px))
        card.paste(photo, (x1, y1))
    except Exception:
        pass


def generate_front_card(
    record: FarmerRecord,
    dims: CardDimensions | None = None,
    keep_alpha: bool = False,
) -> Image.Image:
    """Render the populated front side of the Farmer ID card at exact target dimensions."""
    dims = dims or CardDimensions(width=BASE_W, height=BASE_H, unit="px", dpi=300)
    card, sx, sy = _prepare_canvas(FRONT_TEMPLATE, dims)
    draw = ImageDraw.Draw(card)
    sf = min(sx, sy) * max(0.5, min(2.0, dims.font_scale))  # Uniform font scale

    def px(x: float, y: float) -> tuple[int, int]:
        return round(x * sx), round(y * sy)

    # Farmer photograph placed in the left-hand portrait slot (same place as Ration Card)
    if record.photo_bytes:
        p1x, p1y = px(38, 198)
        p2x, p2y = px(256, 464)
        _paste_cover_photo(card, draw, record.photo_bytes, (p1x, p1y, p2x, p2y), border_px=max(1, round(2 * min(sx, sy))))

    font_name = _load_font(round(36 * sf), bold=True)
    font_value = _load_font(round(30 * sf), bold=True)
    font_farmer_id = _load_font(round(58 * sf), bold=True)

    if record.name.strip():
        name_lines = _wrap_text(draw, record.name.strip(), font_name, max_width=round(495 * sx))
        y_name = 190
        for line in name_lines[:2]:
            draw.text(px(458, y_name), line, fill=TEXT_GREEN, font=font_name)
            y_name += round(44 * max(0.9, dims.font_scale))

    if record.gender.strip():
        draw.text(px(442, 290), record.gender.strip(), fill=TEXT_DARK, font=font_value)

    if record.dob.strip():
        draw.text(px(396, 338), record.dob.strip(), fill=TEXT_DARK, font=font_value)

    if record.mobile.strip():
        draw.text(px(434, 388), record.mobile.strip(), fill=TEXT_DARK, font=font_value)

    if record.aadhaar.strip():
        draw.text(px(454, 439), record.aadhaar.strip(), fill=TEXT_DARK, font=font_value)

    # Generate QR directly at target resolution so edges stay razor sharp
    try:
        qr_w = round(248 * sx)
        qr_h = round(248 * sy)
        qr_side = min(qr_w, qr_h)
        qr_img = _build_qr_image(record, size=qr_side)
        x1, y1 = px(972, 330)
        x2, y2 = px(1237, 595)
        draw.rectangle((x1, y1, x2, y2), fill=WHITE)
        paste_x = x1 + (x2 - x1 - qr_side) // 2
        paste_y = y1 + (y2 - y1 - qr_side) // 2
        card.paste(qr_img, (paste_x, paste_y))
    except Exception:
        pass

    if record.farmer_id.strip():
        draw.text(px(516, 660), f": {record.farmer_id.strip()}", fill=BANNER_YELLOW, font=font_farmer_id)

    return _apply_bleed_and_corners(card, dims, keep_alpha=keep_alpha)


def generate_back_card(
    record: FarmerRecord,
    dims: CardDimensions | None = None,
    keep_alpha: bool = False,
) -> Image.Image:
    """Render the populated back side of the Farmer ID card at exact target dimensions."""
    dims = dims or CardDimensions(width=BASE_W, height=BASE_H, unit="px", dpi=300)
    card, sx, sy = _prepare_canvas(BACK_TEMPLATE, dims)
    draw = ImageDraw.Draw(card)
    sf = min(sx, sy) * max(0.5, min(2.0, dims.font_scale))

    def px(x: float, y: float) -> tuple[int, int]:
        return round(x * sx), round(y * sy)

    font_addr = _load_font(round(30 * sf), bold=False)
    font_row = _load_font(round(22 * sf), bold=True)
    font_row_small = _load_font(round(19 * sf), bold=True)

    if record.address.strip():
        addr_lines = _wrap_text(draw, record.address.strip(), font_addr, max_width=round(860 * sx))
        y_addr = 136
        for line in addr_lines[:4]:
            draw.text(px(78, y_addr), line, fill=TEXT_DARK, font=font_addr)
            y_addr += round(40 * max(0.9, dims.font_scale))

    col_specs = [
        ("district", 78, 232),
        ("sub_dist", 326, 232),
        ("village", 574, 204),
        ("khata", 790, 128),
        ("khasra", 932, 196),
        ("area", 1144, 110),
    ]

    land_rows = record.land_details
    if land_rows:
        y_start = 418
        row_height = 54 if len(land_rows) <= 5 else max(38, int(290 / len(land_rows)))
        active_font = font_row if len(land_rows) <= 5 else font_row_small
        max_rows = 7

        for idx, row in enumerate(land_rows[:max_rows]):
            y = y_start + idx * row_height
            for attr, x, max_w in col_specs:
                val = getattr(row, attr, "").strip()
                fitted = _fit_text(draw, val, active_font, round(max_w * sx))
                draw.text(px(x, y), fitted, fill=TEXT_DARK, font=active_font)

            if idx < min(len(land_rows), max_rows) - 1:
                line_y = y + row_height - 14
                lx1, ly = px(74, line_y)
                lx2, _ = px(1236, line_y)
                draw.line((lx1, ly, lx2, ly), fill=LINE_MUTED, width=max(1, round(sf)))

    return _apply_bleed_and_corners(card, dims, keep_alpha=keep_alpha)


def generate_id_cards(
    record: FarmerRecord,
    dims: CardDimensions | None = None,
    keep_alpha: bool = False,
) -> tuple[Image.Image, Image.Image]:
    """Generate both front and back Farmer ID card images at exact target dimensions."""
    return (
        generate_front_card(record, dims=dims, keep_alpha=keep_alpha),
        generate_back_card(record, dims=dims, keep_alpha=keep_alpha),
    )


def export_card_as_png(img: Image.Image, output_path: Path | str, dims: CardDimensions) -> Path:
    """Save a card image as a lossless PNG with exact print DPI metadata."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    dpi = max(72, dims.dpi)
    img.save(out, "PNG", dpi=(dpi, dpi), optimize=True)
    return out


def export_cards_as_pdf(
    front_img: Image.Image,
    back_img: Image.Image,
    output_path: Path | str,
    dims: CardDimensions | None = None,
) -> Path:
    """Save front and back cards as a 2-page print-ready PDF at exact physical size & DPI."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    dpi = float(max(72, dims.dpi)) if dims else 300.0
    front_rgb = front_img.convert("RGB")
    back_rgb = back_img.convert("RGB")
    front_rgb.save(out, "PDF", resolution=dpi, save_all=True, append_images=[back_rgb])
    return out
