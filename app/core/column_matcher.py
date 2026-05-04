from rapidfuzz import fuzz, process
import pandas as pd
from typing import Optional

from app.models.column_model import ColumnInfo, ColumnMapping
from app.models.issue_model import IssueInfo
from app.config.constants import (
    CONFIDENCE_STRONG,
    CONFIDENCE_PROBABLE,
    CONFIDENCE_WEAK,
    ACTION_KEEP_COLUMN,
    ACTION_MERGE_COLUMN,
    ACTION_DROP_COLUMN,
)


class ColumnMatcher:
    def __init__(self, column_normalizer,
                 equivalence_dict: Optional[dict] = None):
        self.normalizer = column_normalizer
        self.equivalence_dict = equivalence_dict or {}

    def match_columns(self, source_columns: list[ColumnInfo],
                      target_columns: list[str],
                      source_file: str) -> list[ColumnMapping]:
        mappings: list[ColumnMapping] = []
        used_targets: set[str] = set()
        for src_col in source_columns:
            src_name = src_col.original_name
            src_norm = self.normalizer.normalize(src_name)
            best_target, score, match_type = self.get_best_match(
                src_name, target_columns
            )
            if best_target and best_target in used_targets:
                score = score * 0.85
                match_type = self._classify_score(score)
            if best_target:
                used_targets.add(best_target)
            mapping = ColumnMapping(
                source_file=source_file,
                source_column=src_name,
                source_column_index=src_col.index,
                target_column=best_target or "",
                confidence=round(score, 2),
                match_type=match_type,
                action=ACTION_KEEP_COLUMN,
                merge_with=best_target if match_type in ("strong", "probable") else None,
                suggested=True,
                explanation=self.generate_explanation(src_name, best_target or "(sin coincidencia)", score),
            )
            mappings.append(mapping)
        return mappings

    def match_all_to_all(self, all_columns: dict) -> list[ColumnMapping]:
        if not all_columns:
            return []
        canonical = self.find_canonical_columns(all_columns)
        all_mappings: list[ColumnMapping] = []
        for file_name, columns in all_columns.items():
            file_mappings = self.match_columns(columns, canonical, file_name)
            for m in file_mappings:
                if m.target_column not in canonical and m.confidence >= CONFIDENCE_WEAK:
                    m.match_type = "extra"
                    m.action = ACTION_KEEP_COLUMN
                    m.suggested = True
            all_mappings.extend(file_mappings)
        return all_mappings

    def find_canonical_columns(self, all_columns: dict) -> list[str]:
        if not all_columns:
            return []
        reference_file = max(all_columns.keys(), key=lambda f: len(all_columns[f]))
        canonical = [col.original_name for col in all_columns[reference_file]]
        for file_name, columns in all_columns.items():
            if file_name == reference_file:
                continue
            for col in columns:
                best, score, _ = self.get_best_match(col.original_name, canonical)
                if score < CONFIDENCE_WEAK:
                    canonical.append(col.original_name)
        return canonical

    def calculate_similarity(self, name1: str, name2: str) -> float:
        n1 = self.normalizer.normalize(name1)
        n2 = self.normalizer.normalize(name2)
        if not n1 or not n2:
            return 0.0
        if n1 == n2:
            return 100.0
        if self._apply_equivalence_check(n1, n2):
            return 95.0
        ratio = fuzz.ratio(n1, n2)
        partial = fuzz.partial_ratio(n1, n2)
        token_sort = fuzz.token_sort_ratio(n1, n2)
        token_set = fuzz.token_set_ratio(n1, n2)
        combined = 0.3 * ratio + 0.2 * partial + 0.25 * token_sort + 0.25 * token_set
        return round(combined, 2)

    def get_best_match(self, source_col: str, target_cols: list[str]) -> tuple:
        if not target_cols:
            return (None, 0.0, "distinct")
        best_target = None
        best_score = 0.0
        for target in target_cols:
            score = self.calculate_similarity(source_col, target)
            if score > best_score:
                best_score = score
                best_target = target
        match_type = self._classify_score(best_score)
        return (best_target, best_score, match_type)

    def _classify_score(self, score: float) -> str:
        if score >= CONFIDENCE_STRONG:
            return "strong"
        elif score >= CONFIDENCE_PROBABLE:
            return "probable"
        elif score >= CONFIDENCE_WEAK:
            return "weak"
        else:
            return "distinct"

    def generate_explanation(self, source: str, target: str, score: float) -> str:
        if target == "(sin coincidencia)":
            return f"No se encontró una columna equivalente para '{source}'."
        match_type = self._classify_score(score)
        if match_type == "strong":
            return (
                f"Se recomienda fusionar '{source}' con '{target}' "
                f"porque tienen {score:.0f}% de similitud."
            )
        elif match_type == "probable":
            return (
                f"Es probable que '{source}' corresponda a '{target}' "
                f"({score:.0f}% de similitud). Se sugiere revisar."
            )
        elif match_type == "weak":
            return (
                f"'{source}' podría estar relacionada con '{target}' "
                f"({score:.0f}% de similitud), pero la confianza es baja."
            )
        else:
            return (
                f"No se encontró correspondencia clara para '{source}'. "
                f"La mejor coincidencia fue '{target}' con solo {score:.0f}%."
            )

    def build_mapping_table(self, all_columns: dict) -> list[dict]:
        mappings = self.match_all_to_all(all_columns)
        table = []
        for m in mappings:
            table.append({
                "file": m.source_file,
                "original_column": m.source_column,
                "suggested_column": m.target_column,
                "type": m.match_type,
                "confidence": m.confidence,
                "action": m.action,
                "explanation": m.explanation,
            })
        return table

    def match_against_template(self, source_columns: list[ColumnInfo],
                               template_columns: list[dict]) -> list[ColumnMapping]:
        template_names = [t["name"] for t in template_columns]
        mappings: list[ColumnMapping] = []
        for src_col in source_columns:
            best_target, score, match_type = self.get_best_match(
                src_col.original_name, template_names
            )
            template_info = next(
                (t for t in template_columns if t["name"] == best_target), None
            )
            is_required = template_info.get("required", False) if template_info else False
            action = ACTION_MERGE_COLUMN if match_type in ("strong", "probable") else ACTION_DROP_COLUMN
            mapping = ColumnMapping(
                source_file=src_col.source_file,
                source_column=src_col.original_name,
                source_column_index=src_col.index,
                target_column=best_target or "",
                confidence=round(score, 2),
                match_type=match_type,
                action=action,
                merge_with=best_target if match_type in ("strong", "probable") else None,
                suggested=True,
                explanation=self.generate_explanation(
                    src_col.original_name, best_target or "(sin coincidencia)", score
                ),
            )
            mappings.append(mapping)
        return mappings

    def _apply_equivalence_check(self, name1: str, name2: str) -> bool:
        if not self.equivalence_dict:
            return False
        n1 = self.normalizer.normalize(name1)
        n2 = self.normalizer.normalize(name2)
        for group in self.equivalence_dict.values():
            norm_group = [self.normalizer.normalize(g) for g in group]
            if n1 in norm_group and n2 in norm_group:
                return True
        return False
