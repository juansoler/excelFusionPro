from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTreeWidget, QTreeWidgetItem, QHeaderView, QMessageBox,
    QFrame, QProgressBar
)
from PySide6.QtCore import Qt, Signal, QSize, QThread
from PySide6.QtGui import QFont, QColor

from app.core.sheet_scan_worker import SheetScanWorker


class SheetSelectionPage(QWidget):
    """Page 2: Sheet selection per file."""

    sheet_decisions_changed = Signal()

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.sheet_selections = {}
        self.file_infos = []
        self._thread = None
        self._worker = None
        self._scanning = False
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Selección de hojas",
            "Elija la hoja de datos de cada archivo"
        )
        self._load_sheets()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        quick_layout = QHBoxLayout()

        self.first_sheet_btn = QPushButton("\U0001F4C4  Usar primera hoja en todos")
        self.first_sheet_btn.setObjectName("secondaryBtn")
        self.first_sheet_btn.clicked.connect(self._use_first_sheet_all)
        quick_layout.addWidget(self.first_sheet_btn)

        self.auto_detect_btn = QPushButton("\U0001F50D  Hoja con más datos en todos")
        self.auto_detect_btn.setObjectName("secondaryBtn")
        self.auto_detect_btn.clicked.connect(self._auto_detect_best)
        quick_layout.addWidget(self.auto_detect_btn)

        quick_layout.addStretch()
        layout.addLayout(quick_layout)

        self.sheet_tree = QTreeWidget()
        self.sheet_tree.setHeaderLabels([
            "Archivo", "Hoja", "Filas", "Columnas", "Decisión"
        ])
        self.sheet_tree.setAlternatingRowColors(True)
        self.sheet_tree.setRootIsDecorated(True)
        self.sheet_tree.header().setStretchLastSection(True)
        self.sheet_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.sheet_tree.setColumnWidth(1, 150)
        self.sheet_tree.setColumnWidth(2, 60)
        self.sheet_tree.setColumnWidth(3, 70)
        self.sheet_tree.setColumnWidth(4, 220)
        layout.addWidget(self.sheet_tree, 1)

        # Selection counter
        self.selection_label = QLabel("")
        self.selection_label.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        layout.addWidget(self.selection_label)

        self.scan_progress = QProgressBar()
        self.scan_progress.setVisible(False)
        layout.addWidget(self.scan_progress)

    def _load_sheets(self):
        self.sheet_tree.clear()
        self.sheet_selections.clear()

        valid_files = getattr(self.main_window, 'valid_files', [])
        if not valid_files:
            self.selection_label.setText("No hay archivos válidos")
            return

        self.file_infos = valid_files

        self._cleanup_thread()

        self.scan_progress.setVisible(True)
        self.scan_progress.setMaximum(len(valid_files))
        self.scan_progress.setValue(0)
        self.selection_label.setText("Escaneando hojas...")
        self.first_sheet_btn.setEnabled(False)
        self.auto_detect_btn.setEnabled(False)

        self._thread = QThread()
        self._worker = SheetScanWorker(valid_files)
        self._worker.moveToThread(self._thread)

        self._worker.progress.connect(self._on_scan_progress)
        self._worker.file_scanned.connect(self._on_file_scanned)
        self._worker.file_error.connect(self._on_file_scan_error)
        self._worker.finished.connect(self._on_scan_finished)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

    def _cleanup_thread(self):
        if self._thread and self._thread.isRunning():
            if self._worker:
                self._worker.cancel()
            self._thread.quit()
            self._thread.wait(2000)

    def _on_scan_progress(self, current, total):
        self.scan_progress.setValue(current)
        self.selection_label.setText(
            f"Escaneando hojas... {current} de {total}"
        )

    def _on_file_scanned(self, file_info, sheets):
        file_info.sheets = sheets
        self._build_file_tree(file_info, sheets)

    def _on_file_scan_error(self, file_info, error_msg):
        file_item = QTreeWidgetItem(self.sheet_tree)
        file_item.setText(0, f"{file_info.filename} — Error: {error_msg}")

    def _on_scan_finished(self):
        self.scan_progress.setVisible(False)
        self.first_sheet_btn.setEnabled(True)
        self.auto_detect_btn.setEnabled(True)
        self._update_selection_label()

    def _build_file_tree(self, file_info, sheets):
        file_item = QTreeWidgetItem(self.sheet_tree)
        file_item.setText(0, file_info.filename)
        file_item.setExpanded(True)
        file_item.setData(0, Qt.ItemDataRole.UserRole, file_info)

        for sheet in sheets:
            if not sheet.has_data:
                continue

            sheet_item = QTreeWidgetItem(file_item)
            sheet_item.setText(1, sheet.name)
            sheet_item.setText(2, str(sheet.rows_count))
            sheet_item.setText(3, str(sheet.columns_count))
            sheet_item.setData(0, Qt.ItemDataRole.UserRole, (file_info, sheet))

            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(2, 2, 2, 2)
            btn_layout.setSpacing(6)

            use_btn = QPushButton("\u2705 Usar")
            use_btn.setObjectName("successBtn")
            use_btn.setFixedSize(70, 26)
            use_btn.setFont(QFont(use_btn.font().family(), 10))
            use_btn.clicked.connect(
                lambda checked, fi=file_info, si=sheet:
                self._select_sheet(fi, si)
            )
            btn_layout.addWidget(use_btn)

            skip_btn = QPushButton("\u274C No usar")
            skip_btn.setObjectName("dangerBtn")
            skip_btn.setFixedSize(70, 26)
            skip_btn.setFont(QFont(skip_btn.font().family(), 10))
            skip_btn.clicked.connect(
                lambda checked, fi=file_info, si=sheet, sitem=sheet_item:
                self._exclude_sheet(fi, si, sitem)
            )
            btn_layout.addWidget(skip_btn)

            btn_layout.addStretch()
            self.sheet_tree.setItemWidget(sheet_item, 4, btn_widget)

        # Auto-select sheet with most data by default
        if file_item.childCount() > 0:
            best_idx = 0
            max_rows = 0
            for j in range(file_item.childCount()):
                rows_text = file_item.child(j).text(2)
                try:
                    rows = int(rows_text)
                    if rows > max_rows:
                        max_rows = rows
                        best_idx = j
                except ValueError:
                    pass
            child = file_item.child(best_idx)
            fi_si = child.data(0, Qt.ItemDataRole.UserRole)
            if fi_si:
                self._select_sheet(fi_si[0], fi_si[1])

    def _select_sheet(self, file_info, sheet_info):
        key = file_info.path
        self.sheet_selections[key] = (sheet_info.name, sheet_info)
        sheet_info.selected = True
        self.main_window.sheet_selections = self.sheet_selections
        self._update_selection_label()
        self.sheet_decisions_changed.emit()

    def _exclude_sheet(self, file_info, sheet_info, sheet_item):
        key = file_info.path
        if key in self.sheet_selections and self.sheet_selections[key][0] == sheet_info.name:
            del self.sheet_selections[key]
            sheet_info.selected = False
        parent = sheet_item.parent()
        if parent:
            parent.removeChild(sheet_item)
        self.main_window.sheet_selections = self.sheet_selections
        self._update_selection_label()
        self.sheet_decisions_changed.emit()

    def _update_selection_label(self):
        count = len(self.sheet_selections)
        total = len(self.file_infos)
        self.selection_label.setText(
            f"{count} de {total} archivos con hoja seleccionada"
        )

    def _use_first_sheet_all(self):
        for i in range(self.sheet_tree.topLevelItemCount()):
            file_item = self.sheet_tree.topLevelItem(i)
            if file_item.childCount() > 0:
                child = file_item.child(0)
                fi_si = child.data(0, Qt.ItemDataRole.UserRole)
                if fi_si:
                    self._select_sheet(fi_si[0], fi_si[1])

    def _auto_detect_best(self):
        for i in range(self.sheet_tree.topLevelItemCount()):
            file_item = self.sheet_tree.topLevelItem(i)
            best_idx = 0
            max_rows = 0
            for j in range(file_item.childCount()):
                rows_text = file_item.child(j).text(2)
                try:
                    rows = int(rows_text)
                    if rows > max_rows:
                        max_rows = rows
                        best_idx = j
                except ValueError:
                    pass
            if file_item.childCount() > 0:
                child = file_item.child(best_idx)
                fi_si = child.data(0, Qt.ItemDataRole.UserRole)
                if fi_si:
                    self._select_sheet(fi_si[0], fi_si[1])
