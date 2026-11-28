"""Basal review (standalone). Press Run in Spyder, paste the two file paths, read the table.

Does NOT need app.py. Needs only Python + pandas (comes with Anaconda).
Illustrative only: not a dosing recommendation. Always review with a diabetes care team.

How it works
  1. Read the glucose file (LibreView CSV) and the pump file (Medtronic CareLink CSV).
  2. Build the typical-day glucose line: the median of each half hour of the day.
  3. For each pump basal range decide: increase / decrease / no change.
  4. Size the step with a formula, limit it, and round it to whole pump steps.
"""
import csv
import io
from pathlib import Path

import pandas as pd

# ----------------------------------------------------------------- settings
LOW_LIMIT, HIGH_LIMIT = 70.0, 180.0     # target range, mg/dL
RECENT_DAYS = 14                        # days of glucose to look at
MIN_READINGS, MIN_DAYS = 5, 2           # needed for one half-hour slot to count
MIN_SHARE = 0.5                         # share of a range that must be out of target range
MMOL = 18.0182                          # mmol/L -> mg/dL

TARGET = 120.0                          # glucose the correction aims at, mg/dL
BASAL_SHARE_OF_TDD = 0.5                # basal is about half of the total daily dose
ISF_RULE = 1800.0                       # ISF = 1800 / TDD
ACTION_HOURS = 5.0                      # insulin action time
GAIN = 0.2                              # only 20 % of the calculated correction is used
MAX_UP, MAX_DOWN = 0.10, 0.15           # largest change as a share of the current rate
STEP = 0.05                             # one pump step, U/h
MAX_RATE = 2.60                         # highest basal rate for one range, U/h


# ------------------------------------------------------------- reading files
def read_lines(path):
    raw = Path(path).read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16").splitlines()
    try:
        return raw.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return raw.decode("cp1252").splitlines()


def read_table(path, must_have):
    """Find the header row (it is not always the first line) and return a DataFrame."""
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
    """Try day-first and month-first layouts; use the one that reads every value."""
    values = values.astype(str).str.strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M", "%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%d-%m-%Y %H:%M",
                "%d/%m/%Y %I:%M %p", "%m/%d/%Y %I:%M %p"):
        parsed = pd.to_datetime(values, format=fmt, errors="coerce")
        if parsed.notna().mean() > 0.98:
            return parsed
    raise ValueError("Could not read the dates and times.")


def load_glucose(path):
    """Return a DataFrame with columns: time, glucose (mg/dL), day."""
    table = read_table(path, ["timestamp", "glucose"])
    time_col = find_column(table, "timestamp")
    glucose_cols = [c for c in table.columns if "glucose" in c.lower() and "ketone" not in c.lower()]
    # Historic first, scan only when historic is empty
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


def load_pump(path):
    """Return (segments, profile_edit_time). segments = list of dicts start/end minute + rate."""
    table = read_table(path, ["date", "time", "basal"])
    date_col, time_col = find_column(table, "date"), find_column(table, "time")
    rate_col = find_column(table, "basal rate")
    times = parse_times(table[date_col].astype(str) + " " + table[time_col].astype(str))
    rates = pd.to_numeric(table[rate_col], errors="coerce")
    # Last time the profile was edited (if the file says so)
    edit_time = None
    for name in table.columns:
        if "marker" in name.lower() or "event" in name.lower():
            text = table[name].fillna("").str.lower()
            hits = times[text.str.contains("profile")].dropna()
            if len(hits):
                edit_time = hits.max()
    entries = pd.DataFrame({"time": times, "rate": rates}).dropna()
    entries = entries[entries["rate"] > 0]          # ignore zero-rate (suspend) entries
    entries["day"] = entries["time"].dt.date
    # Use the most recent day that starts at 00:00 (a full 24-hour pattern)
    for day in sorted(entries["day"].unique(), reverse=True):
        rows = entries[entries["day"] == day].sort_values("time")
        minutes = (rows["time"].dt.hour * 60 + rows["time"].dt.minute).tolist()
        if minutes and minutes[0] == 0:
            rows = rows.drop_duplicates(subset="time")
            starts = [int(m) for m in minutes]
            ends = starts[1:] + [1440]
            segments = [{"start": a, "end": b, "rate": float(r)}
                        for a, b, r in zip(starts, ends, rows["rate"])]
            return segments, edit_time, day
    raise ValueError("No complete 24-hour basal pattern (starting at 00:00) was found.")


# ----------------------------------------------------------- the glucose line
def half_hour_medians(glucose):
    """Median glucose for each half hour (0..47). Slots with too little data are left out."""
    data = glucose.copy()
    data["slot"] = data["time"].dt.hour * 2 + data["time"].dt.minute // 30
    medians = {}
    for slot, group in data.groupby("slot"):
        if len(group) >= MIN_READINGS and group["day"].nunique() >= MIN_DAYS:
            medians[int(slot)] = float(group["glucose"].median())
    return medians


def repeated_low_hours(glucose):
    """Hours (0..23) where a low episode started on two days in a row."""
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
    """Return typical glucose, share above, share below, decision and a reason."""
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


# -------------------------------------------------------------- the formula
def basal_change(rate, typical, share, daily_basal, direction):
    """Size of the change in U/h (positive = more insulin), in whole pump steps."""
    error = typical - TARGET
    if daily_basal:
        tdd = daily_basal / BASAL_SHARE_OF_TDD          # total daily dose estimate
        isf = ISF_RULE / tdd                            # mg/dL per unit
        raw = GAIN * share * error / (isf * ACTION_HOURS)
    else:
        raw = direction * 0.10 * rate * share           # fallback: 10 % of the rate
    cap = rate * (MAX_UP if direction > 0 else MAX_DOWN)
    limited = max(-cap, min(cap, raw))
    steps = max(1, min(int(cap / STEP + 1e-9), round(abs(limited) / STEP)))
    if direction > 0:
        steps = max(0, min(steps, int((MAX_RATE - rate) / STEP + 1e-9)))   # stay under the maximum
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
            elif action == "high" and steps == 0:
                action, reason = "unchanged", f"Already at the pump maximum ({MAX_RATE:.2f} U/h)"
        rows.append({**seg, "typical": typical, "above": above, "below": below, "action": action,
                     "change": round(change, 3), "steps": steps, "new": round(seg["rate"] + change, 3),
                     "reason": reason, "raw": raw})
    return rows, window, daily_basal


# ------------------------------------------------------------------ printing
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
    print("\nFormula: change = 0.2 x share x (typical - 120) / (ISF x 5 h), ISF = 1800 / TDD, "
          "TDD = daily basal / 0.5;")
    print("limited to +10% / -15% of the rate, whole 0.05 U/h steps, never above 2.60 U/h.")
    print("Illustrative only. Not a dosing recommendation; nothing was changed on any pump.")


def ask_path(question):
    while True:
        text = input(question).strip().strip('"').strip("'")
        if Path(text).is_file():
            return text
        print("  File not found. Paste the full path again.")


def main():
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


if __name__ == "__main__":
    main()
