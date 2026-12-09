"""widgets.py - small reusable pieces shared by every screen.

  NumberField  a labelled entry that checks what the user typed and shows a red message under it
  DataTable    a scrolling table (ttk.Treeview) with simple set_rows()
  Banner       a coloured message box for errors, warnings and "all good" notes
  card()       a rounded panel with a title
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Optional

import customtkinter as ctk

from hvac.validation import parse_number

# ---- colours (the app runs in light mode so these always read well) -------------------
PRIMARY = "#1f6aa5"
ERROR = "#b3261e"
ERROR_BG = "#fdecea"
WARN = "#7a5b00"
WARN_BG = "#fff4d6"
OK = "#1b6e2d"
OK_BG = "#e6f4ea"
INFO = "#1f4e79"
INFO_BG = "#e8f1fb"
MUTED = "#5f6368"
CARD_BG = "#f3f5f8"
HEATING_COLOR = "#d9622b"     # warm orange for heating in charts
COOLING_COLOR = "#2b6cb0"     # blue for cooling in charts


def fmt_number(value: float) -> str:
    """Text for an entry box: whole numbers without '.0', others with up to 6 significant digits."""
    if value is None:
        return ""
    if float(value).is_integer() and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.6g}"


class NumberField(ctk.CTkFrame):
    """A label, an entry box, a unit, and a red error line.

    get() parses the box with hvac.validation.parse_number. If the text is not a valid number
    the box gets a red border, the message shows underneath, and get() returns None.
    """

    def __init__(self, master, label: str, unit: str = "", value=0, *, positive=False,
                 minimum: Optional[float] = None, maximum: Optional[float] = None,
                 allow_blank=False, width=100, on_enter=None):
        super().__init__(master, fg_color="transparent")
        self.label_text, self.positive = label, positive
        self.minimum, self.maximum, self.allow_blank = minimum, maximum, allow_blank
        self.columnconfigure(0, weight=0)
        self.title = ctk.CTkLabel(self, text=label, anchor="w", font=ctk.CTkFont(size=12))
        self.title.grid(row=0, column=0, columnspan=2, sticky="w")
        self.entry = ctk.CTkEntry(self, width=width)
        self.entry.grid(row=1, column=0, sticky="w")
        self.unit = ctk.CTkLabel(self, text=unit, text_color=MUTED, font=ctk.CTkFont(size=12))
        self.unit.grid(row=1, column=1, sticky="w", padx=(6, 0))
        self.message = ctk.CTkLabel(self, text="", text_color=ERROR, anchor="w", justify="left",
                                    wraplength=230, font=ctk.CTkFont(size=11))
        self.message.grid(row=2, column=0, columnspan=2, sticky="w")
        self.message.grid_remove()
        self._normal_border = self.entry.cget("border_color")
        self.set(value)
        if on_enter:
            self.entry.bind("<Return>", lambda _e: on_enter())

    # ---- reading and writing ----
    def set(self, value) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, "" if value is None else fmt_number(value))
        self.clear_error()

    def raw(self) -> str:
        return self.entry.get()

    def parse(self):
        """Parse the box WITHOUT touching the display. Returns a validation.Parsed (value / error / note)."""
        return parse_number(self.raw(), self.label_text, allow_blank=self.allow_blank,
                            minimum=self.minimum, maximum=self.maximum, positive=self.positive)

    def peek(self) -> Optional[float]:
        """The number in the box, or None if blank or invalid. Silent. Used for live 'derived value' labels."""
        return self.parse().value

    @property
    def is_valid(self) -> bool:
        return self.parse().error is None

    def bind_edit(self, on_edit=None, on_commit=None) -> None:
        """on_edit fires after every key press (quiet); on_commit when the box loses focus or Enter is pressed."""
        if on_edit:
            self.entry.bind("<KeyRelease>", lambda _e: on_edit())
        if on_commit:
            self.entry.bind("<FocusOut>", lambda _e: on_commit())
            self.entry.bind("<Return>", lambda _e: on_commit())

    def get(self) -> Optional[float]:
        """Parse, show any error under the box, and return the number (None if blank-allowed or invalid)."""
        result = parse_number(self.raw(), self.label_text, allow_blank=self.allow_blank,
                              minimum=self.minimum, maximum=self.maximum, positive=self.positive)
        if result.error:
            self.show_error(result.error)
            return None
        self.clear_error()
        if result.note and result.value is not None:             # e.g. "1,000" cleaned to 1000
            self.entry.delete(0, "end")
            self.entry.insert(0, fmt_number(result.value))
            self.message.configure(text=result.note, text_color=MUTED)
            self.message.grid()
        return result.value

    @property
    def is_blank(self) -> bool:
        return self.raw().strip() == ""

    # ---- error display ----
    def show_error(self, text: str) -> None:
        self.entry.configure(border_color=ERROR)
        self.message.configure(text=text, text_color=ERROR)
        self.message.grid()

    def clear_error(self) -> None:
        self.entry.configure(border_color=self._normal_border)
        self.message.configure(text="")
        self.message.grid_remove()

    def set_enabled(self, enabled: bool) -> None:
        self.entry.configure(state="normal" if enabled else "disabled")


class Banner(ctk.CTkFrame):
    """A coloured message box. show(lines, level) fills it; hide() makes it vanish (zero height)."""

    LEVELS = {"error": (ERROR_BG, ERROR), "warning": (WARN_BG, WARN),
              "ok": (OK_BG, OK), "info": (INFO_BG, INFO)}

    def __init__(self, master):
        # width/height 0 lets the frame shrink to nothing when it holds no label.
        super().__init__(master, corner_radius=6, width=0, height=0, fg_color="transparent")
        self.label = ctk.CTkLabel(self, text="", anchor="w", justify="left", wraplength=800,
                                  font=ctk.CTkFont(size=12))
        self.bind("<Configure>", lambda e: self.label.configure(wraplength=max(200, e.width - 30)))

    def show(self, lines, level: str = "info") -> None:
        if isinstance(lines, str):
            lines = [lines]
        if not lines:
            self.hide()
            return
        bg, fg = self.LEVELS[level]
        self.configure(fg_color=bg)
        self.label.configure(text="\n".join(lines), text_color=fg)
        self.label.pack(fill="x", padx=10, pady=6)

    def hide(self) -> None:
        self.label.pack_forget()
        self.configure(fg_color="transparent")


class Form:
    """A bag of NumberFields keyed by name. Not a widget; it just reads and writes them together."""

    def __init__(self):
        self.fields: dict = {}

    def add(self, key: str, field: NumberField) -> NumberField:
        self.fields[key] = field
        return field

    def read(self, show: bool):
        """Parse every field. Returns ({key: value}, all_valid).

        show=True  paint red errors under the bad boxes (used on Enter / focus-out / screen change)
        show=False stay quiet (used while typing, so a half-typed number does not flash red)
        """
        values, ok = {}, True
        for key, f in self.fields.items():
            if show:
                values[key] = f.get()
            else:
                values[key] = f.parse().value
            if f.parse().error is not None:
                ok = False
        return values, ok

    def load(self, source) -> None:
        """Fill each box from the attribute of the same name on `source` (a Room or Project)."""
        for key, f in self.fields.items():
            f.set(getattr(source, key, None))

    def apply(self, target, values: dict) -> None:
        for key, value in values.items():
            setattr(target, key, value)

    def clear_errors(self) -> None:
        for f in self.fields.values():
            f.clear_error()


class Screen(ctk.CTkFrame):
    """Base class for the six screens. The main window calls refresh() when a screen is shown and
    commit() just before leaving it."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

    def refresh(self) -> None:           # project -> widgets
        pass

    def commit(self, show: bool = True) -> bool:     # widgets -> project; False if something is invalid
        return True


def card(master, title: str) -> ctk.CTkFrame:
    """A light grey rounded panel with a bold title; add widgets to the returned frame."""
    frame = ctk.CTkFrame(master, fg_color=CARD_BG, corner_radius=8)
    ctk.CTkLabel(frame, text=title, font=ctk.CTkFont(size=14, weight="bold"), anchor="w").pack(
        anchor="w", padx=12, pady=(10, 4))
    return frame


def screen_header(master, title: str, subtitle: str = "") -> None:
    """Big title (and optional grey subtitle) at the top of a screen."""
    ctk.CTkLabel(master, text=title, font=ctk.CTkFont(size=22, weight="bold"), anchor="w").pack(
        anchor="w", pady=(0, 0))
    if subtitle:
        ctk.CTkLabel(master, text=subtitle, text_color=MUTED, anchor="w", justify="left",
                     font=ctk.CTkFont(size=12)).pack(anchor="w", pady=(0, 8))


_style_ready = False


def apply_ttk_style() -> None:
    """Give ttk.Treeview a clean, readable look (done once)."""
    global _style_ready
    if _style_ready:
        return
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", rowheight=26, background="white", fieldbackground="white",
                    borderwidth=0, foreground="#202124")
    style.configure("Treeview.Heading", background="#e3e8ef", foreground="#202124", relief="flat",
                    padding=(6, 5), borderwidth=0)
    style.map("Treeview", background=[("selected", "#cfe3f7")], foreground=[("selected", "#0b2a45")])
    style.map("Treeview.Heading", background=[("active", "#d5dce6")])
    _style_ready = True


class DataTable(ctk.CTkFrame):
    """A read-only table. columns = [(key, heading, pixel width, anchor), ...]."""

    def __init__(self, master, columns, height=6, on_select=None):
        super().__init__(master, fg_color="transparent")
        apply_ttk_style()
        self.columns = columns
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings",
                                 height=height, selectmode="browse")
        for key, heading, width, anchor in columns:
            self.tree.heading(key, text=heading)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=True)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tree.tag_configure("bad", foreground=ERROR)
        self.tree.tag_configure("total", background="#eef2f7")
        self._on_select = on_select
        self.tree.bind("<<TreeviewSelect>>", self._fire_select)

    def _fire_select(self, _event) -> None:
        if self._on_select:
            self._on_select(self.selected_index())

    def set_rows(self, rows, tags=None) -> None:
        """Replace all rows. `tags` is an optional parallel list of tag names ("bad", "total")."""
        self.tree.delete(*self.tree.get_children())
        for i, row in enumerate(rows):
            tag = (tags[i],) if tags and tags[i] else ()
            self.tree.insert("", "end", iid=str(i), values=list(row), tags=tag)

    def selected_index(self) -> Optional[int]:
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def select(self, index: int) -> None:
        if str(index) in self.tree.get_children():
            self.tree.selection_set(str(index))


def read_only_text(master, height=10, mono=True) -> ctk.CTkTextbox:
    """A scrolling text area the user can read and copy from but not type into."""
    font = ctk.CTkFont(family="DejaVu Sans Mono" if mono else None, size=12)
    box = ctk.CTkTextbox(master, height=height, font=font, wrap="none" if mono else "word")
    box.configure(state="disabled")
    return box


def set_text(box: ctk.CTkTextbox, text: str) -> None:
    """Replace the contents of a read-only CTkTextbox."""
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("1.0", text)
    box.configure(state="disabled")
