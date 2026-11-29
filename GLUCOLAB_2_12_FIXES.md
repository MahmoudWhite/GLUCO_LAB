# GLUCOLAB 2.12 fixes

- A file checkmark appears only after `/api/validate-upload` uses the same Python glucose/basal normalizer as analysis and confirms dated raw rows. The yellow ellipsis means checking; red X means incompatible or server unavailable. Full clinical correctness is not guaranteed.
- The Analyze button remains disabled until all required files have actually passed the server-side format check. A disabled button uses a `not-allowed` cursor rather than `wait`.
- Name extraction from explicit CareLink `First Name` metadata is returned by prevalidation as well as final analysis. The analyzed response is preferred; a validated pump-name fallback is used only if missing.
- Health version identifies GLUCOLAB 2.12, so older server versions cannot silently masquerade as the latest version.
- Existing six games, charts, calendar and HbA1c code preserved.

If a prior GLUCOLAB server is running, stop it with Ctrl+C before launching the new extracted folder. Refresh the browser with Ctrl+F5.
