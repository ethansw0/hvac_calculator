"""loads.py - the heating and cooling load of each room and of the whole building.

Method (follows the course "Simple Heat Load Calculator"; sensible loads only):

  HEATING = roof + walls + windows + doors conduction + outdoor-air load
  COOLING = roof + walls + windows + doors conduction + window solar gain
            + people + lights + equipment            (outdoor air is NOT included)

  conduction  Q = U x A x dT                    [Btu/h]
  solar gain  Q = window area x solar factor x shade coefficient
  outdoor air Q = K x CFM x heating dT
  lights/equipment  Q = watts x 3.413
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .airflow import cfm_from_load
from .units import btuh_to_tons, watts_to_btuh
from .ventilation import room_outdoor_air_cfm


def conduction_btuh(u: float, area_ft2: float, delta_t: float) -> float:
    """Heat flow through a wall/roof/window/door:  Q = U x A x dT  (Btu/h)."""
    return u * area_ft2 * delta_t


def solar_gain_btuh(window_area_ft2: float, solar_factor: float, shade: float) -> float:
    """Sun heat through glass facing one direction:  Q = area x solar factor x shade coefficient."""
    return window_area_ft2 * solar_factor * shade


@dataclass
class RoomResult:
    """All the numbers calculated for one room."""
    name: str
    heating: dict = field(default_factory=dict)   # component name -> Btu/h
    cooling: dict = field(default_factory=dict)   # component name -> Btu/h
    heating_total: float = 0.0                    # Btu/h
    cooling_total: float = 0.0                    # Btu/h
    oa_cfm: float = 0.0                           # outdoor air, CFM
    heating_cfm: float = 0.0
    cooling_cfm: float = 0.0
    design_cfm: float = 0.0                       # the larger of the two (sizes the ductwork)

    @property
    def cooling_tons(self) -> float:
        return btuh_to_tons(self.cooling_total)


@dataclass
class BuildingResult:
    """Room results plus the building totals."""
    rooms: list = field(default_factory=list)
    heating_total: float = 0.0                    # sum of rooms, before the safety margin
    cooling_total: float = 0.0
    safety_margin_pct: float = 0.0
    heating_with_margin: float = 0.0
    cooling_with_margin: float = 0.0
    design_cfm: float = 0.0                       # sum of room design CFM
    heating_components: dict = field(default_factory=dict)   # summed over rooms, Btu/h
    cooling_components: dict = field(default_factory=dict)

    @property
    def cooling_tons(self) -> float:
        return btuh_to_tons(self.cooling_with_margin)


def room_loads(room, project, vent_rates=None) -> RoomResult:
    """Calculate every load component for one room.

    `project` supplies the design temperatures, air factor K, solar factors and supply dT.
    `vent_rates` is only needed when the room's outdoor air is set to the code minimum.
    """
    dt_h, dt_c, k = project.dt_heat, project.dt_cool, project.k
    shade = room.shade if room.shade is not None else project.shade_coefficient

    oa_cfm = room_outdoor_air_cfm(room, vent_rates)

    # --- heating: conduction through the envelope + warming the outdoor air ---
    heating = {
        "Roof": conduction_btuh(room.roof_u, room.roof_area, dt_h),
        "Walls": conduction_btuh(room.wall_u, room.wall_area, dt_h),
        "Windows": conduction_btuh(room.window_u, room.window_area, dt_h),
        "Doors": conduction_btuh(room.door_u, room.door_area, dt_h),
        "Outdoor air": k * oa_cfm * dt_h,
    }

    # --- cooling: conduction + sun + people + lights + equipment (no outdoor air) ---
    sf = project.solar_factors
    solar = (
        solar_gain_btuh(room.north_window, sf["N"], shade)
        + solar_gain_btuh(room.south_window, sf["S"], shade)
        + solar_gain_btuh(room.east_window, sf["E"], shade)
        + solar_gain_btuh(room.west_window, sf["W"], shade)
    )
    cooling = {
        "Roof": conduction_btuh(room.roof_u, room.roof_area, dt_c),
        "Walls": conduction_btuh(room.wall_u, room.wall_area, dt_c),
        "Windows": conduction_btuh(room.window_u, room.window_area, dt_c),
        "Doors": conduction_btuh(room.door_u, room.door_area, dt_c),
        "Solar": solar,
        "People": room.occupants * project.people_btuh,
        "Lights": watts_to_btuh(room.lights_w),
        "Equipment": watts_to_btuh(room.equip_w),
    }

    heating_total = sum(heating.values())
    cooling_total = sum(cooling.values())

    # --- airflow: how much supply air carries each load; the larger one sizes the ducts ---
    heating_cfm = cfm_from_load(heating_total, project.supply_dt_heat, k)
    cooling_cfm = cfm_from_load(cooling_total, project.supply_dt_cool, k)

    return RoomResult(
        name=room.name, heating=heating, cooling=cooling,
        heating_total=heating_total, cooling_total=cooling_total, oa_cfm=oa_cfm,
        heating_cfm=heating_cfm, cooling_cfm=cooling_cfm,
        design_cfm=max(heating_cfm, cooling_cfm),
    )


def calculate_building(project, vent_rates=None) -> BuildingResult:
    """Run every room, add them up, and apply the project's safety margin to the totals."""
    results = [room_loads(r, project, vent_rates) for r in project.rooms]

    heating_total = sum(r.heating_total for r in results)
    cooling_total = sum(r.cooling_total for r in results)
    factor = 1.0 + project.safety_margin_pct / 100.0

    # Sum each component across rooms (used by the breakdown chart).
    heating_components, cooling_components = {}, {}
    for r in results:
        for name, value in r.heating.items():
            heating_components[name] = heating_components.get(name, 0.0) + value
        for name, value in r.cooling.items():
            cooling_components[name] = cooling_components.get(name, 0.0) + value

    return BuildingResult(
        rooms=results,
        heating_total=heating_total,
        cooling_total=cooling_total,
        safety_margin_pct=project.safety_margin_pct,
        heating_with_margin=heating_total * factor,
        cooling_with_margin=cooling_total * factor,
        design_cfm=sum(r.design_cfm for r in results),
        heating_components=heating_components,
        cooling_components=cooling_components,
    )
