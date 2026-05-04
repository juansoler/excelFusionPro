# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import numpy as np

# Test ColumnNormalizer
from app.core.column_normalizer import ColumnNormalizer
cn = ColumnNormalizer()
r1 = cn.normalize("N\xba Factura")
assert r1 == "numero factura", f"Got: {r1}"
r2 = cn.normalize("C.I.F.")
assert r2 == "cif", f"Got: {r2}"
r3 = cn.normalize("Tel\xe9fono ")
assert r3 == "telefono", f"Got: {r3}"
assert cn.are_equivalent("N\xba Factura", "Numero Factura"), "Should be equivalent"
assert cn.are_equivalent("tel", "telefono")
assert cn.are_equivalent("email", "correo")
print("ColumnNormalizer: PASS")

# Test TypeDetector
from app.core.type_detector import TypeDetector
td = TypeDetector()
df = pd.DataFrame({
    "email": ["test@example.com", "foo@bar.com", "a@b.es", None, "test@test.org"],
    "nif": ["12345678Z", "87654321X", "11111111H", None, None],
    "phone": ["612345678", "931234567", "+34 612 345 678", None, None],
    "number": [1, 2, 3, 4, 5],
    "text": ["a", "b", "c", None, "e"],
    "mixed": [1, "two", 3.0, None, "4"],
    "date_col": ["2024-01-15", "2024-02-20", None, "15/03/2024", "2024-04-01"],
})
types = td.detect_all_types(df)
assert types["email"] == "email", f"email got: {types['email']}"
assert types["nif"] == "nif", f"nif got: {types['nif']}"
assert types["phone"] == "phone", f"phone got: {types['phone']}"
assert types["number"] in ("integer", "float"), f"number got: {types['number']}"
assert types["text"] == "text", f"text got: {types['text']}"
assert td.detect_mixed_types(df["mixed"]), "Should detect mixed types"
assert td.validate_nif("12345678Z"), "Should validate valid NIF"
assert not td.validate_nif("00000000X"), "Should reject invalid NIF"
assert td.validate_email("test@example.com"), "Should validate email"
assert not td.validate_email("notanemail"), "Should reject invalid email"
assert td.validate_cif("A58818501"), "Should validate valid CIF"
assert td.validate_nie("X1234567L"), "Should validate valid NIE"
assert td.is_compatible_type("integer", "float"), "Integer and float should be compatible"
assert td.is_compatible_type("text", "integer"), "Text and integer should be compatible"
assert not td.is_compatible_type("date", "email"), "Date and email should not be compatible"
stats = td.get_type_statistics(df["email"])
assert stats["null_count"] == 1
assert stats["null_pct"] == 20.0
assert stats["unique_count"] == 4
print("TypeDetector: PASS")

# Test SchemaAnalyzer
from app.core.schema_analyzer import SchemaAnalyzer
sa = SchemaAnalyzer()
result = sa.analyze_sheet(df, "test.xlsx", "Sheet1")
assert result["row_count"] == 5
assert result["col_count"] == 7
assert len(result["columns"]) == 7
assert result["columns"][0].inferred_type == "email"
assert result["columns"][0].source_file == "test.xlsx"
assert result["columns"][0].source_sheet == "Sheet1"
assert result["columns"][0].has_errors is False
print("SchemaAnalyzer.analyze_sheet: PASS")

# Test with empty column
df_with_empty = pd.DataFrame({"a": [1, 2], "b": [np.nan, np.nan], "c": [3, 4]})
result2 = sa.analyze_sheet(df_with_empty, "test.xlsx", "Sheet2")
assert result2["empty_cols"] == ["b"]
print("SchemaAnalyzer empty detection: PASS")

# Test duplicates
df_dup = pd.DataFrame({"Nombre": [1], "nombre": [2], "NOMBRE": [3]})
result3 = sa.analyze_sheet(df_dup, "test.xlsx", "Dup")
dup_cols = [c for c in result3["columns"] if c.is_duplicate_name]
assert len(dup_cols) == 2, f"Expected 2 dup cols, got {len(dup_cols)}"
print("SchemaAnalyzer duplicate detection: PASS")

# Test analyze_all
dataframes = {
    ("test.xlsx", "Sheet1"): df,
    ("test.xlsx", "Sheet2"): df_with_empty,
}
all_result = sa.analyze_all(dataframes)
assert all_result["total_files"] == 1
assert all_result["total_sheets"] == 2
print("SchemaAnalyzer.analyze_all: PASS")

# Test compatibility report
from app.core.column_matcher import ColumnMatcher
cm = ColumnMatcher(cn)
analyses = {
    ("test.xlsx", "Sheet1"): result,
    ("test.xlsx", "Sheet2"): result2,
}
report = sa.generate_compatibility_report(analyses, cm)
assert "status" in report
assert "common_columns" in report
assert "files_ready" in report
assert "per_file" in report
print("SchemaAnalyzer.generate_compatibility_report: PASS")

# Test ColumnMatcher
from app.models.column_model import ColumnInfo
cols = [ColumnInfo(original_name=n, index=i) for i, n in enumerate(["email", "telefono", "nombre", "importe"])]
targets = ["correo electronico", "telefono", "nombre", "total"]
mappings = cm.match_columns(cols, targets, "test.xlsx")
assert len(mappings) == 4
assert mappings[0].confidence > 50, f"email match confidence: {mappings[0].confidence}"
assert mappings[1].target_column == "telefono"
assert mappings[1].confidence > 90, f"telefono match: {mappings[1].confidence}"
print("ColumnMatcher.match_columns: PASS")

# Test match_all_to_all
all_cols = {
    "file1.xlsx": [ColumnInfo(original_name="email", index=0), ColumnInfo(original_name="phone", index=1)],
    "file2.xlsx": [ColumnInfo(original_name="correo", index=0), ColumnInfo(original_name="movil", index=1)],
}
all_mappings = cm.match_all_to_all(all_cols)
assert len(all_mappings) > 0
print("ColumnMatcher.match_all_to_all: PASS")

# Test build_mapping_table
table = cm.build_mapping_table(all_cols)
assert len(table) > 0
assert "file" in table[0]
assert "original_column" in table[0]
print("ColumnMatcher.build_mapping_table: PASS")

# Test equivalence check
ce = ColumnMatcher(cn, equivalence_dict={"contacto": ["email", "correo", "mail"]})
assert ce._apply_equivalence_check("email", "correo")
assert ce._apply_equivalence_check("e-mail", "mail")
print("ColumnMatcher equivalence: PASS")

# Test get_best_match
best, score, mtype = cm.get_best_match("numero factura", ["factura", "importe", "numero", "data"])
assert best is not None
assert score > 50
print(f"ColumnMatcher.get_best_match: PASS (best={best}, score={score})")

# Test match_against_template
tpl = [{"name": "email", "required": True}, {"name": "phone", "required": False}]
src_cols = [ColumnInfo(original_name="correo electronico", index=0, source_file="f1.xlsx")]
tpl_mappings = cm.match_against_template(src_cols, tpl)
assert len(tpl_mappings) == 1
print("ColumnMatcher.match_against_template: PASS")

# Test ColumnNormalizer extras
norm_map = cn.get_normalized_map(["N\xba Factura", "Tel\xe9fono", "C.I.F."])
assert len(norm_map) == 3
batch = cn.normalize_batch(["N\xba Factura", "Tel\xe9fono", "C.I.F."])
assert len(batch) == 3
print("ColumnNormalizer batch/map: PASS")

print("\n=== ALL TESTS PASSED ===")
