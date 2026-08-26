from pathlib import Path
from typing import Optional
from uuid import uuid4

import numpy as np
import openpyxl
import pandas as pd
import xlrd

from app.config.constants import (
    ISSUE_FILE_CORRUPT,
    ISSUE_PROTECTED_SHEET,
    ISSUE_MERGED_CELLS,
    ISSUE_SHEET_EMPTY,
    ISSUE_FILE_EMPTY,
    PREVIEW_ROWS,
)
from app.models.issue_model import IssueInfo
from app.models.sheet_model import SheetInfo
from app.utils.excel_utils import get_excel_engine, detect_merged_cells as _detect_merged


class ExcelReader:
    def __init__(self, data_only: bool = True):
        self._data_only = data_only

    def get_sheets(self, filepath: str) -> list[SheetInfo]:
        engine = get_excel_engine(filepath)
        if engine is None:
            return []

        sheets: list[SheetInfo] = []
        try:
            if engine == "openpyxl":
                wb = openpyxl.load_workbook(
                    filepath, read_only=True, data_only=self._data_only, keep_vba=False
                )
                for idx, name in enumerate(wb.sheetnames):
                    ws = wb[name]
                    try:
                        visible = ws.sheet_state == "visible"
                    except (AttributeError, KeyError):
                        visible = True
                    rows_count = ws.max_row or 0
                    cols_count = ws.max_column or 0
                    has_data = rows_count > 0
                    if has_data:
                        has_data = any(
                            any(cell is not None for cell in row)
                            for row in ws.iter_rows(
                                min_row=1,
                                max_row=min(rows_count, PREVIEW_ROWS),
                                max_col=cols_count or 1,
                                values_only=True,
                            )
                        )
                    sheet_info = SheetInfo(
                        name=str(name),
                        index=idx,
                        rows_count=rows_count,
                        columns_count=cols_count,
                        visible=visible,
                        has_data=has_data,
                    )
                    sheets.append(sheet_info)
                wb.close()
            elif engine == "xlrd":
                wb = xlrd.open_workbook(filepath, on_demand=True)
                for idx in range(wb.nsheets):
                    sheet = wb.sheet_by_index(idx)
                    name = sheet.name
                    rows_count = sheet.nrows
                    cols_count = sheet.ncols
                    visible = True
                    has_data = rows_count > 0
                    if has_data:
                        has_data = any(
                            any(
                                sheet.cell_value(rowx, colx) is not None
                                and str(sheet.cell_value(rowx, colx)).strip() != ""
                                for colx in range(min(cols_count, 1))
                            )
                            for rowx in range(min(rows_count, PREVIEW_ROWS))
                        )
                        if not has_data:
                            has_data = any(
                                any(
                                    sheet.cell_value(rowx, colx) is not None
                                    and str(sheet.cell_value(rowx, colx)).strip() != ""
                                    for colx in range(cols_count)
                                )
                                for rowx in range(min(rows_count, PREVIEW_ROWS))
                            )
                    sheet_info = SheetInfo(
                        name=str(name),
                        index=idx,
                        rows_count=rows_count,
                        columns_count=cols_count,
                        visible=visible,
                        has_data=has_data,
                    )
                    sheets.append(sheet_info)
        except Exception as exc:
            msg = str(exc).lower()
            if "password" in msg or "encrypt" in msg or "decrypt" in msg:
                issue = IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_PROTECTED_SHEET,
                    severity="error",
                    file=str(Path(filepath).name),
                    message="File is password protected",
                    detail=str(exc),
                    suggested_action="Remove password protection or provide the password.",
                )
            else:
                issue = IssueInfo(
                    issue_id=str(uuid4()),
                    issue_type=ISSUE_FILE_CORRUPT,
                    severity="error",
                    file=str(Path(filepath).name),
                    message="Failed to read workbook sheets",
                    detail=str(exc),
                    suggested_action="Verify the file is a valid Excel workbook.",
                )
            dummy = SheetInfo(
                name="_ERROR_",
                index=0,
                rows_count=0,
                columns_count=0,
                visible=True,
                has_data=False,
                issues=[issue],
            )
            sheets.append(dummy)

        return sheets

    def read_sheet(
        self,
        filepath: str,
        sheet_name: str,
        header_row: int = 0,
        nrows: Optional[int] = None,
    ) -> pd.DataFrame:
        engine = get_excel_engine(filepath)
        if engine is None:
            return pd.DataFrame()

        if engine == "xlrd":
            return self._read_sheet_xlrd(filepath, sheet_name, header_row, nrows)

        kwargs = {"io": filepath, "sheet_name": sheet_name, "engine": engine}
        if engine == "openpyxl":
            kwargs["engine_kwargs"] = {
                "data_only": self._data_only,
                "keep_vba": False,
            }
        if nrows is not None:
            kwargs["nrows"] = nrows + header_row + 1

        df = pd.read_excel(**kwargs, header=header_row)
        return df

    def _read_sheet_xlrd(
        self,
        filepath: str,
        sheet_name: str,
        header_row: int = 0,
        nrows: Optional[int] = None,
    ) -> pd.DataFrame:
        """Read .xls file directly with xlrd and convert to DataFrame."""
        wb = xlrd.open_workbook(filepath, on_demand=True)

        if isinstance(sheet_name, int):
            sheet = wb.sheet_by_index(sheet_name)
        else:
            try:
                sheet = wb.sheet_by_name(sheet_name)
            except xlrd.XLRDError:
                idx = int(sheet_name) if sheet_name.isdigit() else 0
                sheet = wb.sheet_by_index(idx)

        max_rows = sheet.nrows
        max_cols = sheet.ncols

        if nrows is not None:
            max_rows = min(max_rows, nrows + header_row + 1)

        # Extract data
        data = []
        for rowx in range(max_rows):
            row_data = [
                sheet.cell_value(rowx, colx) for colx in range(max_cols)
            ]
            data.append(row_data)

        if not data or header_row >= len(data):
            return pd.DataFrame()

        # Use the header row as column names
        columns = [str(c) if c != "" else f"Unnamed: {i}" for i, c in enumerate(data[header_row])]
        # Remove duplicate column names
        seen = {}
        unique_cols = []
        for c in columns:
            if c in seen:
                seen[c] += 1
                unique_cols.append(f"{c}_{seen[c]}")
            else:
                seen[c] = 0
                unique_cols.append(c)

        rows = data[header_row + 1:]
        df = pd.DataFrame(rows, columns=unique_cols)
        # Replace empty strings with NaN
        df = df.replace(r'^\s*$', np.nan, regex=True)
        df = df.infer_objects(copy=False)
        # Convert xlrd date numbers to datetime
        for col in df.columns:
            df[col] = df[col].apply(
                lambda x: self._convert_xlrd_value(x, sheet, max_cols, unique_cols.index(col))
            )
        return df

    def _convert_xlrd_value(self, value, sheet, max_cols, col_idx):
        """Convert xlrd-specific values to Python types."""
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return np.nan
        if isinstance(value, str):
            return value
        return value

    def read_sheet_preview(
        self,
        filepath: str,
        sheet_name: str,
        header_row: int = 0,
        preview_rows: int = PREVIEW_ROWS,
    ) -> dict:
        engine = get_excel_engine(filepath)
        if engine is None:
            return {
                "headers": [],
                "data": [],
                "total_rows": 0,
                "total_cols": 0,
            }

        sheets_info = self.get_sheets(filepath)
        total_rows = 0
        total_cols = 0
        for si in sheets_info:
            if si.name == sheet_name:
                total_rows = si.rows_count
                total_cols = si.columns_count
                break

        try:
            if engine == "xlrd":
                df = self._read_sheet_xlrd(filepath, sheet_name, header_row, preview_rows)
            else:
                kwargs = {
                    "io": filepath,
                    "sheet_name": sheet_name,
                    "engine": engine,
                    "nrows": header_row + preview_rows + 1,
                }
                if engine == "openpyxl":
                    kwargs["engine_kwargs"] = {
                        "data_only": self._data_only,
                        "keep_vba": False,
                    }
                df = pd.read_excel(**kwargs, header=header_row)
        except Exception:
            return {
                "headers": [],
                "data": [],
                "total_rows": total_rows,
                "total_cols": total_cols,
            }

        headers = [str(c) for c in df.columns.tolist()]
        data = df.values.tolist()
        data = [
            [None if pd.isna(v) else v for v in row]
            for row in data
        ]

        if total_rows == 0:
            total_rows = header_row + 1 + len(data)
        if total_cols == 0:
            total_cols = len(headers)

        return {
            "headers": headers,
            "data": data,
            "total_rows": total_rows,
            "total_cols": total_cols,
        }

    def detect_merged_cells(self, filepath: str, sheet_name: str) -> list:
        engine = get_excel_engine(filepath)
        if engine != "openpyxl":
            return []

        try:
            wb = openpyxl.load_workbook(
                filepath, read_only=True, data_only=self._data_only, keep_vba=False
            )
            if sheet_name not in wb.sheetnames:
                wb.close()
                return []
            ws = wb[sheet_name]
            merged = _detect_merged(ws)
            wb.close()
            result = []
            for mr in merged:
                result.append(str(mr))
            return result
        except Exception:
            return []

    def check_password_protected(self, filepath: str) -> bool:
        engine = get_excel_engine(filepath)
        if engine is None:
            return False

        try:
            if engine == "openpyxl":
                wb = openpyxl.load_workbook(
                    filepath, read_only=True, data_only=self._data_only, keep_vba=False
                )
                wb.close()
            elif engine == "xlrd":
                xlrd.open_workbook(filepath, on_demand=True)
        except Exception as exc:
            msg = str(exc).lower()
            if "password" in msg or "encrypt" in msg or "decrypt" in msg:
                return True
            return False
        return False

    def get_sheet_names(self, filepath: str) -> list[str]:
        sheets = self.get_sheets(filepath)
        return [s.name for s in sheets if s.name != "_ERROR_"]

    def read_raw_data(
        self,
        filepath: str,
        sheet_name: str,
        start_row: int = 0,
        end_row: Optional[int] = None,
    ) -> list[list]:
        engine = get_excel_engine(filepath)
        if engine is None:
            return []

        try:
            if engine == "openpyxl":
                wb = openpyxl.load_workbook(
                    filepath, read_only=True, data_only=True, keep_vba=False
                )
                if sheet_name not in wb.sheetnames:
                    wb.close()
                    return []
                ws = wb[sheet_name]
                max_row = ws.max_row or 0
                if max_row == 0:
                    wb.close()
                    return []

                min_row_idx = start_row + 1
                max_row_idx = None if end_row is None else end_row + 1
                if max_row_idx is not None:
                    max_row_idx = min(max_row_idx, max_row)

                rows = []
                for row in ws.iter_rows(
                    min_row=min_row_idx,
                    max_row=max_row_idx,
                    values_only=True,
                ):
                    rows.append(list(row))
                wb.close()
                return rows
            elif engine == "xlrd":
                wb = xlrd.open_workbook(filepath, on_demand=True)
                sheet = wb.sheet_by_name(sheet_name)
                total_rows = sheet.nrows
                stop_row = total_rows if end_row is None else min(end_row + 1, total_rows)

                rows = []
                for rowx in range(start_row, stop_row):
                    row = [
                        sheet.cell_value(rowx, colx)
                        if sheet.cell_type(rowx, colx) != xlrd.XL_CELL_EMPTY
                        else None
                        for colx in range(sheet.ncols)
                    ]
                    rows.append(row)
                return rows
        except Exception:
            return []

        return []
