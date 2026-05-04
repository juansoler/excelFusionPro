import math
import re
from datetime import datetime, date
from uuid import uuid4

from rapidfuzz import fuzz

from app.config.constants import (
    ISSUE_DUPLICATE_HEADERS,
    ISSUE_NO_HEADERS,
    ISSUE_UNKNOWN,
    HEADER_SCAN_ROWS,
    PREVIEW_ROWS,
)
from app.models.issue_model import IssueInfo
from app.utils.strings import normalize_column_name


class HeaderDetector:
    def __init__(self):
        self.common_headers = [
            "nombre", "name", "cliente", "client", "empresa", "company",
            "fecha", "date", "dia", "mes", "año", "year", "month", "day",
            "importe", "amount", "total", "precio", "price", "coste", "cost",
            "cantidad", "quantity", "qty", "unidades", "units",
            "telefono", "teléfono", "telephone", "phone", "movil", "móvil",
            "email", "correo", "mail", "e-mail",
            "direccion", "dirección", "address", "domicilio",
            "dni", "nif", "cif", "nie", "documento", "document",
            "iban", "ccc", "cuenta",
            "codigo", "código", "code", "id", "ref", "referencia",
            "descripcion", "descripción", "description",
            "poblacion", "población", "ciudad", "city",
            "provincia", "state",
            "pais", "país", "country",
            "cp", "zip", "postal", "codigo postal",
            "observaciones", "observations", "notas", "notes",
            "estado", "status", "activo", "active",
        ]
        self._weights = {
            "non_empty": 0.25,
            "text_percentage": 0.25,
            "non_numeric": 0.15,
            "non_date": 0.15,
            "uniqueness": 0.10,
            "keyword_bonus": 0.10,
        }

    def detect_header_row(
        self, raw_data: list[list], max_scan_rows: int = HEADER_SCAN_ROWS
    ) -> tuple:
        if not raw_data:
            return (-1, 0.0, [])

        scan_limit = min(len(raw_data), max_scan_rows)
        scores_per_row = []
        best_index = -1
        best_score = -1.0

        for row_idx in range(scan_limit):
            row = raw_data[row_idx]
            score = self.calculate_row_score(row)
            scores_per_row.append(
                {"row_index": row_idx, "score": round(score, 2)}
            )
            if score > best_score:
                best_score = score
                best_index = row_idx

        if best_index == -1:
            return (-1, 0.0, scores_per_row)

        confidence = round(best_score, 2)
        return (best_index, confidence, scores_per_row)

    def calculate_row_score(self, row: list) -> float:
        if not row:
            return 0.0

        n_cells = len(row)
        if n_cells == 0:
            return 0.0

        valid_cells = []
        cell_strs = []
        for cell in row:
            if cell is None or (isinstance(cell, float) and math.isnan(cell)):
                cell_strs.append("")
                continue
            s = str(cell).strip()
            cell_strs.append(s)
            if s:
                valid_cells.append(s)

        non_empty_count = len(valid_cells)
        non_empty_score = (non_empty_count / n_cells) * 100.0 if n_cells > 0 else 0.0

        text_count = 0
        for s in valid_cells:
            if self._is_text_like(s):
                text_count += 1
        text_score = (text_count / n_cells) * 100.0 if n_cells > 0 else 0.0

        non_numeric_count = 0
        for s in valid_cells:
            if not self._is_number_like(s):
                non_numeric_count += 1
        non_numeric_score = (non_numeric_count / n_cells) * 100.0 if n_cells > 0 else 0.0

        non_date_count = 0
        for s in valid_cells:
            if not self._is_date_like(s):
                non_date_count += 1
        non_date_score = (non_date_count / n_cells) * 100.0 if n_cells > 0 else 0.0

        clean_vals = [s.lower().strip() for s in valid_cells]
        unique_count = len(set(clean_vals)) if clean_vals else 0
        uniqueness_score = (unique_count / non_empty_count) * 100.0 if non_empty_count > 0 else 0.0

        keyword_total = 0.0
        for s in valid_cells:
            keyword_total += self._keyword_bonus(s)
        keyword_score = (keyword_total / n_cells) * 100.0 if n_cells > 0 else 0.0

        total = (
            non_empty_score * self._weights["non_empty"]
            + text_score * self._weights["text_percentage"]
            + non_numeric_score * self._weights["non_numeric"]
            + non_date_score * self._weights["non_date"]
            + uniqueness_score * self._weights["uniqueness"]
            + keyword_score * self._weights["keyword_bonus"]
        )
        return max(0.0, min(100.0, total))

    def detect_duplicate_headers(self, headers: list[str]) -> list[dict]:
        issues = []
        normalized_map: dict[str, int] = {}
        for i, h in enumerate(headers):
            norm = normalize_column_name(str(h) if h else "")
            if not norm:
                continue
            if norm in normalized_map:
                issues.append({
                    "index": i,
                    "name": str(h) if h else "",
                    "duplicate_of": normalized_map[norm],
                })
            else:
                normalized_map[norm] = i
        return issues

    def validate_headers(self, headers: list[str]) -> list[IssueInfo]:
        issues = []
        for i, h in enumerate(headers):
            if h is None or str(h).strip() == "":
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_NO_HEADERS,
                        severity="warning",
                        column=str(i),
                        message=f"Column {i + 1} has an empty header name",
                        detail="Empty headers can cause issues during merge operations.",
                        suggested_action="Provide a meaningful name for this column or exclude it.",
                    )
                )
                continue

            s = str(h).strip()
            if "\n" in s or "\r" in s:
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_UNKNOWN,
                        severity="warning",
                        column=str(i),
                        message=f"Column '{s}' has a multiline header",
                        detail="Multiline headers will be collapsed to a single line.",
                        suggested_action="Edit the header to remove line breaks.",
                    )
                )

            if re.search(r"[^\w\sáéíóúñÁÉÍÓÚÑäëïöüÄËÏÖÜàèìòùÀÈÌÒÙâêîôûÂÊÎÔÛçÇ.,;:\-–—/()&+#@%*!¿?¡]", s):
                issues.append(
                    IssueInfo(
                        issue_id=str(uuid4()),
                        issue_type=ISSUE_UNKNOWN,
                        severity="info",
                        column=str(i),
                        message=f"Column '{s}' contains special characters",
                        detail="Special characters in headers may cause issues in some output formats.",
                        suggested_action="Consider cleaning the header name.",
                    )
                )

        duplicates = self.detect_duplicate_headers(headers)
        for dup in duplicates:
            name = dup["name"]
            dup_of = dup["duplicate_of"]
            dup_of_name = headers[dup_of] if dup_of < len(headers) else ""
            issues.append(
                IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_DUPLICATE_HEADERS,
                    severity="warning",
                    column=str(dup["index"]),
                    message=f"Duplicate header: '{name}' (same as column {dup_of + 1}: '{dup_of_name}')",
                    detail=f"This column has the same normalized name as column {dup_of + 1}.",
                    suggested_action="Rename this column to make it unique, or merge the columns.",
                )
            )

        return issues

    def suggest_header_row(
        self, filepath: str, sheet_name: str, excel_reader: "ExcelReader"
    ) -> dict:
        raw_data = excel_reader.read_raw_data(
            filepath, sheet_name, start_row=0, end_row=HEADER_SCAN_ROWS - 1
        )
        best_row, confidence, all_scores = self.detect_header_row(raw_data)

        preview_headers = []
        preview_data = []
        if best_row >= 0 and best_row < len(raw_data):
            header_row_raw = raw_data[best_row]
            preview_headers = [
                str(c) if c is not None and not (isinstance(c, float) and math.isnan(c)) else ""
                for c in header_row_raw
            ]
            data_start = best_row + 1
            data_end = min(data_start + PREVIEW_ROWS, len(raw_data))
            preview_data = raw_data[data_start:data_end]

        return {
            "suggested_row": best_row,
            "confidence": confidence,
            "preview_headers": preview_headers,
            "preview_data": preview_data,
            "all_scores": all_scores,
        }

    def _is_text_like(self, value: str) -> bool:
        if re.match(r"^[\d.,+\-Ee ]+$", value) and re.search(r"\d", value):
            return False
        alpha_count = sum(1 for ch in value if ch.isalpha())
        return alpha_count > 0

    def _is_date_like(self, value) -> bool:
        if value is None:
            return False
        if isinstance(value, (datetime, date)):
            return True
        s = str(value).strip()
        if re.match(r"^\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}$", s):
            return True
        if re.match(r"^\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}$", s):
            return True
        month_names = [
            "ene", "feb", "mar", "abr", "may", "jun",
            "jul", "ago", "sep", "oct", "nov", "dic",
            "jan", "feb", "mar", "apr", "may", "jun",
            "jul", "aug", "sep", "oct", "nov", "dec",
            "enero", "febrero", "marzo", "abril", "mayo", "junio",
            "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
            "january", "february", "march", "april", "june",
            "july", "august", "september", "october", "november", "december",
        ]
        s_lower = s.lower()
        for mn in month_names:
            if mn in s_lower and re.search(r"\d{2,4}", s_lower):
                return True
        return False

    def _is_number_like(self, value) -> bool:
        if value is None:
            return False
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        s = str(value).strip()
        if not s:
            return False
        s_clean = s.replace(",", "").replace(" ", "").replace("%", "")
        if s_clean == "":
            return False
        try:
            float(s_clean)
            return True
        except (ValueError, OverflowError):
            pass
        return False

    def _keyword_bonus(self, text: str) -> float:
        if not text or not isinstance(text, str):
            return 0.0
        normalized = text.lower().strip()
        if not normalized:
            return 0.0
        normalized_no_accents = self._strip_accents(normalized)
        best_ratio = 0.0
        for keyword in self.common_headers:
            kw_normalized = self._strip_accents(keyword.lower())
            ratio = fuzz.ratio(normalized_no_accents, kw_normalized) / 100.0
            partial_ratio = fuzz.partial_ratio(normalized_no_accents, kw_normalized) / 100.0
            token_ratio = fuzz.token_sort_ratio(normalized_no_accents, kw_normalized) / 100.0
            combined = max(ratio, partial_ratio * 0.95, token_ratio * 0.9)
            if combined > best_ratio:
                best_ratio = combined
        return best_ratio

    @staticmethod
    def _strip_accents(text: str) -> str:
        import unicodedata
        nfkd = unicodedata.normalize("NFKD", text)
        return "".join(c for c in nfkd if not unicodedata.combining(c))
