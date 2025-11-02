# export.py (fixed full version)
import sys
import pandas as pd
import psycopg2
from datetime import datetime
from PyQt5 import QtWidgets
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QPushButton, QHBoxLayout,
    QDialog, QDateEdit, QComboBox, QFileDialog, QMessageBox, QTableWidget,
    QTableWidgetItem, QSizePolicy, QTextEdit, QSpacerItem, QHeaderView
)
from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtCore import Qt, QDate
import os
import traceback
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module='pandas')

# ---------------------- Use your DB connection function ----------------------
def get_db_connection():
    return psycopg2.connect(
        host="localhost",
        port="5432",
        database="companydb",
        user="postgres",
        password="Asd@123"
    )

# ---------- Helper: run query safely and return DataFrame or raise ----------
def run_select_query(sql):
    """Run a SELECT query and return pandas DataFrame. Raises Exception on error."""
    if not sql.strip().lower().startswith("select"):
        raise ValueError("Only SELECT (read-only) queries are allowed.")
    conn = None
    try:
        conn = get_db_connection()
        # pandas will accept a DB-API connection (warning may appear but it's fine)
        df = pd.read_sql_query(sql, conn)
        return df
    finally:
        if conn:
            try:
                conn.close()
            except:
                pass

# ----------------------- Preview dialog (table + actions) ------------------
class PreviewDialog(QDialog):
    def __init__(self, df, title="Preview", parent=None, filter_summary=None):
        super().__init__(parent)
        # keep a copy to avoid accidental external mutation
        self.df = df.copy()
        self.setWindowTitle(title)
        # ensure system window flags (minimize/maximize/close)
        self.setWindowFlags(Qt.Window)
        self.setMinimumSize(900, 540)
        self.setSizeGripEnabled(True)
        self.filter_summary = filter_summary
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)

        header_text = f"Total Records: {len(self.df)}"
        if self.filter_summary:
            header_text += f" — {self.filter_summary}"
        lbl = QLabel(header_text)
        lbl.setStyleSheet("font-weight:700; font-size:14px; margin:6px 0px;")
        v.addWidget(lbl, alignment=Qt.AlignLeft)

        # Table
        self.table = QTableWidget()
        cols = list(self.df.columns)
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setRowCount(len(self.df))
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QTableWidget.SelectRows)

        # Fill table with periodic processEvents to keep UI responsive
        row_count = len(self.df)
        for r in range(row_count):
            for c in range(len(cols)):
                try:
                    val = self.df.iat[r, c]
                except Exception:
                    val = ""
                it = QTableWidgetItem("" if val is None else str(val))
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.table.setItem(r, c, it)
            # keep UI alive for large tables
            if (r % 200) == 0:
                QApplication.processEvents()

        # Layout tweaks
        self.table.resizeColumnsToContents()
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.Interactive)

        v.addWidget(self.table)

        # Buttons row (centered)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_cancel = QPushButton("Cancel")
        btn_export = QPushButton("Export")
        for b in (btn_cancel, btn_export):
            b.setMinimumHeight(36)
            b.setMinimumWidth(110)
            b.setStyleSheet("font-size:13px; padding:6px;")
        btn_row.addWidget(btn_cancel)
        btn_row.addSpacing(14)
        btn_row.addWidget(btn_export)
        btn_row.addStretch(1)
        v.addLayout(btn_row)

        btn_cancel.clicked.connect(self.on_cancel)
        btn_export.clicked.connect(self.on_export)

    def on_cancel(self):
        ans = QMessageBox.question(self, "Confirm", "Close preview without exporting?",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans == QMessageBox.Yes:
            self.close()

    def on_export(self):
        default_name = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        path, _ = QFileDialog.getSaveFileName(self, "Save export", default_name,
                                             "CSV Files (*.csv);;Excel Files (*.xlsx)")
        if not path:
            return
        try:
            if path.lower().endswith(".xlsx"):
                self.df.to_excel(path, index=False)
            else:
                self.df.to_csv(path, index=False)
            QMessageBox.information(self, "Exported", f"Saved to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Export error", f"Failed to save file:\n{str(e)}")
# ---------------------------------------------------------------------------

# ---------------------------- Date range dialog ----------------------------
class DateRangeDialog(QDialog):
    def __init__(self, table_name, parent=None):
        super().__init__(parent)
        self.table_name = table_name
        self.setWindowTitle("Select date range")
        self.setMinimumSize(460, 320)
        self.setWindowFlags(Qt.Window)
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)
        title = QLabel("Select date range and options")
        title.setStyleSheet("font-weight:700; font-size:14px;")
        v.addWidget(title, alignment=Qt.AlignCenter)

        grid = QtWidgets.QGridLayout()

        grid.addWidget(QLabel("Start date:"), 0, 0)
        self.start = QDateEdit()
        self.start.setCalendarPopup(True)
        self.start.setDate(QDate.currentDate().addMonths(-1))
        self.start.setMinimumWidth(160)
        grid.addWidget(self.start, 0, 1)

        grid.addWidget(QLabel("End date:"), 1, 0)
        self.end = QDateEdit()
        self.end.setCalendarPopup(True)
        self.end.setDate(QDate.currentDate())
        self.end.setMinimumWidth(160)
        grid.addWidget(self.end, 1, 1)

        v.addLayout(grid)

        v.addSpacing(12)
        self.status_combo = None
        if self.table_name == "dq_anomalies":
            row2 = QHBoxLayout()
            row2.addWidget(QLabel("Completion:"))
            self.status_combo = QComboBox()
            self.status_combo.addItems(["All", "Completed (1)", "Not Completed (0)"])
            self.status_combo.setMinimumWidth(220)
            self.status_combo.setStyleSheet("font-size:13px; min-height:28px;")
            row2.addWidget(self.status_combo)
            v.addLayout(row2)

        v.addStretch(1)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.btn_proceed = QPushButton("Proceed")
        self.btn_proceed.setMinimumHeight(36)
        self.btn_proceed.setStyleSheet("font-size:14px; padding:6px;")
        btn_row.addWidget(self.btn_proceed)
        btn_row.addStretch(1)
        v.addLayout(btn_row)
# ---------------------------------------------------------------------------

# ---------------------------- Custom Query dialog --------------------------
class QueryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Custom Query")
        self.setMinimumSize(800, 520)
        self.setWindowFlags(Qt.Window)
        self._last_df = None
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)
        label = QLabel("Write SELECT query (read-only):")
        label.setStyleSheet("font-weight:700; font-size:13px;")
        v.addWidget(label)
        self.query_box = QTextEdit()
        self.query_box.setPlaceholderText("SELECT * FROM company_data WHERE ...")
        self.query_box.setMinimumHeight(180)
        v.addWidget(self.query_box)

        btn_row = QHBoxLayout()
        btn_run = QPushButton("Run")
        btn_run.setMinimumHeight(36)
        btn_run.setStyleSheet("font-size:14px; padding:6px;")
        btn_row.addStretch(1)
        btn_row.addWidget(btn_run)
        btn_row.addStretch(1)
        v.addLayout(btn_row)

        # status + view
        bottom_row = QHBoxLayout()
        self.result_label = QLabel("")
        bottom_row.addWidget(self.result_label)
        bottom_row.addStretch(1)
        self.btn_view = QPushButton("View Results")
        self.btn_view.setMinimumHeight(34)
        self.btn_view.setEnabled(False)
        bottom_row.addWidget(self.btn_view)
        v.addLayout(bottom_row)

        btn_run.clicked.connect(self.on_run)
        self.btn_view.clicked.connect(self.on_view)

    def on_run(self):
        query = self.query_box.toPlainText().strip()
        if not query:
            QMessageBox.warning(self, "Query", "Please enter a SELECT query.")
            return
        if not query.lower().startswith("select"):
            QMessageBox.warning(self, "Query", "Only SELECT queries allowed.")
            return

        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            df = run_select_query(query)
            self._last_df = df
            self.result_label.setText(f"Query OK — {len(df)} rows.")
            self.btn_view.setEnabled(len(df) > 0)
        except Exception as e:
            self._last_df = None
            self.result_label.setText("Query failed.")
            self.btn_view.setEnabled(False)
            QMessageBox.critical(self, "Query error", str(e))
        finally:
            QApplication.restoreOverrideCursor()

    def on_view(self):
        if self._last_df is None:
            QMessageBox.information(self, "No Data", "No results to view.")
            return
        # show preview as a non-modal window
        pv = PreviewDialog(self._last_df, title="Query Results", parent=self, filter_summary=None)
        pv.show()
        # keep reference so it doesn't get GC'd immediately
        pv.setAttribute(Qt.WA_DeleteOnClose, True)

# -------------------------- Main Export UI --------------------------------
class ExportWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Data Export Panel")
        self.setMinimumSize(820, 560)
        self.setWindowFlags(Qt.Window)
        self.setWindowIcon(QtGui.QIcon(r"C:\Users\Prashanth K\OneDrive\Desktop\DQ\resources\assets\Export.jpeg"))
        self._child_windows = []  # keep references to modeless windows
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)
        title = QLabel("Data Export Control Panel")
        title.setStyleSheet("font-size:20px; font-weight:700; margin:10px 0px;")
        v.addWidget(title, alignment=Qt.AlignCenter)

        # Buttons area
        btn_area = QVBoxLayout()
        btn_area.setSpacing(18)

        b_company = QPushButton("Export Company Data")
        b_dq = QPushButton("Export DQ Alerts")
        b_query = QPushButton("Custom Query Editor")

        for b in (b_company, b_dq, b_query):
            b.setMinimumHeight(48)
            b.setMinimumWidth(320)
            b.setStyleSheet("""
                QPushButton {
                    font-size:15px; padding:10px; border-radius:8px;
                    background: #ffffff; border:1px solid #d0d6e0;
                }
                QPushButton:hover { background: #f2f7ff; }
            """)

        b_company.clicked.connect(self.on_company)
        b_dq.clicked.connect(self.on_dq)
        b_query.clicked.connect(self.on_query)

        btn_area.addWidget(b_company, alignment=Qt.AlignCenter)
        btn_area.addWidget(b_dq, alignment=Qt.AlignCenter)
        btn_area.addWidget(b_query, alignment=Qt.AlignCenter)

        wrapper = QVBoxLayout()
        wrapper.addStretch(1)
        wrapper.addLayout(btn_area)
        wrapper.addStretch(2)

        v.addLayout(wrapper)

    def on_company(self):
        try:
            dlg = DateRangeDialog("company_data", parent=self)
            dlg.btn_proceed.clicked.connect(lambda: self.handle_date_proceed(dlg, "company_data"))
            dlg.show()  # modeless
            self._child_windows.append(dlg)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def on_dq(self):
        try:
            dlg = DateRangeDialog("dq_anomalies", parent=self)
            dlg.btn_proceed.clicked.connect(lambda: self.handle_date_proceed(dlg, "dq_anomalies"))
            dlg.show()
            self._child_windows.append(dlg)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def on_query(self):
        try:
            qd = QueryDialog(parent=self)
            qd.show()
            self._child_windows.append(qd)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def handle_date_proceed(self, dlg, table_name):
        try:
            start_q = dlg.start.date().toString("yyyy-MM-dd")
            end_q = dlg.end.date().toString("yyyy-MM-dd")

            # Build SQL using to_date(as_on,'DD-MM-YYYY') because stored format is DD-MM-YYYY
            if table_name == "company_data":
                sql = (
                    "SELECT * FROM company_data "
                    f"WHERE to_date(as_on, 'DD-MM-YYYY') BETWEEN '{start_q}'::date AND '{end_q}'::date"
                )
                summary = f"as_on: {start_q} → {end_q}"
            else:
                status = None
                sel = dlg.status_combo.currentText() if dlg.status_combo else "All"
                if sel == "Completed (1)":
                    status = "1"
                elif sel == "Not Completed (0)":
                    status = "0"
                extra = f" AND completed = '{status}'" if status is not None else ""
                sql = (
                    "SELECT * FROM dq_anomalies "
                    f"WHERE to_date(as_on, 'DD-MM-YYYY') BETWEEN '{start_q}'::date AND '{end_q}'::date {extra}"
                )
                summary = f"as_on: {start_q} → {end_q}" + (f", completed={status}" if status is not None else "")

            # run query and preview (non-blocking)
            try:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                df = run_select_query(sql)
            except Exception as e:
                QMessageBox.critical(self, "Query error", f"Could not fetch data:\n{str(e)}")
                return
            finally:
                QApplication.restoreOverrideCursor()

            if df is None or df.empty:
                QMessageBox.information(self, "No Data", "No rows found for selected range.")
                return

            # Show preview modelessly
            pv = PreviewDialog(df, title=f"Preview — {table_name}", parent=self, filter_summary=summary)
            pv.show()
            self._child_windows.append(pv)
            # close the date dialog (non-critical)
            try:
                dlg.close()
            except Exception:
                pass

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Unexpected error:\n{traceback.format_exc()}")

# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = ExportWindow()
    w.show()
    sys.exit(app.exec_())
