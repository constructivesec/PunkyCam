"""
PunkyCam - Screen capture loop
Prefers dxcam for low-latency capture; falls back to mss.
"""
import logging
import threading
import time
from typing import Callable, Optional

import numpy as np

log = logging.getLogger("punkycam")

_dxcam_available = False
try:
    import dxcam
    _dxcam_available = True
except ImportError:
    pass

try:
    import mss
    import mss.tools
except ImportError:
    mss = None


class ScreenCapture:
    """
    Runs a background thread that captures the specified screen region
    and calls frame_callback(np.ndarray[H, W, 3]) for each frame.
    Frame is always RGB.
    """

    def __init__(self,
                 region: dict,
                 fps: int,
                 scale: int,
                 frame_callback: Callable[[np.ndarray], None],
                 error_callback: Optional[Callable[[Exception], None]] = None):
        self.region = region
        self.fps = fps
        self.scale = scale  # percent
        self.frame_callback = frame_callback
        self.error_callback = error_callback
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._dx_camera = None
        self._use_dxcam = False

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="CaptureThread")
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=3.0)
        self._cleanup_dx()

    def update_region(self, region: dict):
        self.region = region

    def update_settings(self, fps: int, scale: int):
        self.fps = fps
        self.scale = scale

    def _cleanup_dx(self):
        if self._dx_camera:
            try:
                self._dx_camera.stop()
            except Exception:
                pass
            self._dx_camera = None

    def _init_dxcam(self) -> bool:
        if not _dxcam_available:
            return False
        try:
            r = self.region
            left, top = r["x"], r["y"]
            right, bottom = left + r["width"], top + r["height"]
            self._dx_camera = dxcam.create(output_color="RGB")
            self._dx_camera.start(
                region=(left, top, right, bottom),
                target_fps=self.fps,
                video_mode=True
            )
            log.info("dxcam capture initialized")
            return True
        except Exception as e:
            log.warning(f"dxcam init failed, falling back to mss: {e}")
            self._cleanup_dx()
            return False

    def _grab_dxcam(self) -> Optional[np.ndarray]:
        if not self._dx_camera:
            return None
        frame = self._dx_camera.get_latest_frame()
        return frame  # already RGB ndarray

    def _grab_mss(self, sct) -> Optional[np.ndarray]:
        r = self.region
        monitor = {"left": r["x"], "top": r["y"],
                   "width": r["width"], "height": r["height"]}
        img = sct.grab(monitor)
        # mss returns BGRA
        arr = np.frombuffer(img.raw, dtype=np.uint8).reshape(img.height, img.width, 4)
        return arr[:, :, 2::-1].copy()  # BGRA -> RGB

    def _apply_scale(self, frame: np.ndarray) -> np.ndarray:
        if self.scale == 100:
            return frame
        try:
            from PIL import Image
            h, w = frame.shape[:2]
            new_w = max(1, int(w * self.scale / 100))
            new_h = max(1, int(h * self.scale / 100))
            img = Image.fromarray(frame)
            img = img.resize((new_w, new_h), Image.BILINEAR)
            return np.asarray(img)
        except Exception:
            return frame

    def _run(self):
        interval = 1.0 / max(1, self.fps)
        use_dx = self._init_dxcam()
        self._use_dxcam = use_dx

        if not use_dx and mss is None:
            err = RuntimeError("Neither dxcam nor mss is available for screen capture.")
            log.error(str(err))
            if self.error_callback:
                self.error_callback(err)
            return

        sct = None
        if not use_dx:
            sct = mss.mss()

        log.info(f"Capture started ({'dxcam' if use_dx else 'mss'}), "
                 f"{self.fps} FPS, region={self.region}")

        while not self._stop_event.is_set():
            t0 = time.perf_counter()
            try:
                if use_dx:
                    frame = self._grab_dxcam()
                else:
                    frame = self._grab_mss(sct)

                if frame is not None and frame.size > 0:
                    frame = self._apply_scale(frame)
                    self.frame_callback(frame)

            except Exception as e:
                log.error(f"Capture error: {e}")
                if self.error_callback:
                    self.error_callback(e)
                time.sleep(0.5)

            elapsed = time.perf_counter() - t0
            remaining = interval - elapsed
            if remaining > 0:
                time.sleep(remaining)

        if sct:
            sct.close()
        self._cleanup_dx()
        log.info("Capture stopped")


def validate_region(region: dict) -> bool:
    """Check if region is plausibly on-screen."""
    if not region:
        return False
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.destroy()
    except Exception:
        return True  # can't check - assume ok

    x, y = region.get("x", 0), region.get("y", 0)
    w, h = region.get("width", 0), region.get("height", 0)
    if w <= 0 or h <= 0:
        return False
    # Allow some leniency for multi-monitor setups
    if x + w < 0 or y + h < 0:
        return False
    if x > sw * 4 or y > sh * 4:
        return False
    return True
