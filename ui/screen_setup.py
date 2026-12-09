"""screen_setup.py - Screen 1: project name, Residential/Commercial, city, elevation, design temperatures.

Typing in any box on this screen updates the project and recalculates everything straight away,
so changing the elevation at any time re-runs the whole calculation (the user's requirement).
"""

from __future__ import annotations

import customtkinter as ctk

from hvac import library
from hvac.models import BUILDING_TYPES

from .widgets import Banner, Form, NumberField, Screen, card, screen_header, MUTED


class SetupScreen(Screen):
    def __init__(self, master, app):
        super().__init__(master, app)
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        screen_header(body, "Project setup",
                      "Where the building is and how cold or hot it gets. Everything recalculates as you type.")
        self.banner = Banner(body)
        self.banner.pack(fill="x", pady=(0, 6))
        self.form = Form()

        # ------------------------------------------------------------ project card
        c1 = card(body, "Project")
        c1.pack(fill="x", pady=6)
        row = ctk.CTkFrame(c1, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(row, text="Project name", font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w")
        self.name_entry = ctk.CTkEntry(row, width=260)
        self.name_entry.grid(row=1, column=0, sticky="w", padx=(0, 24))
        self.name_entry.bind("<KeyRelease>", lambda _e: self._edited())
        ctk.CTkLabel(row, text="Building type", font=ctk.CTkFont(size=12)).grid(row=0, column=1, sticky="w")
        self.type_buttons = ctk.CTkSegmentedButton(row, values=list(BUILDING_TYPES), command=self._type_changed)
        self.type_buttons.grid(row=1, column=1, sticky="w")

        # ------------------------------------------------------------ site card
        c2 = card(body, "Site and design temperatures")
        c2.pack(fill="x", pady=6)
        grid = ctk.CTkFrame(c2, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=(0, 10))

        ctk.CTkLabel(grid, text="City (fills the boxes below)", font=ctk.CTkFont(size=12)).grid(
            row=0, column=0, sticky="w")
        self.city_menu = ctk.CTkOptionMenu(grid, values=["Custom"], width=220, command=self._city_chosen)
        self.city_menu.grid(row=1, column=0, sticky="w", pady=(0, 8), padx=(0, 20))

        ctk.CTkLabel(grid, text="Climate zone (IECC)", font=ctk.CTkFont(size=12)).grid(row=0, column=1, sticky="w")
        self.zone_menu = ctk.CTkOptionMenu(grid, values=[str(z) for z in range(1, 9)], width=100,
                                           command=lambda _v: self._edited())
        self.zone_menu.grid(row=1, column=1, sticky="w", pady=(0, 8), padx=(0, 20))

        self._numbers = [
            ("elevation_ft", "Elevation", "ft", dict(minimum=0, maximum=15000)),
            ("indoor_heat_f", "Indoor temp, heating", "°F", dict(minimum=-80, maximum=150)),
            ("outdoor_heat_f", "Outdoor design temp, heating", "°F", dict(minimum=-80, maximum=150)),
            ("indoor_cool_f", "Indoor temp, cooling", "°F", dict(minimum=-80, maximum=150)),
            ("outdoor_cool_f", "Outdoor design temp, cooling", "°F", dict(minimum=-80, maximum=150)),
        ]
        for i, (key, label, unit, opts) in enumerate(self._numbers):
            f = self.form.add(key, NumberField(grid, label, unit, 0, **opts))
            f.grid(row=2 + i // 3 * 1, column=i % 3, sticky="w", padx=(0, 20), pady=(0, 6))
            f.bind_edit(on_edit=self._edited, on_commit=self._committed)
        self.dt_label = ctk.CTkLabel(c2, text="", anchor="w", font=ctk.CTkFont(size=12))
        self.dt_label.pack(anchor="w", padx=12, pady=(0, 10))

        # ------------------------------------------------------------ air card
        c3 = card(body, "Air properties and supply air")
        c3.pack(fill="x", pady=6)
        grid3 = ctk.CTkFrame(c3, fg_color="transparent")
        grid3.pack(fill="x", padx=12, pady=(0, 6))
        air_fields = [
            ("k_override", "Air factor K override (blank = computed)", "Btu/h per CFM per °F",
             dict(allow_blank=True, positive=True, maximum=3)),
            ("supply_dt_heat", "Supply air ΔT, heating", "°F", dict(positive=True, maximum=200)),
            ("supply_dt_cool", "Supply air ΔT, cooling", "°F", dict(positive=True, maximum=200)),
            ("safety_margin_pct", "Safety margin on building totals", "%", dict(minimum=0, maximum=100)),
        ]
        for i, (key, label, unit, opts) in enumerate(air_fields):
            f = self.form.add(key, NumberField(grid3, label, unit, 0, **opts))
            f.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 20), pady=(0, 6))
            f.bind_edit(on_edit=self._edited, on_commit=self._committed)
        self.k_label = ctk.CTkLabel(c3, text="", anchor="w", justify="left", font=ctk.CTkFont(size=12))
        self.k_label.pack(anchor="w", padx=12, pady=(0, 10))

        # ------------------------------------------------------------ gains card
        c4 = card(body, "Solar and people defaults")
        c4.pack(fill="x", pady=6)
        ctk.CTkLabel(c4, text="Defaults come from the course sheet's Totals sheet. Each room can override the shade coefficient.",
                     text_color=MUTED, font=ctk.CTkFont(size=12)).pack(anchor="w", padx=12)
        grid4 = ctk.CTkFrame(c4, fg_color="transparent")
        grid4.pack(fill="x", padx=12, pady=(4, 10))
        gain_fields = [
            ("solar_N", "Solar factor, north", "Btu/h-ft²", dict(minimum=0, maximum=500)),
            ("solar_S", "Solar factor, south", "Btu/h-ft²", dict(minimum=0, maximum=500)),
            ("solar_E", "Solar factor, east", "Btu/h-ft²", dict(minimum=0, maximum=500)),
            ("solar_W", "Solar factor, west", "Btu/h-ft²", dict(minimum=0, maximum=500)),
            ("shade_coefficient", "Shade coefficient (0 to 1)", "", dict(minimum=0, maximum=1)),
            ("people_btuh", "Heat per person", "Btu/h", dict(minimum=0, maximum=2000)),
        ]
        for i, (key, label, unit, opts) in enumerate(gain_fields):
            f = self.form.add(key, NumberField(grid4, label, unit, 0, **opts))
            f.grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 20), pady=(0, 6))
            f.bind_edit(on_edit=self._edited, on_commit=self._committed)

    # ---------------------------------------------------------------- project <-> widgets
    def refresh(self) -> None:
        p = self.app.project
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, p.name)
        self.type_buttons.set(p.building_type)
        try:
            names = ["Custom"] + list(library.cities().keys())
        except library.LibraryError as err:
            names = ["Custom"]
            self.banner.show(str(err), "error")
        self.city_menu.configure(values=names)
        self.city_menu.set(p.city if p.city in names else "Custom")
        self.zone_menu.set(str(p.climate_zone) if str(p.climate_zone) in [str(z) for z in range(1, 9)] else "5")
        self.form.load(p)
        for d in "NSEW":
            self.form.fields[f"solar_{d}"].set(p.solar_factors.get(d, 0.0))
        self.form.clear_errors()
        self._update_derived()

    def _read_into_project(self, show: bool) -> bool:
        """Copy the boxes into the project. Returns False (project untouched) if any box is invalid."""
        values, ok = self.form.read(show)
        if not ok:
            return False
        p = self.app.project
        p.name = self.name_entry.get().strip() or "Untitled project"
        p.climate_zone = self.zone_menu.get()
        for key in ("elevation_ft", "indoor_heat_f", "outdoor_heat_f", "indoor_cool_f", "outdoor_cool_f",
                    "k_override", "supply_dt_heat", "supply_dt_cool", "safety_margin_pct",
                    "shade_coefficient", "people_btuh"):
            setattr(p, key, values[key])
        p.solar_factors = {d: values[f"solar_{d}"] for d in "NSEW"}
        return True

    def commit(self, show: bool = True) -> bool:
        return self._read_into_project(show)       # the main window recalculates after the screen change

    # ---------------------------------------------------------------- events
    def _edited(self) -> None:
        """Called on every key press or menu change: apply quietly, recalculate, update derived text."""
        if self._read_into_project(show=False):
            # The city no longer describes the numbers once the user edits them by hand.
            if self.app.project.city != "Custom" and not self._matches_city():
                self.app.project.city = "Custom"
                self.city_menu.set("Custom")
            self.app.recalculate()
        self._update_derived()

    def _committed(self) -> None:
        """Called on Enter / focus-out: same, but red errors are shown under bad boxes."""
        self._read_into_project(show=True)
        self.app.recalculate(mark=False)        # typing already flagged the change; this just re-checks
        self._update_derived()

    def _matches_city(self) -> bool:
        p = self.app.project
        try:
            c = library.cities().get(p.city)
        except library.LibraryError:
            return False
        if not c:
            return False
        return (abs(c["elevation_ft"] - p.elevation_ft) < 1e-9 and abs(c["outdoor_heat_f"] - p.outdoor_heat_f) < 1e-9
                and abs(c["outdoor_cool_f"] - p.outdoor_cool_f) < 1e-9
                and abs(c["indoor_heat_f"] - p.indoor_heat_f) < 1e-9
                and abs(c["indoor_cool_f"] - p.indoor_cool_f) < 1e-9 and str(c["zone"]) == p.climate_zone)

    def _city_chosen(self, name: str) -> None:
        if name != "Custom":
            library.apply_city(self.app.project, name)
            self.refresh()
            self.app.recalculate()

    def _type_changed(self, new_type: str) -> None:
        notes = library.switch_building_type(self.app.project, new_type)
        self.app.recalculate()
        self.app.refresh_all()
        if notes:
            self.banner.show([f"Switched to {new_type}. Your numbers were kept."] + notes, "info")
        else:
            self.banner.show(f"Switched to {new_type}. Your numbers were kept.", "info")

    def _update_derived(self) -> None:
        """The two derived lines: design dT values and the air factor K."""
        p = self.app.project
        self.dt_label.configure(text=f"Heating ΔT = {p.dt_heat:g} °F     Cooling ΔT = {p.dt_cool:g} °F")
        from hvac.airflow import altitude_correction
        try:
            cf = altitude_correction(p.elevation_ft)
            if p.k_override is not None:
                text = f"Using your override K = {p.k:.4f}. (Computed from elevation would be {1.08 * cf:.4f}.)"
            else:
                text = (f"Air factor K = 1.08 × {cf:.4f} (altitude correction at {p.elevation_ft:,.0f} ft) = {p.k:.4f} "
                        "Btu/h per CFM per °F.  The course sheet uses 0.91.")
        except ValueError as err:
            text = str(err)
        self.k_label.configure(text=text)
