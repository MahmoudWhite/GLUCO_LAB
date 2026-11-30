# GLUCOLAB 2.17 — Omnipod 5 (Glooko) export support

## Problem
Real Omnipod 5 exports failed with "No usable timestamped basal-rate table was found".
The export is a folder (usually a .zip) of separate CSV files, and every file starts
with a `Name:…,Date range:…` line above the real header. Dates are day-first
(`30/11/2026 20:35`) and glucose is in mmol/L. In automated mode Omnipod 5 does not
export an hour-by-hour basal-rate table: `basal_data_1.csv` only lists manual
segments and suspends.

## Changes
- **Several files or a .zip per upload card.** Both "Choose file" buttons accept
  multiple files (Ctrl/⌘-click) or one .zip. Zips are opened in memory; hidden,
  nested-archive and oversized entries are skipped or refused.
- **Glooko headers found under the metadata line**, including the insulin tables.
- **Date order proven from the data.** One unambiguous date such as `30/11/2026`
  settles day-first for the column; truly ambiguous files are still refused.
- **CGM files merged.** `cgm_data_1.csv` and `cgm_data_2.csv` are combined; the
  fingerstick file (`bg_data`, "Manual reading") is excluded from sensor readings.
- **Omnipod 5 insulin review.** Uses the recorded daily totals (`insulin_data`) and
  boluses (`bolus_data`): average basal / bolus / total U per day, basal share,
  boluses and carbs per day, over the same 14-day window as the glucose analysis.
  The last, cut-off day of the export is marked incomplete and left out of averages.
  No basal ranges are reconstructed and no rate changes are simulated.
- Greeting reads the Glooko `Name:` header. Choosing only `basal_data_1.csv` gives
  a message explaining which files are needed.
- Server version `2.17-omnipod-export` (page and server must match).

## Tests
`tests/test_omnipod_glooko_export.py` (synthetic data only).
