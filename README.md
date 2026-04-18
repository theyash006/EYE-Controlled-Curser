# 👁️ AI Eye-Controlled Computer System v2.0

> **Complete hands-free computer control using eye movement and blink gestures.**
> Python 3.11/3.12 · OpenCV · MediaPipe · scikit-learn · Kalman filter

---

## 📁 Project Structure

```
eye_control/
│
├── main.py                  ← Entry point — run this
├── config.py                ← Config manager (loads config.yaml)
├── config.yaml              ← All tunable parameters
├── setup_models.py          ← One-time MediaPipe model download
├── requirements.txt
├── calibration_data.json    ← Auto-generated after first calibration
├── eye_control.log          ← Auto-generated session log
│
├── core/
│   ├── vision_module.py     ← Webcam + MediaPipe/cascade face detection
│   ├── eye_tracking.py      ← Gaze estimation + head-pose compensation
│   ├── blink_detection.py   ← EAR blink classifier (all patterns)
│   ├── calibration.py       ← Calibration UI + Ridge Regression mapping
│   ├── cursor_control.py    ← Kalman filter + OS cursor movement
│   └── actions.py           ← Volume, brightness, clicks, audio feedback
│
├── utils/
│   ├── logger.py            ← Coloured console + rotating file logging
│   ├── overlay.py           ← Debug overlay renderer
│   └── performance.py       ← FPS / frame-time monitor
│
├── assets/
│   └── face_landmarker.task ← Downloaded by setup_models.py
│
└── tests/
    ├── test_config.py
    ├── test_blink_detection.py
    ├── test_calibration.py
    ├── test_cursor_control.py
    ├── test_eye_tracking.py
    ├── test_actions.py
    └── test_performance.py
```

---

## ⚡ Quick Start (Windows — Python 3.11)

### Step 1 — Create virtual environment

```bat
py -3.11 -m venv venv
venv\Scripts\activate
```

### Step 2 — Install dependencies

```bat
pip install -r requirements.txt
```

### Step 3 — Download MediaPipe face model (~6 MB, one time)

```bat
python setup_models.py
```

> **No internet?** The system automatically falls back to OpenCV Haar
> cascade detection. Tracking accuracy is lower but fully functional.

### Step 4 — Run

```bat
python main.py
```

On **first launch** a fullscreen calibration wizard opens.
Look at each dot until it turns solid cyan, then it advances automatically.
Calibration data is saved to `calibration_data.json` and reloaded on every
subsequent launch — no recalibration needed unless you move your camera.

---

## 🎮 Keyboard Controls

| Key | Action |
|-----|--------|
| `q` | Quit |
| `r` | Re-run full calibration |
| `p` | Pause / Resume tracking |
| `d` | Toggle debug overlay |
| `+` or `=` | Increase cursor sensitivity |
| `-` | Decrease cursor sensitivity |
| `ESC` (in calibration) | Cancel calibration |

---

## 🧿 Blink Gesture Reference

| Gesture | How to do it | Action |
|---------|-------------|--------|
| **Single blink** | Close both eyes briefly (<1 s), open | Left click |
| **Left wink** | Close left eye only | Left click |
| **Right wink** | Close right eye only | Right click |
| **Double blink** | Blink twice within 0.9 s | Volume Down |
| **Long blink** | Hold eyes closed 1.0–1.9 s | Brightness Up |
| **Very long blink** | Hold eyes closed ≥ 2.0 s | Brightness Down |
| **Corner hold** | Hold gaze in top-left corner 2 s | Emergency Stop |

> **Tip:** For single blink to register as a *click* (not just a blink),
> close your eyes firmly — the EAR must drop below `intentional_blink_ear`
> (0.17 by default). A gentle natural blink is ignored.

---

## ⚙️ Tuning Guide (`config.yaml`)

### Blink too sensitive / too many false clicks
```yaml
ear_threshold:         0.23    # raise threshold (0.18–0.25)
intentional_blink_ear: 0.19   # raise intentional threshold
blink_cooldown_sec:    0.5     # longer debounce
```

### Cursor shaky / jumpy
```yaml
kalman_measure_noise: 0.5     # increase (0.1–2.0)
kalman_process_noise: 0.0005  # decrease for more smoothing
cursor_sensitivity:   0.7     # reduce sensitivity
```

### Cursor doesn't reach screen edges
```yaml
cursor_sensitivity: 1.4       # increase sensitivity
```
Then re-calibrate (`r` key) and look all the way to the corners.

### Tracking drifts after 10–15 minutes
```yaml
auto_recal_interval_sec: 180  # recalibrate every 3 minutes
auto_recal_drift_px:     25   # lower drift trigger
```

### Low FPS / performance
```yaml
camera_width:  320
camera_height: 240            # reduce resolution
camera_fps:    20
```

### Low light / dark room
The system auto-applies CLAHE enhancement when luminance < 80/255.
For very dark environments, add a small lamp directed at your face.

---

## 🧠 Architecture

### Detection Backends (auto-selected at startup)

| Backend | When used | Accuracy |
|---------|-----------|----------|
| **MediaPipe FaceLandmarker** | `assets/face_landmarker.task` present | ★★★★★ |
| **OpenCV Haar Cascade** | MediaPipe model missing | ★★★☆☆ |

### Gaze Pipeline
```
Webcam → CLAHE → FaceMesh (478 landmarks)
       → iris centres (pts 468, 473)
       → EMA smoothing (α = 0.35)
       → head-pose compensation (solvePnP)
       → Ridge Regression calibration mapping
       → Kalman filter (2D constant-velocity)
       → pyautogui moveTo()
```

### Blink Pipeline
```
Landmarks → EAR (left + right, 5-frame rolling avg)
          → per-eye state machine (open/closed)
          → pattern classifier (single/double/long/wink)
          → confidence score
          → cooldown debounce
          → action dispatch
```

### Calibration Model
Degree-2 polynomial Ridge Regression:

```
Input features:  [gx, gy, gx², gy², gx·gy]
Output (two separate models):  screen_x,  screen_y
```

Handles nonlinear distortion near screen edges. Falls back to bilinear
interpolation if scikit-learn is unavailable.

---

## 🧪 Running Tests

```bat
python -m unittest discover -s tests -p "test_*.py" -v
```

76 tests covering all core modules. No external test framework required.

---

## 🔧 Troubleshooting

| Problem | Fix |
|---------|-----|
| `RuntimeError: Cannot open camera 0` | Change `camera_index` in config.yaml to 1 or 2 |
| `ModuleNotFoundError: pyautogui` | `pip install pyautogui` |
| `ModuleNotFoundError: pycaw` | `pip install pycaw comtypes` (Windows only) |
| Cursor never moves | Ensure confidence > 0.4 (shown in debug overlay) |
| Calibration keeps failing | Improve lighting; ensure face fills at least 30% of frame |
| Volume control not working | pycaw requires Windows + active audio device |
| Emergency stop triggered accidentally | Increase `emergency_corner_margin_px` to 50 or reduce `emergency_stop_hold_sec` |

---

## 🚀 Upgrade Path

- **Neural gaze model** — replace Ridge Regression with a lightweight CNN
  (MobileNetV3) trained on MPIIGaze or GazeCapture datasets.
- **User behaviour learning** — adapt EAR thresholds per user over sessions
  using a simple online exponential moving average.
- **Multi-monitor support** — extend calibration across multiple displays.
- **ROS 2 bridge** — publish `/gaze/screen_pos` topic for robotics integration.

---

## 📄 License

MIT — free to use, modify, and distribute.

*Built for accessible computing — control your computer with just your eyes.* 👁️
