# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import pandas as pd
import streamlit as st

import egitim as eg
import kayit_aktarim as ka
import kayit_sayfalar as kys
import kayit_vt as kv
import yoklama as yk

XLSX = kys.XLSX
SECENEK = list(yk.DURUMLAR)


def _izin(i):
    return kv.izin(kys.K(), i)


def _sube_sec(con):
    kisit = kys.SUBELER(con)
    s = [r for r in con.execute("SELECT id, COALESCE(okul_adi, ad) AS okul FROM subeler WHERE aktif = 1 ORDER BY ad").fetchall()
         if kisit is None or r["id"] in kisit]
    if not s:
        st.info("Henüz şube (okul) tanımlanmadı. Şubeyi Yönetici tanımlar (Kayıt ayarları › Kurum); yöneticinize başvurun.")
        return None
    if len(s) == 1:
        st.caption(f"Okul: **{s[0]['okul']}**")
        return s[0]["id"]
    return st.selectbox("Okul / şube", [x["id"] for x in s], format_func=lambda i: next(x["okul"] for x in s if x["id"] == i), key="yk_sube")


def sayfa_yoklama(ana, surum, durum, f):
    st.title("Öğrenci Yoklaması")
    st.info(yk.EOKUL_NOTU, icon=":material/info:")
    con = kv.baglan()
    try:
        kys.ileti()
        sube = _sube_sec(con)
        if not sube:
            return
        donem = kv.donem_bugun()
        n = sum(1 for a in yk.atama_listesi(con, kys.K(), sube, donem) if a["sinif_id"] is None)
        if n:
            st.warning(f"**{n} öğrenci şubeye atanmadı.** Atanmayan öğrenci yoklamada görünmez; **Sınıf listesi** sekmesinden atayın. Her yeni "
                       "dönemde atama yeniden yapılır (önceki dönemin kaydı değişmez).", icon=":material/person_alert:")
        t = kys.sekmeler(["Yoklama al", "Devamsızlık özeti", "Sınıf listesi"], "sk_yoklama")
        with t[0]:
            _yoklama_al(con, sube, donem)
        with t[1]:
            _ozet(con, sube, donem)
        with t[2]:
            _sinif_listesi(con, sube, donem)
    finally:
        con.close()


def _sinif_sec(con, sube, anahtar):
    sl = yk.siniflar(con, kys.K(), sube)
    if not sl:
        st.info("Bu okulda eğitim sınıfı (5-A gibi) tanımlı değil. Sınıflar Eğitim › Ders programı › Tanımlar'dan eklenir"
                + ("." if _izin("egitim_yaz") else "; Müdür yardımcısına ya da Yöneticiye başvurun."))
        return None, []
    sid = st.selectbox("Sınıf", [c["id"] for c in sl], format_func=lambda i: next(c["ad"] for c in sl if c["id"] == i), key=anahtar)
    return sid, sl


def _yoklama_al(con, sube, donem):
    k = kys.K()
    c1, c2, c3 = st.columns([2, 2, 2])
    with c1:
        sid, _ = _sinif_sec(con, sube, "yk_sinif")
    if not sid:
        return
    with c2:
        gun = st.date_input("Tarih", value=date.today(), max_value=date.today(), format="DD.MM.YYYY", key="yk_tarih")
    zb = eg.zil_bul(con, sube)
    with c3:
        saat = st.selectbox("Ders saati", list(range(eg.saat_sayisi(con, sube))), key="yk_saat",
                            format_func=lambda s: f"{s + 1}. saat" + (f" ({zb(sid, s)[0]})" if zb(sid, s)[0] else ""))
    ogr = yk.sinif_ogrencileri(con, k, sid, kv.donem_bugun(gun))
    if not ogr:
        st.info("Bu sınıfa bu dönem öğrenci atanmamış. **Sınıf listesi** sekmesinden atayın (onaylı sözleşmeli öğrenciler listelenir). Öğrenci orada da "
                "yoksa sözleşmesi onaylı değildir; Kayıt görevlisine başvurun.")
        return
    kys.erisim_yaz(con, "yoklama listesi", f"sınıf #{sid} {gun.isoformat()}")
    eski = yk.yoklama(con, k, sid, gun, saat)
    st.caption("Kayıtlı yoklama gösteriliyor; değiştirip yeniden kaydedebilirsiniz." if eski else
               "Bu saat için bu sınıfta yoklama alınmadı. Herkes **Var** olarak başlar; gelmeyeni işaretleyin.")
    yaz = _izin("egitim_yaz")
    neden = yk.gun_uyarilari(con, sube, gun)
    on = f"yk_{kys.G()}_{sid}_{gun.isoformat()}_{saat}_"
    if yaz and (on + "acilis" not in st.session_state or f"{on}{ogr[0][0]}" not in st.session_state):
        st.session_state[on + "acilis"] = dict(eski)
        st.session_state[on + "baska"] = yk.baska_sinifta(con, k, sid, gun, saat)
    acilis = st.session_state.get(on + "acilis", eski)
    baska = st.session_state.get(on + "baska") if yaz else yk.baska_sinifta(con, k, sid, gun, saat)
    baska = {o: v for o, v in (baska or {}).items() if o not in acilis}
    if baska:
        adlar = dict(ogr)
        st.info("Bu saatte başka sınıfta yoklaması alınmış: " + ", ".join(f"{adlar[o]} ({s}: {yk.DURUMLAR[d]})" for o, (d, s) in baska.items() if o in adlar)
                + ". O durumla açılır; değiştirmezseniz aynı kalır.")
    if yaz and acilis != eski:
        st.warning("Bu yoklama siz açtıktan sonra değişti – yenileyin. Bu ekran önceki hâli gösteriyor.")
        if st.button("Yoklamayı yenile", key=on + "yenile"):
            kys.yenile()
    secim = {}
    for oid, ad in ogr:
        a, b = st.columns([3, 4], vertical_alignment="center")
        a.write(ad)
        with b:
            secim[oid] = st.segmented_control(ad, SECENEK, default=acilis.get(oid, baska.get(oid, ("var", ""))[0]), format_func=yk.DURUMLAR.get, disabled=not yaz,
                                              label_visibility="collapsed", key=f"{on}{oid}") or "var"
    sayi = {d: list(secim.values()).count(d) for d in SECENEK}
    st.caption(" · ".join(f"{yk.DURUMLAR[d]}: {n}" for d, n in sayi.items()))
    if not yaz:
        return
    onay = True
    if neden:
        st.warning(f"Seçtiğiniz gün {gun.strftime('%d.%m.%Y')}: {', '.join(neden)}.", icon=":material/event_busy:")
        onay = st.checkbox(f"Evet, {gun.strftime('%d.%m.%Y')} günü için kaydedeceğim", key=on + "gun_onay")
    ad = next(c["ad"] for c in yk.siniflar(con, k, sube) if c["id"] == sid)
    metin = f"Yoklama kaydedildi: {ad} · {gun.strftime('%d.%m.%Y')} {saat + 1}. saat ({len(secim)} öğrenci)."
    if st.button("Yoklamayı kaydet", type="primary", key=f"yk_kaydet_{kys.G()}", disabled=not onay):
        if kys.dene(yk.yoklama_kaydet, con, k, sid, gun, saat, secim, acilis, baska, basari=metin)[0]:
            st.session_state["yk_son"] = metin
            kys.yenile()
        kys.catisma_dugmesi(on + "catisma")
    son = st.session_state.pop("yk_son", None)
    if son:
        st.success(son)
        st.toast(son)


def _ozet(con, sube, donem):
    k = kys.K()
    sl = yk.siniflar(con, k, sube)
    if not sl:
        st.info("Bu okulda eğitim sınıfı tanımlı değil.")
        return
    ad = {c["id"]: c["ad"] for c in sl}
    c1, c2 = st.columns([3, 3])
    with c1:
        secili = st.multiselect("Sınıflar", list(ad), default=list(ad), format_func=ad.get, key="yk_oz_sinif")
    with c2:
        kip = st.segmented_control("Dönem", ["Dönem toplamı", "Tarih aralığı"], default="Dönem toplamı", key="yk_oz_kip") or "Dönem toplamı"
    bas, bit = yk.donem_araligi(donem)
    if kip == "Tarih aralığı":
        a = st.date_input("Aralık", value=(date.fromisoformat(bas), date.today()), format="DD.MM.YYYY", key="yk_oz_aralik")
        if isinstance(a, (tuple, list)) and len(a) == 2:
            bas, bit = a[0].isoformat(), a[1].isoformat()
    else:
        st.caption(f"{kv.donem_etiketi(donem)} öğretim yılı (01.09.{donem} – 31.08.{donem + 1})")
    df = yk.ozet(con, k, secili, bas, bit)
    if df.empty:
        st.info("Bu aralıkta yoklama kaydı yok.")
        return
    kys.erisim_yaz(con, "devamsızlık özeti", f"liste yoklama {bas}–{bit}")
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("Yok (gün): en az bir ders saatinde yok yazılan gün sayısı. Resmî devamsızlık e-Okul'dadır.")
    st.download_button("⬇️ Devamsızlık özeti (Excel)", ka.xlsx_gec({"Devamsızlık özeti": df}), file_name="devamsizlik_ozeti.xlsx",
                       mime=XLSX, key="yk_oz_xlsx")


def _sinif_listesi(con, sube, donem):
    k = kys.K()
    st.caption(f"{kv.donem_etiketi(donem)} dönemi: onaylı sözleşmesi olan öğrenciler ve yoklama sınıfları. Sınıf bir kez atanır; "
               "sözleşmedeki sınıf düzeyine uyan tek sınıf varsa program kendisi önerir.")
    liste = yk.atama_listesi(con, k, sube, donem)
    sl = yk.siniflar(con, k, sube)
    ad = {c["id"]: c["ad"] for c in sl}
    if not liste:
        st.info("Bu okulda bu dönem onaylı sözleşmeli öğrenci yok. Liste onaylı sözleşmelerden gelir; sınıf ataması için önce Kayıt görevlisine başvurun.")
    else:
        kys.erisim_yaz(con, "yoklama sınıf listesi", f"liste yoklama şube #{sube} {donem}")
        atanmamis = [a for a in liste if a["sinif_id"] is None]
        oneri = [a for a in atanmamis if a["oneri_id"]]
        liste = sorted(liste, key=lambda a: a["sinif_id"] is not None)
        tablo = pd.DataFrame([[a["ogrenci"], a["sozlesme_sinif"], a["sinif"] or "– atanmadı –"] for a in liste],
                             columns=["Öğrenci", "Sözleşmedeki sınıf", "Yoklama sınıfı"])
        if _izin("egitim_yaz") and sl:
            sec = st.dataframe(tablo, hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row", key=f"yk_liste|{sube}|{donem}" + kys.G())
            secili = [liste[i]["ogrenci_id"] for i in sec.selection.rows if i < len(liste)]
            t1, t2 = st.columns([2, 1], vertical_alignment="bottom")
            hedef = kys.bos_secim("Seçilen öğrencileri şu sınıfa ata", list(ad), ad.get, f"yk_toplu_sinif|{sube}", t1,
                                  help="Tablodan öğrencileri işaretleyin (başlıktaki kutu hepsini seçer), sınıfı seçip atayın.")
            if t2.button(f"Seçilenleri ata ({len(secili)} öğrenci)", key="yk_toplu" + kys.G(), disabled=not secili or hedef is None, width="stretch"):
                if kys.dene(yk.toplu_ata, con, k, secili, donem, hedef, basari=f"{len(secili)} öğrenci {ad.get(hedef)} sınıfına atandı.")[0]:
                    kys.yenile()
        else:
            st.dataframe(tablo, hide_index=True, width="stretch")
        if _izin("egitim_yaz"):
            if oneri and st.button(f"Uygun sınıfa kendiliğinden ata ({len(oneri)} öğrenci)", type="primary", key=f"yk_oto_{kys.G()}"):
                if kys.dene(yk.otomatik_ata, con, k, sube, donem, basari=f"{len(oneri)} öğrenci sınıfına atandı.")[0]:
                    kys.yenile()
            if sl:
                with st.expander("Bir öğrencinin sınıfını değiştir"):
                    oid = st.selectbox("Öğrenci", [a["ogrenci_id"] for a in liste], key="yk_ata_ogr",
                                       format_func=lambda i: next(f"{a['ogrenci']} ({a['sozlesme_sinif']})" for a in liste if a["ogrenci_id"] == i))
                    yeni = st.selectbox("Yoklama sınıfı", [None] + list(ad), format_func=lambda i: "– atama yok –" if i is None else ad[i],
                                        key="yk_ata_sinif")
                    if st.button("Kaydet", key=f"yk_ata_{kys.G()}"):
                        if kys.dene(yk.ata, con, k, oid, donem, yeni, basari="Sınıf ataması kaydedildi.")[0]:
                            kys.yenile()
    if not sl:
        return
    st.divider()
    sid = st.selectbox("Sınıf listesi (Excel)", list(ad), format_func=ad.get, key="yk_liste_sinif")
    df = yk.sinif_listesi(con, k, sid, donem)
    if df.empty:
        st.caption("Bu sınıfa öğrenci atanmamış.")
        return
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("⬇️ Sınıf listesi (Excel)", ka.xlsx_gec({f"{ad[sid]} sınıf listesi"[:31]: df}), file_name=f"sinif_listesi_{ad[sid]}.xlsx",
                       mime=XLSX, key="yk_liste_xlsx")
