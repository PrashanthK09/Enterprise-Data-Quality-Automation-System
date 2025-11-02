import os
import time

# ✅ Correct Power BI dashboard file path
PBIX_FILE = r"C:\Users\Prashanth K\OneDrive\Desktop\DQ\resources\Dashboard.pbix"

def open_powerbi_dashboard():
    print("Analytics.py started running...")  # simple ASCII print
    try:
        print("Checking PBIX path:", PBIX_FILE)
        print("Exists?", os.path.exists(PBIX_FILE))

        if not os.path.exists(PBIX_FILE):
            print("ERROR: Power BI file not found at this location.")
            return

        os.startfile(PBIX_FILE)
        print("Power BI dashboard is opening...")
        time.sleep(3)

    except Exception as e:
        print("Error opening Power BI:", e)

if __name__ == "__main__":
    open_powerbi_dashboard()
