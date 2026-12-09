"""project_io.py - save and load a project as a JSON file (validation test B9).

Loading never crashes the app: a missing, empty, corrupt or hand-edited file raises
ProjectFileError with a readable message, and the caller keeps the project it already had.
"""

from __future__ import annotations

import json
import os

from .models import Project

FORMAT_NAME = "hvac-calculator-project"
FORMAT_VERSION = 1
EXTENSION = ".hvac.json"


class ProjectFileError(Exception):
    """The file could not be read as a project."""


def save_project(project: Project, path: str) -> None:
    """Write the project to `path` (writes a temp file first so a crash cannot leave half a file)."""
    payload = {"format": FORMAT_NAME, "version": FORMAT_VERSION, "project": project.to_dict()}
    tmp = f"{path}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        os.replace(tmp, path)
    except OSError as err:
        raise ProjectFileError(f"Could not save the file: {err}") from None


def load_project(path: str) -> Project:
    """Read a project file. Raises ProjectFileError (never anything else) when it is not usable."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError as err:
        raise ProjectFileError(f"Could not open the file: {err}") from None
    except UnicodeDecodeError:
        raise ProjectFileError("The file is not a text file, so it cannot be a project.") from None
    if not text.strip():
        raise ProjectFileError("The file is empty.")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as err:
        raise ProjectFileError(f"The file is damaged or is not a project file ({err}).") from None
    if not isinstance(payload, dict) or payload.get("format") != FORMAT_NAME:
        raise ProjectFileError("This is not an HVAC Calculator project file.")
    if payload.get("version", 0) > FORMAT_VERSION:
        raise ProjectFileError("This project was saved by a newer version of the app.")
    try:
        return Project.from_dict(payload.get("project", {}))
    except (ValueError, KeyError, TypeError) as err:
        raise ProjectFileError(f"The project data is invalid: {err}") from None
