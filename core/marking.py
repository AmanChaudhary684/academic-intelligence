"""Automatic marking for choice and numeric answers, PRD module AC-M4."""
from decimal import Decimal

# Factor to the base unit, grouped by physical quantity.
UNITS = {
    "V": ("voltage", "1"), "mV": ("voltage", "0.001"),
    "A": ("current", "1"), "mA": ("current", "0.001"),
    "Ω": ("resistance", "1"), "mΩ": ("resistance", "0.001"), "kΩ": ("resistance", "1000"),
}


def mark_choice(chosen: str, key: str) -> bool:
    return chosen == key


def mark_numeric(value, unit: str, key, key_unit: str, tolerance) -> bool:
    """Right if |answer - key| <= tolerance, after converting units.
    The tolerance is in the key's unit. Decimal avoids float errors at the boundary."""
    quantity, factor = UNITS[unit]
    key_quantity, key_factor = UNITS[key_unit]
    if quantity != key_quantity:
        return False
    converted = Decimal(str(value)) * Decimal(factor) / Decimal(key_factor)
    return abs(converted - Decimal(str(key))) <= Decimal(str(tolerance))
