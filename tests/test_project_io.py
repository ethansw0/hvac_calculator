"""Saving and loading projects, including B9 (empty, corrupt or hand-edited files)."""

import json

import pytest

from hvac.loads import calculate_building
from hvac.models import DuctSegment
from hvac.project_io import FORMAT_NAME, ProjectFileError, load_project, save_project
from conftest import course_project, course_room_1, course_room_2


def sample():
    project = course_project(course_room_1(), course_room_2())
    project.segments = [DuctSegment("Trunk", "", [], 20), DuctSegment("A", "Trunk", ["Executive"], 10)]
    project.k_override = 0.91
    return project


def test_saved_project_reloads_with_identical_results(tmp_path):
    path = str(tmp_path / "p.hvac.json")
    original = sample()
    save_project(original, path)
    loaded = load_project(path)
    assert loaded.to_dict() == original.to_dict()
    a, b = calculate_building(original), calculate_building(loaded)
    assert a.heating_total == b.heating_total and a.cooling_total == b.cooling_total
    assert [r.design_cfm for r in a.rooms] == [r.design_cfm for r in b.rooms]


def test_save_leaves_no_temp_file_behind(tmp_path):
    save_project(sample(), str(tmp_path / "p.hvac.json"))
    assert [p.name for p in tmp_path.iterdir()] == ["p.hvac.json"]


def write(tmp_path, content, mode="w"):
    path = tmp_path / "bad.hvac.json"
    if mode == "wb":
        path.write_bytes(content)
    else:
        path.write_text(content)
    return str(path)


@pytest.mark.parametrize("content", [
    "",                                                # empty
    "   \n",                                           # only whitespace
    "this is not json",                                # corrupt
    '{"format": "hvac-calculator-project", "proje',    # cut off in the middle
    "[1, 2, 3]",                                       # JSON but the wrong shape
    '{"format": "something-else", "project": {}}',     # some other app's file
    json.dumps({"format": FORMAT_NAME, "version": 99, "project": {}}),            # from the future
    json.dumps({"format": FORMAT_NAME, "version": 1, "project": []}),            # project is not an object
    json.dumps({"format": FORMAT_NAME, "version": 1, "project": {"elevation_ft": "high"}}),   # wrong type
    json.dumps({"format": FORMAT_NAME, "version": 1, "project": {"rooms": [{"floor_area": "big"}]}}),
    json.dumps({"format": FORMAT_NAME, "version": 1, "project": {"rooms": "none"}}),
    json.dumps({"format": FORMAT_NAME, "version": 1, "project": {"solar_factors": {"N": "x"}}}),
    json.dumps({"format": FORMAT_NAME, "version": 1, "project": {"segments": [{"rooms": "A"}]}}),
])
def test_B9_bad_files_raise_a_friendly_error_not_a_crash(tmp_path, content):
    with pytest.raises(ProjectFileError):
        load_project(write(tmp_path, content))


def test_B9_binary_file_is_rejected(tmp_path):
    with pytest.raises(ProjectFileError):
        load_project(write(tmp_path, b"\xff\xfe\x00\x01\x80", mode="wb"))


def test_B9_missing_file_is_rejected(tmp_path):
    with pytest.raises(ProjectFileError, match="Could not open"):
        load_project(str(tmp_path / "nope.hvac.json"))


def test_B9_current_project_is_untouched_when_a_load_fails(tmp_path):
    current = sample()
    snapshot = current.to_dict()
    with pytest.raises(ProjectFileError):
        load_project(write(tmp_path, "garbage"))
    assert current.to_dict() == snapshot


def test_hand_edited_file_with_unknown_extra_keys_still_loads(tmp_path):
    path = tmp_path / "p.hvac.json"
    save_project(sample(), str(path))
    data = json.loads(path.read_text())
    data["project"]["note_from_a_human"] = "hello"
    data["project"]["rooms"][0]["sticky_note"] = "extra"
    path.write_text(json.dumps(data))
    assert load_project(str(path)).rooms[0].name == "Executive"
