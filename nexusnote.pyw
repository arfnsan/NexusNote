"""Nexus Note — Aplikasi catatan desktop Sci-Fi Modern dengan 5 tampilan mode unik."""

from __future__ import annotations

import ctypes
import json
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from themes import THEME_ORDER, THEMES, Theme
from views import (
    MODE_METAS,
    MODE_ORDER,
    VIEW_CLASSES,
    BaseView,
    pack_for_file,
    unpack_from_file,
)
from widgets import HudButton, NavItem

CONFIG_PATH = Path.home() / ".nexusnote.json"
FILE_TYPES = (
    ("Nexus Note", "*.nxnote"),
    ("Markdown", "*.md"),
    ("Text Files", "*.txt"),
    ("Log Files", "*.log"),
    ("Code / Config", "*.py *.js *.ts *.json *.sql *.yaml *.yml *.toml"),
    ("All Files", "*.*"),
)


def _register_file_association() -> None:
    """Daftarkan ekstensi .nxnote & Open With ke HKCU Windows (tanpa butuh admin)."""
    if sys.platform != "win32":
        return
    exe = Path(__file__).resolve().parent / "NexusNote.exe"
    if not exe.is_file():
        return
    try:
        import winreg

        exe_str = str(exe)
        open_cmd = f'"{exe_str}" "%1"'
        root = winreg.HKEY_CURRENT_USER

        def set_val(subkey: str, name: str, val: str) -> None:
            with winreg.CreateKey(root, subkey) as k:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)

        # 1. Asosiasi langsung .nxnote -> langsung buka di NexusNote.exe saat klik 2x
        set_val(r"Software\Classes\.nxnote", "", "NexusNote.Document")
        set_val(r"Software\Classes\NexusNote.Document", "", "Nexus Note Document")
        set_val(r"Software\Classes\NexusNote.Document\DefaultIcon", "", f"{exe_str},0")
        set_val(r"Software\Classes\NexusNote.Document\shell\open\command", "", open_cmd)

        # 2. Daftarkan aplikasi ke menu "Open with" Windows untuk .txt / .md / .log
        app_key = r"Software\Classes\Applications\NexusNote.exe"
        set_val(app_key, "FriendlyAppName", "NEXUS // NOTE")
        set_val(app_key + r"\DefaultIcon", "", f"{exe_str},0")
        set_val(app_key + r"\shell\open\command", "", open_cmd)
        for ext in (".nxnote", ".txt", ".md", ".log"):
            set_val(app_key + r"\SupportedTypes", ext, "")

        # Beri tahu File Explorer agar ikon & asosiasi langsung aktif
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass


def _enable_hidpi() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def _style_windows_frame(root: tk.Tk, theme: Theme) -> None:
    """Warnai titlebar & border Windows 11 (aman untuk 64-bit HWND)."""
    if sys.platform != "win32":
        return
    try:
        root.update_idletasks()
        user32 = ctypes.windll.user32
        user32.GetParent.argtypes = [ctypes.c_void_p]
        user32.GetParent.restype = ctypes.c_void_p
        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()

        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
        dwm.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        dark = ctypes.c_int(1 if theme.is_dark else 0)
        dwm(hwnd, 20, ctypes.byref(dark), 4)
        for attr, hx in ((34, theme.border), (35, theme.chrome), (36, theme.ink)):
            h = hx.lstrip("#")
            val = ctypes.c_int(int(h[4:6] + h[2:4] + h[0:2], 16))
            dwm(hwnd, attr, ctypes.byref(val), 4)
    except Exception:
        pass


def _make_hud_icon(master: tk.Misc) -> tk.PhotoImage:
    img = tk.PhotoImage(master=master, width=32, height=32)
    img.put("#070B11", to=(0, 0, 32, 32))
    img.put("#1E2D44", to=(2, 2, 30, 30))
    img.put("#101826", to=(4, 4, 28, 28))
    img.put("#22D3EE", to=(4, 4, 28, 7))
    img.put("#22D3EE", to=(8, 12, 24, 14))
    img.put("#7DD3FC", to=(8, 17, 20, 19))
    img.put("#6E829E", to=(8, 22, 16, 24))
    return img


class NexusNoteApp:
    """Shell HUD utama dengan sidebar navigasi dan 5 tampilan mode interaktif."""

    def __init__(self, root: tk.Tk, initial_file: str | None = None) -> None:
        self.root = root
        self._cfg = self._load_config()
        self.theme_key: str = self._cfg.get("theme", "cyan")
        if self.theme_key not in THEMES:
            self.theme_key = "cyan"
        self.mode_key: str = self._cfg.get("mode", "notes")
        if self.mode_key not in VIEW_CLASSES:
            self.mode_key = "notes"
        self.font_size: int = max(9, min(24, int(self._cfg.get("font_size", 11))))

        self._files: dict[str, Path | None] = {k: None for k in MODE_ORDER}
        self._dirty: dict[str, bool] = {k: False for k in MODE_ORDER}
        self.recent_files: list[str] = [
            p for p in self._cfg.get("recent", []) if isinstance(p, str)
        ][:5]
        self._sidebar_open: bool = True
        self._find_visible: bool = False
        self._toast_job: str | None = None
        self._tel_job: str | None = None

        self._views: dict[str, BaseView] = {}
        self.active_view: BaseView | None = None

        self._setup_window()
        self._build_shell()
        self._bind_shortcuts()
        self.apply_theme(self.theme_key, silent=True)
        self.switch_mode(self.mode_key, silent=True)
        self._render_recent()
        self.root.after(250, _register_file_association)

        if initial_file and Path(initial_file).is_file():
            self._load_file(Path(initial_file))
        else:
            self._update_title()
            self._refresh_telemetry()

    # ── Setup & Layout Shell ──────────────────────────────────────────────
    def _setup_window(self) -> None:
        self.root.geometry(self._cfg.get("geometry", "1140x720"))
        self.root.minsize(920, 520)
        self._icon = _make_hud_icon(self.root)
        self.root.iconphoto(True, self._icon)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        try:
            self.root.state("zoomed")
        except tk.TclError:
            pass

    def _build_shell(self) -> None:
        self.main_split = tk.Frame(self.root, bd=0, highlightthickness=0)
        self.main_split.pack(fill="both", expand=True)

        # 1. Sidebar Kiri (auto-fit terhadap DPI Windows agar teks tidak pernah terpotong)
        self.sidebar = tk.Frame(self.main_split, bd=0, highlightthickness=0)
        self.sidebar.pack(side="left", fill="y")

        self.side_div = tk.Frame(self.main_split, width=1, bd=0, highlightthickness=0)
        self.side_div.pack(side="left", fill="y")

        self.brand_box = tk.Frame(self.sidebar, padx=14, pady=14)
        self.brand_box.pack(fill="x")
        self.brand_title = tk.Label(
            self.brand_box, text="◈ NEXUS // NOTE", font=("Cascadia Mono", 10, "bold"), anchor="w"
        )
        self.brand_title.pack(fill="x")
        self.brand_sub = tk.Label(
            self.brand_box, text="LOCAL WORKSPACE OS", font=("Cascadia Mono", 7), anchor="w"
        )
        self.brand_sub.pack(fill="x", pady=(2, 0))

        self.side_sep1 = tk.Frame(self.sidebar, height=1)
        self.side_sep1.pack(fill="x")

        self.nav_hdr = tk.Label(
            self.sidebar, text="MODES  [CTRL+1..5]", font=("Cascadia Mono", 7, "bold"),
            anchor="w", padx=14, pady=8,
        )
        self.nav_hdr.pack(fill="x")

        self.nav_items: dict[str, NavItem] = {}
        for meta in MODE_METAS:
            item = NavItem(
                self.sidebar,
                meta.glyph,
                meta.title,
                meta.subtitle,
                lambda k=meta.key: self.switch_mode(k),
            )
            item.pack(fill="x", pady=1)
            self.nav_items[meta.key] = item

        # Daftar File Terakhir (Recent Files) di sidebar
        self.side_sep_rec = tk.Frame(self.sidebar, height=1)
        self.side_sep_rec.pack(fill="x", pady=(8, 0))
        self.rec_hdr = tk.Label(
            self.sidebar, text="RECENT FILES", font=("Cascadia Mono", 7, "bold"),
            anchor="w", padx=14, pady=6,
        )
        self.rec_hdr.pack(fill="x")
        self.rec_box = tk.Frame(self.sidebar, padx=10)
        self.rec_box.pack(fill="x")

        # Panel Bawah Sidebar (Tema HUD + Jam Sistem)
        self.side_bottom = tk.Frame(self.sidebar, padx=12, pady=12)
        self.side_bottom.pack(side="bottom", fill="x")

        self.side_sep2 = tk.Frame(self.sidebar, height=1)
        self.side_sep2.pack(side="bottom", fill="x")

        self.theme_hdr = tk.Label(
            self.side_bottom, text="HUD THEME  [CTRL+T]", font=("Cascadia Mono", 7, "bold"), anchor="w"
        )
        self.theme_hdr.pack(fill="x", pady=(0, 6))

        self.theme_grid = tk.Frame(self.side_bottom)
        self.theme_grid.pack(fill="x")
        self.theme_btns: dict[str, HudButton] = {}
        for idx, key in enumerate(THEME_ORDER):
            b = HudButton(
                self.theme_grid,
                THEMES[key].code,
                lambda k=key: self.apply_theme(k),
                font=("Cascadia Mono", 7, "bold"),
                padx=6,
                pady=3,
            )
            b.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=2)
            self.theme_grid.columnconfigure(idx % 2, weight=1)
            self.theme_btns[key] = b

        self.sys_lbl = tk.Label(
            self.side_bottom, text="● LOCAL // UTF-8", font=("Cascadia Mono", 7, "bold"), anchor="w"
        )
        self.sys_lbl.pack(fill="x", pady=(10, 0))

        # 2. Panel Kanan (Command Bar + Find Bar + Stage Mode + Footer)
        self.right_pane = tk.Frame(self.main_split, bd=0, highlightthickness=0)
        self.right_pane.pack(side="left", fill="both", expand=True)

        self.cmd_bar = tk.Frame(self.right_pane, padx=14, pady=9)
        self.cmd_bar.pack(fill="x")

        self.btn_side = HudButton(self.cmd_bar, "«", self.toggle_sidebar, padx=8, pady=4)
        self.btn_side.pack(side="left", padx=(0, 8))

        self.file_badge = tk.Label(
            self.cmd_bar, text="UNTITLED.NXNOTE", font=("Cascadia Mono", 9, "bold"),
            padx=9, pady=3, highlightthickness=1,
        )
        self.file_badge.pack(side="left")

        self.btn_zoom_in = HudButton(self.cmd_bar, "A+", lambda: self.change_font_size(1), padx=6)
        self.btn_zoom_out = HudButton(self.cmd_bar, "A-", lambda: self.change_font_size(-1), padx=6)
        self.btn_find = HudButton(self.cmd_bar, "FIND", self.toggle_find_bar, padx=8)
        self.btn_save_as = HudButton(self.cmd_bar, "SAVE AS", self.save_file_as, padx=8)
        self.btn_save = HudButton(self.cmd_bar, "SAVE", self.save_file, padx=10, primary=True)
        self.btn_open = HudButton(self.cmd_bar, "OPEN", self.open_file, padx=8)
        self.btn_new = HudButton(self.cmd_bar, "NEW", self.new_file, padx=8)

        for b in (
            self.btn_zoom_in,
            self.btn_zoom_out,
            self.btn_find,
            self.btn_save_as,
            self.btn_save,
            self.btn_open,
            self.btn_new,
        ):
            b.pack(side="right", padx=(5, 0))

        self.cmd_div = tk.Frame(self.right_pane, height=1)
        self.cmd_div.pack(fill="x")

        # Bar Pencarian Universal (bekerja di semua 5 mode)
        self.find_bar = tk.Frame(self.right_pane, padx=14, pady=6)
        self.find_var = tk.StringVar()
        self.rep_var = tk.StringVar()
        self.find_lbl = tk.Label(self.find_bar, text="FIND", font=("Cascadia Mono", 8, "bold"))
        self.rep_lbl = tk.Label(self.find_bar, text="REPLACE", font=("Cascadia Mono", 8, "bold"))
        self.match_lbl = tk.Label(self.find_bar, text="", font=("Cascadia Mono", 8, "bold"))

        self.find_entry = tk.Entry(
            self.find_bar, textvariable=self.find_var, width=22, font=("Cascadia Mono", 9),
            bd=0, highlightthickness=1,
        )
        self.rep_entry = tk.Entry(
            self.find_bar, textvariable=self.rep_var, width=18, font=("Cascadia Mono", 9),
            bd=0, highlightthickness=1,
        )
        self.btn_rep_all = HudButton(self.find_bar, "REPLACE ALL", self._replace_all, padx=8, pady=2)
        self.btn_close_find = HudButton(self.find_bar, "✕", self.close_find_bar, padx=7, pady=2)

        self.find_lbl.pack(side="left", padx=(0, 6))
        self.find_entry.pack(side="left", ipady=3, padx=(0, 10))
        self.rep_lbl.pack(side="left", padx=(0, 6))
        self.rep_entry.pack(side="left", ipady=3, padx=(0, 8))
        self.btn_rep_all.pack(side="left", padx=(0, 8))
        self.match_lbl.pack(side="left")
        self.btn_close_find.pack(side="right")

        self.find_entry.bind("<KeyRelease>", lambda _e: self._run_search())
        self.find_entry.bind("<Return>", lambda _e: self._run_search())

        # Stage Konsol Utama (1px border + 2px accent scan-bar)
        self.stage_wrap = tk.Frame(self.right_pane, padx=12, pady=10)
        self.stage_wrap.pack(fill="both", expand=True)

        self.console = tk.Frame(self.stage_wrap, bd=0, highlightthickness=1)
        self.console.pack(fill="both", expand=True)

        self.accent_scan = tk.Frame(self.console, height=2)
        self.accent_scan.pack(fill="x")

        self.stage = tk.Frame(self.console, bd=0, highlightthickness=0)
        self.stage.pack(fill="both", expand=True)

        self.toast = tk.Label(
            self.console, text="", font=("Cascadia Mono", 8, "bold"),
            padx=10, pady=4, highlightthickness=1,
        )

        # Footer Telemetri
        self.foot_div = tk.Frame(self.right_pane, height=1)
        self.foot_div.pack(fill="x")

        self.footer = tk.Frame(self.right_pane, padx=14, pady=6)
        self.footer.pack(fill="x")

        self.stat_lbl = tk.Label(self.footer, font=("Cascadia Mono", 8, "bold"))
        self.stat_lbl.pack(side="left")

        self.metric_pill = tk.Label(
            self.footer, text="", font=("Cascadia Mono", 8, "bold"),
            padx=8, pady=1, highlightthickness=1,
        )
        self.metric_pill.pack(side="left", padx=(12, 0))

        self.hint_lbl = tk.Label(
            self.footer,
            text="CTRL+1..5  •  CTRL+S  •  CTRL+B",
            font=("Cascadia Mono", 7),
        )
        self.hint_lbl.pack(side="right")

    def _bind_shortcuts(self) -> None:
        bindings = {
            "<Control-n>": self.new_file,
            "<Control-N>": self.new_file,
            "<Control-o>": self.open_file,
            "<Control-O>": self.open_file,
            "<Control-s>": self.save_file,
            "<Control-Shift-S>": self.save_file_as,
            "<Control-Shift-s>": self.save_file_as,
            "<Control-f>": self.toggle_find_bar,
            "<Control-F>": self.toggle_find_bar,
            "<Control-t>": self.cycle_theme,
            "<Control-T>": self.cycle_theme,
            "<Control-b>": self.toggle_sidebar,
            "<Control-B>": self.toggle_sidebar,
            "<Control-plus>": lambda: self.change_font_size(1),
            "<Control-equal>": lambda: self.change_font_size(1),
            "<Control-minus>": lambda: self.change_font_size(-1),
            "<Control-0>": lambda: self.change_font_size(0, reset=True),
            "<Escape>": self.close_find_bar,
            "<F11>": self.toggle_fullscreen,
        }
        for idx, key in enumerate(MODE_ORDER, start=1):
            bindings[f"<Control-Key-{idx}>"] = lambda k=key: self.switch_mode(k)
        for seq, fn in bindings.items():
            self.root.bind(seq, lambda _e, f=fn: (f(), "break")[1])

    # ── Manajemen View Mode & Tema ────────────────────────────────────────
    @property
    def current_file(self) -> Path | None:
        return self._files[self.mode_key]

    @current_file.setter
    def current_file(self, value: Path | None) -> None:
        self._files[self.mode_key] = value

    @property
    def is_dirty(self) -> bool:
        return self._dirty[self.mode_key]

    @is_dirty.setter
    def is_dirty(self, value: bool) -> None:
        self._dirty[self.mode_key] = value

    def _get_or_create_view(self, key: str) -> BaseView:
        if key not in self._views:
            v = VIEW_CLASSES[key](
                self.stage,
                lambda k=key: self._on_view_change(k),
                self._show_toast,
            )
            v.apply_theme(THEMES[self.theme_key], self.font_size)
            self._views[key] = v
        return self._views[key]

    def switch_mode(self, key: str, *, silent: bool = False, text_override: str | None = None) -> None:
        if key not in VIEW_CLASSES:
            return
        if self.active_view is not None:
            self.active_view.pack_forget()

        self.mode_key = key
        view = self._get_or_create_view(key)
        view.pack(fill="both", expand=True)
        self.active_view = view

        if text_override is not None:
            view.load_text(text_override)

        if self._find_visible:
            self._run_search()

        meta = next(m for m in MODE_METAS if m.key == key)
        self._style_nav()
        self._update_title()
        self._refresh_telemetry()
        view.focus_main()
        if not silent:
            self._show_toast(f"VIEW // {meta.title}")

    def apply_theme(self, key: str, *, silent: bool = False) -> None:
        t: Theme = THEMES[key]
        self.theme_key = key

        self.root.configure(bg=t.bg)
        self.main_split.configure(bg=t.bg)
        self.right_pane.configure(bg=t.bg)
        self.stage_wrap.configure(bg=t.bg)
        self.find_bar.configure(bg=t.bg)

        for fr in (
            self.sidebar, self.brand_box, self.rec_box, self.side_bottom,
            self.theme_grid, self.cmd_bar, self.footer,
        ):
            fr.configure(bg=t.chrome)
        for div in (
            self.side_div, self.side_sep1, self.side_sep_rec, self.side_sep2,
            self.cmd_div, self.foot_div,
        ):
            div.configure(bg=t.border)

        self.brand_title.configure(bg=t.chrome, fg=t.accent)
        self.brand_sub.configure(bg=t.chrome, fg=t.muted)
        self.nav_hdr.configure(bg=t.chrome, fg=t.muted)
        self.rec_hdr.configure(bg=t.chrome, fg=t.muted)
        self.theme_hdr.configure(bg=t.chrome, fg=t.muted)
        self.sys_lbl.configure(bg=t.chrome, fg=t.ok)

        self.file_badge.configure(
            bg=t.surface_alt, fg=t.ink, highlightbackground=t.border, highlightcolor=t.border
        )

        kw = dict(
            bg=t.surface_alt, hover_bg=t.accent_dim, fg=t.ink,
            border=t.border, accent=t.accent, accent_fg=t.accent_fg,
        )
        for k, b in self.theme_btns.items():
            if k == key:
                b.apply_style(
                    bg=t.accent_dim, hover_bg=t.accent_dim, fg=t.accent,
                    border=t.accent, accent=t.accent, accent_fg=t.accent_fg,
                )
            else:
                b.apply_style(**kw)

        for b in (
            self.btn_side, self.btn_new, self.btn_open, self.btn_save,
            self.btn_save_as, self.btn_find, self.btn_zoom_out, self.btn_zoom_in,
            self.btn_rep_all, self.btn_close_find,
        ):
            b.apply_style(**kw)

        for lbl in (self.find_lbl, self.rep_lbl, self.match_lbl):
            lbl.configure(bg=t.bg, fg=t.muted)
        self.match_lbl.configure(fg=t.accent)
        for ent in (self.find_entry, self.rep_entry):
            ent.configure(
                bg=t.surface, fg=t.ink, insertbackground=t.accent,
                highlightbackground=t.border, highlightcolor=t.accent,
            )

        self.console.configure(bg=t.surface, highlightbackground=t.border, highlightcolor=t.border)
        self.accent_scan.configure(bg=t.accent)
        self.stage.configure(bg=t.surface)
        self.toast.configure(
            bg=t.accent_dim, fg=t.accent, highlightbackground=t.accent, highlightcolor=t.accent
        )

        self.stat_lbl.configure(bg=t.chrome, fg=t.ink)
        self.metric_pill.configure(
            bg=t.accent_dim, fg=t.accent, highlightbackground=t.accent, highlightcolor=t.accent
        )
        self.hint_lbl.configure(bg=t.chrome, fg=t.muted)

        self._style_nav()
        self._render_recent()
        for v in self._views.values():
            v.apply_theme(t, self.font_size)

        self.root.after_idle(lambda: _style_windows_frame(self.root, t))
        if not silent:
            self._show_toast(f"THEME // {t.name.upper()}")

    def _style_nav(self) -> None:
        t = THEMES[self.theme_key]
        for k, item in self.nav_items.items():
            item.apply_style(
                active=(k == self.mode_key),
                bg=t.chrome,
                hover_bg=t.surface_alt,
                active_bg=t.accent_dim,
                ink=t.ink,
                muted=t.muted,
                accent=t.accent,
            )

    def cycle_theme(self) -> None:
        nxt = THEME_ORDER[(THEME_ORDER.index(self.theme_key) + 1) % len(THEME_ORDER)]
        self.apply_theme(nxt)

    def toggle_sidebar(self) -> None:
        if self._sidebar_open:
            self.sidebar.pack_forget()
            self.side_div.pack_forget()
            self.btn_side.configure(text="»")
        else:
            self.sidebar.pack(side="left", fill="y", before=self.right_pane)
            self.side_div.pack(side="left", fill="y", before=self.right_pane)
            self.btn_side.configure(text="«")
        self._sidebar_open = not self._sidebar_open

    def toggle_fullscreen(self) -> None:
        cur = bool(self.root.attributes("-fullscreen"))
        self.root.attributes("-fullscreen", not cur)

    def change_font_size(self, delta: int, *, reset: bool = False) -> None:
        self.font_size = 11 if reset else max(9, min(24, self.font_size + delta))
        t = THEMES[self.theme_key]
        for v in self._views.values():
            v.apply_theme(t, self.font_size)
        self._show_toast(f"FONT // {self.font_size}PT")

    # ── Operasi File Lokal ────────────────────────────────────────────────
    def _confirm_discard(self, key: str | None = None) -> bool:
        target = key or self.mode_key
        if not self._dirty[target]:
            return True
        if target != self.mode_key:
            self.switch_mode(target, silent=True)
        meta = next(m for m in MODE_METAS if m.key == target)
        name = self._files[target].name if self._files[target] else f"UNTITLED{meta.default_ext.upper()} ({meta.title})"
        ans = messagebox.askyesnocancel(
            "Unsaved Changes",
            f"Simpan perubahan pada '{name}' sebelum melanjutkan?",
            parent=self.root,
        )
        if ans is None:
            return False
        return self.save_file() if ans else True

    def new_file(self) -> None:
        if not self._confirm_discard():
            return
        self.current_file = None
        self.is_dirty = False
        if self.active_view:
            self.active_view.load_text("")
        self._update_title()
        self._refresh_telemetry()
        self._show_toast("NEW WORKSPACE READY")

    def open_file(self) -> None:
        chosen = filedialog.askopenfilename(
            parent=self.root, title="Open Local File", filetypes=FILE_TYPES
        )
        if chosen:
            self._load_file(Path(chosen))

    def _load_file(self, path: Path) -> None:
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as err:
            messagebox.showerror("Open Failed", str(err), parent=self.root)
            return
        target, body = unpack_from_file(raw, path.suffix.lower())
        if not self._confirm_discard(target):
            return
        self._files[target] = path
        self._dirty[target] = False
        self.switch_mode(target, silent=True, text_override=body)
        self._remember_recent(path)
        self._show_toast(f"LOADED // {path.name}")

    def save_file(self) -> bool:
        if self.current_file is None:
            return self.save_file_as()
        return self._write_file(self.current_file)

    def save_file_as(self) -> bool:
        meta = next(m for m in MODE_METAS if m.key == self.mode_key)
        initial = self.current_file.name if self.current_file else f"nexus_{meta.key}{meta.default_ext}"
        chosen = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save File to Local Computer",
            defaultextension=meta.default_ext,
            initialfile=initial,
            filetypes=FILE_TYPES,
        )
        if not chosen:
            return False
        return self._write_file(Path(chosen))

    def _write_file(self, path: Path) -> bool:
        content = self.active_view.dump_text() if self.active_view else ""
        payload = pack_for_file(content, self.mode_key, path.suffix.lower())
        try:
            path.write_text(payload, encoding="utf-8")
        except OSError as err:
            messagebox.showerror("Save Failed", str(err), parent=self.root)
            return False
        self.current_file = path
        self.is_dirty = False
        self._update_title()
        self._remember_recent(path)
        self._show_toast(f"SAVED // {path.name}")
        return True

    def _remember_recent(self, path: Path) -> None:
        s = str(path.resolve())
        self.recent_files = [s] + [p for p in self.recent_files if p != s]
        self.recent_files = self.recent_files[:5]
        self._render_recent()

    def _render_recent(self) -> None:
        for w in self.rec_box.winfo_children():
            w.destroy()
        t = THEMES[self.theme_key]
        existing = [Path(p) for p in self.recent_files if Path(p).is_file()]
        if not existing:
            tk.Label(
                self.rec_box, text="— belum ada —", font=("Cascadia Mono", 7),
                bg=t.chrome, fg=t.muted, anchor="w", padx=4,
            ).pack(fill="x")
            return
        for p in existing:
            label = p.name if len(p.name) <= 20 else p.name[:17] + "..."
            row = tk.Label(
                self.rec_box,
                text=f"› {label}",
                font=("Cascadia Mono", 8),
                bg=t.chrome,
                fg=t.ink,
                anchor="w",
                padx=4,
                pady=2,
                cursor="hand2",
            )
            row.pack(fill="x")
            row.bind("<Enter>", lambda _e, w=row: w.configure(bg=t.surface_alt, fg=t.accent))
            row.bind("<Leave>", lambda _e, w=row: w.configure(bg=t.chrome, fg=t.ink))
            row.bind("<Button-1>", lambda _e, target=p: self._load_file(target))

    # ── Pencarian, Telemetri & Konfigurasi ────────────────────────────────
    def toggle_find_bar(self) -> None:
        if not self._find_visible:
            self.find_bar.pack(fill="x", before=self.stage_wrap)
            self._find_visible = True
        self.find_entry.focus_set()
        self.find_entry.select_range(0, "end")

    def close_find_bar(self) -> None:
        if not self._find_visible:
            return
        self.find_bar.pack_forget()
        self._find_visible = False
        self.find_var.set("")
        self.match_lbl.configure(text="")
        if self.active_view:
            self.active_view.search("")
            self.active_view.focus_main()

    def _run_search(self) -> None:
        if not self.active_view:
            return
        q = self.find_var.get()
        n = self.active_view.search(q)
        self.match_lbl.configure(text=f"{n} MATCH" if q else "")

    def _replace_all(self) -> None:
        if not self.active_view:
            return
        q = self.find_var.get()
        if not q:
            return
        n = self.active_view.replace_all(q, self.rep_var.get())
        self._run_search()
        if n:
            self._on_view_change()
            self._show_toast(f"REPLACED // {n} ITEMS")

    def _on_view_change(self, key: str | None = None) -> None:
        target = key or self.mode_key
        if not self._dirty[target]:
            self._dirty[target] = True
            if target == self.mode_key:
                self._update_title()
        if self._tel_job:
            self.root.after_cancel(self._tel_job)
        self._tel_job = self.root.after(100, self._refresh_telemetry)

    def _refresh_telemetry(self) -> None:
        self._tel_job = None
        if not self.active_view:
            return
        left, pill = self.active_view.get_telemetry()
        self.stat_lbl.configure(text=left)
        self.metric_pill.configure(text=pill)

    def _update_title(self) -> None:
        meta = next(m for m in MODE_METAS if m.key == self.mode_key)
        name = self.current_file.name if self.current_file else f"UNTITLED{meta.default_ext.upper()}"
        short = name if len(name) <= 24 else name[:21] + "..."
        dot = "● " if self.is_dirty else ""
        self.file_badge.configure(text=f"{dot}{short}")
        self.root.title(f"{dot}{name} — NEXUS NOTE")

    def _show_toast(self, message: str) -> None:
        if self._toast_job:
            self.root.after_cancel(self._toast_job)
        self.toast.configure(text=f"[ {message} ]")
        self.toast.place(relx=1.0, rely=1.0, x=-16, y=-14, anchor="se")
        self.toast.lift()
        self._toast_job = self.root.after(2000, self.toast.place_forget)

    def _load_config(self) -> dict:
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_config(self) -> None:
        data = {
            "theme": self.theme_key,
            "mode": self.mode_key,
            "font_size": self.font_size,
            "geometry": (
                self.root.geometry()
                if self.root.state() == "normal"
                else self._cfg.get("geometry", "1140x720")
            ),
            "recent": self.recent_files,
        }
        try:
            CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _on_close(self) -> None:
        for k in MODE_ORDER:
            if self._dirty[k] and not self._confirm_discard(k):
                return
        self._save_config()
        self.root.destroy()


def main() -> None:
    _enable_hidpi()
    root = tk.Tk()
    initial = sys.argv[1] if len(sys.argv) > 1 else None
    NexusNoteApp(root, initial_file=initial)
    root.mainloop()


if __name__ == "__main__":
    main()
