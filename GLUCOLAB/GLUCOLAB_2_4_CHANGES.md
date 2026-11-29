# GLUCOLAB 2.4 changes

- Removed the redundant blue Structured data import notice on the upload screen, without disabling backend upload validation.
- Continue and Change Devices now scroll to the top of the page.
- The recorded/new basal comparison occupies full available width and uses larger cell padding.
- Full sensor history is now returned for the calendar and three-month estimated HbA1c in BOTH sensor-only and sensor+pump modes. Other analysis calculations remain scoped as before.
- Added a calendar month dropdown populated from the earliest/latest dates present in the uploaded valid sensor readings; the calendar footer states the actual uploaded date span.
- HbA1c is estimated only if the earliest valid reading is at least three calendar months before the latest reading, using the most recent three calendar months. It is not a laboratory measurement and does not fill missing data.
- Tests include a synthetic 130-day upload in both modes. No user glucose export was included in the provided project ZIP, so actual historical coverage cannot be independently verified without that file.
