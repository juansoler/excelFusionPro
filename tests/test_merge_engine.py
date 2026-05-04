import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import numpy as np
import tempfile

from app.core.merge_engine import MergeEngine
from app.models.column_model import ColumnMapping

me = MergeEngine()

df1 = pd.DataFrame({'Nombre': ['Ana', 'Luis'], 'Telefono': ['612345678', '931234567'], 'Pais': ['ES', 'PT']})
df2 = pd.DataFrame({'Nombre': ['Carlos', 'Maria'], 'Telefono': ['934567890', '612345999'], 'Ciudad': ['Madrid', 'Barcelona']})
df3 = pd.DataFrame({'Nombre': ['Pedro'], 'Telefono': ['698765432'], 'Edad': [30]})

mappings = [
    ColumnMapping(source_file='file1.xlsx', source_column='Nombre', source_column_index=0, target_column='Nombre', action='keep', confidence=100.0),
    ColumnMapping(source_file='file1.xlsx', source_column='Telefono', source_column_index=1, target_column='Telefono', action='keep', confidence=100.0),
    ColumnMapping(source_file='file1.xlsx', source_column='Pais', source_column_index=2, target_column='Pais', action='keep', confidence=90.0),
    ColumnMapping(source_file='file2.xlsx', source_column='Nombre', source_column_index=0, target_column='Nombre', action='keep', confidence=100.0),
    ColumnMapping(source_file='file2.xlsx', source_column='Telefono', source_column_index=1, target_column='Telefono', action='keep', confidence=100.0),
    ColumnMapping(source_file='file2.xlsx', source_column='Ciudad', source_column_index=2, target_column='Ciudad', action='keep', confidence=90.0),
    ColumnMapping(source_file='file3.xlsx', source_column='Nombre', source_column_index=0, target_column='Nombre', action='keep', confidence=100.0),
    ColumnMapping(source_file='file3.xlsx', source_column='Telefono', source_column_index=1, target_column='Telefono', action='keep', confidence=100.0),
    ColumnMapping(source_file='file3.xlsx', source_column='Edad', source_column_index=2, target_column='Edad', action='keep', confidence=90.0),
]

# Test merge_vertical
result_vertical = me.merge_vertical([df1, df2, df3], mappings, add_audit_columns=True)
print(f"merge_vertical: {len(result_vertical)} rows, {len(result_vertical.columns)} cols")
assert len(result_vertical) == 5
assert 'archivo_origen' in result_vertical.columns
assert 'fecha_fusion' in result_vertical.columns
assert 'usuario_windows' in result_vertical.columns
print('  PASS')

# Test merge_conservative
result_conservative = me.merge_conservative([df1, df2, df3], mappings, add_audit_columns=False)
print(f"merge_conservative: {len(result_conservative)} rows, {len(result_conservative.columns)} cols")
assert len(result_conservative) == 5
assert 'Nombre' in result_conservative.columns
assert 'Telefono' in result_conservative.columns
print('  PASS')

# Test merge_complete
result_complete = me.merge_complete([df1, df2, df3], mappings, add_audit_columns=False)
print(f"merge_complete: {len(result_complete)} rows, {len(result_complete.columns)} cols")
assert len(result_complete) == 5
all_cols = set(result_complete.columns)
assert 'Pais' in all_cols or 'Ciudad' in all_cols or 'Edad' in all_cols
print('  PASS')

# Test merge_by_key
key_result = me.merge_by_key([df1, df2[['Nombre', 'Ciudad']]], 'Nombre', merge_type='outer', add_audit_columns=False)
print(f"merge_by_key: {len(key_result)} rows, {len(key_result.columns)} cols")
assert len(key_result) > 0
print('  PASS')

# Test merge_with_template
template_cols = ['Nombre', 'Telefono']
result_template = me.merge_with_template([df1, df2, df3], template_cols, mappings, add_audit_columns=False)
print(f"merge_with_template: {len(result_template)} rows, {len(result_template.columns)} cols")
assert len(result_template) == 5
assert list(result_template.columns) == template_cols
print('  PASS')

# Test apply_transformations
transform_df = pd.DataFrame({
    'nombre': ['  Juan  ', 'MARIA', 'pablo martin'],
    'importe': ['1.234,56', '999,99', '100'],
    'telefono': ['612 345 678', '931234567', '+34 666 777 888'],
})
transformations = [
    {'column': 'nombre', 'action': 'trim'},
    {'column': 'nombre', 'action': 'lowercase'},
    {'column': 'importe', 'action': 'convert_comma_decimal'},
    {'column': 'telefono', 'action': 'normalize_phone'},
]
result_transformed = me.apply_transformations(transform_df, transformations)
print(f"apply_transformations: {me.transformations_applied} applied")
print(f"  nombre[0]={result_transformed['nombre'].iloc[0]}")
print(f"  importe[0]={result_transformed['importe'].iloc[0]}")
print(f"  telefono[0]={result_transformed['telefono'].iloc[0]}")
assert result_transformed['nombre'].iloc[0] == 'juan'
assert result_transformed['nombre'].iloc[1] == 'maria'
assert abs(float(result_transformed['importe'].iloc[0]) - 1234.56) < 0.01
assert result_transformed['telefono'].iloc[0] == '612345678'
print('  PASS')

# Test _transform_single_value
assert me._transform_single_value('  Hola  ', 'trim') == 'Hola'
assert me._transform_single_value('hola', 'uppercase') == 'HOLA'
assert abs(me._transform_single_value('1.234,56', 'convert_comma_decimal') - 1234.56) < 0.01
assert me._transform_single_value('+34 612 345 678', 'normalize_phone') == '612345678'
assert me._transform_single_value('CaFE', 'lowercase') == 'cafe'
assert me._transform_single_value('cafe', 'titlecase') == 'Cafe'
assert me._transform_single_value('abc123', 'extract_digits') == '123'
assert me._transform_single_value('12345', 'pad_zeros', {'width': 8}) == '00012345'
print('_transform_single_value: PASS')

# Test get_merge_stats
stats = me.get_merge_stats(result_vertical, [df1, df2, df3])
print(f"get_merge_stats: success={stats.success}, rows={stats.total_rows}, cols={stats.total_columns}, files={stats.files_processed}")
assert stats.success
assert stats.total_rows == 5
assert stats.files_processed == 3
print('  PASS')

# Test simulate_merge
sim = me.simulate_merge([df1, df2], mappings, mode='complete', sample_rows=1)
print(f"simulate_merge: {len(sim)} rows")
assert len(sim) <= 2
print('  PASS')

# Test export_to_excel
tmp_xlsx = os.path.join(tempfile.gettempdir(), 'test_merge_output.xlsx')
exported = me.export_to_excel(result_vertical, tmp_xlsx, sheet_name='Test')
assert os.path.exists(exported)
print(f"export_to_excel: {os.path.getsize(exported)} bytes written")
os.remove(tmp_xlsx)
print('  PASS')

# Test export_to_csv
tmp_csv = os.path.join(tempfile.gettempdir(), 'test_merge_output.csv')
exported_csv = me.export_to_csv(result_vertical, tmp_csv)
assert os.path.exists(exported_csv)
print(f"export_to_csv: {os.path.getsize(exported_csv)} bytes written")
os.remove(tmp_csv)
print('  PASS')

# Test _align_dataframes
target_cols = me._get_target_columns(mappings)
print(f"_get_target_columns: {target_cols}")
assert len(target_cols) > 0
print('  PASS')

print("\nALL MERGE ENGINE TESTS PASSED")
