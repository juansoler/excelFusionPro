import json
import os
from datetime import datetime
from typing import Optional

import pandas as pd

from app.models.profile_model import DestinationTemplate, TemplateColumn
from app.utils.paths import get_templates_dir
from app.utils.strings import slugify


class TemplateManager:
    """
    Manages destination templates.
    Templates define the desired final structure for merged data.
    """

    def __init__(self, templates_dir: Optional[str] = None):
        self.templates_dir = templates_dir or str(get_templates_dir())
        os.makedirs(self.templates_dir, exist_ok=True)

    def create_template(self, name: str, description: str,
                        columns: list[dict]) -> DestinationTemplate:
        template_cols = []
        for col in columns:
            if isinstance(col, TemplateColumn):
                template_cols.append(col)
            else:
                template_cols.append(TemplateColumn(
                    name=col.get("name", ""),
                    required=col.get("required", False),
                    data_type=col.get("data_type", "text"),
                    description=col.get("description", ""),
                    validations=col.get("validations", []),
                    default_value=col.get("default_value"),
                ))

        return DestinationTemplate(
            name=name,
            description=description,
            columns=template_cols,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

    def save_template(self, template: DestinationTemplate) -> str:
        now = datetime.now()
        if template.created_at is None:
            template.created_at = now
        template.updated_at = now

        filename = self._sanitize_filename(template.name) + ".json"
        filepath = os.path.join(self.templates_dir, filename)

        data = template.model_dump(mode="json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)

        return filepath

    def load_template(self, name_or_path: str) -> DestinationTemplate:
        filepath = self._resolve_path(name_or_path)

        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Template not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        data.setdefault("columns", [])

        if data.get("columns"):
            data["columns"] = [
                TemplateColumn(**c) if isinstance(c, dict) else c for c in data["columns"]
            ]

        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at"):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])

        return DestinationTemplate(**data)

    def list_templates(self) -> list[dict]:
        results = []
        if not os.path.isdir(self.templates_dir):
            return results

        for fname in sorted(os.listdir(self.templates_dir)):
            if not fname.endswith(".json"):
                continue
            filepath = os.path.join(self.templates_dir, fname)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError):
                continue

            results.append({
                "name": data.get("name", fname.replace(".json", "")),
                "description": data.get("description", ""),
                "column_count": len(data.get("columns", [])),
                "filepath": filepath,
            })

        return results

    def delete_template(self, name: str) -> bool:
        filepath = self._resolve_path(name)
        if os.path.isfile(filepath):
            os.remove(filepath)
            return True
        return False

    def export_template(self, name: str, output_path: str) -> str:
        filepath = self._resolve_path(name)
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Template not found: {filepath}")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(filepath, "r", encoding="utf-8") as src:
            content = src.read()
        with open(output_path, "w", encoding="utf-8") as dst:
            dst.write(content)

        return output_path

    def import_template(self, filepath: str) -> DestinationTemplate:
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Import file not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        data.setdefault("columns", [])

        if data.get("columns"):
            data["columns"] = [
                TemplateColumn(**c) if isinstance(c, dict) else c for c in data["columns"]
            ]

        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at"):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])

        template = DestinationTemplate(**data)
        self.save_template(template)
        return template

    def import_from_excel(self, filepath: str, sheet_name=0,
                          header_row: int = 0) -> DestinationTemplate:
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Excel file not found: {filepath}")

        df = pd.read_excel(filepath, sheet_name=sheet_name, header=header_row, nrows=1)
        name = os.path.splitext(os.path.basename(filepath))[0]

        columns = []
        for col_name in df.columns:
            col_str = str(col_name).strip()
            if col_str.startswith("Unnamed:"):
                continue
            columns.append(TemplateColumn(
                name=col_str,
                required=False,
                data_type="text",
                description="",
            ))

        return DestinationTemplate(
            name=name,
            description=f"Template generated from {os.path.basename(filepath)}",
            columns=columns,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

    def validate_against_template(self, df: pd.DataFrame,
                                  template: DestinationTemplate) -> dict:
        template_columns = {col.name: col for col in template.columns}
        df_columns = set(df.columns)

        missing_required = []
        extra_columns = []
        type_mismatches = []

        for tc in template.columns:
            if tc.required and tc.name not in df_columns:
                missing_required.append(tc.name)

        for col_name in df_columns:
            if col_name not in template_columns:
                extra_columns.append(col_name)

        for col_name in df_columns & set(template_columns):
            tc = template_columns[col_name]
            if tc.data_type and tc.data_type != "text":
                series = df[col_name].dropna()
                if len(series) == 0:
                    continue
                inferred = self._infer_series_type(series)
                if inferred != tc.data_type:
                    type_mismatches.append({
                        "column": col_name,
                        "expected": tc.data_type,
                        "found": inferred,
                    })

        return {
            "valid": len(missing_required) == 0,
            "missing_required": missing_required,
            "extra_columns": extra_columns,
            "type_mismatches": type_mismatches,
        }

    def get_template_columns(self, template: DestinationTemplate) -> list[dict]:
        return [
            {
                "name": col.name,
                "required": col.required,
                "data_type": col.data_type,
                "description": col.description,
                "validations": col.validations,
                "default_value": col.default_value,
            }
            for col in template.columns
        ]

    def edit_template(self, name: str, updates: dict) -> DestinationTemplate:
        template = self.load_template(name)

        if "name" in updates:
            template.name = updates["name"]
        if "description" in updates:
            template.description = updates["description"]
        if "columns" in updates:
            cols = updates["columns"]
            template.columns = [
                TemplateColumn(**c) if isinstance(c, dict) else c for c in cols
            ]

        template.updated_at = datetime.now()
        self.save_template(template)
        return template

    def duplicate_template(self, name: str, new_name: str) -> DestinationTemplate:
        template = self.load_template(name)
        template.name = new_name
        template.created_at = datetime.now()
        template.updated_at = datetime.now()
        self.save_template(template)
        return template

    def _sanitize_filename(self, name: str) -> str:
        slug = slugify(name)
        return slug if slug else "template"

    def _resolve_path(self, name_or_path: str) -> str:
        if os.path.isabs(name_or_path) and os.path.isfile(name_or_path):
            return name_or_path
        if name_or_path.endswith(".json"):
            return os.path.join(self.templates_dir, name_or_path)
        filename = self._sanitize_filename(name_or_path) + ".json"
        return os.path.join(self.templates_dir, filename)

    def _infer_series_type(self, series) -> str:
        if pd.api.types.is_integer_dtype(series):
            return "integer"
        if pd.api.types.is_float_dtype(series):
            return "float"
        if pd.api.types.is_bool_dtype(series):
            return "boolean"
        if pd.api.types.is_datetime64_any_dtype(series):
            return "date"
        return "text"
