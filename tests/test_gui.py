"""GUI tests (G1-G12): drive the real window the way a user would, inside a virtual display.

These need a display. On a machine without one (or without tkinter) they are skipped, so the
engine tests still run anywhere.  On Linux:   xvfb-run -a python -m pytest tests/test_gui.py
"""

import json
import os
import shutil
import sys
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
pytest.importorskip("customtkinter")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    pytest.skip("no display available (run under xvfb-run)", allow_module_level=True)

from hvac import library                                  # noqa: E402
from hvac.project_io import load_project                  # noqa: E402
from ui import main_window                                # noqa: E402
from ui.main_window import EXAMPLE, HVACApp               # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def app():
    window = HVACApp()
    window.geometry("1260x820+0+0")
    window.update()
    yield window
    window.destroy()


@pytest.fixture(autouse=True)
def fresh(app, monkeypatch):
    """Every test starts from a blank residential project, and message boxes never block."""
    app._adopt(library.new_project("Residential"), None)
    shown = []
    monkeypatch.setattr(main_window.messagebox, "showerror", lambda *a, **k: shown.append(("error", a)))
    monkeypatch.setattr(main_window.messagebox, "showwarning", lambda *a, **k: shown.append(("warning", a)))
    monkeypatch.setattr(main_window.messagebox, "askyesnocancel", lambda *a, **k: False)
    app.shown = shown
    return app


def type_into(field, text):
    """Type text into a NumberField's box, as a user would."""
    field.entry.delete(0, "end")
    field.entry.insert(0, text)


def add_room(app, name="Test room"):
    """Go to Rooms, add a room, and fill in a simple, valid set of numbers."""
    assert app.show("rooms")
    rooms = app.screens["rooms"]
    rooms._add()
    rooms.name_entry.delete(0, "end")
    rooms.name_entry.insert(0, name)
    for key, value in {"floor_area": "400", "ceiling_height": "9", "occupants": "4", "roof_area": "400",
                       "roof_u": "0.03", "wall_area": "500", "wall_u": "0.06", "window_area": "60",
                       "window_u": "0.35", "south_window": "60", "oa_value": "40"}.items():
        type_into(rooms.form.fields[key], value)
    rooms._edited()
    app.update()
    return rooms


def test_G1_new_room_gives_a_load(app):
    assert app.building is None                      # a blank project has no rooms, so no results
    add_room(app)
    assert app.building is not None
    assert app.building.heating_total > 0 and app.building.cooling_total > 0
    assert "Heating" in app.status.cget("text")


def test_G2_changing_elevation_recalculates_everything(app):
    add_room(app)
    assert app.show("setup")
    setup = app.screens["setup"]
    type_into(setup.form.fields["elevation_ft"], "0")
    setup._edited()
    sea_level = app.building.heating_total
    type_into(setup.form.fields["elevation_ft"], "9000")
    setup._edited()
    assert app.project.elevation_ft == 9000
    assert app.building.heating_total < sea_level       # thinner air carries less heat per CFM
    assert "K 0." in app.status.cget("text")


def test_G3_bad_text_shows_an_error_and_keeps_the_old_value(app):
    rooms = add_room(app)
    field = rooms.form.fields["floor_area"]
    type_into(field, "abc")
    assert rooms.commit(show=True) is False
    assert field.message.winfo_manager() != ""          # the red message is on screen
    assert "not a number" in field.message.cget("text")
    assert app.project.rooms[0].floor_area == 400       # unchanged


def test_G4_cannot_leave_a_screen_with_red_boxes(app):
    rooms = add_room(app)
    type_into(rooms.form.fields["floor_area"], "-5")
    assert app.show("results") is False
    assert app.current == "rooms"


def test_G5_renaming_a_room_keeps_the_duct_layout_connected(app):
    rooms = add_room(app, "Kitchen")
    app.show("duct")
    app.screens["duct"]._auto_layout()
    assert any("Kitchen" in s.rooms for s in app.project.segments)
    app.show("rooms")
    rooms.name_entry.delete(0, "end")
    rooms.name_entry.insert(0, "Galley")
    rooms._edited()
    assert any("Galley" in s.rooms for s in app.project.segments)
    assert not any("Kitchen" in s.rooms for s in app.project.segments)
    assert app.building is not None                      # still valid after the rename


def test_G6_switching_building_type_keeps_the_numbers(app):
    add_room(app)
    app.show("setup")
    before = app.project.rooms[0].floor_area
    setup = app.screens["setup"]
    setup.type_buttons.set("Commercial")
    setup._type_changed("Commercial")
    assert app.project.building_type == "Commercial"
    assert app.project.rooms[0].floor_area == before
    assert app.project.rooms[0].wall_type in ("mass", "metal_building", "steel_framed", "wood_framed")
    assert app.building is not None


def test_G7_save_then_open_gives_the_same_project(app, tmp_path):
    add_room(app)
    path = str(tmp_path / "a.hvac.json")
    assert app._write(path)
    saved = app.project.to_dict()
    app._adopt(library.new_project("Commercial"), None)
    assert app._open_path(path)
    assert app.project.to_dict() == saved
    assert app.dirty is False


def test_G8_opening_a_corrupt_file_keeps_the_current_project(app, tmp_path):
    add_room(app)
    bad = tmp_path / "bad.hvac.json"
    bad.write_text("{not json", encoding="utf-8")
    before = app.project.to_dict()
    assert app._open_path(str(bad)) is False
    assert app.project.to_dict() == before
    assert app.shown and app.shown[0][0] == "error"


def test_G9_exports_are_written(app, tmp_path):
    from hvac.reports import export_csv, export_text
    app._open_path(str(EXAMPLE))
    text = app.report_text()
    assert "BUILDING TOTAL" in text and "DUCT SCHEDULE" in text
    export_text(str(tmp_path / "r.txt"), text)
    export_csv(app.project, app.building, str(tmp_path / "r.csv"))
    assert (tmp_path / "r.txt").stat().st_size > 0 and (tmp_path / "r.csv").stat().st_size > 0


def test_G10_check_mode_panels(app):
    app.show("check")
    check = app.screens["check"]
    type_into(check.duct_cfm, "3000")                    # far too much air for an 8 in. duct
    check.run_duct()
    assert check.duct_out.cget("text").startswith("FAIL")
    type_into(check.duct_cfm, "100")
    check.run_duct()
    assert check.duct_out.cget("text").startswith("PASS")
    check.run_max()
    assert "CFM" in check.max_out.cget("text")
    type_into(check.tons, "0")
    check.run_equipment()
    assert "greater than zero" in check.tons.message.cget("text")      # red message under the box
    assert check.eq_out.cget("text") == "Fix the red boxes."
    type_into(check.tons, "3")
    check.run_equipment()
    assert "Btu/h can move" in check.eq_out.cget("text")


def test_G11_missing_code_values_give_a_message_not_a_crash(app):
    app._open_path(str(EXAMPLE))                          # commercial: opaque code values are not entered
    app.show("code")
    code = app.screens["code"]
    assert code.banner.label.cget("text") != ""
    assert "not entered" in code.banner.label.cget("text")
    assert app.recommendation is not None                 # the as-designed recommendation still works


def test_G12_library_editor_refuses_invalid_json(app, tmp_path, monkeypatch):
    data = tmp_path / "data"
    shutil.copytree(ROOT / "data", data)
    monkeypatch.setenv("HVAC_DATA_DIR", str(data))
    editor = main_window.dialogs.LibraryEditor(app, "Sizing limits")
    editor.update()
    original = (data / "sizing_limits.json").read_text(encoding="utf-8")
    editor.text.delete("1.0", "end")
    editor.text.insert("1.0", "{ this is not json")
    editor._save()
    assert "not valid JSON" in editor.message.cget("text")
    assert (data / "sizing_limits.json").read_text(encoding="utf-8") == original   # file untouched
    editor.text.delete("1.0", "end")
    editor.text.insert("1.0", json.dumps(json.loads(original)))
    editor._save()
    assert "Saved" in editor.message.cget("text")
    editor.destroy()


def test_G13_looking_at_screens_does_not_mark_the_project_unsaved(app):
    app._open_path(str(EXAMPLE))
    assert app.dirty is False
    for name in ("rooms", "results", "duct", "code", "check", "setup"):
        assert app.show(name)
    assert app.dirty is False
    assert "*" not in app.title()
