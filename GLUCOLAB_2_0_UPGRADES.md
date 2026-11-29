# GLUCOLAB 2.0 — additive dashboard upgrades

This package preserves the original device chooser, logos, device-specific export instructions, legacy CSV normalization, existing reports, and basal review while adding:

1. **Dashboard:** additional below/in/above-target observed-reading percentages. These are *reading-based*, not time-weighted clinical TIR.
2. **Chronological graph:** choose the entire analyzed range or last 7, 3, or 1 day(s) relative to the latest included glucose reading; mouse hover reveals the nearest plotted glucose reading. Disconnect segments at >20-minute gaps. The preexisting 24-hour AGP-style graph remains.
3. **Ask GLUCOLAB:** one-click example questions; days with data, day with most detected low-episode starts, and original summary/hourly questions. It is a deterministic question parser, **not an AI model** and gives no medical treatment advice.
5. **Upload feedback:** local extension, size and empty-file validation before submission, plus explanatory messages; existing server-side column/unit validation and device normalization remain authoritative.
6. **Glucose calendar:** month navigation, day-level observed-reading percentages and details (count, average, min, max). No readings show as grey; colors describe readings, not medical status.

## Start locally

Extract the ZIP **to a NEW folder** (do not merge into an older GLUCOLAB folder). Open that folder in Anaconda Prompt, install dependencies if necessary with `pip install -r requirements.txt`, then `python app.py`. Open `http://127.0.0.1:8000` in your browser. If the page looks stale, restart the server and hard-refresh with Ctrl+F5.

Use synthetic sample data in `samples/` for initial testing. Do not upload identifiable patient data to an unreviewed public deployment.

## Compatibility / validation

- Automated suite: 97 existing tests passing at packaging time.
- Python source compiled and JavaScript `node --check` passed.
- No browser end-to-end visual testing carried out; please inspect the layout locally.
- The historical chart uses the backend's point-limited sample and is not a substitute for full raw exported records.
