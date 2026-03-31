"""
PunkyCam - Virtual camera output via pyvirtualcam
Handles live frames, blank frames, and blank frame generation.
"""
import logging
import threading
import time
from typing import Optional

import numpy as np

log = logging.getLogger("punkycam")

try:
    import pyvirtualcam
    _pyvirtualcam_available = True
except ImportError:
    _pyvirtualcam_available = False


def is_driver_available() -> bool:
    """Quick check: attempt to list virtual cam devices."""
    if not _pyvirtualcam_available:
        return False
    try:
        # Try opening with a tiny dummy resolution to detect driver
        with pyvirtualcam.Camera(width=2, height=2, fps=1, fmt=pyvirtualcam.PixelFormat.RGB) as _:
            return True
    except Exception as e:
        msg = str(e).lower()
        return "no cameras" not in msg and "not found" not in msg and "failed" not in msg


class VirtualCamera:
    """
    Accepts frames via push_frame() and sends them to the virtual webcam.
    Runs its own output thread at the configured FPS.
    """

    def __init__(self, width: int, height: int, fps: int):
        self.width = width
        self.height = height
        self.fps = fps
        self._cam: Optional["pyvirtualcam.Camera"] = None
        self._lock = threading.Lock()
        self._latest_frame: Optional[np.ndarray] = None
        self._blank_frame: Optional[np.ndarray] = None
        self._is_blanked = False
        self._running = False
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> bool:
        if not _pyvirtualcam_available:
            log.error("pyvirtualcam not installed")
            return False
        try:
            self._cam = pyvirtualcam.Camera(
                width=self.width,
                height=self.height,
                fps=self.fps,
                fmt=pyvirtualcam.PixelFormat.RGB,
                print_fps=False,
            )
            log.info(f"Virtual camera opened: {self._cam.device}")
            self._running = True
            self._thread = threading.Thread(target=self._send_loop,
                                             daemon=True, name="CamSendThread")
            self._thread.start()
            return True
        except Exception as e:
            log.error(f"Failed to open virtual camera: {e}")
            self._cam = None
            return False

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3.0)
        if self._cam:
            try:
                self._cam.close()
            except Exception:
                pass
            self._cam = None
        log.info("Virtual camera closed")

    def push_frame(self, frame: np.ndarray):
        """Called by the capture thread with an RGB frame."""
        resized = self._resize(frame)
        with self._lock:
            self._latest_frame = resized

    def set_blank(self, blanked: bool):
        self._is_blanked = blanked

    def set_blank_frame(self, frame: np.ndarray):
        """Set the pre-computed blank frame (RGB, matching camera dims)."""
        with self._lock:
            self._blank_frame = frame

    def reconfigure(self, width: int, height: int, fps: int):
        """Restart camera with new parameters."""
        was_running = self._running
        self.stop()
        self.width = width
        self.height = height
        self.fps = fps
        if was_running:
            self.start()

    @property
    def device_name(self) -> str:
        return self._cam.device if self._cam else "N/A"

    @property
    def is_running(self) -> bool:
        return self._running and self._cam is not None

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _send_loop(self):
        interval = 1.0 / max(1, self.fps)
        while self._running and self._cam:
            t0 = time.perf_counter()
            try:
                with self._lock:
                    if self._is_blanked:
                        frame = self._blank_frame
                    else:
                        frame = self._latest_frame

                if frame is not None:
                    self._cam.send(frame)
                    self._cam.sleep_until_next_frame()
                else:
                    # No frame yet - send black
                    black = np.zeros((self.height, self.width, 3), dtype=np.uint8)
                    self._cam.send(black)
                    self._cam.sleep_until_next_frame()

            except Exception as e:
                log.error(f"Camera send error: {e}")
                time.sleep(0.1)

    def _resize(self, frame: np.ndarray) -> np.ndarray:
        fh, fw = frame.shape[:2]
        if fw == self.width and fh == self.height:
            return frame
        try:
            from PIL import Image
            img = Image.fromarray(frame)
            img = img.resize((self.width, self.height), Image.BILINEAR)
            return np.asarray(img)
        except Exception:
            return frame


# ------------------------------------------------------------------
# Blank frame builder
# ------------------------------------------------------------------

def build_blank_frame(width: int, height: int, style: str,
                      color: str = "#000000",
                      image_path: str = "",
                      text: str = "Be Right Back") -> np.ndarray:
    """Return an RGB ndarray to use as the blank frame."""
    from PIL import Image, ImageDraw, ImageFont

    if style == "image" and image_path:
        try:
            img = Image.open(image_path).convert("RGB")
            img = img.resize((width, height), Image.BILINEAR)
            return np.asarray(img)
        except Exception as e:
            log.warning(f"Could not load blank image '{image_path}': {e}")

    # Solid color base
    r, g, b = _hex_to_rgb(color)
    img = Image.new("RGB", (width, height), (r, g, b))

    if style == "text":
        draw = ImageDraw.Draw(img)
        # Try to get a reasonable font size
        font_size = max(24, height // 8)
        font = None
        for font_name in ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]:
            try:
                font = ImageFont.truetype(font_name, font_size)
                break
            except Exception:
                continue
        if font is None:
            font = ImageFont.load_default()

        # Center text
        try:
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
        except Exception:
            tw, th = len(text) * font_size // 2, font_size

        tx = (width - tw) // 2
        ty = (height - th) // 2
        # Shadow
        draw.text((tx + 2, ty + 2), text, font=font, fill=(0, 0, 0))
        draw.text((tx, ty), text, font=font, fill=(255, 255, 255))

    return np.asarray(img)


def _hex_to_rgb(hex_color: str) -> tuple:
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    try:
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        return (0, 0, 0)
