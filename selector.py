"""
PunkyCam - Fullscreen overlay region selector
Runs on the main Tkinter thread using a Toplevel + wait_window.
"""
import tkinter as tk


class RegionSelector:
    """
    Draws a translucent fullscreen overlay.
    Call run(parent_root) — blocks until confirmed or cancelled.
    Returns dict {"x", "y", "width", "height"} or None if cancelled.
    """

    HANDLE_SIZE = 10

    def __init__(self, initial_region=None):
        self.result = None
        self._dragging = False
        self._rect_start = (0, 0)
        self._rect_end = (0, 0)
        self._has_selection = False
        self._moving = False
        self._move_offset = (0, 0)
        self._initial = initial_region
        self.win = None
        self.canvas = None

    def run(self, parent: tk.Tk = None) -> dict | None:
        """
        Show the overlay and block until the user confirms or cancels.
        Must be called from the main Tkinter thread.
        """
        if parent is None:
            # Standalone mode (first-run): create a temporary root
            root = tk.Tk()
            root.withdraw()
            self._build(root)
            root.wait_window(self.win)
            root.destroy()
        else:
            self._build(parent)
            parent.wait_window(self.win)

        return self.result

    def _build(self, parent):
        sw = parent.winfo_screenwidth()
        sh = parent.winfo_screenheight()

        self.win = tk.Toplevel(parent)
        self.win.title("PunkyCam - Select Region")
        self.win.overrideredirect(True)
        self.win.attributes("-fullscreen", True)
        self.win.attributes("-alpha", 0.45)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="black")
        self.win.geometry(f"{sw}x{sh}+0+0")
        self.win.focus_force()

        self.canvas = tk.Canvas(self.win, cursor="crosshair",
                                 bg="gray15", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self._draw_instructions()

        if self._initial:
            r = self._initial
            self._rect_start = (r["x"], r["y"])
            self._rect_end = (r["x"] + r["width"], r["y"] + r["height"])
            self._has_selection = True
            # Defer redraw until canvas has real dimensions
            self.win.after(50, self._redraw)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.win.bind("<Return>", lambda e: self._confirm())
        self.win.bind("<KP_Enter>", lambda e: self._confirm())
        self.win.bind("<Escape>", lambda e: self._cancel())

    # ------------------------------------------------------------------
    def _draw_instructions(self):
        self.canvas.delete("instructions")
        self.win.update_idletasks()
        cw = self.canvas.winfo_width() or self.win.winfo_screenwidth()
        self.canvas.create_text(
            cw // 2, 30,
            text="Click and drag to select a region  |  "
                 "Enter = confirm  |  Escape = cancel  |  "
                 "Drag inside selection to reposition",
            fill="white", font=("Segoe UI", 12), tags="instructions",
            anchor="n",
        )

    def _on_press(self, event):
        x, y = event.x, event.y
        if self._has_selection and self._inside_selection(x, y):
            self._moving = True
            sx1, sy1 = self._rect_start
            self._move_offset = (x - sx1, y - sy1)
        else:
            self._moving = False
            self._dragging = True
            self._rect_start = (x, y)
            self._rect_end = (x, y)
            self._has_selection = False
        self._redraw()

    def _on_drag(self, event):
        x, y = event.x, event.y
        if self._moving:
            sx1, sy1 = self._rect_start
            sx2, sy2 = self._rect_end
            w, h = sx2 - sx1, sy2 - sy1
            ox, oy = self._move_offset
            self._rect_start = (x - ox, y - oy)
            self._rect_end = (x - ox + w, y - oy + h)
        elif self._dragging:
            self._rect_end = (x, y)
        self._redraw()

    def _on_release(self, event):
        if self._dragging:
            self._dragging = False
            x1, y1 = self._rect_start
            x2, y2 = event.x, event.y
            self._rect_start = (min(x1, x2), min(y1, y2))
            self._rect_end = (max(x1, x2), max(y1, y2))
            w = self._rect_end[0] - self._rect_start[0]
            h = self._rect_end[1] - self._rect_start[1]
            if w > 4 and h > 4:
                self._has_selection = True
        self._moving = False
        self._redraw()

    def _inside_selection(self, x, y) -> bool:
        x1, y1 = self._rect_start
        x2, y2 = self._rect_end
        return x1 <= x <= x2 and y1 <= y <= y2

    def _redraw(self):
        self.canvas.delete("sel", "info", "handle", "confirm_btn", "cancel_btn")

        if not (self._has_selection or self._dragging or self._moving):
            self._draw_instructions()
            return

        x1 = min(self._rect_start[0], self._rect_end[0])
        y1 = min(self._rect_start[1], self._rect_end[1])
        x2 = max(self._rect_start[0], self._rect_end[0])
        y2 = max(self._rect_start[1], self._rect_end[1])
        w, h = x2 - x1, y2 - y1

        cw = self.canvas.winfo_width() or self.win.winfo_screenwidth()
        ch = self.canvas.winfo_height() or self.win.winfo_screenheight()

        # Dark overlay around selection (four rectangles)
        stip = "gray50"
        self.canvas.create_rectangle(0, 0, cw, y1, fill="black", stipple=stip, tags="sel", outline="")
        self.canvas.create_rectangle(0, y2, cw, ch, fill="black", stipple=stip, tags="sel", outline="")
        self.canvas.create_rectangle(0, y1, x1, y2, fill="black", stipple=stip, tags="sel", outline="")
        self.canvas.create_rectangle(x2, y1, cw, y2, fill="black", stipple=stip, tags="sel", outline="")

        # Selection border
        self.canvas.create_rectangle(x1, y1, x2, y2,
                                      outline="#00FF88", width=2, tags="sel")

        # Corner handles
        hs = self.HANDLE_SIZE // 2
        for hx, hy in [(x1, y1), (x2, y1), (x1, y2), (x2, y2)]:
            self.canvas.create_rectangle(hx - hs, hy - hs, hx + hs, hy + hs,
                                          fill="#00FF88", outline="white", tags="handle")

        # Dimension label
        mid_x = (x1 + x2) // 2
        label_y = y1 - 28 if y1 > 44 else y2 + 10
        info = f"  {w} × {h}  |  ({x1}, {y1})  "
        self.canvas.create_rectangle(mid_x - 95, label_y - 2,
                                      mid_x + 95, label_y + 20,
                                      fill="#1a1a2e", outline="#00FF88", tags="info")
        self.canvas.create_text(mid_x, label_y + 9, text=info,
                                 fill="#00FF88", font=("Consolas", 11, "bold"), tags="info")

        if self._has_selection:
            self._draw_buttons(x1, y1, x2, y2, ch)

        self._draw_instructions()

    def _draw_buttons(self, x1, y1, x2, y2, ch):
        bx = (x1 + x2) // 2
        by = y2 + 36 if y2 + 64 < ch else y1 - 48

        self.canvas.create_rectangle(bx - 72, by, bx - 4, by + 28,
                                      fill="#2d7a4f", outline="#00FF88", tags="confirm_btn")
        self.canvas.create_text(bx - 38, by + 14, text="✓ Confirm (Enter)",
                                 fill="white", font=("Segoe UI", 9, "bold"), tags="confirm_btn")
        self.canvas.tag_bind("confirm_btn", "<Button-1>", lambda e: self._confirm())

        self.canvas.create_rectangle(bx + 4, by, bx + 72, by + 28,
                                      fill="#7a2d2d", outline="#FF4444", tags="cancel_btn")
        self.canvas.create_text(bx + 38, by + 14, text="✗ Cancel (Esc)",
                                 fill="white", font=("Segoe UI", 9, "bold"), tags="cancel_btn")
        self.canvas.tag_bind("cancel_btn", "<Button-1>", lambda e: self._cancel())

    def _confirm(self):
        if not self._has_selection:
            return
        x1 = min(self._rect_start[0], self._rect_end[0])
        y1 = min(self._rect_start[1], self._rect_end[1])
        x2 = max(self._rect_start[0], self._rect_end[0])
        y2 = max(self._rect_start[1], self._rect_end[1])
        w, h = x2 - x1, y2 - y1
        if w > 4 and h > 4:
            self.result = {"x": x1, "y": y1, "width": w, "height": h}
        self._close()

    def _cancel(self):
        self.result = None
        self._close()

    def _close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
