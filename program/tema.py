"""Açık / Koyu / Okul Yılı görünümü (V.1.1.6; Okul Yılı V.1.2).

Seçim Ayarlar › Görünüm'dedir; varsayılan Açık. Kullanıcı girişi olan kipte her kullanıcının kendi seçimi, kullanıcısız kipte
(şifresiz Okulist Analiz, Okulist Analiz) kurulumun seçimi saklanır. Saklama var olan `ayar` tablosundadır (veritabanı yapısı
değişmez): anahtar `tema|<kullanıcı adı>` ya da `tema`, değer "acik" / "koyu" / "okul_yili".

Nasıl uygulanır:
- Açık görünüm programın bugünkü temasıdır (.streamlit/config.toml [theme]); Koyu, aynı dosyanın [theme.dark] bölümüdür. Streamlit
  1.67 iki bölüm tanımlıyken "Light / Dark / Auto" kurar; hangisinin çizileceğini tarayıcıdaki tema kaydı (localStorage
  `stActiveTheme-<adres>-v2`, JSON: "Light" / "Dark") belirler. Program bu kaydı seçime göre yazar ve sayfayı bir kez yeniler.
  Tablo, grafik, tarih seçici, açılır liste gibi Streamlit öğeleri temayla çizilir; programın kendi CSS'indeki sabit açık renkler
  `KOYU_CSS` ile koyu karşılıklarına çevrilir. Açık seçiliyken sayfaya stil eklenmez.
- Tarayıcının (işletim sisteminin) koyu tercihi kullanılmaz: kayıt yoksa ("Auto") ve işletim sistemi koyuysa `OTOMATIK_JS` kaydı
  "Light" yapar (varsayılan Açık); yalnız programdaki seçim koyuya geçirir.
- Okul Yılı, tarayıcıda Açık temadır (Streamlit üçüncü tema tanımaz); üstüne okul_yili.py'nin stil ve yerleşim katmanı konur.
- Çıktılar (Word, PDF, Excel, sözleşme, makbuz, Luca dosyası, yazdırma görünümü) temadan etkilenmez: bu modül yalnız ekrana yazar.
"""

import json

import veritabani as vt

ACIK, KOYU, OKUL_YILI = "acik", "koyu", "okul_yili"
ADLAR = {ACIK: "Açık", KOYU: "Koyu", OKUL_YILI: "Okul Yılı"}
AYAR = "tema"
_OTURUM = "_tema_koyu"          # bu çalıştırmada koyu mu (logolar, grafik yazı renkleri)
_OTURUM_OY = "_tema_okul_yili"  # bu çalıştırmada Okul Yılı mı (yerleşim çerçevesi)


def anahtar(kullanici=None):
    """Ayar anahtarı: kullanıcı varsa kişiye özel, yoksa kurulumun."""
    kad = (kullanici or {}).get("ad") if isinstance(kullanici, dict) else None      # kullanıcı adı (giriş adı; tekil)
    return f"{AYAR}|{kad}" if kad else AYAR


def secim(con, kullanici=None):
    deger = vt.ayar_oku(con, anahtar(kullanici), ACIK)
    return deger if deger in ADLAR else ACIK


def kaydet(con, deger, kullanici=None):
    if deger not in ADLAR:
        raise ValueError("tema")
    vt.ayar_yaz(con, anahtar(kullanici), deger)
    con.commit()


def _st():
    import streamlit as st
    return st


def tarayici_koyu():
    """Tarayıcının şu an çizdiği tema koyu mu (Streamlit'in bildirdiği; bağlam yoksa Açık sayılır)."""
    try:
        return getattr(getattr(_st().context, "theme", None), "type", None) == "dark"
    except Exception:          # noqa: BLE001 – testler / bağlam yok
        return False


def koyu_mu():
    """Bu çalıştırmada ekran koyu mu: seçim biliniyorsa seçim, bilinmiyorsa (giriş ekranı) tarayıcının çizdiği tema."""
    st = _st()
    try:
        deger = st.session_state.get(_OTURUM)
    except Exception:          # noqa: BLE001
        deger = None
    return tarayici_koyu() if deger is None else bool(deger)


def okul_yili_mi():
    """Bu çalıştırmada Okul Yılı görünümü mü (seçim bilinmiyorsa – giriş ekranı – hayır)."""
    try:
        return bool(_st().session_state.get(_OTURUM_OY))
    except Exception:          # noqa: BLE001 – testler / bağlam yok
        return False


def css_katmani():
    """Tarayıcı koyu çiziyorsa sabit renkleri çeviren CSS ('' = Açık: hiçbir şey eklenmez)."""
    return KOYU_CSS if tarayici_koyu() else ""


def gecis_betigi(koyu):
    """Tarayıcının tema kaydını seçime getirip sayfayı bir kez yeniler. Streamlit kaydı sayfa adresine göre tutar (ilk kez
    başka bir adresten açılan sekme o adres için bir kez yenilenir). Aynı adreste aynı geçiş art arda ikinci kez denenmez
    (sessionStorage işareti) – tarayıcı kaydı tutmasa da sayfa durmadan yenilenmez."""
    hedef = json.dumps("Dark" if koyu else "Light")
    isaret = KOYU if koyu else ACIK
    return ("<script>(function () { try { var w = window.parent && window.parent.localStorage ? window.parent : window;"
            " var k = 'stActiveTheme-' + w.location.pathname + '-v2', h = " + hedef + ";"
            " var g = 'okulist_tema_gecis|' + w.location.pathname;"
            " if (w.sessionStorage.getItem(g) === '" + isaret + "') return;"
            " w.sessionStorage.setItem(g, '" + isaret + "');"
            " w.localStorage.setItem(k, JSON.stringify(h));"
            " setTimeout(function () { w.location.reload(); }, 400); } catch (e) {} })();</script>")


# Varsayılan Açık: tema kaydı yoksa ya da "System" (Auto) ise ve işletim sistemi koyuysa kayıt "Light" yapılıp bir kez yenilenir.
# Her çalıştırmada var olan Türkçeleştirme betiğinin yanında çalışır (sayfaya yeni öğe eklemez); işletim sistemi açıksa hiçbir şey yapmaz.
OTOMATIK_JS = ("<script>(function () { try { var w = window.parent && window.parent.localStorage ? window.parent : window;"
               " if (!w.matchMedia || !w.matchMedia('(prefers-color-scheme: dark)').matches) return;"
               " var k = 'stActiveTheme-' + w.location.pathname + '-v2', v = w.localStorage.getItem(k);"
               " if (v && v !== '\"System\"') return;"
               " var g = 'okulist_tema_oto|' + w.location.pathname; if (w.sessionStorage.getItem(g)) return; w.sessionStorage.setItem(g, '1');"
               " w.localStorage.setItem(k, JSON.stringify('Light')); setTimeout(function () { w.location.reload(); }, 200); } catch (e) {} })();</script>")


def uygula(con, kullanici=None, bilinen=True):
    """Seçimi bu çalıştırmaya uygular. bilinen=False: kimin seçimi olduğu belli değil (giriş ekranı) – tarayıcıya dokunulmaz.
    Seçim ile tarayıcının çizdiği tema ayrıysa geçiş betiği yazılır; aynıysa (Açık – Açık) sayfaya hiçbir şey eklenmez."""
    st = _st()
    if not bilinen:
        st.session_state.pop(_OTURUM, None)
        st.session_state.pop(_OTURUM_OY, None)
        return
    deger = secim(con, kullanici)
    koyu = deger == KOYU
    st.session_state[_OTURUM] = koyu
    st.session_state[_OTURUM_OY] = deger == OKUL_YILI
    if koyu != tarayici_koyu():
        st.html(gecis_betigi(koyu), unsafe_allow_javascript=True)


def renk(acik, koyu):
    """Grafik / HTML içindeki sabit renk: Açık'ta bugünkü değer aynen, Koyu'da okunur karşılığı."""
    return koyu if koyu_mu() else acik


# Koyu zeminde (#0E1117) 3:1'in altında kalan grafik seri renklerinin açık karşılıkları; Açık'ta renk aynen kalır
_SERI_KOYU = {"#1f4e79": "#4a8fd4", "#2d3047": "#8a93c7", "#6c464f": "#b07a86", "#9a348e": "#c060b4"}


def seri(r):
    """Grafik seri rengi: Açık'ta aynen, Koyu'da koyu zeminde seçilen karşılığı (tabloda yoksa aynen)."""
    return _SERI_KOYU.get(r.lower(), r) if koyu_mu() else r


# Koyu görünümde programın kendi CSS'indeki sabit açık renklerin karşılıkları (gorunum.TEMA_CSS, app.py giriş renkleri).
# Zemin #0e1117 / ikinci zemin #262730 Streamlit koyu temasının renkleridir.
_MENU_KOYU = {"ana": "#c9c7bd", "kayit": "#b9b3f5", "egitim": "#7fd8b9", "urun": "#f2a585", "yemekhane": "#b5d98a",
              "onmuhasebe": "#8cc1f2", "analiz": "#f0a3bf", "butce": "#e8b672", "veri": "#b4c2d3", "muhasebe": "#8cc1f2",
              "ayarlar": "#c9c7bd", "ayarlar2": "#c9c7bd", "yardim": "#c9c7bd"}


def _menu_koyu_css():
    k = []
    for ad, bas in _MENU_KOYU.items():
        c = f".st-key-menubolum_{ad}"
        k += [f"{c} .fo-menu-baslik {{ color: {bas}; }}",
              f"{c} [data-testid=\"stIconMaterial\"] {{ background: #2b3340; color: {bas} !important; }}",
              f"{c} [data-testid=\"stPageLink-NavLink\"]:hover {{ background-color: #2b3340; }}",
              f"{c} [class*=\"st-key-menuaktif\"] [data-testid=\"stPageLink-NavLink\"] {{ background: #2b3340 !important; }}",
              f"{c} [class*=\"st-key-menuaktif\"] [data-testid=\"stPageLink-NavLink\"] p {{ color: {bas}; }}",
              f"{c} [class*=\"st-key-menuaktif\"] [data-testid=\"stIconMaterial\"] {{ background: {bas}; color: #11151c !important; }}",
              f"{c} [class*=\"st-key-menubas_\"] button p {{ color: {bas}; }}"]
    return "\n".join(k)


KOYU_CSS = """
/* ---- Koyu görünüm (tema.py) ---- */
[data-testid="stSidebar"] { background: #161a22 !important; border-right: 1px solid #2b3340; }
.fo-baslik { color: #9cc3e8; }
.fo-kurum, .fo-onizleme div.ad, .fo-sahiplik { color: #a9b4c2 !important; }
details.fo-aciklama { color: #a9b4c2; }
details.fo-aciklama summary span { color: #9cc3e8; }
[class*="st-key-menubolum"] { background: #1d232d; border-color: #2b3340; }
[class*="st-key-menusik"] { background: #2a2619; border-color: #5c4a1c; }
[class*="st-key-menusik"] .fo-menu-baslik { color: #f0c36a; }
[class*="st-key-menusik"] [data-testid="stIconMaterial"] { background: #3d3420; color: #f0c36a !important; }
""" + _menu_koyu_css() + """
.fo-kart, [data-testid="stMain"] [data-testid="stMetric"] { background: #1a1f28; border-color: #2f3744; box-shadow: none; }
.fo-kart .etiket, .fo-kart .deger small, .fo-kart .alt { color: #a9b4c2; }
.fo-kart .deger { color: #f1f4f8; }
.fo-kart .artis { color: #ff8a80; }
.fo-kart .azalis { color: #6fdc9c; }
.fo-kart .uyari { background: #4a3f12; color: #fbe7a1; border-color: #8a7425; }
.fo-sahiplik { border-top-color: #2b3340; }
.fo-onizleme div.kutu { border-color: #3a4350; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #a9b4c2; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"] { background: #1a1f28; border-color: #3a4350; color: #9cc3e8; box-shadow: none; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"]:hover { background: #22304a; border-color: #9cc3e8; color: #cfe3f7; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"] { background: #2f6fae; border-color: #2f6fae; color: #ffffff; }
[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: #ffffff; }
@media (max-width: 640px) {
    [data-testid="stHeader"] { background: rgba(14, 17, 23, .94) !important; }
    [data-testid="stExpandSidebarButton"] { background: #1a1f28 !important; border-color: #3a4350 !important; color: #9cc3e8 !important; }
}
/* veri giriş alanları: sarı / mavi / boş kutu renklerinin koyu karşılıkları */
[class*="st-key-giris_"] input, [class*="st-key-giris_"] textarea, [class*="st-key-giris_"] [data-baseweb="select"] > div,
[class*="st-key-giris_"] [data-baseweb="input"], [class*="st-key-giris_"] [data-baseweb="base-input"] {
    background-color: #3d3511 !important; color: #fbf1c7 !important; }
[class*="st-key-giris_"] button { background-color: #3d3511 !important; color: #fbf1c7 !important; }
.giris-aciklama span { background-color: #3d3511; color: #fbf1c7; border-color: #8a7425; }
[class*="belge"] input, [class*="belge"] [data-baseweb="input"], [class*="belge"] [data-baseweb="base-input"] { background-color: #172a45 !important; color: #dbeafe !important; }
[class*="belge"] input::placeholder { color: #93c5fd !important; }
.giris-aciklama span.belge { background-color: #172a45; color: #bfdbfe; border-color: #3b6db3; }
[data-testid="stMain"] [data-testid="stElementContainer"]:not([class*="st-key-giris_"]):not([class*="belge"])
    :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"]):has(input[value=""]:not([type="password"]):not(:focus)) {
    background-color: #1b2129 !important; border-color: #4a5464 !important; }
/* gömülü sayfa (fatura görünümü – kendi HTML'i açık zeminli): açık zeminli çerçevede */
[data-testid="stMain"] iframe { background: #ffffff; border-radius: 8px; }
/* V.1.2: birincil düğmede beyaz yazı okunur (kontrast 3,4 → 5,3) */
[data-testid="stMain"] [data-testid^="stBaseButton-primary"]:not(:disabled) { background-color: #2f6fae; border-color: #2f6fae; color: #ffffff; }
[data-testid="stMain"] [data-testid^="stBaseButton-primary"]:not(:disabled):hover { background-color: #285f95; border-color: #285f95; }
/* Ayarlar'ın son sekmesi (turuncu) */
.st-key-ayar_sekmeleri [role='tablist'] > [role='tab']:last-child { background: #3a2414 !important; color: #fdba74 !important; border-color: #c2410c !important; }
.st-key-ayar_sekmeleri [role='tablist'] > [role='tab']:last-child[aria-selected='true'] { background: #c2410c !important; color: #ffffff !important; }
.st-key-ayar_sekmeleri [role='tablist'] > [role='tab']:last-child p { color: inherit !important; }
"""


def secim_kutusu(kullanici=None, on="tema"):
    """Ayarlar › Görünüm (ve Ayarlar'a giremeyen rollerde Şifremi değiştir) içindeki Açık / Koyu / Okul Yılı seçimi; değişince hemen kaydedilir."""
    st = _st()
    c = vt.baglan()
    try:
        mevcut = secim(c, kullanici)
        sahibi = "yalnız sizin hesabınız için" if anahtar(kullanici) != AYAR else "bu kurulumun bütün açılışları için"
        yeni = st.radio("Renk düzeni", list(ADLAR), index=list(ADLAR).index(mevcut), format_func=ADLAR.get, horizontal=True,
                        key=f"{on}_secim",
                        help=f"Açık ve Koyu ekranların zeminini değiştirir. Okul Yılı açık zeminlidir: bölümler solda dar bir çubukta (telefonda "
                             f"altta), bölümün sayfaları üstte durur. Seçim {sahibi} saklanır. Word, PDF, Excel çıktıları, "
                             "sözleşme, makbuz ve yazdırma görünümü her zaman açık zeminlidir. Seçim değişince sayfa bir kez yenilenir.")
        if yeni != mevcut:
            kaydet(c, yeni, kullanici)
            st.rerun()
    finally:
        c.close()
