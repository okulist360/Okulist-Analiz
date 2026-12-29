"""Görünüm: tema CSS'i, ana sayfa kartları ve arka plan (hazır desenler ya da kullanıcının kendi görseli).

Hazır desenler kodda üretilen küçük SVG'lerdir (telif yok, dosya yok). Kullanıcının görseli
'veri/gorunum' klasörüne küçültülmüş JPEG olarak kaydedilir ve yalnız bu bilgisayarda gösterilir.
Seçimler ayar tablosunda tutulur (yedeğin "ayarlar" bölümüne girer; görsel dosyası yedeğe girmez).
"""

import base64
import html
import io
import shutil
from pathlib import Path

import veritabani as vt

LACIVERT = "#1F4E79"

AYAR_DESEN = "gorunum_arka_plan"
AYAR_YOGUNLUK = "gorunum_yogunluk"
AYAR_SAYDAMLIK = "gorunum_saydamlik"
# Okulist modülleri açıkken ayrı arka plan (istek, 22.11.2026: Dünya görseli, saydamlık %10; 23.11.2026: belirginlik %20;
# 25.11.2026: belirginlik %100)
AYAR_MODUL_DESEN = "gorunum_modul_arka_plan"
AYAR_MODUL_YOGUNLUK = "gorunum_modul_yogunluk"
AYAR_MODUL_SAYDAMLIK = "gorunum_modul_saydamlik"
AYARLAR = [AYAR_DESEN, AYAR_YOGUNLUK, AYAR_SAYDAMLIK, AYAR_MODUL_DESEN, AYAR_MODUL_YOGUNLUK, AYAR_MODUL_SAYDAMLIK]

YOK, KENDI = "yok", "kendi"
# Programla gelen hazır görseller (sablon klasöründe; küçültülmüş JPEG)
# Hazır görseller program\static altındadır; Streamlit'in statik sunumu açıkken (pencere.py --server.enableStaticServing) tarayıcı
# görseli bir kez indirip önbellekte tutar. Kapalıysa (eski başlatıcı) görsel eskisi gibi sayfaya gömülür.
HAZIR_GORSELLER = {"dunya": Path(__file__).resolve().parent / "static" / "arka_plan_dunya.jpg"}
DESEN_ADLARI = {
    YOK: "Yok",
    "noktalar": "Hafif noktalar",
    "kagit": "Kâğıt dokusu",
    "cizgiler": "İnce çizgiler (defter)",
    "geometrik": "Geometrik",
    "gecis": "Yumuşak renk geçişi",
    "dunya": "Dünya ve Ay (görsel)",
    KENDI: "Kendi görselim",
}
VARSAYILAN_DESEN = "geometrik"    # karar 22.11.2026: Okulist Analiz kipinde geometrik, saydamlık %10
VARSAYILAN_YOGUNLUK = 20          # % görünürlük (karar 23.11.2026: Okulist Analiz kipinde %20)
EN_AZ_YOGUNLUK, EN_COK_YOGUNLUK = 5, 100
VARSAYILAN_SAYDAMLIK = 10         # % – çalışma sayfasının (içeriğin durduğu beyaz zeminin) saydamlığı
EN_AZ_SAYDAMLIK, EN_COK_SAYDAMLIK = 0, 70
MODUL_VARSAYILAN = {"desen": "dunya", "yogunluk": 100, "saydamlik": 10}     # karar 25.11.2026: modüllü kipte belirginlik %100

KENDI_TURLER = ["png", "jpg", "jpeg", "webp"]
EN_BUYUK_BAYT = 5 * 1024 * 1024   # yüklenen görsel en çok 5 MB
KENDI_EN_BUYUK_KENAR = 1600       # kaydedilen görsel bu boyuta küçültülür (sayfa hızlı kalsın)
KENDI_DOSYA = "arka_plan.jpg"

_SVG = "<svg xmlns='http://www.w3.org/2000/svg' {}>{}</svg>"
# desen -> (svg, background-size, background-repeat)
_DESENLER = {
    "noktalar": (_SVG.format("width='22' height='22'", f"<circle cx='11' cy='11' r='1.7' fill='{LACIVERT}'/>"),
                 "22px 22px", "repeat"),
    "kagit": (_SVG.format(
        "width='240' height='240'",
        "<filter id='k' x='0' y='0' width='100%' height='100%'>"
        "<feTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='3' stitchTiles='stitch'/>"
        "<feColorMatrix type='matrix' values='0 0 0 0 0.35  0 0 0 0 0.30  0 0 0 0 0.22  0 0 0 0.9 0'/>"
        "</filter><rect width='240' height='240' fill='#E9E1CC'/>"
        "<rect width='240' height='240' filter='url(#k)' opacity='0.55'/>"),
        "240px 240px", "repeat"),
    "cizgiler": (_SVG.format("width='32' height='32'",
                             f"<line x1='0' y1='31.5' x2='32' y2='31.5' stroke='{LACIVERT}' stroke-width='1'/>"),
                 "32px 32px", "repeat"),
    "geometrik": (_SVG.format(
        "width='56' height='48'",
        f"<path d='M28 0 L56 24 L28 48 L0 24 Z' fill='none' stroke='{LACIVERT}' stroke-width='1'/>"
        f"<circle cx='28' cy='24' r='2' fill='{LACIVERT}'/>"),
        "56px 48px", "repeat"),
    "gecis": (_SVG.format(
        "width='1600' height='1000' viewBox='0 0 1600 1000' preserveAspectRatio='none'",
        "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
        f"<stop offset='0' stop-color='{LACIVERT}'/><stop offset='0.5' stop-color='#8FA9C4'/>"
        "<stop offset='1' stop-color='#E4E9F0'/></linearGradient></defs>"
        "<rect width='1600' height='1000' fill='url(#g)'/>"),
        "cover", "no-repeat"),
}
HAZIR_DESENLER = list(_DESENLER)


def _uri(bayt, tur):
    return f"data:{tur};base64,{base64.b64encode(bayt).decode('ascii')}"


def desen_svg(desen):
    return _DESENLER[desen][0]


def desen_uri(desen):
    """Hazır desenin data URI'si (SVG)."""
    return _uri(desen_svg(desen).encode("utf-8"), "image/svg+xml")


# ------------------------------------------------------------------ ayarlar
def _sinirla(yogunluk):
    try:
        y = int(round(float(yogunluk)))
    except (TypeError, ValueError):
        y = VARSAYILAN_YOGUNLUK
    return max(EN_AZ_YOGUNLUK, min(EN_COK_YOGUNLUK, y))


def _saydamlik(deger):
    try:
        s = int(round(float(deger)))
    except (TypeError, ValueError):
        s = VARSAYILAN_SAYDAMLIK
    return max(EN_AZ_SAYDAMLIK, min(EN_COK_SAYDAMLIK, s))


def _anahtarlar(modul):
    return (AYAR_MODUL_DESEN, AYAR_MODUL_YOGUNLUK, AYAR_MODUL_SAYDAMLIK) if modul else (AYAR_DESEN, AYAR_YOGUNLUK, AYAR_SAYDAMLIK)


def ayarlar(con, modul=False):
    """{"desen": anahtar, "yogunluk": %, "saydamlik": %}. Geçersiz değerler varsayılana döner.
    modul=True: Okulist modülleri açıkken kullanılan ayrı arka plan (varsayılan Dünya görseli, %100, %10)."""
    a_desen, a_yog, a_say = _anahtarlar(modul)
    v = MODUL_VARSAYILAN if modul else {"desen": VARSAYILAN_DESEN, "yogunluk": VARSAYILAN_YOGUNLUK, "saydamlik": VARSAYILAN_SAYDAMLIK}
    desen = vt.ayar_oku(con, a_desen, v["desen"])
    if (desen not in DESEN_ADLARI or (desen == KENDI and not kendi_gorsel_yolu().exists())
            or (desen in HAZIR_GORSELLER and not HAZIR_GORSELLER[desen].exists())):
        desen = v["desen"] if desen not in DESEN_ADLARI else YOK
        if desen in HAZIR_GORSELLER and not HAZIR_GORSELLER[desen].exists():
            desen = YOK
    return {"desen": desen, "yogunluk": _sinirla(vt.ayar_oku(con, a_yog, v["yogunluk"])),
            "saydamlik": _saydamlik(vt.ayar_oku(con, a_say, v["saydamlik"]))}


AYAR_SURUM, SURUM = "gorunum_varsayilan_surum", "4"


def varsayilanlari_bir_kez_uygula(con):
    """Yeni varsayılanlar daha önce seçim yapılmış programlara da bir kez yazılır: Okulist Analiz kipi
    geometrik %20 / %10 (23.11.2026), modüllü kip Dünya görseli %100 / %10 (25.11.2026). Sonra kullanıcı istediği gibi değiştirir.
    Sürüm 3'ü almış programda yalnız modüllü kipin belirginliği %100 yapılır (Okulist Analiz kipindeki seçime dokunulmaz)."""
    onceki = vt.ayar_oku(con, AYAR_SURUM)
    if onceki == SURUM:
        return False
    if onceki == "3":
        kaydet(con, yogunluk=MODUL_VARSAYILAN["yogunluk"], modul=True)
        vt.ayar_yaz(con, AYAR_SURUM, SURUM)
        con.commit()
        return True
    kaydet(con, VARSAYILAN_DESEN, VARSAYILAN_YOGUNLUK, VARSAYILAN_SAYDAMLIK)
    if HAZIR_GORSELLER[MODUL_VARSAYILAN["desen"]].exists():
        kaydet(con, MODUL_VARSAYILAN["desen"], MODUL_VARSAYILAN["yogunluk"], MODUL_VARSAYILAN["saydamlik"], modul=True)
    vt.ayar_yaz(con, AYAR_SURUM, SURUM)
    con.commit()
    return True


def kaydet(con, desen=None, yogunluk=None, saydamlik=None, modul=False):
    """Seçimi saklar (verilenleri). Hesapları etkilemez; yalnız yedek dosyası güncellenir."""
    a_desen, a_yog, a_say = _anahtarlar(modul)
    if desen is not None:
        if desen not in DESEN_ADLARI:
            raise ValueError(f"Bilinmeyen arka plan: {desen}")
        vt.ayar_yaz(con, a_desen, desen)
    if yogunluk is not None:
        vt.ayar_yaz(con, a_yog, str(_sinirla(yogunluk)))
    if saydamlik is not None:
        vt.ayar_yaz(con, a_say, str(_saydamlik(saydamlik)))
    con.commit()
    try:
        vt.yedekle(con)
    except Exception:  # yedek yazılamasa da program çalışsın
        pass


# ------------------------------------------------------------ kendi görseli
def gorunum_klasoru():
    return vt.VERI_KLASORU / "gorunum"


def kendi_gorsel_yolu():
    return gorunum_klasoru() / KENDI_DOSYA


def kendi_gorsel_kaydet(bayt):
    """Yüklenen görseli denetler, küçültür ve 'veri/gorunum/arka_plan.jpg' olarak kaydeder.

    Hatalı dosyada ValueError. Dönen: kaydedilen dosyanın yolu."""
    if not bayt:
        raise ValueError("Dosya boş.")
    if len(bayt) > EN_BUYUK_BAYT:
        raise ValueError(f"Görsel en çok {EN_BUYUK_BAYT // (1024 * 1024)} MB olabilir.")
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(bayt)) as resim:
            resim.load()
            if resim.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Yalnız PNG, JPG ve WEBP görseller kullanılabilir.")
            resim = ImageOps.exif_transpose(resim)
            if resim.mode in ("RGBA", "LA", "P"):
                resim = resim.convert("RGBA")
                zemin = Image.new("RGB", resim.size, "white")
                zemin.paste(resim, mask=resim.split()[-1])
                resim = zemin
            else:
                resim = resim.convert("RGB")
            resim.thumbnail((KENDI_EN_BUYUK_KENAR, KENDI_EN_BUYUK_KENAR))
            gorunum_klasoru().mkdir(parents=True, exist_ok=True)
            gecici = kendi_gorsel_yolu().with_suffix(".tmp")
            resim.save(gecici, "JPEG", quality=80, optimize=True)
    except ValueError:
        raise
    except Exception as e:  # PIL.UnidentifiedImageError, bozuk dosya vb.
        raise ValueError("Dosya bir görsel olarak okunamadı.") from e
    gecici.replace(kendi_gorsel_yolu())
    return kendi_gorsel_yolu()


def kendi_gorsel_sil():
    for yol in (kendi_gorsel_yolu(), KENDI_STATIK):
        try:
            yol.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass


# Kullanıcının kendi görseli de statik sunumla verilir (27.11.2026): önceden her yeniden çizimde, her
# kullanıcıya base64 olarak CSS'e gömülüyordu. Asıl dosya veri\gorunum'da kalır; program\static'teki kopya yalnız sunum içindir
# (silinirse ilk çizimde yeniden konur). Statik sunum kapalıysa ya da kopya yazılamazsa eskisi gibi gömülür.
KENDI_STATIK = Path(__file__).resolve().parent / "static" / "kendi_arka_plan.jpg"


def _statik_acik():
    try:
        import streamlit as _st
        return bool(_st.get_option("server.enableStaticServing"))
    except Exception:
        return False


def kendi_gorsel_uri():
    yol = kendi_gorsel_yolu()
    if not yol.exists():
        return None
    if _statik_acik():
        try:
            k = yol.stat()
            try:
                h = KENDI_STATIK.stat()
                guncel = (h.st_size, int(h.st_mtime)) == (k.st_size, int(k.st_mtime))
            except FileNotFoundError:
                guncel = False
            if not guncel:
                gecici = KENDI_STATIK.with_suffix(".tmp")
                shutil.copy2(yol, gecici)            # değişiklik zamanı da kopyalanır: sonraki çizimlerde yeniden kopyalanmaz
                gecici.replace(KENDI_STATIK)
            return f"app/static/{KENDI_STATIK.name}?v={k.st_size}-{k.st_mtime_ns}"
        except OSError:
            pass
    return _uri(yol.read_bytes(), "image/jpeg")


def hazir_gorsel_uri(desen):
    yol = HAZIR_GORSELLER.get(desen)
    if not yol or not yol.exists():
        return None
    statik = _statik_acik()
    if statik:          # her yeniden çizimde ~250 KB göndermek yerine adres (sürüm eki: dosya değişince önbellek yenilenir)
        return f"app/static/{yol.name}?v={yol.stat().st_size}"
    return _uri(yol.read_bytes(), "image/jpeg")


# Menü bölüm renkleri (22.11.2026): renk bölümün ADINA bağlıdır, sırasına değil – önceden rol ve kipe göre
# sıra kayınca renkler de kayıyordu ve "menubolum_1" seçicisi "menubolum_10"u da yakalıyordu. Tam sınıf adı kullanılır.
# (başlık rengi, simge zemini, simge rengi)
MENU_RENKLERI = {"ana": ("#444441", "#f1efe8", "#5f5e5a"), "kayit": ("#3c3489", "#eeedfe", "#534ab7"),
                 "egitim": ("#085041", "#e1f5ee", "#0f6e56"), "urun": ("#712b13", "#faece7", "#993c1d"), "yemekhane": ("#3b5b12", "#eef5e1", "#557a1f"),
                 "onmuhasebe": ("#0c447c", "#e6f1fb", "#185fa5"), "analiz": ("#72243e", "#fbeaf0", "#993556"),
                 "butce": ("#633806", "#faeeda", "#854f0b"), "veri": ("#334155", "#eef2f6", "#475569"),
                 "muhasebe": ("#0c447c", "#e6f1fb", "#185fa5"), "ayarlar": ("#444441", "#f1efe8", "#5f5e5a"), "ayarlar2": ("#444441", "#f1efe8", "#5f5e5a"),
                 "yardim": ("#444441", "#f1efe8", "#5f5e5a")}
_BOLUM_ANAHTARI = {None: "ana", "": "ayarlar", "Ayarlar": "ayarlar2", "Kayıt": "kayit", "Eğitim": "egitim", "Ürün satışı": "urun", "Yemekhane": "yemekhane",
                   "Ön muhasebe": "onmuhasebe", "Analiz": "analiz", "Bütçe": "butce", "Veri": "veri", "Muhasebe": "muhasebe", "Bütçe ve analiz": "butce", "Veri ve ayarlar": "veri", "Yardım": "yardim"}


def menu_bolum_anahtari(bolum):
    """Bölüm adından menü kutusunun anahtarı (renk bu anahtara bağlıdır)."""
    return "menubolum_" + _BOLUM_ANAHTARI.get(bolum, "x" + "".join(c for c in str(bolum).lower() if c.isascii() and c.isalnum()))


def _menu_renk_css():
    k = []
    for ad, (bas, zemin, simge) in MENU_RENKLERI.items():
        c = f".st-key-menubolum_{ad}"
        k += [f"{c} .fo-menu-baslik {{ color: {bas}; }}",
              f"{c} [data-testid=\"stIconMaterial\"] {{ background: {zemin}; color: {simge} !important; }}",
              f"{c} [data-testid=\"stPageLink-NavLink\"]:hover {{ background-color: {zemin}; }}",
              f"{c} [class*=\"st-key-menuaktif\"] [data-testid=\"stPageLink-NavLink\"] {{ background: {zemin} !important; }}",
              f"{c} [class*=\"st-key-menuaktif\"] [data-testid=\"stPageLink-NavLink\"] p {{ color: {bas}; }}",
              f"{c} [class*=\"st-key-menuaktif\"] [data-testid=\"stIconMaterial\"] {{ background: {simge}; color: #ffffff !important; }}",
              f"{c} [class*=\"st-key-menubas_\"] button p {{ color: {bas}; }}"]
    return "\n".join(k)


MENU_RENK_CSS = _menu_renk_css()


# ---------------------------------------------------------------------- CSS
TEMA_CSS = f"""
/* Kenar çubuğu menüsü (C: bölümler beyaz kartta, her bölümün simgeleri kendi renginde) */
[data-testid="stSidebar"] {{ background: #eef2f6 !important; border-right: 1px solid #dde3ea; }}
.fo-ust {{ display: flex; gap: .65rem; align-items: center; padding: .2rem .3rem .3rem .3rem; }}
.fo-ust img {{ width: 40px; height: 40px; border-radius: 10px; flex: none; }}
.fo-baslik {{ font-weight: 700; font-size: .98rem; color: {LACIVERT}; letter-spacing: .2px; margin: 0; line-height: 1.25; }}
.fo-kurum {{ font-size: .78rem; color: #5b6470; margin: .1rem 0 0 0; line-height: 1.2; }}
.fo-menu-baslik {{ display: flex; align-items: center; gap: .4rem; font-size: .66rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: .1em; margin: .4rem 0 .35rem .45rem; line-height: 1; }}
[class*="st-key-menubolum"] [data-testid="stMarkdownContainer"]:has(.fo-menu-baslik) {{ margin-bottom: 0 !important; }}
.fo-menu-baslik::before {{ content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }}
[class*="st-key-menubolum"] {{ gap: .1rem !important; background: #ffffff; border-radius: 12px; padding: .35rem .3rem;
    border: 1px solid #e3e8ee; margin-top: 0; }}
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {{ border-radius: 9px; padding: .26rem .5rem !important;
    transition: background-color .15s ease; }}
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] [data-testid="stIconMaterial"] {{ width: 24px; height: 24px;
    border-radius: 7px; display: inline-flex; align-items: center; justify-content: center; font-size: 16px; }}
[class*="st-key-menuaktif"] [data-testid="stPageLink-NavLink"] p {{ font-weight: 650; }}
/* menü kutuları arası dar (istek 11.12.2026) */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]:has(> [class*="st-key-menubolum"]),
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [class*="st-key-menubolum"]) {{ gap: .3rem !important; }}
{MENU_RENK_CSS}
/* Açılır-kapanır menü bölümleri: başlık düğmesi eski başlık gibi küçük ve büyük harfli; sık kullanılanlar bölümü */
[class*="st-key-menubas_"] button {{ min-height: 0 !important; padding: .15rem .45rem !important; justify-content: flex-start !important; width: 100%; }}
[class*="st-key-menubas_"] button p {{ font-size: .66rem !important; font-weight: 700 !important; text-transform: uppercase; letter-spacing: .1em; }}
[class*="st-key-menusik"] {{ gap: .1rem !important; background: #fffbea; border-radius: 12px; padding: .35rem .3rem; border: 1px solid #f3e3a6; margin-top: .25rem; }}
[class*="st-key-menusik"] .fo-menu-baslik {{ color: #854f0b; }}
[class*="st-key-menusik"] [data-testid="stIconMaterial"] {{ background: #faeeda; color: #854f0b !important; }}
[class*="st-key-sik_dugme"] button {{ min-height: 0 !important; padding: .1rem .45rem !important; }}
[class*="st-key-sik_dugme"] button p {{ font-size: .75rem !important; }}
/* Ana sayfa kartları */
.fo-kartlar {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .8rem;
    margin: .4rem 0 1rem 0; }}   /* 150px: beş kart dizüstünde de tek sırada (tek kalan kart dengesiz duruyordu) */
/* Ana sayfa kısayol düğmeleri dar pencerede kesilmesin, iki satıra insin */
[class*="st-key-ana_"] button {{ height: auto; min-height: 2.6rem; }}
[class*="st-key-ana_"] button p {{ white-space: normal; line-height: 1.2; overflow: visible; text-overflow: clip;
    word-break: normal !important; overflow-wrap: normal !important; hyphens: none; }}   /* V.1.1.4: heceden bölünmez */
/* V.1.1.4: özet kartlarında 8 haneli tutar kesilmez (“…” yok) – yazı dar pencerede küçülür, gerekirse “TL” alt satıra iner */
[data-testid="stMain"] [data-testid="stMetricValue"], [data-testid="stMain"] [data-testid="stMetricValue"] * {{ white-space: normal !important;
    overflow: visible !important; text-overflow: clip !important; word-break: keep-all; overflow-wrap: normal; }}
[data-testid="stMain"] [data-testid="stMetric"] {{ container-type: inline-size; }}   /* yazı boyu kartın kendi genişliğine göre */
[data-testid="stMain"] [data-testid="stMetricValue"] {{ font-size: clamp(.95rem, 14cqi, 2.25rem) !important; line-height: 1.2 !important; }}
.fo-kart {{ container-type: inline-size; }}
.fo-kart .deger {{ font-size: clamp(.95rem, 14cqi, 1.55rem); white-space: normal; word-break: keep-all; overflow-wrap: normal; }}
/* düğme yazısı dar sütunda “…” ile kesilmez, heceden bölünmez; gerekirse iki satıra iner (“⬇ Tabloya yaz”, “Kasa ve banka”, “Yönetim özeti”) */
[data-testid="stMain"] .stButton button, [data-testid="stMain"] .stDownloadButton button, [data-testid="stMain"] .stFormSubmitButton button {{ height: auto; }}
[data-testid="stMain"] .stButton button p, [data-testid="stMain"] .stDownloadButton button p, [data-testid="stMain"] .stFormSubmitButton button p,
[data-testid="stMain"] .stButton button [data-testid="stMarkdownContainer"], [data-testid="stMain"] .stDownloadButton button [data-testid="stMarkdownContainer"] {{
    white-space: normal !important; overflow: visible !important; text-overflow: clip !important; word-break: normal !important;
    overflow-wrap: normal !important; line-height: 1.2; }}
@media (max-width: 1240px) {{   /* yalnız özet kartlarından oluşan satır dar pencerede iki sıraya iner (kart en az 150 px: tutar okunur) */
    [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]):not(:has(input, textarea, .stButton, .stDownloadButton)) {{
        flex-wrap: wrap !important; row-gap: .6rem !important; }}
    [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]):not(:has(input, textarea, .stButton, .stDownloadButton)) > [data-testid="stColumn"] {{
        min-width: 150px !important; flex: 1 1 150px !important; }}
}}
@media (max-width: 1180px) {{
    [class*="st-key-ana_"] button p {{ font-size: .8rem; }}
    [class*="st-key-ana_"] button {{ padding-left: .4rem !important; padding-right: .4rem !important; gap: .25rem; }}
    [class*="st-key-gb_hizli_yaz"] button p {{ font-size: .82rem; }}
}}
.fo-kart {{ background: #ffffff; border: 1px solid #dde3ea; border-radius: 10px; padding: .85rem 1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, .05); }}
.fo-kart .etiket {{ font-size: .8rem; color: #5b6470; margin-bottom: .25rem; }}
.fo-kart .deger {{ font-size: 1.55rem; font-weight: 650; color: #1f2933; line-height: 1.2; }}
.fo-kart .deger small {{ font-size: .8rem; font-weight: 500; color: #5b6470; }}
.fo-kart .alt {{ font-size: .78rem; color: #5b6470; margin-top: .3rem; }}
.fo-kart .artis {{ color: #b42318; font-weight: 600; }}
.fo-kart .azalis {{ color: #1e7b45; font-weight: 600; }}
.fo-kart .uyari {{ background: #fff3bf; color: #6b4f00; border: 1px solid #e6cf6a; border-radius: 4px;
    padding: 0 6px; font-weight: 600; }}
.fo-kart.ikaz {{ border-left: 4px solid #e0b100; }}
.fo-sahiplik {{ margin-top: 2.5rem; padding-top: .6rem; border-top: 1px solid #e3e8ee; font-size: .78rem;
    color: #7a8594; text-align: center; }}
/* Ayarlar: arka plan ön izlemeleri */
.fo-onizleme {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: .6rem;
    margin: .3rem 0 .8rem 0; }}
.fo-onizleme div.kutu {{ height: 70px; border: 1px solid #d5dce4; border-radius: 8px; background-color: #f8fafc; }}
.fo-onizleme div.kutu.secili {{ outline: 2px solid {LACIVERT}; outline-offset: 1px; }}
.fo-onizleme div.ad {{ font-size: .75rem; color: #5b6470; text-align: center; margin-top: .2rem; }}
/* 22.11.2026 */
input[type=password]::-ms-reveal, input::-ms-clear {{ display: none; }}   /* Edge'in ikinci "şifreyi göster" gözü */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: #4b5563; opacity: 1 !important; }}   /* açıklama yazısı en az 4,5:1 karşıtlık (Streamlit'in 0,6 saydamlığı kaldırıldı – 26.11.2026) */
.fo-sahiplik {{ color: #5b6470 !important; }}
.fo-menu-baslik, [class*="st-key-menubas_"] button p {{ font-size: .72rem !important; }}
[data-testid="stMain"] [data-testid="stMetric"] {{ background: #ffffff; border: 1px solid #dde3ea; border-radius: 10px;
    padding: .6rem .9rem; box-shadow: 0 1px 2px rgba(15, 23, 42, .05); }}   /* özet sayıları kart dili (analiz sayfalarının kartlarıyla aynı) */
.fo-tablo-kaydir {{ overflow-x: auto; max-width: 100%; }}
/* sekme başlıkları düğme görünümünde (istek 11.12.2026); seçili sekme dolu lacivert */
[data-testid="stMain"] [data-testid="stTabs"] [data-baseweb="tab-list"], [data-testid="stMain"] [data-testid="stTabs"] [role="tablist"] {{ gap: 6px !important; flex-wrap: wrap; padding: 2px 0 10px 0; }}
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"] {{ background: #ffffff; border: 1px solid #c9d3df; border-radius: 9px;
    padding: 7px 16px !important; margin: 0 !important; height: auto; color: #1F4E79; font-weight: 600; box-shadow: 0 1px 2px rgba(31, 78, 121, .08); }}
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"] p {{ font-weight: 600; font-size: .95rem; }}
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"]:hover {{ background: #e6f1fb; border-color: #1F4E79; color: #1F4E79; }}
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"] {{ background: #1F4E79; border-color: #1F4E79; color: #ffffff; }}
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"] p {{ color: #ffffff; }}
[data-testid="stMain"] [data-testid="stTabs"] [data-baseweb="tab-highlight"], [data-testid="stMain"] [data-testid="stTabs"] .react-aria-SelectionIndicator {{ display: none !important; }}   /* eski seçili-sekme alt çizgisi (Streamlit 1.67: react-aria göstergesi) – karar 12.12.2026 */
[data-testid="stMain"] [data-testid="stTabs"] [data-baseweb="tab-border"] {{ display: none !important; }}
[data-testid="stMain"] [data-testid="stTabs"] [role="tablist"]::after {{ display: none !important; }}
.st-key-fis_dokum_tablo {{ padding-right: 18px; }}   /* fiş dökümü: son sütun (Alacak / Şube) kenara yapışmasın (karar 12.12.2026) */
@media (max-width: 640px) {{   /* telefon: başlık küçük, üst şerit düz zeminli (menü düğmesi yazının üstüne binmesin), az boşluk */
    [data-testid="stMain"] h1 {{ font-size: 1.7rem !important; }}
    [data-testid="stHeader"] {{ background: rgba(248, 250, 252, .94) !important; backdrop-filter: blur(4px); }}
    [data-testid="stMainBlockContainer"], .block-container {{ padding-left: .8rem !important; padding-right: .8rem !important;
        padding-top: 3rem !important; border-radius: 0 !important; }}
    /* sekmeler tek satır, yana kaydırmalı (12.12.2026: alt alta üç satır ekranın üçte birini kaplıyordu) */
    [data-testid="stMain"] [data-testid="stTabs"] [data-baseweb="tab-list"], [data-testid="stMain"] [data-testid="stTabs"] [role="tablist"] {{
        flex-wrap: nowrap !important; overflow-x: auto !important; overflow-y: hidden; -webkit-overflow-scrolling: touch;
        scrollbar-width: thin; padding-bottom: 8px; }}
    [data-testid="stMain"] [data-testid="stTabs"] [role="tab"] {{ flex: 0 0 auto; white-space: nowrap; padding: 6px 12px !important; }}
    [data-testid="stMain"] [data-testid="stTabs"] [role="tab"] p {{ white-space: nowrap; font-size: .9rem; }}
}}
/* Telefon kullanımı (istek 27.11.2026 – iPhone 13 Pro Max'te ilk girişte sayfa büyütülmüş açılıyordu).
   Neden: iPhone Safari, yazısı 16 pikselden küçük bir giriş kutusuna dokunulunca sayfayı kendiliğinden büyütür ve geri
   küçültmez; giriş ekranındaki 14 piksellik "Kullanıcı adı" kutusu bu yüzden sayfayı büyütüp öyle bırakıyordu. Dokunmatik
   ekranda bütün giriş kutularının yazısı 16 pikseldir (masaüstü değişmez). */
@media (hover: none) and (pointer: coarse) {{
    input, textarea, select, [data-baseweb="select"] input, [data-baseweb="select"] [title], [data-baseweb="input"] input,
    [data-baseweb="textarea"] textarea, [data-testid="stDateInputField"], [data-testid="stTimeInputField"] {{ font-size: 16px !important; }}
}}
@media (max-width: 640px) {{
    input, textarea, [data-baseweb="select"] input, [data-baseweb="select"] [title] {{ font-size: 16px !important; }}
    html, body, [data-testid="stApp"] {{ overflow-x: hidden; max-width: 100vw; }}
    /* arka plan: sayfa hep tam ekran beyaz zeminde, görsel kaydırmada sabit durmaz (iPhone'da sabit arka plan ağır ve bozuk çizilir) */
    [data-testid="stAppViewContainer"] {{ background-attachment: scroll !important; }}
    [data-testid="stMainBlockContainer"], .block-container {{ margin-top: 0 !important; margin-bottom: 0 !important;
        padding-top: 4.2rem !important; padding-bottom: 1.5rem !important; min-height: 100vh; flex-shrink: 0 !important; box-shadow: none !important; }}
    [data-testid="stMetricDelta"] div {{ white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
    /* dokunma hedefleri en az 44 piksel; düğmeler satırı kaplar */
    [data-testid="stMain"] .stButton button, [data-testid="stMain"] .stFormSubmitButton button,
    [data-testid="stMain"] .stDownloadButton button, [data-testid="stMain"] [data-testid="stPopover"] button,
    [data-testid="stMain"] [data-testid="stLinkButton"] a {{ min-height: 44px; width: 100%; }}
    [data-testid="stMain"] [data-testid="stNumberInputStepDown"], [data-testid="stMain"] [data-testid="stNumberInputStepUp"] {{
        width: 44px !important; min-height: 42px; }}
    [data-testid="stMain"] div[data-baseweb="input"], [data-testid="stMain"] div[data-baseweb="select"] > div {{ min-height: 44px; }}
    [data-testid="stMain"] [data-testid="stExpander"] summary {{ min-height: 44px; display: flex; align-items: center; }}
    [data-testid="stMain"] [data-testid="stTabs"] [role="tab"] {{ min-height: 44px; }}
    [data-testid="stMain"] [data-testid="stCheckbox"] label, [data-testid="stMain"] [data-testid="stRadio"] label {{ min-height: 36px;
        align-items: center; }}
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {{ min-height: 44px; display: flex; align-items: center; }}
    [class*="st-key-menubas_"] button {{ min-height: 40px !important; }}
    [data-testid="stSidebar"] .stButton button {{ min-height: 44px; }}
    /* menü düğmesi: simge yerine belirgin "Menü" düğmesi */
    [data-testid="stExpandSidebarButton"] {{ display: inline-flex; align-items: center; gap: .25rem; min-height: 44px;
        padding: 0 .8rem 0 .55rem !important; border: 1px solid #cfd8e3 !important; border-radius: 10px !important;
        background: #ffffff !important; color: {LACIVERT} !important; box-shadow: 0 1px 2px rgba(15, 23, 42, .08); }}
    [data-testid="stExpandSidebarButton"]::after {{ content: "Menü"; font-weight: 650; font-size: .95rem; }}
    [data-testid="stSidebarCollapseButton"] button {{ min-width: 44px; min-height: 44px; }}
    /* yalnız özet sayılarından oluşan satır alt alta tek tek dizilmez, ikişer yan yana durur (ekran kısalır) */
    [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]):not(:has(input, textarea, .stButton, .stDownloadButton)) {{
        flex-wrap: wrap !important; gap: .5rem !important; }}
    [data-testid="stMain"] [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]):not(:has(input, textarea, .stButton, .stDownloadButton)) > [data-testid="stColumn"] {{
        min-width: calc(50% - .25rem) !important; max-width: 100%; flex: 1 1 calc(50% - .25rem) !important; }}
    [data-testid="stMain"] [data-testid="stMetric"] {{ padding: .45rem .65rem !important; }}
    [data-testid="stMain"] [data-testid="stMetricLabel"] p {{ font-size: .8rem; }}
    /* geniş tablolar sayfayı değil kendini kaydırır */
    [data-testid="stMain"] [data-testid="stDataFrame"], [data-testid="stMain"] [data-testid="stTable"],
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] table {{ max-width: 100%; overflow-x: auto; display: block; }}
    [data-testid="stMain"] [data-testid="stVegaLiteChart"] {{ max-width: 100%; overflow-x: auto; }}
    .fo-sahiplik {{ margin-top: 1.5rem; }}
}}
"""


def _katman(yogunluk, koyu=False):
    """Desenin üstüne konan açık renk katman: yoğunluk % görünür kalsın diye (1 − yoğunluk) örtücü. Koyu görünümde koyu katman."""
    ortu = round(1 - _sinirla(yogunluk) / 100, 3)
    r = "14, 17, 23" if koyu else "248, 250, 252"
    return f"linear-gradient(rgba({r}, {ortu}), rgba({r}, {ortu}))"


def arka_plan_css(desen, yogunluk, saydamlik=VARSAYILAN_SAYDAMLIK, koyu=False):
    """Seçilen arka planın CSS'i ('' = arka plan yok). İçerik yarı saydam beyaz bir sayfanın üstündedir; saydamlik (%)
    büyüdükçe arka plan sayfanın içinden de görünür. Tablolar, kutular ve kartlar kendi beyaz zeminlerinde kalır."""
    opak = round(1 - _saydamlik(saydamlik) / 100, 3)
    if desen == YOK:
        return ""
    if desen == KENDI or desen in HAZIR_GORSELLER:
        uri = kendi_gorsel_uri() if desen == KENDI else hazir_gorsel_uri(desen)
        if not uri:
            return ""
        boyut, tekrar = "cover", "no-repeat"
    elif desen in _DESENLER:
        uri = desen_uri(desen)
        _, boyut, tekrar = _DESENLER[desen]
    else:
        return ""
    return f"""
[data-testid="stAppViewContainer"] {{
    background-color: {"#0e1117" if koyu else "#f8fafc"};
    background-image: {_katman(yogunluk, koyu)}, url("{uri}");
    background-size: auto, {boyut};
    background-repeat: repeat, {tekrar};
    background-position: center center;
    background-attachment: fixed;
}}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMainBlockContainer"], .block-container {{
    background: rgba({"14, 17, 23" if koyu else "255, 255, 255"}, {opak});
    border-radius: 14px;
    box-shadow: 0 1px 4px rgba(15, 23, 42, .06);
    margin-top: 2.6rem;        /* üstteki menü düğmesine yer (22.11.2026: boşluk yaklaşık yarıya indi) */
    margin-bottom: 2rem;
    padding-top: 1.1rem !important;
}}
[data-testid="stMainBlockContainer"] h1:first-of-type, .block-container h1:first-of-type {{ padding-top: .4rem; }}
/* V.1.2: yalnız biçim / betik taşıyan görünmez öğeler başlığın üstünde boşluk bırakmaz (boşluk yaklaşık yarıya iner) */
[data-testid="stMain"] [data-testid="stElementContainer"]:is(:has(> .stHtml):not(:has(> .stHtml > :not(style, script))),
    :has(> .stMarkdown [data-testid="stMarkdownContainer"] > style:only-child)) {{ display: none !important; }}
@media (max-width: 1000px) {{       /* telefon / tablet: başlık üstteki sabit “Menü” çubuğunun altında kalmasın */
    [data-testid="stMainBlockContainer"], .block-container {{ padding-top: 4.4rem !important; }}
}}
"""


def kutu_anahtari(on, desen):
    """Ayarlar › Görünüm'deki tıklanabilir ön izleme kutucuğunun düğme anahtarı (CSS bu anahtara göre çizer)."""
    return f"gk{on}__{desen}"


def kutu_css(bolumler):
    """Tıklanabilir ön izleme kutucuklarının CSS'i. bolumler: [(on, secili desen, yogunluk)].
    Hazır desenler bölümün belirginliğiyle, görseller (kendi / hazır) tam hâliyle ve bir kez gömülür (sayfa ağırlaşmasın)."""
    kurallar = [
        '[class*="st-key-gk"] button { height: 70px; width: 100%; min-height: 70px; padding: 0; border: 1px solid #d5dce4; '
        'border-radius: 8px; background-color: #f8fafc; transition: transform .12s ease, box-shadow .12s ease; }',
        '[class*="st-key-gk"] button:hover { transform: translateY(-1px); box-shadow: 0 2px 6px rgba(15, 23, 42, .15); '
        f'border-color: {LACIVERT}; }}',
        '[class*="st-key-gk"] button p { display: none; }',
    ]
    gorseller = {}
    for on, secili, yogunluk in bolumler:
        for anahtar in DESEN_ADLARI:
            sec = f'.st-key-{kutu_anahtari(on, anahtar)} button'
            if anahtar == YOK:
                kurallar.append(f"{sec} {{ background: #ffffff; }}")
            elif anahtar in _DESENLER:
                _, boyut, tekrar = _DESENLER[anahtar]
                kurallar.append(f"{sec} {{ background-image: {_katman(yogunluk)}, url(\"{desen_uri(anahtar)}\"); "
                                f"background-size: auto, {boyut}; background-repeat: repeat, {tekrar}; }}")
            else:
                gorseller.setdefault(anahtar, []).append(sec)
            if anahtar == secili:
                kurallar.append(f"{sec} {{ outline: 3px solid {LACIVERT}; outline-offset: 2px; }}")
    for anahtar, secler in gorseller.items():
        uri = kendi_gorsel_uri() if anahtar == KENDI else hazir_gorsel_uri(anahtar)
        if uri:
            kurallar.append(f"{', '.join(secler)} {{ background-image: url(\"{uri}\"); background-size: cover; "
                            "background-position: center; background-repeat: no-repeat; }")
    return "\n".join(kurallar)


def onizleme_html(secili, yogunluk):
    """Ayarlar sayfasındaki küçük ön izleme kutucukları."""
    kutular = []
    for anahtar, ad in DESEN_ADLARI.items():
        if anahtar == YOK:
            stil = "background-color:#ffffff;"
        elif anahtar == KENDI or anahtar in HAZIR_GORSELLER:
            uri = kendi_gorsel_uri() if anahtar == KENDI else hazir_gorsel_uri(anahtar)
            if not uri:
                continue
            stil = f"background-image:{_katman(yogunluk)}, url('{uri}');background-size:auto, cover;"
        else:
            _, boyut, tekrar = _DESENLER[anahtar]
            stil = (f"background-image:{_katman(yogunluk)}, url('{desen_uri(anahtar)}');"
                    f"background-size:auto, {boyut};background-repeat:repeat, {tekrar};")
        sinif = "kutu secili" if anahtar == secili else "kutu"
        kutular.append(f'<div><div class="{sinif}" style="{stil}"></div><div class="ad">{html.escape(ad)}</div></div>')
    return f'<div class="fo-onizleme">{"".join(kutular)}</div>'


# ------------------------------------------------------------- ana sayfa
def kart(etiket, deger, alt="", sinif=""):
    """Özet kartı (HTML). 'alt' önceden kaçışlanmış HTML olabilir."""
    return (f'<div class="fo-kart {sinif}"><div class="etiket">{html.escape(etiket)}</div>'
            f'<div class="deger">{deger}</div>' + (f'<div class="alt">{alt}</div>' if alt else "") + "</div>")


def degisim_html(oran, metin="geçen yılın aynı dönemine göre"):
    """Yüzde değişim: artış kırmızı, azalış yeşil."""
    if oran is None:
        return f"Karşılaştırma yok ({metin} veri yok)"
    isaret = "▲" if oran > 0 else ("▼" if oran < 0 else "•")
    sinif = "artis" if oran > 0 else ("azalis" if oran < 0 else "")
    sayi = f"{abs(oran):.1f}".replace(".", ",")
    return f'<span class="{sinif}">{isaret} %{sayi}</span> {metin}'
