import pandas as pd
import numpy as np
from typing import Optional

from app.models.column_model import ColumnInfo, ColumnMapping
from app.models.issue_model import IssueInfo
from app.models.sheet_model import SheetInfo
from app.models.file_model import ExcelFileInfo
from app.config.constants import (
    ISSUE_DUPLICATE_HEADERS,
    ISSUE_SHEET_EMPTY,
    ISSUE_FORMULA_ERROR,
    ISSUE_MIXED_TYPES,
    ISSUE_INVALID_VALUES,
    ISSUE_NO_HEADERS,
    ISSUE_UNKNOWN,
    CONFIDENCE_STRONG,
    CONFIDENCE_PROBABLE,
    CONFIDENCE_WEAK,
)
from app.core.type_detector import TypeDetector

EXCEL_ERRORS = {
    "#REF!",
    "#VALUE!",
    "#NUM!",
    "#DIV/0!",
    "#NAME?",
    "#NULL!",
    "#N/A",
    "#GETTING_DATA",
    "#SPILL!",
    "#CALC!",
}


class SchemaAnalyzer:
    def __init__(self):
        self.type_detector = TypeDetector()

    def analyze_sheet(self, df: pd.DataFrame, file_name: str, sheet_name: str) -> dict:
        original_columns = list(df.columns)
        col_count = len(original_columns)
        row_count = len(df)
        empty_row_mask = df.isna().all(axis=1)
        empty_rows = int(empty_row_mask.sum())
        empty_cols = self._detect_empty_columns(df)
        duplicate_info = self._detect_duplicate_columns(df)
        duplicate_names = {d["name"] for d in duplicate_info}
        duplicate_indices = {d["index"] for d in duplicate_info}
        duplicate_of_map = {}
        for d in duplicate_info:
            idx = d["index"]
            if "duplicate_of" in d:
                duplicate_of_map[idx] = d["duplicate_of"]

        type_map = {}
        try:
            type_map = self.type_detector.detect_all_types(df)
        except Exception:
            pass

        columns: list[ColumnInfo] = []
        issues: list[IssueInfo] = []
        for idx, col_name in enumerate(original_columns):
            col_name_str = str(col_name)
            series = df.iloc[:, idx]
            null_count = int(series.isna().sum())
            null_pct = (null_count / row_count * 100) if row_count > 0 else 0.0
            unique_count = int(series.nunique())
            sample_values = self._get_column_sample(series)
            has_errors = self._detect_excel_errors(series)
            has_formulas = has_errors
            inferred_type = type_map.get(col_name_str, "text")
            dtype_str = str(series.dtype)

            from app.utils.strings import normalize_column_name
            normalized = normalize_column_name(col_name_str)
            is_empty = col_name_str in empty_cols
            is_dup = idx in duplicate_indices
            dup_of = duplicate_of_map.get(idx)

            column_issues = []
            if is_empty:
                column_issues.append(
                    IssueInfo(
                        issue_type=ISSUE_SHEET_EMPTY,
                        severity="warning",
                        file=file_name,
                        sheet=sheet_name,
                        column=col_name_str,
                        message=f"La columna '{col_name_str}' está completamente vacía.",
                        detail="No contiene ningún valor no nulo.",
                        suggested_action="EXCLUDE_COLUMN",
                    )
                )
            if is_dup:
                dup_name = original_columns[dup_of] if dup_of is not None else ""
                column_issues.append(
                    IssueInfo(
                        issue_type=ISSUE_DUPLICATE_HEADERS,
                        severity="warning",
                        file=file_name,
                        sheet=sheet_name,
                        column=col_name_str,
                        message=f"Nombre duplicado: '{col_name_str}' es similar a '{dup_name}'.",
                        detail=f"El índice {idx} comparte nombre normalizado con el índice {dup_of}.",
                        suggested_action="RENAME_OR_MERGE",
                    )
                )
            if has_errors:
                column_issues.append(
                    IssueInfo(
                        issue_type=ISSUE_FORMULA_ERROR,
                        severity="error",
                        file=file_name,
                        sheet=sheet_name,
                        column=col_name_str,
                        message=f"La columna '{col_name_str}' contiene errores de Excel.",
                        detail="Se detectaron valores como #REF!, #VALUE!, #N/A, etc.",
                        suggested_action="REVIEW_AND_FIX",
                    )
                )

            col_info = ColumnInfo(
                original_name=col_name_str,
                normalized_name=normalized,
                index=idx,
                inferred_type=inferred_type,
                null_percentage=round(null_pct, 2),
                unique_values=unique_count,
                sample_values=sample_values,
                source_file=file_name,
                source_sheet=sheet_name,
                dtype=dtype_str,
                is_empty=is_empty,
                is_duplicate_name=is_dup,
                duplicate_of=dup_of,
                has_formulas=has_formulas,
                has_errors=has_errors,
                issues=column_issues,
            )
            columns.append(col_info)

        if row_count == 0 or col_count == 0:
            issues.append(
                IssueInfo(
                    issue_type=ISSUE_SHEET_EMPTY,
                    severity="error",
                    file=file_name,
                    sheet=sheet_name,
                    message=f"La hoja '{sheet_name}' en '{file_name}' no tiene datos.",
                    detail=f"Filas: {row_count}, Columnas: {col_count}",
                    suggested_action="EXCLUDE_SHEET",
                )
            )

        return {
            "columns": columns,
            "row_count": row_count,
            "col_count": col_count,
            "empty_rows": empty_rows,
            "empty_cols": empty_cols,
            "issues": issues,
        }

    def analyze_all(self, dataframes: dict) -> dict:
        per_sheet = {}
        all_issues: list[IssueInfo] = []
        total_rows = 0
        total_cols = 0
        total_files = set()
        for (file_name, sheet_name), df in dataframes.items():
            result = self.analyze_sheet(df, file_name, sheet_name)
            per_sheet[(file_name, sheet_name)] = result
            all_issues.extend(result["issues"])
            total_rows += result["row_count"]
            total_files.add(file_name)
            for col in result["columns"]:
                all_issues.extend(col.issues)
        return {
            "per_sheet": per_sheet,
            "issues": all_issues,
            "total_files": len(total_files),
            "total_sheets": len(dataframes),
            "total_rows": total_rows,
            "total_columns_across_sheets": total_cols,
        }

    def _detect_empty_columns(self, df: pd.DataFrame) -> list[str]:
        empty = []
        for col in df.columns:
            if df[col].isna().all():
                empty.append(str(col))
        return empty

    def _detect_duplicate_columns(self, df: pd.DataFrame) -> list[dict]:
        from app.utils.strings import normalize_column_name
        normalized = {}
        duplicates = []
        for idx, col in enumerate(df.columns):
            norm = normalize_column_name(str(col))
            if norm in normalized:
                duplicates.append(
                    {
                        "name": str(col),
                        "index": idx,
                        "normalized": norm,
                        "duplicate_of": normalized[norm],
                    }
                )
            else:
                normalized[norm] = idx
        return duplicates

    def _get_column_sample(self, series: pd.Series, n: int = 5) -> list:
        non_null = series.dropna()
        if len(non_null) == 0:
            return []
        sample = non_null.head(n)
        result = []
        for v in sample:
            try:
                if isinstance(v, (np.integer,)):
                    result.append(int(v))
                elif isinstance(v, (np.floating,)):
                    result.append(round(float(v), 6))
                elif isinstance(v, (pd.Timestamp,)):
                    result.append(str(v))
                else:
                    result.append(v)
            except Exception:
                result.append(str(v))
        return result

    def _detect_excel_errors(self, series: pd.Series) -> bool:
        sample = series.dropna().head(200)
        str_series = sample.astype(str)
        has_error = str_series.isin(EXCEL_ERRORS).any()
        if has_error:
            return True
        error_start = str_series.str.startswith("#").any()
        return bool(error_start)

    def generate_compatibility_report(self, analyses: dict,
                                      column_matcher) -> dict:
        per_file: dict[str, dict] = {}
        files_ready = []
        files_with_warnings = []
        files_blocked = []
        all_columns_sets: dict[str, set] = {}
        total_issues = 0
        issues_by_type: dict[str, int] = {}
        for (file_name, sheet_name), sheet_data in analyses.items():
            if file_name not in per_file:
                per_file[file_name] = {"sheets": 0, "total_rows": 0, "issues": [], "status": "ready"}
            per_file[file_name]["sheets"] += 1
            per_file[file_name]["total_rows"] += sheet_data["row_count"]
            per_file[file_name]["issues"].extend(sheet_data["issues"])
            for issue in sheet_data["issues"]:
                total_issues += 1
                issues_by_type[issue.issue_type] = issues_by_type.get(issue.issue_type, 0) + 1
            col_names = {col.original_name for col in sheet_data["columns"]}
            if file_name not in all_columns_sets:
                all_columns_sets[file_name] = set()
            all_columns_sets[file_name].update(col_names)

        for fname, finfo in per_file.items():
            error_count = sum(1 for i in finfo["issues"] if i.severity == "error")
            warning_count = sum(1 for i in finfo["issues"] if i.severity == "warning")
            if error_count > 0:
                finfo["status"] = "blocked"
                files_blocked.append(fname)
            elif warning_count > 0:
                finfo["status"] = "warning"
                files_with_warnings.append(fname)
            else:
                finfo["status"] = "ready"
                files_ready.append(fname)

        total_columns_across_files = sum(len(c) for c in all_columns_sets.values())
        file_names = list(all_columns_sets.keys())
        common_columns: list[str] = []
        columns_in_some_files: list[dict] = []
        columns_in_one_file: list[dict] = []

        if file_names:
            all_cols_union = set()
            for cols in all_columns_sets.values():
                all_cols_union.update(cols)
            for col in sorted(all_cols_union):
                files_with_col = [f for f in file_names if col in all_columns_sets[f]]
                n_files = len(files_with_col)
                if n_files == len(file_names):
                    common_columns.append(col)
                elif n_files == 1:
                    columns_in_one_file.append({"column": col, "file": files_with_col[0]})
                else:
                    columns_in_some_files.append({"column": col, "files": files_with_col, "count": n_files})

        file_count = len(file_names)
        if len(files_blocked) > 0:
            overall_status = "incompatible"
        elif len(files_with_warnings) > 0:
            overall_status = "warning"
        else:
            overall_status = "compatible"

        return {
            "status": overall_status,
            "files_ready": files_ready,
            "files_with_warnings": files_with_warnings,
            "files_blocked": files_blocked,
            "total_columns_across_files": total_columns_across_files,
            "common_columns": common_columns,
            "columns_in_some_files": columns_in_some_files,
            "columns_in_one_file": columns_in_one_file,
            "issues_summary": {"total_issues": total_issues, "by_type": issues_by_type},
            "per_file": per_file,
        }
