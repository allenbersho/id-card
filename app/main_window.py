"""Main desktop window for the Farmer ID Card Generation Software."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.card_generator import (
    CARD_PRESETS,
    CardDimensions,
    export_card_as_png,
    export_cards_as_pdf,
    generate_id_cards,
)
from app.extractor import extract_farmer_record, validate_record
from app.models import FarmerRecord, LandDetail
from app.paths import (
    AGRI_TEMPLATE_DIR,
    APP_ICON_PATH,
    APP_LOGO_PATH,
    ASSETS_DIR,
    PROJECT_ROOT,
    RATION_TEMPLATE_DIR,
    TEMPLATE_DIR,
)
from app.ration_window import RationCardPage

LAND_COLUMNS = ["District", "Sub Dist", "Village", "Khata", "Khasra", "Area"]
SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F3F7F4;
    color: #163020;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QWidget#HeaderBanner {
    background-color: #084C2E;
    border-radius: 8px;
}
QLabel#HeaderTitle {
    color: #FFFFFF;
    font-size: 20px;
    font-weight: 700;
    background: transparent;
}
QLabel#HeaderSubtitle {
    color: #D7EADF;
    font-size: 12px;
    background: transparent;
}
QWidget#HomePage {
    background-color: #FFFFFF;
    color: #084C2E;
}
QWidget#HomeBody {
    background: transparent;
}
QWidget#HomeTopBar {
    background-color: rgba(255, 255, 255, 242);
    border-bottom: 1px solid #C9DDD1;
}
QLabel#HomeBrandTitle {
    color: #084C2E;
    font-size: 18px;
    font-weight: 800;
    background: transparent;
}
QLabel#HomeBrandSub {
    color: #4A6657;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}
QLabel#HomeVersionChip {
    background-color: #E8F4ED;
    color: #084C2E;
    border: 1px solid #B3D4C0;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#HomeEyebrow {
    color: #0E6940;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    background: transparent;
}
QLabel#HomeHeroTitle {
    color: #084C2E;
    font-size: 30px;
    font-weight: 800;
    background: transparent;
}
QLabel#HomeHeroSubtitle {
    color: #3E5D4C;
    font-size: 14px;
    background: transparent;
}
QFrame#HomeSelectCard {
    background-color: #FFFFFF;
    border: 1.5px solid #BDD6C7;
    border-radius: 14px;
}
QFrame#HomeSelectCard:hover {
    border: 2px solid #084C2E;
    background-color: #FAFCFB;
}
QFrame#HomeSelectCardDisabled {
    background-color: #FFFFFF;
    border: 1.5px solid #D2E1D8;
    border-radius: 14px;
}
QFrame#HomeThumbFrame {
    background-color: #F3F8F5;
    border: 1px solid #D2E2D8;
    border-radius: 10px;
}
QLabel#HomeCardTitle {
    color: #084C2E;
    font-size: 18px;
    font-weight: 700;
    background: transparent;
}
QLabel#HomeCardDesc {
    color: #466353;
    font-size: 13px;
    background: transparent;
}
QLabel#ReadyBadge {
    background-color: #ECFDF3;
    color: #067647;
    border: 1px solid #ABEFC6;
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#HomeActionBtn {
    background-color: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #063D25, stop: 1 #0F7045
    );
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 10px 16px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#HomeActionBtn:hover {
    background-color: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #0A5233, stop: 1 #168A56
    );
}
QPushButton#HomeDisabledBtn {
    background-color: #EFF4F1;
    color: #849B8E;
    border: 1px solid #D2E0D8;
    border-radius: 8px;
    padding: 10px 16px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#NavButton {
    background-color: #126942;
    color: #FFFFFF;
    border: 1px solid #2B8A5E;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 600;
}
QPushButton#NavButton:hover {
    background-color: #198051;
}
QFrame#SelectCard {
    background-color: #FFFFFF;
    border: 2px solid #C9DDD1;
    border-radius: 14px;
}
QFrame#SelectCard:hover {
    border: 2px solid #084C2E;
    background-color: #F8FCF9;
}
QFrame#SelectCardDisabled {
    background-color: #F8FAF8;
    border: 2px solid #D3DDD7;
    border-radius: 14px;
}
QLabel#CardOptionTitle {
    color: #084C2E;
    font-size: 19px;
    font-weight: 700;
    background: transparent;
}
QLabel#CardOptionDesc {
    color: #4A6657;
    font-size: 12px;
    background: transparent;
}
QLabel#ComingSoonBadge {
    background-color: #FFF3CD;
    color: #856404;
    border: 1px solid #FFEEBA;
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
}
QFrame#ProgressCard {
    background-color: #EAF5EE;
    border: 1px solid #9ECBAE;
    border-radius: 8px;
}
QLabel#ProgressTitle {
    color: #084C2E;
    font-size: 13px;
    font-weight: 700;
    background: transparent;
}
QLabel#ProgressStep {
    color: #2E5A40;
    font-size: 12px;
    background: transparent;
}
QProgressBar#ExtractProgress {
    background-color: #D6E7DC;
    border: none;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    color: #084C2E;
    font-size: 10px;
    font-weight: 700;
}
QProgressBar#ExtractProgress::chunk {
    background-color: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #084C2E, stop: 0.7 #16804E, stop: 1 #F2C900
    );
    border-radius: 6px;
}
QFrame#PreviewStatusBar {
    background-color: #EAF5EE;
    border: 1px solid #B6D8C2;
    border-radius: 6px;
}
QFrame#PreviewStatusBarDone {
    background-color: #F4F9F6;
    border: 1px solid #D5E6DC;
    border-radius: 6px;
}
QProgressBar#PreviewLoader {
    background-color: #D6E7DC;
    border: none;
    border-radius: 4px;
    height: 6px;
}
QProgressBar#PreviewLoader::chunk {
    background-color: #084C2E;
    border-radius: 4px;
}
QWidget#DetailsTabBody, QWidget#PreviewTabBody {
    background-color: #FFFFFF;
}
QLabel#WarningBox {
    background-color: #FFF8E1;
    color: #7A4F01;
    border: 1px solid #F2C94C;
    border-radius: 6px;
    padding: 8px 10px;
    font-size: 12px;
}
QLabel#OkBox {
    background-color: #E8F5E9;
    color: #1B5E20;
    border: 1px solid #A5D6A7;
    border-radius: 6px;
    padding: 8px 10px;
    font-size: 12px;
}
QFrame#DropZone, QWidget#DropZone {
    background-color: #FFFFFF;
    border: 2px dashed #2E7D52;
    border-radius: 10px;
}
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #C9DDD1;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px;
    font-weight: 600;
    color: #084C2E;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QPushButton {
    background-color: #084C2E;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #0E6940;
}
QPushButton:disabled {
    background-color: #A7BFB2;
    color: #EDF3EF;
}
QPushButton#SecondaryButton {
    background-color: #E3EFE8;
    color: #084C2E;
    border: 1px solid #B6D0C0;
}
QPushButton#SecondaryButton:hover {
    background-color: #D3E7DC;
}
QLineEdit, QTextEdit, QListWidget, QComboBox, QTableWidget {
    background-color: #FAFDFB;
    border: 1px solid #C2D6CA;
    border-radius: 6px;
    padding: 5px;
    color: #163020;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #084C2E;
}
QHeaderView::section {
    background-color: #E3EFE8;
    color: #084C2E;
    font-weight: 600;
    padding: 5px;
    border: 1px solid #C9DDD1;
}
QTabWidget::pane {
    border: 1px solid #C9DDD1;
    border-radius: 6px;
    background-color: #FFFFFF;
}
QTabBar::tab {
    background-color: #E3EFE8;
    color: #084C2E;
    padding: 7px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #084C2E;
    color: #FFFFFF;
}
QStatusBar {
    background-color: #E8F1EC;
    color: #163020;
}
"""


def _pil_to_qpixmap(pil_img, preview_bg: bool = False) -> QPixmap:
    """Convert a Pillow RGB or RGBA Image into a QPixmap.

    When preview_bg is True and the image has an alpha channel (rounded corners / bleed),
    composite it over a subtle light neutral mat so the card edges are clearly visible.
    """
    if preview_bg and pil_img.mode == "RGBA":
        from PIL import Image as _PILImage

        bg = _PILImage.new("RGBA", pil_img.size, (226, 232, 228, 255))
        bg.alpha_composite(pil_img)
        pil_img = bg.convert("RGB")
    if pil_img.mode == "RGBA":
        data = pil_img.tobytes("raw", "RGBA")
        qimg = QImage(data, pil_img.width, pil_img.height, pil_img.width * 4, QImage.Format.Format_RGBA8888)
        return QPixmap.fromImage(qimg.copy())
    rgb = pil_img.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


def _add_preview_bleed_guide(pil_img, dims: CardDimensions):
    """Return a copy of the card image with a subtle dashed trim guide when bleed > 0."""
    bleed = dims.bleed_px
    if bleed <= 0:
        return pil_img
    from PIL import ImageDraw as _ImageDraw

    copy_img = pil_img.copy()
    draw = _ImageDraw.Draw(copy_img)
    x1, y1 = bleed, bleed
    x2, y2 = copy_img.width - bleed - 1, copy_img.height - bleed - 1
    dash_color = (180, 70, 70, 200) if copy_img.mode == "RGBA" else (180, 70, 70)
    dash = 10
    for x in range(x1, x2, dash * 2):
        draw.line((x, y1, min(x + dash, x2), y1), fill=dash_color, width=max(1, round(dims.dpi / 150)))
        draw.line((x, y2, min(x + dash, x2), y2), fill=dash_color, width=max(1, round(dims.dpi / 150)))
    for y in range(y1, y2, dash * 2):
        draw.line((x1, y, x1, min(y + dash, y2)), fill=dash_color, width=max(1, round(dims.dpi / 150)))
        draw.line((x2, y, x2, min(y + dash, y2)), fill=dash_color, width=max(1, round(dims.dpi / 150)))
    return copy_img


def _copy_record(rec: FarmerRecord) -> FarmerRecord:
    """Create a thread-safe snapshot copy of a FarmerRecord for background rendering."""
    return FarmerRecord(
        source_pdf=rec.source_pdf,
        name=rec.name,
        gender=rec.gender,
        dob=rec.dob,
        mobile=rec.mobile,
        aadhaar=rec.aadhaar,
        farmer_id=rec.farmer_id,
        address=rec.address,
        photo_bytes=rec.photo_bytes,
        land_details=[
            LandDetail(d.district, d.sub_dist, d.village, d.khata, d.khasra, d.area)
            for d in rec.land_details
        ],
        raw_text=rec.raw_text,
        extraction_method=rec.extraction_method,
        warnings=list(rec.warnings),
        extracted=rec.extracted,
    )


class PreviewRenderWorker(QThread):
    """Background worker that renders high-res Front & Back cards without blocking the UI."""

    rendered = Signal(int, object, object, object)  # (seq, dims, front_img, back_img)

    def __init__(self, seq: int, record: FarmerRecord, dims: CardDimensions, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.seq = seq
        self.record = record
        self.dims = dims

    def run(self) -> None:
        front_img, back_img = generate_id_cards(
            self.record,
            dims=self.dims,
            keep_alpha=(self.dims.corner_radius_mm > 0 or self.dims.bleed_mm > 0),
        )
        self.rendered.emit(self.seq, self.dims, front_img, back_img)


def _find_asset_image(stem: str) -> Path | None:
    """Look up assets/<stem>.(png|jpg|jpeg|webp) if the user added an image."""
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = ASSETS_DIR / f"{stem}{ext}"
        if candidate.exists():
            return candidate
    return None


def _make_placeholder_pixmap(title: str, subtitle: str, bg_hex: str, accent_hex: str, width: int = 340, height: int = 210) -> QPixmap:
    """Draw a clean card preview placeholder when a custom option image is not added yet."""
    pm = QPixmap(width, height)
    pm.fill(QColor(bg_hex))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Top header strip
    painter.fillRect(0, 0, width, 46, QColor(accent_hex))

    painter.setPen(QColor("#FFFFFF"))
    title_font = QFont("Segoe UI", 14, QFont.Weight.Bold)
    painter.setFont(title_font)
    painter.drawText(16, 30, title)

    painter.setPen(QColor("#365445"))
    sub_font = QFont("Segoe UI", 10)
    painter.setFont(sub_font)
    painter.drawText(16, height // 2 + 4, width - 32, 60, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, subtitle)

    painter.setPen(QColor(accent_hex))
    painter.drawRoundedRect(1, 1, width - 2, height - 2, 10, 10)
    painter.end()
    return pm


class _HomeCanvas(QWidget):
    """Custom-painted white/emerald/forest-green wave backdrop for the Home screen."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("HomePage")

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        h = float(self.height())

        # Base crisp white -> soft mint-green gradient
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#FFFFFF"))
        bg.setColorAt(0.72, QColor("#F3F9F5"))
        bg.setColorAt(1.0, QColor("#E6F2EB"))
        painter.fillRect(self.rect(), bg)

        # Faint flowing watermark curves across the light canvas
        wave_pen = QPen(QColor(170, 206, 184, 70), 1.2)
        painter.setPen(wave_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(6):
            y_base = h * (0.18 + i * 0.105)
            path = QPainterPath()
            path.moveTo(0, y_base)
            path.cubicTo(w * 0.28, y_base - 24, w * 0.68, y_base + 24, w, y_base - 6)
            painter.drawPath(path)

        # Bottom layered forest-green decorative wave banner
        wave_h = min(92.0, max(64.0, h * 0.115))
        y_top = h - wave_h

        # Back lighter emerald ribbon
        back_wave = QPainterPath()
        back_wave.moveTo(0, y_top + 10)
        back_wave.cubicTo(w * 0.30, y_top + 48, w * 0.66, y_top - 12, w, y_top + 14)
        back_wave.lineTo(w, h)
        back_wave.lineTo(0, h)
        back_wave.closeSubpath()
        grad_back = QLinearGradient(0, y_top, w, h)
        grad_back.setColorAt(0.0, QColor("#0B5E39"))
        grad_back.setColorAt(0.55, QColor("#158553"))
        grad_back.setColorAt(1.0, QColor("#0A4D2E"))
        painter.fillPath(back_wave, grad_back)

        # Front deep forest-green wave
        front_wave = QPainterPath()
        front_wave.moveTo(0, y_top + 26)
        front_wave.cubicTo(w * 0.36, y_top + 60, w * 0.68, y_top + 8, w, y_top + 30)
        front_wave.lineTo(w, h)
        front_wave.lineTo(0, h)
        front_wave.closeSubpath()
        grad_front = QLinearGradient(0, y_top + 10, w, h)
        grad_front.setColorAt(0.0, QColor("#042617"))
        grad_front.setColorAt(0.45, QColor("#084C2E"))
        grad_front.setColorAt(1.0, QColor("#031E12"))
        painter.fillPath(front_wave, grad_front)

        # Crisp top deep-green accent bar & subtle side frame border
        top_grad = QLinearGradient(0, 0, w, 0)
        top_grad.setColorAt(0.0, QColor("#042818"))
        top_grad.setColorAt(0.5, QColor("#0E6940"))
        top_grad.setColorAt(1.0, QColor("#042818"))
        painter.fillRect(0, 0, int(w), 7, top_grad)

        frame_pen = QPen(QColor("#074328"), 3)
        painter.setPen(frame_pen)
        painter.drawLine(0, 0, 0, int(h))
        painter.drawLine(int(w) - 1, 0, int(w) - 1, int(h))
        painter.end()


class _CrimsonDoubleRule(QWidget):
    """Subtle horizontal emerald double-rule ornament flanking the welcome eyebrow."""

    def __init__(self, width: int = 58, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(width, 10)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setPen(QPen(QColor("#0E6940"), 1.3))
        p.drawLine(0, 2, self.width(), 2)
        p.drawLine(0, 6, self.width(), 6)
        p.end()


class _BrandMark(QWidget):
    """Clean circular royal-blue brand emblem with 'A' monogram for Alen CardStudio."""

    def __init__(self, size: int = 36, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad = QLinearGradient(0, 0, self.width(), self.height())
        grad.setColorAt(0.0, QColor("#1A2B6D"))
        grad.setColorAt(1.0, QColor("#2B62B3"))
        p.setBrush(grad)
        p.setPen(QPen(QColor("#0B204A"), 1.2))
        p.drawEllipse(1, 1, self.width() - 2, self.height() - 2)
        p.setPen(QColor("#FFFFFF"))
        font = QFont("Segoe UI", round(self.height() * 0.44), QFont.Weight.Bold)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "A")
        p.end()


class SelectionCard(QFrame):
    """Clickable option card on the Home screen."""

    clicked = Signal()

    def __init__(
        self,
        title: str,
        description: str,
        pixmap: QPixmap,
        button_text: str,
        enabled_action: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.enabled_action = enabled_action
        self.setObjectName("HomeSelectCard" if enabled_action else "HomeSelectCardDisabled")
        self.setFixedWidth(390)
        self.setFixedHeight(410)
        if enabled_action:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

        # Subtle modern elevation shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(22)
        shadow.setXOffset(0)
        shadow.setYOffset(6)
        shadow.setColor(QColor(16, 24, 40, 18))
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        thumb_frame = QFrame()
        thumb_frame.setObjectName("HomeThumbFrame")
        thumb_frame.setFixedHeight(210)
        thumb_layout = QVBoxLayout(thumb_frame)
        thumb_layout.setContentsMargins(8, 8, 8, 8)
        img_label = QLabel()
        img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img_label.setStyleSheet("background: transparent; border: none;")
        img_label.setPixmap(
            pixmap.scaled(334, 194, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )
        thumb_layout.addWidget(img_label)
        layout.addWidget(thumb_frame)

        title_row = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("HomeCardTitle")
        title_row.addWidget(title_label)
        title_row.addStretch()
        if enabled_action:
            badge = QLabel("●  Ready")
            badge.setObjectName("ReadyBadge")
        else:
            badge = QLabel("Coming Soon")
            badge.setObjectName("ComingSoonBadge")
        title_row.addWidget(badge)
        layout.addLayout(title_row)

        desc_label = QLabel(description)
        desc_label.setObjectName("HomeCardDesc")
        desc_label.setWordWrap(True)
        desc_label.setFixedHeight(44)
        desc_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(desc_label)

        self.action_btn = QPushButton(button_text)
        self.action_btn.setFixedHeight(40)
        if enabled_action:
            self.action_btn.setObjectName("HomeActionBtn")
            self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.action_btn.clicked.connect(self.clicked.emit)
        else:
            self.action_btn.setObjectName("HomeDisabledBtn")
            self.action_btn.setEnabled(False)
        layout.addWidget(self.action_btn)

    def mouseReleaseEvent(self, event) -> None:
        if self.enabled_action and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


class ExtractionWorker(QThread):
    """Background worker so PDF reading and offline OCR never freeze the UI."""

    progress = Signal(int, str)
    finished_record = Signal(object, object)  # (Path, FarmerRecord)

    def __init__(self, pdf_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.pdf_path = pdf_path

    def run(self) -> None:
        record = extract_farmer_record(
            self.pdf_path,
            progress_callback=lambda pct, msg: self.progress.emit(pct, msg),
        )
        self.finished_record.emit(self.pdf_path, record)


class PdfDropZone(QWidget):
    """Drag-and-drop area that prompts the user to upload PDF documents."""

    files_dropped = Signal(list)
    upload_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(130)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)

        title = QLabel("Upload Farmer Registration PDF")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 15px; font-weight: 700; color: #084C2E; background: transparent; border: none;"
        )

        subtitle = QLabel("Drag & drop PDF file(s) here, or click below")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #4A6657; background: transparent; border: none;")

        self.upload_button = QPushButton("Choose PDF File(s)")
        self.upload_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.upload_button.clicked.connect(self.upload_clicked.emit)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.upload_button, alignment=Qt.AlignmentFlag.AlignCenter)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            if any(url.toLocalFile().lower().endswith(".pdf") for url in event.mimeData().urls()):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        pdf_paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.toLocalFile().lower().endswith(".pdf")
        ]
        if pdf_paths:
            self.files_dropped.emit(pdf_paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class MainWindow(QMainWindow):
    """Primary desktop interface for uploading PDFs, extracting data, and manual editing."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Alen CardStudio")
        if APP_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(APP_ICON_PATH)))
        self.resize(1180, 760)
        self.setMinimumSize(940, 620)
        self.setStyleSheet(STYLESHEET)

        self.uploaded_files: list[Path] = []
        self.records: dict[Path, FarmerRecord] = {}
        self._manual_record = FarmerRecord(source_pdf="")
        self._generated_front = None
        self._generated_back = None
        self._current_dims = CardDimensions()
        self._updating_dims = False
        self._aspect_ratio = 85.6 / 54.0
        self._loading_form = False
        self._worker: ExtractionWorker | None = None
        self._spinner_idx = 0
        self._current_step_text = "Preparing..."

        self._spinner_timer = QTimer(self)
        self._spinner_timer.setInterval(90)
        self._spinner_timer.timeout.connect(self._tick_spinner)

        self._hide_progress_timer = QTimer(self)
        self._hide_progress_timer.setSingleShot(True)
        self._hide_progress_timer.timeout.connect(lambda: self.progress_card.hide())

        self._live_preview_timer = QTimer(self)
        self._live_preview_timer.setSingleShot(True)
        self._live_preview_timer.setInterval(200)
        self._live_preview_timer.timeout.connect(lambda: self._render_current_card(switch_tab=False, async_render=True))

        self._preview_worker: PreviewRenderWorker | None = None
        self._preview_seq = 0
        self._preview_pending = False
        self._preview_spinner_idx = 0
        self._preview_spinner_timer = QTimer(self)
        self._preview_spinner_timer.setInterval(90)
        self._preview_spinner_timer.timeout.connect(self._tick_preview_spinner)

        self._build_ui()
        self._load_template_previews()

    def _std_icon(self, sp: QStyle.StandardPixmap):
        return self.style().standardIcon(sp)

    def _build_ui(self) -> None:
        self.pages = QStackedWidget()
        self.home_page = self._build_home_page()
        self.agri_page = self._build_agri_page()
        self.ration_page = RationCardPage()
        self.ration_page.home_requested.connect(self.go_home_page)
        self.ration_page.status_message.connect(lambda msg: self.statusBar().showMessage(msg))

        self.pages.addWidget(self.home_page)    # index 0
        self.pages.addWidget(self.agri_page)    # index 1
        self.pages.addWidget(self.ration_page)  # index 2
        self.setCentralWidget(self.pages)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        status_bar.showMessage("Welcome to Alen CardStudio — Please choose a card type to get started.")

    def _build_home_page(self) -> QWidget:
        page = _HomeCanvas()
        outer_layout = QVBoxLayout(page)
        outer_layout.setContentsMargins(2, 7, 2, 0)
        outer_layout.setSpacing(0)

        # Clean civic-style top bar
        top_bar = QWidget()
        top_bar.setObjectName("HomeTopBar")
        top_bar.setFixedHeight(66)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(28, 0, 28, 0)
        top_layout.setSpacing(12)

        logo_source = APP_LOGO_PATH if APP_LOGO_PATH.exists() else APP_ICON_PATH
        if logo_source.exists():
            logo_label = QLabel()
            logo_label.setStyleSheet("background: transparent;")
            logo_pm = QPixmap(str(logo_source))
            logo_label.setPixmap(
                logo_pm.scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
            top_layout.addWidget(logo_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        else:
            brand_mark = _BrandMark(38)
            top_layout.addWidget(brand_mark, alignment=Qt.AlignmentFlag.AlignVCenter)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_col.setContentsMargins(0, 0, 0, 0)
        brand_title = QLabel("Alen CardStudio")
        brand_title.setObjectName("HomeBrandTitle")
        brand_sub = QLabel("ID Card Extraction & Print Suite")
        brand_sub.setObjectName("HomeBrandSub")
        brand_col.addWidget(brand_title)
        brand_col.addWidget(brand_sub)

        version_chip = QLabel("v1.2")
        version_chip.setObjectName("HomeVersionChip")
        version_chip.setFixedHeight(26)

        top_layout.addLayout(brand_col)
        top_layout.addStretch()
        top_layout.addWidget(version_chip, alignment=Qt.AlignmentFlag.AlignVCenter)
        outer_layout.addWidget(top_bar)

        # Centered body area
        body = QWidget()
        body.setObjectName("HomeBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(32, 20, 32, 16)
        body_layout.setSpacing(0)

        body_layout.addStretch(2)

        # Welcome hero block with subtle crimson double-rule accent
        eyebrow_row = QHBoxLayout()
        eyebrow_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eyebrow_row.setSpacing(12)
        eyebrow_row.addWidget(_CrimsonDoubleRule(62))
        eyebrow = QLabel("WELCOME")
        eyebrow.setObjectName("HomeEyebrow")
        eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eyebrow_row.addWidget(eyebrow)
        eyebrow_row.addWidget(_CrimsonDoubleRule(62))
        body_layout.addLayout(eyebrow_row)
        body_layout.addSpacing(8)

        hero_title = QLabel("Welcome to Alen CardStudio")
        hero_title.setObjectName("HomeHeroTitle")
        hero_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body_layout.addWidget(hero_title)
        body_layout.addSpacing(8)

        hero_sub = QLabel(
            "Select a card module below to extract registration details and generate print-ready ID cards."
        )
        hero_sub.setObjectName("HomeHeroSubtitle")
        hero_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero_sub.setWordWrap(True)
        body_layout.addWidget(hero_sub)
        body_layout.addSpacing(30)

        # Side-by-side option cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(28)
        cards_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Agri Card image: assets/agri_card.* or template/agricuture/front.jpeg
        agri_asset = _find_asset_image("agri_card")
        if agri_asset:
            agri_pm = QPixmap(str(agri_asset))
        elif (AGRI_TEMPLATE_DIR / "front.jpeg").exists():
            agri_pm = QPixmap(str(AGRI_TEMPLATE_DIR / "front.jpeg"))
        else:
            agri_pm = _make_placeholder_pixmap(
                "Agri Card",
                "Place template/agricuture/front.jpeg here.",
                "#EEF6F0",
                "#084C2E",
            )

        # Ration Card image: assets/ration_card.* or template/ration/front.jpeg
        ration_asset = _find_asset_image("ration_card")
        if ration_asset:
            ration_pm = QPixmap(str(ration_asset))
        elif (RATION_TEMPLATE_DIR / "front.jpeg").exists():
            ration_pm = QPixmap(str(RATION_TEMPLATE_DIR / "front.jpeg"))
        else:
            ration_pm = _make_placeholder_pixmap(
                "Ration Card",
                "Place template/ration/front.jpeg here\n(Coming in a future update)",
                "#F5F6F8",
                "#5A6B78",
            )

        self.agri_option_card = SelectionCard(
            title="Agri Card",
            description="Extract Farmer Registration PDFs, verify details & land records, and export Farmer ID cards.",
            pixmap=agri_pm,
            button_text="Open Agri Card  →",
            enabled_action=True,
        )
        self.agri_option_card.clicked.connect(self.open_agri_card_page)

        self.ration_option_card = SelectionCard(
            title="Ration Card",
            description="Extract Tamil Nadu TNPDS Family Card PDFs with full Tamil Unicode support.",
            pixmap=ration_pm,
            button_text="Open Ration Card  →",
            enabled_action=True,
        )
        self.ration_option_card.clicked.connect(self.open_ration_card_page)

        cards_row.addWidget(self.agri_option_card)
        cards_row.addWidget(self.ration_option_card)
        body_layout.addLayout(cards_row)

        body_layout.addStretch(3)

        # Clean production footer resting on the dark teal-navy wave banner
        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(12, 0, 12, 6)

        footer_left = QLabel("© 2026 Alen Net Center. All rights reserved.")
        footer_left.setStyleSheet("color: #DCE9F5; font-size: 11px; font-weight: 600; background: transparent;")

        footer_center = QLabel("Alen CardStudio")
        footer_center.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_center.setStyleSheet("color: #FFFFFF; font-size: 11px; font-weight: 700; background: transparent;")

        footer_right = QLabel("Desktop Edition  •  v1.2")
        footer_right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        footer_right.setStyleSheet("color: #B8D4E8; font-size: 11px; font-weight: 500; background: transparent;")

        footer_row.addWidget(footer_left, stretch=1)
        footer_row.addWidget(footer_center, stretch=1)
        footer_row.addWidget(footer_right, stretch=1)
        body_layout.addLayout(footer_row)

        outer_layout.addWidget(body, stretch=1)
        return page

    def open_agri_card_page(self) -> None:
        self.pages.setCurrentIndex(1)
        self.statusBar().showMessage("Agri Card Generator — Upload a Farmer Registration PDF to extract details.")

    def open_ration_card_page(self) -> None:
        self.pages.setCurrentIndex(2)
        self.statusBar().showMessage("Ration Card Extractor — Upload a Tamil Nadu TNPDS PDF to extract Tamil details.")

    def go_home_page(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.pages.setCurrentIndex(0)
        self.statusBar().showMessage("Select a card type to continue.")

    def _build_agri_page(self) -> QWidget:
        central = QWidget()
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(16, 16, 16, 12)
        root_layout.setSpacing(12)

        # Header banner with Home navigation button
        header = QWidget()
        header.setObjectName("HeaderBanner")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 20, 12)
        header_layout.setSpacing(14)

        self.home_button = QPushButton("  Home")
        self.home_button.setObjectName("NavButton")
        self.home_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_ArrowBack))
        self.home_button.setIconSize(QSize(16, 16))
        self.home_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.home_button.setToolTip("Return to card type selection")
        self.home_button.clicked.connect(self.go_home_page)
        header_layout.addWidget(self.home_button, alignment=Qt.AlignmentFlag.AlignVCenter)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Farmer ID Card Generator")
        title.setObjectName("HeaderTitle")
        subtitle = QLabel("Extract Farmer Registration PDFs, verify/edit details, and generate ID cards")
        subtitle.setObjectName("HeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        header_layout.addLayout(title_box, stretch=1)
        root_layout.addWidget(header)

        # Main split area
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel: Upload & file queue
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(12)

        self.drop_zone = PdfDropZone()
        self.drop_zone.upload_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogOpenButton))
        self.drop_zone.upload_clicked.connect(self.open_pdf_dialog)
        self.drop_zone.files_dropped.connect(self.add_pdf_files)
        left_layout.addWidget(self.drop_zone)

        queue_group = QGroupBox("Uploaded Registration PDFs")
        queue_layout = QVBoxLayout(queue_group)

        self.file_list = QListWidget()
        self.file_list.currentRowChanged.connect(self._on_file_selected)
        queue_layout.addWidget(self.file_list)

        queue_buttons = QHBoxLayout()
        self.clear_button = QPushButton("Clear List")
        self.clear_button.setObjectName("SecondaryButton")
        self.clear_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_TrashIcon))
        self.clear_button.clicked.connect(self.clear_files)
        self.clear_button.setEnabled(False)

        self.extract_button = QPushButton("Extract Details")
        self.extract_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_BrowserReload))
        self.extract_button.setEnabled(False)
        self.extract_button.clicked.connect(self.extract_selected_pdf)

        queue_buttons.addWidget(self.clear_button)
        queue_buttons.addWidget(self.extract_button, stretch=1)
        queue_layout.addLayout(queue_buttons)

        left_layout.addWidget(queue_group, stretch=1)
        splitter.addWidget(left_panel)

        # Right panel: Animated progress banner + Tabs
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        # Interactive extraction animation card
        self.progress_card = QFrame()
        self.progress_card.setObjectName("ProgressCard")
        progress_layout = QVBoxLayout(self.progress_card)
        progress_layout.setContentsMargins(14, 10, 14, 10)
        progress_layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.progress_title = QLabel("Extracting Farmer Details...")
        self.progress_title.setObjectName("ProgressTitle")
        self.progress_percent_label = QLabel("0%")
        self.progress_percent_label.setStyleSheet("color: #084C2E; font-weight: 700; background: transparent;")
        top_row.addWidget(self.progress_title, stretch=1)
        top_row.addWidget(self.progress_percent_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("ExtractProgress")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)

        self.progress_anim = QPropertyAnimation(self.progress_bar, b"value", self)
        self.progress_anim.setDuration(260)
        self.progress_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.progress_step_label = QLabel("Preparing...")
        self.progress_step_label.setObjectName("ProgressStep")

        # Stage indicator chips
        steps_row = QHBoxLayout()
        steps_row.setSpacing(8)
        self._step_chips: list[QLabel] = []
        for label_text in ("1. Read PDF", "2. OCR / Text", "3. Parse Fields", "4. Validate"):
            chip = QLabel(label_text)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chip.setStyleSheet(self._chip_style("pending"))
            self._step_chips.append(chip)
            steps_row.addWidget(chip)

        progress_layout.addLayout(top_row)
        progress_layout.addWidget(self.progress_bar)
        progress_layout.addWidget(self.progress_step_label)
        progress_layout.addLayout(steps_row)
        self.progress_card.hide()
        right_layout.addWidget(self.progress_card)

        self.tabs = QTabWidget()
        self.tabs.addTab(
            self._build_details_tab(),
            self._std_icon(QStyle.StandardPixmap.SP_FileDialogDetailedView),
            "Farmer Details (Editable)",
        )
        self.tabs.addTab(
            self._build_preview_tab(),
            self._std_icon(QStyle.StandardPixmap.SP_DesktopIcon),
            "Generated ID Card",
        )
        self.tabs.addTab(
            self._build_raw_text_tab(),
            self._std_icon(QStyle.StandardPixmap.SP_FileDialogContentsView),
            "Raw Extracted Text",
        )
        self.tabs.currentChanged.connect(self._on_tab_changed)
        right_layout.addWidget(self.tabs, stretch=1)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 4)
        root_layout.addWidget(splitter, stretch=1)
        return central

    @staticmethod
    def _chip_style(state: str) -> str:
        if state == "done":
            return (
                "background-color: #084C2E; color: #FFFFFF; border-radius: 10px; "
                "padding: 3px 8px; font-size: 11px; font-weight: 600;"
            )
        if state == "active":
            return (
                "background-color: #F2C900; color: #084C2E; border-radius: 10px; "
                "padding: 3px 8px; font-size: 11px; font-weight: 700;"
            )
        return (
            "background-color: #DCE9E1; color: #4A6657; border-radius: 10px; "
            "padding: 3px 8px; font-size: 11px;"
        )

    def _update_step_chips(self, percent: int) -> None:
        if percent >= 100:
            states = ["done", "done", "done", "done"]
        elif percent >= 88:
            states = ["done", "done", "done", "active"]
        elif percent >= 75:
            states = ["done", "done", "active", "pending"]
        elif percent >= 28:
            states = ["done", "active", "pending", "pending"]
        else:
            states = ["active", "pending", "pending", "pending"]
        for chip, st in zip(self._step_chips, states):
            chip.setStyleSheet(self._chip_style(st))

    def _tick_spinner(self) -> None:
        self._spinner_idx = (self._spinner_idx + 1) % len(SPINNER_FRAMES)
        frame = SPINNER_FRAMES[self._spinner_idx]
        self.progress_title.setText(f"{frame}  Extracting Farmer Details...")
        self.extract_button.setText(f"{frame} Extracting...")

    def _animate_progress_to(self, target: int) -> None:
        target = max(0, min(100, target))
        self.progress_anim.stop()
        self.progress_anim.setStartValue(self.progress_bar.value())
        self.progress_anim.setEndValue(target)
        self.progress_anim.start()
        self.progress_percent_label.setText(f"{target}%")
        self._update_step_chips(target)

    def _build_details_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #FFFFFF; }")

        container = QWidget()
        container.setObjectName("DetailsTabBody")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.selected_file_label = QLabel("No PDF selected yet. Upload a PDF to begin.")
        self.selected_file_label.setStyleSheet("color: #4A6657; font-style: italic;")
        self.selected_file_label.setWordWrap(True)
        layout.addWidget(self.selected_file_label)

        self.validation_banner = QLabel("")
        self.validation_banner.setWordWrap(True)
        self.validation_banner.hide()
        layout.addWidget(self.validation_banner)

        # Front side fields + Farmer Photo side-by-side (matches Ration Card)
        front_row = QHBoxLayout()
        front_row.setSpacing(12)

        front_group = QGroupBox("Front Card Details")
        form_layout = QFormLayout(front_group)
        form_layout.setSpacing(9)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Farmer full name (பெயர்)")

        self.gender_input = QComboBox()
        self.gender_input.setEditable(True)
        self.gender_input.addItems(["", "Male", "Female", "Other"])
        self.gender_input.setCurrentText("")

        self.dob_input = QLineEdit()
        self.dob_input.setPlaceholderText("DD/MM/YYYY")

        self.mobile_input = QLineEdit()
        self.mobile_input.setPlaceholderText("10-digit mobile number")

        self.aadhaar_input = QLineEdit()
        self.aadhaar_input.setPlaceholderText("XXXX XXXX 1234 or 12-digit Aadhaar")

        self.farmer_id_input = QLineEdit()
        self.farmer_id_input.setPlaceholderText("Farmer ID (shown on bottom banner)")

        form_layout.addRow("Name (பெயர்):", self.name_input)
        form_layout.addRow("Gender:", self.gender_input)
        form_layout.addRow("Date of Birth:", self.dob_input)
        form_layout.addRow("Mobile:", self.mobile_input)
        form_layout.addRow("Aadhaar:", self.aadhaar_input)
        form_layout.addRow("Farmer ID:", self.farmer_id_input)
        front_row.addWidget(front_group, stretch=3)

        photo_group = QGroupBox("Farmer Photo")
        photo_layout = QVBoxLayout(photo_group)
        photo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label = QLabel("No photo")
        self.photo_label.setFixedSize(116, 138)
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label.setStyleSheet(
            "border: 1px dashed #9EB8AA; border-radius: 6px; background: #FAFDFB; color: #5D7869; font-size: 11px;"
        )
        self.change_photo_btn = QPushButton("Change Photo")
        self.change_photo_btn.setObjectName("SecondaryButton")
        self.change_photo_btn.clicked.connect(self._choose_farmer_photo)
        photo_layout.addWidget(self.photo_label, alignment=Qt.AlignmentFlag.AlignCenter)
        photo_layout.addWidget(self.change_photo_btn)
        front_row.addWidget(photo_group, stretch=1)

        layout.addLayout(front_row)

        # Back side fields: Address
        back_group = QGroupBox("Back Card Details — Address")
        back_layout = QVBoxLayout(back_group)
        self.address_input = QTextEdit()
        self.address_input.setPlaceholderText("Full residential/farm address")
        self.address_input.setFixedHeight(74)
        back_layout.addWidget(self.address_input)
        layout.addWidget(back_group)

        # Back side fields: Land Details Table
        land_group = QGroupBox("Back Card Details — Land Details")
        land_layout = QVBoxLayout(land_group)

        self.land_table = QTableWidget(0, len(LAND_COLUMNS))
        self.land_table.setHorizontalHeaderLabels(LAND_COLUMNS)
        self.land_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.land_table.setMinimumHeight(140)
        land_layout.addWidget(self.land_table)

        land_btns = QHBoxLayout()
        self.add_row_btn = QPushButton("+ Add Land Row")
        self.add_row_btn.setObjectName("SecondaryButton")
        self.add_row_btn.clicked.connect(self._add_land_row)

        self.remove_row_btn = QPushButton("Remove Selected Row")
        self.remove_row_btn.setObjectName("SecondaryButton")
        self.remove_row_btn.clicked.connect(self._remove_selected_land_row)

        land_btns.addWidget(self.add_row_btn)
        land_btns.addWidget(self.remove_row_btn)
        land_btns.addStretch()
        land_layout.addLayout(land_btns)
        layout.addWidget(land_group)

        # Action row
        action_row = QHBoxLayout()
        self.reextract_btn = QPushButton("Re-extract from PDF")
        self.reextract_btn.setObjectName("SecondaryButton")
        self.reextract_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_BrowserReload))
        self.reextract_btn.setEnabled(False)
        self.reextract_btn.clicked.connect(self.extract_selected_pdf)

        self.generate_button = QPushButton("Generate & View ID Card")
        self.generate_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogApplyButton))
        self.generate_button.setEnabled(False)
        self.generate_button.clicked.connect(self.generate_and_show_card)

        action_row.addWidget(self.reextract_btn)
        action_row.addStretch()
        action_row.addWidget(self.generate_button)
        layout.addLayout(action_row)
        layout.addStretch()

        # Connect auto-save listeners so edits persist per PDF
        for widget in (
            self.name_input,
            self.dob_input,
            self.mobile_input,
            self.aadhaar_input,
            self.farmer_id_input,
        ):
            widget.textChanged.connect(self._sync_form_to_record)
        self.gender_input.currentTextChanged.connect(self._sync_form_to_record)
        self.address_input.textChanged.connect(self._sync_form_to_record)
        self.land_table.cellChanged.connect(self._sync_form_to_record)

        scroll.setWidget(container)
        return scroll

    def _build_raw_text_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        hint = QLabel(
            "This shows the raw text extracted from the PDF (via direct text or offline OCR). "
            "If any field was missed or misread, check it here and correct it in the Farmer Details tab."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #4A6657;")
        layout.addWidget(hint)

        self.raw_text_view = QTextEdit()
        self.raw_text_view.setReadOnly(True)
        self.raw_text_view.setPlaceholderText("Raw extracted text will appear here after extraction.")
        layout.addWidget(self.raw_text_view, stretch=1)
        return tab

    def _build_preview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #FFFFFF; }")

        tab = QWidget()
        tab.setObjectName("PreviewTabBody")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Card Dimensions & Print Quality panel
        dims_group = QGroupBox("Card Dimensions & Print Quality (Lossless Rendering)")
        dims_grid = QGridLayout(dims_group)
        dims_grid.setHorizontalSpacing(10)
        dims_grid.setVerticalSpacing(8)

        self.preset_combo = QComboBox()
        for label, *_ in CARD_PRESETS:
            self.preset_combo.addItem(label)
        self.preset_combo.addItem("Custom")
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)

        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["mm", "cm", "in", "px"])
        self.unit_combo.currentTextChanged.connect(self._on_unit_changed)

        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(1.0, 5000.0)
        self.width_spin.setDecimals(2)
        self.width_spin.setValue(85.6)
        self.width_spin.valueChanged.connect(self._on_width_changed)

        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(1.0, 5000.0)
        self.height_spin.setDecimals(2)
        self.height_spin.setValue(54.0)
        self.height_spin.valueChanged.connect(self._on_height_changed)

        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(72, 600)
        self.dpi_spin.setSingleStep(50)
        self.dpi_spin.setValue(300)
        self.dpi_spin.valueChanged.connect(self._on_dim_param_changed)

        self.radius_spin = QDoubleSpinBox()
        self.radius_spin.setRange(0.0, 8.0)
        self.radius_spin.setDecimals(1)
        self.radius_spin.setSuffix(" mm")
        self.radius_spin.setValue(0.0)
        self.radius_spin.valueChanged.connect(self._on_dim_param_changed)

        self.bleed_spin = QDoubleSpinBox()
        self.bleed_spin.setRange(0.0, 6.0)
        self.bleed_spin.setDecimals(1)
        self.bleed_spin.setSuffix(" mm")
        self.bleed_spin.setValue(0.0)
        self.bleed_spin.valueChanged.connect(self._on_dim_param_changed)

        self.font_scale_spin = QSpinBox()
        self.font_scale_spin.setRange(70, 160)
        self.font_scale_spin.setSingleStep(5)
        self.font_scale_spin.setSuffix(" %")
        self.font_scale_spin.setValue(100)
        self.font_scale_spin.setToolTip("Adjust text size across the Front and Back cards")
        self.font_scale_spin.valueChanged.connect(self._on_dim_param_changed)

        self.lock_ratio_cb = QCheckBox("Lock aspect ratio")
        self.lock_ratio_cb.setChecked(True)
        self.lock_ratio_cb.toggled.connect(self._on_lock_ratio_toggled)

        self.apply_dims_btn = QPushButton("Apply & Re-render")
        self.apply_dims_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogApplyButton))
        self.apply_dims_btn.clicked.connect(lambda: self._render_current_card(switch_tab=False, async_render=True))

        self.dims_summary_label = QLabel("")
        self.dims_summary_label.setStyleSheet("color: #084C2E; font-weight: 600; font-size: 12px;")

        dims_grid.addWidget(QLabel("Preset:"), 0, 0)
        dims_grid.addWidget(self.preset_combo, 0, 1, 1, 3)
        dims_grid.addWidget(QLabel("Unit:"), 0, 4)
        dims_grid.addWidget(self.unit_combo, 0, 5)

        dims_grid.addWidget(QLabel("Width:"), 1, 0)
        dims_grid.addWidget(self.width_spin, 1, 1)
        dims_grid.addWidget(QLabel("Height:"), 1, 2)
        dims_grid.addWidget(self.height_spin, 1, 3)
        dims_grid.addWidget(QLabel("DPI:"), 1, 4)
        dims_grid.addWidget(self.dpi_spin, 1, 5)

        dims_grid.addWidget(QLabel("Corner Radius:"), 2, 0)
        dims_grid.addWidget(self.radius_spin, 2, 1)
        dims_grid.addWidget(QLabel("Bleed:"), 2, 2)
        dims_grid.addWidget(self.bleed_spin, 2, 3)
        dims_grid.addWidget(QLabel("Font Size:"), 2, 4)
        dims_grid.addWidget(self.font_scale_spin, 2, 5)

        dims_grid.addWidget(self.lock_ratio_cb, 3, 0, 1, 2)
        dims_grid.addWidget(self.dims_summary_label, 3, 2, 1, 2)
        dims_grid.addWidget(self.apply_dims_btn, 3, 4, 1, 2)

        layout.addWidget(dims_group)
        self._update_dims_summary()

        # Live preview loading bar / status indicator
        self.preview_status_frame = QFrame()
        self.preview_status_frame.setObjectName("PreviewStatusBarDone")
        status_layout = QVBoxLayout(self.preview_status_frame)
        status_layout.setContentsMargins(12, 7, 12, 7)
        status_layout.setSpacing(4)

        self.preview_status_label = QLabel("Ready — adjust any dimension or field to update the live preview.")
        self.preview_status_label.setStyleSheet("color: #2E5A40; font-size: 12px; font-weight: 600; background: transparent;")

        self.preview_loader = QProgressBar()
        self.preview_loader.setObjectName("PreviewLoader")
        self.preview_loader.setRange(0, 0)  # Indeterminate smooth loading bar
        self.preview_loader.setTextVisible(False)
        self.preview_loader.hide()

        status_layout.addWidget(self.preview_status_label)
        status_layout.addWidget(self.preview_loader)
        layout.addWidget(self.preview_status_frame)

        # Export actions row
        export_bar = QHBoxLayout()
        self.preview_info_label = QLabel("Showing base template. Upload a PDF or click 'Generate & View ID Card'.")
        self.preview_info_label.setStyleSheet("color: #4A6657; font-size: 12px;")
        self.save_front_btn = QPushButton("Save Front PNG")
        self.save_front_btn.setObjectName("SecondaryButton")
        self.save_front_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogSaveButton))
        self.save_front_btn.setEnabled(False)
        self.save_front_btn.clicked.connect(lambda: self._export_card_png("front"))

        self.save_back_btn = QPushButton("Save Back PNG")
        self.save_back_btn.setObjectName("SecondaryButton")
        self.save_back_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogSaveButton))
        self.save_back_btn.setEnabled(False)
        self.save_back_btn.clicked.connect(lambda: self._export_card_png("back"))

        self.save_pdf_btn = QPushButton("Export Print PDF")
        self.save_pdf_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DriveFDIcon))
        self.save_pdf_btn.setEnabled(False)
        self.save_pdf_btn.clicked.connect(self._export_cards_pdf)

        export_bar.addWidget(self.preview_info_label, stretch=1)
        export_bar.addWidget(self.save_front_btn)
        export_bar.addWidget(self.save_back_btn)
        export_bar.addWidget(self.save_pdf_btn)
        layout.addLayout(export_bar)

        front_title = QLabel("ID Card — Front")
        front_title.setStyleSheet("font-weight: 700; color: #084C2E; font-size: 14px;")
        self.front_preview = QLabel("front.jpeg not found in template/")
        self.front_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.front_preview.setStyleSheet("border: 1px solid #C9DDD1; border-radius: 6px; padding: 4px; background: #FAFDFB;")

        back_title = QLabel("ID Card — Back")
        back_title.setStyleSheet("font-weight: 700; color: #084C2E; font-size: 14px;")
        self.back_preview = QLabel("back.jpeg not found in template/")
        self.back_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.back_preview.setStyleSheet("border: 1px solid #C9DDD1; border-radius: 6px; padding: 4px; background: #FAFDFB;")

        layout.addWidget(front_title)
        layout.addWidget(self.front_preview)
        layout.addWidget(back_title)
        layout.addWidget(self.back_preview)
        layout.addStretch()

        scroll.setWidget(tab)
        return scroll

    def _set_preview_pixmaps(self, front_pixmap: QPixmap | None, back_pixmap: QPixmap | None) -> None:
        if front_pixmap and not front_pixmap.isNull():
            self.front_preview.setPixmap(
                front_pixmap.scaled(680, 460, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        if back_pixmap and not back_pixmap.isNull():
            self.back_preview.setPixmap(
                back_pixmap.scaled(680, 460, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )

    def _load_template_previews(self) -> None:
        front_path = AGRI_TEMPLATE_DIR / "front.jpeg"
        back_path = AGRI_TEMPLATE_DIR / "back.jpeg"
        front_pm = QPixmap(str(front_path)) if front_path.exists() else None
        back_pm = QPixmap(str(back_path)) if back_path.exists() else None
        self._set_preview_pixmaps(front_pm, back_pm)

    def _on_tab_changed(self, index: int) -> None:
        # Always render the latest form details (uploaded PDF or manual entry) on the preview tab
        if index == 1:
            self._render_current_card(switch_tab=False)

    def _read_dimensions(self) -> CardDimensions:
        return CardDimensions(
            width=float(self.width_spin.value()),
            height=float(self.height_spin.value()),
            unit=self.unit_combo.currentText(),
            dpi=int(self.dpi_spin.value()),
            corner_radius_mm=float(self.radius_spin.value()),
            bleed_mm=float(self.bleed_spin.value()),
            font_scale=float(self.font_scale_spin.value()) / 100.0,
        )

    def _update_dims_summary(self) -> None:
        dims = self._read_dimensions()
        self._current_dims = dims
        ow, oh = dims.output_pixel_size
        self.dims_summary_label.setText(
            f"Output: {ow} × {oh} px  |  {dims.dpi} DPI  |  "
            f"{dims.width_mm:.1f} × {dims.height_mm:.1f} mm"
            + (f"  (+{dims.bleed_mm:.1f} mm bleed)" if dims.bleed_mm > 0 else "")
        )

    @staticmethod
    def _decimals_for_unit(unit: str) -> int:
        if unit == "px":
            return 0
        if unit == "in":
            return 4
        if unit == "cm":
            return 3
        return 2  # mm

    def _on_lock_ratio_toggled(self, checked: bool) -> None:
        if checked:
            h = self.height_spin.value()
            if h > 0:
                self._aspect_ratio = self.width_spin.value() / h

    def _on_preset_changed(self, index: int) -> None:
        if index < 0 or index >= len(CARD_PRESETS):
            return
        _, w, h, unit, dpi = CARD_PRESETS[index]
        decimals = self._decimals_for_unit(unit)
        self._updating_dims = True
        try:
            self.unit_combo.setCurrentText(unit)
            self.width_spin.setDecimals(decimals)
            self.height_spin.setDecimals(decimals)
            self.width_spin.setValue(w)
            self.height_spin.setValue(h)
            self.dpi_spin.setValue(dpi)
            self._aspect_ratio = w / h if h > 0 else 1.585
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_preview_refresh()

    def _on_unit_changed(self, new_unit: str) -> None:
        if self._updating_dims:
            return
        mm_w = self._current_dims.width_mm
        mm_h = self._current_dims.height_mm
        dpi = int(self.dpi_spin.value())
        if new_unit == "mm":
            w, h = mm_w, mm_h
        elif new_unit == "cm":
            w, h = mm_w / 10.0, mm_h / 10.0
        elif new_unit == "in":
            w, h = mm_w / 25.4, mm_h / 25.4
        else:  # px
            w = (mm_w / 25.4) * dpi
            h = (mm_h / 25.4) * dpi

        decimals = self._decimals_for_unit(new_unit)
        self._updating_dims = True
        try:
            self.width_spin.setDecimals(decimals)
            self.height_spin.setDecimals(decimals)
            self.width_spin.setValue(w)
            self.height_spin.setValue(h)
            self.preset_combo.setCurrentIndex(len(CARD_PRESETS))  # Custom
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_preview_refresh()

    def _on_width_changed(self, new_w: float) -> None:
        if self._updating_dims:
            return
        self._updating_dims = True
        try:
            if self.lock_ratio_cb.isChecked() and self._aspect_ratio > 0:
                self.height_spin.setValue(max(0.1, new_w / self._aspect_ratio))
            self.preset_combo.setCurrentIndex(len(CARD_PRESETS))  # Custom
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_preview_refresh()

    def _on_height_changed(self, new_h: float) -> None:
        if self._updating_dims:
            return
        self._updating_dims = True
        try:
            if self.lock_ratio_cb.isChecked() and self._aspect_ratio > 0:
                self.width_spin.setValue(max(0.1, new_h * self._aspect_ratio))
            self.preset_combo.setCurrentIndex(len(CARD_PRESETS))  # Custom
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_preview_refresh()

    def _on_dim_param_changed(self, *args) -> None:
        if self._updating_dims:
            return
        self._update_dims_summary()
        self._schedule_dims_preview_refresh()

    def _schedule_dims_preview_refresh(self) -> None:
        """Auto-refresh the preview with a loading indicator whenever dimensions change."""
        if self.tabs.currentIndex() == 1:
            self._show_preview_loading("Dimensions changed — preparing live preview...")
            self._live_preview_timer.start()

    def _tick_preview_spinner(self) -> None:
        self._preview_spinner_idx = (self._preview_spinner_idx + 1) % len(SPINNER_FRAMES)
        frame = SPINNER_FRAMES[self._preview_spinner_idx]
        ow, oh = self._current_dims.output_pixel_size
        self.preview_status_label.setText(
            f"{frame}  Rendering live preview ({ow} × {oh} px @ {self._current_dims.dpi} DPI)..."
        )

    def _show_preview_loading(self, message: str) -> None:
        self.preview_status_frame.setObjectName("PreviewStatusBar")
        self.preview_status_frame.style().unpolish(self.preview_status_frame)
        self.preview_status_frame.style().polish(self.preview_status_frame)
        self.preview_status_label.setText(message)
        self.preview_loader.show()
        self.apply_dims_btn.setEnabled(False)
        if not self._preview_spinner_timer.isActive():
            self._preview_spinner_timer.start()

    def _hide_preview_loading(self, message: str) -> None:
        self._preview_spinner_timer.stop()
        self.preview_loader.hide()
        self.apply_dims_btn.setEnabled(True)
        self.preview_status_frame.setObjectName("PreviewStatusBarDone")
        self.preview_status_frame.style().unpolish(self.preview_status_frame)
        self.preview_status_frame.style().polish(self.preview_status_frame)
        self.preview_status_label.setText(message)

    def _active_record(self) -> FarmerRecord:
        """Return the selected PDF's record, or the manual-entry record when no PDF is uploaded."""
        path = self._current_pdf()
        if path is not None:
            record = self.records.get(path)
            if record is None:
                record = FarmerRecord(source_pdf=str(path))
                self.records[path] = record
            return record
        return self._manual_record

    def _has_any_details(self, record: FarmerRecord) -> bool:
        return bool(
            record.name.strip()
            or record.gender.strip()
            or record.dob.strip()
            or record.mobile.strip()
            or record.aadhaar.strip()
            or record.farmer_id.strip()
            or record.address.strip()
            or record.land_details
        )

    def _apply_rendered_cards(self, dims: CardDimensions, front_img, back_img) -> None:
        self._generated_front = front_img
        self._generated_back = back_img

        preview_front = _add_preview_bleed_guide(front_img, dims)
        preview_back = _add_preview_bleed_guide(back_img, dims)
        self._set_preview_pixmaps(
            _pil_to_qpixmap(preview_front, preview_bg=True),
            _pil_to_qpixmap(preview_back, preview_bg=True),
        )

        record = self._active_record()
        path = self._current_pdf()
        has_content = self._has_any_details(record) or path is not None
        self.save_front_btn.setEnabled(has_content)
        self.save_back_btn.setEnabled(has_content)
        self.save_pdf_btn.setEnabled(has_content)

        label_name = record.name.strip() or (path.name if path else "Manual Entry")
        ow, oh = dims.output_pixel_size
        extras = []
        if dims.corner_radius_mm > 0:
            extras.append(f"radius {dims.corner_radius_mm:.1f} mm")
        if dims.bleed_mm > 0:
            extras.append(f"bleed {dims.bleed_mm:.1f} mm")
        extra_str = f"  •  {', '.join(extras)}" if extras else ""
        self.preview_info_label.setText(f"Live preview: {label_name}  ({ow}×{oh} px @ {dims.dpi} DPI)")
        self._hide_preview_loading(f"✓  Preview updated — {ow} × {oh} px @ {dims.dpi} DPI{extra_str}")

    def _on_preview_rendered(self, seq: int, dims: CardDimensions, front_img, back_img) -> None:
        if seq == self._preview_seq:
            self._apply_rendered_cards(dims, front_img, back_img)
        if self._preview_pending:
            self._preview_pending = False
            self._render_current_card(switch_tab=False, async_render=True)

    def _render_current_card(self, switch_tab: bool = True, async_render: bool = False) -> None:
        self._sync_form_to_record(schedule_preview=False)
        record = self._active_record()
        dims = self._read_dimensions()
        self._current_dims = dims
        self._update_dims_summary()

        if switch_tab:
            self.tabs.setCurrentIndex(1)

        if async_render:
            if self._preview_worker and self._preview_worker.isRunning():
                self._preview_pending = True
                return
            self._preview_seq += 1
            ow, oh = dims.output_pixel_size
            self._show_preview_loading(f"Rendering live preview ({ow} × {oh} px @ {dims.dpi} DPI)...")
            self._preview_worker = PreviewRenderWorker(self._preview_seq, _copy_record(record), dims, self)
            self._preview_worker.rendered.connect(self._on_preview_rendered)
            self._preview_worker.start()
            return

        front_img, back_img = generate_id_cards(
            record,
            dims=dims,
            keep_alpha=(dims.corner_radius_mm > 0 or dims.bleed_mm > 0),
        )
        self._apply_rendered_cards(dims, front_img, back_img)

    def generate_and_show_card(self) -> None:
        self._render_current_card(switch_tab=True, async_render=True)
        self.statusBar().showMessage("ID card generated from current form details and card dimensions.")

    def _export_card_png(self, side: str) -> None:
        img = self._generated_front if side == "front" else self._generated_back
        if img is None:
            self._render_current_card(switch_tab=False)
            img = self._generated_front if side == "front" else self._generated_back
        if img is None:
            return
        rec = self._active_record()
        base = (rec.farmer_id or rec.name or "farmer_id").strip().replace(" ", "_")
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            f"Save {side.title()} ID Card PNG",
            f"{base}_{side}.png",
            "PNG Image (*.png)",
        )
        if out_path:
            export_card_as_png(img, out_path, self._current_dims)
            self.statusBar().showMessage(
                f"Saved lossless {side} PNG ({img.width}×{img.height} px @ {self._current_dims.dpi} DPI) to {out_path}"
            )

    def _export_cards_pdf(self) -> None:
        if self._generated_front is None or self._generated_back is None:
            self._render_current_card(switch_tab=False)
        if self._generated_front is None or self._generated_back is None:
            return
        rec = self._active_record()
        base = (rec.farmer_id or rec.name or "farmer_id").strip().replace(" ", "_")
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Print-Ready PDF",
            f"{base}_id_card.pdf",
            "PDF File (*.pdf)",
        )
        if out_path:
            export_cards_as_pdf(self._generated_front, self._generated_back, out_path, dims=self._current_dims)
            QMessageBox.information(
                self,
                "PDF Exported",
                f"Print-ready ID card PDF saved to:\n\n{out_path}\n\n"
                f"Size: {self._current_dims.width_mm:.1f} × {self._current_dims.height_mm:.1f} mm @ {self._current_dims.dpi} DPI",
            )
            self.statusBar().showMessage(f"Exported print-ready PDF to {out_path}")

    def _current_pdf(self) -> Path | None:
        row = self.file_list.currentRow()
        if 0 <= row < len(self.uploaded_files):
            return self.uploaded_files[row]
        return None

    def _format_list_label(self, path: Path) -> str:
        size_text = _format_size(path.stat().st_size) if path.exists() else "missing"
        record = self.records.get(path)
        if record and record.extracted:
            tag = "OCR" if record.extraction_method == "ocr" else "Extracted"
        else:
            tag = "Pending"
        return f"[{tag}] {path.name}  ({size_text})"

    def open_pdf_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Farmer Registration PDF",
            "",
            "PDF Files (*.pdf)",
        )
        if files:
            self.add_pdf_files(files)

    def add_pdf_files(self, file_paths: list[str]) -> None:
        added = 0
        for raw_path in file_paths:
            path = Path(raw_path).resolve()
            if path.suffix.lower() != ".pdf" or not path.exists():
                continue
            if path in self.uploaded_files:
                continue

            self.uploaded_files.append(path)
            item = QListWidgetItem(self._format_list_label(path))
            item.setToolTip(str(path))
            self.file_list.addItem(item)
            added += 1

        if added:
            self.file_list.setCurrentRow(self.file_list.count() - 1)
            self.clear_button.setEnabled(True)
            self.extract_button.setEnabled(True)
            self.reextract_btn.setEnabled(True)
            self.extract_selected_pdf()

    def clear_files(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.uploaded_files.clear()
        self.records.clear()
        self._manual_record = FarmerRecord(source_pdf="")
        self.file_list.clear()
        self.clear_button.setEnabled(False)
        self.extract_button.setEnabled(False)
        self.reextract_btn.setEnabled(False)
        self.generate_button.setEnabled(False)
        self.save_front_btn.setEnabled(False)
        self.save_back_btn.setEnabled(False)
        self.save_pdf_btn.setEnabled(False)
        self._generated_front = None
        self._generated_back = None
        self.preview_info_label.setText("Showing base template. Upload a PDF or type details to generate live.")
        self._load_template_previews()
        self.selected_file_label.setText("No PDF selected — you can upload a PDF or type details directly below.")
        self._load_record_into_form(self._manual_record)
        self.validation_banner.hide()
        self.progress_card.hide()
        self.statusBar().showMessage("File list cleared. Upload a PDF or type details directly.")

    def _on_file_selected(self, row: int) -> None:
        path = self._current_pdf()
        if path is None:
            self.selected_file_label.setText("No PDF selected — you can upload a PDF or type details directly below.")
            self._load_record_into_form(self._manual_record)
            self.generate_button.setEnabled(self._has_any_details(self._manual_record))
            self.validation_banner.hide()
            return

        self.selected_file_label.setText(f"Selected PDF: {path.name}\nLocation: {path}")
        record = self.records.get(path)
        if record:
            self._load_record_into_form(record)
        else:
            self._load_record_into_form(FarmerRecord(source_pdf=str(path)))
            self.validation_banner.hide()

    def _set_busy(self, busy: bool) -> None:
        self.extract_button.setEnabled(not busy and self._current_pdf() is not None)
        self.reextract_btn.setEnabled(not busy and self._current_pdf() is not None)
        self.clear_button.setEnabled(not busy and bool(self.uploaded_files))
        self.drop_zone.upload_button.setEnabled(not busy)
        if not busy:
            self.extract_button.setText("Extract Details")

    def extract_selected_pdf(self) -> None:
        path = self._current_pdf()
        if path is None:
            return
        if self._worker and self._worker.isRunning():
            return

        self._hide_progress_timer.stop()
        self.progress_bar.setValue(0)
        self.progress_percent_label.setText("0%")
        self.progress_step_label.setText(f"Starting extraction for {path.name}...")
        self._update_step_chips(0)
        self.progress_card.show()

        self._set_busy(True)
        self._spinner_timer.start()
        self.statusBar().showMessage(f"Extracting details from {path.name}...")

        self._worker = ExtractionWorker(path, self)
        self._worker.progress.connect(self._on_extraction_progress)
        self._worker.finished_record.connect(self._on_extraction_finished)
        self._worker.start()

    def _on_extraction_progress(self, percent: int, message: str) -> None:
        self._current_step_text = message
        self.progress_step_label.setText(message)
        self._animate_progress_to(percent)
        self.statusBar().showMessage(message)

    def _on_extraction_finished(self, path: Path, record: FarmerRecord) -> None:
        self._spinner_timer.stop()
        self._animate_progress_to(100)
        self.progress_title.setText("✓  Extraction Complete")
        self._set_busy(False)

        self.records[path] = record

        # Update list item tag
        for idx, p in enumerate(self.uploaded_files):
            if p == path:
                item = self.file_list.item(idx)
                if item:
                    item.setText(self._format_list_label(path))
                break

        if self._current_pdf() == path:
            self._load_record_into_form(record)
            self.generate_button.setEnabled(True)
            # Render the populated ID card immediately so it's ready in the preview tab
            self._render_current_card(switch_tab=False)
            self.tabs.setCurrentIndex(0)

        method_desc = {
            "text": "direct PDF text",
            "ocr": "offline OCR",
            "none": "manual entry (no readable text found)",
        }.get(record.extraction_method, "extraction")
        self.progress_step_label.setText(
            f"Finished reading {path.name} via {method_desc}."
        )
        self.statusBar().showMessage(
            f"Finished reading {path.name} via {method_desc}. Review and edit any fields."
        )
        self._hide_progress_timer.start(2200)

    def _choose_farmer_photo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Farmer Photo",
            "",
            "Images (*.png *.jpg *.jpeg *.webp)",
        )
        if not path:
            return
        data = Path(path).read_bytes()
        rec = self._active_record()
        rec.photo_bytes = data
        self._update_farmer_photo_preview(data)
        self.generate_button.setEnabled(True)
        if self.tabs.currentIndex() == 1:
            self._render_current_card(switch_tab=False, async_render=True)

    def _update_farmer_photo_preview(self, photo_bytes: bytes) -> None:
        if photo_bytes:
            pm = QPixmap()
            if pm.loadFromData(photo_bytes):
                self.photo_label.setPixmap(
                    pm.scaled(110, 132, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
                return
        self.photo_label.clear()
        self.photo_label.setText("No photo")

    def _load_record_into_form(self, record: FarmerRecord) -> None:
        self._loading_form = True
        try:
            self.name_input.setText(record.name)
            self.gender_input.setCurrentText(record.gender)
            self.dob_input.setText(record.dob)
            self.mobile_input.setText(record.mobile)
            self.aadhaar_input.setText(record.aadhaar)
            self.farmer_id_input.setText(record.farmer_id)
            self.address_input.setPlainText(record.address)
            self.raw_text_view.setPlainText(record.raw_text)
            self._update_farmer_photo_preview(record.photo_bytes)

            self.land_table.setRowCount(0)
            for row_data in record.land_details:
                self._append_land_row(row_data)

            self._update_validation_banner(record)
        finally:
            self._loading_form = False

    def _append_land_row(self, detail: LandDetail | None = None) -> None:
        row = self.land_table.rowCount()
        self.land_table.insertRow(row)
        values = (
            [detail.district, detail.sub_dist, detail.village, detail.khata, detail.khasra, detail.area]
            if detail
            else ["", "", "", "", "", ""]
        )
        for col, val in enumerate(values):
            self.land_table.setItem(row, col, QTableWidgetItem(val))

    def _add_land_row(self) -> None:
        self._append_land_row()
        self._sync_form_to_record()

    def _remove_selected_land_row(self) -> None:
        row = self.land_table.currentRow()
        if row >= 0:
            self.land_table.removeRow(row)
            self._sync_form_to_record()

    def _sync_form_to_record(self, *args, schedule_preview: bool = True) -> None:
        if self._loading_form:
            return
        record = self._active_record()

        record.name = self.name_input.text().strip()
        record.gender = self.gender_input.currentText().strip()
        record.dob = self.dob_input.text().strip()
        record.mobile = self.mobile_input.text().strip()
        record.aadhaar = self.aadhaar_input.text().strip()
        record.farmer_id = self.farmer_id_input.text().strip()
        record.address = self.address_input.toPlainText().strip()

        rows: list[LandDetail] = []
        for r in range(self.land_table.rowCount()):
            def _cell(c: int) -> str:
                it = self.land_table.item(r, c)
                return it.text().strip() if it else ""

            detail = LandDetail(
                district=_cell(0),
                sub_dist=_cell(1),
                village=_cell(2),
                khata=_cell(3),
                khasra=_cell(4),
                area=_cell(5),
            )
            if not detail.is_empty():
                rows.append(detail)
        record.land_details = rows

        has_content = self._has_any_details(record)
        self.generate_button.setEnabled(has_content or self._current_pdf() is not None)
        self.save_front_btn.setEnabled(has_content or self._current_pdf() is not None)
        self.save_back_btn.setEnabled(has_content or self._current_pdf() is not None)
        self.save_pdf_btn.setEnabled(has_content or self._current_pdf() is not None)

        ocr_warnings = [w for w in record.warnings if "scanned" in w.lower() or "ocr" in w.lower()]
        record.warnings = ocr_warnings + validate_record(record)
        self._update_validation_banner(record)

        if schedule_preview:
            if self.tabs.currentIndex() == 1:
                self._live_preview_timer.start()
            elif has_content:
                label_name = record.name.strip() or (self._current_pdf().name if self._current_pdf() else "Manual Entry")
                self.preview_info_label.setText(f"Ready to preview: {label_name} (switch tab or click Generate & View)")

    def _update_validation_banner(self, record: FarmerRecord) -> None:
        if not record.extracted and not any(
            [record.name, record.gender, record.dob, record.mobile, record.farmer_id]
        ):
            self.validation_banner.hide()
            return

        if record.warnings:
            self.validation_banner.setObjectName("WarningBox")
            self.validation_banner.setText("Please verify/complete: " + " | ".join(record.warnings))
        else:
            self.validation_banner.setObjectName("OkBox")
            self.validation_banner.setText("All required front-card fields look complete. You can still edit any field above.")

        self.validation_banner.style().unpolish(self.validation_banner)
        self.validation_banner.style().polish(self.validation_banner)
        self.validation_banner.show()
