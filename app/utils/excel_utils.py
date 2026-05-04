from pathlib import Path

import pandas as pd

from app.config.constants import SUPPORTED_EXTENSIONS


def get_excel_engine(filepath: str) -> str | None:
    ext = Path(str(filepath)).suffix.lower() if "." in str(filepath) else ""
    if ext == ".xlsx" or ext == ".xlsm":
        return "openpyxl"
    elif ext == ".xls":
        return "xlrd"
    return None


def is_valid_excel_extension(filepath: str) -> bool:
    ext = Path(str(filepath)).suffix.lower() if "." in str(filepath) else ""
    return ext in SUPPORTED_EXTENSIONS


def get_column_letter(n: int) -> str:
    result = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result


def get_column_index(letter: str) -> int:
    letter = letter.upper()
    index = 0
    for ch in letter:
        index = index * 26 + (ord(ch) - ord("A") + 1)
    return index


def excel_range_to_dataframe(
    ws, start_row: int, start_col: int, end_row: int, end_col: int
) -> pd.DataFrame:
    data = []
    for row in ws.iter_rows(
        min_row=start_row,
        max_row=end_row,
        min_col=start_col,
        max_col=end_col,
        values_only=True,
    ):
        data.append(list(row))
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    if not df.empty and df.iloc[0].notna().any():
        df.columns = df.iloc[0]
        df = df.iloc[1:].reset_index(drop=True)
    return df


def detect_merged_cells(ws) -> list:
    merged = []
    try:
        merged = list(ws.merged_cells.ranges)
    except AttributeError:
        pass
    return merged


def detect_filters_or_tables(ws) -> bool:
    try:
        if ws.auto_filter and ws.auto_filter.ref:
            return True
    except (AttributeError, TypeError):
        pass
    try:
        if hasattr(ws, "tables") and ws.tables:
            return True
    except (AttributeError, TypeError):
        pass
    return False

