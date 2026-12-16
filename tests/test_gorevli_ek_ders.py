"""
MEB Ek Ders Kararı Madde 16: 'Görevli' (Görevli-İzinli) Öğretmen Yerine İkame Ek Ders Kuralları Testleri
"""
import unittest
import tempfile
import shutil
from pathlib import Path
import pymupdf

from core.database import Database
from core.models import (
    SchoolInfo, Teacher, Location, Day, Assignment,
    TeacherLesson, SubstitutionAssignment, AttendanceRecord
)
from logic.substitution_service import (
    SubstitutionService,
    is_official_duty_status,
    is_substitution_ek_ders_eligible,
    get_monthly_ek_ders_summary,
    get_teacher_substitutions_summary
)
from logic.export_service import ExportService


class TestGorevliEkDers(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.db = Database(self.temp_dir / "test_gorevli.db")
        self.db.save_school_info(SchoolInfo(
            id="default-school",
            name="Test Ortaokulu",
            city="İzmir",
            district="Torbalı",
            academic_year="2026-2027",
            principal_name="Selahattin GÜNEK",
            installed=True
        ))

        self.day_pzt = Day(id="day-1", name="Pazartesi", order_num=1)
        self.loc1 = Location(id="loc-1", name="Zemin Kat", order_num=1, capacity=1)
        self.db.save_day(self.day_pzt)
        self.db.save_location(self.loc1)

        # Gelmeyen Matematik öğretmeni
        self.t_absent = Teacher(id="t-abs", name="Ahmet Mat", branch="İlköğretim Matematik")
        # Aynı branştan nöbetçi (2. ders boş)
        self.t_duty_same = Teacher(id="t-duty-mat", name="Mehmet Mat", branch="Matematik")
        # Aynı branştan nöbetçi olmayan okul öğretmeni (1. ders boş - Katman 2 testi)
        self.t_peer_same = Teacher(id="t-peer-mat", name="Ayşe Mat", branch="İlköğretim Matematik")
        # Farklı branştan nöbetçi
        self.t_duty_diff = Teacher(id="t-duty-tur", name="Fatma Türk", branch="Türkçe")

        for t in (self.t_absent, self.t_duty_same, self.t_peer_same, self.t_duty_diff):
            self.db.save_teacher(t)

        # Pazartesi nöbetçi: Mehmet Mat ve Fatma Türk
        self.week_start = "2026-12-07"
        self.date_str = "2026-12-07"
        self.db.save_assignment(Assignment(
            id="a1", week_start=self.week_start, day_id=self.day_pzt.id,
            location_id=self.loc1.id, slot_index=0, teacher_id=self.t_duty_same.id
        ))

        # Ders programı:
        # Ahmet Mat: 2. ders (5/A), 3. ders (6/A)
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_absent.id, day_name="Pazartesi", period=2,
            class_name="5/A", subject_code="MAT", is_free=False
        ))
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_absent.id, day_name="Pazartesi", period=3,
            class_name="6/A", subject_code="MAT", is_free=False
        ))
        # Mehmet Mat (Nöbetçi): 2. ders dolu, 3. ders boş -> Katman 1'den 3. dersi alır
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_duty_same.id, day_name="Pazartesi", period=2,
            class_name="7/A", subject_code="MAT", is_free=False
        ))
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_duty_same.id, day_name="Pazartesi", period=3,
            class_name="", subject_code="", is_free=True
        ))
        # Ayşe Mat (Okul öğretmeni, nöbetçi değil): 1. ve 3. ders dolu, 2. ders pencere boşluğu -> Katman 2 (Raporlu iken 2. dersi alır, Görevli iken çağrılmaz)
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_peer_same.id, day_name="Pazartesi", period=1,
            class_name="8/A", subject_code="MAT", is_free=False
        ))
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_peer_same.id, day_name="Pazartesi", period=2,
            class_name="", subject_code="", is_free=True
        ))
        self.db.save_teacher_lesson(TeacherLesson(
            teacher_id=self.t_peer_same.id, day_name="Pazartesi", period=3,
            class_name="8/B", subject_code="MAT", is_free=False
        ))

        self.sub_service = SubstitutionService(self.db)
        self.export_service = ExportService(self.db)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_helper_functions(self):
        self.assertTrue(is_official_duty_status("Görevli"))
        self.assertTrue(is_official_duty_status("Görevli-İzinli"))
        self.assertFalse(is_official_duty_status("Raporlu"))
        self.assertFalse(is_official_duty_status("İzinli"))
        self.assertFalse(is_official_duty_status("Sevkli"))
        self.assertFalse(is_official_duty_status(None))

        ek_g, reason_g = is_substitution_ek_ders_eligible(True, "Matematik", "İlköğretim Matematik", "Görevli")
        self.assertFalse(ek_g)
        self.assertIn("Görevli-İzinli", reason_g)

        ek_r, reason_r = is_substitution_ek_ders_eligible(False, "Matematik", "İlköğretim Matematik", "Raporlu")
        self.assertTrue(ek_r)
        self.assertIn("Branş", reason_r)

    def test_auto_assign_single_and_multi_gorevli_blocks_ek_ders(self):
        """Gelmeyen öğretmen Görevli olduğunda aynı branş nöbetçiye ek ders verilmez ve Katman 2 branşdaş çağrılmaz."""
        subs_gov = self.sub_service.auto_assign_substitutions(
            date_str=self.date_str,
            day_name="Pazartesi",
            absent_teacher_id=self.t_absent.id,
            week_start=self.week_start,
            allow_branch_peers_ek_ders=True,
            absent_status="Görevli"
        )
        self.assertEqual(len(subs_gov), 2)
        for s in subs_gov:
            self.assertFalse(s.is_ek_ders, "Görevli öğretmen yerine yapılan atamada ek ders olmamalıdır.")
            # Nöbetçi olmayan branşdaş (t_peer_same) Katman 2'den ek ders teklifi olarak atanmamalı
            self.assertNotEqual(s.duty_teacher_id, self.t_peer_same.id)

        # Çoklu dağıtımda da aynı kural geçerli
        multi_gov = self.sub_service.auto_assign_multi_substitutions(
            date_str=self.date_str,
            day_name="Pazartesi",
            absent_teacher_ids=[self.t_absent.id],
            week_start=self.week_start,
            allow_branch_peers_ek_ders=True,
            absent_statuses={self.t_absent.id: "Görevli"}
        )[self.t_absent.id]
        self.assertEqual(len(multi_gov), 2)
        for s in multi_gov:
            self.assertFalse(s.is_ek_ders)
            self.assertNotEqual(s.duty_teacher_id, self.t_peer_same.id)

        # Raporlu iken aynı branşa ek ders verilir
        subs_rap = self.sub_service.auto_assign_substitutions(
            date_str=self.date_str,
            day_name="Pazartesi",
            absent_teacher_id=self.t_absent.id,
            week_start=self.week_start,
            allow_branch_peers_ek_ders=True,
            absent_status="Raporlu"
        )
        self.assertTrue(all(s.is_ek_ders for s in subs_rap))

    def test_summaries_and_exports_for_gorevli_vs_raporlu(self):
        """Aylık/öğretmen özeti ve PDF/HTML fişleri Görevli durumda 0 ek ders göstermelidir."""
        # Eski kayıtta is_ek_ders=True yazılmış olsa bile (ör. geçmiş kayıt), devam durumu Görevli ise 0 ek ders sayılmalı
        sub = SubstitutionAssignment(
            id="sub-1", date_str=self.date_str, period=2,
            absent_teacher_id=self.t_absent.id, class_name="6/A", subject_code="MAT",
            duty_teacher_id=self.t_duty_same.id, is_ek_ders=True
        )
        self.db.save_substitution(sub)

        att_gov = AttendanceRecord(
            id="att-1", date_str=self.date_str, teacher_id=self.t_absent.id,
            teacher_name=self.t_absent.name, branch=self.t_absent.branch, status="Görevli"
        )
        self.db.save_attendance_record(att_gov)

        # 1. Aylık & Öğretmen Ek Ders Özetleri
        monthly = get_monthly_ek_ders_summary(self.db, "2026-12")
        self.assertEqual(monthly["total_ek_ders_hours"], 0)
        self.assertEqual(monthly["total_supervision_hours"], 1)
        self.assertIn("Görevli-İzinli", monthly["teachers"][0]["details"][0]["reason"])

        t_sum = get_teacher_substitutions_summary(self.db, self.t_duty_same.id, month_str="2026-12")
        self.assertEqual(t_sum["ek_ders_hours"], 0)
        self.assertEqual(t_sum["supervision_hours"], 1)

        # 2. ExportService devam-ikame bilgisi
        att_info = self.export_service._get_record_sub_info(
            att_gov, {t.id: t for t in self.db.get_teachers()}
        )
        self.assertEqual(att_info["ek_ders_hours"], 0)
        self.assertEqual(att_info["supervision_hours"], 1)

        # 3. Fiş PDF / HTML & Toplu Günlük PDF
        slip_pdf = Path(self.sub_service.export_substitution_pdf(
            str(self.temp_dir / "slip.pdf"), self.date_str, "Pazartesi", self.t_absent, [sub]
        ))
        doc = pymupdf.open(str(slip_pdf))
        pdf_text = doc[0].get_text("text")
        doc.close()
        self.assertNotIn("Ek Ders Hak Eder", pdf_text)

        slip_html = Path(self.sub_service.export_substitution_html(
            str(self.temp_dir / "slip.html"), self.date_str, "Pazartesi", self.t_absent, [sub]
        ))
        self.assertNotIn("Ek Ders Hak Eder", slip_html.read_text(encoding="utf-8"))

        daily_pdf = Path(self.sub_service.export_daily_substitutions_pdf(
            str(self.temp_dir / "daily.pdf"), self.date_str, "Pazartesi", [sub]
        ))
        doc_d = pymupdf.open(str(daily_pdf))
        d_text = doc_d[0].get_text("text")
        doc_d.close()
        self.assertNotIn("Ek Ders (Branş)", d_text)

        # 4. Durum Raporlu'ya çevrildiğinde ek ders hak edişi ve yıldızsız PDF etiketi dönmeli
        att_gov.status = "Raporlu"
        self.db.save_attendance_record(att_gov)
        monthly_r = get_monthly_ek_ders_summary(self.db, "2026-12")
        self.assertEqual(monthly_r["total_ek_ders_hours"], 1)

        daily_pdf_rep = Path(self.sub_service.export_daily_substitutions_pdf(
            str(self.temp_dir / "daily_rep.pdf"), self.date_str, "Pazartesi", [sub]
        ))
        doc_rep = pymupdf.open(str(daily_pdf_rep))
        rep_text = doc_rep[0].get_text("text")
        doc_rep.close()
        self.assertIn("[Ek Ders (Branş)]", rep_text)
        self.assertNotIn("⭐", rep_text)

    def test_in_memory_gorevli_status_without_saved_attendance_in_exports(self):
        """Devam kaydı henüz DB'ye kaydedilmemişken bile bellek içi absent_statuses ile Görevli çıktısı Ek Ders yazmamalıdır."""
        sub = SubstitutionAssignment(
            id="sub-mem-1", date_str=self.date_str, period=3,
            absent_teacher_id=self.t_absent.id, class_name="6/A", subject_code="MAT",
            duty_teacher_id=self.t_duty_same.id, is_ek_ders=False,
            notes="İkame Görevlendirme: Mehmet Mat"
        )
        # DB'de AttendanceRecord yok, ancak bellek içi durum Görevli
        daily_pdf_gov = Path(self.sub_service.export_daily_substitutions_pdf(
            str(self.temp_dir / "daily_mem_gov.pdf"),
            self.date_str, "Pazartesi", [sub],
            absent_statuses={self.t_absent.id: "Görevli"}
        ))
        doc = pymupdf.open(str(daily_pdf_gov))
        pdf_text = doc[0].get_text("text")
        doc.close()
        self.assertNotIn("Ek Ders (Branş)", pdf_text)

        daily_html_gov = Path(self.sub_service.export_daily_substitutions_html(
            str(self.temp_dir / "daily_mem_gov.html"),
            self.date_str, "Pazartesi", [sub],
            absent_statuses={self.t_absent.id: "Görevli"}
        ))
        self.assertNotIn("Ek Ders", daily_html_gov.read_text(encoding="utf-8").split("<tbody>")[1].split("</tbody>")[0])

        # Aynı veri Raporlu ile verildiğinde Ek Ders yazmalı
        daily_pdf_rap = Path(self.sub_service.export_daily_substitutions_pdf(
            str(self.temp_dir / "daily_mem_rap.pdf"),
            self.date_str, "Pazartesi", [sub],
            absent_statuses={self.t_absent.id: "Raporlu"}
        ))
        doc_r = pymupdf.open(str(daily_pdf_rap))
        rap_text = doc_r[0].get_text("text")
        doc_r.close()
        self.assertIn("[Ek Ders (Branş)]", rap_text)

    def test_notes_fallback_blocks_ek_ders_when_status_missing(self):
        """Durum bilgisi eksik kalsa bile notta Md. 16 (Görevli-İzinli) varsa PDF/HTML Ek Ders göstermemelidir."""
        sub = SubstitutionAssignment(
            id="sub-note-1", date_str=self.date_str, period=3,
            absent_teacher_id=self.t_absent.id, class_name="6/A", subject_code="MAT",
            duty_teacher_id=self.t_duty_same.id, is_ek_ders=False,
            notes="İkame Görevlendirme: Mehmet Mat (Görevli-İzinli Yerine - Ek Ders Yok)"
        )
        daily_pdf = Path(self.sub_service.export_daily_substitutions_pdf(
            str(self.temp_dir / "daily_note_gov.pdf"),
            self.date_str, "Pazartesi", [sub]
        ))
        doc = pymupdf.open(str(daily_pdf))
        pdf_text = doc[0].get_text("text")
        doc.close()
        self.assertNotIn("Ek Ders (Branş)", pdf_text)

        slip_html = Path(self.sub_service.export_substitution_html(
            str(self.temp_dir / "slip_note_gov.html"),
            self.date_str, "Pazartesi", self.t_absent, [sub]
        ))
        self.assertNotIn("Ek Ders Hak Eder", slip_html.read_text(encoding="utf-8"))

    def test_substitution_view_exports_forward_live_absent_status(self):
        """SubstitutionView önizleme ve dışa aktarım metotları canlı teacher_absence_status bilgisini iletmelidir."""
        import inspect
        from ui.substitution_dialog import SubstitutionView

        for method_name in ("preview_daily", "export_daily_pdf", "export_daily_html"):
            src = inspect.getsource(getattr(SubstitutionView, method_name))
            self.assertIn("absent_statuses=", src, f"{method_name} absent_statuses iletmelidir.")

        for method_name in ("preview_single", "export_pdf", "export_html"):
            src = inspect.getsource(getattr(SubstitutionView, method_name))
            self.assertIn("absent_status=", src, f"{method_name} absent_status iletmelidir.")


if __name__ == "__main__":
    unittest.main()
