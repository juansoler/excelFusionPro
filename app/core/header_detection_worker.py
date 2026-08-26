"""
Background worker for detecting header rows without blocking the UI.
"""
import os
from PySide6.QtCore import QObject, Signal

from app.core.excel_reader import ExcelReader
from app.core.header_detector import HeaderDetector


class HeaderDetectionWorker(QObject):
    """Runs header detection for all files in a background thread."""

    progress = Signal(int, int)     # (current, total)
    status = Signal(str)            # status message
    file_result = Signal(str, dict)  # (file_path, header_result_dict)
    file_error = Signal(str, str)   # (file_path, error_msg)
    finished = Signal(dict)         # header_results dict

    def __init__(self, selections: dict, parent=None):
        """
        selections: dict mapping file_path -> (sheet_name, sheet_info)
        """
        super().__init__(parent)
        self._selections = selections
        self._cancelled = False
        self._reader = ExcelReader()
        self._detector = HeaderDetector()

    def run(self):
        results = {}
        total = len(self._selections)

        for i, (file_path, (sheet_name, _sheet_info)) in enumerate(self._selections.items()):
            if self._cancelled:
                break

            file_name = os.path.basename(file_path)
            self.status.emit(f"Analizando cabeceras de {file_name}...")
            self.progress.emit(i + 1, total)

            try:
                raw_data = self._reader.read_raw_data(file_path, sheet_name)
                best_row, confidence, _ = self._detector.detect_header_row(raw_data)
                result = self._detector.suggest_header_row(file_path, sheet_name, self._reader)

                entry = {
                    'suggested_row': best_row,
                    'confidence': confidence,
                    'preview_headers': result.get('preview_headers', []),
                    'preview_data': result.get('preview_data', []),
                    'sheet_name': sheet_name,
                }
                results[file_path] = entry
                self.file_result.emit(file_path, entry)

            except Exception as e:
                results[file_path] = {
                    'error': str(e),
                    'sheet_name': sheet_name,
                }
                self.file_error.emit(file_path, str(e))

        self.finished.emit(results)

    def cancel(self):
        self._cancelled = True