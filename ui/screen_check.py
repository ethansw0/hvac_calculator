"""screen_check.py - Screen 6: the calculator run backwards.

Instead of "what size do I need?", these panels answer "is the thing I already have big enough?":
  1. Duct check          a duct size and an airflow -> pass / warning / fail
  2. Maximum airflow     a duct size -> the most air it can carry
  3. Equipment check     a tonnage -> the airflow and load it can serve, compared with the calculated load
"""

from __future__ import annotations

import customtkinter as ctk

from hvac.checks import check_duct, check_equipment, max_airflow

from .widgets import ERROR, MUTED, OK, WARN, Banner, Form, NumberField, Screen, card, screen_header

STATUS_COLORS = {"pass": OK, "warning": WARN, "fail": ERROR}


class DuctInput(ctk.CTkFrame):
    """Shape menu plus the dimension boxes that belong to that shape (diameter, or width and height)."""

    def __init__(self, master, on_run):
        super().__init__(master, fg_color="transparent")
        self.form = Form()
        ctk.CTkLabel(self, text="Duct shape", font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w")
        self.shape = ctk.CTkOptionMenu(self, values=["Round", "Rectangular"], width=130, command=lambda _v: self._shape())
        self.shape.grid(row=1, column=0, sticky="w", padx=(0, 16), pady=(0, 4))
        self.diameter = self.form.add("diameter", NumberField(self, "Diameter", "in.", 8, positive=True, maximum=200, width=80))
        self.width = self.form.add("width", NumberField(self, "Width", "in.", 12, positive=True, maximum=200, width=80))
        self.height = self.form.add("height", NumberField(self, "Height", "in.", 8, positive=True, maximum=200, width=80))
        for f in (self.diameter, self.width, self.height):
            f.bind_edit(on_commit=on_run)
        self._shape()

    def _shape(self) -> None:
        round_duct = self.shape.get() == "Round"
        for f in (self.diameter, self.width, self.height):
            f.grid_forget()
        if round_duct:
            self.diameter.grid(row=0, column=1, rowspan=2, sticky="w", padx=(0, 16))
        else:
            self.width.grid(row=0, column=1, rowspan=2, sticky="w", padx=(0, 16))
            self.height.grid(row=0, column=2, rowspan=2, sticky="w", padx=(0, 16))

    def read(self, show: bool = True):
        """Returns (shape, dims, ok) where shape is 'round' or 'rect' as checks.py expects."""
        if self.shape.get() == "Round":
            d = self.diameter.get() if show else self.diameter.peek()
            return "round", (d,), self.diameter.parse().error is None
        w = self.width.get() if show else self.width.peek()
        h = self.height.get() if show else self.height.peek()
        ok = self.width.parse().error is None and self.height.parse().error is None
        return "rect", (w, h), ok


class CheckScreen(Screen):
    def __init__(self, master, app):
        super().__init__(master, app)
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        screen_header(body, "Check an existing design",
                      "Work backwards: test a duct or a piece of equipment you already have.")

        # ---------------------------------------------------------------- duct check
        c = card(body, "1. Is this duct big enough?")
        c.pack(fill="x", pady=5)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 4))
        self.duct_cfm = NumberField(g, "Airflow", "CFM", 400, minimum=0, maximum=200000, width=90)
        self.duct_cfm.grid(row=0, column=0, sticky="w", padx=(0, 20))
        self.duct_in = DuctInput(g, self.run_duct)
        self.duct_in.grid(row=0, column=1, sticky="w")
        self.duct_fric = NumberField(g, "Friction limit", "in. w.g./100 ft", 0.08, positive=True, maximum=2, width=80)
        self.duct_fric.grid(row=1, column=0, sticky="w", padx=(0, 20), pady=(4, 0))
        self.duct_vel = NumberField(g, "Velocity limit", "fpm", 900, positive=True, maximum=5000, width=80)
        self.duct_vel.grid(row=1, column=1, sticky="w", pady=(4, 0))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(6, 10))
        ctk.CTkButton(row, text="Check duct", width=110, command=self.run_duct).pack(side="left")
        self.duct_out = ctk.CTkLabel(row, text="", anchor="w", justify="left", font=ctk.CTkFont(size=13))
        self.duct_out.pack(side="left", padx=14)

        # ---------------------------------------------------------------- max airflow
        c = card(body, "2. How much air can this duct carry?")
        c.pack(fill="x", pady=5)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 4))
        self.max_in = DuctInput(g, self.run_max)
        self.max_in.grid(row=0, column=0, sticky="w", padx=(0, 20))
        self.max_fric = NumberField(g, "Friction limit", "in. w.g./100 ft", 0.08, positive=True, maximum=2, width=80)
        self.max_fric.grid(row=0, column=1, sticky="w")
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(6, 10))
        ctk.CTkButton(row, text="Find maximum airflow", width=160, command=self.run_max).pack(side="left")
        self.max_out = ctk.CTkLabel(row, text="", anchor="w", justify="left", font=ctk.CTkFont(size=13))
        self.max_out.pack(side="left", padx=14)

        # ---------------------------------------------------------------- equipment
        c = card(body, "3. Is this equipment the right size?")
        c.pack(fill="x", pady=5)
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=12, pady=(0, 4))
        self.tons = NumberField(g, "Rated cooling capacity", "tons", 3, positive=True, maximum=500, width=80)
        self.tons.grid(row=0, column=0, sticky="w", padx=(0, 20))
        self.eq_dt = NumberField(g, "Supply air ΔT", "°F", 20, positive=True, maximum=100, width=80)
        self.eq_dt.grid(row=0, column=1, sticky="w", padx=(0, 20))
        self.eq_info = ctk.CTkLabel(c, text="", text_color=MUTED, anchor="w", justify="left", font=ctk.CTkFont(size=12))
        self.eq_info.pack(anchor="w", padx=12)
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(6, 10))
        ctk.CTkButton(row, text="Check equipment", width=130, command=self.run_equipment).pack(side="left")
        self.eq_out = ctk.CTkLabel(row, text="", anchor="w", justify="left", font=ctk.CTkFont(size=13))
        self.eq_out.pack(side="left", padx=14)
        for f in (self.duct_cfm, self.duct_fric, self.duct_vel):
            f.bind_edit(on_commit=self.run_duct)
        self.max_fric.bind_edit(on_commit=self.run_max)
        for f in (self.tons, self.eq_dt):
            f.bind_edit(on_commit=self.run_equipment)

    # ---------------------------------------------------------------- refresh from project
    def refresh(self) -> None:
        """Offer the project's own limits as the starting values (only until the user types their own)."""
        p = self.app.project
        if not getattr(self, "_seeded", False):
            self.duct_fric.set(p.friction_rate)
            self.max_fric.set(p.friction_rate)
            self.duct_vel.set(p.max_velocity_fpm)
            self.eq_dt.set(p.supply_dt_cool)
            self._seeded = True
        b = self.app.building
        if b is None:
            self.eq_info.configure(text="No calculated load yet, so the equipment is checked on its own.")
        else:
            self.eq_info.configure(text=f"The calculated cooling load (with margin) is {b.cooling_with_margin:,.0f} Btu/h "
                                        f"= {b.cooling_tons:.2f} tons. K = {p.k:.4f}.")

    def commit(self, show: bool = True) -> bool:
        return True

    # ---------------------------------------------------------------- the three checks
    def run_duct(self) -> None:
        cfm, fric, vel = self.duct_cfm.get(), self.duct_fric.get(), self.duct_vel.get()
        shape, dims, ok = self.duct_in.read(show=True)
        if not ok or None in (cfm, fric, vel):
            self.duct_out.configure(text="Fix the red boxes.", text_color=ERROR)
            return
        try:
            result = check_duct(cfm, shape, dims, fric, vel)
        except ValueError as err:
            self.duct_out.configure(text=str(err), text_color=ERROR)
            return
        verdict = {"pass": "PASS", "warning": "WARNING", "fail": "FAIL"}[result.status]
        self.duct_out.configure(
            text=(f"{verdict}   velocity {result.velocity_fpm:,.0f} fpm, friction {result.friction_rate:.3f} in. w.g./100 ft, "
                  f"equivalent diameter {result.equivalent_dia_in:.1f} in.\n" + "  ".join(result.messages)),
            text_color=STATUS_COLORS[result.status])

    def run_max(self) -> None:
        fric = self.max_fric.get()
        shape, dims, ok = self.max_in.read(show=True)
        if not ok or fric is None:
            self.max_out.configure(text="Fix the red boxes.", text_color=ERROR)
            return
        try:
            result = max_airflow(shape, dims, fric)
        except ValueError as err:
            self.max_out.configure(text=str(err), text_color=ERROR)
            return
        self.max_out.configure(text=f"Up to {result.cfm:,.0f} CFM at {fric:g} in. w.g./100 ft "
                                    f"(velocity {result.velocity_fpm:,.0f} fpm at that flow).", text_color=OK)

    def run_equipment(self) -> None:
        tons, dt = self.tons.get(), self.eq_dt.get()
        if tons is None or dt is None:
            self.eq_out.configure(text="Fix the red boxes.", text_color=ERROR)
            return
        b = self.app.building
        load = b.cooling_with_margin if b is not None else None
        try:
            result = check_equipment(tons, dt, self.app.project.k, load)
        except ValueError as err:
            self.eq_out.configure(text=str(err), text_color=ERROR)
            return
        color = OK
        if result.load_percent is not None:
            color = ERROR if result.load_percent < 90 else (OK if result.load_percent <= 115 else WARN)
        self.eq_out.configure(
            text=f"{result.capacity_btuh:,.0f} Btu/h can move {result.cfm:,.0f} CFM at ΔT {dt:g} °F.\n{result.message}",
            text_color=color)
