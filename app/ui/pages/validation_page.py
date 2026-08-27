import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QAbstractItemView, QCheckBox, QFrame, QProgressBar, QApplication
)
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QColor, QFont

from app.core.validation_worker import ValidationWorker


class ValidationPage(QWidget):
    """Page 7: Data validation — runs in background thread."""

    validation_complete = Signal()

    STATUS_PENDING = ("\u25CB", "Pendiente", "#95a5a6")
    STATUS_ACCEPTED = ("\u2705", "Aceptada", "#27ae60")
    STATUS_EXCLUDED = ("\u274C", "Excluida", "#e74c3c")
    STATUS_IGNORED = ("\u23F8", "Ignorada", "#f39c12")

    MAX_VISIBLE_ERRORS = 5000

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.validation_errors = []
        self._row_to_idx = {}
        self._rebuilding = False
        self._resolved_count = 0
        self._thread = None
        self._worker = None
        self._data_hash = None
        self._setup_ui()

    def on_activate(self):
        self.main_window.set_page_info(
            "Validaciones",
            "Validando datos en segundo plano..."
        )
        current_hash = self._compute_data_hash()
        if current_hash != self._data_hash or not self.validation_errors:
            self.main_window.set_next_enabled(False)
            self._start_validation()
        else:
            self.main_window.set_page_info(
                "Validaciones",
                "Seleccione filas y aplique una acci\u00f3n"
            )
            self.main_window.set_next_enabled(True)

    def _compute_data_hash(self):
        """Compute a simple hash of the data to detect changes."""
        dataframes = getattr(self.main_window, 'dataframes', {})
        if not dataframes:
            return None
        total_rows = sum(len(df) for df in dataframes.values())
        total_cols = sum(len(df.columns) for df in dataframes.values())
        return hash((total_rows, total_cols, tuple(sorted(dataframes.keys()))))

    # ==================================================================
    #  UI
    # ==================================================================

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(10)

        # Summary bar
        summary_layout = QHBoxLayout()

        self.error_count_label = QLabel("\u274C 0 errores")
        self.error_count_label.setStyleSheet(
            "color: #e74c3c; font-weight: bold; font-size: 14px;"
        )
        summary_layout.addWidget(self.error_count_label)

        self.warning_count_label = QLabel("\u26A0 0 advertencias")
        self.warning_count_label.setStyleSheet(
            "color: #f39c12; font-weight: bold; font-size: 14px;"
        )
        summary_layout.addWidget(self.warning_count_label)

        self.info_count_label = QLabel("\u2139 0 avisos")
        self.info_count_label.setStyleSheet(
            "color: #3498db; font-weight: bold; font-size: 14px;"
        )
        summary_layout.addWidget(self.info_count_label)

        summary_layout.addStretch()

        self.filter_combo = QComboBox()
        self.filter_combo.addItems([
            "Todos", "Errores", "Advertencias", "Info",
            "NIF/CIF", "Email", "Tel\u00e9fono", "Fechas", "Duplicados"
        ])
        self.filter_combo.currentTextChanged.connect(self._filter_errors)
        summary_layout.addWidget(QLabel("Filtrar:"))
        summary_layout.addWidget(self.filter_combo)

        layout.addLayout(summary_layout)

        # Progress bar (hidden initially)
        self.progress_widget = QWidget()
        progress_layout = QVBoxLayout(self.progress_widget)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(4)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        progress_layout.addWidget(self.progress_bar)

        progress_info_layout = QHBoxLayout()

        self.progress_status = QLabel("")
        self.progress_status.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        progress_info_layout.addWidget(self.progress_status)

        progress_info_layout.addStretch()

        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("dangerBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_validation)
        progress_info_layout.addWidget(self.cancel_btn)

        progress_layout.addLayout(progress_info_layout)
        layout.addWidget(self.progress_widget)

        # Selection controls
        sel_layout = QHBoxLayout()

        self.select_all_cb = QCheckBox("Seleccionar todas las filas")
        self.select_all_cb.toggled.connect(self._toggle_all)
        sel_layout.addWidget(self.select_all_cb)

        sel_layout.addStretch()

        self.checked_label = QLabel("0 de 0 procesadas")
        self.checked_label.setStyleSheet("color: #7f8c8d; font-size: 12px;")
        sel_layout.addWidget(self.checked_label)

        self.revalidate_btn = QPushButton("\U0001F504  Revalidar")
        self.revalidate_btn.setObjectName("secondaryBtn")
        self.revalidate_btn.clicked.connect(self._start_validation)
        sel_layout.addWidget(self.revalidate_btn)

        layout.addLayout(sel_layout)

        # Errors table
        self.errors_table = QTableWidget()
        self.errors_table.setColumnCount(9)
        self.errors_table.setHorizontalHeaderLabels([
            "", "Estado", "Tipo", "Severidad", "Archivo", "Columna",
            "Fila", "Valor", "Mensaje"
        ])
        self.errors_table.setAlternatingRowColors(True)
        self.errors_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.errors_table.horizontalHeader().setStretchLastSection(True)
        self.errors_table.horizontalHeader().setSectionResizeMode(
            8, QHeaderView.ResizeMode.Stretch
        )
        self.errors_table.setColumnWidth(0, 28)
        self.errors_table.setColumnWidth(1, 80)
        self.errors_table.setColumnWidth(2, 100)
        self.errors_table.setColumnWidth(3, 80)
        self.errors_table.setColumnWidth(4, 140)
        self.errors_table.setColumnWidth(5, 120)
        self.errors_table.setColumnWidth(6, 55)
        self.errors_table.setColumnWidth(7, 110)
        self.errors_table.itemChanged.connect(self._on_item_changed)

        layout.addWidget(self.errors_table, 1)

        # Actions
        actions_container = QFrame()
        actions_container.setObjectName("card")
        actions_container.setStyleSheet(
            "#card { background-color: #f8f9fa; border: 1px solid #dfe6e9; "
            "border-radius: 6px; padding: 10px; }"
        )
        actions_outer = QVBoxLayout(actions_container)
        actions_outer.setSpacing(8)

        desc_label = QLabel("<b>Aplicar a las filas marcadas:</b>")
        actions_outer.addWidget(desc_label)

        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(10)

        # Accept
        aw = QWidget()
        av = QVBoxLayout(aw)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(4)
        self.accept_btn = QPushButton("\u2705  Aceptar")
        self.accept_btn.setObjectName("primaryBtn")
        self.accept_btn.clicked.connect(lambda: self._apply_to_checked("accept"))
        av.addWidget(self.accept_btn)
        av.addWidget(QLabel("La fila se incluye en el resultado final"))
        av.itemAt(1).widget().setStyleSheet("color: #7f8c8d; font-size: 10px; padding-left: 4px;")
        actions_layout.addWidget(aw)

        # Exclude
        ew = QWidget()
        ev = QVBoxLayout(ew)
        ev.setContentsMargins(0, 0, 0, 0)
        ev.setSpacing(4)
        self.exclude_btn = QPushButton("\u274C  Excluir")
        self.exclude_btn.setObjectName("dangerBtn")
        self.exclude_btn.clicked.connect(lambda: self._apply_to_checked("exclude"))
        ev.addWidget(self.exclude_btn)
        ev.addWidget(QLabel("La fila se elimina del resultado final"))
        ev.itemAt(1).widget().setStyleSheet("color: #7f8c8d; font-size: 10px; padding-left: 4px;")
        actions_layout.addWidget(ew)

        # Ignore
        iw = QWidget()
        iv = QVBoxLayout(iw)
        iv.setContentsMargins(0, 0, 0, 0)
        iv.setSpacing(4)
        self.ignore_btn = QPushButton("\u23F8  Ignorar")
        self.ignore_btn.setObjectName("secondaryBtn")
        self.ignore_btn.clicked.connect(lambda: self._apply_to_checked("ignore"))
        iv.addWidget(self.ignore_btn)
        iv.addWidget(QLabel("El error se ignora, la fila se mantiene"))
        iv.itemAt(1).widget().setStyleSheet("color: #7f8c8d; font-size: 10px; padding-left: 4px;")
        actions_layout.addWidget(iw)

        # Reset
        rw = QWidget()
        rv = QVBoxLayout(rw)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(4)
        self.reset_btn = QPushButton("\U0001F504  Restablecer")
        self.reset_btn.setObjectName("secondaryBtn")
        self.reset_btn.clicked.connect(lambda: self._apply_to_checked("reset"))
        rv.addWidget(self.reset_btn)
        rv.addWidget(QLabel("Vuelve a estado pendiente"))
        rv.itemAt(1).widget().setStyleSheet("color: #7f8c8d; font-size: 10px; padding-left: 4px;")
        actions_layout.addWidget(rw)

        actions_layout.addStretch()

        self.accept_all_btn = QPushButton("Aceptar todas")
        self.accept_all_btn.setObjectName("secondaryBtn")
        self.accept_all_btn.clicked.connect(lambda: self._apply_to_all("accept"))
        actions_layout.addWidget(self.accept_all_btn)

        self.exclude_all_btn = QPushButton("Excluir todas")
        self.exclude_all_btn.setObjectName("secondaryBtn")
        self.exclude_all_btn.clicked.connect(lambda: self._apply_to_all("exclude"))
        actions_layout.addWidget(self.exclude_all_btn)

        actions_outer.addLayout(actions_layout)
        layout.addWidget(actions_container)

    # ==================================================================
    #  Background validation via QThread
    # ==================================================================

    def _start_validation(self):
        """Launch validation in a background thread."""
        dataframes = getattr(self.main_window, 'dataframes', {})
        analyses = getattr(self.main_window, 'analyses', {})

        if not dataframes:
            return

        # Build info tuples for the worker
        df_info = []
        for (file_path, sheet_name), df in dataframes.items():
            analysis = analyses.get((file_path, sheet_name), {})
            columns = analysis.get('columns', [])
            df_info.append((file_path, sheet_name, df, columns))

        if not df_info:
            return

        # Clean up previous thread
        self._cleanup_thread()

        # Show progress
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(df_info))
        self.progress_bar.setValue(0)
        self.progress_status.setText("Iniciando validaci\u00f3n...")
        self.cancel_btn.setVisible(True)

        self._data_hash = self._compute_data_hash()

        # Create worker and thread
        self._thread = QThread()
        self._worker = ValidationWorker(df_info)
        self._worker.moveToThread(self._thread)

        # Connect signals
        self._worker.progress.connect(self._on_progress)
        self._worker.status.connect(self._on_status)
        self._worker.error_occurred.connect(self._on_status)
        self._worker.finished.connect(self._on_validation_finished)

        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)

        self._thread.start()

    def _cancel_validation(self):
        """Cancel the running validation."""
        if self._worker:
            self._worker.cancel()
            self.progress_status.setText("Cancelando...")
            self.cancel_btn.setEnabled(False)

    def _cleanup_thread(self):
        """Clean up previous thread if still running."""
        if self._thread and self._thread.isRunning():
            if self._worker:
                self._worker.cancel()
            self._thread.quit()
            self._thread.wait(2000)

    def _on_progress(self, current, total):
        self.progress_bar.setValue(current)
        QApplication.processEvents()

    def _on_status(self, msg):
        self.progress_status.setText(msg)
        QApplication.processEvents()

    def _on_validation_finished(self, errors):
        """Called when the worker finishes (in the worker thread, signal brings it to main)."""
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        self.cancel_btn.setVisible(False)
        self.progress_status.setText("")

        self.main_window.set_page_info(
            "Validaciones",
            "Seleccione filas y aplique una acci\u00f3n"
        )

        self.validation_errors = list(errors)
        self.main_window.validation_errors = self.validation_errors
        self._rebuild_table()
        self.main_window.set_next_enabled(True)
        self.validation_complete.emit()

    # ==================================================================
    #  Table display
    # ==================================================================

    def _rebuild_table(self):
        self._rebuilding = True
        self.errors_table.setSortingEnabled(False)
        self.errors_table.setUpdatesEnabled(False)

        errors = self.validation_errors
        n = len(errors)
        visible_n = min(n, self.MAX_VISIBLE_ERRORS)

        self.errors_table.setRowCount(0)
        self.errors_table.setRowCount(visible_n)
        self._row_to_idx.clear()

        error_count = warning_count = info_count = 0
        all_processed = n > 0

        bold_font = QFont("", -1, QFont.Weight.Bold)
        sev_colors = {
            "error": QColor("#e74c3c"),
            "warning": QColor("#f39c12"),
            "info": QColor("#3498db"),
        }
        status_colors = {
            self.STATUS_PENDING[1]: QColor(self.STATUS_PENDING[2]),
            self.STATUS_ACCEPTED[1]: QColor(self.STATUS_ACCEPTED[2]),
            self.STATUS_EXCLUDED[1]: QColor(self.STATUS_EXCLUDED[2]),
            self.STATUS_IGNORED[1]: QColor(self.STATUS_IGNORED[2]),
        }

        for row in range(visible_n):
            err = errors[row]
            self._row_to_idx[row] = row

            if err.severity == "error":
                error_count += 1
            elif err.severity == "warning":
                warning_count += 1
            else:
                info_count += 1
            if not err.resolved:
                all_processed = False

            check_item = QTableWidgetItem()
            check_item.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
            )
            check_item.setCheckState(
                Qt.CheckState.Checked if err.resolved else Qt.CheckState.Unchecked
            )
            self.errors_table.setItem(row, 0, check_item)

            icon, text, color = self._get_status_info(err)
            status_item = QTableWidgetItem(f" {icon} {text}")
            status_item.setForeground(status_colors.get(text, QColor(color)))
            status_item.setFont(bold_font)
            self.errors_table.setItem(row, 1, status_item)

            self.errors_table.setItem(row, 2, QTableWidgetItem(err.issue_type))

            severity_item = QTableWidgetItem(err.severity.upper())
            severity_item.setForeground(sev_colors.get(err.severity, QColor("#7f8c8d")))
            severity_item.setFont(bold_font)
            self.errors_table.setItem(row, 3, severity_item)

            self.errors_table.setItem(row, 4, QTableWidgetItem(err.file or ""))
            self.errors_table.setItem(row, 5, QTableWidgetItem(err.column or ""))
            self.errors_table.setItem(
                row, 6, QTableWidgetItem(str(err.row) if err.row else "")
            )
            self.errors_table.setItem(row, 7, QTableWidgetItem(""))
            self.errors_table.setItem(row, 8, QTableWidgetItem(err.message))

        self.error_count_label.setText(f"\u274C {error_count} errores")
        self.warning_count_label.setText(f"\u26A0 {warning_count} advertencias")
        self.info_count_label.setText(f"\u2139 {info_count} avisos")

        self.select_all_cb.blockSignals(True)
        self.select_all_cb.setChecked(all_processed)
        self.select_all_cb.blockSignals(False)

        self._resolved_count = sum(1 for e in errors if e.resolved)
        self._update_checked_count()

        self.errors_table.setUpdatesEnabled(True)
        self.errors_table.setSortingEnabled(True)
        self._rebuilding = False

    def _get_status_info(self, err):
        if not err.resolved:
            return self.STATUS_PENDING
        if err.resolution == "accept":
            return self.STATUS_ACCEPTED
        elif err.resolution == "exclude":
            return self.STATUS_EXCLUDED
        elif err.resolution == "ignore":
            return self.STATUS_IGNORED
        return self.STATUS_PENDING

    def _on_item_changed(self, item):
        if self._rebuilding:
            return
        if item.column() != 0:
            return
        row = item.row()
        idx = self._row_to_idx.get(row)
        if idx is None or idx >= len(self.validation_errors):
            return
        err = self.validation_errors[idx]
        checked = item.checkState() == Qt.CheckState.Checked
        if checked == err.resolved:
            return
        err.resolved = checked
        if not checked:
            err.resolution = ""
        self._resolved_count += 1 if checked else -1
        self._resolved_count = max(0, self._resolved_count)
        self._update_checked_count()

        icon, text, color = self._get_status_info(err)
        status_item = self.errors_table.item(row, 1)
        if status_item is not None:
            status_item.setText(f" {icon} {text}")

    def _update_checked_count(self):
        total = len(self.validation_errors)
        text = f"{self._resolved_count} de {total} procesadas"
        if total > self.MAX_VISIBLE_ERRORS:
            text += f"  (mostrando las {self.MAX_VISIBLE_ERRORS} primeras)"
        self.checked_label.setText(text)

    def _toggle_all(self, checked):
        for idx in range(len(self.validation_errors)):
            self.validation_errors[idx].resolved = checked
            if not checked:
                self.validation_errors[idx].resolution = ""
        self._rebuild_table()

    def _apply_to_checked(self, action):
        for idx in range(len(self.validation_errors)):
            if self.validation_errors[idx].resolved:
                if action == "reset":
                    self.validation_errors[idx].resolved = False
                    self.validation_errors[idx].resolution = ""
                else:
                    self.validation_errors[idx].resolution = action
        self.main_window.validation_errors = self.validation_errors
        self._rebuild_table()

    def _apply_to_all(self, action):
        for err in self.validation_errors:
            err.resolved = True
            err.resolution = action
        self.main_window.validation_errors = self.validation_errors
        self._rebuild_table()

    def _filter_errors(self, filter_text):
        for row in range(self.errors_table.rowCount()):
            show = True
            severity_item = self.errors_table.item(row, 3)
            type_item = self.errors_table.item(row, 2)

            if filter_text == "Errores":
                show = severity_item and severity_item.text() == "ERROR"
            elif filter_text == "Advertencias":
                show = severity_item and severity_item.text() == "WARNING"
            elif filter_text == "Info":
                show = severity_item and severity_item.text() == "INFO"
            elif filter_text != "Todos":
                show = type_item and filter_text.lower() in type_item.text().lower()

            self.errors_table.setRowHidden(row, not show)
