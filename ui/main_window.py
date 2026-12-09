"""main_window.py - the application window: sidebar, menu bar, status bar and the shared state.

The window owns the "current state" that every screen reads:
    project       what the user has typed (a hvac.models.Project)
    building      the last calculated result, or None if the inputs have errors
    issues        the validation messages from the last check (errors and warnings)
    duct_results, baseline, recommendation   filled in by the Duct and Code screens (used by Export)
Screens never calculate on their own; they ask the window to recalculate() after an edit.
"""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from hvac import library
from hvac.loads import calculate_building
from hvac.project_io import EXTENSION, ProjectFileError, load_project, save_project
from hvac.reports import export_csv, export_text, text_report
from hvac.units import btuh_to_tons
from hvac.validation import Issue, has_errors, validate_project

from . import dialogs
from .screen_check import CheckScreen
from .screen_code import CodeScreen
from .screen_duct import DuctScreen
from .screen_results import ResultsScreen
from .screen_rooms import RoomsScreen
from .screen_setup import SetupScreen
from .widgets import MUTED, PRIMARY

NAV = (("setup", "1   Setup"), ("rooms", "2   Rooms"), ("results", "3   Results"),
       ("duct", "4   Duct sizing"), ("code", "5   Code and sizing"), ("check", "6   Check mode"))
EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "course_sheet_example.hvac.json"
FILETYPES = [("HVAC project", f"*{EXTENSION}"), ("All files", "*.*")]


class HVACApp(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        super().__init__()
        self.geometry("1260x820")
        self.minsize(1020, 660)

        # ---- shared state ----
        self.project = library.new_project("Residential")
        self.building = None
        self.issues: list = []
        self.duct_results = None
        self.baseline = None
        self.recommendation = None
        self.path: str | None = None
        self.dirty = False
        self.current = "setup"

        self._build_menu()
        self._build_layout()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.recalculate(mark=False)
        self.show("setup")

    # ================================================================ layout
    def _build_layout(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self, width=200, corner_radius=0, fg_color="#e9eef5")
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)
        ctk.CTkLabel(side, text="HVAC\nCalculator", font=ctk.CTkFont(size=22, weight="bold"), justify="left",
                     text_color=PRIMARY).pack(anchor="w", padx=18, pady=(20, 2))
        ctk.CTkLabel(side, text="Load and duct sizing", text_color=MUTED, font=ctk.CTkFont(size=12)).pack(
            anchor="w", padx=18, pady=(0, 18))
        self.nav_buttons = {}
        for key, label in NAV:
            b = ctk.CTkButton(side, text=label, anchor="w", height=36, corner_radius=6, fg_color="transparent",
                              text_color="#202124", hover_color="#d5dfec", command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[key] = b

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=18, pady=(14, 4))
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)
        self.screens = {
            "setup": SetupScreen(self.content, self), "rooms": RoomsScreen(self.content, self),
            "results": ResultsScreen(self.content, self), "duct": DuctScreen(self.content, self),
            "code": CodeScreen(self.content, self), "check": CheckScreen(self.content, self),
        }
        self.status = ctk.CTkLabel(self, text="", anchor="w", font=ctk.CTkFont(size=12), text_color="#202124",
                                   fg_color="#e9eef5", corner_radius=0)
        self.status.grid(row=1, column=0, columnspan=2, sticky="ew", ipady=5)

    def _build_menu(self) -> None:
        import tkinter as tk
        bar = tk.Menu(self)
        file_menu = tk.Menu(bar, tearoff=0)
        file_menu.add_command(label="New residential project", command=lambda: self.new_project("Residential"))
        file_menu.add_command(label="New commercial project", command=lambda: self.new_project("Commercial"))
        file_menu.add_command(label="Open...", accelerator="Ctrl+O", command=self.open_file)
        file_menu.add_command(label="Open course-sheet example", command=self.open_example)
        file_menu.add_separator()
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save)
        file_menu.add_command(label="Save as...", command=self.save_as)
        file_menu.add_separator()
        file_menu.add_command(label="Export results to CSV...", command=self.export_csv)
        file_menu.add_command(label="Export text report...", command=self.export_report)
        file_menu.add_separator()
        file_menu.add_command(label="Quit", command=self.quit_app)
        bar.add_cascade(label="File", menu=file_menu)

        lib_menu = tk.Menu(bar, tearoff=0)
        for name in library.DATA_FILES:
            lib_menu.add_command(label=f"Edit: {name}", command=lambda n=name: self.open_library(n))
        bar.add_cascade(label="Library", menu=lib_menu)

        help_menu = tk.Menu(bar, tearoff=0)
        help_menu.add_command(label="Formulas and assumptions", command=lambda: dialogs.HelpWindow(self))
        help_menu.add_command(label="About", command=lambda: dialogs.about(self))
        bar.add_cascade(label="Help", menu=help_menu)
        self.configure(menu=bar)
        self.bind_all("<Control-s>", lambda _e: self.save())
        self.bind_all("<Control-o>", lambda _e: self.open_file())

    # ================================================================ navigation
    def show(self, name: str) -> bool:
        """Switch screen. The screen we are leaving must commit cleanly (no red boxes) first."""
        if name != self.current and not self.screens[self.current].commit(show=True):
            self.status.configure(text="  Fix the red boxes on this screen before moving on.")
            return False
        self.recalculate(mark=False)
        for key, button in self.nav_buttons.items():
            button.configure(fg_color="#c9d9ee" if key == name else "transparent")
        for key, screen in self.screens.items():
            if key == name:
                screen.grid(row=0, column=0, sticky="nsew")
            else:
                screen.grid_remove()
        self.current = name
        self.screens[name].refresh()
        self._update_status()
        return True

    def refresh_all(self) -> None:
        """Re-read the project into the screen that is showing (used after the library or building type changes)."""
        self.screens[self.current].refresh()

    # ================================================================ calculation
    def recalculate(self, mark: bool = True) -> None:
        """Validate the project and, if there are no errors, calculate. Called after every edit.

        mark=False is used when nothing was edited (opening a file, switching screens), so the
        project is not flagged as having unsaved changes.
        """
        p = self.project
        self.duct_results = self.baseline = self.recommendation = None   # stale until their screens run again
        try:
            rates = library.ventilation_rates(p.building_type)
        except library.LibraryError as err:
            rates = None
            self.issues = [Issue("error", "Library", str(err))]
            self.building = None
            self._finish_recalc(mark)
            return
        self.issues = validate_project(p, rates)
        self.building = None
        if not has_errors(self.issues):
            try:
                self.building = calculate_building(p, rates)
            except (ValueError, KeyError) as err:
                self.issues.append(Issue("error", "Calculation", str(err)))
        self._finish_recalc(mark)

    def _finish_recalc(self, mark: bool) -> None:
        if mark:
            self.dirty = True
        self._update_status()

    def mark_changed(self) -> None:
        """For edits that do not change the loads (duct layout, margins): just flag the file as unsaved."""
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        self.dirty = True
        self._update_status()

    def _update_status(self) -> None:
        b, p = self.building, self.project
        where = Path(self.path).name if self.path else "unsaved"
        star = " *" if self.dirty else ""
        self.title(f"HVAC Load and Duct Sizing Calculator  -  {p.name}{star}")
        if b is None:
            errors = sum(1 for i in self.issues if i.level == "error")
            text = f"  {errors} problem(s) to fix before loads can be calculated.   |   {where}{star}"
        else:
            text = (f"  Heating {b.heating_with_margin:,.0f} Btu/h   |   Cooling {b.cooling_with_margin:,.0f} Btu/h "
                    f"({btuh_to_tons(b.cooling_with_margin):.2f} tons)   |   Design airflow {b.design_cfm:,.0f} CFM   |   "
                    f"{p.building_type}, {p.elevation_ft:,.0f} ft, K {p.k:.3f}   |   {where}{star}")
        self.status.configure(text=text)

    # ================================================================ files
    def _confirm_discard(self) -> bool:
        if not self.dirty or not self.project.rooms:
            return True
        answer = messagebox.askyesnocancel("Unsaved changes", "Save changes to this project first?", parent=self)
        if answer is None:
            return False
        if answer:
            return self.save()
        return True

    def _adopt(self, project, path) -> None:
        """Make `project` the current project (after New or Open) and show the Setup screen."""
        self.project, self.path = project, path
        self.dirty = False
        self.recalculate(mark=False)
        self.screens["rooms"].index = None          # forget which room / segment was open
        self.screens["duct"].index = None
        self.current = "setup"
        self.show("setup")

    def new_project(self, building_type: str) -> None:
        if self._confirm_discard():
            self._adopt(library.new_project(building_type), None)

    def open_file(self) -> None:
        if not self._confirm_discard():
            return
        path = filedialog.askopenfilename(parent=self, title="Open project", filetypes=FILETYPES)
        if path:
            self._open_path(path)

    def _open_path(self, path: str) -> bool:
        try:
            project = load_project(path)
        except ProjectFileError as err:
            messagebox.showerror("Could not open the file", str(err), parent=self)
            return False                                      # the current project is untouched
        self._adopt(project, path)
        return True

    def open_example(self) -> None:
        if not self._confirm_discard():
            return
        if not EXAMPLE.exists():
            messagebox.showerror("Example not found", f"{EXAMPLE} is missing.", parent=self)
            return
        try:
            project = load_project(str(EXAMPLE))
        except ProjectFileError as err:
            messagebox.showerror("Could not open the example", str(err), parent=self)
            return
        self._adopt(project, None)                            # no path, so Save asks where to put a copy

    def save(self) -> bool:
        if not self.screens[self.current].commit(show=True):
            return False
        if not self.path:
            return self.save_as()
        return self._write(self.path)

    def save_as(self) -> bool:
        if not self.screens[self.current].commit(show=True):
            return False
        path = filedialog.asksaveasfilename(parent=self, title="Save project as", filetypes=FILETYPES,
                                            defaultextension=EXTENSION, initialfile=f"{self.project.name}{EXTENSION}")
        if not path:
            return False
        if not path.endswith(EXTENSION):
            path += EXTENSION
        return self._write(path)

    def _write(self, path: str) -> bool:
        try:
            save_project(self.project, path)
        except ProjectFileError as err:
            messagebox.showerror("Could not save", str(err), parent=self)
            return False
        self.path, self.dirty = path, False
        self._update_status()
        return True

    # ================================================================ exports
    def _need_results(self) -> bool:
        if self.building is None:
            messagebox.showwarning("Nothing to export", "Fix the problems on the Results screen first; "
                                   "there are no calculated loads yet.", parent=self)
            return False
        return True

    def export_csv(self) -> None:
        if not self._need_results():
            return
        path = filedialog.asksaveasfilename(parent=self, title="Export CSV", defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")], initialfile=f"{self.project.name}.csv")
        if path:
            try:
                export_csv(self.project, self.building, path)
            except OSError as err:
                messagebox.showerror("Could not export", str(err), parent=self)

    def report_text(self) -> str:
        """Build the report, running the duct and code calculations first so it never contains stale numbers."""
        self.screens["duct"].calculate()
        self.screens["code"].run()
        warnings = [str(i) for i in self.issues if i.level == "warning"]
        return text_report(self.project, self.building, self.duct_results, self.baseline, self.recommendation,
                           warnings)

    def export_report(self) -> None:
        if not self._need_results():
            return
        path = filedialog.asksaveasfilename(parent=self, title="Export report", defaultextension=".txt",
                                            filetypes=[("Text", "*.txt")], initialfile=f"{self.project.name} report.txt")
        if path:
            try:
                export_text(path, self.report_text())
            except OSError as err:
                messagebox.showerror("Could not export", str(err), parent=self)

    # ================================================================ misc
    def open_library(self, name: str) -> None:
        dialogs.LibraryEditor(self, name)

    def quit_app(self) -> None:
        if self._confirm_discard():
            self.destroy()
