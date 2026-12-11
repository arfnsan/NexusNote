"""Halaman Recent Files bergaya kartu Google Keep (dengan Pin, Arsip, dan Hapus)."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

from themes import Theme
from views import BaseView, unpack_from_file
from widgets import HudButton, ScrollFrame


def _read_preview(path: Path) -> tuple[str, str, str, str]:
    """Baca header & cuplikan awal (maks 1.5 KB) agar grid kartu tetap instan."""
    try:
        st = path.stat()
        mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
        size_s = f"{st.st_size / 1024:.1f} KB" if st.st_size >= 1024 else f"{st.st_size} B"
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            chunk = fh.read(1500)
    except OSError:
        return ("notes", path.name, "(File tidak dapat dibaca)", "—")

    mode, body, meta = unpack_from_file(chunk, path.suffix.lower())
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    title = str(meta.get("t", "")).strip() or path.name
    if mode == "notes" and not meta.get("t") and lines and lines[0].startswith("# "):
        title = lines[0][2:].strip() or path.name
        lines = lines[1:]
    preview = "\n".join(lines[:4]) if lines else "(Catatan kosong)"
    if len(preview) > 190:
        preview = preview[:187] + "..."
    return (mode, title, preview, f"{mtime}  •  {size_s}")


class VaultView(BaseView):
    """Halaman kartu file terbaru, pin, & arsip (referensi Google Keep)."""

    def __init__(
        self,
        master: tk.Misc,
        on_open_file: Callable[[Path], None],
        on_new_note: Callable[[], None],
        on_browse_open: Callable[[], None],
        on_pin_toggle: Callable[[str], bool],
        on_archive_toggle: Callable[[str], bool],
        on_export_file: Callable[[Path], None],
        on_remove_entry: Callable[[str], None],
        on_delete_disk: Callable[[Path], bool],
        on_toast: Callable[[str], None],
    ) -> None:
        super().__init__(master, lambda: None, on_toast)
        self._on_open_file = on_open_file
        self._on_new_note = on_new_note
        self._on_browse_open = on_browse_open
        self._on_pin_toggle = on_pin_toggle
        self._on_archive_toggle = on_archive_toggle
        self._on_export_file = on_export_file
        self._on_remove_entry = on_remove_entry
        self._on_delete_disk = on_delete_disk

        self._paths: list[str] = []
        self._pinned: set[str] = set()
        self._archived: set[str] = set()
        self._filter: str = "ACTIVE"
        self._query: str = ""
        self._cols: int = 3
        self._resize_job: str | None = None

        self.top_bar = tk.Frame(self, padx=16, pady=10)
        self.top_bar.pack(fill="x")

        self.hdr_lbl = tk.Label(
            self.top_bar, text="VAULT // RECENT FILES", font=("Cascadia Mono", 9, "bold")
        )
        self.hdr_lbl.pack(side="left", padx=(0, 14))

        self.filter_btns: dict[str, HudButton] = {}
        for key in ("ACTIVE", "ARCHIVED", "ALL"):
            b = HudButton(self.top_bar, key, lambda k=key: self._set_filter(k), padx=9, pady=3)
            b.pack(side="left", padx=(0, 5))
            self.filter_btns[key] = b

        self.btn_new = HudButton(self.top_bar, "+ NEW NOTE", self._on_new_note, padx=10, pady=3, primary=True)
        self.btn_open = HudButton(self.top_bar, "+ OPEN FILE", self._on_browse_open, padx=9, pady=3)
        self.btn_new.pack(side="right", padx=(6, 0))
        self.btn_open.pack(side="right")

        self.div = tk.Frame(self, height=1)
        self.div.pack(fill="x")

        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=12, pady=10)
        self.scroll.canvas.bind("<Configure>", self._on_resize, add="+")

    def set_data(self, recent_paths: list[str], pinned: set[str], archived: set[str]) -> None:
        self._paths = [str(Path(p).resolve()) for p in recent_paths if Path(p).is_file()]
        self._pinned = {str(Path(p).resolve()) for p in pinned}
        self._archived = {str(Path(p).resolve()) for p in archived}
        self._render()

    def _set_filter(self, mode: str) -> None:
        self._filter = mode
        self._style_filters()
        self._render()

    def _on_resize(self, e: tk.Event) -> None:
        new_cols = max(1, min(4, e.width // 270))
        if new_cols != self._cols:
            self._cols = new_cols
            if self._resize_job:
                self.after_cancel(self._resize_job)
            self._resize_job = self.after(70, self._render)

    def _mode_color(self, mode: str, t: Theme) -> str:
        return {"notes": t.accent, "list": t.ok, "board": t.warn, "log": t.string_fg, "code": t.danger}.get(mode, t.accent)

    def _visible_paths(self) -> list[Path]:
        out: list[Path] = []
        for raw in self._paths:
            p = Path(raw)
            if not p.is_file():
                continue
            is_arch = raw in self._archived
            if (self._filter == "ACTIVE" and is_arch) or (self._filter == "ARCHIVED" and not is_arch):
                continue
            out.append(p)
        return out

    def _render(self) -> None:
        self._resize_job = None
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        t = self._theme
        if not t:
            return

        valid = [p for p in self._paths if Path(p).is_file()]
        n_arch = sum(1 for p in valid if p in self._archived)
        self.filter_btns["ACTIVE"].configure(text=f"ACTIVE ({len(valid) - n_arch})")
        self.filter_btns["ARCHIVED"].configure(text=f"ARCHIVED ({n_arch})")
        self.filter_btns["ALL"].configure(text=f"ALL ({len(valid)})")

        pinned_cards: list[tuple[Path, str, str, str, str, bool, bool]] = []
        other_cards: list[tuple[Path, str, str, str, str, bool, bool]] = []
        for p in self._visible_paths():
            mode, title, preview, meta = _read_preview(p)
            if self._query and self._query not in title.lower() and self._query not in preview.lower() and self._query not in mode:
                continue
            key = str(p.resolve())
            is_pin = key in self._pinned
            is_arch = key in self._archived
            item = (p, mode, title, preview, meta, is_pin, is_arch)
            (pinned_cards if is_pin else other_cards).append(item)

        if not pinned_cards and not other_cards:
            msg = (
                "Belum ada file tersimpan. Klik '+ NEW NOTE' lalu SAVE, atau '+ OPEN FILE'."
                if not valid
                else ("Belum ada file di Arsip." if self._filter == "ARCHIVED" else "Tidak ada file yang cocok.")
            )
            tk.Label(self.scroll.inner, text=msg, font=("Cascadia Mono", 9), bg=t.surface, fg=t.muted, pady=42).pack(fill="x")
            return

        cols = max(1, self._cols)
        wrap = max(180, (max(self.scroll.canvas.winfo_width(), 640) // cols) - 44)

        if pinned_cards:
            self._render_section("★  PINNED", pinned_cards, cols, wrap, t)
            if other_cards:
                self._render_section("OTHERS", other_cards, cols, wrap, t)
        else:
            self._render_section("", other_cards, cols, wrap, t)

    def _render_section(
        self,
        heading: str,
        cards: list[tuple[Path, str, str, str, str, bool, bool]],
        cols: int,
        wrap: int,
        t: Theme,
    ) -> None:
        if heading:
            tk.Label(
                self.scroll.inner,
                text=heading,
                font=("Cascadia Mono", 8, "bold"),
                bg=t.surface,
                fg=t.accent if "PINNED" in heading else t.muted,
                anchor="w",
                padx=8,
                pady=6,
            ).pack(fill="x")

        grid = tk.Frame(self.scroll.inner, bg=t.surface)
        grid.pack(fill="x", pady=(0, 8))
        for c in range(cols):
            grid.columnconfigure(c, weight=1, uniform="vault_card")

        for idx, (path, mode, title, preview, meta, is_pin, is_arch) in enumerate(cards):
            self._build_card(grid, idx // cols, idx % cols, path, mode, title, preview, meta, is_pin, is_arch, wrap, t)

    def _build_card(
        self,
        parent: tk.Frame,
        row: int,
        col: int,
        path: Path,
        mode: str,
        title: str,
        preview: str,
        meta: str,
        is_pin: bool,
        is_arch: bool,
        wrap: int,
        t: Theme,
    ) -> None:
        accent = self._mode_color(mode, t)
        border_col = accent if is_pin else t.border
        card = tk.Frame(
            parent,
            bg=t.surface_alt,
            bd=0,
            highlightthickness=1,
            highlightbackground=border_col,
            highlightcolor=border_col,
            cursor="hand2",
        )
        card.grid(row=row, column=col, sticky="nsew", padx=7, pady=7)

        scan = tk.Frame(card, height=3, bg=accent, cursor="hand2")
        scan.pack(fill="x")

        body = tk.Frame(card, bg=t.surface_alt, padx=12, pady=10, cursor="hand2")
        body.pack(fill="both", expand=True)

        hdr = tk.Frame(body, bg=t.surface_alt, cursor="hand2")
        hdr.pack(fill="x", pady=(0, 6))

        mode_pill = tk.Label(
            hdr, text=f" {mode.upper()} ", font=("Cascadia Mono", 7, "bold"),
            bg=t.surface, fg=accent, highlightthickness=1, highlightbackground=accent, cursor="hand2",
        )
        mode_pill.pack(side="left")

        arch_pill = None
        if is_arch:
            arch_pill = tk.Label(
                hdr, text=" ARSIP ", font=("Cascadia Mono", 7, "bold"),
                bg=t.surface, fg=t.warn, highlightthickness=1, highlightbackground=t.warn, cursor="hand2",
            )
            arch_pill.pack(side="left", padx=(6, 0))

        menu_btn = tk.Label(
            hdr, text="⋮", font=("Segoe UI", 10, "bold"), bg=t.surface_alt, fg=t.muted, padx=4, cursor="hand2"
        )
        menu_btn.pack(side="right")

        pin_btn = tk.Label(
            hdr,
            text="★" if is_pin else "☆",
            font=("Segoe UI", 10, "bold"),
            bg=t.surface_alt,
            fg=t.warn if is_pin else t.muted,
            padx=4,
            cursor="hand2",
        )
        pin_btn.pack(side="right")

        short_title = title if len(title) <= 28 else title[:25] + "..."
        title_lbl = tk.Label(
            body, text=short_title, font=("Segoe UI", max(10, self._font_size), "bold"),
            bg=t.surface_alt, fg=t.ink, anchor="w", justify="left", wraplength=wrap, cursor="hand2",
        )
        title_lbl.pack(fill="x", pady=(0, 5))

        prev_lbl = tk.Label(
            body, text=preview, font=("Segoe UI", max(9, self._font_size - 1)),
            bg=t.surface_alt, fg=t.muted, anchor="nw", justify="left", wraplength=wrap, cursor="hand2",
        )
        prev_lbl.pack(fill="both", expand=True, pady=(0, 8))

        foot_div = tk.Frame(body, height=1, bg=t.border)
        foot_div.pack(fill="x", pady=(0, 6))

        foot = tk.Label(
            body, text=meta, font=("Cascadia Mono", 7), bg=t.surface_alt, fg=t.muted, anchor="w", cursor="hand2"
        )
        foot.pack(fill="x")

        key = str(path.resolve())
        clickables: list[tk.Misc] = [card, scan, body, hdr, mode_pill, title_lbl, prev_lbl, foot_div, foot]
        if arch_pill is not None:
            clickables.append(arch_pill)

        def on_enter(_e: tk.Event) -> None:
            card.configure(highlightbackground=accent, highlightcolor=accent)

        def on_leave(_e: tk.Event) -> None:
            card.configure(highlightbackground=border_col, highlightcolor=border_col)

        def open_ctx(e: tk.Event) -> str:
            self._show_context_menu(e.x_root, e.y_root, path, is_pin, is_arch)
            return "break"

        for w in clickables:
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            w.bind("<Button-1>", lambda _e, p=path: self._on_open_file(p))
            w.bind("<Button-3>", open_ctx)

        pin_btn.bind("<Enter>", lambda _e: pin_btn.configure(fg=t.warn))
        pin_btn.bind("<Leave>", lambda _e: pin_btn.configure(fg=t.warn if is_pin else t.muted))
        pin_btn.bind("<Button-1>", lambda _e, k=key: (self._handle_pin(k), "break")[1])

        menu_btn.bind("<Enter>", lambda _e: menu_btn.configure(fg=accent))
        menu_btn.bind("<Leave>", lambda _e: menu_btn.configure(fg=t.muted))
        menu_btn.bind("<Button-1>", open_ctx)
        menu_btn.bind("<Button-3>", open_ctx)

    def _show_context_menu(self, x: int, y: int, path: Path, is_pin: bool, is_arch: bool) -> None:
        t = self._theme
        if not t:
            return
        menu = tk.Menu(
            self, tearoff=0, bg=t.surface_alt, fg=t.ink,
            activebackground=t.accent_dim, activeforeground=t.accent,
            bd=1, relief="solid", font=("Segoe UI", 9),
        )
        key = str(path.resolve())
        menu.add_command(label="  Buka File (Tab)", command=lambda: self._on_open_file(path))
        menu.add_command(
            label="  Ekspor (HTML / Word / TXT)...",
            command=lambda: self._on_export_file(path),
        )
        menu.add_command(
            label="  Lepas Pin" if is_pin else "  Sematkan (Pin)",
            command=lambda: self._handle_pin(key),
        )
        menu.add_command(
            label="  Keluarkan dari Arsip" if is_arch else "  Arsipkan",
            command=lambda: self._handle_archive(key),
        )
        menu.add_separator()
        menu.add_command(label="  Hapus dari Daftar", command=lambda: self._handle_remove(key))
        menu.add_command(label="  Hapus Permanen (Disk)...", command=lambda: self._handle_delete_disk(path))
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _handle_pin(self, key: str) -> None:
        now_pin = self._on_pin_toggle(key)
        self._on_toast("DISEMATKAN (PINNED)" if now_pin else "PIN DILEPAS")

    def _handle_archive(self, key: str) -> None:
        now_arch = self._on_archive_toggle(key)
        self._on_toast("DIARSIPKAN" if now_arch else "DIKELUARKAN DARI ARSIP")

    def _handle_remove(self, key: str) -> None:
        self._on_remove_entry(key)
        self._on_toast("DIHAPUS DARI DAFTAR")

    def _handle_delete_disk(self, path: Path) -> None:
        ok = messagebox.askyesno(
            "Hapus Permanen?",
            f"Hapus file '{path.name}' secara permanen dari komputer lokal?",
            parent=self.winfo_toplevel(),
        )
        if ok and self._on_delete_disk(path):
            self._on_toast(f"DELETED // {path.name}")

    def _style_filters(self) -> None:
        t = self._theme
        if not t:
            return
        for k, b in self.filter_btns.items():
            active = k == self._filter
            b.apply_style(
                bg=t.accent_dim if active else t.surface, hover_bg=t.accent_dim,
                fg=t.accent if active else t.muted, border=t.accent if active else t.border,
                accent=t.accent, accent_fg=t.accent_fg,
            )

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.top_bar.configure(bg=t.surface_alt)
        self.hdr_lbl.configure(bg=t.surface_alt, fg=t.ink)
        self.div.configure(bg=t.border)
        kw = dict(bg=t.surface, hover_bg=t.accent_dim, fg=t.ink, border=t.border, accent=t.accent, accent_fg=t.accent_fg)
        self.btn_open.apply_style(**kw)
        self.btn_new.apply_style(**kw)
        self._style_filters()
        self.scroll.apply_style(bg=t.surface, thumb=t.border)
        self._render()

    def get_telemetry(self) -> tuple[str, str]:
        valid = [p for p in self._paths if Path(p).is_file()]
        n_pin = sum(1 for p in valid if p in self._pinned and p not in self._archived)
        n_arch = sum(1 for p in valid if p in self._archived)
        return (
            f"VAULT   |   {n_pin} PINNED   |   {len(valid) - n_arch} ACTIVE   |   {n_arch} ARCHIVED",
            f"FILES {len(valid)}",
        )

    def search(self, query: str) -> int:
        self._query = query.strip().lower()
        self._render()
        if not self._query:
            return 0
        return sum(
            1 for p in self._visible_paths()
            for mode, title, preview, _ in [_read_preview(p)]
            if self._query in title.lower() or self._query in preview.lower() or self._query in mode
        )
