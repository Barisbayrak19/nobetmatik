# 📋 NöbetMatik Güncelleme ve Sürüm Kayıtları (Changelog)

Bu dosya, NöbetMatik projesinde yapılan tüm yenilikleri, geliştirmeleri ve hata düzeltmelerini gelecek sürümlerde unutulmamak ve release notlarına aktarılmak üzere kayıt altına alır.

---

## 🚀 [v2.4.1] - 2026-12-16

### ✨ Kısmi Ders Yokluğu, Görevli (Md. 16) Ek Ders Düzeltmesi & Beta Hazırlığı
- **Ders Saat Bazlı Gelmeme (Kısmi Yokluk):** Bir öğretmen tüm gün değil yalnızca belirli ders saatlerinde (örneğin 3–5. dersler) yoksa, sadece o ders saatleri boş ders olarak işaretlenebilir ve yalnızca o saatler için ikame görevlendirmesi yapılabilir.
- **Görevli-İzinli (Md. 16) Ek Ders Düzeltmesi:** İkame çıktısı/raporunda görevli-izinli öğretmen yerine giren aynı branş öğretmenlerine yanlışlıkla `[Ek Ders (Branş)]` ibaresi yazılması sorunu giderildi.
- **Tanıtım & Önizleme Paketi:** Tam anonimleştirilmiş demo veritabanı, güncel v2.4.1 ekran görüntüleri ve proje web sayfası (`docs/index.html`) eklendi.

---

## 🚀 [v2.4.0] - 2026-12-14

### 🎨 Modern Arayüz, Tam Koyu Tema (Dark Mode) & Lucide İkon Sistemi
- **🖼️ Özel Lucide Vektör İkon Motoru (`ui/icons.py`):** Arayüzdeki temel/navigasyon/uyarı ikonları `Pillow` tabanlı 4x supersampled monokrom vektör ikonlara dönüştürüldü (`lru_cache` + `weakref` bellek yönetimi ile).
- **🌓 Tam Koyu Tema (Dark Mode) Yayılımı:** Tema seçimi artık yalnızca sol menü ve çizelgeyi değil; Raporlar, İkame, Öğretmenler, Nöbet Yerleri, Ayarlar ve tüm açılan modal pencereleri kayıpsız koyu/açık tema arasında dönüştürür (`apply_theme_to_widget_tree`).
- **📐 Daraltılabilir Sol Menü (`220px <-> 58px`) & Kompakt Ekran Desteği:** Küçük/kompakt ekranlarda orta navigasyon alanı otomatik kaydırılabilir (`CTkScrollbar`) hâle getirildi, tek tıkla araç ipuçlu dar ikon moduna geçiş ve veritabanında kalıcı hatırlama eklendi; dar pencerelerde `Son kayıt` alt bilgisinin kesilmesi önlendi.
- **↩️ Geri Al Aksiyonlu Toast & Excel'e Kopyalama:** Çizelgede yapılan değişikliklerde `Geri Al` düğmeli Toast bildirimi ve HTML çıktılarında yazdırmada gizlenen tek tıkla **"Tabloyu Kopyala (Excel)"** aracı eklendi.

### 💬 Modern Uyarı, Onay Pencereleri & Bildirim Merkezi (`ui/dialogs.py`)
- **🪟 Özel `ModernMessageDialog`:** 24 ekrandaki tüm klasik Windows uyarı kutuları semantik ikon rozetli, Açık/Koyu tema uyumlu, uzun mesajlarda kaydırılabilir ve açılır **"Teknik detayları göster / Kopyala"** panelli modern pencerelere dönüştürüldü.
- **🛡️ Yıkıcı İşlem Koruması (`danger=True`):** Silme/sıfırlama onaylarında kırmızı aksiyon düğmesi, net Türkçe eylem etiketleri ve `Enter` tuşunda güvenli **"Vazgeç"** varsayılanı getirildi.
- **🔔 Kesintisiz Toast Bildirimleri:** Pasif *"Kaydedildi"*, *"Panoya kopyalandı"*, *"PDF/HTML kaydedildi"* onayları artık ekranı kilitlemeden sağ alt köşede kaybolan modern Toast bildirimleri olarak gösterilir.

### 🔄 Çift Yönlü Ağ Eşitleme, Aylık Rotasyon & İkili Görevlendirme İyileştirmeleri
- **🌐 Çift Yönlü Yerel Ağ (LAN) Senkronizasyonu:** Birden fazla müdür yardımcısının yaptığı nöbet ve çizelge değişikliklerinin karşılıklı eşitlenmesi güçlendirildi.
- **🗓️ Aylık Rotasyon & Tarih Düzenleme:** Seçilen baz haftadan sonraki haftalara sabit nöbetçileri koruyarak yer rotasyonu uygulanması, uzun gün adları ve çıktı ekranında düzenlenebilir onay tarihi eklendi.
- **⚖️ MEB Md. 16 Ek Ders & İkili Görevlendirme Çıktıları:** Görevli-izinli öğretmenlerin yerine yapılan görevlendirmelerde ek ders yazılmaması, aynı derse iki nöbetçi atandığında PDF/HTML/Günlük Defter çıktılarında her iki öğretmenin de görünmesi ve PDF kutu (`☐`) karakter sorununun giderilmesi sağlandı.

---

## 🚀 [v2.3.1] - 2026-11-30

### ⚡ Performans & Kullanıcı Deneyimi İyileştirmeleri
- **🚀 Açılış ve Kapanış Hızlandırma:**
  - Ağır dışa aktarım ve PDF kütüphaneleri (`pymupdf`, `openpyxl`, `python-docx`, `reportlab`) ile alt ekranlar/diyaloglar için gecikmeli yükleme (**lazy import**) uygulandı (`ui.app` import süresi ~%76 kısaldı).
  - SQLite `PRAGMA journal_mode = WAL` yalnızca başlangıçta bir kez çalıştırılacak şekilde optimize edildi; nöbet tablosu boş ders sorguları tek toplu önbelleğe alındı.
  - Haftalık nöbet çizelgesi hücreleri (`_FastFrame`/`_FastLabel` + paylaşılan `CTkFont` nesneleri) ve sol menü tek geçişli tema çizimi ile açılış çizim maliyeti belirgin şekilde azaltıldı.
  - Kapanışta bekleyen ağ sunucusu arka planda sonlandırılırken (`poll_interval=0.1`, non-blocking stop) pencere anında gizlenerek gecikmesiz kapanış sağlandı.

- **🖨️ Siyah-Beyaz Yazıcı / Toner Dostu Çıktılar & Resmi İmza Bloğu:**
  - Okullardaki siyah-beyaz lazer yazıcılarda koyu blokların toneri hızla tüketmesini önlemek için tüm PDF, Excel, Word ve HTML çıktılarındaki koyu başlık dolguları kaldırılıp açık gri zemin (`#E5E7EB` / `#F3F4F6`), koyu siyah yazı (`#0F172A`) ve net baskı çizgileri standartlaştırıldı.
  - Haftalık, aylık kitapçık ve tek sayfa kompakt aylık PDF çıktılarında onay tarihi, okul müdürü adı ve `Okul Müdürü` unvanı sağda alt alta ortalı resmi imza bloğu haline getirildi.

- **🧭 Sadeleştirilmiş Üst Bar & `Kaydet` Düğmesi Görünürlüğü:**
  - Sol menüde zaten yer alan `Dağıt`, `İkame`, `Duyurular` ve `Geri Bildirim` tekrar düğmeleri üst bardan kaldırıldı; okunmamış duyuru sayısı sol menüdeki `Duyurular (N)` düğmesine taşındı ve `✓ Kaydet` düğmesinin dar pencerelerde dahi kesilmeden tam görünmesi sağlandı.

- **🔒 Kilitli Çıktı Dosyası Koruması:**
  - Açık veya kilitli bir PDF/Excel/Word/HTML/CSV dosyasının üzerine dışa aktarım yapılırken `[Errno 13] Permission denied` hatası alınması yerine otomatik olarak `_2`, `_3` numaralı yazılabilir alternatif dosyaya kaydedip gerçek kaydedilen dosyayı açma desteği eklendi.

---

## 🚀 [v2.3.0] - 2026-11-30

### ✨ Yeni Özellikler & İyileştirmeler
- **🚫 Gün ve Nöbet Yeri Kapatma (Gün Bazlı Kapasite Yönetimi):**
  - **Kalıcı Gün + Yer Kapatma:** Belirli gün ve nöbet yeri slotları (ör. her Cuma `BAHÇE 2` veya çoklu kapasiteli `BAHÇE` yerinde Cuma kapasitesini `1` kişiye düşürme) kalıcı olarak kapatılabilir.
  - **Haftalık Çizelgeden Hızlı Kontrol:** Çizelgede herhangi bir hücreye sağ tıklayarak **"Bu Gün ve Nöbet Yerini Kapat / Aç"** işlemi yapılabilir (Ctrl + Z / Ctrl + Y geri alma destekli). Kapalı hücreler `🚫 Kapalı` görünümüyle ayrıştırılır ve sürükle-bırak/atamaya karşı korunur.
  - **Nöbet Yerleri Yönetimi Gün Bazlı Kapasite:** Nöbet yeri düzenleme panelinde her gün için ayrı kapasite (`0 (Kapalı)`, `1 Kişi` ...) seçilebilir ve tabloda `Günlük Durum` özet sütunu gösterilir.
  - **Tam Sistem Entegrasyonu:** Otomatik dağıtım (`AutoScheduler`), eşli destek nöbeti, gün/yer kaydırma, hafta kopyalama, aylık rotasyon, üst KPI sayaçları, Günlük Özet, Raporlar ve Excel/Word/PDF/HTML/CSV çıktıları kapalı slotları dikkate alır.

- **🗓️ Aylık Nöbet Çizelgesi ve Yer Rotasyonlu Dağıtım (`ui/monthly_schedule_dialog.py`):**
  - Tek tıkla tüm ayın haftalarını sabit nöbetçileri koruyarak yer rotasyonuyla otomatik doldurma.
  - Aylık kitapçık PDF, tek sayfa kompakt toplu PDF ve aylık çoklu sayfalı Excel çıktıları.

- **👤 Çoklu Müdür Yardımcısı Profilleri & Otomatik Güncelleyici:**
  - Bilgisayara özel aktif müdür yardımcısı profili desteği ve tam otomatik kurulum/yeniden başlatma iyileştirmeleri.

- **🖥️ Ekran ve Pencere Sığma İyileştirmeleri:**
  - Tüm pencere ve diyaloglarda ekran çözünürlüğüne ve Windows DPI ölçeklemesine göre otomatik sığdırma ve güvenli konumlandırma (`fit_window_to_screen`).
  - **Aylık Rotasyonlu Nöbet Çizelgesi:** Kaydırılabilir gövde ve her çözünürlükte erişilebilir sabit alt kapatma çubuğu.
  - **Raporlar, Dağıtım, İçe Aktarım, Öğretmenler ve Nöbet Yerleri:** Yatay/dikey taşma, kesilen başlık ve sekme taşmalarının giderilmesi; Nöbet Yerleri düzenleme paneline kaydırılabilir alan ve sabit Kaydet/İptal çubuğu eklenmesi.

---

## 📌 [v2.2.0] - 2026-10-22

### ✨ Yeni Özellikler & İyileştirmeler
- **🎨 Apple Human Interface Guidelines & macOS Sonoma / Sequoia Tasarım Yenilemesi:**
  - **Ferah Apple Canvas & Saf Beyaz Kartlar:** Çalışma alanı açık gri Apple Canvas zeminine (`#F5F5F7`), nöbet hücreleri ve pencereler saf beyaz squircle kartlara (`#FFFFFF`, `corner_radius=10-12`) dönüştürüldü.
  - **🌓 Özelleştirilebilir Sol Menü Teması (Açık / Koyu):** Sol menü artık kullanıcının tercihine göre tek tıkla (`☀️ / 🌙`) veya `Ayarlar ➔ Görünüm` sekmesinden **Koyu Antrasit (macOS Pro Dark)** ile **Saf Beyaz / Açık Gri (macOS Light)** arasında dinamik olarak değiştirilebilir.
  - **macOS Toolbar & Apple Segmented Control:** Üst araç çubuğu saf beyaz macOS Toolbar formuna, hafta geçişi Apple Segmented Control pill yapısına kavuşturuldu; hızlı eylem butonları Apple yumuşak pastel tonlarıyla (Soft Blue `#007AFF`, Soft Indigo `#5856D6`, Soft Emerald `#34C759`) revize edildi.
  - **Numbers / Calendar Çizelge Tipografisi & Izgara Uyumu:** Tablo başlıkları, boş slotlar, sürükle-bırak animasyonları ve rozetler Apple HIG tipografi standartlarıyla (antrasit `#1D1D1F`, ikincil `#86868B`, ince 1px `#E5E5EA` pürüzsüz sınırlar) harmonize edildi.

- **📊 Aylık Nöbet Puantajı & Ek Ders Çizelgesi (KBS Uyumlu Excel):**
  - **Otomatik Nöbet Puantajı:** Ay sonlarında idarecilerin nöbet defterini tek tek inceleme zahmetini kaldıran, her ayın 1'inden 31'ine kadar fiili nöbet tutulan günleri (`N`), resmi tatilleri ve hafta sonlarını ayırt eden resmi puantaj tablosu (`.xlsx`).
  - **KBS Ek Ders Hesaplama:** MEB mevzuatı (Madde 44/2) uyarınca haftalık 3 saatlik nöbet ek ders tahakkukunu ve KBS Nöbet Kodunu (110) otomatik formülleyen, okul müdürü ve müdür yardımcısı onay bloklu resmi Excel dökümü.

- **📱 WhatsApp Nöbet & İkame Bildirim Merkezi:**
  - **Bireysel & Toplu Mesaj Şablonları:** Öğretmenlere haftalık resmi nöbet gününü ve nöbet alanını veya ani gelişen boş ders ikame görevlerini tek tıkla WhatsApp Web/Masaüstü üzerinden gönderme.
  - **Okul Grubu Haftalık Nöbet Çizelgesi:** Tüm haftanın gün gün nöbetçi öğretmen listesini emojili ve düzenli formatta okul WhatsApp grubuna tek tıkla gönderme / kopyalama.

- **↶ Görsel Geri Al / İleri Al Toolbar Butonları (Ctrl + Z / Ctrl + Y):**
  - **Görsel Kontrol Butonları:** Üst araç çubuğundaki hafta navigasyon kapsülüne entegre edilen `↶` (Geri Al) ve `↷` (İleri Al) butonları.
  - **Akıllı Durum Takibi:** Yapılan işlemin adını (ör. *"Geri Al: Ahmet Yılmaz ataması"*) canlı ipucu olarak gösterir; geçmiş boşaldığında butonlar otomatik pasifleşir.

- **⚖️ Nöbet Adalet ve Dağılım Analizi Gösterge Paneli:**
  - **Adalet Metrikleri:** Raporlar sekmesine eklenen analiz paneliyle toplam nöbet yükü, dengeli öğretmenler, nöbeti olmayanlar ve çoklu nöbet tutanlar üzerinden 100 puanlık Adalet Katsayısı hesabı.
  - **Alan ve Yük Dengesi:** Zorlu dış alan (Bahçe vb.) nöbetlerinin öğretmenler arasındaki dağılımı ve nöbet yerlerinin haftalık doluluk oranlarını görsel renkli progress barlar ile sunar.

- **📖 Resmi MEB Günlük Nöbet Defteri ve Kontrol Raporu Modülü:**
  - **A4 Resmi Günlük Nöbet Sayfası:** MEB mevzuatına uygun olarak o günün görevli nöbetçi öğretmenleri, nöbet yerleri, nöbet görev saatleri ve imza teslim alanlarını içeren profesyonel sayfa çıktısı (`.pdf`).
  - **Devamsızlık ve İkame Senkronizasyonu:** O gün gelmeyen öğretmenler ve yerlerine görevlendirilen nöbetçiler (ek ders hak ediş durumlarıyla birlikte) defter sayfasına otomatik yansıtılır; gelmeyen yoksa *"Tüm dersler eksiksiz işlenmiştir"* onay rozeti eklenir.
  - **Günlük Denetim ve Olay Tutanağı:** Tesisat, hijyen, öğrenci güvenliği ve ders zillerine riayet kontrol maddeleri ile el yazısı veya dijital not girilebilen resmi olaylar alanı.
  - **5 Günlük Haftalık Kitapçık:** İdarecilerin haftalık nöbet klasörünü tek tıkla hazırlayabilmesi için Pazartesi'den Cuma'ya tüm günleri ardışık sayfalarda basan toplu kitapçık seçeneği.
  - **Erişim Kolaylığı:** Ana ekran araç çubuğundaki Dışa Aktar menüsünden ve Raporlar Yönetim Merkezi'nden tek tıkla erişilebilir.

- **⏰ Dinamik Ders Saati Yönetimi ve Çizelge Entegrasyonu:**
  - **Canlı Ders Saatleri Çizelgesi:** `Ayarlar ➔ ⏰ Saatler` sekmesine her dersin (1. Ders, 2. Ders... N. Ders) başlangıç ve bitiş saatlerinin doğrudan kutulardan görüntülenebildiği ve özelleştirilebildiği modern bir arayüz eklendi.
  - **⚡ Otomatik Saat Dağıtımı:** İlk ders başlama saati, ders süresi (varsayılan 40 dk) ve teneffüs süresine (varsayılan 10 dk) göre tüm günün ders ve teneffüs saatlerini tek tıkla hesaplayan akıllı motor eklendi.
  - **Rapor ve Çıktı Senkronizasyonu:** Belirlenen ders saatleri ve günlük ders sayısı;
    - Öğretmen El Programı (PDF & Excel),
    - Sınıf / Şube Haftalık Ders Programı (PDF & Excel),
    - Kurumsal Genel Çarşaf Ders Programı (Excel),
    - Öğretmen Boş Ders Analiz Çizelgesi (Excel),
    - Nöbetçi Öğretmen İkame Görevlendirme Fişleri ve Tutanakları (PDF & HTML),
    - Ana Ekran Canlı Önizleme ve Nöbet Izgarası popover pencerelerine
    tam entegre edildi.
  - Sabit (hardcoded) 7 ders ve eski saat şablonu kaldırıldı; okulun kademesine ve ihtiyacına göre dinamik ders sayısı (6, 7, 8, 9, 10) ve esnek saat desteği sağlandı.

---

## 📌 [v2.1.1] - Mevcut Kararlı Sürüm
- **e-Okul & aSc Granüler İçe Aktarım:** Seçici öğretmen ve ders saati aktarımı.
- **Ek Ders & MEB 44. Madde Uyumu:** Boş ders ikamelerinde branş eşleşmesi ve ek ders rozeti.
- **Personel Devam Takip Modülü:** Aylık devam takip ve resmi çizelgeler.
- **Veri Güvenliği ve Yedekleme:** Otomatik SQLite yedekleme motoru.
