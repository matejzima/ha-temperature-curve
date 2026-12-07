"""Constants for the Temperature Curve integration."""

from __future__ import annotations

DOMAIN = "temperature_curve"
VERSION = "0.1.0"

DAY_MINUTES = 1440
MAX_POINTS = 48

CONF_MIN_TEMP = "min_temp"
CONF_MAX_TEMP = "max_temp"
CONF_PRECISION = "precision"

DEFAULT_MIN_TEMP = 5.0
DEFAULT_MAX_TEMP = 30.0
DEFAULT_PRECISION = 0.1
PRECISION_OPTIONS = ["0.1", "0.5", "1"]

OFFSET_MIN = -5.0
OFFSET_MAX = 5.0
OFFSET_STEP = 0.5

DEFAULT_PRESET = "Default"
# Stored format: t = minute of day (0..1439), v = temperature in °C.
# Two points per transition give a plateau with a smooth ramp between them.
DEFAULT_POINTS: list[dict[str, float]] = [
    {"t": 330, "v": 18.5},  # 05:30
    {"t": 390, "v": 21.0},  # 06:30
    {"t": 1290, "v": 21.0},  # 21:30
    {"t": 1350, "v": 18.5},  # 22:30
]

STORAGE_VERSION = 1

CARD_FILENAME = "temperature-curve-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILENAME}"

ATTR_POINTS = "points"
ATTR_PRESET = "preset"
ATTR_NAME = "name"
ATTR_ACTIVATE = "activate"
ATTR_TIME = "time"
ATTR_TEMPERATURE = "temperature"

SERVICE_SET_POINTS = "set_points"
SERVICE_SAVE_PRESET = "save_preset"
SERVICE_DELETE_PRESET = "delete_preset"
