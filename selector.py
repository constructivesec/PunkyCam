"""
PunkyCam - Fullscreen overlay region selector
"""
import tkinter as tk


class RegionSelector:
    """
    Draws a translucent fullscreen overlay on all monitors.
    User clicks+drags to select a rectangle, then confirms or cancels.
    Returns dict {"x", "y", "width", "height"} or None if cancelled.
    """

    HANDLE_SIZE = 10  # pixels, for drag-repositioning handle

    def __init__(self, initial_region=None):
        self.result = None
        self._dragging = False
        self._drag_start = (0, 0)
        self._rect_start = (0, 0)
        self._rect_end = (0, 0)
        self._has_selection = False
        self._moving = False       # repositioning mode
        self._move_offset = (0, 0)
        self._initial = initial_region

    def run(self) -> dict | None:
        self.root = tk.Tk()
        self.root.withdraw()

        # Determine total virtual screen bounds
        self.root.update_idletasks()
        vx = self.root.winfo_vrootx()
        vy = self.root.winfo_vrooty()
        vw = self.root.winfo_screenwidth()
        vh = self.root.winfo_screenheight()

        self.win = tk.Toplevel(self.root)
        self.win.title("PunkyCam - Select Region")
        self.win.overrideredirect(True)
        self.win.attributes("-fullscreen", True)
        self.win.attributes("-alpha", 0.35)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="black")
        self.win.geometry(f"{vw}x{vh}+0+0")

        self.canvas = tk.Canvas(self.win, cursor="crosshair",
                                 bg="gray15", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self._draw_instructions()

        if self._initial:
            r = self._initial
            self._rect_start = (r["x"], r["y"])
            self._rect_end = (r["x"] + r["width"], r["y"] + r["height"])
            self._has_selection = True
            self._redraw()

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.win.bind("<Return>", lambda e: self._confirm())
        self.win.bind("<Escape>", lambda e: self._cancel())
        self.win.bind("<KP_Enter>", lambda e: self._confirm())
        self.win.focus_set()

        self.root.mainloop()
        return self.result

    def _draw_instructions(self):
        self.canvas.delete("instructions")
        self.canvas.create_text(
            self.canvas.winfo_reqwidth() // 2 or 400, 30,
            text="Click and drag to select a region. "
                 "Enter = confirm, Escape = cancel. "
                 "Drag inside selection to reposition.",
            fill="white", font=("Segoe UI", 13), tags="instructions",
            anchor="n"
        )

    def _on_press(self, event):
        x, y = event.x, event.y
        # Check if clicking inside existing selection (move mode)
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
            w = sx2 - sx1
            h = sy2 - sy1
            ox, oy = self._move_offset
            new_x = x - ox
            new_y = y - oy
            self._rect_start = (new_x, new_y)
            self._rect_end = (new_x + w, new_y + h)
        elif self._dragging:
            self._rect_end = (x, y)
        self._redraw()

    def _on_release(self, event):
        if self._dragging:
            self._dragging = False
            x1, y1 = self._rect_start
            x2, y2 = event.x, event.y
            # Normalize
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

        x1, y1 = self._rect_start
        x2, y2 = self._rect_end
        if not self._has_selection:
            x1, y1 = min(self._rect_start[0], self._rect_end[0]), min(self._rect_start[1], self._rect_end[1])
            x2, y2 = max(self._rect_start[0], self._rect_end[0]), max(self._rect_start[1], self._rect_end[1])

        w = x2 - x1
        h = y2 - y1

        # Draw dark overlay everywhere except selection
        cw = self.canvas.winfo_width() or self.canvas.winfo_reqwidth() or 1920
        ch = self.canvas.winfo_height() or self.canvas.winfo_reqheight() or 1080

        # Cutout via stipple - draw four dark rectangles around selection
        stipple = "gray50"
        self.canvas.create_rectangle(0, 0, cw, y1, fill="black", stipple=stipple, tags="sel", outline="")
        self.canvas.create_rectangle(0, y2, cw, ch, fill="black", stipple=stipple, tags="sel", outline="")
        self.canvas.create_rectangle(0, y1, x1, y2, fill="black", stipple=stipple, tags="sel", outline="")
        self.canvas.create_rectangle(x2, y1, cw, y2, fill="black", stipple=stipple, tags="sel", outline="")

        # Selection border
        self.canvas.create_rectangle(x1, y1, x2, y2,
                                      outline="#00FF88", width=2, tags="sel")

        # Corner handles
        hs = self.HANDLE_SIZE // 2
        for hx, hy in [(x1, y1), (x2, y1), (x1, y2), (x2, y2)]:
            self.canvas.create_rectangle(hx - hs, hy - hs, hx + hs, hy + hs,
                                          fill="#00FF88", outline="white", tags="handle")

        # Info label
        info = f"  {w} × {h}  |  ({x1}, {y1})  "
        mid_x = (x1 + x2) // 2
        label_y = y1 - 24 if y1 > 40 else y2 + 8
        self.canvas.create_rectangle(mid_x - 90, label_y - 2,
                                      mid_x + 90, label_y + 20,
                                      fill="#1a1a2e", outline="#00FF88", tags="info")
        self.canvas.create_text(mid_x, label_y + 9, text=info,
                                 fill="#00FF88", font=("Consolas", 11, "bold"), tags="info")

        # Confirm / Cancel buttons (visible when selection exists)
        if self._has_selection:
            self._draw_buttons(x1, y1, x2, y2)

        self._draw_instructions()

    def _draw_buttons(self, x1, y1, x2, y2):
        bx = (x1 + x2) // 2
        by = y2 + 36 if y2 + 60 < (self.canvas.winfo_height() or 1080) else y1 - 46

        # Confirm button
        self.canvas.create_rectangle(bx - 70, by, bx - 4, by + 26,
                                      fill="#2d7a4f", outline="#00FF88", tags="confirm_btn")
        self.canvas.create_text(bx - 37, by + 13, text="✓ Confirm (Enter)",
                                 fill="white", font=("Segoe UI", 9, "bold"), tags="confirm_btn")
        self.canvas.tag_bind("confirm_btn", "<Button-1>", lambda e: self._confirm())

        # Cancel button
        self.canvas.create_rectangle(bx + 4, by, bx + 70, by + 26,
                                      fill="#7a2d2d", outline="#FF4444", tags="cancel_btn")
        self.canvas.create_text(bx + 37, by + 13, text="✗ Cancel (Esc)",
                                 fill="white", font=("Segoe UI", 9, "bold"), tags="cancel_btn")
        self.canvas.tag_bind("cancel_btn", "<Button-1>", lambda e: self._cancel())

    def _confirm(self):
        if not self._has_selection:
            return
        x1, y1 = self._rect_start
        x2, y2 = self._rect_end
        x1, y1 = min(x1, x2), min(y1, y2)
        x2, y2 = max(x1, x2), max(y1, y2)
        w = x2 - x1
        h = y2 - y1
        if w > 4 and h > 4:
            self.result = {"x": x1, "y": y1, "width": w, "height": h}
        self._close()

    def _cancel(self):
        self.result = None
        self._close()

    def _close(self):
        try:
            self.win.destroy()
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
