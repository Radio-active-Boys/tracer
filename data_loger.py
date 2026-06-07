import os
import csv
import json
import psutil
import time
from datetime import datetime

# ------------------ PATHS ------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_FILE = os.path.join(BASE_DIR, "run_state.json")

os.makedirs(DATA_DIR, exist_ok=True)

DISK_CSV = os.path.join(DATA_DIR, "disk_daily.csv")
FOLDER_CSV = os.path.join(DATA_DIR, "folder_sizes.csv")

DRIVE = "C:\\"

TRACK_FOLDERS = {
    "Users": "C:\\Users",
    "ProgramFiles": "C:\\Program Files",
    "ProgramFiles_x86": "C:\\Program Files (x86)",
    "Windows": "C:\\Windows",
    "Temp": os.environ.get("TEMP", "")
}

# ------------------ RUN-ONCE-PER-DAY GUARD ------------------

def already_ran_today():
    today = datetime.now().strftime("%Y-%m-%d")

    if not os.path.exists(STATE_FILE):
        return False

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        return state.get("last_run") == today
    except:
        return False

def mark_ran_today():
    today = datetime.now().strftime("%Y-%m-%d")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"last_run": today}, f)

# ------------------ SAFE CSV WRITER ------------------

def write_csv(file, row, retries=5):
    exists = os.path.isfile(file)

    for attempt in range(retries):
        try:
            with open(file, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=row.keys())
                if not exists:
                    writer.writeheader()
                writer.writerow(row)
            return
        except PermissionError:
            print(f"⚠ File locked ({file}), retrying {attempt+1}/{retries}...")
            time.sleep(1)

    raise PermissionError(f"❌ File permanently locked: {file}")

# ------------------ HELPERS ------------------

def folder_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except:
                pass
    return round(total / (1024 ** 3), 2)

# ------------------ LOGGING ------------------

def log_disk():
    d = psutil.disk_usage(DRIVE)
    write_csv(DISK_CSV, {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "used_gb": round(d.used / (1024**3), 2),
        "free_gb": round(d.free / (1024**3), 2)
    })

def log_folders():
    today = datetime.now().strftime("%Y-%m-%d")

    for name, path in TRACK_FOLDERS.items():
        if path and os.path.exists(path):
            write_csv(FOLDER_CSV, {
                "date": today,
                "folder": name,
                "size_gb": folder_size(path)
            })

# ------------------ MAIN ------------------

if __name__ == "__main__":
    if already_ran_today():
        print("⏭ Already ran today — skipping.")
        exit(0)

    print("📊 Logging disk usage...")
    log_disk()

    print("📁 Logging folder sizes...")
    log_folders()

    mark_ran_today()
    print("✔ Disk usage logged successfully for today")
