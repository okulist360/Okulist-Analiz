# Tüm hakları Dijital Eğitim'e aittir.
import re

import pandas as pd
import streamlit as st

import kayit_belge as kb
import kayit_muhasebe as km
import kayit_vt as kv

SINIR = 200
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def birlestir(parcalar):
    bl = []
    for p in parcalar:
        if bl:
            bl.append(("pb",))
        bl += list(p)
    return bl


def uret(idler, uretici, ilerleme=None):
    parcalar, hatalar = [], []
    for j, i in enumerate(idler):
        try:
            parcalar.append(uretici(i))
        except Exception as e:
            hatalar.append((i, str(e)))
        if ilerleme:
            ilerleme(j + 1, len(idler))
    return birlestir(parcalar), hatalar


def bolum(baslik, anahtar, secenekler, uretici, dosya_adi, aciklama=None, erisim=None, ek_imza=None, acik=False, excel=None, ust=None):
    ss = st.session_state
    with st.expander(baslik, expanded=acik):
        if aciklama:
            st.caption(aciklama)
        if ust is not None:
            ek_imza = (ek_imza, ust())
        if not secenekler:
            st.caption("Listede seçilecek kayıt yok.")
            return
        etiket = dict(secenekler)
        idler = [i for i, _ in secenekler]
        hepsi = st.checkbox(f"Listedeki hepsini seç ({len(idler)})", key=f"{anahtar}|hepsi")
        if hepsi:
            secili = idler
        else:
            secili = [i for i in st.multiselect("Seçilenler", idler, format_func=lambda i: etiket.get(i, str(i)), key=f"{anahtar}|sec",
                                                placeholder="Listeden seçin (yazarak arayın)") if i in etiket]
        n = len(secili)
        if n > SINIR:
            st.warning(f"Tek dosyada en çok {SINIR} belge alınır; {n} seçildi. Listeyi süzgeçle daraltın ya da seçimi azaltın.")
        imza = (tuple(secili), ek_imza)
        if st.button(f"Seçilenleri tek dosyada al ({n})", key=f"{anahtar}|al", disabled=not n or n > SINIR, type="primary"):
            bar = st.progress(0.0, text="Hazırlanıyor …")
            bl, hatalar = uret(secili, uretici, lambda j, t: bar.progress(j / t, text=f"{j} / {t} belge hazırlandı"))
            bar.empty()
            ss[f"{anahtar}|hazir"] = (imza, kb.docx_yap(bl) if bl else None, kb.html_yap(bl, dosya_adi).encode("utf-8") if bl else None,
                                      n - len(hatalar), hatalar, excel(secili) if excel and bl else None)
        hazir = ss.get(f"{anahtar}|hazir")
        if hazir and hazir[0] == imza:
            _, docx, html_, adet, hatalar, xl = hazir
            for i, h in hatalar[:5]:
                st.caption(f":orange[⚠ {etiket.get(i, i)}: {h}]")
            if docx:
                st.caption(f"{adet} belge tek dosyada, her biri yeni sayfadan başlar.")
                c1, c2 = st.columns(2)
                kw = {"on_click": erisim} if erisim else {}
                c1.download_button("⬇️ Word olarak indir", docx, file_name=f"{dosya_adi}.docx", mime=DOCX, key=f"{anahtar}|w", width="stretch", **kw)
                c2.download_button("🖨️ Yazdırılacak sayfayı indir", html_, file_name=f"{dosya_adi}.html", mime="text/html", key=f"{anahtar}|h",
                                   width="stretch", help="İndirilen sayfa tarayıcıda açılır; üstündeki düğmeyle yazdırılır ya da PDF olarak kaydedilir.",
                                   **kw)
                if xl:
                    st.download_button("⬇️ Excel olarak indir (her biri ayrı sayfada)", xl, file_name=f"{dosya_adi}.xlsx",
                                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"{anahtar}|x", **kw)


