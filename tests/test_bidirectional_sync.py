"""
Çift Yönlü HTTP LAN Senkronizasyon (Delta + WAL Snapshot + Çakışma Çözümü) Testleri
"""
import unittest
import tempfile
import shutil
import sqlite3
import time
from pathlib import Path

from core.database import Database
from core.models import (
    SchoolInfo, Teacher, Location, Day, Assignment,
    SubstitutionAssignment, AttendanceRecord
)
from logic.network_service import NetworkHostService, NetworkSyncManager


class TestBidirectionalSync(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.host_dir = self.temp_dir / "host"
        self.client_dir = self.temp_dir / "client"
        self.client2_dir = self.temp_dir / "client2"
        self.host_dir.mkdir(parents=True)
        self.client_dir.mkdir(parents=True)
        self.client2_dir.mkdir(parents=True)

        self.host_db = Database(self.host_dir / "nobet.db")
        self.client_db = Database(self.client_dir / "nobet.db")
        self.client2_db = Database(self.client2_dir / "nobet.db")

        # Başlangıç okul, gün, yer ve öğretmen verileri (Host üzerinde)
        self.host_db.save_school_info(SchoolInfo(
            id="default-school",
            name="Test Cumhuriyet Ortaokulu",
            city="İzmir",
            district="Torbalı",
            academic_year="2026-2027",
            principal_name="Selahattin GÜNEK",
            installed=True
        ))
        self.host_db.set_vice_principals(["Barış BAYRAK", "Hacer YAVAŞ"])
        self.host_db.set_active_vice_principal("Barış BAYRAK")
        self.host_db.set_setting("lan_role", "host")
        self.host_db.set_setting("lan_auto_host", "1")

        self.day1 = Day(id="day-pzt", name="Pazartesi", order_num=1)
        self.loc1 = Location(id="loc-zemin", name="Zemin Kat", order_num=1, capacity=1)
        self.loc2 = Location(id="loc-1kat", name="1. Kat", order_num=2, capacity=1)
        self.host_db.save_day(self.day1)
        self.host_db.save_location(self.loc1)
        self.host_db.save_location(self.loc2)

        self.t1 = Teacher(id="t-1", name="Ali Yılmaz", branch="Matematik")
        self.t2 = Teacher(id="t-2", name="Ayşe Kaya", branch="Türkçe")
        self.t3 = Teacher(id="t-3", name="Mehmet Demir", branch="Fen")
        self.host_db.save_teacher(self.t1)
        self.host_db.save_teacher(self.t2)
        self.host_db.save_teacher(self.t3)

        # Client yerel ayarları (Host'tan gelen ayarlarla asla ezilmemeli)
        self.client_db.set_setting("lan_role", "client")
        self.client_db.set_setting("lan_auto_sync", "1")
        self.client_db.set_active_vice_principal("Hacer YAVAŞ")

        self.client2_db.set_setting("lan_role", "client")
        self.client2_db.set_setting("lan_auto_sync", "1")
        self.client2_db.set_active_vice_principal("İdareci 3")

        self.remote_callbacks = []
        self.host_srv = NetworkHostService(
            self.host_db.db_path,
            school_name="Test Cumhuriyet Ortaokulu",
            http_port=0,
            enable_share=False,
            on_remote_update=lambda cnt, sender: self.remote_callbacks.append((cnt, sender))
        )
        self.host_srv.start()
        self.host_info = {
            "protocol": 2,
            "ip": "127.0.0.1",
            "hostname": "host-pc",
            "school_name": "Test Cumhuriyet Ortaokulu",
            "http_port": self.host_srv.http_port,
        }

    def tearDown(self):
        try:
            self.host_srv.stop(wait=True)
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _connect_client(self, db: Database):
        ok, msg, updated, pushed, pulled = NetworkSyncManager.sync_bidirectional(
            db, host_info=self.host_info, force=True
        )
        self.assertTrue(ok, msg)
        return ok, msg, updated, pushed, pulled

    def test_bootstrap_preserves_local_settings_and_wal_data(self):
        """İlk bağlanmada WAL'daki güncel veriler eksiksiz gelir, yerel rol ve aktif müdür yardımcısı korunur."""
        a1 = Assignment(
            id="asg-1", week_start="2026-12-07", day_id=self.day1.id,
            location_id=self.loc1.id, slot_index=0, teacher_id=self.t1.id
        )
        self.host_db.save_assignment(a1)

        ok, msg, updated, _, _ = self._connect_client(self.client_db)
        self.assertTrue(ok, msg)
        self.assertTrue(updated)

        # Veriler geldi
        c_assigns = self.client_db.get_assignments_for_week("2026-12-07")
        self.assertEqual(len(c_assigns), 1)
        self.assertEqual(c_assigns[0].teacher_id, self.t1.id)

        # Yerel ayarlar korundu, Host'un lan_auto_host='1' ayarı Client'a sızmadı
        self.assertEqual(self.client_db.get_setting("lan_role"), "client")
        self.assertEqual(self.client_db.get_setting("lan_auto_sync"), "1")
        self.assertEqual(self.client_db.get_setting("lan_auto_host", ""), "")
        self.assertEqual(self.client_db.get_active_vice_principal(), "Hacer YAVAŞ")
        self.assertNotEqual(self.client_db.get_device_id(), self.host_db.get_device_id())

        # İlk bağlanma sonrası istemcide bekleyen (synced=0) sahte kayıt kalmamalı
        self.assertEqual(self.client_db.get_pending_sync_count(), 0)

    def test_local_only_settings_do_not_trigger_sync(self):
        """Aktif müdür yardımcısı değiştirme gibi makineye özel ayarlar sync_journal'a yazılmaz."""
        self._connect_client(self.client_db)
        before_cnt = self.client_db.get_pending_sync_count()
        self.client_db.set_active_vice_principal("Barış BAYRAK")
        self.client_db.set_setting("sidebar_theme", "dark")
        self.client_db.set_setting("last_report_duty_export", "2026-12-09T10:00:00")
        self.assertEqual(self.client_db.get_pending_sync_count(), before_cnt)

    def test_client_to_host_delta_push_and_callback(self):
        """Diğer müdür yardımcısının yaptığı ikame, devam ve nöbet değişiklikleri Host DB'ye otomatik işlenir."""
        self._connect_client(self.client_db)
        self.remote_callbacks.clear()

        # Client (Hacer YAVAŞ) nöbet ataması, devam kaydı ve ikame ekliyor
        self.client_db.save_assignment(Assignment(
            id="asg-client-1", week_start="2026-12-07", day_id=self.day1.id,
            location_id=self.loc2.id, slot_index=0, teacher_id=self.t2.id
        ))
        self.client_db.save_attendance_record(AttendanceRecord(
            id="att-c1", date_str="2026-12-09", teacher_id=self.t1.id,
            teacher_name=self.t1.name, branch=self.t1.branch, status="İzinli",
            periods_missed="Tüm Gün", notes="Hacer işledi"
        ))
        self.client_db.save_substitution(SubstitutionAssignment(
            id="sub-c1", date_str="2026-12-09", period=2,
            absent_teacher_id=self.t1.id, class_name="7/A",
            subject_code="Matematik", duty_teacher_id=self.t3.id, is_ek_ders=True
        ))

        self.assertGreaterEqual(self.client_db.get_pending_sync_count(), 3)

        ok, msg, _, pushed, pulled = self._connect_client(self.client_db)
        self.assertTrue(ok, msg)
        self.assertGreaterEqual(pushed, 3)
        self.assertEqual(pulled, 0)
        self.assertEqual(self.client_db.get_pending_sync_count(), 0)

        # Host veritabanına birebir yazılmış olmalı
        h_assigns = self.host_db.get_assignments_for_week("2026-12-07")
        self.assertTrue(any(a.id == "asg-client-1" and a.teacher_id == self.t2.id for a in h_assigns))
        h_att = self.host_db.get_attendance_records(date_str="2026-12-09")
        self.assertEqual(len(h_att), 1)
        self.assertEqual(h_att[0].notes, "Hacer işledi")
        h_subs = self.host_db.get_substitutions_for_date("2026-12-09")
        self.assertEqual(len(h_subs), 1)
        self.assertEqual(h_subs[0].duty_teacher_id, self.t3.id)

        # Host UI yenileme callback'i tetiklenmiş olmalı
        self.assertEqual(len(self.remote_callbacks), 1)
        self.assertEqual(self.remote_callbacks[0][1], "Hacer YAVAŞ")

        # İkinci eşitlemede sıfır yankı (echo loop yok)
        ok2, _, _, pushed2, pulled2 = self._connect_client(self.client_db)
        self.assertTrue(ok2)
        self.assertEqual(pushed2, 0)
        self.assertEqual(pulled2, 0)

    def test_simultaneous_offline_edits_merge_without_overwriting(self):
        """İki müdür yardımcısı aynı anda ayrı kayıtları değiştirdiğinde ikisi de kaybolmadan birleşir."""
        self._connect_client(self.client_db)

        # Host çevrimdışıyken/ayrı ayrı t1 için devam giriyor
        self.host_db.save_attendance_record(AttendanceRecord(
            id="att-host", date_str="2026-12-09", teacher_id=self.t1.id,
            teacher_name=self.t1.name, branch=self.t1.branch, status="Raporlu",
            notes="Barış işledi"
        ))
        # Client aynı anda t2 için ikame/devam giriyor
        self.client_db.save_attendance_record(AttendanceRecord(
            id="att-client", date_str="2026-12-09", teacher_id=self.t2.id,
            teacher_name=self.t2.name, branch=self.t2.branch, status="Görevli",
            notes="Hacer işledi"
        ))

        ok, msg, ui_refresh, pushed, pulled = self._connect_client(self.client_db)
        self.assertTrue(ok, msg)
        self.assertTrue(ui_refresh)
        self.assertGreaterEqual(pushed, 1)
        self.assertGreaterEqual(pulled, 1)

        # İki tarafta da HER İKİ kayıt birden bulunmalı!
        h_ids = {r.id for r in self.host_db.get_attendance_records(date_str="2026-12-09")}
        c_ids = {r.id for r in self.client_db.get_attendance_records(date_str="2026-12-09")}
        self.assertEqual(h_ids, {"att-host", "att-client"})
        self.assertEqual(c_ids, {"att-host", "att-client"})

    def test_delete_propagation_and_three_way_sync(self):
        """Silme işlemleri her iki yönde ve 3. bilgisayar üzerinden sorunsuz yayılır."""
        self.host_db.save_substitution(SubstitutionAssignment(
            id="sub-del-1", date_str="2026-12-09", period=3,
            absent_teacher_id=self.t1.id, class_name="8/B", subject_code="Fen",
            duty_teacher_id=self.t2.id
        ))
        self._connect_client(self.client_db)
        self._connect_client(self.client2_db)

        self.assertEqual(len(self.client_db.get_substitutions_for_date("2026-12-09")), 1)
        self.assertEqual(len(self.client2_db.get_substitutions_for_date("2026-12-09")), 1)

        # Client1 kaydı siliyor -> Host ve Client2'den de silinmeli
        self.client_db.delete_substitution("sub-del-1")
        self._connect_client(self.client_db)
        self.assertEqual(len(self.host_db.get_substitutions_for_date("2026-12-09")), 0)

        self._connect_client(self.client2_db)
        self.assertEqual(len(self.client2_db.get_substitutions_for_date("2026-12-09")), 0)

    def test_last_write_wins_conflict_resolution(self):
        """Aynı kayıt iki tarafta da düzenlenirse zaman damgası yeni olan kazanır ve iki taraf eşitlenir."""
        self.host_db.save_attendance_record(AttendanceRecord(
            id="att-conflict", date_str="2026-12-09", teacher_id=self.t1.id,
            teacher_name=self.t1.name, branch=self.t1.branch, status="İzinli",
            notes="İlk değer"
        ))
        self._connect_client(self.client_db)

        # Client önce düzenler (eski zaman damgası)
        self.client_db.save_attendance_record(AttendanceRecord(
            id="att-conflict", date_str="2026-12-09", teacher_id=self.t1.id,
            teacher_name=self.t1.name, branch=self.t1.branch, status="İzinli",
            notes="Eski Client Düzenlemesi"
        ))
        time.sleep(0.03)
        # Host daha sonra düzenler (yeni zaman damgası -> kazanmalı)
        self.host_db.save_attendance_record(AttendanceRecord(
            id="att-conflict", date_str="2026-12-09", teacher_id=self.t1.id,
            teacher_name=self.t1.name, branch=self.t1.branch, status="Raporlu",
            notes="Yeni Host Düzenlemesi"
        ))

        self._connect_client(self.client_db)
        h_rec = self.host_db.get_attendance_records(date_str="2026-12-09")[0]
        c_rec = self.client_db.get_attendance_records(date_str="2026-12-09")[0]
        self.assertEqual(h_rec.notes, "Yeni Host Düzenlemesi")
        self.assertEqual(c_rec.notes, "Yeni Host Düzenlemesi")
        self.assertEqual(c_rec.status, "Raporlu")


if __name__ == "__main__":
    unittest.main()
