import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QSpinBox, QHeaderView,
    QGroupBox, QScrollArea, QInputDialog, QFrame, QProgressBar,
    QApplication
)
from PySide6.QtCore import Qt, Signal, QSize, QThread
from PySide6.QtGui import QFont

from app.core.header_detection_worker import HeaderDetectionWorker


class HeaderSelectionPage(QWidget):
    """Page 3: Header row detection and manual override."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.header_results = {}
        self._thread = None
        self._worker = None
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Detección de cabeceras",
            "Revise y confirme la fila de cabecera para cada archivo"
        )
        selections = getattr(self.main_window, 'sheet_selections', {})
        if not selections:
            return
        already_detected = (
            bool(self.header_results)
            and set(self.header_results.keys()) == set(selections.keys())
        )
        if not already_detected:
            self._detect_headers()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 10, 30, 10)
        main_layout.setSpacing(10)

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
        main_layout.addLayout(quick_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        main_layout.addWidget(self.status_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.cards_widget = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_widget)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(15)
        self.cards_layout.addStretch()

        scroll.setWidget(self.cards_widget)
        main_layout.addWidget(scroll, 1)

    def _detect_headers(self):
        self._cleanup_thread()
        self._clear_cards()
        self.header_results.clear()

        selections = getattr(self.main_window, 'sheet_selections', {})
        if not selections:
            return

        self.auto_all_btn.setEnabled(False)
        self.same_row_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(selections))
        self.progress_bar.setValue(0)
        self.status_label.setText("Detectando cabeceras...")

        self._thread = QThread()
        self._worker = HeaderDetectionWorker(selections)
        self._worker.moveToThread(self._thread)

        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self._on_status)
        self._worker.file_result.connect(self._on_file_result)
        self._worker.file_error.connect(self._on_file_error)
        self._worker.finished.connect(self._on_finished)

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

    def _on_progress(self, current, total):
        self.progress_bar.setValue(current)
        QApplication.processEvents()

    def _on_status(self, msg):
        self.status_label.setText(msg)
        QApplication.processEvents()

    def _on_file_result(self, file_path, result):
        best_row = result.get('suggested_row', -1)
        confidence = result.get('confidence', 0.0)
        self.header_results[file_path] = result
        self._add_header_card(file_path, best_row, confidence, result)

    def _on_file_error(self, file_path, error_msg):
        self.status_label.setText(f"Error en {os.path.basename(file_path)}: {error_msg}")

    def _on_finished(self, results):
        self.progress_bar.setVisible(False)
        self.status_label.setText("Detección de cabeceras completada.")
        self.auto_all_btn.setEnabled(True)
        self.same_row_btn.setEnabled(True)
        self.main_window.header_results = results

    def _add_header_card(self, file_path, suggested_row, confidence, result):
        card = QGroupBox(os.path.basename(file_path))
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(8)

        info_layout = QHBoxLayout()

        if confidence >= 80:
            confidence_color = "#27ae60"
        elif confidence >= 50:
            confidence_color = "#f39c12"
        else:
            confidence_color = "#e74c3c"

        info_label = QLabel(
            f"Fila sugerida: <b>{suggested_row + 1}</b> "
            f"| Confianza: <span style='color:{confidence_color};font-weight:bold'>"
            f"{confidence:.0f}%</span>"
        )
        info_layout.addWidget(info_label)
        info_layout.addStretch()

        info_layout.addWidget(QLabel("Fila:"))
        spin = QSpinBox()
        spin.setMinimum(0)
        spin.setMaximum(50)
        spin.setValue(suggested_row)
        spin.valueChanged.connect(
            lambda v, fp=file_path: self._manual_header_override(fp, v)
        )
        info_layout.addWidget(spin)

        card_layout.addLayout(info_layout)

        headers = result.get('preview_headers', [])
        data = result.get('preview_data', [])

        if headers:
            preview = QTableWidget()
            preview.setColumnCount(len(headers))
            preview.setHorizontalHeaderLabels([str(h) for h in headers])

            display_rows = min(len(data), 5)
            preview.setRowCount(display_rows)
            for r in range(display_rows):
                row_data = data[r] if r < len(data) else []
                for c in range(len(headers)):
                    val = row_data[c] if c < len(row_data) else ""
                    cell_text = str(val) if val is not None else ""
                    preview.setItem(r, c, QTableWidgetItem(cell_text))

            header = preview.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            header.setMinimumSectionSize(80)

            row_height = preview.rowHeight(0) if display_rows > 0 else 28
            header_height = header.height()
            total_height = header_height + (display_rows * row_height) + 4
            preview.setFixedHeight(min(total_height + 10, 200))
            preview.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

            card_layout.addWidget(preview)

        self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)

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
            self._detect_headers()

    def _clear_cards(self):
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
