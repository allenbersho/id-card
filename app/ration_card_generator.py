"""Qt QPainter-based Tamil Nadu Smart Ration Card generator.

Uses QPainter with the Windows system font 'Nirmala UI' (C:\\Windows\\Fonts\\Nirmala.ttc)
so Tamil combining vowel signs and ligatures shape accurately via native HarfBuzz / DirectWrite.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath

from app.card_generator import (
    RATION_BACK_TEMPLATE,
    RATION_FRONT_TEMPLATE,
    CardDimensions,
    _apply_bleed_and_corners,
    export_card_as_png,
    export_cards_as_pdf,
)
from app.models import RationRecord
from app.ration_extractor import TAMIL_FONT_FAMILY

# Native template pixel sizes
FRONT_W = 1535
FRONT_H = 966
BACK_W = 1538
BACK_H = 949


def _qimage_to_pil(qimg: QImage) -> Image.Image:
    """Convert a QImage (RGB32/ARGB32) into a Pillow RGB Image."""
    rgb = qimg.convertToFormat(QImage.Format.Format_RGB888)
    ptr = rgb.constBits()
    # Respect Qt row stride (bytesPerLine) for safe alignment
    return Image.frombuffer(
        "RGB",
        (rgb.width(), rgb.height()),
        bytes(ptr),
        "raw",
        "RGB",
        rgb.bytesPerLine(),
        1,
    ).copy()


def _pil_to_qimage(pil_img: Image.Image) -> QImage:
    rgb = pil_img.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    return QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888).copy()


def _format_dob_display(dob: str) -> str:
    """Format '03-Jun-1980' -> '03/06/1980' to match the printed card style."""
    import re

    months = {
        "jan": "01", "feb": "02", "mar": "03", "apr": "04",
        "may": "05", "jun": "06", "jul": "07", "aug": "08",
        "sep": "09", "oct": "10", "nov": "11", "dec": "12",
    }
    m = re.fullmatch(r"(\d{1,2})[\-\s/]([A-Za-z]{3,})[\-\s/](\d{4})", dob.strip())
    if m:
        day = m.group(1).zfill(2)
        mon = months.get(m.group(2)[:3].lower())
        if mon:
            return f"{day}/{mon}/{m.group(3)}"
    return dob.strip()


def _build_full_address(rec: RationRecord) -> str:
    """Combine extracted address lines cleanly like the reference card."""
    parts = [p.strip().rstrip(",") for p in (
        rec.address_line1,
        rec.address_line2,
        rec.address_line3,
        rec.village,
        rec.taluk,
    ) if p.strip()]
    base = ", ".join(parts)
    dist = rec.district.strip()
    pin = rec.pincode.strip()
    if dist and pin:
        return f"{base}, {dist}- {pin}" if base else f"{dist}- {pin}"
    if dist:
        return f"{base}, {dist}" if base else dist
    if pin:
        return f"{base} - {pin}" if base else pin
    return base


def _build_qr_qimage(qr_text: str, size: int) -> QImage | None:
    text = qr_text.strip()
    if not text:
        return None
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=1,
        )
        qr.add_data(text)
        qr.make(fit=True)
        pil_qr = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        pil_qr = pil_qr.resize((max(32, size), max(32, size)), Image.Resampling.NEAREST)
        return _pil_to_qimage(pil_qr)
    except Exception:
        return None


def _draw_cover_photo(painter: QPainter, photo_bytes: bytes, rect: QRectF) -> None:
    """Draw the family head portrait filling rect cleanly (center-cropped, no distortion)."""
    if not photo_bytes:
        return
    qimg = QImage()
    if not qimg.loadFromData(photo_bytes) or qimg.isNull():
        return

    src_w, src_h = qimg.width(), qimg.height()
    target_ratio = rect.width() / rect.height()
    src_ratio = src_w / src_h

    if src_ratio > target_ratio:
        crop_w = src_h * target_ratio
        crop_x = (src_w - crop_w) / 2.0
        src_rect = QRectF(crop_x, 0, crop_w, src_h)
    else:
        crop_h = src_w / target_ratio
        crop_y = (src_h - crop_h) / 2.0
        src_rect = QRectF(0, crop_y, src_w, crop_h)

    painter.save()
    clip = QPainterPath()
    clip.addRect(rect)
    painter.setClipPath(clip)
    painter.drawImage(rect, qimg, src_rect)
    painter.restore()


def _tamil_font(pixel_size: int, bold: bool = True) -> QFont:
    font = QFont(TAMIL_FONT_FAMILY)
    font.setPixelSize(max(10, pixel_size))
    font.setBold(bold)
    return font


def _prepare_qimage(template_path: Path, dims: CardDimensions, base_w: int, base_h: int) -> tuple[QImage, float, float]:
    base = Image.open(template_path).convert("RGB")
    tw, th = dims.card_pixel_size
    if (tw, th) != base.size:
        base = base.resize((tw, th), Image.Resampling.LANCZOS)
    return _pil_to_qimage(base), tw / base_w, th / base_h


def generate_ration_front(
    record: RationRecord,
    dims: CardDimensions | None = None,
    keep_alpha: bool = False,
) -> Image.Image:
    """Render the populated front side of the Tamil Nadu Smart Ration Card."""
    dims = dims or CardDimensions(width=FRONT_W, height=FRONT_H, unit="px", dpi=300)
    qimg, sx, sy = _prepare_qimage(RATION_FRONT_TEMPLATE, dims, FRONT_W, FRONT_H)
    sf = min(sx, sy) * max(0.5, min(2.0, dims.font_scale))

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    # 1. Family head photograph inside the left light-green frame
    photo_rect = QRectF(36 * sx, 388 * sy, 306 * sx, 362 * sy)
    _draw_cover_photo(painter, record.photo_bytes, photo_rect)

    # 2. Card.Type (NPHH) centered in top black box (x=33..344, y=774..835)
    painter.setPen(QColor("#111111"))
    if record.nfsa_type.strip():
        painter.setFont(_tamil_font(round(36 * sf), bold=True))
        box1 = QRectF(36 * sx, 774 * sy, 304 * sx, 61 * sy)
        painter.drawText(box1, Qt.AlignmentFlag.AlignCenter, record.nfsa_type.strip())

    # 3. Card.No / UFC centered in bottom black box (x=33..344, y=856..917)
    card_id = (record.ufc_number or record.card_number).strip()
    if card_id:
        painter.setFont(_tamil_font(round(34 * sf), bold=True))
        box2 = QRectF(36 * sx, 856 * sy, 304 * sx, 61 * sy)
        painter.drawText(box2, Qt.AlignmentFlag.AlignCenter, card_id)

    # 4. Right-hand Tamil text fields aligned cleanly after the colons
    value_x = 918 * sx
    value_w = (FRONT_W - 938) * sx
    painter.setPen(QColor("#141414"))

    # Family Head (குடும்பத் தலைவரின் பெயர் :)
    if record.head_name.strip():
        painter.setFont(_tamil_font(round(31 * sf), bold=True))
        painter.drawText(
            QRectF(value_x, 386 * sy, value_w, 54 * sy),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            record.head_name.strip(),
        )

    # Father / Husband (தந்தை / கணவரின் பெயர் :)
    if record.father_or_husband.strip():
        painter.setFont(_tamil_font(round(30 * sf), bold=True))
        painter.drawText(
            QRectF(value_x, 452 * sy, value_w, 54 * sy),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            record.father_or_husband.strip(),
        )

    # D.O.B (பிறந்த தேதி :)
    if record.dob.strip():
        painter.setFont(_tamil_font(round(30 * sf), bold=True))
        painter.drawText(
            QRectF(value_x, 522 * sy, value_w, 54 * sy),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            _format_dob_display(record.dob),
        )

    # Address (முகவரி :)
    full_addr = _build_full_address(record)
    if full_addr:
        painter.setFont(_tamil_font(round(29 * sf), bold=True))
        painter.drawText(
            QRectF(560 * sx, 600 * sy, 930 * sx, 250 * sy),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            full_addr,
        )

    painter.end()
    pil_card = _qimage_to_pil(qimg)
    return _apply_bleed_and_corners(pil_card, dims, keep_alpha=keep_alpha)


def generate_ration_back(
    record: RationRecord,
    dims: CardDimensions | None = None,
    keep_alpha: bool = False,
) -> Image.Image:
    """Render the populated back side of the Tamil Nadu Smart Ration Card."""
    dims = dims or CardDimensions(width=BACK_W, height=BACK_H, unit="px", dpi=300)
    qimg, sx, sy = _prepare_qimage(RATION_BACK_TEMPLATE, dims, BACK_W, BACK_H)
    sf = min(sx, sy) * max(0.5, min(2.0, dims.font_scale))

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    # 1. Family Members bullet list on the left (no duplicate "குடும்ப உறுப்பினர்கள் - N" line!)
    members = [m for m in record.members if m.name.strip()]
    if members:
        count = len(members)
        font_px = round((31 if count <= 5 else 25) * sf)
        step_y = (68 if count <= 5 else max(46, 360 // count)) * sy
        painter.setFont(_tamil_font(font_px, bold=True))
        painter.setPen(QColor("#141414"))

        y = 148 * sy
        for m in members[:7]:
            painter.drawText(
                QRectF(36 * sx, y, 520 * sx, step_y),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"•  {m.name.strip()}",
            )
            y += step_y

    # 2. Total count right after "மொத்த எண்ணிக்கை -" (measured text x=100..514, y=619..656)
    total_text = record.total_members.strip()
    if not total_text and members:
        total_text = str(len(members) + (1 if record.head_name.strip() else 0))
    if total_text:
        painter.setFont(_tamil_font(round(36 * sf), bold=True))
        painter.setPen(QColor("#111111"))
        painter.drawText(
            QRectF(526 * sx, 608 * sy, 120 * sx, 56 * sy),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            total_text,
        )

    # 3. Shop.No & Year above the QR box (right of the green shop icon)
    painter.setPen(QColor("#111111"))
    if record.shop_code.strip():
        painter.setFont(_tamil_font(round(31 * sf), bold=True))
        painter.drawText(
            QRectF(666 * sx, 162 * sy, 310 * sx, 44 * sy),
            Qt.AlignmentFlag.AlignCenter,
            record.shop_code.strip(),
        )
    if record.year.strip():
        painter.setFont(_tamil_font(round(40 * sf), bold=True))
        painter.drawText(
            QRectF(666 * sx, 206 * sy, 310 * sx, 52 * sy),
            Qt.AlignmentFlag.AlignCenter,
            record.year.strip(),
        )

    # 4. Crisp QR Code centered inside the dark-green frame (white inner: x=600..948, y=291..646)
    qr_payload = record.qr_data.strip()
    if not qr_payload:
        parts = [p for p in (record.ufc_number or record.card_number, record.head_name, record.nfsa_type, record.shop_code) if p]
        qr_payload = "\n".join(parts)
    if qr_payload:
        qr_side = round(min(330 * sx, 330 * sy))
        qr_qimg = _build_qr_qimage(qr_payload, qr_side)
        if qr_qimg is not None:
            cx = (600 + 948) / 2.0 * sx
            cy = (291 + 646) / 2.0 * sy
            dst = QRectF(cx - qr_side / 2.0, cy - qr_side / 2.0, qr_side, qr_side)
            painter.fillRect(QRectF(602 * sx, 293 * sy, 344 * sx, 351 * sy), QColor("#FFFFFF"))
            painter.drawImage(dst, qr_qimg)

    painter.end()
    pil_card = _qimage_to_pil(qimg)
    return _apply_bleed_and_corners(pil_card, dims, keep_alpha=keep_alpha)


def generate_ration_cards(
    record: RationRecord,
    dims: CardDimensions | None = None,
    keep_alpha: bool = False,
) -> tuple[Image.Image, Image.Image]:
    """Generate both front and back Tamil Nadu Smart Ration Card images."""
    return (
        generate_ration_front(record, dims=dims, keep_alpha=keep_alpha),
        generate_ration_back(record, dims=dims, keep_alpha=keep_alpha),
    )


__all__ = [
    "generate_ration_front",
    "generate_ration_back",
    "generate_ration_cards",
    "export_card_as_png",
    "export_cards_as_pdf",
]
