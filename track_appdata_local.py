import os
import csv
import json
import getpass
from datetime import datetime

# ================== CONFIG ==================

ALERT_THRESHOLD_MB = 200   # higher threshold for deep scan

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data", "local")
STATE_FILE = os.path.join(BASE_DIR, "run_state_local.json")

os.makedirs(DATA_DIR, exist_ok=True)

SIZE_CSV = os.path.join(DATA_DIR, "appdata_local_deep_sizes.csv")
ALERT_CSV = os.path.join(DATA_DIR, "appdata_local_deep_alerts.csv")

# ================== PATH ==================

USERNAME = getpass.getuser()
APPDATA_LOCAL = os.path.join("C:\\Users", USERNAME, "AppData", "Local")

# ================== UTIL ==================

def write_csv(path, row):
    exists = os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if not exists:
            writer.writeheader()
        writer.writerow(row)

def folder_size_bytes(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except:
                pass
    return total

# ================== RUN-ONCE-PER-DAY ==================

def already_ran_today():
    today = datetime.now().strftime("%Y-%m-%d")
    if not os.path.exists(STATE_FILE):
        return False
    try:
        with open(STATE_FILE, "r") as f:
            return json.load(f).get("last_run") == today
    except:
        return False

def mark_ran_today():
    with open(STATE_FILE, "w") as f:
        json.dump({"last_run": datetime.now().strftime("%Y-%m-%d")}, f)

# ================== PREVIOUS SIZE ==================

def previous_size(relative_path):
    if not os.path.exists(SIZE_CSV):
        return None
    last = None
    with open(SIZE_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["relative_path"] == relative_path:
                last = row
    return float(last["size_gb"]) if last else None

# ================== DEEP SCAN ==================

def scan_appdata_local_deep():
    today = datetime.now().strftime("%Y-%m-%d")

    print(f"\n🔎 Deep scanning: {APPDATA_LOCAL}\n")

    for root, dirs, _ in os.walk(APPDATA_LOCAL):
        for d in dirs:
            full_path = os.path.join(root, d)

            try:
                rel_path = os.path.relpath(full_path, APPDATA_LOCAL)
                size_bytes = folder_size_bytes(full_path)
            except:
                continue

            size_gb = round(size_bytes / (1024 ** 3), 2)
            prev = previous_size(rel_path)
            growth_mb = round((size_gb - prev) * 1024, 2) if prev else None

            write_csv(SIZE_CSV, {
                "date": today,
                "relative_path": rel_path,
                "size_gb": size_gb,
                "growth_mb": growth_mb,
                "full_path": full_path
            })

            if growth_mb and growth_mb >= ALERT_THRESHOLD_MB:
                write_csv(ALERT_CSV, {
                    "date": today,
                    "relative_path": rel_path,
                    "growth_mb": growth_mb,
                    "full_path": full_path
                })
                print(f"🚨 {rel_path} +{growth_mb} MB")

# ================== ENTRY ==================

if __name__ == "__main__":
    if already_ran_today():
        print("⏭ Already ran today — skipping.")
        exit(0)

    scan_appdata_local_deep()
    mark_ran_today()

    print("\n✔ Deep AppData Local scan complete.")
