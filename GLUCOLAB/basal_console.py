"""GLUCOLAB basal review for Spyder: press Run (F5), paste the two file paths, read the table.

Needs app.py, device_imports.py, log_sheet.py and patient_greeting.py in the same folder.
Illustrative only: not a dosing recommendation. Show any result to your diabetes care team.
"""
import os
import sys
import types
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:  # app.py also builds the website; if fastapi is missing use an empty stand-in
    import fastapi  # noqa: F401
except ImportError:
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
    from app import analyze_files, CORRECTION_GAIN, MAX_INCREASE_PCT, MAX_DECREASE_PCT, \
        PUMP_STEP_U_PER_H, MAX_RATE_U_PER_H, TARGET_MGDL
except ModuleNotFoundError as error:
    sys.exit(f"Missing: {error.name}. Put this file next to app.py, or run  !pip install pandas openpyxl")


def ask_path(question):
    while True:
        text = input(question).strip().strip('"').strip("'")
        if Path(text).is_file():
            return Path(text)
        print("  File not found. Paste the full path again.")


def explain_rules():
    print("HOW A RANGE IS JUDGED")
    print("  1. Median glucose per half-hour (needs >=5 readings on >=2 days) = the AGP median line.")
    print("  2. For each pump range: typical = average of those medians; share = part of the range out of target range.")
    print("  3. typical above the high limit AND >=50% above it -> increase;")
    print("     typical below the low limit  AND >=50% below it -> decrease; otherwise no change (-).")
    print("  4. Repeated lows inside an increase range -> conflict, left unchanged.")
    print("SIZE OF THE STEP")
    print(f"  change = {CORRECTION_GAIN} x share x (typical - {TARGET_MGDL:g}) / (ISF x 5 h),  ISF = 1800 / TDD,  TDD = daily basal / 0.5")
    print(f"  limited to +{MAX_INCREASE_PCT:.0%} / -{MAX_DECREASE_PCT:.0%} of the current rate, whole steps of {PUMP_STEP_U_PER_H} U/h, never above {MAX_RATE_U_PER_H} U/h.")


def print_table(pattern):
    segments = pattern.get("segments") or []
    if not segments:
        print("No complete pump basal profile could be established, so no table was made.")
        for warning in pattern.get("warnings", [])[-2:]:
            print(" -", warning)
        return
    print(f"\n{'Range':<13}{'Now U/h':>8}{'Typical':>9}{'Above':>7}{'Below':>7}  {'Decision':<10}{'Change':>8}{'Steps':>6}{'New U/h':>9}")
    print("-" * 82)
    for s in segments:
        typical = "-" if s["typical_glucose"] is None else f"{s['typical_glucose']:.0f}"
        print(f"{s['start']+'-'+s['end']:<13}{s['original_rate']:>8.3f}{typical:>9}"
              f"{s['share_above']:>7.0%}{s['share_below']:>7.0%}  {s['action']:<10}"
              f"{s['change']:>+8.2f}{s.get('steps', 0):>+6d}{s['illustrative_rate']:>9.3f}")
    print("-" * 82)
    print("Reasons:")
    for s in segments:
        print(f"  {s['start']}-{s['end']}: {s['reason']}")
    day, new_day = pattern.get("observed_daily_basal_u"), pattern.get("illustrative_daily_basal_u")
    if day is not None and new_day is not None:
        print(f"\nDaily basal: {day:.2f} U -> {new_day:.2f} U  ({new_day - day:+.2f} U)")


def main():
    print("GLUCOLAB basal review\n")
    libre_path = ask_path("Path of your glucose file (LibreView): ")
    pump_path = ask_path("Path of your pump file (Medtronic CareLink): ")
    print("\nAnalyzing, please wait...")
    try:
        with open(libre_path, "rb") as lf, open(pump_path, "rb") as pf:
            result = analyze_files(lf, pf)
    except Exception as error:
        print("Could not analyze the files:", error)
        return
    explain_rules()
    print_table(result["pattern"])
    print("\nIllustrative only. Not a dosing recommendation; nothing was changed on any pump.")


main()
