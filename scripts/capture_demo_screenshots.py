"""
NöbetMatik v2.4.1 Anonim Demo Veritabanı ve Ekran Görüntüsü Üreticisi.
Gerçek okul/öğretmen veritabanına (data/nobet.db) ASLA dokunmaz.
Geçici bir demo veritabanı doldurur, data/demo_anonymous.db dosyasını günceller
ve docs/screenshots/ altındaki tüm tanıtım ekran görüntülerini Açık Tema'da yakalar.
"""
import ctypes
import ctypes.wintypes
import datetime
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from PIL import ImageGrab

# Proje kökünü Python yoluna ekle
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Keskin HiDPI render için süreç farkındalığını ayarla (Tk oluşturmadan önce)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from core.database import Database
from core.models import (
    SchoolInfo, Day, Location, Teacher, TeacherLesson,
    Assignment, AttendanceRecord, SubstitutionAssignment, generate_id
)
from logic.auto_scheduler import AutoScheduler


DAYS_DATA = [
    ("Pazartesi", 1),
    ("Salı", 2),
    ("Çarşamba", 3),
    ("Perşembe", 4),
    ("Cuma", 5),
]

LOCATIONS_DATA = [
    ("Bahçe", 1, 2),
    ("Zemin Kat", 2, 1),
    ("1. Kat", 3, 1),
    ("2. Kat", 4, 1),
    ("3. Kat", 5, 1),
    ("Ek Bina", 6, 1),
]

# %100 kurgusal anonim öğretmen kadrosu (Atatürk Ortaokulu - 36 öğretmen)
TEACHERS_DATA = [
    ("Ayşe DEMİR", "Türkçe", "0555 101 01 01", ["Pazartesi"], [], False, "", 12, False),
    ("Mehmet KAYA", "Matematik", "0555 102 02 02", [], ["Cuma"], False, "", 9, False),
    ("Fatma ÇELİK", "Fen Bilimleri", "0555 103 03 03", ["Salı"], [], False, "", 14, False),
    ("Ali ŞAHİN", "Sosyal Bilgiler", "0555 104 04 04", [], [], False, "", 7, False),
    ("Zeynep ÖZTÜRK", "İngilizce", "0555 105 05 05", ["Çarşamba"], [], False, "", 11, False),
    ("Mustafa AYDIN", "Matematik", "0555 106 06 06", [], ["Pazartesi"], False, "", 16, False),
    ("Elif ARSLAN", "Türkçe", "0555 107 07 07", ["Perşembe"], [], False, "", 8, False),
    ("Emre YILDIRIM", "Bilişim Teknolojileri", "0555 108 08 08", [], [], False, "", 6, False),
    ("Hatice DOĞAN", "Din Kültürü ve Ahlak Bilgisi", "0555 109 09 09", ["Cuma"], [], False, "", 15, False),
    ("Burak KOÇ", "Beden Eğitimi", "0555 110 10 10", [], [], False, "", 5, False),
    ("Merve KURT", "İngilizce", "0555 111 11 11", ["Salı"], [], False, "", 10, False),
    ("Hasan ÖZKAN", "Fen Bilimleri", "0555 112 12 12", [], ["Perşembe"], False, "", 13, False),
    ("Esra AKSOY", "Türkçe", "0555 113 13 13", [], [], False, "", 9, False),
    ("Caner POLAT", "Matematik", "0555 114 14 14", ["Pazartesi"], [], False, "", 11, False),
    ("Selin YILDIZ", "Sosyal Bilgiler", "0555 115 15 15", [], [], False, "", 4, False),
    ("Kerem GÜNEŞ", "Görsel Sanatlar", "0555 116 16 16", ["Cuma"], [], False, "", 18, False),
    ("Büşra ERDOĞAN", "Müzik", "0555 117 17 17", [], ["Salı"], False, "", 7, False),
    ("Oğuzhan YAVUZ", "Teknoloji ve Tasarım", "0555 118 18 18", ["Çarşamba"], [], False, "", 12, False),
    ("Gamze KILIÇ", "İngilizce", "0555 119 19 19", [], [], False, "", 8, False),
    ("Serkan BULUT", "Din Kültürü ve Ahlak Bilgisi", "0555 120 20 20", ["Perşembe"], [], False, "", 10, False),
    ("Seda TUNÇ", "Türkçe", "0555 125 25 25", ["Perşembe"], [], False, "", 11, False),
    ("Kaan YÜCEL", "Matematik", "0555 126 26 26", ["Cuma"], [], False, "", 6, False),
    ("Derya KORKMAZ", "Fen Bilimleri", "0555 127 27 27", ["Perşembe"], [], False, "", 13, False),
    ("Tolga SARI", "Sosyal Bilgiler", "0555 128 28 28", ["Cuma"], [], False, "", 9, False),
    ("Pınar EREN", "İngilizce", "0555 129 29 29", ["Perşembe"], [], False, "", 10, False),
    ("Umut DUMAN", "Bilişim Teknolojileri", "0555 130 30 30", ["Cuma"], [], False, "", 7, False),
    ("Gizem ÖZ", "Türkçe", "0555 131 31 31", ["Perşembe"], [], False, "", 15, False),
    ("Furkan KAPLAN", "Matematik", "0555 132 32 32", ["Cuma"], [], False, "", 8, False),
    ("İrem ASLAN", "Din Kültürü ve Ahlak Bilgisi", "0555 133 33 33", ["Perşembe"], [], False, "", 12, False),
    ("Onur YAMAN", "Beden Eğitimi", "0555 134 34 34", ["Cuma"], [], False, "", 6, False),
    ("Ece BAYRAM", "Görsel Sanatlar", "0555 135 35 35", [], [], False, "", 9, False),
    ("Alper GÖK", "Fen Bilimleri", "0555 136 36 36", [], [], False, "", 14, False),
    ("Melike UÇAR", "İngilizce", "0555 137 37 37", [], [], False, "", 5, False),
    ("Nisanur ÇETİN", "Türkçe", "0555 121 21 21", [], [], True, "Hamilelik / Süt İzni", 6, False),
    ("Hakan KARACA", "Rehberlik", "0555 122 22 22", [], [], True, "Mevzuat Muafiyeti (Rehberlik)", 15, False),
    ("Sevgi AKTAŞ", "Matematik", "0555 123 23 23", [], [], False, "", 27, True),
    ("Tarik TAŞ", "Beden Eğitimi", "0555 124 24 24", ["Salı"], [], False, "", 14, False),
]

CLASSES = ["5-A", "5-B", "6-A", "6-B", "7-A", "7-B", "8-A", "8-B"]


def _short_subject(branch: str) -> str:
    mapping = {
        "Türkçe": "TÜRKÇE",
        "Matematik": "MATEMATİK",
        "Fen Bilimleri": "FEN BİL.",
        "Sosyal Bilgiler": "SOSYAL BİL.",
        "İngilizce": "İNGİLİZCE",
        "Din Kültürü ve Ahlak Bilgisi": "DİN KÜLT.",
        "Bilişim Teknolojileri": "BİLİŞİM",
        "Beden Eğitimi": "BEDEN EĞT.",
        "Görsel Sanatlar": "GÖRSEL SAN.",
        "Müzik": "MÜZİK",
        "Teknoloji ve Tasarım": "TEK. TAS.",
        "Rehberlik": "REHBERLİK",
    }
    return mapping.get(branch, branch.upper()[:10])


def build_anonymous_demo_db(db_path: Path) -> None:
    if db_path.exists():
        db_path.unlink()

    db = Database(db_path)

    today = datetime.date.today()
    if today.weekday() > 4:
        today = today - datetime.timedelta(days=today.weekday() - 4)
    week_start = (today - datetime.timedelta(days=today.weekday())).isoformat()
    today_str = today.isoformat()
    day_names_tr = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"]
    today_day_name = day_names_tr[today.weekday()]

    # 1. Okul Bilgileri
    db.save_school_info(SchoolInfo(
        id=generate_id(),
        name="ATATÜRK ORTAOKULU",
        city="ANKARA",
        district="ÇANKAYA",
        academic_year="2026-2027",
        principal_name="Ahmet YILMAZ",
        school_level="Ortaokul",
        education_type="Normal (Tekli)",
        daily_periods=7,
        installed=True,
    ))
    db.set_setting("app_theme", "light")
    db.set_setting("sidebar_theme", "light")
    db.set_setting("sidebar_collapsed", "0")
    db.set_vice_principals(["Zeynep KAYA", "Murat DEMİRCİ"])
    db.set_active_vice_principal("Zeynep KAYA")

    # 2. Günler & Nöbet Yerleri
    day_objs = []
    for name, order in DAYS_DATA:
        d = Day(name=name, order_num=order, is_active=True)
        db.save_day(d)
        day_objs.append(d)

    loc_objs = []
    for name, order, cap in LOCATIONS_DATA:
        l = Location(name=name, order_num=order, capacity=cap, is_active=True)
        db.save_location(l)
        loc_objs.append(l)

    # Cuma günü Ek Bina slotunu örnek olarak kapalı işaretle
    friday_day = next(d for d in day_objs if d.name == "Cuma")
    ek_bina_loc = next(l for l in loc_objs if "Ek Bina" in l.name)
    db.set_slot_closed(friday_day.id, ek_bina_loc.id, 0, True, "Etkinlik / Bakım")

    # 3. Öğretmenler
    teacher_objs = []
    for idx, row in enumerate(TEACHERS_DATA):
        name, branch, phone, pref, avoid, exempt, ex_reason, sen, sen_req = row
        t = Teacher(
            name=name,
            branch=branch,
            phone=phone,
            is_active=True,
            preferred_days=pref,
            avoided_days=avoid,
            is_exempt=exempt,
            exemption_reason=ex_reason,
            seniority_years=sen,
            exemption_requested=sen_req,
            is_primary_school=True,
        )
        db.save_teacher(t)
        teacher_objs.append(t)

    # 4. Ders Programı (Tüm günler için gerçekçi ve çakışmasız saatlik dağılım)
    lessons_batch = []
    for d_idx, d in enumerate(day_objs):
        for p in range(1, 8):
            # Her sınıfa o saatte farklı öğretmen atanır
            for c_idx, cls_name in enumerate(CLASSES):
                t_idx = (d_idx * 5 + p * 3 + c_idx) % 33  # aktif nöbetçi adaylar arasından
                teacher = teacher_objs[t_idx]
                lessons_batch.append(TeacherLesson(
                    teacher_id=teacher.id,
                    day_name=d.name,
                    period=p,
                    class_name=cls_name,
                    subject_code=_short_subject(teacher.branch),
                    is_free=False,
                ))
            # Ek öğretmenler boşsa o saat is_free=True kaydı gerekmez, ama bazıları için ekleyelim
    # Eksik öğretmenler için haftalık ders kaydı ekle (Matematik Mehmet KAYA bugün 2-6. derslerde dolu olsun)
    kaya = next(t for t in teacher_objs if t.name == "Mehmet KAYA")
    selin = next(t for t in teacher_objs if t.name == "Selin YILDIZ")
    # Önce bugünkü çakışmaları temizle, belirgin 5 saat ders ver
    lessons_batch = [
        l for l in lessons_batch
        if not (l.day_name == today_day_name and l.teacher_id in (kaya.id, selin.id))
    ]
    for idx_p, p in enumerate([2, 3, 4, 5, 6]):
        lessons_batch.append(TeacherLesson(
            teacher_id=kaya.id,
            day_name=today_day_name,
            period=p,
            class_name=CLASSES[idx_p % len(CLASSES)],
            subject_code="MATEMATİK",
            is_free=False,
        ))
    for idx_p, p in enumerate([1, 2, 4, 5]):
        lessons_batch.append(TeacherLesson(
            teacher_id=selin.id,
            day_name=today_day_name,
            period=p,
            class_name=CLASSES[(idx_p + 2) % len(CLASSES)],
            subject_code="SOSYAL BİL.",
            is_free=False,
        ))
    db.save_teacher_lessons_batch(lessons_batch)

    # 5. Sabit atama + Otomatik Nöbet Dağıtımı
    monday = next(d for d in day_objs if d.name == "Pazartesi")
    bahce = next(l for l in loc_objs if l.name == "Bahçe")
    ayse = next(t for t in teacher_objs if t.name == "Ayşe DEMİR")
    db.save_assignment(Assignment(
        week_start=week_start,
        day_id=monday.id,
        location_id=bahce.id,
        slot_index=0,
        teacher_id=ayse.id,
        fixed=True,
        notes="Sabit atama",
    ))

    scheduler = AutoScheduler(db)
    assignments, _report = scheduler.generate_schedule(
        week_start=week_start,
        preserve_fixed=True,
        consider_preferences=True,
    )
    for a in assignments:
        db.save_assignment(a)

    # 6. Bugün için kısmi yokluk (Görevli, 3-5. dersler) + tam gün yokluk (Raporlu) ve İkame Atamaları
    today_day = next(d for d in day_objs if d.name == today_day_name)
    today_duty_teachers = []
    for a in db.get_assignments_for_week(week_start):
        if a.day_id == today_day.id and a.teacher_id and a.teacher_id not in (kaya.id, selin.id):
            t = next((x for x in teacher_objs if x.id == a.teacher_id), None)
            if t:
                today_duty_teachers.append(t)

    db.save_attendance_record(AttendanceRecord(
        date_str=today_str,
        teacher_id=kaya.id,
        teacher_name=kaya.name,
        branch=kaya.branch,
        status="Görevli",
        periods_missed="3, 4, 5 (3 Saat)",
        lessons_missed="6-B (MATEMATİK), 7-A (MATEMATİK), 7-B (MATEMATİK)",
        notes="İlçe zümre toplantısı (kısmi saat)",
    ))
    db.save_attendance_record(AttendanceRecord(
        date_str=today_str,
        teacher_id=selin.id,
        teacher_name=selin.name,
        branch=selin.branch,
        status="Raporlu",
        periods_missed="Tüm Gün",
        lessons_missed="6-A, 6-B, 7-B, 8-A (SOSYAL BİL.)",
        notes="Sağlık raporu",
    ))

    if len(today_duty_teachers) >= 3:
        db.save_substitution(SubstitutionAssignment(
            date_str=today_str,
            period=3,
            absent_teacher_id=kaya.id,
            class_name="6-B",
            subject_code="MATEMATİK",
            duty_teacher_id=today_duty_teachers[0].id,
            notes="Kısmi görevlendirme",
            is_ek_ders=False,
        ))
        db.save_substitution(SubstitutionAssignment(
            date_str=today_str,
            period=4,
            absent_teacher_id=kaya.id,
            class_name="7-A",
            subject_code="MATEMATİK",
            duty_teacher_id=today_duty_teachers[1].id,
            notes="Kısmi görevlendirme",
            is_ek_ders=False,
        ))
        db.save_substitution(SubstitutionAssignment(
            date_str=today_str,
            period=1,
            absent_teacher_id=selin.id,
            class_name="6-A",
            subject_code="SOSYAL BİL.",
            duty_teacher_id=today_duty_teachers[2].id,
            notes="Otomatik ikame",
            is_ek_ders=(today_duty_teachers[2].branch == "Sosyal Bilgiler"),
        ))


def _get_visible_window_bbox(hwnd: int):
    """DWM extended frame bounds ile gölgesiz net pencere koordinatlarını döndürür."""
    rect = ctypes.wintypes.RECT()
    DWMWA_EXTENDED_FRAME_BOUNDS = 9
    try:
        res = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            hwnd,
            DWMWA_EXTENDED_FRAME_BOUNDS,
            ctypes.byref(rect),
            ctypes.sizeof(rect),
        )
        if res == 0 and (rect.right - rect.left) > 100:
            return (rect.left, rect.top, rect.right, rect.bottom)
    except Exception:
        pass
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return (rect.left, rect.top, rect.right, rect.bottom)


def capture_screenshots():
    from ui.app import MainApp

    # Ağ arkaplan görevlerini devre dışı bırak (çevrimdışı deterministik yakalama)
    MainApp._check_announcements_background = lambda self: None
    MainApp._check_updates_background = lambda self: None
    MainApp._init_lan_auto_features = lambda self: None

    tmp_dir = Path(tempfile.mkdtemp(prefix="nobetmatik_demo_"))
    tmp_db_path = tmp_dir / "demo.db"
    build_anonymous_demo_db(tmp_db_path)

    # Güncel anonim veritabanını repoya da kaydet
    repo_demo_db = ROOT_DIR / "data" / "demo_anonymous.db"
    shutil.copy2(tmp_db_path, repo_demo_db)

    screenshots_dir = ROOT_DIR / "docs" / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    demo_db = Database(tmp_db_path)
    app = MainApp(db=demo_db)
    app.geometry("1380x820+40+25")
    app.lift()
    app.focus_force()
    app.update()
    time.sleep(0.8)

    # Görev çubuğu/diğer pencerelerin üstünde kalması için geçici topmost
    try:
        app.attributes("-topmost", True)
        app.update()
        app.attributes("-topmost", False)
    except Exception:
        pass

    hwnd = ctypes.windll.user32.GetParent(app.winfo_id()) or app.winfo_id()

    pages = [
        ("weekly", "01_haftalik_nobet.png"),
        ("daily_summary", "02_gunun_ozeti.png"),
        ("substitution", "03_ikame_asistani.png"),
        ("distribute", "04_otomatik_dagitim.png"),
        ("teachers", "05_ogretmenler.png"),
        ("locations", "06_nobet_yerleri.png"),
        ("import", "07_ice_aktarma.png"),
        ("reports", "08_raporlar.png"),
        ("settings", "09_ayarlar.png"),
    ]

    for page_key, filename in pages:
        if page_key != "weekly":
            app.switch_page(page_key)
        app.update_idletasks()
        app.update()
        time.sleep(0.65)
        app.update_idletasks()
        app.update()
        bbox = _get_visible_window_bbox(hwnd)
        img = ImageGrab.grab(bbox=bbox)
        out_path = screenshots_dir / filename
        img.save(out_path, format="PNG", optimize=True)
        print(f"Captured {filename}: {img.size}")

    app.destroy()
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print("All 9 screenshots captured successfully.")


if __name__ == "__main__":
    capture_screenshots()
