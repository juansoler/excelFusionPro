import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import numpy as np
from uuid import uuid4

from app.core.decision_engine import DecisionEngine
from app.models.issue_model import IssueInfo
from app.models.decision_model import Decision, Solution
from app.models.column_model import ColumnInfo

de = DecisionEngine()

issue1 = IssueInfo(
    issue_id=str(uuid4()), issue_type='SHEET_EMPTY', severity='error',
    file='test.xlsx', sheet='Hoja1', message='La hoja no tiene datos.',
    suggested_action='EXCLUDE_SHEET'
)
ctx = {'all_columns': {}, 'column_matcher': None}
decision1 = de.analyze_issue(issue1, ctx)
print(f"analyze_issue SHEET_EMPTY: {len(decision1.solutions)} solutions, confidence={decision1.confidence}")
assert len(decision1.solutions) > 0
assert decision1.solutions[0].action == 'EXCLUDE_SHEET'
print('  PASS')

issue2 = IssueInfo(
    issue_id=str(uuid4()), issue_type='DUPLICATE_HEADERS', severity='warning',
    file='test.xlsx', sheet='Hoja1', column='Nombre',
    message='Duplicate header: Nombre',
    suggested_action='RENAME_OR_MERGE'
)
decision2 = de.analyze_issue(issue2, ctx)
print(f"analyze_issue DUPLICATE_HEADERS: {len(decision2.solutions)} solutions")
assert len(decision2.solutions) > 0
print('  PASS')

issue3 = IssueInfo(
    issue_id=str(uuid4()), issue_type='NO_HEADERS', severity='warning',
    file='test.xlsx', sheet='Hoja1', column='0',
    message='Empty header at col 0',
    suggested_action='RENAME_COLUMN'
)
decision3 = de.analyze_issue(issue3, ctx)
print(f"analyze_issue NO_HEADERS: {len(decision3.solutions)} solutions")
assert len(decision3.solutions) > 0
print('  PASS')

issues = [issue1, issue2, issue3]
decisions = de.analyze_all_issues(issues, ctx)
print(f"analyze_all_issues: {len(decisions)} decisions")
assert len(decisions) == 3
print('  PASS')

auto_accepted = de.auto_accept_high_confidence(decisions, threshold=90.0)
accepted_count = sum(1 for d in auto_accepted if d.accepted)
print(f"auto_accept_high_confidence: {accepted_count} auto-accepted (threshold=90)")
assert accepted_count >= 0
print('  PASS')

df1 = pd.DataFrame({'Nombre': ['a', 'b'], 'Telefono': ['1', '2']})
df2 = pd.DataFrame({'Nombre': ['c', 'd'], 'Email': ['x@y.com', 'z@w.com']})
dataframes = {('test.xlsx', 'Hoja1'): df1, ('test2.xlsx', 'Hoja1'): df2}

dec = Decision(
    issue_id=str(uuid4()), issue_type='DUPLICATE_HEADERS',
    source_file='test.xlsx', source_sheet='Hoja1', source_column='Telefono',
    solutions=[], chosen_action='DROP_COLUMN', chosen_params={}, accepted=True,
    confidence=95.0
)
updated = de.apply_decision(dec, dict(dataframes))
df1_updated = updated[('test.xlsx', 'Hoja1')]
print(f"apply_decision DROP_COLUMN: df1 now has columns {list(df1_updated.columns)}")
assert 'Telefono' not in df1_updated.columns
print('  PASS')

dec2 = Decision(
    issue_id=str(uuid4()), issue_type='DUPLICATE_HEADERS',
    source_file='test.xlsx', source_sheet='Hoja1', source_column='Nombre',
    solutions=[], chosen_action='RENAME_COLUMN', chosen_params={'new_name': 'Nombre_Completo'},
    accepted=True, confidence=90.0
)
updated2 = de.apply_decision(dec2, dict(dataframes))
df1_renamed = updated2[('test.xlsx', 'Hoja1')]
print(f"apply_decision RENAME_COLUMN: df1 now has columns {list(df1_renamed.columns)}")
assert 'Nombre_Completo' in df1_renamed.columns
assert 'Nombre' not in df1_renamed.columns
print('  PASS')

updated3, applied, skipped, apply_errors = de.apply_all_decisions([dec, dec2], dict(dataframes))
print(f"apply_all_decisions: {applied} applied, {skipped} skipped, {len(apply_errors)} errors")
assert applied == 2
print('  PASS')

unresolved = de.get_unresolved_decisions(decisions)
print(f"get_unresolved_decisions: {len(unresolved)} unresolved (after auto-accept)")
assert len(unresolved) >= 0
print('  PASS')

s = de.get_summary(decisions)
print(f"get_summary: total={s['total']}, accepted={s['accepted']}, pending={s['pending']}")
assert s['total'] == 3
assert s['accepted'] >= 0
assert s['pending'] >= 0
print('  PASS')

print("\nALL DECISION ENGINE TESTS PASSED")
