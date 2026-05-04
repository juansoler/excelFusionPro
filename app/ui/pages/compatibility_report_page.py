import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QTabWidget,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from app.core.column_normalizer import ColumnNormalizer
from app.core.column_matcher import ColumnMatcher
from app.core.schema_analyzer import SchemaAnalyzer


class CompatibilityReportPage(QWidget):
    """Page 5: Compatibility report with traffic light system."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.normalizer = ColumnNormalizer()
        self.matcher = ColumnMatcher(self.normalizer)
        self.analyzer = SchemaAnalyzer()
        self.compatibility_result = None
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Informe de compatibilidad",
            "Análisis de compatibilidad entre archivos"
        )
        self._run_compatibility_check()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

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

        self.overall_status = QLabel("")
        self.overall_status.setStyleSheet(
            "font-size: 16px; font-weight: bold; padding: 10px;"
        )
        self.overall_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.overall_status)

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

        all_columns = {}
        for (file_path, sheet_name), analysis in analyses.items():
            file_name = os.path.basename(file_path)
            cols = analysis.get('columns', [])
            if file_name not in all_columns:
                all_columns[file_name] = cols
            else:
                all_columns[file_name].extend(cols)

        mappings = self.matcher.match_all_to_all(all_columns)
        report = self.analyzer.generate_compatibility_report(
            analyses, self.matcher
        )
        self.compatibility_result = report

        self._update_traffic_lights(report)
        self._update_tables(report, all_columns, mappings)

        self.main_window.column_mappings = mappings
        self.main_window.compatibility_result = report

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
                "font-size: 16px; font-weight: bold; padding: 10px;"
                " color: #e74c3c;"
            )
        elif files_warning > 0:
            self.overall_status.setText(
                f"\u2139 Todos los archivos son procesables "
                f"({files_warning} con advertencias)"
            )
            self.overall_status.setStyleSheet(
                "font-size: 16px; font-weight: bold; padding: 10px;"
                " color: #f39c12;"
            )
        else:
            self.overall_status.setText(
                "\u2705 Todos los archivos son compatibles"
            )
            self.overall_status.setStyleSheet(
                "font-size: 16px; font-weight: bold; padding: 10px;"
                " color: #27ae60;"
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
                if any(c.normalized_name == col for c in cols)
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
