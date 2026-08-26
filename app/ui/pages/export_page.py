import os
import pandas as pd

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QComboBox, QCheckBox, QGroupBox, QRadioButton,
    QButtonGroup, QFileDialog, QProgressBar, QFrame, QTextEdit,
    QApplication
)
from PySide6.QtCore import Qt, Signal, QThread

from app.core.merge_engine import MergeEngine
from app.core.export_worker import ExportWorker
from app.models.export_model import ExportConfig


class ExportPage(QWidget):
    """Page 8: Export configuration and execution."""

    export_complete = Signal(str)

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.engine = MergeEngine()
        self.export_config = ExportConfig(
            output_path="",
            format="xlsx",
            merge_mode="complete",
            add_audit_columns=True,
            include_report=True,
            save_profile=False
        )
        self._thread = None
        self._worker = None
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Exportar",
            "Configure la salida y genere el archivo fusionado"
        )

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(12)

        # Output path
        path_group = QGroupBox("Archivo de salida")
        path_layout = QHBoxLayout(path_group)

        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Seleccione la ruta de destino...")
        self.path_input.textChanged.connect(
            lambda t: setattr(self.export_config, 'output_path', t)
        )
        path_layout.addWidget(self.path_input)

        browse_btn = QPushButton("\U0001F4C2  Examinar")
        browse_btn.setObjectName("secondaryBtn")
        browse_btn.clicked.connect(self._browse_output)
        path_layout.addWidget(browse_btn)

        layout.addWidget(path_group)

        # Format and mode
        settings_layout = QHBoxLayout()

        # Format group
        format_group = QGroupBox("Formato")
        format_layout = QVBoxLayout(format_group)

        self.xlsx_radio = QRadioButton("Excel (.xlsx)")
        self.xlsx_radio.setChecked(True)
        self.csv_radio = QRadioButton("CSV (.csv)")

        self.format_group = QButtonGroup()
        self.format_group.addButton(self.xlsx_radio, 1)
        self.format_group.addButton(self.csv_radio, 2)
        self.format_group.buttonClicked.connect(self._on_format_changed)

        format_layout.addWidget(self.xlsx_radio)
        format_layout.addWidget(self.csv_radio)
        settings_layout.addWidget(format_group)

        # Merge mode group
        mode_group = QGroupBox("Modo de fusión")
        mode_layout = QVBoxLayout(mode_group)

        self.mode_complete = QRadioButton("Completa (todas las columnas)")
        self.mode_complete.setChecked(True)
        self.mode_conservative = QRadioButton("Conservadora (solo comunes)")
        self.mode_vertical = QRadioButton("Vertical (apilar)")

        self.mode_group = QButtonGroup()
        self.mode_group.addButton(self.mode_complete, 1)
        self.mode_group.addButton(self.mode_conservative, 2)
        self.mode_group.addButton(self.mode_vertical, 3)
        self.mode_group.buttonClicked.connect(self._on_mode_changed)

        mode_layout.addWidget(self.mode_complete)
        mode_layout.addWidget(self.mode_conservative)
        mode_layout.addWidget(self.mode_vertical)
        settings_layout.addWidget(mode_group)

        layout.addLayout(settings_layout)

        # Options
        options_group = QGroupBox("Opciones")
        options_layout = QVBoxLayout(options_group)

        self.audit_check = QCheckBox("Incluir columnas de auditoría")
        self.audit_check.setChecked(True)
        self.audit_check.toggled.connect(
            lambda v: setattr(self.export_config, 'add_audit_columns', v)
        )
        options_layout.addWidget(self.audit_check)

        self.report_check = QCheckBox("Generar informe de fusión")
        self.report_check.setChecked(True)
        self.report_check.toggled.connect(
            lambda v: setattr(self.export_config, 'include_report', v)
        )
        options_layout.addWidget(self.report_check)

        self.profile_check = QCheckBox("Guardar perfil de columnas")
        self.profile_check.toggled.connect(
            lambda v: setattr(self.export_config, 'save_profile', v)
        )
        options_layout.addWidget(self.profile_check)

        layout.addWidget(options_group)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_text = QTextEdit()
        self.status_text.setReadOnly(True)
        self.status_text.setMaximumHeight(100)
        self.status_text.setVisible(False)
        self.status_text.setStyleSheet("background-color: #f8f9fa;")
        layout.addWidget(self.status_text)

        # Execute button
        layout.addStretch()

        self.export_btn = QPushButton("\U0001F680  Ejecutar fusión y exportar")
        self.export_btn.setObjectName("primaryBtn")
        self.export_btn.setMinimumHeight(44)
        self.export_btn.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.export_btn.clicked.connect(self._execute_export)
        layout.addWidget(self.export_btn)

        self.cancel_btn = QPushButton("\u274C  Cancelar")
        self.cancel_btn.setObjectName("dangerBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_export)
        layout.addWidget(self.cancel_btn)

        # Simulate button
        self.simulate_btn = QPushButton("\U0001F50D  Simular (100 primeras filas)")
        self.simulate_btn.setObjectName("secondaryBtn")
        self.simulate_btn.clicked.connect(self._simulate_merge)
        layout.addWidget(self.simulate_btn)

    def _browse_output(self):
        default_name = "fusion.xlsx"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Guardar archivo fusionado",
            default_name,
            "Excel (*.xlsx);;CSV (*.csv)"
        )
        if filepath:
            self.path_input.setText(filepath)
            self.export_config.output_path = filepath

    def _on_format_changed(self, button):
        self.export_config.format = "xlsx" if button == self.xlsx_radio else "csv"

    def _on_mode_changed(self, button):
        mode_map = {1: "complete", 2: "conservative", 3: "vertical"}
        self.export_config.merge_mode = mode_map.get(self.mode_group.id(button), "complete")

    def _build_dataframe_list(self):
        """Build df list in the same order as the sheet selections."""
        dataframes = getattr(self.main_window, 'dataframes', {})
        sheet_selections = getattr(self.main_window, 'sheet_selections', {})

        if not dataframes:
            return []

        ordered = []
        seen = set()
        # Preserve the order files were selected in the sheet selection step
        for file_path in sheet_selections.keys():
            for key in sorted(dataframes.keys()):
                if key[0] == file_path and key not in seen:
                    ordered.append(key)
                    seen.add(key)
                    break

        # Any remaining dataframes not present in sheet_selections
        for key in dataframes.keys():
            if key not in seen:
                ordered.append(key)
                seen.add(key)

        return [(key[0], key[1], dataframes[key]) for key in ordered]

    def _execute_export(self):
        if not self.export_config.output_path:
            self.status_text.setVisible(True)
            self.status_text.setPlainText("Seleccione una ruta de destino.")
            return

        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_text.setVisible(True)
        self.status_text.clear()
        self.export_btn.setEnabled(False)
        self.simulate_btn.setEnabled(False)

        dataframes = getattr(self.main_window, 'dataframes', {})
        mappings = getattr(self.main_window, 'column_mappings', [])

        if not dataframes:
            self.status_text.setPlainText("No hay datos para fusionar.")
            self.export_btn.setEnabled(True)
            self.simulate_btn.setEnabled(True)
            return

        df_info = self._build_dataframe_list()
        if not df_info:
            self.status_text.setPlainText("No hay datos para fusionar.")
            self.export_btn.setEnabled(True)
            self.simulate_btn.setEnabled(True)
            return

        self._cleanup_thread()

        self.cancel_btn.setVisible(True)
        self.status_text.append("Iniciando fusión...")
        QApplication.processEvents()

        self._thread = QThread()
        self._worker = ExportWorker(
            dataframes_info=df_info,
            mappings=mappings,
            mode=self.export_config.merge_mode,
            add_audit_columns=self.export_config.add_audit_columns,
            output_path=self.export_config.output_path,
            output_format=self.export_config.format,
        )
        self._worker.moveToThread(self._thread)

        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self._on_status)
        self._worker.finished.connect(self._on_export_finished)
        self._worker.error_occurred.connect(self._on_export_error)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

    def _cancel_export(self):
        if self._worker:
            self._worker.cancel()
            self.status_text.append("Cancelando...")
            self.cancel_btn.setEnabled(False)

    def _cleanup_thread(self):
        if self._thread and self._thread.isRunning():
            if self._worker:
                self._worker.cancel()
            self._thread.quit()
            self._thread.wait(2000)

    def _on_progress(self, value, total):
        self.progress_bar.setValue(value)
        QApplication.processEvents()

    def _on_status(self, msg):
        self.status_text.append(msg)
        QApplication.processEvents()

    def _on_export_finished(self, result, output_path, result_df):
        self.progress_bar.setValue(100)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)

        self.main_window.merge_result = result
        self.main_window.result_df = result_df
        self.main_window.output_path = output_path

        self.status_text.append(f"\u2705 Archivo exportado: {output_path}")
        self.export_complete.emit(output_path)

        self.export_btn.setEnabled(True)
        self.simulate_btn.setEnabled(True)

    def _on_export_error(self, error_msg):
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)
        self.status_text.append(f"\u274C Error: {error_msg}")
        self.export_btn.setEnabled(True)
        self.simulate_btn.setEnabled(True)

    def _simulate_merge(self):
        dataframes = getattr(self.main_window, 'dataframes', {})
        mappings = getattr(self.main_window, 'column_mappings', [])

        if not dataframes:
            return

        df_info = self._build_dataframe_list()
        df_list = [info[2] for info in df_info]
        for file_path, sheet_name, df in df_info:
            df.attrs["source_file"] = os.path.basename(file_path)
            df.attrs["source_sheet"] = sheet_name
        sample_df = self.engine.simulate_merge(df_list, mappings, self.export_config.merge_mode)

        from PySide6.QtWidgets import QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView
        dialog = QDialog(self)
        dialog.setWindowTitle("Simulación de fusión (100 primeras filas)")
        dialog.resize(900, 500)

        dlg_layout = QVBoxLayout(dialog)
        info = QLabel(f"Columnas: {len(sample_df.columns)} | Filas: {len(sample_df)}")
        info.setStyleSheet("font-weight: bold; padding: 5px;")
        dlg_layout.addWidget(info)

        table = QTableWidget()
        table.setColumnCount(len(sample_df.columns))
        table.setHorizontalHeaderLabels([str(c) for c in sample_df.columns])
        table.setRowCount(min(len(sample_df), 100))

        for r in range(min(len(sample_df), 100)):
            for c in range(len(sample_df.columns)):
                val = sample_df.iloc[r, c]
                table.setItem(r, c, QTableWidgetItem(str(val) if pd.notna(val) else ""))

        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        dlg_layout.addWidget(table)

        dialog.exec()
