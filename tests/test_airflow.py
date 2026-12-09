"""Airflow equations and the altitude correction: V2, V3, V10 plus B3 (no division by zero)."""

import pytest

from hvac.airflow import air_factor, altitude_correction, cfm_from_load, sensible_air_load
from hvac.units import btuh_to_tons


def test_V2_sensible_air_load():
    load = sensible_air_load(1000, 20, 1.08)
    assert load == pytest.approx(21600.0, rel=1e-3)
    assert btuh_to_tons(load) == pytest.approx(1.8, rel=1e-3)


def test_V3_airflow_from_load():
    assert cfm_from_load(36000, 20, 1.08) == pytest.approx(1666.7, rel=1e-3)


def test_V10_altitude_4200_ft():
    assert altitude_correction(4200) == pytest.approx(0.86, abs=0.01)


def test_V10_provo_air_factor_close_to_course_sheet():
    # Provo, 4,551 ft: K should be within 0.5% of the 0.91 the course sheet hardcodes.
    assert air_factor(4551) == pytest.approx(0.91, rel=0.005)


def test_sea_level_factor_is_one():
    assert altitude_correction(0) == 1.0
    assert air_factor(0) == pytest.approx(1.08)


def test_k_override_wins():
    assert air_factor(4551, override=0.91) == 0.91


def test_load_to_cfm_and_back_round_trips():
    cfm = cfm_from_load(12345.0, 20, 0.91)
    assert sensible_air_load(cfm, 20, 0.91) == pytest.approx(12345.0, rel=1e-3)


# ---- B3: zero or negative dT / K must raise a clear error, not divide by zero ----
@pytest.mark.parametrize("dt,k", [(0, 1.08), (-5, 1.08), (20, 0), (20, -1)])
def test_B3_bad_dt_or_k_raises(dt, k):
    with pytest.raises(ValueError):
        cfm_from_load(10000, dt, k)


def test_k_override_must_be_positive():
    with pytest.raises(ValueError):
        air_factor(0, override=0)
