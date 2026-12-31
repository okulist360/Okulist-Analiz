"""Okulist: XML faturaları okur, gruplar, harcama ve firma analizlerini,
sabit kıymet listesini ve ikazları sunar."""

import base64
import contextlib
import hashlib
import html
import io
import os
import re
import secrets
import time
from datetime import date, datetime
from pathlib import Path

import altair as alt
import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)
import streamlit as st
import surum_bekci  # noqa: E402  (önce gelmeli: program modüllerinin yüklenme zamanını tutar)
from openpyxl.styles import Font

# Program açıkken dosyaları güncellenirse (17.12.2026: canlıda AttributeError) bellekteki eski yardımcı modüllerle çökmek yerine tek satır
# ileti: yeni dosyalar program kapatılıp açılınca devreye girer.
if surum_bekci.eskiyen():
    st.error(surum_bekci.ILETI)
    st.stop()

# Düzenlenebilir tablolarda boş hücre İngilizce “None” yerine boş görünsün (istek, 22.11.2026). Streamlit'in
# placeholder seçeneği her st.data_editor çağrısına kendiliğinden verilir; sayfa her yenilendiğinde yeniden sarılmaz.
if not getattr(st.data_editor, "_bos_yer_tutucu", False):
    _asil_data_editor = st.data_editor

    def _data_editor(*a, **k):
        k.setdefault("placeholder", "")
        # Boş tablo (ilk kullanım: henüz hiç kayıt yok): pandas boş listeden sayı sütunu kurar; metin / seçim sütunu ayarıyla
        # “text … float” uyuşmazlığı hatası çıkıyordu (06.12.2026). Boş tablonun sütunları türsüz verilir.
        _veri = a[0] if a else k.get("data")
        if isinstance(_veri, pd.DataFrame) and _veri.empty and len(_veri.columns):
            _veri = _veri.astype(object)
            if a:
                a = (_veri, *a[1:])
            else:
                k["data"] = _veri
        k, _sinirlar = arayuz.tablo_tarih_sinirlari(k)          # V.1.2: tablodaki tarih sütunları da ortak tarih denetiminden geçer
        return arayuz.tablo_tarih_denetle(_asil_data_editor(*a, **k), _sinirlar, k)

    _data_editor._bos_yer_tutucu = True
    st.data_editor = _data_editor

# Satır seçilen tablolarda tek tıklama yeter (istek, 24.11.2026): satırın herhangi bir hücresine bir kez tıklamak o satırı seçer
# (soldaki kutucuğu aramaya gerek kalmaz); çift tıklama hücrenin tam içeriğini açar (kopyalamak için). Tablo hücre seçimini de bildirir,
# hücrenin satırı “seçilen satır” olarak verilir – çağıran ekranlar değişmeden çalışır. Kutucuk da çalışmaya devam eder.
# Yama tablo sınıfına yapılır: sütun / kap içindeki tablolar (sag.dataframe, c1.dataframe …) da aynı davranır.
from streamlit.delta_generator import DeltaGenerator as _DG  # noqa: E402

if not getattr(_DG.dataframe, "_tek_tik", False):
    _asil_dataframe = _DG.dataframe

    def _dataframe(self, *a, **k):
        # boş hücre boş görünsün: Streamlit eksik değeri gri “None” çizer, Styler yazısını kullanmaz (15.12.2026)
        k.setdefault("placeholder", "")
        # tam sayı sütunu binlik ayraçla (“1163” → “1.163”); yıl / numara / kod sütunları hariç (15.12.2026)
        _veri = a[0] if a else k.get("data")
        if isinstance(_veri, pd.DataFrame):
            k["column_config"] = arayuz.tam_sayi_bicimleri(_veri, k.get("column_config"))
        if k.get("selection_mode") != "single-row" or k.get("on_select") in (None, "ignore"):
            return _asil_dataframe(self, *a, **k)
        k["selection_mode"] = ["single-row", "single-cell"]
        r = _asil_dataframe(self, *a, **k)
        try:
            secim = r["selection"]
            satirlar, hucreler = secim["rows"], secim["cells"]
            if not satirlar and hucreler:
                satirlar[:] = [int(hucreler[0][0])]     # sözlük salt okunur; liste yerinde güncellenir
        except (KeyError, TypeError, IndexError, ValueError):
            satirlar = []
        # Yeni bir satır seçilince ekran tablonun hemen altına (açılan ayrıntıya) kayar (istek, 24.11.2026; grafikteki
        # karne kaydırmasıyla aynı yol). Sayfa ilk açılırken ya da aynı satır yeniden çizilirken kaymaz.
        anahtar = k.get("key")
        if anahtar:
            durum, simdiki = f"_tek_tik|{anahtar}", tuple(satirlar)
            onceki = st.session_state.get(durum)
            st.session_state[durum] = simdiki
            if simdiki and onceki is not None and simdiki != onceki:
                capa = "secim-" + "".join(ch if ch.isalnum() else "-" for ch in str(anahtar))[:60]
                self.html(f'<div id="{capa}"></div>')          # çapa tablonun hemen altında (sütun içindeyse o sütunda)
                st.html(f"<script>/* {__import__('time').time()} */ setTimeout(function () {{ var k = document.getElementById('{capa}'); "
                        "if (!k) return; var m = k.closest('[data-testid=\"stMain\"]') || document.scrollingElement; "
                        "var y = Math.max(0, k.getBoundingClientRect().top - m.getBoundingClientRect().top + m.scrollTop - 12); "
                        "m.scrollTo({top: y, behavior: 'smooth'}); "
                        "setTimeout(function () { if (Math.abs(m.scrollTop - y) > 40) m.scrollTop = y; }, 900); }, 450);</script>",
                        unsafe_allow_javascript=True)
        return r

    _dataframe._tek_tik = True
    _DG.dataframe = _dataframe
    st.dataframe = st._main.dataframe       # st.dataframe yamadan önce bağlanmış eski yöntemi tutuyordu

import analiz
import arayuz
import birim_ad
import butce
import butce_takip
import demirbas
import donem as dn
import durum_listesi
import fatura_gorunum
import fatura_parser
import secici
import simge
import gorunum
import okul_yili
import tema
import gruplama as g
import ikaz
import bolumler
import ceviri
# Ücretli bölümler tek kayıttan (bolumler.py; Okulist Analiz açık kopyası 14.12.2026): dosyası varsa bugünkü gibi aynı sırada yüklenir,
# yoksa None (kv için yer tutucu) – menüsü, sayfası ve ana sayfa kutuları hiç kurulmaz.
kys = bolumler.yukle("kayit_sayfalar")
import arayuz_ortak as ao  # noqa: E402
import modul
import lisans  # noqa: E402
kgs = bolumler.yukle("kayit_gider_sayfa")
egs = bolumler.yukle("egitim_sayfa")
sts = bolumler.yukle("stok_sayfa")
yms = bolumler.yukle("yemekhane_sayfa")
kds = bolumler.yukle("kayit_defter_sayfa")
import yardim_sayfa as yds
kv = bolumler.kayit_vt()
import guncelleme as gn
kme = bolumler.yukle("kayit_menu")           # ücretli menü iskeleti ve rol adları
ykt = bolumler.yukle("yardim_kayit")         # kayıt / eğitim / ürün kılavuz metinleri
mhs = bolumler.yukle("muhasebe_sayfa")       # Fatura muhasebe dökümü (muhasebe bölümü; 15.12.2026)
ysr = bolumler.yukle("yil_seridi")           # Okul Yılı görünümünün yıl şeridi (kayıt bölümünün dört sayfasında)
zms = bolumler.yukle("zimmet_sayfa")         # Sabit kıymet › Zimmet (zimmet bölümü, Kayıt ve üstü)
import muhtasar
import kurlar
import satis
import sube_sayfa
import sozlesme_takvim_sayfa as szs
import ufe_tufe
import veritabani as vt
import ornek_okul
from analiz import tl, yuzde

# Okulist (14.12.2026): ad modül düzeyinden – Okulist Analiz / Kayıt / Kampüs / Tam (modul.URUN_ADLARI)
AD_ANALIZ, AD_YONETIM = "Okulist Analiz", "Okulist"


ornek_okul.gercege_don()          # “Örnek okulla gez” (V.1.2): giriş, lisans, yetki ve görünüm her zaman gerçek veriyle
ornek_okul.indirme_yamasi()


def _program_adi():
    """Modüller açıkken (kullanıcı adı ve şifreyle girilen kip) anahtarın ürün adı (Okulist Kayıt / Kampüs / Tam);
    modüller kapalıyken yalnız gider analizi ile bütçe yapılır (Okulist Analiz)."""
    try:
        _c = vt.baglan()
        try:
            return modul.durum(_c)["urun"] if kv.acik_mi(_c) else AD_ANALIZ
        finally:
            _c.close()
    except Exception:
        return AD_ANALIZ


def _yarim_kurulum_ilk_acilis():
    """(15.12.2026): yarım kurulumda ilk açılış, veri tabanına HİÇ dokunmadan durur. Önceden kapı vt.baglan /
    gorunum.varsayilanlari_bir_kez_uygula'dan sonra çalışıyordu: eksik kurulum faturalar.db'yi oluşturup ayar satırları yazıyordu.
    Veri tabanı yoksa ilk açılıştır; varsa yalnız okunarak (salt okunur bağlantı) lisans / ilk şifre gerekip gerekmediğine bakılır.
    Okunamazsa (eski yapı vb.) karar aşağıdaki olağan kapıya kalır. Dönen: (yarım bölümler, ilk açılış mı)."""
    yarim = bolumler.yarim_bolumler()
    if not yarim:
        return yarim, False
    if not vt.DB_YOLU.exists():
        return yarim, True
    _t = modul.sinama("MAB_ERISIM_TESTI")
    yerel = (_t == "yerel") if _t in ("yerel", "uzak") else getattr(st.context, "ip_address", None) in (None, "127.0.0.1", "::1", "localhost")
    try:
        c = gn.salt_okunur_baglan(vt.DB_YOLU)
        try:
            return yarim, bool(lisans.sorulmali(c, modul.etkin_durum()["duzey"], yerel=yerel) or (not kv.acik_mi(c) and not vt.sifre_var(c)))
        finally:
            c.close()
    except Exception:
        return yarim, False


if gn.karisik_ileti():          # önceki sürüme dönüş yarıda: iki sürümden karışık dosyalarla veri yazılmaz (V.1.2)
    st.set_page_config(page_title=AD_ANALIZ, layout="wide")
    st.error(gn.karisik_ileti())
    st.stop()
_YARIM_ONCE, _YARIM_ILK = _yarim_kurulum_ilk_acilis()
if _YARIM_ILK:
    st.set_page_config(page_title=AD_ANALIZ, layout="wide")
    for _yb, _eksik in _YARIM_ONCE:
        st.warning(f"Program klasöründe “{_yb}” bölümünün bazı dosyaları eksik ({', '.join(_eksik[:5])}{' …' if len(_eksik) > 5 else ''}); bu bölüm "
                   "kapalı. Programı güncelleme paketiyle ya da tam paketle yeniden kurun.", icon="⚠️")
    st.error("Kurulum eksik olduğu için ilk açılış (lisans kabulü / ilk şifre) başlatılmadı. Programı güncelleme paketiyle ya da tam "
             "paketle yeniden kurup yeniden açın; verileriniz değişmez.")
    st.stop()

PROGRAM_ADI = _program_adi()
TURKCE_JS = ceviri.TURKCE_JS

# Okulist simgeleri (onay 14.12.2026): halkanın dolu parça sayısı ürünü gösterir – Analiz 1, Kayıt 2, Kampüs 3, Tam 4 (modul.simge_yolu)
SIMGE_ANALIZ = modul.simge_yolu(0, "png")
SIMGE = modul.simge_yolu(PROGRAM_ADI, "png")
st.set_page_config(page_title=PROGRAM_ADI, page_icon=str(SIMGE) if SIMGE.exists() else "📊", layout="wide")


@st.cache_resource(show_spinner=False)
def _acilis_basligi_bir_kez(ad):
    """ (21.12.2026): tarayıcı sekmesi, sayfa yüklenirken Streamlit'in açılış sayfasındaki (index.html) başlığı
    gösterir. Kurulu programda pencere.py her açılışta bu başlığı ürünün adıyla yazar; program pencere.py'siz başlatılınca (geliştirme
    ortamı, önizleme) eski ad kalıyordu. Aynı düzeltme süreç başına (ve ad değişince) bir kez burada da yapılır; hata programı durdurmaz."""
    try:
        import sys as _sys
        import pencere as _pencere
        return _pencere.acilis_basligi(_sys.executable, ad)
    except Exception:
        return False


_acilis_basligi_bir_kez(PROGRAM_ADI)


# Okulist logoları (17.12.2026, seçim): kenar menüsünün üstünde ve ana sayfanın başında kurulu ürünün logosu, giriş ve lisans
# ekranında sloganlı ana logo; temaya göre açık / koyu zemin sürümü. Logo dosyası yoksa yazılı ada / simgeye dönülür (modul.logo_yolu).
def _koyu_tema():
    return tema.koyu_mu()          # V.1.1.6: Ayarlar › Görünüm'deki seçim (tarayıcı tercihi değil)


def ana_logo(genislik=320):
    """Giriş ve lisans ekranının başı: sloganlı ana logo; dosyası yoksa ürün simgesi. Dönen: logo gösterildi mi."""
    yol = modul.logo_yolu(None, _koyu_tema())
    if yol:
        st.image(str(yol), width=genislik)
        return True
    if SIMGE.exists():
        st.image(str(SIMGE), width=72)
    return False


def urun_logo_yolu():
    """Kurulu ürünün logosu (PROGRAM_ADI'ndan: Okulist Analiz / Kayıt / Kampüs / Tam) ya da None."""
    return modul.logo_yolu(PROGRAM_ADI, _koyu_tema())

# Veri girişi yapılan alanlar sarı zeminle gösterilir (anahtarı "giris_" ile başlayan alanlar).
GIRIS_RENGI = "#fff3bf"
BELGE_RENGI = "#dbeafe"
BOS_RENGI, BOS_KENAR = "#f8fafc", "#cbd5e1"      # boş kalmış giriş kutusu (02.12.2026; 12.12.2026 pembeden açık griye – hata gibi görünüyordu)
st.markdown(f"""<style>
[class*="st-key-giris_"] div[data-baseweb="input"],
[class*="st-key-giris_"] div[data-baseweb="base-input"],
[class*="st-key-giris_"] div[data-baseweb="textarea"],
[class*="st-key-giris_"] input,
[class*="st-key-giris_"] textarea {{
    background-color: {GIRIS_RENGI} !important;
    color: #1f2937 !important;
}}
[class*="st-key-giris_"] button {{ background-color: {GIRIS_RENGI} !important; color: #1f2937 !important; }}
.giris-aciklama span {{ background-color: {GIRIS_RENGI}; color: #1f2937; padding: 1px 8px;
    border: 1px solid #e6cf6a; border-radius: 4px; }}
/* Belgeden (fatura / beyanname) gelen değer: alan boşken içinde mavi görünür ve hesaplarda kullanılır;
   üzerine yazılınca sarı (elle girilen) olur, silinince yeniden belgedeki değer kullanılır. */
[class*="belge"] input:placeholder-shown, [class*="belge"] div[data-baseweb="input"]:has(input:placeholder-shown) {{
    background-color: {BELGE_RENGI} !important; }}
[class*="belge"] input::placeholder {{ color: #1d4ed8 !important; opacity: 1 !important; font-weight: 600; }}
.giris-aciklama span.belge {{ background-color: {BELGE_RENGI}; color: #1d4ed8; border-color: #93c5fd; font-weight: 600; }}
/* Boş giriş kutusu farklı renkte (istek 02.12.2026). Yalnız sayfa
   içindeki yazı / sayı / metin kutuları; kenar menüsü (arama), sarı veri giriş alanları (giris_) ve belgeden gelen değer (mavi) hariç.
   React kutunun value özniteliğini içerikle eşit tuttuğu için value="" boş kutudur. Şifre kutuları hariç. (Streamlit 1.67 yapısı:
   stTextInputRootElement / stNumberInputContainer – ölçüldü.) */
[data-testid="stMain"] [data-testid="stElementContainer"]:not([class*="st-key-giris_"]):not([class*="belge"])
    :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"]):has(input[value=""]:not([type="password"]):not(:focus)) {{
    background-color: {BOS_RENGI} !important; border-color: {BOS_KENAR} !important; }}
[data-testid="stMain"] [data-testid="stElementContainer"]:not([class*="st-key-giris_"]):not([class*="belge"])
    :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"]):has(input[value=""]:not([type="password"]):not(:focus))
    :is(input, div, button) {{ background-color: transparent !important; }}
/* Geniş ekran (istek 02.12.2026, 3K monitör): sayfa içeriği en çok 1680 px genişlikte ve ortada; dar ekranda değişmez. */
@media (min-width: 2000px) {{
    [data-testid="stMainBlockContainer"], [data-testid="stMain"] .block-container {{
        max-width: 1680px; margin-left: auto !important; margin-right: auto !important; }}
}}
{gorunum.TEMA_CSS}
{arayuz.CSS}
</style>""", unsafe_allow_html=True)
# Yazdırma (V.1.2): Ctrl+P'de menü, üst çubuk, düğmeler ve arka plan basılmaz; listenin tamamı için Excel'e yönlendiren not basılır
# (tablo kutusu yalnız ekranda görünen satırları çizer, yazdırma kuralı bunu değiştiremez).
st.html("""<style>@media print {
 [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"], [data-testid="stHeader"], [data-testid="stToolbar"],
 [data-testid="stStatusWidget"], [data-testid="stButton"], [data-testid="stDownloadButton"], [data-testid="stFileUploader"] { display: none !important; }
 html, body, .stApp, .stApp::before, .stApp::after, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stMainBlockContainer"] {
  background: #fff !important; background-image: none !important; box-shadow: none !important; }
 .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { position: static !important; height: auto !important; overflow: visible !important; }
 [data-testid="stMainBlockContainer"] { max-width: none !important; padding: 0 !important; }
 [data-testid="stMainBlockContainer"]::before { content: "Tabloların yalnız ekranda görünen satırları basılır. Listenin tamamı için ekrandaki Excel ya da yazdırılacak sayfa düğmesini kullanın.";
  display: block; font-size: 9pt; color: #333; margin-bottom: 8pt; }
 [data-testid="stDataFrame"], [data-testid="stMetric"], [data-testid="stVegaLiteChart"] { break-inside: avoid; }
}</style>""")
# Telefon (istek 27.11.2026):
# (1) Dar ekranda menüden bir sayfa seçilince menü kendiliğinden kapanır (yoksa sayfanın üstünde açık kalıyordu).
# (2) iPhone / iPad: Safari, küçük yazılı bir giriş kutusuna dokunulunca sayfayı kendiliğinden büyütüp öyle bırakıyordu (ilk
#     girişte sayfa ekrana sığmıyordu). maximum-scale=1 bu kendiliğinden büyütmeyi kapatır ve büyümüş sayfayı ekrana sığdırır;
#     iOS'ta kullanıcı yine iki parmakla büyütebilir. Yalnız iOS'ta uygulanır (Android'de elle büyütmeyi engellerdi).
# Kutunun kendisi gizlidir: sayfada boşluk bırakmaz (masaüstü görünümü değişmez).
st.html("<style>[data-testid='stElementContainer']:has(#mab-telefon) { display: none; }</style><span id='mab-telefon'></span>"
        "<script>(function () { if (!window.__mabMenuKapat) { window.__mabMenuKapat = true;"
        " document.addEventListener('click', function (e) { if (window.innerWidth > 640) return;"
        " var a = e.target.closest && e.target.closest(\"[data-testid='stSidebar'] [data-testid='stPageLink-NavLink']\"); if (!a) return;"
        " setTimeout(function () { var d = document.querySelector(\"[data-testid='stSidebarCollapseButton'] button\"); if (d) d.click(); }, 150);"
        " }, true); }"
        " var ios = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);"
        " if (!ios) return; var m = document.querySelector('meta[name=viewport]');"
        " if (m && m.content.indexOf('maximum-scale') < 0) m.content = m.content + ', maximum-scale=1'; })();</script>",
        unsafe_allow_javascript=True)
SALT_OKUNUR = {"background-color": "#eceff3", "color": "#5b6470"}


def giris_aciklamasi(tablo=False, belge=False):
    """Sayfadaki veri giriş alanlarının nasıl gösterildiğini açıklar."""
    metin = "<span>Sarı alanlar</span> veri girişi içindir."
    if belge:
        metin += (" <span class=\"belge\">Mavi değerler</span> faturalardan ya da beyannameden kendiliğinden gelir ve "
                  "hesaplarda kullanılır; değiştirmek için üzerine yazın (sarı olur), belgedeki değere dönmek için "
                  "içini silin.")
    if tablo:
        metin += (" Tablolarda gri sütunlar değiştirilemez; beyaz sütunlardaki hücrelere "
                  "tıklayarak giriş yapılır.")
    st.markdown(f'<div class="giris-aciklama">{metin}</div>', unsafe_allow_html=True)


def tablo_girisi(df, salt_okunur):
    """Düzenlenebilir tablolarda değiştirilemeyen sütunları gri gösterir."""
    return df.style.set_properties(subset=[s for s in salt_okunur if s in df.columns], **SALT_OKUNUR)

# "localized": tarayıcının dil ayarına göre binlik ayırıcı (Türkçe: 1.234.567,89). Nesneler arayuz'da modül sabitidir
# (kimlikle tanınır; her çalıştırmada yenisi üretilirse aynı anda çalışan oturumlar sayı biçimini kaybeder – 27.11.2026)
PARA = arayuz.PARA
TAM = arayuz.TAM
arayuz.kur()     # tablolarda tarih / sayı biçimi ve boş hücre; uzun açıklamalar açılır yazı; ortak tarih kutusu
simge.kur()      # tek simge ailesi (V.1.2)
arayuz.tarih_engelini_sifirla()
GOSTERIM_SINIRI = 5000
EKSEN = alt.Axis(labelExpr="replace(format(datum.value, ',.0f'), /,/g, '.')")
OTOMATIK = "↩ Otomatiğe bırak"
FIRMA_GRUBU_YOK = "(yok)"

SAHIPLIK = "Tüm hakları Dijital Eğitim'e aittir."
ONERI_UYARISI = ("Bu döküm programın önerisidir; muhasebe kaydı, beyanname ve vergi kararları için kontrol edilmeli, nihai "
                 "karar mali müşavirce verilmelidir. İkazlar inceleme işaretidir, kanıt değildir.")
UCUNCU_TARAF = ("Programla birlikte dağıtılan açık kaynak bileşenler kendi lisanslarına tabidir "
                "(program klasöründeki LISANSLAR.txt).")
SAG_TIK_IPUCU = ("Bir faturanın satırına sağ tıklarsanız faturanın görüntüsü (e-Fatura / PDF görünümü) ayrı bir "
                 "pencerede açılır.")
# Tablolarda fatura satırına sağ tık → faturanın görüntüsü ("Fatura ayrıntısı" sayfası, gorunum=1) ayrı pencerede (popup). Tablolar tuval (canvas) üzerine
# çizildiği için tıklanan satır, tablonun erişilebilirlik tablosundan (görünen satırların metni) bulunur:
# başlık ve satır yüksekliği eşittir (Streamlit varsayılanı 35 piksel). "Fatura No" sütunu olmayan tabloda
# tarayıcının olağan menüsü açılır. "Önceki fatura" / "Sonraki fatura" sütunlu tabloda iki fatura birlikte açılır.
# (21.12.2026): klavye kısayolları – yerel betik, dış servis yok. Yazı kutusundayken “/” ve Alt+N çalışmaz.
# “/” üstteki arama kutusu · Alt+N sayfanın “yeni” işi (önce `kisayol_yeni` anahtarlı düğme, sonra artı (add) simgeli ilk düğme, sonra “Yeni …”
# sekmesi) · Ctrl+Enter açık formun birincil kaydetme düğmesi (imleç bir formdaysa onun gönder düğmesi; değilse sayfada TEK birincil düğme
# varsa o; birden çoksa hiçbir şey yapmaz – yanlış düğmeye basmasın). Önce kutudan çıkılır ki yazılan değer kaydedilsin.
KISAYOL_JS = """<script>
(function () {
  var w = window.parent && window.parent.document ? window.parent : window, d = w.document;
  // V.1.1.4: sayfa dili Türkçe – büyük harfe çevrilen menü başlıklarında i → İ (EĞİTİM, VERİ VE AYARLAR)
  if (d.documentElement.lang !== 'tr') d.documentElement.lang = 'tr';
  if (w.__okulistKisayol) return;
  w.__okulistKisayol = true;
  function gorunur(e) { return e && e.offsetParent !== null && !e.disabled; }
  function anaAlan() { return d.querySelector('[data-testid="stMain"]') || d.body; }
  function yaziKutusu(e) {
    if (!e) return false;
    var t = (e.tagName || '').toLowerCase();
    return t === 'input' || t === 'textarea' || t === 'select' || e.isContentEditable;
  }
  function tikla(b) { if (b) { b.click(); return true; } return false; }
  d.addEventListener('keydown', function (e) {
    var a = d.activeElement;
    if (e.key === '/' && !e.ctrlKey && !e.altKey && !e.metaKey && !yaziKutusu(a)) {
      var k = d.querySelector('.st-key-genel_arama input');
      if (gorunur(k)) { e.preventDefault(); k.focus(); k.select(); }
      return;
    }
    if (e.altKey && !e.ctrlKey && !e.metaKey && (e.code === 'KeyN' || e.key === 'n' || e.key === 'N') && !yaziKutusu(a)) {
      var m = anaAlan(), b = Array.prototype.find.call(m.querySelectorAll('[class*="st-key-kisayol_yeni"] button'), gorunur);
      if (!b) b = Array.prototype.find.call(m.querySelectorAll('button'), function (x) {
        var s = x.querySelector('[data-testid="stIconMaterial"]');
        return gorunur(x) && s && s.textContent.trim() === 'add'; });
      if (!b) b = Array.prototype.find.call(m.querySelectorAll('[role="tab"]'), function (x) {
        return gorunur(x) && /^Yeni\\b/.test(x.textContent.trim()) && x.getAttribute('aria-selected') !== 'true'; });
      if (b) { e.preventDefault(); b.click(); }
      return;
    }
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.altKey) {
      var f = a && a.closest ? a.closest('[data-testid="stForm"]') : null, hedef = null;
      if (f) hedef = Array.prototype.find.call(f.querySelectorAll('[data-testid^="stBaseButton-primary"], [data-testid="stBaseButton-secondaryFormSubmit"]'), gorunur);
      if (!f && !yaziKutusu(a)) return;     // V.1.2: imleç yazı kutusunda değilken ana düğmeye basılmaz
      if (!hedef) {
        var p = Array.prototype.filter.call(anaAlan().querySelectorAll('[data-testid="stBaseButton-primary"]'), gorunur);
        if (p.length === 1) hedef = p[0];
      }
      if (!hedef || hedef.closest('[class*="st-key-onay-"],[class*="st-key-sf_onayla"],[class*="st-key-sfd_onayla"],[class*="st-key-dgo-"],[class*="st-key-lc_uret"]')) return;     // sözleşme onayı ve Luca dosyası: yalnız tıklanarak
      e.preventDefault();
      if (a && a.blur) a.blur();
      setTimeout(function () { tikla(hedef); }, 350);
    }
  }, true);
})();
</script>"""


SAG_TIK_JS = """<script>
(function () {
  if (window.__faturaSagTik) return;
  window.__faturaSagTik = true;
  document.addEventListener('contextmenu', function (e) {
    var g = e.target.closest && e.target.closest('[data-testid="stVegaLiteChart"], .vega-embed');
    if (g) {          // grafiklerde sağ tık = çift tık (ör. Firma grafiğinde firmanın karnesi)
      e.preventDefault();
      e.target.dispatchEvent(new MouseEvent('dblclick', { bubbles: true, cancelable: true, clientX: e.clientX,
        clientY: e.clientY, screenX: e.screenX, screenY: e.screenY, view: window }));
      return;
    }
    var d = e.target.closest && e.target.closest('[data-testid="stDataFrame"]');
    if (!d) return;
    var s = d.querySelector('.dvn-scroller'), t = d.querySelector('table');
    if (!s || !t) return;
    var n = parseInt(t.getAttribute('aria-rowcount') || '0', 10);
    if (n < 2) return;
    var rh = s.scrollHeight / n, r = s.getBoundingClientRect(), y = e.clientY - r.top;
    if (y < rh || y > s.clientHeight) return;
    var satir = Math.floor((y - rh + s.scrollTop) / rh);
    var tr = t.querySelector('tr[aria-rowindex="' + (satir + 2) + '"]');
    if (!tr) return;
    var basliklar = Array.prototype.slice.call(t.querySelectorAll('th'));
    function deger(ad) {
      var h = basliklar.find(function (x) { return x.textContent.trim().toLowerCase() === ad; });
      if (!h) return '';
      var td = tr.querySelector('td[aria-colindex="' + h.getAttribute('aria-colindex') + '"]');
      return td ? td.textContent.trim() : '';
    }
    var nolar = [], tarihler = [];
    [['fatura no', 'tarih'], ['önceki fatura', 'önceki tarih'], ['sonraki fatura', 'sonraki tarih']].forEach(function (c) {
      var no = deger(c[0]);
      if (no) { nolar.push(no); tarihler.push(deger(c[1])); }
    });
    if (!nolar.length) return;
    e.preventDefault();
    var adres = window.location.origin + '/fatura-ayrinti?no=' + encodeURIComponent(nolar.join(',')) +
      '&tarih=' + encodeURIComponent(tarihler.join(',')) + '&gorunum=1' +
      (window.__okulistOrnek ? '&ornek=' + encodeURIComponent(window.__okulistOrnek) : '');
    var gen = Math.min(1000, screen.availWidth - 40), yuk = screen.availHeight - 60;
    window.open(adres, 'fatura_' + nolar.join('_').replace(/[^A-Za-z0-9_]/g, ''),
      'popup=yes,width=' + gen + ',height=' + yuk + ',left=' + Math.max(0, (screen.availWidth - gen) / 2) + ',top=10');
  }, true);
})();
</script>"""
OLCULER = {
    "TL (fatura tarihindeki)": "TL",
    "USD": "USD",
    "Bugünkü TL (USD ile güncellenmiş)": "GUNCEL",
}
KURUM_SUTUNLARI = {
    "sinif": "Sınıf (derslik)", "ogrenci": "Öğrenci", "ogretmen": "Öğretmen",
    "personel": "İdari / destek personeli", "bina": "Bina", "alan": "Kapalı alan (m²)",
    "not_": "Not",
}


@st.cache_data(show_spinner=False, max_entries=300)
def hesapla(surum, modul, ad, *args):
    """Bir hesabı çalıştırır; veri değişmedikçe sonucu saklar."""
    con = vt.baglan()
    try:
        return getattr({"analiz": analiz, "demirbas": demirbas, "ikaz": ikaz, "satis": satis, "takip": butce_takip}[modul], ad)(con, *args)
    finally:
        con.close()


def a(surum, ad, *args):
    return hesapla(surum, "analiz", ad, *args)


def son_secim(anahtar, grafik, tablo, tablo_kaydir=False):
    """Grafikte (çift / sağ tık) ya da tabloda en son seçilen öğe. Dönen: (seçili, ekran kaydırılsın mı)."""
    onceki = st.session_state.get(anahtar + "_onceki", (None, None))
    secili, kaydir = st.session_state.get(anahtar), False
    if grafik != onceki[0] and grafik:
        secili, kaydir = grafik, True
    elif tablo != onceki[1]:
        secili, kaydir = tablo, bool(tablo) and tablo_kaydir
    st.session_state[anahtar + "_onceki"], st.session_state[anahtar] = (grafik, tablo), secili
    return secili, kaydir


def kaydir_capa(capa, kaydir):
    """Karnenin başına çapa koyar; kaydir ise ekran oraya kayar (betik her seferinde farklı olsun diye zaman eklenir)."""
    st.html(f'<div id="{capa}"></div>')
    if kaydir:
        st.html(f"<script>/* {time.time()} */ setTimeout(function () {{ var k = document.getElementById('{capa}'); "
                "if (!k) return; var m = k.closest('[data-testid=\"stMain\"]') || document.scrollingElement; "
                "var y = k.getBoundingClientRect().top - m.getBoundingClientRect().top + m.scrollTop - 12; "
                "y = Math.max(0, y); m.scrollTo({top: y, behavior: 'smooth'}); "
                "setTimeout(function () { if (Math.abs(m.scrollTop - y) > 40) m.scrollTop = y; }, 900); }, 450);</script>",
                unsafe_allow_javascript=True)


def birim_etiketi(f):
    return {"TL": "TL", "USD": "USD", "GUNCEL": "TL (bugün)"}[f[1]]


SOLUK = "#c7ced8"


def renk_olcegi(mevcut, tum_gruplar, vurgu=None):
    """Her grubun rengi bütün grafiklerde aynı kalır. vurgu: verilirse yalnız bu gruplar kendi renginde, diğerleri soluk gri
    (22.11.2026: 20 ayrı renk göz tarafından ayırt edilemiyordu; büyük gruplar öne çıkar)."""
    ek = iter(g.EK_RENKLER * 10)
    harita = {ad: g.RENKLER.get(ad) or next(ek) for ad in tum_gruplar}
    alan = [ad for ad in tum_gruplar if ad in set(mevcut)]
    return alt.Scale(domain=alan, range=[tema.seri(harita[x]) if vurgu is None or x in vurgu else SOLUK for x in alan])


def donem_etiketi(k):
    """Dönem anahtarı (2026 / '2026') -> '2026–27' (ayarlardaki hesap dönemine göre)."""
    return dn.etiket(k, BAS_AY)


def donem_secimi(yillar, anahtar, kutu=st):
    """Hesap dönemi seçimi; seçilen dönemin anahtarını ('2026') ya da None (tüm dönemler) döndürür."""
    # hesap dönemi eylülde başlıyorsa seçim öbür izleme sayfalarına taşınır (V.1.2); takvim yılında dönem numarası başka aralığı anlatır
    secim = ao.donem_kutusu(anahtar, sorted((int(y) for y in yillar), reverse=True), kutu, bos="Tüm dönemler", bicim=donem_etiketi, tasi=BAS_AY == 9,
                            help=f"Hesap dönemi {dn.aciklama(BAS_AY)}. Ayarlar sayfasından değiştirilebilir.")
    return None if secim is None else str(secim)


def kapali_liste_notu(con, f, yil=None, grup=None):
    """Seçimde kapalı ay varsa: liste canlıdır, kapanmış ayın bütçe rakamı saklıdır; iki tutar farklıysa fark (V.1.2.1)."""
    kb = vt.kapali_butce()
    metin = kb.liste_notu(con, f[0], *(dn.aralik(yil, BAS_AY) if yil else (None, None)), grup=grup) if kb else None
    if metin:
        (st.info if " TL" in metin or "(TL)" in metin else st.caption)(metin)


def kapsam_notu(durum, f):
    olcu = f[1]
    notlar = []
    if olcu == "USD":
        notlar.append("USD: fatura tarihinden önceki iş günü TCMB döviz alış kuruyla.")
    elif olcu == "GUNCEL":
        notlar.append(f"Bugünkü TL: USD karşılığı × güncel kur ({tl(f[2], 4)} TL). "
                      "Enflasyonun etkisini kabaca giderir.")
    else:
        notlar.append("TL tutarlar fatura tarihindeki değerdir; enflasyon nedeniyle yıllar "
                      "arası doğrudan karşılaştırılamaz.")
    if durum["iade"]:
        notlar.append(f"{durum['iade']} iade faturası eksi tutarla ilgili alışı netler.")
    if durum["kursuz"]:
        notlar.append(f"{durum['kursuz']} faturanın kuru bulunamadı.")
    st.caption("Tutarlar gider tutarıdır (KDV hariç).", help="Gider tutarı = vergiler dahil tutar − KDV; ÖİV, ÖTV gibi vergiler dahildir. " + " ".join(notlar))


def excel_baytlari(sayfalar, kunye=""):
    """{sayfa adı: DataFrame} -> .xlsx içeriği."""
    tampon = io.BytesIO()
    kullanilan = set()
    with pd.ExcelWriter(tampon, engine="openpyxl") as yazici:
        for ad, df in sayfalar.items():
            df = vt.tablo_denetim_karakterlerini_at(df)          # denetim karakteri Excel dosyasını bozar (openpyxl hata verir)
            df = arayuz.iso_tarihleri_cevir(df)                 # ISO metin tarih sütunu Excel'e tarih hücresi gider (15.12.2026)
            temiz = arayuz.excel_sayfa_adi(ad, kullanilan)      # yasak işaret, 31 harf, tekrar (02.12.2026)
            df.to_excel(yazici, sheet_name=temiz, index=False)
            ws = yazici.sheets[temiz]
            ws.freeze_panes = "A2"
            for i, sutun in enumerate(df.columns, start=1):
                harf = ws.cell(row=1, column=i).column_letter
                uzunluk = max([len(str(sutun))] + [len(str(v)) for v in df[sutun].head(200)])
                ws.column_dimensions[harf].width = min(max(10, uzunluk + 2), 60)
                if pd.api.types.is_float_dtype(df[sutun]):
                    for hucre in ws[harf][1:]:
                        hucre.number_format = "#,##0.00"
                elif pd.api.types.is_datetime64_any_dtype(df[sutun]):      # Excel'de de gün.ay.yıl (tarih türü kalır)
                    saatli = bool(((df[sutun].dropna().dt.hour != 0) | (df[sutun].dropna().dt.minute != 0)).any())
                    for hucre in ws[harf][1:]:
                        hucre.number_format = "dd.mm.yyyy hh:mm" if saatli else "dd.mm.yyyy"
                elif pd.api.types.is_object_dtype(df[sutun]):     # karışık sütun (çevrilemeyen ISO metin + tarih; 15.12.2026): tarih hücreleri yine gün.ay.yıl
                    for hucre in ws[harf][1:]:
                        if isinstance(hucre.value, (datetime, date)):
                            hucre.number_format = ("dd.mm.yyyy hh:mm" if isinstance(hucre.value, datetime) and (hucre.value.hour or hucre.value.minute)
                                                   else "dd.mm.yyyy")
            arayuz.formul_korumasi(ws)
            ws.auto_filter.ref = ws.dimensions
            ws.cell(row=ws.max_row + 2, column=1, value=ONERI_UYARISI).font = Font(italic=True, color="666666")
            arayuz.kunye_yaz(ws, kunye)
            # sahiplik ibaresi dışarı verilen çıktılarda yok (karar 27.11.2026)
            ws.oddFooter.right.text = "Sayfa &P / &N"
        yazici.book.properties.creator = "Okulist"             # sahiplik ibaresi dışarı verilen dosyanın özelliklerinde de yok
    return tampon.getvalue()


def excel_dugmesi(sayfalar, dosya_adi, anahtar):
    kunye = arayuz.rapor_kunyesi()
    st.download_button(
        "⬇️ Excel olarak indir", lambda: excel_baytlari(sayfalar, kunye),
        file_name=f"{dosya_adi}_{date.today():%Y%m%d}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=anahtar)


def _bos_mu(v):
    return v is None or (isinstance(v, float) and pd.isna(v)) or v == ""


# =============================================================== fatura yükle
def klasordeki_dosyalar(klasor):
    return sorted(
        p for p in Path(klasor).rglob("*")
        if p.is_file() and fatura_parser.okunur_dosya_mi(p.name)
    )


def yukle_ve_yenile(con, kaynaklar, klasorden=False, ayarlar=None, klasor=None):
    """Dosyaları okur, sonucu saklar ve sayfayı yeniler. Veri tabanı başka işlemdeyse sade ileti yazar; hiçbir şey değişmez (26.12.2026)."""
    tamam, sonuc = _yukle(con, kaynaklar, klasorden, ayarlar)
    if tamam:
        st.session_state["son_sonuc"] = sonuc
        if klasor:
            st.session_state["klasor_secildi"] = klasor
        st.rerun()


@arayuz.kesilmez            # yükleme başlayınca sayfa kesilmez; aynı düğmeye art arda basış ikinci bir yükleme başlatmaz
def _yukle(con, kaynaklar, klasorden, ayarlar):
    try:
        return True, ice_aktar(con, kaynaklar, klasorden, ayarlar)
    except vt.VeriMesgul as e:
        st.error(str(e))
        return False, None


def ice_aktar(con, kaynaklar, klasorden=False, ayarlar=None):
    """kaynaklar: (ad, içeriği_okuyan_fonksiyon) çiftlerinden oluşan liste. Asıl iş vt.ice_aktar'da.
    klasorden=True yalnız sunucu bilgisayardaki klasör / dosya seçiminden okurken verilir; yüklenen dosyanın adı yol sayılmaz."""
    cubuk = st.progress(0.0, text="Faturalar okunuyor…")
    try:
        # kur_indir=False: fatura yüklerken internete çıkılmaz (internet yalnız düğmeye basınca); eksik kur
        # varsa sonuçta “Kurları güncelle” düğmesi gösterilir
        sonuc = vt.ice_aktar(con, kaynaklar, ilerleme=lambda oran, metin: cubuk.progress(oran, text=metin), kur_indir=False,
                             klasorden=klasorden, ayarlar=ayarlar)
        _irsaliyeleri_kaydet(sonuc)
        st.session_state.pop("kurum_sorusu_kaynak", None)
        if sonuc.get("kurum_sorusu"):
            # yanıt gelince yalnız yüklenmeyen faturaların dosyaları yeniden okunur (klasörden: yol; yüklemede: içerik bellekte)
            adlar = set(sonuc["kurum_sorusu"]["kaynaklar"])
            st.session_state["kurum_sorusu_kaynak"] = {
                "klasorden": klasorden,
                "dosyalar": [(ad, None if klasorden else oku()) for ad, oku in kaynaklar
                             if (ad if klasorden else vt.yukleme_adi(ad)) in adlar]}
        return sonuc
    finally:
        cubuk.empty()


def _kurum_sorusu(con, ks):
    """Fatura yön sorusu (karar 11.12.2026): faturadaki iki taraftan hangisinin kurum olduğu kesin bilinmiyorsa
    faturalar yüklenmez; “‹unvan› sizin kurumunuz mu?” sorulur. Evet: kurum saklanır, faturalar yeniden okunur. Hayır: o firma yeniden
    sorulmaz, faturalar yüklenmez."""
    st.warning(f"⚠️ {tl(ks['fatura'])} faturanın yönü belirlenemedi: faturadaki iki taraftan hangisinin kurumunuz olduğu henüz bilinmiyor "
               "(alış mı, sizin kestiğiniz satış / iade mi). Bu faturalar **yüklenmedi**.")
    if not ks["adaylar"]:
        st.info("Sorulacak başka firma kalmadı. Kurumunuzu **Veri ve ayarlar › Kurum bilgileri › Şubeler**'de tanımlayıp bu faturaları yeniden yükleyin.")
        return
    for vkn, unvan, n in ks["adaylar"]:
        c1, c2, c3 = st.columns([6, 1, 1], vertical_alignment="center")
        c1.markdown(f"**{unvan}** (vergi no {vkn}; {tl(n)} faturada taraf) **sizin kurumunuz mu?**")
        if c2.button("Evet", key=f"kurum_evet_{vkn}", type="primary", disabled=ANALIZ_SALT_OKUNUR, width="stretch"):
            _kurum_yanitla(con, vkn, True)
        if c3.button("Hayır", key=f"kurum_hayir_{vkn}", disabled=ANALIZ_SALT_OKUNUR, width="stretch"):
            _kurum_yanitla(con, vkn, False)


def _kurum_yanitla(con, vkn, evet):
    vt.kurum_onayi_yaz(con, vkn, evet)
    con.commit()
    kay = st.session_state.get("kurum_sorusu_kaynak") or {}
    klasorden = bool(kay.get("klasorden"))
    if klasorden:
        kaynaklar = [(ad, Path(ad).read_bytes) for ad, _ in kay.get("dosyalar", []) if Path(ad).is_file()]
    else:
        kaynaklar = [(ad, (lambda v=v: v)) for ad, v in kay.get("dosyalar", [])]
    if kaynaklar:
        yukle_ve_yenile(con, kaynaklar, klasorden=klasorden)
        return              # başka işlem sürüyor: ileti ekranda kalır, soru yeniden sorulur
    st.rerun()


def _irsaliyeleri_kaydet(sonuc):
    """Fatura dosyalarının arasından çıkan irsaliyeler: kaydı ve yetki denetimi ilgili bölümün dosyasında; bölüm yoksa yalnız sayılır."""
    okunan = sonuc.pop("irsaliyeler", None) or []
    sonuc["irsaliye"] = len(okunan)
    if okunan and yms:
        yms.irsaliyeleri_kaydet_yuklemede(sonuc, okunan, KULLANICI if KAYIT_ACIK else None)


def sayfa_yukle(con, surum, durum, f):
    st.title("Fatura Yükle")
    sube_sayfa.onceki_ayrim_notu(con)       # önceki sürümde şubelere ayrılmış kurum: klasörü bir kez yeniden okutun (28.11.2026)
    st.subheader("Klasörden oku")
    st.caption("Çok sayıda fatura için en hızlı yol: klasörün içindeki bütün alt klasörler taranır, XML, UBL ve ZIP dosyaları okunur.",
               help="Aynı fatura ikinci kez eklenmez. Klasörden okunan faturaların **görüntüsü** (Fatura ayrıntısı › Faturayı göster) açılabilir; program "
                    "XML'in kopyasını tutmaz, yalnız dosyanın yerini not eder.")
    if vt.yarim_yukleme(con):
        _kalan_dosya = vt.yarim_dosya_sayisi(con)
        st.warning("Fatura yüklemesi yarım kaldı (program kapanmış ya da başka bir işlem araya girmiş olabilir)"
                   + (f"; {tl(_kalan_dosya)} dosya okunmadı" if _kalan_dosya else "") + ". Aynı klasörü ya da dosyaları "
                   "bir kez daha okutun: kayıtlı faturalar yeniden eklenmez, kalanlar tamamlanır. Bu uyarı, o dosyaların hepsi okununca kalkar.")
        if st.button("Bu dosyaları yüklemeyeceğim, uyarıyı kaldır", key="yarim_kapat",
                     help="Dosyalar silindiyse ya da başka yere taşındıysa kullanın. Kayıtlı faturalara dokunulmaz."):
            vt.yarim_yukleme_kapat(con)
            st.rerun()
    tamamla, tamam_klasor = False, vt.fatura_klasoru_tahmini(con)
    eksik_yer, eksik_irs = con.execute(
        "SELECT SUM(dosya_adi IS NULL OR dosya_adi NOT LIKE '_:%' AND dosya_adi NOT LIKE '\\\\%'), "
        "SUM(COALESCE(okuma, 0) < ?) FROM faturalar", [vt.OKUMA_SURUMU]).fetchone()
    # V.1.1.4: tarayıcıdan yüklenen faturanın dosya yeri hiç olmaz – yalnız bu eksikse kalıcı mavi kutu yerine kısa not
    if eksik_yer and not eksik_irs:
        st.caption(f"{tl(eksik_yer)} fatura tarayıcıdan yüklendiği için programda görüntüsü açılmaz (Fatura ayrıntısı › Faturayı göster). "
                   "Görüntüsünü açmak isterseniz bu faturaların klasörünü bir kez buradan okutun; faturalar yeniden eklenmez.")
    if eksik_irs:
        st.info(f"{tl(eksik_irs)} faturanın irsaliye / ÖİV / vade / tevkifat bilgisi henüz yok. "
                "Fatura klasörünüzü bir kez daha buradan okutun: kayıtlı faturalar yeniden eklenmez, yalnız bu bilgiler tamamlanır.")
    if eksik_yer or eksik_irs:
        if tamam_klasor:
            tamamla = st.button("🔄 Eksik bilgileri şimdi tamamla", type="primary", key="eksik_tamamla",
                                help=f"Son okunan fatura klasörü yeniden taranır: {tamam_klasor}")
            st.caption(f"Klasör: {tamam_klasor}")
    if "klasor_secildi" in st.session_state:          # seçim penceresinden gelen yol kutuya yazılır
        st.session_state["giris_klasor"] = st.session_state.pop("klasor_secildi")
    elif "giris_klasor" not in st.session_state:
        st.session_state["giris_klasor"] = vt.ayar_oku(con, "son_fatura_klasoru") or ""
    # 24.11.2026: klasör yolu, seçim pencereleri ve klasörden okuma yalnız sunucu bilgisayarın kendisinde.
    # Ağdan / telefondan bağlanan kullanıcı sunucunun diskini ya da ağ yollarını (\\sunucu\paylaşım) okutamaz; dosyaları sürükleyip bırakır.
    yerel = YEREL_ERISIM
    if not yerel:
        st.caption("Klasörden okuma ve “Klasör seç” yalnız programın kurulu olduğu bilgisayarda açıktır. Bu bilgisayardan "
                   "faturaları aşağıdaki “sürükleyip bırakın” bölümüyle yükleyin.")
        tamamla = False
    k1, k2, k3 = st.columns([4, 1.3, 1.3], vertical_alignment="bottom")
    klasor = k1.text_input("Klasör yolu", placeholder=r"Örnek: D:\Faturalar\e-Fatura XML (yapıştırın ya da seçin)",
                           key="giris_klasor", disabled=not yerel)
    sec_klasor = k2.button("📂 Klasör seç", width="stretch", disabled=not yerel,
                           help="Bilgisayarınızdan fatura klasörünü seçin; seçince hemen okunur.") and yerel
    sec_dosya = k3.button("📄 Dosya seç", width="stretch", disabled=not yerel,
                          help="Bir ya da birden çok XML / UBL / ZIP dosyası seçin; seçince hemen okunur.") and yerel
    oku = st.button("Klasörü oku", type="primary", disabled=not yerel,
                    help="Yolu yapıştırdıktan sonra Enter'a basmanız gerekmez; doğrudan bu düğmeye tıklayın.") and yerel
    bas = klasor.strip().strip('"') or vt.ayar_oku(con, "son_fatura_klasoru")

    def klasoru_oku(yol):
        if not yol.is_dir():
            st.error("Bu klasör bulunamadı. Yolu kontrol edin.")
            return
        dosyalar = klasordeki_dosyalar(yol)
        if not dosyalar:
            st.warning("Bu klasörde XML, UBL ya da ZIP dosyası yok.")
            return
        ayarlar = {"son_fatura_klasoru": str(yol)}
        if not vt.ayar_oku(con, "fatura_klasoru"):      # taşınan dosyalar bu klasörde aranır (Ayarlar'dan değişir)
            ayarlar["fatura_klasoru"] = str(yol)
        yukle_ve_yenile(con, [(str(p), p.read_bytes) for p in dosyalar], klasorden=True, ayarlar=ayarlar, klasor=str(yol))

    if sec_klasor:
        secilen = secici.klasor_sec(baslangic=bas)
        if secilen:
            klasoru_oku(Path(secilen))
    if sec_dosya:
        secilenler = [Path(x) for x in secici.dosya_sec(baslangic=bas) if Path(x).is_file()]
        if secilenler:
            ust = str(secilenler[0].parent)
            yukle_ve_yenile(con, [(str(p), p.read_bytes) for p in secilenler], klasorden=True, ayarlar={"son_fatura_klasoru": ust}, klasor=ust)
    if tamamla and tamam_klasor:
        klasoru_oku(Path(tamam_klasor))
    if oku:
        if not klasor.strip():
            st.warning("Önce klasör yolunu yapıştırın ya da “Klasör seç” ile seçin.")
        else:
            klasoru_oku(Path(klasor.strip().strip('"')))

    st.divider()
    st.subheader("Ya da dosyaları sürükleyip bırakın")
    yuklenen = st.file_uploader("XML, UBL ya da ZIP dosyaları", type=fatura_parser.YUKLEME_TURLERI,
                                accept_multiple_files=True, label_visibility="collapsed")
    if st.button("Seçilen dosyaları oku", disabled=not yuklenen):
        yukle_ve_yenile(con, [(d.name, d.getvalue) for d in yuklenen])

    if "son_sonuc" in st.session_state:
        sonuc = st.session_state["son_sonuc"]
        st.divider()
        st.subheader("Son okuma sonucu")
        if sonuc.get("kurum_sorusu"):
            _kurum_sorusu(con, sonuc["kurum_sorusu"])
        if sonuc.get("yon_duzeltme"):
            st.info(sube_sayfa.yon_duzeltme_metni(sonuc["yon_duzeltme"], yapildi=True))
        for _unvan, _kisa, _ad in sonuc.get("farkli_adlar") or ():
            st.warning(f"“{arayuz.md_kacis(_unvan)}” kurumuna **{arayuz.md_kacis(_ad)}** adı verildi, çünkü “{arayuz.md_kacis(_kisa)}” adını başka bir kurum "
                       "kullanıyor. Adı değiştirmek için: Veri ve ayarlar › Kurum bilgileri › kurumun kutusu › Kurumun adını değiştir.")
        c1, c5, c2, c3, c4 = st.columns(5)
        c1.metric("Yeni eklenen alış faturası", sonuc["yeni"])
        c5.metric("Yeni satış faturası", sonuc.get("satis", 0))
        c2.metric("Zaten kayıtlı (atlandı)", sonuc["mukerrer"] + sonuc.get("satis_mukerrer", 0))
        c3.metric("Fatura olmayan dosya", sonuc["fatura_degil"])
        c4.metric("Okunamayan dosya", len(sonuc["hatalar"]))
        # 21.12.2026: yükleme özetinin altında sonraki adımın düğmeleri; açık ikaz yoksa ikinci düğme yok
        _ikaz_n = acik_ikazlar(surum, f)[0] if durum["fatura"] else 0
        y1, y2, _ = st.columns([1.3, 1.3, 2.4])
        if "harcama" in SAYFA and y1.button("Harcama analizine git", icon=":material/bar_chart:", width="stretch", key="yukle_harcama"):
            st.switch_page(SAYFA["harcama"])
        if _ikaz_n and "ikazlar" in SAYFA and y2.button(f"İkazları incele ({tl(_ikaz_n)})", icon=":material/report:", width="stretch",
                                                       key="yukle_ikaz"):
            st.switch_page(SAYFA["ikazlar"])
        if sonuc.get("atlanan_dosya"):
            st.caption(f"{tl(sonuc['atlanan_dosya'])} dosya daha önce tamamı okunduğu ve değişmediği için yeniden açılmadı "
                       "(hızlı okuma). Yalnız yeni ya da değişen dosyalar okundu.")
        if sonuc.get("satis") or sonuc.get("satis_mukerrer"):
            st.info(f"{sonuc.get('satis', 0)} satış faturası okundu (kurumun kestiği, çoğunlukla öğrenci adına "
                    "faturalar). Bunlar gider analizlerine girmez; “Satış analizi” sayfasında görünür. "
                    "Öğrencinin kimlik numarası ve adı kaydedilmez.")
        if sonuc.get("irsaliye") and yms:
            yms.irsaliye_iletisi(sonuc)
        if sonuc.get("kur_uyari"):
            st.warning(f"Kurlar güncellenemedi: {sonuc['kur_uyari']} Son faturaların USD karşılığı "
                       "eksik olabilir. İnternet bağlantısı varken Ayarlar sayfasından güncelleyin.")
        if sonuc.get("kur_eksik"):
            st.warning(f"Eksik kur var – {tl(sonuc['kur_eksik'])} faturanın döviz kuru bulunamadı (USD karşılığı ya da dövizli "
                       "faturanın TL tutarı hesaplanamadı). Program fatura yüklerken internete bağlanmaz; internet bağlantısı "
                       "varken aşağıdaki düğmeye basın (yalnız TCMB'nin kur sayfası okunur, hiçbir bilgi gönderilmez).")
            if st.button("Kurları güncelle (internet gerekir)", key="yukle_kur_guncelle", disabled=ANALIZ_SALT_OKUNUR):
                with st.spinner("TCMB'den eksik günler indiriliyor…"):
                    _, kur_hata = kurlar.guncelle(con, ilk=kurlar.ilk_fatura_tarihi(con))
                    kurlar.faturalara_uygula(con)
                    vt.veri_degisti(con)
                sonuc["kur_kapali"] = kurlar.kapali_iletisi()
                sonuc["kur_eksik"] = con.execute("SELECT COUNT(*) FROM faturalar WHERE tl_gider IS NULL OR usd_kur IS NULL").fetchone()[0]
                if kur_hata:
                    st.error(kur_hata)
                else:
                    st.rerun()
        if sonuc.get("kur_kapali"):
            st.warning(sonuc["kur_kapali"])
        if sonuc["hatalar"]:
            with st.expander("Okunamayan dosyalar", expanded=len(sonuc["hatalar"]) <= 20):
                st.dataframe(pd.DataFrame(sonuc["hatalar"], columns=["Dosya", "Sorun"]),
                             hide_index=True, width="stretch")
        if sonuc.get("tutarsiz"):
            st.warning(f"⚠️ Tutarları tutmayan faturalar: {tl(len(sonuc['tutarsiz']))} alış faturasının kalem toplamı, vergileri "
                       "ve genel toplamı birbirini tutmuyor. Bu faturalar YÜKLENDİ (gider, faturanın kendi toplamından alındı); "
                       "tutarlarını faturanın aslıyla karşılaştırın.")
            st.dataframe(pd.DataFrame(sonuc["tutarsiz"], columns=["Dosya", "Fatura No", "Firma", "Tutmayan"]),
                         hide_index=True, width="stretch")
        if sonuc.get("olagandisi"):          # 07.12.2026: yüklendi, uyarı + ikaz listesi
            st.warning(f"⚠️ Olağan dışı satırlı faturalar: {tl(len(sonuc['olagandisi']))} faturada eksi / sıfır / çok büyük miktar, standart dışı "
                       "KDV oranı ya da çok büyük tutar var. Bu faturalar YÜKLENDİ ve İkazlar listesinde görünür; faturanın aslıyla karşılaştırın "
                       "(eksi miktar iade, sıfır miktar bedelsiz satır olabilir).")
            st.dataframe(pd.DataFrame(sonuc["olagandisi"], columns=["Fatura No", "Firma", "Olağan dışı"]), hide_index=True, width="stretch")
        if sonuc.get("ayni_no"):             # aynı numaralı kopya (farklı ETTN) – tutar sınırı yok
            st.warning(f"⚠️ Olası kopya fatura: {tl(len(sonuc['ayni_no']))} fatura numarası aynı firmadan birden çok kez (farklı fatura kimliğiyle) "
                       "yüklü. Biri kopyaysa Faturalar sayfasında “Reddedilen / iptal” olarak işaretleyin.")
            st.dataframe(pd.DataFrame(sonuc["ayni_no"], columns=["Fatura No", "Firma", "Kaç kez", "Tarih · tutar"]), hide_index=True, width="stretch")
        if sonuc.get("cakisanlar"):
            st.error(f"⚠️ {len(sonuc['cakisanlar'])} dosya, programda AYNI fatura kimliğiyle (ETTN) kayıtlı bir faturadan "
                     "farklı içerik taşıyor. Bu dosyalar yüklenmedi ve kayıtlı faturalara dokunulmadı. İkisinden biri "
                     "değiştirilmiş ya da sahte olabilir; e-fatura sisteminizden kontrol edin.")
            st.dataframe(pd.DataFrame(sonuc["cakisanlar"], columns=["Dosya", "Fatura No", "Farklı olan"]),
                         hide_index=True, width="stretch")
        if sonuc.get("kendi_iadesi"):
            st.caption(f"Bilgi: kurumun tedarikçiye kestiği {tl(sonuc['kendi_iadesi'])} iade faturası alış iadesi olarak işlendi "
                       "(o tedarikçinin gideri azaldı; satış sayılmadı).")
        if sonuc.get("imzasiz"):
            # 1.8: ayrıntılı not oturumda bir kez (ilk gösterildiği okuma sonucunda kalır); sonraki yüklemelerde tek satır kısa not – sayı yine yazar
            _imz_ilk = sonuc.setdefault("imzasiz_ayrinti", not st.session_state.get("imzasiz_goruldu"))
            st.session_state["imzasiz_goruldu"] = True
            st.caption(f"Bilgi: okunan {tl(sonuc['imzasiz'])} faturanın XML'inde elektronik imza bölümü yok (portal dökümü ya "
                       "da görüntüleme kopyası olabilir). Program imzayı doğrulamaz; kaynağından emin olmadığınız XML'i yüklemeyin."
                       if _imz_ilk else f"Bilgi: {tl(sonuc['imzasiz'])} faturada imza yok.",
                       help=None if _imz_ilk else "XML'de elektronik imza bölümü yok (portal dökümü ya da görüntüleme kopyası olabilir). "
                                                  "Program imzayı doğrulamaz; kaynağından emin olmadığınız XML'i yüklemeyin.")
        if sonuc.get("tamamlanan"):
            st.info(f"Zaten kayıtlı {tl(sonuc['tamamlanan'])} faturanın dosya yeri, irsaliye, ÖİV, vade ve tevkifat bilgisi tamamlandı.")
        if sonuc.get("sube_celiski"):
            st.caption(f"Bilgi: {tl(sonuc['sube_celiski'])} faturada metin, firma kuralındaki şubeden farklı bir şubeyi açıkça gösteriyor; "
                       "metne uyuldu (Veri ve ayarlar › Kurum bilgileri › Şubeler › Firma kuralları).")
        # Şube ayrımı (28.11.2026): şube bulunamayan ya da birden çok şube anılan faturalar kullanıcıya sorulur
        if sonuc.get("sube_belirsiz"):
            st.warning(f"Şubesi belirsiz fatura: {tl(sonuc['sube_belirsiz'])}. Bu faturalarda tanımladığınız şubelerden hiçbiri "
                       "bulunamadı ya da birden çok şube geçiyor; şubelerini Faturalar sayfasındaki listeden toplu olarak verin.")
            st.page_link(SAYFA["faturalar"], label="Şubesi belirsiz faturalar (Faturalar sayfası)", icon=":material/receipt_long:")
        if sonuc["yeni"]:
            st.success("Faturalar eklendi. Yeni bir kurum geldiyse “Kurum bilgileri” sayfasından "
                       "sınıf, öğrenci ve personel sayılarını girin.")
            butce_asim_uyarisi(con)
    yuklu_faturalar_bolumu(con)


def butce_asim_uyarisi(con, en_cok=8):
    """Fatura yüklendikten sonra: bu ay ve geçen ay bütçesi aşılan kalemler (bütçe planı yüklü kurumlar)."""
    from datetime import timedelta
    bugun = date.today()
    aylar = [(bugun.replace(day=1) - timedelta(days=1)).isoformat()[:7], bugun.isoformat()[:7]]
    try:
        birimler = [r[0] for r in con.execute("SELECT DISTINCT birim FROM butce_planlari")]
        asim = butce_takip.asim_ozeti(con, birimler, aylar)
    except Exception:
        return
    if not asim:
        return
    st.markdown("**Bütçe uyarısı**")
    for b, ay, s in asim[:en_cok]:
        st.error(f"🔴 {b} – " + butce_takip.uyari_metni(s, ay, yeni_var=False))
    if len(asim) > en_cok:
        st.caption(f"… ve {len(asim) - en_cok} kalem daha. Ayrıntı: Bütçe – Gerçekleşen.")


def yuklu_faturalar_bolumu(con):
    """Fatura yükle sayfasının altı: yüklü faturaların özeti ve bütün faturaları silme (V.1.2: bütçe uyarısının içinde kalmıştı, yalnız aşım
    varken görünüyordu). Silme: yalnız Yönetici (modüller açıkken), kapalı ay yokken, onayla; günlüğe yazılır."""
    if not con.execute("SELECT EXISTS (SELECT 1 FROM faturalar) OR EXISTS (SELECT 1 FROM satis_faturalar)").fetchone()[0]:
        return
    st.divider()
    st.subheader("Yüklü faturalar")
    ozet = pd.read_sql_query(
        "SELECT birim AS 'Kurum / Şube', COUNT(*) AS 'Fatura', MIN(tarih) AS 'İlk', "
        "MAX(tarih) AS 'Son', SUM(tl_gider) AS 'Gider (TL)', "
        "SUM(uuid IN (SELECT uuid FROM fatura_durum)) AS 'Reddedilen / iptal' FROM faturalar GROUP BY birim "
        "ORDER BY 2 DESC", con)
    st.dataframe(ozet, hide_index=True, column_config={"Gider (TL)": TAM})
    st.caption("Gider, reddedilen / iptal diye işaretlenen faturalar dahil toplamdır; analizlerde bu faturalar "
               "sayılmaz. İşaretleme “Faturalar” sayfasındadır.")
    satis_ozet = pd.read_sql_query(
        "SELECT birim AS 'Kurum / Şube', COUNT(*) AS 'Satış faturası', MIN(tarih) AS 'İlk', MAX(tarih) AS 'Son', "
        "SUM(kdv_haric) AS 'Satış (KDV hariç, TL)' FROM satis_faturalar GROUP BY birim ORDER BY 2 DESC", con)
    if not satis_ozet.empty:
        st.markdown("**Satış faturaları** (gider analizlerine girmez)")
        st.dataframe(satis_ozet, hide_index=True, column_config={"Satış (KDV hariç, TL)": TAM})

    with st.expander("Tüm faturaları sil"):
        st.caption("Veri tabanındaki bütün faturalar (alış ve satış) silinir. XML dosyalarınıza, kurum bilgilerine, "
                   "elle yaptığınız grup atamalarına ve ayarlara dokunulmaz.")
        if not YONETIM_YETKISI():
            st.caption(":material/lock: Okulist modülleri açıkken bütün faturaları yalnız Yönetici siler.")
            return
        _n = con.execute("SELECT (SELECT COUNT(*) FROM faturalar), (SELECT COUNT(*) FROM satis_faturalar)").fetchone()
        st.warning(f"{tl(_n[0])} alış ve {tl(_n[1])} satış faturası silinecek; geri alınamaz (XML dosyaları yeniden yüklenebilir). İşlem günlüğe yazılır.")
        onay = st.checkbox("Eminim, hepsini sil", key="fatura_hepsi_onay")
        if st.button("Bütün faturaları sil", disabled=not onay, key="fatura_hepsi_sil"):
            try:
                vt.hepsini_sil(con, st.session_state.get("kullanici"))
            except ValueError as e:          # kapalı ay (KapaliAy) ya da yetki
                st.error(str(e))
            else:
                st.session_state.pop("son_sonuc", None)
                st.rerun()


# ============================================================ kurum bilgileri
def kurum_uyarilari(birim, bilgiler):
    """Girilen sayılardaki olası yazım hatalarını bulur (engellemez, yalnızca uyarır)."""
    uyarilar = []
    for (b, yil), d in sorted(bilgiler.items()):
        if b != birim:
            continue
        sinif, ogrenci, ogretmen = d.get("sinif"), d.get("ogrenci"), d.get("ogretmen")
        if sinif and ogrenci:
            mevcut = ogrenci / sinif
            if mevcut > 45 or mevcut < 5:
                uyarilar.append(
                    f"{donem_etiketi(yil)}: sınıf başına {tl(mevcut, 1)} öğrenci düşüyor ({tl(ogrenci)} öğrenci, "
                    f"{tl(sinif)} sınıf). Sayıları kontrol edin.")
        if ogretmen and ogrenci and ogretmen > ogrenci:
            uyarilar.append(f"{donem_etiketi(yil)}: öğretmen sayısı ({tl(ogretmen)}) öğrenci sayısından "
                            f"({tl(ogrenci)}) fazla. Sayıları kontrol edin.")
        if d.get("alan") and ogrenci and d["alan"] / ogrenci > 200:
            uyarilar.append(f"{donem_etiketi(yil)}: öğrenci başına {tl(d['alan'] / ogrenci)} m² kapalı alan "
                            "düşüyor. Alanı kontrol edin.")
    return uyarilar


def sayfa_kurum(con, surum, durum, f):
    ao.modul_ayar_baglantilari("kurum")
    st.title("Kurum Bilgileri")
    st.caption(
        "Kurumlar ve şubeler, okunan XML faturalarından **otomatik** gelir. Her biri için dönem dönem sınıf, öğrenci ve personel sayılarını girin.",
        help="Bu bilgiler kapasite ikazlarında (ör. 30 sınıfa 5 yılda 185 akıllı tahta) ve Harcama Analizi'ndeki öğrenci, sınıf, personel ve m² başına "
             "harcama hesabında kullanılır."
    )
    st.caption(
        f"Dönem, hesap dönemidir ({dn.aciklama(BAS_AY)}). Sayılar pek değişmediyse yalnız bir dönemi doldurmanız yeterlidir.",
        help="O dönemin sayılarını (ör. Eylül'deki kayıt sayısı) girin. Bir dönemi boş bırakırsanız en yakın önceki dönemin sayıları, o da yoksa en "
             "yakın sonraki dönemin sayıları kullanılır."
    )
    kurumlar = vt.kurum_listesi(con)
    if not kurumlar:
        st.info("Henüz fatura yüklenmedi. Kurumlar, “Fatura yükle” sayfasından XML'ler "
                "okununca burada listelenir.")
        return
    # Şubeler bu sayfada (istek 28.11.2026): Okulist Analiz kipinde de Ayarlar'a gitmeden tanımlanabilsin
    kurum_sekme = arayuz.Sekmeler(["Kurum sayıları", "Şubeler"], anahtar="kurum_sekme")
    kurum_sekme.gec(0)
    bilgiler = vt.kurum_bilgileri(con)
    belge = vt.belge_bilgileri(con)

    ozet = pd.DataFrame([{
        "Kurum / Şube": k["birim"],
        "Alıcı unvanı (faturadaki)": k["unvan"],
        "VKN": k["vkn"],
        "Fatura": k["fatura"],
        "Fatura dönemleri": (donem_etiketi(k['yillar'][0]) if len(k["yillar"]) == 1 else
                             f"{donem_etiketi(k['yillar'][0])} … {donem_etiketi(k['yillar'][-1])}") if k["yillar"] else "-",
        "Bilgi girilen dönemler": ", ".join(donem_etiketi(y) for b, y in sorted(bilgiler) if b == k["birim"]) or "—",
    } for k in kurumlar])
    st.dataframe(ozet, hide_index=True, width="stretch", column_config={"Fatura": TAM})
    eksik = [k["birim"] for k in kurumlar if not any(b == k["birim"] for b, _ in bilgiler)]
    if eksik:
        st.warning("Bilgisi henüz girilmemiş: " + ", ".join(eksik) + ".")

    giris_aciklamasi(belge=bool(belge))
    st.caption("Bir alanı boşaltmak için içindeki sayıyı silin. Değişiklikler “Kaydet”e basınca işlenir.")
    if belge:
        st.caption("Mavi sayılar belgelerden gelir: **öğrenci** satış faturalarından, **öğretmen** ve **idari / destek personeli** muhtasar beyannamesinden.",
                   help="Öğrenci: dönemin tamamlanmış aylarından eğitim faturası en çok olan ayın fatura adedi. Fatura adedi dönemin tipik ayından %30'dan "
                        "fazla yüksek olan ay (ör. bedeli öğrenci başına iki faturaya bölünmüş ay) sayılmaz. Öğretmen ve idari / destek personeli: "
                        "dönemin son muhtasar beyannamesindeki Eğitim grubundaki kişiler / diğerleri.")
    # kurum başına kapalı kart (12.12.2026: 36 alan tek sayfadaydı); tek kurum varsa kart açık gelir
    sekmeler = [st.expander(f"{k['birim']} · {tl(k['fatura'])} fatura", expanded=len(kurumlar) == 1) for k in kurumlar]
    for sekme, k in zip(sekmeler, kurumlar):
        with sekme:
            birim = k["birim"]
            st.markdown(f"**{k['unvan']}** · VKN {k['vkn']} · {tl(k['fatura'])} fatura")
            yillar = sorted(set(k["yillar"]) | {y for b, y in bilgiler if b == birim}
                            | {y for b, y in belge if b == birim}
                            | {int(dn.anahtar(date.today().isoformat(), BAS_AY))}, reverse=True)
            genislik = [0.7, 1, 1, 1, 1.3, 0.8, 1.1, 2]
            with st.form(f"kurum_formu_{birim}", border=False):
                basliklar = st.columns(genislik)
                basliklar[0].markdown("**Dönem**")
                for sutun, baslik in zip(basliklar[1:], KURUM_SUTUNLARI.values()):
                    sutun.markdown(f"**{baslik}**")
                girilen = {}
                for y in yillar:
                    b = bilgiler.get((birim, y), {})
                    sutunlar = st.columns(genislik, vertical_alignment="center")
                    sutunlar[0].markdown(f"**{donem_etiketi(y)}**")
                    bb = belge.get((birim, y), {})
                    for sutun, (alan, baslik) in zip(sutunlar[1:], KURUM_SUTUNLARI.items()):
                        anahtar = f"giris_kurum|{birim}|{y}|{alan}"
                        bv = bb.get(alan)
                        if bv:
                            anahtar += "|belge"
                        etiket = f"{baslik} {donem_etiketi(y)}"
                        if alan == "not_":
                            girilen[(y, alan)] = sutun.text_input(
                                etiket, value=b.get(alan) or "", key=anahtar, label_visibility="collapsed")
                        elif alan == "alan":
                            girilen[(y, alan)] = sutun.number_input(
                                etiket, min_value=0.0, step=100.0, format="%.0f", value=b.get(alan),
                                key=anahtar, label_visibility="collapsed")
                        else:
                            girilen[(y, alan)] = sutun.number_input(
                                etiket, min_value=0, step=1, value=b.get(alan),
                                placeholder=tl(bv) if bv else None,
                                help=(f"Belgeden: {tl(bv)} ({analiz.ay_etiketi(bb.get('ogrenci_ay' if alan == 'ogrenci' else 'kadro_ay'))}"
                                      f"{' satış faturası' if alan == 'ogrenci' else ' beyannamesi'}). Boş bırakırsanız bu "
                                      "sayı kullanılır.") if bv else None,
                                key=anahtar, label_visibility="collapsed")
                kaydet = st.form_submit_button("Kaydet", type="primary")
            if kaydet:
                kayit = []
                for y in yillar:
                    s = {"yil": y}
                    for alan in KURUM_SUTUNLARI:
                        v = girilen[(y, alan)]
                        if _bos_mu(v):
                            s[alan] = None
                        elif alan == "not_":
                            s[alan] = str(v).strip() or None
                        elif alan == "alan":
                            s[alan] = float(v)
                        else:
                            s[alan] = int(v)
                    kayit.append(s)
                vt.kurum_bilgisi_kaydet(con, birim, kayit)
                st.session_state["kurum_kaydedildi"] = birim
                st.rerun()
            if st.session_state.get("kurum_kaydedildi") == birim:
                st.success(f"{birim} bilgileri kaydedildi.")
            for uyari in kurum_uyarilari(birim, bilgiler):
                st.warning(uyari)
            if vt.kurum_adi_degistirilebilir(con, birim):
                with st.popover("Kurumun adını değiştir"):
                    st.caption("Programda görünen kısa ad, faturadaki unvandan üretilir. "
                               "İsterseniz daha kısa ya da tanıdık bir ad verebilirsiniz; "
                               "girilen bilgiler ve analizler yeni adla devam eder.")
                    yeni_ad = st.text_input("Yeni ad", value=birim, key=f"giris_kurum_ad|{birim}")
                    if st.button("Adı değiştir", key=f"kurum_ad_kaydet_{birim}",
                                 disabled=not yeni_ad.strip() or yeni_ad.strip() == birim):
                        hata = vt.kurum_adi_degistir(con, birim, yeni_ad)
                        if hata and not birim_ad.yarim_planlar(con):          # yarım kaldıysa sayfanın başındaki uyarı söyler
                            st.error(hata)
                        else:
                            st.session_state.pop("birim_secimi", None)
                            st.rerun()
            else:
                st.caption("Bu ad bir şubenin adıdır; şube adları bu sayfanın **Şubeler** sekmesinden değiştirilir.")

    if bilgiler:
        tum = pd.DataFrame([{"Kurum / Şube": b, "Dönem": donem_etiketi(y),
                             **{KURUM_SUTUNLARI[alan]: v for alan, v in d.items()}}
                            for (b, y), d in sorted(bilgiler.items())])
        excel_dugmesi({"Kurum Bilgileri": tum}, "kurum_bilgileri", "kurum_excel")

    kurum_sekme.gec(1)
    sube_sayfa.duzenleme(con)
    kurum_sekme.bitir()


# ============================================================ şube raporu (karar 01.12.2026; kurulum numarası 15.12.2026)
def _mrk_tablo(yer, df, **k):
    """Şubeler paneli tabloları: sayı sütunları ondalıklı sayıya çevrilir (binlik ayırıcı ve boş hücre programın tablo düzeniyle gelir)."""
    g = df.copy() if isinstance(df, pd.DataFrame) else df
    if isinstance(g, pd.DataFrame):
        cc = dict(k.pop("column_config", None) or {})
        for s_ in g.columns:
            if g[s_].dtype == object or pd.api.types.is_numeric_dtype(g[s_]) and not pd.api.types.is_bool_dtype(g[s_]):
                say = pd.to_numeric(g[s_], errors="coerce")
                if say.notna().sum() == g[s_].notna().sum() and say.notna().any():
                    g[s_] = say.astype(float)
                    # tutar ve sayılar tam sayı, binlik ayırıcıyla; yüzde sütunu tek ondalıklı (Türkçe virgül)
                    cc.setdefault(s_, st.column_config.NumberColumn(format="%.1f") if "%" in str(s_) else arayuz.TAM)
                elif g[s_].dtype == object:
                    g[s_] = g[s_].fillna("–")
        k["column_config"] = cc
    return yer.dataframe(g, **k)

def _merkez_yetkisi():
    """Kayıt modülü açıkken yalnız giriş yapmış Yönetici (sunucudaki girişsiz görüntülemede de kapalı: rapor kayıt ve tahsilat özetini
    içerir); modül kapalıyken (yalnız analiz) programı açan herkes."""
    if SIFRESIZ_ANALIZ:
        return False
    return (not KAYIT_ACIK) or kv.izin(KULLANICI, "yonetim")


def sayfa_merkez(con, surum, durum, f):
    import merkez_rapor as mrk
    st.title("Şube raporu")
    st.markdown("Şube, mali durumunun **özetini** tek, küçük ve şifreli bir dosya olarak gönderir; Şubeler panelini kullanan yönetici "
                "aynı programın **Şubeler paneli** sekmesinde dosyayı açar ve şubeleri yan yana görür.")
    st.caption("Dosyaya yalnız toplamlar ve sayılar girer; fatura içeriği ve hiçbir ad girmez.",
               help="Girenler: gider gruplarının aylık toplamları, kurum sayıları, bütçe özeti, kayıt ve tahsilat durumu (bakiyesi biten öğrenci sayısı ve "
                    "ödeme dilimleri dahil), nakit durumu ve tahmini, göreve göre personel sayısı ve ortalama ücret. Girmeyenler: fatura içeriği, firma "
                    "adı, öğrenci / veli / personel adı ve taksit ayrıntısı.")
    if not _merkez_yetkisi():
        st.info("Bu sayfayı yalnız Yönetici kullanır" + (" (soldaki düğmeyle giriş yapın)." if SIFRESIZ_ANALIZ else "."))
        return
    salt = bool(st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR))
    sekme = arayuz.Sekmeler(["Rapor gönder", "Şubeler paneli"], anahtar="merkez_sekme")
    sekme.gec(0)
    _merkeze_gonder(con, mrk, salt)
    sekme.gec(1)
    _merkez_paneli(con, mrk, salt)
    sekme.bitir()


def _merkeze_gonder(con, mrk, salt):
    numara = mrk.kurulum_numarasi()
    st.subheader("1. Bu şubenin kurulum numarası")
    if numara:
        st.code(numara, language=None)
        st.caption("Bu numarayı Şubeler panelini kullanan yöneticiye bir kez bildirin. Rapor bu numarayla şifrelenir; panel numarayla "
                   "tanımlanan şubenin raporunu kendiliğinden açar.",
                   help="Numara Ayarlar › Okulist modülleri'nde yazan kurulum numarasıdır; gizli değildir (rapora yalnız toplamlar girer). "
                        "Program başka bir bilgisayara taşınırsa numara değişir; yeni numarayı yöneticiye yeniden bildirin.")
    else:
        st.error(modul.KURULUM_NO_YOK_RAPOR)
    st.subheader("2. Raporu üret ve gönder")
    son = mrk.son_rapor(con)
    st.caption("Rapor o güne kadarki bilgilerle üretilir; dosyayı Şubeler panelini kullanan yöneticiye gönderin."
               + (f" Son rapor: {son[8:10]}.{son[5:7]}.{son[:4]} {son[11:16]}." if son else ""),
               help="İstediğiniz zaman (" + ("ay kapanışında ve " if modul.etkin_durum()["duzey"] >= 3 else "") + "yönetici istediğinde) yeniden üretebilirsiniz. Dosyayı e-posta ya da kurumunuzun kullandığı yolla "
                    "gönderin.")
    if st.button("📦 Raporu üret", type="primary", key="mrk_uret", disabled=not numara):
        try:
            st.session_state["mrk_dosya"] = mrk.rapor_dosyasi(con)
        except mrk.Hata as e:
            st.error(str(e))
    dosya = st.session_state.get("mrk_dosya")
    if dosya and not salt:
        st.success(f"Rapor hazır: {dosya[0]} ({max(1, round(len(dosya[1]) / 1024))} KB).")
        st.download_button("⬇️ Rapor dosyasını indir", dosya[1], file_name=dosya[0], mime="application/octet-stream", key="mrk_indir")


def _merkez_paneli(con, mrk, salt):
    st.caption("Bu bölümü şubelerin raporlarını toplayan yönetici kullanır: şubeleri kurulum numaralarıyla bir kez tanımlayın, gelen rapor "
               "dosyalarını yükleyin.",
               help="Her şubenin en son raporu saklanır; eski tarihli dosya yenisinin yerine geçmez.")
    liste = mrk.kurumlar(con)
    eski_kod = any(k["kod"] for k in liste)
    with st.expander(f"Şubeler ve kurulum numaraları ({len(liste)})", expanded=not liste):
        st.caption("Şubenin adını ve kurulum numarasını yazın (numara, şubenin Şube raporu sayfasında yazar).",
                   help="Şubenin programı başka bir bilgisayara taşınırsa kurulum numarası da değişir; şubeden yeni numarayı alıp buradaki kaydı güncelleyin. "
                        "Eski kodla tanımlanmış şubelerin kodu korunur; kodla şifreli eski dosyalar açılmaya devam eder, yanına numarayı ekleyin.")
        kolonlar = ["Şube", "Kurulum numarası"] + (["Eski kod"] if eski_kod else [])
        df = pd.DataFrame([{"Şube": k["ad"], "Kurulum numarası": k["numara"] or "", "Eski kod": k["kod"] or ""} for k in liste] or [],
                          columns=["Şube", "Kurulum numarası", "Eski kod"])[kolonlar]
        duz = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch", key="mrk_kurumlar", placeholder="",
                             column_config={"Şube": st.column_config.TextColumn(default=""),
                                            "Kurulum numarası": st.column_config.TextColumn(default="", help="XXXX-XXXX-XXXX-XXXX"),
                                            "Eski kod": st.column_config.TextColumn(default="", disabled=True,
                                                                                    help="Önceki sürümde verilen kod (yalnız eski dosyalar için).")})
        if st.button("Şubeleri kaydet", key="mrk_kurum_kaydet"):
            try:
                mrk.kurumlar_yaz(con, [{"ad": r["Şube"], "numara": r["Kurulum numarası"], "kod": r.get("Eski kod", "")}
                                       for r in duz.to_dict("records")])
            except mrk.Hata as e:
                st.error(str(e))
            else:
                st.rerun()
    if not liste:
        st.info("Önce şubeleri tanımlayın.")
        return
    yuklenen = st.file_uploader("Gelen rapor dosyaları", type=[mrk.UZANTI.lstrip(".")], accept_multiple_files=True,
                                key=f"mrk_yukle_{st.session_state.get('mrk_kusak', 0)}")
    if yuklenen and st.button("Raporları aç", type="primary", key="mrk_ac"):
        iletiler = []
        for d in yuklenen:
            try:
                ad, r = mrk.rapor_yukle(con, d.getvalue())
                iletiler.append(("success", f"{d.name}: {ad} – {arayuz.tr_zaman(r['uretim'])} tarihli rapor açıldı."))
            except mrk.Hata as e:
                iletiler.append(("error", f"{d.name}: {e}"))
        st.session_state["mrk_iletiler"] = iletiler
        st.session_state["mrk_kusak"] = st.session_state.get("mrk_kusak", 0) + 1
        st.rerun()
    for tur, metin in st.session_state.pop("mrk_iletiler", []):
        getattr(st, tur)(metin)
    raporlar = mrk.raporlar(con)
    ozet = mrk.ozet_tablosu(raporlar)
    st.subheader("Şubeler")
    gelen = ozet[ozet["Rapor tarihi"].notna()] if "Rapor tarihi" in ozet else ozet
    if not gelen.empty:
        _mrk_tablo(st, gelen.dropna(axis=1, how="all"), hide_index=True, width="stretch")
    gelmeyen = [k["ad"] for k, r in raporlar if not r]
    if gelmeyen:
        st.caption("Henüz raporu gelmeyen: " + ", ".join(gelmeyen) + ".")
    var = [(k, r) for k, r in raporlar if r]
    if not var:
        st.info("Henüz rapor yüklenmedi.")
        return
    secim = st.selectbox("Şube ayrıntısı", range(len(var)), format_func=lambda i: var[i][0]["ad"], key="mrk_secim")
    k, r = var[secim]
    # silme düğmesi ayrıntıdan ÖNCE: rapor bozuk olsa da her zaman ulaşılır (02.12.2026)
    with st.expander("Bu şubenin raporunu sil"):
        if st.button("Raporu sil", key="mrk_sil"):
            mrk.rapor_sil(con, k)
            st.rerun()
    if r.get("_bozuk"):
        st.error(f"Bu şubenin saklanan raporu okunamadı ({r['_bozuk']}). Raporu silip şubeden yeniden göndermesini isteyin.")
        return
    try:
        _merkez_ayrinti(k, r, ozet, salt)
    except Exception:
        st.error("Bu şubenin raporu gösterilirken bir sorun çıktı. Raporu silip şubeden programın güncel sürümüyle yeniden göndermesini isteyin.")


def _merkez_ayrinti(k, r, ozet, salt):
    import merkez_rapor as mrk
    st.caption(f"Rapor: {arayuz.tr_zaman(r['uretim'])} · program {arayuz.md_kacis(r.get('program') or '–')}")
    sayfalar = {"Kurumlar": ozet}
    for ky in r.get("kayit") or []:
        o = ky["ozet"]
        st.markdown(f"**Kayıt ve tahsilat – {arayuz.md_kacis(ky['sirket'])}** ({dn.etiket(int(ky['donem']), 9)} dönemi)")
        c = st.columns(4)
        c[0].metric("Öğrenci", tl(o["ogrenci"]), None if o["onceki"] is None else f"{o['ogrenci'] - o['onceki']:+d} geçen yıla göre")
        c[1].metric("Sözleşme (TL)", tl(o["sozlesme"]))
        c[2].metric("Tahsil (TL)", tl(o["tahsil"]), f"%{o['tahsil'] / o['sozlesme'] * 100:.0f}" if o["sozlesme"] else None)
        c[3].metric("Kalan alacak (TL)", tl(o["kalan"]), f"gecikmiş {tl(o['geciken'])}", delta_color="off")
        sb_, sn_, dil, akis = mrk.kayit_tablolari(ky)
        c1, c2 = st.columns(2)
        c1.caption("Öğrencilerin ödeme durumu")
        _mrk_tablo(c1, dil, hide_index=True, width="stretch")
        n = ky.get("nakit") or {}
        c2.caption("Nakit durumu (TL)")
        _mrk_tablo(c2, pd.DataFrame([["Kasa", n.get("kasa", 0)], ["Banka", n.get("banka", 0)], ["POS", n.get("pos", 0)],
                                   ["Hazır değer", n.get("hazir", 0)], ["Portföydeki çek", n.get("alinan_cek", 0)],
                                   ["Ödenecek çek", n.get("verilen_cek", 0)], ["Tedarikçi borcu", n.get("tedarikci", 0)]],
                                  columns=["Kalem", "Tutar"]), hide_index=True, width="stretch")
        if not sb_.empty:
            st.caption("Şubeler")
            _mrk_tablo(st, sb_, hide_index=True, width="stretch")
        if not sn_.empty:
            st.caption("Sınıflar")
            _mrk_tablo(st, sn_, hide_index=True, width="stretch")
        na_u = (ky.get("nakit_akisi") or {}).get("uyari")
        if na_u:
            st.warning(str(na_u)[:400])
        if not akis.empty:
            st.caption("Nakit akışı (TL; G: gerçekleşen, T: tahmin – maaş, SGK, vergi, KDV, tedarikçi ve gider ödemeleri dahil)")
            _mrk_tablo(st, akis, hide_index=True, width="stretch")
        sayfalar.update({f"Ödeme durumu {ky['sirket']}"[:31]: dil, f"Şubeler {ky['sirket']}"[:31]: sb_,
                         f"Sınıflar {ky['sirket']}"[:31]: sn_, f"Nakit akışı {ky['sirket']}"[:31]: akis})
    bt = pd.DataFrame(r.get("butce") or [])
    if not bt.empty:
        st.markdown("**Bütçe – gerçekleşen** (dönem başından bugüne, TL)")
        bt = bt.rename(columns={"birim": "Birim", "ay": "Ay", "gider_plan_yil": "Yıllık gider planı", "gider_plan": "Gider planı",
                                "gider_gercek": "Gider gerçekleşen", "gider_donem_sonu": "Dönem sonu tahmini", "gelir_plan": "Gelir planı",
                                "gelir_gercek": "Gelir gerçekleşen", "personel_plan": "Personel planı", "personel_gercek": "Personel gerçekleşen",
                                "ogrenci_plan": "Öğrenci planı", "ogrenci_gercek": "Öğrenci gerçekleşen"}).drop(columns=["donem"], errors="ignore")
        _mrk_tablo(st, bt, hide_index=True, width="stretch")
        sayfalar["Bütçe"] = bt
    pe = mrk.personel_tablosu(r)
    if not pe.empty:
        st.markdown(f"**Personel** ({(r.get('personel') or {}).get('ay', '')} beyannamesi; ortalamalar tam ay çalışanlardan; kişi gizliliği için 3'ten az tam ay çalışanlı görevde ve 3'ten az öğrencili sınıfta tutar yazılmaz)")
        _mrk_tablo(st, pe, hide_index=True, width="stretch")
        sayfalar["Personel"] = pe
    birimler = r.get("birimler") or []
    st.markdown("**Giderler** (gruplara göre aylık, TL)")
    b = st.selectbox("Birim", ["Tümü"] + birimler, key="mrk_birim") if len(birimler) > 1 else None
    gd = mrk.gider_tablosu(r, None if b in (None, "Tümü") else b)
    if gd.empty:
        st.info("Gider verisi yok.")
    else:
        _mrk_tablo(st, gd, hide_index=True, width="stretch")
        sayfalar["Giderler"] = gd
    ks_ = pd.DataFrame(r.get("kurum_sayilari") or [], columns=["Birim", "Dönem", "Sınıf", "Öğrenci", "Öğretmen", "Personel", "Alan (m²)"])
    if not ks_.empty:
        st.caption("Kurum sayıları")
        _mrk_tablo(st, ks_, hide_index=True, width="stretch")
        sayfalar["Kurum sayıları"] = ks_
    if not salt:
        excel_dugmesi(sayfalar, f"sube_raporu_{k['ad']}"[:60], "mrk_excel")


# ============================================================ harcama analizi
def sayfa_harcama(con, surum, durum, f):
    st.title("Harcama Analizi")
    kapsam_notu(durum, f)
    be = birim_etiketi(f)
    tum = vt.tum_gruplar(con)
    yil = donem_secimi(durum["yillar"], "harcama_donem")
    kapali_liste_notu(con, f, yil)

    sayilar = a(surum, "ozet_sayilar", f, yil)
    ozet = a(surum, "grup_ozeti", f, yil)
    if ozet.empty:
        st.info("Bu seçimde analiz edilecek fatura yok.")
        return
    # sadelik kuralı 11.12.2026: dört gösterge kutusu yerine tek satır özet
    if yil or len(durum["yillar"]) <= 1:
        _donem_yazi = donem_etiketi(yil or durum["yillar"][0])
    else:
        ilk_, son_ = sorted([durum["yillar"][0], durum["yillar"][-1]])
        _donem_yazi = f"{len(durum['yillar'])} dönem ({donem_etiketi(ilk_)} – {donem_etiketi(son_)})"
    ao.ozet([(f"Toplam harcama ({be})", tl(sayilar["tutar"])), ("Fatura", tl(sayilar["fatura"])), ("Firma", tl(sayilar["firma"])),
              ("Dönem", _donem_yazi)])

    oiv = a(surum, "oiv_ozeti", f, yil)
    if oiv["tutar"] or oiv["okunmamis"]:
        st.caption(
            (f"Bu seçimdeki giderin **{tl(oiv['tutar'], 2)} TL**'si {tl(oiv['fatura'])} faturadaki Özel İletişim Vergisidir (ÖİV). " if oiv["tutar"] else "")
            + (f"{tl(oiv['okunmamis'])} faturanın ÖİV bilgisi henüz okunmadı; fatura klasörünü “Fatura yükle”den bir kez daha okutun."
               if oiv["okunmamis"] else ""),
            help="ÖİV maliyettir, bu yüzden toplamda yer alır. Vergi matrahından indirilemez (kanunen kabul edilmeyen gider – 6802 s.K. md. 39).")
    birimler = a(surum, "birim_ozeti", f, yil)
    if len(birimler) > 1:
        st.caption("Kurum / şube dağılımı: " + " · ".join(
            f"**{r.birim}** {tl(r.tutar)} {be} ({tl(r.fatura)} fatura)" for r in birimler.itertuples()))

    sekme = arayuz.Sekmeler(["Gruplar", "Alt gruplar", "Kişi başına", "Eğitim harcaması", "Dönemlere göre değişim",
                             "Aylık seyir"])
    sekme.gec(0)
    st.subheader("Harcamalar nereye gidiyor?")
    ilk3 = ozet.head(3)
    st.markdown(
        "En büyük harcama grupları: "
        + ", ".join(f"**{r.grup}** ({yuzde(r.pay, 0)})" for r in ilk3.itertuples())
        + f". Bu {len(ilk3)} grup toplam harcamanın {yuzde(ilk3['pay'].sum(), 0)} kadarını oluşturuyor."
    )
    grupsuz = ozet.loc[ozet["grup"] == g.GRUPSUZ, "pay"].sum()
    if grupsuz >= 2:
        st.warning(f"Harcamaların {yuzde(grupsuz)} kadarı henüz gruplanmadı. "
                   "“Gruplar” sayfasından bu kalemlere grup atayabilirsiniz.")

    sol, sag = st.columns([3, 2])
    cizim = ozet.copy()
    cizim["etiket"] = [f"{r.grup}  {yuzde(r.pay)}" for r in cizim.itertuples()]
    cizim["Tutar"] = cizim["tutar"].map(lambda v: f"{tl(v)} {be}")
    cizim["Pay"] = cizim["pay"].map(yuzde)
    secim_grup = alt.selection_point(name="grup", fields=["grup"], on="dblclick", clear=False)
    y = alt.Y("etiket:N", sort=list(cizim["etiket"]), title=None,
              axis=alt.Axis(labels=False, ticks=False, domain=False, minExtent=230))
    ipucu = [alt.Tooltip("grup:N", title="Grup"), "Tutar:N", "Pay:N"]
    olay = sol.altair_chart(
        alt.layer(
            alt.Chart(cizim).mark_bar(opacity=0.001).encode(y=y, x=alt.value(0), x2=alt.value("width"), tooltip=ipucu),
            alt.Chart(cizim).mark_bar().encode(
                y=y, x=alt.X("tutar:Q", title=f"Tutar ({be})", axis=EKSEN),
                color=alt.Color("grup:N", scale=renk_olcegi(cizim["grup"], tum, vurgu=set(cizim["grup"].head(8))), legend=None),
                tooltip=ipucu),
            alt.Chart(cizim).mark_text(align="right", baseline="middle", dx=-8, fontSize=12, color=tema.renk("#4a5563", "#c3cbd6"),
                                       cursor="pointer").encode(y=y, x=alt.value(0), text="etiket:N", tooltip=ipucu),
        ).add_params(secim_grup).properties(height=max(160, 26 * len(cizim) + 40)),
        width="stretch", on_select="rerun", selection_mode="grup", key=f"harcama_grup_grafik|{yil}|{f}")
    tablo = ozet.assign(tutar=ozet["tutar"].round(0)).rename(columns={
        "grup": "Grup", "tutar": f"Tutar ({be})", "pay": "Pay %", "fatura": "Fatura", "firma": "Firma"})[
        ["Grup", f"Tutar ({be})", "Pay %", "Fatura", "Firma"]]
    t_olay = sag.dataframe(tablo, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                           key=f"harcama_grup_tablo|{yil}|{f}",
                           column_config={f"Tutar ({be})": TAM,
                                          "Pay %": st.column_config.NumberColumn(format="%.1f")})
    st.caption("Bir grubun ayrıntısı için tablodaki satırına tıklayın ya da grafikte adına **çift tıklayın**.",
               help="Ayrıntıda grubun firmaları, kalemleri ve aylık seyri görünür. Grafikte grubun adına ya da sütununa çift tıklamak yerine sağ "
                    "tıklayabilirsiniz.")
    g_sec = [x.get("grup") for x in (olay.selection.get("grup") or []) if x.get("grup")]
    t_sec = tablo.iloc[t_olay.selection.rows[0]]["Grup"] if t_olay.selection.rows and t_olay.selection.rows[0] < len(tablo) else None
    grup, kaydir = son_secim("harcama_grup", g_sec[0] if g_sec else None, t_sec, tablo_kaydir=True)
    if grup and grup in set(ozet["grup"]):
        kaydir_capa("grup-karne", kaydir)
        grup_karnesi(con, surum, ozet[ozet["grup"] == grup].iloc[0], yil, tum, f)

    sekme.gec(1)
    st.subheader("Alt gruplar")
    secili = st.selectbox("Grup", ["Tüm gruplar"] + list(ozet["grup"]), key="alt_grup_secimi")
    alt_df = a(surum, "alt_grup_ozeti", f, yil, None if secili == "Tüm gruplar" else secili)
    alt_tablo = alt_df.assign(tutar=alt_df["tutar"].round(0)).rename(columns={
        "grup": "Grup", "alt_grup": "Alt Grup", "tutar": f"Tutar ({be})", "pay": "Pay %",
        "satir": "Kalem", "firma": "Firma"})[["Grup", "Alt Grup", f"Tutar ({be})", "Pay %", "Kalem", "Firma"]]
    st.dataframe(alt_tablo, hide_index=True, width="stretch", height=320,
                 column_config={f"Tutar ({be})": TAM, "Pay %": st.column_config.NumberColumn(format="%.1f")})

    sekme.gec(2)
    kisi_basi_bolumu(surum, f, be)

    sekme.gec(3)
    egitim_sayfalari = egitim_bolumu(surum, f, be, yil)

    sekme.gec(4)
    st.subheader("Dönemlere göre değişim")
    yg = a(surum, "yil_grup", f)
    if yg["yil"].nunique() < 2:
        tek = donem_etiketi(durum["yillar"][0]) if durum["yillar"] else "-"
        st.info(f"Şu an yalnızca {tek} döneminin faturaları yüklü. Dönemler arasındaki değişimi görmek "
                "için en az iki dönemin faturasını yükleyin.")
    else:
        yillik_degisim(con, surum, yg, tum, f)

    sekme.gec(5)
    st.subheader("Aylık seyir")
    ag = a(surum, "ay_grup", f, yil)
    aylar = sorted(ag["ay"].unique())
    if len(aylar) > 36:
        st.caption("Çok sayıda ay var; daha okunaklı bir grafik için üstten tek bir dönem seçin.")
    ag = ag.assign(Ay=ag["ay"].map(analiz.ay_etiketi), Tutar=ag["tutar"].map(lambda v: f"{tl(v)} {be}"))
    st.altair_chart(
        alt.Chart(ag).mark_bar().encode(
            x=alt.X("Ay:O", sort=[analiz.ay_etiketi(x) for x in aylar], title=None),
            y=alt.Y("tutar:Q", title=f"Tutar ({be})", axis=EKSEN),
            color=alt.Color("grup:N", scale=renk_olcegi(ag["grup"], tum),
                            legend=alt.Legend(orient="bottom", title=None, columns=4)),
            order=alt.Order("tutar:Q", sort="descending"),
            tooltip=["Ay:N", alt.Tooltip("grup:N", title="Grup"), "Tutar:N"],
        ).properties(height=400),
        width="stretch",
    )
    sekme.bitir()
    sayfalar = {"Gruplar": tablo, "Alt Gruplar": alt_tablo}
    if yg["yil"].nunique():
        tutar_tablosu, _ = analiz.pay_tablosu(yg)
        sayfalar["Dönemlere Göre"] = tutar_tablosu.reset_index().rename(columns={"grup": "Grup"})
    sayfalar.update(egitim_sayfalari)
    excel_dugmesi(sayfalar, "harcama_analizi", "harcama_excel")


def egitim_bolumu(surum, f, be, yil):
    """Harcama › Eğitim harcaması: giderin doğrudan eğitime giden payı, öğrenci başı eğitim harcaması, alanlara
    (branşlara) dağılımı ve dönemler / kurumlar arası karşılaştırma. Dönen: Excel'e eklenecek sayfalar."""
    st.subheader("Eğitime ne kadar harcanıyor?")
    with st.expander("“Doğrudan eğitim harcaması” neleri kapsar?"):
        st.markdown(
            "Derste, sınıfta ve öğrenci etkinliğinde kullanılan alımlar: **Eğitim ve Öğretim** grubunun tamamı (kitap, "
            "dijital platform, sınav, materyal, laboratuvar ve spor malzemesi, atölye / seminer) ile başka gruplarda "
            "duran **laboratuvar ekipmanı, müzik aleti, spor ve oyun donanımı, sınıf donanımı** (akıllı tahta, "
            "projeksiyon, yazı tahtası, öğrenci sırası), **sanat ve etkinlik malzemesi** ve **gezi / etkinlik giriş "
            "ücretleri**.\n\nBina, kira, enerji, yemek, temizlik, yönetim, tanıtım ve genel bilişim giderleri bu "
            "tanıma girmez. **Öğretmen ücretleri de burada yoktur**; onlar faturayla değil bordroyla ödenir ve "
            "“Personel” sayfasında izlenir.\n\n“Yabancı dil” alanı, kalem adında İngilizce, Almanca, Cambridge gibi "
            "sözcükler geçen kitap, platform ve sınavlardan oluşur; adı böyle yazılmamış kalemler kendi alanında "
            "kalır. Faturada kademe (anaokulu / ilkokul / ortaokul) bilgisi bulunmadığı için kademe ayrımı "
            "yapılamaz; kurum / şube ayrımı yapılır.")
    eg = a(surum, "egitim_harcamasi", f)
    kb = a(surum, "kisi_basi", f)
    if eg.empty:
        st.info("Bu seçimde doğrudan eğitim harcaması olarak gruplanmış kalem yok.")
        return {}
    oz = analiz.egitim_ozeti(eg, kb)
    y = int(yil) if yil else None
    secili = eg[eg["yil"] == y] if y is not None else eg
    egt = float(secili["tutar"].sum())
    toplam = a(surum, "ozet_sayilar", f, yil)["tutar"]
    ozs = oz[(oz["yil"] == y) & oz["ogrenci"].notna()] if y is not None else oz.iloc[0:0]
    ogr = float(ozs["ogrenci"].sum()) if not ozs.empty else 0.0
    ao.ozet([(f"Doğrudan eğitim harcaması ({be})", tl(egt)), ("Toplam harcamadaki payı", yuzde(egt / toplam * 100) if toplam else "–"),
              (f"Öğrenci başı eğitim harcaması ({be})", tl(ozs["egitim"].sum() / ogr) if ogr else "–")])
    st.caption("Öğrenci başı = öğrenci sayısı bilinen kurumların eğitim harcaması ÷ öğrenci sayısı." if ogr
               else "Öğrenci başı harcama için üstten tek bir dönem seçin.",
               help="Öğrenci sayısı “Kurum bilgileri”nden ya da satış faturalarından gelir.")
    if secili.empty:
        st.info("Seçili dönemde doğrudan eğitim harcaması yok.")
        return {}

    st.markdown("**Alanlara göre dağılım**")
    al = secili.groupby("alan", as_index=False)["tutar"].sum().sort_values("tutar", ascending=False)
    al["pay"] = al["tutar"] / egt * 100 if egt else 0.0
    if ogr:
        al["ogrenci_basi"] = al["tutar"] / ogr
    sol, sag = st.columns([3, 2])
    cizim = al.assign(Tutar=al["tutar"].map(lambda v: f"{tl(v)} {be}"), Pay=al["pay"].map(yuzde))
    sol.altair_chart(
        alt.Chart(cizim).mark_bar(color="#2f6f9f").encode(
            y=alt.Y("alan:N", sort=list(cizim["alan"]), title=None, axis=alt.Axis(labelLimit=260)),
            x=alt.X("tutar:Q", title=f"Tutar ({be})", axis=EKSEN),
            tooltip=[alt.Tooltip("alan:N", title="Alan"), "Tutar:N", "Pay:N"],
        ).properties(height=max(160, 28 * len(cizim) + 40)), width="stretch")
    alan_tablo = al.rename(columns={"alan": "Alan", "tutar": f"Tutar ({be})", "pay": "Eğitim içindeki pay %",
                                    "ogrenci_basi": f"Öğrenci başı ({be})"})
    sag.dataframe(alan_tablo, hide_index=True, width="stretch",
                  column_config={f"Tutar ({be})": TAM, f"Öğrenci başı ({be})": TAM,
                                 "Eğitim içindeki pay %": st.column_config.NumberColumn(format="%.1f")})

    alan = st.selectbox("Bir alanın kalemlerini göster", ["(seçin)"] + list(al["alan"]), key="egitim_alan_secimi")
    if alan != "(seçin)":
        kal = secili[secili["alan"] == alan].fillna({"mal_adi": "", "firma": "", "alt_grup": ""})
        kal = (kal.groupby(["mal_adi", "firma", "grup", "alt_grup"], as_index=False)["tutar"].sum()
               .sort_values("tutar", ascending=False).head(300))
        st.dataframe(kal.rename(columns={"mal_adi": "Mal / Hizmet", "firma": "Firma", "grup": "Grup",
                                         "alt_grup": "Alt Grup", "tutar": f"Tutar ({be})"}),
                     hide_index=True, width="stretch", height=300, column_config={f"Tutar ({be})": TAM})
        st.caption("Bir kalem yanlış alandaysa “Gruplar” sayfasından grubunu / alt grubunu düzeltin; alan, alt gruba "
                   "göre belirlenir.")

    st.markdown("**Dönemlere ve kurumlara göre**")
    if oz.empty:
        st.info("Öğrenci başı karşılaştırma için “Kurum bilgileri” sayfasından kurumların sayılarını girin.")
        donem_tablo = eg.groupby(["birim", "yil"], as_index=False)["tutar"].sum()
        donem_tablo = donem_tablo.assign(donem=donem_tablo["yil"].map(donem_etiketi)).rename(columns={
            "birim": "Kurum / Şube", "donem": "Dönem", "tutar": f"Eğitim harcaması ({be})"})[
            ["Kurum / Şube", "Dönem", f"Eğitim harcaması ({be})"]]
        st.dataframe(donem_tablo, hide_index=True, width="stretch", column_config={f"Eğitim harcaması ({be})": TAM})
    else:
        donem_tablo = oz.assign(donem=oz["yil"].map(donem_etiketi)).rename(columns={
            "birim": "Kurum / Şube", "donem": "Dönem", "ay": "Veri olan ay", "toplam": f"Toplam harcama ({be})",
            "egitim": f"Eğitim harcaması ({be})", "pay": "Eğitimin payı %", "ogrenci": "Öğrenci",
            "ogrenci_basi": f"Öğrenci başı eğitim ({be})"})[
            ["Kurum / Şube", "Dönem", "Veri olan ay", f"Toplam harcama ({be})", f"Eğitim harcaması ({be})",
             "Eğitimin payı %", "Öğrenci", f"Öğrenci başı eğitim ({be})"]]
        ayar = {c: TAM for c in donem_tablo.columns if be in c}
        ayar["Eğitimin payı %"] = st.column_config.NumberColumn(format="%.1f")
        st.dataframe(donem_tablo, hide_index=True, width="stretch", column_config=ayar)
        notlar = []
        if (oz["ay"] < 12).any():
            notlar.append("Veri olan ayı 12'den az olan dönemler eksik dönemdir; tutarlar olduğundan düşük görünür.")
        if be == "TL":
            notlar.append("Dönemler arası karşılaştırma için kenar menüden USD ya da bugünkü TL seçin.")
        if notlar:
            st.caption(" ".join(notlar))
        ciz = oz[oz["ogrenci_basi"].notna() & (oz["ay"] >= 12)]
        if ciz["yil"].nunique() >= 2:
            ciz = ciz.assign(Yil=ciz["yil"].map(donem_etiketi), Tutar=ciz["ogrenci_basi"].map(lambda v: f"{tl(v)} {be}"))
            st.altair_chart(
                alt.Chart(ciz).mark_line(point=True).encode(
                    x=alt.X("Yil:O", title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("ogrenci_basi:Q", title=f"Öğrenci başı eğitim harcaması ({be})", axis=EKSEN),
                    color=alt.Color("birim:N", title="Kurum / Şube", legend=alt.Legend(orient="bottom")),
                    tooltip=[alt.Tooltip("birim:N", title="Kurum"), alt.Tooltip("Yil:O", title="Dönem"), "Tutar:N"],
                ).properties(height=280), width="stretch")
    alan_donem = eg.assign(donem=eg["yil"].map(donem_etiketi)).pivot_table(
        index="alan", columns="donem", values="tutar", aggfunc="sum", fill_value=0.0)
    if alan_donem.shape[1] >= 2:
        st.markdown("**Alanların dönemlere göre tutarı**")
        alan_donem = alan_donem.loc[alan_donem.sum(axis=1).sort_values(ascending=False).index].round(0)
        alan_donem.index.name = "Alan"
        alan_donem.columns.name = None
        st.dataframe(alan_donem.reset_index(), hide_index=True, width="stretch",
                     column_config={c: TAM for c in alan_donem.columns})
    return {"Eğitim Alanları": alan_tablo, "Eğitim Dönemlere Göre": donem_tablo}


def grup_karnesi(con, surum, r, yil, tum, f):
    """Harcama grubunun ayrıntısı: özet, aylık seyir, alt gruplar, firmalar ve kalemler (kalem araması ile)."""
    be = birim_etiketi(f)
    grup = r["grup"]
    with st.container(border=True):
        st.subheader(f"Grup ayrıntısı: {grup}")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"Tutar ({be})", tl(r["tutar"]))
        c2.metric("Harcamadaki payı", yuzde(r["pay"]))
        c3.metric("Fatura", tl(r["fatura"]))
        c4.metric("Firma", tl(r["firma"]))
        ag = a(surum, "ay_grup", f, yil)
        ag = ag[ag["grup"] == grup]
        if not ag.empty:
            aylar = sorted(ag["ay"].unique())
            ag = ag.assign(Ay=ag["ay"].map(analiz.ay_etiketi), Tutar=ag["tutar"].map(lambda v: f"{tl(v)} {be}"))
            st.altair_chart(alt.Chart(ag).mark_bar().encode(
                x=alt.X("Ay:O", sort=[analiz.ay_etiketi(x) for x in aylar], title=None),
                y=alt.Y("tutar:Q", title=f"Tutar ({be})", axis=EKSEN),
                color=alt.Color("grup:N", scale=renk_olcegi(ag["grup"], tum), legend=None),
                tooltip=["Ay:N", "Tutar:N"]).properties(height=220), width="stretch")
        s1, s2 = st.columns(2)
        s1.markdown("**Alt gruplar**")
        ad = a(surum, "alt_grup_ozeti", f, yil, grup)
        s1.dataframe(ad.assign(tutar=ad["tutar"].round(0)).rename(columns={
            "alt_grup": "Alt Grup", "tutar": f"Tutar ({be})", "pay": "Pay %", "satir": "Kalem", "firma": "Firma"})[
            ["Alt Grup", f"Tutar ({be})", "Pay %", "Kalem", "Firma"]], hide_index=True, width="stretch", height=280,
            column_config={f"Tutar ({be})": TAM, "Pay %": st.column_config.NumberColumn(format="%.1f")})
        s2.markdown("**Firmalar**")
        gf = a(surum, "grup_firmalari", f, yil, grup)
        s2.dataframe(gf.assign(tutar=gf["tutar"].round(0)).rename(columns={
            "unvan": "Firma", "tutar": f"Tutar ({be})", "pay": "Grup içi pay %", "fatura": "Fatura"})[
            ["Firma", f"Tutar ({be})", "Grup içi pay %", "Fatura"]], hide_index=True, width="stretch", height=280,
            column_config={f"Tutar ({be})": TAM, "Grup içi pay %": st.column_config.NumberColumn(format="%.1f")})
        st.markdown("**Kalemler**")
        gk = a(surum, "grup_kalemleri", f, yil, grup)
        aranan = st.text_input("Mal / hizmet ara", key=f"giris_grup_kalem_ara|{grup}", placeholder="Örnek: kitap",
                               help="Grubun kalemleri arasında arar (Türkçe harf ve büyük / küçük harf fark etmez).")
        if aranan.strip():
            gk = gk[gk["mal_adi"].fillna("").map(g.anahtar).str.contains(g.anahtar(aranan.strip()), regex=False)]
        st.dataframe(gk.rename(columns={"mal_adi": "Mal / Hizmet", "alt_grup": "Alt Grup", "firma": "Firma",
                                        "fatura": "Fatura", "miktar": "Miktar", "birim": "Birim",
                                        "tutar": f"Tutar ({be})"}),
                     hide_index=True, width="stretch", height=320,
                     column_config={f"Tutar ({be})": PARA, "Miktar": PARA})


def kisi_basi_bolumu(surum, f, be):
    st.subheader("Kişi başına harcama")
    kb = a(surum, "kisi_basi", f)
    if kb.empty:
        st.info("Öğrenci, sınıf, personel ve m² başına harcamayı görmek için “Kurum bilgileri” "
                "sayfasından kurumların sayılarını girin.")
        return
    kb = kb.assign(donem=kb["yil"].map(donem_etiketi), bilgi_donemi=kb["bilgi_yili"].map(donem_etiketi))
    kb["ogrenci_kaynak"] = kb["ogrenci_kaynak"].map(
        {"elle": "Elle", "fatura": "Satış faturası", "elle (yakın dönem)": "Elle (yakın dönem)"})
    tablo = kb.drop(columns=["yil", "bilgi_yili"]).rename(columns={
        "ogrenci_kaynak": "Öğrenci kaynağı",
        "birim": "Kurum / Şube", "donem": "Dönem", "ay": "Veri olan ay", "tutar": f"Harcama ({be})",
        "ogrenci": "Öğrenci", "ogrenci_basi": f"Öğrenci başı ({be})", "sinif_basi": f"Sınıf başı ({be})",
        "personel_basi": f"Personel başı ({be})", "m2_basi": f"m² başı ({be})",
        "bilgi_donemi": "Kullanılan bilgi dönemi"})
    tablo = tablo[["Kurum / Şube", "Dönem"] + [c for c in tablo.columns if c not in ("Kurum / Şube", "Dönem")]]
    st.dataframe(tablo, hide_index=True, width="stretch",
                 column_config={c: TAM for c in tablo.columns if be in c})
    eksik = kb[kb["ay"] < 12]
    notlar = []
    if not eksik.empty:
        notlar.append("Veri olan ayı 12'den az olan dönemler (" + ", ".join(
            f"{r.birim} {r.donem}" for r in eksik.itertuples()) + ") eksik dönemdir; kişi başı tutar "
            "olduğundan düşük görünür.")
    if (kb["bilgi_yili"] != kb["yil"]).any():
        notlar.append("“Kullanılan bilgi dönemi” farklıysa o dönem için sayı girilmemiştir; en yakın "
                      "dönemin sayısı kullanılmıştır.")
    if be == "TL":
        notlar.append("Dönemler arası karşılaştırma için kenar menüden USD ya da bugünkü TL seçin.")
    if notlar:
        st.caption(" ".join(notlar))
    cizim = kb[kb["ogrenci_basi"].notna() & (kb["ay"] >= 12)]
    if cizim["yil"].nunique() >= 2:
        cizim = cizim.assign(Tutar=cizim["ogrenci_basi"].map(lambda v: f"{tl(v)} {be}"),
                             Yil=cizim["donem"])
        st.altair_chart(
            alt.Chart(cizim).mark_line(point=True).encode(
                x=alt.X("Yil:O", title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("ogrenci_basi:Q", title=f"Öğrenci başı harcama ({be})", axis=EKSEN),
                color=alt.Color("birim:N", title="Kurum / Şube", legend=alt.Legend(orient="bottom")),
                tooltip=[alt.Tooltip("birim:N", title="Kurum"), alt.Tooltip("Yil:O", title="Dönem"), "Tutar:N"],
            ).properties(height=300),
            width="stretch",
        )


def yillik_degisim(con, surum, yg, tum, f):
    st.caption(
        "Karşılaştırma, her grubun o dönemki toplam harcama içindeki payı üzerinden yapılır. "
        "Pay, harcama alışkanlığının gerçekten değişip değişmediğini gösterir."
    )
    esik = st.slider("Kaç puanlık pay değişimi dikkat çekici sayılsın?", 2, 15, 5,
                     help="Örnek: 5 seçiliyse payı %20'den %25'e çıkan bir grup işaretlenir.")
    _, pay = analiz.pay_tablosu(yg)
    bulgular = analiz.degisimler(yg, float(esik), birim_etiketi(f))

    kapsam = a(surum, "yil_kapsami", f)
    eksik = kapsam[kapsam["ay_sayisi"] < 12]
    if not eksik.empty:
        st.warning(
            "Bazı dönemlerin verisi eksik: "
            + "; ".join(
                f"{r.yil} döneminde {r.ay_sayisi} ay "
                f"({analiz.ay_etiketi(r.ilk_ay)} – {analiz.ay_etiketi(r.son_ay)})"
                for r in eksik.itertuples())
            + ". Mevsime bağlı harcamalar (ısınma, okul açılışı alımları gibi) bu dönemlerde "
            "payları olduğundan farklı gösterebilir."
        )

    cizim = yg.copy()
    toplamlar = cizim.groupby("yil")["tutar"].transform("sum")
    cizim["Pay"] = (cizim["tutar"] / toplamlar * 100).map(yuzde)
    cizim["Tutar"] = cizim["tutar"].map(lambda v: f"{tl(v)} {birim_etiketi(f)}")
    st.altair_chart(
        alt.Chart(cizim).mark_bar().encode(
            x=alt.X("yil:O", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("tutar:Q", stack="normalize", title="Toplam içindeki pay", axis=alt.Axis(format="%")),
            color=alt.Color("grup:N", scale=renk_olcegi(cizim["grup"], tum),
                            legend=alt.Legend(orient="bottom", title=None, columns=4)),
            order=alt.Order("tutar:Q", sort="descending"),
            tooltip=[alt.Tooltip("yil:O", title="Dönem"), alt.Tooltip("grup:N", title="Grup"),
                     "Pay:N", "Tutar:N"],
        ).properties(height=400),
        width="stretch",
    )

    st.markdown("**Grupların dönemlere göre payı** — renkli hücreler bir önceki döneme göre "
                "dikkat çeken değişimi gösterir: 🟥 belirgin artış · 🟧 artış · 🟦 azalış")
    isaret = {(b["grup"], b["sonra"]): b for b in bulgular}

    def boya(_):
        css = pd.DataFrame("", index=pay.index, columns=pay.columns)
        for (grup, yil), b in isaret.items():
            if b["tur"] == "azalis":
                renk = "rgba(37, 99, 235, 0.35)"
            elif b["belirgin"]:
                renk = "rgba(220, 38, 38, 0.50)"
            else:
                renk = "rgba(245, 158, 11, 0.50)"
            css.at[grup, yil] = f"background-color: {renk}"
        return css

    gosterim = pay.copy()
    gosterim.index.name = "Grup"
    st.dataframe(gosterim.style.apply(boya, axis=None).format(yuzde), width="stretch")

    st.markdown("**Dikkat çeken değişiklikler**")
    if not bulgular:
        st.success("Yıllar arasında bu ölçüye göre dikkat çeken bir pay değişimi yok.")
    son_yil = max((b["sonra"] for b in bulgular), default=None)
    for sonra in sorted({b["sonra"] for b in bulgular}, reverse=True):
        grubu = [b for b in bulgular if b["sonra"] == sonra]
        with st.expander(f"{grubu[0]['once']} → {sonra}  ({len(grubu)} değişim)", expanded=sonra == son_yil):
            for b in grubu:
                if b["tur"] == "azalis":
                    st.info(b["cumle"], icon="🔻")
                elif b["belirgin"]:
                    st.error(b["cumle"], icon="🔺")
                else:
                    st.warning(b["cumle"], icon="🔺")


# ============================================================== firma analizi
def sayfa_firma(con, surum, durum, f):
    st.title("Firma Analizi")
    kapsam_notu(durum, f)
    be = birim_etiketi(f)
    tum = vt.tum_gruplar(con)
    k1, k2, k3 = st.columns([1, 2, 1])
    with k1:
        yil = donem_secimi(durum["yillar"], "firma_donem")
    siralama = k2.radio("Sıralama", ["Tutara göre", "Fatura sayısına göre"], horizontal=True)
    kac = k3.selectbox("Gösterilecek firma", [10, 20, 50, "Tümü"], index=1)
    kapali_liste_notu(con, f, yil)

    firmalar = a(surum, "firma_ozeti", f, yil)
    if firmalar.empty:
        st.info("Bu seçimde analiz edilecek fatura yok.")
        return
    olcu = "fatura" if siralama.startswith("Fatura") else "tutar"
    firmalar = firmalar.sort_values([olcu, "tutar"], ascending=False).reset_index(drop=True)
    tutara_gore = firmalar.sort_values("tutar", ascending=False)
    en_cok_fatura = firmalar.sort_values("fatura", ascending=False).iloc[0]
    en_cok_tutar = tutara_gore.iloc[0]

    ao.ozet([("Alım yapılan firma", len(firmalar)), ("İlk 5 firmanın harcamadaki payı", yuzde(tutara_gore.head(5)["pay"].sum(), 0)),
              ("İlk 10 firmanın payı", yuzde(tutara_gore.head(10)["pay"].sum(), 0))])
    st.caption(f"En çok fatura: **{arayuz.md_kacis(str(en_cok_fatura.unvan)[:40])}** ({en_cok_fatura.fatura}) · en yüksek tutar: "
               f"**{arayuz.md_kacis(str(en_cok_tutar.unvan)[:40])}** ({yuzde(en_cok_tutar.pay, 0)})",
               help=f"En çok fatura kesen firma {arayuz.md_kacis(en_cok_fatura.unvan)} ({en_cok_fatura.fatura} fatura). En yüksek tutarlı firma "
                    f"{arayuz.md_kacis(en_cok_tutar.unvan)} ({tl(en_cok_tutar.tutar)} {be}, toplamın {yuzde(en_cok_tutar.pay, 0)} kadarı).")

    gosterilen = firmalar if kac == "Tümü" else firmalar.head(int(kac))
    st.subheader("Firmalar ve fatura ettikleri gruplar")
    fg = a(surum, "firma_grup", f, yil)
    ilk50 = gosterilen.head(50)[["vkn", "unvan", "tutar"]].copy()
    # Her firmaya ayrı satır: adlar kısaltılır, aynı kısaltmaya düşen firmalar (2), (3) ile ayrılır
    kisa = ilk50["unvan"].fillna("").str.slice(0, 40)
    ilk50["Firma"] = kisa + kisa.groupby(kisa).cumcount().map(lambda n: f" ({n + 1})" if n else "")
    ilk50["Toplam"] = ilk50["tutar"].map(lambda v: f"{tl(v)} {be}")
    cizim = fg[fg["vkn"].isin(ilk50["vkn"])].merge(ilk50[["vkn", "unvan", "Firma"]], on="vkn")
    cizim["Tutar"] = cizim["tutar"].map(lambda v: f"{tl(v)} {be}")
    sira = list(ilk50["Firma"])
    secim_firma = alt.selection_point(name="firma", fields=["vkn"], on="dblclick", clear=False)
    y = alt.Y("Firma:N", sort=sira, title=None, axis=alt.Axis(labels=False, ticks=False, domain=False, minExtent=290))
    ipucu = [alt.Tooltip("unvan:N", title="Firma")]
    satir_alani = alt.Chart(ilk50).mark_bar(opacity=0.001).encode(      # satırın tamamı tıklanabilir (görünmez)
        y=y, x=alt.value(0), x2=alt.value("width"), tooltip=ipucu + [alt.Tooltip("Toplam:N", title="Toplam")])
    sutunlar = alt.Chart(cizim).mark_bar().encode(
        y=y, x=alt.X("tutar:Q", title=f"Tutar ({be})", axis=EKSEN),
        color=alt.Color("grup:N", scale=renk_olcegi(cizim["grup"], tum),
                        legend=alt.Legend(orient="bottom", title=None, columns=3, labelLimit=220)),
        order=alt.Order("tutar:Q", sort="descending"),
        tooltip=ipucu + [alt.Tooltip("grup:N", title="Grup"), "Tutar:N"])
    adlar = alt.Chart(ilk50).mark_text(align="right", baseline="middle", dx=-8, fontSize=11.5, color=tema.renk("#4a5563", "#c3cbd6"),
                                       cursor="pointer").encode(y=y, x=alt.value(0), text="Firma:N", tooltip=ipucu)
    olay = st.altair_chart(
        alt.layer(satir_alani, sutunlar, adlar).add_params(secim_firma).properties(height=max(200, 26 * len(sira) + 90)),
        width="stretch", on_select="rerun", selection_mode="firma", key=f"firma_grafik|{yil}|{olcu}|{kac}|{f}")

    st.caption("Bir firmanın cari karnesini görmek için grafikte firmanın adına ya da sütununa **çift tıklayın** "
               "(ya da sağ tıklayın) veya tablodaki satırına tıklayın.")
    tablo = gosterilen.rename(columns={
        "unvan": "Firma", "fatura": "Fatura", "tutar": f"Tutar ({be})", "pay": "Pay %",
        "ortalama": f"Ort. fatura ({be})", "ilk": "İlk fatura", "son": "Son fatura",
        "gruplar": "Fatura ettiği gruplar",
    })[["Firma", "Fatura", f"Tutar ({be})", "Pay %", f"Ort. fatura ({be})", "İlk fatura",
        "Son fatura", "Fatura ettiği gruplar"]]
    secim = st.dataframe(
        tablo, hide_index=True, width="stretch", on_select="rerun",
        selection_mode="single-row", key=f"firma_tablosu|{yil}|{olcu}|{kac}|{f}",
        column_config={f"Tutar ({be})": TAM, f"Ort. fatura ({be})": TAM,
                       "Pay %": st.column_config.NumberColumn(format="%.1f"),
                       "Fatura ettiği gruplar": st.column_config.TextColumn(width="large")},
    )
    excel_dugmesi({"Firmalar": firmalar.drop(columns=["ana_grup"]).rename(columns={
        "vkn": "VKN", "unvan": "Firma", "fatura": "Fatura", "tutar": f"Tutar ({be})", "pay": "Pay %",
        "ortalama": f"Ort. fatura ({be})", "ilk": "İlk fatura", "son": "Son fatura",
        "gruplar": "Fatura ettiği gruplar"})}, "firma_analizi", "firma_excel")
    # Karne: grafikte ya da tabloda en son seçilen firma (hangisi değiştiyse o)
    g_sec = [x.get("vkn") for x in (olay.selection.get("firma") or []) if x.get("vkn")]
    g_sec = g_sec[0] if g_sec else None
    t_sec = gosterilen.iloc[secim.selection.rows[0]]["vkn"] if secim.selection.rows and secim.selection.rows[0] < len(gosterilen) else None
    karne, kaydir = son_secim("firma_karne", g_sec, t_sec)
    satir = firmalar[firmalar["vkn"] == karne]
    if karne and not satir.empty:
        kaydir_capa("firma-karne", kaydir)     # grafikten seçilince ekran karneye kayar
        cari_karne(con, surum, satir.iloc[0], yil, tum, f)


def cari_karne(con, surum, firma, yil, tum, f):
    be = birim_etiketi(f)
    st.divider()
    st.subheader(f"Cari karne: {firma.unvan}")
    vkn = firma.vkn
    if not str(vkn).startswith("ad:"):
        st.caption(f"VKN / TCKN: {vkn}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fatura", int(firma.fatura))
    c2.metric(f"Toplam ({be})", tl(firma.tutar))
    c3.metric(f"Ortalama fatura ({be})", tl(firma.ortalama))
    c4.metric("Harcamadaki payı", yuzde(firma.pay))
    st.markdown(f"İlk fatura **{arayuz.tr_tarih(firma.ilk)}**, son fatura **{arayuz.tr_tarih(firma.son)}**. "
                f"Fatura ettiği gruplar: {firma.gruplar}.")

    aylik = a(surum, "firma_aylik", f, vkn, yil)
    aylar = sorted(aylik["ay"].unique())
    aylik = aylik.assign(Ay=aylik["ay"].map(analiz.ay_etiketi),
                         Tutar=aylik["tutar"].map(lambda v: f"{tl(v)} {be}"))
    st.altair_chart(
        alt.Chart(aylik).mark_bar().encode(
            x=alt.X("Ay:O", sort=[analiz.ay_etiketi(x) for x in aylar], title=None),
            y=alt.Y("tutar:Q", title=f"Tutar ({be})", axis=EKSEN),
            color=alt.Color("grup:N", scale=renk_olcegi(aylik["grup"], tum),
                            legend=alt.Legend(orient="bottom", title=None, columns=4)),
            tooltip=["Ay:N", alt.Tooltip("grup:N", title="Grup"), "Tutar:N"],
        ).properties(height=280),
        width="stretch",
    )

    sol, sag = st.columns([3, 2])
    sol.markdown("**En çok alınan kalemler**")
    kalemler = a(surum, "firma_kalemleri", f, vkn, yil)
    aranan = sol.text_input("Mal / hizmet ara", key=f"giris_kalem_ara|{vkn}", placeholder="Örnek: kitap",
                            help="Firmanın kalemleri arasında arar (Türkçe harf ve büyük / küçük harf fark etmez). "
                                 "Sağdaki faturalar da yalnız bulunan kalemleri içerenlerle sınırlanır.")
    if aranan.strip():
        kalemler = kalemler[kalemler["mal_adi"].fillna("").map(g.anahtar).str.contains(
            g.anahtar(aranan.strip()), regex=False)].reset_index(drop=True)
    sol.caption("Bir kalemin satırına tıklayınca sağda yalnız o kalemin geçtiği faturalar listelenir.")
    k_sec = sol.dataframe(
        kalemler.rename(columns={
            "mal_adi": "Mal / Hizmet", "grup": "Grup", "alt_grup": "Alt Grup", "fatura": "Fatura",
            "miktar": "Miktar", "birim": "Birim", "tutar": f"Tutar ({be})",
            "ort_fiyat": f"Ort. birim fiyat ({be})"}),
        hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
        key=f"firma_kalem_tablo|{vkn}|{yil}|{aranan}",
        column_config={f"Tutar ({be})": PARA, f"Ort. birim fiyat ({be})": PARA, "Miktar": PARA},
    )
    secili_kalem = (kalemler.iloc[k_sec.selection.rows[0]]["mal_adi"]
                    if k_sec.selection.rows and k_sec.selection.rows[0] < len(kalemler) else None)
    if secili_kalem is not None:
        sag.markdown(f"**Faturaları** — yalnız “{secili_kalem}” geçenler")
        faturalar = a(surum, "firma_faturalari", f, vkn, yil, (secili_kalem,))
    elif aranan.strip():
        sag.markdown(f"**Faturaları** — yalnız “{aranan.strip()}” aramasına uyan kalemleri içerenler")
        faturalar = a(surum, "firma_faturalari", f, vkn, yil, tuple(kalemler["mal_adi"].dropna()))
    else:
        sag.markdown("**Faturaları**")
        faturalar = a(surum, "firma_faturalari", f, vkn, yil)
    sag.caption(f"{len(faturalar)} fatura. " + SAG_TIK_IPUCU)
    sag.dataframe(
        faturalar.rename(columns={
            "tarih": "Tarih", "fatura_no": "Fatura No", "birim": "Şube", "tip": "Tip",
            "para_birimi": "Para", "tl_gider": "Gider (TL)", "kdv": "KDV", "odenecek": "Ödenecek",
            "usd": "Gider (USD)"}),
        hide_index=True, width="stretch",
        column_config={"Gider (TL)": PARA, "KDV": PARA, "Ödenecek": PARA, "Gider (USD)": PARA},
    )


# =========================================================== sabit kıymetler
def sabit_onay_listesi(con, surum, f):
    """Sabit kıymet onay listesi (19.12.2026): sınırı aşan Demirbaş / Tamir Bakım / Bilişim alımlarına karar."""
    import vuk_omur as vo
    bek = hesapla(surum, "demirbas", "onay_bekleyenler", f[0])
    verilen, kurallar = demirbas.verilen_kararlar(con)
    firma_kurallari = demirbas.firma_kurallari(con)
    if bek.empty and verilen.empty and firma_kurallari.empty:
        return
    st.subheader(f"Onay bekleyenler ({len(bek)})")
    st.caption("VUK sınırını aşan Demirbaş, Tamir Bakım ve Bilişim alımları. Karar verilene dek programın önerisi geçerlidir (raporlar boş kalmaz); "
               "karar bütçe – gerçekleşen, fiş dökümü / Luca ve aşağıdaki listeye aynı yansır. Fatura yüklemesini durdurmaz.",
               help="Sabit kıymet: Demirbaş'ta 25x, Tamir Bakım'da 253, Bilişim'de 260. Gider: Demirbaş'ta 740.14, diğerlerinde kendi gider "
                    "hesabı. Özel maliyet: kiralık binadaki tadilat, 264. Süreler VUK faydalı ömür listesine göredir ("
                    f"kaynak: {vo.KAYNAK}): program ürün adından listenin kalemini önerir, emin değilse boş bırakır. Özel maliyette kira süresi "
                    "girilirse o süre, girilmezse listedeki 5 yıl (56); haklarda sözleşme süresi, süresizse 15 yıl (55). Süre kutusu her zaman "
                    "önce gelir.")
    if st.session_state.get("sk_ileti"):
        st.success(st.session_state.pop("sk_ileti"))
    if not bek.empty:
        tablo = pd.DataFrame({"Tarih": bek["tarih"].map(gun_ay_yil).tolist(), "Şube": bek["birim"].tolist(), "Fatura No": bek["fatura_no"].tolist(),
                              "Firma": bek["firma"].tolist(), "Mal / Hizmet": bek["mal_adi"].tolist(), "Grup": bek["grup"].tolist(),
                              "Birim Maliyet (TL)": bek["birim_maliyet"].tolist(), "Tutar (TL)": bek["tutar"].tolist(),
                              "VUK Sınırı": bek["sinir"].tolist(), "Bugünkü öneri": bek["oneri"].tolist(),
                              "Önerilen VUK kalemi": bek["kalem_oneri"].map(vo.etiket).tolist()})
        if "kilit" in bek and (bek["kilit"] != "").any():        # Luca'ya aktarılmış / kapalı aydaki fatura
            tablo["Durum"] = ["Luca'ya aktarıldı" if k_.startswith("Bu fatura Luca") else "Kapalı ay" if k_ else "" for k_ in bek["kilit"]]
        sec = st.dataframe(tablo, hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row",
                           # V.1.2: karardan sonra seçim sıfırlanır; kalan satırlara kaymaz
                           key="sk_onay|" + hashlib.md5("|".join(f"{a_}:{b_}" for a_, b_ in zip(bek["fatura_uuid"], bek["sira"])).encode()).hexdigest()[:10],
                           column_config={c: PARA for c in ("Birim Maliyet (TL)", "Tutar (TL)", "VUK Sınırı")})
        secili = [bek.iloc[i] for i in (sec.selection.rows if sec else [])]
        c1, c2, c3 = st.columns([3, 1, 2])
        karar = c1.radio("Karar", demirbas.KARARLAR, format_func=demirbas.KARAR_ADI.get, horizontal=True, key="sk_karar")
        sure = c2.number_input("Süre (yıl)", min_value=1, max_value=50, value=None, step=1, key="sk_sure", disabled=karar == demirbas.K_GIDER,
                               help="Boşsa seçilen kalemin listedeki süresi. Özel maliyette kira süresi (boşsa 5 yıl), haklarda sözleşme süresi "
                                    "(süresizse 15 yıl).")
        _oner = {x["kalem_oneri"] for x in secili}
        _sec = [""] + list(vo.KALEMLER)
        _vars = next(iter(_oner)) if len(_oner) == 1 and next(iter(_oner)) else ("ozel_maliyet" if karar == demirbas.K_OZEL else "")
        kalem = st.selectbox("VUK listesi kalemi", _sec, index=_sec.index(_vars), format_func=lambda k: vo.etiket(k) if k else "— seçilmedi —",
                             key="sk_kalem|" + "|".join(f"{x['fatura_uuid']}:{x['sira']}" for x in secili)[:200] + "|" + karar,
                             disabled=karar == demirbas.K_GIDER,
                             help="Program ürün adından önerir; seçilen satırların önerisi aynı değilse boş gelir, siz seçersiniz.")
        hep = c3.checkbox("Bu kalemi hep böyle", key="sk_hep",
                          help="Aynı gruptaki aynı adlı, bu faturadan SONRAKİ tarihli alımlar da bu kararla gelir, onay beklemez (aynı gün ve "
                               "önceki alımlar listede kalır). Özel maliyette yalnız aynı şubenin alımları; Luca'ya aktarılmış faturalara "
                               "uygulanmaz. Program kendiliğinden özel maliyet seçmez.")
        firma_hep = c3.checkbox("Bu firmanın bu kalemi hep gider", key="sk_firma_hep", disabled=karar != demirbas.K_GIDER or hep,
                                help="Karar Gider iken: aynı firmanın aynı adlı kalemi, bu faturadan SONRAKİ alımlarda onay beklemeden gider yazılır "
                                     "(her ay gelen lisans yenileme gibi). Kapalı aydaki ve Luca'ya aktarılmış faturalara uygulanmaz. Kurallar "
                                     "aşağıdaki listede görünür ve silinir.") and karar == demirbas.K_GIDER and not hep
        _sec_satir = [(x["fatura_uuid"], int(x["sira"]), x["grup"], x["mal_adi"]) for x in secili]
        _kilitli = [x["kilit"] for x in secili if x.get("kilit")]
        if _kilitli:
            st.warning(_kilitli[0])
        if (hep or firma_hep) and secili and not _kilitli:          # kuralın şu an alacağı satırlar kaydetmeden önce görünür
            try:
                _on = demirbas.kural_onizleme(con, _sec_satir, karar, firma=firma_hep)
            except ValueError as e:
                _on = None
                st.warning(str(e))
            if _on is not None and _on.empty:
                st.caption("Şu an bekleyen başka satır yok; sonraki alımlar bu kararla gelir.")
            elif _on is not None:
                st.markdown(f"**Kural şu an {len(_on)} bekleyen satırı da alacak:**")
                st.dataframe(pd.DataFrame({"Tarih": _on["tarih"].map(gun_ay_yil).tolist(), "Şube": _on["birim"].tolist(),
                                           "Mal / Hizmet": _on["mal_adi"].tolist(), "Tutar (TL)": _on["tutar"].tolist()}),
                             hide_index=True, width="stretch", column_config={"Tutar (TL)": PARA})
        if st.button(f"Kararı kaydet ({len(secili)} satır)", key="sk_kaydet", type="primary", disabled=ANALIZ_SALT_OKUNUR or not secili):
            try:
                demirbas.karar_yaz(con, _sec_satir, karar, sure, hep, (KULLANICI or {}).get("ad"), kalem=kalem or None,
                                   firma_hep=firma_hep)
            except ValueError as e:
                st.error(str(e))
            else:
                st.session_state["sk_ileti"] = f"{len(secili)} satırın kararı kaydedildi: {demirbas.KARAR_ADI.get(karar, karar)}."
                st.rerun()
    if not firma_kurallari.empty:
        with st.expander(f"Hep gider yazılan firma kalemleri ({len(firma_kurallari)})"):
            fk = st.dataframe(pd.DataFrame({"Firma": firma_kurallari["firma"].tolist(), "Mal / Hizmet": firma_kurallari["ad"].tolist(),
                                            "Bu tarihten sonraki alımlar": firma_kurallari["bas_tarih"].map(gun_ay_yil).tolist(),
                                            "Kaydeden": firma_kurallari["kim"].fillna("").tolist()}),
                              hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row", key=f"sk_firma_kural|{len(firma_kurallari)}")
            fs = [firma_kurallari.iloc[i] for i in (fk.selection.rows if fk else [])]
            if st.button(f"Kuralı sil ({len(fs)})", key="sk_firma_sil", disabled=ANALIZ_SALT_OKUNUR or not fs,
                         help="Açık aydaki alımlar yeniden onay bekler; kapalı aydaki ve Luca'ya aktarılmış faturalar gider olarak kalır."):
                n = demirbas.firma_kurali_sil(con, [(x["vkn"], x["anahtar"]) for x in fs], (KULLANICI or {}).get("ad"))
                st.session_state["sk_ileti"] = f"{len(fs)} kural silindi." + (f" Kapalı aydaki / Luca'ya aktarılmış {n} satır gider olarak kaldı." if n else "")
                st.rerun()
    if not verilen.empty:
        with st.expander(f"Verilen kararlar ({len(verilen)})"):
            vt_ = pd.DataFrame({"Tarih": verilen["tarih"].map(gun_ay_yil).tolist(), "Şube": verilen["birim"].tolist(),
                                "Mal / Hizmet": verilen["mal_adi"].tolist(), "Grup": verilen["grup"].tolist(), "Tutar (TL)": verilen["tutar"].tolist(),
                                "Karar": verilen["karar"].map(demirbas.KARAR_ADI).tolist(),
                                "Süre (yıl)": [int(x) if x == x and x is not None else None for x in verilen["sure"]],
                                "VUK kalemi": [vo.etiket(x) if isinstance(x, str) else "—" for x in verilen["kalem"]]})
            sv = st.dataframe(vt_, hide_index=True, width="stretch", key="sk_verilen", on_select="rerun", selection_mode="multi-row",
                              column_config={"Tutar (TL)": PARA})
            gs = [verilen.iloc[i] for i in (sv.selection.rows if sv else [])]
            kd = st.checkbox("“Hep böyle” kuralını da kaldır", key="sk_kural_sil")
            if st.button(f"Kararı geri al ({len(gs)} satır)", key="sk_geri", disabled=ANALIZ_SALT_OKUNUR or not gs):
                try:
                    demirbas.karar_geri_al(con, [(x["fatura_uuid"], int(x["sira"]), x["grup"], x["mal_adi"]) for x in gs], kd)
                except ValueError as e:
                    st.error(str(e))
                else:
                    st.rerun()
            if not kurallar.empty:
                st.caption("“Hep böyle” kuralları: " + "; ".join(f"{r_.grup} · {r_.anahtar} → {demirbas.KARAR_ADI[r_.karar]}"
                                                               for r_ in kurallar.itertuples()))
    st.divider()


def sayfa_sabit(con, surum, durum, f):
    st.title("Sabit Kıymetler")
    st.caption(
        "Demirbaş kalemleri, alındığı yılın VUK md. 313 sınırıyla **birim maliyet** üzerinden karşılaştırılır. Liste öneridir; nihai karar mali müşavirindir.",
        help="Sınırın yılı, hesap döneminin başladığı yıldır; Ayarlar’dan fatura tarihinin takvim yılı da seçilebilir. Sınırı aşanlar aktifleştirme adayıdır; "
             "taşıtlar tutarından bağımsız aktifleştirilir. Amortisman sınıfı ve faydalı ömür VUK faydalı ömür listesinden, alt gruptan (Tamir Bakım / Bilişim'de ürün adından) önerilir; onay listesinde seçilen kalem ve süre önce gelir. Amortisman normal yöntemle ve "
             f"hesap dönemi ({dn.aciklama(BAS_AY)}) bazında, alım döneminde tam yıl olarak hesaplanmıştır. Taşıtlarda ilk dönem kıst hesaplanır "
             "(alındığı aydan dönem sonuna kalan ay ÷ 12), ilk dönemden artan kısım ikinci dönemde ayrılır; mali müşavirinizle teyit edin. "
             "İkinci dönemi güncellemeden önce bitmiş araçta artan kısım ömrün sonunda kalır. Bu kural binek otomobil içindir, ticari araçta tam yıl ayrılır. Binek otomobillerdeki "
             "amortisman ve gider kısıtlaması hesaba katılmamıştır."
    )
    sabit_onay_listesi(con, surum, f)
    df = hesapla(surum, "demirbas", "liste", f, f[2])
    if df.empty:
        st.info("Bu seçimde demirbaş kalemi yok.")
        if zms and KAYIT_ACIK:      # 3.1: gider belgesinden gelen demirbaşın zimmeti yine yapılabilsin
            zms.bolum(df)
        return
    k1, k2, k3 = st.columns([2, 2, 2])
    kararlar = k1.multiselect("Karar", ["Aktifleştir", "Toplu alım – değerlendir", demirbas.OZEL, "Gider yazılabilir"],
                              default=["Aktifleştir", "Toplu alım – değerlendir", demirbas.OZEL], placeholder="Hepsi")
    yillar = sorted(df["yil"].unique(), reverse=True)
    yil = k2.selectbox("Alım yılı", ["Tümü"] + [str(y) for y in yillar])
    siniflar = k3.multiselect("Sınıf", sorted(df["sinif"].unique()), placeholder="Hepsi")
    g_df = df[df["karar"].isin(kararlar)] if kararlar else df
    if yil != "Tümü":
        g_df = g_df[g_df["yil"] == int(yil)]
    if siniflar:
        g_df = g_df[g_df["sinif"].isin(siniflar)]

    ao.ozet([("Kalem", tl(len(g_df))), ("Maliyet", tl(g_df["tutar"].sum())), ("Birikmiş amortisman", tl(g_df["birikmis"].sum())),
              ("Net defter değeri", tl(g_df["net_deger"].sum()) + " TL")])
    if f[2]:
        st.caption(f"Bugünkü yaklaşık değeri: **{tl(g_df['bugunku_deger'].sum())} TL**.",
                   help="USD karşılığı × güncel kur. Sınırlar Ayarlar sayfasından değiştirilebilir: "
                        + ", ".join(f"{y}: {tl(s)} TL" for y, s in sorted(demirbas.sinirlar(con).items())))

    st.subheader("Sınıflara göre özet")
    ozet = g_df.groupby(["sinif", "liste_no", "omur"]).agg(
        kalem=("tutar", "size"), maliyet=("tutar", "sum"), birikmis=("birikmis", "sum"),
        net=("net_deger", "sum")).reset_index().sort_values("maliyet", ascending=False)
    ozet.columns = ["Sınıf", "Liste No", "Faydalı Ömür", "Kalem", "Maliyet (TL)",
                    "Birikmiş Amortisman (TL)", "Net Değer (TL)"]
    st.dataframe(ozet, hide_index=True, width="stretch",
                 column_config={c: TAM for c in ozet.columns if "(TL)" in c})

    st.subheader("Liste")
    st.caption(SAG_TIK_IPUCU)
    liste = g_df.rename(columns={
        "tarih": "Tarih", "birim": "Şube", "fatura_no": "Fatura No", "firma": "Firma",
        "mal_adi": "Mal / Hizmet", "alt_grup": "Alt Grup", "miktar": "Miktar", "birim_adi": "Birim",
        "birim_maliyet": "Birim Maliyet (TL)", "tutar": "Tutar (TL)", "sinir": "VUK Sınırı",
        "karar": "Karar", "onay": "Onay", "sinif": "Sınıf", "liste_no": "Liste No", "omur": "Ömür",
        "yillik_amortisman": "Yıllık Amortisman", "birikmis": "Birikmiş Amortisman",
        "net_deger": "Net Değer", "bugunku_deger": "Bugünkü Değer (TL)", "usd": "Tutar (USD)",
    })[["Tarih", "Şube", "Fatura No", "Firma", "Mal / Hizmet", "Alt Grup", "Miktar", "Birim",
        "Birim Maliyet (TL)", "VUK Sınırı", "Tutar (TL)", "Tutar (USD)", "Karar", "Onay", "Sınıf", "Liste No",
        "Ömür", "Yıllık Amortisman", "Birikmiş Amortisman", "Net Değer", "Bugünkü Değer (TL)"]]
    st.dataframe(liste, hide_index=True, width="stretch", height=500,
                 column_config={c: PARA for c in ("Birim Maliyet (TL)", "Tutar (TL)", "Tutar (USD)",
                                                  "Yıllık Amortisman", "Birikmiş Amortisman",
                                                  "Net Değer", "Bugünkü Değer (TL)", "VUK Sınırı")})
    excel_dugmesi({"Sabit Kıymet Listesi": liste, "Sınıf Özeti": ozet}, "sabit_kiymetler", "sabit_excel")
    if zms and KAYIT_ACIK:          # 3.1 Zimmet: sayfanın EN ALTINDA (var olan düzen değişmez); girişle açılan Kayıt ve üstü kipte
        zms.bolum(df)


# ==================================================================== ikazlar
def kendi_kurallarim(con):
    """Kullanıcının kendi ikaz kuralları (tutar sınırı, yuvarlak tutar, irsaliyeli, firma, kalem)."""
    kur = ikaz.kurallar(con)
    with st.expander(f"⚙️ Kendi kurallarım ({int(kur['aktif'].sum()) if not kur.empty else 0} etkin)",
                     expanded=False):
        st.caption("Kendi inceleme ölçütlerinizi ekleyin.",
                   help="Kurala uyan faturalar ikaz listesine “Kendi kuralım” türüyle girer ve Faturalar › İkazlı faturalar sekmesinde görünür. Satır eklemek "
                        "için tablonun altındaki + işaretini, silmek için satırı seçip çöp kutusunu kullanın.")
        st.markdown("\n".join(f"- **{ikaz.KURAL_TURLERI[t]}:** {a}" for t, a in ikaz.KURAL_ACIKLAMA.items()))
        if kur.empty:   # ilk açılışta örnek kurallar (kapalı) gösterilir; kullanıcı açar ya da siler
            kur = pd.DataFrame([{"id": None, "aktif": 0, "tur": "tutar", "deger": "100.000", "grup": None, "siddet": 2},
                                {"id": None, "aktif": 0, "tur": "yuvarlak", "deger": "50.000", "grup": None, "siddet": 1},
                                {"id": None, "aktif": 0, "tur": "irsaliyeli", "deger": None, "grup": None, "siddet": 1}])
        siddet_adlari = {v: k for k, v in ikaz.SIDDET_ADI.items()}
        goster = pd.DataFrame({
            "id": kur["id"], "Etkin": kur["aktif"].astype(bool),
            "Kural": kur["tur"].map(ikaz.KURAL_TURLERI), "Değer": kur["deger"].fillna("").astype(str),
            "Grup": kur["grup"].fillna("Tümü"), "Şiddet": kur["siddet"].map(ikaz.SIDDET_ADI)})
        giris_aciklamasi(tablo=True)
        yeni = st.data_editor(
            goster, hide_index=True, num_rows="dynamic", width="stretch", key="giris_kendi_kurallar",
            column_config={
                "id": None, "Etkin": st.column_config.CheckboxColumn(default=True),
                "Kural": st.column_config.SelectboxColumn(options=list(ikaz.KURAL_TURLERI.values()), required=True),
                "Değer": st.column_config.TextColumn(help="Tutar / basamak ya da aranacak kelime"),
                "Grup": st.column_config.SelectboxColumn(options=["Tümü"] + vt.tum_gruplar(con), default="Tümü",
                                                         help="Yalnız bu gruptan kalemi olan faturalar"),
                "Şiddet": st.column_config.SelectboxColumn(options=list(ikaz.SIDDET_ADI.values()),
                                                           default=ikaz.SIDDET_ADI[ikaz.SARI])})
        if st.button("Kuralları kaydet", key="kendi_kural_kaydet", type="primary"):
            turler = {v: k for k, v in ikaz.KURAL_TURLERI.items()}
            def _tutar_degil(v):          # girişte kesin kural (14.12.2026): "12.5" / "1000.50" reddedilir; kayıtlı eski değer okunmaya devam eder
                try:
                    return not arayuz.tutar_coz(v)
                except arayuz.TutarHatasi:
                    return True
            hatali = [r["Kural"] for _, r in yeni.iterrows() if turler.get(r["Kural"]) in ("tutar", "yuvarlak") and _tutar_degil(r["Değer"])]
            if hatali:
                st.error(f"Tutar sınırı ve yuvarlak tutar kurallarında “Değer” bir tutar olmalı (ör. 100.000 ya da 1.250,50; nokta yalnız binlik, "
                         "virgül kuruş ayracıdır).")
            else:
                ikaz.kurallari_kaydet(con, pd.DataFrame({
                    "id": yeni["id"], "aktif": yeni["Etkin"].fillna(True), "tur": yeni["Kural"].map(turler),
                    "deger": yeni["Değer"], "grup": yeni["Grup"],
                    "siddet": yeni["Şiddet"].map(siddet_adlari).fillna(ikaz.SARI)}))
                st.session_state.pop("giris_kendi_kurallar", None)
                st.rerun()


def ikaz_faturalari_bolumu(con, r):
    """İkaz ayrıntısında ilgili faturalar (istek 04.12.2026): fiyat sapmasında aynı kalemin bütün alımları, sonra faturalar; satır seçilince faturanın ayrıntısı."""
    anahtar = hashlib.sha1(str(r["anahtar"]).encode("utf-8")).hexdigest()[:12]
    kars = ikaz.fiyat_karsilastirmasi(con, r)
    if not kars.empty:
        st.markdown(f"**Aynı kalemin alımları ({len(kars)})** – ortanca birim fiyat bu alımlardan hesaplanır; ikaza konu satır işaretli.")
        st.dataframe(kars.drop(columns="uuid").assign(Tarih=kars["Tarih"].map(arayuz.tr_tarih)), hide_index=True, width="stretch",
                     key=f"ikaz_kars|{anahtar}",
                     column_config={"İkaza konu": st.column_config.CheckboxColumn(width="small"), "Miktar": PARA,
                                    "Birim fiyat (USD)": PARA, "Birim fiyat (TL)": PARA,
                                    "Ortancanın katı": st.column_config.NumberColumn(format="%.2f")})
    fat = ikaz.ikaz_faturalari(con, r)
    if fat.empty:
        st.caption("Bu ikaz tek tek faturalara değil, bir döneme ya da kurum bilgisine dayanıyor; ilgili fatura listesi yok.")
        return fat
    st.markdown(f"**İlgili faturalar ({len(fat)})** – ayrıntısını görmek için satırı seçin; satıra sağ tıklayınca fatura ayrı pencerede açılır.")
    gos = fat.drop(columns="uuid").assign(Tarih=fat["Tarih"].map(arayuz.tr_tarih))
    sec = st.dataframe(gos, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(gos)), on_select="rerun",
                       selection_mode="single-row", key=f"ikaz_fat|{anahtar}",
                       column_config={"Ödenecek": PARA, "Gider (TL)": PARA, "Gider (USD)": PARA})
    satir = sec.selection.rows
    uuid = fat.iloc[satir[0]]["uuid"] if satir and satir[0] < len(fat) else (fat.iloc[0]["uuid"] if len(fat) == 1 else None)
    if uuid:
        with st.container(border=True):
            fatura_ayrintisi(con, uuid, tam=True, ek=f"ikaz{anahtar}")
    elif len(fat) > 1:
        st.caption("Faturanın kalemlerini ve görüntüsünü görmek için tablodan bir satır seçin.")
    return fat


def sayfa_ikazlar(con, surum, durum, f):
    st.title("İkazlar")
    st.caption(
        "İkazlar kanıt değil, **inceleme işaretidir**.",
        help="Program olağandışı ya da dikkat çeken alımları işaretler; her ikazın altında olası makul nedenler yazar. İncelediklerinize “İncelendi, makul” "
             "ya da “İncelendi, sorunlu” diyebilirsiniz. Tutar karşılaştırmaları USD üzerinden yapılır."
    )
    try:                                    # gözden geçirme 06.12.2026: önceki sürümlerde harf farkıyla iki kez kaydedilmiş aynı fatura
        _cift = vt.harf_farkli_mukerrerler(con)
    except Exception:
        _cift = []
    if _cift:
        st.warning(f"{len(_cift)} fatura iki kez kaydedilmiş görünüyor (önceki sürümlerde iki ayrı portaldan indirilmiş; fatura kimliği yalnız büyük / "
                   "küçük harf farkıyla aynı). Program hiçbirini silmez; fazla olanı fatura listesinde “İptal edildi” olarak işaretleyin.")
        st.dataframe(pd.DataFrame([{"Tür": "Alış" if c["tablo"] == "faturalar" else "Satış", "Fatura No": c["fatura_no"],
                                    "Tarih": pd.to_datetime(c["tarih"], format="ISO8601", errors="coerce"), "Toplam (TL)": float(c["tutar"] or 0)}
                                   for c in _cift]), hide_index=True, width="stretch",
                     column_config={"Toplam (TL)": PARA, "Tarih": st.column_config.DateColumn(format="DD.MM.YYYY")})          # sayı (sıralama sayısal), gösterim iki kuruş haneli
    if st.session_state.get("ikaz_ileti"):      # kaydedilen ikaz süzgeç dışında kalabilir; ileti sayfanın başında
        st.success(st.session_state.pop("ikaz_ileti"), icon=":material/check_circle:")
    girilen = {b for b, _ in vt.kurum_bilgileri(con, belgeden=True)}
    eksik = [b for b in vt.birimler(con) if b not in girilen]
    if eksik:
        st.info("Kapasite ikazları (ör. 30 sınıfa 5 yılda 185 akıllı tahta) için “Kurum bilgileri” "
                "sayfasından sınıf, öğrenci ve personel sayılarını girin. Bilgisi girilmemiş: "
                + ", ".join(eksik) + ".")
    kendi_kurallarim(con)
    tablo = hesapla(surum, "ikaz", "hepsi", (f[0], "TL", None))
    if tablo.empty:
        st.success("Bu seçimde ikaz yok.")
        return
    k1, k2, k3 = st.columns([2, 2, 2])
    turler = k1.multiselect("Tür", list(ikaz.TURLER.values()), placeholder="Hepsi")
    st.session_state.setdefault("ikaz_siddet", [ikaz.SIDDET_ADI[ikaz.KIRMIZI], ikaz.SIDDET_ADI[ikaz.TURUNCU]])
    siddetler = k2.multiselect("Şiddet", list(ikaz.SIDDET_ADI.values()), placeholder="Hepsi", key="ikaz_siddet")
    durumlar = k3.multiselect("Durum", ["Açık", "İncelendi, makul", "İncelendi, sorunlu"],
                              default=["Açık"], placeholder="Hepsi")
    g_t = tablo.copy()
    g_t["Tür"] = g_t["tur"].map(ikaz.TURLER)
    g_t["Şiddet"] = g_t["siddet"].map(ikaz.SIDDET_ADI)
    if turler:
        g_t = g_t[g_t["Tür"].isin(turler)]
    if siddetler:
        g_t = g_t[g_t["Şiddet"].isin(siddetler)]
    if durumlar:
        g_t = g_t[g_t["durum"].isin(durumlar)]

    sayac = tablo.groupby("siddet").size()
    ao.ozet([("Toplam ikaz", len(tablo)), ("🟥 Yüksek", int(sayac.get(ikaz.KIRMIZI, 0))), ("🟧 Orta", int(sayac.get(ikaz.TURUNCU, 0))),
              ("🟨 Düşük", int(sayac.get(ikaz.SARI, 0)))])
    st.caption(f"Gösterilen: {len(g_t)} ikaz.", help="Türlere göre: " + " · ".join(
        f"{ikaz.TURLER[t]} {n}" for t, n in tablo.groupby("tur").size().items()))
    # menüdeki, ana sayfadaki ve buradaki “açık ikaz” sayısı aynı ölçüyle (yüksek + orta); düşükler sayısıyla söylenir
    _dusuk = int(((tablo["siddet"] == ikaz.SARI) & (tablo["durum"] == "Açık")).sum())
    if _dusuk and siddetler and ikaz.SIDDET_ADI[ikaz.SARI] not in siddetler:
        st.button(f"{_dusuk} düşük ikaz gizli – göster", key="ikaz_dusuk_goster", type="tertiary",
                  on_click=lambda: st.session_state.update(ikaz_siddet=list(ikaz.SIDDET_ADI.values())))

    _it, _id = ikaz.tarih_donem(g_t["tarih"])      # 15.12.2026: gün → tarih sütunu (04.09.2025, kronolojik), dönem → metin
    gosterim = g_t.assign(usd=ikaz.usd_yuvarla(g_t["usd"]), Tarih=_it.values, Dönem=_id.values).rename(columns={
        "birim": "Şube", "baslik": "İkaz", "usd": "Tutar (USD)",
        "durum": "Durum"})[["Şiddet", "Tür", "Şube", "İkaz", "Tarih", "Dönem", "Tutar (USD)", "Durum"]]
    if g_t.empty:
        st.info("Seçtiğiniz süzgeçlere uyan ikaz yok.")
        return
    secim = st.dataframe(gosterim, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(gosterim)), on_select="rerun",
                         selection_mode="single-row", key=f"ikaz_tablosu|{turler}|{siddetler}|{durumlar}",
                         column_config={"Tutar (USD)": TAM, "Tarih": st.column_config.DateColumn(format="DD.MM.YYYY"),
                                        "İkaz": st.column_config.TextColumn(width="large")})
    secili = secim.selection.rows
    if secili and secili[0] < len(g_t):
        r = g_t.iloc[secili[0]]
        st.divider()
        st.subheader(r["baslik"])
        {ikaz.KIRMIZI: st.error, ikaz.TURUNCU: st.warning, ikaz.SARI: st.info}[r["siddet"]](
            r["aciklama"])
        st.markdown(f"**Olası açıklamalar:** {r['olasi']}.")
        fat = ikaz_faturalari_bolumu(con, r)
        d1, d2 = st.columns([1, 2])
        secenekler = ["Açık", "İncelendi, makul", ikaz.SORUNLU]
        yeni = d1.radio("Durum", secenekler, index=secenekler.index(r["durum"]),
                        key=f"durum_{r['anahtar']}")
        notu = d2.text_area("Not", value=r["not"] or "", key=f"giris_not_{r['anahtar']}")
        onceki = set(ikaz.ikazin_hatali_faturalari(con, r)) if not fat.empty else set()
        hatalilar = set()
        if yeni == ikaz.SORUNLU and not fat.empty:
            # karar 04.12.2026: sorunlu ikazda hatalı faturaları kullanıcı seçer; seçilenler bütçeden ve analizlerden çıkar
            st.markdown("**Hatalı faturalar** – işaretlediğiniz fatura bütün analizlerden çıkar.",
                        help="Reddedilen fatura gibi bütün analizlerden, bütçe – gerçekleşen karşılaştırmasından ve bütçe planının gider hesabından çıkar. "
                             "Örnek: mükerrer faturalardan biri geçerli kalır, öbürünü işaretleyin. İşareti kaldırınca ya da ikazı “makul”a çevirince "
                             "fatura geri gelir.")
            giris_aciklamasi(tablo=True)
            sec_t = fat[["uuid", "İkazdaki yeri", "Tarih", "Fatura No", "Firma", "Gider (TL)", "Durum"]].copy()
            sec_t.insert(1, "Hatalı", sec_t["uuid"].isin(onceki))
            sec_t["Tarih"] = sec_t["Tarih"].map(arayuz.tr_tarih)
            duz = st.data_editor(sec_t, hide_index=True, width="stretch", key=f"giris_hatali|{hashlib.sha1(str(r['anahtar']).encode()).hexdigest()[:12]}",
                                 disabled=[c for c in sec_t.columns if c != "Hatalı"],
                                 column_config={"uuid": None, "Hatalı": st.column_config.CheckboxColumn("Hatalı (çıkar)", width="small"),
                                                "Gider (TL)": arayuz.para_sutunu()})
            hatalilar = set(duz.loc[duz["Hatalı"].fillna(False).astype(bool), "uuid"])
        elif onceki:
            st.info(f"Bu ikazın incelemesinde hatalı işaretlenmiş {len(onceki)} fatura var; durumu “{ikaz.SORUNLU}” dışında kaydederseniz "
                    "bu faturalar yeniden analizlere ve bütçeye girer.")
        if st.button("Kaydet", type="primary", key=f"kaydet_{r['anahtar']}"):
            cikan, geri, kalan = ikaz.inceleme_kaydet(con, r, yeni, notu, hatalilar)
            vt.veri_degisti(con)
            st.session_state["ikaz_ileti"] = " ".join(x for x in [
                f"{len(cikan)} fatura hatalı işaretlendi, analizlerden ve bütçeden çıkarıldı. Fatura analizden çıktığı için ikaz "
                "listeden kalkabilir; geri almak için faturayı Fatura ayrıntısında açıp durumunu “Geçerli” yapın." if cikan else "",
                f"{len(geri)} fatura yeniden analizlere ve bütçeye alındı." if geri else "",
                ("Dokunulmayan: " + "; ".join(f"{n} ({d})" for n, d in kalan) + ".") if kalan else ""] if x) or "Kaydedildi."
            st.rerun()
    excel_dugmesi({"İkazlar": g_t.assign(Tarih=_it.values, Dönem=_id.values).rename(columns={
        "birim": "Şube", "baslik": "İkaz", "aciklama": "Açıklama", "olasi": "Olası nedenler",
        "usd": "Tutar (USD)", "firma": "Firma", "durum": "Durum", "not": "Not"})[
        ["Şiddet", "Tür", "Şube", "İkaz", "Açıklama", "Olası nedenler", "Firma", "Tarih", "Dönem",
         "Tutar (USD)", "Durum", "Not"]]}, "ikazlar", "ikaz_excel")


# ==================================================================== gruplar
KORUNAN_SATIR = "satır kapalı ayda ya da deftere kaydedilmiş"


def grup_koruma_notu(con, **kapsam):
    """Kaydetmeden önce: seçilen kalem / firmaların kaç satırı değişmeyecek (kapalı ay, deftere kaydedilmiş; karar 24.12.2026)."""
    n = vt.korunan_satir_sayisi(con, **kapsam) if any(kapsam.values()) else 0
    if n:
        st.caption(f"{tl(n)} {KORUNAN_SATIR}; grubu değişmez. Kural öbür satırlara ve sonraki faturalara uygulanır.")


def grup_sonucu(con, adet, ad, **kapsam):
    n = vt.korunan_satir_sayisi(con, **kapsam)
    return f"{tl(adet)} {ad} kaydedildi." + (f" {tl(n)} {KORUNAN_SATIR}; grubu değişmedi." if n else "")


def sayfa_gruplar(con, surum, durum, f):
    st.title("Gruplar")
    if "grup_sonucu" in st.session_state:
        st.success(st.session_state.pop("grup_sonucu"))
    st.caption(
        "Yanlış gruplanan kalemleri burada düzeltin; program atamanızı sonraki yüklemelerde de hatırlar.",
        help="Program her fatura kalemini adındaki anahtar kelimelere bakarak bir gruba ve alt gruba yerleştirir. Adından anlaşılamayan kalemler aynı "
             "faturadaki diğer kalemlere, sonra firmanın unvanına bakılarak tahmin edilir."
    )
    giris_aciklamasi(tablo=True)
    tum = vt.tum_gruplar(con)
    alt_gruplar = [""] + vt.tum_alt_gruplar(con)
    sayac = st.session_state.setdefault("grup_sayaci", 0)
    sekme_kalem, sekme_firma, sekme_yeni = st.tabs(["Kalemler", "Firmalar", "Yeni grup ekle"])

    with sekme_kalem:
        f1, f2, f3 = st.columns([2, 2, 2])
        gosterim = f1.selectbox("Göster", [
            "Tahminle gruplananlar", "Gruplanmamış kalemler", "Anahtar kelimeyle gruplananlar",
            "Elle atadıklarım", "Tüm kalemler"], key="grup_goster")
        grup_suzgeci = f2.selectbox("Grup", ["Tümü"] + tum)
        kelime = f3.text_input("Mal / hizmet adında ara", key="grup_arama")
        kapali_liste_notu(con, ((), "TL", None), grup=None if grup_suzgeci == "Tümü" else grup_suzgeci)

        kosul, deger = ["1=1"], []
        if gosterim == "Gruplanmamış kalemler":
            kosul.append("grup = ?"); deger.append(g.GRUPSUZ)
        elif gosterim == "Tahminle gruplananlar":
            kosul.append(f"grup_kaynak IN ({', '.join('?' for _ in g.TAHMINI_KAYNAKLAR)})")
            deger += list(g.TAHMINI_KAYNAKLAR)
        elif gosterim == "Anahtar kelimeyle gruplananlar":
            kosul.append("grup_kaynak = ?"); deger.append(g.KAYNAK_KURAL)
        elif gosterim == "Elle atadıklarım":
            kosul.append("grup_kaynak = ?"); deger.append(g.KAYNAK_ELLE)
        if grup_suzgeci != "Tümü":
            kosul.append("grup = ?"); deger.append(grup_suzgeci)
        if kelime.strip():
            kosul.append("ANAHTAR(mal_adi) LIKE ?"); deger.append(f"%{g.anahtar(kelime.strip())}%")
        df = pd.read_sql_query(
            "SELECT mal_adi AS 'Mal / Hizmet', SUM(t) AS 'Tutar (TL)', SUM(n) AS 'Satır', "
            "grup_kaynak AS 'Nasıl gruplandı', grup AS 'Grup', alt_grup AS 'Alt Grup', MAX(t) AS enb FROM ("
            "  SELECT mal_adi, grup, alt_grup, grup_kaynak, SUM(COALESCE(tl_net_tutar, 0)) AS t, "
            "  COUNT(*) AS n"
            f"  FROM satirlar WHERE {' AND '.join(kosul)} GROUP BY mal_adi, grup, alt_grup, grup_kaynak"
            ") GROUP BY mal_adi ORDER BY 2 DESC LIMIT 500", con, params=deger,
        ).drop(columns="enb")
        df["Alt Grup"] = df["Alt Grup"].fillna("")
        if df.empty:
            st.success("Bu ölçüte uyan kalem yok.")
        else:
            st.caption(f"{len(df)} kalem gösteriliyor (tutara göre sıralı, en fazla 500). "
                       "“Grup” ve “Alt Grup” hücrelerine tıklayıp yenisini seçin, sonra kaydedin.")
            secenek_alt = sorted(set(alt_gruplar) | set(df["Alt Grup"]), key=g.sadelestir)
            duzenlenen = st.data_editor(
                tablo_girisi(df, ["Mal / Hizmet", "Tutar (TL)", "Satır", "Nasıl gruplandı"]),
                hide_index=True, width="stretch", key=f"kalem_duzenleyici_{sayac}",
                disabled=["Mal / Hizmet", "Tutar (TL)", "Satır", "Nasıl gruplandı"],
                column_config={
                    "Tutar (TL)": PARA,
                    "Grup": st.column_config.SelectboxColumn(options=tum + [OTOMATIK], required=True),
                    "Alt Grup": st.column_config.SelectboxColumn(options=secenek_alt),
                },
            )
            degisen = duzenlenen[(duzenlenen["Grup"] != df["Grup"]) | (duzenlenen["Alt Grup"] != df["Alt Grup"])]
            grup_koruma_notu(con, mal_adlari=list(degisen["Mal / Hizmet"]))
            if st.button(f"Değişiklikleri kaydet ({len(degisen)})", type="primary",
                         disabled=degisen.empty, key="kalem_kaydet"):
                for i_, r in zip(degisen.index, degisen.itertuples(index=False)):
                    vt.gunluk(con, "Kalemin grubu", r[0], vt._grup_yazi((df.at[i_, "Grup"], df.at[i_, "Alt Grup"])),
                              OTOMATIK if r[4] == OTOMATIK else vt._grup_yazi((r[4], r[5])), commit=False)
                    if r[4] == OTOMATIK:
                        con.execute("DELETE FROM kalem_gruplari WHERE mal_adi = ?", [r[0]])
                    else:
                        con.execute("INSERT OR REPLACE INTO kalem_gruplari (mal_adi, grup, alt_grup) "
                                    "VALUES (?, ?, ?)", [r[0], r[4], r[5] or ""])
                vt.yeniden_grupla(con, kullanici=True)
                st.session_state["grup_sonucu"] = grup_sonucu(con, len(degisen), "kalem", mal_adlari=list(degisen["Mal / Hizmet"]))
                st.session_state["grup_sayaci"] = sayac + 1
                st.rerun()

    with sekme_firma:
        st.caption("Bir firmaya grup atarsanız o firmanın bütün kalemleri bu gruba girer. "
                   "Tek nevide mal ya da hizmet satan firmalar için uygundur.")
        firmalar = a(surum, "firma_ozeti", ((), "TL", None), None).sort_values("tutar", ascending=False)
        elle = {v: (gr or "", alt or "") for v, gr, alt in con.execute(
            "SELECT vkn, elle_grup, elle_alt FROM saticilar")}
        df = pd.DataFrame({
            "vkn": firmalar["vkn"].values,
            "Firma": firmalar["unvan"].values,
            "Tutar (TL)": firmalar["tutar"].values,
            "Şu anki dağılım": firmalar["gruplar"].fillna("").astype(str).values,     # grubu olmayan firma NaN (float) gelmesin – salt okunur kipte çöküyordu (13.12.2026)
            "Firma grubu": [elle.get(v, ("", ""))[0] or FIRMA_GRUBU_YOK for v in firmalar["vkn"]],
            "Alt grup": [elle.get(v, ("", ""))[1] for v in firmalar["vkn"]],
        })
        secenekler = [FIRMA_GRUBU_YOK] + [x for x in tum if x != g.GRUPSUZ]
        duzenlenen = st.data_editor(
            tablo_girisi(df, ["Firma", "Tutar (TL)", "Şu anki dağılım"]),
            hide_index=True, width="stretch", key=f"firma_duzenleyici_{sayac}",
            disabled=["Firma", "Tutar (TL)", "Şu anki dağılım"],
            column_config={
                "vkn": None, "Tutar (TL)": TAM,
                "Şu anki dağılım": st.column_config.TextColumn(width="large"),
                "Firma grubu": st.column_config.SelectboxColumn(options=secenekler, required=True),
                "Alt grup": st.column_config.SelectboxColumn(options=alt_gruplar),
            },
        )
        degisen = duzenlenen[(duzenlenen["Firma grubu"] != df["Firma grubu"])
                             | (duzenlenen["Alt grup"] != df["Alt grup"])]
        grup_koruma_notu(con, vknler=list(degisen["vkn"]))
        if st.button(f"Değişiklikleri kaydet ({len(degisen)})", type="primary",
                     disabled=degisen.empty, key="firma_kaydet"):
            for i_, r in zip(degisen.index, degisen.itertuples(index=False)):
                yeni = None if r[4] == FIRMA_GRUBU_YOK else r[4]
                vt.gunluk(con, "Firmanın grubu", r[1], vt._grup_yazi((df.at[i_, "Firma grubu"], df.at[i_, "Alt grup"])), vt._grup_yazi((r[4], r[5])), commit=False)
                con.execute("UPDATE saticilar SET elle_grup = ?, elle_alt = ? WHERE vkn = ?",
                            [yeni, r[5] or "", r[0]])
            vt.yeniden_grupla(con, kullanici=True)
            st.session_state["grup_sonucu"] = grup_sonucu(con, len(degisen), "firma", vknler=list(degisen["vkn"]))
            st.session_state["grup_sayaci"] = sayac + 1
            st.rerun()

    with sekme_yeni:
        st.caption(f"{len(g.GRUPLAR)} hazır grup var; listede olmayan bir grup ekleyebilirsiniz.", help="Hazır gruplar: " + ", ".join(g.GRUPLAR) + ".")
        yeni = st.text_input("Yeni grubun adı", placeholder="Örnek: Burs ve Yardımlar",
                             key="giris_yeni_grup")
        if st.button("Grubu ekle", disabled=not yeni.strip()):
            con.execute("INSERT OR IGNORE INTO ek_gruplar (ad) VALUES (?)", [yeni.strip()])
            con.commit()
            st.rerun()


# ================================================================== faturalar
def sayfa_faturalar(con, surum, durum, f):
    st.title("Faturalar")
    saticilar = dict(con.execute("SELECT unvan, vkn FROM saticilar ORDER BY unvan"))
    yillar = [r[0] for r in con.execute(f"SELECT DISTINCT {dn.anahtar_sql(BAS_AY)} FROM faturalar ORDER BY 1 DESC")]
    f1, f2, f3 = st.columns([1, 2, 2])
    yil = donem_secimi(yillar, "fatura_donem", f1)
    satici = f2.selectbox("Firma", ["Tümü"] + list(saticilar))
    arama = f3.text_input("Fatura no ara")
    kapali_liste_notu(con, f, yil)

    kosul, deger = ["1=1"], []
    if f[0]:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in f[0])})"); deger += list(f[0])
    if yil:
        kosul.append("f.tarih >= ? AND f.tarih < ?"); deger += list(dn.aralik(yil, BAS_AY))
    if satici != "Tümü":
        kosul.append("f.satici_vkn = ?"); deger.append(saticilar[satici])
    if arama.strip():
        kosul.append("f.fatura_no LIKE ?"); deger.append(f"%{arama.strip()}%")
    with sunucuda_yazilabilir():             # sunucu bilgisayarda girişsiz de atanabilir (karar 01.12.2026)
        sube_sayfa.belirsiz_bolumu(con)      # şubesi belirsiz faturalar: toplu şube atama (28.11.2026)
    yeniden_kesilen_bolumu(con, f)
    iade_listesi_bolumu(con)
    df = pd.read_sql_query(
        "SELECT f.uuid, f.tarih AS 'Tarih', f.fatura_no AS 'Fatura No', sa.unvan AS 'Firma', "
        "COALESCE((SELECT durum FROM fatura_durum d WHERE d.uuid = f.uuid), 'Geçerli') AS 'Durum', "
        "f.birim AS 'Şube', f.birim_kaynak AS 'Şube dayanağı', f.senaryo AS 'Senaryo', f.tip AS 'Tip', "
        "f.para_birimi AS 'Para', f.kdv_haric AS 'KDV Hariç', f.kdv AS 'KDV', f.odenecek AS 'Ödenecek', "
        "f.tl_gider AS 'Gider (TL)', f.usd_kur AS 'TCMB USD', f.kur_tarihi AS 'Kur tarihi' "
        "FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(kosul)} ORDER BY f.tarih DESC, f.fatura_no "
        f"LIMIT {GOSTERIM_SINIRI + 1}", con, params=deger)
    fi = ikaz.fatura_ikazlari(hesapla(surum, "ikaz", "hepsi", (f[0], "TL", None)))
    ikazli = fi.merge(pd.read_sql_query(
        "SELECT f.uuid, f.tarih AS 'Tarih', f.fatura_no AS 'Fatura No', sa.unvan AS 'Firma', f.birim AS 'Şube', "
        "f.para_birimi AS 'Para', f.odenecek AS 'Ödenecek', f.tl_gider AS 'Gider (TL)' "
        "FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(kosul)}", con, params=deger), on="uuid")
    acik_sayisi = int((ikazli["acik"] & (ikazli["siddet"] >= ikaz.TURUNCU)).sum()) if not ikazli.empty else 0          # yüksek + orta
    t_tum, t_ikaz = st.tabs(["Tüm faturalar", f"İkazlı faturalar ({acik_sayisi} açık)"])
    with t_tum:
        if len(df) > GOSTERIM_SINIRI:
            df = df.iloc[:GOSTERIM_SINIRI]
            st.caption(f"İlk {GOSTERIM_SINIRI} fatura gösteriliyor. Daraltmak için filtreleri kullanın.")
        st.caption("Ayrıntı ve işlemler için bir faturanın satırına tıklayın.",
                   help="Satıra tıklayınca kalemlerini görür, şubesini değiştirir ya da reddedildi / iptal diye işaretlersiniz. " + SAG_TIK_IPUCU)
        # 22.11.2026: teknik sütunlar (şube dayanağı, senaryo, tip, kur) bilgisayarda da varsayılan olarak gizli (Orta);
        # 12.12.2026: telefonda Dar (tarih, fatura no, tutar), Geniş bütün sütunlar
        sira = ao.sutun_kipi("fatura_sutun_kipi", [c for c in df.columns if c != "uuid"], ["Firma", "Ödenecek", "Tarih", "Durum", "Fatura No"],
                              ["Gider (TL)", "KDV", "Para", "Şube"], bilgisayarda="Orta")
        secim = st.dataframe(
            df, hide_index=True, width="stretch", on_select="rerun", column_order=sira,
            selection_mode="single-row", key=f"fatura_tablosu|{yil}|{satici}|{arama}|{f[0]}",
            column_config=ao.sabitle({"uuid": None, "KDV Hariç": PARA, "KDV": PARA, "Ödenecek": PARA,
                                      "Gider (TL)": PARA, "TCMB USD": st.column_config.NumberColumn(format="%.4f")}, "Firma"),
        )
        secili = secim.selection.rows
        if secili and secili[0] < len(df):
            fatura_ayrintisi(con, df.iloc[secili[0]]["uuid"])
    with t_ikaz:
        st.caption("Tek tek faturalara bağlanan ikazlar.",
                   help="Mükerrer olabilecek fatura, birim fiyat sapması, parçalı alım, yeni firmadan büyük alım ve kendi kurallarınız. Döneme ya da firmaya ait "
                        "ikazlar (yıl sonu, tek firmaya bağımlılık, ani artış, kapasite) İkazlar sayfasındadır. İkazı “incelendi” diye işaretlemek de İkazlar "
                        "sayfasından yapılır. " + SAG_TIK_IPUCU)
        yalniz_acik = st.toggle("Yalnız açık (incelenmemiş) ikazı olanlar", value=True, key="ikazli_acik")
        g_ik = ikazli[ikazli["acik"]] if yalniz_acik else ikazli
        if g_ik.empty:
            st.success("Bu seçimde ikazlı fatura yok.")
        else:
            g_ik = g_ik.sort_values(["siddet", "Gider (TL)"], ascending=False).reset_index(drop=True)
            g_ik = g_ik.assign(**{"Şiddet": g_ik["siddet"].map(ikaz.SIDDET_ADI), "İkazlar": g_ik["basliklar"]})
            sec_ik = st.dataframe(
                g_ik, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                key=f"ikazli_tablo|{yil}|{satici}|{arama}|{f[0]}|{yalniz_acik}",
                column_order=["Şiddet", "Tarih", "Fatura No", "Firma", "İkazlar", "Şube", "Ödenecek", "Para",
                              "Gider (TL)"],
                column_config={"Ödenecek": PARA, "Gider (TL)": PARA,
                               "İkazlar": st.column_config.TextColumn(width="medium")})
            s_ik = sec_ik.selection.rows
            if s_ik and s_ik[0] < len(g_ik):
                u = g_ik.iloc[s_ik[0]]["uuid"]
                tablo = hesapla(surum, "ikaz", "hepsi", (f[0], "TL", None))
                for r in tablo[tablo["faturalar"].fillna("").str.split(",").map(lambda x: u in x)].itertuples():
                    {ikaz.KIRMIZI: st.error, ikaz.TURUNCU: st.warning, ikaz.SARI: st.info}[r.siddet](
                        f"**{ikaz.TURLER[r.tur]} · {r.durum}** — {r.aciklama}\n\nOlası açıklamalar: {r.olasi}.")
                fatura_ayrintisi(con, u, ek="_ik")


def _iade_bilgisi(con, uuid, tip):
    """İade faturasında ilgili olabilecek alış, alış faturasında ona yapılan iade – yalnız bilgi (tutarlar değişmez)."""
    try:
        e = vt.iade_eslesmeleri(con, uuid)
    except Exception:
        return
    if e.empty:
        return
    if __import__("fatura_parser").iade_mi(tip):
        bulunan = e[e["alis_uuid"].notna()]
        if bulunan.empty:
            st.caption(f"↩️ İade faturası: {e.iloc[0]['dayanak']}.")
        else:
            st.caption("↩️ İade faturası – ilgili olabilecek alış faturası (yalnız bilgi; tutarlar değişmez, alış iptal sayılmaz): "
                       + "; ".join(f"**{r.alis_no}** ({arayuz.tr_tarih(r.alis_tarih)}, {tl(r.alis_tutar or 0, 2)} TL) – {r.dayanak}"
                                   for r in bulunan.itertuples()))
    else:
        bu = e[e["alis_uuid"] == uuid]
        if not bu.empty:
            st.caption("↩️ Bu faturaya ilişkin olabilecek iade (yalnız bilgi): "
                       + "; ".join(f"**{r.iade_no}** ({arayuz.tr_tarih(r.iade_tarih)}, {tl(r.iade_tutar or 0, 2)} TL) – {r.dayanak}"
                                   for r in bu.itertuples()))


def iade_listesi_bolumu(con):
    """Faturalar sayfasında: iade faturaları ve ilgili olabilecek alış faturaları (yalnız bilgi)."""
    try:
        e = vt.iade_eslesmeleri(con)
    except Exception:
        return
    if e.empty:
        return
    with st.expander(f"↩️ İade faturaları ve ilgili olabilecek alış faturaları ({e['iade_uuid'].nunique()} iade)"):
        st.caption("Yalnız bilgi içindir; hiçbir tutar değişmez.",
                   help="İade faturası eksi tutarıyla o firmanın giderini zaten azaltır; alış faturası iptal sayılmaz. Dayanak: faturadaki referans numarası ya da "
                        "aynı firmanın benzer kalemli önceki faturası.")
        g_ = e.assign(iade_tarih=e["iade_tarih"].map(arayuz.tr_tarih), alis_tarih=e["alis_tarih"].map(lambda t: arayuz.tr_tarih(t) if t else "–")) \
              .rename(columns={"iade_no": "İade fatura no", "iade_tarih": "İade tarihi", "firma": "Firma", "iade_tutar": "İade (TL)",
                               "alis_no": "Alış fatura no", "alis_tarih": "Alış tarihi", "alis_tutar": "Alış (TL)", "dayanak": "Dayanak"})
        st.dataframe(g_.drop(columns=["iade_uuid", "alis_uuid"]), hide_index=True, width="stretch",
                     column_config={"İade (TL)": PARA, "Alış (TL)": PARA})


def fatura_ayrintisi(con, uuid, tam=False, ek="", dugme=True):
    """Bir faturanın kalemleri, şubesi ve durumu. tam=True: ayrıntı sayfası için üst bilgileri de gösterir."""
    b = con.execute(
        "SELECT f.tarih, f.fatura_no, sa.unvan, f.satici_vkn, f.birim, f.birim_kaynak, f.senaryo, f.tip, "
        "f.para_birimi, f.kdv_haric, f.kdv, f.odenecek, f.tl_gider, f.usd_kur, f.kur_tarihi "
        "FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.uuid = ?", [uuid]).fetchone()
    if b is None:
        st.warning("Fatura bulunamadı.")
        return
    tarih, no, firma, vkn, sube, sube_kaynak, senaryo, tip, para, kdv_haric, kdv, odenecek, gider, kur, kur_tarihi = b
    satir = {"uuid": uuid, "Fatura No": no, "Firma": firma, "Şube": sube}
    st.subheader(f"{satir['Fatura No']} – {satir['Firma']}")
    if tam:
        st.markdown(f"**Tarih:** {arayuz.tr_tarih(tarih)} &nbsp;·&nbsp; **Şube:** {html.escape(sube or '–')} &nbsp;·&nbsp; "
                    f"**Ödenecek:** {tl(odenecek or 0, 2)} {para} &nbsp;·&nbsp; **Gider:** {tl(gider or 0, 2)} TL")
        st.caption(" · ".join(x for x in [
            f"Vergi no: {vkn}", f"Senaryo: {senaryo}" if senaryo else "", f"Tip: {tip}" if tip else "",
            f"KDV hariç: {tl(kdv_haric or 0, 2)} {para}", f"KDV: {tl(kdv or 0, 2)} {para}",
            f"Şube dayanağı: {sube_kaynak}" if sube_kaynak else "",
            f"TCMB USD kuru: {tl(kur, 4)} ({kur_tarihi})" if kur else "", f"ETTN: {uuid}"] if x))
        ek_b = con.execute("SELECT vade, tevkifat, tevkifat_oran, istisna_kod, oiv FROM faturalar WHERE uuid = ?", [uuid]).fetchone()
        ek_m = [f"Vade: {ek_b[0]}" if ek_b[0] else "",
                f"KDV tevkifatı: {tl(ek_b[1], 2)} TL" + (f" (%{ek_b[2]:g})" if ek_b[2] else "") if ek_b[1] else "",
                f"İstisna kodu: {ek_b[3]}" if ek_b[3] else "", f"ÖİV: {tl(ek_b[4], 2)} TL (KKEG)" if ek_b[4] else ""]
        if any(ek_m):
            st.caption(" · ".join(x for x in ek_m if x))
    _iade_bilgisi(con, uuid, tip)
    if dugme and st.toggle("Faturayı göster (e-Fatura görünümü)", key=f"gorunum_{uuid}{ek}"):
        fatura_goruntusu(con, uuid, ek)
    kalemler = pd.read_sql_query(
        "SELECT sira AS 'Sıra', mal_adi AS 'Mal / Hizmet', grup AS 'Grup', alt_grup AS 'Alt Grup', "
        "grup_kaynak AS 'Nasıl gruplandı', miktar AS 'Miktar', birim_adi AS 'Birim', "
        "birim_fiyat AS 'Birim Fiyat', satir_tutari AS 'Satır Tutarı', kdv_orani AS 'KDV %', "
        "tl_net_tutar AS 'Gider (TL)', usd_net_tutar AS 'Gider (USD)' "
        "FROM satirlar WHERE fatura_uuid = ? ORDER BY sira", con, params=[satir["uuid"]])
    st.dataframe(kalemler, hide_index=True, width="stretch",
                 column_config={"Birim Fiyat": PARA, "Satır Tutarı": PARA, "Gider (TL)": PARA,
                                "Gider (USD)": PARA, "KDV %": st.column_config.NumberColumn(format="%.0f")})
    st.caption("“Gider”, faturanın vergiler dahil tutarından KDV düşülerek bulunan tutarın bu "
               "satıra düşen payıdır.")
    # “Şubesi belirsiz (…)” bir şube değildir; seçeneklerde yalnız faturanın bugünkü hâli olarak görünür
    tum_birimler = [b for b in vt.birimler(con) if b == satir["Şube"] or not str(b).startswith(sube_sayfa.sb.BELIRSIZ_ONEK)]
    _alici = (con.execute("SELECT alici_vkn FROM faturalar WHERE uuid = ?", [uuid]).fetchone() or [""])[0]
    tum_birimler += [a for a in sube_sayfa.sb.sube_adlari(con, _alici) if a not in tum_birimler]     # henüz faturası olmayan şube
    s1, s2 = st.columns([2, 1])
    yeni = s1.selectbox("Bu faturanın şubesi", tum_birimler,
                        index=tum_birimler.index(satir["Şube"]) if satir["Şube"] in tum_birimler else 0,
                        key=f"sube_{satir['uuid']}{ek}")
    if vt.butce_ayi_kapali(con, [uuid], gec=True):
        s1.caption("Bu fatura, ayı kapandıktan sonra yüklendi: gideri bütçede ilk açık ayda “kapalı aya ait düzeltme” olarak sayılır.")
    if s2.button("Şubeyi kaydet", disabled=yeni == satir["Şube"], key=f"sube_kaydet_{satir['uuid']}{ek}"):
        try:
            vt.birim_degistir(con, satir["uuid"], yeni)
        except vt.KapaliAy as e:
            st.error(str(e))
        else:
            st.rerun()
    # ---- reddedildi / iptal işareti
    mevcut = vt.fatura_durumlari(con).get(satir["uuid"], (None, None))
    secenekler = ["Geçerli"] + vt.DURUMLAR
    d1, d2, d3 = st.columns([1, 2, 1])
    giris_aciklamasi()
    yeni_durum = d1.selectbox("Fatura durumu", secenekler,
                              index=secenekler.index(mevcut[0]) if mevcut[0] in secenekler else 0,
                              key=f"giris_durum_{satir['uuid']}{ek}",
                              help="Reddedilen ya da iptal edilen fatura bütün analizlerden çıkarılır. "
                                   "XML'de bu bilgi bulunmadığı için elle işaretlenir; faturalar "
                                   "yeniden yüklense de işaret korunur.")
    not_ = d2.text_input("Açıklama (isteğe bağlı)", value=mevcut[1] or "",
                         placeholder="Örnek: Reddedildi, yerine ABC2026000000125 kesildi",
                         key=f"giris_durum_not_{satir['uuid']}{ek}")
    degisti = (yeni_durum if yeni_durum != "Geçerli" else None) != mevcut[0] or (not_ or None) != mevcut[1]
    if d3.button("Durumu kaydet", disabled=not degisti, key=f"durum_kaydet_{satir['uuid']}{ek}"):
        try:
            vt.fatura_durumu_yaz(con, satir["uuid"], None if yeni_durum == "Geçerli" else yeni_durum, not_)
        except (vt.StokGirisiVar, vt.KapaliAy) as e:          # satırları stoğa alınmış fatura: önce stok girişi geri alınır
            st.error(str(e))
        else:
            st.rerun()
    # ---- bütçe / analiz dışı (karar 12.12.2026): fatura geçerli kalır, muhasebe kaydı ve fişler değişmez
    nh, nt, h_aciklama = vt.fatura_haric_durumu(con, satir["uuid"])
    if mevcut[0] is None and nt:           # reddedildi / iptal / hatalı fatura zaten bütün analizlerin dışında
        kapali_ay = vt.koruma_nedeni(con, satir["uuid"]) == vt.KORUMA_KAPALI
        if kapali_ay:
            st.caption(vt.fatura_haric_kapali_iletisi(con, satir["uuid"]))
        a1, a2 = st.columns([3, 1], vertical_alignment="bottom")
        isaret = vt.fatura_haric_isareti(con, satir["uuid"])
        tek_tek = con.execute("SELECT COUNT(*) FROM satir_haric WHERE fatura_uuid = ? AND zaman NOT LIKE ?",
                              [satir["uuid"], "%" + vt.FATURA_HARIC_EKI]).fetchone()[0]
        if not isaret and nh == nt:        # bütün satırlar tek tek (Bütçe – Gerçekleşen'de) dışarıda bırakılmış
            a1.info("Bu faturanın bütün satırları tek tek analiz dışı bırakılmış. Geri almak için Bütçe tablosu › "
                    "Beklenen gider › “Analiz dışı bırakılan satırlar”.")
        elif isaret:
            a1.info("Bu fatura **bütçe / analiz dışında**" + (f": {h_aciklama.rstrip('.')}." if h_aciklama else ".")
                    + " Muhasebe kaydı etkilenmez."
                    + (f" Önceden tek tek dışarıda bırakılmış {tek_tek} satır geri almada da dışarıda kalır." if tek_tek else ""))
            if a2.button("Analize geri al", key=f"fatura_haric_geri_{satir['uuid']}{ek}", width="stretch", disabled=kapali_ay):
                try:
                    vt.fatura_haric_yaz(con, satir["uuid"], False)
                except vt.KapaliAy as e:
                    st.error(str(e))
                else:
                    st.rerun()
        else:
            neden = a1.text_input("Bütçe / analiz dışı bırak – açıklama", placeholder="Örnek: Başka kuruma ait, yanlışlıkla bize faturalandı",
                                  key=f"giris_fatura_haric_{satir['uuid']}{ek}",
                                  help="Fatura geçerli kalır (durumu, muhasebe kaydı ve fişleri değişmez); yalnız bütçe, harcama, firma, ikaz ve "
                                       "sabit kıymet hesaplarında sayılmaz. Faturalar yeniden yüklense de korunur. Geri almak için bu ekranda "
                                       "“Analize geri al” ya da Bütçe tablosu › Beklenen gider › “Analiz dışı bırakılan satırlar”."
                                       + (f" Şu an {nh} / {nt} satırı analiz dışı." if nh else ""))
            if a2.button("Analiz dışı bırak", key=f"fatura_haric_{satir['uuid']}{ek}", disabled=not neden.strip() or kapali_ay, width="stretch"):
                try:
                    vt.fatura_haric_yaz(con, satir["uuid"], True, neden.strip())
                except vt.KapaliAy as e:
                    st.error(str(e))
                else:
                    st.rerun()
    if mhs:                     # muhasebe bölümü (muhasebe_sayfa.py; açık kopyada yok)
        mhs.fatura_kayit_bolumu(con, uuid, tarih, ek)

def fatura_goruntusu(con, uuid, ek="", sade_otomatik=False, yalin=False):
    """Faturanın kendi görünüm şablonuyla görüntüsü; olmuyorsa uyarı + sade görünüm (sade_otomatik: sormadan)."""
    try:
        sayfa = fatura_gorunum.gorunum(con, uuid)
    except fatura_gorunum.GorunumYok as e:
        if sade_otomatik:
            st.info(f"{e} Programın sade görünümü gösteriliyor.")
        else:
            st.warning(str(e))
            if not st.checkbox("Programın sade görünümünü göster", key=f"sade_{uuid}{ek}"):
                return
        sayfa = fatura_gorunum._temizle(fatura_gorunum.sade_gorunum(con, uuid))
    except OSError as e:
        st.warning(f"XML dosyası açılamadı: {e}")
        return
    st.iframe(fatura_gorunum.yazdirma_dugmesi_ekle(sayfa, sigdir=yalin), height=1250 if yalin else 1000)
    if yalin:
        return
    st.download_button("Görüntüyü indir (HTML)", sayfa.encode("utf-8"), file_name=f"fatura_{uuid[:12]}.html",
                       mime="text/html", key=f"gorunum_indir_{uuid}{ek}",
                       help="İndirilen dosya tarayıcıda açılır; oradan da yazdırılabilir ya da PDF olarak kaydedilebilir.")


def sayfa_fatura_ayrinti(con, surum, durum, f):
    """Tablolarda bir fatura satırına sağ tıklanınca ayrı pencerede açılan sayfa (adres: ?no=…&tarih=…[&gorunum=1]).
    gorunum=1: önce faturanın görüntüsü, bilgiler ve işlemler altta açılır bölümde.
    Birden çok fatura virgülle verilebilir (yeniden kesilen çiftleri alt alta görmek için)."""
    gorunum = st.query_params.get("gorunum") == "1"
    nolar = [x.strip() for x in st.query_params.get("no", "").split(",")]
    tarihler = [x.strip() for x in st.query_params.get("tarih", "").split(",")]
    tarihler = [f"{t[6:10]}-{t[3:5]}-{t[0:2]}" if len(t) == 10 and t[2] == "." and t[5] == "." else t[:10] for t in tarihler]
    if gorunum:     # sağ tıkla açılan pencere: yalnız fatura
        st.markdown("""<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stHeader"],
[data-testid="stToolbar"], .fo-sahiplik { display: none !important; }
[data-testid="stMain"] .block-container, [data-testid="stMainBlockContainer"] {
    padding: 0 .6rem .6rem .6rem !important; margin-top: 0 !important; max-width: 100% !important; }
[data-testid="stMain"] .stElementContainer:has(> .stMarkdown style),
[data-testid="stMain"] [data-testid="stElementContainer"]:has(style) { display: none !important; }
[data-testid="stAppViewContainer"] > section { padding-top: 0 !important; }
[data-testid="stMain"], [data-testid="stApp"] { background: #ffffff !important; background-image: none !important; }
</style>""", unsafe_allow_html=True)
    else:
        st.title("Fatura ayrıntısı")
        aranan = st.text_input("Fatura no", value=",".join(n for n in nolar if n),
                               help="Birden çok faturayı virgülle ayırarak yazabilirsiniz.")
        if aranan.strip() != ",".join(n for n in nolar if n):
            nolar, tarihler = [x.strip() for x in aranan.split(",")], []
    istek = [(n, tarihler[i] if i < len(tarihler) else "") for i, n in enumerate(nolar) if n]
    if not istek:
        st.info("Faturalar, Kalemler, Firma ya da Sabit kıymet tablolarında bir fatura satırına sağ tıklayın; "
                "faturanın ayrıntısı ayrı pencerede açılır. Ya da fatura numarasını yukarıya yazın.")
        return
    for i, (no, tarih) in enumerate(istek):
        sorgu = "SELECT uuid FROM faturalar WHERE fatura_no = ? AND (? = '' OR tarih = ?) ORDER BY tarih DESC"
        uuidler = [r[0] for r in con.execute(sorgu, [no, tarih, tarih])] or \
                  [r[0] for r in con.execute(sorgu, [no, "", ""])]     # tarih biçimi farklıysa yalnız numarayla
        if i:
            st.divider()
        if not uuidler:
            st.warning(f"{no} numaralı fatura bulunamadı.")
        for j, u in enumerate(uuidler):
            if j:
                st.divider()
            if gorunum:
                fatura_goruntusu(con, u, ek="_g", sade_otomatik=True, yalin=True)
            else:
                fatura_ayrintisi(con, u, tam=True)


def durum_listesi_bolumu(con):
    """E-fatura sisteminden indirilen durum listesiyle reddedilen / iptal faturaları toplu işaretleme."""
    st.markdown("**E-fatura sisteminden durum listesi yükle**")
    st.caption("Gelen fatura listesini, yanıt durumu (Kabul / Red) sütunuyla birlikte Excel (.xlsx) ya da CSV olarak buraya bırakın.",
               help="Listeyi entegratörünüzden ya da GİB portalından indirin. Program reddedilen ve iptal edilen faturaları ETTN ya da fatura numarasıyla "
                    "bulur; onayınızdan sonra işaretler. Kabul edilenlere dokunmaz.")
    dosya = st.file_uploader("Durum listesi", type=["xlsx", "csv", "txt", "xls"], key="giris_durum_listesi",
                             label_visibility="collapsed")
    if not dosya:
        return
    try:
        df = durum_listesi.oku(dosya.getvalue(), dosya.name)
    except Exception as e:
        st.error("Dosya okunamadı. Dosyanın Excel (.xlsx) ya da CSV olduğundan ve ilk satırda sütun başlıkları bulunduğundan emin olun.")
        st.caption(f"Teknik ayrıntı: {type(e).__name__}")
        return
    bulunan = durum_listesi.sutunlari_bul(df)
    sutunlar = ["(yok)"] + list(df.columns)
    c1, c2, c3 = st.columns(3)
    sec = lambda etiket, anahtar, kol: kol.selectbox(
        etiket, sutunlar, index=sutunlar.index(bulunan[anahtar]) if bulunan[anahtar] in sutunlar else 0,
        key=f"giris_dl_{anahtar}")
    secim = {"uuid": sec("ETTN (UUID) sütunu", "uuid", c1), "no": sec("Fatura no sütunu", "no", c2),
             "durum": sec("Durum / yanıt sütunu", "durum", c3)}
    secim = {k: (None if v == "(yok)" else v) for k, v in secim.items()}
    st.caption(f"Dosyada {len(df)} satır var. Sütunlar içeriğe bakılarak bulundu; yanlışsa değiştirin.")
    try:
        es, red_sayisi, eslesmeyen = durum_listesi.eslestir(con, df, secim)
    except ValueError as e:
        st.warning(str(e))
        return
    yeni = es[es["mevcut"] != es["yeni"]]
    st.markdown(f"Listede reddedilen / iptal görünen **{red_sayisi}** satır var: **{len(es)}** tanesi programdaki "
                f"faturalarla eşleşti ({len(yeni)} tanesi yeni işaretlenecek), **{len(eslesmeyen)}** tanesi "
                "eşleşmedi (o fatura programa yüklenmemiş olabilir).")
    if not es.empty:
        st.dataframe(es.rename(columns={"fatura_no": "Fatura No", "tarih": "Tarih", "firma": "Firma", "birim": "Şube",
                                        "tutar": "Gider (TL)", "yeni": "İşaretlenecek", "mevcut": "Şu anki işaret",
                                        "listedeki": "Listedeki durum"}),
                     hide_index=True, width="stretch", column_config={"uuid": None, "Gider (TL)": PARA})
    if not eslesmeyen.empty:
        with st.expander(f"Eşleşmeyen {len(eslesmeyen)} satır"):
            st.dataframe(eslesmeyen.drop(columns=["_durum"], errors="ignore"), hide_index=True, width="stretch")
    if st.button(f"{len(yeni)} faturayı işaretle", disabled=yeni.empty, key="dl_uygula"):
        n = durum_listesi.uygula(con, es, dosya.name)
        st.session_state["dl_sonuc"] = f"{n} fatura reddedildi / iptal diye işaretlendi ve analizlerden çıkarıldı."
        if durum_listesi.SON_ATLANAN:
            st.session_state["dl_atlanan"] = ("Satırları stoğa alınmış olduğu için işaretlenmeyen fatura: " + ", ".join(durum_listesi.SON_ATLANAN)
                                              + ". " + kv.STOK_GERI_AL_IPUCU + " Sonra listeyi yeniden yükleyin.")
        if durum_listesi.SON_KAPALI:
            st.session_state["dl_kapali"] = durum_listesi.kapali_iletisi()
        st.rerun()
    if "dl_sonuc" in st.session_state:
        st.success(st.session_state.pop("dl_sonuc"))
    if "dl_atlanan" in st.session_state:
        st.warning(st.session_state.pop("dl_atlanan"))
    if "dl_kapali" in st.session_state:
        st.warning(st.session_state.pop("dl_kapali"))


def yeniden_kesilen_bolumu(con, f):
    """Reddedilip yeniden kesilmiş olabilecek faturalar ve işaretli faturalar."""
    isaretli = con.execute("SELECT COUNT(*), COALESCE(SUM(f.tl_gider), 0) FROM fatura_durum d "
                           "JOIN faturalar f ON f.uuid = d.uuid").fetchone()
    adaylar = ikaz.yeniden_kesilenler(con, f[0])
    baslik = (f"🔁 Reddedilen / iptal faturalar · yeniden kesilmiş olabilecek {len(adaylar)} çift"
              + (f" · işaretli: {isaretli[0]} fatura" if isaretli[0] else ""))
    with st.expander(baslik, expanded=False):
        st.caption(
            "Aynı firmanın aynı şubeye, kalemleri ve tutarı birebir aynı iki faturayı en çok 20 gün arayla kestiği durumlar. Yalnız öneridir.",
            help="e-Fatura XML dosyasında kabul ya da red bilgisi bulunmaz; bu bilgi e-fatura sisteminizde (entegratör ya da GİB portalı) tutulur. Bu yüzden "
                 "reddedilen ya da iptal edilen faturanın yerine yenisi kesildiğinde ikisi birden gider sayılır. Düzenli tekrarlanan alımlar listeye "
                 "girmez. E-fatura sisteminizden kontrol edip reddedilen faturayı işaretleyin; işaretli fatura bütün analizlerden çıkar.")
        if isaretli[0]:
            st.info(f"Reddedildi / iptal diye işaretli {isaretli[0]} fatura analiz dışında "
                    f"(toplam {tl(isaretli[1])} TL). İşareti kaldırmak için faturayı aşağıdaki listeden açın.")
        durum_listesi_bolumu(con)
        if adaylar.empty:
            st.caption("Bu seçimde aday çift yok.")
            return
        goster = adaylar.rename(columns={
            "firma": "Firma", "birim": "Şube", "tutar": "Gider (TL)", "kalem_sayisi": "Kalem",
            "gun_farki": "Gün farkı", "once_no": "Önceki fatura", "once_tarih": "Önceki tarih",
            "once_senaryo": "Senaryo", "sonra_no": "Sonraki fatura", "sonra_tarih": "Sonraki tarih"})
        secim = st.dataframe(
            goster, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
            key=f"yeniden_tablo|{f[0]}",
            column_config={"once_uuid": None, "sonra_uuid": None, "Gider (TL)": PARA},
            column_order=["Firma", "Şube", "Gider (TL)", "Kalem", "Önceki fatura", "Önceki tarih",
                          "Sonraki fatura", "Sonraki tarih", "Gün farkı", "Senaryo"])
        sec = secim.selection.rows
        if sec and sec[0] < len(adaylar):
            r = adaylar.iloc[sec[0]]
            st.markdown(f"**{r['firma']}** · {tl(r['tutar'])} TL · {r['once_no']} ({r['once_tarih']}) ve "
                        f"{r['sonra_no']} ({r['sonra_tarih']})")
            b1, b2, b3 = st.columns(3)
            if b1.button(f"{r['once_no']} reddedildi", key=f"red_once_{r['once_uuid']}"):
                try:
                    vt.fatura_durumu_yaz(con, r["once_uuid"], vt.DURUM_REDDEDILDI, f"Yerine {r['sonra_no']} kesildi")
                except (vt.StokGirisiVar, vt.KapaliAy) as e:
                    st.error(str(e))
                else:
                    st.rerun()
            if b2.button(f"{r['sonra_no']} reddedildi", key=f"red_sonra_{r['sonra_uuid']}"):
                try:
                    vt.fatura_durumu_yaz(con, r["sonra_uuid"], vt.DURUM_REDDEDILDI, f"Yerine {r['once_no']} geçerli")
                except (vt.StokGirisiVar, vt.KapaliAy) as e:
                    st.error(str(e))
                else:
                    st.rerun()
            if b3.button("İkisi de geçerli (listeden çıkar)", key=f"gecerli_{r['once_uuid']}"):
                ikaz.durum_yaz(con, ikaz.yeniden_anahtar(r["once_uuid"], r["sonra_uuid"]), "Normal",
                               "İki ayrı alım; ikisi de geçerli")
                vt.veri_degisti(con)
                st.rerun()


YARDIM_METNI = """
**Tıklamalar**
- Tabloda satırın solundaki kutuya **tek tık**: ayrıntı aynı sayfada açılır.
- Fatura satırına **sağ tık**: faturanın görüntüsü ayrı pencerede açılır.
- Grafikte ada ya da sütuna **çift tık** (ya da sağ tık): karne / ayrıntı açılır, ekran oraya kayar.

**Renkler**
- **Sarı alan**: sizin girdiğiniz bilgi. **Mavi değer**: faturadan ya da beyannameden gelen; üzerine yazabilirsiniz.

**Terimler**
- **Gider**: faturanın vergiler dahil tutarı − KDV.
- **KDV tevkifatı**: KDV'nin bir kısmını satıcı yerine alıcının beyan edip ödemesi (2 no'lu KDV beyannamesi).
- **KKEG**: kanunen kabul edilmeyen gider; maliyettir ama vergi matrahından indirilemez (ör. ÖİV).
- **ÖİV**: Özel İletişim Vergisi (telefon, internet faturalarında).
- **Kıst amortisman**: binek otomobilde ilk yıl, alındığı aydan dönem sonuna kalan ay kadar amortisman.
- **VUK 313 sınırı**: bu tutarın altındaki demirbaş doğrudan gider yazılabilir.
- **Hesap dönemi**: 1 Eylül – 31 Ağustos (Ayarlar'dan değişir). “2026–27” = Eylül 2026 – Ağustos 2027.
- **Bugünkü TL**: geçmiş tutarın USD karşılığının bugünkü kurla TL'ye çevrilmiş hâli.

**Sorumluluk ve haklar**
- Programın ürettiği gruplama, hesap kodu, sabit kıymet ve ikaz sonuçları **öneridir**; nihai karar mali
  müşavirindir. Yazdırılan fatura görüntüsü resmî belge değildir; asıl belge imzalı XML dosyasıdır, ayrıca saklanmalıdır.
- Tüm hakları Dijital Eğitim'e aittir. Programla birlikte dağıtılan açık kaynak bileşenler kendi lisanslarına
  tabidir (program klasöründeki LISANSLAR.txt).
"""


def yardim_metni():
    """“Nasıl kullanılır” metni: Okulist Analiz (düzey 0) ücretli işleri anmaz (15.12.2026); kayıt ve muhasebe bölümlerinin
    satırları kendi dosyalarından eklenir (tam programda metin önceki gibi)."""
    m = YARDIM_METNI
    if mhs and modul.etkin_durum()["duzey"] >= 3:          # Muhasebe (düzey 3) yoksa kayıt ayı / fiş dökümü anılmaz
        m = m.replace("- **Hesap dönemi**", mhs.YARDIM_KAYIT_AYI + "- **Hesap dönemi**", 1).replace("hesap kodu, sabit kıymet", "hesap kodu, fiş dökümü, sabit kıymet", 1)
    if KAYIT_ACIK and ykt:
        m = m.replace("- Tüm hakları Dijital Eğitim'e aittir. Programla", ykt.yardim_sorumluluk() + "- Tüm hakları Dijital Eğitim'e aittir. Programla", 1)
    return m


def sayfa_arama(con, surum, durum, f):
    """Kenar menüdeki arama kutusunun sonuçları: (modül açıkken) öğrenci, veli, sözleşme ve makbuz; rolün gördüğü gider belgesi, cari kart,
    çek / senet, kasa-banka hareketi ve ürün; firmalar, faturalar, kalemler. (21.12.2026): hepsi tek sekme
    dizisinde, sekme başlığında sonuç sayısı; sonucu olan İLK sekme kendiliğinden açık gelir; hiç sonuç yoksa tek satır “Sonuç bulunamadı”."""
    q = (st.session_state.get("arama_sorgu") or "").strip()
    st.title("Arama")
    if not q:
        st.info(("Üstteki" if OKUL_YILI else "Soldaki") + " arama kutusuna öğrenci ya da veli adı, sözleşme no, fatura numarası, firma, mal / hizmet, tutar ya da sayfa adı yazın.")
        return
    sekmeler = list(kys.kayit_arama_sekmeleri(q)) if KAYIT_ACIK else []
    fatura_aranir = (not KAYIT_ACIK or ANALIZ_YETKISI) and durum["fatura"]
    if fatura_aranir:
        sekmeler += arama_fatura_sekmeleri(con, q, f)
    st.caption(f"“{q}” için sonuçlar. Türkçe harf ve büyük / küçük harf fark etmez."
               + (" " + SAG_TIK_IPUCU if fatura_aranir else "")
               + (" Fatura yüklenmediği için fatura araması yapılmadı." if (not KAYIT_ACIK or ANALIZ_YETKISI) and not durum["fatura"] else ""))
    sayfalar = [(SAYFA[a], ad, simge) for _, og in MENU for a, ad, simge, *_ in og if g.anahtar(q) in g.anahtar(ad)] if len(q) >= 2 else []
    if sayfalar:          # aranan söz bir sayfa adıysa bağlantısı en üstte
        with st.container(border=True):
            st.markdown("**Sayfalar**")
            for s_, ad, simge in sayfalar[:8]:
                st.page_link(s_, label=ad, icon=simge)
    if not sekmeler or not any(n for _, n, _ in sekmeler):
        st.info("Başka sonuç yok." if sayfalar else "Sonuç bulunamadı.")
        return
    adlar = [f"{ad} ({n})" for ad, n, _ in sekmeler]
    ilk = next(a for a, (_, n, _) in zip(adlar, sekmeler) if n)
    for kutu, (_, _, ciz) in zip(st.tabs(adlar, default=ilk, key=f"arama_sekme|{q}|{'|'.join(adlar)}"), sekmeler):
        with kutu:
            ciz()


def arama_fatura_sekmeleri(con, q, f):
    """Genel aramada fatura tarafı: [(sekme adı, sonuç sayısı, çizen işlev)] – Faturalar, Firmalar, Kalemler."""
    desen = f"%{g.anahtar(q)}%"
    kb, db = ("", [])
    if f[0]:
        kb, db = f" AND f.birim IN ({', '.join('?' for _ in f[0])})", list(f[0])
    firmalar = pd.read_sql_query(
        "SELECT sa.unvan AS 'Firma', sa.vkn AS 'VKN / TCKN', COUNT(f.uuid) AS 'Fatura', SUM(f.tl_gider) AS 'Gider (TL)', "
        "MAX(f.tarih) AS 'Son fatura' FROM saticilar sa LEFT JOIN faturalar f ON f.satici_vkn = sa.vkn" + kb +
        " WHERE ANAHTAR(sa.unvan) LIKE ? OR sa.vkn LIKE ? GROUP BY sa.vkn ORDER BY 4 DESC LIMIT 100", con, params=db + [desen, f"%{q}%"])
    faturalar = pd.read_sql_query(
        "SELECT f.tarih AS 'Tarih', f.fatura_no AS 'Fatura No', sa.unvan AS 'Firma', f.birim AS 'Şube', "
        "f.odenecek AS 'Ödenecek', f.para_birimi AS 'Para', f.tl_gider AS 'Gider (TL)' FROM faturalar f "
        "LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE (f.fatura_no LIKE ? OR ANAHTAR(sa.unvan) LIKE ? OR ABS(f.odenecek) BETWEEN ? AND ?)" + kb +
        " ORDER BY f.tarih DESC LIMIT 300", con, params=[f"%{q}%", desen, *(x / 100 for x in arayuz.tutar_araligi(q) or (100, 0))] + db)
    kalemler = pd.read_sql_query(
        "SELECT s.tarih AS 'Tarih', f.fatura_no AS 'Fatura No', sa.unvan AS 'Firma', s.mal_adi AS 'Mal / Hizmet', "
        "s.grup AS 'Grup', s.miktar AS 'Miktar', s.tl_net_tutar AS 'Gider (TL)' FROM satirlar s "
        "JOIN faturalar f ON f.uuid = s.fatura_uuid LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        "WHERE ANAHTAR(s.mal_adi) LIKE ?" + kb + " ORDER BY s.tarih DESC LIMIT 300", con, params=[desen] + db)

    def _fat():
        if faturalar.empty:
            st.caption("Eşleşen fatura yok.")
            return
        st.dataframe(faturalar, hide_index=True, width="stretch", column_config={"Ödenecek": PARA, "Gider (TL)": PARA})
        if len(faturalar) >= 300:
            st.caption("En yeni 300 sonuç gösteriliyor; aramayı daraltın.")

    def _firma():
        if firmalar.empty:
            st.caption("Eşleşen firma yok.")
        else:
            st.dataframe(firmalar, hide_index=True, width="stretch", column_config={"Gider (TL)": PARA})
        st.caption("Firmanın karnesi için Bütçe ve analiz › Firma sayfasında firmaya çift tıklayın.")

    def _kalem():
        if kalemler.empty:
            st.caption("Eşleşen kalem yok.")
            return
        kapali_liste_notu(con, f)
        st.dataframe(kalemler, hide_index=True, width="stretch", column_config={"Gider (TL)": PARA, "Miktar": PARA})
        if len(kalemler) >= 300:
            st.caption("En yeni 300 sonuç gösteriliyor; aramayı daraltın.")
    return [("Faturalar", len(faturalar), _fat), ("Firmalar", len(firmalar), _firma), ("Kalemler", len(kalemler), _kalem)]


# ==================================================================== kalemler
def sayfa_kalemler(con, surum, durum, f):
    st.title("Kalemler")
    tum = vt.tum_gruplar(con)
    yillar = [r[0] for r in con.execute(f"SELECT DISTINCT {dn.anahtar_sql(BAS_AY)} FROM faturalar ORDER BY 1 DESC")]
    k1, k2, k3 = st.columns([3, 2, 1])
    kelime = k1.text_input("Mal / hizmet adında ara", placeholder="Örnek: akıllı tahta")
    grup = k2.selectbox("Grup", ["Tümü"] + tum)
    yil = donem_secimi(yillar, "kalem_donem", k3)
    kapali_liste_notu(con, f, yil, None if grup == "Tümü" else grup)

    kosul, deger = ["1=1"], []
    if f[0]:
        kosul.append(f"s.birim IN ({', '.join('?' for _ in f[0])})"); deger += list(f[0])
    if kelime.strip():
        kosul.append("(ANAHTAR(s.mal_adi) LIKE ? OR ANAHTAR(s.aciklama) LIKE ?)")
        deger += [f"%{g.anahtar(kelime.strip())}%"] * 2
    if grup != "Tümü":
        kosul.append("s.grup = ?"); deger.append(grup)
    if yil:
        kosul.append("s.tarih >= ? AND s.tarih < ?"); deger += list(dn.aralik(yil, BAS_AY))
    nerede = " AND ".join(kosul)

    adet, miktar_top, tl_top, usd_top = con.execute(
        f"SELECT COUNT(*), SUM(s.miktar), SUM(s.tl_net_tutar), SUM(s.usd_net_tutar) FROM satirlar s "
        f"WHERE {nerede}", deger).fetchone()
    ao.ozet([("Kalem satırı", tl(adet)), ("Toplam miktar", tl(miktar_top or 0)), ("Toplam gider", tl(tl_top or 0) + " TL"),
              ("USD", tl(usd_top or 0))])

    df = pd.read_sql_query(
        "SELECT s.tarih AS 'Tarih', s.birim AS 'Şube', sa.unvan AS 'Firma', f.fatura_no AS 'Fatura No', "
        "s.mal_adi AS 'Mal / Hizmet', s.grup AS 'Grup', s.alt_grup AS 'Alt Grup', s.miktar AS 'Miktar', "
        "s.birim_adi AS 'Birim', s.birim_fiyat AS 'Birim Fiyat', f.para_birimi AS 'Para', "
        "s.tl_net_tutar AS 'Gider (TL)', s.usd_net_tutar AS 'Gider (USD)' "
        "FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        "LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        f"WHERE {nerede} ORDER BY s.tarih DESC LIMIT {GOSTERIM_SINIRI}", con, params=deger)
    if adet > GOSTERIM_SINIRI:
        st.caption(f"İlk {GOSTERIM_SINIRI} satır gösteriliyor; üstteki toplamlar tüm sonuçları kapsar.")
    st.caption(SAG_TIK_IPUCU)
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Birim Fiyat": PARA, "Gider (TL)": PARA, "Gider (USD)": PARA})
    excel_dugmesi({"Kalemler": df}, "kalemler", "kalem_excel")


# ============================================================== bütçe tablosu
# ============================================================ bütçe – gerçekleşen
def _fark_rengi(v):
    return "" if v is None or pd.isna(v) else ("color: " + tema.renk("#b42318", "#ff8a80") if v > 0.5 else ("color: " + tema.renk("#067647", "#6fdc9c") if v < -0.5 else ""))


# ============================================================ personel – muhtasar beyannamesi
def oran_uyarisi(con, baglanti=False):
    # 07.12.2026: yeni yılın parametreleri girilmemişse önceki yılınki sessizce kullanılmasın
    for _yil, _yerine in muhtasar.eksik_parametre_yillari(con):
        st.warning(f"**{_yil} yılının parametreleri girilmemiş** (brüt asgari ücret, günlük asgari ücret desteği). "
                   + (f"Brüt asgari ücret ve SGK tavanı açıklanan tutarla ({arayuz.tutar_metni(muhtasar.ACIKLANAN_ASGARI[_yil])} TL), " if _yil in muhtasar.ACIKLANAN_ASGARI else "")
                   + ("günlük destek ve işveren oranları " if _yil in muhtasar.ACIKLANAN_ASGARI else "İşveren payı ve SGK tavanı ")
                   + (f"{_yerine} yılının değerleriyle" if _yerine else "eksik değerlerle")
                   + f" hesaplanıyor; sonuç yanlış olabilir. **Personel › Ayarlar** sekmesindeki “Yıl parametreleri” tablosuna {_yil} satırını ekleyin.",
                   icon=":material/warning:")
        if baglanti:
            try:
                st.page_link(SAYFA["personel"], label="Personel › Ayarlar (Yıl parametreleri)", icon=":material/badge:")
            except Exception:      # noqa: BLE001 – menüde Personel sayfası yoksa yalnız uyarı
                pass
    if not muhtasar.oranlar_teyitli(con):
        st.caption("İşveren payı 2025–2026 mevzuatına göre hesaplanıyor. Teşvik koşullarınızı Personel › Ayarlar’dan kontrol edip onaylayın.",
                   help="2026: uzun vadeli işveren payı %12; eğitim imalat dışı olduğundan 5510 desteği 2 puan; günlük asgari ücret desteği 42,33 TL. "
                        "Teşvikten yararlanma koşulu örneği: prim borcu olmaması.")


def sayfa_personel(con, surum, durum, f):
    st.title("Personel")
    st.caption("Personel gideri, Muhtasar ve Prim Hizmet Beyannamesi’nin XML dosyasından okunur.",
               help="TC kimlik numarası hiçbir yere kaydedilmez; adlar kısaltılarak saklanır (her kelimenin ilk üç harfi). Bordro kapanınca mali müşavirden "
                    "alınan taslak dosya “ön veri” olarak, beyanname verilince kesin dosya yüklenir.")
    oran_uyarisi(con)
    _pz = st.session_state.pop("personel|zorla", None)       # Ayarlar › Ayar bölümleri › Personel ayarları (1.10) → Ayarlar sekmesi
    if _pz:
        st.session_state["personel|n"] = st.session_state.get("personel|n", 0) + 1
    _pad = ["Beyanname yükle", "Analiz", "Ayarlar"]
    t_yukle, t_analiz, t_ayar = st.tabs(_pad, key=f"personel_sekme~{st.session_state.get('personel|n', 0)}", default=_pz if _pz in _pad else None)
    kurumlar = sorted(set(vt.birimler(con)) | set(satis.birimler(con)))
    with t_yukle:
        personel_yukle(con, kurumlar)
    with t_analiz:
        personel_analiz(con, kurumlar, f)
    with t_ayar:
        ao.modul_ayar_baglantilari("personel")
        personel_ayarlar(con, kurumlar)


def personel_yukle(con, kurumlar):
    dosyalar = st.file_uploader("Beyanname XML dosyaları (MUHSGK)", type=["xml"], accept_multiple_files=True, key="muhtasar_dosya")
    durum_sec = st.radio("Dosyanın durumu", [muhtasar.ON_VERI, muhtasar.KESIN], format_func=muhtasar.DURUM_ADI.get,
                         horizontal=True, key="muhtasar_durum",
                         help="Ön veri: bordro kapanınca alınan taslak. Kesin: verilen beyanname; aynı ayın ön verisinin yerine geçer.")
    if not kurumlar:
        st.info("Beyannamedeki işyerleri kurum ve şubelere bağlanır. Henüz kurum yok: Veri › Fatura yükle'den bir fatura yükleyin; kurum adı oradan gelir.")
        if "yukle" in (st.session_state.get("kayit_sayfalar") or {}) and st.button("Fatura yükle", key="bos_personel", type="primary"):
            st.switch_page(st.session_state["kayit_sayfalar"]["yukle"])
        return
    esl = muhtasar.isyeri_esleme(con)
    for i, d in enumerate(dosyalar or []):
        try:
            b = muhtasar.oku(d.getvalue(), d.name)
        except muhtasar.BeyannameHatasi as e:
            st.error(f"{arayuz.md_kacis(d.name)}: {e}")
            continue
        with st.container(border=True):
            # dosya adı ve unvan dışarıdan gelir: Markdown olarak yorumlanmaz (28.11.2026)
            st.markdown(f"**{arayuz.md_kacis(d.name)}** · {arayuz.md_kacis(b['unvan'])} · {b['ay']:02d}/{b['yil']} · {tl(b['kisi_sayisi'])} kişi "
                        f"({tl(len(b['calisanlar']))} kayıt) · prime esas kazanç "
                        f"{tl(sum(c['ucret'] + c['ikramiye'] for c in b['calisanlar']))} TL")
            for ad, x, y, tamam in muhtasar.denetle(b):
                (st.caption if tamam else st.warning)(f"{'✔' if tamam else '⚠'} {ad}: beyanname {tl(x, 2)} · çalışan kayıtları {tl(y, 2)}")
            if muhtasar.atlanan_ozeti(b):
                st.warning("⚠ " + muhtasar.atlanan_ozeti(b))
            secim = {}
            cols = st.columns(max(1, len(b["isyerleri"])))
            for (isy, adet), c in zip(sorted(b["isyerleri"].items()), cols):
                onceki = esl.get(isy)
                secim[isy] = c.selectbox(f"İşyeri {isy} ({adet} kayıt) – şube", ["— seçin —"] + kurumlar,
                                         index=(kurumlar.index(onceki) + 1) if onceki in kurumlar else 0, key=f"isy_{i}_{isy}")
            kira = [o for o in b["odemeler"] if muhtasar.odeme_kodlari(con).get(o["kod"], ("", ""))[1] == "kira"]
            kira_birimi = None
            if kira:
                kira_birimi = st.selectbox(f"Kira ödemeleri ({len(kira)} ödeme, {tl(sum(o['gayrisafi'] for o in kira))} TL brüt) hangi kuruma yazılsın?",
                                           kurumlar, key=f"kira_{i}")
            hazir = all(v != "— seçin —" for v in secim.values())
            if st.button("Kaydet", type="primary", key=f"muhtasar_kaydet_{i}", disabled=not hazir):
                try:
                    r = muhtasar.ice_aktar(con, b, durum_sec, secim, kira_birimi)
                    vt.veri_degisti(con)
                    yeni = sum(c["ucret"] + c["ikramiye"] for c in b["calisanlar"])
                    st.success(f"{b['ay']:02d}/{b['yil']} kaydedildi ({muhtasar.DURUM_ADI[durum_sec]})."
                               + (f" Önceki dosyanın yerine geçti: prime esas kazanç {tl(r['onceki'])} → {tl(yeni)} TL "
                                  f"({'+' if yeni >= r['onceki'] else ''}{tl(yeni - r['onceki'])} TL)." if r["yerine"] else ""))
                except muhtasar.BeyannameHatasi as e:
                    st.error(str(e))
            if not hazir:
                st.caption("Her işyerinin hangi şubeye ait olduğunu seçin (bir kez seçilir, sonra hatırlanır).")
            elif len(b["isyerleri"]) < len(kurumlar):
                st.caption("Şubeleriniz aynı SGK işyeriyle beyan ediliyorsa kişileri **Ayarlar › Kişi → şube** bölümünden şubelerine dağıtın; "
                           "seçim sonraki aylarda kendiliğinden uygulanır.")
    liste = muhtasar.beyannameler(con)
    if liste:
        st.subheader("Yüklü beyannameler")
        st.dataframe(pd.DataFrame([{"Dönem": f"{x['ay']:02d}/{x['yil']}", "Kurum": x["unvan"], "Durum": muhtasar.DURUM_ADI[x["durum"]],
                                    "Dosya": x["dosya"], "Yüklenme": gun_ay_yil(x["yuklenme"])} for x in liste]),
                     hide_index=True, width="stretch")
        with st.expander("Bir beyannameyi sil"):
            s = st.selectbox("Beyanname", liste, format_func=lambda x: f"{x['ay']:02d}/{x['yil']} · {muhtasar.DURUM_ADI[x['durum']]}",
                             key="muhtasar_sil_sec")
            if st.checkbox("Eminim", key="muhtasar_sil_onay") and st.button("Sil", key="muhtasar_sil"):
                try:
                    muhtasar.sil(con, s["id"])
                except muhtasar.BeyannameHatasi as e:
                    st.error(str(e))
                else:
                    vt.veri_degisti(con); st.rerun()
    tk = muhtasar.tanimsiz_kodlar(con)
    if tk:
        st.warning("Ödeme kodu tablosunda olmayan kod: " + ", ".join(tk) + ". Ayarlar sekmesinden ne olduğunu tanımlayın; "
                   "tanımlanana kadar hiçbir gruba eklenmez.")


def personel_analiz(con, kurumlar, f):
    if not muhtasar.beyannameler(con):
        st.info("Henüz beyanname yüklenmedi.")
        return
    birimler = [b for b in (f[0] or kurumlar) if b in kurumlar] or kurumlar
    a = muhtasar.aylik(con, birimler)
    if a.empty:
        st.info("Seçili kurumlarda beyanname kaydı yok.")
        return
    donemler_ = sorted({int(dn.anahtar(x + "-01", 9)) for x in a["ay"]}, reverse=True)
    donem = st.selectbox("Dönem", donemler_, format_func=lambda y: dn.etiket(y, 9), key="pers_donem")
    aylar = butce.donem_aylari(donem)
    a = a[a["ay"].isin(aylar)]
    ay_t = a.groupby("ay").agg(kisi=("kisi", "sum"), tam=("tam", "sum"), kismi=("kismi", "sum"), giris=("giris", "sum"),
                               cikis=("cikis", "sum"), ucret=("ucret", "sum"), ek=("ek", "sum"), isveren=("isveren", "sum"),
                               istisna=("istisna", "sum"), tazminat=("tazminat", "sum"), maliyet=("maliyet", "sum"),
                               durum=("durum", lambda s: muhtasar.KESIN if (s == muhtasar.KESIN).all() else muhtasar.ON_VERI)).reset_index()
    # gözden geçirme 06.12.2026: kişi sayıları grup satırları toplanarak değil TEKİL kişiden alınır (iki şubede / iki görevde kaydı olan bir kez)
    tekil = muhtasar.aylik_kisi(con, birimler)
    if not tekil.empty:
        tekil = tekil.set_index("ay")
        for s_ in ("kisi", "tam", "kismi", "giris", "cikis"):
            ay_t[s_] = [tekil[s_].get(x, v) for x, v in zip(ay_t["ay"], ay_t[s_])]
    son = ay_t.iloc[-1]
    c1, c2 = st.columns(2)
    c3, c4 = st.columns(2)
    c1.metric(f"Kişi ({satis.ay_adi(son['ay'])})", tl(son["kisi"]), help="Seçili kurumlarda tekil kişi; iki şubede ya da iki görevde kaydı olan kişi bir kez sayılır.")
    c2.metric("Aylık maliyet", f"{tl(son['maliyet'])} TL")
    c3.metric("Ek ödeme payı (ek ders vb.)", yuzde(son["ek"] / (son["ucret"] + son["ek"]) * 100) if son["ucret"] + son["ek"] else "-")
    c4.metric("Dönemde giriş / çıkış", f"{tl(ay_t['giris'].sum())} / {tl(ay_t['cikis'].sum())}")
    goster = ay_t.assign(Ay=ay_t["ay"].map(satis.ay_adi), Durum=ay_t["durum"].map(muhtasar.DURUM_ADI)).rename(columns={
        "kisi": "Kişi", "tam": "Tam ay", "kismi": "Kısmi", "giris": "Giriş", "cikis": "Çıkış", "ucret": "Ücret", "ek": "Ek ödeme",
        "isveren": "İşveren payı", "istisna": "SGK’dan istisna", "tazminat": "Tazminat", "maliyet": "Toplam maliyet"})
    para_k = ["Ücret", "Ek ödeme", "İşveren payı", "SGK’dan istisna", "Tazminat", "Toplam maliyet"]
    goster = goster[["Ay", "Durum", "Kişi", "Tam ay", "Kısmi", "Giriş", "Çıkış"] + para_k]
    for k in para_k:
        goster[k] = goster[k].round(0)
    st.subheader("Aylık personel maliyeti")
    st.dataframe(goster, hide_index=True, width="stretch", column_config={k: PARA for k in para_k})
    st.caption("Toplam maliyet = ücret + ek ödeme (prime esas kazanç) + işveren payı + SGK’dan istisna ücret + tazminat.",
               help="İstisna ve tazminat beyannamede yalnız toplam olarak vardır; kişilere prime esas kazanç oranında dağıtılır.")
    gs = a.groupby(["birim", "grup"]).agg(kisi=("kisi", "last"), maliyet=("maliyet", "sum")).reset_index()
    st.altair_chart(alt.Chart(a.assign(Ay=a["ay"].map(satis.ay_adi))).mark_bar().encode(
        x=alt.X("Ay:N", sort=[satis.ay_adi(x) for x in aylar], title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("sum(maliyet):Q", title="Maliyet (TL)", axis=EKSEN),
        color=alt.Color("grup:N", scale=alt.Scale(domain=muhtasar.GRUPLAR, range=[tema.seri("#1F4E79"), "#9DB4CC", "#E0A100"]),
                        legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Ay:N", "grup:N", "birim:N", alt.Tooltip("sum(maliyet):Q", format=",.0f")]).properties(height=260), width="stretch")
    st.subheader("Şube ve grup")
    st.dataframe(gs.rename(columns={"birim": "Kurum / şube", "grup": "Grup", "kisi": "Kişi (son ay)", "maliyet": "Dönem maliyeti"})
                 .round(0), hide_index=True, width="stretch", column_config={"Dönem maliyeti": PARA})
    kira = muhtasar.kira_odemeleri(con, birimler)
    kira = kira[kira["ay"].isin(aylar)] if not kira.empty else kira
    if not kira.empty:
        st.subheader("Kira (beyannameden)")
        st.dataframe(kira.rename(columns={"ay": "Ay", "birim": "Kurum", "gayrisafi": "Brüt kira", "kesinti": "Stopaj", "tarih": "Ödeme tarihi"}),
                     hide_index=True, width="stretch", column_config={"Brüt kira": PARA, "Stopaj": PARA})
        st.caption("Brüt kira, Bütçe – Gerçekleşen’de Bina kirası (740.07) gerçekleşenine eklenir."
                   + (kys.KIRA_BELGESI_NOTU if kys and modul.etkin_durum()["duzey"] >= 1 else ""))
    st.subheader("Beyannamede görünmeyen ödemeler")
    st.caption("SGK ve gelir vergisinden istisna olduğu için beyannamede yer almayan ödemeleri (ör. bazı yardımlar) buraya girin; "
               "personel gerçekleşenine eklenir.")
    with st.form("personel_ek", border=False):
        e1, e2, e3, e4 = st.columns([2, 1, 1, 2], vertical_alignment="bottom")
        eb = e1.selectbox("Kurum", birimler, key="giris_pek_birim")
        ea = e2.selectbox("Ay", aylar, format_func=satis.ay_adi, key="giris_pek_ay")
        # metin kutusu, kesin kural (14.12.2026: sayı kutusu "1.234,56"yı 1,23 okuyordu)
        et, et_hata = arayuz.tutar_kutusu(e3, "Tutar (TL)", key=f"giris_pek_tutar|{st.session_state.get('pek_kusak', 0)}")
        eac = e4.text_input("Açıklama", key="giris_pek_aciklama")
        if st.form_submit_button("Ekle") and not et_hata and et and et > 0:
            muhtasar.ek_gider_ekle(con, eb, ea, float(et), eac.strip() or None); vt.veri_degisti(con)
            st.session_state["pek_kusak"] = st.session_state.get("pek_kusak", 0) + 1
            st.rerun()
    ek = muhtasar.ek_giderler(con, birimler)
    for r in ek.itertuples():
        r1, r2, r3 = st.columns([4, 2, 1])
        r1.write(f"{r.birim} · {satis.ay_adi(r.ay)} · {r.aciklama or ''}"); r2.write(f"{tl(r.tutar)} TL")
        if r3.button("Sil", key=f"pek_sil_{r.id}"):
            muhtasar.ek_gider_sil(con, r.id); vt.veri_degisti(con); st.rerun()


def kisi_sube_bolumu(con, kurumlar):
    """Personel › Ayarlar › Kişi → şube (17.12.2026): kurumun şubeleri tek SGK işyeriyle beyan ediliyorsa kişiler burada şubelere
    dağıtılır. Seçim kalıcıdır, sonraki beyannamelerde aynı kişiye kendiliğinden uygulanır; atanmamış kişi işyerinin şubesinde kalır."""
    kurumlar = muhtasar.sube_hedefleri(con, kurumlar)      # şube tanımları + personel + fatura birimleri (17.12.2026)
    st.subheader("Kişi → şube")
    k = muhtasar.kisi_listesi(con)
    if k.empty:
        st.caption("Beyanname yüklendiğinde kişiler burada listelenir; her kişinin şubesi ayrı seçilebilir.")
        return
    st.caption("Personel gideri kişinin buradaki şubesine yazılır. Seçim bir kez yapılır, sonraki ayların beyannamelerinde kendiliğinden uygulanır.",
               help="Şubeleriniz tek SGK işyeriyle beyan ediliyorsa bütün personel işyerinin şubesine düşer; kişileri burada asıl şubelerine dağıtın. "
                    "Personel analizi, Bütçe – Gerçekleşen, şube raporu ve Kayıt Ücreti aktarımı bu seçimi kullanır; eski aylar da yeni seçime göre "
                    "güncellenir. İşveren payı ve teşvik hesabı değişmez, yalnız maliyetin yazıldığı şube değişir. Kişi, kısaltılmış adı ve meslek "
                    "koduyla tanınır (kimlik numarası saklanmaz); aynı kısaltılmış ad ve meslek kodundaki kişiler tek satırda birlikte atanır. "
                    "Tablonun Şube sütununa Excel'den sütun yapıştırabilirsiniz.")
    dag = muhtasar.isyeri_dagilimi(con, k)          # kişi listesi bir kez okunur (her çizimde ikinci okuma yok)
    isyerleri = sorted(k["isyeri"].dropna().unique())
    k1, k2 = st.columns([2, 1], vertical_alignment="bottom")
    isy = k1.selectbox("İşyeri", ["Hepsi"] + isyerleri, key="ks_isyeri",
                       format_func=lambda i: "Bütün işyerleri" if i == "Hepsi" else f"İşyeri {i} – {dag.get(i, {}).get('varsayilan') or 'şubesi seçilmemiş'}")
    yalniz_son = k2.checkbox("Yalnız son beyannamedeki kişiler", value=True, key="ks_son")
    for i in (isyerleri if isy == "Hepsi" else [isy]):
        d = dag.get(i)
        if not d:
            continue
        if len(d["subeler"]) > 1:
            st.info(f"İşyeri {i}: bu işyerinin kişileri birden çok şubede – "
                    + ", ".join(f"{arayuz.md_kacis(str(s_))} {tl(n)} kişi" for s_, n in sorted(d["subeler"].items())) + ".")
        st.caption(f"İşyeri {i}: atanmamış {tl(d['atanmamis'])} kişi işyerinin şubesinde ({arayuz.md_kacis(str(d['varsayilan'] or '–'))}) sayılıyor.")
    if len(isyerleri) == 1 and len(kurumlar) > 1 and not k["atandi"].any():
        st.info("Bütün personel tek işyerinde. Şubeleriniz aynı SGK işyeriyle beyan ediliyorsa kişileri aşağıdaki tablodan şubelerine dağıtın.")
    t = k if isy == "Hepsi" else k[k["isyeri"] == isy]
    if yalniz_son:
        t = t[t["son_beyanname"]]
    secenek = list(kurumlar) + [s_ for s_ in t["sube"].dropna().unique() if s_ not in kurumlar]
    goster = pd.DataFrame({
        "Seç": False,
        "Ad": [a + (f" ({n} kişi)" if n > 1 else "") for a, n in zip(t["ad"], t["ayni_ad"])],
        "Meslek": [f"{m} {a}".strip() for m, a in zip(t["meslek"], t["meslek_adi"])],
        "İşyeri": t["isyeri"].tolist(), "Son ay": t["son_ay"].map(satis.ay_adi).tolist(),
        "Şube": t["sube"].tolist(), "İşyerinin şubesi": t["varsayilan"].tolist(),
        "Atandı": ["✔" if x else "" for x in t["atandi"]]}, index=t["anahtar"].tolist())
    kusak = st.session_state.get("ks_kusak", 0)
    ed = st.data_editor(goster, hide_index=True, key=f"ks_tablo|{kusak}", width="stretch",
                        disabled=["Ad", "Meslek", "İşyeri", "Son ay", "İşyerinin şubesi", "Atandı"],
                        column_config={"Seç": st.column_config.CheckboxColumn(width="small"),
                                       "Şube": st.column_config.SelectboxColumn(options=secenek)})
    secili = [a for a, v in zip(ed.index, ed["Seç"]) if v]
    b1, b2, b3, b4 = st.columns([2, 1, 1, 1], vertical_alignment="bottom")
    hedef = b1.selectbox(f"Seçilen {tl(len(secili))} kişiyi şu şubeye ata", kurumlar, key="ks_hedef")

    def yaz(secim, ileti):
        n = muhtasar.kisi_sube_yaz(con, secim)
        vt.veri_degisti(con)
        st.session_state["ks_kusak"] = kusak + 1
        st.session_state["ks_ileti"] = f"{ileti} ({tl(n)} beyanname satırının şubesi güncellendi)."
        st.rerun()
    if b2.button("Seçilenlere uygula", key="ks_uygula", disabled=not secili):
        yaz({a: hedef for a in secili}, f"{tl(len(secili))} kişi {hedef} şubesine atandı")
    if b3.button("Seçilenlerin atamasını kaldır", key="ks_kaldir", disabled=not secili):
        yaz({a: None for a in secili}, f"{tl(len(secili))} kişi işyerinin şubesine döndü")
    degisen = {a: yeni for a, yeni, eski in zip(ed.index, ed["Şube"], goster["Şube"]) if (yeni or None) != (eski or None)}
    if b4.button("Tablodaki şubeleri kaydet", key="ks_kaydet", type="primary", disabled=not degisen):
        yaz({a: (None if pd.isna(v) else v) for a, v in degisen.items()}, f"{tl(len(degisen))} kişinin şubesi kaydedildi")
    if st.session_state.get("ks_ileti"):
        st.success(st.session_state.pop("ks_ileti"))


def personel_ayarlar(con, kurumlar):
    kisi_sube_bolumu(con, kurumlar)
    st.subheader("İşveren prim oranları")
    st.caption("İşveren payı her kişi kaydı için aşağıdaki oran ve desteklerle hesaplanır.",
               help="İşveren payı = prime esas kazanç × oran − brüt asgari ücret × (gün ÷ 30) × asgari ücret üzerinden destek − günlük asgari ücret desteği × "
                    "gün (en az 0). Oran = SGK işveren payı (uzun vade + kısa vade %2,25 + GSS %7,5) + işsizlik işveren payı %2. Belge türü ve kanun no "
                    "beyannamedeki “Belge Türü” ve “Kanun No”dur; tabloda olmayan kanunda o yılın teşviksiz oranı kullanılır. Değerler 2025–2026 mevzuatına "
                    "göre girildi (7566 sayılı Kanun); yeni yıl için satır ekleyin.")
    muhtasar.hazirla(con)
    o = pd.read_sql_query("SELECT yil AS 'Yıl', belge AS 'Belge türü', kanun AS 'Kanun no', oran * 100 AS 'Oran %', "
                          "asgari_destek * 100 AS 'Asgari ücret üzerinden destek %', aciklama AS 'Açıklama' "
                          "FROM isveren_oranlari ORDER BY yil DESC, belge, kanun", con)
    yeni = st.data_editor(o, hide_index=True, num_rows="dynamic", key="isveren_oran_tablo",
                          column_config={"Yıl": st.column_config.NumberColumn(format="%d", step=1),
                                         "Oran %": arayuz.sayi_sutunu(ondalik=2, min_value=0.0, max_value=60.0),
                                         "Asgari ücret üzerinden destek %": arayuz.sayi_sutunu(ondalik=2, min_value=0.0, max_value=60.0)})
    yp = pd.read_sql_query("SELECT yil AS 'Yıl', asgari_brut AS 'Brüt asgari ücret (TL)', gunluk_destek AS 'Günlük asgari ücret desteği (TL)', "
                           "destek_belge AS 'Desteğin uygulandığı belge türleri' FROM yil_parametreleri ORDER BY yil DESC", con)
    _kat = muhtasar.sgk_tavan_katlari(con)
    yp.insert(2, "SGK tavanı (asgari ücretin katı)", [float(_kat.get(int(y)) or muhtasar.sgk_tavan_kati(y)) for y in yp["Yıl"]])
    st.caption("Yıl parametreleri: asgari ücret desteği (2026: prim günü × 42,33 TL; geçici md. 112) prim borcu bulunmayan özel sektör "
               "işverenine uygulanır; yararlanmıyorsanız 0 yazın. SGK tavanı: 2025'te brüt asgari ücretin 7,5 katı, 2026'da 9 katı.")
    # tutarlar metin hücre, kesin kural (14.12.2026); anahtar kayıtta değişir → kayıttan sonra hücre biçimli görünür
    yeni_yp, yp_hata = arayuz.tutar_duzenle(yp, ["Brüt asgari ücret (TL)", "Günlük asgari ücret desteği (TL)"], hide_index=True, num_rows="dynamic",
                                            key=f"yil_parametre_tablo|{st.session_state.get('yp_kusak', 0)}",
                                            column_config={"Yıl": st.column_config.NumberColumn(format="%d", step=1),
                                                           "SGK tavanı (asgari ücretin katı)": arayuz.sayi_sutunu(ondalik=2, min_value=0.0, max_value=50.0)})
    teyit = st.checkbox("Oranları ve teşvik koşullarını kontrol ettim", value=muhtasar.oranlar_teyitli(con), key="giris_oran_teyit")
    if st.button("Oranları kaydet", key="oran_kaydet", disabled=bool(yp_hata)):
        con.execute("DELETE FROM isveren_oranlari")
        con.executemany("INSERT OR REPLACE INTO isveren_oranlari VALUES (?, ?, ?, ?, ?, ?)",
                        [(int(r["Yıl"]), str(r["Belge türü"]).zfill(2), str(r["Kanun no"]).zfill(5), float(r["Oran %"]) / 100,
                          float(r["Asgari ücret üzerinden destek %"] or 0) / 100, r["Açıklama"])
                         for _, r in yeni.dropna(subset=["Yıl", "Belge türü", "Kanun no", "Oran %"]).iterrows()])
        con.execute("DELETE FROM yil_parametreleri")
        con.executemany("INSERT OR REPLACE INTO yil_parametreleri VALUES (?, ?, ?, ?)",
                        [(int(r["Yıl"]), float(r["Brüt asgari ücret (TL)"] or 0), float(r["Günlük asgari ücret desteği (TL)"] or 0),
                          str(r["Desteğin uygulandığı belge türleri"] or "")) for _, r in yeni_yp.dropna(subset=["Yıl"]).iterrows()])
        muhtasar.sgk_tavan_yaz(con, {int(r["Yıl"]): r["SGK tavanı (asgari ücretin katı)"] for _, r in yeni_yp.dropna(subset=["Yıl"]).iterrows()
                                     if pd.notna(r["SGK tavanı (asgari ücretin katı)"])})
        vt.ayar_yaz(con, "isveren_oran_teyit", "1" if teyit else "")
        st.session_state["yp_kusak"] = st.session_state.get("yp_kusak", 0) + 1
        vt.veri_degisti(con); st.success("Kaydedildi."); st.rerun()

    st.subheader("Meslek kodu → grup ve görev / branş")
    m = muhtasar.meslek_tablosu(con)
    if not m.empty:
        st.caption("Beyannamedeki meslek kodunun resmî adı gösterilir. Görevi bir kez seçin; sonraki aylarda hatırlanır.",
                   help="**Grup** önerisi: 23xx öğretmen → Eğitim; 5–9 ile başlayan → Destek; diğerleri → İdari. **Görev / branş** önerisi kodun resmî adından "
                        "gelir (ör. 2341.04 Sınıf Öğretmeni); adı görevi açıkça söylemeyen kodlarda boş kalır. Seçtiğiniz görev, Kayıt Ücreti planlamasında "
                        "beyannameden eklenen kişinin Görev / branş alanına kendiliğinden yazılır (planlamadaki görev listesinde o ad varsa). Elle "
                        "seçtiğiniz görev değişmez.")
        eksik = m[m["gorev"] == ""]
        if len(eksik):
            st.info(f"Görevi / branşı henüz seçilmemiş **{tl(len(eksik))} meslek kodu** var (son beyannamede "
                    f"**{tl(int(eksik['kisi'].sum()))} kişi**). Aşağıdaki tabloda “Görev / branş” sütunundan seçin.")
        else:
            st.caption("✔ Bütün meslek kodlarının görevi / branşı belli.")
        secenekler = muhtasar.gorev_secenekleri(con)
        for g_ in m["gorev"]:                      # kayıtlı ama listede olmayan seçim de görünür kalsın
            if g_ and g_ not in secenekler:
                secenekler.append(g_)
        mg = st.data_editor(
            m.rename(columns={"meslek": "Meslek kodu", "ad": "Meslek adı (resmî liste)", "kayit": "Kayıt", "kisi": "Kişi (son ay)",
                              "grup_oneri": "Grup önerisi", "grup": "Grup", "gorev_oneri": "Görev önerisi", "gorev": "Görev / branş"}),
            hide_index=True, key="meslek_tablo",
            disabled=["Meslek kodu", "Meslek adı (resmî liste)", "Kayıt", "Kişi (son ay)", "Grup önerisi", "Görev önerisi"],
            column_config={"Grup": st.column_config.SelectboxColumn(options=muhtasar.GRUPLAR),
                           "Görev / branş": st.column_config.SelectboxColumn(options=[""] + secenekler)})
        if st.button("Grupları ve görevleri kaydet", key="meslek_kaydet"):
            muhtasar.grup_esleme_yaz(con, {r["Meslek kodu"]: r["Grup"] for _, r in mg.iterrows() if not pd.isna(r["Grup"])})
            muhtasar.gorev_esleme_yaz(con, {r["Meslek kodu"]: ("" if pd.isna(r["Görev / branş"]) else r["Görev / branş"])
                                            for _, r in mg.iterrows()})
            vt.veri_degisti(con); st.success("Kaydedildi."); st.rerun()
    else:
        st.caption("Beyanname yüklendiğinde meslek kodları burada listelenir.")

    with st.expander("Ödeme tür kodları"):
        k = pd.read_sql_query("SELECT kod AS 'Kod', ad AS 'Açıklama', sinif AS 'Sınıf' FROM odeme_kodlari ORDER BY kod", con)
        for t in muhtasar.tanimsiz_kodlar(con):
            k = pd.concat([k, pd.DataFrame([{"Kod": t, "Açıklama": "(tanımsız – açıklayın)", "Sınıf": None}])], ignore_index=True)
        ky = st.data_editor(k, hide_index=True, num_rows="dynamic", key="odeme_kod_tablo",
                            column_config={"Sınıf": st.column_config.SelectboxColumn(options=list(muhtasar.ODEME_SINIFLARI))})
        st.caption("Yeni ödeme kodu gelirse burada tanımlayın.",
                   help="Sınıflar: " + " · ".join(f"{a} = {b}" for a, b in muhtasar.ODEME_SINIFLARI.items())
                        + ". Kaynak ikincil sitelerdir (GİB tablosu bulunamadı).")
        if st.button("Kodları kaydet", key="kod_kaydet"):
            con.execute("DELETE FROM odeme_kodlari")
            con.executemany("INSERT OR REPLACE INTO odeme_kodlari VALUES (?, ?, ?)",
                            [(str(r["Kod"]).zfill(3), r["Açıklama"], r["Sınıf"]) for _, r in ky.dropna(subset=["Kod", "Sınıf"]).iterrows()])
            con.commit(); vt.veri_degisti(con); st.success("Kaydedildi."); st.rerun()

    with st.expander("İşyeri → şube"):
        e = pd.read_sql_query("SELECT isyeri AS 'İşyeri sıra no', birim AS 'Şube' FROM isyeri_sube ORDER BY isyeri", con)
        if e.empty:
            st.caption("Beyanname yüklenirken her işyerinin şubesi seçilir.")
        else:
            ey = st.data_editor(e, hide_index=True, key="isyeri_tablo", disabled=["İşyeri sıra no"],
                                column_config={"Şube": st.column_config.SelectboxColumn(options=kurumlar, required=True)})
            if st.button("Eşlemeyi kaydet", key="isyeri_kaydet"):
                for _, r in ey.iterrows():
                    con.execute("UPDATE isyeri_sube SET birim = ? WHERE isyeri = ?", [r["Şube"], r["İşyeri sıra no"]])
                muhtasar.birimleri_uygula(con)     # kişi bazında atanmış kişiler kendi şubesinde kalır (17.12.2026)
                vt.veri_degisti(con); st.success("Kaydedildi."); st.rerun()


def _fark_rengi_gelir(v):
    """Gelirde fazlası iyidir: artı yeşil, eksi kırmızı."""
    return _fark_rengi(-v) if isinstance(v, (int, float)) and not pd.isna(v) else ""


def kayit_takip_bolumu(con, birim, donem, plan):
    """Kayıt döneminde (Kasım–Ağustos) ayda bir 'bugüne kadar kesin kayıt' girişi ve hedefe göre gidişat."""
    st.subheader(f"Kayıt takibi ({dn.etiket(donem, 9)})")
    g = butce_takip.kayit_gidisat(con, birim, donem, plan)
    with st.form(f"kayit_formu_{birim}_{donem}", border=False):
        f1, f2, f3 = st.columns([1, 1, 1], vertical_alignment="bottom")
        tarih = f1.date_input("Tarih", value=date.today(), format="DD.MM.YYYY", key="giris_kayit_tarih")
        sayi = f2.number_input("Bugüne kadar kesin kayıt (öğrenci)", min_value=0, step=1, key="giris_kayit_sayi",
                               help="Yenileme + yeni kayıt, birikimli toplam.")
        kaydet = f3.form_submit_button("Kaydet", type="primary")
    if kaydet and arayuz.tarih_engeli():
        st.error(arayuz.tarih_engeli())
    elif kaydet:
        butce_takip.kayit_ekle(con, birim, donem, tarih.isoformat(), sayi)
        vt.veri_degisti(con)
        st.rerun()
    if not plan.get("kayitDonemleri"):
        st.caption("Bu plan dosyasında kayıt dönemleri yok (eski sürüm); beklenen kayıt hesaplanamaz. Planı planlamadan yeniden aktarın.")
    if g["son"] is None:
        st.caption("Ayda bir, o güne kadar kesin kayıt yaptıran öğrenci sayısını girin.",
                   help="Program, planlamadaki kayıt dönemlerine göre beklenen sayıyla karşılaştırır ve dönem başındaki öğrenci sayısını tahmin eder.")
        return
    c1, c2 = st.columns(2)
    c3, c4 = st.columns(2)
    c1.metric(f"Kayıt ({gun_ay_yil(g['son']['tarih'])})", tl(g["son"]["kayit"]))
    _kesin, _kaynak = kesin_kayit_sayisi(con, birim, donem)
    if _kaynak == "onaylı sözleşme" and _kesin != g["son"]["kayit"]:           # elle girilen sayı sözleşmelerden farklı
        st.caption(f"Kayıt modülünde bugün **{tl(_kesin)}** onaylı sözleşme var (öğrenci olasılıkları ve yıl sonu kâr tahmini bunu kullanır); "
                   "yukarıdaki sayılar elle girilen kayıt sayısındandır.")
    c2.metric("Plana göre beklenen", tl(g["beklenen"]) if g["beklenen"] is not None else "—")
    c3.metric("Bu hızla dönem başında", tl(g["tahmin"]) if g["tahmin"] is not None else "—",
              delta=None if g["tahmin_yuzde"] is None else ("-" if g["tahmin_yuzde"] < 0 else "+") + yuzde(abs(g["tahmin_yuzde"])),
              help=f"Hedef {tl(g['hedef'])} öğrenci. Tahmin = kayıt ÷ beklenen × hedef.")
    c4.metric("Eğitim paketi gelirine etkisi", (("+" if g["ciro_etkisi"] > 0 else "") + tl(g["ciro_etkisi"]) + " TL")
              if g["ciro_etkisi"] is not None else "—")
    if g["gecen_yil"] is not None:
        st.caption(f"Geçen yıl bu tarihte: {tl(g['gecen_yil'])} kayıt.")
    noktalar = pd.DataFrame([{"Tarih": t, "Kayıt": v, "Tür": "Plana göre beklenen"} for t, v in g["egri"]]
                            + [{"Tarih": x["tarih"], "Kayıt": x["kayit"], "Tür": "Gerçekleşen"} for x in butce_takip.kayitlar(con, birim, donem)])
    st.altair_chart(alt.Chart(noktalar).mark_line(point=True).encode(
        x=alt.X("Tarih:T", title=None, axis=alt.Axis(format="%d.%m.%Y")), y=alt.Y("Kayıt:Q", title="Birikimli kesin kayıt"),
        color=alt.Color("Tür:N", scale=alt.Scale(domain=["Plana göre beklenen", "Gerçekleşen"], range=["#9DB4CC", tema.seri("#1F4E79")]),
                        legend=alt.Legend(orient="bottom", title=None))).properties(height=240), width="stretch")
    with st.expander("Girilen kayıt sayıları"):
        for x in reversed(butce_takip.kayitlar(con, birim, donem)):
            r1, r2, r3 = st.columns([2, 2, 1])
            r1.write(gun_ay_yil(x["tarih"])); r2.write(tl(x["kayit"]))
            if r3.button("Sil", key=f"kayit_sil_{x['id']}"):
                butce_takip.kayit_sil(con, x["id"]); vt.veri_degisti(con); st.rerun()


def kesin_kayit_sayisi(con, birim, donem):
    """Bütçe – Gerçekleşen'in her yerinde aynı kesin kayıt (üstteki kutu 0, olasılık tablosu 11 gösteriyordu): kayıt modülü açıksa
    bağlı şubelerin onaylı sözleşmesi, yoksa son girilen kayıt sayısı. Dönen (sayı | None, kaynak metni)."""
    kr = bolumler.yukle("kayit_rapor") if KAYIT_ACIK else None
    if kr:
        kc = kv.baglan()
        try:
            kesin = kr.kesin_kayit(kc, birim, donem)
        finally:
            kc.close()
        if kesin is not None:
            return kesin, "onaylı sözleşme"
    kl = butce_takip.kayitlar(con, birim, donem)
    return (kl[-1]["kayit"], f"{gun_ay_yil(kl[-1]['tarih'])} tarihli kayıt girişi") if kl else (None, "")


def senaryo_bolumu(con, birim, donem, plan):
    """planın öğrenci olasılıkları (Düşük / Beklenen / Yüksek) ile bugünkü kesin kayıt yan yana ve başa baş satırı.
    Plan olasılık taşımıyorsa görünmez. Kesin kayıt: kesin_kayit_sayisi."""
    kesin, kaynak = kesin_kayit_sayisi(con, birim, donem)
    s = butce_takip.senaryo_ozeti(plan, kesin)
    if not s:
        return
    st.subheader("Öğrenci olasılıkları ve başa baş")
    sut = [u["ad"] for u in s["uc"]] + ["Bugün (kesin kayıt)"]
    ogr = [round(u["ogrenci"]) for u in s["uc"]] + [kesin]
    kar = [round(u["kar"]) for u in s["uc"]] + [None if s["kar_bugun"] is None else round(s["kar_bugun"])]
    df = pd.DataFrame([["Öğrenci"] + ogr, ["Kâr (TL)"] + kar], columns=[""] + sut)
    for c in sut:
        df[c] = df[c].astype("float")
    st.dataframe(df, hide_index=True, width="stretch", column_config={c: arayuz.TAM for c in sut})
    if s["basabas"] is not None:
        n = round(s["basabas"])
        if kesin is None:
            st.markdown(f"**Başa baş öğrenci sayısı: {tl(n)}.** Kesin kayıt bilinmiyor (yukarıdaki kayıt takibine giriniz).")
        elif s["fark"] < 0:
            st.markdown(f"**Başa baş öğrenci sayısı: {tl(n)}.** Bugün {tl(kesin)} öğrenci kesin kayıtlı; "
                        f"başa başa **{tl(n - kesin)} öğrenci** var.")
        else:
            st.markdown(f"**Başa baş öğrenci sayısı: {tl(n)}.** Bugün {tl(kesin)} öğrenci kesin kayıtlı; "
                        f"başa başın **{tl(kesin - n)} öğrenci** üstündesiniz.")
    st.caption("Olasılıklar ve başa baş, planlamanın Sonuç ekranından gelir (şube ve kadro sabitken).",
               help="Bugünkü kâr = Beklenen kârı + (kesin kayıt − beklenen öğrenci) × öğrenci başı katkı"
               + (f" ({tl(round(s['katki']))} TL)" if s["katki"] is not None else "")
               + ". Katkı, planın Beklenen ile Düşük olasılığı arasındaki kâr farkından bulunur."
               + (f" Kesin kayıt: {kaynak}." if kaynak else "") + " Kayıt dönemi sürerken bugünkü sayı ve kâr kayıtlar geldikçe artar.")

def sayfa_butce_takip(con, surum, durum, f):
    st.title("Bütçe – Gerçekleşen")
    st.caption("Kayıt Ücreti Planlama’da yapılan plan buraya yüklenir ve dondurulur; gelen faturalar ay ay bu planla karşılaştırılır.",
               help="Tutarlar KDV hariçtir. Gerçekleşen, tamamlanmış aylara kadar sayılır.")
    kurumlar = sorted(set(vt.birimler(con)) | set(satis.birimler(con)))
    with st.expander("Plan yükle", expanded=not butce_takip.planlar(con)):
        st.caption("Planlamada **Sonuç** ekranındaki “Planı indir (JSON)” düğmesiyle alınan dosyayı seçin.",
                   help="Aynı yıl için birden çok sürüm (Kayıt Ücreti Çalışması, Yıllık Bütçe…) yüklenebilir. Yüklenen plan değiştirilemez.")
        dosya = st.file_uploader("Plan dosyası", type=["json"], key="plan_dosyasi")
        if dosya is not None:
            try:
                plan = butce_takip.plan_oku(dosya.getvalue().decode("utf-8", errors="replace"))
            except butce_takip.PlanHatasi as e:
                st.error(str(e))
                plan = None
            if plan:
                varsayilan = plan.get("faturaKurum") if plan.get("faturaKurum") in kurumlar else (kurumlar[0] if kurumlar else None)
                st.markdown(f"**{plan.get('ad')}** · {plan.get('okul') or ''} · dönem {plan.get('donem')} · "
                            f"gider {tl((plan.get('sonuc') or {}).get('topGider'))} TL · gelir {tl((plan.get('sonuc') or {}).get('topGelir'))} TL")
                if not kurumlar:
                    st.warning("Önce faturaları yükleyin; plan bir kuruma bağlanır.")
                else:
                    birim_p = st.selectbox("Planın ait olduğu kurum / şube", kurumlar,
                                           index=kurumlar.index(varsayilan) if varsayilan in kurumlar else 0, key="plan_birim")
                    if st.button("Yükle ve dondur", type="primary", key="plan_yukle"):
                        try:
                            butce_takip.plan_kaydet(con, plan, birim_p)
                            vt.veri_degisti(con)
                            st.session_state["plan_mesaj"] = f"{plan.get('ad')} ({plan.get('donem')}) {birim_p} için yüklendi."
                            st.rerun()
                        except butce_takip.PlanHatasi as e:
                            st.error(str(e))
    # Bir görünüp kaybolan iletiler her zaman var olan bir kutuya yazılır: yoksa alttaki öğelerin yeri bir çalışmadan ötekine kayar ve
    # yeniden çizim sırasında eski öğe bir an yenisiyle birlikte görünür (ör. iki “Öğrenci (plan / gerçekleşen)” kutusu – 28.11.2026)
    with st.container():
        if st.session_state.get("plan_mesaj"):
            st.success(st.session_state.pop("plan_mesaj"))
    tum = butce_takip.planlar(con)
    if not tum:
        st.info("Henüz plan yüklenmedi. Planı Kayıt Ücreti Planlama'da hazırlayıp “Planı indir (JSON)” ile indirin, sonra yukarıdaki kutuya bırakın.")
        if "kayitucreti" in SAYFA and st.button("Kayıt Ücreti planını hazırla", type="primary", icon=":material/calculate:", key="takip_plan_hazirla"):
            st.switch_page(SAYFA["kayitucreti"])
        return
    k1, k2, k3 = st.columns([2, 1, 2])
    birimler_p = sorted({p["birim"] for p in tum})
    birim = k1.selectbox("Kurum / şube", birimler_p, key="takip_birim")
    donemler_p = sorted({p["donem"] for p in tum if p["birim"] == birim}, reverse=True)
    donem = k2.selectbox("Dönem", donemler_p, format_func=lambda y: dn.etiket(y, 9), key="takip_donem")
    surumler = butce_takip.planlar(con, birim, donem)
    secim = k3.selectbox("Plan sürümü", surumler, key="takip_surum",
                         format_func=lambda p: f"{p['ad']} · yüklendi {gun_ay_yil(p['yuklenme'])}")
    rakam_surumu = vt.rakam_imzasi(con)          # veri değişmedikçe sayfa her çizimde yeniden hesaplamaz
    k = hesapla(rakam_surumu, "takip", "karsilastir", secim["id"], date.today().isoformat())
    with st.container():
        if k["n"] == 0:
            st.info(f"Bu dönemin henüz tamamlanmış ayı yok ({dn.etiket(donem, 9)} dönemi 1 Eylül {donem}’de başlar). "
                    "Faturalar geldikçe karşılaştırma burada görünür.")
    tg, tgl = k["toplam"]["gider"], k["toplam"]["gelir"]
    son_ay = satis.ay_adi(k["aylar"][k["n"] - 1]) if k["n"] else "—"
    st.caption(f"Gerçekleşen: Eylül {donem} – {son_ay} ({k['n']} ay). Plan: {secim['ad']} "
               f"(oluşturma {gun_ay_yil(k['plan'].get('olusturma') or '')}).",
               help="Gider gerçekleşenine e-faturalar, beyannamedeki kira ve e-faturası olmayan gider belgeleri (Muhasebe › Gider belgeleri), POS "
                    "komisyonu ve elle girilen gider ödemeleri (Kasa ve banka) girer; bunlar birden çok şubesi olan şirkette sözleşme tutarı oranında bölünür. "
                    "Maaş, SGK ve vergi ödemeleri gider kaleminde değildir (personel beyannameden gelir)."
                    if modul.etkin_durum()["duzey"] >= 3 else "Gider gerçekleşenine e-faturalar ve beyannamedeki kira girer.")   # düzey 0
    bu_ay = date.today().isoformat()[:7]
    with st.container():      # sayısı değişen uyarılar sabit kutuda (yukarıdaki açıklamaya bakın)
        if bu_ay in k["aylar"] and secim["id"] == surumler[0]["id"]:      # içinde bulunulan ay (henüz tamamlanmadı): aşan kalemler
            try:
                asim = [s for s in hesapla(rakam_surumu, "takip", "kalem_durumu", birim, bu_ay)["satirlar"] if s["durum"] == "asim"]
            except Exception:
                asim = []
            for s in asim[:6]:
                st.error("🔴 " + butce_takip.uyari_metni(s, bu_ay, yeni_var=False))
    def degisim(v):     # işaret başta olmalı ki ok yönü doğru çıksın: "-%9,3"
        return None if v is None or pd.isna(v) else ("-" if v < 0 else "+") + yuzde(abs(v))

    c1, c2 = st.columns(2)
    c1.metric("Gider – dönem başından plan", f"{tl(tg['plan_ytd'])} TL")
    c2.metric("Gider – gerçekleşen", f"{tl(tg['gercek_ytd'])} TL", delta=degisim(tg["fark_yuzde"]), delta_color="inverse",
              help="Ok yukarı ve kırmızı: plandan fazla harcandı.")
    c3, c4 = st.columns(2)
    if k["satis_var"]:
        c3.metric("Gelir – gerçekleşen (satış faturası)", f"{tl(tgl['gercek_ytd'])} TL", delta=degisim(tgl["fark_yuzde"]),
                  help=f"Plan (dönem başından): {tl(tgl['plan_ytd'])} TL")
    else:                  # satış faturası yokken gerçekleşen 0 ve “-%100” yanıltıyordu
        c3.metric("Gelir – gerçekleşen (satış faturası)", "—",
                  help=f"Bu dönemin satış faturası yüklenmemiş; gelir karşılaştırması yapılamaz. Plan (dönem başından): {tl(tgl['plan_ytd'])} TL. "
                       "Kayıt modülü açıksa sözleşmeler “Özet ve kayıt takibi” sekmesindeki “Gelir: bütçe – sözleşmeler – tahsilat” bölümündedir.")
    o = k["ogrenci"]
    kesin, kesin_kaynak = kesin_kayit_sayisi(con, birim, donem)
    if o["gercek"]:
        c4.metric("Öğrenci (plan / gerçekleşen)", f"{tl(o['plan'])} / {tl(o['gercek'])}",
                  help=f"Gerçekleşen: {satis.ay_adi(o['ay'])} eğitim faturası adedi." + (f" Kesin kayıt: {tl(kesin)} ({kesin_kaynak})." if kesin is not None else ""))
    else:
        c4.metric("Öğrenci (plan / kesin kayıt)" if kesin is not None else "Öğrenci (plan / gerçekleşen)",
                  f"{tl(o['plan'])} / {tl(kesin) if kesin is not None else '—'}",
                  help=("Satış faturası yok; kesin kayıt: " + kesin_kaynak + " (Öğrenci olasılıkları tablosuyla aynı)." if kesin is not None
                        else "Satış faturası ve kesin kayıt bilgisi yok."))

    sekme = arayuz.Sekmeler(["Özet ve kayıt takibi", "Giderler", "Gelirler", "Personel"])
    sekme.gec(0)
    kayit_takip_bolumu(con, birim, donem, k["plan"])
    senaryo_bolumu(con, birim, donem, k["plan"])
    if KAYIT_ACIK and kys:
        kys.butce_kayit_bolumu_izinli(KULLANICI, birim, donem, butce_takip._gelir_plani(k["plan"]), k["n"], (k["plan"].get("gelir") or {}).get("ogrenci"))

    gider = k["gider"]
    sap = butce_takip.en_cok_sapanlar(gider)
    if k["n"] and not sap.empty:
        st.subheader("En çok sapan gider kalemleri")
        st.markdown("\n".join(
            f"- **{r.kod} {r.ad}**: plan {tl(r.plan_ytd)} TL, gerçekleşen {tl(r.gercek_ytd)} TL → "
            f"{'+' if r.fark > 0 else ''}{tl(r.fark)} TL" + (f" ({degisim(r.fark_yuzde)})" if not pd.isna(r.fark_yuzde) else " (planda yok)")
            for r in sap.itertuples()))

    def tablo_yap(df, toplam, ad_baslik):
        g = df[["kod", "ad", "plan_ytd", "gercek_ytd", "fark", "fark_yuzde", "plan_yil", "donem_sonu"]].copy()
        g = pd.concat([g, pd.DataFrame([{"kod": "", "ad": "TOPLAM", **{c: toplam[c] for c in
                                         ("plan_ytd", "gercek_ytd", "fark", "fark_yuzde", "plan_yil", "donem_sonu")}}])],
                      ignore_index=True)
        g["fark_yuzde"] = pd.to_numeric(g["fark_yuzde"], errors="coerce")
        for c in ("plan_ytd", "gercek_ytd", "fark", "plan_yil", "donem_sonu"):
            g[c] = pd.to_numeric(g[c], errors="coerce").round(0)
        return g.rename(columns={"kod": "Kod", "ad": ad_baslik, "plan_ytd": "Plan (dönem başından)",
                                 "gercek_ytd": "Gerçekleşen", "fark": "Fark", "fark_yuzde": "Fark %",
                                 "plan_yil": "Yıllık plan", "donem_sonu": "Dönem sonu tahmini"})

    para = {c: PARA for c in ("Plan (dönem başından)", "Gerçekleşen", "Fark", "Yıllık plan", "Dönem sonu tahmini")}
    sekme.gec(1)
    st.subheader("Giderler (faturalar)")
    gt = tablo_yap(gider, {**tg, **{c_: tg[c_] - tg["tahmini"] for c_ in ("plan_yil", "donem_sonu")}}, "Gider kalemi")
    kalem_notu = lambda df: df.assign(Not=[k["aciklama"].get(x, "") for x in df["Kod"]]) if any(x in k["aciklama"] for x in df["Kod"]) else df
    gt = kalem_notu(gt)                 # planlamanın kaleme yazdığı not (ör. 780.01 “içinde POS komisyonu: …”)
    st.dataframe(gt.style.map(_fark_rengi, subset=["Fark"]), hide_index=True, width="stretch",
                 column_config={**para, "Fark %": st.column_config.NumberColumn(format="%.1f")})
    for r in gt.itertuples() if "Not" in gt else ():      # sütun dar ekranda sağda kalır: not tablonun altında da okunur
        if r.Not:
            st.caption(f"{r.Kod} {arayuz.md_kacis(r[2])}: {arayuz.md_kacis(r.Not)}.")
    st.caption("Dönem sonu tahmini = gerçekleşen + kalan aylar için gidişat (geçen dönemin aynı ayları × kalemin artışı – Bütçe tablosundaki "
               "beklenen giderle aynı hesap); beyannameden ya da gider belgesinden de beslenen kalemde kalan aylar için plan.",
               help="Fatura dışı giderler (kira stopajı, personel) faturalarda görünmez; planda olup gerçekleşeni 0 görünen kalemler bu yüzden olabilir. "
                    "Artış, bu dönemin geçen ayları ÷ geçen dönemin aynı aylarından ölçülür.")
    tt = None
    if k["tahmini"]:
        st.markdown(f"**{butce_takip.TAHMINI_BASLIK}**")
        tt = pd.DataFrame([{"Kod": x["kod"], "Gider kalemi": x["ad"], "Yıllık plan": round(x["plan_yil"]), "Dönem sonu tahmini": round(x["plan_yil"])}
                           for x in k["tahmini"]] + [{"Kod": "", "Gider kalemi": "GENEL TOPLAM (faturadan gelenlerle)", "Yıllık plan": round(tg["plan_yil"]),
                                                      "Dönem sonu tahmini": round(tg["donem_sonu"])}])
        tt = kalem_notu(tt)
        tt["Kod"] = tt["Kod"].replace(butce.KODSUZ_AYRILIS, "")          # hesap kodu olmayan kalem (V.1.2)
        st.dataframe(tt, hide_index=True, width="stretch", column_config={"Yıllık plan": TAM, "Dönem sonu tahmini": TAM})
        st.caption("Bu kalemlerin faturası olmaz: fark, aşım ve tasarruf hesabına girmez, dönem sonu tahmininde plan tutarıyla sayılır. "
                   "Hesaplar için mali müşavir teyidi gerekir.",
                   help="Yıl içi ayrılış, ayrılan öğrencinin kesilmeyecek faturalarından azalan giderin düşülmüş hâlidir; planda gider satırı olarak durur, toplam kâr değişmez."
                        + (" Gider belgesiyle bu hesaba kayıt girerseniz kalem karşılaştırmaya katılır." if KAYIT_ACIK else ""))
    if k["eksik_metin"]:
        st.warning(f"⚠️ {k['eksik_metin']} ({_ay_araligi(k['eksik_aylar'])}). Dönem sonu tahmini bu ortalamayı kullanır; eksik ayların faturalarını "
                   "yüklerseniz gerçek tutarlarla yapılır. Mevsime göre değişen kalemde (ör. ısınma) ortalama, eksik ayların gerçek giderinden "
                   "farklı olabilir.")
    if k["n"]:
        aylik = pd.DataFrame({
            "Ay": [satis.ay_adi(a) for a in k["aylar"][:k["n"]]] * 2,
            "Tür": ["Plan"] * k["n"] + ["Gerçekleşen"] * k["n"],
            "Tutar": [sum(r[m] for r in gider["plan_aylik"]) for m in range(k["n"])]
                     + [sum((r[m] or 0.0) for r in gider["gercek_aylik"]) for m in range(k["n"])]})
        st.altair_chart(alt.Chart(aylik).mark_bar().encode(
            x=alt.X("Ay:N", sort=[satis.ay_adi(a) for a in k["aylar"]], title=None, axis=alt.Axis(labelAngle=0)),
            xOffset="Tür:N", y=alt.Y("Tutar:Q", title="Gider (TL)", axis=EKSEN),
            color=alt.Color("Tür:N", scale=alt.Scale(domain=["Plan", "Gerçekleşen"], range=["#9DB4CC", tema.seri("#1F4E79")]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Ay:N", "Tür:N", alt.Tooltip("Tutar:Q", format=",.0f")]).properties(height=260), width="stretch")

    sekme.gec(2)
    st.subheader("Gelirler (satış faturaları)")
    gl = tablo_yap(k["gelir"], tgl, "Gelir")
    st.dataframe(gl.style.map(lambda v: _fark_rengi(-v if isinstance(v, (int, float)) else v), subset=["Fark"]),
                 hide_index=True, width="stretch",
                 column_config={**para, "Fark %": st.column_config.NumberColumn(format="%.1f")})
    st.caption("Plan aylara dağıtılır; gerçekleşen satış faturalarından gelir (KDV hariç).",
               help="Plan: eğitim paketi Eylül–Haziran 10 eşit ay, kitap-kırtasiye Eylül’de, diğer gelirler 12 eşit ay. Gerçekleşen: satış faturalarının KDV "
                    "hariç tutarı (indirimler sonrası).")
    c = k.get("ciro")
    if c:
        st.markdown("**Eğitim paketi gelir farkının nedeni**")
        st.dataframe(pd.DataFrame([
            {"": "Öğrenci-ay (öğrenci × eğitim ayı)", "Plan": c["plan_ogrenci_ay"], "Gerçekleşen": c["gercek_ogrenci_ay"]},
            {"": "Öğrenci-ay başı gelir (TL)", "Plan": round(c["plan_basi"]), "Gerçekleşen": round(c["gercek_basi"])},
            {"": "Gelir (TL)", "Plan": round(c["plan"]), "Gerçekleşen": round(c["gercek"])},
        ]), hide_index=True, column_config={"Plan": TAM, "Gerçekleşen": TAM})
        st.dataframe(pd.DataFrame([
            {"Etki": "Öğrenci sayısı (adet) etkisi", "Tutar (TL)": round(c["adet"])},
            {"Etki": "Öğrenci başı gelir (fiyat / indirim) etkisi", "Tutar (TL)": round(c["fiyat"])},
            {"Etki": "Birlikte değişim (karma)", "Tutar (TL)": round(c["karma"])},
            {"Etki": "TOPLAM FARK", "Tutar (TL)": round(c["fark"])},
        ]).style.map(_fark_rengi_gelir, subset=["Tutar (TL)"]), hide_index=True, column_config={"Tutar (TL)": TAM})
        st.caption(f"{c['ay']} eğitim ayı.",
                   help="Adet etkisi: öğrenci sayısı plandan farklı olduğu için. Fiyat etkisi: öğrenci başına faturalanan tutar (indirimler, burs, kayıt dönemi "
                        "karması) plandan farklı olduğu için. Karma: ikisinin birlikte etkisi. Gerçek öğrenci-ay, her ayın eğitim faturası adedinin toplamıdır.")

    if len(surumler) >= 2:
        st.subheader("Plan sürümlerini karşılaştır")
        s1, s2 = st.columns(2)
        etiket = lambda p: f"{p['ad']} · yüklendi {gun_ay_yil(p['yuklenme'])}"
        a = s1.selectbox("İlk sürüm", surumler, index=len(surumler) - 1, format_func=etiket, key="surum_a")
        b = s2.selectbox("Karşılaştırılan sürüm", surumler, index=0, format_func=etiket, key="surum_b")
        oz, kal = butce_takip.surum_karsilastir(butce_takip.plan_getir(con, a["id"])[1], butce_takip.plan_getir(con, b["id"])[1])
        oz = oz.assign(**{c: pd.to_numeric(oz[c], errors="coerce").round(0) for c in ("p1", "p2", "fark")})
        st.dataframe(oz.rename(columns={"kalem": "Kalem", "p1": f"1 · {a['ad']}", "p2": f"2 · {b['ad']}", "fark": "Fark (2 − 1)",
                                        "fark_yuzde": "Fark %"}),
                     hide_index=True, width="stretch", column_config={"Fark %": st.column_config.NumberColumn(format="%.1f")})
        if not kal.empty:
            st.caption("Gider kalemlerinde en büyük farklar: " + "; ".join(
                f"{r.kod} {r.ad} {'+' if r.fark > 0 else ''}{tl(r.fark)} TL".removeprefix(butce.KODSUZ_AYRILIS + " ") for r in kal.head(5).itertuples()))

    sekme.gec(3)
    st.subheader("Personel (muhtasar beyannamesi)")
    pr = k["personel"]
    if not pr["gercek_aylar"]:
        st.markdown(f"Plan: yıllık {tl(pr['plan_yil'])} TL. Gerçekleşen için bu dönemin beyannamelerini **Personel** "
                    "sayfasından yükleyin.")
    else:
        oran_uyarisi(con, baglanti=True)
        p1, p2, p3 = st.columns(3)
        fy = (pr["karsilastirma_gercek"] / pr["karsilastirma_plan"] - 1) * 100 if pr["karsilastirma_plan"] else None
        p1.metric(f"Plan ({len(pr['gercek_aylar'])} ay)", f"{tl(pr['karsilastirma_plan'])} TL")
        p2.metric("Gerçekleşen", f"{tl(pr['karsilastirma_gercek'])} TL",
                  delta=None if fy is None else ("-" if fy < 0 else "+") + yuzde(abs(fy)), delta_color="inverse")
        p3.metric("Dönem sonu tahmini", f"{tl(pr['donem_sonu'])} TL", help="Beyannamesi olan aylar + sonraki aylar için tahmin "
                  "(son ay × plandaki aylık değişim) + beyannamesi olmayan önceki aylar için plan.")
        st.dataframe(pd.DataFrame([{"Ay": satis.ay_adi(x["ay"]), "Plan": round(pl), "Gerçekleşen / tahmin": None if x["tutar"] is None else round(x["tutar"]),
                                    "Kişi": x["kisi"], "Kaynak": {"kesin": "Kesin beyanname", "on": "Ön veri", "tahmini": "Tahmini",
                                                                   "yok": "—"}[x["kaynak"]]}
                                   for x, pl in zip(pr["gercek_aylik"], pr["plan_aylik"])]),
                     hide_index=True, width="stretch", column_config={"Plan": PARA, "Gerçekleşen / tahmin": PARA})
        s = pr["sapma"]
        if s:
            st.markdown("**Personel gideri farkının nedeni**")
            st.dataframe(pd.DataFrame([
                {"Etki": f"Kişi sayısı etkisi (plan {tl(s['plan_kisi_ay'])}, gerçek {tl(s['gercek_kisi_ay'])} kişi-ay)", "Tutar (TL)": round(s["kisi"])},
                {"Etki": f"Kişi başı maliyet etkisi (plan {tl(s['plan_ort'])}, gerçek {tl(s['gercek_ort'])} TL / kişi-ay)", "Tutar (TL)": round(s["ucret"])},
                {"Etki": "Birlikte değişim (karma)", "Tutar (TL)": round(s["karma"])},
                {"Etki": "TOPLAM FARK", "Tutar (TL)": round(s["fark"])}]).style.map(_fark_rengi, subset=["Tutar (TL)"]),
                hide_index=True, width="stretch", column_config={"Tutar (TL)": TAM})
            st.caption("Plandaki kişi sayısı planlamadaki personel listesidir; gerçek kişi sayısı beyannamedeki kişilerdir "
                       "(kısmi çalışanlar dahil).")
    if ed_notu := butce_takip.ek_ders_notu(pr):
        st.caption(ed_notu)
    if k.get("kira_cift"):
        st.warning("Şu aylarda hem faturalı kira hem beyannamede kira stopajı var; Bina kirası çift sayılmış olabilir: "
                   + ", ".join(satis.ay_adi(x) for x in k["kira_cift"]) + ".")
    kira_bilgi, kira_uyari = butce_takip.kira_notlari(k.get("kira_belge") or [])
    if kira_bilgi:
        st.caption(kira_bilgi)
    if kira_uyari:
        st.warning(kira_uyari)
    if k.get("stok_notu"):
        st.caption(k["stok_notu"])
    if k.get("duzeltme"):
        st.caption("Kapatılmış ayın rakamı değişmez; sonradan gelen fatura, belge, beyanname, red ya da iptal açık aya “kapalı aya ait düzeltme” olarak yazılır: "
                   + ", ".join(f"{satis.ay_adi(a_)} gerçekleşeninde {satis.ay_adi(b_)} için {tl(round(v_))} TL" for a_, b_, v_ in k["duzeltme"]) + ".")
    if k.get("kira_sayilmayan"):
        st.caption("Kasa ve banka'dan belgesiz girilen kira ödemesi şu aylarda sayılmadı, çünkü aynı ay kira faturadan, beyannameden ya da gider belgesinden geldi: "
                   + ", ".join(f"{satis.ay_adi(a_)} {tl(round(v_))} TL" for a_, v_ in k["kira_sayilmayan"]) + ". Ayrı bir kira ödemesiyse gider belgesi olarak girin.")
    excel_dugmesi({"Giderler": gt, "Gelirler": gl, **({"Tahmini kalemler": tt} if tt is not None else {})}, f"butce_gerceklesen_{birim}_{donem}", "takip_excel")
    with st.expander("Bu plan sürümünü sil"):
        st.caption("Plan dosyası silinir; faturalar etkilenmez. Planı yeniden yüklemek için dosyası gerekir.")
        if st.checkbox("Eminim, bu sürümü sil", key="plan_sil_onay") and st.button("Sil", key="plan_sil"):
            butce_takip.plan_sil(con, secim["id"])
            vt.veri_degisti(con)
            st.rerun()


def _ay_araligi(aylar):
    """['2025-09', …] → “Eylül 2025 – Mart 2026”; aralıklıysa tek tek."""
    ardisik = all(butce._ay_ekle(a, 1) == b for a, b in zip(aylar, aylar[1:]))
    if len(aylar) > 2 and ardisik:
        return f"{satis.ay_adi(aylar[0])} – {satis.ay_adi(aylar[-1])}"
    return ", ".join(satis.ay_adi(a) for a in aylar)


def beklenen_bolumu(con, birim, yil):
    """Bu dönemin beklenen gideri (tek rakam): Kayıt Ücreti'ne "gider" bölümüyle aktarılır."""
    st.subheader("Bu dönemin beklenen gideri")
    bek = butce.beklenen_gider(con, birim, yil)
    t = bek["tablo"]
    if t.empty:
        st.info("Bu dönem için beklenen gider hesaplanamadı (fatura yok).")
        return
    gercek = (f"{satis.ay_adi(bek['gercek_aylar'][0])} – {satis.ay_adi(bek['gercek_aylar'][-1])}"
              if bek["gercek_aylar"] else "henüz yok")
    _enf = bek.get("enflasyon")
    st.caption(
        (f"Her hesap kodunda: **bu dönemin gerçekleşen ayları** ({gercek}) + **geçen dönemin kalan ayları** × aylık enflasyon artışı "
         f"((ÜFE + TÜFE) / 2 = {yuzde(_enf * 100)}, kayan 12 ay; tek seferlik ve yeni kalem kuralı aynen). " if _enf is not None else
         f"Her hesap kodunda: **bu dönemin gerçekleşen ayları** ({gercek}) + **geçen dönemin kalan ayları** × (1 + büyüme). "
         + butce.ENFLASYON_YOK_NOTU + " ") + butce.GELECEK_YIL_NOTU,
        help="Oran (ÜFE + TÜFE) / 2 Ayarlar'daki son değerdir; öğrenci sayısının etkisi burada yok (planlamada). ÜFE / TÜFE alınmadıysa yedek yol: büyüme, kalemin bu dönemin gerçekleşen aylarının geçen dönemin aynı aylarına göre değişimidir (ör. Eylül–Kasım ÷ geçen yılın Eylül–Kasım'ı). Kalemin verisi azsa ya da değişimi olağan dışıysa (−%50'nin altı, +%100'ün "
             "üstü) kurum geneli oran kullanılır. Ayın faturaları tamamlanmadıysa (son fatura ayın 20'sinden önce) o ay gerçekleşen sayılmaz. Kayıt "
             "Ücreti'ne aktarıldığında (Bütçe ve analiz › Kayıt Ücreti) bu tutarlar tek sütun olarak gider; enflasyon orada uygulanır.")
    if bek["eksik_metin"]:
        st.warning(f"⚠️ {bek['eksik_metin']} ({_ay_araligi(bek['eksik_aylar'])}). Eksik ayların faturalarını yüklerseniz hesap gerçek tutarlarla yapılır. "
                   "Mevsime göre değişen kalemde (ör. ısınma) ortalama, eksik ayların gerçek giderinden farklı olabilir.")
    if bek["kurum_buyume"] is not None:
        p = bek["pencere"]
        st.info(f"Kurumun düzenli giderleri son 12 ayda **{yuzde(bek['kurum_buyume'] * 100)}** değişti "
                f"({satis.ay_adi(p[0])} – {satis.ay_adi(p[1])}, önceki 12 aya göre; {bek['kurum_kalem_sayisi']} kalem). "
                "Fiyat artışıyla alım miktarındaki değişimi birlikte içerir; Kayıt Ücreti'nde enflasyon tahmini için "
                "öneri olarak gösterilir.")
    else:
        st.info("Enflasyon önerisi ölçülemedi: en az 24 aylık fatura gerekir. Kayıt Ücreti genel enflasyonu kullanır (yıl sonu gider tahmini "
                "yine bu dönemin geçen ayları ÷ geçen dönemin aynı aylarından hesaplanır).")
    tablo = t.drop(columns=["gecen_aylik", "bu_aylik"], errors="ignore").assign(      # aylık diziler yalnız planlamaya gider
        buyume=t["buyume"].astype(float) * 100,
        dayanak=[butce.BUYUME_KAYNAKLARI.get(k, "") + (f" (kalem {yuzde(kb * 100)})" if k in ("olagandisi", "enflasyon") and kb == kb and kb is not None else "")
                 for k, kb in zip(t["buyume_kaynak"], t["kalem_buyume"])])
    toplam = {"kod": "", "hesap_adi": "TOPLAM", **{c: tablo[c].sum() for c in
              ("gecen_donem", "gercek", "gecen_kalan", "beklenen", "satir")}}
    tablo = pd.concat([tablo, pd.DataFrame([toplam])], ignore_index=True)
    tablo = tablo[["kod", "hesap_adi", "gecen_donem", "gercek", "gecen_kalan", "buyume", "dayanak", "beklenen"]].rename(
        columns={"kod": "Hesap kodu", "hesap_adi": "Hesap adı", "gecen_donem": "Geçen dönem (Eyl–Ağu)",
                 "gercek": "Bu dönem gerçekleşen", "gecen_kalan": "Geçen dönemin kalan ayları",
                 "buyume": "Büyüme (%)", "dayanak": "Büyümenin dayanağı", "beklenen": "Beklenen (bu dönem)"})
    tek = t[t["buyume_kaynak"].isin(["tek_seferlik", "yeni_tek"])]
    if not tek.empty:          # karar 28.11.2026: tek ayda görülen yeni kalem yıllığa çarpılmaz
        st.warning("Tek seferlik olabilir: " + "; ".join(f"{r.kod} {r.hesap_adi}" for r in tek.itertuples())
                   + ". Geçen dönemde gideri olmayan ve gerçekleşen aylardan yalnız birinde görülen kalem yıla oranlanmaz (beklenen = gerçekleşen). "
                     "Tek gerçekleşen ay varsa yıla oranlanır ama yine işaretlenir. Kayıt Ücreti'nde de aynı not görünür.")
    st.caption("Ayrıntı ve düzeltme için satırın solundaki kutuya tıklayın.",
               help="Hesap kodunun hangi faturalardan oluştuğunu görürsünüz. Yanlış gruplanan kalemi doğru gider kalemine taşıyabilir ya da istisnai olarak "
                    "analiz dışı bırakabilirsiniz.")
    secim = st.dataframe(tablo, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         key=f"beklenen_tablo|{birim}|{yil}",
                         column_config={**{c: PARA for c in ("Geçen dönem (Eyl–Ağu)", "Bu dönem gerçekleşen",
                                                             "Geçen dönemin kalan ayları", "Beklenen (bu dönem)")},
                                        "Büyüme (%)": st.column_config.NumberColumn(format="%.1f")})
    if "satir_duzeltme_sonuc" in st.session_state:
        st.success(st.session_state.pop("satir_duzeltme_sonuc"))
    ga = st.session_state.get("geri_al_duzeltme")
    ga_neden = vt.koruma_nedeni(con, ga["uuid"]) if ga and ga["tur"] in ("satir", "haric") else None      # değişiklikten sonra ay kapandı / kaydedildi
    if ga_neden:
        st.caption(f"Son değişiklik geri alınamaz – {ga_neden}. {vt.koruma_cozumu(con, ga['uuid'], ga_neden)}")
    if ga and st.button(f"↩️ Son değişikliği geri al ({ga['ad']})", key="duzeltme_geri_al", disabled=bool(ga_neden)):
        if ga["tur"] == "kalem":
            if ga["onceki"]:
                con.execute("INSERT OR REPLACE INTO kalem_gruplari (mal_adi, grup, alt_grup) VALUES (?, ?, ?)",
                            [ga["mal_adi"], *ga["onceki"]])
            else:
                con.execute("DELETE FROM kalem_gruplari WHERE mal_adi = ?", [ga["mal_adi"]])
            vt.yeniden_grupla(con, kullanici=True)
        elif ga["tur"] == "satir":
            vt.satir_grubu_yaz(con, ga["uuid"], ga["sira"], *(ga["onceki"] or (None, None)))
        else:
            try:
                vt.satir_haric_yaz(con, ga["uuid"], ga["sira"], False)
            except ValueError as e:
                st.error(str(e))
                return
        st.session_state.pop("geri_al_duzeltme")
        st.session_state["satir_duzeltme_sonuc"] = "Son değişiklik geri alındı."
        st.rerun()
    sec = secim.selection.rows
    if sec and sec[0] < len(tablo) and tablo.iloc[sec[0]]["Hesap kodu"]:
        beklenen_satir_ayrintisi(con, birim, yil, tablo.iloc[sec[0]]["Hesap kodu"], tablo.iloc[sec[0]]["Hesap adı"])
    haric_satirlar_bolumu(con)


def beklenen_satir_ayrintisi(con, birim, yil, kod, ad):
    """Beklenen gider tablosunda seçilen hesap kodunun fatura satırları; grup düzeltme ve analiz dışı bırakma."""
    d = butce.beklenen_dokumu(con, birim, yil, kod)
    st.subheader(f"{kod} · {ad}: fatura satırları")
    if d.empty:
        st.info("Bu hesap kodunda fatura satırı yok.")
        return
    st.caption(SAG_TIK_IPUCU + " Düzeltmek için bir satırı seçin.")
    secilen = None
    for dilim in ("Bu dönem gerçekleşen", "Geçen dönemin kalan ayları"):
        p = d[d["dilim"] == dilim].reset_index(drop=True)
        st.markdown(f"**{dilim}** · {len(p)} satır · {tl(p['tutar'].sum(), 2)} TL"
                    + (" (beklenen hesabında büyüme oranıyla çarpılır)" if dilim.startswith("Geçen") else ""))
        if p.empty:
            continue
        goster = p.rename(columns={"tarih": "Tarih", "fatura_no": "Fatura No", "firma": "Firma", "mal_adi": "Mal / Hizmet",
                                   "grup": "Grup", "alt_grup": "Alt grup", "grup_kaynak": "Nasıl gruplandı",
                                   "tutar": "Tutar (TL)"})
        s = st.dataframe(goster, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         height=min(400, 38 + 35 * len(p)), key=f"dokum|{birim}|{yil}|{kod}|{dilim}",
                         column_order=["Tarih", "Fatura No", "Firma", "Mal / Hizmet", "Grup", "Alt grup",
                                       "Nasıl gruplandı", "Tutar (TL)"], column_config={"Tutar (TL)": PARA})
        if s.selection.rows and s.selection.rows[0] < len(p):
            secilen = p.iloc[s.selection.rows[0]]
    if secilen is not None:
        satir_duzeltme(con, secilen, kod)


def satir_duzeltme(con, r, kod):
    """Seçilen fatura satırının grubunu değiştirme (aynı adlı bütün kalemler / yalnız bu satır) ya da analiz dışı."""
    anahtar = f"{r['fatura_uuid']}|{r['sira']}"
    with st.container(border=True):
        st.markdown(f"**{r['mal_adi']}** · {r['fatura_no']} ({r['tarih']}) · {r['firma']} · {tl(r['tutar'], 2)} TL")
        ayni = con.execute("SELECT COUNT(*), COALESCE(SUM(tl_net_tutar), 0) FROM satirlar WHERE mal_adi = ? AND analiz = 1",
                           [r["mal_adi"]]).fetchone()
        gruplar = vt.tum_gruplar(con)
        c1, c2 = st.columns(2)
        yeni_grup = c1.selectbox("Doğru grup", gruplar, index=gruplar.index(r["grup"]) if r["grup"] in gruplar else 0,
                                 key=f"giris_dz_grup|{anahtar}")
        altlar = sorted(set(g.tum_alt_gruplar().get(yeni_grup, [])) | ({r["alt_grup"]} if yeni_grup == r["grup"] else set())
                        - {""}, key=g.sadelestir)
        yeni_alt = c2.selectbox("Alt grup", [""] + altlar,
                                index=([""] + altlar).index(r["alt_grup"]) if r["alt_grup"] in altlar else 0,
                                key=f"giris_dz_alt|{anahtar}")
        kapsam = st.radio("Değişiklik neyi kapsasın?",
                          [f"Aynı adlı bütün kalemler ({tl(ayni[0])} satır, {tl(ayni[1], 2)} TL)", "Yalnız bu satır"],
                          key=f"dz_kapsam|{anahtar}", horizontal=True,
                          help="Aynı adlı bütün kalemler: Gruplar sayfasındaki kalem kuralı yazılır; gelecekte gelen "
                               "faturalar da bu gruba girer. Yalnız bu satır: istisna; öbür kalemler etkilenmez.")
        yeni_kod = butce.grup_kodu(con, yeni_grup, yeni_alt)
        degisti = (yeni_grup, yeni_alt) != (r["grup"], r["alt_grup"])
        neden = vt.koruma_nedeni(con, r["fatura_uuid"])
        b1, b2 = st.columns([1, 2])
        if neden:
            b2.caption(f"**{neden}.** {vt.koruma_cozumu(con, r['fatura_uuid'], neden)}")
        if b1.button("Grubu değiştir", type="primary", disabled=not degisti or bool(neden), key=f"dz_kaydet|{anahtar}"):
            if kapsam.startswith("Yalnız"):
                once = con.execute("SELECT grup, alt_grup FROM satir_grup WHERE fatura_uuid = ? AND sira = ?",
                                   [r["fatura_uuid"], int(r["sira"])]).fetchone()
                st.session_state["geri_al_duzeltme"] = {"tur": "satir", "uuid": r["fatura_uuid"], "sira": int(r["sira"]),
                                                        "onceki": tuple(once) if once else None, "ad": r["mal_adi"][:40]}
                vt.satir_grubu_yaz(con, r["fatura_uuid"], r["sira"], yeni_grup, yeni_alt)
                kac, tutar, korunan = 1, r["tutar"], 0
            else:
                once = con.execute("SELECT grup, alt_grup FROM kalem_gruplari WHERE mal_adi = ?", [r["mal_adi"]]).fetchone()
                st.session_state["geri_al_duzeltme"] = {"tur": "kalem", "mal_adi": r["mal_adi"],
                                                        "onceki": tuple(once) if once else None, "ad": r["mal_adi"][:40]}
                vt.kalem_grubu_yaz(con, r["mal_adi"], yeni_grup, yeni_alt)
                kac, tutar = ayni
                korunan = vt.korunan_satir_sayisi(con, mal_adlari=[r["mal_adi"]])
            hedef = f"“{yeni_grup}{' › ' + yeni_alt if yeni_alt else ''}” grubuna taşındı: {kod} → {yeni_kod}."
            st.session_state["satir_duzeltme_sonuc"] = (
                f"“{r['mal_adi'][:60]}” satırları {hedef} {tl(korunan)} {KORUNAN_SATIR}; grubu değişmedi. Tablo yeniden hesaplandı." if korunan else
                f"{tl(kac)} satır ({tl(tutar, 2)} TL) {hedef} Tablo yeniden hesaplandı.")
            st.rerun()
        if degisti and not neden:
            b2.caption(f"Yeni hesap kodu: **{yeni_kod}** (şu an {kod}).")
        if r["grup_kaynak"] == g.KAYNAK_SATIR and st.button("Bu satıra özel grubu kaldır (kalem kuralına dön)",
                                                            key=f"dz_ozel_kaldir|{anahtar}", disabled=bool(neden)):
            vt.satir_grubu_yaz(con, r["fatura_uuid"], r["sira"], None, None)
            st.session_state["satir_duzeltme_sonuc"] = "Satıra özel grup kaldırıldı."
            st.rerun()
        st.divider()
        st.markdown("**İstisnai olarak analiz dışı bırak**")
        st.caption("Satır silinmez; yalnız hesaplarda sayılmaz.",
                   help="Bütçe, harcama, firma, ikaz ve sabit kıymet hesaplarında sayılmaz. Faturalar yeniden yüklense de korunur. Aşağıdaki “Analiz dışı "
                        "bırakılan satırlar” listesinden geri alınır.")
        h1, h2 = st.columns([3, 1])
        aciklama = h1.text_input("Açıklama", placeholder="Örnek: Başka kuruma ait, yanlışlıkla bize faturalandı",
                              key=f"giris_dz_neden|{anahtar}")
        if h2.button("Analiz dışı bırak", key=f"dz_haric|{anahtar}", disabled=not aciklama.strip() or bool(neden)):
            st.session_state["geri_al_duzeltme"] = {"tur": "haric", "uuid": r["fatura_uuid"], "sira": int(r["sira"]),
                                                    "ad": r["mal_adi"][:40]}
            vt.satir_haric_yaz(con, r["fatura_uuid"], r["sira"], True, aciklama.strip())
            st.session_state["satir_duzeltme_sonuc"] = (f"“{r['mal_adi']}” satırı ({tl(r['tutar'], 2)} TL) analiz dışı "
                                                        "bırakıldı.")
            st.rerun()


def haric_satirlar_bolumu(con):
    h = vt.haric_satirlar(con)
    if h.empty:
        return
    with st.expander(f"Analiz dışı bırakılan satırlar ({len(h)})"):
        goster = h.rename(columns={"tarih": "Tarih", "birim": "Şube", "fatura_no": "Fatura No", "firma": "Firma",
                                   "mal_adi": "Mal / Hizmet", "tutar": "Tutar (TL)", "aciklama": "Açıklama",
                                   "zaman": "İşaretlenme"})
        s = st.dataframe(goster, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         key="haric_tablo", column_config={"fatura_uuid": None, "sira": None, "Tutar (TL)": PARA})
        if s.selection.rows and s.selection.rows[0] < len(h):
            r = h.iloc[s.selection.rows[0]]
            neden = vt.koruma_nedeni(con, r["fatura_uuid"])
            if neden:
                st.caption(f"{neden}: {vt.koruma_cozumu(con, r['fatura_uuid'], neden)}")
            if st.button(f"“{r['mal_adi']}” satırını analize geri al", key="haric_geri_al", disabled=bool(neden)):
                vt.satir_haric_yaz(con, r["fatura_uuid"], r["sira"], False)
                st.session_state["satir_duzeltme_sonuc"] = "Satır yeniden analize alındı."
                st.rerun()


def sayfa_butce(con, surum, durum, f):
    st.title("Bütçe Tablosu")
    st.caption(
        "Seçilen kurumun fatura giderleri, Kayıt Ücreti Planlama’daki gider satırlarının hesap kodlarına göre toplanır.",
        help="Tabloyu kopyalayıp Kayıt Ücreti Planlama’daki Mizan yapıştırma alanının ilk hücresine yapıştırın. Tahmin ve enflasyon hesabı orada yapılır; "
             "burada yalnız gerçekleşen tutarlar (KDV hariç gider) vardır. Personel giderleri faturada olmadığı için yer almaz.")
    birimler = vt.birimler(con)
    k1, k2 = st.columns([3, 1])
    varsayilan = birimler.index(f[0][0]) if len(f[0]) == 1 and f[0][0] in birimler else 0
    birim = k1.selectbox("Kurum / şube (her kurumun çalışması ayrıdır)", birimler, index=varsayilan,
                         key="butce_birim")
    yil_listesi = butce.yillar(con, birim)
    yil = k2.selectbox("Çalışma dönemi", yil_listesi, key="butce_yil", format_func=lambda y: dn.etiket(y, 9),
                       help="İçinde bulunulan hesap dönemi (1 Eylül – 31 Ağustos). Bu dönemin beklenen gideri "
                            "hesaplanır; bir sonraki yılın bütçesi Kayıt Ücreti'nde bunun üzerine kurulur.")
    d = butce.donemler(yil)
    gun = lambda t: f"{t[8:10]}.{t[5:7]}.{t[:4]}"
    st.caption("Sütunların tarih aralıkları “?” işaretinde.",
               help=" · ".join(f"{butce.SUTUN_ADLARI[s]}: {gun(d[s][0])} – {gun(d[s][1])}" for s in butce.SUTUNLAR))
    st.caption("Beklenen gider (aşağıda) bu dönemin gerçekleşen aylarını geçen dönemin aynı aylarıyla karşılaştırır; beş sütunlu ayrıntılı "
               "girişte büyüme Ağustos–Kasım karşılaştırmasıyla hesaplanır.",
               help="Beklenen gider: kalemin büyümesi = bu dönemin gerçekleşen ayları ÷ geçen dönemin aynı ayları (kalemde yoksa kurumun aynı aylardaki "
                    "düzenli giderleri). Ayrıntılı giriş: (bu yıl Ağustos + Eylül–Kasım) ÷ (geçen yıl Ağustos + Eylül–Kasım); okul açılışı alımları bazı "
                    "yıllar Ağustos’a, bazı yıllar Eylül’e düştüğü için Ağustos da katılır.")

    tam = butce.tamlik(con, birim, yil)
    for uyari in tam["uyarilar"]:
        st.caption("ⓘ Ayrıntılı girişte (beş sütun) eksik ay var.",
                   help=uyari + " Beklenen gider (aşağıda) bundan etkilenmez; yalnız tamamlanmış ayları gerçekleşen sayar.")
    with st.expander("Aylık fatura adetleri (Ağustos–Kasım)"):
        aylar = ["08", "09", "10", "11"]
        st.dataframe(pd.DataFrame(
            {"Ay": ["Ağustos", "Eylül", "Ekim", "Kasım"],
             str(yil - 1): [tam["adet"][(yil - 1, a)] for a in aylar],
             str(yil): [tam["adet"][(yil, a)] for a in aylar]}), hide_index=True)

    detay = butce.tablo(con, birim, yil)
    if detay.empty:
        st.info("Bu kurum için seçilen dönemlerde fatura yok.")
        return
    ozet = butce.ozet(detay)
    adlar = {s: butce.SUTUN_ADLARI[s] for s in butce.SUTUNLAR}
    goster = ozet.copy()
    onceki, bu = goster["d"] + goster["da"], goster["e"] + goster["ea"]
    goster["degisim"] = (bu / onceki - 1).where((onceki > 0) & (bu > 0))
    toplam = {"kod": "", "hesap_adi": "TOPLAM", **{s: goster[s].sum() for s in butce.SUTUNLAR},
              "satir": goster["satir"].sum()}
    t_onceki, t_bu = toplam["d"] + toplam["da"], toplam["e"] + toplam["ea"]
    toplam["degisim"] = t_bu / t_onceki - 1 if t_onceki > 0 and t_bu > 0 else None
    goster = pd.concat([goster, pd.DataFrame([toplam])], ignore_index=True)
    goster["degisim"] = goster["degisim"] * 100
    goster = goster.rename(columns={"kod": "Hesap kodu", "hesap_adi": "Hesap adı", **adlar,
                                    "degisim": "Değişim Ağu–Kas (%)", "satir": "Fatura satırı"})
    sekme = arayuz.Sekmeler(["Beklenen gider", "Hesap koduna göre özet", "Kopyalanacak tablo", "Aylık dağılım",
                             "Hesap kodu eşlemesi"])
    sekme.gec(0)
    beklenen_bolumu(con, birim, yil)
    szs.butce_bolumu(con, birim, yil, 9)

    sekme.gec(1)
    st.subheader("Hesap koduna göre özet (ayrıntılı giriş için)")
    st.dataframe(goster, hide_index=True, width="stretch",
                 column_config={**{ad: PARA for ad in adlar.values()},
                                "Değişim Ağu–Kas (%)": st.column_config.NumberColumn(format="%.1f"),
                                "Fatura satırı": TAM})
    st.caption("Değişim yalnız bilgi içindir. Kitap ve demirbaş gibi alım zamanı yıldan yıla kayan "
               "kalemlerde oran olağandışı çıkabilir.")

    grupsuz = detay[detay["grup"] == g.GRUPSUZ]
    if not grupsuz.empty:
        st.info(f"Gruplanmamış {tl(grupsuz['satir'].sum())} fatura satırı "
                f"({tl(grupsuz['c'].sum())} TL, geçen yıl tam dönem) “{butce.KOD_ADI[butce.YEDEK_KOD]}” "
                "satırına yazıldı. Önce “Gruplar” sayfasından gruplarsanız doğru satıra gider.")

    sekme.gec(2)
    st.subheader("Kopyalanacak tablo")
    st.caption("Sağ üstteki kopyala simgesiyle kopyalayın; Kayıt Ücreti Planlama’da Mizan sayfasının ilk “Hesap Kodu” hücresine yapıştırın.",
               help="Sütunlar: hesap kodu, hesap adı, geçen yıl tam dönem, geçen yıl Eylül–Kasım, bu yıl Eylül–Kasım, geçen yıl Ağustos, bu yıl Ağustos. "
                    "Her alt satır (ör. 740.03.001) Kayıt Ücreti Planlama’daki üst satırında (740.03) toplanır.")
    st.code(butce.yapistirma_metni(detay), language=None, height=260)
    excel = detay.drop(columns=["ust_kod"]).rename(columns={
        "kod": "Hesap kodu", "hesap_adi": "Hesap adı", "grup": "Fatura grubu", **adlar, "satir": "Fatura satırı"})
    excel_dugmesi({"Bütçe tablosu": excel,
                   "Özet": goster}, f"butce_tablosu_{birim}_{yil}", "butce_excel")

    sekme.gec(3)
    st.subheader("Aylık dağılım (nakit akışı için)")
    dagilim, kaynak_yillar = butce.aylik_dagilim(con, birim, yil)
    if dagilim.empty:
        st.info("Aylık dağılım için bu kurumun en az bir tam bütçe yılı (Eylül–Ağustos) faturası gerekiyor.")
    else:
        st.caption(
            "Her gider satırının aylara dağılımı (yüzde) ve ortalama alış KDV oranı.",
            help=f"Son {len(kaynak_yillar)} tam bütçe yılının ({', '.join(f'{b[:4]}–{s[:4]}' for b, s in reversed(kaynak_yillar))}) ortalamasıdır; "
                 "böylece bir yıl Ağustos’a, bir yıl Eylül’e düşen alımlar iki aya yayılır. "
                 f"{butce.EN_AZ_SATIR} fatura satırından azına dayanan satırlar aylara eşit dağıtılır (✱). Kopyalayıp Kayıt Ücreti Planlama’da “Aylık "
                 "Dağılım” sayfasının ilk hücresine yapıştırın; nakit akışı tablosu yıllık bütçeyi bu oranlarla aylara böler.")
        goster_d = dagilim.copy()
        goster_d["hesap_adi"] = goster_d["hesap_adi"] + goster_d["esit"].map({True: " ✱", False: ""})
        goster_d = goster_d.drop(columns=["esit"]).rename(columns={
            "kod": "Hesap kodu", "hesap_adi": "Hesap adı", "kdv": "KDV %", "satir": "Fatura satırı"})
        ay_bicim = st.column_config.NumberColumn(format="%.1f")
        def isi(v):  # 0 → beyaz, %25 ve üstü → koyu turuncu (matplotlib gerektirmez)
            o = min(1.0, max(0.0, float(v)) / 25)
            return f"background-color: rgba(234, 88, 12, {o * 0.75:.2f})"
        st.dataframe(goster_d.style.map(isi, subset=butce.AYLAR).format("{:.1f}", subset=butce.AYLAR + ["KDV %"]),
                     hide_index=True, width="stretch",
                     column_config={**{a: ay_bicim for a in butce.AYLAR}, "Fatura satırı": TAM})
        st.code(butce.dagilim_metni(dagilim), language=None, height=200)
        excel_dugmesi({"Aylık dağılım": goster_d}, f"aylik_dagilim_{birim}_{yil}", "dagilim_excel")

    with st.expander("Alt satırlar ve fatura satırları"):
        secenek = [f"{r.kod} · {r.hesap_adi} ({r.grup})" for r in detay.itertuples()]
        secim = st.selectbox("Alt satır", secenek, key="butce_alt")
        r = detay.iloc[secenek.index(secim)]
        dokum = butce.satir_dokumu(con, birim, yil, r["ust_kod"], r["hesap_adi"], r["grup"])
        st.dataframe(dokum.rename(columns={"tarih": "Tarih", "mal_adi": "Mal / Hizmet", "miktar": "Miktar",
                                           **adlar}),
                     hide_index=True, width="stretch", column_config={ad: PARA for ad in adlar.values()})

    sekme.gec(4)
    st.subheader("Hesap kodu eşlemesi")
    st.caption(
        "Her fatura grubunun / alt grubunun hangi gider satırına yazılacağı. Değiştirdikleriniz saklanır ve bütün kurumlarda geçerlidir.",
        help="Demirbaş satırları yalnız VUK sınırını aşan alımlar içindir; sınırın altındaki demirbaş alımları her zaman “740.14 Küçük Demirbaş Alım "
             "Giderleri”ne yazılır. “Banka & Finansal Hizmetler” içindeki sigorta poliçeleri adından tanınıp 740.13’e yazılır.")
    giris_aciklamasi(tablo=True)
    es = butce.esleme_tablosu(con)
    secenekler = [f"{k} · {a}" for k, a in butce.KODLAR]
    etiket = {k: f"{k} · {a}" for k, a in butce.KODLAR}
    tablo_df = pd.DataFrame({
        "Grup": es["grup"], "Alt grup": es["alt_grup"],
        "Fatura satırı": es["satir"], "Toplam gider (TL)": es["tutar"],
        "Hesap kodu": es["kod"].map(etiket), "Değiştirildi": es["elle"].map({True: "✔", False: ""}),
    })
    salt = ["Grup", "Alt grup", "Fatura satırı", "Toplam gider (TL)", "Değiştirildi"]
    duzenlenen = st.data_editor(
        tablo_girisi(tablo_df, salt), hide_index=True, width="stretch", key="giris_butce_esleme",
        disabled=salt, column_config={
            "Hesap kodu": st.column_config.SelectboxColumn(options=secenekler, required=True),
            "Toplam gider (TL)": arayuz.para_sutunu(), "Fatura satırı": TAM})
    degisen = [(r["Grup"], r["Alt grup"], r["Hesap kodu"].split(" · ")[0])
               for (_, r), eski in zip(duzenlenen.iterrows(), tablo_df["Hesap kodu"])
               if r["Hesap kodu"] != eski]
    e1, e2 = st.columns([1, 3])
    if e1.button(f"Değişiklikleri kaydet ({len(degisen)})", disabled=not degisen, key="giris_butce_kaydet"):
        butce.esleme_kaydet(con, degisen)
        vt.veri_degisti(con)
        st.rerun()
    if e2.button("Bütün eşlemeyi varsayılana döndür", disabled=not es["elle"].any(), key="butce_sifirla"):
        butce.esleme_sifirla(con)
        vt.veri_degisti(con)
        st.rerun()


# ============================================================== satış analizi
def sayfa_satis(con, surum, durum, f):
    st.title("Satış Analizi")
    st.caption(
        "Kurumun kestiği satış faturaları. Tutarlar KDV hariç TL’dir.",
        help="Faturalar çoğunlukla öğrenci adınadır. Her öğrenciye her ay (Eylül–Haziran) bir eğitim faturası kesildiği için bir aydaki eğitim faturası "
             "adedi o ayın öğrenci sayısıdır. Temmuz–Ağustos tarihli eğitim faturaları yaz okuludur. Öğrencinin kimlik numarası ve adı kaydedilmez, "
             "burada da gösterilmez.")
    birimler = satis.birimler(con)
    if not birimler:
        if ORNEKTE:
            st.info("Örnek okulda satış faturası yoktur. Kendi verinizde kurumun kestiği faturaları **Fatura yükle**'ye bıraktığınızda burada aylık satış, öğrenci "
                    "sayısı ve öğrenci başına gelir görünür.")
            return
        st.info("Henüz satış faturası yok. Kurumun kestiği e-Arşiv / e-Fatura XML’lerini “Fatura yükle” "
                "sayfasından okutun; program alıcısı kişi (TCKN) olan ya da kurumun kestiği faturaları satış "
                "faturası olarak ayırır.")
        return
    k1, k2 = st.columns([3, 1])
    varsayilan = birimler.index(f[0][0]) if len(f[0]) == 1 and f[0][0] in birimler else 0
    birim = k1.selectbox("Kurum / şube", birimler, index=varsayilan, key="satis_birim")
    yillar = satis.butce_yillari(con, birim)
    y = k2.selectbox("Bütçe yılı", yillar, key="satis_yil",
                     help="Kayıt Ücreti Planlama’nın bütçe yılı. “Bu yıl” = Eylül (yıl−1) – Ağustos (yıl), "
                          "“geçen yıl” bir önceki eğitim yılı.")
    don = satis.donemler(y)
    gun = lambda t: f"{t[8:10]}.{t[5:7]}.{t[:4]}"
    st.caption(f"**Bu yıl**: {gun(don['bu'][0])} – {gun(don['bu'][1])} · "
               f"**Geçen yıl**: {gun(don['gecen'][0])} – {gun(don['gecen'][1])}")

    oz = hesapla(surum, "satis", "ogrenci_ozeti", birim, y)
    ucret = oz["aylikUcret"]
    ao.ozet([("Öğrenci", tl(oz["ogrenci"])), ("Ortalama aylık ücret", tl(ucret["ortalama"])), ("Medyan", tl(ucret["medyan"])),
              ("En sık", tl(ucret["enSik"])), ("En yüksek", tl(ucret["enYuksek"]) + " TL")])
    st.caption("Öğrenci: son tam aydaki eğitim faturası adedi" + (f" ({satis.ay_adi(oz['ogrenciAy'])})." if oz["ogrenciAy"] else "."))
    if oz["ogrenciAy"]:
        st.caption(f"Öğrenci başına aylık eğitim ücreti {satis.ay_adi(oz['ogrenciAy'])} faturalarından (KDV hariç); "
                   f"yıllık ≈ aylık × 10: ortalama {tl(oz['yillikUcret']['ortalama'])} TL. "
                   f"0 TL eğitim faturası: {ucret['sifir']} (burslu / tam indirimli olabilir).")
        with st.expander("Öğrenci başına aylık ücret dağılımı"):
            dag = pd.DataFrame(oz["ucretler"], columns=["Aylık ücret (TL)", "Öğrenci"])
            dag["Pay (%)"] = dag["Öğrenci"] / max(1, dag["Öğrenci"].sum()) * 100
            st.dataframe(dag.sort_values("Aylık ücret (TL)", ascending=False), hide_index=True, width="stretch",
                         column_config={"Aylık ücret (TL)": PARA, "Pay (%)": st.column_config.NumberColumn(format="%.1f")})

    st.subheader("Aylık tablo")
    tablo = hesapla(surum, "satis", "aylik_tablo", birim, y)
    if tablo.empty:
        st.info("Seçilen bütçe yılının bu ve geçen eğitim yılında satış faturası yok.")
    else:
        goster = tablo.copy()
        goster["ay"] = goster["ay"].map(satis.ay_adi)
        bos_kalem = [k for k in satis.KALEMLER if not goster[k].abs().sum()]
        goster = goster.drop(columns=bos_kalem).rename(columns={
            "ay": "Ay", "ogrenci": "Öğrenci", "toplam": "Toplam (KDV hariç)", "kdv": "Satış KDV",
            "alis_kdv": "Alış KDV", "tevkifat": "Tevkif edilen KDV (2 no'lu)", "fark": "Ödenecek KDV yaklaşığı"})
        if "Tevkif edilen KDV (2 no'lu)" in goster and not goster["Tevkif edilen KDV (2 no'lu)"].abs().sum():
            goster = goster.drop(columns=["Tevkif edilen KDV (2 no'lu)"])
        kurus = st.column_config.NumberColumn(format="%.2f")     # bütün tutar sütunları kuruşlu (12.12.2026: karışık biçim)
        st.dataframe(goster, hide_index=True, width="stretch",
                     column_config={c: kurus for c in goster.columns if c not in ("Ay", "Öğrenci")} | {"Öğrenci": TAM})
        st.caption("Ödenecek KDV yaklaşığı = satış KDV − alış KDV + alışta tevkif edilen KDV.",
                   help="Tevkif edilen KDV satıcıya değil, 2 no'lu beyannameyle devlete ödenir. Alış KDV’si aynı kurumun alış faturalarındandır (reddedilen / "
                        "iptal faturalar hariç). Fark artıysa o ay ödenecek KDV doğar; eksiyse devreden KDV. Yalnız satış ya da alış faturası olan aylar "
                        "gösterilir.")

    with st.expander("Kalemler (tüm satış faturaları)"):
        kalemler = pd.DataFrame(hesapla(surum, "satis", "kalem_ozeti", birim))
        if not kalemler.empty:
            st.dataframe(kalemler.rename(columns={"kalem": "Kalem", "satir": "Satır", "fatura": "Fatura",
                                                  "tutar": "Tutar (KDV hariç)", "kdv": "KDV"}),
                         hide_index=True, column_config={"Tutar (KDV hariç)": PARA, "KDV": PARA})
        st.caption("Kalemleri belirleyen anahtar kelimeler “Ayarlar” sayfasından değiştirilebilir.",
                   help="Kayıt Ücreti’ndeki yeri: Eğitim → eğitim ücreti (bilgi); Yemek → yemek ücreti (bilgi); Kitap ve Kırtasiye → kitap-kırtasiye ücreti "
                        "(bilgi); Kıyafet, Servis, Yaz okulu → Diğer Gelirler.")

    with st.expander("Diğer Gelirler önerisi"):
        diger = pd.DataFrame(hesapla(surum, "satis", "diger_gelirler", birim, y))
        if "yilFarki" in diger:      # boş hücre “None” değil boş görünsün (12.12.2026)
            diger["yilFarki"] = [("" if pd.isna(v) else str(int(v))) for v in pd.to_numeric(diger["yilFarki"], errors="coerce")]
        st.dataframe(diger.rename(columns={"ad": "Gelir", "adet": "Adet", "fiyat": "Birim fiyat (KDV hariç)",
                                           "donem": "Dayandığı dönem", "tutar": "Toplam", "yilFarki": "Yıl farkı"}),
                     hide_index=True, column_config={"Birim fiyat (KDV hariç)": PARA, "Toplam": PARA, "Adet": TAM})
        st.caption("Hepsi öneridir; Kayıt Ücreti’nde değiştirilebilir.",
                   help="Yaz okulu: en son yaz; adet = Temmuz ve Ağustos aylık adetlerinin büyüğü, fiyat = yaz toplamı ÷ adet. Kıyafet: bu yılın Eylül’ünden "
                        "bugüne (veri yoksa geçen yıl), adet = satılan miktar. Servis: aylık tekrar eder; adet = en büyük aylık fatura adedi, fiyat = 10 aylık "
                        "tutar ÷ adet.")

    kontrol = hesapla(surum, "satis", "kontrol_edilecekler", birim)
    st.subheader("Kontrol edilecek satırlar")
    if kontrol.empty:
        st.success("Bütün satış satırları bir kaleme ayrıldı.")
    else:
        st.warning(f"{tl(kontrol['satir'].sum())} satır hiçbir kalemin anahtar kelimesine uymadı (“Diğer”). "
                   "Gerekirse “Ayarlar” sayfasında anahtar kelime ekleyin.")
        st.dataframe(kontrol.rename(columns={"mal_adi": "Mal / hizmet", "aciklama": "Açıklama", "satir": "Satır",
                                             "tutar": "Tutar", "ilk": "İlk", "son": "Son"}),
                     hide_index=True, width="stretch", column_config={"Tutar": PARA})
    with st.expander("Faturalardaki açıklama metinleri"):
        st.dataframe(hesapla(surum, "satis", "aciklama_metinleri", birim).rename(columns={
            "kalem": "Kalem", "mal_adi": "Mal / hizmet", "aciklama": "Açıklama", "egitim_yili": "Eğitim yılı",
            "satir": "Satır", "tutar": "Tutar", "ilk": "İlk", "son": "Son"}),
            hide_index=True, width="stretch", column_config={"Tutar": PARA})

    if "kayitucreti" in SAYFA:
        st.subheader("Kayıt Ücreti’ne aktar")
        st.page_link(SAYFA["kayitucreti"], label="Kayıt Ücreti çalışması sol menüdedir: Bütçe ve analiz › Kayıt Ücreti", icon=":material/calculate:")


def sayfa_kayit_ucreti(con, surum, durum, f):
    """Bütçe ve analiz › Kayıt Ücreti (istek 26.11.2026): Kayıt Ücreti Planlama çalışmasının kendi menü satırı. Hiç veri yüklenmeden
    boş çalışma indirilebilir; satış faturası olan kurum için fatura verisiyle hazırlanmış çalışma ve veri dosyası (JSON) da buradadır."""
    st.title("Kayıt Ücreti")
    # 26.11.2026: asıl yönerge katlanmasın (HTML ile verilir), asıl seçenek önde, boş çalışma altta
    st.markdown("<p style='margin:0 0 .4rem'><b>Dosyayı indirin, sonra İndirilenler klasöründe çift tıklayarak tarayıcıda açın.</b></p>",
                unsafe_allow_html=True)
    st.caption("Çalışma tarayıcıda **kurum başına ayrı** saklanır.",
               help="Bir kurumun dosyası açılınca o kurumun çalışması kaldığı yerden sürer; başka kurumun çalışması karışmaz. Sonuç ekranından indirilen "
                    "plan “Bütçe – Gerçekleşen” sayfasına yüklenir.")
    sablon = satis.sablon_oku()
    birimler = satis.planlama_birimleri(con)       # 17.12.2026: satışı olmayan şube de (alış faturası / personel verisi)

    def bos_calisma():
        st.caption("Hiç veri yüklemeden başlamak için.",
                   help="Öğrenci, personel, gider ve varsayımlar çalışmada elle girilir. Program verisi sonradan veri dosyasıyla (JSON) çalışmadaki “Program "
                        "verisini yükle” düğmesinden eklenebilir; elle girilenler ezilmez.")
        if sablon is None:
            st.warning(f"Kayıt Ücreti şablonu bulunamadı: `{satis.SABLON_YOLU}`.")
        else:
            st.download_button("⬇️ Boş Kayıt Ücreti çalışması (HTML)", lambda: sablon.encode("utf-8"), file_name="Kayit_Ucreti_Bos_Calisma.html",
                               mime="text/html", key="ku_bos", type="primary" if not birimler else "secondary")
    if not birimler:
        st.subheader("Boş çalışma")
        bos_calisma()
        st.info("Kurumun kestiği satış (öğrenci) faturaları yüklenince, seçilen kurumun giderleri, aylık dağılımı, öğrenci sayısı ve "
                "ücretleri hazır gelen çalışma da burada indirilebilir. Faturalar: Veri ve ayarlar › Fatura yükle.")
        return
    k1, k2 = st.columns([3, 1])
    varsayilan = birimler.index(f[0][0]) if len(f[0]) == 1 and f[0][0] in birimler else 0
    birim = k1.selectbox("Kurum / şube", birimler, index=varsayilan, key="ku_birim")
    y = k2.selectbox("Bütçe yılı", satis.butce_yillari(con, birim), key="ku_yil",
                     help="“Bu yıl” = Eylül (yıl−1) – Ağustos (yıl), “geçen yıl” bir önceki eğitim yılı.")
    kayit_ucretine_aktar(con, birim, y, sablon)
    with st.expander("Fatura verisi olmadan başlamak için (boş çalışma)"):
        bos_calisma()


def ufe_tufe_kutusu(con, anahtar):
    """MEB artış sınırı dayanağı: BTSO'dan son açıklanan ayın ÜFE / TÜFE on iki aylık ortalamaları (istek 26.11.2026).
    İnternete yalnız düğmeye basınca gidilir; değer Kayıt Ücreti'ne aktarılan veriye girer, planlamada öneri olarak uygulanır."""
    s = ufe_tufe.son(con)
    _ileti = st.session_state.pop(f"ufe_tufe_ileti|{anahtar}", None)      # güncelleme sonrası yenilenen sayfada
    if s:
        st.caption(f"**ÜFE / TÜFE (on iki aylık ortalamalara göre)** – {ufe_tufe.metin(s)} · kaynak: [{ufe_tufe.KAYNAK_ADI}]({ufe_tufe.ADRES}), "
                   f"{'.'.join(reversed(str(s.get('alindi') or '')[:10].split('-')))} alındı.",
                   help="MEB kayıt ücreti artış sınırının dayanağıdır; Aralık verisi açıklanınca (Ocak) kesinleşir.")
    else:
        st.caption("**ÜFE / TÜFE (on iki aylık ortalamalara göre)** henüz alınmadı. MEB kayıt ücreti artış sınırının dayanağıdır.")
    if st.button("🔄 ÜFE / TÜFE'yi BTSO'dan güncelle (internet gerekir)", key=f"ufe_tufe_guncelle|{anahtar}",
                 help="Bursa Ticaret ve Sanayi Odası'nın ÜFE / TÜFE sayfası okunur; dışarı hiçbir bilgi gönderilmez."):
        with st.spinner("BTSO sayfası okunuyor…"):
            try:
                s2 = ufe_tufe.guncelle(con)
            except ufe_tufe.UfeTufeHatasi as e:
                st.error(str(e))
            else:       # V.1.1.4: üstteki “henüz alınmadı” satırı da yenilensin
                st.session_state[f"ufe_tufe_ileti|{anahtar}"] = (f"Güncellendi: {ufe_tufe.metin(s2)}. Kayıt Ücreti dosyasını yeniden indirin; "
                                                                 "değer Varsayımlar'da önerilir.")
                st.rerun()
    if _ileti:
        st.success(_ileti)


def nobet_onerisi_ekle(veri, birim):
    """Nöbet çizelgesi → Kayıt Ücreti Planlama (09.12.2026): Kayıt / Eğitim modülü açıksa, bu bütçe birimine bağlı okulların bugün
    geçerli nöbet çizelgesinden öğretmen başına haftalık nöbet saati personel kişilerine "nobet" olarak eklenir (kısaltılmış adla eşlenir;
    beyannamede aynı kısaltmaya düşen kişilere eklenmez). Planlamada yalnız öneridir: Nöbet (Haftalık) hücresi boşsa kullanılır.
    Önbellekteki veri değiştirilmez (kopyası döner)."""
    if not MODUL_ACIK or not (veri.get("personel") or {}).get("kisiler"):
        return veri
    try:
        kc = kv.baglan()
        try:
            oneri = egs.eg.nobet_onerisi(kc, birim)
        finally:
            kc.close()
    except Exception:          # öneri isteğe bağlıdır; eğitim verisi okunamazsa aktarım nöbetsiz sürer
        return veri
    if not oneri:
        return veri
    sayi = {}
    for k in veri["personel"]["kisiler"]:
        sayi[k.get("ad")] = sayi.get(k.get("ad"), 0) + 1
    kisiler = [{**k, "nobet": oneri[k["ad"]]} if k.get("ad") in oneri and sayi[k["ad"]] == 1 else k for k in veri["personel"]["kisiler"]]
    return {**veri, "personel": {**veri["personel"], "kisiler": kisiler}}


def kayit_ucretine_aktar(con, birim, y, sablon):
    """Kayıt Ücreti Planlama'ya aktarım: fatura verisiyle hazır HTML ve veri dosyası (JSON)."""
    st.subheader("Fatura verisiyle hazırlanmış çalışma")
    ufe_tufe_kutusu(con, "aktar")
    st.caption(
        "Program verisi iki yolla kullanılır: (a) hazır Kayıt Ücreti dosyası, (b) veri dosyası (JSON).",
        help=f"İçeriği: Bütçe Tablosu’ndaki gider tablosu ve aylık dağılım (Bütçe Tablosu'nun çalışma yılı {y - 1}), satış KDV’sinin aylık dağılımı "
             "(391, yeterli veri varsa), Diğer Gelirler önerisi ve satış özeti. (a) Hazır Kayıt Ücreti dosyası bu verilerle açılır. (b) Veri dosyası "
             "mevcut bir Kayıt Ücreti çalışmasına “Program verisini yükle” düğmesiyle uygulanır; elle girdiğiniz değerler ezilmez.")
    # yük testi (26.11.2026): veri, veri sürümü değişmedikçe önbellekten; HTML / JSON yalnız tıklanınca üretilir
    veri = nobet_onerisi_ekle(hesapla(vt.veri_surumu(con), "satis", "fatura_verisi", birim, y), birim)
    if birim not in vt.birimler(con):
        st.warning("Bu kurumun alış faturası yüklenmemiş; gider tablosu (mizan) ve aylık dağılım boş gider.")
    if birim not in satis.birimler(con):
        st.info("Bu şubenin satış faturası yok: öğrenci sayıları ve ücretler çalışmada elle girilir; gider ve personel verisi dosyaya gelir.")
    satir_391 = any(d["kod"] == satis.KDV_KODU for d in veri["dagilim"])
    if not satir_391:
        st.caption("391 (Hesaplanan KDV) satırı üretilmedi: geçen yılın Eylül–Haziran’ının en az "
                   f"{satis.KDV_EN_AZ_AY} ayında eğitim faturası yok. Kayıt Ücreti varsayılanı (Eylül–Haziran eşit) "
                   "kullanır.")
    d1, d2 = st.columns(2)
    if sablon is None:
        d1.warning(f"Kayıt Ücreti şablonu bulunamadı: `{satis.SABLON_YOLU}`. Şablon bu klasöre konunca "
                   "hazır HTML dosyası indirilebilir; veri dosyası (JSON) şimdiden kullanılabilir.")
    else:
        if satis.YER_TUTUCU not in sablon:
            d1.warning("Şablon kullanılamadı: Şablonda <!--FATURA_VERISI--> yer tutucusu yok.")
        else:
            d1.download_button("⬇️ Kayıt Ücreti dosyası (HTML)", lambda: satis.html_e_gom(sablon, veri).encode("utf-8"), type="primary",
                               file_name=satis.dosya_adi(birim, y, "html"), mime="text/html", key="satis_html")
    # 17.12.2026: düğme ve dosya adı “Program verisi” (eski adlı Fatura_Verisi_*.json dosyaları da yüklenir – planlama dosya adına değil
    # içindeki türe bakar)
    d2.download_button("⬇️ Program verisi (JSON)", lambda: satis.json_metni(veri).encode("utf-8"),
                       file_name=satis.dosya_adi(birim, y, "json").replace("Kayit_Ucreti_", "Program_Verisi_"),
                       mime="application/json", key="satis_json",
                       help="Gider, mizan, aylık dağılım, satış (öğrenci ve ücret) ve personel; açık çalışmayı silmeden güncellemek için çalışmadaki veri yükle düğmesiyle kullanılır.")


# ==================================================================== ayarlar
def kullanici_rol_sekmesi(con):
    """Ayarlar › Kullanıcılar ve roller (istek 22.11.2026): kullanıcı tanımlama genel ayarlarda; rol seçilince yanında o rolün
    yapabildikleri görünür. Kullanıcı hesapları Okulist modülleri açıkken kullanılır."""
    if MODUL_ACIK and KULLANICI:
        _kc = kv.baglan()
        try:
            kys.kullanici_yonetimi(_kc)
        finally:
            _kc.close()
        return
    if not kys:            # Okulist Analiz açık kopyası: kullanıcı / rol bölümü yok (15.12.2026)
        st.info("Okulist Analiz'de kişiye özel kullanıcı hesabı ve rol yoktur; program açılışta giriş şifresiyle korunur "
                "(**Şifre ve yedek** sekmesi).")
        return
    st.info("Kişiye özel kullanıcı hesapları ve roller **Okulist modülleri** açıkken kullanılır (kayıt, muhasebe, eğitim ve ürün satışı "
            "bölümleriyle birlikte). Modülleri **“Şifre ve yedek”** sekmesinin altındaki **Okulist modülleri** bölümünden açtığınızda yönetici "
            "hesabı oluşturulur; diğer kullanıcıları ve rollerini bu sekmeden eklersiniz. Okulist Analiz tek başına kullanılırken yalnız giriş "
            "şifresi vardır.")
    st.markdown("**Roller ve yapabildikleri**")
    c = st.columns(2)
    for i, rol in enumerate(kv.ROLLER):
        with c[i % 2]:
            kys.rol_bilgisi(rol)


def sayfa_ayarlar(con, surum, durum, f):
    st.title("Ayarlar")
    st.caption("Kurumların sınıf, öğrenci ve personel sayıları “Kurum bilgileri” sayfasından girilir.")
    ao.modul_ayar_baglantilari("ayarlar")

    with st.container(key="ayar_sekmeleri"):     # “Şifre ve yedek” en sağda ve vurgulu (aşağıdaki biçim)
        # Kullanıcılar ve roller yalnız Okulist modülleriyle (düzey 1+) anlamlıdır; Okulist Analiz'de sekme yok
        _AYAR_SEKMELERI = ["Genel", "Kurallar", "Döviz kurları", "Görünüm", "İşlem günlüğü"] + (["Kullanıcılar ve roller"] if kys and modul.etkin_durum()["duzey"] >= 1 else []) \
            + ["Program güncelleme", "Şifre ve yedek"]
        _zorla = st.session_state.pop("ayar_sekme|zorla", None)       # başka sayfadan “şu sekmeyi aç” (ör. Üst pakete geç)
        if _zorla:
            st.session_state["ayar_sekme|n"] = st.session_state.get("ayar_sekme|n", 0) + 1
        _n = st.session_state.get("ayar_sekme|n", 0)
        sekme = arayuz.Sekmeler(_AYAR_SEKMELERI, anahtar="ayar_sekme" if not _n else f"ayar_sekme~{_n}", varsayilan=_zorla)
    st.markdown("<style>.st-key-ayar_sekmeleri [role='tablist'] { width: 100%; } "
                ".st-key-ayar_sekmeleri [role='tablist'] > [role='tab']:last-child { margin-left: auto; padding: 0 14px; "
                "border: 1.5px solid #d97706; border-radius: 8px 8px 0 0; background: #fff7ed; color: #9a3412; } "
                # seçiliyken koyu zemin + beyaz yazı: açık turuncu zemin seçili sekmenin lacivertini eziyor, yazı beyaz kalıp okunmuyordu
                # (14.12.2026)
                ".st-key-ayar_sekmeleri [role='tablist'] > [role='tab']:last-child[aria-selected='true'] { background: #9a3412; border-color: #9a3412; color: #ffffff; } "
                ".st-key-ayar_sekmeleri [role='tablist'] > [role='tab']:last-child[aria-selected='true'] p { color: #ffffff; }</style>",
                unsafe_allow_html=True)
    sekme.gec(_AYAR_SEKMELERI.index("Genel"))
    st.subheader("Hesap dönemi")
    st.caption("Dönem seçimleri ve Ana sayfadaki “Bu dönem” kartı bu ayara göre çalışır.",
               help="Harcama, firma, fatura ve kalem analizlerini etkiler. Kurumların hesap dönemi 1 Eylül – 31 Ağustos'tur. Demirbaş (VUK) sınırları, "
                    "kurlar ve vergi hesapları takvim yılına göre kalır.")
    secenekler = {b: f"{dn.AY_ADLARI[b - 1]} ({dn.aciklama(b)}{', takvim yılı' if b == 1 else ''})"
                  for b in range(1, 13)}
    yeni_bas = st.selectbox("Dönemin başladığı ay", list(secenekler), index=BAS_AY - 1,
                            format_func=secenekler.get, key="giris_hesap_donemi")
    if yeni_bas != BAS_AY and st.button("Hesap dönemini kaydet", type="primary"):
        vt.ayar_yaz(con, dn.AYAR_ANAHTARI, str(yeni_bas))
        vt.veri_degisti(con)
        st.rerun()

    st.subheader("Fatura dosyaları")
    st.caption("Fatura görüntüsü XML dosyasından, bulunduğu yerden okunur; program kopyasını tutmaz.",
               help="Dosyaları başka bir klasöre taşıdıysanız yeni klasörü yazın; program dosyaları adlarından bulur.")
    fk1, fk2 = st.columns([3, 1])
    klasor = fk1.text_input("Fatura klasörü (taşındıysa)", value=vt.ayar_oku(con, "fatura_klasoru") or "",
                            placeholder=r"Örnek: E:\Arşiv\e-Fatura XML", key="giris_fatura_klasoru", disabled=not YEREL_ERISIM,
                            help=None if YEREL_ERISIM else "Klasör yalnız programın kurulu olduğu bilgisayardan değiştirilir.")
    if fk2.button("Klasörü kaydet", key="fatura_klasoru_kaydet", disabled=not YEREL_ERISIM) and YEREL_ERISIM:
        yol = klasor.strip().strip('"')
        if yol and not Path(yol).is_dir():
            st.error("Bu klasör bulunamadı.")
        else:
            vt.ayar_yaz(con, "fatura_klasoru", yol)
            vt.veri_degisti(con)
            fatura_gorunum._klasor_dizini.cache_clear()
            st.success("Kaydedildi.")

    sekme.gec(_AYAR_SEKMELERI.index("Kurallar"))
    st.caption("Şubeler (şube tanımı, satış faturası serileri, firma kuralları) **Veri ve ayarlar › Kurum bilgileri › Şubeler** sekmesindedir.")

    st.subheader("Kapasite kuralları")
    st.caption("Hangi alt grubun hangi ölçüye göre karşılaştırılacağı.",
               help="Örnek: Akıllı Tahta & Ekran, sınıf × 1, 5 yıl → 30 sınıflı okulda 5 yıl içinde 30'dan fazla alım ikaz üretir. “personel” öğretmen + "
                    "idari/destek personelinin toplamıdır.")
    kurallar = pd.read_sql_query(
        "SELECT alt_grup AS 'Alt Grup', olcu AS 'Ölçü', katsayi AS 'Katsayı', omur AS 'Ömür (yıl)' "
        "FROM kapasite_kurallari", con)
    yeni_kural = st.data_editor(
        kurallar, hide_index=True, num_rows="dynamic", key="kapasite",
        column_config={
            "Alt Grup": st.column_config.SelectboxColumn(options=vt.tum_alt_gruplar(con), required=True),
            "Ölçü": st.column_config.SelectboxColumn(options=list(ikaz.OLCU_ADLARI), required=True),
            "Katsayı": arayuz.sayi_sutunu(ondalik=1, min_value=0.0),        # “1,0 / 0,5” (14.12.2026)
            "Ömür (yıl)": st.column_config.NumberColumn(min_value=1, step=1),
        })
    if st.button("Kapasite kurallarını kaydet"):
        con.execute("DELETE FROM kapasite_kurallari")
        con.executemany("INSERT OR REPLACE INTO kapasite_kurallari VALUES (?, ?, ?, ?)",
                        [tuple(r) for r in yeni_kural.dropna().itertuples(index=False)])
        vt.veri_degisti(con)
        st.success("Kaydedildi.")

    with st.expander("VUK md. 313 sınırları"):
        st.caption("Doğrudan gider yazılabilecek demirbaş birim maliyet sınırı (KDV hariç). Yeni yılın "
                   "sınırı açıklandığında satır ekleyin.")
        sinir = pd.read_sql_query("SELECT yil AS 'Yıl', sinir AS 'Sınır (TL)', dayanak AS 'Dayanak' "
                                  "FROM vuk_sinirlari ORDER BY yil", con)
        if st.session_state.get("sinir_ileti"):
            st.success(st.session_state.pop("sinir_ileti"))
        # Sınır (TL) metin hücre, kesin kural (14.12.2026)
        yeni_sinir, sinir_hata = arayuz.tutar_duzenle(sinir, ["Sınır (TL)"], hide_index=True, num_rows="dynamic",
                                                      key=f"sinir|{st.session_state.get('sinir_kusak', 0)}",
                                                      column_config={"Yıl": st.column_config.NumberColumn(format="%d")})
        esas_sec = {"takvim": "Fatura tarihinin takvim yılı", "donem": "Hesap döneminin başladığı yıl"}
        esas_simdi = (_sinir_t := demirbas.sinirlar(con)).esas
        # 27.11.2026: seçim değişince hemen kaydedilir; salt okunur kipte (İzleyici / şifresiz) kapalı
        salt = bool(st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR))
        esas = st.radio("Sınır hangi yıla göre seçilsin?", list(esas_sec), format_func=esas_sec.get, horizontal=True,
                        index=1 if esas_simdi == "donem" else 0, key="demirbas_esas", disabled=salt,
                        help="Özel hesap döneminde (ör. Eylül–Ağustos) Ocak–Ağustos alımlarına hangi yılın haddinin "
                             "uygulanacağı konusunda mali müşavirinizin görüşünü alın. “Hesap döneminin başladığı yıl” "
                             "seçilirse Ocak–Ağustos 2027 alımlarına 2026 sınırı uygulanır.")
        if _sinir_t.gecis:
            st.caption(f"{gun_ay_yil(_sinir_t.gecis)} gününe kadar yüklenmiş faturalarda takvim yılı uygulanır. Burada seçim yaparsanız seçtiğiniz kural bütün "
                       "faturalara uygulanır; kapalı aylar değişmez.")
        if not salt and esas != esas_simdi:
            vt.fis_kodlarini_sabitle(con)
            vt.gunluk(con, "VUK sınırının yılı", None, esas_sec[esas_simdi], esas_sec[esas], commit=False)
            vt.ayar_yaz(con, demirbas.ESAS_AYARI, esas)
            vt.veri_degisti(con)
            st.rerun()
        if st.button("Sınırları kaydet", disabled=bool(sinir_hata)):
            vt.fis_kodlarini_sabitle(con)
            eski_s = {y_: t_ for y_, t_ in con.execute("SELECT yil, sinir FROM vuk_sinirlari")}
            satir_s = [(int(r[0]), float(r[1]), r[2]) for r in yeni_sinir.dropna(subset=["Yıl", "Sınır (TL)"]).itertuples(index=False)]
            con.execute("DELETE FROM vuk_sinirlari")
            con.executemany("INSERT OR REPLACE INTO vuk_sinirlari VALUES (?, ?, ?)", satir_s)
            yeni_s, yaz_s = {y_: t_ for y_, t_, _ in satir_s}, lambda t_: None if t_ is None else f"{t_:,.2f} TL".translate(str.maketrans(",.", ".,"))
            for y_ in sorted(set(eski_s) | set(yeni_s)):
                if eski_s.get(y_) != yeni_s.get(y_):
                    vt.gunluk(con, "VUK md. 313 sınırı", str(y_), yaz_s(eski_s.get(y_)), yaz_s(yeni_s.get(y_)) or "silindi", commit=False)
            vt.veri_degisti(con)
            st.session_state["sinir_kusak"] = st.session_state.get("sinir_kusak", 0) + 1
            st.session_state["sinir_ileti"] = "Kaydedildi."
            st.rerun()

    with st.expander("Satış faturası kalemleri (anahtar kelimeler)"):
        st.caption(
            "Satış faturası satırları, mal adı ve açıklamasındaki kelimelere göre kalemlere ayrılır. Kelimeleri virgülle ayırın.",
            help="Türkçe harf ve büyük/küçük harf fark etmez; kelime başından aranır (“kitap” → “Kitapları”). Yukarıdan aşağı ilk eşleşen kalem geçerlidir; "
                 "bu yüzden “Okul Eğitim Ürünleri” (Kırtasiye) Eğitim’den önce tanınır. Temmuz–Ağustos tarihli eğitim faturaları ve Eylül’de “yaz” geçen ya "
                 "da eski eğitim yılı etiketli eğitim faturaları kendiliğinden Yaz okulu sayılır. Hiçbirine uymayan satır “Diğer” olur.")
        giris_aciklamasi(tablo=True)
        mevcut_k = satis.kelimeler(con)
        kelime_df = pd.DataFrame({"Kalem": satis.ARAMA_SIRASI,
                                  "Anahtar kelimeler": [", ".join(mevcut_k[k]) for k in satis.ARAMA_SIRASI]})
        yeni_k = st.data_editor(tablo_girisi(kelime_df, ["Kalem"]), hide_index=True, width="stretch",
                                disabled=["Kalem"], key="giris_satis_kelimeleri")
        sk1, sk2 = st.columns([1, 3])
        if sk1.button("Kelimeleri kaydet", key="giris_satis_kelime_kaydet"):
            n = satis.kelimeler_yaz(con, {r["Kalem"]: str(r["Anahtar kelimeler"] or "").split(",")
                                          for _, r in yeni_k.iterrows()})
            st.success(f"Kaydedildi; {n} satış satırının kalemi değişti.")
        if sk2.button("Varsayılan kelimelere dön", key="satis_kelime_sifirla",
                      disabled=mevcut_k == satis.VARSAYILAN_KELIMELER):
            satis.kelimeler_yaz(con, satis.VARSAYILAN_KELIMELER)
            st.session_state.pop("giris_satis_kelimeleri", None)
            st.rerun()

    with st.expander("İrsaliyeli fatura ifadeleri"):
        st.caption("Fatura notunda bu ifadelerden biri geçerse fatura “irsaliyeli” sayılır. Her satıra bir ifade yazın.",
                   help="İkazlar › Kendi kurallarım’da kullanılır. Türkçe harf ve büyük/küçük harf fark etmez. Değişiklik, faturalar klasörden bir kez daha "
                        "okutulunca uygulanır (not metni saklanmadığı için).")
        ifadeler = st.text_area("İfadeler", value="\n".join(vt.irsaliye_ifadeleri(con)), height=90,
                                key="giris_irsaliye_ifadeleri", label_visibility="collapsed")
        if st.button("İfadeleri kaydet", key="irsaliye_ifade_kaydet"):
            vt.ayar_yaz(con, "irsaliye_ifadeleri", "\n".join(x.strip() for x in ifadeler.splitlines() if x.strip()))
            vt.veri_degisti(con)
            st.success("Kaydedildi. Fatura klasörünü “Fatura yükle” sayfasından yeniden okutun.")

    sekme.gec(_AYAR_SEKMELERI.index("Döviz kurları"))
    st.subheader("Döviz kurları (TCMB)")
    usd, tarih = vt.guncel_usd(con)
    son = kurlar.son_kur_tarihi(con)
    adet = con.execute("SELECT COUNT(*) FROM kurlar WHERE usd_alis IS NOT NULL").fetchone()[0]
    st.caption(f"Kayıtlı {tl(adet)} günlük kur var; son ilan tarihi **{arayuz.tr_tarih(son) if son else '–'}**. Bugünkü değer "
               f"hesabında kullanılan USD alış: **{tl(usd, 4)} TL** ({arayuz.tr_tarih(tarih) if tarih else '–'}).")
    ufe_tufe_kutusu(con, "ayarlar")
    if st.button("Kurları güncelle (internet gerekir)"):
        with st.spinner("TCMB'den eksik günler indiriliyor…"):
            eklenen, hata = kurlar.guncelle(con)
            kurlar.faturalara_uygula(con)
            vt.veri_degisti(con)
        if hata:
            st.error(hata)
        else:
            st.success(f"{eklenen} günlük kur eklendi.")
            if kurlar.SON_KAPALI:
                st.warning(kurlar.kapali_iletisi())
            else:
                st.rerun()

    sekme.gec(_AYAR_SEKMELERI.index("Şifre ve yedek"))
    if KAYIT_ACIK and KULLANICI:        # kendi şifresi de burada (12.12.2026: “Şifremi değiştir” ile “Şifre ve yedek” bir arada)
        st.subheader("Şifremi değiştir")
        _kc = kv.baglan()
        try:
            kys.sifremi_degistir(_kc)
        finally:
            _kc.close()
    st.subheader("Giriş şifresi")
    var = vt.sifre_var(con)
    st.caption("Program her açılışta bu şifreyi sorar (Okulist Analiz'de zorunludur, kaldırılamaz). Buradan değiştirebilirsiniz.",
               help="Şifre programın ekranını korur; veri tabanı dosyası şifrelenmez. Bilgisayarın da parolayla (mümkünse disk şifrelemesiyle) korunması "
                    "gerekir. Şifreyi unutursanız “veri” klasörüne “sifre_sifirla.txt” adlı boş bir dosya koyup programı yeniden açın.")
    st.markdown(f"Durum: **{'şifre var' if var else 'şifre yok'}**")
    with st.form("sifre_formu", clear_on_submit=True):
        s1, s2, s3 = st.columns(3)
        eski = s1.text_input("Mevcut şifre", type="password", disabled=not var, key="giris_sifre_eski", autocomplete="current-password")
        yeni1 = s2.text_input(f"Yeni şifre (en az {vt.SIFRE_EN_AZ} karakter)", type="password", key="giris_sifre_yeni1", autocomplete="new-password")
        yeni2 = s3.text_input("Yeni şifre (tekrar)", type="password", key="giris_sifre_yeni2", autocomplete="new-password")
        kaydet_s = st.form_submit_button("Şifreyi kaydet", type="primary")     # “Şifreyi kaldır” yok (Okulist 14.12.2026)
    if kaydet_s:
        _red = vt.sifre_dene(con, eski, getattr(st.context, "ip_address", None) or "yerel") if var else None
        if _red:
            time.sleep(1.5)
            st.error("Mevcut şifre yanlış." if _red == "Şifre yanlış." else _red)
        elif yeni1 != yeni2:
            st.error(ao.sifre_farki(yeni1, yeni2))
        elif len(yeni1) < vt.SIFRE_EN_AZ:
            st.error(f"Şifre en az {vt.SIFRE_EN_AZ} karakter olmalı.")
        elif vt.kolay_sifre_iletisi(yeni1):
            st.error(vt.kolay_sifre_iletisi(yeni1))
        else:
            vt.sifre_ayarla(con, yeni1)
            st.session_state["giris_tamam"] = True      # şifreyi koyan kişinin oturumu açık kalır
            st.session_state["sifre_sonuc"] = "Giriş şifresi kaydedildi. Program bir sonraki açılışta şifre soracak."
            st.rerun()
    if "sifre_sonuc" in st.session_state:
        st.success(st.session_state.pop("sifre_sonuc"))

    st.subheader("Yedekleme")
    st.caption(
        f"Girdiğiniz bilgiler her değişiklikte kendiliğinden yedeklenir (günde bir dosya, son {vt.YEDEK_SAKLAMA} gün): `{vt.YEDEK_KLASORU}`.",
        help="Faturalar XML dosyalarından her zaman yeniden okunabilir. Yeri doldurulamayan, sizin girdiğiniz bilgilerdir: kurum bilgileri, grup "
             "düzeltmeleri, ikaz notları, şube düzeltmeleri, kapasite kuralları ve VUK sınırları. Yedeği ayrıca indirip başka bir yerde (USB bellek, "
             "e-posta) saklamanız önerilir."
    )
    import json

    def guncel_yedek():
        # tıklanınca, ayrı iş parçacığında ve kendi bağlantısıyla üretilir; her çizimde bütün tablolar okunmaz (27.11.2026)
        c = vt.baglan()
        try:
            return json.dumps(vt.kullanici_verisi(c), ensure_ascii=False, indent=1).encode("utf-8")
        finally:
            c.close()
    y1, y2 = st.columns([1, 2])
    y1.download_button("⬇️ Yedeği indir", guncel_yedek,
                       file_name=f"okulist_yedek_{date.today():%Y%m%d}.json",
                       mime="application/json", key="yedek_indir")
    dosyalar = vt.yedekler()
    y2.caption("Otomatik yedekler: " + (", ".join(vt.yedek_adi(p) for p in dosyalar[:7])
                                        + (" …" if len(dosyalar) > 7 else "") if dosyalar
                                        else "henüz yok (elle girilmiş bilgi olunca oluşur)."))
    if st.session_state.get("_yedek_notu"):
        st.warning("Yedek geri yüklendi. " + arayuz.md_kacis(st.session_state["_yedek_notu"]))
    with st.expander("Yedekten geri yükle"):
        st.caption("Seçtiğiniz yedekteki bilgiler şu anki elle girilmiş bilgilerin **yerine geçer**. "
                   "Faturalara dokunulmaz.")
        secenekler = {vt.yedek_adi(p): p for p in dosyalar}
        kaynak = st.radio("Kaynak", ["Otomatik yedek", "Dosya yükle"], horizontal=True, key="yedek_kaynak")
        icerik = None
        if kaynak == "Otomatik yedek":
            if secenekler:
                secim = st.selectbox("Tarih", list(secenekler), key="yedek_tarih")
                icerik = secenekler[secim].read_text(encoding="utf-8")
            else:
                st.info("Otomatik yedek yok.")
        else:
            yuklenen = st.file_uploader("Yedek dosyası (.json)", type=["json"], key="yedek_dosya")
            if yuklenen:
                try:
                    icerik = yuklenen.getvalue().decode("utf-8-sig")
                except UnicodeDecodeError:
                    st.error("Bu dosya okunamadı: Okulist yedeği (.json) değil ya da bozuk.")
        onay = st.checkbox("Eminim, şu anki bilgilerin yerine geçsin", key="yedek_onay")
        _ky_uyari = vt.geri_yukleme_uyarisi()
        if _ky_uyari:
            st.warning(_ky_uyari)
            onay = st.checkbox("Kapalı ayların yedekteki hâline döneceğini biliyorum", key="yedek_onay_kapali") and onay
        if not YONETIM_YETKISI():
            st.caption(":material/lock: Okulist modülleri açıkken yedekten geri yüklemeyi yalnız Yönetici yapar.")
        if st.button("Geri yükle", disabled=not (icerik and onay and YONETIM_YETKISI()), key="yedek_geri"):
            try:
                try:
                    _yedek = json.loads(icerik)
                except ValueError:
                    _yedek = None
                if not isinstance(_yedek, dict):
                    raise ValueError("dosya Okulist yedeği (.json) değil ya da bozuk. Şu anki bilgiler değişmedi.")
                st.session_state["_yedek_notu"] = vt.geri_yukle(con, _yedek, kapali_onay=bool(_ky_uyari))
            except ValueError as e:
                st.error(f"Geri yüklenemedi: {e}")
            except (KeyError, TypeError, AttributeError, IndexError):
                st.error("Geri yüklenemedi: yedek dosyası eksik ya da bozuk. Şu anki bilgiler değişmedi.")
            else:
                st.success("Yedek geri yüklendi.")
                st.rerun()

    st.subheader("Girilen bilgileri sil")
    st.caption(
        "Programa elle girdiğiniz bilgileri siler; faturalara ve XML dosyalarınıza dokunmaz.",
        help="Faturaları silmek için “Fatura yükle” sayfasının altındaki bölümü kullanın. Silmeden önce o anki durum yedek klasörüne ayrı bir dosya "
             "olarak yazılır; yukarıdaki “Yedekten geri yükle” ile geri alabilirsiniz."
    )
    mevcut = {
        "kurum": con.execute("SELECT COUNT(*) FROM kurum_bilgileri").fetchone()[0],
        "gruplar": con.execute(
            "SELECT (SELECT COUNT(*) FROM kalem_gruplari) + (SELECT COUNT(*) FROM ek_gruplar) + "
            "(SELECT COUNT(*) FROM butce_esleme) + "
            "(SELECT COUNT(*) FROM saticilar WHERE elle_grup IS NOT NULL AND elle_grup <> '')").fetchone()[0],
        "ikazlar": con.execute("SELECT (SELECT COUNT(*) FROM ikaz_durum) + (SELECT COUNT(*) FROM fatura_durum)").fetchone()[0],
    }
    s1, s2 = st.columns(2)
    sil_kurum = s1.checkbox(f"Kurum bilgileri ({mevcut['kurum']} kayıt)", value=True, key="sil_kurum")
    sil_grup = s1.checkbox(f"Grup düzeltmeleri, eklenen gruplar ve bütçe hesap kodu eşlemesi "
                           f"({mevcut['gruplar']} kayıt)",
                           value=True, key="sil_grup")
    sil_ikaz = s2.checkbox(f"İkaz durumları, notları ve reddedilen fatura işaretleri ({mevcut['ikazlar']} kayıt)",
                           value=True, key="sil_ikaz")
    sil_kural = s2.checkbox("Kapasite kuralları, VUK sınırları ve satış anahtar kelimelerini varsayılana döndür",
                            key="sil_kural")
    sil_onay = st.checkbox("Eminim, seçtiklerim silinsin", key="sil_onay")
    if not YONETIM_YETKISI():
        st.caption(":material/lock: Okulist modülleri açıkken girilen bilgileri yalnız Yönetici siler.")
    if st.button("Seçilenleri sil", disabled=not (sil_onay and (sil_kurum or sil_grup or sil_ikaz or sil_kural) and YONETIM_YETKISI()),
                 key="sil_dugme"):
        silinen, yedek = vt.girilenleri_sil(con, sil_kurum, sil_grup, sil_ikaz, sil_kural)
        # Formlarda ekranda kalmış eski değerler de temizlensin
        for anahtar in [k for k in st.session_state if str(k).startswith(("giris_", "sil_"))]:
            del st.session_state[anahtar]
        st.session_state.pop("kurum_kaydedildi", None)
        st.session_state["silme_sonucu"] = (
            "Silindi: " + ", ".join(f"{ad} ({n})" for ad, n in silinen.items()) + "."
            + (f" Silme öncesi yedek: {vt.yedek_adi(yedek)}." if yedek else ""))
        st.rerun()
    if "silme_sonucu" in st.session_state:
        st.success(st.session_state.pop("silme_sonucu"))

    st.divider()
    if kys:                 # açık kopyada modül anahtarı bölümü yok (açılacak bölüm dosyası yok)
        kys.modulu_ac_bolumu(con)

    sekme.gec(_AYAR_SEKMELERI.index("Görünüm"))
    gorunum_bolumu(con)
    sekme.gec(_AYAR_SEKMELERI.index("İşlem günlüğü"))
    st.subheader("İşlem günlüğü")
    st.caption("Analizleri değiştiren elle işlemlerin kaydı. Günlük silinemez; yedekten geri yüklemeyle değişmez.",
               help="Kayda girenler: fatura durumu (reddedildi / iptal), şube ve grup değişiklikleri, analiz dışı bırakma, bütçe hesap kodu eşlemesi, "
                    "beyanname silme ve beyannamede görünmeyen ödemeler, ikaz durumu, deftere kayıt işareti, yedekten geri yükleme, silme ve şifre işlemleri. Kullanıcı, Windows oturum adıdır.")
    gl = vt.gunluk_oku(con)
    if gl.empty:
        st.info("Henüz kayıtlı işlem yok.")
    else:
        _gl = lambda t: t.assign(zaman=pd.to_datetime(t["zaman"].str[:19].str.replace("T", " "), errors="coerce")).rename(columns={      # gerçek tarih (sıralama, Excel)
            "zaman": "Zaman", "kullanici": "Kullanıcı", "islem": "İşlem", "hedef": "Neye", "onceki": "Önceki", "yeni": "Yeni"})
        _n = vt.gunluk_sayisi(con)
        if _n > len(gl):
            st.info(f"Son {tl(len(gl))} satır gösteriliyor (toplam {tl(_n)}) – tamamı için Excel olarak indirin.")
        st.dataframe(_gl(gl), hide_index=True, width="stretch", height=460)
        excel_dugmesi({"İşlem günlüğü": _gl(vt.gunluk_oku(con, None)) if _n > len(gl) else _gl(gl)}, "islem_gunlugu", "gunluk_excel")
    if "Kullanıcılar ve roller" in _AYAR_SEKMELERI:
        sekme.gec(_AYAR_SEKMELERI.index("Kullanıcılar ve roller"))
        kullanici_rol_sekmesi(con)
    sekme.gec(_AYAR_SEKMELERI.index("Program güncelleme"))
    guncelleme_bolumu(con)
    lisans.okuma_bolumu(st, con, modul.etkin_durum()["duzey"])      # lisans metni (14.12.2026): yalnız metni olan düzeyde
    sekme.bitir()


def guncelleme_bolumu(con):
    """Ayarlar › Program güncelleme (istek 26.11.2026): mevcut veriler bozulmadan yeni sürüme yükseltme (guncelleme.py)."""
    st.subheader("Program güncelleme")
    import surum_haberi as _sh
    if _sh.haber_duzeyi(modul.etkin_durum()) <= _sh.EN_UST_DUZEY:
        _ac = st.checkbox("Yeni sürümü açılışta denetle", value=_sh.acik_mi(con), key="sh_acik",
                          disabled=ANALIZ_SALT_OKUNUR or (KAYIT_ACIK and not kv.izin(KULLANICI, "yonetim")),
                          help="Program açılınca günde en çok bir kez GitHub'daki son Okulist sürümüne bakar; yeni sürüm varsa ana sayfada "
                               "haber verir. Yalnız okur, hiçbir bilgi göndermez; bağlantı yoksa sessizce geçer.")
        if _ac != _sh.acik_mi(con):
            _sh.acik_yaz(con, _ac)
    st.caption(f"Kurulu sürüm: **{vt.PROGRAM_SURUMU}**. Güncelleme paketi yalnız program dosyalarını içerir; verilerinize dokunmaz.",
               help="Paket burada denetlenip hazırlanır; program kapatılıp açılırken kurulur. Önce bütün verilerin (veri klasörü) kopyası "
                    "alınır, değişen program dosyalarının eski hâli saklanır; sorun olursa program eski sürümle açılır. Veri tabanı yapısı değiştiyse yeni "
                    "sürüm ilk açılışta veriyi adım adım, kaybetmeden yükseltir.")
    import surum_notlari as _sn
    # V.1.1.4: önceki kurulu sürümden sonraki bütün sürümlerin notları; kurulu paketin düzeyine göre süzülür
    try:
        _ont = _sn.onceki_kurulu(con, _surum_notu_surumu())
    except Exception:
        _ont = ""
    _liste = _sn.aradaki_notlar(_surum_notu_surumu(), _ont, duzey=_not_duzeyi())
    if _liste:
        with st.expander((f"{gn.surum_goster(_liste[-1][0])} – {gn.surum_goster(_surum_notu_surumu())} arasında gelen değişiklikler" if len(_liste) > 1
                          else f"{gn.surum_goster(_liste[0][0])} ile gelen değişiklikler")):
            st.markdown(surum_notlari_metni(_liste))
    sonuc = gn.son_sonuc(vt.VERI_KLASORU)
    if sonuc:
        zaman = arayuz.tr_zaman(sonuc.get("zaman", ""))
        (st.success if sonuc.get("durum") == "tamam" else st.error)(f"Son işlem ({zaman}): {sonuc.get('mesaj', '')}")
    yetkili = YEREL_ERISIM and (not KAYIT_ACIK or kv.izin(KULLANICI, "yonetim"))
    if not yetkili:
        st.info("Güncelleme yalnız programın kurulu olduğu bilgisayarda" + (" ve yönetici rolüyle" if KAYIT_ACIK else "") + " yapılır.")
        return
    bek = gn.bekleyen()
    if bek:
        st.warning(f"**Kurulmayı bekleyen güncelleme: {vt.PROGRAM_SURUMU} → {gn.surum_goster(bek['surum'])}.** Programı kapatıp yeniden açın"
                   + (" (ağ kipinde sunucu penceresini kapatıp “Sunucu Başlat” kısayoluyla yeniden başlatın)" if st.get_option("server.address") == "0.0.0.0" else "")
                   + "; açılırken önce verilerin kopyası alınır, sonra güncelleme kurulur.")
        if st.button("Bekleyen güncellemeyi iptal et", key="gn_iptal"):
            gn.bekleyeni_iptal()
            st.rerun()
    paket = st.file_uploader(("Güncelleme paketi (Okulist_Guncelleme_V<sürüm>.zip)" if gn.kurulu_duzey() < 3 else "Güncelleme paketi (Okulist_Tam_Guncelleme_V<sürüm>.zip)"), type=["zip"], key="gn_paket",
                             help=("Okulist Analiz, Kayıt ve Kampüs aynı paketle güncellenir; bölümleri modül "
                                   "anahtarı açar. Okulist Tam'ın (Muhasebe) paketi ayrıca verilir." if gn.kurulu_duzey() < 3 else
                                   "Bu bilgisayarda Okulist Tam kurulu: Okulist Tam paketini seçin. "
                                   "Muhasebe bölümlerini içermeyen paket, yalnız modül anahtarınız Okulist Kayıt ya da Kampüs anahtarıysa kurulur."))
    if paket is not None and st.button("Paketi denetle ve kuruluma hazırla", type="primary", key="gn_hazirla"):
        try:
            _onceki_duzey = gn.kurulu_duzey()
            m = gn.hazirla(paket, veri=vt.VERI_KLASORU)
        except gn.GuncellemeHatasi as e:
            st.error(str(e))
        except Exception:                    # beklenmeyen okuma hatası: İngilizce döküm gösterilmez (15.12.2026)
            st.error(gn.BOZUK_PAKET_ILETISI)
        else:
            vt.gunluk(con, "Güncelleme hazırlandı", f"{vt.PROGRAM_SURUMU} → {gn.surum_goster(m['surum'])}", None, None)
            st.success(f"Paket denetlendi ({len(m['dosyalar'])} dosya, bütünlük tamam): {vt.PROGRAM_SURUMU} → {gn.surum_goster(m['surum'])}. "
                       "Kurulum için programı kapatıp yeniden açın.")
            if gn.paket_duzeyi(m) < _onceki_duzey:
                st.warning(f"Bu paket {gn.URUN_ADLARI[gn.paket_duzeyi(m)]} paketidir (modül anahtarınız da bu ürünün). Kurulunca pakette bulunmayan "
                           "bölümlerin program dosyaları kaldırılır; o bölümlerde girilmiş bilgiler silinmez, kapalı aylar kapalı kalır. Vazgeçmek için "
                           "programı kapatmadan bekleyen güncellemeyi iptal edin.")
            if m.get("notlar"):
                st.text(str(m["notlar"])[:2000])
    st.divider()
    st.markdown("**Önceki sürüme dön**")
    olur, aciklama, _ = gn.geri_al_durumu(veri=vt.VERI_KLASORU)
    st.caption(aciklama)
    if olur:
        onay = st.checkbox("Önceki sürüme dönmek istiyorum (program kapatılıp açılınca uygulanır; önce verilerin kopyası alınır)",
                           key="gn_geri_onay")
        if st.button("Önceki sürüme dön", disabled=not onay, key="gn_geri"):
            try:
                gn.geri_al_iste(veri=vt.VERI_KLASORU)
            except gn.GuncellemeHatasi as e:
                st.error(str(e))
            else:
                vt.gunluk(con, "Önceki sürüme dönüş istendi", vt.PROGRAM_SURUMU, None, None)
                st.success("Programı kapatıp yeniden açın; önceki sürüm kurulacak.")
    yedekler = gn.veri_yedekleri(vt.VERI_KLASORU)
    if yedekler:
        st.divider()
        st.markdown("**Güncelleme öncesi veri kopyaları** (son 3)")
        st.caption(f"Klasör: {vt.VERI_KLASORU / gn.YEDEK_KLASORU}.",
                   help="Her güncellemeden ve önceki sürüme dönüşten önce bütün veritabanları ve belge klasörleri buraya kopyalanır. Günlük yedeğin yerini "
                        "tutmaz; günlük yedek “Şifre ve yedek”" + (" / Kayıt ayarları'ndadır." if modul.etkin_durum()["duzey"] >= 1 else " sekmesindedir."))
        st.dataframe(pd.DataFrame([{"Kopya": p.name, "Boyut (MB)": round(gn._boyut(p) / 1048576, 1)} for p in yedekler]),
                     hide_index=True)


def gorunum_bolumu(con):
    """Ayarlar > Görünüm: arka plan deseni / kendi görseli ve görünürlüğü."""
    st.subheader("Görünüm", anchor="gorunum")
    tema.secim_kutusu(KULLANICI if KAYIT_ACIK else None)
    if OKUL_YILI:
        st.info("Okul Yılı görünümünde zemin düzdür; aşağıdaki arka plan seçimi yalnız Açık ve Koyu görünümde görünür.")
    st.caption("Sayfaların arkasındaki desen ya da görsel. Seçim hemen uygulanır.",
               help="İçerik beyaz bir sayfanın üstündedir. Belirginlik arka planın ne kadar koyu olacağını, saydamlık sayfanın arkasını ne kadar "
                    "göstereceğini ayarlar. Seçim yedeğe girer; kendi görseliniz girmez (yalnız bu bilgisayarda, “veri\\gorunum” klasöründe durur).")
    kendi_var = gorunum.kendi_gorsel_yolu().exists()
    secenekler = [k for k in gorunum.DESEN_ADLARI if (k != gorunum.KENDI or kendi_var)
                  and (k not in gorunum.HAZIR_GORSELLER or gorunum.HAZIR_GORSELLER[k].exists())]

    genel, modul_ = gorunum.ayarlar(con), gorunum.ayarlar(con, modul=True)
    # 27.11.2026: seçim kutusu / kaydırıcılar değişince hemen kaydeder; salt okunur kipte kapalı
    salt = bool(st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR))
    st.markdown(f"<style>{gorunum.kutu_css([('g', genel['desen'], genel['yogunluk']), ('m', modul_['desen'], modul_['yogunluk'])])}</style>",
                unsafe_allow_html=True)

    def kutu_sec(desen, modul, anahtar):          # önizleme kutucuğuna tıklanınca: seçim kaydedilir, liste de güncellenir
        c = vt.baglan()
        try:
            gorunum.kaydet(c, desen, modul=modul)
        finally:
            c.close()
        st.session_state[anahtar] = desen

    def secim(modul):
        on = "gorunum_modul_" if modul else "gorunum_"
        mevcut = modul_ if modul else genel
        st.caption("Bir kutucuğa tıklayarak seçin.")
        sutunlar = st.columns(len(secenekler))
        for sutun, anahtar in zip(sutunlar, secenekler):
            with sutun:
                st.button(gorunum.DESEN_ADLARI[anahtar], key=gorunum.kutu_anahtari("m" if modul else "g", anahtar), width="stretch",
                          help=gorunum.DESEN_ADLARI[anahtar] + (" (seçili)" if anahtar == mevcut["desen"] else ""),
                          on_click=kutu_sec, args=(anahtar, modul, on + "desen"))
                st.markdown(f'<div style="font-size:.75rem;color:{tema.renk("#5b6470", "#a9b4c2")};text-align:center;margin-top:-.4rem;'
                            f'{"font-weight:700;color:" + tema.renk(gorunum.LACIVERT, "#9cc3e8") if anahtar == mevcut["desen"] else ""}">'
                            f'{gorunum.DESEN_ADLARI[anahtar]}</div>', unsafe_allow_html=True)
        k1, k2 = st.columns([2, 3])
        if st.session_state.get(on + "desen") not in secenekler:
            st.session_state[on + "desen"] = mevcut["desen"] if mevcut["desen"] in secenekler else secenekler[0]
        desen = k1.selectbox("Arka plan", secenekler, format_func=gorunum.DESEN_ADLARI.get, key=on + "desen", disabled=salt)
        yogunluk = k2.slider("Arka planın belirginliği (%)", gorunum.EN_AZ_YOGUNLUK, gorunum.EN_COK_YOGUNLUK,
                             value=mevcut["yogunluk"], step=1, key=on + "yogunluk",
                             disabled=salt or desen == gorunum.YOK,
                             help="Desenin ya da görselin kendisinin ne kadar koyu görüneceği.")
        saydamlik = st.slider("Çalışma sayfasının saydamlığı (%)", gorunum.EN_AZ_SAYDAMLIK, gorunum.EN_COK_SAYDAMLIK,
                              value=mevcut["saydamlik"], step=5, key=on + "saydamlik", disabled=salt or desen == gorunum.YOK,
                              help="İçeriğin durduğu beyaz sayfa ne kadar saydam olsun? 0: arka plan yalnız kenarlarda görünür. "
                                   "Arttıkça arka plan yazıların arkasından da görünür; tablolar ve kutular beyaz kalır. "
                                   "Okumak zorlaşırsa azaltın.")
        if salt:
            return
        if desen != mevcut["desen"] or (desen != gorunum.YOK and (yogunluk != mevcut["yogunluk"] or saydamlik != mevcut["saydamlik"])):
            gorunum.kaydet(con, desen, yogunluk, saydamlik, modul=modul)
            st.rerun()

    if KAYIT_ACIK:
        st.markdown("**Okulist modülleri açıkken** (şu an kullanılan; giriş ekranı dahil)")
        secim(True)
        with st.expander("Okulist Analiz'de (modüller kapalıyken) kullanılan arka plan"):
            secim(False)
    else:
        secim(False)
        if kys and modul.etkin_durum()["duzey"] >= 1:       # düzey 0'da (Okulist Analiz) modül arka planı anılmaz (15.12.2026)
            with st.expander("Okulist modülleri açıkken kullanılacak arka plan"):
                secim(True)

    with st.expander("Kendi görselimi kullan"):
        st.caption(f"PNG, JPG ya da WEBP; en çok {gorunum.EN_BUYUK_BAYT // (1024 * 1024)} MB. Görsel "
                   f"{gorunum.KENDI_EN_BUYUK_KENAR} piksele küçültülüp bu bilgisayarda saklanır, hiçbir yere "
                   "gönderilmez. Açık renkli, sade bir görsel en iyi sonucu verir.")
        yuklenen = st.file_uploader("Görsel", type=gorunum.KENDI_TURLER, key="gorunum_dosya",
                                    label_visibility="collapsed")
        g1, g2 = st.columns([1, 2])
        if g1.button("Görseli kullan", type="primary", disabled=yuklenen is None, key="gorunum_kullan"):
            try:
                gorunum.kendi_gorsel_kaydet(yuklenen.getvalue())
            except ValueError as e:
                st.error(str(e))
            else:
                gorunum.kaydet(con, gorunum.KENDI)
                st.session_state.pop("gorunum_desen", None)
                st.rerun()
        if kendi_var and g2.button("Kendi görselimi kaldır", key="gorunum_kaldir"):
            gorunum.kendi_gorsel_sil()
            for m_, a_ in ((False, genel), (True, modul_)):       # iki ayardan (modüller kapalı / açık) bu görseli kullanan varsayılana döner
                if a_["desen"] == gorunum.KENDI:
                    gorunum.kaydet(con, gorunum.MODUL_VARSAYILAN["desen"] if m_ else gorunum.VARSAYILAN_DESEN, modul=m_)
            for a_ in ("gorunum_desen", "gorunum_modul_desen"):
                st.session_state.pop(a_, None)
            st.rerun()


# ================================================================ ana sayfa
AY_TAM = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
          "Kasım", "Aralık"]


@st.cache_data(show_spinner=False, max_entries=20)
def butce_karti(surum, birimler, bugun):
    """Ana sayfa: içinde bulunulan dönemin planına göre gider durumu (plan yoksa None)."""
    con = vt.baglan()
    try:
        return butce_takip.ana_sayfa_ozeti(con, birimler, bugun)
    finally:
        con.close()


def gun_ay_yil(t):
    """'2026-11-13...' -> '13.11.2026'"""
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if t else "-"


@st.cache_data(show_spinner=False, max_entries=50)
def ogrenci_sayisi(surum, birimler):
    """Satış faturalarından öğrenci: her kurumun son tam ayındaki eğitim faturası adedi (satis.ogrenci_ozeti)."""
    con = vt.baglan()
    try:
        y = satis.varsayilan_butce_yili()
        ozetler = [hesapla(surum, "satis", "ogrenci_ozeti", b, y) for b in birimler]
    finally:
        con.close()
    aylar = sorted({o["ogrenciAy"] for o in ozetler if o["ogrenciAy"]})
    return sum(o["ogrenci"] for o in ozetler), aylar


def gruplanmamis_payi(con, birimler, bas, son):
    """Verilen aralıktaki harcamanın yüzde kaçı “Gruplanmamış”."""
    k, p = (f" AND birim IN ({','.join('?' * len(birimler))})", list(birimler)) if birimler else ("", [])
    toplam, bos = con.execute("SELECT SUM(ABS(tl_net_tutar)), SUM(CASE WHEN grup = ? THEN ABS(tl_net_tutar) ELSE 0 END) FROM satirlar "
                              "WHERE analiz = 1 AND tarih BETWEEN ? AND ?" + k, [g.GRUPSUZ, str(bas)[:10], str(son)[:10], *p]).fetchone()
    return 100 * (bos or 0) / toplam if toplam else 0


def acik_ikazlar(surum, f):
    """İkazlar sayfasıyla aynı hesap (aynı önbellek): açık (yüksek ve orta) ikaz ve açık mükerrer şüphesi sayısı.
    Açılışı hızlandırmak için iki sayı veri tabanında da saklanır: veri, gün ve ikaz kuralları (ikaz.py) değişmedikçe
    program yeniden açıldığında bütün ikazlar baştan hesaplanmaz. İkazlar sayfası her zaman tam hesabı yapar."""
    import json
    anahtar = f"yo|{surum}|{f[0]}|{date.today().isoformat()}|{int(Path(ikaz.__file__).stat().st_mtime)}"
    bag = vt.baglan()
    try:
        try:
            sakli = json.loads(vt.ayar_oku(bag, "ikaz_sayisi_onbellek", "") or "{}")
        except ValueError:
            sakli = {}
        if sakli.get("anahtar") == anahtar:
            return int(sakli["acik"]), int(sakli["mukerrer"])
        tablo = hesapla(surum, "ikaz", "hepsi", (f[0], "TL", None))
        if tablo.empty:
            sonuc = (0, 0)
        else:
            acik = tablo[(tablo["durum"] == "Açık") & (tablo["siddet"] >= ikaz.TURUNCU)]
            sonuc = (len(acik), int((acik["tur"] == "mukerrer").sum()))
        try:
            vt.ayar_yaz(bag, "ikaz_sayisi_onbellek", json.dumps({"anahtar": anahtar, "acik": sonuc[0], "mukerrer": sonuc[1]}))
            bag.commit()
        except Exception:            # salt-okunur ya da kilitli veritabanında saklanamazsa sayı yine döner
            pass
        return sonuc
    finally:
        bag.close()


def surum_notu_metni(n):
    """Sürüm notunun Markdown metni (Eklenenler / Değişenler / Kaldırılanlar)."""
    import surum_notlari as sn
    parca = []
    for k, ad in sn.BOLUMLER:
        if n.get(k):
            parca.append(f"**{ad}**\n" + "\n".join(f"- {x}" for x in n[k]))
    return "\n\n".join(parca)


def _surum_notu_surumu():
    # MAB_SURUM_NOTU_TESTI: yalnız testlerde kurulu sürümün yerine geçer (surum.txt geliştirme klasöründe yoktur)
    return modul.sinama("MAB_SURUM_NOTU_TESTI") or vt.PROGRAM_SURUMU


def surum_haberi_kutusu(con):
    """Analiz, Kayıt, Kampüs: GitHub'da yeni sürüm yayımlandıysa tek kutu (kararlar 19.12 ve 26.12.2026); denetim arka planda, günde bir
    kez. Çok kullanıcılı kurulumda kutuyu yalnız güncellemeyi kurabilen yönetici görür (“Kapat” herkes için kapatır)."""
    import surum_haberi as sh
    duzey, kurulu = sh.haber_duzeyi(modul.etkin_durum()), _surum_notu_surumu()
    if duzey > sh.EN_UST_DUZEY:
        return
    if not st.session_state.get("_surum_haberi_bakildi"):
        st.session_state["_surum_haberi_bakildi"] = True
        sh.arka_planda(kurulu, duzey)
    if duzey and (SIFRESIZ_ANALIZ or (KAYIT_ACIK and not kv.izin(KULLANICI, "yonetim"))):
        return
    b = sh.gosterilecek(con, kurulu, duzey)
    if not b:
        return
    with st.container(border=True):
        st.markdown(f"#### ⬆️ Okulist V.{b['surum']} yayımlandı")
        if b.get("not"):
            st.text("\n".join(b["not"]))
        c1, c2, c3 = st.columns([2, 3, 1], vertical_alignment="center")
        if duzey and gn.kurulu_duzey() == 3 and not gn.anahtar_duzeyi(vt.VERI_KLASORU):      # Tam kurulu, anahtar geçersiz / süresi dolmuş: açık paket kurulmaz
            c2.caption("Bu bilgisayardaki programın güncelleme paketini programı hazırlayan kişiden isteyin.")
        else:
            c1.link_button("Güncellemeyi indir", b["adres"])
            c2.caption("İndirdiğiniz güncelleme paketi Ayarlar › Program güncelleme'den kurulur; verileriniz korunur.")
        if c3.button("Kapat", key="surum_haberi_kapat"):
            sh.kapat(con, b["etiket"])
            st.rerun()


def _not_duzeyi():
    """Sürüm notlarının süzüleceği paket düzeyi (Analiz kurulumu ücretli bölümlerin notunu görmez – V.1.1.4)."""
    try:
        return int(modul.etkin_durum()["duzey"])
    except Exception:
        return 0


def surum_notlari_metni(liste):
    """[(sürüm, not)] → Markdown: tek sürümse yalnız maddeler, birden çoksa her sürüm kendi başlığıyla (yeniden eskiye)."""
    if len(liste) == 1:
        return surum_notu_metni(liste[0][1])
    return "\n\n".join(f"**{gn.surum_goster(s_)}**" + (f" ({gun_ay_yil(n_['tarih'])})" if n_.get("tarih") else "") + "\n\n" + surum_notu_metni(n_)
                        for s_, n_ in liste)


def surum_notu_kutusu(con):
    """Güncellemeden sonraki ilk 3 açılışta “bu sürümde neler değişti” bilgisi (istek 02.12.2026). V.1.1.4: yeni kurulumda
    görünmez; atlanan sürümlerin notları da gösterilir; kurulu paketin düzeyine göre süzülür; program açılışı bir açılış sayılır."""
    import surum_notlari as sn
    kim = (KULLANICI or {}).get("ad") if KULLANICI else None
    try:
        g = sn.gosterilecek(con, _surum_notu_surumu(), kim, duzey=_not_duzeyi())
    except Exception:
        return
    if not g:
        return
    liste, sayi = g
    try:
        sayi = sn.say(con, _surum_notu_surumu(), kim)
    except Exception:
        pass
    n = liste[0][1]
    with st.container(border=True):
        if len(liste) == 1:
            st.markdown(f"#### 🆕 {gn.surum_goster(_surum_notu_surumu())} ile gelen değişiklikler" + (f" ({gun_ay_yil(n['tarih'])})" if n.get("tarih") else ""))
        else:
            st.markdown(f"#### 🆕 {gn.surum_goster(liste[-1][0])} – {gn.surum_goster(_surum_notu_surumu())} arasında gelen değişiklikler")
        st.markdown(surum_notlari_metni(liste))
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.caption(f"Bu bilgi güncellemeden sonraki ilk {sn.GOSTERIM} açılışta görünür ({min(sayi, sn.GOSTERIM)} / {sn.GOSTERIM}). "
                   "Sonra Ayarlar › Program güncelleme’de okunabilir.")
        if c2.button("Bir daha gösterme", key="surum_notu_kapat"):
            try:
                sn.kapat(con, _surum_notu_surumu(), kim)
            except Exception:
                pass
            st.rerun()



def kisa_tutar(x):
    """Grafik etiketi: 1.400.000 → '1,4 Mn', 850.000 → '850 B', 0 → '' (virgül ondalık ayracı)."""
    if not x:
        return ""
    if abs(x) >= 1e6:
        return f"{x / 1e6:.1f}".replace(".", ",") + " Mn"
    if abs(x) >= 1e3:
        return f"{x / 1e3:.0f} B"
    return f"{x:.0f}"


def son_12_ay_grafigi(oz, be, grup_sayisi=5):
    """Ana sayfa “Son 12 ay” (istek 12.12.2026: çok sadeydi): sütunlar en büyük gider gruplarına bölünür (12 ayın en büyük
    beşi kendi renginde, kalanı “Diğer”), sütun üstünde ay toplamı, geçen yılın aynı ayı çizgi + nokta, 12 ay ortalaması kesikli çizgi.
    Altında 12 ay toplamı, aylık ortalama, en yüksek ay ve geçen yılın aynı 12 ayına göre değişim."""
    aylar = [a for a, _ in oz["aylik"]]
    toplam = dict(oz["aylik"])
    gecen = dict(oz.get("aylik_gecen") or [])
    etiket = {a: analiz.ay_etiketi(a) for a in aylar}
    gr = pd.DataFrame(oz.get("aylik_grup") or [], columns=["ay", "grup", "tutar"])
    gr["grup"] = gr["grup"].replace("", "Grupsuz")
    buyukler = list(gr.groupby("grup")["tutar"].sum().sort_values(ascending=False).index[:grup_sayisi]) if not gr.empty else []
    gr["Grup"] = gr["grup"].where(gr["grup"].isin(buyukler), "Diğer")
    gr = gr.groupby(["ay", "Grup"], as_index=False)["tutar"].sum()
    gr = gr[gr["tutar"] != 0]
    sira = buyukler + (["Diğer"] if (gr["Grup"] == "Diğer").any() else [])
    gr["Ay"] = gr["ay"].map(etiket)
    gr["Ay toplamı"] = gr["ay"].map(toplam).map(tl)
    gr["Tutar"] = gr["tutar"].map(tl)
    gr["Pay"] = [f"%{(t / toplam[a] * 100):.0f}" if toplam.get(a) else "" for a, t in zip(gr["ay"], gr["tutar"])]
    gr["sira"] = gr["Grup"].map({x: i for i, x in enumerate(sira)})
    ek = iter(g.EK_RENKLER * 10)
    renk = alt.Scale(domain=sira, range=[SOLUK if x == "Diğer" else tema.seri(g.RENKLER.get(x) or next(ek)) for x in sira])
    x = alt.X("Ay:N", sort=[etiket[a] for a in aylar], title=None, axis=alt.Axis(labelAngle=0))

    ay_df = pd.DataFrame({"ay": aylar, "Ay": [etiket[a] for a in aylar], "tutar": [toplam[a] for a in aylar],
                          "gecen": [gecen.get(a) for a in aylar]})
    ay_df["etiket"] = ay_df["tutar"].map(kisa_tutar)
    ay_df["Ay toplamı"] = ay_df["tutar"].map(tl)
    ay_df["Geçen yıl aynı ay"] = ay_df["gecen"].map(lambda v: "-" if v is None or pd.isna(v) else tl(v))
    ay_df["Değişim"] = [("-" if not gc or pd.isna(gc) else f"%{analiz.degisim_orani(t, gc):+.0f}".replace("+", "+ ").replace("-", "− "))
                        for t, gc in zip(ay_df["tutar"], ay_df["gecen"])]
    ipucu_ay = [alt.Tooltip("Ay:N"), alt.Tooltip("Ay toplamı:N", title=f"Ay toplamı ({be})"),
                alt.Tooltip("Geçen yıl aynı ay:N"), alt.Tooltip("Değişim:N", title="Geçen yıla göre")]
    katmanlar = [alt.Chart(gr).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=x, y=alt.Y("sum(tutar):Q", title=be, axis=EKSEN, stack="zero"),
        color=alt.Color("Grup:N", scale=renk, sort=sira, legend=alt.Legend(orient="bottom", title=None, columns=6)),
        order=alt.Order("sira:Q"),
        tooltip=[alt.Tooltip("Ay:N"), alt.Tooltip("Grup:N"), alt.Tooltip("Tutar:N", title=be), alt.Tooltip("Pay:N", title="Ayın içindeki payı"),
                 alt.Tooltip("Ay toplamı:N")])]
    katmanlar.append(alt.Chart(ay_df).mark_text(dy=-8, fontSize=11, color=tema.renk("#334155", "#d5dce5")).encode(
        x=x, y=alt.Y("tutar:Q"), text="etiket:N", tooltip=ipucu_ay))
    gecen_df = ay_df.dropna(subset=["gecen"])
    if not gecen_df.empty:
        katmanlar.append(alt.Chart(gecen_df).mark_line(color=tema.renk("#475569", "#9aa6b5"), strokeDash=[4, 3], strokeWidth=1.5,
                                                       point=alt.OverlayMarkDef(color=tema.renk("#475569", "#9aa6b5"), size=30)).encode(
            x=x, y=alt.Y("gecen:Q"), tooltip=ipucu_ay))
    dolu = [t for t in toplam.values() if t]
    ortalama = sum(dolu) / len(dolu) if dolu else 0
    if ortalama:
        ort_df = pd.DataFrame({"y": [ortalama], "etiket": [f"Ortalama {kisa_tutar(ortalama)}"]})
        katmanlar.append(alt.Chart(ort_df).mark_rule(color=tema.renk("#1F4E79", "#9cc3e8"), strokeDash=[6, 4], strokeWidth=1).encode(y="y:Q"))
        katmanlar.append(alt.Chart(ort_df).mark_text(align="left", dx=4, dy=-6, fontSize=11, color=tema.renk("#1F4E79", "#9cc3e8")).encode(
            y="y:Q", text="etiket:N", x=alt.value(0)))
    st.altair_chart(alt.layer(*katmanlar).properties(height=320), width="stretch")

    toplam_12 = sum(toplam.values())
    gecen_12 = [v for v in gecen.values() if v is not None]
    en = max(aylar, key=lambda a: toplam[a])
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("12 ay toplamı", tl(toplam_12))
    k2.metric("Aylık ortalama", tl(ortalama), help="Gideri olan ayların ortalaması (gideri olmayan ay sayılmaz).")
    k3.metric("En yüksek ay", etiket[en] if toplam[en] else "-", tl(toplam[en]) if toplam[en] else None, delta_color="off")
    deg = analiz.degisim_orani(toplam_12, sum(gecen_12)) if len(gecen_12) == 12 else None
    k4.metric("Geçen yılın aynı 12 ayı", tl(sum(gecen_12)) if len(gecen_12) == 12 else "-",
              (("-" if deg < 0 else "+") + f"%{abs(deg):.1f}".replace(".", ",") if deg is not None else None), delta_color="inverse",
              help="Geçen yılın aynı 12 ayının gideri ve bu 12 aya göre değişim (gider arttıysa kırmızı). Geçen yılın 12 ayının "
                   "hepsinde veri yoksa karşılaştırma gösterilmez.")
    st.caption(f"Gider tutarları (vergiler dahil − KDV); reddedilen / iptal ve analiz dışı faturalar hariç. Renkler 12 ayın en büyük "
               f"{len(buyukler)} gider grubu; kesikli çizgi geçen yılın aynı ayı.",
               help="Kenar çubuğundaki kurum ve tutar seçimine göre. Son ay henüz bitmemiş olabilir. Bir sütunun üstüne gelince grubun tutarı "
                    "ve ayın içindeki payı görünür.")

def saat_uyari_kutusu(con):
    """Bilgisayar saati bariz yanlışsa ana sayfada uyarı (t23, 13.12.2026): son fatura yüklemesi ve kayıt günlüğünün son satırıyla karşılaştırılır."""
    if modul.etkin_durum()["saat_ileti"]:      # sayfanın üstünde modül süresinin saat uyarısı var (V.1.2): ikinci kez yazılmaz
        return
    try:
        zamanlar = [con.execute("SELECT MAX(yuklenme_zamani) FROM faturalar").fetchone()[0]]
        if KAYIT_ACIK:
            zamanlar.append(kv.son_gunluk_zamani())
        import surum_notlari as _sn
        uyari = vt.saat_uyarisi([z for z in zamanlar if z], _sn.yayin_tarihi())
    except Exception:
        return
    if uyari:
        st.warning(uyari, icon=":material/schedule:")


def sinir_esasi_notu(con):
    """Demirbaş sınırının yılı kuralı değişen kurumda ana sayfada bir kerelik bilgi (V.1.2)."""
    if not ANALIZ_YETKISI or st.session_state.get("_esas_notu_kapali"):
        return
    metin = demirbas.esas_notu(con)
    if not metin:
        return
    c1, c2 = st.columns([5, 1], vertical_alignment="center")
    c1.info(metin, icon=":material/inventory_2:")
    if c2.button("Anladım", key="demirbas_esas_notu", width="stretch"):
        st.session_state["_esas_notu_kapali"] = True
        if not st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR):
            vt.ayar_yaz(con, demirbas.ESAS_NOTU, "1")
            con.commit()
        st.rerun()


def ad_tamamlama_notu(con):
    """Yarım kalıp açılışta tamamlanan ad değişikliği: yöneticiye bir oturumda, tek satır (V.1.2.1)."""
    if kys and KAYIT_ACIK and (KULLANICI or {}).get("rol") != "yonetici":
        return
    if metin := birim_ad.bilgi_al(con):
        st.session_state["_ad_tamamlama"] = metin
    if st.session_state.get("_ad_tamamlama"):
        st.info(arayuz.md_kacis(st.session_state["_ad_tamamlama"]))


def yedek_sahip_notu(con):
    """Eski biçimli yedekten dönüşte sahibi denetlenemeyen adlar: yönetici “Anladım” diyene kadar durur."""
    if kys and KAYIT_ACIK and (KULLANICI or {}).get("rol") != "yonetici":
        return
    metin = birim_ad.sahip_notu(con)
    if not metin:
        return
    c1, c2 = st.columns([5, 1], vertical_alignment="center")
    c1.warning(arayuz.md_kacis(metin))
    if not st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR) and c2.button("Anladım", key="yedek_sahip_notu", width="stretch"):
        birim_ad.sahip_notu_kapat(con)
        st.rerun()


def sayfa_ana(con, surum, durum, f):
    if ORNEKTE:         # örnek okul: yalnız harcama özeti (sürüm haberi, yönetici penceresi ve kayıt özeti gerçek veriye aittir)
        st.title("Örnek okul")
        szs.ana_uyari(con, f[0], SAYFA.get("sozlesmetakvimi"))
        harcama_ozeti(con, surum, durum, f, con.execute("SELECT MAX(yuklenme_zamani) FROM faturalar").fetchone()[0],
                      con.execute("SELECT COUNT(*) FROM faturalar").fetchone()[0], satis.birimler(con))
        return
    surum_notu_kutusu(con)          # ürün logosu kenar menüsünde / üst şeritte durur; sayfada ikinci kez yazılmaz (V.1.2)
    surum_haberi_kutusu(con)
    saat_uyari_kutusu(con)
    sinir_esasi_notu(con)
    ad_tamamlama_notu(con)
    yedek_sahip_notu(con)
    if kys:             # 18.12.2026: anahtar girildi, yönetici hesabı yok – modül açılana kadar her açılışta pencere
        if kys.yonetici_penceresi_gerekli(con):
            if not st.session_state.get("myp_ertele"):
                kys.yonetici_penceresi()
        elif modul.etkin_durum()["duzey"] == 0 and st.session_state.get("giris_tamam") and not KAYIT_ACIK:
            if st.button("Üst pakete geç (Okulist Kayıt, Kampüs, Tam)", icon=":material/upgrade:", type="tertiary", key="ust_pakete_gec",
                         help="Ayarlar › Okulist modülleri: kurulum numaranız ve modül anahtarı kutusu."):
                st.session_state["ayar_sekme|zorla"] = "Şifre ve yedek"
                st.switch_page(SAYFA["ayarlar"])
    yukleme = con.execute(
        "SELECT MAX(z) FROM (SELECT MAX(yuklenme_zamani) AS z FROM faturalar "
        "UNION ALL SELECT MAX(yuklenme_zamani) FROM satis_faturalar)").fetchone()[0]
    alis_sayisi = con.execute("SELECT COUNT(*) FROM faturalar").fetchone()[0]
    satis_birimleri = satis.birimler(con)
    if KAYIT_ACIK:          # girişli kip: önce kayıt ve tahsilat özeti; analiz yetkisi olanlara altında harcama özeti
        st.title("Genel Durum")
        st.session_state["_ana_birimler"] = f[0]          # sözleşme takvimi uyarısı kayit_sayfalar.ANA_UYARILAR düzeninde çizilir
        kys.ana_ozet_bolumu()
        if not ANALIZ_YETKISI:
            return
        st.divider()
        if alis_sayisi or satis_birimleri:
            # iş listesi önce gelir; harcama özeti kapalı bölümdür ve ancak açılınca hesaplanır
            with (ozet_ := st.expander("Harcama özeti", key="ana_harcama_ozeti", on_change="rerun", icon=":material/bar_chart:")):
                if ozet_.open:
                    harcama_ozeti(con, surum, durum, f, yukleme, alis_sayisi, satis_birimleri)
            return
    else:
        st.title("Hoş geldiniz")
        szs.ana_uyari(con, f[0], SAYFA.get("sozlesmetakvimi"))
    if not alis_sayisi and not satis_birimleri:
        st.markdown("Henüz fatura yüklenmedi. **İlk faturalarınızı yükleyin:** e-Fatura XML, UBL ya da ZIP "
                    "dosyalarının bulunduğu klasörü seçmeniz yeterli; program faturaları okur, gruplar ve "
                    "analizleri hazırlar.")
        with st.container(horizontal=True):
            if st.button("Fatura yükle", type="primary", icon=":material/upload_file:", key="ana_ilk_yukle"):
                st.switch_page(SAYFA["yukle"])
            if ornek_okul.gir_dugmesi("ana_ornek"):
                st.switch_page(SAYFA["ana"])
        return
    harcama_ozeti(con, surum, durum, f, yukleme, alis_sayisi, satis_birimleri)


def harcama_ozeti(con, surum, durum, f, yukleme, alis_sayisi, satis_birimleri):
    """Ana sayfanın harcama kartları, kısayolları ve son 12 ay grafiği."""
    kurum_sayisi = len(set(tum_birimler) | set(satis_birimleri))
    parca = [f"Son yükleme {gun_ay_yil(yukleme)}", f"{tl(alis_sayisi)} fatura", f"{kurum_sayisi} kurum"]
    satis_sayisi = con.execute("SELECT COUNT(*) FROM satis_faturalar").fetchone()[0]
    if satis_sayisi:
        parca.insert(2, f"{tl(satis_sayisi)} satış faturası")
    st.caption(" · ".join(parca))

    bugun = date.today().isoformat()
    oz = a(surum, "ana_ozet", f, bugun)
    be = birim_etiketi(f)
    kartlar = []
    yil_alt = (f"{gun_ay_yil(oz['donem_bas'])} – {gun_ay_yil(oz['son'])} · "
               + gorunum.degisim_html(analiz.degisim_orani(oz.get("yil_karsilastirma", oz["yil"]), oz["yil_gecen"]),
                                      "geçen dönemin aynı günlerine göre")) if oz["son"] else \
        f"{oz['donem']} döneminde henüz fatura yok"
    kartlar.append(gorunum.kart(f"Bu dönem harcama ({oz['donem']})", f"{tl(oz['yil'])} <small>{be}</small>", yil_alt))
    ay_adi = AY_TAM[int(bugun[5:7]) - 1]
    if oz["ay_gecen"] is not None or oz["ay"]:
        ay_alt = gorunum.degisim_html(analiz.degisim_orani(oz["ay"], oz["ay_gecen"]),
                                      "geçen yılın aynı günlerine göre")
    else:
        ay_alt = f"{ay_adi} ayında henüz fatura yok"
    kartlar.append(gorunum.kart(f"Bu ay harcama ({ay_adi})", f"{tl(oz['ay'])} <small>{be}</small>", ay_alt))
    bk = butce_karti(vt.rakam_imzasi(con), tuple(f[0]) if f[0] else tuple(sorted(set(tum_birimler) | set(satis_birimleri))), bugun)
    if bk:
        bk_alt = (f"Dönem başından gerçekleşen {tl(bk['gercek_ytd'])} / plan {tl(bk['plan_ytd'])} · "
                  + gorunum.degisim_html(bk["fark_yuzde"], "plana göre"))
        bk_fark = bk["gercek_ytd"] - bk["plan_ytd"]
        kartlar.append(gorunum.kart(f"Bütçeye göre gider ({bk['ad']})", ("+" if bk_fark > 0 else "") + tl(bk_fark)
                                    + " <small>TL</small>", bk_alt))
    acik, mukerrer = acik_ikazlar(surum, f) if durum["fatura"] else (0, 0)
    ikaz_alt = (f'<span class="uyari">{mukerrer} mükerrer şüphesi</span>' if mukerrer
                else ("İncelenmeyi bekleyen ikaz" if acik else "Açık ikaz yok"))
    kartlar.append(gorunum.kart("Bekleyen ikaz", tl(acik), ikaz_alt, "ikaz" if acik else ""))
    ogr_birimleri = tuple(b for b in satis_birimleri if not f[0] or b in f[0])
    if ogr_birimleri:
        ogrenci, aylar = ogrenci_sayisi(surum, ogr_birimleri)
        ogr_alt = ("Son tam ayın eğitim faturası adedi"
                   + (f" ({', '.join(satis.ay_adi(x) for x in aylar)})" if aylar else ""))
        kartlar.append(gorunum.kart("Faturası kesilen öğrenci", tl(ogrenci) if aylar else "-", ogr_alt))
    elif satis_birimleri:
        kartlar.append(gorunum.kart("Faturası kesilen öğrenci", "-", "Seçili kurumda satış faturası yok"))
    st.markdown(f'<div class="fo-kartlar">{"".join(kartlar)}</div>', unsafe_allow_html=True)
    if "sabit" in SAYFA and durum["fatura"]:
        _ob = hesapla(surum, "demirbas", "onay_bekleyenler", f[0])
        _onay = int((_ob["kilit"] == "").sum()) if not _ob.empty and "kilit" in _ob else len(_ob)
        if _onay:
            i1, i2 = st.columns([4, 1])
            i1.warning(f"**{_onay} alım demirbaş sınırını aşıyor – karar bekliyor** (sabit kıymet / gider / özel maliyet). "
                       "Karar verilene dek programın önerisi geçerlidir.")
            if i2.button("Kararları ver", key="ana_sabit_onay", width="stretch"):
                st.switch_page(SAYFA["sabit"])

    pay = gruplanmamis_payi(con, f[0], oz["donem_bas"], oz["son"]) if oz["son"] else 0
    if pay >= 1 and "gruplar" in SAYFA:          #
        i1, i2 = st.columns([4, 1], vertical_alignment="center")
        i1.info(f"Bu dönem harcamasında gruplanmamış pay: **%{tl(pay, 1)}**. Grubunu verdiğiniz kalem sonraki faturalarda da tanınır.")
        if i2.button("Grupları düzelt", key="ana_grupsuz", width="stretch"):
            st.session_state["grup_goster"] = "Gruplanmamış kalemler"
            st.switch_page(SAYFA["gruplar"])

    d1, d2, d3, d4, d5 = st.columns(5)
    if d1.button("Yeni fatura yükle", icon=":material/upload_file:", width="stretch", key="ana_yukle"):
        st.switch_page(SAYFA["yukle"])
    if d2.button("İkazları incele", icon=":material/report:", width="stretch", key="ana_ikaz"):
        st.switch_page(SAYFA["ikazlar"])
    if "kayitucreti" in SAYFA and d3.button("Kayıt Ücreti", icon=":material/calculate:", width="stretch", key="ana_kayit",
                                           help="Bütçe ve analiz › Kayıt Ücreti: boş ya da fatura verisiyle hazırlanmış çalışma"):
        st.switch_page(SAYFA["kayitucreti"])
    if "harcama" in SAYFA and d4.button("Harcama analizi", icon=":material/bar_chart:", width="stretch", key="ana_harcama",
                                        help="Harcama analizi bu dönemle açılır: toplamı yukarıdaki “Bu dönem harcama” kartıyla aynıdır."):
        # 1.4 (21.12.2026): ana sayfadan gidilince Harcama analizi kartın dönemiyle açılır – iki ekran aynı rakamı gösterir
        if oz.get("donem_anahtar") in [str(y) for y in durum["yillar"]]:
            st.session_state["harcama_donem"] = int(oz["donem_anahtar"])
        st.switch_page(SAYFA["harcama"])
    if "takip" in SAYFA and d5.button("Bütçe – Gerçekleşen", icon=":material/query_stats:", width="stretch", key="ana_butce"):
        st.switch_page(SAYFA["takip"])

    st.subheader("Son 12 ay")
    son_12_ay_grafigi(oz, be)


# ======================================================================== ana
try:
    con = vt.baglan()
    if kv.acik_mi(con):
        _kb = vt.kapali_butce()
        _bekleyen_ay = _kb.bekleyen_ay() if _kb else 0
        if _bekleyen_ay:          # güncellemeden sonraki ilk açılış: uzun sürebilir, ekran boş kalmasın
            with st.spinner(f"Kapanmış aylar hazırlanıyor ({_bekleyen_ay} ay). Bu işlem bir kez yapılır; lütfen programı kapatmayın …"):
                kv.baglan().close()
        kv.baglan().close()          # kayıt veritabanının yapısı da açılışta denetlenir / yükseltilir
except RuntimeError as _e:           # kv.YeniVeri, goc.GocHatasi ve vt'nin "daha yeni sürüm" iletisi
    st.error(f"**Program açılamadı – verileriniz korunuyor, hiçbir şey silinmedi.**\n\n{_e}")
    st.info("Ne yapmalı: programın daha yeni bir sürümüyle oluşturulmuş veri ise güncel sürümü kurun. Yapı yükseltmesi "
            "tamamlanamadıysa veri, yükseltmeden önceki hâlindedir; programı kapatıp yeniden açın, sorun sürerse önceki sürüme "
            "dönmek için kurulum klasöründeki “onceki_surum” ve veri klasöründeki “surum_yedekleri” kopyalarını kullanın ve "
            "programı hazırlayan kişiye haber verin.")
    st.stop()
except Exception as _e:              # disk dolu / salt okunur veri klasörü (t24, 13.12.2026): İngilizce ham hata yerine Türkçe ileti
    if not vt.sqlite_hata_iletisi(_e):
        raise
    import sys as _sys
    print(f"açılış: {_e}", file=_sys.stderr)
    st.error(f"**Program açılamadı – verileriniz korunuyor, hiçbir şey silinmedi.**\n\n{vt.sqlite_hata_iletisi(_e)}")
    st.stop()
surum = vt.veri_surumu(con)
BAS_AY = dn.bas_ay(con)   # hesap dönemi başlangıç ayı (Ayarlar); 9 = 1 Eylül – 31 Ağustos
guncel, guncel_tarih = vt.guncel_usd(con)
tum_birimler = vt.birimler(con)

# ---- isteğe bağlı giriş şifresi (Ayarlar › Giriş şifresi). Oturum, program kapanana kadar geçerli bir çerezle tanınır;
# böylece sağ tıkla açılan fatura penceresi şifreyi yeniden sormaz. Çerezdeki değer rastgeledir, şifreyle ilgisi yoktur.
def oturumu_temizle(*koru):
    """V.1.1.7: çıkışta, hareketsizlik kilidinde ve başka kullanıcı girince o sekmedeki bütün bilgi silinir – üretilmiş dosyalar,
    listeler, seçimler, yarım formlar. Yalnız kişiyle ilgisi olmayan işaretler (kilidin bir kez işlenmesi, girişten sonra açılacak sayfa)
    ve `koru`da adı geçenler kalır."""
    ornek_okul.sil(st.session_state.get(ornek_okul.ANAHTAR))          # örnek okul oturumla birlikte silinir
    for a_ in [a_ for a_ in st.session_state if a_ not in ("kilit_islendi", "_istenen_sayfa", *koru)]:
        del st.session_state[a_]


def istenen_sayfayi_hatirla():
    """V.1.1.5: giriş / şifre / lisans ekranı açılırken adres çubuğundaki sayfa adını saklar; girişten sonra kullanıcı
    o sayfaya gider (yetkisi varsa). Yalnız sayfa adı (küçük harf, rakam, tire) alınır: sorgu dizesi ve başka hiçbir bilgi saklanmaz."""
    if "_istenen_sayfa" in st.session_state:
        return
    try:
        from urllib.parse import urlsplit
        ad = urlsplit(st.context.url or "").path.rstrip("/").rsplit("/", 1)[-1]
    except Exception:
        ad = ""
    st.session_state["_istenen_sayfa"] = ad if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", ad or "") else ""


@st.cache_resource
def _acik_oturumlar():
    return set()


@st.cache_resource
def _analiz_oturum_zamani():
    return {}          # V.1.1.5: Okulist Analiz oturum anahtarı → son işlem zamanı (sunucu tarafı hareketsizlik sınırı)


ANALIZ_BOSTA_DAKIKA = 15       # Okulist Analiz'de hareketsizlik kilidi: Kayıt'ın varsayılan süresi (oturum_bosta_dakika); sunucu sınırı iki katı


@st.cache_resource
def _kullanici_oturumlari():
    return {}          # çerez anahtarı → {"k": kullanıcı, "son": son işlem zamanı, "nabiz": pencerenin son yaşam işareti}


NABIZ_SANIYE = 20          # açık pencere bu aralıkla “buradayım” der
NABIZ_SINIRI = 180         # bu süre işaret gelmezse pencere kapanmış sayılır: yeniden açılınca şifre istenir (V.1.1.4: 90 sn
                           # yavaş bilgisayarda / arka plandaki sekmede çalışan kullanıcıyı düşürüyordu)


@st.fragment(run_every=NABIZ_SANIYE)
def _nabiz():
    """Pencere (sekme) açık kaldıkça oturumun yaşam işaretini yeniler. Pencere kapanınca işaret kesilir; program kapanmamış
    olsa bile (ağ sunucusu, arkada kalan süreç) yeniden açan kişiden kullanıcı adı ve şifre istenir."""
    o = _kullanici_oturumlari().get(st.session_state.get("kullanici_anahtari"))
    if o:
        o["nabiz"] = time.time()


def bosta_kilidi(bosta):
    """Tarayıcıda hareketsizlik kilidi: `bosta` dakika fare / klavye hareketi yoksa sayfa mab_kilit işaretiyle yenilenir, sunucu oturumu
    kapatır. Kayıt oturumu (oturum_bekcisi) ve V.1.1.5'ten şifreyle açılan Okulist Analiz oturumu aynı betiği kullanır."""
    # V.1.1.4: kilitten 1 dakika önce uyarı ve “Devam et” (sayacı sıfırlar); süre ve sunucu kuralı aynı
    st.html("<script>(function(){ window.__mabSure = %d; if (window.__mabBosta) return; window.__mabBosta = true; var son = Date.now();"
            "var uyari = null; function kapat(){ if (uyari) { uyari.remove(); uyari = null; } }"
            "function goster(){ if (uyari) return; uyari = document.createElement('div'); uyari.setAttribute('role', 'alertdialog');"
            " uyari.id = 'mab-kilit-uyari'; uyari.style.cssText = 'position:fixed;left:50%%;top:24px;transform:translateX(-50%%);z-index:100000;"
            "background:#fff8e1;border:1px solid #f0b400;border-radius:8px;padding:14px 18px;box-shadow:0 4px 16px rgba(0,0,0,.18);"
            "font:15px sans-serif;color:#3a2e00;display:flex;gap:14px;align-items:center';"
            " var y = document.createElement('span'); y.textContent = 'Oturumunuz 1 dakika içinde kapanacak.'; uyari.appendChild(y);"
            " var b = document.createElement('button'); b.type = 'button'; b.textContent = 'Devam et'; b.style.cssText = 'padding:6px 14px;"
            "border-radius:6px;border:1px solid #b38600;background:#ffd54f;cursor:pointer;font:inherit';"
            " b.addEventListener('click', function(){ son = Date.now(); kapat(); }); uyari.appendChild(b); document.body.appendChild(uyari); }"
            "['mousemove','mousedown','keydown','wheel','touchstart'].forEach(function(e){ document.addEventListener(e, function(){ son = Date.now(); },"
            " {passive: true, capture: true}); });"
            # sayfadaki bir yazı kutusuna yazılıp bir düğmeye (Kaydet vb.) basılmadan tarayıcı yenilenir / kapatılırsa tarayıcının
            # çıkış onayı sorusu. Streamlit'in kendi yeniden çalışmaları sayfayı boşaltmaz (soru çıkmaz); yan menüdeki arama ve
            # açılır listeler sayılmaz; bir düğmeye basılınca ve kilitte işaret kalkar.
            "var yazildi = '', kilitte = false;"
            "document.addEventListener('input', function(e){ var t = e.target; if (e.isTrusted && t && (t.tagName === 'TEXTAREA' ||"
            " (t.tagName === 'INPUT' && /^(text|number|email|tel|search|password|)$/.test(t.type || ''))) && t.closest('[data-testid=\"stMain\"]')"
            " && !t.closest('.st-key-oy_ust') && !t.closest('[data-baseweb=\"select\"]') && t.getAttribute('role') !== 'combobox')"
            " { yazildi = location.pathname; } }, true);"
            "document.addEventListener('click', function(e){ if (e.target && e.target.closest && e.target.closest('button') && !e.target.closest('#mab-kilit-uyari')) { yazildi = ''; } }, true);"
            "window.addEventListener('beforeunload', function(e){ if (yazildi && yazildi === location.pathname && !kilitte) { e.preventDefault();"
            " e.returnValue = ''; } });"
            "setInterval(function(){ var s = window.__mabSure, g = Date.now() - son; if (yazildi && yazildi !== location.pathname) { yazildi = ''; }"
            " if (!(s > 0)) { kapat(); return; }"
            " if (g > s) { kilitte = true; document.cookie = 'mab_kilit=1; path=/; SameSite=Strict'; location.reload(); }"
            " else if (s > 60000 && g > s - 60000) { goster(); } else { kapat(); } }, 1000); })();</script>" % int(bosta * 60000),
            unsafe_allow_javascript=True)


def oturum_bekcisi():
    """Giriş yapılmış her sayfada: yaşam işareti + hareketsizlikte kilit (tarayıcıda fare / klavye izlenir)."""
    st.session_state["oturum_sozlugu"] = _kullanici_oturumlari()      # yöneticinin “Açık oturumlar” listesi için
    anahtar_ = st.session_state.get("kullanici_anahtari")
    if anahtar_ and anahtar_ not in _kullanici_oturumlari():      # yönetici “Açık oturumlar”dan bu oturumu kapattıysa
        oturumu_temizle("giris_iste")
        st.rerun()
    _nabiz()
    kc = kv.baglan()
    try:
        bosta = kv.ayar_sayi(kc, "oturum_bosta_dakika", 15)
    finally:
        kc.close()
    bosta_kilidi(bosta)


def kullanici_girisi():
    """Kayıt ve Muhasebe modülü açıkken: kullanıcı adı ve şifreyle zorunlu giriş. Oturum çerezle tanınır ve
    belirli süre kullanılmazsa kapanır."""
    oturumlar = _kullanici_oturumlari()
    kc = kv.baglan()
    try:
        sure = kv.ayar_sayi(kc, "oturum_dakika", 480) * 60
        bosta_ = kv.ayar_sayi(kc, "oturum_bosta_dakika", 15)
    finally:
        kc.close()
    # Hareketsizlik sunucuda da denetlenir (22.11.2026: telefonda sekme arka plana alınınca tarayıcıdaki kilit
    # çalışmıyordu). Tarayıcı fare hareketini de etkinlik saydığı için sunucu sınırı bunun iki katıdır (yalnız okuyan kullanıcı düşmesin).
    if bosta_ > 0:
        sure = min(sure, bosta_ * 120)
    simdi_ = time.time()
    for a_, o_e in list(oturumlar.items()):        # süresi dolmuş ya da bir gündür ses vermeyen oturumlar bellekten silinir
        if simdi_ - o_e["son"] >= sure or simdi_ - o_e["nabiz"] >= 86400:
            oturumlar.pop(a_, None)
    cerez = st.context.cookies.get("mab_kullanici")
    kilitlendi = False
    if st.context.cookies.get("mab_kilit") == "1" and not st.session_state.get("kilit_islendi"):
        # hareketsizlik: tarayıcı sayfayı kilit işaretiyle yeniledi → oturum kapanır, yeniden şifre istenir
        st.session_state["kilit_islendi"] = True
        oturumlar.pop(cerez, None)
        oturumu_temizle("giris_iste")
        st.html("<script>document.cookie = 'mab_kilit=; path=/; max-age=0; SameSite=Strict';"
                "document.cookie = 'mab_kullanici=; path=/; max-age=0; SameSite=Strict';</script>", unsafe_allow_javascript=True)
        kilitlendi = True
    k = st.session_state.get("kullanici")
    o_ = oturumlar.get(cerez)
    # 24.11.2026: oturum yalnız açıldığı adresten sürdürülür (kopyalanan çerez başka bilgisayarda işe yaramaz)
    if not k and o_ and simdi_ - o_["son"] < sure and simdi_ - o_["nabiz"] < NABIZ_SINIRI \
            and o_.get("adres") == getattr(st.context, "ip_address", None):
        # aynı pencereden açılan ikinci sekme / fatura penceresi ya da sayfa yenileme: pencere hâlâ açıksa oturum sürer
        k = st.session_state["kullanici"] = o_["k"]
        st.session_state["kullanici_anahtari"] = cerez
        o_["nabiz"] = simdi_        # sayfanın açılması da yaşam işaretidir (yük testi 26.11.2026: sık yenilenen pencerede nabız
                                    # parçası hiç çalışamıyor, 90 sn sonra çalışan kullanıcı giriş ekranına düşüyordu)
    elif not k and o_:
        oturumlar.pop(cerez, None)          # pencere kapanmış ya da süre dolmuş: oturum biter
    dusme_nedeni = None
    if k:          # her çalışmada hesap veritabanıyla karşılaştırılır: kapatıldı / silindi / şifresi değişti → oturum düşer
        kc = kv.baglan()
        try:
            gecerli, dusme_nedeni = kv.oturum_dogrula(kc, k)
        finally:
            kc.close()
        if not gecerli:
            oturumlar.pop(st.session_state.get("kullanici_anahtari") or cerez, None)
            oturumu_temizle("giris_iste")
            st.html("<script>document.cookie = 'mab_kullanici=; path=/; max-age=0; SameSite=Strict';</script>", unsafe_allow_javascript=True)
            k = None
        else:
            dusme_nedeni = None
    if k and not k.get("degistir"):
        anahtar = st.session_state.get("kullanici_anahtari") or cerez
        if anahtar in oturumlar:
            if simdi_ - oturumlar[anahtar]["son"] >= sure:      # süre doldu
                oturumlar.pop(anahtar, None); oturumu_temizle("giris_iste"); k = None
            else:
                oturumlar[anahtar].update(k=k, son=simdi_, nabiz=simdi_)
        if k:
            return
    st.markdown("<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'] { display: none !important; }"
                "</style>", unsafe_allow_html=True)
    istenen_sayfayi_hatirla()
    _, orta, _ = st.columns([1, 1.2, 1])
    with orta:
        ana_logo()
        st.subheader(PROGRAM_ADI)
        if k and k.get("degistir"):
            if kys.sifre_degistirme_zorunlu(k):
                k["degistir"] = False
                st.rerun()
        else:
            yeni = kys.giris_formu()
            if not YEREL_ERISIM and not yeni:
                telefon_sertifikasi()
            if YEREL_ERISIM and not yeni and st.button("← Şifresiz Okulist Analiz'e dön", key="analize_don",
                                                       help="Bu bilgisayarda fatura analizi ve bütçe şifresiz, yalnız görüntüleme olarak açılır."):
                st.session_state["giris_iste"] = False
                st.rerun()
            if yeni:
                oturumu_temizle("giris_iste")          # önceki kullanıcıdan (ya da şifresiz görünümden) kalan hiçbir bilgi yeni kullanıcıya geçmez
                anahtar = secrets.token_urlsafe(24)
                oturumlar[anahtar] = {"k": yeni, "son": simdi_, "nabiz": simdi_, "adres": getattr(st.context, "ip_address", None)}
                st.session_state["kullanici"], st.session_state["kullanici_anahtari"] = yeni, anahtar
                st.session_state["kullanici_cerezi"] = anahtar
                st.session_state["_acilis_sayfasi"] = True          # girişten sonra role göre açılış sayfası (destek → Ürün satışı)
                st.rerun()
            if kilitlendi:
                st.info("Bir süre işlem yapılmadığı için oturum kapatıldı. Devam etmek için yeniden giriş yapın.")
            if dusme_nedeni:
                st.warning(dusme_nedeni)
            st.caption("Kullanıcı adınızı ya da şifrenizi unuttuysanız yöneticinize başvurun.")
    st.markdown(f'<div class="fo-sahiplik">© {date.today().year} Dijital Eğitim. {SAHIPLIK}</div>', unsafe_allow_html=True)   # giriş ekranında da
    con.close()
    st.stop()


def telefon_sertifikasi():
    """Ağ kipinde giriş ekranı: isteğe bağlı sunucu sertifikası (telefon / tablet) ve parmak izi (karar
    27.11.2026: girişi zorlaştırmayacaksa). Kurmak zorunlu değildir; kurulmazsa tarayıcı uyarısındaki parmak izi buradakiyle karşılaştırılır."""
    try:
        ag = bolumler.yukle("ag")          # kayıt bölümü (ağdan kullanım; açık kopyada yok)
        bilgi, cer = ag.sertifika_bilgisi(), ag.dosyalar()["cer"]
        if not bilgi or not cer.exists():
            return
    except Exception:
        return
    with st.expander("Telefon için güvenlik sertifikası (isteğe bağlı)"):
        st.caption(f"Sunucu sertifikasının parmak izi: **{bilgi.get('parmak_izi', '?')}**. Tarayıcı “bağlantı güvenli değil” derse "
                   "uyarıdaki parmak izinin bununla ve sunucu bilgisayarın penceresindekiyle AYNI olduğunu kontrol edin; farklıysa devam "
                   "etmeyin ve yöneticiye haber verin.")
        st.caption("Uyarının bir daha çıkmaması için (isteğe bağlı): **iPhone** – dosyayı indirin, Ayarlar › İndirilen Profil › Yükle; "
                   "sonra Ayarlar › Genel › Hakkında › Sertifika Güven Ayarları'ndan bu sertifikayı açın. **Android** – dosyayı indirin, "
                   "Ayarlar › Güvenlik › Şifreleme ve kimlik bilgileri › Sertifika yükle › CA sertifikası.")
        st.download_button("Sertifikayı indir (sunucu.cer)", cer.read_bytes(), file_name="okul_sunucu.cer",
                           mime="application/x-x509-ca-cert", key="tel_sertifika")


def YONETIM_YETKISI():
    """Analiz verisini silmek / yedekten geri yüklemek: modül kapalıyken herkes (tek kullanıcı), açıkken yalnız Yönetici."""
    if SIFRESIZ_ANALIZ:          # şifresiz görüntülemede silme / geri yükleme yok
        return False
    return not KAYIT_ACIK or kv.izin(st.session_state.get("kullanici"), "yonetim")


def cikis_yap():
    _kullanici_oturumlari().pop(st.session_state.get("kullanici_anahtari") or st.context.cookies.get("mab_kullanici"), None)
    oturumu_temizle()
    st.html("<script>document.cookie = 'mab_kullanici=; path=/; max-age=0; SameSite=Strict';</script>", unsafe_allow_javascript=True)


def ilk_sifre_formu():
    """Okulist Analiz'in ilk açılışı (ya da sıfırlama dosyasından sonra): giriş şifresi belirlenmeden program açılmaz."""
    st.markdown("<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'] { display: none !important; }"
                "</style>", unsafe_allow_html=True)
    istenen_sayfayi_hatirla()
    _, orta, _ = st.columns([1, 1.6, 1])
    with orta:
        ana_logo()
        st.subheader(PROGRAM_ADI)
        st.info("Programı ilk kez açıyorsunuz. Fatura ve personel bilgileriniz korunsun diye önce bir giriş şifresi belirleyin; program her "
                "açılışta bu şifreyi soracak.")
        with st.form("ilk_sifre_formu"):
            s1 = st.text_input(f"Şifre (en az {vt.SIFRE_EN_AZ} karakter)", type="password", key="ilk_sifre1", autocomplete="new-password")
            s2 = st.text_input("Şifre (tekrar)", type="password", key="ilk_sifre2", autocomplete="new-password")
            gonder = st.form_submit_button("Şifreyi kaydet ve programı aç", type="primary")
        if gonder:
            if s1 != s2:
                st.error(ao.sifre_farki(s1, s2))
            elif len(s1) < vt.SIFRE_EN_AZ:
                st.error(f"Şifre en az {vt.SIFRE_EN_AZ} karakter olmalı.")
            elif vt.kolay_sifre_iletisi(s1):           # V.1.1.4: “123456” kabul ediliyordu
                st.error(vt.kolay_sifre_iletisi(s1))
            else:
                vt.sifre_ayarla(con, s1)
                anahtar = secrets.token_urlsafe(24)
                _acik_oturumlar().add(anahtar)
                _analiz_oturum_zamani()[anahtar] = time.time()
                st.session_state["giris_tamam"] = True
                st.session_state["giris_cerezi"] = st.session_state["giris_anahtari"] = anahtar
                st.rerun()
        st.caption("Bu bilgisayarı başka kişiler de kullanıyorsa şifreyi paylaşmayın: şifreyi bilen herkes fatura, personel gideri ve bütçe rakamlarını görür.")
        st.caption("Şifreyi unutursanız programın “veri” klasörüne “sifre_sifirla.txt” adlı boş bir dosya koyup programı yeniden açın; yeni şifre "
                   "belirlemeniz istenir.")
        lisans.okuma_bolumu(st, con, modul.etkin_durum()["duzey"])
    st.markdown(f'<div class="fo-sahiplik">© {date.today().year} Dijital Eğitim. {SAHIPLIK}</div>', unsafe_allow_html=True)
    con.close()
    st.stop()


def lisans_denetimi():
    """Lisans (14.12.2026, V.1.2): metni olan düzeyde (Analiz, Kayıt, Kampüs), programın kurulu olduğu bilgisayarda,
    bu lisans sürümü kabul edilmeden program açılmaz – yalnız lisans ekranı görünür. Metin dosyası yoksa ya da Okulist Tam'da hiçbir şey olmaz.
    Kayıt ve Kampüs'te girişten sonra sorulur: kabul kaydına programa giren kullanıcı yazılır."""
    duzey = modul.etkin_durum()["duzey"]
    if not lisans.sorulmali(con, duzey, yerel=YEREL_ERISIM):
        return
    st.markdown("<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'] { display: none !important; }"
                "</style>", unsafe_allow_html=True)
    istenen_sayfayi_hatirla()
    _, orta, _ = st.columns([1, 2.4, 1])
    with orta:
        ana_logo()
        k = st.session_state.get("kullanici")
        if lisans.kabul_ekrani(st, con, duzey, (k or {}).get("ad") or ("sunucu bilgisayar" if duzey >= 1 else "bu bilgisayar")):
            st.rerun()
    st.markdown(f'<div class="fo-sahiplik">© {date.today().year} Dijital Eğitim. {SAHIPLIK}</div>', unsafe_allow_html=True)
    con.close()
    st.stop()


def giris_denetimi():
    if KAYIT_ACIK:
        kullanici_girisi()
        oturum_bekcisi()
        return
    if SIFRESIZ_ANALIZ and not vt.sifre_var(con):   # modüller açık, sunucuda oturumsuz salt okunur analiz (karar 22.11.2026)
        return
    if vt.sifre_sifirlama_dosyasi(con):
        _acik_oturumlar().clear()
        st.session_state.pop("giris_tamam", None)
        st.warning("Şifre sıfırlama dosyası bulundu: eski giriş şifresi kaldırıldı. Yeni şifreyi belirleyin.")
    # V.1.1.5: şifreyle açılan oturuma da hareketsizlik kilidi (Kayıt'taki gibi: tarayıcıda 15 dk, 1 dk önce uyarı ve
    # “Devam et”; sunucuda iki katı). Kilitle yenilenen sayfada oturum kapanır, şifre yeniden sorulur.
    acik, zaman, simdi_ = _acik_oturumlar(), _analiz_oturum_zamani(), time.time()
    for a_, son_ in list(zaman.items()):
        if simdi_ - son_ >= ANALIZ_BOSTA_DAKIKA * 120:
            zaman.pop(a_, None)
            acik.discard(a_)
    cerez = st.context.cookies.get("mab_oturum")
    kilitlendi = False
    if st.context.cookies.get("mab_kilit") == "1" and not st.session_state.get("kilit_islendi"):
        st.session_state["kilit_islendi"] = True
        for a_ in (cerez, st.session_state.pop("giris_anahtari", None)):
            acik.discard(a_)
            zaman.pop(a_, None)
        oturumu_temizle()
        st.html("<script>document.cookie = 'mab_kilit=; path=/; max-age=0; SameSite=Strict';"
                "document.cookie = 'mab_oturum=; path=/; max-age=0; SameSite=Strict';</script>", unsafe_allow_javascript=True)
        kilitlendi, cerez = True, None
    oturum_ = st.session_state.get("giris_anahtari")
    if oturum_ and oturum_ not in acik:        # sunucu sınırı doldu (ya da şifre sıfırlandı): bu oturum da kapanır
        oturumu_temizle()
        kilitlendi = kilitlendi or not vt.sifre_sifirlama_dosyasi(con)
        zaman.pop(oturum_, None)
    anahtar_ = next((a_ for a_ in (st.session_state.get("giris_anahtari"), cerez) if a_ and a_ in acik), None)
    if st.session_state.get("giris_tamam") or anahtar_:
        st.session_state["giris_tamam"] = True
        if anahtar_:
            st.session_state["giris_anahtari"] = anahtar_
            zaman[anahtar_] = simdi_
            bosta_kilidi(ANALIZ_BOSTA_DAKIKA)
        return
    if not vt.sifre_var(con):
        # Okulist Analiz (karar 14.12.2026): ilk girişte şifre zorunludur, kaldırılamaz
        if not YEREL_ERISIM:          # ilk şifreyi ağdan bağlanan biri koyamaz
            st.subheader(PROGRAM_ADI)
            st.info("Giriş şifresi henüz belirlenmemiş. İlk şifre, programın kurulu olduğu bilgisayarda belirlenir.")
            con.close()
            st.stop()
        ilk_sifre_formu()
    st.markdown("<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'] { display: none !important; }"
                "</style>", unsafe_allow_html=True)
    istenen_sayfayi_hatirla()
    _, orta, _ = st.columns([1, 1.2, 1])
    with orta:
        ana_logo()
        st.subheader(PROGRAM_ADI)
        with st.form("giris_formu"):
            sifre = st.text_input("Şifre", type="password", key="giris_sifre_kutusu")
            gonder = st.form_submit_button("Giriş", type="primary")
        if kilitlendi:
            st.info("Bir süre işlem yapılmadığı için oturum kapatıldı. Devam etmek için şifrenizi yeniden girin.")
        if gonder:
            _red = vt.sifre_dene(con, sifre, getattr(st.context, "ip_address", None) or "yerel")
            if not _red:
                anahtar = secrets.token_urlsafe(24)
                _acik_oturumlar().add(anahtar)
                _analiz_oturum_zamani()[anahtar] = time.time()
                st.session_state["giris_tamam"] = True
                st.session_state["giris_cerezi"] = st.session_state["giris_anahtari"] = anahtar
                st.rerun()
            time.sleep(1.5)          # deneme-yanılmayı yavaşlatır
            st.error(_red)
        # V.1.1.4: Okulist Analiz'de şifre kaldırılamaz – ilk açılış ekranıyla aynı söz
        st.caption("Şifreyi unuttuysanız: programın “veri” klasörüne “sifre_sifirla.txt” adlı boş bir dosya koyup programı "
                   "yeniden açın; " + ("eski şifre silinir ve yeni şifre belirlemeniz istenir." if modul.etkin_durum()["duzey"] == 0
                                      else "şifre kaldırılır."))
        lisans.okuma_bolumu(st, con, modul.etkin_durum()["duzey"])
    st.markdown(f'<div class="fo-sahiplik">© {date.today().year} Dijital Eğitim. {SAHIPLIK}</div>', unsafe_allow_html=True)   # giriş ekranında da
    con.close()
    st.stop()


KAYIT_ACIK = kv.acik_mi(con)
# Şifresiz analiz (karar 22.11.2026): modül açıkken, YALNIZ programın kurulu olduğu bilgisayarda, oturum yokken program
# “Okulist Analiz” olarak salt okunur açılır (kayıt, öğrenci, öğretmen, satış ve muhasebe sayfaları yoktur; değişiklik yapılamaz).
# Ağdan / telefondan bağlanan her zaman kullanıcı adı ve şifreyle girer. Menüdeki “giriş” düğmesi giriş ekranını açar.
MODUL_ACIK, SIFRESIZ_ANALIZ = KAYIT_ACIK, False
_erisim_testi = modul.sinama("MAB_ERISIM_TESTI")          # yalnız testler: "yerel" | "uzak" (bağlantı adresini canlandırır)
YEREL_ERISIM = (_erisim_testi == "yerel") if _erisim_testi in ("yerel", "uzak") else     getattr(st.context, "ip_address", None) in (None, "127.0.0.1", "::1", "localhost")
# (21.12.2026): Okulist Kayıt ve üstünde (modül anahtarı düzey ≥ 1) program açılışta doğrudan GİRİŞ ekranını
# gösterir; şifresiz Okulist Analiz görünümü giriş ekranındaki “← Şifresiz Okulist Analiz'e dön” düğmesiyle açılır (giris_iste = False).
# Okulist Analiz (düzey 0) karşılaması aynen kalır. Çıkıştan sonra da giriş ekranı gelir.
if MODUL_ACIK:
    st.session_state.setdefault("giris_iste", True)
if MODUL_ACIK and YEREL_ERISIM and not st.session_state.get("giris_iste") and not st.session_state.get("kullanici")         and st.context.cookies.get("mab_kullanici") not in _kullanici_oturumlari():
    KAYIT_ACIK, SIFRESIZ_ANALIZ, PROGRAM_ADI, SIMGE = False, True, AD_ANALIZ, SIMGE_ANALIZ
    # sekme başlığı ve simgesi her çalıştırmada analiz adıyla (24.11.2026: ilk tıklamadan sonra başlık modüllü adına dönüyordu)
    st.set_page_config(page_title=AD_ANALIZ, page_icon=str(SIMGE_ANALIZ) if SIMGE_ANALIZ.exists() else "📊", layout="wide")
# Arka plan: Okulist modülleri açıkken ayrı seçim (varsayılan Dünya görseli, belirginlik %20, saydamlık %10); giriş ekranında da görünür
gorunum.varsayilanlari_bir_kez_uygula(con)
_gorunum = gorunum.ayarlar(con, modul=KAYIT_ACIK)
_arka_plan = gorunum.arka_plan_css(_gorunum["desen"], _gorunum["yogunluk"], _gorunum["saydamlik"], koyu=tema.tarayici_koyu())
if _arka_plan:
    st.markdown(f"<style>{_arka_plan}</style>", unsafe_allow_html=True)
# Koyu görünüm (V.1.1.6): tarayıcı koyu çiziyorsa programın sabit açık renkleri çevrilir; Açık'ta hiçbir şey eklenmez
if tema.css_katmani():
    st.markdown(f"<style>{tema.css_katmani()}</style>", unsafe_allow_html=True)
# Türkçeleştirme ve şifre kutusu göz düğmesinin Tab dışı kalması giriş / ilk şifre ekranlarında da (onlar st.stop eder; 14.12.2026)
st.html(TURKCE_JS + tema.OTOMATIK_JS + arayuz.TARIH_JS, unsafe_allow_javascript=True)      # + varsayılan Açık (V.1.1.6; işletim sistemi koyuysa)
# Yarım kurulum: uyarı lisans ve giriş ekranlarından ÖNCE görünür; eksik dosya varken ilk açılış akışı (lisans kabulü,
# ilk şifre) başlamaz – eksik kurulum yanlışlıkla “Okulist Analiz” olarak ilk kez kurulmuş sayılmasın
_YARIM_BOLUMLER = bolumler.yarim_bolumler()
for _yb, _eksik in _YARIM_BOLUMLER:
    st.warning(f"Program klasöründe “{_yb}” bölümünün bazı dosyaları eksik ({', '.join(_eksik[:5])}{' …' if len(_eksik) > 5 else ''}); bu bölüm "
               "kapalı. Programı güncelleme paketiyle ya da tam paketle yeniden kurun.", icon="⚠️")
# Ürün paketleri (15.12.2026): anahtar daha üst ürünü açıyor ama o ürünün dosyaları kurulu değilse ne yapılacağı söylenir
if modul.etkin_durum()["paket_ileti"] and not _YARIM_BOLUMLER:       # Tam anahtarı, Muhasebe bölümleri olmayan pakette (25.12.2026)
    st.info(modul.etkin_durum()["paket_ileti"], icon="ℹ️")
_anahtar_duzey, _kurulu_urun = modul.etkin_durum()["duzey"], gn.kurulu_duzey()
if _anahtar_duzey > _kurulu_urun and not _YARIM_BOLUMLER:
    st.info(f"Modül anahtarınız **{gn.URUN_ADLARI[_anahtar_duzey]}** bölümlerini açıyor; bu bilgisayarda **{gn.URUN_ADLARI[_kurulu_urun]}** "
            f"dosyaları kurulu. " + ("Okulist Tam paketini" if _anahtar_duzey == 3 else "Son güncelleme paketini")
            + " Ayarlar › Program güncelleme'den kurun.", icon="ℹ️")
if _YARIM_BOLUMLER and (lisans.sorulmali(con, modul.etkin_durum()["duzey"], yerel=YEREL_ERISIM) or (not KAYIT_ACIK and not vt.sifre_var(con))):
    st.error("Kurulum eksik olduğu için ilk açılış (lisans kabulü / ilk şifre) başlatılmadı. Programı güncelleme paketiyle ya da tam "
             "paketle yeniden kurup yeniden açın; verileriniz değişmez.")
    con.close()
    st.stop()
if modul.etkin_durum()["duzey"] == 0:
    lisans_denetimi()
giris_denetimi()
if modul.etkin_durum()["duzey"]:
    lisans_denetimi()
KULLANICI = st.session_state.get("kullanici") if KAYIT_ACIK else None
# Açık / Koyu (V.1.1.6): girişli kipte kullanıcının, kullanıcısız kipte kurulumun seçimi; tarayıcı farklı çiziyorsa bir kez yenilenir
tema.uygula(con, KULLANICI if KAYIT_ACIK else None, bilinen=bool(KULLANICI) or not KAYIT_ACIK)
# Okul Yılı (V.1.2): stil katmanı ve yerleşim çerçevesi yalnız seçiliyken; sağ tıkla açılan fatura penceresinde (yalnız fatura) yoktur
OKUL_YILI = tema.okul_yili_mi() and st.query_params.get("gorunum") != "1"
if OKUL_YILI:
    okul_yili.css_yaz()
# (14.12.2026): çerez betikleri her çalıştırmada var olan sabit yerlere yazılır. Önceden betik öğesi yalnız girişten
# sonraki ilk çizimde vardı; sonraki çalıştırmada kalkınca altındaki bütün öğelerin sırası kayıyor, sayfa baştan kuruluyor ve yazılan
# kutudan odak düşüyordu (Kullanıcılar ve roller'de Tab "Çıkış"a gidiyordu).
_CEREZ_YERI_K, _CEREZ_YERI_O = st.empty(), st.empty()
if st.session_state.get("kullanici_cerezi"):
    # Yük testi (26.11.2026): girişten sonra açılış sayfasına geçilecekse (destek → Ürün satışı) bu çalışma yarıda kesilir ve çerez
    # tarayıcıya hiç yazılmıyordu – sayfa yenilenince şifre isteniyordu. Geçiş bekliyorsa çerez geçilen sayfada yeniden yazılır.
    _cerez = (st.session_state["kullanici_cerezi"] if st.session_state.get("_acilis_sayfasi") or st.session_state.get("_istenen_sayfa")
              else st.session_state.pop("kullanici_cerezi"))
    _CEREZ_YERI_K.html(f"<script>document.cookie = 'mab_kullanici={_cerez}; path=/; SameSite=Strict' + (location.protocol === 'https:' ? '; Secure' : '');</script>",
                       unsafe_allow_javascript=True)
if KAYIT_ACIK:
    try:
        _kc = kv.baglan()
        kys.gunluk_yedek(_kc)
        _kc.close()
    except Exception:       # yedek alınamasa da program açılır
        pass
if st.session_state.get("giris_cerezi"):      # girişten sonraki ilk çizimde çerez tarayıcıya yazılır
    # istenen sayfaya geçilecekse bu çalışma yarıda kesilir: çerez geçilen sayfada yeniden yazılsın diye silinmez
    _ocerez = (st.session_state["giris_cerezi"] if st.session_state.get("_istenen_sayfa") else st.session_state.pop("giris_cerezi"))
    _CEREZ_YERI_O.html(f"<script>document.cookie = 'mab_oturum={_ocerez}; path=/; SameSite=Strict' + (location.protocol === 'https:' ? '; Secure' : '');</script>",
                       unsafe_allow_javascript=True)

# Sol menü: st.navigation (gizli) + bölüm başlıklı st.page_link listesi. Sayfa fonksiyonları aynen çalışır.
VERISIZ_ACILAN = {"ana", "sozlesmetakvimi", "yukle", "kurum", "satis", "personel", "kayitucreti", "ayarlar", "merkez"}   # fatura yokken de açılan sayfalar
MENU = [  # (bölüm başlığı, [(anahtar, menü adı, simge, sayfa fonksiyonu, adres)])
    (None, [("ana", "Ana sayfa", ":material/home:", sayfa_ana, "ana-sayfa")]),
    # Analiz / Bütçe / Veri / Ayarlar
    ("Analiz", [("harcama", "Harcama", ":material/bar_chart:", sayfa_harcama, "harcama"),
                ("firma", "Firma", ":material/storefront:", sayfa_firma, "firma"),
                ("satis", "Satış ve öğrenci", ":material/point_of_sale:", sayfa_satis, "satis-analizi"),
                ("sabit", "Sabit kıymet", ":material/inventory_2:", sayfa_sabit, "sabit-kiymet"),
                # Faturalar ve Kalemler Veri'den buraya (karar 12.12.2026): Sabit kıymet ile İkazlar arasında; anahtar ve adres aynı
                ("faturalar", "Faturalar", ":material/receipt_long:", sayfa_faturalar, "faturalar"),
                ("kalemler", "Kalemler", ":material/list_alt:", sayfa_kalemler, "kalemler"),
                ("ikazlar", "İkazlar", ":material/report:", sayfa_ikazlar, "ikazlar")]),
    ("Bütçe", [("takip", "Bütçe – Gerçekleşen", ":material/query_stats:", sayfa_butce_takip, "butce-gerceklesen"),
               ("personel", "Personel", ":material/badge:", sayfa_personel, "personel"),
               ("butce", "Bütçe tablosu", ":material/table_chart:", sayfa_butce, "butce-tablosu"),
               ("kayitucreti", "Kayıt Ücreti", ":material/calculate:", sayfa_kayit_ucreti, "kayit-ucreti"),
               ("sozlesmetakvimi", "Sözleşme ve kira takvimi", ":material/event_upcoming:",
                lambda con, surum, durum, f: szs.sayfa(con, f, BAS_AY, excel_dugmesi), "sozlesme-takvimi")]),
    ("Veri", [("yukle", "Fatura yükle", ":material/upload_file:", sayfa_yukle, "fatura-yukle"),
              ("kurum", "Kurum bilgileri", ":material/domain:", sayfa_kurum, "kurum-bilgileri"),
              ("merkez", "Şube raporu", ":material/send:", sayfa_merkez, "merkez-raporu"),
              ("gruplar", "Gruplar", ":material/sell:", sayfa_gruplar, "gruplar")]),
    ("", [("ayarlar", "Ayarlar", ":material/settings:", sayfa_ayarlar, "ayarlar")]),
]
if mhs:                 # Fatura muhasebe dökümü (muhasebe bölümü): menüdeki yeri Veri ile Ayarlar arası (önceki sıra)
    mhs.bagla(ONERI_UYARISI=ONERI_UYARISI, SAG_TIK_IPUCU=SAG_TIK_IPUCU, acik_ikazlar=acik_ikazlar, excel_dugmesi=excel_dugmesi)
    MENU.insert(len(MENU) - 1, ("Muhasebe", [("muhasebe", "Fatura muhasebe dökümü", ":material/menu_book:",
                                              lambda con, surum, durum, f: mhs.sayfa_muhasebe(con, surum, durum, f, kayit_acik=KAYIT_ACIK), "muhasebe"),
                                             # ay kapatmanın TEK yeri, menüde kendi adıyla (20.12.2026)
                                             ("aykapanis", "Ay kapanışı", ":material/event_available:",
                                              lambda con, surum, durum, f: mhs.sayfa_ay_kapanisi(con, surum, durum, f, kayit_acik=KAYIT_ACIK),
                                              "ay-kapanisi")]))
# Analiz sayfaları: modül açıkken “İzleyici” bunlarda yalnız görür (düğmeler, yükleme, düzenleme pasif – arayuz.salt_okunur_yamasi)
ANALIZ_ANAHTARLARI = {a for _, ogeler in MENU for a, *_ in ogeler} - {"ana"}
ANALIZ_SALT_OKUNUR = bool((KAYIT_ACIK and KULLANICI and not kv.izin(KULLANICI, "analiz_yaz")) or SIFRESIZ_ANALIZ)
if SIFRESIZ_ANALIZ:              # ayarlar (şifre, yedek, modül) yalnız girişle
    MENU = [(b_, [o for o in og if o[0] != "ayarlar"]) for b_, og in MENU]
    MENU = [(b_, og) for b_, og in MENU if og]
arayuz.salt_okunur_yamasi()


# Ücretli bölümlerin menüleri yalnız dosyaları varken kurulur (kayit_menu.py; açık kopyada hiç oluşmaz – 15.12.2026)
KAYIT_MENU = kme.kayit_menusu(kys, kgs, kds, egs, sts, yms, kv, KULLANICI, KAYIT_ACIK) if kme and kys else []
ANALIZ_YETKISI = (not KAYIT_ACIK) or kv.izin(KULLANICI, "analiz")
# Muhasebe bölümü (fatura fiş dökümü, deftere kaydedildi, ay kapanış kontrolü) yalnız kullanıcı girişiyle açılan kipte ve Okulist Tam'da
# görünür
if not KAYIT_ACIK or not kv.ay_kapanisi_acik():
    MENU = [(bolum, ogeler) for bolum, ogeler in MENU if bolum != "Muhasebe"]
if KAYIT_ACIK:
    MENU = (MENU[:1] + KAYIT_MENU + MENU[1:]) if ANALIZ_YETKISI else (MENU[:1] + KAYIT_MENU)      # ana sayfa (özet) herkese açık
    VERISIZ_ACILAN |= {a for _, ogeler in KAYIT_MENU for a, *_ in ogeler}
# Bölüm sırası (karar 06.12.2026): Ürün satışı Veri'nin altında, Yemekhane en sonda; Ana sayfa üstte, Ayarlar altta. Görünmeyen bölüm atlanır, sıra aynı kalır.
MENU_SIRASI = kme.MENU_SIRASI if kme else [None, "Muhasebe", "Bütçe", "Analiz", "Veri", "Ayarlar", ""]
MENU = sorted(MENU, key=lambda b_: MENU_SIRASI.index(b_[0]) if b_[0] in MENU_SIRASI else len(MENU_SIRASI))
# Menü sadeleştirme (karar 11.12.2026): 9 bölüm → 7. Sayfalar, adresler, anahtarlar ve izinler AYNI; yalnız gruplama ve bölüm adı değişir.
# Ön muhasebe + Muhasebe → Muhasebe; Bütçe + Analiz → Bütçe ve analiz; Veri + Kayıt ayarları + Ayarlar → Veri ve ayarlar. Kayıt ve Ürün satışı ayrı kalır.
_YENI_BOLUM = {**(kme.YENI_BOLUM if kme else {}), "Bütçe": "Bütçe ve analiz", "Analiz": "Bütçe ve analiz", "Veri": "Veri ve ayarlar", "Ayarlar": "Veri ve ayarlar",
               "": "Veri ve ayarlar"}
_AYAR_SAYFALARI = (kme.AYAR_SAYFALARI if kme else ()) + ("ayarlar",)
YENI_MENU_SIRASI = kme.YENI_MENU_SIRASI if kme else [None, "Muhasebe", "Bütçe ve analiz", "Veri ve ayarlar", "Ayarlar"]


def _menu_grupla(menu):
    yeni = {}
    for b_, og in menu:
        for o in og:
            yeni.setdefault("Veri ve ayarlar" if o[0] in _AYAR_SAYFALARI else _YENI_BOLUM.get(b_, b_), []).append(o)
    if "Veri ve ayarlar" in yeni:
        yeni["Veri ve ayarlar"].sort(key=lambda o: o[0] in _AYAR_SAYFALARI and 1 + _AYAR_SAYFALARI.index(o[0]))     # ayar sayfaları sonda
        if all(o[0] in _AYAR_SAYFALARI for o in yeni["Veri ve ayarlar"]):      # yalnız ayar sayfası gören rolde bölümün adı “Ayarlar”
            yeni["Ayarlar"] = yeni.pop("Veri ve ayarlar")
    return sorted(yeni.items(), key=lambda b_: YENI_MENU_SIRASI.index(b_[0]) if b_[0] in YENI_MENU_SIRASI else len(YENI_MENU_SIRASI))


MENU = _menu_grupla(MENU)
# Giriş yapan rolün asıl bölümü açık gelir, öbürleri kapalı (karar 11.12.2026); kullanıcının açıp kapattığı oturum boyunca hatırlanır.
try:
    ROL_BOLUMU = kme.ROL_BOLUMU.get(KULLANICI["rol"]) if kme and KULLANICI else None
except Exception:
    ROL_BOLUMU = None
# program içi yardım (“Soru sor”) – her kipte ve her rolde menünün sonunda
MENU = MENU + [("Yardım", [("yardim", "Yardım – soru sor", ":material/help:", yds.sayfa_yardim, "yardim")])]
VERISIZ_ACILAN.add("yardim")
VERISIZ_ACILAN.add("aykapanis")  # Muhasebe › Ay kapanışı (20.12.2026): faturası olmayan kurum da ayını kapatır
# Rolün açılış sayfası (Destek → Ürün satışı, Aşçı → Bugün; kayit_menu.varsayilan_sayfa); ana sayfa menüden açılabilir
VARSAYILAN_SAYFA = kme.varsayilan_sayfa(KULLANICI, MENU) if kme else "ana"


def sifresiz_yazilabilir():
    """Şifresiz görünüm YALNIZ sunucu bilgisayarın kendisinde açılır (YEREL_ERISIM); orada kurum sayıları ve şube tanımları girişsiz
    düzenlenebilir (karar 01.12.2026). Ağdan gelen bu görünümü hiç almaz; giriş yapmış İzleyici yine salt okunurdur."""
    return bool(SIFRESIZ_ANALIZ and YEREL_ERISIM)


@contextlib.contextmanager
def sunucuda_yazilabilir():
    """Salt okunur bir sayfanın içinde yalnız bu bölümü (ör. Faturalar › Şubesi belirsiz faturalar) sunucu bilgisayarda girişsiz açar."""
    if not sifresiz_yazilabilir():
        yield
        return
    onceki = st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR)
    st.session_state[arayuz.SALT_OKUNUR_ANAHTAR] = False
    st.session_state[vt.SIFRESIZ_YAZIM_ANAHTARI] = True
    try:
        yield
    finally:
        st.session_state[arayuz.SALT_OKUNUR_ANAHTAR] = onceki
        st.session_state[vt.SIFRESIZ_YAZIM_ANAHTARI] = False


SIFRESIZ_YAZILABILIR = {"kurum"}       # şifresiz görünümde sunucu bilgisayarda düzenlenebilen sayfalar (kurum sayıları + şubeler)


def _sayfa_calistirici(anahtar, fonk):
    def calistir():
        if ORNEKTE and anahtar not in ornek_okul.ACIK_SAYFALAR:
            st.title(secili_sayfa.title)
            st.info(ornek_okul.KAPALI_NEDEN.get(anahtar, ornek_okul.KAPALI), icon=":material/lock:")
            return
        sifresiz_yaz = sifresiz_yazilabilir() and anahtar in SIFRESIZ_YAZILABILIR
        salt = ANALIZ_SALT_OKUNUR and anahtar in ANALIZ_ANAHTARLARI and not sifresiz_yaz
        st.session_state[arayuz.SALT_OKUNUR_ANAHTAR] = salt
        st.session_state[vt.SIFRESIZ_YAZIM_ANAHTARI] = sifresiz_yaz
        if sifresiz_yaz:
            st.caption(":material/edit: Sunucu bilgisayardasınız: bu sayfada kurum sayıları ve şubeler giriş yapmadan düzenlenebilir.")
        if salt:
            st.caption(":material/visibility: Şifresiz görüntüleme: değişiklik düğmeleri kapalıdır. Değişiklik için soldaki düğmeyle giriş yapın."
                       if SIFRESIZ_ANALIZ else
                       ":material/visibility: Bu sayfayı yalnız görüntüleyebilirsiniz (İzleyici rolü); değişiklik düğmeleri kapalıdır.")
        if MODUL_ACIK and anahtar != "ayarlar":
            # Okulist modül anahtarı (14.12.2026): süre bitti / başka bilgisayar / bozuk her sayfada; ek süre ana sayfada ve oturumun ilk
            # sayfasında (kırmızı); yaklaşan bitiş (30 gün) yalnız ana sayfada (sarı)
            _md = modul.etkin_durum()
            if _md["saat_ileti"] and anahtar == "ana":
                st.warning(_md["saat_ileti"])
            if (_md["evre"] in ("bitti", "baska_bilgisayar", "bozuk") or (_md["evre"] == "uyari" and anahtar == "ana")
                    or (_md["evre"] == "ek_sure" and (anahtar == "ana"
                                                      or st.session_state.setdefault("_modul_uyarisi_sayfasi", anahtar) == anahtar))):
                # ek süre uyarısı oturumun ilk sayfasında o sayfa açık kaldıkça durur (bir çalıştırmada görünüp sonrakinde kalkarsa
                # altındaki öğelerin sırası kayar, sayfa baştan kurulur – 14.12.2026)
                ao.modul_durum_iletisi(_md)
        if _yarim := birim_ad.yarim_notu(con):          # yarım kalmış ad değişikliği: tamamlanana kadar her sayfada (V.1.2.1)
            st.error(arayuz.md_kacis(_yarim))
        if anahtar not in VERISIZ_ACILAN and not durum["fatura"]:
            st.info("Henüz fatura yüklenmedi. Sol menüden “Fatura yükle” sayfasına geçin.")
        else:
            try:
                fonk(con, surum, durum, f)
            except BaseException:
                if con.in_transaction:          # yarıda kalan sayfa veri tabanını kilitli bırakmaz; işlenmemiş yazma eskisi gibi düşer
                    con.rollback()
                raise
            finally:
                arayuz.Sekmeler.hepsini_kapat()      # sayfa erken döndüyse açık kalan sekme kapanır
                st.session_state[arayuz.SALT_OKUNUR_ANAHTAR] = False
                st.session_state[vt.SIFRESIZ_YAZIM_ANAHTARI] = False
    calistir.__name__ = fonk.__name__
    return calistir


SAYFA = {anahtar: st.Page(_sayfa_calistirici(anahtar, fonk), title=ad, icon=simge, url_path=adres,
                          default=anahtar == VARSAYILAN_SAYFA)
         for _, ogeler in MENU for anahtar, ad, simge, fonk, adres in ogeler}
st.session_state["kayit_sayfalar"] = SAYFA                            # ana sayfadaki özetin kısayolları için
st.session_state["kayit_sayfa_tahsilat"] = SAYFA.get("tahsilat")     # sözleşme ayrıntısındaki “tahsilat gir” kısayolu için
# Girişten sonra (V.1.1.5): giriş ekranı açılırken istenen sayfa, kullanıcının menüsünde varsa o açılır; yoksa role göre
# açılış sayfası. İstenen sayfa yalnız adres çubuğundaki sayfa adıdır (istenen_sayfayi_hatirla).
_istenen = st.session_state.pop("_istenen_sayfa", "")
_acilis = st.session_state.pop("_acilis_sayfasi", False)
_hedef = next((s for s in SAYFA.values() if _istenen and s.url_path == _istenen), None)
if _istenen and _hedef is None and _istenen not in ("arama", "fatura-ayrinti"):      # menüsünde yok: açılış sayfasında kısa not
    st.session_state["_sayfa_notu"] = True
if _hedef is None and _acilis and VARSAYILAN_SAYFA != "ana" and VARSAYILAN_SAYFA in SAYFA:
    _hedef = SAYFA[VARSAYILAN_SAYFA]
if _hedef is not None:
    st.switch_page(_hedef)
if _istenen:                  # geçiş yok: bu çalışmada yazılmış çerezler bekletilmez
    st.session_state.pop("kullanici_cerezi", None)
    st.session_state.pop("giris_cerezi", None)
# Menüde görünmeyen sayfa: tablolarda fatura satırına sağ tıklanınca ayrı pencerede açılır
if ANALIZ_YETKISI:
    SAYFA["fatura_ayrinti"] = st.Page(_sayfa_calistirici("fatura_ayrinti", sayfa_fatura_ayrinti), title="Fatura ayrıntısı",
                                      icon=":material/receipt:", url_path="fatura-ayrinti")
ARAMA_YETKISI = ANALIZ_YETKISI or (KAYIT_ACIK and kv.izin(KULLANICI, "gor"))      # Müdür yardımcısı / Destek öğrenci-veli arayamaz
if ARAMA_YETKISI:
    if KAYIT_ACIK:
        VERISIZ_ACILAN.add("arama")
    SAYFA["arama"] = st.Page(_sayfa_calistirici("arama", sayfa_arama), title="Arama", icon=":material/search:", url_path="arama")
secili_sayfa = st.navigation(list(SAYFA.values()), position="hidden")
if st.session_state.pop("_sayfa_notu", False):
    st.toast("Açmak istediğiniz sayfa yok ya da görme yetkiniz yok; "
             + ("ana sayfa açıldı." if VARSAYILAN_SAYFA == "ana" else "açılış sayfanız açıldı."), icon=":material/info:", duration="long")

# “Örnek okulla gez” (V.1.2, ornek_okul.py): giriş ve yetki denetimi bitti; örnek kipteki oturumda bundan sonra hayali okulun ayrı veritabanı
# okunur, ücretli bölümler kapalıdır. Sağ tıkla açılan fatura penceresi örneğin numarasını adresinde taşır.
if st.query_params.get("gorunum") == "1" and ANALIZ_YETKISI and ornek_okul.gecerli(st.query_params.get("ornek")):
    st.session_state[ornek_okul.ANAHTAR] = st.query_params["ornek"]
if ornek_okul.isaret_bosta() or (ornek_okul.ANAHTAR in st.session_state and not ANALIZ_YETKISI):
    con.close()          # örnek başka pencereden kapatılmış: örnek ekrandaki işlem gerçek veriye uygulanmadan sayfa yenilenir
    ornek_okul.cik(st.session_state)
    st.rerun()
ORNEKTE = ornek_okul.ornege_gec()
_MENU_KAPANIR = KAYIT_ACIK
if ORNEKTE:
    con.close()
    con = vt.baglan()
    surum, BAS_AY = vt.veri_surumu(con), dn.bas_ay(con)
    guncel, guncel_tarih = vt.guncel_usd(con)
    tum_birimler = vt.birimler(con)
    KAYIT_ACIK = MODUL_ACIK = False

# Okul Yılı'nda kenar menüsü yoktur: aynı öğeler çerçevenin yerlerine yazılır (_yer); Açık ve Koyu'da _yer hiçbir şey değiştirmez
_OY = okul_yili.cerceve(KULLANICI["tam_ad"] if KULLANICI else "Seçenekler") if OKUL_YILI else None


def _yer(ad):
    return getattr(_OY, ad) if _OY else contextlib.nullcontext()


with (_OY.betik if _OY else st.sidebar):
    ust_kutu = _OY.logo if _OY else st.container()     # program adı + kurum adı; süzgeçler okunduktan sonra doldurulur
    with _yer("hesap"):
        if KULLANICI:
            ku1, ku2 = st.columns([3, 1.4], vertical_alignment="center")
            ku1.caption(f"👤 **{KULLANICI['tam_ad']}** · {kv.ROLLER[KULLANICI['rol']]}")
            if ku2.button("Çıkış", key="cikis_dugmesi", width="stretch"):
                cikis_yap()
                st.rerun()
        elif SIFRESIZ_ANALIZ:
            st.caption("Şifresiz görüntüleme (yalnız bu bilgisayarda)")
            if st.button("🔐 Kullanıcı adıyla giriş", key="giris_iste_dugme", width="stretch"):
                st.session_state["giris_iste"] = True
                st.rerun()
    def _arama_degisti():
        # (21.12.2026): sonuçtan başka sayfaya geçince kutunun değeri bir an boş gelip eski sorguyla geri dolar;
        # bu “değişiklik” aramaya geri atlatmasın – yalnız son aranandan FARKLI yazı aramaya götürür
        if (st.session_state.get("genel_arama") or "").strip() != st.session_state.get("arama_sorgu"):
            st.session_state["arama_git"] = True
    with _yer("arama"):
        if ARAMA_YETKISI:
            genel_arama = st.text_input("Ara", key="genel_arama", label_visibility="collapsed",
                                        on_change=_arama_degisti,
                                        placeholder=(("🔍 Öğrenci, veli, fatura ara" if ANALIZ_YETKISI else "🔍 Öğrenci ya da veli ara")
                                        if KAYIT_ACIK else "🔍 Fatura no, firma ya da kalem ara")[2 if _OY else 0:])
        else:
            genel_arama = ""
    with _yer("son"):
        if KAYIT_ACIK and KULLANICI and kys is not None:      # kapalı açılır bölüm, menünün sırası değişmez
            kys.son_acilanlar_bolumu()
    with _yer("kurum"):
        if ANALIZ_YETKISI:
            secili_birimler = st.multiselect("Kurum / şube", tum_birimler, placeholder="Kurum / şube: hepsi",
                                             key="birim_secimi", label_visibility="collapsed")
        else:
            secili_birimler = []
    menu_kutu = st.container()    # menü
    with _yer("hesap"):
        st.divider()
        if ANALIZ_YETKISI:              # fatura analizi görmeyen rollere (Kayıt, Ön kayıt) TL/USD seçimi ve kur bilgisi gösterilmez
            olcu_adi = st.radio("Tutarlar", list(OLCULER), key="olcu",
                                help="USD ve bugünkü TL, enflasyonun etkisini gidererek yıllar arası "
                                     "karşılaştırmayı anlamlı kılar.")
        else:
            olcu_adi = list(OLCULER)[0]
    f = (tuple(sorted(secili_birimler)), OLCULER[olcu_adi], guncel)
    durum = a(surum, "genel_durum", f)
    with _yer("hesap"):
        if ANALIZ_YETKISI:
            st.divider()
            if durum["fatura"]:
                st.caption(f"{tl(durum['fatura'])} fatura · {arayuz.tr_tarih(durum['ilk'])} – {arayuz.tr_tarih(durum['son'])}")
            else:
                st.caption("Henüz fatura yüklenmedi.")
            if guncel_tarih:
                st.caption(f"Güncel kur: {tl(guncel, 4)} TL ({arayuz.tr_tarih(guncel_tarih)})")
        st.divider()
        with (st.expander if _OY else st.popover)("❓ Nasıl kullanılır, terimler", width="stretch"):      # açılır kutu içinde açılır kutu olmaz
            # rolün göreceği bölümler (kayıt bölümünün yardım dosyası); bölüm yoksa yalnız analiz metni
            st.markdown(ykt.nasil_kullanilir(kv, KULLANICI, ANALIZ_YETKISI, yardim_metni()) if KAYIT_ACIK and ykt else yardim_metni())
        st.caption(f"© {date.today().year} Dijital Eğitim. {SAHIPLIK} · Sürüm {vt.PROGRAM_SURUMU}")
    st.html(SAG_TIK_JS, unsafe_allow_javascript=True)
    st.html(f"<script>window.__okulistOrnek = '{st.session_state[ornek_okul.ANAHTAR] if ORNEKTE else ''}';</script>", unsafe_allow_javascript=True)
    st.html(KISAYOL_JS, unsafe_allow_javascript=True)
    st.html(TURKCE_JS, unsafe_allow_javascript=True)
    # dar ekranda büyük tutarlar kesilmesin (ör. "4.472.…"): özet sayılarının yazısı kartın kendi genişliğine göre küçülür (V.1.1.4, sınama
    # kural gorunum.py'de; buradaki ekran genişliğine bağlı kural kartın içindeki yazıyı büyütüyordu – iç öğe kartın boyunu alır)
    st.markdown("<style>[data-testid='stMetricValue'] > div { font-size: inherit !important; }</style>", unsafe_allow_html=True)

# Genel arama: kutuya yeni bir şey yazılınca Arama sayfası açılır
# (sayfa değişiminin hemen ardından kutunun değeri bir an boş gelebilir; sorgu bu yüzden ayrı saklanır)
# Yalnız kutunun içeriği DEĞİŞTİĞİNDE (yazıp Enter / kutudan çıkınca) arama sayfasına geçilir; başka bir sayfada tablo
# satırına tıklamak gibi işlemler kutuda eski bir yazı kalsa da arama sayfasına atlamaz.
_ham = genel_arama.strip()
if st.session_state.pop("arama_git", False) and _ham and "arama" in SAYFA:
    st.session_state["arama_sorgu"] = _ham
    st.switch_page(SAYFA["arama"])

with ust_kutu:
    if secili_birimler:
        kurum_adi = ", ".join(secili_birimler)
    elif len(tum_birimler) == 1:
        kurum_adi = tum_birimler[0]
    elif tum_birimler:
        kurum_adi = f"Tüm kurumlar ({len(tum_birimler)})"
    elif KAYIT_ACIK:          # fatura yüklenmemiş ama kayıt modülünde şirket tanımlı
        try:
            _sirketler = kv.aktif_sirket_adlari()
        except Exception:
            _sirketler = []
        kurum_adi = (_sirketler[0] if len(_sirketler) == 1 else f"{len(_sirketler)} şirket") if _sirketler else "Henüz kurum yok"
    else:
        kurum_adi = "Henüz kurum yok"
    _ulogo = urun_logo_yolu()
    if _OY:
        okul_yili.logo_yaz(_OY.logo, modul.logo_yolu(PROGRAM_ADI, True), PROGRAM_ADI)
        _OY.kurum_adi.markdown(f'<p class="fo-kurum">{html.escape(kurum_adi)}</p>', unsafe_allow_html=True)
    elif _ulogo:        # ürün logosu (adı içinde); altında kurum adı
        st.markdown(f'<div class="fo-ust-logo" style="padding:.1rem .3rem .3rem .3rem"><img src="data:image/png;base64,'
                    f'{base64.b64encode(_ulogo.read_bytes()).decode()}" alt="{html.escape(PROGRAM_ADI)}" title="{html.escape(PROGRAM_ADI)}" '
                    f'style="width:100%;max-width:230px;height:auto;display:block">'
                    f'<p class="fo-kurum">{html.escape(kurum_adi)}</p></div>', unsafe_allow_html=True)
    else:               # logo dosyası yok: simge + yazılı ad (önceki görünüm)
        logo = (f'<img src="data:image/png;base64,{base64.b64encode(SIMGE.read_bytes()).decode()}" alt="">'
                if SIMGE.exists() else "")
        st.markdown(f'<div class="fo-ust">{logo}<div><p class="fo-baslik">{PROGRAM_ADI}</p>'
                    f'<p class="fo-kurum">{html.escape(kurum_adi)}</p></div></div>', unsafe_allow_html=True)
# ---------------------------------------------------------------- menü sadeleştirme
# Sık kullanılanlar: kullanıcının sabitlediği sayfalar menünün üstünde (kişiye özel; girişsiz kipte bilgisayara özel).
SIK_EN_COK = 6


def _sik_anahtar():
    return f"sik|{KULLANICI['ad']}" if KULLANICI else None


def sik_oku():
    try:
        if KULLANICI:
            _kc = kv.baglan()
            try:
                ham = kv.ayar(_kc, _sik_anahtar(), "")
            finally:
                _kc.close()
        else:
            ham = vt.ayar_oku(con, "sik_kullanilan") or ""
    except Exception:
        ham = ""
    return [a for a in str(ham).split(",") if a in SAYFA and a != "ana"][:SIK_EN_COK]


def sik_yaz(liste):
    deger = ",".join(liste[:SIK_EN_COK])
    if KULLANICI:
        _kc = kv.baglan()
        try:
            kv.ayar_yaz(_kc, _sik_anahtar(), deger)
        finally:
            _kc.close()
    else:
        vt.ayar_yaz(con, "sik_kullanilan", deger)
        con.commit()     # vt.ayar_yaz işlemi kapatmaz: hemen ardından st.rerun geldiği için yazı kayboluyordu (düzey 0; 14.12.2026)


SIK = [] if ORNEKTE else sik_oku()
_MENU_OGE_SAYISI = sum(len(og) for _, og in MENU)
# İstek (23.11.2026): Okulist Analiz'de (modül kapalı ya da şifresiz kip) bölümler hep açık; modüller açıkken
# kapalı gelir, istenince açılır (etkin sayfanın bölümü açık). Az sayfası olan rollerde (müdür yardımcısı, destek) yine hep açık.
ACILIR_MENU = _MENU_KAPANIR and _MENU_OGE_SAYISI > 10


def _bolum_acik(bolum, ogeler):
    """Bölüm açık mı? Etkin sayfanın bölümü her zaman açık; diğerleri kullanıcının bıraktığı gibi (oturum boyunca), başlangıçta kapalı."""
    if not ACILIR_MENU or not bolum or bolum == "Yardım":
        return True
    if any(SAYFA[a].url_path == secili_sayfa.url_path for a, *_ in ogeler):
        return True
    return bool(st.session_state.get(f"menu_ac|{bolum}", bolum == ROL_BOLUMU))


with menu_kutu:
    bekleyen_ikaz = acik_ikazlar(surum, f)[0] if durum["fatura"] and ANALIZ_YETKISI else 0

    def _menu_etiketi(anahtar, ad):
        return f"{ad} :red-background[{bekleyen_ikaz}]" if anahtar == "ikazlar" and bekleyen_ikaz else ad
    if _OY:              # aynı (izinlerle süzülmüş) MENU: bölümler çubukta, açık bölümün sayfaları üst sekmede
        okul_yili.menu_ciz(_OY, MENU, SAYFA, secili_sayfa, _menu_etiketi)
        if KAYIT_ACIK and KULLANICI:      # yıl şeridi: tarih kutuları çizilmeden önce, yalnız Okul Yılı'nda
            ysr.ciz(_OY.serit, next((a_ for a_ in SAYFA if SAYFA[a_].url_path == secili_sayfa.url_path), None), kv, KULLANICI)
    _tum = {a: (ad, simge) for _, og in MENU for a, ad, simge, *_ in og}
    with _yer("sik"):
        if SIK:
            with st.container(key="menusik"):
                st.markdown('<div class="fo-menu-baslik">Sık kullanılanlar</div>', unsafe_allow_html=True)
                for anahtar in SIK:
                    if anahtar in _tum:
                        st.page_link(SAYFA[anahtar], label=_tum[anahtar][0], icon=_tum[anahtar][1])
    for b_no, (bolum, ogeler) in enumerate([] if _OY else MENU):
        with st.container(key=gorunum.menu_bolum_anahtari(bolum)):
            acik_mi_ = _bolum_acik(bolum, ogeler)
            if bolum and ACILIR_MENU and bolum != "Yardım":
                etkin = any(SAYFA[a].url_path == secili_sayfa.url_path for a, *_ in ogeler)
                if st.button(("▾ " if acik_mi_ else "▸ ") + bolum + ("" if acik_mi_ else f"  ·  {len(ogeler)}"), key=f"menubas_{b_no}", type="tertiary",
                             disabled=etkin, help=None if etkin else ("Bölümü kapat" if acik_mi_ else "Bölümü aç")):
                    st.session_state[f"menu_ac|{bolum}"] = not acik_mi_
                    st.rerun()
            elif bolum:
                st.markdown(f'<div class="fo-menu-baslik">{bolum}</div>', unsafe_allow_html=True)
            if not acik_mi_:
                continue
            for anahtar, ad, simge, _, _ in ogeler:
                etiket = _menu_etiketi(anahtar, ad)
                if SAYFA[anahtar].url_path == secili_sayfa.url_path:     # etkin sayfa vurgulanır
                    with st.container(key=f"menuaktif_{anahtar}"):
                        st.page_link(SAYFA[anahtar], label=etiket, icon=simge)
                else:
                    st.page_link(SAYFA[anahtar], label=etiket, icon=simge)
    _etkin = next((a for a in SAYFA if SAYFA[a].url_path == secili_sayfa.url_path), None)
    with _yer("sik"):
        if _etkin and _etkin in _tum and _etkin != "ana" and not SIFRESIZ_ANALIZ and not ORNEKTE:
            if _etkin in SIK:
                if st.button("★ Sık kullanılanlardan çıkar", key="sik_dugme_cikar", type="tertiary", width="stretch"):
                    sik_yaz([a for a in SIK if a != _etkin]); st.rerun()
            elif len(SIK) < SIK_EN_COK:
                if st.button("☆ Bu sayfayı sık kullanılanlara ekle", key="sik_dugme_ekle", type="tertiary", width="stretch",
                             help=f"Menünün üstünde en çok {SIK_EN_COK} sayfa sabitlenir."):
                    sik_yaz(SIK + [_etkin]); st.rerun()

if vt.ayar_oku(con, "eski_veri_silindi") == "1":
    st.warning("Program güncellendi. Yeni analizler için faturaların bir kez daha okunması "
               "gerekiyor; önceki kayıtlar temizlendi. “Fatura yükle” sayfasından yeniden yükleyin.")

ao.bekleyen_gecis_uygula()           # başka ekrandan "şunu aç" denince seçili gelecek değerler
if SIFRESIZ_ANALIZ:                  # sekme başlığı analiz adına döner; giriş düğmesi yalnız kenar menüde (istek 23.11.2026)
    _ikon = base64.b64encode(SIMGE_ANALIZ.read_bytes()).decode() if SIMGE_ANALIZ.exists() else ""
    st.html(f"<script>document.title = {AD_ANALIZ!r};"
            + (f"document.querySelectorAll(\"link[rel~='icon']\").forEach(function (l) {{ l.href = 'data:image/png;base64,{_ikon}'; }});" if _ikon else "")
            + "</script>", unsafe_allow_javascript=True)
if ORNEKTE and ornek_okul.serit(dugme=st.query_params.get("gorunum") != "1"):
    con.close()
    ornek_okul.cik(st.session_state)
    st.switch_page(SAYFA["ana"])
secili_sayfa.run()
st.markdown(f'<div class="fo-sahiplik">© {date.today().year} Dijital Eğitim. {SAHIPLIK}</div>',
            unsafe_allow_html=True)

con.close()
