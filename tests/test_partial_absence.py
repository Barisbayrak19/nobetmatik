"""
Kısmi (Ders Bazlı) Devamsızlık ve Görevlendirme Testleri
Bir öğretmenin tüm dersleri yerine yalnızca belirli ders saatlerinde yok yazılabilmesini
ve buna göre ikame dağıtımı, aday uygunluğu, çıktı ve devam takibi kaydını doğrular.
"""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import customtkinter as ctk
import pymupdf

from core.database import Database
from core.models import (
    Assignment,
    AttendanceRecord,
    Day,
    Location,
    SchoolInfo,
    Teacher,
    TeacherLesson,
)
from logic.substitution_service import SubstitutionService, parse_absent_periods_str
from ui.substitution_dialog import SubstitutionView


class TestPartialAbsence(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.db = Database(self.temp_dir / "test_partial.db")
        self.db.save_school_info(SchoolInfo(
            id="default-school",
            name="Test Ortaokulu",
            city="İzmir",
            district="Torbalı",
            academic_year="2026-2027",
            principal_name="Selahattin GÜNEK",
            installed=True
        ))

        self.day_car = Day(id="day-3", name="Çarşamba", order_num=3)
        self.loc1 = Location(id="loc-1", name="Zemin Kat", order_num=1, capacity=1)
        self.loc2 = Location(id="loc-2", name="2. Kat", order_num=2, capacity=1)
        self.db.save_day(self.day_car)
        self.db.save_location(self.loc1)
        self.db.save_location(self.loc2)

        # Gelmeyen öğretmen (3, 4, 5, 6, 7. dersleri dolu)
        self.t_absent = Teacher(id="t-abs", name="DERYA YILDIZ SAVAŞ", branch="Türkçe")
        # Nöbetçi 1 (2. ve 6, 7. dersleri boş; ancak kısmi olarak 6-7. derste yok yazılacak senaryo için de kullanılır)
        self.t_duty1 = Teacher(id="t-d1", name="YASEMİN GÖKOĞLU", branch="İngilizce")
        # Nöbetçi 2 (tüm saatleri boş, aynı branş)
        self.t_duty2 = Teacher(id="t-d2", name="GÜLAY YILMAZ", branch="Türkçe")
        # Nöbetçi olmayan branşdaş (1, 3, 5 dolu; 2, 4 pencere boşluğu)
        self.t_peer = Teacher(id="t-peer", name="ALİ TÜRKÇE", branch="Türkçe")

        for t in (self.t_absent, self.t_duty1, self.t_duty2, self.t_peer):
            self.db.save_teacher(t)

        self.date_str = "2026-12-16"  # Çarşamba
        self.week_start = "2026-12-14"
        self.db.save_assignment(Assignment(
            id="a1", week_start=self.week_start, day_id=self.day_car.id,
            location_id=self.loc1.id, slot_index=0, teacher_id=self.t_duty1.id
        ))
        self.db.save_assignment(Assignment(
            id="a2", week_start=self.week_start, day_id=self.day_car.id,
            location_id=self.loc2.id, slot_index=0, teacher_id=self.t_duty2.id
        ))

        # Derya Yıldız Savaş: 3, 4, 5, 6, 7 dolu
        for p, cls, subj in [
            (3, "5-B", "TÜRKÇE"),
            (4, "5-B", "TÜRKÇE"),
            (5, "6-E", "REHBERLİK VE YÖNLENDİRME"),
            (6, "8-D", "SEÇMELİ GÖRGÜ KURALLARI"),
            (7, "8-D", "SEÇMELİ GÖRGÜ KURALLARI"),
        ]:
            self.db.save_teacher_lesson(TeacherLesson(
                teacher_id=self.t_absent.id, day_name="Çarşamba", period=p,
                class_name=cls, subject_code=subj, is_free=False
            ))

        # Yasemin Gökoğlu: 3, 4 dolu; 1, 2, 5, 6, 7 boş
        for p in range(1, 8):
            is_free = p not in (3, 4)
            self.db.save_teacher_lesson(TeacherLesson(
                teacher_id=self.t_duty1.id, day_name="Çarşamba", period=p,
                class_name="7-A" if not is_free else "", subject_code="İNG" if not is_free else "", is_free=is_free
            ))

        # Gülay Yılmaz: 1..5 dolu; 6, 7 boş
        for p in range(1, 8):
            is_free = p not in (1, 2, 3, 4, 5)
            self.db.save_teacher_lesson(TeacherLesson(
                teacher_id=self.t_duty2.id, day_name="Çarşamba", period=p,
                class_name="6-A" if not is_free else "", subject_code="TÜRKÇE" if not is_free else "", is_free=is_free
            ))

        # Ali Türkçe (nöbetçi değil): 1, 3, 5 dolu; 2, 4 pencere boşluğu
        for p in (1, 3, 5):
            self.db.save_teacher_lesson(TeacherLesson(
                teacher_id=self.t_peer.id, day_name="Çarşamba", period=p,
                class_name="8-A", subject_code="TÜRKÇE", is_free=False
            ))

        self.sub_service = SubstitutionService(self.db)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_parse_absent_periods_str(self):
        self.assertIsNone(parse_absent_periods_str("Tüm Gün"))
        self.assertIsNone(parse_absent_periods_str(""))
        self.assertIsNone(parse_absent_periods_str(None))
        self.assertEqual(parse_absent_periods_str("6, 7 (2 Saat)"), {6, 7})
        self.assertEqual(parse_absent_periods_str("6, 7 (2/5 Saat - Kısmi)"), {6, 7})
        self.assertEqual(parse_absent_periods_str("1, 3"), {1, 3})

    def test_auto_assign_partial_periods_and_export(self):
        """Yalnızca 6 ve 7. dersler için yok yazıldığında sadece 6 ve 7. derslere ikame ve çıktı üretilmelidir."""
        subs = self.sub_service.auto_assign_substitutions(
            date_str=self.date_str,
            day_name="Çarşamba",
            absent_teacher_id=self.t_absent.id,
            week_start=self.week_start,
            absent_status="Görevli",
            absent_periods={6, 7}
        )
        self.assertEqual([s.period for s in subs], [6, 7])
        self.assertTrue(all(not s.is_ek_ders for s in subs))

        out_pdf = Path(self.sub_service.export_daily_substitutions_pdf(
            str(self.temp_dir / "partial_daily.pdf"),
            self.date_str, "Çarşamba", subs,
            absent_statuses={self.t_absent.id: "Görevli"}
        ))
        doc = pymupdf.open(str(out_pdf))
        pdf_text = doc[0].get_text("text")
        doc.close()

        self.assertIn("6. Ders", pdf_text)
        self.assertIn("7. Ders", pdf_text)
        self.assertNotIn("3. Ders", pdf_text)
        self.assertNotIn("4. Ders", pdf_text)
        self.assertNotIn("5. Ders", pdf_text)
        self.assertIn("2 ders saati", pdf_text)
        self.assertNotIn("Ek Ders (Branş)", pdf_text)

        out_html = Path(self.sub_service.export_daily_substitutions_html(
            str(self.temp_dir / "partial_daily.html"),
            self.date_str, "Çarşamba", subs,
            absent_statuses={self.t_absent.id: "Görevli"}
        ))
        html = out_html.read_text(encoding="utf-8")
        self.assertIn("6. Ders", html)
        self.assertIn("7. Ders", html)
        self.assertNotIn("3. Ders", html)
        self.assertIn("2 ders saati", html)

    def test_partial_absent_duty_teacher_available_when_present(self):
        """Kısmi yok olan nöbetçi, okulda olduğu saatlerde görevlendirilebilir; yok olduğu saatlerde bloklanır."""
        # t_duty2 (Gülay) 6 ve 7. derste boş normalde, ancak 6. derste başka öğretmenin (t_absent) dersi var.
        # t_duty1 (Yasemin) 2. derste boş ve 3-4. derslerde dolu; t_duty1 sadece 3. derste yok sayılsın.
        # Başka bir öğretmen t_other 2. ve 3. derste yok olsun.
        t_other = Teacher(id="t-other", name="MEHMET SOSYAL", branch="Sosyal Bilgiler")
        self.db.save_teacher(t_other)
        for p in (2, 3):
            self.db.save_teacher_lesson(TeacherLesson(
                teacher_id=t_other.id, day_name="Çarşamba", period=p,
                class_name="5-A", subject_code="SOSYAL", is_free=False
            ))

        # Yasemin (t_duty1) sadece 3. derste yok (kısmi), 2. derste okulda!
        # Gülay (t_duty2) 2. derste dolu, 6-7 boş. Yani 2. derste boş nöbetçi sadece Yasemin!
        cands_p2 = self.sub_service.find_candidates_for_period(
            week_start=self.week_start,
            day_name="Çarşamba",
            period=2,
            absent_teacher_id=t_other.id,
            absent_teacher_branch=t_other.branch,
            date_str=self.date_str,
            absent_periods_by_teacher={self.t_duty1.id: {3}, t_other.id: {2, 3}}
        )
        y_p2 = next(c for c in cands_p2 if c["teacher"].id == self.t_duty1.id)
        self.assertFalse(y_p2["is_absent"])
        self.assertTrue(y_p2["is_free"])

        # 3. derste Yasemin'in normalde dersi var ve aynı zamanda 3. derste kısmi yok -> is_absent=True
        cands_p3 = self.sub_service.find_candidates_for_period(
            week_start=self.week_start,
            day_name="Çarşamba",
            period=3,
            absent_teacher_id=t_other.id,
            absent_teacher_branch=t_other.branch,
            date_str=self.date_str,
            absent_periods_by_teacher={self.t_duty1.id: {3}, t_other.id: {2, 3}}
        )
        y_p3 = next(c for c in cands_p3 if c["teacher"].id == self.t_duty1.id)
        self.assertTrue(y_p3["is_absent"])
        self.assertIn("BU SAATTE YOK", y_p3["lesson_desc"])

        # Çoklu dağıtımda t_duty1 2. derste görev alabilmeli, 5. derste eğer 5. derste kısmi yok yazılırsa almamalı
        multi = self.sub_service.auto_assign_multi_substitutions(
            date_str=self.date_str,
            day_name="Çarşamba",
            absent_teacher_ids=[t_other.id, self.t_duty1.id],
            week_start=self.week_start,
            absent_periods_by_teacher={t_other.id: {2}, self.t_duty1.id: {3}},
        )
        self.assertEqual(len(multi[t_other.id]), 1)
        self.assertEqual(multi[t_other.id][0].duty_teacher_id, self.t_duty1.id)

    def test_partial_absent_peer_school_window(self):
        """Nöbetçi olmayan branşdaş 5. derste yok yazılırsa son dersi 3 olur, 4. saatte okulda sayılmaz ama 2. saatte boş sayılır."""
        eff_free = self.sub_service._get_effective_free_periods(
            self.t_peer.id, "Çarşamba", is_duty=False, absent_periods={5}
        )
        self.assertEqual(eff_free, [2])

        cands_p4 = self.sub_service.find_candidates_for_period(
            week_start=self.week_start,
            day_name="Çarşamba",
            period=4,
            absent_teacher_id=self.t_absent.id,
            absent_teacher_branch=self.t_absent.branch,
            date_str=self.date_str,
            absent_periods_by_teacher={self.t_peer.id: {5}, self.t_absent.id: {4}}
        )
        peer_p4 = next(c for c in cands_p4 if c["teacher"].id == self.t_peer.id)
        self.assertFalse(peer_p4["is_free"])
        self.assertIn("Okuldan Ayrıldı", peer_p4["lesson_desc"])

    def test_fairness_report_partial_absence_counts_only_selected(self):
        subs = self.sub_service.auto_assign_substitutions(
            date_str=self.date_str,
            day_name="Çarşamba",
            absent_teacher_id=self.t_absent.id,
            week_start=self.week_start,
            absent_periods={6, 7}
        )
        report = self.sub_service.get_fairness_report(
            date_str=self.date_str,
            day_name="Çarşamba",
            assignments=subs,
            week_start=self.week_start,
            absent_teacher_ids=[self.t_absent.id],
            absent_periods_by_teacher={self.t_absent.id: {6, 7}}
        )
        self.assertEqual(report.total_lessons_needed, 2)

    def test_substitution_view_partial_absence_ui_flow_and_reload(self):
        """SubstitutionView üzerinde ders bazlı seçim, durum değişimi, kaydetme ve yeniden yükleme doğrulaması."""
        root = ctk.CTk()
        root.withdraw()
        try:
            view = SubstitutionView(root, db=self.db, current_week_start=self.week_start)
            view.date_var.set(self.date_str)
            view.day_var.set("Çarşamba")
            view._load_initial_absent_teachers()

            # Öğretmeni ekle
            view.add_teacher_var.set(next(iter(k for k, v in view._add_teacher_lookup.items() if v.id == self.t_absent.id)))
            view.absence_status_var.set("Raporlu")
            view._on_add_absent_teacher()

            self.assertEqual(len(view.period_rows), 5)

            # 3, 4, 5. derslerin işaretini kaldır -> yalnızca 6 ve 7 kalsın
            for rd in view.period_rows:
                if rd["period"] in (3, 4, 5):
                    rd["is_absent_var"].set(False)
                    view._on_period_absent_toggled(rd)

            collected = view._collect_current_rows()
            self.assertEqual([s.period for s in collected], [6, 7])
            self.assertIn("Kısmi: 6, 7.D", view.lbl_period_summary.cget("text"))
            self.assertIn("6,7.D", view._pill_buttons[self.t_absent.id].cget("text"))

            # Satır içi durum seçicisinden Görevli'ye çevir
            view.active_status_var.set("Görevli")
            view._on_active_status_changed()
            self.assertEqual(view.teacher_absence_status[self.t_absent.id], "Görevli")

            # Otomatik dağıt (yalnızca 6 ve 7 dağıtılmalı ve is_ek_ders=False olmalı)
            orig_cwd = os.getcwd()
            try:
                os.chdir(self.temp_dir)
                with patch("ui.substitution_dialog.SubstitutionFairnessDialog"), \
                     patch("ui.substitution_dialog.messagebox.showinfo"):
                    view.auto_match_single_teacher()
                    cached = view.assignments_cache[self.t_absent.id]
                    self.assertEqual([s.period for s in cached], [6, 7])
                    self.assertTrue(all(not s.is_ek_ders for s in cached))

                    # Kaydet
                    view.save_assignments()
            finally:
                os.chdir(orig_cwd)

            # DB'de sadece 6 ve 7. ders kayıtları olmalı ve AttendanceRecord kısmi notu taşımalı
            db_subs = self.db.get_substitutions_for_date(self.date_str)
            self.assertEqual([s.period for s in db_subs], [6, 7])
            att_recs = self.db.get_attendance_records(date_str=self.date_str, teacher_id=self.t_absent.id)
            self.assertEqual(len(att_recs), 1)
            self.assertEqual(att_recs[0].status, "Görevli")
            self.assertIn("6, 7", att_recs[0].periods_missed)
            self.assertIn("Kısmi", att_recs[0].periods_missed)

            # Yeniden yüklemede 3, 4, 5 işaretsiz, 6, 7 işaretli gelmeli
            view2 = SubstitutionView(root, db=self.db, current_week_start=self.week_start)
            view2.date_var.set(self.date_str)
            view2.day_var.set("Çarşamba")
            view2._load_initial_absent_teachers()

            checked_periods = {rd["period"] for rd in view2.period_rows if rd["is_absent_var"].get()}
            self.assertEqual(checked_periods, {6, 7})
        finally:
            try:
                root.destroy()
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main()
