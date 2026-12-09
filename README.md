# HVAC Load and Duct Sizing Calculator

A desktop app that estimates the peak heating and cooling load of a small building, turns the loads into airflow, and sizes the ducts. It also works backward: it shows what the load would be if the building were built exactly to minimum code, recommends equipment capacity with a comfort margin, and checks a duct or piece of equipment you already have.

Built for BYU CCE 270 (computational methods for construction), Final Project.

> **The results are a peak design estimate for learning and early design. They are not a certified ACCA Manual J calculation.** The app ignores moisture (latent) load, thermal mass, and duct fittings.

## Who it is for

Junior mechanical designers, construction estimators, facilities engineers, and students. You need to know the building's dimensions and the basics of tons and CFM. You do not need to know exact U-values or solar factors, because the app supplies editable defaults.

## Screenshots

**Results:** totals, a room table, where the load comes from, and the step-by-step math for the selected room.
![Results screen](docs/01-results.png)

**Rooms:** a bad number turns red with a plain-English message, and the old value is kept.
![Rooms screen with a validation error](docs/02-rooms-validation-error.png)

**Duct sizing:** a duct tree (trunk and branches) sized with the equal-friction method.
![Duct sizing screen](docs/03-duct-sizing.png)

**Code and sizing:** the minimum-code load, the comparison with your envelope, and the recommended capacity.
![Code baseline screen](docs/04-code-baseline.png)

**Check mode:** test an existing duct or piece of equipment.
![Check mode screen](docs/05-check-mode.png)

## How to run it

You need Python 3.10 or newer with Tkinter (tested on Python 3.12).

```
git clone https://github.com/ethansw0/hvac_calculator.git
cd hvac_calculator
python -m pip install -r requirements.txt
python app.py
```

- **Windows and macOS (python.org installer):** Tkinter is included.
- **Linux:** `sudo apt install python3-tk` first.
- **macOS with Homebrew Python:** `brew install python-tk`.

Packages: `customtkinter` (the interface), `matplotlib` (the chart), `pytest` (tests only).

To run the tests: `python -m pytest`. On a Linux machine with no screen, use `xvfb-run -a python -m pytest`. The interface tests open a real window briefly and skip themselves if no display is available.

## How to use it

Try the sample first: **File > Open course-sheet example**. It loads the two rooms from the course Excel calculator. The status bar at the bottom should read 25,781 Btu/h heating and 28,793 Btu/h cooling, the same as the spreadsheet.

Then build your own:

1. **Setup.** Choose Residential or Commercial, pick a Utah city (or type your own numbers), and check the elevation. Elevation matters: thinner air at altitude carries less heat per CFM. You can change it at any time and everything recalculates.
2. **Rooms.** Click **+ Add** and fill in the room: areas, U-values (type them, or pick an example assembly), window areas by direction, lights, equipment, people, and outdoor air. The panel at the bottom shows the room's load as you type.
3. **Results.** See the totals, the room table, and the chart. Click a room to see every formula filled in with its numbers. Cooling never includes outdoor air; outdoor air is added to the heating load only.
4. **Duct sizing.** Press **Auto layout** for a trunk with one branch per room, then edit the lengths and which rooms each segment serves. The schedule shows CFM, round size, velocity, friction loss, and rectangular options.
5. **Code and sizing.** See your envelope against the code, the load of a minimum-code building, and the recommended equipment capacity. Turn off "I know the real envelope" when the envelope is not designed yet; the minimum-code load then governs.
6. **Check mode.** Enter a duct size and airflow (pass, warning, or fail), find the most air a duct can carry, or check a rated tonnage against the calculated load.

Save with **File > Save** (files end in `.hvac.json`). **File > Export** writes a CSV or a text report. **Library** edits the data tables (cities, assemblies, ventilation rates, solar factors, code values, sizing limits). **Help > Formulas and assumptions** lists every formula.

## Things to know before you trust a number

- **City climate data is approximate.** Verify design temperatures and elevation against ASHRAE or Manual J tables.
- **Code values are preliminary.** The residential values come from the Utah-amended 2024 IECC as shown on UpCodes, and one other source lists different (2021) values. The commercial roof and wall values are **not entered** because the source could not be read; a commercial code baseline says so instead of guessing. Fill them in under **Library > Code values**, and confirm every value against the adopted code before relying on it.
- Doors use the window U-factor limit of the zone. The example assemblies in the drop-downs are not code values.
- Utah's adopted code page shows the 2024 codes as "Superseded 1/1/2027", so recheck the edition in January 2027.

## Project layout

```
app.py             starts the app
spec.md            the final spec, including the validation plan
validation_results.md   what was run and what passed
hvac/              the calculations (never imports ui/)
ui/                the CustomTkinter screens
data/              editable JSON tables
examples/          the course-sheet sample project
tests/             pytest tests (E, V, S, C, B and G cases from spec.md)
prompt-logs/       the prompt log
docs/              screenshots
```

## Validation

163 automated tests cover the course-sheet numbers, hand-calculated cases, physical checks, tests that try to break the app, and the interface. See `spec.md` section 12 for the plan and `validation_results.md` for the results and the failures that were found and fixed.

## Contribution report

This was a solo project, which the instructor approved.

| Member | Contribution |
|---|---|
| Ethan Woolley | Chose the problem and wrote every requirement and decision: HVAC load and duct sizing; CustomTkinter; a Residential/Commercial toggle; elevation editable at any time; the course Excel calculator as the method and as the source of verification numbers; solar defaults from its Totals sheet; no outdoor air in the cooling load; the "minimum building code" baseline and comfort upsizing; Utah's adopted ICC codes as the code source. Reviewed the spec and removed the interface-checks section. Supplied the Excel file. |
| AI coding agent (Claude) | Wrote the spec, the code, the tests, and the documentation from Ethan's decisions, and kept the prompt log. |

## Outside resources and data sources

- Course file: Simple Heat Load Calculator (Excel), BYU CCE 270. Used for the method and to verify numbers (tests E1 to E3).
- [Utah Code 15A-2-103](https://le.utah.gov/xcode/Title15A/Chapter2/C15A-2-S103_2026050620260701.html): the construction codes Utah has adopted.
- [DOE Building Energy Codes Program, Utah](https://www.energycodes.gov/status/states/utah): energy code status.
- [UpCodes: Utah 2024 IECC, residential energy efficiency](https://up.codes/viewer/utah/iecc-2024/chapter/RE_4/re-residential-energy-efficiency): residential maximum U-factors.
- [Utah Clean Energy Hub U-factor sheet](https://hub.utahcleanenergy.org/wp-content/uploads/2025/10/UPD_Maximum-Assembly-U-Factors-and-Fenestration-Window-Requirements-for-Utah-Climate-Zones-.pdf): the conflicting 2021 values.
- [Applied Building Technology Group, 2024 IECC-C envelope slides](https://www.appliedbuildingtech.com/system/files/2024_iecc-c_envelope_crandellculp.pdf): commercial window values.
- International Mechanical Code 2024, Table 403.3.1.1, as shown by UpCodes (Utah IMC 2024): ventilation rates.
- [ENERGY STAR National HVAC Design Supplement to Std. 310, Rev 14](https://www.energystar.gov/sites/default/files/2025-04/National%20HVAC%20Design%20Supplement%20to%20Std.%20310_Rev%2014.pdf): ACCA Manual S sizing limits.
- [An Introduction to ACCA Manual S](https://www.contractingbusiness.com/archive/article/20864339/an-introduction-to-acca-manual-s): sizing examples (test C2).
- Python packages: [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter), [matplotlib](https://matplotlib.org/), [pytest](https://pytest.org/).
