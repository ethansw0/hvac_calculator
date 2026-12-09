"""Duct sizing: V7, V8, V9, the segment tree, and B8 (bad duct layouts)."""

import pytest

from hvac import ducts
from hvac.ducts import DuctLayoutError
from hvac.models import DuctSegment


def test_V7_round_duct_diameter():
    d = ducts.round_diameter(1000, 0.10)
    assert d == pytest.approx(13.9, abs=0.2)
    assert ducts.nominal_round(d) == 14             # rounds UP to the next whole inch


def test_V8_velocity_in_14_inch_duct():
    assert ducts.velocity_fpm(1000, ducts.round_area_ft2(14)) == pytest.approx(936, rel=0.01)


def test_V9_equivalent_diameter_20_by_10():
    assert ducts.rect_equivalent_diameter(20, 10) == pytest.approx(15.2, abs=0.1)


def test_nominal_rounds_up_never_down():
    assert ducts.nominal_round(13.01) == 14
    assert ducts.nominal_round(14.0) == 14
    assert ducts.nominal_round(0.5) == ducts.MIN_NOMINAL_DIAMETER_IN


def test_larger_duct_has_lower_velocity_and_friction():
    small, large = 12, 16
    assert ducts.velocity_fpm(800, ducts.round_area_ft2(large)) < ducts.velocity_fpm(800, ducts.round_area_ft2(small))
    assert ducts.friction_rate_round(800, large) < ducts.friction_rate_round(800, small)


def test_friction_rate_round_trip_with_diameter():
    d = ducts.round_diameter(600, 0.08)
    assert ducts.friction_rate_round(600, d) == pytest.approx(0.08, rel=1e-6)


def test_rect_options_are_big_enough_and_within_aspect_limit():
    options = ducts.rect_options(14, max_aspect_ratio=4.0)
    assert options, "expected at least one rectangular option for a 14 in. round duct"
    for o in options:
        assert o.equivalent_dia_in >= 14 - 1e-6
        assert o.aspect_ratio <= 4.0 + 1e-9


def test_each_rect_option_is_the_narrowest_width_that_is_big_enough():
    for o in ducts.rect_options(12, 3.0):
        assert o.equivalent_dia_in >= 12                      # big enough
        if o.width_in > o.height_in:                          # one inch narrower would be too small
            assert ducts.rect_equivalent_diameter(o.width_in - 1, o.height_in) < 12


def test_B3_zero_friction_rate_raises():
    with pytest.raises(ValueError):
        ducts.round_diameter(500, 0)


# ---------------------------------------------------------------- segment tree
def _tree():
    return [
        DuctSegment("Trunk", "", [], 20),
        DuctSegment("Branch A", "Trunk", ["A"], 10),
        DuctSegment("Branch B", "Trunk", ["B"], 12),
    ]


def test_trunk_carries_the_sum_of_its_branches():
    cfms = ducts.segment_cfms(_tree(), {"A": 100.0, "B": 200.0})
    assert cfms == {"Trunk": 300.0, "Branch A": 100.0, "Branch B": 200.0}


def test_downstream_segment_never_has_more_cfm_than_parent():
    cfms = ducts.segment_cfms(_tree(), {"A": 100.0, "B": 200.0})
    assert cfms["Branch A"] <= cfms["Trunk"] and cfms["Branch B"] <= cfms["Trunk"]


def test_size_segments_returns_one_result_per_segment():
    results = ducts.size_segments(_tree(), {"A": 100.0, "B": 200.0}, 0.08, 900, 4.0)
    assert [r.name for r in results] == ["Trunk", "Branch A", "Branch B"]
    trunk = results[0]
    assert trunk.nominal_diameter_in >= trunk.calc_diameter_in
    assert trunk.friction_loss == pytest.approx(trunk.friction_rate * 20 / 100)


def test_velocity_flag_turns_on_when_over_the_limit():
    results = ducts.size_segments(_tree(), {"A": 100.0, "B": 200.0}, 0.08, max_velocity_fpm=50, max_aspect_ratio=4.0)
    assert not results[0].velocity_ok


# ---------------------------------------------------------------- B8: bad layouts name the segment
def test_B8_missing_parent():
    segs = [DuctSegment("Branch", "Ghost", ["A"], 5)]
    with pytest.raises(DuctLayoutError, match="Branch.*Ghost"):
        ducts.check_segments(segs, ["A"])


def test_B8_loop():
    segs = [DuctSegment("X", "Y", [], 5), DuctSegment("Y", "X", ["A"], 5)]
    with pytest.raises(DuctLayoutError, match="loop"):
        ducts.check_segments(segs, ["A"])


def test_B8_room_served_twice():
    segs = [DuctSegment("X", "", ["A"], 5), DuctSegment("Y", "X", ["A"], 5)]
    with pytest.raises(DuctLayoutError, match="'A'.*both"):
        ducts.check_segments(segs, ["A"])


def test_B8_unknown_room_and_duplicate_names():
    with pytest.raises(DuctLayoutError, match="does not exist"):
        ducts.check_segments([DuctSegment("X", "", ["Nope"], 5)], ["A"])
    with pytest.raises(DuctLayoutError, match="unique"):
        ducts.check_segments([DuctSegment("X", "", [], 5), DuctSegment("X", "", [], 5)], [])


def test_no_segments_is_fine():
    assert ducts.size_segments([], {}, 0.08, 900, 4.0) == []
