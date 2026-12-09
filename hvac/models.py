"""models.py - the data containers for a project: Room, DuctSegment and Project.

These are plain dataclasses (just named boxes of values). They hold the numbers the user
typed in; the math lives in loads.py, ducts.py and friends. Each class can turn itself into
a dictionary (for saving to JSON) and back (for loading).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, fields
from typing import Optional

from . import airflow

BUILDING_TYPES = ("Residential", "Commercial")
OA_MODES = ("cfm", "per_person", "ach", "code")
EQUIPMENT_TYPES = ("Air conditioner", "Heat pump", "Furnace (heating only)")
COMPRESSOR_TYPES = ("single", "two", "variable")

# Wall construction types the code table is organised by.
WALL_TYPES = {
    "Residential": ("wood", "mass"),
    "Commercial": ("mass", "metal_building", "steel_framed", "wood_framed"),
}
# When the user flips Residential <-> Commercial, map a wall type to its closest sibling.
_WALL_TYPE_MAP = {
    ("Residential", "wood_framed"): "wood",
    ("Residential", "steel_framed"): "wood",
    ("Residential", "metal_building"): "wood",
    ("Commercial", "wood"): "wood_framed",
}


def normalize_wall_type(wall_type: str, building_type: str) -> str:
    """Return a wall type that exists for `building_type` (keeps it if already valid)."""
    if wall_type in WALL_TYPES[building_type]:
        return wall_type
    return _WALL_TYPE_MAP.get((building_type, wall_type), WALL_TYPES[building_type][0])


def _is_number(value) -> bool:
    """True for a real, finite int/float (bool is excluded on purpose)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _clean(cls, data: dict, label: str) -> dict:
    """Keep only the keys `cls` knows, and make sure each value has the right type.

    This is what stops a hand-edited project file ("elevation_ft": "high") from crashing the
    app later (validation test B9). Raises ValueError with a readable message.
    """
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be an object, not {type(data).__name__}.")
    defaults = cls()
    out = {}
    for f in fields(cls):
        if f.name not in data:
            continue
        value, default = data[f.name], getattr(defaults, f.name)
        if isinstance(default, bool):
            ok = isinstance(value, bool)
        elif isinstance(default, (int, float)):
            ok = _is_number(value)
        elif isinstance(default, str):
            ok = isinstance(value, str)
        elif default is None:                      # Optional[float] fields
            ok = value is None or _is_number(value)
        else:
            ok = True                              # lists and dicts are checked by the caller
        if not ok:
            raise ValueError(f"{label}: the value of '{f.name}' has the wrong type.")
        out[f.name] = value
    return out


@dataclass
class Room:
    """One room (thermal zone). All areas in ft^2, U-values in Btu/h-ft^2-F, power in watts."""
    name: str = "Room"
    floor_area: float = 0.0            # ft^2
    ceiling_height: float = 9.0        # ft
    space_type: str = "Office space"   # key into the ventilation table
    occupants: float = 0.0             # people

    roof_area: float = 0.0
    roof_u: float = 0.0
    wall_area: float = 0.0
    wall_u: float = 0.0
    wall_type: str = "wood"            # which row of the code table applies to this wall
    window_area: float = 0.0           # TOTAL window area (used for conduction)
    window_u: float = 0.0
    door_area: float = 0.0
    door_u: float = 0.0

    # Window area by compass direction (used only for solar gain). Together these should not
    # exceed window_area; the course sheet treats them as parts of the total.
    north_window: float = 0.0
    south_window: float = 0.0
    east_window: float = 0.0
    west_window: float = 0.0
    shade: Optional[float] = None      # shade coefficient; None -> use the project default

    lights_w: float = 0.0              # total lighting power, watts
    equip_w: float = 0.0               # total equipment power, watts

    oa_mode: str = "cfm"               # one of OA_MODES
    oa_value: float = 0.0              # CFM, CFM/person or ACH depending on oa_mode

    @property
    def volume(self) -> float:
        """Room volume in ft^3."""
        return self.floor_area * self.ceiling_height

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Room":
        return cls(**_clean(cls, data, "Room"))


@dataclass
class DuctSegment:
    """One section of duct. `parent` is the segment upstream of it ('' for the first one)."""
    name: str = "Segment"
    parent: str = ""
    rooms: list = field(default_factory=list)   # names of rooms this segment serves directly
    length_ft: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DuctSegment":
        clean = _clean(cls, data, "Duct segment")
        rooms = data.get("rooms", [])
        if not isinstance(rooms, list) or not all(isinstance(r, str) for r in rooms):
            raise ValueError("Duct segment: 'rooms' must be a list of room names.")
        clean["rooms"] = rooms
        return cls(**clean)


@dataclass
class Project:
    """Everything the user has entered: site, design conditions, rooms, ducts and sizing choices."""
    name: str = "Untitled project"
    building_type: str = "Residential"
    city: str = "Custom"
    elevation_ft: float = 0.0
    climate_zone: str = "5"

    # Design temperatures, deg F. dT for heating = indoor - outdoor; for cooling = outdoor - indoor.
    indoor_heat_f: float = 70.0
    outdoor_heat_f: float = 0.0
    indoor_cool_f: float = 75.0
    outdoor_cool_f: float = 95.0

    k_override: Optional[float] = None       # air factor override (None -> computed from elevation)
    supply_dt_heat: float = 40.0             # supply-air temperature difference, heating, deg F
    supply_dt_cool: float = 20.0             # supply-air temperature difference, cooling, deg F

    solar_factors: dict = field(default_factory=lambda: {"N": 35.0, "S": 150.0, "E": 40.0, "W": 200.0})
    shade_coefficient: float = 0.7
    people_btuh: float = 300.0               # sensible heat per person, Btu/h
    safety_margin_pct: float = 0.0           # added to building totals only

    friction_rate: float = 0.08              # in. w.g. per 100 ft
    max_velocity_fpm: float = 900.0
    max_aspect_ratio: float = 4.0

    envelope_known: bool = True              # False -> code-minimum envelope is the governing load
    comfort_margin_pct: float = 10.0
    equipment_type: str = "Air conditioner"
    compressor: str = "single"

    rooms: list = field(default_factory=list)
    segments: list = field(default_factory=list)

    # ---- derived values -------------------------------------------------------------
    @property
    def dt_heat(self) -> float:
        """Heating design dT in deg F, never below zero (a negative dT would give a negative load)."""
        return max(0.0, self.indoor_heat_f - self.outdoor_heat_f)

    @property
    def dt_cool(self) -> float:
        """Cooling design dT in deg F, never below zero."""
        return max(0.0, self.outdoor_cool_f - self.indoor_cool_f)

    @property
    def k(self) -> float:
        """The air factor K for this project's elevation (or the user's override)."""
        return airflow.air_factor(self.elevation_ft, self.k_override)

    # ---- save / load ----------------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        clean = _clean(cls, data, "Project")
        solar = data.get("solar_factors", {"N": 35.0, "S": 150.0, "E": 40.0, "W": 200.0})
        if not isinstance(solar, dict) or not all(_is_number(v) for v in solar.values()):
            raise ValueError("Project: 'solar_factors' must map directions to numbers.")
        rooms, segs = data.get("rooms", []), data.get("segments", [])
        if not isinstance(rooms, list) or not isinstance(segs, list):
            raise ValueError("Project: 'rooms' and 'segments' must be lists.")
        project = cls(**clean)
        project.solar_factors = {d: float(solar.get(d, 0.0)) for d in ("N", "S", "E", "W")}
        project.rooms = [Room.from_dict(r) for r in rooms]
        project.segments = [DuctSegment.from_dict(s) for s in segs]
        return project

    def room_names(self) -> list:
        return [r.name for r in self.rooms]
