"""5 Tampilan Mode Catatan Interaktif (Notes, List, Board, Log, Code) untuk Nexus Note."""

from __future__ import annotations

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
    ModeMeta("notes", "≡", "01 NOTES", "Dokumen & halaman", ".nxnote"),
    ModeMeta("list", "☑", "02 LIST", "Checklist & prioritas", ".nxnote"),
    ModeMeta("board", "■", "03 BOARD", "Kanban 3 kolom", ".nxnote"),
    ModeMeta("log", "◈", "04 LOG", "Timeline kronologis", ".nxnote"),
    ModeMeta("code", ">_", "05 CODE", "Konsol kode & raw", ".nxnote"),
)
MODE_ORDER: tuple[str, ...] = tuple(m.key for m in MODE_METAS)
_HEADER_RE = re.compile(r"^<!--\s*nexus:mode=([a-z]+)\s*-->\r?\n?")


def pack_for_file(text: str, mode_key: str, ext: str) -> str:
    """Sematkan penanda mode ringkas khusus untuk file .nxnote agar mode asli selalu terjaga."""
    if ext == ".nxnote":
        return f"<!-- nexus:mode={mode_key} -->\n{text}"
    return text


def unpack_from_file(raw: str, ext: str) -> tuple[str, str]:
    """Ekstrak (mode_key, isi_bersih) saat membuka file lokal."""
    m = _HEADER_RE.match(raw)
    if m and m.group(1) in MODE_ORDER:
        return m.group(1), raw[m.end() :]
    return detect_mode(raw, ext) or "notes", raw


def detect_mode(text: str, ext: str) -> str | None:
    """Deteksi mode tampilan yang paling cocok saat membuka file lokal."""
    code_exts = {
        ".py", ".pyw", ".js", ".ts", ".jsx", ".tsx", ".json", ".html", ".css",
        ".c", ".cpp", ".h", ".rs", ".go", ".java", ".sh", ".ps1", ".sql", ".yaml", ".yml", ".toml",
    }
    if ext in code_exts:
        return "code"
    if ext == ".log" or re.search(r"^\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\]", text, re.M):
        return "log"
    if re.search(r"^##\s+(BACKLOG|ACTIVE|DEPLOYED)\b", text, re.M | re.I):
        return "board"
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines and sum(1 for ln in lines if re.match(r"^(?:-\s*)?\[[ xX]\]", ln)) >= max(1, len(lines) // 2):
        return "list"
    return "notes"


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
    def apply_theme(self, theme: Theme, font_size: int) -> None: ...
    def get_telemetry(self) -> tuple[str, str]: return ("READY", "")
    def focus_main(self) -> None: self.focus_set()
    def search(self, query: str) -> int: return 0
    def replace_all(self, query: str, rep: str) -> int: return 0


# ═══════════════════════════════════════════════════════════════════════════
# 01 // NOTES VIEW — Gaya Halaman Dokumen (Referensi: Notion / Obsidian)
# ═══════════════════════════════════════════════════════════════════════════
class NotesView(BaseView):
    _RE_H1 = re.compile(r"^#\s+.+$", re.M)
    _RE_H2 = re.compile(r"^#{2,3}\s+.+$", re.M)
    _RE_QUOTE = re.compile(r"^>\s*.*$", re.M)
    _RE_DIV = re.compile(r"^---+\s*$", re.M)
    _RE_CODE = re.compile(r"`[^`\n]+`")

    def __init__(self, master: tk.Misc, on_change: Callable[[], None], on_toast: Callable[[str], None]) -> None:
        super().__init__(master, on_change, on_toast)
        self._hl_job: str | None = None
        self._loading = False

        # Bar format cepat di atas halaman dokumen
        self.fmt_bar = tk.Frame(self, padx=16, pady=7)
        self.fmt_bar.pack(fill="x")
        self.fmt_tag = tk.Label(self.fmt_bar, text="DOC // FORMAT", font=("Cascadia Mono", 8, "bold"))
        self.fmt_tag.pack(side="left", padx=(0, 10))

        self.fmt_btns = [
            HudButton(self.fmt_bar, "H1", lambda: self._insert_prefix("# "), padx=8, pady=2),
            HudButton(self.fmt_bar, "H2", lambda: self._insert_prefix("## "), padx=8, pady=2),
            HudButton(self.fmt_bar, "QUOTE", lambda: self._insert_prefix("> "), padx=8, pady=2),
            HudButton(self.fmt_bar, "CODE", self._wrap_code, padx=8, pady=2),
            HudButton(self.fmt_bar, "DIVIDER", lambda: self._insert_text("\n---\n"), padx=8, pady=2),
            HudButton(self.fmt_bar, "DATE", lambda: self._insert_text(datetime.now().strftime("%Y-%m-%d ")), padx=8, pady=2),
        ]
        for b in self.fmt_btns:
            b.pack(side="left", padx=(0, 5))

        self.div1 = tk.Frame(self, height=1)
        self.div1.pack(fill="x")

        # Header judul dokumen bergaya Notion/Obsidian
        self.title_box = tk.Frame(self, padx=26, pady=12)
        self.title_box.pack(fill="x")
        self.title_var = tk.StringVar()
        self.title_entry = tk.Entry(
            self.title_box,
            textvariable=self.title_var,
            font=("Segoe UI", 17, "bold"),
            bd=0,
            highlightthickness=0,
        )
        self.title_entry.pack(fill="x")
        self.title_hint = tk.Label(
            self.title_box,
            text="DOCUMENT TITLE",
            font=("Cascadia Mono", 8),
            anchor="w",
        )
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
        self.editor.bind("<Tab>", lambda _e: (self.editor.insert("insert", "    "), "break")[1])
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

    def _insert_prefix(self, prefix: str) -> None:
        self.editor.insert("insert linestart", prefix)
        self.editor.focus_set()

    def _insert_text(self, text: str) -> None:
        self.editor.insert("insert", text)
        self.editor.focus_set()

    def _wrap_code(self) -> None:
        try:
            s, e = self.editor.index("sel.first"), self.editor.index("sel.last")
            sel = self.editor.get(s, e)
            self.editor.delete(s, e)
            self.editor.insert(s, f"`{sel}`")
        except tk.TclError:
            self.editor.insert("insert", "`code`")
        self.editor.focus_set()

    def _schedule_hl(self) -> None:
        if self._hl_job:
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(90, self._highlight)

    def _highlight(self) -> None:
        self._hl_job = None
        for tag in ("n_h1", "n_h2", "n_quote", "n_div", "n_code"):
            self.editor.tag_remove(tag, "1.0", "end")
        txt = self.editor.get("1.0", "end-1c")
        for rx, tag in (
            (self._RE_H1, "n_h1"),
            (self._RE_H2, "n_h2"),
            (self._RE_QUOTE, "n_quote"),
            (self._RE_DIV, "n_div"),
            (self._RE_CODE, "n_code"),
        ):
            for m in rx.finditer(txt):
                self.editor.tag_add(tag, f"1.0+{m.start()}c", f"1.0+{m.end()}c")

    def load_text(self, text: str) -> None:
        self._loading = True
        lines = text.splitlines()
        title, body = "", text
        if lines and lines[0].startswith("# "):
            title = lines[0][2:].strip()
            rest = lines[1:]
            if rest and not rest[0].strip():
                rest = rest[1:]
            body = "\n".join(rest)
        self.title_var.set(title)
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", body)
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self._loading = False
        self._highlight()

    def dump_text(self) -> str:
        title = self.title_var.get().strip()
        body = self.editor.get("1.0", "end-1c")
        if title and body:
            return f"# {title}\n\n{body}"
        if title:
            return f"# {title}"
        return body

    def apply_theme(self, t: Theme, font_size: int) -> None:
        self._theme, self._font_size = t, font_size
        self.configure(bg=t.surface)
        self.fmt_bar.configure(bg=t.surface_alt)
        self.fmt_tag.configure(bg=t.surface_alt, fg=t.muted)
        self.div1.configure(bg=t.border)
        self.div2.configure(bg=t.border)
        self.title_box.configure(bg=t.surface)
        self.title_entry.configure(
            bg=t.surface, fg=t.accent, insertbackground=t.accent, font=("Segoe UI", font_size + 6, "bold")
        )
        self.title_hint.configure(bg=t.surface, fg=t.muted)
        self.body_wrap.configure(bg=t.surface)
        self.editor.configure(
            bg=t.surface,
            fg=t.ink,
            insertbackground=t.accent,
            selectbackground=t.select_bg,
            selectforeground=t.select_fg,
            font=("Segoe UI", font_size),
        )
        self.scroll.apply_style(track=t.surface, thumb=t.border)
        for b in self.fmt_btns:
            b.apply_style(
                bg=t.surface, hover_bg=t.accent_dim, fg=t.ink, border=t.border, accent=t.accent, accent_fg=t.accent_fg
            )
        self.editor.tag_configure("n_h1", foreground=t.accent, font=("Segoe UI", font_size + 3, "bold"))
        self.editor.tag_configure("n_h2", foreground=t.string_fg, font=("Segoe UI", font_size + 1, "bold"))
        self.editor.tag_configure("n_quote", foreground=t.string_fg)
        self.editor.tag_configure("n_div", foreground=t.muted)
        self.editor.tag_configure("n_code", foreground=t.accent, background=t.surface_alt, font=("Cascadia Mono", max(9, font_size - 1)))
        self.editor.tag_configure("match", background=t.match_bg, foreground=t.accent_fg)

    def get_telemetry(self) -> tuple[str, str]:
        txt = self.dump_text()
        ln, col = self.editor.index("insert").split(".")
        return (f"LN {int(ln):02d} : COL {int(col)+1:02d}   |   {len(txt.split())} WORDS   |   {len(txt)} CHARS", "DOC MODE")

    def focus_main(self) -> None:
        (self.title_entry if not self.title_var.get() else self.editor).focus_set()

    def search(self, query: str) -> int:
        self.editor.tag_remove("match", "1.0", "end")
        if not query:
            return 0
        count, pos = 0, "1.0"
        first = None
        while pos := self.editor.search(query, pos, "end", nocase=True):
            first = first or pos
            end = f"{pos}+{len(query)}c"
            self.editor.tag_add("match", pos, end)
            pos = end
            count += 1
        if first:
            self.editor.see(first)
        return count

    def replace_all(self, query: str, rep: str) -> int:
        if not query:
            return 0
        count, pos = 0, "1.0"
        while pos := self.editor.search(query, pos, "end", nocase=True):
            end = f"{pos}+{len(query)}c"
            self.editor.delete(pos, end)
            self.editor.insert(pos, rep)
            pos = f"{pos}+{len(rep)}c"
            count += 1
        self._highlight()
        return count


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

        # Panel progres energi & filter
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

        # Bar input cepat untuk tambah tugas baru
        self.add_bar = tk.Frame(self, padx=18, pady=10)
        self.add_bar.pack(fill="x")

        self.new_var = tk.StringVar()
        self.new_entry = tk.Entry(
            self.add_bar, textvariable=self.new_var, font=("Segoe UI", 11), bd=0, highlightthickness=1
        )
        self.new_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self.new_entry.bind("<Return>", lambda _e: self._add_item())

        self.btn_prio = HudButton(self.add_bar, "PRIO: MED", self._cycle_prio, padx=9, pady=5)
        self.btn_prio.pack(side="left", padx=(0, 6))
        self.btn_add = HudButton(self.add_bar, "+ ADD TASK", self._add_item, padx=11, pady=5, primary=True)
        self.btn_add.pack(side="left")

        self.div2 = tk.Frame(self, height=1)
        self.div2.pack(fill="x")

        # Daftar kartu tugas yang dapat di-scroll
        self._task_labels: list[tk.Label] = []
        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=14, pady=8)
        self.scroll.canvas.bind("<Configure>", self._sync_wrap, add="+")

    def _sync_wrap(self, e: tk.Event | None = None) -> None:
        w = e.width if e else self.scroll.canvas.winfo_width()
        wrap = max(160, w - 210)
        for lbl in self._task_labels:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap)

    def _cycle_prio(self) -> None:
        self.prio_idx = (self.prio_idx + 1) % len(self._PRIOS)
        self.btn_prio.configure(text=f"PRIO: {self._PRIOS[self.prio_idx]}")

    def _set_filter(self, mode: str) -> None:
        self.filter_mode = mode
        self._style_filters()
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
        removed = before - len(self.items)
        if removed:
            self._render()
            self._on_change()
            self._on_toast(f"CLEARED {removed} DONE")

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
            (i, it)
            for i, it in enumerate(self.items)
            if (self.filter_mode == "ALL" or (self.filter_mode == "DONE" and it["done"]) or (self.filter_mode == "ACTIVE" and not it["done"]))
            and (not self.query or self.query in str(it["text"]).lower())
        ]

        if not visible:
            empty_msg = "Belum ada tugas. Ketik di kolom atas lalu tekan Enter." if not total else "Tidak ada tugas pada filter ini."
            tk.Label(
                self.scroll.inner, text=empty_msg, font=("Cascadia Mono", 9),
                bg=t.surface, fg=t.muted, pady=28,
            ).pack(fill="x")
            return

        for idx, it in visible:
            is_done = bool(it["done"])
            prio = str(it["prio"])
            prio_col = t.danger if prio == "HIGH" else (t.warn if prio == "MED" else t.muted)

            row = tk.Frame(
                self.scroll.inner,
                bg=t.surface_alt,
                padx=12,
                pady=8,
                highlightthickness=1,
                highlightbackground=t.border,
            )
            row.pack(fill="x", padx=4, pady=4)

            chk = tk.Label(
                row,
                text="[■]" if is_done else "[ ]",
                font=("Cascadia Mono", 10, "bold"),
                bg=t.surface_alt,
                fg=t.ok if is_done else t.accent,
                cursor="hand2",
                padx=4,
            )
            chk.pack(side="left")
            chk.bind("<Button-1>", lambda _e, i=idx: self._toggle(i))

            badge = tk.Label(
                row,
                text=prio,
                font=("Cascadia Mono", 8, "bold"),
                bg=t.surface,
                fg=prio_col,
                padx=6,
                pady=1,
                highlightthickness=1,
                highlightbackground=prio_col,
            )
            badge.pack(side="left", padx=(6, 10))

            # Pack tombol kanan lebih dulu agar tidak pernah terpotong teks panjang
            del_btn = tk.Label(
                row, text="✕", font=("Cascadia Mono", 9, "bold"),
                bg=t.surface_alt, fg=t.muted, padx=6, cursor="hand2",
            )
            del_btn.pack(side="right")
            del_btn.bind("<Button-1>", lambda _e, i=idx: self._delete(i))

            up_btn = tk.Label(
                row, text="↑", font=("Cascadia Mono", 9, "bold"),
                bg=t.surface_alt, fg=t.muted, padx=5, cursor="hand2",
            )
            up_btn.pack(side="right")
            up_btn.bind("<Button-1>", lambda _e, i=idx: self._move_up(i))

            wrap = max(160, self.scroll.canvas.winfo_width() - 210)
            font_spec = ("Segoe UI", self._font_size, "overstrike") if is_done else ("Segoe UI", self._font_size)
            lbl = tk.Label(
                row,
                text=str(it["text"]),
                font=font_spec,
                bg=t.surface_alt,
                fg=t.muted if is_done else t.ink,
                anchor="w",
                justify="left",
                wraplength=wrap,
                cursor="hand2",
            )
            lbl.pack(side="left", fill="x", expand=True)
            lbl.bind("<Button-1>", lambda _e, i=idx: self._toggle(i))
            self._task_labels.append(lbl)

    def _style_filters(self) -> None:
        t = self._theme
        if not t:
            return
        for key, b in self.filter_btns.items():
            active = key == self.filter_mode
            b.apply_style(
                bg=t.accent_dim if active else t.surface,
                hover_bg=t.accent_dim,
                fg=t.accent if active else t.muted,
                border=t.accent if active else t.border,
                accent=t.accent,
                accent_fg=t.accent_fg,
            )

    def load_text(self, text: str) -> None:
        self.items.clear()
        for raw in text.splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            m = re.match(r"^(?:-\s*)?\[([ xX])\]\s*(?:\[(HIGH|MED|LOW)\]\s*)?(.*)$", s)
            if m:
                state, prio, body = m.groups()
                if body.strip():
                    self.items.append({"done": state.lower() == "x", "prio": prio or "MED", "text": body.strip()})
            else:
                clean = re.sub(r"^[-*]\s+", "", s)
                self.items.append({"done": False, "prio": "MED", "text": clean})
        self._render()

    def dump_text(self) -> str:
        return "\n".join(
            f"- [{'x' if it['done'] else ' '}] [{it['prio']}] {it['text']}"
            for it in self.items
        )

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
        self._style_filters()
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
        if not self.query:
            return 0
        return sum(1 for it in self.items if self.query in str(it["text"]).lower())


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
        pos = keys.index(col_key)
        target = pos + delta
        if 0 <= target < len(keys):
            card = self.columns[col_key].pop(idx)
            self.columns[keys[target]].append(card)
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
                tk.Label(
                    sf.inner, text="— kosong —", font=("Cascadia Mono", 8),
                    bg=t.surface, fg=t.muted, pady=18,
                ).pack(fill="x")
                continue

            wrap = max(110, sf.canvas.winfo_width() - 34)
            for idx, text in shown:
                card = tk.Frame(
                    sf.inner, bg=t.surface_alt, padx=10, pady=8,
                    highlightthickness=1, highlightbackground=t.border,
                )
                card.pack(fill="x", padx=2, pady=4)

                c_lbl = tk.Label(
                    card, text=text, font=("Segoe UI", max(9, self._font_size - 1)),
                    bg=t.surface_alt, fg=t.ink, anchor="w", justify="left", wraplength=wrap,
                )
                c_lbl.pack(fill="x")
                ui["labels"].append(c_lbl)  # type: ignore[union-attr]

                ctrl = tk.Frame(card, bg=t.surface_alt)
                ctrl.pack(fill="x", pady=(6, 0))

                if col_idx > 0:
                    b_l = tk.Label(ctrl, text="< MOVE", font=("Cascadia Mono", 7, "bold"), bg=t.surface, fg=t.muted, padx=5, pady=1, cursor="hand2")
                    b_l.pack(side="left", padx=(0, 4))
                    b_l.bind("<Button-1>", lambda _e, k=col_key, i=idx: self._move_card(k, i, -1))
                if col_idx < len(keys) - 1:
                    b_r = tk.Label(ctrl, text="MOVE >", font=("Cascadia Mono", 7, "bold"), bg=t.surface, fg=t.accent, padx=5, pady=1, cursor="hand2")
                    b_r.pack(side="left")
                    b_r.bind("<Button-1>", lambda _e, k=col_key, i=idx: self._move_card(k, i, 1))

                b_x = tk.Label(ctrl, text="✕", font=("Cascadia Mono", 8, "bold"), bg=t.surface_alt, fg=t.muted, padx=4, cursor="hand2")
                b_x.pack(side="right")
                b_x.bind("<Button-1>", lambda _e, k=col_key, i=idx: self._delete_card(k, i))

    def load_text(self, text: str) -> None:
        self.columns = {k: [] for k, _ in self._COLS}
        cur = "BACKLOG"
        for raw in text.splitlines():
            s = raw.strip()
            if not s:
                continue
            m = re.match(r"^##\s*(?:0\d\s*//\s*)?(BACKLOG|ACTIVE|DEPLOYED)\b", s, re.I)
            if m:
                cur = m.group(1).upper()
                continue
            if s.startswith("#"):
                continue
            clean = re.sub(r"^(?:-\s*)?(?:\[[ xX]\]\s*)?", "", s).strip()
            if clean:
                self.columns[cur].append(clean)
        self._render()

    def dump_text(self) -> str:
        if not any(self.columns.values()):
            return ""
        blocks = []
        for k, _ in self._COLS:
            lines = [f"## {k}"] + [f"- {c}" for c in self.columns[k]]
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)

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
        if not self.query:
            return 0
        return sum(1 for cards in self.columns.values() for c in cards if self.query in c.lower())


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

        # Panel composer entri baru di atas timeline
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

        self.input_box = tk.Text(
            self.composer, height=3, wrap="word", bd=0, highlightthickness=1, padx=10, pady=8, insertwidth=2
        )
        self.input_box.pack(fill="x")
        self.input_box.bind("<Control-Return>", lambda _e: (self._add_entry(), "break")[1])

        self.div = tk.Frame(self, height=1)
        self.div.pack(fill="x")

        # Timeline vertikal yang dapat di-scroll
        self._body_labels: list[tk.Label] = []
        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True, padx=14, pady=8)
        self.scroll.canvas.bind("<Configure>", self._sync_wrap, add="+")

    def _sync_wrap(self, e: tk.Event | None = None) -> None:
        w = e.width if e else self.scroll.canvas.winfo_width()
        wrap = max(180, w - 90)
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

        shown = [
            (i, e) for i, e in enumerate(self.entries)
            if not self.query or self.query in e["body"].lower() or self.query in e["tag"].lower()
        ]
        if not shown:
            tk.Label(
                self.scroll.inner,
                text="Timeline kosong. Tulis catatan di atas lalu tekan Ctrl+Enter.",
                font=("Cascadia Mono", 9), bg=t.surface, fg=t.muted, pady=28,
            ).pack(fill="x")
            return

        for idx, entry in shown:
            col = self._tag_color(entry["tag"], t)
            row = tk.Frame(self.scroll.inner, bg=t.surface)
            row.pack(fill="x", padx=6, pady=4)

            # Rel node timeline di sisi kiri
            rail = tk.Frame(row, bg=t.surface, width=26)
            rail.pack(side="left", fill="y", padx=(0, 8))
            tk.Label(rail, text="◈", font=("Segoe UI", 11, "bold"), bg=t.surface, fg=col).pack(pady=(6, 0))
            tk.Frame(rail, width=2, bg=t.border).pack(fill="y", expand=True, pady=(2, 0))

            # Kartu entri log
            card = tk.Frame(
                row, bg=t.surface_alt, padx=12, pady=9,
                highlightthickness=1, highlightbackground=t.border,
            )
            card.pack(side="left", fill="both", expand=True)

            hdr = tk.Frame(card, bg=t.surface_alt)
            hdr.pack(fill="x", pady=(0, 5))

            tk.Label(
                hdr, text=entry["stamp"].replace(" ", " // "),
                font=("Cascadia Mono", 8, "bold"), bg=t.surface_alt, fg=t.accent,
            ).pack(side="left")

            tk.Label(
                hdr, text=f" {entry['tag']} ", font=("Cascadia Mono", 7, "bold"),
                bg=t.surface, fg=col, highlightthickness=1, highlightbackground=col,
            ).pack(side="left", padx=(10, 0))

            del_b = tk.Label(
                hdr, text="✕", font=("Cascadia Mono", 8, "bold"),
                bg=t.surface_alt, fg=t.muted, padx=5, cursor="hand2",
            )
            del_b.pack(side="right")
            del_b.bind("<Button-1>", lambda _e, i=idx: self._delete_entry(i))

            wrap = max(180, self.scroll.canvas.winfo_width() - 90)
            b_lbl = tk.Label(
                card, text=entry["body"], font=("Segoe UI", self._font_size),
                bg=t.surface_alt, fg=t.ink, anchor="w", justify="left", wraplength=wrap,
            )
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
                bg=t.accent_dim if active else t.surface,
                hover_bg=t.accent_dim,
                fg=col if active else t.muted,
                border=col if active else t.border,
                accent=col,
                accent_fg=t.accent_fg,
            )

    def load_text(self, text: str) -> None:
        self.entries.clear()
        rx = re.compile(r"^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}(?::\d{2})?)\]\s*(?:\[(INFO|WORK|IDEA|WARN)\]\s*)?(.*)$")
        for raw in text.splitlines():
            s = raw.strip()
            if not s:
                continue
            m = rx.match(s)
            if m:
                self.entries.append({"stamp": m.group(1), "tag": m.group(2) or "INFO", "body": m.group(3).strip()})
            elif self.entries:
                self.entries[-1]["body"] += "\n" + s
            else:
                self.entries.append({"stamp": datetime.now().strftime("%Y-%m-%d %H:%M"), "tag": "INFO", "body": s})
        self._render()

    def dump_text(self) -> str:
        return "\n".join(
            f"[{e['stamp']}] [{e['tag']}] {e['body'].replace(chr(10), ' | ')}"
            for e in self.entries
        )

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
        if not self.query:
            return 0
        return sum(1 for e in self.entries if self.query in e["body"].lower() or self.query in e["tag"].lower())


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
            self.body,
            undo=True,
            autoseparators=True,
            maxundo=128,
            wrap="none",
            bd=0,
            highlightthickness=0,
            padx=16,
            pady=12,
            spacing1=2,
            spacing2=2,
            spacing3=3,
            insertwidth=2,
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
        indent = re.match(r"^(\s*)", line).group(1)  # type: ignore[union-attr]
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
        for rx, tag in (
            (self._RE_KW, "c_kw"),
            (self._RE_NUM, "c_num"),
            (self._RE_STRING, "c_str"),
            (self._RE_COMMENT, "c_com"),
        ):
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
        self.editor.tag_remove("match", "1.0", "end")
        if not query:
            return 0
        count, pos, first = 0, "1.0", None
        while pos := self.editor.search(query, pos, "end", nocase=True):
            first = first or pos
            end = f"{pos}+{len(query)}c"
            self.editor.tag_add("match", pos, end)
            pos = end
            count += 1
        if first:
            self.editor.see(first)
        return count

    def replace_all(self, query: str, rep: str) -> int:
        if not query:
            return 0
        count, pos = 0, "1.0"
        while pos := self.editor.search(query, pos, "end", nocase=True):
            end = f"{pos}+{len(query)}c"
            self.editor.delete(pos, end)
            self.editor.insert(pos, rep)
            pos = f"{pos}+{len(rep)}c"
            count += 1
        self._highlight()
        return count


VIEW_CLASSES: dict[str, type[BaseView]] = {
    "notes": NotesView,
    "list": ListView,
    "board": BoardView,
    "log": LogView,
    "code": CodeView,
}
