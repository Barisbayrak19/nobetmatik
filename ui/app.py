"""
Ana Uygulama Penceresi (Main Window)
İlk kurulum sihirbazı geçişi, hafta yönetimi, araç çubuğu, kısayollar ve dışa aktarım menüleri.
"""
import tkinter as tk
from tkinter import ttk, filedialog
from ui import dialogs as messagebox
from ui.dialogs import ToastNotification
import threading
import datetime
from pathlib import Path
from typing import Callable, Optional
import customtkinter as ctk

from core.database import Database
from core.undo_manager import UndoManager
from core.config import APP_NAME, APP_VERSION, EXPORTS_DIR, ICON_PATH, DEFAULT_GITHUB_REPO
from logic.duty_service import DutyService
from logic.backup_service import BackupService
from core.logger import logger

import ui.theme as theme
from ui.theme import (
    setup_styles, setup_customtkinter, COLOR_BG, COLOR_HEADER_BG, COLOR_HEADER_TEXT,
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_BORDER, COLOR_BORDER_STRONG, COLOR_TEXT_MAIN, COLOR_TEXT_MUTED,
    COLOR_SIDEBAR_BG, COLOR_SIDEBAR_ACTIVE, COLOR_SIDEBAR_HOVER, COLOR_SIDEBAR_TEXT, COLOR_SIDEBAR_MUTED,
    COLOR_BADGE_FREE, COLOR_BADGE_FREE_TXT, COLOR_BADGE_FIXED, COLOR_BADGE_FIXED_TXT,
    COLOR_BADGE_EMPTY, COLOR_BADGE_EMPTY_TXT, COLOR_CELL_SELECTED, COLOR_CELL_SELECTED_BORDER,
    COLOR_TRAFFIC_RED, COLOR_TRAFFIC_YELLOW, COLOR_TRAFFIC_GREEN, COLOR_CARD, CARD_RADIUS, BTN_RADIUS,
    FONT_FAMILY, fit_window_to_screen
)
from ui.icons import get_icon
from ui.schedule_grid import ScheduleGrid, TURKISH_MONTHS
from logic.substitution_service import PERIOD_TIMES

class SimpleTooltip:
    """Kompakt ve şık düğme ipucu (Tooltip) yöneticisi."""
    def __init__(self, widget: tk.Widget, text: str):
        self.widget = widget
        self.text = text
        self.tip = None
        self._after_id = None
        self.widget.bind("<Enter>", self._on_enter, add="+")
        self.widget.bind("<Leave>", self._on_leave, add="+")
        self.widget.bind("<ButtonPress>", self._hide, add="+")

    def _on_enter(self, event=None):
        self._cancel()
        self._after_id = self.widget.after(300, self._show)

    def _on_leave(self, event=None):
        self._cancel()
        self._hide()

    def _cancel(self):
        if self._after_id:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self):
        if self.tip:
            return
        try:
            x = self.widget.winfo_rootx() + 4
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
            self.tip = tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.wm_geometry(f"+{x}+{y}")
            tw.attributes("-topmost", True)
            lbl = tk.Label(
                tw,
                text=self.text,
                font=(FONT_FAMILY, 9),
                bg="#1C1C1E",
                fg="#FFFFFF",
                padx=8,
                pady=4,
                relief="flat",
                bd=0
            )
            lbl.pack()
        except Exception:
            pass

    def _hide(self, event=None):
        if self.tip:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None


class MainApp(ctk.CTk):
    def __init__(self, db: Optional[Database] = None):
        super().__init__()
        setup_customtkinter()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        fit_window_to_screen(self, 1280, 760, min_w=960, min_h=600, margin_w=20, margin_h=50)

        if ICON_PATH.exists():
            try:
                self.iconbitmap(str(ICON_PATH))
            except Exception:
                pass

        # Temel Servisler
        self.db = db if db is not None else Database()
        self.undo_manager = UndoManager()
        self.duty_service = DutyService(self.db, self.undo_manager)
        self.backup_service = BackupService()
        self._export_service = None

        # Hafta Yönetimi (Pazartesi bazlı - Güncel Takvim Haftası)
        today = datetime.date.today()
        self.current_week_start = today - datetime.timedelta(days=today.weekday())
        self.has_unsaved_changes = False
        saved_app_theme = self.db.get_setting("app_theme", "light")
        self.app_theme_mode = "dark" if str(saved_app_theme).strip().lower() == "dark" else "light"
        self.sidebar_theme_mode = self.db.get_setting("sidebar_theme", self.app_theme_mode)
        self.sidebar_collapsed = (self.db.get_setting("sidebar_collapsed", "0") == "1")

        theme.set_app_theme(self.app_theme_mode, root=self, db=self.db)

        # Klavye Kısayolları
        self.bind("<Control-z>", lambda e: self.do_undo())
        self.bind("<Control-y>", lambda e: self.do_redo())
        self.bind("<Control-s>", lambda e: self.save_changes())
        self.bind("<Control-p>", lambda e: self.open_print_preview())
        # UndoManager Dinleyicisi
        self.undo_manager.register_callback(self.update_undo_redo_ui)

        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # İlk Kurulum Kontrolü
        school = self.db.get_school_info()
        if not school.installed:
            self.show_wizard()
        else:
            self.show_main_view()

    @property
    def export_service(self):
        if self._export_service is None:
            from logic.export_service import ExportService
            self._export_service = ExportService(self.db)
        return self._export_service

    @export_service.setter
    def export_service(self, value):
        self._export_service = value

    def show_wizard(self):
        from ui.wizard_view import WizardView
        for w in self.winfo_children():
            w.destroy()
        wizard = WizardView(self, self.db, on_complete=self.show_main_view)
        wizard.pack(fill="both", expand=True)

    def show_main_view(self):
        for w in self.winfo_children():
            w.destroy()

        # Ana Düzen: Sol Modern Sidebar + Sağ Ana İçerik Alanı
        self._build_sidebar()

        self.main_container = ctk.CTkFrame(self, fg_color=theme.tok("canvas_bg"), corner_radius=0)
        self.main_container.pack(side="left", fill="both", expand=True)

        self._build_top_header()

        # Dinamik Güncelleme & Bildirim Bandı Alanı (Modern Banner)
        self.update_banner_container = ctk.CTkFrame(self.main_container, fg_color="transparent")

        # SPA Ana İçerik Alanı
        self.content_container = ctk.CTkFrame(self.main_container, fg_color="transparent", corner_radius=0)
        self.content_container.pack(fill="both", expand=True)

        # 1. Haftalık Nöbet Sayfası (Kalıcı - State ASLA kaybolmaz)
        self.page_weekly = ctk.CTkFrame(self.content_container, fg_color="transparent", corner_radius=0)
        self._build_footer(self.page_weekly)
        self._build_kpi_cards(self.page_weekly)
        self._build_action_bar(self.page_weekly)
        self._build_workspace(self.page_weekly)

        # Sayfa Görünümleri Sözlüğü (Lazy Cache)
        self.page_views = {"weekly": self.page_weekly}
        self.current_page_key = "weekly"
        self.current_page_frame = self.page_weekly
        self.page_weekly.pack(fill="both", expand=True)

        self.undo_manager.register_callback(self.update_undo_redo_ui)
        self.update_header_info()
        self._startup_after_ids = [
            self.after(600, self._check_announcements_background),
            self.after(1200, self._check_updates_background),
            self.after(800, self._init_lan_auto_features),
        ]

    def _icon(self, name: str, color: str, size: int = 15):
        return get_icon(name, color=color, size=size, master=self)

    def destroy(self):
        for aid in getattr(self, "_startup_after_ids", []):
            try:
                self.after_cancel(aid)
            except Exception:
                pass
        self._startup_after_ids = []
        try:
            from logic.network_service import stop_global_host_service
            stop_global_host_service(wait=False)
        except Exception:
            pass
        super().destroy()

    def get_current_week_str(self) -> str:
        return self.current_week_start.isoformat()

    def show_toast(
        self,
        message: str,
        toast_type: str = "success",
        duration_ms: int = 2800,
        action_text: Optional[str] = None,
        action_command: Optional[Callable[[], None]] = None,
    ):
        """Kullanıcıya kaybolan şık bir bildirim rozeti (isteğe bağlı aksiyon düğmesiyle) sunar."""
        try:
            if hasattr(self, "_active_toast") and self._active_toast:
                self._active_toast.dismiss()
        except Exception:
            pass
        try:
            self._active_toast = ToastNotification(
                self,
                message=message,
                toast_type=toast_type,
                duration_ms=duration_ms,
                action_text=action_text,
                action_command=action_command,
            )
        except Exception:
            pass

    def _theme_dialog(self, dlg):
        """Açılan modal pencereyi aktif Açık/Koyu temaya uyarlar."""
        if dlg is not None and getattr(self, "app_theme_mode", "light") == "dark":
            try:
                theme.apply_theme_to_widget_tree(dlg, "dark")
            except Exception:
                pass


    # --- 1. SOL MODERN NAVİGASYON (SIDEBAR - MONOKROM İKON & TEMA UYUMLU) ---
    def _build_sidebar(self):
        is_light = (getattr(self, "sidebar_theme_mode", self.app_theme_mode) == "light")
        sb_mode = "light" if is_light else "dark"
        sb_bg = theme.tok("sidebar_bg", sb_mode)
        sb_border_col = theme.tok("sidebar_border", sb_mode)
        text_primary = theme.tok("sidebar_text", sb_mode)
        text_muted = theme.tok("sidebar_muted", sb_mode)
        year_bg = theme.tok("sidebar_year_bg", sb_mode)
        div_col = theme.tok("sidebar_div", sb_mode)
        sec_col = "#86868B" if is_light else "#71717A"
        inactive_hover = theme.tok("sidebar_hover", sb_mode)
        inactive_text = "#334155" if is_light else "#D4D4D8"

        self._sidebar_font_active = ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold")
        self._sidebar_font_inactive = ctk.CTkFont(family=FONT_FAMILY, size=13, weight="normal")

        self.sidebar_frame = ctk.CTkFrame(
            self,
            width=220,
            fg_color=sb_bg,
            border_width=1 if is_light else 0,
            border_color=sb_border_col,
            corner_radius=0
        )
        self.sidebar_frame.pack(side="left", fill="y")
        self.sidebar_frame.pack_propagate(False)

        # Üst Okul & Yönetici Bilgi Kartı (Kompakt sabit üst blok)
        school = self.db.get_school_info()
        self.sidebar_brand_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.sidebar_brand_frame.pack(side="top", fill="x", padx=14, pady=(12, 6))

        self.brand_top_row = ctk.CTkFrame(self.sidebar_brand_frame, fg_color="transparent")
        self.brand_top_row.pack(fill="x", pady=(0, 4))

        lbl_logo = ctk.CTkLabel(
            self.brand_top_row,
            text="  NöbetMatik",
            image=self._icon("shield", color=theme.tok("accent"), size=18),
            compound="left",
            font=ctk.CTkFont(family=FONT_FAMILY, size=17, weight="bold"),
            text_color=text_primary
        )
        self.lbl_sidebar_logo = lbl_logo
        lbl_logo.pack(side="left", anchor="w")

        self.btn_sidebar_collapse = ctk.CTkButton(
            self.brand_top_row,
            text="",
            image=self._icon("panel_left_close", color=text_muted, size=15),
            width=26,
            height=26,
            fg_color="transparent",
            hover_color=inactive_hover,
            text_color=text_muted,
            corner_radius=6,
            command=self.toggle_sidebar_collapse
        )
        self.btn_sidebar_collapse.pack(side="right")
        self.tip_sidebar_collapse = SimpleTooltip(self.btn_sidebar_collapse, "Sol Menüyü Daralt / Genişlet")

        self.brand_details_frame = ctk.CTkFrame(self.sidebar_brand_frame, fg_color="transparent")
        self.brand_details_frame.pack(fill="x")

        self.lbl_sidebar_school = ctk.CTkLabel(
            self.brand_details_frame,
            text=school.name if school.name else "Okul Yönetim Sistemi",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color=text_primary,
            wraplength=190,
            justify="left"
        )
        self.lbl_sidebar_school.pack(anchor="w", pady=(0, 4))

        self.lbl_sidebar_year = ctk.CTkLabel(
            self.brand_details_frame,
            text=f"{school.academic_year or '2026-2027'} Eğitim Yılı",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            text_color=theme.tok("accent") if is_light else "#60A5FA",
            fg_color=year_bg,
            corner_radius=6,
            padx=8,
            pady=2
        )
        self.lbl_sidebar_year.pack(anchor="w", pady=(0, 4))

        self.lbl_sidebar_principal = ctk.CTkLabel(
            self.brand_details_frame,
            text=f"Müdür: {school.principal_name}" if school.principal_name else "Müdürlük",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11),
            text_color=text_muted,
            wraplength=190,
            justify="left"
        )
        self.lbl_sidebar_principal.pack(anchor="w", pady=0)

        # İnce ayırıcı çizgi
        div1 = ctk.CTkFrame(self.sidebar_frame, fg_color=div_col, height=1)
        div1.pack(side="top", fill="x", padx=12, pady=(4, 4))

        # Alt Sabit Alan (Orta kaydırılabilir alandan ÖNCE alta sabitlenir)
        self.sidebar_version_card = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.sidebar_version_card.pack(side="bottom", fill="x", padx=10, pady=(4, 10))

        div3 = ctk.CTkFrame(self.sidebar_version_card, fg_color=div_col, height=1)
        div3.pack(fill="x", pady=(0, 6))

        self.sidebar_ver_box = ctk.CTkFrame(self.sidebar_version_card, fg_color="transparent")
        self.sidebar_ver_box.pack(fill="x", padx=4)

        self.ver_status_wrap = ctk.CTkFrame(self.sidebar_ver_box, fg_color="transparent")
        self.ver_status_wrap.pack(side="left")

        ver_dot = ctk.CTkFrame(self.ver_status_wrap, width=8, height=8, corner_radius=4, fg_color="#10B981")
        ver_dot.pack(side="left", padx=(0, 6))
        ver_dot.pack_propagate(False)

        self.lbl_sidebar_version = ctk.CTkLabel(
            self.ver_status_wrap,
            text=f"v{APP_VERSION}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            text_color=text_muted
        )
        self.lbl_sidebar_version.pack(side="left")

        self.btn_sidebar_check = ctk.CTkButton(
            self.sidebar_ver_box,
            text="",
            image=self._icon("refresh", color=text_muted, size=14),
            width=30,
            height=26,
            fg_color="transparent",
            hover_color=inactive_hover,
            text_color=text_muted,
            corner_radius=6,
            command=self.check_updates_manual
        )
        self.btn_sidebar_check.pack(side="right")
        SimpleTooltip(self.btn_sidebar_check, "Güncellemeleri Denetle")

        # Uygulama Açık/Koyu Tema Değiştirme Butonu
        self.btn_sidebar_theme = ctk.CTkButton(
            self.sidebar_ver_box,
            text="",
            image=self._icon("moon" if is_light else "sun", color=text_primary, size=14),
            width=30,
            height=26,
            fg_color="transparent",
            hover_color=inactive_hover,
            text_color=text_primary,
            corner_radius=6,
            command=self.toggle_sidebar_theme
        )
        self.btn_sidebar_theme.pack(side="right", padx=(0, 4))
        SimpleTooltip(self.btn_sidebar_theme, "Tema: Açık / Koyu Değiştir")

        # Orta Kaydırılabilir Menü Konteyneri
        self.sidebar_nav_container = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent", corner_radius=0)
        self.sidebar_nav_container.pack(side="top", fill="both", expand=True)

        self.sidebar_nav_canvas = tk.Canvas(
            self.sidebar_nav_container,
            bg=sb_bg,
            highlightthickness=0,
            bd=0
        )
        self.sidebar_nav_scrollbar = ctk.CTkScrollbar(
            self.sidebar_nav_container,
            orientation="vertical",
            width=8,
            fg_color="transparent",
            button_color=theme.tok("border", sb_mode),
            button_hover_color=theme.tok("border_strong", sb_mode),
            command=self.sidebar_nav_canvas.yview
        )
        self.sidebar_nav_canvas.configure(yscrollcommand=self.sidebar_nav_scrollbar.set)
        self.sidebar_nav_canvas.pack(side="left", fill="both", expand=True)

        self.sidebar_nav_inner = ctk.CTkFrame(self.sidebar_nav_canvas, fg_color=sb_bg, corner_radius=0)
        self._sidebar_canvas_win = self.sidebar_nav_canvas.create_window(
            (0, 0), window=self.sidebar_nav_inner, anchor="nw"
        )
        self._last_sb_cw = 0
        self.sidebar_nav_inner.bind("<Configure>", self._sync_sidebar_scroll, add="+")
        self.sidebar_nav_canvas.bind("<Configure>", self._sync_sidebar_scroll, add="+")
        if not getattr(self, "_sidebar_wheel_bound", False):
            self._sidebar_wheel_bound = True
            self.bind_all("<MouseWheel>", self._on_sidebar_mousewheel, add="+")

        # 1. ANA MENÜ Başlığı
        lbl_main_title = ctk.CTkLabel(
            self.sidebar_nav_inner,
            text="ANA MENÜ",
            font=ctk.CTkFont(family=FONT_FAMILY, size=10, weight="bold"),
            text_color=sec_col
        )
        lbl_main_title.pack(anchor="w", padx=16, pady=(2, 2))

        self.sidebar_buttons = {}
        self.sidebar_indicators = {}
        self.sidebar_icon_names = {}
        self.sidebar_item_labels = {}
        self.sidebar_item_rows = {}
        self.sidebar_item_tooltips = {}

        main_nav_items = [
            ("weekly", "calendar", "  Haftalık Nöbet"),
            ("daily_summary", "sun_horizon", "  Günün Özeti"),
            ("substitution", "repeat", "  İkame Sistemi"),
            ("teachers", "users", "  Öğretmenler"),
            ("locations", "map_pin", "  Nöbet Yerleri"),
            ("distribute", "zap", "  Otomatik Dağıtım"),
            ("import", "download", "  İçe Aktarma"),
            ("reports", "bar_chart", "  Raporlar"),
        ]

        def _create_sidebar_pill(key: str, icon_name: str, text: str, is_active: bool = False):
            row = ctk.CTkFrame(self.sidebar_nav_inner, fg_color="transparent", height=32)
            row.pack(fill="x", padx=(6, 8), pady=1)
            row.pack_propagate(False)

            ind = ctk.CTkFrame(
                row,
                width=3,
                corner_radius=1,
                fg_color=COLOR_PRIMARY if is_active else "transparent"
            )
            ind.pack(side="left", fill="y", padx=(0, 6), pady=4)

            txt_col = "#FFFFFF" if is_active else inactive_text
            btn = ctk.CTkButton(
                row,
                text=text,
                image=self._icon(icon_name, color=txt_col, size=15),
                compound="left",
                height=30,
                font=self._sidebar_font_active if is_active else self._sidebar_font_inactive,
                anchor="w",
                fg_color=COLOR_PRIMARY if is_active else "transparent",
                hover_color=COLOR_PRIMARY if is_active else inactive_hover,
                text_color=txt_col,
                corner_radius=8,
                border_width=0,
                command=lambda k=key: self.switch_page(k)
            )
            btn.pack(side="left", fill="both", expand=True)
            self.sidebar_buttons[key] = btn
            self.sidebar_indicators[key] = ind
            self.sidebar_icon_names[key] = icon_name
            self.sidebar_item_labels[key] = text
            self.sidebar_item_rows[key] = row
            self.sidebar_item_tooltips[key] = SimpleTooltip(btn, text.strip())

        for key, icon_name, text in main_nav_items:
            _create_sidebar_pill(key, icon_name, text, is_active=(key == "weekly"))

        # İnce ayırıcı çizgi
        div2 = ctk.CTkFrame(self.sidebar_nav_inner, fg_color=div_col, height=1)
        div2.pack(fill="x", padx=12, pady=(6, 4))

        # 2. SİSTEM Menü Başlığı
        lbl_sys_title = ctk.CTkLabel(
            self.sidebar_nav_inner,
            text="SİSTEM",
            font=ctk.CTkFont(family=FONT_FAMILY, size=10, weight="bold"),
            text_color=sec_col
        )
        lbl_sys_title.pack(anchor="w", padx=16, pady=(0, 2))

        system_nav_items = [
            ("guide", "book_open", "  Kullanım Kılavuzu"),
            ("backup", "database", "  Veri Yedekleme"),
            ("settings", "settings", "  Ayarlar"),
            ("announcements", "bell", "  Duyurular"),
            ("feedback", "message_circle", "  Geri Bildirim"),
        ]

        for key, icon_name, text in system_nav_items:
            _create_sidebar_pill(key, icon_name, text, is_active=False)

        self.sidebar_divs = [div1, div2, div3]
        self.sidebar_section_titles = [lbl_main_title, lbl_sys_title]
        self._sidebar_div_mid = div2

        if getattr(self, "sidebar_collapsed", False):
            self.apply_sidebar_collapsed(True)

    def apply_sidebar_collapsed(self, collapsed: bool):
        """Sol menüyü tam genişlik (220px) ile ikon-modu (58px) arasında geçirir."""
        self.sidebar_collapsed = bool(collapsed)
        is_light = (getattr(self, "sidebar_theme_mode", self.app_theme_mode) == "light")
        sb_mode = "light" if is_light else "dark"
        text_muted = theme.tok("sidebar_muted", sb_mode)

        if hasattr(self, "sidebar_frame"):
            self.sidebar_frame.configure(width=58 if collapsed else 220)
            self._last_sb_cw = 0

        if collapsed:
            if hasattr(self, "lbl_sidebar_logo"):
                self.lbl_sidebar_logo.pack_forget()
            if hasattr(self, "brand_details_frame"):
                self.brand_details_frame.pack_forget()
            if hasattr(self, "btn_sidebar_collapse"):
                self.btn_sidebar_collapse.pack_forget()
                self.btn_sidebar_collapse.pack(expand=True)
                self.btn_sidebar_collapse.configure(
                    image=self._icon("panel_left_open", color=text_muted, size=15)
                )
            for t_lbl in getattr(self, "sidebar_section_titles", []):
                t_lbl.pack_forget()
            for key, btn in getattr(self, "sidebar_buttons", {}).items():
                btn.configure(text="", anchor="center")
            for key, row in getattr(self, "sidebar_item_rows", {}).items():
                row.pack_configure(padx=(4, 4))
            if hasattr(self, "ver_status_wrap"):
                self.ver_status_wrap.pack_forget()
            if hasattr(self, "btn_sidebar_check"):
                self.btn_sidebar_check.pack_forget()
            if hasattr(self, "btn_sidebar_theme"):
                self.btn_sidebar_theme.pack_forget()
                self.btn_sidebar_theme.pack(expand=True)
        else:
            if hasattr(self, "btn_sidebar_collapse"):
                self.btn_sidebar_collapse.pack_forget()
                self.btn_sidebar_collapse.pack(side="right")
                self.btn_sidebar_collapse.configure(
                    image=self._icon("panel_left_close", color=text_muted, size=15)
                )
            if hasattr(self, "lbl_sidebar_logo"):
                self.lbl_sidebar_logo.pack(side="left", anchor="w", before=self.btn_sidebar_collapse)
            if hasattr(self, "brand_details_frame"):
                self.brand_details_frame.pack(fill="x")
            titles = getattr(self, "sidebar_section_titles", [])
            rows = getattr(self, "sidebar_item_rows", {})
            if len(titles) >= 2 and "weekly" in rows and "guide" in rows:
                titles[0].pack(anchor="w", padx=16, pady=(2, 2), before=rows["weekly"])
                titles[1].pack(anchor="w", padx=16, pady=(0, 2), before=rows["guide"])
            labels = getattr(self, "sidebar_item_labels", {})
            for key, btn in getattr(self, "sidebar_buttons", {}).items():
                btn.configure(text=labels.get(key, ""), anchor="w")
            for key, row in rows.items():
                row.pack_configure(padx=(6, 8))
            if hasattr(self, "ver_status_wrap"):
                self.ver_status_wrap.pack(side="left")
            if hasattr(self, "btn_sidebar_check"):
                self.btn_sidebar_check.pack(side="right")
            if hasattr(self, "btn_sidebar_theme"):
                self.btn_sidebar_theme.pack_forget()
                self.btn_sidebar_theme.pack(side="right", padx=(0, 4))

        self.after_idle(self._sync_sidebar_scroll)

    def toggle_sidebar_collapse(self):
        """Sol menü daraltma durumunu değiştirir ve veritabanına kaydeder."""
        new_state = not getattr(self, "sidebar_collapsed", False)
        self.db.set_setting("sidebar_collapsed", "1" if new_state else "0")
        self.apply_sidebar_collapsed(new_state)

    def _sync_sidebar_scroll(self, event=None):
        """Sol menü içeriği taşarsa kaydırma çubuğunu otomatik gösterir, sığıyorsa gizler."""
        if not hasattr(self, "sidebar_nav_canvas") or not hasattr(self, "sidebar_nav_inner"):
            return
        try:
            if not self.sidebar_nav_canvas.winfo_exists():
                return
            cw = self.sidebar_nav_canvas.winfo_width()
            ch = self.sidebar_nav_canvas.winfo_height()
            req_h = self.sidebar_nav_inner.winfo_reqheight()
            if cw > 10 and cw != getattr(self, "_last_sb_cw", 0):
                self._last_sb_cw = cw
                self.sidebar_nav_canvas.itemconfig(self._sidebar_canvas_win, width=cw)
            if cw > 10:
                self.sidebar_nav_canvas.configure(scrollregion=(0, 0, cw, req_h))
            if ch > 10:
                needs_scroll = req_h > (ch + 2)
                is_mapped = bool(self.sidebar_nav_scrollbar.winfo_ismapped())
                if needs_scroll and not is_mapped:
                    self.sidebar_nav_scrollbar.pack(
                        side="right",
                        fill="y",
                        padx=(0, 2),
                        pady=4,
                        before=self.sidebar_nav_canvas,
                    )
                elif not needs_scroll and is_mapped:
                    self.sidebar_nav_scrollbar.pack_forget()
                    self.sidebar_nav_canvas.yview_moveto(0.0)
        except Exception:
            pass

    def _on_sidebar_mousewheel(self, event):
        """İmleç sol menü üzerindeyken ve içerik taşmışken menüyü kaydırır."""
        try:
            if not hasattr(self, "sidebar_frame") or not self.sidebar_frame.winfo_exists():
                return
            if not hasattr(self, "sidebar_nav_canvas") or not self.sidebar_nav_canvas.winfo_exists():
                return
            w = self.winfo_containing(event.x_root, event.y_root)
            in_sidebar = False
            curr = w
            while curr:
                if curr is self.sidebar_frame:
                    in_sidebar = True
                    break
                curr = getattr(curr, "master", None)
            if not in_sidebar:
                return
            if self.sidebar_nav_canvas.yview() != (0.0, 1.0) and getattr(event, "delta", 0):
                self.sidebar_nav_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass

    def apply_sidebar_theme(self, mode: str):
        """Sol menünün açık veya koyu temasını dinamik uygular."""
        self.sidebar_theme_mode = mode
        is_light = (mode == "light")
        sb_mode = "light" if is_light else "dark"
        sb_bg = theme.tok("sidebar_bg", sb_mode)
        sb_border = theme.tok("sidebar_border", sb_mode)
        text_primary = theme.tok("sidebar_text", sb_mode)
        text_muted = theme.tok("sidebar_muted", sb_mode)
        div_col = theme.tok("sidebar_div", sb_mode)
        hover_col = theme.tok("sidebar_hover", sb_mode)

        if hasattr(self, "sidebar_frame"):
            self.sidebar_frame.configure(
                fg_color=sb_bg,
                border_width=1 if is_light else 0,
                border_color=sb_border
            )
        if hasattr(self, "sidebar_nav_canvas"):
            try:
                self.sidebar_nav_canvas.configure(bg=sb_bg)
            except Exception:
                pass
        if hasattr(self, "sidebar_nav_inner"):
            self.sidebar_nav_inner.configure(fg_color=sb_bg)
        if hasattr(self, "sidebar_nav_scrollbar"):
            self.sidebar_nav_scrollbar.configure(
                fg_color="transparent",
                button_color=theme.tok("border", sb_mode),
                button_hover_color=theme.tok("border_strong", sb_mode)
            )

        if hasattr(self, "lbl_sidebar_logo"):
            self.lbl_sidebar_logo.configure(
                text_color=text_primary,
                image=self._icon("shield", color=theme.tok("accent"), size=18)
            )

        if hasattr(self, "lbl_sidebar_school"):
            self.lbl_sidebar_school.configure(text_color=text_primary)

        if hasattr(self, "lbl_sidebar_year"):
            self.lbl_sidebar_year.configure(
                fg_color=theme.tok("sidebar_year_bg", sb_mode),
                text_color=theme.tok("accent") if is_light else "#60A5FA"
            )

        if hasattr(self, "lbl_sidebar_principal"):
            self.lbl_sidebar_principal.configure(text_color=text_muted)

        if hasattr(self, "sidebar_divs"):
            for div in self.sidebar_divs:
                try:
                    div.configure(fg_color=div_col)
                except Exception:
                    pass

        if hasattr(self, "sidebar_section_titles"):
            for title_lbl in self.sidebar_section_titles:
                try:
                    title_lbl.configure(text_color="#86868B" if is_light else "#71717A")
                except Exception:
                    pass

        cur_key = getattr(self, "current_page_key", "weekly")
        self._update_sidebar_active(cur_key)

        if hasattr(self, "lbl_sidebar_version"):
            self.lbl_sidebar_version.configure(text_color=text_muted)

        if hasattr(self, "btn_sidebar_check"):
            self.btn_sidebar_check.configure(
                hover_color=hover_col,
                text_color=text_muted,
                image=self._icon("refresh", color=text_muted, size=14)
            )

        if hasattr(self, "btn_sidebar_theme"):
            self.btn_sidebar_theme.configure(
                image=self._icon("moon" if is_light else "sun", color=text_primary, size=14),
                hover_color=hover_col,
                text_color=text_primary
            )

        if hasattr(self, "btn_sidebar_collapse"):
            ic_col = "panel_left_open" if getattr(self, "sidebar_collapsed", False) else "panel_left_close"
            self.btn_sidebar_collapse.configure(
                image=self._icon(ic_col, color=text_muted, size=15),
                hover_color=hover_col,
                text_color=text_muted
            )

    def apply_app_theme(self, mode: str):
        """Tüm uygulama (sidebar + üst bar + alt bar + çizelge + açık alt sayfalar) temasını değiştirir."""
        normalized = "dark" if str(mode).strip().lower() == "dark" else "light"
        self.app_theme_mode = normalized
        self.sidebar_theme_mode = normalized
        self.db.set_setting("app_theme", normalized)
        self.db.set_setting("sidebar_theme", normalized)
        theme.set_app_theme(normalized, root=self, db=self.db)

        self.apply_sidebar_theme(normalized)

        c_bg = theme.tok("canvas_bg")
        surf = theme.tok("surface")
        sub = theme.tok("surface_subtle")
        hov = theme.tok("surface_hover")
        bdr = theme.tok("border")
        txt = theme.tok("text_primary")
        muted = theme.tok("text_muted")

        if hasattr(self, "main_container"):
            self.main_container.configure(fg_color=c_bg)
        if hasattr(self, "top_header_frame"):
            self.top_header_frame.configure(fg_color=theme.tok("header_bg"), border_color=bdr)
        if hasattr(self, "lbl_title"):
            self.lbl_title.configure(text_color=txt)
        if hasattr(self, "lbl_header_school"):
            self.lbl_header_school.configure(text_color=muted)
        if hasattr(self, "nav_card"):
            self.nav_card.configure(fg_color=sub, border_color=bdr)
        if hasattr(self, "lbl_week_range"):
            self.lbl_week_range.configure(fg_color=surf, border_color=bdr, text_color=txt)
        if hasattr(self, "btn_prev"):
            self.btn_prev.configure(hover_color=hov, image=self._icon("chevron_left", color=txt, size=15))
        if hasattr(self, "btn_next"):
            self.btn_next.configure(hover_color=hov, image=self._icon("chevron_right", color=txt, size=15))
        if hasattr(self, "btn_today"):
            self.btn_today.configure(fg_color=surf, hover_color=hov, border_color=bdr, text_color=txt)
        if hasattr(self, "action_bar_frame"):
            self.action_bar_frame.configure(fg_color=sub, border_color=bdr)
        if hasattr(self, "btn_shift"):
            self.btn_shift.configure(hover_color=hov, image=self._icon("arrows_left_right", color=txt, size=15))
        if hasattr(self, "btn_quick_print"):
            self.btn_quick_print.configure(hover_color=hov, image=self._icon("printer", color=txt, size=15))
        if hasattr(self, "btn_actions"):
            self.btn_actions.configure(
                fg_color=surf,
                hover_color=hov,
                border_color=bdr,
                text_color=txt,
                image=self._icon("more_horizontal", color=txt, size=14)
            )
        if hasattr(self, "header_actions_box"):
            self.header_actions_box.configure(fg_color=sub, border_color=bdr)
        if hasattr(self, "btn_vp_profile"):
            self.btn_vp_profile.configure(
                fg_color=surf,
                hover_color=hov,
                border_color=bdr,
                text_color=txt,
                image=self._icon("user", color=theme.tok("accent"), size=14)
            )
        if hasattr(self, "footer_frame"):
            self.footer_frame.configure(fg_color=surf, border_color=bdr)
        if hasattr(self, "lbl_status"):
            self.lbl_status.configure(text_color=theme.tok("text_secondary"))
        if hasattr(self, "lbl_last_save"):
            self.lbl_last_save.configure(text_color=muted)
        if hasattr(self, "footer_legend_labels"):
            for l_lbl, l_key in self.footer_legend_labels:
                try:
                    l_lbl.configure(text_color=theme.tok(l_key))
                except Exception:
                    pass
        if hasattr(self, "btn_save"):
            if self.has_unsaved_changes:
                self.btn_save.configure(
                    fg_color=theme.tok("warning_soft"),
                    hover_color=theme.tok("warning_soft_hover"),
                    text_color=theme.tok("warning_text"),
                    image=self._icon("check", color=theme.tok("warning_text"), size=14)
                )
            else:
                self.btn_save.configure(
                    fg_color=theme.tok("success_pill_bg"),
                    hover_color=theme.tok("success_pill_hover"),
                    text_color=theme.tok("success_pill_text"),
                    image=self._icon("check", color=theme.tok("success_pill_text"), size=14)
                )

        self.update_undo_redo_ui()
        self.update_header_info()
        self.update_lan_badge(getattr(self, "_lan_status", "local"), getattr(self, "_lan_detail", ""))

        if hasattr(self, "schedule_grid") and hasattr(self.schedule_grid, "apply_theme"):
            self.schedule_grid.apply_theme()

        for view in getattr(self, "page_views", {}).values():
            if view is getattr(self, "page_weekly", None):
                continue
            try:
                if hasattr(view, "apply_theme"):
                    view.apply_theme()
                else:
                    theme.apply_theme_to_widget_tree(view, normalized)
            except Exception:
                pass

    def toggle_sidebar_theme(self):
        """Uygulama ve sol menü temasını Açık / Koyu arasında tek tıkla değiştirir ve kaydeder."""
        cur = getattr(self, "app_theme_mode", "light")
        new_mode = "dark" if cur == "light" else "light"
        self.apply_app_theme(new_mode)

    def _update_sidebar_active(self, active_key: str):
        is_light = (getattr(self, "sidebar_theme_mode", self.app_theme_mode) == "light")
        sb_mode = "light" if is_light else "dark"
        inactive_hover = theme.tok("sidebar_hover", sb_mode)
        inactive_text = "#334155" if is_light else "#D4D4D8"
        unread_cnt = getattr(self, "_unread_announcements_count", 0)
        f_act = getattr(self, "_sidebar_font_active", None) or ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold")
        f_inact = getattr(self, "_sidebar_font_inactive", None) or ctk.CTkFont(family=FONT_FAMILY, size=13, weight="normal")
        self._sidebar_font_active = f_act
        self._sidebar_font_inactive = f_inact
        icon_map = getattr(self, "sidebar_icon_names", {})
        for key, btn in self.sidebar_buttons.items():
            is_active = (key == active_key)
            txt_col = "#FFFFFF" if is_active else inactive_text
            if not is_active and key == "announcements" and unread_cnt > 0:
                txt_col = "#DC2626" if is_light else "#F87171"
            ic_name = icon_map.get(key)
            cfg = {
                "fg_color": COLOR_PRIMARY if is_active else "transparent",
                "hover_color": COLOR_PRIMARY if is_active else inactive_hover,
                "text_color": txt_col,
                "font": f_act if is_active else f_inact
            }
            if ic_name:
                cfg["image"] = self._icon(ic_name, color=txt_col, size=15)
            btn.configure(**cfg)
            if hasattr(self, "sidebar_indicators") and key in self.sidebar_indicators:
                self.sidebar_indicators[key].configure(
                    fg_color=COLOR_PRIMARY if is_active else "transparent"
                )

    def switch_page(self, key: str):
        if key == "announcements":
            self.open_announcements_dialog()
            return
        if key == "feedback":
            self.open_feedback_dialog()
            return

        if hasattr(self, "current_page_key") and key == self.current_page_key and key != "weekly":
            return

        if key in ("teachers", "locations", "settings") and self.db.is_password_protected():
            title_map = {
                "teachers": "Öğretmen Yönetimi",
                "locations": "Nöbet Yerleri Yönetimi",
                "settings": "Sistem Ayarları"
            }
            self.require_admin_password(
                lambda: self._do_switch_page(key),
                title_map.get(key, "Yönetici Doğrulaması")
            )
            return

        self._do_switch_page(key)

    def _do_switch_page(self, key: str):
        try:
            target_frame = self._get_or_create_page(key)
        except Exception as e:
            logger.error(f"Sayfa açılırken hata ({key}): {e}", exc_info=True)
            messagebox.showerror(
                "Sayfa Yükleme Hatası",
                f"'{key}' sayfası açılırken bir hata oluştu:\n{e}",
                parent=self
            )
            return

        if hasattr(self, "current_page_frame") and self.current_page_frame:
            self.current_page_frame.pack_forget()

        target_frame.pack(fill="both", expand=True)
        self.current_page_frame = target_frame
        self.current_page_key = key

        self._update_sidebar_active(key)
        self._update_header_for_page(key)

    def _get_or_create_page(self, key: str):
        if key in self.page_views:
            view = self.page_views[key]
            if key == "weekly":
                self.schedule_grid.refresh()
                self.update_header_info()
            elif key == "daily_summary":
                view.load_data()
            elif key == "substitution":
                view.load_data()
            elif key == "teachers":
                view.load_teachers()
            elif key == "locations":
                view.load_locations()
            elif key == "distribute":
                view.calculate_preview()
            elif key == "backup":
                view.load_backups()
            return view

        if key == "daily_summary":
            from ui.daily_summary_view import DailySummaryView
            view = DailySummaryView(
                self.content_container,
                db=self.db,
                on_open_substitution=self.open_substitution_dialog,
                on_open_whatsapp=self.open_whatsapp_notice,
                on_navigate=self.switch_page
            )
        elif key == "teachers":
            from ui.teacher_management import TeacherManagementView
            view = TeacherManagementView(
                self.content_container,
                db=self.db,
                on_data_changed=self.on_teachers_data_changed
            )
        elif key == "locations":
            from ui.location_management import LocationManagementView
            view = LocationManagementView(
                self.content_container,
                db=self.db,
                on_data_changed=self.on_locations_data_changed
            )
        elif key == "distribute":
            from ui.distribution_dialog import DistributionView
            view = DistributionView(
                self.content_container,
                db=self.db,
                get_week_start=self.get_current_week_str,
                on_applied=self.on_distribution_applied,
                on_cancel=lambda: self.switch_page("weekly")
            )
        elif key == "import":
            from ui.import_dialog import ImportView
            view = ImportView(
                self.content_container,
                db=self.db,
                on_imported=self.on_import_data_changed,
                on_finish=lambda: self.switch_page("weekly")
            )
        elif key == "reports":
            from ui.reports_view import ReportsView
            view = ReportsView(
                self.content_container,
                db=self.db,
                get_current_week=self.get_current_week_str,
                open_print_preview_callback=self.open_print_preview,
                open_attendance_callback=self.open_attendance_dialog
            )
        elif key == "backup":
            from ui.backup_dialog import BackupView
            view = BackupView(
                self.content_container,
                backup_service=self.backup_service,
                on_restore_complete=self.on_backup_restored,
                on_finish=lambda: self.switch_page("weekly")
            )
        elif key == "settings":
            from ui.settings_dialog import SettingsView
            view = SettingsView(
                self.content_container,
                db=self.db,
                on_saved=self._on_settings_saved,
                on_finish=lambda: self.switch_page("weekly")
            )
        elif key == "substitution":
            from ui.substitution_dialog import SubstitutionView
            view = SubstitutionView(
                self.content_container,
                db=self.db,
                current_week_start=self.get_current_week_str(),
                on_data_changed=self.on_substitution_data_changed,
                on_finish=lambda: self.switch_page("weekly")
            )
        elif key == "guide":
            from ui.guide_view import GuideView
            view = GuideView(
                self.content_container,
                on_finish=lambda: self.switch_page("weekly")
            )
        else:
            view = self.page_weekly

        self.page_views[key] = view
        if getattr(self, "app_theme_mode", "light") == "dark":
            try:
                if hasattr(view, "apply_theme"):
                    view.apply_theme()
                else:
                    theme.apply_theme_to_widget_tree(view, "dark")
            except Exception:
                pass
        return view

    def _update_header_for_page(self, key: str):
        headers = {
            "weekly": ("", "", True),
            "daily_summary": ("GÜNÜN ÖZETİ VE CANLI NÖBET PANOSU", "Günün Nöbetçileri, Boş Sınıflar ve İkame Takibi", False),
            "substitution": ("BOŞ DERS VE NÖBETÇİ İKAME SİSTEMİ", "Gelmeyen Öğretmenler ve Çakışmasız Ders Görevlendirmeleri", True),
            "teachers": ("ÖĞRETMEN YÖNETİMİ", "Öğretmen Listesi, Branşlar ve Müsaitlik Durumları", False),
            "locations": ("NÖBET YERLERİ YÖNETİMİ", "Nöbet Bölgeleri, Kapasiteler ve Sıralama", False),
            "distribute": ("OTOMATİK NÖBET DAĞITIMI", "Akıllı Dağıtım Algoritması ve Adalet Analizi", True),
            "import": ("İÇE AKTARMA MERKEZİ", "e-Okul, Excel, CSV ve Ders Programı Aktarımı", False),
            "reports": ("RAPORLAR", "Resmi belgeler, çizelgeler ve okul çıktılarını tek yerden yönetin.", False),
            "guide": ("KULLANIM KILAVUZU VE YARDIM MERKEZİ", "Resimli Kılavuz, Modül Anlatımları ve Sıkça Sorulan Sorular", False),
            "backup": ("VERİ YEDEKLEME VE GERİ YÜKLEME", "Sistem Veritabanı Yedekleri ve Geri Yükleme", False),
            "settings": ("SİSTEM VE OKUL AYARLARI", "Okul Bilgileri, Zaman Çizelgesi ve Güvenlik Parametreleri", False),
        }
        title, subtitle, show_week_nav = headers.get(key, ("", "", True))
        if hasattr(self, "lbl_title"):
            self.lbl_title.configure(text=title)
        if hasattr(self, "lbl_header_school"):
            self.lbl_header_school.configure(text=subtitle)

        # Değişken başlık bileşenlerini temizle ve soldan sağa sırayla paketle
        if hasattr(self, "nav_card"):
            self.nav_card.pack_forget()
        if hasattr(self, "action_bar_frame"):
            self.action_bar_frame.pack_forget()
        if hasattr(self, "lbl_toolbar_summary"):
            self.lbl_toolbar_summary.pack_forget()
        if hasattr(self, "left_header_box"):
            self.left_header_box.pack_forget()

        if title or subtitle:
            self.left_header_box.pack(side="left", padx=(16, 8), pady=8)

        if show_week_nav:
            if key == "weekly":
                self.nav_card.pack(side="left", padx=(6, 3), pady=10)
                if hasattr(self, "action_bar_frame"):
                    self.action_bar_frame.pack(side="left", padx=(0, 3), pady=10)
                if hasattr(self, "lbl_toolbar_summary"):
                    self.lbl_toolbar_summary.pack(side="left", padx=(4, 6), pady=10)
            else:
                self.nav_card.pack(side="right", padx=(0, 8), pady=10)

    def on_teachers_data_changed(self):
        self.schedule_grid.refresh()
        self.update_header_info()

    def on_locations_data_changed(self):
        self.schedule_grid.build_grid()
        self.schedule_grid.refresh()
        self.update_header_info()

    def on_distribution_applied(self):
        self.schedule_grid.refresh()
        self.on_duty_data_changed()
        self.switch_page("weekly")

    def on_import_data_changed(self):
        self.schedule_grid.build_grid()
        self.schedule_grid.refresh()
        self.update_header_info()

    def on_backup_restored(self):
        self.schedule_grid.build_grid()
        self.schedule_grid.refresh()
        self.update_header_info()

    # --- 2. BİRLEŞTİRİLMİŞ TEK ÜST BAR (SAĞLIKLI HİYERARŞİ & MONOKROM İKONLAR) ---
    def _build_top_header(self):
        hdr_bg = theme.tok("header_bg")
        sub_bg = theme.tok("surface_subtle")
        surf_bg = theme.tok("surface")
        hov_bg = theme.tok("surface_hover")
        bdr_col = theme.tok("border")
        txt_col = theme.tok("text_primary")
        muted_col = theme.tok("text_muted")

        self.top_header_frame = ctk.CTkFrame(
            self.main_container,
            fg_color=hdr_bg,
            corner_radius=0,
            height=58,
            border_width=1,
            border_color=bdr_col
        )
        self.top_header_frame.pack(fill="x", side="top")

        self.left_header_box = ctk.CTkFrame(self.top_header_frame, fg_color="transparent")

        self.lbl_title = ctk.CTkLabel(
            self.left_header_box,
            text="",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=txt_col
        )
        self.lbl_title.pack(anchor="w")

        self.lbl_header_school = ctk.CTkLabel(
            self.left_header_box,
            text="",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color=muted_col
        )
        self.lbl_header_school.pack(anchor="w")

        # Üst Sağ Hızlı Bilgi Kapsülü
        self.header_actions_box = ctk.CTkFrame(
            self.top_header_frame,
            fg_color=sub_bg,
            corner_radius=10,
            border_width=1,
            border_color=bdr_col
        )
        self.header_actions_box.pack(side="right", padx=(0, 6), pady=10)

        # Aktif Müdür Yardımcısı Profili (Nötr kapsül - gereksiz renk rekabeti yok)
        cur_vp = self.db.get_active_vice_principal() if hasattr(self.db, "get_active_vice_principal") else "Müdür Yrd."
        vp_disp = cur_vp
        if len(vp_disp) > 13:
            vp_disp = vp_disp[:12] + "…"
        self.btn_vp_profile = ctk.CTkButton(
            self.header_actions_box,
            text=vp_disp,
            image=self._icon("user", color=theme.tok("accent"), size=14),
            compound="left",
            width=92,
            height=32,
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            fg_color=surf_bg,
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=1,
            border_color=bdr_col,
            corner_radius=8,
            command=self._on_vp_profile_clicked
        )
        self.btn_vp_profile.pack(side="left", padx=(2, 1), pady=2)
        self.vp_tooltip = SimpleTooltip(self.btn_vp_profile, f"Aktif Yönetici: {cur_vp}. Değiştirmek veya ayarları açmak için tıklayın.")

        # Yerel Ağ & Eşitleme Durum Rozeti
        self.btn_lan_badge = ctk.CTkButton(
            self.header_actions_box,
            text="Yerel Mod",
            image=self._icon("globe", color=muted_col, size=14),
            compound="left",
            width=84,
            height=32,
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            fg_color=surf_bg,
            hover_color=hov_bg,
            text_color=muted_col,
            border_width=1,
            border_color=bdr_col,
            corner_radius=8,
            command=self._on_lan_badge_clicked
        )
        self.btn_lan_badge.pack(side="left", padx=(1, 2), pady=2)
        self.lan_tooltip = SimpleTooltip(self.btn_lan_badge, "Ağ Durumu: Yerel veritabanı aktif")

        # Duyurular ve Geri Bildirim yalnızca sol menüde yer alır (üst barda tekrar edilmez)
        self.btn_announcements = None
        self.btn_feedback = None

        # Üst Sol Hafta Gezinme Kapsülü
        self.nav_card = ctk.CTkFrame(
            self.top_header_frame,
            fg_color=sub_bg,
            corner_radius=10,
            border_width=1,
            border_color=bdr_col
        )
        self.nav_card.pack(side="left", padx=(6, 3), pady=10)

        self.btn_undo = None
        self.btn_redo = None

        self.btn_prev = ctk.CTkButton(
            self.nav_card,
            text="",
            image=self._icon("chevron_left", color=txt_col, size=15),
            width=26,
            height=32,
            fg_color="transparent",
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=0,
            corner_radius=8,
            command=self.prev_week
        )
        self.btn_prev.pack(side="left", padx=(2, 1), pady=2)
        SimpleTooltip(self.btn_prev, "Önceki Hafta")

        self.lbl_week_range = ctk.CTkLabel(
            self.nav_card,
            text="",
            height=32,
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            text_color=txt_col,
            fg_color=surf_bg,
            corner_radius=8,
            border_width=1,
            border_color=bdr_col,
            padx=6,
            pady=0
        )
        self.lbl_week_range.pack(side="left", padx=1, pady=2)

        self.btn_next = ctk.CTkButton(
            self.nav_card,
            text="",
            image=self._icon("chevron_right", color=txt_col, size=15),
            width=26,
            height=32,
            fg_color="transparent",
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=0,
            corner_radius=8,
            command=self.next_week
        )
        self.btn_next.pack(side="left", padx=1, pady=2)
        SimpleTooltip(self.btn_next, "Sonraki Hafta")

        self.btn_today = ctk.CTkButton(
            self.nav_card,
            text="Bugün",
            width=46,
            height=32,
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            fg_color=surf_bg,
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=1,
            border_color=bdr_col,
            corner_radius=8,
            command=self.current_week
        )
        self.btn_today.pack(side="left", padx=2, pady=2)
        SimpleTooltip(self.btn_today, "Bu Haftaya Dön")

        div_nav = ctk.CTkFrame(self.nav_card, fg_color=theme.tok("border_subtle"), width=1, height=18)
        div_nav.pack(side="left", padx=2, pady=5)

        self.btn_undo = ctk.CTkButton(
            self.nav_card,
            text="",
            image=self._icon("undo", color=muted_col, size=14),
            width=26,
            height=32,
            fg_color="transparent",
            hover_color=hov_bg,
            text_color=muted_col,
            state="disabled",
            border_width=0,
            corner_radius=8,
            command=self.do_undo
        )
        self.btn_undo.pack(side="left", padx=1, pady=2)
        self.tip_undo = SimpleTooltip(self.btn_undo, "Geri Al (Ctrl+Z)")

        self.btn_redo = ctk.CTkButton(
            self.nav_card,
            text="",
            image=self._icon("redo", color=muted_col, size=14),
            width=26,
            height=32,
            fg_color="transparent",
            hover_color=hov_bg,
            text_color=muted_col,
            state="disabled",
            border_width=0,
            corner_radius=8,
            command=self.do_redo
        )
        self.btn_redo.pack(side="left", padx=(1, 2), pady=2)
        self.tip_redo = SimpleTooltip(self.btn_redo, "İleri Al (Ctrl+Y)")

        # Durum Özeti
        self.lbl_toolbar_summary = ctk.CTkLabel(
            self.top_header_frame,
            text="",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color=theme.tok("success")
        )

    # --- 3. İSTATİSTİK (KPI) KARTLARI (Kullanıcı Talebiyle Kaldırıldı - Dikey Alan Kazanımı) ---
    def _build_kpi_cards(self, parent=None):
        self.kpi_cards_frame = None
        self.kpi_widgets = {}
        self.kpi_card_frames = {}

    # --- 4. ÜST BAŞLIKLA BİRLEŞTİRİLMİŞ BAĞLAMSAL AKSİYON ÇUBUĞU ---
    def _build_action_bar(self, parent=None):
        sub_bg = theme.tok("surface_subtle")
        surf_bg = theme.tok("surface")
        hov_bg = theme.tok("surface_hover")
        bdr_col = theme.tok("border")
        txt_col = theme.tok("text_primary")

        self.action_bar_frame = ctk.CTkFrame(
            self.top_header_frame,
            fg_color=sub_bg,
            corner_radius=10,
            border_width=1,
            border_color=bdr_col
        )
        self.action_bar_frame.pack(side="left", padx=(0, 3), pady=10)

        self.btn_distribute = None
        self.btn_substitution = None

        # 1. Nöbet Kaydır
        self.btn_shift = ctk.CTkButton(
            self.action_bar_frame,
            text="",
            image=self._icon("arrows_left_right", color=txt_col, size=15),
            width=28,
            height=32,
            fg_color="transparent",
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=0,
            corner_radius=8,
            command=self.open_shift_dialog
        )
        self.btn_shift.pack(side="left", padx=(3, 1), pady=2)
        SimpleTooltip(self.btn_shift, "Nöbet Rotasyonu ve Hafta Kaydırma")

        # 2. Baskı Önizleme
        self.btn_quick_print = ctk.CTkButton(
            self.action_bar_frame,
            text="",
            image=self._icon("printer", color=txt_col, size=15),
            width=28,
            height=32,
            fg_color="transparent",
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=0,
            corner_radius=8,
            command=self.open_print_preview
        )
        self.btn_quick_print.pack(side="left", padx=1, pady=2)
        SimpleTooltip(self.btn_quick_print, "Baskı Önizleme ve Yazdır")

        # 3. Tüm İşlemler Popover
        self.btn_actions = ctk.CTkButton(
            self.action_bar_frame,
            text=" ▾",
            image=self._icon("more_horizontal", color=txt_col, size=14),
            compound="left",
            width=44,
            height=32,
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            fg_color=surf_bg,
            hover_color=hov_bg,
            text_color=txt_col,
            border_width=1,
            border_color=bdr_col,
            corner_radius=8,
            command=self.open_unified_actions_menu
        )
        self.btn_actions.pack(side="left", padx=2, pady=2)
        SimpleTooltip(self.btn_actions, "Hafta Aktarma, Çıktılar ve Tüm İşlemler")
        self.btn_week_ops = self.btn_actions
        self.btn_export = self.btn_actions
        self.btn_more = self.btn_actions

        div_b = ctk.CTkFrame(self.action_bar_frame, fg_color=theme.tok("border_subtle"), width=1, height=18)
        div_b.pack(side="left", padx=2, pady=5)

        # 4. Kaydet (Tek Birincil Vurgu Butonu)
        save_txt_col = theme.tok("success_pill_text")
        self.btn_save = ctk.CTkButton(
            self.action_bar_frame,
            text="Kaydet",
            image=self._icon("check", color=save_txt_col, size=14),
            compound="left",
            width=88,
            height=32,
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            fg_color=theme.tok("success_pill_bg"),
            hover_color=theme.tok("success_pill_hover"),
            text_color=save_txt_col,
            border_width=0,
            corner_radius=8,
            command=self.save_changes
        )
        self.btn_save.pack(side="left", padx=(2, 3), pady=2)
        SimpleTooltip(self.btn_save, "Değişiklikleri Kaydet (Ctrl+S)")

        # Çizelge durumu etiketini de aksiyon çubuğundan hemen sonra paketle
        if hasattr(self, "lbl_toolbar_summary"):
            self.lbl_toolbar_summary.pack(side="left", padx=(6, 8), pady=10)

        # Geriye dönük uyumluluk için tk.Menu referansları
        self.week_ops_menu = tk.Menu(self, tearoff=0)
        self.week_ops_menu.add_command(
            label="📅 Sonraki Haftaya Aktar (Birebir Aynı Nöbetler)",
            command=self.quick_copy_next_same
        )
        self.week_ops_menu.add_command(
            label="🔄 Sonraki Haftaya Aktar (1 Gün Kaydırarak)",
            command=lambda: self._copy_next_with_mode("shift_day")
        )
        self.week_ops_menu.add_command(
            label="📍 Sonraki Haftaya Aktar (Nöbet Yerlerini Kaydırarak)",
            command=lambda: self._copy_next_with_mode("shift_loc")
        )
        self.week_ops_menu.add_separator()
        self.week_ops_menu.add_command(
            label="↔ Hızlı Nöbet Kaydır...",
            command=self.quick_shift
        )
        self.week_ops_menu.add_command(
            label="⚙️ Tüm Rotasyon ve Kaydırma Ayarları...",
            command=self.open_shift_dialog
        )

        self.export_menu = tk.Menu(self, tearoff=0)
        self.export_menu.add_command(label="🖨️ Baskı Önizleme ve Yazdırma Penceresi...", command=self.open_print_preview)
        self.export_menu.add_separator()
        self.export_menu.add_command(label="📖 Resmi Günlük Nöbet Defteri / Rapor Sayfası...", command=self.open_duty_log_dialog)
        self.export_menu.add_separator()
        self.export_menu.add_command(label="📄 PDF Belgesi Olarak Kaydet (.pdf)", command=self.export_pdf)
        self.export_menu.add_command(label="📊 Excel Tablosu Olarak Kaydet (.xlsx)", command=self.export_excel)
        self.export_menu.add_command(label="📝 Word Belgesi Olarak Kaydet (.docx)", command=self.export_word)
        self.export_menu.add_command(label="🌐 Yazdırılabilir HTML Sayfası (.html)", command=self.export_html)
        self.export_menu.add_command(label="📑 CSV Listesi Olarak Kaydet (.csv)", command=self.export_csv)
        self.export_menu.add_separator()
        self.export_menu.add_command(label="📚 Ders Programı Rapor Merkezi...", command=lambda: self.switch_page("reports"))
        self.export_menu.add_command(label="📅 Personel Devam Takip Çizelgeleri...", command=self.open_attendance_dialog)
        self.export_menu.add_command(label="💰 Ay Sonu İkame & Ek Ders İcmali...", command=self.open_ek_ders_dialog)

        self.tt_menu = tk.Menu(self, tearoff=0)
        self.tt_menu.add_command(label="📚 Ders Programı Çıktı ve Rapor Merkezi...", command=self.open_timetable_exports)
        self.tt_menu.add_separator()
        self.tt_menu.add_command(label="👤 Öğretmen El Programları (Tüm Öğretmenler PDF)", command=lambda: self.quick_export_timetable("teacher_pdf"))
        self.tt_menu.add_command(label="👤 Öğretmen El Programları (Excel Tablosu)", command=lambda: self.quick_export_timetable("teacher_excel"))
        self.tt_menu.add_separator()
        self.tt_menu.add_command(label="🏫 Sınıf / Şube Ders Programları (Tüm Şubeler PDF)", command=lambda: self.quick_export_timetable("class_pdf"))
        self.tt_menu.add_command(label="🏫 Sınıf / Şube Ders Programları (Excel Tablosu)", command=lambda: self.quick_export_timetable("class_excel"))
        self.tt_menu.add_separator()
        self.tt_menu.add_command(label="📊 Genel Haftalık Çarşaf Program (.xlsx)", command=lambda: self.quick_export_timetable("master_excel"))
        self.tt_menu.add_command(label="🟢 Öğretmen Boş Ders Saatleri Çizelgesi (.xlsx)", command=lambda: self.quick_export_timetable("free_excel"))

        self.more_menu = tk.Menu(self, tearoff=0)
        self.more_menu.add_command(label="📅 Personel Devam Takip Modülü", command=self.open_attendance_dialog)
        self.more_menu.add_command(label="💰 Ay Sonu İkame & Ek Ders İcmali", command=self.open_ek_ders_dialog)
        self.more_menu.add_command(label="📚 Ders Programı Rapor Merkezi", command=lambda: self.switch_page("reports"))
        self.more_menu.add_separator()
        self.more_menu.add_command(label="📅 Aylık Rotasyonlu Nöbet Çizelgesi...", command=self.open_monthly_schedule_dialog)
        self.more_menu.add_command(label="🔄 Nöbet Rotasyon ve Kaydırma Ayarları...", command=self.open_shift_dialog)
        self.more_menu.add_command(label="💾 Sistem Veritabanı Yedekleme...", command=lambda: self.switch_page("backup"))

        self.reports_menu = tk.Menu(self, tearoff=0)
        self.reports_menu.add_command(label="📅 Aylık Rotasyonlu Nöbet Çizelgesi & Kitapçık...", command=self.open_monthly_schedule_dialog)
        self.reports_menu.add_command(label="🖨️ Nöbet Çizelgesi Önizleme & Yazdır", command=self.open_print_preview)
        self.reports_menu.add_command(label="📄 Nöbet Çizelgesi PDF Kaydet", command=self.export_pdf)
        self.reports_menu.add_command(label="📊 Nöbet Çizelgesi Excel Kaydet", command=self.export_excel)
        self.reports_menu.add_separator()
        self.reports_menu.add_command(label="📚 Ders Programı Çıktı ve Rapor Merkezi...", command=lambda: self.switch_page("reports"))
        self.reports_menu.add_command(label="📅 Personel Devam Takip Çizelgeleri...", command=self.open_attendance_dialog)
        self.reports_menu.add_command(label="💰 Ay Sonu İkame & Ek Ders İcmali...", command=self.open_ek_ders_dialog)

    def _close_actions_popover(self):
        """Aksiyonlar popover menüsünü güvenli bir şekilde kapatır."""
        if hasattr(self, "_actions_popover") and self._actions_popover is not None:
            try:
                if self._actions_popover.winfo_exists():
                    self._actions_popover.destroy()
            except Exception:
                pass
            self._actions_popover = None

    def _handle_actions_popover_outside_click(self, event):
        """Popover dışına tıklandığında menüyü kapatır, içine veya tetikleme butonuna tıklandığında izin verir."""
        if not hasattr(self, "_actions_popover") or self._actions_popover is None:
            return
        try:
            if not self._actions_popover.winfo_exists():
                self._actions_popover = None
                return

            x, y = event.x_root, event.y_root

            # Popover sınırları içindeyse kapatma (tıklamanın çalışmasına izin ver)
            px = self._actions_popover.winfo_rootx()
            py = self._actions_popover.winfo_rooty()
            pw = self._actions_popover.winfo_width()
            ph = self._actions_popover.winfo_height()
            if px <= x <= px + pw and py <= y <= py + ph:
                return

            # Tetikleme butonuna tıklandıysa kapatma (kendi toggle mantığı yönetsin)
            if hasattr(self, "btn_actions") and self.btn_actions.winfo_exists():
                bx = self.btn_actions.winfo_rootx()
                by = self.btn_actions.winfo_rooty()
                bw = self.btn_actions.winfo_width()
                bh = self.btn_actions.winfo_height()
                if bx <= x <= bx + bw and by <= y <= by + bh:
                    return
        except Exception:
            pass

        self._close_actions_popover()

    def open_unified_actions_menu(self):
        """Klasik Windows menüsü yerine yuvarlatılmış, kategorili Modern CustomTkinter Popover Menüsü açar."""
        if hasattr(self, "_actions_popover") and self._actions_popover is not None:
            try:
                if self._actions_popover.winfo_exists():
                    self._close_actions_popover()
                    return
            except Exception:
                self._actions_popover = None

        pop = tk.Toplevel(self)
        pop.wm_overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.configure(bg=theme.tok("border"))
        self._actions_popover = pop

        # Dışarı tıklandığında menüyü kapatmak için global listener (tek seferlik bağlanır)
        if not getattr(self, "_actions_popover_listener_bound", False):
            self._actions_popover_listener_bound = True
            self.bind_all("<Button-1>", self._handle_actions_popover_outside_click, add="+")
            self.bind_all("<Escape>", lambda e: self._close_actions_popover(), add="+")

        # Butonun hemen altına veya ekrana sığacak şekilde konumlandır
        self.update_idletasks()
        x = self.btn_actions.winfo_rootx()
        y = self.btn_actions.winfo_rooty() + self.btn_actions.winfo_height() + 4
        pop_w = 320
        pop_h = 505

        screen_h = self.winfo_screenheight()
        if y + pop_h > screen_h - 40:
            y = max(10, self.btn_actions.winfo_rooty() - pop_h - 4)

        pop.wm_geometry(f"{pop_w}x{pop_h}+{x}+{y}")

        card = ctk.CTkFrame(
            pop,
            fg_color=theme.tok("surface"),
            corner_radius=12,
            border_width=1,
            border_color=theme.tok("border")
        )
        card.pack(fill="both", expand=True)

        def _run_and_close(cmd):
            self._close_actions_popover()
            if cmd:
                def _safe_run():
                    try:
                        cmd()
                    except Exception as e:
                        logger.error(f"Menü komutu çalıştırılırken hata: {e}", exc_info=True)
                        messagebox.showerror("Hata", f"İşlem çalıştırılırken hata oluştu:\n{e}", parent=self)
                self.after(20, _safe_run)

        def _add_section_header(title_txt):
            lbl = ctk.CTkLabel(
                card,
                text=title_txt,
                font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                text_color=theme.tok("text_muted")
            )
            lbl.pack(anchor="w", padx=12, pady=(8, 2))

        def _add_menu_btn(icon_name, label_txt, cmd, accent=False):
            t_col = theme.tok("accent_soft_text") if accent else theme.tok("text_primary")
            btn = ctk.CTkButton(
                card,
                text=f"  {label_txt}",
                image=self._icon(icon_name, color=t_col, size=14),
                compound="left",
                height=32,
                anchor="w",
                font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold" if accent else "normal"),
                fg_color=theme.tok("accent_soft") if accent else "transparent",
                hover_color=theme.tok("accent_soft_hover") if accent else theme.tok("surface_hover"),
                text_color=t_col,
                border_width=0,
                corner_radius=8,
                command=lambda: _run_and_close(cmd)
            )
            btn.pack(fill="x", padx=6, pady=1)

        def _add_sep():
            sep = ctk.CTkFrame(card, fg_color=theme.tok("border_subtle"), height=1)
            sep.pack(fill="x", padx=10, pady=4)

        _add_section_header("ÖNCELİKLİ OPERASYONLAR")
        _add_menu_btn("repeat", "Boş Ders İkame Sistemi Asistanı", self.open_substitution_dialog, accent=True)

        _add_sep()
        _add_section_header("SONRAKİ HAFTAYA AKTARIM")
        _add_menu_btn("copy", "Aynısını Sonraki Haftaya Aktar", self.quick_copy_next_same, accent=True)
        _add_menu_btn("repeat", "1 Gün Kaydırarak Aktar (Pzt ➔ Sal)", lambda: self._copy_next_with_mode("shift_day"))
        _add_menu_btn("map_pin", "Nöbet Yerlerini Kaydırarak Aktar", lambda: self._copy_next_with_mode("shift_loc"))
        _add_menu_btn("zap", "Son Ayarla Hızlı Kaydır", self.quick_shift)

        _add_sep()
        _add_section_header("BELGE & ÇIKTI MERKEZİ")
        _add_menu_btn("file_text", "Nöbet Çizelgesi PDF İndir (.pdf)", self.export_pdf)
        _add_menu_btn("bar_chart", "Nöbet Çizelgesi Excel İndir (.xlsx)", self.export_excel)
        _add_menu_btn("file_text", "Nöbet Çizelgesi Word İndir (.docx)", self.export_word)
        _add_menu_btn("book_open", "Ders Programı Çıktıları (El Programı)", self.open_timetable_exports)
        _add_menu_btn("calendar", "Personel Devam Takip Çizelgesi", self.open_attendance_dialog)
        _add_menu_btn("scale", "Ay Sonu İkame & Ek Ders İcmali", self.open_ek_ders_dialog)

        _add_sep()
        _add_menu_btn("type", "Görünüm & Yazı Tipi Ayarları...", lambda: self.open_settings("font"))

    # --- 5. ÇALIŞMA ALANI (GRID + SAĞ DETAY PANELİ) ---
    def _build_workspace(self, parent=None):
        target = parent if parent is not None else self.main_container
        self.workspace_frame = ctk.CTkFrame(target, fg_color="transparent")
        self.workspace_frame.pack(fill="both", expand=True, padx=16, pady=(10, 8))

        # Tablo Izgara Alanı
        self.grid_container = ttk.Frame(self.workspace_frame)
        self.grid_container.pack(side="left", fill="both", expand=True)

        self.schedule_grid = ScheduleGrid(
            parent=self.grid_container,
            db=self.db,
            duty_service=self.duty_service,
            get_current_week=self.get_current_week_str,
            on_data_changed=self.on_duty_data_changed,
            on_cell_selected=self.on_cell_selected,
            on_open_whatsapp=self.open_whatsapp_notice,
                on_navigate=self.switch_page
        )
        self.schedule_grid.pack(fill="both", expand=True)

        # Sağ panel tamamen kaldırıldı; çizelge tüm ekran genişliğini kullanır.
        self.detail_panel = None
        self.is_detail_open = False

    def on_cell_selected(self, cell):
        pass

    def close_detail_panel(self):
        pass

    def show_detail_panel(self, cell):
        pass

    # --- 6. ALT BİLGİ / DURUM ÇUBUĞU / LEGEND (TEMİZ RENK NOKTALARI) ---
    def _build_footer(self, parent=None):
        target = parent if parent is not None else self.main_container
        surf = theme.tok("surface")
        bdr = theme.tok("border")
        self.footer_frame = ctk.CTkFrame(target, fg_color=surf, height=34, corner_radius=0, border_width=1, border_color=bdr)
        self.footer_frame.pack(fill="x", side="bottom")

        # Sol Gösterge (Legend)
        legend_box = ctk.CTkFrame(self.footer_frame, fg_color="transparent")
        legend_box.pack(side="left", padx=12, pady=4)

        badges = [
            ("Normal", "#CBD5E1", "text_primary"),
            ("Sabit", "#D97706", "warning_text"),
            ("Eksik", "#DC2626", "danger_text"),
            ("Kapalı", "#64748B", "text_muted"),
            ("Seçili", "#2563EB", "accent_soft_text"),
        ]
        self.footer_legend_labels = []
        for txt, dot_color, txt_token in badges:
            item_fr = ctk.CTkFrame(legend_box, fg_color="transparent")
            item_fr.pack(side="left", padx=(0, 12))
            dot = ctk.CTkFrame(item_fr, width=8, height=8, corner_radius=4, fg_color=dot_color)
            dot.pack(side="left", padx=(0, 5))
            dot.pack_propagate(False)
            lbl = ctk.CTkLabel(
                item_fr,
                text=txt,
                font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                text_color=theme.tok(txt_token)
            )
            lbl.pack(side="left")
            self.footer_legend_labels.append((lbl, txt_token))

        # Sağ: Son Kayıt Zamanı & Kaydedilmemiş Değişiklik Rozeti (Kesilmemesi için önce sağa sabitlenir)
        self.footer_right_box = ctk.CTkFrame(self.footer_frame, fg_color="transparent")
        self.footer_right_box.pack(side="right", padx=(6, 12))

        self.lbl_last_save = ctk.CTkLabel(
            self.footer_right_box,
            text=f"Son kayıt: Bugün {datetime.datetime.now().strftime('%H:%M')}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11),
            text_color=theme.tok("text_muted"),
            anchor="e"
        )
        self.lbl_last_save.pack(side="right")

        self.lbl_unsaved_badge = ctk.CTkLabel(
            self.footer_right_box,
            text="Kaydedilmemiş değişiklik",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            fg_color=theme.tok("warning_soft"),
            text_color=theme.tok("warning_text"),
            corner_radius=6,
            padx=8,
            pady=2
        )

        # Orta: Durum Mesajı (Dar ekranda esnek daralır, sağ bloğu itmez)
        self.lbl_status = ctk.CTkLabel(
            self.footer_frame,
            text="Hazır. Öğretmenleri sürükleyerek veya tıklayarak detayını inceleyebilirsiniz.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=theme.tok("text_secondary"),
            anchor="w"
        )
        self.lbl_status.pack(side="left", fill="x", expand=True, padx=(4, 8))

    def open_week_ops_menu(self):
        try:
            x = self.btn_week_ops.winfo_rootx()
            y = self.btn_week_ops.winfo_rooty() + self.btn_week_ops.winfo_height()
            self.week_ops_menu.tk_popup(x, y)
        finally:
            self.week_ops_menu.grab_release()

    def open_export_menu(self):
        try:
            x = self.btn_export.winfo_rootx()
            y = self.btn_export.winfo_rooty() + self.btn_export.winfo_height()
            self.export_menu.tk_popup(x, y)
        finally:
            self.export_menu.grab_release()

    def open_tt_export_menu(self):
        try:
            x = self.winfo_pointerx()
            y = self.winfo_pointery()
            self.tt_menu.tk_popup(x, y)
        finally:
            self.tt_menu.grab_release()

    def open_more_menu(self):
        try:
            x = self.btn_more.winfo_rootx()
            y = self.btn_more.winfo_rooty() + self.btn_more.winfo_height()
            self.more_menu.tk_popup(x, y)
        finally:
            self.more_menu.grab_release()

    def open_reports_menu(self):
        self.switch_page("reports")

    def update_header_info(self):
        school = self.db.get_school_info()
        short_name = (school.name[:34] + "…") if school.name and len(school.name) > 35 else (school.name or "Okul Nöbet Sistemi")
        if hasattr(self, "current_page_key") and self.current_page_key != "weekly":
            self.lbl_header_school.configure(text=f"{short_name} • {school.academic_year}")
        else:
            self.lbl_header_school.configure(text="")
        if hasattr(self, "lbl_sidebar_school"):
            self.lbl_sidebar_school.configure(text=school.name if school.name else "Okul Yönetim Sistemi")
        if hasattr(self, "lbl_sidebar_year"):
            sb_mode = "light" if getattr(self, "sidebar_theme_mode", self.app_theme_mode) == "light" else "dark"
            self.lbl_sidebar_year.configure(text=f"{school.academic_year or '2026-2027'} Eğitim Yılı")
        if hasattr(self, "lbl_sidebar_principal"):
            self.lbl_sidebar_principal.configure(text=f"Müdür: {school.principal_name}" if school.principal_name else "Müdürlük")
        if hasattr(self, "btn_vp_profile") and hasattr(self.db, "get_active_vice_principal"):
            active_vp = self.db.get_active_vice_principal()
            vp_disp = active_vp
            if len(vp_disp) > 13:
                vp_disp = vp_disp[:12] + "…"
            self.btn_vp_profile.configure(
                text=vp_disp,
                image=self._icon("user", color=theme.tok("accent"), size=14)
            )
            if hasattr(self, "vp_tooltip") and self.vp_tooltip:
                self.vp_tooltip.text = f"Aktif Yönetici: {active_vp}. Değiştirmek veya ayarları açmak için tıklayın." 

        end_date = self.current_week_start + datetime.timedelta(days=4)
        m_start = TURKISH_MONTHS[self.current_week_start.month] if 1 <= self.current_week_start.month <= 12 else ""
        m_end = TURKISH_MONTHS[end_date.month] if 1 <= end_date.month <= 12 else ""
        if self.current_week_start.month == end_date.month:
            week_str = f"{self.current_week_start.day} – {end_date.day} {m_end} {end_date.year}"
        else:
            week_str = f"{self.current_week_start.day} {m_start} – {end_date.day} {m_end} {end_date.year}"
        self.lbl_week_range.configure(text=week_str)

        # KPI İstatistiklerini Hesapla ve Güncelle
        teachers = self.db.get_teachers(active_only=True)
        active_count = len(teachers)

        matrix = self.duty_service.get_grid_matrix(self.get_current_week_str())
        locations = matrix["locations"]
        days = matrix["days"]
        closed_slots = matrix.get("closed_slots", set())
        assign_map = matrix["assignments"]

        open_keys = [
            (d.id, loc.id, s)
            for d in days
            for loc in locations
            for s in range(loc.capacity)
            if (d.id, loc.id, s) not in closed_slots
        ]
        total_slots = len(open_keys)
        filled_count = sum(1 for k in open_keys if assign_map.get(k) and assign_map[k].teacher_id)
        missing_count = max(0, total_slots - filled_count)
        fixed_count = sum(1 for k in open_keys if assign_map.get(k) and assign_map[k].fixed and assign_map[k].teacher_id)
        rate_pct = int(filled_count / total_slots * 100) if total_slots > 0 else 0

        if hasattr(self, "lbl_toolbar_summary"):
            if getattr(self, "current_page_key", "weekly") == "weekly":
                if total_slots > 0 and filled_count == total_slots:
                    self.lbl_toolbar_summary.configure(
                        text=f"✓ Tüm Nöbetler Dağıtıldı ({filled_count} Görev)",
                        text_color=theme.tok("success")
                    )
                elif missing_count > 0:
                    self.lbl_toolbar_summary.configure(
                        text=f"{missing_count} Nöbet Boşta ({filled_count}/{total_slots})",
                        text_color=theme.tok("warning")
                    )
                else:
                    self.lbl_toolbar_summary.configure(text="")
            else:
                self.lbl_toolbar_summary.configure(text="")

        if hasattr(self, "kpi_widgets"):
            if "teachers" in self.kpi_widgets:
                self.kpi_widgets["teachers"][0].configure(text=str(active_count))
            if "filled" in self.kpi_widgets:
                self.kpi_widgets["filled"][0].configure(text=f"{filled_count} / {total_slots}")
            if "missing" in self.kpi_widgets:
                self.kpi_widgets["missing"][0].configure(text=str(missing_count))
                if hasattr(self, "kpi_card_frames") and "missing" in self.kpi_card_frames:
                    if missing_count > 0:
                        self.kpi_card_frames["missing"].configure(fg_color="#FEF2F2", border_color="#FCA5A5")
                        self.kpi_widgets["missing"][0].configure(text_color="#DC2626")
                    else:
                        self.kpi_card_frames["missing"].configure(fg_color="#FFFFFF", border_color="#E2E8F0")
                        self.kpi_widgets["missing"][0].configure(text_color="#059669")
            if "fixed" in self.kpi_widgets:
                self.kpi_widgets["fixed"][0].configure(text=str(fixed_count))
            if "rate" in self.kpi_widgets:
                self.kpi_widgets["rate"][0].configure(text=f"%{rate_pct}")
                rate_color = "#059669" if rate_pct == 100 else ("#D97706" if rate_pct > 0 else "#64748B")
                self.kpi_widgets["rate"][0].configure(text_color=rate_color)

    def prev_week(self):
        self.current_week_start -= datetime.timedelta(days=7)
        self.update_header_info()
        self.schedule_grid.refresh()

    def advance_to_next_week(self):
        """Haftayı 1 hafta ileri alır ve arayüzü günceller."""
        self.current_week_start += datetime.timedelta(days=7)
        self.update_header_info()
        self.schedule_grid.refresh()

    def next_week(self):
        old_week_str = self.get_current_week_str()
        target_week_start = self.current_week_start + datetime.timedelta(days=7)
        target_week_str = target_week_start.isoformat()

        has_src = self.db.has_assigned_duties_for_week(old_week_str)
        has_tgt = self.db.has_assigned_duties_for_week(target_week_str)

        self.current_week_start = target_week_start

        # Kaynak haftada nöbet varsa ve hedef hafta henüz boşsa tercihe göre otomatik aktar
        if has_src and not has_tgt:
            carry_mode = self.db.get_setting("week_carry_mode", "same")
            if carry_mode == "same":
                self.duty_service.copy_week_to_next(old_week_str, target_week_str, shift_mode="same")
                self.on_duty_data_changed()
                self.lbl_status.configure(text=f"✔ Önceki haftanın nöbet çizelgesi aynen bu haftaya aktarıldı. (Geri almak için: Ctrl+Z)")
            elif carry_mode == "shift_day":
                self.duty_service.copy_week_to_next(old_week_str, target_week_str, shift_mode="shift_day", shift_steps=1)
                self.on_duty_data_changed()
                self.lbl_status.configure(text=f"✔ Önceki haftanın nöbet çizelgesi 1 gün kaydırılarak aktarıldı. (Geri almak için: Ctrl+Z)")
            elif carry_mode == "shift_loc":
                self.duty_service.copy_week_to_next(old_week_str, target_week_str, shift_mode="shift_loc", shift_steps=1)
                self.on_duty_data_changed()
                self.lbl_status.configure(text=f"✔ Önceki haftanın nöbet çizelgesi yerler kaydırılarak aktarıldı. (Geri almak için: Ctrl+Z)")

        self.update_header_info()
        self.schedule_grid.refresh()

    def current_week(self):
        today = datetime.date.today()
        # Pazartesiye çek
        self.current_week_start = today - datetime.timedelta(days=today.weekday())
        self.update_header_info()
        self.schedule_grid.refresh()

    def quick_copy_next_same(self):
        """Mevcut haftanın nöbetlerini birebir bir sonraki haftaya aktarır ve o haftaya geçer."""
        cur_week_str = self.get_current_week_str()
        if not self.db.has_assigned_duties_for_week(cur_week_str):
            messagebox.showwarning("Uyarı", "Aktarılacak nöbet bulunamadı. Lütfen önce bu haftaya nöbet dağıtımı yapınız.")
            return

        next_dt = self.current_week_start + datetime.timedelta(days=7)
        next_week_str = next_dt.isoformat()

        success = self.duty_service.copy_week_to_next(cur_week_str, next_week_str, shift_mode="same")
        if success:
            self.current_week_start = next_dt
            self.update_header_info()
            self.schedule_grid.refresh()
            self.on_duty_data_changed()
            self.lbl_status.configure(text=f"✔ Nöbetler birebir sonraki haftaya ({next_week_str}) aktarıldı. (Geri almak için: Ctrl+Z)")

    def open_copy_menu(self):
        """Sonraki haftaya aktarma seçenekleri açılır menüsü."""
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(
            label="📋 Aynısını Sonraki Haftaya Aktar (Birebir Kopyala)",
            command=self.quick_copy_next_same
        )
        menu.add_command(
            label="🔄 1 Gün Kaydırarak Sonraki Haftaya Aktar (Pzt ➔ Sal ...)",
            command=lambda: self._copy_next_with_mode("shift_day")
        )
        menu.add_command(
            label="📍 Nöbet Yerlerini Kaydırarak Sonraki Haftaya Aktar",
            command=lambda: self._copy_next_with_mode("shift_loc")
        )
        menu.add_separator()
        menu.add_command(
            label="⚙️ Tüm Rotasyon ve Kaydırma Ayarları...",
            command=self.open_shift_dialog
        )
        try:
            x = self.winfo_pointerx()
            y = self.winfo_pointery()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _copy_next_with_mode(self, mode: str):
        cur_week_str = self.get_current_week_str()
        if not self.db.has_assigned_duties_for_week(cur_week_str):
            messagebox.showwarning("Uyarı", "Aktarılacak nöbet bulunamadı. Lütfen önce bu haftaya nöbet dağıtımı yapınız.")
            return

        next_dt = self.current_week_start + datetime.timedelta(days=7)
        next_week_str = next_dt.isoformat()

        success = self.duty_service.copy_week_to_next(cur_week_str, next_week_str, shift_mode=mode, shift_steps=1)
        if success:
            self.current_week_start = next_dt
            self.update_header_info()
            self.schedule_grid.refresh()
            self.on_duty_data_changed()
            desc = "1 gün kaydırılarak" if mode == "shift_day" else "yerler kaydırılarak"
            self.lbl_status.configure(text=f"✔ Nöbetler {desc} sonraki haftaya ({next_week_str}) aktarıldı. (Geri almak için: Ctrl+Z)")

    def on_duty_data_changed(self, show_undo_toast: bool = True):
        self.has_unsaved_changes = True
        self.update_header_info()
        self.lbl_status.configure(text="Çizelgede değişiklik yapıldı. [Kaydet] ile kalıcı yapabilirsiniz.")
        if hasattr(self, "lbl_unsaved_badge"):
            try:
                self.lbl_unsaved_badge.configure(
                    fg_color=theme.tok("warning_soft"),
                    text_color=theme.tok("warning_text")
                )
                self.lbl_unsaved_badge.pack(side="right", padx=(0, 8))
            except Exception:
                pass
        if hasattr(self, "btn_save") and self.btn_save:
            w_txt = theme.tok("warning_text")
            self.btn_save.configure(
                text="Kaydet",
                image=self._icon("check", color=w_txt, size=14),
                fg_color=theme.tok("warning_soft"),
                hover_color=theme.tok("warning_soft_hover"),
                text_color=w_txt
            )
        if show_undo_toast and hasattr(self, "undo_manager") and self.undo_manager.can_undo():
            self.show_toast(
                "Çizelgede değişiklik yapıldı.",
                "info",
                duration_ms=4200,
                action_text="Geri Al",
                action_command=self.do_undo,
            )

    def update_undo_redo_ui(self):
        can_u = self.undo_manager.can_undo()
        can_r = self.undo_manager.can_redo()
        active_col = theme.tok("text_primary")
        muted_col = theme.tok("text_muted")
        if hasattr(self, "btn_undo") and self.btn_undo:
            col_u = active_col if can_u else muted_col
            self.btn_undo.configure(
                state="normal" if can_u else "disabled",
                text_color=col_u,
                image=self._icon("undo", color=col_u, size=14)
            )
            desc_u = self.undo_manager.get_undo_description()
            if hasattr(self, "tip_undo") and self.tip_undo:
                self.tip_undo.text = f"Geri Al: {desc_u} (Ctrl+Z)" if desc_u else "Geri Al (Ctrl+Z)"

        if hasattr(self, "btn_redo") and self.btn_redo:
            col_r = active_col if can_r else muted_col
            self.btn_redo.configure(
                state="normal" if can_r else "disabled",
                text_color=col_r,
                image=self._icon("redo", color=col_r, size=14)
            )
            desc_r = self.undo_manager.get_redo_description()
            if hasattr(self, "tip_redo") and self.tip_redo:
                self.tip_redo.text = f"İleri Al: {desc_r} (Ctrl+Y)" if desc_r else "İleri Al (Ctrl+Y)" 

    # --- Akıllı Fonksiyonlar: WhatsApp & Puantaj ---
    def open_whatsapp_notice(self, teacher=None, week_start=None):
        """Haftalık nöbet WhatsApp bildirim merkezini açar."""
        from ui.whatsapp_dialog import WhatsAppDutyNoticeDialog
        wk = week_start or self.get_current_week_str()
        t_id = teacher.id if hasattr(teacher, "id") else (teacher if isinstance(teacher, str) else None)
        dlg = WhatsAppDutyNoticeDialog(self, self.db, wk, initial_teacher_id=t_id)
        self._theme_dialog(dlg)

    def open_kbs_puantaj_export(self):
        """Aylık KBS nöbet ek ders puantajı diyalogunu açar."""
        self.show_reports_view()
        if hasattr(self, "reports_view"):
            self.reports_view._open_kbs_puantaj_dialog()

    def navigate_to_teacher(self, teacher_id: str):
        """Çizelgeye gidip öğretmenin bulunduğu nöbet hücresini seçer."""
        self.show_weekly_view()
        if hasattr(self, "schedule_grid"):
            self.schedule_grid.highlight_teacher(teacher_id)

    def do_undo(self):
        if self.undo_manager.undo():
            self.schedule_grid.refresh()
            self.on_duty_data_changed(show_undo_toast=False)
            self.lbl_status.configure(text="Son işlem geri alındı.")
            self.show_toast("Son işlem geri alındı (Ctrl+Z)", "info")

    def do_redo(self):
        if self.undo_manager.redo():
            self.schedule_grid.refresh()
            self.on_duty_data_changed(show_undo_toast=False)
            self.lbl_status.configure(text="Geri alınan işlem tekrar uygulandı.")
            self.show_toast("İşlem tekrar uygulandı (Ctrl+Y)", "info")

    def save_changes(self):
        self.has_unsaved_changes = False
        now_str = datetime.datetime.now().strftime('%H:%M')
        if hasattr(self, "lbl_unsaved_badge"):
            try:
                self.lbl_unsaved_badge.pack_forget()
            except Exception:
                pass
        if hasattr(self, "lbl_last_save"):
            self.lbl_last_save.configure(text=f"Son kayıt: Bugün {now_str}")
        if hasattr(self, "btn_save") and self.btn_save:
            s_bg = theme.tok("success_pill_bg")
            s_hov = theme.tok("success_pill_hover")
            s_txt = theme.tok("success_pill_text")
            s_icon = self._icon("check", color=s_txt, size=14)
            self.btn_save.configure(
                text="Kaydedildi",
                image=s_icon,
                fg_color=s_bg,
                hover_color=s_hov,
                text_color=s_txt
            )
            self.after(1800, lambda: self.btn_save.configure(
                text="Kaydet",
                image=self._icon("check", color=theme.tok("success_pill_text"), size=14),
                fg_color=theme.tok("success_pill_bg"),
                hover_color=theme.tok("success_pill_hover"),
                text_color=theme.tok("success_pill_text")
            ) if hasattr(self, "btn_save") and not self.has_unsaved_changes else None)
        self.lbl_status.configure(text="Tüm değişiklikler başarıyla veritabanına kaydedildi.")
        messagebox.showinfo("Kayıt", "Tüm değişiklikler başarıyla veritabanına kaydedildi.", parent=self, toast=True)

    # --- Diyaloglar ---
    def require_admin_password(self, callback, action_title: str = "Yönetici Doğrulaması"):
        """Eğer yönetici şifresi aktifse şifre modalını açar, doğrulanırsa callback çalıştırır."""
        if not self.db.is_password_protected():
            callback()
            return
        from ui.password_dialog import AdminPasswordDialog
        AdminPasswordDialog(self, self.db, on_success=callback, title_text=action_title)

    def open_auto_distribution(self):
        self.switch_page("distribute")

    def quick_shift(self):
        from ui.shift_dialog import execute_shift
        mode = self.db.get_setting("last_shift_mode", "copy_next_shift_day")
        preserve = self.db.get_setting("last_shift_preserve", "1") == "1"
        week_str = self.get_current_week_str()

        is_next = mode in ("copy_next_week", "copy_next_shift_day", "copy_next_shift_loc", "copy_next_same")

        try:
            desc = execute_shift(self.duty_service, week_str, mode, preserve)
            if is_next:
                self.current_week_start += datetime.timedelta(days=7)
            self.update_header_info()
            self.schedule_grid.refresh()
            self.on_duty_data_changed()
            self.lbl_status.configure(
                text=f"✔ Nöbetler son ayara göre uygulandı ({desc}). Geri almak için: Ctrl+Z | Ayarlar: ▾ butonu"
            )
        except Exception as e:
            logger.error(f"Hızlı kaydırma hatası: {e}")
            messagebox.showerror("Hata", f"Kaydırma işlemi başarısız:\n{e}")

    def open_shift_dialog(self):
        from ui.shift_dialog import ShiftDialog
        dlg = ShiftDialog(
            parent=self,
            db=self.db,
            duty_service=self.duty_service,
            current_week_str=self.get_current_week_str(),
            on_applied=lambda: [self.schedule_grid.refresh(), self.on_duty_data_changed()],
            advance_week_callback=self.advance_to_next_week
        )
        self._theme_dialog(dlg)

    def open_monthly_schedule_dialog(self):
        from ui.monthly_schedule_dialog import MonthlyScheduleDialog
        dlg = MonthlyScheduleDialog(
            parent=self,
            db=self.db,
            duty_service=self.duty_service,
            current_week_str=self.get_current_week_str(),
            on_applied=lambda: [self.schedule_grid.refresh(), self.on_duty_data_changed()]
        )
        self._theme_dialog(dlg)

    def open_teachers(self):
        self.switch_page("teachers")

    def open_locations(self):
        self.switch_page("locations")

    def open_import(self):
        self.switch_page("import")

    def open_backup(self):
        self.switch_page("backup")

    def open_settings(self, initial_tab=None):
        view = self.switch_page("settings")
        if initial_tab and hasattr(view, "select_tab"):
            view.select_tab(initial_tab)

    def _on_settings_saved(self):
        try:
            from ui.theme import load_theme_settings, setup_styles
            load_theme_settings(self.db)
            setup_styles(self, self.db)
            self._update_all_ui_fonts()
            self.update_header_info()
            self.schedule_grid.build_grid()
            self.schedule_grid.refresh()
            self.apply_app_theme(getattr(self, "app_theme_mode", "light"))
        except Exception as e:
            logger.error(f"Arayüz güncellenirken hata: {e}", exc_info=True)

    def _update_all_ui_fonts(self):
        import ui.theme as theme
        fam = theme.FONT_FAMILY
        ui_sz = theme.FONT_SIZE_UI

        # Menü fontları
        menu_font = (fam, ui_sz)
        if hasattr(self, "export_menu"):
            try:
                self.export_menu.configure(font=menu_font)
            except Exception:
                pass
        if hasattr(self, "tt_menu"):
            try:
                self.tt_menu.configure(font=menu_font)
            except Exception:
                pass

        # Üst Başlıklar
        if hasattr(self, "lbl_header_title"):
            try:
                self.lbl_header_title.configure(font=ctk.CTkFont(family=fam, size=theme.FONT_SIZE_PAGE_TITLE, weight="bold"))
            except Exception:
                pass
        if hasattr(self, "lbl_header_school"):
            try:
                self.lbl_header_school.configure(font=ctk.CTkFont(family=fam, size=theme.FONT_SIZE_SECONDARY))
            except Exception:
                pass

        # Hafta Gezinme Kartı
        if hasattr(self, "lbl_week_range"):
            try:
                self.lbl_week_range.configure(font=ctk.CTkFont(family=fam, size=ui_sz, weight="bold"))
            except Exception:
                pass

        # KPI Kartları (Rakamlar ve alt başlıklar)
        if hasattr(self, "kpi_widgets"):
            for val_lbl, sub_lbl in self.kpi_widgets.values():
                try:
                    val_lbl.configure(font=ctk.CTkFont(family=fam, size=theme.FONT_SIZE_KPI_VALUE, weight="bold"))
                    sub_lbl.configure(font=ctk.CTkFont(family=fam, size=theme.FONT_SIZE_SECONDARY, weight="bold"))
                except Exception:
                    pass

        # Tüm butonları ve aksiyon elemanlarını dinamik güncelle
        def _recursive_update_buttons(w):
            try:
                if isinstance(w, ctk.CTkButton):
                    w.configure(font=ctk.CTkFont(family=fam, size=ui_sz, weight="bold"))
            except Exception:
                pass
            for child in w.winfo_children():
                _recursive_update_buttons(child)

        if hasattr(self, "sidebar_frame"):
            _recursive_update_buttons(self.sidebar_frame)
        if hasattr(self, "top_header_frame"):
            _recursive_update_buttons(self.top_header_frame)
        if hasattr(self, "action_bar_frame"):
            _recursive_update_buttons(self.action_bar_frame)
        if hasattr(self, "footer_frame"):
            _recursive_update_buttons(self.footer_frame)
        if hasattr(self, "detail_panel") and self.detail_panel:
            _recursive_update_buttons(self.detail_panel)

    def open_print_preview(self, approval_date: Optional[str] = None):
        """Haftalık nöbet çizelgesini Evrensel Baskı ve Önizleme Merkezi'nde açar."""
        from ui.preview_dialog import PrintPreviewDialog
        import tempfile
        week = self.get_current_week_str()
        default_name = f"Nobet_Cizelgesi_{week}"

        tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp_pdf.close()
        tmp_html = tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8")
        tmp_html.close()
        try:
            self.export_service.export_pdf(week, Path(tmp_pdf.name), approval_date=approval_date)
            self.export_service.export_html(week, Path(tmp_html.name), approval_date=approval_date)
            PrintPreviewDialog(
                parent=self,
                title=f"Haftalık Nöbet Çizelgesi Önizleme ({week})",
                pdf_path=tmp_pdf.name,
                html_path=tmp_html.name,
                default_filename=default_name
            )
        except Exception as e:
            logger.error(f"Önizleme açılırken hata: {e}", exc_info=True)
            messagebox.showerror("Hata", f"Baskı önizleme oluşturulamadı:\n{e}", parent=self)

    def open_substitution_dialog(self, date_str: Optional[str] = None):
        self.switch_page("substitution")
        if date_str:
            sub_view = self.page_views.get("substitution")
            if sub_view and hasattr(sub_view, "set_date"):
                sub_view.set_date(date_str)

    def on_substitution_data_changed(self):
        if "daily_summary" in self.page_views:
            try:
                self.page_views["daily_summary"].load_data()
            except Exception as e:
                logger.warning(f"daily_summary load_data hatası: {e}")
        self.schedule_grid.refresh()
        self.update_header_info()

    def open_attendance_dialog(self):
        from ui.attendance_dialog import AttendanceDialog
        dlg = AttendanceDialog(
            parent=self,
            db=self.db
        )
        self._theme_dialog(dlg)

    def open_duty_log_dialog(self, initial_date=None):
        try:
            from ui.duty_log_dialog import DutyLogDialog
            dlg = DutyLogDialog(self, self.db, initial_date=initial_date)
            self._theme_dialog(dlg)
        except Exception as e:
            logger.error(f"DutyLogDialog hatası: {e}", exc_info=True)

    def open_ek_ders_dialog(self):
        from ui.ek_ders_dialog import EkDersMonthlySummaryDialog
        def _go_to_teacher(t_id):
            self.switch_page("teachers")
            if "teachers" in self.page_views:
                self.page_views["teachers"].select_teacher_by_id(t_id)

        dlg = EkDersMonthlySummaryDialog(
            parent=self,
            db=self.db,
            on_select_teacher=_go_to_teacher
        )
        self._theme_dialog(dlg)

    def open_timetable_exports(self, default_tab: int = 0):
        try:
            from ui.timetable_export_dialog import TimetableExportDialog
            dlg = TimetableExportDialog(self, self.db, default_tab=default_tab)
            self._theme_dialog(dlg)
        except Exception as e:
            logger.error(f"TimetableExportDialog hatası: {e}", exc_info=True)
            v = self.switch_page("reports")
            if hasattr(v, "switch_tab"):
                v.switch_tab("timetable")

    def quick_export_timetable(self, export_type: str):
        if not self.db.has_timetable_data():
            messagebox.showwarning(
                "Ders Programı Bulunamadı",
                "Veritabanında yüklü ders programı bulunamadı.\n"
                "Lütfen önce 'İçe Aktarma Merkezi'nden e-Okul PDF veya Excel ders programını yükleyin.",
                parent=self
            )
            return

        school = self.db.get_school_info()
        year_str = school.academic_year.replace("-", "_")

        if export_type == "teacher_pdf":
            path = filedialog.asksaveasfilename(
                title="Tüm Öğretmenler El Programı PDF Kaydet",
                initialdir=str(EXPORTS_DIR),
                initialfile=f"Tum_Ogretmenler_Ders_Programi_{year_str}.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf")],
                parent=self
            )
            if path:
                saved = self.export_service.export_teacher_timetable_pdf(Path(path))
                messagebox.showinfo("Başarılı", f"Öğretmen ders programları PDF olarak kaydedildi:\n{saved}", parent=self)

        elif export_type == "teacher_excel":
            path = filedialog.asksaveasfilename(
                title="Öğretmenler Ders Programı Excel Kaydet",
                initialdir=str(EXPORTS_DIR),
                initialfile=f"Ogretmenler_Ders_Programi_{year_str}.xlsx",
                defaultextension=".xlsx",
                filetypes=[("Excel Dosyası", "*.xlsx")],
                parent=self
            )
            if path:
                saved = self.export_service.export_teacher_timetable_excel(Path(path))
                messagebox.showinfo("Başarılı", f"Öğretmen ders programları Excel olarak kaydedildi:\n{saved}", parent=self)

        elif export_type == "class_pdf":
            path = filedialog.asksaveasfilename(
                title="Tüm Sınıflar Ders Programı PDF Kaydet",
                initialdir=str(EXPORTS_DIR),
                initialfile=f"Tum_Siniflar_Ders_Programi_{year_str}.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf")],
                parent=self
            )
            if path:
                saved = self.export_service.export_class_timetable_pdf(Path(path))
                messagebox.showinfo("Başarılı", f"Sınıf ders programları PDF olarak kaydedildi:\n{saved}", parent=self)

        elif export_type == "class_excel":
            path = filedialog.asksaveasfilename(
                title="Sınıflar Ders Programı Excel Kaydet",
                initialdir=str(EXPORTS_DIR),
                initialfile=f"Siniflar_Haftalik_Ders_Programi_{year_str}.xlsx",
                defaultextension=".xlsx",
                filetypes=[("Excel Dosyası", "*.xlsx")],
                parent=self
            )
            if path:
                saved = self.export_service.export_class_timetable_excel(Path(path))
                messagebox.showinfo("Başarılı", f"Sınıf ders programları Excel olarak kaydedildi:\n{saved}", parent=self)

        elif export_type == "master_excel":
            path = filedialog.asksaveasfilename(
                title="Genel Çarşaf Program Excel Kaydet",
                initialdir=str(EXPORTS_DIR),
                initialfile=f"Genel_Carsaf_Ders_Programi_{year_str}.xlsx",
                defaultextension=".xlsx",
                filetypes=[("Excel Dosyası", "*.xlsx")],
                parent=self
            )
            if path:
                saved = self.export_service.export_master_timetable_excel(Path(path))
                messagebox.showinfo("Başarılı", f"Genel çarşaf ders programı Excel olarak kaydedildi:\n{saved}", parent=self)

        elif export_type == "free_excel":
            path = filedialog.asksaveasfilename(
                title="Boş Dersler Çizelgesi Excel Kaydet",
                initialdir=str(EXPORTS_DIR),
                initialfile=f"Ogretmen_Bos_Dersler_Cizelgesi.xlsx",
                defaultextension=".xlsx",
                filetypes=[("Excel Dosyası", "*.xlsx")],
                parent=self
            )
            if path:
                saved = self.export_service.export_free_periods_excel(Path(path))
                messagebox.showinfo("Başarılı", f"Öğretmen boş ders çizelgesi Excel olarak kaydedildi:\n{saved}", parent=self)

    # --- Dışa Aktarımlar ---
    def export_excel(self):
        week = self.get_current_week_str()
        default_name = f"Nobet_Cizelgesi_{week}.xlsx"
        path = filedialog.asksaveasfilename(
            title="Excel Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".xlsx",
            filetypes=[("Excel Dosyası", "*.xlsx")]
        )
        if path:
            dest = self.export_service.export_excel(week, Path(path))
            messagebox.showinfo("Başarılı", f"Excel çıktısı kaydedildi: {dest.name}", parent=self, toast=True)

    def export_word(self):
        week = self.get_current_week_str()
        default_name = f"Nobet_Cizelgesi_{week}.docx"
        path = filedialog.asksaveasfilename(
            title="Word Belgesi Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".docx",
            filetypes=[("Word Dosyası", "*.docx")]
        )
        if path:
            dest = self.export_service.export_word(week, Path(path))
            messagebox.showinfo("Başarılı", f"Word belgesi kaydedildi: {dest.name}", parent=self, toast=True)

    def export_pdf(self):
        week = self.get_current_week_str()
        default_name = f"Nobet_Cizelgesi_{week}.pdf"
        path = filedialog.asksaveasfilename(
            title="PDF Belgesi Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")]
        )
        if path:
            dest = self.export_service.export_pdf(week, Path(path))
            messagebox.showinfo("Başarılı", f"PDF belgesi oluşturuldu: {dest.name}", parent=self, toast=True)

    def export_html(self):
        week = self.get_current_week_str()
        default_name = f"Nobet_Cizelgesi_{week}.html"
        path = filedialog.asksaveasfilename(
            title="HTML Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".html",
            filetypes=[("HTML Dosyası", "*.html")]
        )
        if path:
            dest = self.export_service.export_html(week, Path(path))
            messagebox.showinfo("Başarılı", f"HTML sayfası kaydedildi: {dest.name}", parent=self, toast=True)

    def export_csv(self):
        week = self.get_current_week_str()
        default_name = f"Nobet_Cizelgesi_{week}.csv"
        path = filedialog.asksaveasfilename(
            title="CSV Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=[("CSV Dosyası", "*.csv")]
        )
        if path:
            dest = self.export_service.export_csv(week, Path(path))
            messagebox.showinfo("Başarılı", f"CSV dosyası kaydedildi: {dest.name}", parent=self, toast=True)

    # --- Geliştirici Duyuruları ve Geri Bildirim ---
    def open_announcements_dialog(self):
        from ui.announcement_dialog import AnnouncementDialog
        dlg = AnnouncementDialog(self, self.db)
        self._theme_dialog(dlg)
        self.wait_window(dlg)
        self._update_announcements_badge()

    def open_feedback_dialog(self):
        from ui.feedback_dialog import FeedbackDialog
        dlg = FeedbackDialog(self, self.db)
        self._theme_dialog(dlg)
        self.wait_window(dlg)

    def _check_announcements_background(self):
        import threading
        def worker():
            try:
                from logic.announcement_service import AnnouncementService
                announcements = AnnouncementService.fetch_announcements()
                unread_count = AnnouncementService.get_unread_count(self.db, announcements)
                self.after(0, lambda: self._apply_announcements_badge(unread_count, announcements))
            except Exception as e:
                logger.debug(f"Duyuru arka plan kontrol hatası: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def _apply_announcements_badge(self, unread_count: int, announcements: list):
        self._unread_announcements_count = unread_count
        if hasattr(self, "sidebar_buttons") and "announcements" in self.sidebar_buttons:
            btn = self.sidebar_buttons["announcements"]
            if btn.winfo_exists():
                is_light = (getattr(self, "sidebar_theme_mode", self.app_theme_mode) == "light")
                is_collapsed = getattr(self, "sidebar_collapsed", False)
                if unread_count > 0:
                    col = "#DC2626" if is_light else "#F87171"
                    full_lbl = f"  Duyurular ({unread_count})"
                else:
                    col = "#334155" if is_light else "#D4D4D8"
                    full_lbl = "  Duyurular"
                if hasattr(self, "sidebar_item_labels"):
                    self.sidebar_item_labels["announcements"] = full_lbl
                if hasattr(self, "sidebar_item_tooltips") and "announcements" in self.sidebar_item_tooltips:
                    self.sidebar_item_tooltips["announcements"].text = full_lbl.strip()
                btn.configure(
                    text="" if is_collapsed else full_lbl,
                    image=self._icon("bell", color=col, size=15),
                    text_color=col
                )

    def _update_announcements_badge(self):
        try:
            from logic.announcement_service import AnnouncementService
            announcements = AnnouncementService.fetch_announcements()
            unread_count = AnnouncementService.get_unread_count(self.db, announcements)
            self._apply_announcements_badge(unread_count, announcements)
        except Exception:
            pass

    # --- Otomatik Güncelleme ve Şık Bildirim Merkezi ---
    def _check_updates_background(self):
        """Açılışta arka planda yeni sürüm olup olmadığını otomatik sorgular."""
        if self.db.get_setting("auto_check_updates", "1") != "1":
            return

        def worker():
            try:
                from logic.update_service import UpdateService
                repo = self.db.get_setting("github_repo", DEFAULT_GITHUB_REPO)
                svc = UpdateService(repo)
                info = svc.check_for_updates()
                if info.get("success") and info.get("has_update"):
                    self.after(0, lambda: self._on_startup_update_found(info, svc))
            except Exception as e:
                logger.debug(f"Arka plan güncelleme sorgulama hatası: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def _show_update_banner(self, info: dict, svc=None):
        """Ana pencerenin en üstünde modern, dikkat çekici ve şık bir güncelleme bildirim bandı gösterir."""
        if not hasattr(self, "update_banner_container") or not self.update_banner_container.winfo_exists():
            return

        for w in self.update_banner_container.winfo_children():
            w.destroy()

        latest_v = info.get("latest_version", "")
        title_text = info.get("title") or "Yeni Sürüm ve Özellikler Paketi"

        # Şık Koyu Lacivert / Mavi Vurgulu Bildirim Kartı
        banner_card = ctk.CTkFrame(
            self.update_banner_container,
            fg_color="#1C1C1E",
            corner_radius=10,
            border_width=1,
            border_color="#007AFF"
        )
        banner_card.pack(fill="x", ipady=4)

        # Sol Alan (Rozet ve Metinler)
        f_left = ctk.CTkFrame(banner_card, fg_color="transparent")
        f_left.pack(side="left", fill="both", expand=True, padx=14, pady=8)

        f_badge_row = ctk.CTkFrame(f_left, fg_color="transparent")
        f_badge_row.pack(fill="x", anchor="w")

        badge = ctk.CTkFrame(f_badge_row, fg_color="#2C2C2E", corner_radius=6, border_width=1, border_color="#007AFF")
        badge.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            badge,
            text=f"🚀 YENİ SÜRÜM: {latest_v}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            text_color="#007AFF"
        ).pack(padx=8, pady=2)

        ctk.CTkLabel(
            f_badge_row,
            text=f"{title_text}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color="#FFFFFF"
        ).pack(side="left", anchor="w")

        ctk.CTkLabel(
            f_left,
            text=f"Mevcut sürümünüz: v{APP_VERSION} • Yeni MEB mevzuat uyumu, performans geliştirmeleri ve raporlama araçları hazır.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11),
            text_color="#94A3B8"
        ).pack(anchor="w", pady=(3, 0))

        # Sağ Alan (Eylem Butonları)
        f_actions = ctk.CTkFrame(banner_card, fg_color="transparent")
        f_actions.pack(side="right", padx=(8, 14), pady=8)

        btn_update = ctk.CTkButton(
            f_actions,
            text="⬇️ Şimdi Güncelle",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            fg_color="#007AFF",
            hover_color="#0062D2",
            text_color="#FFFFFF",
            height=32,
            corner_radius=8,
            command=lambda: self._open_update_center(info, svc)
        )
        btn_update.pack(side="left", padx=(0, 6))

        btn_notes = ctk.CTkButton(
            f_actions,
            text="📋 Yenilikler",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11),
            fg_color="#2C2C2E",
            hover_color="#3A3A3C",
            text_color="#F4F4F5",
            height=32,
            corner_radius=8,
            command=lambda: self._open_update_center(info, svc)
        )
        btn_notes.pack(side="left", padx=(0, 6))

        btn_dismiss = ctk.CTkButton(
            f_actions,
            text="✕",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            fg_color="transparent",
            hover_color="#2C2C2E",
            text_color="#86868B",
            width=28,
            height=32,
            corner_radius=6,
            command=lambda: self.update_banner_container.pack_forget()
        )
        btn_dismiss.pack(side="left")
        SimpleTooltip(btn_dismiss, "Bu bildirimi gizle")

        # Görünür yap (Header ile Content arasına yerleştir)
        self.update_banner_container.pack(fill="x", side="top", padx=16, pady=(10, 4), before=self.content_container)

    def _update_sidebar_for_new_version(self, info: dict, svc=None):
        """Sol menünün altındaki sürüm alanını parlak güncelleme butonuna çevirir."""
        if hasattr(self, "sidebar_version_card") and self.sidebar_version_card.winfo_exists():
            if hasattr(self, "sidebar_ver_box") and self.sidebar_ver_box.winfo_exists():
                self.sidebar_ver_box.pack_forget()

            if not hasattr(self, "btn_sidebar_update") or not self.btn_sidebar_update.winfo_exists():
                self.btn_sidebar_update = ctk.CTkButton(
                    self.sidebar_version_card,
                    text=f"🚀 {info.get('latest_version')} Yayında!",
                    font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                    fg_color="#059669",
                    hover_color="#047857",
                    text_color="#FFFFFF",
                    height=32,
                    corner_radius=8,
                    command=lambda: self._open_update_center(info, svc)
                )
                self.btn_sidebar_update.pack(fill="x", pady=(4, 0))
                SimpleTooltip(self.btn_sidebar_update, "Yeni sürümü yüklemek için tıklayın")

    def _open_update_center(self, info: dict, svc=None):
        """Güncelleme diyalogunu açar."""
        if not svc:
            from logic.update_service import UpdateService
            repo = self.db.get_setting("github_repo", DEFAULT_GITHUB_REPO)
            svc = UpdateService(repo)
        from ui.update_dialog import UpdateDialog
        UpdateDialog(self, info, svc)

    def _on_startup_update_found(self, info: dict, svc):
        """Yeni bir sürüm yayınlandığında tüm şık bildirim bileşenlerini aktif eder."""
        # 1. Ana pencere üst banner'ı
        self._show_update_banner(info, svc)

        # 2. Üst başlık rozeti
        if hasattr(self, "header_actions_box") and self.header_actions_box.winfo_exists():
            if not hasattr(self, "btn_update_badge") or not self.btn_update_badge.winfo_exists():
                self.btn_update_badge = ctk.CTkButton(
                    self.header_actions_box,
                    text=f"🚀 {info.get('latest_version')}",
                    font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                    fg_color="#059669",
                    hover_color="#047857",
                    text_color="#FFFFFF",
                    height=28,
                    corner_radius=7,
                    command=lambda: self._open_update_center(info, svc)
                )
                self.btn_update_badge.pack(side="right", padx=(2, 2), pady=2)
                SimpleTooltip(self.btn_update_badge, "Yeni sürümü yüklemek için tıklayın")

        # 3. Sol menü alt sürüm alanı
        self._update_sidebar_for_new_version(info, svc)

    def check_updates_manual(self, simulate_preview: bool = False):
        """Kullanıcının manuel güncelleme denetimini yönetir."""
        if hasattr(self, "btn_sidebar_check") and self.btn_sidebar_check.winfo_exists():
            self.btn_sidebar_check.configure(state="disabled")

        if simulate_preview:
            # Önizleme ve test simülasyonu
            sim_info = {
                "success": True,
                "has_update": True,
                "latest_version": "v2.2.0",
                "current_version": APP_VERSION,
                "title": "NöbetMatik v2.2.0 - Yeni Özellikler & Güncelleme Paketi",
                "body": "## 🚀 NöbetMatik v2.2.0 Yenilikleri\n\n- 💰 Ek Ders Hakediş Hesaplamaları ve MEB 44. Madde Uyumu\n- 📋 Personel Devam Takip Tablosu ve Yeşil Hakediş Vurgulaması\n- 🎨 Modernleştirilmiş Okul Yönetim Merkezi Raporlar Ekranı\n- 🔔 Yeni Şık Otomatik Güncelleme Bildirimleri\n- ⚡ Performans ve Hata Düzeltmeleri",
                "html_url": "https://github.com/Barisbayrak19/nobetmatik/releases",
                "published_at": "2026-10-19",
                "download_url": "https://github.com/Barisbayrak19/nobetmatik/releases/download/v2.1.0/NobetMatik_v2.1.0_Kurulum.exe",
                "asset_name": "NobetMatik_v2.1.0_Kurulum.exe"
            }
            if hasattr(self, "btn_sidebar_check") and self.btn_sidebar_check.winfo_exists():
                self.btn_sidebar_check.configure(state="normal")
            from logic.update_service import UpdateService
            svc = UpdateService()
            self._on_startup_update_found(sim_info, svc)
            return

        def worker():
            try:
                from logic.update_service import UpdateService
                repo = self.db.get_setting("github_repo", DEFAULT_GITHUB_REPO)
                svc = UpdateService(repo)
                info = svc.check_for_updates()
                self.after(0, lambda: self._on_manual_update_result(info, svc))
            except Exception as e:
                self.after(0, lambda: self._on_manual_update_result({"success": False, "error": str(e)}, None))

        threading.Thread(target=worker, daemon=True).start()

    def _on_manual_update_result(self, info: dict, svc):
        if hasattr(self, "btn_sidebar_check") and self.btn_sidebar_check.winfo_exists():
            self.btn_sidebar_check.configure(state="normal")

        if not info.get("success"):
            if hasattr(self, "lbl_sidebar_version") and self.lbl_sidebar_version.winfo_exists():
                orig_text = self.lbl_sidebar_version.cget("text")
                self.lbl_sidebar_version.configure(text="⚠️ Bağlantı Yok", text_color="#EF4444")
                self.after(3500, lambda: self.lbl_sidebar_version.configure(text=orig_text, text_color="#94A3B8"))
            return

        if info.get("has_update"):
            self._on_startup_update_found(info, svc)
            self._open_update_center(info, svc)
        else:
            if hasattr(self, "lbl_sidebar_version") and self.lbl_sidebar_version.winfo_exists():
                orig_text = self.lbl_sidebar_version.cget("text")
                self.lbl_sidebar_version.configure(text="✔ Sürümünüz Güncel", text_color="#10B981")
                self.after(3500, lambda: self.lbl_sidebar_version.configure(text=orig_text, text_color="#94A3B8"))

    def _init_lan_auto_features(self):
        """Açılışta rol ve çift yönlü otomatik eşitleme mantığını arka planda arayüzü kilitlemeden çalıştırır."""
        self._client_sync_tick_counter = 0

        def worker():
            try:
                from logic.network_service import NetworkSyncManager, get_global_host_service
                cfg = NetworkSyncManager.get_lan_config(self.db)

                # 1. Ana Sunucu Rolü
                if cfg["role"] == "host" or cfg["auto_host"]:
                    try:
                        school = self.db.get_school_info()
                        srv = get_global_host_service(
                            self.db.db_path,
                            school.name or "Okul",
                            on_remote_update=self._on_host_received_remote_sync
                        )
                        srv.start()
                        self.after(0, lambda: self.update_lan_badge("host"))
                        logger.info("NöbetMatik Ana Sunucu servisi açılışta otomatik başlatıldı.")
                    except Exception as e:
                        logger.warning(f"Ana sunucu otomatik başlatma uyarısı: {e}")
                        self.after(0, lambda err=str(e): self.update_lan_badge("error", err))
                    return

                # 2. İstemci Rolü (Offline-First Çift Yönlü Otomatik Eşitleme)
                if cfg["role"] == "client" or cfg["auto_client_sync"] or cfg["last_host_ip"]:
                    self.after(0, lambda: self.update_lan_badge("syncing"))
                    self._run_async_client_sync(force=False, is_startup=True)
                    # 5 saniyede bir bekleyen değişiklik kontrolü + 15 saniyede bir tam çift yönlü kontrol
                    self.after(5000, self._client_sync_tick)
                else:
                    self.after(0, lambda: self.update_lan_badge("standalone"))
            except Exception as e:
                logger.error(f"Yerel ağ servis başlatma hatası: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def _on_host_received_remote_sync(self, count: int, client_name: str):
        """Ana sunucu başka bir bilgisayardan veri değişikliği aldığında ekranı ve rozeti anında yeniler."""
        def _refresh_ui():
            now_str = datetime.datetime.now().strftime("%H:%M")
            self._on_remote_data_synced(f"{client_name} tarafından {count} değişiklik iletildi.")
            if hasattr(self, "lan_tooltip"):
                self.lan_tooltip.text = f"Ana Sunucu aktif. Son istemci eşitlemesi: {now_str} ({client_name} - {count} değişiklik)."
        try:
            self.after(0, _refresh_ui)
        except Exception:
            pass

    def _client_sync_tick(self):
        """Arka planda bekleyen yerel değişiklikleri anında iletir ve periyodik olarak sunucudan güncellemeleri çeker."""
        try:
            from logic.network_service import NetworkSyncManager
            cfg = NetworkSyncManager.get_lan_config(self.db)
            if cfg["role"] == "client" or cfg["auto_client_sync"]:
                self._client_sync_tick_counter = getattr(self, "_client_sync_tick_counter", 0) + 1
                pending = self.db.get_pending_sync_count() if hasattr(self.db, "get_pending_sync_count") else 0
                if pending > 0 or (self._client_sync_tick_counter % 3 == 0):
                    self._run_async_client_sync(force=False, is_startup=False)
                self.after(5000, self._client_sync_tick)
        except Exception:
            pass

    def _run_async_client_sync(self, force: bool = False, is_startup: bool = False):
        from logic.network_service import NetworkSyncManager

        def worker():
            ok, msg, ui_refresh, pushed, pulled = NetworkSyncManager.sync_bidirectional(self.db, force=force)

            def done():
                cfg = NetworkSyncManager.get_lan_config(self.db)
                if ok:
                    self.update_lan_badge("synced", cfg.get("last_sync_time") or "")
                    if pushed > 0 or pulled > 0:
                        logger.info(msg)
                    if ui_refresh:
                        self._on_remote_data_synced(msg)
                else:
                    pending = self.db.get_pending_sync_count() if hasattr(self.db, "get_pending_sync_count") else 0
                    detail = f"{pending} bekliyor" if pending > 0 else (cfg.get("last_sync_time") or "")
                    self.update_lan_badge("offline", detail)
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _on_remote_data_synced(self, msg: str):
        """Ana sunucudan veya uzaktaki istemciden yeni veriler geldiğinde açık ekranları canlı yeniler."""
        try:
            if hasattr(self, "schedule_grid") and self.schedule_grid:
                self.schedule_grid.build_grid()
                self.schedule_grid.refresh()
            if hasattr(self, "page_views") and isinstance(self.page_views, dict):
                for key, view in list(self.page_views.items()):
                    try:
                        if key == "daily_summary" and hasattr(view, "load_data"):
                            view.load_data()
                        elif key == "substitution" and hasattr(view, "load_data"):
                            view.load_data()
                        elif key == "teachers" and hasattr(view, "load_teachers"):
                            view.load_teachers()
                        elif key == "locations" and hasattr(view, "load_locations"):
                            view.load_locations()
                    except Exception as v_err:
                        logger.debug(f"Sayfa yenileme atlandı ({key}): {v_err}")
            self.update_header_info()
            if hasattr(self, "update_kpi_cards"):
                self.update_kpi_cards()
            logger.info(f"Senkronizasyon sonrası ekran yenilendi: {msg}")
        except Exception as e:
            logger.error(f"Ekran yenileme hatası: {e}")

    def update_lan_badge(self, status: str, detail: str = ""):
        """Ağ durum rozetini günceller."""
        self._lan_status = status
        self._lan_detail = detail
        if not hasattr(self, "btn_lan_badge") or not self.btn_lan_badge:
            return

        if status == "host":
            fg, hov, txt, bdr = theme.tok("success_soft"), theme.tok("success_pill_bg"), theme.tok("success_text"), theme.tok("success_soft_border")
            self.btn_lan_badge.configure(
                text="Ana Sunucu",
                image=self._icon("globe", color=txt, size=14),
                fg_color=fg,
                hover_color=hov,
                text_color=txt,
                border_color=bdr
            )
            if hasattr(self, "lan_tooltip"):
                self.lan_tooltip.text = "Bu bilgisayar okul ağında Ana Sunucu olarak yayın yapıyor (Çift yönlü senkronizasyon açık). Tıklayarak ağ ayarlarını açabilirsiniz."
        elif status == "synced":
            t = f"Eşitlendi ({detail})" if detail else "Eşitlendi"
            fg, hov, txt, bdr = theme.tok("success_soft"), theme.tok("success_pill_bg"), theme.tok("success_text"), theme.tok("success_soft_border")
            self.btn_lan_badge.configure(
                text=t,
                image=self._icon("check", color=txt, size=14),
                fg_color=fg,
                hover_color=hov,
                text_color=txt,
                border_color=bdr
            )
            if hasattr(self, "lan_tooltip"):
                self.lan_tooltip.text = f"Ana sunucu ile çift yönlü eşitlendi. Son: {detail}. Şimdi eşitlemek için tıklayın."
        elif status == "syncing":
            fg, hov, txt, bdr = theme.tok("accent_soft"), theme.tok("accent_soft_hover"), theme.tok("accent_soft_text"), theme.tok("accent_soft_border")
            self.btn_lan_badge.configure(
                text="Eşitleniyor...",
                image=self._icon("refresh", color=txt, size=14),
                fg_color=fg,
                hover_color=hov,
                text_color=txt,
                border_color=bdr
            )
            if hasattr(self, "lan_tooltip"):
                self.lan_tooltip.text = "Ana sunucu taranıyor ve güncellemeler çift yönlü eşitleniyor..."
        elif status == "offline":
            if "bekliyor" in detail:
                pending_num = detail.split()[0]
                t = f"Çevrimdışı ({pending_num})"
                tip = f"Ana sunucu kapalı. {detail} — sunucu açıldığında otomatik gönderilecek."
            else:
                t = "Çevrimdışı"
                tip = "Ana sunucu şu an kapalı veya ulaşılamıyor. Yerel verilerle kesintisiz çalışıyorsunuz. Yeniden bağlanmak için tıklayın."
            fg, hov, txt, bdr = theme.tok("warning_soft"), theme.tok("warning_soft_hover"), theme.tok("warning_text"), theme.tok("warning_border")
            self.btn_lan_badge.configure(
                text=t,
                image=self._icon("globe", color=txt, size=14),
                fg_color=fg,
                hover_color=hov,
                text_color=txt,
                border_color=bdr
            )
            if hasattr(self, "lan_tooltip"):
                self.lan_tooltip.text = tip
        else:
            fg, hov, txt, bdr = theme.tok("surface"), theme.tok("surface_hover"), theme.tok("text_muted"), theme.tok("border")
            self.btn_lan_badge.configure(
                text="Yerel Mod",
                image=self._icon("globe", color=txt, size=14),
                fg_color=fg,
                hover_color=hov,
                text_color=txt,
                border_color=bdr
            )
            if hasattr(self, "lan_tooltip"):
                self.lan_tooltip.text = "Yalnızca bu bilgisayarda çalışılıyor. Ağ ayarlarını açmak için tıklayın."

    def _on_vp_profile_clicked(self):
        """Müdür yardımcısı rozetine tıklandığında hızlı geçiş menüsü açar."""
        all_vps = self.db.get_vice_principals() if hasattr(self.db, "get_vice_principals") else []
        active_vp = self.db.get_active_vice_principal() if hasattr(self.db, "get_active_vice_principal") else ""
        
        # Eğer birden fazla müdür yardımcısı varsa popup menü ile hızlı seçim sun
        if len(all_vps) > 1:
            menu = tk.Menu(self, tearoff=0, font=(FONT_FAMILY, 10))
            for vp in all_vps:
                is_cur = (vp == active_vp)
                label_txt = f"✓ {vp} (Aktif)" if is_cur else f"   {vp}"
                def _select(val=vp):
                    self.db.set_active_vice_principal(val)
                    self.update_header_info()
                    if hasattr(self, "page_views") and "daily_summary" in self.page_views:
                        ds = self.page_views["daily_summary"]
                        if hasattr(ds, "refresh_summary"):
                            ds.refresh_summary()
                menu.add_command(label=label_txt, command=_select)
            menu.add_separator()
            menu.add_command(label="⚙️ Yönetici Ayarlarını Aç...", command=lambda: self.open_settings(initial_tab="school"))
            try:
                x = self.btn_vp_profile.winfo_rootx()
                y = self.btn_vp_profile.winfo_rooty() + self.btn_vp_profile.winfo_height()
                menu.tk_popup(x, y)
            finally:
                menu.grab_release()
        else:
            self.open_settings(initial_tab="school")

    def _on_lan_badge_clicked(self):
        """Rozete tıklandığında duruma göre işlem yapar."""
        try:
            from logic.network_service import NetworkSyncManager
            cfg = NetworkSyncManager.get_lan_config(self.db)
            if cfg["role"] == "client" or cfg["auto_client_sync"] or cfg["last_host_ip"]:
                self.update_lan_badge("syncing")
                self._run_async_client_sync(force=True, is_startup=False)
            else:
                self.open_settings(initial_tab="security")
        except Exception:
            self.open_settings(initial_tab="security")

    def on_close(self):
        if self.has_unsaved_changes:
            ans = messagebox.askyesnocancel(
                "Çıkış Onayı",
                "Kaydedilmemiş değişiklikleriniz var. Çıkmadan önce kaydetmek ister misiniz?",
                parent=self,
                yes_text="Kaydet ve Çık",
                no_text="Kaydetmeden Çık",
                cancel_text="Vazgeç",
            )
            if ans is None:
                return
            if ans is True:
                self.save_changes()

        try:
            if hasattr(self, "_active_toast") and self._active_toast:
                self._active_toast.dismiss()
                self._active_toast = None
        except Exception:
            pass
        try:
            self.withdraw()
            self.update_idletasks()
        except Exception:
            pass
        try:
            from logic.network_service import NetworkSyncManager, stop_global_host_service
            cfg = NetworkSyncManager.get_lan_config(self.db)
            if (cfg["role"] == "client" or cfg["auto_client_sync"]) and hasattr(self.db, "get_pending_sync_count"):
                if self.db.get_pending_sync_count() > 0:
                    NetworkSyncManager.sync_bidirectional(self.db, timeout=1.5)
            stop_global_host_service(wait=False)
        except Exception:
            pass
        self.destroy()
