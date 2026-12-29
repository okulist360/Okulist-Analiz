"""“Örnek okulla gez” (Okulist Analiz; V.1.2). Tüm hakları Dijital Eğitim'e aittir.

Boş programı ilk açan kişi hayali bir okulun verisiyle (ornek_veri.py) analiz sayfalarını gezer. Yalıtım kuralları:
- Örnek veri AYRI bir veritabanındadır: bilgisayarın geçici klasöründe, oturuma özel bir klasör. Programın “veri” klasöründe hiçbir şey
  yazılmaz; yedeğe girmez. Her girişte yeni klasör kurulur, çıkışta silinir (kilitli dosya kalırsa program kapanırken / sonraki girişte).
- Hangi veritabanının açılacağını veritabani.baglan her çağrıda buradan sorar (`etkin_yol`). app.py her çalıştırmanın başında `gercege_don()`
  der: lisans, giriş, yetki ve görünüm HER ZAMAN gerçek veriyle denetlenir; ancak girişten sonra `ornege_gec()` ile örnek veriye geçilir.
  Örnek kip giriş yapmış oturumun işaretidir; yetki vermez, çıkışta ve hareketsizlik kilidinde oturum bilgisiyle birlikte silinir.
- İşareti duran ama verisi silinmiş oturum (başka pencereden çıkılmış) işleme devam etmez: oturumdaki seçimler silinir, sayfa yenilenir –
  örnek ekrandaki bir düğme gerçek veriye uygulanmasın.
- İndirilen dosyaların adında ve içinde “ÖRNEK” yazar (`indirme_yamasi`).
"""
import atexit
import contextlib
import io
import itertools
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

import veritabani as vt

ANAHTAR = "_ornek_okul"                 # oturum anahtarı: örneğin numarası (rastgele)
ISARET = "ornek_okul"                   # örnek veritabanının ayar tablosundaki işareti (vt.yedekle bu veritabanını yedeklemez)
KLASOR_ONEKI = "okulist_ornek_"
SERIT = "Örnek veri – hayali okul. Burada yaptıklarınız çıkınca silinir. Kendi verinize dönmek için: Örnekten çık"
DOSYA_ONEKI = "ÖRNEK_"
DOSYA_BASLIGI = "ÖRNEK VERİ – hayali okul"
KAPALI = ("Bu sayfa örnek okulda kapalıdır: örnek gezinti yalnız harcama, bütçe ve veri sayfalarını kapsar. Kullanmak için yukarıdaki "
          "**Örnekten çık** düğmesine basın.")
KAPALI_NEDEN = {
    "yukle": "Fatura yükleme örnek okulda kapalıdır: burada yüklenen faturalar çıkışta silinirdi. Kendi faturalarınız için yukarıdaki "
             "**Örnekten çık** düğmesine basın, sonra **Fatura yükle**'yi açın.",
    "merkez": "Şube raporu örnek okulda kapalıdır: hayali veriden rapor dosyası üretilmez. Kendi verinizle kullanmak için yukarıdaki "
              "**Örnekten çık** düğmesine basın.",
    "ayarlar": "Ayarlar örnek okulda kapalıdır: şifre, yedek ve kurallar yalnız kendi verinizle değiştirilir. Bunun için yukarıdaki "
               "**Örnekten çık** düğmesine basın.",
}
ACIK_SAYFALAR = {"ana", "harcama", "firma", "satis", "sabit", "faturalar", "kalemler", "ikazlar", "takip", "personel", "butce", "kayitucreti", "sozlesmetakvimi",
                 "kurum", "gruplar", "yardim", "arama", "fatura_ayrinti"}
# Girişte ve çıkışta oturumda kalanlar: yalnız giriş ve görünüm bilgisi (seçimler, süzgeçler, üretilmiş dosyalar silinir)
KORUNAN = ("giris_tamam", "giris_anahtari", "giris_cerezi", "giris_iste", "kullanici", "kullanici_anahtari", "kullanici_cerezi", "oturum_sozlugu",
           "kilit_islendi", "myp_ertele", "kayit_sayfalar")
OMUR = 4 * 3600                         # sn: bu süre dokunulmayan örnek, yeni örnek kurulurken silinir

_KAYIT = {}                             # numara → {"yol": örnek veritabanı, "son": son kullanım}
_BEKLEYEN = set()                       # silinirken dosyası hâlâ açık olan klasörler: sonraki sayfa çiziminde yeniden denenir
_KILIT = threading.RLock()
_TEMIZLENDI = False                     # açılış temizliği süreç başına bir kez
_SIRA = itertools.count(1)
_IS = threading.local()                 # .gercek: bu çalıştırma gerçek veriyle; .yol: with icinde(yol)


# ---------------------------------------------------------------- hangi veritabanı
def _oturum():
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return st.session_state if get_script_run_ctx(suppress_warning=True) else None
    except Exception:
        return None


def _numara():
    o = _oturum()
    return o.get(ANAHTAR) if o is not None else None


def etkin_yol():
    """Örnek kipteyken örnek veritabanının yolu, değilse None (veritabani.baglan sorar)."""
    if getattr(_IS, "yol", None):
        return _IS.yol
    if getattr(_IS, "gercek", False):
        return None
    n = _numara()
    k = _KAYIT.get(n)
    if n and not k:          # örneği silinmiş oturum: gerçek veriye düşmez, işlem durur (app.py sonraki çalıştırmada oturumu temizler)
        raise sqlite3.OperationalError("örnek okul kapatıldı")
    return k["yol"] if k else None


vt.ORNEK_YOLU = etkin_yol


@contextlib.contextmanager
def icinde(yol):
    """Bu iş parçacığında, blok boyunca verilen örnek veritabanı açılır (kurulum ve indirme dosyası üretimi)."""
    onceki = getattr(_IS, "yol", None)
    _IS.yol = yol
    try:
        yield
    finally:
        _IS.yol = onceki


def _calisiyor(pid):
    """Süreç çalışıyor mu? Anlaşılamazsa True (klasöre dokunulmaz; bir gün sonra süreden silinir)."""
    if os.name != "nt":
        return True
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype, k.OpenProcess.argtypes = ctypes.c_void_p, [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    k.GetExitCodeProcess.argtypes, k.CloseHandle.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)], [ctypes.c_void_p]
    s = k.OpenProcess(0x1000, 0, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not s:
        return ctypes.get_last_error() != 87          # 87: böyle bir süreç yok
    try:
        kod = ctypes.c_uint32()
        return not k.GetExitCodeProcess(s, ctypes.byref(kod)) or kod.value == 259          # 259: sürüyor
    finally:
        k.CloseHandle(s)


def acilista_temizle():
    """Program açılışında bir kez: çöken / kapatılmadan sonlanan programın örnek klasörleri. Adında yazan süreç hâlâ çalışıyorsa dokunulmaz."""
    acik = {k["yol"].parent for k in _KAYIT.values()}
    for p in Path(tempfile.gettempdir()).glob(KLASOR_ONEKI + "*"):
        m = re.match(rf"{KLASOR_ONEKI}(\d+)_", p.name)
        try:
            if m and p.is_dir() and p not in acik and (int(m[1]) == os.getpid() or not _calisiyor(int(m[1]))):
                _klasoru_sil(p)
        except OSError:
            pass


def gercege_don():
    """Çalıştırmanın başı: giriş ve yetki denetimi gerçek veriyle."""
    global _TEMIZLENDI
    if not _TEMIZLENDI:
        _TEMIZLENDI = True
        acilista_temizle()
    _IS.gercek, _IS.yol = True, None
    for klasor in list(_BEKLEYEN):
        _klasoru_sil(klasor)


def ornege_gec():
    """Girişten sonra çağrılır; bundan sonra veritabanını oturumun işareti belirler. Dönen: örnek kipte mi."""
    _IS.gercek = False
    k = _KAYIT.get(_numara())
    if k:
        k["son"] = time.time()
    return bool(k)


def isaret_bosta():
    """Oturumun işareti var ama örneği silinmiş (başka pencereden çıkılmış ya da süresi dolmuş)."""
    n = _numara()
    return bool(n) and n not in _KAYIT


def gecerli(numara):
    return bool(numara) and numara in _KAYIT


# ---------------------------------------------------------------- kurma, giriş, çıkış
def kur(bugun=None):
    """Yeni örnek veritabanı kurar. Dönen: numarası. Hata olursa yarım klasör silinir."""
    import ornek_veri
    _eskileri_sil()
    klasor = Path(tempfile.mkdtemp(prefix=f"{KLASOR_ONEKI}{os.getpid()}_"))
    yol, numara = klasor / "faturalar.db", secrets.token_urlsafe(12)
    try:
        con = sqlite3.connect(yol)
        try:
            con.executescript(vt.SEMA)
            con.execute(f"PRAGMA user_version = {vt.SURUM}")
            vt.ayar_yaz(con, ISARET, "1")
            con.commit()
            vt._baslangic_verileri(con)
            __import__("demirbas").gecisleri_yaz(con)          # faturasız kurulum gibi: kural baştan geçerli
        finally:
            con.close()
        with icinde(yol):
            con = vt.baglan()
            try:
                ornek_veri.doldur(con, bugun)
                # ekran önbelleği veri sürümüne bağlı: örneğin sürümü gerçek veriyle ve önceki örneklerle hiç çakışmasın
                vt.ayar_yaz(con, "veri_surumu", str(next(_SIRA) * 10 ** 9))
                con.commit()
            finally:
                con.close()
    except BaseException:
        shutil.rmtree(klasor, ignore_errors=True)
        raise
    with _KILIT:
        _KAYIT[numara] = {"yol": yol, "son": time.time()}
    return numara


def sil(numara):
    with _KILIT:
        k = _KAYIT.pop(numara, None)
    if k:
        _klasoru_sil(k["yol"].parent)


def _klasoru_sil(klasor):
    if klasor.name.startswith(KLASOR_ONEKI):          # yalnız bu modülün kurduğu klasör
        shutil.rmtree(klasor, ignore_errors=True)
        (_BEKLEYEN.add if klasor.exists() else _BEKLEYEN.discard)(klasor)


def _eskileri_sil():
    """Unutulmuş örnekler (OMUR'dan eski) ve önceki çalıştırmalardan kalmış klasörler (bir günden eski)."""
    simdi = time.time()
    for n in [n for n, k in list(_KAYIT.items()) if simdi - k["son"] > OMUR]:
        sil(n)
    acik = {k["yol"].parent for k in _KAYIT.values()}
    for p in Path(tempfile.gettempdir()).glob(KLASOR_ONEKI + "*"):
        try:
            if p.is_dir() and p not in acik and simdi - p.stat().st_mtime > 86400:
                _klasoru_sil(p)
        except OSError:
            pass


@atexit.register
def _kapanista_sil():
    for n in list(_KAYIT):
        sil(n)
    for klasor in list(_BEKLEYEN):
        _klasoru_sil(klasor)


def oturumu_sadelestir(durum):
    """Oturumdan giriş ve görünüm dışındaki her şeyi siler (önceki verinin seçimi öbür veride kullanılmasın)."""
    for a in [a for a in durum if a not in KORUNAN and not str(a).startswith("_tema")]:
        del durum[a]


def gir(durum):
    """Örnek okula girer (her girişte temiz veri)."""
    numara = kur()
    eski = durum.get(ANAHTAR)
    oturumu_sadelestir(durum)
    durum[ANAHTAR] = numara
    if eski:
        sil(eski)


def cik(durum):
    """Örnekten çıkar; örnek veri silinir."""
    numara = durum.get(ANAHTAR)
    oturumu_sadelestir(durum)
    if numara:
        sil(numara)


# ---------------------------------------------------------------- ekran
SERIT_CSS = """<style>
.st-key-ornek_serit { position: sticky; top: 0; z-index: 990; background: #b45309; border-radius: .5rem; padding: .5rem .9rem; margin-bottom: .6rem;
  box-shadow: 0 2px 6px rgba(0,0,0,.25); }
[data-testid="stLayoutWrapper"]:has(> .st-key-ornek_serit) { position: sticky; top: 0; z-index: 990; }
.st-key-ornek_serit p { color: #ffffff !important; font-weight: 600; margin: 0; }
.st-key-ornek_serit button, .st-key-ornek_serit button p { background: #ffffff !important; color: #7c2d12 !important; font-weight: 700; }
</style>"""


def serit(dugme=True):
    """Her sayfanın üstündeki kapatılamayan şerit. Dönen: “Örnekten çık”a basıldı mı."""
    import streamlit as st
    st.html(SERIT_CSS)
    with st.container(key="ornek_serit"):
        c1, c2 = st.columns([5, 1.3], vertical_alignment="center") if dugme else (st, None)
        c1.markdown(SERIT if dugme else SERIT.split(".")[0] + ".")
        return bool(c2 and c2.button("Örnekten çık", key="ornek_cik", width="stretch"))


def gir_dugmesi(anahtar, tur="secondary"):
    """“Örnek okulla gez” düğmesi; basılınca örnek kurulur. Dönen: girildi mi (çağıran ana sayfaya geçer)."""
    import streamlit as st
    if not st.button("Örnek okulla gez", type=tur, icon=":material/travel_explore:", key=anahtar,
                     help="Hayali bir okulun faturalarıyla açılır. Kendi verinize dokunmaz; istediğiniz an tek düğmeyle çıkarsınız."):
        return False
    try:
        with st.spinner("Örnek okul hazırlanıyor…"):
            gir(st.session_state)
        return True
    except (OSError, sqlite3.Error) as e:
        import sys
        print(f"örnek okul kurulamadı: {e}", file=sys.stderr)
        st.error("Örnek okul hazırlanamadı: bilgisayarın geçici klasörüne yazılamadı. Diskte yer açıp yeniden deneyin. Kendi veriniz değişmedi.")
        return False


# ---------------------------------------------------------------- indirilen dosyalar
def dosya_adi(ad):
    ad = str(ad or "dosya")
    return ad if "ÖRNEK" in ad else DOSYA_ONEKI + ad


def isaretle(veri, ad):
    """İndirilen dosyanın içine “ÖRNEK VERİ” başlığı koyar (Excel: her sayfanın ilk satırı; HTML: sayfa başlığı ve üst satır). Öbür
    türlerde yalnız dosya adı değişir."""
    uzanti = Path(str(ad or "")).suffix.lower()
    if isinstance(veri, str):
        veri = veri.encode("utf-8")
    if hasattr(veri, "getvalue"):
        veri = veri.getvalue()
    if uzanti == ".xlsx":
        from openpyxl import load_workbook
        from openpyxl.styles import Font
        k = load_workbook(io.BytesIO(veri))
        for ws in k.worksheets:
            suzgec, donuk = ws.auto_filter.ref, ws.freeze_panes
            ws.insert_rows(1)
            ws["A1"] = DOSYA_BASLIGI
            ws["A1"].font = Font(bold=True, color="B45309")
            if suzgec:
                ws.auto_filter.ref = re.sub(r"\d+", lambda m: str(int(m.group()) + 1), suzgec)
            if donuk:
                ws.freeze_panes = re.sub(r"\d+", lambda m: str(int(m.group()) + 1), donuk)
        k.properties.creator = "Okulist"
        t = io.BytesIO()
        k.save(t)
        return t.getvalue()
    if uzanti in (".html", ".htm"):
        m = bytes(veri).decode("utf-8", "replace")
        m = re.sub(r"(<title[^>]*>)", lambda x: x.group(1) + "ÖRNEK – ", m, count=1, flags=re.I)
        kutu = (f'<div style="background:#b45309;color:#fff;font:600 14px sans-serif;padding:6px 12px">{DOSYA_BASLIGI}</div>')
        yeni = re.sub(r"(<body[^>]*>)", lambda x: x.group(1) + kutu, m, count=1, flags=re.I)
        return (yeni if yeni != m else kutu + m).encode("utf-8")
    return veri


def indirme_yamasi():
    """st.download_button örnek kipte dosyayı “ÖRNEK” adıyla ve başlığıyla verir; örnek kip dışında çağrı aynen geçer. Bir kez uygulanır.
    Dosya tıklanınca başka iş parçacığında üretilebilir: örnek veritabanı üretim boyunca açıkça belirtilir."""
    import streamlit as st
    from streamlit.delta_generator import DeltaGenerator
    if getattr(DeltaGenerator, "_ornek_yamali", False):
        return
    asil = DeltaGenerator.download_button

    def download_button(self, label, data, file_name=None, *a, **k):
        yol = etkin_yol()
        if yol is None:
            return asil(self, label, data, file_name, *a, **k)

        def uret():
            with icinde(yol):
                return isaretle(data() if callable(data) else data, file_name)
        return asil(self, label, uret, dosya_adi(file_name), *a, **k)
    DeltaGenerator.download_button = download_button
    st.download_button = st._main.download_button
    DeltaGenerator._ornek_yamali = True
