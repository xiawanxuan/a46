import json
from pathlib import Path
from typing import Optional

import numpy as np


CONFIG_DIR = Path.home() / ".spectrolab"
CONFIG_FILE = CONFIG_DIR / "device_config.json"


def _ensure_dir():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return _default_config()


def save_config(config: dict):
    _ensure_dir()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)


def _default_config() -> dict:
    return {
        "devices": {
            "default": {
                "name": "默认分光光度计",
                "model": "Generic",
                "wavelength_correction": 0.0,
                "baseline_offset": 0.0,
                "dark_current": 0.0,
                "reference_intensity": 1.0,
                "integration_time_ms": 100,
                "averages": 1,
                "calibration_date": "",
                "calibration_coeffs": [0.0, 1.0, 0.0],
            }
        },
        "active_device": "default",
        "last_open_dir": "",
        "window_geometry": "",
        "plot_settings": {
            "x_unit": "nm",
            "y_unit": "AU",
            "x_min": None,
            "x_max": None,
            "y_min": None,
            "y_max": None,
            "line_width": 1.5,
            "show_grid": True,
            "show_legend": True,
            "legend_position": "upper right",
            "dpi": 300,
        },
        "export_settings": {
            "default_format": "csv",
            "include_metadata": True,
            "png_dpi": 300,
            "png_width_inches": 12,
            "png_height_inches": 8,
        },
    }


def get_active_device(config: Optional[dict] = None) -> dict:
    if config is None:
        config = load_config()
    active = config.get("active_device", "default")
    return config.get("devices", {}).get(active, {})


def update_device(device_id: str, params: dict, config: Optional[dict] = None):
    if config is None:
        config = load_config()
    if "devices" not in config:
        config["devices"] = {}
    if device_id not in config["devices"]:
        config["devices"][device_id] = {}
    config["devices"][device_id].update(params)
    save_config(config)


def set_active_device(device_id: str, config: Optional[dict] = None):
    if config is None:
        config = load_config()
    config["active_device"] = device_id
    save_config(config)


def apply_wavelength_correction(wavelength: np.ndarray, config: Optional[dict] = None) -> np.ndarray:
    device = get_active_device(config)
    correction = device.get("wavelength_correction", 0.0)
    coeffs = device.get("calibration_coeffs", [0.0, 1.0, 0.0])
    corrected = wavelength + correction
    if len(coeffs) >= 2:
        corrected = coeffs[0] + coeffs[1] * wavelength
        if len(coeffs) >= 3:
            corrected += coeffs[2] * wavelength ** 2
    return corrected


def apply_baseline_correction(intensity: np.ndarray, config: Optional[dict] = None) -> np.ndarray:
    device = get_active_device(config)
    offset = device.get("baseline_offset", 0.0)
    dark = device.get("dark_current", 0.0)
    return intensity - offset - dark


def get_plot_settings(config: Optional[dict] = None) -> dict:
    if config is None:
        config = load_config()
    return config.get("plot_settings", _default_config()["plot_settings"])


def save_plot_settings(settings: dict, config: Optional[dict] = None):
    if config is None:
        config = load_config()
    config["plot_settings"].update(settings)
    save_config(config)


def get_export_settings(config: Optional[dict] = None) -> dict:
    if config is None:
        config = load_config()
    return config.get("export_settings", _default_config()["export_settings"])


def save_export_settings(settings: dict, config: Optional[dict] = None):
    if config is None:
        config = load_config()
    config["export_settings"].update(settings)
    save_config(config)
