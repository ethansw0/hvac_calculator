"""ducts.py - duct sizing by the equal-friction method.

Round duct (ASHRAE friction equation for galvanized steel):

    friction rate f (in. w.g. per 100 ft) = 0.109136 x CFM^1.9 / D^5.02      D in inches

so for a chosen friction rate the diameter is  D = (0.109136 x CFM^1.9 / f)^(1 / 5.02).
A rectangular duct a x b (inches) behaves like a round duct with the equivalent diameter

    De = 1.30 x (a x b)^0.625 / (a + b)^0.25
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

FRICTION_COEFF = 0.109136
FLOW_EXPONENT = 1.9
DIAMETER_EXPONENT = 5.02
MIN_NOMINAL_DIAMETER_IN = 4          # app rule: no round duct smaller than 4 in.


class DuctLayoutError(ValueError):
    """The segment table is not a valid tree (missing parent, loop, room served twice...)."""


# ---------------------------------------------------------------- single-duct formulas
def round_diameter(cfm: float, friction_rate: float) -> float:
    """Exact (unrounded) round-duct diameter in inches for `cfm` at `friction_rate` in. w.g./100 ft."""
    if friction_rate <= 0:
        raise ValueError("The friction rate must be greater than zero.")
    if cfm < 0:
        raise ValueError("Airflow cannot be negative.")
    if cfm == 0:
        return 0.0
    return (FRICTION_COEFF * cfm ** FLOW_EXPONENT / friction_rate) ** (1.0 / DIAMETER_EXPONENT)


def nominal_round(diameter_in: float) -> int:
    """Round UP to the next whole inch (rounding down would raise velocity and noise)."""
    if diameter_in <= 0:
        return 0
    # The tiny 1e-9 stops 14.000000000001 from jumping to 15 because of floating-point noise.
    return max(MIN_NOMINAL_DIAMETER_IN, math.ceil(diameter_in - 1e-9))


def round_area_ft2(diameter_in: float) -> float:
    """Cross-section area of a round duct in ft^2 (diameter given in inches)."""
    return math.pi / 4.0 * (diameter_in / 12.0) ** 2


def rect_area_ft2(width_in: float, height_in: float) -> float:
    """Cross-section area of a rectangular duct in ft^2."""
    return width_in * height_in / 144.0


def velocity_fpm(cfm: float, area_ft2: float) -> float:
    """Air velocity in feet per minute:  v = CFM / area."""
    if area_ft2 <= 0:
        raise ValueError("Duct area must be greater than zero.")
    return cfm / area_ft2


def friction_rate_round(cfm: float, diameter_in: float) -> float:
    """Friction rate (in. w.g. per 100 ft) of `cfm` flowing in a round duct of `diameter_in`."""
    if diameter_in <= 0:
        raise ValueError("Duct diameter must be greater than zero.")
    return FRICTION_COEFF * cfm ** FLOW_EXPONENT / diameter_in ** DIAMETER_EXPONENT


def rect_equivalent_diameter(width_in: float, height_in: float) -> float:
    """Round diameter (in.) that has the same friction as a width x height rectangular duct."""
    if width_in <= 0 or height_in <= 0:
        raise ValueError("Rectangular duct sides must be greater than zero.")
    return 1.30 * (width_in * height_in) ** 0.625 / (width_in + height_in) ** 0.25


@dataclass
class RectOption:
    """One rectangular duct that is at least as large (friction-wise) as the round duct."""
    width_in: int
    height_in: int
    equivalent_dia_in: float
    aspect_ratio: float


def rect_options(target_diameter_in: float, max_aspect_ratio: float, max_options: int = 6) -> list:
    """Rectangular sizes whose equivalent diameter is >= `target_diameter_in`.

    For each duct height we find the narrowest whole-inch width that is big enough, as long as
    the aspect ratio (width / height) stays within the limit. Returns the squarest options first.
    """
    options = []
    if target_diameter_in <= 0:
        return options
    for height in range(4, int(target_diameter_in) + 1, 2):
        for width in range(height, int(max_aspect_ratio * height) + 1):
            de = rect_equivalent_diameter(width, height)
            if de >= target_diameter_in - 1e-9:
                options.append(RectOption(width, height, de, width / height))
                break
    options.sort(key=lambda o: o.aspect_ratio)
    return options[:max_options]


# ---------------------------------------------------------------- the segment tree
def check_segments(segments: list, room_names: list) -> None:
    """Raise DuctLayoutError (naming the problem segment) unless the layout is a valid tree."""
    names = [s.name.strip() for s in segments]
    seen = set()
    served_by = {}                                  # room name -> first segment that serves it
    parent_of = {s.name.strip(): s.parent.strip() for s in segments}

    for seg in segments:
        name = seg.name.strip()
        if not name:
            raise DuctLayoutError("A duct segment has no name.")
        if name in seen:
            raise DuctLayoutError(f"Two segments are both named '{name}'. Segment names must be unique.")
        seen.add(name)
        if seg.length_ft < 0:
            raise DuctLayoutError(f"Segment '{name}': length cannot be negative.")
        parent = seg.parent.strip()
        if parent and parent not in names:
            raise DuctLayoutError(f"Segment '{name}': its parent '{parent}' does not exist.")
        for room in seg.rooms:
            if room not in room_names:
                raise DuctLayoutError(f"Segment '{name}': room '{room}' does not exist.")
            if room in served_by:
                raise DuctLayoutError(
                    f"Room '{room}' is served by both '{served_by[room]}' and '{name}'. "
                    "A room can be served by only one segment.")
            served_by[room] = name

    # Loop test: walk from each segment up toward the root; coming back to a visited segment is a loop.
    for start in parent_of:
        visited, current = set(), start
        while current:
            if current in visited:
                raise DuctLayoutError(f"Segment '{start}' is part of a loop (its parents lead back to '{current}').")
            visited.add(current)
            current = parent_of[current]


def segment_cfms(segments: list, room_cfms: dict) -> dict:
    """CFM carried by each segment = its own rooms + every segment downstream of it.

    `room_cfms` maps room name -> design CFM. Returns {segment name: CFM}.
    """
    children = {}
    for seg in segments:
        children.setdefault(seg.parent.strip(), []).append(seg.name.strip())
    by_name = {s.name.strip(): s for s in segments}
    totals = {}

    def total(name: str) -> float:
        if name not in totals:
            own = sum(room_cfms.get(r, 0.0) for r in by_name[name].rooms)
            totals[name] = own + sum(total(child) for child in children.get(name, []))
        return totals[name]

    for name in by_name:
        total(name)
    return totals


@dataclass
class SegmentResult:
    """Sizing result for one duct segment."""
    name: str
    parent: str
    cfm: float
    length_ft: float
    calc_diameter_in: float = 0.0
    nominal_diameter_in: int = 0
    velocity_fpm: float = 0.0
    friction_rate: float = 0.0           # actual, at the nominal diameter (in. w.g. per 100 ft)
    friction_loss: float = 0.0           # in. w.g. over the segment length
    velocity_ok: bool = True
    rect: list = field(default_factory=list)


def size_segments(segments: list, room_cfms: dict, friction_rate: float,
                  max_velocity_fpm: float, max_aspect_ratio: float) -> list:
    """Size every segment. Returns a list of SegmentResult in the same order as `segments`."""
    check_segments(segments, list(room_cfms.keys()))
    cfms = segment_cfms(segments, room_cfms)
    results = []
    for seg in segments:
        name = seg.name.strip()
        cfm = cfms[name]
        result = SegmentResult(name=name, parent=seg.parent.strip(), cfm=cfm, length_ft=seg.length_ft)
        if cfm > 0:
            result.calc_diameter_in = round_diameter(cfm, friction_rate)
            result.nominal_diameter_in = nominal_round(result.calc_diameter_in)
            result.velocity_fpm = velocity_fpm(cfm, round_area_ft2(result.nominal_diameter_in))
            result.friction_rate = friction_rate_round(cfm, result.nominal_diameter_in)
            result.friction_loss = result.friction_rate * seg.length_ft / 100.0
            result.velocity_ok = result.velocity_fpm <= max_velocity_fpm
            result.rect = rect_options(result.nominal_diameter_in, max_aspect_ratio)
        results.append(result)
    return results
