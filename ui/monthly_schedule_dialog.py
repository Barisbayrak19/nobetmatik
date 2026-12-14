"""
Aylık Rotasyonlu Nöbet Çizelgesi ve Kitapçık Oluşturma Ekranı
Seçilen ay için haftalık nöbet yeri rotasyonunu otomatik uygular,
tüm haftaları tek sayfada (4-5 hafta alt alta) veya çok sayfalı resmi kitapçık (PDF/Excel) olarak üretir.
Sabit nöbetçilerin (kilitli) yerlerini kesinlikle korur.
"""
import os
import datetime
import subprocess
from pathlib import Path
from typing import Optional, Callable, List, Dict, Any, Tuple

import tkinter as tk
from tkinter import filedialog
from ui import dialogs as messagebox
import customtkinter as ctk

from core.database import Database
from logic.duty_service import DutyService
from logic.export_service import ExportService, get_month_weeks, TURKISH_MONTH_NAMES
from core.config import EXPORTS_DIR
from core.logger import logger
from ui.theme import (
    COLOR_BG, COLOR_CARD, COLOR_PRIMARY, COLOR_PRIMARY_HOVER,
    COLOR_SUCCESS, COLOR_BORDER, COLOR_BORDER_STRONG,
    COLOR_TEXT_MAIN, COLOR_TEXT_MUTED, FONT_FAMILY, fit_window_to_screen
)


class MonthlyScheduleDialog(ctk.CTkToplevel):
    """
    Aylık Rotasyon ve Çizelge Yönetim Dialogu
    """
    def __init__(
        self,
        parent: tk.Widget,
        db: Database,
        duty_service: DutyService,
        current_week_str: Optional[str] = None,
        on_applied: Optional[Callable[[], None]] = None
    ):
        super().__init__(parent)
        self.db = db
        self.duty_service = duty_service
        self.export_service = ExportService(db)
        self.current_week_str = current_week_str
        self.on_applied = on_applied

        self.title("Aylık Rotasyonlu Nöbet Çizelgesi & Kitapçık")
        self.resizable(True, True)
        self.configure(fg_color="#F8FAFC")

        self.transient(parent.winfo_toplevel())
        self.grab_set()

        # Varsayılan Yıl ve Ay
        today = datetime.date.today()
        if current_week_str:
            try:
                dt = datetime.date.fromisoformat(current_week_str)
                self.selected_year = dt.year
                self.selected_month = dt.month
            except Exception:
                self.selected_year = today.year
                self.selected_month = today.month
        else:
            self.selected_year = today.year
            self.selected_month = today.month

        self.weeks_map: Dict[str, str] = {}  # "1. Hafta (02.11 - 06.11)" -> "2026-11-02"

        self._build_ui()
        self._refresh_weeks_list()
        fit_window_to_screen(self, 700, 680, min_w=560, min_h=460, parent=parent)

    def _center_window(self, parent: tk.Widget):
        fit_window_to_screen(self, 700, 680, min_w=560, min_h=460, parent=parent)

    def _build_ui(self):
        # Sabit Alt Kapat Çubuğu (Her çözünürlükte görünür kalması için önce pack edilir)
        bottom_bar = ctk.CTkFrame(
            self,
            fg_color="#FFFFFF",
            height=50,
            corner_radius=0,
            border_width=1,
            border_color="#E2E8F0"
        )
        bottom_bar.pack(fill="x", side="bottom")
        bottom_bar.pack_propagate(False)

        btn_close = ctk.CTkButton(
            bottom_bar,
            text="Kapat",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color="#334155",
            height=34,
            width=100,
            corner_radius=8,
            command=self.destroy
        )
        btn_close.pack(side="right", padx=16, pady=8)

        # Kaydırılabilir Ana Gövde
        main_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=14, pady=(12, 8))

        # 1. Başlık Banner
        header = ctk.CTkFrame(main_frame, fg_color="#FFFFFF", corner_radius=10, border_width=1, border_color="#E2E8F0")
        header.pack(fill="x", pady=(0, 10))

        h_inner = ctk.CTkFrame(header, fg_color="transparent")
        h_inner.pack(fill="x", padx=16, pady=12)

        lbl_icon = ctk.CTkLabel(h_inner, text="📅", font=ctk.CTkFont(size=28))
        lbl_icon.pack(side="left", padx=(0, 12))

        h_text = ctk.CTkFrame(h_inner, fg_color="transparent")
        h_text.pack(side="left", fill="x", expand=True)

        lbl_title = ctk.CTkLabel(
            h_text,
            text="AYLIK ROTASYONLU NÖBET ÇİZELGESİ",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color="#0F172A",
            anchor="w"
        )
        lbl_title.pack(anchor="w")

        lbl_sub = ctk.CTkLabel(
            h_text,
            text="Nöbet yerlerini haftalık otomatik kaydırın; sabit nöbetçilerin yerlerini koruyarak tüm ayı tek tıkla planlayın.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color="#64748B",
            anchor="w",
            wraplength=520,
            justify="left"
        )
        lbl_sub.pack(anchor="w", pady=(2, 0))

        # 2. Ay & Yıl Seçim Kapsülü
        selector_card = ctk.CTkFrame(main_frame, fg_color="#FFFFFF", corner_radius=10, border_width=1, border_color="#E2E8F0")
        selector_card.pack(fill="x", pady=(0, 10))

        s_inner = ctk.CTkFrame(selector_card, fg_color="transparent")
        s_inner.pack(fill="x", padx=16, pady=10)

        lbl_sel_label = ctk.CTkLabel(
            s_inner,
            text="Çalışma Dönemi:",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color="#334155"
        )
        lbl_sel_label.pack(side="left", padx=(0, 10))

        # Ay Seçici
        month_names_list = [TURKISH_MONTH_NAMES[m] for m in range(1, 13)]
        self.var_month = ctk.StringVar(value=TURKISH_MONTH_NAMES[self.selected_month])
        self.opt_month = ctk.CTkOptionMenu(
            s_inner,
            variable=self.var_month,
            values=month_names_list,
            width=130,
            height=32,
            fg_color="#F1F5F9",
            button_color="#CBD5E1",
            text_color="#0F172A",
            dropdown_text_color="#0F172A",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=self._on_period_changed
        )
        self.opt_month.pack(side="left", padx=(0, 8))

        # Yıl Seçici
        years_list = [str(y) for y in range(self.selected_year - 2, self.selected_year + 3)]
        self.var_year = ctk.StringVar(value=str(self.selected_year))
        self.opt_year = ctk.CTkOptionMenu(
            s_inner,
            variable=self.var_year,
            values=years_list,
            width=90,
            height=32,
            fg_color="#F1F5F9",
            button_color="#CBD5E1",
            text_color="#0F172A",
            dropdown_text_color="#0F172A",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=self._on_period_changed
        )
        self.opt_year.pack(side="left", padx=(0, 12))

        # 3. Ayın Haftaları & Durum Kartı
        self.weeks_card = ctk.CTkFrame(main_frame, fg_color="#FFFFFF", corner_radius=10, border_width=1, border_color="#E2E8F0")
        self.weeks_card.pack(fill="x", pady=(0, 10))

        w_header = ctk.CTkFrame(self.weeks_card, fg_color="transparent")
        w_header.pack(fill="x", padx=16, pady=(10, 4))

        lbl_w_title = ctk.CTkLabel(
            w_header,
            text="Haftalık Durum İncelemesi",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color="#0F172A"
        )
        lbl_w_title.pack(side="left")

        self.weeks_container = ctk.CTkFrame(self.weeks_card, fg_color="transparent")
        self.weeks_container.pack(fill="x", padx=16, pady=(0, 10))

        # 4. Otomatik Rotasyon İşlemi Kartı
        rot_card = ctk.CTkFrame(main_frame, fg_color="#EFF6FF", corner_radius=10, border_width=1, border_color="#BFDBFE")
        rot_card.pack(fill="x", pady=(0, 10))

        r_inner = ctk.CTkFrame(rot_card, fg_color="transparent")
        r_inner.pack(fill="x", padx=16, pady=12)

        lbl_rot_title = ctk.CTkLabel(
            r_inner,
            text="⚡ Otomatik Nöbet Yeri Rotasyonu",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color="#1E40AF"
        )
        lbl_rot_title.pack(anchor="w")

        lbl_rot_desc = ctk.CTkLabel(
            r_inner,
            text="Öğretmenlerin nöbet günleri korunur; nöbet yerleri sırayla 1 adım kayar (Zemin ➔ 1. Kat ➔ 2. Kat ...). Sabit nöbetçilerin yeri asla değişmez.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color="#1E3A8A",
            wraplength=580,
            justify="left"
        )
        lbl_rot_desc.pack(anchor="w", pady=(3, 8))

        # Baz Hafta Seçim Satırı
        base_week_row = ctk.CTkFrame(r_inner, fg_color="transparent")
        base_week_row.pack(fill="x", pady=(0, 8))

        lbl_bw = ctk.CTkLabel(
            base_week_row,
            text="Rotasyon İçin Baz Alınacak Hafta:",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color="#1E40AF"
        )
        lbl_bw.pack(side="left", padx=(0, 8))

        self.var_base_week = ctk.StringVar(value="")
        self.opt_base_week = ctk.CTkOptionMenu(
            base_week_row,
            variable=self.var_base_week,
            values=["Yükleniyor..."],
            width=220,
            height=30,
            fg_color="#DBEAFE",
            button_color="#93C5FD",
            text_color="#1E40AF",
            dropdown_text_color="#0F172A",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            command=self._on_base_week_changed
        )
        self.opt_base_week.pack(side="left")

        # Sabit Nöbet Rozeti / Bilgilendirme
        self.fixed_badge_frame = ctk.CTkFrame(r_inner, fg_color="#FEF3C7", corner_radius=6, border_width=1, border_color="#FCD34D")
        self.fixed_badge_frame.pack(fill="x", pady=(0, 8))

        self.lbl_fixed_info = ctk.CTkLabel(
            self.fixed_badge_frame,
            text="🔒 Sabit Nöbet Kontrolü Yapılıyor...",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            text_color="#92400E",
            anchor="w",
            justify="left",
            wraplength=560
        )
        self.lbl_fixed_info.pack(padx=10, pady=6, anchor="w")

        # Seçenekler (Checkboxes)
        opt_box = ctk.CTkFrame(r_inner, fg_color="transparent")
        opt_box.pack(fill="x", pady=(0, 10))

        self.var_preserve_fixed = ctk.BooleanVar(value=True)
        self.chk_preserve = ctk.CTkCheckBox(
            opt_box,
            text="Sabit (kilitli) nöbetçilerin yerini kesinlikle koru",
            variable=self.var_preserve_fixed,
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color="#1E3A8A",
            fg_color="#1D4ED8",
            border_color="#93C5FD",
            corner_radius=4,
            height=20
        )
        self.chk_preserve.pack(side="left", padx=(0, 16))

        self.var_overwrite = ctk.BooleanVar(value=True)
        self.chk_overwrite = ctk.CTkCheckBox(
            opt_box,
            text="Sonraki haftaların üzerine yaz",
            variable=self.var_overwrite,
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color="#1E3A8A",
            fg_color="#1D4ED8",
            border_color="#93C5FD",
            corner_radius=4,
            height=20
        )
        self.chk_overwrite.pack(side="left")

        # Rotasyon Butonu
        self.btn_run_rotation = ctk.CTkButton(
            r_inner,
            text="⚡ Seçilen Haftadan İtibaren Sonraki Haftaları Rotasyonla Doldur",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            fg_color="#1D4ED8",
            hover_color="#1E40AF",
            text_color="#FFFFFF",
            height=36,
            corner_radius=8,
            command=self._do_populate_rotation
        )
        self.btn_run_rotation.pack(fill="x")

        # 5. Dışa Aktarma Seçenekleri
        exp_card = ctk.CTkFrame(main_frame, fg_color="#FFFFFF", corner_radius=10, border_width=1, border_color="#E2E8F0")
        exp_card.pack(fill="x", pady=(0, 10))

        e_inner = ctk.CTkFrame(exp_card, fg_color="transparent")
        e_inner.pack(fill="x", padx=16, pady=12)

        lbl_exp_title = ctk.CTkLabel(
            e_inner,
            text="📤 Dışa Aktarma & Yazdırma",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color="#0F172A"
        )
        lbl_exp_title.pack(anchor="w", pady=(0, 8))

        # Onay Tarihi (Müdür İmza Üstü)
        date_box = ctk.CTkFrame(e_inner, fg_color="#F8FAFC", corner_radius=8, border_width=1, border_color="#E2E8F0")
        date_box.pack(fill="x", pady=(0, 10))
        date_row = ctk.CTkFrame(date_box, fg_color="transparent")
        date_row.pack(fill="x", padx=10, pady=8)

        lbl_date = ctk.CTkLabel(
            date_row,
            text="📅 Onay Tarihi (Müdür İmza Üstü):",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color="#1E293B"
        )
        lbl_date.pack(side="left")

        self.entry_approval_date = ctk.CTkEntry(
            date_row,
            width=110,
            height=30,
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            border_color="#CBD5E1",
            fg_color="#FFFFFF",
            text_color="#0F172A"
        )
        self.entry_approval_date.pack(side="right")

        btn_grid = ctk.CTkFrame(e_inner, fg_color="transparent")
        btn_grid.pack(fill="x")
        btn_grid.columnconfigure(0, weight=1)
        btn_grid.columnconfigure(1, weight=1)

        btn_compact = ctk.CTkButton(
            btn_grid,
            text="📄 Tek Sayfa Kompakt (4-5 Hafta Alt Alta PDF)",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            fg_color="#1D4ED8",
            hover_color="#1E40AF",
            text_color="#FFFFFF",
            border_width=0,
            height=36,
            corner_radius=8,
            command=self._export_compact_pdf
        )
        btn_compact.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=2)

        btn_booklet = ctk.CTkButton(
            btn_grid,
            text="📑 Aylık Kitapçık (Çok Sayfalı PDF)",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            fg_color="#F8FAFC",
            hover_color="#E2E8F0",
            text_color="#0F172A",
            border_width=1,
            border_color="#CBD5E1",
            height=36,
            corner_radius=8,
            command=self._export_booklet_pdf
        )
        btn_booklet.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=2)

        btn_excel = ctk.CTkButton(
            btn_grid,
            text="📊 Aylık Nöbet Tablosu (Excel .xlsx)",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            fg_color="#F8FAFC",
            hover_color="#E2E8F0",
            text_color="#0F172A",
            border_width=1,
            border_color="#CBD5E1",
            height=36,
            corner_radius=8,
            command=self._export_excel
        )
        btn_excel.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 2))

    def _on_period_changed(self, _val=None):
        month_name = self.var_month.get()
        for m_num, m_name in TURKISH_MONTH_NAMES.items():
            if m_name == month_name:
                self.selected_month = m_num
                break
        try:
            self.selected_year = int(self.var_year.get())
        except Exception:
            pass

        self._refresh_weeks_list()

    def _get_selected_base_week(self) -> Optional[str]:
        selected_label = self.var_base_week.get()
        return self.weeks_map.get(selected_label)

    def _on_base_week_changed(self, selected_label: Optional[str] = None):
        label = selected_label or self.var_base_week.get()
        w_str = self.weeks_map.get(label)
        if w_str and hasattr(self, "entry_approval_date"):
            try:
                dt = datetime.date.fromisoformat(w_str)
                self.entry_approval_date.delete(0, "end")
                self.entry_approval_date.insert(0, dt.strftime("%d.%m.%Y"))
            except Exception:
                pass

    def _refresh_weeks_list(self, preserve_base_week: Optional[str] = None, update_approval_date: bool = True):
        for w in self.weeks_container.winfo_children():
            w.destroy()

        weeks = get_month_weeks(self.selected_year, self.selected_month)
        if not weeks:
            lbl_empty = ctk.CTkLabel(
                self.weeks_container,
                text="Bu ay için okul iş günü haftası bulunamadı.",
                font=ctk.CTkFont(family=FONT_FAMILY, size=12),
                text_color="#94A3B8"
            )
            lbl_empty.pack(anchor="w", pady=4)
            self.opt_base_week.configure(values=["Hafta Yok"])
            self.var_base_week.set("Hafta Yok")
            return

        self.weeks_map.clear()
        base_options: List[str] = []
        default_base_opt = ""

        for idx, w_date in enumerate(weeks, 1):
            w_str = w_date.isoformat()
            end_date = w_date + datetime.timedelta(days=4)
            date_range = f"{w_date.strftime('%d.%m')} - {end_date.strftime('%d.%m.%Y')}"
            opt_label = f"{idx}. Hafta ({date_range})"
            self.weeks_map[opt_label] = w_str
            base_options.append(opt_label)

            assignments = [a for a in self.db.get_assignments_for_week(w_str) if a.teacher_id]
            duty_count = len(assignments)

            if duty_count > 0 and not default_base_opt:
                default_base_opt = opt_label

            if self.current_week_str and self.current_week_str == w_str:
                default_base_opt = opt_label

            row = ctk.CTkFrame(self.weeks_container, fg_color="#F8FAFC", corner_radius=6)
            row.pack(fill="x", pady=2)

            lbl_w_info = ctk.CTkLabel(
                row,
                text=opt_label,
                font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
                text_color="#1E293B"
            )
            lbl_w_info.pack(side="left", padx=10, pady=6)

            if duty_count > 0:
                badge_fg = "#DCFCE7"
                badge_tc = "#15803D"
                badge_text = f"✓ {duty_count} Nöbet Dağıtıldı"
            else:
                badge_fg = "#F1F5F9"
                badge_tc = "#64748B"
                badge_text = "⚠️ Dağıtım Yok (Boş)"

            badge = ctk.CTkFrame(row, fg_color=badge_fg, corner_radius=4)
            badge.pack(side="right", padx=10, pady=4)

            lbl_badge = ctk.CTkLabel(
                badge,
                text=badge_text,
                font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                text_color=badge_tc
            )
            lbl_badge.pack(padx=8, pady=2)

        # Baz hafta dropdown güncelle
        if base_options:
            self.opt_base_week.configure(values=base_options)
            preserved_opt = ""
            if preserve_base_week:
                for lbl, iso in self.weeks_map.items():
                    if iso == preserve_base_week:
                        preserved_opt = lbl
                        break
            chosen_opt = preserved_opt or default_base_opt or base_options[0]
            self.var_base_week.set(chosen_opt)
            if update_approval_date:
                self._on_base_week_changed(chosen_opt)

        # Sabit nöbetçi kontrolü ve bilgilendirmesi
        fixed_rules = self.duty_service.get_fixed_duty_rules(weeks)
        if fixed_rules:
            days_map = {d.id: d.name for d in self.db.get_days()}
            locs_map = {l.id: l.name for l in self.db.get_locations()}
            fixed_items = []
            for (d_id, l_id, s), t_id in fixed_rules.items():
                t = self.db.get_teacher_by_id(t_id)
                t_name = t.name if t else "Öğretmen"
                d_name = days_map.get(d_id, "Gün")
                l_name = locs_map.get(l_id, "Nöbet Yeri")
                fixed_items.append(f"• {t_name} ➔ {d_name} günü {l_name}")

            self.fixed_badge_frame.configure(fg_color="#FEF3C7", border_color="#FCD34D")
            self.lbl_fixed_info.configure(
                text="🔒 Korunan Sabit Nöbetçiler (Rotasyondan Muaf):\n" + "\n".join(fixed_items),
                text_color="#92400E"
            )
        else:
            self.fixed_badge_frame.configure(fg_color="#F1F5F9", border_color="#CBD5E1")
            self.lbl_fixed_info.configure(
                text="ℹ️ Bu dönemde kilitlenmiş sabit nöbetçi bulunamadı. (Tüm yerler sıralı kayacaktır).",
                text_color="#475569"
            )

    def _do_populate_rotation(self):
        month_name = TURKISH_MONTH_NAMES.get(self.selected_month, "")
        selected_label = self.var_base_week.get()
        base_week_iso = self.weeks_map.get(selected_label)

        confirm = messagebox.askyesno(
            "Aylık Rotasyon Onayı",
            f"{month_name} {self.selected_year} döneminde seçilen '{selected_label}' baz alınarak bu haftadan sonraki haftalara yer rotasyonu uygulanacaktır.\n\nÖnceki haftalara dokunulmayacak, sabitlenmiş nöbetçilerin yerleri kesinlikle korunacaktır.\n\nDevam etmek istiyor musunuz?",
            parent=self,
            yes_text="Rotasyonu Uygula",
            no_text="Vazgeç",
        )
        if not confirm:
            return

        ok, count, msg = self.duty_service.populate_month_with_rotation(
            year=self.selected_year,
            month=self.selected_month,
            base_week=base_week_iso,
            shift_mode="shift_loc",
            preserve_fixed=self.var_preserve_fixed.get(),
            overwrite=self.var_overwrite.get()
        )

        if ok:
            messagebox.showinfo("İşlem Başarılı", msg, parent=self)
            self._refresh_weeks_list(preserve_base_week=base_week_iso, update_approval_date=False)
            if self.on_applied:
                try:
                    self.on_applied()
                except Exception as e:
                    logger.error(f"on_applied callback hatası: {e}")
        else:
            messagebox.showwarning("İşlem Gerçekleştirilemedi", msg, parent=self)

    def _get_approval_date(self) -> Optional[str]:
        if hasattr(self, "entry_approval_date"):
            val = self.entry_approval_date.get().strip()
            return val if val else None
        return None

    def _export_booklet_pdf(self):
        month_name = TURKISH_MONTH_NAMES.get(self.selected_month, "")
        default_name = f"Aylik_Nobet_Kitapcigi_{month_name}_{self.selected_year}.pdf"
        out_path = filedialog.asksaveasfilename(
            parent=self,
            title="Aylık Nöbet Kitapçığı Kaydet",
            initialdir=str(EXPORTS_DIR),
            initialfile=default_name,
            filetypes=[("PDF Dosyası", "*.pdf")]
        )
        if not out_path:
            return

        try:
            saved_path = self.export_service.export_monthly_duty_schedule_pdf(
                year=self.selected_year,
                month=self.selected_month,
                output_path=Path(out_path),
                approval_date=self._get_approval_date(),
                start_week=self._get_selected_base_week()
            )
            self._show_success_and_open(Path(saved_path))
        except Exception as e:
            logger.error(f"Kitapçık PDF oluşturma hatası: {e}")
            messagebox.showerror("Hata", f"PDF oluşturulurken hata meydana geldi:\n{e}", parent=self)

    def _export_compact_pdf(self):
        month_name = TURKISH_MONTH_NAMES.get(self.selected_month, "")
        default_name = f"Aylik_Kompakt_Nobet_Cizelgesi_{month_name}_{self.selected_year}.pdf"
        out_path = filedialog.asksaveasfilename(
            parent=self,
            title="Kompakt Aylık Çizelge Kaydet",
            initialdir=str(EXPORTS_DIR),
            initialfile=default_name,
            filetypes=[("PDF Dosyası", "*.pdf")]
        )
        if not out_path:
            return

        try:
            saved_path = self.export_service.export_compact_monthly_duty_schedule_pdf(
                year=self.selected_year,
                month=self.selected_month,
                output_path=Path(out_path),
                approval_date=self._get_approval_date(),
                start_week=self._get_selected_base_week()
            )
            self._show_success_and_open(Path(saved_path))
        except Exception as e:
            logger.error(f"Kompakt PDF oluşturma hatası: {e}")
            messagebox.showerror("Hata", f"PDF oluşturulurken hata meydana geldi:\n{e}", parent=self)

    def _export_excel(self):
        month_name = TURKISH_MONTH_NAMES.get(self.selected_month, "")
        default_name = f"Aylik_Nobet_Cizelgesi_{month_name}_{self.selected_year}.xlsx"
        out_path = filedialog.asksaveasfilename(
            parent=self,
            title="Aylık Nöbet Çizelgesi Excel Kaydet",
            initialdir=str(EXPORTS_DIR),
            initialfile=default_name,
            filetypes=[("Excel Dosyası", "*.xlsx")]
        )
        if not out_path:
            return

        try:
            saved_path = self.export_service.export_monthly_duty_schedule_excel(
                year=self.selected_year,
                month=self.selected_month,
                output_path=Path(out_path),
                approval_date=self._get_approval_date(),
                start_week=self._get_selected_base_week()
            )
            self._show_success_and_open(Path(saved_path))
        except Exception as e:
            logger.error(f"Aylık Excel oluşturma hatası: {e}")
            messagebox.showerror("Hata", f"Excel belgesi oluşturulurken hata meydana geldi:\n{e}", parent=self)

    def _show_success_and_open(self, file_path: Path):
        ans = messagebox.askyesno(
            "Çıktı Hazır",
            f"Belge başarıyla oluşturuldu:\n{file_path.name}\n\nBelgeyi şimdi açmak ister misiniz?",
            parent=self,
            yes_text="Dosyayı Aç",
            no_text="Kapat",
            icon="check_circle",
        )
        if ans:
            try:
                os.startfile(str(file_path))
            except Exception as e:
                logger.error(f"Dosya açma hatası: {e}")
