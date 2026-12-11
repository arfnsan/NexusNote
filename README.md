# ◈ NEXUS // NOTE

**Aplikasi catatan desktop lokal bertema Sci-Fi Modern & Profesional** — super ringan (**~41 MB RAM**, **0 dependensi eksternal**), mendukung **Multi-Tab** bergaya Windows 11 Notepad, halaman **Recent Files / Pin / Arsip** bergaya kartu Google Keep, serta **5 mode kerja interaktif** yang berbeda tampilan dan fungsinya.

[![Download Windows](https://img.shields.io/badge/Download-NexusNote%20v1.0%20(Windows)-22D3EE?style=for-the-badge&logo=windows&logoColor=06121A)](https://github.com/arfnsan/NexusNote/raw/main/releases/NexusNote-v1.0-Windows.zip)
![Python](https://img.shields.io/badge/Python-3.11%2B%20(Zero%20Deps)-0F172A?style=for-the-badge&logo=python&logoColor=22D3EE)
![RAM](https://img.shields.io/badge/RAM-~41%20MB-10B981?style=for-the-badge)

---

## Unduh & Jalankan (Windows)

### Cara Cepat (File Unduhan Siap Pakai)
1. Klik tombol **[Download NexusNote v1.0 (Windows)](https://github.com/arfnsan/NexusNote/raw/main/releases/NexusNote-v1.0-Windows.zip)** di atas (atau buka folder [`releases/`](releases/NexusNote-v1.0-Windows.zip)).
2. Ekstrak file `NexusNote-v1.0-Windows.zip` ke folder mana saja di komputermu.
3. Klik dua kali **`NexusNote.exe`** — aplikasi langsung terbuka layar penuh tanpa jendela terminal hitam *(bisa di-pin ke Taskbar atau Desktop)*.

> **Kebutuhan Sistem**: Windows 10 / 11 dengan **Python 3.11+** terpasang (pustaka standar `tkinter` bawaan Python — **tidak perlu `pip install`**).

### Menjalankan dari Source Code
```powershell
git clone https://github.com/arfnsan/NexusNote.git
cd NexusNote
.\NexusNote.exe
```
Atau lewat terminal:
```powershell
python nexusnote.pyw
```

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
  - **Sematkan (Pin)** — muncul di seksi paling atas **`★ PINNED`**.
  - **Arsipkan / Keluarkan dari Arsip** — pindah antara tab filter **`ACTIVE`** dan **`ARCHIVED`**.
  - **Hapus dari Daftar** atau **Hapus Permanen (Disk)**.

### 3. Lima Mode Catatan Interaktif (`Ctrl+1` – `Ctrl+5`)

| Mode | Pintasan | Tampilan & Fungsi Utama |
| :--- | :---: | :--- |
| **00 FILES** | `Ctrl+E` | Grid kartu *Recent Files*, **Pin (`★`)**, **Arsip**, dan pencarian cepat. |
| **01 NOTES** | `Ctrl+1` | Editor dokumen **WYSIWYG murni (tanpa simbol `#` markdown)**: format **BAB / SUB-BAB / SUB 2 / TEKS / QUOTE / CODE**, **4 perataan teks** (`L`, `C`, `R`, `J`), serta **penomoran sub-bab multilevel (`1.` → `1.1.` → `1.1.1.`)** & bullet (`•` / `◦`) otomatis ala MS Word. |
| **02 LIST** | `Ctrl+2` | Checklist interaktif dengan **progress bar energi (`[■■■■■□□□□□]`)**, prioritas (`HIGH / MED / LOW`), filter (`ALL / ACTIVE / DONE`), dan tombol `CLEAR DONE`. |
| **03 BOARD** | `Ctrl+3` | Papan Kanban 3 kolom (**`01 // BACKLOG`**, **`02 // ACTIVE`**, **`03 // DEPLOYED`**) dengan kartu misi yang bisa dipindahkan antar kolom (`< MOVE` / `MOVE >`). |
| **04 LOG** | `Ctrl+4` | Timeline jurnal kronologis vertikal bernode `◈` dengan stempel waktu otomatis dan tag kategori (`INFO`, `WORK`, `IDEA`, `WARN`). |
| **05 CODE** | `Ctrl+5` | Konsol kode monospace (`Cascadia Mono`), *gutter* nomor baris aktif, *auto-indent*, sorotan sintaks ringan, dan `COPY ALL`. |

### 4. Format `.nxnote` Otomatis Terbuka di Nexus Note
- Saat `NexusNote.exe` dijalankan, ekstensi **`.nxnote`** otomatis dikaitkan ke **NEXUS // NOTE** di Windows (level user, tanpa hak admin) lengkap dengan ikon sci-fi.
- Klik dua kali file `.nxnote` hasil simpanan di File Explorer akan langsung membukanya kembali di Nexus Note pada mode dan format WYSIWYG aslinya.
- Tetap mendukung simpan/buka file lokal standar (`.txt`, `.md`, `.log`, `.py`, `.js`, `.json`, dll.).

### 5. Empat Tema HUD Sci-Fi (`Ctrl+T`)
- **CYAN** (*Obsidian Cyan*) — gelap futuristik beraksen cyan presisi
- **AMBER** (*Orbital Amber*) — kokpit gelap beraksen amber hangat
- **SIGNAL** (*Signal Emerald*) — telemetri gelap beraksen emerald
- **LAB** (*Titanium Lab*) — mode terang laboratorium modern

---

## Pintasan Keyboard

| Pintasan | Aksi |
| :--- | :--- |
| `Ctrl+E` | Buka halaman `00 FILES` (Vault kartu) |
| `Ctrl+1` – `Ctrl+5` | Pindah mode (`NOTES`, `LIST`, `BOARD`, `LOG`, `CODE`) |
| `Ctrl+N` / `Ctrl+W` / `Ctrl+Tab` | Tab baru / Tutup tab aktif / Pindah tab berikutnya |
| `Ctrl+O` / `Ctrl+S` / `Ctrl+Shift+S` | Buka file / Simpan / Simpan sebagai |
| `Ctrl+F` | Cari & Ganti (universal di semua mode & Vault) |
| `Ctrl+Shift+L` / `E` / `R` / `J` | Rata Kiri / Tengah / Kanan / Kanan-Kiri (mode `NOTES`) |
| `Tab` / `Shift+Tab` | Naik/turun level sub-bab (`1.` ↔ `1.1.` ↔ `1.1.1.`) |
| `Ctrl+T` / `Ctrl+B` / `F11` | Ganti tema HUD / Toggle sidebar / Fullscreen |
| `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Perbesar / Perkecil / Reset ukuran font |

---

## Struktur Proyek

```text
NexusNote/
├── NexusNote.exe                 # Launcher native Windows 64-bit (9 KB, tanpa terminal)
├── nexusnote.pyw                 # Shell HUD utama, multi-tab, & asosiasi file Windows
├── views.py                      # 5 mode catatan interaktif (Notes, List, Board, Log, Code)
├── vault.py                      # Halaman 00 FILES (grid kartu Google Keep, Pin & Arsip)
├── widgets.py                    # Komponen UI HUD ringan (HudButton, NavItem, ScrollFrame)
├── themes.py                     # 4 palet tema Sci-Fi Profesional
└── releases/
    └── NexusNote-v1.0-Windows.zip  # Paket unduhan siap pakai untuk Windows
```
