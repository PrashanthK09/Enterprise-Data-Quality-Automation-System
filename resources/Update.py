import sys
import psycopg2
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QProgressBar,
    QMessageBox, QLabel, QSpacerItem, QSizePolicy
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
import os
import time

# ---------- Database Connection ----------
def get_db_connection():
    return psycopg2.connect(
        host="localhost",
        port="5432",
        database="companydb",
        user="postgres",
        password="Asd@123"
    )

# ---------- Persistent State Helpers ----------
def get_last_run_time():
    if os.path.exists("last_run.txt"):
        with open("last_run.txt", "r") as f:
            t = f.read().strip()
            try:
                return datetime.fromisoformat(t)
            except Exception:
                return datetime.min
    return datetime.min

def save_last_run_time():
    with open("last_run.txt", "w") as f:
        f.write(datetime.now().isoformat())

# ---------- Worker Thread ----------
class UpdateWorker(QThread):
    progress = pyqtSignal(int)
    message = pyqtSignal(str, str)

    def __init__(self, action_type):
        super().__init__()
        self.action_type = action_type

    def run(self):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            last_run_time = get_last_run_time()

            # ✅ Ensure tracking column exists
            for tbl in ["dq_anomalies_staging", "dq_anomalies"]:
                cur.execute(f"""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_name = '{tbl}' AND column_name = 'last_moved_at'
                        ) THEN
                            ALTER TABLE {tbl} ADD COLUMN last_moved_at TIMESTAMP NULL;
                        END IF;
                    END $$;
                """)
            conn.commit()

            # ✅ Actual columns in company_data
            valid_company_columns = {
                'company_id', 'company_name', 'country', 'registered_on', 'sector', 'ownership_type',
                'phone_number', 'email', 'employees', 'revenue_quarterly_millionusd', 'revenue_yearly_millionusd',
                'profit_or_loss_millionusd', 'assets_millionusd', 'liabilities_millionusd', 'market_cap_millionusd',
                'debt_millionusd', 'rnd_expense_millionusd', 'ebitda_millionusd', 'esg_environmental_score',
                'esg_social_score', 'esg_governance_score', 'carbon_emissions_tco2e', 'water_usage_m3',
                'waste_generated_tons', 'renewable_energy_pct', 'employee_satisfaction', 'diversity_index',
                'data_privacy_score', 'innovation_score', 'board_independence_score', 'audit_quality_score',
                'corruption_cases', 'whistleblower_cases', 'supplychain_audits', 'lobbying_expenses_usd',
                'philanthropy_usd', 'tax_compliance_status', 'severity_level', 'age_level', 'cybersecurity_score',
                'ai_adoption_index', 'green_bond_issuance_millionusd', 'supplychain_emissions_tco2e',
                'climate_risk_score', 'digital_transformation_score', 'ethical_compliance_score',
                'as_on', 'created_at', 'updated_at', 'unique_ref'
            }

            # ---------- STEP 1: Staging → DQ Anomalies ----------
            if self.action_type == "update_correct":
                cur.execute("""
                    SELECT dq_id, column_name, correct_value, error_type, comments,
                           reviewed_date, completed, last_moved_at
                    FROM dq_anomalies_staging
                    WHERE completed IN ('1', 'true', 'yes', 'done')
                      AND (
                            last_moved_at IS NULL OR 
                            (TO_TIMESTAMP(NULLIF(reviewed_date, ''), 'YYYY-MM-DD HH24:MI:SS') > last_moved_at)
                          );
                """)
                staging_records = cur.fetchall()

                if not staging_records:
                    self.message.emit("Info", "No new or modified completed staging records found.")
                    save_last_run_time()
                    return

                total = len(staging_records)
                updated_count = 0

                for idx, record in enumerate(staging_records, start=1):
                    dq_id, column_name, correct_value, error_type, comments, reviewed_date, completed, last_moved_at = record
                    if not column_name or correct_value is None:
                        continue

                    update_query = f"""
                        UPDATE dq_anomalies
                        SET {column_name} = %s,
                            error_type = %s,
                            comments = %s,
                            reviewed_date = %s,
                            completed = %s
                        WHERE dq_id = %s;
                    """
                    cur.execute(update_query, (correct_value, error_type, comments, reviewed_date, completed, dq_id))
                    conn.commit()

                    # ✅ mark last_moved_at so this row won’t re-run next time
                    cur.execute("UPDATE dq_anomalies_staging SET last_moved_at = NOW() WHERE dq_id = %s;", (dq_id,))
                    conn.commit()

                    updated_count += cur.rowcount
                    self.progress.emit(int((idx / total) * 100))
                    time.sleep(0.05)

                save_last_run_time()
                self.message.emit("Update Complete", f"{updated_count} record(s) synced from Staging → Anomalies.")

            # ---------- STEP 2: DQ Anomalies → Company Data ----------
            elif self.action_type == "update_main":
                cur.execute("""
                    SELECT dq_id, unique_ref, column_name, reviewed_date, last_moved_at
                    FROM dq_anomalies
                    WHERE completed = '1'
                      AND (
                            last_moved_at IS NULL OR
                            (TO_TIMESTAMP(NULLIF(reviewed_date, ''), 'YYYY-MM-DD HH24:MI:SS') > last_moved_at)
                          );
                """)
                anomaly_records = cur.fetchall()

                if not anomaly_records:
                    self.message.emit("Info", "No new or modified completed anomaly records to update Company Data.")
                    return

                total = len(anomaly_records)
                updated_count = 0

                for idx, (dq_id, unique_ref, column_name, reviewed_date, last_moved_at) in enumerate(anomaly_records, start=1):
                    if not column_name or not unique_ref:
                        continue
                    if column_name not in valid_company_columns:
                        print(f"⚠️ Skipped: {column_name} not found in company_data")
                        continue

                    cur.execute(f"SELECT {column_name} FROM dq_anomalies WHERE dq_id = %s;", (dq_id,))
                    result = cur.fetchone()
                    if not result:
                        continue
                    corrected_value = result[0]

                    update_query = f"""
                        UPDATE company_data
                        SET {column_name} = %s,
                            updated_at = %s
                        WHERE unique_ref = %s;
                    """
                    cur.execute(update_query, (corrected_value, reviewed_date, unique_ref))
                    conn.commit()

                    # ✅ mark last_moved_at so this record won’t repeat next run
                    cur.execute("UPDATE dq_anomalies SET last_moved_at = NOW() WHERE dq_id = %s;", (dq_id,))
                    conn.commit()

                    updated_count += cur.rowcount
                    self.progress.emit(int((idx / total) * 100))
                    time.sleep(0.05)

                self.message.emit("Update Complete", f"{updated_count} record(s) updated to Company Data.")

            else:
                self.message.emit("Error", "Invalid action type specified.")

        except Exception as e:
            self.message.emit("Error", f"An error occurred:\n{str(e)}")

        finally:
            try:
                cur.close()
                conn.close()
            except:
                pass

# ---------- Main UI ----------
class UpdateDialog(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Data Update Utility")
        self.setFixedSize(420, 240)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Data Update Utility")
        title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.btn_update_correct = QPushButton("Update Correct Value (Staging → Anomalies)")
        self.btn_update_correct.clicked.connect(self.update_correct_value)
        layout.addWidget(self.btn_update_correct)

        self.btn_update_main = QPushButton("Update to Main Table (Anomalies → Company Data)")
        self.btn_update_main.clicked.connect(self.update_to_main_table)
        layout.addWidget(self.btn_update_main)

        layout.addSpacerItem(QSpacerItem(10, 10, QSizePolicy.Minimum, QSizePolicy.Fixed))

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.setLayout(layout)

    def update_correct_value(self):
        self.start_update_process("update_correct")

    def update_to_main_table(self):
        self.start_update_process("update_main")

    def start_update_process(self, action_type):
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.worker = UpdateWorker(action_type)
        self.worker.progress.connect(self.progress_bar.setValue)
        self.worker.message.connect(self.show_message)
        self.worker.start()

    def show_message(self, title, text):
        self.progress_bar.setVisible(False)
        QMessageBox.information(self, title, text)

# ---------- Run App ----------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = UpdateDialog()
    win.show()
    sys.exit(app.exec_())
