"""units.py - constants and small unit conversions used by every other module.

All numbers in this app are US customary: Btu/h, CFM, ft, ft^2, in., deg F, tons.
Keeping the constants in one place means a wrong conversion factor can only be wrong once.
"""

# 1 ton of cooling = 12,000 Btu/h (by definition: melting one ton of ice per day).
BTUH_PER_TON = 12_000.0

# 1 watt of electrical power becomes 3.413 Btu/h of heat (the course sheet uses 3.413).
BTUH_PER_WATT = 3.413

# Sensible-heat constant for standard (sea-level) air: 1.08 = 60 min/h x 0.075 lb/ft^3 x 0.24 Btu/lb-F.
SEA_LEVEL_AIR_FACTOR = 1.08

# Sensible heat given off by one seated person, in Btu/h (course sheet value, editable in the app).
DEFAULT_PEOPLE_BTUH = 300.0

# Minutes per hour. Used to turn air changes per HOUR into CFM (cubic feet per MINUTE).
MINUTES_PER_HOUR = 60.0


def watts_to_btuh(watts: float) -> float:
    """Convert electrical watts (W) to heat output in Btu/h."""
    return watts * BTUH_PER_WATT


def tons_to_btuh(tons: float) -> float:
    """Convert refrigeration tons to Btu/h."""
    return tons * BTUH_PER_TON


def btuh_to_tons(btuh: float) -> float:
    """Convert Btu/h to refrigeration tons."""
    return btuh / BTUH_PER_TON
