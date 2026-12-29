# Tüm hakları Dijital Eğitim'e aittir.
import zlib
from datetime import date

import pandas as pd
import streamlit as st

import kayit_aktarim as ka
import kayit_belge as kb
import kayit_sayfalar as kys
import kayit_vt as kv
import zimmet as zm


def _izin(i):
    return kv.izin(kys.K(), i)


def kiymet_listesi(con, df):
    satir = []
    if df is not None and not df.empty:
        for r in df.itertuples():
            satir.append({"anahtar": zm.fatura_anahtari(r.fatura_uuid, r.sira), "ad": r.mal_adi or "", "tarih": r.tarih,
                          "belge_no": r.fatura_no or "", "firma": r.firma or "", "tutar": float(r.tutar or 0),
                          "miktar": max(1, int(round(float(r.miktar or 1))))})
    satir += zm.gider_kiymetleri(con)
    suren = {}
    for z in zm.etkin(con):
        suren.setdefault(z["kiymet"], []).append(z)
    for s in satir:
        z = suren.get(s["anahtar"], [])
        s["zimmetli"] = sum(x["adet"] for x in z)
        s["kimde"] = ", ".join(f"{x['kisi_ad']}" + (f" ({x['adet']})" if x["adet"] > 1 else "") for x in z)
        s["nerede"] = ", ".join(sorted({x["yer"] for x in z if x["yer"]}))
        s["teslim"] = min((x["teslim"] for x in z), default="")
    return satir


ELLE = ("elle", "", "+ Listede yok – adı elle yaz")


def _kisi_secimi(con, anahtar, haric=None):
    kisiler = [x for x in zm.kisiler(con) if (x["tur"], x["ref"]) != haric] + [{"tur": ELLE[0], "ref": ELLE[1], "ad": "", "etiket": ELLE[2]}]
    ki = kys.bos_secim("Kimde", range(len(kisiler)), lambda i: kisiler[i]["etiket"], anahtar)
    if ki is None:
        return None
    x = kisiler[ki]
    if x["tur"] != "elle":
        return x["tur"], x["ref"], x["ad"]
    ad = st.text_input("Adı soyadı", key=anahtar + "_elle", placeholder="ör. Ayşe Örnek (listede olmayan kişi)").strip()
    return ("elle", ad, ad) if ad else None


def _tutanak(con, zimmetler, dosya, anahtar):
    ad = st.text_input("Tutanakta yazılacak ad", value=zimmetler[0]["kisi_ad"], key=anahtar + "_ad",
                       help="Listeden kısaltılmış ad geldiyse (ör. “Ayş.. Örn..”) tam adı yazın. Bu ad yalnız tutanağa basılır, programa kaydedilmez.")
    kys.belge_dugmeleri(zm.tutanak_bloklari(con, zimmetler, kisi_adi=ad), dosya, anahtar, onizle=False)


def bolum(df):
    st.divider()
    st.subheader("Zimmet")
    st.caption("Demirbaşın kimde ve nerede olduğu, teslim / iade / devir geçmişi ve imza satırlı zimmet tutanağı. Amortisman ve muhasebe "
               "kayıtlarını etkilemez.",
               help="Kişi listesi: program kullanıcıları, Eğitim › öğretmenler ve personel carileri. Bir kalemden birden çok adet varsa "
                    "(ör. 30 sandalye) adet adet farklı kişilere / odalara zimmetlenebilir. Zimmet silinmez: iade ya da devir tarihiyle kapanır, geçmişte kalır.")
    con = kv.baglan()
    try:
        kys.ileti()
        kiymetler = kiymet_listesi(con, df)
        t = kys.sekmeler(["Kıymete göre", "Personele göre", "Geçmiş"], "sk_zimmet")
        with t[0]:
            _kiymete_gore(con, kiymetler)
        with t[1]:
            _kisiye_gore(con)
        with t[2]:
            _gecmis(con, kiymetler)
    finally:
        con.close()


def _tarih(t):
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if t else ""


def _kiymete_gore(con, kiymetler):
    if not kiymetler:
        st.info("Zimmetlenecek demirbaş yok (sabit kıymet listesi ve gider belgelerinin demirbaş satırları boş).")
        return
    secim = st.segmented_control("Göster", ["Hepsi", "Zimmetli", "Zimmetsiz"], default="Hepsi", key="zm_suz") or "Hepsi"
    liste = [k for k in kiymetler if secim == "Hepsi" or (secim == "Zimmetli") == bool(k["zimmetli"])]
    df = pd.DataFrame([{"Tarih": _tarih(k["tarih"]), "Demirbaş": k["ad"], "Belge No": k["belge_no"], "Firma": k["firma"],
                        "Tutar (TL)": k["tutar"], "Adet": k["miktar"], "Zimmetli adet": k["zimmetli"], "Kimde": k["kimde"],
                        "Nerede": k["nerede"], "Teslim": _tarih(k["teslim"])} for k in liste])
    if df.empty:
        st.info("Bu süzgeçte kalem yok.")
        return
    st.dataframe(df, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(df)), column_config={"Tutar (TL)": kys.para()})
    st.download_button("⬇️ Excel olarak indir", ka.xlsx_gec({"Zimmet listesi": df}), file_name="zimmet_listesi.xlsx", mime=kys.XLSX, key="zm_x1")
    idx = st.selectbox("Demirbaş", range(len(liste)), key="zm_kiymet",
                       format_func=lambda i: f"{liste[i]['ad'][:60]} · {_tarih(liste[i]['tarih'])} · {liste[i]['belge_no']}"
                                             + (f" · {liste[i]['kimde']}" if liste[i]["kimde"] else " · zimmetsiz"))
    k = liste[idx]
    suren = zm.etkin(con, k["anahtar"])
    yazabilir = _izin("analiz_yaz")
    g = kys.G()
    kalan = k["miktar"] - k["zimmetli"]
    if yazabilir and kalan > 0:
        with st.expander("➕ Zimmet ver", expanded=not suren):
            c = st.columns([3, 2, 1, 1])
            with c[0]:
                kisi = _kisi_secimi(con, f"zm_kisi{g}")
            yer = c[1].text_input("Nerede (şube / oda)", key=f"zm_yer{g}", placeholder="ör. 2. kat öğretmenler odası")
            adet = c[2].number_input("Adet", min_value=1, max_value=kalan, value=1, step=1, key=f"zm_adet{g}") if kalan > 1 else 1
            teslim = c[3].date_input("Teslim tarihi", value=date.today(), max_value=date.today(), format="DD.MM.YYYY", key=f"zm_tes{g}")
            if st.button("Zimmetle", type="primary", key=f"zm_ver{g}", disabled=kisi is None):
                ok, zid = kys.dene(zm.zimmetle, con, kys.K(), k["anahtar"], k["ad"], kisi[0], kisi[1], yer, teslim.isoformat(), adet, k["miktar"])
                if ok:
                    st.session_state["kayit_ileti"] = kys.gunlu(f"Zimmet kaydedildi ({kisi[2]}). Tutanağı aşağıdan alabilirsiniz.", teslim)
                    kys.yenile()
    if not suren:
        return
    st.markdown("**Süren zimmet**")
    zi = 0
    if len(suren) > 1:
        zi = st.selectbox("Zimmet", range(len(suren)), key="zm_sec",
                          format_func=lambda i: f"{suren[i]['kisi_ad']} · {suren[i]['adet']} adet · {suren[i]['yer'] or ''} · {_tarih(suren[i]['teslim'])}")
    z = suren[zi]
    st.caption(f"{z['kisi_ad']} · {z['adet']} adet · {z['yer'] or 'yer yazılmadı'} · teslim {_tarih(z['teslim'])}")
    _tutanak(con, [z], f"zimmet_tutanagi_{z['id']}", f"zm_tut{z['id']}")
    if not yazabilir:
        return
    c = st.columns(2)
    with c[0].expander("↩️ İade al"):
        tarih = st.date_input("İade tarihi", value=date.today(), max_value=date.today(), format="DD.MM.YYYY", key=f"zm_it{g}")
        not_ = st.text_input("Not (ör. sağlam teslim alındı)", key=f"zm_in{g}")
        if st.button("İadeyi kaydet", key=f"zm_iade{g}"):
            if kys.dene(zm.iade_al, con, kys.K(), z["id"], tarih.isoformat(), not_, basari="İade kaydedildi; zimmet geçmişte duruyor.", kayit_gunu=tarih)[0]:
                kys.yenile()
    with c[1].expander("🔁 Başka kişiye devret"):
        kisi = _kisi_secimi(con, f"zm_dk{g}", haric=(z["kisi_tur"], z["kisi_ref"]))
        yer = st.text_input("Nerede", value=z["yer"] or "", key=f"zm_dy{g}")
        tarih = st.date_input("Devir tarihi", value=date.today(), max_value=date.today(), format="DD.MM.YYYY", key=f"zm_dt{g}")
        if st.button("Devret", key=f"zm_devret{g}", disabled=kisi is None):
            if kys.dene(zm.devret, con, kys.K(), z["id"], kisi[0], kisi[1], yer, tarih.isoformat(),
                        basari=f"Zimmet {kisi[2]} adlı kişiye devredildi; yeni tutanağı alabilirsiniz.", kayit_gunu=tarih)[0]:
                kys.yenile()


def _kisiye_gore(con):
    suren = zm.etkin(con)
    kisiler = {}
    for z in suren:
        kisiler.setdefault((z["kisi_tur"], z["kisi_ref"]), z["kisi_ad"])
    if not kisiler:
        st.info("Süren zimmet yok.")
        _kvkk(con)
        return
    anahtarlar = sorted(kisiler, key=lambda a: kisiler[a])
    a = st.selectbox("Kişi", anahtarlar, key="zm_kisi_sec",
                     format_func=lambda x: f"{kisiler[x]} ({zm.KISI_TURLERI[x[0]].lower()}) · "
                                           f"{sum(1 for z in suren if (z['kisi_tur'], z['kisi_ref']) == x)} kalem")
    zl = zm.etkin(con, kisi=a)
    df = pd.DataFrame([{"Demirbaş": z["kiymet_adi"], "Adet": z["adet"], "Nerede": z["yer"] or "", "Teslim": _tarih(z["teslim"])} for z in zl])
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("Kişinin bütün zimmetleri tek tutanakta (imza satırlı):")
    _tutanak(con, zl, f"zimmet_listesi_{a[0]}", f"zm_kt_{a[0]}_{zlib.crc32(a[1].encode())}")
    tum = pd.DataFrame([{"Kişi": z["kisi_ad"], "Demirbaş": z["kiymet_adi"], "Adet": z["adet"], "Nerede": z["yer"] or "",
                         "Teslim": _tarih(z["teslim"])} for z in sorted(suren, key=lambda z: (z["kisi_ad"], z["teslim"]))])
    st.download_button("⬇️ Personele göre zimmet listesi (Excel, herkes)", ka.xlsx_gec({"Personele göre zimmet": tum}),
                       file_name="personele_gore_zimmet.xlsx", mime=kys.XLSX, key="zm_x2")
    _kvkk(con)


def _kvkk(con):
    if not _izin("kvkk_yaz"):
        return
    kayitli = zm.kisiler_kayitli(con)
    if not kayitli:
        return
    with st.expander("🔒 KVKK: kişinin zimmet dökümü ve anonimleştirme"):
        anahtar = sorted(kayitli, key=lambda a: kayitli[a])
        a = st.selectbox("Kişi", anahtar, key="zm_kvkk_kisi", format_func=lambda x: f"{kayitli[x]} ({zm.KISI_TURLERI[x[0]].lower()})")
        ok, bl = kys.dene(zm.kisi_dokumu_bloklari, con, kys.K(), a[0], a[1], yazma=False)
        if ok:
            kys.erisim_yaz(con, "zimmet kişi dökümü", f"zimmet kişisi {a[0]}")
            kys.belge_dugmeleri(bl, "zimmet_kisi_dokumu", f"zm_kvkk_{a[0]}_{zlib.crc32(a[1].encode())}", onizle=False)
        st.caption("Anonimleştirme: kişinin adı ve notlar silinir; demirbaş, yer ve tarihler kalır. Süren zimmeti olan kişi anonimleştirilmez.")
        onay = st.checkbox("Bu kişinin zimmet kayıtlarındaki adı geri dönüşsüz silinsin", key=f"zm_kvkk_onay{kys.G()}")
        if st.button("Anonimleştir", key=f"zm_kvkk_anon{kys.G()}", disabled=not onay):
            if kys.dene(zm.kisi_anonimlestir, con, kys.K(), a[0], a[1], basari="Kişinin zimmet kayıtları anonimleştirildi.")[0]:
                kys.yenile()


def _gecmis(con, kiymetler):
    g = zm.gecmis(con)
    if not g:
        st.info("Henüz zimmet kaydı yok.")
        return
    neden = {"iade": "İade", "devir": "Devir"}
    df = pd.DataFrame([{"No": z["id"], "Demirbaş": z["kiymet_adi"], "Kişi": z["kisi_ad"], "Adet": z["adet"], "Nerede": z["yer"] or "",
                        "Teslim": _tarih(z["teslim"]), "Bitiş": _tarih(z["bitis"]), "Durum": neden.get(z["bitis_neden"], "Sürüyor"),
                        "Not": z["bitis_not"] or z["aciklama"] or "", "Kaydeden": z["kullanici"] or ""} for z in g])
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("⬇️ Excel olarak indir", ka.xlsx_gec({"Zimmet geçmişi": df}), file_name="zimmet_gecmisi.xlsx", mime=kys.XLSX, key="zm_x3")
