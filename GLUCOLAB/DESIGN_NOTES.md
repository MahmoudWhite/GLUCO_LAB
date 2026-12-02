# GLUCOLAB 3.0 — design layer

Only `index.html` changed. No backend, API, logo, device name or analysis logic was touched.

- **Appearance:** follows the system light/dark setting automatically; the round button in the header overrides it (saved in the browser).
- **Where the theme lives:** one block, `<style id="glucolab-theme">`, at the end of the `<style>` section. All colours are tokens at the top of that block (`--gold`, `--ink`, `--bg`, `--glass` ...). Change a token to re-colour everything.
- **Charts:** the canvas charts read `--cv-*` tokens through `P("name")`, so they re-draw correctly when the theme switches.
- **Logos:** unchanged. In dark mode, dark logos (Medtronic, Tandem, Omnipod ...) sit on a light plate so they remain legible and exact.
- **Motion:** gentle staggered reveal, hover lift, animated bars. Disabled automatically for users who prefer reduced motion.
- **Fonts:** system fonts only (Palatino/Iowan for headings, Inter/Segoe UI for data), so the app still works fully offline.

## 7.0 Glasshouse
Arcade games removed. New frosted-glass dashboard look: blurred warm interior backdrop, floating pill nav, charcoal/silver/yellow (#FFC93C) palette, italic serif accent, animated glucose-trace monitor card, sparkline stat cards, floating dark action bar. Light/dark follow the system; device logos sit on dark tiles in dark mode.

### 7.1
Removed the page header block (eyebrow, big title, description). Results now start with just "Hello, <name>!" aligned with the sections. Dark-mode logos have no background tile. Upload-panel toggle tab is now glass and flush with the panel edge.

### 7.2
Removed the decorative sparklines/circles on stat cards. Removed the "03 Time format" section and step; a 12h/24h toggle (default 24h) now sits in the bottom action bar.

### 7.3
Bottom action bar is a glass bar fixed to the screen (one tidy row, no wrapping when the log switch is on). "Time" label removed from the 12h/24h toggle. The analysis pill is replaced by a glass loading screen with a falling blood drop and a passing glucose trace.

### 7.4
Removed the step pills; drawer arrow is now a borderless chevron inside the panel edge; loading screen is blur only (drop above, graph below, no overlap); orange logo with theme-coloured face; no black buttons/badges/terminal in light mode; file check shows a spinner and timestamp parsing for uniform CSV/ISO exports is ~3-4x faster (falls back to the original parser otherwise).

### 7.5
Basal "Changing" is now graph-based: each rate segment uses the average of the 24-hour profile graph's median line. In range (70-180) shows "-" (no modification); above = +0.05, below = -0.05; above + repeated lows = conflict. Tests in tests/test_patterns.py and tests/test_agp_and_totals.py were updated to match. Blood-drop loader rebuilt (gradient drop, gravity fall, splash, pool, ripples).

### 7.6
Logo restyled: slate rounded-square tile with a yellow face circle and cream -_- (matches the reference image).

### 7.7
Logo: kept the round face logo, background changed to the yellow/orange (#F8B715) from the reference; face black in light mode, white in dark mode.

### 7.8
Basal steps now require the graph's median line to be out of range for at least half of the segment AND its average out of range (mostly-in-range segments show -). Blood drop now falls into a visible pond with rings, jet and splash.

### 7.9
Loading screen: blood drop removed; now a glucose trace draws itself while a glowing, pulsing point travels along it (same idea as the setup hero animation).

### 7.10
Bottom action bar is sticky: it floats at the bottom of the screen while scrolling and settles in its normal place above the footer at the end of the page.

### 7.11 Saved on this device
Finished analyses are stored in the browser (IndexedDB database "glucolab"), keyed by first name + sensor + pump, max 12. A "Saved on this device" panel on the first screen lists them (Open / Delete), with a "Remember my analyses" switch, Export/Import backup (JSON) and Delete all. Nothing is sent to the server; no backend change. Restored analyses hide the food/insulin log panel (it needs the original files).

### 7.12 Formula-based basal step
Replaces the fixed ±0.05 U/h step. For a flagged segment (typical glucose out of range for ≥50% of it):
`change = 0.5 × share_out_of_range × (typical − 120 mg/dL) ÷ (ISF × 5 h)`, ISF = 1800 ÷ TDD, TDD ≈ recorded daily basal ÷ 0.5.
Limited to +15% / −25% of the current rate, rounded to the pump increment (0.025 U/h below 1 U/h, else 0.05), minimum one step. Implemented in `basal_step()` in `app.py`; tests in `tests/test_patterns.py`.
Illustrative only: inspired by published automated-insulin-delivery practice, not a copy of any commercial algorithm, and not a dosing recommendation.

### 7.13 Pump steps
One pump step = 0.05 U/h (`PUMP_STEP_U_PER_H`); a range is never raised above 2.60 U/h (`MAX_RATE_U_PER_H`). The table shows the change as rate and steps, e.g. `+0.10 (+2)`. The "Saved on this device" panel now sits at the end of the first screen.

### 7.14 Gentler steps
Gain 0.5 → 0.3; caps +15%/−25% → +10%/−15%. UI falls back to change÷0.05 if an older server omits `steps`.

### 7.15 Gain 0.3 → 0.2
Only 20% of the calculated correction is applied.

### 7.16 Website matches the console
- Basal cap is +10% / −10% of the current rate; a rate whose 10% is below one 0.05 U/h step does not move (`basal_step`).
- Sensor usage % (`sensor_usage_pct`) shown next to average glucose and estimated HbA1c; HbA1c is also estimated for shorter files (flagged "less certain"), the full 3-month rule still sets `estimated_hba1c_3m_enough_data`.
- New "Your typical day" panel: in-range / high / low hour ranges from the AGP median profile.

### 7.17 Polish
- Food & insulin log panel only shows when the log switch was turned on in setup.
- Sensor usage is a visible pill on the Average glucose and Estimated HbA1c cards (falls back to a client-side estimate if the server is older).
- Meal timeline restyled: pill track, soft gradients, glowing gold windows, pill labels, tick marks, no scrollbar.

### 7.20 Saved users in the top bar
Most recent saved analysis per name (no repeated names) shown as chips in the middle of the nav; click opens it, the open one is highlighted. Nav stays unchanged when nothing is saved; hidden below 760px.

## 7.21 – 7.23
- 7.21: saved users appear in the nav bar as plain names separated by a faint `|`; one per name (most recent). Hidden when nothing is saved.
- 7.22: the current user's name is shown in orange.
- 7.23: "Saved on this device" is now a drawer. Click the GLUCOLAB logo or name to open it under the nav; click outside, press Escape, or open a saved analysis to close it. Works on the first screen and on results, in light and dark.
- 7.24: the saved drawer is laid out horizontally: title on the left, analyses in one sideways-scrolling row, backup buttons on the right (stacked on phones).
- 7.25: saved analyses are a left sidebar that slides in over the page (logo/name opens it; x, Escape or a click outside closes it).
- 7.26: opening a user's analysis changes the GLUCOLAB logo to that user's colour (chosen from their name) and adds a faint page tint; 'Change devices' brings back the original yellow logo.
- 7.27: saved cards in the sidebar show the user's round -_- profile picture in their colour.
- 7.28: device versions. Computer (1025px+): centred wide layout. iPad (561-1024px): wrapping top bar, space for the side tab, touch-sized buttons. Phone (up to 560px): two-row top bar, full-width saved sidebar, results header stacked, big numbers sized to fit, floating panel tab at the bottom-left, fewer chart axis labels.
- 7.29: fixed the upside-down hover message on the spinning file-check ring (only the ring spins now, not the tooltip).
- 7.30: phone/iPad polish. The upload sidebar was squeezed into two narrow columns on phone and iPad; it is now one full-width column. Device-card badges no longer poke out on phones. No horizontal scrolling at 360, 390, 768, 820 or 1180 px wide.
- 7.31: on phone and iPad the floating arrow tab is replaced by a plain 'Upload files' / 'Hide upload panel' button at the top of the page. The computer version keeps the arrow tab.

## 7.32 phone/iPad polish
- Phone header is one slim pill row (logo, appearance toggle, Change devices); status pills and user chips are hidden on phone, and the header stays at the top while scrolling. Looks match the computer header.
- Phone picker: decorative preview chart removed, tighter heading, sensor cards visible sooner; bottom setup bar is one row (12h/24h + continue button).
- Calendar header stays on one row (‹ month ›); meal timeline fades at its clipped edge; stat cards 3 columns on iPad, 2 on phone.
- 7.32b: iPad header also slim (no status pills, one row); phone in/below/above range cards sit in 3 columns.
- 7.32c: phone stat cards become a calm list (label left, value right) so nothing is clipped.
- 7.32d (full phone/iPad audit at 360/390/430/820, light + dark): device cards share one layout (logo left, format badge right, name, maker); tables fit the screen; readings chart axis labels no longer overlap; hourly lists fade at the bottom to show they scroll; 360px header and bottom bar fit; iPad stat cards 3 across and pump badges stay inside their cards.
- 7.32e: on phones the upload panel opens as a full-screen sheet with a Close button.
- 7.32f: phone upload sheet has its own Close button; bottom setup bar always fixed on phone, log-sheet switch removed on phone; desktop upload arrow now sits static before the panel heading; fixed layout collapse between 821 and 1024 px.
- 7.33: the history page is served at /history (history.html, route in app.py).
- 7.34: Excel log sheet header is Excel gold (#FFC000), 'Meal info' column is short, and a new 'Notes' column was added (9 columns).

## 7.35 — Excel log sheet rebuilt with openpyxl
- The 7.34 raw-XML edit (9th column) made Excel report the file as corrupted. `generate_xlsx` in `log_sheet.py` now loads `assets/log_style_template.xlsx` with openpyxl and writes the workbook with `wb.save()`, so the package is always valid.
- Header colour is gold #FFC000; columns: Date, Reason / Meal Type, Time, BG Before, Carbs, Unites, BG After (2hrs), Meal info, Notes.
- Dates use the hand-made style ("Wed Oct. 21"), always rotated; short days get taller rows so nothing is clipped.

## 7.36 — Unique random user colours
Each user (name) gets a random colour on first sight, stored in localStorage (glucolab_user_colors). No two users share a colour: unused palette colours first, then random pastels with distinct hues.

## 7.37 — Phone welcome label, clearer log-sheet error
- Phone: the "WELCOME TO GLUCOLAB · YOUR DEVICE SETUP" pill is larger (12px) and sits directly below the header (hero top padding 62px → 12px); it still fits one line at 360px.
- `/api/export-log-sheet`: unexpected failures are now logged and the message ends with the error class, e.g. "(FileNotFoundError: ...)", so the cause is visible.
- 7.37b: the log sheet template is also embedded in log_template_data.py; the export works even if assets/log_style_template.xlsx is missing on the server (that was the cause of 'FileNotFoundError' on Render).
- 7.38: social link preview (Open Graph/Twitter tags in index.html, /social-preview.jpg route, image embedded in social_image_data.py).

## 7.39 — Effects from the video
Added (desktop mouse only, off with reduced motion): magnetic buttons, cursor spotlight on device-card borders, gentle 3D tilt (max 4deg), custom gold cursor ring, sticky nav that shrinks + blurs on scroll, round back-to-top button. Already existed: scroll reveal (.rv), smooth scrolling, hover feedback, glass header, native dropdowns.

## 7.40
- Removed mouse effects (spotlight, card tilt, custom cursor). Kept magnetic buttons, back-to-top and the shrinking header; the shrunk header is tighter to the sides with the subtitle hidden.
- Launch checklist: /privacy and /terms (site_pages.py), custom 404 (HTML for pages, JSON for /api), robots.txt, sitemap.xml, HTTPS redirect + HSTS in public mode, gzip, per-IP rate limit (30 POSTs/min on /api), meta descriptions for guides and history, footer links, text contrast fixes for footer and device hints.
- Deliberately not added: cookie banner (site sets no cookies), analytics.
