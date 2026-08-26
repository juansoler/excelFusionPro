import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QTabWidget, QProgressBar
)
from PySide6.QtCore import Qt, QTimer, QThread

from app.core.compatibility_worker import CompatibilityWorker


class CompatibilityReportPage(QWidget):
    """Page 5: Compatibility report with traffic lights."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.compatibility_result = None
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_for_data)
        self._poll_count = 0
        self._thread = None
        self._worker = None
        self._setup_ui()

    def on_activate(self):
        self._run_or_wait()

    def _run_or_wait(self):
        """Check if data is available; if not, start polling."""
        analyses = getattr(self.main_window, 'analyses', None)
        ready = getattr(self.main_window, 'preprocessing_ready', False)

        if analyses:
            # Data is ready
            self._stop_waiting()
            self.main_window.set_page_info(
                "Informe de compatibilidad",
                "An\u00e1lisis de compatibilidad entre archivos"
            )
            self.main_window.set_next_enabled(False)
            self._run_compatibility_check()
        elif ready:
            # Preprocessing finished but data is empty → error
            self._stop_waiting()
            self.main_window.set_page_info(
                "Informe de compatibilidad",
                "Error en el preprocesado"
            )
            self.waiting_label.setText(
                "\u274C  El preprocesado termin\u00f3 pero no hay datos.\n"
                "Vuelva al paso 2 y seleccione las hojas."
            )
            self.waiting_label.setStyleSheet(
                "color: #e74c3c; font-size: 14px; padding: 20px;"
            )
            self.waiting_label.setVisible(True)
            self.progress_bar.setVisible(False)
            self.main_window.set_next_enabled(False)
        else:
            # Still waiting — start polling
            self._show_waiting()
            self._poll_count = 0
            self._poll_timer.start(500)

    def _poll_for_data(self):
        """Periodically check if data arrived."""
        self._poll_count += 1
        analyses = getattr(self.main_window, 'analyses', None)
        ready = getattr(self.main_window, 'preprocessing_ready', False)

        if analyses:
            self._poll_timer.stop()
            self._stop_waiting()
            self.main_window.set_page_info(
                "Informe de compatibilidad",
                "An\u00e1lisis de compatibilidad entre archivos"
            )
            self.main_window.set_next_enabled(False)
            self._run_compatibility_check()
        elif ready and self._poll_count > 2:
            self._poll_timer.stop()
            self._stop_waiting()
            self.waiting_label.setText(
                "\u274C  No se pudieron procesar los archivos.\n"
                "Vuelva al paso 2 y verifique la selecci\u00f3n de hojas."
            )
            self.waiting_label.setStyleSheet(
                "color: #e74c3c; font-size: 14px; padding: 20px;"
            )
            self.waiting_label.setVisible(True)
            self.progress_bar.setVisible(False)
        elif self._poll_count > 60:
            # Timeout after 30 seconds
            self._poll_timer.stop()
            self._stop_waiting()
            self.waiting_label.setText(
                "\u23F0  Tiempo de espera agotado.\n"
                "Vuelva al paso 4 y verifique el preprocesado."
            )
            self.waiting_label.setStyleSheet(
                "color: #f39c12; font-size: 14px; padding: 20px;"
            )
            self.waiting_label.setVisible(True)
            self.progress_bar.setVisible(False)

    def _show_waiting(self):
        self.main_window.set_page_info(
            "Informe de compatibilidad",
            "Esperando a que termine el preprocesado..."
        )
        self.waiting_label.setText(
            "\u23F3  Esperando a que termine el preprocesado de archivos..."
        )
        self.waiting_label.setStyleSheet(
            "color: #7f8c8d; font-size: 14px; padding: 20px;"
        )
        self.waiting_label.setVisible(True)
        self.progress_bar.setVisible(True)
        self.main_window.set_next_enabled(False)

    def _stop_waiting(self):
        self._poll_timer.stop()
        self.waiting_label.setVisible(False)
        self.progress_bar.setVisible(False)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        # Waiting indicator
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximum(0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.waiting_label = QLabel("")
        self.waiting_label.setStyleSheet(
            "color: #7f8c8d; font-size: 14px; padding: 20px;"
        )
        self.waiting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.waiting_label.setVisible(False)
        layout.addWidget(self.waiting_label)

        # Traffic lights
        lights_layout = QHBoxLayout()

        self.green_card = self._make_traffic_card(
            "\U0001F7E2", "Fusionables", "#27ae60"
        )
        self.yellow_card = self._make_traffic_card(
            "\U0001F7E1", "Con advertencias", "#f39c12"
        )
        self.red_card = self._make_traffic_card(
            "\U0001F534", "Bloqueantes", "#e74c3c"
        )

        lights_layout.addWidget(self.green_card)
        lights_layout.addWidget(self.yellow_card)
        lights_layout.addWidget(self.red_card)
        layout.addLayout(lights_layout)

        # Overall status
        self.overall_status = QLabel("")
        self.overall_status.setStyleSheet(
            "font-size: 16px; font-weight: bold; padding: 10px;"
        )
        self.overall_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.overall_status)

        # Detailed report tabs
        self.report_tabs = QTabWidget()

        self.common_cols_table = QTableWidget()
        self.common_cols_table.setColumnCount(3)
        self.common_cols_table.setHorizontalHeaderLabels([
            "Columna", "Tipo", "Presente en"
        ])
        self.common_cols_table.horizontalHeader().setStretchLastSection(True)
        self.common_cols_table.setAlternatingRowColors(True)
        self.report_tabs.addTab(self.common_cols_table, "Columnas comunes")

        self.per_file_table = QTableWidget()
        self.per_file_table.setColumnCount(5)
        self.per_file_table.setHorizontalHeaderLabels([
            "Archivo", "Estado", "Columnas", "Coincidencias", "Extras"
        ])
        self.per_file_table.horizontalHeader().setStretchLastSection(True)
        self.per_file_table.setAlternatingRowColors(True)
        self.report_tabs.addTab(self.per_file_table, "Por archivo")

        layout.addWidget(self.report_tabs, 1)

    def _make_traffic_card(self, icon, label, color) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel(icon)
        icon_label.setStyleSheet("font-size: 32px;")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(icon_label)

        count_label = QLabel("0")
        count_label.setStyleSheet(
            f"font-size: 28px; font-weight: bold; color: {color};"
        )
        count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(count_label)

        text_label = QLabel(label)
        text_label.setStyleSheet("font-size: 14px; color: #7f8c8d;")
        text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(text_label)

        card.count_label = count_label
        return card

    def _run_compatibility_check(self):
        analyses = getattr(self.main_window, 'analyses', {})
        if not analyses:
            return

        self._cleanup_thread()

        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(0)
        self.waiting_label.setVisible(True)
        self.waiting_label.setText(
            "\u23F3  Calculando compatibilidad entre archivos..."
        )
        self.waiting_label.setStyleSheet(
            "color: #7f8c8d; font-size: 14px; padding: 20px;"
        )

        self._thread = QThread()
        self._worker = CompatibilityWorker(analyses)
        self._worker.moveToThread(self._thread)

        self._worker.finished.connect(self._on_check_finished)
        self._worker.error_occurred.connect(self._on_check_error)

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

    def _on_check_finished(self, mappings, report, all_columns):
        self.progress_bar.setVisible(False)
        self._stop_waiting()
        self.waiting_label.setText("")

        self.compatibility_result = report

        self._update_traffic_lights(report)
        self._update_tables(report, all_columns, mappings)

        self.main_window.column_mappings = mappings
        self.main_window.compatibility_result = report
        self.main_window.set_next_enabled(True)

    def _on_check_error(self, error_msg):
        self.progress_bar.setVisible(False)
        self._stop_waiting()
        self.waiting_label.setText(
            f"\u274C  Error calculando compatibilidad:\n{error_msg}"
        )
        self.waiting_label.setStyleSheet(
            "color: #e74c3c; font-size: 14px; padding: 20px;"
        )
        self.main_window.set_next_enabled(False)

    def _update_traffic_lights(self, report):
        files_ready = len(report.get('files_ready', []))
        files_warning = len(report.get('files_with_warnings', []))
        files_blocked = len(report.get('files_blocked', []))

        self.green_card.count_label.setText(str(files_ready))
        self.yellow_card.count_label.setText(str(files_warning))
        self.red_card.count_label.setText(str(files_blocked))

        if files_blocked > 0:
            self.overall_status.setText(
                f"\u26A0 Hay {files_blocked} archivo(s) con problemas bloqueantes"
            )
            self.overall_status.setStyleSheet(
                "font-size: 16px; font-weight: bold; padding: 10px; color: #e74c3c;"
            )
        elif files_warning > 0:
            self.overall_status.setText(
                f"\u2139 Todos los archivos son procesables "
                f"({files_warning} con advertencias)"
            )
            self.overall_status.setStyleSheet(
                "font-size: 16px; font-weight: bold; padding: 10px; color: #f39c12;"
            )
        else:
            self.overall_status.setText(
                "\u2705 Todos los archivos son compatibles"
            )
            self.overall_status.setStyleSheet(
                "font-size: 16px; font-weight: bold; padding: 10px; color: #27ae60;"
            )

    def _update_tables(self, report, all_columns, mappings):
        self.common_cols_table.setRowCount(0)
        common = report.get('common_columns', [])
        for col in common:
            row = self.common_cols_table.rowCount()
            self.common_cols_table.insertRow(row)
            self.common_cols_table.setItem(row, 0, QTableWidgetItem(col))
            count = sum(
                1 for cols in all_columns.values()
                if any(
                    c.normalized_name == col
                    for c in (cols if isinstance(cols, list) else [])
                )
            )
            self.common_cols_table.setItem(
                row, 2, QTableWidgetItem(f"{count} archivos")
            )

        self.per_file_table.setRowCount(0)
        for file_name, cols in all_columns.items():
            row = self.per_file_table.rowCount()
            self.per_file_table.insertRow(row)
            self.per_file_table.setItem(row, 0, QTableWidgetItem(file_name))
            self.per_file_table.setItem(
                row, 2, QTableWidgetItem(str(len(cols)))
            )
