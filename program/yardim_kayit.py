# Tüm hakları Dijital Eğitim'e aittir.
import modul

_SORUMLULUK_BELGELERI = [(1, "sözleşme, senet, makbuz, ayrılış ve iade hesabı"), (2, "teslim fişi, ders programı, puantaj ve ek ders hesabı"),
                         (3, "mizan ve defter dökümleri")]


def yardim_sorumluluk(duzey=None):
    if duzey is None:
        duzey = modul.etkin_durum()["duzey"]
    belgeler = ", ".join(b for d, b in _SORUMLULUK_BELGELERI if max(duzey, 1) >= d)
    return YARDIM_SORUMLULUK.replace(", ".join(b for _, b in _SORUMLULUK_BELGELERI), belgeler, 1)


YARDIM_SORUMLULUK = """- Programın ürettiği sözleşme, senet, makbuz, ayrılış ve iade hesabı, teslim fişi, ders programı, puantaj ve ek ders hesabı, mizan ve defter dökümleri ile kişisel veri dökümleri; kullanan kurumun girdiği bilgi ve ayarlara göre hazırlanan TASLAKLARDIR. Metinlerin ve hesapların yürürlükteki mevzuata ve kurumun sözleşmelerine uygunluğunu kurum kendi hukukçusuna ve mali müşavirine onaylatır. Programdaki mevzuat atıfları (madde numarası, oran, süre, saat sınırı) bilgi amaçlıdır; güncel metinle teyit edilmelidir. Program resmî defter, bordro ya da e-belge sistemi değildir. Verilerin doğruluğu, yedeklenmesi ve kişisel verilerin korunması kullanan kurumun (veri sorumlusunun) sorumluluğundadır.
"""

YARDIM_GUNLUK_IS = """
**Günlük iş (kayıt görevlisi)**
1. **Yeni kayıt**: Öğrenci ve sözleşme › Yeni kayıt. Öğrenciyi ve veliyi arayın; yoksa bilgilerini yazın (kimlik no, cep telefonu 05xx …).
2. **Ücret ve indirim**: ilan edilen ücret kendiliğinden gelir; indirimi listeden seçin. Sınırı aşan indirim ya da farklı ücret onaya gider.
3. **Ödeme planı**: peşinat ve taksit sayısını yazın; tamamı peşinse “Tamamı peşin”i işaretleyin.
4. **Kaydet ve onayla** → sözleşmeyi yazdırın (Word ya da yazdırılacak sayfa), veliye imzalatın; açık rıza beyanı sayfasını da imzalatın.
5. **Tahsilat**: Tahsilat › Tahsilat gir; öğrenciyi seçin, tutarı ve ödeme aracını girin; makbuz ön izlemesi açılır, yazdırın.
6. **İmzalı belgeleri yükleyin**: sözleşmenin ayrıntısında “Belgeler” bölümüne taranmış sözleşme, senet ve rıza beyanı.
Yanlış girilen tahsilat ya da sözleşmeyi Muhasebe / Yönetici iptal eder; makbuz numarasıyla bildirin.
"""

_YARDIM_KAYIT_SATIRLARI = [
    (1, "- **Görüşmeler**: aday ziyaretleri sade kaydedilir; aynı adla sözleşme açılınca kayda dönmüş sayılır, huni kendiliğinden çıkar."),
    (1, "- **Onay**: sınırı aşan indirim, farklı ücret ve ön kayıttan gelen taslaklar ana sayfada listelenir; nedeni yazılarak geri çevrilebilir."),
    (1, "- **Tahsilat** sayfasında ayrıca **Senetler** (veli senedi tahsili / iadesi), **İade** (ayrılan öğrencinin velisine iade) ve **Rapor** "
        "(tahsilat oranı); **Öğrenci ve sözleşme** sayfasında **Fatura listesi** (aylık e-Arşiv listesi) ve **İçe aktarma** (geçmiş kayıtlar)."),
    (1, "- **Kişisel veriler**: rızalar öğrenci kartında kutu kutu; saklama süresi, anonimleştirme, erişim kaydı ve veri envanteri Kayıt ayarları'nda."),
    (1, "- **Tahakkuk**: sözleşmeyle veliye yazılan borç."),
]


def yardim_kayit(duzey=None):
    if duzey is None:
        duzey = modul.etkin_durum()["duzey"]
    baslik = "**Okulist modülleri – kayıt ve muhasebe**" if duzey >= 3 else "**Okulist modülleri – kayıt**"
    return "\n" + baslik + "\n" + "\n".join(s for d, s in _YARDIM_KAYIT_SATIRLARI if duzey >= d) + "\n"

YARDIM_EGITIM = """
**Ders programı, ikame ve puantaj (müdür yardımcısı)**
1. **Tanımlar**: öğretmenleri (maaş karşılığı + ücretli saatleriyle), dersleri, sınıfları, paylaşılan derslikleri ve zil saatlerini girin.
2. **Kısıtlamalar**: öğretmenin gelmediği gün / saatleri kapatın; zümre ortak saatini ekleyin.
3. **Ders atamaları**: dersi öğretmenle sınıflara atayın; haftalık saati ve blok düzenini (2+2+1) seçin.
4. **Planlama**: taslak açın › Kontrol Et › Otomatik Planla. Yerleşmeyen kartı elle taşıyın; bitince Pazartesi başlangıçlı yayınlayın.
5. **Günlük takip**: gelmeyen öğretmenin yokluğunu (yalnız türünü) girin; boş kalan derse program aday önerir, seçip kaydedin, çizelgeyi yazdırın.
6. **Puantaj**: saatler kendiliğinden dolar; ay sonunda Excel ya da imza sütunlu sayfa olarak alın.
Yıl içinde program değişirse yayındaki programın kopyasını alıp taslakta düzenleyin ve yeni tarihle yayınlayın; eski haftalar bozulmaz.
"""

YARDIM_URUN = """
**Ürün satışı (kıyafet vb.)**
- **Destek hizmetleri**: Ürün satışı › Teslim. Öğrenciyi seçin, ürün ve adedi işaretleyin, “Teslim et”e basın; veliyi ödeme için muhasebeye yönlendirin.
- **Muhasebe**: Ürün satışı › Ödeme bekleyenler. Veli gelince satırı seçip ödeme aracını girin; satış kapanır, fişler kendiliğinden oluşur.
- **Stok**: alış faturası yüklenince Stok › Faturadan giriş sekmesinde satırları ürünle eşleştirip stoğa alın; program eşleşmeyi hatırlar.
- Teslimden 1 gün sonra hâlâ ödenmemiş satışlar ana sayfada ve Ödeme bekleyenler'de uyarı olarak görünür.
"""


def nasil_kullanilir(kv, kullanici, analiz_yetkisi, analiz_metni):
    ek = (YARDIM_EGITIM if kv.izin(kullanici, "egitim_gor") else "") + (YARDIM_URUN if kv.izin(kullanici, "satis_teslim") else "")
    if not kv.izin(kullanici, "gor"):
        return ek
    if not analiz_yetkisi:
        return YARDIM_GUNLUK_IS + yardim_kayit() + ek
    return YARDIM_GUNLUK_IS + analiz_metni + yardim_kayit() + ek
