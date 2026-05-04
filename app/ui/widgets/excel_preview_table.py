from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QLabel, QAbstractItemView
)
from PySide6.QtCore import Qt
import pandas as pd

class ExcelPreviewTable(QWidget):
    """Reusable Excel data preview table."""
    
    def __init__(self, max_rows: int = 100, parent=None):
        super().__init__(parent)
        self.max_rows = max_rows
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color: #7f8c8d; font-size: 11px; padding: 2px;")
        layout.addWidget(self.info_label)
        
        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)
    
    def load_dataframe(self, df: pd.DataFrame, title: str = ""):
        """Load a pandas DataFrame into the preview table."""
        self.table.clear()
        self.table.setRowCount(0)
        
        if df is None or df.empty:
            self.info_label.setText("Sin datos para mostrar")
            return
        
        nrows = min(len(df), self.max_rows)
        ncols = len(df.columns)
        
        self.table.setColumnCount(ncols)
        self.table.setHorizontalHeaderLabels([str(c) for c in df.columns])
        self.table.setRowCount(nrows)
        
        for r in range(nrows):
            for c in range(ncols):
                val = df.iloc[r, c]
                txt = str(val) if pd.notna(val) else ""
                item = QTableWidgetItem(txt)
                self.table.setItem(r, c, item)
        
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        
        self.info_label.setText(
            f"{title} — Mostrando {nrows} de {len(df)} filas, {ncols} columnas"
            if title else
            f"Mostrando {nrows} de {len(df)} filas, {ncols} columnas"
        )
    
    def load_data(self, headers: list, data: list, total_rows: int = 0, title: str = ""):
        """Load raw data (list of lists) into preview table."""
        self.table.clear()
        self.table.setRowCount(0)
        
        if not data:
            self.info_label.setText("Sin datos para mostrar")
            return
        
        nrows = min(len(data), self.max_rows)
        ncols = len(headers)
        
        self.table.setColumnCount(ncols)
        self.table.setHorizontalHeaderLabels([str(h) for h in headers])
        self.table.setRowCount(nrows)
        
        for r in range(nrows):
            for c in range(min(len(data[r]), ncols)):
                val = data[r][c]
                txt = str(val) if val is not None else ""
                self.table.setItem(r, c, QTableWidgetItem(txt))
        
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        
        total = total_rows or len(data)
        self.info_label.setText(
            f"{title} — Mostrando {nrows} de {total} filas, {ncols} columnas"
            if title else
            f"Mostrando {nrows} de {total} filas, {ncols} columnas"
        )
    
    def clear(self):
        """Clear the table."""
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self.info_label.setText("")
