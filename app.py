"""app.py - start the HVAC Load and Duct Sizing Calculator.

Run it with:    python app.py
"""

from ui.main_window import HVACApp


def main() -> None:
    app = HVACApp()          # builds the window and the six screens
    app.mainloop()           # hands control to the window until it is closed


if __name__ == "__main__":
    main()
