import pandas as pd
import numpy as np
from typing import Optional, Callable
import re
from datetime import datetime, date
from uuid import uuid4

from app.config.constants import *
from app.models.issue_model import IssueInfo
from app.models.column_model import ColumnInfo
from app.core.type_detector import TypeDetector

VALIDATION_NUMBER = "number"
VALIDATION_AMOUNT = "amount"
VALIDATION_PERCENTAGE = "percentage"
VALIDATION_DUPLICATE = "duplicate"
VALIDATION_MIN_LENGTH = "min_length"
VALIDATION_MAX_LENGTH = "max_length"
VALIDATION_ALLOWED_VALUES = "allowed_values"

ISSUE_INVALID_VALUES = getattr(__import__("app.config.constants", fromlist=[""]), "ISSUE_INVALID_VALUES", "INVALID_VALUES")
ISSUE_DUPLICATE_ROWS = getattr(__import__("app.config.constants", fromlist=[""]), "ISSUE_DUPLICATE_ROWS", "DUPLICATE_ROWS")
ISSUE_UNKNOWN = getattr(__import__("app.config.constants", fromlist=[""]), "ISSUE_UNKNOWN", "UNKNOWN")

_POSTAL_CODE_PATTERNS_BY_COUNTRY = {
    "ES": re.compile(r"^\d{5}$"),
    "PT": re.compile(r"^\d{4}-\d{3}$"),
    "FR": re.compile(r"^\d{5}$"),
    "DE": re.compile(r"^\d{5}$"),
    "IT": re.compile(r"^\d{5}$"),
    "UK": re.compile(r"^[A-Za-z]{1,2}\d[A-Za-z\d]?\s?\d[A-Za-z]{2}$"),
    "US": re.compile(r"^\d{5}(-\d{4})?$"),
}


class ValidationEngine:
    def __init__(self, type_detector: Optional['TypeDetector'] = None):
        self.type_detector = type_detector or TypeDetector()
        self._register_validators()

    def _register_validators(self):
        self.validators = {
            VALIDATION_EMAIL: self._validate_email_column,
            VALIDATION_PHONE: self._validate_phone_column,
            VALIDATION_NIF: self._validate_nif_column,
            VALIDATION_NIE: self._validate_nie_column,
            VALIDATION_CIF: self._validate_cif_column,
            VALIDATION_DNI: self._validate_dni_column,
            VALIDATION_IBAN: self._validate_iban_column,
            VALIDATION_DATE: self._validate_date_column,
            VALIDATION_NUMBER: self._validate_number_column,
            VALIDATION_NUMERIC: self._validate_number_column,
            VALIDATION_AMOUNT: self._validate_amount_column,
            VALIDATION_PERCENTAGE: self._validate_percentage_column,
            VALIDATION_POSTAL_CODE: self._validate_postal_code_column,
            VALIDATION_REQUIRED: self._validate_required_column,
            VALIDATION_DUPLICATE: self._validate_duplicates,
            VALIDATION_MIN_LENGTH: self._validate_min_length_column,
            VALIDATION_MAX_LENGTH: self._validate_max_length_column,
            VALIDATION_ALLOWED_VALUES: self._validate_allowed_values_column,
        }

    def validate_dataframe(self, df: pd.DataFrame,
                           validation_rules: dict) -> tuple:
        errors = []
        summary = {
            "by_column": {},
            "by_type": {},
            "total_errors": 0,
            "total_warnings": 0,
            "rows_scanned": len(df),
        }
        for col_name, rule_list in validation_rules.items():
            if col_name not in df.columns:
                continue
            col_errors = []
            col_series = df[col_name]
            for rule_spec in rule_list:
                if isinstance(rule_spec, str):
                    rule_type = rule_spec
                    rule_params = {}
                elif isinstance(rule_spec, dict):
                    rule_type = rule_spec.get("type", "")
                    rule_params = {k: v for k, v in rule_spec.items() if k != "type"}
                else:
                    continue
                validator = self.validators.get(rule_type)
                if validator is None:
                    continue
                if rule_type == VALIDATION_DUPLICATE:
                    result = validator(df, col_name, **rule_params)
                else:
                    result = validator(col_series, col_name, **rule_params)
                col_errors.extend(result)
                vtype = rule_type
                if vtype not in summary["by_type"]:
                    summary["by_type"][vtype] = 0
                summary["by_type"][vtype] += len(result)
            summary["by_column"][col_name] = len(col_errors)
            errors.extend(col_errors)
        for err in errors:
            if err.severity == "error":
                summary["total_errors"] += 1
            else:
                summary["total_warnings"] += 1
        return errors, summary

    def validate_dataframe_auto(self, df: pd.DataFrame,
                                column_infos: list[ColumnInfo]) -> tuple:
        auto_rules = {}
        col_info_map = {ci.original_name: ci for ci in column_infos}
        for col_name in df.columns:
            rules = [VALIDATION_REQUIRED] if col_name in col_info_map and col_info_map[col_name].null_percentage > 50 else []
            rules.append(VALIDATION_REQUIRED)
            col_type = col_info_map[col_name].inferred_type if col_name in col_info_map else "text"
            if col_type == "email":
                rules.append(VALIDATION_EMAIL)
            elif col_type == "phone":
                rules.append(VALIDATION_PHONE)
            elif col_type in ("nif", "nie", "cif", "dni"):
                rules.append(VALIDATION_NIF)
            elif col_type == "iban":
                rules.append(VALIDATION_IBAN)
            elif col_type == "date":
                rules.append(VALIDATION_DATE)
            elif col_type in ("integer", "float", "currency"):
                rules.append(VALIDATION_NUMBER)
            elif col_type == "amount":
                rules.append(VALIDATION_AMOUNT)
            elif col_type == "percentage":
                rules.append(VALIDATION_PERCENTAGE)
            elif col_type == "postal_code":
                rules.append(VALIDATION_POSTAL_CODE)
            auto_rules[col_name] = rules
        errors, summary = self.validate_dataframe(df, auto_rules)
        dup_errors = self.detect_duplicates(df)
        errors.extend(dup_errors)
        for e in dup_errors:
            summary["total_errors"] += 1 if e.severity == "error" else 0
            summary["total_warnings"] += 1 if e.severity != "error" else 0
        susp_errors = self.detect_suspicious_rows(df)
        errors.extend(susp_errors)
        for e in susp_errors:
            if e.severity == "error":
                summary["total_errors"] += 1
            else:
                summary["total_warnings"] += 1
        return errors, summary

    def detect_duplicates(self, df: pd.DataFrame,
                          subset: Optional[list[str]] = None) -> list[IssueInfo]:
        issues = []
        if len(df) == 0:
            return issues
        dup_mask = df.duplicated(subset=subset, keep=False)
        dup_indices = df.index[dup_mask].tolist()
        if not dup_indices:
            return issues
        dup_groups = df[dup_mask].groupby(subset or list(df.columns), dropna=False)
        if subset:
            dup_groups = df[dup_mask].groupby(subset, dropna=False)
        else:
            dup_groups = df[dup_mask].groupby(list(df.columns), dropna=False)
        for group_key, group_df in dup_groups:
            row_indices = group_df.index.tolist()
            row_numbers = [int(i) + 2 for i in row_indices]
            detail_cols = group_key if isinstance(group_key, tuple) else (group_key,)
            detail = "; ".join(
                f"{c}={v}" for c, v in zip(subset or list(df.columns), detail_cols)
            )
            issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_DUPLICATE_ROWS,
                    severity="warning",
                    row=row_indices[0] if row_indices else None,
                    message=f"Se encontraron {len(row_indices)} filas duplicadas (filas: {', '.join(map(str, row_numbers))})",
                    detail=detail,
                    suggested_action="Revisar y eliminar o consolidar filas duplicadas.",
                )
            )
        return issues

    def detect_suspicious_rows(self, df: pd.DataFrame) -> list[IssueInfo]:
        issues = []
        if len(df) == 0:
            return issues
        non_null_cols = df.notna()
        all_empty_mask = ~non_null_cols.any(axis=1)
        all_empty_indices = df.index[all_empty_mask].tolist()
        if all_empty_indices:
            issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_INVALID_VALUES,
                    severity="warning",
                    row=int(all_empty_indices[0]) if all_empty_indices else None,
                    message=f"Se detectaron {len(all_empty_indices)} filas completamente vacías.",
                    detail=f"Filas vacías: {', '.join(str(int(i) + 2) for i in all_empty_indices[:20])}{'...' if len(all_empty_indices) > 20 else ''}",
                    suggested_action="Eliminar filas vacías antes de la fusión.",
                )
            )
        for col in df.columns:
            col_series = df[col].dropna().astype(str)
            if len(col_series) < 3:
                continue
            value_counts = col_series.value_counts()
            if len(value_counts) == 1 and len(col_series) > 5:
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="info",
                        column=col,
                        message=f"La columna '{col}' tiene el mismo valor en todas las filas: '{value_counts.index[0]}'.",
                        detail=f"Todas las {len(col_series)} celdas no vacías contienen el valor '{value_counts.index[0]}'.",
                        suggested_action="Verificar si esta columna es necesaria para la fusión.",
                    )
                )
        return issues

    def detect_negative_amounts(self, df: pd.DataFrame,
                                amount_columns: list[str]) -> list[IssueInfo]:
        issues = []
        for col in amount_columns:
            if col not in df.columns:
                continue
            num_series = pd.to_numeric(df[col], errors="coerce")
            negative_mask = num_series < 0
            negative_indices = df.index[negative_mask].tolist()
            if negative_indices:
                row_labels = [int(i) + 2 for i in negative_indices]
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col,
                        row=int(negative_indices[0]) if negative_indices else None,
                        message=f"Columna '{col}': {len(negative_indices)} valores negativos encontrados.",
                        detail=f"Filas con importes negativos: {', '.join(map(str, row_labels[:15]))}{'...' if len(row_labels) > 15 else ''}",
                        suggested_action="Revisar importes negativos, pueden indicar devoluciones o errores.",
                    )
                )
        return issues

    def detect_future_dates(self, df: pd.DataFrame,
                            date_columns: list[str]) -> list[IssueInfo]:
        issues = []
        today = pd.Timestamp.now().normalize()
        for col in date_columns:
            if col not in df.columns:
                continue
            date_series = pd.to_datetime(df[col], errors="coerce")
            future_mask = date_series > today
            future_indices = df.index[future_mask].tolist()
            if future_indices:
                row_labels = [int(i) + 2 for i in future_indices]
                sample_vals = date_series[future_mask].head(5).tolist()
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col,
                        row=int(future_indices[0]) if future_indices else None,
                        message=f"Columna '{col}': {len(future_indices)} fechas futuras encontradas.",
                        detail=f"Filas: {', '.join(map(str, row_labels[:15]))}... Muestra: {sample_vals}",
                        suggested_action="Verificar si las fechas futuras son correctas o errores de entrada.",
                    )
                )
        return issues

    def detect_impossible_dates(self, df: pd.DataFrame,
                                date_columns: list[str],
                                min_year: int = 1900) -> list[IssueInfo]:
        issues = []
        min_date = pd.Timestamp(f"{min_year}-01-01")
        for col in date_columns:
            if col not in df.columns:
                continue
            date_series = pd.to_datetime(df[col], errors="coerce")
            impossible_mask = date_series < min_date
            impossible_indices = df.index[impossible_mask].tolist()
            na_mask = date_series.isna() & df[col].notna()
            na_indices = df.index[na_mask].tolist()
            all_bad = set(impossible_indices + na_indices)
            if all_bad:
                row_labels = [int(i) + 2 for i in sorted(all_bad)]
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col,
                        row=sorted(all_bad)[0] if all_bad else None,
                        message=f"Columna '{col}': {len(all_bad)} fechas imposibles o no reconocibles.",
                        detail=f"Filas afectadas: {', '.join(map(str, row_labels[:20]))}{'...' if len(row_labels) > 20 else ''}",
                        suggested_action=f"Corregir fechas anteriores a {min_year} o con formato no reconocible.",
                    )
                )
        return issues

    def _validate_email_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = series[idx]
            if not self.type_detector.validate_email(str(val)):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col_name,
                        row=int(idx),
                        message=f"Email no válido en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Corregir el formato del email.",
                    )
                )
        return issues

    def _validate_phone_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        if len(series.dropna()) == 0:
            return issues
        sample = series.dropna().sample(n=min(30, len(series.dropna())), random_state=42)
        valid_count = sum(1 for v in sample if self.type_detector.validate_phone(str(v)))
        if valid_count / len(sample) >= 0.7:
            return issues
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx])
            if not self.type_detector.validate_phone(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col_name,
                        row=int(idx),
                        message=f"Formato de teléfono no reconocido en columna '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Usar formato estándar de teléfono (ej: 612345678 o +34 612 345 678).",
                    )
                )
        return issues

    def _validate_nif_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).strip()
            if not self.type_detector.validate_spanish_document(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"Documento de identidad español no válido en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}. Debe ser NIF (8 dígitos + letra), CIF o NIE válido.",
                        suggested_action="Verificar y corregir el documento de identidad.",
                    )
                )
        return issues

    def _validate_nie_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).strip()
            if not self.type_detector.validate_nie(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"NIE no válido en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Verificar y corregir el NIE.",
                    )
                )
        return issues

    def _validate_cif_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).strip()
            if not self.type_detector.validate_cif(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"CIF no válido en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Verificar y corregir el CIF.",
                    )
                )
        return issues

    def _validate_dni_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        return self._validate_nif_column(series, col_name, **kwargs)

    def _validate_iban_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx])
            if not self.type_detector.validate_ibán(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"IBAN no válido en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Verificar y corregir el IBAN (formato: ESxx XXXX XXXX XX XXXX XXXX).",
                    )
                )
        return issues

    def _validate_date_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = series[idx]
            if not self.type_detector.is_date_like(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor no parece ser una fecha válida en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Usar formato de fecha reconocible (dd/mm/aaaa o aaaa-mm-dd).",
                    )
                )
        return issues

    def _validate_number_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        sample = series[non_null_mask]
        if len(sample) == 0:
            return issues
        test = pd.to_numeric(sample.astype(str).str.replace(",", ".").str.replace(r"\s+", "", regex=True), errors="coerce")
        valid_pct = test.notna().mean()
        if valid_pct >= 0.98:
            return issues
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx])
            try:
                float(val.replace(",", ".").replace(" ", ""))
            except (ValueError, TypeError):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor no numérico en columna '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Corregir o eliminar el valor no numérico.",
                    )
                )
        return issues

    def _validate_amount_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = series[idx]
            try:
                clean = str(val).replace("€", "").replace("$", "").replace("£", "").replace(",", ".").replace(" ", "").strip()
                num_val = float(clean)
                if num_val < 0:
                    issues.append(
                        IssueInfo(
                            issue_id=str(uuid4()),
                            issue_type=ISSUE_INVALID_VALUES,
                            severity="warning",
                            column=col_name,
                            row=int(idx),
                            message=f"Importe negativo en columna '{col_name}'.",
                            detail=f"Valor: {num_val} en fila {int(idx) + 2}",
                            suggested_action="Verificar si el importe negativo es correcto (devolución, ajuste) o un error.",
                        )
                    )
            except (ValueError, TypeError):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor no reconocible como importe en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action="Corregir el formato del importe.",
                    )
                )
        return issues

    def _validate_percentage_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).replace("%", "").replace(",", ".").strip()
            try:
                num_val = float(val)
                if num_val < 0 or num_val > 100:
                    issues.append(
                        IssueInfo(
                            issue_id=str(uuid4()),
                            issue_type=ISSUE_INVALID_VALUES,
                            severity="warning",
                            column=col_name,
                            row=int(idx),
                            message=f"Porcentaje fuera de rango [0-100] en '{col_name}'.",
                            detail=f"Valor: {num_val}% en fila {int(idx) + 2}",
                            suggested_action="Verificar que el porcentaje esté entre 0 y 100.",
                        )
                    )
            except (ValueError, TypeError):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor no reconocible como porcentaje en '{col_name}'.",
                        detail=f"Valor: '{series[idx]}' en fila {int(idx) + 2}",
                        suggested_action="Usar formato numérico para porcentajes (ej: 15.5 o 15%).",
                    )
                )
        return issues

    def _validate_postal_code_column(self, series: pd.Series, col_name: str,
                                     country: str = "ES", **kwargs) -> list[IssueInfo]:
        issues = []
        pattern = _POSTAL_CODE_PATTERNS_BY_COUNTRY.get(country.upper(), re.compile(r"^\d{5}$"))
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).strip()
            if not pattern.match(val):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col_name,
                        row=int(idx),
                        message=f"Código postal no válido ({country}) en '{col_name}'.",
                        detail=f"Valor: '{val}' en fila {int(idx) + 2}",
                        suggested_action=f"Usar formato de código postal de {country}.",
                    )
                )
        return issues

    def _validate_required_column(self, series: pd.Series, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        null_mask = series.isna()
        empty_mask = series.astype(str).str.strip().isin(["", "None", "null", "nan", "N/A", "n/a", "NA"])
        bad_mask = null_mask | empty_mask
        bad_indices = df_index_or_range(series, bad_mask)
        if bad_indices:
            total_bad = len(bad_indices)
            issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_INVALID_VALUES,
                    severity="error" if total_bad > len(series) * 0.5 else "warning",
                    column=col_name,
                    row=int(bad_indices[0]) if bad_indices else None,
                    message=f"Columna requerida '{col_name}' tiene {total_bad} valores vacíos de {len(series)}.",
                    detail=f"Filas con valores vacíos: {', '.join(str(int(i) + 2) for i in bad_indices[:20])}{'...' if len(bad_indices) > 20 else ''}",
                    suggested_action="Rellenar valores obligatorios o excluir las filas incompletas.",
                )
            )
        return issues

    def _validate_duplicates(self, df: pd.DataFrame, col_name: str, **kwargs) -> list[IssueInfo]:
        issues = []
        if col_name not in df.columns:
            return issues
        dup_mask = df[col_name].duplicated(keep=False) & df[col_name].notna()
        if not dup_mask.any():
            return issues
        dup_count = int(dup_mask.sum())
        first_row = int(df.index[dup_mask][0]) + 2
        issues.append(
            IssueInfo(
                issue_id=str(uuid4()),
                issue_type=ISSUE_DUPLICATE_ROWS,
                severity="warning",
                column=col_name,
                row=first_row,
                message=f"Se encontraron {dup_count} valores duplicados en la columna '{col_name}'.",
                detail=f"La columna '{col_name}' contiene valores repetidos.",
                suggested_action="Revisar si los duplicados son esperados o requieren limpieza.",
            )
        )
        return issues

    def _validate_min_length_column(self, series: pd.Series, col_name: str,
                                    min_length: int = 1, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).strip()
            if len(val) < min_length:
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor demasiado corto en '{col_name}' (mínimo {min_length} caracteres).",
                        detail=f"Valor: '{val}' ({len(val)} caracteres) en fila {int(idx) + 2}",
                        suggested_action=f"El valor debe tener al menos {min_length} caracteres.",
                    )
                )
        return issues

    def _validate_max_length_column(self, series: pd.Series, col_name: str,
                                    max_length: int = 255, **kwargs) -> list[IssueInfo]:
        issues = []
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = str(series[idx]).strip()
            if len(val) > max_length:
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="warning",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor demasiado largo en '{col_name}' (máximo {max_length} caracteres).",
                        detail=f"Valor de {len(val)} caracteres en fila {int(idx) + 2}",
                        suggested_action=f"Acortar el valor a {max_length} caracteres o menos.",
                    )
                )
        return issues

    def _validate_allowed_values_column(self, series: pd.Series, col_name: str,
                                        allowed: list = None, **kwargs) -> list[IssueInfo]:
        issues = []
        if allowed is None:
            return issues
        allowed_set = set(allowed)
        non_null_mask = series.notna()
        for idx in series.index:
            if not non_null_mask[idx]:
                continue
            val = series[idx]
            if val not in allowed_set:
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_INVALID_VALUES,
                        severity="error",
                        column=col_name,
                        row=int(idx),
                        message=f"Valor no permitido en '{col_name}': '{val}'.",
                        detail=f"Valores permitidos: {', '.join(str(a) for a in allowed[:25])}",
                        suggested_action="Usar uno de los valores permitidos o ampliar la lista de valores válidos.",
                    )
                )
        return issues

    def get_validation_summary(self, errors: list[IssueInfo]) -> dict:
        summary: dict[str, dict] = {}
        for err in errors:
            col = err.column or "(sin_columna)"
            if col not in summary:
                summary[col] = {
                    "total": 0,
                    "error": 0,
                    "warning": 0,
                    "info": 0,
                    "by_type": {},
                    "first_row": err.row,
                }
            summary[col]["total"] += 1
            sev = err.severity if err.severity in ("error", "warning", "info") else "warning"
            summary[col][sev] += 1
            itype = err.issue_type
            if itype not in summary[col]["by_type"]:
                summary[col]["by_type"][itype] = 0
            summary[col]["by_type"][itype] += 1
        return summary


def df_index_or_range(series: pd.Series, mask) -> list:
    indices = series.index[mask].tolist()
    return indices
