"""
main.py  — v3
=============
Passes EAR values and calibration quality to overlay.
Shows backend info. Handles new blink events (scroll etc).
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Optional, Tuple

import cv2

_ROOT = Path(__file__).parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from utils.logger import setup_logging
from config import Config
from core.vision_module import VisionModule
from core.eye_tracking import EyeTracker
from core.blink_detection import BlinkDetector
from core.calibration import CalibrationSystem
from core.cursor_control import CursorController
from core.actions import ActionExecutor
from utils.overlay import DebugOverlay
from utils.performance import PerformanceMonitor


class EyeControlSystem:

    IDLE      = "IDLE"
    CALIB     = "CALIBRATING"
    RUNNING   = "RUNNING"
    PAUSED    = "PAUSED"
    EMERGENCY = "EMERGENCY_STOP"
    WIN       = "Eye Control System v3  —  q=quit"

    def __init__(self) -> None:
        self.config = Config()
        setup_logging(self.config.get("log_level", "INFO"))
        self.log = logging.getLogger(self.__class__.__name__)

        self.state   = self.IDLE
        self._alive  = False
        self._frames = 0
        self._t0     = 0.0

        self.log.info("Initialising subsystems…")
        self.vision     = VisionModule(self.config)
        self.tracker    = EyeTracker(self.config)
        self.blinker    = BlinkDetector(self.config)
        self.calibrator = CalibrationSystem(self.config)
        self.cursor     = CursorController(self.config)
        self.actions    = ActionExecutor(self.config)
        self.overlay    = DebugOverlay(self.config)
        self.perf       = PerformanceMonitor()

        self._corner_start: Optional[float] = None
        self._corner_thresh = float(self.config.get("emergency_stop_hold_sec", 2.0))
        self._corner_margin = int(self.config.get("emergency_corner_margin_px", 80))
        self._session_t     = time.time()

        self.log.info("Backend: %s", self.vision.backend)

    def start(self) -> None:
        self._alive = True
        self._t0    = time.time()

        if not self.calibrator.load_calibration():
            self.log.info("No calibration — launching wizard.")
            self._calibrate()
        else:
            self.log.info("Calibration loaded (error=%.1fpx).",
                          self.calibrator.calibration_error_px)

        self._loop()

    def stop(self) -> None:
        self._alive = False
        self.vision.release()
        cv2.destroyAllWindows()
        elapsed = time.time() - self._t0
        self.log.info("Session: %.1fs  %d frames  %.1f fps",
                      elapsed, self._frames, self._frames/(elapsed+1e-9))

    def _calibrate(self) -> None:
        self.state = self.CALIB
        ok = self.calibrator.run(self.vision, self.tracker)
        if not ok:
            self.log.warning("Calibration skipped — direct mapping active.")
        else:
            self.actions.play_audio_feedback("calibration")
        self.state = self.IDLE

    def _loop(self) -> None:
        self.state = self.RUNNING
        self.log.info("Tracking started. q=quit r=recal p=pause d=debug +/-=sens")

        while self._alive:
            self.perf.tick()

            ret, frame = self.vision.read_frame()
            if not ret or frame is None:
                time.sleep(0.005); continue
            self._frames += 1

            lm, bbox = self.vision.process_frame(frame)

            if lm is None:
                self.overlay.render_no_face(frame)
                self._show(frame); continue

            gaze_raw, conf = self.tracker.estimate_gaze(lm, frame.shape)
            screen_pos     = self.calibrator.map_to_screen(gaze_raw)
            smooth_pos     = self.cursor.smooth(screen_pos)
            smooth_pos     = self.tracker.compensate_head_pose(smooth_pos, lm)

            if self.state == self.RUNNING and conf > 0.40:
                self.cursor.move(smooth_pos)

            blink = None
            if self.state == self.RUNNING:
                blink = self.blinker.process(lm, frame)

            if blink and conf > 0.35:
                self._dispatch(blink, smooth_pos)

            self._emergency(smooth_pos)
            self._maybe_recal()

            # Compute live EAR for overlay
            ear_l = ear_r = 0.0
            try:
                from scipy.spatial import distance as dist
                from core.blink_detection import _ear
                ear_l = _ear(lm["left_ear_pts"].astype("float32"))
                ear_r = _ear(lm["right_ear_pts"].astype("float32"))
            except Exception:
                pass

            self.overlay.render(frame, {
                "gaze_raw":       gaze_raw,
                "screen_pos":     smooth_pos,
                "confidence":     conf,
                "blink_event":    blink,
                "fps":            self.perf.fps,
                "state":          self.state,
                "face_bbox":      bbox,
                "landmarks":      lm,
                "backend":        self.vision.backend,
                "ear_l":          round(ear_l, 3),
                "ear_r":          round(ear_r, 3),
                "ear_threshold":  round(self.blinker.threshold, 3),
                "ear_calibrated": self.blinker._calibrated,
                "cal_error_px":   self.calibrator.calibration_error_px,
            })
            self._show(frame)

        self.stop()

    def _dispatch(self, ev: dict, pos: Tuple[int,int]) -> None:
        t = ev["type"]
        icons = {"single":"🖱","double":"🔉","long":"☀","very_long":"🌑",
                 "left_only":"←","right_only":"→"}
        self.overlay.push_notification(
            f"{t:<12} c={ev['confidence']:.2f}", icons.get(t,"•")
        )

        if t == "single":
            if ev["eye"] == "right": self.actions.right_click(pos)
            else:                    self.actions.left_click(pos)
        elif t == "left_only":   self.actions.left_click(pos)
        elif t == "right_only":  self.actions.right_click(pos)
        elif t == "double":      self.actions.volume_down()
        elif t == "long":        self.actions.brightness_up()
        elif t == "very_long":   self.actions.brightness_down()

    def _emergency(self, pos: Tuple[int,int]) -> None:
        x, y     = pos
        in_corner = x < self._corner_margin and y < self._corner_margin
        if in_corner:
            if self._corner_start is None:
                self._corner_start = time.time()
            elif time.time()-self._corner_start >= self._corner_thresh:
                self.log.warning("EMERGENCY STOP")
                self.actions.play_audio_feedback("emergency_stop")
                self.state = self.EMERGENCY
                self._alive = False
        else:
            self._corner_start = None

    def _maybe_recal(self) -> None:
        drift    = self.calibrator.get_drift_estimate()
        interval = float(self.config.get("auto_recal_interval_sec", 300))
        thresh   = float(self.config.get("auto_recal_drift_px",     35))
        if drift > thresh and (time.time()-self._session_t) > interval:
            self.log.info("Auto-recal triggered (drift=%.1fpx)", drift)
            self.state = self.CALIB
            self.calibrator.quick_recalibrate(self.vision, self.tracker)
            self.state = self.RUNNING
            self._session_t = time.time()

    def _show(self, frame) -> None:
        cv2.imshow(self.WIN, frame)
        k = cv2.waitKey(1) & 0xFF
        if   k == ord("q"): self._alive = False
        elif k == ord("r"):
            self._calibrate(); self.state = self.RUNNING
        elif k == ord("p"):
            self.state = self.PAUSED if self.state==self.RUNNING else self.RUNNING
            self.log.info("State → %s", self.state)
        elif k == ord("d"):
            self.config.toggle("debug_overlay")
        elif k in (ord("+"), ord("=")):
            self.cursor.set_sensitivity(min(4.0, self.cursor.sens+0.1))
        elif k == ord("-"):
            self.cursor.set_sensitivity(max(0.5, self.cursor.sens-0.1))
        elif k == ord("c"):
            # Force recalibration
            self._calibrate(); self.state = self.RUNNING
        elif k == ord("r"):
            self.blinker._calibrated = False
            self.blinker._warmup_buf.clear()
            self.log.info("EAR threshold reset — recalibrating…")


def main() -> None:
    print("""
╔═══════════════════════════════════════════════════════════════╗
║        AI Eye-Controlled Computer System  v3.0              ║
║                                                               ║
║  Keyboard:  q=quit  r=recalibrate  p=pause  d=debug          ║
║             +/-=sensitivity   c=force-recalibrate            ║
║                                                               ║
║  Blink map:                                                   ║
║    Single blink     → Left click                             ║
║    Right wink       → Right click                            ║
║    Double blink     → Volume down                            ║
║    Long blink 1s    → Brightness up                          ║
║    Long blink 2s    → Brightness down                        ║
║    Corner hold 2s   → Emergency stop                         ║
║                                                               ║
║  TIP: Wait 3s after starting — EAR auto-calibrates to you.  ║
╚═══════════════════════════════════════════════════════════════╝
    """)
    sys = EyeControlSystem()
    try:
        sys.start()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.stop()
    except Exception as e:
        logging.getLogger("main").exception("Fatal: %s", e)
        sys.stop()
        raise


if __name__ == "__main__":
    main()
