"""validation.py - checks user input before any calculation runs.

Two jobs:
  1. parse_number()      turn what a person typed into a number, or explain why we can't (B1, B2)
  2. validate_project()  look over a whole Project and return a list of Issues (B1-B8, B10)
An Issue is either an "error" (the calculation must not run) or a "warning" (it can run, but
the user should look twice).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional

from .ducts import DuctLayoutError, check_segments
from .models import OA_MODES

# A plain decimal number: 12, 12.5, .5, 1e5. No units, no underscores, no "nan"/"inf".
_NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")
# A number written with thousands separators: 1,000 or 12,345.67
_THOUSANDS = re.compile(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?")

HUGE_AREA_FT2 = 1_000_000.0       # above this we warn "unrealistic"
TINY_VALUE = 0.01                 # a positive value below this is probably a typo


@dataclass
class Parsed:
    """Result of parse_number: exactly one of `value` / `error` is meaningful."""
    value: Optional[float] = None
    error: Optional[str] = None
    note: Optional[str] = None     # a friendly message when we "cleaned" the input


def parse_number(text, label: str = "This field", *, allow_blank: bool = False,
                 minimum: Optional[float] = None, maximum: Optional[float] = None,
                 positive: bool = False) -> Parsed:
    """Convert typed text to a float.

    allow_blank  an empty box is fine and gives value=None (for optional fields)
    positive     the number must be greater than zero (areas, heights, dT...)
    minimum/maximum  inclusive limits
    """
    s = str(text).strip()
    if s == "":
        if allow_blank:
            return Parsed()
        return Parsed(error=f"{label}: enter a number (use 0 if there is none).")

    note = None
    if _THOUSANDS.fullmatch(s):                  # "1,000" -> 1000, and say so
        s = s.replace(",", "")
        note = "Commas removed."
    if not _NUMBER.fullmatch(s):                 # "12 ft", "abc", "1_000", "nan" all end up here
        return Parsed(error=f"{label}: '{str(text).strip()}' is not a number. Type digits only, without units.")
    value = float(s)
    if not math.isfinite(value):                 # "1e999" parses to infinity
        return Parsed(error=f"{label}: that number is too large.")
    if positive and value <= 0:
        return Parsed(error=f"{label}: must be greater than zero.")
    if minimum is not None and value < minimum:
        return Parsed(error=f"{label}: must be at least {minimum:g}.")
    if maximum is not None and value > maximum:
        return Parsed(error=f"{label}: must be no more than {maximum:g}.")
    return Parsed(value=value, note=note)


@dataclass
class Issue:
    level: str        # "error" or "warning"
    where: str        # e.g. "Room 'Executive'" or "Project"
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper()} - {self.where}: {self.message}"


class ValidationError(Exception):
    """Raised by ensure_valid(); carries the list of Issues."""
    def __init__(self, issues):
        self.issues = issues
        super().__init__("; ".join(i.message for i in issues if i.level == "error"))


def has_errors(issues) -> bool:
    return any(i.level == "error" for i in issues)


def validate_project(project, vent_rates: Optional[dict] = None) -> list:
    """Return every Issue found in the project (empty list = all clear)."""
    issues: list = []

    def err(where, msg): issues.append(Issue("error", where, msg))
    def warn(where, msg): issues.append(Issue("warning", where, msg))

    # ---- project-wide settings ----
    p = "Project"
    if not (0 <= project.elevation_ft <= 15000):                       # B6
        err(p, f"Elevation {project.elevation_ft:g} ft is outside 0 to 15,000 ft.")
    if project.indoor_heat_f - project.outdoor_heat_f <= 0:            # B4
        warn(p, "The indoor heating temperature is not above the outdoor design temperature, so the heating load is zero.")
    if project.outdoor_cool_f - project.indoor_cool_f <= 0:
        warn(p, "The outdoor cooling temperature is not above the indoor setpoint, so the cooling load is zero.")
    if project.supply_dt_heat <= 0 or project.supply_dt_cool <= 0:     # B3
        err(p, "The supply-air temperature differences must be greater than zero.")
    if project.friction_rate <= 0:                                     # B3
        err(p, "The duct friction rate must be greater than zero.")
    if project.max_velocity_fpm <= 0:
        err(p, "The maximum duct velocity must be greater than zero.")
    if project.max_aspect_ratio < 1:
        err(p, "The maximum aspect ratio must be at least 1.")
    if project.k_override is not None and project.k_override <= 0:
        err(p, "The air factor K override must be greater than zero.")
    if not (0 <= project.shade_coefficient <= 1):
        err(p, "The default shade coefficient must be between 0 and 1.")
    if any(v < 0 for v in project.solar_factors.values()) or project.people_btuh < 0:
        err(p, "Solar factors and people heat cannot be negative.")
    if project.safety_margin_pct < 0 or project.comfort_margin_pct < 0:   # B12
        err(p, "Margins cannot be negative.")

    # ---- rooms ----
    if not project.rooms:                                              # B10
        err(p, "There are no rooms yet. Add at least one room on the Rooms screen.")
    names = [r.name.strip() for r in project.rooms]
    for r in project.rooms:
        w = f"Room '{r.name}'"
        if not r.name.strip():
            err("Rooms", "A room has no name.")
        if names.count(r.name.strip()) > 1:
            err(w, "Another room has the same name. Room names must be unique.")
        if r.floor_area <= 0:                                          # B1
            err(w, "Floor area must be greater than zero.")
        if r.ceiling_height <= 0:
            err(w, "Ceiling height must be greater than zero.")
        elif not (6 <= r.ceiling_height <= 40):                        # B6
            warn(w, f"Ceiling height {r.ceiling_height:g} ft is unusual (expected 6 to 40 ft). Check the units.")

        nonneg = {"occupants": r.occupants, "roof area": r.roof_area, "wall area": r.wall_area,
                  "window area": r.window_area, "door area": r.door_area,
                  "north window": r.north_window, "south window": r.south_window,
                  "east window": r.east_window, "west window": r.west_window,
                  "lighting watts": r.lights_w, "equipment watts": r.equip_w, "outdoor air": r.oa_value}
        for label, value in nonneg.items():                            # B1
            if value < 0:
                err(w, f"{label.capitalize()} cannot be negative.")
        for label, value in (("Roof U", r.roof_u), ("Wall U", r.wall_u),
                             ("Window U", r.window_u), ("Door U", r.door_u)):   # B5
            if value < 0:
                err(w, f"{label}-value cannot be negative.")
            elif value > 5:
                warn(w, f"{label}-value {value:g} is higher than 5 Btu/h-ft2-F. Check the number.")
        if r.shade is not None and not (0 <= r.shade <= 1):            # B5
            err(w, "The shade coefficient must be between 0 and 1.")
        if r.window_area > r.wall_area:
            warn(w, "Window area is larger than wall area. Check the numbers (wall area is usually the larger).")
        oriented = r.north_window + r.south_window + r.east_window + r.west_window
        if oriented > r.window_area + 1e-9:
            warn(w, "North + south + east + west window area is more than the total window area.")
        if r.oa_mode not in OA_MODES:
            err(w, f"Unknown outdoor-air mode '{r.oa_mode}'.")
        if r.oa_mode == "code" and vent_rates is not None and r.space_type not in vent_rates:
            err(w, f"Space type '{r.space_type}' is not in the ventilation table for this building type.")

        # B7: values that are almost certainly typos
        for label, value in (("floor area", r.floor_area), ("roof area", r.roof_area),
                             ("wall area", r.wall_area), ("window area", r.window_area)):
            if value > HUGE_AREA_FT2:
                warn(w, f"The {label} of {value:,.0f} ft2 is unrealistically large.")
            elif 0 < value < TINY_VALUE:
                warn(w, f"The {label} of {value:g} ft2 is unrealistically small.")
        if r.oa_mode == "cfm" and r.oa_value > 1_000_000:
            warn(w, f"Outdoor air of {r.oa_value:,.0f} CFM is unrealistically large.")
        elif r.oa_mode == "cfm" and 0 < r.oa_value < TINY_VALUE:
            warn(w, f"Outdoor air of {r.oa_value:g} CFM is unrealistically small.")

    # ---- duct layout (B8) ----
    if project.segments:
        try:
            check_segments(project.segments, names)
        except DuctLayoutError as e:
            err("Duct layout", str(e))
    return issues


def ensure_valid(project, vent_rates=None) -> list:
    """Raise ValidationError if there are errors; otherwise return the warnings."""
    issues = validate_project(project, vent_rates)
    if has_errors(issues):
        raise ValidationError(issues)
    return issues
