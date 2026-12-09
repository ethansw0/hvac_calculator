"""Shared test helpers.

Every number below is typed in from the course Excel file ("Simple Heat Load Calculator") or
from spec.md, never copied from the app's own output (AGENTS.md rule). Tests that build a
project set EVERY input explicitly, so changing the default library cannot change the result.
"""

import pytest

from hvac.models import Project, Room


def course_room_1() -> Room:
    """Course sheet 'Rm 1' (Executive)."""
    return Room(
        name="Executive", floor_area=300, ceiling_height=9, occupants=3,
        roof_area=300, roof_u=0.05,
        wall_area=456, wall_u=0.07,                 # the sheet types =38*12
        window_area=132, window_u=0.6,
        door_area=0, door_u=0.5,
        north_window=44, west_window=88,
        lights_w=2 * 100, equip_w=400,              # 2 lights at 100 W; one 400 W load
        oa_mode="cfm", oa_value=24,                 # sheet: 8 cfm/person x 3 people
    )


def course_room_2() -> Room:
    """Course sheet 'Rm 2' (Open Office)."""
    return Room(
        name="Open Office", floor_area=650, ceiling_height=9, occupants=11,
        roof_area=650, roof_u=0.05,
        wall_area=408, wall_u=0.07,
        window_area=132, window_u=0.6,
        door_area=0, door_u=0.5,
        north_window=132,
        lights_w=3 * 100, equip_w=11 * 100,
        oa_mode="cfm", oa_value=88,                 # 8 cfm/person x 11 people
    )


def course_project(*rooms: Room) -> Project:
    """Project with the course sheet's design conditions (all typed explicitly)."""
    return Project(
        name="Course sheet check", building_type="Commercial", elevation_ft=0.0,
        indoor_heat_f=70, outdoor_heat_f=0,          # heating dT = 70 F
        indoor_cool_f=75, outdoor_cool_f=108,        # cooling dT = 33 F
        k_override=0.91,
        supply_dt_heat=40, supply_dt_cool=20,
        solar_factors={"N": 35.0, "S": 100.0, "E": 40.0, "W": 100.0},
        shade_coefficient=0.6, people_btuh=300, safety_margin_pct=0.0,
        rooms=list(rooms),
    )


def plain_project(dt_heat=70.0, dt_cool=33.0, **kwargs) -> Project:
    """Sea-level project (K = 1.08) with a chosen heating and cooling dT, no rooms."""
    return Project(
        indoor_heat_f=70, outdoor_heat_f=70 - dt_heat,
        indoor_cool_f=75, outdoor_cool_f=75 + dt_cool,
        elevation_ft=0.0, supply_dt_heat=20, supply_dt_cool=20,
        solar_factors={"N": 35.0, "S": 150.0, "E": 40.0, "W": 200.0},
        shade_coefficient=0.7, **kwargs,
    )


@pytest.fixture
def e1_room():
    return course_room_1()


@pytest.fixture
def e2_room():
    return course_room_2()
