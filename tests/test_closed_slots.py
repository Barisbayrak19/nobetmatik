"""
Gün ve Nöbet Yeri Kapatma (Kapalı Slotlar) Birim Testleri
- Veritabanı kalıcılığı, kapasite düşürme ve yer silme kaskadı
- Otomatik dağıtım (tekil yer kapatma ve çoklu kapasiteli yerde gün bazlı azaltma)
- Aşama 2 takas güvenliği ve eşli destek nöbetçisinin kapalı slota atanmaması
- Manuel atama, taşıma, takas, kaydırma, hafta kopyalama ve aylık rotasyon
- Undo/Redo desteği
- İkame servisi ve dışa aktarım servislerinin kapalı slotları hariç tutması
- ScheduleGrid / CellWidget ve LocationManagementView arayüz kontrolleri
"""
import unittest
import tempfile
import shutil
import tkinter as tk
from pathlib import Path

from core.database import Database
from core.models import Teacher, Location, Day, Assignment, TeacherLesson
from logic.auto_scheduler import AutoScheduler
from logic.duty_service import DutyService
from logic.substitution_service import SubstitutionService
from logic.export_service import ExportService
from ui.schedule_grid import ScheduleGrid, CellWidget
from ui.location_management import LocationManagementView


class TestClosedSlotsBackend(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test_closed_slots.db"
        self.db = Database(self.db_path)
        self.scheduler = AutoScheduler(self.db)
        self.duty_service = DutyService(self.db)
        self.sub_service = SubstitutionService(self.db)
        self.export_service = ExportService(self.db)

        self.days = []
        for idx, d_name in enumerate(["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"], start=1):
            d = Day(name=d_name, order_num=idx, is_active=True)
            self.db.save_day(d)
            self.days.append(d)

        self.day_map = {d.name: d for d in self.days}
        self.week_start = "2026-10-12"

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_db_closed_slots_crud_capacity_and_cascade(self):
        loc = Location(name="BAHÇE", order_num=1, capacity=2, is_active=True)
        self.db.save_location(loc)
        cuma = self.day_map["Cuma"]

        self.assertFalse(self.db.is_slot_closed(cuma.id, loc.id, 1))
        self.assertEqual(self.db.get_location_day_active_capacity(loc.id, cuma.id, 2), 2)

        # Cuma için aktif kapasiteyi 1 yap -> slot 1 kapanmalı, slot 0 açık kalmalı
        self.db.set_location_day_active_capacity(loc.id, cuma.id, 1, 2, reason="Öğretmen yok")
        self.assertFalse(self.db.is_slot_closed(cuma.id, loc.id, 0))
        self.assertTrue(self.db.is_slot_closed(cuma.id, loc.id, 1))
        self.assertEqual(self.db.get_location_day_active_capacity(loc.id, cuma.id, 2), 1)
        self.assertEqual(self.db.get_closed_slot_reasons()[(cuma.id, loc.id, 1)], "Öğretmen yok")

        # Kapasite 1'e düşürülünce slot_index >= 1 olan kapalı kayıtlar temizlenmeli
        loc.capacity = 1
        self.db.save_location(loc)
        self.assertNotIn((cuma.id, loc.id, 1), self.db.get_closed_slots())

        # Slot 0'ı kapatıp lokasyonu silince kaskad silme çalışmalı
        self.db.set_slot_closed(cuma.id, loc.id, 0, True)
        self.assertTrue(self.db.is_slot_closed(cuma.id, loc.id, 0))
        self.db.delete_location(loc.id)
        self.assertEqual(len(self.db.get_closed_slots()), 0)

    def test_auto_scheduler_single_capacity_closed_location_on_friday(self):
        """BAHÇE 1 ve BAHÇE 2 ayrı yerlerken Cuma BAHÇE 2 kapatıldığında Cuma bahçede tek nöbetçi olur."""
        loc_k1 = Location(name="1. KAT", order_num=1, capacity=1, is_active=True)
        loc_b1 = Location(name="BAHÇE 1", order_num=2, capacity=1, is_active=True)
        loc_b2 = Location(name="BAHÇE 2", order_num=3, capacity=1, is_active=True)
        for l in (loc_k1, loc_b1, loc_b2):
            self.db.save_location(l)

        # 14 slot (5 gün x 3 yer - 1 kapalı = 14) için 14 öğretmen
        for i in range(14):
            self.db.save_teacher(Teacher(name=f"Öğretmen {i+1}", branch="Matematik", is_active=True))

        cuma = self.day_map["Cuma"]
        self.db.set_slot_closed(cuma.id, loc_b2.id, 0, True)

        assignments, report = self.scheduler.generate_schedule(self.week_start, allow_second_duty=False)
        self.assertEqual(report.stats["total_slots"], 14)
        self.assertEqual(report.stats["closed_slots"], 1)
        self.assertEqual(report.stats["filled_slots"], 14)
        self.assertEqual(report.stats["unfilled_slots"], 0)

        # Cuma günü BAHÇE 2 için atama olmamalı, BAHÇE 1 dolu olmalı
        friday_b2 = [a for a in assignments if a.day_id == cuma.id and a.location_id == loc_b2.id]
        friday_b1 = [a for a in assignments if a.day_id == cuma.id and a.location_id == loc_b1.id]
        self.assertEqual(len(friday_b2), 0)
        self.assertEqual(len(friday_b1), 1)
        self.assertIsNotNone(friday_b1[0].teacher_id)

        # apply_schedule sonrası varsa eski kapalı slot ataması temizlenmeli
        stale = Assignment(
            week_start=self.week_start,
            day_id=cuma.id,
            location_id=loc_b2.id,
            slot_index=0,
            teacher_id=friday_b1[0].teacher_id,
            fixed=True
        )
        self.db.save_assignment(stale)
        self.scheduler.apply_schedule(assignments)
        db_assigns = self.db.get_assignments_for_week(self.week_start)
        db_b2_fri = [a for a in db_assigns if a.day_id == cuma.id and a.location_id == loc_b2.id]
        self.assertTrue(all(a.teacher_id is None and not a.fixed for a in db_b2_fri))

    def test_auto_scheduler_capacity_2_reduced_to_1_on_friday_no_co_duty(self):
        """Kapasitesi 2 olan BAHÇE'de Cuma 1 kişiye düşürülünce hem normal dağıtımda hem eşli destek modunda Cuma 1 nöbetçi kalır."""
        loc_bahce = Location(name="BAHÇE", order_num=1, capacity=2, is_active=True)
        loc_kat = Location(name="1. KAT", order_num=2, capacity=1, is_active=True)
        self.db.save_location(loc_bahce)
        self.db.save_location(loc_kat)

        # 5 gün * (2 + 1) - 1 (Cuma bahçe 2. slot) = 14 slot.
        # 16 öğretmen + Cuma dersleri ekleyerek boşta kalan öğretmen olsa bile Cuma Bahçe slot 1'e eşli atanmamasını test et
        teachers = []
        for i in range(16):
            t = Teacher(name=f"Öğretmen {i+1}", branch="Türkçe", is_active=True, preferred_days=["Cuma"] if i % 2 == 0 else [])
            self.db.save_teacher(t)
            teachers.append(t)

        # Tüm öğretmenlere Cuma günü ders (1. saat aktif, 2. saat boş) ekle
        cuma = self.day_map["Cuma"]
        for t in teachers:
            for d in self.days:
                self.db.save_teacher_lesson(TeacherLesson(teacher_id=t.id, day_name=d.name, period=1, class_name="5-A", subject_code="TRK", is_free=False))
                self.db.save_teacher_lesson(TeacherLesson(teacher_id=t.id, day_name=d.name, period=2, class_name="", subject_code="", is_free=True))

        # Cuma günü Bahçe kapasitesini 1'e düşür (slot 1 kapalı)
        self.db.set_location_day_active_capacity(loc_bahce.id, cuma.id, 1, 2)

        assignments, report = self.scheduler.generate_schedule(
            self.week_start,
            allow_second_duty=False,
            assign_co_duty_for_unassigned=True
        )

        # Cuma günü Bahçe'de sadece slot 0 dolu olmalı, slot 1 olmamalı
        fri_bahce = [a for a in assignments if a.day_id == cuma.id and a.location_id == loc_bahce.id and a.teacher_id]
        self.assertEqual(len(fri_bahce), 1)
        self.assertEqual(fri_bahce[0].slot_index, 0)

        # Pazartesi günü Bahçe'de 2 slot dolu olmalı
        pzt = self.day_map["Pazartesi"]
        mon_bahce = [a for a in assignments if a.day_id == pzt.id and a.location_id == loc_bahce.id and a.teacher_id]
        self.assertEqual(len(mon_bahce), 2)

        # Co-duty teklifleri Cuma Bahçe'yi içermemeli
        self.assertFalse(
            any(p["day_id"] == cuma.id and p["location_id"] == loc_bahce.id for p in report.co_duty_proposals)
        )

    def test_duty_service_toggle_undo_move_assign_shift_copy_and_month_rotation(self):
        loc1 = Location(name="1. KAT", order_num=1, capacity=1, is_active=True)
        loc2 = Location(name="BAHÇE", order_num=2, capacity=1, is_active=True)
        self.db.save_location(loc1)
        self.db.save_location(loc2)

        t1 = Teacher(name="Ali Kaya", branch="Matematik")
        t2 = Teacher(name="Veli Can", branch="Fen")
        t3 = Teacher(name="Ayşe Ak", branch="Türkçe")
        for t in (t1, t2, t3):
            self.db.save_teacher(t)

        pzt = self.day_map["Pazartesi"]
        sal = self.day_map["Salı"]
        cum = self.day_map["Cuma"]

        # Başlangıç atamaları
        a_pzt_1 = Assignment(week_start=self.week_start, day_id=pzt.id, location_id=loc1.id, slot_index=0, teacher_id=t1.id)
        a_pzt_2 = Assignment(week_start=self.week_start, day_id=pzt.id, location_id=loc2.id, slot_index=0, teacher_id=t2.id)
        a_cum_2 = Assignment(week_start=self.week_start, day_id=cum.id, location_id=loc2.id, slot_index=0, teacher_id=t3.id)
        for a in (a_pzt_1, a_pzt_2, a_cum_2):
            self.db.save_assignment(a)

        # 1. Kapama + Undo testi
        ok = self.duty_service.set_slot_closed(self.week_start, cum.id, loc2.id, 0, True)
        self.assertTrue(ok)
        self.assertTrue(self.db.is_slot_closed(cum.id, loc2.id, 0))
        cleared = self.db.get_assignment_by_id(a_cum_2.id)
        self.assertIsNone(cleared.teacher_id)

        # Undo geri yüklemeli
        self.assertTrue(self.duty_service.undo_manager.undo())
        self.assertFalse(self.db.is_slot_closed(cum.id, loc2.id, 0))
        restored = self.db.get_assignment_by_id(a_cum_2.id)
        self.assertEqual(restored.teacher_id, t3.id)

        # Redo tekrar kapatmalı
        self.assertTrue(self.duty_service.undo_manager.redo())
        self.assertTrue(self.db.is_slot_closed(cum.id, loc2.id, 0))

        # 2. Kapalı slota manuel atama reddedilmeli
        matrix = self.duty_service.get_grid_matrix(self.week_start)
        self.assertIn((cum.id, loc2.id, 0), matrix["closed_slots"])
        closed_assign = matrix["assignments"][(cum.id, loc2.id, 0)]
        self.assertFalse(self.duty_service.assign_teacher(closed_assign, t3.id))
        self.assertIn("kapalı", (self.duty_service.last_error or "").lower())

        # 3. Kapalı slota taşıma reddedilmeli
        self.assertFalse(
            self.duty_service.move_or_swap(self.week_start, pzt.id, loc1.id, 0, cum.id, loc2.id, 0)
        )
        self.assertIn("kapalı", (self.duty_service.last_error or "").lower())

        # 4. ShiftScheduleCommand (day & location) kapalı slotu atlamalı
        self.assertTrue(self.duty_service.shift_schedule(self.week_start, shift_type="location", steps=1))
        after_loc_shift = self.db.get_assignments_for_week(self.week_start)
        cum_loc2_after = [a for a in after_loc_shift if a.day_id == cum.id and a.location_id == loc2.id and a.teacher_id]
        self.assertEqual(len(cum_loc2_after), 0)

        self.assertTrue(self.duty_service.shift_schedule(self.week_start, shift_type="day", steps=1))
        after_day_shift = self.db.get_assignments_for_week(self.week_start)
        cum_loc2_after2 = [a for a in after_day_shift if a.day_id == cum.id and a.location_id == loc2.id and a.teacher_id]
        self.assertEqual(len(cum_loc2_after2), 0)
        # Pzt'deki öğretmenler yer veya gün kaydırmasında Cuma Bahçe kapalı slotuna düşmediği gibi kaybolmamış olmalı
        assigned_names = {a.teacher_id for a in after_day_shift if a.teacher_id}
        self.assertEqual(assigned_names, {t1.id, t2.id})

        # 5. CopyWeekCommand ve populate_month_with_rotation kapalı slotu boş bırakmalı
        next_week = "2026-10-19"
        self.assertTrue(self.duty_service.copy_week_to_next(self.week_start, next_week, shift_mode="same"))
        next_assigns = self.db.get_assignments_for_week(next_week)
        self.assertFalse(any(a.day_id == cum.id and a.location_id == loc2.id and a.teacher_id for a in next_assigns))

        ok_m, cnt_m, _ = self.duty_service.populate_month_with_rotation(2026, 10, base_week=self.week_start)
        self.assertTrue(ok_m)
        self.assertGreater(cnt_m, 0)
        # Aynı aydaki tüm haftalarda Cuma Bahçe kapalı olmalı
        from logic.export_service import get_month_weeks
        for w in get_month_weeks(2026, 10):
            w_assigns = self.db.get_assignments_for_week(w.isoformat())
            self.assertFalse(any(a.day_id == cum.id and a.location_id == loc2.id and a.teacher_id for a in w_assigns))

    def test_substitution_and_export_omit_closed_slots(self):
        loc1 = Location(name="1. KAT", order_num=1, capacity=1, is_active=True)
        loc2 = Location(name="BAHÇE 2", order_num=2, capacity=1, is_active=True)
        self.db.save_location(loc1)
        self.db.save_location(loc2)

        t1 = Teacher(name="Ahmet Demir", branch="Matematik")
        t2 = Teacher(name="Mehmet Çelik", branch="Beden Eğitimi")
        self.db.save_teacher(t1)
        self.db.save_teacher(t2)

        cuma = self.day_map["Cuma"]
        self.db.save_assignment(Assignment(week_start=self.week_start, day_id=cuma.id, location_id=loc1.id, slot_index=0, teacher_id=t1.id))
        self.db.save_assignment(Assignment(week_start=self.week_start, day_id=cuma.id, location_id=loc2.id, slot_index=0, teacher_id=t2.id))

        # BAHÇE 2'yi Cuma için kapat (eski DB kaydı kalsa bile servisler filtrelemeli)
        self.db.set_slot_closed(cuma.id, loc2.id, 0, True)

        day_duties = self.sub_service.get_day_duty_teachers(self.week_start, "Cuma")
        self.assertEqual(len(day_duties), 1)
        self.assertEqual(day_duties[0]["teacher"].id, t1.id)

        table_data = self.export_service._prepare_table_data(self.week_start)
        self.assertEqual(table_data["matrix"][cuma.id][loc1.id], ["Ahmet Demir"])
        self.assertEqual(table_data["matrix"][cuma.id][loc2.id], [])

        html_path = Path(self.temp_dir) / "cizelge.html"
        self.export_service.export_html(self.week_start, html_path)
        html_txt = html_path.read_text(encoding="utf-8")
        self.assertIn("Ahmet Demir", html_txt)
        self.assertNotIn("Mehmet Çelik", html_txt)


class TestClosedSlotsUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test_closed_ui.db"
        self.db = Database(self.db_path)
        self.duty_service = DutyService(self.db)
        self.week_start = "2026-10-12"

        self.days = []
        for idx, d_name in enumerate(["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"], start=1):
            d = Day(name=d_name, order_num=idx, is_active=True)
            self.db.save_day(d)
            self.days.append(d)

        self.loc1 = Location(name="1. KAT", order_num=1, capacity=1, is_active=True)
        self.loc2 = Location(name="BAHÇE", order_num=2, capacity=2, is_active=True)
        self.db.save_location(self.loc1)
        self.db.save_location(self.loc2)

        self.t1 = Teacher(name="Zeynep Kaya", branch="Matematik")
        self.db.save_teacher(self.t1)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_schedule_grid_closed_cell_render_and_drop_rejection(self):
        cuma = self.days[4]
        pzt = self.days[0]
        self.db.save_assignment(Assignment(week_start=self.week_start, day_id=pzt.id, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.db.set_slot_closed(cuma.id, self.loc2.id, 1, True)

        grid = ScheduleGrid(
            parent=self.root,
            db=self.db,
            duty_service=self.duty_service,
            get_current_week=lambda: self.week_start,
            on_data_changed=lambda: None
        )
        grid.pack()
        self.root.update_idletasks()

        closed_cells = [
            c for c in grid.cell_widgets
            if c.day.id == cuma.id and c.location.id == self.loc2.id and c.slot_index == 1
        ]
        self.assertEqual(len(closed_cells), 1)
        closed_cell = closed_cells[0]
        self.assertTrue(closed_cell.is_closed)
        self.assertTrue(hasattr(closed_cell, "lbl_closed"))
        self.assertIn("Kapalı", closed_cell.lbl_closed.cget("text"))

        source_cell = next(
            c for c in grid.cell_widgets
            if c.day.id == pzt.id and c.location.id == self.loc1.id and c.slot_index == 0
        )
        is_valid, reason = grid.is_valid_drop_target(source_cell, closed_cell)
        self.assertFalse(is_valid)
        self.assertIn("kapalı", reason.lower())
        grid.destroy()

    def test_location_management_saves_per_day_capacity(self):
        view = LocationManagementView(self.root, self.db)
        view.pack()
        view.show_edit_panel(self.loc2)

        cuma = self.days[4]
        # Kapasitesi 2 olan BAHÇE için Cuma'yı "1 Kişi" yapıp kaydet
        view.day_cap_vars[cuma.id].set("1 Kişi")
        view._save_inline()

        self.assertEqual(self.db.get_location_day_active_capacity(self.loc2.id, cuma.id, 2), 1)
        self.assertTrue(self.db.is_slot_closed(cuma.id, self.loc2.id, 1))
        self.assertFalse(self.db.is_slot_closed(cuma.id, self.loc2.id, 0))

        # Tablo özetinde "Cum: 1 Kişi" görünmeli
        rows = [view.tree.item(item, "values") for item in view.tree.get_children()]
        bahce_row = next(r for r in rows if r[1] == "BAHÇE")
        self.assertIn("Cum: 1 Kişi", bahce_row[3])
        view.destroy()


if __name__ == "__main__":
    unittest.main()
