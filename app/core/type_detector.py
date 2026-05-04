import pandas as pd
import numpy as np
from datetime import datetime
import re
from typing import Optional


class TypeDetector:
    EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
    PHONE_PATTERN = re.compile(r"^[\+]?[\d\s\-\(\)\.]{7,20}$")
    NIF_PATTERN = re.compile(r"^[0-9]{8}[A-Za-z]$")
    CIF_PATTERN = re.compile(r"^[A-Za-z][0-9]{7}[A-Za-z0-9]$")
    NIE_PATTERN = re.compile(r"^[XYZxyz][0-9]{7}[A-Za-z]$")
    IBAN_PATTERN = re.compile(r"^[A-Za-z]{2}[0-9]{2}[A-Za-z0-9]{1,30}$")
    POSTAL_CODE_PATTERN = re.compile(r"^[0-9]{5}$")
    PERCENTAGE_PATTERN = re.compile(r"^-?[\d,.]+[\s]*%?$")

    NIF_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"

    _CIF_FIRST_LETTER_CONTROL = "JABCDEFGHI"
    _CIF_CONTROL_LETTERS = "JABCDEFGHI"

    def detect_column_type(self, series: pd.Series, sample_size: int = 100) -> str:
        non_null = series.dropna()
        if len(non_null) == 0:
            return "text"

        sample = non_null.sample(n=min(sample_size, len(non_null)), random_state=42)
        sample_str = sample.astype(str).str.strip()

        total = len(sample_str)
        if total == 0:
            return "text"

        email_hits = sample_str.apply(lambda v: bool(self.EMAIL_PATTERN.match(v))).sum()
        if email_hits / total >= 0.7:
            return "email"

        doc_hits = sample_str.apply(lambda v: self.validate_spanish_document(v)).sum()
        if doc_hits / total >= 0.7:
            nif_hits = sample_str.apply(lambda v: self.validate_nif(v)).sum()
            cif_hits = sample_str.apply(lambda v: self.validate_cif(v)).sum()
            nie_hits = sample_str.apply(lambda v: self.validate_nie(v)).sum()
            best = max(nif_hits, cif_hits, nie_hits)
            if best == nif_hits:
                return "nif"
            elif best == cif_hits:
                return "cif"
            else:
                return "nie"

        iban_hits = sample_str.apply(lambda v: bool(self.IBAN_PATTERN.match(v.replace(" ", "")))).sum()
        if iban_hits / total >= 0.7:
            return "iban"

        phone_hits = sample_str.apply(lambda v: bool(self.PHONE_PATTERN.match(v))).sum()
        if phone_hits / total >= 0.7:
            return "phone"

        pc_hits = sample_str.apply(lambda v: bool(self.POSTAL_CODE_PATTERN.match(v))).sum()
        if pc_hits / total >= 0.7:
            return "postal_code"

        date_hits = sample.apply(lambda v: self.is_date_like(v)).sum()
        if date_hits / total >= 0.7:
            return "date"

        if self._is_numeric_series(sample):
            pct_with_symbol = sample_str.str.contains("%", regex=False).sum()
            if pct_with_symbol / total >= 0.5:
                return "percentage"
            numeric = pd.to_numeric(sample, errors="coerce")
            numeric_clean = numeric.dropna()
            if len(numeric_clean) > 0:
                if (numeric_clean == numeric_clean.astype(np.int64)).all():
                    return "integer"
                return "float"

        bool_values = sample_str.str.lower()
        bool_hits = bool_values.isin(["true", "false", "yes", "no", "si", "sí", "1", "0", "verdadero", "falso"]).sum()
        if bool_hits / total >= 0.8 and sample_str.nunique() <= 4:
            return "boolean"

        pct_hits = sample_str.apply(lambda v: bool(self.PERCENTAGE_PATTERN.match(v))).sum()
        if pct_hits / total >= 0.8:
            return "percentage"

        currency_symbols = r"[$€£¥]"
        currency_hits = sample_str.str.contains(currency_symbols, regex=True).sum()
        if currency_hits / total >= 0.5:
            numeric_part = sample_str.str.replace(r"[$€£¥\s]", "", regex=True)
            numeric_part = numeric_part.str.replace(",", ".")
            converted = pd.to_numeric(numeric_part, errors="coerce")
            if converted.notna().sum() / total >= 0.8:
                return "currency"

        return "text"

    def detect_all_types(self, df: pd.DataFrame) -> dict:
        return {col: self.detect_column_type(df[col]) for col in df.columns}

    def validate_nif(self, value: str) -> bool:
        if not isinstance(value, str):
            value = str(value)
        value = value.strip().upper()
        if not self.NIF_PATTERN.match(value):
            return False
        digits = value[:8]
        letter = value[8]
        try:
            idx = int(digits) % 23
        except ValueError:
            return False
        return self.NIF_LETTERS[idx] == letter

    def validate_cif(self, value: str) -> bool:
        if not isinstance(value, str):
            value = str(value)
        value = value.strip().upper()
        if not self.CIF_PATTERN.match(value):
            return False
        first_char = value[0]
        digits = value[1:8]
        control = value[8]
        try:
            digits_int = [int(d) for d in digits]
        except ValueError:
            return False
        even_sum = sum(digits_int[1::2])
        odd_sum = sum((d * 2) // 10 + (d * 2) % 10 for d in digits_int[0::2])
        total = even_sum + odd_sum
        check_digit = (10 - (total % 10)) % 10
        if first_char in "ABEH":
            return str(check_digit) == control
        elif first_char in "NPQRSW":
            return self._CIF_CONTROL_LETTERS[check_digit] == control
        elif first_char in "CDFGJUV":
            expected_letter = self._CIF_CONTROL_LETTERS[check_digit]
            return str(check_digit) == control or expected_letter == control
        else:
            return False

    def validate_nie(self, value: str) -> bool:
        if not isinstance(value, str):
            value = str(value)
        value = value.strip().upper()
        if not self.NIE_PATTERN.match(value):
            return False
        first_char = value[0]
        if first_char == "X":
            prefix = "0"
        elif first_char == "Y":
            prefix = "1"
        elif first_char == "Z":
            prefix = "2"
        else:
            return False
        digits = value[1:8]
        letter = value[8]
        full_number = prefix + digits
        try:
            idx = int(full_number) % 23
        except ValueError:
            return False
        return self.NIF_LETTERS[idx] == letter

    def validate_spanish_document(self, value: str) -> bool:
        return self.validate_nif(value) or self.validate_cif(value) or self.validate_nie(value)

    def validate_email(self, value: str) -> bool:
        if not isinstance(value, str):
            return False
        return bool(self.EMAIL_PATTERN.match(value.strip()))

    def validate_ibán(self, value: str) -> bool:
        if not isinstance(value, str):
            value = str(value)
        value = value.replace(" ", "").upper()
        return bool(self.IBAN_PATTERN.match(value))

    def validate_phone(self, value: str) -> bool:
        if not isinstance(value, str):
            value = str(value)
        return bool(self.PHONE_PATTERN.match(value.strip()))

    def validate_iban_checksum(self, iban: str) -> bool:
        if not self.validate_ibán(iban):
            return False
        iban = iban.replace(" ", "").upper()
        rearranged = iban[4:] + iban[:4]
        numeric = ""
        for ch in rearranged:
            if ch.isdigit():
                numeric += ch
            else:
                numeric += str(ord(ch) - 55)
        try:
            return int(numeric) % 97 == 1
        except ValueError:
            return False

    def is_date_like(self, value) -> bool:
        if isinstance(value, (datetime, pd.Timestamp, np.datetime64)):
            return True
        if isinstance(value, (int, float, np.integer, np.floating)):
            return False
        if not isinstance(value, str):
            return False
        value = value.strip()
        if not value:
            return False
        date_formats = [
            r"^\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}$",
            r"^\d{4}[/\-\.]\d{1,2}[/\-\.]\d{1,2}$",
            r"^\d{1,2}\s+(?:ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)[a-z]*\s+\d{2,4}$",
            r"^\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{2,4}$",
            r"^\d{8}$",
            r"^\d{1,2}/\d{1,2}/\d{2,4}\s+\d{1,2}:\d{2}",
        ]
        for fmt in date_formats:
            if re.match(fmt, value, re.IGNORECASE):
                return True
        try:
            pd.to_datetime(value)
            return True
        except (ValueError, TypeError):
            return False

    def is_percentage_like(self, value) -> bool:
        if isinstance(value, (int, float, np.integer, np.floating)):
            return False
        if not isinstance(value, str):
            value = str(value)
        return bool(self.PERCENTAGE_PATTERN.match(value.strip()))

    def detect_mixed_types(self, series: pd.Series) -> bool:
        non_null = series.dropna()
        if len(non_null) < 2:
            return False
        sample = non_null.sample(n=min(100, len(non_null)), random_state=42)
        numeric_count = 0
        text_count = 0
        for v in sample:
            try:
                float(str(v).replace(",", ".").replace(" ", ""))
                numeric_count += 1
            except (ValueError, TypeError):
                text_count += 1
            if numeric_count > 0 and text_count > 0:
                return True
        return False

    def get_type_confidence(self, series: pd.Series, detected_type: str) -> float:
        non_null = series.dropna()
        if len(non_null) == 0:
            return 100.0
        sample = non_null.sample(n=min(100, len(non_null)), random_state=42)
        sample_str = sample.astype(str).str.strip()
        total = len(sample_str)
        if total == 0:
            return 0.0
        if detected_type == "email":
            matches = sample_str.apply(lambda v: bool(self.EMAIL_PATTERN.match(v))).sum()
        elif detected_type in ("nif", "cif", "nie"):
            if detected_type == "nif":
                matches = sample_str.apply(lambda v: self.validate_nif(v)).sum()
            elif detected_type == "cif":
                matches = sample_str.apply(lambda v: self.validate_cif(v)).sum()
            else:
                matches = sample_str.apply(lambda v: self.validate_nie(v)).sum()
        elif detected_type == "iban":
            matches = sample_str.apply(lambda v: bool(self.IBAN_PATTERN.match(v.replace(" ", "")))).sum()
        elif detected_type == "phone":
            matches = sample_str.apply(lambda v: bool(self.PHONE_PATTERN.match(v))).sum()
        elif detected_type == "postal_code":
            matches = sample_str.apply(lambda v: bool(self.POSTAL_CODE_PATTERN.match(v))).sum()
        elif detected_type == "date":
            matches = sample.apply(lambda v: self.is_date_like(v)).sum()
        elif detected_type == "percentage":
            matches = sample_str.apply(lambda v: bool(self.PERCENTAGE_PATTERN.match(v))).sum()
        elif detected_type == "boolean":
            bool_vals = sample_str.str.lower().isin(["true", "false", "yes", "no", "si", "sí", "1", "0", "verdadero", "falso"])
            matches = bool_vals.sum()
        elif detected_type in ("integer", "float"):
            converted = pd.to_numeric(sample_str.str.replace(",", "."), errors="coerce")
            matches = converted.notna().sum()
        elif detected_type == "currency":
            numeric_part = sample_str.str.replace(r"[$€£¥\s]", "", regex=True)
            numeric_part = numeric_part.str.replace(",", ".")
            converted = pd.to_numeric(numeric_part, errors="coerce")
            matches = converted.notna().sum()
        else:
            return 100.0
        return (matches / total) * 100.0

    def get_type_statistics(self, series: pd.Series) -> dict:
        total = len(series)
        null_count = int(series.isna().sum())
        null_pct = (null_count / total * 100) if total > 0 else 0.0
        unique_count = int(series.nunique())
        unique_pct = (unique_count / total * 100) if total > 0 else 0.0
        type_breakdown = {}
        if total > 0 and null_count < total:
            non_null = series.dropna()
            sample = non_null.sample(n=min(100, len(non_null)), random_state=42)
            sample_str = sample.astype(str).str.strip()
            total_sample = len(sample_str)
            type_breakdown["email"] = round(sample_str.apply(lambda v: bool(self.EMAIL_PATTERN.match(v))).sum() / total_sample * 100, 1)
            type_breakdown["document"] = round(sample_str.apply(lambda v: self.validate_spanish_document(v)).sum() / total_sample * 100, 1)
            type_breakdown["phone"] = round(sample_str.apply(lambda v: bool(self.PHONE_PATTERN.match(v))).sum() / total_sample * 100, 1)
            type_breakdown["date"] = round(sample.apply(lambda v: self.is_date_like(v)).sum() / total_sample * 100, 1)
            type_breakdown["numeric"] = round(pd.to_numeric(sample_str.str.replace(",", "."), errors="coerce").notna().sum() / total_sample * 100, 1)
        stats = {
            "null_count": null_count,
            "null_pct": round(null_pct, 2),
            "unique_count": unique_count,
            "unique_pct": round(unique_pct, 2),
            "type_breakdown": type_breakdown,
            "min": None,
            "max": None,
            "mean": None,
            "median": None,
            "most_common_values": [],
        }
        numeric = pd.to_numeric(series, errors="coerce")
        numeric_clean = numeric.dropna()
        if len(numeric_clean) > 0:
            stats["min"] = float(numeric_clean.min())
            stats["max"] = float(numeric_clean.max())
            stats["mean"] = float(numeric_clean.mean())
            stats["median"] = float(numeric_clean.median())
        value_counts = series.dropna().value_counts().head(5)
        stats["most_common_values"] = [
            {"value": str(v), "count": int(c)} for v, c in value_counts.items()
        ]
        return stats

    def is_compatible_type(self, type1: str, type2: str) -> bool:
        if type1 == type2:
            return True
        if type1 == "text" or type2 == "text":
            return True
        numeric_family = {"integer", "float", "number", "currency", "percentage"}
        if type1 in numeric_family and type2 in numeric_family:
            return True
        date_family = {"date", "datetime"}
        if type1 in date_family and type2 in date_family:
            return True
        doc_family = {"nif", "cif", "nie", "dni", "documento"}
        if type1 in doc_family and type2 in doc_family:
            return True
        return False

    def _check_pattern_match(self, series: pd.Series, pattern, sample_size: int) -> float:
        non_null = series.dropna()
        if len(non_null) == 0:
            return 0.0
        sample = non_null.sample(n=min(sample_size, len(non_null)), random_state=42)
        sample_str = sample.astype(str).str.strip()
        total = len(sample_str)
        if total == 0:
            return 0.0
        matches = sample_str.apply(lambda v: bool(pattern.match(v))).sum()
        return (matches / total) * 100.0

    def _is_numeric_series(self, series: pd.Series) -> bool:
        if pd.api.types.is_numeric_dtype(series):
            return True
        try:
            converted = series.astype(str).str.replace(",", ".").str.strip()
            converted = converted.str.replace(r"\s+", "", regex=True)
            numeric = pd.to_numeric(converted, errors="coerce")
            valid = numeric.notna().sum()
            total = len(converted)
            return total > 0 and valid / total >= 0.8
        except Exception:
            return False
