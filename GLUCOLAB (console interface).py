import csv
import io
import json
import os
from pathlib import Path

import pandas as pd


LOW_LIMIT, HIGH_LIMIT = 70.0, 180.0
RECENT_DAYS = 14
MIN_READINGS, MIN_DAYS = 5, 2
MIN_SHARE = 0.5
MMOL = 18.0182

TARGET = 120.0
BASAL_SHARE_OF_TDD = 0.5
ISF_RULE = 1800.0
ACTION_HOURS = 5.0
GAIN = 0.2
MAX_UP, MAX_DOWN = 0.10, 0.10
STEP = 0.05
MAX_RATE = 2.60


def read_lines(path):
    raw = Path(path).read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16").splitlines()
    try:
        return raw.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return raw.decode("cp1252").splitlines()


def read_table(path, must_have):
    lines = read_lines(path)
    for number, line in enumerate(lines[:80]):
        try:
            cells = [c.strip().lower() for c in next(csv.reader([line]))]
        except (csv.Error, StopIteration):
            continue
        if all(any(word in cell for cell in cells) for word in must_have):
            text = "\n".join(lines[number:])
            return pd.read_csv(io.StringIO(text), dtype=str)
    raise ValueError(f"Could not find a header with: {', '.join(must_have)}")


def find_column(table, word):
    for name in table.columns:
        if word in name.lower():
            return name
    raise ValueError(f"No column containing '{word}'")


def parse_times(values):
    values = values.astype(str).str.strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M", "%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%d-%m-%Y %H:%M",
                "%d/%m/%Y %I:%M %p", "%m/%d/%Y %I:%M %p"):
        parsed = pd.to_datetime(values, format=fmt, errors="coerce")
        if parsed.notna().mean() > 0.98:
            return parsed
    raise ValueError("Could not read the dates and times.")


def load_glucose(path):
    table = read_table(path, ["timestamp", "glucose"])
    time_col = find_column(table, "timestamp")
    glucose_cols = [c for c in table.columns if "glucose" in c.lower() and "ketone" not in c.lower()]

    glucose_cols.sort(key=lambda c: 0 if "historic" in c.lower() else 1)
    value = pd.Series(float("nan"), index=table.index)
    for col in glucose_cols:
        number = pd.to_numeric(table[col], errors="coerce")
        if "mmol" in col.lower():
            number = number * MMOL
        value = value.fillna(number)
    frame = pd.DataFrame({"time": parse_times(table[time_col]), "glucose": value}).dropna()
    frame = frame[(frame["glucose"] >= 20) & (frame["glucose"] <= 600)]
    if frame.empty:
        raise ValueError("No usable glucose readings were found.")
    frame = frame.sort_values("time").reset_index(drop=True)
    frame["day"] = frame["time"].dt.date
    return frame


def build_segments(rows):
    if rows.empty:
        return None
    minutes_all = (rows["time"].dt.hour * 60 + rows["time"].dt.minute)
    table = pd.DataFrame({"minute": minutes_all.values, "rate": rows["rate"].values})
    table = table.drop_duplicates(subset="minute", keep="last")
    minutes, rates = table["minute"].tolist(), table["rate"].tolist()
    if not minutes or minutes[0] != 0:
        return None
    segments = []
    for index, (start, rate) in enumerate(zip(minutes, rates)):
        end = minutes[index + 1] if index + 1 < len(minutes) else 1440
        if segments and abs(segments[-1]["rate"] - float(rate)) < 1e-9:
            segments[-1]["end"] = end
        else:
            segments.append({"start": int(start), "end": int(end), "rate": float(rate)})
    return segments


def load_pump(path):
    table = read_table(path, ["date", "time", "basal"])
    date_col, time_col = find_column(table, "date"), find_column(table, "time")
    rate_col = find_column(table, "basal rate")
    times = parse_times(table[date_col].astype(str) + " " + table[time_col].astype(str))
    rates = pd.to_numeric(table[rate_col], errors="coerce")

    edit_time = None
    for name in table.columns:
        if "marker" in name.lower() or "event" in name.lower():
            text = table[name].fillna("").str.lower()
            hits = times[text.str.contains("profile")].dropna()
            if len(hits):
                edit_time = hits.max()
    entries = pd.DataFrame({"time": times, "rate": rates}).dropna()
    entries = entries[entries["rate"] > 0]
    entries["day"] = entries["time"].dt.date

    for day in sorted(entries["day"].unique(), reverse=True):
        rows = entries[entries["day"] == day].sort_values("time")
        for candidate in (rows[rows["time"].dt.second == 0], rows):
            segments = build_segments(candidate)
            if segments:
                return segments, edit_time, day
    raise ValueError("No complete 24-hour basal pattern (starting at 00:00) was found.")


def half_hour_medians(glucose):
    data = glucose.copy()
    data["slot"] = data["time"].dt.hour * 2 + data["time"].dt.minute // 30
    medians = {}
    for slot, group in data.groupby("slot"):
        if len(group) >= MIN_READINGS and group["day"].nunique() >= MIN_DAYS:
            medians[int(slot)] = float(group["glucose"].median())
    return medians


def repeated_low_hours(glucose):
    starts = {h: set() for h in range(24)}
    previous = None
    for time, value in zip(glucose["time"], glucose["glucose"]):
        low = value < LOW_LIMIT
        new_episode = low and (previous is None or previous[1] >= LOW_LIMIT
                               or (time - previous[0]).total_seconds() > 30 * 60)
        if new_episode:
            starts[time.hour].add(time.date())
        previous = (time, value)
    result = set()
    for hour, days in starts.items():
        ordered = sorted(days)
        if any((b - a).days == 1 for a, b in zip(ordered, ordered[1:])):
            result.add(hour)
    return result


def judge_segment(segment, medians, low_hours):
    start, end = segment["start"], segment["end"]
    values = [v for slot, v in medians.items() if start <= slot * 30 + 15 < end]
    if not values:
        return None, 0.0, 0.0, "unchanged", "Not enough readings in this range"
    typical = sum(values) / len(values)
    above = sum(v > HIGH_LIMIT for v in values) / len(values)
    below = sum(v < LOW_LIMIT for v in values) / len(values)
    hours = {m // 60 for m in range(start, end)}
    if typical > HIGH_LIMIT and above >= MIN_SHARE:
        if hours & low_hours:
            return typical, above, below, "conflict", "High, but repeated lows too: needs review"
        return typical, above, below, "high", f"Above {HIGH_LIMIT:g} for {above:.0%} of the range"
    if typical < LOW_LIMIT and below >= MIN_SHARE:
        return typical, above, below, "low", f"Below {LOW_LIMIT:g} for {below:.0%} of the range"
    return typical, above, below, "unchanged", "Mostly in range: no change"


def basal_change(rate, typical, share, daily_basal, direction):
    error = typical - TARGET
    if daily_basal:
        tdd = daily_basal / BASAL_SHARE_OF_TDD
        isf = ISF_RULE / tdd
        raw = GAIN * share * error / (isf * ACTION_HOURS)
    else:
        raw = direction * 0.10 * rate * share
    cap = rate * (MAX_UP if direction > 0 else MAX_DOWN)
    limited = max(-cap, min(cap, raw))
    steps = min(int(cap / STEP + 1e-9), max(1, round(abs(limited) / STEP)))
    if direction > 0:
        steps = max(0, min(steps, int((MAX_RATE - rate) / STEP + 1e-9)))
    return direction * steps * STEP, direction * steps, raw


def review(glucose, segments, edit_time):
    latest = glucose["time"].max()
    window = glucose[glucose["time"] >= latest - pd.Timedelta(days=RECENT_DAYS)]
    if edit_time is not None:
        window = window[window["time"] > edit_time]
    if window.empty:
        raise ValueError("No glucose readings in the analysis window.")
    medians = half_hour_medians(window)
    low_hours = repeated_low_hours(window)
    full_day = sum(s["end"] - s["start"] for s in segments) == 1440
    daily_basal = sum(s["rate"] * (s["end"] - s["start"]) / 60 for s in segments) if full_day else None
    rows = []
    for seg in segments:
        typical, above, below, action, reason = judge_segment(seg, medians, low_hours)
        change, steps, raw = 0.0, 0, 0.0
        if action in ("high", "low"):
            share = above if action == "high" else below
            change, steps, raw = basal_change(seg["rate"], typical, share, daily_basal,
                                              1 if action == "high" else -1)
            if seg["rate"] + change < 0:
                action, change, steps = "conflict", 0.0, 0
            elif steps == 0:
                if action == "high" and seg["rate"] + STEP > MAX_RATE:
                    reason = f"Already at the pump maximum ({MAX_RATE:.2f} U/h)"
                else:
                    reason = "10% of this rate is smaller than one pump step (0.05 U/h): no change"
                action = "unchanged"
        rows.append({**seg, "typical": typical, "above": above, "below": below, "action": action,
                     "change": round(change, 3), "steps": steps, "new": round(seg["rate"] + change, 3),
                     "reason": reason, "raw": raw})
    return rows, window, daily_basal


def clock(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


def print_table(rows, window, daily_basal, pump_day):
    print(f"\nGlucose analysed: {window['time'].min():%Y-%m-%d} to {window['time'].max():%Y-%m-%d}"
          f" ({len(window)} readings)   Pump pattern from: {pump_day}")
    print(f"\n{'Range':<13}{'Now U/h':>8}{'Typical':>9}{'Above':>7}{'Below':>7}  {'Decision':<10}"
          f"{'Change':>8}{'Steps':>6}{'New U/h':>9}")
    print("-" * 82)
    for r in rows:
        typical = "-" if r["typical"] is None else f"{r['typical']:.0f}"
        print(f"{clock(r['start'])+'-'+clock(r['end']):<13}{r['rate']:>8.3f}{typical:>9}"
              f"{r['above']:>7.0%}{r['below']:>7.0%}  {r['action']:<10}{r['change']:>+8.2f}"
              f"{r['steps']:>+6d}{r['new']:>9.3f}")
    print("-" * 82)
    for r in rows:
        print(f"  {clock(r['start'])}-{clock(r['end'])}: {r['reason']}")
    if daily_basal:
        new_total = sum(r["new"] * (r["end"] - r["start"]) / 60 for r in rows)
        print(f"\nDaily basal: {daily_basal:.2f} U -> {new_total:.2f} U  ({new_total - daily_basal:+.2f} U)")
    print()
    print("Illustrative only. Not a dosing recommendation; nothing was changed on any pump.")


def ask_path(question):
    while True:
        text = input(question).strip().strip('"').strip("'")
        if Path(text).is_file():
            return text
        print("  File not found. Paste the full path again.")


def sensor_pump_main():
    print("Basal review\n")
    glucose_path = ask_path("Path of your glucose file (LibreView CSV): ")
    pump_path = ask_path("Path of your pump file (Medtronic CareLink CSV): ")
    try:
        glucose = load_glucose(glucose_path)
        segments, edit_time, pump_day = load_pump(pump_path)
        rows, window, daily_basal = review(glucose, segments, edit_time)
    except (ValueError, OSError) as error:
        print("\nCould not complete the review:", error)
        return
    print_table(rows, window, daily_basal, pump_day)


PATTERN_DAYS = 14
HBA1C_DAYS = 90


def sensor_usage(window):
    times = window["time"].sort_values()
    if len(times) < 2:
        return 0.0
    gaps = times.diff().dropna().dt.total_seconds() / 60
    gaps = gaps[gaps > 0]
    interval = min(15.0, max(1.0, float(gaps.median()))) if len(gaps) else 15.0
    seconds = interval * 60
    first = times.iloc[0].timestamp()
    buckets = ((times.map(pd.Timestamp.timestamp) - first) // seconds).nunique()
    expected = (times.iloc[-1].timestamp() - first) // seconds + 1
    return min(100.0, 100.0 * buckets / expected)


def usage_label(percent):
    if percent >= 70:
        return "good: the estimate is reliable"
    if percent >= 50:
        return "fair: the estimate may be off"
    return "low: the estimate is not reliable"


def estimated_hba1c(mean_mgdl):
    return (mean_mgdl + 46.7) / 28.7


def range_percentages(window):
    values = window["glucose"]
    below = 100.0 * (values < LOW_LIMIT).mean()
    above = 100.0 * (values > HIGH_LIMIT).mean()
    return below, 100.0 - below - above, above


def label_for(median):
    if median is None:
        return "no data"
    if median < LOW_LIMIT:
        return "low"
    if median > HIGH_LIMIT:
        return "high"
    return "in range"


def group_ranges(medians):
    ranges, current = [], None
    for slot in range(48):
        label = label_for(medians.get(slot))
        if current and current["label"] == label:
            current["end"] = (slot + 1) * 30
            current["values"].append(medians.get(slot))
        else:
            if current:
                ranges.append(current)
            current = {"label": label, "start": slot * 30, "end": (slot + 1) * 30,
                       "values": [medians.get(slot)]}
    ranges.append(current)
    for r in ranges:
        known = [v for v in r["values"] if v is not None]
        r["median"] = sum(known) / len(known) if known else None
    return ranges


def pattern_report(glucose):
    latest = glucose["time"].max()
    pattern = glucose[glucose["time"] >= latest - pd.Timedelta(days=PATTERN_DAYS)]
    long_window = glucose[glucose["time"] >= latest - pd.Timedelta(days=HBA1C_DAYS)]

    mean_recent = pattern["glucose"].mean()
    mean_long = long_window["glucose"].mean()
    usage_recent, usage_long = sensor_usage(pattern), sensor_usage(long_window)
    long_days = (long_window["time"].max() - long_window["time"].min()).days + 1
    below, inside, above = range_percentages(pattern)

    print(f"\nGLUCOSE PATTERN REPORT  ({pattern['time'].min():%Y-%m-%d} to {pattern['time'].max():%Y-%m-%d}, "
          f"{len(pattern)} readings)")
    print("=" * 74)
    print(f"{f'Average glucose (last {PATTERN_DAYS} days)':<36}: {mean_recent:.0f} mg/dL   "
          f"(sensor usage {usage_recent:.0f}% - {usage_label(usage_recent)})")
    print(f"{f'Estimated HbA1c ({long_days} days of data)':<36}: {estimated_hba1c(mean_long):.1f} %   "
          f"(sensor usage {usage_long:.0f}% - {usage_label(usage_long)})")
    if long_days < HBA1C_DAYS:
        print(f"   Note: the file has {long_days} days, not the usual {HBA1C_DAYS}. The estimate is less certain.")
    print("\nTime in each range (share of readings)")
    print(f"   Below range  (< {LOW_LIMIT:g})        : {below:5.1f} %")
    print(f"   In range     ({LOW_LIMIT:g}-{HIGH_LIMIT:g})     : {inside:5.1f} %")
    print(f"   Above range  (> {HIGH_LIMIT:g})        : {above:5.1f} %")

    medians = half_hour_medians(pattern)
    ranges = group_ranges(medians)
    print("\nYOUR TYPICAL DAY (median glucose for each stretch of the day)")
    print("-" * 74)
    for r in ranges:
        value = "-" if r["median"] is None else f"{r['median']:.0f} mg/dL"
        print(f"   {clock(r['start'])}-{clock(r['end'])}   {r['label']:<9} {value}")

    def times(label):
        found = [f"{clock(r['start'])}-{clock(r['end'])}" for r in ranges if r["label"] == label]
        return ", ".join(found) if found else "none found"

    print("\nWHAT THE PATTERN SUGGESTS")
    print("-" * 74)
    print(f"   Glucose is usually in range (so a meal starts from a steadier place): {times('in range')}")
    print(f"   Glucose is usually high (a meal may push it higher; talk to your team):  {times('high')}")
    print(f"   Glucose is usually low (lows tend to happen; follow your low plan):      {times('low')}")
    print(f"   Not enough data: {times('no data')}")
    print("\nExploratory pattern only. It is NOT meal advice or a medical diagnosis.")
    print("Do not delay meals or treatment of lows because of this report; follow your care plan.")


def pattern_main():
    print("Glucose pattern report\n")
    path = ask_path("Path of your glucose file (LibreView CSV): ")
    try:
        glucose = load_glucose(path)
    except (ValueError, OSError) as error:
        print("\nCould not read the file:", error)
        return
    pattern_report(glucose)


try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = os.getcwd()
RECORDS_FILE = os.path.join(HERE, "glucolab_records.json")


def clean_path(text):
    return str(text).strip().strip('"').strip("'")


class Profile:
    KINDS = ("glucose", "pump")

    def __init__(self, user_id, name, glucose_path="", pump_path=""):
        self.user_id = user_id
        self.name = name
        self.paths = {"glucose": glucose_path, "pump": pump_path}

    def set_path(self, kind, path):
        if kind not in self.KINDS:
            return False, "Unknown file type."
        cleaned = clean_path(path)
        if not Path(cleaned).is_file():
            return False, "File not found. Nothing was changed."
        self.paths[kind] = cleaned
        return True, f"Remembered the {kind} file."

    def clear_pump(self):
        self.paths["pump"] = ""

    def usable_path(self, kind):
        stored = self.paths.get(kind, "")
        return stored if stored and Path(stored).is_file() else ""

    def has_pump(self):
        return bool(self.usable_path("pump"))

    def to_dict(self):
        return {"id": self.user_id, "name": self.name, "glucose": self.paths["glucose"], "pump": self.paths["pump"]}

    @staticmethod
    def from_dict(data):
        user_id = int(data["id"])
        name = str(data["name"]).strip()
        if user_id <= 0 or not name:
            raise ValueError("bad record")
        return Profile(user_id, name, str(data.get("glucose", "")), str(data.get("pump", "")))

    def summary(self):
        glucose = self.paths["glucose"] or "-"
        pump = self.paths["pump"] or "none"
        return f"#{self.user_id}  {self.name}\n      glucose file: {glucose}\n      pump file   : {pump}"


class ProfileBook:
    def __init__(self):
        self.profiles = {}
        self.current_id = None

    def add(self, profile):
        if profile.user_id in self.profiles:
            return False, f"ID {profile.user_id} already exists. Nothing was added."
        self.profiles[profile.user_id] = profile
        self.current_id = profile.user_id
        return True, f"User #{profile.user_id} added."

    def remove(self, user_id):
        if user_id not in self.profiles:
            return False, f"No user with ID {user_id}. Nothing was removed."
        del self.profiles[user_id]
        if self.current_id == user_id:
            self.current_id = min(self.profiles) if self.profiles else None
        return True, f"User #{user_id} removed."

    def select(self, user_id):
        if user_id not in self.profiles:
            return False, f"No user with ID {user_id}. The current user was not changed."
        self.current_id = user_id
        return True, f"Current user: {self.profiles[user_id].name}."

    def current(self):
        return self.profiles.get(self.current_id)

    def save(self, path):
        data = {"current": self.current_id, "users": [p.to_dict() for p in self.profiles.values()]}
        try:
            with open(path, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
        except OSError as error:
            return False, f"Could not save: {error}"
        return True, f"Saved {len(self.profiles)} user(s) to {path}"

    def load(self, path):
        if not os.path.exists(path):
            return False, "No saved file yet. Use Save first."
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = json.load(file)
            raw_users = data["users"]
        except (OSError, ValueError, KeyError, TypeError):
            return False, "The save file could not be read. Nothing was loaded."
        loaded, skipped = {}, 0
        for item in raw_users:
            try:
                profile = Profile.from_dict(item)
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            if profile.user_id in loaded:
                skipped += 1
                continue
            loaded[profile.user_id] = profile
        self.profiles = loaded
        wanted = data.get("current")
        self.current_id = wanted if wanted in loaded else (min(loaded) if loaded else None)
        message = f"Loaded {len(loaded)} user(s)."
        if skipped:
            message += f" Skipped {skipped} damaged record(s)."
        return True, message


def ask_int(question, minimum=1, allow_blank=False):
    while True:
        text = input(question).strip()
        if allow_blank and not text:
            return None
        try:
            number = int(text)
        except ValueError:
            print("  Please type a whole number.")
            continue
        if number < minimum:
            print(f"  The number must be {minimum} or more.")
            continue
        return number


def ask_name(question):
    while True:
        text = input(question).strip()
        if text:
            return text
        print("  The name cannot be empty.")


def ask_existing_file(question, blank_hint="press Enter to cancel"):
    while True:
        text = clean_path(input(question))
        if not text:
            return None
        if Path(text).is_file():
            return text
        print(f"  File not found. Paste the full path again, or {blank_hint}.")


def save_quietly(book):
    book.save(RECORDS_FILE)


def new_user(book):
    while True:
        user_id = ask_int("  ID (a number, Enter to cancel): ", allow_blank=True)
        if user_id is None:
            print("  Cancelled.")
            return None
        if user_id in book.profiles:
            print(f"  ID {user_id} already exists. Choose a different ID.")
            continue
        break
    name = ask_name("  Name: ")
    glucose = ask_existing_file("  Path of the glucose file (LibreView CSV): ")
    if glucose is None:
        print("  Cancelled. Nothing was saved.")
        return None
    pump = ask_existing_file("  Path of the pump file (press Enter if you don't have one): ", "press Enter for none")
    profile = Profile(user_id, name)
    profile.set_path("glucose", glucose)
    if pump:
        profile.set_path("pump", pump)
    ok, message = book.add(profile)
    print(" ", message)
    if ok:
        save_quietly(book)
        return profile
    return None


def change_files(book):
    profile = book.current()
    if profile is None:
        print("  There is no current user. Add a user first.")
        return None
    glucose = ask_existing_file("  New glucose file path (Enter to keep the old one): ", "press Enter to keep the old one")
    if glucose:
        print(" ", profile.set_path("glucose", glucose)[1])
    while True:
        answer = input("  New pump file path (Enter to keep the old one, 'none' for no pump): ").strip()
        if not answer:
            break
        if answer.lower() == "none":
            profile.clear_pump()
            print("  The pump file was removed.")
            break
        ok, message = profile.set_path("pump", answer)
        print(" ", message)
        if ok:
            break
    save_quietly(book)
    return profile


def show_users(book):
    if not book.profiles:
        print("  No users yet.")
    for profile in sorted(book.profiles.values(), key=lambda p: p.user_id):
        marker = "*" if profile.user_id == book.current_id else " "
        print(f" {marker}{profile.summary()}")


def prepare_files(book, profile):
    while not profile.usable_path("glucose"):
        print(f"  The glucose file for {profile.name} was not found.")
        path = ask_existing_file("  Path of the glucose file (Enter to cancel): ")
        if path is None:
            return False
        print(" ", profile.set_path("glucose", path)[1])
        save_quietly(book)
    if profile.paths["pump"] and not profile.usable_path("pump"):
        print(f"  The pump file for {profile.name} was not found.")
        path = ask_existing_file("  New path of the pump file (Enter to continue without a pump): ", "press Enter for none")
        if path:
            print(" ", profile.set_path("pump", path)[1])
        else:
            profile.clear_pump()
        save_quietly(book)
    return True


def run_analysis(book, profile):
    if profile is None or not prepare_files(book, profile):
        return
    print(f"\nResults for {profile.name} (ID {profile.user_id})")
    try:
        glucose = load_glucose(profile.paths["glucose"])
        if profile.has_pump():
            segments, edit_time, pump_day = load_pump(profile.paths["pump"])
            rows, window, daily_basal = review(glucose, segments, edit_time)
            print_table(rows, window, daily_basal, pump_day)
        else:
            pattern_report(glucose)
    except (ValueError, OSError) as error:
        print("\nCould not complete the analysis:", error)


MENU = """
---Menu----
1. Add a user
2. Select a user
3. Change my files
4. Remove a user
5. Show saved users
6. Save
7. Load
0. Exit"""


def menu():
    print("Hello Welcome to GLUCOLAB!")
    book = ProfileBook()
    ok, message = book.load(RECORDS_FILE)
    if ok and book.profiles:
        print(" ", message)
    else:
        print("  Let's set up your first user.")
        run_analysis(book, new_user(book))
    while True:
        current = book.current()
        print(MENU)
        print(f"Current user: {current.name} (ID {current.user_id})" if current else "Current user: none")
        choice = input("Choose a number from the above menu: ").strip()
        if choice == "1":
            run_analysis(book, new_user(book))
        elif choice == "2":
            user_id = ask_int("  User ID: ", allow_blank=True)
            if user_id is not None:
                ok, message = book.select(user_id)
                print(" ", message)
                if ok:
                    save_quietly(book)
                    run_analysis(book, book.current())
        elif choice == "3":
            run_analysis(book, change_files(book))
        elif choice == "4":
            user_id = ask_int("  User ID to remove: ", allow_blank=True)
            if user_id is not None:
                ok, message = book.remove(user_id)
                print(" ", message)
                if ok:
                    save_quietly(book)
        elif choice == "5":
            show_users(book)
        elif choice == "6":
            print(" ", book.save(RECORDS_FILE)[1])
        elif choice == "7":
            ok, message = book.load(RECORDS_FILE)
            print(" ", message)
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("  Invalid choice. Please type 0, 1, 2, 3, 4, 5, 6 or 7.")


menu()
