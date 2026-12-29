# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import pandas as pd
import streamlit as st

import alacak_takip as at
import kayit_aktarim as ka
import kayit_belge as kb
import kayit_sayfalar as kys
import kayit_vt as kv
from arayuz_ortak import donem_kutusu, ozet, sabitle, sutun_kipi


def _yazabilir():
    return kv.izin(kys.K(), "alacak_takip") and kv.izin(kys.K(), "tahsilat_yaz")


def _alanlar(anahtar, g=None):
    c = st.columns(3)
    sonuclar = list(at.SONUCLAR) + ([at.HATALI] if g else [])
    tarih = c[0].date_input("Görüşme tarihi", value=date.fromisoformat(g["tarih"]) if g else date.today(), format="DD.MM.YYYY", key=f"{anahtar}|tarih" + kys.G())
    yol = c[1].selectbox("Görüşme yolu", list(at.YOLLAR), index=list(at.YOLLAR).index(g["yol"]) if g else 0, format_func=at.YOLLAR.get,
                         key=f"{anahtar}|yol" + kys.G())
    sonuc = c[2].selectbox("Sonuç", sonuclar, index=sonuclar.index(g["sonuc"]) if g else 0,
                           format_func=lambda s: "Hatalı kayıt (sayılmasın)" if s == at.HATALI else at.SONUCLAR[s], key=f"{anahtar}|sonuc" + kys.G())
    soz_tarihi = soz_tutari = None
    if sonuc == "soz":
        c = st.columns(3)
        soz_tarihi = c[0].date_input("Söz verilen tarih", value=date.fromisoformat(g["soz_tarihi"]) if g and g["soz_tarihi"] else None, format="DD.MM.YYYY",
                                     key=f"{anahtar}|soz" + kys.G())
        with c[1]:
            soz_tutari = kys.tutar_gir("Söz verilen tutar (TL, isteğe bağlı)", f"{anahtar}|tutar", g["soz_tutari"] if g else None,
                                       help="Boş bırakılırsa görüşme günündeki geciken tutar esas alınır.")
    notlar = st.text_input("Kısa not (isteğe bağlı)", value=(g["notlar"] or "") if g else "", max_chars=at.NOT_SINIRI, key=f"{anahtar}|not" + kys.G(),
                           help=at.NOT_IPUCU)
    st.caption(at.NOT_IPUCU)
    return None if soz_tutari is None and sonuc == "soz" else {"tarih": tarih, "yol": yol, "sonuc": sonuc, "soz_tarihi": soz_tarihi,
                                                               "soz_tutari": soz_tutari or None, "notlar": notlar}


def gecmis_tablosu(liste):
    return pd.DataFrame([{"Tarih": kb.tr_tarih(g["tarih"]), "Yol": at.YOLLAR[g["yol"]], "Sonuç": at.SONUC_ADLARI[g["sonuc"]], "Söz": at.soz_metni(g),
                          "Öğrenci": g["ogrenci"], "Not": g["notlar"] or "", "Görüşen": g["kullanici"],
                          "Kayıt": kb.tr_tarih(g["zaman"][:10]) + " " + g["zaman"][11:16]
                          + (" · düzeltildi" if g["duzeltildi"] else " · düzeltme" if g["duzeltilen_id"] else "")} for g in liste])


def gecmis(con, sirket, liste, anahtar):
    st.dataframe(gecmis_tablosu(liste), hide_index=True, width="stretch")
    gecerli = [g for g in liste if g["gecerli"]]
    if not gecerli or not _yazabilir():
        return
    with st.expander("Görüşme kaydını düzelt"):
        st.caption("Eski kayıt silinmez; düzeltme, kimin ne zaman yazdığıyla yeni satır olur.")
        gid = st.selectbox("Görüşme", [g["id"] for g in gecerli], format_func=lambda i: next(at.kisa_ozet(g) for g in gecerli if g["id"] == i),
                           key=f"{anahtar}|dz" + kys.G())
        veri = _alanlar(f"{anahtar}|dz|{gid}", next(g for g in gecerli if g["id"] == gid))
        if st.button("Düzeltmeyi kaydet", key=f"{anahtar}|dz_kaydet", disabled=veri is None):
            if kys.dene(at.gorusme_duzelt, con, kys.K(), gid, veri, basari="Görüşme kaydı düzeltildi.")[0]:
                kys.yenile()


def satir_bolumu(con, sirket, satir):
    if not at.gorebilir(kys.K()):
        return
    kisit = kys.SUBELER(con)
    veli = int(satir["veli_id"])
    sube = con.execute("SELECT sube_id FROM sozlesmeler WHERE id = ?", [int(satir["sozlesme_id"])]).fetchone()[0]
    liste = [g for g in at.gorusmeler(con, kys.K(), sirket, kisit, veli_id=veli, hepsi=True) if sube in g["sube_idler"]]
    sozlesmeler, geciken = at.geciken_sozlesmeler(con, kys.K(), sirket, veli, sube)
    with st.container(border=True):
        son = next((g for g in liste if g["gecerli"]), None)
        st.markdown("**Son görüşme:** " + (at.kisa_ozet(son) if son else "kayıt yok")
                    + (f" · geciken {kv.tl(geciken)} TL" if geciken else " · geciken taksidi yok"))
        if sozlesmeler and _yazabilir():
            with st.expander("➕ Görüşme ekle", expanded=not liste):
                veri = _alanlar(f"at_yeni|{veli}|{sube}")
                if st.button("Görüşmeyi kaydet", type="primary", key="at_kaydet", disabled=veri is None):
                    if kys.dene(at.gorusme_ekle, con, kys.K(), sirket, veli, sube, veri, basari="Görüşme kaydedildi.", kayit_gunu=veri["tarih"])[0]:
                        kys.yenile()
        if liste:
            with st.expander(f"Görüşme geçmişi ({len(liste)})"):
                gecmis(con, sirket, liste, f"at_g|{veli}|{sube}")


def _yuzde(v):
    return "–" if v is None else f"%{v:g}".replace(".", ",")


def defter_bolumu(con, sirket):
    if not at.gorebilir(kys.K()):
        return
    kisit = kys.SUBELER(con)
    tutar = kv.izin(kys.K(), "tutar_gor")
    with st.expander("📒 Alacak takip defteri: görüşmeler ve ödeme sözleri", key="at_defter", on_change="rerun") as kutu:
        if not kutu.open:
            return
        subeler = [r for r in con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? ORDER BY ad", [sirket]) if kisit is None or r["id"] in kisit]
        donemler = [r[0] for r in con.execute("SELECT DISTINCT s.donem FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? "
                                              "ORDER BY s.donem DESC", [sirket])]
        c = st.columns(3)
        sube = c[0].selectbox("Şube", [None] + [r["id"] for r in subeler], key="at_sube",
                              format_func=lambda i: "Hepsi" if i is None else next(r["ad"] for r in subeler if r["id"] == i))
        donem = donem_kutusu("at_donem", donemler, c[1], etiket="Sözleşme dönemi", tasi=True, bos="Hepsi")
        kume = [sube] if sube else kisit
        o = at.ozet(con, kys.K(), sirket, kume, donem)
        t = o["toplam"]
        ozet([("Geciken tutar", kv.tl(t["geciken"], False) + " TL" if tutar else None), ("Geciken veli", t["geciken_veli"]), ("Görüşülen veli", t["gorusulen_veli"]),
              ("Verilen söz", f"{t['soz']}" + (f" ({kv.tl(t['soz_toplami'], False)} TL)" if tutar else ""))])
        ozet([("Tutulan söz", f"{t['tutuldu']} ({_yuzde(t['tutulan_oran'])})"),
              ("Tutulmayan", f"{t['tutulmadi'] + t['kismen']} ({_yuzde(t['tutulmayan_oran'])})" + (f", {t['kismen']} tanesi kısmen ödendi" if t["kismen"] else "")),
              ("Günü gelmeyen", t["bekleyen"])])
        st.caption("Oranlar, günü geçmiş ya da ödenmiş sözler üzerindendir.",
                   help="Söz gününe kadar (o gün dahil) sözü karşılayan tahsilat varsa söz tutulmuştur; bir kısmı ödendiyse kısmen tutulmuş, hiç ödeme yoksa "
                        "tutulmamış sayılır. Oranda kısmen tutulan söz tutulmayanların içindedir. Tutar yazılmayan sözde görüşme günündeki geciken tutar "
                        "esas alınır. Günü gelmeden yerine yeni söz alınan eski söz sayılmaz. Ulaşılamayan veli, görüşülen veli sayısına girmez.")
        tablo = pd.DataFrame([{"Şube": ad, **({"Geciken tutar": x["geciken"] / 100} if tutar else {}), "Geciken veli": x["geciken_veli"],
                               "Görüşülen veli": x["gorusulen_veli"], "Verilen söz": x["soz"],
                               **({"Söz toplamı": x["soz_toplami"] / 100} if tutar else {}), "Tutulan": x["tutuldu"], "Kısmen": x["kismen"],
                               "Tutulmayan": x["tutulmadi"], "Bekleyen": x["bekleyen"], "Tutulan %": x["tutulan_oran"]}
                              for ad, x in o["subeler"] + ([("Toplam", t)] if o["subeler"] else [])])
        if len(o["subeler"]) > 1:
            st.dataframe(tablo, hide_index=True, width="stretch", column_config={**{s: kys.para() for s in ("Geciken tutar", "Söz toplamı")},
                                                                                 "Tutulan %": st.column_config.NumberColumn(format="%.1f")})
        liste = at.gorusmeler(con, kys.K(), sirket, kume, donem)
        if not liste:
            st.info("Görüşme kaydı yok. Yukarıdaki listeden geciken bir taksit seçip “Görüşme ekle” ile başlayın.")
            return
        df = pd.DataFrame([{"Tarih": kb.tr_tarih(g["tarih"]), "Veli": g["veli"], "Öğrenci": g["ogrenci"], "Şube": g["sube"], "Yol": at.YOLLAR[g["yol"]],
                            "Sonuç": at.SONUC_ADLARI[g["sonuc"]], "Söz tarihi": kb.tr_tarih(g["soz_tarihi"]) if g["soz_tarihi"] else "",
                            "Söz tutarı": g["esas_tutar"] / 100 if g["esas_tutar"] else None,
                            "Ödenen": g["odenen"] / 100 if g["soz_durum"] else None,
                            "Söz durumu": (at.SOZ_DURUMLARI[g["soz_durum"]] + (", sonra kapandı" if g["kapandi"] else "")) if g["soz_durum"] else "",
                            "Görüşen": g["kullanici"]} for g in liste])
        kys.erisim_yaz(con, "ödeme görüşmeleri listesi", "liste ödeme görüşmeleri")
        sira = sutun_kipi("at_sutun_kipi", list(df.columns), ["Veli", "Söz tutarı", "Tarih", "Söz durumu"], ["Sonuç", "Söz tarihi"])
        st.dataframe(df, hide_index=True, width="stretch", height=300, column_order=sira, column_config=sabitle({s: kys.para() for s in ("Söz tutarı", "Ödenen")}, "Veli"))
        if tutar:
            st.download_button("⬇️ Excel olarak indir", ka.tutarli_xlsx_gec(kys.K(), {"Özet": tablo, "Görüşmeler": df}), file_name="alacak_takip.xlsx",
                               mime=kys.XLSX, key="at_excel", on_click=kys._indirildi, args=("alacak takip defteri",))


def kart_bolumu(con, ogrenci_id):
    if not at.gorebilir(kys.K()):
        return
    kisit = kys.SUBELER(con)
    for s in con.execute("SELECT DISTINCT g.sirket_id FROM at_gorusmeler g JOIN at_gorusme_sozlesme b ON b.gorusme_id = g.id JOIN sozlesmeler s "
                         "ON s.id = b.sozlesme_id WHERE s.ogrenci_id = ?", [int(ogrenci_id)]).fetchall():
        liste = at.gorusmeler(con, kys.K(), s[0], kisit, ogrenci_id=ogrenci_id, hepsi=True)
        if liste:
            with st.expander(f"Ödeme görüşmeleri ({len(liste)})"):
                gecmis(con, s[0], liste, f"at_k|{ogrenci_id}|{s[0]}")
