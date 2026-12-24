"""Okulist Analiz açılış testi (açık kopya, 14.12.2026): ücretli bölümlerin dosyaları YOKKEN program açılır, ilk girişte şifre zorunludur,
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


UCRETLI = {d[:-3] for ds in bolumler.BOLUMLER.values() for d in ds if d.endswith(".py")}
ACIK = not any(bolumler.bolum_var(b) for b in bolumler.BOLUMLER)
kontrol("Ücretli bölümlerin dosyaları bu klasörde yok", ACIK, [b for b in bolumler.BOLUMLER if bolumler.bolum_var(b)])
if not ACIK:
    print("Bu test yalnız ücretli dosyaları olmayan kopyada anlamlıdır (tam programda acik_kopya_testler.py çalıştırın).")
    sys.exit(1)

kv = bolumler.kayit_vt()
try:
    kv.baglan
    bilinmeyen = False
except AttributeError as e:
    bilinmeyen = "kayit_vt.baglan" in str(e)
kontrol("Yer tutucu: bilinen adlar kapalı yanıt verir, bilinmeyen ada erişim açık hata verir",
        isinstance(kv, bolumler.KapaliKayit) and not kv.acik_mi(None) and not kv.izin({}, "gor") and not kv.ay_kapanisi_acik()
        and kv.ROLLER == {} and bilinmeyen and not kv)

from streamlit.testing.v1 import AppTest  # noqa: E402
from streamlit.util import calc_hash  # noqa: E402

ANALIZ = {"ana", "harcama", "firma", "satis", "sabit", "faturalar", "kalemler", "ikazlar", "takip", "personel", "butce", "kayitucreti",
          "yukle", "kurum", "merkez", "gruplar", "muhasebe", "ayarlar", "yardim", "arama", "fatura_ayrinti"}


def ac(adres, giris=True):
    at = AppTest.from_file("app.py", default_timeout=240)
    if giris:
        at.session_state["giris_tamam"] = True
    at._page_hash = calc_hash(adres)
    return at.run()


# İlk şifre yalnız programın kurulu olduğu bilgisayarda belirlenir (V.1.2, G2-5): lisans kabul edilmiş, bağlantı yerel sayılır
import lisans  # noqa: E402
import modul  # noqa: E402
import veritabani as vt  # noqa: E402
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
            "personel", "butce-tablosu", "kayit-ucreti", "fatura-yukle", "kurum-bilgileri", "merkez-raporu", "gruplar", "muhasebe",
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
kontrol("Hiçbir ücretli modül yüklenmedi", not yuklenen, yuklenen)

shutil.rmtree(gecici, ignore_errors=True)
print(f"\n{toplam - hata} / {toplam} test geçti.")
sys.exit(1 if hata else 0)
