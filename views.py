"""5 Tampilan Mode Catatan Interaktif (Notes, List, Board, Log, Code) untuk Nexus Note."""

from __future__ import annotations

import json
import re
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from themes import Theme
from widgets import HudButton, ScrollFrame, SlimScrollbar


@dataclass(frozen=True, slots=True)
class ModeMeta:
    key: str
    glyph: str
    title: str
    subtitle: str
    default_ext: str


MODE_METAS: tuple[ModeMeta, ...] = (
    ModeMeta("notes", "≡", "01 NOTES", "Dokumen & sub-bab", ".nxnote"),
    ModeMeta("list", "☑", "02 LIST", "Checklist & prioritas", ".nxnote"),
    ModeMeta("board", "■", "03 BOARD", "Kanban 3 kolom", ".nxnote"),
    ModeMeta("log", "◈", "04 LOG", "Timeline kronologis", ".nxnote"),
    ModeMeta("code", ">_", "05 CODE", "Konsol kode & raw", ".nxnote"),
)
MODE_ORDER: tuple[str, ...] = tuple(m.key for m in MODE_METAS)

_JSON_HDR_RE = re.compile(r"^<!--\s*nexus:(\{[^\n]*\})\s*-->\r?\n?")
_LEGACY_HDR_RE = re.compile(r"^<!--\s*nexus:mode=([a-z]+)(?:\s+align=([^\s]+))?\s*-->\r?\n?")
_CODE_EXTS = frozenset({
    ".py", ".pyw", ".js", ".ts", ".jsx", ".tsx", ".json", ".html", ".css",
    ".c", ".cpp", ".h", ".rs", ".go", ".java", ".sh", ".ps1", ".sql", ".yaml", ".yml", ".toml",
})
_RE_LOG_LINE = re.compile(r"^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}(?::\d{2})?)\]\s*(?:\[(INFO|WORK|IDEA|WARN)\]\s*)?(.*)$")
_RE_BOARD_HDR = re.compile(r"^##\s*(?:0\d\s*//\s*)?(BACKLOG|ACTIVE|DEPLOYED)\b", re.I)
_RE_LIST_ITEM = re.compile(r"^(?:-\s*)?\[([ xX])\]\s*(?:\[(HIGH|MED|LOW)\]\s*)?(.*)$")
_RE_BULLET_STRIP = re.compile(r"^[-*]\s+")
_RE_BOARD_STRIP = re.compile(r"^(?:-\s*)?(?:\[[ xX]\]\s*)?")


def pack_for_file(text: str, mode_key: str, ext: str, meta: dict | None = None) -> str:
    """Sematkan metadata JSON ringkas khusus pada file .nxnote agar gaya WYSIWYG tetap utuh."""
    if ext != ".nxnote":
        return text
    payload: dict[str, object] = {"mode": mode_key}
    if meta:
        payload.update({k: v for k, v in meta.items() if v})
    hdr = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return f"<!-- nexus:{hdr} -->\n{text}"


def unpack_from_file(raw: str, ext: str) -> tuple[str, str, dict]:
    """Ekstrak (mode_key, isi_bersih, meta_dict) saat membuka file lokal."""
    jm = _JSON_HDR_RE.match(raw)
    if jm:
        try:
            data = json.loads(jm.group(1))
            mode = data.get("mode", "notes")
            if mode in MODE_ORDER:
                return mode, raw[jm.end() :], data
        except ValueError:
            pass
    lm = _LEGACY_HDR_RE.match(raw)
    if lm and lm.group(1) in MODE_ORDER:
        meta: dict[str, object] = {}
        if lm.group(2):
            meta["a"] = {
                k: v for tok in lm.group(2).split(",") if ":" in tok for k, v in [tok.split(":", 1)]
            }
        return lm.group(1), raw[lm.end() :], meta
    return detect_mode(raw, ext), raw, {}


def detect_mode(text: str, ext: str) -> str:
    """Deteksi mode tampilan yang paling cocok untuk file teks biasa."""
    if ext in _CODE_EXTS:
        return "code"
    if ext == ".log" or re.search(r"^\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\]", text, re.M):
        return "log"
    if re.search(r"^##\s+(BACKLOG|ACTIVE|DEPLOYED)\b", text, re.M | re.I):
        return "board"
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines and sum(1 for ln in lines if _RE_LIST_ITEM.match(ln)) >= max(1, len(lines) // 2):
        return "list"
    return "notes"


def _style_toggles(btns: dict[str, HudButton], active_key: str, t: Theme) -> None:
    """Gaya seragam untuk grup tombol toggle (filter / perataan / style)."""
    for key, btn in btns.items():
        active = key == active_key
        btn.apply_style(
            bg=t.accent_dim if active else t.surface,
            hover_bg=t.accent_dim,
            fg=t.accent if active else t.muted,
            border=t.accent if active else t.border,
            accent=t.accent,
            accent_fg=t.accent_fg,
        )


def _text_search(editor: tk.Text, query: str) -> int:
    editor.tag_remove("match", "1.0", "end")
    if not query:
        return 0
    count, pos, first = 0, "1.0", None
    while pos := editor.search(query, pos, "end", nocase=True):
        first = first or pos
        end = f"{pos}+{len(query)}c"
        editor.tag_add("match", pos, end)
        pos = end
        count += 1
    if first:
        editor.see(first)
    return count


def _text_replace_all(editor: tk.Text, query: str, rep: str) -> int:
    if not query:
        return 0
    count, pos = 0, "1.0"
    while pos := editor.search(query, pos, "end", nocase=True):
        end = f"{pos}+{len(query)}c"
        editor.delete(pos, end)
        editor.insert(pos, rep)
        pos = f"{pos}+{len(rep)}c"
        count += 1
    return count


class BaseView(tk.Frame):
    """Antarmuka standar untuk semua tampilan mode catatan."""

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, bd=0, highlightthickness=0)
        self._on_change = on_change
        self._on_toast = on_toast
        self._theme: Theme | None = None
        self._font_size: int = 11

    def load_text(self, text: str) -> None: ...
    def dump_text(self) -> str: return ""
    def get_meta(self) -> dict: return {}
    def set_meta(self, meta: dict) -> None: ...
    def apply_theme(self, theme: Theme, font_size: int) -> None: ...
    def get_telemetry(self) -> tuple[str, str]: return ("READY", "")
    def focus_main(self) -> None: self.focus_set()
    def search(self, query: str) -> int: return 0
    def replace_all(self, query: str, rep: str) -> int: return 0


# ═══════════════════════════════════════════════════════════════════════════
# 01 // NOTES VIEW — Dokumen WYSIWYG (Bab, Sub-Bab, Multilevel List, Align)
# ═══════════════════════════════════════════════════════════════════════════
class NotesView(BaseView):
    _RE_DIV = re.compile(r"^[─-]{3,}\s*$", re.M)
    _RE_LIST = re.compile(r"^(\s*)(\d+(?:\.\d+)*\.|[•◦])\s+(.*)$")
    _RE_NUM = re.compile(r"^(\s*)(\d+(?:\.\d+)*)\.\s+(.*)$")
    _RE_BUL = re.compile(r"^(\s*)([•◦])\s+(.*)$")
    _RE_PREFIX = re.compile(r"\s+(?:\d+(?:\.\d+)*\.|[•◦]) $")
    _STYLES = ("normal", "h1", "h2", "h3", "quote")
    _ALIGNS = ("left", "center", "right", "justify")

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, on_change, on_toast)
        self._hl_job: str | None = None
        self._loading = False
        self._cur_style = "normal"
        self._cur_align = "left"

        # Bar format WYSIWYG (tanpa simbol # markdown): Bab, Sub-Bab, List, Perataan
        self.fmt_bar = tk.Frame(self, padx=14, pady=6)
        self.fmt_bar.pack(fill="x")

        self.style_btns: dict[str, HudButton] = {}
        for key, lbl in (
            ("h1", "BAB"),
            ("h2", "SUB-BAB"),
            ("h3", "SUB 2"),
            ("normal", "TEKS"),
            ("quote", "QUOTE"),
        ):
            b = HudButton(self.fmt_bar, lbl, lambda k=key: self.set_block_style(k), padx=7, pady=2)
            b.pack(side="left", padx=(0, 4))
            self.style_btns[key] = b

        self.fmt_sep = tk.Frame(self.fmt_bar, width=1, height=18)
        self.fmt_sep.pack(side="left", padx=5)

        self.tool_btns = [
            HudButton(self.fmt_bar, "CODE", self.toggle_inline_code, padx=7, pady=2),
            HudButton(self.fmt_bar, "1. NUM", self.toggle_numbered_list, padx=7, pady=2),
            HudButton(self.fmt_bar, "• LIST", self.toggle_bullet_list, padx=7, pady=2),
            HudButton(self.fmt_bar, "DIV", lambda: self._insert_text("\n────────────────────\n"), padx=6, pady=2),
            HudButton(self.fmt_bar, "DATE", lambda: self._insert_text(datetime.now().strftime("%Y-%m-%d ")), padx=6, pady=2),
        ]
        for b in self.tool_btns:
            b.pack(side="left", padx=(0, 4))

        self.align_btns: dict[str, HudButton] = {}
        for key, lbl in (("justify", "J"), ("right", "R"), ("center", "C"), ("left", "L")):
            b = HudButton(self.fmt_bar, lbl, lambda k=key: self.set_alignment(k), padx=7, pady=2)
            b.pack(side="right", padx=(3, 0))
            self.align_btns[key] = b

        self.align_lbl = tk.Label(self.fmt_bar, text="ALIGN", font=("Cascadia Mono", 7, "bold"))
        self.align_lbl.pack(side="right", padx=(6, 4))

        self.div1 = tk.Frame(self, height=1)
        self.div1.pack(fill="x")

        # Judul dokumen (tersimpan bersih tanpa #)
        self.title_box = tk.Frame(self, padx=26, pady=12)
        self.title_box.pack(fill="x")
        self.title_var = tk.StringVar()
        self.title_entry = tk.Entry(
            self.title_box, textvariable=self.title_var, bd=0, highlightthickness=0
        )
        self.title_entry.pack(fill="x")
        self.title_hint = tk.Label(self.title_box, text="DOCUMENT TITLE", font=("Cascadia Mono", 8), anchor="w")
        self.title_hint.pack(fill="x", pady=(3, 0))
        self.title_var.trace_add("write", lambda *_: self._notify_edit())

        self.div2 = tk.Frame(self, height=1)
        self.div2.pack(fill="x", padx=26)

        # Area ketik dokumen utama
        self.body_wrap = tk.Frame(self)
        self.body_wrap.pack(fill="both", expand=True)
        self.editor = tk.Text(
            self.body_wrap,
            undo=True,
            autoseparators=True,
            maxundo=128,
            wrap="word",
            bd=0,
            highlightthickness=0,
            padx=26,
            pady=14,
            spacing1=3,
            spacing2=3,
            spacing3=6,
            insertwidth=2,
        )
        self.scroll = SlimScrollbar(self.body_wrap, self.editor.yview)
        self.editor.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y", padx=(0, 4), pady=6)
        self.editor.pack(side="left", fill="both", expand=True)

        self.editor.bind("<<Modified>>", self._on_mod)
        self.editor.bind("<Return>", self._on_enter)
        self.editor.bind("<space>", self._on_space)
        self.editor.bind("<BackSpace>", self._on_backspace)
        self.editor.bind("<Tab>", self._on_tab)
        self.editor.bind("<Shift-Tab>", self._on_shift_tab)
        self.editor.bind("<ISO_Left_Tab>", self._on_shift_tab)
        self.editor.bind("<ButtonRelease-1>", lambda _e: self._sync_indicators())
        self.editor.bind("<KeyRelease>", lambda _e: self._sync_indicators())
        self.editor.bind("<Control-Shift-L>", lambda _e: (self.set_alignment("left"), "break")[1])
        self.editor.bind("<Control-Shift-E>", lambda _e: (self.set_alignment("center"), "break")[1])
        self.editor.bind("<Control-Shift-R>", lambda _e: (self.set_alignment("right"), "break")[1])
        self.editor.bind("<Control-Shift-J>", lambda _e: (self.set_alignment("justify"), "break")[1])
        self.title_entry.bind("<Return>", lambda _e: (self.editor.focus_set(), "break")[1])

    def _notify_edit(self) -> None:
        if not self._loading:
            self._on_change()

    def _on_mod(self, _e: tk.Event) -> None:
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            if not self._loading:
                self._schedule_hl()
                self._on_change()

    def _target_range(self) -> tuple[str, str]:
        try:
            return self.editor.index("sel.first linestart"), self.editor.index("sel.last lineend")
        except tk.TclError:
            return self.editor.index("insert linestart"), self.editor.index("insert lineend")

    # ── Gaya WYSIWYG: Bab, Sub-Bab, Sub 2, Normal, Quote, Code ───────────
    def set_block_style(self, style: str) -> None:
        if style not in self._STYLES:
            return
        start, end = self._target_range()
        for k in ("h1", "h2", "h3", "quote"):
            self.editor.tag_remove(f"st_{k}", start, f"{end}+1c")
        if style != "normal":
            self.editor.tag_add(f"st_{style}", start, f"{end}+1c")
        self._cur_style = style
        if self._theme:
            _style_toggles(self.style_btns, self._cur_style, self._theme)
        self._on_change()
        names = {"h1": "BAB", "h2": "SUB-BAB", "h3": "SUB-SUB-BAB", "normal": "TEKS NORMAL", "quote": "KUTIPAN"}
        self._on_toast(f"FORMAT // {names[style]}")
        self.editor.focus_set()

    def toggle_inline_code(self) -> None:
        try:
            s, e = self.editor.index("sel.first"), self.editor.index("sel.last")
        except tk.TclError:
            self._on_toast("BLOK TEKS DULU UNTUK FORMAT CODE")
            self.editor.focus_set()
            return
        if "st_code" in self.editor.tag_names(s):
            self.editor.tag_remove("st_code", s, e)
        else:
            self.editor.tag_add("st_code", s, e)
        self._on_change()
        self.editor.focus_set()

    def set_alignment(self, mode: str) -> None:
        if mode not in self._ALIGNS:
            return
        start, end = self._target_range()
        for k in self._ALIGNS:
            self.editor.tag_remove(f"align_{k}", start, f"{end}+1c")
        if mode != "left":
            self.editor.tag_add(f"align_{mode}", start, f"{end}+1c")
        self._cur_align = mode
        if self._theme:
            _style_toggles(self.align_btns, self._cur_align, self._theme)
        self._on_change()
        labels = {"left": "RATA KIRI", "center": "RATA TENGAH", "right": "RATA KANAN", "justify": "RATA KANAN-KIRI"}
        self._on_toast(f"ALIGN // {labels[mode]}")
        self.editor.focus_set()

    def _sync_indicators(self) -> None:
        tags = set(self.editor.tag_names("insert linestart"))
        st = next((k for k in ("h1", "h2", "h3", "quote") if f"st_{k}" in tags), "normal")
        al = next((k for k in ("center", "right", "justify") if f"align_{k}" in tags), "left")
        if st != self._cur_style:
            self._cur_style = st
            if self._theme:
                _style_toggles(self.style_btns, self._cur_style, self._theme)
        if al != self._cur_align:
            self._cur_align = al
            if self._theme:
                _style_toggles(self.align_btns, self._cur_align, self._theme)

    # ── Penomoran Multilevel (1. / 1.1. / 1.1.1.) & Bullet ala MS Word ───
    def _find_prev_num(self, line_no: int, max_indent: int | None = None) -> tuple[str, str] | None:
        for ln in range(line_no - 1, 0, -1):
            m = self._RE_NUM.match(self.editor.get(f"{ln}.0", f"{ln}.end"))
            if m and (max_indent is None or len(m.group(1)) <= max_indent):
                return m.group(1), m.group(2)
        return None

    @staticmethod
    def _bump_num(num_str: str) -> str:
        parts = num_str.split(".")
        parts[-1] = str(int(parts[-1]) + 1)
        return ".".join(parts)

    def toggle_numbered_list(self) -> None:
        ls, le = self.editor.index("insert linestart"), self.editor.index("insert lineend")
        line = self.editor.get(ls, le)
        m = self._RE_LIST.match(line)
        if m and m.group(2).endswith("."):
            self.editor.delete(ls, le)
            self.editor.insert(ls, m.group(3))
        else:
            prev = self._find_prev_num(int(ls.split(".")[0]))
            indent, nxt = (prev[0] or "    ", self._bump_num(prev[1])) if prev else ("    ", "1")
            body = m.group(3) if m else line.lstrip()
            self.editor.delete(ls, le)
            self.editor.insert(ls, f"{indent}{nxt}. {body}")
        self._schedule_hl()
        self.editor.focus_set()

    def toggle_bullet_list(self) -> None:
        ls, le = self.editor.index("insert linestart"), self.editor.index("insert lineend")
        line = self.editor.get(ls, le)
        m = self._RE_LIST.match(line)
        if m and m.group(2) in ("•", "◦"):
            self.editor.delete(ls, le)
            self.editor.insert(ls, m.group(3))
        else:
            body = m.group(3) if m else line.lstrip()
            self.editor.delete(ls, le)
            self.editor.insert(ls, f"    • {body}")
        self._schedule_hl()
        self.editor.focus_set()

    def _on_space(self, _e: tk.Event) -> str | None:
        ls = self.editor.index("insert linestart")
        before = self.editor.get(ls, "insert")
        if re.fullmatch(r"\d+(?:\.\d+)*\.", before):
            depth = before.count(".")
            indent = "    " * min(depth, 3)
            self.editor.delete(ls, "insert")
            self.editor.insert(ls, f"{indent}{before} ")
            self._schedule_hl()
            return "break"
        if before in ("-", "*"):
            self.editor.delete(ls, "insert")
            self.editor.insert(ls, "    • ")
            self._schedule_hl()
            return "break"
        return None

    def _on_enter(self, _e: tk.Event) -> str | None:
        ls = self.editor.index("insert linestart")
        before = self.editor.get(ls, "insert")
        full = self.editor.get(ls, "insert lineend")
        # Enter pada baris Bab/Sub-Bab otomatis mulai baris baru sebagai Teks Normal
        if any(f"st_{k}" in self.editor.tag_names(ls) for k in ("h1", "h2", "h3")):
            self.editor.insert("insert", "\n")
            new_ls = self.editor.index("insert linestart")
            for k in ("h1", "h2", "h3"):
                self.editor.tag_remove(f"st_{k}", new_ls, f"{new_ls} lineend+1c")
            self._sync_indicators()
            return "break"
        nm = self._RE_NUM.match(full)
        if nm:
            indent, num_s, body = nm.groups()
            if not body.strip() and before.strip() == f"{num_s}.":
                self.editor.delete(ls, "insert lineend")
                self._schedule_hl()
                return "break"
            self.editor.insert("insert", f"\n{indent}{self._bump_num(num_s)}. ")
            self.editor.see("insert")
            self._schedule_hl()
            return "break"
        bm = self._RE_BUL.match(full)
        if bm:
            indent, bullet, body = bm.groups()
            if not body.strip() and before.strip() == bullet:
                self.editor.delete(ls, "insert lineend")
                self._schedule_hl()
                return "break"
            self.editor.insert("insert", f"\n{indent}{bullet} ")
            self.editor.see("insert")
            self._schedule_hl()
            return "break"
        return None

    def _on_tab(self, _e: tk.Event) -> str:
        """Tab pada nomor -> naik jadi sub-bab (1. -> 1.1. -> 1.1.1.), pada bullet -> sub-bullet."""
        ls, le = self.editor.index("insert linestart"), self.editor.index("insert lineend")
        line = self.editor.get(ls, le)
        nm = self._RE_NUM.match(line)
        if nm:
            indent, num_s, body = nm.groups()
            ln_no = int(ls.split(".")[0])
            parent = self._find_prev_num(ln_no, max_indent=len(indent))
            base = parent[1] if parent else num_s
            new_indent = indent + "    "
            same_sub = self._find_prev_num(ln_no, max_indent=len(new_indent))
            if same_sub and len(same_sub[0]) == len(new_indent) and same_sub[1].startswith(f"{base}."):
                sub_num = self._bump_num(same_sub[1])
            else:
                sub_num = f"{base}.1"
            self.editor.delete(ls, le)
            self.editor.insert(ls, f"{new_indent}{sub_num}. {body}")
            self._schedule_hl()
            return "break"
        bm = self._RE_BUL.match(line)
        if bm:
            indent, _b, body = bm.groups()
            new_indent = indent + "    "
            self.editor.delete(ls, le)
            self.editor.insert(ls, f"{new_indent}{'◦' if len(new_indent) >= 8 else '•'} {body}")
            self._schedule_hl()
            return "break"
        self.editor.insert("insert", "    ")
        return "break"

    def _on_shift_tab(self, _e: tk.Event) -> str:
        """Shift+Tab menurunkan level sub-bab (1.1. -> 2.) atau sub-bullet."""
        ls, le = self.editor.index("insert linestart"), self.editor.index("insert lineend")
        line = self.editor.get(ls, le)
        nm = self._RE_NUM.match(line)
        if nm and len(nm.group(1)) >= 8:
            new_indent = nm.group(1)[4:]
            parent = self._find_prev_num(int(ls.split(".")[0]), max_indent=len(new_indent))
            nxt = self._bump_num(parent[1]) if parent else "1"
            self.editor.delete(ls, le)
            self.editor.insert(ls, f"{new_indent}{nxt}. {nm.group(3)}")
            self._schedule_hl()
            return "break"
        if line.startswith("        "):
            self.editor.delete(ls, f"{ls}+4c")
            if self.editor.get(ls, le).startswith("    ◦ "):
                self.editor.delete(f"{ls}+4c", f"{ls}+5c")
                self.editor.insert(f"{ls}+4c", "•")
            self._schedule_hl()
        elif line.startswith("    "):
            self.editor.delete(ls, f"{ls}+4c")
            self._schedule_hl()
        return "break"

    def _on_backspace(self, _e: tk.Event) -> str | None:
        ls = self.editor.index("insert linestart")
        if self._RE_PREFIX.fullmatch(self.editor.get(ls, "insert")):
            self.editor.delete(ls, "insert")
            self._schedule_hl()
            return "break"
        return None

    def _insert_text(self, text: str) -> None:
        self.editor.insert("insert", text)
        self.editor.focus_set()

    def _schedule_hl(self) -> None:
        if self._hl_job:
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(70, self._highlight)

    def _highlight(self) -> None:
        self._hl_job = None
        for tag in ("n_div", "n_marker", "n_hang1", "n_hang2", "n_hang3"):
            self.editor.tag_remove(tag, "1.0", "end")
        txt = self.editor.get("1.0", "end-1c")
        if not txt:
            return
        for m in self._RE_DIV.finditer(txt):
            self.editor.tag_add("n_div", f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        for m in self._RE_LIST.finditer(txt):
            ls, le = f"1.0+{m.start()}c", f"1.0+{m.end()}c"
            self.editor.tag_add("n_marker", f"1.0+{m.start(2)}c", f"1.0+{m.end(2)}c")
            sp = len(m.group(1))
            hang = "n_hang3" if sp >= 12 else ("n_hang2" if sp >= 8 else "n_hang1")
            self.editor.tag_add(hang, ls, le)

    # ── Persistensi Bersih (Tanpa # Markdown) ────────────────────────────
    def get_meta(self) -> dict:
        styles: dict[str, str] = {}
        aligns: dict[str, str] = {}
        total = int(self.editor.index("end-1c").split(".")[0])
        for ln in range(1, total + 1):
            tags = set(self.editor.tag_names(f"{ln}.0"))
            for k in ("h1", "h2", "h3", "quote"):
                if f"st_{k}" in tags:
                    styles[str(ln)] = k
                    break
            for k in ("center", "right", "justify"):
                if f"align_{k}" in tags:
                    aligns[str(ln)] = k[0]
                    break
        code_spans: list[list[str]] = []
        ranges = self.editor.tag_ranges("st_code")
        for i in range(0, len(ranges), 2):
            code_spans.append([str(ranges[i]), str(ranges[i + 1])])
        return {"t": self.title_var.get().strip(), "s": styles, "a": aligns, "c": code_spans}

    def set_meta(self, meta: dict) -> None:
        self._loading = True
        if meta.get("t"):
            self.title_var.set(str(meta["t"]))
        for k in ("h1", "h2", "h3", "quote", "code"):
            self.editor.tag_remove(f"st_{k}", "1.0", "end")
        for k in self._ALIGNS:
            self.editor.tag_remove(f"align_{k}", "1.0", "end")
        for ln_s, st in (meta.get("s") or {}).items():
            if str(ln_s).isdigit() and st in ("h1", "h2", "h3", "quote"):
                self.editor.tag_add(f"st_{st}", f"{ln_s}.0", f"{ln_s}.end+1c")
        amap = {"c": "center", "r": "right", "j": "justify", "center": "center", "right": "right", "justify": "justify"}
        for ln_s, code in (meta.get("a") or {}).items():
            mode = amap.get(str(code))
            if str(ln_s).isdigit() and mode:
                self.editor.tag_add(f"align_{mode}", f"{ln_s}.0", f"{ln_s}.end+1c")
        for pair in meta.get("c") or []:
            if isinstance(pair, list) and len(pair) == 2:
                self.editor.tag_add("st_code", pair[0], pair[1])
        self._loading = False
        self._sync_indicators()

    def load_text(self, text: str) -> None:
        self._loading = True
        # Konversi otomatis bila membuka file .md lama yang masih memakai # / ## / ###
        title, out_lines, legacy_styles = "", [], {}
        raw_lines = text.splitlines()
        start_idx = 0
        if raw_lines and raw_lines[0].startswith("# "):
            title = raw_lines[0][2:].strip()
            start_idx = 2 if (len(raw_lines) > 1 and not raw_lines[1].strip()) else 1
        for raw in raw_lines[start_idx:]:
            ln_no = len(out_lines) + 1
            if raw.startswith("### "):
                out_lines.append(raw[4:])
                legacy_styles[str(ln_no)] = "h3"
            elif raw.startswith("## "):
                out_lines.append(raw[3:])
                legacy_styles[str(ln_no)] = "h2"
            elif raw.startswith("# "):
                out_lines.append(raw[2:])
                legacy_styles[str(ln_no)] = "h1"
            elif raw.startswith("> "):
                out_lines.append(raw[2:])
                legacy_styles[str(ln_no)] = "quote"
            else:
                out_lines.append(raw)
        self.title_var.set(title)
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", "\n".join(out_lines))
        for k in ("h1", "h2", "h3", "quote", "code"):
            self.editor.tag_remove(f"st_{k}", "1.0", "end")
        for k in self._ALIGNS:
            self.editor.tag_remove(f"align_{k}", "1.0", "end")
        for ln_s, st in legacy_styles.items():
            self.editor.tag_add(f"st_{st}", f"{ln_s}.0", f"{ln_s}.end+1c")
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self._loading = False
        self._highlight()
        self._sync_indicators()

    def dump_text(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.fmt_bar.configure(bg=t.surface_alt)
        self.fmt_sep.configure(bg=t.border)
        self.align_lbl.configure(bg=t.surface_alt, fg=t.muted)
        self.div1.configure(bg=t.border)
        self.div2.configure(bg=t.border)
        self.title_box.configure(bg=t.surface)
        self.title_entry.configure(
            bg=t.surface, fg=t.accent, insertbackground=t.accent, font=("Segoe UI", font_size + 6, "bold")
        )
        self.title_hint.configure(bg=t.surface, fg=t.muted)
        self.body_wrap.configure(bg=t.surface)
        self.editor.configure(
            bg=t.surface, fg=t.ink, insertbackground=t.accent,
            selectbackground=t.select_bg, selectforeground=t.select_fg,
            font=("Segoe UI", font_size),
        )
        self.scroll.apply_style(track=t.surface, thumb=t.border)
        for b in self.tool_btns:
            b.apply_style(
                bg=t.surface, hover_bg=t.accent_dim, fg=t.ink, border=t.border, accent=t.accent, accent_fg=t.accent_fg
            )
        _style_toggles(self.style_btns, self._cur_style, t)
        _style_toggles(self.align_btns, self._cur_align, t)

        # Tag WYSIWYG murni (Bab, Sub-Bab, Sub 2, Quote, Code, Hanging Indent, Align)
        self.editor.tag_configure("st_h1", foreground=t.accent, font=("Segoe UI", font_size + 5, "bold"), spacing1=10, spacing3=4)
        self.editor.tag_configure("st_h2", foreground=t.string_fg, font=("Segoe UI", font_size + 2, "bold"), lmargin1=8, lmargin2=8, spacing1=8, spacing3=3)
        self.editor.tag_configure("st_h3", foreground=t.ink, font=("Segoe UI", font_size + 1, "bold"), lmargin1=18, lmargin2=18, spacing1=5, spacing3=2)
        self.editor.tag_configure("st_quote", foreground=t.string_fg, lmargin1=24, lmargin2=24)
        self.editor.tag_configure("st_code", foreground=t.accent, background=t.surface_alt, font=("Cascadia Mono", max(9, font_size - 1)))
        self.editor.tag_configure("n_div", foreground=t.muted)
        self.editor.tag_configure("n_marker", foreground=t.accent, font=("Cascadia Mono", font_size, "bold"))
        self.editor.tag_configure("n_hang1", lmargin1=6, lmargin2=34)
        self.editor.tag_configure("n_hang2", lmargin1=14, lmargin2=58)
        self.editor.tag_configure("n_hang3", lmargin1=22, lmargin2=82)
        self.editor.tag_configure("align_left", justify="left")
        self.editor.tag_configure("align_center", justify="center")
        self.editor.tag_configure("align_right", justify="right")
        self.editor.tag_configure("align_justify", justify="left", lmargin1=28, lmargin2=28, rmargin=28)
        self.editor.tag_configure("match", background=t.match_bg, foreground=t.accent_fg)

    def get_telemetry(self) -> tuple[str, str]:
        txt = self.editor.get("1.0", "end-1c")
        ln, col = self.editor.index("insert").split(".")
        return (f"LN {int(ln):02d} : COL {int(col)+1:02d}   |   {len(txt.split())} WORDS   |   {len(txt)} CHARS", self._cur_style.upper())

    def focus_main(self) -> None:
        (self.title_entry if not self.title_var.get() else self.editor).focus_set()

    def search(self, query: str) -> int:
        return _text_search(self.editor, query)

    def replace_all(self, query: str, rep: str) -> int:
        n = _text_replace_all(self.editor, query, rep)
        if n:
            self._highlight()
        return n


# ═══════════════════════════════════════════════════════════════════════════
# 02 // LIST VIEW — Checklist Interaktif (Referensi: TickTick / Sci-Fi Queue)
# ═══════════════════════════════════════════════════════════════════════════
class ListView(BaseView):
    _PRIOS = ("MED", "HIGH", "LOW")

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, on_change, on_toast)
        self.items: list[dict[str, object]] = []
        self.filter_mode = "ALL"
        self.query = ""
        self.prio_idx = 0
        self._task_labels: list[tk.Label] = []

        self.top_bar = tk.Frame(self, padx=18, pady=12)
        self.top_bar.pack(fill="x")
        self.prog_lbl = tk.Label(self.top_bar, text="DIRECTIVES // 0/0", font=("Cascadia Mono", 9, "bold"))
        self.prog_lbl.pack(side="left")
        self.prog_cells = tk.Label(self.top_bar, text="[□□□□□□□□□□]  0%", font=("Cascadia Mono", 9, "bold"))
        self.prog_cells.pack(side="left", padx=(14, 0))
        self.btn_clear = HudButton(self.top_bar, "CLEAR DONE", self._clear_done, padx=8, pady=2)
        self.btn_clear.pack(side="right")

        self.filter_btns: dict[str, HudButton] = {}
        for f in ("DONE", "ACTIVE", "ALL"):
            b = HudButton(self.top_bar, f, lambda m=f: self._set_filter(m), padx=8, pady=2)
            b.pack(side="right", padx=(0, 5))
            self.filter_btns[f] = b

        self.div1 = tk.Frame(self, height=1)
        self.div1.pack(fill="x")

        self.add_bar = tk.Frame(self, padx=18, pady=10)
        self.add_bar.pack(fill="x")
        self.new_var = tk.StringVar()
        self.new_entry = tk.Entry(self.add_bar, textvariable=self.new_var, bd=0, highlightthickness=1)
        self.new_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self.new_entry.bind("<Return>", lambda _e: self._add_item())
        self.btn_prio = HudButton(self.add_bar, "PRIO: MED", self._cycle_prio, padx=9, pady=5)
        self.btn_prio.pack(side="left", padx=(0, 6))
        self.btn_add = HudButton(self.add_bar, "+ ADD TASK", self._add_item, padx=11, pady=5, primary=True)
        self.btn_add.pack(side="left")

        self.div2 = tk.Frame(self, height=1)
        self.div2.pack(fill="x")

        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=14, pady=8)
        self.scroll.canvas.bind("<Configure>", self._sync_wrap, add="+")

    def _sync_wrap(self, e: tk.Event | None = None) -> None:
        wrap = max(160, (e.width if e else self.scroll.canvas.winfo_width()) - 210)
        for lbl in self._task_labels:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap)

    def _cycle_prio(self) -> None:
        self.prio_idx = (self.prio_idx + 1) % len(self._PRIOS)
        self.btn_prio.configure(text=f"PRIO: {self._PRIOS[self.prio_idx]}")

    def _set_filter(self, mode: str) -> None:
        self.filter_mode = mode
        if self._theme:
            _style_toggles(self.filter_btns, self.filter_mode, self._theme)
        self._render()

    def _add_item(self) -> None:
        text = self.new_var.get().strip()
        if not text:
            return
        self.items.append({"done": False, "prio": self._PRIOS[self.prio_idx], "text": text})
        self.new_var.set("")
        self._render()
        self._on_change()
        self._on_toast("TASK ADDED")

    def _toggle(self, idx: int) -> None:
        self.items[idx]["done"] = not self.items[idx]["done"]
        self._render()
        self._on_change()

    def _move_up(self, idx: int) -> None:
        if idx > 0:
            self.items[idx - 1], self.items[idx] = self.items[idx], self.items[idx - 1]
            self._render()
            self._on_change()

    def _delete(self, idx: int) -> None:
        self.items.pop(idx)
        self._render()
        self._on_change()

    def _clear_done(self) -> None:
        before = len(self.items)
        self.items = [it for it in self.items if not it["done"]]
        if before != len(self.items):
            self._render()
            self._on_change()
            self._on_toast(f"CLEARED {before - len(self.items)} DONE")

    def _render(self) -> None:
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        self._task_labels.clear()
        t = self._theme
        if not t:
            return

        total = len(self.items)
        done = sum(1 for it in self.items if it["done"])
        pct = int((done / total) * 100) if total else 0
        filled = round(pct / 10)
        self.prog_lbl.configure(text=f"DIRECTIVES // {done}/{total}")
        self.prog_cells.configure(text=f"[{'■' * filled}{'□' * (10 - filled)}]  {pct}%")

        visible = [
            (i, it) for i, it in enumerate(self.items)
            if (self.filter_mode == "ALL" or (self.filter_mode == "DONE" and it["done"]) or (self.filter_mode == "ACTIVE" and not it["done"]))
            and (not self.query or self.query in str(it["text"]).lower())
        ]
        if not visible:
            msg = "Belum ada tugas. Ketik di kolom atas lalu tekan Enter." if not total else "Tidak ada tugas pada filter ini."
            tk.Label(self.scroll.inner, text=msg, font=("Cascadia Mono", 9), bg=t.surface, fg=t.muted, pady=28).pack(fill="x")
            return

        wrap = max(160, self.scroll.canvas.winfo_width() - 210)
        for idx, it in visible:
            is_done = bool(it["done"])
            prio = str(it["prio"])
            pcol = t.danger if prio == "HIGH" else (t.warn if prio == "MED" else t.muted)
            row = tk.Frame(self.scroll.inner, bg=t.surface_alt, padx=12, pady=8, highlightthickness=1, highlightbackground=t.border)
            row.pack(fill="x", padx=4, pady=4)

            chk = tk.Label(row, text="[■]" if is_done else "[ ]", font=("Cascadia Mono", 10, "bold"), bg=t.surface_alt, fg=t.ok if is_done else t.accent, cursor="hand2", padx=4)
            chk.pack(side="left")
            chk.bind("<Button-1>", lambda _e, i=idx: self._toggle(i))

            tk.Label(row, text=prio, font=("Cascadia Mono", 8, "bold"), bg=t.surface, fg=pcol, padx=6, pady=1, highlightthickness=1, highlightbackground=pcol).pack(side="left", padx=(6, 10))

            del_b = tk.Label(row, text="✕", font=("Cascadia Mono", 9, "bold"), bg=t.surface_alt, fg=t.muted, padx=6, cursor="hand2")
            del_b.pack(side="right")
            del_b.bind("<Button-1>", lambda _e, i=idx: self._delete(i))

            up_b = tk.Label(row, text="↑", font=("Cascadia Mono", 9, "bold"), bg=t.surface_alt, fg=t.muted, padx=5, cursor="hand2")
            up_b.pack(side="right")
            up_b.bind("<Button-1>", lambda _e, i=idx: self._move_up(i))

            fspec = ("Segoe UI", self._font_size, "overstrike") if is_done else ("Segoe UI", self._font_size)
            lbl = tk.Label(row, text=str(it["text"]), font=fspec, bg=t.surface_alt, fg=t.muted if is_done else t.ink, anchor="w", justify="left", wraplength=wrap, cursor="hand2")
            lbl.pack(side="left", fill="x", expand=True)
            lbl.bind("<Button-1>", lambda _e, i=idx: self._toggle(i))
            self._task_labels.append(lbl)

    def load_text(self, text: str) -> None:
        self.items.clear()
        for raw in text.splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            m = _RE_LIST_ITEM.match(s)
            if m and m.group(3).strip():
                self.items.append({"done": m.group(1).lower() == "x", "prio": m.group(2) or "MED", "text": m.group(3).strip()})
            elif not m:
                self.items.append({"done": False, "prio": "MED", "text": _RE_BULLET_STRIP.sub("", s)})
        self._render()

    def dump_text(self) -> str:
        return "\n".join(f"- [{'x' if it['done'] else ' '}] [{it['prio']}] {it['text']}" for it in self.items)

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.top_bar.configure(bg=t.surface_alt)
        self.add_bar.configure(bg=t.surface)
        self.div1.configure(bg=t.border)
        self.div2.configure(bg=t.border)
        self.prog_lbl.configure(bg=t.surface_alt, fg=t.ink)
        self.prog_cells.configure(bg=t.surface_alt, fg=t.accent)
        self.new_entry.configure(
            bg=t.surface_alt, fg=t.ink, insertbackground=t.accent,
            highlightbackground=t.border, highlightcolor=t.accent, font=("Segoe UI", font_size),
        )
        kw = dict(bg=t.surface_alt, hover_bg=t.accent_dim, fg=t.ink, border=t.border, accent=t.accent, accent_fg=t.accent_fg)
        self.btn_prio.apply_style(**kw)
        self.btn_add.apply_style(**kw)
        self.btn_clear.apply_style(bg=t.surface, hover_bg=t.accent_dim, fg=t.danger, border=t.border, accent=t.danger, accent_fg=t.accent_fg)
        _style_toggles(self.filter_btns, self.filter_mode, t)
        self.scroll.apply_style(bg=t.surface, thumb=t.border)
        self._render()

    def get_telemetry(self) -> tuple[str, str]:
        total = len(self.items)
        done = sum(1 for it in self.items if it["done"])
        return (f"LIST QUEUE   |   {total} ITEMS   |   {total - done} REMAINING", f"TASKS {done}/{total}")

    def focus_main(self) -> None:
        self.new_entry.focus_set()

    def search(self, query: str) -> int:
        self.query = query.strip().lower()
        self._render()
        return sum(1 for it in self.items if self.query in str(it["text"]).lower()) if self.query else 0


# ═══════════════════════════════════════════════════════════════════════════
# 03 // BOARD VIEW — Kanban 3 Kolom (Referensi: Notion / Obsidian Kanban)
# ═══════════════════════════════════════════════════════════════════════════
class BoardView(BaseView):
    _COLS: tuple[tuple[str, str], ...] = (
        ("BACKLOG", "01 // BACKLOG"),
        ("ACTIVE", "02 // ACTIVE"),
        ("DEPLOYED", "03 // DEPLOYED"),
    )

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, on_change, on_toast)
        self.columns: dict[str, list[str]] = {k: [] for k, _ in self._COLS}
        self.query = ""

        self.grid_frame = tk.Frame(self, padx=12, pady=12)
        self.grid_frame.pack(fill="both", expand=True)

        self._col_ui: dict[str, dict[str, object]] = {}
        for idx, (key, title) in enumerate(self._COLS):
            self.grid_frame.columnconfigure(idx, weight=1, uniform="kanban")
            self.grid_frame.rowconfigure(0, weight=1)

            panel = tk.Frame(self.grid_frame, highlightthickness=1)
            panel.grid(row=0, column=idx, sticky="nsew", padx=6)
            scan = tk.Frame(panel, height=3)
            scan.pack(fill="x")
            hdr = tk.Frame(panel, padx=10, pady=8)
            hdr.pack(fill="x")
            t_lbl = tk.Label(hdr, text=title, font=("Cascadia Mono", 9, "bold"))
            t_lbl.pack(side="left")
            c_lbl = tk.Label(hdr, text="0", font=("Cascadia Mono", 8, "bold"), padx=6, pady=1)
            c_lbl.pack(side="right")
            div = tk.Frame(panel, height=1)
            div.pack(fill="x")

            sf = ScrollFrame(panel)
            sf.pack(fill="both", expand=True, padx=6, pady=6)
            sf.canvas.bind("<Configure>", lambda e, k=key: self._sync_col_wrap(k, e.width), add="+")

            add_row = tk.Frame(panel, padx=8, pady=8)
            add_row.pack(fill="x")
            var = tk.StringVar()
            ent = tk.Entry(add_row, textvariable=var, font=("Segoe UI", 9), bd=0, highlightthickness=1)
            ent.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 5))
            ent.bind("<Return>", lambda _e, k=key: self._add_card(k))
            btn = HudButton(add_row, "+", lambda k=key: self._add_card(k), padx=8, pady=3)
            btn.pack(side="right")

            self._col_ui[key] = {
                "panel": panel, "scan": scan, "hdr": hdr, "title": t_lbl,
                "count": c_lbl, "div": div, "scroll": sf, "add_row": add_row,
                "var": var, "entry": ent, "btn": btn, "labels": [],
            }

    def _sync_col_wrap(self, col_key: str, width: int) -> None:
        wrap = max(110, width - 34)
        for lbl in self._col_ui[col_key]["labels"]:  # type: ignore[union-attr]
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap)

    def _add_card(self, col_key: str) -> None:
        var: tk.StringVar = self._col_ui[col_key]["var"]  # type: ignore[assignment]
        text = var.get().strip()
        if not text:
            return
        self.columns[col_key].append(text)
        var.set("")
        self._render()
        self._on_change()
        self._on_toast(f"CARD -> {col_key}")

    def _move_card(self, col_key: str, idx: int, delta: int) -> None:
        keys = [k for k, _ in self._COLS]
        target = keys.index(col_key) + delta
        if 0 <= target < len(keys):
            self.columns[keys[target]].append(self.columns[col_key].pop(idx))
            self._render()
            self._on_change()

    def _delete_card(self, col_key: str, idx: int) -> None:
        self.columns[col_key].pop(idx)
        self._render()
        self._on_change()

    def _render(self) -> None:
        t = self._theme
        if not t:
            return
        keys = [k for k, _ in self._COLS]
        for col_idx, col_key in enumerate(keys):
            ui = self._col_ui[col_key]
            sf: ScrollFrame = ui["scroll"]  # type: ignore[assignment]
            for w in sf.inner.winfo_children():
                w.destroy()
            ui["labels"].clear()  # type: ignore[union-attr]

            cards = self.columns[col_key]
            ui["count"].configure(text=str(len(cards)))  # type: ignore[union-attr]
            shown = [(i, c) for i, c in enumerate(cards) if not self.query or self.query in c.lower()]
            if not shown:
                tk.Label(sf.inner, text="— kosong —", font=("Cascadia Mono", 8), bg=t.surface, fg=t.muted, pady=18).pack(fill="x")
                continue

            wrap = max(110, sf.canvas.winfo_width() - 34)
            for idx, text in shown:
                card = tk.Frame(sf.inner, bg=t.surface_alt, padx=10, pady=8, highlightthickness=1, highlightbackground=t.border)
                card.pack(fill="x", padx=2, pady=4)
                c_lbl = tk.Label(card, text=text, font=("Segoe UI", max(9, self._font_size - 1)), bg=t.surface_alt, fg=t.ink, anchor="w", justify="left", wraplength=wrap)
                c_lbl.pack(fill="x")
                ui["labels"].append(c_lbl)  # type: ignore[union-attr]

                ctrl = tk.Frame(card, bg=t.surface_alt)
                ctrl.pack(fill="x", pady=(6, 0))
                if col_idx > 0:
                    bl = tk.Label(ctrl, text="< MOVE", font=("Cascadia Mono", 7, "bold"), bg=t.surface, fg=t.muted, padx=5, pady=1, cursor="hand2")
                    bl.pack(side="left", padx=(0, 4))
                    bl.bind("<Button-1>", lambda _e, k=col_key, i=idx: self._move_card(k, i, -1))
                if col_idx < len(keys) - 1:
                    br = tk.Label(ctrl, text="MOVE >", font=("Cascadia Mono", 7, "bold"), bg=t.surface, fg=t.accent, padx=5, pady=1, cursor="hand2")
                    br.pack(side="left")
                    br.bind("<Button-1>", lambda _e, k=col_key, i=idx: self._move_card(k, i, 1))
                bx = tk.Label(ctrl, text="✕", font=("Cascadia Mono", 8, "bold"), bg=t.surface_alt, fg=t.muted, padx=4, cursor="hand2")
                bx.pack(side="right")
                bx.bind("<Button-1>", lambda _e, k=col_key, i=idx: self._delete_card(k, i))

    def load_text(self, text: str) -> None:
        self.columns = {k: [] for k, _ in self._COLS}
        cur = "BACKLOG"
        for raw in text.splitlines():
            s = raw.strip()
            if not s:
                continue
            m = _RE_BOARD_HDR.match(s)
            if m:
                cur = m.group(1).upper()
            elif not s.startswith("#"):
                clean = _RE_BOARD_STRIP.sub("", s).strip()
                if clean:
                    self.columns[cur].append(clean)
        self._render()

    def dump_text(self) -> str:
        if not any(self.columns.values()):
            return ""
        return "\n\n".join("\n".join([f"## {k}"] + [f"- {c}" for c in self.columns[k]]) for k, _ in self._COLS)

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.grid_frame.configure(bg=t.surface)
        scan_colors = {"BACKLOG": t.muted, "ACTIVE": t.accent, "DEPLOYED": t.ok}
        for key, ui in self._col_ui.items():
            ui["panel"].configure(bg=t.surface, highlightbackground=t.border, highlightcolor=t.border)  # type: ignore[union-attr]
            ui["scan"].configure(bg=scan_colors[key])  # type: ignore[union-attr]
            ui["hdr"].configure(bg=t.surface_alt)  # type: ignore[union-attr]
            ui["title"].configure(bg=t.surface_alt, fg=t.ink)  # type: ignore[union-attr]
            ui["count"].configure(bg=t.surface, fg=scan_colors[key])  # type: ignore[union-attr]
            ui["div"].configure(bg=t.border)  # type: ignore[union-attr]
            ui["scroll"].apply_style(bg=t.surface, thumb=t.border)  # type: ignore[union-attr]
            ui["add_row"].configure(bg=t.surface_alt)  # type: ignore[union-attr]
            ui["entry"].configure(bg=t.surface, fg=t.ink, insertbackground=t.accent, highlightbackground=t.border, highlightcolor=t.accent)  # type: ignore[union-attr]
            ui["btn"].apply_style(bg=t.surface, hover_bg=t.accent_dim, fg=t.accent, border=t.border, accent=t.accent, accent_fg=t.accent_fg)  # type: ignore[union-attr]
        self._render()

    def get_telemetry(self) -> tuple[str, str]:
        b, a, d = len(self.columns["BACKLOG"]), len(self.columns["ACTIVE"]), len(self.columns["DEPLOYED"])
        return (f"KANBAN   |   BACKLOG {b}   |   ACTIVE {a}   |   DEPLOYED {d}", f"CARDS {b + a + d}")

    def focus_main(self) -> None:
        self._col_ui["BACKLOG"]["entry"].focus_set()  # type: ignore[union-attr]

    def search(self, query: str) -> int:
        self.query = query.strip().lower()
        self._render()
        return sum(1 for cs in self.columns.values() for c in cs if self.query in c.lower()) if self.query else 0


# ═══════════════════════════════════════════════════════════════════════════
# 04 // LOG VIEW — Timeline Jurnal Kronologis (Referensi: Logseq / HUD Feed)
# ═══════════════════════════════════════════════════════════════════════════
class LogView(BaseView):
    _TAGS = ("INFO", "WORK", "IDEA", "WARN")

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, on_change, on_toast)
        self.entries: list[dict[str, str]] = []
        self.active_tag = "INFO"
        self.query = ""
        self._body_labels: list[tk.Label] = []

        self.composer = tk.Frame(self, padx=18, pady=12)
        self.composer.pack(fill="x")
        self.comp_top = tk.Frame(self.composer)
        self.comp_top.pack(fill="x", pady=(0, 8))
        self.stamp_lbl = tk.Label(self.comp_top, text="NEW LOG // STAMP", font=("Cascadia Mono", 8, "bold"))
        self.stamp_lbl.pack(side="left", padx=(0, 10))

        self.tag_btns: dict[str, HudButton] = {}
        for tg in self._TAGS:
            b = HudButton(self.comp_top, tg, lambda x=tg: self._select_tag(x), padx=8, pady=2)
            b.pack(side="left", padx=(0, 5))
            self.tag_btns[tg] = b

        self.btn_log = HudButton(self.comp_top, "+ RECORD (Ctrl+Enter)", self._add_entry, padx=10, pady=2, primary=True)
        self.btn_log.pack(side="right")

        self.input_box = tk.Text(self.composer, height=3, wrap="word", bd=0, highlightthickness=1, padx=10, pady=8, insertwidth=2)
        self.input_box.pack(fill="x")
        self.input_box.bind("<Control-Return>", lambda _e: (self._add_entry(), "break")[1])

        self.div = tk.Frame(self, height=1)
        self.div.pack(fill="x")

        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=14, pady=8)
        self.scroll.canvas.bind("<Configure>", self._sync_wrap, add="+")

    def _sync_wrap(self, e: tk.Event | None = None) -> None:
        wrap = max(180, (e.width if e else self.scroll.canvas.winfo_width()) - 90)
        for lbl in self._body_labels:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap)

    def _select_tag(self, tag: str) -> None:
        self.active_tag = tag
        self._style_tags()

    def _add_entry(self) -> None:
        body = self.input_box.get("1.0", "end-1c").strip()
        if not body:
            return
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.entries.insert(0, {"stamp": stamp, "tag": self.active_tag, "body": body})
        self.input_box.delete("1.0", "end")
        self._render()
        self._on_change()
        self._on_toast(f"LOGGED // {stamp}")

    def _delete_entry(self, idx: int) -> None:
        self.entries.pop(idx)
        self._render()
        self._on_change()

    def _tag_color(self, tag: str, t: Theme) -> str:
        return {"INFO": t.accent, "WORK": t.ok, "IDEA": t.string_fg, "WARN": t.warn}.get(tag, t.accent)

    def _render(self) -> None:
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        self._body_labels.clear()
        t = self._theme
        if not t:
            return

        shown = [(i, e) for i, e in enumerate(self.entries) if not self.query or self.query in e["body"].lower() or self.query in e["tag"].lower()]
        if not shown:
            tk.Label(self.scroll.inner, text="Timeline kosong. Tulis catatan di atas lalu tekan Ctrl+Enter.", font=("Cascadia Mono", 9), bg=t.surface, fg=t.muted, pady=28).pack(fill="x")
            return

        wrap = max(180, self.scroll.canvas.winfo_width() - 90)
        for idx, entry in shown:
            col = self._tag_color(entry["tag"], t)
            row = tk.Frame(self.scroll.inner, bg=t.surface)
            row.pack(fill="x", padx=6, pady=4)

            rail = tk.Frame(row, bg=t.surface, width=26)
            rail.pack(side="left", fill="y", padx=(0, 8))
            tk.Label(rail, text="◈", font=("Segoe UI", 11, "bold"), bg=t.surface, fg=col).pack(pady=(6, 0))
            tk.Frame(rail, width=2, bg=t.border).pack(fill="y", expand=True, pady=(2, 0))

            card = tk.Frame(row, bg=t.surface_alt, padx=12, pady=9, highlightthickness=1, highlightbackground=t.border)
            card.pack(side="left", fill="both", expand=True)

            hdr = tk.Frame(card, bg=t.surface_alt)
            hdr.pack(fill="x", pady=(0, 5))
            tk.Label(hdr, text=entry["stamp"].replace(" ", " // "), font=("Cascadia Mono", 8, "bold"), bg=t.surface_alt, fg=t.accent).pack(side="left")
            tk.Label(hdr, text=f" {entry['tag']} ", font=("Cascadia Mono", 7, "bold"), bg=t.surface, fg=col, highlightthickness=1, highlightbackground=col).pack(side="left", padx=(10, 0))
            del_b = tk.Label(hdr, text="✕", font=("Cascadia Mono", 8, "bold"), bg=t.surface_alt, fg=t.muted, padx=5, cursor="hand2")
            del_b.pack(side="right")
            del_b.bind("<Button-1>", lambda _e, i=idx: self._delete_entry(i))

            b_lbl = tk.Label(card, text=entry["body"], font=("Segoe UI", self._font_size), bg=t.surface_alt, fg=t.ink, anchor="w", justify="left", wraplength=wrap)
            b_lbl.pack(fill="x")
            self._body_labels.append(b_lbl)

    def _style_tags(self) -> None:
        t = self._theme
        if not t:
            return
        for tg, b in self.tag_btns.items():
            active = tg == self.active_tag
            col = self._tag_color(tg, t)
            b.apply_style(
                bg=t.accent_dim if active else t.surface, hover_bg=t.accent_dim,
                fg=col if active else t.muted, border=col if active else t.border,
                accent=col, accent_fg=t.accent_fg,
            )

    def load_text(self, text: str) -> None:
        self.entries.clear()
        for raw in text.splitlines():
            s = raw.strip()
            if not s:
                continue
            m = _RE_LOG_LINE.match(s)
            if m:
                self.entries.append({"stamp": m.group(1), "tag": m.group(2) or "INFO", "body": m.group(3).strip()})
            elif self.entries:
                self.entries[-1]["body"] += "\n" + s
            else:
                self.entries.append({"stamp": datetime.now().strftime("%Y-%m-%d %H:%M"), "tag": "INFO", "body": s})
        self._render()

    def dump_text(self) -> str:
        return "\n".join(f"[{e['stamp']}] [{e['tag']}] {e['body'].replace(chr(10), ' | ')}" for e in self.entries)

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.composer.configure(bg=t.surface_alt)
        self.comp_top.configure(bg=t.surface_alt)
        self.stamp_lbl.configure(bg=t.surface_alt, fg=t.muted)
        self.div.configure(bg=t.border)
        self.input_box.configure(
            bg=t.surface, fg=t.ink, insertbackground=t.accent,
            highlightbackground=t.border, highlightcolor=t.accent, font=("Cascadia Mono", max(9, font_size - 1)),
        )
        self.btn_log.apply_style(bg=t.surface, hover_bg=t.accent_dim, fg=t.ink, border=t.border, accent=t.accent, accent_fg=t.accent_fg)
        self._style_tags()
        self.scroll.apply_style(bg=t.surface, thumb=t.border)
        self._render()

    def get_telemetry(self) -> tuple[str, str]:
        return (f"MISSION LOG   |   {len(self.entries)} TIMELINE NODES   |   CTRL+ENTER TO RECORD", f"ENTRIES {len(self.entries)}")

    def focus_main(self) -> None:
        self.input_box.focus_set()

    def search(self, query: str) -> int:
        self.query = query.strip().lower()
        self._render()
        return sum(1 for e in self.entries if self.query in e["body"].lower() or self.query in e["tag"].lower()) if self.query else 0


# ═══════════════════════════════════════════════════════════════════════════
# 05 // CODE VIEW — Konsol Teknis & Raw Source (Referensi: VS Code / HUD)
# ═══════════════════════════════════════════════════════════════════════════
class CodeView(BaseView):
    _LANGS = ("PYTHON", "JS/TS", "JSON", "SQL", "SHELL", "RAW")
    _RE_COMMENT = re.compile(r"(?:#|//|--).*$", re.M)
    _RE_STRING = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
    _RE_NUM = re.compile(r"\b\d+(?:\.\d+)?\b")
    _RE_KW = re.compile(
        r"\b(?:def|class|return|import|from|if|elif|else|for|while|try|except|with|as|"
        r"async|await|const|let|var|function|SELECT|FROM|WHERE|INSERT|UPDATE|DELETE|"
        r"true|false|null|None|True|False)\b"
    )

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, on_change, on_toast)
        self._lang_idx = 0
        self._wrap = False
        self._hl_job: str | None = None
        self._loading = False

        self.top_bar = tk.Frame(self, padx=14, pady=7)
        self.top_bar.pack(fill="x")
        self.btn_lang = HudButton(self.top_bar, "LANG: PYTHON", self._cycle_lang, padx=9, pady=2)
        self.btn_wrap = HudButton(self.top_bar, "WRAP: OFF", self._toggle_wrap, padx=8, pady=2)
        self.btn_ind = HudButton(self.top_bar, "INDENT >", lambda: self._indent(True), padx=8, pady=2)
        self.btn_ded = HudButton(self.top_bar, "< DEDENT", lambda: self._indent(False), padx=8, pady=2)
        self.btn_copy = HudButton(self.top_bar, "COPY ALL", self._copy_all, padx=9, pady=2)
        for b in (self.btn_lang, self.btn_wrap, self.btn_ind, self.btn_ded):
            b.pack(side="left", padx=(0, 5))
        self.btn_copy.pack(side="right")

        self.div = tk.Frame(self, height=1)
        self.div.pack(fill="x")

        self.body = tk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.gutter = tk.Canvas(self.body, width=46, bd=0, highlightthickness=0)
        self.gutter_div = tk.Frame(self.body, width=1)
        self.editor = tk.Text(
            self.body, undo=True, autoseparators=True, maxundo=128, wrap="none",
            bd=0, highlightthickness=0, padx=16, pady=12, spacing1=2, spacing2=2, spacing3=3, insertwidth=2,
        )
        self.scroll = SlimScrollbar(self.body, self._on_scroll)
        self.editor.configure(yscrollcommand=self._on_yview)
        self.gutter.pack(side="left", fill="y")
        self.gutter_div.pack(side="left", fill="y")
        self.scroll.pack(side="right", fill="y", padx=(0, 4), pady=6)
        self.editor.pack(side="left", fill="both", expand=True)

        self.editor.bind("<<Modified>>", self._on_mod)
        self.editor.bind("<KeyRelease>", lambda _e: self._draw_lines())
        self.editor.bind("<ButtonRelease-1>", lambda _e: self._draw_lines())
        self.editor.bind("<Configure>", lambda _e: self._draw_lines())
        self.editor.bind("<Return>", self._smart_enter)
        self.editor.bind("<Tab>", lambda _e: (self.editor.insert("insert", "    "), "break")[1])

    def _cycle_lang(self) -> None:
        self._lang_idx = (self._lang_idx + 1) % len(self._LANGS)
        self.btn_lang.configure(text=f"LANG: {self._LANGS[self._lang_idx]}")

    def _toggle_wrap(self) -> None:
        self._wrap = not self._wrap
        self.editor.configure(wrap="word" if self._wrap else "none")
        self.btn_wrap.configure(text="WRAP: ON" if self._wrap else "WRAP: OFF")
        self._draw_lines()

    def _indent(self, add: bool) -> None:
        start = self.editor.index("insert linestart")
        if add:
            self.editor.insert(start, "    ")
        elif self.editor.get(start, f"{start}+4c") == "    ":
            self.editor.delete(start, f"{start}+4c")
        self.editor.focus_set()

    def _copy_all(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.dump_text())
        self._on_toast("COPIED TO CLIPBOARD")

    def _smart_enter(self, _e: tk.Event) -> str:
        line = self.editor.get("insert linestart", "insert")
        indent = line[: len(line) - len(line.lstrip(" "))]
        extra = "    " if line.rstrip().endswith((":", "{", "[")) else ""
        self.editor.insert("insert", f"\n{indent}{extra}")
        self.editor.see("insert")
        self._draw_lines()
        return "break"

    def _on_yview(self, lo: str, hi: str) -> None:
        self.scroll.set(lo, hi)
        self._draw_lines()

    def _on_scroll(self, *args: object) -> None:
        self.editor.yview(*args)
        self._draw_lines()

    def _on_mod(self, _e: tk.Event) -> None:
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            if not self._loading:
                self._schedule_hl()
                self._on_change()

    def _schedule_hl(self) -> None:
        if self._hl_job:
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(80, self._highlight)

    def _highlight(self) -> None:
        self._hl_job = None
        for tag in ("c_kw", "c_str", "c_num", "c_com"):
            self.editor.tag_remove(tag, "1.0", "end")
        txt = self.editor.get("1.0", "end-1c")
        if txt:
            for rx, tag in ((self._RE_KW, "c_kw"), (self._RE_NUM, "c_num"), (self._RE_STRING, "c_str"), (self._RE_COMMENT, "c_com")):
                for m in rx.finditer(txt):
                    self.editor.tag_add(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        self._draw_lines()

    def _draw_lines(self) -> None:
        t = self._theme
        if not t:
            return
        gw = max(44, int(self._font_size * 4.2))
        if int(self.gutter.cget("width")) != gw:
            self.gutter.configure(width=gw)
        self.gutter.delete("all")
        cur = self.editor.index("insert").split(".")[0]
        idx = self.editor.index("@0,0")
        while True:
            info = self.editor.dlineinfo(idx)
            if info is None:
                break
            ln = idx.split(".")[0]
            self.gutter.create_text(
                gw - 8, info[1] + 2, anchor="ne", text=ln,
                fill=t.accent if ln == cur else t.muted,
                font=("Cascadia Mono", max(8, self._font_size - 1)),
            )
            nxt = self.editor.index(f"{idx}+1line")
            if nxt == idx:
                break
            idx = nxt

    def load_text(self, text: str) -> None:
        self._loading = True
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self._loading = False
        self._highlight()

    def dump_text(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.top_bar.configure(bg=t.surface_alt)
        self.div.configure(bg=t.border)
        self.body.configure(bg=t.surface)
        self.gutter.configure(bg=t.surface_alt)
        self.gutter_div.configure(bg=t.border)
        self.editor.configure(
            bg=t.surface, fg=t.ink, insertbackground=t.accent,
            selectbackground=t.select_bg, selectforeground=t.select_fg,
            font=("Cascadia Mono", font_size),
        )
        self.scroll.apply_style(track=t.surface, thumb=t.border)
        kw = dict(bg=t.surface, hover_bg=t.accent_dim, fg=t.ink, border=t.border, accent=t.accent, accent_fg=t.accent_fg)
        for b in (self.btn_lang, self.btn_wrap, self.btn_ind, self.btn_ded, self.btn_copy):
            b.apply_style(**kw)
        self.editor.tag_configure("c_kw", foreground=t.accent, font=("Cascadia Mono", font_size, "bold"))
        self.editor.tag_configure("c_str", foreground=t.string_fg)
        self.editor.tag_configure("c_num", foreground=t.warn)
        self.editor.tag_configure("c_com", foreground=t.muted)
        self.editor.tag_configure("match", background=t.match_bg, foreground=t.accent_fg)
        self._draw_lines()

    def get_telemetry(self) -> tuple[str, str]:
        txt = self.dump_text()
        ln, col = self.editor.index("insert").split(".")
        total_lines = txt.count("\n") + 1 if txt else 0
        return (f"LN {int(ln):02d} : COL {int(col)+1:02d}   |   {total_lines} LINES   |   {len(txt)} CHARS", self._LANGS[self._lang_idx])

    def focus_main(self) -> None:
        self.editor.focus_set()

    def search(self, query: str) -> int:
        return _text_search(self.editor, query)

    def replace_all(self, query: str, rep: str) -> int:
        n = _text_replace_all(self.editor, query, rep)
        if n:
            self._highlight()
        return n


VIEW_CLASSES: dict[str, type[BaseView]] = {
    "notes": NotesView,
    "list": ListView,
    "board": BoardView,
    "log": LogView,
    "code": CodeView,
}
