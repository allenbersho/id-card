"""Pillow-based Farmer ID Card generator preserving template/front.jpeg and template/back.jpeg."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.models import FarmerRecord

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = PROJECT_ROOT / "template"
FRONT_TEMPLATE = TEMPLATE_DIR / "front.jpeg"
BACK_TEMPLATE = TEMPLATE_DIR / "back.jpeg"

# Colors matching the AgriRecord template
DARK_GREEN = (10, 77, 46)
TEXT_GREEN = (20, 92, 32)
TEXT_DARK = (18, 42, 24)
LINE_MUTED = (200, 218, 204)
BANNER_YELLOW = (255, 218, 0)
WHITE = (255, 255, 255)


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
                return ImageFont.truetype(path, size=size)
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


def _build_qr_image(record: FarmerRecord, size: int = 256) -> Image.Image:
    """Generate a high-contrast QR code encoding the farmer's key ID details."""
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
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img.resize((size, size), Image.Resampling.NEAREST)


def generate_front_card(record: FarmerRecord) -> Image.Image:
    """Render the populated front side of the Farmer ID card."""
    card = Image.open(FRONT_TEMPLATE).convert("RGB")
    draw = ImageDraw.Draw(card)

    font_name = _load_font(36, bold=True)
    font_value = _load_font(30, bold=True)
    font_farmer_id = _load_font(58, bold=True)

    # Measured coordinates on 1280x866 template/front.jpeg:
    # Name label:    y=204..227, x=294..439
    # Gender label:  y=303..321, x=293..420
    # DOB label:     y=347..371, x=295..376
    # Mobile label:  y=397..421, x=295..414
    # Aadhaar label: y=452..471, x=292..435
    if record.name.strip():
        name_lines = _wrap_text(draw, record.name.strip(), font_name, max_width=495)
        y_name = 190
        for line in name_lines[:2]:
            draw.text((458, y_name), line, fill=TEXT_GREEN, font=font_name)
            y_name += 44

    if record.gender.strip():
        draw.text((442, 290), record.gender.strip(), fill=TEXT_DARK, font=font_value)

    if record.dob.strip():
        draw.text((396, 338), record.dob.strip(), fill=TEXT_DARK, font=font_value)

    if record.mobile.strip():
        draw.text((434, 388), record.mobile.strip(), fill=TEXT_DARK, font=font_value)

    if record.aadhaar.strip():
        draw.text((454, 439), record.aadhaar.strip(), fill=TEXT_DARK, font=font_value)

    # Replace placeholder QR inside white square (measured black area: x=986..1223, y=344..581)
    try:
        qr_img = _build_qr_image(record, size=248)
        draw.rectangle((972, 330, 1237, 595), fill=WHITE)
        card.paste(qr_img, (980, 338))
    except Exception:
        pass

    # Bottom banner Farmer ID (measured yellow "Farmer ID": x=94..479, y=672..732)
    if record.farmer_id.strip():
        draw.text((516, 660), f": {record.farmer_id.strip()}", fill=BANNER_YELLOW, font=font_farmer_id)

    return card


def generate_back_card(record: FarmerRecord) -> Image.Image:
    """Render the populated back side of the Farmer ID card."""
    card = Image.open(BACK_TEMPLATE).convert("RGB")
    draw = ImageDraw.Draw(card)

    font_addr = _load_font(30, bold=False)
    font_row = _load_font(22, bold=True)
    font_row_small = _load_font(19, bold=True)

    # Address area (below "Address" header, avoiding top-right leaf)
    if record.address.strip():
        addr_lines = _wrap_text(draw, record.address.strip(), font_addr, max_width=860)
        y_addr = 136
        for line in addr_lines[:4]:
            draw.text((78, y_addr), line, fill=TEXT_DARK, font=font_addr)
            y_addr += 40

    # Land Details table columns (measured header x-starts on 1280x866 template/back.jpeg)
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
                fitted = _fit_text(draw, val, active_font, max_w)
                draw.text((x, y), fitted, fill=TEXT_DARK, font=active_font)

            # Subtle divider line between rows
            if idx < min(len(land_rows), max_rows) - 1:
                line_y = y + row_height - 14
                draw.line((74, line_y, 1236, line_y), fill=LINE_MUTED, width=1)

    return card


def generate_id_cards(record: FarmerRecord) -> tuple[Image.Image, Image.Image]:
    """Generate both front and back Farmer ID card images."""
    return generate_front_card(record), generate_back_card(record)


def export_cards_as_pdf(front_img: Image.Image, back_img: Image.Image, output_path: Path | str) -> Path:
    """Save front and back cards as a 2-page print-ready PDF."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    front_rgb = front_img.convert("RGB")
    back_rgb = back_img.convert("RGB")
    front_rgb.save(out, "PDF", resolution=300.0, save_all=True, append_images=[back_rgb])
    return out
