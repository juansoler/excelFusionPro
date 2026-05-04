import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import numpy as np
from uuid import uuid4

from app.core.validation_engine import ValidationEngine
from app.core.type_detector import TypeDetector
from app.models.issue_model import IssueInfo
from app.models.column_model import ColumnInfo

ve = ValidationEngine()
df = pd.DataFrame({
    'email': ['test@example.com', 'notanemail', 'foo@bar.com', None, 'a@b.es'],
    'nif': ['12345678Z', '00000000X', '87654321X', None, '11111111H'],
    'phone': ['612345678', '931234567', 'abc', None, '+34 612 345 678'],
    'number': [1, 2, 'bad', 4, 5],
    'amount': [100, -50, 200, 0, 999.99],
    'date': ['2024-01-15', 'notadate', '2024-02-20', None, '15/03/2024'],
    'text': ['a', 'b', 'c', 'd', 'e'],
})

rules = {
    'email': ['email', 'required'],
    'nif': ['nif'],
    'phone': ['phone'],
    'number': ['number'],
    'amount': ['amount'],
    'date': ['date'],
}
errors, summary = ve.validate_dataframe(df, rules)
print(f"validate_dataframe: {len(errors)} errors total, errors={summary['total_errors']}, warnings={summary['total_warnings']}")
assert len(errors) > 0
assert summary['rows_scanned'] == 5
print('  PASS')

col_infos = [
    ColumnInfo(original_name='email', inferred_type='email', null_percentage=20, index=0, source_file='t', source_sheet='s'),
    ColumnInfo(original_name='nif', inferred_type='nif', null_percentage=20, index=1, source_file='t', source_sheet='s'),
    ColumnInfo(original_name='phone', inferred_type='phone', null_percentage=20, index=2, source_file='t', source_sheet='s'),
    ColumnInfo(original_name='number', inferred_type='integer', null_percentage=20, index=3, source_file='t', source_sheet='s'),
    ColumnInfo(original_name='amount', inferred_type='float', null_percentage=0, index=4, source_file='t', source_sheet='s'),
    ColumnInfo(original_name='date', inferred_type='date', null_percentage=20, index=5, source_file='t', source_sheet='s'),
    ColumnInfo(original_name='text', inferred_type='text', null_percentage=0, index=6, source_file='t', source_sheet='s'),
]
auto_errors, auto_summary = ve.validate_dataframe_auto(df, col_infos)
print(f"validate_dataframe_auto: {len(auto_errors)} errors total")
assert len(auto_errors) > 0
print('  PASS')

dup_df = pd.DataFrame({'a': [1, 1, 2, 3, 3], 'b': ['x', 'x', 'y', 'z', 'z']})
dup_errors = ve.detect_duplicates(dup_df)
print(f"detect_duplicates: {len(dup_errors)} duplicate groups found")
assert len(dup_errors) > 0
print('  PASS')

susp_errors = ve.detect_suspicious_rows(pd.DataFrame({'a': [np.nan, np.nan, 1], 'b': [np.nan, np.nan, 2]}))
print(f"detect_suspicious_rows: {len(susp_errors)} issues")
assert len(susp_errors) > 0
print('  PASS')

neg_errors = ve.detect_negative_amounts(pd.DataFrame({'importe': [100, -50, 200, -10, 300]}), ['importe'])
print(f"detect_negative_amounts: {len(neg_errors)} issues")
assert len(neg_errors) > 0
print('  PASS')

future_errors = ve.detect_future_dates(pd.DataFrame({'fecha': ['2099-01-01', '2024-01-01', '2030-06-15']}), ['fecha'])
print(f"detect_future_dates: {len(future_errors)} issues")
assert len(future_errors) > 0
print('  PASS')

old_errors = ve.detect_impossible_dates(pd.DataFrame({'fecha': ['1800-01-01', '2024-01-01', '1500-12-25']}), ['fecha'], min_year=1900)
print(f"detect_impossible_dates: {len(old_errors)} issues")
assert len(old_errors) > 0
print('  PASS')

vsummary = ve.get_validation_summary(errors)
assert isinstance(vsummary, dict)
print(f"get_validation_summary: {len(vsummary)} columns summarized")
print('  PASS')

print("\nALL VALIDATION ENGINE TESTS PASSED")
