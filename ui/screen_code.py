"""screen_code.py - Screen 5: minimum-code baseline and recommended equipment capacity.

Two questions are answered here:
  1. What would the load be if the building were built exactly to minimum code?
     (needed when the real envelope is not known yet)
  2. How big should the equipment be, once a comfort margin is added on top?
"""

from __future__ import annotations

import customtkinter as ctk

from hvac import library
from hvac.code_baseline import (CodeValueMissing, code_baseline_loads, compare_assemblies, governing_loads,
                                recommend_capacity)
from hvac.models import COMPRESSOR_TYPES, EQUIPMENT_TYPES
from hvac.units import btuh_to_tons

from .widgets import MUTED, Banner, DataTable, NumberField, Screen, card, screen_header

COMPRESSOR_LABELS = {"single": "Single-stage", "two": "Two-stage", "variable": "Variable-speed"}


class CodeScreen(Screen):
    def __init__(self, master, app):
        super().__init__(master, app)
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        screen_header(body, "Code baseline and equipment size",
                      "The load of a minimum-code building, and the capacity to install once a comfort margin is added.")
        self.prelim = Banner(body)
        self.prelim.pack(fill="x", pady=(0, 6))
        self.banner = Banner(body)
        self.banner.pack(fill="x", pady=(0, 6))

        # ---- settings ----
        c = card(body, "Settings")
        c.pack(fill="x", pady=4)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 10))
        self.known = ctk.CTkSwitch(g, text="I know the real envelope (use my U-values as the design load)",
                                   command=self._edited)
        self.known.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 2))
        ctk.CTkLabel(g, text="Turn it off when the envelope is not designed yet. The minimum-code load then governs.",
                     text_color=MUTED, font=ctk.CTkFont(size=12)).grid(row=1, column=0, columnspan=3, sticky="w",
                                                                         pady=(0, 8))
        self.margin = NumberField(g, "Comfort margin (extra capacity)", "%", 10, minimum=0, maximum=100)
        self.margin.grid(row=2, column=0, sticky="w", padx=(0, 20))
        self.margin.bind_edit(on_edit=self._edited, on_commit=self._committed)
        ctk.CTkLabel(g, text="Equipment type", font=ctk.CTkFont(size=12)).grid(row=2, column=1, sticky="nw")
        self.equip_menu = ctk.CTkOptionMenu(g, values=list(EQUIPMENT_TYPES), width=190,
                                            command=lambda _v: self._edited())
        self.equip_menu.grid(row=2, column=1, sticky="sw", padx=(0, 20), pady=(0, 6))
        ctk.CTkLabel(g, text="Compressor (residential limits)", font=ctk.CTkFont(size=12)).grid(
            row=2, column=2, sticky="nw")
        self.comp_menu = ctk.CTkOptionMenu(g, values=[COMPRESSOR_LABELS[c] for c in COMPRESSOR_TYPES], width=170,
                                           command=lambda _v: self._edited())
        self.comp_menu.grid(row=2, column=2, sticky="sw", pady=(0, 6))

        # ---- summary table ----
        c = card(body, "Loads and recommended capacity")
        c.pack(fill="x", pady=4)
        self.summary = DataTable(c, [("what", "", 280, "w"), ("heat", "Heating (Btu/h)", 130, "e"),
                                     ("cool", "Cooling (Btu/h)", 130, "e"), ("tons", "Cooling (tons)", 110, "e")],
                                 height=5)
        self.summary.pack(fill="x", padx=12, pady=(0, 6))
        self.window_label = ctk.CTkLabel(c, text="", anchor="w", justify="left", font=ctk.CTkFont(size=12))
        self.window_label.pack(anchor="w", padx=12, pady=(0, 10))

        # ---- comparison ----
        c = card(body, "Your envelope compared with the code")
        c.pack(fill="x", pady=4)
        self.compare = DataTable(c, [("room", "Room", 150, "w"), ("assembly", "Assembly", 90, "w"),
                                     ("area", "Area (ft²)", 90, "e"), ("design", "Your U", 80, "e"),
                                     ("code", "Code U", 80, "e"), ("status", "Result", 140, "w")], height=8)
        self.compare.pack(fill="x", padx=12, pady=(0, 10))

    # ---------------------------------------------------------------- project <-> widgets
    def refresh(self) -> None:
        p = self.app.project
        self._loading = True                # CTkSwitch.select() fires its command; ignore that while loading
        if p.envelope_known:
            self.known.select()
        else:
            self.known.deselect()
        self._loading = False
        self.margin.set(p.comfort_margin_pct)
        self.equip_menu.set(p.equipment_type if p.equipment_type in EQUIPMENT_TYPES else EQUIPMENT_TYPES[0])
        self.comp_menu.set(COMPRESSOR_LABELS.get(p.compressor, "Single-stage"))
        self._sync_compressor_state()
        self.margin.clear_error()
        self.run()

    def _read(self, show: bool) -> bool:
        p = self.app.project
        v = self.margin.get() if show else self.margin.peek()
        if self.margin.parse().error is not None:
            return False
        p.comfort_margin_pct = v
        p.envelope_known = bool(self.known.get())
        p.equipment_type = self.equip_menu.get()
        p.compressor = next((c for c, t in COMPRESSOR_LABELS.items() if t == self.comp_menu.get()), "single")
        return True

    def commit(self, show: bool = True) -> bool:
        return self._read(show)

    def _edited(self) -> None:
        if getattr(self, "_loading", False):
            return
        self._sync_compressor_state()
        if self._read(show=False):
            self.app.mark_changed()
            self.run()

    def _committed(self) -> None:
        if self._read(show=True):
            self.app.mark_changed()
            self.run()

    def _sync_compressor_state(self) -> None:
        furnace = self.equip_menu.get().startswith("Furnace")
        self.comp_menu.configure(state="disabled" if furnace else "normal")

    # ---------------------------------------------------------------- the calculation
    def run(self) -> None:
        """Baseline, comparison and recommendation. Every failure becomes a message, never a crash."""
        app, p = self.app, self.app.project
        self.summary.set_rows([])
        self.compare.set_rows([])
        self.window_label.configure(text="")
        app.baseline = None
        app.recommendation = None

        try:
            table = library.code_table()
            rates = library.ventilation_rates(p.building_type)
            limits = library.sizing_limits()
        except library.LibraryError as err:
            self.banner.show(str(err), "error")
            return
        meta = table.get("_meta", {})
        section = table.get(p.building_type, {})
        edition = section.get("edition", "unknown edition")
        status = meta.get("status", "PRELIMINARY. Confirm every value against the adopted code text.")
        self.prelim.show(f"{status} Table used: {edition}. Edit values in Library > Code values.", "warning")

        if app.building is None:
            self.banner.show("The code baseline needs valid rooms. Open the Results screen to see what to fix.", "warning")
            return

        messages, level = [], "warning"
        # comparison table (needs only the zone row)
        try:
            rows = compare_assemblies(p, table)
            self.compare.set_rows([(r.room, r.assembly, f"{r.area_ft2:,.0f}", f"{r.design_u:g}",
                                    "-" if r.code_u is None else f"{r.code_u:g}", r.status) for r in rows],
                                  tags=["bad" if r.status.startswith("WORSE") else None for r in rows])
            worse = [r for r in rows if r.status.startswith("WORSE")]
            if worse:
                messages.append(f"{len(worse)} assembly(ies) are worse than minimum code. The permit reviewer will reject them.")
        except CodeValueMissing as err:
            messages.append(str(err))
            level = "error"

        # code baseline load
        baseline = None
        try:
            baseline = code_baseline_loads(p, table, rates)
            app.baseline = baseline
        except CodeValueMissing as err:
            messages.append(str(err))
            level = "error"
        except ValueError as err:
            messages.append(str(err))
            level = "error"

        # governing load and recommendation
        b = app.building
        rows_out = [("As-designed (your U-values)", f"{b.heating_with_margin:,.0f}", f"{b.cooling_with_margin:,.0f}",
                     f"{b.cooling_tons:.2f}")]
        if baseline is not None:
            f = 1.0 + p.safety_margin_pct / 100.0
            rows_out.append(("Minimum-code building", f"{baseline.heating_total * f:,.0f}",
                             f"{baseline.cooling_total * f:,.0f}", f"{btuh_to_tons(baseline.cooling_total * f):.2f}"))
        try:
            heating, cooling, label = governing_loads(p, table, rates, b)
            rows_out.append((f"Governing load ({label})", f"{heating:,.0f}", f"{cooling:,.0f}",
                             f"{btuh_to_tons(cooling):.2f}"))
            rec = recommend_capacity(heating, cooling, p.comfort_margin_pct, p.building_type, p.equipment_type,
                                     p.compressor, limits)
            app.recommendation = rec
            rows_out.append((f"RECOMMENDED CAPACITY (+{p.comfort_margin_pct:g}%)", f"{rec.target_heating_btuh:,.0f}",
                             f"{rec.target_cooling_btuh:,.0f}", f"{rec.target_cooling_tons:.2f}"))
            messages.extend(rec.warnings)
            if rec.cooling_window_btuh:
                lo, rmax, amax = rec.cooling_window_btuh
                self.window_label.configure(
                    text=f"Manual S cooling window: at least {lo:,.0f}, recommended up to {rmax:,.0f}, allowed up to {amax:,.0f} Btu/h.")
            elif rec.heating_window_btuh:
                lo, rmax, amax = rec.heating_window_btuh
                self.window_label.configure(
                    text=f"Manual S furnace window: at least {lo:,.0f}, up to {amax:,.0f} Btu/h.")
            elif p.building_type == "Commercial":
                self.window_label.configure(text="Commercial: the margin warning level is an app default, not a code limit.")
        except CodeValueMissing as err:
            if str(err) not in messages:
                messages.append(str(err))
            level = "error"
        except ValueError as err:
            messages.append(str(err))
            level = "error"

        tags = [None] * len(rows_out)
        if rows_out and rows_out[-1][0].startswith("RECOMMENDED"):
            tags[-1] = "total"
        self.summary.set_rows(rows_out, tags)
        if messages:
            self.banner.show(messages, level)
        else:
            self.banner.hide()
