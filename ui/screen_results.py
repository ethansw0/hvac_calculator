"""screen_results.py - Screen 3: building totals, a room table, a component chart, and a step-by-step explanation.

Nothing here calculates anything: the numbers come from app.building, which the main window
fills by calling hvac.loads.calculate_building() every time an input changes.
"""

from __future__ import annotations

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from hvac.reports import explain_room, room_table

from .widgets import (COOLING_COLOR, HEATING_COLOR, MUTED, Banner, DataTable, Screen, card, read_only_text,
                      screen_header, set_text)


class ResultsScreen(Screen):
    def __init__(self, master, app):
        super().__init__(master, app)
        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True)
        screen_header(body, "Results",
                      "Peak design loads. Cooling excludes outdoor air; outdoor air is added to heating only.")
        self.banner = Banner(body)
        self.banner.pack(fill="x", pady=(0, 6))

        # ---- four summary cards ----
        cards = ctk.CTkFrame(body, fg_color="transparent")
        cards.pack(fill="x", pady=4)
        self.tiles = {}
        for i, (key, title) in enumerate((("heat", "Heating load"), ("cool", "Cooling load"),
                                          ("tons", "Cooling capacity"), ("cfm", "Design airflow"))):
            cards.columnconfigure(i, weight=1, uniform="tile")
            tile = card(cards, title)
            tile.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            big = ctk.CTkLabel(tile, text="-", font=ctk.CTkFont(size=24, weight="bold"), anchor="w")
            big.pack(anchor="w", padx=12)
            small = ctk.CTkLabel(tile, text="", text_color=MUTED, anchor="w", font=ctk.CTkFont(size=12))
            small.pack(anchor="w", padx=12, pady=(0, 10))
            self.tiles[key] = (big, small)

        # ---- room table (left) and chart (right) ----
        mid = ctk.CTkFrame(body, fg_color="transparent")
        mid.pack(fill="x", pady=8)
        mid.columnconfigure(0, weight=1, uniform="half")
        mid.columnconfigure(1, weight=1, uniform="half")
        left = card(mid, "Rooms (click a row for the step-by-step math)")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.table = DataTable(left, [("room", "Room", 130, "w"), ("heat", "Heating Btu/h", 95, "e"),
                                      ("cool", "Cooling Btu/h", 95, "e"), ("tons", "Tons", 55, "e"),
                                      ("cfm", "CFM", 60, "e")], height=9, on_select=self._room_selected)
        self.table.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        right = card(mid, "Where the load comes from (building total)")
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.figure = Figure(figsize=(5, 3.5), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.figure, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # ---- explanation ----
        ex = card(body, "Calculation steps")
        ex.pack(fill="x", pady=4)
        self.explain = read_only_text(ex, height=330)
        self.explain.pack(fill="x", padx=10, pady=(0, 10))

    # ---------------------------------------------------------------- showing results
    def refresh(self) -> None:
        app, b = self.app, self.app.building
        errors = [i.message for i in app.issues if i.level == "error"]
        warnings = [i.message for i in app.issues if i.level == "warning"]
        if errors:
            self.banner.show(["Cannot calculate yet:"] + errors, "error")
        elif warnings:
            self.banner.show(["Check these (the calculation still ran):"] + warnings, "warning")
        else:
            self.banner.hide()

        if b is None:
            for big, small in self.tiles.values():
                big.configure(text="-")
                small.configure(text="")
            self.table.set_rows([])
            set_text(self.explain, "No results yet. Fix the problems listed above.")
            self._draw_chart(None)
            return

        p = app.project
        margin = f" (includes {b.safety_margin_pct:g}% safety margin)" if b.safety_margin_pct else ""
        self.tiles["heat"][0].configure(text=f"{b.heating_with_margin:,.0f} Btu/h")
        self.tiles["heat"][1].configure(text=f"ΔT {p.dt_heat:g} °F{margin}")
        self.tiles["cool"][0].configure(text=f"{b.cooling_with_margin:,.0f} Btu/h")
        self.tiles["cool"][1].configure(text=f"ΔT {p.dt_cool:g} °F, no outdoor air{margin}")
        self.tiles["tons"][0].configure(text=f"{b.cooling_tons:.2f} tons")
        self.tiles["tons"][1].configure(text="12,000 Btu/h per ton")
        self.tiles["cfm"][0].configure(text=f"{b.design_cfm:,.0f} CFM")
        self.tiles["cfm"][1].configure(text=f"K = {p.k:.4f} at {p.elevation_ft:,.0f} ft")

        rows = room_table(b)
        self.table.set_rows([(n, f"{h:,.0f}", f"{c:,.0f}", f"{t:.2f}", f"{q:,.0f}") for n, h, c, t, q in rows],
                            tags=[None] * (len(rows) - 1) + ["total"])
        self._draw_chart(b)
        if b.rooms:
            self.table.select(0)
            self._room_selected(0)

    def _room_selected(self, idx) -> None:
        b = self.app.building
        if b is None or idx is None or idx >= len(b.rooms):
            return
        room = self.app.project.rooms[idx]
        set_text(self.explain, explain_room(room, self.app.project, b.rooms[idx]))

    def _draw_chart(self, b) -> None:
        """Horizontal grouped bars: one pair (heating, cooling) per load component."""
        fig = self.figure
        fig.clear()
        ax = fig.add_subplot(111)
        if b is None:
            ax.text(0.5, 0.5, "No results yet", ha="center", va="center", color=MUTED)
            ax.axis("off")
            self.canvas.draw_idle()
            return
        names = ["Roof", "Walls", "Windows", "Doors", "Solar", "People", "Lights", "Equipment", "Outdoor air"]
        heat = [b.heating_components.get(n, 0.0) for n in names]
        cool = [b.cooling_components.get(n, 0.0) for n in names]
        ys = list(range(len(names)))
        h = 0.38
        ax.barh([y - h / 2 for y in ys], heat, height=h, color=HEATING_COLOR, label="Heating")
        ax.barh([y + h / 2 for y in ys], cool, height=h, color=COOLING_COLOR, label="Cooling")
        ax.set_yticks(ys)
        ax.set_yticklabels(names, fontsize=9)
        ax.invert_yaxis()
        ax.set_xlabel("Btu/h", fontsize=9)
        ax.tick_params(axis="x", labelsize=8)
        ax.xaxis.set_major_formatter(lambda v, _pos: f"{v:,.0f}")
        top = max(heat + cool + [1.0])
        for y, hv, cv in zip(ys, heat, cool):
            if hv > 0:
                ax.text(hv + top * 0.01, y - h / 2, f"{hv:,.0f}", va="center", fontsize=7, color="#333")
            if cv > 0:
                ax.text(cv + top * 0.01, y + h / 2, f"{cv:,.0f}", va="center", fontsize=7, color="#333")
        ax.set_xlim(0, top * 1.18)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.legend(fontsize=8, frameon=False, loc="lower right")
        fig.tight_layout()
        self.canvas.draw_idle()
