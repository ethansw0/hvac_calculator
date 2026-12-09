"""screen_duct.py - Screen 4: describe the duct tree and size every segment (equal-friction method).

A segment is one piece of duct. Each segment names its parent (the piece upstream of it) and the
rooms it serves directly. The airflow in a segment is its own rooms plus everything downstream.
The CFM per room comes from the load results, so changing a room or the elevation re-sizes the ducts.
"""

from __future__ import annotations

import customtkinter as ctk

from hvac.ducts import DuctLayoutError, size_segments
from hvac.models import DuctSegment

from .widgets import (MUTED, Banner, DataTable, Form, NumberField, Screen, card, read_only_text, screen_header,
                      set_text)

NO_PARENT = "(none: starts at the equipment)"


class DuctScreen(Screen):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.index = None
        self.results = []
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        screen_header(body, "Duct sizing",
                      "Equal-friction method. Airflow comes from the room loads, so it updates when they change.")
        self.banner = Banner(body)
        self.banner.pack(fill="x", pady=(0, 6))

        # ---- sizing limits ----
        c = card(body, "Sizing limits")
        c.pack(fill="x", pady=4)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 8))
        self.limits = Form()
        for i, (key, label, unit, opts) in enumerate((
                ("friction_rate", "Friction rate", "in. w.g. per 100 ft", dict(positive=True, maximum=2)),
                ("max_velocity_fpm", "Maximum velocity", "fpm", dict(positive=True, maximum=5000)),
                ("max_aspect_ratio", "Maximum rectangular aspect ratio", "", dict(minimum=1, maximum=20)))):
            f = self.limits.add(key, NumberField(g, label, unit, 0, **opts))
            f.grid(row=0, column=i, sticky="w", padx=(0, 20))
            f.bind_edit(on_edit=self._limits_edited, on_commit=self._limits_committed)

        # ---- segment list and editor ----
        c = card(body, "Duct layout")
        c.pack(fill="x", pady=4)
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 10))
        row.columnconfigure(1, weight=1)
        left = ctk.CTkFrame(row, fg_color="transparent")
        left.grid(row=0, column=0, sticky="n", padx=(0, 14))
        self.seg_table = DataTable(left, [("name", "Segment", 165, "w"), ("parent", "Parent", 110, "w"),
                                          ("len", "ft", 40, "e")], height=7, on_select=self._seg_selected)
        self.seg_table.pack()
        b = ctk.CTkFrame(left, fg_color="transparent")
        b.pack(fill="x", pady=(8, 0))
        ctk.CTkButton(b, text="+ Add", width=60, command=self._add).pack(side="left", padx=(0, 4))
        ctk.CTkButton(b, text="Delete", width=60, fg_color="#b3261e", hover_color="#8c1d18",
                      command=self._delete).pack(side="left", padx=(0, 4))
        ctk.CTkButton(b, text="Auto layout", width=90, fg_color="#5f6368", hover_color="#4a4d51",
                      command=self._auto_layout).pack(side="left")

        self.editor = ctk.CTkFrame(row, fg_color="transparent")
        self.editor.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(self.editor, text="Segment name", font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w")
        self.name_entry = ctk.CTkEntry(self.editor, width=170)
        self.name_entry.grid(row=1, column=0, sticky="w", padx=(0, 16), pady=(0, 6))
        self.name_entry.bind("<KeyRelease>", lambda _e: self._seg_edited())
        ctk.CTkLabel(self.editor, text="Parent segment", font=ctk.CTkFont(size=12)).grid(row=0, column=1, sticky="w")
        self.parent_menu = ctk.CTkOptionMenu(self.editor, values=[NO_PARENT], width=220,
                                             command=lambda _v: self._seg_edited())
        self.parent_menu.grid(row=1, column=1, sticky="w", padx=(0, 16), pady=(0, 6))
        self.len_field = NumberField(self.editor, "Length", "ft", 0, minimum=0, maximum=10000, width=80)
        self.len_field.grid(row=0, column=2, rowspan=2, sticky="w")
        self.len_field.bind_edit(on_edit=self._seg_edited, on_commit=self._seg_edited)
        ctk.CTkLabel(self.editor, text="Rooms served directly by this segment (a room belongs to one segment; "
                     "ticking it here moves it)", text_color=MUTED, font=ctk.CTkFont(size=12)).grid(
            row=2, column=0, columnspan=3, sticky="w")
        self.room_box = ctk.CTkScrollableFrame(self.editor, height=110, fg_color="white")
        self.room_box.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        self.room_checks = {}

        # ---- results ----
        c = card(body, "Duct schedule")
        c.pack(fill="x", pady=4)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(0, 6))
        ctk.CTkButton(top, text="Size ducts", width=110, command=self.calculate).pack(side="left")
        self.status = ctk.CTkLabel(top, text="", text_color=MUTED, font=ctk.CTkFont(size=12))
        self.status.pack(side="left", padx=12)
        self.sched = DataTable(c, [("seg", "Segment", 130, "w"), ("cfm", "CFM", 70, "e"),
                                   ("calc", "Calc. dia (in)", 90, "e"), ("nom", "Round (in)", 80, "e"),
                                   ("vel", "Velocity (fpm)", 100, "e"), ("fric", "Friction (in. w.g./100 ft)", 160, "e"),
                                   ("loss", "Loss over length (in. w.g.)", 170, "e"), ("ok", "Velocity", 80, "center")],
                               height=7, on_select=self._sched_selected)
        self.sched.pack(fill="x", padx=12, pady=(0, 6))
        self.rect_text = read_only_text(c, height=90, mono=False)
        self.rect_text.pack(fill="x", padx=12, pady=(0, 10))

    # ---------------------------------------------------------------- refresh
    def refresh(self) -> None:
        self.limits.load(self.app.project)
        self.limits.clear_errors()
        if self.index is None or self.index >= len(self.app.project.segments):
            self.index = 0 if self.app.project.segments else None
        self._refresh_list()
        self._load_segment()
        self.calculate()

    def _refresh_list(self) -> None:
        segs = self.app.project.segments
        self.seg_table.set_rows([(s.name, s.parent or "-", f"{s.length_ft:g}") for s in segs])
        if self.index is not None:
            self.seg_table.select(self.index)

    def _load_segment(self) -> None:
        p = self.app.project
        for w in self.room_box.winfo_children():
            w.destroy()
        self.room_checks = {}
        if self.index is None or self.index >= len(p.segments):
            self.name_entry.delete(0, "end")
            self.parent_menu.configure(values=[NO_PARENT])
            self.parent_menu.set(NO_PARENT)
            self.len_field.set(0)
            ctk.CTkLabel(self.room_box, text="Add a segment, or press \"Auto layout\".", text_color=MUTED).pack(pady=10)
            return
        seg = p.segments[self.index]
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, seg.name)
        others = [s.name for i, s in enumerate(p.segments) if i != self.index]
        self.parent_menu.configure(values=[NO_PARENT] + others)
        self.parent_menu.set(seg.parent if seg.parent in others else NO_PARENT)
        self.len_field.set(seg.length_ft)
        for room in p.rooms:
            var = ctk.BooleanVar(value=room.name in seg.rooms)
            box = ctk.CTkCheckBox(self.room_box, text=room.name, variable=var,
                                  command=self._seg_edited, checkbox_width=18, checkbox_height=18)
            box.pack(anchor="w", pady=2)
            self.room_checks[room.name] = var
        if not p.rooms:
            ctk.CTkLabel(self.room_box, text="Add rooms on the Rooms screen first.", text_color=MUTED).pack(pady=10)

    # ---------------------------------------------------------------- editing segments
    def _seg_edited(self) -> None:
        p = self.app.project
        if self.index is None or self.index >= len(p.segments):
            return
        seg = p.segments[self.index]
        length = self.len_field.parse()
        if length.error is None and length.value is not None:
            seg.length_ft = length.value
        new_name = self.name_entry.get().strip()
        old_name = seg.name
        if new_name and new_name != old_name:
            seg.name = new_name
            for s in p.segments:                           # children keep pointing at the renamed segment
                if s.parent == old_name:
                    s.parent = new_name
        parent = self.parent_menu.get()
        seg.parent = "" if parent == NO_PARENT else parent
        chosen = [name for name, var in self.room_checks.items() if var.get()]
        for other in p.segments:                           # moving a room out of any other segment
            if other is not seg:
                other.rooms = [r for r in other.rooms if r not in chosen]
        seg.rooms = chosen
        self.seg_table.set_rows([(s.name, s.parent or "-", f"{s.length_ft:g}") for s in p.segments])
        self.seg_table.select(self.index)
        self.app.mark_changed()
        self.calculate()

    def _seg_selected(self, idx) -> None:
        if idx is None or idx == self.index:
            return
        self.index = idx
        self._load_segment()

    def _add(self) -> None:
        p = self.app.project
        n = len(p.segments) + 1
        names = {s.name for s in p.segments}
        while f"Segment {n}" in names:
            n += 1
        p.segments.append(DuctSegment(name=f"Segment {n}", parent=p.segments[0].name if p.segments else "",
                                      length_ft=10.0))
        self.index = len(p.segments) - 1
        self.app.mark_changed()
        self._refresh_list()
        self._load_segment()
        self.calculate()

    def _delete(self) -> None:
        p = self.app.project
        if self.index is None:
            return
        gone = p.segments.pop(self.index)
        for s in p.segments:                              # children of the deleted segment move up one level
            if s.parent == gone.name:
                s.parent = gone.parent
        self.index = min(self.index, len(p.segments) - 1) if p.segments else None
        self.app.mark_changed()
        self._refresh_list()
        self._load_segment()
        self.calculate()

    def _auto_layout(self) -> None:
        """A starting layout: one main trunk, plus one branch per room hanging off it."""
        p = self.app.project
        if not p.rooms:
            self.banner.show("Add rooms first; the auto layout makes one branch per room.", "warning")
            return
        p.segments = [DuctSegment(name="Main trunk", parent="", rooms=[], length_ft=20.0)]
        for room in p.rooms:
            p.segments.append(DuctSegment(name=f"Branch: {room.name}", parent="Main trunk",
                                          rooms=[room.name], length_ft=12.0))
        self.index = 0
        self.app.mark_changed()
        self._refresh_list()
        self._load_segment()
        self.calculate()
        self.banner.show("Auto layout created. Edit the lengths to match your building.", "info")

    # ---------------------------------------------------------------- limits
    def _limits_edited(self) -> None:
        self._read_limits(show=False)
        self.calculate()

    def _limits_committed(self) -> None:
        self._read_limits(show=True)
        self.calculate()

    def _read_limits(self, show: bool) -> bool:
        values, ok = self.limits.read(show)
        if ok:
            p = self.app.project
            changed = any(getattr(p, key) != value for key, value in values.items())
            self.limits.apply(p, values)
            if changed:                          # only flag "unsaved" when a value really changed
                self.app.mark_changed()
        return ok

    def commit(self, show: bool = True) -> bool:
        return self._read_limits(show)

    # ---------------------------------------------------------------- the calculation
    def calculate(self) -> None:
        """Size every segment from the current room CFMs. Shows problems in the banner instead of crashing."""
        app, p = self.app, self.app.project
        self.results = []
        app.duct_results = None
        self.sched.set_rows([])
        set_text(self.rect_text, "")
        if not p.segments:
            self.status.configure(text="No segments yet.")
            return
        if app.building is None:
            self.status.configure(text="Fix the room problems first (see the Results screen).")
            self.banner.show("Duct sizing needs valid room loads. Open the Results screen to see what to fix.", "warning")
            return
        room_cfms = {r.name: r.design_cfm for r in app.building.rooms}
        try:
            self.results = size_segments(p.segments, room_cfms, p.friction_rate, p.max_velocity_fpm,
                                         p.max_aspect_ratio)
        except DuctLayoutError as err:
            self.status.configure(text="The layout has a problem.")
            self.banner.show(str(err), "error")
            return
        except ValueError as err:
            self.status.configure(text="Cannot size.")
            self.banner.show(str(err), "error")
            return

        rows, tags = [], []
        for r in self.results:
            rows.append((r.name, f"{r.cfm:,.0f}", f"{r.calc_diameter_in:.1f}", f"{r.nominal_diameter_in}" if r.cfm > 0 else "-",
                         f"{r.velocity_fpm:,.0f}", f"{r.friction_rate:.3f}", f"{r.friction_loss:.3f}",
                         "OK" if r.velocity_ok else "TOO HIGH"))
            tags.append(None if r.velocity_ok else "bad")
        self.sched.set_rows(rows, tags)
        app.duct_results = self.results

        messages = []
        served = {room for s in p.segments for room in s.rooms}
        missing = [r.name for r in p.rooms if r.name not in served]
        if missing:
            messages.append("Rooms not served by any duct segment (their air is not counted): " + ", ".join(missing))
        fast = [r.name for r in self.results if not r.velocity_ok]
        if fast:
            messages.append("Velocity is above the limit in: " + ", ".join(fast) +
                            ". Use a larger duct or a lower friction rate.")
        if messages:
            self.banner.show(messages, "warning")
        else:
            self.banner.hide()
        total = sum(r.cfm for r in self.results if not r.parent)
        self.status.configure(text=f"Sized {len(self.results)} segments. Airflow at the equipment: {total:,.0f} CFM.")
        if self.results:
            self.sched.select(0)

    def _sched_selected(self, idx) -> None:
        if idx is None or idx >= len(self.results):
            return
        r = self.results[idx]
        if r.cfm <= 0:
            set_text(self.rect_text, f"{r.name}: no airflow, nothing to size.")
            return
        lines = [f"{r.name}: round {r.nominal_diameter_in} in. (calculated {r.calc_diameter_in:.2f} in., rounded up to a whole inch, "
                 f"minimum 4 in.)", "Rectangular options with at least the same friction performance (width x height, equivalent diameter):"]
        if r.rect:
            for o in r.rect:
                lines.append(f"   {o.width_in} x {o.height_in} in.   De {o.equivalent_dia_in:.1f} in.   aspect {o.aspect_ratio:.1f}:1")
        else:
            lines.append("   None within the aspect-ratio limit. Raise the limit or use a round duct.")
        set_text(self.rect_text, "\n".join(lines))
