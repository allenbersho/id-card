"""Main desktop window for the Farmer ID Card Generation Software."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = PROJECT_ROOT / "template"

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
QLabel#BadgeOffline {
    background-color: #126942;
    color: #FFD600;
    font-size: 11px;
    font-weight: 600;
    padding: 5px 10px;
    border-radius: 12px;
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
    padding: 8px 16px;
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
QLineEdit, QTextEdit, QListWidget {
    background-color: #FAFDFB;
    border: 1px solid #C2D6CA;
    border-radius: 6px;
    padding: 6px;
    color: #163020;
}
QLineEdit:focus, QTextEdit:focus {
    border: 1px solid #084C2E;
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


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


class PdfDropZone(QWidget):
    """Drag-and-drop area that prompts the user to upload PDF documents."""

    files_dropped = Signal(list)
    upload_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(140)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(8)

        title = QLabel("Upload Farmer Registration PDF")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 16px; font-weight: 700; color: #084C2E; background: transparent; border: none;"
        )

        subtitle = QLabel("Drag & drop one or more PDF files here, or click the button below")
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
    """Primary desktop interface for uploading PDFs and previewing the workflow."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Farmer ID Card Generator")
        self.resize(1080, 700)
        self.setMinimumSize(860, 580)
        self.setStyleSheet(STYLESHEET)

        self.uploaded_files: list[Path] = []
        self._build_ui()
        self._load_template_previews()

    def _build_ui(self) -> None:
        central = QWidget()
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(16, 16, 16, 12)
        root_layout.setSpacing(14)

        # Header banner
        header = QWidget()
        header.setObjectName("HeaderBanner")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 14, 20, 14)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Farmer ID Card Generator")
        title.setObjectName("HeaderTitle")
        subtitle = QLabel("Offline desktop tool to extract Farmer Registration PDFs and generate ID cards")
        subtitle.setObjectName("HeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        offline_badge = QLabel("OFFLINE MODE")
        offline_badge.setObjectName("BadgeOffline")

        header_layout.addLayout(title_box, stretch=1)
        header_layout.addWidget(offline_badge, alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        root_layout.addWidget(header)

        # Main split area
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel: Upload & file queue
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(12)

        self.drop_zone = PdfDropZone()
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
        self.clear_button.clicked.connect(self.clear_files)
        self.clear_button.setEnabled(False)

        self.extract_button = QPushButton("Extract Details (Next Step)")
        self.extract_button.setEnabled(False)
        self.extract_button.clicked.connect(self._on_extract_clicked)

        queue_buttons.addWidget(self.clear_button)
        queue_buttons.addWidget(self.extract_button, stretch=1)
        queue_layout.addLayout(queue_buttons)

        left_layout.addWidget(queue_group, stretch=1)
        splitter.addWidget(left_panel)

        # Right panel: Details form & template preview
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)

        self.tabs = QTabWidget()

        # Tab 1: Farmer details (verification / manual entry placeholder)
        details_tab = QWidget()
        details_layout = QVBoxLayout(details_tab)
        details_layout.setContentsMargins(12, 12, 12, 12)

        self.selected_file_label = QLabel("No PDF selected yet. Upload a PDF to begin.")
        self.selected_file_label.setStyleSheet("color: #4A6657; font-style: italic;")
        self.selected_file_label.setWordWrap(True)
        details_layout.addWidget(self.selected_file_label)

        form_group = QGroupBox("Farmer Details (Verification / Manual Entry)")
        form_layout = QFormLayout(form_group)
        form_layout.setSpacing(10)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Auto-extracted or enter manually")
        self.gender_input = QLineEdit()
        self.gender_input.setPlaceholderText("Male / Female / Other")
        self.dob_input = QLineEdit()
        self.dob_input.setPlaceholderText("DD/MM/YYYY")
        self.mobile_input = QLineEdit()
        self.mobile_input.setPlaceholderText("10-digit mobile number")
        self.farmer_id_input = QLineEdit()
        self.farmer_id_input.setPlaceholderText("Farmer ID")
        self.aadhaar_input = QLineEdit()
        self.aadhaar_input.setPlaceholderText("Optional / Masked Aadhaar")
        self.address_input = QTextEdit()
        self.address_input.setPlaceholderText("Address details (for back side of ID card)")
        self.address_input.setFixedHeight(76)

        form_layout.addRow("Name:", self.name_input)
        form_layout.addRow("Gender:", self.gender_input)
        form_layout.addRow("Date of Birth:", self.dob_input)
        form_layout.addRow("Mobile:", self.mobile_input)
        form_layout.addRow("Farmer ID:", self.farmer_id_input)
        form_layout.addRow("Aadhaar:", self.aadhaar_input)
        form_layout.addRow("Address:", self.address_input)

        details_layout.addWidget(form_group)

        export_row = QHBoxLayout()
        self.generate_button = QPushButton("Generate ID Card (Coming Soon)")
        self.generate_button.setEnabled(False)
        export_row.addStretch()
        export_row.addWidget(self.generate_button)
        details_layout.addLayout(export_row)
        details_layout.addStretch()

        # Tab 2: Template Preview
        preview_tab = QWidget()
        preview_layout = QVBoxLayout(preview_tab)
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.setSpacing(10)

        front_label_title = QLabel("Template — Front")
        front_label_title.setStyleSheet("font-weight: 700; color: #084C2E;")
        self.front_preview = QLabel("front.jpeg not found in template/")
        self.front_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)

        back_label_title = QLabel("Template — Back")
        back_label_title.setStyleSheet("font-weight: 700; color: #084C2E;")
        self.back_preview = QLabel("back.jpeg not found in template/")
        self.back_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)

        preview_layout.addWidget(front_label_title)
        preview_layout.addWidget(self.front_preview, stretch=1)
        preview_layout.addWidget(back_label_title)
        preview_layout.addWidget(self.back_preview, stretch=1)

        self.tabs.addTab(details_tab, "Farmer Details")
        self.tabs.addTab(preview_tab, "ID Card Template")
        right_layout.addWidget(self.tabs)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        root_layout.addWidget(splitter, stretch=1)

        self.setCentralWidget(central)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        status_bar.showMessage("Ready — Please upload a Farmer Registration PDF to get started.")

    def _load_template_previews(self) -> None:
        front_path = TEMPLATE_DIR / "front.jpeg"
        back_path = TEMPLATE_DIR / "back.jpeg"

        if front_path.exists():
            pixmap = QPixmap(str(front_path))
            self.front_preview.setPixmap(
                pixmap.scaled(420, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )
        if back_path.exists():
            pixmap = QPixmap(str(back_path))
            self.back_preview.setPixmap(
                pixmap.scaled(420, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            )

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
            size_text = _format_size(path.stat().st_size)
            item = QListWidgetItem(f"{path.name}  ({size_text})")
            item.setToolTip(str(path))
            self.file_list.addItem(item)
            added += 1

        if added:
            self.file_list.setCurrentRow(self.file_list.count() - 1)
            self.clear_button.setEnabled(True)
            self.extract_button.setEnabled(True)
            self.statusBar().showMessage(
                f"Uploaded {added} PDF file(s). Total in queue: {len(self.uploaded_files)}."
            )

    def clear_files(self) -> None:
        self.uploaded_files.clear()
        self.file_list.clear()
        self.clear_button.setEnabled(False)
        self.extract_button.setEnabled(False)
        self.selected_file_label.setText("No PDF selected yet. Upload a PDF to begin.")
        self.statusBar().showMessage("File list cleared. Upload a PDF to get started.")

    def _on_file_selected(self, row: int) -> None:
        if 0 <= row < len(self.uploaded_files):
            path = self.uploaded_files[row]
            self.selected_file_label.setText(f"Selected PDF: {path.name}\nLocation: {path}")
        else:
            self.selected_file_label.setText("No PDF selected yet. Upload a PDF to begin.")

    def _on_extract_clicked(self) -> None:
        row = self.file_list.currentRow()
        if row < 0 or row >= len(self.uploaded_files):
            return
        selected = self.uploaded_files[row]
        QMessageBox.information(
            self,
            "Extraction Coming Next",
            f"PDF uploaded successfully:\n\n{selected.name}\n\n"
            "OCR and rule-based field extraction will be added in the next step.",
        )
