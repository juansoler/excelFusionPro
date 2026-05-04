import logging
import os
import json
from datetime import datetime
from typing import Optional

from app.utils.paths import get_logs_dir


class AuditLogger:
    """
    Centralized logging and audit trail for all operations.
    Logs to file and optionally to console.
    """

    def __init__(self, log_dir: Optional[str] = None,
                 app_name: str = "ExcelFusionPro"):
        self.log_dir = log_dir or str(get_logs_dir())
        os.makedirs(self.log_dir, exist_ok=True)
        self.app_name = app_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        log_filename = f"{app_name}_{self.session_id}.log"
        self.log_path = os.path.join(self.log_dir, log_filename)

        self.logger = logging.getLogger(f"{app_name}_{self.session_id}")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False

        if not self.logger.handlers:
            fh = logging.FileHandler(self.log_path, encoding="utf-8")
            fh.setLevel(logging.DEBUG)
            formatter = logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            fh.setFormatter(formatter)
            self.logger.addHandler(fh)

        self.logger.info(f"=== Session started: {self.session_id} ===")

    def log_file_scan(self, file_info) -> None:
        filename = getattr(file_info, "filename", str(file_info))
        status = getattr(file_info, "status", "unknown")
        ext = getattr(file_info, "extension", "")
        size = getattr(file_info, "size_bytes", 0)
        sheets_count = len(getattr(file_info, "sheets", []))

        self.logger.info(
            f"File scanned: {filename} | "
            f"extension={ext} | size={size} bytes | "
            f"sheets={sheets_count} | status={status}"
        )

    def log_sheet_selection(self, file_name: str, sheet_name: str,
                            selected: bool) -> None:
        action = "SELECTED" if selected else "DESELECTED"
        self.logger.info(
            f"Sheet {action}: '{sheet_name}' in file '{file_name}'"
        )

    def log_header_detection(self, file_name: str, sheet_name: str,
                             detected_row: int, confidence: float,
                             manual_override: bool = False) -> None:
        override_tag = " (manual override)" if manual_override else ""
        self.logger.info(
            f"Header detected: file='{file_name}' sheet='{sheet_name}' "
            f"row={detected_row} confidence={confidence:.2f}{override_tag}"
        )

    def log_issue_found(self, issue) -> None:
        issue_type = getattr(issue, "issue_type", "") or issue.get("issue_type", "")
        severity = getattr(issue, "severity", "warning") or issue.get("severity", "warning")
        file_name = getattr(issue, "file", "") or issue.get("file", "")
        sheet_name = getattr(issue, "sheet", "") or issue.get("sheet", "")
        column = getattr(issue, "column", None) or issue.get("column", "")
        message = getattr(issue, "message", "") or issue.get("message", "")

        self.logger.warning(
            f"Issue found: [{severity}] {issue_type} | "
            f"file='{file_name}' sheet='{sheet_name}' column='{column}' | "
            f"message='{message}'"
        )

    def log_decision(self, decision) -> None:
        issue_id = getattr(decision, "issue_id", "") or decision.get("issue_id", "")
        chosen_action = getattr(decision, "chosen_action", "") or decision.get("chosen_action", "")
        accepted = getattr(decision, "accepted", False) or decision.get("accepted", False)
        source_col = getattr(decision, "source_column", "") or decision.get("source_column", "")
        target_col = getattr(decision, "target_column", "") or decision.get("target_column", "")

        status = "ACCEPTED" if accepted else "PENDING"
        self.logger.info(
            f"Decision {status}: id={issue_id} action={chosen_action} "
            f"source='{source_col}' -> target='{target_col}'"
        )

    def log_transformation(self, column: str, action: str,
                           rows_affected: int) -> None:
        self.logger.info(
            f"Transformation applied: column='{column}' action='{action}' "
            f"rows_affected={rows_affected}"
        )

    def log_merge_start(self, mode: str, file_count: int,
                        estimated_rows: int) -> None:
        self.logger.info(
            f"Merge started: mode='{mode}' file_count={file_count} "
            f"estimated_rows={estimated_rows}"
        )

    def log_merge_complete(self, result: "MergeResult") -> None:
        self.logger.info(
            f"Merge completed: success={result.success} "
            f"files_processed={result.files_processed} "
            f"files_excluded={result.files_excluded} "
            f"total_rows={result.total_rows} "
            f"total_columns={result.total_columns} "
            f"issues_found={result.issues_found} "
            f"issues_resolved={result.issues_resolved} "
            f"transformations_applied={result.transformations_applied} "
            f"elapsed={result.elapsed_seconds:.2f}s"
        )

    def log_export(self, output_path: str, format: str,
                   rows: int, columns: int) -> None:
        safe_path = os.path.basename(output_path)
        self.logger.info(
            f"Export: format={format} rows={rows} columns={columns} "
            f"output='{safe_path}'"
        )

    def log_error(self, message: str, exception: Optional[Exception] = None,
                  context: Optional[dict] = None) -> None:
        safe_context = {}
        if context:
            for k, v in context.items():
                if isinstance(v, str) and len(v) > 200:
                    safe_context[k] = v[:200] + "..."
                else:
                    safe_context[k] = v

        exc_info = bool(exception)
        extra_info = ""
        if safe_context:
            extra_info = f" | context={json.dumps(safe_context, default=str)}"

        if exception:
            self.logger.error(
                f"{message} | exception={type(exception).__name__}: {exception}{extra_info}",
                exc_info=exc_info,
            )
        else:
            self.logger.error(f"{message}{extra_info}")

    def log_warning(self, message: str, context: Optional[dict] = None) -> None:
        safe_context = {}
        if context:
            for k, v in context.items():
                if isinstance(v, str) and len(v) > 200:
                    safe_context[k] = v[:200] + "..."
                else:
                    safe_context[k] = v

        extra_info = ""
        if safe_context:
            extra_info = f" | context={json.dumps(safe_context, default=str)}"

        self.logger.warning(f"{message}{extra_info}")

    def log_info(self, message: str) -> None:
        self.logger.info(message)

    def get_session_log_path(self) -> str:
        return self.log_path

    def get_recent_logs(self, limit: int = 10) -> list[str]:
        if not os.path.isdir(self.log_dir):
            return []

        log_files = []
        for fname in os.listdir(self.log_dir):
            if fname.endswith(".log"):
                fpath = os.path.join(self.log_dir, fname)
                log_files.append(fpath)

        log_files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return log_files[:limit]

    def close(self) -> None:
        self.logger.info(f"=== Session ended: {self.session_id} ===")
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.log_error(
                f"Unhandled exception: {exc_val}",
                exception=exc_val,
            )
        self.close()
