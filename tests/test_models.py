"""
Edge case tests for models and utilities.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest
import json
from datetime import datetime
from pathlib import Path

from app.models.file_model import ExcelFileInfo, FileStatus
from app.models.sheet_model import SheetInfo
from app.models.column_model import ColumnInfo, ColumnMapping
from app.models.issue_model import IssueInfo
from app.models.decision_model import Decision, Solution
from app.models.profile_model import MergeProfile, ProfileRule, ProfileTransform, DestinationTemplate, TemplateColumn
from app.models.export_model import ExportConfig, MergeResult


class TestModelsEdgeCases(unittest.TestCase):
    """Edge case tests for data models."""

    def test_file_info_with_issues(self):
        issues = [
            IssueInfo(issue_type="columna_extra", severity="warning",
                     message="Extra column found"),
            IssueInfo(issue_type="fecha_ambigua", severity="error",
                     message="Ambiguous date format")
        ]
        fi = ExcelFileInfo(
            path="/test/file.xlsx", filename="file.xlsx",
            extension=".xlsx", size_bytes=1024,
            issues=issues, status=FileStatus.WARNING
        )
        self.assertEqual(len(fi.issues), 2)
        self.assertEqual(fi.status, FileStatus.WARNING)

    def test_sheet_info_selection(self):
        si = SheetInfo(
            name="Datos", index=0, selected=True,
            header_row=2, rows_count=1000, columns_count=15,
            has_data=True
        )
        self.assertTrue(si.selected)
        self.assertEqual(si.header_row, 2)

    def test_column_info_sample_values(self):
        ci = ColumnInfo(
            original_name="Email",
            normalized_name="email",
            index=0,
            inferred_type="email",
            null_percentage=5.0,
            unique_values=95,
            sample_values=["test@example.com", "user@domain.com", "a@b.c"],
            source_file="file.xlsx",
            source_sheet="Hoja1",
            dtype="object"
        )
        self.assertEqual(ci.sample_values[0], "test@example.com")
        self.assertEqual(ci.null_percentage, 5.0)

    def test_column_mapping_merge(self):
        cm = ColumnMapping(
            source_file="f1.xlsx",
            source_column="N\u00ba Factura",
            source_column_index=2,
            target_column="Numero factura",
            confidence=94.5,
            match_type="strong",
            action="merge",
            merge_with="Numero factura",
            accepted=True,
            suggested=True,
            explanation="94% de similitud con 'Numero factura'"
        )
        self.assertEqual(cm.action, "merge")
        self.assertEqual(cm.merge_with, "Numero factura")
        self.assertGreater(cm.confidence, 90)

    def test_profile_with_transforms(self):
        mp = MergeProfile(
            name="Clientes Monthly",
            description="Monthly client merge",
            rules=[
                ProfileRule(source_column="Nombre Cliente", target_column="Nombre", action="keep"),
                ProfileRule(source_column="CIF/NIF", target_column="Documento", action="keep"),
                ProfileRule(source_column="Movil", target_column="Telefono", action="keep"),
            ],
            transformations=[
                ProfileTransform(column="Documento", action="uppercase"),
                ProfileTransform(column="Nombre", action="titlecase"),
            ],
            merge_mode="complete",
            add_audit_columns=True,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        self.assertEqual(len(mp.rules), 3)
        self.assertEqual(len(mp.transformations), 2)

    def test_export_config_defaults(self):
        config = ExportConfig(
            output_path="output.xlsx",
            format="xlsx",
            merge_mode="complete",
            add_audit_columns=True,
            include_report=True
        )
        self.assertEqual(config.format, "xlsx")
        self.assertFalse(config.save_profile)

    def test_merge_result_stats(self):
        result = MergeResult(
            success=True,
            output_file="output.xlsx",
            total_rows=8421,
            total_columns=12,
            files_processed=3,
            files_excluded=1,
            sheets_used=3,
            issues_found=15,
            issues_resolved=12,
            transformations_applied=4,
            columns_kept=10,
            columns_dropped=2,
            columns_renamed=4,
            columns_merged=0,
            columns_created=0,
            elapsed_seconds=2.5,
            errors=[],
            warnings=["Duplicate column 'Nombre' in file2"]
        )
        self.assertTrue(result.success)
        self.assertEqual(result.total_rows, 8421)
        self.assertEqual(len(result.warnings), 1)

    def test_template_column_validation(self):
        tc = TemplateColumn(
            name="Email",
            required=True,
            data_type="email",
            description="Correo electronico del cliente",
            validations=["email", "required"],
            default_value=None
        )
        self.assertTrue(tc.required)
        self.assertIn("email", tc.validations)

    def test_decision_with_multiple_solutions(self):
        decision = Decision(
            issue_id="123",
            issue_type="columna_extra",
            source_file="f1.xlsx",
            source_sheet="Datos",
            source_column="Web",
            solutions=[
                Solution(action="keep", recommended=True, confidence=80,
                        description="Mantener como columna independiente"),
                Solution(action="drop", recommended=False, confidence=20,
                        description="Eliminar esta columna"),
            ],
            chosen_action="keep",
            accepted=True,
            explanation="La columna 'Web' solo aparece en un archivo"
        )
        self.assertEqual(len(decision.solutions), 2)
        self.assertTrue(decision.accepted)
        self.assertEqual(decision.chosen_action, "keep")

    def test_model_json_serialization(self):
        """Test that models can be serialized to JSON."""
        fi = ExcelFileInfo(
            path="/test/file.xlsx", filename="file.xlsx",
            extension=".xlsx", size_bytes=1024,
            status=FileStatus.READ_OK
        )
        data = fi.model_dump(mode="json")
        self.assertIsInstance(data, dict)
        self.assertEqual(data["filename"], "file.xlsx")

        json_str = json.dumps(data)
        restored = json.loads(json_str)
        self.assertEqual(restored["status"], "read_ok")


class TestProfileSerialization(unittest.TestCase):
    """Test profile serialization/deserialization."""

    def test_profile_json_roundtrip(self):
        profile = MergeProfile(
            name="Test",
            description="Test profile",
            rules=[
                ProfileRule(source_column="src1", target_column="tgt1"),
                ProfileRule(source_column="src2", target_column="tgt2", transformation="uppercase"),
            ],
            merge_mode="vertical"
        )

        data = profile.model_dump(mode="json")

        restored = MergeProfile.model_validate(data)

        self.assertEqual(restored.name, profile.name)
        self.assertEqual(len(restored.rules), len(profile.rules))
        rule = restored.rules[1]
        if isinstance(rule, dict):
            self.assertEqual(rule.get("transformation"), "uppercase")
        else:
            self.assertEqual(rule.transformation, "uppercase")


if __name__ == "__main__":
    unittest.main(verbosity=2)
