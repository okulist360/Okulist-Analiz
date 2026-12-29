# Tüm hakları Dijital Eğitim'e aittir.
import pandas as pd
import streamlit as st

import kayit_aktarim as ka
import kayit_belge as kb
import kayit_sayfalar as kys
import kayit_vt as kv
import yenileme_takip as yt
from arayuz_ortak import donem_kutusu, ozet, sutun_kipi

GORUNUM = ("Yenileme sözleşmesi hazırla", "Yenileme durumu ve oranı")


def _yuzde(v):
    return "–" if v is None else f"%{v:.1f}".replace(".", ",")


def _sayim_tablosu(satirlar, sinifli):
    ad = lambda s, c, x: {"Şube": s, **({"Sınıf": c} if sinifli else {}), "Mevcut": x["mevcut"], "Mezun olacak": x["mezun"], "Yenileyen": x["yeniledi"],
                          "Kararsız": x["kararsiz"], "Ayrılacak": x["ayrilacak"], "Görüşülmedi": x["gorusulmedi"], "Yenileme %": x["oran"]}
    return pd.DataFrame([ad(s, c, x) for s, c, x in yt.kirilim(satirlar, sinifli)] + [ad("Toplam", "", yt.say(satirlar))])


def bolum(con):
    donem = int(donem_kutusu("yt_donem", etiket="Biten dönem",
                             help="Bu dönemin öğrencileri izlenir; gelecek dönem durumu bir sonraki dönem içindir."))
    kisit = kys.SUBELER(con)
    tum = yt.liste(con, kys.K(), donem, kisit)
    st.caption(f"{kv.donem_etiketi(donem)} öğrencilerinin {kv.donem_etiketi(donem + 1)} durumu.",
               help="Onaylı gelecek dönem sözleşmesi olan öğrenci kendiliğinden “Yeniledi” olur; taslak sözleşme yenileme sayılmaz (listede “· taslak” yazar). 12. sınıflar ve bir üst "
                    "sınıfı kurumda olmayan kademe sonu sınıfları (Ana Sınıfı, 4., 8.) mezun olacak sayılır, orana girmez. Yıl içinde ayrılan öğrenci mevcut "
                    "sayılmaz. Yenileme oranı = yenileyen / (mevcut − mezun olacak).")
    if not tum:
        st.info("Bu dönemde onaylı sözleşme yok.")
        return
    subeler = {r["sube_id"]: r["sube"] for r in tum}
    sube = (st.selectbox("Şube", [None] + sorted(subeler, key=subeler.get), format_func=lambda i: "Hepsi" if i is None else subeler[i], key=f"yt_sube|{donem}")
            if len(subeler) > 1 else None)
    satirlar = [r for r in tum if sube in (None, r["sube_id"])]
    n, hedef = yt.say(satirlar), yt.hedef_oran(con, kys.K(), donem)
    ozet([("Mevcut", n["mevcut"]), ("Mezun olacak", n["mezun"] or None), ("Yenileyen", n["yeniledi"]), ("Kararsız", n["kararsiz"]), ("Ayrılacak", n["ayrilacak"]),
          ("Görüşülmedi", n["gorusulmedi"])])
    gereken = -(-round(hedef * n["payda"], 6) // 100) if hedef is not None else 0
    fark = int(gereken) - n["yeniledi"]
    ozet([("Yenileme oranı", _yuzde(n["oran"])), ("Hedef", _yuzde(hedef) if hedef is not None else None),
          ("Hedefe kalan", (f"{fark} öğrenci" if fark > 0 else "hedefe ulaşıldı") if hedef is not None and n["payda"] else None)])
    g = yt.gecen_yil(con, kys.K(), donem, [sube] if sube else kisit)
    st.markdown("Geçen yıl aynı gün: " + (f"**{g['yenileyen']}** öğrenci yenilemişti ({kb.tr_tarih(g['gun'])}, {g['payda']} öğrenciden, **{_yuzde(g['oran'])}**); "
                                          f"dönemin tamamında {g['sonuc']}." if g else "**veri yok**"))
    if kv.izin(kys.K(), "yonetim_yaz"):
        with st.expander("Hedef yenileme oranı"):
            c = st.columns([1, 1, 2], vertical_alignment="bottom")
            yeni = c[0].number_input("Hedef (%)", 0.0, 100.0, hedef, step=1.0, format="%.1f", key=f"yt_hedef|{donem}" + kys.G(),
                                     help="Bütün şubeler için tek orandır; yalnız bu ekranda karşılaştırma içindir. Kutuyu boşaltıp kaydederseniz hedef kalkar.")
            if c[1].button("Kaydet", key="yt_hedef_kaydet"):
                if kys.dene(yt.hedef_yaz, con, kys.K(), donem, yeni, basari="Hedef yenileme oranı kaydedildi.")[0]:
                    kys.yenile()
    sinifli = st.checkbox("Sınıflara göre göster", value=True, key="yt_sinifli")
    sayim = _sayim_tablosu(satirlar, sinifli)
    st.dataframe(sayim, hide_index=True, width="stretch", column_config={"Yenileme %": st.column_config.NumberColumn(format="%.1f")})
    nd = pd.DataFrame(yt.nedenler(satirlar), columns=["Neden", "Ayrılacak", "Kararsız"])
    neden_gorur = kv.izin(kys.K(), "ayrilma_nedeni")
    if len(nd) and neden_gorur:
        st.markdown("**Nedenler**")
        st.dataframe(nd, hide_index=True, width="stretch")

    st.markdown("**Öğrenciler**")
    c = st.columns(2)
    secenek = ["Hepsi"] + list(yt.DURUMLAR)
    durum = c[0].selectbox("Durum", secenek, key="yt_durum", format_func=lambda d: yt.DURUMLAR.get(d, d))
    siniflar = ["Hepsi"] + [x[1] for x in yt.kirilim([{**r, "sube": "", "sube_id": 0} for r in satirlar])]
    sinif = c[1].selectbox("Sınıf", siniflar, key=f"yt_sinif|{sube}")
    gor = [r for r in satirlar if r["girer"] and durum in ("Hepsi", r["durum"]) and sinif in ("Hepsi", r["sinif"])]
    yazar = kv.izin(kys.K(), "kayit_yaz")
    df = pd.DataFrame([{"Öğrenci": r["ogrenci"], "Veli": r["veli"], "Şube": r["sube"], "Sınıf": r["sinif"],
                        "Durum": yt.DURUMLAR[r["durum"]] + (" · taslak" if r["taslak"] else ""), **({"Neden": yt.NEDENLER.get(r["neden"], "")} if neden_gorur else {}),
                        **({"Not": r["notlar"] or ""} if yazar and neden_gorur else {}),
                        "Son değişiklik": f"{kb.tr_tarih(r['zaman'][:10])} {r['kullanici']}" if r["kaynak"] == "elle" else
                        f"Sözleşme {r['yeni_no'] or ''} · {kb.tr_tarih(r['yeni_tarih'])}" if r["kaynak"] else ""} for r in gor])
    if not gor:
        st.info("Bu seçimde öğrenci yok.")
    else:
        kys.erisim_yaz(con, "yenileme durumu listesi", "liste yenileme durumu")
        sira = sutun_kipi("yt_sutun_kipi", list(df.columns), ["Öğrenci", "Sınıf", "Durum"], ["Şube"] + (["Neden"] if neden_gorur else []))
        sec = st.dataframe(df, hide_index=True, width="stretch", height=min(420, 60 + 35 * len(df)), column_order=sira, on_select="rerun",
                           selection_mode="multi-row", key=f"yt_tablo|{donem}|{sube}|{durum}|{sinif}" + kys.G())
        secili = [gor[i] for i in sec.selection.rows if i < len(gor)]
        if yazar:
            _durum_formu(con, donem, secili)
    if kv.izin(kys.K(), "tutar_gor"):
        ex = pd.DataFrame([{"Öğrenci": r["ogrenci"], "Veli": r["veli"], "Şube": r["sube"], "Sınıf": r["sinif"],
                            "Durum": yt.DURUMLAR[r["durum"]] if r["durum"] else "Mezun olacak",
                            **({"Neden": yt.NEDENLER.get(r["neden"], "")} if neden_gorur else {})} for r in satirlar])
        st.download_button("⬇️ Excel olarak indir", ka.tutarli_xlsx_gec(kys.K(), {"Özet": _sayim_tablosu(satirlar, True), **({"Nedenler": nd} if len(nd) and neden_gorur else {}),
                                                                                  "Öğrenciler": ex}),
                           file_name=f"yenileme_durumu_{donem + 1}.xlsx", mime=kys.XLSX, key="yt_excel", on_click=kys._indirildi, args=("yenileme durumu listesi",))
    else:
        st.download_button("⬇️ Sayıları Excel olarak indir", ka.xlsx_gec({"Özet": _sayim_tablosu(satirlar, True)}), file_name=f"yenileme_ozeti_{donem + 1}.xlsx",
                           mime=kys.XLSX, key="yt_excel_ozet")


def _durum_formu(con, donem, secili):
    if not secili:
        st.caption("Durum yazmak için bir ya da birden çok satırı seçin (soldaki kutular).")
        return
    elle = [r for r in secili if r["yeni_durum"] not in ("onayli", "ayrildi")]
    if not elle:
        st.caption("Seçilen öğrencilerin gelecek dönem sözleşmesi onaylandı; durum sözleşmeden gelir.")
        return
    with st.container(border=True):
        st.markdown(f"**Seçilen {len(elle)} öğrencinin durumu**" + (f" · {elle[0]['ogrenci']}" if len(elle) == 1 else ""))
        if len(elle) < len(secili):
            st.caption(f"Sözleşmesi onaylı {len(secili) - len(elle)} öğrenci değişmez.")
        ilk = elle[0] if len(elle) == 1 else {}
        a = f"yt_f|{ilk.get('ogrenci_id', 'toplu')}"
        c = st.columns(2)
        durum = c[0].selectbox("Durum", list(yt.ELLE), index=yt.ELLE.index(ilk["durum"]) if ilk.get("durum") in yt.ELLE[:2] else None,
                               format_func=yt.DURUMLAR.get, placeholder="Seçin",
                               key=f"{a}|durum" + kys.G())
        neden = notlar = None
        if durum in ("kararsiz", "ayrilacak"):
            nl = [None] + list(yt.NEDENLER)
            neden = c[1].selectbox("Neden" + ("" if durum == "ayrilacak" else " (isteğe bağlı)"), nl, index=nl.index(ilk.get("neden")),
                                   format_func=lambda x: "Seçin" if x is None else yt.NEDENLER[x], key=f"{a}|neden" + kys.G())
            notlar = st.text_input("Kısa not (isteğe bağlı)", value=ilk.get("notlar") or "", max_chars=yt.NOT_SINIRI, key=f"{a}|not" + kys.G())
            st.caption(yt.NOT_IPUCU + (" Bu öğrenci için kayıtlı neden / not var; onu görme yetkiniz yok. Boş bırakırsanız olduğu gibi kalır." if ilk.get("neden_gizli") else ""))
        if st.button("Durumu kaydet", type="primary", key="yt_kaydet", disabled=durum is None):
            if kys.dene(yt.durum_yaz, con, kys.K(), donem, [r["ogrenci_id"] for r in elle], durum, neden, notlar,
                        basari=f"{len(elle)} öğrencinin durumu kaydedildi.")[0]:
                kys.yenile()
