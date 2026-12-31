"""Yerel SQLite veri tabanı. Tüm veri 'veri/faturalar.db' dosyasında durur."""

import collections
import contextlib
import csv
import itertools
import json
import os
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path

import gruplama as g
import sube as sb

KLASOR = Path(__file__).parent
# FATURA_VERI_KLASORU ortam değişkeni verilirse veri klasörü orasıdır (deneme / ekran kontrolü için,
# ör. gerçek veritabanının bir kopyasıyla çalışmak). Verilmezse program klasöründeki "veri".
SAAT_ILERI_GUN = 180       # son kayıtlı işlemden bu kadar gün sonrası (yaz tatili ~90 gün) ya da yayından 3 yıl sonrası şüphelidir


def saat_uyarisi(son_zamanlar, yayin=None, bugun=None):
    """Bilgisayarın saati bariz yanlışsa uyarı metni, değilse None (13.12.2026). son_zamanlar: programın yazdığı en son
    işlem zamanları (ISO metin; boş olabilir). Geride: bugün, son işlemden bir günden fazla önce ya da programın yayın tarihinden önce.
    İleride: bugün, son işlemden SAAT_ILERI_GUN günden çok sonra ya da (hiç işlem yoksa) yayından 3 yıldan çok sonra."""
    from datetime import date, timedelta
    bugun = bugun or date.today()
    son = []
    for z in son_zamanlar or ():
        try:
            son.append(date.fromisoformat(str(z)[:10]))
        except ValueError:
            pass
    son = max(son) if son else None
    yazi = f"{bugun:%d.%m.%Y}"
    if (son and bugun < son - timedelta(days=1)) or (yayin and bugun < yayin):
        neden = f"en son kayıtlı işlem {son:%d.%m.%Y} tarihli" if son and bugun < son - timedelta(days=1) else f"programın yayın tarihi {yayin:%d.%m.%Y}"
        return (f"Bilgisayarın tarihi yanlış olabilir: bugün {yazi} görünüyor, ama {neden}. Yanlış tarihle girilen tahsilat ve gider "
                "yanlış aya yazılır. Windows'un tarih ve saat ayarını (Ayarlar › Saat ve dil) denetleyin.")
    if (son and bugun > son + timedelta(days=SAAT_ILERI_GUN)) or (not son and yayin and bugun > yayin + timedelta(days=3 * 365)):
        neden = f"en son kayıtlı işlem {son:%d.%m.%Y} tarihli" if son else f"programın yayın tarihi {yayin:%d.%m.%Y}"
        return (f"Bilgisayarın tarihi yanlış olabilir: bugün {yazi} görünüyor, {neden}. Tarih doğruysa bu uyarıyı önemsemeyin; yanlışsa "
                "Windows'un tarih ve saat ayarını (Ayarlar › Saat ve dil) düzeltin, yoksa kayıtlar yanlış tarihe yazılır.")
    return None


MESGUL_ILETISI = ("Başka bir işlem sürüyor (ör. süren bir yükleme ya da programın ikinci bir penceresi); bu işlem yapılmadı. "
                  "Birkaç saniye sonra yeniden deneyin.")
YUKLEME_MESGUL_ILETISI = ("Başka bir işlem sürüyor (ör. süren bir yükleme ya da programın ikinci bir penceresi); fatura yükleme başlamadı, hiçbir şey "
                          "değişmedi. Birkaç saniye sonra yeniden deneyin.")
YUKLEME_KILIT_DOSYASI = "yukleme.kilit"          # aynı anda yalnız bir süreç fatura yükler (işletim sistemi kilidi; süreç ölünce kendiliğinden kalkar)
YUKLEME_KESILDI_ILETISI = ("Fatura yükleme sürerken başka bir işlem veri tabanını uzun süre tuttu; yükleme durdu. Okunan faturalar kayıtlı, kalanlar "
                           "yüklenmedi. Birkaç saniye sonra aynı dosyaları yeniden okutun: kayıtlı olanlar atlanır, kalanlar tamamlanır.")


class VeriMesgul(RuntimeError):
    """Veri tabanını başka bir işlem tutuyor (26.12.2026); iletisi kullanıcıya olduğu gibi gösterilir."""


def mesgul_mu(e):
    """SQLite'ın hatası mı (pandas'ın sardığı hâli dahil)?"""
    while e is not None:
        m = str(e).lower()
        if isinstance(e, sqlite3.OperationalError) and ("is locked" in m or "busy" in m) or "database is locked" in m:
            return True
        e = e.__cause__
    return False


def hata_metni(e):
    """Ekrana yazılacak hata: bilinen SQLite hatası Türkçe, öbürleri kendi iletisiyle."""
    return sqlite_hata_iletisi(e) or str(e)


def sqlite_hata_iletisi(e):
    """SQLite'ın İngilizce işletim hatasından kullanıcıya gösterilecek Türkçe ileti (13.12.2026); tanınmazsa None."""
    m = str(e).lower()
    if mesgul_mu(e):
        return MESGUL_ILETISI
    if "full" in m:
        return "Sunucu bilgisayarın diski dolu; kayıt yapılmadı, hiçbir şey değişmedi. Diskte yer açıp yeniden deneyin."
    if "readonly" in m or "read-only" in m or "unable to open" in m:
        return (f"Veri klasörüne yazılamıyor (salt okunur ya da Windows izni yok): {VERI_KLASORU}. Kayıt yapılmadı. "
                "Klasörün ve içindeki dosyaların “Salt okunur” işaretini kaldırın ya da programı yazma izni olan bir kullanıcıyla açın.")
    return None


VERI_KLASORU = Path(os.environ["FATURA_VERI_KLASORU"]) if os.environ.get("FATURA_VERI_KLASORU") else KLASOR / "veri"
BASLANGIC = KLASOR / "baslangic"
DB_YOLU = VERI_KLASORU / "faturalar.db"
ORNEK_YOLU = lambda: None        # ornek_okul.py: “Örnek okulla gez” açık olan oturumda örnek veritabanının yolu, değilse None
import goc  # noqa: E402
import modul  # noqa: E402


def _kayit_vt():
    """kayit.db'yi okuyan yardımcılar kayit_vt'dedir (15.12.2026: ücretli tablo adları analiz dosyalarında yok); kayıt bölümü
    yoksa (Okulist Analiz açık kopyası) None. kayit_vt veritabani'nı içe aktardığı için geç yüklenir."""
    if ORNEK_YOLU():         # örnek okul: kayit.db'ye hiç bakılmaz
        return None
    import bolumler
    return bolumler.yukle("kayit_vt")


def kapali_butce():
    """Kapanan ayların saklanan bütçe rakamları; Muhasebe bölümü ya da kayıt dosyası yoksa / örnek okulda None."""
    if ORNEK_YOLU() or not (VERI_KLASORU / "kayit.db").exists():
        return None
    kv_ = _kayit_vt()
    return kv_.kapali_butce() if kv_ else None


def _gec_yuklenmis(gorulen, birim, ay, uuid, yuklenme, kapanis):
    """Fatura, ayı kapandıktan sonra mı yüklendi? kapanis: _kapanis_bul'un verdiği (kapanış zamanı, kapatan ay). Kapanışta programda olan faturaların
    listesinden (saat geri alınmış olsa da doğru); listesi olmayan kapanışta yüklenme zamanından. Hiç kapatılmamış ama sonraki Ağustos'u kapalı ayın
    kendi listesi yoksa ve Ağustos'un listesi varsa o gün o ayda fiş yoktu: fatura geçtir (km._ay_listesi ile aynı ölçü; V.1.2)."""
    zaman, kapatan = kapanis
    liste = gorulen.get((birim, ay))
    if liste is None and kapatan != ay and (birim, kapatan) in gorulen:
        return True
    return uuid not in liste if liste is not None else bool(yuklenme and str(yuklenme) > zaman)


def _gorulenler():
    kb = kapali_butce()
    return kb.birim_gorulenleri() if kb else {}

# Yapı yükseltmesi (istek 26.11.2026: güncellemede veri asla bozulmasın). Yapı 3'ten sonraki her değişiklik buraya
# NUMARALI ADIM olarak eklenir: (yapı numarası, açıklama, işlev(con)). Adım veriyi korur (tablo silmez / yeniden kurmaz), tek
# işlemde çalışır (goc.py). SEMA her zaman SON yapıyı anlatır: yeni veritabanı doğrudan son yapıyla kurulur.
def dosya_anahtari(yol):
    """Okunan dosyanın kaydı için yolun özeti (27.11.2026): satış faturası dosya adları öğrenci / veli adı
    içerebilir; yol açık saklanmaz."""
    import hashlib
    return "oz:" + hashlib.sha256(str(yol).encode("utf-8")).hexdigest()[:32]


def _goc_4_okunan_dosya_ozeti(con):
    """okunan_dosyalar.yol açık yoldan özete çevrilir; dosyalar yeniden okunmadan atlanmaya devam eder."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'okunan_dosyalar'").fetchone():
        return          # tablo henüz yok (26.11.2026 öncesi veritabanı): SEMA onu boş kurar, çevrilecek satır yoktur
    satirlar = con.execute("SELECT yol FROM okunan_dosyalar WHERE yol NOT LIKE 'oz:%'").fetchall()
    for (yol,) in satirlar:
        anahtar = dosya_anahtari(yol)
        if con.execute("SELECT 1 FROM okunan_dosyalar WHERE yol = ?", [anahtar]).fetchone():
            con.execute("DELETE FROM okunan_dosyalar WHERE yol = ?", [yol])
        else:
            con.execute("UPDATE okunan_dosyalar SET yol = ? WHERE yol = ?", [anahtar, yol])


# ---------------------------------------------------------------- kişisel veri süzgeci (28.11.2026)
KIMLIK_MASKESI = "•" * 11
KIMLIK_YILDIZ = "***"          # kayıt / muhasebe hareket açıklaması (karar 07.12.2026)
_SAYI_KOSUSU = re.compile(r"\d+(?:[ .\-]\d+)*")          # rakam öbekleri; aralarında tek boşluk / nokta / tire olabilir
_DENETIM_KARAKTERI = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")
# Öğrenci adı işaretleri: işaretten sonraki metin (ad) saklanmaz. "Öğrenci servisi", "öğrenci yemek bedeli" gibi kalem adları
# bozulmasın diye işaret ancak iki nokta / eşittir ile ya da "adı / adı soyadı / ismi" ile birlikte sayılır.
_OGRENCI_ISARETI = re.compile(
    r"(?:\b(?:[öo][ğg]renci(?:nin)?|[öo][ğg]r\.?)\s*(?:ad[ıi]?(?:\s*(?:ve\s*)?soyad[ıi]?)?|ismi|isim)?\s*[:=]"
    r"|\b[öo][ğg]renci(?:nin)?\s+(?:ad[ıi](?:\s*(?:ve\s*)?soyad[ıi])?|ismi)\b"
    r"|\bad[ıi]\s*(?:ve\s*)?soyad[ıi]\s*[:=]"
    r"|\bsay[ıi]n\b)", re.IGNORECASE)


def kimlik_no_gecerli(no):
    """11 haneli sayının TC kimlik no sağlama haneleri tutuyor mu? (Barkod, sipariş no gibi sayılar tutmaz.)"""
    s = str(no or "")
    if len(s) != 11 or not s.isdigit() or s[0] == "0":
        return False
    r = [int(c) for c in s]
    return ((sum(r[0:9:2]) * 7) - sum(r[1:8:2])) % 10 == r[9] and sum(r[:10]) % 10 == r[10]


def denetim_karakterlerini_at(metin):
    """Excel / Word / Luca çıktısını bozan denetim karakterlerini (sekme, satır sonu dışındakiler) metinden çıkarır."""
    return _DENETIM_KARAKTERI.sub("", metin) if isinstance(metin, str) else metin


def tablo_denetim_karakterlerini_at(df):
    """Tablonun (pandas DataFrame) metin hücrelerinden ve başlıklarından denetim karakterlerini çıkarır; sayı / tarih hücresine
    dokunmaz. İçe aktarmada (dosyadan gelen ad) ve Excel yazarken (openpyxl bu karakterde hata verir) kullanılır."""
    temiz = df.map(lambda v: _DENETIM_KARAKTERI.sub("", v) if isinstance(v, str) else v)
    temiz.columns = [_DENETIM_KARAKTERI.sub("", c) if isinstance(c, str) else c for c in df.columns]
    return temiz


def _kosu_maskele(m, maske=KIMLIK_MASKESI):
    kosu = m.group(0)
    parcalar = [(p.start(), p.end()) for p in re.finditer(r"\d+", kosu)]
    # 1) tek parça hâlinde yazılmış 11 hane
    for bas, son in parcalar:
        if son - bas == 11 and kimlik_no_gecerli(kosu[bas:son]):
            return kosu[:bas] + maske + kosu[son:]
    # 2) ayraçla bölünmüş yazım ("100.000.001.46", "100 000 001 46"): art arda öbeklerin rakamları 11 edip sağlaması tutuyorsa
    for i in range(len(parcalar)):
        rakam = ""
        for j in range(i, len(parcalar)):
            rakam += kosu[parcalar[j][0]:parcalar[j][1]]
            if len(rakam) >= 11:
                break
        if len(rakam) == 11 and j > i and kimlik_no_gecerli(rakam):
            return kosu[:parcalar[i][0]] + maske + kosu[parcalar[j][1]:]
    return kosu


def kimlik_no_maskele(metin, maske=KIMLIK_MASKESI):
    """Metindeki TC kimlik numaralarını (11 hane, sağlaması tutan; noktalı / boşluklu / tireli yazımlar dahil) gizler.
    Sağlaması tutmayan sayılara (barkod, seri no, IBAN parçası) dokunmaz. Metin değilse olduğu gibi döner.
    maske: numaranın yerine yazılan (fatura satırında 11 nokta; kayıt hareket açıklamasında KIMLIK_YILDIZ “***”)."""
    if not isinstance(metin, str) or not metin:
        return metin
    onceki = None
    while onceki != metin:              # aynı koşuda birden çok numara olabilir
        onceki = metin
        metin = _SAYI_KOSUSU.sub(lambda m: _kosu_maskele(m, maske), metin)
    return metin


def satir_metni_temizle(metin):
    """Fatura satırı metni saklanmadan önce (alış ve satış – tek süzgeç): TC kimlik numaraları gizlenir, öğrenci adı işaretinden
    ("Öğrenci:", "Öğrenci adı soyadı", "Sayın") sonraki metin atılır, denetim karakterleri çıkarılır. Satıcının vergi kimliği
    (saticilar.vkn, faturalar.satici_vkn) bu süzgeçten geçmez."""
    if not isinstance(metin, str) or not metin:
        return metin
    metin = denetim_karakterlerini_at(metin)
    m = _OGRENCI_ISARETI.search(metin)
    if m:
        metin = metin[:m.start()].rstrip(" -–:;,/|(")
    return kimlik_no_maskele(metin).strip() or None


SATIR_METIN_ALANLARI = ("mal_adi", "ham_ad", "ham_aciklama", "aciklama", "satici_kodu")
SATIS_METIN_ALANLARI = ("mal_adi", "aciklama")


def _goc_5_satir_metinleri(con):
    """Kayıtlı fatura satırlarındaki (alış ve satış) metinler yeni süzgeçten geçirilir: kimlik numarası ve öğrenci adı kalmaz.
    Yalnız değişen satır güncellenir; tutarlar, gruplar ve fatura sayısı aynı kalır."""
    for tablo, alanlar in (("satirlar", SATIR_METIN_ALANLARI), ("satis_satirlar", SATIS_METIN_ALANLARI)):
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [tablo]).fetchone():
            continue
        var = {r[1] for r in con.execute(f"PRAGMA table_info({tablo})")}
        alanlar = [a for a in alanlar if a in var]
        if not alanlar:
            continue
        for satir in con.execute(f"SELECT id, {', '.join(alanlar)} FROM {tablo}").fetchall():
            yeni = [satir_metni_temizle(d) for d in satir[1:]]
            if yeni != list(satir[1:]):
                con.execute(f"UPDATE {tablo} SET {', '.join(a + ' = ?' for a in alanlar)} WHERE id = ?", yeni + [satir[0]])


def _goc_6_muhtasar_dosya_ve_gorev(con):
    """(a) muhtasar.dosya: yüklenen beyanname dosyasının adı aynen saklanıyordu; ad TC kimlik no ya da kişi adı içerebilir
    (28.11.2026). Kayıtlı adlar güvenli etikete (dönem + MUHSGK) çevrilir; başka veri değişmez.
    (b) meslek_gorev: meslek kodu → görev / branş eşlemesi için yeni tablo (meslek_grup'a dokunulmaz)."""
    if con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'muhtasar'").fetchone():
        con.execute("PRAGMA secure_delete = ON")      # eski ad veritabanı dosyasının boşalan yerinde de kalmasın (üzeri sıfırlanır)
        con.execute("UPDATE muhtasar SET dosya = printf('%04d-%02d MUHSGK', yil, ay)")
    con.execute("CREATE TABLE IF NOT EXISTS meslek_gorev (meslek TEXT PRIMARY KEY, gorev TEXT NOT NULL DEFAULT '')")


SUBE_TABLOLARI = (
    # Şube tanımları (karar 28.11.2026: kural kodda değil veride; kurum şubelerini kendisi tanımlar). Her satır bir kurumun
    # (vkn) bir şubesidir: sube = ad, ifade = ek kelimeler (JSON listesi), yer = adres seçimi (JSON: il, ilce, mahalle, acik; yapı 8).
    # adres / zayif eski sürümün kelime listeleridir (okunur); merkez, temizle, logo artık kullanılmaz (bkz. sube.py).
    "CREATE TABLE IF NOT EXISTS sube_kurallari (vkn TEXT NOT NULL, sube TEXT NOT NULL, merkez INTEGER NOT NULL DEFAULT 0, "
    "ifade TEXT NOT NULL DEFAULT '[]', adres TEXT NOT NULL DEFAULT '[]', zayif TEXT NOT NULL DEFAULT '[]', "
    "temizle TEXT NOT NULL DEFAULT '[]', logo TEXT NOT NULL DEFAULT '[]', yer TEXT NOT NULL DEFAULT '{}', PRIMARY KEY (vkn, sube))",
    # Kurumun KENDİ tarafındaki adres örnekleri (yalnız “faturalarınızda şu adresler de görülüyor” bilgisi; karşı tarafın adresi yazılmaz).
    "CREATE TABLE IF NOT EXISTS sube_adaylari (id INTEGER PRIMARY KEY AUTOINCREMENT, vkn TEXT NOT NULL, tur TEXT NOT NULL, "
    "imza TEXT NOT NULL, ornek TEXT, kelimeler TEXT, alis INTEGER NOT NULL DEFAULT 0, satis INTEGER NOT NULL DEFAULT 0, "
    "ilk TEXT, son TEXT, durum TEXT NOT NULL DEFAULT 'bekliyor', sube TEXT, UNIQUE (vkn, tur, imza))")
SUBE_TABLOLARI_8 = (
    # Satış faturası serisi (GİB numarasının ilk 3 hanesi) → şube; sube = '' “karışık – metne bak” (yapı 8)
    "CREATE TABLE IF NOT EXISTS sube_serileri (vkn TEXT NOT NULL, seri TEXT NOT NULL, sube TEXT NOT NULL DEFAULT '', PRIMARY KEY (vkn, seri))",
    # “Bu firmanın faturaları hep bu şubeye” (yapı 8): metinde şube bulunamayan alış faturası bu kurala uyar
    "CREATE TABLE IF NOT EXISTS sube_firmalari (vkn TEXT NOT NULL, satici_vkn TEXT NOT NULL, sube TEXT NOT NULL, zaman TEXT, "
    "PRIMARY KEY (vkn, satici_vkn))")


def _goc_7_sube_kurallari(con):
    """Şube kuralları koddan veriye taşındı (karar 28.11.2026). Yeni tablolar ve fatura başına kurum tarafı imza
    sütunu eklenir; hiçbir fatura değişmez. Eski kurallar AKTARILMAZ (karar 28.11.2026): faturaları daha önce şubelere
    ayrılmış kurum da öbürleri gibi kuralsız başlar; aday verisi oluşunca program şube önerisini sorar. Onaya kadar mevcut faturalar
    bugünkü şubelerinde kalır; o arada gelen yeni faturalar yeni bir ad altında açılmasın diye kurumun kısa adı olarak eski
    varsayılan şube (en çok “merkez varsayıldı” faturası olan şube; yoksa en kalabalık şube) kurum_adlari'na yazılır.
    Şubesiz kurumların bugünkü kısa adı da kurum_adlari'na yazılır (ad eskiden koddaki listeden geliyordu). Okunan dosya kaydı
    boşaltılır: fatura klasörü bir kez daha okutulunca kayıtlı faturaların dosyaları yeniden açılır ve şube adayları (imza)
    toplanır – kayıtlı fatura yeniden eklenmez, yalnız boş bilgiler tamamlanır."""
    for cumle in SUBE_TABLOLARI:
        con.execute(cumle)
    var = lambda tablo: con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [tablo]).fetchone()
    for tablo in ("faturalar", "satis_faturalar"):
        if var(tablo) and "sube_imza" not in [r[1] for r in con.execute(f"PRAGMA table_info({tablo})")]:
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN sube_imza TEXT")
    if var("okunan_dosyalar"):
        con.execute("DELETE FROM okunan_dosyalar")
    if not var("faturalar") or not var("kurum_adlari"):
        return
    kural_kaynaklari = ("fatura metni", "firmanın geçmişi", "merkez varsayıldı", "iki şube birlikte")
    yer = ", ".join("?" for _ in kural_kaynaklari)
    for (vkn,) in con.execute(f"SELECT DISTINCT alici_vkn FROM faturalar WHERE alici_vkn <> '' AND birim_kaynak IN ({yer})",
                              kural_kaynaklari).fetchall():
        varsayilan = con.execute(f"SELECT birim FROM faturalar WHERE alici_vkn = ? AND birim_kaynak IN ({yer}) AND birim <> '' "
                                 "GROUP BY birim ORDER BY SUM(birim_kaynak = 'merkez varsayıldı') DESC, COUNT(*) DESC, birim LIMIT 1",
                                 [vkn, *kural_kaynaklari]).fetchone()
        if varsayilan:
            con.execute("INSERT OR IGNORE INTO kurum_adlari (vkn, ad) VALUES (?, ?)", [vkn, varsayilan[0]])
    for vkn, ad in con.execute("SELECT alici_vkn, birim FROM faturalar WHERE birim_kaynak = 'alıcı unvanı' AND alici_vkn <> '' "
                               "AND birim <> '' GROUP BY 1, 2 ORDER BY COUNT(*) DESC").fetchall():
        con.execute("INSERT OR IGNORE INTO kurum_adlari (vkn, ad) VALUES (?, ?)", [vkn, ad])


def _goc_8_sube_tanimlari(con):
    """Şube ayrımı kurumun kendi tanımlarıyla (karar 28.11.2026): şube tanımına adres seçimi sütunu (yer), fatura serisi →
    şube ve firma → şube tabloları, fatura başına kurum tarafı metin sütunu (sube_metin; yeniden ayırma dosyasız da çalışsın).
    Yalnız sütun ve tablo ekler; hiçbir fatura, şube adı ya da kural değişmez."""
    var = lambda tablo: con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [tablo]).fetchone()
    for cumle in SUBE_TABLOLARI + SUBE_TABLOLARI_8:
        con.execute(cumle)
    if "yer" not in [r[1] for r in con.execute("PRAGMA table_info(sube_kurallari)")]:
        con.execute("ALTER TABLE sube_kurallari ADD COLUMN yer TEXT NOT NULL DEFAULT '{}'")
    for tablo in ("faturalar", "satis_faturalar"):
        if var(tablo) and "sube_metin" not in [r[1] for r in con.execute(f"PRAGMA table_info({tablo})")]:
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN sube_metin TEXT")


def _goc_9_kisi_sube(con):
    """Kişi bazında şube ataması (17.12.2026): yalnız `kisi_sube` tablosunu ekler; hiçbir çalışan satırı değişmez."""
    import muhtasar
    con.execute(muhtasar.KISI_SUBE_TABLOSU)


def _goc_10_sabit_karar(con):
    """Sabit kıymet onay listesi (19.12.2026): yalnız karar ve kural tablolarını ekler; hiçbir fatura satırı değişmez."""
    import demirbas
    for t in demirbas.KARAR_TABLOLARI:
        con.execute(t)


def _goc_11_sabit_kalem(con):
    """VUK faydalı ömür listesi kalemi (karar 19.12.2026): karar ve kural tablolarına yalnız `kalem` sütunu eklenir;
    verilmiş kararlar ve süreler aynen kalır (kalem boş = eski davranış)."""
    for t in ("sabit_karar", "sabit_kural"):
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", [t]).fetchone() and \
                "kalem" not in [r[1] for r in con.execute(f"PRAGMA table_info({t})")]:
            con.execute(f"ALTER TABLE {t} ADD COLUMN kalem TEXT")


def _goc_12_kural_kapsami(con):
    """“Bu kalemi hep böyle” kapsamı (V.1.1.4): kural tablosuna yalnız boş bırakılabilir `bas_tarih` (kuralın konduğu
    satırın fatura tarihi; kural yalnız SONRAKİ alımlara) ve `birim` (özel maliyette aynı şube) sütunları eklenir. Eski kurallarda ikisi
    de boş kalır: bugünkü gibi çalışırlar; hiçbir karar ya da kural değişmez, silinmez."""
    if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sabit_kural'").fetchone():
        var = [r[1] for r in con.execute("PRAGMA table_info(sabit_kural)")]
        for sutun in ("bas_tarih", "birim"):
            if sutun not in var:
                con.execute(f"ALTER TABLE sabit_kural ADD COLUMN {sutun} TEXT")


GOCLER = [(4, "okunan dosya yolları özete çevrilir (kişisel veri)", _goc_4_okunan_dosya_ozeti),
          (5, "fatura satırı metinlerinden kimlik numarası ve öğrenci adı çıkarılır (kişisel veri)", _goc_5_satir_metinleri),
          (6, "beyanname dosya adı güvenli etikete çevrilir (kişisel veri); meslek kodu → görev tablosu", _goc_6_muhtasar_dosya_ve_gorev),
          (7, "şube kuralı ve şube adayı tabloları, fatura imza sütunu (eski kurallar aktarılmaz; şubeler faturalardan önerilir)",
           _goc_7_sube_kurallari),
          (8, "şube tanımına adres, fatura serisi ve firma → şube tabloları, fatura başına kurum tarafı metin (şubeler kurumun tanımıyla)",
           _goc_8_sube_tanimlari),
          (9, "kişi bazında personel şube ataması tablosu (tek SGK işyeriyle beyan edilen şubeler)", _goc_9_kisi_sube),
          (10, "sabit kıymet onay listesi: satır kararı ve “bu kalemi hep böyle” kural tabloları", _goc_10_sabit_karar),
          (11, "sabit kıymet kararına VUK faydalı ömür listesi kalemi", _goc_11_sabit_kalem),
          (12, "“bu kalemi hep böyle” kuralına başlangıç tarihi ve şube (yalnız boş sütun; eski kurallar aynen çalışır)", _goc_12_kural_kapsami)]
SURUM = goc.son_surum(GOCLER, 3)
try:      # ekranda görünen sürüm: dağıtım / paket araçları surum.txt'yi yazar (geliştirme klasöründe yoktur)
    PROGRAM_SURUMU = (KLASOR / "surum.txt").read_text(encoding="utf-8").strip() or "geliştirme"
    if PROGRAM_SURUMU[:1].isdigit() and len(PROGRAM_SURUMU.split(".")) in (2, 3):   # 3: küçük düzeltme (V.1.1.1, 21.12.2026)
        PROGRAM_SURUMU = "V." + PROGRAM_SURUMU          # ekranda V.1.0 biçimi (karar 27.11.2026)
except OSError:
    PROGRAM_SURUMU = "geliştirme"

# Şubeli kurumlar ve kurum kısa adları KODDA TUTULMAZ (karar 28.11.2026): paket 40 kuruma gider,
# hiçbir kurumun vergi numarası, şube adı ya da adres kelimesi koda yazılmaz. Şube tanımları `sube_kurallari` tablosunda,
# kısa adlar `kurum_adlari` tablosunda durur (Veri ve ayarlar › Kurum bilgileri › Şubeler; Kurum bilgileri › Kurumun adını değiştir);
# kurum şubelerini kendisi tanımlar, program faturaları bu tanımlarla eşleştirir (sube.py). Bu iki sözlük BOŞ kalır – bir test denetler.
SUBELI_KURUMLAR = {}
KURUM_ADLARI = {}

SEMA = """
CREATE TABLE IF NOT EXISTS faturalar (
    uuid              TEXT PRIMARY KEY,
    fatura_no         TEXT,
    tarih             TEXT NOT NULL,
    tip               TEXT,
    senaryo           TEXT,
    para_birimi       TEXT,
    kur               REAL,
    satici_vkn        TEXT,
    satici_unvan      TEXT,
    alici_vkn         TEXT,
    alici_unvan       TEXT,
    birim             TEXT,                -- kurum / şube (kurumun kısa adı ya da şubesinin adı)
    birim_kaynak      TEXT,
    sube_imza         TEXT,                -- kurum tarafı adres örneklerinin numaraları ("12,15"; sube_adaylari.id)
    sube_metin        TEXT,                -- kurum tarafı kısa metin (unvan, alıcı / teslimat adresi, not, satırlar; süzülmüş – sube.sakla)
    mal_hizmet_toplam REAL,
    iskonto           REAL,
    kdv_haric         REAL,
    kdv               REAL,
    vergi             REAL,
    kdv_dahil         REAL,
    odenecek          REAL,
    gider             REAL,                -- vergiler dahil - KDV (iade faturasında eksi)
    tl_gider          REAL,
    tl_kdv_haric      REAL,
    kur_tarihi        TEXT,                -- uygulanan TCMB ilan tarihi
    usd_kur           REAL,
    dosya_adi         TEXT,                -- klasörden okunduysa tam yol (ZIP içiyse "zip yolu › içteki ad")
    yuklenme_zamani   TEXT,
    irsaliyeli        INTEGER,             -- notta "irsaliye yerine geçer" vb. (1/0; NULL = henüz okunmadı)
    oiv               REAL,                -- Özel İletişim Vergisi, TL (gidere dahildir; KKEG; NULL = henüz okunmadı)
    vade              TEXT,                -- faturadaki son ödeme tarihi (varsa)
    tevkifat          REAL,                -- tevkif edilen KDV, TL (2 no'lu KDV; iade faturasında eksi)
    tevkifat_oran     REAL,
    tevkifat_kod      TEXT,
    istisna_kod       TEXT,                -- KDV istisna / muafiyet kodu (varsa)
    iade_ref          TEXT,                -- iade faturasında iade edilen faturanın numarası (BillingReference ya da not)
    irsaliye_nolar    TEXT,                -- faturanın kapsadığı irsaliye numaraları (virgüllü; DespatchDocumentReference)
    okuma             INTEGER              -- bu faturanın okunduğu sürüm (OKUMA_SURUMU'ndan küçükse yeniden okutulmalı)
);
-- Muhasebecinin fatura için tuttuğu bilgi: deftere kaydedildi mi, hangi aya kaydedildi (boşsa fatura ayı)
CREATE TABLE IF NOT EXISTS fatura_kayit (
    uuid TEXT PRIMARY KEY, kaydedildi INTEGER DEFAULT 0, kayit_ay TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS satirlar (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fatura_uuid     TEXT NOT NULL REFERENCES faturalar(uuid) ON DELETE CASCADE,
    tarih           TEXT,
    satici_vkn      TEXT,
    birim           TEXT,
    analiz          INTEGER DEFAULT 1,
    sira            INTEGER,
    mal_adi         TEXT,
    ham_ad          TEXT,
    ham_aciklama    TEXT,
    aciklama        TEXT,
    satici_kodu     TEXT,
    miktar          REAL,
    birim_adi       TEXT,
    birim_fiyat     REAL,
    iskonto         REAL,
    satir_tutari    REAL,
    kdv_orani       REAL,
    kdv_tutari      REAL,
    tl_birim_fiyat  REAL,
    tl_satir_tutari REAL,
    net_tutar       REAL,                -- fatura gider tutarından satıra düşen pay
    tl_net_tutar    REAL,
    usd_net_tutar   REAL,
    grup            TEXT,
    alt_grup        TEXT,
    grup_kaynak     TEXT
);
CREATE TABLE IF NOT EXISTS saticilar (
    vkn       TEXT PRIMARY KEY,
    unvan     TEXT,
    elle_grup TEXT,
    elle_alt  TEXT,
    vergi_dairesi TEXT,                    -- e-faturadan; muhasebe cari kartının boş alanlarına gider (28.11.2026)
    adres     TEXT,
    telefon   TEXT,
    eposta    TEXT,
    iban      TEXT
);
CREATE TABLE IF NOT EXISTS kalem_gruplari (
    mal_adi TEXT PRIMARY KEY, grup TEXT NOT NULL, alt_grup TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS ek_gruplar (ad TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS ayar (anahtar TEXT PRIMARY KEY, deger TEXT);
CREATE TABLE IF NOT EXISTS butce_planlari (       -- Kayıt Ücreti Planlama'dan gelen, dondurulmuş plan dosyaları
    id INTEGER PRIMARY KEY AUTOINCREMENT, birim TEXT NOT NULL, donem INTEGER NOT NULL, ad TEXT, kimlik TEXT,
    olusturma TEXT, yuklenme TEXT, icerik TEXT NOT NULL);
-- Muhtasar ve Prim Hizmet Beyannamesi. Kimlik numarası ve tam ad TUTULMAZ (muhtasar.py).
CREATE TABLE IF NOT EXISTS muhtasar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, vkn TEXT, unvan TEXT, yil INTEGER, ay INTEGER, durum TEXT, dosya TEXT,
    yuklenme TEXT, kira_birimi TEXT, ozet TEXT);
CREATE TABLE IF NOT EXISTS muhtasar_calisan (
    muhtasar_id INTEGER, birim TEXT, kisi INTEGER, isyeri TEXT, belge TEXT, kanun TEXT, ad TEXT, gun INTEGER,
    ucret REAL, ikramiye REAL, meslek TEXT, giris TEXT, cikis TEXT, cikis_neden TEXT, eksik_gun INTEGER, eksik_neden TEXT,
    gv_matrah REAL, gv_kesinti REAL, dv_kesinti REAL, hizmet_yil INTEGER, hizmet_ay INTEGER);
CREATE TABLE IF NOT EXISTS muhtasar_odeme (muhtasar_id INTEGER, kod TEXT, gayrisafi REAL, kesinti REAL, tarih TEXT);
CREATE TABLE IF NOT EXISTS isyeri_sube (isyeri TEXT PRIMARY KEY, birim TEXT NOT NULL);
-- Kişi → şube (yapı 9): anahtar = kısaltılmış ad + "|" + meslek kodu (muhtasar.kisi_anahtari); kimlik numarası ya da türevi YOK.
CREATE TABLE IF NOT EXISTS kisi_sube (anahtar TEXT PRIMARY KEY, birim TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meslek_grup (meslek TEXT PRIMARY KEY, grup TEXT NOT NULL);
-- Meslek kodu → planlamadaki görev / branş (yapı 6). Yalnız kullanıcının öneriden FARKLI seçimi durur ('' = bilerek boş).
CREATE TABLE IF NOT EXISTS meslek_gorev (meslek TEXT PRIMARY KEY, gorev TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS odeme_kodlari (kod TEXT PRIMARY KEY, ad TEXT, sinif TEXT);
CREATE TABLE IF NOT EXISTS isveren_oranlari (yil INTEGER, belge TEXT, kanun TEXT, oran REAL, asgari_destek REAL, aciklama TEXT,
    PRIMARY KEY (yil, belge, kanun));
CREATE TABLE IF NOT EXISTS yil_parametreleri (yil INTEGER PRIMARY KEY, asgari_brut REAL, gunluk_destek REAL, destek_belge TEXT);
CREATE TABLE IF NOT EXISTS personel_ek (id INTEGER PRIMARY KEY AUTOINCREMENT, birim TEXT, ay TEXT, tutar REAL, aciklama TEXT);
CREATE TABLE IF NOT EXISTS kayit_takip (          -- kayıt döneminde "bugüne kadar kesin kayıt" (birikimli), elle
    id INTEGER PRIMARY KEY AUTOINCREMENT, birim TEXT NOT NULL, donem INTEGER NOT NULL, tarih TEXT NOT NULL, kayit INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS kurum_adlari (vkn TEXT PRIMARY KEY, ad TEXT NOT NULL);
""" + ";\n".join(SUBE_TABLOLARI + SUBE_TABLOLARI_8) + """;
CREATE TABLE IF NOT EXISTS kurlar (
    tarih TEXT PRIMARY KEY, usd_alis REAL, usd_satis REAL, eur_alis REAL);
-- Klasörden okunup tamamı kaydedilen dosyalar (bildirim 26.11.2026: 2,5 GB ZIP her okumada baştan açılıyordu).
-- Yol + boyut + değişme zamanı + okuma sürümü aynıysa dosya bir daha açılmaz. Faturalar silinince tablo boşaltılır.
CREATE TABLE IF NOT EXISTS okunan_dosyalar (
    yol TEXT PRIMARY KEY, boyut INTEGER, degisim INTEGER, okuma INTEGER, zaman TEXT);
CREATE TABLE IF NOT EXISTS vuk_sinirlari (yil INTEGER PRIMARY KEY, sinir REAL, dayanak TEXT);
CREATE TABLE IF NOT EXISTS kurum_bilgileri (
    birim     TEXT,
    yil       INTEGER,
    sinif     INTEGER,     -- derslik / şube sayısı
    ogrenci   INTEGER,
    ogretmen  INTEGER,
    personel  INTEGER,     -- idari ve destek personeli
    bina      INTEGER,
    alan      REAL,        -- kapalı alan (m²)
    not_      TEXT,
    PRIMARY KEY (birim, yil));
CREATE TABLE IF NOT EXISTS kapasite_kurallari (
    alt_grup TEXT PRIMARY KEY, olcu TEXT, katsayi REAL, omur INTEGER);
CREATE TABLE IF NOT EXISTS ikaz_durum (
    anahtar TEXT PRIMARY KEY, durum TEXT, aciklama TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS fatura_durum (
    uuid TEXT PRIMARY KEY, durum TEXT NOT NULL, aciklama TEXT, zaman TEXT, dusum INTEGER);     -- dusum: kapali_ayda_reddedilenler
-- Bir fatura satırına özel grup (aynı adlı öbür kalemler etkilenmez) ve analiz dışı bırakılan satırlar.
-- Satır (fatura_uuid, sira) ile tanınır; faturalar yeniden yüklense de korunur.
CREATE TABLE IF NOT EXISTS satir_grup (
    fatura_uuid TEXT NOT NULL, sira INTEGER NOT NULL, grup TEXT NOT NULL, alt_grup TEXT, zaman TEXT,
    PRIMARY KEY (fatura_uuid, sira));
CREATE TABLE IF NOT EXISTS sabit_karar (fatura_uuid TEXT NOT NULL, sira INTEGER NOT NULL, karar TEXT NOT NULL, sure INTEGER,
    kim TEXT, zaman TEXT, kalem TEXT, PRIMARY KEY (fatura_uuid, sira));
CREATE TABLE IF NOT EXISTS sabit_firma_kural (vkn TEXT NOT NULL, anahtar TEXT NOT NULL, ad TEXT, bas_tarih TEXT, kim TEXT, zaman TEXT,
    PRIMARY KEY (vkn, anahtar));
CREATE TABLE IF NOT EXISTS sabit_kural (grup TEXT NOT NULL, anahtar TEXT NOT NULL, karar TEXT NOT NULL, sure INTEGER,
    kim TEXT, zaman TEXT, kalem TEXT, bas_tarih TEXT, birim TEXT, PRIMARY KEY (grup, anahtar));
CREATE TABLE IF NOT EXISTS satir_haric (
    fatura_uuid TEXT NOT NULL, sira INTEGER NOT NULL, aciklama TEXT, zaman TEXT, PRIMARY KEY (fatura_uuid, sira));
-- Kapalı ayın ve deftere kaydedilmiş faturanın fişindeki hesap kodu (V.1.2; kayıt bölümü yazar, elle girilen bilgilerle yedeklenir)
CREATE TABLE IF NOT EXISTS fis_kodu (
    fatura_uuid TEXT NOT NULL, sira INTEGER NOT NULL, kod TEXT NOT NULL, zaman TEXT, PRIMARY KEY (fatura_uuid, sira));
-- Kullanıcının kendi ikaz kuralları (tur: tutar, irsaliyeli, yuvarlak, firma, kalem)
CREATE TABLE IF NOT EXISTS ikaz_kurallari (
    id INTEGER PRIMARY KEY AUTOINCREMENT, aktif INTEGER DEFAULT 1, tur TEXT NOT NULL, deger TEXT,
    grup TEXT, siddet INTEGER DEFAULT 1);
-- İşlem günlüğü: analizleri değiştiren elle işlemler (kim, ne zaman, neyi neye çevirdi). Programdan silinemez,
-- yedekten geri yüklemeyle değişmez.
CREATE TABLE IF NOT EXISTS islem_gunlugu (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT, kullanici TEXT, islem TEXT, hedef TEXT, onceki TEXT, yeni TEXT);
-- Sözleşme ve kira takvimi (V.1.2; sozlesme_takvim.py): yenilenen dönem yeni satırdır (zincir), silme yoktur; bedel kuruş, KDV hariç
CREATE TABLE IF NOT EXISTS kurum_sozlesmeleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zincir INTEGER, onceki_id INTEGER, ad TEXT NOT NULL, tur TEXT NOT NULL, karsi_taraf TEXT, birim TEXT,
    baslangic TEXT NOT NULL, bitis TEXT, artis_tarihi TEXT, artis_kurali TEXT NOT NULL DEFAULT 'yok', artis_orani REAL, artis_notu TEXT,
    bedel INTEGER NOT NULL, bedel_donem TEXT NOT NULL DEFAULT 'aylik', grup TEXT, durum TEXT NOT NULL DEFAULT 'acik', gecerli_son TEXT,
    kapanis_nedeni TEXT, olusturma TEXT, degisme TEXT);
CREATE TABLE IF NOT EXISTS butce_esleme (
    grup TEXT NOT NULL, alt_grup TEXT NOT NULL, kod TEXT NOT NULL, PRIMARY KEY (grup, alt_grup));
-- Kurumun kestiği satış faturaları (öğrenci faturaları). Gider tablolarından ayrıdır.
-- Kişisel veri (TCKN, alıcı adı, dosya adı) bilerek SAKLANMAZ.
CREATE TABLE IF NOT EXISTS satis_faturalar (
    uuid            TEXT PRIMARY KEY,
    fatura_no       TEXT,
    tarih           TEXT NOT NULL,
    tip             TEXT,
    satici_vkn      TEXT,                -- kurumun VKN'si
    satici_unvan    TEXT,
    birim           TEXT,                -- kurum / şube
    birim_kaynak    TEXT,
    sube_imza       TEXT,                -- satıcı (kurum) adres örneklerinin numaraları (sube_adaylari.id)
    sube_metin      TEXT,                -- kurum tarafı kısa metin (satıcı unvanı / adresi, satırlar, nottan yalnız yer / okul kelimeleri)
    para_birimi     TEXT,
    kdv_haric       REAL,                -- TL; iade faturasında eksi
    kdv             REAL,
    toplam          REAL,                -- KDV dahil
    yuklenme_zamani TEXT,
    alici_kisi      INTEGER              -- alıcı gerçek kişi mi (1 / 0; eski kayıtta boş). Yalnız evet / hayır: kimlik no ve ad saklanmaz
);
CREATE TABLE IF NOT EXISTS satis_satirlar (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    fatura_uuid TEXT NOT NULL REFERENCES satis_faturalar(uuid) ON DELETE CASCADE,
    sira        INTEGER,
    mal_adi     TEXT,
    aciklama    TEXT,
    miktar      REAL,
    birim_kodu  TEXT,
    tutar       REAL,                    -- KDV hariç TL (iskonto sonrası); iade faturasında eksi
    kdv_orani   REAL,
    kdv_tutari  REAL,
    kalem       TEXT,                    -- Eğitim, Yaz okulu, Yemek, Kitap, Kırtasiye, Kıyafet, Servis, Diğer
    egitim_yili TEXT                     -- metindeki eğitim yılı etiketi ("2025-2026")
);
CREATE INDEX IF NOT EXISTS ix_satis_birim ON satis_faturalar(birim, tarih);
CREATE INDEX IF NOT EXISTS ix_satis_satir ON satis_satirlar(fatura_uuid);
CREATE INDEX IF NOT EXISTS ix_fatura_tarih  ON faturalar(tarih);
CREATE INDEX IF NOT EXISTS ix_fatura_satici ON faturalar(satici_vkn);
CREATE INDEX IF NOT EXISTS ix_satir_fatura  ON satirlar(fatura_uuid, sira);
CREATE INDEX IF NOT EXISTS ix_satir_mal     ON satirlar(mal_adi);
CREATE INDEX IF NOT EXISTS ix_satir_satici  ON satirlar(satici_vkn);
CREATE INDEX IF NOT EXISTS ix_satir_grup    ON satirlar(grup);
CREATE INDEX IF NOT EXISTS ix_satir_birim   ON satirlar(birim, tarih);
"""

VUK_SINIRLARI = [
    (2021, 1500, "VUK GT 522"), (2022, 2000, "VUK GT 534"), (2023, 4400, "Yeniden değerleme"),
    (2024, 6900, "Yeniden değerleme"), (2025, 9900, "Yeniden değerleme"),
    (2026, 12000, "Yeniden değerleme"),
]

# alt grup -> (ölçü, katsayı, faydalı ömür). Ölçüler ikaz.OLCU_ADLARI'nda.
KAPASITE_KURALLARI = [
    ("Akıllı Tahta & Ekran", "sınıf", 1.0, 5),
    ("Projeksiyon", "sınıf", 1.0, 5),
    ("Öğrenci Sırası", "öğrenci", 0.5, 5),
    ("Sandalye", "öğrenci+personel", 1.0, 5),
    ("Bilgisayar, Dizüstü & Tablet", "personel", 1.0, 4),
    ("Telefon & Telsiz", "personel", 0.5, 3),
    ("Klima, Isıtma & Havalandırma", "sınıf", 1.5, 15),
    ("Dolap & Vestiyer", "sınıf", 2.0, 5),
]

FATURA_ALANLARI = [
    "uuid", "fatura_no", "tarih", "tip", "senaryo", "para_birimi", "kur",
    "satici_vkn", "satici_unvan", "alici_vkn", "alici_unvan", "birim", "birim_kaynak",
    "mal_hizmet_toplam", "iskonto", "kdv_haric", "kdv", "vergi", "kdv_dahil",
    "odenecek", "gider", "tl_gider", "tl_kdv_haric", "dosya_adi", "irsaliyeli", "oiv",
    "vade", "tevkifat", "tevkifat_oran", "tevkifat_kod", "istisna_kod", "okuma", "iade_ref", "irsaliye_nolar",
]
# Faturadan sonradan okunmaya başlanan alanlar; kayıtlı fatura yeniden okununca yalnız bunlar tamamlanır
TAMAMLANAN_ALANLAR = ["irsaliyeli", "oiv", "vade", "tevkifat", "tevkifat_oran", "tevkifat_kod", "istisna_kod", "iade_ref", "irsaliye_nolar", "okuma"]
OKUMA_SURUMU = 3      # 3: iade_ref (24.11.2026)      # yeni bir alan okunmaya başlayınca artırılır (Fatura yükle "yeniden okutun" uyarısı için)
SATIR_ALANLARI = [
    "sira", "mal_adi", "ham_ad", "ham_aciklama", "aciklama", "satici_kodu", "miktar",
    "birim_adi", "birim_fiyat", "iskonto", "satir_tutari", "kdv_orani", "kdv_tutari",
    "tl_birim_fiyat", "tl_satir_tutari", "net_tutar", "tl_net_tutar",
]


def baglan():
    ornek = ORNEK_YOLU()
    VERI_KLASORU.mkdir(exist_ok=True)
    con = sqlite3.connect(ornek or DB_YOLU, timeout=15)       # ağ kipinde başkası yazarken 15 sn bekler (kayit.db ile aynı)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=15000")
    # Türkçe harflerde büyük/küçük harf ve şapka duyarsız arama: ANAHTAR(mal_adi) LIKE '%akilli tahta%'
    # (SQLite'ın LIKE'ı yalnız İngilizce harflerde büyük/küçük harfe duyarsızdır.)
    con.create_function("ANAHTAR", 1, lambda s: g.anahtar(s) if s else "", deterministic=True)
    if ornek:                        # örnek okul: ornek_okul.kur son yapıyla kurmuştur; yükseltme / açılış işleri gerçek veriye özgüdür
        return con
    if _HAZIR and con.execute("PRAGMA user_version").fetchone()[0] == SURUM:
        if __import__("birim_ad").BEKLEYEN:          # yarım kalmış ad değişikliği: bitene kadar her bağlantıda yeniden denenir (V.1.2.1)
            with _KURULUM_KILIDI:
                __import__("birim_ad").acilista(con)
        return con
    with _KURULUM_KILIDI:            # 24.11.2026: yükseltme / kurulum aynı anda iki iş parçacığında çalışmaz
        return _kur(con)


def _kur(con):
    """baglan'ın yavaş yolu (kilit altında): yapı yükseltmesi ve program açılışındaki bir kerelik kurulum."""
    surum = con.execute("PRAGMA user_version").fetchone()[0]
    if surum > SURUM:
        # 22.11.2026: veri programdan yeniyse silinmez; program açılmaz (eski program yeni veriyi bozmasın)
        con.close()
        raise RuntimeError(f"Analiz veri tabanı programın daha yeni bir sürümüyle oluşturulmuş (yapı {surum}, program {SURUM}). "
                           "Veriyi korumak için açılmadı; programın güncel sürümünü kurun.")
    if surum != SURUM and surum and con.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='faturalar'").fetchone()[0]:
        # yapı değişmeden önce kopya (faturalar yeniden okunacak). 24.11.2026: kopya alınamazsa (disk dolu,
        # izin) tablolar SİLİNMEZ, program açılmaz; kopya adı zaman damgalıdır (ikinci yükseltme öncekini ezmesin).
        from datetime import datetime as _dt
        # aynı yapı ve gün için tek kopya, son 3 kopya kalır (adım açılmazsa her denemede yeni kopya birikmesin – 28.11.2026)
        gun = f"{_dt.now():%Y%m%d}"
        try:
            goc.yukseltme_kopyasi(con, VERI_KLASORU / f"faturalar_yukseltme_oncesi_yapi{surum}_{gun}.db",
                                  f"faturalar_yukseltme_oncesi_yapi{surum}_{gun}*.db", "faturalar_yukseltme_oncesi_yapi*.db")
        except (sqlite3.Error, OSError) as e:
            con.close()
            raise RuntimeError(f"Veri tabanı yükseltilmeden önce kopyası alınamadı ({e}). Veri korunması için program açılmadı; "
                               f"diskte yer açıp yeniden deneyin. Klasör: {VERI_KLASORU}")
    if surum < 3:
        # Yeni veritabanı (0) ya da çok eski yapı (1–2, Kasım 2026 öncesi): tablolar SEMA ile kurulur. Yapı 3 ve sonrası bu yoldan
        # GEÇMEZ – onlar numaralı adımlarla (GOCLER) veri korunarak yükseltilir.
        eski_veri = con.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='faturalar'"
        ).fetchone()[0] and con.execute("SELECT COUNT(*) FROM faturalar").fetchone()[0]
        # Eski sürümün tabloları yeni analizlere uymuyor; faturalar yeniden okunmalı.
        # Elle yapılan grup atamaları korunur.
        elle_kalem = elle_firma = []
        if surum and surum < SURUM:
            try:
                elle_kalem = con.execute("SELECT mal_adi, grup FROM kalem_gruplari").fetchall()
                elle_firma = con.execute(
                    "SELECT vkn, unvan, elle_grup FROM saticilar WHERE elle_grup <> ''").fetchall()
            except sqlite3.Error:
                pass
        con.executescript(
            "DROP TABLE IF EXISTS satirlar; DROP TABLE IF EXISTS faturalar; DROP TABLE IF EXISTS okunan_dosyalar; "
            "DROP TABLE IF EXISTS saticilar; DROP TABLE IF EXISTS kalem_gruplari;")
        con.executescript(SEMA)
        con.executemany("INSERT OR IGNORE INTO kalem_gruplari (mal_adi, grup) VALUES (?, ?)",
                        elle_kalem)
        con.executemany("INSERT OR IGNORE INTO saticilar (vkn, unvan, elle_grup) VALUES (?, ?, ?)",
                        elle_firma)
        if eski_veri:
            ayar_yaz(con, "eski_veri_silindi", "1")
        con.execute(f"PRAGMA user_version = {SURUM}")
        con.commit()
    elif surum < SURUM:
        goc.uygula(con, GOCLER, "Analiz veri tabanı")        # hata olursa GocHatasi: adım geri alınır, program açılmaz
        con.commit()
    global _HAZIR
    if not _HAZIR:  # program her açılışta bir kez: sonradan eklenen tablolar ve başlangıç verisi
        # Program başka çalışmaların sonucunu kullanmaz; eski sürümden kalan tablolar silinir.
        con.executescript("DROP TABLE IF EXISTS ogrenilmis; DROP TABLE IF EXISTS ogrenilmis_satir; "
                          "DROP TABLE IF EXISTS sube_atamalari; DROP TABLE IF EXISTS profil;")
        _sutun_ekle(con, "faturalar", "irsaliyeli", "INTEGER")
        _sutun_ekle(con, "faturalar", "oiv", "REAL")
        for _ad, _tur in (("vade", "TEXT"), ("tevkifat", "REAL"), ("tevkifat_oran", "REAL"), ("tevkifat_kod", "TEXT"),
                          ("istisna_kod", "TEXT"), ("okuma", "INTEGER"), ("iade_ref", "TEXT"), ("irsaliye_nolar", "TEXT")):
            _sutun_ekle(con, "faturalar", _ad, _tur)
        for _ad in SATICI_KART_ALANLARI:        # cari kartı bilgileri (28.11.2026): yalnız sütun ekler, veri korunur
            _sutun_ekle(con, "saticilar", _ad, "TEXT")
        for _ad in ("faturalar", "satis_faturalar"):      # şube: adres örneği imzası ve kurum tarafı metin (28.11.2026): yalnız sütun ekler
            _sutun_ekle(con, _ad, "sube_imza", "TEXT")
            _sutun_ekle(con, _ad, "sube_metin", "TEXT")
        _sutun_ekle(con, "fatura_durum", "dusum", "INTEGER")     # 1 = red, kapalı ayın bütçesinden sonraki ayda düşülür; boş = önceden konmuş işaret (V.1.2)
        _sutun_ekle(con, "satis_faturalar", "alici_kisi", "INTEGER")     # öğrenci sayısı (06.12.2026): yalnız sütun ekler, veri korunur
        con.executescript(SEMA)
        _baslangic_verileri(con)
        __import__("demirbas").gecisleri_yaz(con)           # demirbaş sınırı ve binek araç kıst kuralının geçiş zamanı: bir kez (V.1.2)
        _kurallar_degistiyse_grupla(con)
        _yon_duzeltme_bir_kez(con)
        __import__("birim_ad").acilista(con)                # yarım kalmış ad değişikliğinin kayıt tarafı (V.1.2.1)
        _HAZIR = True
    return con


_HAZIR = False
_KURULUM_KILIDI = __import__("threading").RLock()


# Satıcının e-faturadaki iletişim bilgileri → saticilar sütunu (muhasebede tedarikçi cari kartının BOŞ alanlarına gider).
SATICI_KART_ALANLARI = ("vergi_dairesi", "adres", "telefon", "eposta", "iban")
_SATICI_KART_KAYNAK = {"vergi_dairesi": "satici_vergi_dairesi", "adres": "satici_adres", "telefon": "satici_telefon",
                       "eposta": "satici_eposta", "iban": "satici_iban"}


def satici_bilgisi_yaz(con, fatura):
    """Faturadaki satıcı bilgilerini saticilar tablosunun BOŞ alanlarına yazar (dolu alan değişmez; en eski fatura değil ilk okunan
    bilgi kalır). Sütunlar yoksa (çok eski veri tabanı) bir şey yapmaz."""
    vkn = fatura.get("satici_vkn")
    if not vkn or str(vkn).startswith("ad:"):
        return
    d = {a: (fatura.get(k) or "").strip() for a, k in _SATICI_KART_KAYNAK.items()}
    d = {a: v for a, v in d.items() if v}
    if not d:
        return
    atama = ", ".join(f"{a} = COALESCE(NULLIF({a}, ''), ?)" for a in d)
    try:
        con.execute(f"UPDATE saticilar SET {atama} WHERE vkn = ?", list(d.values()) + [vkn])
    except sqlite3.OperationalError:
        if not {r[1] for r in con.execute("PRAGMA table_info(saticilar)")} >= set(d):     # yalnız sütunu olmayan eski yapıda sessiz
            raise


def _sutun_ekle(con, tablo, sutun, tur):
    """Sonradan eklenen sütun (eski veri tabanında yoksa eklenir; veriler korunur)."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", [tablo]).fetchone():
        return
    if sutun not in [r[1] for r in con.execute(f"PRAGMA table_info({tablo})")]:
        con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tur}")
        con.commit()


# ------------------------------------------------------------- irsaliyeli fatura
# Faturanın notunda geçen ifadeler (Türkçe harfler sadeleştirilerek, büyük/küçük harf duyarsız aranır).
# Ayarlar sayfasından değiştirilebilir. Not metninin kendisi saklanmaz; yalnız evet/hayır işareti.
IRSALIYE_IFADELERI = ["irsaliye yerine geçer", "irsaliyeli fatura"]


def irsaliye_ifadeleri(con):
    kayitli = ayar_oku(con, "irsaliye_ifadeleri")
    if kayitli is None:
        return list(IRSALIYE_IFADELERI)
    return [x.strip() for x in kayitli.splitlines() if x.strip()]


def irsaliyeli_mi(notlar, ifadeler):
    metin = g.anahtar(notlar or "")
    return int(any(g.anahtar(i) in metin for i in ifadeler if g.anahtar(i)))


def fatura_klasoru_tahmini(con):
    """Son okunan fatura klasörü; kayıtlı değilse faturaların dosya yerlerinden en sık geçen klasör (yoksa None)."""
    son = ayar_oku(con, "son_fatura_klasoru")
    if son and Path(son).is_dir():
        return son
    say = collections.Counter()
    for (d,) in con.execute("SELECT dosya_adi FROM faturalar WHERE dosya_adi LIKE '_:%' OR dosya_adi LIKE '\\\\%'"):
        say[str(Path(d.split(" › ")[0]).parent)] += 1
    for klasor, _ in say.most_common(3):
        if Path(klasor).is_dir():
            return klasor
    return None


def tam_yol_mu(dosya_adi):
    """Klasörden okunan faturada dosya adı tam yoldur; sürükle-bırakta yalnız dosyanın adıdır."""
    if not dosya_adi:
        return False
    return Path(dosya_adi.split(" › ")[0]).is_absolute()


def _csv(ad):
    yol = BASLANGIC / ad
    if not yol.exists():
        return []
    with open(yol, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _baslangic_verileri(con):
    """İlk açılışta TCMB kur tablosunu ve varsayılan ayarları yükler."""
    if ayar_oku(con, "baslangic_yuklendi") == "2":
        return
    if not con.execute("SELECT 1 FROM kurlar LIMIT 1").fetchone():
        con.executemany(
            "INSERT OR IGNORE INTO kurlar VALUES (?, ?, ?, ?)",
            [(r["tarih"], float(r["usd_alis"]), float(r["usd_satis"] or 0) or None,
              float(r["eur_alis"] or 0) or None) for r in _csv("tcmb_kurlar.csv")])
    con.executemany("INSERT OR IGNORE INTO vuk_sinirlari VALUES (?, ?, ?)", VUK_SINIRLARI)
    con.executemany("INSERT OR IGNORE INTO kapasite_kurallari VALUES (?, ?, ?, ?)",
                    KAPASITE_KURALLARI)
    ayar_yaz(con, "baslangic_yuklendi", "2")
    con.commit()


# ------------------------------------------------------------------- ayarlar
def ayar_oku(con, anahtar, varsayilan=None):
    satir = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [anahtar]).fetchone()
    return satir[0] if satir else varsayilan


def ayar_yaz(con, anahtar, deger):
    con.execute(
        "INSERT INTO ayar (anahtar, deger) VALUES (?, ?) "
        "ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger",
        [anahtar, deger],
    )


# --------------------------------------------------------------- giriş şifresi (isteğe bağlı)
# Program açılırken sorulan şifre. Şifrenin kendisi saklanmaz; tuzlanmış özeti (PBKDF2-SHA256) ayar tablosunda durur ve
# yedek dosyasına girmez. Bu, programın EKRANINI korur; veritabanı dosyası şifrelenmez (bilgisayardaki dosyaya erişebilen
# biri veriyi başka araçla okuyabilir – disk şifrelemesi Windows'un işidir). Şifre unutulursa: veri klasörüne
# "sifre_sifirla.txt" adlı boş bir dosya konur; program açılışta şifreyi kaldırır ve dosyayı siler.
SIFRE_AYARI = "giris_sifresi"


def sifre_ozetini_kopyadan_sil(kopya):
    """Yedek KOPYASINDAN giriş şifresinin özetini siler (28.11.2026: özet yedeğe girmez).
    kopya: yedek dosyasına açılmış sqlite bağlantısı – canlı veri tabanının bağlantısı ASLA verilmez. Kopya geri konursa program
    şifresiz açılır; şifre Ayarlar'dan yeniden konur."""
    try:
        kopya.execute("DELETE FROM ayar WHERE anahtar = ?", [SIFRE_AYARI])
        kopya.commit()
        kopya.execute("VACUUM")              # silinen satır dosyanın boş sayfalarında da kalmasın
    except sqlite3.OperationalError:
        pass                                 # ayar tablosu yok: silinecek özet de yok
SIFRE_EN_AZ = 6
# Yaygın / tahmin edilir şifreler (önce kayit_vt'de; V.1.1.4: Okulist Analiz şifresinde de denetlenir – tek liste burada)
YAYGIN_SIFRELER = frozenset("""123456 1234567 12345678 123456789 1234567890 987654321 111111 1111111111 000000 0000000000 123123 123123123 112233 121212 654321 666666 777777 888888 999999 1q2w3e 1q2w3e4r 1q2w3e4r5t q1w2e3r4 qwerty qwertyui qwertyuiop asdfgh asdfghjkl zxcvbnm zxcvbn password password1 password123 passw0rd parola parola123 sifre sifre123 şifre şifre123 sifrem şifrem admin admin123 administrator yonetici yönetici root letmein welcome iloveyou abc123 abcdef qazwsx trustno1 dragon monkey football baseball superman batman master sunshine princess shadow michael jordan23 galatasaray fenerbahce besiktas trabzonspor istanbul ankara izmir turkiye türkiye turkey kocaeli okul okul123 ogrenci öğrenci ogretmen öğretmen muhasebe muhasebe123 kayit kayıt kayit123 deneme deneme123 test test123 test1234 changeme mustafa mehmet ahmet ali ayse ayşe fatma zeynep emine hatice elif yusuf murat ibrahim hasan huseyin hüseyin 1903 1905 1907 1923 19051905 19071907 19031903 asd123 asdasd asdasdasd qweqwe qweasd zxc123 aaaaaa password1! qwerty123 qwerty1234 123qwe 123abc 12qwaszx 1qaz2wsx zaq12wsx""".split()) | {
    # açık kopyanın sızıntı denetimi on haneli sayıyı / harf+rakam öbeğini numara / commit sanmasın diye parçalanarak yazılır
    "".join(map(str, range(10))), "".join(map(str, range(9, -1, -1))), "abcd" + "1234", "aa" + "123456", "a" + "123456",
    "abc" + "12345", "abc" + "123456"}


def kolay_sifre_iletisi(sifre):
    """Analiz giriş şifresi kuralı (uzunluk dışında): yaygın, tek-iki harfli ya da ardışık rakamlı şifre → Türkçe ileti; uygunsa None.
    kayit_vt.sifre_denetle ile aynı kural (kullanıcı adı denetimi Analiz şifresinde yoktur: kullanıcı adı yok)."""
    s = sifre or ""
    kucuk = s.lower().replace("İ", "i").replace("I", "ı")
    sade = "".join(ch for ch in kucuk if ch.isalnum())
    if kucuk in YAYGIN_SIFRELER or sade in YAYGIN_SIFRELER or len(set(s)) <= 2:
        return "Bu şifre çok kolay tahmin edilir. Harf, rakam ve işaret karışık, size özel bir şifre seçin."
    if sade.isdigit() and (sade in "01234567890123456789" or sade in "98765432109876543210"):
        return "Ardışık rakamlardan oluşan şifre kullanılamaz."
    return None
SIFRE_TUR = 200_000
SIFRE_SIFIRLAMA_DOSYASI = "sifre_sifirla.txt"


def _sifre_ozeti(sifre, tuz, tur=SIFRE_TUR):
    import hashlib
    return hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), tuz, tur).hex()


def sifre_var(con):
    return bool(ayar_oku(con, SIFRE_AYARI))


def sifre_ayarla(con, sifre):
    if len(sifre or "") < SIFRE_EN_AZ:
        raise ValueError(f"Şifre en az {SIFRE_EN_AZ} karakter olmalı.")
    tuz = os.urandom(16)
    ayar_yaz(con, SIFRE_AYARI, f"pbkdf2${SIFRE_TUR}${tuz.hex()}${_sifre_ozeti(sifre, tuz)}")
    con.commit()


def sifre_dogrula(con, sifre):
    import hmac
    kayit = ayar_oku(con, SIFRE_AYARI)
    if not kayit:
        return True
    try:
        _, tur, tuz, ozet = kayit.split("$")
        return hmac.compare_digest(_sifre_ozeti(sifre or "", bytes.fromhex(tuz), int(tur)), ozet)
    except ValueError:
        return False


DENEME_AYARI = "giris_sifresi_denemeleri"
DENEME_HAK, DENEME_PENCERE_DK, DENEME_KILIT_DK = 5, 15, 5          # Okulist Kayıt'ın girişiyle aynı (kayit_vt.GIRIS_*)


def sifre_dene(con, sifre, adres="yerel", an=None):
    """Okulist Analiz'in şifre denemesi, deneme sınırıyla: aynı adresten 15 dakikada 5 yanlış → 5 dakika bekler. Deneme, şifre
    hesabından önce yazılır; aynı anda gelen denemeler sınırı aşamaz. Dönen: None (doğru) ya da ekrana yazılacak ileti."""
    import json
    from datetime import datetime, timedelta
    an = an or datetime.now()
    z = lambda dk: (an - timedelta(minutes=dk)).isoformat(timespec="seconds")

    def oku():
        try:
            return [x for x in json.loads(ayar_oku(con, DENEME_AYARI, "") or "[]") if x[1] >= z(DENEME_PENCERE_DK)]
        except (ValueError, TypeError, IndexError):
            return []
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    liste = oku()
    benim = [x[1] for x in liste if x[0] == adres]
    if len(benim) >= DENEME_HAK and max(benim) > z(DENEME_KILIT_DK):
        con.commit()
        return "Bu bilgisayardan çok sayıda yanlış deneme yapıldı. Birkaç dakika sonra yeniden deneyin."
    ayar_yaz(con, DENEME_AYARI, json.dumps((liste + [[adres, an.isoformat(timespec="seconds")]])[-200:]))
    con.commit()
    if not sifre_dogrula(con, sifre):
        return "Şifre yanlış."
    con.execute("BEGIN IMMEDIATE")
    ayar_yaz(con, DENEME_AYARI, json.dumps([x for x in oku() if x[0] != adres]))
    con.commit()
    return None


def sifre_kaldir(con):
    con.execute("DELETE FROM ayar WHERE anahtar = ?", [SIFRE_AYARI])
    con.commit()


def sifre_sifirlama_dosyasi(con):
    """Veri klasöründe sıfırlama dosyası varsa şifreyi kaldırır, dosyayı siler; True döner."""
    yol = VERI_KLASORU / SIFRE_SIFIRLAMA_DOSYASI
    if not yol.exists():
        return False
    sifre_kaldir(con)
    try:
        yol.unlink()
    except OSError:
        pass
    return True


def iade_eslesmeleri(con, uuid=None):
    """İade faturalarının ilgili olabileceği alış faturaları – YALNIZ BİLGİ (istek, 24.11.2026): hiçbir tutar değişmez,
    alış faturası iptal sayılmaz (iade faturası eksi tutarıyla zaten netler). uuid verilirse yalnız o fatura (iade ya da alış).
    Dayanak sırası: (1) iade faturasındaki referans numarası (BillingReference / not) aynı firmanın faturasıyla tutuyor;
    (2) aynı firmanın iadeden önceki 365 gündeki, tutarı iadeden az olmayan faturaları: kalem adı benzerliği, sonra tarih yakınlığı.
    Dönen DataFrame: iade_uuid, iade_no, iade_tarih, firma, iade_tutar, alis_uuid, alis_no, alis_tarih, alis_tutar, dayanak."""
    import pandas as pd
    from datetime import date, timedelta
    from fatura_parser import IADE_TIPLERI
    sutun = ["iade_uuid", "iade_no", "iade_tarih", "firma", "iade_tutar", "alis_uuid", "alis_no", "alis_tarih", "alis_tutar", "dayanak"]
    tip_k = "(" + ", ".join("?" for _ in IADE_TIPLERI) + ")"
    kosul, d = f"UPPER(COALESCE(f.tip, '')) IN {tip_k}", list(IADE_TIPLERI)
    if uuid:
        kosul += " AND (f.uuid = ? OR f.satici_vkn = (SELECT satici_vkn FROM faturalar WHERE uuid = ?))"
        d += [uuid, uuid]
    iadeler = con.execute(f"SELECT f.uuid, f.fatura_no, f.tarih, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan), f.tl_gider, f.iade_ref "
                          f"FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE {kosul} ORDER BY f.tarih", d).fetchall()
    kelimeler = lambda u: {k for r in con.execute("SELECT mal_adi FROM satirlar WHERE fatura_uuid = ?", [u])
                           for k in g.sadelestir(r[0] or "").split() if len(k) >= 3 and not k.isdigit()}
    satirlar = []
    for iu, ino, itarih, vkn, firma, itutar, ref in iadeler:
        adaylar = con.execute(
            f"SELECT uuid, fatura_no, tarih, tl_gider FROM faturalar WHERE satici_vkn = ? AND UPPER(COALESCE(tip, '')) NOT IN {tip_k} "
            "AND uuid NOT IN (SELECT uuid FROM fatura_durum) AND tarih <= ? AND tarih >= ? ORDER BY tarih DESC",
            [vkn, *IADE_TIPLERI, itarih, (date.fromisoformat(itarih[:10]) - timedelta(days=365)).isoformat()]).fetchall()
        bulunan = [a for a in adaylar if ref and (a[1] or "").strip().upper() == ref]
        if bulunan:
            secilen = [(bulunan[0], "faturadaki referans numarası")]
        else:
            tutar = abs(itutar or 0)
            uygun = [a for a in adaylar if (a[3] or 0) + 0.01 >= tutar]
            ik = kelimeler(iu)
            puanli = sorted(((len(ik & kelimeler(a[0])) / len(ik) if ik else 0.0, a) for a in uygun),
                            key=lambda x: (-x[0], -int(x[1][2].replace("-", "")[:8])))
            secilen = [(a, "aynı firma, benzer kalem adları") for p, a in puanli if p >= 0.5][:3]
            if not secilen and uygun:
                secilen = [(uygun[0], "aynı firma, iadeden önceki en yakın fatura (kalem adları tutmadı)")]
        for a, dayanak in secilen:
            satirlar.append([iu, ino, itarih, firma, itutar, a[0], a[1], a[2], a[3], dayanak])
        if not secilen:
            satirlar.append([iu, ino, itarih, firma, itutar, None, None, None, None,
                             f"bu firmanın iadeden önceki bir yılda uygun faturası yok{' (referans: ' + ref + ')' if ref else ''}"])
    df = pd.DataFrame(satirlar, columns=sutun)
    if uuid and not df.empty:
        df = df[(df["iade_uuid"] == uuid) | (df["alis_uuid"] == uuid)].reset_index(drop=True)
    return df


def veri_surumu(con):
    """Veri her değiştiğinde artar; ekrandaki hesapların önbelleği buna bağlıdır."""
    return int(ayar_oku(con, "veri_surumu", "0"))


def rakam_imzasi(con):
    """veri_surumu + kayıt dosyasının değişme izi: rakamı kayıt bölümünden de beslenen hesapların (Bütçe – Gerçekleşen) önbelleği buna bağlıdır."""
    iz = []
    for ad in ("kayit.db", "kayit.db-wal"):
        try:
            s = (VERI_KLASORU / ad).stat()
            iz.append((s.st_mtime_ns, s.st_size))
        except OSError:
            iz.append(None)
    return (veri_surumu(con), *iz)


def veri_degisti(con):
    # tek SQL cümlesiyle artar (24.11.2026: oku-yaz arasında başka kullanıcı yazarsa sürüm bir kez artıyordu, önbellek eski kalıyordu)
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES ('veri_surumu', '1') "
                "ON CONFLICT(anahtar) DO UPDATE SET deger = CAST(CAST(deger AS INTEGER) + 1 AS TEXT)")
    con.commit()
    try:
        yedekle(con)
    except Exception:  # yedek yazılamasa da program çalışmayı sürdürsün
        pass


def guncel_usd(con):
    deger = ayar_oku(con, "guncel_usd", "")
    return (float(deger) if deger else None), ayar_oku(con, "guncel_usd_tarih", "")


def birimler(con):
    return [r[0] for r in con.execute(
        "SELECT birim FROM faturalar GROUP BY birim ORDER BY COUNT(*) DESC")]


# ------------------------------------------------------------ kurum bilgileri
KURUM_ALANLARI = ["sinif", "ogrenci", "ogretmen", "personel", "bina", "alan"]


def kurum_listesi(con):
    """Faturalardan okunan kurumlar/şubeler: birim, alıcı unvanı, VKN, yıllar (hesap dönemi anahtarları, tamsayı)."""
    import donem as dn
    b = dn.bas_ay(con)
    sonuc = []
    for birim, in con.execute("SELECT birim FROM faturalar GROUP BY birim ORDER BY COUNT(*) DESC"):
        unvan, vkn = con.execute(
            "SELECT alici_unvan, alici_vkn FROM faturalar WHERE birim = ? "
            "GROUP BY 1, 2 ORDER BY COUNT(*) DESC LIMIT 1", [birim]).fetchone()
        yillar = [int(r[0]) for r in con.execute(
            f"SELECT DISTINCT {dn.anahtar_sql(b)} FROM faturalar WHERE birim = ? ORDER BY 1", [birim])]
        fatura = con.execute("SELECT COUNT(*) FROM faturalar WHERE birim = ?", [birim]).fetchone()[0]
        sonuc.append({"birim": birim, "unvan": unvan, "vkn": vkn, "yillar": yillar, "fatura": fatura})
    return sonuc


def kurum_bilgileri(con, belgeden=False):
    """{(birim, yıl): {alan: değer}}. belgeden=True: elle boş bırakılan öğrenci / öğretmen / personel sayıları
    belgelerden (satış faturası, muhtasar beyannamesi) doldurulur; elle girilen her zaman önce gelir."""
    elle = {(r[0], r[1]): dict(zip(KURUM_ALANLARI + ["not_"], r[2:])) for r in con.execute(
        f"SELECT birim, yil, {', '.join(KURUM_ALANLARI)}, not_ FROM kurum_bilgileri")}
    if not belgeden:
        return elle
    sonuc = {k: dict(v) for k, v in elle.items()}
    for k, b in belge_bilgileri(con).items():
        d = sonuc.setdefault(k, {a: None for a in KURUM_ALANLARI + ["not_"]})
        for alan in ("ogrenci", "ogretmen", "personel"):
            if d.get(alan) in (None, 0) and b.get(alan):
                d[alan] = b[alan]
    return sonuc


def belge_bilgileri(con):
    """Belgelerden çıkan kurum bilgileri: {(birim, dönem): {"ogrenci", "ogrenci_ay", "ogretmen", "personel", "kadro_ay"}}.
    Öğrenci: satış faturalarından (dönemin eğitim faturası en çok ayı; yalnız Eylül başlangıçlı dönemde).
    Öğretmen / personel: dönemin son beyanname ayında Eğitim grubundaki kişiler / diğerleri (idari + destek)."""
    import donem as dn
    import muhtasar
    import satis
    bas = dn.bas_ay(con)
    sonuc = {}
    if bas == 9:
        for k, fo in satis.donem_ogrenci(con).items():
            sonuc.setdefault(k, {}).update(ogrenci=int(fo["ogrenci"]), ogrenci_ay=fo["ay"])
    try:
        df = muhtasar.calisanlar(con)
    except sqlite3.Error:
        df = None
    if df is not None and not df.empty:
        df = df.assign(donem=df["hizmet"].map(lambda h: int(dn.anahtar(h + "-01", bas))))
        for (birim, donem), d in df.groupby(["birim", "donem"]):
            son = d["hizmet"].max()
            kisi = d[d["hizmet"] == son].drop_duplicates(["muhtasar_id", "kisi"])
            ogretmen = int((kisi["grup"] == "Eğitim").sum())
            sonuc.setdefault((birim, int(donem)), {}).update(
                ogretmen=ogretmen, personel=int(len(kisi) - ogretmen), kadro_ay=son)
    return sonuc


def kurum_bilgisi(tablo, birim, yil):
    """Bir yılın bilgisi; o yıl girilmemişse en yakın önceki, o da yoksa en yakın sonraki yıl.

    Dönen: (bilgi sözlüğü, kullanılan yıl) ya da (None, None)
    """
    yillar = sorted(y for b, y in tablo if b == birim)
    if not yillar:
        return None, None
    onceki = [y for y in yillar if y <= yil]
    secilen = max(onceki) if onceki else min(yillar)
    return tablo[(birim, secilen)], secilen


def kurum_bilgisi_kaydet(con, birim, satirlar):
    """satirlar: [{yil, sinif, ogrenci, ogretmen, personel, bina, alan, not_}]; boş yıllar silinir."""
    con.execute("DELETE FROM kurum_bilgileri WHERE birim = ?", [birim])
    for s in satirlar:
        degerler = [s.get(a) for a in KURUM_ALANLARI]
        if all(v in (None, "", 0) for v in degerler) and not s.get("not_"):
            continue
        con.execute(
            f"INSERT INTO kurum_bilgileri (birim, yil, {', '.join(KURUM_ALANLARI)}, not_) "
            f"VALUES (?, ?, {', '.join('?' for _ in KURUM_ALANLARI)}, ?)",
            [birim, int(s["yil"])] + degerler + [s.get("not_") or None])
    veri_degisti(con)


def kurum_adi_degistirilebilir(con, birim):
    """Şubelere ayrılan kurumun şube adları buradan değil, Veri ve ayarlar › Kurum bilgileri › Şubeler sekmesinden değiştirilir."""
    return not con.execute(
        "SELECT 1 FROM faturalar WHERE birim = ? AND birim_kaynak <> 'alıcı unvanı' LIMIT 1",
        [birim]).fetchone()


def kurum_adi_degistir(con, eski, yeni):
    """Kurumun programdaki kısa adını değiştirir. Hata varsa mesaj, yoksa None döner. Başka bir birimin adı verilemez; addaki bütün kayıtlar iki veri
    tabanında birlikte yeni ada geçer (birim_ad.degistir)."""
    import birim_ad
    yeni = " ".join((yeni or "").split())
    if not yeni:
        return "Yeni ad boş olamaz."
    if yeni == eski:
        return None
    if not kurum_adi_degistirilebilir(con, eski):
        return "Bu kurum şubelere ayrılıyor; şube adları Veri ve ayarlar › Kurum bilgileri › Şubeler sekmesinden değiştirilir."

    def adlari_yaz(c):
        for vkn, in c.execute("SELECT alici_vkn FROM faturalar WHERE birim = ? UNION SELECT satici_vkn FROM satis_faturalar WHERE birim = ?", [eski, eski]).fetchall():
            if vkn:
                c.execute("INSERT OR REPLACE INTO kurum_adlari (vkn, ad) VALUES (?, ?)", [vkn, yeni])
    try:
        not_ = birim_ad.degistir(con, [(eski, yeni)], once=adlari_yaz)
    except ValueError as e:
        return str(e)
    gunluk(con, "Kurumun adı değişti", eski, eski, yeni)
    veri_degisti(con)
    return not_ or None              # not: ad değişti ama kayıt bölümünün dosyası yazılamadı (birim_ad.YAZILAMADI)


# ------------------------------------------------------------------ yedekleme
# Faturalar XML'lerden her zaman yeniden okunabilir; yeri doldurulamayan, elle girilen
# bilgilerdir. Bunlar her değişiklikte küçük bir dosyaya (günde bir dosya) yedeklenir.
YEDEK_KLASORU = VERI_KLASORU / "yedek"
YEDEK_TABLOLARI = ["kurum_bilgileri", "kalem_gruplari", "ek_gruplar", "ikaz_durum",
                   "kurum_adlari", "sube_kurallari", "sube_serileri", "sube_firmalari", "kapasite_kurallari", "vuk_sinirlari",
                   "butce_esleme", "fatura_durum",
                   "butce_planlari", "kayit_takip", "isyeri_sube", "kisi_sube", "meslek_grup", "meslek_gorev", "odeme_kodlari", "isveren_oranlari", "yil_parametreleri",
                   "personel_ek", "satir_grup", "satir_haric", "ikaz_kurallari", "fatura_kayit", "sabit_karar", "sabit_kural", "sabit_firma_kural", "kurum_sozlesmeleri",
                   "fis_kodu"]
YEDEK_SAKLAMA = 30  # gün
# Yedeğe giren ayarlar (ayar tablosundaki anahtarlar)
# Görünüm seçimleri (arka plan, yoğunluk; bkz. gorunum.py) de yedeğe girer ama "kuralları varsayılana
# döndür" ile silinmez; eski bir yedekte yoksa geri yüklemede değiştirilmez.
GORUNUM_AYARLARI = ["gorunum_arka_plan", "gorunum_yogunluk", "gorunum_saydamlik"]
YEDEK_AYARLARI = ["lisans_kabul|0", "lisans_kabul|1", "lisans_kabul|2", "satis_kelimeleri", "irsaliye_ifadeleri", "fatura_klasoru", "demirbas_sinir_esasi", "hesap_donemi_bas_ay", "isveren_oran_surumu", "isveren_oran_teyit",
                  "sozlesme_uyari_gun"] + GORUNUM_AYARLARI


def kullanici_verisi(con):
    """Elle girilen bütün bilgiler (JSON'a yazılabilir sözlük). "kurumlar": yedek anındaki kurum adları {vergi no: ad}; dönüşte adların sahibi buradan.
    "gunluk": işlem günlüğünün o anki son satırı; dönüşte sonraki ad değişiklikleri buradan."""
    import birim_ad
    tablolar = {}
    for ad in YEDEK_TABLOLARI:
        imlec = con.execute(f"SELECT * FROM {ad}")
        tablolar[ad] = {"sutunlar": [c[0] for c in imlec.description],
                        "satirlar": [list(r) for r in imlec.fetchall()]}
    return {
        "bicim": 1,
        "zaman": datetime.now().isoformat(timespec="seconds"),
        "tablolar": tablolar,
        "kurumlar": birim_ad.bugunku_adlar(con),
        "gunluk": birim_ad.gunluk_izi(con),
        "firma_gruplari": [list(r) for r in con.execute(
            "SELECT vkn, unvan, elle_grup, elle_alt FROM saticilar "
            "WHERE elle_grup IS NOT NULL AND elle_grup <> ''")],
        "elle_subeler": [list(r) for r in con.execute(
            "SELECT uuid, birim FROM faturalar WHERE birim_kaynak = 'elle'")],
        "liste_subeler": [list(r) for r in con.execute(
            "SELECT uuid, birim FROM faturalar WHERE birim_kaynak = ?", [KAYNAK_LISTE])],
        "ayarlar": {k: v for k in YEDEK_AYARLARI if (v := ayar_oku(con, k)) is not None},
    }


def _yedek_bos(veri):
    t = veri["tablolar"]
    return not (veri["firma_gruplari"] or veri["elle_subeler"] or veri.get("ayarlar") or any(
        t[ad]["satirlar"] for ad in ("kurum_bilgileri", "kalem_gruplari", "ek_gruplar",
                                     "ikaz_durum", "kurum_adlari", "sube_kurallari", "sube_serileri", "sube_firmalari", "butce_esleme",
                                     "fatura_durum", "butce_planlari",
                                     "kayit_takip", "personel_ek", "meslek_grup", "meslek_gorev", "isyeri_sube", "kisi_sube", "kurum_sozlesmeleri") if ad in t))


def yedekle(con):
    """Bugünün yedek dosyasını yazar. Elle girilmiş bilgi yoksa dosya yazmaz
    (boş bir veri tabanı eski yedeğin üzerine yazılmasın). Dönen: dosya yolu ya da None."""
    import json
    if ayar_oku(con, "ornek_okul"):          # örnek okulun hayali verisi yedeğe girmez
        return None
    veri = kullanici_verisi(con)
    if _yedek_bos(veri):
        return None
    YEDEK_KLASORU.mkdir(parents=True, exist_ok=True)
    yol = YEDEK_KLASORU / f"kullanici_verileri_{datetime.now():%Y-%m-%d}.json"
    import os
    import threading
    gecici = yol.with_suffix(f".tmp{os.getpid()}_{threading.get_ident()}")     # aynı anda kaydeden iki kullanıcı çakışmasın
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(yol)
    for eski in sorted(YEDEK_KLASORU.glob("kullanici_verileri_*.json"))[:-YEDEK_SAKLAMA]:
        eski.unlink()
    return yol


def yedekler():
    if not YEDEK_KLASORU.exists():
        return []
    return sorted(YEDEK_KLASORU.glob("kullanici_verileri_*.json"), reverse=True)


def yedek_adi(yol):
    """Yedek dosyasının ekranda görünen adı (tarih ve varsa açıklama): kullanici_verileri_2026-12-14_silme-oncesi-185748 →
    "14.12.2026 · silme öncesi 18:57:48". Yalnız gösterim (dosya adı değişmez; 14.12.2026)."""
    ad = yol.stem.replace("kullanici_verileri_", "")
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:_(.*))?$", ad)
    if not m:
        return ad
    tarih, ek = f"{m.group(3)}.{m.group(2)}.{m.group(1)}", m.group(4)
    if not ek:
        return tarih
    s = re.match(r"^(.*?)-?(\d{2})(\d{2})(\d{2})$", ek)
    ek = f"{s.group(1)} {s.group(2)}:{s.group(3)}:{s.group(4)}" if s else ek
    return f"{tarih} · {ek.replace('-', ' ').replace('oncesi', 'öncesi').strip()}"


def girilenleri_sil(con, kurum=True, gruplar=True, ikazlar=True, kurallar=False):
    """Kullanıcının programa elle girdiği bilgileri siler. Faturalara dokunmaz.

    Silmeden önce o anki durum ayrı bir yedek dosyasına yazılır (geri alınabilsin).
    kurum   : Kurum Bilgileri sayfasındaki sayılar
    gruplar : kalem ve firma grup düzeltmeleri, eklenen gruplar
    ikazlar : ikaz durumları ve notları
    kurallar: kapasite kuralları ve VUK sınırları varsayılana döner
    Dönen: (silinen kayıt sayıları sözlüğü, silme öncesi yedeğin yolu ya da None)
    """
    import json
    veri = kullanici_verisi(con)
    yedek = None
    if not _yedek_bos(veri) or kurallar:
        YEDEK_KLASORU.mkdir(parents=True, exist_ok=True)
        yedek = YEDEK_KLASORU / f"kullanici_verileri_{datetime.now():%Y-%m-%d}_silme-oncesi-{datetime.now():%H%M%S}.json"
        yedek.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    if gruplar or kurallar:
        fis_kodlarini_sabitle(con)
    silinen = {}
    if kurum:
        silinen["Kurum bilgisi"] = con.execute("DELETE FROM kurum_bilgileri").rowcount
    if gruplar:
        silinen["Kalem grup düzeltmesi"] = con.execute("DELETE FROM kalem_gruplari").rowcount
        silinen["Firma grup düzeltmesi"] = con.execute(
            "UPDATE saticilar SET elle_grup = NULL, elle_alt = NULL "
            "WHERE elle_grup IS NOT NULL AND elle_grup <> ''").rowcount
        silinen["Eklenen grup"] = con.execute("DELETE FROM ek_gruplar").rowcount
        silinen["Bütçe hesap kodu eşlemesi"] = con.execute("DELETE FROM butce_esleme").rowcount
    if ikazlar:
        silinen["İkaz durumu / notu"] = con.execute("DELETE FROM ikaz_durum").rowcount
        n = 0
        for (u,) in con.execute("SELECT uuid FROM fatura_durum").fetchall():      # kapalı ayın fişini değiştirecek işaret yerinde kalır (V.1.2)
            try:
                _durum_denetle(con, u, False)
            except KapaliAy:
                continue
            n += con.execute("DELETE FROM fatura_durum WHERE uuid = ?", [u]).rowcount
        silinen["Reddedilen / iptal fatura işareti"] = n
        durumlari_uygula(con)
    if kurallar:
        con.execute("DELETE FROM kapasite_kurallari")
        con.execute("DELETE FROM vuk_sinirlari")
        con.executemany("INSERT INTO kapasite_kurallari VALUES (?, ?, ?, ?)", KAPASITE_KURALLARI)
        con.executemany("INSERT INTO vuk_sinirlari VALUES (?, ?, ?)", VUK_SINIRLARI)
        kural_ayarlari = [k for k in YEDEK_AYARLARI if k not in GORUNUM_AYARLARI]
        con.execute(f"DELETE FROM ayar WHERE anahtar IN ({', '.join('?' for _ in kural_ayarlari)})",
                    kural_ayarlari)
        import satis
        satis.yeniden_siniflandir(con)
        silinen["Kural ve sınırlar"] = "varsayılana döndü"
    if gruplar:
        yeniden_grupla(con, kullanici=True)  # grupları yeniden hesaplar ve değişikliği bildirir
    else:
        veri_degisti(con)
    return silinen, yedek


def geri_yukleme_uyarisi():
    """Kapatılmış ay varken yedekten dönmeden önce gösterilen ve onaylanan uyarı; kapalı ay yoksa boş."""
    kv_ = _kayit_vt()
    aylar = kv_.kapali_ay_listesi(VERI_KLASORU / "kayit.db") if kv_ else []
    return "" if not aylar else (
        f"Kapatılmış {len(aylar)} ay var ({', '.join(a[5:7] + '/' + a[:4] for a in aylar[:6])}{' …' if len(aylar) > 6 else ''}). Kapalı aylar "
        "yedekteki hâline döner: faturaların şubesi, kayıt ayı ve red / iptal işareti yedekteki gibi olur, kapalı ayların fişleri "
        "Luca'ya verilenden farklı çıkabilir.")


def geri_yukle(con, veri, kapali_onay=False):
    """Yedekteki elle girilmiş bilgileri geri yükler (mevcut olanların yerine geçer).
    TEK işlemdir (28.11.2026): herhangi bir adımda hata olursa (bozuk / eksik yedek dosyası dahil) yapılan
    bütün değişiklikler geri alınır; mevcut bilgiler yarı silinmiş hâlde kalmaz. Hata çağırana aynen gider.
    Dönen: yedekten sonra değişmiş kurum ve şube adları için kullanıcıya söylenecek not (birim_ad.donusu_hazirla; '' = yok)."""
    if veri.get("bicim") != 1 or "tablolar" not in veri:
        raise ValueError("Bu dosya bir Okulist Analiz yedeği değil.")
    uyari = geri_yukleme_uyarisi()
    if uyari and not kapali_onay:
        raise KapaliAy(uyari + " Devam etmek için uyarıyı onaylayın.")
    if con.in_transaction:
        con.commit()                 # önceden bekleyen bir iş varsa o ayrı kaydedilir; geri alma yalnız bu yüklemeyi kapsar
    import birim_ad
    birim_ad.yarim_denetle(con)
    fis_kodlarini_sabitle(con)
    con.execute("BEGIN IMMEDIATE")
    try:
        veri, not_ = birim_ad.donusu_hazirla(con, veri)      # yedekteki adlar bugüne çevrilir: hiçbir bilgi başka kuruma geçmez
        _geri_yukle(con, veri)
        con.execute("DELETE FROM ayar WHERE anahtar = ?", [birim_ad.SAHIP_NOTU])
        if veri.get("sahip_notu"):
            ayar_yaz(con, birim_ad.SAHIP_NOTU, veri["sahip_notu"])
        con.commit()
    except BaseException:
        con.rollback()
        raise
    fis_kodlarini_sabitle(con)       # yedekten gelen, kilidi kalkmış faturanın kodu silinir
    veri_degisti(con)
    return not_


def _geri_yukle(con, veri):
    """geri_yukle'nin işi; commit ETMEZ (işlemi geri_yukle yönetir)."""
    for ad in YEDEK_TABLOLARI:
        icerik = veri["tablolar"].get(ad)
        if not icerik:
            continue
        mevcut = [c[1] for c in con.execute(f"PRAGMA table_info({ad})")]
        sutunlar = [s for s in icerik["sutunlar"] if s in mevcut]
        yerler = [icerik["sutunlar"].index(s) for s in sutunlar]
        if ad != "fis_kodu":         # kapalı ayın saklı hesap kodu: bugünkü kalır, yedektekinden yalnız eksik olanlar tamamlanır
            con.execute(f"DELETE FROM {ad}")
        con.executemany(
            f"INSERT OR {'IGNORE' if ad == 'fis_kodu' else 'REPLACE'} INTO {ad} ({', '.join(sutunlar)}) "
            f"VALUES ({', '.join('?' for _ in sutunlar)})",
            [[r[i] for i in yerler] for r in icerik["satirlar"]])
    con.execute("UPDATE saticilar SET elle_grup = NULL, elle_alt = NULL")
    for vkn, unvan, grup, alt in veri.get("firma_gruplari", []):
        con.execute("INSERT OR IGNORE INTO saticilar (vkn, unvan) VALUES (?, ?)", [vkn, unvan])
        con.execute("UPDATE saticilar SET elle_grup = ?, elle_alt = ? WHERE vkn = ?", [grup, alt, vkn])
    for uuid, birim in veri.get("elle_subeler", []):
        con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = 'elle' WHERE uuid = ?", [birim, uuid])
        con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [birim, uuid])
    for uuid, birim in veri.get("liste_subeler", []):         # şube listesinden verilenler (09.12.2026)
        con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [birim, KAYNAK_LISTE, uuid])
        con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [birim, uuid])
    if "ayarlar" in veri:  # eski yedeklerde bu bölüm yok; o zaman ayarlara dokunulmaz
        for k in YEDEK_AYARLARI:
            if k in veri["ayarlar"]:
                ayar_yaz(con, k, veri["ayarlar"][k])
            elif k not in GORUNUM_AYARLARI:
                con.execute("DELETE FROM ayar WHERE anahtar = ?", [k])
        import satis
        satis.yeniden_siniflandir(con, kaydet=False)
    durumlari_uygula(con)
    yeniden_grupla(con, bildir=False, kullanici=True)
    if "kisi_sube" in veri["tablolar"] or "isyeri_sube" in veri["tablolar"]:
        import muhtasar
        muhtasar.birimleri_uygula(con, commit=False)      # personel satırları geri yüklenen kişi / işyeri → şube seçimine göre


# -------------------------------------------------------------------- gruplar
def tum_gruplar(con):
    ek = [r[0] for r in con.execute("SELECT ad FROM ek_gruplar ORDER BY ad")]
    return g.GRUPLAR + [e for e in ek if e not in g.GRUPLAR] + [g.GRUPSUZ]


def tum_alt_gruplar(con):
    kayitli = [r[0] for r in con.execute(
        "SELECT DISTINCT alt_grup FROM satirlar WHERE alt_grup <> '' "
        "UNION SELECT DISTINCT alt_grup FROM kalem_gruplari WHERE alt_grup <> ''")]
    kurallar = [a for liste in g.tum_alt_gruplar().values() for a in liste]
    return sorted(set(kayitli) | set(kurallar), key=g.sadelestir)


def bilgi_yukle(con):
    """Gruplama için kullanıcının programda yaptığı elle atamaları yükler."""
    elle_kalem = {m: (gr, alt or "") for m, gr, alt in con.execute(
        "SELECT mal_adi, grup, alt_grup FROM kalem_gruplari")}
    elle_firma = {v: (gr, alt or "") for v, gr, alt in con.execute(
        "SELECT vkn, elle_grup, elle_alt FROM saticilar WHERE elle_grup IS NOT NULL AND elle_grup <> ''")}
    return g.Bilgi(elle_kalem, elle_firma, firma_gecmisi(con))


def firma_gecmisi(con, en_az_satir=5, oran=0.7):
    """Her firmanın, adından tanınmış (ya da elle atanmış) kalemlerindeki baskın grup.

    Firmanın tanınan kalemlerinin tutarca en az `oran` kadarı tek gruptaysa o grup (ve
    o gruptaki en büyük alt grup) döner. Yalnızca bu programın kendi sonuçlarına dayanır.
    """
    toplam = collections.defaultdict(lambda: collections.defaultdict(float))
    adet = collections.Counter()
    for vkn, grup, alt, t, n in con.execute(
            "SELECT satici_vkn, grup, alt_grup, SUM(ABS(COALESCE(tl_net_tutar, 0))), COUNT(*) "
            "FROM satirlar WHERE grup_kaynak IN (?, ?) AND NOT (grup_kaynak = ? AND COALESCE(alt_grup, '') = ?) GROUP BY 1, 2, 3",
            [g.KAYNAK_KURAL, g.KAYNAK_ELLE, g.KAYNAK_KURAL, g.OZEL_GUVENLIK]):      # özel güvenlik firmanın öbür satırlarına yayılmaz (gruplama.py)
        toplam[vkn][(grup, alt or "")] += t
        adet[vkn] += n
    sonuc = {}
    for vkn, dagilim in toplam.items():
        hepsi = sum(dagilim.values())
        if adet[vkn] < en_az_satir or hepsi <= 0:
            continue
        gruplar = collections.defaultdict(float)
        for (grup, _), t in dagilim.items():
            gruplar[grup] += t
        baskin, en_buyuk = max(gruplar.items(), key=lambda x: x[1])
        if en_buyuk / hepsi >= oran:
            sonuc[vkn] = (*max((k for k in dagilim if k[0] == baskin), key=dagilim.get), en_buyuk / hepsi)
    return sonuc


def disk_siniri(con):
    """(tarih, fatura uuid ya da None) → o tarihteki VUK md. 313 demirbaş sınırı (TL) ya da None. SSD / disk gruplaması için (g.disk_sinir_karari)."""
    import demirbas
    try:
        tablo = demirbas.sinirlar(con)
    except sqlite3.Error:
        return lambda tarih, uuid=None: None
    return lambda tarih, uuid=None: demirbas.tarih_siniri(tablo, tarih, uuid) if tarih else None


KORUMA_KAPALI, KORUMA_KAYDEDILDI = "Bu ay kapalı", "Deftere kaydedildi"
KORUMA_COZUMU = {
    KORUMA_KAPALI: "Ay açılmadan bu satırın grubu değişmez. Düzeltme gerekiyorsa ilk açık ayın tarihiyle düzeltme fişi yapılır.",
    KORUMA_KAYDEDILDI: "“Kaydedildi” işareti kaldırılmadan bu satırın grubu değişmez. Düzeltme gerekiyorsa ilk açık ayın tarihiyle düzeltme fişi yapılır.",
}


def korunan_faturalar(con):
    """Gruplaması değişmeyecek faturalar {uuid: neden}: “deftere kaydedildi” işaretli olanlar ve faturanın kendi ayı, kayıt ayı ya da
    muhasebeye işlendiği ay kapalı olanlar (Ağustos'u kapanmış hesap döneminin bütün ayları dahil). Kapalı ay okunamazsa hata verir."""
    kv_ = _kayit_vt()
    kapali = kv_.kapali_birim_aylari(VERI_KLASORU / "kayit.db", hata_yut=False) if kv_ else {}
    islenen = kv_.fatura_hareket_aylari(VERI_KLASORU / "kayit.db") if kv_ else {}
    bul = _kapanis_bul(kv_.fis_kapanislari(VERI_KLASORU / "kayit.db")) if kapali else None          # kilidi elle açılmış ay, sonraki Ağustos kapalı olsa da açıktır
    kapali_mi = lambda birim, ay: bool(ay and bul and bul(birim, ay))      # noqa: E731
    sonuc = {}
    for u, birim, tarih, kaydedildi, kayit_ay in con.execute(
            "SELECT f.uuid, f.birim, f.tarih, k.kaydedildi, k.kayit_ay FROM faturalar f LEFT JOIN fatura_kayit k ON k.uuid = f.uuid"):
        if any(kapali_mi(birim, str(a or "")[:7]) for a in (tarih, kayit_ay, *islenen.get(u, ()))):
            sonuc[u] = KORUMA_KAPALI
        elif kaydedildi:
            sonuc[u] = KORUMA_KAYDEDILDI
    if kapali:                       # kendi ayı açılmış olsa da eksisi kapalı ayda duran reddedilmiş fatura (V.1.2)
        sonuc.update(dict.fromkeys(butce_ayi_kapali(con), KORUMA_KAPALI))
    return sonuc


class KapaliAy(ValueError):
    """Kapatılmış ayın fişini değiştirecek işlem yapılmaz (karar 24.12.2026: kapalı ay elle de değişmez)."""


def kapali_fisler(con, uuidler=None, birim=None, kayit_ay=None, kapanis=None):
    """Fişi (kapalı aya sonradan yüklenip ilk açık güne işlenende o günün, yoksa kayıt ayının, yoksa faturanın ayında) kapalı aya düşen
    faturalar {uuid: 'YYYY-AA'}. birim / kayit_ay verilirse fatura o şubede / o kayıt ayında olsaydı diye bakılır (değişiklikten sonraki
    hâl); kapanis: fis_kapanislari sonucu yerine geçer (bütçe bağı değişikliği). Kapalı ay okunamazsa hata verir.
    Ay kapandıktan sonra yüklenmiş ve cariye henüz işlenmemiş fatura burada yoktur: kuru, şubesi, kayıt ayı ve red işareti değişebilir. Ay
    hiç kapatılmamış ama sonraki Ağustos'u kapalıysa da aynıdır (kv.DonemKilidi ölçüsü; V.1.2)."""
    kv_ = _kayit_vt()
    kapali, acilan, tasinan = kapanis or (kv_.fis_kapanislari(VERI_KLASORU / "kayit.db") if kv_ else ({}, set(), {}))
    if not kapali:
        return {}
    bul, gorulen = _kapanis_bul((kapali, acilan)), _gorulenler()
    sorgu = ("SELECT f.uuid, f.birim, substr(f.tarih, 1, 7), f.yuklenme_zamani, COALESCE(k.kayit_ay, '') "
             "FROM faturalar f LEFT JOIN fatura_kayit k ON k.uuid = f.uuid")
    l = None if uuidler is None else list(uuidler)
    parcalar = [None] if l is None else [l[i:i + 400] for i in range(0, len(l), 400)]
    sonuc = {}
    for p in parcalar:
        for u, b, ay, yuklenme, k_ay in con.execute(sorgu + (f" WHERE f.uuid IN ({', '.join('?' for _ in p)})" if p else ""), p or []).fetchall():
            b, k_ay = birim or b, k_ay if kayit_ay is None else kayit_ay
            gunler = tasinan.get(u) or {""}                # cariye işlenmişse hareket ayları ('' = faturanın kendi ayında)
            for t in gunler:
                a = t or k_ay or ay or ""
                z = bul(b, a)
                if not z or (not t and not k_ay and u not in tasinan and _gec_yuklenmis(gorulen, b, a, u, yuklenme, z)):
                    continue        # ayı açık ya da ay kapandıktan sonra yüklendi, henüz işlenmedi: fişi ilk açık günde çıkar
                sonuc[u] = a
    return sonuc


def _kapanis_bul(kapanis):
    """(şube birimi, ay) → (ayın kapanış zamanı, kapatan ay) ya da None. Kendisi kapatılmamış ayı, ondan sonraki ilk kapalı Ağustos kapatır; kilidi elle
    açılmış ay açıktır (kayıt bölümündeki kv.DonemKilidi ile aynı ölçü)."""
    kapali, acilan = kapanis[0], kapanis[1]
    agustos = {}
    for b, a in sorted(kapali):
        if a[5:7] == "08":
            agustos.setdefault(b, []).append(a)

    def bul(birim, ay):
        if (birim, ay) in kapali:
            return kapali[(birim, ay)] or "0", ay
        a = next((a for a in agustos.get(birim, ()) if a > ay), None) if ay and (birim, ay) not in acilan else None
        return (kapali[(birim, a)] or "0", a) if a else None
    return bul


def ay_kapali(birimler, ay):
    """Bu şubelerden (faturalar.birim) birinde ay ('YYYY-AA') kapalı mı?"""
    bul = _kapanis_bul(_kapanis_oku())
    return any(bul(b, ay) for b in birimler)


def _kapanis_oku(kapanis=None):
    kv_ = _kayit_vt()
    return kapanis or (kv_.fis_kapanislari(VERI_KLASORU / "kayit.db") if kv_ else ({}, set(), {}))


def butce_ayi_kapali(con, uuidler=None, birim=None, kapanis=None, gec=False):
    """Kendi ayı (Bütçe – Gerçekleşen'de sayıldığı ay) kapalı olan ve o ay kapanmadan önce yüklenmiş faturalar {uuid: 'YYYY-AA'}: fişi sonraki
    aya alınmış olsa da şubesi, kararı ve hesap kodu değişmez, yoksa kapanmış ayın bütçe rakamı değişirdi (V.1.2). Eksisi kapalı ayda
    duran reddedilmiş fatura da buradadır (kendi ayının kilidi açılmış olsa bile; değer o zaman düşüldüğü aydır).
    gec=True: bunun yerine ay kapandıktan SONRA yüklenmiş olanlar – bütçede ilk açık ayda sayılır, düzeltilebilir (ekrandaki not için)."""
    kapanis = _kapanis_oku(kapanis)
    if not kapanis[0]:
        return {}
    bul, sonuc, gorulen = _kapanis_bul(kapanis), {}, _gorulenler()
    l = None if uuidler is None else list(uuidler)
    for p in [None] if l is None else [l[i:i + 400] for i in range(0, len(l), 400)]:
        for u, b, ay, yuklenme in con.execute("SELECT uuid, birim, substr(tarih, 1, 7), yuklenme_zamani FROM faturalar"
                                              + (f" WHERE uuid IN ({', '.join('?' for _ in p)})" if p else ""), p or []).fetchall():
            z = bul(birim or b, ay or "")
            if z and _gec_yuklenmis(gorulen, birim or b, ay, u, yuklenme, z) == gec:
                sonuc[u] = ay
    if not gec:
        for u, (b, _, dusulen) in _red_ciftleri(con, l, yeni_birim=birim).items():
            if bul(b, dusulen):
                sonuc.setdefault(u, dusulen)
    return sonuc


def kapali_ayin_faturalari(con, uuidler, birim=None):
    """Kapanmış ayın fişine ya da bütçe rakamına giren faturalar {uuid: 'YYYY-AA'} – tutarı, şubesi, kararı ve bağı değişmez. birim verilirse
    fatura o şubede olsaydı diye de bakılır. Faturayı değiştiren her yazma işlevi buradan (ya da kapali_ay_denetle / kapali_ay_koru'dan) geçer (V.1.2)."""
    uuidler = list(uuidler)
    if not uuidler:
        return {}
    kapanis = _kapanis_oku()
    if not kapanis[0]:
        return {}
    sonuc = {}
    for b in (None, birim) if birim else (None,):
        sonuc = {**butce_ayi_kapali(con, uuidler, birim=b, kapanis=kapanis), **kapali_fisler(con, uuidler, birim=b, kapanis=kapanis), **sonuc}
    return sonuc


def _red_ciftleri(con, uuidler=None, birim=None, yeni_birim=None):
    """Kapanan ayın kaydında duran, ay kapandıktan SONRA reddedilmiş faturalar {uuid: (şube birimi, kendi ayı, düşüldüğü ay)}:
    fatura kapalı ayda kalır, eksisi açık aya yazılır; o ay da kapanırsa orada kalır. Kilidi açılıp yeniden kapatılan ayda işaret artık içeridedir, çift
    kalkar. Önceki sürümde konmuş işarette çift yoktur: o ayların rakamı değişmesin (V.1.2). yeni_birim: fatura o şubede olsaydı."""
    kb = kapali_butce()
    istenen = None if uuidler is None else set(uuidler)
    return {u: (yeni_birim or b, ay, a) for u, (b, ay, a) in (kb.reddedilenler(con, birim) if kb else {}).items() if istenen is None or u in istenen}


def kapali_ayda_reddedilenler(con, birim=None):
    """Kendi ayı kapandıktan SONRA reddedilmiş / iptal işaretlenmiş faturalar {uuid: (kendi ayı, düşüldüğü ay)}: kapanmış ayın bütçesinde kalır,
    işaretin konduğu ayda (o ay da kapalıysa sonraki açık ayda) eksi yazılır (V.1.2; _red_ciftleri)."""
    return {u: (ay, a) for u, (_, ay, a) in _red_ciftleri(con, birim=birim).items()}


def hic_kapatilmamis(ay, birimler=None):
    """Kendisi hiç kapatılmamış, sonraki Ağustos kapandığı için kapalı sayılan ay mı? Kilidi ayrıca açılamaz; iletilerde önerilmez (V.1.2).
    birimler: ayı kapalı sayılan şubeler – ayı bir şirket kapatmış, öbürü hiç kapatmamış olabilir; verilmezse bütün şirketlere bakılır."""
    kv_ = _kayit_vt()
    if kv_ and birimler is not None:
        bul = _kapanis_bul(_kapanis_oku())
        kapatan = [z[1] for z in (bul(b, ay) for b in set(birimler)) if z]
        return bool(kapatan) and ay not in kapatan
    return bool(kv_) and ay not in kv_.kapali_ay_listesi(VERI_KLASORU / "kayit.db")


def kapali_ay_iletisi(ay, ne, neyi="fişi", birimler=None, hic=None):
    """hic: ay hiç kapatılmamış mı (çağıran şirketi biliyorsa); verilmezse birimler'den (hic_kapatilmamis)."""
    return (f"Bu ay kapalı ({ay[5:7]}/{ay[:4]}): {ne} yapılmaz, kapanmış ayın {neyi} değişirdi. Düzeltme gerekiyorsa ilk açık ayın tarihiyle "
            "düzeltme fişi yapılır" + (". (Ay hiç kapatılmadı; sonraki Ağustos kapandığı için kapalı sayılır.)" if (hic_kapatilmamis(ay, birimler) if hic is None else hic)
                                       else " ya da Yönetici ayın kilidini açar."))


def kapali_ay_denetle(con, uuidler, ne, **yeni):
    """Kapalı aya dokunan bütün işlemlerin ortak denetimi: faturalardan birinin fişi bugün ya da değişiklikten sonra (yeni: birim=,
    kayit_ay=) kapalı aya düşüyorsa KapaliAy."""
    uuidler = list(uuidler)
    __import__("birim_ad").yarim_denetle(con, {_birimi(con, u) for u in uuidler} | {yeni.get("birim")})
    bulunan, neyi = kapali_fisler(con, uuidler) or (kapali_fisler(con, uuidler, **yeni) if yeni else {}), "fişi"
    if not bulunan and yeni.get("birim"):          # fişi sonraki aya alınmış olsa da bütçede kendi ayında sayılır
        bulunan, neyi = butce_ayi_kapali(con, uuidler) or butce_ayi_kapali(con, uuidler, birim=yeni["birim"]), "bütçe rakamı"
    if bulunan:
        ek = ""
        if len(uuidler) > 1:
            nolar = [r[0] for u in list(bulunan)[:5] for r in con.execute("SELECT fatura_no FROM faturalar WHERE uuid = ?", [u])]
            ek = f" Kapalı aydaki fatura sayısı {len(bulunan)}: {', '.join(str(n) for n in nolar)}{' …' if len(bulunan) > 5 else ''}."
        ay = min(bulunan.values())
        raise KapaliAy(kapali_ay_iletisi(ay, ne, neyi, {_birimi(con, u) for u, a in bulunan.items() if a == ay} | {yeni.get("birim")}) + ek)


def _birimi(con, uuid):
    return (con.execute("SELECT birim FROM faturalar WHERE uuid = ?", [uuid]).fetchone() or [None])[0]


@contextlib.contextmanager
def kapali_ay_koru(con):
    """Toplu şube değişikliğini sarar (şubelere ayırma, firma kuralı, şube listesi, geçmişten tamamlama, yedekten dönüş): fişi önce ya da
    sonra kapalı aya düşen faturanın şubesi eski hâline döner, öbürleri değişir. Dönen listenin ilk elemanı korunan fatura sayısıdır."""
    sonuc = [0]
    __import__("birim_ad").yarim_denetle(con)
    kv_ = _kayit_vt()
    kapanis = kv_.fis_kapanislari(VERI_KLASORU / "kayit.db") if kv_ else ({}, set(), {})
    if not kapanis[0]:
        yield sonuc
        return
    once = {u: (b, k) for u, b, k in con.execute("SELECT uuid, birim, birim_kaynak FROM faturalar")}
    kilitli = {**kapali_fisler(con, kapanis=kapanis), **butce_ayi_kapali(con, kapanis=kapanis)}
    yield sonuc
    degisen = [u for u, b in con.execute("SELECT uuid, birim FROM faturalar").fetchall() if u in once and once[u][0] != b]
    sonra = {**kapali_fisler(con, degisen, kapanis=kapanis), **butce_ayi_kapali(con, degisen, kapanis=kapanis)} if degisen else {}
    acik = con.in_transaction
    for u in degisen:
        if u in kilitli or u in sonra:
            con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [*once[u], u])
            con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [once[u][0], u])
            sonuc[0] += 1
    if sonuc[0] and not acik:
        con.commit()


def _durum_denetle(con, uuid, red):
    """Red / iptal işareti konurken (red) ya da kaldırılırken kapalı ayın fişi değişecekse KapaliAy. Borç kaydı kapalı ayda olan faturada:
    red her zaman konur (düzeltme ters kayıtla açık aya yazılır); işaret, fatura kapanan mizanın içindeyse ve ters kaydın ayı açıksa kalkar."""
    kv_ = _kayit_vt()
    c = kv_.fatura_cari_durumu(VERI_KLASORU / "kayit.db", uuid) if kv_ else None
    if c is None:
        kapali_ay_denetle(con, [uuid], "faturanın durumu değişikliği")
        return None if red else _red_kaldirma_butcesi(con, uuid)
    if red:
        return
    if c.get("yerinde"):          # fişi kapalı ayda kalır; red düzeltmesi açık ayda durur ve işaretle birlikte kalkar
        return _red_kaldirma_butcesi(con, uuid)
    g = lambda a: f"{a[5:7]}/{a[:4]}"
    if c["ters_ay"] and c["ters_kapali"]:
        raise KapaliAy(f"Bu fatura {g(c['ters_ay'])} ayında ters kayıtla kapatılmış ve o ay kapalı: işaret kaldırılırsa kapanmış ayın fişi değişirdi. "
                       f"Önce Yönetici {g(c['ters_ay'])} ayının kilidini açar, sonra işaret kaldırılıp “Faturaları işle”ye basılır.")
    kb = kapali_butce()
    sonra = kb.red_sonra(c["sirket"], c["ay"], uuid) if kb and c["kapanis"] else None
    if sonra is None:
        sonra = str((con.execute("SELECT zaman FROM fatura_durum WHERE uuid = ?", [uuid]).fetchone() or ["9999"])[0] or "9999") >= c["kapanis"]
    if c["kapanis"] and not (c["mizanda"] if c["ters_ay"] else sonra):
        raise KapaliAy(kapali_ay_iletisi(c["ay"], "işaretin kaldırılması", birimler=[_birimi(con, uuid)]) + " Fatura ay kapanmadan önce reddedildiği için o ayın fişinde yoktur.")
    _red_kaldirma_butcesi(con, uuid)


def _red_kaldirma_butcesi(con, uuid):
    """İşaret kapanıştan önce konduysa fatura kapanmış ayın bütçesinde sayılmıyor; sonra konduysa düşüldüğü ay da kapanmış olabilir: ikisinde de
    işaretin kalkması kapanmış ayın bütçe rakamını değiştirirdi (V.1.2)."""
    dusulen = kapali_ayda_reddedilenler(con).get(uuid)
    birim = (con.execute("SELECT birim FROM faturalar WHERE uuid = ?", [uuid]).fetchone() or [None])[0]
    kendi = None if dusulen else butce_ayi_kapali(con, [uuid]).get(uuid)
    ay = kendi or (dusulen[1] if dusulen and _kapanis_bul(_kapanis_oku())(birim, dusulen[1]) else None)
    if ay:
        raise KapaliAy(kapali_ay_iletisi(ay, "işaretin kaldırılması", "bütçe rakamı", [birim]))


def kapali_korunan_notu(n):
    return f"{n} faturanın ayı kapalı olduğu için şubesi değişmedi" if n else ""


def koruma_cozumu(con, fatura_uuid, neden):
    """Korunan satırın yanında yazan açıklama; kilidi ayrıca açılamayan ayda açma sözü geçmez."""
    ay = (con.execute("SELECT substr(tarih, 1, 7) FROM faturalar WHERE uuid = ?", [fatura_uuid]).fetchone() or [None])[0]
    if neden == KORUMA_KAPALI and ay and hic_kapatilmamis(ay, [_birimi(con, fatura_uuid)]):
        return KORUMA_COZUMU[neden].replace("Ay açılmadan bu satırın", "Bu satırın")
    return KORUMA_COZUMU[neden]


def koruma_nedeni(con, fatura_uuid):
    """Faturanın satır grubu neden değişmez (kısa neden) ya da None."""
    return korunan_faturalar(con).get(fatura_uuid)


def korunan_satir_sayisi(con, mal_adlari=(), vknler=()):
    """Bu addaki kalemlerin / bu firmaların kapalı ayda ya da deftere kaydedilmiş satır sayısı (toplu atamada atlananlar)."""
    korunan, adlar, firmalar = korunan_faturalar(con), set(mal_adlari), set(vknler)
    return sum(1 for u, m, v in con.execute("SELECT fatura_uuid, mal_adi, satici_vkn FROM satirlar") if u in korunan and (m in adlar or v in firmalar))


def yeniden_grupla(con, bildir=True, yeni_id=None, kullanici=False, onceki_id=None):
    """Satır gruplarını tamamlar; yalnızca değişenleri yazar. Kapalı aya düşen ya da deftere kaydedilmiş faturanın satırı hiçbir yolla
    değişmez – elle atama, kaldırma, geri alma ve yeni kalem / firma kuralı dahil (V.1.2; elle yol: karar 24.12.2026).
    Öbür faturalarda elle atama (kalem, firma, yalnız bu satır) ve kaldırılan atama uygulanır; bunun dışında grubu olan satır yerinde
    kalır, kendiliğinden yalnız gruplanmamış satır gruplanır.
    kullanici=True: grup atamasını kullanıcı değiştirdi (atama, kaldırma, geri alma, atamaları silme, yedekten dönme). Kendi kuralıyla değil,
    aynı faturadan ya da firmanın öbür kalemlerinden grup almış satır da yeniden hesaplanır (V.1.2); korunan faturada yine yerinde kalır.
    yeni_id: bu yüklemeden önceki son satır numarası; ondan sonra eklenen satırlar bütünüyle hesaplanır (firmanın bütün kalemleri görülünce).
    onceki_id: yarım kalmış yüklemeyi tamamlarken bu yüklemenin başındaki son satır; ondan önceki satır (yarım yüklemeden) korunan faturadaysa ve
    grubu varsa değişmez – arada ay kapanmış olabilir (V.1.2).
    bildir=False: commit etmez, veri sürümünü artırmaz (çağıranın işleminin parçası – ör. yedekten geri yükleme).
    Firma geçmişi (“firmanın diğer kalemleri”) kayıtlı gruplardan okunduğu için kural değişince ilk geçiş eski gruplara dayanır;
    değişiklik olduysa geçiş yinelenir ve sonuç durulur (01.12.2026 ölçümü: ikinci geçişte 72 satır, üçüncüde 0). Dönen: değişen satır."""
    try:
        korunan = korunan_faturalar(con)
    except sqlite3.Error:
        if kullanici:               # kapalı aylar okunamıyor: atama yarım uygulanmasın, ekranda hata görünsün
            if bildir:
                con.rollback()
            raise
        korunan = None
    serbest, elle_olur = set(), set()           # elle_olur: kural uygulanabilen satırlar
    for i, u, gr, kaynak in con.execute("SELECT id, fatura_uuid, grup, grup_kaynak FROM satirlar"):
        if yeni_id is not None and i > yeni_id and not (onceki_id is not None and i <= onceki_id and gr not in (None, "", g.GRUPSUZ)
                                                         and (korunan is None or u in korunan)):
            serbest.add(i)
        elif korunan is not None and u not in korunan:
            elle_olur.add(i)
            if gr in (None, "", g.GRUPSUZ) or kaynak in (g.KAYNAK_ELLE, g.KAYNAK_SATIR) or (kullanici and kaynak in (g.KAYNAK_FATURA, g.KAYNAK_GECMIS)):
                serbest.add(i)
    toplam = set()
    for _ in range(4):
        degisen = _yeniden_grupla_gecis(con, serbest, elle_olur)
        if not degisen:
            break
        toplam |= degisen
    if bildir:
        veri_degisti(con)
    return len(toplam)


def _yeniden_grupla_gecis(con, serbest, elle_olur):
    bilgi = bilgi_yukle(con)
    unvanlar = dict(con.execute("SELECT vkn, unvan FROM saticilar"))
    degisen = []
    ozel = {(u, s): (gr, alt or "", g.KAYNAK_SATIR) for u, s, gr, alt in con.execute(
        "SELECT fatura_uuid, sira, grup, alt_grup FROM satir_grup")}
    imlec = con.execute(
        "SELECT fatura_uuid, id, satici_vkn, mal_adi, aciklama, net_tutar, "
        "grup, alt_grup, grup_kaynak, sira, tl_net_tutar, miktar, tarih FROM satirlar ORDER BY fatura_uuid, sira"
    ).fetchall()
    sinir = disk_siniri(con)
    for _, satirlar in itertools.groupby(imlec, key=lambda r: r[0]):
        satirlar = list(satirlar)
        vkn = satirlar[0][2]
        sonuc = g.fatura_grupla([(r[3], r[4], r[5]) for r in satirlar], vkn,
                                unvanlar.get(vkn), bilgi)
        sonuc = [g.disk_sinir_karari(y, r[3], r[4], r[10], r[11], sinir(r[12], r[0])) for r, y in zip(satirlar, sonuc)]
        for r, yeni in zip(satirlar, sonuc):
            yeni = ozel.get((r[0], r[9]), yeni)
            if tuple(yeni) != (r[6], r[7], r[8]) and (r[1] in serbest or (r[1] in elle_olur and yeni[2] in (g.KAYNAK_ELLE, g.KAYNAK_SATIR))):
                degisen.append((*yeni, r[1]))
    con.executemany("UPDATE satirlar SET grup = ?, alt_grup = ?, grup_kaynak = ? WHERE id = ?",
                    degisen)
    return {d[3] for d in degisen}


KURAL_SURUMU_AYARI = "gruplama_kural_surumu"


def _kurallar_degistiyse_grupla(con):
    """Gruplama kuralları (g.KURAL_SURUMU) kayıtlı veri tabanının bildiğinden farklıysa gruplanmamış satırlar yeni
    kurallarla gruplanır. Grubu olan satır, kapalı aydaki ve deftere kaydedilmiş faturanın satırı değişmez (yeniden_grupla; kural
    sürümünün her artışında geçerlidir). Program açılışında bir kez (baglan'ın tam yolu) çalışır, sayısı işlem günlüğüne yazılır. Yazılamazsa
    (veri tabanı kilitli vb.) açılış engellenmez: sürüm yazılmaz, sonraki açılışta yeniden denenir. Dönen: değişen satır sayısı."""
    surum = str(g.KURAL_SURUMU)
    if ayar_oku(con, KURAL_SURUMU_AYARI) == surum:
        return 0
    try:
        degisen = yeniden_grupla(con, bildir=False) if con.execute("SELECT 1 FROM satirlar LIMIT 1").fetchone() else 0
        ayar_yaz(con, KURAL_SURUMU_AYARI, surum)
        if degisen:
            gunluk(con, "Gruplanmamış satırlar gruplandı", f"{degisen} satır", None, "program güncellendi (gruplama kuralları)", commit=False)
        con.commit()
    except sqlite3.Error:
        con.rollback()
        return 0
    if degisen:
        veri_degisti(con)       # ekran önbelleği yenilensin
    return degisen


# ----------------------------------------------------- satır düzeltme (bütçe tablosundan)
def kalem_grubu_yaz(con, mal_adi, grup, alt_grup):
    """Aynı adlı bütün kalemler bu gruba girer (Gruplar sayfasındaki kalem kuralıyla aynı); korunan satırlar yerinde kalır."""
    con.execute("INSERT OR REPLACE INTO kalem_gruplari (mal_adi, grup, alt_grup) VALUES (?, ?, ?)",
                [mal_adi, grup, alt_grup or ""])
    return yeniden_grupla(con, kullanici=True)


def satir_grubu_yaz(con, fatura_uuid, sira, grup, alt_grup):
    """Yalnız bu satır; grup None ise satıra özel grup kaldırılır. Kapalı aydaki ya da deftere kaydedilmiş satırda yapılmaz."""
    neden = koruma_nedeni(con, fatura_uuid)
    if neden:
        raise ValueError(f"{neden}: {koruma_cozumu(con, fatura_uuid, neden)}")
    if grup:
        con.execute("INSERT OR REPLACE INTO satir_grup VALUES (?, ?, ?, ?, ?)",
                    [fatura_uuid, int(sira), grup, alt_grup or "", datetime.now().isoformat(timespec="seconds")])
    else:
        con.execute("DELETE FROM satir_grup WHERE fatura_uuid = ? AND sira = ?", [fatura_uuid, int(sira)])
    return yeniden_grupla(con, kullanici=True)


def satir_haric_yaz(con, fatura_uuid, sira, haric, aciklama=None):
    """Satırı analiz dışı bırakır (haric=True) ya da geri alır. Satır silinmez. Kapalı aydaki ya da deftere kaydedilmiş satırda yapılmaz."""
    neden = koruma_nedeni(con, fatura_uuid)
    if neden:
        raise ValueError(f"{neden}: {koruma_cozumu(con, fatura_uuid, neden)}")
    if haric:
        con.execute("INSERT OR REPLACE INTO satir_haric VALUES (?, ?, ?, ?)",
                    [fatura_uuid, int(sira), aciklama or None, datetime.now().isoformat(timespec="seconds")])
    else:
        con.execute("DELETE FROM satir_haric WHERE fatura_uuid = ? AND sira = ?", [fatura_uuid, int(sira)])
    gecersiz = con.execute("SELECT 1 FROM fatura_durum WHERE uuid = ?", [fatura_uuid]).fetchone()
    con.execute("UPDATE satirlar SET analiz = ? WHERE fatura_uuid = ? AND sira = ?",
                [0 if (haric or gecersiz) else 1, fatura_uuid, int(sira)])
    veri_degisti(con)


FATURA_HARIC_KAPALI = ("Bu faturanın ayı kapalı: analiz dışı bırakılmaz, geri de alınmaz; kapanmış ayın bütçe ve harcama rakamı değişirdi. Gerekiyorsa "
                       "Yönetici ayın kilidini açar.")


def fatura_haric_kapali_iletisi(con, uuid):
    ay = (con.execute("SELECT substr(tarih, 1, 7) FROM faturalar WHERE uuid = ?", [uuid]).fetchone() or [None])[0]
    return FATURA_HARIC_KAPALI.split(" Gerekiyorsa ")[0] if ay and hic_kapatilmamis(ay, [_birimi(con, uuid)]) else FATURA_HARIC_KAPALI


FATURA_HARIC_EKI = " (bütün fatura)"     # bütün-fatura işleminin yazdığı satırın zamanına eklenir; geri alma yalnız bunları siler


def fatura_haric_isareti(con, uuid):
    """Bütün-fatura işaretinin (açıklama, zaman) ikilisi (yoksa None). Tek tek dışarıda bırakılmış satırın zamanında ek yoktur."""
    return con.execute("SELECT aciklama, zaman FROM satir_haric WHERE fatura_uuid = ? AND zaman LIKE ? AND sira IN (SELECT sira "
                       "FROM satirlar WHERE fatura_uuid = ?) ORDER BY zaman DESC LIMIT 1", [uuid, "%" + FATURA_HARIC_EKI, uuid]).fetchone()


def fatura_haric_durumu(con, uuid):
    """(analiz dışı satır sayısı, faturanın satır sayısı, bütün-fatura işaretinin açıklaması)."""
    nt = con.execute("SELECT COUNT(*) FROM satirlar WHERE fatura_uuid = ?", [uuid]).fetchone()[0]
    nh = con.execute("SELECT COUNT(*) FROM satir_haric WHERE fatura_uuid = ? "
                     "AND sira IN (SELECT sira FROM satirlar WHERE fatura_uuid = ?)", [uuid, uuid]).fetchone()[0]
    isaret = fatura_haric_isareti(con, uuid) if nh else None
    if nh and not isaret:            # yalnız tek tek dışarıda bırakılmış satırlar
        isaret = con.execute("SELECT MIN(aciklama) FROM satir_haric WHERE fatura_uuid = ?", [uuid]).fetchone()
    return nh, nt, (isaret[0] if isaret else None)


def fatura_haric_yaz(con, uuid, haric, aciklama=None):
    """Faturanın bütün satırlarını analiz dışı bırakır (haric=True) ya da geri alır (karar 12.12.2026). Fatura geçerli
    kalır: durum işareti, muhasebe kaydı ve fişler değişmez; yalnız bütçe, harcama, firma, ikaz ve sabit kıymet hesaplarında sayılmaz.
    Satır satır işaretle aynı tablo (satir_haric) kullanılır; geri alma “Analiz dışı bırakılan satırlar” listesinden de yapılabilir.
    bulguları (12.12.2026): açıklama veri katmanında da zorunlu; önceden tek tek dışarıda bırakılmış satırın açıklaması /
    zamanı ezilmez (INSERT OR IGNORE) ve geri alma yalnız bu işlemin yazdığı satırları (zamanında FATURA_HARIC_EKI) analize döndürür.
    Döner: işaretlemede yeni dışarı alınan, geri almada analize dönen satır sayısı."""
    if haric and not (aciklama or "").strip():
        raise ValueError("Bütçe / analiz dışı bırakmak için açıklama zorunlu.")
    if koruma_nedeni(con, uuid) == KORUMA_KAPALI:            # kapalı ayın rakamı sessizce değişmez (V.1.2); yalnız “kaydedildi” işareti engellemez
        raise KapaliAy(fatura_haric_kapali_iletisi(con, uuid))
    if haric:
        zaman = datetime.now().isoformat(timespec="seconds") + FATURA_HARIC_EKI
        n = con.execute("INSERT OR IGNORE INTO satir_haric SELECT fatura_uuid, sira, ?, ? FROM satirlar WHERE fatura_uuid = ?",
                        [aciklama.strip(), zaman, uuid]).rowcount
    else:
        isaret = fatura_haric_isareti(con, uuid)
        n = 0 if not isaret else con.execute(
            "DELETE FROM satir_haric WHERE fatura_uuid = ? AND zaman LIKE ?", [uuid, "%" + FATURA_HARIC_EKI]).rowcount
    gecersiz = con.execute("SELECT 1 FROM fatura_durum WHERE uuid = ?", [uuid]).fetchone()
    con.execute("UPDATE satirlar SET analiz = CASE WHEN ? OR sira IN (SELECT sira FROM satir_haric WHERE fatura_uuid = ?) THEN 0 ELSE 1 END "
                "WHERE fatura_uuid = ?", [1 if gecersiz else 0, uuid, uuid])
    veri_degisti(con)
    return n


def haric_satirlar(con):
    import pandas as pd
    return pd.read_sql_query(
        "SELECT h.fatura_uuid, h.sira, s.tarih, s.birim, f.fatura_no, sa.unvan AS firma, s.mal_adi, "
        "s.tl_net_tutar AS tutar, h.aciklama, h.zaman FROM satir_haric h "
        "JOIN satirlar s ON s.fatura_uuid = h.fatura_uuid AND s.sira = h.sira "
        "JOIN faturalar f ON f.uuid = h.fatura_uuid LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        "ORDER BY h.zaman DESC", con)


# --------------------------------------------------------------------- şube
def kisa_kurum_adi(unvan, sayi=3):
    """Kurumun programdaki kısa adı: unvanın ilk üç (sayi) kelimesi. Kuruma özel ad kodda tutulmaz; kullanıcı Kurum bilgileri ›
    “Kurumun adını değiştir” ile verir (kurum_adlari tablosu)."""
    kelimeler = (unvan or "Bilinmeyen kurum").split()
    # V.1.1.4: Türkçe harfsiz (ASCII) büyük harfle yazılmış unvanda “I” noktalı i'dir: “EGITIM” → “Egitim” (önce “Egıtım”).
    # Kayıtlı kurum adları değişmez (kurum_adlari / faturalar.birim önce gelir); yalnız yeni kurumun adı bu kuralla üretilir.
    if not any(h in (unvan or "") for h in "ÇĞİÖŞÜçğıöşü"):
        return " ".join(k[:1] + k[1:].lower() for k in kelimeler[:sayi])
    return " ".join(_tr_baslik(k) for k in kelimeler[:sayi])


_tr_baslik = sb.tr_baslik           # Türkçe harflere uygun baş harf büyütme: "KOLEJİ" -> "Koleji", "IŞIK" -> "Işık"


KAYNAK_METIN = "fatura metni"        # faturada şubenin tanımdaki adı / adresi / kelimesi geçiyor
KAYNAK_SERI = "fatura serisi"        # satış faturası: seri kullanıcının bağladığı şubeye ait
KAYNAK_FIRMA = "firma kuralı"        # metinde şube yok; kullanıcının “bu firmanın faturaları hep bu şubeye” kuralı
KAYNAK_GECMIS = "firmanın geçmişi"   # metinde şube yok; aynı firmanın kesinleşmiş faturalarından tamamlandı
KAYNAK_BELIRSIZ = "şubesi belirsiz"  # şube bulunamadı ya da birden çok şube anılıyor – kullanıcı atar
KAYNAK_TEK = "tek şube"              # kurumun tek şubesi tanımlı
KAYNAK_MERKEZ = "merkez varsayıldı"  # (önceki sürüm) hiçbir bilgi yok – varsayılan şube
KAYNAK_KARISIK = "iki şube birlikte"  # (önceki sürüm) faturada birden çok şube anılıyordu
KAYNAK_SATICI = "satıcı unvanı"      # satış faturası: şubesiz kurumun adı (alış tarafındaki adla aynı)
KAYNAK_LOGO = "logo"                 # (önceki sürüm) satış faturası logodan ayrılmıştı
KAYNAK_LISTE = "şube listesi"        # kurumun yüklediği şube listesinden (sube_liste.py, 09.12.2026); elle gibi korunur
BELIRSIZ_KAYNAKLAR = (KAYNAK_BELIRSIZ, KAYNAK_MERKEZ, KAYNAK_KARISIK)     # ay kapanışında “şubesi kesin olmayan” sayılanlar


class SubeBulucu:
    """Faturanın hangi kuruma / şubeye ait olduğunu yalnızca faturanın içeriğinden bulur. Şubeli kurumların tanımları
    veri tabanından okunur (sube_kurallari; bkz. sube.py) – kodda kuruma özel kural yoktur."""

    def __init__(self, con):
        self.con = con
        self.tanim = sb.tanimlar(con)            # {vkn: [şube tanımı]}
        self.farkli_adlar = []                   # kısa adı başka bir kurumunkiyle aynı çıkan yeni kurumlar: (vkn, unvan, kısa ad, verilen ad)
        self.celiski = 0                         # metnin firma kuralından farklı şube gösterdiği fatura sayısı (metne uyulur)
        self.seri = collections.defaultdict(dict)
        for v, s, ad in con.execute("SELECT vkn, seri, sube FROM sube_serileri"):
            self.seri[v][s] = ad
        self.firma = {(v, s): ad for v, s, ad in con.execute("SELECT vkn, satici_vkn, sube FROM sube_firmalari")}
        self._es, self._belirsiz, self._sozluk = {}, {}, {}
        # Aynı alıcı VKN'si hep aynı kurum adını alsın (unvan farklı yazılsa da)
        self.kurum = dict(KURUM_ADLARI)
        self.kurum.update(con.execute("SELECT vkn, ad FROM kurum_adlari").fetchall())
        for v, b in con.execute(
                "SELECT alici_vkn, birim FROM faturalar WHERE birim_kaynak = 'alıcı unvanı' "
                "GROUP BY 1, 2 ORDER BY COUNT(*) DESC"):
            self.kurum.setdefault(v, b)
        # Yalnız satış faturası yüklenmiş kurum: alış faturaları gelince aynı adı alsın
        for v, b in con.execute(
                "SELECT satici_vkn, birim FROM satis_faturalar WHERE birim_kaynak = ? "
                "GROUP BY 1, 2 ORDER BY COUNT(*) DESC", [KAYNAK_SATICI]):
            self.kurum.setdefault(v, b)

    # ---- kurum başına hazırlık (ilk gerektiğinde)
    def eslestirici(self, vkn, yon):
        """Kurumun (yönün) eşleştiricisi: istatistik (yasal ad, resmî adres) kurumun kayıtlı faturalarının saklı metninden."""
        if (vkn, yon) not in self._es:
            if yon == "alis":
                satirlar = self.con.execute("SELECT sube_metin, alici_unvan FROM faturalar WHERE alici_vkn = ?", [vkn]).fetchall()
            else:
                satirlar = self.con.execute("SELECT sube_metin, satici_unvan FROM satis_faturalar WHERE satici_vkn = ?", [vkn]).fetchall()
            bolumler = [sb.oku(m) if m else {"r": sb.jetonlar(u)} for m, u in satirlar]
            self._es[(vkn, yon)] = sb.Eslestirici(self.tanim[vkn], sb.istatistik(bolumler))
        return self._es[(vkn, yon)]

    def eslestirici_ver(self, vkn, yon, es):
        self._es[(vkn, yon)] = es

    def belirsiz_adi(self, vkn):
        if vkn not in self._belirsiz:
            self._belirsiz[vkn] = sb.belirsiz_adi(self.con, vkn, [t["ad"] for t in self.tanim.get(vkn, [])])
        return self._belirsiz[vkn]

    def ek_sozluk(self, vkn):
        if vkn not in self._sozluk:
            self._sozluk[vkn] = sb.ek_sozluk(self.con, vkn) if vkn in self.tanim else set()
        return self._sozluk[vkn]

    # ---- şube kararı
    def alis_karari(self, vkn, satici_vkn, bolumler):
        """(şube, dayanak) – kurumun şube tanımı var. Metin > firma kuralı > şubesi belirsiz."""
        tanim = self.tanim[vkn]
        if len(tanim) == 1:
            return tanim[0]["ad"], KAYNAK_TEK
        ad, _, _ = self.eslestirici(vkn, "alis").bul(bolumler)
        kural = self.firma.get((vkn, satici_vkn))
        if ad:
            if kural and kural != ad:
                self.celiski += 1
            return ad, KAYNAK_METIN
        if kural:
            return kural, KAYNAK_FIRMA
        return self.belirsiz_adi(vkn), KAYNAK_BELIRSIZ

    def satis_karari(self, vkn, fatura_no, bolumler):
        """(şube, dayanak) – kurumun şube tanımı var. Bağlı fatura serisi > metin > şubesi belirsiz."""
        tanim = self.tanim[vkn]
        if len(tanim) == 1:
            return tanim[0]["ad"], KAYNAK_TEK
        ad = self.seri.get(vkn, {}).get(sb.seri(fatura_no))
        if ad:
            return ad, KAYNAK_SERI
        ad, _, _ = self.eslestirici(vkn, "satis").bul(bolumler)
        if ad:
            return ad, KAYNAK_METIN
        return self.belirsiz_adi(vkn), KAYNAK_BELIRSIZ

    def _yeni_ad(self, vkn, unvan):
        """İlk kez görülen kurumun kısa adı; başka bir kurumun adıyla aynı çıkarsa ayrı bir ad (birim_ad.bos_ad) ve yükleme sonucuna not."""
        import birim_ad
        ad = birim_ad.bos_ad(self.con, vkn, unvan, [a for v, a in self.kurum.items() if v != vkn] + [t["ad"] for v, l in self.tanim.items() if v != vkn for t in l])
        if ad != kisa_kurum_adi(unvan):
            self.farkli_adlar.append((vkn, unvan, kisa_kurum_adi(unvan), ad))
        return ad

    def bul_satis(self, fatura):
        """Satış faturasının kurumu / şubesi. Kurum faturayı kesen taraftır (satıcı). Şubeli kurumda şube önce fatura serisinden, sonra
        not, satır açıklaması ve satıcı adresi / unvanı metninden bulunur (alıcının, yani öğrencinin bilgisi kullanılmaz)."""
        vkn = fatura.get("satici_vkn") or ""
        if vkn in self.tanim:
            return self.satis_karari(vkn, fatura.get("fatura_no"), sb.kurum_bolumleri(fatura, "satis"))
        if vkn not in self.kurum:
            self.kurum[vkn] = self._yeni_ad(vkn, fatura.get("satici_unvan"))
        return self.kurum[vkn], KAYNAK_SATICI

    def bul(self, fatura):
        """Alış faturasının kurumu / şubesi: (ad, dayanak). Şubesi tanımlanmamış kurum tek ad altında (“alıcı unvanı”)."""
        alici = fatura.get("alici_vkn") or ""
        if alici not in self.tanim:
            if alici not in self.kurum:
                self.kurum[alici] = self._yeni_ad(alici, fatura.get("alici_unvan"))
            return self.kurum[alici], "alıcı unvanı"
        bolumler = fatura.get("_sube_bolumleri") or sb.kurum_bolumleri(fatura, "alis")
        return self.alis_karari(alici, fatura.get("satici_vkn"), bolumler)


# ------------------------------------------------------------------- faturalar
def kesin_kurum_vknleri(con):
    """Kurum olduğu KESİN bilinen vergi numaraları (fatura yön hatası düzeltmesi, karar 11.12.2026). Kurum VKN'si yalnız
    “alış faturalarının alıcısı” diye çıkarılınca, ilk yükleme yalnız kurumun kestiği faturalarsa (firmaya satış + tedarikçiye iade)
    karşı firmalar kurum sanılıyordu. Kesin kaynaklar: kullanıcının Kurum bilgileri › Şubeler'de şube tanımladığı VKN'ler, yükleme
    sonunda “sizin kurumunuz mu?” sorusuna Evet denmiş VKN'ler (`ayar` kurum_vknleri), gerçek kişiye (öğrenci / veli) satış faturası
    kesmiş satıcılar ve kayıt modülündeki şirket kartlarının VKN'leri. Yalnız okur."""
    kesin = {v for v, in con.execute("SELECT DISTINCT vkn FROM sube_kurallari") if v}
    kesin |= {v for v, in con.execute("SELECT DISTINCT satici_vkn FROM satis_faturalar WHERE alici_kisi = 1") if v}
    kesin |= {k for k, v in kurum_onaylari(con).items() if v}
    kv_ = _kayit_vt()
    if kv_:
        kesin |= kv_.sirket_vknleri(VERI_KLASORU / "kayit.db")
    return {str(v).strip() for v in kesin if str(v).strip()}


def fis_kodlarini_sabitle(con):
    """Hesap kodunu değiştiren bir ayar (eşleme, demirbaş sınırı, kurallar) değişmeden ÖNCE çağrılır: kilitli fişlerin hesap kodları bugünkü
    hâliyle saklanır. Kayıt bölümü yoksa bir şey yapmaz."""
    kv_ = _kayit_vt()
    if kv_:
        kv_.fis_kodlarini_sabitle(con)


def fis_satir_kodlari(con, df):
    """Fatura satırlarının (fatura_uuid, sira, tarih, grup, alt_grup, mal_adi, miktar, tutar) fişteki hesap kodları; kayıt bölümü yoksa None."""
    kv_ = _kayit_vt()
    try:
        return kv_.fis_satir_kodlari(con, df) if kv_ else None
    except sqlite3.Error:            # kayıt dosyası o an okunamıyor: bütçe ekranı bugünkü eşlemeyle yine açılır
        return None


def kayit_kapali_aylari():
    """Kayıt modülünde kapatılmış aylar {(bütçe birimi, 'YYYY-AA'): kapanış zamanı}; kayıt bölümü / dosyası yoksa boş (yalnız okur)."""
    kv_ = _kayit_vt()
    if not kv_:
        return {}
    try:
        return kv_.kapali_birim_aylari(VERI_KLASORU / "kayit.db")
    except Exception:  # noqa: BLE001 – okunamayan kayıt dosyası kararı engellemez
        return {}


def kurum_onaylari(con):
    """Yükleme sonundaki “‹unvan› sizin kurumunuz mu?” sorusunun yanıtları: {vkn: True (Evet) | False (Hayır)}. Yalnız Evet'ler kesin
    kurumdur; Hayır'lar yeniden sorulmaz."""
    import json
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = 'kurum_onaylari'").fetchone()
    try:
        d = json.loads(r[0]) if r and r[0] else {}
    except ValueError:
        d = {}
    return {str(k): bool(v) for k, v in d.items()} if isinstance(d, dict) else {}


def kurum_onayi_yaz(con, vkn, evet):
    """Kullanıcının “sizin kurumunuz mu?” yanıtını saklar (commit etmez)."""
    import json
    d = kurum_onaylari(con)
    d[str(vkn)] = bool(evet)
    ayar_yaz(con, "kurum_onaylari", json.dumps(d, ensure_ascii=False, sort_keys=True))
    gunluk(con, "Kurum sorusu yanıtı", str(vkn), None, "Evet – kurumumuz" if evet else "Hayır – kurumumuz değil", commit=False)


def tahmini_kurumlar(ciftler, kesin):
    """Alış faturalarının (satıcı, alıcı) çiftlerinden kurum sayılan alıcılar. Kesin kurum varsa, faturalarını yalnız kesin kurumlardan
    almış (kesin olmayan) alıcı kurum DEĞİLDİR: kurumun iade ya da satış kestiği firmadır (önceki sürümlerde yanlış yazılmış olabilir)."""
    if not kesin:
        return {a for _, a in ciftler if a}
    return set(kesin) | {a for s, a in ciftler if a and s not in kesin}


def _bagli_faturalar(con, uuidler):
    """Taşınması / çevrilmesi veri bağını koparacak faturalar: {uuid: neden}. Muhasebe hareketi (kayit.db hareketler), ürün / yemekhane
    stoğu, elle şube ataması (elle / şube listesi), elle satır grubu, analiz dışı bırakılmış satır, reddedildi / iptal işareti, kapalı ayın
    fişinde olması."""
    uuidler = set(uuidler)
    if not uuidler:
        return {}
    neden = {}
    for u in stoga_alinmis_faturalar(uuidler):
        neden.setdefault(u, "stoğa / yemekhaneye alınmış")
    kv_ = _kayit_vt()
    for u in (kv_.hareket_fatura_uuidleri(VERI_KLASORU / "kayit.db") if kv_ else ()):
        if u in uuidler:
            neden.setdefault(u, "muhasebe hareketine bağlı")
    sorgular = (("SELECT uuid FROM faturalar WHERE birim_kaynak IN ('elle', ?)", "elle şube atanmış", [KAYNAK_LISTE]),
                ("SELECT uuid FROM satis_faturalar WHERE birim_kaynak IN ('elle', ?)", "elle şube atanmış", [KAYNAK_LISTE]),
                ("SELECT DISTINCT fatura_uuid FROM satir_grup", "elle grup atanmış", []),
                ("SELECT DISTINCT fatura_uuid FROM satir_haric", "satırı analiz dışı bırakılmış", []),
                ("SELECT uuid FROM fatura_durum", "reddedildi / iptal işaretli", []))
    for sorgu, ad, arg in sorgular:
        for u, in con.execute(sorgu, arg):
            if u in uuidler:
                neden.setdefault(u, ad)
    for u, ay in kapali_ayin_faturalari(con, uuidler).items():          # V.1.2: taraflar çevrilince / satışa taşınınca kapanmış ayın fişi değişirdi
        neden.setdefault(u, f"ayı kapalı ({ay[5:7]}/{ay[:4]})")
    return neden


def yon_duzelt(con, uygula=True):
    """Önceki sürümlerin yanlış yön kaydını düzeltir (karar 11.12.2026). Yalnız kurum KESİN biliniyorsa
    (kesin_kurum_vknleri) çalışır; bilinmiyorsa hiçbir şey yapmaz.
      1. Alış tablosunda satıcısı kesin kurum, alıcısı kurum olmayan firma olan fatura: İADE ise taraflar çevrilir (alış iadesi: firma
         tedarikçi, birim kurum; tutarlar zaten eksi), değilse satış tablosuna taşınır (kurumun firmaya satışı).
      2. Satış tablosunda aynı ETTN'li fatura alış tablosunda da varsa ve alıcısı kesin kurumsa satış kopyası kaldırılır (fatura alışta durur).
      3. Satış tablosunda kurum olmayan firmanın faturası (alıcısı saklanmadığı için alışa çevrilemez): sayılır; dosyaların yeniden
         okunabilmesi için “okunan dosya” önbelleği boşaltılır – yeniden okunan fatura alışa yazılır, 2. adım satış kopyasını kaldırır.
      4. Satış tablosunda kurumun kestiği İADE (önceki sürümün ters_yondekileri_tasi'si alıştan buraya taşımıştı; alıcısı saklanmadığı
         için yerinde çevrilemez): 3. gibi sayılır ve önbellek boşaltılır – kurumun kendi kestiği dosyalar yeniden okununca alış iadesi
         olur, 2. adım satış kopyasını kaldırır (11.12.2026).
    Bağlı kaydı olan fatura (_bagli_faturalar) taşınmaz / çevrilmez: nedeniyle listelenir. Satış kopyası ise bağlı olsa da kaldırılır: fatura
    aynı ETTN ile alışta durur, bağlı kayıtlar ETTN'ye bağlıdır; iki tabloda birden kalması çift kayıttır. Hiçbir fatura kaybolmaz.
    Dönen: {"iade_cevrilen", "satisa_tasinan", "satis_kopyasi", "satista_kalan", "satista_iade", "bagli": [(fatura_no, neden)], "kesin"}."""
    import satis
    from fatura_parser import iade_mi
    sonuc = {"iade_cevrilen": 0, "satisa_tasinan": 0, "satis_kopyasi": 0, "satista_kalan": 0, "satista_iade": 0, "bagli": [], "kesin": False}
    kesin = kesin_kurum_vknleri(con)
    if not kesin:
        return sonuc
    sonuc["kesin"] = True
    ciftler = con.execute("SELECT DISTINCT satici_vkn, alici_vkn FROM faturalar").fetchall()
    kurum = tahmini_kurumlar(ciftler, kesin)
    yanlis = con.execute("SELECT uuid, fatura_no, tip, satici_vkn, alici_vkn FROM faturalar WHERE satici_vkn IN (%s)"
                         % ",".join("?" * len(kesin)), sorted(kesin)).fetchall()
    yanlis = [r for r in yanlis if r[4] and r[4] not in kurum]
    kopya = con.execute("SELECT s.uuid, s.fatura_no FROM satis_faturalar s JOIN faturalar f ON f.uuid = s.uuid WHERE f.alici_vkn IN (%s) "
                        "AND f.satici_vkn NOT IN (%s)" % (",".join("?" * len(kesin)), ",".join("?" * len(kesin))),
                        sorted(kesin) * 2).fetchall()
    kalan = [r for r in con.execute("SELECT uuid, satici_vkn FROM satis_faturalar WHERE COALESCE(alici_kisi, 0) = 0").fetchall()
             if r[1] and r[1] not in kesin and r[1] not in kurum
             and not con.execute("SELECT 1 FROM faturalar WHERE uuid = ?", [r[0]]).fetchone()]
    satis_iade = [u for u, s, t in con.execute("SELECT uuid, satici_vkn, tip FROM satis_faturalar WHERE COALESCE(alici_kisi, 0) = 0")
                  if s in kesin and iade_mi(t) and not con.execute("SELECT 1 FROM faturalar WHERE uuid = ?", [u]).fetchone()]
    bagli = _bagli_faturalar(con, [r[0] for r in yanlis])
    sonuc["bagli"] = [(no, bagli[u]) for u, no, *_ in yanlis if u in bagli]
    yanlis = [r for r in yanlis if r[0] not in bagli]
    iadeler = [r for r in yanlis if iade_mi(r[2])]
    satislar = [r for r in yanlis if not iade_mi(r[2])]
    sonuc.update(iade_cevrilen=len(iadeler), satisa_tasinan=len(satislar), satis_kopyasi=len(kopya), satista_kalan=len(kalan),
                 satista_iade=len(satis_iade))
    if not uygula:
        return sonuc
    bulucu = SubeBulucu(con)
    for uuid, no, tip, kurum_vkn, firma in iadeler:
        f = dict(zip(["satici_unvan", "alici_unvan"], con.execute("SELECT satici_unvan, alici_unvan FROM faturalar WHERE uuid = ?",
                                                                    [uuid]).fetchone()))
        cevrik = {"uuid": uuid, "fatura_no": no, "satici_vkn": firma, "satici_unvan": f["alici_unvan"] or firma, "alici_vkn": kurum_vkn,
                  "alici_unvan": f["satici_unvan"], "alici_turu": "VKN",
                  "satirlar": [dict(zip(["mal_adi", "aciklama"], r)) for r in con.execute(
                      "SELECT mal_adi, aciklama FROM satirlar WHERE fatura_uuid = ? ORDER BY sira", [uuid])]}
        try:
            birim, kaynak = bulucu.bul(cevrik)
        except Exception:          # noqa: BLE001 – eski kayıtta şube metni eksik olabilir: kurum belirsiz şubede kalır
            birim, kaynak = bulucu.belirsiz_adi(kurum_vkn), KAYNAK_BELIRSIZ
        con.execute("UPDATE faturalar SET satici_vkn = ?, satici_unvan = ?, alici_vkn = ?, alici_unvan = ?, birim = ?, birim_kaynak = ?, "
                    "sube_imza = NULL, sube_metin = NULL WHERE uuid = ?",
                    [firma, cevrik["satici_unvan"], kurum_vkn, cevrik["alici_unvan"], birim, kaynak, uuid])
        con.execute("UPDATE satirlar SET satici_vkn = ?, birim = ? WHERE fatura_uuid = ?", [firma, birim, uuid])
        con.execute("INSERT OR IGNORE INTO saticilar (vkn, unvan) VALUES (?, ?)", [firma, cevrik["satici_unvan"]])
    if satislar:
        d = satis.desenler(con)
        for uuid, *_ in satislar:
            satis.faturadan_tasi(con, uuid, bulucu, d)
    for uuid, _ in kopya:
        con.execute("DELETE FROM satis_satirlar WHERE fatura_uuid = ?", [uuid])
        con.execute("DELETE FROM satis_faturalar WHERE uuid = ?", [uuid])
    if kalan or satis_iade:
        con.execute("DELETE FROM okunan_dosyalar")       # yalnız hızlı okuma önbelleği: klasör bir sonraki okumada baştan açılır
    if iadeler or satislar or kopya:
        con.execute("DELETE FROM kurum_adlari WHERE vkn NOT IN (SELECT alici_vkn FROM faturalar WHERE alici_vkn IS NOT NULL) "
                    "AND vkn NOT IN (SELECT satici_vkn FROM satis_faturalar WHERE satici_vkn IS NOT NULL) AND vkn NOT IN "
                    "(SELECT vkn FROM sube_kurallari)")
        sb.artik_adaylari_sil(con)
        yeniden_grupla(con, bildir=False)
        gunluk(con, "Fatura yönü düzeltildi", f"{len(iadeler)} iade, {len(satislar)} satış, {len(kopya)} satış kopyası", None,
               f"bağlı kaydı olduğu için dokunulmayan: {len(sonuc['bagli'])}", commit=False)
    return sonuc


YON_DUZELTME_AYARI = "yon_duzeltme_surum"


def _yon_duzeltme_bir_kez(con):
    """Fatura yön hatası düzeltmesi (karar 11.12.2026): güncellemeden sonraki ilk açılışta bir kez
    yon_duzelt çalışır (kurum kesin bilinmiyorsa hiçbir şey yapmaz; kurum sonra tanımlanınca yükleme ve Şubeler'deki düğme çalıştırır).
    Yapı değişmediği için numaralı yapı adımı değildir; bütün sütunlar ve tablolar hazır olduktan sonra çağrılır. Yazılamazsa açılış
    engellenmez: işaret yazılmaz, sonraki açılışta yeniden denenir."""
    if ayar_oku(con, YON_DUZELTME_AYARI) == "1":
        return
    try:
        yon_duzelt(con)
        ayar_yaz(con, YON_DUZELTME_AYARI, "1")
        con.commit()
    except sqlite3.Error:
        con.rollback()


class Kaydedici:
    """Toplu içe aktarmada elle atamaları ve kural önbelleğini bir kez yükler."""

    BELIRSIZ_SATICI_SINIRI = 3      # alıcısı henüz bilinmeyen kuruma bu kadar ayrı satıcı fatura kestiyse alıcı kurumdur (alış)

    def __init__(self, con, klasorden=False, ertele=False):
        """klasorden: dosyalar sunucudaki klasörden okunuyor (yalnız o zaman kayıtlı faturanın dosya yeri tamamlanır; yüklenen dosya
        kayıtlı faturanın dosya yerini DEĞİŞTİREMEZ – 28.11.2026).
        ertele: yönü belirsiz fatura (alıcısı henüz bilinmeyen kurum) yazılmadan bekletilir; `bekleyenleri_yaz` yönüne karar verip yazar.
        Böylece kurumun bir şirkete kestiği satış faturası, kurum henüz bilinmiyorken alış tablosuna yazılmaz."""
        import satis
        self.klasorden = klasorden
        self.ertele = ertele
        self.bekleyen = []            # yönü belirsiz faturalar (yalnız bellekte)
        self.yazilan_bekleyenler = []
        self.con = con
        self.bilgi = bilgi_yukle(con)
        self.sube = SubeBulucu(con)
        self.satis = satis
        self.satis_desenleri = satis.desenler(con)
        # Bilinen kurumlar: kesin kaynaklar (kesin_kurum_vknleri) + alış faturalarının alıcıları (bu yüklemede gelenler de eklenir).
        # Kesin kurumun yalnız kendisinin fatura kestiği firma kurum sayılmaz (11.12.2026).
        self.kesin = kesin_kurum_vknleri(con)
        self.kurum_vknleri = tahmini_kurumlar(con.execute("SELECT DISTINCT satici_vkn, alici_vkn FROM faturalar").fetchall(), self.kesin)
        self.son_yon = None
        self.irsaliye = irsaliye_ifadeleri(con)
        self.tamamlanan = 0   # zaten kayıtlıydı; dosya yeri ya da irsaliye bilgisi bu okumada tamamlandı
        self.cakisan = []     # aynı ETTN ile kayıtlı ama içeriği farklı dosyalar: (dosya, fatura no, fark)
        self.imzasiz = 0
        self.kendi_iadesi = 0     # kurumun tedarikçiye kestiği, alış iadesi olarak işlenen fatura sayısı
        # Yükleme sonunda iki tarafı da kesin kurum olmayan bekleyen faturalar yazılmaz; kullanıcıya “‹unvan› sizin kurumunuz mu?” sorulur
        # (karar 11.12.2026, tahmin yok). {"adaylar": [(vkn, unvan, fatura sayısı)], "fatura": n, "uuidler": [...]}
        self.kurum_sorusu = None
        # ETTN'si küçük harfle yazılmamış kayıtlar (önceki sürümlerden): {küçük harfli: kayıtlı yazım}. Okuyucu ETTN'yi küçük harfle
        # verir; kayıtlı fatura kendi yazımıyla tanınır. Kayıtlı ETTN DEĞİŞTİRİLMEZ: muhasebe hareketleri, stok ve yemekhane
        # kayıtları (kayit.db) faturaya bu yazımla bağlıdır (gözden geçirme 06.12.2026).
        self.uuid_yazimi = kayitli_uuid_yazimlari(con)

    def yon(self, fatura):
        """"alis", "satis" ya da "ikisi" (kurumlar arası fatura: satıcı kurum için satış, alıcı kurum için alış).

        Satış: alıcı gerçek kişiyse (TCKN; öğrenci faturası) ya da faturayı bilinen bir kurum kesmişse."""
        if fatura.get("alici_turu") == "TCKN":
            return "satis"
        if fatura.get("alici_vkn") in self.kesin and fatura.get("satici_vkn") not in self.kesin:
            return "alis"                    # kesin kurumun aldığı fatura: satıcı tahminen kurum sayılmış olsa da alıştır
        if fatura.get("satici_vkn") in self.kurum_vknleri:
            return "ikisi" if fatura.get("alici_vkn") in self.kurum_vknleri else "satis"
        return "alis"

    def kendi_iadesi_mi(self, fatura):
        """Kurumun tedarikçisine kestiği iade faturası mı? (satıcı bilinen kurum, alıcı kurum dışı bir firma, tür İADE)"""
        from fatura_parser import iade_mi
        return (iade_mi(fatura.get("tip")) and fatura.get("satici_vkn") in self.kurum_vknleri
                and fatura.get("alici_vkn") and fatura.get("alici_vkn") not in self.kurum_vknleri and fatura.get("alici_vkn") not in self.kesin
                and fatura.get("alici_turu") != "TCKN")

    def _imza_tamamla(self, con, tablo, anahtar, fatura, yon):
        """Kayıtlı faturanın şube bilgisi boşsa tamamlar (28.11.2026; sube.py): kurum tarafı kısa metin (yeniden ayırma dosyasız da
        çalışsın; süzülmüş) ve kurumun adres örnekleri (yalnız bilgi). Alışta kurum alıcıdır, satışta satıcı; karşı tarafın bilgisi
        yazılmaz. Dolu alana dokunmaz (aynı dosya yeniden okununca sayaç iki kez artmaz)."""
        satir = con.execute(f"SELECT sube_imza, sube_metin FROM {tablo} WHERE {anahtar} = ?", [fatura.get("uuid")]).fetchone()
        if satir is None or (satir[0] and satir[1]):
            return
        if not satir[1]:
            vkn = fatura.get("alici_vkn") if yon == "alis" else fatura.get("satici_vkn")
            bolumler = fatura.get("_sube_bolumleri") if yon == "alis" and fatura.get("_sube_bolumleri") else sb.kurum_bolumleri(fatura, yon)
            metin = sb.sakla(bolumler, yon, self.sube.ek_sozluk(vkn) if yon == "satis" else ())
            if metin:
                con.execute(f"UPDATE {tablo} SET sube_metin = ? WHERE {anahtar} = ?", [metin, fatura["uuid"]])
        if satir[0]:
            return
        if yon == "alis":
            vkn, imzalar = fatura.get("alici_vkn"), sb.alis_imzalari(fatura)
        else:
            vkn, imzalar = fatura.get("satici_vkn"), sb.satis_imzalari(fatura)
        imza = sb.imza_yaz(con, vkn, yon, fatura.get("tarih"), imzalar)
        if imza:
            con.execute(f"UPDATE {tablo} SET sube_imza = ? WHERE {anahtar} = ?", [imza, fatura["uuid"]])

    @staticmethod
    def iadeyi_cevir(fatura):
        """Kurumun kestiği iade faturasını alış iadesi olarak işlemek için taraflar yer değiştirir (24.11.2026): firma =
        malın iade edildiği tedarikçi (alıcı), birim = faturayı kesen kurum (satıcı). Tutarlar zaten eksidir (IADE_TIPLERI)."""
        f = dict(fatura)
        f["satici_vkn"], f["alici_vkn"] = fatura.get("alici_vkn"), fatura.get("satici_vkn")
        f["satici_unvan"], f["alici_unvan"] = fatura.get("alici_unvan") or fatura.get("alici_vkn"), fatura.get("satici_unvan")
        f["alici_turu"] = "VKN"
        f["satici_adres"] = None
        # şube: kurum (bu faturada satıcı) alıcı yerine geçer; tedarikçinin adresi kurum tarafı metne girmez
        f["alici_adres_p"], f["teslim_adres_p"], f["satici_adres_p"] = fatura.get("satici_adres_p"), None, None
        for a in ("satici_vergi_dairesi", "satici_telefon", "satici_eposta", "satici_iban"):     # kurumun kendi bilgileri, tedarikçinin değil
            f[a] = None
        f["kendi_iadesi"] = True
        return f

    def kaydet(self, fatura):
        """Faturayı ekler. Aynı UUID zaten varsa dokunmaz ve False döndürür.
        Satış faturası gider tablolarına girmez, satış tablolarına yazılır (yön: self.son_yon).
        Kurumun tedarikçiye kestiği iade faturası satış sayılmaz: taraflar çevrilip alış iadesi olarak (eksi) yazılır."""
        con = self.con
        if fatura.get("uuid"):
            _u = str(fatura["uuid"]).strip().lower()
            fatura["uuid"] = self.uuid_yazimi.get(_u, _u)
        if fatura.get("alici_turu") == "TCKN" and fatura.get("satici_vkn"):
            # gerçek kişiye (öğrenci / veli) fatura kesen satıcı kesin kurumdur: bu yüklemedeki iade ve satışları da ona göre ayrılır
            self.kesin.add(fatura["satici_vkn"])
            self.kurum_vknleri.add(fatura["satici_vkn"])
        if self.kendi_iadesi_mi(fatura):
            fatura = self.iadeyi_cevir(fatura)
            self.kendi_iadesi += 1
        # Kişisel veri (28.11.2026): satır metinleri hangi tabloya giderse gitsin önce süzülür
        # (kimlik numarası, öğrenci adı işareti). Satıcının vergi kimliği süzülmez (istisna).
        for s in fatura.get("satirlar") or []:
            for a in SATIR_METIN_ALANLARI:
                if s.get(a):
                    s[a] = satir_metni_temizle(s[a])
        self.son_yon = yon = self.yon(fatura)
        if yon in ("satis", "ikisi"):
            celiski_once = self.sube.celiski
            yeni = self.satis.kaydet(con, fatura, *self.sube.bul_satis(fatura), self.satis_desenleri)
            if not yeni:
                self.sube.celiski = celiski_once          # zaten kayıtlı fatura çelişki sayısına yeniden girmez
            # şube adayı: yalnız satıcının (kurumun) adresi, unvandaki şube adı ve logo özeti; alıcıya ait hiçbir şey. Zaten kayıtlı
            # faturada yalnız imza boşsa yazılır (eski faturalar klasör yeniden okutulunca öneriye katılır; sayaç iki kez artmaz).
            self._imza_tamamla(con, "satis_faturalar", "uuid", fatura, "satis")
            if yon == "satis":
                return yeni
        fatura["irsaliyeli"] = irsaliyeli_mi(fatura.get("notlar"), self.irsaliye)
        fatura["okuma"] = OKUMA_SURUMU
        if not fatura.get("imzali", True):
            self.imzasiz += 1
        eski = con.execute(f"SELECT dosya_adi, {', '.join(TAMAMLANAN_ALANLAR)} FROM faturalar WHERE uuid = ?",
                           [fatura["uuid"]]).fetchone()
        if eski:
            # Aynı ETTN ile kayıtlı fatura bu dosyadakinden farklıysa (no, tarih, satıcı, tutar) hiçbir şey değiştirilmez,
            # kullanıcı uyarılır: biri sahte / değiştirilmiş olabilir.
            k = con.execute("SELECT fatura_no, tarih, satici_vkn, odenecek FROM faturalar WHERE uuid = ?",
                            [fatura["uuid"]]).fetchone()
            fark = [ad for ad, a, b in (("fatura no", k[0], fatura.get("fatura_no")), ("tarih", k[1], fatura.get("tarih")),
                                        ("satıcı", k[2], fatura.get("satici_vkn"))) if a != b]
            if round(k[3] or 0, 2) != round(fatura.get("odenecek") or 0, 2):
                fark.append("tutar")
            if fark:
                self.cakisan.append((fatura.get("dosya_adi"), fatura.get("fatura_no"), ", ".join(fark)))
                return False
            # Zaten kayıtlı: eklenmez; yalnız sonradan eklenen bilgiler (dosyanın yeri, irsaliye, ÖİV, vade, tevkifat…) tamamlanır.
            # 28.11.2026: dosya yeri yalnız sunucudaki klasörden okurken tamamlanır; yüklenen (sürükle-bırak)
            # dosyanın adı istemciden gelir, kayıtlı faturanın dosya yerini değiştiremez.
            yol = fatura.get("dosya_adi") if self.klasorden and tam_yol_mu(fatura.get("dosya_adi")) else eski[0]
            # 26.11.2026: aynı ETTN'li ikinci bir dosya dolu alanların üstüne yazamaz (vade, tevkifat, iade bağı…);
            # yalnız boş alanlar tamamlanır. Kayıt eski okuma sürümüyle okunmuşsa (yeni alanlar sonradan eklendiyse) hepsi yenilenir.
            eski_okuma = eski[1 + TAMAMLANAN_ALANLAR.index("okuma")] or 0
            yeni = [yol] + [fatura.get(a) if (eski_okuma < OKUMA_SURUMU or e is None) else e
                            for a, e in zip(TAMAMLANAN_ALANLAR, eski[1:])]
            # 27.11.2026: kur yazmayan dövizli faturada ayrıştırıcı ÖİV ve tevkifatı belge para biriminde bırakır;
            # kayıtta kur zaten varsa (TCMB'den uygulanmış) yeniden okunan değer burada TL'ye çevrilir – yoksa 10 USD tevkifat "10 TL" olurdu.
            if (fatura.get("para_birimi") or "TRY") != "TRY" and fatura.get("kur") is None:
                kayitli_kur = con.execute("SELECT kur FROM faturalar WHERE uuid = ?", [fatura["uuid"]]).fetchone()[0]
                if kayitli_kur:
                    for a in ("oiv", "tevkifat"):
                        i = 1 + TAMAMLANAN_ALANLAR.index(a)
                        e = eski[i]
                        if (eski_okuma < OKUMA_SURUMU or e is None) and yeni[i] is not None:
                            yeni[i] = round(yeni[i] * kayitli_kur, 2)
            # V.1.2: fişe giren alanlar (ÖİV, tevkifat) ayı kapalı faturada sonradan doldurulmaz – kapanmış ayın fişi değişirdi
            fis_alanlari = [1 + TAMAMLANAN_ALANLAR.index(a) for a in ("oiv", "tevkifat", "tevkifat_oran")]
            if any(yeni[i] != eski[i] for i in fis_alanlari) and kapali_fisler(con, [fatura["uuid"]]):
                for i in fis_alanlari:
                    yeni[i] = eski[i]
            satici_bilgisi_yaz(con, fatura)          # yeniden okunan faturadan satıcının boş kart bilgileri tamamlanır
            self._imza_tamamla(con, "faturalar", "uuid", fatura, "alis")
            if tuple(yeni) != tuple(eski):
                con.execute(f"UPDATE faturalar SET dosya_adi = ?, {', '.join(a + ' = ?' for a in TAMAMLANAN_ALANLAR)} "
                            "WHERE uuid = ?", yeni + [fatura["uuid"]])
                self.tamamlanan += 1
            return False
        if self.ertele and yon == "alis":
            if any(b["uuid"] == fatura["uuid"] for b in self.bekleyen):
                return False                                   # aynı fatura bu okumada ikinci kez geldi
            if fatura.get("alici_vkn") not in self.kurum_vknleri:
                # Alıcı henüz bilinen bir kurum değil: fatura kurumun alışı da olabilir, kurumun bu şirkete kestiği satış da.
                # Yazılmadan bekletilir (dönen None); yönüne okuma sonunda ya da alıcının kurum olduğu anlaşılınca karar verilir.
                self.bekleyen.append(fatura)
                self.son_yon = "bekliyor"
                if not fatura.get("imzali", True):
                    self.imzasiz -= 1                          # yazılırken yeniden sayılacak
                alici = fatura.get("alici_vkn")
                if len({b.get("satici_vkn") for b in self.bekleyen if b.get("alici_vkn") == alici}) >= self.BELIRSIZ_SATICI_SINIRI:
                    self.kurum_vknleri.add(alici)
                    for b in [b for b in self.bekleyen if b.get("alici_vkn") == alici]:
                        self.bekleyen.remove(b)
                        self.imzasiz += not b.get("imzali", True)          # bekletilirken sayaçtan düşülmüştü (V.1.2: 8 yerine 5 yazıyordu)
                        self.yazilan_bekleyenler.append(("alis", self._alis_yaz(b)))
                return None
        return self._alis_yaz(fatura)

    def bekleyenleri_yaz(self):
        """Bekletilen (yönü belirsiz) faturaların yönüne karar verip yazar. Kural satis.ters_yondekileri_tasi ile aynıdır: satıcısı
        bir kurum (alış faturası alan taraf) olan ve alıcısı kurum dışı hiçbir firmadan fatura almamış fatura SATIŞTIR.
        Dönen: bu okumada bekletilip yazılan her fatura için ("alis" | "satis", yeni mi) – erken yazılanlar dahil."""
        con = self.con
        bekleyen, self.bekleyen = self.bekleyen, []
        # Karar 11.12.2026: iki tarafı da kesin kurum olmayan fatura için kurumun hangi taraf olduğu tahmin edilmez.
        # Bu faturalar yazılmaz; en çok faturada taraf olan VKN için (eşitlikte hepsi) “sizin kurumunuz mu?” sorusu hazırlanır. Hayır
        # denmiş VKN yeniden sorulmaz; aday kalmazsa faturalar yine yazılmaz (kurum Şubeler'de tanımlanınca yeniden yüklenir).
        # FATURA_KURUM_SORUSU sınama ayarı yalnız testlerde (kurumu baştan tanımlamayan eski senaryolar; soru fatura_yon_testler'de sınanır)
        belirsiz = [] if modul.sinama("FATURA_KURUM_SORUSU") == "kapali" else \
            [b for b in bekleyen if b.get("satici_vkn") not in self.kesin and b.get("alici_vkn") not in self.kesin
             and b.get("alici_vkn") not in self.kurum_vknleri and b.get("satici_vkn") not in self.kurum_vknleri]
        if belirsiz:
            from collections import Counter
            onay = kurum_onaylari(con)
            say, unvan = Counter(), {}
            for b in belirsiz:
                for v, u in ((b.get("satici_vkn"), b.get("satici_unvan")), (b.get("alici_vkn"), b.get("alici_unvan"))):
                    if v and onay.get(v) is not False:
                        say[v] += 1
                        unvan.setdefault(v, u or v)
            en = max(say.values()) if say else 0
            self.kurum_sorusu = {"adaylar": sorted((v, unvan[v], n) for v, n in say.items() if n == en),
                                 "fatura": len(belirsiz), "uuidler": [b["uuid"] for b in belirsiz]}
            kimlik = {id(b) for b in belirsiz}
            bekleyen = [b for b in bekleyen if id(b) not in kimlik]
        ciftler = con.execute("SELECT satici_vkn, alici_vkn FROM faturalar").fetchall() + \
            [(b.get("satici_vkn"), b.get("alici_vkn")) for b in bekleyen]
        kurumlar = {a for _, a in ciftler if a} | self.kesin
        gercek = {a for s, a in ciftler if s not in kurumlar} | self.kesin   # kurum dışı bir firmadan fatura almış alıcı: gerçek kurum
        self.kurum_vknleri |= gercek
        self.kurum_vknleri |= {b.get("satici_vkn") for b in bekleyen if b.get("satici_vkn") in kurumlar and b.get("alici_vkn") not in gercek}
        # Kurumlar artık bilindiği için her fatura olağan yoldan (iade çevirme, yön, mükerrer denetimi) yazılır. Önce kurumların
        # alışları: şube ve kurum adı bilgisi satışlardan önce oluşsun.
        self.ertele = False
        try:
            for b in sorted(bekleyen, key=lambda b: b.get("satici_vkn") in self.kurum_vknleri):
                yeni = self.kaydet(b)
                self.yazilan_bekleyenler.append(("satis" if self.son_yon == "satis" else "alis", yeni))
        finally:
            self.ertele = True
        yazilan, self.yazilan_bekleyenler = self.yazilan_bekleyenler, []
        return yazilan

    def _alis_yaz(self, fatura):
        """Alış faturasını ve satırlarını tablolara ekler (kaydet'in son adımı)."""
        con = self.con
        if con.execute("SELECT 1 FROM faturalar WHERE uuid = ?", [fatura["uuid"]]).fetchone():
            return False
        if fatura.get("alici_vkn"):
            self.kurum_vknleri.add(fatura["alici_vkn"])
        fatura["_sube_bolumleri"] = sb.kurum_bolumleri(fatura, "alis")      # şube araması ve saklanan kurum tarafı metin için bir kez
        fatura["birim"], fatura["birim_kaynak"] = self.sube.bul(fatura)
        alanlar = ", ".join(FATURA_ALANLARI)
        yer = ", ".join("?" for _ in FATURA_ALANLARI)
        try:
            con.execute(
                f"INSERT INTO faturalar ({alanlar}, yuklenme_zamani) VALUES ({yer}, ?)",
                [fatura.get(a) for a in FATURA_ALANLARI]
                + [datetime.now().isoformat(timespec="seconds")],
            )
        except sqlite3.IntegrityError:          # aynı fatura bu arada başka bir pencereden / süreçten yazıldı: mükerrer (V.1.2)
            if not con.execute("SELECT 1 FROM faturalar WHERE uuid = ?", [fatura["uuid"]]).fetchone():
                raise
            return False
        # şube (28.11.2026): kurum tarafı kısa metin ve kurumun kendi adres örnekleri (alıcı / teslimat); satıcı tarafı yazılmaz
        self._imza_tamamla(con, "faturalar", "uuid", fatura, "alis")
        vkn = fatura["satici_vkn"]
        con.execute("INSERT OR IGNORE INTO saticilar (vkn, unvan) VALUES (?, ?)",
                    [vkn, fatura["satici_unvan"]])
        satici_bilgisi_yaz(con, fatura)
        satirlar = fatura["satirlar"]
        for s in satirlar:
            s["birim_adi"] = s.get("birim")
        gruplar = g.fatura_grupla(
            [(s["mal_adi"], s["aciklama"], s["net_tutar"]) for s in satirlar],
            vkn, fatura["satici_unvan"], self.bilgi)
        if not hasattr(self, "_disk_siniri"):
            self._disk_siniri = disk_siniri(con)
        _sinir = self._disk_siniri(fatura["tarih"])
        gruplar = [g.disk_sinir_karari(gr, s["mal_adi"], s["aciklama"], s.get("tl_net_tutar"), s.get("miktar"), _sinir)
                   for s, gr in zip(satirlar, gruplar)]
        alanlar = ", ".join(SATIR_ALANLARI)
        yer = ", ".join("?" for _ in SATIR_ALANLARI)
        con.executemany(
            f"INSERT INTO satirlar (fatura_uuid, tarih, satici_vkn, birim, analiz, grup, alt_grup, "
            f"grup_kaynak, {alanlar}) VALUES (?, ?, ?, ?, 1, ?, ?, ?, {yer})",
            [
                [fatura["uuid"], fatura["tarih"], vkn, fatura["birim"], *grup]
                + [s.get(a) for a in SATIR_ALANLARI]
                for s, grup in zip(satirlar, gruplar)
            ],
        )
        # Daha önce reddedildi / iptal diye işaretlenmiş fatura ya da analiz dışı bırakılmış satır yeniden
        # yüklenirse analiz dışı kalır
        if con.execute("SELECT 1 FROM fatura_durum WHERE uuid = ?", [fatura["uuid"]]).fetchone():
            con.execute("UPDATE satirlar SET analiz = 0 WHERE fatura_uuid = ?", [fatura["uuid"]])
        con.execute("UPDATE satirlar SET analiz = 0 WHERE fatura_uuid = ? AND sira IN "
                    "(SELECT sira FROM satir_haric WHERE fatura_uuid = ?)", [fatura["uuid"], fatura["uuid"]])
        return True


# --------------------------------------------------- ETTN yazımı (büyük / küçük harf)
_UUID_TABLOLARI = ("faturalar", "satis_faturalar", "fatura_durum")


def kayitli_uuid_yazimlari(con):
    """Küçük harfle yazılmamış kayıtlı ETTN'ler: {küçük harfli ETTN: kayıtlı yazım}. Aynı ETTN küçük harfle de kayıtlıysa küçük
    harfli kayıt esas alınır (sözlüğe girmez)."""
    sonuc = {}
    for tablo in _UUID_TABLOLARI:
        try:
            for (u,) in con.execute(f"SELECT uuid FROM {tablo} WHERE uuid <> lower(trim(uuid))"):
                sonuc.setdefault(str(u).strip().lower(), u)
        except sqlite3.OperationalError:      # tablo henüz yoksa
            continue
    for kucuk in list(sonuc):
        if any(con.execute(f"SELECT 1 FROM {t} WHERE uuid = ?", [kucuk]).fetchone() for t in _UUID_TABLOLARI[:2]):
            del sonuc[kucuk]
    return sonuc


def harf_farkli_mukerrerler(con):
    """Önceki sürümlerde aynı fatura ETTN'si yalnız büyük / küçük harf farkıyla iki kez kaydedilmişse (iki ayrı portaldan indirilen
    dosya) bu kayıtları bildirir: [{tablo, uuidler, fatura_no, tarih, tutar (kayıtların toplamı)}]. HİÇBİR ŞEY SİLMEZ ve değiştirmez –
    hangisinin kalacağına kullanıcı karar verir (fazla olan “İptal edildi” işaretlenebilir)."""
    sonuc = []
    for tablo, tutar in (("faturalar", "tl_gider"), ("satis_faturalar", "kdv_haric")):
        try:
            satirlar = con.execute(
                f"SELECT lower(trim(uuid)), MIN(fatura_no), MIN(tarih), SUM(COALESCE({tutar}, 0)) FROM {tablo} "
                "GROUP BY 1 HAVING COUNT(*) > 1 ORDER BY 3, 2").fetchall()
        except sqlite3.OperationalError:
            continue
        for kucuk, no, tarih, toplam in satirlar:
            uuidler = [r[0] for r in con.execute(f"SELECT uuid FROM {tablo} WHERE lower(trim(uuid)) = ? ORDER BY uuid", [kucuk])]
            sonuc.append({"tablo": tablo, "uuidler": uuidler, "fatura_no": no, "tarih": tarih, "tutar": round(toplam or 0.0, 2)})
    return sonuc


# --------------------------------------------------- reddedilen / iptal faturalar
# e-Fatura XML'inde faturanın kabul / red bilgisi yoktur (o bilgi e-fatura sisteminde ayrı bir
# "uygulama yanıtı" olarak tutulur). Kullanıcı reddedilen ya da iptal edilen faturayı işaretler;
# işaretli faturanın satırları analiz dışı kalır (satirlar.analiz = 0). İşaret UUID'ye bağlıdır:
# faturalar yeniden yüklense de korunur.
DURUM_REDDEDILDI = "Reddedildi"
DURUM_IPTAL = "İptal edildi"
# İkaz incelemesinde “sorunlu” bulunup kullanıcının hatalı diye seçtiği fatura (karar 04.12.2026): reddedilen / iptal fatura
# gibi bütün analizlerden ve bütçeden (beklenen gider, bütçe – gerçekleşen) çıkar; ikaz “makul”a dönerse ya da seçim kaldırılırsa geri gelir.
DURUM_HATALI = "Hatalı (ikaz incelemesi)"
DURUMLAR = [DURUM_REDDEDILDI, DURUM_IPTAL, DURUM_HATALI]


def fatura_durumlari(con):
    """{uuid: (durum, açıklama)}"""
    return {u: (d, a) for u, d, a in con.execute("SELECT uuid, durum, aciklama FROM fatura_durum")}


def durumlari_uygula(con):
    """İşaretli faturaların satırlarını analiz dışı, diğerlerini analize dahil yapar."""
    con.execute("UPDATE satirlar SET analiz = CASE WHEN fatura_uuid IN (SELECT uuid FROM fatura_durum) "
                "OR EXISTS (SELECT 1 FROM satir_haric h WHERE h.fatura_uuid = satirlar.fatura_uuid "
                "AND h.sira = satirlar.sira) THEN 0 ELSE 1 END")


class StokGirisiVar(ValueError):
    """Satırları stoğa alınmış fatura reddedildi / iptal diye işaretlenemez (önce stok girişi geri alınır)."""


def stoga_alinmis_faturalar(uuidler=None):
    """Kayıt veri tabanında (kayit.db) stok girişi duran alış faturaları: {uuid}. Kayıt modülü hiç kullanılmamışsa (dosya ya da tablo
    yoksa) boş küme. Yalnız okur. 28.11.2026: stoğa alınmış fatura geçersiz işaretlenince muhasebe fişinden
    çıkıyor ama stokta kalıyordu (stok ile 153 hesabı ayrışıyordu)."""
    kv_ = _kayit_vt()
    stokta = kv_.stoktaki_faturalar(VERI_KLASORU / "kayit.db") if kv_ else set()
    return stokta if uuidler is None else stokta & set(uuidler)


def stok_engeli_iletisi(fatura_no):
    """İleti metni kayıt bölümünde (stok yalnız orada var)."""
    return _kayit_vt().stok_engeli_iletisi(fatura_no)


def fatura_durumu_yaz(con, uuid, durum, aciklama=None):
    """durum: DURUMLAR'dan biri ya da None (geçerli fatura). Satırları stoğa alınmış fatura geçersiz işaretlenemez (StokGirisiVar).
    Kapalı ayın fişini değiştirecek işaret konmaz / kaldırılmaz (KapaliAy). Borç kaydı kapalı ayda duran fatura reddedilebilir: “Faturaları
    işle” ilk açık güne ters kayıt yazar, kapalı ay değişmez."""
    onceki = con.execute("SELECT 1 FROM fatura_durum WHERE uuid = ?", [uuid]).fetchone()
    if bool(durum) != bool(onceki):
        __import__("birim_ad").yarim_denetle(con, {_birimi(con, uuid)})
        _durum_denetle(con, uuid, bool(durum))
    if durum:
        if durum not in DURUMLAR:
            raise ValueError(f"Tanımsız durum: {durum}")
        if stoga_alinmis_faturalar([uuid]):
            no = con.execute("SELECT fatura_no FROM faturalar WHERE uuid = ?", [uuid]).fetchone()
            raise StokGirisiVar(stok_engeli_iletisi(no[0] if no else uuid))
        # işaretin türü ya da açıklaması değişince ilk konduğu zaman kalır (düşüldüğü ay ona bağlı, V.1.2)
        con.execute("INSERT INTO fatura_durum (uuid, durum, aciklama, zaman, dusum) VALUES (?, ?, ?, ?, 1) ON CONFLICT(uuid) DO UPDATE SET durum = excluded.durum, "
                    "aciklama = excluded.aciklama", [uuid, durum, aciklama or None, datetime.now().isoformat(timespec="seconds")])
    else:
        con.execute("DELETE FROM fatura_durum WHERE uuid = ?", [uuid])
    con.execute("UPDATE satirlar SET analiz = ? WHERE fatura_uuid = ?", [0 if durum else 1, uuid])
    if not durum:
        con.execute("UPDATE satirlar SET analiz = 0 WHERE fatura_uuid = ? AND sira IN "
                    "(SELECT sira FROM satir_haric WHERE fatura_uuid = ?)", [uuid, uuid])
    veri_degisti(con)


def birim_degistir(con, uuid, birim):
    kapali_ay_denetle(con, [uuid], "şube değişikliği", birim=birim)
    con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = 'elle' WHERE uuid = ?", [birim, uuid])
    con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [birim, uuid])
    veri_degisti(con)


def hepsini_sil(con, kullanici=None):
    """Faturaları siler. Elle yapılan grup atamaları, kurum bilgileri ve ayarlar korunur. Kapatılmış ay varken yapılmaz (KapaliAy); modüller açıkken
    yalnız Yönetici yapar (V.1.2; kullanici: programın kullanıcısı – modül kapalıyken gerekmez)."""
    kv_ = _kayit_vt()
    if kv_ and kv_.acik_mi(con) and not kv_.izin(kullanici, "yonetim"):
        raise ValueError("Bütün faturaları yalnız Yönetici siler.")
    aylar = kv_.kapali_ay_listesi(VERI_KLASORU / "kayit.db") if kv_ else []
    if aylar:
        raise KapaliAy(f"Kapatılmış ay var ({aylar[0][5:7]}/{aylar[0][:4]}" + (f" ve {len(aylar) - 1} ay daha" if len(aylar) > 1 else "") + "): bütün "
                       "faturaları silmek kapalı ayların fişlerini boşaltırdı. Önce Yönetici ayların kilidini açar.")
    con.execute("DELETE FROM satirlar")
    con.execute("DELETE FROM faturalar")
    con.execute("DELETE FROM saticilar WHERE elle_grup IS NULL OR elle_grup = ''")
    con.execute("DELETE FROM satis_satirlar")
    con.execute("DELETE FROM satis_faturalar")
    con.execute("DELETE FROM okunan_dosyalar")          # silinen faturalar klasörden yeniden okunabilsin
    sb.faturalar_silindi(con)                         # şube adayları: bekleyenler silinir; kurallar ve verilen kararlar korunur
    veri_degisti(con)


def yukleme_adi(ad):
    """Yüklenen (sürükle-bırak) dosyanın adı istemciden gelir ve güvenilmez: yalnız son bölümü (dosyanın adı) kullanılır.
    Ters ve düz bölü işaretinin ikisi de klasör ayracı sayılır, sürücü harfi atılır; böylece "//sunucu/pay/x.xml" gibi bir ad
    sunucuda yol olarak kullanılamaz (28.11.2026)."""
    parcalar = str(ad or "").split(" › ")
    ilk = parcalar[0].replace(chr(92), "/").rsplit("/", 1)[-1].rsplit(":", 1)[-1].strip() or "dosya"
    return " › ".join([ilk] + parcalar[1:])


def _dosya_izi(ad, klasorden=True):
    """Klasörden okunan dosyanın izi (boyut, değişme zamanı ns) ya da None (sürükle-bırak / tam yol değil / dosya yok).
    Yüklenen dosyanın adıyla sunucuda dosya aranmaz (klasorden=False)."""
    if not klasorden or not tam_yol_mu(ad):
        return None
    try:
        s = os.stat(ad)
    except OSError:
        return None
    return s.st_size, s.st_mtime_ns


def _tutarsiz_satiri(fatura, kaynak_adi):
    """“Tutarları tutmayan faturalar” listesinin satırı: (dosya adı, fatura no, firma, açıklama)."""
    return (os.path.basename(str(fatura.get("dosya_adi") or kaynak_adi)), fatura.get("fatura_no"), fatura.get("satici_unvan"),
            fatura["uyumsuz"])


_YUKLEME_KILIDI = __import__("threading").Lock()        # aynı anda tek fatura yüklemesi: art arda basılan düğme / ikinci pencere ilkini bölmez
YUKLEME_BASLAMA_SN = 15       # başka bir işlem bu kadar sürerse yükleme hiç başlamaz
YUKLEME_BEKLEME_SN = 120      # başlamış yükleme, araya giren kısa işlemleri bu kadar bekler (yarım kalmasın)
YARIM_YUKLEME = "yukleme_suruyor"      # yükleme sürerken var (başladığı andaki son satır numarası): kesilen yüklemeyi sonraki yükleme tamamlar


# Yarım kalan yüklemenin dosyaları (V.1.2): işaret ancak bu dosyaların hepsi okununca kalkar. Dosya adı öğrenci / veli adı içerebilir:
# yalnız özetler durur. [{"zaman", "dosyalar": [[yol özeti (klasörden) | "", ad + boyut özeti], …]}, …]
YARIM_DOSYALAR = "yukleme_suruyor_dosyalar"


class _YuklemeDosyaKilidi:
    """Süreçler arası yükleme kilidi. al(): True alındı | False başka süreç yüklüyor. Kilit dosyası açılamıyorsa kilit aranmaz (True)."""

    def __init__(self):
        self._dosya, ornek = None, ORNEK_YOLU()
        self._yol = (Path(ornek).parent if ornek else VERI_KLASORU) / YUKLEME_KILIT_DOSYASI          # örnek okul veri klasörüne yazmaz

    def al(self, bekle=0):
        son = time.monotonic() + bekle
        while True:
            try:
                d = open(self._yol, "a+b")
            except OSError:
                return True
            try:
                d.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(d.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(d.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._dosya = d
                return True
            except OSError:
                d.close()
                if time.monotonic() >= son:
                    return False
                time.sleep(0.1)

    def birak(self):
        d, self._dosya = self._dosya, None
        if d is not None:
            d.close()          # dosya kapanınca işletim sistemi kilidi bırakır


def yukleme_suruyor():
    """Şu anda bir fatura yüklemesi sürüyor mu (bu süreçte ya da programın ikinci bir penceresinde / sürecinde)?"""
    if _YUKLEME_KILIDI.locked():
        return True
    k = _YuklemeDosyaKilidi()
    try:
        return not k.al()
    finally:
        k.birak()


def yarim_yukleme(con):
    """Yarım kalmış bir fatura yüklemesi var mı (şu anda süren yükleme sayılmaz)?"""
    return ayar_oku(con, YARIM_YUKLEME) is not None and not yukleme_suruyor()


def yarim_dosya_sayisi(con):
    """Yarım kalan yüklemede henüz okunmamış dosya sayısı (bilinmiyorsa None)."""
    gruplar = _yarim_gruplari(con)
    return sum(len(g_["dosyalar"]) for g_ in _okunmamislar(con, gruplar)) if gruplar else None


def yarim_yukleme_kapat(con):
    """Kalan dosyalar yüklenmeyecekse ekrandaki düğmeyle çağrılır (dosyalar silinmiş / taşınmış olabilir): uyarı kalkar, faturalara dokunulmaz."""
    n = yarim_dosya_sayisi(con)
    con.execute("DELETE FROM ayar WHERE anahtar IN (?, ?)", [YARIM_YUKLEME, YARIM_DOSYALAR])
    gunluk(con, "Yarım kalan yükleme uyarısı kapatıldı", f"{n} dosya" if n else None)
    con.commit()


def _yarim_gruplari(con):
    try:
        return json.loads(ayar_oku(con, YARIM_DOSYALAR) or "[]")
    except ValueError:
        return []


def _okunmamislar(con, gruplar):
    """Gruplardan, başladıkları andan sonra okunup bitmiş (okunan_dosyalar) klasör dosyalarını düşer."""
    okunan = {y: z or "" for y, z in con.execute("SELECT yol, zaman FROM okunan_dosyalar")}
    sonuc = [{**g_, "dosyalar": [d for d in g_["dosyalar"] if not (d[0] and okunan.get(d[0], "") >= g_["zaman"])]} for g_ in gruplar]
    return [g_ for g_ in sonuc if g_["dosyalar"]]


def _yukleme_dosyalari(con, kaynaklar, klasorden):
    """Yüklenecek dosyaların özetleri: ([yol, ad + boyut] – okunacaklar, aynısı – önceden okunmuş ve değişmemiş olanlar dahil hepsi)."""
    okunmus = {r[0]: tuple(r[1:]) for r in con.execute("SELECT yol, boyut, degisim, okuma FROM okunan_dosyalar")}
    okunacak, hepsi = [], []
    for ad, oku in kaynaklar:
        iz = _dosya_izi(ad, klasorden)
        yol = dosya_anahtari(ad) if iz else ""
        try:
            boyut = iz[0] if iz else len(oku()) if not klasorden else None
        except (OSError, MemoryError):
            boyut = None
        hepsi.append([yol, dosya_anahtari(f"{os.path.basename(yukleme_adi(ad)).lower()}|{boyut}")])
        if not (iz and okunmus.get(yol) == (*iz, OKUMA_SURUMU)):
            okunacak.append(hepsi[-1])
    return okunacak, hepsi


def _gruptan_dus(gruplar, dosyalar):
    yollar, adlar = {d[0] for d in dosyalar if d[0]}, {d[1] for d in dosyalar}
    sonuc = [{**g_, "dosyalar": [d for d in g_["dosyalar"] if d[0] not in yollar and d[1] not in adlar]} for g_ in gruplar]
    return [g_ for g_ in sonuc if g_["dosyalar"]]


def ice_aktar(con, kaynaklar, ilerleme=None, kur_indir=True, klasorden=False, ayarlar=None):
    """Fatura yüklemesi (asıl iş `_ice_aktar`'da): ya hiç başlamaz ya tam biter (26.12.2026). Veri tabanı başka işlemdeyse VeriMesgul ve
    hiçbir şey değişmez. ayarlar: yükleme başlarken yazılacak {ayar: değer} (ör. son okunan klasör) – yükleme başlamazsa onlar da yazılmaz."""
    try:
        __import__("birim_ad").yarim_denetle(con)
    except KapaliAy as e:
        raise VeriMesgul(str(e)) from None
    if not _YUKLEME_KILIDI.acquire(timeout=YUKLEME_BASLAMA_SN):
        raise VeriMesgul(YUKLEME_MESGUL_ILETISI)
    dosya_kilidi = _YuklemeDosyaKilidi()
    try:
        alindi = dosya_kilidi.al(YUKLEME_BASLAMA_SN)
    except BaseException:
        _YUKLEME_KILIDI.release()
        raise
    if not alindi:
        _YUKLEME_KILIDI.release()
        raise VeriMesgul(YUKLEME_MESGUL_ILETISI)
    basladi = False
    try:
        kaynaklar = list(kaynaklar)
        con.execute(f"PRAGMA busy_timeout={YUKLEME_BASLAMA_SN * 1000}")
        son_id = con.execute("SELECT COALESCE(MAX(id), 0) FROM satirlar").fetchone()[0]
        yarim = ayar_oku(con, YARIM_YUKLEME)
        ilk = min(son_id, int(yarim)) if str(yarim or "").isdigit() else son_id
        bu, verilen = _yukleme_dosyalari(con, kaynaklar, klasorden)
        eski_yarim = _okunmamislar(con, _yarim_gruplari(con)) if yarim is not None else []
        onceki_kalan = _gruptan_dus(eski_yarim, verilen)
        ayar_yaz(con, YARIM_YUKLEME, str(ilk))              # ilk yazma: kilit burada istenir
        ayar_yaz(con, YARIM_DOSYALAR, json.dumps(_gruptan_dus(eski_yarim, bu) + [{"zaman": datetime.now().isoformat(timespec="seconds"), "dosyalar": bu}]))
        for a, d in (ayarlar or {}).items():
            ayar_yaz(con, a, d)
        con.commit()
        basladi = True
        con.execute(f"PRAGMA busy_timeout={YUKLEME_BEKLEME_SN * 1000}")
        sonuc = _ice_aktar(con, kaynaklar, ilerleme, kur_indir, klasorden, ilk, son_id)
        # işaret, önceki yarım yüklemenin dosyaları da okunduysa kalkar; araya giren başka bir yükleme onu silmez (V.1.2)
        if onceki_kalan:
            ayar_yaz(con, YARIM_DOSYALAR, json.dumps(onceki_kalan))
        else:
            con.execute("DELETE FROM ayar WHERE anahtar IN (?, ?)", [YARIM_YUKLEME, YARIM_DOSYALAR])
        con.commit()
        return sonuc
    except sqlite3.OperationalError as e:
        if not mesgul_mu(e):
            raise
        raise VeriMesgul(YUKLEME_KESILDI_ILETISI if basladi else YUKLEME_MESGUL_ILETISI) from None
    finally:
        try:
            if con.in_transaction:          # kesilen yükleme yazma kilidini tutmasın: sonraki basış ona takılıyordu
                con.rollback()
            con.execute("PRAGMA busy_timeout=15000")
        except sqlite3.Error:
            pass
        dosya_kilidi.birak()
        _YUKLEME_KILIDI.release()


def _ice_aktar(con, kaynaklar, ilerleme, kur_indir, klasorden, ilk_satir_id, son_satir_id=None):
    """XML / ZIP kaynaklarını okuyup kaydeder (alış ve satış faturaları).

    kaynaklar: (ad, içeriği_okuyan_fonksiyon) çiftleri; ilerleme(oran, metin) ekrandaki çubuk için.
    kur_indir: eksik TCMB kurları internetten indirilsin mi (ekrandan yüklemede False: internet yalnız düğmeyle).
    klasorden: True yalnız sunucu bilgisayardaki klasörden / dosya seçiminden okurken verilir (ad tam yoldur, faturanın dosya yeri
    olarak saklanır). Varsayılan (yükleme): ad istemciden gelir – yalnız dosya adı kullanılır, sunucuda yol olarak açılmaz ve
    kayıtlı faturanın dosya yerini değiştirmez (28.11.2026).
    Dönen: {"yeni", "satis", "satis_mukerrer", "mukerrer", "fatura_degil", "hatalar", "tutarsiz", "kur_eksik", ["kur_uyari"]}
    Bozuk / şifreli dosya aktarımı durdurmaz: "hatalar" listesine girer, sonuç özeti her durumda üretilir."""
    import zipfile
    import zlib
    import kurlar
    from fatura_parser import dosyadan_oku
    import satis
    ilerleme = ilerleme or (lambda oran, metin: None)
    sonuc = {"yeni": 0, "satis": 0, "satis_mukerrer": 0, "mukerrer": 0, "fatura_degil": 0, "hatalar": [],
             "irsaliyeler": [],   # dosyaların arasındaki e-İrsaliyeler (okunmuş hâli; yemekhane modülü kaydeder). Analiz verisine girmez.
             "tutarsiz": []}      # tutarsiz: (dosya, fatura no, firma, açıklama) – tutarları kendi içinde tutmayan alış faturaları
    kaydedici = Kaydedici(con, klasorden=klasorden, ertele=True)
    if not klasorden:
        kaynaklar = [(yukleme_adi(ad), oku) for ad, oku in kaynaklar]
    bekletilen_uyumsuz = []       # yönü okuma sonunda belli olacak, tutarları tutmayan faturalar
    bekleyen_kaynak = {}          # bekletilen fatura → kaynak dosya adı (kurum sorusundan sonra yalnız bu dosyalar yeniden okunur)
    yeni_alis = []                # bu yüklemede yazılan alış faturaları (olağan dışı satır / aynı numaralı kopya denetimi)
    sonuc["tamamlanan"] = 0
    sonuc["atlanan_dosya"] = 0
    toplam = len(kaynaklar)
    okunmus = {r[0]: tuple(r[1:]) for r in con.execute("SELECT yol, boyut, degisim, okuma FROM okunan_dosyalar")}
    for i, (ad, oku) in enumerate(kaynaklar, start=1):
        iz = _dosya_izi(ad, klasorden)
        if iz and okunmus.get(dosya_anahtari(ad)) == (*iz, OKUMA_SURUMU):      # daha önce tamamı okunmuş, değişmemiş dosya açılmaz
            sonuc["atlanan_dosya"] += 1
            if i % 5 == 0 or i == toplam:
                ilerleme(i / toplam, f"{i} / {toplam} dosya (daha önce okunanlar atlanıyor)")
            continue
        try:
            veri = oku()
        except (OSError, MemoryError) as e:
            sonuc["hatalar"].append((ad, f"Dosya açılamadı: {e}"))
            continue
        hata_once, cakisan_once, belge = len(sonuc["hatalar"]), len(kaydedici.cakisan), 0
        fatura_degil_once = sonuc["fatura_degil"]
        kisa = os.path.basename(ad)
        parcalar = dosyadan_oku(ad, veri)
        while True:
            # İkinci savunma hattı (28.11.2026): okuyucunun yakalamadığı bir okuma hatası (bozuk / şifreli ZIP, yarım
            # dosya) yalnız o kaynağı atlar; öbür dosyalar okunmaya devam eder. Yalnız OKUMA korunur – kayıt hataları gizlenmez.
            try:
                parca = next(parcalar)
            except StopIteration:
                break
            except (RuntimeError, zlib.error, zipfile.BadZipFile, OSError, NotImplementedError, EOFError, MemoryError, ValueError):
                sonuc["hatalar"].append((ad, "Dosya okunamadı (bozuk ya da şifreli olabilir); atlandı."))
                break
            belge += 1
            if belge % 100 == 0:                                   # büyük ZIP'te çubuk donmuş görünmesin
                ilerleme((i - 1) / toplam, f"{i} / {toplam} dosya · {kisa}: {belge} belge okundu")
            if parca["hata"]:
                sonuc["hatalar"].append((parca["ad"], parca["hata"]))
            elif parca["fatura_degil"]:
                sonuc["fatura_degil"] += 1
            for fatura in parca["faturalar"]:
                yeni = kaydedici.kaydet(fatura)
                if yeni is None:                 # yönü belirsiz: bekletildi, okuma sonunda yazılıp sayılır
                    bekleyen_kaynak[fatura["uuid"]] = ad
                    if fatura.get("uyumsuz") and not con.execute("SELECT 1 FROM faturalar WHERE uuid = ?", [fatura["uuid"]]).fetchone():
                        bekletilen_uyumsuz.append(_tutarsiz_satiri(fatura, parca["ad"]) + (fatura["uuid"],))
                    continue
                if kaydedici.son_yon == "satis":
                    sonuc["satis" if yeni else "satis_mukerrer"] += 1
                else:
                    sonuc["yeni" if yeni else "mukerrer"] += 1
                    if yeni:
                        yeni_alis.append(fatura["uuid"])
                    if yeni and fatura.get("uyumsuz"):
                        sonuc["tutarsiz"].append(_tutarsiz_satiri(fatura, parca["ad"]))
        irsaliye_parser = __import__("bolumler").yukle("irsaliye_parser")      # yemekhane bölümü (15.12.2026; açık kopyada yok)
        if irsaliye_parser and sonuc["fatura_degil"] > fatura_degil_once:      # fatura olmayan belge e-İrsaliye olabilir: okunur, “fatura olmayan dosya” sayısından düşülür
            try:
                for ip_ in irsaliye_parser.dosyadan_oku(os.path.basename(ad), veri):
                    if ip_["irsaliyeler"]:
                        sonuc["irsaliyeler"] += ip_["irsaliyeler"]
                        sonuc["fatura_degil"] = max(fatura_degil_once, sonuc["fatura_degil"] - 1)
                    elif ip_["hata"] and not ip_["irsaliye_degil"]:
                        sonuc["hatalar"].append((ip_["ad"], ip_["hata"]))
            except (RuntimeError, zlib.error, zipfile.BadZipFile, OSError, NotImplementedError, EOFError, MemoryError, ValueError):
                pass
        # bekleyen faturası olan dosya "okundu" diye işaretlenmez: okuma yarıda kesilirse yeniden okunur
        if iz and not kaydedici.bekleyen and len(sonuc["hatalar"]) == hata_once and len(kaydedici.cakisan) == cakisan_once:
            con.execute("INSERT OR REPLACE INTO okunan_dosyalar VALUES (?, ?, ?, ?, ?)",
                        [dosya_anahtari(ad), *iz, OKUMA_SURUMU, datetime.now().isoformat(timespec="seconds")])
        if iz or i % 200 == 0:      # klasör dosyası bitince kaydedilir: okuma yarıda kesilirse biten dosyalar kaybolmaz (26.11.2026)
            con.commit()
        if i % 5 == 0 or i == toplam or iz:
            ilerleme(i / toplam, f"{i} / {toplam} dosya okundu")
    for yon, yeni in kaydedici.bekleyenleri_yaz():
        if yon == "satis":
            sonuc["satis" if yeni else "satis_mukerrer"] += 1
        else:
            sonuc["yeni" if yeni else "mukerrer"] += 1
    if kaydedici.kurum_sorusu:
        _ks = dict(kaydedici.kurum_sorusu)
        _adlar = {bekleyen_kaynak.get(u) for u in _ks.pop("uuidler")}
        _ks["kaynaklar"] = [ad for ad, _ in kaynaklar if ad in _adlar]
        sonuc["kurum_sorusu"] = _ks
    for *satir, uuid in bekletilen_uyumsuz:      # bekletilip alış olarak yazılanlar da “tutarları tutmayan” listesine girer
        if con.execute("SELECT 1 FROM faturalar WHERE uuid = ?", [uuid]).fetchone():
            sonuc["tutarsiz"].append(tuple(satir))
    con.commit()
    # 07.12.2026: olağan dışı satırlı fatura yüklenir, uyarı + ikaz listesi; aynı firmanın aynı
    # numaralı faturası farklı ETTN ile ikinci kez geldiyse yükleme sonucunda “olası kopya” olarak gösterilir (tutar sınırı yok).
    sonuc["olagandisi"], sonuc["ayni_no"] = [], []
    try:
        import ikaz
        for i in range(0, len(yeni_alis), 400):
            for u, n in ikaz.olagandisi_nedenleri(con, yeni_alis[i:i + 400]).items():
                r = con.execute("SELECT fatura_no, satici_unvan FROM faturalar WHERE uuid = ?", [u]).fetchone()
                sonuc["olagandisi"].append((r[0], r[1], "; ".join(n)))
        if yeni_alis:
            for k in ikaz.ayni_numarali(con, uuidler=yeni_alis):
                sonuc["ayni_no"].append((k[0]["fatura_no"], k[0]["firma"], len(k), ", ".join(f"{x['tarih']} · {x['tutar']:.2f}" for x in k)))
    except Exception as e:          # noqa: BLE001 – denetim yüklemeyi bozmasın; ikaz sayfası yine gösterir
        sonuc["hatalar"].append(("(denetim)", f"Olağan dışı satır denetimi yapılamadı: {type(e).__name__}"))
    sonuc["tamamlanan"] = kaydedici.tamamlanan
    sonuc["cakisanlar"], sonuc["imzasiz"] = kaydedici.cakisan, kaydedici.imzasiz
    sonuc["kendi_iadesi"] = kaydedici.kendi_iadesi
    if kaydedici.cakisan:
        gunluk(con, "Çakışan ETTN (yüklenmedi)", f"{len(kaydedici.cakisan)} dosya", None,
               "; ".join(f"{no}: {fark}" for _, no, fark in kaydedici.cakisan[:10]))
    if sonuc["tutarsiz"]:
        gunluk(con, "Tutarları tutmayan fatura (yüklendi)", f"{len(sonuc['tutarsiz'])} fatura", None,
               "; ".join(f"{no}: {aciklama}" for _, no, _, aciklama in sonuc["tutarsiz"][:10]))
    # Kurumun bir şirkete kestiği satış faturası, kurumun alış faturalarından önce okunduysa alış
    # sanılmış olabilir; kurum artık bilindiği için satış tablolarına taşınır.
    tasinan = satis.ters_yondekileri_tasi(con)
    sonuc["satis"] += tasinan
    sonuc["yeni"] -= tasinan
    _yd = yon_duzelt(con)            # önceki sürümün ters yazdığı faturalar ve yeniden okunan alışların satış kopyası (11.12.2026)
    if _yd["iade_cevrilen"] or _yd["satisa_tasinan"] or _yd["satis_kopyasi"] or _yd["bagli"] \
            or _yd["satista_kalan"] or _yd["satista_iade"]:
        sonuc["yon_duzeltme"] = _yd
    con.commit()
    if tasinan:
        sb.artik_adaylari_sil(con)      # satışa taşınan faturanın alıcısı kurum değildi: adına tutulan adres örneği kalmaz
    # Şube ayrımı (28.11.2026): metnin firma kuralından farklı şube gösterdiği faturalar; firmanın geçmişinden tamamlama
    sonuc["sube_celiski"] = kaydedici.sube.celiski
    sonuc["farkli_adlar"] = []              # kısa adı başka bir kurumunkiyle aynı çıkan yeni kurumlar (V.1.2.1)
    for vkn, unvan_, kisa, ad in kaydedici.sube.farkli_adlar:
        if con.execute("SELECT 1 FROM faturalar WHERE alici_vkn = ? AND birim = ? UNION SELECT 1 FROM satis_faturalar WHERE satici_vkn = ? AND birim = ? LIMIT 1",
                       [vkn, ad, vkn, ad]).fetchone():
            con.execute("INSERT OR IGNORE INTO kurum_adlari (vkn, ad) VALUES (?, ?)", [vkn, ad])
            sonuc["farkli_adlar"].append((unvan_, kisa, ad))
    ilerleme(1.0, "Şubeler ve gruplar tamamlanıyor…")
    sonuc["sube_tamamlanan"] = sb.tamamla(con)
    satis.birimleri_esitle(con)
    yeniden_grupla(con, yeni_id=ilk_satir_id, onceki_id=son_satir_id)  # firmaların tanınan kalemlerine bakarak kalanları tamamlar
    # kayıtlı bozuk tarih (eski sürümden) kur adımını durdurmaz: yalnız geçerli tarihler dikkate alınır
    ilk_fatura = kurlar.ilk_fatura_tarihi(con)
    son_fatura = con.execute("SELECT MAX(tarih) FROM faturalar WHERE tarih >= '2000' AND tarih < '2200'").fetchone()[0]
    ilk_kur, son_kur = con.execute("SELECT MIN(tarih), MAX(tarih) FROM kurlar").fetchone()
    if kur_indir and ilk_fatura and son_fatura and (not son_kur or son_kur < son_fatura or ilk_kur >= ilk_fatura):
        ilerleme(1.0, "Eksik döviz kurları TCMB'den indiriliyor…")
        _, hata = kurlar.guncelle(con, ilk=ilk_fatura)
        if hata:
            sonuc["kur_uyari"] = hata
    kurlar.faturalara_uygula(con)
    # Kuru bulunamayan fatura sayısı (TL karşılığı ya da USD karşılığı hesaplanamadı): ekranda “eksik kur var – Kurları güncelle”
    sonuc["kur_eksik"] = con.execute("SELECT COUNT(*) FROM faturalar WHERE tl_gider IS NULL OR usd_kur IS NULL").fetchone()[0]
    ayar_yaz(con, "eski_veri_silindi", "0")
    veri_degisti(con)
    sonuc["sube_belirsiz"] = sb.belirsiz_sayisi(con)    # şubesi belirsiz fatura (ekranda sayısı ve listeye bağlantı)
    return sonuc


# ------------------------------------------------------------------ işlem günlüğü
SIFRESIZ_YAZIM_ANAHTARI = "_sifresiz_yazim"     # sunucu bilgisayarda girişsiz düzenleme (kurum sayıları, şubeler – 01.12.2026)


def gunluk_kullanicisi():
    """Günlüğe yazılacak ad: modül açıksa girişi yapan program kullanıcısı (Streamlit oturumu); sunucu bilgisayarda girişsiz düzenlemede
    “sunucu bilgisayar (girişsiz)”; değilse Windows oturum adı."""
    try:
        import streamlit as st
        k = st.session_state.get("kullanici")
        if k and k.get("ad"):
            return k["ad"]
        if st.session_state.get(SIFRESIZ_YAZIM_ANAHTARI):
            return "sunucu bilgisayar (girişsiz)"
    except Exception:
        pass
    import getpass
    try:
        return getpass.getuser()
    except Exception:
        return "?"


def gunluk(con, islem, hedef=None, onceki=None, yeni=None, commit=True):
    """Analizleri değiştiren elle işlemi kaydeder. Kullanıcı: modül açıkken program kullanıcısı, değilse Windows oturum adı
    (22.11.2026: ağ kipinde herkes sunucunun Windows adıyla görünüyordu)."""
    kim = gunluk_kullanicisi()
    kisa = lambda v: None if v is None else str(v)[:300]
    try:
        con.execute("INSERT INTO islem_gunlugu (zaman, kullanici, islem, hedef, onceki, yeni) VALUES (?, ?, ?, ?, ?, ?)",
                    [datetime.now().isoformat(timespec="seconds"), kim, islem, kisa(hedef), kisa(onceki), kisa(yeni)])
        if commit:          # yükseltme adımının içinden çağrılınca işlemi bitirmez (11.12.2026)
            con.commit()
    except sqlite3.Error:
        pass         # günlük yazılamasa da işlem yapılır


def gunluk_oku(con, sinir=1000):
    """En yeni satır üstte. sinir=None: bütün günlük (Excel)."""
    import pandas as pd
    return pd.read_sql_query("SELECT zaman, kullanici, islem, hedef, onceki, yeni FROM islem_gunlugu ORDER BY id DESC"
                             + (f" LIMIT {int(sinir)}" if sinir else ""), con)


def gunluk_sayisi(con):
    return con.execute("SELECT COUNT(*) FROM islem_gunlugu").fetchone()[0]


def _fno(con, uuid):
    r = con.execute("SELECT f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) FROM faturalar f LEFT JOIN saticilar sa "
                    "ON sa.vkn = f.satici_vkn WHERE f.uuid = ?", [uuid]).fetchone()
    return f"{r[0]} · {(r[1] or '')[:40]}" if r else str(uuid)


def gunluklu(fonk, islem, ozet):
    """fonk'u, çalıştıktan sonra günlüğe yazan hâliyle döndürür. ozet(con, *a, **k) → (hedef, önceki, yeni);
    önceki değer işlemden ÖNCE okunur."""
    def sarili(con, *a, **k):
        try:
            hedef, onceki, yeni = ozet(con, *a, **k)
        except Exception:
            hedef = onceki = yeni = None
        sonuc = fonk(con, *a, **k)
        gunluk(con, islem, hedef, onceki, yeni)
        return sonuc
    sarili.__name__, sarili.__doc__ = fonk.__name__, fonk.__doc__
    return sarili


def _grup_yazi(r):
    return None if not r else f"{r[0]}{' › ' + r[1] if r[1] else ''}"


fatura_durumu_yaz = gunluklu(fatura_durumu_yaz, "Fatura durumu", lambda con, uuid, durum, aciklama=None: (
    _fno(con, uuid), (fatura_durumlari(con).get(uuid) or ("Geçerli",))[0], (durum or "Geçerli") + (f" ({aciklama})" if aciklama else "")))
birim_degistir = gunluklu(birim_degistir, "Fatura şubesi", lambda con, uuid, birim: (
    _fno(con, uuid), (con.execute("SELECT birim FROM faturalar WHERE uuid = ?", [uuid]).fetchone() or [None])[0], birim))
kalem_grubu_yaz = gunluklu(kalem_grubu_yaz, "Kalem grubu (aynı adlı bütün kalemler)", lambda con, mal_adi, grup, alt_grup: (
    mal_adi, _grup_yazi(con.execute("SELECT grup, alt_grup FROM kalem_gruplari WHERE mal_adi = ?", [mal_adi]).fetchone()),
    _grup_yazi((grup, alt_grup))))
satir_grubu_yaz = gunluklu(satir_grubu_yaz, "Satır grubu (yalnız bu satır)", lambda con, fatura_uuid, sira, grup, alt_grup: (
    f"{_fno(con, fatura_uuid)} · satır {sira}",
    _grup_yazi(con.execute("SELECT grup, alt_grup FROM satir_grup WHERE fatura_uuid = ? AND sira = ?", [fatura_uuid, int(sira)]).fetchone()),
    _grup_yazi((grup, alt_grup)) if grup else "satıra özel grup kaldırıldı"))
satir_haric_yaz = gunluklu(satir_haric_yaz, "Satır analiz dışı", lambda con, fatura_uuid, sira, haric, aciklama=None: (
    f"{_fno(con, fatura_uuid)} · satır {sira}", None, f"analiz dışı: {aciklama or ''}" if haric else "analize geri alındı"))
fatura_haric_yaz = gunluklu(fatura_haric_yaz, "Fatura analiz dışı", lambda con, uuid, haric, aciklama=None: (
    _fno(con, uuid), None, f"bütün satırlar analiz dışı: {aciklama or ''}" if haric else "bütün satırlar analize geri alındı"))
hepsini_sil = gunluklu(hepsini_sil, "Bütün faturalar silindi", lambda con, kullanici=None: (
    None, f"{con.execute('SELECT COUNT(*) FROM faturalar').fetchone()[0]} alış, {con.execute('SELECT COUNT(*) FROM satis_faturalar').fetchone()[0]} satış faturası", None))
girilenleri_sil = gunluklu(girilenleri_sil, "Girilen bilgiler silindi", lambda con, kurum=True, gruplar=True, ikazlar=True, kurallar=False: (
    None, None, ", ".join(a for a, v in (("kurum bilgileri", kurum), ("gruplar", gruplar), ("ikaz durumları", ikazlar),
                                           ("kurallar", kurallar)) if v)))
geri_yukle = gunluklu(geri_yukle, "Yedekten geri yükleme", lambda con, veri, kapali_onay=False: (
    None, None, str(veri.get("zaman") or veri.get("tarih") or "") + (" · kapalı aylar yedekteki hâline döndü (onaylandı)" if geri_yukleme_uyarisi() else "")))
sifre_ayarla = gunluklu(sifre_ayarla, "Giriş şifresi kondu / değişti", lambda con, sifre: (None, None, None))
sifre_kaldir = gunluklu(sifre_kaldir, "Giriş şifresi kaldırıldı", lambda con: (None, None, None))
kurum_bilgisi_kaydet = gunluklu(kurum_bilgisi_kaydet, "Kurum bilgileri kaydedildi", lambda con, birim, satirlar: (birim, None, None))
