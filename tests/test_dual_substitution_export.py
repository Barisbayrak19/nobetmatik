import inspect
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pymupdf

from core.database import Database
from core.models import (
    Assignment,
    AttendanceRecord,
    Day,
    Location,
    SchoolInfo,
    SubstitutionAssignment,
    Teacher,
)
from logic.export_service import ExportService
from logic.substitution_service import SubstitutionService
from ui.substitution_dialog import SubstitutionView


class TestDualSubstitutionExport(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.temp_dir.name)
        self.db_path = self.tmp_path / "test_dual_sub.db"
        self.db = Database(self.db_path)
        self.sub_service = SubstitutionService(self.db)
        self.export_service = ExportService(self.db)

        self.db.save_school_info(
            SchoolInfo(
                name="Test Cumhuriyet Ortaokulu",
                city="İzmir",
                district="Torbalı",
                academic_year="2026-2027",
                principal_name="Selahattin GÜNEK",
                daily_periods=7,
            )
        )

        self.day_mon = Day(id="d_mon", name="Pazartesi", order_num=1, is_active=True)
        self.db.save_day(self.day_mon)

        self.loc1 = Location(id="loc_1", name="1. KAT", order_num=1)
        self.loc2 = Location(id="loc_2", name="3. KAT", order_num=2)
        self.loc3 = Location(id="loc_3", name="BAHÇE 2", order_num=3)
        for loc in (self.loc1, self.loc2, self.loc3):
            self.db.save_location(loc)

        self.t_absent = Teacher(id="t_abs", name="ANIL ÇATAK", branch="Fen Bilimleri")
        self.t_duty1 = Teacher(id="t_d1", name="MEHMET BEYDİLLİ", branch="Fen Bilimleri")
        self.t_duty2 = Teacher(id="t_d2", name="MELTEM ÖZEL", branch="İngilizce")
        self.t_duty3 = Teacher(id="t_d3", name="ADNAN KIRLIOĞLU", branch="Sosyal Bilgiler")
        for t in (self.t_absent, self.t_duty1, self.t_duty2, self.t_duty3):
            self.db.save_teacher(t)

        self.date_str = "2026-12-14"
        self.db.save_assignment(
            Assignment(id="a1", week_start=self.date_str, day_id="d_mon", location_id="loc_1", teacher_id="t_d1")
        )
        self.db.save_assignment(
            Assignment(id="a2", week_start=self.date_str, day_id="d_mon", location_id="loc_2", teacher_id="t_d2")
        )
        self.db.save_assignment(
            Assignment(id="a3", week_start=self.date_str, day_id="d_mon", location_id="loc_3", teacher_id="t_d3")
        )

        self.db.save_attendance_record(
            AttendanceRecord(
                date_str=self.date_str,
                teacher_id=self.t_absent.id,
                teacher_name=self.t_absent.name,
                branch=self.t_absent.branch,
                status="Raporlu",
                periods_missed="3, 4 (2 Saat)",
                lessons_missed="6-D (FEN BİLİMLERİ)",
            )
        )

        self.assignments = [
            SubstitutionAssignment(
                id="s1",
                date_str=self.date_str,
                period=3,
                absent_teacher_id=self.t_absent.id,
                class_name="6-D",
                subject_code="FEN BİLİMLERİ",
                duty_teacher_id=self.t_duty1.id,
                is_ek_ders=True,
            ),
            SubstitutionAssignment(
                id="s2",
                date_str=self.date_str,
                period=4,
                absent_teacher_id=self.t_absent.id,
                class_name="6-D",
                subject_code="FEN BİLİMLERİ",
                duty_teacher_id=self.t_duty2.id,
                is_ek_ders=False,
            ),
            SubstitutionAssignment(
                id="s3",
                date_str=self.date_str,
                period=4,
                absent_teacher_id=self.t_absent.id,
                class_name="6-D",
                subject_code="FEN BİLİMLERİ",
                duty_teacher_id=self.t_duty3.id,
                is_ek_ders=False,
            ),
        ]

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_daily_html_groups_dual_assignment_into_single_row(self):
        out_html = self.sub_service.export_daily_substitutions_html(
            output_path=str(self.tmp_path / "daily_dual.html"),
            date_str=self.date_str,
            day_name="Pazartesi",
            assignments=self.assignments,
        )
        html = Path(out_html).read_text(encoding="utf-8")

        tbody_match = re.search(r"<tbody>(.*?)</tbody>", html, re.DOTALL)
        self.assertIsNotNone(tbody_match)
        rows = re.findall(r"<tr>(.*?)</tr>", tbody_match.group(1), re.DOTALL)
        self.assertEqual(len(rows), 2, "3. Ders ve ikili atanan 4. Ders toplam 2 satır olmalıdır.")

        row_p4 = rows[1]
        self.assertIn("4. Ders", row_p4)
        self.assertIn("• <b>MELTEM ÖZEL</b>", row_p4)
        self.assertIn("• <b>ADNAN KIRLIOĞLU</b>", row_p4)
        self.assertIn("3. KAT", row_p4)
        self.assertIn("BAHÇE 2", row_p4)
        self.assertIn("2 ders saati (3 öğretmen ataması)", html)

    def test_daily_pdf_groups_dual_assignment_and_has_no_star_glyph(self):
        out_pdf = self.sub_service.export_daily_substitutions_pdf(
            output_path=str(self.tmp_path / "daily_dual.pdf"),
            date_str=self.date_str,
            day_name="Pazartesi",
            assignments=self.assignments,
        )
        doc = pymupdf.open(out_pdf)
        text = "".join(page.get_text("text") for page in doc)
        doc.close()

        self.assertEqual(text.count("4. Ders"), 1, "4. Ders günlük PDF'te tek satır olarak yer almalıdır.")
        self.assertIn("• MELTEM ÖZEL", text)
        self.assertIn("• ADNAN KIRLIOĞLU", text)
        self.assertIn("3. KAT", text)
        self.assertIn("BAHÇE 2", text)
        self.assertIn("2 ders saati (3 öğretmen ataması)", text)
        self.assertIn("[Ek Ders (Branş)]", text)
        self.assertNotIn("⭐", text)

    def test_daily_duty_log_pdf_groups_dual_assignment_and_has_no_star_glyph(self):
        for sub in self.assignments:
            self.db.save_substitution(sub)

        out_pdf = self.export_service.export_daily_duty_log_pdf(
            date_str=self.date_str,
            output_path=self.tmp_path / "duty_log_dual.pdf",
            include_full_week=False,
        )
        doc = pymupdf.open(str(out_pdf))
        text = "".join(page.get_text("text") for page in doc)
        doc.close()

        self.assertEqual(text.count("4. Ders"), 1, "4. Ders nöbet defterinde tek satırda gruplanmalıdır.")
        self.assertIn("• MELTEM ÖZEL", text)
        self.assertIn("• ADNAN KIRLIOĞLU", text)
        self.assertIn("Ek Ders (Branş)", text)
        self.assertNotIn("⭐", text)

    def test_daily_actions_flush_unsaved_rows_to_cache(self):
        """Önizleme ve toplu çıktı metotları aktif öğretmenin kaydedilmemiş seçimlerini önbelleğe almalıdır."""
        for method_name in ("preview_daily", "export_daily_pdf", "export_daily_html", "open_whatsapp_dialog"):
            src = inspect.getsource(getattr(SubstitutionView, method_name))
            self.assertIn(
                "_get_all_in_memory_assignments(save_current=True)",
                src,
                f"{method_name} save_current=True ile çağrılmalıdır.",
            )

        dummy = MagicMock()
        dummy.assignments_cache = {}
        dummy._save_current_rows_to_cache.side_effect = lambda: dummy.assignments_cache.update(
            {"t_abs": self.assignments}
        )
        collected = SubstitutionView._get_all_in_memory_assignments(dummy, save_current=True)
        dummy._save_current_rows_to_cache.assert_called_once()
        self.assertEqual(len(collected), 3)


if __name__ == "__main__":
    unittest.main()
