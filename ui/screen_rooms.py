"""screen_rooms.py - Screen 2: add, edit, duplicate and delete rooms.

Left: the list of rooms. Right: the editor for the selected room.
While you type, valid numbers are copied into the project and the loads recalculate (quietly).
Red messages appear when you press Enter, leave a box, or move to another room.
"""

from __future__ import annotations

import copy

import customtkinter as ctk

from hvac import library
from hvac.models import OA_MODES, WALL_TYPES, Room, normalize_wall_type

from .widgets import (ERROR, MUTED, Banner, DataTable, Form, NumberField, Screen, card, screen_header)

OA_LABELS = {"cfm": "Fixed CFM", "per_person": "CFM per person", "ach": "Air changes per hour (ACH)",
             "code": "Code minimum (from IMC table)"}
OA_UNITS = {"cfm": "CFM", "per_person": "CFM/person", "ach": "ACH", "code": ""}
WALL_LABELS = {"wood": "Wood frame", "mass": "Mass (concrete / masonry)", "metal_building": "Metal building",
               "steel_framed": "Steel framed", "wood_framed": "Wood framed"}
PICK = "Pick an assembly..."


class RoomsScreen(Screen):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.index = None                 # which room is open in the editor
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        screen_header_frame = ctk.CTkFrame(self, fg_color="transparent")
        screen_header_frame.grid(row=0, column=0, columnspan=2, sticky="ew")
        screen_header(screen_header_frame, "Rooms",
                      "One entry per room or zone. U-values in Btu/h-ft²-°F, areas in ft².")

        # ------------------------------------------------------------ left: list
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=1, column=0, sticky="ns", padx=(0, 12))
        self.table = DataTable(left, [("name", "Room", 150, "w"), ("area", "ft²", 60, "e")], height=14,
                               on_select=self._selected)
        self.table.pack(fill="y", expand=True)
        btns = ctk.CTkFrame(left, fg_color="transparent")
        btns.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(btns, text="+ Add", width=64, command=self._add).pack(side="left", padx=(0, 4))
        ctk.CTkButton(btns, text="Duplicate", width=76, fg_color="#5f6368", hover_color="#4a4d51",
                      command=self._duplicate).pack(side="left", padx=(0, 4))
        ctk.CTkButton(btns, text="Delete", width=64, fg_color="#b3261e", hover_color="#8c1d18",
                      command=self._delete).pack(side="left")

        # ------------------------------------------------------------ right: editor
        self.right = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.right.grid(row=1, column=1, sticky="nsew")
        self.banner = Banner(self.right)
        self.banner.pack(fill="x", pady=(0, 6))
        self.empty_label = ctk.CTkLabel(self.right, text="No rooms yet. Click \"+ Add\" to create the first room.",
                                        text_color=MUTED)
        self.editor = ctk.CTkFrame(self.right, fg_color="transparent")
        self.form = Form()
        self._build_editor(self.editor)

    # ---------------------------------------------------------------- building the editor
    def _num(self, parent, key, label, unit, row, col, **opts):
        f = self.form.add(key, NumberField(parent, label, unit, 0, width=90, **opts))
        f.grid(row=row, column=col, sticky="w", padx=(0, 16), pady=(0, 4))
        f.bind_edit(on_edit=self._edited, on_commit=self._committed)
        return f

    def _build_editor(self, parent):
        # ---- identity ----
        c = card(parent, "Room")
        c.pack(fill="x", pady=4)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkLabel(g, text="Name", font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w")
        self.name_entry = ctk.CTkEntry(g, width=170)
        self.name_entry.grid(row=1, column=0, sticky="w", padx=(0, 16), pady=(0, 4))
        self.name_entry.bind("<KeyRelease>", lambda _e: self._edited())
        self.name_entry.bind("<FocusOut>", lambda _e: self._committed())
        ctk.CTkLabel(g, text="Space type (sets code ventilation)", font=ctk.CTkFont(size=12)).grid(
            row=0, column=1, sticky="w")
        self.space_menu = ctk.CTkOptionMenu(g, values=["-"], width=220, command=lambda _v: self._edited())
        self.space_menu.grid(row=1, column=1, sticky="w", padx=(0, 16), pady=(0, 4))
        self._num(g, "floor_area", "Floor area", "ft²", 2, 0, positive=True, maximum=5_000_000)
        self._num(g, "ceiling_height", "Ceiling height", "ft", 2, 1, positive=True, maximum=200)
        self._num(g, "occupants", "Occupants", "people", 2, 2, minimum=0, maximum=100000)

        # ---- envelope ----
        c = card(parent, "Envelope (area, U-value, and an optional pick from the assembly library)")
        c.pack(fill="x", pady=4)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 8))
        self.assembly_menus = {}
        for r, (kind, label, area_key, u_key) in enumerate((
                ("roof", "Roof", "roof_area", "roof_u"), ("wall", "Walls", "wall_area", "wall_u"),
                ("window", "Windows (total)", "window_area", "window_u"), ("door", "Doors", "door_area", "door_u"))):
            self._num(g, area_key, f"{label} area", "ft²", r, 0, minimum=0, maximum=5_000_000)
            self._num(g, u_key, f"{label} U", "", r, 1, minimum=0, maximum=20)
            menu = ctk.CTkOptionMenu(g, values=[PICK], width=210, command=lambda v, k=kind, uk=u_key: self._pick(k, uk, v))
            menu.grid(row=r, column=2, sticky="sw", padx=(0, 16), pady=(0, 8))
            self.assembly_menus[kind] = menu
            if kind == "wall":
                ctk.CTkLabel(g, text="Wall construction", font=ctk.CTkFont(size=12)).grid(row=r, column=3, sticky="nw")
                self.wall_type_menu = ctk.CTkOptionMenu(g, values=["wood"], width=190,
                                                        command=lambda _v: self._edited())
                self.wall_type_menu.grid(row=r, column=3, sticky="sw", pady=(0, 8))

        # ---- solar ----
        c = card(parent, "Windows by direction (for solar gain; should add up to the window total)")
        c.pack(fill="x", pady=4)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 8))
        self._num(g, "north_window", "North", "ft²", 0, 0, minimum=0, maximum=5_000_000)
        self._num(g, "south_window", "South", "ft²", 0, 1, minimum=0, maximum=5_000_000)
        self._num(g, "east_window", "East", "ft²", 0, 2, minimum=0, maximum=5_000_000)
        self._num(g, "west_window", "West", "ft²", 0, 3, minimum=0, maximum=5_000_000)
        self._num(g, "shade", "Shade coefficient (blank = project default)", "", 1, 0, allow_blank=True,
                  minimum=0, maximum=1)

        # ---- internal gains and outdoor air ----
        c = card(parent, "Internal gains and outdoor air")
        c.pack(fill="x", pady=4)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 4))
        self._num(g, "lights_w", "Lighting", "W", 0, 0, minimum=0, maximum=10_000_000)
        self._num(g, "equip_w", "Equipment", "W", 0, 1, minimum=0, maximum=10_000_000)
        ctk.CTkLabel(g, text="Outdoor air method", font=ctk.CTkFont(size=12)).grid(row=1, column=0, sticky="w")
        self.oa_menu = ctk.CTkOptionMenu(g, values=[OA_LABELS[m] for m in OA_MODES], width=230,
                                         command=lambda _v: self._oa_mode_changed())
        self.oa_menu.grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 4))
        self._num(g, "oa_value", "Outdoor air amount", "CFM", 1, 2, minimum=0, maximum=10_000_000)
        self.oa_note = ctk.CTkLabel(c, text="", text_color=MUTED, anchor="w", justify="left",
                                    font=ctk.CTkFont(size=12))
        self.oa_note.pack(anchor="w", padx=12, pady=(0, 8))

        # ---- live result ----
        c = card(parent, "This room's calculated load")
        c.pack(fill="x", pady=4)
        self.preview = ctk.CTkLabel(c, text="", anchor="w", justify="left", font=ctk.CTkFont(size=13))
        self.preview.pack(anchor="w", padx=12, pady=(0, 10))

    # ---------------------------------------------------------------- project -> widgets
    def refresh(self) -> None:
        p = self.app.project
        try:
            spaces = list(library.ventilation_rates(p.building_type).keys())
        except library.LibraryError as err:
            spaces = ["-"]
            self.banner.show(str(err), "error")
        self.space_menu.configure(values=spaces)
        walls = [WALL_LABELS[w] for w in WALL_TYPES[p.building_type]]
        self.wall_type_menu.configure(values=walls)
        try:
            for kind, menu in self.assembly_menus.items():
                menu.configure(values=[PICK] + [f"{a['name']} (U {a['u']:g})" for a in library.assemblies(kind)])
                menu.set(PICK)
        except library.LibraryError:
            pass
        if self.index is None or self.index >= len(p.rooms):
            self.index = 0 if p.rooms else None
        self._refresh_list()
        self._load_room()

    def _refresh_list(self) -> None:
        rooms = self.app.project.rooms
        self.table.set_rows([(r.name, f"{r.floor_area:,.0f}") for r in rooms])
        if self.index is not None:
            self.table.select(self.index)

    def _load_room(self) -> None:
        """Fill the editor with the room at self.index (or show the empty message)."""
        rooms = self.app.project.rooms
        if self.index is None or not rooms:
            self.editor.pack_forget()
            self.empty_label.pack(pady=40)
            return
        self.empty_label.pack_forget()
        self.editor.pack(fill="x")
        room = rooms[self.index]
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, room.name)
        spaces = self.space_menu.cget("values")
        self.space_menu.set(room.space_type if room.space_type in spaces else spaces[0])
        wall_label = WALL_LABELS.get(room.wall_type, room.wall_type)
        self.wall_type_menu.set(wall_label if wall_label in self.wall_type_menu.cget("values")
                                else self.wall_type_menu.cget("values")[0])
        self.form.load(room)
        self.oa_menu.set(OA_LABELS.get(room.oa_mode, OA_LABELS["cfm"]))
        self._oa_mode_changed(from_load=True)
        for menu in self.assembly_menus.values():
            menu.set(PICK)
        self.form.clear_errors()
        self._update_preview()

    # ---------------------------------------------------------------- widgets -> project
    def _selected_oa_mode(self) -> str:
        label = self.oa_menu.get()
        return next((m for m, text in OA_LABELS.items() if text == label), "cfm")

    def _selected_wall_type(self) -> str:
        label = self.wall_type_menu.get()
        types = WALL_TYPES[self.app.project.building_type]
        return next((w for w in types if WALL_LABELS[w] == label), types[0])

    def commit(self, show: bool = True) -> bool:
        """Copy the editor into the selected room. False (room untouched) if any box is invalid."""
        if self.index is None or self.index >= len(self.app.project.rooms):
            return True
        room = self.app.project.rooms[self.index]
        values, ok = self.form.read(show)
        name = self.name_entry.get().strip()
        if not name:
            ok = False
            if show:
                self.banner.show("Give the room a name.", "error")
        if not ok:
            return False
        old_name = room.name
        self.form.apply(room, values)
        room.name = name
        room.space_type = self.space_menu.get()
        room.wall_type = self._selected_wall_type()
        room.oa_mode = self._selected_oa_mode()
        if name != old_name:                           # keep duct segments pointing at the renamed room
            for seg in self.app.project.segments:
                seg.rooms = [name if r == old_name else r for r in seg.rooms]
        return True

    # ---------------------------------------------------------------- events
    def _edited(self) -> None:
        if self.commit(show=False):
            self.app.recalculate()
            self._refresh_list_keep()
        self._update_preview()

    def _committed(self) -> None:
        self.commit(show=True)
        self.app.recalculate(mark=False)
        self._refresh_list_keep()
        self._update_preview()

    def _refresh_list_keep(self) -> None:
        """Update the list text while typing. Re-selecting the same row is ignored by _selected()."""
        self._refresh_list()

    def _selected(self, idx) -> None:
        if idx is None or idx == self.index:
            return
        if not self.commit(show=True):                 # do not leave a room that has red boxes
            self.banner.show("Fix the red boxes (or give the room a name) before opening another room.", "error")
            self.table.select(self.index)
            return
        self.banner.hide()
        self.app.recalculate(mark=False)
        self.index = idx
        self._load_room()

    def _pick(self, kind, u_key, value) -> None:
        """Assembly drop-down: copy the chosen assembly's U-value into the U box."""
        if value == PICK:
            return
        for a in library.assemblies(kind):
            if f"{a['name']} (U {a['u']:g})" == value:
                self.form.fields[u_key].set(a["u"])
        self._edited()

    def _oa_mode_changed(self, from_load: bool = False) -> None:
        mode = self._selected_oa_mode()
        field = self.form.fields["oa_value"]
        field.unit.configure(text=OA_UNITS[mode])
        field.set_enabled(mode != "code")
        notes = {
            "cfm": "Heating adds K × CFM × ΔT for this air. Cooling never includes outdoor air.",
            "per_person": "CFM per person × occupants, then heated like any outdoor air (heating only).",
            "ach": "CFM = ACH × room volume / 60, then heated (heating only).",
            "code": "Uses the IMC ventilation table for the space type above (people and floor area). Heating only.",
        }
        self.oa_note.configure(text=notes[mode])
        if not from_load:
            self._edited()

    def _add(self) -> None:
        if self.index is not None and not self.commit(show=True):
            self.banner.show("Fix the red boxes before adding another room.", "error")
            return
        p = self.app.project
        try:
            space = next(iter(library.ventilation_rates(p.building_type)))
        except (library.LibraryError, StopIteration):
            space = "Office space"
        number = len(p.rooms) + 1
        existing = set(p.room_names())
        while f"Room {number}" in existing:
            number += 1
        p.rooms.append(Room(name=f"Room {number}", space_type=space, wall_type=WALL_TYPES[p.building_type][0]))
        self.index = len(p.rooms) - 1
        self.banner.hide()
        self.app.recalculate()
        self._refresh_list()
        self._load_room()

    def _duplicate(self) -> None:
        if self.index is None or not self.commit(show=True):
            return
        p = self.app.project
        clone = copy.deepcopy(p.rooms[self.index])
        base, existing = clone.name, set(p.room_names())

        def candidate(n):                              # "Office copy", "Office copy 2", ...
            return f"{base} copy" if n == 1 else f"{base} copy {n}"
        n = 1
        while candidate(n) in existing:
            n += 1
        clone.name = candidate(n)
        p.rooms.insert(self.index + 1, clone)
        self.index += 1
        self.app.recalculate()
        self._refresh_list()
        self._load_room()

    def _delete(self) -> None:
        if self.index is None:
            return
        p = self.app.project
        gone = p.rooms.pop(self.index)
        for seg in p.segments:                         # a deleted room can no longer be served by a duct
            seg.rooms = [r for r in seg.rooms if r != gone.name]
        self.index = min(self.index, len(p.rooms) - 1) if p.rooms else None
        self.banner.hide()
        self.app.recalculate()
        self._refresh_list()
        self._load_room()

    # ---------------------------------------------------------------- live preview
    def _update_preview(self) -> None:
        """Show this room's issues (errors first) and its loads from the last calculation."""
        p, b = self.app.project, self.app.building
        if self.index is None or self.index >= len(p.rooms):
            return
        room = p.rooms[self.index]
        mine = [i for i in self.app.issues if i.where == f"Room '{room.name}'" or i.where == "Rooms"]
        errors = [i for i in mine if i.level == "error"]
        warns = [i for i in mine if i.level == "warning"]
        if errors:
            self.banner.show([i.message for i in errors], "error")
        elif warns:
            self.banner.show([i.message for i in warns], "warning")
        else:
            self.banner.hide()
        if b is None:
            self.preview.configure(text="Fix the problems above (and on other screens) to see this room's load.")
            return
        r = next((x for x in b.rooms if x.name == room.name), None)
        if r is None:
            self.preview.configure(text="")
            return
        self.preview.configure(
            text=(f"Heating {r.heating_total:,.0f} Btu/h  (airflow {r.heating_cfm:,.0f} CFM)\n"
                  f"Cooling {r.cooling_total:,.0f} Btu/h = {r.cooling_tons:.2f} tons  (airflow {r.cooling_cfm:,.0f} CFM)\n"
                  f"Design airflow {r.design_cfm:,.0f} CFM, outdoor air {r.oa_cfm:,.1f} CFM"))
