# GLUCOLAB 2.16: Food & insulin log sheet export

The results page has a **Create your food & insulin log sheet** panel in MiniMed sensor+pump mode. Select an inclusive **From** and **To** range (1–31 calendar days), then click **Download Excel log**. The server reuses the selected sensor and pump files and returns an XLSX without storing the uploaded files.

The workbook duplicates the supplied sheet's eight original headings, column widths, bright yellow header, cell styles, date grouping, and time formats. The final **Meal info** column is intentionally left blank for the user to fill; the source example's old health data and private text are not present in the bundled style-only template.

## Auto-filled events

- CareLink **BWZ Carb Input (grams)** supplies carbohydrate entries when explicitly recorded.
- **Bolus Volume Delivered (U)** supplies actual bolus units, matched to the nearest preceding Bolus Wizard entry within 20 minutes. **Selected** or **estimated** bolus volumes are *not* substituted for delivered values.
- Explicit pump correction entries with actual delivered insulin are labeled **Correction bolus**.
- Timestamped sensor glucose closest to an event (within 15 minutes) can fill **BG Before**; explicit Bolus Wizard BG takes priority.
- The closest actual sensor reading within 15 minutes of the event timestamp **plus two hours** fills **BG After (2hrs)**. It does **not** imply glucose was measured at precisely two hours, nor a meal response estimate.
- Sensor low-glucose episodes are represented by their first observed low reading below 70 mg/dL (3.9 mmol/L), separated by non-low readings or sensor gaps exceeding 20 minutes; no treatment or carb intake is assumed.
- Sensor dates with no matching recorded events are left as blank event rows.

## Limits and safety

This is a convenience transcript of *recorded events*, not proof of everything eaten or insulin taken; unrecorded snacks, injections, and low-glucose treatments cannot be reconstructed. Pump events that lack reliable delivery/carbohydrate fields are not invented. The export currently requires a MiniMed CareLink CSV with explicit Bolus Wizard carb and delivered-bolus columns; generic basal-only pump exports do not suffice.

BG glucose readings are historical and are not medical advice. No dose calculations, setting recommendations, or guessed meals are included. These values and labels should be manually reviewed against the original device records before clinical use.

## Updated Excel-log event rules (2.26)

- **BG After (2hrs):** the first recorded sensor reading at or after the event time plus two hours, up to 90 minutes later. A value earlier than two hours is never substituted. Cells remain blank if no observation falls in this window. Select a filled cell in column G in Excel to see the **actual reading timestamp** in its input message.
- **Low glucose (sensor):** in the **Excel food/insulin log only**, a new low-glucose event starts when an actual sensor reading is **strictly below 80 mg/dL** (or the equivalent for mmol/L exports). Consecutive low readings are consolidated into episodes, with a new episode after recovery or a gap over 20 minutes. Exactly 80 is not low by this rule.
- The main glucose dashboard, low-event statistics, and clinical explanations retain their existing thresholds; no actual doses or missing glucose values are invented.
