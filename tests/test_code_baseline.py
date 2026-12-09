"""Code baseline and upsizing: C1, C2, the physical checks, B11 (type switch) and B12 (no silent defaults).

The code table used here is a small FAKE one typed into this file (0.08 is an example, not a real
code value), so these tests never depend on what is in data/code_minimums.json.
"""

import copy

import pytest

from hvac import library
from hvac.code_baseline import (CodeValueMissing, apply_margin, baseline_project, code_baseline_loads,
                                compare_assemblies, governing_loads, recommend_capacity)
from hvac.loads import calculate_building
from hvac.models import Project, Room
from conftest import course_project, course_room_1, plain_project

FAKE_TABLE = {
    "Residential": {"zones": {"5": {"roof_u": 0.026, "window_u": 0.32,
                                    "walls": {"wood": 0.08, "mass": 0.082}}}},
    "Commercial": {"zones": {"5": {"roof_u": None, "window_u": 0.34,
                                   "walls": {"mass": None, "wood_framed": None}}}},
}
VENT = {"Office space": {"rp": 5, "ra": 0.06}}
# ACCA Manual S limits as printed by ENERGY STAR (percent of calculated load)
LIMITS = {
    "Residential": {
        "cooling": {"single": {"min": 90, "recommended_max": 115, "allowed_max": 130},
                    "two": {"min": 90, "recommended_max": 120, "allowed_max": 140},
                    "variable": {"min": 90, "recommended_max": 130, "allowed_max": 160}},
        "heating_furnace": {"min": 100, "recommended_max": 140, "allowed_max": 140},
    },
    "Commercial": {"default_margin_pct": 10, "warn_above_pct": 20},
}


def wall_only_project(building="Residential") -> Project:
    room = Room(name="R", wall_area=100, wall_u=0.05, wall_type="wood", space_type="Office space")
    return plain_project(dt_heat=70.0, building_type=building, climate_zone="5", rooms=[room])


# ------------------------------------------------------------------ C1, C2
def test_C1_code_baseline_conduction():
    project = wall_only_project()
    as_designed = calculate_building(project, VENT)
    baseline = code_baseline_loads(project, FAKE_TABLE, VENT)
    assert as_designed.heating_total == pytest.approx(350.0)        # 0.05 x 100 x 70
    assert baseline.heating_total == pytest.approx(560.0)           # 0.08 x 100 x 70


def test_C1_baseline_does_not_modify_the_original_project():
    project = wall_only_project()
    baseline_project(project, FAKE_TABLE)
    assert project.rooms[0].wall_u == 0.05 and project.rooms[0].oa_mode == "cfm"


def test_C2_upsizing_manual_s_examples():
    assert apply_margin(30000, 15) == 34500        # 115% of a 30,000 Btu/h cooling load
    assert apply_margin(56000, 40) == 78400        # 140% of a 56,000 Btu/h furnace load


# ------------------------------------------------------------------ physical checks
def _code_level_project() -> Project:
    room = Room(name="R", floor_area=500, ceiling_height=9, occupants=4, space_type="Office space",
                roof_area=200, roof_u=0.026, wall_area=300, wall_u=0.08, wall_type="wood",
                window_area=50, window_u=0.32, door_area=20, door_u=0.32,
                south_window=30, lights_w=400, equip_w=300, oa_mode="code")
    return plain_project(building_type="Residential", climate_zone="5", rooms=[room])


def test_building_exactly_at_code_equals_the_baseline():
    project = _code_level_project()
    as_designed = calculate_building(project, VENT)
    baseline = code_baseline_loads(project, FAKE_TABLE, VENT)
    assert as_designed.heating_total == pytest.approx(baseline.heating_total)
    assert as_designed.cooling_total == pytest.approx(baseline.cooling_total)


def test_better_than_code_gives_a_lower_load_than_the_baseline():
    project = _code_level_project()
    project.rooms[0].wall_u = 0.04
    assert calculate_building(project, VENT).heating_total < code_baseline_loads(project, FAKE_TABLE, VENT).heating_total


def test_baseline_leaves_solar_and_internal_gains_alone():
    project = _code_level_project()
    as_designed = calculate_building(project, VENT).rooms[0]
    baseline = code_baseline_loads(project, FAKE_TABLE, VENT).rooms[0]
    for part in ("Solar", "People", "Lights", "Equipment"):
        assert baseline.cooling[part] == pytest.approx(as_designed.cooling[part])


def test_comparison_table_flags_worse_meets_better_and_missing():
    project = _code_level_project()
    room = project.rooms[0]
    room.roof_u = 0.050          # worse than 0.026
    room.wall_u = 0.08           # meets 0.08
    room.window_u = 0.20         # better than 0.32
    status = {row.assembly: row.status for row in compare_assemblies(project, FAKE_TABLE)}
    assert status["Roof"] == "WORSE than code"
    assert status["Walls"] == "meets code"
    assert status["Windows"] == "better than code"
    commercial = copy.deepcopy(project)
    commercial.building_type = "Commercial"
    commercial.rooms[0].wall_type = "mass"
    row = {r.assembly: r.status for r in compare_assemblies(commercial, FAKE_TABLE)}
    assert row["Walls"] == "no code value"


def test_envelope_unknown_uses_the_baseline_as_governing_load():
    project = wall_only_project()
    as_designed = calculate_building(project, VENT)
    project.envelope_known = False
    heating, cooling, label = governing_loads(project, FAKE_TABLE, VENT, as_designed)
    assert label == "code baseline" and heating == pytest.approx(560.0)
    project.envelope_known = True
    heating, _, label = governing_loads(project, FAKE_TABLE, VENT, as_designed)
    assert label == "as-designed" and heating == pytest.approx(350.0)


# ------------------------------------------------------------------ B11: switching building type
def test_B11_switching_type_keeps_numbers_and_swaps_tables():
    project = library.new_project("Residential")
    project.rooms = [Room(name="R", floor_area=400, wall_area=250, wall_u=0.07, wall_type="mass",
                          space_type="Dwelling unit (living areas)", oa_mode="cfm", oa_value=30)]
    before = calculate_building(project).heating_total
    notes = library.switch_building_type(project, "Commercial")
    assert project.building_type == "Commercial"
    assert project.rooms[0].space_type in library.ventilation_rates("Commercial")
    assert any("space type" in n for n in notes)                       # the user is told
    assert project.rooms[0].wall_area == 250 and project.rooms[0].wall_u == 0.07   # inputs kept
    assert calculate_building(project).heating_total == pytest.approx(before)      # conduction unchanged
    library.switch_building_type(project, "Residential")
    assert project.rooms[0].space_type in library.ventilation_rates("Residential")


def test_B11_wood_wall_maps_to_wood_framed_and_back():
    project = library.new_project("Residential")
    project.rooms = [Room(name="R", wall_type="wood")]
    library.switch_building_type(project, "Commercial")
    assert project.rooms[0].wall_type == "wood_framed"
    library.switch_building_type(project, "Residential")
    assert project.rooms[0].wall_type == "wood"


# ------------------------------------------------------------------ B12: no silent defaults
def test_B12_zone_missing_from_code_table_is_an_error():
    project = wall_only_project()
    project.climate_zone = "4"
    with pytest.raises(CodeValueMissing, match="zone 4"):
        baseline_project(project, FAKE_TABLE)
    with pytest.raises(CodeValueMissing, match="zone 4"):
        compare_assemblies(project, FAKE_TABLE)


def test_B12_value_not_entered_is_an_error_that_names_it():
    project = wall_only_project("Commercial")
    project.rooms[0].wall_type = "mass"
    with pytest.raises(CodeValueMissing, match="not entered"):
        baseline_project(project, FAKE_TABLE)


def test_B12_assemblies_that_are_not_built_need_no_code_value():
    # Commercial roof is null in the fake table, but this room has no roof, so the baseline still runs.
    room = Room(name="R", window_area=40, window_u=0.5)
    project = plain_project(building_type="Commercial", climate_zone="5", rooms=[room])
    assert baseline_project(project, FAKE_TABLE).rooms[0].window_u == 0.34


def test_B12_negative_margin_is_rejected():
    with pytest.raises(ValueError, match="negative"):
        recommend_capacity(10000, 20000, -5, "Residential", "Air conditioner", "single", LIMITS)


def test_B12_margin_over_the_recommended_limit_warns():
    rec = recommend_capacity(10000, 20000, 20, "Residential", "Air conditioner", "single", LIMITS)
    assert any("recommended maximum" in w for w in rec.warnings)      # 120% > 115%
    rec = recommend_capacity(10000, 20000, 40, "Residential", "Air conditioner", "single", LIMITS)
    assert any("allowed maximum" in w for w in rec.warnings)          # 140% > 130%


def test_margin_within_limits_has_no_warning_and_correct_targets():
    rec = recommend_capacity(10000, 24000, 10, "Residential", "Air conditioner", "single", LIMITS)
    assert rec.warnings == []
    assert rec.target_cooling_btuh == pytest.approx(26400)
    assert rec.target_cooling_tons == pytest.approx(2.2)
    assert rec.cooling_window_btuh == pytest.approx((21600, 27600, 31200))   # 90%, 115%, 130% of 24,000


def test_variable_speed_allows_a_larger_margin_than_single_speed():
    assert recommend_capacity(1, 20000, 25, "Residential", "Air conditioner", "variable", LIMITS).warnings == []
    assert recommend_capacity(1, 20000, 25, "Residential", "Air conditioner", "single", LIMITS).warnings


def test_furnace_uses_the_heating_limit():
    assert recommend_capacity(56000, 0, 40, "Residential", "Furnace (heating only)", "single", LIMITS).warnings == []
    assert recommend_capacity(56000, 0, 45, "Residential", "Furnace (heating only)", "single", LIMITS).warnings


def test_commercial_margin_warning_is_an_app_default():
    assert recommend_capacity(1, 20000, 15, "Commercial", "Air conditioner", "single", LIMITS).warnings == []
    rec = recommend_capacity(1, 20000, 25, "Commercial", "Air conditioner", "single", LIMITS)
    assert rec.warnings and "app default" in rec.warnings[0]
