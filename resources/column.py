import sys
import psycopg2
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton,
    QTextEdit, QLineEdit, QMessageBox
)

def get_db_connection():
    return psycopg2.connect(
        host="localhost",
        port="5432",
        database="companydb",
        user="postgres",
        password="Asd@123"
    )

class ColumnViewer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Table Columns Viewer")
        self.setFixedSize(450, 400)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        self.label = QLabel("Enter table name:")
        layout.addWidget(self.label)

        self.table_input = QLineEdit()
        self.table_input.setPlaceholderText("e.g. dq_anomalies")
        layout.addWidget(self.table_input)

        self.fetch_button = QPushButton("Fetch Columns")
        self.fetch_button.clicked.connect(self.fetch_columns)
        layout.addWidget(self.fetch_button)

        self.output_area = QTextEdit()
        self.output_area.setReadOnly(True)
        layout.addWidget(self.output_area)

        self.setLayout(layout)

    def fetch_columns(self):
        table_name = self.table_input.text().strip()
        if not table_name:
            QMessageBox.warning(self, "Warning", "Please enter a table name.")
            return

        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(f"""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = %s
                ORDER BY ordinal_position;
            """, (table_name,))
            columns = [row[0] for row in cur.fetchall()]
            cur.close()
            conn.close()

            if columns:
                output_text = f"Columns in '{table_name}':\n\n"
                output_text += "\n".join(columns)
            else:
                output_text = f"No columns found for table '{table_name}'."

            self.output_area.setText(output_text)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error fetching columns:\n{e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    viewer = ColumnViewer()
    viewer.show()
    sys.exit(app.exec_())
