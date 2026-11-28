# GLUCOLAB 2.5 — Full history verification

- Tested using a user-supplied LibreView export (not bundled in this release): 81,497 historical readings; 934 days with glucose records; first date May 9, 2022 and last date November 20, 2026.
- End-to-end API sensor-only returned 934 calendar records covering all uploaded days and estimated HbA1c of 8.12% from the latest 3-month window, separate from the recent 14-day analysis (1,324 observations).
- Health check now reports API schema 4 and `version: 2.5-full-history-verified` so stale Python servers can be detected. Frontend also checks the full-history payload is present before showing results.
- No user-uploaded glucose data is included in this ZIP.

## Installation / troubleshooting

1. Extract this new ZIP into a separate folder.
2. Close old Anaconda Prompt sessions that run GLUCOLAB (`Ctrl+C`).
3. In a *new* Anaconda Prompt, navigate to the NEW extracted `GLUCOLAB` folder and run `python app.py`.
4. In Chrome press `Ctrl+F5` at http://127.0.0.1:8000 to reload the UI.
5. Upload the complete original LibreView export again. The calendar should show the full uploaded date span, and previous months should be selectable. Other analysis panels intentionally remain limited to the latest analysis window.

Glucose-derived HbA1c is an estimate rather than an HbA1c lab test. Gaps and limitations in CGM coverage may reduce reliability.
