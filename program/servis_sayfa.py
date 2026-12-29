# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import pandas as pd
import streamlit as st

import arayuz
import kayit_aktarim as ka
import kayit_sayfalar as kys
import kayit_vt as kv
import servis as sv

XLSX = kys.XLSX
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")


def _izin(i):
    return kv.izin(kys.K(), i)


def _ay(ay):
    return f"{AYLAR[int(ay[5:7]) - 1]} {ay[:4]}"


def _yerler(a):
    if not a:
        return ""
    ileri = f" ({a['baslangic'][8:10]}.{a['baslangic'][5:7]} gününden)" if a["baslangic"] > sv.gosterim_gunu(a["donem"]) else ""
    return a["ad"] + (f" · {a['durak']}" if a["durak"] else "") + ileri


def sayfa_servis(ana, surum, durum, f):
    st.title("Servis Listesi")
    st.caption("Güzergâhlar, öğrencilerin güzergâh ve durakları, doluluk ve yolcu listesi. Bu sayfa sözleşme tutarını, tahsilatı ve muhasebe kayıtlarını değiştirmez; "
               "taşıyıcıya ya da veliye bildirim gönderilmez.")
    con = kv.baglan()
    try:
        kys.ileti()
        okullar = sv.gorulen_subeler(con, kys.K())
        if not okullar:
            st.info("Henüz şube (okul) tanımlanmadı. Şubeyi Yönetici tanımlar (Kayıt ayarları › Kurum); yöneticinize başvurun.")
            return
        bugun = kv.donem_bugun()
        donemler = sorted({r[0] for r in con.execute("SELECT DISTINCT donem FROM sozlesmeler UNION SELECT DISTINCT donem FROM sv_guzergah")} | {bugun, bugun + 1}, reverse=True)
        c1, c2 = st.columns([3, 1])
        ad = {s["id"]: s["okul"] for s in okullar}
        with c1:
            sube = st.selectbox("Okul / şube", list(ad), format_func=ad.get, key="sv_sube")
        with c2:
            donem = st.selectbox("Dönem", donemler, index=donemler.index(bugun), format_func=kv.donem_etiketi, key="sv_donem")
        adlar = ["Doluluk", "Öğrenci ataması", "Güzergâhlar", "Yolcu listesi"] + (["Gelir ve maliyet"] if _izin("tutar_gor") else [])
        t = kys.sekmeler(adlar, "sk_servis")
        with t[0]:
            _doluluk(con, sube, donem, okullar)
        with t[1]:
            _atama(con, sube, donem)
        with t[2]:
            _guzergahlar(con, ana, sube, donem)
        with t[3]:
            _yolcu(con, sube, donem)
        if len(t) > 4:
            with t[4]:
                _gelir_maliyet(con, ana, sube, donem, okullar)
    finally:
        con.close()


def _kapsam(sube, okullar, anahtar):
    if len(okullar) < 2:
        return [sube]
    return [s["id"] for s in okullar] if st.toggle("Bütün okulları göster", key=anahtar) else [sube]


def _doluluk(con, sube, donem, okullar):
    k = kys.K()
    kapsam = _kapsam(sube, okullar, "sv_dol_hepsi")
    d = sv.doluluk(con, k, kapsam, donem)
    if not d["guzergahlar"]:
        st.info("Bu dönem için güzergâh açılmadı. **Güzergâhlar** sekmesinden ekleyin.")
        return
    a, b = sv.uyarilar(con, k, kapsam, donem)
    tp = d["toplam"]
    m = st.columns(4)
    m[0].metric("Servisteki öğrenci", tp["ogrenci"])
    m[1].metric("Dolu / kapasite", f"{tp['dolu']} / {tp['kapasite']}", help="Bir güzergâhın dolu koltuğu, sabah ve akşam yolcusunun büyük olanıdır.")
    m[2].metric("Kapasiteyi aşan güzergâh", tp["asim"])
    m[3].metric("Güzergâhı olmayan", len(a), help="Sözleşmesinde servis kalemi olup güzergâha atanmamış öğrenci sayısı.")
    if tp["asim"]:
        st.error("Kapasiteyi aşan güzergâh: " + ", ".join(f"**{x['ad']}** ({x['dolu']} öğrenci / {x['kapasite']} koltuk)" for x in d["guzergahlar"] if x["asim"]))
    if a or b:
        st.warning(f"Servis ücreti olup güzergâhı olmayan **{len(a)}**, güzergâhta olup sözleşmesinde servis kalemi olmayan **{len(b)}** öğrenci var; "
                   "listeleri **Öğrenci ataması** sekmesinde.")
    satir = [[x["okul"], x["ad"], x["arac"], sv.GUZERGAH_YONLERI[x["yon"]], x["sabah"], x["aksam"], x["kapasite"], f"%{x['oran'] * 100:.0f}",
              "Kapasite aşıldı" if x["asim"] else ""] for x in d["guzergahlar"]]
    satir += [[x["okul"], "Okul toplamı", None, None, x["sabah"], x["aksam"], x["kapasite"], f"%{x['oran'] * 100:.0f}", ""] for x in d["subeler"]]
    df = pd.DataFrame(satir, columns=["Okul", "Güzergâh", "Araç", "Yön", "Sabah", "Akşam", "Kapasite", "Doluluk", "Durum"])
    if len(kapsam) == 1:
        df = df.drop(columns="Okul")
    st.dataframe(df.style.apply(lambda r: [("color: #c62828; font-weight: 600" if r["Durum"] else "font-weight: 600" if r["Güzergâh"] == "Okul toplamı" else "")] * len(r),
                                axis=1), hide_index=True, width="stretch")
    st.caption(f"{sv._tr(d['gun'])} günündeki yolcular. Ayrılan, servisi bırakan ya da başka okula nakil olan öğrenci kendi gününde listeden düşer.")
    _excel(con, kapsam, donem, "sv_dol_xlsx", None)


def _excel(con, kapsam, donem, anahtar, son_ay):
    sayfalar = sv.ozet_tablolari(con, kys.K(), kapsam, donem, son_ay)
    veri = ka.tutarli_xlsx_gec(kys.K(), sayfalar) if len(sayfalar) > 1 else ka.xlsx_gec(sayfalar)
    st.download_button("⬇️ " + ("Doluluk ve maliyet özeti (Excel)" if len(sayfalar) > 1 else "Doluluk özeti (Excel)"), veri,
                       file_name=f"servis_ozeti_{donem}.xlsx", mime=XLSX, key=anahtar)


def _uyari_tablosu(liste, baslik, aciklama):
    with st.expander(f"{baslik} ({len(liste)})", expanded=bool(liste)):
        if not liste:
            st.caption("Bu durumda öğrenci yok.")
            return
        st.caption(aciklama)
        st.dataframe(pd.DataFrame([[r["ogrenci"], r["sinif"], r["neden"]] for r in liste], columns=["Öğrenci", "Sınıf", "Neden"]), hide_index=True, width="stretch")


def _atama(con, sube, donem):
    k = kys.K()
    gl = sv.guzergahlar(con, k, sube, donem, kapali=True)
    kart = {g["id"]: g for g in gl}
    liste = sv.ogrenciler(con, k, sube, donem)
    kys.erisim_yaz(con, "servis listesi", f"liste servis şube #{sube} {donem}")
    a, b = sv.uyarilar(con, k, sube, donem)
    _uyari_tablosu(a, "Servis ücreti olup güzergâhı olmayan öğrenciler", "Sözleşmesinde servis kalemi var, süren ya da başlayacak servis ataması yok. Aşağıdan güzergâha "
                   "atayın; öğrenci servisi kullanmayacaksa sözleşme değişikliğiyle servis kalemi çıkarılır.")
    _uyari_tablosu(b, "Güzergâhta olup servis kalemi olmayan öğrenciler", "Öğrenci serviste ama sözleşmesinde servis ücreti yok. Servis kalemi sözleşme değişikliğiyle "
                   "eklenir ya da servis ataması bitirilir.")
    st.markdown("**Öğrenciler**")
    c1, c2 = st.columns([2, 2], vertical_alignment="bottom")
    goster = c1.selectbox("Göster", ["Servis öğrencileri", "Yalnız güzergâhı olmayanlar", "Bütün öğrenciler"], key="sv_goster",
                          help="Servis öğrencileri: sözleşmesinde servis kalemi olan ya da güzergâha atanmış öğrenciler.")
    ara = c2.text_input("Öğrenci ya da sınıf ara", key="sv_ara")
    if goster == "Yalnız güzergâhı olmayanlar":
        liste = [r for r in liste if r["servis"] and not (r["sabah"] or r["aksam"])]
    elif goster == "Servis öğrencileri":
        liste = [r for r in liste if r["servis"] or r["sabah"] or r["aksam"]]
    if ara.strip():
        aranan = sv.ks.arama(ara)
        liste = [r for r in liste if aranan in sv.ks.arama(r["ogrenci"]) or aranan in sv.ks.arama(r["sinif"])]
    if not liste:
        st.info("Bu seçimde öğrenci yok. Liste, bu dönemde onaylı sözleşmesi olan öğrencilerden gelir.")
        return
    for r in liste:
        for y in sv.YONLER:
            if r[y]:
                r[y] = r[y] | {"ad": kart[r[y]["guzergah_id"]]["ad"], "donem": donem}
    tablo = pd.DataFrame([[r["ogrenci"], r["sinif"], "Var" if r["servis"] else "Yok", _yerler(r["sabah"]), _yerler(r["aksam"])] for r in liste],
                         columns=["Öğrenci", "Sınıf", "Servis kalemi", "Sabah", "Akşam"])
    if not _izin("egitim_yaz"):
        st.dataframe(tablo, hide_index=True, width="stretch")
        return
    sec = st.dataframe(tablo, hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row",
                       key=f"sv_liste|{sube}|{donem}|{goster}|{ara}" + kys.G())
    secili = [liste[i]["sozlesme_id"] for i in sec.selection.rows if i < len(liste)]
    st.caption(f"**{len(secili)} öğrenci seçili.** Tablodan öğrencileri işaretleyin (başlıktaki kutu hepsini seçer), sonra güzergâha atayın ya da servisini bitirin.")
    acik = {i: g for i, g in kart.items() if g["aktif"]}
    if not acik:
        st.info("Atama için önce **Güzergâhlar** sekmesinden güzergâh ekleyin.")
        return
    bas, bit = (date.fromisoformat(x) for x in sv.donem_araligi(donem))
    with st.container(border=True):
        st.markdown("**Güzergâha ata**")
        c1, c2, c3, c4 = st.columns([3, 3, 2, 2], vertical_alignment="bottom")
        gid = kys.bos_secim("Güzergâh", list(acik), lambda i: acik[i]["ad"], f"sv_ata_g|{sube}|{donem}" + kys.G(), c1)
        dl = {d["id"]: d["ad"] for d in sv.duraklar(con, k, gid)} if gid else {}
        durak = c2.selectbox("Durak", [None] + list(dl), format_func=lambda i: "– durak yok –" if i is None else dl[i], key=f"sv_ata_d|{gid}" + kys.G())
        yonler = [y for y in sv.YONLER if not gid or acik[gid]["yon"] in ("ikisi", y)]
        secenek = ["Sabah ve akşam"] * (len(yonler) == 2) + [sv.YONLER[y] for y in yonler]
        yon = c3.selectbox("Yön", secenek, key=f"sv_ata_y|{gid}" + kys.G())
        gun = c4.date_input("Başlangıç", value=None, min_value=bas, max_value=bit, format="DD.MM.YYYY", key="sv_ata_t" + kys.G(),
                            help="Boş bırakılırsa: ilk atamada dönem başı (sözleşme daha sonra yapıldıysa sözleşme günü), güzergâh değişikliğinde bugün.")
        if st.button(f"Seçilenleri ata ({len(secili)} öğrenci)", type="primary", disabled=not secili or not gid, key="sv_ata" + kys.G()):
            hedef = [y for y, a_ in sv.YONLER.items() if yon in (a_, "Sabah ve akşam")]
            tamam, r = kys.dene(sv.ata, con, k, secili, donem, gid, durak, hedef, gun, basari=f"{len(secili)} öğrenci {acik[gid]['ad']} güzergâhına atandı.")
            if tamam:
                if r["asim"]:
                    st.session_state["sv_asim"] = r["asim"]
                kys.yenile()
    for m in st.session_state.pop("sv_asim", []):
        st.warning(m)
    with st.expander("Servisi bitir (servisi bırakan öğrenci)"):
        st.caption("Okuldan ayrılan öğrenci kendiliğinden düşer. Okula devam edip servisi bırakan öğrencinin son servis gününü yazın. Sözleşmedeki servis ücreti "
                   "değişmez; düşecekse sözleşme değişikliği ayrıca yapılır.")
        c1, c2, c3 = st.columns([2, 2, 3], vertical_alignment="bottom")
        son = c1.date_input("Son servis günü", value=date.fromisoformat(sv.gosterim_gunu(donem)), min_value=bas, max_value=bit, format="DD.MM.YYYY", key=f"sv_bir_t|{donem}" + kys.G())
        yon = c2.selectbox("Yön", ["Sabah ve akşam", *sv.YONLER.values()], key="sv_bir_y" + kys.G())
        if c3.button(f"Seçilenlerin servisini bitir ({len(secili)} öğrenci)", disabled=not secili or son is None, key="sv_birak" + kys.G()):
            hedef = [y for y, a_ in sv.YONLER.items() if yon in (a_, "Sabah ve akşam")]
            if kys.dene(sv.birak, con, k, secili, donem, son, hedef, basari="Servis ataması bitirildi.")[0]:
                kys.yenile()


def _firmalar(con, ana, sube, donem):
    try:
        return sv.tasima_firmalari(con, ana, kys.K(), sube, donem) if _izin("analiz") else []
    except kv.Yetkisiz:
        return []


def _kart_formu(con, ana, sube, donem, g):
    k, an = kys.K(), f"|{g['id'] if g else 'yeni'}|{sube}|{donem}" + kys.G()
    g = g or {}
    c1, c2, c3 = st.columns([3, 2, 1])
    ad = c1.text_input("Güzergâh adı", value=g.get("ad") or "", key="sv_k_ad" + an, placeholder="Güzergâh 1 – Çarşı")
    arac = c2.text_input("Araç adı / no (isteğe bağlı)", value=g.get("arac") or "", key="sv_k_arac" + an, placeholder="Beyaz minibüs, 1 no'lu araç", help="Plaka yazmayın.")
    if sv.plaka_mi(arac):
        c2.warning("Bu yazı plakaya benziyor. Plaka yazmayın; “Beyaz minibüs” gibi bir ad yeterlidir.")
    kap = c3.number_input("Kapasite", min_value=0, max_value=sv.EN_COK_KAPASITE, value=int(g.get("kapasite") or 0), step=1, key="sv_k_kap" + an, help="Öğrenci koltuğu sayısı")
    c1, c2, c3 = st.columns([2, 2, 2])
    yon = c1.selectbox("Yön", list(sv.GUZERGAH_YONLERI), index=list(sv.GUZERGAH_YONLERI).index(g.get("yon") or "ikisi"), format_func=sv.GUZERGAH_YONLERI.get, key="sv_k_yon" + an)
    firma = c2.text_input("Taşıyıcı firma (isteğe bağlı)", value=g.get("firma") or "", key="sv_k_firma" + an)
    fatura = g.get("fatura_firma")
    if _izin("analiz"):
        fl = [None] + sorted(set(_firmalar(con, ana, sube, donem)) | ({fatura} if fatura else set()))
        fatura = c3.selectbox("Faturayı kesen firma", fl, index=fl.index(fatura), format_func=lambda x: "– seçilmedi –" if x is None else x, key="sv_k_fat" + an,
                              help="Seçilirse güzergâhın aylık maliyeti bu firmanın alış faturalarından önerilir. Liste, servis ve ulaşım (740.10) faturası kesen satıcılardır.")
    if st.button("Güzergâhı kaydet" if g else "Güzergâh ekle", type="primary", key="sv_k_kaydet" + an):
        d = {"sube_id": sube, "donem": donem, "ad": ad, "arac": arac, "kapasite": kap, "firma": firma or fatura, "fatura_firma": fatura, "yon": yon}
        if kys.dene(sv.guzergah_kaydet, con, k, d, g.get("id"), basari="Güzergâh kaydedildi.")[0]:
            kys.yenile()


def _guzergahlar(con, ana, sube, donem):
    k, yaz = kys.K(), _izin("egitim_yaz")
    gl = sv.guzergahlar(con, k, sube, donem, kapali=True)
    if gl:
        st.dataframe(pd.DataFrame([[g["ad"], g["arac"], g["kapasite"], sv.GUZERGAH_YONLERI[g["yon"]], g["firma"], ", ".join(d["ad"] for d in sv.duraklar(con, k, g["id"])),
                                    "" if g["aktif"] else "Kapalı"] for g in gl],
                                  columns=["Güzergâh", "Araç", "Kapasite", "Yön", "Taşıyıcı firma", "Duraklar", "Durum"]), hide_index=True, width="stretch")
    else:
        st.info("Bu dönem için güzergâh açılmadı.")
    if not yaz:
        return
    n = con.execute("SELECT COUNT(*) FROM sv_guzergah WHERE sube_id = ? AND donem = ? AND aktif = 1", [sube, donem - 1]).fetchone()[0]
    if n and not gl and st.button(f"{kv.donem_etiketi(donem - 1)} dönemindeki {n} güzergâhı duraklarıyla kopyala", key="sv_kopya" + kys.G(),
                                  help="Öğrenci atamaları ve maliyetler taşınmaz."):
        if kys.dene(sv.donem_kopyala, con, k, sube, donem, basari=f"{n} güzergâh kopyalandı.")[0]:
            kys.yenile()
    with st.expander("Yeni güzergâh", expanded=not gl):
        _kart_formu(con, ana, sube, donem, None)
    if not gl:
        return
    st.divider()
    kart = {g["id"]: g for g in gl}
    gid = st.selectbox("Düzenlenecek güzergâh", list(kart), format_func=lambda i: kart[i]["ad"] + ("" if kart[i]["aktif"] else " (kapalı)"), key=f"sv_duz|{sube}|{donem}")
    _kart_formu(con, ana, sube, donem, kart[gid])
    st.markdown("**Duraklar**")
    st.caption("Durak ya da semt adını yazın; öğrencinin açık adresini yazmayın. Sıra, aracın geçiş sırasıdır.")
    dl = sv.duraklar(con, k, gid)
    dz = st.data_editor(pd.DataFrame({"id": pd.Series([d["id"] for d in dl], dtype="Int64"), "Sıra": pd.Series([d["sira"] for d in dl], dtype="Int64"),
                                      "Durak / semt": pd.Series([d["ad"] for d in dl], dtype=object)}),
                        hide_index=True, num_rows="dynamic", width="stretch", column_order=("Sıra", "Durak / semt"), key=f"sv_durak|{gid}" + kys.G(),
                        column_config={"Sıra": st.column_config.NumberColumn(min_value=1, step=1, format="%d", width="small"), "Durak / semt": st.column_config.TextColumn(default="")})
    c1, c2 = st.columns([1, 1])
    if c1.button("Durakları kaydet", key=f"sv_durak_k|{gid}" + kys.G()):
        if kys.dene(sv.duraklari_yaz, con, k, gid, durak_satirlari(dz), basari="Duraklar kaydedildi.")[0]:
            kys.yenile()
    aktif = kart[gid]["aktif"]
    if c2.button("Güzergâhı kapat" if aktif else "Güzergâhı yeniden aç", key=f"sv_kapat|{gid}" + kys.G(), help="Kapatılan güzergâha öğrenci atanamaz; geçmişi kalır."):
        if kys.dene(sv.guzergah_ac_kapat, con, k, gid, not aktif, basari="Güzergâh kapatıldı." if aktif else "Güzergâh yeniden açıldı.")[0]:
            kys.yenile()


def durak_satirlari(dz):
    satir = []
    for i, r in enumerate(dz.itertuples(index=False)):
        kimlik, sira, ad = r[0], r[1], r[2]
        satir.append(((float("inf") if pd.isna(sira) else int(sira), i), None if pd.isna(kimlik) else int(kimlik), "" if pd.isna(ad) else str(ad)))
    return [(k_, a) for _, k_, a in sorted(satir, key=lambda x: x[0])]


def _yolcu(con, sube, donem):
    k = kys.K()
    gl = {g["id"]: g for g in sv.guzergahlar(con, k, sube, donem)}
    if not gl:
        st.info("Bu dönem için güzergâh açılmadı.")
        return
    bas, bit = (date.fromisoformat(x) for x in sv.donem_araligi(donem))
    c1, c2, c3 = st.columns([3, 2, 2])
    gid = c1.selectbox("Güzergâh", list(gl), format_func=lambda i: gl[i]["ad"], key=f"sv_yl_g|{sube}|{donem}")
    secenek = (["Sabah ve akşam"] if gl[gid]["yon"] == "ikisi" else []) + [a for y, a in sv.YONLER.items() if gl[gid]["yon"] in ("ikisi", y)]
    yon = c2.selectbox("Yön", secenek, key=f"sv_yl_y|{gid}")
    gun = c3.date_input("Liste günü", value=date.fromisoformat(sv.gosterim_gunu(donem)), min_value=bas, max_value=bit, format="DD.MM.YYYY", key=f"sv_yl_t|{donem}")
    if gun is None:
        return
    telefon = _izin("servis_telefon") and st.checkbox("Veli adı ve telefonunu da yaz", value=False, key="sv_yl_tel" + kys.G(),
                                           help="Kapalıyken liste yalnız öğrenci adı, sınıf ve durak içerir. Açılırsa telefonlu liste hazırlandığı erişim kaydına yazılır.")
    if telefon:
        st.warning("Liste veli adı ve telefonu içerecek; yalnız görevli kişiye verin.")
    yonler = [y for y, a in sv.YONLER.items() if yon in (a, "Sabah ve akşam")]
    tamam, bl = kys.dene(sv.yolcu_listesi_bloklari, con, k, gid, gun, yonler, telefon, yazma=False)
    if not tamam:
        return
    if telefon:
        n = sv.rizasiz_veli_sayisi(con, k, gid, gun, yonler)
        if n:
            import kayit_kvkk
            amac_var = any(a["kod"] == kayit_kvkk.SERVIS_TELEFON for a in kayit_kvkk.riza_amaclari(con, yalniz_aktif=True))
            st.info(f"{n} velide açık rıza yok; telefonları listede boş." + ("" if amac_var else " Rıza amacı listenizde yok: Yönetici, Kayıt ayarları › Kişisel "
                    "veriler'den ekler."), icon=":material/phone_disabled:")
            if amac_var:
                st.caption("İmzalı açık rıza beyanına göre öğrenci kartı › Açık rızalar'dan işlenir.")
    kys.erisim_yaz(con, "servis yolcu listesi (telefonlu)" if telefon else "servis yolcu listesi", f"liste servis güzergâh #{gid} {gun.isoformat()}")
    kys.belge_dugmeleri(bl, f"servis_yolcu_listesi_{gid}_{gun.isoformat()}", f"sv_yl_b|{gid}", acik=True)


def _gelir_maliyet(con, ana, sube, donem, okullar):
    k = kys.K()
    kapsam = _kapsam(sube, okullar, "sv_gm_hepsi")
    aylar = sv.donem_aylari(donem)
    son0 = sv.varsayilan_son_ay(con, k, kapsam, donem)
    son = st.selectbox("Eylül'den şu aya kadar", aylar, index=aylar.index(son0), format_func=lambda a: _ay(a) + (" (dönem toplamı)" if a == aylar[-1] else ""),
                       key=f"sv_gm_ay|{donem}|{son0}|{len(kapsam)}")
    g = sv.gelir_maliyet(con, k, kapsam, donem, son)
    if not g["satirlar"]:
        st.info("Bu dönemde güzergâh ya da servis kalemi olan sözleşme yok.")
        return
    tp = g["toplam"]
    m = st.columns(4)
    tl = lambda x: "–" if x is None else kv.tl(x) + " TL"
    m[0].metric("Servis geliri (KDV hariç)", tl(tp["gelir"]))
    m[1].metric("Servis maliyeti (KDV hariç)", tl(tp["maliyet"]))
    m[2].metric("Fark", tl(tp["fark"]))
    m[3].metric("Öğrenci başı aylık maliyet", tl(tp["ogrenci_basi"]))
    kol = lambda x: [x["gelir"], x["maliyet"], x["fark"], x["ogrenci_basi"], f"{x['eksik']} ay maliyeti girilmedi" if x["eksik"] else ""]
    satir = [[x["okul"], x["ad"], x["firma"]] + kol(x) for x in g["satirlar"]] + [[x["okul"], "Okul toplamı", None] + kol(x) for x in g["subeler"]]
    if len(g["subeler"]) > 1:
        satir.append(["Bütün okullar", "Toplam", None] + kol(tp))
    tutar_s = ["Gelir", "Maliyet", "Fark", "Öğrenci başı aylık maliyet"]
    df, cc = kys.tl_sutun(pd.DataFrame(satir, columns=["Okul", "Güzergâh", "Taşıyıcı firma", *tutar_s, "Not"]), tutar_s)
    if len(kapsam) == 1:
        df = df.drop(columns="Okul")
    st.dataframe(df, hide_index=True, width="stretch", column_config=cc)
    st.caption("Gelir, sözleşmelerdeki servis kaleminin KDV hariç tutarıdır ve fatura listesindeki gibi aylara bölünür; sabahı ve akşamı ayrı güzergâhta olan öğrencinin "
               "tutarı iki güzergâha yarı yarıya yazılır. Maliyeti girilmemiş ay varsa fark gösterilmez. Rakamlar yalnız göstergedir; gelir ya da gider kaydı oluşmaz.")
    if _izin("analiz"):
        try:
            for r in sv.gider_karsilastirma(con, ana, k, kapsam, donem, son):
                st.caption(f"**{arayuz.md_kacis(r['birim'])}** – fatura analizindeki servis ve ulaşım gideri (740.10): {kv.tl(r['gider'])} TL · güzergâhlara yazılan maliyet: "
                           f"{kv.tl(r['maliyet'])} TL · fark: {kv.tl(r['fark'])} TL" + (" (740.10 gezi ve personel taşımasını da içerir)" if r["fark"] else ""))
        except kv.Yetkisiz:
            pass
    _excel(con, kapsam, donem, "sv_gm_xlsx", son)
    if _izin("servis_maliyet"):
        _maliyet_girisi(con, ana, sube, donem)


def _maliyet_girisi(con, ana, sube, donem):
    k = kys.K()
    gl = sv.guzergahlar(con, k, sube, donem)
    if not gl:
        return
    st.divider()
    st.markdown("**Güzergâhların aylık maliyeti (KDV hariç)**")
    okul = gl[0]["okul"]
    oneri = {"oneri": {}, "firmalar": [], "not": None}
    if _izin("analiz"):
        try:
            oneri = sv.fatura_onerisi(con, ana, k, sube, donem)
        except kv.Yetkisiz:
            pass
    kayitli = sv.maliyetler(con, k, sube, donem)
    bos = {x: t for x, t in oneri["oneri"].items() if x not in kayitli}
    st.caption(f"{okul} · {kv.donem_etiketi(donem)}. Tutarı yazıp kaydedin; hücre boşaltılırsa o ayın maliyeti silinir, maliyetsiz ay için 0 yazın.")
    doldur = False
    if bos:
        doldur = st.checkbox(f"Boş ayları faturalardan öner ({len(bos)} hücre)", key=f"sv_oneri|{sube}|{donem}" + kys.G(),
                             help="Firmanın o ayki servis ve ulaşım faturaları güzergâhlarına eşit bölünür. Tutarları düzeltebilirsiniz; Kaydet'e basmadan hiçbir şey yazılmaz.")
    elif oneri["not"]:
        st.caption(arayuz.md_kacis(oneri["not"]))
    if oneri["firmalar"]:
        with st.expander("Faturalardan gelen aylık tutarlar"):
            df, cc = kys.tl_sutun(pd.DataFrame([[x["firma"], _ay(x["ay"]), x["tutar"], x["guzergah"]] for x in oneri["firmalar"]],
                                               columns=["Firma", "Ay", "Fatura toplamı (KDV hariç)", "Bölündüğü güzergâh"]), ["Fatura toplamı (KDV hariç)"])
            st.dataframe(df, hide_index=True, width="stretch", column_config=cc)
    aylar = sv.donem_aylari(donem)
    ad = [_ay(a) for a in aylar]
    deger = lambda g, a: kayitli[(g["id"], a)][0] if (g["id"], a) in kayitli else bos.get((g["id"], a)) if doldur else None
    tablo = pd.DataFrame({"Ay": ad, **{g["ad"]: [None if deger(g, a) is None else deger(g, a) / 100 for a in aylar] for g in gl}})
    dz, hata = arayuz.tutar_duzenle(tablo, [g["ad"] for g in gl], hide_index=True, width="stretch", num_rows="fixed", disabled=["Ay"],
                                    key=f"sv_mal|{sube}|{donem}|{doldur}" + kys.G())
    if st.button("Maliyetleri kaydet", type="primary", disabled=bool(hata), key="sv_mal_k" + kys.G()):
        yeni = {}
        for g in gl:
            for a, v in zip(aylar, dz[g["ad"]]):
                yeni[(g["id"], a)] = None if v is None or pd.isna(v) else int(round(float(v) * 100))
        fatura = {x for x, t in yeni.items() if t is not None and oneri["oneri"].get(x) == t}
        if kys.dene(sv.maliyet_yaz, con, k, yeni, fatura, basari="Maliyetler kaydedildi.")[0]:
            kys.yenile()
