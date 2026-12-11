"""Nexus Note — Aplikasi catatan desktop Sci-Fi Modern dengan multi-tab & Vault kartu."""

from __future__ import annotations

import ctypes
import json
import sys
import tkinter as tk
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import filedialog, messagebox

from exporter import EXPORT_TYPES, export_document, export_from_file
from themes import THEME_ORDER, THEMES, Theme
from vault import VaultView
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
MODE_BY_KEY = {m.key: m for m in MODE_METAS}


@dataclass
class TabDoc:
    """State ringan untuk satu tab terbuka (tanpa menduplikasi widget GUI)."""

    tab_id: int
    mode: str
    path: Path | None = None
    text: str = ""
    meta: dict = field(default_factory=dict)
    dirty: bool = False

    def is_blank_untitled(self) -> bool:
        return (
            self.path is None
            and not self.dirty
            and not self.text.strip()
            and not str(self.meta.get("t", "")).strip()
        )

    def label(self) -> str:
        raw = self.path.name if self.path else (str(self.meta.get("t", "")).strip() or "Untitled")
        return raw if len(raw) <= 18 else raw[:15] + "..."


def _register_file_association() -> None:
    """Daftarkan ekstensi .nxnote & Open With ke HKCU Windows (tanpa butuh admin)."""
    if sys.platform != "win32":
        return
    exe = (
        Path(sys.executable).resolve()
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent / "NexusNote.exe"
    )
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

        set_val(r"Software\Classes\.nxnote", "", "NexusNote.Document")
        set_val(r"Software\Classes\NexusNote.Document", "", "Nexus Note Document")
        set_val(r"Software\Classes\NexusNote.Document\DefaultIcon", "", f"{exe_str},0")
        set_val(r"Software\Classes\NexusNote.Document\shell\open\command", "", open_cmd)

        app_key = r"Software\Classes\Applications\NexusNote.exe"
        set_val(app_key, "FriendlyAppName", "NEXUS // NOTE")
        set_val(app_key + r"\DefaultIcon", "", f"{exe_str},0")
        set_val(app_key + r"\shell\open\command", "", open_cmd)
        for ext in (".nxnote", ".txt", ".md", ".log"):
            set_val(app_key + r"\SupportedTypes", ext, "")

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
    """Shell HUD utama dengan multi-tab bergaya Notepad, Vault kartu, dan 5 mode."""

    def __init__(self, root: tk.Tk, initial_file: str | None = None) -> None:
        self.root = root
        self._cfg = self._load_config()
        self.theme_key: str = self._cfg.get("theme", "cyan")
        if self.theme_key not in THEMES:
            self.theme_key = "cyan"
        start_mode = self._cfg.get("mode", "notes")
        if start_mode != "vault" and start_mode not in VIEW_CLASSES:
            start_mode = "notes"
        self.mode_key: str = start_mode
        self.font_size: int = max(9, min(24, int(self._cfg.get("font_size", 11))))

        self.recent_files: list[str] = [
            p for p in self._cfg.get("recent", []) if isinstance(p, str) and Path(p).is_file()
        ][:30]
        self.pinned_files: set[str] = {
            p for p in self._cfg.get("pinned", []) if isinstance(p, str) and Path(p).is_file()
        }
        self.archived_files: set[str] = {
            p for p in self._cfg.get("archived", []) if isinstance(p, str) and Path(p).is_file()
        }

        self.tabs: list[TabDoc] = []
        self._next_tab_id: int = 1
        self.active_tab_id: int | None = None
        self._restoring: bool = False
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

        if initial_file and Path(initial_file).is_file():
            self._load_file(Path(initial_file))
        elif start_mode == "vault":
            self.open_vault(silent=True)
        else:
            self.create_tab(start_mode, silent=True)

        self.root.after(250, _register_file_association)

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

        # 1. Sidebar Kiri (auto-fit terhadap DPI Windows)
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
            self.sidebar, text="WORKSPACE  [CTRL+E / 1..5]", font=("Cascadia Mono", 7, "bold"),
            anchor="w", padx=14, pady=8,
        )
        self.nav_hdr.pack(fill="x")

        self.nav_items: dict[str, NavItem] = {}
        vault_nav = NavItem(
            self.sidebar, "▤", "00 FILES", "Recent, pin & arsip", lambda: self.open_vault()
        )
        vault_nav.pack(fill="x", pady=(1, 4))
        self.nav_items["vault"] = vault_nav

        self.side_sep_modes = tk.Frame(self.sidebar, height=1)
        self.side_sep_modes.pack(fill="x", pady=(2, 4))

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

        # Panel Bawah Sidebar (Tema HUD)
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
                self.theme_grid, THEMES[key].code, lambda k=key: self.apply_theme(k),
                font=("Cascadia Mono", 7, "bold"), padx=6, pady=3,
            )
            b.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=2)
            self.theme_grid.columnconfigure(idx % 2, weight=1)
            self.theme_btns[key] = b

        self.sys_lbl = tk.Label(
            self.side_bottom, text="● LOCAL // UTF-8", font=("Cascadia Mono", 7, "bold"), anchor="w"
        )
        self.sys_lbl.pack(fill="x", pady=(10, 0))

        # 2. Panel Kanan (Multi-Tab Header + Command Bar + Find + Stage + Footer)
        self.right_pane = tk.Frame(self.main_split, bd=0, highlightthickness=0)
        self.right_pane.pack(side="left", fill="both", expand=True)

        # Bar Multi-Tab di bagian paling atas header (seperti Windows 11 Notepad)
        self.tab_bar = tk.Frame(self.right_pane, padx=10, pady=4)
        self.tab_bar.pack(fill="x")
        self.tab_div = tk.Frame(self.right_pane, height=1)
        self.tab_div.pack(fill="x")

        # Command Bar
        self.cmd_bar = tk.Frame(self.right_pane, padx=14, pady=8)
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
        self.btn_find = HudButton(self.cmd_bar, "FIND", self.toggle_find_bar, padx=7)
        self.btn_export = HudButton(self.cmd_bar, "EXPORT", self.export_active, padx=8)
        self.btn_save_as = HudButton(self.cmd_bar, "SAVE AS", self.save_file_as, padx=7)
        self.btn_save = HudButton(self.cmd_bar, "SAVE", self.save_file, padx=9, primary=True)
        self.btn_open = HudButton(self.cmd_bar, "OPEN", self.open_file, padx=7)
        self.btn_new = HudButton(self.cmd_bar, "NEW", self.new_file, padx=7)

        for b in (
            self.btn_zoom_in, self.btn_zoom_out, self.btn_find,
            self.btn_export, self.btn_save_as, self.btn_save, self.btn_open, self.btn_new,
        ):
            b.pack(side="right", padx=(4, 0))

        self.cmd_div = tk.Frame(self.right_pane, height=1)
        self.cmd_div.pack(fill="x")

        # Bar Pencarian Universal
        self.find_bar = tk.Frame(self.right_pane, padx=14, pady=6)
        self.find_var = tk.StringVar()
        self.rep_var = tk.StringVar()
        self.find_lbl = tk.Label(self.find_bar, text="FIND", font=("Cascadia Mono", 8, "bold"))
        self.rep_lbl = tk.Label(self.find_bar, text="REPLACE", font=("Cascadia Mono", 8, "bold"))
        self.match_lbl = tk.Label(self.find_bar, text="", font=("Cascadia Mono", 8, "bold"))

        self.find_entry = tk.Entry(
            self.find_bar, textvariable=self.find_var, width=22, font=("Cascadia Mono", 9), bd=0, highlightthickness=1
        )
        self.rep_entry = tk.Entry(
            self.find_bar, textvariable=self.rep_var, width=18, font=("Cascadia Mono", 9), bd=0, highlightthickness=1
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

        # Stage Konsol Utama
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
            self.footer, text="CTRL+N TAB  •  CTRL+W TUTUP  •  CTRL+S SIMPAN", font=("Cascadia Mono", 7)
        )
        self.hint_lbl.pack(side="right")

    def _bind_shortcuts(self) -> None:
        bindings = {
            "<Control-n>": self.new_file,
            "<Control-N>": self.new_file,
            "<Control-w>": self.close_active_tab,
            "<Control-W>": self.close_active_tab,
            "<Control-Tab>": self.next_tab,
            "<Control-o>": self.open_file,
            "<Control-O>": self.open_file,
            "<Control-s>": self.save_file,
            "<Control-Shift-S>": self.save_file_as,
            "<Control-Shift-s>": self.save_file_as,
            "<Control-Shift-X>": self.export_active,
            "<Control-Shift-x>": self.export_active,
            "<Control-f>": self.toggle_find_bar,
            "<Control-F>": self.toggle_find_bar,
            "<Control-t>": self.cycle_theme,
            "<Control-T>": self.cycle_theme,
            "<Control-b>": self.toggle_sidebar,
            "<Control-B>": self.toggle_sidebar,
            "<Control-e>": self.open_vault,
            "<Control-E>": self.open_vault,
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

    # ── Manajemen Multi-Tab Ringan ────────────────────────────────────────
    @property
    def active_tab(self) -> TabDoc | None:
        if self.mode_key == "vault" or self.active_tab_id is None:
            return None
        return next((t for t in self.tabs if t.tab_id == self.active_tab_id), None)

    @property
    def current_file(self) -> Path | None:
        tab = self.active_tab
        return tab.path if tab else None

    @property
    def is_dirty(self) -> bool:
        tab = self.active_tab
        return tab.dirty if tab else False

    def _snapshot_active_tab(self) -> None:
        tab = self.active_tab
        if tab is not None and self.active_view is not None and not isinstance(self.active_view, VaultView):
            tab.text = self.active_view.dump_text()
            tab.meta = self.active_view.get_meta()

    def _get_or_create_view(self, key: str) -> BaseView:
        if key not in self._views:
            if key == "vault":
                v: BaseView = VaultView(
                    self.stage,
                    on_open_file=self._load_file,
                    on_new_note=lambda: self.create_tab("notes"),
                    on_browse_open=self.open_file,
                    on_pin_toggle=self._toggle_pin,
                    on_archive_toggle=self._toggle_archive,
                    on_export_file=self.export_from_vault,
                    on_remove_entry=self._remove_recent,
                    on_delete_disk=self._delete_file_disk,
                    on_toast=self._show_toast,
                )
            else:
                v = VIEW_CLASSES[key](self.stage, self._on_view_change, self._show_toast)
            v.apply_theme(THEMES[self.theme_key], self.font_size)
            self._views[key] = v
        return self._views[key]

    def _show_stage_view(self, key: str) -> BaseView:
        if self.active_view is not None:
            self.active_view.pack_forget()
        self.mode_key = key
        view = self._get_or_create_view(key)
        view.pack(fill="both", expand=True)
        self.active_view = view
        return view

    def create_tab(
        self,
        mode: str = "notes",
        *,
        path: Path | None = None,
        text: str = "",
        meta: dict | None = None,
        silent: bool = False,
    ) -> TabDoc:
        self._snapshot_active_tab()
        tab = TabDoc(
            tab_id=self._next_tab_id,
            mode=mode if mode in VIEW_CLASSES else "notes",
            path=path,
            text=text,
            meta=dict(meta or {}),
            dirty=False,
        )
        self._next_tab_id += 1
        self.tabs.append(tab)
        self.activate_tab(tab.tab_id, silent=silent)
        return tab

    def activate_tab(self, tab_id: int, *, silent: bool = False) -> None:
        target = next((t for t in self.tabs if t.tab_id == tab_id), None)
        if target is None:
            return
        if self.active_tab_id != tab_id or self.mode_key == "vault":
            self._snapshot_active_tab()
        self.active_tab_id = target.tab_id
        view = self._show_stage_view(target.mode)

        self._restoring = True
        view.load_text(target.text)
        if target.meta:
            view.set_meta(target.meta)
        self._restoring = False

        if self._find_visible:
            self._run_search()
        self._style_nav()
        self._render_tabs()
        self._update_title()
        self._refresh_telemetry()
        view.focus_main()
        if not silent:
            self._show_toast(f"TAB // {target.label()}")

    def close_tab(self, tab_id: int) -> bool:
        idx = next((i for i, t in enumerate(self.tabs) if t.tab_id == tab_id), -1)
        if idx < 0:
            return False
        tab = self.tabs[idx]
        if tab.dirty:
            self.activate_tab(tab_id, silent=True)
            if not self._confirm_discard_tab(tab):
                return False
        self.tabs.pop(idx)
        if self.active_tab_id == tab_id:
            self.active_tab_id = None
            if self.tabs:
                nxt = self.tabs[min(idx, len(self.tabs) - 1)]
                self.activate_tab(nxt.tab_id, silent=True)
            else:
                self.open_vault(silent=True)
        else:
            self._render_tabs()
        return True

    def close_active_tab(self) -> None:
        if self.active_tab is not None:
            self.close_tab(self.active_tab.tab_id)

    def next_tab(self) -> None:
        if not self.tabs:
            return
        if self.active_tab is None:
            self.activate_tab(self.tabs[0].tab_id, silent=True)
            return
        cur_idx = next(i for i, t in enumerate(self.tabs) if t.tab_id == self.active_tab_id)
        self.activate_tab(self.tabs[(cur_idx + 1) % len(self.tabs)].tab_id, silent=True)

    def open_vault(self, *, silent: bool = False) -> None:
        self._snapshot_active_tab()
        view = self._show_stage_view("vault")
        if isinstance(view, VaultView):
            view.set_data(self.recent_files, self.pinned_files, self.archived_files)
        if self._find_visible:
            self._run_search()
        self._style_nav()
        self._render_tabs()
        self._update_title()
        self._refresh_telemetry()
        if not silent:
            self._show_toast("VIEW // 00 FILES")

    def switch_mode(self, key: str, *, silent: bool = False) -> None:
        """Logika pindah mode dari sidebar: dari 00 FILES selalu buka lembar kosong baru."""
        if key == "vault":
            self.open_vault(silent=silent)
            return
        if key not in VIEW_CLASSES:
            return

        coming_from_vault = self.mode_key == "vault"
        self._snapshot_active_tab()

        if coming_from_vault:
            # Dari halaman 00 FILES ke mode catatan -> selalu buka tab baru yang bersih/kosong
            blank = next((t for t in self.tabs if t.mode == key and t.is_blank_untitled()), None)
            if blank is not None:
                self.activate_tab(blank.tab_id, silent=silent)
            else:
                self.create_tab(key, silent=silent)
            return

        # Dari mode lain: jika sudah ada tab kosong untuk mode tujuan gunakan itu, atau buka tab baru
        cur = self.active_tab
        if cur is not None and cur.mode == key:
            return
        existing = next((t for t in reversed(self.tabs) if t.mode == key), None)
        if existing is not None:
            self.activate_tab(existing.tab_id, silent=silent)
        else:
            self.create_tab(key, silent=silent)

    def _render_tabs(self) -> None:
        for w in self.tab_bar.winfo_children():
            w.destroy()
        t = THEMES[self.theme_key]
        is_vault = self.mode_key == "vault"

        for tab in self.tabs:
            active = (not is_vault) and (tab.tab_id == self.active_tab_id)
            bg = t.surface if active else t.chrome
            fg = t.accent if active else t.muted
            border = t.accent if active else t.border

            pill = tk.Frame(
                self.tab_bar, bg=bg, bd=0, highlightthickness=1,
                highlightbackground=border, highlightcolor=border, cursor="hand2",
            )
            pill.pack(side="left", padx=(0, 4))

            if active:
                tk.Frame(pill, height=2, bg=t.accent).pack(fill="x")

            inner = tk.Frame(pill, bg=bg, padx=7, pady=3, cursor="hand2")
            inner.pack(fill="both")

            glyph = MODE_BY_KEY[tab.mode].glyph
            dot = "● " if tab.dirty else ""
            lbl = tk.Label(
                inner, text=f"{glyph} {dot}{tab.label()}",
                font=("Cascadia Mono", 8, "bold" if active else "normal"),
                bg=bg, fg=fg, cursor="hand2",
            )
            lbl.pack(side="left")

            cls_b = tk.Label(
                inner, text="×", font=("Cascadia Mono", 9, "bold"),
                bg=bg, fg=t.muted, padx=5, cursor="hand2",
            )
            cls_b.pack(side="left", padx=(4, 0))

            for w in (pill, inner, lbl):
                w.bind("<Button-1>", lambda _e, tid=tab.tab_id: self.activate_tab(tid, silent=True))
            cls_b.bind("<Enter>", lambda _e, w=cls_b: w.configure(fg=t.danger))
            cls_b.bind("<Leave>", lambda _e, w=cls_b: w.configure(fg=t.muted))
            cls_b.bind("<Button-1>", lambda _e, tid=tab.tab_id: (self.close_tab(tid), "break")[1])

        # Tombol '+' untuk membuka tab catatan baru (seperti Notepad)
        add_mode = self.mode_key if self.mode_key in VIEW_CLASSES else "notes"
        add_btn = HudButton(
            self.tab_bar, "+", lambda m=add_mode: self.create_tab(m),
            font=("Cascadia Mono", 9, "bold"), padx=8, pady=2,
        )
        add_btn.apply_style(
            bg=t.surface_alt, hover_bg=t.accent_dim, fg=t.accent,
            border=t.border, accent=t.accent, accent_fg=t.accent_fg,
        )
        add_btn.pack(side="left", padx=(2, 0))

    # ── Tema & Kontrol Tampilan ───────────────────────────────────────────
    def apply_theme(self, key: str, *, silent: bool = False) -> None:
        t: Theme = THEMES[key]
        self.theme_key = key

        self.root.configure(bg=t.bg)
        self.main_split.configure(bg=t.bg)
        self.right_pane.configure(bg=t.bg)
        self.stage_wrap.configure(bg=t.bg)
        self.find_bar.configure(bg=t.bg)

        for fr in (
            self.sidebar, self.brand_box, self.side_bottom,
            self.theme_grid, self.tab_bar, self.cmd_bar, self.footer,
        ):
            fr.configure(bg=t.chrome)
        for div in (
            self.side_div, self.side_sep1, self.side_sep_modes, self.side_sep2,
            self.tab_div, self.cmd_div, self.foot_div,
        ):
            div.configure(bg=t.border)

        self.brand_title.configure(bg=t.chrome, fg=t.accent)
        self.brand_sub.configure(bg=t.chrome, fg=t.muted)
        self.nav_hdr.configure(bg=t.chrome, fg=t.muted)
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
            self.btn_save_as, self.btn_export, self.btn_find, self.btn_zoom_out, self.btn_zoom_in,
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
        self._render_tabs()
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
                bg=t.chrome, hover_bg=t.surface_alt, active_bg=t.accent_dim,
                ink=t.ink, muted=t.muted, accent=t.accent,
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
        self.root.attributes("-fullscreen", not bool(self.root.attributes("-fullscreen")))

    def change_font_size(self, delta: int, *, reset: bool = False) -> None:
        self.font_size = 11 if reset else max(9, min(24, self.font_size + delta))
        t = THEMES[self.theme_key]
        for v in self._views.values():
            v.apply_theme(t, self.font_size)
        self._show_toast(f"FONT // {self.font_size}PT")

    # ── Operasi File Lokal & Vault (Pin / Arsip / Hapus) ──────────────────
    def _confirm_discard_tab(self, tab: TabDoc) -> bool:
        if not tab.dirty:
            return True
        ans = messagebox.askyesnocancel(
            "Unsaved Changes",
            f"Simpan perubahan pada '{tab.label()}' sebelum melanjutkan?",
            parent=self.root,
        )
        if ans is None:
            return False
        return self.save_file() if ans else True

    def new_file(self) -> None:
        target_mode = self.mode_key if self.mode_key in VIEW_CLASSES else "notes"
        self.create_tab(target_mode, silent=True)
        self._show_toast("NEW TAB READY")

    def open_file(self) -> None:
        chosen = filedialog.askopenfilename(
            parent=self.root, title="Open Local File", filetypes=FILE_TYPES
        )
        if chosen:
            self._load_file(Path(chosen))

    def _load_file(self, path: Path) -> None:
        resolved = path.resolve()
        # Jika file sudah terbuka di salah satu tab, langsung fokus ke tab tersebut
        existing = next((t for t in self.tabs if t.path and t.path.resolve() == resolved), None)
        if existing is not None:
            self.activate_tab(existing.tab_id, silent=True)
            self._show_toast(f"OPENED // {path.name}")
            return

        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError as err:
            messagebox.showerror("Open Failed", str(err), parent=self.root)
            return

        target_mode, body, meta = unpack_from_file(raw, path.suffix.lower())
        self._snapshot_active_tab()

        # Gunakan ulang 1 tab kosong awal bila hanya ada 1 tab tak terpakai, selain itu buka tab baru
        if len(self.tabs) == 1 and self.tabs[0].is_blank_untitled():
            tab = self.tabs[0]
            tab.mode, tab.path, tab.text, tab.meta, tab.dirty = target_mode, path, body, meta, False
            self.activate_tab(tab.tab_id, silent=True)
        else:
            self.create_tab(target_mode, path=path, text=body, meta=meta, silent=True)

        self._remember_recent(path)
        self._show_toast(f"LOADED // {path.name}")

    def save_file(self) -> bool:
        tab = self.active_tab
        if tab is None:
            self._show_toast("PILIH TAB CATATAN UNTUK MENYIMPAN")
            return False
        if tab.path is None:
            return self.save_file_as()
        return self._write_file(tab.path)

    def save_file_as(self) -> bool:
        tab = self.active_tab
        if tab is None:
            self._show_toast("PILIH TAB CATATAN UNTUK MENYIMPAN")
            return False
        meta = MODE_BY_KEY[tab.mode]
        initial = tab.path.name if tab.path else f"nexus_{meta.key}{meta.default_ext}"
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

    def export_active(self) -> bool:
        """Ekspor tab aktif ke HTML / RTF Word / TXT polos / MD untuk dibagikan ke PC lain."""
        tab = self.active_tab
        if tab is None or self.active_view is None:
            self._show_toast("PILIH TAB CATATAN UNTUK EKSPOR")
            return False
        stem = tab.path.stem if tab.path else (str(self.active_view.get_meta().get("t", "")).strip() or f"nexus_{tab.mode}")
        safe_stem = "".join(c if c not in r'\/:*?"<>|' else "_" for c in stem)
        chosen = filedialog.asksaveasfilename(
            parent=self.root,
            title="Ekspor untuk Dibagikan (HTML / Word RTF / TXT / MD)",
            defaultextension=".html",
            initialfile=f"{safe_stem}.html",
            filetypes=EXPORT_TYPES,
        )
        if not chosen:
            return False
        dest = Path(chosen)
        try:
            export_document(
                dest,
                mode=tab.mode,
                text=self.active_view.dump_text(),
                meta=self.active_view.get_meta(),
            )
        except OSError as err:
            messagebox.showerror("Export Failed", str(err), parent=self.root)
            return False
        self._show_toast(f"EXPORTED // {dest.name}")
        return True

    def export_from_vault(self, src: Path) -> None:
        chosen = filedialog.asksaveasfilename(
            parent=self.root,
            title=f"Ekspor '{src.name}' untuk Dibagikan",
            defaultextension=".html",
            initialfile=f"{src.stem}.html",
            filetypes=EXPORT_TYPES,
        )
        if not chosen:
            return
        dest = Path(chosen)
        try:
            export_from_file(src, dest)
        except OSError as err:
            messagebox.showerror("Export Failed", str(err), parent=self.root)
            return
        self._show_toast(f"EXPORTED // {dest.name}")

    def _write_file(self, path: Path) -> bool:
        tab = self.active_tab
        if tab is None or self.active_view is None:
            return False
        content = self.active_view.dump_text()
        meta = self.active_view.get_meta()
        payload = pack_for_file(content, tab.mode, path.suffix.lower(), meta)
        try:
            path.write_text(payload, encoding="utf-8")
        except OSError as err:
            messagebox.showerror("Save Failed", str(err), parent=self.root)
            return False
        tab.path = path
        tab.text = content
        tab.meta = meta
        tab.dirty = False
        self._render_tabs()
        self._update_title()
        self._remember_recent(path)
        self._show_toast(f"SAVED // {path.name}")
        return True

    def _remember_recent(self, path: Path) -> None:
        s = str(path.resolve())
        self.recent_files = [s] + [p for p in self.recent_files if p != s]
        self.recent_files = self.recent_files[:30]
        self._sync_vault()
        self._save_config()

    def _toggle_pin(self, key: str) -> bool:
        if key in self.pinned_files:
            self.pinned_files.remove(key)
            pinned = False
        else:
            self.pinned_files.add(key)
            self.archived_files.discard(key)  # Pin otomatis keluarkan dari arsip (ala Google Keep)
            pinned = True
        self._sync_vault()
        self._save_config()
        return pinned

    def _toggle_archive(self, key: str) -> bool:
        if key in self.archived_files:
            self.archived_files.remove(key)
            archived = False
        else:
            self.archived_files.add(key)
            self.pinned_files.discard(key)  # Arsip otomatis lepas pin (ala Google Keep)
            archived = True
        self._sync_vault()
        self._save_config()
        return archived

    def _remove_recent(self, key: str) -> None:
        self.recent_files = [p for p in self.recent_files if p != key]
        self.pinned_files.discard(key)
        self.archived_files.discard(key)
        self._sync_vault()
        self._save_config()

    def _delete_file_disk(self, path: Path) -> bool:
        key = str(path.resolve())
        try:
            path.unlink(missing_ok=True)
        except OSError as err:
            messagebox.showerror("Delete Failed", str(err), parent=self.root)
            return False
        for tab in list(self.tabs):
            if tab.path and str(tab.path.resolve()) == key:
                tab.dirty = False
                self.close_tab(tab.tab_id)
        self._remove_recent(key)
        return True

    def _sync_vault(self) -> None:
        v = self._views.get("vault")
        if isinstance(v, VaultView):
            v.set_data(self.recent_files, self.pinned_files, self.archived_files)
            if self.mode_key == "vault":
                self._refresh_telemetry()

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

    def _on_view_change(self) -> None:
        if self._restoring:
            return
        tab = self.active_tab
        if tab is not None and not tab.dirty:
            tab.dirty = True
            self._render_tabs()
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
        if self.mode_key == "vault":
            self.file_badge.configure(text="VAULT // RECENT FILES")
            self.root.title("VAULT — NEXUS NOTE")
            return
        tab = self.active_tab
        ext = MODE_BY_KEY[self.mode_key].default_ext.upper()
        name = tab.path.name if (tab and tab.path) else f"UNTITLED{ext}"
        short = name if len(name) <= 24 else name[:21] + "..."
        dot = "● " if (tab and tab.dirty) else ""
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
            "pinned": sorted(self.pinned_files),
            "archived": sorted(self.archived_files),
        }
        try:
            CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _on_close(self) -> None:
        self._snapshot_active_tab()
        for tab in list(self.tabs):
            if tab.dirty:
                self.activate_tab(tab.tab_id, silent=True)
                if not self._confirm_discard_tab(tab):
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
