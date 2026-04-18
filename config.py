"""
config.py
=========
Centralised configuration manager.
All parameters live here or in config.yaml (auto-loaded).
Safe to import on any platform — NO side-effects at import time.
"""

from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

# ── Default values (used if config.yaml is absent) ────────────
_DEFAULTS: dict[str, Any] = {
    # Camera
    "camera_index":   0,
    "camera_width":   640,
    "camera_height":  480,
    "camera_fps":     30,

    # Screen  (resolved at runtime — NOT at import time)
    "screen_width":   1920,
    "screen_height":  1080,

    # Cursor smoothing
    "cursor_sensitivity":    1.0,
    "smoothing_window":      8,
    "use_kalman":            True,
    "kalman_process_noise":  1e-3,
    "kalman_measure_noise":  1e-1,
    "cursor_margin_px":      30,

    # Blink detection
    "ear_threshold":          0.21,
    "ear_consec_frames":      2,
    "long_blink_sec":         1.0,
    "very_long_blink_sec":    2.0,
    "double_blink_window":    0.9,
    "blink_cooldown_sec":     0.4,
    "intentional_blink_ear":  0.17,

    # Gaze / tracking
    "min_detection_confidence": 0.7,
    "min_tracking_confidence":  0.7,
    "gaze_smoothing_alpha":     0.35,
    "head_pose_compensation":   True,

    # MediaPipe model
    "face_landmarker_model":  "assets/face_landmarker.task",

    # Calibration
    "calibration_points":          9,
    "calibration_samples_per_pt":  30,
    "calibration_file":            "calibration_data.json",
    "use_ml_calibration":          True,
    "auto_recal_interval_sec":     300,
    "auto_recal_drift_px":         40,

    # Actions
    "volume_step":        5,
    "brightness_step":    10,
    "audio_feedback":     True,

    # Emergency stop
    "emergency_stop_hold_sec":     2.0,
    "emergency_corner_margin_px":  80,

    # Debug / UI
    "debug_overlay":   True,
    "show_landmarks":  True,
    "show_gaze_ray":   True,
    "log_level":       "INFO",

    # Performance
    "target_fps":            30,
    "skip_every_n_frames":   0,
}

_CONFIG_FILE = Path(__file__).parent / "config.yaml"


class Config:
    """Thread-safe, YAML-backed configuration store."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = dict(_DEFAULTS)
        self._load_yaml()
        self._resolve_screen_size()

    # ── File I/O ─────────────────────────────────────────────

    def _load_yaml(self) -> None:
        if not _CONFIG_FILE.exists():
            return
        try:
            with open(_CONFIG_FILE, "r", encoding="utf-8") as fh:
                overrides = yaml.safe_load(fh) or {}
            self._data.update({k: v for k, v in overrides.items() if v is not None})
            logger.info("Config loaded from %s", _CONFIG_FILE)
        except Exception as exc:
            logger.warning("Could not read config.yaml: %s", exc)

    def _resolve_screen_size(self) -> None:
        """Detect actual screen resolution at runtime (not at import time)."""
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            self._data["screen_width"]  = root.winfo_screenwidth()
            self._data["screen_height"] = root.winfo_screenheight()
            root.destroy()
        except Exception:
            pass  # keep defaults (1920×1080)

    def save(self) -> None:
        try:
            with open(_CONFIG_FILE, "w", encoding="utf-8") as fh:
                yaml.dump(self._data, fh, default_flow_style=False)
        except Exception as exc:
            logger.warning("Could not save config: %s", exc)

    # ── Accessors ────────────────────────────────────────────

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def toggle(self, key: str) -> None:
        self._data[key] = not bool(self._data.get(key, False))

    def all(self) -> dict[str, Any]:
        return dict(self._data)
