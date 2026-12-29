"""Bölümlerin dosya kaydı (onaylı plan 14.12.2026; düzey ayrımı 25.12.2026). Tüm hakları Dijital Eğitim'e aittir.

Açık kopyada ve açık pakette Kayıt ve Kampüs bölümleri (düzey 1–2) bulunur, modül anahtarıyla açılır; Muhasebe bölümlerinin (düzey 3)
dosyaları hiç bulunmaz. Program bir bölümün var olup olmadığını YALNIZ bu
kayıttan öğrenir (dağınık try / except yok): `bolum_var(ad)` bölümün bütün dosyaları program klasöründe mi, `yukle(modül)` modülü
yükler ya da bölüm yoksa None döner, `kayit_vt` kayit_vt modülünü ya da (bölüm yoksa) KapaliKayit yer tutucusunu verir.
Tam programda (dosyalar varken) davranış ve yükleme sırası birebir aynıdır; yer tutucu hiç oluşturulmaz.
Bu kayıt açık kopya aracının (araclar/acik_kopya.py) ve derle.py'nin hangi dosyayı / testi atlayacağını da belirler.
"""
import importlib
from functools import lru_cache
from pathlib import Path

KLASOR = Path(__file__).resolve().parent

# Bölüm → çekirdek Python dosyaları (program klasörüne göre). Bölümün dosyalarından biri eksikse bölüm YOK sayılır; bir kısmı varsa
# (yarım kurulum) program açık uyarı verir (`yarim_bolumler`). .py olmayan dosyalar (betik, başlatıcı) bölüm varlığını belirlemez
# (15.12.2026: biri eksilince bütün ücretli menü sessizce kayboluyordu) – BOLUM_VERILERI'ndedir.
BOLUMLER = {
    "kayit": ("kayit_vt.py", "kayit_sayfalar.py", "kayit_aktarim.py", "kayit_belge.py", "kayit_isler.py", "kayit_kvkk.py",
              "kayit_muhasebe.py", "kayit_rapor.py", "kayit_sozlesme.py", "kayit_temizle.py",
              "kayit_yedek.py", "dosya_aktar_ekran.py", "belge_okuma.py", "fis_ayir.py",
              "onnx_okuyucu.py", "hesap_plani.py", "yedek_sifre.py", "ag.py", "yardim_kayit.py", "kayit_menu.py",
              "genel_arama.py", "hatirlatma.py", "son_acilanlar.py", "toplu_belge.py", "yil_seridi.py", "ana_duzen.py",
              "alacak_takip.py", "alacak_takip_sayfa.py", "yenileme_takip.py", "yenileme_takip_sayfa.py"),   # kullanılabilirlik turu 
    # Yalnız Okulist Tam (düzey 3) – açık depoda ve Analiz / Kayıt / Kampüs paketinde yoktur (25.12.2026)
    "gider": ("kayit_gider.py", "kayit_gider_sayfa.py", "gider_fis_tablo.py", "gider_sablon.py", "belge_kamera.py", "tutar_okuyucu.py"),
    "onmuhasebe": ("kayit_fis.py", "kayit_fis_sayfa.py", "kayit_acilis.py", "kayit_acilis_sayfa.py", "kayit_mutabakat.py", "nakit_akisi.py",
                   "odeme_takvimi.py", "kapali_kod.py", "kapali_butce.py", "kapali_fis.py"),
    "defter": ("kayit_defter.py", "kayit_defter_sayfa.py", "gecmis_duzeltme.py", "gecmis_duzeltme_sayfa.py"),
    "egitim": ("egitim.py", "egitim_sayfa.py", "egitim_planla.py", "asc_oku.py", "tatil.py"),
    "stok": ("stok.py", "stok_sayfa.py", "urun_onay.py"),
    "yemekhane": ("yemekhane.py", "yemekhane_sayfa.py", "maliyet.py", "irsaliye_parser.py", "irsaliye_okuma.py"),
    "muhasebe": ("muhasebe.py", "muhasebe_sayfa.py"),       # Fatura muhasebe dökümü (düzey 3; 15.12.2026)
    "satinalma": ("satinalma.py", "satinalma_sayfa.py"),    # Satın alma talebi → onay → sipariş (düzey 3)
    "zimmet": ("zimmet.py", "zimmet_sayfa.py"),             # Sabit kıymet › Zimmet (düzey 1)
    "yoklama": ("yoklama.py", "yoklama_sayfa.py"),          # Eğitim › Öğrenci yoklaması (düzey 2)
    "lucakarsi": ("luca_karsilastir.py", "luca_karsilastir_sayfa.py"),    # Raporlar › Luca mizanı (düzey 3; V.1.2)
    "kredi": ("kredi_plani.py", "kredi_plani_sayfa.py"),    # Raporlar › Kredi ve leasing (düzey 3; V.1.2)
    "yonetimtablo": ("yonetim_tablosu.py", "yonetim_tablosu_sayfa.py"),    # Raporlar › Gelir tablosu (düzey 3; V.1.2)
    "servis": ("servis.py", "servis_sayfa.py"),             # Eğitim › Servis listesi (düzey 2; V.1.2)
}
# Bölüme ait veri / şablon / klasörler (program klasörüne göre; bölümün düzeyindeki pakete girer). Yokluğu bölümü kapatmaz.
BOLUM_VERILERI = {
    "gider": ("ocr_windows.ps1", "sablon/tutar_ornekleri.json", "static/jsQR.js", "static/jsQR_LICENSE.txt"),
    "kayit": ("Sunucu_Baslat.bat", "sablon/sozlesme_metni.txt", "sablon/meb_amblem.png", "static/arka_plan_dunya.jpg", "modeller/", "kayit_ornek.py", "belge_ornek.py",
              "yardim_ucretli.py"),        # ücretli bölümlerin yardım soru–yanıtları (V.1.1.5)
}
# Modül → bölüm (yukle ve dosya_bolumleri için). Bölüm verisindeki örnek veri kurucuları da o bölümün modülüdür.
_MODUL_BOLUMU = {d[:-3]: b for kayit in (BOLUMLER, BOLUM_VERILERI) for b, dosyalar in kayit.items() for d in dosyalar if d.endswith(".py")}

# Okulist ürünleri (15.12.2026): bölümün ürün düzeyi – kayit_vt.MODUL_IZINLERI ile aynı basamaklar (0 Analiz, 1 Kayıt, 2 Kampüs, 3 Tam).
# Ürün paketi bir bölümü, dosyalarının modül yüklenirken (üst düzeyde) içe aktardığı bölümlerle birlikte taşır (`urun_bolumleri`):
# dosya kurulumda bulunur ama sayfaları modül anahtarının düzeyi yetmedikçe açılmaz.
BOLUM_DUZEYI = {"kayit": 1, "egitim": 2, "stok": 2, "yemekhane": 2, "defter": 3, "muhasebe": 3, "gider": 3, "onmuhasebe": 3}
BOLUM_DUZEYI["satinalma"] = 3          # (21.12.2026)
BOLUM_DUZEYI["zimmet"] = 1             # (21.12.2026)
BOLUM_DUZEYI["yoklama"] = 2            # (21.12.2026)
BOLUM_DUZEYI["lucakarsi"] = 3          # V.1.2
BOLUM_DUZEYI["kredi"] = 3              # V.1.2
BOLUM_DUZEYI["yonetimtablo"] = 3       # V.1.2
BOLUM_DUZEYI["servis"] = 2             # V.1.2
# Ürün logoları (17.12.2026, araclar\okulist_logo_al.py): düzeyin logosu yalnız o ürünün ve üst ürünlerin kurulumuna girer – alt ürün
# paketinde üst ürünün markası bulunmaz (Analiz paketinde yalnız Analiz logosu). Sloganlı ana logo ve Analiz logosu her pakette.
URUN_LOGOLARI = {d: tuple(f"gorsel/okulist_{ad}_{z}.png" for z in ("acik", "koyu")) + tuple(f"simge_okulist_{d}.{u}" for u in ("ico", "png"))
                    + (("simge_360.ico", "simge_360.png") if d == 3 else ())       # ürün simgesi de (21.12.2026; simge_360 = Tam'ın eski adı)
                 for d, ad in ((1, "kayit"), (2, "kampus"), (3, "tam"))}


def ust_duzey_aktarimlar(bolum, klasor=None):
    """Bölüm dosyalarının üst düzeyde (koşulsuz, modül yüklenirken) içe aktardığı BAŞKA bölümler."""
    import ast
    kok = Path(klasor) if klasor else KLASOR
    sonuc = set()
    for d in BOLUMLER[bolum]:
        yol = kok / d
        if not yol.is_file():
            continue
        for n in ast.parse(yol.read_text(encoding="utf-8")).body:
            adlar = ([a.name.split(".")[0] for a in n.names] if isinstance(n, ast.Import)
                     else [(n.module or "").split(".")[0]] if isinstance(n, ast.ImportFrom) else [])
            sonuc |= {_MODUL_BOLUMU[a] for a in adlar if a in _MODUL_BOLUMU and _MODUL_BOLUMU[a] != bolum}
    return sonuc


def urun_bolumleri(duzey, klasor=None):
    """Ürünün (düzey 0–3) kurulumunda bulunan bölümler: düzeyi ≤ duzey olanlar + bunların üst düzey içe aktarma bağımlılıkları.
    Düzey 3 (Muhasebe) yalnız Okulist Tam'dadır: ortak dosyalardaki düzey 3 aktarımları alt pakette kesilir (araclar/duzey_kesim.py)."""
    kume = {b for b, d in BOLUM_DUZEYI.items() if d <= duzey}
    while True:
        ek = set().union(*(ust_duzey_aktarimlar(b, klasor) for b in kume)) - kume if kume else set()
        if duzey < 3:
            ek = {b for b in ek if BOLUM_DUZEYI[b] < 3}
        if not ek:
            return kume
        kume |= ek


def urun_dosyalari(dosyalar, duzey, klasor=None):
    """{kurulum yolu: kaynak} → bu ürünün kurulumuna giden alt küme: ürünün bölümleri dışındaki bölümlerin dosyaları ve verileri çıkar."""
    disari = [b for b in BOLUMLER if b not in urun_bolumleri(duzey, klasor)]
    cik = {d for b in disari for d in BOLUMLER[b] + BOLUM_VERILERI.get(b, ())}
    cik |= {d for duz, logolar in URUN_LOGOLARI.items() if duz > duzey for d in logolar}
    onek = tuple(d for d in cik if d.endswith("/"))
    return {y: k for y, k in dosyalar.items() if y not in cik and not (onek and y.startswith(onek))}


@lru_cache(maxsize=None)
def bolum_var(ad, klasor=None):
    """Bölümün bütün dosyaları program klasöründe mi? (Önbellekli: dosyalar program çalışırken değişmez.)"""
    kok = Path(klasor) if klasor else KLASOR
    return all((kok / d).exists() for d in BOLUMLER[ad])


def duzey3_var(klasor=None):
    """Kurulumda düzey 3 (Muhasebe) bölümlerinin dosyaları var mı? Hiçbiri yoksa (açık depodaki paket) Tam anahtarı Kampüs düzeyinde çalışır."""
    kok = Path(klasor) if klasor else KLASOR
    return any(all((kok / d).exists() for d in BOLUMLER[b]) for b, dz in BOLUM_DUZEYI.items() if dz == 3)      # tek artık dosya bölümü kurulu saydırmaz


def yarim_bolumler(klasor=None):
    """Dosyalarının bir kısmı olan, bir kısmı eksik bölümler: [(bölüm, [eksik dosyalar])]. Böyle bir bölüm kapalı sayılır; program
    bunu ana ekranda açıkça bildirir (dosyalar silinmiş / güncelleme yarım kalmış olabilir)."""
    kok = Path(klasor) if klasor else KLASOR
    sonuc = []
    for ad, dosyalar in BOLUMLER.items():
        eksik = [d for d in dosyalar if not (kok / d).exists()]
        if eksik and len(eksik) < len(dosyalar):
            sonuc.append((ad, eksik))
    return sonuc


@lru_cache(maxsize=None)
def dosya_bolumleri(yol):
    """Bir Python dosyasının içe aktardığı (import / from / __import__) ücretli modüllerin bölümleri – elle tutulan liste eskimesin diye
    kaynaktan okunur. Testlerin hangi bölümlere bağlı olduğunu derle.py ve açık kopya aracı buradan öğrenir."""
    import ast
    agac = ast.parse(Path(yol).read_text(encoding="utf-8"))
    bolum = set()
    for n in ast.walk(agac):
        if isinstance(n, ast.Import):
            adlar = [a.name.split(".")[0] for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            adlar = [(n.module or "").split(".")[0]]
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "__import__" and n.args and isinstance(n.args[0], ast.Constant):
            adlar = [str(n.args[0].value).split(".")[0]]
        else:
            continue
        bolum |= {_MODUL_BOLUMU[a] for a in adlar if a in _MODUL_BOLUMU}
    return frozenset(bolum)


def test_calisir(dosya, klasor=None):
    """Test dosyasının bağlı olduğu bölümler bu kurulumda var mı? (Ücretli modül içe aktarmayan test her zaman çalışır.)"""
    kok = Path(klasor) if klasor else KLASOR
    return all(bolum_var(b, klasor) for b in dosya_bolumleri(str(kok / dosya)))


def yukle(modul_adi):
    """Ücretli modülü yükler; bölümü yoksa None. Tam programda düz `import` ile aynı (aynı sırada, aynı modül nesnesi)."""
    bolum = _MODUL_BOLUMU[modul_adi]
    return importlib.import_module(modul_adi) if bolum_var(bolum) else None


class KapaliKayit:
    """Kayıt bölümü YOKKEN (yalnız açık kopyada) kayit_vt yerine geçen yer tutucu. Yalnız analiz tarafının dokunduğu birkaç adı yanıtlar:
    modül kapalı, izin yok. Bilinmeyen bir ada erişim AÇIK HATA verir (not 14.12.2026): tam programda yanlış dala düşen bir çağrı
    sessizce boş dönmesin, testte yakalansın."""
    ROLLER = {}

    def acik_mi(self, *a, **k):
        return False

    def izin(self, *a, **k):
        return False

    def ay_kapanisi_acik(self, *a, **k):
        return False

    def __getattr__(self, ad):
        raise AttributeError(f"Kayıt bölümü bu kurulumda yok (Okulist Analiz): kayit_vt.{ad} kullanılamaz.")

    def __bool__(self):
        return False


def kayit_vt():
    """Kayıt bölümü varsa kayit_vt modülü, yoksa KapaliKayit yer tutucusu (tam programda hiç oluşturulmaz)."""
    return importlib.import_module("kayit_vt") if bolum_var("kayit") else KapaliKayit()
