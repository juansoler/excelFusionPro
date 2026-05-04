from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTreeWidget, QTreeWidgetItem, QComboBox, QHeaderView,
)
from PySide6.QtCore import Qt, Signal

from app.core.excel_reader import ExcelReader


class SheetSelectionPage(QWidget):
    """Page 2: Sheet selection per file."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.reader = ExcelReader()
        self.sheet_selections = {}  # file_path -> (sheet_name, SheetInfo)
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Selección de hojas",
            "Elija la hoja de datos de cada archivo"
        )
        self._load_sheets()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(15)

        quick_layout = QHBoxLayout()

        self.first_sheet_btn = QPushButton(
            "\U0001F4C4  Usar primera hoja en todos"
        )
        self.first_sheet_btn.setObjectName("secondaryBtn")
        self.first_sheet_btn.clicked.connect(self._use_first_sheet_all)
        quick_layout.addWidget(self.first_sheet_btn)

        self.auto_detect_btn = QPushButton(
            "\U0001F50D  Detectar hoja con más datos"
        )
        self.auto_detect_btn.setObjectName("secondaryBtn")
        self.auto_detect_btn.clicked.connect(self._auto_detect_best)
        quick_layout.addWidget(self.auto_detect_btn)

        quick_layout.addStretch()
        layout.addLayout(quick_layout)

        self.sheet_tree = QTreeWidget()
        self.sheet_tree.setHeaderLabels([
            "Archivo", "Hoja", "Filas est.", "Columnas est.", "Selección"
        ])
        self.sheet_tree.setAlternatingRowColors(True)
        self.sheet_tree.setRootIsDecorated(True)
        self.sheet_tree.header().setStretchLastSection(True)
        self.sheet_tree.header().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.sheet_tree, 1)

    def _load_sheets(self):
        self.sheet_tree.clear()
        self.sheet_selections.clear()

        valid_files = getattr(self.main_window, 'valid_files', [])
        if not valid_files:
            return

        for file_info in valid_files:
            try:
                sheets = self.reader.get_sheets(file_info.path)
                file_info.sheets = sheets

                file_item = QTreeWidgetItem(self.sheet_tree)
                file_item.setText(0, file_info.filename)
                file_item.setExpanded(True)

                for sheet in sheets:
                    sheet_item = QTreeWidgetItem(file_item)
                    sheet_item.setText(1, sheet.name)
                    sheet_item.setText(2, str(sheet.rows_count))
                    sheet_item.setText(3, str(sheet.columns_count))

                    combo = QComboBox()
                    combo.addItems(["No usar", "Usar esta hoja"])
                    combo.currentIndexChanged.connect(
                        lambda idx, fi=file_info, si=sheet:
                        self._on_sheet_selected(fi, si, idx == 1)
                    )
                    self.sheet_tree.setItemWidget(sheet_item, 4, combo)

            except Exception as e:
                file_item = QTreeWidgetItem(self.sheet_tree)
                file_item.setText(0, f"{file_info.filename} - Error: {e}")

    def _on_sheet_selected(self, file_info, sheet_info, selected):
        key = file_info.path
        if selected:
            self.sheet_selections[key] = (sheet_info.name, sheet_info)
            sheet_info.selected = True
        elif key in self.sheet_selections:
            del self.sheet_selections[key]
            sheet_info.selected = False

        self.main_window.sheet_selections = self.sheet_selections

    def _use_first_sheet_all(self):
        for i in range(self.sheet_tree.topLevelItemCount()):
            file_item = self.sheet_tree.topLevelItem(i)
            if file_item.childCount() > 0:
                sheet_item = file_item.child(0)
                combo = self.sheet_tree.itemWidget(sheet_item, 4)
                if isinstance(combo, QComboBox):
                    combo.setCurrentIndex(1)

    def _auto_detect_best(self):
        for i in range(self.sheet_tree.topLevelItemCount()):
            file_item = self.sheet_tree.topLevelItem(i)
            best_idx = 0
            max_rows = 0
            for j in range(file_item.childCount()):
                rows_text = file_item.child(j).text(2)
                try:
                    rows = int(rows_text)
                    if rows > max_rows:
                        max_rows = rows
                        best_idx = j
                except ValueError:
                    pass
            if file_item.childCount() > 0:
                combo = self.sheet_tree.itemWidget(
                    file_item.child(best_idx), 4
                )
                if isinstance(combo, QComboBox):
                    combo.setCurrentIndex(1)
