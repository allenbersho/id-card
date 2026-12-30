"""Dedicated Ration Card workspace page with full Tamil (Nirmala UI) support."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.card_generator import CARD_PRESETS, CardDimensions, export_card_as_png, export_cards_as_pdf
from app.models import FamilyMember, RationRecord
from app.ration_card_generator import generate_ration_cards
from app.ration_extractor import TAMIL_FONT_FAMILY, extract_ration_record, validate_ration_record

MEMBER_COLUMNS = ["பெயர் (Name)", "பாலினம் (Gender)", "பிறந்த தேதி (DOB)", "உறவுமுறை (Relation)"]
SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]


def _pil_to_qpixmap(pil_img, preview_bg: bool = False) -> QPixmap:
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
    w = max(1, round(dims.dpi / 150))
    for x in range(x1, x2, dash * 2):
        draw.line((x, y1, min(x + dash, x2), y1), fill=dash_color, width=w)
        draw.line((x, y2, min(x + dash, x2), y2), fill=dash_color, width=w)
    for y in range(y1, y2, dash * 2):
        draw.line((x1, y, x1, min(y + dash, y2)), fill=dash_color, width=w)
        draw.line((x2, y, x2, min(y + dash, y2)), fill=dash_color, width=w)
    return copy_img


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


class RationExtractionWorker(QThread):
    """Background worker for extracting Tamil content from Ration Card PDFs."""

    progress = Signal(int, str)
    finished_record = Signal(object, object)  # (Path, RationRecord)

    def __init__(self, pdf_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.pdf_path = pdf_path

    def run(self) -> None:
        record = extract_ration_record(
            self.pdf_path,
            progress_callback=lambda pct, msg: self.progress.emit(pct, msg),
        )
        self.finished_record.emit(self.pdf_path, record)


class _RationDropZone(QWidget):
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

        title = QLabel("Upload Ration Card PDF (குடும்ப அட்டை PDF)")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 14px; font-weight: 700; color: #084C2E; background: transparent; border: none;"
        )

        subtitle = QLabel("Drag & drop Tamil Nadu TNPDS PDF here, or click below")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #4A6657; background: transparent; border: none; font-size: 12px;")

        self.upload_button = QPushButton("Choose Ration PDF")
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


class RationCardPage(QWidget):
    """Editable Tamil Ration Card extraction workspace."""

    home_requested = Signal()
    status_message = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tamil_font = QFont(TAMIL_FONT_FAMILY, 10)
        self.setFont(self._tamil_font)

        self.uploaded_files: list[Path] = []
        self.records: dict[Path, RationRecord] = {}
        self._manual_record = RationRecord(source_pdf="")
        self._generated_front = None
        self._generated_back = None
        self._card_dims = CardDimensions(width=85.6, height=54.0, unit="mm", dpi=300)
        self._updating_dims = False
        self._aspect_ratio = 85.6 / 54.0
        self._loading_form = False
        self._worker: RationExtractionWorker | None = None
        self._spinner_idx = 0

        self._live_preview_timer = QTimer(self)
        self._live_preview_timer.setSingleShot(True)
        self._live_preview_timer.setInterval(200)
        self._live_preview_timer.timeout.connect(lambda: self._render_card(switch_tab=False))

        self._preview_spinner_idx = 0
        self._preview_spinner_timer = QTimer(self)
        self._preview_spinner_timer.setInterval(90)
        self._preview_spinner_timer.timeout.connect(self._tick_preview_spinner)

        self._spinner_timer = QTimer(self)
        self._spinner_timer.setInterval(90)
        self._spinner_timer.timeout.connect(self._tick_spinner)

        self._hide_progress_timer = QTimer(self)
        self._hide_progress_timer.setSingleShot(True)
        self._hide_progress_timer.timeout.connect(lambda: self.progress_card.hide())

        self._build_ui()

    def _std_icon(self, sp: QStyle.StandardPixmap):
        return self.style().standardIcon(sp)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 12)
        root.setSpacing(12)

        # Header banner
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
        self.home_button.clicked.connect(self._on_home_clicked)
        header_layout.addWidget(self.home_button, alignment=Qt.AlignmentFlag.AlignVCenter)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Ration Card Extractor (குடும்ப அட்டை)")
        title.setObjectName("HeaderTitle")
        subtitle = QLabel(f"Extract & verify Tamil Nadu Smart Family Card PDFs  •  Font: {TAMIL_FONT_FAMILY}")
        subtitle.setObjectName("HeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box, stretch=1)
        root.addWidget(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel: Upload & queue
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(12)

        self.drop_zone = _RationDropZone()
        self.drop_zone.upload_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogOpenButton))
        self.drop_zone.upload_clicked.connect(self.open_pdf_dialog)
        self.drop_zone.files_dropped.connect(self.add_pdf_files)
        left_layout.addWidget(self.drop_zone)

        queue_group = QGroupBox("Uploaded Ration Card PDFs")
        queue_layout = QVBoxLayout(queue_group)

        self.file_list = QListWidget()
        self.file_list.currentRowChanged.connect(self._on_file_selected)
        queue_layout.addWidget(self.file_list)

        queue_btns = QHBoxLayout()
        self.clear_button = QPushButton("Clear List")
        self.clear_button.setObjectName("SecondaryButton")
        self.clear_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_TrashIcon))
        self.clear_button.setEnabled(False)
        self.clear_button.clicked.connect(self.clear_files)

        self.extract_button = QPushButton("Extract Details")
        self.extract_button.setIcon(self._std_icon(QStyle.StandardPixmap.SP_BrowserReload))
        self.extract_button.setEnabled(False)
        self.extract_button.clicked.connect(self.extract_selected_pdf)

        queue_btns.addWidget(self.clear_button)
        queue_btns.addWidget(self.extract_button, stretch=1)
        queue_layout.addLayout(queue_btns)
        left_layout.addWidget(queue_group, stretch=1)

        splitter.addWidget(left)

        # Right panel: Progress + tabs
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        self.progress_card = QFrame()
        self.progress_card.setObjectName("ProgressCard")
        p_layout = QVBoxLayout(self.progress_card)
        p_layout.setContentsMargins(14, 10, 14, 10)
        p_layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.progress_title = QLabel("Extracting Ration Card...")
        self.progress_title.setObjectName("ProgressTitle")
        self.progress_percent = QLabel("0%")
        self.progress_percent.setStyleSheet("color: #084C2E; font-weight: 700; background: transparent;")
        top_row.addWidget(self.progress_title, stretch=1)
        top_row.addWidget(self.progress_percent)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("ExtractProgress")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self.progress_anim = QPropertyAnimation(self.progress_bar, b"value", self)
        self.progress_anim.setDuration(220)
        self.progress_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.progress_step = QLabel("Preparing...")
        self.progress_step.setObjectName("ProgressStep")

        p_layout.addLayout(top_row)
        p_layout.addWidget(self.progress_bar)
        p_layout.addWidget(self.progress_step)
        self.progress_card.hide()
        right_layout.addWidget(self.progress_card)

        self.tabs = QTabWidget()
        self.tabs.addTab(
            self._build_details_tab(),
            self._std_icon(QStyle.StandardPixmap.SP_FileDialogDetailedView),
            "Ration Details (Editable)",
        )
        self.tabs.addTab(
            self._build_preview_tab(),
            self._std_icon(QStyle.StandardPixmap.SP_DesktopIcon),
            "Generated Ration Card",
        )
        self.tabs.addTab(
            self._build_raw_text_tab(),
            self._std_icon(QStyle.StandardPixmap.SP_FileDialogContentsView),
            "Raw Extracted Text",
        )
        self.tabs.currentChanged.connect(self._on_tab_changed)
        right_layout.addWidget(self.tabs, stretch=1)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 4)
        root.addWidget(splitter, stretch=1)

    def _build_details_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #FFFFFF; }")

        container = QWidget()
        container.setObjectName("DetailsTabBody")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.selected_file_label = QLabel("No PDF selected — upload a Ration Card PDF or type Tamil details directly.")
        self.selected_file_label.setStyleSheet("color: #4A6657; font-style: italic;")
        self.selected_file_label.setWordWrap(True)
        layout.addWidget(self.selected_file_label)

        self.validation_banner = QLabel("")
        self.validation_banner.setWordWrap(True)
        self.validation_banner.hide()
        layout.addWidget(self.validation_banner)

        # Card Details + Family Head Photo side-by-side
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        card_group = QGroupBox("மின்னணு அட்டை விவரங்கள் (Card Details)")
        card_grid = QGridLayout(card_group)
        card_grid.setSpacing(8)

        self.card_number_input = self._make_tamil_line("30G0325261")
        self.ufc_input = self._make_tamil_line("333221947201")
        self.shop_code_input = self._make_tamil_line("28CP066P2")
        self.nfsa_input = self._make_tamil_line("NPHH")
        self.total_members_input = self._make_tamil_line("4")
        self.cylinder_input = self._make_tamil_line("1")
        self.year_input = self._make_tamil_line("2026")

        card_grid.addWidget(QLabel("குடும்ப அட்டை எண்:"), 0, 0)
        card_grid.addWidget(self.card_number_input, 0, 1)
        card_grid.addWidget(QLabel("Shop.No (கடை குறியீடு):"), 0, 2)
        card_grid.addWidget(self.shop_code_input, 0, 3)

        card_grid.addWidget(QLabel("Card.No / UFC:"), 1, 0)
        card_grid.addWidget(self.ufc_input, 1, 1)
        card_grid.addWidget(QLabel("குடும்ப உறுப்பினர்கள்:"), 1, 2)
        card_grid.addWidget(self.total_members_input, 1, 3)

        card_grid.addWidget(QLabel("Card.Type (NFSA):"), 2, 0)
        card_grid.addWidget(self.nfsa_input, 2, 1)
        card_grid.addWidget(QLabel("சிலிண்டர் எண்ணிக்கை:"), 2, 2)
        card_grid.addWidget(self.cylinder_input, 2, 3)

        card_grid.addWidget(QLabel("Year (ஆண்டு):"), 3, 0)
        card_grid.addWidget(self.year_input, 3, 1)
        top_row.addWidget(card_group, stretch=3)

        photo_group = QGroupBox("புகைப்படம் (Photo)")
        photo_layout = QVBoxLayout(photo_group)
        photo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label = QLabel("No photo")
        self.photo_label.setFixedSize(110, 118)
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label.setStyleSheet(
            "border: 1px dashed #9EB8AA; border-radius: 6px; background: #FAFDFB; color: #5D7869; font-size: 11px;"
        )
        self.change_photo_btn = QPushButton("Change Photo")
        self.change_photo_btn.setObjectName("SecondaryButton")
        self.change_photo_btn.clicked.connect(self._choose_photo)
        photo_layout.addWidget(self.photo_label, alignment=Qt.AlignmentFlag.AlignCenter)
        photo_layout.addWidget(self.change_photo_btn)
        top_row.addWidget(photo_group, stretch=1)
        layout.addLayout(top_row)

        # Family Head Details
        head_group = QGroupBox("குடும்ப தலைவர் விவரங்கள் (Family Head)")
        head_form = QFormLayout(head_group)
        head_form.setSpacing(8)
        self.head_name_input = self._make_tamil_line("குடும்ப தலைவர் பெயர்")
        self.father_husband_input = self._make_tamil_line("தந்தை / கணவர் பெயர்")
        self.dob_input = self._make_tamil_line("03-Jun-1980")
        self.gender_input = self._make_tamil_line("பெண் / ஆண்")

        head_form.addRow("பெயர்:", self.head_name_input)
        head_form.addRow("தந்தை / கணவர் பெயர்:", self.father_husband_input)
        head_form.addRow("பிறந்த தேதி:", self.dob_input)
        head_form.addRow("பாலினம்:", self.gender_input)
        layout.addWidget(head_group)

        # Family Members Table
        members_group = QGroupBox("குடும்ப உறுப்பினர் விபரங்கள் (Family Members)")
        m_layout = QVBoxLayout(members_group)
        self.members_table = QTableWidget(0, len(MEMBER_COLUMNS))
        self.members_table.setFont(self._tamil_font)
        self.members_table.setHorizontalHeaderLabels(MEMBER_COLUMNS)
        self.members_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.members_table.setMinimumHeight(140)
        m_layout.addWidget(self.members_table)

        m_btns = QHBoxLayout()
        add_member_btn = QPushButton("+ Add Member")
        add_member_btn.setObjectName("SecondaryButton")
        add_member_btn.clicked.connect(self._add_member_row)
        remove_member_btn = QPushButton("Remove Selected")
        remove_member_btn.setObjectName("SecondaryButton")
        remove_member_btn.clicked.connect(self._remove_selected_member)
        m_btns.addWidget(add_member_btn)
        m_btns.addWidget(remove_member_btn)
        m_btns.addStretch()
        m_layout.addLayout(m_btns)
        layout.addWidget(members_group)

        # Address Details
        addr_group = QGroupBox("முகவரி விவரங்கள் (Address)")
        addr_grid = QGridLayout(addr_group)
        addr_grid.setSpacing(8)
        self.addr1_input = self._make_tamil_line("முகவரி வரி 1")
        self.addr2_input = self._make_tamil_line("முகவரி வரி 2")
        self.addr3_input = self._make_tamil_line("முகவரி வரி 3")
        self.village_input = self._make_tamil_line("கிராமம்")
        self.taluk_input = self._make_tamil_line("தாலுகா")
        self.district_input = self._make_tamil_line("மாவட்டம்")
        self.pincode_input = self._make_tamil_line("629177")

        addr_grid.addWidget(QLabel("முகவரி வரி 1:"), 0, 0)
        addr_grid.addWidget(self.addr1_input, 0, 1)
        addr_grid.addWidget(QLabel("தாலுகா:"), 0, 2)
        addr_grid.addWidget(self.taluk_input, 0, 3)

        addr_grid.addWidget(QLabel("முகவரி வரி 2:"), 1, 0)
        addr_grid.addWidget(self.addr2_input, 1, 1)
        addr_grid.addWidget(QLabel("மாவட்டம்:"), 1, 2)
        addr_grid.addWidget(self.district_input, 1, 3)

        addr_grid.addWidget(QLabel("முகவரி வரி 3:"), 2, 0)
        addr_grid.addWidget(self.addr3_input, 2, 1)
        addr_grid.addWidget(QLabel("அஞ்சல் குறியீடு:"), 2, 2)
        addr_grid.addWidget(self.pincode_input, 2, 3)

        addr_grid.addWidget(QLabel("கிராமம்:"), 3, 0)
        addr_grid.addWidget(self.village_input, 3, 1)
        layout.addWidget(addr_group)

        # QRData + live QR code preview (matching reference form)
        qr_group = QGroupBox("QRData (QR குறியீடு)")
        qr_layout = QHBoxLayout(qr_group)
        qr_layout.setSpacing(14)

        self.qr_data_input = QTextEdit()
        self.qr_data_input.setFont(self._tamil_font)
        self.qr_data_input.setPlaceholderText("Enter QR text / data (auto-filled from PDF)")
        self.qr_data_input.setFixedHeight(104)

        self.qr_preview_label = QLabel("QR Preview")
        self.qr_preview_label.setFixedSize(112, 112)
        self.qr_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_preview_label.setStyleSheet(
            "border: 1px solid #C2D6CA; border-radius: 6px; background: #FFFFFF; color: #5D7869; font-size: 11px;"
        )

        qr_layout.addWidget(self.qr_data_input, stretch=1)
        qr_layout.addWidget(self.qr_preview_label)
        layout.addWidget(qr_group)

        gen_row = QHBoxLayout()
        gen_row.addStretch()
        self.generate_card_btn = QPushButton("Generate & View Ration Card")
        self.generate_card_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogApplyButton))
        self.generate_card_btn.clicked.connect(lambda: self._render_card(switch_tab=True))
        gen_row.addWidget(self.generate_card_btn)
        layout.addLayout(gen_row)

        layout.addStretch()

        # Connect auto-sync listeners
        for w in (
            self.card_number_input,
            self.ufc_input,
            self.shop_code_input,
            self.nfsa_input,
            self.total_members_input,
            self.cylinder_input,
            self.year_input,
            self.head_name_input,
            self.father_husband_input,
            self.dob_input,
            self.gender_input,
            self.addr1_input,
            self.addr2_input,
            self.addr3_input,
            self.village_input,
            self.taluk_input,
            self.district_input,
            self.pincode_input,
        ):
            w.textChanged.connect(self._sync_form_to_record)
        self.qr_data_input.textChanged.connect(self._sync_form_to_record)
        self.members_table.cellChanged.connect(self._sync_form_to_record)

        scroll.setWidget(container)
        return scroll

    def _make_tamil_line(self, placeholder: str) -> QLineEdit:
        edit = QLineEdit()
        edit.setFont(self._tamil_font)
        edit.setPlaceholderText(placeholder)
        return edit

    def _build_preview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #FFFFFF; }")

        tab = QWidget()
        tab.setObjectName("PreviewTabBody")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Card Dimensions & Print Quality panel (matches Agri Card)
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
        self.apply_dims_btn.clicked.connect(lambda: self._render_card(switch_tab=False))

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
        self.preview_loader.setRange(0, 0)
        self.preview_loader.setTextVisible(False)
        self.preview_loader.hide()

        status_layout.addWidget(self.preview_status_label)
        status_layout.addWidget(self.preview_loader)
        layout.addWidget(self.preview_status_frame)

        # Export actions row
        bar = QHBoxLayout()
        self.preview_info = QLabel("Upload a PDF or type details, then view your generated Ration Card here.")
        self.preview_info.setStyleSheet("color: #4A6657; font-size: 12px;")

        save_front_btn = QPushButton("Save Front PNG")
        save_front_btn.setObjectName("SecondaryButton")
        save_front_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogSaveButton))
        save_front_btn.clicked.connect(lambda: self._export_png("front"))

        save_back_btn = QPushButton("Save Back PNG")
        save_back_btn.setObjectName("SecondaryButton")
        save_back_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DialogSaveButton))
        save_back_btn.clicked.connect(lambda: self._export_png("back"))

        save_pdf_btn = QPushButton("Export Print PDF")
        save_pdf_btn.setIcon(self._std_icon(QStyle.StandardPixmap.SP_DriveFDIcon))
        save_pdf_btn.clicked.connect(self._export_pdf)

        bar.addWidget(self.preview_info, stretch=1)
        bar.addWidget(save_front_btn)
        bar.addWidget(save_back_btn)
        bar.addWidget(save_pdf_btn)
        layout.addLayout(bar)

        front_title = QLabel("Ration Card — Front")
        front_title.setStyleSheet("font-weight: 700; color: #084C2E; font-size: 14px;")
        self.front_preview = QLabel()
        self.front_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.front_preview.setStyleSheet("border: 1px solid #C9DDD1; border-radius: 6px; padding: 4px; background: #FAFDFB;")

        back_title = QLabel("Ration Card — Back")
        back_title.setStyleSheet("font-weight: 700; color: #084C2E; font-size: 14px;")
        self.back_preview = QLabel()
        self.back_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.back_preview.setStyleSheet("border: 1px solid #C9DDD1; border-radius: 6px; padding: 4px; background: #FAFDFB;")

        layout.addWidget(front_title)
        layout.addWidget(self.front_preview)
        layout.addWidget(back_title)
        layout.addWidget(self.back_preview)
        layout.addStretch()

        scroll.setWidget(tab)
        return scroll

    @staticmethod
    def _decimals_for_unit(unit: str) -> int:
        if unit == "px":
            return 0
        if unit == "in":
            return 4
        if unit == "cm":
            return 3
        return 2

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
        self._card_dims = dims
        ow, oh = dims.output_pixel_size
        self.dims_summary_label.setText(
            f"Output: {ow} × {oh} px  |  {dims.dpi} DPI  |  "
            f"{dims.width_mm:.1f} × {dims.height_mm:.1f} mm"
            + (f"  (+{dims.bleed_mm:.1f} mm bleed)" if dims.bleed_mm > 0 else "")
        )

    def _on_lock_ratio_toggled(self, checked: bool) -> None:
        if checked and self.height_spin.value() > 0:
            self._aspect_ratio = self.width_spin.value() / self.height_spin.value()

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
        self._schedule_dims_refresh()

    def _on_unit_changed(self, new_unit: str) -> None:
        if self._updating_dims:
            return
        mm_w = self._card_dims.width_mm
        mm_h = self._card_dims.height_mm
        dpi = int(self.dpi_spin.value())
        if new_unit == "mm":
            w, h = mm_w, mm_h
        elif new_unit == "cm":
            w, h = mm_w / 10.0, mm_h / 10.0
        elif new_unit == "in":
            w, h = mm_w / 25.4, mm_h / 25.4
        else:
            w = (mm_w / 25.4) * dpi
            h = (mm_h / 25.4) * dpi
        decimals = self._decimals_for_unit(new_unit)
        self._updating_dims = True
        try:
            self.width_spin.setDecimals(decimals)
            self.height_spin.setDecimals(decimals)
            self.width_spin.setValue(w)
            self.height_spin.setValue(h)
            self.preset_combo.setCurrentIndex(len(CARD_PRESETS))
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_refresh()

    def _on_width_changed(self, new_w: float) -> None:
        if self._updating_dims:
            return
        self._updating_dims = True
        try:
            if self.lock_ratio_cb.isChecked() and self._aspect_ratio > 0:
                self.height_spin.setValue(max(0.1, new_w / self._aspect_ratio))
            self.preset_combo.setCurrentIndex(len(CARD_PRESETS))
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_refresh()

    def _on_height_changed(self, new_h: float) -> None:
        if self._updating_dims:
            return
        self._updating_dims = True
        try:
            if self.lock_ratio_cb.isChecked() and self._aspect_ratio > 0:
                self.width_spin.setValue(max(0.1, new_h * self._aspect_ratio))
            self.preset_combo.setCurrentIndex(len(CARD_PRESETS))
        finally:
            self._updating_dims = False
        self._update_dims_summary()
        self._schedule_dims_refresh()

    def _on_dim_param_changed(self, *args) -> None:
        if self._updating_dims:
            return
        self._update_dims_summary()
        self._schedule_dims_refresh()

    def _tick_preview_spinner(self) -> None:
        self._preview_spinner_idx = (self._preview_spinner_idx + 1) % len(SPINNER_FRAMES)
        frame = SPINNER_FRAMES[self._preview_spinner_idx]
        ow, oh = self._card_dims.output_pixel_size
        self.preview_status_label.setText(f"{frame}  Updating Ration Card preview ({ow} × {oh} px @ {self._card_dims.dpi} DPI)...")

    def _schedule_dims_refresh(self) -> None:
        if self.tabs.currentIndex() == 1:
            self.preview_status_frame.setObjectName("PreviewStatusBar")
            self.preview_status_frame.style().unpolish(self.preview_status_frame)
            self.preview_status_frame.style().polish(self.preview_status_frame)
            self.preview_loader.show()
            if not self._preview_spinner_timer.isActive():
                self._preview_spinner_timer.start()
            self._live_preview_timer.start()

    def _on_tab_changed(self, index: int) -> None:
        if index == 1:
            self._render_card(switch_tab=False)

    def _render_card(self, switch_tab: bool = True) -> None:
        self._sync_form_to_record()
        rec = self._active_record()
        dims = self._read_dimensions()
        self._card_dims = dims
        self._update_dims_summary()

        keep_alpha = dims.corner_radius_mm > 0 or dims.bleed_mm > 0
        front_img, back_img = generate_ration_cards(rec, dims=dims, keep_alpha=keep_alpha)
        self._generated_front = front_img
        self._generated_back = back_img

        pf = _add_preview_bleed_guide(front_img, dims)
        pb = _add_preview_bleed_guide(back_img, dims)
        self.front_preview.setPixmap(
            _pil_to_qpixmap(pf, preview_bg=True).scaled(700, 440, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )
        self.back_preview.setPixmap(
            _pil_to_qpixmap(pb, preview_bg=True).scaled(700, 440, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )
        label = rec.head_name.strip() or rec.ufc_number.strip() or "Manual Entry"
        ow, oh = dims.output_pixel_size
        self.preview_info.setText(f"Live preview: {label}  ({ow}×{oh} px @ {dims.dpi} DPI)")

        self._preview_spinner_timer.stop()
        self.preview_loader.hide()
        self.preview_status_frame.setObjectName("PreviewStatusBarDone")
        self.preview_status_frame.style().unpolish(self.preview_status_frame)
        self.preview_status_frame.style().polish(self.preview_status_frame)
        extras = []
        if dims.corner_radius_mm > 0:
            extras.append(f"radius {dims.corner_radius_mm:.1f} mm")
        if dims.bleed_mm > 0:
            extras.append(f"bleed {dims.bleed_mm:.1f} mm")
        extra_str = f"  •  {', '.join(extras)}" if extras else ""
        self.preview_status_label.setText(f"✓  Preview updated — {ow} × {oh} px @ {dims.dpi} DPI{extra_str}")
        if switch_tab:
            self.tabs.setCurrentIndex(1)

    def _export_png(self, side: str) -> None:
        self._render_card(switch_tab=False)
        img = self._generated_front if side == "front" else self._generated_back
        if img is None:
            return
        rec = self._active_record()
        base = (rec.ufc_number or rec.card_number or "ration_card").strip().replace(" ", "_")
        out_path, _ = QFileDialog.getSaveFileName(self, f"Save {side.title()} PNG", f"{base}_{side}.png", "PNG Image (*.png)")
        if out_path:
            export_card_as_png(img, out_path, self._card_dims)
            self.status_message.emit(f"Saved {side} Ration Card PNG to {out_path}")

    def _export_pdf(self) -> None:
        self._render_card(switch_tab=False)
        if self._generated_front is None or self._generated_back is None:
            return
        rec = self._active_record()
        base = (rec.ufc_number or rec.card_number or "ration_card").strip().replace(" ", "_")
        out_path, _ = QFileDialog.getSaveFileName(self, "Export Print-Ready PDF", f"{base}_ration_card.pdf", "PDF File (*.pdf)")
        if out_path:
            export_cards_as_pdf(self._generated_front, self._generated_back, out_path, dims=self._card_dims)
            QMessageBox.information(self, "PDF Exported", f"Print-ready Ration Card PDF saved to:\n\n{out_path}")
            self.status_message.emit(f"Exported Ration Card PDF to {out_path}")

    def _build_raw_text_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        hint = QLabel(
            f"Raw Tamil Unicode text extracted from the Ration Card PDF (rendered with {TAMIL_FONT_FAMILY})."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #4A6657;")
        layout.addWidget(hint)

        self.raw_text_view = QTextEdit()
        self.raw_text_view.setFont(self._tamil_font)
        self.raw_text_view.setReadOnly(True)
        self.raw_text_view.setPlaceholderText("Raw extracted Tamil text will appear here after extraction.")
        layout.addWidget(self.raw_text_view, stretch=1)
        return tab

    def _on_home_clicked(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.home_requested.emit()

    def _current_pdf(self) -> Path | None:
        row = self.file_list.currentRow()
        if 0 <= row < len(self.uploaded_files):
            return self.uploaded_files[row]
        return None

    def _active_record(self) -> RationRecord:
        path = self._current_pdf()
        if path is not None:
            rec = self.records.get(path)
            if rec is None:
                rec = RationRecord(source_pdf=str(path))
                self.records[path] = rec
            return rec
        return self._manual_record

    def _format_list_label(self, path: Path) -> str:
        size_text = _format_size(path.stat().st_size) if path.exists() else "missing"
        rec = self.records.get(path)
        tag = "Extracted" if (rec and rec.extracted) else "Pending"
        return f"[{tag}] {path.name}  ({size_text})"

    def open_pdf_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Ration Card PDF",
            "",
            "PDF Files (*.pdf)",
        )
        if files:
            self.add_pdf_files(files)

    def add_pdf_files(self, file_paths: list[str]) -> None:
        added = 0
        for raw_path in file_paths:
            path = Path(raw_path).resolve()
            if path.suffix.lower() != ".pdf" or not path.exists() or path in self.uploaded_files:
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
            self.extract_selected_pdf()

    def clear_files(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.uploaded_files.clear()
        self.records.clear()
        self._manual_record = RationRecord(source_pdf="")
        self.file_list.clear()
        self.clear_button.setEnabled(False)
        self.extract_button.setEnabled(False)
        self.selected_file_label.setText("No PDF selected — upload a Ration Card PDF or type Tamil details directly.")
        self._load_record_into_form(self._manual_record)
        self.validation_banner.hide()
        self.progress_card.hide()
        self.status_message.emit("Ration Card file list cleared.")

    def _on_file_selected(self, row: int) -> None:
        path = self._current_pdf()
        if path is None:
            self._load_record_into_form(self._manual_record)
            return
        self.selected_file_label.setText(f"Selected PDF: {path.name}\nLocation: {path}")
        rec = self.records.get(path)
        self._load_record_into_form(rec if rec else RationRecord(source_pdf=str(path)))

    def _tick_spinner(self) -> None:
        self._spinner_idx = (self._spinner_idx + 1) % len(SPINNER_FRAMES)
        frame = SPINNER_FRAMES[self._spinner_idx]
        self.progress_title.setText(f"{frame}  Extracting Ration Card...")
        self.extract_button.setText(f"{frame} Extracting...")

    def _set_busy(self, busy: bool) -> None:
        self.extract_button.setEnabled(not busy and self._current_pdf() is not None)
        self.clear_button.setEnabled(not busy and bool(self.uploaded_files))
        self.drop_zone.upload_button.setEnabled(not busy)
        if not busy:
            self.extract_button.setText("Extract Details")

    def extract_selected_pdf(self) -> None:
        path = self._current_pdf()
        if path is None or (self._worker and self._worker.isRunning()):
            return
        self._hide_progress_timer.stop()
        self.progress_bar.setValue(0)
        self.progress_percent.setText("0%")
        self.progress_step.setText(f"Starting extraction for {path.name}...")
        self.progress_card.show()
        self._set_busy(True)
        self._spinner_timer.start()

        self._worker = RationExtractionWorker(path, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_record.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, percent: int, message: str) -> None:
        self.progress_step.setText(message)
        self.progress_anim.stop()
        self.progress_anim.setStartValue(self.progress_bar.value())
        self.progress_anim.setEndValue(max(0, min(100, percent)))
        self.progress_anim.start()
        self.progress_percent.setText(f"{percent}%")
        self.status_message.emit(message)

    def _on_finished(self, path: Path, record: RationRecord) -> None:
        self._spinner_timer.stop()
        self._on_progress(100, f"Extracted {path.name} ({len(record.members)} family member(s)).")
        self.progress_title.setText("✓  Extraction Complete")
        self._set_busy(False)
        self.records[path] = record

        for idx, p in enumerate(self.uploaded_files):
            if p == path:
                item = self.file_list.item(idx)
                if item:
                    item.setText(self._format_list_label(path))
                break

        if self._current_pdf() == path:
            self._load_record_into_form(record)
            self.tabs.setCurrentIndex(0)

        self._hide_progress_timer.start(2200)

    def _choose_photo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Family Head Photo",
            "",
            "Images (*.png *.jpg *.jpeg *.webp)",
        )
        if not path:
            return
        data = Path(path).read_bytes()
        self._active_record().photo_bytes = data
        self._update_photo_preview(data)

    def _update_photo_preview(self, photo_bytes: bytes) -> None:
        if photo_bytes:
            pm = QPixmap()
            if pm.loadFromData(photo_bytes):
                self.photo_label.setPixmap(
                    pm.scaled(104, 112, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
                return
        self.photo_label.clear()
        self.photo_label.setText("No photo")

    def _load_record_into_form(self, rec: RationRecord) -> None:
        self._loading_form = True
        try:
            self.card_number_input.setText(rec.card_number)
            self.ufc_input.setText(rec.ufc_number)
            self.shop_code_input.setText(rec.shop_code)
            self.nfsa_input.setText(rec.nfsa_type)
            self.total_members_input.setText(rec.total_members)
            self.cylinder_input.setText(rec.cylinder_count)
            self.year_input.setText(rec.year)

            self.head_name_input.setText(rec.head_name)
            self.father_husband_input.setText(rec.father_or_husband)
            self.dob_input.setText(rec.dob)
            self.gender_input.setText(rec.gender)
            self._update_photo_preview(rec.photo_bytes)

            self.addr1_input.setText(rec.address_line1)
            self.addr2_input.setText(rec.address_line2)
            self.addr3_input.setText(rec.address_line3)
            self.village_input.setText(rec.village)
            self.taluk_input.setText(rec.taluk)
            self.district_input.setText(rec.district)
            self.pincode_input.setText(rec.pincode)

            self.qr_data_input.setPlainText(rec.qr_data)
            self._update_qr_preview(rec.qr_data)

            self.raw_text_view.setPlainText(rec.raw_text)

            self.members_table.setRowCount(0)
            for member in rec.members:
                self._append_member_row(member)

            self._update_validation_banner(rec)
        finally:
            self._loading_form = False

    def _append_member_row(self, member: FamilyMember | None = None) -> None:
        row = self.members_table.rowCount()
        self.members_table.insertRow(row)
        vals = (
            [member.name, member.gender, member.dob, member.relationship]
            if member
            else ["", "", "", ""]
        )
        for col, val in enumerate(vals):
            item = QTableWidgetItem(val)
            item.setFont(self._tamil_font)
            self.members_table.setItem(row, col, item)

    def _add_member_row(self) -> None:
        self._append_member_row()
        self._sync_form_to_record()

    def _remove_selected_member(self) -> None:
        row = self.members_table.currentRow()
        if row >= 0:
            self.members_table.removeRow(row)
            self._sync_form_to_record()

    def _update_qr_preview(self, qr_text: str) -> None:
        text = qr_text.strip()
        if not text:
            self.qr_preview_label.clear()
            self.qr_preview_label.setText("QR Preview")
            return
        try:
            from io import BytesIO
            import qrcode

            qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=4, border=1)
            qr.add_data(text)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = BytesIO()
            img.save(buf, format="PNG")
            pm = QPixmap()
            if pm.loadFromData(buf.getvalue()):
                self.qr_preview_label.setPixmap(
                    pm.scaled(104, 104, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
                )
        except Exception:
            self.qr_preview_label.setText("QR Error")

    def _sync_form_to_record(self, *args) -> None:
        if self._loading_form:
            return
        rec = self._active_record()
        rec.card_number = self.card_number_input.text().strip()
        rec.ufc_number = self.ufc_input.text().strip()
        rec.shop_code = self.shop_code_input.text().strip()
        rec.nfsa_type = self.nfsa_input.text().strip()
        rec.total_members = self.total_members_input.text().strip()
        rec.cylinder_count = self.cylinder_input.text().strip()
        rec.year = self.year_input.text().strip()

        rec.head_name = self.head_name_input.text().strip()
        rec.father_or_husband = self.father_husband_input.text().strip()
        rec.dob = self.dob_input.text().strip()
        rec.gender = self.gender_input.text().strip()

        rec.address_line1 = self.addr1_input.text().strip()
        rec.address_line2 = self.addr2_input.text().strip()
        rec.address_line3 = self.addr3_input.text().strip()
        rec.village = self.village_input.text().strip()
        rec.taluk = self.taluk_input.text().strip()
        rec.district = self.district_input.text().strip()
        rec.pincode = self.pincode_input.text().strip()

        rec.qr_data = self.qr_data_input.toPlainText().strip()
        self._update_qr_preview(rec.qr_data)

        members: list[FamilyMember] = []
        for r in range(self.members_table.rowCount()):
            def _cell(c: int) -> str:
                it = self.members_table.item(r, c)
                return it.text().strip() if it else ""

            m = FamilyMember(name=_cell(0), gender=_cell(1), dob=_cell(2), relationship=_cell(3))
            if not m.is_empty():
                members.append(m)
        rec.members = members
        rec.warnings = validate_ration_record(rec)
        self._update_validation_banner(rec)

    def _update_validation_banner(self, rec: RationRecord) -> None:
        if not rec.extracted and not (rec.card_number or rec.head_name):
            self.validation_banner.hide()
            return
        if rec.warnings:
            self.validation_banner.setObjectName("WarningBox")
            self.validation_banner.setText("Please verify: " + " | ".join(rec.warnings))
        else:
            self.validation_banner.setObjectName("OkBox")
            self.validation_banner.setText(
                f"✓ All key Ration Card details extracted ({len(rec.members)} family member(s)). Edit any field above."
            )
        self.validation_banner.style().unpolish(self.validation_banner)
        self.validation_banner.style().polish(self.validation_banner)
        self.validation_banner.show()
