"""Request validation for the simulated sensor demo (not equipment limits)."""
from math import isfinite

MAX_READING_MAGNITUDE = 1_000_000.0
FLOAT32_MAX = float.fromhex("0x1.fffffep127")
REQUIRED = (
    "temperature_c", "vibration_mms", "pressure_bar",
    "current_a", "cycle_time_s", "output_rate_uph",
)
ALIASES = {
    "temperature_c": "temperature",
    "pressure_bar": "pressure",
    "cycle_time_s": "operating_time",
    "output_rate_uph": "output_rate",
}


class ReadingValidationError(ValueError):
    """Input data is unsuitable for demo inference."""


def _number(name, value):
    if isinstance(value, bool):
        raise ReadingValidationError(f"{name} must be numeric, not boolean")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ReadingValidationError(f"{name} must be numeric") from exc
    if not isfinite(number) or abs(number) > MAX_READING_MAGNITUDE:
        raise ReadingValidationError(f"{name} is outside the finite demo input envelope")
    return number


def normalize_api_readings(data):
    if not isinstance(data, dict) or not data:
        raise ReadingValidationError("Expected a non-empty JSON object")
    missing = [key for key in REQUIRED if key not in data]
    if missing:
        raise ReadingValidationError(f"Missing fields: {missing}")
    readings = {key: _number(key, data[key]) for key in REQUIRED}
    for key in ("vibration_mms", "current_a"):
        if readings[key] < 0:
            raise ReadingValidationError(f"{key} must be non-negative")
    build_features(readings)
    return readings


def build_features(readings):
    """Produce the same six features as the demo training code.

    The legacy API maps cycle_time_s to operating_time. Use a model trained
    with the corresponding input convention; no unit conversion is applied.
    Never accept client-supplied engineered ratios in place of computation.
    """
    if not isinstance(readings, dict):
        raise ReadingValidationError("Expected a mapping of sensor readings")
    values = {}
    for alias, key in ALIASES.items():
        if key not in readings and alias not in readings:
            raise ReadingValidationError(f"Missing model input: {key}")
        values[key] = _number(key, readings[key] if key in readings else readings[alias])
    if values["temperature"] < -273.15:
        raise ReadingValidationError("temperature is below absolute zero")
    for key in ("pressure", "output_rate"):
        if values[key] < 0:
            raise ReadingValidationError(f"{key} must be non-negative")
    if values["operating_time"] <= 0:
        raise ReadingValidationError("cycle/operating time must be positive")
    values["temp_press_ratio"] = values["temperature"] / (values["pressure"] + 1e-6)
    values["efficiency"] = values["output_rate"] / (values["operating_time"] + 1e-6)
    if not all(isfinite(v) and abs(v) <= FLOAT32_MAX for v in values.values()):
        raise ReadingValidationError("Derived features exceed finite float32 range")
    return values
