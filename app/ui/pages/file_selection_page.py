from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QFrame, QAbstractItemView, QMessageBox, QProgressBar,
    QApplication
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QColor, QFont
import os

from app.core.file_scanner import FileScanner
from app.models.file_model import FileStatus


class DropZoneLabel(QLabel):
    """Label that accepts drag and drop of files."""

    drag_entered = Signal()
    dropped = Signal(list)

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.drag_entered.emit()

    def dragLeaveEvent(self, event):
        self.setStyleSheet("")

    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet("")
        paths = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isfile(path):
                paths.append(path)
            elif os.path.isdir(path):
                for root, _, files in os.walk(path):
                    for f in files:
                        paths.append(os.path.join(root, f))
        if paths:
            self.dropped.emit(paths)


class FileSelectionPage(QWidget):
    """Page 1: File selection with drag & drop support."""

    files_added = Signal(list)

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.scanner = FileScanner()
        self.file_infos = {}  # path -> ExcelFileInfo
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Selección de archivos",
            "Arrastre archivos Excel o selecciónelos manualmente"
        )

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        self.drop_zone = DropZoneLabel(
            "\U0001F4C2  Arrastre aquí archivos Excel\n"
            "Formatos soportados: .xls, .xlsx, .xlsm"
        )
        self.drop_zone.setObjectName("dropZone")
        self.drop_zone.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_zone.setMinimumHeight(120)
        self.drop_zone.drag_entered.connect(self._on_drag_entered)
        self.drop_zone.dropped.connect(self._process_files)
        layout.addWidget(self.drop_zone)

        btn_layout = QHBoxLayout()

        self.add_files_btn = QPushButton("\U0001F4C4  Añadir archivos")
        self.add_files_btn.setObjectName("primaryBtn")
        self.add_files_btn.clicked.connect(self._add_files)
        btn_layout.addWidget(self.add_files_btn)

        self.add_folder_btn = QPushButton("\U0001F4C1  Añadir carpeta")
        self.add_folder_btn.setObjectName("secondaryBtn")
        self.add_folder_btn.clicked.connect(self._add_folder)
        btn_layout.addWidget(self.add_folder_btn)

        self.clear_btn = QPushButton("\U0001F5D1  Limpiar todo")
        self.clear_btn.setObjectName("dangerBtn")
        self.clear_btn.clicked.connect(self._clear_all)
        btn_layout.addWidget(self.clear_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.files_table = QTableWidget()
        self.files_table.setColumnCount(6)
        self.files_table.setHorizontalHeaderLabels([
            "Archivo", "Tamaño", "Extensión", "Estado", "Detalles", "Acciones"
        ])
        self.files_table.setAlternatingRowColors(True)
        self.files_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.files_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.files_table.horizontalHeader().setStretchLastSection(True)
        self.files_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.files_table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.Stretch
        )
        self.files_table.setColumnWidth(1, 90)
        self.files_table.setColumnWidth(2, 80)
        self.files_table.setColumnWidth(3, 120)
        self.files_table.setColumnWidth(5, 180)
        layout.addWidget(self.files_table, 1)

        self.count_label = QLabel("0 archivos añadidos")
        self.count_label.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        layout.addWidget(self.count_label)

    def _on_drag_entered(self):
        self.drop_zone.setStyleSheet(
            "background-color: #eaf2f8; border: 2px dashed #3498db;"
            "border-radius: 10px; padding: 30px;"
        )

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar archivos Excel",
            "", "Archivos Excel (*.xlsx *.xls *.xlsm);;Todos (*.*)"
        )
        if paths:
            self._process_files(paths)

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta")
        if folder:
            paths = []
            for root, _, files in os.walk(folder):
                for f in files:
                    paths.append(os.path.join(root, f))
            if paths:
                self._process_files(paths)

    def _process_files(self, paths: list):
        self.progress.setVisible(True)
        self.progress.setMaximum(len(paths))

        file_infos = []
        for i, path in enumerate(paths):
            file_info = self.scanner.scan_file(path)
            file_infos.append(file_info)
            self.progress.setValue(i + 1)
            QApplication.processEvents()

        file_infos = self.scanner.detect_duplicates(file_infos)

        new_count = 0
        for fi in file_infos:
            if fi.path not in self.file_infos:
                self.file_infos[fi.path] = fi
                self._add_file_to_table(fi)
                new_count += 1

        self.progress.setVisible(False)
        self._update_count()
        self.files_added.emit(list(self.file_infos.values()))

    def _add_file_to_table(self, fi):
        row = self.files_table.rowCount()
        self.files_table.insertRow(row)

        filename_item = QTableWidgetItem(fi.filename)
        filename_item.setData(Qt.ItemDataRole.UserRole, fi.path)
        self.files_table.setItem(row, 0, filename_item)

        size_mb = fi.size_bytes / (1024 * 1024)
        size_item = QTableWidgetItem(f"{size_mb:.1f} MB")
        size_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.files_table.setItem(row, 1, size_item)

        ext_item = QTableWidgetItem(fi.extension)
        ext_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.files_table.setItem(row, 2, ext_item)

        status_text, status_color = {
            FileStatus.READ_OK: ("\u2705 Correcto", "#27ae60"),
            FileStatus.WARNING: ("\u26A0 Advertencia", "#f39c12"),
            FileStatus.INVALID: ("\u274C No válido", "#e74c3c"),
            FileStatus.EXCLUDED: ("\u23F8 Excluido", "#95a5a6"),
            FileStatus.PENDING: ("\u23F3 Pendiente", "#7f8c8d"),
        }.get(fi.status, ("Desconocido", "#7f8c8d"))

        status_item = QTableWidgetItem(status_text)
        status_item.setForeground(QColor(status_color))
        status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.files_table.setItem(row, 3, status_item)

        details = fi.error_message or ""
        if fi.issues:
            details = "; ".join(i.message for i in fi.issues[:3])
        self.files_table.setItem(row, 4, QTableWidgetItem(details))

        actions_widget = QWidget()
        actions_layout = QHBoxLayout(actions_widget)
        actions_layout.setContentsMargins(4, 2, 4, 2)
        actions_layout.setSpacing(4)

        remove_btn = QPushButton("Quitar")
        remove_btn.setObjectName("dangerBtn")
        remove_btn.setFixedSize(60, 26)
        remove_btn.setFont(QFont(remove_btn.font().family(), 10))
        remove_btn.clicked.connect(lambda checked, p=fi.path: self._remove_file(p))
        actions_layout.addWidget(remove_btn)

        open_btn = QPushButton("Abrir")
        open_btn.setObjectName("secondaryBtn")
        open_btn.setFixedSize(50, 26)
        open_btn.setFont(QFont(open_btn.font().family(), 10))
        open_btn.clicked.connect(
            lambda checked, p=fi.path: os.startfile(os.path.dirname(p))
        )
        actions_layout.addWidget(open_btn)

        actions_layout.addStretch()
        self.files_table.setCellWidget(row, 5, actions_widget)

    def _remove_file(self, path: str):
        if path in self.file_infos:
            del self.file_infos[path]

        for row in range(self.files_table.rowCount()):
            item = self.files_table.item(row, 0)
            if item and item.data(Qt.ItemDataRole.UserRole) == path:
                self.files_table.removeRow(row)
                break

        self._update_count()

    def _clear_all(self):
        self.file_infos.clear()
        self.files_table.setRowCount(0)
        self._update_count()

    def _update_count(self):
        valid = sum(
            1 for fi in self.file_infos.values()
            if fi.status in (FileStatus.READ_OK, FileStatus.WARNING)
        )
        total = len(self.file_infos)
        self.count_label.setText(
            f"{total} archivos añadidos | {valid} válidos para procesar"
        )

        self.main_window.file_infos = list(self.file_infos.values())
        self.main_window.valid_files = [
            fi for fi in self.file_infos.values()
            if fi.status in (FileStatus.READ_OK, FileStatus.WARNING)
        ]
