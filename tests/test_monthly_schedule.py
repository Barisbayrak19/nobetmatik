"""
Aylık Rotasyonlu Nöbet Çizelgesi Birim ve Entegrasyon Testleri
"""
import unittest
import datetime
import calendar
import tempfile
import shutil
from pathlib import Path
import openpyxl
import pymupdf

from core.database import Database
from core.models import Assignment, Teacher, Location, Day, SchoolInfo
from logic.duty_service import DutyService
from logic.export_service import ExportService, get_month_weeks, TURKISH_MONTH_NAMES
from data.reference_data import REFERENCE_SCHOOL, REFERENCE_DAYS


class TestMonthlySchedule(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test_nobet.db"
        self.db = Database(self.db_path)
        self.duty_service = DutyService(self.db)
        self.export_service = ExportService(self.db)

        # Okul Bilgisi
        self.db.save_school_info(SchoolInfo(
            name=REFERENCE_SCHOOL["name"],
            city=REFERENCE_SCHOOL["city"],
            district=REFERENCE_SCHOOL["district"],
            academic_year=REFERENCE_SCHOOL["academic_year"],
            principal_name=REFERENCE_SCHOOL["principal_name"],
            duty_rules=REFERENCE_SCHOOL["duty_rules"],
            installed=True
        ))

        # 5 Gün
        for d in REFERENCE_DAYS:
            self.db.save_day(Day(name=d["name"], order_num=d["order_num"]))
        self.days = self.db.get_days()

        # 3 Nöbet Yeri
        self.loc1 = Location(id="loc-1", name="Zemin Kat", capacity=1, is_active=True, order_num=1)
        self.loc2 = Location(id="loc-2", name="1. Kat", capacity=1, is_active=True, order_num=2)
        self.loc3 = Location(id="loc-3", name="Bahçe", capacity=1, is_active=True, order_num=3)
        self.db.save_location(self.loc1)
        self.db.save_location(self.loc2)
        self.db.save_location(self.loc3)

        # 3 Öğretmen
        self.t1 = Teacher(id="t-1", name="Ali Veli", branch="Matematik", is_active=True)
        self.t2 = Teacher(id="t-2", name="Ayşe Yılmaz", branch="Türkçe", is_active=True)
        self.t3 = Teacher(id="t-3", name="Mehmet Demir", branch="Fen", is_active=True)
        self.db.save_teacher(self.t1)
        self.db.save_teacher(self.t2)
        self.db.save_teacher(self.t3)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_get_month_weeks(self):
        """Ayın iş günlerini kapsayan pazartesi haftalarının doğruluğunu test eder."""
        weeks_nov = get_month_weeks(2026, 11)
        self.assertEqual(len(weeks_nov), 5)
        for w in weeks_nov:
            self.assertEqual(w.weekday(), 0, "Dönüş değeri Pazartesi olmalıdır.")
        self.assertEqual(weeks_nov[0], datetime.date(2026, 11, 2))
        self.assertEqual(weeks_nov[-1], datetime.date(2026, 11, 30))

        # Şubat 2026: 4 hafta
        weeks_feb = get_month_weeks(2026, 2)
        self.assertEqual(len(weeks_feb), 4)

    def test_populate_month_with_rotation(self):
        """1. haftadaki nöbetlerin sonraki haftalara yer rotasyonu ile aktarılmasını test eder."""
        weeks = get_month_weeks(2026, 11)
        w1_str = weeks[0].isoformat()

        # 1. Hafta Pazartesi günü için atamalar
        day_pzt = self.days[0].id
        a1 = Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id)
        a2 = Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc2.id, slot_index=0, teacher_id=self.t2.id)
        a3 = Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc3.id, slot_index=0, teacher_id=self.t3.id, fixed=True)
        self.db.save_assignment(a1)
        self.db.save_assignment(a2)
        self.db.save_assignment(a3)

        # Tüm ayı rotasyonla doldur (sabitler korunsun)
        ok, count, msg = self.duty_service.populate_month_with_rotation(
            year=2026,
            month=11,
            shift_mode="shift_loc",
            preserve_fixed=True,
            overwrite=True
        )

        self.assertTrue(ok)
        self.assertEqual(count, 4)

        # 2. Haftayı kontrol et
        w2_str = weeks[1].isoformat()
        w2_assigns = self.db.get_assignments_for_week(w2_str)
        t_loc_map_w2 = {a.teacher_id: a.location_id for a in w2_assigns}

        # Sabit nöbetçi (t3) Bahçe'de kalmalı
        self.assertEqual(t_loc_map_w2.get(self.t3.id), self.loc3.id)

        # t1 ve t2 kendi aralarında yer değiştirmiş olmalı (loc1 <-> loc2)
        self.assertEqual(t_loc_map_w2.get(self.t1.id), self.loc2.id)
        self.assertEqual(t_loc_map_w2.get(self.t2.id), self.loc1.id)

    def test_populate_empty_week_1_error(self):
        """1. haftada nöbet yokken hata mesajı dönmesini test eder."""
        ok, count, msg = self.duty_service.populate_month_with_rotation(
            year=2026,
            month=11
        )
        self.assertFalse(ok)
        self.assertEqual(count, 0)
        self.assertIn("dağıtımı", msg)

    def test_export_monthly_duty_schedule_pdf(self):
        """Çok sayfalı aylık nöbet kitapçığı PDF çıktısını test eder."""
        weeks = get_month_weeks(2026, 11)
        w1_str = weeks[0].isoformat()
        day_pzt = self.days[0].id
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.duty_service.populate_month_with_rotation(2026, 11)

        pdf_path = Path(self.temp_dir) / "monthly_booklet.pdf"
        res = self.export_service.export_monthly_duty_schedule_pdf(2026, 11, pdf_path)
        self.assertTrue(res.exists())

        doc = pymupdf.open(str(res))
        self.assertEqual(len(doc), 5, "5 haftalık ay için 5 sayfa üretilmelidir.")

    def test_export_compact_monthly_duty_schedule_pdf(self):
        """Tek sayfa kompakt aylık nöbet çizelgesi PDF çıktısını ve tam gün adlarını test eder."""
        weeks = get_month_weeks(2026, 11)
        w1_str = weeks[0].isoformat()
        day_pzt = self.days[0].id
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.duty_service.populate_month_with_rotation(2026, 11)

        pdf_path = Path(self.temp_dir) / "monthly_compact.pdf"
        res = self.export_service.export_compact_monthly_duty_schedule_pdf(2026, 11, pdf_path)
        self.assertTrue(res.exists())

        doc = pymupdf.open(str(res))
        self.assertEqual(len(doc), 1, "Kompakt format tam 1 sayfa olmalıdır.")

        # Gün adlarının kısaltılmadan tam olarak yer aldığını doğrula
        text = doc[0].get_text("text")
        self.assertIn("Pazartesi", text, "Gün adı kısaltılmamış tam 'Pazartesi' olmalıdır.")
        self.assertIn("Salı", text, "Gün adı kısaltılmamış tam 'Salı' olmalıdır.")
        self.assertIn("Çarşamba", text, "Gün adı kısaltılmamış tam 'Çarşamba' olmalıdır.")
        self.assertIn("Perşembe", text, "Gün adı kısaltılmamış tam 'Perşembe' olmalıdır.")
        self.assertIn("Cuma", text, "Gün adı kısaltılmamış tam 'Cuma' olmalıdır.")

    def test_preserve_fixed_across_all_weeks(self):
        """Sabit nöbetçinin tüm haftalarda kesinlikle aynı yerde kaldığını doğrular."""
        weeks = get_month_weeks(2026, 11)
        w1_str = weeks[0].isoformat()
        day_per = [d for d in self.days if d.name == "Perşembe"][0].id

        # t3 Bahçe'de sabit
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_per, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_per, location_id=self.loc2.id, slot_index=0, teacher_id=self.t2.id))
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_per, location_id=self.loc3.id, slot_index=0, teacher_id=self.t3.id, fixed=True))

        ok, count, msg = self.duty_service.populate_month_with_rotation(
            year=2026,
            month=11,
            preserve_fixed=True,
            overwrite=True
        )
        self.assertTrue(ok)

        # 5 haftanın tamamında t3'ün Bahçe'de (loc3) ve fixed olduğunu kontrol et
        for w in weeks:
            assigns = self.db.get_assignments_for_week(w.isoformat())
            t3_assign = [a for a in assigns if a.teacher_id == self.t3.id][0]
            self.assertEqual(t3_assign.location_id, self.loc3.id, f"{w} haftasında sabit nöbetçi yer değiştirmemeli.")
            self.assertTrue(t3_assign.fixed, f"{w} haftasında sabit kilitli kalmalı.")

    def test_export_monthly_duty_schedule_excel(self):
        """Aylık Excel tablosu ve çalışma sayfalarını test eder."""
        weeks = get_month_weeks(2026, 11)
        w1_str = weeks[0].isoformat()
        day_pzt = self.days[0].id
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.duty_service.populate_month_with_rotation(2026, 11)

        xlsx_path = Path(self.temp_dir) / "monthly_schedule.xlsx"
        res = self.export_service.export_monthly_duty_schedule_excel(2026, 11, xlsx_path)
        self.assertTrue(res.exists())

        wb = openpyxl.load_workbook(str(res))
        # 1 Genel Sayfa + 5 Haftalık Sayfa = 6 Sayfa
        self.assertEqual(len(wb.sheetnames), 6)
        self.assertIn("Aylık Genel (Kasım)", wb.sheetnames[0])

    def test_default_and_custom_approval_date(self):
        """Haftalık ve aylık çıktılarda imza üstü onay tarihinin ilk pazartesi olmasını ve elle girilen tarihin korunmasını test eder."""
        weeks = get_month_weeks(2026, 11)
        w1_str = weeks[0].isoformat() # 2026-11-02
        first_monday_str = "02.11.2026"

        # 1. Haftalık varsayılan: o haftanın pazartesi tarihi
        weekly_data = self.export_service._prepare_table_data(w1_str)
        self.assertEqual(weekly_data["today_str"], first_monday_str)

        # 2. Haftalık elle düzenlenmiş tarih
        custom_date = "10.11.2026"
        weekly_custom = self.export_service._prepare_table_data(w1_str, approval_date=custom_date)
        self.assertEqual(weekly_custom["today_str"], custom_date)

        # 3. Kompakt Aylık PDF varsayılan (ilk haftanın pazartesisi: 02.11.2026)
        day_pzt = self.days[0].id
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.duty_service.populate_month_with_rotation(2026, 11)

        pdf_default = Path(self.temp_dir) / "compact_default.pdf"
        self.export_service.export_compact_monthly_duty_schedule_pdf(2026, 11, pdf_default)
        doc_def = pymupdf.open(str(pdf_default))
        text_def = doc_def[0].get_text("text")
        self.assertIn("02.11.2026", text_def, "Aylık çıktıda varsayılan onay tarihi ilk haftanın pazartesi günü olmalıdır.")

        # 4. Kompakt Aylık PDF elle düzenlenen onay tarihi
        pdf_custom = Path(self.temp_dir) / "compact_custom.pdf"
        self.export_service.export_compact_monthly_duty_schedule_pdf(2026, 11, pdf_custom, approval_date="05.11.2026")
        doc_cust = pymupdf.open(str(pdf_custom))
        text_cust = doc_cust[0].get_text("text")
        self.assertIn("05.11.2026", text_cust, "Aylık çıktıda elle girilen onay tarihi yer almalıdır.")

    def test_locked_output_file_fallback(self):
        """Hedef PDF dosyası başka bir program tarafından kilitlendiğinde alternatif dosya adıyla sorunsuz kaydedildiğini test eder."""
        from unittest.mock import patch

        target_pdf = Path(self.temp_dir) / "kilitli_cizelge.pdf"
        target_pdf.write_bytes(b"%PDF-1.4 locked dummy")

        real_open = open
        def locked_open(file, mode="r", *args, **kwargs):
            if Path(file) == target_pdf and "a" in str(mode):
                raise PermissionError(13, "Permission denied", str(file))
            return real_open(file, mode, *args, **kwargs)

        with patch("builtins.open", side_effect=locked_open):
            saved_path = self.export_service.export_compact_monthly_duty_schedule_pdf(2026, 12, target_pdf)

        expected_alt = target_pdf.with_name("kilitli_cizelge_2.pdf")
        self.assertEqual(saved_path, expected_alt)
        self.assertTrue(expected_alt.exists())
        doc = pymupdf.open(str(expected_alt))
        self.assertEqual(len(doc), 1)
        doc.close()

    def test_base_week_2_preserves_week_1_and_exports_from_week_2(self):
        """2. hafta baz alındığında 1. haftanın korunmasını ve tüm çıktıların 2. haftadan (4 hafta) üretilmesini test eder."""
        weeks = get_month_weeks(2026, 12)
        self.assertEqual(len(weeks), 5)
        w1_str = weeks[0].isoformat()  # 2026-11-30
        w2_str = weeks[1].isoformat()  # 2026-12-07
        day_pzt = self.days[0].id

        # 1. hafta ataması (korunmalı)
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t3.id))
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc2.id, slot_index=0, teacher_id=self.t1.id))
        self.db.save_assignment(Assignment(week_start=w1_str, day_id=day_pzt, location_id=self.loc3.id, slot_index=0, teacher_id=self.t2.id))

        # 2. hafta ataması (baz alınacak; t3 loc3'te sabit)
        self.db.save_assignment(Assignment(week_start=w2_str, day_id=day_pzt, location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id))
        self.db.save_assignment(Assignment(week_start=w2_str, day_id=day_pzt, location_id=self.loc2.id, slot_index=0, teacher_id=self.t2.id))
        self.db.save_assignment(Assignment(week_start=w2_str, day_id=day_pzt, location_id=self.loc3.id, slot_index=0, teacher_id=self.t3.id, fixed=True))

        ok, count, _ = self.duty_service.populate_month_with_rotation(
            year=2026,
            month=12,
            base_week=w2_str,
            preserve_fixed=True,
            overwrite=True
        )
        self.assertTrue(ok)
        self.assertEqual(count, 3, "2. haftadan sonraki 3 hafta (3., 4., 5.) güncellenmelidir.")

        # 1. hafta kesinlikle değişmemiş olmalı
        w1_map = {a.location_id: a.teacher_id for a in self.db.get_assignments_for_week(w1_str) if a.day_id == day_pzt}
        self.assertEqual(w1_map[self.loc1.id], self.t3.id)
        self.assertEqual(w1_map[self.loc2.id], self.t1.id)
        self.assertEqual(w1_map[self.loc3.id], self.t2.id)

        # 3., 4., 5. haftalar 2. haftadan ileri rotasyon almış olmalı ve t3 loc3'te sabit kalmalı
        w3_map = {a.location_id: a.teacher_id for a in self.db.get_assignments_for_week(weeks[2].isoformat()) if a.day_id == day_pzt}
        self.assertEqual(w3_map[self.loc1.id], self.t2.id)
        self.assertEqual(w3_map[self.loc2.id], self.t1.id)
        self.assertEqual(w3_map[self.loc3.id], self.t3.id)

        w4_map = {a.location_id: a.teacher_id for a in self.db.get_assignments_for_week(weeks[3].isoformat()) if a.day_id == day_pzt}
        self.assertEqual(w4_map[self.loc1.id], self.t1.id)
        self.assertEqual(w4_map[self.loc2.id], self.t2.id)
        self.assertEqual(w4_map[self.loc3.id], self.t3.id)

        w5_map = {a.location_id: a.teacher_id for a in self.db.get_assignments_for_week(weeks[4].isoformat()) if a.day_id == day_pzt}
        self.assertEqual(w5_map[self.loc3.id], self.t3.id)

        # Kompakt PDF çıktısı (start_week=w2_str -> 4 hafta, 30.11 yok)
        compact_pdf = Path(self.temp_dir) / "dec_compact_from_w2.pdf"
        self.export_service.export_compact_monthly_duty_schedule_pdf(2026, 12, compact_pdf, start_week=w2_str)
        doc_comp = pymupdf.open(str(compact_pdf))
        self.assertEqual(len(doc_comp), 1)
        comp_text = doc_comp[0].get_text("text")
        doc_comp.close()
        self.assertIn("07.12.2026", comp_text)
        self.assertIn("14.12.2026", comp_text)
        self.assertIn("21.12.2026", comp_text)
        self.assertIn("28.12.2026", comp_text)
        self.assertNotIn("30.11.2026", comp_text)

        # Kitapçık PDF çıktısı (start_week=w2_str -> 4 sayfa, 30.11 yok)
        booklet_pdf = Path(self.temp_dir) / "dec_booklet_from_w2.pdf"
        self.export_service.export_monthly_duty_schedule_pdf(2026, 12, booklet_pdf, start_week=w2_str)
        doc_book = pymupdf.open(str(booklet_pdf))
        self.assertEqual(len(doc_book), 4)
        book_p1 = doc_book[0].get_text("text")
        doc_book.close()
        self.assertIn("07.12.2026", book_p1)
        self.assertNotIn("30.11.2026", book_p1)

        # Excel çıktısı (start_week=w2_str -> 1 Genel + 4 Haftalık Sayfa = 5 sayfa)
        xlsx_path = Path(self.temp_dir) / "dec_excel_from_w2.xlsx"
        self.export_service.export_monthly_duty_schedule_excel(2026, 12, xlsx_path, start_week=w2_str)
        wb = openpyxl.load_workbook(str(xlsx_path))
        self.assertEqual(len(wb.sheetnames), 5)
        self.assertIn("1. Hafta (07.12)", wb.sheetnames)
        self.assertFalse(any("30.11" in s for s in wb.sheetnames))


if __name__ == "__main__":
    unittest.main()
