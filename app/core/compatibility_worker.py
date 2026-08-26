"""
Background worker for computing column mappings and the compatibility
report without blocking the UI.
"""
from PySide6.QtCore import QObject, Signal

from app.core.column_normalizer import ColumnNormalizer
from app.core.column_matcher import ColumnMatcher
from app.core.schema_analyzer import SchemaAnalyzer


class CompatibilityWorker(QObject):
    """Computes column mappings + compatibility report in a background thread."""

    finished = Signal(object, object, object)  # (mappings, report, all_columns)
    error_occurred = Signal(str)

    def __init__(self, analyses: dict, parent=None):
        super().__init__(parent)
        self._analyses = analyses
        self._normalizer = ColumnNormalizer()
        self._matcher = ColumnMatcher(self._normalizer)
        self._analyzer = SchemaAnalyzer()

    def run(self):
        try:
            import os
            all_columns = {}
            for (file_path, sheet_name), analysis in self._analyses.items():
                file_name = os.path.basename(file_path)
                cols = analysis.get('columns', [])
                if file_name not in all_columns:
                    all_columns[file_name] = cols
                else:
                    all_columns[file_name].extend(cols)

            mappings = self._matcher.match_all_to_all(all_columns)
            report = self._analyzer.generate_compatibility_report(
                self._analyses, self._matcher
            )
            self.finished.emit(mappings, report, all_columns)
        except Exception as e:
            import traceback
            self.error_occurred.emit(f"{e}\n{traceback.format_exc()}")

    def cancel(self):
        pass