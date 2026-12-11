# ◈ NEXUS // NOTE

**Aplikasi catatan desktop lokal bertema Sci-Fi Modern & Profesional** — super ringan (**~40 MB RAM**, **0 dependensi eksternal**), mendukung **Multi-Tab** bergaya Windows 11 Notepad, halaman **Recent Files / Pin / Arsip** bergaya kartu Google Keep, **5 mode kerja interaktif**, serta fitur **Ekspor Universal** (HTML, Word RTF, TXT, Markdown).

[![Download Standalone Windows](https://img.shields.io/badge/Download%20Standalone-NexusNote%20v1.1%20(11.5%20MB)-22D3EE?style=for-the-badge&logo=windows&logoColor=06121A)](https://github.com/arfnsan/NexusNote/raw/main/releases/NexusNote-v1.1-Standalone-Windows.zip)
![No Python Needed](https://img.shields.io/badge/Standalone-Tanpa%20Install%20Python-10B981?style=for-the-badge)
![RAM](https://img.shields.io/badge/RAM-~40%20MB-0F172A?style=for-the-badge)

---

## Unduh & Jalankan di Komputer Mana Saja (Windows 10 / 11)

### Versi Standalone Portable — **Tidak Perlu Install Python!**
1. Klik tombol **[Download Standalone — NexusNote v1.1 (11.5 MB)](https://github.com/arfnsan/NexusNote/raw/main/releases/NexusNote-v1.1-Standalone-Windows.zip)** di atas (atau dari folder [`releases/`](releases/NexusNote-v1.1-Standalone-Windows.zip)).
2. Ekstrak `NexusNote-v1.1-Standalone-Windows.zip` ke folder mana saja.
3. Buka folder `NexusNote` lalu klik dua kali **`NexusNote.exe`** — langsung jalan di semua komputer Windows 10/11 64-bit tanpa perlu memasang Python atau dependensi apa pun *(bisa di-pin ke Taskbar atau Desktop)*.

### Menjalankan dari Source Code (Developer)
```powershell
git clone https://github.com/arfnsan/NexusNote.git
cd NexusNote
python nexusnote.pyw
```
*(Membutuhkan Python 3.11+ dengan `tkinter` bawaan — 0 `pip install`.)*

---

## Fitur Utama

### 1. Multi-Tab di Header (ala Windows 11 Notepad)
- Buka banyak file & catatan sekaligus dalam tab-tab di bagian atas layar.
- Tombol **`+`** (`Ctrl+N`) untuk tab baru, **`×`** (`Ctrl+W`) untuk menutup tab, dan **`Ctrl+Tab`** untuk berpindah antar tab.
- Berbagi instance view yang ringan sehingga membuka banyak tab tetap hemat memori.

### 2. Halaman `00 FILES` — Vault Kartu (ala Google Keep)
- Grid kartu responsif (1–4 kolom mengikuti lebar layar) yang menampilkan cuplikan isi, badge mode, tanggal ubah, dan ukuran file.
- **Klik kiri kartu**: Langsung buka file ke tab dan mode yang sesuai.
- **Ikon `☆`/`★` atau Klik kanan kartu (`⋮`)**:
  - **Sematkan (Pin)** — tampil di seksi paling atas **`★ PINNED`**.
  - **Ekspor (HTML / Word / TXT)...** — ekspor langsung untuk dibagikan ke komputer/HP lain.
  - **Arsipkan / Keluarkan dari Arsip** — pindah antara tab filter **`ACTIVE`** dan **`ARCHIVED`**.
  - **Hapus dari Daftar** atau **Hapus Permanen (Disk)**.

### 3. Ekspor Universal untuk Dibagikan (`EXPORT` / `Ctrl+Shift+X`)
Agar catatanmu bisa langsung dibuka di komputer atau HP orang lain yang **tidak memasang Nexus Note**, klik **`EXPORT`** di toolbar atas (atau klik kanan kartu di `00 FILES`) untuk mengekspor ke:
- **`.html` (Web / Browser — Siap Cetak / PDF)**: Menjaga penuh tampilan Bab, Sub-Bab, perataan kiri/tengah/kanan/rata kanan-kiri, kode, checklist, papan Kanban, dan timeline.
- **`.rtf` (Microsoft Word / WordPad / LibreOffice)**: Dokumen *Rich Text* resmi yang mempertahankan ukuran Bab/Sub-Bab, kutipan, indentasi, dan perataan teks.
- **`.txt` (Teks Polos Bersih)**: Teks UTF-8 bersih tanpa metadata internal, dapat dibuka di Notepad mana saja.
- **`.md` (Markdown Standar)**: Cocok untuk GitHub, Obsidian, dan Notion.

### 4. Lima Mode Catatan Interaktif (`Ctrl+1` – `Ctrl+5`)

| Mode | Pintasan | Tampilan & Fungsi Utama |
| :--- | :---: | :--- |
| **00 FILES** | `Ctrl+E` | Grid kartu *Recent Files*, **Pin (`★`)**, **Arsip**, **Ekspor**, dan pencarian cepat. |
| **01 NOTES** | `Ctrl+1` | Editor dokumen **WYSIWYG murni (tanpa simbol `#` markdown)**: format **BAB / SUB-BAB / SUB 2 / TEKS / QUOTE / CODE**, **4 perataan teks** (`L`, `C`, `R`, `J`), serta **penomoran sub-bab multilevel (`1.` → `1.1.` → `1.1.1.`)** & bullet (`•` / `◦`) otomatis ala MS Word. |
| **02 LIST** | `Ctrl+2` | Checklist interaktif dengan **progress bar energi (`[■■■■■□□□□□]`)**, prioritas (`HIGH / MED / LOW`), filter (`ALL / ACTIVE / DONE`), dan tombol `CLEAR DONE`. |
| **03 BOARD** | `Ctrl+3` | Papan Kanban 3 kolom (**`01 // BACKLOG`**, **`02 // ACTIVE`**, **`03 // DEPLOYED`**) dengan kartu misi yang bisa dipindahkan antar kolom (`< MOVE` / `MOVE >`). |
| **04 LOG** | `Ctrl+4` | Timeline jurnal kronologis vertikal bernode `◈` dengan stempel waktu otomatis dan tag kategori (`INFO`, `WORK`, `IDEA`, `WARN`). |
| **05 CODE** | `Ctrl+5` | Konsol kode monospace (`Cascadia Mono`), *gutter* nomor baris aktif, *auto-indent*, sorotan sintaks ringan, dan `COPY ALL`. |

### 5. Format `.nxnote` & Empat Tema HUD Sci-Fi (`Ctrl+T`)
- Ekstensi **`.nxnote`** otomatis dikaitkan ke `NexusNote.exe` saat aplikasi dijalankan (baik versi source maupun standalone, tanpa hak admin) sehingga klik dua kali file `.nxnote` langsung membukanya kembali pada mode & format WYSIWYG aslinya.
- **4 Tema HUD**: **CYAN** (*Obsidian Cyan*), **AMBER** (*Orbital Amber*), **SIGNAL** (*Signal Emerald*), dan **LAB** (*Titanium Lab* — mode terang).

---

## Pintasan Keyboard

| Pintasan | Aksi |
| :--- | :--- |
| `Ctrl+E` | Buka halaman `00 FILES` (Vault kartu) |
| `Ctrl+1` – `Ctrl+5` | Pindah mode (`NOTES`, `LIST`, `BOARD`, `LOG`, `CODE`) |
| `Ctrl+N` / `Ctrl+W` / `Ctrl+Tab` | Tab baru / Tutup tab aktif / Pindah tab berikutnya |
| `Ctrl+O` / `Ctrl+S` / `Ctrl+Shift+S` | Buka file / Simpan / Simpan sebagai |
| `Ctrl+Shift+X` | **Ekspor** file (HTML / Word RTF / TXT / Markdown) |
| `Ctrl+F` | Cari & Ganti (universal di semua mode & Vault) |
| `Ctrl+Shift+L` / `E` / `R` / `J` | Rata Kiri / Tengah / Kanan / Kanan-Kiri (mode `NOTES`) |
| `Tab` / `Shift+Tab` | Naik/turun level sub-bab (`1.` ↔ `1.1.` ↔ `1.1.1.`) |
| `Ctrl+T` / `Ctrl+B` / `F11` | Ganti tema HUD / Toggle sidebar / Fullscreen |
| `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Perbesar / Perkecil / Reset ukuran font |

---

## Struktur Proyek

```text
NexusNote/
├── NexusNote.exe                          # Launcher native Windows 64-bit (mode source)
├── nexusnote.pyw                          # Shell HUD utama, multi-tab, & asosiasi file Windows
├── views.py                               # 5 mode catatan interaktif (Notes, List, Board, Log, Code)
├── vault.py                               # Halaman 00 FILES (grid kartu Google Keep, Pin & Arsip)
├── exporter.py                            # Mesin ekspor universal (HTML, RTF Word, TXT, Markdown)
├── widgets.py                             # Komponen UI HUD ringan (HudButton, NavItem, ScrollFrame)
├── themes.py                              # 4 palet tema Sci-Fi Profesional
└── releases/
    └── NexusNote-v1.1-Standalone-Windows.zip  # Paket standalone Windows (tanpa perlu Python!)
```
