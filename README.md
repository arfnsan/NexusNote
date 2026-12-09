# ◈ NEXUS // NOTE

Aplikasi catatan desktop lokal bertema **Sci-Fi Modern & Profesional** dengan **5 tampilan mode yang berbeda secara visual dan fungsional** (terinspirasi dari Notion, Obsidian, TickTick, dan Logseq). Dibangun dengan Python 3.14 murni (**0 dependensi eksternal**) + launcher native `NexusNote.exe` (**9 KB**).

## 5 Mode Tampilan Interaktif (`Ctrl+1` – `Ctrl+5`)
1. **01 NOTES (`Ctrl+1`) — Halaman Dokumen** *(gaya Notion / Obsidian)*: Bidang judul besar terpisah, bar format cepat (`H1`, `H2`, `QUOTE`, `CODE`, `DIVIDER`, `DATE`), dan sorotan sintaks ringan.
2. **02 LIST (`Ctrl+2`) — Checklist Interaktif** *(gaya TickTick)*: Progress bar energi tersegmentasi (`[■■■■■□□□□□]`), filter `ALL / ACTIVE / DONE`, prioritas (`HIGH / MED / LOW`), kartu tugas klik-untuk-centang, urutan `↑`, dan tombol `CLEAR DONE`.
3. **03 BOARD (`Ctrl+3`) — Kanban 3 Kolom** *(gaya Notion / Obsidian Kanban)*: Tiga kolom sejajar (`01 // BACKLOG`, `02 // ACTIVE`, `03 // DEPLOYED`) dengan kartu misi yang bisa dipindah antar kolom (`< MOVE` / `MOVE >`) dan input cepat di tiap kolom.
4. **04 LOG (`Ctrl+4`) — Timeline Jurnal Kronologis** *(gaya Logseq / HUD Feed)*: Composer entri cepat (`Ctrl+Enter`) dengan tag kategori (`INFO`, `WORK`, `IDEA`, `WARN`) dan tampilan timeline vertikal bernode `◈` lengkap dengan stempel waktu.
5. **05 CODE (`Ctrl+5`) — Konsol Kode & Raw Source** *(gaya VS Code / Terminal)*: Gutter nomor baris aktif, pemilih bahasa, `WRAP`, `INDENT/DEDENT`, `COPY ALL`, *auto-indent* saat `Enter`, dan sorotan kata kunci/string/angka/komentar.

## 4 Tema HUD Sci-Fi (`Ctrl+T` atau di sidebar kiri)
- **CYAN** (*Obsidian Cyan*) • **AMBER** (*Orbital Amber*) • **SIGNAL** (*Signal Emerald*) • **LAB** (*Titanium Lab* — mode terang)

## Cara Menjalankan & Membuka File Kembali
- Klik dua kali **`NexusNote.exe`** langsung di File Explorer (bisa di-pin ke Taskbar/Desktop).
- Secara default, file disimpan dalam format **`.nxnote`** (teks UTF-8 standar dengan penanda mode asli). Saat `NexusNote.exe` dijalankan, Windows otomatis mengaitkan **`.nxnote`** ke Nexus Note — sehingga klik dua kali file `.nxnote` di File Explorer akan **langsung terbuka kembali di Nexus Note** pada mode yang tepat (bukan di Notepad).
- Daftar **RECENT FILES** di sidebar kiri juga memudahkanmu membuka kembali 5 file terakhir hanya dengan 1 klik.
- Untuk file `.txt` / `.md` yang sudah ada, kamu juga bisa memilih *Klik kanan → Open with → Choose another app → NEXUS // NOTE → Always*.
