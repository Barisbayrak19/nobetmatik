import tempfile
import unittest
from pathlib import Path
import tkinter as tk
import customtkinter as ctk

from core.database import Database
from core.models import Assignment, Day, Location, SchoolInfo, Teacher, TeacherLesson
import ui.theme as theme
from ui.icons import clear_icon_cache, get_icon
from ui.schedule_grid import CellWidget, ScheduleGrid
from ui.substitution_dialog import SubstitutionView
from ui.app import MainApp


class TestVisualRedesign(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "visual_test.db"
        self.db = Database(self.db_path)
        self.db.save_school_info(
            SchoolInfo(
                name="Test Cumhuriyet Ortaokulu",
                city="İzmir",
                district="Torbalı",
                academic_year="2026-2027",
                principal_name="Selahattin GÜNEK",
                daily_periods=7,
                installed=True,
            )
        )
        self.day = Day(id="d_1", name="Pazartesi", order_num=1, is_active=True)
        self.db.save_day(self.day)
        self.loc1 = Location(id="loc_1", name="Zemin Kat", order_num=1)
        self.loc2 = Location(id="loc_2", name="Bahçe 1", order_num=2)
        self.db.save_location(self.loc1)
        self.db.save_location(self.loc2)

        self.t1 = Teacher(id="t_1", name="ÇİĞDEM YALÇINKAYA", branch="Din Kültürü ve Ahlak Bilgisi")
        self.t2 = Teacher(id="t_2", name="MEHMET BEYDİLLİ", branch="Fen Bilimleri")
        self.t3 = Teacher(id="t_3", name="MELTEM ÖZEL", branch="İngilizce")
        for t in (self.t1, self.t2, self.t3):
            self.db.save_teacher(t)

        self.db.save_teacher_lesson(
            TeacherLesson(teacher_id="t_1", day_name="Pazartesi", period=3, class_name="6-D", subject_code="DKAB", is_free=False)
        )
        self.db.save_teacher_lesson(
            TeacherLesson(teacher_id="t_1", day_name="Pazartesi", period=4, class_name="8-E", subject_code="DKAB", is_free=False)
        )

    def tearDown(self):
        theme.set_app_theme("light")
        self.temp_dir.cleanup()

    def test_icons_render_and_cache(self):
        clear_icon_cache()
        names = [
            "shield", "calendar", "sun_horizon", "repeat", "users", "user",
            "map_pin", "zap", "download", "bar_chart", "book_open", "database",
            "settings", "bell", "message_circle", "chevron_left", "chevron_right",
            "undo", "redo", "arrows_left_right", "printer", "more_horizontal",
            "check", "globe", "refresh", "sun", "moon", "plus", "x", "file_text",
            "send", "scale", "copy", "type", "unknown_fallback"
        ]
        for n in names:
            ic = get_icon(n, color="#0F172A", size=16)
            self.assertIsInstance(ic, ctk.CTkImage)
        self.assertIs(
            get_icon("calendar", color="#0F172A", size=16)._light_image,
            get_icon("calendar", color="#0F172A", size=16)._light_image,
        )

    def test_title_case_and_theme_tokens(self):
        self.assertEqual(theme.to_title_case("ÇİĞDEM YALÇINKAYA"), "Çiğdem Yalçınkaya")
        self.assertEqual(theme.to_title_case("İLKİN IŞIK"), "İlkin Işık")

        theme.set_app_theme("light")
        self.assertEqual(theme.get_theme_mode(), "light")
        self.assertEqual(theme.tok("canvas_bg"), "#F1F5F9")
        self.assertEqual(theme.tok("badge_free_bg"), "#F1F5F9")

        theme.set_app_theme("dark")
        self.assertEqual(theme.get_theme_mode(), "dark")
        self.assertEqual(theme.tok("canvas_bg"), "#0F172A")
        self.assertNotEqual(theme.tok("surface"), theme.tok("surface", mode="light"))

    def test_cell_widget_dynamic_wraplength_on_resize(self):
        root = tk.Tk()
        root.withdraw()
        try:
            theme.set_app_theme("light", root=root, db=self.db)
            from logic.duty_service import DutyService

            ds = DutyService(self.db)
            grid = ScheduleGrid(
                parent=root,
                db=self.db,
                duty_service=ds,
                get_current_week=lambda: "2026-12-14",
                on_data_changed=lambda: None,
            )
            assign = Assignment(
                id="a1",
                week_start="2026-12-14",
                day_id=self.day.id,
                location_id=self.loc1.id,
                slot_index=0,
                teacher_id=self.t1.id,
            )
            cell = CellWidget(
                parent=grid.table_frame,
                assignment=assign,
                teacher=self.t1,
                day=self.day,
                location=self.loc1,
                slot_index=0,
                grid_controller=grid,
            )
            cell._on_cell_resize(type("Evt", (), {"width": 196})())
            self.assertEqual(cell.lbl_name.cget("wraplength"), 180)
            self.assertEqual(cell.lbl_branch.cget("wraplength"), 180)
            self.assertEqual(cell.lbl_name.cget("text"), "Çiğdem Yalçınkaya")
            cell.destroy()
            grid.destroy()
        finally:
            root.destroy()

    def test_substitution_view_vertical_dual_slots_and_title_case(self):
        root = tk.Tk()
        root.withdraw()
        try:
            theme.set_app_theme("light", root=root, db=self.db)
            view = SubstitutionView(root, db=self.db, current_week_start="2026-12-14")
            view.add_teacher_var.set("Çiğdem Yalçınkaya")
            view._on_add_absent_teacher()
            self.assertEqual(len(view.absent_teachers), 1)
            self.assertEqual(view.absent_teachers[0].id, "t_1")
            self.assertGreater(len(view.period_rows), 0)

            first_row = view.period_rows[0]
            view._add_teacher_slot(first_row)
            self.assertEqual(len(first_row["slots"]), 2)
            for s in first_row["slots"]:
                self.assertEqual(s["frame"].pack_info()["side"], "top")
            self.assertEqual(first_row["status_lbl"].pack_info()["side"], "right")

            view.apply_theme()
            view.destroy()
        finally:
            root.destroy()

    def test_app_full_theme_toggle_with_temp_db(self):
        app = MainApp(db=self.db)
        app.withdraw()
        try:
            self.assertEqual(app.app_theme_mode, "light")
            app.toggle_sidebar_theme()
            self.assertEqual(app.app_theme_mode, "dark")
            self.assertEqual(self.db.get_setting("app_theme", "light"), "dark")
            self.assertEqual(app.main_container.cget("fg_color"), theme.tok("canvas_bg", "dark"))

            app.toggle_sidebar_theme()
            self.assertEqual(app.app_theme_mode, "light")
            self.assertEqual(self.db.get_setting("app_theme", "dark"), "light")
            self.assertEqual(app.main_container.cget("fg_color"), theme.tok("canvas_bg", "light"))
        finally:
            app.destroy()

    def test_sidebar_scrollable_and_pinned_footer_on_compact_height(self):
        app = MainApp(db=self.db)
        try:
            app.geometry("1280x760+20+20")
            app.update_idletasks()
            app.update()
            app._sync_sidebar_scroll()
            self.assertFalse(
                bool(app.sidebar_nav_scrollbar.winfo_ismapped()),
                "1280x760 standart yükseklikte sol menü kaydırmaya gerek kalmadan sığmalıdır.",
            )
            self.assertGreater(app.sidebar_buttons["feedback"].winfo_rooty(), 0)

            # Kompakt ekran simülasyonu (540px yükseklik)
            app.minsize(880, 500)
            app.geometry("1024x540+20+20")
            app.update_idletasks()
            app.update()
            app._sync_sidebar_scroll()
            app.update_idletasks()
            app.update()
            self.assertTrue(
                bool(app.sidebar_nav_scrollbar.winfo_ismapped()),
                "Kompakt ekranda orta menü alanı kaydırma çubuğunu göstermelidir.",
            )
            # Alt sürüm/tema alanı pencerenin alt sınırını aşmamalıdır
            ver_bottom = app.sidebar_version_card.winfo_rooty() + app.sidebar_version_card.winfo_height()
            win_bottom = app.winfo_rooty() + app.winfo_height()
            self.assertLessEqual(ver_bottom, win_bottom + 2)

            # En alta kaydırınca Geri Bildirim butonu ulaşılabilir olmalıdır
            app.sidebar_nav_canvas.yview_moveto(1.0)
            app.update_idletasks()
            y0, y1 = app.sidebar_nav_canvas.yview()
            self.assertGreater(y0, 0.0)
            self.assertAlmostEqual(y1, 1.0, places=2)
        finally:
            app.destroy()

    def test_icon_lru_cache_weakref_and_collapse_icons(self):
        import gc
        import weakref
        import ui.icons as icons

        clear_icon_cache()
        self.assertEqual(icons._get_pil_icon.cache_info().maxsize, 256)

        class _DummyMaster:
            pass

        dummy = _DummyMaster()
        ic_dummy = get_icon("panel_left_close", size=16, color="#FFFFFF", master=dummy)
        self.assertIsInstance(ic_dummy._master_ref, weakref.ReferenceType)
        self.assertIs(ic_dummy._resolve_master(), dummy)
        del dummy
        gc.collect()
        self.assertIsNone(ic_dummy._resolve_master())

        root1 = ctk.CTk()
        root1.withdraw()
        try:
            ic_close = get_icon("panel_left_close", size=16, color="#FFFFFF", master=root1)
            ic_open = get_icon("panel_left_open", size=16, color="#FFFFFF", master=root1)
            self.assertIsNotNone(ic_close)
            self.assertIsNotNone(ic_open)
            self.assertIsInstance(ic_close._master_ref, weakref.ReferenceType)
            lbl1 = ctk.CTkLabel(root1, text="", image=ic_close)
            lbl1.pack()
            root1.update_idletasks()
        finally:
            root1.destroy()

        root2 = ctk.CTk()
        root2.withdraw()
        try:
            ic_open2 = get_icon("panel_left_open", size=16, color="#FFFFFF", master=root2)
            lbl2 = ctk.CTkLabel(root2, text="", image=ic_open2)
            lbl2.pack()
            root2.update_idletasks()
        finally:
            root2.destroy()

    def test_sidebar_collapse_and_responsive_footer_bounds(self):
        app = MainApp(db=self.db)
        try:
            app.minsize(880, 500)
            app.geometry("1024x540+20+20")
            app.update_idletasks()
            app.update()

            self.assertEqual(app.sidebar_frame.cget("width"), 220)
            app.toggle_sidebar_collapse()
            app.update_idletasks()
            app.update()
            self.assertTrue(app.sidebar_collapsed)
            self.assertEqual(app.sidebar_frame.cget("width"), 58)
            self.assertEqual(self.db.get_setting("sidebar_collapsed"), "1")

            # Dar 1024px pencerede sağ footer etiketi pencere sınırından taşmamalı
            save_right = app.lbl_last_save.winfo_rootx() + app.lbl_last_save.winfo_width()
            win_right = app.winfo_rootx() + app.winfo_width()
            self.assertGreater(app.lbl_last_save.winfo_width(), 10)
            self.assertLessEqual(save_right, win_right + 2)

            app.toggle_sidebar_collapse()
            app.update_idletasks()
            self.assertFalse(app.sidebar_collapsed)
            self.assertEqual(app.sidebar_frame.cget("width"), 220)
            self.assertEqual(self.db.get_setting("sidebar_collapsed"), "0")
        finally:
            app.destroy()

    def test_dark_mode_propagates_to_subpages_and_restores_light(self):
        from tkinter import ttk

        app = MainApp(db=self.db)
        app.withdraw()
        try:
            app.apply_app_theme("dark")
            app.switch_page("reports")
            app.switch_page("teachers")
            app.update_idletasks()

            dark_expected = {
                theme.tok("canvas_bg", "dark").upper(),
                theme.tok("surface", "dark").upper(),
                "#0F172A",
                "#1E293B",
            }
            self.assertIn(str(app.page_views["reports"].cget("fg_color")).upper(), dark_expected)
            self.assertIn(str(ttk.Style(app).lookup("TFrame", "background")).upper(), dark_expected)

            app.apply_app_theme("light")
            app.update_idletasks()
            light_expected = {
                theme.tok("canvas_bg", "light").upper(),
                theme.tok("surface", "light").upper(),
                "#F1F5F9",
                "#F8FAFC",
                "#FFFFFF",
            }
            self.assertIn(str(app.page_views["reports"].cget("fg_color")).upper(), light_expected)
            self.assertIn(str(ttk.Style(app).lookup("TFrame", "background")).upper(), light_expected)
        finally:
            app.destroy()

    def test_toast_undo_action_button_invokes_callback(self):
        from ui.app import ToastNotification

        root = ctk.CTk()
        root.withdraw()
        called = []
        try:
            toast = ToastNotification(
                root,
                "Değişiklik yapıldı",
                toast_type="info",
                action_text="Geri Al",
                action_command=lambda: called.append("undone"),
                duration_ms=0,
            )
            toast.update_idletasks()
            self.assertIsNotNone(toast.btn_action)
            self.assertEqual(toast.btn_action.cget("text"), "Geri Al")
            toast.btn_action.invoke()
            self.assertEqual(called, ["undone"])
        finally:
            root.destroy()

    def test_html_exports_include_excel_copy_toolbar(self):
        import datetime
        from core.models import SubstitutionAssignment
        from logic.export_service import ExportService
        from logic.substitution_service import SubstitutionService

        monday = (datetime.date.today() - datetime.timedelta(days=datetime.date.today().weekday())).isoformat()
        exp = ExportService(self.db)
        out_weekly = Path(self.temp_dir.name) / "weekly.html"
        res_weekly = Path(exp.export_html(monday, out_weekly))
        weekly_html = res_weekly.read_text(encoding="utf-8")
        self.assertIn("copyTableToClipboard", weekly_html)
        self.assertIn("Tabloyu Kopyala (Excel)", weekly_html)

        sub = SubstitutionAssignment(
            date_str=monday,
            period=3,
            absent_teacher_id=self.t1.id,
            class_name="6-D",
            subject_code="DKAB",
            duty_teacher_id=self.t2.id,
        )
        self.db.save_substitution(sub)

        sub_svc = SubstitutionService(self.db)
        out_sub = Path(self.temp_dir.name) / "single_sub.html"
        res_sub = Path(sub_svc.export_substitution_html(str(out_sub), monday, "Pazartesi", self.t1, [sub]))
        sub_html = res_sub.read_text(encoding="utf-8")
        self.assertIn("copyTableToClipboard", sub_html)
        self.assertIn("Tabloyu Kopyala (Excel)", sub_html)

        out_daily = Path(self.temp_dir.name) / "daily_sub.html"
        res_daily = Path(sub_svc.export_daily_substitutions_html(str(out_daily), monday, "Pazartesi", [sub]))
        daily_html = res_daily.read_text(encoding="utf-8")
        self.assertIn("copyTableToClipboard", daily_html)
        self.assertIn("Tabloyu Kopyala (Excel)", daily_html)


if __name__ == "__main__":
    unittest.main()
