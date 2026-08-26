"""
Background worker for preprocessing Excel files without blocking the UI.
"""
import os
from PySide6.QtCore import QObject, Signal
import pandas as pd

from app.core.excel_reader import ExcelReader
from app.core.schema_analyzer import SchemaAnalyzer
from app.core.column_normalizer import ColumnNormalizer
from app.core.type_detector import TypeDetector


class PreprocessingWorker(QObject):
    """Runs preprocessing (read + analyze) in a background thread."""

    progress = Signal(int, int)     # (current, total)
    status = Signal(str)
    file_result = Signal(str, object)  # (file_name, analysis_dict)
    finished = Signal(object, object)       # (dataframes_dict, analyses_dict)
    error_occurred = Signal(str, str)   # (file_name, error_msg)

    def __init__(self, file_selections: list[tuple], header_results: dict, parent=None):
        """
        file_selections: list of (file_path, sheet_name)
        header_results: dict mapping file_path -> dict with header info
        """
        super().__init__(parent)
        self._file_selections = file_selections
        self._header_results = header_results
        self._cancelled = False
        self._reader = ExcelReader()
        self._analyzer = SchemaAnalyzer()
        self._normalizer = ColumnNormalizer()
        self._type_detector = TypeDetector()

    def run(self):
        all_dataframes = {}
        all_analyses = {}
        total = len(self._file_selections)

        for i, (file_path, sheet_name) in enumerate(self._file_selections):
            if self._cancelled:
                break

            file_name = os.path.basename(file_path)
            self.status.emit(f"Procesando {file_name}...")
            self.progress.emit(i + 1, total)

            try:
                # Determine header row
                header_row = 0
                if file_path in self._header_results:
                    hr = self._header_results[file_path]
                    header_row = hr.get('manual_row', hr.get('suggested_row', 0))

                # Read data
                df = self._reader.read_sheet(file_path, sheet_name, header_row=header_row)
                all_dataframes[(file_path, sheet_name)] = df

                # Analyze
                analysis = self._analyzer.analyze_sheet(df, file_name, sheet_name)
                all_analyses[(file_path, sheet_name)] = analysis

                self.file_result.emit(file_name, analysis)

            except Exception as e:
                self.error_occurred.emit(file_name, str(e))

        if not self._cancelled:
            self.progress.emit(total, total)
            self.status.emit(f"Preprocesado completado: {total} archivos")

        self.finished.emit(all_dataframes, all_analyses)

    def cancel(self):
        self._cancelled = True
