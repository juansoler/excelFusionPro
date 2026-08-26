import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTreeWidget, QTreeWidgetItem, QProgressBar, QHeaderView,
    QTextEdit, QApplication
)
from PySide6.QtCore import Qt, Signal, QThread

from app.core.preprocessing_worker import PreprocessingWorker


class PreprocessingPage(QWidget):
    """Page 4: Preprocessing — runs in background thread."""

    preprocessing_done = Signal()

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.dataframes = {}
        self.analyses = {}
        self._thread = None
        self._worker = None
        self._data_hash = None
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Preprocesado",
            "Analizando archivos en segundo plano..."
        )
        current_hash = self._compute_data_hash()
        if current_hash != self._data_hash or not self.dataframes:
            self.main_window.set_next_enabled(False)
            self._start_preprocessing()
        else:
            self.main_window.set_page_info(
                "Preprocesado",
                "An\u00e1lisis completado"
            )
            self.main_window.set_next_enabled(True)

    def _compute_data_hash(self):
        selections = getattr(self.main_window, 'sheet_selections', {})
        header_results = getattr(self.main_window, 'header_results', {})
        if not selections:
            return None
        keys = tuple(sorted(selections.keys()))
        hr_keys = tuple(sorted(header_results.keys()))
        return hash((keys, hr_keys))

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("Preparando...")
        self.status_label.setStyleSheet("color: #7f8c8d; font-size: 13px;")
        layout.addWidget(self.status_label)

        # Cancel button
        cancel_layout = QHBoxLayout()
        cancel_layout.addStretch()
        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("dangerBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_preprocessing)
        cancel_layout.addWidget(self.cancel_btn)
        layout.addLayout(cancel_layout)

        # Results tree
        self.results_tree = QTreeWidget()
        self.results_tree.setHeaderLabels([
            "Archivo", "Hoja", "Estado", "Filas", "Columnas", "Problemas"
        ])
        self.results_tree.setAlternatingRowColors(True)
        self.results_tree.header().setStretchLastSection(True)
        layout.addWidget(self.results_tree, 1)

        # Summary text
        self.summary_text = QTextEdit()
        self.summary_text.setReadOnly(True)
        self.summary_text.setMaximumHeight(120)
        self.summary_text.setStyleSheet(
            "background-color: #f8f9fa; border-radius: 4px;"
        )
        layout.addWidget(self.summary_text)

    # ==================================================================
    #  Background thread
    # ==================================================================

    def _start_preprocessing(self):
        selections = getattr(self.main_window, 'sheet_selections', {})
        header_results = getattr(self.main_window, 'header_results', {})

        if not selections:
            self.status_label.setText("No hay archivos seleccionados.")
            return

        file_list = [(path, name) for path, (name, _) in selections.items()]
        if not file_list:
            return

        self._cleanup_thread()

        self.results_tree.clear()
        self.dataframes.clear()
        self.analyses.clear()

        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(file_list))
        self.progress_bar.setValue(0)
        self.cancel_btn.setVisible(True)
        self.status_label.setText("Iniciando preprocesado...")

        self._data_hash = self._compute_data_hash()

        self._thread = QThread()
        self._worker = PreprocessingWorker(file_list, header_results)
        self._worker.moveToThread(self._thread)

        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self._on_status)
        self._worker.file_result.connect(self._on_file_result)
        self._worker.error_occurred.connect(self._on_file_error)
        self._worker.finished.connect(self._on_finished)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

    def _cancel_preprocessing(self):
        if self._worker:
            self._worker.cancel()
            self.status_label.setText("Cancelando...")
            self.cancel_btn.setEnabled(False)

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

    def _on_file_result(self, file_name, analysis):
        file_item = QTreeWidgetItem(self.results_tree)
        file_item.setText(0, file_name)
        file_item.setText(1, analysis.get('source_sheet', ''))
        issues = analysis.get('issues', [])
        file_item.setText(2, "\u2705 OK" if not issues else "\u26A0 Advertencia")
        file_item.setText(3, str(analysis.get('row_count', 0)))
        file_item.setText(4, str(analysis.get('col_count', 0)))
        file_item.setText(5, str(len(issues)))

        for issue in issues[:5]:
            issue_item = QTreeWidgetItem(file_item)
            issue_item.setText(0, f"  {issue.message}")

    def _on_file_error(self, file_name, error_msg):
        file_item = QTreeWidgetItem(self.results_tree)
        file_item.setText(0, file_name)
        file_item.setText(2, "\u274C Error")
        file_item.setText(5, error_msg)

    def _on_finished(self, dataframes, analyses):
        self.progress_bar.setVisible(False)
        self.cancel_btn.setVisible(False)

        self.dataframes = dataframes
        self.analyses = analyses

        total_files = len(dataframes)
        total_rows = sum(
            a.get('row_count', 0) for a in analyses.values()
        )
        total_issues = sum(
            len(a.get('issues', [])) for a in analyses.values()
        )

        self.main_window.set_page_info(
            "Preprocesado",
            f"{total_files} archivos procesados, {total_rows} filas, {total_issues} incidencias"
        )

        self.status_label.setText(
            f"Preprocesado completado. {total_files} archivos procesados."
        )

        self.summary_text.setHtml(
            f"<b>Resumen:</b><br>"
            f"\u2022 {total_files} archivos procesados<br>"
            f"\u2022 {total_rows} filas totales<br>"
            f"\u2022 {total_issues} problemas detectados<br>"
        )

        self.main_window.dataframes = self.dataframes
        self.main_window.analyses = self.analyses
        self.main_window.preprocessing_ready = True

        self.main_window.set_next_enabled(True)
        self.preprocessing_done.emit()
