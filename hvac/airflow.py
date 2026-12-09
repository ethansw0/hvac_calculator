"""airflow.py - air density (elevation) correction and the sensible-heat airflow equation.

The core relationship used throughout the app is

    Q (Btu/h) = K x CFM x dT (deg F)

where K = 1.08 x CF is the "air factor". At sea level CF = 1 and K = 1.08.
Salt Lake City / Provo sit near 4,200-4,550 ft, where thinner air carries less heat per
cubic foot, so K is about 0.91 (the number the course Excel sheet hardcodes).
"""

from .units import SEA_LEVEL_AIR_FACTOR


def altitude_correction(elevation_ft: float) -> float:
    """Return the air-density correction factor CF for an elevation in feet.

    Formula (ASHRAE standard atmosphere):  CF = (1 - 6.8754e-6 x elevation) ^ 5.2559
    CF = 1.0 at sea level and falls as you go up (about 0.86 at 4,200 ft).
    """
    base = 1.0 - 6.8754e-6 * elevation_ft
    if base <= 0:
        # Past roughly 145,000 ft the formula breaks down; validation stops us long before.
        raise ValueError("Elevation is outside the range of the air-density formula.")
    return base ** 5.2559


def air_factor(elevation_ft: float, override=None) -> float:
    """Return K, the sensible-heat air factor (Btu/h per CFM per deg F).

    If the user typed an override (for example 0.91 to match the course sheet) it wins;
    otherwise K = 1.08 x CF for the project's elevation.
    """
    if override is not None:
        if override <= 0:
            raise ValueError("The air factor K must be greater than zero.")
        return float(override)
    return SEA_LEVEL_AIR_FACTOR * altitude_correction(elevation_ft)


def sensible_air_load(cfm: float, delta_t: float, k: float) -> float:
    """Heat (Btu/h) carried by `cfm` of air with a temperature difference `delta_t` (deg F)."""
    return k * cfm * delta_t


def cfm_from_load(load_btuh: float, delta_t: float, k: float) -> float:
    """Airflow (CFM) needed to carry `load_btuh` with a supply-air difference `delta_t`.

    Raises ValueError instead of dividing by zero when dT or K is not positive
    (validation test B3).
    """
    if delta_t <= 0:
        raise ValueError("The supply-air temperature difference must be greater than zero.")
    if k <= 0:
        raise ValueError("The air factor K must be greater than zero.")
    return load_btuh / (k * delta_t)
