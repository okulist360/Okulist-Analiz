"""Okulist Analiz açılış testi (açık kopya, 14.12.2026): modül anahtarı YOKKEN program Okulist Analiz olarak açılır, ilk girişte şifre zorunludur,
menüde ücretli bölüm izi yoktur, analiz sayfaları hatasız çizilir ve hiçbir ücretli modül yüklenmez. Tüm hakları Dijital Eğitim'e aittir.

Kullanım (program klasöründen):  python acik_acilis_testi.py [veri klasörü KOPYASI]
Tam programda acik_kopya_testler.py bu dosyayı, ücretli dosyaları silinmiş geçici bir kopyada çalıştırır. Açık kopyada doğrudan çalışır.
Veri klasörü verilmezse boş geçici klasörle çalışır (yalnız açılış); verilirse o klasörün GEÇİCİ bir kopyası kullanılır.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
os.chdir(KLASOR)
sys.path.insert(0, str(KLASOR))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

gecici = Path(tempfile.mkdtemp(prefix="acik_acilis_"))
if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir():
    for ad in ("faturalar.db", "faturalar.db-wal", "faturalar.db-shm"):
        if (Path(sys.argv[1]) / ad).exists():
            shutil.copy2(Path(sys.argv[1]) / ad, gecici / ad)
os.environ["FATURA_VERI_KLASORU"] = str(gecici)

import bolumler  # noqa: E402

hata = 0
toplam = 0


def kontrol(ad, kosul, ayrinti=""):
    global hata, toplam
    toplam += 1
    if kosul:
        print(f"  TAMAM  {ad}")
    else:
        hata += 1
        print(f"  HATA   {ad}  {ayrinti}")


# Açık kopyada Kayıt ve Kampüs bölümlerinin dosyaları vardır, anahtarsız açılmaz; Muhasebe (düzey 3) dosyaları hiç yoktur
KAYITLI = bolumler.bolum_var("kayit")
UCRETLI = {d[:-3] for b, ds in bolumler.BOLUMLER.items() if not KAYITLI or bolumler.BOLUM_DUZEYI[b] == 3 for d in ds if d.endswith(".py")}
ACIK = not bolumler.duzey3_var()
kontrol("Düzey 3 (Muhasebe) bölümlerinin dosyaları bu klasörde yok", ACIK, [b for b in bolumler.BOLUMLER if bolumler.bolum_var(b)])
kontrol("Yarım bölüm yok (Kayıt ve Kampüs dosyaları ya tam ya hiç)", not bolumler.yarim_bolumler(), bolumler.yarim_bolumler())
if not ACIK:
    print("Bu test yalnız Muhasebe dosyaları olmayan kopyada anlamlıdır (tam programda acik_kopya_testler.py çalıştırın).")
    sys.exit(1)

kv = bolumler.kayit_vt()
try:
    kv.baglan
    bilinmeyen = False
except AttributeError as e:
    bilinmeyen = "kayit_vt.baglan" in str(e)
kontrol("Yer tutucu: bilinen adlar kapalı yanıt verir, bilinmeyen ada erişim açık hata verir",
        KAYITLI or isinstance(kv, bolumler.KapaliKayit) and not kv.acik_mi(None) and not kv.izin({}, "gor") and not kv.ay_kapanisi_acik()
        and kv.ROLLER == {} and bilinmeyen and not kv)

from streamlit.testing.v1 import AppTest  # noqa: E402
from streamlit.util import calc_hash  # noqa: E402

ANALIZ = {"ana", "harcama", "firma", "satis", "sabit", "faturalar", "kalemler", "ikazlar", "takip", "personel", "butce", "kayitucreti", "sozlesmetakvimi",
          "yukle", "kurum", "merkez", "gruplar", "muhasebe", "ayarlar", "yardim", "arama", "fatura_ayrinti"}


def ac(adres, giris=True):
    at = AppTest.from_file("app.py", default_timeout=240)
    if giris:
        at.session_state["giris_tamam"] = True
    at._page_hash = calc_hash(adres)
    return at.run()


# İlk şifre yalnız programın kurulu olduğu bilgisayarda belirlenir (V.1.2): lisans kabul edilmiş, bağlantı yerel sayılır
import lisans  # noqa: E402
import modul  # noqa: E402
import surum_haberi  # noqa: E402
import veritabani as vt  # noqa: E402
surum_haberi._cek = lambda: {}      # test internete istek göndermez
_c = vt.baglan()
lisans.kabul_et(_c, 0, "sunucu bilgisayar")
_c.close()
modul.SINAMA = {"MAB_ERISIM_TESTI": "uzak"}
_ag = ac("ana-sayfa", giris=False)
kontrol("Ağdan bağlanan ilk şifreyi belirleyemez", not _ag.exception and not any(t.key == "ilk_sifre1" for t in _ag.text_input),
        [str(e.value)[:300] for e in _ag.exception])
modul.SINAMA = {"MAB_ERISIM_TESTI": "yerel"}
ilk = ac("ana-sayfa", giris=False)
modul.SINAMA = {}
kontrol("İlk açılış: şifre belirleme formu çıkar (Okulist Analiz'de şifre zorunlu), sayfa açılmaz",
        not ilk.exception and any(t.key == "ilk_sifre1" for t in ilk.text_input), [str(e.value)[:300] for e in ilk.exception])

SAYFALAR = ["ana-sayfa", "harcama", "firma", "satis-analizi", "sabit-kiymet", "faturalar", "kalemler", "ikazlar", "butce-gerceklesen",
            "personel", "butce-tablosu", "kayit-ucreti", "sozlesme-takvimi", "fatura-yukle", "kurum-bilgileri", "merkez-raporu", "gruplar", "muhasebe",
            "ayarlar", "yardim", "arama", "fatura-ayrinti"]
menu = set()
for s in SAYFALAR:
    at = ac(s)
    kontrol(f"Sayfa hatasız açılır: {s}", not at.exception, [str(e.value)[:400] for e in at.exception])
    menu |= set((at.session_state["kayit_sayfalar"] if "kayit_sayfalar" in at.session_state else {}) or {})
kontrol("Menüde yalnız Okulist Analiz sayfaları var (kayıt, muhasebe, eğitim, ürün, yemekhane yok)",
        menu and menu <= ANALIZ, sorted(menu - ANALIZ))
# adres ve meslek kodu listeleri kopyada da var (karar 15.12.2026): Şubeler'deki adres seçici ve beyannamedeki meslek adı çalışır
import adres  # noqa: E402
import muhtasar  # noqa: E402
_il = adres.iller()
_ilce = adres.ilceler(_il[0]) if _il else []
_yer = adres.yerler(_il[0], _ilce[0]) if _ilce else []
kontrol("Adres listesi yüklü: 81 il, il → ilçe → mahalle / köy ve posta kodu seçilebilir",
        len(_il) == 81 and _ilce and _yer and len(_yer[0][1]) == 5, (len(_il), len(_ilce), _yer[:1]))
kontrol("Meslek kodu listesi yüklü: kod resmî adıyla gösterilir", bool(muhtasar.meslek_adi("2341.04")) and len(muhtasar.meslek_adlari()) > 7000,
        len(muhtasar.meslek_adlari()))
# Koyu görünüm (V.1.1.6): kullanıcısız kipte kurulumun seçimi; Koyu seçiliyken de sayfalar hatasız açılır, Ayarlar'da seçim kutusu durur
import tema  # noqa: E402
_c = vt.baglan()
tema.kaydet(_c, tema.KOYU)
_c.close()
for s in ("ana-sayfa", "harcama", "ayarlar"):
    at = ac(s)
    kontrol(f"Koyu görünüm seçiliyken sayfa hatasız açılır: {s}", not at.exception and at.session_state["_tema_koyu"] is True,
            [str(e.value)[:400] for e in at.exception])
    if s == "ayarlar":
        kontrol("Ayarlar › Görünüm'de Açık / Koyu seçimi var, Koyu seçili", any(r.label == "Renk düzeni" and r.value == tema.KOYU for r in at.radio))
_c = vt.baglan()
tema.kaydet(_c, tema.ACIK)
_c.close()
yuklenen = sorted(m for m in sys.modules if m in UCRETLI)
kontrol("Muhasebe modülü yüklenmedi" if KAYITLI else "Hiçbir ücretli modül yüklenmedi", not yuklenen, yuklenen)

if KAYITLI:          # Okulist Kayıt (düzey 1) anahtarıyla: sözleşme → tahsilat → ayrılış → veliye iade, Muhasebe dosyaları olmadan
    import datetime as dt
    import secrets
    import imza
    import modul
    import kayit_belge as kb
    import kayit_muhasebe as km
    import kayit_sozlesme as ks
    _giz, _bg = secrets.token_bytes(32), dt.date.today()
    modul.ACIK_ANAHTARLAR.append(imza.acik_anahtar(_giz).hex())          # bu süreçte geçerli deneme anahtarı
    _a = vt.baglan()
    modul.kaydet(_a, modul.anahtar_yaz({"urun": modul.URUN, "duzey": 1, "kurum": "Hayali Deneme Koleji", "kurulum": modul.kurulum_no(),
                                        "baslangic": (_bg - dt.timedelta(days=30)).isoformat(), "bitis": (_bg + dt.timedelta(days=300)).isoformat(), "no": 901}, _giz))
    vt.ayar_yaz(_a, "kayit_modulu", "1"); _a.commit(); _a.close()
    kv.disk_durumu = lambda yenile=False: (True, "deneme")
    c1 = kv.baglan()
    _dn = _bg.year if _bg.month >= 9 else _bg.year - 1
    _g = lambda n: (_bg + dt.timedelta(days=n)).isoformat()      # noqa: E731
    try:
        kv.kullanici_ekle(c1, "yonetici", "Hayali Yönetici", "yonetici", "Deneme-1234", degistir=False)
        Y = kv.giris(c1, "yonetici", "Deneme-1234")[0]
        kv.ayar_yaz(c1, f"ogretim_bas|{_dn}", f"{_dn}-09-01"); kv.ayar_yaz(c1, f"ogretim_bit|{_dn}", f"{_dn + 1}-08-31")
        _S = kv.sirket_ekle(c1, "Hayali Eğitim A.Ş.", None, "yonetici")
        _su = kv.sube_ekle(c1, _S, "Merkez", "ÖZEL HAYALİ OKUL", "H1", "yonetici")
        _bn = kv.hesap_ekle(c1, _S, "banka", "Hayali Banka", "yonetici")
        _v = ks.veli_kaydet(c1, Y, {"ad": "Hayali Veli"})
        _o = ks.ogrenci_kaydet(c1, Y, {"ad": "Hayali Öğrenci", "veli_id": _v})
        _eg = c1.execute("SELECT id FROM kalemler WHERE kod = 'egitim'").fetchone()[0]
        _s = ks.sozlesme_kaydet(c1, Y, {"ogrenci_id": _o, "veli_id": _v, "sube_id": _su, "donem": _dn, "sinif": "6. Sınıf", "tarih": _bg.isoformat(), "indirimler": [],
                                        "kalemler": [{"kalem_id": _eg, "kod": "egitim", "ilan": 33000000, "belirlenen": 33000000, "kdv_oran": 10}],
                                        "plan": [{"sira": 0, "vade": _g(10), "tutar": 16500000, "arac": "havale"}, {"sira": 1, "vade": _g(40), "tutar": 16500000, "arac": "havale"}]})
        ks.sozlesme_onayla(c1, Y, _s, "deneme"); c1.commit()
        _h = km.tahsilat(c1, Y, _s, _bg.isoformat(), 10000000, "havale", _bn)[0]
        kontrol("Okulist Kayıt anahtarıyla sözleşme, tahsilat ve sözleşme belgesi", km.sozlesme_bakiyesi(c1, _s) == 23000000 and "HAYALİ ÖĞRENCİ" in str(kb.sozlesme_bloklari(c1, _s)))
        ks.ayrilis_uygula(c1, Y, _s, _bg, "taşınma", hak=0); c1.commit()
        kontrol("Ayrılış işlenir: velinin alacağı ödediği 100.000,00", km.sozlesme_alacagi(c1, _s) == 10000000, km.sozlesme_alacagi(c1, _s))
        _i = km.veli_iade(c1, Y, _s, _bg.isoformat(), 4000000, _bn)
        km.hareket_iptal(c1, Y, _i, "yanlış"); c1.commit()
        kontrol("Veliye iade ve iptali", km.sozlesme_alacagi(c1, _s) == 10000000, km.sozlesme_alacagi(c1, _s))
        km.veli_iade(c1, Y, _s, _bg.isoformat(), 10000000, _bn)
        kontrol("Tam iadeden sonra alacak ve borç kalmaz", km.sozlesme_alacagi(c1, _s) == 0 and km.sozlesme_bakiyesi(c1, _s) == 0)
        kontrol("Muhasebe modülü bu akışta da yüklenmedi", not [m for m in sys.modules if m in UCRETLI], [m for m in sys.modules if m in UCRETLI])
    except Exception:  # noqa: BLE001
        import traceback
        kontrol("Okulist Kayıt anahtarıyla ayrılış, tahsilat ve veliye iade akışı", False, traceback.format_exc()[-1500:])
    c1.close()

shutil.rmtree(gecici, ignore_errors=True)
print(f"\n{toplam - hata} / {toplam} test geçti.")
sys.exit(1 if hata else 0)
