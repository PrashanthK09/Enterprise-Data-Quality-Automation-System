import sys, os, json
from datetime import datetime
from PyQt5 import QtWidgets, QtGui, QtCore

PROJECT_PATH = r"C:\Users\Prashanth K\OneDrive\Desktop\DQ"

class OverlaySpinner(QtWidgets.QWidget):
    """Semi-transparent overlay with spinner + message."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground)
        self.setStyleSheet("background: rgba(0,0,0,120);")

        layout = QtWidgets.QVBoxLayout(self)
        layout.setAlignment(QtCore.Qt.AlignCenter)

        # Spinner (GIF)
        self.spinner = QtWidgets.QLabel()
        movie = QtGui.QMovie(os.path.join(PROJECT_PATH, "spinner.gif"))
        self.spinner.setMovie(movie)
        movie.start()
        layout.addWidget(self.spinner, alignment=QtCore.Qt.AlignCenter)

        # Message
        self.msg = QtWidgets.QLabel("Fetching anomalies…")
        self.msg.setStyleSheet("color:white; font-size:16px; font-weight:bold;")
        layout.addWidget(self.msg, alignment=QtCore.Qt.AlignCenter)

        self.hide()

    def show_message(self, text):
        self.msg.setText(text)
        self.show()

class DataQualityDashboard(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Data Quality Dashboard")
        self.resize(1300, 760)

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        # Table
        self.table = QtWidgets.QTableWidget(0, 7)
        headers = ["Rule Description", "Column Name", "Value", "Error Type", 
                   "Comments", "Correct Value", "Completed"]
        self.table.setHorizontalHeaderLabels(headers)
        layout.addWidget(self.table)

        # Fetch button
        self.btn_fetch = QtWidgets.QPushButton("Fetch")
        self.btn_fetch.clicked.connect(self.run_fetch)
        layout.addWidget(self.btn_fetch)

        # Overlay spinner
        self.overlay = OverlaySpinner(self.table)

        # Fetch process
        self.fetch_proc = None

    def resizeEvent(self, event):
        """Keep overlay covering the table."""
        super().resizeEvent(event)
        if self.overlay:
            self.overlay.setGeometry(self.table.geometry())

    def run_fetch(self):
        """Launch fetch.py with spinner overlay."""
        self.btn_fetch.setEnabled(False)
        self.overlay.show_message("Fetching anomalies…")
        self.overlay.raise_()

        self.fetch_proc = QtCore.QProcess(self)
        self.fetch_proc.setProgram(sys.executable)
        self.fetch_proc.setArguments([os.path.join(PROJECT_PATH, "fetch.py")])
        self.fetch_proc.readyReadStandardOutput.connect(self._on_fetch_output)
        self.fetch_proc.readyReadStandardError.connect(self._on_fetch_error)
        self.fetch_proc.finished.connect(self._on_fetch_done)
        self.fetch_buffer = b""
        self.fetch_proc.start()

    def _on_fetch_output(self):
        self.fetch_buffer += self.fetch_proc.readAllStandardOutput().data()

    def _on_fetch_error(self):
        err = self.fetch_proc.readAllStandardError().data().decode("utf-8", errors="ignore")
        if err.strip():
            self.overlay.show_message(f"❌ Fetch failed:\n{err}")

    def _on_fetch_done(self):
        self.btn_fetch.setEnabled(True)
        try:
            data = json.loads(self.fetch_buffer.decode("utf-8"))
        except Exception as e:
            self.overlay.show_message(f"❌ Failed to parse JSON: {e}")
            QtCore.QTimer.singleShot(3000, self.overlay.hide)
            return

        self.overlay.hide()
        self.populate_table(data)

    def populate_table(self, rows):
        """Fill table with JSON rows from fetch.py."""
        self.table.setRowCount(0)
        for r_index, row in enumerate(rows):
            self.table.insertRow(r_index)
            self.table.setItem(r_index, 0, QtWidgets.QTableWidgetItem(row.get("rule_description", "")))
            self.table.setItem(r_index, 1, QtWidgets.QTableWidgetItem(row.get("column_name", "")))
            self.table.setItem(r_index, 2, QtWidgets.QTableWidgetItem(row.get("value", "")))
            self.table.setItem(r_index, 3, QtWidgets.QTableWidgetItem(row.get("error_type", "")))
            self.table.setItem(r_index, 4, QtWidgets.QTableWidgetItem(row.get("comments", "")))
            self.table.setItem(r_index, 5, QtWidgets.QTableWidgetItem(row.get("correct_value", "")))
            self.table.setItem(r_index, 6, QtWidgets.QTableWidgetItem("✔" if row.get("completed") else ""))

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    win = DataQualityDashboard()
    win.show()
    sys.exit(app.exec_())
