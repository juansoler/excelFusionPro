from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QComboBox, QLabel, QPushButton, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont

from app.models.column_model import ColumnMapping

class ColumnMappingTable(QWidget):
    """Specialized table for column mapping display and editing."""
    
    mapping_changed = Signal(ColumnMapping)
    mapping_accepted = Signal(ColumnMapping)
    mapping_rejected = Signal(ColumnMapping)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mappings = []
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Archivo", "Columna original", "Destino sugerido",
            "Tipo", "Confianza", "Acción", "\u2713"
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 120)
        self.table.setColumnWidth(3, 70)
        self.table.setColumnWidth(4, 70)
        self.table.setColumnWidth(5, 120)
        self.table.setColumnWidth(6, 40)
        
        layout.addWidget(self.table)
    
    def load_mappings(self, mappings: list[ColumnMapping]):
        """Load column mappings into the table."""
        self.table.setRowCount(0)
        self.mappings = mappings
        
        for mapping in mappings:
            self._add_row(mapping)
    
    def _add_row(self, mapping: ColumnMapping):
        """Add a single mapping row."""
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        file_item = QTableWidgetItem(mapping.source_file)
        file_item.setData(Qt.ItemDataRole.UserRole, mapping)
        self.table.setItem(row, 0, file_item)
        
        self.table.setItem(row, 1, QTableWidgetItem(mapping.source_column))
        
        target_combo = QComboBox()
        target_combo.setEditable(True)
        target_combo.addItem(mapping.target_column)
        target_combo.addItem("(nueva columna)")
        target_combo.setCurrentText(mapping.target_column)
        target_combo.currentTextChanged.connect(
            lambda text, m=mapping: self._on_target_changed(m, text)
        )
        self.table.setCellWidget(row, 2, target_combo)
        
        type_text = mapping.match_type or "text"
        type_item = QTableWidgetItem(type_text)
        type_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setItem(row, 3, type_item)
        
        conf_text = f"{mapping.confidence:.0f}%" if mapping.confidence else "\u2014"
        conf_item = QTableWidgetItem(conf_text)
        conf_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        
        if mapping.confidence >= 90:
            conf_item.setForeground(QColor("#27ae60"))
            conf_item.setFont(QFont("", -1, QFont.Weight.Bold))
        elif mapping.confidence >= 75:
            conf_item.setForeground(QColor("#f39c12"))
            conf_item.setFont(QFont("", -1, QFont.Weight.Bold))
        elif mapping.confidence >= 60:
            conf_item.setForeground(QColor("#e67e22"))
        else:
            conf_item.setForeground(QColor("#95a5a6"))
        
        self.table.setItem(row, 4, conf_item)
        
        action_combo = QComboBox()
        actions = ["Mantener", "Eliminar", "Renombrar", "Fusionar", "Crear"]
        action_combo.addItems(actions)
        
        action_map = {"keep": 0, "drop": 1, "rename": 2, "merge": 3, "create": 4}
        current_idx = action_map.get(mapping.action, 0)
        action_combo.setCurrentIndex(current_idx)
        
        action_combo.currentTextChanged.connect(
            lambda text, m=mapping: self._on_action_changed(m, text)
        )
        self.table.setCellWidget(row, 5, action_combo)
        
        accept_btn = QPushButton("\u2705" if mapping.accepted else "\u25A1")
        accept_btn.setCheckable(True)
        accept_btn.setChecked(mapping.accepted)
        accept_btn.setStyleSheet(
            "QPushButton { border: none; font-size: 16px; background: transparent; }"
        )
        accept_btn.clicked.connect(
            lambda checked, m=mapping, btn=accept_btn: self._on_accept_toggled(m, checked, btn)
        )
        self.table.setCellWidget(row, 6, accept_btn)
    
    def _on_target_changed(self, mapping, text):
        mapping.target_column = text
        mapping.user_modified = True
        self.mapping_changed.emit(mapping)
    
    def _on_action_changed(self, mapping, text):
        action_map = {
            "Mantener": "keep", "Eliminar": "drop",
            "Renombrar": "rename", "Fusionar": "merge", "Crear": "create"
        }
        mapping.action = action_map.get(text, "keep")
        mapping.user_modified = True
        self.mapping_changed.emit(mapping)
    
    def _on_accept_toggled(self, mapping, checked, button):
        mapping.accepted = checked
        button.setText("\u2705" if checked else "\u25A1")
        if checked:
            self.mapping_accepted.emit(mapping)
        else:
            self.mapping_rejected.emit(mapping)
    
    def get_active_mappings(self) -> list[ColumnMapping]:
        """Get list of accepted mappings."""
        return [m for m in self.mappings if m.accepted]
    
    def get_all_mappings(self) -> list[ColumnMapping]:
        """Get all mappings."""
        return self.mappings
    
    def filter_by_file(self, filename: str):
        """Show only mappings for a specific file."""
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                self.table.setRowHidden(row, item.text() != filename)
    
    def show_all(self):
        """Show all mappings."""
        for row in range(self.table.rowCount()):
            self.table.setRowHidden(row, False)
    
    def accept_all(self, min_confidence: float = 0):
        """Accept all mappings with confidence >= min_confidence."""
        for mapping in self.mappings:
            if mapping.confidence >= min_confidence:
                mapping.accepted = True
        self.load_mappings(self.mappings)
    
    def clear(self):
        """Clear the table."""
        self.table.setRowCount(0)
        self.mappings.clear()
