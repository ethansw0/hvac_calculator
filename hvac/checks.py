"""checks.py - the "reverse" tools: start from a duct or a piece of equipment and see what it can do.

  check_duct      CFM + duct size  -> velocity, friction rate, pass / warning / fail
  max_airflow     duct size + friction limit -> the largest CFM it can carry
  check_equipment tons + supply dT -> CFM it delivers and the sensible load it can serve
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import ducts
from .units import tons_to_btuh


def _equivalent_diameter_and_area(shape: str, dims: tuple):
    """Return (equivalent round diameter in., true cross-section area ft^2) for a round or rect duct."""
    if shape == "round":
        (d,) = dims
        if d <= 0:
            raise ValueError("Duct diameter must be greater than zero.")
        return d, ducts.round_area_ft2(d)
    if shape == "rect":
        a, b = dims
        return ducts.rect_equivalent_diameter(a, b), ducts.rect_area_ft2(a, b)
    raise ValueError(f"Unknown duct shape '{shape}'. Use 'round' or 'rect'.")


@dataclass
class DuctCheck:
    velocity_fpm: float
    friction_rate: float                 # in. w.g. per 100 ft
    equivalent_dia_in: float
    status: str                          # "pass", "warning" or "fail"
    messages: list = field(default_factory=list)


def check_duct(cfm: float, shape: str, dims: tuple, friction_limit: float, velocity_limit: float) -> DuctCheck:
    """Is this duct big enough for `cfm`?

    pass     both velocity and friction are within the limits
    warning  the worse of the two is up to 20% over its limit
    fail     more than 20% over
    """
    if cfm < 0:
        raise ValueError("Airflow cannot be negative.")
    if friction_limit <= 0 or velocity_limit <= 0:
        raise ValueError("The friction and velocity limits must be greater than zero.")
    de, area = _equivalent_diameter_and_area(shape, dims)
    v = ducts.velocity_fpm(cfm, area)
    f = ducts.friction_rate_round(cfm, de)
    worst = max(v / velocity_limit, f / friction_limit)

    messages = []
    if v > velocity_limit:
        messages.append(f"Velocity {v:,.0f} fpm is above the {velocity_limit:,.0f} fpm limit (noise risk).")
    if f > friction_limit:
        messages.append(f"Friction {f:.3f} in. w.g./100 ft is above the {friction_limit:.3f} limit.")
    status = "pass" if worst <= 1.0 else ("warning" if worst <= 1.2 else "fail")
    if status == "pass":
        messages.append("Within both limits.")
    return DuctCheck(v, f, de, status, messages)


@dataclass
class MaxAirflow:
    cfm: float
    velocity_fpm: float


def max_airflow(shape: str, dims: tuple, friction_limit: float) -> MaxAirflow:
    """Largest CFM the duct can carry without exceeding `friction_limit` (in. w.g. per 100 ft).

    Solves the friction equation for CFM:  CFM = (f x D^5.02 / 0.109136)^(1/1.9)
    """
    if friction_limit <= 0:
        raise ValueError("The friction limit must be greater than zero.")
    de, area = _equivalent_diameter_and_area(shape, dims)
    cfm = (friction_limit * de ** ducts.DIAMETER_EXPONENT / ducts.FRICTION_COEFF) ** (1.0 / ducts.FLOW_EXPONENT)
    return MaxAirflow(cfm, ducts.velocity_fpm(cfm, area))


@dataclass
class EquipmentCheck:
    capacity_btuh: float
    cfm: float
    load_percent: object = None          # capacity as % of the calculated load (None if no load given)
    message: str = ""


def check_equipment(tons: float, supply_dt: float, k: float, calc_load_btuh=None) -> EquipmentCheck:
    """What airflow and sensible load can this equipment handle?

    Simplification (documented in the spec): the rated tonnage is treated as sensible capacity,
    because this app ignores latent (moisture) load. CFM = capacity / (K x supply dT).
    """
    if tons <= 0:
        raise ValueError("Equipment capacity must be greater than zero.")
    if supply_dt <= 0 or k <= 0:
        raise ValueError("Supply dT and K must be greater than zero.")
    capacity = tons_to_btuh(tons)
    cfm = capacity / (k * supply_dt)
    if not calc_load_btuh or calc_load_btuh <= 0:
        return EquipmentCheck(capacity, cfm, None, "No calculated load to compare against.")
    pct = capacity / calc_load_btuh * 100.0
    if pct < 90:
        msg = f"Capacity is {pct:.0f}% of the calculated load: undersized."
    elif pct <= 115:
        msg = f"Capacity is {pct:.0f}% of the calculated load: well matched."
    else:
        msg = f"Capacity is {pct:.0f}% of the calculated load: oversized (short cycling, humidity risk)."
    return EquipmentCheck(capacity, cfm, pct, msg)
