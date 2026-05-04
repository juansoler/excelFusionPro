import pandas as pd
import numpy as np
from typing import Optional, Callable
from datetime import datetime
import time
import re
import os
import getpass
import unicodedata

from app.config.constants import *
from app.models.column_model import ColumnMapping
from app.models.export_model import MergeResult


class MergeEngine:
    def __init__(self):
        self.transformations_applied = 0
        self.audit_info: dict[str, dict] = {}

    def merge_vertical(self, dataframes: list,
                       column_mappings: list[ColumnMapping],
                       add_audit_columns: bool = True) -> pd.DataFrame:
        aligned = self._align_dataframes(dataframes, column_mappings)
        if not aligned:
            return pd.DataFrame()
        result = pd.concat(aligned, ignore_index=True)
        if add_audit_columns:
            source_info = self._build_source_info(dataframes, column_mappings)
            result = self.add_audit_columns(result, source_info)
        return result

    def merge_conservative(self, dataframes: list,
                           column_mappings: list[ColumnMapping],
                           add_audit_columns: bool = True) -> pd.DataFrame:
        aligned = self._align_dataframes(dataframes, column_mappings)
        if not aligned:
            return pd.DataFrame()
        all_cols = [set(df.columns) for df in aligned]
        if all_cols:
            common_cols = all_cols[0].intersection(*all_cols[1:])
        else:
            common_cols = set()
        trimmed = [df[[c for c in df.columns if c in common_cols]] for df in aligned]
        result = pd.concat(trimmed, ignore_index=True)
        if add_audit_columns:
            source_info = self._build_source_info(dataframes, column_mappings)
            result = self.add_audit_columns(result, source_info)
        return result

    def merge_complete(self, dataframes: list,
                       column_mappings: list[ColumnMapping],
                       add_audit_columns: bool = True) -> pd.DataFrame:
        aligned = self._align_dataframes(dataframes, column_mappings)
        if not aligned:
            return pd.DataFrame()
        all_cols_set = set()
        for df in aligned:
            all_cols_set.update(df.columns)
        all_cols_ordered = self._get_target_columns(column_mappings)
        if not all_cols_ordered:
            all_cols_ordered = sorted(all_cols_set)
        for col in sorted(all_cols_set):
            if col not in all_cols_ordered:
                all_cols_ordered.append(col)
        unique_cols = list(dict.fromkeys(all_cols_ordered))
        expanded = []
        for df in aligned:
            for col in unique_cols:
                if col not in df.columns:
                    df[col] = np.nan
            df = df[unique_cols]
            expanded.append(df)
        result = pd.concat(expanded, ignore_index=True)
        if add_audit_columns:
            source_info = self._build_source_info(dataframes, column_mappings)
            result = self.add_audit_columns(result, source_info)
        return result

    def merge_by_key(self, dataframes: list,
                     key_column: str,
                     merge_type: str = 'outer',
                     add_audit_columns: bool = True) -> pd.DataFrame:
        if not dataframes:
            return pd.DataFrame()
        prepared = []
        for df in dataframes:
            if key_column not in df.columns:
                df = df.copy()
                df[key_column] = np.nan
            prepared.append(df)
        suffixes = []
        for i, df in enumerate(prepared):
            suffix = f"_file{i + 1}" if i > 0 else ""
            suffixes.append(suffix)
        result = prepared[0].copy()
        used_cols = set(result.columns)
        for i, df_right in enumerate(prepared[1:], 1):
            suffix = suffixes[i]
            rename_map = {}
            for col in df_right.columns:
                if col == key_column:
                    continue
                if col in used_cols:
                    rename_map[col] = f"{col}{suffix}"
            if rename_map:
                df_right = df_right.rename(columns=rename_map)
            result = pd.merge(
                result, df_right,
                on=key_column,
                how=merge_type,
                suffixes=(None, suffix),
            )
            used_cols.update(df_right.columns)
        if add_audit_columns:
            source_info = self._build_source_info(dataframes, [])
            result = self.add_audit_columns(result, source_info)
        return result

    def merge_with_template(self, dataframes: list,
                            template_columns: list,
                            column_mappings: list[ColumnMapping],
                            add_audit_columns: bool = True) -> pd.DataFrame:
        aligned = self._align_dataframes(dataframes, column_mappings)
        if not aligned:
            return pd.DataFrame()
        tpl_cols = []
        if isinstance(template_columns, list) and template_columns:
            if isinstance(template_columns[0], dict):
                tpl_cols = [t.get("name", "") for t in template_columns]
            elif isinstance(template_columns[0], str):
                tpl_cols = template_columns
        if not tpl_cols:
            all_cols = set()
            for df in aligned:
                all_cols.update(df.columns)
            tpl_cols = sorted(all_cols)
        result_parts = []
        for df in aligned:
            df_out = df.copy()
            for col in tpl_cols:
                if col not in df_out.columns:
                    df_out[col] = np.nan
            extra_cols = [c for c in df_out.columns if c not in tpl_cols]
            df_out = df_out.drop(columns=extra_cols)
            df_out = df_out[tpl_cols]
            result_parts.append(df_out)
        result = pd.concat(result_parts, ignore_index=True)
        if add_audit_columns:
            source_info = self._build_source_info(dataframes, column_mappings)
            result = self.add_audit_columns(result, source_info)
        return result

    def apply_transformations(self, df: pd.DataFrame,
                              transformations: list[dict]) -> pd.DataFrame:
        result = df.copy()
        for transform in transformations:
            col = transform.get("column", "")
            action = transform.get("action", "")
            params = transform.get("params") or {}
            if col not in result.columns and action not in ("split_column", "combine_columns"):
                continue
            try:
                if action == TRANSFORM_TRIM or action == "trim":
                    result[col] = result[col].astype(str).str.strip()
                elif action == TRANSFORM_LOWERCASE or action == "lowercase":
                    result[col] = result[col].astype(str).str.lower()
                elif action == TRANSFORM_UPPERCASE or action == "uppercase":
                    result[col] = result[col].astype(str).str.upper()
                elif action == TRANSFORM_TITLE or action == "titlecase":
                    result[col] = result[col].astype(str).str.title()
                elif action == TRANSFORM_STRIP_ACCENTS or action == "remove_accents":
                    result[col] = result[col].astype(str).apply(self._remove_accents)
                elif action == TRANSFORM_REMOVE_SPECIAL or action == "remove_symbols":
                    result[col] = result[col].astype(str).apply(
                        lambda v: re.sub(r"[^\w\sáéíóúñÁÉÍÓÚÑäëïöüÄËÏÖÜàèìòùÀÈÌÒÙâêîôûÂÊÎÔÛçÇ.,;:\-+/@&]", "", v)
                    )
                elif action == TRANSFORM_NORMALIZE_WHITESPACE or action == "normalize_whitespace":
                    result[col] = result[col].astype(str).apply(
                        lambda v: re.sub(r"\s+", " ", v).strip()
                    )
                elif action == "normalize_phone":
                    result[col] = result[col].astype(str).apply(self._normalize_phone)
                elif action == "normalize_nif":
                    result[col] = result[col].astype(str).apply(self._normalize_nif)
                elif action == "normalize_iban":
                    result[col] = result[col].astype(str).apply(self._normalize_iban)
                elif action == "convert_comma_decimal":
                    cleaned = result[col].astype(str).str.replace(r"[€$£¥\s]", "", regex=True)
                    if cleaned.str.contains(r"\.\d{3}").any() or cleaned.str.contains(r",\d{2}$").any():
                        cleaned = cleaned.str.replace(r"\.(?=\d{3})", "", regex=True).str.replace(",", ".")
                    else:
                        cleaned = cleaned.str.replace(",", ".")
                    result[col] = pd.to_numeric(cleaned, errors="coerce")
                elif action == "convert_date":
                    date_format = params.get("format", None)
                    if date_format:
                        result[col] = pd.to_datetime(result[col], format=date_format, errors="coerce")
                    else:
                        result[col] = pd.to_datetime(result[col], errors="coerce")
                elif action == "fill_empty":
                    fill_value = params.get("value", "")
                    result[col] = result[col].fillna(fill_value)
                    empty_mask = result[col].astype(str).str.strip().isin(["", "None", "null", "nan", "N/A"])
                    result.loc[empty_mask, col] = fill_value
                elif action == TRANSFORM_REPLACE or action == "replace_values":
                    old_val = params.get("old", "")
                    new_val = params.get("new", "")
                    result[col] = result[col].replace(old_val, new_val)
                elif action == TRANSFORM_SPLIT or action == "split_column":
                    delimiter = params.get("delimiter", ",")
                    new_cols = params.get("new_columns", [])
                    if col in result.columns:
                        parts = result[col].astype(str).str.split(delimiter, expand=True)
                        max_parts = parts.shape[1]
                        for j in range(max_parts):
                            target_name = new_cols[j] if j < len(new_cols) else f"{col}_{j + 1}"
                            result[target_name] = parts[j].str.strip() if j < parts.shape[1] else np.nan
                elif action == TRANSFORM_CONCAT or action == "combine_columns":
                    source_cols = params.get("source_columns", [col])
                    target_col = params.get("target_column", col)
                    separator = params.get("separator", " ")
                    parts = []
                    for sc in source_cols:
                        if sc in result.columns:
                            parts.append(result[sc].astype(str))
                    if parts:
                        result[target_col] = pd.concat(parts, axis=1).apply(
                            lambda row: separator.join(str(v) for v in row if pd.notna(v) and str(v) != "nan"),
                            axis=1,
                        )
                elif action == TRANSFORM_EXTRACT_DIGITS or action == "extract_digits":
                    result[col] = result[col].astype(str).str.extract(r"(\d+)", expand=False)
                elif action == TRANSFORM_EXTRACT_LETTERS or action == "extract_letters":
                    result[col] = result[col].astype(str).str.extract(r"([a-zA-ZáéíóúñÁÉÍÓÚÑäëïöüÄËÏÖÜàèìòùÀÈÌÒÙâêîôûÂÊÎÔÛçÇ]+)", expand=False)
                elif action == TRANSFORM_FORMAT_DATE or action == "format_date":
                    date_format = params.get("format", "%d/%m/%Y")
                    result[col] = pd.to_datetime(result[col], errors="coerce").dt.strftime(date_format)
                elif action == TRANSFORM_FORMAT_NUMBER or action == "format_number":
                    decimal_places = params.get("decimal_places", 2)
                    result[col] = pd.to_numeric(result[col].astype(str).str.replace(",", "."), errors="coerce")
                    result[col] = result[col].apply(
                        lambda v: f"{v:.{decimal_places}f}" if pd.notna(v) else np.nan
                    )
                elif action == TRANSFORM_PAD_ZEROS or action == "pad_zeros":
                    width = params.get("width", 5)
                    result[col] = result[col].astype(str).str.zfill(width)
                elif action == TRANSFORM_REMOVE_PREFIX or action == "remove_prefix":
                    prefix = params.get("prefix", "")
                    result[col] = result[col].astype(str).str.removeprefix(prefix)
                elif action == TRANSFORM_REMOVE_SUFFIX or action == "remove_suffix":
                    suffix = params.get("suffix", "")
                    result[col] = result[col].astype(str).str.removesuffix(suffix)
                elif action == "extract_regex":
                    pattern = params.get("pattern", "")
                    if pattern and col in result.columns:
                        result[col] = result[col].astype(str).str.extract(f"({pattern})", expand=False)
                self.transformations_applied += 1
            except Exception:
                pass
        return result

    def add_audit_columns(self, df: pd.DataFrame,
                          source_info: dict) -> pd.DataFrame:
        result = df.copy()
        source_files_flat = source_info.get("source_files", [])
        source_sheets_flat = source_info.get("source_sheets", [])
        file_hashes_flat = source_info.get("file_hashes", [])
        row_indices_flat = source_info.get("row_indices", [])
        val_status_flat = source_info.get("validation_status", [])
        row_errors_flat = source_info.get("row_errors", [])
        merge_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        username = ""
        try:
            username = getpass.getuser()
        except Exception:
            username = ""
        n_rows = len(result)
        if source_files_flat:
            result["archivo_origen"] = source_files_flat[:n_rows] + [""] * max(0, n_rows - len(source_files_flat))
        else:
            result["archivo_origen"] = ""
        if source_sheets_flat:
            result["hoja_origen"] = source_sheets_flat[:n_rows] + [""] * max(0, n_rows - len(source_sheets_flat))
        else:
            result["hoja_origen"] = ""
        if row_indices_flat:
            result["fila_origen"] = row_indices_flat[:n_rows] + [-1] * max(0, n_rows - len(row_indices_flat))
        else:
            result["fila_origen"] = -1
        if file_hashes_flat:
            result["hash_archivo"] = file_hashes_flat[:n_rows] + [""] * max(0, n_rows - len(file_hashes_flat))
        else:
            result["hash_archivo"] = ""
        result["fecha_fusion"] = merge_ts
        result["usuario_windows"] = username
        if val_status_flat:
            result["estado_validacion"] = val_status_flat[:n_rows] + ["ok"] * max(0, n_rows - len(val_status_flat))
        else:
            result["estado_validacion"] = "ok"
        if row_errors_flat:
            result["errores_fila"] = row_errors_flat[:n_rows] + [""] * max(0, n_rows - len(row_errors_flat))
        else:
            result["errores_fila"] = ""
        return result

    def simulate_merge(self, dataframes: list,
                       column_mappings: list[ColumnMapping],
                       mode: str = 'complete',
                       sample_rows: int = 100) -> pd.DataFrame:
        sampled = []
        for df in dataframes:
            if len(df) > sample_rows:
                sampled.append(df.head(sample_rows).copy())
            else:
                sampled.append(df.copy())
        if mode == MERGE_VERTICAL or mode == "vertical":
            return self.merge_vertical(sampled, column_mappings, add_audit_columns=True)
        elif mode == MERGE_CONSERVATIVE or mode == "conservative":
            return self.merge_conservative(sampled, column_mappings, add_audit_columns=True)
        elif mode == MERGE_COMPLETE or mode == "complete":
            return self.merge_complete(sampled, column_mappings, add_audit_columns=True)
        elif mode == MERGE_BY_KEY or mode == "by_key":
            return self.merge_by_key(sampled, "", merge_type="outer", add_audit_columns=True)
        elif mode == MERGE_WITH_TEMPLATE or mode == "with_template":
            return self.merge_with_template(sampled, [], column_mappings, add_audit_columns=True)
        else:
            return self.merge_complete(sampled, column_mappings, add_audit_columns=True)

    def export_to_excel(self, df: pd.DataFrame, output_path: str,
                        sheet_name: str = 'Fusion',
                        engine: str = 'xlsxwriter') -> str:
        try:
            import xlsxwriter
        except ImportError:
            engine = "openpyxl"
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        with pd.ExcelWriter(output_path, engine=engine) as writer:
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            if engine == "xlsxwriter":
                worksheet = writer.sheets[sheet_name]
                header_format = writer.book.add_format({
                    "bold": True,
                    "bg_color": "#4472C4",
                    "font_color": "#FFFFFF",
                    "border": 1,
                    "text_wrap": True,
                    "valign": "vcenter",
                })
                for col_idx, col_name in enumerate(df.columns):
                    max_len = max(
                        len(str(col_name)) * 1.2,
                        df[col_name].astype(str).str.len().max() * 1.1 if len(df) > 0 else 10,
                    )
                    max_len = min(max_len, 60)
                    max_len = max(max_len, 8)
                    worksheet.set_column(col_idx, col_idx, max_len)
                    worksheet.write(0, col_idx, col_name, header_format)
                if len(df) > 0:
                    worksheet.autofilter(0, 0, len(df), len(df.columns) - 1)
                worksheet.freeze_panes(1, 0)
        return output_path

    def export_to_csv(self, df: pd.DataFrame, output_path: str,
                      sep: str = ';', encoding: str = 'utf-8-sig') -> str:
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        df.to_csv(output_path, sep=sep, index=False, encoding=encoding)
        return output_path

    def _align_dataframes(self, dataframes: list,
                          column_mappings: list[ColumnMapping]) -> list:
        if not column_mappings:
            return [df.copy() for df in dataframes]
        mappings_by_file: dict[str, list[ColumnMapping]] = {}
        for cm in column_mappings:
            f = cm.source_file
            if f not in mappings_by_file:
                mappings_by_file[f] = []
            mappings_by_file[f].append(cm)
        target_cols = self._get_target_columns(column_mappings)
        aligned = []
        file_counter: dict[str, int] = {}
        for df in dataframes:
            df_copy = df.copy()
            file_name = getattr(df, "attrs", {}).get("source_file", "")
            if not file_name and hasattr(df, "source_file"):
                file_name = getattr(df, "source_file", "")
            if not file_name:
                for fname in mappings_by_file:
                    cnt = file_counter.get(fname, 0)
                    if cnt < 1:
                        file_name = fname
                        break
            file_counter[file_name] = file_counter.get(file_name, 0) + 1
            file_mappings = mappings_by_file.get(file_name, [])
            if file_mappings:
                df_copy = self._rename_df_columns(df_copy, file_mappings, file_name)
            else:
                file_mappings = mappings_by_file.get("", [])
                if file_mappings:
                    df_copy = self._rename_df_columns(df_copy, file_mappings, "")
            df_aligned = self._reindex_to_target(df_copy, target_cols)
            aligned.append(df_aligned)
        return aligned

    def _get_target_columns(self, column_mappings: list[ColumnMapping]) -> list[str]:
        targets = []
        seen = set()
        for cm in column_mappings:
            tc = cm.merge_with or cm.target_column or cm.source_column
            if tc and tc not in seen:
                targets.append(tc)
                seen.add(tc)
        all_sources = set(cm.source_column for cm in column_mappings)
        for cm in column_mappings:
            if cm.target_column and cm.target_column not in seen:
                targets.append(cm.target_column)
                seen.add(cm.target_column)
        for cm in column_mappings:
            if cm.action not in ("drop", ACTION_DROP_COLUMN) and cm.source_column not in seen:
                targets.append(cm.source_column)
                seen.add(cm.source_column)
        return targets

    def _rename_df_columns(self, df: pd.DataFrame,
                           mappings: list[ColumnMapping],
                           source_file: str) -> pd.DataFrame:
        result = df.copy()
        rename_map = {}
        drop_cols = []
        merge_groups = {}  # target_name -> list of source columns

        for cm in mappings:
            if cm.source_column not in result.columns:
                continue
            if cm.action in ("drop", ACTION_DROP_COLUMN):
                drop_cols.append(cm.source_column)
            elif cm.action in ("rename", ACTION_RENAME_COLUMN):
                new_name = cm.target_column or cm.source_column
                if new_name != cm.source_column:
                    rename_map[cm.source_column] = new_name
            elif cm.action in ("merge", ACTION_MERGE_COLUMN):
                target = cm.merge_with or cm.target_column
                if target and target != cm.source_column:
                    if target not in merge_groups:
                        merge_groups[target] = []
                    merge_groups[target].append(cm.source_column)
            elif cm.action in ("keep", ACTION_KEEP_COLUMN):
                target = cm.merge_with or cm.target_column
                if target and target != cm.source_column:
                    rename_map[cm.source_column] = target

        if rename_map:
            result = result.rename(columns=rename_map)
        if drop_cols:
            result = result.drop(columns=[c for c in drop_cols if c in result.columns])

        # Handle merges: combine multiple source columns into one target
        for target, sources in merge_groups.items():
            for src in sources:
                if src in result.columns and target in result.columns:
                    # Fill target NaN with values from source, then drop source
                    mask = result[target].isna()
                    result.loc[mask, target] = result.loc[mask, src]
                    result = result.drop(columns=[src])
                elif src in result.columns:
                    result = result.rename(columns={src: target})

        # Remove any duplicate columns (keep first)
        result = result.loc[:, ~result.columns.duplicated(keep='first')]

        return result

    def _reindex_to_target(self, df: pd.DataFrame, target_cols: list[str]) -> pd.DataFrame:
        if not target_cols:
            return df
        unique_cols = list(dict.fromkeys(target_cols))
        result = df.copy()
        for col in unique_cols:
            if col not in result.columns:
                result[col] = np.nan
        extra_cols = [c for c in result.columns if c not in unique_cols]
        if extra_cols:
            result = result.drop(columns=extra_cols)
        result = result[unique_cols]
        return result

    def _transform_single_value(self, value, action: str, params: Optional[dict] = None):
        if params is None:
            params = {}
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return value
        s = str(value)
        if action in (TRANSFORM_TRIM, "trim"):
            return s.strip()
        elif action in (TRANSFORM_LOWERCASE, "lowercase"):
            return s.lower()
        elif action in (TRANSFORM_UPPERCASE, "uppercase"):
            return s.upper()
        elif action in (TRANSFORM_TITLE, "titlecase"):
            return s.title()
        elif action in (TRANSFORM_STRIP_ACCENTS, "remove_accents"):
            return self._remove_accents(s)
        elif action in (TRANSFORM_REMOVE_SPECIAL, "remove_symbols"):
            return re.sub(r"[^\w\sáéíóúñÁÉÍÓÚÑäëïöüÄËÏÖÜàèìòùÀÈÌÒÙâêîôûÂÊÎÔÛçÇ.,;:\-+/@&]", "", s)
        elif action in (TRANSFORM_NORMALIZE_WHITESPACE, "normalize_whitespace"):
            return re.sub(r"\s+", " ", s).strip()
        elif action == "normalize_phone":
            return self._normalize_phone(s)
        elif action == "normalize_nif":
            return self._normalize_nif(s)
        elif action == "normalize_iban":
            return self._normalize_iban(s)
        elif action == "convert_comma_decimal":
            try:
                clean = s.replace("€", "").replace("$", "").replace("£", "").replace(" ", "")
                if re.search(r"\.\d{3}", clean) or re.search(r",\d{2}$", clean):
                    clean = re.sub(r"\.(?=\d{3})", "", clean).replace(",", ".")
                else:
                    clean = clean.replace(",", ".")
                return float(clean)
            except (ValueError, TypeError):
                return value
        elif action == "convert_date":
            try:
                return pd.to_datetime(s, errors="coerce")
            except Exception:
                return value
        elif action == "fill_empty":
            fill_val = params.get("value", "")
            if s.strip() in ("", "None", "null", "nan", "N/A"):
                return fill_val
            return value
        elif action in (TRANSFORM_REPLACE, "replace_values"):
            old_val = params.get("old", "")
            new_val = params.get("new", "")
            if s == str(old_val):
                return new_val
            return s
        elif action in (TRANSFORM_PAD_ZEROS, "pad_zeros"):
            width = params.get("width", 5)
            return s.zfill(int(width))
        elif action in (TRANSFORM_REMOVE_PREFIX, "remove_prefix"):
            prefix = params.get("prefix", "")
            return s.removeprefix(str(prefix))
        elif action in (TRANSFORM_REMOVE_SUFFIX, "remove_suffix"):
            suffix = params.get("suffix", "")
            return s.removesuffix(str(suffix))
        elif action in (TRANSFORM_EXTRACT_DIGITS, "extract_digits"):
            m = re.search(r"(\d+)", s)
            return m.group(1) if m else s
        elif action in (TRANSFORM_EXTRACT_LETTERS, "extract_letters"):
            m = re.search(r"([a-zA-Z]+)", s)
            return m.group(1) if m else s
        elif action == "extract_regex":
            pattern = params.get("pattern", "")
            if pattern:
                m = re.search(pattern, s)
                return m.group(1) if m else s
            return s
        elif action in (TRANSFORM_FORMAT_DATE, "format_date"):
            dt_format = params.get("format", "%d/%m/%Y")
            try:
                dt = pd.to_datetime(s, errors="coerce")
                return dt.strftime(dt_format) if pd.notna(dt) else s
            except Exception:
                return value
        elif action in (TRANSFORM_FORMAT_NUMBER, "format_number"):
            try:
                clean = s.replace(",", ".")
                num = float(clean)
                decimal_places = params.get("decimal_places", 2)
                return f"{num:.{decimal_places}f}"
            except (ValueError, TypeError):
                return value
        return value

    def get_merge_stats(self, result_df: pd.DataFrame,
                        original_dataframes: list) -> MergeResult:
        start_time = getattr(self, "_merge_start_time", time.time())
        elapsed = time.time() - start_time
        total_orig_rows = sum(len(df) for df in original_dataframes)
        total_orig_cols_unique = len(set(
            col for df in original_dataframes for col in df.columns
        ))
        audit_cols = {
            "archivo_origen", "hoja_origen", "fila_origen",
            "hash_archivo", "fecha_fusion", "usuario_windows",
            "estado_validacion", "errores_fila",
        }
        result_cols = [c for c in result_df.columns if c not in audit_cols]
        return MergeResult(
            success=True,
            output_file="",
            total_rows=len(result_df),
            total_columns=len(result_cols),
            files_processed=len(original_dataframes),
            files_excluded=0,
            sheets_used=len(original_dataframes),
            issues_found=0,
            issues_resolved=0,
            transformations_applied=self.transformations_applied,
            columns_kept=len(result_cols),
            columns_dropped=total_orig_cols_unique - len(result_cols) if total_orig_cols_unique > len(result_cols) else 0,
            columns_renamed=0,
            columns_merged=0,
            columns_created=0,
            elapsed_seconds=round(elapsed, 3),
            errors=[],
            warnings=[],
        )

    def _build_source_info(self, dataframes: list,
                           column_mappings: list[ColumnMapping]) -> dict:
        source_files = []
        source_sheets = []
        file_hashes = []
        row_indices = []
        val_status = []
        row_errors = []
        mappings_by_file: dict[str, str] = {}
        for cm in column_mappings:
            if cm.source_file:
                mappings_by_file[cm.source_file] = cm.source_column
        for idx, df in enumerate(dataframes):
            n_rows = len(df)
            file_name = getattr(df, "attrs", {}).get("source_file", f"archivo_{idx + 1}")
            if not isinstance(file_name, str):
                file_name = f"archivo_{idx + 1}"
            sheet_name = getattr(df, "attrs", {}).get("source_sheet", "")
            if not isinstance(sheet_name, str):
                sheet_name = ""
            file_hash = getattr(df, "attrs", {}).get("file_hash", "")
            source_files.extend([file_name] * n_rows)
            source_sheets.extend([sheet_name] * n_rows)
            file_hashes.extend([file_hash] * n_rows)
            row_indices.extend(list(range(2, n_rows + 2)))
            val_status.extend(["ok"] * n_rows)
            row_errors.extend([""] * n_rows)
        return {
            "source_files": source_files,
            "source_sheets": source_sheets,
            "file_hashes": file_hashes,
            "row_indices": row_indices,
            "validation_status": val_status,
            "row_errors": row_errors,
        }

    @staticmethod
    def _remove_accents(text: str) -> str:
        if not isinstance(text, str):
            return text
        nfkd = unicodedata.normalize("NFKD", text)
        return "".join(c for c in nfkd if not unicodedata.combining(c))

    @staticmethod
    def _normalize_phone(value: str) -> str:
        if not isinstance(value, str):
            value = str(value)
        digits = re.sub(r"\D", "", value)
        if len(digits) == 9:
            return digits
        elif len(digits) == 11 and digits.startswith("34"):
            return digits[2:]
        elif len(digits) > 9:
            return digits[-9:]
        return digits

    @staticmethod
    def _normalize_nif(value: str) -> str:
        if not isinstance(value, str):
            value = str(value)
        cleaned = re.sub(r"[^a-zA-Z0-9]", "", value).upper()
        return cleaned

    @staticmethod
    def _normalize_iban(value: str) -> str:
        if not isinstance(value, str):
            value = str(value)
        cleaned = re.sub(r"\s", "", value).upper()
        if len(cleaned) == 24:
            return " ".join(cleaned[i:i + 4] for i in range(0, 24, 4))
        return cleaned
