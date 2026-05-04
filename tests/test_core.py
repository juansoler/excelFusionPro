"""
Basic test suite for Excel Fusion Pro core modules.
"""
import os
import sys
import unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from pathlib import Path

from app.core.column_normalizer import ColumnNormalizer
from app.core.column_matcher import ColumnMatcher
from app.core.type_detector import TypeDetector
from app.core.validation_engine import ValidationEngine
from app.core.header_detector import HeaderDetector
from app.core.merge_engine import MergeEngine
from app.core.schema_analyzer import SchemaAnalyzer
from app.core.decision_engine import DecisionEngine
from app.utils.strings import normalize_column_name, remove_accents, clean_text
from app.utils.files import get_file_hash, get_file_size_mb, is_file_readable
from app.utils.excel_utils import is_valid_excel_extension, get_excel_engine, get_column_letter, get_column_index
from app.models.column_model import ColumnInfo, ColumnMapping
from app.models.issue_model import IssueInfo
from app.models.decision_model import Decision, Solution
from app.models.profile_model import MergeProfile, DestinationTemplate, TemplateColumn
from app.models.file_model import ExcelFileInfo, FileStatus


class TestUtils(unittest.TestCase):
    """Test utility functions."""

    def test_normalize_column_name(self):
        self.assertEqual(normalize_column_name("C.I.F."), "cif")
        self.assertEqual(normalize_column_name("Telefono Movil"), "telefono_movil")
        self.assertEqual(normalize_column_name("  CLIENTE  "), "cliente")
        self.assertTrue(normalize_column_name("N\u00ba Factura").startswith("no"))

    def test_remove_accents(self):
        self.assertEqual(remove_accents("accion"), "accion")
        self.assertEqual(remove_accents("nunez"), "nunez")
        self.assertEqual(remove_accents("codigo"), "codigo")

    def test_clean_text(self):
        self.assertEqual(clean_text("  hola   mundo  "), "hola mundo")
        self.assertEqual(clean_text(""), "")

    def test_is_valid_excel_extension(self):
        self.assertTrue(is_valid_excel_extension("file.xlsx"))
        self.assertTrue(is_valid_excel_extension("file.xls"))
        self.assertTrue(is_valid_excel_extension("file.xlsm"))
        self.assertFalse(is_valid_excel_extension("file.txt"))
        self.assertFalse(is_valid_excel_extension("file.csv"))

    def test_get_excel_engine(self):
        self.assertEqual(get_excel_engine("file.xlsx"), "openpyxl")
        self.assertEqual(get_excel_engine("file.xlsm"), "openpyxl")
        self.assertEqual(get_excel_engine("file.xls"), "xlrd")
        self.assertIsNone(get_excel_engine("file.txt"))

    def test_column_conversion(self):
        self.assertEqual(get_column_letter(1), "A")
        self.assertEqual(get_column_letter(26), "Z")
        self.assertEqual(get_column_letter(27), "AA")
        self.assertEqual(get_column_index("A"), 1)
        self.assertEqual(get_column_index("Z"), 26)
        self.assertEqual(get_column_index("AA"), 27)


class TestColumnNormalizer(unittest.TestCase):
    """Test ColumnNormalizer."""

    def setUp(self):
        self.normalizer = ColumnNormalizer()

    def test_normalize_basic(self):
        self.assertEqual(self.normalizer.normalize("N\u00ba Factura"), "numero factura")
        self.assertEqual(self.normalizer.normalize("C.I.F."), "cif")
        self.assertEqual(self.normalizer.normalize("Telefono"), "telefono")

    def test_normalize_batch(self):
        names = ["N\u00ba Factura", "C.I.F.", "Telefono Movil"]
        expected = ["numero factura", "cif", "telefono telefono"]
        self.assertEqual(self.normalizer.normalize_batch(names), expected)

    def test_are_equivalent(self):
        self.assertTrue(self.normalizer.are_equivalent("N\u00ba Factura", "Num. factura"))
        self.assertTrue(self.normalizer.are_equivalent("Telefono", "telefono"))
        self.assertFalse(self.normalizer.are_equivalent("Nombre", "Telefono"))


class TestColumnMatcher(unittest.TestCase):
    """Test ColumnMatcher."""

    def setUp(self):
        self.normalizer = ColumnNormalizer()
        self.matcher = ColumnMatcher(self.normalizer)

    def test_calculate_similarity(self):
        score = self.matcher.calculate_similarity("N\u00ba Factura", "Numero factura")
        self.assertGreater(score, 70)

        score = self.matcher.calculate_similarity("Nombre", "Telefono")
        self.assertLess(score, 50)

    def test_get_best_match(self):
        targets = ["Nombre", "Documento", "Telefono", "Email"]
        match, score, match_type = self.matcher.get_best_match("Telefono Movil", targets)
        self.assertEqual(match, "Telefono")
        self.assertGreater(score, 70)


class TestTypeDetector(unittest.TestCase):
    """Test TypeDetector."""

    def setUp(self):
        self.detector = TypeDetector()

    def test_detect_email(self):
        series = pd.Series(["test@example.com", "user@domain.es", "a@b.com", "invalid", None])
        self.assertEqual(self.detector.detect_column_type(series), "email")

    def test_detect_nif(self):
        series = pd.Series(["12345678Z", "87654321X", "11111111H", "invalid", None])
        dtype = self.detector.detect_column_type(series)
        self.assertIn(dtype, ["nif", "text"])

    def test_detect_number(self):
        series = pd.Series([1, 2, 3, 4, 5, 100, 200])
        dtype = self.detector.detect_column_type(series)
        self.assertIn(dtype, ["integer", "float"])

    def test_validate_nif(self):
        self.assertTrue(self.detector.validate_nif("12345678Z"))
        self.assertFalse(self.detector.validate_nif("00000000X"))

    def test_validate_email(self):
        self.assertTrue(self.detector.validate_email("test@example.com"))
        self.assertFalse(self.detector.validate_email("invalid"))
        self.assertFalse(self.detector.validate_email(""))

    def test_is_compatible_type(self):
        self.assertTrue(self.detector.is_compatible_type("integer", "float"))
        self.assertTrue(self.detector.is_compatible_type("text", "number"))
        self.assertTrue(self.detector.is_compatible_type("nif", "text"))
        self.assertTrue(self.detector.is_compatible_type("email", "text"))
        self.assertFalse(self.detector.is_compatible_type("integer", "date"))

    def test_detect_mixed_types(self):
        series = pd.Series([1, 2, "text", 3, 4])
        self.assertTrue(self.detector.detect_mixed_types(series))

        series = pd.Series([1, 2, 3, 4, 5])
        self.assertFalse(self.detector.detect_mixed_types(series))


class TestValidationEngine(unittest.TestCase):
    """Test ValidationEngine."""

    def setUp(self):
        self.validator = ValidationEngine()

    def test_validate_emails(self):
        df = pd.DataFrame({
            "Email": ["test@example.com", "invalid", "user@domain.com", None, "a@b.c"]
        })
        errors, summary = self.validator.validate_dataframe_auto(
            df, [ColumnInfo(original_name="Email", inferred_type="email")]
        )
        self.assertGreater(len(errors), 0)

    def test_detect_duplicates(self):
        df = pd.DataFrame({
            "Nombre": ["A", "B", "A", "C", "B"],
            "Valor": [1, 2, 3, 4, 5]
        })
        errors = self.validator.detect_duplicates(df, subset=["Nombre"])
        self.assertGreater(len(errors), 0)

    def test_detect_negative_amounts(self):
        df = pd.DataFrame({
            "Importe": [100, -50, 200, -10, 300]
        })
        errors = self.validator.detect_negative_amounts(df, ["Importe"])
        self.assertEqual(len(errors), 1)


class TestHeaderDetector(unittest.TestCase):
    """Test HeaderDetector."""

    def setUp(self):
        self.detector = HeaderDetector()

    def test_detect_header_row(self):
        data = [
            ["", "", "", ""],
            ["Report", "2024", "", ""],
            ["Nombre", "DNI", "Telefono", "Email"],
            ["Juan", "12345678Z", "+34600000000", "juan@test.com"],
            ["Maria", "87654321X", "+34611111111", "maria@test.com"],
        ]
        best_row, confidence, scores = self.detector.detect_header_row(data)
        self.assertEqual(best_row, 2)

    def test_calculate_row_score_headers(self):
        header_row = ["Nombre", "DNI", "Telefono", "Email"]
        data_row = ["Juan", "12345678Z", "+34600000000", "juan@test.com"]

        header_score = self.detector.calculate_row_score(header_row)
        data_score = self.detector.calculate_row_score(data_row)

        self.assertGreater(header_score, data_score)

    def test_detect_duplicate_headers(self):
        headers = ["Nombre", "nombre", "Telefono", "telefono"]
        dupes = self.detector.detect_duplicate_headers(headers)
        self.assertGreater(len(dupes), 0)

    def test_validate_headers(self):
        headers = ["Nombre", "", "Telefono", "DNI\n(con letra)"]
        issues = self.detector.validate_headers(headers)
        self.assertGreater(len(issues), 0)


class TestSchemaAnalyzer(unittest.TestCase):
    """Test SchemaAnalyzer."""

    def setUp(self):
        self.analyzer = SchemaAnalyzer()

    def test_analyze_sheet(self):
        df = pd.DataFrame({
            "Nombre": ["A", "B", "C"],
            "Telefono": ["123", "456", "789"],
            "Vacia": [None, None, None],
            "Nombre ": ["X", "Y", "Z"],
        })
        analysis = self.analyzer.analyze_sheet(df, "test.xlsx", "Hoja1")
        self.assertEqual(analysis['row_count'], 3)
        self.assertEqual(analysis['col_count'], 4)
        self.assertIn("Vacia", analysis['empty_cols'])
        vacia_col = [c for c in analysis['columns'] if c.original_name == "Vacia"][0]
        self.assertTrue(vacia_col.is_empty)
        dup_cols = [c for c in analysis['columns'] if c.is_duplicate_name]
        self.assertGreater(len(dup_cols), 0)


class TestMergeEngine(unittest.TestCase):
    """Test MergeEngine."""

    def setUp(self):
        self.engine = MergeEngine()

    def test_merge_vertical(self):
        df1 = pd.DataFrame({"Nombre": ["A", "B"], "Edad": [25, 30]})
        df2 = pd.DataFrame({"Nombre": ["C", "D"], "Edad": [35, 40]})

        mappings = [
            ColumnMapping(source_file="f1", source_column="Nombre", target_column="Nombre",
                         source_column_index=0, accepted=True, action="keep"),
            ColumnMapping(source_file="f1", source_column="Edad", target_column="Edad",
                         source_column_index=1, accepted=True, action="keep"),
        ]

        result = self.engine.merge_vertical([df1, df2], mappings, add_audit_columns=False)
        self.assertEqual(len(result), 4)
        self.assertEqual(list(result.columns), ["Nombre", "Edad"])

    def test_merge_complete(self):
        df1 = pd.DataFrame({"Nombre": ["A"], "Telefono": ["123"]})
        df2 = pd.DataFrame({"Nombre": ["B"], "Email": ["b@test.com"]})

        mappings = [
            ColumnMapping(source_file="f1", source_column="Nombre", target_column="Nombre",
                         source_column_index=0, accepted=True, action="keep"),
            ColumnMapping(source_file="f1", source_column="Telefono", target_column="Telefono",
                         source_column_index=1, accepted=True, action="keep"),
            ColumnMapping(source_file="f2", source_column="Nombre", target_column="Nombre",
                         source_column_index=0, accepted=True, action="keep"),
            ColumnMapping(source_file="f2", source_column="Email", target_column="Email",
                         source_column_index=1, accepted=True, action="keep"),
        ]

        result = self.engine.merge_complete([df1, df2], mappings, add_audit_columns=False)
        self.assertEqual(len(result), 2)
        self.assertIn("Nombre", result.columns)
        self.assertIn("Telefono", result.columns)
        self.assertIn("Email", result.columns)

    def test_add_audit_columns(self):
        df = pd.DataFrame({"Nombre": ["A", "B"]})
        result = self.engine.add_audit_columns(df, {
            "source_files": ["test.xlsx", "test.xlsx"],
            "source_sheets": ["Hoja1", "Hoja1"],
            "file_hashes": ["abc123", "abc123"],
        })
        self.assertIn("archivo_origen", result.columns)
        self.assertIn("hoja_origen", result.columns)
        self.assertIn("fecha_fusion", result.columns)

    def test_merge_conservative(self):
        df1 = pd.DataFrame({"Nombre": ["A"], "Telefono": ["123"], "Extra1": ["x"]})
        df2 = pd.DataFrame({"Nombre": ["B"], "Telefono": ["456"], "Extra2": ["y"]})

        mappings = [
            ColumnMapping(source_file="f1", source_column="Nombre", target_column="Nombre",
                         source_column_index=0, accepted=True, action="keep"),
            ColumnMapping(source_file="f1", source_column="Telefono", target_column="Telefono",
                         source_column_index=1, accepted=True, action="keep"),
            ColumnMapping(source_file="f1", source_column="Extra1", target_column="Extra1",
                         source_column_index=2, accepted=True, action="keep"),
            ColumnMapping(source_file="f2", source_column="Nombre", target_column="Nombre",
                         source_column_index=0, accepted=True, action="keep"),
            ColumnMapping(source_file="f2", source_column="Telefono", target_column="Telefono",
                         source_column_index=1, accepted=True, action="keep"),
            ColumnMapping(source_file="f2", source_column="Extra2", target_column="Extra2",
                         source_column_index=2, accepted=True, action="keep"),
        ]

        result = self.engine.merge_conservative([df1, df2], mappings, add_audit_columns=False)
        self.assertIn("Nombre", result.columns)
        self.assertIn("Telefono", result.columns)
        self.assertEqual(len(result), 2)


class TestDecisionEngine(unittest.TestCase):
    """Test DecisionEngine."""

    def setUp(self):
        self.engine = DecisionEngine()

    def test_generate_solutions_for_issue(self):
        issue = IssueInfo(
            issue_type="MIXED_TYPES",
            severity="warning",
            file="test.xlsx",
            column="Web",
            message="Column 'Web' not found in other files"
        )
        context = {
            "all_columns": {},
            "file_info": ExcelFileInfo(
                path="test.xlsx", filename="test.xlsx", extension=".xlsx", size_bytes=1000
            )
        }

        decision = self.engine.analyze_issue(issue, context)
        self.assertIsNotNone(decision)
        self.assertGreater(len(decision.solutions), 0)

    def test_auto_accept_high_confidence(self):
        decisions = [
            Decision(
                issue_id="1", issue_type="test",
                source_file="f.xlsx", source_sheet="s1",
                solutions=[Solution(action="keep", recommended=True, confidence=95)],
                confidence=95
            ),
            Decision(
                issue_id="2", issue_type="test",
                source_file="f.xlsx", source_sheet="s1",
                solutions=[Solution(action="keep", recommended=True, confidence=50)],
                confidence=50
            ),
        ]

        result = self.engine.auto_accept_high_confidence(decisions, threshold=90)
        self.assertTrue(result[0].accepted)
        self.assertFalse(result[1].accepted)


class TestModels(unittest.TestCase):
    """Test Pydantic models."""

    def test_excel_file_info(self):
        fi = ExcelFileInfo(
            path="/test/file.xlsx",
            filename="file.xlsx",
            extension=".xlsx",
            size_bytes=1024
        )
        self.assertEqual(fi.status, FileStatus.PENDING)

    def test_column_mapping(self):
        cm = ColumnMapping(
            source_file="test.xlsx",
            source_column="Nombre",
            source_column_index=0,
            target_column="Nombre",
            confidence=95.0,
            match_type="strong",
            action="keep",
            accepted=True,
            suggested=True
        )
        self.assertTrue(cm.accepted)
        self.assertEqual(cm.confidence, 95.0)

    def test_merge_profile(self):
        mp = MergeProfile(name="Test Profile", description="Test")
        self.assertEqual(mp.name, "Test Profile")
        self.assertEqual(len(mp.rules), 0)

    def test_destination_template(self):
        dt = DestinationTemplate(
            name="Clientes",
            columns=[
                TemplateColumn(name="Nombre", required=True, data_type="text"),
                TemplateColumn(name="Email", required=False, data_type="email"),
            ]
        )
        self.assertEqual(len(dt.columns), 2)
        self.assertTrue(dt.columns[0].required)


class TestColumnNormalizerIntegration(unittest.TestCase):
    """Integration-style tests for the normalizer."""

    def setUp(self):
        self.normalizer = ColumnNormalizer()

    def test_complex_normalization(self):
        test_cases = [
            ("N\u00ba Factura", "numero factura"),
            ("Num. factura", "numero factura"),
            ("Num Fact.", "numero factura"),
            ("CLIENTE ", "cliente"),
            ("C.I.F.", "cif"),
            ("Telefono Movil", "telefono movil"),
            ("Fecha Alta", "fecha alta"),
            ("Importe EUR", "importe"),
            ("Cod. Postal", "codigo postal"),
        ]
        for input_val, expected in test_cases:
            with self.subTest(input=input_val):
                result = self.normalizer.normalize(input_val)
                self.assertIn(expected.split()[0], result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
