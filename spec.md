# HVAC Load and Duct Sizing Calculator: spec.md (final)

- **Course:** BYU CCE 270, Final Project, Part 2
- **Author:** Ethan Woolley (solo project, approved by the instructor)
- **Last updated:** 2026-12-08
- **Problem approved by:** ⚠️ **[NOT YET APPROVED: add TA or instructor name and date]**
- **Status:** built; 163 automated tests pass (see `validation_results.md`)

## 1. Purpose

Estimate the peak heating and cooling loads of a small residential or commercial building, convert those loads to airflow, and size the ducts. Run backward, the app also:

- shows the load of the same building if it were built exactly to minimum building code, and recommends equipment capacity with a comfort margin
- checks an existing duct or piece of equipment against a known airflow or capacity

Results are a **peak design estimate** for learning and early design. They are not a certified ACCA Manual J calculation.

## 2. Users

Junior mechanical designers, construction estimators, facilities engineers, and students. They know building dimensions and the basics of tons and CFM. They may not know exact U-values or solar factors, so the app supplies editable defaults.

## 3. Decisions

| Topic | Decision |
|---|---|
| Interface | Python desktop app with CustomTkinter, started with `python app.py` |
| Building type | Residential/Commercial toggle; sets ventilation table, code table, sizing limits, wall types, and the default maximum duct velocity (900 fpm residential, 1,500 fpm commercial) |
| Elevation | Editable at any time; every keystroke recalculates everything |
| Method | Sensible loads only, following the course Excel calculator ("Simple Heat Load Calculator") |
| Solar defaults | Totals-sheet table: N 35, S 150, E 40, W 200 Btu/h·ft²; shade coefficient 0.7. Editable. |
| Outdoor air | Heating load only. Cooling load excludes outdoor air (matches the course sheet). |
| Code baseline | The load of the building built exactly to the minimum building code |
| Code sources | ICC codes as adopted by Utah: 2024 IECC and 2024 IMC (Utah Code 15A-2-103, effective 7/1/2026; the page shows "Superseded 1/1/2027", so recheck it in January) |
| Excel file | Used only to verify numbers; its quirks are not copied into the app |
| Team | Solo project |

## 4. Inputs

**Project setup**
- Project name; building type (Residential or Commercial)
- City from a Utah list (fills the boxes below) or Custom
- **Elevation (ft)**, climate zone (1 to 8), indoor and outdoor design temperatures for heating and cooling (°F)
- Air factor K override (blank = computed from elevation); supply-air ΔT for heating (default 40 °F) and cooling (default 20 °F); safety margin on building totals (%)
- Solar factors N/S/E/W (Btu/h·ft²), default shade coefficient, heat per person (Btu/h)

**Each room** (no fixed limit)
- Name, space type, floor area (ft²), ceiling height (ft), occupants
- Roof, wall, window, and door area (ft²) with U-values (Btu/h·ft²·°F); an assembly drop-down fills a U-value from the library
- Wall construction (residential: wood, mass; commercial: mass, metal building, steel framed, wood framed)
- North, south, east, and west window area (ft²); optional room shade coefficient
- Lighting (W) and equipment (W)
- Outdoor air for heating: fixed CFM, CFM per person, ACH, or code minimum from the IMC table

**Duct and sizing settings**
- Friction rate (default 0.08 in. w.g. per 100 ft), maximum velocity, maximum aspect ratio (default 4)
- Duct layout as a table of segments: name, parent segment, rooms served, length (ft)
- Comfort margin (%), equipment type (air conditioner, heat pump, furnace), compressor (single, two, variable)
- Envelope known or unknown (unknown means the code-minimum envelope governs)

## 5. Calculations

All formulas use US customary units and live in `hvac/`, where they can be tested without the interface.

1. **Air factor.** K = 1.08 × CF, CF = (1 − 6.8754×10⁻⁶ × elevation)^5.2559. CF ≈ 0.857 at 4,200 ft; K ≈ 0.914 at Provo's 4,551 ft, within 0.5% of the course sheet's 0.91. The user may override K.
2. **Conduction.** Q = U × A × ΔT for roof, walls, windows, doors, with the heating or cooling ΔT (never below zero).
3. **Window solar (cooling only).** Q = window area × solar factor × shade coefficient, for each orientation.
4. **Internal gains (cooling only).** Lights and equipment: watts × 3.413 Btu/h. People: 300 Btu/h each (editable).
5. **Outdoor air (heating only).** CFM from the chosen method (code: V = Rp × people + Ra × floor area, or minimum ACH and CFM per person for dwellings). Load = K × CFM × heating ΔT.
6. **Totals.** Heating = conduction + outdoor air. Cooling = conduction + solar + people + lights + equipment. Tons = Btu/h ÷ 12,000. Building totals add the rooms, then apply the safety margin (default 0%) to the totals only.
7. **Airflow.** CFM = load ÷ (K × supply ΔT). A room's design CFM is the larger of its heating and cooling CFM.
8. **Duct sizing (equal friction).**
   - Round diameter D = (0.109136 × CFM^1.9 ÷ f)^(1/5.02) in., rounded up to a whole inch, minimum 4 in.
   - Velocity = CFM ÷ area at the rounded size; actual friction rate and friction loss (rate × length ÷ 100) are reported at that size
   - Segment CFM = its own rooms + every downstream segment
   - Rectangular equivalent diameter De = 1.30 × (a × b)^0.625 ÷ (a + b)^0.25; options are the narrowest whole-inch width for each even height up to the round size, within the aspect limit
9. **Check mode.**
   - Duct check: velocity and friction at the entered size. PASS if both are within their limits, WARNING if the worse is up to 20% over, FAIL beyond
   - Maximum airflow: CFM = (f × D^5.02 ÷ 0.109136)^(1/1.9) at the friction limit
   - Equipment check: rated tons are treated as sensible capacity (latent load is ignored); CFM = capacity ÷ (K × supply ΔT). Compared with the calculated cooling load: under 90% undersized, 90 to 115% well matched, over 115% oversized
10. **Code baseline and upsizing.**
    - Baseline: copy the project, replace each envelope U-value with the code maximum for the climate zone and building type, set outdoor air to the code minimum; solar, shade, and internal gains are unchanged. A comparison table flags each assembly as better than, equal to, or worse than code.
    - If a needed code value is `null`, the app stops and names it. It never guesses.
    - Recommended capacity = governing load × (100 + margin) ÷ 100. Governing load is the as-designed load, or the code baseline when the envelope is unknown.
    - Residential limits (ACCA Manual S, via ENERGY STAR Std. 310 Rev 14), as percent of calculated load: cooling single-speed 90 to 115% recommended, 130% allowed; two-speed 90 to 120%, 140%; variable-speed 90 to 130%, 160%; furnace 100 to 140%. Commercial: 10% margin default, warning above 20% (app defaults, not code limits). All editable in `data/sizing_limits.json`.

## 6. Outputs

- Summary cards (heating Btu/h, cooling Btu/h, tons, design CFM) and a room table with a building total row
- Component bar chart (roof, walls, windows, doors, solar, people, lights, equipment, outdoor air; heating and cooling)
- Step-by-step calculation for any selected room, with every formula filled in with numbers
- Duct schedule: CFM, calculated and nominal diameter, velocity, friction rate, friction loss, rectangular options
- Code baseline comparison, loads table, recommended capacity, Manual S window, warnings
- Check mode results with pass, warning, or fail
- Input warnings; save and open project (`.hvac.json`); export CSV and text report
- Every number is labeled with its unit

## 7. Screens

A sidebar switches between six screens. A status bar always shows the totals, building type, elevation, K, and file name. You cannot leave a screen while a box is red.

1. **Setup:** building type toggle, city, elevation, design conditions, supply ΔT, K, solar defaults. Typing recalculates everything immediately.
2. **Rooms:** room list (add, duplicate, delete) and an editor. Red messages appear under bad boxes on Enter, on leaving a box, or on changing rooms. A live panel shows the room's load.
3. **Results:** cards, room table, chart, and the calculation steps for the clicked room.
4. **Duct sizing:** limits, segment list and editor (rooms are ticked on, a room belongs to one segment), "Auto layout" (trunk plus one branch per room), duct schedule, and rectangular options for the selected segment.
5. **Code and sizing:** envelope-known switch, comfort margin, equipment and compressor, loads table, comparison table, preliminary-values notice.
6. **Check mode:** duct check, maximum airflow, equipment check.

Menus: **File** (New residential/commercial, Open, Open course-sheet example, Save, Save as, Export CSV, Export text report, Quit), **Library** (edit each data table as JSON; invalid JSON is refused), **Help** (formulas and assumptions, About).

## 8. Platform and structure

Python desktop app using CustomTkinter, matplotlib for the chart, pytest for tests. `hvac/` never imports `ui/`.

```
hvac_calculator/
  app.py  AGENTS.md  README.md  spec.md  validation_results.md  requirements.txt  pytest.ini
  prompt-logs/  docs/  examples/course_sheet_example.hvac.json
  hvac/   units airflow ventilation models loads ducts checks library code_baseline
          validation project_io reports
  ui/     main_window widgets dialogs help_text
          screen_setup screen_rooms screen_results screen_duct screen_code screen_check
  data/   climate_utah assemblies ventilation_rates solar_factors code_minimums sizing_limits  (.json)
  tests/  conftest test_loads test_airflow test_ducts test_checks test_code_baseline
          test_validation test_project_io test_gui
```

## 9. Known limits and out of scope

Known limits of the data (not bugs; they are listed so nobody trusts the app more than it deserves):
- **City climate data is approximate** (rounded elevations and design temperatures). Verify against ASHRAE or Manual J tables.
- **Code values are preliminary.** Residential zones 3, 5, 6, 7 come from the UpCodes copy of the Utah-amended 2024 IECC, which conflicts with the 2021 values on one Utah Clean Energy page. **Commercial roof and wall U-factors are `null`**, because the ICC and UpCodes commercial tables could not be read. Commercial window values are entered for zones 5 to 7 only. A commercial code baseline therefore reports "code value not entered" until they are filled in under Library > Code values.
- Doors use the fenestration U-factor (app assumption).
- Example assemblies in the drop-downs are not code values.

Out of scope: certified Manual J, D, or S compliance; hourly or time-dependent loads; latent (moisture) load and cooling outdoor air; fitting losses and fan static pressure; duct leakage; ground-coupled floor loss; multi-zone diversity and manufacturer data; altitude correction of duct friction; metric units, web version, CAD import.

## 10. Changes from the Part 1 spec

| Part 1 | As built |
|---|---|
| Code values filled from the adopted code | Residential entered and flagged preliminary; commercial opaque values left `null` (source not readable) |
| Check mode "pass or warning" | Pass, warning (up to 20% over), fail |
| Duct size "rounded up" | Rounded up to a whole inch, minimum 4 in. |
| Library menu "edit assemblies and tables" | Edits any of six JSON tables in a text window; invalid JSON is refused and the file is left untouched |
| Duct layout table only | Table plus an Auto layout button |
| Validation A to C | Added D: 13 interface tests (G1 to G13) |
| Tests set every input explicitly | True for E1 to E3 and all calculation tests; S1 and S2 deliberately use the library defaults, because they test the defaults |

## 11. Design review

The draft spec was reviewed before any code was written. Findings and decisions:

| Finding | Change | Status |
|---|---|---|
| Scope is large for one week | Build in order: one room, many rooms, ducts, check mode, code baseline | Accepted |
| Sea-level air factors overstate Utah loads by about 14% | Elevation input, editable at any time | Accepted |
| "Reverse" was vague | Defined as three checks plus code baseline and upsizing | Accepted |
| Code values change by edition and Utah amendments | Store edition and source with every value; verify against the adopted text | Accepted |
| Oversizing hurts comfort | Warn when the margin exceeds Manual S limits | Accepted |
| A peak steady-state method can be mistaken for Manual J | Label results as peak design estimates; list assumptions in Help | Accepted |
| A drawn duct network is a large build | Segment table with a parent column | Accepted |
| Tests could reuse the code's own formulas | Expected values come from the course sheet or hand calculation | Accepted |

**Review run on:** 2026-12-03 (prompt log entry 19:33).

## 12. Validation plan

Tests are pytest functions in `tests/`. Rerun them after every change and record each run in `validation_results.md`. Expected values were worked out from the course Excel file or by hand, not from the code's output. Unless stated, K = 1.08 (elevation 0). Run all tests with `xvfb-run -a python -m pytest` on Linux, or `python -m pytest` on Windows and Mac (the interface tests skip themselves when there is no display).

### A. Known-answer tests

| ID | Test | Input | Expected | Tolerance | Test file |
|---|---|---|---|---|---|
| E1 | Course sheet, Room 1 Executive | K = 0.91 | Heating 10,357.2 Btu/h; cooling 13,313.76 Btu/h; CFM 284.5 heating, 731.5 cooling | 0.1% | test_loads |
| E2 | Course sheet, Room 2 Open Office | K = 0.91 | Heating 15,423.8 Btu/h; cooling 15,478.78 Btu/h; CFM 423.7 heating, 850.5 cooling | 0.1% | test_loads |
| E3 | Building total, E1 + E2 | K = 0.91 | Heating 25,781 Btu/h; cooling 28,792.54 Btu/h | 0.1% | test_loads |
| V1 | Wall conduction | U 0.05, 100 ft², ΔT 70 °F | 350 Btu/h | 0.1% | test_loads |
| V2 | Sensible air load | 1,000 CFM, ΔT 20 °F | 21,600 Btu/h = 1.8 tons | 0.1% | test_airflow |
| V3 | Airflow from load | 36,000 Btu/h, ΔT 20 °F | 1,666.7 CFM | 0.1% | test_airflow |
| V4 | Outdoor air by ACH (heating) | 10,000 ft³, 0.5 ACH, ΔT 30 °F | 83.3 CFM; 2,700 Btu/h | 0.1% | test_loads |
| V5 | Code ventilation (office) | 10 people, 1,000 ft², Rp 5, Ra 0.06 | 110 CFM | exact | test_loads |
| V6 | Lighting | 1,000 W | 3,413 Btu/h | 0.1% | test_loads |
| V7 | Round duct | 1,000 CFM, 0.10 in. w.g. per 100 ft | 13.9 in. | ±0.2 in. | test_ducts |
| V8 | Velocity | 1,000 CFM in a 14 in. round duct | about 936 fpm | 1% | test_ducts |
| V9 | Equivalent diameter | 20 × 10 in. rectangular | 15.2 in. | ±0.1 in. | test_ducts |
| V10 | Altitude | 4,200 ft; Provo 4,551 ft | CF about 0.86; K about 0.91 (within 0.5% of 0.91) | ±0.01 | test_airflow |
| S1 | Default solar, south | 100 ft² south window, defaults | 100 × 150 × 0.7 = 10,500 Btu/h | exact | test_loads |
| S2 | Default solar, west | 50 ft² west window, defaults | 50 × 200 × 0.7 = 7,000 Btu/h | exact | test_loads |
| C1 | Code baseline conduction | Wall 100 ft², design U 0.05, example code U 0.08 (a made-up value, not real code), ΔT 70 °F | As-designed 350 Btu/h; baseline 560 Btu/h | exact | test_code_baseline |
| C2 | Upsizing (Manual S examples) | 30,000 Btu/h at 115%; 56,000 Btu/h furnace at 140% | 34,500 Btu/h; 78,400 Btu/h | exact | test_code_baseline |

**E1 inputs:** roof 300 ft² (U 0.05); wall 456 ft² (U 0.07); windows 132 ft² (U 0.6); doors 0 ft²; north window 44 ft² and west window 88 ft² with solar factors 35 and 100 Btu/h·ft² and shade coefficient 0.6; 2 lights at 100 W; 3 people at 300 Btu/h; one 400 W load; outdoor air 24 CFM (heating only); ΔT 70 °F heating and 33 °F cooling; supply ΔT 40 °F heating and 20 °F cooling.

**E2 inputs:** roof 650 ft²; wall 408 ft²; windows 132 ft²; north window 132 ft²; 3 lights at 100 W; 11 people; 11 loads at 100 W; outdoor air 88 CFM; U-values, factors, and ΔT as in E1.

`File > Open course-sheet example` loads these two rooms with the E1 settings; the status bar must read 25,781 Btu/h heating and 28,793 Btu/h cooling.

### B. Physical checks (all in `tests/`)

- Zero ΔT gives zero conduction; doubling area or U doubles conduction
- Adding people, lights, or equipment never lowers cooling load; lowering U never raises heating load
- Cooling load does not change when outdoor air CFM changes
- A larger duct at the same CFM has lower velocity and friction; a downstream segment never carries more than its parent
- Load to CFM and back returns the original; rooms sum to the building total; the margin applies to totals only
- With every U-value at the code value, the as-designed load equals the code baseline; better U-values give a lower as-designed load; the baseline never changes the original project
- Switching Residential/Commercial changes ventilation, code tables, and limits only, never conduction
- A saved project reloads with identical results

### C. Tests that try to break it

| ID | Attack | Expected | Test file |
|---|---|---|---|
| B1 | Blank, zero, or negative areas, heights, CFM, or people | Error beside the field; no calculation | test_validation |
| B2 | Text, symbols, or units in a number field (12 ft, 1,000) | Rejected or cleaned with a message; no crash | test_validation |
| B3 | Supply ΔT = 0 or friction rate = 0 | Error; no division by zero | test_validation, test_airflow, test_ducts |
| B4 | Equal or reversed temperatures | Zero load and a warning; never a negative load | test_validation |
| B5 | Window area above wall area; shade above 1; negative or huge U | Warning or rejection | test_validation |
| B6 | Elevation negative or above 15,000 ft; ceiling height outside 6 to 40 ft | Rejected or warned | test_validation |
| B7 | Enormous or tiny values | No crash; unrealistic-value warning | test_validation |
| B8 | Duct tree with a missing parent, a loop, or a room served twice | Error naming the segment | test_validation, test_ducts |
| B9 | Empty, corrupt, binary, or hand-edited project file | Friendly error; current project kept | test_project_io |
| B10 | Calculate with no rooms | Helpful message | test_validation |
| B11 | Switch Residential/Commercial after entering data | Inputs kept; tables swap; user told | test_code_baseline |
| B12 | Negative margin, margin above limits, a zone or value missing from the code table | Warning or error naming it; no silent default | test_code_baseline |

### D. Interface tests (a real window in a virtual display)

| ID | Test | Expected |
|---|---|---|
| G1 | Add a room and fill it in | Loads appear; status bar updates |
| G2 | Change elevation from 0 to 9,000 ft | Heating load drops; K changes |
| G3 | Type "abc" in a number box | Red message; old value kept |
| G4 | Try to leave a screen with a red box | Blocked |
| G5 | Rename a room that a duct segment serves | Duct layout follows the new name |
| G6 | Switch building type | Numbers kept; wall type valid for the new type |
| G7 | Save, then open | Identical project; not marked unsaved |
| G8 | Open a corrupt file | Error box; current project kept |
| G9 | Export CSV and text report | Files written; report has totals and duct schedule |
| G10 | Check mode: 3,000 CFM in an 8 in. duct; 0 tons | FAIL; red message under the box |
| G11 | Commercial code baseline with missing values | Message naming the missing values; recommendation still works |
| G12 | Library editor: invalid JSON, then valid JSON | Refused and file untouched; then saved |
| G13 | Visit every screen | Project is not marked unsaved |

## 13. Team workflow

Ethan Woolley owns every feature and wrote every section of this spec. Solo projects are allowed.

| Milestone | Files | Done when |
|---|---|---|
| 1. Spec, review, validation plan | spec.md, AGENTS.md | Committed |
| 2. One-room loads, airflow, round duct | hvac/loads, airflow, ducts | E1, V1 to V9 pass |
| 3. Many rooms, duct table, screens, save and load | ui/, hvac/validation, project_io | E2, E3, S1, S2, B1 to B10 pass |
| 4. Check mode, code baseline, upsizing | checks, code_baseline, data/ | V10, C1, C2, B11, B12 pass |
| 5. Polish, README, final validation run | README.md, validation_results.md | All tests pass |

Working agreements: pull at the start of each session and push after every passing change; commit in small pieces with specific messages; keep `prompt-logs/<github-username>.md` current.

## 14. AGENTS.md rules

See `AGENTS.md` in the repository root: the project rules plus the required Prompt Logging block.

## 15. Sources

- Utah Code 15A-2-103, adopted construction codes: https://le.utah.gov/xcode/Title15A/Chapter2/C15A-2-S103_2026050620260701.html
- Utah energy code status (DOE): https://www.energycodes.gov/status/states/utah
- ENERGY STAR HVAC sizing limits (ACCA Manual S): https://www.energystar.gov/sites/default/files/2025-04/National%20HVAC%20Design%20Supplement%20to%20Std.%20310_Rev%2014.pdf
- Intro to ACCA Manual S (sizing examples): https://www.contractingbusiness.com/archive/article/20864339/an-introduction-to-acca-manual-s
- Residential envelope U-factors, Utah 2024 IECC R402.1.2, via UpCodes: https://up.codes/viewer/utah/iecc-2024/chapter/RE_4/re-residential-energy-efficiency
- Conflicting 2021 values (Utah Clean Energy Hub): https://hub.utahcleanenergy.org/wp-content/uploads/2025/10/UPD_Maximum-Assembly-U-Factors-and-Fenestration-Window-Requirements-for-Utah-Climate-Zones-.pdf
- Commercial fenestration values (Applied Building Technology Group, 2024 IECC-C envelope slides): https://www.appliedbuildingtech.com/system/files/2024_iecc-c_envelope_crandellculp.pdf
- IMC 2024 Table 403.3.1.1 (ventilation rates), as shown by UpCodes (Utah IMC 2024), retrieved 2026-12-08
- Course file: Simple Heat Load Calculator (Excel), used for validation only
