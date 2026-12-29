"""“Okul Yılı” görünümü (V.1.2, 1. aşama): Açık temanın üstüne konan renk / yazı katmanı ve yerleşim çerçevesi.

Seçim tema.py'dedir (Ayarlar › Görünüm › Renk düzeni). Bu modül yalnız ekran çerçevesini çizer; hiçbir hesap, kayıt ya da yetki kararı
vermez: bölüm ve sayfa listesi app.py'nin izinlerle süzülmüş MENU'südür, sayfa nesneleri aynı SAYFA sözlüğündendir. Seçili değilken
bu modülden sayfaya hiçbir şey yazılmaz.

Yerleşim: solda dar bölüm çubuğu (telefonda altta), üstte lacivert şerit (logo, arama, kurum / şube, kısayollar, hesap), altında açık
bölümün sayfa sekmeleri. Sığmayan sekmeler ve telefonda sığmayan bölümler “Diğer” düğmesinin altındadır. Hangi öğenin hangi genişlikte
“Diğer”e ineceği yazı uzunluğundan hesaplanır ve CSS genişlik kuralı olarak yazılır (sunucu pencere genişliğini bilmez).
"""

import base64
import html
import json
import re
from types import SimpleNamespace

# Taslaktaki renkler (Inceleme_V116\\yeni_gorunum). Yazı / zemin çiftleri CIFTLER'de; karşıtlık okul_yili_testler.py'de ölçülür.
RENK = {"kap": "#1B4B82", "kap2": "#143B69", "zemin": "#EFF3F8", "kagit": "#FFFFFF", "cizgi": "#D3DDE8", "ince": "#E6ECF3", "yazi": "#15273A",
        "soluk": "#52677D", "kirmizi": "#BF2F27", "yesil": "#1A6B51", "sari": "#F2B53A", "kenar": "#A9BACB", "acik_yazi": "#D5E2F1",
        "secili": "#E3EDF8", "uzerinde": "#F5F9FD"}
CIFTLER = [("yazi", "kagit"), ("yazi", "zemin"), ("yazi", "secili"), ("yazi", "uzerinde"), ("soluk", "kagit"), ("soluk", "zemin"),
           ("kap", "kagit"), ("kap", "zemin"), ("kap2", "kagit"), ("kap2", "secili"), ("kagit", "kap"), ("kagit", "kap2"), ("acik_yazi", "kap"),
           ("acik_yazi", "kap2"), ("kirmizi", "kagit"), ("kirmizi", "zemin"), ("yesil", "kagit"), ("yesil", "zemin")]

RAY = 88                  # bölüm çubuğunun genişliği (piksel)
TELEFON = 700             # bu genişlikte ve altında bölüm çubuğu ekranın altındadır
TELEFON_BOLUM = 4         # telefonda çubukta görünen bölüm sayısı (gerisi “Diğer”de)

# Bölüm adları menüdekiyle aynıdır (yardım metinleri bu adları kullanır); yalnız simge buradan gelir
_SIMGE = {None: "home", "Kayıt": "school", "Muhasebe": "account_balance", "Eğitim": "menu_book", "Bütçe ve analiz": "bar_chart",
          "Ürün satışı": "shopping_bag", "Yemekhane": "restaurant", "Veri ve ayarlar": "tune", "Ayarlar": "tune", "Yardım": "help"}


def bolum_adi(bolum):
    return bolum or "Ana sayfa"


def bolum_simgesi(bolum):
    return f":material/{_SIMGE.get(bolum, 'folder')}:"


def duz(etiket):
    """Etiketin ekranda görünen yazısı (renkli rozet işaretleri atılmış)."""
    return re.sub(r":[a-z]+(?:-background)?\[([^\]]*)\]", r"\1", etiket)


def _sekme_genisligi(etiket):
    """Üst sekmenin yaklaşık genişliği (15 piksel yazı; güvenli tarafta kalır)."""
    return round(len(duz(etiket)) * 7.7) + 26 + (12 if etiket != duz(etiket) else 0)


def sekme_kurallari(ogeler, etkin):
    """Üst sekmelerin genişlik kuralları: [(anahtar, en az pencere genişliği)] ve hepsinin sığdığı genişlik. Etkin sayfa hep görünür
    (kuralı yoktur); öbürleri soldan sağa sığdığı kadar görünür, gerisi “Diğer”dedir. ogeler: [(anahtar, etiket)]."""
    en = {a: _sekme_genisligi(e) for a, e in ogeler}
    diger, bosluk = 90, 2 * 24 + 8
    hepsi = sum(en.values()) + bosluk
    kural, toplam, etkin_gecti = [], bosluk + diger, False
    for a, _ in ogeler:
        toplam += en[a]
        if a == etkin:
            etkin_gecti = True
            continue
        kural.append((a, min(hepsi, toplam + (0 if etkin_gecti or etkin not in en else en[etkin]))))
    return kural, hepsi


def telefon_bolumleri(bolumler, etkin):
    """Telefonda çubukta duran bölümler. Hepsi sığıyorsa hepsi; sığmıyorsa ilk dördü, etkin bölüm bunlarda yoksa sonuncunun yerine o."""
    if len(bolumler) <= TELEFON_BOLUM + 1:
        return list(bolumler)
    ilk = list(bolumler[:TELEFON_BOLUM])
    if etkin in bolumler and etkin not in ilk:
        ilk[-1] = etkin
    return ilk


def _kutu(anahtar):
    """Kutunun kendisi ve Streamlit'in onu saran dış kutusu (yalnız içteki gizlenirse dıştaki boşluk bırakır)."""
    return f":is(.st-key-{anahtar}, [data-testid=\"stLayoutWrapper\"]:has(> .st-key-{anahtar}))"


def _sekme_css(ogeler, etkin):
    """Bir pencere genişliği hem çubuklu (geniş) hem çubuksuz (telefon) yerleşimde olabilir: iki kural ayrı yazılır."""
    kural, hepsi = sekme_kurallari(ogeler, etkin)
    k = []
    for a, gerek in kural:
        gizle, goster = f"{_kutu(f'oysek_{a}')} {{ display: none !important; }}", f"{_kutu(f'oydsek_{a}')} {{ display: none !important; }}"
        for bas, son, ray in ((TELEFON + 1, None, RAY), (0, TELEFON, 0)):
            sinir = gerek + ray
            alt = f"(min-width: {bas}px)" if bas else f"(max-width: {son}px)"
            if son is None or sinir <= son:            # sığdığı yerde “Diğer”deki kopyası gizli
                k.append(f"@media {alt} and (min-width: {sinir}px) {{ {goster} }}")
            if sinir > bas:                            # sığmadığı yerde sekmedeki hâli gizli
                k.append(f"@media {alt} and (max-width: {sinir - 1}px) {{ {gizle} }}")
    k.append(f"@media (min-width: {max(hepsi + RAY, TELEFON + 1)}px) {{ .st-key-oy_sekme_diger {{ display: none !important; }} }}")
    if hepsi <= TELEFON:
        k.append(f"@media (min-width: {hepsi}px) and (max-width: {TELEFON}px) {{ .st-key-oy_sekme_diger {{ display: none !important; }} }}")
    if etkin:
        k.append(f".st-key-oysek_{etkin} [data-testid=\"stPageLink-NavLink\"] {{ border-bottom-color: {RENK['kap']} !important; }}\n"
                 f".st-key-oysek_{etkin} [data-testid=\"stPageLink-NavLink\"] p {{ color: {RENK['yazi']} !important; font-weight: 700 !important; }}")
    return "\n".join(k)


def _ray_css(sayi, etkin_no, telefonda):
    k = []
    if etkin_no is not None:
        c = f".st-key-oyray_{etkin_no} [data-testid=\"stPageLink-NavLink\"]"
        k.append(f"{c}, {c}:hover {{ background: {RENK['kagit']} !important; }}\n"
                 f"{c} p, {c} [data-testid=\"stIconMaterial\"] {{ color: {RENK['kap2']} !important; font-weight: 650 !important; }}")
    gizli = [i for i in range(sayi) if i not in telefonda]
    if gizli:
        k.append(f"@media (max-width: {TELEFON}px) {{ " + ", ".join(_kutu(f"oyray_{i}") for i in gizli) + " { display: none !important; } }")
    else:
        k.append(".st-key-oy_ray > :last-child { display: none !important; }")
    return "\n".join(k)


def _st():
    import streamlit as st
    return st


def css_yaz():
    _st().markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def cerceve(hesap_adi):
    """Çerçevenin boş yerlerini kurar. Klavye sırası: bölümler → üst şerit → sayfa sekmeleri → sayfa. Dönen yerlere app.py, kenar
    menüsüne yazdığı aynı öğeleri yazar."""
    st = _st()
    y = SimpleNamespace()
    with st.container(key="oy_cerceve", gap=None):
        st.html('<a class="oy-gec" href="#oy-icerik">Menüyü geç, sayfaya git</a>')
        y.ray = st.container(key="oy_ray", gap=None)
        with st.container(key="oy_ust", horizontal=True, vertical_alignment="center", gap="small"):
            y.logo = st.container(key="oy_logo")
            y.arama = st.container(key="oy_arama")
            y.kurum = st.container(key="oy_kurum")
            with st.container(key="oy_dugmeler", horizontal=True, wrap=False, gap="small"):
                with st.popover("Kısayollar", icon=":material/bookmark:", key="oy_kisayol"):
                    y.sik = st.container()
                    y.son = st.container()
                y.hesap = st.popover(hesap_adi, icon=":material/account_circle:", key="oy_hesap")
                y.kurum_adi = y.hesap.container()
        y.serit = st.container(key="oy_serit", gap=None)          # yıl şeridi (yil_seridi.py; yalnız dört sayfada dolu)
        y.sekme = st.container(key="oy_sekmeler", horizontal=True, wrap=False, gap=None)
        y.betik = st.container(key="oy_betik", gap=None)          # görünmeyen betik ve stiller (açılır kutuda çalışmazlar)
        st.html('<span id="oy-icerik" tabindex="-1"></span>')
    return y


def logo_yaz(yer, logo_yolu, program_adi):
    """Lacivert şeritte ürün logosunun koyu zemin sürümü; dosyası yoksa programın adı."""
    st = _st()
    ad = html.escape(program_adi)
    with yer:
        if logo_yolu:
            st.html(f'<img class="oy-logo" src="data:image/png;base64,{base64.b64encode(logo_yolu.read_bytes()).decode()}" alt="{ad}" title="{ad}">')
        else:
            st.html(f'<span class="oy-ad">{ad}</span>')


def menu_ciz(y, menu, sayfalar, secili, etiketle=None):
    """Bölüm çubuğu ve açık bölümün üst sekmeleri. menu: izinlerle süzülmüş [(bölüm, [(anahtar, ad, simge, …)])]; sayfalar: anahtar → sayfa.
    Bölüm düğmesi o bölümün menüdeki ilk sayfasını açar. etiketle(anahtar, ad): sayaçlı etiket."""
    st = _st()
    etiketle = etiketle or (lambda a, ad: ad)
    etkin_sayfa = next((a for _, og in menu for a, *_ in og if sayfalar[a].url_path == secili.url_path), None)
    etkin_no = next((i for i, (_, og) in enumerate(menu) if any(o[0] == etkin_sayfa for o in og)), None)
    nolar = list(range(len(menu)))
    telefonda = telefon_bolumleri(nolar, etkin_no)

    def bolum_bagi(i):
        bolum, og = menu[i]
        st.page_link(sayfalar[og[0][0]], label=bolum_adi(bolum), icon=bolum_simgesi(bolum), width="stretch")

    with y.ray:
        for i in nolar:
            with st.container(key=f"oyray_{i}"):
                bolum_bagi(i)
        with st.container(key="oy_ray_diger"):
            with st.popover("Diğer", icon=":material/more_horiz:", key=f"oy_ray_ac_{etkin_sayfa}"):
                for i in nolar:
                    if i not in telefonda:
                        bolum_bagi(i)
    css = _ray_css(len(menu), etkin_no, telefonda)
    ogeler = [(o[0], etiketle(o[0], o[1])) for o in menu[etkin_no][1]] if etkin_no is not None else []
    if len(ogeler) > 1:
        with y.sekme:
            for a, etiket in ogeler:
                with st.container(key=f"oysek_{a}", width="content"):
                    st.page_link(sayfalar[a], label=etiket)
            with st.container(key="oy_sekme_diger", width="content"):
                with st.popover("Diğer", key=f"oy_sekme_ac_{etkin_sayfa}"):
                    for a, etiket in ogeler:
                        if a != etkin_sayfa:
                            with st.container(key=f"oydsek_{a}"):
                                st.page_link(sayfalar[a], label=etiket)
        css += "\n" + _sekme_css(ogeler, etkin_sayfa)
    else:
        css += "\n.st-key-oy_sekmeler { display: none !important; }"
    with y.betik:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
        st.html(_yer_betigi(etkin_sayfa, etkin_no), unsafe_allow_javascript=True)


def _yer_betigi(etkin_sayfa, etkin_no):
    """Ekran okuyucu için: bölge adları ve bulunulan sayfa / bölüm işareti (Streamlit bunları kendisi yazmaz)."""
    secili = json.dumps([f".st-key-oysek_{etkin_sayfa} a", f".st-key-oyray_{etkin_no} a"])
    return ("<script>(function () { var d = document, n = 0, s = " + secili + ";"
            " function yaz() { [['.st-key-oy_ray', 'Bölümler'], ['.st-key-oy_sekmeler', 'Bölümün sayfaları']].forEach(function (x) {"
            " var e = d.querySelector(x[0]); if (e) { e.setAttribute('role', 'navigation'); e.setAttribute('aria-label', x[1]); } });"
            " d.querySelectorAll('.st-key-oy_cerceve a[aria-current]').forEach(function (a) { a.removeAttribute('aria-current'); });"
            " s.forEach(function (x, i) { var a = d.querySelector(x); if (a) a.setAttribute('aria-current', i ? 'true' : 'page'); });"
            " if (++n < 4) setTimeout(yaz, 300); } yaz(); })();</script>")


_R = RENK
CSS = """
/* ---- Okul Yılı görünümü (okul_yili.py) ---- */
:root { --oy-ray: %(ray)spx; --oy-b: max(24px, calc((100vw - 88px - 1680px) / 2)); }
[data-testid="stApp"], [data-testid="stAppViewContainer"] { background: %(zemin)s !important; background-image: none !important; color: %(yazi)s;
    font-variant-numeric: tabular-nums lining-nums; }
[data-testid="stMain"] [data-testid="stMainBlockContainer"] { margin: 0 0 0 var(--oy-ray) !important; width: calc(100%% - var(--oy-ray)) !important;
    max-width: none !important; padding: 0 var(--oy-b) 36px !important; background: transparent !important; border-radius: 0 !important; box-shadow: none !important; }
/* görünmeyen öğeler (yalnız stil / betik / boş yer) boşluk bırakmaz; çerçeve en üsttedir */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:is(:has(> .stMarkdown style), :has(> .stEmpty),
    :has(> .stHtml):not(:has(> .stHtml > :not(style, script)))) { display: none !important; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :has(> .st-key-oy_cerceve), .st-key-oy_cerceve { order: -1; }
.st-key-oy_cerceve { margin: 0 calc(-1 * var(--oy-b)); width: calc(100%% + 2 * var(--oy-b)) !important; max-width: none !important; }
.st-key-oy_cerceve :is([data-testid="stElementContainer"], [data-testid="stHorizontalBlock"], [data-testid="stVerticalBlock"], [data-testid="stLayoutWrapper"]) { margin: 0; }
[data-testid="stHeader"] { background: transparent !important; backdrop-filter: none !important; pointer-events: none; top: 62px !important; height: 0 !important; min-height: 0 !important; overflow: visible; }
[data-testid="stHeader"] button, [data-testid="stStatusWidget"] { pointer-events: auto; }
.oy-gec { position: fixed; left: 8px; top: -80px; z-index: 1000; background: %(kagit)s; color: %(kap)s; padding: 10px 16px; border-radius: 8px; font-weight: 700; }
.oy-gec:focus { top: 8px; }
#oy-icerik { display: block; height: 0; outline: 0; }

/* bölüm çubuğu */
.st-key-oy_ray { position: fixed !important; inset: 0 auto 0 0; width: var(--oy-ray) !important; height: auto !important; background: %(kap2)s; padding: 8px 6px !important; gap: 2px !important;
    z-index: 60; overflow-y: auto; overflow-x: hidden; scrollbar-width: none; flex-wrap: nowrap !important; }
.st-key-oy_ray > * { flex: 0 0 auto !important; width: 100%% !important; }
.st-key-oy_ray :is([data-testid="stElementContainer"], [data-testid="stLayoutWrapper"], .stPageLink, .stPageLink > div, .stPopover, .stPopover > div) { width: 100%% !important; }
.st-key-oy_ray [data-testid="stPageLink-NavLink"], .st-key-oy_ray [data-testid="stPopoverButton"] { display: flex !important; flex-direction: column !important; align-items: center !important; justify-content: center !important;
    gap: 2px !important; width: 100%% !important; padding: 5px 2px !important; margin: 0 !important; border-radius: 8px; background: transparent !important; border: 0 !important; min-height: 52px !important; height: auto !important; }
.st-key-oy_ray :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]):hover { background: rgba(255, 255, 255, .1) !important; }
.st-key-oy_ray :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]) p { color: %(acik_yazi)s !important; font-size: 13px !important; line-height: 1.15 !important; text-align: center;
    white-space: normal !important; overflow: visible !important; text-overflow: clip !important; word-break: normal !important; overflow-wrap: normal !important; }
.st-key-oy_ray :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]) [data-testid="stIconMaterial"] { color: %(acik_yazi)s !important; font-size: 22px !important; width: 22px; height: 22px; }
.st-key-oy_ray [data-testid="stPopoverButton"] > div > div:last-child { display: none !important; }      /* “Diğer”in oku */
.st-key-oy_ray [data-testid="stPopoverButton"] > div > div > span { display: flex; flex-direction: column; align-items: center; gap: 2px; }
.st-key-oy_ray > :last-child { display: none !important; }
.st-key-oy_ray > :nth-last-child(2) { margin-top: auto !important; }

/* üst şerit */
.st-key-oy_ust { background: %(kap)s; min-height: 62px; padding: 10px var(--oy-b) !important; gap: 12px !important; flex-wrap: nowrap !important; align-items: center; }
.st-key-oy_ust > * { flex: 0 0 auto !important; width: auto !important; min-width: 0 !important; }
.st-key-oy_ust > :is(.st-key-oy_arama, :has(> .st-key-oy_arama)) { flex: 0 1 380px !important; }
.st-key-oy_ust > :is(.st-key-oy_kurum, :has(> .st-key-oy_kurum)) { flex: 0 1 300px !important; }
.st-key-oy_ust > :is(.st-key-oy_kurum, :has(> .st-key-oy_kurum)):not(:has(input)) { display: none !important; }
.st-key-oy_ust > :is(.st-key-oy_arama, :has(> .st-key-oy_arama)):not(:has(input)) { display: none !important; }
.st-key-oy_ust > :is(.st-key-oy_dugmeler, :has(> .st-key-oy_dugmeler)) { margin-left: auto !important; }
.st-key-oy_dugmeler { width: auto !important; }
.oy-logo { height: 40px; width: auto; display: block; }
.oy-ad { color: %(kagit)s; font-weight: 700; font-size: 17px; }
.st-key-oy_ust.st-key-oy_ust.st-key-oy_ust.st-key-oy_ust.st-key-oy_ust.st-key-oy_ust.st-key-oy_ust :is([data-testid="stTextInputRootElement"], [data-testid="stMultiSelect"] [role="group"]) {
    background: %(kagit)s !important; border-color: %(kagit)s !important; border-radius: 8px; }
.st-key-oy_ust input { color: %(yazi)s !important; }
.st-key-oy_ust input::placeholder { color: %(soluk)s !important; opacity: 1 !important; }
.st-key-oy_ust [data-testid="stPopover"] button, .st-key-oy_ust [data-testid="stPopoverButton"] { background: transparent !important; border: 1px solid rgba(255, 255, 255, .55) !important; border-radius: 8px; color: %(kagit)s !important; min-height: 38px !important; width: auto !important; max-width: 230px; }
.st-key-oy_ust [data-testid="stPopover"] button:hover { background: rgba(255, 255, 255, .14) !important; }
.st-key-oy_ust [data-testid="stPopover"] button :is(p, span) { color: %(kagit)s !important; white-space: nowrap !important; overflow: hidden; text-overflow: ellipsis; }

/* yıl şeridi (yil_seridi.py): kendi stili bileşenin içindedir */
.st-key-oy_serit { background: %(kap)s; padding: 0 var(--oy-b) !important; }
.st-key-oy_serit:not(:has(*)) { display: none !important; }

/* açık bölümün sayfaları */
.st-key-oy_sekmeler { background: %(kagit)s; border-bottom: 1px solid %(cizgi)s; padding: 0 var(--oy-b) !important; min-height: 46px; gap: 4px !important; flex-wrap: nowrap !important;
    overflow-x: auto; overflow-y: hidden; scrollbar-width: none; align-items: stretch; }
.st-key-oy_sekmeler > * { flex: 0 0 auto !important; width: auto !important; height: 45px; }
.st-key-oy_sekmeler > [data-testid="stElementContainer"] { display: none; }
.st-key-oy_sekmeler :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]) { background: transparent !important; border: 0 !important; border-bottom: 3px solid transparent !important; border-radius: 0 !important;
    padding: 0 10px !important; margin: 0 !important; height: 45px !important; min-height: 45px !important; display: flex !important; align-items: center; width: auto !important; }
.st-key-oy_sekmeler [data-testid="stPageLink-NavLink"] > span:has(> [data-testid="stIconMaterial"]) { display: none !important; }
.st-key-oy_sekmeler :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]) p { color: %(soluk)s; font-size: 15px !important; font-weight: 400; white-space: nowrap !important; overflow: visible !important; }
.st-key-oy_sekmeler :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]):hover p { color: %(yazi)s; }
.st-key-oy_betik { display: none !important; }

/* klavye odağı: koyu zeminde sarı, açık zeminde lacivert */
.st-key-oy_ray :focus-visible, .st-key-oy_ust :focus-visible { outline: 3px solid %(sari)s !important; outline-offset: -2px; box-shadow: none !important; }
.st-key-oy_ust [data-testid="stTextInputRootElement"]:focus-within { outline: 3px solid %(sari)s; }
.st-key-oy_ust [data-testid="stTextInputRootElement"] input:focus-visible { outline: 0 !important; }
.st-key-oy_sekmeler :focus-visible { outline: 3px solid %(kap)s !important; outline-offset: -3px; box-shadow: none !important; }
[data-testid="stMain"] :is(button, a, summary, [role="tab"]):focus-visible { outline: 3px solid %(kap)s; outline-offset: 1px; }

/* yazı */
[data-testid="stMain"] h1 { font-size: 25px !important; line-height: 1.2 !important; font-weight: 700 !important; letter-spacing: -.01em; color: %(yazi)s; padding: 4px 0 6px !important; }
[data-testid="stMain"] h2 { font-size: 20px !important; font-weight: 700 !important; line-height: 1.3 !important; color: %(yazi)s; }
[data-testid="stMain"] h3 { font-size: 18px !important; font-weight: 700 !important; line-height: 1.3 !important; color: %(yazi)s; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, .fo-kart .etiket, .fo-kart .deger small, .fo-kart .alt, details.fo-aciklama { color: %(soluk)s; }
.fo-sahiplik { color: %(soluk)s !important; border-top-color: %(cizgi)s; text-align: left; margin-top: 1.5rem; }

/* kartlar, açılır bölümler, formlar: beyaz alan */
.fo-kart, [data-testid="stMain"] [data-testid="stMetric"] { background: %(kagit)s; border-color: %(cizgi)s; border-radius: 10px; box-shadow: none; }
.fo-kart .deger, [data-testid="stMain"] [data-testid="stMetricValue"] { color: %(yazi)s; font-weight: 700; }
.fo-kart .artis { color: %(kirmizi)s; }
.fo-kart .azalis { color: %(yesil)s; }
[data-testid="stMain"] [data-testid="stExpander"] details { background: %(kagit)s; border-color: %(cizgi)s; border-radius: 10px; }
[data-testid="stMain"] [data-testid="stForm"] { background: %(kagit)s; border: 1px solid %(cizgi)s; border-radius: 10px; }
[data-testid="stMain"] :is([data-testid="stDataFrame"], [data-testid="stTable"], [data-testid="stVegaLiteChart"]) { background: %(kagit)s; border-radius: 8px; }
/* seçim ve tarih kutuları beyaz (sarı veri girişi alanları ve gri boş kutular kendi renginde kalır) */
[data-testid="stMain"] [data-testid="stElementContainer"]:not([class*="st-key-giris_"]) :is([data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"], [data-testid="stDateInputField"]) {
    background: %(kagit)s; border-color: %(kenar)s; border-radius: 8px; }

/* ana sayfa (ana_duzen.py): iş kartı ve durum kutusu */
.st-key-ana_secim { max-width: 640px; }
[class*="st-key-ana_kart_"], .st-key-ana_para .oy-para { background: %(kagit)s; border: 1px solid %(cizgi)s; border-radius: 10px; }
[class*="st-key-ana_kart_"] { gap: 0 !important; overflow: hidden; }
[data-testid="stExpander"] [class*="st-key-ana_kart_"] { border: 0; border-radius: 0; }
.st-key-ana_kart_bos { padding: 14px 16px; }
:is([class*="st-key-ana_is_"], [class*="st-key-ana_acil_"]) { padding: 10px 14px 10px 18px; border-bottom: 1px solid %(ince)s; gap: 6px 14px !important; }
[class*="st-key-ana_kart_"] button { min-width: 72px; }
[class*="st-key-ana_acil_"] { box-shadow: inset 4px 0 0 %(kirmizi)s; }
.oy-para { padding: 4px 16px; }
.oy-para div { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; padding: 10px 0; border-bottom: 1px solid %(ince)s; }
.oy-para div:last-child { border-bottom: 0; }
.oy-para small { display: block; color: %(soluk)s; font-size: 13px; }
.oy-para b { white-space: nowrap; }

/* düğmeler */
[data-testid="stMain"] :is(.stButton, .stDownloadButton, .stFormSubmitButton) button { border-radius: 8px; font-weight: 600; }
[data-testid="stMain"] button:is([data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"]):not(:disabled) { background: %(kagit)s; border-color: %(kenar)s; color: %(yazi)s; }
[data-testid="stMain"] button:is([data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"]):not(:disabled):hover { border-color: %(kap)s; background: %(uzerinde)s; }
[data-testid="stMain"] button:is([data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"]):not(:disabled) { background: %(kap)s; border-color: %(kap)s; color: %(kagit)s; }
[data-testid="stMain"] button:is([data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"]):not(:disabled):hover { background: %(kap2)s; border-color: %(kap2)s; }

/* yazılabilen kutular kâğıt rengi ve belirgin kenarlı; kapalı (disabled) kutu Streamlit'in gri görünümünde kalır */
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"], [data-testid="stDateInput"] [data-baseweb="input"], [data-testid="stTextArea"] [data-baseweb="textarea"]):not(:has(:disabled)) { background: %(kagit)s; border-color: %(kenar)s; }
/* boş kutu da öyle: app.py'nin açık gri "boş kutu" kuralından daha belirgin seçici */
.stApp [data-testid="stMain"] [data-testid="stElementContainer"]:not([class*="st-key-giris_"]):not([class*="belge"]) :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"]):has(input[value=""]:not([type="password"]):not(:focus)):not(:has(:disabled)) { background-color: %(kagit)s !important; border-color: %(kenar)s !important; }
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"], [data-testid="stDateInput"] [data-baseweb="input"], [data-testid="stTextArea"] [data-baseweb="textarea"]):not(:has(:disabled)) :is([data-baseweb="base-input"], input, textarea) { background: transparent; }
[data-testid="stMain"] [data-baseweb="select"]:not(:has(:disabled)) > div { background: %(kagit)s; border-color: %(kenar)s; }

/* sayfanın kendi sekmeleri: üstteki sayfa sekmelerinden ayrılsın diye bitişik düğme sırası */
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"] { background: %(kagit)s; border: 1px solid %(kenar)s; border-radius: 8px; color: %(yazi)s; box-shadow: none; padding: 6px 13px !important; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"]:hover { background: %(uzerinde)s; border-color: %(kap)s; color: %(yazi)s; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"] { background: %(secili)s; border-color: %(kap)s; color: %(kap2)s; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: %(kap2)s; font-weight: 700; }

@media (max-width: 1180px) { :root { --oy-b: 18px; } .st-key-oy_ust [data-testid="stPopover"] button { max-width: 170px; } }
@media (max-width: %(telefon)spx) {
    :root { --oy-ray: 0px; --oy-b: 14px; }
    [data-testid="stMain"] [data-testid="stMainBlockContainer"] { padding-bottom: 90px !important; }
    [data-testid="stHeader"] { top: 0 !important; }
    .st-key-oy_ray { inset: auto 0 0 0; width: 100%% !important; height: 64px !important; flex-direction: row !important; padding: 5px 4px !important; overflow: hidden; }
    .st-key-oy_ray > * { flex: 1 1 0 !important; width: auto !important; min-width: 0 !important; margin: 0 !important; }
    .st-key-oy_ray > :last-child { display: flex !important; }
    .st-key-oy_ray :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]) { min-height: 54px !important; padding: 3px 1px !important; }
    .st-key-oy_ray :is([data-testid="stPageLink-NavLink"], [data-testid="stPopoverButton"]) p { font-size: 12px !important; line-height: 1.05 !important; }
    .st-key-oy_ust { flex-wrap: wrap !important; padding-top: 8px !important; padding-bottom: 8px !important; gap: 8px !important; }
    .oy-logo { height: 34px; }
    .st-key-oy_ust > :is(.st-key-oy_dugmeler, :has(> .st-key-oy_dugmeler)) { order: 1; }
    .st-key-oy_ust > :is(.st-key-oy_arama, :has(> .st-key-oy_arama)) { order: 2; flex: 1 1 100%% !important; }
    .st-key-oy_ust > :is(.st-key-oy_kurum, :has(> .st-key-oy_kurum)) { order: 3; flex: 1 1 100%% !important; }
    [data-testid="stPopoverBody"] [data-testid="stPageLink-NavLink"] { min-height: 44px !important; }
    .st-key-oy_ust [data-testid="stPopover"] button { width: 48px !important; min-height: 44px !important; padding: 0 !important; }
    /* üst düğmelerde yalnız simge görünür; adı ekran okuyucuda kalır */
    .st-key-oy_ust [data-testid="stPopoverButton"] [data-testid="stMarkdownContainer"] { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%%); }
    .st-key-oy_ust [data-testid="stPopoverButton"] > div > div:last-child { display: none !important; }
    .st-key-oy_ust [data-testid="stPopoverButton"] [data-testid="stIconMaterial"] { font-size: 24px !important; margin: 0 !important; }
    .st-key-oy_ust [data-testid="stPopoverButton"] :is(div, span) { overflow: visible; gap: 0; }
}
@media (prefers-reduced-motion: no-preference) {
    .st-key-oy_ray [data-testid="stPageLink-NavLink"], .st-key-oy_sekmeler [data-testid="stPageLink-NavLink"] { transition: background .15s, color .15s; }
}
@media print { .st-key-oy_cerceve { display: none !important; } [data-testid="stMain"] [data-testid="stMainBlockContainer"] { margin-left: 0 !important; width: 100%% !important; } }
""" % {**_R, "ray": RAY, "telefon": TELEFON}
