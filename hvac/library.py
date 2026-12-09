"""library.py - loads the editable tables in the data/ folder and builds new projects from them.

The data files (cities, assemblies, ventilation rates, code minimums...) are plain JSON so the
user can edit them from the app's Library menu or in any text editor.
Set the environment variable HVAC_DATA_DIR to point the app at a different folder (the tests
use this to keep their numbers independent of the default library).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .models import BUILDING_TYPES, Project, normalize_wall_type

DATA_FILES = {
    "Cities and climate": "climate_utah.json",
    "Assemblies (U-values)": "assemblies.json",
    "Ventilation rates": "ventilation_rates.json",
    "Solar factors": "solar_factors.json",
    "Code values": "code_minimums.json",
    "Sizing limits": "sizing_limits.json",
}


class LibraryError(Exception):
    """A data file is missing, unreadable, or not valid JSON."""


def data_dir() -> Path:
    """Folder holding the JSON tables (re-read every call so tests can change it)."""
    override = os.environ.get("HVAC_DATA_DIR")
    return Path(override) if override else Path(__file__).resolve().parent.parent / "data"


def load_json(filename: str) -> dict:
    """Read one data file. Raises LibraryError with a plain-English message on any problem."""
    path = data_dir() / filename
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise LibraryError(f"The data file {filename} was not found in {data_dir()}.") from None
    except json.JSONDecodeError as err:
        raise LibraryError(f"{filename} is not valid JSON ({err}).") from None


def read_text(filename: str) -> str:
    """Raw text of a data file (used by the Library editor window)."""
    return (data_dir() / filename).read_text(encoding="utf-8")


def save_text(filename: str, text: str) -> None:
    """Validate that `text` is JSON, then overwrite the data file. Nothing is written if it is invalid."""
    try:
        json.loads(text)
    except json.JSONDecodeError as err:
        raise LibraryError(f"Not saved: this is not valid JSON ({err}).") from None
    try:
        (data_dir() / filename).write_text(text, encoding="utf-8")
    except OSError as err:
        raise LibraryError(f"Could not write {filename}: {err}") from None


# ---------------------------------------------------------------- convenient accessors
def cities() -> dict:
    return load_json("climate_utah.json")["cities"]


def ventilation_rates(building_type: str) -> dict:
    """Space type name -> rate row, for Residential or Commercial."""
    return load_json("ventilation_rates.json")[building_type]


def assemblies(kind=None) -> list:
    items = load_json("assemblies.json")["assemblies"]
    return [a for a in items if kind is None or a["kind"] == kind]


def solar_defaults() -> dict:
    return load_json("solar_factors.json")


def code_table() -> dict:
    return load_json("code_minimums.json")


def sizing_limits() -> dict:
    return load_json("sizing_limits.json")


# ---------------------------------------------------------------- building projects
def new_project(building_type: str = "Residential") -> Project:
    """A blank project filled with the library's solar defaults."""
    project = Project(building_type=building_type)
    try:
        solar = solar_defaults()
        project.solar_factors = {d: float(v) for d, v in solar["solar_factors_btuh_per_ft2"].items()}
        project.shade_coefficient = float(solar["shade_coefficient"])
        project.people_btuh = float(solar["people_btuh"])
        project.max_velocity_fpm = 900.0 if building_type == "Residential" else 1500.0
    except (LibraryError, KeyError, ValueError):
        pass                                      # fall back to the dataclass defaults
    return project


def apply_city(project: Project, city_name: str) -> bool:
    """Copy a city's elevation, zone and design temperatures into the project. False if unknown."""
    city = cities().get(city_name)
    if not city:
        return False
    project.city = city_name
    project.elevation_ft = float(city["elevation_ft"])
    project.climate_zone = str(city["zone"])
    project.outdoor_heat_f = float(city["outdoor_heat_f"])
    project.outdoor_cool_f = float(city["outdoor_cool_f"])
    project.indoor_heat_f = float(city["indoor_heat_f"])
    project.indoor_cool_f = float(city["indoor_cool_f"])
    return True


def switch_building_type(project: Project, new_type: str) -> list:
    """Flip Residential <-> Commercial, keeping every number the user typed (test B11).

    Only the things that depend on the type change: the ventilation table, code table, sizing
    limits and the wall types. Returns plain-English notes for rooms whose space type or wall
    type had to be swapped, so the UI can tell the user.
    """
    if new_type not in BUILDING_TYPES:
        raise ValueError(f"Unknown building type '{new_type}'.")
    notes = []
    rates = ventilation_rates(new_type)
    default_space = next(iter(rates))
    for room in project.rooms:
        if room.space_type not in rates:
            notes.append(f"Room '{room.name}': space type '{room.space_type}' is not used for {new_type} "
                         f"buildings; changed to '{default_space}'.")
            room.space_type = default_space
        new_wall = normalize_wall_type(room.wall_type, new_type)
        if new_wall != room.wall_type:
            notes.append(f"Room '{room.name}': wall type '{room.wall_type}' became '{new_wall}'.")
            room.wall_type = new_wall
    project.building_type = new_type
    project.max_velocity_fpm = 900.0 if new_type == "Residential" else 1500.0
    return notes
