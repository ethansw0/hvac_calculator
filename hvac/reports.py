"""reports.py - turns results into text: the step-by-step room explanation, a CSV, and a text report.

Every number carries its unit. The explanation re-states each formula with the actual numbers so
a user (or a grader) can check any line by hand.
"""

from __future__ import annotations

import csv
from datetime import date

from .units import BTUH_PER_TON, BTUH_PER_WATT


def explain_room(room, project, result) -> str:
    """Multi-line, step-by-step calculation for one room."""
    dt_h, dt_c, k = project.dt_heat, project.dt_cool, project.k
    shade = room.shade if room.shade is not None else project.shade_coefficient
    sf = project.solar_factors
    L = []
    L.append(f"ROOM: {room.name}   ({project.building_type}, elevation {project.elevation_ft:,.0f} ft)")
    L.append(f"Air factor K = {k:.4f} Btu/h per CFM per F   |   heating dT = {dt_h:g} F, cooling dT = {dt_c:g} F")
    L.append("")
    L.append("HEATING  (conduction + outdoor air)")
    for label, u, a in (("Roof", room.roof_u, room.roof_area), ("Walls", room.wall_u, room.wall_area),
                        ("Windows", room.window_u, room.window_area), ("Doors", room.door_u, room.door_area)):
        L.append(f"  {label:<12} U {u:g} x {a:,.1f} ft2 x {dt_h:g} F = {result.heating[label]:>10,.1f} Btu/h")
    L.append(f"  {'Outdoor air':<12} K {k:.3f} x {result.oa_cfm:,.1f} CFM x {dt_h:g} F = {result.heating['Outdoor air']:>10,.1f} Btu/h")
    L.append(f"  HEATING TOTAL = {result.heating_total:,.1f} Btu/h")
    L.append(f"  Heating airflow = {result.heating_total:,.1f} / (K {k:.3f} x {project.supply_dt_heat:g} F) = {result.heating_cfm:,.1f} CFM")
    L.append("")
    L.append("COOLING  (conduction + sun + people + lights + equipment; no outdoor air)")
    for label, u, a in (("Roof", room.roof_u, room.roof_area), ("Walls", room.wall_u, room.wall_area),
                        ("Windows", room.window_u, room.window_area), ("Doors", room.door_u, room.door_area)):
        L.append(f"  {label:<12} U {u:g} x {a:,.1f} ft2 x {dt_c:g} F = {result.cooling[label]:>10,.1f} Btu/h")
    L.append(f"  {'Solar':<12} N {room.north_window:g} x {sf['N']:g}, S {room.south_window:g} x {sf['S']:g}, "
             f"E {room.east_window:g} x {sf['E']:g}, W {room.west_window:g} x {sf['W']:g}  (ft2 x Btu/h-ft2) x shade {shade:g}"
             f" = {result.cooling['Solar']:>10,.1f} Btu/h")
    L.append(f"  {'People':<12} {room.occupants:g} x {project.people_btuh:g} Btu/h = {result.cooling['People']:>10,.1f} Btu/h")
    L.append(f"  {'Lights':<12} {room.lights_w:g} W x {BTUH_PER_WATT} = {result.cooling['Lights']:>10,.1f} Btu/h")
    L.append(f"  {'Equipment':<12} {room.equip_w:g} W x {BTUH_PER_WATT} = {result.cooling['Equipment']:>10,.1f} Btu/h")
    L.append(f"  COOLING TOTAL = {result.cooling_total:,.1f} Btu/h = {result.cooling_total / BTUH_PER_TON:.2f} tons")
    L.append(f"  Cooling airflow = {result.cooling_total:,.1f} / (K {k:.3f} x {project.supply_dt_cool:g} F) = {result.cooling_cfm:,.1f} CFM")
    L.append("")
    L.append(f"DESIGN AIRFLOW = larger of heating and cooling = {result.design_cfm:,.1f} CFM")
    return "\n".join(L)


def room_table(building) -> list:
    """Rows of (room, heating Btu/h, cooling Btu/h, cooling tons, design CFM), plus a TOTAL row."""
    rows = [(r.name, r.heating_total, r.cooling_total, r.cooling_tons, r.design_cfm) for r in building.rooms]
    rows.append(("BUILDING TOTAL", building.heating_with_margin, building.cooling_with_margin,
                 building.cooling_tons, building.design_cfm))
    return rows


def export_csv(project, building, path: str) -> None:
    """Write the room table and the component breakdown to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Project", project.name, "Building type", project.building_type,
                    "Elevation (ft)", project.elevation_ft, "Safety margin (%)", project.safety_margin_pct])
        w.writerow([])
        w.writerow(["Room", "Heating (Btu/h)", "Cooling (Btu/h)", "Cooling (tons)", "Design airflow (CFM)"])
        for row in room_table(building):
            w.writerow([row[0], f"{row[1]:.1f}", f"{row[2]:.1f}", f"{row[3]:.3f}", f"{row[4]:.1f}"])
        w.writerow([])
        w.writerow(["Component", "Heating (Btu/h)", "Cooling (Btu/h)"])
        for name in sorted(set(building.heating_components) | set(building.cooling_components)):
            w.writerow([name, f"{building.heating_components.get(name, 0.0):.1f}",
                        f"{building.cooling_components.get(name, 0.0):.1f}"])


def text_report(project, building, duct_results=None, baseline=None, recommendation=None, issues=None) -> str:
    """A plain-text summary of everything that has been calculated."""
    L = [f"HVAC LOAD AND DUCT SIZING REPORT - {project.name}",
         f"Date: {date.today().isoformat()}   Building type: {project.building_type}   "
         f"City: {project.city}   Elevation: {project.elevation_ft:,.0f} ft   Climate zone: {project.climate_zone}",
         "Peak design estimate for learning and early design. Not a certified Manual J calculation.", ""]
    L.append(f"{'Room':<24}{'Heating Btu/h':>15}{'Cooling Btu/h':>15}{'Cooling tons':>14}{'Design CFM':>12}")
    for name, h, c, t, q in room_table(building):
        L.append(f"{name:<24}{h:>15,.0f}{c:>15,.0f}{t:>14.2f}{q:>12,.0f}")
    if building.safety_margin_pct:
        L.append(f"(Building totals include a {building.safety_margin_pct:g}% safety margin.)")
    if duct_results:
        L += ["", "DUCT SCHEDULE",
              f"{'Segment':<16}{'CFM':>9}{'Calc dia (in)':>15}{'Nominal (in)':>14}{'Velocity fpm':>14}{'Loss in.w.g.':>14}"]
        for s in duct_results:
            L.append(f"{s.name:<16}{s.cfm:>9,.0f}{s.calc_diameter_in:>15.1f}{s.nominal_diameter_in:>14}"
                     f"{s.velocity_fpm:>14,.0f}{s.friction_loss:>14.3f}")
    if baseline is not None:
        L += ["", "CODE BASELINE (building built exactly to minimum code)",
              f"  Heating {baseline.heating_total:,.0f} Btu/h   Cooling {baseline.cooling_total:,.0f} Btu/h "
              f"({baseline.cooling_total / BTUH_PER_TON:.2f} tons)"]
    if recommendation is not None:
        L += ["", f"RECOMMENDED CAPACITY (margin {recommendation.margin_pct:g}%)",
              f"  Heating {recommendation.target_heating_btuh:,.0f} Btu/h   "
              f"Cooling {recommendation.target_cooling_btuh:,.0f} Btu/h ({recommendation.target_cooling_tons:.2f} tons)"]
        L += [f"  Warning: {w}" for w in recommendation.warnings]
    if issues:
        L += ["", "INPUT WARNINGS"] + [f"  {i}" for i in issues]
    return "\n".join(L)


def export_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
