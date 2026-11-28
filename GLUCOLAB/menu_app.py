"""GLUCOLAB menu program (console). Open in Spyder and press Run (F5).

Classes:   Reading (one glucose measurement) and GlucoseLog (a collection of readings)
Saves to:  glucose_records.json (next to this file)
Parts that do real processing are marked  # PROCESSING
"""
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SAVE_FILE = os.path.join(HERE, "glucose_records.json")
LOW, HIGH = 70, 180            # target range in mg/dL
MIN_VALUE, MAX_VALUE = 20, 600  # values outside this are treated as input mistakes


# ----------------------------------------------------------------- class 1
class Reading:
    """One glucose measurement: id, time ("YYYY-MM-DD HH:MM") and value in mg/dL."""

    def __init__(self, reading_id, timestamp, value):
        if reading_id <= 0:
            raise ValueError("ID must be a positive whole number.")
        try:
            datetime.strptime(timestamp, "%Y-%m-%d %H:%M")
        except ValueError:
            raise ValueError("Time must look like 2026-11-20 08:30.")
        if not MIN_VALUE <= value <= MAX_VALUE:
            raise ValueError(f"Glucose must be between {MIN_VALUE} and {MAX_VALUE} mg/dL.")
        self.id = reading_id
        self.timestamp = timestamp
        self.value = value

    def status(self):  # PROCESSING: classifies the value against the target range
        if self.value < LOW:
            return "LOW"
        if self.value > HIGH:
            return "HIGH"
        return "in range"

    def date(self):
        return self.timestamp[:10]

    def to_dict(self):
        return {"id": self.id, "timestamp": self.timestamp, "value": self.value}

    def __str__(self):
        return f"#{self.id:<3} {self.timestamp}  {self.value:>6.1f} mg/dL  {self.status()}"


# ----------------------------------------------------------------- class 2
class GlucoseLog:
    """Stores Reading objects in a dictionary {id: Reading} and works on them."""

    def __init__(self):
        self.readings = {}

    def add(self, reading):  # PROCESSING: refuses duplicates, changes nothing when rejected
        if reading.id in self.readings:
            return False, f"ID {reading.id} already exists. Nothing was added."
        self.readings[reading.id] = reading
        return True, f"Reading #{reading.id} added."

    def remove(self, reading_id):
        if reading_id not in self.readings:
            return False, f"No reading with ID {reading_id}. Nothing was removed."
        del self.readings[reading_id]
        return True, f"Reading #{reading_id} removed."

    def next_id(self):
        return max(self.readings, default=0) + 1

    def sorted_readings(self):
        return sorted(self.readings.values(), key=lambda r: r.timestamp)

    def find_by_date(self, date_text):  # PROCESSING: works through all records
        return [r for r in self.sorted_readings() if r.date() == date_text]

    def summary(self, readings=None):  # PROCESSING: several-step calculation
        items = self.sorted_readings() if readings is None else readings
        if not items:
            return None
        values = [r.value for r in items]
        in_range = sum(1 for r in items if r.status() == "in range")
        lows = sum(1 for r in items if r.status() == "LOW")
        highs = sum(1 for r in items if r.status() == "HIGH")
        return {
            "count": len(items),
            "average": round(sum(values) / len(values), 1),
            "lowest": min(values),
            "highest": max(values),
            "in_range_pct": round(100 * in_range / len(items), 1),
            "lows": lows,
            "highs": highs,
        }

    def daily_report(self):  # PROCESSING: groups records by day, summarises each group
        days = {}
        for reading in self.sorted_readings():
            days.setdefault(reading.date(), []).append(reading)
        return {day: self.summary(items) for day, items in days.items()}

    def save(self, path):
        data = [r.to_dict() for r in self.sorted_readings()]
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        return f"Saved {len(data)} readings to {path}"

    def load(self, path):  # PROCESSING: rebuilds Reading objects, skips bad records
        if not os.path.exists(path):
            return False, "No saved file yet. Use Save first."
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError):
            return False, "The save file could not be read. Nothing was loaded."
        loaded, skipped = {}, 0
        for item in data:
            try:
                reading = Reading(int(item["id"]), item["timestamp"], float(item["value"]))
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            loaded[reading.id] = reading
        self.readings = loaded
        message = f"Loaded {len(loaded)} readings."
        if skipped:
            message += f" Skipped {skipped} damaged record(s)."
        return True, message


# --------------------------------------------------------- sample data
def sample_log():
    log = GlucoseLog()
    samples = [
        (1, "2026-11-20 07:30", 112), (2, "2026-11-20 12:45", 196),
        (3, "2026-11-20 18:10", 143), (4, "2026-11-20 23:00", 64),
        (5, "2026-11-21 07:15", 98), (6, "2026-11-21 13:00", 175),
        (7, "2026-11-21 19:30", 221), (8, "2026-11-21 22:40", 131),
    ]
    for reading_id, stamp, value in samples:
        log.add(Reading(reading_id, stamp, value))
    return log


# ------------------------------------------- input helpers (with retry)
def ask_int(question, minimum=None):
    while True:
        text = input(question).strip()
        try:
            number = int(text)
        except ValueError:
            print("  Please type a whole number.")
            continue
        if minimum is not None and number < minimum:
            print(f"  The number must be {minimum} or more.")
            continue
        return number


def ask_float(question):
    while True:
        try:
            return float(input(question).strip())
        except ValueError:
            print("  Please type a number, for example 120 or 98.5.")


def ask_date(question):
    while True:
        text = input(question).strip()
        try:
            datetime.strptime(text, "%Y-%m-%d")
            return text
        except ValueError:
            print("  Date must look like 2026-11-20.")


# ------------------------------------------------------------ printing
def print_readings(readings):
    if not readings:
        print("  (no readings)")
    for reading in readings:
        print("  " + str(reading))


def print_summary(stats, title):
    if stats is None:
        print("  No readings to summarise.")
        return
    print(f"  {title}")
    print(f"    Readings      : {stats['count']}")
    print(f"    Average       : {stats['average']} mg/dL")
    print(f"    Lowest/Highest: {stats['lowest']} / {stats['highest']} mg/dL")
    print(f"    In range      : {stats['in_range_pct']}%  ({LOW}-{HIGH} mg/dL)")
    print(f"    Low / High    : {stats['lows']} / {stats['highs']} readings")


def analyze_file_with_glucolab():
    """Optional: run the full GLUCOLAB analysis on a LibreView export."""
    path = input("  Path of your LibreView file (Enter to cancel): ").strip().strip('"').strip("'")
    if not path:
        return
    if not os.path.isfile(path):
        print("  File not found.")
        return
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import fastapi  # noqa: F401
    except ImportError:  # app.py only needs these names, the website is never started
        import types

        class _Dummy:
            def __init__(self, *a, **k): pass
            def _d(self, *a, **k): return lambda f: f
            middleware = get = post = _d
        fake = types.ModuleType("fastapi")
        fake.FastAPI = fake.UploadFile = fake.Request = _Dummy
        fake.File = fake.Form = lambda *a, **k: None
        responses = types.ModuleType("fastapi.responses")
        responses.FileResponse = responses.JSONResponse = responses.Response = _Dummy
        fake.responses = responses
        sys.modules["fastapi"], sys.modules["fastapi.responses"] = fake, responses
    try:
        from app import analyze_libre_only
        with open(path, "rb") as file:
            print(analyze_libre_only(file)["report"])
    except Exception as error:
        print("  Could not analyze the file:", error)


# ---------------------------------------------------------------- menu
MENU = """
==== GLUCOLAB MENU ====
 1. View all readings
 2. Add a reading
 3. Remove a reading
 4. Search readings by date
 5. Overall summary
 6. Daily report
 7. Analyze a LibreView file (full GLUCOLAB report)
 8. Save to file
 9. Load from file
 0. Exit"""


def main():
    log = sample_log()
    print(f"Started with {len(log.readings)} sample readings.")
    while True:
        print(MENU)
        choice = input("Choose 0-9: ").strip()
        if choice == "1":
            print_readings(log.sorted_readings())
        elif choice == "2":
            reading_id = ask_int(f"  ID (next free is {log.next_id()}): ", minimum=1)
            stamp = input("  Time (2026-11-20 08:30): ").strip()
            value = ask_float("  Glucose in mg/dL: ")
            try:
                reading = Reading(reading_id, stamp, value)
            except ValueError as error:
                print("  Rejected:", error)
                continue
            print(" ", log.add(reading)[1])
        elif choice == "3":
            print(" ", log.remove(ask_int("  ID to remove: "))[1])
        elif choice == "4":
            found = log.find_by_date(ask_date("  Date (2026-11-20): "))
            print_readings(found)
        elif choice == "5":
            print_summary(log.summary(), "All readings")
        elif choice == "6":
            report = log.daily_report()
            if not report:
                print("  No readings yet.")
            for day, stats in report.items():
                print_summary(stats, day)
        elif choice == "7":
            analyze_file_with_glucolab()
        elif choice == "8":
            print(" ", log.save(SAVE_FILE))
        elif choice == "9":
            print(" ", log.load(SAVE_FILE)[1])
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("  Invalid choice. Please type a number from 0 to 9.")


if __name__ == "__main__":
    main()
