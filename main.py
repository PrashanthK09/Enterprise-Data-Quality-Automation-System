# main_fixed.py
# Data Quality Dashboard (final corrected UI)
# Fixes:
# 1. Centered and balanced Filter + Search row alignment.
# 2. Dynamic table width fit while keeping interactive column resizing.
# 3. No logic, triggers, or workflow removed — fully preserved functionality.

import sys
import os
import subprocess
import importlib.util
from datetime import datetime
import psycopg2
from PyQt5 import QtWidgets, QtGui, QtCore
import importlib.util

PROJECT_PATH = r"C:\Users\Prashanth K\OneDrive\Desktop\DQ"
RES_PATH = os.path.join(PROJECT_PATH, "resources")
ASSETS_PATH = os.path.join(RES_PATH, "assets")

ASSET_BG_CREATIVE = "Creative.png"
ASSET_LOGO = "Logo.png"
ASSET_WINDOW_ICON = "Window_icon.png"
ASSET_ICON_CONNECT = "Connect.png"
ASSET_ICON_LOAD = "Load.png"
ASSET_ICON_CHECK = "Check.png"
ASSET_ICON_REFRESH = "Refresh.png"
ASSET_ICON_UPDATE = "Update.png"
ASSET_ICON_EXPORT = "Export.png"
ASSET_ICON_POWERBI = "Power BI.png"

SCRIPT_CHECK = os.path.join(RES_PATH, "check.py")
SCRIPT_REFRESH = os.path.join(RES_PATH, "refresh.py")
SCRIPT_UPDATE = os.path.join(RES_PATH, "Update.py")
SCRIPT_EXPORT = os.path.join(RES_PATH, "export.py")
SCRIPT_ANALYTICS = os.path.join(RES_PATH, "Analytics.py")
DB_CONFIG_PATH = os.path.join(RES_PATH, "db_config.py")


def asset_path(name):
    if not name or not os.path.isdir(ASSETS_PATH):
        return None
    direct = os.path.join(ASSETS_PATH, name)
    if os.path.exists(direct):
        return direct
    base_name = os.path.splitext(name)[0].lower()
    for f in os.listdir(ASSETS_PATH):
        fp = os.path.join(ASSETS_PATH, f)
        if os.path.isfile(fp):
            if f.lower() == name.lower():
                return fp
            if os.path.splitext(f)[0].lower() == base_name:
                return fp
    return None


def load_db_config(path=DB_CONFIG_PATH):
    if not os.path.exists(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location("dbcfg", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return getattr(mod, "DB_CONFIG", None)
    except Exception:
        return None


class SimpleOverlay(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setVisible(False)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, False)
        self.label = QtWidgets.QLabel("", self)
        self.label.setStyleSheet("color:white; font-weight:600; font-size:14px;")
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.setStyleSheet("background: rgba(0,0,0,0.45); border-radius:6px;")

    def show_message(self, text):
        self.label.setText(text)
        self.setVisible(True)
        self.raise_()

    def hide_message(self):
        self.setVisible(False)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.label.setGeometry(0, 0, self.width(), self.height())


class DataQualityDashboard(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Data Quality Health Monitoring")
        self.resize(1360, 820)

        win_icon = asset_path(ASSET_WINDOW_ICON) or asset_path(ASSET_LOGO)
        if win_icon:
            self.setWindowIcon(QtGui.QIcon(win_icon))

        self.conn = None
        self.data = []
        self.filtered = []
        self.page = 0
        self.page_size = 25

        self._build_ui()
        self._apply_theme()

        self.overlay = SimpleOverlay(self.table)
        self._position_overlay()

    def _build_ui(self):
        central = QtWidgets.QWidget()
        central.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setCentralWidget(central)
        main_v = QtWidgets.QVBoxLayout(central)
        main_v.setContentsMargins(10, 10, 10, 10)
        main_v.setSpacing(8)

        # Title bar
        title_h = QtWidgets.QHBoxLayout()
        title_h.setAlignment(QtCore.Qt.AlignCenter)
        main_v.addLayout(title_h)

        logo = asset_path(ASSET_LOGO)
        if logo:
            lbl = QtWidgets.QLabel()
            lbl.setPixmap(QtGui.QPixmap(logo).scaledToHeight(42, QtCore.Qt.SmoothTransformation))
            title_h.addWidget(lbl)

        title_lbl = QtWidgets.QLabel("Data Quality Control Tool")
        title_lbl.setStyleSheet("font-size:18px; font-weight:700;")
        title_h.addWidget(title_lbl)

        # Toolbar card
        card = QtWidgets.QFrame()
        card.setObjectName("topCard")
        card.setStyleSheet("QFrame#topCard { border-radius:10px; background: rgba(255,255,255,0.95); }")
        card_layout = QtWidgets.QVBoxLayout(card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.setSpacing(6)
        main_v.addWidget(card)

        # Buttons row (centered)
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setAlignment(QtCore.Qt.AlignCenter)
        card_layout.addLayout(btn_row)

        def mk_btn(text, icon, func=None, width=110):
            b = QtWidgets.QPushButton(text)
            b.setFixedHeight(36)
            b.setMinimumWidth(width)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setStyleSheet("""
                QPushButton {
                    background:#fff; border:1px solid #cfd8e3;
                    border-radius:6px; padding:6px;
                }
                QPushButton:hover { background:#f2f6fb; }
            """)
            if icon and asset_path(icon):
                b.setIcon(QtGui.QIcon(asset_path(icon)))
                b.setIconSize(QtCore.QSize(18, 18))
            if func:
                b.clicked.connect(func)
            return b

        self.btn_connect = mk_btn("Connect", ASSET_ICON_CONNECT, self.connect_to_db, 120)
        self.btn_load = mk_btn("Load", ASSET_ICON_LOAD, self.load_window, 90)
        self.btn_check = mk_btn("Check", ASSET_ICON_CHECK, self.run_check)
        self.btn_refresh = mk_btn("Refresh", ASSET_ICON_REFRESH, self.run_refresh)
        self.btn_update = mk_btn("Update", ASSET_ICON_UPDATE, self.run_update_main)
        self.btn_export = mk_btn("Export", ASSET_ICON_EXPORT, self.run_export, 100)
        self.btn_analytics = mk_btn("DQ Analytics", ASSET_ICON_POWERBI, self.open_analytics, 130)

        for b in (
            self.btn_connect, self.btn_load, self.btn_check,
            self.btn_refresh, self.btn_update, self.btn_export, self.btn_analytics
        ):
            btn_row.addWidget(b)
            btn_row.addSpacing(6)

        # Connection status
        self.conn_status = QtWidgets.QLabel("")
        self.conn_status.setStyleSheet("font-weight:600; color:darkgreen;")
        main_v.addWidget(self.conn_status, alignment=QtCore.Qt.AlignCenter)

        # Filter + Search row — now balanced and centered
        ctrl_row = QtWidgets.QHBoxLayout()
        ctrl_row.setAlignment(QtCore.Qt.AlignCenter)
        ctrl_row.setSpacing(30)
        card_layout.addLayout(ctrl_row)

        filter_box = QtWidgets.QHBoxLayout()
        filter_box.setSpacing(8)
        filter_lbl = QtWidgets.QLabel("Filter:")
        filter_lbl.setFixedWidth(40)
        filter_box.addWidget(filter_lbl)

        combo_style = """
            QComboBox {
                background:white; color:#111;
                border:1px solid #b0b0b0; border-radius:4px; padding:4px;
            }
            QComboBox QAbstractItemView {
                background:#fff; color:#000;
                selection-background-color:#dbeffa; selection-color:#000;
            }
        """

        self.filter_col = QtWidgets.QComboBox()
        self.filter_col.addItems([
            "DQ ID", "Rule Description", "Column Name", "Value",
            "Error Type", "Comments", "Completed"
        ])
        self.filter_col.setFixedWidth(180)
        self.filter_col.setStyleSheet(combo_style)
        self.filter_col.currentIndexChanged.connect(self._populate_filter_values)
        filter_box.addWidget(self.filter_col)

        self.filter_val = QtWidgets.QComboBox()
        self.filter_val.addItem("All")
        self.filter_val.setFixedWidth(200)
        self.filter_val.setStyleSheet(combo_style)
        self.filter_val.currentIndexChanged.connect(self.apply_filters)
        filter_box.addWidget(self.filter_val)

        ctrl_row.addLayout(filter_box)

        # Search
        search_box = QtWidgets.QHBoxLayout()
        search_box.setSpacing(6)
        search_lbl = QtWidgets.QLabel("Search:")
        search_lbl.setFixedWidth(50)
        search_box.addWidget(search_lbl)
        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setPlaceholderText("live search...")
        self.search_input.setFixedWidth(420)
        self.search_input.textChanged.connect(self.apply_filters)
        search_box.addWidget(self.search_input)
        
        ctrl_row.addLayout(search_box)
        
        # Table card
        tbl_card = QtWidgets.QFrame()
        tbl_card.setObjectName("tblCard")
        tbl_card.setStyleSheet("""
            QFrame#tblCard {
                border-radius:8px; background:#fff; padding:6px;
            }
            QTableWidget {
                gridline-color:#e6eef6; font-size:13px;
                selection-background-color:#dbeffa;
                selection-color:#000000;   /* keep text visible when selected */
                color:#111111;
            }
            QTableWidget::item:selected {
                background-color:#dbeffa;
                color:#000000;
            }
            QHeaderView::section {
                background:#f5f7fb; padding:8px;
                border:1px solid #e1e7ef; font-weight:600;
            }
        """)
        tbl_layout = QtWidgets.QVBoxLayout(tbl_card)
        tbl_layout.setContentsMargins(4, 4, 4, 4)
        main_v.addWidget(tbl_card, 1)

        headers = [
            "DQ ID", "Rule Description", "Column Name", "Value",
            "Error Type", "Comments", "Correct Value", "Completed"
        ]

        self.table = QtWidgets.QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(headers)

        # Set precise column widths for better visual balance
        self.table.setColumnWidth(0, 130)   # DQ ID
        self.table.setColumnWidth(1, 420)   # Rule Description
        self.table.setColumnWidth(2, 190)   # Column Name
        self.table.setColumnWidth(3, 180)   # Value
        self.table.setColumnWidth(4, 160)   # Error Type (dropdown)
        self.table.setColumnWidth(5, 300)   # Comments
        self.table.setColumnWidth(6, 180)   # Correct Value
        self.table.setColumnWidth(7, 150)   # Completed (Save button)

        self.validate_row_enable = True

        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QtWidgets.QTableWidget.SelectRows)
        self.table.setSelectionMode(QtWidgets.QTableWidget.ExtendedSelection)
        self.table.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectItems)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)


        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.Interactive)
        header.setStretchLastSection(True)
        header.setSectionsMovable(True)
        header.setCascadingSectionResizes(True)  # ✅ live resize update for cells
        header.setHighlightSections(False)

        # Connect resize signal to live refresh of widgets (dropdowns/buttons)
        header.sectionResized.connect(self._refresh_table_widgets)

        tbl_layout.addWidget(self.table)

        # Pagination row
        pag_row = QtWidgets.QHBoxLayout()
        pag_row.setAlignment(QtCore.Qt.AlignCenter)
        main_v.addLayout(pag_row)

        self.btn_prev = QtWidgets.QPushButton("Previous")
        self.btn_prev.setFixedSize(90, 28)
        self.btn_prev.clicked.connect(self.prev_page)
        self.btn_prev.setStyleSheet("QPushButton{border:1px solid #bfcad9;border-radius:4px;background:#fff;}")
        pag_row.addWidget(self.btn_prev)

        # Spacer to push center group
        pag_row.addStretch(1)

        # Center page indicator group
        center_box = QtWidgets.QHBoxLayout()
        center_box.setAlignment(QtCore.Qt.AlignCenter)
        self.page_edit = QtWidgets.QLineEdit("1")
        self.page_edit.setFixedSize(60, 28)
        self.page_edit.setAlignment(QtCore.Qt.AlignCenter)
        self.page_edit.returnPressed.connect(self._jump_to_page)
        self.page_edit.setStyleSheet("border:1px solid #d0d8e6;border-radius:4px;")
        center_box.addWidget(self.page_edit)

        self.page_label = QtWidgets.QLabel("/ 0 (Total 0)")
        center_box.addWidget(self.page_label)

        pag_row.addLayout(center_box)

        # Spacer to keep symmetry
        pag_row.addStretch(1)

        self.btn_next = QtWidgets.QPushButton("Next")
        self.btn_next.setFixedSize(90, 28)
        self.btn_next.clicked.connect(self.next_page)
        self.btn_next.setStyleSheet("QPushButton{border:1px solid #bfcad9;border-radius:4px;background:#fff;}")
        pag_row.addWidget(self.btn_next)

        self._add_table_context_actions()
        self._item_change_guard = False

    def _refresh_table_widgets(self):
        # Forces immediate geometry update for embedded widgets like QComboBox/QPushButton
        for row in range(self.table.rowCount()):
            for col in range(self.table.columnCount()):
                widget = self.table.cellWidget(row, col)
                if widget:
                    widget.setGeometry(self.table.visualItemRect(self.table.item(row, col)))
        self.table.viewport().update()


    def _apply_theme(self):
        bg = asset_path(ASSET_BG_CREATIVE)
        css = []
        if bg and os.path.exists(bg):
            bg_url = QtCore.QUrl.fromLocalFile(bg).toString()
            css.append(f'QMainWindow, QMainWindow QWidget {{ background-image: url("{bg_url}"); background-position: center; background-repeat: no-repeat; background-attachment: fixed; }}')
        else:
            css.append("QMainWindow { background-color: #f4f6f8; }")

        css.append("""
            QTableWidget { background: rgba(255,255,255,1); }
            QHeaderView::section { padding:8px; }
            QComboBox, QLineEdit { font-size:13px; }
        """)
        self.setStyleSheet("\n".join(css))

    def connect_to_db(self):
        cfg = load_db_config()
        if not cfg:
            cfg = load_db_config(os.path.join(PROJECT_PATH, "db_config.py"))
        if not cfg:
            self.conn_status.setText("db_config missing")
            self.conn_status.setStyleSheet("color: red; font-weight:600;")
            return
        try:
            if self.conn:
                cur = self.conn.cursor()
                cur.execute("SELECT 1;")
                cur.close()
                self.conn_status.setText("Connected")
                self.conn_status.setStyleSheet("color: green; font-weight:600;")
                return
            self.conn = psycopg2.connect(
                dbname=cfg.get("dbname"),
                user=cfg.get("user"),
                password=cfg.get("password"),
                host=cfg.get("host"),
                port=cfg.get("port")
            )
            self.conn.autocommit = False
            self.conn_status.setText("Connected")
            self.conn_status.setStyleSheet("color: green; font-weight:600;")
        except Exception as e:
            self.conn = None
            self.conn_status.setText("Connection failed")
            self.conn_status.setStyleSheet("color: red; font-weight:600;")
            print("Connection error:", e)

    def _ensure_connection(self):
        if not self.conn:
            self.connect_to_db()
        return self.conn is not None

    def load_window(self):
        if not self._ensure_connection():
            return
        cur = self.conn.cursor()
        try:
            cur.execute("""
                SELECT dq_id, rule_description, column_name, value, error_type, comments, correct_value, completed, reviewed_date
                FROM dq_anomalies_staging
                ORDER BY COALESCE(NULLIF(TRIM(completed), ''), '0')::int ASC, reviewed_date DESC NULLS LAST, dq_id;
            """)
            rows = cur.fetchall()
            cur.close()
            self.data = rows
            self.apply_filters()
            self._transient_status(f"Loaded {len(rows)} alerts")
        except Exception as e:
            try: cur.close()
            except Exception: pass
            print("Load error:", e)
            self._transient_status("Load failed", error=True)

    def run_refresh(self):
        if not self._ensure_connection():
            return
        if not os.path.exists(SCRIPT_REFRESH):
            self._transient_status("refresh missing", error=True)
            return
        self._position_overlay()
        self.overlay.show_message("Refreshing...")
        proc = QtCore.QProcess(self)
        proc.setProgram(sys.executable)
        proc.setArguments([SCRIPT_REFRESH])
        proc.finished.connect(lambda code, st: self._on_subproc_done(code, "Refresh", reload_after=True))
        proc.start()

    def run_check(self):
        if not self._ensure_connection():
            return
        if not os.path.exists(SCRIPT_CHECK):
            self._transient_status("check missing", error=True)
            return
        self._position_overlay()
        self.overlay.show_message("Running checks...")
        proc = QtCore.QProcess(self)
        proc.setProgram(sys.executable)
        proc.setArguments([SCRIPT_CHECK])
        proc.finished.connect(lambda code, st: self._on_subproc_done(code, "Check", reload_after=True))
        proc.start()

    def run_update_main(self):
        if not self._ensure_connection():
            return
        if not os.path.exists(SCRIPT_UPDATE):
            self._transient_status("update missing", error=True)
            return
        subprocess.Popen([sys.executable, SCRIPT_UPDATE])
        self._transient_status("Update started")

    def run_export(self):
        if not os.path.exists(SCRIPT_EXPORT):
            try:
                import json
                out = []
                cols = ["dq_id", "rule_description", "column_name", "value", "error_type", "comments", "correct_value", "completed", "reviewed_date"]
                for r in self.filtered:
                    out.append(dict(zip(cols, r)))
                fname = os.path.join(PROJECT_PATH, f"dq_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
                with open(fname, "w", encoding="utf-8") as f:
                    json.dump(out, f, default=str, indent=2)
                self._transient_status(f"Exported: {os.path.basename(fname)}")
            except Exception as e:
                print("Export fallback error:", e)
                self._transient_status("Export failed", error=True)
            return
        subprocess.Popen([sys.executable, SCRIPT_EXPORT])
        self._transient_status("Export started")

    def open_analytics(self):
        try:
            analytics_path = os.path.join(RES_PATH, "Analytics.py")
            if not os.path.exists(analytics_path):
                raise FileNotFoundError(f"Analytics script not found at: {analytics_path}")
            subprocess.Popen([sys.executable, analytics_path])
            self._transient_status("Opening Power BI Dashboard...")
        except Exception as e:
            self._transient_status(f"Failed to open Analytics: {e}", error=True)


    def _on_subproc_done(self, code, name, reload_after=False):
        self.overlay.hide_message()
        if code == 0:
            self._transient_status(f"{name} finished")
            if reload_after:
                self.load_window()
        else:
            self._transient_status(f"{name} failed", error=True)

    def _populate_filter_values(self):
        col = self.filter_col.currentText()
        vals = set()
        for r in self.data:
            dqid = (r[0] or "") if len(r) > 0 else ""
            rd = (r[1] or "") if len(r) > 1 else ""
            coln = (r[2] or "") if len(r) > 2 else ""
            val = (r[3] or "") if len(r) > 3 else ""
            et = (r[4] or "") if len(r) > 4 else ""
            comm = (r[5] or "") if len(r) > 5 else ""
            comp = "Saved" if str((r[7] if len(r) > 7 else "")) == "1" else "Pending"
            if col == "DQ ID":
                vals.add(str(dqid))
            elif col == "Rule Description":
                vals.add(rd[:80])
            elif col == "Column Name":
                vals.add(coln or "null")
            elif col == "Value":
                vals.add(str(val) if val else "null")
            elif col == "Error Type":
                vals.add(et or "null")
            elif col == "Comments":
                vals.add(comm or "null")
            elif col == "Completed":
                vals.add(comp)
        self.filter_val.blockSignals(True)
        self.filter_val.clear()
        self.filter_val.addItem("All")
        for v in sorted(vals):
            self.filter_val.addItem(str(v))
        self.filter_val.blockSignals(False)

    def apply_filters(self):
        search = (self.search_input.text() or "").strip().lower()
        col = self.filter_col.currentText()
        val = (self.filter_val.currentText() or "All")
        out = []
        for r in self.data:
            dqid = (r[0] or "") if len(r) > 0 else ""
            rd = (r[1] or "") if len(r) > 1 else ""
            coln = (r[2] or "") if len(r) > 2 else ""
            valr = (r[3] or "") if len(r) > 3 else ""
            et = (r[4] or "") if len(r) > 4 else ""
            comm = (r[5] or "") if len(r) > 5 else ""
            comp = "Saved" if str((r[7] if len(r) > 7 else "")) == "1" else "Pending"
            fields = {
                "DQ ID": str(dqid),
                "Rule Description": rd,
                "Column Name": coln,
                "Value": str(valr),
                "Error Type": et,
                "Comments": comm,
                "Completed": comp
            }
            if val != "All" and fields[col] != val:
                continue
            if search and not any(search in (str(v) or "").lower() for v in fields.values()):
                continue
            out.append(r)
        self.filtered = out
        self._calc_page_size()
        self.page = 0
        self._refresh_pagination()

    def _calc_page_size(self):
        vh = self.table.viewport().height() or 400
        row_h = 28
        self.page_size = max(5, vh // row_h)

    def _refresh_pagination(self):
        """Refresh current page view and pagination controls correctly."""
        try:
            # --- Always enforce fixed page size ---
            self.page_size = 25

            # --- Sort pending (0) first, reviewed (1) last ---
            # completed field is index 7 in your tuple
            self.filtered.sort(key=lambda x: int(str(x[7] or 0)))

            # --- Pagination calculation ---
            total = len(self.filtered)
            pages = max(1, (total + self.page_size - 1) // self.page_size)
            if self.page >= pages:
                self.page = pages - 1

            start = self.page * self.page_size
            end = start + self.page_size
            page_rows = self.filtered[start:end]

            # --- Repopulate table for current page ---
            self._populate_table(page_rows)

            # --- Update page label and buttons ---
            self.page_label.setText(f"/ {pages}  (Total {total})")
            self.page_edit.setText(str(self.page + 1))
            self.btn_prev.setEnabled(self.page > 0)
            self.btn_next.setEnabled(self.page < pages - 1)

            # --- Ensure table widgets (combos, edits, etc.) refreshed ---
            self._refresh_table_widgets()

            # --- Keep selection at same logical position ---
            current_row = self.table.currentRow()
            if current_row < 0:
                current_row = 0
            self.table.setCurrentCell(current_row, 0)

        except Exception as e:
            print(f"[Pagination Refresh Error] {e}")


    def prev_page(self):
        if self.page > 0:
            self.page -= 1
            self._refresh_pagination()

    def next_page(self):
        self.page += 1
        self._refresh_pagination()

    def _jump_to_page(self):
        try:
            p = int(self.page_edit.text().strip())
            total = len(self.filtered)
            pages = max(1, (total + self.page_size - 1) // self.page_size)
            p = max(1, min(p, pages))
            self.page = p - 1
            self._refresh_pagination()
        except Exception:
            pass

    def open_analytics(self):
        try:
            # Determine resources path and analytics script
            analytics_path = os.path.join(RES_PATH, "Analytics.py")

            # Simple ASCII-only debug (safe for all consoles)
            print("DEBUG -> looking for:", analytics_path)

            if not os.path.exists(analytics_path):
                raise FileNotFoundError(f"Analytics script not found at: {analytics_path}")

            # Run the Analytics.py script directly with the same Python interpreter
            subprocess.Popen([sys.executable, analytics_path])
            self._transient_status("Opening Power BI Dashboard...")

        except Exception as e:
            # Show friendly UI message and print full traceback to console
            self._transient_status(f"Failed to open Analytics: {e}", error=True)
            import traceback
            traceback.print_exc()

    def _populate_table(self, rows):
        """Populate table (25 rows per page) with proper editability & working save."""
        self.table.setRowCount(0)

        for ridx, r in enumerate(rows):
            self.table.insertRow(ridx)
            dq_id = r[0]; rule_desc = r[1]; coln = r[2]; val = r[3]
            et = r[4]; comm = r[5]; corr = r[6]; completed = str(r[7]) == "1"

            # --- Non-editable but selectable columns (0–3) ---
            for c_idx, data in enumerate([dq_id, rule_desc, coln, val]):
                item = QtWidgets.QTableWidgetItem(str(data or ""))
                item.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
                item.setTextAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignCenter)
                self.table.setItem(ridx, c_idx, item)

            # --- Error Type dropdown (editable only by click, not scroll) ---
            combo = QtWidgets.QComboBox()
            combo.addItems(["", "Manual", "Technical Error", "Incorrect Data", "Others"])
            combo.setEditable(True)
            combo.lineEdit().setReadOnly(True)
            combo.lineEdit().setAlignment(QtCore.Qt.AlignCenter)
            combo.setStyleSheet("QComboBox { background:white; color:black; }")
            if et:
                combo.setCurrentText(et)

            # Disable wheel scroll changes
            combo.wheelEvent = lambda event: None

            # Capture dq_id safely (avoid closure issue)
            combo.currentIndexChanged.connect(lambda _, dq_id=dq_id: self._on_row_editable_change_by_dq(dq_id))
            self.table.setCellWidget(ridx, 4, combo)

            # --- Comments (editable) ---
            it4 = QtWidgets.QTableWidgetItem(comm or "")
            it4.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEditable | QtCore.Qt.ItemIsEnabled)
            it4.setTextAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft)
            self.table.setItem(ridx, 5, it4)

            # --- Correct Value (editable) ---
            it5 = QtWidgets.QTableWidgetItem(corr or "")
            it5.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEditable | QtCore.Qt.ItemIsEnabled)
            it5.setTextAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft)
            self.table.setItem(ridx, 6, it5)

            # --- Save/Update button (fixed dq_id capture) ---
            btn = QtWidgets.QPushButton("Update" if completed else "Save")
            btn.setEnabled(False)
            btn.clicked.connect(lambda _, dq_id=dq_id: self._save_update(dq_id))
            btn.setStyleSheet(
                "QPushButton { border:1px solid #bfcad9; border-radius:4px; padding:4px; background:white; }"
                "QPushButton:hover { background:#f3f6fa; }"
            )
            self.table.setCellWidget(ridx, 7, btn)

        # --- Safely reconnect the change event handler so edits enable the Save button ---
        try:
            # disconnect any previous handler that may be connected
            self.table.itemChanged.disconnect()
        except Exception:
            pass

        # connect to our handler so editing comment/correct value triggers validation
        self.table.itemChanged.connect(self._on_item_changed)

        # --- Enable/disable Save buttons based on current row content ---
        for i in range(self.table.rowCount()):
            try:
                self._validate_row_enable(i)
            except Exception:
                pass

    def _on_item_changed(self, itm):
        """
        Called when a QTableWidgetItem changes (user edited Comments/Correct Value).
        Enables the Save/Update button for that row if validation passes.
        Uses _item_change_guard to avoid recursive triggers when we update items programmatically.
        """
        if getattr(self, "_item_change_guard", False):
            return
        try:
            if itm and itm.column() in (5, 6):
                self._validate_row_enable(itm.row())
        except Exception:
            pass

    def _on_row_editable_change(self, rownum):
        self._validate_row_enable(rownum)

    def _validate_row_enable(self, rownum):
        try:
            combo = self.table.cellWidget(rownum, 4)
            comm = self.table.item(rownum, 5)
            corr = self.table.item(rownum, 6)
            action_btn = self.table.cellWidget(rownum, 7)
            if combo and comm and action_btn:
                enabled = bool(combo.currentText().strip() and comm.text().strip())
                action_btn.setEnabled(enabled)
        except Exception:
            pass

    # Helper: find visible table row index for a given dq_id (returns None if not visible)
    def _find_row_by_dq(self, dq_id):
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it and it.text().strip() == str(dq_id):
                return r
        return None

    # Helper called by combo change handlers (they pass dq_id)
    def _on_row_editable_change_by_dq(self, dq_id):
        r = self._find_row_by_dq(dq_id)
        if r is not None:
            self._validate_row_enable(r)

    # New save/update (single-arg) implementation
    def _save_update(self, dq_id):
        """
        Save/update the row for dq_id. This updates the staging table exactly as before,
        then updates self.data and self.filtered and removes only the single row from the
        visible table. It does NOT call load_window().
        """
        # Find the current visible row for this dq_id
        rownum = self._find_row_by_dq(dq_id)
        if rownum is None:
            # Row isn't visible (maybe already moved) - inform user and return
            self._transient_status("Row not currently visible", error=True)
            return

        combo = self.table.cellWidget(rownum, 4)
        comm = self.table.item(rownum, 5)
        corr = self.table.item(rownum, 6)
        if not combo or not comm:
            return

        error_type = combo.currentText().strip()
        comments = comm.text().strip()
        corr_val = corr.text().strip() if corr else ""
        if not error_type or not comments:
            return

        if not self._ensure_connection():
            return

        cur = self.conn.cursor()
        try:
            reviewed = datetime.now()
            # Keep your existing staging update SQL (unchanged)
            cur.execute("""
                UPDATE dq_anomalies_staging
                SET error_type=%s, comments=%s, correct_value=%s, completed=%s, reviewed_date=%s
                WHERE dq_id=%s
            """, (error_type, comments, corr_val or "", '1', reviewed, dq_id))
            self.conn.commit()
            self._transient_status("Saved")
        except Exception as e:
            self.conn.rollback()
            print("Save error:", e)
            self._transient_status("Save failed", error=True)
            try:
                cur.close()
            except Exception:
                pass
            return
        finally:
            try:
                cur.close()
            except Exception:
                pass

        # 1) Update self.data master list (so subsequent Load shows correct state)
        try:
            for i, row in enumerate(self.data):
                if len(row) > 0 and str(row[0]) == str(dq_id):
                    rlist = list(row)
                    while len(rlist) < 9:
                        rlist.append(None)
                    rlist[4] = error_type
                    rlist[5] = comments
                    rlist[6] = corr_val or ""
                    rlist[7] = '1'
                    rlist[8] = reviewed
                    self.data[i] = tuple(rlist)
                    break
        except Exception:
            pass

        # 2) Remove from filtered (visible dataset) if present, so it moves "below"
        try:
            for i, row in enumerate(self.filtered):
                if len(row) > 0 and str(row[0]) == str(dq_id):
                    self.filtered.pop(i)
                    break
        except Exception:
            pass

        # 3) Remove the row visually from the table (safe guard)
        try:
            if 0 <= rownum < self.table.rowCount():
                self.table.removeRow(rownum)
        except Exception:
            pass

        # 4) Update pagination indicators (no full reload)
        try:
            total = len(self.filtered)
            pages = max(1, (total + self.page_size - 1) // self.page_size)
            if self.page >= pages:
                self.page = pages - 1
            self.page_label.setText(f"/ {pages} (Total {total})")
            self.page_edit.setText(str(self.page + 1))
            self.btn_prev.setEnabled(self.page > 0)
            self.btn_next.setEnabled(self.page < pages - 1)
        except Exception:
            pass

        # 5) Rebuild filtered list and refresh pagination properly
        try:
            # Rebuild filtered from master self.data, applying same logic as your filters
            # (If you already have _apply_filters(), use that)
            if hasattr(self, "_apply_filters"):
                self._apply_filters()
            else:
                # Fallback manual rebuild (all rows except completed=1)
                self.filtered = [r for r in self.data if int(str(r[7] or 0)) == 0]

            # Sort: pending (0) first, reviewed (1) last
            self.filtered.sort(key=lambda x: int(str(x[7] or 0)))

            # Recalculate pagination and refresh current page
            self._refresh_pagination()

            # Keep focus roughly in same spot
            self.table.setCurrentCell(min(rownum, self.page_size - 1), 0)

        except Exception as e:
            print(f"[Post-Save Reorder Error] {e}")


    def _add_table_context_actions(self):
        copy_action = QtWidgets.QAction("Copy", self)
        copy_action.setShortcut(QtGui.QKeySequence.Copy)
        copy_action.triggered.connect(self._do_copy)
        self.table.addAction(copy_action)
        self.table.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)

    def _do_copy(self):
        sel = self.table.selectedRanges()
        if not sel:
            return
        rng = sel[0]
        lines = []
        for r in range(rng.topRow(), rng.bottomRow() + 1):
            vals = []
            for c in range(rng.leftColumn(), rng.rightColumn() + 1):
                it = self.table.item(r, c)
                vals.append(it.text() if it else "")
            lines.append("\t".join(vals))
        QtWidgets.QApplication.clipboard().setText("\n".join(lines))

    def _transient_status(self, text, error=False):
        """Show short temporary message at bottom (non-blocking)."""
        self.conn_status.setText(text)
        self.conn_status.setStyleSheet(
            "color: red; font-weight:600;" if error else "color: green; font-weight:600;"
        )
        QtCore.QTimer.singleShot(3000, lambda: self.conn_status.setText(""))

    def _position_overlay(self):
        """Ensure overlay always matches table geometry."""
        if not self.overlay:
            return
        geo = self.table.geometry()
        self.overlay.setGeometry(geo)
        self.overlay.raise_()

    def _add_table_context_actions(self):
        """Context menu placeholders (optional for future features)."""
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)

    def _on_context_menu(self, pos):
        menu = QtWidgets.QMenu(self)
        refresh_action = menu.addAction("Reload Data")
        refresh_action.triggered.connect(self.load_window)
        menu.exec_(self.table.viewport().mapToGlobal(pos))


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    win = DataQualityDashboard()
    win.show()
    sys.exit(app.exec_())
