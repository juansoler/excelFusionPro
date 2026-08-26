"""
Background worker for running validations without blocking the UI.
"""
from PySide6.QtCore import QObject, Signal
import pandas as pd

from app.core.validation_engine import ValidationEngine
from app.models.column_model import ColumnInfo
from app.models.issue_model import IssueInfo


class ValidationWorker(QObject):
    """Runs data validation in a background thread."""

    progress = Signal(int, int)     # (current_file, total_files)
    status = Signal(str)            # status message
    finished = Signal(object)         # list[IssueInfo] — all errors found
    error_occurred = Signal(str)    # error message

    def __init__(self, dataframes_info: list[tuple], parent=None):
        """
        dataframes_info: list of tuples (file_path, sheet_name, df, columns)
        where:
          - file_path: str
          - sheet_name: str
          - df: pd.DataFrame
          - columns: list[ColumnInfo]
        """
        super().__init__(parent)
        self._dataframes_info = dataframes_info
        self._cancelled = False
        self._validator = ValidationEngine()

    def run(self):
        """Entry point called by QThread. Runs all validations."""
        all_errors = []
        total = len(self._dataframes_info)

        for i, (file_path, sheet_name, df, columns) in enumerate(self._dataframes_info):
            if self._cancelled:
                break

            import os
            file_name = os.path.basename(file_path)
            self.status.emit(f"Validando {file_name} / {sheet_name}...")
            self.progress.emit(i + 1, total)

            try:
                errors, _summary = self._validator.validate_dataframe_auto(df, columns)

                for err in errors:
                    if not err.file:
                        err.file = file_name
                    if not err.sheet:
                        err.sheet = sheet_name

                all_errors.extend(errors)

            except Exception as e:
                self.error_occurred.emit(
                    f"Error validando {file_name}: {e}"
                )

        if not self._cancelled:
            self.status.emit(f"Validacion completada: {len(all_errors)} incidencias encontradas")
            self.progress.emit(total, total)

        self.finished.emit(all_errors)

    def cancel(self):
        """Request cancellation of the validation run."""
        self._cancelled = True
