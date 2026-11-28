# GLUCOLAB 2.8 — Optional personalized analysis greeting

After analyzing uploaded device exports, GLUCOLAB shows “Hello, <first name>! Hello, <first name>!” when an explicit patient name is present in the export's metadata; otherwise it shows “Here is your data analysis!”. It checks pump file metadata first, then sensor file metadata. The UI renders the name using `textContent`, not HTML. It does not infer names from filenames, doctors, hospitals or device models. The name is not stored in a database. Existing glucose processing and GLUCOLAB Arcade are unaffected.

Supported explicit labels include `Patient Name`, `Patient First Name`, `First Name`, and common JSON patient keys. CSV, TSV, JSON and XLSX structured uploads can be inspected. Unsupported or absent metadata yields a neutral greeting.
