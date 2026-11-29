
# GLUCOLAB — Test Results

## 1. Testing Environment

| Parameter | Details |
|---|---|
| Operating System | Windows |
| Python Version | 3.14.6 |
| Testing Framework | pytest 9.0.3 |
| Development Environment | Visual Studio Code |
| Total Automated Tests | 132 |

## 2. Testing Commands

Initial testing command:

```bash
python -m pytest -v
```

Second testing command using UTF-8 mode:

```bash
python -X utf8 -m pytest -v
```

## 3. Automated Testing Results

| Metric | Initial Test Run | Second Test Run |
|---|---:|---:|
| Total Tests | 132 | 132 |
| Passed | 124 | 129 |
| Failed | 8 | 3 |
| Warnings | 1 | 1 |
| Success Rate | 93.94% | 97.73% |
| Execution Time | 23.04 seconds | 23.70 seconds |

## 4. Encoding Issue

- Error: UnicodeDecodeError
- Original encoding: CP1252
- Required encoding: UTF-8
- Affected tests: 5
- Result after enabling UTF-8 mode: All five passed.

## 5. Remaining Failed Tests

| Test File | Observed Failure | Status |
|---|---|---|
| test_clean_device_glyphs.py | Expected header HTML structure was not found | Failed |
| test_multiformat_import.py | 24-hour clock format is selected by default | Failed |
| test_public_deploy.py | Expected publicBetaNotice identifier was not found | Failed |


## 6. Detailed Test Cases — Sample Data Validation

| Test ID | Device | Input File | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| T01 | Beta Bionics iLet | beta_bionics_ilet_SAMPLE.csv | CSV successfully parsed | 16 rows read | PASS |
| T02 | Dexcom G6/G7 | dexcom_g6_g7_clarity_SAMPLE.csv | CSV successfully parsed | 865 rows read | PASS |
| T03 | Eversense 365 | eversense_365_SAMPLE.csv | CSV successfully parsed | 866 rows read | PASS |
| T04 | FreeStyle Libre | libreview_sensor_SAMPLE.csv | CSV successfully parsed | 290 rows read | PASS |
| T05 | Medtronic CareLink | medtronic_carelink_SAMPLE.csv | CSV successfully parsed | 22 rows read | PASS |
| T06 | Omnipod 5 | omnipod_5_SAMPLE.csv | CSV successfully parsed | 16 rows read | PASS |
| T07 | Tandem t:slim | tandem_tslim_tconnect_SAMPLE.csv | CSV successfully parsed | 16 rows read | PASS |
| T08 | YpsoPump | ypsopump_mylife_SAMPLE.csv | CSV successfully parsed | 16 rows read | PASS |

### Sample Validation Summary

- Total sample files: 8
- Successfully parsed: 8
- Failed: 0
- CSV readability success rate: 100%
- File encoding: UTF-8

Row counts include headers and metadata where present.

These checks verify CSV readability only. End-to-end
GLUCOLAB analysis using these individual sample files
has not yet been verified.


## 7. Known Limitations

- Windows default CP1252 encoding causes five test
  failures. Running Python in UTF-8 mode resolves them.

- The current header and logo structure differs from
  the expected structure in one automated test.

- The 24-hour time format is selected by default,
  which conflicts with an existing test expectation.

- The publicBetaNotice HTML identifier is missing.

- A Starlette dependency deprecation warning occurs
  during automated testing.

- All eight generated CSV samples are readable.

- Automated software testing does not establish
  clinical accuracy or medical safety.

- Current automated test results:
  129 passed, 3 failed, and 1 warning.

## 8. Conclusion

- Total tests executed: 132
- Successful tests: 129
- Failed tests: 3
- Current test success rate: 97.73%

<!-- Add your own assessment of the testing results. -->

## 9. Project Links

- [Main Repository](https://github.com/MahmoudWhite/GLUCO_LAB)
- [README](README.md)
- [AI Usage Documentation](AI_USE.md)
- [GitHub Issues](https://github.com/MahmoudWhite/GLUCO_LAB/issues)
- [Pull Requests](https://github.com/MahmoudWhite/GLUCO_LAB/pulls)
