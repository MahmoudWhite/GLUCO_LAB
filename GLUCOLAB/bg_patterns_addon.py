# ====================================================================================
# GLUCOSE PATTERN REPORT: add this block to your existing file (below the old functions).
# It re-uses what the old code already defines: pd, LOW_LIMIT, HIGH_LIMIT, MIN_READINGS,
# MIN_DAYS, MMOL, load_glucose, half_hour_medians, clock, ask_path.
# Call  pattern_main()  to run it (see the bottom of this block).
# ====================================================================================
PATTERN_DAYS = 14       # days used for the daily pattern and the range percentages
HBA1C_DAYS = 90         # days used for the HbA1c estimate


# ----------------------------------------------------------------- calculations
def sensor_usage(window):
    """Percent of the expected sensor readings that are present (sensor worn and working).

    Time is cut into buckets of one reading interval (15 min for most LibreView files);
    usage = buckets that contain a reading / buckets expected. Extra manual scans do not count twice.
    """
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
    return (mean_mgdl + 46.7) / 28.7            # standard eAG -> HbA1c conversion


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


# ------------------------------------------------------------------- the report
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


# To run it, put this at the very bottom of your file instead of (or next to) main():
# if __name__ == "__main__":
#     pattern_main()
