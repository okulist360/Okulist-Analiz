"""Yardım sayfası: “Soru sor” kutusu, rolün sık sorulanları ve (Yönetici için) yanıt bulunamayan sorular.
Arama yardim.py'dedir; internet ve yapay zekâ kullanılmaz, hiçbir veri dışarı çıkmaz."""
import streamlit as st

import arayuz_ortak as ao
import bolumler
import modul
import ornek_okul
import yardim

# Soru günlüğü kayit.db'de: kayıt bölümü yoksa (Okulist Analiz açık kopyası) günlük tutulmaz, arama ve yanıtlar aynen çalışır.
kys = bolumler.yukle("kayit_sayfalar")
kv = bolumler.kayit_vt()
VIDEO_SITESI = "https://okulist360.github.io/Okulist-Analiz/"       # V.1.1.5: anlatım videoları (tek adres; tek tek video adresi yazılmaz)


def _duzey():
    """Modül anahtarının düzeyi: 0 (Okulist Analiz) iken yardım ücretli bölüm / sunucu / ağ sözü içermez."""
    try:
        return modul.etkin_durum()["duzey"]
    except Exception:
        return 0


def _kip(ana):
    """(modül açık mı ve giriş yapılmış mı, izin işlevi)"""
    k = ao.K()
    acik = bool(k) and kv.acik_mi(ana)
    return acik, (lambda ad: kv.izin(k, ad)) if acik else (lambda ad: False)


def _yanit_goster(y, anahtar):
    st.markdown(y["yanit"])
    if y["sayfa"] and ao.gidilebilir(y["sayfa"]):
        if st.button("Bu sayfaya git →", key=f"yd_git|{anahtar}"):
            st.switch_page(st.session_state["kayit_sayfalar"][y["sayfa"]])


# Konu başlıkları (12.12.2026): sorular başlığa tıklanınca listelenir; 148 soru alt alta açık durmaz.
# Okulist modülleri varken konu ve örnek listesi kayıt bölümünün menü dosyasından
_km = bolumler.yukle("kayit_menu")
KONULAR = _km.YARDIM_KONULARI if _km else [
    ("Bütçe ve analiz", {"takip", "personel", "butce", "kayitucreti", "sozlesmetakvimi", "harcama", "firma", "satis", "sabit", "ikazlar"}),
    ("Veri ve ayarlar", {"yukle", "kurum", "merkez", "gruplar", "faturalar", "kalemler", "ayarlar"})]
GENEL_KONU = "Genel"
# Soru kutusundaki örnek: kullanıcının düzeyinde ve rolünde yanıtı olan ilk soru (14.12.2026). Aday, yanıtı rolün GİDEBİLDİĞİ sayfaya
# bağlıysa seçilir; her adayın yanıtının bağlı olduğu sayfa da yazılıdır: en iyi yanıt o sayfanın yanıtı değilse aday seçilmez.
ORNEK_SORULAR = _km.YARDIM_ORNEK_SORULARI if _km else (("bir faturanın grubunu nasıl değiştiririm?", "gruplar"), ("fatura nasıl yüklenir?", "yukle"))
GENEL_ORNEK = "aradığım sayfayı menüde nasıl bulurum?"          # her rolde ve düzeyde yanıtı olan genel soru (sayfası yok)


def ulasilir(y, gidilebilir):
    """Yanıtın bağlı olduğu sayfaya bu kullanıcı gidebilir mi? Sayfasız yanıt her zaman; öbürleri kullanıcının menüsünde (kayit_sayfalar:
    analiz sayfaları dahil, rol ve düzeye göre kurulur) varsa."""
    return not y["sayfa"] or gidilebilir(y["sayfa"])


def ornek_soru(izin_var, acik, gidilebilir=None):
    """Kutudaki örnek soru: en iyi yanıtı güçlü (puan ≥ ORNEK_ESIK), rolün görebildiği ve sayfasına gidebildiği ilk aday; yoksa genel soru.
    Eşik: arama, ilgisiz bir yanıtı da düşük puanla döndürebilir (düzey 0'da tahsilat sorusu “giriş” yanıtını 2,5 ile buluyordu)."""
    gidilebilir = gidilebilir or ao.gidilebilir
    for s, sayfa in ORNEK_SORULAR:
        en_iyi = yardim.ara(s, izin_var, acik, en_cok=1, duzey=_duzey())
        if en_iyi and en_iyi[0][0] >= ORNEK_ESIK and en_iyi[0][1]["sayfa"] == sayfa and ulasilir(en_iyi[0][1], gidilebilir):
            return s
    return GENEL_ORNEK


ORNEK_ESIK = 4.0


def konu(y):
    """Sorunun konu başlığı (bağlı olduğu sayfanın menü bölümü); sayfasız ya da tanınmayan sayfa “Genel”."""
    return next((ad for ad, sayfalar in KONULAR if y.get("sayfa") in sayfalar), GENEL_KONU)


def _kaydet(soru, bulundu):
    """Soruyu (modül açıkken) kayda geçirir – kayıt bölümünde (kayit_sayfalar.yardim_sorusu_kaydet; 15.12.2026)."""
    if kys and not ornek_okul.etkin_yol():
        kys.yardim_sorusu_kaydet(soru, bulundu)


def sayfa_yardim(ana, surum, durum, f):
    st.title("Yardım")
    acik, izin_var = _kip(ana)
    st.caption("Sorunuzu kendi cümlenizle yazın; en yakın yanıtlar gösterilir.",
               help="Yanıtlar program kılavuzundandır. Arama bu bilgisayarda yapılır, hiçbir bilgi dışarı gönderilmez. Öğrenci, veli ya da çalışan adı "
                    "yazmanız gerekmez.")
    soru = st.text_input("Sorunuz", key="yd_soru", placeholder="Örn. " + ornek_soru(izin_var, acik), label_visibility="collapsed").strip()
    if soru:
        sonuc = yardim.ara(soru, izin_var, acik, duzey=_duzey())
        _kaydet(soru, bool(sonuc))
        if not sonuc:
            st.warning("Bu soruya hazır bir yanıt bulamadım. Daha kısa ya da farklı kelimelerle deneyin ("
                       + ("örn. “iade”, “puantaj”, “yedek”). " if acik else "örn. “grup”, “şube”, “yedek”). ")      # düzey 0'da ücretli iş anılmaz
                       + ("Sorunuz not edildi; yöneticiniz görebilir." if acik else "") + " Aşağıdaki başlıklara da bakabilirsiniz.")
        else:
            st.markdown(f"**En yakın {len(sonuc)} yanıt**")
            for n, (_, y) in enumerate(sonuc):
                with st.expander(y["soru"], expanded=n == 0):
                    _yanit_goster(y, f"a{n}")
        st.divider()
    elif ao.gidilebilir("harcama") and not ornek_okul.etkin_yol():       # analiz sayfalarını görebilen herkes
        with st.container(horizontal=True, vertical_alignment="center"):
            if ornek_okul.gir_dugmesi("yd_ornek"):
                st.switch_page(st.session_state["kayit_sayfalar"]["ana"])
            st.caption("Programı hayali bir okulun verisiyle tanıyın; kendi verinize dokunmaz.")
    st.markdown("**Konular**" + (" (rolünüze göre)" if acik else ""))
    hepsi = yardim.sik_sorulanlar(izin_var, acik, duzey=_duzey())
    sayilar = {}
    for y in hepsi:
        sayilar[konu(y)] = sayilar.get(konu(y), 0) + 1
    adlar = [GENEL_KONU] * (GENEL_KONU in sayilar) + [ad for ad, _ in KONULAR if ad in sayilar]
    secili = st.pills("Konu", adlar, format_func=lambda a: f"{a} ({sayilar[a]})", key="yd_konu", label_visibility="collapsed")
    if not secili:
        st.caption(f"{len(hepsi)} soru–yanıt var. Soruları görmek için bir konuya tıklayın.")
    for n, y in enumerate(hepsi):
        if konu(y) == secili:
            with st.expander(y["soru"]):
                _yanit_goster(y, f"s{n}")
    st.caption("Ayrıntılı kılavuz: program klasöründeki OKUBENİ.txt. Sol menünün altındaki “Nasıl kullanılır, terimler” kutusunda kısa özet vardır.")
    st.caption(f"Anlatım videoları: [{VIDEO_SITESI}]({VIDEO_SITESI})")      # yalnız tıklanabilir bağlantı; program ağa çıkmaz
    if acik and kys and izin_var("yonetim"):
        st.divider()
        _yonetici(ana)


def _yonetici(ana):
    kys.yardim_sorulari_bolumu()
