import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import openpyxl
import xlrd

from app.config.constants import (
    MAX_FILE_SIZE_MB,
    ISSUE_FILE_CORRUPT,
    ISSUE_FILE_EMPTY,
    ISSUE_FILE_NOT_COMPATIBLE,
    ISSUE_FILE_TOO_LARGE,
    ISSUE_DUPLICATE_ROWS,
    ISSUE_UNKNOWN,
    SUPPORTED_EXTENSIONS,
)
from app.config.settings import Settings
from app.models.file_model import ExcelFileInfo, FileStatus
from app.models.issue_model import IssueInfo
from app.utils.excel_utils import get_excel_engine, is_valid_excel_extension
from app.utils.files import get_file_hash, get_file_size_mb, is_file_readable


class FileScanner:
    def __init__(self, settings=None):
        self._settings = settings if settings is not None else Settings()
        self._max_file_size_mb = self._settings.get(
            "max_file_size_mb", MAX_FILE_SIZE_MB
        )

    def scan_file(self, filepath: str) -> ExcelFileInfo:
        path = str(filepath)
        filename = os.path.basename(path)
        extension = os.path.splitext(filename)[1].lower()

        info = ExcelFileInfo(
            path=path,
            filename=filename,
            extension=extension,
            size_bytes=0,
            status=FileStatus.PENDING,
        )

        if not os.path.exists(path):
            info.status = FileStatus.INVALID
            info.error_message = "File does not exist"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_NOT_COMPATIBLE,
                    severity="error",
                    file=filename,
                    message="File does not exist",
                    detail=f"The file '{filename}' was not found at the specified path.",
                    suggested_action="Verify the file path and try again.",
                )
            )
            return info

        if not is_valid_excel_extension(path):
            info.status = FileStatus.INVALID
            info.error_message = f"Unsupported extension: {extension}"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_NOT_COMPATIBLE,
                    severity="error",
                    file=filename,
                    message=f"Unsupported file extension '{extension}'",
                    detail=f"Only {', '.join(SUPPORTED_EXTENSIONS)} files are supported.",
                    suggested_action="Convert the file to a supported Excel format.",
                )
            )
            return info

        try:
            info.size_bytes = os.path.getsize(path)
        except OSError as exc:
            info.status = FileStatus.INVALID
            info.error_message = "Cannot access file"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_NOT_COMPATIBLE,
                    severity="error",
                    file=filename,
                    message="Cannot access file metadata",
                    detail=str(exc),
                    suggested_action="Check file permissions and try again.",
                )
            )
            return info

        size_mb = info.size_bytes / (1024 * 1024)
        if size_mb > self._max_file_size_mb:
            info.status = FileStatus.WARNING
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_TOO_LARGE,
                    severity="warning",
                    file=filename,
                    message=f"File size ({size_mb:.1f} MB) exceeds recommended limit ({self._max_file_size_mb} MB)",
                    detail="Large files may cause slow performance or memory issues.",
                    suggested_action="Consider splitting the file into smaller parts or reducing the data.",
                )
            )
        else:
            info.status = FileStatus.READ_OK

        if not is_file_readable(path):
            info.status = FileStatus.INVALID
            info.error_message = "File is not readable"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_NOT_COMPATIBLE,
                    severity="error",
                    file=filename,
                    message="File is not readable",
                    detail="The file cannot be opened for reading. Check permissions.",
                    suggested_action="Grant read permissions or move the file to an accessible location.",
                )
            )
            return info

        try:
            info.file_hash = get_file_hash(path)
        except OSError as exc:
            info.status = FileStatus.INVALID
            info.error_message = "Cannot compute file hash"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_UNKNOWN,
                    severity="error",
                    file=filename,
                    message="Cannot compute file hash",
                    detail=str(exc),
                    suggested_action="Check file integrity and permissions.",
                )
            )
            return info

        if size_mb == 0:
            info.status = FileStatus.INVALID
            info.error_message = "File is empty"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_EMPTY,
                    severity="error",
                    file=filename,
                    message="File is empty (0 bytes)",
                    detail="The file contains no data.",
                    suggested_action="Select a file that contains Excel data.",
                )
            )
            return info

        engine = get_excel_engine(path)
        try:
            if engine == "openpyxl":
                openpyxl.load_workbook(path, read_only=True, data_only=True, keep_vba=False)
            elif engine == "xlrd":
                xlrd.open_workbook(path, on_demand=True)
        except Exception as exc:
            info.status = FileStatus.INVALID
            info.error_message = "File is corrupt or unreadable"
            info.issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_CORRUPT,
                    severity="error",
                    file=filename,
                    message="File is corrupt or cannot be opened as a valid Excel workbook",
                    detail=str(exc),
                    suggested_action="Try opening the file in Excel and re-saving it, or obtain a non-corrupt copy.",
                )
            )
            return info

        info.read_at = datetime.now(timezone.utc)
        return info

    def scan_directory(self, directory: str) -> list[ExcelFileInfo]:
        results = []
        dir_path = Path(directory)
        if not dir_path.exists() or not dir_path.is_dir():
            return results
        for entry in sorted(dir_path.rglob("*")):
            if entry.is_file() and is_valid_excel_extension(str(entry)):
                file_info = self.scan_file(str(entry))
                results.append(file_info)
        return results

    def detect_duplicates(self, files: list[ExcelFileInfo]) -> list[ExcelFileInfo]:
        seen_hashes: dict[str, ExcelFileInfo] = {}
        filtered: list[ExcelFileInfo] = []

        for file_info in files:
            if file_info.file_hash is None or file_info.status == FileStatus.INVALID:
                filtered.append(file_info)
                continue

            fhash = file_info.file_hash

            if fhash in seen_hashes:
                original = seen_hashes[fhash]
                file_info.status = FileStatus.INVALID
                file_info.error_message = (
                    f"Duplicate of '{original.filename}' (same content hash)"
                )
                file_info.issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_DUPLICATE_ROWS,
                        severity="error",
                        file=file_info.filename,
                        message=f"Duplicate file detected: same content as '{original.filename}'",
                        detail=(
                            f"Files '{file_info.filename}' and '{original.filename}' "
                            f"have identical content (SHA256: {fhash[:16]}...)."
                        ),
                        suggested_action="Remove the duplicate or exclude it from processing.",
                    )
                )
                continue

            seen_hashes[fhash] = file_info
            filtered.append(file_info)

        return filtered

    def scan_batch(self, filepaths: list[str]) -> list[ExcelFileInfo]:
        scanned = [self.scan_file(fp) for fp in filepaths]
        return self.detect_duplicates(scanned)
