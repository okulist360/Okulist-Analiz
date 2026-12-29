"""Bütçe ve analiz › Sözleşme ve kira takvimi – ekran (Okulist Analiz; V.1.2). Hesap ve kayıt sozlesme_takvim.py'dedir.
Ana sayfa uyarısı (`ana_uyari`) ve Bütçe tablosundaki bilgi bölümü (`butce_bolumu`) de buradadır; ikisi de hiçbir şeyi değiştirmez."""
from datetime import date

import pandas as pd
import streamlit as st

import arayuz
import donem as dn
import gruplama as g
import sozlesme_takvim as sz
import veritabani as vt
from analiz import tl, yuzde

_KUSAK = "szt_kusak"
KURUM_GENELI = "Kurum geneli"
KIRA_NOTU = "Faturasız (stopajlı) kirada bedeli **brüt** yazın; bu takvim stopaj hesaplamaz."
KISI_NOTU = "Gerçek kişiyse adı yerine “mal sahibi” gibi niteliğini yazın. Kimlik numarası yazmayın."


def _k(ad):
    """Kutu anahtarı: kayıttan sonra kuşak artar, kutular boş / güncel değerle gelir."""
    return f"szt_{ad}|{st.session_state.get(_KUSAK, 0)}"


def _bitti(ileti):
    st.session_state[_KUSAK] = st.session_state.get(_KUSAK, 0) + 1
    st.session_state["szt_ileti"] = ileti
    st.rerun()


def _dene(is_, ileti):
    """Kaydet düğmesi: sınır dışı tarih ya da eksik bilgi varsa durur, iletiyi gösterir."""
    if arayuz.tarih_engeli():
        st.error(arayuz.tarih_engeli())
        return
    try:
        is_()
    except sz.Hata as e:
        st.error(str(e))
        return
    _bitti(ileti)


def _gun(t):
    return arayuz.tr_tarih(t) if t else "-"


def _tl(kurus):
    return "-" if kurus is None else tl(kurus / 100, 2)


def _tarih(kap, etiket, deger, anahtar, **k):
    return kap.date_input(etiket, value=date.fromisoformat(deger) if deger else None, format="DD.MM.YYYY", key=anahtar,
                          min_value=date(2000, 1, 1), max_value=date(2060, 12, 31), **k)


def _bedel_ve_artis(on, s):
    """Bedel, artış tarihi / kuralı / oranı / notu kutuları (kayıt ve “yenilendi” ortak). Dönen: (alanlar, hata)."""
    c1, c2, c3 = st.columns([1.4, 1, 1.4])
    bedel, hata = arayuz.tutar_kutusu(c1, ("Yeni bedel" if on.startswith("yn") else "Bugünkü bedel") + " (KDV hariç) *", s.get("bedel_tl"), key=_k(on + "bedel"))
    donem = c2.selectbox("Bedel dönemi", list(sz.DONEMLER), index=list(sz.DONEMLER).index(s.get("bedel_donem") or "aylik"),
                         format_func=sz.DONEMLER.get, key=_k(on + "donem"))
    artis = _tarih(c3, "Yenileme / artış tarihi", s.get("artis_tarihi"), _k(on + "artis"),
                   help="Yeni bedelin geçerli olacağı ilk gün. Boşsa bitişin ertesi günü kabul edilir.")
    c1, c2, c3 = st.columns([1.4, 1, 1.4])
    kural = c1.selectbox("Artış kuralı", list(sz.KURALLAR), index=list(sz.KURALLAR).index(s.get("artis_kurali") or "oran"),
                         format_func=sz.KURALLAR.get, key=_k(on + "kural"))
    oran = None
    if kural != "yok":
        oran = c2.number_input("Artış oranı (%)", min_value=0.0, max_value=500.0, value=s.get("artis_orani"), step=0.5, format="%.2f", key=_k(on + "oran"),
                               help="TÜFE kuralında da oranı siz yazarsınız; program veri çekmez. Oran belli olunca “Düzelt”ten girilebilir.")
    not_ = c3.text_input("Artış notu", value=s.get("artis_notu") or "", max_chars=200, key=_k(on + "not"), placeholder="Sözleşmedeki artış maddesi")
    return {"bedel": int(bedel * 100) if bedel is not None else None, "bedel_donem": donem, "artis_tarihi": artis, "artis_kurali": kural,
            "artis_orani": oran, "artis_notu": not_}, hata


def _form(con, on, s):
    """Yeni kayıt ve düzeltme kutuları. Dönen: (alanlar, hata)."""
    c1, c2 = st.columns([2, 1])
    ad = c1.text_input("Sözleşmenin adı *", value=s.get("ad") or "", max_chars=120, key=_k(on + "ad"), placeholder="Örn. Okul binası kirası")
    tur = c2.selectbox("Tür", list(sz.TURLER), index=list(sz.TURLER).index(s.get("tur") or "kira"), format_func=sz.TURLER.get, key=_k(on + "tur"))
    if tur == "kira":
        st.caption(KIRA_NOTU)
    c1, c2 = st.columns([2, 1])
    karsi = c1.text_input("Karşı taraf", value=s.get("karsi_taraf") or "", max_chars=120, key=_k(on + "karsi"), placeholder="Firma adı ya da mal sahibi")
    c1.caption(KISI_NOTU)
    subeler = [None] + sorted(b for b in set(vt.birimler(con)) | ({s["birim"]} if s.get("birim") else set())
                              if b == s.get("birim") or not str(b).startswith("Şubesi belirsiz"))
    birim = c2.selectbox("Şube", subeler, index=subeler.index(s.get("birim")), format_func=lambda b: b or KURUM_GENELI, key=_k(on + "birim"))
    c1, c2, c3 = st.columns(3)
    bas = _tarih(c1, "Başlangıç *", s.get("baslangic"), _k(on + "bas"))
    bit = _tarih(c2, "Bitiş", s.get("bitis"), _k(on + "bit"), help="Süresiz sözleşmede boş bırakın.")
    gruplar = [None] + list(g.GRUPLAR)
    onerilen = s["grup"] if s.get("id") else sz.TUR_GRUBU[tur]
    grup = c3.selectbox("İlgili gider grubu", gruplar, index=gruplar.index(onerilen) if onerilen in gruplar else 0, format_func=lambda x: x or "Seçilmedi",
                        key=_k(on + "grup|" + tur), help="Son 12 ayın faturalardan gerçekleşeni bu gruptan gösterilir.")
    alanlar, hata = _bedel_ve_artis(on, s)
    if (u := sz.tarih_uyarisi(bit, alanlar["artis_tarihi"])):
        st.warning(u)
    return {"ad": ad, "tur": tur, "karsi_taraf": karsi, "birim": birim, "baslangic": bas, "bitis": bit, "grup": grup, **alanlar}, hata


def _tablo(kayitlar, gecmis=False):
    satir = [{"Sözleşme": s["ad"], "Bedel (KDV hariç)": s["bedel"] / 100, "Durum": s["durum_metni"], "Tür": sz.TURLER[s["tur"]], "Karşı taraf": s["karsi_taraf"] or "",
              "Şube": s["birim"] or KURUM_GENELI, "Başlangıç": s["baslangic"], "Bitiş": (s["gecerli_son"] if gecmis else None) or s["bitis"],
              "Artış tarihi": s["artis_tarihi"], "Bedel dönemi": sz.DONEMLER[s["bedel_donem"]],
              "Artış kuralı": sz.KURALLAR[s["artis_kurali"]], "Artış (%)": s["artis_orani"],
              "Beklenen yeni bedel": None if s["yeni_bedel"] is None else s["yeni_bedel"] / 100, "Gider grubu": s["grup"] or "", "Not": s["artis_notu"] or ""}
             for s in kayitlar]
    t = pd.DataFrame(satir)
    for a in ("Artış (%)", "Beklenen yeni bedel"):
        if a in t:
            t[a] = pd.to_numeric(t[a])
    for a in ("Başlangıç", "Bitiş", "Artış tarihi"):
        if a in t:
            t[a] = pd.to_datetime(t[a])
    return t


_GUN = {a: st.column_config.DateColumn(format="DD.MM.YYYY") for a in ("Başlangıç", "Bitiş", "Artış tarihi")} | {
    "Sözleşme": st.column_config.TextColumn(pinned=True)}


def sayfa(con, f, bas_ay, excel_dugmesi):
    st.title("Sözleşme ve kira takvimi")
    st.caption("Kira, bakım, servis, yemek, lisans ve sigorta sözleşmelerinizin bitiş ve artış günlerini hatırlatır.",
               help="Tutarlar KDV hariçtir. Beklenen yeni bedel yalnız bilgidir: bütçe planını ve bütçe tablosunu değiştirmez. Banka kredisi ve finansal "
                    "kiralama burada izlenmez.")
    if (ileti := st.session_state.pop("szt_ileti", None)):
        st.success(ileti)
    birimler, bugun = f[0], date.today()
    acik, gecmis = sz.liste(con, birimler, bugun), sz.liste(con, birimler, bugun, gecmis=True)
    sekme = arayuz.Sekmeler(["Takvim", "Yeni sözleşme", "Geçmiş"], anahtar="szt_sekme")
    sekme.gec(0)
    if not acik:
        st.info("Kayıtlı sözleşme yok. **Yeni sözleşme** sekmesinden ekleyin.")
    else:
        dikkat = [s for s in acik if s["durum_kodu"] in (sz.DOLDU, sz.GECTI)]
        yakin = [s for s in acik if s["durum_kodu"] == sz.YAKLASIYOR]
        st.markdown(f"**{len(acik)}** açık sözleşme · **{len(dikkat)}** tarihi geçen · **{len(yakin)}** yaklaşan")
        st.dataframe(_tablo(acik)[["Sözleşme", "Bedel (KDV hariç)", "Durum", "Şube", "Bitiş", "Artış tarihi", "Beklenen yeni bedel", "Bedel dönemi"]], hide_index=True, width="stretch",
                     column_config={**_GUN, "Bedel (KDV hariç)": arayuz.PARA, "Beklenen yeni bedel": arayuz.PARA,
                                    "Artış (%)": st.column_config.NumberColumn(format="%.2f")})
        no = st.selectbox("Ayrıntı ve işlem", [s["id"] for s in acik], index=None, key=_k("secim"), placeholder="Sözleşme seçin",
                          format_func=lambda n: next(f"{s['ad']} – {s['durum_metni']}" for s in acik if s["id"] == n))
        if no is not None:
            _ayrinti(con, next(s for s in acik if s["id"] == no), bas_ay, bugun)
    if acik or gecmis:
        excel_dugmesi({ad: _tablo(k, ad == "Geçmiş") for ad, k in (("Takvim", acik), ("Geçmiş", gecmis)) if k}, "sozlesme_takvimi", "szt_excel")
    with st.expander("Hatırlatma süresi"):
        gun = st.number_input("Kaç gün kala hatırlatılsın?", min_value=1, max_value=365, value=sz.uyari_gun(con), step=1, key=_k("gun"))
        if st.button("Kaydet", key="szt_gun_kaydet"):
            sz.uyari_gun_yaz(con, gun)
            _bitti(f"Bitişe ya da artışa {gun} gün kala hatırlatılacak.")

    sekme.gec(1)
    veri, hata = _form(con, "yeni_", {})
    if st.button("Sözleşmeyi kaydet", type="primary", key="szt_yeni_kaydet", disabled=bool(hata)):
        _dene(lambda: sz.kaydet(con, veri), "Sözleşme kaydedildi.")

    sekme.gec(2)
    if not gecmis:
        st.caption("Yenilenen ve kapatılan sözleşmeler burada kalır.")
    else:
        st.dataframe(_tablo(gecmis, True).drop(columns=["Artış kuralı", "Beklenen yeni bedel"]), hide_index=True, width="stretch",
                     column_config={**_GUN, "Bedel (KDV hariç)": arayuz.PARA, "Artış (%)": st.column_config.NumberColumn(format="%.2f")})
        kapali = [s for s in gecmis if s["durum"] == sz.KAPANDI and s["kapanis_nedeni"] != sz.GERI_ALINDI]
        if kapali:
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            no = c1.selectbox("Kapatılmış sözleşme", [s["id"] for s in kapali], index=None, key=_k("ac"), placeholder="Yeniden açmak için seçin",
                              format_func=lambda n: next(f"{s['ad']} ({_gun(s['baslangic'])})" for s in kapali if s["id"] == n))
            if c2.button("Yeniden aç", key="szt_ac_dugme", disabled=no is None, width="stretch"):
                _dene(lambda: sz.yeniden_ac(con, no), "Sözleşme yeniden açıldı.")
    sekme.bitir()


def _ayrinti(con, s, bas_ay, bugun):
    with st.container(border=True):
        birimi = sz.DONEMLER[s["bedel_donem"]].lower()
        st.markdown(f"**{arayuz.md_kacis(s['ad'])}** · {sz.TURLER[s['tur']]} · {s['birim'] or KURUM_GENELI} · {s['durum_metni']}")
        st.caption(" · ".join([f"Karşı taraf: {arayuz.md_kacis(s['karsi_taraf'])}"] * bool(s["karsi_taraf"])
                              + [f"{_gun(s['baslangic'])} – {_gun(s['bitis']) if s['bitis'] else 'süresiz'}", sz.KURALLAR[s["artis_kurali"]]]))
        if s["artis_notu"]:
            st.caption("Artış notu: " + arayuz.md_kacis(s["artis_notu"]))
        if s["yeni_bedel"] is None:
            st.caption("Beklenen yeni bedel için artış oranını girin (“Düzelt”)." if s["artis_kurali"] != "yok" else "Artış kuralı yok: beklenen yeni bedel hesaplanmaz.")
        else:
            st.markdown(f"Beklenen yeni bedel: **{_tl(s['yeni_bedel'])} TL** {birimi} (bugün {_tl(s['bedel'])} TL, artış {yuzde(s['artis_orani'], 2)}, "
                        f"{_gun(sz.artis_gunu(s).isoformat()) if sz.artis_gunu(s) else 'tarih girilmedi'})")
            bu = int(dn.anahtar(bugun.isoformat(), bas_ay))
            for d in (bu, bu + 1):
                e = sz.donem_etkisi(s, d, bas_ay)
                if e and e["ay_yeni"]:
                    st.markdown(f"- {dn.etiket(d, bas_ay)} döneminde {e['ay_yeni']} ay yeni bedel: ek gider **{_tl(e['etki'])} TL**, dönem toplamı "
                                f"{_tl(e['toplam'])} TL")
            st.caption("Bilgidir; bütçe planınızı değiştirmez.", help="Artış ayı tam ay sayılır, yıllık bedel aylara eşit yayılır, sözleşmenin yenilenip süreceği "
                       "varsayılır ve yalnız ilk artış hesaba katılır.")
        if s["grup"]:
            t, ilk, son = sz.gerceklesen(con, s["grup"], s["birim"], bugun)
            st.caption(f"“{s['grup']}” grubunda faturalardan gerçekleşen, {_ay(ilk)} – {_ay(son)}: **{tl(t)} TL** ({s['birim'] or 'bütün şubeler'}).",
                       help="Son 12 tam ayın KDV hariç gideridir; gruptaki bütün firmaları içerir, yalnız bu sözleşmenin tutarı değildir.")
        is_ = st.segmented_control("İşlem", ["Yenilendi", "Düzelt", "Kapat"] + ["Yenilemeyi geri al"] * bool(s["onceki_id"]), key=_k(f"islem{s['id']}"), label_visibility="collapsed")
        if is_ == "Yenilendi":
            st.caption("Yeni dönemi ve yeni bedeli girin; önceki dönem **Geçmiş** sekmesinde kalır.")
            bas = sz.artis_gunu(s)
            bas = bas.isoformat() if bas else None
            c1, c2 = st.columns(2)
            yb = _tarih(c1, "Yeni dönemin başlangıcı *", bas, _k("yn_bas"))
            ye = _tarih(c2, "Bitiş", s["bitis"] if s["bitis"] and bas and s["bitis"] > bas else None, _k("yn_bit"))
            alanlar, hata = _bedel_ve_artis("yn_", {"bedel_tl": s["yeni_bedel"] / 100 if s["yeni_bedel"] else None, "bedel_donem": s["bedel_donem"],
                                                    "artis_kurali": s["artis_kurali"], "artis_notu": s["artis_notu"]})
            if (u := sz.tarih_uyarisi(ye, alanlar["artis_tarihi"])):
                st.warning(u)
            if st.button("Yeni dönemi kaydet", type="primary", key="szt_yenile", disabled=bool(hata)):
                _dene(lambda: sz.yenile(con, s["id"], {"baslangic": yb, "bitis": ye, **alanlar}), "Yeni dönem kaydedildi; önceki dönem geçmişte.")
        elif is_ == "Düzelt":
            veri, hata = _form(con, f"dz{s['id']}_", {**s, "bedel_tl": s["bedel"] / 100})
            if st.button("Değişikliği kaydet", type="primary", key="szt_duzelt", disabled=bool(hata)):
                _dene(lambda: sz.kaydet(con, veri, s["id"]), "Değişiklik kaydedildi.")
        elif is_ == "Yenilemeyi geri al":
            st.caption("Yanlışlıkla “Yenilendi” dendiyse: önceki dönem yeniden açılır, bu dönem **Geçmiş** sekmesinde “Yanlış yenileme” olarak kalır.")
            if st.button("Yenilemeyi geri al", key="szt_yenileme_geri"):
                _dene(lambda: sz.yenilemeyi_geri_al(con, s["id"]), "Yenileme geri alındı; önceki dönem yeniden açık.")
        elif is_ == "Kapat":
            neden = st.radio("Neden", sz.KAPANIS, key=_k("neden"))
            st.caption("Kayıt silinmez; **Geçmiş** sekmesinde kalır ve oradan yeniden açılabilir.")
            if st.button("Sözleşmeyi kapat", key="szt_kapat"):
                _dene(lambda: sz.kapat(con, s["id"], neden), "Sözleşme kapatıldı.")


def _ay(a):
    return f"{dn.AY_ADLARI[int(a[5:7]) - 1]} {a[:4]}"


def ana_uyari(con, birimler, sayfa_):
    """Ana sayfa: süresi dolan, artışı geçen ve yaklaşan sözleşmeler (yoksa hiçbir şey çizilmez)."""
    u = sz.uyarilar(con, birimler)
    if not u:
        return
    c1, c2 = st.columns([4, 1], vertical_alignment="center")
    metin = "; ".join(f"{arayuz.md_kacis(s['ad'])} – {s['durum_metni'][0].lower() + s['durum_metni'][1:]}" for s in u[:3]) + (f" ve {len(u) - 3} sözleşme daha" if len(u) > 3 else "")
    (c1.warning if u[0]["durum_kodu"] != sz.YAKLASIYOR else c1.info)(f"**Sözleşme takvimi:** {metin}.", icon=":material/event_upcoming:")
    if sayfa_ is not None and c2.button("Takvimi aç", key="ana_sozlesme", width="stretch"):
        st.switch_page(sayfa_)


def butce_bolumu(con, birim, donem, bas_ay):
    """Bütçe tablosu › Beklenen gider altında bilgi: sözleşme artışlarının bu ve sonraki döneme etkisi. Tabloyu değiştirmez."""
    satir = [{"Dönem": dn.etiket(d, bas_ay), "Sözleşme": s["ad"], "Gider grubu": s["grup"] or "", "Bugünkü bedel": s["bedel"] / 100, "Beklenen yeni bedel": s["yeni_bedel"] / 100,
              "Bedel dönemi": sz.DONEMLER[s["bedel_donem"]], "Yeni bedelli ay": e["ay_yeni"], "Ek gider (TL)": e["etki"] / 100}
             for d in (int(donem), int(donem) + 1) for s, e in sz.butce_onerisi(con, birim, d, bas_ay)]
    if not satir:
        return
    with st.expander(f"Sözleşme artışlarının etkisi (öneri – {len({x['Sözleşme'] for x in satir})} sözleşme)"):
        st.caption("Sözleşme ve kira takviminden gelir. Yalnız bilgidir: yukarıdaki beklenen gideri ve planı değiştirmez.")
        st.dataframe(pd.DataFrame(satir), hide_index=True, width="stretch",
                     column_config={"Bugünkü bedel": arayuz.PARA, "Beklenen yeni bedel": arayuz.PARA, "Ek gider (TL)": arayuz.PARA})
