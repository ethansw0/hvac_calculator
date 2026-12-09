"""dialogs.py - the Library editor window and the Help window.

Both are separate windows (CTkToplevel) that open from the menu bar.
"""

from __future__ import annotations

import customtkinter as ctk
from tkinter import messagebox

from hvac import library

from .help_text import HELP_TEXT
from .widgets import ERROR, MUTED, OK


class LibraryEditor(ctk.CTkToplevel):
    """Edit one of the data/*.json tables as text. Saving checks that it is valid JSON first."""

    def __init__(self, app, initial: str):
        super().__init__(app)
        self.app = app
        self.title("Library editor")
        self.geometry("820x640")
        self.transient(app)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(top, text="Data table", font=ctk.CTkFont(size=12)).pack(side="left")
        self.menu = ctk.CTkOptionMenu(top, values=list(library.DATA_FILES), width=220, command=lambda _v: self._load())
        self.menu.pack(side="left", padx=10)
        ctk.CTkButton(top, text="Save", width=80, command=self._save).pack(side="right")
        ctk.CTkButton(top, text="Reload from disk", width=130, fg_color="#5f6368", hover_color="#4a4d51",
                      command=self._load).pack(side="right", padx=8)
        ctk.CTkLabel(self, text="A value of null means 'not entered'. Save refuses text that is not valid JSON, and the "
                     "file on disk is left unchanged.", text_color=MUTED, font=ctk.CTkFont(size=12),
                     wraplength=780, justify="left").pack(anchor="w", padx=14)
        self.message = ctk.CTkLabel(self, text="", anchor="w", font=ctk.CTkFont(size=12))
        self.message.pack(anchor="w", padx=14, pady=2)
        self.text = ctk.CTkTextbox(self, font=ctk.CTkFont(family="DejaVu Sans Mono", size=12), wrap="none")
        self.text.pack(fill="both", expand=True, padx=14, pady=(2, 14))
        self.menu.set(initial)
        self._load()

    def _filename(self) -> str:
        return library.DATA_FILES[self.menu.get()]

    def _load(self) -> None:
        try:
            content = library.read_text(self._filename())
        except OSError as err:
            self.message.configure(text=f"Could not read the file: {err}", text_color=ERROR)
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.message.configure(text=f"Loaded {self._filename()}", text_color=MUTED)

    def _save(self) -> None:
        try:
            library.save_text(self._filename(), self.text.get("1.0", "end"))
        except library.LibraryError as err:
            self.message.configure(text=str(err), text_color=ERROR)
            return
        self.message.configure(text=f"Saved {self._filename()}. Recalculated with the new values.", text_color=OK)
        self.app.recalculate()
        self.app.refresh_all()


class HelpWindow(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.title("Formulas and assumptions")
        self.geometry("860x700")
        self.transient(app)
        box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="DejaVu Sans Mono", size=12), wrap="word")
        box.pack(fill="both", expand=True, padx=14, pady=14)
        box.insert("1.0", HELP_TEXT)
        box.configure(state="disabled")


def about(app) -> None:
    messagebox.showinfo("About", "HVAC Load and Duct Sizing Calculator\nBYU CCE 270 final project\nEthan Woolley\n\n"
                        "A peak design estimate for learning and early design, not a certified Manual J calculation.",
                        parent=app)
