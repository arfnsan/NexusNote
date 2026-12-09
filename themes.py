"""Tema Sci-Fi Modern & Profesional untuk Nexus Note."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Theme:
    key: str
    name: str
    code: str          # Label pendek di HUD switcher
    bg: str            # Latar utama jendela
    chrome: str        # Panel sidebar, header, footer
    surface: str       # Latar area kerja utama
    surface_alt: str   # Latar kartu / tombol / input / gutter
    ink: str           # Teks utama
    muted: str         # Teks sekunder / komentar / nomor baris
    border: str        # Garis hairline 1px
    accent: str        # Warna aksen HUD utama
    accent_dim: str    # Latar aktif / hover halus
    accent_fg: str     # Teks kontras di atas warna aksen
    select_bg: str     # Blok teks terpilih
    select_fg: str
    match_bg: str      # Sorotan hasil pencarian
    string_fg: str     # Warna aksen sekunder
    ok: str            # Status selesai / info sukses
    warn: str          # Prioritas sedang / peringatan
    danger: str        # Prioritas tinggi / kritis
    is_dark: bool = True


THEMES: dict[str, Theme] = {
    "cyan": Theme(
        key="cyan",
        name="Obsidian Cyan",
        code="CYAN",
        bg="#070B11",
        chrome="#0C121C",
        surface="#101826",
        surface_alt="#162133",
        ink="#E6EDF7",
        muted="#6E829E",
        border="#1E2D44",
        accent="#22D3EE",
        accent_dim="#112E3F",
        accent_fg="#06121A",
        select_bg="#164E63",
        select_fg="#F0FDFF",
        match_bg="#0891B2",
        string_fg="#7DD3FC",
        ok="#34D399",
        warn="#FBBF24",
        danger="#FB7185",
    ),
    "amber": Theme(
        key="amber",
        name="Orbital Amber",
        code="AMBER",
        bg="#0A0C10",
        chrome="#10141B",
        surface="#141922",
        surface_alt="#1C2330",
        ink="#ECEFF4",
        muted="#7C879B",
        border="#273042",
        accent="#F59E0B",
        accent_dim="#332410",
        accent_fg="#140D02",
        select_bg="#78350F",
        select_fg="#FEF3C7",
        match_bg="#D97706",
        string_fg="#FCD34D",
        ok="#34D399",
        warn="#F59E0B",
        danger="#F87171",
    ),
    "emerald": Theme(
        key="emerald",
        name="Signal Emerald",
        code="SIGNAL",
        bg="#070D0C",
        chrome="#0C1514",
        surface="#101C1A",
        surface_alt="#172825",
        ink="#E4F2EE",
        muted="#6B8B82",
        border="#1F3631",
        accent="#10B981",
        accent_dim="#0E2E25",
        accent_fg="#031610",
        select_bg="#065F46",
        select_fg="#ECFDF5",
        match_bg="#059669",
        string_fg="#6EE7B7",
        ok="#34D399",
        warn="#FBBF24",
        danger="#FB7185",
    ),
    "titanium": Theme(
        key="titanium",
        name="Titanium Lab",
        code="LAB",
        bg="#E6EDF5",
        chrome="#EFF4F9",
        surface="#FAFBFD",
        surface_alt="#E2E8F0",
        ink="#0F172A",
        muted="#64748B",
        border="#CBD5E1",
        accent="#0284C7",
        accent_dim="#DCEEFF",
        accent_fg="#F8FAFC",
        select_bg="#BAE6FD",
        select_fg="#0C4A6E",
        match_bg="#38BDF8",
        string_fg="#0369A1",
        ok="#059669",
        warn="#D97706",
        danger="#E11D48",
        is_dark=False,
    ),
}

THEME_ORDER: tuple[str, ...] = tuple(THEMES.keys())
