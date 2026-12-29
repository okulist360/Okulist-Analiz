"""Okulist modül anahtarı (kararlar 13–14.12.2026; plan: onay 14.12.2026).

Program tek kalır; bölümler kuruluma bağlı, Ed25519 imzalı modül anahtarının DÜZEYİNE göre açılır:
  0 Okulist Analiz (anahtarsız; gider analizi, bütçe), 1 Okulist Kayıt (kayıt + sözleşme + tahsilat),
  2 Okulist Kampüs (+ eğitim, ürün stok ve satış, yemekhane), 3 Okulist Tam (+ muhasebe).
Anahtar programın dışında üretilir, güncelleme imza anahtarından ayrıdır. Program
yalnız açık anahtarı taşır ve anahtarı çevrimdışı doğrular.

Kurulum numarası YALNIZ bilgisayar kimliğinden (Windows MachineGuid) türetilir (karar 14.12.2026): klasör aynı bilgisayarda
taşınınca anahtar bozulmaz; başka bilgisayara kopyalanan kurulumda anahtar geçmez (veri görülür, değiştirilemez); sunucu değişince yeni
anahtar gerekir.

Süre (1–5 tam yıl, araçta seçilir): bitişe 30 gün kala ana sayfada uyarı; bitişten sonra 15 günlük EK SÜRE (tam kullanım, her açılışta
kırmızı uyarı – okul yılının ortasında tahsilat bir günde durmasın); sonra salt okunur. KVKK işlemleri ve dışa alma her zaman açık.
Bilinen sınır: kod açık Python olduğundan kodu değiştiren biri denetimi atlatabilir.

Deneme anahtarı (karar 21.12.2026, V.1.1.2): yükte isteğe bağlı "tur": "deneme" (yoksa satış – önceki anahtarlar aynen geçerli).
Düzen aynıdır (kuruluma bağlı, imzalı, aynı süreler); bitiş belirli bir gün olabilir (tam yıl şart değil). Program “Deneme sürümü” gösterir,
iletiler “deneme anahtarının …” der. Anahtar isteği metni (anahtar_istegi_metni) yalnız kurum adı, kurulum numarası, sürüm, paket ve tarihi
taşır; program kendisi göndermez, ağa çıkmaz.
"""
import base64
import datetime as dt
import hashlib
import json

import bolumler
import imza

URUN = "okulist"
ACIK_ANAHTARLAR = ["d5c5ac952792d218db3d2b8f512e95824ead0e96f9aacc9059d60535b94835e8"]
ONEK = "OKL1"
ANAHTAR_AYARI = "modul_anahtari"
UYARI_GUN = 30
EK_SURE_GUN = 15
EN_COK_YIL = 5
URUN_ADLARI = {0: "Okulist Analiz", 1: "Okulist Kayıt", 2: "Okulist Kampüs", 3: "Okulist Tam"}
DUZEY_ACIKLAMASI = {0: "Harcama analizi ve bütçe takibi", 1: "Kayıt, sözleşme ve tahsilat",
                    2: "Kayıt, sözleşme, tahsilat; eğitim, ürün stok ve satış, yemekhane",
                    3: "Bütün modüller (muhasebe dahil)"}
# Paket içerikleri – TEK KAYNAK (karar 15.12.2026 onayladı; 20.12.2026): Ayarlar › Okulist modülleri listesi ve açık kopya README'si
# buradan okur. Basamaklı: her paket bir alttakini içerir.
PAKET_ICERIKLERI = {0: "harcama analizi ve bütçe takibi (e-fatura / e-Arşiv okuma, gider grupları, bütçe – gerçekleşen) ve Kayıt Ücreti Planlama.",
                    1: "öğrenci kaydı, sözleşme, ödeme planı ve tahsilat.",
                    2: "ders programı ve öğretmen takibi, ürün stok ve satış, yemekhane.",
                    3: "muhasebe (kasa ve banka, cari hesaplar, çek / senet, gider belgeleri, mizan ve defterler, ay kapanışı)."}
PAKET_TABANI = {1: "Okulist Analiz", 2: "Kayıt paketi", 3: "Kampüs paketi"}
TURLER = ("satis", "deneme")            # yükteki isteğe bağlı "tur"; yoksa satış
DENEME_SONU = " Kullanmaya devam etmek için anahtar isteyin (Ayarlar › Okulist modülleri › Anahtar iste)."     # V.1.1.4
# Anahtar isteğinin alıcısı: programla gelen lisans metnindeki iletişim adresi (sablon\lisans_analiz.txt; test aynı adresi denetler)
ISTEK_ADRESI = "okulist360@gmail.com"
GONDERMEZ = "Program bu bilgiyi kendisi göndermez; metni siz iletirsiniz."


def paket_satirlari():
    """[(düzey, ürün adı, içerik metni)] – içerik basamaklı."""
    return [(d, URUN_ADLARI[d], (f"{PAKET_TABANI[d]} + " if d in PAKET_TABANI else "") + PAKET_ICERIKLERI[d]) for d in range(4)]


KURULUM_NO_YOK = ("Bu bilgisayarın kimliği okunamadı (Windows kayıt defterindeki MachineGuid). Modül anahtarı bu bilgisayara "
                  "bağlanamıyor; programı kuran kişiye ya da bize bildirin.")
# Şube raporu iletisi önce rapordan söz eder (not 15.12.2026)
KURULUM_NO_YOK_RAPOR = ("Şube raporu üretilemedi: bu bilgisayarın kurulum numarası okunamıyor (Windows kayıt defterindeki MachineGuid). "
                        "Programı kuran kişiye ya da bize bildirin.")


class AnahtarHatasi(ValueError):
    pass


# ---------------------------------------------------------------- kurulum numarası
def _makine_kimligi():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0]).strip() or None
    except (ImportError, OSError):
        return None


def kurulum_no():
    """Bu bilgisayarın kurulum numarası (16 harf / rakam, 4'lü gruplar). Okunamazsa None."""
    m = _makine_kimligi()
    if not m:
        return None
    oz = base64.b32encode(hashlib.sha256(("okulist-kurulum|" + m.lower()).encode("utf-8")).digest()).decode("ascii")[:16]
    return "-".join(oz[i:i + 4] for i in range(0, 16, 4))


def kurulum_no_duzelt(metin):
    """Kullanıcının yazdığı kurulum numarasını biçimler (boşluk, tire, küçük harf hoş görülür). Geçersizse None."""
    t = "".join(ch for ch in str(metin or "").upper() if ch.isalnum())
    if len(t) != 16 or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for ch in t):
        return None
    return "-".join(t[i:i + 4] for i in range(0, 16, 4))


# ---------------------------------------------------------------- anahtar metni
def _b32(b):
    return base64.b32encode(b).decode("ascii").rstrip("=")


def _b32_ac(s):
    return base64.b32decode(s + "=" * (-len(s) % 8))


def _kanonik(yuk):
    return json.dumps(yuk, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def anahtar_yaz(yuk, gizli):
    """Araç kullanır: yükü imzalar, tek satırlık anahtar metni döndürür."""
    b = _kanonik(yuk)
    return f"{ONEK}.{_b32(b)}.{_b32(imza.imzala(gizli, b))}"


def coz(metin, anahtarlar=None):
    """Anahtar metnini açar ve imzasını doğrular. Dönen: yük sözlüğü (urun, duzey, kurum, kurulum, baslangic, bitis, no).
    Kurulum ve süre burada denetlenmez (durum() denetler)."""
    t = "".join(str(metin or "").split())
    parca = t.split(".")
    if len(parca) != 3 or parca[0].upper() != ONEK:
        raise AnahtarHatasi("Bu bir Okulist modül anahtarı değil: anahtarın tamamını (OKL1. ile başlayan) kopyalayın.")
    try:
        b, s = _b32_ac(parca[1].upper()), _b32_ac(parca[2].upper())
    except (ValueError, base64.binascii.Error):
        raise AnahtarHatasi("Anahtar eksik ya da bozuk kopyalanmış.") from None
    if not any(imza.dogrula(bytes.fromhex(a), b, s) for a in (anahtarlar or ACIK_ANAHTARLAR)):
        raise AnahtarHatasi("Anahtarın imzası tutmuyor: anahtar bozuk kopyalanmış ya da değiştirilmiş.")
    try:
        yuk = json.loads(b.decode("utf-8"))
        assert yuk.get("urun") == URUN and yuk.get("duzey") in (1, 2, 3) and kurulum_no_duzelt(yuk.get("kurulum")) == yuk["kurulum"]
        bas, bit = dt.date.fromisoformat(yuk["baslangic"]), dt.date.fromisoformat(yuk["bitis"])
        assert bas <= bit and isinstance(yuk.get("no"), int) and str(yuk.get("kurum") or "").strip()
        # (14.12.2026): süre en çok EN_COK_YIL yıl – araçtaki sınır programda da (imzalı ama daha uzun anahtar geçersiz)
        try:
            _sinir = bas.replace(year=bas.year + EN_COK_YIL)
        except ValueError:                                   # 29 Şubat başlangıç
            _sinir = bas.replace(year=bas.year + EN_COK_YIL, day=28)
        assert bit < _sinir
        assert yuk.get("tur", "satis") in TURLER
    except (ValueError, KeyError, AssertionError, TypeError, UnicodeDecodeError):
        raise AnahtarHatasi("Anahtarın içeriği geçersiz.") from None
    return yuk


# ---------------------------------------------------------------- durum
_ONBELLEK = {}


_HESAPLA = object()


PAKET_EKSIK_ILETISI = ("Modül anahtarınız Okulist Tam'ı açıyor; bu paket Muhasebe bölümlerini içermez. Kayıt ve Kampüs bölümleri açıktır. "
                       "Muhasebe için Okulist Tam paketi ayrıca verilir: programı veren kişiden isteyip Ayarlar › Program güncelleme'den kurun; "
                       "anahtarınız ve verileriniz aynı kalır.")


def pakete_gore(d):
    """Düzey 3 anahtarı, Muhasebe bölümleri olmayan pakette (açık depodaki kurulum) Kampüs düzeyinde çalışır; "paket_ileti" nedenini söyler."""
    if d["duzey"] == 3 and not bolumler.duzey3_var():
        d.update(duzey=2, urun=URUN_ADLARI[2], urun_etiket=URUN_ADLARI[2] + (" (deneme)" if d["deneme"] else ""), paket_ileti=PAKET_EKSIK_ILETISI)
    return d


def durum_hesapla(metin, bugun=None, kurulum=_HESAPLA, anahtarlar=None):
    """Anahtar metninden durum. Dönen sözlük:
      duzey        – açık bölümlerin düzeyi (0–3; geçersiz imzalı / anahtarsız 0),
      evre         – 'yok' | 'gecerli' | 'uyari' (bitişe ≤ 30 gün) | 'ek_sure' (bitişten sonraki 15 gün) | 'bitti' |
                     'baska_bilgisayar' | 'bozuk',
      salt_okunur  – True: bölümler görünür ama değiştirilemez (süre bitti / başka bilgisayar),
      urun, kurum, bitis, kalan_gun (bitişe; geçtiyse eksi), ek_sure_bitis, no, kurulum (bu bilgisayar), ileti (kullanıcıya),
      saat_ileti   – bilgisayarın tarihi son işlem gününden önceyse uyarı metni (yalnız durum / etkin_durum),
      paket_ileti  – anahtar Tam, ama kurulu pakette Muhasebe bölümleri yoksa açıklama (yalnız durum / etkin_durum; düzey 2 sayılır),
      deneme       – True: deneme anahtarı (yükte "tur": "deneme"); urun_etiket – durum satırı için ad (“Okulist Kayıt (deneme)”)."""
    bugun = bugun or dt.date.today()
    kurulum = kurulum_no() if kurulum is _HESAPLA else kurulum
    d = {"duzey": 0, "evre": "yok", "salt_okunur": False, "urun": URUN_ADLARI[0], "kurum": None, "bitis": None,
         "kalan_gun": None, "ek_sure_bitis": None, "no": None, "kurulum": kurulum, "ileti": None, "saat_ileti": None, "paket_ileti": None, "deneme": False,
         "urun_etiket": URUN_ADLARI[0]}
    if not (metin or "").strip():
        return d
    try:
        yuk = coz(metin, anahtarlar)
    except AnahtarHatasi as e:
        d.update(evre="bozuk", ileti=f"Kayıtlı modül anahtarı geçersiz: {e} Modüller kapalı; verileriniz silinmedi.")
        return d
    bit = dt.date.fromisoformat(yuk["bitis"])
    ek = bit + dt.timedelta(days=EK_SURE_GUN)
    deneme = yuk.get("tur") == "deneme"
    d.update(duzey=yuk["duzey"], urun=URUN_ADLARI[yuk["duzey"]], kurum=yuk["kurum"], bitis=bit, no=yuk["no"],
             kalan_gun=(bit - bugun).days, ek_sure_bitis=ek, deneme=deneme,
             urun_etiket=URUN_ADLARI[yuk["duzey"]] + (" (deneme)" if deneme else ""))
    # deneme anahtarında: “… deneme anahtarının …”; yenileme cümlesi yerine anahtar isteği yolu (süreler aynı)
    ad = f"{d['urun']} deneme" if deneme else d["urun"]

    def son(yenile):
        return DENEME_SONU if deneme else yenile
    if not kurulum or yuk["kurulum"] != kurulum:
        d.update(evre="baska_bilgisayar", salt_okunur=True,
                 ileti=("Modül anahtarı bu bilgisayara ait değil (program başka bilgisayara taşınmış olabilir). Veriler görülür ve dışa "
                        "alınabilir, değiştirilemez. Bu bilgisayarın kurulum numarasıyla yeni anahtar isteyin."
                        if kurulum else KURULUM_NO_YOK))
    elif bugun <= bit:
        if d["kalan_gun"] <= UYARI_GUN:
            d.update(evre="uyari", ileti=f"{ad} anahtarının süresi {_tarih(bit)} günü bitiyor ({d['kalan_gun']} gün kaldı)."
                                         + son(" Yenilemek için bize başvurun."))
        else:
            d["evre"] = "gecerli"
    elif bugun <= ek:
        d.update(evre="ek_sure", ileti=f"{ad} anahtarının süresi {_tarih(bit)} günü BİTTİ. Ek süre {_tarih(ek)} günü sona "
                                       "eriyor; sonra program salt okunur açılır (kayıtlar görülür, yeni kayıt girilmez)."
                                       + son(" Anahtarı yenileyin."))
    else:
        d.update(evre="bitti", salt_okunur=True,
                 ileti=f"{ad} anahtarının süresi ve ek süre bitti ({_tarih(ek)}). Program salt okunur: kayıtlar görülür ve dışa "
                       "alınabilir, KVKK işlemleri yapılabilir; yeni kayıt girilmez." + son(" Anahtarı yenileyin."))
    return d


def _tarih(g):
    return g.strftime("%d.%m.%Y")


def deneme_satiri(md):
    """Ayarlar'da deneme anahtarının satırı; deneme değilse None."""
    return f"Deneme sürümü – {_tarih(md['bitis'])} gününe kadar" if md.get("deneme") and md.get("bitis") else None


def anahtar_istegi_metni(kurum, kurulum, surum, istenen, bugun=None):
    """Kurumun anahtar isteği metni (karar 21.12.2026): YALNIZ kurum adı, kurulum numarası, program sürümü, istenen paket ve
    tarih. Kişi adı, telefon, öğrenci / veli verisi, klasör yolu, kullanıcı adı girmez. Program metni göndermez (GONDERMEZ)."""
    return ("Okulist modül anahtarı isteği\n"
            f"Kurum: {(kurum or '').strip() or '-'}\n"
            f"Kurulum numarası: {kurulum}\n"
            f"Program sürümü: {surum}\n"
            f"İstenen paket: {URUN_ADLARI[istenen]}\n"
            f"Tarih: {_tarih(bugun or dt.date.today())}\n")


def anahtar_istegi_konusu(kurum):
    return f"Okulist anahtar isteği – {(kurum or '').strip() or 'kurum'}"


def anahtar_istegi_baglantisi(kurum, metin):
    """E-posta taslağı (mailto) bağlantısı: alıcı ISTEK_ADRESI, konu ve gövde. Program göndermez; e-posta programı taslağı açar."""
    from urllib.parse import quote
    return f"mailto:{ISTEK_ADRESI}?subject={quote(anahtar_istegi_konusu(kurum))}&body={quote(metin)}"


def anahtar_metni(ana_con):
    import veritabani as vt
    return vt.ayar_oku(ana_con, ANAHTAR_AYARI) or ""


SINAMA = {}              # sınama ayarları: YALNIZ test süreci doldurur; program ortam değişkeninden okumaz (V.1.2)


def sinama(ad):
    """Test sürecinin açtığı sınama ayarı; kurulu programda ve açık kopyada her zaman None."""
    return SINAMA.get(ad)


# ---------------------------------------------------------------- bilgisayar saati geri alınmışsa (V.1.2; karar 24.12.2026)
SAAT_PAYI = 1            # gün: saat dilimi / yaz saati farkı geri alınmış sayılmaz
SAAT_GUN_SAYISI = 3      # bugünden sonraki en az üç ayrı işlem günü aranır: saatin bir kez yanlış ileri gitmesi süreyi kısaltmaz
_ISLEM_GUNLERI = {}      # veritabanı yolu → [okunan son satır, işlem günleri]


def _islem_gunleri():
    """İki işlem günlüğündeki (faturalar.db, kayit.db) günler; yalnız okur, her çağrıda yalnız eklenen satırlara bakar."""
    import sqlite3
    import veritabani as vt
    sonuc = set()
    for yol, tablo in ((vt.DB_YOLU, "islem_gunlugu"), (vt.DB_YOLU.parent / "kayit.db", "gunluk")):
        try:
            if not yol.exists():
                continue
            c = sqlite3.connect(str(yol), timeout=5)
            try:
                son = c.execute(f"SELECT MAX(id) FROM {tablo}").fetchone()[0] or 0
                on = _ISLEM_GUNLERI.get(str(yol))
                if on is None or son < on[0]:
                    on = _ISLEM_GUNLERI[str(yol)] = [0, set()]
                if son > on[0]:
                    on[1].update(r[0] for r in c.execute(f"SELECT DISTINCT substr(zaman, 1, 10) FROM {tablo} WHERE id > ? AND id <= ?", [on[0], son]) if r[0])
                    on[0] = son
                sonuc |= on[1]
            finally:
                c.close()
        except sqlite3.Error:
            continue
    return sonuc


def son_islem_gunu(bugun, gunler):
    """Bilgisayarın tarihi son işlem günlerinden önceyse o gün, değilse None. gunler: "YYYY-AA-GG" işlem günleri."""
    sinir = (bugun + dt.timedelta(days=SAAT_PAYI)).isoformat()
    ileri = sorted((g for g in gunler if g > sinir), reverse=True)
    if len(ileri) < SAAT_GUN_SAYISI:
        return None
    try:
        return dt.date.fromisoformat(ileri[SAAT_GUN_SAYISI - 1])
    except ValueError:
        return None


def _saatli_durum(metin):
    """Bugünkü durum. Bilgisayarın tarihi son işlem günlerinden önceyse süre o güne göre hesaplanır ve "saat_ileti" gelir. Yalnız bu yüzden
    program salt okunura geçmez: bilgisayarın kendi tarihiyle süren anahtar kullanılmaya devam eder."""
    bugun = dt.date.today()
    gun = son_islem_gunu(bugun, _islem_gunleri()) if (metin or "").strip() else None
    k = (metin, bugun, gun, kurulum_no(), tuple(ACIK_ANAHTARLAR))
    if k not in _ONBELLEK:
        if len(_ONBELLEK) > 64:
            _ONBELLEK.clear()
        d = durum_hesapla(metin, bugun)
        if gun:
            d2 = durum_hesapla(metin, gun)
            if d2["evre"] == "bitti" and not d["salt_okunur"]:
                ad = f"{d2['urun']} deneme" if d2["deneme"] else d2["urun"]
                d2.update(evre="ek_sure", salt_okunur=False,
                          ileti=f"{ad} anahtarının süresi, son işlem gününe ({_tarih(gun)}) göre {_tarih(d2['bitis'])} günü bitti."
                                + (DENEME_SONU if d2["deneme"] else " Anahtarı yenileyin."))
            d = d2
            d["saat_ileti"] = (f"Bilgisayarın tarihi ({_tarih(bugun)}) son işlem gününden ({_tarih(gun)}) önce görünüyor. Windows'un tarih ve saat "
                               "ayarını denetleyin; modül süresi son işlem gününe göre hesaplanıyor. Kayıtlarınıza erişim sürer.")
        _ONBELLEK[k] = pakete_gore(d)
    return _ONBELLEK[k]


_ETKIN = {"zaman": None, "durum": None}
ETKIN_SURE = 30          # sn: izin denetimi her çağrıda veritabanı okumasın; anahtar kaydedilince hemen yenilenir


def etkin_durum():
    """İzin denetiminin (kayit_vt.izin) kullandığı durum: analiz veritabanındaki anahtardan, 30 sn önbellekli."""
    import sqlite3
    import time
    import veritabani as vt
    simdi = time.monotonic()
    if _ETKIN["durum"] is None or simdi - _ETKIN["zaman"] > ETKIN_SURE:
        metin = ""
        try:
            if vt.DB_YOLU.exists():
                c = sqlite3.connect(str(vt.DB_YOLU), timeout=5)
                try:
                    r = c.execute("SELECT deger FROM ayar WHERE anahtar = ?", [ANAHTAR_AYARI]).fetchone()
                    metin = (r[0] if r else "") or ""
                finally:
                    c.close()
        except sqlite3.Error:
            metin = ""
        metin = metin or ""
        _ETKIN.update(zaman=simdi, durum=_saatli_durum(metin))
    return _ETKIN["durum"]


def onbellegi_temizle():
    _ONBELLEK.clear()
    _ISLEM_GUNLERI.clear()
    _ETKIN.update(zaman=None, durum=None)


def durum(ana_con, bugun=None):
    """Kayıtlı anahtarın durumu (önbellekli: aynı anahtar, aynı gün, aynı bilgisayar → imza bir kez doğrulanır)."""
    metin = anahtar_metni(ana_con)
    if bugun is None:
        return dict(_saatli_durum(metin))
    k = (metin, bugun, kurulum_no(), tuple(ACIK_ANAHTARLAR))
    if k not in _ONBELLEK:
        if len(_ONBELLEK) > 64:
            _ONBELLEK.clear()
        _ONBELLEK[k] = pakete_gore(durum_hesapla(metin, bugun))
    return dict(_ONBELLEK[k])


def duzey(ana_con, bugun=None):
    return durum(ana_con, bugun)["duzey"]


def kaydet(ana_con, metin, bugun=None):
    """Yeni anahtarı denetleyip kaydeder (commit eder). Bu bilgisayara ait olmayan ya da ek süresi de bitmiş anahtar kaydedilmez.
    Daha düşük düzeyli anahtar da kaydedilir: kapanan bölümlerin verisi silinmez, yalnız gizlenir. Dönen: yeni durum."""
    import veritabani as vt
    yuk = coz(metin)
    d = durum_hesapla(metin, bugun)
    if d["evre"] == "baska_bilgisayar":
        raise AnahtarHatasi(f"Bu anahtar başka bir bilgisayarın kurulum numarasına ({yuk['kurulum']}) verilmiş. Bu bilgisayarın "
                            f"numarası: {d['kurulum'] or 'okunamadı'}." if d["kurulum"] else KURULUM_NO_YOK)
    if d["evre"] == "bitti":
        raise AnahtarHatasi(f"Bu anahtarın süresi {_tarih(d['bitis'])} günü bitmiş.")
    eski = coz_sessiz(anahtar_metni(ana_con))
    vt.ayar_yaz(ana_con, ANAHTAR_AYARI, "".join(str(metin).split()))
    vt.gunluk(ana_con, "Modül anahtarı kaydedildi", "Okulist modülleri",
              f"{URUN_ADLARI[eski['duzey']]} no {eski['no']}" if eski else None,
              f"{URUN_ADLARI[yuk['duzey']]} no {yuk['no']}, bitiş {yuk['bitis']}", commit=False)
    ana_con.commit()
    onbellegi_temizle()
    return pakete_gore(d)


def coz_sessiz(metin):
    try:
        return coz(metin) if (metin or "").strip() else None
    except AnahtarHatasi:
        return None


def urun_adi(ana_con):
    return URUN_ADLARI[duzey(ana_con)]


LOGO_ADLARI = {0: "analiz", 1: "kayit", 2: "kampus", 3: "tam"}


def logo_yolu(urun=None, koyu=False):
    """Okulist logosu (17.12.2026; araclar\\okulist_logo_al.py): urun düzey (0–3) ya da ürün adı (URUN_ADLARI; tanınmayan ad → Analiz)
    → ürün logosu; None → sloganlı ana logo. koyu: koyu zemin sürümü. Dosya yoksa None (çağıran yazılı ada döner; alt ürünün logosuna
    düşülmez – alt ürün paketinde üst ürün logosu bulunmaz)."""
    from pathlib import Path
    z = "koyu" if koyu else "acik"
    if urun is None:
        ad = f"okulist_ana_logo_slogan_{z}.png"
    else:
        d = urun if isinstance(urun, int) else {v: k for k, v in URUN_ADLARI.items()}.get(urun, 0)
        ad = f"okulist_{LOGO_ADLARI.get(d, 'analiz')}_{z}.png"
    yol = Path(__file__).resolve().parent / "gorsel" / ad
    return yol if yol.exists() else None


def simge_yolu(urun, uzanti="ico"):
    """Ürünün simge dosyası (onay 14.12.2026; araclar\\simge_okulist.py üretir): halkanın dolu parça sayısı düzeyi gösterir.
    urun: düzey (0–3) ya da ürün adı (URUN_ADLARI; tanınmayan ad → Analiz). Dosya yoksa alt ürünün, o da yoksa eski adlı simgeye döner."""
    from pathlib import Path
    klasor = Path(__file__).resolve().parent
    d = urun if isinstance(urun, int) else {v: k for k, v in URUN_ADLARI.items()}.get(urun, 0)
    for k in range(d, -1, -1):       # ürün simgesi her ürünün kendi paketinde (bolumler.URUN_LOGOLARI): yoksa kurulumdaki en yakın alt ürününki
        yol = klasor / f"simge_okulist_{k}.{uzanti}"
        if yol.exists():
            return yol
    return klasor / (f"simge_360.{uzanti}" if d >= 1 and (klasor / f"simge_360.{uzanti}").exists() else f"simge.{uzanti}")
