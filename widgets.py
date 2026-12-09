"""Komponen UI HUD modern yang ringan dan presisi untuk Nexus Note."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable


class HudButton(tk.Label):
    """Tombol flat bergaya sci-fi HUD dengan border hairline 1px dan glow hover."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Callable[[], None],
        *,
        font: tuple[str, int] | tuple[str, int, str] = ("Cascadia Mono", 8, "bold"),
        padx: int = 10,
        pady: int = 4,
        primary: bool = False,
    ) -> None:
        super().__init__(
            master,
            text=text,
            font=font,
            padx=padx,
            pady=pady,
            bd=0,
            highlightthickness=1,
            cursor="hand2",
        )
        self._cmd = command
        self._primary = primary
        self._bg = "#162133"
        self._hover_bg = "#112E3F"
        self._fg = "#E6EDF7"
        self._hover_fg = "#E6EDF7"
        self._border = "#1E2D44"
        self._hover_border = "#22D3EE"

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)

    def apply_style(
        self,
        *,
        bg: str,
        hover_bg: str,
        fg: str,
        border: str,
        accent: str,
        accent_fg: str,
    ) -> None:
        if self._primary:
            self._bg, self._hover_bg = accent, hover_bg
            self._fg, self._hover_fg = accent_fg, accent
            self._border = self._hover_border = accent
        else:
            self._bg, self._hover_bg = bg, hover_bg
            self._fg = self._hover_fg = fg
            self._border, self._hover_border = border, accent
        self.configure(
            bg=self._bg,
            fg=self._fg,
            highlightbackground=self._border,
            highlightcolor=self._border,
        )

    def _on_enter(self, _e: tk.Event) -> None:
        self.configure(
            bg=self._hover_bg,
            fg=self._hover_fg,
            highlightbackground=self._hover_border,
            highlightcolor=self._hover_border,
        )

    def _on_leave(self, _e: tk.Event) -> None:
        self.configure(
            bg=self._bg,
            fg=self._fg,
            highlightbackground=self._border,
            highlightcolor=self._border,
        )

    def _on_click(self, e: tk.Event) -> None:
        if 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self._cmd()


class NavItem(tk.Frame):
    """Tombol navigasi mode di sidebar kiri dengan bar indikator bercahaya."""

    def __init__(
        self,
        master: tk.Misc,
        glyph: str,
        title: str,
        subtitle: str,
        command: Callable[[], None],
    ) -> None:
        super().__init__(master, bd=0, highlightthickness=0, cursor="hand2")
        self._cmd = command
        self._active = False
        self._bg = "#0C121C"
        self._hover_bg = "#162133"
        self._ink = "#E6EDF7"
        self._accent = "#22D3EE"

        self._bar = tk.Frame(self, width=3, bd=0, highlightthickness=0)
        self._bar.pack(side="left", fill="y")

        self._body = tk.Frame(self, padx=10, pady=8, cursor="hand2")
        self._body.pack(side="left", fill="both", expand=True)

        self._title = tk.Label(
            self._body,
            text=f"{glyph}  {title}",
            font=("Cascadia Mono", 9, "bold"),
            anchor="w",
            cursor="hand2",
        )
        self._title.pack(fill="x")

        self._sub = tk.Label(
            self._body,
            text=subtitle,
            font=("Segoe UI", 8),
            anchor="w",
            cursor="hand2",
        )
        self._sub.pack(fill="x", pady=(1, 0))

        for w in (self, self._bar, self._body, self._title, self._sub):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
            w.bind("<Button-1>", lambda _e: self._cmd())

    def apply_style(
        self,
        *,
        active: bool,
        bg: str,
        hover_bg: str,
        active_bg: str,
        ink: str,
        muted: str,
        accent: str,
    ) -> None:
        self._active = active
        self._bg, self._hover_bg, self._ink, self._accent = bg, hover_bg, ink, accent
        cur_bg = active_bg if active else bg
        self.configure(bg=cur_bg)
        self._body.configure(bg=cur_bg)
        self._bar.configure(bg=accent if active else bg)
        self._title.configure(bg=cur_bg, fg=accent if active else ink)
        self._sub.configure(bg=cur_bg, fg=ink if active else muted)

    def _on_enter(self, _e: tk.Event) -> None:
        if not self._active:
            for w in (self, self._body, self._title, self._sub):
                w.configure(bg=self._hover_bg)
            self._title.configure(fg=self._accent)

    def _on_leave(self, _e: tk.Event) -> None:
        if not self._active:
            for w in (self, self._body, self._title, self._sub):
                w.configure(bg=self._bg)
            self._title.configure(fg=self._ink)


class SlimScrollbar(tk.Canvas):
    """Scrollbar ultra-tipis selaras dengan warna tema HUD."""

    def __init__(self, master: tk.Misc, command: Callable[..., None]) -> None:
        super().__init__(master, width=9, bd=0, highlightthickness=0, cursor="hand2")
        self._cmd = command
        self._lo = 0.0
        self._hi = 1.0
        self._drag_y: float | None = None
        self._thumb = self.create_rectangle(2, 2, 7, 20, width=0)
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", lambda _e: setattr(self, "_drag_y", None))

    def set(self, lo: str | float, hi: str | float) -> None:
        self._lo, self._hi = float(lo), float(hi)
        self._draw()

    def apply_style(self, *, track: str, thumb: str) -> None:
        self.configure(bg=track)
        self.itemconfigure(self._thumb, fill=thumb)

    def _draw(self) -> None:
        h = max(self.winfo_height(), 1)
        if self._hi - self._lo >= 0.999:
            self.coords(self._thumb, 0, 0, 0, 0)
            return
        y1 = max(2, int(self._lo * h))
        y2 = min(h - 2, max(y1 + 26, int(self._hi * h)))
        self.coords(self._thumb, 2, y1, 7, y2)

    def _on_press(self, e: tk.Event) -> None:
        h = max(self.winfo_height(), 1)
        frac = e.y / h
        if self._lo <= frac <= self._hi:
            self._drag_y = frac - self._lo
        else:
            self._drag_y = (self._hi - self._lo) / 2
            self._cmd("moveto", max(0.0, frac - self._drag_y))

    def _on_drag(self, e: tk.Event) -> None:
        if self._drag_y is None:
            return
        h = max(self.winfo_height(), 1)
        self._cmd("moveto", max(0.0, min(1.0, (e.y / h) - self._drag_y)))


class ScrollFrame(tk.Frame):
    """Wadah vertikal yang bisa di-scroll mulus untuk kartu checklist, board, dan log."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, bd=0, highlightthickness=0)
        self.canvas = tk.Canvas(self, bd=0, highlightthickness=0)
        self.scrollbar = SlimScrollbar(self, self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bd=0, highlightthickness=0)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y", padx=(2, 2), pady=4)
        self.canvas.pack(side="left", fill="both", expand=True)

        self.inner.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self._win, width=e.width),
        )
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.bind("<Unmap>", self._unbind_wheel)
        self.bind("<Destroy>", self._unbind_wheel)

    def apply_style(self, *, bg: str, thumb: str) -> None:
        self.configure(bg=bg)
        self.canvas.configure(bg=bg)
        self.inner.configure(bg=bg)
        self.scrollbar.apply_style(track=bg, thumb=thumb)

    def _bind_wheel(self, _e: tk.Event) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _e: tk.Event | None = None) -> None:
        try:
            self.canvas.unbind_all("<MouseWheel>")
        except tk.TclError:
            pass

    def _on_wheel(self, e: tk.Event) -> None:
        if self.winfo_exists() and self.winfo_ismapped():
            self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
