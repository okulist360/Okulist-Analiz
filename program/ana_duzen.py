# Tüm hakları Dijital Eğitim'e aittir.
import contextlib
import html
import re

ILK = 3
YERLER = ("secim", "isler", "kisayol", "para", "uyari", "kurulum")

ONCELIK = {
    "yonetici": ("satinalma", "tahsilat", "cek", "aykapanis", "kayit", "kasa", "cari", "aktarim"),
    "muhasebe": ("tahsilat", "cek", "kasa", "aykapanis", "cari", "aktarim", "stok", "urunsatis", "kayit", "defter"),
    "izleyici": ("tahsilat", "cek", "aykapanis", "kayit"),
    "kayit": ("tahsilat", "kayit"),
    "on_kayit": ("kayit",),
    "mudur_yardimcisi": ("eggun", "yoklama", "satinalma"),
    "destek": ("urunsatis", "stok", "satinalma"),
    "asci": ("ymkabul", "ymbugun", "satinalma"),
}


def acil(metin):
    return ":red[" in metin


def sirala(isler, rol):
    onem = {s: n for n, s in enumerate(ONCELIK.get(rol, ()))}
    return sorted(enumerate(isler), key=lambda x: (not acil(x[1][0]), onem.get(x[1][1], len(onem)), x[0]))


def ayir(metin):
    m = re.search(r" \((\d{1,3}(?:\.\d{3})*(?:,\d\d)?) TL\)", metin)
    return (metin[:m.start()] + metin[m.end():], m.group(1) + " TL") if m else (metin, None)


def para_satirlari(ciftler):
    satir = []
    for etiket, deger in ciftler:
        if deger is None:
            continue
        m = re.fullmatch(r"(.*?) \((.+)\)", str(deger))
        d, ek = (m.group(1), m.group(2)) if m else (str(deger), "")
        d = d.removesuffix(" TL")
        ek = f"<small>{html.escape(ek)}</small>" if ek else ""
        satir.append(f"<div><span>{html.escape(str(etiket))}{ek}</span><b>{html.escape(d)}</b></div>")
    return f'<div class="oy-para">{"".join(satir)}</div>'


class Duzen:

    def __init__(self, etkin, para=True):
        self.etkin, self._yer = etkin, {}
        if not etkin:
            return
        import streamlit as st
        self._yer["secim"] = st.container(key="ana_secim", horizontal=True)
        if para:
            sol, sag = st.columns([2.1, 1], gap="medium")
        else:
            sol = sag = st.container()
        self._yer["isler"], self._yer["kisayol"] = sol.container(), sol.container()
        self._yer["para"] = sag.container(key="ana_para") if para else st.container()
        self._yer["uyari"], self._yer["kurulum"] = st.container(), st.container()

    def yer(self, ad):
        assert ad in YERLER, ad
        return self._yer[ad] if self.etkin else contextlib.nullcontext()

    def kutu(self, ad):
        import streamlit as st
        return self._yer[ad] if self.etkin else st

    def ozet(self, duz_ozet, ciftler):
        if not self.etkin:
            return duz_ozet(ciftler)
        self._yer["para"].subheader("Durum" + (" (tutarlar TL)" if any(" TL" in str(v) for _, v in ciftler) else ""), anchor=False)
        self._yer["para"].markdown(para_satirlari(ciftler), unsafe_allow_html=True)


def isleri_ciz(isler, rol, anahtar, gidilebilir, git, baslik="Bugün yapılacaklar"):
    import streamlit as st
    sirali = sirala(isler, rol)

    def satirlar(liste, kart):
        with st.container(key=f"ana_kart_{kart}"):
            for i, (metin, sayfa, sekme, durum) in liste:
                yazi, tutar = ayir(metin)
                with st.container(key=f"ana_{'acil' if acil(metin) else 'is'}_{i}", horizontal=True, vertical_alignment="center"):
                    st.markdown(yazi, width="stretch")
                    if tutar:
                        st.markdown(f"**{tutar}**", width="content")
                    if gidilebilir(sayfa) and st.button("Aç", key=f"{anahtar}|{i}"):
                        git(sayfa, sekme, **durum)

    st.subheader(baslik, anchor=False)
    if not sirali:
        with st.container(key="ana_kart_bos"):
            st.markdown("Bugün için bekleyen iş görünmüyor.")
        return
    satirlar(sirali[:ILK], "ilk")
    if len(sirali) > ILK:
        with st.expander(f"Diğer işler ({len(sirali) - ILK})"):
            satirlar(sirali[ILK:], "kalan")
