"""code_baseline.py - "what if this building were built exactly to minimum code?" and equipment upsizing.

Code baseline:
  Copy the project, then for every room replace each envelope U-value with the code maximum
  for the project's climate zone and building type, and set outdoor air to the code minimum.
  Solar factors, shade, people, lights and equipment are NOT changed. Recalculating gives the
  load of a minimum-code building. If a needed code value is missing (null) we stop with an
  error instead of guessing (test B12).

Upsizing:
  Recommended capacity = governing load x (1 + comfort margin).
  The governing load is the as-designed load, or the code-baseline load if the envelope is unknown.
  Residential margins are checked against ACCA Manual S limits (percent of the calculated load).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from .loads import BuildingResult, calculate_building
from .models import Project
from .units import btuh_to_tons


class CodeValueMissing(ValueError):
    """The code table has no usable value for something the baseline needs."""


# ---------------------------------------------------------------- code values
def code_values(table: dict, building_type: str, zone: str) -> dict:
    """The code row for one climate zone, or CodeValueMissing if the type/zone is not in the table."""
    section = table.get(building_type)
    if not section:
        raise CodeValueMissing(f"The code table has no section for {building_type} buildings.")
    row = section.get("zones", {}).get(str(zone))
    if not row:
        known = ", ".join(sorted(section.get("zones", {}))) or "none"
        raise CodeValueMissing(
            f"Climate zone {zone} is not in the {building_type} code table (zones entered: {known}). "
            "Add it in Library > Code values; the app will not guess.")
    return row


def _code_u(row: dict, kind: str, wall_type: str):
    """Code U-factor for one assembly kind (roof, wall, window, door), or None if not entered."""
    if kind == "roof":
        return row.get("roof_u")
    if kind == "wall":
        return row.get("walls", {}).get(wall_type)
    if kind in ("window", "door"):               # doors use the fenestration value (app assumption)
        return row.get("window_u")
    raise ValueError(kind)


# (kind, area attribute, U attribute, label) for every envelope assembly in a Room
ASSEMBLIES = (
    ("roof", "roof_area", "roof_u", "Roof"),
    ("wall", "wall_area", "wall_u", "Walls"),
    ("window", "window_area", "window_u", "Windows"),
    ("door", "door_area", "door_u", "Doors"),
)


def baseline_project(project: Project, table: dict) -> Project:
    """Return a copy of `project` whose envelope and outdoor air are exactly minimum code."""
    row = code_values(table, project.building_type, project.climate_zone)
    clone = copy.deepcopy(project)
    missing = []
    for room in clone.rooms:
        for kind, area_attr, u_attr, label in ASSEMBLIES:
            if getattr(room, area_attr) <= 0:
                continue                           # nothing built here, so no code value is needed
            value = _code_u(row, kind, room.wall_type)
            if value is None:
                what = f"{label.lower()} ({room.wall_type})" if kind == "wall" else label.lower()
                missing.append(f"{what}, zone {project.climate_zone}, {project.building_type}")
            else:
                setattr(room, u_attr, float(value))
        room.oa_mode = "code"                      # ventilation at the code minimum
    if missing:
        unique = sorted(set(missing))
        raise CodeValueMissing(
            "These code values are not entered in the code table: " + "; ".join(unique) +
            ". Enter them from the adopted code in Library > Code values.")
    return clone


def code_baseline_loads(project: Project, table: dict, vent_rates: dict) -> BuildingResult:
    """Loads of the minimum-code version of the building."""
    return calculate_building(baseline_project(project, table), vent_rates)


# ---------------------------------------------------------------- comparison table
@dataclass
class ComparisonRow:
    room: str
    assembly: str
    area_ft2: float
    design_u: float
    code_u: object            # float or None
    status: str               # "meets code", "better than code", "WORSE than code", "no code value"


def compare_assemblies(project: Project, table: dict) -> list:
    """Each assembly's as-designed U-value next to the code value, flagging any that are worse."""
    row = code_values(table, project.building_type, project.climate_zone)
    rows = []
    for room in project.rooms:
        for kind, area_attr, u_attr, label in ASSEMBLIES:
            area = getattr(room, area_attr)
            if area <= 0:
                continue
            design_u = getattr(room, u_attr)
            code_u = _code_u(row, kind, room.wall_type)
            if code_u is None:
                status = "no code value"
            elif design_u > code_u + 1e-9:
                status = "WORSE than code"
            elif abs(design_u - code_u) <= 1e-9:
                status = "meets code"
            else:
                status = "better than code"
            rows.append(ComparisonRow(room.name, label, area, design_u, code_u, status))
    return rows


# ---------------------------------------------------------------- upsizing
def apply_margin(load_btuh: float, margin_pct: float) -> float:
    """load x (1 + margin%). Written as load x (100 + margin) / 100 so 30,000 at 15% is exactly 34,500."""
    return load_btuh * (100.0 + margin_pct) / 100.0


@dataclass
class CapacityRecommendation:
    governing_heating_btuh: float
    governing_cooling_btuh: float
    margin_pct: float
    target_heating_btuh: float
    target_cooling_btuh: float
    target_cooling_tons: float
    cooling_window_btuh: object = None      # (minimum, recommended max, allowed max) or None
    heating_window_btuh: object = None
    warnings: list = field(default_factory=list)


def _window(load: float, limits: dict) -> tuple:
    return (load * limits["min"] / 100.0, load * limits["recommended_max"] / 100.0,
            load * limits["allowed_max"] / 100.0)


def recommend_capacity(heating_btuh: float, cooling_btuh: float, margin_pct: float,
                       building_type: str, equipment_type: str, compressor: str,
                       limits: dict) -> CapacityRecommendation:
    """Apply the comfort margin and check it against the sizing limits.

    Raises ValueError for a negative margin (validation test B12). Warnings, not errors, are
    used for a margin above the recommended or allowed maximum.
    """
    if margin_pct < 0:
        raise ValueError("The comfort margin cannot be negative. Use 0 for no extra capacity.")
    rec = CapacityRecommendation(
        governing_heating_btuh=heating_btuh, governing_cooling_btuh=cooling_btuh,
        margin_pct=margin_pct,
        target_heating_btuh=apply_margin(heating_btuh, margin_pct),
        target_cooling_btuh=apply_margin(cooling_btuh, margin_pct),
        target_cooling_tons=btuh_to_tons(apply_margin(cooling_btuh, margin_pct)),
    )
    furnace = equipment_type.startswith("Furnace")

    if building_type == "Commercial":
        warn_above = limits["Commercial"]["warn_above_pct"]
        if margin_pct > warn_above:
            rec.warnings.append(
                f"A {margin_pct:g}% margin is above the {warn_above:g}% app default for commercial buildings. "
                "Oversizing causes short cycling and poor humidity control. (App default, not a code limit.)")
        return rec

    # Residential: compare the margin with ACCA Manual S limits (percent of the calculated load).
    res = limits["Residential"]
    target_pct = 100.0 + margin_pct
    if furnace:
        lim = res["heating_furnace"]
        rec.heating_window_btuh = _window(heating_btuh, lim)
        label = "Furnace heating"
    else:
        lim = res["cooling"][compressor]
        rec.cooling_window_btuh = _window(cooling_btuh, lim)
        label = f"{compressor.capitalize()}-speed cooling"
    if target_pct > lim["allowed_max"]:
        rec.warnings.append(f"{label}: {target_pct:g}% of the load is above the Manual S allowed maximum "
                            f"of {lim['allowed_max']:g}%. Reduce the margin.")
    elif target_pct > lim["recommended_max"]:
        rec.warnings.append(f"{label}: {target_pct:g}% of the load is above the recommended maximum of "
                            f"{lim['recommended_max']:g}% (allowed up to {lim['allowed_max']:g}%). "
                            "Oversizing causes short cycling and poor humidity control.")
    return rec


def governing_loads(project: Project, table: dict, vent_rates: dict, as_designed: BuildingResult):
    """(heating, cooling, label): as-designed if the envelope is known, otherwise the code baseline."""
    if project.envelope_known:
        return as_designed.heating_with_margin, as_designed.cooling_with_margin, "as-designed"
    base = code_baseline_loads(project, table, vent_rates)
    factor = 1.0 + project.safety_margin_pct / 100.0
    return base.heating_total * factor, base.cooling_total * factor, "code baseline"
