from typing import Optional
import uuid

from app.config.constants import *
from app.models.issue_model import IssueInfo
from app.models.decision_model import Decision, Solution
from app.models.column_model import ColumnInfo, ColumnMapping
from app.models.file_model import ExcelFileInfo, FileStatus

ISSUE_FILE_CORRUPT = globals().get("ISSUE_FILE_CORRUPT", "FILE_CORRUPT")
ISSUE_SHEET_EMPTY = globals().get("ISSUE_SHEET_EMPTY", "SHEET_EMPTY")
ISSUE_NO_HEADERS = globals().get("ISSUE_NO_HEADERS", "NO_HEADERS")
ISSUE_DUPLICATE_HEADERS = globals().get("ISSUE_DUPLICATE_HEADERS", "DUPLICATE_HEADERS")
ISSUE_MIXED_TYPES = globals().get("ISSUE_MIXED_TYPES", "MIXED_TYPES")
ISSUE_INVALID_VALUES = globals().get("ISSUE_INVALID_VALUES", "INVALID_VALUES")
ISSUE_DUPLICATE_ROWS = globals().get("ISSUE_DUPLICATE_ROWS", "DUPLICATE_ROWS")
ISSUE_FORMULA_ERROR = globals().get("ISSUE_FORMULA_ERROR", "FORMULA_ERROR")
ISSUE_FILE_NOT_COMPATIBLE = globals().get("ISSUE_FILE_NOT_COMPATIBLE", "FILE_NOT_COMPATIBLE")
ISSUE_FILE_EMPTY = globals().get("ISSUE_FILE_EMPTY", "FILE_EMPTY")
ISSUE_FILE_TOO_LARGE = globals().get("ISSUE_FILE_TOO_LARGE", "FILE_TOO_LARGE")
ISSUE_PROTECTED_SHEET = globals().get("ISSUE_PROTECTED_SHEET", "PROTECTED_SHEET")
ISSUE_MERGED_CELLS = globals().get("ISSUE_MERGED_CELLS", "MERGED_CELLS")
ISSUE_HIDDEN_ROWS = globals().get("ISSUE_HIDDEN_ROWS", "HIDDEN_ROWS")
ISSUE_HIDDEN_COLUMNS = globals().get("ISSUE_HIDDEN_COLUMNS", "HIDDEN_COLUMNS")
ISSUE_MISSING_KEY_COLUMN = globals().get("ISSUE_MISSING_KEY_COLUMN", "MISSING_KEY_COLUMN")
ISSUE_DATA_LOSS_RISK = globals().get("ISSUE_DATA_LOSS_RISK", "DATA_LOSS_RISK")


class DecisionEngine:
    def __init__(self):
        self._solution_generators = {
            ISSUE_INVALID_VALUES: self._generate_solutions_for_column_extra,
            ISSUE_DUPLICATE_HEADERS: self._generate_solutions_for_column_duplicate,
            ISSUE_NO_HEADERS: self._generate_solutions_for_empty_headers,
            ISSUE_SHEET_EMPTY: self._generate_solutions_for_empty_sheet,
            ISSUE_MIXED_TYPES: self._generate_solutions_for_type_incompatible,
            ISSUE_FORMULA_ERROR: self._generate_solutions_for_numeric_with_text,
            ISSUE_FILE_CORRUPT: self._generate_solutions_for_file_issues,
            ISSUE_FILE_NOT_COMPATIBLE: self._generate_solutions_for_file_issues,
            ISSUE_FILE_EMPTY: self._generate_solutions_for_file_issues,
            ISSUE_FILE_TOO_LARGE: self._generate_solutions_for_file_issues,
            ISSUE_PROTECTED_SHEET: self._generate_solutions_for_file_issues,
            ISSUE_MERGED_CELLS: self._generate_solutions_for_file_issues,
        }

    def analyze_issue(self, issue: IssueInfo, context: dict) -> Decision:
        issue_type = issue.issue_type
        generator = self._solution_generators.get(issue_type, self._generate_generic_solutions)
        solutions = generator(issue, context)

        best_solution = None
        best_conf = 0.0
        for sol in solutions:
            if sol.recommended and sol.confidence > best_conf:
                best_conf = sol.confidence
                best_solution = sol
        if best_solution is None and solutions:
            best_solution = solutions[0]

        explanation = self._build_explanation(issue, best_solution)

        return Decision(
            issue_id=issue.issue_id,
            issue_type=issue.issue_type,
            source_file=issue.file,
            source_sheet=issue.sheet,
            source_column=issue.column,
            target_column=best_solution.params.get("target_column") if best_solution and best_solution.params else None,
            solutions=solutions,
            chosen_action=None,
            chosen_params=None,
            accepted=False,
            user_modified=False,
            explanation=explanation,
            confidence=best_conf,
        )

    def analyze_all_issues(self, issues: list[IssueInfo], context: dict) -> list[Decision]:
        return [self.analyze_issue(issue, context) for issue in issues]

    def apply_decision(self, decision: Decision,
                       dataframes: dict) -> dict:
        if not decision.accepted or not decision.chosen_action:
            return dataframes
        action = decision.chosen_action
        params = decision.chosen_params or {}
        updated = dict(dataframes)
        source_file = decision.source_file
        source_sheet = decision.source_sheet
        source_col = decision.source_column
        target_col = decision.target_column

        if action == ACTION_DROP_COLUMN:
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if source_col and source_col in df.columns:
                        updated[(fname, sname)] = df.drop(columns=[source_col])

        elif action == ACTION_RENAME_COLUMN:
            new_name = params.get("new_name", target_col or source_col)
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if source_col and source_col in df.columns:
                        updated[(fname, sname)] = df.rename(columns={source_col: new_name})

        elif action == ACTION_MERGE_COLUMN:
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if source_col and target_col and source_col in df.columns:
                        if target_col in df.columns:
                            df[target_col] = df[target_col].combine_first(df[source_col])
                            df = df.drop(columns=[source_col])
                        else:
                            df = df.rename(columns={source_col: target_col})
                        updated[(fname, sname)] = df

        elif action == ACTION_FILL_DEFAULT:
            fill_value = params.get("value", "")
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if source_col and source_col in df.columns:
                        df[source_col] = df[source_col].fillna(fill_value)
                        updated[(fname, sname)] = df

        elif action == ACTION_APPLY_TRANSFORM:
            transform_type = params.get("transform_type", "")
            transform_params = params.get("transform_params", {})
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if source_col and source_col in df.columns:
                        from app.core.merge_engine import MergeEngine
                        me = MergeEngine()
                        updated[(fname, sname)] = me.apply_transformations(
                            df, [{
                                "column": source_col,
                                "action": transform_type,
                                "params": transform_params,
                            }]
                        )

        elif action == ACTION_EXCLUDE_FILE:
            keys_to_remove = [
                k for k in updated
                if k[0] == source_file
            ]
            for k in keys_to_remove:
                del updated[k]

        elif action == ACTION_EXCLUDE_SHEET:
            key = (source_file, source_sheet)
            if key in updated:
                del updated[key]

        elif action == ACTION_EXCLUDE_ROWS:
            rows_to_remove = params.get("row_indices", [])
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if rows_to_remove:
                        keep_mask = ~df.index.isin(rows_to_remove)
                        updated[(fname, sname)] = df[keep_mask].reset_index(drop=True)

        elif action == ACTION_CONVERT_TYPE:
            target_type = params.get("target_type", "text")
            for (fname, sname), df in list(updated.items()):
                if fname == source_file and (not source_sheet or sname == source_sheet):
                    if source_col and source_col in df.columns:
                        try:
                            if target_type in ("integer", "int"):
                                df[source_col] = pd.to_numeric(df[source_col], errors="coerce").astype("Int64")
                            elif target_type in ("float", "decimal", "number"):
                                df[source_col] = pd.to_numeric(df[source_col].astype(str).str.replace(",", "."), errors="coerce")
                            elif target_type == "date":
                                import pandas as pd
                                df[source_col] = pd.to_datetime(df[source_col], errors="coerce")
                            elif target_type == "text":
                                df[source_col] = df[source_col].astype(str)
                            updated[(fname, sname)] = df
                        except Exception:
                            pass

        return updated

    def apply_all_decisions(self, decisions: list[Decision],
                            dataframes: dict) -> tuple:
        updated = dict(dataframes)
        applied_count = 0
        skipped_count = 0
        errors = []
        for decision in decisions:
            if not decision.accepted:
                skipped_count += 1
                continue
            try:
                updated = self.apply_decision(decision, updated)
                applied_count += 1
            except Exception as exc:
                errors.append({
                    "issue_id": decision.issue_id,
                    "error": str(exc),
                    "source_file": decision.source_file,
                    "source_column": decision.source_column,
                })
                skipped_count += 1
        return updated, applied_count, skipped_count, errors

    def auto_accept_high_confidence(self, decisions: list[Decision],
                                    threshold: float = 90.0) -> list[Decision]:
        updated = []
        for decision in decisions:
            if not decision.accepted and decision.confidence >= threshold:
                recommended = [
                    s for s in decision.solutions if s.recommended and s.confidence >= threshold
                ]
                if recommended:
                    best = max(recommended, key=lambda s: s.confidence)
                    decision.accepted = True
                    decision.chosen_action = best.action
                    decision.chosen_params = best.params
            updated.append(decision)
        return updated

    def _generate_solutions_for_column_extra(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        file_name = issue.file
        all_columns = context.get("all_columns", {})
        column_matcher = context.get("column_matcher")
        similar_columns = []
        for other_file, cols in all_columns.items():
            if other_file == file_name:
                continue
            for col in cols:
                if column_matcher:
                    score = column_matcher.calculate_similarity(column or "", col.original_name)
                    if score >= 50:
                        similar_columns.append((col.original_name, score, other_file))
        similar_columns.sort(key=lambda x: x[1], reverse=True)
        solutions = []
        if similar_columns:
            best_col, best_score, best_file = similar_columns[0]
            solutions.append(
                Solution(
                    action=ACTION_MERGE_COLUMN,
                    recommended=True,
                    confidence=min(best_score, 92),
                    description=f"Fusionar columna '{column}' con '{best_col}' del archivo '{best_file}'.",
                    params={"target_column": best_col, "merge_with": best_col},
                )
            )
        solutions.append(
            Solution(
                action=ACTION_KEEP_COLUMN,
                recommended=not similar_columns,
                confidence=70,
                description=f"Mantener la columna '{column}' como columna adicional.",
                params={"target_column": column},
            )
        )
        solutions.append(
            Solution(
                action=ACTION_DROP_COLUMN,
                recommended=False,
                confidence=30,
                description=f"Descartar la columna '{column}' por no tener correspondencia.",
                params={"target_column": column},
            )
        )
        return solutions

    def _generate_solutions_for_column_missing(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_CREATE_COLUMN,
                recommended=True,
                confidence=95,
                description=f"Crear columna vacía '{column}' en los archivos que no la tienen.",
                params={"target_column": column},
            ),
            Solution(
                action=ACTION_FILL_DEFAULT,
                recommended=False,
                confidence=60,
                description=f"Rellenar con valor por defecto la columna '{column}' donde falte.",
                params={"target_column": column, "value": ""},
            ),
        ]
        return solutions

    def _generate_solutions_for_column_similar(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_MERGE_COLUMN,
                recommended=True,
                confidence=85,
                description=f"Unificar columna similar '{column}' con la columna canónica.",
                params={"target_column": column},
            ),
            Solution(
                action=ACTION_KEEP_COLUMN,
                recommended=False,
                confidence=40,
                description=f"Mantener '{column}' como columna separada.",
                params={"target_column": column},
            ),
            Solution(
                action=ACTION_DROP_COLUMN,
                recommended=False,
                confidence=20,
                description=f"Eliminar '{column}'.",
                params={"target_column": column},
            ),
        ]
        return solutions

    def _generate_solutions_for_column_duplicate(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_RENAME_COLUMN,
                recommended=True,
                confidence=90,
                description=f"Renombrar columna duplicada '{column}' para hacerla única.",
                params={"new_name": f"{column}_2", "target_column": column},
            ),
            Solution(
                action=ACTION_MERGE_COLUMN,
                recommended=True,
                confidence=85,
                description=f"Fusionar columna duplicada '{column}' con su homóloga.",
                params={"target_column": column},
            ),
            Solution(
                action=ACTION_DROP_COLUMN,
                recommended=False,
                confidence=25,
                description=f"Eliminar columna duplicada '{column}'.",
                params={"target_column": column},
            ),
        ]
        return solutions

    def _generate_solutions_for_type_incompatible(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_CONVERT_TYPE,
                recommended=True,
                confidence=80,
                description=f"Convertir tipo de datos en columna '{column}' para unificar.",
                params={"target_column": column, "target_type": "text"},
            ),
            Solution(
                action=ACTION_APPLY_TRANSFORM,
                recommended=False,
                confidence=55,
                description=f"Aplicar transformación para limpiar columna '{column}'.",
                params={"target_column": column, "transform_type": "trim", "transform_params": {}},
            ),
            Solution(
                action=ACTION_DROP_COLUMN,
                recommended=False,
                confidence=15,
                description=f"Eliminar columna '{column}' con tipos incompatibles.",
                params={"target_column": column},
            ),
        ]
        return solutions

    def _generate_solutions_for_date_ambiguous(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_APPLY_TRANSFORM,
                recommended=True,
                confidence=85,
                description=f"Normalizar formato de fecha en columna '{column}'.",
                params={"target_column": column, "transform_type": "convert_date", "transform_params": {"format": "%Y-%m-%d"}},
            ),
            Solution(
                action=ACTION_CONVERT_TYPE,
                recommended=False,
                confidence=65,
                description=f"Convertir columna '{column}' a tipo fecha.",
                params={"target_column": column, "target_type": "date"},
            ),
        ]
        return solutions

    def _generate_solutions_for_numeric_with_text(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_APPLY_TRANSFORM,
                recommended=True,
                confidence=82,
                description=f"Limpiar columna '{column}' extrayendo valores numéricos o corrigiendo errores.",
                params={"target_column": column, "transform_type": "convert_comma_decimal", "transform_params": {}},
            ),
            Solution(
                action=ACTION_CONVERT_TYPE,
                recommended=False,
                confidence=60,
                description=f"Convertir columna '{column}' a texto para preservar datos mixtos.",
                params={"target_column": column, "target_type": "text"},
            ),
            Solution(
                action=ACTION_EXCLUDE_ROWS,
                recommended=False,
                confidence=30,
                description=f"Excluir filas con errores en la columna '{column}'.",
                params={"target_column": column},
            ),
        ]
        return solutions

    def _generate_solutions_for_empty_sheet(self, issue: IssueInfo, context: dict) -> list[Solution]:
        file_name = issue.file
        sheet_name = issue.sheet
        solutions = [
            Solution(
                action=ACTION_EXCLUDE_SHEET,
                recommended=True,
                confidence=98,
                description=f"Excluir la hoja vacía '{sheet_name}' del archivo '{file_name}'.",
                params={"file": file_name, "sheet": sheet_name},
            ),
        ]
        return solutions

    def _generate_solutions_for_empty_headers(self, issue: IssueInfo, context: dict) -> list[Solution]:
        column = issue.column
        solutions = [
            Solution(
                action=ACTION_RENAME_COLUMN,
                recommended=True,
                confidence=95,
                description=f"Asignar un nombre a la columna sin cabecera (índice {column}).",
                params={"new_name": f"Columna_{column}", "target_column": f"Columna_{column}"},
            ),
            Solution(
                action=ACTION_DROP_COLUMN,
                recommended=False,
                confidence=15,
                description=f"Eliminar columna sin nombre (índice {column}).",
                params={"target_column": column},
            ),
        ]
        return solutions

    def _generate_solutions_for_file_issues(self, issue: IssueInfo, context: dict) -> list[Solution]:
        file_name = issue.file
        solutions = []
        if issue.issue_type == ISSUE_FILE_CORRUPT:
            solutions.append(
                Solution(
                    action=ACTION_EXCLUDE_FILE,
                    recommended=True,
                    confidence=99,
                    description=f"Excluir archivo corrupto '{file_name}'. No se puede procesar.",
                    params={"file": file_name},
                )
            )
        elif issue.issue_type == ISSUE_PROTECTED_SHEET:
            solutions.append(
                Solution(
                    action=ACTION_EXCLUDE_FILE,
                    recommended=True,
                    confidence=95,
                    description=f"Excluir archivo protegido '{file_name}'. Requiere contraseña.",
                    params={"file": file_name},
                )
            )
        elif issue.issue_type in (ISSUE_FILE_NOT_COMPATIBLE, ISSUE_FILE_TOO_LARGE):
            solutions.append(
                Solution(
                    action=ACTION_EXCLUDE_FILE,
                    recommended=True,
                    confidence=97,
                    description=f"Excluir archivo '{file_name}': {issue.message}",
                    params={"file": file_name},
                )
            )
        elif issue.issue_type == ISSUE_FILE_EMPTY:
            solutions.append(
                Solution(
                    action=ACTION_EXCLUDE_FILE,
                    recommended=True,
                    confidence=100,
                    description=f"Excluir archivo vacío '{file_name}'.",
                    params={"file": file_name},
                )
            )
        elif issue.issue_type == ISSUE_MERGED_CELLS:
            solutions.append(
                Solution(
                    action=ACTION_APPLY_TRANSFORM,
                    recommended=True,
                    confidence=88,
                    description=f"Aplicar transformación para manejar celdas combinadas en '{file_name}'.",
                    params={"file": file_name, "transform_type": "fill_empty", "transform_params": {}},
                )
            )
        else:
            solutions.append(
                Solution(
                    action=ACTION_ACCEPT_SUGGESTION,
                    recommended=True,
                    confidence=75,
                    description=f"Aceptar sugerencia para '{file_name}': {issue.suggested_action or 'Revisar manualmente'}",
                    params={"file": file_name},
                )
            )
        return solutions

    def _generate_generic_solutions(self, issue: IssueInfo, context: dict) -> list[Solution]:
        solutions = []
        if issue.suggested_action:
            solutions.append(
                Solution(
                    action=ACTION_ACCEPT_SUGGESTION,
                    recommended=True,
                    confidence=75,
                    description=f"Aceptar sugerencia: {issue.suggested_action}",
                    params=issue.suggested_params or {},
                )
            )
        if issue.column:
            solutions.append(
                Solution(
                    action=ACTION_APPLY_TRANSFORM,
                    recommended=False,
                    confidence=50,
                    description=f"Intentar corregir automáticamente '{issue.column}'.",
                    params={"target_column": issue.column, "transform_type": "trim", "transform_params": {}},
                )
            )
            solutions.append(
                Solution(
                    action=ACTION_DROP_COLUMN,
                    recommended=False,
                    confidence=20,
                    description=f"Eliminar columna '{issue.column}' si no es necesaria.",
                    params={"target_column": issue.column},
                )
            )
        else:
            solutions.append(
                Solution(
                    action=ACTION_ACCEPT_SUGGESTION,
                    recommended=True,
                    confidence=70,
                    description=f"Revisar manualmente: '{issue.message}'.",
                    params={},
                )
            )
        return solutions

    def re_evaluate_after_changes(self, decisions: list[Decision],
                                  updated_context: dict) -> list[Decision]:
        new_decisions = []
        for decision in decisions:
            if decision.chosen_action and not decision.accepted:
                new_decision = self.analyze_issue(
                    IssueInfo(
                        issue_id=decision.issue_id,
                        issue_type=decision.issue_type,
                        file=decision.source_file,
                        sheet=decision.source_sheet,
                        column=decision.source_column,
                        message=decision.explanation,
                    ),
                    updated_context,
                )
                new_decision.chosen_action = decision.chosen_action
                new_decision.chosen_params = decision.chosen_params
                new_decision.user_modified = decision.user_modified
                new_decisions.append(new_decision)
            else:
                new_decisions.append(decision)
        return new_decisions

    def get_unresolved_decisions(self, decisions: list[Decision]) -> list[Decision]:
        return [d for d in decisions if not d.accepted]

    def get_summary(self, decisions: list[Decision]) -> dict:
        summary = {
            "total": len(decisions),
            "accepted": 0,
            "pending": 0,
            "by_action": {},
            "by_issue_type": {},
            "average_confidence": 0.0,
            "high_confidence_count": 0,
        }
        total_conf = 0.0
        for d in decisions:
            total_conf += d.confidence
            if d.confidence >= 90:
                summary["high_confidence_count"] += 1
            if d.accepted:
                summary["accepted"] += 1
            else:
                summary["pending"] += 1
            action = d.chosen_action or "sin_accion"
            summary["by_action"][action] = summary["by_action"].get(action, 0) + 1
            itype = d.issue_type or "desconocido"
            summary["by_issue_type"][itype] = summary["by_issue_type"].get(itype, 0) + 1
        if summary["total"] > 0:
            summary["average_confidence"] = round(total_conf / summary["total"], 2)
        return summary

    def _build_explanation(self, issue: IssueInfo, solution: Optional[Solution]) -> str:
        if solution and solution.recommended:
            return (
                f"Problema: {issue.message}\n"
                f"Solución recomendada: {solution.description}"
            )
        elif solution:
            return (
                f"Problema: {issue.message}\n"
                f"Solución propuesta: {solution.description}"
            )
        else:
            return f"Problema: {issue.message}\nNo se encontraron soluciones automáticas."
