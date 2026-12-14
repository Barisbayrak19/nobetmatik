"""
UI Teması ve Stil Tanımları (Apple Human Interface & Modern Slate/Tailwind Tasarım Sistemi)
Yüksek kontrastlı, net ve modern arayüz standartları:
- Zemin ve Kartlar: Slate-100 Canvas (#F1F5F9) & Saf Beyaz Kartlar (#FFFFFF)
- Aksiyon Renkleri: Canlı Mavi (#2563EB), Zümrüt Yeşili (#059669), Amber (#D97706), Kırmızı (#DC2626)
- Tipografi: Derin Antrasit-Siyah (#0F172A) & Okunaklı İkincil Metin (#475569)
- Kenarlıklar: Net Slate-300 (#CBD5E1) 1px belirgin sınırlar ve squircle köşe yarıçapları
"""
import tkinter as tk
from tkinter import ttk
from typing import Dict, Optional


def to_title_case(text: str) -> str:
    """Türkçe karakterleri gözeterek metni Başlık Düzeni (Title Case) formatına dönüştürür."""
    if not text:
        return ""
    words = text.strip().split()
    result = []
    for w in words:
        if not w:
            continue
        first = w[0].replace("i", "İ").replace("ı", "I").upper()
        rest = w[1:].replace("I", "ı").replace("İ", "i").lower()
        result.append(first + rest)
    return " ".join(result)


THEMES: Dict[str, Dict[str, str]] = {
    "light": {
        "canvas_bg": "#F1F5F9",
        "surface": "#FFFFFF",
        "surface_subtle": "#F8FAFC",
        "surface_hover": "#F1F5F9",
        "border": "#CBD5E1",
        "border_subtle": "#E2E8F0",
        "border_strong": "#94A3B8",
        "text_primary": "#0F172A",
        "text_secondary": "#334155",
        "text_muted": "#64748B",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_soft": "#EFF6FF",
        "accent_soft_hover": "#DBEAFE",
        "accent_soft_border": "#BFDBFE",
        "accent_soft_text": "#1D4ED8",
        "success": "#059669",
        "success_hover": "#047857",
        "success_soft": "#ECFDF5",
        "success_soft_border": "#34D399",
        "success_text": "#047857",
        "success_pill_bg": "#D1FAE5",
        "success_pill_hover": "#A7F3D0",
        "success_pill_text": "#047857",
        "warning": "#D97706",
        "warning_soft": "#FEF3C7",
        "warning_soft_hover": "#FDE68A",
        "warning_border": "#D97706",
        "warning_text": "#B45309",
        "danger": "#DC2626",
        "danger_soft": "#FEE2E2",
        "danger_soft_hover": "#FCA5A5",
        "danger_border": "#EF4444",
        "danger_text": "#DC2626",
        "fixed_bg": "#FEF3C7",
        "fixed_border": "#D97706",
        "fixed_badge_bg": "#FFF8ED",
        "fixed_badge_border": "#F59E0B",
        "fixed_badge_text": "#B45309",
        "today_bg": "#F0FDF4",
        "today_hover_bg": "#E6FAF0",
        "today_border": "#34D399",
        "today_day_bg": "#ECFDF5",
        "today_day_border": "#059669",
        "today_day_text": "#065F46",
        "today_date_text": "#047857",
        "closed_bg": "#E2E8F0",
        "closed_inner_bg": "#E2E8F0",
        "closed_border": "#94A3B8",
        "closed_inner_border": "#CBD5E1",
        "closed_text": "#475569",
        "badge_free_bg": "#F1F5F9",
        "badge_free_text": "#1E293B",
        "cell_empty_bg": "#F8FAFC",
        "cell_empty_border": "#CBD5E1",
        "cell_empty_text": "#2563EB",
        "cell_selected_bg": "#EFF6FF",
        "cell_selected_border": "#2563EB",
        "header_bg": "#FFFFFF",
        "header_text": "#0F172A",
        "sidebar_bg": "#FFFFFF",
        "sidebar_border": "#E2E8F0",
        "sidebar_text": "#0F172A",
        "sidebar_muted": "#64748B",
        "sidebar_hover": "#F1F5F9",
        "sidebar_div": "#E2E8F0",
        "sidebar_year_bg": "#F1F5F9",
        "table_header_bg": "#1E293B",
        "table_header_text": "#FFFFFF",
        "pill_neutral_bg": "#F1F5F9",
        "pill_neutral_hover": "#E2E8F0",
        "pill_neutral_text": "#0F172A",
        "loc_floor_accent": "#3B82F6",
        "loc_yard_accent": "#10B981",
        "loc_special_accent": "#8B5CF6",
    },
    "dark": {
        "canvas_bg": "#0F172A",
        "surface": "#1E293B",
        "surface_subtle": "#172033",
        "surface_hover": "#273549",
        "border": "#334155",
        "border_subtle": "#273549",
        "border_strong": "#475569",
        "text_primary": "#F1F5F9",
        "text_secondary": "#CBD5E1",
        "text_muted": "#94A3B8",
        "accent": "#3B82F6",
        "accent_hover": "#2563EB",
        "accent_soft": "#172554",
        "accent_soft_hover": "#1E3A8A",
        "accent_soft_border": "#1D4ED8",
        "accent_soft_text": "#93C5FD",
        "success": "#10B981",
        "success_hover": "#059669",
        "success_soft": "#0D2E25",
        "success_soft_border": "#10B981",
        "success_text": "#6EE7B7",
        "success_pill_bg": "#064E3B",
        "success_pill_hover": "#065F46",
        "success_pill_text": "#6EE7B7",
        "warning": "#F59E0B",
        "warning_soft": "#451A03",
        "warning_soft_hover": "#78350F",
        "warning_border": "#F59E0B",
        "warning_text": "#FCD34D",
        "danger": "#EF4444",
        "danger_soft": "#450A0A",
        "danger_soft_hover": "#7F1D1D",
        "danger_border": "#EF4444",
        "danger_text": "#FCA5A5",
        "fixed_bg": "#3B2A0C",
        "fixed_border": "#F59E0B",
        "fixed_badge_bg": "#451A03",
        "fixed_badge_border": "#F59E0B",
        "fixed_badge_text": "#FCD34D",
        "today_bg": "#0D2E25",
        "today_hover_bg": "#113B2F",
        "today_border": "#10B981",
        "today_day_bg": "#0D2E25",
        "today_day_border": "#10B981",
        "today_day_text": "#6EE7B7",
        "today_date_text": "#34D399",
        "closed_bg": "#111827",
        "closed_inner_bg": "#1E293B",
        "closed_border": "#334155",
        "closed_inner_border": "#334155",
        "closed_text": "#94A3B8",
        "badge_free_bg": "#273549",
        "badge_free_text": "#CBD5E1",
        "cell_empty_bg": "#172033",
        "cell_empty_border": "#334155",
        "cell_empty_text": "#60A5FA",
        "cell_selected_bg": "#172554",
        "cell_selected_border": "#3B82F6",
        "header_bg": "#1E293B",
        "header_text": "#F1F5F9",
        "sidebar_bg": "#18181B",
        "sidebar_border": "#27272A",
        "sidebar_text": "#F4F4F5",
        "sidebar_muted": "#A1A1AA",
        "sidebar_hover": "#27272A",
        "sidebar_div": "#27272A",
        "sidebar_year_bg": "#27272A",
        "table_header_bg": "#0F172A",
        "table_header_text": "#F1F5F9",
        "pill_neutral_bg": "#273549",
        "pill_neutral_hover": "#334155",
        "pill_neutral_text": "#E2E8F0",
        "loc_floor_accent": "#60A5FA",
        "loc_yard_accent": "#34D399",
        "loc_special_accent": "#A78BFA",
    },
}

CURRENT_THEME_MODE: str = "light"


def get_theme_mode() -> str:
    return CURRENT_THEME_MODE if CURRENT_THEME_MODE in THEMES else "light"


def tok(name: str, mode: Optional[str] = None) -> str:
    """Aktif temadaki semantik renk tokenını döner."""
    m = mode if mode in THEMES else get_theme_mode()
    palette = THEMES.get(m, THEMES["light"])
    return palette.get(name, THEMES["light"].get(name, "#0F172A"))


def set_app_theme(mode: str, root=None, db=None) -> str:
    """Uygulama genel Açık/Koyu temasını değiştirir, CTk ve ttk stillerini günceller."""
    global CURRENT_THEME_MODE
    if db is not None:
        load_theme_settings(db)
    normalized = "dark" if str(mode).strip().lower() == "dark" else "light"
    CURRENT_THEME_MODE = normalized
    try:
        import customtkinter as ctk
        ctk.set_appearance_mode(normalized)
    except Exception:
        pass
    if root is not None:
        setup_styles(root, db=None)
    return normalized


_LIGHT_TO_DARK_BG: Dict[str, str] = {
    "#F1F5F9": "#0F172A",
    "#FFFFFF": "#1E293B",
    "#FFF": "#1E293B",
    "#F8FAFC": "#172033",
    "#F5F5F7": "#172033",
    "#FAFAFA": "#172033",
    "#E2E8F0": "#273549",
    "#E5E5EA": "#273549",
    "#CBD5E1": "#334155",
    "#EFF6FF": "#172554",
    "#EBF5FF": "#172554",
    "#DBEAFE": "#1E3A8A",
    "#ECFDF5": "#0D2E25",
    "#F0FDF4": "#0D2E25",
    "#D1FAE5": "#064E3B",
    "#FEF3C7": "#451A03",
    "#FFFBEB": "#451A03",
    "#FFF8ED": "#451A03",
    "#FEE2E2": "#450A0A",
    "#FEF2F2": "#450A0A",
}

_LIGHT_TO_DARK_BORDER: Dict[str, str] = {
    "#CBD5E1": "#334155",
    "#E2E8F0": "#273549",
    "#E5E5EA": "#334155",
    "#94A3B8": "#475569",
    "#BFDBFE": "#1D4ED8",
    "#BAE6FD": "#1D4ED8",
    "#BBF7D0": "#059669",
    "#A7F3D0": "#059669",
    "#FCD34D": "#D97706",
    "#FDE68A": "#D97706",
    "#FCA5A5": "#DC2626",
}

_LIGHT_TO_DARK_TEXT: Dict[str, str] = {
    "#0F172A": "#F1F5F9",
    "#1E293B": "#F1F5F9",
    "#1D1D1F": "#F1F5F9",
    "#334155": "#CBD5E1",
    "#475569": "#CBD5E1",
    "#64748B": "#94A3B8",
    "#86868B": "#94A3B8",
    "#1D4ED8": "#93C5FD",
    "#1E40AF": "#93C5FD",
    "#0369A1": "#7DD3FC",
    "#047857": "#6EE7B7",
    "#065F46": "#6EE7B7",
    "#166534": "#6EE7B7",
    "#15803D": "#6EE7B7",
    "#B45309": "#FCD34D",
    "#92400E": "#FCD34D",
    "#DC2626": "#FCA5A5",
}


def _norm_hex(val) -> str:
    if isinstance(val, (tuple, list)) and val:
        val = val[0]
    if not isinstance(val, str):
        return ""
    s = val.strip().upper()
    return s if s.startswith("#") else ""


def _apply_theme_to_single_widget(widget, mode: str) -> None:
    if mode == "light":
        orig = getattr(widget, "_orig_light_theme", None)
        if orig:
            try:
                widget.configure(**orig)
            except Exception:
                for k, v in orig.items():
                    try:
                        widget.configure(**{k: v})
                    except Exception:
                        pass
            try:
                delattr(widget, "_orig_light_theme")
            except Exception:
                widget._orig_light_theme = None
        return

    # Dark mode
    if not isinstance(widget, tk.Misc):
        return
    try:
        is_ctk = any(getattr(cls, "__module__", "").startswith("customtkinter") for cls in widget.__class__.__mro__)
    except Exception:
        is_ctk = False

    updates = {}
    saved_orig = getattr(widget, "_orig_light_theme", None)
    if saved_orig is None:
        saved_orig = {}

    if is_ctk:
        attr_maps = (
            ("fg_color", _LIGHT_TO_DARK_BG),
            ("bg_color", _LIGHT_TO_DARK_BG),
            ("hover_color", _LIGHT_TO_DARK_BG),
            ("border_color", _LIGHT_TO_DARK_BORDER),
            ("text_color", _LIGHT_TO_DARK_TEXT),
            ("button_color", _LIGHT_TO_DARK_BORDER),
            ("button_hover_color", _LIGHT_TO_DARK_BORDER),
        )
        for attr, cmap in attr_maps:
            try:
                cur = widget.cget(attr)
            except Exception:
                continue
            hx = _norm_hex(cur)
            if hx and hx in cmap:
                if attr not in saved_orig:
                    saved_orig[attr] = cur
                updates[attr] = cmap[hx]
    else:
        # Klasik Tk widget'lar (ttk haric — ttk SetupStyles üzerinden temalanır)
        if not isinstance(widget, ttk.Widget):
            for attr, cmap in (
                ("bg", _LIGHT_TO_DARK_BG),
                ("highlightbackground", _LIGHT_TO_DARK_BORDER),
                ("fg", _LIGHT_TO_DARK_TEXT),
            ):
                try:
                    cur = widget.cget(attr)
                except Exception:
                    continue
                hx = _norm_hex(cur)
                if hx and hx in cmap:
                    if attr not in saved_orig:
                        saved_orig[attr] = cur
                    updates[attr] = cmap[hx]

    if updates:
        widget._orig_light_theme = saved_orig
        try:
            widget.configure(**updates)
        except Exception:
            for k, v in updates.items():
                try:
                    widget.configure(**{k: v})
                except Exception:
                    pass


def apply_theme_to_widget_tree(root_widget, mode: Optional[str] = None) -> None:
    """
    Özel `apply_theme()` metodu olmayan alt sayfalar ve modallar için tüm widget ağacını
    kayıpsız biçimde Açık/Koyu temaya geçirir.
    """
    if root_widget is None:
        return
    m = "dark" if (mode or get_theme_mode()) == "dark" else "light"

    if hasattr(root_widget, "apply_theme") and callable(root_widget.apply_theme):
        try:
            root_widget.apply_theme()
            return
        except Exception:
            pass

    stack = [root_widget]
    visited = set()
    while stack:
        w = stack.pop()
        wid = id(w)
        if wid in visited:
            continue
        visited.add(wid)

        if w is not root_widget and hasattr(w, "apply_theme") and callable(w.apply_theme):
            try:
                w.apply_theme()
            except Exception:
                pass
            continue

        _apply_theme_to_single_widget(w, m)
        try:
            children = w.winfo_children()
        except Exception:
            children = []
        for child in children:
            stack.append(child)

# --- APPLE macOS RENK PALETİ (APPLE HUMAN INTERFACE GUIDELINES) ---
COLOR_BG = "#F1F5F9"             # Modern Slate-100 Canvas (Beyaz kartlarla yüksek kontrast)
COLOR_CARD = "#FFFFFF"           # Pure White kart yüzeyleri
COLOR_CARD_HOVER = "#F8FAFC"     # Hafif kart hover vurgusu
COLOR_CARD_SECONDARY = "#F8FAFC" # İkincil hafif pastel kart zemini
COLOR_PRIMARY = "#2563EB"        # Canlı ve güven veren aksiyon mavisi (Tailwind Blue-600)
COLOR_PRIMARY_HOVER = "#1D4ED8"  # Blue Hover
COLOR_PRIMARY_ACTIVE = "#1E40AF" # Blue Active
COLOR_SECONDARY = "#6366F1"      # Indigo Modern Aksan
COLOR_SUCCESS = "#059669"        # Canlı zümrüt onay / kayıt yeşili (Emerald-600)
COLOR_SUCCESS_HOVER = "#047857"  # Green Hover
COLOR_WARNING = "#D97706"        # Amber: Sabit nöbet ve dikkat uyarısı
COLOR_DANGER = "#DC2626"         # Red: Net silme ve eksik uyarısı
COLOR_BORDER = "#CBD5E1"         # Slate-300: Belirgin, net 1px sınır (asla kaybolmaz)
COLOR_BORDER_STRONG = "#94A3B8"  # Slate-400: Güçlü, net vurgu sınırı
COLOR_TEXT_MAIN = "#0F172A"      # Slate-900: Derin siyah-antrasit yüksek kontrastlı tipografi
COLOR_TEXT_MUTED = "#475569"     # Slate-600: Net, okunaklı ikincil açıklamalar
COLOR_TEXT_TERTIARY = "#64748B"  # Slate-500: Üçüncül etiketler
COLOR_HEADER_BG = "#FFFFFF"      # Saf Beyaz Toolbar
COLOR_HEADER_NAVY = "#0F172A"    # Dark Graphite
COLOR_HEADER_DAY_BG = "#F1F5F9"  # Gün sütunu açık gri-mavi zemin
COLOR_HEADER_DAY_TXT = "#0F172A" # Gün sütunu yazı rengi
COLOR_HEADER_TEXT = "#0F172A"

# macOS Pencere Trafik Işıkları (Traffic Lights)
COLOR_TRAFFIC_RED = "#FF5F56"
COLOR_TRAFFIC_YELLOW = "#FFBD2E"
COLOR_TRAFFIC_GREEN = "#27C93F"

# --- DÜĞME VE KART TASARIM SİSTEMİ (APPLE HIG / TAILWIND DESIGN SYSTEM) ---
BTN_RADIUS = 10                  # macOS Standart düğme köşe yuvarlatma (10 px)
CARD_RADIUS = 12                 # macOS Standart kart köşe yuvarlatma (12-14 px)
RADIUS_XS = 4                    # Mikro rozetler, status pill
RADIUS_SM = 6                    # Giriş kutuları, etiket kapsülleri
RADIUS_MD = 8                    # Butonlar, işlem düğmeleri
RADIUS_LG = 10                   # Çizelge hücreleri, panel kartları
RADIUS_XL = 12                   # Modallar, ana konteynerler

# 1. Primary Dark (macOS Koyu Buton: + Nöbet Ekle, Yayınla)
COLOR_BTN_PRIMARY_DARK_BG = "#1D1D1F"
COLOR_BTN_PRIMARY_DARK_HOVER = "#2D2D2F"
COLOR_BTN_PRIMARY_DARK_ACTIVE = "#000000"
COLOR_BTN_PRIMARY_DARK_TEXT = "#FFFFFF"

# 2. Primary Blue (Apple System Blue Aksiyon Butonları)
COLOR_BTN_BLUE_BG = "#007AFF"
COLOR_BTN_BLUE_HOVER = "#0062D2"
COLOR_BTN_BLUE_ACTIVE = "#004CB3"
COLOR_BTN_BLUE_TEXT = "#FFFFFF"

# 3. Secondary / Outline (Apple Beyaz Kart Butonlar)
COLOR_BTN_SECONDARY_BG = "#FFFFFF"
COLOR_BTN_SECONDARY_BORDER = "#CBD5E1"
COLOR_BTN_SECONDARY_HOVER = "#F1F5F9"
COLOR_BTN_SECONDARY_HOVER_BORDER = "#2563EB"
COLOR_BTN_SECONDARY_ACTIVE = "#E2E8F0"
COLOR_BTN_SECONDARY_TEXT = "#0F172A"

# 4. Success (Apple Green: ✓ Onayla)
COLOR_BTN_SUCCESS_BG = "#34C759"
COLOR_BTN_SUCCESS_HOVER = "#28A745"
COLOR_BTN_SUCCESS_ACTIVE = "#208637"
COLOR_BTN_SUCCESS_TEXT = "#FFFFFF"

# 5. Danger (Apple Red: ✕ Reddet / Sil)
COLOR_BTN_DANGER_BG = "#FF3B30"
COLOR_BTN_DANGER_HOVER = "#D72C23"
COLOR_BTN_DANGER_ACTIVE = "#B5221B"
COLOR_BTN_DANGER_TEXT = "#FFFFFF"

# 6. Warning / Pending (Apple Orange: ⏱ Beklemede)
COLOR_BTN_WARNING_BG = "#FF9500"
COLOR_BTN_WARNING_HOVER = "#E08300"
COLOR_BTN_WARNING_ACTIVE = "#C27100"
COLOR_BTN_WARNING_TEXT = "#FFFFFF"

# 7. Soft Tinted Pills (Pastel Apple Rozet & Butonlar)
COLOR_BTN_SOFT_BLUE_BG = "#EBF5FF"
COLOR_BTN_SOFT_BLUE_HOVER = "#D0E7FF"
COLOR_BTN_SOFT_BLUE_TEXT = "#007AFF"

COLOR_BTN_SOFT_EMERALD_BG = "#E8F8EE"
COLOR_BTN_SOFT_EMERALD_HOVER = "#D1F2DD"
COLOR_BTN_SOFT_EMERALD_TEXT = "#1E7E34"

# 8. Disabled State (Pasif Butonlar)
COLOR_BTN_DISABLED_BG = "#F5F5F7"
COLOR_BTN_DISABLED_BORDER = "#E5E5EA"
COLOR_BTN_DISABLED_TEXT = "#A1A1A6"

# Hücre Durum Renkleri (macOS Numbers / Calendar Temiz Stil)
COLOR_CELL_BG = "#FFFFFF"            # Normal görev: Saf beyaz kart
COLOR_CELL_EMPTY = "#F8FAFC"         # Boş slot: Hafif kontrastlı açık zemin
COLOR_CELL_EMPTY_BORDER = "#CBD5E1"  # Boş slot: Belirgin, net sınır
COLOR_CELL_EMPTY_TXT = "#2563EB"     # Boş slot: Canlı davetkar mavi yazı
COLOR_FIXED = "#FEF3C7"              # Sabit nöbet: Amber pastel
COLOR_FIXED_BORDER = "#D97706"       # Sabit nöbet: Amber net sınır
COLOR_CELL_HOVER = "#F1F5F9"         # Fare üzerine gelince yumuşak hover
COLOR_CELL_DRAG = "#DBEAFE"          # Light Blue Glow
COLOR_CELL_SELECTED = "#EFF6FF"      # Seçili hücre: Hafif mavi zemin
COLOR_CELL_SELECTED_BORDER = "#2563EB" # Seçili hücre: Canlı mavi sınır

# Durum Rozet Renkleri (Apple Pastel Rozetler)
COLOR_BADGE_FREE = "#F1F5F9"         # Nötr gri-mavi zemin
COLOR_BADGE_FREE_TXT = "#334155"     # Okunaklı koyu metin
COLOR_BADGE_FREE_BORDER = "#CBD5E1"  # Net sınır
COLOR_BADGE_FIXED = "#FEF3C7"
COLOR_BADGE_FIXED_TXT = "#92400E"
COLOR_BADGE_EMPTY = "#FEE2E2"
COLOR_BADGE_EMPTY_TXT = "#DC2626"

# macOS Pro Dark Sidebar Renkleri
COLOR_SIDEBAR_BG = "#18181B"          # Apple Dark Slate / macOS Sidebar (#18181B)
COLOR_SIDEBAR_HOVER = "#27272A"       # Sidebar hover
COLOR_SIDEBAR_ACTIVE = "#007AFF"      # Sidebar aktif Apple Blue
COLOR_SIDEBAR_TEXT = "#F4F4F5"        # Okunaklı açık metin
COLOR_SIDEBAR_MUTED = "#A1A1AA"       # İkincil soluk gri metin

# Spacing / Boşluk Ölçeği (4, 8, 12, 16, 24 px)
SPACING_XS = 4
SPACING_SM = 8
SPACING_MD = 12
SPACING_LG = 16
SPACING_XL = 24

# Tipografi Hiyerarşisi (Apple Optik Boyutlandırma)
FONT_FAMILY = "Segoe UI Variable Text"
FONT_SIZE_PAGE_TITLE = 18        # Sayfa başlığı (18 px bold)
FONT_SIZE_SECTION_TITLE = 15     # Bölüm başlıkları (15 px bold)
FONT_SIZE_TEACHER = 15           # Öğretmen adı (15 px bold net görünüm)
FONT_SIZE_HEADER = 13            # Tablo kat ve gün başlıkları (13 px bold)
FONT_SIZE_BODY = 13              # Genel gövde yazısı (13 px)
FONT_SIZE_SECONDARY = 12         # İkincil / Branş / Açıklama (12 px)
FONT_SIZE_SMALL = 11             # Küçük etiket / Boş ders (11 px)
FONT_SIZE_KPI_VALUE = 22         # KPI büyük rakam (22 px bold)
FONT_SIZE_BASE = 10
FONT_SIZE_UI = 13
FONT_WEIGHT_TEACHER = "bold"     # Öğretmen adı kalınlık ('bold' veya 'normal')
FONT_SCALE_PRESET = "Standart (%100 - Önerilen)"

# Kullanıcı Dostu Hızlı Boyut Önayarları (Presets)
FONT_PRESETS = {
    "Standart (%100 - Önerilen)": {
        "teacher": 15,
        "secondary": 12,
        "header": 13,
        "ui": 13,
        "title": 18,
        "section": 15,
        "kpi": 22,
        "weight": "bold"
    },
    "Büyük (%115 - Rahat Okuma)": {
        "teacher": 16,
        "secondary": 13,
        "header": 14,
        "ui": 14,
        "title": 20,
        "section": 16,
        "kpi": 24,
        "weight": "bold"
    },
    "Çok Büyük (%130 - Geniş Ekran)": {
        "teacher": 18,
        "secondary": 14,
        "header": 15,
        "ui": 15,
        "title": 22,
        "section": 17,
        "kpi": 26,
        "weight": "bold"
    },
    "Kompakt (%90 - Küçük Ekran)": {
        "teacher": 13,
        "secondary": 11,
        "header": 12,
        "ui": 12,
        "title": 16,
        "section": 14,
        "kpi": 20,
        "weight": "bold"
    }
}

# Tablo Ayırıcı Çizgi ve Hücre Ayarları (Grid Borders)
GRID_BORDER_COLOR = "#CBD5E1"    # İnce (1 px) açık gri-mavi çizgi (#CBD5E1)
GRID_BORDER_WIDTH = 0
GRID_RELIEF = "flat"
GRID_CELL_RADIUS = 8             # Yuvarlatılmış köşe yarıçapı (~6 px, daha net ve belirgin köşe hatları)
GRID_CELL_GAP = 6                # Hücre arası boşluk (6-8 px)

def load_theme_settings(db=None):
    """Veritabanından tüm sistem yazı tipi, boyut ve tablo çizgisi tercihlerini yükler."""
    global FONT_FAMILY, FONT_SIZE_BASE, FONT_SIZE_UI, FONT_SIZE_TEACHER, FONT_SIZE_SECONDARY
    global FONT_SIZE_HEADER, FONT_SIZE_PAGE_TITLE, FONT_SIZE_SECTION_TITLE, FONT_SIZE_BODY
    global FONT_SIZE_SMALL, FONT_SIZE_KPI_VALUE, FONT_WEIGHT_TEACHER, FONT_SCALE_PRESET
    global GRID_BORDER_COLOR, GRID_BORDER_WIDTH, GRID_RELIEF, GRID_CELL_RADIUS, COLOR_CELL_EMPTY_BORDER
    global CURRENT_THEME_MODE
    if db:
        try:
            saved_theme = db.get_setting("app_theme", "light")
            CURRENT_THEME_MODE = "dark" if str(saved_theme).strip().lower() == "dark" else "light"
            fam = db.get_setting("font_family", "Segoe UI")
            if fam:
                FONT_FAMILY = fam

            FONT_SCALE_PRESET = db.get_setting("font_scale_preset", "Standart (%100 - Önerilen)")

            teacher_sz = db.get_setting("font_size_teacher", "")
            if not teacher_sz:
                old_sz = db.get_setting("font_size", "15")
                teacher_sz = old_sz if (old_sz and old_sz.isdigit() and int(old_sz) >= 14) else "15"
            val_t = int(teacher_sz) if teacher_sz.isdigit() else 15
            if val_t == 12:
                val_t = 15  # Eski 12px varsayılanını otomatik net 15px'e yükselt
            FONT_SIZE_TEACHER = max(12, min(24, val_t))

            sec_sz = db.get_setting("font_size_secondary", "12")
            if sec_sz and sec_sz.isdigit():
                val_s = int(sec_sz)
                if val_s <= 10:
                    val_s = 12
                FONT_SIZE_SECONDARY = max(11, min(18, val_s))

            hdr_sz = db.get_setting("font_size_header", "13")
            if hdr_sz and hdr_sz.isdigit():
                val_h = int(hdr_sz)
                if val_h <= 11:
                    val_h = 13
                FONT_SIZE_HEADER = max(11, min(20, val_h))

            ui_size_str = db.get_setting("ui_font_size", "13")
            if ui_size_str and ui_size_str.isdigit():
                val_u = int(ui_size_str)
                if val_u <= 11:
                    val_u = 13
                FONT_SIZE_UI = max(11, min(18, val_u))

            title_sz = db.get_setting("font_size_page_title", "18")
            if title_sz and title_sz.isdigit():
                FONT_SIZE_PAGE_TITLE = max(14, min(28, int(title_sz)))

            sec_title_sz = db.get_setting("font_size_section_title", "15")
            if sec_title_sz and sec_title_sz.isdigit():
                FONT_SIZE_SECTION_TITLE = max(12, min(24, int(sec_title_sz)))

            kpi_sz = db.get_setting("font_size_kpi_value", "22")
            if kpi_sz and kpi_sz.isdigit():
                FONT_SIZE_KPI_VALUE = max(16, min(36, int(kpi_sz)))

            w_val = db.get_setting("font_weight_teacher", "bold")
            FONT_WEIGHT_TEACHER = "normal" if "normal" in w_val.lower() else "bold"

            FONT_SIZE_BASE = 10
            FONT_SIZE_BODY = FONT_SIZE_UI
            FONT_SIZE_SMALL = max(11, FONT_SIZE_SECONDARY - 1)

            col = db.get_setting("grid_border_color", "#CBD5E1")
            if col:
                if col.upper() == "#94A3B8":
                    col = "#CBD5E1"
                GRID_BORDER_COLOR = col
            w_str = db.get_setting("grid_border_width", "0")
            if w_str and w_str.isdigit():
                GRID_BORDER_WIDTH = max(1, min(4, int(w_str)))
            r_str = db.get_setting("grid_cell_radius", "8")
            if r_str and r_str.isdigit():
                GRID_CELL_RADIUS = max(0, min(16, int(r_str)))
            COLOR_CELL_EMPTY_BORDER = GRID_BORDER_COLOR
        except Exception:
            pass

def setup_customtkinter():
    """CustomTkinter genel tema ve görünüm ayarlarını yapılandırır."""
    try:
        import customtkinter as ctk
        ctk.set_appearance_mode(get_theme_mode())
        ctk.set_default_color_theme("blue")
    except Exception:
        pass

def setup_styles(root: tk.Tk, db=None):
    if db is not None:
        load_theme_settings(db)
    mode = get_theme_mode()
    try:
        import customtkinter as ctk
        ctk.set_appearance_mode(mode)
    except Exception:
        pass

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    c_bg = tok("canvas_bg", mode)
    c_card = tok("surface", mode)
    c_subtle = tok("surface_subtle", mode)
    c_hover = tok("surface_hover", mode)
    c_border = tok("border", mode)
    c_border_subtle = tok("border_subtle", mode)
    c_text = tok("text_primary", mode)
    c_muted = tok("text_muted", mode)
    c_accent = tok("accent", mode)
    c_hdr_bg = tok("header_bg", mode)
    c_hdr_txt = tok("header_text", mode)

    # Genel Pencere Zemini
    try:
        root.configure(bg=c_bg)
    except Exception:
        try:
            root.configure(fg_color=c_bg)
        except Exception:
            pass

    # Tkinter Named Fonts güncelle (Standart Tk/ttk punto bazlıdır: 10pt ≈ 13.3px)
    tk_pt_ui = max(9, min(12, round(FONT_SIZE_UI * 0.75)))
    try:
        import tkinter.font as tkfont
        for name in ["TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkTooltipFont"]:
            try:
                f = tkfont.nametofont(name)
                f.configure(family=FONT_FAMILY, size=tk_pt_ui)
            except Exception:
                pass
    except Exception:
        pass

    # Frame Stilleri
    style.configure("TFrame", background=c_bg)
    style.configure("Card.TFrame", background=c_card, relief="flat")
    style.configure("Header.TFrame", background=c_hdr_bg)
    style.configure("Toolbar.TFrame", background=c_card, relief="flat")

    f_base = (FONT_FAMILY, tk_pt_ui)
    f_base_bold = (FONT_FAMILY, tk_pt_ui, "bold")
    f_ui = (FONT_FAMILY, tk_pt_ui)
    f_ui_bold = (FONT_FAMILY, tk_pt_ui, "bold")
    f_small = (FONT_FAMILY, max(9, tk_pt_ui - 1))
    f_title = (FONT_FAMILY, tk_pt_ui + 3, "bold")
    f_card_title = (FONT_FAMILY, tk_pt_ui + 1, "bold")

    # Label & LabelFrame Stilleri (Modern Flat Card Görünümü)
    style.configure("TLabel", background=c_bg, foreground=c_text, font=f_base)
    style.configure("Card.TLabel", background=c_card, foreground=c_text, font=f_base)
    style.configure("Muted.TLabel", background=c_bg, foreground=c_muted, font=f_small)
    style.configure("HeaderTitle.TLabel", background=c_hdr_bg, foreground=c_hdr_txt, font=f_title)
    style.configure("HeaderSubtitle.TLabel", background=c_hdr_bg, foreground=c_muted, font=f_small)
    style.configure("Title.TLabel", background=c_bg, foreground=c_text, font=f_title)
    style.configure("CardTitle.TLabel", background=c_card, foreground=c_accent, font=f_card_title)
    style.configure("TLabelframe", background=c_card, bordercolor=c_border_subtle, relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=c_card, foreground=c_text, font=f_base_bold)

    # Buton Stilleri (Düğme Tasarım Sistemi Standartları: Solid & Outline)
    style.configure(
        "TButton",
        background="#FFFFFF",
        foreground=COLOR_BTN_SECONDARY_TEXT,
        bordercolor=COLOR_BTN_SECONDARY_BORDER,
        font=f_ui_bold,
        borderwidth=1,
        relief="solid",
        focuscolor="none",
        padding=(14, 6)
    )
    style.map(
        "TButton",
        background=[("active", COLOR_BTN_SECONDARY_HOVER), ("pressed", COLOR_BTN_SECONDARY_ACTIVE), ("disabled", COLOR_BTN_DISABLED_BG)],
        foreground=[("active", "#1D4ED8"), ("disabled", COLOR_BTN_DISABLED_TEXT)],
        bordercolor=[("active", COLOR_BTN_SECONDARY_HOVER_BORDER), ("disabled", COLOR_BTN_DISABLED_BORDER)]
    )

    style.configure(
        "Primary.TButton",
        background=COLOR_BTN_PRIMARY_DARK_BG,
        foreground=COLOR_BTN_PRIMARY_DARK_TEXT,
        font=f_ui_bold,
        borderwidth=0,
        relief="flat",
        focuscolor="none",
        padding=(16, 6)
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLOR_BTN_PRIMARY_DARK_HOVER), ("pressed", COLOR_BTN_PRIMARY_DARK_ACTIVE), ("disabled", COLOR_BTN_DISABLED_BG)],
        foreground=[("disabled", COLOR_BTN_DISABLED_TEXT)]
    )

    style.configure(
        "PrimaryBlue.TButton",
        background=COLOR_BTN_BLUE_BG,
        foreground=COLOR_BTN_BLUE_TEXT,
        font=f_ui_bold,
        borderwidth=0,
        relief="flat",
        focuscolor="none",
        padding=(16, 6)
    )
    style.map(
        "PrimaryBlue.TButton",
        background=[("active", COLOR_BTN_BLUE_HOVER), ("pressed", COLOR_BTN_BLUE_ACTIVE), ("disabled", COLOR_BTN_DISABLED_BG)],
        foreground=[("disabled", COLOR_BTN_DISABLED_TEXT)]
    )

    style.configure(
        "Secondary.TButton",
        background=COLOR_BTN_SECONDARY_BG,
        foreground=COLOR_BTN_SECONDARY_TEXT,
        bordercolor=COLOR_BTN_SECONDARY_BORDER,
        font=f_ui_bold,
        borderwidth=1,
        relief="solid",
        focuscolor="none",
        padding=(14, 6)
    )
    style.map(
        "Secondary.TButton",
        background=[("active", COLOR_BTN_SECONDARY_HOVER), ("pressed", COLOR_BTN_SECONDARY_ACTIVE), ("disabled", COLOR_BTN_DISABLED_BG)],
        foreground=[("active", "#1D4ED8"), ("disabled", COLOR_BTN_DISABLED_TEXT)],
        bordercolor=[("active", COLOR_BTN_SECONDARY_HOVER_BORDER), ("disabled", COLOR_BTN_DISABLED_BORDER)]
    )

    style.configure(
        "Success.TButton",
        background=COLOR_BTN_SUCCESS_BG,
        foreground=COLOR_BTN_SUCCESS_TEXT,
        font=f_ui_bold,
        borderwidth=0,
        relief="flat",
        focuscolor="none",
        padding=(16, 6)
    )
    style.map(
        "Success.TButton",
        background=[("active", COLOR_BTN_SUCCESS_HOVER), ("pressed", COLOR_BTN_SUCCESS_ACTIVE), ("disabled", COLOR_BTN_DISABLED_BG)],
        foreground=[("disabled", COLOR_BTN_DISABLED_TEXT)]
    )

    style.configure(
        "Danger.TButton",
        background=COLOR_BTN_DANGER_BG,
        foreground=COLOR_BTN_DANGER_TEXT,
        font=f_ui_bold,
        borderwidth=0,
        relief="flat",
        focuscolor="none",
        padding=(14, 6)
    )
    style.map(
        "Danger.TButton",
        background=[("active", COLOR_BTN_DANGER_HOVER), ("pressed", COLOR_BTN_DANGER_ACTIVE), ("disabled", COLOR_BTN_DISABLED_BG)],
        foreground=[("disabled", COLOR_BTN_DISABLED_TEXT)]
    )

    # Menubutton (Açılır Menüler)
    style.configure(
        "TMenubutton",
        background="#F1F5F9",
        foreground=COLOR_TEXT_MAIN,
        font=f_ui_bold,
        borderwidth=0,
        relief="flat",
        padding=(12, 5)
    )
    style.map(
        "TMenubutton",
        background=[("active", "#E2E8F0")]
    )

    # Treeview Stilleri (Modern Clean Table View)
    style.configure(
        "Treeview",
        background=c_card,
        foreground=c_text,
        fieldbackground=c_card,
        rowheight=30,
        font=(FONT_FAMILY, tk_pt_ui),
        borderwidth=0
    )
    style.configure(
        "Treeview.Heading",
        background=c_subtle,
        foreground=c_text,
        font=(FONT_FAMILY, tk_pt_ui, "bold"),
        relief="flat",
        padding=(6, 6)
    )
    style.map(
        "Treeview",
        background=[("selected", c_accent)],
        foreground=[("selected", "#FFFFFF")]
    )

    # Notebook Stilleri (Modern Segments)
    style.configure("TNotebook", background=c_bg, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure(
        "TNotebook.Tab",
        background=c_border_subtle,
        foreground=c_muted,
        font=(FONT_FAMILY, tk_pt_ui, "bold"),
        padding=(14, 7),
        borderwidth=0
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", c_card), ("active", c_hover)],
        foreground=[("selected", c_accent)]
    )

    # Form Elemanları (Modern Flat Görünüm - Win95 Gri Gölgesi Yok)
    style.configure(
        "TCombobox",
        padding=5,
        font=(FONT_FAMILY, tk_pt_ui),
        fieldbackground=c_card,
        background=c_subtle,
        foreground=c_text,
        bordercolor=c_border,
        lightcolor=c_card,
        darkcolor=c_card,
        arrowcolor=c_muted,
        relief="flat"
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", c_card), ("disabled", c_subtle)],
        selectbackground=[("readonly", c_card)],
        selectforeground=[("readonly", c_text)],
        background=[("active", c_hover), ("readonly", c_subtle)]
    )
    style.configure(
        "TEntry",
        padding=5,
        font=(FONT_FAMILY, tk_pt_ui),
        fieldbackground=c_card,
        foreground=c_text,
        bordercolor=c_border,
        lightcolor=c_card,
        darkcolor=c_card,
        relief="flat"
    )
    style.configure("TCheckbutton", background=c_card, foreground=c_text, font=(FONT_FAMILY, tk_pt_ui))
    style.configure("TRadiobutton", background=c_card, foreground=c_text, font=(FONT_FAMILY, tk_pt_ui))


def create_modern_button(
    parent,
    text: str,
    command=None,
    variant: str = "default",
    width: int = 0,
    height: int = 34,
    corner_radius: int = BTN_RADIUS,
    state: str = "normal",
    font_size: int = None,
    font_weight: str = "bold",
    **extra_kwargs
):
    """
    Design System kılavuzuna tam uyumlu, modern CustomTkinter butonu üretir.
    variant seçenekleri:
      - 'primary' | 'primary_dark': Koyu Kurumsal Lacivert (#0F172A, hover: #1E293B, text: #FFFFFF)
      - 'primary_blue': Canlı Aksiyon Mavisi (#1D4ED8, hover: #2563EB, text: #FFFFFF)
      - 'default' | 'secondary' | 'outline': Beyaz zemin (#FFFFFF), ince sınır (#CBD5E1), koyu metin (#0F172A), açık mavi hover (#EFF6FF)
      - 'success': Zümrüt Yeşili (#059669, hover: #047857, text: #FFFFFF)
      - 'danger': Reddet / Sil Kırmızı (#DC2626, hover: #B91C1C, text: #FFFFFF)
      - 'warning' | 'pending': Beklemede Amber (#D97706, hover: #B45309, text: #FFFFFF)
      - 'warning_outline': Beyaz zemin, turuncu sınır (#F59E0B) ve metin (#D97706)
      - 'soft_blue' | 'pastel_blue': Pastel Mavi (#DBEAFE, hover: #BFDBFE, text: #1D4ED8)
      - 'soft_success' | 'pastel_success': Pastel Yeşil (#D1FAE5, hover: #A7F3D0, text: #047857)
      - 'soft_danger' | 'pastel_danger': Pastel Kırmızı (#FEE2E2, hover: #FECACA, text: #DC2626)
      - 'segmented_active': Koyu Lacivert aktif filtre/sekme (#0F172A, text: #FFFFFF)
      - 'segmented_inactive': Beyaz pasif filtre/sekme (#FFFFFF, border: #CBD5E1, text: #475569)
    """
    import customtkinter as ctk

    border_w = 0
    border_col = None

    v = variant.lower() if variant else "default"

    if v in ("primary", "primary_dark"):
        fg_col = COLOR_BTN_PRIMARY_DARK_BG
        hov_col = COLOR_BTN_PRIMARY_DARK_HOVER
        txt_col = COLOR_BTN_PRIMARY_DARK_TEXT
    elif v == "primary_blue":
        fg_col = COLOR_BTN_BLUE_BG
        hov_col = COLOR_BTN_BLUE_HOVER
        txt_col = COLOR_BTN_BLUE_TEXT
    elif v in ("default", "secondary", "outline"):
        fg_col = COLOR_BTN_SECONDARY_BG
        hov_col = COLOR_BTN_SECONDARY_HOVER
        txt_col = COLOR_BTN_SECONDARY_TEXT
        border_w = 1
        border_col = COLOR_BTN_SECONDARY_BORDER
    elif v == "success":
        fg_col = COLOR_BTN_SUCCESS_BG
        hov_col = COLOR_BTN_SUCCESS_HOVER
        txt_col = COLOR_BTN_SUCCESS_TEXT
    elif v == "danger":
        fg_col = COLOR_BTN_DANGER_BG
        hov_col = COLOR_BTN_DANGER_HOVER
        txt_col = COLOR_BTN_DANGER_TEXT
    elif v in ("warning", "pending"):
        fg_col = COLOR_BTN_WARNING_BG
        hov_col = COLOR_BTN_WARNING_HOVER
        txt_col = COLOR_BTN_WARNING_TEXT
    elif v == "warning_outline":
        fg_col = "#FFFFFF"
        hov_col = "#FFFBEB"
        txt_col = "#D97706"
        border_w = 1
        border_col = "#F59E0B"
    elif v in ("soft_blue", "pastel_blue"):
        fg_col = COLOR_BTN_SOFT_BLUE_BG
        hov_col = COLOR_BTN_SOFT_BLUE_HOVER
        txt_col = COLOR_BTN_SOFT_BLUE_TEXT
    elif v in ("soft_success", "pastel_success"):
        fg_col = COLOR_BTN_SOFT_EMERALD_BG
        hov_col = COLOR_BTN_SOFT_EMERALD_HOVER
        txt_col = COLOR_BTN_SOFT_EMERALD_TEXT
    elif v in ("soft_danger", "pastel_danger"):
        fg_col = "#FEE2E2"
        hov_col = "#FECACA"
        txt_col = "#DC2626"
    elif v == "segmented_active":
        fg_col = COLOR_BTN_PRIMARY_DARK_BG
        hov_col = COLOR_BTN_PRIMARY_DARK_HOVER
        txt_col = COLOR_BTN_PRIMARY_DARK_TEXT
    elif v == "segmented_inactive":
        fg_col = "#FFFFFF"
        hov_col = "#F1F5F9"
        txt_col = "#475569"
        border_w = 1
        border_col = "#CBD5E1"
    else:
        fg_col = COLOR_BTN_SECONDARY_BG
        hov_col = COLOR_BTN_SECONDARY_HOVER
        txt_col = COLOR_BTN_SECONDARY_TEXT
        border_w = 1
        border_col = COLOR_BTN_SECONDARY_BORDER

    f_sz = font_size if font_size is not None else FONT_SIZE_UI
    btn_font = ctk.CTkFont(family=FONT_FAMILY, size=f_sz, weight=font_weight)

    kwargs = {
        "text": text,
        "height": height,
        "corner_radius": corner_radius,
        "fg_color": fg_col,
        "hover_color": hov_col,
        "text_color": txt_col,
        "border_width": border_w,
        "font": btn_font,
        "command": command,
        "state": state,
        "text_color_disabled": COLOR_BTN_DISABLED_TEXT,
    }
    if border_col:
        kwargs["border_color"] = border_col
    if width > 0:
        kwargs["width"] = width

    kwargs.update(extra_kwargs)
    return ctk.CTkButton(parent, **kwargs)


def fit_window_to_screen(
    win: tk.Misc,
    desired_w: int,
    desired_h: int,
    min_w: Optional[int] = None,
    min_h: Optional[int] = None,
    parent: Optional[tk.Misc] = None,
    margin_w: int = 40,
    margin_h: int = 80,
):
    """
    Pencereyi ekran çözünürlüğüne ve DPI ölçeğine göre güvenli boyutlandırır ve konumlandırır.
    Görev çubuğu veya ekran sınırları dışına taşmasını engeller.
    """
    try:
        win.update_idletasks()
        sw = win.winfo_screenwidth() or 1366
        sh = win.winfo_screenheight() or 768
    except Exception:
        sw, sh = 1366, 768

    max_w = max(480, sw - margin_w)
    max_h = max(360, sh - margin_h)
    w = min(int(desired_w), max_w)
    h = min(int(desired_h), max_h)

    if min_w is not None and min_h is not None:
        try:
            win.minsize(min(int(min_w), w), min(int(min_h), h))
        except Exception:
            pass

    x = (sw - w) // 2
    y = max(8, (sh - h - 32) // 2)
    if parent is not None:
        try:
            top = parent.winfo_toplevel()
            pw = top.winfo_width()
            ph = top.winfo_height()
            if pw > 100 and ph > 100:
                x = top.winfo_rootx() + (pw - w) // 2
                y = top.winfo_rooty() + (ph - h) // 2
        except Exception:
            pass

    x = max(8, min(x, max(8, sw - w - 8)))
    y = max(8, min(y, max(8, sh - h - 48)))

    try:
        win.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        pass


