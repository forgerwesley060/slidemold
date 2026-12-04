"""Small native Tk components shared by the desktop workspace."""
from __future__ import annotations

import tkinter as tk


BG = "#F6F7F9"
WHITE = "#FFFFFF"
INK = "#1F2329"
MUTED = "#737B88"
BLUE = "#336DF4"
LINE = "#E8EBF0"
PALE_BLUE = "#EBF1FF"
GREEN = "#238B67"
FONT = "Microsoft YaHei UI"


def rounded_rect(canvas, x1, y1, x2, y2, radius=8, **options):
    points = [x1 + radius, y1, x2 - radius, y1, x2, y1,
              x2, y1 + radius, x2, y2 - radius, x2, y2,
              x2 - radius, y2, x1 + radius, y2, x1, y2,
              x1, y2 - radius, x1, y1 + radius, x1, y1]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **options)


def icon(parent, name, *, size=24, color=MUTED, background=WHITE):
    """Draw a small vector icon without platform-dependent symbol fonts."""
    canvas = tk.Canvas(parent, width=size, height=size, bg=background,
                       highlightthickness=0, bd=0)
    scale = size / 24

    def line(*points, **kwargs):
        canvas.create_line(*(value * scale for value in points), fill=color,
                           width=1.6 * scale, capstyle="round", joinstyle="round", **kwargs)

    def rect(x1, y1, x2, y2, **kwargs):
        canvas.create_rectangle(x1 * scale, y1 * scale, x2 * scale, y2 * scale,
                                outline=color, width=1.5 * scale, **kwargs)

    if name == "search":
        canvas.create_oval(4 * scale, 3 * scale, 16 * scale, 15 * scale,
                           outline=color, width=1.6 * scale)
        line(15, 14, 21, 20)
    elif name in ("document", "slides"):
        line(6, 3, 15, 3, 19, 7, 19, 21, 6, 21, 6, 3)
        line(14, 3, 14, 8, 19, 8)
        line(9, 12, 16, 12)
        line(9, 16, 14, 16)
    elif name == "grid":
        for x, y in ((4, 4), (14, 4), (4, 14), (14, 14)):
            rect(x, y, x + 6, y + 6)
    elif name == "saved":
        rect(4, 7, 20, 21)
        line(3, 3, 21, 3, 21, 7, 3, 7, 3, 3)
        line(9, 12, 15, 12)
    elif name == "folder":
        line(3, 7, 3, 20, 21, 20, 21, 7, 12, 7, 10, 4, 3, 4, 3, 7)
    elif name == "lock":
        rect(5, 10, 19, 21)
        canvas.create_arc(8 * scale, 2 * scale, 16 * scale, 15 * scale,
                          start=0, extent=180, style="arc", outline=color, width=1.6 * scale)
        line(8, 8, 8, 10)
        line(16, 8, 16, 10)
        line(12, 14, 12, 17)
    elif name == "check":
        line(5, 12, 10, 17, 20, 6)
    elif name == "arrow":
        line(4, 12, 20, 12)
        line(14, 6, 20, 12, 14, 18)
    elif name == "help":
        canvas.create_oval(3 * scale, 3 * scale, 21 * scale, 21 * scale,
                           outline=color, width=1.5 * scale)
        canvas.create_text(12 * scale, 12 * scale, text="?", fill=color,
                           font=(FONT, max(8, round(11 * scale)), "bold"))
    return canvas


class WorkspaceTabs(tk.Frame):
    """Native keyboard-focusable tabs with a restrained underline."""

    def __init__(self, parent):
        super().__init__(parent, bg=WHITE)
        self.header = tk.Frame(self, bg=WHITE)
        self.header.pack(fill="x")
        tk.Frame(self, bg=LINE, height=1).pack(fill="x")
        self.pages = tk.Frame(self, bg=WHITE)
        self.pages.pack(fill="both", expand=True)
        self.pages.grid_rowconfigure(0, weight=1)
        self.pages.grid_columnconfigure(0, weight=1)
        self._pages = []
        self._buttons = []
        self._lines = []
        self._current = 0

    def add(self, page, *, text):
        index = len(self._pages)
        tab = tk.Frame(self.header, bg=WHITE)
        tab.pack(side="left", padx=(0, 28))
        button = tk.Button(tab, text=text, font=(FONT, 11), bg=WHITE, fg=MUTED,
                           activebackground=WHITE, activeforeground=BLUE,
                           relief="flat", bd=0, padx=0, pady=12, cursor="hand2",
                           highlightthickness=0, command=lambda: self.select(index))
        button.pack(fill="x")
        button.bind("<Return>", lambda _: self.select(index))
        button.bind("<Right>", lambda _: self._move(index, 1))
        button.bind("<Left>", lambda _: self._move(index, -1))
        underline = tk.Frame(tab, bg=WHITE, height=3)
        underline.pack(fill="x")
        self._buttons.append(button)
        self._lines.append(underline)
        self._pages.append(page)
        page.grid(row=0, column=0, sticky="nsew")
        self.select(self._current)

    def _move(self, index, step):
        target = (index + step) % len(self._pages)
        self.select(target)
        self._buttons[target].focus_set()
        return "break"

    def select(self, index=None):
        if index is None:
            return self._current
        if not 0 <= index < len(self._pages):
            return
        self._current = index
        for i, (button, underline) in enumerate(zip(self._buttons, self._lines)):
            selected = i == index
            button.configure(fg=BLUE if selected else MUTED,
                             font=(FONT, 11, "bold" if selected else "normal"))
            underline.configure(bg=BLUE if selected else WHITE)
        self._pages[index].tkraise()
        self.event_generate("<<NotebookTabChanged>>")

    def index(self, value):
        return self._current if value == "current" else int(value)

