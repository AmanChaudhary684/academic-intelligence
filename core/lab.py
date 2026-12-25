"""Ohm's law experiment, PRD module AC-M2. Readings are computed on the server only."""
import random

V_MIN, V_MAX = 0.0, 6.0
NOISE = 0.02       # standard deviation as a share of the true value
PRECISION = 2      # ammeter reads to 0.01 A


class LabError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def read_current(voltage: float, resistance: float, seed: int, reading_no: int) -> float:
    """Same seed and reading number always give the same value."""
    if not V_MIN <= voltage <= V_MAX:
        raise LabError("OUT_OF_RANGE", "This model is valid from 0 to 6 V.")
    rng = random.Random(f"{seed}:{reading_no}")
    true_current = voltage / resistance
    return round(true_current * (1 + rng.gauss(0, NOISE)), PRECISION)


def check_client_value(client: float, server: float) -> None:
    if round(client, PRECISION) != server:
        raise LabError("RESULT_MISMATCH", "The reading does not match the server's value.")


def fit_resistance(readings: list[tuple[float, float]]) -> float:
    """Best straight line through zero: R = sum(V*I) / sum(I*I)."""
    denominator = sum(i * i for _, i in readings)
    if denominator == 0:
        raise LabError("NO_CURRENT", "Take readings at voltages above zero.")
    return sum(v * i for v, i in readings) / denominator


def check_submittable(readings: list[tuple[float, float]]) -> None:
    if len(readings) < 5 or len({v for v, _ in readings}) < 4:
        raise LabError("TOO_FEW_READINGS", "Take at least 5 readings at 4 or more different voltages.")
