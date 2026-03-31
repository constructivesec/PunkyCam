"""
PunkyCam - Settings management and Settings UI
"""
import json
import os
import tkinter as tk
from tkinter import ttk, colorchooser, filedialog, messagebox

CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".punkycam", "config.json")

DEFAULTS = {
    "region": None,          # {"x": 0, "y": 0, "width": 640, "height": 480}
    "fps": 30,
    "scale": 100,            # percent: 100, 75, 50
    "blank_style": "color",  # "color", "image", "text"
    "blank_color": "#000000",
    "blank_image": "",
    "blank_text": "Be Right Back",
    "hotkey": "ctrl+shift+b",
    "auto_start": False,
    "is_blanked": False,
}


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
            cfg = dict(DEFAULTS)
            cfg.update(data)
            return cfg
        except Exception:
            pass
    return dict(DEFAULTS)


def save_config(cfg: dict) -> None:
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        import logging
        logging.getLogger("punkycam").error(f"Failed to save config: {e}")


class SettingsWindow:
    def __init__(self, parent, cfg: dict, on_save=None):
        self.cfg = dict(cfg)
        self.on_save = on_save

        self.win = tk.Toplevel(parent)
        self.win.title("PunkyCam Settings")
        self.win.resizable(False, False)
        self.win.grab_set()
        self._center(parent)
        self._build_ui()

    def _center(self, parent):
        self.win.update_idletasks()
        pw = parent.winfo_rootx() if parent else 400
        ph = parent.winfo_rooty() if parent else 300
        self.win.geometry(f"420x480+{pw}+{ph}")

    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}
        frame = ttk.Frame(self.win, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        # FPS
        ttk.Label(frame, text="Target FPS:").grid(row=0, column=0, sticky="w", **pad)
        self.fps_var = tk.IntVar(value=self.cfg["fps"])
        fps_cb = ttk.Combobox(frame, textvariable=self.fps_var, values=[15, 30, 60],
                               state="readonly", width=8)
        fps_cb.grid(row=0, column=1, sticky="w", **pad)

        # Scale
        ttk.Label(frame, text="Output Scale:").grid(row=1, column=0, sticky="w", **pad)
        self.scale_var = tk.IntVar(value=self.cfg["scale"])
        scale_cb = ttk.Combobox(frame, textvariable=self.scale_var,
                                 values=[100, 75, 50], state="readonly", width=8)
        scale_cb.grid(row=1, column=1, sticky="w", **pad)
        ttk.Label(frame, text="%").grid(row=1, column=2, sticky="w")

        # Blank style
        ttk.Separator(frame, orient="horizontal").grid(row=2, column=0, columnspan=3,
                                                        sticky="ew", pady=8)
        ttk.Label(frame, text="Blank Frame Style:").grid(row=3, column=0, sticky="w", **pad)
        self.style_var = tk.StringVar(value=self.cfg["blank_style"])
        for i, (val, label) in enumerate([("color", "Solid Color"),
                                           ("image", "Static Image"),
                                           ("text", "Text Overlay")]):
            rb = ttk.Radiobutton(frame, text=label, variable=self.style_var,
                                  value=val, command=self._on_style_change)
            rb.grid(row=3 + i, column=1, columnspan=2, sticky="w", **pad)

        # Blank color
        self.color_frame = ttk.Frame(frame)
        self.color_frame.grid(row=6, column=0, columnspan=3, sticky="ew", padx=10)
        ttk.Label(self.color_frame, text="Color:").pack(side=tk.LEFT)
        self.color_preview = tk.Label(self.color_frame, width=4,
                                       bg=self.cfg["blank_color"], relief="solid")
        self.color_preview.pack(side=tk.LEFT, padx=4)
        ttk.Button(self.color_frame, text="Pick...",
                   command=self._pick_color).pack(side=tk.LEFT)
        self.blank_color = self.cfg["blank_color"]

        # Blank image
        self.image_frame = ttk.Frame(frame)
        self.image_frame.grid(row=7, column=0, columnspan=3, sticky="ew", padx=10)
        ttk.Label(self.image_frame, text="Image:").pack(side=tk.LEFT)
        self.image_var = tk.StringVar(value=self.cfg["blank_image"])
        ttk.Entry(self.image_frame, textvariable=self.image_var, width=22).pack(side=tk.LEFT, padx=4)
        ttk.Button(self.image_frame, text="Browse...",
                   command=self._pick_image).pack(side=tk.LEFT)

        # Blank text
        self.text_frame = ttk.Frame(frame)
        self.text_frame.grid(row=8, column=0, columnspan=3, sticky="ew", padx=10)
        ttk.Label(self.text_frame, text="Text:").pack(side=tk.LEFT)
        self.text_var = tk.StringVar(value=self.cfg["blank_text"])
        ttk.Entry(self.text_frame, textvariable=self.text_var, width=26).pack(side=tk.LEFT, padx=4)

        # Hotkey
        ttk.Separator(frame, orient="horizontal").grid(row=9, column=0, columnspan=3,
                                                        sticky="ew", pady=8)
        ttk.Label(frame, text="Blank Hotkey:").grid(row=10, column=0, sticky="w", **pad)
        self.hotkey_var = tk.StringVar(value=self.cfg["hotkey"])
        ttk.Entry(frame, textvariable=self.hotkey_var, width=18).grid(
            row=10, column=1, sticky="w", **pad)
        ttk.Label(frame, text="(e.g. ctrl+shift+b)").grid(row=10, column=2, sticky="w")

        # Auto-start
        self.autostart_var = tk.BooleanVar(value=self.cfg["auto_start"])
        ttk.Checkbutton(frame, text="Auto-start capture on launch",
                        variable=self.autostart_var).grid(
            row=11, column=0, columnspan=3, sticky="w", **pad)

        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=12, column=0, columnspan=3, pady=12)
        ttk.Button(btn_frame, text="Save", command=self._save).pack(side=tk.LEFT, padx=6)
        ttk.Button(btn_frame, text="Cancel", command=self.win.destroy).pack(side=tk.LEFT, padx=6)

        self._on_style_change()

    def _on_style_change(self):
        style = self.style_var.get()
        # Show/hide sub-frames
        for widget in [self.color_frame, self.image_frame, self.text_frame]:
            widget.grid_remove()
        if style == "color":
            self.color_frame.grid()
        elif style == "image":
            self.image_frame.grid()
        elif style == "text":
            self.text_frame.grid()

    def _pick_color(self):
        color = colorchooser.askcolor(color=self.blank_color, parent=self.win)
        if color[1]:
            self.blank_color = color[1]
            self.color_preview.config(bg=self.blank_color)

    def _pick_image(self):
        path = filedialog.askopenfilename(
            parent=self.win,
            title="Select blank frame image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All files", "*.*")]
        )
        if path:
            self.image_var.set(path)

    def _save(self):
        self.cfg["fps"] = self.fps_var.get()
        self.cfg["scale"] = self.scale_var.get()
        self.cfg["blank_style"] = self.style_var.get()
        self.cfg["blank_color"] = self.blank_color
        self.cfg["blank_image"] = self.image_var.get()
        self.cfg["blank_text"] = self.text_var.get()
        self.cfg["hotkey"] = self.hotkey_var.get().strip()
        self.cfg["auto_start"] = self.autostart_var.get()
        save_config(self.cfg)
        if self.on_save:
            self.on_save(self.cfg)
        self.win.destroy()
