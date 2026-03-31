"""
PunkyCam - Entry point
Tray icon + main control window + orchestration
"""
import logging
import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

# ---------------------------------------------------------------------------
# Logging setup (must come before other imports that use logging)
# ---------------------------------------------------------------------------
LOG_FILE = os.path.join(os.path.expanduser("~"), ".punkycam", "punkycam.log")
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ]
)
log = logging.getLogger("punkycam")

# ---------------------------------------------------------------------------
# Project imports
# ---------------------------------------------------------------------------
from settings import load_config, save_config, SettingsWindow
from selector import RegionSelector
from capture import ScreenCapture, validate_region
from camera import VirtualCamera, build_blank_frame, is_driver_available

try:
    import pystray
    from pystray import MenuItem as Item
    _pystray_ok = True
except ImportError:
    _pystray_ok = False
    log.warning("pystray not available - tray icon disabled")

try:
    from PIL import Image, ImageDraw
    _pil_ok = True
except ImportError:
    _pil_ok = False

try:
    import keyboard as kb_lib
    _keyboard_ok = True
except ImportError:
    _keyboard_ok = False
    log.warning("keyboard library not available - global hotkey disabled")

# ---------------------------------------------------------------------------
# Tray icon images
# ---------------------------------------------------------------------------

def _make_tray_icon(color: str) -> "Image.Image":
    if not _pil_ok:
        return None
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Filled circle
    margin = 6
    draw.ellipse([margin, margin, size - margin, size - margin], fill=color)
    # "P" letter
    draw.text((22, 18), "P", fill="white")
    return img


STATUS_COLORS = {
    "live":    "#00CC44",
    "blanked": "#FFAA00",
    "stopped": "#CC0000",
}


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------

class PunkyCam:
    def __init__(self):
        self.cfg = load_config()
        self._status = "stopped"      # "live" | "blanked" | "stopped"
        self._capture: Optional[ScreenCapture] = None
        self._vcam: Optional[VirtualCamera] = None
        self._tray: Optional["pystray.Icon"] = None
        self._tray_thread: Optional[threading.Thread] = None
        self._hotkey_registered = False

        # Tkinter root (hidden)
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("PunkyCam")
        # Keep alive
        self.root.protocol("WM_DELETE_WINDOW", self._on_root_close)

        self._control_win: Optional[tk.Toplevel] = None

    # ------------------------------------------------------------------
    # Launch
    # ------------------------------------------------------------------

    def run(self):
        self._check_driver()
        self._register_hotkey()
        self._start_tray()

        if not self.cfg.get("region"):
            # First run - show selector
            self.root.after(200, self._open_selector)
        else:
            self.root.after(200, self._show_control_window)
            if self.cfg.get("auto_start"):
                self.root.after(600, self.start_capture)

        try:
            self.root.mainloop()
        finally:
            self._shutdown()

    # ------------------------------------------------------------------
    # Driver check
    # ------------------------------------------------------------------

    def _check_driver(self):
        if not is_driver_available():
            self.root.after(0, self._show_driver_warning)

    def _show_driver_warning(self):
        msg = (
            "No virtual camera driver detected.\n\n"
            "PunkyCam requires OBS Virtual Camera (bundled with OBS Studio)\n"
            "or the standalone VirtualCam driver.\n\n"
            "Download OBS Studio from: https://obsproject.com\n"
            "After installing, enable 'Virtual Camera' from the OBS Tools menu,\n"
            "then restart PunkyCam.\n\n"
            "The app will continue but camera output will not work."
        )
        messagebox.showwarning("PunkyCam - Driver Not Found", msg, parent=None)

    # ------------------------------------------------------------------
    # Selector
    # ------------------------------------------------------------------

    def _open_selector(self, *_):
        """Open region selector on the main Tk thread (Toplevel + wait_window)."""
        # Hide control window so the overlay isn't obscured
        if self._control_win and self._control_win.winfo_exists():
            self._control_win.withdraw()

        sel = RegionSelector(initial_region=self.cfg.get("region"))
        result = sel.run(self.root)
        self._on_selector_done(result)

    def _on_selector_done(self, region):
        if region:
            self.cfg["region"] = region
            save_config(self.cfg)
            log.info(f"Region selected: {region}")
            if self._capture:
                self._capture.update_region(region)
                self._rebuild_blank_frame()
        self._show_control_window()

    # ------------------------------------------------------------------
    # Control window
    # ------------------------------------------------------------------

    def _show_control_window(self, *_):
        if self._control_win and self._control_win.winfo_exists():
            self._control_win.deiconify()
            self._control_win.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("PunkyCam")
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", win.withdraw)
        self._control_win = win
        self._build_control_ui(win)
        win.deiconify()

    def _build_control_ui(self, win: tk.Toplevel):
        FONT_BIG = ("Segoe UI", 14, "bold")
        FONT_MED = ("Segoe UI", 10)
        BG = "#1a1a2e"
        win.configure(bg=BG)

        # Title
        tk.Label(win, text="PunkyCam", font=("Segoe UI", 18, "bold"),
                 bg=BG, fg="#00FF88").pack(pady=(16, 4))

        # Status label
        self._status_label = tk.Label(win, text="STOPPED", font=FONT_BIG,
                                       bg=BG, fg="#CC0000")
        self._status_label.pack(pady=4)

        # Region info
        self._region_label = tk.Label(win, text=self._region_text(),
                                       font=FONT_MED, bg=BG, fg="#AAAAAA")
        self._region_label.pack(pady=2)

        btn_frame = tk.Frame(win, bg=BG)
        btn_frame.pack(pady=10)

        # Start / Stop
        self._start_btn = tk.Button(btn_frame, text="Start Capture",
                                     font=FONT_MED, width=14,
                                     bg="#2d7a4f", fg="white",
                                     activebackground="#3da060",
                                     command=self._toggle_capture,
                                     relief="flat", cursor="hand2")
        self._start_btn.grid(row=0, column=0, padx=6, pady=4)

        # Blank toggle
        self._blank_btn = tk.Button(btn_frame, text="LIVE",
                                     font=("Segoe UI", 10, "bold"), width=10,
                                     bg="#2d7a4f", fg="white",
                                     activebackground="#3da060",
                                     command=self._toggle_blank,
                                     relief="flat", cursor="hand2")
        self._blank_btn.grid(row=0, column=1, padx=6, pady=4)

        # Reselect
        tk.Button(btn_frame, text="Reselect Region",
                  font=FONT_MED, width=14,
                  bg="#333366", fg="white", activebackground="#444488",
                  command=self._open_selector,
                  relief="flat", cursor="hand2").grid(row=1, column=0, padx=6, pady=4)

        # Settings
        tk.Button(btn_frame, text="Settings",
                  font=FONT_MED, width=10,
                  bg="#333366", fg="white", activebackground="#444488",
                  command=self._open_settings,
                  relief="flat", cursor="hand2").grid(row=1, column=1, padx=6, pady=4)

        # Minimize to tray
        tk.Button(win, text="Minimize to Tray",
                  font=("Segoe UI", 9),
                  bg=BG, fg="#888888", activebackground=BG,
                  command=win.withdraw, relief="flat", cursor="hand2").pack(pady=(0, 8))

        # Hotkey hint
        tk.Label(win, text=f"Blank hotkey: {self.cfg.get('hotkey', 'ctrl+shift+b')}",
                 font=("Segoe UI", 8), bg=BG, fg="#555577").pack(pady=(0, 10))

        self._update_ui()

    def _region_text(self) -> str:
        r = self.cfg.get("region")
        if not r:
            return "No region selected"
        return f"{r['width']} × {r['height']}  at  ({r['x']}, {r['y']})"

    # ------------------------------------------------------------------
    # Capture / Camera
    # ------------------------------------------------------------------

    def start_capture(self):
        if self._status != "stopped":
            return
        region = self.cfg.get("region")
        if not region:
            messagebox.showwarning("PunkyCam", "Please select a screen region first.")
            self._open_selector()
            return

        if not validate_region(region):
            messagebox.showwarning("PunkyCam",
                                   "The selected region appears to be off-screen.\n"
                                   "Please reselect.")
            self._open_selector()
            return

        scale = self.cfg.get("scale", 100)
        fps = self.cfg.get("fps", 30)
        w = max(1, int(region["width"] * scale / 100))
        h = max(1, int(region["height"] * scale / 100))

        self._vcam = VirtualCamera(width=w, height=h, fps=fps)
        ok = self._vcam.start()
        if not ok:
            messagebox.showerror("PunkyCam",
                                 "Failed to open virtual camera.\n"
                                 "Is the OBS Virtual Camera driver installed?\n\n"
                                 "See README.md for setup instructions.")
            self._vcam = None
            return

        self._rebuild_blank_frame()
        self._vcam.set_blank(self.cfg.get("is_blanked", False))

        self._capture = ScreenCapture(
            region=region,
            fps=fps,
            scale=scale,
            frame_callback=self._on_frame,
            error_callback=self._on_capture_error,
        )
        self._capture.start()

        self._status = "blanked" if self.cfg.get("is_blanked") else "live"
        self._update_ui()
        log.info("Capture started")

    def stop_capture(self):
        if self._status == "stopped":
            return
        if self._capture:
            self._capture.stop()
            self._capture = None
        if self._vcam:
            self._vcam.stop()
            self._vcam = None
        self._status = "stopped"
        self._update_ui()
        log.info("Capture stopped")

    def _toggle_capture(self):
        if self._status == "stopped":
            self.start_capture()
        else:
            self.stop_capture()

    def _toggle_blank(self, *_):
        """Toggle blank mode, safe to call from any thread."""
        def _do():
            blanked = not self.cfg.get("is_blanked", False)
            self.cfg["is_blanked"] = blanked
            save_config(self.cfg)
            if self._vcam:
                self._vcam.set_blank(blanked)
            if self._status != "stopped":
                self._status = "blanked" if blanked else "live"
            self._update_ui()
        self.root.after(0, _do)

    def _on_frame(self, frame):
        if self._vcam:
            self._vcam.push_frame(frame)

    def _on_capture_error(self, exc: Exception):
        log.error(f"Capture error: {exc}")
        msg = str(exc)
        if "off-screen" in msg.lower() or "region" in msg.lower():
            self.root.after(0, self._handle_offscreen)

    def _handle_offscreen(self):
        messagebox.showwarning("PunkyCam",
                               "The capture region appears to be off-screen.\n"
                               "Please reselect your region.")
        self.stop_capture()
        self._open_selector()

    def _rebuild_blank_frame(self):
        if not self._vcam:
            return
        frame = build_blank_frame(
            width=self._vcam.width,
            height=self._vcam.height,
            style=self.cfg.get("blank_style", "color"),
            color=self.cfg.get("blank_color", "#000000"),
            image_path=self.cfg.get("blank_image", ""),
            text=self.cfg.get("blank_text", "Be Right Back"),
        )
        self._vcam.set_blank_frame(frame)

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def _open_settings(self, *_):
        parent = self._control_win if (self._control_win and
                                        self._control_win.winfo_exists()) else self.root
        SettingsWindow(parent, self.cfg, on_save=self._on_settings_saved)

    def _on_settings_saved(self, new_cfg: dict):
        old_hotkey = self.cfg.get("hotkey")
        self.cfg = new_cfg
        # Re-register hotkey if changed
        if new_cfg.get("hotkey") != old_hotkey:
            self._unregister_hotkey()
            self._register_hotkey()
        # Apply to running capture/cam
        if self._capture:
            self._capture.update_settings(new_cfg["fps"], new_cfg["scale"])
        if self._vcam:
            self._rebuild_blank_frame()
        self._update_ui()

    # ------------------------------------------------------------------
    # UI updates
    # ------------------------------------------------------------------

    def _update_ui(self):
        """Update control window widgets and tray icon to reflect current status."""
        status = self._status
        blanked = self.cfg.get("is_blanked", False)

        # Control window
        if self._control_win and self._control_win.winfo_exists():
            labels = {"live": ("LIVE", "#00CC44"),
                      "blanked": ("BLANKED", "#FFAA00"),
                      "stopped": ("STOPPED", "#CC0000")}
            text, color = labels.get(status, ("STOPPED", "#CC0000"))
            self._status_label.config(text=text, fg=color)
            self._region_label.config(text=self._region_text())

            # Start/Stop button
            if status == "stopped":
                self._start_btn.config(text="Start Capture", bg="#2d7a4f")
            else:
                self._start_btn.config(text="Stop Capture", bg="#7a2d2d")

            # Blank button
            if blanked:
                self._blank_btn.config(text="BLANKED", bg="#7a4f00")
            else:
                self._blank_btn.config(text="LIVE", bg="#2d7a4f")

        # Tray icon
        if self._tray:
            color = STATUS_COLORS.get(status, STATUS_COLORS["stopped"])
            if _pil_ok:
                self._tray.icon = _make_tray_icon(color)
            blank_label = "Unblank" if blanked else "Blank"
            running = status != "stopped"
            start_label = "Stop Capture" if running else "Start Capture"
            self._tray.menu = self._build_tray_menu(blank_label, start_label)

    # ------------------------------------------------------------------
    # Tray
    # ------------------------------------------------------------------

    def _start_tray(self):
        if not _pystray_ok:
            return
        icon_img = _make_tray_icon(STATUS_COLORS["stopped"])
        self._tray = pystray.Icon(
            "PunkyCam",
            icon=icon_img,
            title="PunkyCam",
            menu=self._build_tray_menu("Blank", "Start Capture"),
        )
        self._tray_thread = threading.Thread(
            target=self._tray.run, daemon=True, name="TrayThread")
        self._tray_thread.start()

    def _build_tray_menu(self, blank_label: str, start_label: str):
        return pystray.Menu(
            Item("Show Window", self._show_control_window, default=True),
            Item("Reselect Region", self._open_selector),
            Item(blank_label, self._toggle_blank),
            Item(start_label, self._toggle_capture_from_tray),
            Item("Settings", self._open_settings),
            pystray.Menu.SEPARATOR,
            Item("Exit", self._exit),
        )

    def _toggle_capture_from_tray(self, icon=None, item=None):
        self.root.after(0, self._toggle_capture)

    # ------------------------------------------------------------------
    # Hotkey
    # ------------------------------------------------------------------

    def _register_hotkey(self):
        if not _keyboard_ok:
            return
        hotkey = self.cfg.get("hotkey", "ctrl+shift+b")
        if not hotkey:
            return
        try:
            kb_lib.add_hotkey(hotkey, self._toggle_blank)
            self._hotkey_registered = True
            log.info(f"Hotkey registered: {hotkey}")
        except Exception as e:
            log.warning(f"Failed to register hotkey '{hotkey}': {e}")

    def _unregister_hotkey(self):
        if not _keyboard_ok or not self._hotkey_registered:
            return
        try:
            hotkey = self.cfg.get("hotkey", "ctrl+shift+b")
            kb_lib.remove_hotkey(hotkey)
        except Exception:
            pass
        self._hotkey_registered = False

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------

    def _on_root_close(self):
        # Don't actually close - just hide
        if self._control_win:
            self._control_win.withdraw()

    def _exit(self, icon=None, item=None):
        log.info("Exiting PunkyCam")
        self._unregister_hotkey()
        self.stop_capture()
        if self._tray:
            self._tray.stop()
        self.root.after(0, self.root.quit)

    def _shutdown(self):
        self._unregister_hotkey()
        self.stop_capture()
        if self._tray:
            try:
                self._tray.stop()
            except Exception:
                pass


# ---------------------------------------------------------------------------

def main():
    app = PunkyCam()
    app.run()


if __name__ == "__main__":
    main()
