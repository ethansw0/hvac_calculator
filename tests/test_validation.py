"""Input validation: B1, B2, B3, B4, B5, B6, B7, B8, B10 (B9 is in test_project_io.py, B11/B12 in test_code_baseline.py)."""

import copy

import pytest

from hvac.loads import calculate_building
from hvac.models import DuctSegment, Room
from hvac.validation import (ValidationError, ensure_valid, has_errors, parse_number, validate_project)
from conftest import course_project, course_room_1, course_room_2


def messages(issues, level):
    return [i.message for i in issues if i.level == level]


def good_project():
    return course_project(course_room_1(), course_room_2())


def test_the_course_sheet_rooms_pass_validation_cleanly():
    assert validate_project(good_project()) == []


# ------------------------------------------------------------------ B1: blank, zero, negative
@pytest.mark.parametrize("attr", ["floor_area", "ceiling_height"])
def test_B1_zero_floor_area_or_height_is_an_error(attr):
    project = good_project()
    setattr(project.rooms[0], attr, 0)
    assert has_errors(validate_project(project))


@pytest.mark.parametrize("attr", ["roof_area", "wall_area", "window_area", "door_area", "occupants",
                                  "lights_w", "equip_w", "oa_value", "north_window"])
def test_B1_negative_values_are_errors(attr):
    project = good_project()
    setattr(project.rooms[0], attr, -1)
    assert any("negative" in m for m in messages(validate_project(project), "error"))


def test_B1_blank_field_is_an_error_with_a_message():
    result = parse_number("", "Floor area")
    assert result.value is None and "enter a number" in result.error.lower()


def test_B1_ensure_valid_stops_the_calculation():
    project = good_project()
    project.rooms[0].floor_area = 0
    with pytest.raises(ValidationError):
        ensure_valid(project)


# ------------------------------------------------------------------ B2: text, symbols, units
@pytest.mark.parametrize("text", ["12 ft", "abc", "$100", "1_000", "nan", "inf", "--5", "1.2.3", "12,34", "1e999"])
def test_B2_non_numbers_are_rejected_with_a_message(text):
    result = parse_number(text, "Area")
    assert result.value is None and result.error


def test_B2_thousands_commas_are_cleaned_and_the_user_is_told():
    result = parse_number("1,000", "Area")
    assert result.value == 1000.0 and result.note and not result.error


@pytest.mark.parametrize("text,expected", [("12", 12.0), (" 7.5 ", 7.5), ("-3", -3.0), ("2e3", 2000.0), (".5", 0.5)])
def test_B2_normal_numbers_parse(text, expected):
    assert parse_number(text, "x").value == expected


def test_parse_number_limits():
    assert parse_number("0", "x", positive=True).error
    assert parse_number("5", "x", minimum=10).error
    assert parse_number("50", "x", maximum=10).error
    assert parse_number("", "x", allow_blank=True).error is None


# ------------------------------------------------------------------ B3: zero dT or friction
def test_B3_zero_supply_dt_and_friction_are_errors():
    project = good_project()
    project.supply_dt_cool = 0
    assert has_errors(validate_project(project))
    project = good_project()
    project.friction_rate = 0
    assert has_errors(validate_project(project))


# ------------------------------------------------------------------ B4: equal or reversed temperatures
def test_B4_equal_temperatures_give_zero_load_and_a_warning():
    project = good_project()
    project.outdoor_heat_f = project.indoor_heat_f            # heating dT = 0
    assert any("heating load is zero" in m for m in messages(validate_project(project), "warning"))
    assert calculate_building(project).rooms[0].heating["Walls"] == 0


def test_B4_reversed_temperatures_never_give_a_negative_conduction_load():
    project = good_project()
    project.outdoor_cool_f = project.indoor_cool_f - 10       # "outdoor" colder than the setpoint
    assert any("cooling load is zero" in m for m in messages(validate_project(project), "warning"))
    result = calculate_building(project).rooms[0]
    assert all(result.cooling[part] >= 0 for part in ("Roof", "Walls", "Windows", "Doors"))


# ------------------------------------------------------------------ B5
def test_B5_window_bigger_than_wall_warns():
    project = good_project()
    project.rooms[0].window_area = 999
    assert any("Window area is larger" in m for m in messages(validate_project(project), "warning"))


def test_B5_shade_above_one_and_negative_u_are_errors():
    project = good_project()
    project.rooms[0].shade = 1.5
    assert has_errors(validate_project(project))
    project = good_project()
    project.rooms[0].wall_u = -0.1
    assert any("negative" in m for m in messages(validate_project(project), "error"))


def test_B5_absurd_u_value_warns():
    project = good_project()
    project.rooms[0].wall_u = 50
    assert any("higher than 5" in m for m in messages(validate_project(project), "warning"))


def test_oriented_windows_larger_than_total_warn():
    project = good_project()
    project.rooms[0].west_window = 500
    assert any("North + south + east + west" in m for m in messages(validate_project(project), "warning"))


# ------------------------------------------------------------------ B6
@pytest.mark.parametrize("elevation", [-5, 20000])
def test_B6_elevation_out_of_range_is_an_error(elevation):
    project = good_project()
    project.elevation_ft = elevation
    assert any("Elevation" in m for m in messages(validate_project(project), "error"))


@pytest.mark.parametrize("height", [3, 50])
def test_B6_odd_ceiling_height_warns(height):
    project = good_project()
    project.rooms[0].ceiling_height = height
    assert any("Ceiling height" in m for m in messages(validate_project(project), "warning"))


# ------------------------------------------------------------------ B7: absurd values warn but never crash
def test_B7_enormous_area_warns_and_calculation_still_runs():
    project = good_project()
    project.rooms[0].floor_area = 1e12
    project.rooms[0].roof_area = 1e12
    assert any("unrealistically large" in m for m in messages(validate_project(project), "warning"))
    assert calculate_building(project).heating_total > 0


def test_B7_tiny_outdoor_air_warns():
    project = good_project()
    project.rooms[0].oa_value = 0.0001
    assert any("unrealistically small" in m for m in messages(validate_project(project), "warning"))


# ------------------------------------------------------------------ B8: duct layout problems named in the message
def test_B8_bad_duct_layouts_become_errors_naming_the_segment():
    project = good_project()
    project.segments = [DuctSegment("Branch", "Ghost", ["Executive"], 5)]
    assert any("Branch" in m and "Ghost" in m for m in messages(validate_project(project), "error"))
    project.segments = [DuctSegment("X", "", ["Executive"], 5), DuctSegment("Y", "X", ["Executive"], 5)]
    assert any("served by both" in m for m in messages(validate_project(project), "error"))


# ------------------------------------------------------------------ B10: nothing to calculate yet
def test_B10_no_rooms_gives_a_helpful_message():
    project = good_project()
    project.rooms = []
    assert any("Add at least one room" in m for m in messages(validate_project(project), "error"))


def test_duplicate_room_names_are_errors():
    project = good_project()
    project.rooms[1].name = project.rooms[0].name
    assert any("same name" in m for m in messages(validate_project(project), "error"))


def test_validation_never_mutates_the_project():
    project = good_project()
    snapshot = copy.deepcopy(project.to_dict())
    validate_project(project)
    assert project.to_dict() == snapshot
