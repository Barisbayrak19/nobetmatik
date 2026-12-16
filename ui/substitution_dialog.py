"""
Boş Ders Doldurma ve Nöbetçi İkame Dialogu (Substitution Dialog - Modern CustomTkinter)
Birden fazla gelmeyen öğretmenin ders saatlerini aynı anda yönetir,
o gün nöbetçi olan öğretmenlerin boş dersleri ve okulun boş öğretmenleri ile
sıfır çakışma ve tam adaletle eşleştirir.
Tek bir derse birden fazla nöbetçi atanabilir.
Bireysel görevlendirme fişi ve toplu günlük çizelge (PDF/HTML) üretir.
"""
import os
import datetime
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog
from ui import dialogs as messagebox
import customtkinter as ctk
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Callable
from collections import defaultdict

from core.models import (
    Teacher, Day, Location, TeacherLesson, SubstitutionAssignment, AttendanceRecord,
    SubstitutionFairnessReport
)
from core.database import Database
from logic.substitution_service import (
    SubstitutionService, PERIOD_TIMES, is_same_branch,
    is_official_duty_status, is_substitution_ek_ders_eligible,
    parse_absent_periods_str
)
from core.logger import logger
import ui.theme as theme
from ui.theme import (
    COLOR_BG, COLOR_CARD, COLOR_PRIMARY, COLOR_SECONDARY, COLOR_SUCCESS,
    COLOR_BORDER, COLOR_TEXT_MAIN, COLOR_TEXT_MUTED, FONT_FAMILY, fit_window_to_screen,
    to_title_case
)
from ui.icons import get_icon
from ui.whatsapp_dialog import WhatsAppNotifyDialog

class SubstitutionView(ctk.CTkFrame):
    """
    Boş Ders Doldurma ve Nöbetçi İkame Paneli (Gömülü Sayfa Görünümü)
    """
    def __init__(
        self,
        parent: Any,
        db: Database,
        current_week_start: Optional[str] = None,
        on_data_changed: Optional[Callable[[], None]] = None,
        on_finish: Optional[Callable[[], None]] = None
    ):
        super().__init__(parent, fg_color=theme.tok("canvas_bg"))
        self.db = db
        self.sub_service = SubstitutionService(db)
        self.current_week_start = self.sub_service._ensure_week_start(current_week_start) if current_week_start else None
        self.on_data_changed = on_data_changed
        self.on_finish = on_finish

        self.teachers = self.db.get_teachers(active_only=True)
        self.all_teachers = self.db.get_teachers(active_only=False)
        self.teacher_map = {t.id: t for t in self.all_teachers}
        self.days = self.db.get_days()

        # Varsayılan gün ve tarih
        today = datetime.date.today()
        if today.weekday() > 4:
            days_ahead = 7 - today.weekday()
            today = today + datetime.timedelta(days=days_ahead)

        day_names_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
        cur_day_name = day_names_tr[today.weekday()] if today.weekday() < 5 else "Pazartesi"

        self.date_var = tk.StringVar(value=today.strftime("%Y-%m-%d"))
        self.day_var = tk.StringVar(value=cur_day_name)
        self.add_teacher_var = tk.StringVar()
        self.absence_status_var = tk.StringVar(value="Raporlu")
        self.teachers_per_lesson_var = tk.IntVar(value=1)

        # Çoklu Gelmeyen Öğretmen Yönetimi
        self.absent_teachers: List[Teacher] = []
        self.active_teacher_id: Optional[str] = None
        self.teacher_absence_status: Dict[str, str] = {}
        # teacher_id -> yok olduğu ders saatleri (None = tüm dolu dersler / tam gün)
        self.teacher_absent_periods: Dict[str, Optional[Set[int]]] = {}
        self._removed_absent_ids: Set[str] = set()
        self.active_status_var = tk.StringVar(value="Raporlu")
        self._pill_buttons: Dict[str, ctk.CTkButton] = {}
        # teacher_id -> list of SubstitutionAssignment (in-memory)
        self.assignments_cache: Dict[str, List[SubstitutionAssignment]] = {}

        # Aktif tablodaki satır verileri (aktif öğretmen için)
        self.period_rows: List[Dict[str, Any]] = []

        self._build_ui()
        self._load_initial_absent_teachers()

    def _icon(self, name: str, color: str, size: int = 14):
        return get_icon(name, color=color, size=size, master=self)

    def _build_ui(self):
        # Combobox için özel genişletilmiş açılır menü (dropdown) stili
        try:
            combo_style = ttk.Style()
            combo_style.configure("SubCandidate.TCombobox", postoffset=(0, 0, 160, 0))
        except Exception:
            pass

        # 1. Üst Başlık Şeridi (Kompakt Tek Satır — Tabloya maksimum dikey alan bırakır)
        self.top_frame = ctk.CTkFrame(
            self,
            fg_color=theme.tok("surface"),
            corner_radius=8,
            border_width=1,
            border_color=theme.tok("border"),
            height=38
        )
        self.top_frame.pack(fill="x", side="top", padx=16, pady=(6, 4))
        self.top_frame.pack_propagate(False)

        self.top_accent_strip = ctk.CTkFrame(
            self.top_frame,
            fg_color=theme.tok("accent"),
            width=4,
            height=22,
            corner_radius=2
        )
        self.top_accent_strip.pack(side="left", padx=(8, 0), pady=8)

        f_inner_top = ctk.CTkFrame(self.top_frame, fg_color="transparent")
        f_inner_top.pack(side="left", fill="x", expand=True, padx=10, pady=4)

        self.lbl_top_title = ctk.CTkLabel(
            f_inner_top,
            text="  Boş Ders Doldurma ve Nöbetçi İkame Asistanı",
            image=self._icon("repeat", color=theme.tok("accent"), size=15),
            compound="left",
            font=(FONT_FAMILY, 13, "bold"),
            text_color=theme.tok("text_primary")
        )
        self.lbl_top_title.pack(side="left")

        self.lbl_top_desc = ctk.CTkLabel(
            f_inner_top,
            text="•  Gelmeyen öğretmenlerin derslerini nöbetçi ve branşdaş havuzundan çakışmasız dağıtır",
            font=(FONT_FAMILY, 10),
            text_color=theme.tok("text_muted")
        )
        self.lbl_top_desc.pack(side="left", padx=(10, 0))

        # 2. Üst Kontrol Çubuğu
        self.control_card = ctk.CTkFrame(
            self,
            fg_color=theme.tok("surface"),
            corner_radius=10,
            border_width=1,
            border_color=theme.tok("border")
        )
        self.control_card.pack(fill="x", padx=16, pady=(2, 4))

        # Satır 1: Tarih, Gün, Gelmeyen Öğretmen Seçimi ve Listeye Ekle Butonu
        f_row1 = ctk.CTkFrame(self.control_card, fg_color="transparent")
        f_row1.pack(fill="x", padx=14, pady=(8, 4))

        # Tarih
        self.lbl_date_cap = ctk.CTkLabel(f_row1, text="Tarih:", font=(FONT_FAMILY, 11, "bold"), text_color=theme.tok("text_primary"))
        self.lbl_date_cap.pack(side="left", padx=(0, 6))
        ent_date = ctk.CTkEntry(f_row1, textvariable=self.date_var, width=105, font=(FONT_FAMILY, 11), height=30)
        ent_date.pack(side="left", padx=(0, 14))
        ent_date.bind("<FocusOut>", lambda e: self._on_date_changed())
        ent_date.bind("<Return>", lambda e: self._on_date_changed())

        # Gün
        self.lbl_day_cap = ctk.CTkLabel(f_row1, text="Gün:", font=(FONT_FAMILY, 11, "bold"), text_color=theme.tok("text_primary"))
        self.lbl_day_cap.pack(side="left", padx=(0, 6))
        day_cb = ttk.Combobox(
            f_row1,
            textvariable=self.day_var,
            values=[d.name for d in self.days],
            state="readonly",
            width=11,
            font=(FONT_FAMILY, 10)
        )
        day_cb.pack(side="left", padx=(0, 14), ipady=2)
        day_cb.bind("<<ComboboxSelected>>", lambda e: self._on_day_changed())

        # Ayırıcı
        ttk.Separator(f_row1, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        # Gelmeyen Öğretmen Seç
        self.lbl_abs_cap = ctk.CTkLabel(f_row1, text="Gelmeyen Öğretmen:", font=(FONT_FAMILY, 11, "bold"), text_color=theme.tok("text_primary"))
        self.lbl_abs_cap.pack(side="left", padx=(0, 6))
        self._add_teacher_lookup = {to_title_case(t.name): t for t in self.teachers}
        teacher_names = sorted(self._add_teacher_lookup.keys())
        cb_values = ["— Öğretmen Seçin —"] + teacher_names
        self.cb_add_teacher = ttk.Combobox(
            f_row1,
            textvariable=self.add_teacher_var,
            values=cb_values,
            state="readonly",
            width=22,
            font=(FONT_FAMILY, 10)
        )
        self.cb_add_teacher.pack(side="left", padx=(0, 8), ipady=2)
        self.cb_add_teacher.current(0)

        # Neden
        self.lbl_reason_cap = ctk.CTkLabel(f_row1, text="Neden:", font=(FONT_FAMILY, 11, "bold"), text_color=theme.tok("text_primary"))
        self.lbl_reason_cap.pack(side="left", padx=(0, 6))
        status_cb = ttk.Combobox(
            f_row1,
            textvariable=self.absence_status_var,
            values=["Raporlu", "İzinli", "Sevkli", "Görevli", "Mazeretli"],
            state="readonly",
            width=10,
            font=(FONT_FAMILY, 10)
        )
        status_cb.pack(side="left", padx=(0, 10), ipady=2)

        btn_add = ctk.CTkButton(
            f_row1,
            text="Listeye Ekle",
            image=self._icon("plus", color="#FFFFFF", size=13),
            compound="left",
            font=(FONT_FAMILY, 11, "bold"),
            fg_color=theme.tok("accent"),
            hover_color=theme.tok("accent_hover"),
            height=30,
            corner_radius=8,
            command=self._on_add_absent_teacher
        )
        btn_add.pack(side="left")

        # Satır 2: Dağıtım Tercihleri ve Bilgilendirme
        f_row2 = ctk.CTkFrame(self.control_card, fg_color="transparent")
        f_row2.pack(fill="x", padx=14, pady=(2, 8))

        # Nöbetçi/Ders
        self.lbl_cnt_cap = ctk.CTkLabel(f_row2, text="Ders Başına Nöbetçi:", font=(FONT_FAMILY, 10, "bold"), text_color=theme.tok("text_primary"))
        self.lbl_cnt_cap.pack(side="left", padx=(0, 6))
        count_cb = ttk.Combobox(
            f_row2,
            textvariable=self.teachers_per_lesson_var,
            values=[1, 2],
            state="readonly",
            width=4,
            font=(FONT_FAMILY, 10)
        )
        count_cb.pack(side="left", padx=(0, 14), ipady=1)

        # Ayırıcı
        ttk.Separator(f_row2, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        # Branşdaşa Ek Ders Öner Checkbox
        self.allow_branch_peers_var = tk.BooleanVar(value=True)
        self.chk_branch = ctk.CTkCheckBox(
            f_row2,
            text="Nöbetçi yetmezse branşdaşa ek ders öner (Gönüllü)",
            variable=self.allow_branch_peers_var,
            font=(FONT_FAMILY, 10, "bold"),
            text_color=theme.tok("text_primary"),
            checkbox_width=18,
            checkbox_height=18,
            corner_radius=4
        )
        self.chk_branch.pack(side="left", padx=(4, 12))

        # Boşta Kalanları Eşli/Tandem İkameye Ata Checkbox
        self.assign_tandem_for_unassigned_var = tk.BooleanVar(value=False)
        self.chk_tandem = ctk.CTkCheckBox(
            f_row2,
            text="Boşta kalanları eşli/ortak ata",
            variable=self.assign_tandem_for_unassigned_var,
            font=(FONT_FAMILY, 10, "bold"),
            text_color=theme.tok("text_primary"),
            checkbox_width=18,
            checkbox_height=18,
            corner_radius=4,
            command=self._on_tandem_checkbox_changed
        )
        self.chk_tandem.pack(side="left", padx=(4, 12))

        # Açıklama Rozeti
        self.lbl_info_badge = ctk.CTkLabel(
            f_row2,
            text="Okulda kabul: İlk-son ders aralığı",
            font=(FONT_FAMILY, 9),
            text_color=theme.tok("text_muted")
        )
        self.lbl_info_badge.pack(side="right")

        # 3. Gelmeyen Öğretmenler Çubuğu (Dinamik Rozetler / Tablar)
        self.f_absent_pills = ctk.CTkFrame(self, fg_color="transparent")
        self.f_absent_pills.pack(fill="x", padx=16, pady=(3, 3))

        # 4. O Günün Nöbetçi Öğretmenleri Bilgi Paneli (Kompakt ve Açılır/Kapanır)
        self.duty_banner = ctk.CTkFrame(
            self,
            fg_color=theme.tok("accent_soft"),
            border_width=1,
            border_color=theme.tok("accent_soft_border"),
            corner_radius=8
        )
        self.duty_banner.pack(fill="x", padx=16, pady=(2, 3))

        self.f_duty_header = ctk.CTkFrame(self.duty_banner, fg_color="transparent")
        self.f_duty_header.pack(fill="x", padx=12, pady=(5, 3))

        self.lbl_duty_title = ctk.CTkLabel(
            self.f_duty_header,
            text="Günün Nöbetçi Öğretmenleri ve Durumu",
            font=(FONT_FAMILY, 10, "bold"),
            text_color=theme.tok("accent_soft_text")
        )
        self.lbl_duty_title.pack(side="left")

        self.duty_expanded = True
        self.btn_toggle_duty = ctk.CTkButton(
            self.f_duty_header,
            text="▲ Detayları Gizle",
            font=(FONT_FAMILY, 9, "bold"),
            fg_color=theme.tok("accent_soft_hover"),
            hover_color=theme.tok("accent_soft_border"),
            text_color=theme.tok("accent_soft_text"),
            height=22,
            width=110,
            corner_radius=4,
            command=self._toggle_duty_banner
        )
        self.btn_toggle_duty.pack(side="right")

        self.f_duty_details = ctk.CTkFrame(self.duty_banner, fg_color="transparent")
        self.f_duty_details.pack(fill="x", padx=12, pady=(0, 5))

        self.lbl_duty_info = ctk.CTkLabel(
            self.f_duty_details,
            text="Günün Nöbetçileri yükleniyor...",
            font=(FONT_FAMILY, 9),
            text_color=theme.tok("accent_soft_text"),
            justify="left",
            anchor="w",
            wraplength=1120
        )
        self.lbl_duty_info.pack(fill="x", anchor="w")

        # 4.5. Adaletli İkame Teklif Bannerı
        self.f_proposal_banner = ctk.CTkFrame(self, fg_color="transparent", height=0)

        # 5. Alt Butonlar Barı (Temiz Renk Hiyerarşisi + Monokrom İkonlar)
        self.bottom_bar = ctk.CTkFrame(
            self,
            fg_color=theme.tok("surface"),
            corner_radius=10,
            border_width=1,
            border_color=theme.tok("border"),
            height=48
        )
        self.bottom_bar.pack(fill="x", side="bottom", padx=16, pady=(4, 8))

        btn_save = ctk.CTkButton(
            self.bottom_bar,
            text="Tüm Görevlendirmeleri Kaydet",
            image=self._icon("check", color="#FFFFFF", size=14),
            compound="left",
            font=(FONT_FAMILY, 11, "bold"),
            fg_color=theme.tok("success"),
            hover_color=theme.tok("success_hover"),
            text_color="#FFFFFF",
            height=34,
            corner_radius=8,
            command=self.save_assignments
        )
        btn_save.pack(side="left", padx=(10, 8), pady=6)

        btn_daily_preview = ctk.CTkButton(
            self.bottom_bar,
            text="Toplu Önizle & Yazdır",
            image=self._icon("printer", color="#FFFFFF", size=14),
            compound="left",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color=theme.tok("accent"),
            hover_color=theme.tok("accent_hover"),
            text_color="#FFFFFF",
            height=34,
            corner_radius=8,
            command=self.preview_daily
        )
        btn_daily_preview.pack(side="left", padx=(0, 6), pady=6)

        self.btn_single_preview = ctk.CTkButton(
            self.bottom_bar,
            text="Kişisel Fiş Önizle",
            image=self._icon("file_text", color=theme.tok("text_primary"), size=14),
            compound="left",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color=theme.tok("surface_subtle"),
            hover_color=theme.tok("surface_hover"),
            text_color=theme.tok("text_primary"),
            border_width=1,
            border_color=theme.tok("border"),
            height=34,
            corner_radius=8,
            command=self.preview_single
        )
        self.btn_single_preview.pack(side="left", padx=(0, 6), pady=6)

        self.btn_whatsapp = ctk.CTkButton(
            self.bottom_bar,
            text="WhatsApp",
            image=self._icon("send", color=theme.tok("success_text"), size=14),
            compound="left",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color=theme.tok("success_soft"),
            hover_color=theme.tok("success_pill_bg"),
            text_color=theme.tok("success_text"),
            border_width=1,
            border_color=theme.tok("success_soft_border"),
            height=34,
            corner_radius=8,
            command=self.open_whatsapp_dialog
        )
        self.btn_whatsapp.pack(side="left", padx=(0, 6), pady=6)

        self.btn_fairness = ctk.CTkButton(
            self.bottom_bar,
            text="İkame Adalet Karnesi",
            image=self._icon("scale", color=theme.tok("text_primary"), size=14),
            compound="left",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color=theme.tok("surface_subtle"),
            hover_color=theme.tok("surface_hover"),
            text_color=theme.tok("text_primary"),
            border_width=1,
            border_color=theme.tok("border"),
            height=34,
            corner_radius=8,
            command=self.show_fairness_report
        )
        self.btn_fairness.pack(side="left", padx=(0, 6), pady=6)

        self.btn_sub_close = ctk.CTkButton(
            self.bottom_bar,
            text="Kapat",
            image=self._icon("x", color=theme.tok("text_primary"), size=13),
            compound="left",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color=theme.tok("surface_subtle"),
            hover_color=theme.tok("surface_hover"),
            text_color=theme.tok("text_primary"),
            border_width=1,
            border_color=theme.tok("border"),
            height=34,
            width=84,
            corner_radius=8,
            command=self._on_close_clicked
        )
        self.btn_sub_close.pack(side="right", padx=(0, 10), pady=6)

        # 6. Dersler ve İkame Tablosu
        self.table_container = ctk.CTkFrame(
            self,
            fg_color=theme.tok("surface"),
            corner_radius=10,
            border_width=1,
            border_color=theme.tok("border")
        )
        self.table_container.pack(fill="both", expand=True, padx=16, pady=(2, 4))

        # Container Header Bar (Başlık + Seçili Öğretmen Durum/Ders Kontrolü)
        self.table_header_bar = ctk.CTkFrame(self.table_container, fg_color="transparent")
        self.table_header_bar.pack(fill="x", padx=14, pady=(8, 4))

        self.lbl_table_header = ctk.CTkLabel(
            self.table_header_bar,
            text="Seçili Gelmeyen Öğretmenin Dersleri ve İkameleri",
            font=(FONT_FAMILY, 12, "bold"),
            text_color=theme.tok("text_primary")
        )
        self.lbl_table_header.pack(side="left", anchor="w")

        self.f_active_teacher_controls = ctk.CTkFrame(self.table_header_bar, fg_color="transparent")

        self.lbl_active_status_cap = ctk.CTkLabel(
            self.f_active_teacher_controls,
            text="Durum:",
            font=(FONT_FAMILY, 10, "bold"),
            text_color=theme.tok("text_primary")
        )
        self.lbl_active_status_cap.pack(side="left", padx=(0, 4))

        self.cb_active_status = ttk.Combobox(
            self.f_active_teacher_controls,
            textvariable=self.active_status_var,
            values=["Raporlu", "İzinli", "Sevkli", "Görevli", "Mazeretli"],
            state="readonly",
            width=10,
            font=(FONT_FAMILY, 9)
        )
        self.cb_active_status.pack(side="left", padx=(0, 10), ipady=1)
        self.cb_active_status.bind("<<ComboboxSelected>>", lambda e: self._on_active_status_changed())

        self.lbl_period_summary = ctk.CTkLabel(
            self.f_active_teacher_controls,
            text="",
            font=(FONT_FAMILY, 10, "bold"),
            text_color=theme.tok("accent_soft_text")
        )
        self.lbl_period_summary.pack(side="left", padx=(0, 8))

        self.btn_select_all_periods = ctk.CTkButton(
            self.f_active_teacher_controls,
            text="Tüm Dersler",
            font=(FONT_FAMILY, 9, "bold"),
            fg_color=theme.tok("surface_subtle"),
            hover_color=theme.tok("surface_hover"),
            text_color=theme.tok("text_primary"),
            border_width=1,
            border_color=theme.tok("border"),
            width=82,
            height=24,
            corner_radius=6,
            command=self._select_all_periods_for_active
        )
        self.btn_select_all_periods.pack(side="left", padx=(0, 4))

        self.btn_clear_all_periods = ctk.CTkButton(
            self.f_active_teacher_controls,
            text="Temizle",
            font=(FONT_FAMILY, 9, "bold"),
            fg_color=theme.tok("surface_subtle"),
            hover_color=theme.tok("surface_hover"),
            text_color=theme.tok("text_primary"),
            border_width=1,
            border_color=theme.tok("border"),
            width=64,
            height=24,
            corner_radius=6,
            command=self._clear_all_periods_for_active
        )
        self.btn_clear_all_periods.pack(side="left")

        self.scroll_content = ctk.CTkScrollableFrame(self.table_container, fg_color="transparent")
        self.scroll_content.pack(fill="both", expand=True, padx=8, pady=(0, 6))

    def _toggle_duty_banner(self):
        self.duty_expanded = not self.duty_expanded
        if self.duty_expanded:
            self.f_duty_details.pack(fill="x", padx=12, pady=(0, 5))
            self.btn_toggle_duty.configure(text="▲ Detayları Gizle")
        else:
            self.f_duty_details.pack_forget()
            self.btn_toggle_duty.configure(text="▼ Detayları Göster")

    def _on_close_clicked(self):
        if self.on_finish:
            self.on_finish()
        elif hasattr(self, "master") and hasattr(self.master, "switch_page"):
            self.master.switch_page("weekly")

    def set_date(self, date_str: str):
        try:
            dt = datetime.date.fromisoformat(date_str)
            day_names_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
            cur_day_name = day_names_tr[dt.weekday()] if dt.weekday() < 5 else "Pazartesi"
            self.date_var.set(date_str)
            self.day_var.set(cur_day_name)
            self._on_date_changed()
        except Exception as e:
            logger.warning(f"SubstitutionView set_date hatası: {e}")

    def apply_theme(self):
        """Aktif Açık/Koyu temayı İkame paneline ve açık bileşenlere uygular."""
        c_bg = theme.tok("canvas_bg")
        surf = theme.tok("surface")
        sub = theme.tok("surface_subtle")
        hov = theme.tok("surface_hover")
        bdr = theme.tok("border")
        txt = theme.tok("text_primary")
        muted = theme.tok("text_muted")

        self.configure(fg_color=c_bg)
        if hasattr(self, "top_frame"):
            self.top_frame.configure(fg_color=surf, border_color=bdr)
        if hasattr(self, "top_accent_strip"):
            self.top_accent_strip.configure(fg_color=theme.tok("accent"))
        if hasattr(self, "lbl_top_title"):
            self.lbl_top_title.configure(
                text_color=txt,
                image=self._icon("repeat", color=theme.tok("accent"), size=15)
            )
        if hasattr(self, "lbl_top_desc"):
            self.lbl_top_desc.configure(text_color=muted)
        if hasattr(self, "control_card"):
            self.control_card.configure(fg_color=surf, border_color=bdr)
        for lbl_attr in ("lbl_date_cap", "lbl_day_cap", "lbl_abs_cap", "lbl_reason_cap", "lbl_cnt_cap", "lbl_table_header", "lbl_active_status_cap"):
            if hasattr(self, lbl_attr):
                getattr(self, lbl_attr).configure(text_color=txt)
        if hasattr(self, "lbl_period_summary"):
            self.lbl_period_summary.configure(text_color=theme.tok("accent_soft_text"))
        for btn_attr in ("btn_select_all_periods", "btn_clear_all_periods"):
            if hasattr(self, btn_attr):
                getattr(self, btn_attr).configure(
                    fg_color=sub,
                    hover_color=hov,
                    text_color=txt,
                    border_color=bdr
                )
        for chk_attr in ("chk_branch", "chk_tandem"):
            if hasattr(self, chk_attr):
                getattr(self, chk_attr).configure(text_color=txt)
        if hasattr(self, "lbl_info_badge"):
            self.lbl_info_badge.configure(text_color=muted)
        if hasattr(self, "duty_banner"):
            self.duty_banner.configure(fg_color=theme.tok("accent_soft"), border_color=theme.tok("accent_soft_border"))
        if hasattr(self, "lbl_duty_title"):
            self.lbl_duty_title.configure(text_color=theme.tok("accent_soft_text"))
        if hasattr(self, "lbl_duty_info"):
            self.lbl_duty_info.configure(text_color=theme.tok("accent_soft_text"))
        if hasattr(self, "btn_toggle_duty"):
            self.btn_toggle_duty.configure(
                fg_color=theme.tok("accent_soft_hover"),
                hover_color=theme.tok("accent_soft_border"),
                text_color=theme.tok("accent_soft_text")
            )
        if hasattr(self, "bottom_bar"):
            self.bottom_bar.configure(fg_color=surf, border_color=bdr)
        for btn_attr, ic_name in (("btn_single_preview", "file_text"), ("btn_fairness", "scale"), ("btn_sub_close", "x")):
            if hasattr(self, btn_attr):
                getattr(self, btn_attr).configure(
                    fg_color=sub,
                    hover_color=hov,
                    text_color=txt,
                    border_color=bdr,
                    image=self._icon(ic_name, color=txt, size=14 if ic_name != "x" else 13)
                )
        if hasattr(self, "btn_whatsapp"):
            s_txt = theme.tok("success_text")
            self.btn_whatsapp.configure(
                fg_color=theme.tok("success_soft"),
                hover_color=theme.tok("success_pill_bg"),
                text_color=s_txt,
                border_color=theme.tok("success_soft_border"),
                image=self._icon("send", color=s_txt, size=14)
            )
        if hasattr(self, "table_container"):
            self.table_container.configure(fg_color=surf, border_color=bdr)
        self._save_current_rows_to_cache()
        self._refresh_pills_and_view()

    def load_data(self):
        self.teachers = self.db.get_teachers(active_only=True)
        self.all_teachers = self.db.get_teachers(active_only=False)
        self.teacher_map = {t.id: t for t in self.all_teachers}
        self.days = self.db.get_days()
        self._add_teacher_lookup = {to_title_case(t.name): t for t in self.teachers}
        teacher_names = sorted(self._add_teacher_lookup.keys())
        if hasattr(self, "cb_add_teacher"):
            self.cb_add_teacher.configure(values=["— Öğretmen Seçin —"] + teacher_names)
        self._on_date_changed()

    # --- Kısmi / Ders Bazlı Devamsızlık Yardımcıları ---
    def _get_teacher_busy_periods(self, teacher_id: str, day_name: Optional[str] = None) -> List[int]:
        d_name = day_name or self.day_var.get()
        lessons = self.sub_service.get_teacher_schedule(teacher_id, d_name)
        return sorted([l.period for l in lessons if not l.is_free])

    def _resolve_absent_periods(self, teacher_id: str) -> Set[int]:
        if teacher_id in self.teacher_absent_periods and self.teacher_absent_periods[teacher_id] is not None:
            return set(self.teacher_absent_periods[teacher_id])
        return set(self._get_teacher_busy_periods(teacher_id))

    def _is_partial_absence(self, teacher_id: str) -> bool:
        busy = self._get_teacher_busy_periods(teacher_id)
        if not busy:
            return False
        selected = self._resolve_absent_periods(teacher_id)
        return 0 < len(selected) < len(busy)

    def _get_absent_periods_map(self) -> Dict[str, Optional[Set[int]]]:
        res: Dict[str, Optional[Set[int]]] = {}
        for t in self.absent_teachers:
            busy = set(self._get_teacher_busy_periods(t.id))
            sel = self._resolve_absent_periods(t.id)
            if not busy or busy.issubset(sel):
                res[t.id] = None
            else:
                res[t.id] = set(sel)
        return res

    def _build_pill_text(self, teacher: Teacher) -> str:
        status = self.teacher_absence_status.get(teacher.id, "Raporlu")
        busy = self._get_teacher_busy_periods(teacher.id)
        sel = self._resolve_absent_periods(teacher.id)
        if busy and len(sel) == 0:
            return f"{to_title_case(teacher.name)} ({status} • 0 Ders)"
        if busy and 0 < len(sel) < len(busy):
            p_str = ",".join(map(str, sorted(sel)))
            return f"{to_title_case(teacher.name)} ({status} • {p_str}.D)"
        return f"{to_title_case(teacher.name)} ({status})"

    def _update_period_summary_badge(self):
        if not hasattr(self, "lbl_period_summary"):
            return
        tid = self.active_teacher_id
        if not tid:
            self.lbl_period_summary.configure(text="")
            return
        busy = self._get_teacher_busy_periods(tid)
        if not busy:
            self.lbl_period_summary.configure(text="0 Ders", text_color=theme.tok("text_muted"))
            return
        sel = sorted(self._resolve_absent_periods(tid))
        total_cnt = len(busy)
        sel_cnt = len(sel)
        if sel_cnt == 0:
            self.lbl_period_summary.configure(
                text=f"0/{total_cnt} Ders (Seçili Yok)",
                text_color=theme.tok("danger_text")
            )
        elif sel_cnt < total_cnt:
            p_str = ", ".join(map(str, sel))
            self.lbl_period_summary.configure(
                text=f"{sel_cnt}/{total_cnt} Ders (Kısmi: {p_str}.D)",
                text_color=theme.tok("warning_text")
            )
        else:
            self.lbl_period_summary.configure(
                text=f"{sel_cnt}/{total_cnt} Ders (Tüm Gün)",
                text_color=theme.tok("accent_soft_text")
            )

    # --- Gelmeyen Öğretmenler Yönetimi ---
    def _load_initial_absent_teachers(self):
        date_str = self.date_var.get().strip()
        self.current_week_start = self.sub_service._ensure_week_start(date_str)
        existing = self.db.get_substitutions_for_date(date_str)
        attendance = self.db.get_attendance_records(date_str=date_str)

        self.absent_teachers = []
        self.assignments_cache.clear()
        self.teacher_absence_status.clear()
        self.teacher_absent_periods.clear()
        self._removed_absent_ids.clear()
        self.active_teacher_id = None

        initial_ids = set()
        att_by_tid: Dict[str, AttendanceRecord] = {}
        for s in existing:
            if s.absent_teacher_id:
                initial_ids.add(s.absent_teacher_id)
        for a in attendance:
            if a.teacher_id:
                initial_ids.add(a.teacher_id)
                self.teacher_absence_status[a.teacher_id] = a.status
                att_by_tid[a.teacher_id] = a

        # Mevcut kayıtlı atamaları önbelleğe al
        for s in existing:
            if s.absent_teacher_id not in self.assignments_cache:
                self.assignments_cache[s.absent_teacher_id] = []
            self.assignments_cache[s.absent_teacher_id].append(s)

        for tid in initial_ids:
            t = self.teacher_map.get(tid)
            if t and t not in self.absent_teachers:
                self.absent_teachers.append(t)
                if tid not in self.teacher_absence_status:
                    self.teacher_absence_status[tid] = "Raporlu"
                if self.assignments_cache.get(tid):
                    self.teacher_absent_periods[tid] = {s.period for s in self.assignments_cache[tid]}
                elif tid in att_by_tid:
                    self.teacher_absent_periods[tid] = parse_absent_periods_str(att_by_tid[tid].periods_missed)
                else:
                    self.teacher_absent_periods[tid] = None

        if self.absent_teachers:
            self.active_teacher_id = self.absent_teachers[0].id
        else:
            self.active_teacher_id = None

        self._refresh_pills_and_view()

    def _on_add_absent_teacher(self):
        name = self.add_teacher_var.get().strip()
        if not name or name == "— Öğretmen Seçin —":
            messagebox.showwarning("Uyarı", "Lütfen bir öğretmen seçin.", parent=self)
            return

        lookup = getattr(self, "_add_teacher_lookup", {})
        t = lookup.get(name) or next(
            (teach for teach in self.teachers if teach.name == name or teach.name.casefold() == name.casefold()),
            None
        )
        if not t:
            messagebox.showwarning("Uyarı", "Seçilen öğretmen bulunamadı.", parent=self)
            return

        if any(at.id == t.id for at in self.absent_teachers):
            messagebox.showinfo("Bilgi", f"'{t.name}' zaten gelmeyenler listesinde yer alıyor.", parent=self, toast=True, toast_type="info")
            self.active_teacher_id = t.id
            self._refresh_pills_and_view()
            return

        self._save_current_rows_to_cache()
        self._removed_absent_ids.discard(t.id)
        self.absent_teachers.append(t)
        self.teacher_absence_status[t.id] = self.absence_status_var.get().strip() or "Raporlu"
        self.teacher_absent_periods[t.id] = set(self._get_teacher_busy_periods(t.id))
        self.active_teacher_id = t.id
        self._refresh_pills_and_view()

    def _remove_absent_teacher(self, teacher_id: str):
        self._save_current_rows_to_cache()
        t = self.teacher_map.get(teacher_id)
        if not t:
            return

        if messagebox.askyesno(
            "Onay",
            f"'{t.name}' gelmeyenler listesinden çıkarılsın mı?",
            parent=self,
            yes_text="Listeden Çıkar",
            no_text="Vazgeç",
            danger=True,
        ):
            self.absent_teachers = [at for at in self.absent_teachers if at.id != teacher_id]
            self.assignments_cache.pop(teacher_id, None)
            self.teacher_absence_status.pop(teacher_id, None)
            self.teacher_absent_periods.pop(teacher_id, None)
            self._removed_absent_ids.add(teacher_id)
            if self.active_teacher_id == teacher_id:
                self.active_teacher_id = self.absent_teachers[0].id if self.absent_teachers else None
            self._refresh_pills_and_view()

    def _refresh_pills_and_view(self):
        # Rozet çubuğunu temizle ve yeniden oluştur
        for w in self.f_absent_pills.winfo_children():
            w.destroy()
        self._pill_buttons.clear()

        count = len(self.absent_teachers)
        lbl_lbl = ctk.CTkLabel(
            self.f_absent_pills,
            text=f"Gelmeyen Öğretmenler ({count}):",
            font=(FONT_FAMILY, 11, "bold"),
            text_color=theme.tok("text_primary")
        )
        lbl_lbl.pack(side="left", padx=(0, 8), pady=2)

        if not self.absent_teachers:
            lbl_none = ctk.CTkLabel(
                self.f_absent_pills,
                text="Henüz gelmeyen öğretmen eklenmedi. Yukarıdan seçip 'Listeye Ekle'ye tıklayın.",
                font=(FONT_FAMILY, 10, "italic"),
                text_color=theme.tok("text_muted")
            )
            lbl_none.pack(side="left", padx=(0, 8), pady=2)

        for t in self.absent_teachers:
            is_active = (t.id == self.active_teacher_id)

            pill_bg = theme.tok("accent") if is_active else theme.tok("pill_neutral_bg")
            pill_hover = theme.tok("accent_hover") if is_active else theme.tok("pill_neutral_hover")
            text_col = "#FFFFFF" if is_active else theme.tok("pill_neutral_text")

            pill_frame = ctk.CTkFrame(self.f_absent_pills, fg_color=pill_bg, corner_radius=12)
            pill_frame.pack(side="left", padx=4, pady=2)

            btn_pill = ctk.CTkButton(
                pill_frame,
                text=self._build_pill_text(t),
                image=self._icon("user", color=text_col, size=13),
                compound="left",
                font=(FONT_FAMILY, 10, "bold" if is_active else "normal"),
                fg_color="transparent",
                hover_color=pill_hover,
                text_color=text_col,
                height=26,
                command=lambda tid=t.id: self._switch_active_teacher(tid)
            )
            btn_pill.pack(side="left", padx=(6, 0))
            self._pill_buttons[t.id] = btn_pill

            btn_del = ctk.CTkButton(
                pill_frame,
                text="",
                image=self._icon("x", color="#FECACA" if is_active else theme.tok("danger_text"), size=12),
                fg_color="transparent",
                hover_color=theme.tok("danger_soft_hover"),
                width=22,
                height=26,
                command=lambda tid=t.id: self._remove_absent_teacher(tid)
            )
            btn_del.pack(side="left", padx=(0, 4))

        # Sağ tarafa Otomatik Dağıtım Butonları
        f_actions = ctk.CTkFrame(self.f_absent_pills, fg_color="transparent")
        f_actions.pack(side="right")

        btn_auto_all = ctk.CTkButton(
            f_actions,
            text="Tüm Gelmeyenler İçin Dağıt",
            image=self._icon("zap", color="#FFFFFF", size=13),
            compound="left",
            font=(FONT_FAMILY, 11, "bold"),
            fg_color=theme.tok("warning"),
            hover_color="#B45309",
            text_color="#FFFFFF",
            corner_radius=8,
            height=30,
            command=self.auto_match_all_teachers
        )
        btn_auto_all.pack(side="right", padx=(8, 0))

        btn_auto_single = ctk.CTkButton(
            f_actions,
            text="Bu Öğretmen İçin Dağıt",
            image=self._icon("zap", color="#FFFFFF", size=13),
            compound="left",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color=theme.tok("accent"),
            hover_color=theme.tok("accent_hover"),
            text_color="#FFFFFF",
            corner_radius=8,
            height=30,
            command=self.auto_match_single_teacher
        )
        btn_auto_single.pack(side="right")

        self._render_active_teacher_lessons()

    def _switch_active_teacher(self, teacher_id: str):
        if self.active_teacher_id != teacher_id:
            self._save_current_rows_to_cache()
            self.active_teacher_id = teacher_id
            self._refresh_pills_and_view()

    def _save_current_rows_to_cache(self):
        if not self.active_teacher_id:
            return
        if not self.period_rows:
            return
        self.teacher_absent_periods[self.active_teacher_id] = {
            r["period"] for r in self.period_rows
            if r.get("is_absent_var") is None or r["is_absent_var"].get()
        }
        assignments = self._collect_current_rows()
        self.assignments_cache[self.active_teacher_id] = assignments

    def _get_all_in_memory_assignments(self, save_current: bool = False) -> List[SubstitutionAssignment]:
        """Tüm gelmeyen öğretmenlerin bellekteki atamalarını tek listede toplar."""
        if save_current:
            self._save_current_rows_to_cache()
        all_subs = []
        for t_id, subs in self.assignments_cache.items():
            all_subs.extend(subs)
        return all_subs

    # --- Banner ve Tarih Güncellemeleri ---
    def _on_date_changed(self):
        date_str = self.date_var.get().strip()
        try:
            dt = datetime.date.fromisoformat(date_str)
            day_names_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
            if dt.weekday() < 5:
                self.day_var.set(day_names_tr[dt.weekday()])
        except Exception:
            pass
        self._load_initial_absent_teachers()

    def _on_day_changed(self):
        self.assignments_cache.clear()
        self.teacher_absent_periods.clear()
        self._render_active_teacher_lessons()

    def _update_duty_banner(self):
        day_name = self.day_var.get()
        duty_info = self.sub_service.get_day_duty_teachers(self.current_week_start, day_name)
        if not duty_info:
            if hasattr(self, "lbl_duty_title"):
                self.lbl_duty_title.configure(text=f"⚠️ {day_name} günü için ({self.current_week_start} haftası) atanmış nöbetçi öğretmen bulunamadı.")
            self.lbl_duty_info.configure(text="")
            return

        all_subs = self._get_all_in_memory_assignments(save_current=False)
        assigned_counts: Dict[str, int] = defaultdict(int)
        assigned_periods_map: Dict[str, List[int]] = defaultdict(list)
        for s in all_subs:
            if s.duty_teacher_id:
                assigned_counts[s.duty_teacher_id] += 1
                assigned_periods_map[s.duty_teacher_id].append(s.period)

        absent_periods_map = self._get_absent_periods_map()
        total_free = 0
        for d in duty_info:
            tid = d["teacher"].id
            if tid in absent_periods_map:
                abs_p = absent_periods_map[tid]
                if abs_p is None:
                    continue
                total_free += len([p for p in d["free_periods"] if p not in abs_p])
            else:
                total_free += len(d["free_periods"])
        total_given = sum(assigned_counts.values())

        if hasattr(self, "lbl_duty_title"):
            self.lbl_duty_title.configure(
                text=f"{day_name} Günü Nöbetçileri: {len(duty_info)} Öğretmen  •  {total_free} Saat Boş Ders  •  {total_given} Saat İkame Dağıtıldı"
            )

        items = []
        for d in duty_info:
            t = d["teacher"]
            t_disp = to_title_case(t.name)
            loc = d["location"].name if d["location"] else "-"
            if t.id in absent_periods_map and absent_periods_map[t.id] is None:
                items.append(f"• {t_disp} ({loc}) [Gelmeyen - Muaf]")
            else:
                abs_p = absent_periods_map.get(t.id)
                eff_free = [p for p in d["free_periods"] if not abs_p or p not in abs_p]
                free_str = ", ".join(map(str, eff_free)) if eff_free else "Dolu"
                given = assigned_counts[t.id]
                given_str = f" | {given}s ikame ({', '.join(map(str, sorted(assigned_periods_map[t.id])))}.D)" if given > 0 else " | İkame yok"
                partial_tag = f" [Kısmi Yok: {','.join(map(str, sorted(abs_p)))}.D]" if abs_p else ""
                items.append(f"• {t_disp} ({loc}) -> Boş: {free_str}{given_str}{partial_tag}")

        # İkişerli gruplayarak dikey alanı yarı yarıya tasarruf et
        paired_lines = []
        for i in range(0, len(items), 2):
            if i + 1 < len(items):
                paired_lines.append(f"{items[i]:<56}   {items[i+1]}")
            else:
                paired_lines.append(items[i])

        self.lbl_duty_info.configure(text="\n".join(paired_lines))
        self._update_proposal_banner()

    def _update_proposal_banner(self):
        for w in self.f_proposal_banner.winfo_children():
            w.destroy()
        self.f_proposal_banner.pack_forget()

        all_subs = self._get_all_in_memory_assignments(save_current=False)
        if not all_subs:
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        report = self.sub_service.get_fairness_report(
            date_str=date_str,
            day_name=day_name,
            assignments=all_subs,
            week_start=self.current_week_start,
            absent_teacher_ids=[t.id for t in self.absent_teachers],
            absent_periods_by_teacher=self._get_absent_periods_map()
        )

        if self.assign_tandem_for_unassigned_var.get() and report.tandem_assignments:
            self.f_proposal_banner.pack(fill="x", padx=16, pady=(0, 3), before=self.table_container)
            card = ctk.CTkFrame(self.f_proposal_banner, fg_color="#F0FDF4", border_width=1, border_color="#BBF7D0", corner_radius=8)
            card.pack(fill="x")

            lbl_txt = ctk.CTkLabel(
                card,
                text=f"✔ Eşli/Ortak İkameler Aktif: Boşta kalan {len(report.tandem_assignments)} ders diğer nöbetçilerin yanına eşli atanarak iş yükü adilce dengelendi.",
                font=(FONT_FAMILY, 10, "bold"),
                text_color="#166534"
            )
            lbl_txt.pack(side="left", padx=14, pady=6)

            btn_rev = ctk.CTkButton(
                card,
                text="↩ Eşli İkameleri Kaldır",
                font=(FONT_FAMILY, 9, "bold"),
                fg_color="#E2E8F0",
                hover_color="#CBD5E1",
                text_color="#0F172A",
                height=26,
                corner_radius=5,
                command=self._disable_tandem_and_recalc
            )
            btn_rev.pack(side="right", padx=10, pady=6)

        elif not self.assign_tandem_for_unassigned_var.get() and report.proposals:
            self.f_proposal_banner.pack(fill="x", padx=16, pady=(0, 3), before=self.table_container)
            card = ctk.CTkFrame(self.f_proposal_banner, fg_color="#EFF6FF", border_width=1, border_color="#BFDBFE", corner_radius=8)
            card.pack(fill="x")

            msg = (
                f"💡 ADALETLİ İKAME TEKLİFİ: O gün nöbetçi olup henüz hiç boş ders doldurma görevi almamış {len(report.proposals)} öğretmen tespit edildi!\n"
                f"Bu öğretmenleri boş ders saatlerinde başkasının yanına (ortak/eşli gözetmen) görevlendirerek iş yükünü adilce dengelemek ister misiniz?"
            )
            lbl_txt = ctk.CTkLabel(
                card,
                text=msg,
                font=(FONT_FAMILY, 10, "bold"),
                text_color="#1E40AF",
                justify="left"
            )
            lbl_txt.pack(side="left", padx=14, pady=6)

            btn_acc = ctk.CTkButton(
                card,
                text=f"👥 Teklifi Kabul Et & Eşli/Adil Görevlendir ({len(report.proposals)} Görev)",
                font=(FONT_FAMILY, 10, "bold"),
                fg_color=COLOR_PRIMARY,
                hover_color=COLOR_SECONDARY,
                height=28,
                corner_radius=6,
                command=self._enable_tandem_and_recalc
            )
            btn_acc.pack(side="right", padx=10, pady=6)

    def _enable_tandem_and_recalc(self):
        self.assign_tandem_for_unassigned_var.set(True)
        self.auto_match_all_teachers()

    def _disable_tandem_and_recalc(self):
        self.assign_tandem_for_unassigned_var.set(False)
        self.auto_match_all_teachers()

    def _on_tandem_checkbox_changed(self):
        if self.absent_teachers:
            self.auto_match_all_teachers()

    # --- Ders Tablosu Render ---
    def _render_active_teacher_lessons(self):
        for w in self.scroll_content.winfo_children():
            w.destroy()
        self.period_rows.clear()

        teacher = self.teacher_map.get(self.active_teacher_id) if self.active_teacher_id else None
        if not teacher:
            if hasattr(self, "f_active_teacher_controls"):
                self.f_active_teacher_controls.pack_forget()
            self.lbl_table_header.configure(text="Dersler ve İkame Görevlendirme Tablosu")
            f_empty = ctk.CTkFrame(self.scroll_content, fg_color="transparent")
            f_empty.pack(expand=True, fill="both", pady=40)

            ctk.CTkLabel(
                f_empty,
                text="Henüz gelmeyen bir öğretmen seçilmedi.",
                font=(FONT_FAMILY, 13, "bold"),
                text_color=theme.tok("text_primary")
            ).pack(pady=(0, 6))

            ctk.CTkLabel(
                f_empty,
                text="Yukarıdaki 'Gelmeyen Öğretmen' kutusundan seçim yapıp 'Listeye Ekle' butonuna basınız.\nBirden fazla öğretmen ekleyerek tüm dersleri tek tıkla adil ve çakışmasız dağıtabilirsiniz.",
                font=(FONT_FAMILY, 11),
                text_color=theme.tok("text_muted"),
                justify="center"
            ).pack()

            self._update_duty_banner()
            return

        status = self.teacher_absence_status.get(teacher.id, "Raporlu")
        is_official_duty = is_official_duty_status(status)
        self.lbl_table_header.configure(text=f"{to_title_case(teacher.name)} ({teacher.branch} - {status}) Dersleri ve Görevlendirilen Nöbetçiler")
        if hasattr(self, "f_active_teacher_controls"):
            self.active_status_var.set(status)
            self.f_active_teacher_controls.pack(side="right")
            self._update_period_summary_badge()

        day_name = self.day_var.get()
        lessons = self.sub_service.get_teacher_schedule(teacher.id, day_name)

        if not lessons:
            lbl = ctk.CTkLabel(
                self.scroll_content,
                text=f"'{to_title_case(teacher.name)}' isimli öğretmenin {day_name} günü ders programı bulunamadı.",
                font=(FONT_FAMILY, 11),
                text_color=theme.tok("text_muted")
            )
            lbl.pack(pady=30)
            self._update_duty_banner()
            return

        # Bellekteki veya veritabanındaki kayıtlı atamalar
        date_str = self.date_var.get().strip()
        cached_subs = self.assignments_cache.get(teacher.id)
        if cached_subs is None:
            db_subs = [s for s in self.db.get_substitutions_for_date(date_str) if s.absent_teacher_id == teacher.id]
            cached_subs = db_subs
            self.assignments_cache[teacher.id] = cached_subs

        existing_map: Dict[int, List[SubstitutionAssignment]] = defaultdict(list)
        for s in cached_subs:
            existing_map[s.period].append(s)

        # Görevli-İzinli (Madde 16) bilgilendirme şeridi
        if is_official_duty:
            info_banner = ctk.CTkFrame(
                self.scroll_content,
                fg_color="#FFFBEB",
                corner_radius=6,
                border_width=1,
                border_color="#FCD34D"
            )
            info_banner.pack(fill="x", pady=(0, 6), padx=4)
            ctk.CTkLabel(
                info_banner,
                text="ℹ️ Görevli-İzinli (MEB Md. 16): Asıl öğretmen kendi ek dersini almaya devam ettiğinden, yerine giren öğretmen aynı branşta olsa dahi ek ders hak etmez.",
                font=(FONT_FAMILY, 10, "bold"),
                text_color="#92400E",
                anchor="w"
            ).pack(fill="x", padx=10, pady=6)

        # Başlık Satırı
        tbl_hdr_bg = theme.tok("table_header_bg")
        tbl_hdr_txt = theme.tok("table_header_text")
        h_frame = ctk.CTkFrame(self.scroll_content, fg_color=tbl_hdr_bg, corner_radius=8)
        h_frame.pack(fill="x", pady=(0, 6), padx=4, ipady=6)

        ctk.CTkLabel(h_frame, text="Yok", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, width=44, anchor="center").pack(side="left", padx=(6, 0))
        ctk.CTkLabel(h_frame, text="Ders Saati", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, width=72, anchor="w").pack(side="left")
        ctk.CTkLabel(h_frame, text="Saat Aralığı", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, width=95, anchor="w").pack(side="left")
        ctk.CTkLabel(h_frame, text="Sınıf", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, width=60, anchor="w").pack(side="left")
        ctk.CTkLabel(h_frame, text="Ders", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, width=145, anchor="w").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(h_frame, text="Durum / Uyarı", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, width=165, anchor="w").pack(side="right", padx=(6, 10))
        ctk.CTkLabel(h_frame, text="Görevlendirilen Öğretmen(ler)", font=(FONT_FAMILY, 10, "bold"), text_color=tbl_hdr_txt, anchor="w").pack(side="left", padx=(0, 8))

        # Diğer gelmeyen öğretmenlerin atamaları (saat çakışması tespiti için)
        other_subs = []
        for tid, s_list in self.assignments_cache.items():
            if tid != teacher.id:
                other_subs.extend(s_list)

        selected_periods = self._resolve_absent_periods(teacher.id)
        absent_periods_map = self._get_absent_periods_map()

        has_busy_lesson = False
        for l in sorted(lessons, key=lambda x: x.period):
            if l.is_free:
                continue
            has_busy_lesson = True

            candidates = self.sub_service.find_candidates_for_period(
                week_start=self.current_week_start,
                day_name=day_name,
                period=l.period,
                absent_teacher_id=teacher.id,
                absent_teacher_branch=teacher.branch,
                date_str=date_str,
                exclude_teacher_ids=[at.id for at in self.absent_teachers],
                active_substitutions=other_subs,
                absent_periods_by_teacher=absent_periods_map
            )

            cb_values = ["— Öğretmen Seçin —"]
            teacher_option_map = {}
            for c in candidates:
                c_name = to_title_case(c["teacher"].name)
                if c.get("is_duty"):
                    role_text = "[Nöbetçi]"
                    if c["is_free"]:
                        status_text = "[BOŞ]"
                    else:
                        ld = c.get('lesson_desc', 'Dolu')
                        if ld.startswith("⚠️") or ld.startswith("⛔") or ld.startswith("🔴") or ld.startswith("⚪"):
                            status_text = ld
                        else:
                            status_text = f"[{ld}]"
                    ek_ders_tag = " [Ek Ders]" if (not is_official_duty and c.get("is_branch_match") and c["is_free"]) else ""
                    opt_text = f"{c_name} {role_text} {status_text}{ek_ders_tag}"
                else:
                    role_text = "[Branşdaş]"
                    if c["is_free"]:
                        status_text = "[BOŞ - Ek Ders Yok (Görevli)]" if is_official_duty else "[BOŞ - Ek Ders]"
                    else:
                        ld = c.get('lesson_desc', 'Dolu')
                        if ld.startswith("⚠️") or ld.startswith("⛔") or ld.startswith("🔴") or ld.startswith("⚪"):
                            status_text = ld
                        else:
                            status_text = f"[{ld}]"
                    opt_text = f"{c_name} {role_text} {status_text}"
                cb_values.append(opt_text)
                teacher_option_map[opt_text] = c["teacher"]

            row_f = ctk.CTkFrame(
                self.scroll_content,
                fg_color=theme.tok("surface_subtle"),
                corner_radius=8,
                border_width=1,
                border_color=theme.tok("border_subtle")
            )
            row_f.pack(fill="x", pady=3, padx=4, ipady=4)

            is_absent_var = tk.BooleanVar(value=(l.period in selected_periods))
            chk_absent = ctk.CTkCheckBox(
                row_f,
                text="",
                variable=is_absent_var,
                width=24,
                checkbox_width=18,
                checkbox_height=18,
                corner_radius=4
            )
            chk_absent.pack(side="left", padx=(12, 14))

            row_txt = theme.tok("text_primary")
            ctk.CTkLabel(row_f, text=f"{l.period}. Ders", font=(FONT_FAMILY, 10, "bold"), text_color=row_txt, width=72, anchor="w").pack(side="left")
            period_times = self.db.get_period_times() if hasattr(self.db, "get_period_times") else PERIOD_TIMES
            time_str = period_times.get(l.period, "")
            ctk.CTkLabel(row_f, text=time_str, font=(FONT_FAMILY, 10), text_color=row_txt, width=95, anchor="w").pack(side="left")
            ctk.CTkLabel(row_f, text=l.class_name, font=(FONT_FAMILY, 10, "bold"), text_color=theme.tok("accent"), width=60, anchor="w").pack(side="left")
            subj_disp = l.subject_code if len(l.subject_code) <= 20 else l.subject_code[:18] + ".."
            ctk.CTkLabel(row_f, text=subj_disp, font=(FONT_FAMILY, 10), text_color=row_txt, width=145, anchor="w").pack(side="left", padx=(0, 8))

            # Sağ durum etiketi taşmayı önlemek için container'dan önce paketlenir
            lbl_status = ctk.CTkLabel(
                row_f,
                text="Atama bekleniyor",
                font=(FONT_FAMILY, 9, "bold"),
                text_color=theme.tok("text_muted"),
                width=165,
                anchor="w"
            )
            lbl_status.pack(side="right", padx=(6, 10))

            duty_container = ctk.CTkFrame(row_f, fg_color="transparent")
            duty_container.pack(side="left", fill="x", expand=True, padx=(0, 6))

            slots_frame = ctk.CTkFrame(duty_container, fg_color="transparent")
            slots_frame.pack(side="left", fill="x", expand=True)

            row_data = {
                "period": l.period,
                "lesson": l,
                "row_frame": row_f,
                "is_absent_var": is_absent_var,
                "chk_absent": chk_absent,
                "slots_frame": slots_frame,
                "slots": [],
                "opt_map": teacher_option_map,
                "cb_values": cb_values,
                "candidates": candidates,
                "status_lbl": lbl_status
            }

            btn_add = ctk.CTkButton(
                duty_container,
                text="Ekle",
                image=self._icon("plus", color=row_txt, size=12),
                compound="left",
                font=(FONT_FAMILY, 9, "bold"),
                fg_color=theme.tok("pill_neutral_bg"),
                hover_color=theme.tok("pill_neutral_hover"),
                text_color=row_txt,
                border_width=1,
                border_color=theme.tok("border"),
                width=62,
                height=26,
                corner_radius=6,
                command=lambda rd=row_data: self._add_teacher_slot(rd)
            )
            btn_add.pack(side="right", anchor="n", padx=(6, 0), pady=2)
            row_data["btn_add"] = btn_add
            chk_absent.configure(command=lambda rd=row_data: self._on_period_absent_toggled(rd))

            self.period_rows.append(row_data)

            # Önceden kayıtlı olan görevlendirmeleri yükle
            existing_for_period = existing_map.get(l.period, [])
            valid_existing = [s for s in existing_for_period if s.duty_teacher_id]
            if valid_existing:
                for s in valid_existing:
                    self._add_teacher_slot(row_data, teacher_id=s.duty_teacher_id)
            else:
                self._add_teacher_slot(row_data)

            self._apply_row_absent_visual(row_data)

        if not has_busy_lesson:
            lbl_empty = ctk.CTkLabel(
                self.scroll_content,
                text=f"✔ '{teacher.name}' isimli öğretmenin {day_name} günü dersi bulunmamaktadır (Tüm gün boş).",
                font=(FONT_FAMILY, 11, "bold"),
                text_color="#16A34A"
            )
            lbl_empty.pack(pady=30)

        # Tablo çizildikten sonra nöbetçi özetini güncelle
        self._update_duty_banner()

    def _add_teacher_slot(self, row_data: Dict[str, Any], teacher_id: Optional[str] = None):
        slot_f = ctk.CTkFrame(row_data["slots_frame"], fg_color="transparent")
        slot_f.pack(side="top", fill="x", pady=2)

        var_choice = tk.StringVar(value=row_data["cb_values"][0])

        if teacher_id:
            found = False
            for opt_text, t_obj in row_data["opt_map"].items():
                if t_obj.id == teacher_id:
                    var_choice.set(opt_text)
                    found = True
                    break
            if not found:
                t_obj = self.teacher_map.get(teacher_id)
                if t_obj:
                    opt_text = f"{to_title_case(t_obj.name)} [Kat Nöbetçisi Gözetmen]"
                    row_data["cb_values"].append(opt_text)
                    row_data["opt_map"][opt_text] = t_obj
                    var_choice.set(opt_text)

        btn_del = ctk.CTkButton(
            slot_f,
            text="",
            image=self._icon("x", color=theme.tok("danger_text"), size=12),
            fg_color=theme.tok("danger_soft"),
            hover_color=theme.tok("danger_soft_hover"),
            width=26,
            height=26,
            corner_radius=6,
            command=lambda rd=row_data: None
        )

        cb = ttk.Combobox(
            slot_f,
            textvariable=var_choice,
            values=row_data["cb_values"],
            state="readonly",
            style="SubCandidate.TCombobox",
            width=36,
            font=(FONT_FAMILY, 9)
        )
        btn_del.pack(side="right", padx=(4, 0))
        cb.pack(side="left", fill="x", expand=True, ipady=2)
        cb.set(var_choice.get())

        slot_item = {"var": var_choice, "cb": cb, "frame": slot_f, "btn_del": btn_del}
        row_data["slots"].append(slot_item)
        btn_del.configure(command=lambda rd=row_data, si=slot_item: self._remove_teacher_slot(rd, si))

        cb.bind("<<ComboboxSelected>>", lambda e, rd=row_data: self._update_row_status(rd))
        self._update_row_status(row_data)

    def _remove_teacher_slot(self, row_data: Dict[str, Any], slot_item: Dict[str, Any]):
        if len(row_data["slots"]) > 1:
            slot_item["frame"].destroy()
            row_data["slots"].remove(slot_item)
        else:
            slot_item["var"].set(row_data["cb_values"][0])
            slot_item["cb"].set(row_data["cb_values"][0])
        self._update_row_status(row_data)

    def _update_row_status(self, row_data: Dict[str, Any]):
        assigned_teachers = []
        has_conflict = False
        for s in row_data["slots"]:
            val = s["var"].get()
            t_obj = row_data["opt_map"].get(val)
            if t_obj:
                assigned_teachers.append(t_obj)
                if "⚠️" in val or "⛔" in val or "❌" in val or "🔴" in val:
                    has_conflict = True

        lbl = row_data["status_lbl"]
        if row_data.get("is_absent_var") is not None and not row_data["is_absent_var"].get():
            lbl.configure(text="✓ Öğretmen Derste", text_color=theme.tok("text_muted"))
            return
        if not assigned_teachers:
            lbl.configure(text="Atama bekleniyor", text_color=theme.tok("text_muted"))
        elif has_conflict:
            lbl.configure(text="Kat Nöbetçisi (Gözetmen)", text_color=theme.tok("warning_text"))
        elif len(assigned_teachers) == 1:
            lbl.configure(text="✓ 1 Öğretmen Boşta", text_color=theme.tok("success_text"))
        else:
            lbl.configure(text=f"✓ {len(assigned_teachers)} Öğretmen (Ortak)", text_color=theme.tok("accent"))

    def _apply_row_absent_visual(self, row_data: Dict[str, Any]):
        is_absent = True
        if row_data.get("is_absent_var") is not None:
            is_absent = bool(row_data["is_absent_var"].get())

        row_f = row_data.get("row_frame")
        btn_add = row_data.get("btn_add")
        if is_absent:
            if row_f is not None:
                row_f.configure(fg_color=theme.tok("surface_subtle"))
            for s in row_data["slots"]:
                s["cb"].configure(state="readonly")
                if s.get("btn_del") is not None:
                    s["btn_del"].configure(state="normal")
            if btn_add is not None:
                btn_add.configure(state="normal")
            self._update_row_status(row_data)
        else:
            if row_f is not None:
                row_f.configure(fg_color=theme.tok("canvas_bg"))
            for s in row_data["slots"]:
                s["cb"].configure(state="disabled")
                if s.get("btn_del") is not None:
                    s["btn_del"].configure(state="disabled")
            if btn_add is not None:
                btn_add.configure(state="disabled")
            row_data["status_lbl"].configure(text="✓ Öğretmen Derste", text_color=theme.tok("text_muted"))

    def _on_period_absent_toggled(self, row_data: Dict[str, Any]):
        if self.active_teacher_id and self.period_rows:
            self.teacher_absent_periods[self.active_teacher_id] = {
                r["period"] for r in self.period_rows
                if r.get("is_absent_var") is None or r["is_absent_var"].get()
            }
        self._apply_row_absent_visual(row_data)
        if self.active_teacher_id:
            self.assignments_cache[self.active_teacher_id] = self._collect_current_rows()
            btn_pill = self._pill_buttons.get(self.active_teacher_id)
            t_obj = self.teacher_map.get(self.active_teacher_id)
            if btn_pill and t_obj:
                btn_pill.configure(text=self._build_pill_text(t_obj))
        self._update_period_summary_badge()
        self._update_duty_banner()

    def _select_all_periods_for_active(self):
        if not self.active_teacher_id or not self.period_rows:
            return
        for rd in self.period_rows:
            if rd.get("is_absent_var") is not None:
                rd["is_absent_var"].set(True)
            self._apply_row_absent_visual(rd)
        self.teacher_absent_periods[self.active_teacher_id] = {r["period"] for r in self.period_rows}
        self.assignments_cache[self.active_teacher_id] = self._collect_current_rows()
        btn_pill = self._pill_buttons.get(self.active_teacher_id)
        t_obj = self.teacher_map.get(self.active_teacher_id)
        if btn_pill and t_obj:
            btn_pill.configure(text=self._build_pill_text(t_obj))
        self._update_period_summary_badge()
        self._update_duty_banner()

    def _clear_all_periods_for_active(self):
        if not self.active_teacher_id or not self.period_rows:
            return
        for rd in self.period_rows:
            if rd.get("is_absent_var") is not None:
                rd["is_absent_var"].set(False)
            self._apply_row_absent_visual(rd)
        self.teacher_absent_periods[self.active_teacher_id] = set()
        self.assignments_cache[self.active_teacher_id] = []
        btn_pill = self._pill_buttons.get(self.active_teacher_id)
        t_obj = self.teacher_map.get(self.active_teacher_id)
        if btn_pill and t_obj:
            btn_pill.configure(text=self._build_pill_text(t_obj))
        self._update_period_summary_badge()
        self._update_duty_banner()

    def _on_active_status_changed(self):
        if not self.active_teacher_id:
            return
        new_status = self.active_status_var.get().strip() or "Raporlu"
        self.teacher_absence_status[self.active_teacher_id] = new_status
        if self.period_rows:
            self.assignments_cache[self.active_teacher_id] = self._collect_current_rows()
        self._refresh_pills_and_view()

    # --- Otomatik Dağıtım Mekanizmaları ---
    def auto_match_all_teachers(self):
        """
        Tüm gelmeyen öğretmenlerin derslerini TEK BİR KÜRESEL OPTİMİZASYONLA dağıtır.
        Nöbetçiler doluysa okulun boş öğretmenlerini ve kat nöbetçisini devreye sokar.
        Hiçbir öğretmen aynı saatte iki derse çakışmaz, iş yükü eşit paylaştırılır.
        """
        if not self.absent_teachers:
            messagebox.showwarning("Uyarı", "Lütfen en az bir gelmeyen öğretmen ekleyin.")
            return

        self._save_current_rows_to_cache()

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        count_per_lesson = self.teachers_per_lesson_var.get()
        absent_ids = [t.id for t in self.absent_teachers]
        absent_periods_map = self._get_absent_periods_map()

        has_any_selected = any(
            (absent_periods_map.get(t.id) is None and len(self._get_teacher_busy_periods(t.id)) > 0)
            or bool(absent_periods_map.get(t.id))
            for t in self.absent_teachers
        )
        if not has_any_selected:
            messagebox.showwarning(
                "Uyarı",
                "Seçili öğretmenler için yok yazılan hiçbir ders saati bulunamadı. En az bir ders saatini işaretleyin.",
                parent=self
            )
            return

        self.current_week_start = self.sub_service._ensure_week_start(date_str)

        allow_branch_peers = self.allow_branch_peers_var.get()
        assign_tandem = self.assign_tandem_for_unassigned_var.get()

        results_by_teacher = self.sub_service.auto_assign_multi_substitutions(
            date_str=date_str,
            day_name=day_name,
            absent_teacher_ids=absent_ids,
            week_start=self.current_week_start,
            teachers_per_lesson=count_per_lesson,
            allow_branch_peers_ek_ders=allow_branch_peers,
            assign_tandem_for_unassigned=assign_tandem,
            absent_statuses=dict(self.teacher_absence_status),
            absent_periods_by_teacher=absent_periods_map
        )

        for tid, subs in results_by_teacher.items():
            self.assignments_cache[tid] = subs

        # Aktif tablodaki satırları yeniden doldur
        self._render_active_teacher_lessons()

        # Adalet raporunu hesapla ve bilgilendirme karnesini aç
        all_subs = self._get_all_in_memory_assignments(save_current=False)
        report = self.sub_service.get_fairness_report(
            date_str=date_str,
            day_name=day_name,
            assignments=all_subs,
            week_start=self.current_week_start,
            absent_teacher_ids=absent_ids,
            absent_periods_by_teacher=absent_periods_map
        )
        SubstitutionFairnessDialog(self, report=report)

    def auto_match_single_teacher(self):
        """
        Yalnızca seçili gelmeyen öğretmenin derslerini dağıtır.
        Diğer gelmeyen öğretmenlerin atamalarını hesaba katarak çakışmaları engeller.
        """
        teacher = self.teacher_map.get(self.active_teacher_id)
        if not teacher:
            messagebox.showwarning("Uyarı", "Lütfen bir öğretmen seçin.")
            return

        self._save_current_rows_to_cache()
        selected_periods = self._resolve_absent_periods(teacher.id)
        if not selected_periods:
            messagebox.showwarning(
                "Uyarı",
                f"'{to_title_case(teacher.name)}' için yok yazılan hiçbir ders saati işaretli değil.",
                parent=self
            )
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        count_per_lesson = self.teachers_per_lesson_var.get()
        allow_branch_peers = self.allow_branch_peers_var.get()
        assign_tandem = self.assign_tandem_for_unassigned_var.get()
        absent_periods_map = self._get_absent_periods_map()

        self.current_week_start = self.sub_service._ensure_week_start(date_str)

        # Diğer gelmeyenlerin atamalarını topla
        other_subs = []
        for tid, s_list in self.assignments_cache.items():
            if tid != teacher.id:
                other_subs.extend(s_list)

        auto_subs = self.sub_service.auto_assign_substitutions(
            date_str=date_str,
            day_name=day_name,
            absent_teacher_id=teacher.id,
            week_start=self.current_week_start,
            teachers_per_lesson=count_per_lesson,
            exclude_teacher_ids=[at.id for at in self.absent_teachers],
            active_substitutions=other_subs,
            allow_branch_peers_ek_ders=allow_branch_peers,
            assign_tandem_for_unassigned=assign_tandem,
            absent_status=self.teacher_absence_status.get(teacher.id, "Raporlu"),
            absent_periods=selected_periods,
            absent_periods_by_teacher=absent_periods_map
        )

        self.assignments_cache[teacher.id] = auto_subs
        self._render_active_teacher_lessons()

        all_subs = self._get_all_in_memory_assignments(save_current=False)
        report = self.sub_service.get_fairness_report(
            date_str=date_str,
            day_name=day_name,
            assignments=all_subs,
            week_start=self.current_week_start,
            absent_teacher_ids=[at.id for at in self.absent_teachers],
            absent_periods_by_teacher=absent_periods_map
        )
        SubstitutionFairnessDialog(self, report=report)

    def _collect_current_rows(self) -> List[SubstitutionAssignment]:
        teacher = self.teacher_map.get(self.active_teacher_id)
        if not teacher:
            return []

        date_str = self.date_var.get().strip()
        assignments = []

        for row in self.period_rows:
            if row.get("is_absent_var") is not None and not row["is_absent_var"].get():
                continue
            assigned_teachers = []
            for s in row["slots"]:
                sel = s["var"].get()
                chosen_t = row["opt_map"].get(sel)
                if chosen_t and chosen_t not in assigned_teachers:
                    assigned_teachers.append(chosen_t)

            if assigned_teachers:
                active_status = self.teacher_absence_status.get(teacher.id, "Raporlu")
                is_official_duty = is_official_duty_status(active_status)
                for t in assigned_teachers:
                    same_branch = is_same_branch(t.branch, teacher.branch)
                    is_ek = False if is_official_duty else same_branch
                    note = f"İkame Görevlendirme: {t.name}"
                    if is_ek:
                        note += " (⭐ Ek Ders Hak Eder - Branş Öğretmeni)"
                    elif is_official_duty and same_branch:
                        note += " (Görevli-İzinli Yerine - Ek Ders Yok)"
                    sub = SubstitutionAssignment(
                        date_str=date_str,
                        period=row["period"],
                        absent_teacher_id=teacher.id,
                        class_name=row["lesson"].class_name,
                        subject_code=row["lesson"].subject_code,
                        duty_teacher_id=t.id,
                        is_ek_ders=is_ek,
                        notes=note
                    )
                    assignments.append(sub)
            else:
                sub = SubstitutionAssignment(
                    date_str=date_str,
                    period=row["period"],
                    absent_teacher_id=teacher.id,
                    class_name=row["lesson"].class_name,
                    subject_code=row["lesson"].subject_code,
                    duty_teacher_id=None,
                    is_ek_ders=False,
                    notes="Atanmadı"
                )
                assignments.append(sub)

        return assignments

    # --- Kaydetme ve Çıktı İşlemleri ---
    def save_assignments(self):
        self._save_current_rows_to_cache()
        date_str = self.date_var.get().strip()

        for teacher in self.absent_teachers:
            total_busy = self._get_teacher_busy_periods(teacher.id)
            if total_busy and not self._resolve_absent_periods(teacher.id):
                messagebox.showwarning(
                    "Uyarı",
                    f"'{to_title_case(teacher.name)}' için yok yazılan hiçbir ders saati seçilmedi.\n"
                    f"Lütfen en az bir ders saati seçin veya öğretmeni listeden çıkarın.",
                    parent=self
                )
                return

        all_subs = self._get_all_in_memory_assignments()

        if not all_subs and not self._removed_absent_ids:
            messagebox.showwarning("Uyarı", "Kaydedilecek görevlendirme bulunamadı.")
            return

        # Bu tarihte kayıtlı olan tüm gelmeyen öğretmenlerimizin (ve listeden çıkarılanların) eski ikamelerini temizle
        saved_absent_ids = (
            set(self.assignments_cache.keys())
            | {t.id for t in self.absent_teachers}
            | set(self._removed_absent_ids)
        )
        existing = self.db.get_substitutions_for_date(date_str)
        for s in existing:
            if s.absent_teacher_id in saved_absent_ids:
                self.db.delete_substitution(s.id)

        for rem_id in self._removed_absent_ids:
            self.db.delete_attendance_for_teacher_date(rem_id, date_str)
        self._removed_absent_ids.clear()

        # Yeni görevlendirmeleri kaydet
        for s in all_subs:
            self.db.save_substitution(s)

        # Her bir gelmeyen öğretmen için devam takip kaydını ve fişini güncelle
        slips_dir = Path("exports/slips")
        slips_dir.mkdir(parents=True, exist_ok=True)

        for teacher in self.absent_teachers:
            t_subs = self.assignments_cache.get(teacher.id, [])
            status = self.teacher_absence_status.get(teacher.id, "Raporlu")

            busy_periods = sorted(list({s.period for s in t_subs}))
            total_busy = self._get_teacher_busy_periods(teacher.id)
            if busy_periods and total_busy and len(busy_periods) < len(total_busy):
                periods_str = f"{', '.join(map(str, busy_periods))} ({len(busy_periods)}/{len(total_busy)} Saat - Kısmi)"
                att_notes = f"Kısmi boş ders ikamesi işlendi ({len(busy_periods)}/{len(total_busy)} ders)."
            else:
                periods_str = ", ".join(map(str, busy_periods)) + f" ({len(busy_periods)} Saat)" if busy_periods else "Tüm Gün"
                att_notes = f"Çoklu boş ders ikamesi işlendi ({len(busy_periods)} ders)."
            seen_periods = set()
            unique_lesson_labels = []
            for s in sorted(t_subs, key=lambda x: x.period):
                if s.period not in seen_periods:
                    seen_periods.add(s.period)
                    unique_lesson_labels.append(f"{s.class_name} ({s.subject_code})")
            lessons_str = ", ".join(unique_lesson_labels)

            safe_name = teacher.name.replace(" ", "_")
            slip_file = slips_dir / f"Gorevlendirme_{date_str}_{safe_name}.html"
            slip_pdf = slips_dir / f"Gorevlendirme_{date_str}_{safe_name}.pdf"
            saved_slip_path = ""

            try:
                saved_html = self.sub_service.export_substitution_html(
                    output_path=str(slip_file),
                    date_str=date_str,
                    day_name=self.day_var.get(),
                    absent_teacher=teacher,
                    assignments=t_subs,
                    absent_status=status
                )
                saved_slip_path = str(Path(saved_html).resolve())
                try:
                    saved_pdf = self.sub_service.export_substitution_pdf(
                        output_path=str(slip_pdf),
                        date_str=date_str,
                        day_name=self.day_var.get(),
                        absent_teacher=teacher,
                        assignments=t_subs,
                        absent_status=status
                    )
                    saved_slip_path = str(Path(saved_pdf).resolve())
                except Exception:
                    pass
            except Exception as e:
                logger.warning(f"Fiş arşivleme hatası: {e}")

            self.db.delete_attendance_for_teacher_date(teacher.id, date_str)
            att_rec = AttendanceRecord(
                date_str=date_str,
                teacher_id=teacher.id,
                teacher_name=teacher.name,
                branch=teacher.branch,
                status=status,
                periods_missed=periods_str,
                lessons_missed=lessons_str,
                slip_path=saved_slip_path,
                notes=att_notes
            )
            self.db.save_attendance_record(att_rec)

        self._update_duty_banner()
        self._update_proposal_banner()

        unique_lesson_hours = len({(s.absent_teacher_id, s.period) for s in all_subs if s.absent_teacher_id})
        messagebox.showinfo(
            "Başarılı",
            f"Toplam {len(self.absent_teachers)} gelmeyen öğretmenin {unique_lesson_hours} ders saati "
            f"görevlendirmesi başarıyla veritabanına ve devam-takip çizelgesine kaydedildi!\n\n"
            f"Fişler 'exports/slips' klasörüne arşivlendi."
        )

        if self.on_data_changed:
            try:
                self.on_data_changed()
            except Exception as e:
                logger.warning(f"on_data_changed callback hatası: {e}")

        # Kayıt sonrası adalet karnesini göster
        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        absent_ids = [t.id for t in self.absent_teachers]
        report = self.sub_service.get_fairness_report(
            date_str=date_str,
            day_name=day_name,
            assignments=all_subs,
            week_start=self.current_week_start,
            absent_teacher_ids=absent_ids,
            absent_periods_by_teacher=self._get_absent_periods_map()
        )
        SubstitutionFairnessDialog(self, report=report)

    def show_fairness_report(self):
        """Mevcut ikame atamalarının adalet ve eşitlik analiz karnesini açar."""
        all_subs = self._get_all_in_memory_assignments(save_current=True)
        if not all_subs:
            messagebox.showwarning("Uyarı", "Analiz edilecek ikame görevlendirmesi bulunamadı.", parent=self)
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        absent_ids = [t.id for t in self.absent_teachers]
        report = self.sub_service.get_fairness_report(
            date_str=date_str,
            day_name=day_name,
            assignments=all_subs,
            week_start=self.current_week_start,
            absent_teacher_ids=absent_ids,
            absent_periods_by_teacher=self._get_absent_periods_map()
        )
        SubstitutionFairnessDialog(self, report=report)

    def export_daily_pdf(self):
        all_subs = self._get_all_in_memory_assignments(save_current=True)
        if not all_subs:
            messagebox.showwarning("Uyarı", "Çıktı alınacak görevlendirme bulunamadı.")
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        default_name = f"Gunluk_Toplu_Bos_Ders_{date_str}.pdf"
        out_path = filedialog.asksaveasfilename(
            title="Günlük Toplu Görevlendirme Çizelgesini PDF Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")]
        )
        if not out_path:
            return

        try:
            saved_path = self.sub_service.export_daily_substitutions_pdf(
                output_path=out_path,
                date_str=date_str,
                day_name=day_name,
                assignments=all_subs,
                absent_statuses=dict(self.teacher_absence_status)
            )
            messagebox.showinfo("Başarılı", f"Günlük toplu PDF belgesi oluşturuldu: {os.path.basename(saved_path)}", parent=self, toast=True)
            if os.name == "nt":
                os.startfile(saved_path)
        except Exception as e:
            logger.error(f"Toplu PDF hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", f"PDF belgesi oluşturulamadı:\n{e}")

    def export_daily_html(self):
        all_subs = self._get_all_in_memory_assignments(save_current=True)
        if not all_subs:
            messagebox.showwarning("Uyarı", "Çıktı alınacak görevlendirme bulunamadı.")
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        default_name = f"Gunluk_Toplu_Bos_Ders_{date_str}.html"
        out_path = filedialog.asksaveasfilename(
            title="Günlük Toplu Görevlendirme Çizelgesini HTML Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".html",
            filetypes=[("HTML Dosyası", "*.html")]
        )
        if not out_path:
            return

        try:
            saved_path = self.sub_service.export_daily_substitutions_html(
                output_path=out_path,
                date_str=date_str,
                day_name=day_name,
                assignments=all_subs,
                absent_statuses=dict(self.teacher_absence_status)
            )
            messagebox.showinfo("Başarılı", f"HTML belgesi oluşturuldu: {os.path.basename(saved_path)}", parent=self, toast=True)
            webbrowser.open(f"file://{os.path.abspath(saved_path)}")
        except Exception as e:
            logger.error(f"Toplu HTML hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", f"HTML belgesi oluşturulamadı:\n{e}")

    def export_pdf(self):
        teacher = self.teacher_map.get(self.active_teacher_id)
        if not teacher:
            messagebox.showwarning("Uyarı", "Lütfen bir öğretmen seçin.")
            return

        self._save_current_rows_to_cache()
        assignments = self.assignments_cache.get(teacher.id, [])
        if not assignments:
            messagebox.showwarning("Uyarı", "Çıktı alınacak ders bulunamadı.")
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        default_name = f"Bos_Ders_Gorevlendirme_{date_str}_{teacher.name.replace(' ', '_')}.pdf"
        out_path = filedialog.asksaveasfilename(
            title="Kişisel Görevlendirme Fişini PDF Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")]
        )
        if not out_path:
            return

        try:
            saved_path = self.sub_service.export_substitution_pdf(
                output_path=out_path,
                date_str=date_str,
                day_name=day_name,
                absent_teacher=teacher,
                assignments=assignments,
                absent_status=self.teacher_absence_status.get(teacher.id)
            )
            messagebox.showinfo("Başarılı", f"PDF belgesi oluşturuldu: {os.path.basename(saved_path)}", parent=self, toast=True)
            if os.name == "nt":
                os.startfile(saved_path)
        except Exception as e:
            logger.error(f"Kişisel PDF hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", f"PDF belgesi oluşturulamadı:\n{e}")

    def export_html(self):
        teacher = self.teacher_map.get(self.active_teacher_id)
        if not teacher:
            messagebox.showwarning("Uyarı", "Lütfen bir öğretmen seçin.")
            return

        self._save_current_rows_to_cache()
        assignments = self.assignments_cache.get(teacher.id, [])
        if not assignments:
            messagebox.showwarning("Uyarı", "Çıktı alınacak ders bulunamadı.")
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        default_name = f"Bos_Ders_Gorevlendirme_{date_str}_{teacher.name.replace(' ', '_')}.html"
        out_path = filedialog.asksaveasfilename(
            title="Kişisel Görevlendirme Fişini HTML Olarak Kaydet",
            initialfile=default_name,
            defaultextension=".html",
            filetypes=[("HTML Dosyası", "*.html")]
        )
        if not out_path:
            return

        try:
            saved_path = self.sub_service.export_substitution_html(
                output_path=out_path,
                date_str=date_str,
                day_name=day_name,
                absent_teacher=teacher,
                assignments=assignments,
                absent_status=self.teacher_absence_status.get(teacher.id)
            )
            messagebox.showinfo("Başarılı", f"HTML belgesi oluşturuldu: {os.path.basename(saved_path)}", parent=self, toast=True)
            webbrowser.open(f"file://{os.path.abspath(saved_path)}")
        except Exception as e:
            logger.error(f"Kişisel HTML hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", f"HTML belgesi oluşturulamadı:\n{e}")

    def preview_daily(self):
        """Günlük toplu görevlendirmeyi Evrensel Önizleme ve Yazdırma penceresinde açar."""
        from ui.preview_dialog import PrintPreviewDialog
        import tempfile

        all_subs = self._get_all_in_memory_assignments(save_current=True)
        if not all_subs:
            messagebox.showwarning("Uyarı", "Önizleme ve çıktı için görevlendirilmiş ders bulunamadı.", parent=self)
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        default_name = f"Gunluk_Toplu_Bos_Ders_{date_str}"

        tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp_pdf.close()
        tmp_html = tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8")
        tmp_html.close()

        try:
            absent_statuses = dict(self.teacher_absence_status)
            self.sub_service.export_daily_substitutions_pdf(
                output_path=tmp_pdf.name,
                date_str=date_str,
                day_name=day_name,
                assignments=all_subs,
                absent_statuses=absent_statuses
            )
            self.sub_service.export_daily_substitutions_html(
                output_path=tmp_html.name,
                date_str=date_str,
                day_name=day_name,
                assignments=all_subs,
                absent_statuses=absent_statuses
            )
            PrintPreviewDialog(
                parent=self,
                title=f"Günlük Toplu İkame Çizelgesi Önizleme ({date_str})",
                pdf_path=tmp_pdf.name,
                html_path=tmp_html.name,
                default_filename=default_name
            )
        except Exception as e:
            logger.error(f"Toplu önizleme hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", f"Baskı önizleme oluşturulamadı:\n{e}", parent=self)

    def preview_single(self):
        """Seçili öğretmenin kişisel görevlendirme fişini Evrensel Önizleme ve Yazdırma penceresinde açar."""
        from ui.preview_dialog import PrintPreviewDialog
        import tempfile

        teacher = self.teacher_map.get(self.active_teacher_id)
        if not teacher:
            messagebox.showwarning("Uyarı", "Lütfen bir öğretmen seçin.", parent=self)
            return

        self._save_current_rows_to_cache()
        assignments = self.assignments_cache.get(teacher.id, [])
        if not assignments:
            messagebox.showwarning("Uyarı", f"{teacher.name} için görevlendirme kaydı bulunamadı.", parent=self)
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        default_name = f"Bos_Ders_Gorevlendirme_{date_str}_{teacher.name.replace(' ', '_')}"

        tmp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp_pdf.close()
        tmp_html = tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8")
        tmp_html.close()

        try:
            active_status = self.teacher_absence_status.get(teacher.id)
            self.sub_service.export_substitution_pdf(
                output_path=tmp_pdf.name,
                date_str=date_str,
                day_name=day_name,
                absent_teacher=teacher,
                assignments=assignments,
                absent_status=active_status
            )
            self.sub_service.export_substitution_html(
                output_path=tmp_html.name,
                date_str=date_str,
                day_name=day_name,
                absent_teacher=teacher,
                assignments=assignments,
                absent_status=active_status
            )
            PrintPreviewDialog(
                parent=self,
                title=f"Kişisel Görevlendirme Fişi Önizleme - {teacher.name}",
                pdf_path=tmp_pdf.name,
                html_path=tmp_html.name,
                default_filename=default_name
            )
        except Exception as e:
            logger.error(f"Kişisel fiş önizleme hatası: {e}", exc_info=True)
            messagebox.showerror("Hata", f"Baskı önizleme oluşturulamadı:\n{e}", parent=self)

    def open_whatsapp_dialog(self):
        """Atanan ikame ve boş ders görevlerini WhatsApp Bildirim Merkezinde açar."""
        all_subs = self._get_all_in_memory_assignments(save_current=True)
        if not all_subs:
            messagebox.showwarning("Uyarı", "WhatsApp bildirimi göndermek için görevlendirilmiş ders bulunamadı.", parent=self)
            return

        date_str = self.date_var.get().strip()
        day_name = self.day_var.get()
        school_info = self.db.get_school_info()
        school_name = school_info.name if school_info else "Okul"

        tasks = []
        for s in all_subs:
            if s.duty_teacher_id:
                duty_t = self.teacher_map.get(s.duty_teacher_id)
                abs_t = self.teacher_map.get(s.absent_teacher_id)
                is_ek, _ = is_substitution_ek_ders_eligible(
                    s.is_ek_ders,
                    duty_t.branch if duty_t else "",
                    abs_t.branch if abs_t else "",
                    self.teacher_absence_status.get(s.absent_teacher_id)
                )
                tasks.append({
                    "period": s.period,
                    "class": s.class_name,
                    "subject": s.subject_code,
                    "duty_teacher": duty_t.name if duty_t else "Öğretmen",
                    "absent_teacher": abs_t.name if abs_t else "",
                    "is_ek_ders": is_ek,
                    "phone": getattr(duty_t, "phone", "") if duty_t else ""
                })

        WhatsAppNotifyDialog(self, school_name, date_str, day_name, tasks)


class SubstitutionFairnessDialog(ctk.CTkToplevel):
    """
    Boş Ders Doldurma (İkame) Görevlendirmeleri Sonucu Adalet ve Dağıtım Analizi Penceresi.
    Gini katsayısı, tandem (eşli) görevler, boşta kalan nöbetçiler ve adalet puanı sunar.
    """
    def __init__(self, parent: Any, report: SubstitutionFairnessReport):
        super().__init__(parent)
        self.report = report
        self.title("⚖️ Boş Ders Doldurma (İkame) Adalet ve Dağıtım Analizi")
        self.transient(parent)
        self.after(100, lambda: self.focus_force())

        self._build_ui()
        fit_window_to_screen(self, 860, 640, min_w=680, min_h=460, parent=parent)

    def _build_ui(self):
        content = ctk.CTkFrame(self, fg_color="#F8FAFC", corner_radius=0)
        content.pack(fill="both", expand=True, padx=16, pady=16)

        # 1. Başlık Alanı
        title_box = ctk.CTkFrame(content, fg_color="transparent")
        title_box.pack(fill="x", pady=(0, 10))

        lbl_title = ctk.CTkLabel(
            title_box,
            text="⚖️ Boş Ders Doldurma (İkame) Adalet ve Dağıtım Karnesi",
            font=(FONT_FAMILY, 15, "bold"),
            text_color="#0F172A"
        )
        lbl_title.pack(anchor="w")

        lbl_desc = ctk.CTkLabel(
            title_box,
            text="Günün boş ders görevlendirmelerinin mevzuat uyumu, nöbetçi yük dengesi ve eşitlik karnesi.",
            font=(FONT_FAMILY, 10),
            text_color="#64748B"
        )
        lbl_desc.pack(anchor="w", pady=(2, 0))

        # 2. Büyük Skor Kartı
        score = self.report.fairness_score
        gini = self.report.gini_index
        score_card = ctk.CTkFrame(
            content,
            fg_color="#FFFFFF",
            corner_radius=10,
            border_width=1,
            border_color=COLOR_BORDER
        )
        score_card.pack(fill="x", pady=(0, 10), ipady=6)

        score_inner = ctk.CTkFrame(score_card, fg_color="transparent")
        score_inner.pack(fill="x", padx=16, pady=8)

        score_color = "#059669" if score >= 90 else ("#2563EB" if score >= 80 else "#D97706")
        lbl_score = ctk.CTkLabel(
            score_inner,
            text=f"%{score:.1f}",
            font=(FONT_FAMILY, 30, "bold"),
            text_color=score_color
        )
        lbl_score.pack(side="left", padx=(0, 14))

        sub_info = ctk.CTkFrame(score_inner, fg_color="transparent")
        sub_info.pack(side="left", fill="y")

        level_text = self.report.details.get("fairness_level", "Dengeli Dağılım")
        lbl_level = ctk.CTkLabel(
            sub_info,
            text=level_text,
            font=(FONT_FAMILY, 13, "bold"),
            text_color="#0F172A"
        )
        lbl_level.pack(anchor="w")

        lbl_gini = ctk.CTkLabel(
            sub_info,
            text=f"Gini Eşitlik Endeksi: {gini:.4f}  (0.00 = Kusursuz Eşit Dağılım / Dünya Standardı)",
            font=(FONT_FAMILY, 9),
            text_color="#64748B"
        )
        lbl_gini.pack(anchor="w", pady=(2, 0))

        lbl_badge = ctk.CTkLabel(
            score_inner,
            text="🏆" if score >= 90 else "⚖️",
            font=(FONT_FAMILY, 28)
        )
        lbl_badge.pack(side="right", padx=10)

        # 3. 4'lü Metrik Kutuları
        metrics_frame = ctk.CTkFrame(content, fg_color="transparent")
        metrics_frame.pack(fill="x", pady=(0, 10))
        for i in range(4):
            metrics_frame.columnconfigure(i, weight=1, uniform="sub_metric")

        cards_data = [
            ("Toplam Boş Ders", f"{self.report.total_lessons_needed} Ders", "#0F172A"),
            ("Doldurulan Slot", f"{self.report.total_assigned_slots} Slot ({len(self.report.tandem_assignments)} Eşli)", "#2563EB"),
            ("Boşta Kalan Nöbetçi", f"{len(self.report.idle_teachers_today)} Öğretmen", "#D97706" if self.report.idle_teachers_today else "#059669"),
            ("İkame Yük Yayılımı", f"{self.report.min_hours} – {self.report.max_hours} Saat / Kişi", "#64748B")
        ]

        for idx, (title, val, val_col) in enumerate(cards_data):
            c_box = ctk.CTkFrame(
                metrics_frame,
                fg_color="#FFFFFF",
                corner_radius=8,
                border_width=1,
                border_color=COLOR_BORDER
            )
            c_box.grid(row=0, column=idx, padx=4, sticky="nsew")

            lbl_t = ctk.CTkLabel(c_box, text=title, font=(FONT_FAMILY, 8), text_color="#64748B")
            lbl_t.pack(anchor="w", padx=10, pady=(6, 0))

            lbl_v = ctk.CTkLabel(c_box, text=val, font=(FONT_FAMILY, 11, "bold"), text_color=val_col)
            lbl_v.pack(anchor="w", padx=10, pady=(0, 6))

        # 5. Alt Buton Çubuğu (Önce pack edilir)
        btn_bar = ctk.CTkFrame(content, fg_color="transparent")
        btn_bar.pack(fill="x", side="bottom", pady=(10, 0))

        self.lbl_copy_status = ctk.CTkLabel(btn_bar, text="", font=(FONT_FAMILY, 9), text_color=COLOR_SUCCESS)
        self.lbl_copy_status.pack(side="left")

        btn_close = ctk.CTkButton(
            btn_bar,
            text="✔ Tamamla ve Kapat",
            font=(FONT_FAMILY, 10, "bold"),
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            corner_radius=6,
            height=32,
            command=self.destroy
        )
        btn_close.pack(side="right", padx=(8, 0))

        btn_copy = ctk.CTkButton(
            btn_bar,
            text="📋 Raporu Panoya Kopyala",
            font=(FONT_FAMILY, 10),
            fg_color="#F1F5F9",
            hover_color="#E2E8F0",
            text_color="#0F172A",
            corner_radius=6,
            height=32,
            command=self._copy_to_clipboard
        )
        btn_copy.pack(side="right")

        # 4. Detaylı Metin Rapor Kutusu
        report_frame = ctk.CTkFrame(content, fg_color="#FFFFFF", corner_radius=8, border_width=1, border_color=COLOR_BORDER)
        report_frame.pack(fill="both", expand=True)

        txt_box = tk.Text(
            report_frame,
            wrap="word",
            height=10,
            font=(FONT_FAMILY, 9),
            padx=12,
            pady=10,
            bg="#FFFFFF",
            fg="#0F172A",
            relief="flat",
            highlightthickness=0
        )
        sb_txt = ttk.Scrollbar(report_frame, orient="vertical", command=txt_box.yview)
        txt_box.configure(yscrollcommand=sb_txt.set)
        txt_box.pack(side="left", fill="both", expand=True)
        sb_txt.pack(side="right", fill="y")

        self.generated_text_report = self._generate_report_text()
        txt_box.insert(tk.END, self.generated_text_report)
        txt_box.configure(state="disabled")

    def _generate_report_text(self) -> str:
        lines = []
        lines.append("═════════════════════════════════════════════════════════════════════════")
        lines.append("       🏆 BOŞ DERS DOLDURMA (İKAME) GÖREVLENDİRME ADALET VE DAĞITIM RAPORU")
        lines.append("═════════════════════════════════════════════════════════════════════════\n")
        lines.append(f"Adalet Skoru        : %{self.report.fairness_score:.1f} ({self.report.details.get('fairness_level', 'Dengeli')})")
        lines.append(f"Gini Eşitlik Endeksi: {self.report.gini_index:.4f} (0.00 = Kusursuz Eşit Dağılım)")
        lines.append(f"Ortalama İkame Yükü : {self.report.average_hours} saat / nöbetçi")
        lines.append(f"İkame Yük Yayılımı  : En az {self.report.min_hours} saat, En çok {self.report.max_hours} saat (Fark: {self.report.max_hours - self.report.min_hours})\n")

        lines.append("🔍 MEVZUAT VE DAĞITIM İLKELERİ UYUMU:")
        lines.append("  ✓ NÖBETÇİ ÖNCELİĞİ: O gün nöbetçi olan öğretmenlerin boş dersleri öncelikle kullanıldı.")
        lines.append("  ✓ EK DERS KORUMASI: Nöbetçi harici öğretmenlerden yalnızca gelmeyenle aynı branşta olanlara ek ders kapsamında öneri yapıldı.")
        lines.append("  ✓ ÇAKIŞMA ENGELİ: Hiçbir öğretmen aynı ders saatinde iki ayrı sınıfa görevlendirilmedi.")
        lines.append("  ✓ DİNLENME KORUMASI: O gün okulda olmayan veya dersi bitmiş öğretmenlere görev yazılmadı.\n")

        if self.report.tandem_assignments:
            lines.append("👥 EŞLİ / ORTAK İKAME GÖREVLENDİRMELERİ (TANDEM):")
            lines.append(f"O gün tek başına görev almamış olan öğretmenler, boş ders saatlerinde başkasının yanına destek gözetmen olarak eklendi:")
            lines.append("─────────────────────────────────────────────────────────────────────────")
            for t in self.report.tandem_assignments:
                t_names = " + ".join(t["assigned_teachers"])
                lines.append(f" • {t['period']}. Ders | {t['class_name']} ({t['subject_code']})")
                lines.append(f"   👥 Ortak Görevliler: {t_names}")
                if t.get('notes'):
                    lines.append(f"   ℹ️ Not: {t['notes']}")
            lines.append("─────────────────────────────────────────────────────────────────────────\n")
        else:
            lines.append("👥 EŞLİ İKAME DURUMU: Eşli ikame uygulanmadı; standart tekli ikame dağıtımı yapıldı.\n")

        if self.report.idle_teachers_today:
            lines.append("⚪ GÖREV ALMAYAN (BOŞTA KALAN) NÖBETÇİLER VE TEKLİFLER:")
            for idle in self.report.idle_teachers_today:
                lines.append(f" • {idle['teacher_name']} ({idle['branch']} - {idle['location']})")
                lines.append(f"   Boş Ders Saatleri: {idle['free_periods_str']}. saatler (0 saat ikame aldı)")
            if self.report.proposals:
                lines.append("\n 💡 Sistem Tarafından Üretilen Eşli Görevlendirme Teklifleri:")
                for p in self.report.proposals:
                    lines.append(f"   ➡️ {p['period']}. Saat {p['class_name']}: {p['co_teacher_name']} ({p['co_teacher_branch']}), {p['primary_teacher_name']} yanına atanabilir.")
            lines.append("─────────────────────────────────────────────────────────────────────────\n")

        lines.append("📊 ÖĞRETMEN BAZLI İKAME DERS SAATİ DAĞILIMI:")
        sorted_counts = sorted(self.report.teacher_counts.items(), key=lambda x: (x[1], self.report.teacher_names.get(x[0], "")), reverse=True)
        for t_id, cnt in sorted_counts:
            t_name = self.report.teacher_names.get(t_id, t_id)
            badge = "👥 Eşli/Dolu" if cnt > 1 else ("✔ 1 Ders" if cnt == 1 else "⚪ 0 Ders (Boşta)")
            lines.append(f" • {t_name:<30}: {cnt} saat  [{badge}]")

        lines.append("\nSonuç: Boş ders ikame dağıtımı, öğretmenler arası adil iş yükü dengesi ve okul güvenliğini gözetecek şekilde tamamlanmıştır.")
        return "\n".join(lines)

    def _copy_to_clipboard(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.generated_text_report)
            self.update()
            self.lbl_copy_status.configure(text="✔ Rapor panoya kopyalandı!")
            self.after(3000, lambda: self.lbl_copy_status.configure(text=""))
        except Exception as e:
            logger.error(f"Pano kopyalama hatası: {e}")


class SubstitutionDialog(ctk.CTkToplevel):
    """Geriye dönük uyumluluk ve modal kullanım için Toplevel sarmalayıcı pencere."""
    _instance: Optional['SubstitutionDialog'] = None

    def __new__(cls, parent: Any, db: Database, current_week_start: str, on_data_changed: Optional[Callable[[], None]] = None):
        if cls._instance is not None:
            try:
                if cls._instance.winfo_exists():
                    cls._instance.deiconify()
                    cls._instance.lift()
                    cls._instance.focus_force()
                    return cls._instance
            except Exception:
                cls._instance = None
        instance = super().__new__(cls)
        cls._instance = instance
        return instance

    def __init__(self, parent: Any, db: Database, current_week_start: str, on_data_changed: Optional[Callable[[], None]] = None):
        if getattr(self, '_initialized', False):
            self.deiconify()
            self.lift()
            self.focus_force()
            return
        self._initialized = True

        super().__init__(parent)
        self.title("Boş Ders Doldurma ve Nöbetçi Öğretmen İkame Asistanı (Çoklu Öğretmen Destekli)")
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = min(1200, max(950, int(screen_w * 0.90)))
        win_h = min(740, max(540, int(screen_h * 0.82)))
        pos_x = max(10, (screen_w - win_w) // 2)
        pos_y = max(10, (screen_h - win_h) // 2 - 25)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(880, 520)
        self.configure(fg_color=COLOR_BG)

        self.after(100, self.lift)
        self.after(150, self.focus_force)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        self.view = SubstitutionView(
            self,
            db=db,
            current_week_start=current_week_start,
            on_data_changed=on_data_changed,
            on_finish=self.destroy
        )
        self.view.pack(fill="both", expand=True)

    def destroy(self):
        SubstitutionDialog._instance = None
        super().destroy()

    def __getattr__(self, name):
        if "view" in self.__dict__ and hasattr(self.view, name):
            return getattr(self.view, name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")




