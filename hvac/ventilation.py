"""ventilation.py - outdoor-air airflow for a room.

The app lets the user give outdoor air in four ways (Room.oa_mode):
    "cfm"         a direct CFM number
    "per_person"  CFM per occupant (the course sheet uses 8 CFM per person)
    "ach"         air changes per hour x room volume / 60
    "code"        the minimum from the code table for the room's space type
Outdoor air only adds to the HEATING load in this app (cooling excludes it, see spec.md).
"""

from .units import MINUTES_PER_HOUR


def ach_to_cfm(ach: float, volume_ft3: float) -> float:
    """Air changes per hour -> CFM:  CFM = ACH x volume (ft^3) / 60."""
    return ach * volume_ft3 / MINUTES_PER_HOUR


def code_ventilation_cfm(rate: dict, people: float, floor_area_ft2: float,
                         volume_ft3: float, zone_effectiveness: float = 1.0) -> float:
    """Minimum outdoor-air CFM from one row of the ventilation table.

    A row looks like one of two shapes:
      {"rp": 5, "ra": 0.06}   ->  V = (Rp x people + Ra x floor area) / Ez   (IMC Table 403.3.1.1 style)
      {"min_ach": 0.35, "min_cfm_per_person": 15}
                              ->  the larger of 0.35 ACH and 15 CFM per person (dwelling units)
    `zone_effectiveness` (Ez) is 1.0 unless the user knows better.
    """
    if zone_effectiveness <= 0:
        raise ValueError("Zone air distribution effectiveness must be greater than zero.")
    if "rp" in rate or "ra" in rate:
        breathing_zone = rate.get("rp", 0.0) * people + rate.get("ra", 0.0) * floor_area_ft2
        return breathing_zone / zone_effectiveness
    if "min_ach" in rate or "min_cfm_per_person" in rate:
        by_volume = ach_to_cfm(rate.get("min_ach", 0.0), volume_ft3)
        by_people = rate.get("min_cfm_per_person", 0.0) * people
        return max(by_volume, by_people)
    raise ValueError("Ventilation table row has neither Rp/Ra nor min_ach/min_cfm_per_person.")


def room_outdoor_air_cfm(room, vent_rates=None) -> float:
    """Outdoor-air CFM for one Room, using the room's own oa_mode.

    `vent_rates` is the ventilation table for the project's building type
    (space type name -> row). It is only needed when oa_mode == "code".
    """
    mode = room.oa_mode
    if mode == "cfm":
        return room.oa_value
    if mode == "per_person":
        return room.oa_value * room.occupants
    if mode == "ach":
        return ach_to_cfm(room.oa_value, room.volume)
    if mode == "code":
        if not vent_rates or room.space_type not in vent_rates:
            raise ValueError(
                f"Room '{room.name}': space type '{room.space_type}' is not in the ventilation table "
                "for this building type. Pick another space type or edit the table in Library."
            )
        return code_ventilation_cfm(vent_rates[room.space_type], room.occupants,
                                    room.floor_area, room.volume)
    raise ValueError(f"Room '{room.name}': unknown outdoor-air mode '{mode}'.")
