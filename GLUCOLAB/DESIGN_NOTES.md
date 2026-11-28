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
