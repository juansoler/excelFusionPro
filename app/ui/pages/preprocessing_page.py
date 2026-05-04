import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTreeWidget, QTreeWidgetItem, QProgressBar, QHeaderView,
    QTextEdit, QApplication
)
from PySide6.QtCore import Qt, Signal

from app.core.excel_reader import ExcelReader
from app.core.schema_analyzer import SchemaAnalyzer
from app.core.column_normalizer import ColumnNormalizer
from app.core.type_detector import TypeDetector


class PreprocessingPage(QWidget):
    """Page 4: Preprocessing and initial analysis."""

    preprocessing_done = Signal()

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.reader = ExcelReader()
        self.analyzer = SchemaAnalyzer()
        self.normalizer = ColumnNormalizer()
        self.type_detector = TypeDetector()
        self.dataframes = {}
        self.analyses = {}
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Preprocesado",
            "Analizando estructura de cada archivo..."
        )
        self._run_preprocessing()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        self.progress_bar = QProgressBar()
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("Preparando...")
        self.status_label.setStyleSheet("color: #7f8c8d; font-size: 13px;")
        layout.addWidget(self.status_label)

        self.results_tree = QTreeWidget()
        self.results_tree.setHeaderLabels([
            "Archivo", "Hoja", "Estado", "Filas", "Columnas", "Problemas"
        ])
        self.results_tree.setAlternatingRowColors(True)
        self.results_tree.header().setStretchLastSection(True)
        layout.addWidget(self.results_tree, 1)

        self.summary_text = QTextEdit()
        self.summary_text.setReadOnly(True)
        self.summary_text.setMaximumHeight(120)
        self.summary_text.setStyleSheet(
            "background-color: #f8f9fa; border-radius: 4px;"
        )
        layout.addWidget(self.summary_text)

    def _run_preprocessing(self):
        self.results_tree.clear()
        self.dataframes.clear()
        self.analyses.clear()

        selections = getattr(self.main_window, 'sheet_selections', {})
        header_results = getattr(self.main_window, 'header_results', {})

        if not selections:
            self.status_label.setText("No hay archivos seleccionados.")
            return

        total = len(selections)
        self.progress_bar.setMaximum(total)
        total_issues = 0
        total_rows = 0

        for i, (file_path, (sheet_name, sheet_info)) in enumerate(
            selections.items()
        ):
            self.status_label.setText(
                f"Procesando: {os.path.basename(file_path)}..."
            )
            self.progress_bar.setValue(i)
            QApplication.processEvents()

            try:
                header_row = 0
                if file_path in header_results:
                    hr = header_results[file_path]
                    header_row = hr.get('manual_row', hr.get('suggested_row', 0))

                df = self.reader.read_sheet(
                    file_path, sheet_name, header_row=header_row
                )
                self.dataframes[(file_path, sheet_name)] = df

                analysis = self.analyzer.analyze_sheet(
                    df, os.path.basename(file_path), sheet_name
                )
                self.analyses[(file_path, sheet_name)] = analysis

                file_item = QTreeWidgetItem(self.results_tree)
                file_item.setText(0, os.path.basename(file_path))
                file_item.setText(1, sheet_name)

                issues = analysis.get('issues', [])
                status = "\u2705 OK" if not issues else "\u26A0 Advertencia"
                file_item.setText(2, status)
                file_item.setText(3, str(analysis.get('row_count', 0)))
                file_item.setText(4, str(analysis.get('col_count', 0)))
                file_item.setText(5, str(len(issues)))

                if issues:
                    for issue in issues[:5]:
                        issue_item = QTreeWidgetItem(file_item)
                        issue_item.setText(0, f"  {issue.message}")

                total_issues += len(issues)
                total_rows += analysis.get('row_count', 0)

            except Exception as e:
                file_item = QTreeWidgetItem(self.results_tree)
                file_item.setText(0, os.path.basename(file_path))
                file_item.setText(1, sheet_name)
                file_item.setText(2, "\u274C Error")
                file_item.setText(5, str(e))

        self.progress_bar.setValue(total)
        self.status_label.setText(
            f"Preprocesado completado. {total} archivos procesados."
        )

        self.summary_text.setHtml(
            f"<b>Resumen:</b><br>"
            f"• {total} archivos procesados<br>"
            f"• {total_rows} filas totales<br>"
            f"• {total_issues} problemas detectados<br>"
        )

        self.main_window.dataframes = self.dataframes
        self.main_window.analyses = self.analyses

        self.preprocessing_done.emit()
