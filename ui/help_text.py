"""help_text.py - the text shown in Help > Formulas and assumptions. Kept in one place so the README can match it."""

HELP_TEXT = """\
HVAC LOAD AND DUCT SIZING CALCULATOR
A peak design estimate for learning and early design. It is NOT a certified ACCA Manual J calculation.
It is sensible-heat only (no moisture), uses steady-state peak conditions, and has no thermal mass.

---------------------------------------------------------------
WHAT IS CALCULATED
---------------------------------------------------------------
Conduction (roof, walls, windows, doors)     Q = U x A x dT            [Btu/h]
Solar gain through windows                   Q = window area x solar factor x shade coefficient
People                                       Q = occupants x 300 Btu/h (editable)
Lights and equipment                         Q = watts x 3.413 Btu/h per watt
Outdoor air (HEATING ONLY)                   Q = K x CFM x heating dT

Heating load = conduction + outdoor air.
Cooling load = conduction + solar + people + lights + equipment.   Cooling does NOT include outdoor air.

dT for heating = indoor heating temp - outdoor design temp.   dT for cooling = outdoor design temp - indoor temp.

---------------------------------------------------------------
AIR FACTOR K AND ELEVATION
---------------------------------------------------------------
K = 1.08 x CF, where CF = (1 - 6.8754e-6 x elevation in ft) ^ 5.2559.
Thinner air at altitude carries less heat per CFM, so K drops as elevation rises.
At 4,551 ft (Provo) K = 0.914, within 0.5% of the 0.91 on the course sheet.
You can type your own K on the Setup screen to override it.
Changing the elevation at any time recalculates everything.

---------------------------------------------------------------
AIRFLOW AND DUCTS
---------------------------------------------------------------
Airflow  CFM = load / (K x supply dT).   Design CFM = the larger of the heating and cooling CFM.
Segment airflow = the rooms it serves directly + every segment downstream of it.
Equal-friction round duct:  f = 0.109136 x CFM^1.9 / D^5.02   (f in in. w.g. per 100 ft, D in inches).
The calculated diameter is rounded UP to a whole inch (minimum 4 in.).
Rectangular equivalent diameter:  De = 1.30 x (a x b)^0.625 / (a + b)^0.25.

---------------------------------------------------------------
CODE BASELINE AND UPSIZING
---------------------------------------------------------------
Code baseline: every envelope U-value is replaced by the code maximum for the climate zone and building type,
and outdoor air is set to the code minimum. Solar, people, lights and equipment are left alone.
If a needed code value is blank in the table the app stops and says which one. It never guesses.
Recommended capacity = governing load x (1 + comfort margin).
Residential margins are checked against ACCA Manual S limits (percent of the calculated load).
Commercial warns above 20%; that figure is an app default, not a code limit.

---------------------------------------------------------------
CHECK MODE
---------------------------------------------------------------
Duct check: PASS if velocity and friction are within the limits, WARNING if the worse of the two is up to 20% over,
FAIL beyond that.   Maximum airflow solves the friction equation for CFM.
Equipment check: rated tons are treated as sensible capacity (the app ignores moisture), CFM = capacity / (K x dT).

---------------------------------------------------------------
THINGS TO KNOW
---------------------------------------------------------------
* City climate data and the code table are PRELIMINARY starting values. Confirm them against the adopted code
  and the ASHRAE or Manual J design data for your site. Edit them in the Library menu.
* Doors use the window U-factor limit of the zone (an app assumption).
* Wall, roof and window U-values are what YOU enter. Example assemblies in the drop-downs are not code values.
* Files are saved as .hvac.json so you can open them again with File > Open.
"""
