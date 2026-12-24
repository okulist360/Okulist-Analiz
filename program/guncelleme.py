"""Program güncelleme – mevcut veriler bozulmadan yeni sürüme yükseltme (istek 26.11.2026).

Akış
 1. Geliştirici `araclar/paket_guncelle.py` ile `Guncelleme_<sürüm>.zip` üretir (`paket_olustur`): yalnız program dosyaları ve
    `guncelleme.json` (sürüm, her dosyanın SHA-256 özeti). `veri\\`, `python\\`, `.venv\\` pakette OLAMAZ.
 2. Kullanıcı Ayarlar › Program güncelleme'de dosyayı seçer (yalnız programın kurulu olduğu bilgisayarda). `dogrula`: bütünlük,
    yol güvenliği, sürüm daha yeni mi. `hazirla`: `<kurulum>\\guncelleme_bekleyen\\` altına açar; o an hiçbir program dosyası değişmez.
 3. Program kapatılıp açılınca başlatıcı (pencere.py) sunucuyu başlatmadan `baslangicta_calistir` çağırır:
    a) `veri_yedegi`: veritabanlarının (SQLite yedekleme) ve belge / logo / görünüm / sertifika klasörlerinin tam kopyası
       → `veri\\surum_yedekleri\\<zaman>_<eski sürüm>\\` (son 3 kopya tutulur);
    b) değişecek ve silinecek program dosyalarının eski hâli → `<kurulum>\\onceki_surum\\`;
    c) yeni dosyalar yazılır; eski sürümde olup yenisinde olmayan program dosyaları silinir (yalnız `kurulu_dosyalar.json`'da
       kayıtlı olanlar – kullanıcının koyduğu bir dosyaya dokunulmaz);
    d) herhangi bir adımda hata olursa (b)'deki dosyalar geri konur; program eski sürümle açılır, sonuç Ayarlar'da yazar.
 4. Program açılınca veri tabanı yapısı gerekiyorsa numaralı adımlarla (`goc.py`) yükseltilir; her adım tek işlemdir.

`veri\\` klasörüne bu modül yalnız yedek kopya ve sonuç notu yazar; veritabanlarına yazmaz.
Elle kopyalanarak yapılan güncellemede de (3a) çalışır: başlatıcı sürümün değiştiğini görünce önce veri yedeği alır.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import zipfile
import zlib
from datetime import datetime
from pathlib import Path

KURULUM = Path(__file__).resolve().parent
TUR = "mali-analiz-guncelleme"
BICIM = 1
MANIFEST = "guncelleme.json"
IMZA = "guncelleme.imza"
# Güvenlik incelemesi (26.11.2026): paket, programı hazırlayanın özel anahtarıyla imzalanır (Ed25519, imza.py); program yalnız bu
# açık anahtarlardan biriyle imzalanmış paketi kurar. Özel anahtar geliştirici bilgisayarındadır (araclar\imza_anahtari.py).
ACIK_ANAHTARLAR = ["c724c195742a8bbece275dbcff1ec023e705f2837ab2975cdcb78faa2da697c3"]
WINDOWS_AYRILMIS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
ON_EK = "dosyalar/"
SURUM_DOSYASI = "surum.txt"
# Okulist ürünleri (15.12.2026): paket bir ürünün dosya kümesini taşır (manifest "duzey" + kurulumdaki urun.txt). Aynı sürümde daha üst
# ürünün paketi kurulabilir (bölüm EKLEME); kurulu üründen daha alt ürünün paketi reddedilir (kurulu bölümlerin dosyaları silinirdi).
URUN_DOSYASI = "urun.txt"
URUN_ADLARI = {0: "Okulist Analiz", 1: "Okulist Kayıt", 2: "Okulist Kampüs", 3: "Okulist Tam"}      # modul.URUN_ADLARI ile aynı (test)
# Ürün (Okulist, 14.12.2026): eski adlı ürünün paketlerinde (ESKI_URUN_ILETISI eski adları tanıtır) bu alan yoktur; sürüm numaraları
# Okulist'ten eski sayılır ve Okulist'e kurulmaz (eski 1.1 paketi Okulist 1.0'dan “yeni” görünmesin).
URUN = "Okulist"
ESKI_URUN_ILETISI = ("Bu paket programın eski adlı sürümüne (Gider Analizi ve Bütçe / 360° Okul Yönetimi) ait; Okulist'e kurulmaz. "
                     "Okulist güncelleme paketini programı hazırlayan kişiden isteyin.")
KURULU_LISTE = "kurulu_dosyalar.json"
BEKLEYEN = "guncelleme_bekleyen"
ONCEKI = "onceki_surum"
# V.1.1.5 (sınama K-12): aynı sürümde bölüm eklenince ondan önceki geri dönüş bilgisi silinmez, yeni onceki_surum içinde bu adla saklanır;
# bölüm ekleme geri alınınca yerine konur (asıl önceki sürüme dönüş imkânı korunur). TASINAN: taşıma sırasındaki geçici ad.
ALT_ONCEKI = "onceki_kurulum"
YONELME = {"Okulist Analiz": "'e", "Okulist Kayıt": "'a", "Okulist Kampüs": "'e", "Okulist Tam": "'a"}   # yönelme eki
TASINAN = "onceki_surum_tasinan"
GERI_AL_ISARETI = "geri_al_bekleyen"
KURULUM_SURUYOR = "kurulum_suruyor"     # dosyalar değiştirilirken var; süreç ölürse açılışta önce onceki_surum geri konur
SONUC = "guncelleme_sonucu.json"
SON_SURUM = "son_calisan_surum.txt"
YEDEK_KLASORU = "surum_yedekleri"
YEDEK_ADET = 3
VERITABANLARI = ("faturalar.db", "kayit.db")
VERI_KLASORLERI = ("belgeler", "logo", "gorunum")       # sertifika (özel anahtar) kopyalanmaz: güvenlik incelemesi 26.11.2026
YEDEK_EN_COK_GUN = 90         # güncelleme öncesi kopyalar en çok 90 gün (KVKK imha / hukuk incelemesi 26.11.2026)
VERI_DOSYALARI = ("tutar_ornekleri.json",)
SIFRE_AYARI = "giris_sifresi"          # veritabani.SIFRE_AYARI ile aynı (bu modül başlatıcıda tek başına çalışır; test eşitliği denetler)
# Pakette olamayacak yerler: kullanıcı verisi, Python çalışma ortamı, güncellemenin kendi çalışma klasörleri
YASAK_KOKLER = {"veri", "python", ".venv", BEKLEYEN, ONCEKI, TASINAN, "__pycache__", ".git"}
IZINLI_UZANTILAR = {".py", ".ps1", ".bat", ".txt", ".json", ".csv", ".html", ".js", ".css", ".png", ".ico", ".jpg", ".jpeg", ".svg",
                    ".toml", ".onnx", ".md", ".mp4", ".wav", ".pdf", ".ttf", ".woff2", ".lnk", ""}
EN_COK_DOSYA = 5000
EN_COK_BOYUT = 1500 * 1024 * 1024


class GuncellemeHatasi(Exception):
    """Kullanıcıya gösterilecek Türkçe açıklamayla."""


# Bozuk / yarım inmiş ZIP okunurken çıkan hatalar (CRC, sıkıştırma, yarım dosya, disk) – kullanıcıya İngilizce döküm değil Türkçe ileti
ZIP_HATALARI = (zipfile.BadZipFile, zlib.error, EOFError, OSError, NotImplementedError, RuntimeError)
BOZUK_PAKET_ILETISI = ("Paket dosyası okunamadı: ZIP bozuk ya da yarım inmiş olabilir. Paketi yeniden indirip tekrar deneyin. "
                       "Hiçbir şey değişmedi.")
DISK_DOLU_ILETISI = "Diskte yer kalmadı; güncelleme hazırlanamadı. Yer açıp paketi yeniden yükleyin. Hiçbir şey değişmedi."


def paket_hata_iletisi(e):
    """Paket okunurken çıkan hatanın kullanıcı iletisi: disk doluysa paket suçlanmaz (V.1.2, R-55)."""
    dolu = isinstance(e, OSError) and (getattr(e, "errno", None) == 28 or getattr(e, "winerror", None) in (39, 112))
    return DISK_DOLU_ILETISI if dolu else BOZUK_PAKET_ILETISI


# ------------------------------------------------------------------ sürüm
def surum_sayisi(s):
    """'1.2' / 'V.1.2' → (1, 2); okunamazsa (0). Eski tarihli numaralar ('2026.11.26.3', V.1.0 öncesi geliştirme sürümleri)
    (0, 2026, 11, 26, 3) döner: her V sürümünden eskidir."""
    try:
        m = str(s).strip()
        if m[:1] in "vV":
            m = m[1:].lstrip(".")
        t = tuple(int(x) for x in m.split("."))
        if not t:
            return (0,)
        return (0,) + t if t[0] >= 1000 else t
    except (TypeError, ValueError):
        return (0,)


def surum_goster(s):
    """Ekranda görünen biçim: '1.2' → 'V.1.2' (eski tarihli numara ve 'geliştirme' olduğu gibi kalır)."""
    t = surum_sayisi(s)
    return f"V.{str(s).strip().lstrip('vV').lstrip('.')}" if t != (0,) and t[0] != 0 else str(s)


def kurulu_surum(kurulum=KURULUM):
    try:
        return (Path(kurulum) / SURUM_DOSYASI).read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def kurulu_duzey(kurulum=KURULUM):
    """Kurulu ürünün düzeyi (0–3): urun.txt; yoksa (ürün paketinden önceki kurulum) bulunan bölüm dosyalarının en üst düzeyi."""
    try:
        d = int((Path(kurulum) / URUN_DOSYASI).read_text(encoding="utf-8").strip())
        if d in URUN_ADLARI:
            return d
    except (OSError, ValueError):
        pass
    import bolumler
    return max([bolumler.BOLUM_DUZEYI[b] for b, ds in bolumler.BOLUMLER.items() if any((Path(kurulum) / d).exists() for d in ds)] or [0])


def paket_duzeyi(manifest):
    """Paketin ürün düzeyi; ürün paketinden önceki (tek tam) paketlerde düzey yoktur – hepsini taşıdıkları için Tam (3) sayılır."""
    d = manifest.get("duzey", 3)
    return d if d in URUN_ADLARI else None


def surum_denetle(surum, kurulu, p_duzey, k_duzey):
    """Sürüm ve ürün kuralı; uymazsa GuncellemeHatasi. k_duzey None ise ürün kuralı uygulanmaz."""
    if k_duzey is not None and p_duzey < k_duzey:
        raise GuncellemeHatasi(f"Bu paket {URUN_ADLARI[p_duzey]} paketidir; bu bilgisayarda {URUN_ADLARI[k_duzey]} kurulu. Daha alt ürünün "
                               f"paketi kurulmaz (kurulu bölümlerin dosyaları silinirdi). {URUN_ADLARI[k_duzey]} güncelleme paketini "
                               "programı hazırlayan kişiden isteyin. Hiçbir şey değişmedi.")
    if kurulu and surum_sayisi(surum) <= surum_sayisi(kurulu):
        if surum_sayisi(surum) == surum_sayisi(kurulu):
            if k_duzey is not None and p_duzey > k_duzey:
                return                                     # aynı sürüm, daha üst ürün: bölüm ekleme
            raise GuncellemeHatasi(f"Bu sürüm ({surum}) zaten kurulu.")
        raise GuncellemeHatasi(f"Paket ({surum}) kurulu sürümden ({kurulu}) eski. Eski sürüme dönmek için “Önceki sürüme dön” "
                               "düğmesini kullanın; eski bir paket kurulmaz (eski program yeni veriyi bozmasın).")


def veri_klasoru(kurulum=KURULUM):
    return Path(os.environ.get("FATURA_VERI_KLASORU") or Path(kurulum) / "veri")


# ------------------------------------------------------------------ paket
def _ozet(veri):
    return hashlib.sha256(veri).hexdigest()


def _yol_guvenli(yol):
    """Paketteki göreli yol kurulum klasörünün içinde mi ve izinli bir yer mi?"""
    if not yol or "\\" in yol or yol.startswith("/") or ":" in yol:
        return False
    parcalar = yol.split("/")
    if any(p in ("", ".", "..") for p in parcalar):
        return False
    # Windows'ta “veri.”, “veri ” ve kısa adlar (VERI~1) aynı klasöre gider; ayrılmış adlar (CON, NUL…) aygıttır (güvenlik incelemesi)
    if any(p != p.rstrip(". ") or "~" in p or p.split(".")[0].lower() in WINDOWS_AYRILMIS for p in parcalar):
        return False
    if parcalar[0].lower() in YASAK_KOKLER or "__pycache__" in parcalar:
        return False
    if len(parcalar) == 1 and parcalar[0].lower() in (KURULU_LISTE, GERI_AL_ISARETI, KURULUM_SURUYOR, MANIFEST, IMZA):
        return False
    return Path(parcalar[-1]).suffix.lower() in IZINLI_UZANTILAR


def imza_gecerli(manifest_baytlari, imza_baytlari, anahtarlar=None):
    import imza
    return any(imza.dogrula(bytes.fromhex(a), manifest_baytlari, imza_baytlari or b"") for a in (anahtarlar or ACIK_ANAHTARLAR))


def paket_olustur(kaynaklar, surum, hedef, notlar="", gizli_anahtar=None, duzey=None):
    """kaynaklar: {göreli yol ('/' ile): kaynak dosya yolu}. Guncelleme zip'ini yazar, manifesti döndürür.
    duzey: ürün paketi (0 Analiz … 3 Tam) – manifeste ve kurulumun urun.txt dosyasına yazılır."""
    if surum_sayisi(surum) == (0,):
        raise GuncellemeHatasi(f"Sürüm numarası okunamadı: {surum!r}")
    kaynaklar = dict(kaynaklar)
    kaynaklar.pop(SURUM_DOSYASI, None)
    kaynaklar.pop(URUN_DOSYASI, None)
    dosyalar = {}
    hedef = Path(hedef)
    gecici = hedef.with_suffix(".yaziliyor")
    with zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for yol, kaynak in sorted(kaynaklar.items()):
            if not _yol_guvenli(yol):
                raise GuncellemeHatasi(f"Pakete konamayacak dosya: {yol}")
            icerik = Path(kaynak).read_bytes()
            dosyalar[yol] = _ozet(icerik)
            z.writestr(ON_EK + yol, icerik)
        icerik = (surum + "\n").encode("utf-8")
        dosyalar[SURUM_DOSYASI] = _ozet(icerik)
        z.writestr(ON_EK + SURUM_DOSYASI, icerik)
        if duzey is not None:
            icerik = f"{int(duzey)}\n".encode("utf-8")
            dosyalar[URUN_DOSYASI] = _ozet(icerik)
            z.writestr(ON_EK + URUN_DOSYASI, icerik)
        manifest = {"tur": TUR, "urun": URUN, "bicim": BICIM, "surum": surum, "tarih": datetime.now().isoformat(timespec="seconds"),
                    "notlar": notlar, "dosyalar": dosyalar}
        if duzey is not None:
            manifest["duzey"], manifest["urun_adi"] = int(duzey), URUN_ADLARI[int(duzey)]
        manifest_baytlari = json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8")
        z.writestr(MANIFEST, manifest_baytlari)
        if gizli_anahtar:
            import imza
            z.writestr(IMZA, imza.imzala(gizli_anahtar, manifest_baytlari))
    os.replace(gecici, hedef)
    return manifest


def dogrula(zip_dosyasi, kurulu=None, kurulu_duzeyi=None):
    """Paketi açmadan denetler; manifesti döndürür ya da GuncellemeHatasi. zip_dosyasi: yol ya da dosya benzeri nesne.
    kurulu_duzeyi: kurulu ürünün düzeyi (verilirse ürün kuralı uygulanır). Bozuk ZIP her zaman GuncellemeHatasi (Türkçe)."""
    try:
        return _dogrula(zip_dosyasi, kurulu, kurulu_duzeyi)
    except GuncellemeHatasi:
        raise
    except ZIP_HATALARI:
        raise GuncellemeHatasi(BOZUK_PAKET_ILETISI) from None


def _zip_ile_basliyor(zip_dosyasi):
    """Dosyanın ilk baytları ZIP yerel dosya başlığı mı (PK\\x03\\x04)? Yol ya da dosya benzeri nesne; okunamazsa False."""
    try:
        if hasattr(zip_dosyasi, "read"):
            yer = zip_dosyasi.tell()
            try:
                zip_dosyasi.seek(0)
                bas = zip_dosyasi.read(4)
            finally:
                zip_dosyasi.seek(yer)
        else:
            with open(zip_dosyasi, "rb") as d:
                bas = d.read(4)
        return bas == b"PK\x03\x04"
    except (OSError, ValueError, AttributeError):
        return False


def _dogrula(zip_dosyasi, kurulu, kurulu_duzeyi):
    try:
        z = zipfile.ZipFile(zip_dosyasi)
    except (zipfile.BadZipFile, OSError):
        # V.1.1.4 (sınama K-11): ZIP imzasıyla başlayan ama açılamayan dosya çoğunlukla yarım inmiştir – yanlış dosya sanılmasın
        if _zip_ile_basliyor(zip_dosyasi):
            raise GuncellemeHatasi(BOZUK_PAKET_ILETISI) from None
        raise GuncellemeHatasi("Dosya bir güncelleme paketi değil (ZIP açılamadı).")
    with z:
        try:
            manifest_baytlari = z.read(MANIFEST)
            manifest = json.loads(manifest_baytlari.decode("utf-8"))
        except (KeyError, ValueError, UnicodeDecodeError):
            raise GuncellemeHatasi("Dosya bir güncelleme paketi değil (guncelleme.json yok ya da bozuk). Tam kurulum paketini "
                                   "güncelleme olarak kullanmayın.")
        if not isinstance(manifest, dict) or manifest.get("tur") != TUR:
            raise GuncellemeHatasi("Dosya bu programın güncelleme paketi değil.")
        try:
            imza_baytlari = z.read(IMZA)
        except KeyError:
            imza_baytlari = None
        if not imza_gecerli(manifest_baytlari, imza_baytlari):
            raise GuncellemeHatasi("Paketin imzası yok ya da geçersiz: bu paket programı hazırlayan kişiden gelmemiş ya da "
                                   "değiştirilmiş olabilir. KURULMADI. Paketi yalnız programı hazırlayan kişiden, doğrudan isteyin.")
        if manifest.get("urun") != URUN:
            raise GuncellemeHatasi(ESKI_URUN_ILETISI)
        if manifest.get("bicim") != BICIM:
            raise GuncellemeHatasi("Güncelleme paketinin biçimi bu sürümle uyumlu değil; önce ara sürümü kurun.")
        surum, dosyalar = manifest.get("surum"), manifest.get("dosyalar")
        if surum_sayisi(surum) == (0,) or not isinstance(dosyalar, dict) or not dosyalar or paket_duzeyi(manifest) is None:
            raise GuncellemeHatasi("Güncelleme paketinin bilgileri eksik.")
        uyeler = [u for u in z.infolist() if not u.is_dir() and u.filename not in (MANIFEST, IMZA)]
        if len(uyeler) > EN_COK_DOSYA or sum(u.file_size for u in uyeler) > EN_COK_BOYUT:
            raise GuncellemeHatasi("Güncelleme paketi beklenenden çok büyük.")
        adlar = set()
        for u in uyeler:
            if not u.filename.startswith(ON_EK):
                raise GuncellemeHatasi(f"Pakette beklenmeyen dosya: {u.filename}")
            yol = u.filename[len(ON_EK):]
            if not _yol_guvenli(yol) or yol not in dosyalar:
                raise GuncellemeHatasi(f"Pakette izin verilmeyen dosya: {yol}")
            if _ozet(z.read(u)) != dosyalar[yol]:
                raise GuncellemeHatasi(f"Paket bozuk ya da değiştirilmiş: {yol} dosyasının özeti tutmuyor. Paketi yeniden indirin.")
            adlar.add(yol)
        if adlar != set(dosyalar):
            raise GuncellemeHatasi("Paket eksik: listede olan bazı dosyalar pakette yok.")
        for zorunlu in ("app.py", "pencere.py", "veritabani.py", SURUM_DOSYASI):
            if zorunlu not in adlar:
                raise GuncellemeHatasi(f"Paket eksik: {zorunlu} yok.")
    surum_denetle(surum, kurulu, paket_duzeyi(manifest), kurulu_duzeyi)
    return manifest


def hazirla(zip_dosyasi, kurulum=KURULUM):
    """Denetlenen paketi `guncelleme_bekleyen` klasörüne açar (program dosyalarına dokunmaz). Manifesti döndürür."""
    kurulum = Path(kurulum)
    manifest = dogrula(zip_dosyasi, kurulu_surum(kurulum), kurulu_duzey(kurulum))
    hedef, gecici = kurulum / BEKLEYEN, kurulum / (BEKLEYEN + ".yaziliyor")
    shutil.rmtree(gecici, ignore_errors=True)
    if hasattr(zip_dosyasi, "seek"):
        zip_dosyasi.seek(0)
    try:
        with zipfile.ZipFile(zip_dosyasi) as z:
            for yol in manifest["dosyalar"]:
                yer = gecici.joinpath(*yol.split("/"))
                yer.parent.mkdir(parents=True, exist_ok=True)
                yer.write_bytes(z.read(ON_EK + yol))
            (gecici / MANIFEST).write_bytes(z.read(MANIFEST))          # imzalı baytlar aynen: kurulurken imza yeniden denetlenir
            (gecici / IMZA).write_bytes(z.read(IMZA))
    except ZIP_HATALARI as e:
        shutil.rmtree(gecici, ignore_errors=True)
        raise GuncellemeHatasi(paket_hata_iletisi(e)) from None
    shutil.rmtree(hedef, ignore_errors=True)
    (kurulum / GERI_AL_ISARETI).unlink(missing_ok=True)
    _yeniden_adlandir(gecici, hedef)
    return manifest


def bekleyen(kurulum=KURULUM):
    """Kurulmayı bekleyen güncellemenin manifesti ya da None."""
    try:
        return json.loads((Path(kurulum) / BEKLEYEN / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def bekleyeni_iptal(kurulum=KURULUM):
    shutil.rmtree(Path(kurulum) / BEKLEYEN, ignore_errors=True)


# ------------------------------------------------------------------ veri yedeği
def salt_okunur_uri(yol):
    """Veri tabanı dosyasını SALT OKUNUR açmak için SQLite adresi (sürüm öncesi inceleme 28.11.2026).
    Önceden adres f"file:{yol}?mode=ro" diye elle kuruluyordu: klasör adında “#” varsa SQLite yolu orada kesip BAŞKA (boş) bir
    dosya açıyor, “%41” gibi bir parça harfe çevriliyordu – güncelleme öncesi veri yedeği sessizce boş kalıyordu. Burada yol
    kurallı biçimde (özel karakterler %xx ile) yazılır. Ağ yolu (\\\\sunucu\\paylaşım) SQLite'ın istediği dört eğik çizgili biçimde."""
    from urllib.parse import quote
    p = Path(yol)
    if not p.drive.startswith("\\\\"):
        p = p.resolve()                      # (ağ sürücüsü harfi burada ağ yoluna dönebilir)
    if p.drive.startswith("\\\\"):
        return "file://" + quote(p.as_posix(), safe="/") + "?mode=ro"
    return p.as_uri() + "?mode=ro"


def salt_okunur_baglan(yol, **secenekler):
    """sqlite3.connect(..., uri=True) – yalnız okuma; dosya yoksa OLUŞTURMAZ (sqlite3.OperationalError)."""
    return sqlite3.connect(salt_okunur_uri(yol), uri=True, **secenekler)


def _kopya_ozeti(c):
    """Kopyanın kaynağı tutup tutmadığını anlamak için: yapı sürümü, tablo / dizin sayısı ve her tablonun satır sayısı."""
    tablolar = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {"yapi": c.execute("PRAGMA user_version").fetchone()[0],
            "nesne": c.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0],
            "satir": {t: c.execute('SELECT COUNT(*) FROM "' + t.replace('"', '""') + '"').fetchone()[0] for t in tablolar}}


def veri_yapilari(veri):
    """Veritabanlarının yapı sürümleri {ad: user_version} (salt okunur açılır)."""
    sonuc = {}
    for ad in VERITABANLARI:
        yol = Path(veri) / ad
        if yol.exists():
            try:
                c = salt_okunur_baglan(yol)
                try:
                    sonuc[ad] = c.execute("PRAGMA user_version").fetchone()[0]
                finally:
                    c.close()
            except sqlite3.Error:
                sonuc[ad] = None
    return sonuc


def _boyut(yol):
    yol = Path(yol)
    if yol.is_file():
        return yol.stat().st_size
    return sum(p.stat().st_size for p in yol.rglob("*") if p.is_file()) if yol.is_dir() else 0


def veri_yedegi(veri, etiket):
    """Veritabanlarının ve dosya klasörlerinin tam kopyası; kopya klasörünü döndürür. Kopya alınamazsa GuncellemeHatasi."""
    veri = Path(veri)
    kaynaklar = [veri / a for a in VERITABANLARI + VERI_KLASORLERI + VERI_DOSYALARI if (veri / a).exists()]
    if not kaynaklar:
        return None
    gereken = sum(_boyut(k) for k in kaynaklar)
    kok = veri / YEDEK_KLASORU
    kok.mkdir(exist_ok=True)
    if shutil.disk_usage(kok).free < gereken * 1.2 + 50 * 1024 * 1024:
        raise GuncellemeHatasi(f"Diskte yer yok: güncelleme öncesi veri yedeği için yaklaşık {gereken // (1024 * 1024) + 1} MB gerekir.")
    temiz = "".join(ch if ch.isalnum() or ch in ".-" else "_" for ch in str(etiket or "ilk"))[:40]
    hedef = kok / f"{datetime.now():%Y%m%d_%H%M%S}_{temiz}"
    sira = 1
    while hedef.exists() or hedef.with_name(hedef.name + ".yaziliyor").exists():     # aynı saniyede ikinci kopya
        sira += 1
        hedef = kok / f"{datetime.now():%Y%m%d_%H%M%S}_{temiz}_{sira}"
    gecici = hedef.with_name(hedef.name + ".yaziliyor")
    shutil.rmtree(gecici, ignore_errors=True)
    gecici.mkdir(parents=True)
    try:
        for k in kaynaklar:
            if k.suffix == ".db":
                kaynak = salt_okunur_baglan(k, timeout=15)
                kopya = sqlite3.connect(gecici / k.name)
                try:
                    kaynak.execute("BEGIN")                 # özet ile kopya verinin AYNI anını görsün
                    asil = _kopya_ozeti(kaynak)
                    kaynak.backup(kopya)
                    if kopya.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                        raise GuncellemeHatasi(f"{k.name} kopyası denetimden geçmedi.")
                    # Kopya gerçekten bu veritabanının kopyası mı? (boş ya da eksik kopyayla güncellemeye devam edilmez)
                    # DİKKAT: kopyadan bilerek satır çıkaran bir iş (ör. gizli bir ayarın silinmesi) bu karşılaştırmadan SONRA yapılmalı.
                    if _kopya_ozeti(kopya) != asil or (k.stat().st_size > 0 and not asil["nesne"]):
                        raise GuncellemeHatasi(f"Güncelleme öncesi veri yedeği doğrulanamadı: {k.name} kopyası asıl veriyle aynı değil. "
                                               "Verileriniz korunsun diye güncelleme kurulmadı; program eski sürümle açıldı.")
                    if k.name == "faturalar.db":
                        # Karşılaştırmadan SONRA (güvenlik incelemesi 28.11.2026): giriş şifresinin özeti kopyaya girmez (yalnız KOPYADAN silinir; canlı
                        # veritabanına dokunulmaz). Kopya geri konursa program şifresiz açılır, şifre Ayarlar'dan yeniden konur.
                        try:
                            kopya.execute("DELETE FROM ayar WHERE anahtar = ?", [SIFRE_AYARI])
                            kopya.commit()
                            kopya.execute("VACUUM")          # silinen satır dosyanın boş sayfalarında da kalmasın
                        except sqlite3.OperationalError:
                            pass                             # ayar tablosu yok (çok eski / boş veritabanı): silinecek özet de yok
                        if kopya.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                            raise GuncellemeHatasi(f"{k.name} kopyası denetimden geçmedi.")
                finally:
                    kopya.close()
                    kaynak.close()
            elif k.is_dir():
                shutil.copytree(k, gecici / k.name)
            else:
                shutil.copy2(k, gecici / k.name)
        (gecici / "bilgi.json").write_text(json.dumps({"etiket": etiket, "zaman": datetime.now().isoformat(timespec="seconds"),
                                                       "yapi": veri_yapilari(veri)}, ensure_ascii=False), encoding="utf-8")
        _yeniden_adlandir(gecici, hedef)
    except GuncellemeHatasi:
        shutil.rmtree(gecici, ignore_errors=True)
        raise
    except (OSError, sqlite3.Error) as e:
        shutil.rmtree(gecici, ignore_errors=True)
        raise GuncellemeHatasi(f"Güncelleme öncesi veri yedeği alınamadı: {e}")
    yedekleri_buda(veri, koru=hedef)
    return hedef


def yedekleri_buda(veri, en_cok_gun=YEDEK_EN_COK_GUN, koru=None):
    """Güncelleme öncesi kopyalar: en çok YEDEK_ADET tane ve en çok en_cok_gun günlük. Sıralama klasör adına değil oluşturulma
    zamanına göredir (sabotaj incelemesi: “99999999_x” adlı sahte klasör gerçek kopyaları sildiremesin).
    Sürüm öncesi inceleme (28.11.2026): `koru` (az önce alınan kopya) HİÇBİR koşulda silinmez – bilgisayarın saati geri alınmışsa
    yeni kopya “en eski” görünüp hemen silinebiliyordu. Saat, eldeki en yeni kopyadan gerideyse yaş sınırı da uygulanmaz."""
    import time
    kok = Path(veri) / YEDEK_KLASORU
    if not kok.is_dir():
        return
    koru = Path(koru).resolve() if koru else None
    kopyalar = sorted((p for p in kok.iterdir() if p.is_dir() and not p.name.endswith(".yaziliyor") and p.resolve() != koru),
                      key=lambda p: p.stat().st_mtime)
    kalacak = YEDEK_ADET - (1 if koru else 0)
    simdi = time.time()
    saat_geride = any(p.stat().st_mtime > simdi + 86400 for p in kopyalar)
    sinir = simdi - en_cok_gun * 86400
    for i, p in enumerate(kopyalar):
        if i < len(kopyalar) - kalacak or (not saat_geride and p.stat().st_mtime < sinir):
            shutil.rmtree(p, ignore_errors=True)


def yedekleri_sil(veri):
    """Kişisel veri imhasında (KVKK) güncelleme öncesi kopyaların hepsi silinir: imha bütün kayıt ortamlarını kapsar. Yapı yükseltmesinden
    önce alınan veri tabanı kopyaları da (veri\\yedek_kayit\\yukseltme_oncesi_*, veri\\faturalar_yukseltme_oncesi_*) hemen silinir
    (karar 23.12.2026, R-33). Dönen: silinemeyen kopyaların adları (boş liste: hepsi silindi)."""
    veri, kalan = Path(veri), []
    kok = veri / YEDEK_KLASORU
    adaylar = list(kok.iterdir()) if kok.is_dir() else []
    adaylar += list((veri / "yedek_kayit").glob("yukseltme_oncesi_*")) + list(veri.glob("faturalar_yukseltme_oncesi_*"))
    for p in adaylar:
        try:
            shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
        except OSError:
            kalan.append(p.name)
    return kalan


def _yeniden_adlandir(kaynak, hedef, deneme=6):
    """Yeni yazılmış klasör adı değiştirilir; virüs tarayıcısı / dizin oluşturucu klasörü bir an tutuyorsa birkaç kez denenir."""
    import time
    for i in range(deneme):
        try:
            os.replace(kaynak, hedef)
            return
        except PermissionError:
            if i == deneme - 1:
                raise
            time.sleep(0.5)


def veri_yedekleri(veri):
    kok = Path(veri) / YEDEK_KLASORU
    if not kok.is_dir():
        return []
    return sorted((p for p in kok.iterdir() if p.is_dir() and not p.name.endswith(".yaziliyor")), reverse=True)


# ------------------------------------------------------------------ uygulama (başlatıcı)
def _liste_oku(yol):
    try:
        v = json.loads(Path(yol).read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _yaz_atomik(yer, icerik):
    yer.parent.mkdir(parents=True, exist_ok=True)
    gecici = yer.with_name(yer.name + ".yeni")
    gecici.write_bytes(icerik)
    _yeniden_adlandir(gecici, yer)          # virüs tarayıcısı dosyayı bir an tutuyorsa birkaç kez denenir (28.11.2026)


def _sonuc_yaz(veri, **bilgi):
    try:
        Path(veri).mkdir(exist_ok=True)
        bilgi["zaman"] = datetime.now().isoformat(timespec="seconds")
        (Path(veri) / SONUC).write_text(json.dumps(bilgi, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def son_sonuc(veri):
    return _liste_oku(Path(veri) / SONUC) or None


def _dosyalari_degistir(kurulum, kaynak_kok, yeni_liste, eski_liste, onceki):
    """kaynak_kok'taki yeni_liste dosyalarını kuruluma yazar; eski_liste'de olup yenide olmayanları siler. Değişen her dosyanın
    eski hâli önce `onceki` klasörüne konur. Hata olursa her şey geri alınır ve hata yeniden fırlatılır.
    Dosyalar değişirken kurulumda KURULUM_SURUYOR işareti durur (yazılımcı incelemesi 27.11.2026): süreç yarıda ölürse açılışta
    `_yarim_kurulumu_geri_al` önce eski dosyaları geri koyar; işaret varken `onceki` asla silinmez (yarı yeni dosyalar
    “eski” diye yedeklenip gerçek eski dosyalar kaybolmasın)."""
    isaret = kurulum / KURULUM_SURUYOR
    if isaret.exists():
        raise GuncellemeHatasi("Yarıda kalmış önceki kurulum geri alınamadı; yeni güncelleme kurulmadı (önceki sürüm dosyaları korunuyor).")
    silinecek = [y for y in eski_liste if y not in yeni_liste and _yol_guvenli(y)]
    dokunulan = list(yeni_liste) + silinecek
    shutil.rmtree(onceki, ignore_errors=True)
    onceki.mkdir(parents=True)
    vardi = {}
    for yol in dokunulan:
        yer = kurulum.joinpath(*yol.split("/"))
        vardi[yol] = yer.exists()
        if vardi[yol]:
            kopya = onceki / "dosyalar" / Path(*yol.split("/"))
            kopya.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(yer, kopya)
    (onceki / KURULU_LISTE).write_text(json.dumps(eski_liste, ensure_ascii=False), encoding="utf-8")
    (onceki / "vardi.json").write_text(json.dumps(vardi, ensure_ascii=False), encoding="utf-8")
    isaret.write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
    try:
        for yol in yeni_liste:
            _yaz_atomik(kurulum.joinpath(*yol.split("/")), (kaynak_kok / Path(*yol.split("/"))).read_bytes())
        for yol in silinecek:
            kurulum.joinpath(*yol.split("/")).unlink(missing_ok=True)
        _yaz_atomik(kurulum / KURULU_LISTE, json.dumps(yeni_liste, ensure_ascii=False).encode("utf-8"))
    except Exception:
        _onceki_geri_koy(kurulum, onceki)
        isaret.unlink(missing_ok=True)
        raise
    isaret.unlink(missing_ok=True)


def _yarim_kurulumu_geri_al(kurulum, veri, gunluk):
    """Önceki açılışta dosyalar değiştirilirken süreç öldü: eski dosyalar onceki_surum'dan geri konur, sonra işaret kalkar.
    Geri koyma da başarısız olursa işaret kalır (onceki_surum silinmez) ve istisna yukarı gider."""
    gunluk("Güncelleme: önceki kurulum yarıda kalmış – eski sürüm dosyaları geri konuyor")
    _onceki_geri_koy(kurulum, kurulum / ONCEKI)
    if (kurulum / TASINAN).is_dir():        # bölüm ekleme yarıda kaldı: saklanan önceki geri dönüş bilgisi yerine konur (K-12)
        shutil.rmtree(kurulum / ONCEKI, ignore_errors=True)
        (kurulum / TASINAN).rename(kurulum / ONCEKI)
    (kurulum / KURULUM_SURUYOR).unlink(missing_ok=True)
    _sonuc_yaz(veri, durum="hata", eski=kurulu_surum(kurulum), yeni=None,
               mesaj="Önceki güncelleme yarıda kalmıştı (program kurulum sırasında kapandı); eski sürüm dosyaları geri kondu. Veriler korundu.")


def _onceki_geri_koy(kurulum, onceki):
    vardi = _liste_oku(onceki / "vardi.json")
    for yol, var in vardi.items():
        yer = kurulum.joinpath(*yol.split("/"))
        if var:
            _yaz_atomik(yer, (onceki / "dosyalar" / Path(*yol.split("/"))).read_bytes())
        else:
            yer.unlink(missing_ok=True)
    eski_liste = _liste_oku(onceki / KURULU_LISTE)
    _yaz_atomik(kurulum / KURULU_LISTE, json.dumps(eski_liste, ensure_ascii=False).encode("utf-8"))


def _bekleyeni_uygula(kurulum, veri, gunluk):
    manifest = bekleyen(kurulum)
    kaynak = kurulum / BEKLEYEN
    eski = kurulu_surum(kurulum)
    if not manifest or manifest.get("tur") != TUR:
        bekleyeni_iptal(kurulum)
        return
    try:
        try:
            imzali = imza_gecerli((kaynak / MANIFEST).read_bytes(), (kaynak / IMZA).read_bytes())
        except OSError:
            imzali = False
        if not imzali:
            raise GuncellemeHatasi("Bekleyen güncellemenin imzası geçersiz (hazırlandıktan sonra değiştirilmiş olabilir); kurulmadı.")
        for yol, ozet in manifest["dosyalar"].items():             # açıldıktan sonra değişmiş / eksik dosya kurulmaz
            if not _yol_guvenli(yol) or _ozet((kaynak / Path(*yol.split("/"))).read_bytes()) != ozet:
                raise GuncellemeHatasi(f"Bekleyen güncellemede {yol} bozuk; güncelleme kurulmadı. Paketi yeniden seçin.")
        if manifest.get("urun") != URUN:
            raise GuncellemeHatasi(ESKI_URUN_ILETISI)
        k_duzey, p_duzey = kurulu_duzey(kurulum), paket_duzeyi(manifest)
        if p_duzey is None:
            raise GuncellemeHatasi("Bekleyen güncellemenin bilgileri eksik; kurulmadı.")
        try:
            surum_denetle(manifest["surum"], eski, p_duzey, k_duzey)
        except GuncellemeHatasi as e:
            raise GuncellemeHatasi(f"Bekleyen güncelleme kurulmadı: {e}")
        ekleme = bool(eski) and surum_sayisi(manifest["surum"]) == surum_sayisi(eski)
        gunluk(f"Güncelleme: {eski or '?'} → {manifest['surum']} – önce veri yedeği alınıyor")
        yedek = veri_yedegi(veri, f"{eski or 'ilk'}_oncesi")
        onceki = kurulum / ONCEKI
        eski_liste = _liste_oku(kurulum / KURULU_LISTE)
        yeni_liste = {y: o for y, o in manifest["dosyalar"].items()}
        tasinan = kurulum / TASINAN
        sakla = ekleme and (onceki / "bilgi.json").is_file() and (onceki / "vardi.json").is_file()
        if sakla:          # bölüm ekleme: önceki sürüme dönüş bilgisi korunur (K-12)
            shutil.rmtree(tasinan, ignore_errors=True)
            onceki.rename(tasinan)
        try:
            _dosyalari_degistir(kurulum, kaynak, yeni_liste, eski_liste, onceki)
        except Exception:
            if sakla and tasinan.is_dir():
                shutil.rmtree(onceki, ignore_errors=True)
                tasinan.rename(onceki)
            raise
        if sakla:
            tasinan.rename(onceki / ALT_ONCEKI)
        (onceki / "bilgi.json").write_text(json.dumps({"surum": eski, "yeni": manifest["surum"], "yapi": veri_yapilari(veri),
                                                       "zaman": datetime.now().isoformat(timespec="seconds")},
                                                      ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        mesaj = str(e) if isinstance(e, GuncellemeHatasi) else f"Güncelleme kurulamadı, program eski sürümle açıldı ({type(e).__name__}: {e})."
        gunluk(mesaj)
        _sonuc_yaz(veri, durum="hata", eski=eski, yeni=manifest.get("surum"), mesaj=mesaj)
        bekleyeni_iptal(kurulum)
        return
    bekleyeni_iptal(kurulum)
    if ekleme:
        _sonuc_yaz(veri, durum="tamam", eski=eski, yeni=manifest["surum"], yedek=str(yedek) if yedek else None,
                   mesaj=f"{URUN_ADLARI[p_duzey]} bölümlerinin dosyaları eklendi ({surum_goster(eski)}). Veriler korundu. Bölümler, "
                         "modül anahtarı Ayarlar'dan girilince açılır.")
        gunluk(f"Güncelleme tamam: {URUN_ADLARI[p_duzey]} dosyaları eklendi")
        return
    _sonuc_yaz(veri, durum="tamam", eski=eski, yeni=manifest["surum"], yedek=str(yedek) if yedek else None,
               mesaj=f"Program {surum_goster(eski) if eski else 'önceki sürüm'} → {surum_goster(manifest['surum'])} sürümüne güncellendi. Veriler korundu; güncelleme öncesi "
                     f"kopyası: {yedek}" if yedek else f"Program {surum_goster(manifest['surum'])} sürümüne güncellendi.")
    gunluk(f"Güncelleme tamam: {manifest['surum']}")


def geri_al_durumu(kurulum=KURULUM, veri=None):
    """'Önceki sürüme dön' yapılabilir mi? (yapılabilir, açıklama, önceki sürüm)"""
    kurulum = Path(kurulum)
    veri = Path(veri) if veri else veri_klasoru(kurulum)
    bilgi = _liste_oku(kurulum / ONCEKI / "bilgi.json")
    if not bilgi or not (kurulum / ONCEKI / "vardi.json").exists():
        return False, "Bu kurulumda geri dönülecek önceki sürüm yok.", None
    simdi = veri_yapilari(veri)
    degisen = [a for a, s in simdi.items() if s is not None and bilgi.get("yapi", {}).get(a) is not None and s > bilgi["yapi"][a]]
    if degisen:
        return (False, "Güncellemeden sonra veri tabanı yapısı yükseltildi; önceki sürüm bu veriyi açamaz. Önceki sürüme dönülmez "
                       "(veri korunur). Sorun varsa düzeltilmiş yeni bir güncelleme kurun.", bilgi.get("surum"))
    urun_ = _onceki_urun(kurulum, bilgi)
    if urun_:      # V.1.1.4 (sınama K-12): aynı sürümde bölüm eklemeden sonra geri dönüş, bölümleri kaldırıp önceki ürüne döner
        return (True, f"Önceki kurulum: {surum_goster(bilgi.get('surum'))} {urun_} – bölüm eklemeden önceki hâl. Dönüşte "
                      f"{URUN_ADLARI.get(kurulu_duzey(kurulum), 'eklenen')} bölümlerinin dosyaları kaldırılır, {urun_}{YONELME.get(urun_, '')} "
                      "dönülür (veri yapısı değişmedi; veri kaybı olmaz).", bilgi.get("surum"))
    return True, f"Önceki sürüm: {surum_goster(bilgi.get('surum')) if bilgi.get('surum') else '?'} (veri yapısı değişmedi; dönüşte veri kaybı olmaz).", bilgi.get("surum")


def _onceki_urun(kurulum, bilgi):
    """Önceki kurulum aynı sürümün alt ürünüyse (bölüm ekleme) onun adı, değilse None. Önceki ürün, saklanan urun.txt'den okunur;
    yoksa (ürün dosyasından önceki kurulum) bilinmez ve None döner."""
    if not bilgi.get("surum") or bilgi.get("surum") != bilgi.get("yeni"):
        return None
    try:
        d = int((Path(kurulum) / ONCEKI / "dosyalar" / URUN_DOSYASI).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    return URUN_ADLARI.get(d) if d != kurulu_duzey(kurulum) else None


def geri_al_iste(kurulum=KURULUM, veri=None):
    tamam, aciklama, _ = geri_al_durumu(kurulum, veri)
    if not tamam:
        raise GuncellemeHatasi(aciklama)
    bekleyeni_iptal(kurulum)
    (Path(kurulum) / GERI_AL_ISARETI).write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")


def _geri_al(kurulum, veri, gunluk):
    # V.1.2 (R-32): işaret dönüş bitince kalkar; süreç yarıda kesilirse sonraki açılış dönüşü baştan tamamlar (eski dosyalar onceki_surum'da durur)
    tamam, aciklama, eski = geri_al_durumu(kurulum, veri)
    yeni = kurulu_surum(kurulum)
    urun_ = _onceki_urun(kurulum, _liste_oku(kurulum / ONCEKI / "bilgi.json") or {})
    kaldirilan = URUN_ADLARI.get(kurulu_duzey(kurulum), "Eklenen")
    if not tamam:
        (kurulum / GERI_AL_ISARETI).unlink(missing_ok=True)
        _sonuc_yaz(veri, durum="hata", eski=yeni, yeni=eski, mesaj=aciklama)
        return
    try:
        veri_yedegi(veri, f"{yeni or '?'}_geri_donus_oncesi")
        _onceki_geri_koy(kurulum, kurulum / ONCEKI)
    except Exception as e:
        _sonuc_yaz(veri, durum="hata", eski=yeni, yeni=eski, mesaj=f"Önceki sürüme dönülemedi: {e}. Program yeniden açılınca bir kez daha denenir.")
        return
    (kurulum / GERI_AL_ISARETI).unlink(missing_ok=True)
    alt = kurulum / ONCEKI / ALT_ONCEKI
    if alt.is_dir():          # bölüm eklemeden önceki geri dönüş bilgisi yerine konur (K-12)
        tasinan = kurulum / TASINAN
        shutil.rmtree(tasinan, ignore_errors=True)
        alt.rename(tasinan)
        shutil.rmtree(kurulum / ONCEKI, ignore_errors=True)
        tasinan.rename(kurulum / ONCEKI)
    else:
        shutil.rmtree(kurulum / ONCEKI, ignore_errors=True)
    _sonuc_yaz(veri, durum="tamam", eski=yeni, yeni=eski,
               mesaj=(f"{kaldirilan} bölümleri kaldırıldı, {urun_}{YONELME.get(urun_, '')} dönüldü ({surum_goster(eski)}). Veriler korundu."
                      if urun_ else f"Önceki sürüme ({surum_goster(eski) if eski else '?'}) dönüldü. Veriler korundu."))
    gunluk(f"Önceki sürüme dönüldü: {eski}")


def baslangicta_calistir(kurulum=KURULUM, veri=None, gunluk=lambda m: None):
    """Başlatıcı, SUNUCU BAŞLAMADAN önce çağırır. Hiçbir durumda istisna fırlatmaz (program her koşulda açılır)."""
    kurulum = Path(kurulum)
    veri = Path(veri) if veri else veri_klasoru(kurulum)
    try:
        if (kurulum / KURULUM_SURUYOR).exists():
            _yarim_kurulumu_geri_al(kurulum, veri, gunluk)
        if (kurulum / GERI_AL_ISARETI).exists():
            _geri_al(kurulum, veri, gunluk)
        elif (kurulum / BEKLEYEN).is_dir():
            _bekleyeni_uygula(kurulum, veri, gunluk)
        simdi = kurulu_surum(kurulum)
        son = None
        try:
            son = (veri / SON_SURUM).read_text(encoding="utf-8").strip() or None
        except OSError:
            pass
        # Elle kopyalanarak yapılan güncelleme: sürüm değiştiyse program açılmadan veri yedeği (veritabanı varsa)
        if simdi and son and son != simdi and not son_sonuc_yeni(veri):
            try:
                veri_yedegi(veri, f"{son}_oncesi")
            except GuncellemeHatasi as e:
                gunluk(str(e))
        if simdi and simdi != son and veri.is_dir():
            (veri / SON_SURUM).write_text(simdi, encoding="utf-8")
    except Exception as e:      # başlatıcı asla durmasın
        gunluk(f"Güncelleme denetimi: {type(e).__name__}: {e}")


def son_sonuc_yeni(veri, saniye=120):
    """Son birkaç dakika içinde güncelleme / geri dönüş yapıldı mı (o zaman yedek zaten alındı)?"""
    s = son_sonuc(veri)
    if not s or s.get("durum") != "tamam":
        return False
    try:
        return (datetime.now() - datetime.fromisoformat(s["zaman"])).total_seconds() < saniye
    except (KeyError, ValueError):
        return False
