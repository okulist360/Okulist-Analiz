"""Muhtasar ve Prim Hizmet Beyannamesi (MUHSGK) XML'inden personel ve fatura dışı gider gerçekleşeni.

KİŞİSEL VERİ (kararlar):
  - TC kimlik no ve sigorta sicil no HİÇBİR YERE yazılmaz; yalnız okuma sırasında bellekte, aynı kişinin birden çok kaydını
    saymak için kullanılır (dosya içi sıra numarasına çevrilir).
  - Ad soyad okuma anında kısaltılır: her kelimenin ilk üç harfi + ".." ("Örn.. Kiş.. Soy.."); tam ad diske inmez.
  - Ücret dışı ödemelerde (kira, serbest meslek) ödenen kişinin adı, adresi, kimlik numarası alınmaz; yalnız tutar ve tarih.

Tutarlar TL. İşveren maliyeti beyannamede yazmaz; kişi kaydı başına hesaplanır (yıl, belge türü ve kanun numarasına göre,
düzenlenebilir tablo):
    işveren payı = prime esas kazanç × oran
                   − brüt asgari ücret × (gün ÷ 30) × asgari ücret üzerinden destek oranı   (ör. 14857 engelli teşviki)
                   − günlük asgari ücret desteği × gün                                     (geçici md. 112; seçilen belge türleri)
    İlk iki terimin farkı en az 0; günlük destek toplam prim borcundan düşüldüğü için kişi tutarını eksiye indirebilir.
Başlangıç değerleri 2025 ve 2026 mevzuatına göredir (7566 sayılı Kanun: uzun vadeli işveren payı %11 → %12; imalat dışı
sektörde 5510 hazine desteği 4 → 2 puan). Kurumun durumuna (ör. prim borcu) bağlı teşvik koşulları kullanıcıca teyit edilir.
"""

import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import veritabani as vt

GRUPLAR = ["Eğitim", "İdari", "Destek"]
ON_VERI, KESIN = "on", "kesin"
DURUM_ADI = {ON_VERI: "Ön veri (taslak)", KESIN: "Kesin (verilen beyanname)"}

# Ödeme tür kodları – başlangıç tablosu (kaynak ikincil; kullanıcı düzenleyebilir)
ODEME_SINIFLARI = {"ucret": "Ücret", "tazminat": "Kıdem / ihbar tazminatı", "kira": "Kira", "serbest": "Serbest meslek",
                   "yonetim": "Huzur hakkı", "diger": "Diğer", "haric": "Toplama katılmaz"}
ODEME_KODLARI = [
    ("011", "Ücret – asgari ücretli", "ucret"), ("012", "Ücret – diğer ücretler", "ucret"),
    ("013", "Kıdem tazminatı", "tazminat"), ("014", "Huzur hakkı", "yonetim"), ("015", "İhbar tazminatı", "tazminat"),
    ("021", "Serbest meslek (GVK 18. madde)", "serbest"), ("022", "Serbest meslek – diğer", "serbest"),
    ("041", "Kira ödemeleri", "kira"), ("151", "Diğerleri", "diger"),
    ("302", "Damga vergisi matrahı (ücret toplamını tekrar eder)", "haric"),
]
# İşveren payı oranları: (yıl, belge türü, kanun no, oran, asgari ücret üzerinden destek oranı, açıklama)
# Oran = SGK işveren payı (uzun vade + kısa vade %2,25 + GSS %7,5) + işsizlik işveren payı %2.
#   2025: uzun vade %11 → teşviksiz %22,75; 5510 hazine desteği imalat dışı 4 puan → %18,75
#   2026: uzun vade %12 (7566 s. K.) → teşviksiz %23,75; 5510 desteği imalat dışı 2 puan → %21,75 (eğitim imalat dışıdır)
#   6111 (4447 geç. md. 10): işveren SGK hissesinin tamamı İşsizlik Fonu'ndan; işverende işsizlik payı %2 kalır
#   14857 (engelli): asgari ücret üzerinden işveren SGK hissesi Hazine'den; aşan kısım ve işsizlik payı işverende
#   02 (SGDP – emekli): işveren %22,5 SGDP + %2,25 kısa vade = %24,75; işsizlik primi yok
ISVEREN_ORANLARI = [
    (2025, "01", "00000", 0.2275, 0.0, "Tüm sigorta kolları, teşviksiz"),
    (2025, "01", "05510", 0.1875, 0.0, "5510 hazine desteği (imalat dışı 4 puan)"),
    (2025, "01", "06111", 0.0200, 0.0, "6111: işveren SGK hissesi İşsizlik Fonu'ndan; işsizlik payı işverende"),
    (2025, "01", "14857", 0.2275, 0.2075, "Engelli: asgari ücret üzerinden işveren SGK hissesi Hazine'den"),
    (2025, "02", "00000", 0.2475, 0.0, "Sosyal güvenlik destek primi (emekli)"),
    (2026, "01", "00000", 0.2375, 0.0, "Tüm sigorta kolları, teşviksiz (uzun vade %12)"),
    (2026, "01", "05510", 0.2175, 0.0, "5510 hazine desteği (imalat dışı 2 puan; 7566 s. K.)"),
    (2026, "01", "06111", 0.0200, 0.0, "6111: işveren SGK hissesi İşsizlik Fonu'ndan (31.12.2026'ya kadar); işsizlik payı işverende"),
    (2026, "01", "14857", 0.2375, 0.2175, "Engelli: asgari ücret üzerinden işveren SGK hissesi Hazine'den"),
    (2026, "02", "00000", 0.2475, 0.0, "Sosyal güvenlik destek primi (emekli)"),
]
# Yıl parametreleri: (yıl, brüt asgari ücret, günlük asgari ücret desteği TL, desteğin uygulandığı belge türleri)
YIL_PARAMETRELERI = [
    (2025, 26005.50, 33.33, "01"),     # 2025 asgari ücret desteği aylık 1.000 TL (30 gün)
    (2026, 33030.00, 42.33, "01"),     # 2026: geçici md. 112, prim günü × 42,33 TL
]
# Açıklanan brüt asgari ücret (karar 24.12.2026): 2027 – brüt 42.966,00, net 36.521,10. Tabloda o yılın satırı yokken kullanılır; o yılın günlük
# desteği, işveren oranları belli olmadığından satır tabloya yazılmaz, “yılın parametreleri girilmemiş” uyarısı sürer. Planlamanın neti
# (planlama/web/defaults_state.json asgOcak1) bununla tutmazsa build_html.py durur.
ACIKLANAN_ASGARI = {2027: 42966.00}
# Prime esas kazanç üst sınırı (SGK tavanı) = brüt asgari ücret × kat: 2025 ve öncesi 7,5; 2026 ve sonrası 9 (SGK Genelgesi 2026/2).
# Personel › Ayarlar › Yıl parametreleri tablosunda yıl başına değiştirilir; elle yazılan kat `ayar` tablosunda durur.
SGK_TAVAN_KATLARI = [(2025, 7.5), (2026, 9.0)]
SGK_TAVAN_AYAR = "sgk_tavan_kat|"
ORAN_SURUMU = "2026-1"
ORAN_YOK = "*"   # tabloda olmayan belge türü / kanun için kullanılan satır anahtarı


# ---------------------------------------------------------------- yardımcılar
def _tr_kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def _tr_buyuk_ilk(s):
    if not s:
        return s
    ilk = {"i": "İ", "ı": "I"}.get(s[0], s[0].upper())
    return ilk + s[1:]


def kisalt(ad):
    """'ÖRNEK KİŞİ SOYAD' → 'Örn.. Kiş.. Soy..' (her kelimenin ilk üç harfi; kısa kelime olduğu gibi)."""
    parcalar = []
    for k in str(ad or "").split():
        k = _tr_kucuk(k)
        parcalar.append(_tr_buyuk_ilk(k[:3]) + (".." if len(k) > 3 else ""))
    return " ".join(parcalar)


class BeyannameHatasi(ValueError):
    pass


BOZUK_DOSYA = "Beyanname dosyası okunamadı (bozuk, yarım ya da beyanname XML'i değil). Dosyayı GİB'den / mali müşavirden yeniden alın."


def _sayi_coz(metin):
    """Tutar metni → sayı. Ondalık ayracı nokta ya da virgül olabilir ("50000.75", "50000,75"); ikisi birlikteyse sondaki
    ondalıktır ("50.000,75"). Sayı değilse ValueError."""
    m = str(metin).strip().replace("\xa0", "").replace(" ", "")
    if "," in m and "." in m:
        m = m.replace(".", "").replace(",", ".") if m.rfind(",") > m.rfind(".") else m.replace(",", "")
    elif m.count(",") == 1:
        m = m.replace(",", ".")
    deger = float(m)
    if deger != deger or deger in (float("inf"), float("-inf")):
        raise ValueError(metin)
    return deger


def _f(e, yol):
    """Sayı alanı; alan yok / boşsa 0. Okunamayan tutar SESSİZCE 0 sayılmaz (28.11.2026: virgüllü tutarlar 0 okunuyor,
    personel gideri eksik çıkıyordu): dosya reddedilir."""
    v = e.findtext(yol)
    if v is None or not v.strip():
        return 0.0
    try:
        return _sayi_coz(v)
    except ValueError:
        raise BeyannameHatasi(f"Beyannamedeki bir tutar okunamadı ({yol.split('/')[-1]}: “{v.strip()[:20]}”). Dosya yüklenmedi; "
                              "mali müşavirinizden dosyayı yeniden isteyin.") from None


def _t(e, yol):
    v = e.findtext(yol)
    return v.strip() if v else ""


def onerilen_grup(meslek_kodu):
    """Meslek kodundan grup önerisi: 23xx öğretmen → Eğitim; 1, 2 (öğretmen dışı), 3, 4 →
    İdari; 5, 9 → Destek; diğerleri İdari."""
    k = str(meslek_kodu or "")
    if k.startswith("23"):
        return "Eğitim"
    if k[:1] in ("5", "6", "7", "8", "9"):
        return "Destek"
    return "İdari"


# ---------------------------------------------------------------- meslek kodu → meslek adı, görev / branş
# Resmî meslek kodu listesi (ISCO-08 tabanlı “Meslek Adı ve Kodları”, TÜRMOB yayını; 7.190 kod) programın içindedir:
# sablon\meslek_kodlari.json {"2341.04": "Sınıf Öğretmeni", …}. Program bunun için internete bağlanmaz.
MESLEK_DOSYASI = Path(__file__).parent / "sablon" / "meslek_kodlari.json"
_MESLEK_ADLARI = None


def meslek_kodu_duzelt(kod):
    """'2341.4' → '2341.04', '234104' → '2341.04'; başka biçim olduğu gibi (boşluksuz)."""
    k = str(kod or "").strip()
    m = re.fullmatch(r"(\d{4})[.,]?(\d{1,2})", k)
    return f"{m.group(1)}.{int(m.group(2)):02d}" if m else k


def meslek_adlari():
    """{kod: resmî meslek adı} – ilk istekte bir kez okunur. Dosya yoksa / bozuksa boş sözlük (program çalışmaya devam eder)."""
    global _MESLEK_ADLARI
    if _MESLEK_ADLARI is None:
        try:
            with open(MESLEK_DOSYASI, encoding="utf-8") as f:
                veri = json.load(f)
            _MESLEK_ADLARI = {str(k): str(v) for k, v in veri.items()} if isinstance(veri, dict) else {}
        except (OSError, ValueError):
            _MESLEK_ADLARI = {}
    return _MESLEK_ADLARI


def meslek_adi(kod):
    """Meslek kodunun resmî adı; listede yoksa None."""
    return meslek_adlari().get(meslek_kodu_duzelt(kod))


# Planlamadaki (Kayıt Ücreti Planlama › Norm Kadro) varsayılan görev / branş adları ve grupları. Kaynak:
# planlama\web\defaults_state.json norm.gorevler (program klasöründe o dosya yoktur; test ikisinin aynı olduğunu denetler).
GOREVLER = [
    ("Okul Müdürü", "İdari"), ("Müdür Yardımcısı", "İdari"), ("Kurumsal İletişim Sorumlusu", "İdari"),
    ("Destek Hizmetleri Sorumlusu", "İdari"), ("Mali İşler Sorumlusu", "İdari"), ("İnsan Kaynakları Sorumlusu", "İdari"),
    ("D. Eğitimi Öğretmeni Erkek", "Eğitim"), ("D. Eğitimi Öğretmeni Hanım", "Eğitim"), ("Anasınıfı Öğretmeni", "Eğitim"),
    ("Sınıf Öğretmeni", "Eğitim"), ("Rehber Öğretmen", "Eğitim"), ("Türkçe Öğretmeni", "Eğitim"), ("Matematik Öğretmeni", "Eğitim"),
    ("Fen Bilimleri Öğretmeni", "Eğitim"), ("Sosyal Bilgiler Öğretmeni", "Eğitim"), ("İngilizce Öğretmeni Native", "Eğitim"),
    ("İngilizce Öğretmeni Türk", "Eğitim"), ("İkinci Yabancı Dil Öğretmeni", "Eğitim"), ("Beden Eğitimi Öğretmeni", "Eğitim"),
    ("Görsel Sanatlar Öğretmeni", "Eğitim"), ("Bilişim Teknolojileri Öğretmeni", "Eğitim"), ("Akıl ve Zeka Oyunları Öğretmeni", "Eğitim"),
    ("Drama Öğretmeni", "Eğitim"), ("Diğer Kulüp ve Atölye Öğretmeni", "Eğitim"), ("Stajyer Öğretmen", "Eğitim"),
    ("Yardımcı Öğretmen", "Eğitim"), ("Mali İşler Personeli", "Destek"), ("Kurumsal İletişim Personeli", "Destek"),
    ("Danışma Personeli / Sekreter", "Destek"), ("Öğrenci İşleri / Memur", "Destek"), ("İT Personeli", "Destek"),
    ("Teknik Personel", "Destek"), ("Hizmetli / Temizlik Personeli", "Destek"), ("Güvenlik (Gündüz) Personeli", "Destek"),
    ("Güvenlik (Gece) Personeli", "Destek"), ("Hemşire", "Destek"), ("Çay Ocağı Personeli", "Destek"), ("Kantin Personeli", "Destek"),
    ("Bahçıvan", "Destek"), ("Şoför", "Destek"), ("Öğrenci Servis Rehberi (Hostes)", "Destek"), ("Aşçı", "Destek"),
    ("Aşçı Yardımcısı", "Destek"), ("Bulaşık Personeli", "Destek"), ("Yemekhane Personeli", "Destek"),
]
GOREV_ADLARI = [a for a, _ in GOREVLER]
# D. Eğitimi yazımı (karar 15.12.2026): önceki adla saklanmış seçimler (meslek_gorev) ve yüklenmiş planların görev adları OKUNURKEN yeni
# ada çevrilir; veritabanındaki kayıt değişmez (yapı adımı gerekmez, önceki sürüme dönüş bozulmaz). Planlamadaki DE_AD_CEVIRI ile aynı tablo.
ESKI_GOREV_ADLARI = {"Değerler Eğitimi Öğretmeni Erkek": "D. Eğitimi Öğretmeni Erkek", "Değerler Eğitimi Öğretmeni Hanım": "D. Eğitimi Öğretmeni Hanım"}

# Görev / branş önerisi kodun RESMÎ ADINDAN çıkarılır (kod numarasından tahmin edilmez). Kural satırı:
#   (görev, birim grup önekleri (kodun ilk dört hanesi), adda geçmesi gereken ifadelerden biri, adda geçmemesi gerekenler)
# İfadeler Türkçe küçük harfe çevrilmiş adda aranır (_tr_kucuk; düz lower() İ / I harflerini bozar). Sıra önemlidir: ilk uyan
# kural geçerlidir. Yalnız adı görevi AÇIKÇA söyleyen kodlar eşlenir; emin olunmayanlar boş kalır, kullanıcı bir kez seçer.
# Bilerek BOŞ bırakılanlar: Din Kültürü ve Ahlak Bilgisi (planda “D. Eğitimi” Erkek / Hanım diye iki görev var), müzik,
# özel eğitim, meslek dersi öğretmenleri, “Diğer …” öğretmen kodları (2330.04, 2330.12, 2359.02), psikolog, anaokulu müdürü.
# Güvenlik görevlisi adları gündüz, “bekçi” gece güvenliğine önerilir (ad vardiyayı söylemez; gerekirse kullanıcı değiştirir).
ONERI_KURALLARI = [
    # --- yönetim
    ("Okul Müdürü", ("1345",), ("okul müdürü", "kurum müdürü"), ()),                      # 1345.02, 1345.03
    ("Müdür Yardımcısı", ("1345", "1213"), ("müdür yardımcısı",), ()),                    # 1345.05 (anaokulu), 1213.23
    ("Mali İşler Sorumlusu", ("1211",), ("muhasebe müdürü", "muhasebe ve finansman müdürü"), ()),      # 1211.06, 1211.14
    ("İnsan Kaynakları Sorumlusu", ("1212", "3341"), ("insan kaynakları müdürü", "insan kaynakları şefi"), ("yardımcı",)),
    # --- öğretmenler
    ("Sınıf Öğretmeni", ("2341",), ("sınıf öğretmen",), ()),                              # 2341.04, 2341.03
    ("Anasınıfı Öğretmeni", ("2342",), ("okul öncesi öğretmen",), ()),                    # 2342.01, 2342.02
    ("Türkçe Öğretmeni", ("2341", "2330"), ("türkçe öğretmeni", "türk dili ve edebiyat"), ()),          # 2341.02, 2330.05
    ("Matematik Öğretmeni", ("2341", "2330"), ("matematik öğretmeni",), ()),              # 2341.05, 2330.10
    ("Fen Bilimleri Öğretmeni", ("2330",), ("fen bilgisi", "fizik öğretmeni", "kimya öğretmeni", "biyoloji öğretmeni"), ()),
    ("Sosyal Bilgiler Öğretmeni", ("2341", "2320", "2330"), ("sosyal bilgiler öğretmeni", "tarih öğretmeni", "coğrafya öğretmeni"),
     ("sanat tarihi",)),                                                                  # 2341.01, 2320.74, 2330.14, 2330.03
    ("İngilizce Öğretmeni Türk", ("2353", "2330"), ("ingilizce öğretmeni", "yabancı dil öğretmeni"), ()),   # 2353.08, 2330.15
    ("İkinci Yabancı Dil Öğretmeni", ("2353",),
     ("almanca", "fransızca", "ispanyolca", "italyanca", "rusça", "arapça", "çince", "japonca", "korece", "farsça", "yunanca",
      "bulgarca", "macarca", "hollandaca", "lehçe", "urduca", "hintçe"), ()),
    ("Beden Eğitimi Öğretmeni", ("2330",), ("beden eğitimi",), ()),                       # 2330.01
    ("Görsel Sanatlar Öğretmeni", ("2320", "2321", "2355"), ("resim-iş öğretmeni", "plastik sanatlar öğretmeni", "resim öğretmeni"),
     ("teknik resim",)),                                                                                 # 2320.68, 2321.33, 2355.05
    ("Bilişim Teknolojileri Öğretmeni", ("2320", "2321"), ("bilişim teknolojileri öğretmeni", "bilgisayar öğretmeni",
                                                           "bilişim teknolojileri formatör öğretmeni"), ()),   # 2321.04, 2320.09, 2320.62
    ("Rehber Öğretmen", ("2359",), ("rehber öğretmen",), ()),                             # 2359.03
    ("Drama Öğretmeni", ("2355",), ("drama öğretmeni",), ()),                             # 2355.02
    ("Akıl ve Zeka Oyunları Öğretmeni", ("3422",), ("zeka oyunları eğitmeni",), ()),      # 3422.72
    ("Yardımcı Öğretmen", ("5312",), ("erken çocuklukta öğretmen yardımcısı",), ()),      # 5312.02
    # --- destek
    ("Hemşire", ("2221",), ("hemşire",), ()),                                             # 2221 birim grubundaki bütün hemşire adları
    ("Mali İşler Personeli", ("2411", "4311", "3313"), ("muhasebeci", "muhasebe"), ("şef", "murakıp", "standardı", "otel", "medikal", "serbest", "yönetim muhasebecisi", "bilgi sistemleri")),
    ("Kurumsal İletişim Personeli", ("2432",), ("halkla ilişkiler görevlisi", "halkla ilişkiler ve tanıtım"), ("müşavir",)),
    ("Danışma Personeli / Sekreter", ("4120", "4229", "3343"), ("sekreter", "danışma memuru"), ("order taker",)),
    ("Öğrenci İşleri / Memur", ("4110",), ("memur (okul)", "büro memuru (genel)"), ()),   # 4110.07, 4110.03
    ("İT Personeli", ("3512", "3513", "2514"), ("bilgi işlem destek", "bilgisayar teknisyeni", "bilişim teknolojileri teknisyeni",
                                                "bilgisayar teknik servisçisi"), ()),
    ("Teknik Personel", ("5153", "7411", "3113", "3119"), ("bina bakımcısı", "elektrikçi (genel)", "elektrik teknisyeni",
                                                           "diğer teknisyen ve teknikerler"), ("yüksek voltaj",)),
    ("Hizmetli / Temizlik Personeli", ("9112", "9622", "5151"), ("hizmetli", "temizlik görevlisi", "temizleme görevlisi",
                                                                 "temizleyiciler", "beden işçisi (temizlik)", "temizlik şefi"),
     ("hastane", "tren", "uçak", "otel", "laboratuvar")),
    ("Güvenlik (Gece) Personeli", ("5414",), ("bekçi",), ("inşaat",)),                    # 5414.13
    ("Güvenlik (Gündüz) Personeli", ("5414",), ("güvenlik görevlisi", "özel güvenlik"), ("hastane", "tren", "banka", "kayak")),
    ("Çay Ocağı Personeli", ("9412", "5131"), ("çaycı", "çay servis elemanı"), ()),
    ("Kantin Personeli", ("5131",), ("kantin",), ()),                                     # 5131.04, 5131.08
    ("Bahçıvan", ("6113",), ("bahçıvan", "bahçe bakım elemanı"), ("çiftçi", "diğer")),    # 6113.10, 6113.07, 6113.22
    ("Öğrenci Servis Rehberi (Hostes)", ("5112",), ("servis rehberi (okul)",), ()),       # 5112.07
    ("Şoför", ("8322", "8331"), ("şoför", "sürücü"), ("taksi", "ambulans", "panzer", "metrobüs", "tramvay")),
    ("Aşçı Yardımcısı", ("5120", "9412"), ("aşçı yardımcısı", "aşçı yamağı"), ()),        # 5120.22, 9412.01
    ("Aşçı", ("5120",), ("aşçı",), ("gemi",)),
    ("Bulaşık Personeli", ("9412",), ("bulaşıkçı",), ()),                                 # 9412.04, 9412.07
    ("Yemekhane Personeli", ("9412",), ("yemekhane", "yemek dağıtım elemanı"), ()),       # 9412.09, 9412.10, 9412.05
]


def onerilen_gorev(meslek_kodu):
    """Meslek kodunun resmî adından görev / branş önerisi (GOREV_ADLARI'ndan biri) ya da None.
    Kod listede yoksa ya da adı bir görevi açıkça söylemiyorsa None: tahmin yürütülmez, kullanıcı seçer."""
    kod = meslek_kodu_duzelt(meslek_kodu)
    ad = meslek_adlari().get(kod)
    if not ad:
        return None
    kucuk = " ".join(_tr_kucuk(ad).split())
    for gorev, onekler, icerir, icermez in ONERI_KURALLARI:
        if kod[:4] in onekler and any(i in kucuk for i in icerir) and not any(i in kucuk for i in icermez):
            return gorev
    return None


def oneri_tablosu():
    """Listedeki bütün kodlar için öneriler: {kod: (resmî ad, görev)} – belge ve test için."""
    return {k: (a, g) for k, a in sorted(meslek_adlari().items()) if (g := onerilen_gorev(k))}


def dosya_etiketi(yil, ay):
    """Beyannamenin kayıtta görünen adı. Yüklenen dosyanın ADI SAKLANMAZ: mali müşavirin verdiği ad TC kimlik no ya da kişi adı
    içerebilir (28.11.2026). Yalnız dönem + beyanname türü yazılır."""
    return f"{int(yil):04d}-{int(ay):02d} MUHSGK"


# ---------------------------------------------------------------- okuma
def oku(icerik, dosya_adi=""):
    """XML bayt / metin → beyanname sözlüğü (kimlik numarası ve tam ad İÇERMEZ).

    {vkn, unvan, yil, ay, matrah [{kod, gayrisafi, kesinti}], odemeler [{kod, gayrisafi, kesinti, tarih}],
     damga, calisanlar [{kisi, isyeri, belge, kanun, ad, gun, ucret, ikramiye, meslek, giris, cikis, cikis_neden,
                        eksik_gun, eksik_neden, gv_matrah, gv_kesinti, dv_kesinti, hizmet_yil, hizmet_ay}],
     isyerleri {sira_no: kayıt sayısı}, kisi_sayisi, dosya (güvenli etiket – dosyanın adı değil),
     atlanan {belge mahiyeti: kayıt sayısı} (asıl “A” olmayan – ek / iptal – çalışan kayıtları; listeye ALINMAZ, ekranda bildirilir)}
    dosya_adi yalnız çağıranın ekranda göstermesi içindir; sonuca ve veri tabanına yazılmaz."""
    try:
        kok = ET.fromstring(icerik if isinstance(icerik, bytes) else icerik.encode("utf-8"))
    except ET.ParseError as e:
        import sys                       # teknik ayrıntı yalnız program günlüğüne (konsol); ekranda yalnız Türkçe ileti (12.12.2026)
        print(f"muhtasar.oku: XML ayrıştırılamadı: {e}", file=sys.stderr)
        raise BeyannameHatasi(BOZUK_DOSYA) from None
    if kok.tag != "beyanname" or not str(kok.get("kodVer", "")).startswith("MUHSGK"):
        raise BeyannameHatasi("Bu dosya Muhtasar ve Prim Hizmet Beyannamesi (MUHSGK) XML'i değil.")
    try:
        yil, ay = int(_t(kok, "genel/idari/donem/yil")), int(_t(kok, "genel/idari/donem/ay"))
    except ValueError:
        raise BeyannameHatasi("Beyannamenin dönemi (yıl / ay) okunamadı.")
    sonuc = {
        "vkn": _t(kok, "genel/mukellef/vergiNo"),
        "unvan": (_t(kok, "genel/mukellef/soyadi") + " " + _t(kok, "genel/mukellef/adi")).strip(),
        "yil": yil, "ay": ay, "dosya": dosya_etiketi(yil, ay),
        "matrah": [{"kod": _t(m, "turKodu"), "gayrisafi": _f(m, "gayrisafiTutar"), "kesinti": _f(m, "kesintiTutari")}
                   for m in kok.iter("matrahBildirimi")],
        "damga": _f(kok, "ozel/damgaVergileri/tevkifatDamgaVergisi"),
        "odemeler": [],
        "calisanlar": [],
        "atlanan": {},
    }
    for o in kok.iter("odemeBildirimi"):        # ad, adres, kimlik numarası OKUNMAZ
        t = _t(o, "odemeTarih")
        tarih = f"{t[4:8]}-{t[2:4]}-{t[0:2]}" if len(t) == 8 and t.isdigit() else None
        sonuc["odemeler"].append({"kod": _t(o, "turKodu"), "gayrisafi": _f(o, "gayrisafiTutar"),
                                  "kesinti": _f(o, "kesintiTutari"), "tarih": tarih})
    kisi_no = {}                                # tc kimlik no → dosya içi sıra (yalnız bellekte)
    for c in kok.iter("sgkCalisanBilgisi"):
        mahiyet = _t(c, "belgeMahiyet").upper()
        if mahiyet and mahiyet != "A":        # ek (E) / iptal (İ) belge kaydı: asıl kayıtla toplanırsa ücret yanlış çıkar
            sonuc["atlanan"][mahiyet] = sonuc["atlanan"].get(mahiyet, 0) + 1
            continue
        tc = _t(c, "tckno") or _t(c, "sigortaliSicil") or f"_{len(kisi_no)}"
        no = kisi_no.setdefault(tc, len(kisi_no) + 1)

        def gun_ay(g, a, _c=c):
            gg, aa = _t(_c, g), _t(_c, a)
            return f"{gg.zfill(2)}.{aa.zfill(2)}" if gg and aa else None
        sonuc["calisanlar"].append({
            "kisi": no, "isyeri": _t(c, "isyeriSiraNo"), "belge": _t(c, "belgeTuru"), "kanun": _t(c, "kanun"),
            "ad": kisalt(_t(c, "ad") + " " + _t(c, "soyad")),
            "gun": int(_f(c, "gun")), "ucret": _f(c, "hakEdilenUcret"), "ikramiye": _f(c, "primIkramiye"),
            "meslek": _t(c, "meslekKod"),
            "giris": gun_ay("iseGirisGun", "iseGirisAy"), "cikis": gun_ay("istenCikisGun", "istenCikisAy"),
            "cikis_neden": _t(c, "istenCikisNedeni") or None,
            "eksik_gun": int(_f(c, "eksikGunSayisi")), "eksik_neden": _t(c, "eksikGunNedeni") or None,
            "gv_matrah": _f(c, "ilgiliDonemGvMatrah"), "gv_kesinti": _f(c, "gvKesinti"), "dv_kesinti": _f(c, "damgaVKesinti"),
            "hizmet_yil": int(_f(c, "hizmetYil")) or yil, "hizmet_ay": int(_f(c, "hizmetAy")) or ay,
        })
    del kisi_no
    sonuc["kisi_sayisi"] = len({c["kisi"] for c in sonuc["calisanlar"]})
    isy = {}
    for c in sonuc["calisanlar"]:
        isy[c["isyeri"]] = isy.get(c["isyeri"], 0) + 1
    sonuc["isyerleri"] = isy
    return sonuc


def denetle(b):
    """Beyannamenin kendi toplamlarıyla çalışan kayıtları tutuyor mu? [(kontrol, beklenen, bulunan, tamam)]"""
    sonuc = []
    gv = sum(m["kesinti"] for m in b["matrah"] if m["kod"] in ("011", "012"))
    sonuc.append(("Gelir vergisi kesintisi (011 + 012)", gv, sum(c["gv_kesinti"] for c in b["calisanlar"])))
    sonuc.append(("Damga vergisi", b["damga"], sum(c["dv_kesinti"] for c in b["calisanlar"])))
    sonuc = [(a, x, y, abs(x - y) < 0.05) for a, x, y in sonuc]
    # Kaba sağlama (28.11.2026): çalışan kayıtlarındaki ücret + ek ödeme (prime esas kazanç) beyannamenin brüt ücretini
    # (011 + 012) aşamaz; SGK'dan istisna ödemeler ve tavan nedeniyle bir miktar altında kalabilir. Çok farklıysa tutarlar yanlış
    # okunmuş ya da dosya eksik olabilir.
    brut = sum(m["gayrisafi"] for m in b["matrah"] if m["kod"] in ("011", "012"))
    pek = sum(c["ucret"] + c["ikramiye"] for c in b["calisanlar"])
    if brut or pek:
        sonuc.append(("Brüt ücret (011 + 012) ↔ çalışan ücretleri toplamı (kaba sağlama)", brut, pek,
                      bool(brut) and UCRET_ALT_ORAN * brut <= pek <= UCRET_UST_ORAN * brut + 1.0))
    return sonuc


UCRET_ALT_ORAN, UCRET_UST_ORAN = 0.60, 1.01      # çalışan ücretleri toplamı ÷ brüt ücret (011 + 012) için kabul aralığı


def atlanan_ozeti(b):
    """Asıl olmayan (ek / iptal) çalışan kayıtları için ekranda gösterilecek uyarı ya da None."""
    a = b.get("atlanan") or {}
    if not a:
        return None
    ad = {"E": "ek", "İ": "iptal", "I": "iptal"}
    return (f"{sum(a.values())} çalışan kaydı asıl belge değil (" + ", ".join(f"{n} {ad.get(k, k)}" for k, n in sorted(a.items()))
            + "); bu kayıtlar EKLENMEDİ. Ek ya da iptal belgesi varsa mali müşavirinizden dönemin güncel (asıl) beyannamesini isteyin.")


# ---------------------------------------------------------------- ayar tabloları
def hazirla(con):
    """Başlangıç tablolarını doldurur. Oran tablosu eski yapıdaysa (yıl sütunu yok) ya da taslak sürümdeyse
    mevzuata göre yeniden kurulur (kullanıcının sonradan düzelttiği tablo korunur: sürüm ayarı aynıysa dokunulmaz)."""
    con.executemany("INSERT OR IGNORE INTO odeme_kodlari (kod, ad, sinif) VALUES (?, ?, ?)", ODEME_KODLARI)
    sutunlar = [r[1] for r in con.execute("PRAGMA table_info(isveren_oranlari)")]
    surum = con.execute("SELECT deger FROM ayar WHERE anahtar = 'isveren_oran_surumu'").fetchone()
    if "yil" not in sutunlar or not surum:
        con.execute("DROP TABLE IF EXISTS isveren_oranlari")
        con.execute("CREATE TABLE isveren_oranlari (yil INTEGER, belge TEXT, kanun TEXT, oran REAL, asgari_destek REAL, "
                    "aciklama TEXT, PRIMARY KEY (yil, belge, kanun))")
        con.execute("DROP TABLE IF EXISTS yil_parametreleri")
        con.execute("CREATE TABLE yil_parametreleri (yil INTEGER PRIMARY KEY, asgari_brut REAL, gunluk_destek REAL, destek_belge TEXT)")
        con.executemany("INSERT INTO isveren_oranlari VALUES (?, ?, ?, ?, ?, ?)", ISVEREN_ORANLARI)
        con.executemany("INSERT INTO yil_parametreleri VALUES (?, ?, ?, ?)", YIL_PARAMETRELERI)
        con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('isveren_oran_surumu', ?)", [ORAN_SURUMU])
        con.execute("DELETE FROM ayar WHERE anahtar = 'isveren_oran_teyit'")
    con.commit()


def oranlar(con):
    """{(yıl, belge, kanun): (oran, asgari ücret üzerinden destek oranı)}"""
    hazirla(con)
    return {(y, b, k): (o, d or 0.0) for y, b, k, o, d in con.execute("SELECT yil, belge, kanun, oran, asgari_destek FROM isveren_oranlari")}


def yil_parametreleri(con):
    """{yıl: (brüt asgari ücret, günlük destek, desteğin uygulandığı belge türleri kümesi, SGK tavanı katı)}"""
    hazirla(con)
    kat = sgk_tavan_katlari(con)
    par = {y: (a or 0.0, g or 0.0, {x.strip() for x in str(b or "").split(",") if x.strip()}, kat.get(int(y)) or sgk_tavan_kati(y))
           for y, a, g, b in con.execute("SELECT yil, asgari_brut, gunluk_destek, destek_belge FROM yil_parametreleri")}
    for y, brut in ACIKLANAN_ASGARI.items():           # tabloda satır yoksa: açıklanan brüt + en yakın önceki yılın günlük desteği
        onceki = [k for k in par if k < y]
        if y not in par and onceki:
            _, g, b, _ = par[max(onceki)]
            par[y] = (brut, g, b, kat.get(y) or sgk_tavan_kati(y))
    return par


def sgk_tavan_kati(yil):
    """Yılın mevzuattaki SGK tavanı katı (2025 ve öncesi 7,5; 2026 ve sonrası 9)."""
    return next((k for y, k in reversed(SGK_TAVAN_KATLARI) if int(yil) >= y), SGK_TAVAN_KATLARI[0][1])


def sgk_tavan_katlari(con):
    """Elle değiştirilmiş SGK tavanı katları: {yıl: kat}."""
    sonuc = {}
    for a, d in con.execute("SELECT anahtar, deger FROM ayar WHERE anahtar LIKE ?", [SGK_TAVAN_AYAR + "%"]):
        try:
            if float(d) > 0:
                sonuc[int(a[len(SGK_TAVAN_AYAR):])] = float(d)
        except (TypeError, ValueError):
            continue
    return sonuc


def sgk_tavan_yaz(con, katlar):
    """{yıl: kat} – mevzuattakiyle aynı (ya da boş) kat saklanmaz. Commit etmez."""
    once = {y: sgk_tavan_kati(y) for y in map(int, katlar)} | sgk_tavan_katlari(con)
    con.execute("DELETE FROM ayar WHERE anahtar LIKE ?", [SGK_TAVAN_AYAR + "%"])
    con.executemany("INSERT INTO ayar (anahtar, deger) VALUES (?, ?)",
                    [(f"{SGK_TAVAN_AYAR}{int(y)}", str(float(k))) for y, k in katlar.items() if k and float(k) > 0 and float(k) != sgk_tavan_kati(y)])
    sonra = sgk_tavan_katlari(con)
    import veritabani as vt
    yaz = lambda v: f"{v:g}".replace(".", ",") + " kat"          # noqa: E731
    for y in sorted(once):
        if once[y] != sonra.get(y, sgk_tavan_kati(y)):
            vt.gunluk(con, "SGK tavanı", str(y), yaz(once[y]), yaz(sonra.get(y, sgk_tavan_kati(y))), commit=False)


def eksik_parametre_yillari(con):
    """07.12.2026: beyannamesi yüklü olup Yıl parametreleri tablosunda satırı OLMAYAN yıllar
    [(yıl, yerine kullanılan yıl | None)]. Böyle bir yılda asgari ücret, SGK tavanı ve asgari ücret desteği sessizce önceki yılınkiyle
    hesaplanıyordu; ekran bunu uyarıyla söyler ve Personel › Ayarlar'a yönlendirir."""
    hazirla(con)
    par = {y for (y,) in con.execute("SELECT yil FROM yil_parametreleri")}           # yalnız girilmiş satırlar (açıklanan asgari ücret satır sayılmaz)
    try:
        yillar = sorted({int(y) for (y,) in con.execute("SELECT DISTINCT hizmet_yil FROM muhtasar_calisan WHERE hizmet_yil > 0")})
    except Exception:          # noqa: BLE001 – personel tablosu yoksa (beyanname hiç yüklenmemiş) eksik yıl yok
        return []
    return [(y, _yakin_yil(sorted(par), y)) for y in yillar if y not in par]


def _yakin_yil(yillar, yil):
    """Tablodaki o yıl; yoksa en yakın önceki; o da yoksa en eski yıl."""
    onceki = [y for y in yillar if y <= yil]
    return max(onceki) if onceki else (min(yillar) if yillar else None)


def oran_bul(tablo, yil, belge, kanun):
    """(oran, asgari destek oranı): yıl (en yakın önceki) + belge + kanun; yoksa belge + '00000'; yoksa '01' + '00000'."""
    y = _yakin_yil(sorted({k[0] for k in tablo}), yil)
    for anahtar in ((y, belge, kanun), (y, belge, "00000"), (y, "01", "00000")):
        if anahtar in tablo:
            return tablo[anahtar]
    return 0.0, 0.0


def isveren_payi(pek, gun, yil, belge, kanun, tablo, parametre):
    """Bir kişi kaydının işveren payı (asgari ücret desteği sonrası; tek kişide eksi olabilir)."""
    oran, destek = oran_bul(tablo, yil, belge, kanun)
    y = _yakin_yil(sorted(parametre), yil)
    asgari, gunluk, belgeler = parametre.get(y, (0.0, 0.0, set()))[:3]
    # asgari ücret üzerinden teşvik kişinin işveren payını en çok sıfırlar; günlük asgari ücret desteği ise işverenin toplam
    # prim borcundan düşülen bir destektir, kişi tutarını eksiye indirebilir (toplamda doğru sonuç verir)
    return max(0.0, pek * oran - asgari * min(gun, 30) / 30 * destek) - (gunluk * gun if belge in belgeler else 0.0)


def oranlar_teyitli(con):
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = 'isveren_oran_teyit'").fetchone()
    return bool(r and r[0])


def odeme_kodlari(con):
    hazirla(con)
    return {k: (a, s) for k, a, s in con.execute("SELECT kod, ad, sinif FROM odeme_kodlari")}


def isyeri_esleme(con):
    return dict(con.execute("SELECT isyeri, birim FROM isyeri_sube"))


# ---------------------------------------------------------------- kişi → şube (17.12.2026)
# Kurumun bütün şubeleri tek SGK işyeriyle beyan ediliyorsa işyeri → şube eşlemesi bütün personeli tek şubeye yazar. Kişi bazında şube
# ataması bunu düzeltir. KALICI ANAHTAR: kısaltılmış ad + meslek kodu ("Örn.. Kiş..|2341.04"). TC / sicil no ya da onlardan türetilmiş
# bir özet KULLANILMAZ (türevi de saklanmaz – 11 haneli sayı tuzlu özetten bile denenerek bulunur). Anahtar zaten
# kayıtlı sütunlardan çıktığı için eski beyanname satırları da atamaya göre güncellenir. Aynı kısaltılmış ad ve meslek kodundaki iki
# kişi tek satırda görünür, birlikte atanır (ekranda sayısı yazar).
KISI_SUBE_TABLOSU = "CREATE TABLE IF NOT EXISTS kisi_sube (anahtar TEXT PRIMARY KEY, birim TEXT NOT NULL)"


def kisi_anahtari(ad, meslek):
    return f"{ad or ''}|{meslek or ''}"


def kisi_sube_esleme(con):
    """Kullanıcının kişi bazında seçtiği şubeler: {anahtar: şube}."""
    try:
        return dict(con.execute("SELECT anahtar, birim FROM kisi_sube"))
    except Exception:          # noqa: BLE001 – tablo yoksa (çok eski veritabanı) atama yok
        return {}


def birimleri_uygula(con, commit=True):
    """Bütün çalışan satırlarının şubesini yeniden yazar: kişinin atanmış şubesi, yoksa işyerinin şubesi (işyeri eşlenmemişse satır
    olduğu gibi kalır). Maliyet hesabı (işveren payı, teşvik, istisna / tazminat payı) satır bazında olduğu için değişmez; yalnız
    maliyetin yazıldığı şube değişir. Dönen: değişen satır sayısı."""
    isy, ks = isyeri_esleme(con), kisi_sube_esleme(con)
    degisen = []
    for rid, ad, meslek, isyeri, birim in con.execute("SELECT rowid, ad, meslek, isyeri, birim FROM muhtasar_calisan").fetchall():
        hedef = ks.get(kisi_anahtari(ad, meslek)) or isy.get(isyeri) or birim
        if hedef != birim:
            degisen.append((hedef, rid))
    con.executemany("UPDATE muhtasar_calisan SET birim = ? WHERE rowid = ?", degisen)
    if commit:
        con.commit()
    return len(degisen)


def kisi_sube_yaz(con, secimler):
    """secimler: {anahtar: şube | None}. None / boş ya da işyerinin şubesiyle aynı seçim atamayı kaldırır (kişi işyerinin şubesini
    izler); farklı şube saklanır ve sonraki her beyannamede aynı kişiye kendiliğinden uygulanır. Listede olmayan kişilere dokunulmaz.
    Dönen: değişen çalışan satırı sayısı."""
    kisiler = {r["anahtar"]: r for r in kisi_listesi(con).to_dict("records")}
    varsayilan = {a: r["varsayilan"] for a, r in kisiler.items()}
    once = kisi_sube_esleme(con)
    for anahtar, birim in secimler.items():
        birim = (birim or "").strip() if isinstance(birim, str) else None
        if not birim or birim == varsayilan.get(anahtar):
            con.execute("DELETE FROM kisi_sube WHERE anahtar = ?", [anahtar])
        else:
            con.execute("INSERT OR REPLACE INTO kisi_sube (anahtar, birim) VALUES (?, ?)", [anahtar, birim])
    sonra = kisi_sube_esleme(con)
    import veritabani as vt
    for anahtar in secimler:            # günlükte kısaltılmış ad (programda saklanan hâli)
        if once.get(anahtar) != sonra.get(anahtar):
            isyeri = varsayilan.get(anahtar) or "işyerinin şubesi"
            vt.gunluk(con, "Personelin şubesi", (kisiler.get(anahtar) or {}).get("ad") or "kişi", once.get(anahtar) or isyeri, sonra.get(anahtar) or isyeri, commit=False)
    return birimleri_uygula(con)


def sube_hedefleri(con, kurumlar=()):
    """Kişi → şube hedef listesi (17.12.2026): bütün kurum / şube adları – şube tanımları (Veri › Kurum bilgileri › Şubeler),
    personelin bugünkü birimleri ve fatura birimleri (kurumlar). "Şubesi belirsiz" adlar listelenmez."""
    import sube as sb
    adlar = set(kurumlar or ())
    for sorgu in ("SELECT DISTINCT sube FROM sube_kurallari WHERE sube IS NOT NULL AND sube <> ''",
                  "SELECT DISTINCT birim FROM muhtasar_calisan WHERE birim IS NOT NULL AND birim <> ''"):
        try:
            adlar |= {r[0] for r in con.execute(sorgu)}
        except Exception:          # noqa: BLE001 – tablo yoksa (eski / boş veritabanı)
            pass
    return sorted(a for a in adlar if a and not str(a).startswith(sb.BELIRSIZ_ONEK))


def kisi_listesi(con):
    """Beyannamelerde geçen kişiler (kişi → şube ekranı): [anahtar, ad, meslek, meslek_adi, isyeri, varsayilan (işyerinin şubesi),
    sube (geçerli şube), atandi, son_ay ('YYYY-AA', kişinin görüldüğü son beyanname), ayni_ad (son beyannamesinde bu anahtarlı kişi
    sayısı), son_beyanname (kişi en son beyannamede var mı)]. Kimlik numarası yoktur."""
    cols = ["anahtar", "ad", "meslek", "meslek_adi", "isyeri", "varsayilan", "sube", "atandi", "son_ay", "ayni_ad", "son_beyanname"]
    df = pd.read_sql_query("SELECT c.muhtasar_id, c.kisi, c.ad, c.meslek, c.isyeri, m.yil * 100 + m.ay AS donem "
                           "FROM muhtasar_calisan c JOIN muhtasar m ON m.id = c.muhtasar_id", con)
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["anahtar"] = [kisi_anahtari(a, m) for a, m in zip(df["ad"], df["meslek"])]
    isy, ks = isyeri_esleme(con), kisi_sube_esleme(con)
    en_son = int(df["donem"].max())
    df = df.sort_values(["donem", "muhtasar_id"])
    son = df.groupby("anahtar").tail(1).set_index("anahtar")
    son_satir = df.merge(son[["donem", "muhtasar_id"]].reset_index(), on=["anahtar", "donem", "muhtasar_id"])
    ayni = son_satir.groupby("anahtar")["kisi"].nunique()
    r = pd.DataFrame({"anahtar": son.index, "ad": son["ad"].values, "meslek": son["meslek"].values, "isyeri": son["isyeri"].values})
    r["meslek_adi"] = [meslek_adi(k) or "" for k in r["meslek"]]
    r["varsayilan"] = r["isyeri"].map(isy)
    r["atandi"] = r["anahtar"].isin(list(ks))
    r["sube"] = [ks.get(a) or v for a, v in zip(r["anahtar"], r["varsayilan"])]
    d = son["donem"].astype(int)
    r["son_ay"] = [f"{x // 100}-{x % 100:02d}" for x in d.values]
    r["ayni_ad"] = r["anahtar"].map(ayni).fillna(1).astype(int)
    r["son_beyanname"] = (d.values == en_son)
    return r.sort_values(["son_beyanname", "isyeri", "ad"], ascending=[False, True, True]).reset_index(drop=True)[cols]


def isyeri_dagilimi(con, kisiler=None):
    """İşyeri başına özet (son beyannamedeki kişiler): {isyeri: {"kisi", "atanmamis", "subeler": {şube: kişi}, "varsayilan"}}.
    Bir işyerinin kişileri birden çok şubedeyse "subeler" birden çok anahtar taşır. kisiler: aynı çizimde zaten alınmış kisi_listesi(con)
    (verilirse yeniden okunmaz)."""
    k = kisi_listesi(con) if kisiler is None else kisiler
    k = k[k["son_beyanname"]]
    sonuc = {}
    for isyeri, g in k.groupby("isyeri"):
        sonuc[isyeri] = {"kisi": int(g["ayni_ad"].sum()), "atanmamis": int(g.loc[~g["atandi"], "ayni_ad"].sum()),
                         "subeler": {s: int(n) for s, n in g.groupby("sube")["ayni_ad"].sum().items()},
                         "varsayilan": g["varsayilan"].iloc[0]}
    return sonuc


def meslek_esleme(con):
    return dict(con.execute("SELECT meslek, grup FROM meslek_grup"))


def grup_bul(meslek, elle):
    return elle.get(meslek) or onerilen_grup(meslek)


def gorev_esleme(con):
    """Kullanıcının meslek kodu için seçtiği görev / branş: {meslek kodu: görev adı ('' = bilerek boş)}."""
    try:
        return {m: ESKI_GOREV_ADLARI.get(g, g) for m, g in con.execute("SELECT meslek, gorev FROM meslek_gorev")}
    except Exception:          # tablo henüz yoksa (çok eski veritabanı açılışı)
        return {}


def gorev_bul(meslek, elle):
    """Seçim her zaman önce gelir (boş seçim dahil); seçim yoksa resmî addan öneri; o da yoksa None."""
    if meslek in elle:
        return elle[meslek] or None
    return onerilen_gorev(meslek)


def gorev_esleme_yaz(con, secimler):
    """secimler: {meslek kodu: görev adı ya da '' / None}. Öneriyle aynı seçim saklanmaz (öneri değişirse o geçerli olur);
    farklı seçim – boş bırakmak dahil – saklanır ve sonraki her ay hatırlanır. Listede olmayan kodların kaydına dokunulmaz."""
    for meslek, gorev in secimler.items():
        gorev = (gorev or "").strip()
        if gorev == (onerilen_gorev(meslek) or ""):
            con.execute("DELETE FROM meslek_gorev WHERE meslek = ?", [meslek])
        else:
            con.execute("INSERT OR REPLACE INTO meslek_gorev (meslek, gorev) VALUES (?, ?)", [meslek, gorev])
    con.commit()


def grup_esleme_yaz(con, secimler):
    """secimler: {meslek kodu: grup}. Öneriyle aynı grup saklanmaz; listede olmayan kodların kaydına dokunulmaz."""
    for meslek, grup in secimler.items():
        if not grup or grup == onerilen_grup(meslek):
            con.execute("DELETE FROM meslek_grup WHERE meslek = ?", [meslek])
        else:
            con.execute("INSERT OR REPLACE INTO meslek_grup (meslek, grup) VALUES (?, ?)", [meslek, grup])
    con.commit()


def gorev_secenekleri(con=None):
    """Eşleme ekranındaki görev / branş listesi: planlamanın varsayılan görevleri + kurumun yüklediği planlarda geçen kendi görev
    adları (plan dosyasındaki "gorevler"; varsa)."""
    adlar = list(GOREV_ADLARI)
    if con is not None:
        try:
            for (icerik,) in con.execute("SELECT icerik FROM butce_planlari ORDER BY id"):
                for g in (json.loads(icerik).get("gorevler") or []):
                    g = ESKI_GOREV_ADLARI.get(g.strip(), g.strip()) if isinstance(g, str) else g
                    if isinstance(g, str) and g and g not in adlar:
                        adlar.append(g)
        except Exception:
            pass
    return adlar


def meslek_tablosu(con):
    """Yüklü beyannamelerde geçen meslek kodları: [meslek, ad (resmî ad ya da '–'), kayit, kisi (son aydaki kişi), grup_oneri,
    grup, gorev_oneri, gorev] – eşleme ekranı için."""
    cols = ["meslek", "ad", "kayit", "kisi", "grup_oneri", "grup", "gorev_oneri", "gorev"]
    df = pd.read_sql_query(
        "SELECT c.meslek, c.kisi, c.muhtasar_id, c.hizmet_yil * 100 + c.hizmet_ay AS hizmet FROM muhtasar_calisan c", con)
    if df.empty:
        return pd.DataFrame(columns=cols)
    elle_g, elle_v = meslek_esleme(con), gorev_esleme(con)
    son = df[df["hizmet"] == df["hizmet"].max()]
    son_kisi = son.assign(a=son["muhtasar_id"].astype(str) + "|" + son["kisi"].astype(str)).groupby("meslek")["a"].nunique()
    m = df.groupby("meslek").size().rename("kayit").reset_index()
    m["kisi"] = m["meslek"].map(son_kisi).fillna(0).astype(int)
    m["ad"] = [meslek_adi(k) or "–" for k in m["meslek"]]
    m["grup_oneri"] = m["meslek"].map(onerilen_grup)
    m["grup"] = [grup_bul(k, elle_g) for k in m["meslek"]]
    m["gorev_oneri"] = [onerilen_gorev(k) or "" for k in m["meslek"]]
    m["gorev"] = [gorev_bul(k, elle_v) or "" for k in m["meslek"]]
    return m[cols]


# ---------------------------------------------------------------- kayıt
def ice_aktar(con, b, durum, isyeri_birim, kira_birimi=None):
    """Beyannameyi kaydeder. isyeri_birim: {işyeri sıra no: kurum / şube} (bütün işyerleri eşlenmiş olmalı). Kişi bazında şube
    ataması (`kisi_sube`) olan kişinin satırı atanmış şubeye yazılır.
    Aynı vergi no ve dönem varsa yerine yazılır; kesin beyannamenin üzerine ön veri yazılamaz.
    Dönen: {"id", "onceki": önceki toplam maliyet ya da None, "yerine": bool}"""
    eksik = [i for i in b["isyerleri"] if not isyeri_birim.get(i)]
    if eksik:
        raise BeyannameHatasi("Şubesi belirlenmemiş işyeri: " + ", ".join(eksik))
    if durum not in (ON_VERI, KESIN):
        raise BeyannameHatasi("Durum ön veri ya da kesin olmalı.")
    onceki = con.execute("SELECT id, durum FROM muhtasar WHERE vkn = ? AND yil = ? AND ay = ?",
                         [b["vkn"], b["yil"], b["ay"]]).fetchone()
    if onceki and onceki[1] == KESIN and durum == ON_VERI:
        raise BeyannameHatasi(f"{b['ay']:02d}/{b['yil']} için kesin beyanname zaten yüklü; ön veri onun yerine geçemez.")
    onceki_toplam = None
    if onceki:
        _kapali_denetle(con, onceki[0], "yeniden yüklenmez", isyeri_birim.values(), kira_birimi)
        onceki_toplam = float(con.execute("SELECT SUM(ucret + ikramiye) FROM muhtasar_calisan WHERE muhtasar_id = ?",
                                          [onceki[0]]).fetchone()[0] or 0.0)
        _sil_islem(con, onceki[0], commit=False)          # yerine yazma: silme olarak değil, aşağıdaki satırla günlüğe girer
        vt.gunluk(con, "Beyannamenin yerine yenisi yüklendi", f"{b['ay']:02d}/{b['yil']} · " + ", ".join(sorted(set(isyeri_birim.values()))),
                  DURUM_ADI[onceki[1]], DURUM_ADI[durum], commit=False)          # V.1.2: tutar ve kişi bilgisi yazılmaz
    for i, birim in isyeri_birim.items():
        con.execute("INSERT OR REPLACE INTO isyeri_sube (isyeri, birim) VALUES (?, ?)", [i, birim])
    ozet = {"matrah": b["matrah"], "damga": b["damga"], "kisi_sayisi": b["kisi_sayisi"], "isyerleri": b["isyerleri"]}
    cur = con.execute(
        "INSERT INTO muhtasar (vkn, unvan, yil, ay, durum, dosya, yuklenme, kira_birimi, ozet) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [b["vkn"], b["unvan"], b["yil"], b["ay"], durum, b.get("dosya"), datetime.now().isoformat(timespec="seconds"),
         kira_birimi, json.dumps(ozet, ensure_ascii=False)])
    mid = cur.lastrowid
    ks = kisi_sube_esleme(con)        # kişi bazında şube ataması işyerinin şubesinden önce gelir (sonraki aylarda kendiliğinden)
    alanlar = ["kisi", "isyeri", "belge", "kanun", "ad", "gun", "ucret", "ikramiye", "meslek", "giris", "cikis", "cikis_neden",
               "eksik_gun", "eksik_neden", "gv_matrah", "gv_kesinti", "dv_kesinti", "hizmet_yil", "hizmet_ay"]
    con.executemany(
        f"INSERT INTO muhtasar_calisan (muhtasar_id, birim, {', '.join(alanlar)}) VALUES (?, ?, {', '.join('?' for _ in alanlar)})",
        [[mid, ks.get(kisi_anahtari(c["ad"], c["meslek"])) or isyeri_birim[c["isyeri"]]] + [c[a] for a in alanlar] for c in b["calisanlar"]])
    con.executemany("INSERT INTO muhtasar_odeme (muhtasar_id, kod, gayrisafi, kesinti, tarih) VALUES (?, ?, ?, ?, ?)",
                    [[mid, o["kod"], o["gayrisafi"], o["kesinti"], o["tarih"]] for o in b["odemeler"]])
    con.commit()
    a = f"{int(b['yil']):04d}-{int(b['ay']):02d}"
    kb = vt.kapali_butce()
    if kb and vt.ay_kapali(set(isyeri_birim.values()), a):          # ay kapandıktan sonra ilk kez yüklendi: personel gideri bundan sonra oynamaz
        kb.personel_tamamla(con, a)
    return {"id": mid, "onceki": onceki_toplam, "yerine": bool(onceki)}


def _kapali_denetle(con, muhtasar_id, ne, *yeni):
    """Kapalı ayın yüklü beyannamesi değişmez (V.1.2): bağlı şubelerden birinde beyannamenin ayı kapalıysa BeyannameHatasi. Ay kapandıktan sonra
    İLK kez yüklenen beyanname alınır. Ay kapanışı olmayan üründe (düzey 0–2) serbesttir."""
    yil, ay, kira = con.execute("SELECT yil, ay, kira_birimi FROM muhtasar WHERE id = ?", [muhtasar_id]).fetchone()
    birimler = {kira, *(b for b, in con.execute("SELECT DISTINCT birim FROM muhtasar_calisan WHERE muhtasar_id = ?", [muhtasar_id]))}
    for y in yeni:
        birimler |= {y} if y is None or isinstance(y, str) else set(y)
    a = f"{int(yil):04d}-{int(ay):02d}"
    if vt.ay_kapali(birimler - {None}, a):
        raise BeyannameHatasi(f"{a[5:7]}/{a[:4]} ayı kapalı: bu ayın beyannamesi {ne}, kapanmış ayın kira ve personel gideri değişirdi."
                              + ("" if vt.hic_kapatilmamis(a, birimler - {None}) else " Önce ayı açın (Yönetici, ay kapanışından)."))


def sil(con, muhtasar_id, commit=True):
    for t in ("muhtasar_calisan", "muhtasar_odeme"):
        con.execute(f"DELETE FROM {t} WHERE muhtasar_id = ?", [muhtasar_id])
    con.execute("DELETE FROM muhtasar WHERE id = ?", [muhtasar_id])
    if commit:
        con.commit()


def beyannameler(con):
    return [dict(zip(["id", "vkn", "unvan", "yil", "ay", "durum", "dosya", "yuklenme", "kira_birimi"], r)) for r in con.execute(
        "SELECT id, vkn, unvan, yil, ay, durum, dosya, yuklenme, kira_birimi FROM muhtasar ORDER BY yil DESC, ay DESC")]


def tanimsiz_kodlar(con):
    """Yüklü beyannamelerde geçen ama ödeme kodu tablosunda olmayan kodlar."""
    bilinen = set(odeme_kodlari(con))
    kodlar = set()
    for (o,) in con.execute("SELECT ozet FROM muhtasar"):
        kodlar |= {m["kod"] for m in json.loads(o)["matrah"]}
    kodlar |= {k for (k,) in con.execute("SELECT DISTINCT kod FROM muhtasar_odeme")}
    return sorted(kodlar - bilinen)


# ---------------------------------------------------------------- analiz
def calisanlar(con, birimler=None, bas=None, son=None):
    """Kayıtlı çalışan satırları, grup ve işveren maliyetiyle. bas / son: 'YYYY-AA' (hizmet ayı)."""
    df = pd.read_sql_query(
        "SELECT c.*, m.durum, m.yil AS b_yil, m.ay AS b_ay FROM muhtasar_calisan c JOIN muhtasar m ON m.id = c.muhtasar_id", con)
    if df.empty:
        return df
    df["hizmet"] = df["hizmet_yil"].astype(int).astype(str) + "-" + df["hizmet_ay"].astype(int).map("{:02d}".format)
    if birimler:
        df = df[df["birim"].isin(list(birimler))]
    if bas:
        df = df[(df["hizmet"] >= bas) & (df["hizmet"] <= son)]
    tablo, elle, par = oranlar(con), meslek_esleme(con), yil_parametreleri(con)
    df["grup"] = df["meslek"].map(lambda m: grup_bul(m, elle))
    df["pek"] = df["ucret"] + df["ikramiye"]
    df["isveren"] = [isveren_payi(p, int(g or 0), int(y), b, k, tablo, par)
                     for p, g, y, b, k in zip(df["pek"], df["gun"], df["hizmet_yil"], df["belge"], df["kanun"])]
    return df


def _muhtasar_ek(con):
    """Beyanname bazında kişiye dağılmayan tutarlar: SGK'dan istisna ücret (011 + 012 brüt − prime esas kazanç),
    tazminat (013, 015), kira (041) ve diğer ücret dışı ödemeler."""
    kodlar = odeme_kodlari(con)
    satir = []
    for mid, yil, ay, kira_birimi, ozet in con.execute("SELECT id, yil, ay, kira_birimi, ozet FROM muhtasar"):
        o = json.loads(ozet)
        ucret_brut = sum(m["gayrisafi"] for m in o["matrah"] if kodlar.get(m["kod"], ("", ""))[1] == "ucret")
        pek = con.execute("SELECT SUM(ucret + ikramiye) FROM muhtasar_calisan WHERE muhtasar_id = ?", [mid]).fetchone()[0] or 0.0
        satir.append({"muhtasar_id": mid, "ay": f"{yil}-{ay:02d}", "istisna": max(0.0, ucret_brut - pek),
                      "tazminat": sum(m["gayrisafi"] for m in o["matrah"] if kodlar.get(m["kod"], ("", ""))[1] == "tazminat"),
                      "kira_birimi": kira_birimi})
    return pd.DataFrame(satir, columns=["muhtasar_id", "ay", "istisna", "tazminat", "kira_birimi"])


def aylik(con, birimler=None, bas=None, son=None):
    """Ay × kurum × grup personel özeti.

    Sütunlar: ay, birim, grup, kisi, tam (30 gün), kismi, giris, cikis, ucret, ek (ikramiye: ek ders vb.), pek,
    isveren, istisna (SGK'dan istisna ücret – beyanname toplamından, prime esas kazanç payına göre dağıtılmış),
    tazminat (aynı yöntemle), maliyet (pek + isveren + istisna + tazminat), durum (on / kesin)."""
    cols = ["ay", "birim", "grup", "kisi", "tam", "kismi", "giris", "cikis", "ucret", "ek", "pek", "isveren", "istisna",
            "tazminat", "maliyet", "durum"]
    df = _satir_maliyetleri(con, birimler, bas, son)
    if df.empty:
        return pd.DataFrame(columns=cols)
    anahtar = ["hizmet", "birim", "grup"]
    sonuc = df.groupby(anahtar).agg(
        ucret=("ucret", "sum"), ek=("ikramiye", "sum"), pek=("pek", "sum"), isveren=("isveren", "sum"),
        istisna=("istisna", "sum"), tazminat=("tazminat", "sum"), maliyet=("maliyet", "sum"),
        durum=("durum", lambda s: KESIN if (s == KESIN).all() else ON_VERI)).reset_index()
    sonuc = sonuc.merge(_kisi_sayilari(df, anahtar), on=anahtar, how="left")
    return sonuc.rename(columns={"hizmet": "ay"})[cols]


def _satir_maliyetleri(con, birimler=None, bas=None, son=None):
    """Çalışan satırları, beyanname toplamından dağıtılan istisna / tazminat payı ve maliyetle. Ek sütunlar: kisi_anahtar (beyanname +
    kişi: aynı kişinin birden çok satırı bir kişidir), kisi_gun (kişinin o hizmet ayındaki BÜTÜN satırlarının – her şube, her grup –
    gün toplamı), kendi_ayi (satırın hizmet ayı beyannamenin kendi ayı mı; geriye dönük satırda False)."""
    df = calisanlar(con, None, bas, son)      # paylar beyannamenin bütün işyerleri üzerinden; kurum süzgeci sonra
    if df.empty:
        return df
    ek = _muhtasar_ek(con).set_index("muhtasar_id")
    pek_m = df.groupby("muhtasar_id")["pek"].transform("sum")
    pay = (df["pek"] / pek_m).where(pek_m > 0, 0.0)
    df["istisna"] = pay * df["muhtasar_id"].map(ek["istisna"]).fillna(0.0)
    df["tazminat"] = pay * df["muhtasar_id"].map(ek["tazminat"]).fillna(0.0)
    df["maliyet"] = df["pek"] + df["isveren"] + df["istisna"] + df["tazminat"]
    df["kisi_anahtar"] = df["muhtasar_id"].astype(str) + "|" + df["kisi"].astype(str)
    df["kisi_gun"] = df.groupby(["hizmet", "kisi_anahtar"])["gun"].transform("sum")
    df["kendi_ayi"] = df["hizmet"] == (df["b_yil"].astype(int).astype(str) + "-" + df["b_ay"].astype(int).map("{:02d}".format))
    if birimler:
        df = df[df["birim"].isin(list(birimler))]
    return df


def _kisi_sayilari(df, anahtar):
    """anahtar sütunlarına göre TEKİL kişi sayıları: kisi, tam (kişinin o ayki toplam günü 30 ve üstü), kismi, giris, cikis.
    Gözden geçirme 06.12.2026: “tam” satır gününden sayılıyordu (iki şubeye / iki göreve 15 + 15 gün bölünmüş kişi kısmi görünüyor,
    30 günlük iki satırı olan kişi iki kez tam sayılıyordu); giriş ve çıkış da satır sayısıydı."""
    say = lambda maske: df[maske].groupby(anahtar)["kisi_anahtar"].nunique()
    t = pd.concat({"kisi": df.groupby(anahtar)["kisi_anahtar"].nunique(), "tam": say(df["kisi_gun"] >= 30),
                   "giris": say(df["giris"].notna()), "cikis": say(df["cikis"].notna())}, axis=1).fillna(0).astype(int)
    t["kismi"] = t["kisi"] - t["tam"]
    return t.reset_index()


def aylik_kisi(con, birimler=None, bas=None, son=None):
    """Ay başına TEKİL kişi sayıları (seçilen kurum / şubelerin tamamında; grup ve şube kırılımı yok): [ay, kisi, tam, kismi, giris,
    cikis]. aylik() tablosunun satırları toplanırsa iki şubede ya da iki grupta kaydı olan kişi iki kez sayılır; toplam kişi bu
    işlevden alınır. Sonraki bir beyannamede geriye dönük bildirilen satır (fark, ek ödeme) o aya kişi eklemez."""
    cols = ["ay", "kisi", "tam", "kismi", "giris", "cikis"]
    df = _satir_maliyetleri(con, birimler, bas, son)
    if not df.empty:
        df = df[df["kendi_ayi"]]
    if df.empty:
        return pd.DataFrame(columns=cols)
    return _kisi_sayilari(df, ["hizmet"]).rename(columns={"hizmet": "ay"})[cols]


def _beyan_aylari(con, birim):
    """Kurumun beyannamesi yüklü ayları {ay: durum}: kurumda çalışanı görülen vergi numaralarının beyanname kayıtları."""
    sonuc = {}
    for yil, ay, durum in con.execute(
            "SELECT yil, ay, durum FROM muhtasar WHERE vkn IN (SELECT DISTINCT m.vkn FROM muhtasar m "
            "JOIN muhtasar_calisan c ON c.muhtasar_id = m.id WHERE c.birim = ?)", [birim]):
        a = f"{int(yil):04d}-{int(ay):02d}"
        sonuc[a] = KESIN if durum == KESIN and sonuc.get(a, KESIN) == KESIN else ON_VERI
    return sonuc


def _kurum_beyan_aylari(con, birim, kardesler):
    """Birimin bağlı olduğu kurumun beyannamesi yüklü ayları {ay: durum}; birimde çalışan kalmamış olsa da – kurum, şirketin öbür bütçe birimlerinden
    ya da beyannamedeki işyerinin şubesinden bilinir."""
    sonuc = {}
    for b in kardesler:
        for a, d in _beyan_aylari(con, b).items():
            sonuc[a] = KESIN if d == KESIN and sonuc.get(a, KESIN) == KESIN else ON_VERI
    for yil, ay, durum in con.execute(
            "SELECT yil, ay, durum FROM muhtasar WHERE vkn IN (SELECT DISTINCT m.vkn FROM muhtasar m JOIN muhtasar_calisan c ON c.muhtasar_id = m.id "
            "JOIN isyeri_sube i ON i.isyeri = c.isyeri WHERE i.birim = ?)", [birim]):
        a = f"{int(yil):04d}-{int(ay):02d}"
        sonuc[a] = KESIN if durum == KESIN and sonuc.get(a, KESIN) == KESIN else ON_VERI
    return sonuc


def kira_odemeleri(con, birimler=None):
    """041 (ve kira sınıfındaki) ödemeler: [ay, birim, gayrisafi, kesinti, tarih] – ödenen kişinin bilgisi yok."""
    kodlar = odeme_kodlari(con)
    df = pd.read_sql_query(
        "SELECT o.kod, o.gayrisafi, o.kesinti, o.tarih, m.yil, m.ay, m.kira_birimi AS birim "
        "FROM muhtasar_odeme o JOIN muhtasar m ON m.id = o.muhtasar_id", con)
    if df.empty:
        return pd.DataFrame(columns=["ay", "birim", "gayrisafi", "kesinti", "tarih"])
    df = df[df["kod"].map(lambda k: kodlar.get(k, ("", ""))[1] == "kira").astype(bool)]
    df["ay"] = df["yil"].astype(str) + "-" + df["ay"].map("{:02d}".format)
    if birimler:
        df = df[df["birim"].isin(list(birimler))]
    return df[["ay", "birim", "gayrisafi", "kesinti", "tarih"]].reset_index(drop=True)


def ek_giderler(con, birimler=None):
    """Elle girilen, beyannamede görünmeyen personel ödemeleri: [id, birim, ay, tutar, aciklama]."""
    df = pd.read_sql_query("SELECT id, birim, ay, tutar, aciklama FROM personel_ek ORDER BY ay", con)
    if birimler and not df.empty:
        df = df[df["birim"].isin(list(birimler))]
    return df


def ek_gider_ekle(con, birim, ay, tutar, aciklama):
    con.execute("INSERT INTO personel_ek (birim, ay, tutar, aciklama) VALUES (?, ?, ?, ?)", [birim, ay, float(tutar), aciklama])
    con.commit()


def ek_gider_sil(con, ek_id):
    con.execute("DELETE FROM personel_ek WHERE id = ?", [ek_id])
    con.commit()


# İşlem günlüğü (V.1.2): personel gerçekleşenini değiştiren elle işlemler – kim, ne zaman, önceki → yeni, tutar. Ödemenin serbest açıklaması
# günlüğe yazılmaz (kişi adı içerebilir; günlük silinmez).
def _ek_yazi(con, ek_id):
    r = con.execute("SELECT birim, ay, tutar FROM personel_ek WHERE id = ?", [ek_id]).fetchone()
    return (None, None) if not r else (f"{r[0]} · {r[1][5:7]}/{r[1][:4]}", f"{tl2(r[2])} TL")


def _beyanname_yazi(con, muhtasar_id):
    r = con.execute("SELECT unvan, ay, yil, durum FROM muhtasar WHERE id = ?", [muhtasar_id]).fetchone()
    if not r:
        return None, None
    n, t = con.execute("SELECT COUNT(*), COALESCE(SUM(COALESCE(ucret, 0) + COALESCE(ikramiye, 0)), 0) FROM muhtasar_calisan WHERE muhtasar_id = ?", [muhtasar_id]).fetchone()
    return f"{r[0]} · {int(r[1]):02d}/{r[2]}", f"{DURUM_ADI.get(r[3], r[3])} · {n} kişi · ücret + ikramiye {tl2(t)} TL"


def tl2(v):
    return f"{float(v or 0):,.2f}".replace(",", "|").replace(".", ",").replace("|", ".")


_sil_islem = sil


def sil(con, muhtasar_id, commit=True):
    """Beyannameyi siler; işlem günlüğüne yazılır. Kapalı ayın beyannamesi silinmez (BeyannameHatasi)."""
    _kapali_denetle(con, muhtasar_id, "silinmez")
    hedef, onceki = _beyanname_yazi(con, muhtasar_id)
    _sil_islem(con, muhtasar_id, commit)
    if hedef:
        vt.gunluk(con, "Beyanname silindi", hedef, onceki, None, commit=commit)


ek_gider_ekle = vt.gunluklu(ek_gider_ekle, "Beyannamede görünmeyen ödeme eklendi", lambda con, birim, ay, tutar, aciklama: (
    f"{birim} · {ay[5:7]}/{ay[:4]}", None, f"{tl2(tutar)} TL"))
ek_gider_sil = vt.gunluklu(ek_gider_sil, "Beyannamede görünmeyen ödeme silindi", lambda con, ek_id: (*_ek_yazi(con, ek_id), None))


def _sube_paylari(con, birim, ek, kardes_donmus):
    """{hizmet ayı: birimin beyannamelerden gelen maliyeti (TL, 2 hane)}. Yuvarlanan, kurumun (vergi numarasının) ay toplamıdır; kalan kuruş en büyük paylı
    şubeye verilir – kişi başka şubeye taşınınca kurum toplamı değişmez. kardes_donmus: {birim: {kapalı ay: [tutar, kişi, kaynak]}},
    birimin kendisi dahil: kapalı ayın saklı toplamı yalnız yuvarlamayla farklıysa (şubeler ayrı yuvarlanmışsa) toplam odur."""
    df = _satir_maliyetleri(con)
    if df.empty:
        return {}
    vkn = dict(con.execute("SELECT id, vkn FROM muhtasar"))
    df = df.assign(_v=df["muhtasar_id"].map(vkn))
    df = df[df["_v"].isin(set(df.loc[df["birim"] == birim, "_v"]))]
    if df.empty:
        return {}
    sonuc = {}
    tek = df["_v"].nunique() == 1
    for (_, ay), p in df.groupby(["_v", "hizmet"]):
        ham = p.groupby("birim")["maliyet"].sum()
        pay = {b: round(float(t), 2) for b, t in ham.items()}
        toplam = round(float(p["maliyet"].sum()), 2)
        sakli = [(b, x[ay][0] or 0) for b, x in kardes_donmus.items() if ay in x]
        if tek and sakli and set(pay) <= set(kardes_donmus):
            t = round(sum(t for _, t in sakli) - sum(float(ek.loc[(ek["birim"] == b) & (ek["ay"] == ay), "tutar"].sum()) for b, _ in sakli), 2) if not ek.empty else round(sum(t for _, t in sakli), 2)
            if abs(t - toplam) <= 0.005 * max(len(kardes_donmus), 2) + 1e-6:
                toplam = t
        en_buyuk = max(sorted(pay), key=lambda b: float(ham[b]))
        pay[en_buyuk] = round(pay[en_buyuk] + toplam - sum(pay.values()), 2)
        sonuc[ay] = round(sonuc.get(ay, 0.0) + pay.get(birim, 0.0), 2)
    return sonuc


def aylik_maliyet(con, birim, aylar, plan_aylik=None, donmus=None, kardes_donmus=None, ayri_yuvarla=False):
    """Bir kurumun ayları için personel maliyeti: [{ay, tutar, kisi, kaynak (kesin / on / tahmini / yok)}].

    Beyannamesi olmayan ay, beyannamesi olan son aydan tahmin edilir: son ayın DÜZENLİ maliyeti × (plan[ay] ÷ plan[son ay])
    – plandaki Ocak / Temmuz artışları böylece yansır; plan yoksa son ay aynen. Son yüklenen aydan önceki boş aylar 'yok'.
    Elle girilen ek ödemeler (personel_ek) gerçekleşene eklenir; şubenin bütün çalışanı başka şubeye taşınmışsa da, kurumun beyannamesi yüklü ayda
    o şubede kalır (V.1.2) – kurum toplamı değişmez.

    Gözden geçirme 06.12.2026:
    - Bir ay yalnız KENDİ beyannamesi yüklüyse gerçekleşmiş sayılır. Sonraki beyannamede geriye dönük bildirilen tek satır (fark, ek
      ödeme) beyannamesi yüklenmemiş ayı “kesin” ve neredeyse maliyetsiz gösteriyordu; o satır, ayın beyannamesi yüklenince aya eklenir.
    - Tahmin tabanı düzenli maliyettir: tazminat (kıdem / ihbar) ve o ay işten ayrılan kişi (kurumdaki bütün satırlarında çıkış tarihi
      olan; aynı ay çıkıp yeniden giren – emeklilik geçişi – ayrılmış sayılmaz) sonraki aylara taşınmaz.
    - Kişi sayısı tekildir (iki grupta / iki satırda kaydı olan kişi bir kez).
    Kapalı ay (V.1.2): tutar ve kişi sayısı ay kapanırken yazılandır (donmus: {ay: [tutar, kişi, kaynak]}; None: kapali_butce'den). Sonradan
    değişen kişi – şube ataması, oran, ek ödeme ya da geriye dönük satırın farkı beyannamesi yüklü ilk açık aya eklenir ("duzeltme": [(ay, TL)])."""
    df = _satir_maliyetleri(con, [birim])
    ek = ek_giderler(con, [birim])
    beyan = _beyan_aylari(con, birim)
    kb = vt.kapali_butce()
    if donmus is None:
        donmus = kb.personel(birim) if kb else {}
    if kardes_donmus is None:
        kardes_donmus = {b: kb.personel(b) for b in kb.kardes_birimler(birim)} if kb and donmus else {}
    pay = {} if ayri_yuvarla else _sube_paylari(con, birim, ek_giderler(con), {birim: donmus, **kardes_donmus})
    sonuc, son, kurum_beyan = [], None, None
    for i, ay in enumerate(aylar):
        ek_t = float(ek.loc[ek["ay"] == ay, "tutar"].sum()) if not ek.empty else 0.0
        if ay in beyan:
            d = df[df["hizmet"] == ay] if not df.empty else df
            kendi = d[d["kendi_ayi"]] if not d.empty else d
            durum = KESIN if beyan[ay] == KESIN and (d.empty or (d["durum"] == KESIN).all()) else ON_VERI
            tutar = pay.get(ay, float(d["maliyet"].sum())) if not d.empty else 0.0
            sonuc.append({"ay": ay, "tutar": round(tutar + ek_t, 2), "kisi": int(kendi["kisi_anahtar"].nunique()) if not kendi.empty else 0,
                          "kaynak": durum})
            if not kendi.empty:
                ayrilan = kendi.groupby("kisi_anahtar")["cikis"].transform(lambda s: s.notna().all())
                kalan = kendi[~ayrilan]
                son = (i, float((kalan["maliyet"] - kalan["tazminat"]).sum()), int(kalan["kisi_anahtar"].nunique()))
            else:
                son = (i, 0.0, 0)
        else:
            if ek_t and kurum_beyan is None:          # önceki sürümde kapatılmış ay (ayri_yuvarla) o sürümün kuralıyla kalır
                kurum_beyan = {} if ayri_yuvarla else _kurum_beyan_aylari(con, birim, kardes_donmus or (kb.kardes_birimler(birim) if kb else ()))
            if ek_t and ay in kurum_beyan:
                sonuc.append({"ay": ay, "tutar": round(ek_t, 2), "kisi": 0, "kaynak": kurum_beyan[ay]})
            else:
                sonuc.append({"ay": ay, "tutar": None, "kisi": None, "kaynak": "yok"})
    # beyanname kurumun bütün şubeleri içindir: bütün kişileri başka şubeye taşınmış şubenin farkı da öbür şubeninkiyle aynı aya yazılır (kurum toplamı değişmez)
    for b in kardes_donmus:
        for a, d in _beyan_aylari(con, b).items():
            beyan.setdefault(a, d)
    farklar = []
    for a, (tutar, _, _) in sorted(donmus.items()):
        canli = round((pay.get(a, float(df.loc[df["hizmet"] == a, "maliyet"].sum())) if not df.empty and a in beyan else 0.0) + (
            float(ek.loc[ek["ay"] == a, "tutar"].sum()) if not ek.empty else 0.0), 2)
        if abs(canli - (tutar or 0)) >= 0.005:
            farklar.append((a, round(canli - (tutar or 0), 2)))
    hedef = min((a for a in beyan if a > max(donmus)), default=None) if farklar else None
    for x in sonuc:
        if x["ay"] in donmus:
            x["tutar"], x["kisi"], x["kaynak"] = donmus[x["ay"]]
        elif x["ay"] == hedef:
            x.update(tutar=round((x["tutar"] or 0.0) + sum(f for _, f in farklar), 2), duzeltme=farklar)
            if x["kaynak"] == "yok":          # bu şubede o ay çalışanı görünmüyor: yalnız düzeltme
                x.update(kisi=0, kaynak=beyan[hedef])
    if son is not None:
        si, st, sk = son
        for i in range(si + 1, len(aylar)):
            if sonuc[i]["kaynak"] == "yok":
                carpan = (plan_aylik[i] / plan_aylik[si]) if plan_aylik and plan_aylik[si] else 1.0
                sonuc[i] = {"ay": aylar[i], "tutar": st * carpan, "kisi": sk, "kaynak": "tahmini"}
    return sonuc


def sapma_ayristir(plan_tutar, plan_kisi, gercek_tutar, gercek_kisi):
    """Personel gideri farkı = kişi sayısı etkisi + ortalama maliyet etkisi + karma (aylar toplamı üzerinden).
    plan_kisi / gercek_kisi: kişi-ay (her ayın kişi sayısı toplamı)."""
    if not plan_kisi or not gercek_kisi:
        return None
    cp, ca = plan_tutar / plan_kisi, gercek_tutar / gercek_kisi
    return {"plan": plan_tutar, "gercek": gercek_tutar, "fark": gercek_tutar - plan_tutar,
            "plan_kisi_ay": plan_kisi, "gercek_kisi_ay": gercek_kisi, "plan_ort": cp, "gercek_ort": ca,
            "kisi": (gercek_kisi - plan_kisi) * cp, "ucret": (ca - cp) * plan_kisi, "karma": (gercek_kisi - plan_kisi) * (ca - cp)}


KISMI_NEDENLER = {"6", "17"}     # eksik gün nedeni: 06 kısmi istihdam, 17 ev hizmetlerinde 30 günden az çalışma


def kismi_mi(eksik_neden):
    """Kısmi süreli çalışan mı? (eksik gün nedeni 06 / 17 – beyanname “6” ya da “06” yazabilir). Bu kişinin aylık ücreti
    çalıştığı gün içindir; 30 güne tamamlanmaz (gerçek beyanname 05.12.2026: ayda 10 gün çalışan 8 kişi üç kat ücretli görünüyordu)."""
    s = "" if eksik_neden is None or (isinstance(eksik_neden, float) and pd.isna(eksik_neden)) else str(eksik_neden).strip().lstrip("0")
    return s in KISMI_NEDENLER


SGK_ISCI = {"02": 0.075}          # SGK işçi payı + işsizlik: emekli (SGDP, belge 02) %7,5; diğerleri %14 + %1
SGK_ISCI_VARSAYILAN = 0.15


def gercek_net(df, parametre):
    """Kişi kaydı başına beyannamedeki gerçek net (ödenen): brüt − SGK işçi payı − kesilen gelir vergisi − kesilen damga vergisi.
    Brüt: prime esas kazanç (ücret + ek ödeme) + SGK'dan istisna olup gelir vergisine giren ödeme (GV matrahı SGK düşülmüş
    kazançtan büyükse aradaki fark). Gerçek beyanname 05.12.2026: 48 kişinin çoğunda yuvarlak net (55.300, 88.000 …) verir; brütten
    tahmin edilen net yılın ilk ayının vergi dilimiyle hesaplandığından yüksek ücretlide %12'ye varan sapma gösteriyordu."""
    if df.empty:
        return pd.Series(dtype=float)
    pek = df["ucret"].fillna(0.0) + df["ikramiye"].fillna(0.0)
    net = pek - sgk_isci(df, parametre) + sgk_disi_ucret(df, parametre) - df["gv_kesinti"].fillna(0.0) - df["dv_kesinti"].fillna(0.0)
    return net.where(pek > 0, 0.0).round(2)


def sgk_isci(df, parametre):
    """Kişi kaydı başına SGK işçi payı + işsizlik (emekli %7,5, diğerleri %15; prime esas kazanç tavanına kadar)."""
    if df.empty:
        return pd.Series(dtype=float)

    def tavan(yil):
        y = _yakin_yil(sorted(parametre), int(yil)) if parametre else None
        p = parametre.get(y, (0.0,)) if y is not None else (0.0,)
        return p[0] * (p[3] if len(p) > 3 else sgk_tavan_kati(y)) if p[0] else float("inf")
    pek = df["ucret"].fillna(0.0) + df["ikramiye"].fillna(0.0)
    oran = df["belge"].map(lambda b: SGK_ISCI.get(str(b or "").zfill(2), SGK_ISCI_VARSAYILAN))
    return pd.Series([p * o if p <= t else t * o for p, o, t in zip(pek, oran, df["hizmet_yil"].map(tavan))], index=df.index)


def sgk_disi_ucret(df, parametre):
    """Kişi kaydı başına prime esas kazancın DIŞINDA kalıp gelir vergisine giren ücret (SGK tavanını aşan kısım, SGK'dan istisna
    ödemeler): gelir vergisi matrahı − (prime esas kazanç − SGK işçi payı), eksi olamaz. Brüt ücret = prime esas kazanç + bu tutar."""
    if df.empty:
        return pd.Series(dtype=float)
    pek = df["ucret"].fillna(0.0) + df["ikramiye"].fillna(0.0)
    return (df["gv_matrah"].fillna(0.0) - (pek - sgk_isci(df, parametre))).clip(lower=0.0).where(pek > 0, 0.0)


def kadro(con, birim):
    """Kurumun en son yüklenen beyanname ayındaki kadro (planlamaya kesinleşen kadro karşılaştırması için):
    [{ad (kısaltılmış), grup, meslek, gun, brut, net (beyannamedeki gerçek net – gercek_net), giris, cikis, kismi, gorev}]
    ve ay. Kimlik numarası yoktur.
    brut: prime esas kazanç (ücret + ek ödeme) + SGK tavanını aşan / SGK'dan istisna ücret (sgk_disi_ucret) – tavan üstü çalışanda
    brüt netten düşük görünüyordu (gözden geçirme 06.12.2026).
    gun: kişinin o ay beyannamedeki BÜTÜN satırlarının gün toplamı (öbür şubedekiler dahil): iki şubeye 15 + 15 gün bölünmüş kişi ayın
    tamamında çalışmıştır; planlama bu şubedeki payını (brut) 30 güne tamamlayıp ikiye katlamaz.
    cikis: kişi bu kurumdan o ay ayrıldıysa (kurumdaki bütün satırlarında çıkış tarihi varsa) "GG.AA", yoksa None.
    kismi: kısmi süreli çalışan (eksik gün nedeni 06 / 17) – planlama brütünü 30 güne tamamlamaz.
    gorev: meslek kodundan görev / branş (seçim, yoksa resmî meslek adından öneri; bilinmiyorsa None)
    planlama, adı kendi görev listesinde varsa kişinin Görev / branş alanını bununla doldurur."""
    df = calisanlar(con, [birim])
    if df.empty:
        return None, []
    son = df["hizmet"].max()
    d = df[df["hizmet"] == son]
    elle_gorev = gorev_esleme(con)
    par = yil_parametreleri(con)
    hepsi = pd.read_sql_query("SELECT muhtasar_id, kisi, SUM(gun) AS toplam_gun FROM muhtasar_calisan "
                              "WHERE hizmet_yil = ? AND hizmet_ay = ? GROUP BY 1, 2", con, params=[int(son[:4]), int(son[5:7])])
    d = d.assign(kismi=d["eksik_neden"].map(kismi_mi), net=gercek_net(d, par), brut=d["pek"] + sgk_disi_ucret(d, par),
                 ayrildi=d["cikis"].notna())
    kisi = (d.groupby(["muhtasar_id", "kisi"])
            .agg(ad=("ad", "first"), grup=("grup", "first"), meslek=("meslek", "first"), gun=("gun", "sum"),
                 brut=("brut", "sum"), net=("net", "sum"), giris=("giris", "first"), cikis=("cikis", "last"),
                 ayrildi=("ayrildi", "all"), kismi=("kismi", "any")).reset_index()
            .merge(hepsi, on=["muhtasar_id", "kisi"], how="left"))
    kisi["gun"] = kisi[["gun", "toplam_gun"]].max(axis=1).astype(int)
    kisi["cikis"] = kisi["cikis"].where(kisi["ayrildi"], None)
    kisi = kisi.drop(columns=["muhtasar_id", "kisi", "toplam_gun", "ayrildi"])
    liste = [{k: (None if pd.isna(v) else (round(float(v), 2) if isinstance(v, float) else v)) for k, v in r.items()}
             for r in kisi.sort_values(["grup", "ad"]).to_dict("records")]
    for r in liste:
        r["gorev"] = gorev_bul(r["meslek"], elle_gorev)
        r["kismi"] = bool(r["kismi"])
    return son, liste
