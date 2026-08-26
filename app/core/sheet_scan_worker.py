"""
Background worker for scanning workbook sheets without blocking the UI.
"""
from PySide6.QtCore import QObject, Signal

from app.core.excel_reader import ExcelReader


class SheetScanWorker(QObject):
    """Reads sheet info for each file in a background thread."""

    progress = Signal(int, int)     # (current, total)
    file_scanned = Signal(object, object)  # (file_info, sheets)
    file_error = Signal(object, str)       # (file_info, error_msg)
    finished = Signal()

    def __init__(self, valid_files: list, parent=None):
        super().__init__(parent)
        self._valid_files = valid_files
        self._cancelled = False
        self._reader = ExcelReader()

    def run(self):
        total = len(self._valid_files)

        for i, file_info in enumerate(self._valid_files):
            if self._cancelled:
                break

            self.progress.emit(i + 1, total)

            try:
                sheets = self._reader.get_sheets(file_info.path)
                self.file_scanned.emit(file_info, sheets)
            except Exception as e:
                self.file_error.emit(file_info, str(e))

        self.finished.emit()

    def cancel(self):
        self._cancelled = True