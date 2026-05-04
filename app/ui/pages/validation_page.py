import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QGroupBox, QCheckBox, QSplitter, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont

from app.core.validation_engine import ValidationEngine
from app.core.type_detector import TypeDetector


class ValidationPage(QWidget):
    """Page 7: Data validation results."""

    validation_complete = Signal()

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.validator = ValidationEngine()
        self.validation_errors = []
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Validaciones",
            "Revise los errores de validación detectados"
        )
        self._run_validations()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(10)

        # Summary bar
        summary_layout = QHBoxLayout()

        self.error_count_label = QLabel("\u274C 0 errores")
        self.error_count_label.setStyleSheet("color: #e74c3c; font-weight: bold; font-size: 14px;")
        summary_layout.addWidget(self.error_count_label)

        self.warning_count_label = QLabel("\u26A0 0 advertencias")
        self.warning_count_label.setStyleSheet("color: #f39c12; font-weight: bold; font-size: 14px;")
        summary_layout.addWidget(self.warning_count_label)

        self.info_count_label = QLabel("\u2139 0 avisos")
        self.info_count_label.setStyleSheet("color: #3498db; font-weight: bold; font-size: 14px;")
        summary_layout.addWidget(self.info_count_label)

        summary_layout.addStretch()

        # Filter
        summary_layout.addWidget(QLabel("Filtrar:"))
        self.filter_combo = QComboBox()
        self.filter_combo.addItems([
            "Todos", "Errores", "Advertencias", "Info",
            "NIF/CIF", "Email", "Teléfono", "Fechas", "Duplicados"
        ])
        self.filter_combo.currentTextChanged.connect(self._filter_errors)
        summary_layout.addWidget(self.filter_combo)

        layout.addLayout(summary_layout)

        # Errors table
        self.errors_table = QTableWidget()
        self.errors_table.setColumnCount(7)
        self.errors_table.setHorizontalHeaderLabels([
            "Tipo", "Severidad", "Archivo", "Columna", "Fila", "Valor", "Mensaje"
        ])
        self.errors_table.setAlternatingRowColors(True)
        self.errors_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.errors_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.errors_table.horizontalHeader().setStretchLastSection(True)
        self.errors_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.errors_table.setColumnWidth(0, 100)
        self.errors_table.setColumnWidth(1, 80)
        self.errors_table.setColumnWidth(2, 140)
        self.errors_table.setColumnWidth(3, 120)
        self.errors_table.setColumnWidth(4, 60)
        self.errors_table.setColumnWidth(5, 140)

        layout.addWidget(self.errors_table, 1)

        # Actions bar
        actions_layout = QHBoxLayout()

        self.accept_all_btn = QPushButton("\u2705 Aceptar todos")
        self.accept_all_btn.setObjectName("primaryBtn")
        self.accept_all_btn.clicked.connect(lambda: self._handle_all("accept"))
        actions_layout.addWidget(self.accept_all_btn)

        self.exclude_all_btn = QPushButton("\u274C Excluir filas")
        self.exclude_all_btn.setObjectName("dangerBtn")
        self.exclude_all_btn.clicked.connect(lambda: self._handle_all("exclude"))
        actions_layout.addWidget(self.exclude_all_btn)

        self.ignore_all_btn = QPushButton("\u23F8 Ignorar")
        self.ignore_all_btn.setObjectName("secondaryBtn")
        self.ignore_all_btn.clicked.connect(lambda: self._handle_all("ignore"))
        actions_layout.addWidget(self.ignore_all_btn)

        actions_layout.addStretch()
        layout.addLayout(actions_layout)

    def _run_validations(self):
        self.errors_table.setRowCount(0)
        self.validation_errors = []

        dataframes = getattr(self.main_window, 'dataframes', {})
        analyses = getattr(self.main_window, 'analyses', {})

        if not dataframes:
            return

        for (file_path, sheet_name), df in dataframes.items():
            file_name = os.path.basename(file_path)

            analysis = analyses.get((file_path, sheet_name), {})
            columns = analysis.get('columns', [])

            errors, summary = self.validator.validate_dataframe_auto(df, columns)

            for err in errors:
                if not err.file:
                    err.file = file_name
                if not err.sheet:
                    err.sheet = sheet_name

            self.validation_errors.extend(errors)

        self._display_errors()
        self.main_window.validation_errors = self.validation_errors

    def _display_errors(self):
        self.errors_table.setRowCount(0)

        error_count = sum(1 for e in self.validation_errors if e.severity == "error")
        warning_count = sum(1 for e in self.validation_errors if e.severity == "warning")
        info_count = sum(1 for e in self.validation_errors if e.severity == "info")

        self.error_count_label.setText(f"\u274C {error_count} errores")
        self.warning_count_label.setText(f"\u26A0 {warning_count} advertencias")
        self.info_count_label.setText(f"\u2139 {info_count} avisos")

        for err in self.validation_errors:
            row = self.errors_table.rowCount()
            self.errors_table.insertRow(row)

            self.errors_table.setItem(row, 0, QTableWidgetItem(err.issue_type))

            severity_item = QTableWidgetItem(err.severity.upper())
            color_map = {"error": "#e74c3c", "warning": "#f39c12", "info": "#3498db"}
            color = color_map.get(err.severity, "#7f8c8d")
            severity_item.setForeground(QColor(color))
            severity_item.setFont(QFont("", -1, QFont.Weight.Bold))
            self.errors_table.setItem(row, 1, severity_item)

            self.errors_table.setItem(row, 2, QTableWidgetItem(err.file))
            self.errors_table.setItem(row, 3, QTableWidgetItem(err.column or ""))
            self.errors_table.setItem(row, 4, QTableWidgetItem(str(err.row) if err.row is not None else ""))
            self.errors_table.setItem(row, 5, QTableWidgetItem(""))
            self.errors_table.setItem(row, 6, QTableWidgetItem(err.message))

    def _filter_errors(self, filter_text):
        for row in range(self.errors_table.rowCount()):
            show = True
            severity_item = self.errors_table.item(row, 1)
            if not severity_item:
                self.errors_table.setRowHidden(row, not show)
                continue

            if filter_text == "Errores":
                show = severity_item.text() == "ERROR"
            elif filter_text == "Advertencias":
                show = severity_item.text() == "WARNING"
            elif filter_text == "Info":
                show = severity_item.text() == "INFO"
            elif filter_text != "Todos":
                type_item = self.errors_table.item(row, 0)
                show = type_item is not None and filter_text.lower() in type_item.text().lower()

            self.errors_table.setRowHidden(row, not show)

    def _handle_all(self, action):
        for err in self.validation_errors:
            err.resolved = (action == "accept")
            err.resolution = action

        self._display_errors()
        self.main_window.validation_errors = self.validation_errors
