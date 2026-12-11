"""Mesin Ekspor universal (HTML, RTF Word, TXT polos, Markdown) — 0 dependensi eksternal."""

from __future__ import annotations

import html as _html
import re
from pathlib import Path

from views import unpack_from_file

EXPORT_TYPES = (
    ("Halaman Web — Siap Cetak / PDF (*.html)", "*.html"),
    ("Dokumen Word / WordPad (*.rtf)", "*.rtf"),
    ("Teks Polos Universal (*.txt)", "*.txt"),
    ("Markdown (*.md)", "*.md"),
)

_RE_LIST = re.compile(r"^-(?:\s*)\[([ xX])\]\s*(?:\[(HIGH|MED|LOW)\]\s*)?(.*)$")
_RE_LOG = re.compile(r"^\[([^\]]+)\]\s*(?:\[([A-Z]+)\]\s*)?(.*)$")
_RE_BOARD = re.compile(r"^##\s+(BACKLOG|ACTIVE|DEPLOYED)\b", re.I)


def export_document(
    dest: Path, *, mode: str, text: str, meta: dict | None = None
) -> None:
    """Ekspor isi catatan aktif ke format universal (.html, .rtf, .txt, .md)."""
    ext = dest.suffix.lower()
    meta = meta or {}
    if ext == ".html":
        out = _to_html(mode, text, meta)
    elif ext == ".rtf":
        out = _to_rtf(mode, text, meta)
    elif ext == ".md":
        out = _to_markdown(mode, text, meta)
    else:
        out = _to_plain_txt(mode, text, meta)
    dest.write_text(out, encoding="utf-8")


def export_from_file(src: Path, dest: Path) -> None:
    """Ekspor file .nxnote/.txt/.md lokal langsung dari Vault ke format universal."""
    raw = src.read_text(encoding="utf-8", errors="replace")
    mode, body, meta = unpack_from_file(raw, src.suffix.lower())
    export_document(dest, mode=mode, text=body, meta=meta)


# ── 1. Teks Polos Bersih (.txt) ───────────────────────────────────────────
def _to_plain_txt(mode: str, text: str, meta: dict) -> str:
    title = str(meta.get("t", "")).strip()
    if mode == "notes" and title:
        bar = "=" * min(len(title), 60)
        return f"{title}\n{bar}\n\n{text}" if text.strip() else f"{title}\n{bar}\n"
    return text


# ── 2. Markdown Standar (.md) ─────────────────────────────────────────────
def _to_markdown(mode: str, text: str, meta: dict) -> str:
    if mode != "notes":
        return text
    styles: dict[str, str] = meta.get("s") or {}
    out: list[str] = []
    title = str(meta.get("t", "")).strip()
    if title:
        out.extend([f"# {title}", ""])
    prefixes = {"h1": "# ", "h2": "## ", "h3": "### ", "quote": "> "}
    for idx, line in enumerate(text.splitlines(), start=1):
        pref = prefixes.get(styles.get(str(idx), ""), "")
        out.append(f"{pref}{line}" if (pref and line.strip()) else line)
    return "\n".join(out)


# ── 3. Rich Text Format (.rtf — Buka Langsung di MS Word / WordPad) ──────
def _rtf_esc(s: str) -> str:
    out: list[str] = []
    for ch in s:
        code = ord(ch)
        if ch in ("\\", "{", "}"):
            out.append("\\" + ch)
        elif code < 128:
            out.append(ch)
        else:
            val = code if code <= 32767 else code - 65536
            out.append(f"\\u{val}?")
    return "".join(out)


def _to_rtf(mode: str, text: str, meta: dict) -> str:
    styles: dict[str, str] = meta.get("s") or {}
    aligns: dict[str, str] = meta.get("a") or {}
    align_map = {"c": r"\qc", "r": r"\qr", "j": r"\qj"}

    body_parts: list[str] = []
    title = str(meta.get("t", "")).strip()
    if mode == "notes" and title:
        body_parts.append(rf"\pard\sa180\b\fs36\cf2 {_rtf_esc(title)}\b0\cf1\fs22\par")

    font_tag = r"\f1" if mode == "code" else r"\f0"
    for idx, line in enumerate(text.splitlines(), start=1):
        st = styles.get(str(idx), "") if mode == "notes" else ""
        al = align_map.get(str(aligns.get(str(idx), ""))[:1], r"\ql")
        esc = _rtf_esc(line)

        if st == "h1":
            body_parts.append(rf"\pard{al}\sb220\sa100\b\fs30\cf2 {esc}\b0\cf1\fs22\par")
        elif st == "h2":
            body_parts.append(rf"\pard{al}\li180\sb160\sa80\b\fs26\cf3 {esc}\b0\cf1\fs22\par")
        elif st == "h3":
            body_parts.append(rf"\pard{al}\li340\sb120\sa60\b\fs24 {esc}\b0\fs22\par")
        elif st == "quote":
            body_parts.append(rf"\pard{al}\li420\sa80\i\cf3 {esc}\i0\cf1\par")
        else:
            lead = len(line) - len(line.lstrip(" "))
            li = rf"\li{min(lead, 16) * 90}" if lead >= 4 else ""
            body_parts.append(rf"\pard{al}{li}\sa80{font_tag}\fs22 {esc}\par")

    header = (
        r"{\rtf1\ansi\deff0\uc1"
        r"{\fonttbl{\f0\fswiss Segoe UI;}{\f1\fmodern Consolas;}}"
        r"{\colortbl;\red15\green23\blue42;\red2\green132\blue199;\red51\green65\blue85;}"
        r"\viewkind4\cf1\f0\fs22 "
    )
    return header + "\n".join(body_parts) + "}"


# ── 4. Standalone HTML (.html — Buka Cantik di Browser / Print to PDF) ───
def _to_html(mode: str, text: str, meta: dict) -> str:
    title = str(meta.get("t", "")).strip() or f"Nexus Note — {mode.upper()}"
    esc_title = _html.escape(title)

    if mode == "notes":
        inner = _notes_html(text, meta)
    elif mode == "list":
        inner = _list_html(text)
    elif mode == "board":
        inner = _board_html(text)
    elif mode == "log":
        inner = _log_html(text)
    else:
        inner = f'<pre class="code">{_html.escape(text)}</pre>'

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc_title}</title>
<style>
  :root{{--bg:#0b111b;--card:#111927;--alt:#182336;--ink:#e6edf7;--muted:#8899b4;--accent:#22d3ee;--ok:#34d399;--warn:#fbbf24;--danger:#fb7185;--border:#23324a}}
  @media print{{:root{{--bg:#fff;--card:#fff;--alt:#f8fafc;--ink:#0f172a;--muted:#475569;--accent:#0284c7;--border:#cbd5e1}}}}
  *{{box-sizing:border-box}}
  body{{margin:0;padding:32px 18px;background:var(--bg);color:var(--ink);font:15px/1.7 "Segoe UI",system-ui,sans-serif}}
  .sheet{{max-width:860px;margin:auto;background:var(--card);border:1px solid var(--border);border-top:3px solid var(--accent);padding:34px 38px}}
  .doc-title{{margin:0 0 18px;padding-bottom:12px;border-bottom:1px solid var(--border);font-size:28px;color:var(--accent)}}
  h1{{color:var(--accent);font-size:22px;margin:22px 0 8px}}
  h2{{color:#7dd3fc;font-size:18px;margin:18px 0 6px;padding-left:8px}}
  h3{{font-size:16px;margin:14px 0 4px;padding-left:18px}}
  blockquote{{margin:10px 0;padding:8px 16px;border-left:3px solid var(--accent);background:var(--alt);color:#bae6fd}}
  code{{background:var(--alt);color:var(--accent);padding:2px 6px;font-family:Consolas,monospace;font-size:.92em}}
  hr{{border:0;border-top:1px solid var(--border);margin:18px 0}}
  p{{margin:6px 0}}
  .al-c{{text-align:center}}.al-r{{text-align:right}}.al-j{{text-align:justify}}
  .ind1{{padding-left:22px}}.ind2{{padding-left:44px}}.ind3{{padding-left:66px}}
  .task{{display:flex;gap:10px;align-items:center;padding:9px 12px;margin:7px 0;background:var(--alt);border:1px solid var(--border)}}
  .task.done{{opacity:.55;text-decoration:line-through}}
  .badge{{font:700 11px Consolas,monospace;padding:2px 7px;border:1px solid currentColor}}
  .HIGH{{color:var(--danger)}}.MED{{color:var(--warn)}}.LOW{{color:var(--muted)}}
  .board{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}}
  .col{{background:var(--alt);border:1px solid var(--border);padding:12px}}
  .col h3{{padding:0;margin:0 0 10px;color:var(--accent);font:700 13px Consolas,monospace}}
  .kcard{{background:var(--card);border:1px solid var(--border);padding:9px 11px;margin:7px 0}}
  .log-item{{border-left:2px solid var(--accent);padding:8px 14px;margin:10px 0;background:var(--alt)}}
  .stamp{{font:700 12px Consolas,monospace;color:var(--accent);margin-bottom:4px}}
  pre.code{{background:var(--alt);border:1px solid var(--border);padding:16px;overflow-x:auto;font:13.5px/1.6 Consolas,monospace}}
  .foot{{margin-top:26px;padding-top:10px;border-top:1px solid var(--border);font:11px Consolas,monospace;color:var(--muted)}}
</style>
</head>
<body>
<main class="sheet">
{inner}
<div class="foot">EXPORTED FROM NEXUS // NOTE  •  MODE: {mode.upper()}</div>
</main>
</body>
</html>
"""


def _notes_html(text: str, meta: dict) -> str:
    styles: dict[str, str] = meta.get("s") or {}
    aligns: dict[str, str] = meta.get("a") or {}
    code_by_line: dict[int, list[tuple[int, int]]] = {}
    for pair in meta.get("c") or []:
        if isinstance(pair, list) and len(pair) == 2 and "." in pair[0] and "." in pair[1]:
            ln1, c1 = map(int, pair[0].split("."))
            ln2, c2 = map(int, pair[1].split("."))
            if ln1 == ln2:
                code_by_line.setdefault(ln1, []).append((c1, c2))

    parts: list[str] = []
    title = str(meta.get("t", "")).strip()
    if title:
        parts.append(f'<div class="doc-title">{_html.escape(title)}</div>')

    for idx, line in enumerate(text.splitlines(), start=1):
        if re.fullmatch(r"[─-]{3,}\s*", line):
            parts.append("<hr>")
            continue
        spans = sorted(code_by_line.get(idx, []))
        if spans:
            segs, cur = [], 0
            for c1, c2 in spans:
                segs.append(_html.escape(line[cur:c1]))
                segs.append(f"<code>{_html.escape(line[c1:c2])}</code>")
                cur = c2
            segs.append(_html.escape(line[cur:]))
            rendered = "".join(segs)
        else:
            rendered = _html.escape(line) or "&nbsp;"

        st = styles.get(str(idx), "")
        al = str(aligns.get(str(idx), ""))[:1]
        cls = [f"al-{al}"] if al in ("c", "r", "j") else []
        lead = len(line) - len(line.lstrip(" "))
        if lead >= 12:
            cls.append("ind3")
        elif lead >= 8:
            cls.append("ind2")
        elif lead >= 4:
            cls.append("ind1")
        cls_attr = f' class="{" ".join(cls)}"' if cls else ""

        tag = {"h1": "h1", "h2": "h2", "h3": "h3", "quote": "blockquote"}.get(st, "p")
        parts.append(f"<{tag}{cls_attr}>{rendered}</{tag}>")
    return "\n".join(parts)


def _list_html(text: str) -> str:
    rows = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        m = _RE_LIST.match(s)
        if m:
            done, prio, body = m.group(1).lower() == "x", m.group(2) or "MED", m.group(3)
            mark = "☑" if done else "☐"
            cls = "task done" if done else "task"
            rows.append(
                f'<div class="{cls}"><span>{mark}</span>'
                f'<span class="badge {prio}">{prio}</span>'
                f'<span>{_html.escape(body)}</span></div>'
            )
        else:
            rows.append(f"<p>{_html.escape(s)}</p>")
    return "\n".join(rows)


def _board_html(text: str) -> str:
    cols: dict[str, list[str]] = {"BACKLOG": [], "ACTIVE": [], "DEPLOYED": []}
    cur = "BACKLOG"
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        m = _RE_BOARD.match(s)
        if m:
            cur = m.group(1).upper()
        else:
            cols[cur].append(s.lstrip("- ").strip())
    html_cols = []
    for name, items in cols.items():
        cards = "".join(f'<div class="kcard">{_html.escape(c)}</div>' for c in items) or '<p style="color:var(--muted)">Kosong</p>'
        html_cols.append(f'<div class="col"><h3>{name} ({len(items)})</h3>{cards}</div>')
    return '<div class="board">' + "".join(html_cols) + "</div>"


def _log_html(text: str) -> str:
    items = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        m = _RE_LOG.match(s)
        if m:
            stamp, tag, body = m.group(1), m.group(2) or "INFO", m.group(3)
            items.append(
                f'<div class="log-item"><div class="stamp">{_html.escape(stamp)}  •  [{_html.escape(tag)}]</div>'
                f'<div>{_html.escape(body)}</div></div>'
            )
        else:
            items.append(f"<p>{_html.escape(s)}</p>")
    return "\n".join(items)
