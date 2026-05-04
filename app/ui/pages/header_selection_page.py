import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QSpinBox, QHeaderView,
    QGroupBox, QInputDialog,
)
from PySide6.QtCore import Qt, Signal

from app.core.excel_reader import ExcelReader
from app.core.header_detector import HeaderDetector


class HeaderSelectionPage(QWidget):
    """Page 3: Header row detection and manual override."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.reader = ExcelReader()
        self.detector = HeaderDetector()
        self.header_results = {}
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Detección de cabeceras",
            "Revise y confirme la fila de cabecera para cada archivo"
        )
        self._detect_headers()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        quick_layout = QHBoxLayout()

        self.auto_all_btn = QPushButton("\U0001F50D  Autodetectar todo")
        self.auto_all_btn.setObjectName("primaryBtn")
        self.auto_all_btn.clicked.connect(self._detect_headers)
        quick_layout.addWidget(self.auto_all_btn)

        self.same_row_btn = QPushButton("Aplicar misma fila a todos")
        self.same_row_btn.setObjectName("secondaryBtn")
        self.same_row_btn.clicked.connect(self._apply_same_row)
        quick_layout.addWidget(self.same_row_btn)

        quick_layout.addStretch()
        layout.addLayout(quick_layout)

        self.header_info_layout = QVBoxLayout()
        layout.addLayout(self.header_info_layout, 1)

    def _detect_headers(self):
        self._clear_header_info()
        self.header_results.clear()

        selections = getattr(self.main_window, 'sheet_selections', {})
        if not selections:
            return

        for file_path, (sheet_name, sheet_info) in selections.items():
            try:
                raw_data = self.reader.read_raw_data(file_path, sheet_name)
                best_row, confidence, scores = self.detector.detect_header_row(
                    raw_data
                )
                result = self.detector.suggest_header_row(
                    file_path, sheet_name, self.reader
                )

                self.header_results[file_path] = {
                    'suggested_row': best_row,
                    'confidence': confidence,
                    'preview_headers': result.get('preview_headers', []),
                    'preview_data': result.get('preview_data', []),
                    'sheet_name': sheet_name,
                }

                self._add_header_card(file_path, best_row, confidence, result)

            except Exception as e:
                self.header_results[file_path] = {
                    'error': str(e),
                    'sheet_name': sheet_name,
                }

        self.main_window.header_results = self.header_results

    def _add_header_card(self, file_path, suggested_row, confidence, result):
        card = QGroupBox(os.path.basename(file_path))
        card_layout = QVBoxLayout(card)

        info_layout = QHBoxLayout()

        if confidence >= 80:
            confidence_color = "#27ae60"
        elif confidence >= 50:
            confidence_color = "#f39c12"
        else:
            confidence_color = "#e74c3c"

        info_label = QLabel(
            f"Fila sugerida: <b>{suggested_row + 1}</b> "
            f"(0-indexed: {suggested_row}) | "
            f"Confianza: <span style='color:{confidence_color};"
            f"font-weight:bold'>{confidence:.0f}%</span>"
        )
        info_layout.addWidget(info_label)
        info_layout.addStretch()

        info_layout.addWidget(QLabel("Fila manual:"))
        spin = QSpinBox()
        spin.setMinimum(0)
        spin.setMaximum(50)
        spin.setValue(suggested_row)
        spin.valueChanged.connect(
            lambda v, fp=file_path: self._manual_header_override(fp, v)
        )
        info_layout.addWidget(spin)

        card_layout.addLayout(info_layout)

        preview = QTableWidget()
        headers = result.get('preview_headers', [])
        data = result.get('preview_data', [])

        if headers:
            preview.setColumnCount(len(headers))
            preview.setHorizontalHeaderLabels([str(h) for h in headers])

            for r, row_data in enumerate(data[:5]):
                preview.insertRow(r)
                for c, val in enumerate(row_data[:len(headers)]):
                    cell_text = str(val) if val is not None else ""
                    preview.setItem(r, c, QTableWidgetItem(cell_text))

            preview.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.ResizeToContents
            )
            preview.setMaximumHeight(150)

        card_layout.addWidget(preview)
        self.header_info_layout.addWidget(card)

    def _manual_header_override(self, file_path, row):
        if file_path in self.header_results:
            self.header_results[file_path]['manual_row'] = row
            self.header_results[file_path]['user_modified'] = True

    def _apply_same_row(self):
        row, ok = QInputDialog.getInt(
            self, "Fila de cabecera",
            "Número de fila (1-indexed):", 1, 1, 50
        )
        if ok:
            for file_path in self.header_results:
                self.header_results[file_path]['manual_row'] = row - 1
                self.header_results[file_path]['user_modified'] = True

    def _clear_header_info(self):
        while self.header_info_layout.count():
            item = self.header_info_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
