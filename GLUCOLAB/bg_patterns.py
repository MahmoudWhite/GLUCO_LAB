"""Glucose pattern report (standalone). Press Run in Spyder, paste the file path, read the report.

Does NOT need app.py. Needs only Python + pandas (comes with Anaconda).
Shows: average glucose, estimated HbA1c (with sensor usage), % below / in / above range, and the
hours of the day where the glucose pattern is lower, higher or low.
Exploratory only: it is not meal advice and not a medical diagnosis.
"""
import csv
import io
from pathlib import Path

import pandas as pd

LOW_LIMIT, HIGH_LIMIT = 70.0, 180.0     # target range, mg/dL
PATTERN_DAYS = 14                       # days used for the daily pattern and range percentages
HBA1C_DAYS = 90                         # days used for the HbA1c estimate
MIN_READINGS, MIN_DAYS = 5, 2           # needed for one half-hour slot to count
MMOL = 18.0182                          # mmol/L -> mg/dL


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
    """Return a DataFrame with columns: time, glucose (mg/dL), regular, day."""
    table = read_table(path, ["timestamp", "glucose"])
    time_col = find_column(table, "timestamp")
    glucose_cols = [c for c in table.columns if "glucose" in c.lower() and "ketone" not in c.lower()]
    # Historic first, scan only when historic is empty
    glucose_cols.sort(key=lambda c: 0 if "historic" in c.lower() else 1)
    value = pd.Series(float("nan"), index=table.index)
    regular = pd.Series(False, index=table.index)   # True = automatic sensor reading
    for col in glucose_cols:
        number = pd.to_numeric(table[col], errors="coerce")
        if "mmol" in col.lower():
            number = number * MMOL
        if "scan" not in col.lower():
            regular = regular | (number.notna() & value.isna())
        value = value.fillna(number)
    frame = pd.DataFrame({"time": parse_times(table[time_col]), "glucose": value,
                          "regular": regular}).dropna(subset=["time", "glucose"])
    frame = frame[(frame["glucose"] >= 20) & (frame["glucose"] <= 600)]
    if frame.empty:
        raise ValueError("No usable glucose readings were found.")
    frame = frame.sort_values("time").reset_index(drop=True)
    frame["day"] = frame["time"].dt.date
    return frame



# ----------------------------------------------------------------- calculations
def sensor_usage(window):
    """Percent of the expected automatic readings that are present (the sensor was worn / working)."""
    regular = window[window["regular"]] if window["regular"].any() else window
    if len(regular) < 2:
        return 0.0
    gaps = regular["time"].diff().dropna().dt.total_seconds() / 60
    interval = min(15.0, max(1.0, float(gaps.median())))        # 15 min for most LibreView exports
    span = (regular["time"].max() - regular["time"].min()).total_seconds() / 60
    expected = span / interval + 1
    return min(100.0, 100.0 * len(regular) / expected)


def usage_label(percent):
    if percent >= 70:
        return "good: the estimate is reliable"
    if percent >= 50:
        return "fair: the estimate may be off"
    return "low: the estimate is not reliable"


def estimated_hba1c(mean_mgdl):
    return (mean_mgdl + 46.7) / 28.7            # standard eAG -> HbA1c conversion


def range_percentages(window):
    values = window["glucose"]
    below = 100.0 * (values < LOW_LIMIT).mean()
    above = 100.0 * (values > HIGH_LIMIT).mean()
    return below, 100.0 - below - above, above


def half_hour_medians(window):
    data = window.copy()
    data["slot"] = data["time"].dt.hour * 2 + data["time"].dt.minute // 30
    medians = {}
    for slot, group in data.groupby("slot"):
        if len(group) >= MIN_READINGS and group["day"].nunique() >= MIN_DAYS:
            medians[int(slot)] = float(group["glucose"].median())
    return medians


def label_for(median):
    if median is None:
        return "no data"
    if median < LOW_LIMIT:
        return "low"
    if median > HIGH_LIMIT:
        return "high"
    return "in range"


def group_ranges(medians):
    """Merge neighbouring half-hour slots with the same label into time ranges."""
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


def clock(minute):
    return f"{(minute // 60) % 24:02d}:{minute % 60:02d}" if minute < 1440 else "24:00"


# ------------------------------------------------------------------- the report
def make_report(glucose):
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


def ask_path(question):
    while True:
        text = input(question).strip().strip('"').strip("'")
        if Path(text).is_file():
            return text
        print("  File not found. Paste the full path again.")


def main():
    print("Glucose pattern report\n")
    path = ask_path("Path of your glucose file (LibreView CSV): ")
    try:
        glucose = load_glucose(path)
    except (ValueError, OSError) as error:
        print("\nCould not read the file:", error)
        return
    make_report(glucose)


if __name__ == "__main__":
    main()
