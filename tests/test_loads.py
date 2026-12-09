"""Load calculations: course-sheet tests E1-E3, known answers V1, V4, V5, V6, S1, S2, and physical checks."""

import copy

import pytest

from hvac import library
from hvac.loads import calculate_building, conduction_btuh, room_loads
from hvac.models import Room
from hvac.units import watts_to_btuh
from hvac.ventilation import code_ventilation_cfm
from conftest import course_project, course_room_1, course_room_2, plain_project

TENTH_PERCENT = 1e-3


# ------------------------------------------------------------------ E1, E2, E3 (course Excel file)
def test_E1_course_sheet_room_1():
    result = room_loads(course_room_1(), course_project(course_room_1()))
    assert result.heating_total == pytest.approx(10357.2, rel=TENTH_PERCENT)
    assert result.cooling_total == pytest.approx(13313.76, rel=TENTH_PERCENT)
    assert result.heating_cfm == pytest.approx(284.5, rel=TENTH_PERCENT)
    assert result.cooling_cfm == pytest.approx(731.5, rel=TENTH_PERCENT)
    assert result.design_cfm == pytest.approx(731.5, rel=TENTH_PERCENT)   # the larger of the two


def test_E2_course_sheet_room_2():
    result = room_loads(course_room_2(), course_project(course_room_2()))
    assert result.heating_total == pytest.approx(15423.8, rel=TENTH_PERCENT)
    assert result.cooling_total == pytest.approx(15478.78, rel=TENTH_PERCENT)
    assert result.heating_cfm == pytest.approx(423.7, rel=TENTH_PERCENT)
    assert result.cooling_cfm == pytest.approx(850.5, rel=TENTH_PERCENT)


def test_E3_course_sheet_building_total():
    building = calculate_building(course_project(course_room_1(), course_room_2()))
    assert building.heating_total == pytest.approx(25781.0, rel=TENTH_PERCENT)
    assert building.cooling_total == pytest.approx(28792.54, rel=TENTH_PERCENT)


# ------------------------------------------------------------------ known answers
def test_V1_wall_conduction():
    assert conduction_btuh(0.05, 100, 70) == pytest.approx(350.0, rel=TENTH_PERCENT)


def test_V4_outdoor_air_by_ach():
    # 1,000 ft2 x 10 ft = 10,000 ft3, 0.5 ACH -> 83.3 CFM; K = 1.08 at sea level; dT = 30 F
    room = Room(name="R", floor_area=1000, ceiling_height=10, oa_mode="ach", oa_value=0.5)
    project = plain_project(dt_heat=30.0, rooms=[room])
    result = room_loads(room, project)
    assert result.oa_cfm == pytest.approx(83.3, rel=TENTH_PERCENT)
    assert result.heating["Outdoor air"] == pytest.approx(2700.0, rel=TENTH_PERCENT)


def test_V5_code_ventilation_office():
    rate = {"rp": 5, "ra": 0.06}
    assert code_ventilation_cfm(rate, people=10, floor_area_ft2=1000, volume_ft3=9000) == pytest.approx(110.0)


def test_V6_lighting_gain():
    assert watts_to_btuh(1000) == pytest.approx(3413.0, rel=TENTH_PERCENT)


def test_S1_default_solar_south():
    # DEFAULTS on purpose (this test checks the library defaults): S 150 Btu/h-ft2, shade 0.7
    project = library.new_project()
    project.rooms = [Room(name="R", floor_area=100, south_window=100, window_area=100)]
    project.outdoor_cool_f, project.indoor_cool_f = 75, 75     # no conduction, isolate solar
    assert room_loads(project.rooms[0], project).cooling["Solar"] == pytest.approx(10500.0)


def test_S2_default_solar_west():
    project = library.new_project()
    project.rooms = [Room(name="R", floor_area=100, west_window=50, window_area=50)]
    assert room_loads(project.rooms[0], project).cooling["Solar"] == pytest.approx(7000.0)


def test_outdoor_air_per_person_mode_matches_course_sheet_rule():
    room = Room(name="R", occupants=3, oa_mode="per_person", oa_value=8)
    assert room_loads(room, course_project(room)).oa_cfm == pytest.approx(24.0)


# ------------------------------------------------------------------ physical checks
def test_zero_delta_t_gives_zero_conduction():
    room = course_room_1()
    project = plain_project(dt_heat=0.0, dt_cool=0.0, rooms=[room])
    result = room_loads(room, project)
    for part in ("Roof", "Walls", "Windows", "Doors"):
        assert result.heating[part] == 0
        assert result.cooling[part] == 0


def test_doubling_area_or_u_doubles_conduction():
    base = conduction_btuh(0.07, 400, 50)
    assert conduction_btuh(0.07, 800, 50) == pytest.approx(2 * base)
    assert conduction_btuh(0.14, 400, 50) == pytest.approx(2 * base)


@pytest.mark.parametrize("field,extra", [("occupants", 1), ("lights_w", 100), ("equip_w", 100)])
def test_adding_internal_gains_never_lowers_cooling(field, extra):
    room = course_room_1()
    project = course_project(room)
    before = room_loads(room, project).cooling_total
    more = copy.deepcopy(room)
    setattr(more, field, getattr(room, field) + extra)
    assert room_loads(more, project).cooling_total > before


def test_lower_u_never_raises_heating():
    room = course_room_1()
    project = course_project(room)
    before = room_loads(room, project).heating_total
    better = copy.deepcopy(room)
    better.wall_u, better.window_u, better.roof_u = 0.04, 0.3, 0.03
    assert room_loads(better, project).heating_total < before


def test_cooling_load_does_not_change_with_outdoor_air():
    room = course_room_1()
    project = course_project(room)
    before = room_loads(room, project).cooling_total
    room.oa_value = 500
    assert room_loads(room, project).cooling_total == pytest.approx(before)


def test_rooms_sum_to_building_total_and_margin_applies_to_totals_only():
    project = course_project(course_room_1(), course_room_2())
    project.safety_margin_pct = 10
    building = calculate_building(project)
    assert building.heating_total == pytest.approx(sum(r.heating_total for r in building.rooms))
    assert building.cooling_with_margin == pytest.approx(building.cooling_total * 1.10)
    assert building.rooms[0].cooling_total == pytest.approx(13313.76, rel=TENTH_PERCENT)   # rooms unchanged


def test_building_with_no_rooms_does_not_crash():
    building = calculate_building(plain_project())
    assert building.heating_total == 0 and building.cooling_total == 0 and building.rooms == []


def test_unknown_space_type_for_code_ventilation_is_a_clear_error():
    room = Room(name="R", oa_mode="code", space_type="Nonexistent")
    with pytest.raises(ValueError, match="not in the ventilation table"):
        room_loads(room, plain_project(rooms=[room]), vent_rates={"Office space": {"rp": 5, "ra": 0.06}})
