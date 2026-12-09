# Validation results

The validation plan is section 12 of `spec.md`. This file records each run. Add a new row after every change, and paste the commit hash after you commit.

| Date | Commit | Command | Passed | Failed | Notes |
|---|---|---|---|---|---|
| 2026-12-08 | (add hash) | `xvfb-run -a python -m pytest` | 163 | 0 | First full run of the finished app (150 engine tests + 13 interface tests) |

## Run of 2026-12-08, by test file

| File | Tests | Covers |
|---|---|---|
| test_loads.py | 20 | E1 to E3, V1, V4 to V6, S1, S2, physical checks |
| test_airflow.py | 12 | V2, V3, V10, B3 |
| test_ducts.py | 18 | V7 to V9, B3, B8, segment CFM, rectangular options |
| test_checks.py | 14 | Duct check, maximum airflow, equipment check |
| test_code_baseline.py | 19 | C1, C2, B11, B12, comparison table, upsizing limits |
| test_validation.py | 48 | B1 to B8, B10, input parsing |
| test_project_io.py | 19 | B9, save and reload |
| test_gui.py | 13 | G1 to G13 (a real window under a virtual display) |

## Failures found and fixed while building

| What failed | Cause | Fix |
|---|---|---|
| A rectangular-duct test expected every option within 1 in. of the round size | The test was wrong: a 12 × 12 option is 13.1 in. equivalent, and options only need to be at least as large as the round duct | Replaced it with a test that each option is the narrowest width that is big enough |
| Opening a project or visiting a screen marked it "unsaved" (found while taking screenshots) | `CTkSwitch.select()` runs its command, and leaving the Duct screen counted as an edit | Added a loading guard, and mark a change only when a value really changed. Test G13 guards it. |
| Interface test G10 expected "greater than zero" in the result label | The test was wrong: the tonnage box itself rejects 0 with a red message and the check never runs | The test now checks the message under the box |

## Hand checks done outside pytest

- Course sheet totals: opening `File > Open course-sheet example` shows 25,781 Btu/h heating and 28,793 Btu/h cooling, the same as the Excel file (E3).
- Check mode, 400 CFM in an 8 in. round duct: friction 0.281 in. w.g./100 ft and velocity 1,146 fpm, worked out by hand from the equations. At the 0.08 friction limit the same duct carries about 207 CFM.
- Equipment, 3 tons at ΔT 20 °F and K 0.91: 36,000 Btu/h and 1,978 CFM, which is 125% of the 28,793 Btu/h load.

## Not verified

- The residential code U-factors and all city climate values are preliminary and unconfirmed (see `spec.md` section 9). The tests prove the app uses whatever values are in the tables correctly; they do not prove the table values are right.
- Commercial roof and wall code values are not entered, so no test can check a commercial code baseline against real code values.
- The app has been run and screenshotted on Linux only (a virtual display). It has not been run on Windows or macOS.
