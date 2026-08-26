"""
Background worker for merging and exporting Excel files without blocking the UI.
"""
import os
from PySide6.QtCore import QObject, Signal
import pandas as pd

from app.core.merge_engine import MergeEngine


class ExportWorker(QObject):
    """Runs merge + export in a background thread."""

    progress = Signal(int, int)     # (percent, total_steps)
    status = Signal(str)            # status message
    step_progress = Signal(int, int)  # (current, total) per-file progress
    finished = Signal(object, str, object)  # (MergeResult, output_path, result_df)
    error_occurred = Signal(str)

    def __init__(self, dataframes_info: list[tuple], mappings: list,
                 mode: str = "complete",
                 add_audit_columns: bool = True,
                 output_path: str = "",
                 output_format: str = "xlsx",
                 csv_sep: str = ";",
                 csv_encoding: str = "utf-8-sig",
                 parent=None):
        """
        dataframes_info: list of (file_path, sheet_name, df)
        mappings: list[ColumnMapping]
        """
        super().__init__(parent)
        self._dataframes_info = dataframes_info
        self._mappings = mappings
        self._mode = mode
        self._add_audit_columns = add_audit_columns
        self._output_path = output_path
        self._output_format = output_format
        self._csv_sep = csv_sep
        self._csv_encoding = csv_encoding
        self._cancelled = False
        self._engine = MergeEngine()

    def run(self):
        """Entry point called by QThread."""
        try:
            total = len(self._dataframes_info)
            self.status.emit("Preparando datos para la fusión...")
            self.progress.emit(5, 100)

            df_list = []
            for file_path, sheet_name, df in self._dataframes_info:
                df.attrs["source_file"] = os.path.basename(file_path)
                df.attrs["source_sheet"] = sheet_name
                df_list.append(df)

            self._engine._merge_start_time = __import__("time").time()

            # Merge phase
            self.status.emit("Fusionando archivos...")
            self.progress.emit(20, 100)

            mode = self._mode
            if mode == "complete":
                result_df = self._engine.merge_complete(
                    df_list, self._mappings,
                    add_audit_columns=self._add_audit_columns
                )
            elif mode == "conservative":
                result_df = self._engine.merge_conservative(
                    df_list, self._mappings,
                    add_audit_columns=self._add_audit_columns
                )
            else:
                result_df = self._engine.merge_vertical(
                    df_list, self._mappings,
                    add_audit_columns=self._add_audit_columns
                )

            if self._cancelled:
                self.status.emit("Operación cancelada.")
                return

            self.progress.emit(55, 100)
            self.status.emit(
                f"Fusión completada: {len(result_df)} filas, "
                f"{len(result_df.columns)} columnas"
            )

            # Export phase
            self.status.emit("Escribiendo archivo de salida...")
            self.progress.emit(70, 100)

            output_path = self._output_path
            if self._output_format == "csv":
                self._engine.export_to_csv(
                    result_df, output_path,
                    sep=self._csv_sep, encoding=self._csv_encoding
                )
            else:
                self._engine.export_to_excel(result_df, output_path)

            if self._cancelled:
                self.status.emit("Operación cancelada.")
                return

            self.progress.emit(100, 100)
            self.status.emit("Exportación completada.")

            stats = self._engine.get_merge_stats(result_df, df_list)
            stats.output_file = output_path
            self.finished.emit(stats, output_path, result_df)

        except Exception as e:
            import traceback
            self.error_occurred.emit(
                f"{e}\n{traceback.format_exc()}"
            )

    def cancel(self):
        """Request cancellation of the export run."""
        self._cancelled = True