"""Check mode (the reverse tools): duct check, maximum airflow, equipment check."""

import pytest

from hvac import checks


def test_duct_check_pass():
    result = checks.check_duct(1000, "round", (14,), friction_limit=0.10, velocity_limit=1000)
    assert result.status == "pass"
    assert result.velocity_fpm == pytest.approx(936, rel=0.01)       # same duct as test V8


def test_duct_check_warning_then_fail_as_velocity_limit_tightens():
    assert checks.check_duct(1000, "round", (14,), 0.10, velocity_limit=800).status == "warning"   # 17% over
    assert checks.check_duct(1000, "round", (14,), 0.10, velocity_limit=600).status == "fail"      # 56% over


def test_duct_check_rectangular_uses_equivalent_diameter():
    result = checks.check_duct(1000, "rect", (20, 10), 0.10, 2000)
    assert result.equivalent_dia_in == pytest.approx(15.2, abs=0.1)   # same as test V9


def test_max_airflow_round_trip_hits_the_friction_limit():
    flow = checks.max_airflow("round", (14,), friction_limit=0.10)
    again = checks.check_duct(flow.cfm, "round", (14,), friction_limit=0.10, velocity_limit=5000)
    assert again.friction_rate == pytest.approx(0.10, rel=1e-6)


def test_bigger_duct_carries_more_air():
    assert checks.max_airflow("round", (16,), 0.08).cfm > checks.max_airflow("round", (12,), 0.08).cfm


def test_equipment_check_three_tons():
    result = checks.check_equipment(tons=3, supply_dt=20, k=1.08)
    assert result.capacity_btuh == 36000
    assert result.cfm == pytest.approx(1666.7, rel=1e-3)            # same numbers as test V3


def test_equipment_check_compares_with_load():
    assert "undersized" in checks.check_equipment(1, 20, 1.08, calc_load_btuh=20000).message      # 60%
    assert "well matched" in checks.check_equipment(2, 20, 1.08, calc_load_btuh=24000).message    # 100%
    assert "oversized" in checks.check_equipment(3, 20, 1.08, calc_load_btuh=24000).message       # 150%


@pytest.mark.parametrize("call", [
    lambda: checks.check_duct(-1, "round", (14,), 0.1, 900),
    lambda: checks.check_duct(100, "round", (0,), 0.1, 900),
    lambda: checks.check_duct(100, "round", (14,), 0, 900),
    lambda: checks.check_duct(100, "oval", (14,), 0.1, 900),
    lambda: checks.max_airflow("round", (14,), 0),
    lambda: checks.check_equipment(0, 20, 1.08),
    lambda: checks.check_equipment(3, 0, 1.08),
])
def test_bad_inputs_raise_value_error_not_crash(call):
    with pytest.raises(ValueError):
        call()
