# Tüm hakları Dijital Eğitim'e aittir.
import contextlib
import json
import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import ana_duzen
import arayuz
import kayit_aktarim as ka
import kayit_belge as kb
import kayit_muhasebe as km
import kayit_kvkk as kvk
import kayit_rapor as kr
import kayit_sozlesme as ks
import kayit_vt as kv
import kayit_yedek as ky
import tema
import veritabani as vt
from arayuz_ortak import (SEKME_ANAHTARI, SIFRE_FARKLI, SUTUN_KIPLERI, ay_kutusu, bekleyen_gecis_uygula, donem_kutusu, gidilebilir, git,
                          modul_ayar_baglantilari, modul_durum_iletisi, ozet, sabitle, sifre_farki, sutun_kipi, telefon_mu)

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def K():
    return st.session_state.get("kullanici")


def _son_ekle(con, tur, kimlik):
    import son_acilanlar as sa
    try:
        sa.ekle(con, K(), tur, int(kimlik))
    except (TypeError, ValueError):
        pass


def son_acilanlar_bolumu():
    import son_acilanlar as sa
    if not K():
        return
    con = kv.baglan()
    try:
        g = sa.gorunenler(con, K(), SUBELER(con), gidilebilir)
    finally:
        con.close()
    if not g:
        return
    with st.expander("🕘 Son açılanlar"):
        for j, x in enumerate(g):
            if st.button(f"{sa.SIMGE[x['tur']]} {x['etiket']}", key=f"son_ac|{j}|{x['tur']}|{x['id']}", width="stretch", type="tertiary"):
                if x["tur"] == "ogrenci":
                    git("kayit", "Öğrenci kartı", kart_ogrenci=x["id"])
                elif x["tur"] == "sozlesme":
                    git("kayit", "Sözleşmeler", acilacak_sozlesme=x["id"])
                else:
                    git("cari", "Cari ekstresi", cr_sirket=x["sirket_id"], ce_cari=x["id"])


def SUBELER(con):
    return kv.sube_kisiti(con, K())


def telefon_anahtari(anahtar):
    telefon_mu()
    deger = st.toggle("📱 Telefon görünümü", value=st.session_state["telefon"], key=anahtar,
                      help="Açıkken tablolar yerine büyük düğmeler ve kartlar gösterilir. Telefondan bağlanınca kendiliğinden açılır.")
    st.session_state["telefon"] = deger
    return deger


def para():
    return st.column_config.NumberColumn(format="%.2f")


def sira_adi(sira):
    return kb.sira_adi(sira)


NAKIL_NOTU = ("Nakil olan öğrencinin nakilden önceki tahsilatları ve geçmiş aylarının tutarı önceki şubesinde kalır; nakilden sonrası ve "
              "kalan alacak yeni şubesinde görünür. Bütün şubelerin toplamı değişmez.")

NAKIL_ONAY_NOTU = ("Şube değişikliği (nakil) onaylandığı gün geçerli olur – nakil tarihi: {tarih}. Bu tarihten önceki tahsilatlar ve "
                   "geçmiş ayların tutarı önceki şubede kalır; sonraki aylar ve kalan alacak yeni şubede görünür.")


def nakil_sutunu(df, sutun="Şube"):
    nk = df.attrs.get("nakil_giden") or {}
    if not nk:
        return df
    return df.assign(**{"Nakil giden": df[sutun].map(nk).fillna(0).astype("int64")})


def nakil_notlu(sayfalar):
    return {**sayfalar, "Açıklama": pd.DataFrame({"Açıklama": [NAKIL_NOTU]})}


def tl_sutun(df, sutunlar):
    df = df.copy()
    for s in sutunlar:
        if s in df:
            df[s] = df[s].astype("float64") / 100
    return df, {s: para() for s in sutunlar if s in df}


_PYTHON_HATASI = ("invalid literal", "could not convert", "out of range", "time data", "unconverted data", "must be in", "is out of",
                  "not enough values", "too many values", "Invalid isoformat", "cannot convert", "invalid date", "does not match format")


def _hata_metni(e):
    metin = str(e)
    if any(p in metin for p in _PYTHON_HATASI) and metin.isascii():
        return "Girilen değerlerden biri geçersiz (tarih ya da sayı biçimi yanlış olabilir). Alanları denetleyip yeniden deneyin."
    return metin


def gunlu(metin, gun):
    return f"{metin} Kayıt günü: {kb.tr_tarih(gun if isinstance(gun, str) else gun.isoformat())}."


@arayuz.kesilmez
def dene(fonk, *a, basari=None, baglanti=None, yazma=True, kayit_gunu=None, **k):
    if yazma and arayuz.tarih_engeli():
        st.error(arayuz.tarih_engeli()); return False, None
    con_ = baglanti or next((x for x in a if isinstance(x, sqlite3.Connection)), None)
    if yazma and con_ is not None and not con_.in_transaction:
        try:
            con_.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            st.error("Veri tabanı şu an başka bir kullanıcının işlemiyle meşgul. Birkaç saniye sonra yeniden deneyin."); return False, None

    def geri_al():
        if con_ is not None and con_.in_transaction:
            con_.rollback()
    try:
        sonuc = fonk(*a, **k)
    except kv.Catisma as e:
        geri_al(); st.session_state["_catisma"] = True; st.warning(str(e)); return False, None
    except kv.Yetkisiz as e:
        geri_al(); st.error(str(e)); return False, None
    except (ks.Hata, ValueError, OverflowError) as e:
        geri_al(); st.error(_hata_metni(e) if not isinstance(e, OverflowError) else "Tutar çok büyük ya da geçersiz."); return False, None
    except sqlite3.IntegrityError as e:
        geri_al()
        if "DONEM_KAPALI" in str(e):
            st.error("Bu işlem kapatılmış bir aya düşüyor. Tarihi açık bir aya alın ya da yöneticiden ayın kilidini açmasını isteyin."
                     if kv.ay_kapanisi_acik() else
                     "Bu işlem kapatılmış bir aya düşüyor. Tarihi açık bir aya alın. (Ay, muhasebe bölümü açıkken kapatılmıştı; kilidi "
                     "yalnız Okulist Tam'da açılır.)")
        else:
            st.error("Bu kayıt zaten var; aynı adla ya da numarayla ikinci kez eklenemez.")
        return False, None
    except sqlite3.OperationalError as e:
        geri_al()
        if "locked" in str(e) or "busy" in str(e):
            st.error("Veri tabanı şu an başka bir kullanıcının işlemiyle meşgul. Birkaç saniye sonra yeniden deneyin."); return False, None
        if vt.sqlite_hata_iletisi(e):
            st.error(vt.sqlite_hata_iletisi(e)); return False, None
        raise
    except BaseException:
        geri_al()
        raise
    if con_ is not None and con_.in_transaction:
        try:
            con_.commit()
        except sqlite3.OperationalError as e:
            geri_al()
            metin = ("Veri tabanı şu an başka bir kullanıcının işlemiyle meşgul. Birkaç saniye sonra yeniden deneyin."
                     if "locked" in str(e) or "busy" in str(e) else vt.sqlite_hata_iletisi(e))
            if not metin:
                raise
            st.error(metin); return False, None
    if basari:
        st.session_state["kayit_ileti"] = gunlu(basari, kayit_gunu) if kayit_gunu else basari
    return True, sonuc


def ileti():
    kutu = st.container()
    m = st.session_state.pop("kayit_ileti", None)
    if m:
        (kutu.warning(m[1:]) if m.startswith("!") else kutu.success(m))
    korumali, durum = kv.disk_durumu()
    if korumali is False:
        kutu.error(f"🔒 **Veri girişi kapalı: disk şifreli değil** ({durum}). Kayıtlar görüntülenir, ayarlar yapılır; öğrenci, veli, "
                   "tahsilat ve muhasebe girişi disk şifrelenince kendiliğinden açılır.")
        with kutu.expander("Neden kapalı, nasıl açılır?"):
            st.markdown(kv.DISK_UYARISI.format(durum=durum))
    elif korumali is None:
        kutu.warning(f"Diskin şifreli olup olmadığı öğrenilemedi ({durum}). Veli ve öğrenci bilgisi girmeden önce sunucu bilgisayarın "
                     "diskinde BitLocker'ın açık olduğundan emin olun.")


def G():
    return f"~{st.session_state.get('kayit_kusak', 0)}"


def _kusak_ilerlet():
    st.session_state["kayit_kusak"] = st.session_state.get("kayit_kusak", 0) + 1


def acilis_surumu(anahtar, kutu, surum):
    if kutu not in st.session_state or anahtar not in st.session_state:
        st.session_state[anahtar] = surum
    return st.session_state[anahtar]


def catisma_dugmesi(anahtar):
    if st.session_state.pop("_catisma", None):
        st.button("🔄 Kaydı yenile (yazdıklarınız silinir)", key=anahtar, on_click=_kusak_ilerlet)


def yenile():
    st.session_state["kayit_kusak"] = st.session_state.get("kayit_kusak", 0) + 1
    st.rerun()


def indirim_etiketi(i):
    ad = i.get("ad") or ks.INDIRIM_TURLERI.get(i.get("tur"), "İndirim").split(" ve ")[0]
    oran = f"%{float(i.get('oran') or 0):g}".replace(".", ",")
    return ad if oran in ad.replace(" ", "").replace(".", ",") else f"{ad} {oran}"


def sekmeler(adlar, anahtar, varsayilan=None):
    zorla = st.session_state.pop(f"{anahtar}|zorla", None)
    if anahtar == "sk_kayit":
        zorla = st.session_state.pop("kayit_sekme", None) or zorla
    if zorla:
        st.session_state[f"{anahtar}|n"] = st.session_state.get(f"{anahtar}|n", 0) + 1
    sec = zorla if zorla in adlar else varsayilan if varsayilan in adlar else None
    return st.tabs(adlar, key=f"{anahtar}~{st.session_state.get(f'{anahtar}|n', 0)}", default=sec)


KAYIT_DIGER = ("Görüşmeler", "İndirim raporu", "İçe aktarma")


def tutar_gir(etiket, anahtar, deger=None, eksi=False, **k):
    a_ = anahtar + G()
    ham = st.text_input(etiket, value="" if (not deger or a_ in st.session_state) else kv.tl(deger), key=a_, placeholder="0,00",
                        on_change=arayuz.ifade_sonucunu_yaz, args=(a_,), **k)
    try:
        return arayuz.tutar_kurus(ham, eksi=eksi) or 0
    except arayuz.TutarHatasi as e:
        st.caption(f":red[{e}]")
        return None


def sirket_sec(con, anahtar, sube_idler=None):
    sube_idler = SUBELER(con) if sube_idler is None else sube_idler
    s = con.execute("SELECT id, ad FROM sirketler WHERE aktif = 1 ORDER BY ad").fetchall()
    if sube_idler is not None:
        olan = {r["sirket_id"] for r in con.execute("SELECT id, sirket_id FROM subeler") if r["id"] in sube_idler}
        s = [x for x in s if x["id"] in olan]
    if not s:
        bos_durum("Henüz şirket tanımlanmadı. Bu sayfa, okulun şirketi ve şubesi eklenince kullanılır.", "Şirket ve şube ekle", "kayit_ayar", "Kurum",
                  izin="yonetim", anahtar=f"bos_sirket|{anahtar}",
                  yoksa="Henüz şirket tanımlanmadı. Yöneticinizden şirket ve şubeyi tanımlamasını isteyin.")
        return None
    if len(s) == 1:
        return s[0]["id"]
    return st.selectbox("Şirket", [x["id"] for x in s], format_func=lambda i: next(x["ad"] for x in s if x["id"] == i), key=anahtar)


def hesap_sec(con, sirket_id, etiket, anahtar, turler=("kasa", "banka", "pos"), varsayilan=None):
    h = [x for x in con.execute("SELECT id, ad, tur FROM hesaplar WHERE sirket_id = ? AND aktif = 1 ORDER BY tur, ad", [sirket_id]) if x["tur"] in turler]
    if not h:
        st.caption(":red[" + ayara_yonlendir("Bu türde hesap yok; Kayıt ayarları › Kurum sekmesinden ekleyin.") + "]")
        if gidilebilir("kayit_ayar") and kv.izin(K(), "yonetim") and st.button("Hesap ekle", key=f"bos_hesap|{anahtar}"):
            git("kayit_ayar", "Kurum")
        return None
    idler = [x["id"] for x in h]
    return st.selectbox(etiket, idler, index=idler.index(varsayilan) if varsayilan in idler else 0,
                        format_func=lambda i: next(x["ad"] for x in h if x["id"] == i), key=anahtar)


def bos_secim(etiket, idler, ad, anahtar, kutu=None, **k):
    return (kutu or st).selectbox(etiket, [None] + list(idler), format_func=lambda i: "– seçin –" if i is None else ad(i), key=anahtar, **k)


def belge_dugmeleri(bloklar, ad, anahtar, onizle=True, acik=False):
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ Word olarak indir", kb.docx_gec(bloklar), file_name=f"{ad}.docx", mime=DOCX, key=f"{anahtar}_w")
    sayfa = kb.html_yap(bloklar, ad)
    c2.download_button("🖨️ Yazdırılacak sayfayı indir", sayfa.encode("utf-8"), file_name=f"{ad}.html", mime="text/html", key=f"{anahtar}_h",
                       help="İndirilen sayfa tarayıcıda açılır; üstündeki düğmeyle yazdırılır ya da PDF olarak kaydedilir.")
    if onizle:
        with st.expander("Ön izleme (sayfanın üstündeki düğmeyle yazdırılır)", expanded=acik):
            st.iframe(sayfa, height=700)


def yetki_yoksa_dur(is_adi):
    if not kv.izin(K(), is_adi):
        kim = {"yonetim": "Yönetici", "onay": "Muhasebe ya da Yönetici", "muhasebe_yaz": "Muhasebe ya da Yönetici", "gider_yaz": "Muhasebe ya da Yönetici",
               "kayit_yaz": "Ön kayıt, Kayıt, Muhasebe ya da Yönetici", "tahsilat_yaz": "Kayıt, Muhasebe ya da Yönetici"}.get(is_adi)
        rol = kv.ROLLER.get((K() or {}).get('rol'), '')
        if kim:
            st.info(f"Bu bölüm {kim} içindir (sizin rolünüz: {rol}). Bir değişiklik gerekiyorsa {kim.lower()} rolündeki kişiye başvurun.")
        else:
            st.info(f"Bu bölüm için yetkiniz yok (sizin rolünüz: {rol}). Bir değişiklik gerekiyorsa yöneticinize başvurun.")
        return True
    return False


def diger_suzgecler(*anahtarlar, etiket="Diğer süzgeçler"):
    etkin = any(st.session_state.get(a) not in (None, "", False, [], (), "Hepsi", "Tümü") for a in anahtarlar)
    return st.expander(etiket + (" (etkin)" if etkin else ""), expanded=etkin)


def uyari_kutusu(uyarilar, kutu=None):
    uyarilar = [u for u in uyarilar if u]
    if not uyarilar:
        return
    with (kutu or st).expander(f"⚠️ {len(uyarilar)} uyarı – okumak için tıklayın"):
        for u in uyarilar:
            st.warning(u)


def bos_durum(metin, dugme=None, sayfa=None, sekme=None, izin=None, anahtar=None, yoksa=None):
    gider = bool(dugme and sayfa and gidilebilir(sayfa) and (izin is None or kv.izin(K(), izin)))
    st.info(metin if gider or yoksa is None else yoksa)
    if gider and st.button(dugme, key=anahtar or f"bos|{sayfa}|{sekme or ''}|{dugme}"):
        git(sayfa, sekme)


def alt_sinir(con, sirket):
    try:
        return km.en_eski_tarih(con, sirket) if sirket else None
    except Exception:
        return None


def ayara_yonlendir(metin, sekme="Kurum"):
    if kv.izin(K(), "yonetim"):
        return metin
    return metin.split(" (Kayıt ayarları")[0].split(" Kayıt ayarları")[0].rstrip(" .") + f". Yöneticinizden tanımlamasını isteyin (Kayıt ayarları › {sekme})."


def _yonetici_uyarilari(con):
    from datetime import datetime as _dt, timedelta as _td
    acil, diger = [], []
    ks_ = (kv.ayar(con, "kurtarma_son") or "").split("|")
    if len(ks_) == 2 and ks_[0] > (_dt.now() - _td(days=14)).isoformat(timespec="seconds") and \
            kv.ayar(con, f"kurtarma_goruldu|{K()['ad']}") != ks_[0]:
        def _kurtarma():
            c1, c2 = st.columns([5, 1])
            c1.warning(f"⚠️ **{ks_[1]}** kullanıcısının şifresi {kb.tr_tarih(ks_[0])} {ks_[0][11:16]}'de sunucu bilgisayara konan kurtarma "
                       "dosyasıyla sıfırlandı. Bunu siz yapmadıysanız sunucu bilgisayara kimin eriştiğini araştırın.")
            if c2.button("Gördüm", key="kurtarma_gordum"):
                kv.ayar_yaz(con, f"kurtarma_goruldu|{K()['ad']}", ks_[0]); con.commit(); yenile()
        acil.append(_kurtarma)
    yd = ky.yedek_durumu(con)
    if yd["uyari"]:
        def _yedek():
            c1, c2 = st.columns([5, 1.2], vertical_alignment="center")
            c1.warning("💾 " + (yd["hata"] or (f"Son yedek {yd['gun']} gün önce alındı." if yd["son"] else "Henüz yedek alınmadı."))
                       + " Ayrıntı: Kayıt ayarları › İşlem günlüğü ve yedek.")
            if c2.button("Şimdi yedek al", key="oz_yedek", width="stretch"):
                r_ = ky.yedek_al(con, K()["ad"], zorla=True)
                st.session_state["kayit_ileti"] = ("Yedek alındı." if r_.get("durum") in ("alindi", "vardi")
                                                   else "!Yedek alınamadı: " + str(r_.get("ileti") or r_.get("durum")))
                yenile()
        (acil if yd.get("hata") else diger).append(_yedek)
    if ky.ayni_surucu(con):
        diger.append(lambda: st.warning("💽 Yedek klasörü verilerle aynı diskte: disk ya da bilgisayar arızasında veri ve yedek birlikte kaybolur. "
                                        "Kayıt ayarları › İşlem günlüğü ve yedek bölümünden yedek klasörünü BitLocker'lı harici bir diske ya da USB "
                                        "belleğe alın; bir kopyayı binadan uzakta saklayın."))
    gecen, yaklasan = _iade_listesi(con)
    if gecen:
        acil.append(lambda: st.error("⏰ Süresi geçmiş veli iadesi: " + "; ".join(gecen[:5]) + (" …" if len(gecen) > 5 else "")
                                     + ". İade: Tahsilat › İade."))
    if yaklasan:
        diger.append(lambda: st.warning("⏳ Bekleyen veli iadesi: " + "; ".join(yaklasan[:5]) + (" …" if len(yaklasan) > 5 else "")))
    kvkk_ = _kvkk_basvuru_suresi(con)
    if kvkk_:
        (acil if kvkk_[0] else diger).append(kvkk_[1])
    tb = kv.ayar(con, "tatbikat_son") or ""
    if not tb or tb < (_dt.now() - _td(days=365)).date().isoformat():
        def _tatbikat():
            c1, c2 = st.columns([5, 1])
            c1.info("🧯 Yılda bir yedekten dönme tatbikatı önerilir: son yedeği başka bir bilgisayarda açıp kayıtların tam geldiğini denetleyin "
                    "(yönerge: OKUBENİ › “Yedekten dönme tatbikatı”)." + (f" Son tatbikat: {kb.tr_tarih(tb)}." if tb else " Henüz yapılmadı."))
            if c2.button("Yaptım", key="tatbikat_yapildi"):
                kv.ayar_yaz(con, "tatbikat_son", _dt.now().date().isoformat(), K()["ad"]); yenile()
        diger.append(_tatbikat)
    if "gl_hizli" not in st.session_state:
        st.session_state["gl_hizli"] = kv.gunluk_dogrula(con, ky.capalar(con)[-3:])
    if not st.session_state["gl_hizli"]["tamam"]:
        acil.insert(0, lambda: st.error(f"🔒 İşlem günlüğü bozulmuş ({st.session_state['gl_hizli']['bozuk_id']} numaralı satırdan itibaren): veri tabanı "
                                        "dosyasında program dışından değişiklik yapılmış olabilir. Kayıt ayarları › İşlem günlüğü ve yedek › Günlüğü doğrula."))
    for f_ in acil:
        f_()
    if diger:
        with st.expander(f"🔔 {len(diger)} uyarı ve hatırlatma", expanded=False):
            for f_ in diger:
                f_()
    elif yd["son"] and not yd["uyari"]:
        st.caption(f"💾 Son başarılı yedek: {'bugün' if not yd['gun'] else str(yd['gun']) + ' gün önce'}.")


def _iade_listesi(con):
    gun = int(kv.ayar_sayi(con, "iade_gun", 30))
    gecen, yaklasan = [], []
    for r in con.execute("SELECT s.id, s.no, s.ayrilis_tarihi, o.ad, s.veli_id, su.sirket_id FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id "
                         "JOIN subeler su ON su.id = s.sube_id WHERE s.durum = 'ayrildi' AND s.ayrilis_tarihi IS NOT NULL").fetchall():
        c = con.execute("SELECT id FROM cariler WHERE sirket_id = ? AND veli_id = ?", [r["sirket_id"], r["veli_id"]]).fetchone()
        if not c:
            continue
        bakiye = km.cari_bakiyesi(con, c[0])
        if bakiye >= 0:
            continue
        son = date.fromisoformat(r["ayrilis_tarihi"]) + pd.Timedelta(days=gun)
        (gecen if son < date.today() else yaklasan).append(f"{r['ad']} ({r['no']}): {kv.tl(-bakiye)} TL, son gün {kb.tr_tarih(son.isoformat())}")
    return gecen, yaklasan


def _kvkk_basvuru_suresi(con):
    import kayit_kvkk as kvk
    acik = kvk.acik_basvurular(con)
    if not acik:
        return None
    gecen = [b for b in acik if b["kalan"] < 0]
    yakin = [b for b in acik if 0 <= b["kalan"] <= 7]
    metin = "; ".join(f"başvuru #{b['id']} ({kb.tr_tarih(b['tarih'])}, " + (f"{-b['kalan']} gün geçti" if b["kalan"] < 0 else f"{b['kalan']} gün kaldı") + ")"
                      for b in (gecen + yakin)[:5])
    if gecen:
        return True, lambda: st.error(f"⚖️ KVKK başvurusu 30 günde yanıtlanmadı: {metin}. Kayıt ayarları › Kişisel veriler › Başvurular.")
    if yakin:
        return False, lambda: st.warning(f"⚖️ KVKK başvurusunun yanıt süresi doluyor: {metin}. Kayıt ayarları › Kişisel veriler › Başvurular.")
    return False, lambda: st.info(f"⚖️ Yanıt bekleyen {len(acik)} KVKK başvurusu var (30 gün içinde yanıtlanır). Kayıt ayarları › Kişisel veriler › Başvurular.")


def plan_tahsilat_grafigi(aylik, yukseklik=260):
    import altair as alt
    AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
    uzun = pd.concat([pd.DataFrame({"ay": aylik["ay"], "tur": "Vadesi gelen", "tl": aylik["plan"] / 100}),
                      pd.DataFrame({"ay": aylik["ay"], "tur": "Tahsil edilen", "tl": aylik["tahsilat"] / 100})])
    uzun["etiket"] = uzun["ay"].map(lambda a: f"{AY[int(a[5:7]) - 1]} {a[2:4]}")
    sira = [f"{AY[int(a[5:7]) - 1]} {a[2:4]}" for a in sorted(aylik["ay"])]
    return (alt.Chart(uzun).mark_bar().encode(
        x=alt.X("etiket:N", sort=sira, title=None, axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("tur:N", sort=["Vadesi gelen", "Tahsil edilen"]),
        y=alt.Y("tl:Q", title="TL", axis=alt.Axis(labelExpr="replace(format(datum.value, ',.0f'), /,/g, '.')")),
        color=alt.Color("tur:N", title=None, sort=["Vadesi gelen", "Tahsil edilen"],
                        scale=alt.Scale(range=["#9db4cc", __import__("tema").seri("#1f4e79")]), legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("etiket:N", title="Ay"), alt.Tooltip("tur:N", title="Tür"), alt.Tooltip("tl:Q", title="TL", format=",.2f")])
        .properties(height=yukseklik))


def _urun_ikazi(con, sirket):
    import stok_sayfa
    stok_sayfa.ana_sayfa_ikazi(con)


def _yemekhane_ikazi(con, sirket):
    import yemekhane_sayfa
    yemekhane_sayfa.ana_sayfa_ikazi(con)


KIRA_BELGESI_NOTU = " Aynı ay için “Kira (stopajlı)” gider belgesi girildiyse kira bir kez sayılır: belge esastır, beyannameden yalnız belgeyi aşan kısım eklenir."

ANA_UYARILAR = [
    ("kurulum", "yonetim", lambda con, sirket: _kurulum_adimlari(con)),
    ("bas", "yonetim", lambda con, sirket: _cesit_ilk_acilis(con)),
    ("bas", "yonetim", lambda con, sirket: _yonetici_uyarilari(con)),
    ("genel", None, lambda con, sirket: _onay_ve_red(con)),
    ("genel", None, _urun_ikazi),
    ("genel", None, _yemekhane_ikazi),
    ("genel", "analiz", lambda con, sirket: _sozlesme_takvimi()),
    ("sirket", None, lambda con, sirket: _cari_taksit_kutusu(con, sirket)),
]


def _cesit_ilk_acilis(con):
    bos = ks.cesidi_secilmemis(con)
    if not bos or kv.ayar(con, "cesit_soruldu"):
        return
    with st.container(border=True, key="cesit_ilk"):
        st.markdown(f"**{len(bos)} indirimin burslu öğrencide nasıl sayılacağı seçilmedi**")
        _cesit_toplu(con, bos, "ilk")
        if st.button("Sonra", key="cesit_sonra", help="Aynı ekran Kayıt ayarları › İndirimler'dedir; seçilene kadar “Bugün yapılacaklar”da görünür."):
            kv.ayar_yaz(con, "cesit_soruldu", "1", K()["ad"]); con.commit(); yenile()


def _sozlesme_takvimi():
    import sozlesme_takvim_sayfa
    import veritabani
    ana = veritabani.baglan()
    try:
        sozlesme_takvim_sayfa.ana_uyari(ana, st.session_state.get("_ana_birimler") or (), (st.session_state.get("kayit_sayfalar") or {}).get("sozlesmetakvimi"))
    finally:
        ana.close()


def _ana_uyarilari_ciz(con, yer, duzen, sirket=None):
    with duzen.yer("kurulum" if yer == "kurulum" else "uyari"):
        for yer_, izin_, islev in ANA_UYARILAR:
            if yer_ == yer and (izin_ is None or kv.izin(K(), izin_)):
                islev(con, sirket)


def ana_ozet_bolumu():
    con = kv.baglan()
    try:
        ileti()
        sayfalar = st.session_state.get("kayit_sayfalar") or {}
        oy = tema.okul_yili_mi()
        dugme = lambda etiket, sayfa, anahtar, **k: (st.button(etiket, key=anahtar, width="stretch", **k)
                                                     and sayfa in sayfalar and st.switch_page(sayfalar[sayfa]))
        if not kv.izin(K(), "gor"):
            st.markdown(f"Hoş geldiniz, **{(K() or {}).get('tam_ad') or ''}**. Rolünüz: {kv.ROLLER.get((K() or {}).get('rol'), '')}.")
            isler = [("egprog", "📅 Ders programı"), ("eggun", "🔁 Günlük takip ve ikame"), ("yoklama", "✅ Öğrenci yoklaması"), ("servis", "🚌 Servis listesi"),
                     ("egpt", "🧾 Puantaj ve ders saatleri"), ("urunsatis", "🛍️ Ürün satışı ve teslim"), ("stok", "📦 Stok"),
                     ("ymbugun", "🍲 Bugün (günlük çıkış)"), ("ymmenu", "📋 Menü ve reçeteler"), ("ymporsiyon", "🍱 Hazır yemek (günlük irsaliye)"), ("ymkabul", "🚚 Mal kabul"), ("ymdepo", "🥫 Yemekhane deposu"), ("ymayar", "🧾 Malzeme kartları")]
            _bugun_egitim(con)
            gorunen = [(s, a) for s, a in isler if s in sayfalar]
            for kolon, (s, a) in zip(st.columns(4) * 3 if oy else st.columns(max(1, len(gorunen))), gorunen):
                with kolon:
                    dugme(a, s, f"oz_rol|{s}", type="primary")
            if kv.izin(K(), "yemekhane_gor"):
                _yemekhane_ikazi(con, None)
            return
        duzen = ana_duzen.Duzen(oy)
        _ana_uyarilari_ciz(con, "kurulum", duzen)
        _ana_uyarilari_ciz(con, "bas", duzen)
        with duzen.yer("kisayol") if telefon_mu() else contextlib.nullcontext():
            if telefon_mu():
                isler = [("tahsilat", "💳 Tahsilat gir", None), ("kayit", "👤 Öğrenci kartı", "Öğrenci kartı"), ("kayit", "🗒️ Görüşme notu", "Görüşmeler"),
                         ("urunsatis", "🛍️ Ürün satışı", None), ("eggun", "🔁 Günlük takip ve ikame", None)]
                for n, (s_, ad_, sekme_) in enumerate([x for x in isler if x[0] in sayfalar]):
                    if st.button(ad_, key=f"oz_tel|{n}", width="stretch", type="primary" if n == 0 else "secondary"):
                        git(s_, sekme_) if sekme_ else st.switch_page(sayfalar[s_])
                if "arama" in sayfalar:
                    q_ = st.text_input("Öğrenci ya da veli ara", key="oz_tel_ara" + G(), placeholder="🔍 Öğrenci, veli ya da sözleşme no", label_visibility="collapsed")
                    if q_.strip():
                        st.session_state["arama_sorgu"] = q_.strip()
                        st.switch_page(sayfalar["arama"])
                st.divider()
        _ana_uyarilari_ciz(con, "genel", duzen)
        with duzen.yer("secim"):
            sirket = sirket_sec(con, "oz_sirket")
        if not sirket:
            if kv.izin(K(), "yonetim"):
                dugme("Kayıt ayarlarına git", "kayit_ayar", "oz_ayar", type="primary")
            return
        donemler = [r[0] for r in con.execute("SELECT DISTINCT donem FROM sozlesmeler ORDER BY donem DESC")] or [kv.donem_bugun()]
        with duzen.yer("secim"):
            donem = donem_kutusu("oz_donem", donemler, varsayilan=kv.donem_bugun(), tasi=True, label_visibility="visible" if oy else "collapsed")
        _ana_uyarilari_ciz(con, "sirket", duzen, sirket)
        kisit = SUBELER(con)
        o = km.ana_ozet(con, sirket, int(donem), sube_idler=kisit)
        tutar_gorur = kv.izin(K(), "tutar_gor")
        if not oy:
            st.markdown("**Bugün yapılacaklar**")
        isler = []
        _tahsilat_gorur = gidilebilir("tahsilat")
        if o["bugun_vade"] and _tahsilat_gorur:
            isler.append((f"Vadesi bugün olan **{o['bugun_vade']}** taksit" + (f" ({kv.tl(o['bugun_vade_tutar'], False)} TL)" if tutar_gorur else ""),
                          "tahsilat", "Geciken ve yaklaşan taksitler", {}))
        if o["geciken_veli"] and _tahsilat_gorur:
            isler.append((f"Taksiti geciken **{o['geciken_veli']}** veli", "tahsilat", "Geciken ve yaklaşan taksitler", {}))
        if _tahsilat_gorur and kv.izin(K(), "alacak_takip"):
            import alacak_takip
            isler += [(m_, "tahsilat", "Geciken ve yaklaşan taksitler", {}) for m_ in alacak_takip.is_maddeleri(con, K(), sirket, kisit, tutar_goster=tutar_gorur)]
        if kv.izin(K(), "yonetim") and gidilebilir("kayit_ayar"):
            _bos = ks.cesidi_secilmemis(con)
            if _bos:
                isler.append((f"Burslu öğrencide nasıl sayılacağı seçilmemiş **{len(_bos)}** indirim", "kayit_ayar", "İndirimler", {}))
        if o["taslak"]:
            isler.append((f"Onaylanmamış **{o['taslak']}** taslak sözleşme", "kayit", "Sözleşmeler", {"sl_durum": "taslak"}))
        _cek_yeri = (("cek", "Vade takvimi") if gidilebilir("cek") else ("tahsilat", "Senetler") if tutar_gorur or kv.izin(K(), "kayit_muhasebe_yaz")
                     else None)
        if _cek_yeri is None and o["yakin_senet"] and _tahsilat_gorur:
            isler.append((f"Vadesi 7 gün içinde (ya da geçmiş) **{o['yakin_senet']}** senetli taksit", "tahsilat", "Geciken ve yaklaşan taksitler", {}))
        if _cek_yeri and o["yakin_cek"] and gidilebilir(_cek_yeri[0]):
            isler.append((f"Vadesi 7 gün içinde (ya da geçmiş) **{o['yakin_cek']}** çek / senet"
                          + (f" (tahsil edilecek {kv.tl(o['vade7_tahsil'], False)} TL, ödenecek {kv.tl(o['vade7_odeme'], False)} TL)"
                             if tutar_gorur else ""), *_cek_yeri, {}))
        if not kv.izin(K(), "on_muhasebe_gor") and kv.izin(K(), "onay"):
            import kayit_isler
            _vi = kayit_isler.veli_iade_isi(con, sirket, sube_idler=kisit)
            if _vi:
                isler.insert(0 if _vi["gecikti"] else len(isler), (_vi["metin"], _vi["sayfa"], _vi["sekme"], _vi["durum"]))
        if oy:
            with duzen.yer("isler"):
                ana_duzen.isleri_ciz(isler, (K() or {}).get("rol"), "oz_is", gidilebilir, git)
        elif not isler:
            st.markdown("Bugün için bekleyen iş görünmüyor.")
        for i, (metin, sayfa, sekme, durum_) in enumerate([] if oy else isler):
            k1, k2 = st.columns([5, 1.2], vertical_alignment="center")
            k1.markdown("• " + metin)
            if gidilebilir(sayfa) and k2.button("Aç", key=f"oz_is|{i}", width="stretch"):
                git(sayfa, sekme, **durum_)
        kisayollar = []
        if gidilebilir("kayit") and kv.izin(K(), "kayit_yaz"):
            kisayollar.append(("➕ Yeni kayıt", "kayit", "Yeni kayıt", "oz_kayit"))
        if gidilebilir("tahsilat"):
            kisayollar.append(("💳 Tahsilat", "tahsilat", None, "oz_tahsilat"))

        def _kisayol_satiri(liste, ilk=False):
            for n_, (kolon, (e_, s_, sk_, a_)) in enumerate(zip(st.columns(4), liste)):
                if kolon.button(e_, key=a_, width="stretch", type="primary" if ilk and n_ == 0 else "secondary"):
                    git(s_, sk_)
        with duzen.yer("kisayol"):
            if kisayollar:
                _kisayol_satiri(kisayollar[:4], ilk=True)
            if len(kisayollar) > 4:
                with st.expander("Diğer kısayollar"):
                    _kisayol_satiri(kisayollar[4:8])
        fark = None if o["onceki"] is None else o["ogrenci"] - o["onceki"]
        ogr_ = f"{o['ogrenci']}" + ("" if fark is None else f" ({fark:+d})")
        if tutar_gorur:
            oran = (f"Vadesi gelenin {kv.yuzde_iyelik(o['vadesi_gelen_odenen'] / o['vadesi_gelen'] * 100)} tahsil edildi." if o["vadesi_gelen"]
                    else "Henüz vadesi gelen taksit yok." if o["sozlesme"] else "")
            duzen.ozet(ozet, [(f"Kayıtlı öğrenci ({kv.donem_etiketi(donem)})", ogr_), ("Sözleşme tutarı", kv.tl(o["sozlesme"], False)),
                  ("Vadesi geçmiş alacak", kv.tl(o["geciken"], False) + (f" ({o['geciken_veli']} veli)" if o["geciken_veli"] else " (gecikme yok)")),
                  ("Bu ay taksit tahsilatı", kv.tl(o["bu_ay_tahsil"], False) + f" TL (vadesi gelen {kv.tl(o['bu_ay_plan'], False)})")])
            duzen.kutu("para").caption(oran or "Tutarlar TL.",
                       help="Kayıtlı öğrenci: onaylı sözleşmesi olan öğrenciler; parantez içi, geçen yılın aynı gününe göre farktır (geçen dönemde, "
                            f"geçen yılın bugününe kadar yapılmış kayıtlar). Bugüne kadar vadesi gelen {kv.tl(o['vadesi_gelen'], False)} TL'nin "
                            f"{kv.tl(o['vadesi_gelen_odenen'], False)} TL'si ödendi. "
                            + (f"Yıllık sözleşmenin {kv.yuzde_iyelik(o['tahsil'] / o['sozlesme'] * 100)} tahsil edildi." if o["sozlesme"] else ""))
        else:
            duzen.ozet(ozet, [(f"Kayıtlı öğrenci ({kv.donem_etiketi(donem)})", ogr_), ("Taslak sözleşme", o["taslak"]),
                  ("Bugün vadesi gelen taksit", o["bugun_vade"]), ("Ayrılan öğrenci", o["ayrilan"])])
        if o.get("nakil_giden"):
            st.caption(f"Nakille başka şubeye geçen öğrenci: {o['nakil_giden']} (kayıtlı öğrenci sayısına girmez). " + NAKIL_NOTU)
        if tutar_gorur:
            _gunluk_gosterge(con, sirket, kisit)
        if kv.izin(K(), "egitim_gor"):
            _egitim_satiri(con, sirket, kisit)
        ys = None
        if (tutar_gorur and kisit is None) or ys:
            with st.expander("Yönetim özeti: bütçe ve yıl sonu tahmini", expanded=bool(ys and ((ys.get("nakit") or {}).get("ilk_eksi") or ys.get("nakit_uyari")))):
                if tutar_gorur and kisit is None:
                    _butce_uclusu(con, sirket, int(donem))
        with st.expander("Sınıflara göre kayıt, şubeler ve aylık tahsilat" if tutar_gorur else "Sınıflara göre kayıt"):
            if o["siniflar"].empty:
                bos_durum("Bu dönemde onaylı kayıt yok.", "➕ Yeni kayıt", "kayit", "Yeni kayıt", izin="kayit_yaz", anahtar="bos_ana_kayit",
                          yoksa="Bu dönemde onaylı kayıt yok. İlk kaydı “Öğrenci ve sözleşme › Yeni kayıt” sekmesinden açın.")
            else:
                sn = o["siniflar"].assign(sira=o["siniflar"]["sinif"].map(lambda x: ks.SINIFLAR.index(x) if x in ks.SINIFLAR else 99)).sort_values("sira")
                kon, kaynak = _kontenjanlar(con, sirket, int(donem), kisit)
                sutun = ["sinif", "ogrenci"]
                if kon:
                    sn = sn.assign(kontenjan=sn["sinif"].map(lambda s_: kon.get(s_)))
                    sn = sn.assign(bos=[(k_ - o_) if k_ is not None and not pd.isna(k_) else None for k_, o_ in zip(sn["kontenjan"], sn["ogrenci"])],
                                   doluluk=[round(o_ / k_ * 100) if k_ else None for k_, o_ in zip(sn["kontenjan"], sn["ogrenci"])])
                    sutun += ["kontenjan", "bos", "doluluk"]
                if sn["gecen"].notna().any():
                    sutun.append("gecen")
                if tutar_gorur:
                    sutun.append("tutar")
                adlar = {"sinif": "Sınıf", "ogrenci": "Öğrenci", "kontenjan": "Kontenjan", "bos": "Boş yer", "doluluk": "Doluluk %",
                         "gecen": "Geçen yıl bugün", "tutar": "Sözleşme tutarı"}
                sg, cc = tl_sutun(sn[sutun].rename(columns=adlar), ["Sözleşme tutarı"])
                st.dataframe(sg, hide_index=True, width="stretch", column_config=cc)
                if kon:
                    st.caption("Kontenjan " + ("Kayıt ayarları › Ücretler'de elle girildi." if kaynak == "ayar"
                                               else "Kayıt Ücreti planındaki öğrenci sayısından geliyor (Kayıt ayarları › Ücretler'den değiştirilebilir)."))
            if tutar_gorur and kisit is None:
                sb_ = kr.tahsilat_orani(con, sirket, int(donem), "sube")
                if len(sb_) > 1:
                    st.markdown("**Şubelere göre**")
                    sg_, cc_ = tl_sutun(sb_.rename(columns={"grup": "Şube", "ogrenci": "Öğrenci", "ayrilan": "Ayrılan", "tutar": "Sözleşme", "vadesi_gelen": "Vadesi gelen",
                                                            "tahsil": "Tahsil", "oran": "Tahsil %", "geciken": "Gecikmiş"}),
                                        ["Sözleşme", "Vadesi gelen", "Tahsil", "Gecikmiş"])
                    sg_.attrs = sb_.attrs
                    sg_ = nakil_sutunu(sg_)
                    st.dataframe(sg_, hide_index=True, width="stretch", column_config={**cc_, "Tahsil %": st.column_config.NumberColumn(format="%.1f")})
                    st.caption(NAKIL_NOTU)
            if tutar_gorur and not o["aylik"].empty:
                st.markdown("**Aylık plan ve tahsilat**")
                st.altair_chart(plan_tahsilat_grafigi(o["aylik"], 230), width="stretch")
        with st.expander("Son kayıtlar ve son tahsilatlar"):
            st.markdown("**Son kayıtlar**")
            if o["son_kayit"].empty:
                st.caption("Henüz kayıt yok.")
            else:
                sk = st.dataframe(o["son_kayit"].assign(tarih=o["son_kayit"]["tarih"].map(kb.tr_tarih))[["tarih", "ogrenci", "sinif"]].rename(columns={
                    "tarih": "Tarih", "ogrenci": "Öğrenci", "sinif": "Sınıf"}), hide_index=True, width="stretch", on_select="rerun",
                    selection_mode="single-row", key="oz_son_kayit" + G())
                if sk.selection.rows:
                    git("kayit", "Sözleşmeler", acilacak_sozlesme=int(o["son_kayit"].iloc[sk.selection.rows[0]]["id"]))
            if tutar_gorur and not o["son_tahsilat"].empty:
                st.markdown("**Son tahsilatlar**")
                stt, cc = tl_sutun(o["son_tahsilat"].assign(tarih=o["son_tahsilat"]["tarih"].map(kb.tr_tarih))[["tarih", "ogrenci", "tutar"]].rename(columns={
                    "tarih": "Tarih", "ogrenci": "Öğrenci", "tutar": "Tutar"}), ["Tutar"])
                sth = st.dataframe(stt, hide_index=True, width="stretch", column_config=cc, on_select="rerun", selection_mode="single-row",
                                   key="oz_son_tahsilat" + G())
                if sth.selection.rows:
                    r_ = o["son_tahsilat"].iloc[sth.selection.rows[0]]
                    if pd.notna(r_.get("sozlesme_id")):
                        git("kayit", "Sözleşmeler", acilacak_sozlesme=int(r_["sozlesme_id"]))
            st.caption("Son kayıt ya da tahsilat satırına tıklayınca sözleşmesi açılır.")
    finally:
        con.close()


def _kurulum_adimlari(con):
    donem = kv.donem_bugun()
    sirket = con.execute("SELECT 1 FROM sirketler WHERE aktif = 1").fetchone()
    kamera, saklama = (bool((kv.ayar(con, a_) or "").strip()) for a_ in ("kamera_gun", "saklama_yil"))
    adimlar = [
        ("Şirket ve şube (okul) ekleyin", bool(sirket) and bool(con.execute("SELECT 1 FROM subeler WHERE aktif = 1").fetchone()), "Kurum"),
        ("Kasa ve banka hesaplarını tanımlayın (POS ve şirket kredi kartı varsa onları da)" if kv.ay_kapanisi_acik()
         else "Tahsilatın gireceği kasayı, banka hesabını ve POS'u tanımlayın",
         bool(con.execute("SELECT 1 FROM hesaplar WHERE aktif = 1 AND tur = 'banka'").fetchone()), "Kurum"),
        (f"{kv.donem_etiketi(donem)} ilan edilen ücretleri girin", bool(con.execute("SELECT 1 FROM ilan_ucretleri WHERE donem = ?", [donem]).fetchone()),
         "Ücretler"),
        ("İndirim kalemlerini tanımlayın (kardeş, personel, peşin …)", bool(con.execute("SELECT 1 FROM indirim_kalemleri WHERE aktif = 1").fetchone()),
         "İndirimler"),
        (f"{kv.donem_etiketi(donem)} öğretim yılı tarihlerini ve artış sınırlarını girin", ks.ogretim_yili_girildi(con, donem)
         and bool(kv.artis_orani(con, "tavan_orani", donem)), "Parametreler"),
        ("Mahkeme ve KVKK başvuru bilgilerini girin (sözleşmede yazar)", bool(kv.ayar(con, "mahkeme") and kv.ayar(con, "kvkk_eposta")), "Parametreler"),
        ("Güvenlik kamerası kaydı ve kişisel veri saklama sürelerini girin (sözleşmedeki aydınlatma metninde yazar)", kamera and saklama,
         "Parametreler" if not kamera else "Kişisel veriler (KVKK)"),
        ("Çalışanlara kişisel kullanıcı hesabı açın", con.execute("SELECT COUNT(*) FROM kullanicilar WHERE aktif = 1").fetchone()[0] > 1, "ayarlar"),
        ("Yedek klasörünü verilerden ayrı bir diske alın", not ky.ayni_surucu(con), "İşlem günlüğü ve yedek"),
    ]
    eksik = [a for a in adimlar if not a[1]]
    if not eksik:
        return
    with st.expander(f"🧭 Kurulum adımları – {len(adimlar) - len(eksik)} / {len(adimlar)} tamam",
                     expanded=len(eksik) >= 4 or bool(not (kamera and saklama) and con.execute("SELECT 1 FROM sozlesmeler LIMIT 1").fetchone())):
        st.caption("Programı kullanmaya başlamadan önce sırayla tamamlayın. Bu kutu yalnız Yöneticiye görünür ve adımlar bitince kaybolur.")
        for i, (metin, tamam, sekme) in enumerate(adimlar):
            k1, k2 = st.columns([6, 1], vertical_alignment="center")
            k1.markdown(("✅ " if tamam else "⬜ ") + metin)
            if not tamam and k2.button("Aç", key=f"kur_ac|{i}", width="stretch"):
                git("ayarlar", "Kullanıcılar ve roller") if sekme == "ayarlar" else git("kayit_ayar", sekme)


def _bugun_egitim(con):
    isler, bugun = [], date.today()
    kisit = SUBELER(con)
    if kv.izin(K(), "egitim_gor"):
        import egitim as eg
        import yoklama as yk
        gelmeyen, bos, ikamesiz, okul_gunu = set(), 0, 0, set()
        for s in con.execute("SELECT id FROM subeler WHERE aktif = 1").fetchall():
            if kisit is not None and s["id"] not in kisit or eg.gecerli_program(con, s["id"], bugun) is None:
                continue
            if not eg.gun_dersleri(con, s["id"], bugun).empty:
                okul_gunu.add(s["id"])
            b = eg.bos_dersler(con, s["id"], bugun)
            gelmeyen |= set(b["asil_id"])
            bos += len(b)
            ikamesiz += int(b["islem"].isna().sum())
        if bos:
            isler.append((f"Bugün gelmeyen **{len(gelmeyen)}** öğretmenin **{bos}** dersi var"
                          + (f" – :red[**{ikamesiz}** ders ikamesiz]" if ikamesiz else " (hepsi sonuçlandı)"), "eggun", "Günün dersleri ve ikame"))
        if okul_gunu and gidilebilir("yoklama"):
            dolu = yk.dolu_siniflar(con, kv.donem_bugun())
            girilen = {r[0] for r in con.execute("SELECT DISTINCT sinif_id FROM yk_yoklama WHERE tarih = ?", [bugun.isoformat()])}
            eksik = [c_ for c_ in yk.siniflar(con, K()) if c_["sube_id"] in okul_gunu and c_["id"] in dolu - girilen]
            cok = len({c_["sube_id"] for c_ in yk.siniflar(con, K())}) > 1
            if eksik:
                isler.append((f"Bugün yoklaması girilmemiş **{len(eksik)}** sınıf: " + ", ".join(c_["ad"] + (f" ({c_['sube']})" if cok else "") for c_ in eksik[:6])
                              + (" …" if len(eksik) > 6 else ""), "yoklama", None))
    if not isler:
        return
    if tema.okul_yili_mi():
        ana_duzen.isleri_ciz([(*x, {}) for x in isler], (K() or {}).get("rol"), "oz_bugun", gidilebilir, git, "Bugün")
        return
    st.markdown("**Bugün**")
    for i, (metin, sayfa, sekme) in enumerate(isler):
        k1, k2 = st.columns([5, 1.2], vertical_alignment="center")
        k1.markdown("• " + metin)
        if gidilebilir(sayfa) and k2.button("Aç", key=f"oz_bugun|{i}", width="stretch"):
            git(sayfa, sekme)


def _egitim_satiri(con, sirket, kisit=None):
    import egitim as eg
    bugun = date.today()
    parca = []
    try:
        for s in con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? AND aktif = 1 ORDER BY ad", [sirket]).fetchall():
            if kisit is not None and s["id"] not in kisit or eg.gecerli_program(con, s["id"], bugun) is None:
                continue
            bos = eg.bos_dersler(con, s["id"], bugun)
            if bos.empty:
                continue
            ikamesiz = int(bos["islem"].isna().sum())
            parca.append(f"{s['ad']}: {len(bos)} boş ders" + (f", :red[**{ikamesiz} ikamesiz**]" if ikamesiz else ", hepsi sonuçlandı"))
    except Exception:
        return
    if parca:
        c1, c2 = st.columns([5, 1])
        c1.markdown("👩‍🏫 **Bugün derslerde:** " + " · ".join(parca))
        if c2.button("Günlük takip", key="ana_egitim_git", width="stretch"):
            git("eggun", "Günün dersleri ve ikame")


def _gunluk_gosterge(con, sirket, kisit=None):
    bugun = date.today()
    th = km.tahsilat_listesi(con, sirket, bugun, bugun, sube_idler=kisit, urun=kisit is None)
    t = (int(th["durum"].isin(["", "İptal edildi"]).sum()), int(th["tutar"].sum()))
    try:
        ya = km.yaslandirma(con, sirket, sube_idler=kisit)
        dilim = {c_: int(ya[c_].sum()) for c_ in ("g1_30", "g31_60", "g61_90", "g90")} if not ya.empty else {}
    except Exception:
        dilim = {}
    metin = f"🧾 **Bugün tahsil edilen:** {kv.tl(int(t[1]), False)} TL ({t[0]} işlem)"
    if dilim and any(dilim.values()):
        metin += (f" · **Gecikmiş alacak:** 1–30 gün {kv.tl(dilim['g1_30'], False)} · 31–60 gün {kv.tl(dilim['g31_60'], False)} · "
                  f"61–90 gün {kv.tl(dilim['g61_90'], False)} · 90+ gün {kv.tl(dilim['g90'], False)} TL")
    st.caption(metin)


def _kontenjanlar(con, sirket, donem, kisit=None):
    subeler = [r for r in con.execute("SELECT id, birim FROM subeler WHERE sirket_id = ? AND aktif = 1", [sirket]).fetchall()
               if kisit is None or r["id"] in kisit]
    planlar = _plan_gelirleri(sorted({s["birim"] for s in subeler if s["birim"]}), donem) if any(s["birim"] for s in subeler) else {}
    toplam, kaynaklar = {}, set()
    for s in subeler:
        k, kaynak = kr.kontenjan(con, s["id"], donem, (planlar.get(s["birim"]) or (None, None, []))[2])
        for sinif, n in k.items():
            toplam[sinif] = toplam.get(sinif, 0) + n
        if kaynak:
            kaynaklar.add(kaynak)
    return toplam, ("ayar" if kaynaklar == {"ayar"} else "plan" if kaynaklar else None)


def _cari_taksit_kutusu(con, sirket):
    if not kv.izin(K(), "onay"):
        return
    kisit = SUBELER(con)
    farklar = km.cari_taksit_denetimi(con, sirket, kisit)
    if not farklar:
        return
    with st.expander(f"⚠️ Cari bakiyesi açık taksitleriyle tutmayan {len(farklar)} sözleşme", expanded=False):
        st.caption("Velinin sözleşmeden kalan borcu, açık taksitlerinin toplamına eşit olmalıdır. Fark artıysa borcun o kısmı hiçbir taksitte "
                   "görünmez; eksiyse taksitlerde fazla borç görünür. Sözleşmeyi ve velinin cari ekstresini denetleyin.")
        df = pd.DataFrame(farklar)[["veli", "ogrenci", "no", "sube", "cari", "taksit", "fark"]].rename(columns={
            "veli": "Veli", "ogrenci": "Öğrenci", "no": "Sözleşme", "sube": "Şube", "cari": "Caride kalan", "taksit": "Açık taksit", "fark": "Fark"})
        g_, cc_ = tl_sutun(df, ["Caride kalan", "Açık taksit", "Fark"])
        st.dataframe(g_, hide_index=True, width="stretch", column_config=cc_, height=min(38 + 35 * len(g_), 420))
        if gidilebilir("kayit"):
            c = st.columns([4, 1], vertical_alignment="bottom")
            sec = c[0].selectbox("Sözleşme", farklar, format_func=lambda x: f"{x['veli']} · {x['ogrenci']} · {x['no'] or '#' + str(x['sozlesme_id'])}",
                                 key="ct_sec")
            if c[1].button("Aç", key="ct_ac", width="stretch") and sec:
                git("kayit", "Sözleşmeler", acilacak_sozlesme=sec["sozlesme_id"])


def _onay_ve_red(con):
    sayfalar = st.session_state.get("kayit_sayfalar") or {}
    if kv.izin(K(), "onay"):
        bek = ks.onay_bekleyenler(con, SUBELER(con))
        if bek:
            with st.expander(f"✋ Yetkili onayı bekleyen {len(bek)} taslak sözleşme", expanded=True):
                for b in bek[:15]:
                    c = st.columns([5, 1])
                    c[0].markdown(f"**{arayuz.md_kacis(b['ogrenci'])}** · {b['sinif']} · {b['sube']} · açan {arayuz.md_kacis(b['olusturan'] or '–')}  \n"
                                  f":orange[{arayuz.md_kacis('; '.join(b['nedenler']))}]")
                    if "kayit" in sayfalar and c[1].button("Aç", key=f"ob_ac|{b['id']}"):
                        st.session_state["acilacak_sozlesme"] = b["id"]
                        st.session_state["kayit_sekme"] = "Sözleşmeler"
                        st.switch_page(sayfalar["kayit"])
                if len(bek) > 15:
                    st.caption(f"… ve {len(bek) - 15} taslak daha (Öğrenci ve sözleşme › Sözleşmeler, durum: Taslak).")
        dbek = ks.bekleyen_degisiklikler(con, SUBELER(con))
        if dbek:
            with st.expander(f"✏️ Yetkili onayı bekleyen {len(dbek)} sözleşme değişikliği", expanded=True):
                for b in dbek[:15]:
                    c = st.columns([5, 1])
                    c[0].markdown(f"**{arayuz.md_kacis(b['ogrenci'])}** · {b['no']} · {b['sube']} · öneren {arayuz.md_kacis(b['olusturan'] or '–')}  \n"
                                  f":orange[{arayuz.md_kacis('; '.join(b['ozet']))}]")
                    if "kayit" in sayfalar and c[1].button("Aç", key=f"dgb_ac|{b['id']}"):
                        st.session_state["acilacak_sozlesme"] = b["sozlesme_id"]
                        st.session_state["kayit_sekme"] = "Sözleşmeler"
                        st.switch_page(sayfalar["kayit"])
    red = ks.reddedilenler(con, (K() or {}).get("ad"))
    if red:
        with st.expander(f"↩️ Geri çevrilen {len(red)} taslağınız", expanded=True):
            for r in red:
                c = st.columns([5, 1])
                c[0].markdown(f"**{arayuz.md_kacis(r['ogrenci'])}** · {r['sinif']} — {arayuz.md_kacis(r['reddeden'])}: “{arayuz.md_kacis(r['red_neden'] or '')}”")
                if "kayit" in sayfalar and c[1].button("Aç", key=f"rd_ac|{r['id']}"):
                    st.session_state["acilacak_sozlesme"] = r["id"]
                    st.session_state["kayit_sekme"] = "Sözleşmeler"
                    st.switch_page(sayfalar["kayit"])


def _plan_gelirleri(birimler, donem):
    import butce_takip
    sonuc = {}
    ana = vt.baglan()
    try:
        for b in birimler:
            pl = butce_takip.planlar(ana, b, donem)
            if pl:
                _, p = butce_takip.plan_getir(ana, pl[0]["id"])
                if p:
                    g = butce_takip._gelir_plani(p)
                    sonuc[b] = ([sum(v[i] for v in g.values()) for i in range(12)], (p.get("gelir") or {}).get("ogrenci"),
                                (p.get("gelir") or {}).get("sinif") or [])
    except Exception:
        return {}
    finally:
        ana.close()
    return sonuc


def _butce_uclusu(con, sirket, donem):
    birimler = sorted({b for s, b in kr.sube_birimleri(con).items()
                       if con.execute("SELECT 1 FROM subeler WHERE id = ? AND sirket_id = ?", [s, sirket]).fetchone()})
    if not birimler:
        return
    planlar = _plan_gelirleri(birimler, donem)
    if not planlar:
        return
    butce_ = sum(sum(v[0]) for v in planlar.values())
    tah = tahs = 0
    for b in planlar:
        g = kr.butce_gerceklesen(con, b, donem)
        if g:
            tah += g["sozlesme_kdvsiz"]; tahs += sum(g["tahsilat_kdvsiz"])
    c = st.columns(3)
    c[0].metric("Bütçelenen gelir (TL, KDV hariç)", kv.tl(int(round(butce_ * 100)), False), help="Bütçe – Gerçekleşen'e yüklenen son planın yıllık geliri.")
    c[1].metric("Sözleşmeler (TL, KDV hariç)", kv.tl(tah, False), f"bütçenin {kv.yuzde_iyelik(tah / (butce_ * 100) * 100)}" if butce_ else None, delta_color="off", delta_arrow="off",
                help="Bu dönemin onaylı ve ayrılan öğrenci sözleşmelerinin KDV hariç toplamı.")
    c[2].metric("Tahsil edilen (TL, KDV hariç)", kv.tl(tahs, False), f"sözleşmelerin {kv.yuzde_iyelik(tahs / tah * 100)}" if tah else None, delta_color="off", delta_arrow="off")


def butce_kayit_bolumu(birim, donem, gelir_plani, n, plan_ogrenci=None):
    con = kv.baglan()
    try:
        g = kr.butce_gerceklesen(con, birim, donem)
        st.subheader("Gelir: bütçe – sözleşmeler – tahsilat")
        if not g:
            st.caption("Bu kuruma bağlı kayıt şubesi yok. Bağlamak için: Kayıt ayarları › Kurum › “Bütçe bağı”. Bağlanınca planlanan gelir, "
                       "öğrenci sözleşmelerinin aylara düşen tutarı ve gerçek tahsilatla burada karşılaştırılır.")
            return
        plan = [sum(v[i] for v in gelir_plani.values()) for i in range(12)]
        ay_adi = lambda a: f"{AY_ADLARI[int(a[5:7]) - 1][:3]} {a[2:4]}"
        df = pd.DataFrame({"Ay": [ay_adi(a) for a in g["aylar"]], "Bütçelenen gelir": [round(p, 2) for p in plan],
                           "Sözleşmelerin aya düşen tutarı": [t / 100 for t in g["tahakkuk"]],
                           "Tahsilat (KDV hariç karşılığı)": [t / 100 for t in g["tahsilat_kdvsiz"]],
                           "Tahsilat (nakit, KDV dahil)": [t / 100 for t in g["tahsilat"]]})
        toplam = df.drop(columns=["Ay"]).sum().to_dict()
        df = pd.concat([df, pd.DataFrame([{"Ay": "TOPLAM", **toplam}])], ignore_index=True)
        c = st.columns(4)
        c[0].metric("Yıllık bütçelenen gelir (TL)", kv.tl(int(round(sum(plan) * 100)), False))
        c[1].metric("Sözleşmeler (TL, KDV hariç)", kv.tl(g["sozlesme_kdvsiz"], False),
                    f"{'+' if g['sozlesme_kdvsiz'] >= sum(plan) * 100 else ''}{kv.tl(int(g['sozlesme_kdvsiz'] - round(sum(plan) * 100)), False)} bütçeye göre",
                    delta_color="normal")
        c[2].metric("Tahsilat (TL, KDV hariç)", kv.tl(sum(g["tahsilat_kdvsiz"]), False))
        c[3].metric("Öğrenci (plan / kayıt)", f"{plan_ogrenci or '—'} / {g['ogrenci']}")
        st.dataframe(df, hide_index=True, width="stretch", column_config={s: para() for s in df.columns if s != "Ay"})
        st.caption("Sözleşme tutarı (KDV hariç) fatura aylarına eşit bölünür (Kayıt ayarları › Parametreler › fatura kesilen ay sayısı); ayrılan "
                   "öğrenci ayrılış ayından sonra sayılmaz. Tahsilatın KDV hariç karşılığı sözleşmenin KDV oranıyla hesaplanır. Bütçe planı yıl "
                   "içinde değiştirilmez; fark, öğrenci sayısından ya da indirimlerden kaynaklanır.")
        if kr.kapali_listesiz_notu(g):
            st.caption(kr.kapali_listesiz_notu(g))
        if kr.kapali_fark_notu(g):
            st.caption(kr.kapali_fark_notu(g))
    finally:
        con.close()


def kayit_arama_bolumu(q):
    for ad, n, ciz in kayit_arama_sekmeleri(q)[:1]:
        st.subheader(f"{ad} ({n})")
        ciz()


AR_BOLUMLERI = (
    ("senet", "Senetler"),
    ("urun", "Ürünler"))


def kayit_arama_sekmeleri(q):
    import genel_arama as ga
    con = kv.baglan()
    try:
        bulunan = ks.ara(con, q, sube_idler=SUBELER(con), limit=100)
        bolumler = {b for b in ga.gorulen_bolumler(K()) if gidilebilir(ga.BOLUM_IZNI[b][0])}
        sonuc = ga.ara(con, q, bolumler, sube_idler=SUBELER(con))
    finally:
        con.close()
    sekmeler_ = [("Öğrenciler", len(bulunan), lambda: _ar_ogrenciler(q, bulunan))]
    for b, ad in AR_BOLUMLERI:
        if b in sonuc:
            sekmeler_.append((ad, len(sonuc[b]), lambda df=sonuc[b], b=b: _ar_bolum(q, b, df)))
    return sekmeler_


def _ar_ogrenciler(q, bulunan):
    if not bulunan:
        st.caption("Eşleşen öğrenci, veli, sözleşme ya da makbuz yok.")
        return
    df = pd.DataFrame(bulunan)
    secim = st.dataframe(df.assign(donem=df["donem"].map(lambda d: kv.donem_etiketi(d) if pd.notna(d) else "–"))
                         [["ogrenci", "veli", "sinif", "donem", "no", "eslesen"]].rename(columns={
                             "ogrenci": "Öğrenci", "veli": "Veli", "sinif": "Sınıf", "donem": "Dönem", "no": "Son sözleşme",
                             "eslesen": "Eşleşen"}), hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         key=f"ar_tablo|{q}")
    sayfalar = st.session_state.get("kayit_sayfalar") or {}
    if secim.selection.rows and "kayit" in sayfalar:
        r = bulunan[secim.selection.rows[0]]
        if st.button(f"👤 {r['ogrenci']} – öğrenci kartını aç", type="primary", key="ar_kart"):
            st.session_state["kart_ogrenci"] = r["ogrenci_id"]
            st.session_state["kayit_sekme"] = "Öğrenci kartı"
            st.switch_page(sayfalar["kayit"])
    else:
        st.caption("Öğrenci kartını açmak için bir satıra tıklayın.")


_AR_SUTUNLAR = {
    "senet": ({"no": "Senet no", "veli": "Borçlu (veli)", "ogrenci": "Öğrenci", "sozlesme": "Sözleşme no", "vade": "Vade", "tutar": "Tutar"},
              ["Tutar"], "Senetler listesini açmak için satıra tıklayın."),
    "urun": ({"ad": "Ürün", "kategori": "Kategori", "beden": "Beden", "stok": "Eldeki", "fiyat": "Satış fiyatı"}, ["Satış fiyatı"],
             "Ürünün stok hareketlerini açmak için satıra tıklayın."),
}


def _ar_bolum(q, b, df):
    import genel_arama as ga
    sutun, tutarlar, ipucu = _AR_SUTUNLAR[b]
    if df.empty:
        st.caption("Eşleşen kayıt yok.")
        return
    g = df.copy()
    for t in ("tarih", "vade"):
        if t in g:
            g[t] = g[t].map(lambda x: kb.tr_tarih(str(x)[:10]) if x else "")
    gos = g[[c for c in sutun if c in g]].rename(columns=sutun)
    if g["sirket"].nunique() > 1:
        gos.insert(0, "Şirket", g["sirket"].tolist())
    gos, cc = tl_sutun(gos, tutarlar)
    secim = st.dataframe(gos, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", column_config=cc,
                         key=f"ar_{b}|{q}" + G())
    st.caption(ipucu + (f" En yeni {ga.SINIR} sonuç gösteriliyor; aramayı daraltın." if len(df) >= ga.SINIR else ""))
    if not secim.selection.rows or secim.selection.rows[0] >= len(df):
        return
    r = df.iloc[secim.selection.rows[0]]
    sk = {"senet": "th_sirket", "urun": "stk_sirket"}.get(b)
    if b == "senet":
        git("tahsilat", "Senetler", **{sk: int(r["sirket_id"])})
    elif b == "urun":
        git("stok", "Stok durumu", **{sk: int(r["sirket_id"]), "stk_har": int(r["id"])})


def _senetler_bolumu(con, sirket):
    td = km.taksit_durumu(con, sirket_id=sirket, sube_idler=SUBELER(con))
    sn = td[td["arac"] == "senet"]
    if sn.empty:
        st.info("Senetli taksit yok.")
    else:
        ozet([("Tahsil edilmemiş senetler", kv.tl(int(sn["kalan"].sum()), False) + " TL")])
        sg, cc = tl_sutun(sn[["vade", "senet_no", "veli", "ogrenci", "no", "tutar", "kalan", "gecikme"]].rename(columns={
            "vade": "Vade", "senet_no": "Senet No", "veli": "Borçlu (Veli)", "ogrenci": "Öğrenci", "no": "Sözleşme No", "tutar": "Tutar",
            "kalan": "Kalan", "gecikme": "Gecikme (gün)"}), ["Tutar", "Kalan"])
        dur = {r[0]: r[1] for r in con.execute("SELECT id, senet_durum FROM taksitler WHERE arac = 'senet'")}
        sg.insert(len(sg.columns), "Durum", [km.senet_durum_adi(dur.get(i), v_) if k_ > 0 else "Tahsil edildi"
                                              for i, k_, v_ in zip(sn["id"], sn["kalan"], sn["vade"])])
        secim = st.dataframe(sg, hide_index=True, width="stretch", height=380, column_config=cc, on_select="rerun",
                             selection_mode="single-row", key="ck_senet" + G())
        st.caption("Senet taksite bağlıdır: taksit tahsil edilince senet kapanır.",
                   help="Senetleri yazdırmak için sözleşmenin “Belgeler” sekmesini kullanın. Vadesi gelip ödenmeyen senet için satıra tıklayıp protesto ya da "
                        "erteleme girin.")
        if secim.selection.rows and kv.izin(K(), "kayit_muhasebe_yaz"):
            r = sn.iloc[secim.selection.rows[0]]
            if r["kalan"] > 0:
                c = st.columns(3)
                islem = c[0].selectbox("İşlem", ["protesto", "ertele"], format_func={"protesto": "Protesto edildi", "ertele": "Ertelendi"}.get,
                                       key=f"sn_islem|{r['id']}")
                yv = c[1].date_input("Yeni vade", value=ks.ay_ekle(date.fromisoformat(r["vade"]), 1), format="DD.MM.YYYY",
                                     key=f"sn_vade|{r['id']}", disabled=islem != "ertele")
                ac = c[2].text_input("Not", key=f"sn_not|{r['id']}" + G())
                if st.button("Senet işlemini kaydet", type="primary", key=f"sn_kaydet|{r['id']}"):
                    if dene(km.senet_islem, con, K(), int(r["id"]), islem, date.today(), yv if islem == "ertele" else None, ac,
                            basari="Senet işlemi kaydedildi.")[0]:
                        yenile()
    _senet_iade_bolumu(con, sirket)


def _veli_iade_bolumu(con, sirket):
    if not kv.izin(K(), "onay"):
        st.info("Veliye iadeyi Muhasebe ya da Yönetici kaydeder.")
        return
    soz = km.iade_edilebilirler(con, sirket, SUBELER(con))
    if not soz:
        st.info("Alacağı olan (iade bekleyen) veli yok.")
        return
    if soz:
        sid = bos_secim("Sözleşme", [s["id"] for s in soz], lambda i: next(f"{s['veli']} · {s['ogrenci']} · {s['no']}" for s in soz if s["id"] == i), "ia_soz")
        if sid is None:
            st.caption("İade edilecek veliyi seçin.")
            return
        alacak = next(s["alacak"] for s in soz if s["id"] == sid)
        if not alacak:
            st.info("Bu sözleşmenin kendi alacağı yok; velinin alacağı başka bir sözleşmesinde. İade o sözleşmeden yapılır.")
            return
        st.caption(f"İade edilebilecek tutar en çok {kv.tl(max(0, alacak))} TL.",
                   help="Alacak para ödenmeden kardeşin ya da gelecek yılın taksitine de sayılabilir: Tahsilat ekranı › “Alacağı taksite mahsup et”.")
        k1, k2, k3 = st.columns(3)
        with k1:
            tutar = tutar_gir("İade tutarı (TL)", f"ia_tutar|{sid}", alacak)
        with k2:
            hesap = hesap_sec(con, sirket, "Ödemenin çıktığı hesap", "ia_hesap", ("banka", "kasa"))
        trh = k3.date_input("Tarih", value=date.today(), min_value=alt_sinir(con, sirket), max_value=date.today(), format="DD.MM.YYYY", key="ia_tarih")
        if st.button("İadeyi kaydet", type="primary", key="ia_kaydet"):
            if dene(km.veli_iade, con, K(), sid, trh, tutar or 0, hesap, basari="İade kaydedildi.", kayit_gunu=trh)[0]:
                yenile()


def _fatura_listesi_bolumu(con):
    sirket = sirket_sec(con, "fl_sirket")
    st.caption("Öğrenci faturaları programda kesilmez; her ay kesilecek faturaların listesi buradan alınır.",
               help="Liste TÜRMOB e-fatura ya da NetteFatura'ya yüklenir. Her sözleşmenin yıllık tutarı, dönemin fatura aylarına eşit bölünür.")
    if sirket:
        ay = ay_kutusu("fl_ay")
        kisit = ka.fatura_sube_siniri(con, K(), sirket)
        ok, df = dene(ka.fatura_listesi, con, sirket, ay, kisit, yazma=False)
        eksik = ka.fatura_eksik_aylar(con, sirket, ay, kisit) if ok else []
        if eksik:
            st.warning("Önceki aylarda listelenmemiş fatura satırı var: " + ", ".join(f"{a[5:7]}/{a[:4]} ({n} satır)" for a, n in eksik)
                       + (". Her ayın listesi ayrıca üretilir; aya geçmek için düğmesine basın. (Geç kaydolan öğrencinin geçmiş aylara düşen payı ve geç "
                       "işlenen ayrılışın iade satırı o ayın listesinde çıkar.)" if kisit is None else "."))
            for kolon, (a, n) in zip(st.columns(4) * (1 + len(eksik) // 4), eksik):
                kolon.button(f"{a[5:7]}/{a[:4]} ({n} satır)", key=f"fl_git|{a}", width="stretch",
                             on_click=lambda a=a: st.session_state.update(fl_ay=a))
        if ok and df.empty:
            st.info("Bu ay için fatura yok (ay, dönemin fatura ayları dışında olabilir; Kayıt ayarları › Parametreler).")
        elif ok:
            st.caption(f"{df['sozlesme_id'].nunique()} öğrenci · {len(df)} satır · toplam {arayuz.tr_sayi(df['toplam'].sum(), 2)} TL")
            st.dataframe(ka._duzenle(df, con, "fatura"), hide_index=True, width="stretch", height=320)
            if kisit is not None:
                st.info(ka.FATURA_URETME_NOTU)
            elif st.button("Fatura listesini üret ve listelendi olarak işaretle", type="primary", key="fl_uret", disabled=not kv.izin(K(), "kayit_muhasebe_yaz")):
                ok2, r = dene(ka.fatura_dosyasi, con, K(), sirket, ay)
                if ok2:
                    st.session_state["fl_dosya"] = (sirket, ay, r[0])
        if (st.session_state.get("fl_dosya") or (None, None))[:2] == (sirket, ay) and kisit is None:
            st.download_button("⬇️ Fatura listesini indir (Excel)", st.session_state["fl_dosya"][2], file_name=f"fatura_listesi_{ay}.xlsx", mime=XLSX, key="fl_indir",
                               on_click=_indirildi, args=("fatura listesi (veli adı, kimlik no, adres)",))
        _onceki_aktarimlar(con, "fatura")


def _ice_aktarma_bolumu(con):
    st.caption("Excel'de tuttuğunuz geçmiş kayıtları programın şablonuna koyup içeri alın.",
               help="Dosya önce baştan sona denetlenir. Tek satırda bile hata varsa hiçbir kayıt yazılmaz; hatalı satırlar nedenleriyle listelenir.")
    if yetki_yoksa_dur("kayit_muhasebe_yaz"):
        return
    st.download_button("⬇️ Boş şablonu indir (Excel)", _kendi_baglantisiyla(ka.ice_aktarma_sablonu), file_name="gecmis_kayit_sablonu.xlsx", mime=XLSX, key="ia_sablon")
    dosya = st.file_uploader("Doldurulmuş şablon", type=["xlsx"], key="ia_dosya")
    if dosya:
        c1, c2 = st.columns(2)
        if c1.button("Yalnız denetle", key="ia_denetle"):
            ok, r = dene(ka.ice_aktar, con, K(), dosya.getvalue(), False)
            if ok:
                st.session_state["ia_sonuc"] = r
        if c2.button("Denetle ve içeri al", type="primary", key="ia_al"):
            ok, r = dene(ka.ice_aktar, con, K(), dosya.getvalue(), True)
            if ok:
                st.session_state["ia_sonuc"] = r
        r = st.session_state.get("ia_sonuc")
        if r:
            if r.get("uyarilar"):
                st.warning(f"{len(r['uyarilar'])} satırda denetlemeniz gereken bir durum var (kayıt engellenmez):")
                st.dataframe(pd.DataFrame(r["uyarilar"], columns=["Excel satırı", "Uyarı"]), hide_index=True, width="stretch")
            if r["hatalar"]:
                st.error(f"{r['satir']} satırın {len(r['hatalar'])} tanesinde hata var; hiçbir kayıt yazılmadı.")
                st.dataframe(pd.DataFrame(r["hatalar"], columns=["Excel satırı", "Sorun"]), hide_index=True, width="stretch")
            elif r["yazilan"]:
                st.success(f"{r['yazilan']} sözleşme ve {r['tahsilat']} tahsilat içeri alındı.")
            else:
                st.success(f"{r['gecerli']} satır hatasız. “Denetle ve içeri al” ile kaydedebilirsiniz.")
            if r.get("onceki_burs") and not r["hatalar"]:
                st.info(f"{r['onceki_burs']} sözleşme önceki burs hesabıyla " + ("aktarıldı; ekrandan yeniden hesaplatabilirsiniz." if r["yazilan"] else
                        "aktarılacak; aktarımdan sonra ekrandan yeniden hesaplatabilirsiniz.") + " Bu hesapta burs, öbür indirimlerden sonra kalan tutara uygulanır.")


def _tahsilat_orani_bolumu(con, sirket):
    donemler = [r[0] for r in con.execute("SELECT DISTINCT donem FROM sozlesmeler ORDER BY donem DESC")] or [kv.donem_bugun()]
    donem = donem_kutusu("tr_donem", donemler, varsayilan=kv.donem_bugun(), tasi=True)
    grup = st.radio("Gruplama", ["sube", "sinif"], format_func={"sube": "Şube", "sinif": "Sınıf"}.get, horizontal=True, key="tr_grup")
    df = kr.tahsilat_orani(con, sirket, donem, grup, sube_idler=SUBELER(con))
    if df.empty:
        st.info("Bu dönemde onaylı sözleşme yok.")
    else:
        g, cc = tl_sutun(df.rename(columns={"grup": "Şube" if grup == "sube" else "Sınıf", "ogrenci": "Öğrenci", "ayrilan": "Ayrılan", "tutar": "Sözleşme tutarı",
                                            "vadesi_gelen": "Vadesi gelen", "tahsil": "Tahsil edilen", "oran": "Tahsil oranı (vadesi gelen) %",
                                            "geciken": "Gecikmiş"}), ["Sözleşme tutarı", "Vadesi gelen", "Tahsil edilen", "Gecikmiş"])
        if grup == "sube":
            g.attrs = df.attrs
            g = nakil_sutunu(g)
        st.dataframe(g, hide_index=True, width="stretch", column_config={**cc, "Tahsil oranı (vadesi gelen) %": st.column_config.NumberColumn(format="%.1f")})
        st.caption("Tahsil oranı = vadesi bugüne kadar gelmiş taksitlerden ödenen / vadesi gelen. Erken ödemeler “Tahsil edilen”de görünür. "
                   "Ayrılan öğrenci hak edilen tutarla sayılır." + (" " + NAKIL_NOTU if grup == "sube" else ""))
        st.download_button("⬇️ Excel olarak indir", ka.xlsx_gec(nakil_notlu({"Tahsilat oranı": g}) if grup == "sube" else {"Tahsilat oranı": g}),
                           file_name=f"tahsilat_orani_{donem}.xlsx", mime=XLSX, key="tr_x1")


def sayfa_kayit(ana, surum, durum, f):
    st.title("Öğrenci Kaydı ve Sözleşme")
    con = kv.baglan()
    try:
        ileti()
        ilk = "Yeni kayıt" if (K() or {}).get("rol") in ("kayit", "on_kayit") else "Sözleşmeler"
        diger = ["Görüşmeler"] + (["İndirim raporu"] if kv.izin(K(), "tutar_gor") and SUBELER(con) is None else []) \
            + (["İçe aktarma"] if kv.izin(K(), "kayit_muhasebe_yaz") else [])
        adlar = ["Yeni kayıt", "Sözleşmeler", "Öğrenci kartı", "Kayıt yenileme"] \
            + (["Fatura listesi"] if kv.izin(K(), "kayit_muhasebe_yaz") or kv.izin(K(), "tutar_gor") else []) + ["Diğer"]
        for _a in ("sk_kayit|zorla", "kayit_sekme"):
            if st.session_state.get(_a) in KAYIT_DIGER:
                st.session_state["kayit_diger"] = st.session_state[_a]
                st.session_state[_a] = "Diğer"
        T = dict(zip(adlar, sekmeler(adlar, "sk_kayit", ilk)))
        if "Fatura listesi" in T:
            with T["Fatura listesi"]:
                _fatura_listesi_bolumu(con)
        with T["Diğer"]:
            if st.session_state.get("kayit_diger") not in diger:
                st.session_state["kayit_diger"] = diger[0]
            alt = st.radio("Bölüm", diger, horizontal=True, key="kayit_diger", label_visibility="collapsed")
            if alt == "Görüşmeler":
                _gorusmeler(con)
            elif alt == "İndirim raporu":
                _indirim_raporu(con)
            else:
                _ice_aktarma_bolumu(con)
        t1, tk, t2, t3 = T["Sözleşmeler"], T["Öğrenci kartı"], T["Yeni kayıt"], T["Kayıt yenileme"]
        with t1:
            acil = st.session_state.get("acilacak_sozlesme")
            if acil and con.execute("SELECT 1 FROM sozlesmeler WHERE id = ?", [acil]).fetchone():
                c1, c2 = st.columns([5, 1])
                c1.caption("Açık sözleşme:")
                if c2.button("Kapat", key="acil_kapat"):
                    _liste_secildi(); st.rerun()
                _sozlesme_ayrintisi(con, int(acil))
                st.divider()
            _sozlesme_listesi(con)
        with tk:
            _ogrenci_karti(con)
        with t2:
            _yeni_kayit_sonrasi(con)
            _sozlesme_formu(con)
        with t3:
            import yenileme_takip_sayfa
            if st.radio("Görünüm", yenileme_takip_sayfa.GORUNUM, horizontal=True, key="yn_gorunum", label_visibility="collapsed") == yenileme_takip_sayfa.GORUNUM[0]:
                _yenileme(con)
            else:
                yenileme_takip_sayfa.bolum(con)
    finally:
        con.close()


def _gorusmeler(con):
    import altair as alt
    kisit = SUBELER(con)
    donemler = sorted({r[0] for r in con.execute("SELECT DISTINCT donem FROM gorusmeler")} | {kv.donem_bugun(), kv.donem_bugun() + 1}, reverse=True)
    c = st.columns([1, 3])
    donem = donem_kutusu("gr_donem", donemler, c[0], varsayilan=kv.donem_bugun() + (date.today().month >= 10))
    c[1].caption("Arayan ya da ziyaret eden adayların kaydı.",
                 help="Kayıt olan aday, aynı adla öğrenci kaydı açılınca kendiliğinden “kayda dönüşmüş” sayılır. Huni yalnız yeni öğrencileri sayar; "
                      "kayıt yenilemeleri hariçtir.")
    h = kr.kayit_hunisi(con, donem, kisit)
    o = h["oranlar"]
    yz = lambda v: "–" if v is None else f"%{v:g}".replace(".", ",")
    ozet(list(h["asamalar"]) + [("Görüşmeden kayda", yz(o["gorusmeden_kayda"])
                                 + (f" (ort. {h['ort_gun']:g} gün)".replace(".", ",") if h["ort_gun"] is not None else ""))])
    st.caption(f"Ön kayıttan kesin kayda: {yz(o['on_kayittan_kesine'])} · Kesin kayıttan ayrılan: {yz(o['ayrilma'])} · "
               f"Henüz sonuçlanmamış görüşme: {h['bekleyen']}",
               help="Görüşmeden kayda: görüşülen adaylardan sözleşmesi açılanların oranı ve görüşmeden sözleşmeye geçen ortalama gün.")
    if h["kaynaklar"] and set(h["kaynaklar"]) != {"Belirtilmedi"}:
        kd = pd.DataFrame([{"Kaynak": a, "Görüşme": g, "Kayıt": k_} for a, (g, k_) in h["kaynaklar"].items()])
        st.altair_chart(alt.Chart(kd.melt("Kaynak", var_name="Tür", value_name="Sayı")).mark_bar().encode(
            y=alt.Y("Kaynak:N", sort="-x", title=None), x=alt.X("Sayı:Q", title=None, axis=alt.Axis(tickMinStep=1, format="d")), yOffset="Tür:N",
            color=alt.Color("Tür:N", scale=alt.Scale(range=["#9db4cc", __import__("tema").seri("#1f4e79")]), legend=alt.Legend(orient="bottom", title=None)))
            .properties(height=max(120, 34 * len(kd))), width="stretch")
    if kv.izin(K(), "kayit_yaz"):
        with st.expander("➕ Yeni görüşme", expanded=not h["asamalar"][0][1]):
            subeler = [s for s in con.execute("SELECT id, ad FROM subeler WHERE aktif = 1 ORDER BY ad").fetchall() if kisit is None or s["id"] in kisit]
            c = st.columns(3)
            tarih = c[0].date_input("Görüşme tarihi", value=date.today(), format="DD.MM.YYYY", key="gr_tarih" + G())
            sube = c[1].selectbox("Şube", [s["id"] for s in subeler], format_func=lambda i: next(s["ad"] for s in subeler if s["id"] == i),
                                  key="gr_sube") if subeler else None
            sinif = c[2].selectbox("İlgilendiği sınıf", [""] + ks.SINIFLAR, key="gr_sinif" + G())
            c = st.columns(2)
            oad = c[0].text_input("Aday öğrencinin adı soyadı", key="gr_oad" + G())
            vad = c[1].text_input("Velinin adı soyadı", key="gr_vad" + G())
            c = st.columns(2)
            tel = c[0].text_input("Telefon", key="gr_tel" + G())
            ep = c[1].text_input("E-posta", key="gr_ep" + G())
            c = st.columns(2)
            kaynak = c[0].selectbox("Okulu nereden duydu?", [""] + kr.KAYNAKLAR, key="gr_kaynak" + G())
            drm = c[1].selectbox("Durum", list(kr.GORUSME_DURUMLARI), format_func=kr.GORUSME_DURUMLARI.get, key="gr_durum" + G())
            notlar = st.text_area("Not", key="gr_not" + G(), height=70, placeholder="Görüşmede konuşulanlar, aranacak tarih …")
            st.caption(NOT_UYARISI)
            st.caption("Kişisel veridir: yalnız görüşme takibi için gereken bilgiyi yazın. Saklama süresi dolunca anonimleştirilir.")
            aydinlatma = st.checkbox("Veliye kısa aydınlatma yapıldı: bilgileri yalnız kayıt görüşmesini takip etmek için saklıyoruz; kayıt olmazsa "
                                     "saklama süresi sonunda silinir; dilediğinde silinmesini isteyebilir.", key="gr_ayd" + G(),
                                     help="KVKK md. 10: kişisel veri toplanırken ilgili kişi bilgilendirilir. Telefonla görüşmede de söylenir.")
            if st.button("Görüşmeyi kaydet", type="primary", key="gr_kaydet", disabled=not aydinlatma and bool(tel or ep)):
                if dene(kr.gorusme_kaydet, con, K(), {"tarih": tarih, "sube_id": sube, "donem": donem, "ogrenci_ad": oad, "veli_ad": vad, "telefon": tel,
                                                     "eposta": ep, "sinif": sinif or None, "kaynak": kaynak or None, "durum": drm, "notlar": notlar,
                                                     "aydinlatma": aydinlatma},
                        basari="Görüşme kaydedildi.", kayit_gunu=tarih)[0]:
                    yenile()
    gl = kr.gorusmeler(con, donem, kisit)
    if not gl:
        st.info("Bu dönem için görüşme kaydı yok.")
        return
    erisim_yaz(con, "görüşme listesi", f"liste görüşmeler {donem}")
    df = pd.DataFrame(gl)
    secim = st.dataframe(df.assign(tarih=df["tarih"].map(kb.tr_tarih), durum=df["durum"].map(kr.GORUSME_DURUMLARI))[
        ["tarih", "ogrenci_ad", "veli_ad", "telefon", "sinif", "sube", "kaynak", "durum"]].rename(columns={
            "tarih": "Tarih", "ogrenci_ad": "Aday öğrenci", "veli_ad": "Veli", "telefon": "Telefon", "sinif": "Sınıf", "sube": "Şube",
            "kaynak": "Kaynak", "durum": "Durum"}), hide_index=True, width="stretch", height=300, on_select="rerun", selection_mode="single-row",
        key=f"gr_tablo|{donem}" + G())
    if secim.selection.rows and kv.izin(K(), "kayit_yaz"):
        g = gl[secim.selection.rows[0]]
        with st.container(border=True):
            st.markdown(f"**{g['ogrenci_ad'] or '–'}** · {g['veli_ad'] or '–'} · {g['telefon'] or ''}")
            c = st.columns([1, 3])
            yd = c[0].selectbox("Durum", list(kr.GORUSME_DURUMLARI), index=list(kr.GORUSME_DURUMLARI).index(g["durum"]),
                                format_func=kr.GORUSME_DURUMLARI.get, key=f"gr_d|{g['id']}")
            yn = c[1].text_input("Not", value=g["notlar"] or "", key=f"gr_n|{g['id']}" + G())
            k1, k2 = st.columns(2)
            if k1.button("Güncelle", key=f"gr_g|{g['id']}", width="stretch"):
                if dene(kr.gorusme_kaydet, con, K(), {**g, "durum": yd, "notlar": yn}, g["id"], basari="Görüşme güncellendi.")[0]:
                    yenile()
            if k2.button("➕ Kayda dönüştür (Yeni kayıt formunu doldur)", key=f"gr_kayit|{g['id']}", type="primary", width="stretch"):
                n = f"~{st.session_state.get('kayit_kusak', 0) + 1}"
                ad_ = lambda x: x or ""
                st.session_state.pop("duzenlenen_sozlesme", None); st.session_state.pop("degistirilen_sozlesme", None)
                st.session_state.update({"sf_o_ad" + n: ad_(g["ogrenci_ad"]), "sf_v_ad" + n: ad_(g["veli_ad"]), "sf_v_cep" + n: g["telefon"] or "",
                                         "sf_v_eposta" + n: g["eposta"] or ""})
                if g["sube_id"]:
                    st.session_state["sf_sube|yeni" + n] = g["sube_id"]
                st.session_state["sf_donem|yeni" + n] = int(g["donem"])
                if g["sinif"] in ks.SINIFLAR:
                    st.session_state["sf_sinif|yeni" + n] = g["sinif"]
                git("kayit", "Yeni kayıt")


def _liste_secildi():
    st.session_state.pop("acilacak_sozlesme", None)
    st.session_state.pop("onaylanan_sozlesme", None)


def _sozlesme_acik_kalsin(sid, onaylandi=False):
    st.session_state["acilacak_sozlesme"] = sid
    if onaylandi:
        st.session_state["onaylanan_sozlesme"] = sid
        st.session_state["onay_kaydir"] = True


def _onay_karti(con, s):
    sid = s["id"]
    if st.session_state.get("onaylanan_sozlesme") != sid or s["durum"] != "onayli":
        return
    st.html('<div id="onay-karti"></div>')
    if st.session_state.pop("onay_kaydir", False):
        import time
        st.html(f"<script>/* {time.time()} */ setTimeout(function () {{ var k = document.getElementById('onay-karti'); if (!k) return; "
                "var m = k.closest('[data-testid=\"stMain\"]') || document.scrollingElement; m.scrollTop = Math.max(0, "
                "k.getBoundingClientRect().top - m.getBoundingClientRect().top + m.scrollTop - 90); }, 450);</script>", unsafe_allow_javascript=True)
    st.success(f"Sözleşme onaylandı: {s['no']} · {arayuz.md_kacis(s['ogrenci']['ad'])}. Veli {kv.tl(s['toplam'])} TL borçlandırıldı.")
    c = st.columns(3)
    ad = f"Sozlesme_{s['no']}"
    ok = kb.sozlesme_basilir(con, K(), sid)
    if ok:
        ok, bl = dene(kb.sozlesme_belgesi, con, K(), sid, yazma=False)
    else:
        c[0].caption(kb.BASAMAZ)
    if ok:
        c[0].download_button("🖨️ Yazdır", lambda: kb.html_yap(bl, ad).encode("utf-8"), file_name=f"{ad}.html",
                             mime="text/html", key=f"onk_y|{sid}", width="stretch",
                             help="İndirilen sayfa tarayıcıda açılır; üstündeki düğmeyle yazdırılır. Word dosyası aşağıda, “Belgeler”dedir.")
    if kv.izin(K(), "tahsilat_yaz") and gidilebilir("tahsilat") and c[1].button("💳 Peşinat al", key=f"onk_t|{sid}", width="stretch"):
        st.session_state.pop("onaylanan_sozlesme", None)
        git("tahsilat", "Tahsilat gir", th_soz=sid)


def _sozlesme_listesi(con):
    c4, c1 = st.columns([3, 1])
    donemler = [r[0] for r in con.execute("SELECT DISTINCT donem FROM sozlesmeler ORDER BY donem DESC")] or [kv.donem_bugun()]
    ara = c4.text_input("Öğrenci, veli ya da sözleşme no ara", key="sl_ara")
    donem = donem_kutusu("sl_donem", donemler, c1, tasi=True)
    kisit = SUBELER(con)
    subeler = [s for s in con.execute("SELECT id, ad FROM subeler ORDER BY ad").fetchall() if kisit is None or s["id"] in kisit]
    with diger_suzgecler("sl_sube", "sl_durum", "sl_imzasiz"):
        c2, c3 = st.columns(2)
        sube = c2.selectbox("Şube", [None] + [s["id"] for s in subeler], key="sl_sube",
                            format_func=lambda i: "Hepsi" if i is None else next(s["ad"] for s in subeler if s["id"] == i))
        drm = c3.selectbox("Durum", [None] + list(ks.DURUMLAR), format_func=lambda d: "Hepsi" if d is None else ks.DURUMLAR[d], key="sl_durum")
        yalniz_imzasiz = st.checkbox("Yalnız imzalı nüshası yüklenmemiş onaylı sözleşmeler", key="sl_imzasiz")
    df = pd.read_sql_query(
        "SELECT s.id, s.no, s.durum, s.sinif, s.sube_id, su.ad AS sube, o.ad AS ogrenci, v.ad AS veli, s.tarih, "
        "(SELECT COALESCE(SUM(net), 0) FROM sozlesme_kalem WHERE sozlesme_id = s.id) AS tutar, s.tur_bekliyor "
        "FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id "
        "JOIN subeler su ON su.id = s.sube_id WHERE s.donem = ? ORDER BY s.id DESC", con, params=[donem])
    if sube:
        df = df[df["sube"] == next(s["ad"] for s in subeler if s["id"] == sube)]
    if kisit is not None:
        df = df[df["sube_id"].isin(kisit)]
    df = df.drop(columns=["sube_id"])
    if drm:
        df = df[df["durum"] == drm]
    if ara.strip():
        a = ks.arama(ara)
        df = df[[a in ks.arama(f"{r.ogrenci} {r.veli} {r.no or ''}") for r in df.itertuples()]]
    if df.empty:
        bos_durum("Bu seçimde sözleşme yok." + (" Geçmiş kayıtlar “İçe aktarma” sekmesinden alınır." if kv.izin(K(), "kayit_muhasebe_yaz") else ""),
                  "➕ Yeni kayıt", "kayit", "Yeni kayıt", izin="kayit_yaz", anahtar="bos_sl_kayit",
                  yoksa="Bu seçimde sözleşme yok. “Yeni kayıt” sekmesinden ekleyebilirsiniz.")
        return
    odenen = {r[0]: r[1] for r in con.execute(
        "SELECT t.sozlesme_id, SUM(e.tutar) FROM esleme e JOIN taksitler t ON t.id = e.taksit_id JOIN hareketler h ON h.id = e.hareket_id "
        "WHERE h.iptal = 0 GROUP BY 1")}
    df["odenen"] = df["id"].map(lambda i: odenen.get(i, 0))
    acik = {r[0]: r[1] for r in con.execute(
        "SELECT t.sozlesme_id, SUM(t.tutar - COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id "
        "WHERE e.taksit_id = t.id AND h.iptal = 0), 0)) FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id "
        "WHERE t.iptal = 0 AND s.durum = 'ayrildi' GROUP BY 1")}
    df["kalan"] = [t - o if d == "onayli" else max(0, int(acik.get(i, 0) or 0)) if d == "ayrildi" else 0
                   for i, t, o, d in zip(df["id"], df["tutar"], df["odenen"], df["durum"])]
    if not kv.izin(K(), "odeme_gor"):
        df = df.drop(columns=["odenen", "kalan"])
    imzali = ks.imzali_nusha_var(con)
    df["imzali"] = df["id"].map(lambda i: "✓" if i in imzali else "–")
    if yalniz_imzasiz:
        df = df[(df["imzali"] == "–") & (df["durum"] == "onayli")]
        if df.empty:
            st.success("Bütün onaylı sözleşmelerin imzalı nüshası arşivde.")
            return
    onayli = df[df["durum"] == "onayli"]
    if kv.izin(K(), "tutar_gor"):
        ozet([("Onaylı sözleşme", len(onayli)), ("Sözleşme tutarı", kv.tl(onayli["tutar"].sum(), False)),
              ("Tahsil edilen", kv.tl(onayli["odenen"].sum(), False)), ("Kalan", kv.tl(onayli["kalan"].sum(), False) + " TL")])
    else:
        ozet([("Onaylı sözleşme", len(onayli)), ("Taslak sözleşme", int((df["durum"] == "taslak").sum()))])
    if len(subeler) <= 1:
        df = df.drop(columns=["sube"])
    _bekler = df["tur_bekliyor"].notna()
    df = df.assign(tutar=df["tutar"].where(~_bekler)).drop(columns=["tur_bekliyor"])
    goster, cc = tl_sutun(df.assign(durum=[ks.DURUMLAR[d_] + (" (indirim seçimi bekliyor)" if b_ else "") for d_, b_ in zip(df["durum"], _bekler)], tarih=df["tarih"].map(kb.tr_tarih)).rename(columns={
        "no": "Sözleşme No", "durum": "Durum", "sinif": "Sınıf", "sube": "Şube", "ogrenci": "Öğrenci", "veli": "Veli", "tarih": "Kayıt Tarihi",
        "tutar": "Tutar", "odenen": "Ödenen", "kalan": "Kalan", "imzali": "İmzalı nüsha"}), ["Tutar", "Ödenen", "Kalan"])
    sira = sutun_kipi("sl_sutun_kipi", [c for c in goster.columns if c != "id"], ["Öğrenci", "Tutar", "Kalan", "Durum", "Sözleşme No"],
                      ["Ödenen", "Sınıf", "Veli", "Kayıt Tarihi"])
    secim = st.dataframe(goster.drop(columns=["id"]), hide_index=True, width="stretch", height=min(330, 38 + 35 * len(goster)), on_select=_liste_secildi,
                         selection_mode="single-row", key=f"sl_tablo|{donem}|{sube}|{drm}|{ara}" + G(), column_config=sabitle(cc, "Öğrenci"), column_order=sira)
    k1, k2 = st.columns([4, 1])
    k1.caption("Ayrıntı, belgeler ve işlemler için bir sözleşmenin satırına tıklayın.")
    if kv.izin(K(), "tutar_gor"):
        k2.download_button("⬇️ Excel", ka.tutarli_xlsx_gec(K(), {"Sözleşmeler": goster.drop(columns=["id"])}), file_name=f"sozlesmeler_{donem}.xlsx",
                           mime=XLSX, key="sl_excel", on_click=_indirildi, args=("sözleşme listesi",), width="stretch")
    if secim.selection.rows and secim.selection.rows[0] < len(df) and not st.session_state.get("acilacak_sozlesme"):
        _sozlesme_ayrintisi(con, int(df.iloc[secim.selection.rows[0]]["id"]))
    _toplu_sozlesme(con, df, donem)


def _toplu_sozlesme(con, df, donem):
    import toplu_belge as tb
    uret = {"Sözleşme (tamamı)": lambda con_, sid_: kb.sozlesme_belgesi(con_, K(), sid_), "Ödeme planı": kb.odeme_plani_bloklari, "Senetler": kb.senet_bloklari}
    sec = [(int(r.id), f"{r.no or 'taslak'} · {r.ogrenci} · {r.veli}") for r in df.itertuples()]
    tb.bolum("🖨️ Toplu yazdırma (seçilen sözleşmeler tek dosyada)", "tsz", sec,
             lambda sid: uret[st.session_state.get("tsz_tur") or "Sözleşme (tamamı)"](con, sid), f"Sozlesme_belgeleri_toplu_{donem}",
             aciklama="Listedeki (süzgeçteki) sözleşmelerden seçtiklerinizin belgesi tek Word dosyasında ya da tek yazdırılacak sayfada; "
                      f"her biri yeni sayfadan başlar. En çok {tb.SINIR} belge.",
             erisim=lambda: _erisim_cb("toplu dışa aktarım: sözleşme belgeleri", "liste", True),
             ust=lambda: st.radio("Belge", list(uret), horizontal=True, key="tsz_tur"))


def _sozlesme_ayrintisi(con, sid):
    s = ks.sozlesme_ozeti(con, sid)
    kisit = SUBELER(con)
    if kisit is not None and s["sube_id"] not in kisit:
        st.session_state.pop("acilacak_sozlesme", None)
        st.error("Bu sözleşme yetkili olduğunuz şubelerde kayıtlı değil.")
        return
    erisim_yaz(con, "sözleşme ayrıntısı", f"sözleşme #{sid}")
    _son_ekle(con, "sozlesme", sid)
    with st.container(border=True):
        _onay_karti(con, s)
        od = ks.odenen(con, sid)
        kalan = s["toplam"] - od if s["durum"] == "onayli" else 0
        c1, c2, c3, c4 = st.columns([3.2, 1, 1, 1])
        c1.subheader(f"{s['no'] or 'Taslak #' + str(sid)} · {s['ogrenci']['ad']}")
        if c2.button("👤 Öğrenci kartı", key=f"kart_ac|{sid}", help="Öğrencinin bütün dönemleri, ödemeleri ve belgeleri", width="stretch"):
            git("kayit", "Öğrenci kartı", kart_ogrenci=s["ogrenci_id"])
        if kalan > 0 and kv.izin(K(), "tahsilat_yaz") and gidilebilir("tahsilat") and \
                c3.button("💳 Tahsilat gir", key=f"th_ac|{sid}", width="stretch"):
            git("tahsilat", "Tahsilat gir", th_soz=sid)
        if s["durum"] != "taslak" and gidilebilir("cari") and c4.button("📒 Veli ekstresi", key=f"ek_ac|{sid}", width="stretch"):
            git("cari", "Cari ekstresi", ce_cari=ks.veli_carisi(con, s["sube"]["sirket_id"], s["veli_id"]))
        c = st.columns(6)
        c[0].metric("Durum", ks.DURUMLAR[s["durum"]]); c[1].metric("İlan edilen (TL)", kv.tl(s["ilan_toplam"], False))
        odeme_gorur = kv.izin(K(), "odeme_gor")
        c[2].metric("Ödenecek (TL)", "–" if s["tur_bekliyor"] else kv.tl(s["toplam"], False))
        if odeme_gorur:
            c[3].metric("Ödenen (TL)", kv.tl(od, False))
            c[4].metric("Kalan (TL)", kv.tl(kalan, False))
        c[5].metric("İndirim (burs hariç)" if s["burs_oran"] else "İndirim", "–" if s["tur_bekliyor"] else f"%{s['indirim_orani']:g}".replace(".", ","))
        _mk = arayuz.md_kacis
        st.caption(f"Veli: **{_mk(s['veli']['ad'])}** · {_mk(s['veli']['cep'] or 'telefon yok')} · Şube: {_mk(s['sube']['ad'])} · Sınıf: {_mk(s['sinif'])} · "
                   f"Kayıt: {kb.tr_tarih(s['tarih'])} · Açan: {_mk(s['olusturan'] or '–')}"
                   + (f" · Onaylayan: {_mk(s['onaylayan'])}" if s["onaylayan"] else "")
                   + (f" · Onay notu: {_mk(s['onay_notu'])}" if s["onay_notu"] else "")
                   + "".join(f" · {_mk(a_)} şubesinden nakil ({kb.tr_tarih(t_)})" for a_, _, t_ in ks.nakil_gecmisi(con, s["no"])))
        if s["indirimler"] or s["burs_oran"] or s["ucretsiz_neden"]:
            st.caption(("Seçilen indirimler: " if s["tur_bekliyor"] else "Uygulanan indirimler: ") + " · ".join(
                [indirim_etiketi(i) for i in s["indirimler"]]
                + ([f"Burs %{s['burs_oran']:g}".replace(".", ",") + ("" if s["burs_uygulanan"] or s["ucretsiz_neden"] or s["tur_bekliyor"] else " (uygulanmadı)")] if s["burs_oran"] else [])
                + ([ks.ucretsiz_neden_yazisi(con, K(), sid, s["ucretsiz_neden"])] if s["ucretsiz_neden"] else []))
                + (f" – {_mk(s['burs_notu'])}" if s["burs_notu"] else ""))
        if s["fiyat_notu"]:
            st.info("Ücrete ilişkin açıklama (sözleşmede görünür): " + s["fiyat_notu"])
        if s["tur_bekliyor"] and s["durum"] == "taslak":
            st.warning("Tutar ve ödeme planı hesaplanmadı. " + ks.cesit_hatasi([i["ad"] for i in s["indirimler"] if not i.get("cesit")])
                       + " Seçim yapılınca bu taslak kendiliğinden hesaplanır; o zamana kadar onaylanmaz ve belgesi basılmaz.")
        if s["durum"] == "taslak" and s.get("red_neden"):
            st.warning(f"↩️ Geri çevrildi ({s['reddeden']}, {kb.tr_tarih(s['red_zaman'] or '')}): {s['red_neden']}  \n"
                       "Taslağı düzenleyip yeniden kaydedince onay listesine döner.")
        sol, sag = st.columns([1, 1])
        sol.markdown("**Ücret kalemleri**")
        if not s["kalemler"]:
            sol.caption("Bu sözleşmede ücret kalemi yok. Yanlış açıldıysa “İşlemler” sekmesinden iptal edilir.")
        else:
            kdf = pd.DataFrame(s["kalemler"])
            kdf = kdf[(kdf["ilan"] > 0) | (kdf["net"] > 0)]
            ks_ = ["ad", "ilan"] + (["belirlenen"] if (kdf["belirlenen"] != kdf["ilan"]).any() else []) + \
                (["indirim"] if (kdf["indirim"] != 0).any() else []) + ["net"]
            kl, cc = tl_sutun(kdf.assign(ad=kdf["ad"].str.replace(" Ücreti", "", regex=False).str.replace(" (Ders Kitabı Hariç)", "", regex=False))[ks_]
                              .rename(columns={"ad": "Kalem", "ilan": "İlan", "belirlenen": "Belirlenen", "indirim": "İndirim", "net": "Ödenecek"}),
                              ["İlan", "Belirlenen", "İndirim", "Ödenecek"])
            if s["tur_bekliyor"]:
                kl = kl.drop(columns=[x for x in ("İndirim", "Ödenecek") if x in kl])
            sol.dataframe(kl, hide_index=True, width="stretch", column_config=cc)
        td = km.taksit_durumu(con, sozlesme_id=sid) if s["durum"] in ("onayli", "ayrildi") else pd.DataFrame(s["taksitler"]).assign(odenen=0, kalan=0, gecikme=0)
        sag.markdown("**Ödeme planı**")
        if len(td):
            tg, cc2 = tl_sutun(td.assign(arac=td["arac"].map(kv.ARACLAR),
                                         sira=td["sira"].map(lambda n: sira_adi(n) if int(n) == 0 or int(n) >= ks.AYRILIS_BAKIYESI_SIRA else str(int(n))),
                                         vade=td["vade"].map(kb.tr_tarih))
                               [["sira", "vade", "tutar", "arac"] + (["odenen", "kalan"] + (["gecikme"] if (td["gecikme"] > 0).any() else []) if odeme_gorur else [])].rename(columns={
                "sira": "Sıra", "vade": "Vade", "tutar": "Tutar", "arac": "Araç", "odenen": "Ödenen", "kalan": "Kalan", "gecikme": "Gecikme (gün)"}),
                ["Tutar", "Ödenen", "Kalan"])
            sag.dataframe(tg, hide_index=True, width="stretch", column_config=cc2)
        else:
            sag.caption("İndirim seçimi yapılınca kurulur." if s["tur_bekliyor"] else "Açık taksit yok.")
        b1, b2, b3 = st.tabs(["Belgeler", "İşlemler", "Kayıt silme / ayrılış"], key="sk_sozlesme")
        with b1:
            secenek = st.radio("Belge", ["Sözleşme (tamamı)", "Ödeme planı", "Senetler"], horizontal=True, key=f"blg|{sid}")
            ok = False
            if s["tur_bekliyor"]:
                st.caption("Belge, tutar ve ödeme planı hesaplanınca basılır.")
            elif secenek == "Sözleşme (tamamı)":
                if kb.sozlesme_basilir(con, K(), sid):
                    ok, bl = dene(kb.sozlesme_belgesi, con, K(), sid, yazma=False)
                else:
                    st.info(kb.BASAMAZ)
            else:
                ok, bl = dene({"Ödeme planı": kb.odeme_plani_bloklari, "Senetler": kb.senet_bloklari}[secenek], con, sid, yazma=False)
            if ok:
                if secenek == "Sözleşme (tamamı)":
                    for _u in kb.imza_gunu_notlari(con, s) if s["no"] else kb.aydinlatma_eksikleri(con):
                        st.warning(_u)
                belge_dugmeleri(bl, f"{secenek.split(' ')[0]}_{s['no'] or 'taslak_' + str(sid)}", f"blg|{sid}|{secenek}")
                if secenek != "Senetler" and not kb.kurum_logosu(s["sube"]["id"], s["sube"]["sirket_id"]):
                    st.caption("Belgede kurum logosu yok.",
                               help="Logoyu Kayıt ayarları › Kurum › Kurum logosu bölümünden yükleyin. Sözleşmenin sağ üst köşesinde, ödeme planı ve "
                                    "makbuzun başında çıkar.")
            st.divider()
            _belge_bolumu(con, ogrenci_id=s["ogrenci_id"], sozlesme_id=sid, anahtar=f"sz|{sid}")
        with b2:
            if s["durum"] == "taslak":
                nedenler = ks.onay_gerekli(con, sid)
                if nedenler:
                    st.warning("Bu sözleşmenin onayı için Muhasebe ya da Yönetici yetkisi gerekir: " + "; ".join(nedenler) + ".")
                c1, c2 = st.columns(2)
                if c1.button("✅ Sözleşmeyi onayla", type="primary", key=f"onay|{sid}",
                             disabled=bool(s["tur_bekliyor"]) or not kv.izin(K(), "onay" if nedenler else "sozlesme_onay")):
                    ok, no = dene(ks.sozlesme_onayla, con, K(), sid)
                    if ok:
                        _sozlesme_acik_kalsin(sid, onaylandi=True)
                        yenile()
                if c2.button("✏️ Taslağı düzenle", key=f"duz|{sid}", disabled=not kv.izin(K(), "kayit_yaz"),
                             help=None if kv.izin(K(), "kayit_yaz") else "Taslağı Ön kayıt, Kayıt, Muhasebe ya da Yönetici düzenler."):
                    st.session_state["duzenlenen_sozlesme"] = sid; st.session_state.pop("degistirilen_sozlesme", None)
                    st.session_state["kayit_ileti"] = "Taslak “Yeni kayıt” sekmesine yüklendi; değişikliği orada yapın."
                    yenile()
                if kv.izin(K(), "onay") and not s.get("red_neden"):
                    with st.expander("↩️ Taslağı geri çevir (açan kişiye nedeniyle döner)"), st.form(f"redf|{sid}" + G(), border=False, enter_to_submit=False):
                        rn = st.text_input("Neden", key=f"red|{sid}" + G(), placeholder="Örn. kardeş indirimi belgesi eksik")
                        if st.form_submit_button("Geri çevir", key=f"redb|{sid}"):
                            if dene(ks.sozlesme_reddet, con, K(), sid, rn, basari="Taslak geri çevrildi; açan kişi ana sayfasında görecek.")[0]:
                                st.session_state.pop("acilacak_sozlesme", None); yenile()
            if s["durum"] == "onayli":
                _degisiklik_bolumu(con, s)
            if s["durum"] in ("taslak", "onayli"):
                with st.expander("Sözleşmeyi iptal et (yanlış açılmış sözleşme)"), st.form(f"ipf|{sid}" + G(), border=False, enter_to_submit=False):
                    st.caption("Tahsilat yapılmış sözleşme iptal edilemez; öğrenci ayrılıyorsa “Kayıt silme / ayrılış” sekmesini kullanın.")
                    neden = st.text_input("İptal nedeni", key=f"ipn|{sid}" + G())
                    if s["durum"] == "taslak" and not kv.izin(K(), "onay"):
                        st.caption("Kendi açtığınız taslağı iptal edebilirsiniz; kayıt “İptal” olarak listede kalır." if ks.kendi_taslagi(K(), s) else
                                   "Başkasının açtığı taslağı Muhasebe ya da Yönetici iptal eder.")
                    if st.form_submit_button("Sözleşmeyi iptal et", key=f"ipt|{sid}", disabled=not (kv.izin(K(), "onay") or ks.kendi_taslagi(K(), s))):
                        if dene(ks.sozlesme_iptal, con, K(), sid, neden, basari="Sözleşme iptal edildi.")[0]:
                            _sozlesme_acik_kalsin(sid)
                            yenile()
            if s["durum"] in ("onayli", "ayrildi"):
                hedef = st.session_state.get("kayit_sayfa_tahsilat")
                if hedef is not None and s["durum"] == "onayli" and kv.izin(K(), "tahsilat_yaz"):
                    if st.button("💳 Bu sözleşme için tahsilat gir", key=f"thg|{sid}"):
                        st.session_state["th_soz"] = sid
                        st.switch_page(hedef)
                st.caption("Veliye iade Tahsilat › İade sekmesindedir.")
        with b3:
            _ayrilis(con, s)


def _degisiklik_bolumu(con, s):
    sid = s["id"]
    bd = ks.bekleyen_degisiklik(con, sid)
    if bd:
        with st.container(border=True):
            st.markdown(f"**✋ Onay bekleyen değişiklik** · öneren {arayuz.md_kacis(bd['olusturan'] or '–')} · {kb.tr_tarih(bd['zaman'])}")
            st.markdown("\n".join(f"- {arayuz.md_kacis(x)}" for x in bd["ozet"]))
            if ks.degisiklik_ucretsiz_nedeni(K(), bd):
                st.caption(f"Ücretsiz okuma nedeni: {ks.degisiklik_ucretsiz_nedeni(K(), bd)}")
            st.caption("Neden: " + arayuz.md_kacis(bd["neden"]))
            if str((bd.get("veri") or {}).get("sube_id")) != str(s["sube_id"]):
                st.info(NAKIL_ONAY_NOTU.format(tarih=kb.tr_tarih(date.today().isoformat())))
            c1, c2 = st.columns(2)
            if kv.izin(K(), "onay") and c1.button("✅ Değişikliği onayla", type="primary", key=f"dgo|{bd['id']}"):
                ok, _ = dene(ks.degisiklik_onayla, con, K(), bd["id"], bd["zaman"])
                if ok:
                    st.session_state["kayit_ileti"] = (f"Sözleşme {s['no']} değiştirildi. Güncel sözleşmeyi ve ödeme planını “Belgeler”den "
                                                       "yeniden yazdırıp veliye imzalatın.")
                    _sozlesme_acik_kalsin(sid)
                    yenile()
            if ((bd["olusturan"] == (K() or {}).get("ad")) or kv.izin(K(), "onay")) and c2.button("Öneriden vazgeç", key=f"dgv|{bd['id']}"):
                if dene(ks.degisiklik_vazgec, con, K(), bd["id"], basari="Öneriden vazgeçildi.")[0]:
                    _sozlesme_acik_kalsin(sid)
                    yenile()
            if kv.izin(K(), "onay"):
                with st.expander("↩️ Değişikliği geri çevir"), st.form(f"dgrf|{bd['id']}" + G(), border=False, enter_to_submit=False):
                    rn = st.text_input("Neden", key=f"dgr|{bd['id']}" + G())
                    if st.form_submit_button("Geri çevir", key=f"dgrb|{bd['id']}"):
                        if dene(ks.degisiklik_reddet, con, K(), bd["id"], rn, basari="Değişiklik geri çevrildi; sözleşme olduğu gibi kaldı.")[0]:
                            yenile()
    if kv.izin(K(), "kayit_yaz") and st.button("✏️ Sözleşmeyi değiştir", key=f"dg|{sid}",
                                               help="Ücret, indirim, burs, sınıf, şube, veli, kayıt tarihi ve ödeme planı değiştirilebilir. "
                                                    "Değişiklik onaydan sonra geçerli olur; ödenmiş taksitler aynen kalır."):
        st.session_state.pop("duzenlenen_sozlesme", None)
        st.session_state["degistirilen_sozlesme"] = sid
        st.session_state["kayit_ileti"] = "Sözleşme “Yeni kayıt” sekmesine yüklendi; değişikliği orada yapıp kaydedin."
        git("kayit", "Yeni kayıt")
    gecmis = [g for g in ks.degisiklik_gecmisi(con, sid) if g["durum"] != "bekliyor"]
    if gecmis:
        with st.expander(f"Değişiklik geçmişi ({len(gecmis)})"):
            for g in gecmis:
                st.markdown(f"**{kb.tr_tarih(g['karar_zaman'] or g['zaman'])}** · {ks.DEGISIKLIK_DURUMLARI.get(g['durum'], g['durum'])} · "
                            f"öneren {arayuz.md_kacis(g['olusturan'] or '–')}"
                            + (f", karar {arayuz.md_kacis(g['karar_veren'])}" if g["karar_veren"] else "") + "  \n"
                            + arayuz.md_kacis("; ".join(g["ozet"])) + "  \n:gray[Neden: " + arayuz.md_kacis(g["neden"]) + "]"
                            + (f"  \n:orange[Geri çevirme nedeni: {arayuz.md_kacis(g['red_neden'])}]" if g["red_neden"] else ""))


def _ayrilis(con, s):
    sid = s["id"]
    if s["durum"] != "onayli":
        st.caption("Ayrılış işlemi yalnız onaylı sözleşmede yapılır."
                   + (f" Bu öğrenci {kb.tr_tarih(s['ayrilis_tarihi'])} tarihinde ayrıldı{': ' + str(s['ayrilis_neden']) if kv.izin(K(), 'ayrilma_nedeni') else ''}." if s["durum"] == "ayrildi" else ""))
        return
    if not kv.izin(K(), "odeme_gor"):
        st.info("Ayrılış ve iadeyi Muhasebe ya da Yönetici işler; öğrencinin adını ve ayrılış tarihini onlara bildirin.")
        return
    c1, c2 = st.columns(2)
    tarih = c1.date_input("Ayrılış tarihi", value=date.today(), min_value=alt_sinir(con, s["sube"]["sirket_id"]), max_value=date.today(),
                          format="DD.MM.YYYY", key=f"ayt|{sid}")
    tam = c2.checkbox("Sınavla öğrenci alan resmî okulun 9. sınıfına kayıt (öğretim yılı başlamadan: tam iade)", key=f"aytam|{sid}")
    teslim = tuple(kl["kod"] for kl in s["kalemler"] if kl["kod"] in ks.TESLIMLI_KALEMLER and kl["net"]
                   and st.checkbox(f"{kl['ad']}: ürünler veliye teslim edildi (teslim edildiyse bedeli iade edilmez, edilmediyse tamamı iade edilir)",
                                   key=f"ayteslim|{sid}|{kl['kod']}"))
    h = ks.ayrilis_hesapla(con, sid, tarih, tam, teslim)
    st.caption(f"Öğretim yılı {kb.tr_tarih(h['bas'])} – {kb.tr_tarih(h['bit'])}. "
               + (f"Öğrenci {h['toplam_gun']} günün {h['gun']} gününde öğrenim görmüş sayılır." if h["basladi"]
                  else f"Öğretim yılı başlamadan ayrılış (sayılan süre {h['toplam_gun']} gün)."),
               help="Öğretim yılı tarihleri Kayıt ayarları › Parametreler'dedir. "
               + (f"Öğrenci öğretim yılı başladıktan sonra kaydolduğu için günler kayıt tarihinden ({kb.tr_tarih(h['sayim_bas'])}) sayılır. "
                  if h["sayim_bas"] > h["bas"] else "")
               + f"Yönetmelik md. 56: eğitim ücretinin %{kv.ayar_sayi(con, 'iade_kesinti', 10):g}'u"
               + (" ile öğrenim görülen günlerin bedeli" if h["basladi"] else "") + " kurumda kalır. Kitap-kırtasiye teslime göre, diğer kalemler "
                 "yararlanılan günlere göre hesaplanır (sözleşme özel hususlar md. 12).")
    hk, cc = tl_sutun(pd.DataFrame(h["kalemler"]).drop(columns=["kod"], errors="ignore").rename(columns={"ad": "Kalem", "net": "Sözleşme tutarı", "hak": "Kurumun hak ettiği"}),
                      ["Sözleşme tutarı", "Kurumun hak ettiği"])
    st.dataframe(hk, hide_index=True, width="stretch", column_config=cc)
    c = st.columns(4)
    c[0].metric("Hak edilen (TL)", kv.tl(h["hak"])); c[1].metric("Ödenen (TL)", kv.tl(h["odenen"]))
    c[2].metric("Veliye iade (TL)", kv.tl(h["iade"])); c[3].metric("Veliden alınacak (TL)", kv.tl(h["borc"]))
    if not ks.ogretim_yili_girildi(con, s["donem"]):
        st.warning("Öğretim yılının başlangıç ve bitiş günleri girilmemiş; hesap yaklaşık tarihlerle yapıldı. Ayrılışı işlemeden önce "
                   "Kayıt ayarları › Parametreler'den bu tarihleri girin.")
    if not kv.izin(K(), "onay"):
        st.info("Ayrılış ve iadeyi Muhasebe ya da Yönetici işler; öğrencinin adını ve ayrılış tarihini onlara bildirin.")
        return
    d1, d2 = st.columns([2, 1])
    neden = d1.text_input("Ayrılış nedeni", key=f"ayn|{sid}" + G(), placeholder="Örnek: Başka şehre nakil")
    ham = d2.text_input("Hak edilen tutar (daha azsa)", key=f"ayh|{sid}" + G(), placeholder=kv.tl(h["hak"]),
                        help="Boş bırakılırsa yukarıda hesaplanan tutar kullanılır. Kurum kesintiden vazgeçerse daha az tutar yazılabilir; "
                             "yönetmeliğe göre hesaplanandan fazlası yazılamaz.")
    try:
        elle = kv.kurus(ham) if ham.strip() else None
    except ValueError:
        st.error("Tutarı 12.500,00 biçiminde yazın.")
        return
    try:
        ks.ayrilis_denetle(s, h, elle, tam)
    except ks.Hata as e_:
        st.error(str(e_))
        return
    if elle is not None and elle < h["hak"]:
        r_ = ks.ayrilis_sonucu(con, sid, tarih, h, elle)
        st.caption(f"Hak edilen {kv.tl(elle)} TL yazılırsa veliye iade {kv.tl(r_['iade'])} TL, veliden alınacak {kv.tl(r_['borc'])} TL olur"
                   + (f" (KDV oranı farkı {kv.tl(r_['kdv_farki'])} TL)." if h["kdv_farki"] else "."))
    belge_dugmeleri(kb.ayrilis_pusulasi_bloklari(con, sid, tarih, tam, elle, teslim), f"Ayrilis_pusulasi_{s['no']}", f"ayp|{sid}", onizle=False)
    onay = st.checkbox(f"{s['ogrenci']['ad']} için {kb.tr_tarih(tarih.isoformat())} tarihli ayrılışı denetledim; ayrılış geri alınamaz.",
                       key=f"ayo|{sid}" + G())
    if st.button("Ayrılışı kaydet", key=f"ayu|{sid}", type="primary", disabled=not onay):
        ok, r = dene(ks.ayrilis_uygula, con, K(), sid, tarih, neden, elle, tam, teslim)
        if ok:
            st.session_state["kayit_ileti"] = (f"Ayrılış işlendi ({kb.tr_tarih(tarih.isoformat())}). Veliye iade edilecek: {kv.tl(r['iade'])} TL; veliden alınacak: {kv.tl(r['borc'])} TL. "
                                               + ("İade ödemesini Tahsilat › İade sekmesinden yapın (en geç 1 ay içinde). " if r["iade"] else "")
                                               + ("Kalan borç “ayrılış bakiyesi” taksiti olarak taksit takibine ve yaşlandırmaya girdi. " if r["borc"] else "")
                                               + (f"{r['fatura_ayi'][5:7]}/{r['fatura_ayi'][:4]} fatura listesinde {kv.tl(abs(r['fatura_farki']))} TL'lik "
                                                  f"{'iade faturası' if r['fatura_farki'] < 0 else 'son fatura'} satırı çıkar; o ayın listesini "
                                                  "“Öğrenci ve sözleşme › Fatura listesi”nden üretin." if r.get("fatura_ayi") and r.get("fatura_farki") else ""))
            _sozlesme_acik_kalsin(sid)
            yenile()


def _indirim_raporu(con):
    st.caption("Hangi indirim ve burs kaç öğrenciye, ne kadar uygulandı; kim verdi, kim onayladı?",
               help="İptal edilen sözleşmeler sayılmaz; taslaklar ayrıca belirtilir. Tutar, indirimin eğitim ücretinden düşürdüğü yıllık tutardır (KDV dahil).")
    c1, c2 = st.columns([1, 2])
    donemler = [r[0] for r in con.execute("SELECT DISTINCT donem FROM sozlesmeler ORDER BY donem DESC")] or [kv.donem_bugun()]
    donem = donem_kutusu("ir_donem", donemler, c1, tasi=True)
    with c2:
        sirket = sirket_sec(con, "ir_sirket")
    satirlar = ks.indirim_raporu(con, sirket, donem) if sirket else []
    if not satirlar:
        st.info("Bu dönemde indirim uygulanmış sözleşme yok.")
        return
    df = pd.DataFrame(satirlar)
    ozet = df.groupby(["kalem_id", "kalem", "tur", "oran"], as_index=False).agg(ogrenci=("sozlesme_id", "nunique"), tutar=("tutar", "sum"),
                                                                                kural=("kural", "first"))
    ozet = ozet.sort_values("tutar", ascending=False)
    egitim = int(df.drop_duplicates("sozlesme_id")["egitim"].sum())
    st.markdown(f"İndirim uygulanan öğrenci **{df['sozlesme_id'].nunique()}** · Toplam indirim **{kv.tl(int(df['tutar'].sum()), False)} TL** · "
                "Bu öğrencilerin eğitim ücretine oranı **" + f"%{(df['tutar'].sum() / egitim * 100 if egitim else 0):.1f}".replace(".", ",") + "**")
    og, cc = tl_sutun(ozet.assign(tur=ozet["tur"].map({**ks.INDIRIM_TUR_ADLARI, "burs": "Burs"}), kural=ozet["kural"].fillna("–")).rename(columns={
        "kalem": "İndirim", "tur": "Türü", "oran": "Oran %", "ogrenci": "Öğrenci", "tutar": "Toplam indirim", "kural": "Kime, niçin uygulanır"})
        [["İndirim", "Türü", "Oran %", "Öğrenci", "Toplam indirim", "Kime, niçin uygulanır"]], ["Toplam indirim"])
    st.dataframe(og, hide_index=True, width="stretch", column_config={**cc, "Oran %": st.column_config.NumberColumn(format="localized")})
    kalem = st.selectbox("Öğrenci listesi", [None] + list(dict.fromkeys(ozet["kalem_id"])), key="ir_kalem",
                         format_func=lambda i: "Bütün indirimler" if i is None else ozet.drop_duplicates("kalem_id").set_index("kalem_id").loc[i, "kalem"])
    ay = df if kalem is None else df[df["kalem_id"] == kalem]
    ag, cc2 = tl_sutun(ay.assign(durum=ay["durum"].map(ks.DURUMLAR), no=ay["no"].fillna("taslak")).rename(columns={
        "kalem": "İndirim", "oran": "Oran %", "ogrenci": "Öğrenci", "veli": "Veli", "sinif": "Sınıf", "sube": "Şube", "no": "Sözleşme No",
        "durum": "Durum", "egitim": "Eğitim ücreti", "tutar": "İndirim tutarı", "veren": "Veren (hazırlayan)", "onaylayan": "Onaylayan"})
        [["İndirim", "Oran %", "Öğrenci", "Veli", "Şube", "Sınıf", "Sözleşme No", "Durum", "Eğitim ücreti", "İndirim tutarı", "Veren (hazırlayan)", "Onaylayan"]],
        ["Eğitim ücreti", "İndirim tutarı"])
    st.dataframe(ag, hide_index=True, width="stretch", height=340, column_config={**cc2, "Oran %": st.column_config.NumberColumn(format="localized")})
    st.download_button("⬇️ Raporu Excel olarak indir", ka.xlsx_gec({"Özet": og, "Öğrenci listesi": ag}), file_name=f"indirim_raporu_{donem}.xlsx", on_click=_indirildi, args=("indirim raporu (öğrenci listesi)",),
                       mime=XLSX, key="ir_excel")


def adres_girisi(etiket, mevcut, anahtar, disabled=False, ipucu=None):
    import adres as adr
    il0, ilce0, yer0, acik0 = adr.coz(mevcut or "")
    st.markdown(f"**{etiket}**")
    if mevcut and not (il0 and yer0):
        st.caption(f"Kayıtlı adres: {mevcut} – listeden seçerek düzeltebilirsiniz.")
    c = st.columns(2)
    iller = adr.iller()
    il = c[0].selectbox("İl", iller, index=iller.index(il0) if il0 in iller else None, placeholder="İl seçin", disabled=disabled,
                        key=anahtar + "_il")
    ilceler = adr.ilceler(il)
    ilce = c[1].selectbox("İlçe", ilceler, index=ilceler.index(ilce0) if (il == il0 and ilce0 in ilceler) else None,
                          placeholder="İlçe seçin" if il else "Önce il seçin", disabled=disabled or not il, key=f"{anahtar}_ilce|{il}")
    yerler = [y for y, _ in adr.yerler(il, ilce)]
    yer = st.selectbox("Mahalle / köy", yerler, index=yerler.index(yer0) if (il == il0 and ilce == ilce0 and yer0 in yerler) else None,
                         placeholder="Mahalle ya da köy seçin (yazarak arayın)" if ilce else "Önce ilçe seçin", disabled=disabled or not ilce,
                         key=f"{anahtar}_yer|{il}|{ilce}")
    acik = st.text_input("Cadde / sokak, bina ve kapı no, daire", acik0 if il0 else "", disabled=disabled, key=anahtar + "_acik",
                         placeholder="Örn. Alemdağ Cad. No:5 D:3", help=ipucu)
    if mevcut and (il, ilce, yer) == (il0, ilce0, yer0) and (acik or "").strip() == ((acik0 if il0 else "") or "").strip():
        return mevcut, []
    eksik = adr.eksik(il, ilce, yer, acik)
    if not (il or ilce or yer or (acik or "").strip()):
        return (mevcut or ""), []
    metin = adr.birlestir(il, ilce, yer, acik)
    if metin:
        st.caption(f"📍 {metin}")
    elif eksik:
        st.caption("Adres eksik: " + ", ".join(eksik) + ".")
    return metin, eksik


def _adres_eksik_uyarisi(eksikler):
    dolu = {a: e for a, e in eksikler.items() if e}
    if dolu:
        st.error("Adres tamamlanmadı – " + "; ".join(f"{a}: {', '.join(e)}" for a, e in dolu.items())
                 + ". İl, ilçe ve mahalle / köy listeden seçilir; cadde, sokak ve kapı numarası yazılır.")
    return bool(dolu)


def _kisi_sec(con, tablo, etiket, anahtar):
    kisit = SUBELER(con)
    if kisit is None:
        satirlar = con.execute(f"SELECT id, ad, tckn FROM {tablo} ORDER BY ad").fetchall()
    elif tablo == "veliler":
        _vs = ks.veli_subeleri(con)
        satirlar = [r for r in con.execute("SELECT id, ad, tckn FROM veliler ORDER BY ad").fetchall()
                    if not ks._sube_disinda(kisit, _vs.get(r["id"], set()))]
    else:
        alan = "ogrenci_id" if tablo == "ogrenciler" else "veli_id"
        _vs = ks.veli_subeleri(con)
        satirlar = con.execute(
            f"SELECT t.id, t.ad, t.tckn, t.veli_id FROM {tablo} t WHERE NOT EXISTS (SELECT 1 FROM sozlesmeler s WHERE s.{alan} = t.id) "
            f"OR EXISTS (SELECT 1 FROM sozlesmeler s WHERE s.{alan} = t.id AND s.sube_id IN ({','.join('?' * len(kisit)) or 'NULL'})) "
            "ORDER BY t.ad", list(kisit)).fetchall()
        satirlar = [r for r in satirlar if not ks._sube_disinda(kisit, _vs.get(r["veli_id"], set()))]
    adlar = {r["id"]: f"{r['ad']}" + (f" · …{r['tckn'][-4:]}" if r["tckn"] else "") for r in satirlar}
    secenek = [None, *adlar]
    if st.session_state.get(anahtar) not in secenek:
        st.session_state.pop(anahtar, None)
    return st.selectbox(etiket, secenek, key=anahtar, format_func=lambda i: "+ Yeni" if i is None else adlar.get(i, "–"))


def _degisiklik_plani(con, s, eng, toplam, B, veri, surum=None):
    sid, kilitli = s["id"], eng["kilitli_taksitler"]
    acik = [t for t in s["taksitler"] if not t["iptal"] and t["sira"] < 900]
    odenmis = [t for t in acik if t["id"] in kilitli]
    odenmemis = [t for t in acik if t["id"] not in kilitli]
    kalan = toplam - sum(t["tutar"] for t in odenmis)
    if odenmis:
        st.markdown("**Ödemesi alınmış taksitler** (değişmez)")
        _od, _cc = tl_sutun(pd.DataFrame([{"Vade": kb.tr_tarih(t["vade"]), "Tutar": t["tutar"], "Ödenen": kilitli[t["id"]],
                                            "Araç": kv.ARACLAR.get(t["arac"], t["arac"])} for t in odenmis]), ["Tutar", "Ödenen"])
        st.dataframe(_od, hide_index=True, width="stretch", column_config=_cc)
    st.markdown(f"**Kalan ödeme planı** – satırların toplamı **{kv.tl(kalan)} TL** olmalı (yeni sözleşme tutarı {kv.tl(toplam)} TL"
                + (f" − ödenmiş taksitler {kv.tl(toplam - kalan)} TL" if odenmis else "") + ").")
    araclar = list(kv.ARACLAR)
    with st.expander("Kalan tutarı eşit taksitlere yeniden böl"):
        c = st.columns(3)
        n = c[0].number_input("Taksit sayısı", 1, 60, max(len(odenmemis), 1), key="sfd_n" + B)
        _ilk0 = next((date.fromisoformat(str(t["vade"])[:10]) for t in odenmemis), ks.ay_ekle(date.today(), 1))
        ilk = c[1].date_input("İlk taksitin vadesi", value=_ilk0, format="DD.MM.YYYY", key="sfd_ilk" + B)
        arac = c[2].selectbox("Ödeme aracı", araclar, index=araclar.index(odenmemis[0]["arac"]) if odenmemis and odenmemis[0]["arac"] in araclar else 0,
                              format_func=kv.ARACLAR.get, key="sfd_arac" + B)
        if st.button("Planı kur", key="sfd_kur" + B, disabled=kalan <= 0):
            try:
                st.session_state["sfd_plan" + B] = [{"id": None, "vade": p["vade"], "tutar": p["tutar"], "arac": p["arac"]}
                                                     for p in ks.odeme_plani(kalan, 0, int(n), ilk, arac, arac, ilk)]
                st.session_state["sfd_surum" + B] = st.session_state.get("sfd_surum" + B, 0) + 1
            except ks.Hata as e:
                st.error(str(e))
    taban = st.session_state.get("sfd_plan" + B)
    if taban is None:
        taban = [{"id": t["id"], "vade": str(t["vade"])[:10], "tutar": t["tutar"], "arac": t["arac"]} for t in odenmemis]
    df = pd.DataFrame([{"_id": p["id"], "Vade": date.fromisoformat(str(p["vade"])[:10]), "Tutar": p["tutar"] / 100,
                        "Araç": kv.ARACLAR.get(p["arac"], p["arac"])} for p in taban], columns=["_id", "Vade", "Tutar", "Araç"])
    st.caption("Vade, tutar ve aracı değiştirebilir, satır ekleyip silebilirsiniz.")
    dz, tutar_hata = arayuz.tutar_duzenle(df, ["Tutar"], hide_index=True, width="stretch", num_rows="dynamic", column_order=("Vade", "Tutar", "Araç"),
                        key=f"sfd_ed|{st.session_state.get('sfd_surum' + B, 0)}" + B,
                        column_config={"Vade": st.column_config.DateColumn(format="DD.MM.YYYY", required=True),
                                       "Tutar": {"label": "Tutar", "required": True},
                                       "Araç": st.column_config.SelectboxColumn(options=list(kv.ARACLAR.values()), required=True)})
    ters = {v_: k_ for k_, v_ in kv.ARACLAR.items()}
    satirlar, hata = [], None
    for r in dz.to_dict("records"):
        if pd.isna(r.get("Vade")) and r.get("Tutar") is None:
            continue
        if pd.isna(r.get("Vade")):
            hata = "Ödeme planında vadesi boş satır var. Her satırın vadesini girin."
            continue
        _v = r["Vade"].isoformat()[:10] if hasattr(r["Vade"], "isoformat") else str(r["Vade"])[:10]
        satirlar.append({"id": None if pd.isna(r.get("_id")) else int(r["_id"]), "vade": _v,
                         "tutar": kv.kurus(float(r.get("Tutar") or 0)), "arac": ters.get(r.get("Araç"), "havale")})
    if tutar_hata and not hata:
        hata = "Okunamayan tutarı düzeltin (ileti tablonun altında); düzeltilmeden kaydedilmez."
    fark = sum(p["tutar"] for p in satirlar) - kalan
    if fark:
        st.error(f"Kalan ödeme planının toplamı {kv.tl(abs(fark))} TL {'fazla' if fark > 0 else 'eksik'}.")
    if hata:
        st.error(hata)
    _pesinler = {t["id"] for t in odenmemis if t["sira"] == 0}
    nakit_siniri_uyarisi(con, sum(p["tutar"] for p in satirlar if p["arac"] == "nakit" and p["id"] in _pesinler), "Nakit peşinat")
    nakit_siniri_uyarisi(con, max((p["tutar"] for p in satirlar if p["arac"] == "nakit" and p["id"] not in _pesinler), default=0), "Nakit ödenecek taksit")
    tum = [{"id": t["id"], "vade": str(t["vade"])[:10], "tutar": t["tutar"], "arac": t["arac"], "_sira0": t["sira"] == 0} for t in odenmis]
    _pesin = {t["id"] for t in acik if t["sira"] == 0}
    tum += [{**p, "_sira0": p["id"] in _pesin} for p in satirlar]
    tum.sort(key=lambda p: (not p["_sira0"], p["vade"]))
    plan, no = [], 0
    for p in tum:
        if not p.pop("_sira0"):
            no += 1
            plan.append({**p, "sira": no})
        else:
            plan.append({**p, "sira": 0})
    neden = st.text_area("Değişikliğin nedeni (zorunlu)", key="sfd_neden" + B, height=70,
                         placeholder="Örnek: Veli talebiyle taksitler 10 aya bölündü / sınıf yanlış seçilmişti")
    st.caption(NOT_UYARISI)
    c1, c2 = st.columns(2)
    kaydet = c1.button("📨 Değişikliği kaydet (onaya gönder)", key="sfd_kaydet" + B, disabled=bool(fark or hata))
    onayla = (c2.button("✅ Değişikliği kaydet ve onayla", type="primary", key="sfd_onayla" + B, disabled=bool(fark or hata))
              if kv.izin(K(), "onay") else False)
    if not kv.izin(K(), "onay"):
        c2.caption("Değişikliği Muhasebe ya da Yönetici onaylar; onaylanana kadar sözleşme eski hâliyle geçerlidir.")
    if str(veri.get("sube_id")) != str(s["sube_id"]):
        st.caption(NAKIL_ONAY_NOTU.format(tarih="onaylandığı gün" if not kv.izin(K(), "onay") else kb.tr_tarih(date.today().isoformat())))
    if not (kaydet or onayla):
        return
    ok, did = dene(ks.degisiklik_kaydet, con, K(), sid, {**veri, "plan": plan}, neden, surum, st.session_state.get("sfd_bekleyen" + B))
    if not ok:
        catisma_dugmesi("sfd_catisma" + B)
        return
    ileti = "Değişiklik önerisi kaydedildi; Muhasebe ya da Yönetici onaylayınca geçerli olur."
    if onayla:
        ok, ozet = dene(ks.degisiklik_onayla, con, K(), did)
        if not ok:
            return
        ileti = f"Sözleşme {s['no']} değiştirildi: " + "; ".join(ozet) + ". Güncel sözleşmeyi ve ödeme planını yeniden yazdırıp imzalatın."
    for a in [x for x in st.session_state if x.startswith(("sf_", "sfd_"))] + ["degistirilen_sozlesme"]:
        st.session_state.pop(a, None)
    st.session_state["acilacak_sozlesme"] = sid
    st.session_state["kayit_ileti"] = ileti
    yenile()


class Adimlar:

    def __init__(self, adlar, anahtar):
        self.adlar, self.anahtar, self.simdiki, self.ulasilan = list(adlar), anahtar, None, 0
        self.aktif = min(max(int(st.session_state.get(anahtar, 0) or 0), 0), len(self.adlar) - 1)
        self.sorunlar, self.kayit_hatasi = {i: [] for i in range(len(self.adlar))}, False
        self.bas = st.container()

    def eksik(self, i, metin):
        if metin not in self.sorunlar[i]:
            self.sorunlar[i].append(metin)

    def gecilen(self):
        return st.session_state.setdefault(self.anahtar + "|gecilen", [])

    def _sec(self, i):
        st.session_state[self.anahtar + "|gecilen"] = sorted(set(self.gecilen()) | set(range(self.aktif, i)))
        st.session_state[self.anahtar] = i

    def _git(self, i):
        self._sec(i)
        st.rerun()

    def _baslik(self):
        isaret = lambda i: " ⚠" if self.sorunlar[i] and i in self.gecilen() else ""
        with self.bas:
            if telefon_mu():
                st.caption(f"Adım **{self.aktif + 1} / {len(self.adlar)}**: {self.adlar[self.aktif]}{isaret(self.aktif)}")
            else:
                for i, (kolon, ad) in enumerate(zip(st.columns(len(self.adlar)), self.adlar)):
                    if kolon.button(f"{i + 1} · {ad}{isaret(i)}", key=f"{self.anahtar}|git|{i}", width="stretch",
                                    type="primary" if i == self.aktif else "secondary"):
                        self._git(i)
            gosterilen = [i for i in self.gecilen() if self.sorunlar[i]]
            if gosterilen and not self.kayit_hatasi:
                st.warning("Eksik ya da hatalı alanlar:\n" + self._liste(gosterilen))
                self.git_dugmeleri(gosterilen, "ust")

    def _liste(self, adimlar):
        return "\n".join(f"- **{self.adlar[i]}:** {x}" for i in adimlar for x in self.sorunlar[i])

    def git_dugmeleri(self, adimlar, yer):
        adimlar = [i for i in adimlar if i != self.aktif]
        if adimlar:
            for kolon, i in zip(st.columns(max(3, len(adimlar))), adimlar):
                kolon.button(f"{self.adlar[i]} adımına git", key=f"{self.anahtar}|{yer}|{i}", on_click=self._sec, args=(i,), width="stretch")

    def kayit_engeli(self):
        dolu = [i for i in range(len(self.adlar)) if self.sorunlar[i]]
        if not dolu:
            return False
        st.session_state[self.anahtar + "|gecilen"] = list(range(len(self.adlar)))
        self.kayit_hatasi = True
        st.error("Kaydedilmedi. Tamamlanması gerekenler:\n" + self._liste(dolu))
        self.git_dugmeleri(dolu, "kayit")
        return True

    def gec(self, i):
        self.bitir()
        self.ulasilan = max(self.ulasilan, i)
        self.simdiki = st.container(key=f"adim_{i}")
        self.simdiki.__enter__()

    def bitir(self):
        if self.simdiki is not None:
            self.simdiki.__exit__(None, None, None)
            self.simdiki = None

    def alt(self):
        if self.aktif > self.ulasilan:
            st.session_state[self.anahtar] = self.ulasilan
            st.rerun()
        self._baslik()
        goster = self.aktif
        gizli = ", ".join(f".st-key-adim_{i}" for i in range(len(self.adlar)) if i != goster)
        if gizli:
            st.markdown(f"<style>{gizli} {{ display: none !important; }}</style>", unsafe_allow_html=True)
        c = st.columns([1, 1, 3])
        if goster > 0 and c[0].button("◀ Geri", key=f"{self.anahtar}|geri", width="stretch"):
            self._git(goster - 1)
        if goster < len(self.adlar) - 1 and c[1].button("İleri ▶", key=f"{self.anahtar}|ileri", width="stretch", type="primary"):
            self._git(goster + 1)


def _sozlesme_formu(con):
    tut = {}
    try:
        _sozlesme_formu_ic(con, tut)
    finally:
        if tut.get("adim"):
            tut["adim"].bitir()
    if tut.get("adim"):
        tut["adim"].alt()


def _sozlesme_formu_ic(con, tut):
    if yetki_yoksa_dur("kayit_yaz"):
        return
    subeler = con.execute("SELECT id, ad, sirket_id FROM subeler WHERE aktif = 1 ORDER BY ad").fetchall()
    if not subeler:
        st.info("Önce “Kayıt ayarları › Kurum” sekmesinden şirket ve şube ekleyin." if kv.izin(K(), "yonetim")
                else "Henüz şube tanımlanmadı. Yöneticinizden şirket ve şubeyi tanımlamasını isteyin.")
        return
    _kisit = SUBELER(con)
    if _kisit is not None:
        subeler = [s for s in subeler if s["id"] in _kisit]
        if not subeler:
            st.info("Size atanmış etkin bir şube yok. Yöneticinizden şube atamanızı denetlemesini isteyin.")
            return
    duz = st.session_state.get("duzenlenen_sozlesme")
    eski = ks.sozlesme_ozeti(con, duz) if duz else None
    if eski and eski["durum"] != "taslak":
        eski = duz = None; st.session_state.pop("duzenlenen_sozlesme", None)
    deg = st.session_state.get("degistirilen_sozlesme")
    eng = None
    if deg and not eski:
        try:
            eski = ks.sozlesme_ozeti(con, deg)
        except ks.Hata:
            eski = None
        if not eski or eski["durum"] != "onayli":
            eski = deg = None; st.session_state.pop("degistirilen_sozlesme", None)
        else:
            eng = ks.degisiklik_engelleri(con, deg)
    elif deg:
        deg = None; st.session_state.pop("degistirilen_sozlesme", None)
    if deg:
        st.info(f"Onaylı sözleşme **{eski['no']}** değiştiriliyor ({eski['ogrenci']['ad']}). Değişiklik Muhasebe ya da Yönetici onayıyla geçerli olur. "
                "Sözleşme numarası ve ödenmiş taksitler aynı kalır; eski hâli sözleşmenin geçmişinde saklanır.")
        if eng["tutar_kilitli"]:
            st.warning(f"Ücret, indirim, burs ve kayıt tarihi değiştirilemez: {eng['tutar_kilitli']}. Ödeme planı, sınıf, şube ve ücrete ilişkin "
                       "açıklama değiştirilebilir.")
        _bek = ks.bekleyen_degisiklik(con, deg)
        acilis_surumu(f"sfd_bekleyen|d{deg}" + G(), f"sf_tarih|d{deg}" + G(), (_bek or {}).get("zaman"))
        if _bek:
            st.caption(f":orange[Bu sözleşmenin onay bekleyen bir değişiklik önerisi var ({arayuz.md_kacis(_bek['olusturan'] or '–')}); kaydederseniz sizin öneriniz onun yerine geçer.]")
        if st.button("Değişiklikten vazgeç, yeni kayıt aç"):
            st.session_state.pop("degistirilen_sozlesme", None); yenile()
    elif eski:
        st.info(f"Taslak #{duz} düzenleniyor ({eski['ogrenci']['ad']}).")
        if st.button("Düzenlemeyi bırak, yeni kayıt aç"):
            st.session_state.pop("duzenlenen_sozlesme", None); yenile()
    A = f"|{duz or ('d' + str(deg) if deg else 'yeni')}"
    B = A + G()
    if eski:
        eski["surum"] = acilis_surumu("sf_surum" + B, "sf_tarih" + B, eski["surum"])
    adim = tut["adim"] = Adimlar(["Öğrenci", "Veli", "Ücret ve indirim", "Ödeme planı"], "sf_adim" + B)
    adim.gec(0)
    st.subheader("1 · Öğrenci ve sınıf")
    st.caption(r"\* zorunlu alan")
    c = st.columns(4)
    _sidler = [s["id"] for s in subeler]
    _son = st.session_state.get("son_kayit_sube")
    if st.session_state.get("sf_sube" + B) not in _sidler:
        st.session_state.pop("sf_sube" + B, None)
    sube = c[0].selectbox("Şube *", _sidler, format_func=lambda i: next(s["ad"] for s in subeler if s["id"] == i),
                          index=_sidler.index(eski["sube_id"]) if eski and eski["sube_id"] in _sidler else _sidler.index(_son) if _son in _sidler else 0,
                          key="sf_sube" + B)
    _d0 = kv.donem_bugun()
    _donemler = sorted({_d0, _d0 + 1} | ({int(eski["donem"])} if eski else set())
                       | ({int(st.session_state["sf_donem" + B])} if st.session_state.get("sf_donem" + B) else set()))
    donem = c[1].selectbox("Eğitim ve öğretim yılı *", _donemler, index=_donemler.index(int(eski["donem"])) if eski else None, key="sf_donem" + B,
                           disabled=bool(deg),
                           placeholder="– yıl seçin –", format_func=lambda d: kv.donem_etiketi(d) + (" (bu yıl)" if d == _d0 else " (gelecek yıl)" if d == _d0 + 1 else ""))
    sinif = c[2].selectbox("Sınıf *", ks.SINIFLAR, index=ks.SINIFLAR.index(eski["sinif"]) if eski and eski["sinif"] in ks.SINIFLAR else None,
                           key="sf_sinif" + B, placeholder="– sınıf seçin –")
    tarih = c[3].date_input("Kayıt tarihi *", value=date.fromisoformat(eski["tarih"]) if eski else date.today(), format="DD.MM.YYYY", key="sf_tarih" + B)
    sol = st.container()
    adim.gec(1)
    st.subheader("2 · Veli")
    sag = st.container()
    with sol:
        ogr_id = eski["ogrenci_id"] if eski else _kisi_sec(con, "ogrenciler", "Öğrenci", "sf_ogr" + B)
        if eski:
            st.text_input("Öğrenci", eski["ogrenci"]["ad"], disabled=True, key="sf_ogr_ad0" + A)
        o_ad = o_tc = o_adres = None
        adres_eksik = {}
        if ogr_id is None:
            o_ad = st.text_input("Öğrencinin adı ve soyadı *", key="sf_o_ad" + G())
            o_tc = st.text_input("Öğrencinin T.C. / yabancı kimlik no", key="sf_o_tc" + G(), max_chars=11)
            o_adres, adres_eksik["Öğrencinin adresi"] = adres_girisi("Öğrencinin adresi (veliyle aynıysa boş bırakın)", "", "sf_o_adres" + G())
    with sag:
        varsayilan_veli = None
        if ogr_id and not eski:
            r = con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [ogr_id]).fetchone()
            varsayilan_veli = r[0] if r else None
        if deg and not eng["veli_kilitli"] and st.checkbox("Veliyi değiştir", key="sf_veli_deg" + A,
                                                           help="Yeni veli önce Öğrenci kartı / kişi kayıtlarında açılmış olmalıdır."):
            _sec = _kisi_sec(con, "veliler", "Yeni veli / vasi", "sf_veli_yeni" + A)
            veli_id = _sec if _sec is not None else eski["veli_id"]
            if _sec is None:
                st.caption("Listeden kayıtlı bir veli seçin (yeni veli bu ekrandan açılmaz).")
        elif eski:
            veli_id = eski["veli_id"]; st.text_input("Veli / vasi", eski["veli"]["ad"], disabled=True, key="sf_veli_ad0" + A)
        elif varsayilan_veli:
            veli_id = varsayilan_veli
            st.text_input("Veli / vasi", con.execute("SELECT ad FROM veliler WHERE id = ?", [veli_id]).fetchone()[0], disabled=True, key=f"sf_veli_o|{ogr_id}")
        else:
            veli_id = _kisi_sec(con, "veliler", "Veli / vasi", "sf_veli" + B)
        v = {}
        if veli_id is None:
            st.caption(r"\* zorunlu alan")
            v["ad"] = st.text_input("Velinin adı ve soyadı *", key="sf_v_ad" + G())
            v1, v2 = st.columns(2)
            v["tckn"] = v1.text_input("Velinin T.C. / yabancı kimlik no", key="sf_v_tc" + G(), max_chars=11,
                                      help="Kimlik no girilmezse aynı veli ikinci çocukta yeniden açılabilir ve fatura listesinde eksik kalır.")
            v["cep"] = v2.text_input("Cep telefonu", key="sf_v_cep" + G(), placeholder="05xx xxx xx xx")
            v["meslek"] = v1.text_input("Mesleği", key="sf_v_meslek" + G()); v["eposta"] = v2.text_input("E-posta", key="sf_v_eposta" + G())
            v["ev_adres"], adres_eksik["Velinin ev adresi"] = adres_girisi("Ev adresi (tebligat adresi)", "", "sf_v_ev" + G())
            v["is_adres"], adres_eksik["Velinin iş adresi"] = adres_girisi("İş adresi", "", "sf_v_is" + G())
    ayni_ad_onay = False
    if ogr_id is None and (o_ad or "").strip() and not (o_tc or "").strip():
        _vid = veli_id
        if _vid is None and "".join(ch for ch in (v.get("tckn") or "") if ch.isdigit()):
            _r = con.execute("SELECT id FROM veliler WHERE tckn = ?", ["".join(ch for ch in v["tckn"] if ch.isdigit())]).fetchone()
            _vid = _r[0] if _r else None
        if _vid and ks.veliye_erisim(con, K(), _vid) and any(ks.buyuk(r[0]) == ks.buyuk(o_ad.strip()) for r in con.execute("SELECT ad FROM ogrenciler WHERE veli_id = ?", [_vid])):
            st.warning(f"Bu veliye bağlı {ks.buyuk(o_ad.strip())} adlı bir öğrenci zaten kayıtlı. Aynı öğrenciyse yukarıdaki “Öğrenci” kutusundan "
                       "seçin; yeni öğrenci açmayın. Ayrı bir öğrenciyse kimlik numarasını yazın ya da aşağıdaki kutuyu işaretleyin.")
            ayni_ad_onay = st.checkbox("Aynı adlı ayrı bir öğrenci; yeni öğrenci kaydı açılsın", key="sf_ayni_ad" + G())
    if ogr_id:
        kard = ks.kardesler(con, ogr_id, K())
        if kard:
            st.caption("Kardeşi kayıtlı: " + ", ".join(k["ad"] for k in kard) + " (kardeş indirimi uygulanabilir).")

    def _kimlik_bozuk(no):
        no = "".join(ch for ch in str(no or "") if ch.isdigit())
        return bool(no) and not kv.tckn_gecerli(no)
    if donem is None:
        adim.eksik(0, "Eğitim ve öğretim yılı seçilmedi.")
    if sinif is None:
        adim.eksik(0, "Sınıf seçilmedi.")
    if ogr_id is None:
        if not (o_ad or "").strip():
            adim.eksik(0, "Öğrencinin adı ve soyadı yazılmadı (ya da listeden öğrenci seçilmedi).")
        if _kimlik_bozuk(o_tc):
            adim.eksik(0, "Öğrencinin kimlik numarası geçersiz.")
    if veli_id is None:
        if not (v.get("ad") or "").strip():
            adim.eksik(1, "Velinin adı ve soyadı yazılmadı (ya da listeden veli seçilmedi).")
        if _kimlik_bozuk(v.get("tckn")):
            adim.eksik(1, "Velinin kimlik numarası geçersiz.")
    for _alan, _e in adres_eksik.items():
        if _e:
            adim.eksik(0 if _alan.startswith("Öğrenci") else 1, f"{_alan} tamamlanmadı: {', '.join(_e)}.")

    if donem is None or sinif is None:
        adim.bitir()
        st.info("Ücretlerin ve ödeme planının gelmesi için “Öğrenci” adımında eğitim ve öğretim yılını ve sınıfı seçin.")
        return
    adim.gec(2)
    st.subheader("3 · Ücret ve indirim")
    ilan = ks.ilan_oku(con, sube, int(donem), sinif)
    kalemler = con.execute("SELECT id, kod, ad, kdv_oran FROM kalemler WHERE aktif = 1 ORDER BY sira").fetchall()
    eski_kl = {k["kalem_id"]: k for k in eski["kalemler"]} if eski else {}
    if not ilan and not eski:
        st.warning(f"{kv.donem_etiketi(donem)} {sinif} için ilan edilen ücret girilmemiş. "
                   + ("Kayıt ayarları › Ücretler'den girin ya da ücretleri aşağıya elle yazın." if kv.izin(K(), "onay")
                      else "Yöneticinizden Kayıt ayarları › Ücretler'e girmesini isteyin; ücreti aşağıya elle yazarsanız sözleşme onaya gider."))
    _egitim_id = next((k["id"] for k in kalemler if k["kod"] == "egitim"), None)
    devam = ks.devam_onerisi(con, ogr_id, int(donem), sinif, ilan.get(_egitim_id, 0)) if (ogr_id and not eski) else None
    oneri = devam["oneri"] if devam and devam["tavan"] and ilan.get(_egitim_id, 0) > devam["tavan"] else None
    if devam and devam["tavan"]:
        st.info((f"Devam eden öğrenci geçen yıl dönem başladıktan sonra kaydolmuş (kısmi dönem). Artış sınırı sözleşmedeki ücretten "
                 f"({kv.tl(devam['onceki_egitim'])} TL) değil, geçen yılın ilan edilen yıllık eğitim ücretinden ({kv.tl(devam['tavan_tabani'])} TL) "
                 f"hesaplanır: %{str(devam['tavan_orani']).replace('.', ',')} "
                 if devam.get("kismi_donem") else
                 f"Devam eden öğrenci: geçen yılın eğitim ücreti {kv.tl(devam['onceki_egitim'])} TL; artış sınırı %{str(devam['tavan_orani']).replace('.', ',')} ")
                + f"ile en çok {kv.tl(devam['tavan'])} TL. "
                + (f"İlan edilen ücret bu sınırın üstünde; “Öğrenci için belirlenen” {kv.tl(oneri)} TL olarak önerildi. Karar yöneticinindir: "
                   "farklı ücret Muhasebe / Yönetici onayına gider, nedeni sözleşmede yazar." if oneri
                   else "İlan edilen ücret bu sınırın içinde."))
    elif devam and ks.kademe_basi_mi(con, sinif):
        st.info("Devam eden öğrenci, kademe başı sınıfa geçiyor: artış sınırı uygulanmaz, ilan edilen ücret geçerlidir.")
    elif devam:
        st.info(f"Devam eden öğrenci: {kv.donem_etiketi(donem)} için artış sınırı girilmemiş (Kayıt ayarları › Parametreler); sınır hesaplanamadı.")
    _alinan = set(eski_kl) if eski else devam["hizmetler"] if devam else None
    _hizmet = [k for k in kalemler if k["id"] != _egitim_id and (ilan.get(k["id"]) or k["id"] in eski_kl)]
    _disi, _hk = set(), ""
    if _alinan is not None and _hizmet:
        _sec = st.multiselect("Alınan hizmetler (eğitim dışında)", [k["id"] for k in _hizmet], default=[k["id"] for k in _hizmet if k["id"] in _alinan],
                              format_func=lambda i: next(k["ad"] for k in _hizmet if k["id"] == i), key=f"sf_hizmet|{sube}|{donem}|{sinif}|{ogr_id or ''}" + B,
                              placeholder="Eğitim dışında hizmet yok", help="Listeden eklenen hizmetin ilan edilen ücreti tabloya gelir; çıkarılan hizmet sözleşmeye yazılmaz."
                              + (" Geçen yıl alınan hizmetler seçili gelir." if devam else ""))
        _disi = {k["id"] for k in _hizmet} - set(_sec)
        _hk = "|" + "-".join(map(str, sorted(_sec)))
    _ilan0 = lambda k: 0 if k["id"] in _disi else eski_kl.get(k["id"], {}).get("ilan", ilan.get(k["id"], 0))
    _belirlenen = lambda k: (0 if k["id"] in _disi else oneri if (oneri and k["id"] == _egitim_id)
                             else eski_kl.get(k["id"], {}).get("belirlenen", ilan.get(k["id"], 0)))
    tablo = pd.DataFrame([{"Kalem": k["ad"], "İlan edilen": _ilan0(k) / 100,
                           "Öğrenci için belirlenen": _belirlenen(k) / 100,
                           "KDV %": float(eski_kl.get(k["id"], {}).get("kdv_oran", k["kdv_oran"])),
                           "İndirim (TL)": (eski_kl.get(k["id"], {}).get("indirim", 0) if k["kod"] != "egitim" and k["id"] not in _disi else 0) / 100} for k in kalemler
                          if k["id"] not in _disi])
    st.caption("Ücretler yıllık ve KDV dahildir. “Öğrenci için belirlenen” liste fiyatıdır; indirimler aşağıda ayrıca girilir.",
               help="Farklı ücret yalnız devam eden öğrencide, artış sınırı gibi bir nedenle belirlenir; yetkili onayı ve açıklama gerekir. Eğitim ücretinin "
                    "indirimi aşağıdaki listeden seçilir. “İndirim (TL)” sütunu diğer kalemler içindir.")
    yetkili = kv.izin(K(), "onay")
    kilitli = ["Kalem"] + ([] if yetkili else (["İlan edilen"] if ilan else []) + ["KDV %"])
    if not yetkili:
        st.caption("İlan edilen ücret ve KDV oranı Kayıt ayarları'ndan gelir.",
                   help="Değişmesi gerekiyorsa Muhasebe ya da Yöneticiye başvurun. Eğitim dışı kalemlerde elle indirim yazılırsa sözleşme onaya gider.")
    _tutar_s = ["İlan edilen", "Öğrenci için belirlenen", "İndirim (TL)"]
    gir, kalem_hata = arayuz.tutar_duzenle(tablo, _tutar_s, hide_index=True, width="stretch", key=f"sf_kalem|{sube}|{donem}|{sinif}|{ogr_id or ''}{_hk}" + B,
                                           disabled=kilitli, column_config={x: {"label": x, "disabled": x in kilitli} for x in _tutar_s})
    kl = [{"kalem_id": k["id"], "kod": k["kod"], "ilan": kv.kurus(float(r["İlan edilen"] or 0)), "belirlenen": kv.kurus(float(r["Öğrenci için belirlenen"] or 0)),
           "kdv_oran": float(r["KDV %"] or 0), "indirim_elle": kv.kurus(float(r["İndirim (TL)"] or 0)) if k["kod"] != "egitim" else 0}
          for k, r in zip([k for k in kalemler if k["id"] not in _disi], gir.to_dict("records"))]
    if kalem_hata:
        adim.eksik(2, "Ücret tablosunda okunamayan tutar var.")
    elif not any(x["belirlenen"] for x in kl):
        adim.eksik(2, "Hiçbir ücret kalemi girilmemiş.")
    st.markdown("**Eğitim ücreti indirimleri**")
    tanimli = ks.indirim_kalemleri(con)
    eski_idler = [i.get("kalem_id") for i in (eski["indirimler"] + eski["burs_dusen"] if eski else []) if i.get("kalem_id")]
    secenekler = [k for k in tanimli if k["aktif"] or k["id"] in eski_idler]
    if not secenekler:
        st.caption("Tanımlı indirim yok.",
                   help="İndirim uygulanacaksa önce yönetici Kayıt ayarları › İndirimler sekmesinden kalemleri ekler. Kayıt ekranında oran elle yazılmaz.")
    c = st.columns([3, 1, 2])
    secili = c[0].multiselect("Uygulanan indirimler", [k["id"] for k in secenekler], default=[i for i in eski_idler if any(k["id"] == i for k in secenekler)],
                              format_func=lambda i: next(_indirim_etiketi(k) for k in secenekler if k["id"] == i), key="sf_indirim" + B,
                              placeholder="İndirim yok – listeden seçin", disabled=not secenekler,
                              help="İndirimler “Kayıt ayarları › İndirimler”de tanımlanır ve eğitim ücretine seçildikleri sırayla uygulanır "
                                   "(ör. %10 ve %20 birlikte %28 eder).")
    indirimler = [{"kalem_id": i} for i in secili]
    kurallar = [f"{k['ad']}: {k['kural']}" for k in secenekler if k["id"] in secili and k["kural"]]
    if kurallar:
        st.caption("Seçilen indirimlerin kuralı – " + " · ".join(kurallar))
    _onc = eski or devam or {}
    _okul = f"|{ogr_id or ''}" if devam else ""
    burs = c[1].number_input("Burs %", 0.0, 100.0, float(_onc.get("burs_oran") or 0), step=5.0, key="sf_burs" + _okul + B)
    _neden = _onc.get("ucretsiz_neden") if _onc.get("ucretsiz_neden") in ks.UCRETSIZ_NEDENLER else None
    _gizli = bool(_neden) and not ks.ucretsiz_neden_gorur(con, K(), eski["id"] if eski else devam["onceki_id"])
    _sec = [None] + ([ks.UCRETSIZ_GIZLI] if _gizli else []) + list(ks.UCRETSIZ_NEDENLER)
    ucretsiz = c[2].selectbox("Ücretsiz okuma", _sec, key="sf_ucretsiz" + _okul + B, index=1 if _gizli else _sec.index(_neden),
                              format_func=lambda x: "Hayır" if x is None else ks.UCRETSIZ_NEDENLER.get(x, "Ücretsiz (kayıtlı neden korunur)"),
                              help="Kayıtlı nedeni Muhasebe, Yönetici ve sözleşmeyi açan kullanıcı görür." if _gizli else None)
    if ucretsiz == ks.UCRETSIZ_GIZLI:
        ucretsiz = _neden
    if devam and (devam["burs_oran"] or devam["ucretsiz_neden"]) and (burs or ucretsiz):
        st.caption(":orange[Burs / ücretsiz okuma geçen yılın sözleşmesinden geldi." + (" Ücretsiz okuma sözleşmesi Muhasebe / Yönetici onayına gider.]" if ucretsiz else "]"))
    _not0 = ((eski["fiyat_notu"] or "") if eski else
             " ".join(x for x in ("Devam eden öğrenci: eğitim ücreti, önceki yılın ücretine uygulanan artış sınırına göre belirlenmiştir." if oneri else "",
                                  ks.KISMI_DONEM_NOTU if devam and devam["tavan"] and devam.get("kismi_donem") else "") if x))
    fiyat_notu = st.text_input("Ücrete ilişkin açıklama (sözleşmede görünür)", value=_not0, key=f"sf_not|{ogr_id or ''}" + B,
                               placeholder="Örnek: Geçen yıl uygulanan peşin ödeme indirimi, bu yıl taksitli ödendiği için uygulanmamıştır.")
    _cesitler = ks.sozlesme_cesitleri(con, eski["id"] if eski else None)
    _ind = [{"kalem_id": k["id"], "oran": k["oran"], "ad": k["ad"], "tur": k["tur"], "cesit": _cesitler.get(k["id"]) or k["cesit"]} for i in secili for k in secenekler if k["id"] == i]
    _burs_kurali = ks.burs_kurali_sec(con, eski["id"] if eski else None)
    if _burs_kurali != ks.BURS_TOPLAM and burs and not ucretsiz and not (deg and eng["tutar_kilitli"]):
        _burs_kurali = _burs_hesabi_sec(eski, kl, _ind, burs, B)
    try:
        h = ks.hesapla(kl, _ind, burs, bool(ucretsiz), kv.ayar_sayi(con, "indirim_siniri", 50), tavan=(devam or {}).get("tavan"), burs_kurali=_burs_kurali)
    except ks.Hata as e:
        adim.eksik(2, str(e))
        st.error(str(e)); return
    c = st.columns(4)
    bekler = bool(h["cesit_bos"])
    c[0].metric("İlan edilen toplam (TL)", kv.tl(h["ilan_toplam"])); c[1].metric("İndirim (burs hariç)" if burs and not ucretsiz else "Toplam indirim", "–" if bekler else f"%{h['gercek_indirim_orani']:g}".replace(".", ","),
                                                                    help=None if h["gercek_indirim_orani"] == h["indirim_orani"] else
                                                                    f"İndirim kalemleri %{h['indirim_orani']:g}; ilan edilen ücretin altında belirlenen ücretle birlikte "
                                                                    f"gerçek indirim %{h['gercek_indirim_orani']:g} (Yönetmelik md. 54 sınırı buna göre denetlenir).".replace(".", ","))
    c[2].metric("Ödenecek toplam (TL)", "–" if bekler else kv.tl(h["toplam"])); c[3].metric("İçindeki KDV (TL)", "–" if bekler else kv.tl(h["kdv"]))
    if h["burs_notu"] and not bekler:
        st.info(h["burs_notu"])
    if (h["asim"] or h["burs_asim"]) and not bekler:
        st.warning(("Burs dahil toplam indirim (" + f"%{h['toplam_indirim_orani']:g}".replace(".", ",") + ")" if h["burs_asim"] else "Toplam indirim")
                   + f", ilan edilen eğitim ücretinin %{kv.ayar_sayi(con, 'indirim_siniri', 50):g}'sini aşıyor" + (". " if h["burs_asim"] else " (Yönetmelik md. 54). ") +
                   "Sözleşme kaydedilir; onayı Muhasebe ya da Yönetici verir.")
    if bekler:
        if deg:
            adim.eksik(2, ks.cesit_hatasi([i["ad"] for i in h["cesit_bos"]]))
        else:
            st.info(f"Tutar ve ödeme planı, indirim için “{ks.CESIT_ADI}” seçilince hesaplanır. Veliyi bekletmeyin: kayıt taslak olarak saklanır, "
                    "seçim yapılınca kendiliğinden hesaplanır.")
        _cesit_sor(con, h["cesit_bos"], B, duz)
    if burs and not ucretsiz:
        _eg = sum(x["belirlenen"] for x in kl if x["kod"] == "egitim")
        st.caption(("Burs oranı liste fiyatı üzerinden toplam indirimdir; erken kayıt ve sadakat indirimi ayrıca uygulanmaz, büyük olan uygulanır. " if _burs_kurali == ks.BURS_TOPLAM else
                    "Bu sözleşme önceki burs kuralıyla hesaplanıyor: burs, öbür indirimlerden sonra kalan tutara uygulanır. ")
                   + (f"Eğitim: {ks.egitim_dokumu(_eg, h['indirimler'], h['burs'])}" if _burs_kurali == ks.BURS_TOPLAM and not bekler else ""))
    if burs >= 51:
        st.warning("Burs oranı %51 ve üzerinde: öğrenci eğitim ve öğretim desteği alıyorsa destek iptal edilmek üzere Bakanlığa bildirilir (Yönetmelik Ek md. 2).")
    if ucretsiz or any("personel" in ks.buyuk(next((k["ad"] for k in secenekler if k["id"] == i), "")).lower() for i in secili):
        st.caption(":orange[Vergi notu: uygulamayı mali müşavirinizle teyit edin.]",
                   help="Kanuni zorunluluk dışındaki ücretsiz okumada KDV'de emsal bedel riski vardır. Personel çocuğu indirimi ücret (ayni menfaat) sayılabilir.")

    adim.gec(3)
    st.subheader("4 · Ödeme planı")
    if deg and bekler:
        st.info("Ödeme planı, yukarıdaki seçim yapılınca gösterilir.")
        return
    if deg:
        _degisiklik_plani(con, eski, eng, h["toplam"], A + G(), {
            "veli_id": veli_id, "sube_id": sube, "sinif": sinif, "tarih": tarih.isoformat(), "kalemler": kl, "indirimler": indirimler,
            "burs_oran": burs, "burs_kurali": _burs_kurali, "ucretsiz_neden": ucretsiz, "fiyat_notu": fiyat_notu}, eski["surum"])
        return
    ep = [t for t in (eski["taksitler"] if eski else []) if not t["iptal"]]
    ep0, ept = [t for t in ep if t["sira"] == 0], [t for t in ep if t["sira"] > 0]

    def _gun(metin, yoksa):
        try:
            return date.fromisoformat(str(metin)[:10])
        except (TypeError, ValueError):
            return yoksa
    araclar = list(kv.ARACLAR)
    v_pesinat = sum(t["tutar"] for t in ep0)
    v_parac = ep0[0]["arac"] if ep0 and ep0[0]["arac"] in araclar else araclar[0]
    v_ptarih = _gun(ep0[0]["vade"], tarih) if ep0 else tarih
    v_ilk = _gun(ept[0]["vade"], ks.ay_ekle(tarih, 1)) if ept else ks.ay_ekle(tarih, 1)
    v_tarac = ept[0]["arac"] if ept and ept[0]["arac"] in araclar else "havale"
    v_pesin = bool(ep0) and not ept
    v_n = min(len(ept), 60) or None
    _g = (eski or {}).get("tur_bekliyor")
    if _g:
        v_pesin, v_pesinat, v_n = bool(_g.get("pesin")), int(_g.get("pesinat") or 0), _g.get("n")
        v_parac, v_tarac = _g.get("pesinat_arac") or v_parac, _g.get("arac") or v_tarac
        v_ptarih, v_ilk = _gun(_g.get("pesinat_tarihi"), v_ptarih), _gun(_g.get("ilk"), v_ilk)
    pesin = st.checkbox("Tamamı peşin", value=v_pesin, key="sf_pesin" + B,
                        help="Sözleşme tutarının tamamı tek ödemede alınır. Taksitli ödemede işaretlemeyin, taksit sayısını yazın.")
    if not pesin:
        st.caption(r"\* zorunlu alan")
    c = st.columns(3)
    pesinat = None
    with c[0]:
        pesinat = tutar_gir("Peşinat (TL)", "sf_pesinat" + A, v_pesinat or None, disabled=pesin,
                            help="“Tamamı peşin” işaretliyse sözleşme tutarının tamamı alınır; bu kutu kullanılmaz.")
    p_arac = c[1].selectbox("Peşinatın ödeme aracı", araclar, index=araclar.index(v_parac), format_func=kv.ARACLAR.get, key="sf_parac" + B)
    p_tarih = c[2].date_input("Peşinat tarihi", value=v_ptarih, format="DD.MM.YYYY", key="sf_ptarih" + B)
    c = st.columns(3)
    n = c[0].number_input("Taksit sayısı" + ("" if pesin else " *"), 1, 60, v_n, key="sf_n" + B, disabled=pesin,
                          placeholder="Taksit sayısını yazın")
    ilk = c[1].date_input("İlk taksitin vadesi", value=v_ilk, format="DD.MM.YYYY", key="sf_ilk" + B)
    t_arac = c[2].selectbox("Taksitlerin ödeme aracı", araclar, index=araclar.index(v_tarac), format_func=kv.ARACLAR.get, key="sf_tarac" + B)
    if pesin:
        pesinat, n = 0 if bekler else h["toplam"], None
    secim_eksik = None
    if pesinat is None:
        secim_eksik, pesinat = "Peşinat tutarı okunamadı.", 0
    elif bekler:
        secim_eksik = None if pesin or n else "Ödeme planı seçilmedi: taksit sayısını yazın ya da “Tamamı peşin”i işaretleyin."
    elif h["toplam"] and not n and pesinat < h["toplam"]:
        secim_eksik = (f"Peşinattan sonra {kv.tl(h['toplam'] - pesinat)} TL kalıyor: taksit sayısını yazın ya da “Tamamı peşin”i işaretleyin." if pesinat
                       else "Ödeme planı seçilmedi: taksit sayısını yazın ya da “Tamamı peşin”i işaretleyin.")
    kayitli_plan = (not bekler and bool(ep) and sum(t["tutar"] for t in ep) == h["toplam"] and pesinat == v_pesinat and int(n or 0) == len(ept)
                    and (not ep0 or (p_arac, p_tarih) == (v_parac, v_ptarih)) and (not ept or (t_arac, ilk) == (v_tarac, v_ilk)))
    if secim_eksik:
        adim.eksik(3, secim_eksik)
        st.warning(secim_eksik)
    try:
        plan = ([{"sira": t["sira"], "vade": str(t["vade"])[:10], "tutar": t["tutar"], "arac": t["arac"] if t["arac"] in kv.ARACLAR else "havale"} for t in ep]
                if kayitli_plan else ks.odeme_plani(h["toplam"], pesinat, n or 0, ilk, t_arac, p_arac, p_tarih) if h["toplam"] and not secim_eksik and not bekler else [])
        if bekler:
            st.info(f"Taksit tutarları, “{ks.CESIT_ADI}” seçilince hesaplanır; yazdığınız ödeme seçimleri saklanır.")
    except ks.Hata as e:
        adim.eksik(3, str(e))
        st.error(str(e)); plan, secim_eksik = [], str(e)
    plan_hata, plan_tutar_hata = None, []
    if plan:
        pt = pd.DataFrame([{"Sıra": "Peşinat" if p["sira"] == 0 else str(p["sira"]), "Vade": _gun(p["vade"], None), "Tutar": p["tutar"] / 100,
                            "Araç": kv.ARACLAR[p["arac"]]} for p in plan])
        if kayitli_plan:
            st.caption("Taslağın kayıtlı ödeme planı gösteriliyor. Peşinatı, taksit sayısını, ilk vadeyi ya da aracı yukarıdan değiştirirseniz "
                       "plan yeniden kurulur.")
        elif ep:
            st.caption(f":orange[Ödeme planı yeniden kuruldu (taslağın kayıtlı planı {len(ep)} satırdı); satırları denetleyin.]")
        st.caption("Vade, tutar ve aracı satır satır değiştirebilirsiniz; toplam sözleşme tutarını tutmalıdır.")
        dz, plan_tutar_hata = arayuz.tutar_duzenle(pt, ["Tutar"], hide_index=True, width="stretch",
                            key=f"sf_plan|{h['toplam']}|{pesinat}|{n}|{ilk}|{t_arac}|{p_arac}|{p_tarih}" + B,
                            disabled=["Sıra"], column_config={"Vade": st.column_config.DateColumn(format="DD.MM.YYYY"),
                                                              "Tutar": {"label": "Tutar"},
                                                              "Araç": st.column_config.SelectboxColumn(options=list(kv.ARACLAR.values()), required=True)})
        ters = {v_: k_ for k_, v_ in kv.ARACLAR.items()}
        _vade = lambda x: None if pd.isna(x) else (x.isoformat()[:10] if hasattr(x, "isoformat") else str(x)[:10])
        plan = [{"sira": p["sira"], "vade": _vade(r["Vade"]),
                 "tutar": kv.kurus(float(r["Tutar"] or 0)), "arac": ters.get(r["Araç"], "havale")} for p, r in zip(plan, dz.to_dict("records"))]
        fark = sum(p["tutar"] for p in plan) - h["toplam"]
        if fark:
            _f = f"Ödeme planının toplamı sözleşme tutarından {kv.tl(abs(fark))} TL {'fazla' if fark > 0 else 'eksik'}."
            adim.eksik(3, _f)
            st.error(_f)
        if any(not p["vade"] for p in plan):
            plan_hata = "Ödeme planında vadesi boş satır var. Her satırın vadesini girin; vadesiz satırla kayıt yapılmaz."
        elif any(p["vade"] < tarih.isoformat() for p in plan):
            plan_hata = f"Ödeme planında kayıt tarihinden ({kb.tr_tarih(tarih.isoformat())}) önceye düşen vade var. Vadeleri düzeltin."
        if plan_hata:
            adim.eksik(3, plan_hata)
            st.error(plan_hata)
        if plan_tutar_hata:
            adim.eksik(3, "Ödeme planında okunamayan tutar var.")
    nakit_siniri_uyarisi(con, sum(p["tutar"] for p in plan if p["sira"] == 0 and p["arac"] == "nakit") if plan else
                         pesinat if p_arac == "nakit" else 0, "Nakit peşinat")
    nakit_siniri_uyarisi(con, max((p["tutar"] for p in plan if p["sira"] > 0 and p["arac"] == "nakit"), default=0), "Nakit ödenecek taksit")
    b1, b2 = st.columns(2)
    if kv.izin(K(), "sozlesme_onay"):
        kaydet = b1.button("💾 Taslak olarak kaydet", key="sf_kaydet" + A)
        onayla = b2.button("✅ Kaydet ve onayla", type="primary", key="sf_onayla" + A, disabled=bekler,
                           help=f"“{ks.CESIT_ADI}” seçilmeden sözleşme onaylanmaz." if bekler else None)
    else:
        kaydet = b1.button("💾 Taslağı kaydet (onaya gönder)", type="primary", key="sf_kaydet" + A)
        onayla = False
        b2.caption("Ön kayıt taslak olarak kaydedilir; sözleşmeyi Kayıt, Muhasebe ya da Yönetici onaylar ve numarası o zaman verilir.")
    if not (kaydet or onayla):
        return
    if adim.kayit_engeli():
        return
    asama = [1]

    def yaz():
        tek = ka._TekIslem(con)
        con.execute("SAVEPOINT yeni_kayit")
        try:
            vid = veli_id if veli_id is not None else ks.veli_kaydet(tek, K(), v)
            _oadres = o_adres
            if ogr_id is None and not (o_adres or "").strip():
                _va = con.execute("SELECT ev_adres FROM veliler WHERE id = ?", [vid]).fetchone()
                _oadres = (_va[0] if _va else None) or None
            asama[0] = 0
            oid = ogr_id if ogr_id is not None else ks.ogrenci_kaydet(tek, K(), {"ad": o_ad, "tckn": o_tc, "adres": _oadres, "veli_id": vid,
                                                                                   "ilk_kayit": tarih.isoformat(), "ayni_ad_onay": ayni_ad_onay})
            asama[0] = 2
            sid = ks.sozlesme_kaydet(tek, K(), {"ogrenci_id": oid, "veli_id": vid, "sube_id": sube, "donem": int(donem), "sinif": sinif,
                                                "tarih": tarih.isoformat(), "kalemler": kl, "indirimler": indirimler, "burs_oran": burs,
                                                "burs_kurali": _burs_kurali, "ucretsiz_neden": ucretsiz, "fiyat_notu": fiyat_notu, "plan": plan,
                                                **({"tur_bekliyor": {"pesin": bool(pesin), "pesinat": pesinat, "n": int(n or 0) or None, "arac": t_arac, "pesinat_arac": p_arac,
                                                                     "ilk": ilk.isoformat() if ilk else None, "pesinat_tarihi": p_tarih.isoformat() if p_tarih else None}}
                                                   if bekler else {}),
                                                "tavan_ucret": eski["tavan_ucret"] if eski else (devam["tavan"] if devam else None),
                                                "onceki_id": eski["onceki_id"] if eski else (devam["onceki_id"] if devam else None)},
                                     sid=duz, surum=eski["surum"] if eski else None)
        except BaseException:
            con.execute("ROLLBACK TO yeni_kayit"); con.execute("RELEASE yeni_kayit")
            raise
        con.execute("RELEASE yeni_kayit"); con.commit()
        no = bekleyen = None
        if onayla:
            try:
                no = ks.sozlesme_onayla(con, K(), sid)
            except kv.Yetkisiz:
                bekleyen = "onayı Muhasebe ya da Yönetici verir (" + "; ".join(ks.onay_gerekli(con, sid)) + ")"
            except ks.Hata as e:
                bekleyen = str(e)
        return sid, no, bekleyen

    ok, r = dene(yaz, baglanti=con)
    if not ok:
        catisma_dugmesi("sf_catisma" + A)
        _var = asama[0] == 2 and ogr_id is not None and con.execute(
            "SELECT 1 FROM sozlesmeler WHERE ogrenci_id = ? AND donem = ? AND durum <> 'iptal' AND id <> ?", [ogr_id, int(donem), duz or 0]).fetchone()
        adim.git_dugmeleri([0 if _var else asama[0]], "hata")
    if ok:
        for a in ("duzenlenen_sozlesme", "degistirilen_sozlesme", "yenileme_tavan", "yenileme_onceki"):
            st.session_state.pop(a, None)
        for a in [x for x in st.session_state if x.startswith("sf_")]:
            st.session_state.pop(a, None)
        st.session_state["son_kayit_sube"] = sube
        st.session_state["yeni_sozlesme"] = r[0]
        st.session_state["kayit_ileti"] = (
            f"Sözleşme onaylandı: {r[1]}. Sözleşme tarihi: {kb.tr_tarih(tarih.isoformat())}. Sözleşmeyi yazdırmak ve peşinatı almak için aşağıdaki düğmeleri kullanın." if r[1]
            else f"Taslak kaydedildi (#{r[0]}), onaylanmadı: {r[2]}. Taslak “Sözleşmeler” sekmesinde durur." if r[2]
            else f"Taslak kaydedildi (#{r[0]}); tutarı ve ödeme planı, yönetici “{ks.CESIT_ADI}” seçimini yapınca hesaplanır." if bekler
            else f"Taslak kaydedildi (#{r[0]}). Sözleşme tarihi: {kb.tr_tarih(tarih.isoformat())}. Onay için “Sözleşmeler” sekmesinde satırına tıklayın.")
        yenile()


def _yeni_kayit_sonrasi(con):
    sid = st.session_state.get("yeni_sozlesme")
    r = con.execute("SELECT s.id, s.no, s.durum, o.ad FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE s.id = ?",
                    [sid]).fetchone() if sid else None
    if not r:
        return
    with st.container(border=True):
        c = st.columns([3, 1.4, 1.4, 0.6])
        c[0].markdown(f"**Son kayıt:** {r['ad']} · {r['no'] or 'taslak #' + str(r['id'])} ({ks.DURUMLAR[r['durum']]})")
        if c[1].button("📄 Sözleşmeyi aç / yazdır", key="ys_ac", width="stretch"):
            st.session_state.pop("yeni_sozlesme", None)
            git("kayit", "Sözleşmeler", acilacak_sozlesme=r["id"])
        if r["durum"] == "onayli" and kv.izin(K(), "tahsilat_yaz") and gidilebilir("tahsilat") and \
                c[2].button("💳 Peşinat / tahsilat", key="ys_th", width="stretch"):
            st.session_state.pop("yeni_sozlesme", None)
            git("tahsilat", "Tahsilat gir", th_soz=r["id"])
        if c[3].button("✕", key="ys_kapat", help="Kapat"):
            st.session_state.pop("yeni_sozlesme", None); st.rerun()


def _ogrenci_karti(con):
    q = st.text_input("Öğrenci ara", key="kart_ara" + G(), placeholder="Öğrenci ya da veli adı, kimlik no, telefon, sözleşme no ya da makbuz no")
    if q.strip():
        bulunan = ks.ara(con, q, sube_idler=SUBELER(con))
        if not bulunan:
            st.info("Eşleşen öğrenci yok.")
        else:
            sec = st.selectbox(f"{len(bulunan)} sonuç", [b["ogrenci_id"] for b in bulunan], key=f"kart_sec|{q}",
                               format_func=lambda i: next(f"{b['ogrenci']} · veli {b['veli'] or '–'} · {b['sinif'] or '–'}"
                                                          + (f" ({kv.donem_etiketi(b['donem'])})" if b["donem"] else "") + f" · {b['eslesen']}"
                                                          for b in bulunan if b["ogrenci_id"] == i))
            st.session_state["kart_ogrenci"] = sec
    oid = st.session_state.get("kart_ogrenci")
    if not oid:
        st.caption("Bir öğrenciyi aradığınızda kartı burada açılır. Sözleşme listesinde bir satıra tıklayıp “Öğrenci kartını aç” da diyebilirsiniz.")
        return
    if not ks.ogrenciye_erisim(con, K(), int(oid)):
        st.session_state.pop("kart_ogrenci", None)
        st.error("Bu öğrenci yetkili olduğunuz şubelerde kayıtlı değil."); return
    try:
        k = ks.ogrenci_karti(con, int(oid), SUBELER(con), K())
    except ks.Hata as e:
        st.session_state.pop("kart_ogrenci", None)
        st.error(str(e)); return
    erisim_yaz(con, "öğrenci kartı", f"öğrenci #{oid}")
    _son_ekle(con, "ogrenci", oid)
    o, v = k["ogrenci"], k["veli"] or {}
    st.subheader(o["ad"])
    acik = sum(s["kalan"] for s in k["sozlesmeler"])
    c = st.columns(4)
    son = next((s for s in k["sozlesmeler"] if s["durum"] != "iptal"), None)
    c[0].metric(f"Son kayıt ({kv.donem_etiketi(son['donem'])})" if son else "Son kayıt", son["sinif"] if son else "–")
    c[1].metric("Kayıtlı olduğu dönem", sum(1 for s in k["sozlesmeler"] if s["durum"] in ("onayli", "ayrildi")))
    odeme_gorur = kv.izin(K(), "odeme_gor")
    if odeme_gorur:
        c[2].metric("Açık borç (TL)", kv.tl(acik, False))
    c[3].metric("İmzalı belge", sum(1 for b in k["belgeler"]))
    izleyici = (K() or {}).get("rol") == "izleyici"
    goster = False if izleyici else st.toggle("Kimlik ve iletişim bilgilerini göster", key=f"kart_goster|{oid}",
                                              help="Açıldığında erişim kaydına yazılır (KVKK: veri yalnız gerektiği kadar görüntülenir).")
    if goster:
        erisim_yaz(con, "kişisel bilgi gösterildi", f"öğrenci #{oid}")
    M = lambda x, son=4: (x or "–") if goster else ("–" if not x else "•" * max(0, len(str(x)) - son) + str(x)[-son:])
    gizli = "(gizli)" if izleyici else None
    sol, sag = st.columns(2)
    sol.markdown(f"**Öğrenci** · kimlik no {gizli or M(o['tckn'])}  \nAdres: {gizli or (o['adres'] or '–') if goster else gizli or ('kayıtlı' if o['adres'] else '–')}  \n"
                 f"İlk kayıt: {kb.tr_tarih(o['ilk_kayit'] or '') or '–'}"
                 + ("  \nKardeşleri: " + ", ".join(arayuz.md_kacis(x["ad"]) for x in k["kardesler"]) if k["kardesler"] else ""))
    sag.markdown(f"**Veli:** {arayuz.md_kacis(v.get('ad') or '–')} · kimlik no {gizli or M(v.get('tckn'))}  \nCep: {gizli or M(v.get('cep'))} · "
                 f"İş: {gizli or M(v.get('is_tel'))} · E-posta: {gizli or ((v.get('eposta') or '–') if goster else ('kayıtlı' if v.get('eposta') else '–'))}  \n"
                 f"Ev adresi: {gizli or ((v.get('ev_adres') or '–') if goster else ('kayıtlı' if v.get('ev_adres') else '–'))}  \n"
                 f"Mesleği: {gizli or ((v.get('meslek') or '–') if goster else ('kayıtlı' if v.get('meslek') else '–'))}")
    if k["sozlesmeler"]:
        sz = pd.DataFrame(k["sozlesmeler"])
        sg, cc = tl_sutun(sz.assign(donem=sz["donem"].map(kv.donem_etiketi), durum=sz["durum"].map(ks.DURUMLAR),
                                    indirimler=sz["indirimler"].map(lambda x: ", ".join(i for i in x if i) or "–"), no=sz["no"].fillna("taslak"))
                          [["donem", "no", "sube", "sinif", "durum", "indirimler", "tutar"] + (["odenen", "kalan"] if odeme_gorur else [])].rename(columns={
                              "donem": "Dönem", "no": "Sözleşme No", "sube": "Şube", "sinif": "Sınıf", "durum": "Durum", "indirimler": "İndirimler",
                              "tutar": "Tutar", "odenen": "Ödenen", "kalan": "Kalan"}), ["Tutar", "Ödenen", "Kalan"])
        st.markdown("**Sözleşmeleri**")
        ss = st.dataframe(sg, hide_index=True, width="stretch", column_config=cc, on_select="rerun", selection_mode="single-row",
                          key=f"kart_soz|{oid}" + G())
        st.caption("Sözleşmenin ayrıntısı, belgeleri ve işlemleri için satırına tıklayın.")
        if ss.selection.rows:
            git("kayit", "Sözleşmeler", acilacak_sozlesme=int(sz.iloc[ss.selection.rows[0]]["id"]))
    if k["tahsilatlar"] and odeme_gorur:
        th = pd.DataFrame(k["tahsilatlar"])
        tg, cc = tl_sutun(th.assign(tarih=th["tarih"].map(kb.tr_tarih), arac=th["arac"].map(lambda a: kv.ARACLAR.get(a, a)),
                                    durum=th["iptal"].map({0: "", 1: "iptal"}))[["tarih", "belge_no", "no", "arac", "tutar", "durum"]].rename(columns={
            "tarih": "Tarih", "belge_no": "Makbuz", "no": "Sözleşme", "arac": "Araç", "tutar": "Tutar", "durum": "Durum"}), ["Tutar"])
        st.markdown("**Ödemeleri**")
        st.dataframe(tg, hide_index=True, width="stretch", column_config=cc)
    if k["onceki_sube_tahsilat"][0] and odeme_gorur:
        st.caption(f"Nakilden önce diğer şubede alınan {k['onceki_sube_tahsilat'][0]} ödeme burada listelenmez; "
                   "sözleşmenin ödenen ve kalan tutarı bu ödemeleri içerir.")
    import alacak_takip_sayfa
    alacak_takip_sayfa.kart_bolumu(con, int(oid))
    b1, b2, b3 = st.columns(3)
    hedef = (st.session_state.get("kayit_sayfalar") or {}).get("tahsilat")
    onayli = next((s for s in k["sozlesmeler"] if s["durum"] == "onayli" and s["kalan"] > 0), None)
    if hedef is not None and onayli and kv.izin(K(), "tahsilat_yaz") and b1.button("💳 Tahsilat gir", key=f"kart_th|{oid}", width="stretch"):
        git("tahsilat", "Tahsilat gir", th_soz=onayli["id"])
    son_ = next((s_ for s_ in k["sozlesmeler"] if s_["durum"] in ("onayli", "ayrildi")), None)
    if v and son_ and gidilebilir("cari") and b2.button("📒 Veli ekstresi", key=f"kart_ek|{oid}", width="stretch"):
        sirket_ = con.execute("SELECT sirket_id FROM subeler WHERE id = (SELECT sube_id FROM sozlesmeler WHERE id = ?)", [son_["id"]]).fetchone()[0]
        git("cari", "Cari ekstresi", ce_cari=ks.veli_carisi(con, sirket_, v["id"]))
    if kv.izin(K(), "kayit_yaz") and b3.button("🔁 Gelecek yıl kaydı", key=f"kart_yen|{oid}", width="stretch",
                                              help="Kayıt yenileme sekmesini açar"):
        git("kayit", "Kayıt yenileme")
    _belge_bolumu(con, ogrenci_id=int(oid), sozlesme_id=None, anahtar=f"kart|{oid}")
    _riza_bolumu(con, int(oid))
    if kv.izin(K(), "kayit_yaz"):
        _kisi_duzelt(con, o, v)
    if v and kv.izin(K(), "yonetim"):
        with st.expander("Kişisel veri başvurusu (KVKK md. 11): veliye verilecek döküm ve erişim kayıtları"):
            st.caption("Veli “hakkımda hangi veriler var” diye başvurursa bu belge verilir.",
                       help="İçeriği: veli ve çocukları hakkında tutulan bütün veriler, rızalar, sözleşmeler, ödemeler, belgeler ve kayıtlarına bakan kullanıcılar.")
            er = kvk.erisimler(con, v["id"], limit=200)
            if er:
                st.dataframe(pd.DataFrame(er).assign(zaman=lambda d: d["zaman"].str[:16].str.replace("T", " "))[["zaman", "kullanici", "tur", "hedef"]]
                             .rename(columns={"zaman": "Tarih", "kullanici": "Kullanıcı", "tur": "İşlem", "hedef": "Kayıt"}), hide_index=True, width="stretch",
                             height=200)
            if st.button("Dökümü hazırla", key=f"ik_hazirla|{v['id']}"):
                st.session_state[f"ik_doküm|{v['id']}"] = True
            if st.session_state.get(f"ik_doküm|{v['id']}"):
                erisim_yaz(con, "ilgili kişi dökümü üretildi", f"veli #{v['id']}")
                belge_dugmeleri(kvk.ilgili_kisi_bloklari(con, v["id"]), f"Kisisel_veri_dokumu_veli_{v['id']}", f"ik|{v['id']}", onizle=False)


def _riza_bolumu(con, oid):
    rz = kvk.riza_durumu(con, oid)
    if not rz:
        return
    with st.expander("Açık rızalar  ·  " + (f"{sum(r['durum'] == 'verildi' for r in rz)} / {len(rz)} verildi" if any(r["durum"] for r in rz)
                                             else "henüz işaretlenmedi")):
        st.caption("Kutuları velinin imzaladığı “Açık Rıza Beyanı” formuna göre işaretleyin.",
                   help="Form sözleşmenin ekindedir; veli her amaç için onayını ayrı verir ya da vermez. İmzalı formu “İmzalı açık rıza beyanı” türünde belge "
                        "olarak yükleyin (rızanın ispatı kurumdadır). Rıza geri alınırsa kutunun işaretini kaldırıp kaydedin; geri alma tarihiyle saklanır. "
                        "Amaçlar Kayıt ayarları › Kişisel veriler'den düzenlenir. " + kvk.IYS_NOTU)
        if any(r["durum"] == "verildi" for r in rz) and not con.execute(
                "SELECT 1 FROM belgeler WHERE ogrenci_id = ? AND tur = 'riza_beyani' AND iptal = 0", [oid]).fetchone():
            st.warning("Rıza “verildi” olarak işaretli, ama imzalı açık rıza beyanı yüklenmemiş. Formu yükleyin; aksi hâlde rıza ispat edilemez.")
        if any(g["gecersiz"] for r in rz if not r["tarih"] for g in r["gecmis"]):
            st.info("Öğrencinin velisi değiştiği için önceki rıza kayıtları geçersizdir. Kutuları bugünkü velinin imzaladığı forma göre işaretleyin.")
        yaz = kv.izin(K(), "kayit_yaz")
        tarih = st.date_input("Tarih", value=date.today(), format="DD.MM.YYYY", key=f"rz_tarih|{oid}" + G(), disabled=not yaz)
        secim = {}
        for r in rz:
            etiket = r["ad"] + (f"  — son durum: {r['durum']}" + (f" ({kb.tr_tarih(r['tarih'])})" if r["tarih"] else "") if r["durum"] else "  — kayıt yok")
            secim[r["kod"]] = st.checkbox(etiket, value=r["durum"] == "verildi", key=f"rz|{oid}|{r['kod']}" + G(), disabled=not (yaz and r["aktif"]))
        if yaz and st.button("Rızaları kaydet", key=f"rz_kaydet|{oid}"):
            degisen = 0
            for r in rz:
                if r["aktif"] and (r["durum"] is None or secim[r["kod"]] != (r["durum"] == "verildi")):
                    ok, d = dene(kvk.riza_kaydet, con, K(), oid, r["kod"], secim[r["kod"]], tarih)
                    degisen += bool(ok and d)
            st.session_state["kayit_ileti"] = gunlu(f"{degisen} rıza kaydı güncellendi.", tarih) if degisen else "!Değişiklik yok."
            yenile()


def _kimlik_girisi(kutu, tckn, anahtar, yetkili, gorunur):
    if tckn and not gorunur:
        kutu.text_input("Kimlik no", "•" * (len(str(tckn)) - 4) + str(tckn)[-4:], key=anahtar + "|gizli" + G(), disabled=True,
                        help="Tam numarayı görmek ve değiştirmek için üstteki “Kimlik ve iletişim bilgilerini göster”i açın.")
        return tckn
    return kutu.text_input("Kimlik no", tckn or "", key=anahtar + G(), disabled=not yetkili, max_chars=11)


def _kisi_duzelt(con, o, v):
    yetkili = kv.izin(K(), "onay")
    gorunur = bool(st.session_state.get(f"kart_goster|{o['id']}"))
    if v:
        _vs = acilis_surumu(f"vd_surum|{v['id']}" + G(), f"vd_cep|{v['id']}" + G(), v["surum"])
        with st.expander("Veli bilgilerini düzelt"):
            c = st.columns(2)
            yv = {"ad": c[0].text_input("Adı soyadı", v["ad"], key=f"vd_ad|{v['id']}" + G(), disabled=not yetkili),
                  "tckn": _kimlik_girisi(c[1], v["tckn"], f"vd_tc|{v['id']}", yetkili, gorunur),
                  "cep": c[0].text_input("Cep telefonu", v["cep"] or "", key=f"vd_cep|{v['id']}" + G()),
                  "is_tel": c[1].text_input("İş telefonu", v["is_tel"] or "", key=f"vd_is|{v['id']}" + G()),
                  "eposta": c[0].text_input("E-posta", v["eposta"] or "", key=f"vd_ep|{v['id']}" + G()),
                  "meslek": c[1].text_input("Mesleği", v["meslek"] or "", key=f"vd_mes|{v['id']}" + G())}
            v_eksik = {}
            yv["ev_adres"], v_eksik["Ev adresi"] = adres_girisi("Ev adresi (tebligat)", v["ev_adres"], f"vd_ev|{v['id']}" + G())
            yv["is_adres"], v_eksik["İş adresi"] = adres_girisi("İş adresi", v["is_adres"], f"vd_isa|{v['id']}" + G())
            if not yetkili:
                st.caption("Ad ve kimlik numarasını Muhasebe ya da Yönetici değiştirir.")
            if st.button("Veli bilgilerini kaydet", key=f"vd_kaydet|{v['id']}") and not _adres_eksik_uyarisi(v_eksik):
                if dene(ks.veli_kaydet, con, K(), yv, kid=v["id"], surum=_vs, basari="Veli bilgileri güncellendi.")[0]:
                    yenile()
                catisma_dugmesi(f"vd_catisma|{v['id']}")
        with st.expander("Şirket adına fatura (isteğe bağlı)" + (f" – {v['fatura_unvan']}" if v["fatura_unvan"] else "")):
            st.caption("Fatura şirket adına kesilecekse unvan ve vergi kimlik numarasını girin.",
                       help="Velinin çalıştığı ya da sahibi olduğu şirket olabilir. Öğrenci ve ürün faturaları listesinde alıcı bu şirket olur. Boş bırakılırsa "
                            "fatura velinin kendi adına kesilir.")
            c = st.columns(2)
            fu = c[0].text_input("Şirket unvanı", v["fatura_unvan"] or "", key=f"vf_un|{v['id']}" + G(), disabled=not yetkili)
            fv = c[1].text_input("Vergi kimlik no (10 hane)", v["fatura_vkn"] or "", key=f"vf_vkn|{v['id']}" + G(), disabled=not yetkili, max_chars=10)
            fd = c[0].text_input("Vergi dairesi", v["fatura_vd"] or "", key=f"vf_vd|{v['id']}" + G(), disabled=not yetkili)
            fa, fa_eksik = adres_girisi("Fatura adresi (boşsa ev adresi)", v["fatura_adres"], f"vf_adr|{v['id']}" + G(), disabled=not yetkili)
            if not yetkili:
                st.caption("Fatura bilgisini Muhasebe ya da Yönetici girer.")
            elif st.button("Fatura bilgisini kaydet", key=f"vf_kaydet|{v['id']}") and not _adres_eksik_uyarisi({"Fatura adresi": fa_eksik}):
                if dene(ks.veli_fatura_bilgisi, con, K(), v["id"], fu, fv, fd, fa, _vs, basari="Fatura bilgisi kaydedildi.")[0]:
                    yenile()
                catisma_dugmesi(f"vf_catisma|{v['id']}")
        if yetkili:
            with st.expander("Velileri birleştir (aynı kişi iki kez açılmışsa)"):
                st.caption("Birleştirince öğrenciler, sözleşmeler ve cari hareketleri bu veliye taşınır; diğer kayıt silinir. Geri alınamaz.",
                           help="Örnek: velinin ilk kaydında kimlik numarası girilmediyse ikinci çocukta yeni bir veli açılmış olabilir.")
                adaylar = ks.birlestirme_adaylari(con, K(), v["id"])
                if (K() or {}).get("rol") != "yonetici":
                    st.caption("İki şubede de kaydı olan veliyi yalnız Yönetici birleştirir; böyle kayıtlar burada görünmez.")
                benzer = [a for a in adaylar if ks.buyuk(a["ad"]).split()[-1:] == ks.buyuk(v["ad"]).split()[-1:]] or list(adaylar)
                if benzer:
                    gid = st.selectbox("Bu veliye katılacak kayıt", [a["id"] for a in benzer], key=f"vb_sec|{v['id']}",
                                       format_func=lambda i: next(f"{a['ad']} · kimlik …{(a['tckn'] or '----')[-4:]} · {a['cep'] or 'telefon yok'} "
                                                                  f"({con.execute('SELECT COUNT(*) FROM ogrenciler WHERE veli_id = ?', [a['id']]).fetchone()[0]} öğrenci)"
                                                                  for a in benzer if a["id"] == i))
                    onay = st.checkbox("İki kaydın aynı kişi olduğunu denetledim", key=f"vb_onay|{v['id']}" + G())
                    if st.button("Birleştir", key=f"vb_kaydet|{v['id']}", disabled=not onay):
                        if dene(ks.veli_birlestir, con, K(), v["id"], gid, basari="Veliler birleştirildi.")[0]:
                            yenile()
    _os = acilis_surumu(f"od_surum|{o['id']}" + G(), f"od_ad|{o['id']}" + G(), o["surum"])
    with st.expander("Öğrenci bilgilerini düzelt"):
        c = st.columns(2)
        yo = {"ad": c[0].text_input("Adı soyadı", o["ad"], key=f"od_ad|{o['id']}" + G(), disabled=not yetkili),
              "tckn": _kimlik_girisi(c[1], o["tckn"], f"od_tc|{o['id']}", yetkili, gorunur),
              "ilk_kayit": o["ilk_kayit"], "veli_id": o["veli_id"]}
        yo["adres"], o_eksik = adres_girisi("Adres", o["adres"], f"od_adr|{o['id']}" + G())
        if st.button("Öğrenci bilgilerini kaydet", key=f"od_kaydet|{o['id']}") and not _adres_eksik_uyarisi({"Adres": o_eksik}):
            if dene(ks.ogrenci_kaydet, con, K(), yo, kid=o["id"], surum=_os, basari="Öğrenci bilgileri güncellendi.")[0]:
                yenile()
            catisma_dugmesi(f"od_catisma|{o['id']}")


def _kendi_baglantisiyla(fonk, *a):
    def uret():
        c = kv.baglan()
        try:
            return fonk(c, *a)
        finally:
            c.close()
    return uret


def _belge_gec(belge_id):
    k = K()
    return _kendi_baglantisiyla(lambda c, i: ks.belge_oku(c, k, i)[0], belge_id)


def _belge_bolumu(con, ogrenci_id=None, sozlesme_id=None, anahtar=""):
    liste = ks.belge_listesi(con, sozlesme_id=sozlesme_id, ogrenci_id=None if sozlesme_id else ogrenci_id)
    kisit = SUBELER(con)
    if kisit is not None:
        izinli = {r[0] for r in con.execute(f"SELECT id FROM sozlesmeler WHERE sube_id IN ({','.join('?' * len(kisit)) or 'NULL'})", list(kisit))}
        liste = [b for b in liste if not b["sozlesme_id"] or b["sozlesme_id"] in izinli]
    st.markdown(f"**Taranmış belgeler** ({len(liste)})")
    for b in liste:
        c = st.columns([3, 2, 1])
        gorur = ks.belge_gorur(con, K(), b)
        c[0].write(ks.BELGE_TURLERI.get(b["tur"], b["tur"]) + (f" · {b['ad']}" if gorur else ""))
        c[1].caption(f"{kb.tr_tarih(b['zaman'])} · {b['yukleyen']} · {b['boyut'] / 1024:.0f} KB")
        if not gorur:
            c[2].caption(ks.BELGE_ACAMAZ)
        elif not (ks._belge_klasoru() / b["dosya"]).exists():
            c[2].error("!", help="Belgenin dosyası bulunamadı (silinmiş ya da taşınmış). Yedekten geri alınabilir.")
        else:
            c[2].download_button("⬇️", _belge_gec(b["id"]), file_name=f"{b['ad']}{Path(b['dosya']).suffix}", key=f"bl_in|{anahtar}|{b['id']}",
                                 help="İndir", on_click=_erisim_cb, args=("belge indirildi", f"belge #{b['id']}"))
    if kv.izin(K(), "kayit_yaz"):
        with st.expander("Belge yükle (imzalı sözleşme, senet …)"):
            c = st.columns([1, 2])
            tur = c[0].selectbox("Tür", list(ks.BELGE_TURLERI), format_func=ks.BELGE_TURLERI.get, key=f"bl_tur|{anahtar}")
            ad = c[1].text_input("Açıklama (isteğe bağlı)", key=f"bl_ad|{anahtar}" + G())
            dosya = st.file_uploader("Taranmış dosya (PDF, JPG ya da PNG; en çok 10 MB)", type=["pdf", "jpg", "jpeg", "png"], key=f"bl_dosya|{anahtar}" + G())
            if dosya is not None and st.button("Yükle", type="primary", key=f"bl_yukle|{anahtar}"):
                if dene(ks.belge_yukle, con, K(), dosya.getvalue(), ad or dosya.name.rsplit(".", 1)[0], tur, sozlesme_id, ogrenci_id,
                        basari="Belge arşive eklendi.")[0]:
                    if anahtar.startswith("sz|"):
                        _sozlesme_acik_kalsin(sozlesme_id)
                    yenile()
    if liste and kv.izin(K(), "onay"):
        with st.expander("Yanlış yüklenen belgeyi kaldır"):
            bid = st.selectbox("Belge", [b["id"] for b in liste], key=f"bl_kal|{anahtar}",
                               format_func=lambda i: next(f"{b['ad']} ({kb.tr_tarih(b['zaman'])})" for b in liste if b["id"] == i))
            neden = st.text_input("Neden", key=f"bl_neden|{anahtar}" + G())
            yanlis = st.checkbox("Belge başka bir kişiye ait ya da yanlışlıkla yüklendi: dosyası (yedekteki kopyası dahil) hemen silinsin",
                                 key=f"bl_yanlis|{anahtar}" + G(), help="Kişisel verinin gereksiz saklanmaması için (KVKK md. 7). Günlük satırı kalır.")
            if st.button("Kaldır", key=f"bl_kaldir|{anahtar}"):
                if dene(ks.belge_kaldir, con, K(), bid, neden, yanlis,
                        basari="Belge kaldırıldı" + (" ve dosyası silindi." if yanlis else ".")) [0]:
                    yenile()


def erisim_yaz(con, tur, hedef):
    import time as _t
    an = st.session_state.setdefault("_erisim_son", {})
    if _t.time() - an.get((tur, hedef), 0) > 600 or tur.endswith("indirildi"):
        an[(tur, hedef)] = _t.time()
        kv.erisim_kaydi(con, (K() or {}).get("ad"), tur, hedef)


def _erisim_cb(tur, hedef, toplu=False):
    try:
        c = kv.baglan()
        try:
            kv.erisim_kaydi(c, (K() or {}).get("ad"), tur, hedef, toplu=toplu)
        finally:
            c.close()
    except Exception:
        pass


def _indirildi(ad):
    _erisim_cb(f"toplu dışa aktarım: {ad}", "liste", True)


def _burs_hesabi_sec(eski, kl, ind, burs, B):
    try:
        onceki, yeni = (ks.hesapla(kl, ind, burs, burs_kurali=kural) for kural in (ks.BURS_ONCEKI, ks.BURS_TOPLAM))
    except ks.Hata:
        return ks.BURS_ONCEKI
    x, y = onceki["toplam"], yeni["toplam"]
    fark = f"tutar, “{ks.CESIT_ADI}” seçilince hesaplanır" if yeni["cesit_bos"] else f"tutar {kv.tl(x)} TL → {kv.tl(y)} TL" if x != y else "tutar değişmez"
    return st.radio("Bu sözleşme önceki burs hesabıyla kurulmuş.", [ks.BURS_ONCEKI, ks.BURS_TOPLAM], key="sf_burs_hesabi" + B,
                    format_func={ks.BURS_ONCEKI: "Önceki hesapla devam et", ks.BURS_TOPLAM: f"Burs liste fiyatı üzerinden yeniden hesapla – {fark}"}.get,
                    help="Önceki hesapta burs, erken kayıt / sadakat indiriminden sonra kalan tutara uygulanır. Liste fiyatı üzerinden hesapta ikisinden yalnız "
                         "büyük olan uygulanır. Seçiminiz sözleşmeyle saklanır.")


def _cesit_celiskisi(ad, secim):
    oneri = ks.cesit_onerisi(ad)
    if secim != "diger" or oneri not in ("erken", "sadakat"):
        return ""
    return (f"Adı “{ks.INDIRIM_CESITLERI[oneri]}” indirimini andırıyor; “Diğer” seçilirse burslu öğrencide bursun üstüne ayrıca uygulanır ve ödenecek tutar düşer. ")


def _cesit_toplu(con, bos, anahtar):
    st.caption("Burs, liste fiyatı üzerinden toplam indirimdir: burslu öğrencide erken kayıt ve sadakat indirimi ayrıca uygulanmaz (büyük olan uygulanır), öbürleri "
               "burstan sonra kalan tutara uygulanır. Kayıtlı sözleşmeler değişmez.")
    secim, eksik = {}, False
    for i in bos:
        with st.container(border=True):
            c1, c2 = st.columns([2, 3], vertical_alignment="center")
            c1.markdown(f"**{arayuz.md_kacis(i['ad'])}** · %{i['oran']:g}".replace(".", ",") + (f"  \n:orange[{i['bekleyen']} taslak bu seçimi bekliyor]" if i["bekleyen"] else ""))
            with c2:
                secim[i["id"]] = _cesit_kutusu(f"ct|{anahtar}|{i['id']}" + G(), i["ad"])
            if secim[i["id"]] and not _cesit_onayli(f"ct|{anahtar}|{i['id']}", i["ad"], secim[i["id"]]):
                eksik = True
    if st.button("Seçimleri kaydet", type="primary", key=f"ct_kaydet|{anahtar}", disabled=eksik or not any(secim.values())):
        ok, r = dene(ks.indirim_cesitleri_yaz, con, K(), secim)
        if ok:
            st.session_state["kayit_ileti"] = ("!" if r["kalan"] else "") + "Seçimler kaydedildi." + (f" {r['hesaplanan']} taslağın tutarı ve ödeme planı hesaplandı." if r["hesaplanan"] else "") \
                + "".join(f" Taslak #{n_}: {h_}" for n_, h_ in r["kalan"])
            yenile()


def _cesit_onayli(anahtar, ad, secim):
    celiski = _cesit_celiskisi(ad, secim)
    if not celiski:
        return True
    st.warning(celiski)
    return st.checkbox("Biliyorum, “Diğer” olarak kaydedilsin", key=anahtar + "|onay" + G())


def _cesit_sor(con, indirimler, B, taslak=None):
    yetkili = kv.izin(K(), "yonetim_yaz")
    adlar = {"erken": "Erken kayıt", "sadakat": "Sadakat", "diger": "Diğer"}
    for i in indirimler:
        with st.container(border=True, key=f"sf_cesit_kutu|{i['kalem_id']}" + B):
            oneri = ks.cesit_onerisi(i["ad"])
            st.warning(f"**{ks.CESIT_ADI}** {arayuz.md_kacis(i['ad'])} için seçilmemiş. Burslu öğrencide erken kayıt ve sadakat indirimi ayrıca uygulanmaz. "
                     + ("Seçin; tutar ondan sonra hesaplanır." if yetkili else
                        "Seçimi yöneticiniz yapar (ana sayfasında iş olarak görür; Kayıt ayarları › İndirimler).")
                     + (f" Adına göre öneri: {ks.INDIRIM_CESITLERI[oneri].split(' (')[0]}." if oneri else ""))
            if not yetkili:
                continue
            secim = f"_cesit_secim|{i['kalem_id']}" + B
            for c, (kod, ad) in zip(st.columns(3), adlar.items()):
                if c.button(ad, key=f"sf_cesit|{i['kalem_id']}|{kod}" + B, width="stretch"):
                    st.session_state[secim] = kod
            if st.session_state.get(secim):
                st.warning(f"Seçilen: **{adlar[st.session_state[secim]]}**. " + _cesit_celiskisi(i["ad"], st.session_state[secim]) + f"Bu seçim “{arayuz.md_kacis(i['ad'])}” indirimini kullanan bütün yeni burslu sözleşmelerde geçerli olur.")
                c1, c2, _ = st.columns(3)
                if c1.button("Yine de kaydet" if _cesit_celiskisi(i["ad"], st.session_state[secim]) else "Kaydet", type="primary", key=f"sf_cesit_kaydet|{i['kalem_id']}" + B, width="stretch"):
                    _surum = lambda: (con.execute("SELECT surum FROM sozlesmeler WHERE id = ?", [taslak]).fetchone() or [None])[0] if taslak else None
                    _once = _surum()
                    if dene(ks.indirim_guncelle, con, K(), i["kalem_id"], cesit=st.session_state[secim])[0]:
                        if taslak and _once == st.session_state.get("sf_surum" + B):
                            st.session_state["sf_surum" + B] = _surum()
                        st.session_state.pop(secim, None)
                        st.rerun()
                if c2.button("Vazgeç", key=f"sf_cesit_vazgec|{i['kalem_id']}" + B, width="stretch"):
                    st.session_state.pop(secim, None)
                    st.rerun()


def _yenileme(con):
    st.caption("Bu dönem onaylı sözleşmesi olup gelecek dönem sözleşmesi olmayan öğrenciler.",
               help="Program gelecek dönemin eğitim ücreti için öneri hesaplar: önceki yılın indirimsiz ücreti × (1 + artış sınırı); ilan edilen ücreti aşmaz. "
                    "Karar yöneticinindir.")
    donem = donem_kutusu("yn_donem", etiket="Biten dönem")
    oran = kv.artis_orani(con, "tavan_orani", int(donem) + 1)
    if oran in (None, ""):
        st.warning(f"{kv.donem_etiketi(int(donem) + 1)} için artış sınırı girilmemiş (Kayıt ayarları › Parametreler); tavan hesaplanamaz.")
    adaylar = ks.yenileme_listesi(con, int(donem), sube_idler=SUBELER(con))
    if not adaylar:
        st.info("Yenilenecek kayıt yok.")
        return
    satirlar = []
    for a, y in adaylar:
        satirlar.append({"id": a["id"], "Öğrenci": a["ogrenci"], "Veli": a["veli"], "Bu yıl": a["sinif"], "Gelecek yıl": y["sinif"],
                         "Önceki ücret": y["onceki_egitim"] / 100, "İlan edilen": y["ilan_egitim"] / 100,
                         "Tavan": (y["tavan"] or 0) / 100, "Öneri": y["oneri"] / 100, "Geçen yılın indirimleri": ", ".join(y["onceki_indirimler"])})
    df = pd.DataFrame(satirlar)
    secim = st.dataframe(df.drop(columns=["id"]), hide_index=True, width="stretch", on_select="rerun", selection_mode="multi-row", key="yn_tablo" + G(),
                         column_config={x: para() for x in ("Önceki ücret", "İlan edilen", "Tavan", "Öneri")})
    if kv.izin(K(), "tutar_gor"):
        st.download_button("⬇️ Listeyi Excel olarak indir", ka.tutarli_xlsx_gec(K(), {"Yenilenecek": df.drop(columns=["id"])}), file_name=f"yenilenecek_{int(donem) + 1}.xlsx",
                           on_click=_indirildi, args=("yenilenecek öğrenciler",), mime=XLSX, key="yn_excel")
    secili = [int(df.iloc[i]["id"]) for i in secim.selection.rows if i < len(df)]
    if not secili:
        st.caption("Bir ya da birden çok satırı seçin (soldaki kutular).",
                   help="Tek öğrenci için ayrıntılı sözleşme “Yeni kayıt” sekmesinde hazırlanır. Birden çok öğrenci için aşağıdaki toplu işlem taslakları tek "
                        "seferde açar.")
        return
    if len(secili) == 1:
        r = df[df["id"] == secili[0]].iloc[0]
        y = ks.yenileme_onerisi(con, int(r["id"]))
        st.markdown(f"**{r['Öğrenci']}** · {y['sinif']} · öneri {kv.tl(y['oneri'])} TL"
                    + (f" (ilan {kv.tl(y['ilan_egitim'])} TL, tavan {kv.tl(y['tavan'])} TL)" if y["tavan"] else ""))
        if st.button("Bu öğrenci için yenileme sözleşmesini “Yeni kayıt”ta hazırla", key=f"yn_baslat|{r['id']}"):
            sonraki = f"~{st.session_state.get('kayit_kusak', 0) + 1}"
            for a in ("duzenlenen_sozlesme", "degistirilen_sozlesme", "yenileme_tavan", "yenileme_onceki"):
                st.session_state.pop(a, None)
            st.session_state.update({"sf_ogr|yeni" + sonraki: y["ogrenci_id"], "sf_sube|yeni" + sonraki: y["sube_id"],
                                     "sf_donem|yeni" + sonraki: y["donem"],
                                     "sf_sinif|yeni" + sonraki: y["sinif"] if y["sinif"] in ks.SINIFLAR else ks.SINIFLAR[0]})
            st.session_state["kayit_ileti"] = "Öğrenci, şube, dönem ve sınıf “Yeni kayıt” sekmesine yazıldı."
            git("kayit", "Yeni kayıt")
    with st.container(border=True):
        st.markdown(f"**Seçilen {len(secili)} öğrenci için taslak sözleşme aç**")
        st.caption("Ücretler gelecek dönemin ilan edilen ücretleridir; eğitim ücreti öneridir.",
                   help="Ödeme planı herkes için aynı şablonla kurulur. Her taslak sonra Sözleşmeler sekmesinde tek tek gözden geçirilip onaylanır.")
        c = st.columns(4)
        p_oran = c[0].number_input("Peşinat (%)", 0, 100, 20, step=5, key="yt_pes" + G())
        n = c[1].number_input("Taksit sayısı", 0, 24, 8, key="yt_n" + G())
        ilk = c[2].date_input("İlk taksitin vadesi", value=date(int(donem) + 1, 10, 5), format="DD.MM.YYYY", key="yt_ilk" + G())
        arac = c[3].selectbox("Taksitlerin aracı", list(kv.ARACLAR), index=list(kv.ARACLAR).index("havale"), format_func=kv.ARACLAR.get, key="yt_arac")
        c = st.columns(3)
        p_arac = c[0].selectbox("Peşinatın aracı", list(kv.ARACLAR), format_func=kv.ARACLAR.get, key="yt_parac")
        tarih = c[1].date_input("Sözleşme tarihi", value=date.today(), format="DD.MM.YYYY", key="yt_tarih" + G())
        tasi = c[2].checkbox("Geçen yılın indirimlerini ve bursunu taşı", value=True, key="yt_tasi",
                             help="Kalemi hâlâ açık olan indirimler (ör. kardeş) taşınır; kapatılmış indirimler taşınmaz. Burs dahil toplam indirimi "
                                  f"%{kv.ayar_sayi(con, 'indirim_siniri', 50):g}'yi aşan ya da ücretsiz okuyan öğrencinin taslağı Muhasebe / Yönetici onayına gider.")
        st.caption("Taslakta geçen yıl alınan hizmetler yer alır (ör. servis almayan öğrencide servis yoktur); taslak düzenlenirken eklenebilir.")
        _bf = ks.yenileme_burs_farki(con, secili) if tasi else []
        if _bf:
            _ad = {r["id"]: r["Öğrenci"] for r in satirlar}
            st.markdown("**Burslu öğrenciler** – yeni yılın sözleşmesinde burs, liste fiyatı üzerinden toplam indirimdir")
            st.dataframe(pd.DataFrame([{"Öğrenci": _ad[x["id"]], "Burs %": x["burs"], "Önceki burs hesabıyla": kv.tl(x["onceki"]),
                                        "Açılacak taslak": "indirim seçimi bekliyor" if x["cesit_bos"] else kv.tl(x["yeni"]),
                                        "Fark": "–" if x["cesit_bos"] else kv.tl(x["yeni"] - x["onceki"]),
                                        "Açıklama": (f"“{ks.CESIT_ADI}” seçilmemiş: " + ", ".join(x["cesit_bos"])) if x["cesit_bos"] else x["not"] or "–"} for x in _bf]),
                         hide_index=True, width="stretch", key="yt_burs" + G(),
                         column_config={a: st.column_config.TextColumn(alignment="right") for a in ("Önceki burs hesabıyla", "Açılacak taslak", "Fark")})
            _bos = sorted({a for x in _bf for a in x["cesit_bos"]})
            if _bos:
                st.error(ks.cesit_hatasi(_bos))
        _atlanan = {x["id"] for x in _bf if x["cesit_bos"]}
        if st.button(f"{len(secili) - len(_atlanan)} taslak aç" + (f" ({len(_atlanan)} öğrenci atlanacak)" if _atlanan else ""), type="primary", key="yt_ac",
                     disabled=len(_atlanan) == len(secili)):
            ok, r = dene(ks.toplu_yenileme, con, K(), secili, {"pesinat_oran": p_oran, "taksit_sayisi": n, "ilk_vade": ilk, "arac": arac,
                                                               "pesinat_arac": p_arac, "tarih": tarih, "indirim_tasi": tasi})
            if ok:
                ileti_ = f"{len(r['acilan'])} taslak sözleşme açıldı."
                if r["hatalar"]:
                    ileti_ = "!" + ileti_ + " Açılamayanlar – " + " · ".join(f"{df[df['id'] == i].iloc[0]['Öğrenci']}: {h.rstrip('.')}"
                                                                         for i, h in r["hatalar"])
                if r["burslu"]:
                    ileti_ += f" Burslu / ücretsiz {r['burslu']} taslak Muhasebe / Yönetici onayı bekliyor."
                if r["ilansiz"]:
                    ileti_ = ("" if ileti_.startswith("!") else "!") + ileti_ + " Geçen yıl alınan ama ilan ücreti girilmediği için taslağa girmeyen hizmet – " + " · ".join(
                        f"{df[df['id'] == i].iloc[0]['Öğrenci']}: {', '.join(a)}" for i, a in r["ilansiz"])
                st.session_state["kayit_ileti"] = ileti_
                yenile()


def sayfa_tahsilat(ana, surum, durum, f):
    st.title("Tahsilat")
    con = kv.baglan()
    try:
        ileti()
        sirket = sirket_sec(con, "th_sirket")
        if not sirket:
            return
        _tg = kv.izin(K(), "tutar_gor")
        _ek = ((["Senetler"] if _tg or kv.izin(K(), "kayit_muhasebe_yaz") else []) + (["İade"] if kv.izin(K(), "onay") else [])
               + (["Rapor"] if _tg else []))
        T_ = sekmeler(["Tahsilat gir", "Geciken ve yaklaşan taksitler", "Tahsilat listesi" if _tg else "Girdiğim tahsilatlar", "Banka ödeme planı"]
                      + (["Aylık plan ve tahsilat"] if _tg else []) + _ek, "sk_tahsilat")
        t1, t2, t3, t4 = T_[:4]
        t5 = T_[4] if _tg else st.empty()
        TE = dict(zip(_ek, T_[5 if _tg else 4:]))
        if "Senetler" in TE:
            with TE["Senetler"]:
                _senetler_bolumu(con, sirket)
        if "İade" in TE:
            with TE["İade"]:
                _veli_iade_bolumu(con, sirket)
        if "Rapor" in TE:
            with TE["Rapor"]:
                _tahsilat_orani_bolumu(con, sirket)
        with t1:
            _tahsilat_gir(con, sirket)
        with t2:
            _taksit_takibi(con, sirket)
        with t3:
            _tahsilat_listesi(con, sirket)
        with t4:
            _banka_plani(con, sirket)
        with t5:
            if not _tg:
                return
            donem = donem_kutusu("ap_donem")
            at = km.aylik_tahsilat(con, sirket, int(donem), SUBELER(con))
            if at.empty:
                st.info("Bu dönemde taksit ya da tahsilat yok.")
            else:
                at["fark"] = at["tahsilat"] - at["plan"]
                ag, cc = tl_sutun(at.rename(columns={"ay": "Ay", "plan": "Vadesi gelen (plan)", "tahsilat": "Tahsil edilen", "fark": "Fark"}),
                                  ["Vadesi gelen (plan)", "Tahsil edilen", "Fark"])
                st.dataframe(ag, hide_index=True, width="stretch", column_config=cc)
                st.altair_chart(plan_tahsilat_grafigi(at, 280), width="stretch")
                st.caption("Vadesi gelen: o aya düşen taksitler. Tahsil edilen: o ay kasaya ve bankaya giren tahsilat.",
                           help="Erken ya da geç ödemeler ödendiği ayda görünür.")
    finally:
        con.close()


def _tahsilat_gir(con, sirket):
    if yetki_yoksa_dur("tahsilat_yaz"):
        return
    son = st.session_state.pop("son_makbuz", None)
    if son:
        st.success(f"Tahsilat kaydedildi. Makbuz no: {son[1]}. Kayıt günü: {son[2]}.")
        belge_dugmeleri(kb.makbuz_bloklari(con, son[0]), f"Makbuz_{son[1]}", f"mk|{son[0]}", acik=True)
    kisit = SUBELER(con)
    acik = km.taksit_durumu(con, sirket_id=sirket, yalniz_acik=True, sube_idler=kisit)
    _acikli = set(acik["sozlesme_id"])
    soz = [s for s in con.execute("SELECT s.id, s.no, s.sube_id, s.durum, o.ad AS ogrenci, v.ad AS veli FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id "
                                  "JOIN veliler v ON v.id = s.veli_id JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? AND s.durum IN ('onayli', 'ayrildi') "
                                  "ORDER BY o.ad", [sirket]).fetchall() if (kisit is None or s["sube_id"] in kisit)
           and (s["durum"] == "onayli" or s["id"] in _acikli)]
    if not soz:
        st.info("Onaylı sözleşme yok.")
        return
    kalanlar = acik.groupby("sozlesme_id")["kalan"].sum().to_dict() if not acik.empty else {}
    soz = sorted(soz, key=lambda s: (not kalanlar.get(s["id"]), s["ogrenci"]))
    _kusak = st.session_state.get("th_soz_kusak", 0)
    th_anahtar = "th_soz" if not _kusak else f"th_soz|{_kusak}"
    if th_anahtar != "th_soz" and st.session_state.get("th_soz") is not None:
        st.session_state[th_anahtar] = st.session_state.pop("th_soz")
    if st.session_state.get(th_anahtar) not in [s["id"] for s in soz]:
        st.session_state.pop(th_anahtar, None)
    etiket = {s["id"]: f"{s['ogrenci']} · {s['veli']} · {s['no']}" + (" · ayrıldı" if s["durum"] == "ayrildi" else "")
              + (f" · kalan {kv.tl(int(kalanlar[s['id']]))} TL" if kalanlar.get(s["id"]) else " · borcu yok") for s in soz}
    sid = st.selectbox("Öğrenci / sözleşme (açık borcu olanlar önce; adını yazarak arayın)", [None] + [s["id"] for s in soz], key=th_anahtar,
                       format_func=lambda i: "– öğrenci seçin –" if i is None else etiket.get(i, "–"))
    if sid is None:
        st.info("Sıradaki tahsilat için öğrenciyi seçin." if son else "Tahsilat girmek için önce öğrenciyi seçin.")
        return
    t = acik[acik["sozlesme_id"] == sid]
    if t.empty:
        st.success("Bu sözleşmenin açık taksiti yok. Yine de tahsilat girerseniz tutar velinin alacağı olarak kalır.")
    else:
        tg, cc = tl_sutun(t.assign(arac=t["arac"].map(kv.ARACLAR), sira=t["sira"].map(sira_adi), vade=t["vade"].map(kb.tr_tarih))[["sira", "vade", "tutar", "odenen", "kalan", "gecikme", "arac"]].rename(columns={
            "sira": "Sıra", "vade": "Vade", "tutar": "Tutar", "odenen": "Ödenen", "kalan": "Kalan", "gecikme": "Gecikme (gün)", "arac": "Planlanan araç"}),
            ["Tutar", "Ödenen", "Kalan"])
        st.dataframe(tg, hide_index=True, width="stretch", column_config=cc)
        st.caption(f"Açık borç: **{kv.tl(int(t['kalan'].sum()))} TL** · vadesi geçmiş: **{kv.tl(int(t[t['gecikme'] > 0]['kalan'].sum()))} TL**. "
                   "Tahsilat, vadesi en eski taksitten başlayarak dağıtılır.")
    _mahsup_bolumu(con, sid, t)
    if tema.okul_yili_mi():
        sol, sag = st.columns([1.25, 1], gap="medium")
        with sol:
            _tahsilat_formu(con, sirket, sid, t, th_anahtar, _kusak, sag)
    else:
        _tahsilat_formu(con, sirket, sid, t, th_anahtar, _kusak)


def _makbuz_onizleme(con, sid, t, tarih, tutar, arac, aciklama, yer=None):
    acilir = None
    if yer is None:
        acilir = yer = st.expander("Makbuzun ön izlemesi", icon=":material/receipt_long:", key="th_onizleme", on_change="rerun")
        if not acilir.open:
            return
    with yer:
        if acilir is None:
            st.subheader("Makbuzun ön izlemesi", anchor=False)
        if not tutar:
            st.caption("Tutarı yazınca makbuz burada görünür.")
            return
        st.iframe(kb.makbuz_onizleme_html(kb.makbuz_onizleme_bloklari(con, K(), sid, tarih, tutar, arac, aciklama, t)), height=370)
        st.caption("Kaydedilmedi. Makbuz numarası kayıtta verilir; yazdırma kayıttan sonra açılır.")


def _tahsilat_formu(con, sirket, sid, t, th_anahtar, _kusak, onizleme_yeri=None):
    c = st.columns(4) if onizleme_yeri is None else st.columns(2) + st.columns(2)
    with c[0]:
        tutar = tutar_gir("Tahsil edilen tutar (TL)", f"th_tutar|{sid}", int(t.iloc[0]["kalan"]) if len(t) else None)
    _serbest = km.geri_tarih_serbest(K())
    tarih = c[1].date_input("Tarih", value=date.today(), min_value=alt_sinir(con, sirket), max_value=date.today(), format="DD.MM.YYYY",
                            key="th_tarih" if _serbest else "th_tarih_bugun",
                            disabled=not _serbest, help=None if _serbest else "Tahsilat alındığı gün girilir; geçmiş tarihli tahsilatı Muhasebe girer.")
    if not _serbest:
        tarih = date.today()
    _planli = str(t.iloc[0]["arac"]) if len(t) and t.iloc[0]["arac"] in kv.ARACLAR else "nakit"
    arac = c[2].selectbox("Ödeme aracı", list(kv.ARACLAR), index=list(kv.ARACLAR).index(_planli), format_func=kv.ARACLAR.get, key=f"th_arac|{sid}")
    cek, hesap = None, None
    with c[3]:
        if arac == "cek":
            st.caption("Çek, çek portföyüne girer.")
        else:
            hesap = hesap_sec(con, sirket, "Paranın girdiği hesap", f"th_hesap|{arac}",
                              ("pos",) if arac in ("kart", "kart_taksit") else ("kasa",) if arac == "nakit" else ("banka", "kasa"))
    if arac == "cek":
        k1, k2, k3 = st.columns(3)
        cek = {"no": k1.text_input("Çek no", key="th_cek_no" + G()), "banka": k2.text_input("Banka", key="th_cek_banka" + G()),
               "vade": k3.date_input("Çekin vadesi", value=date.today(), format="DD.MM.YYYY", key="th_cek_vade")}
    aciklama = st.text_input("Açıklama (isteğe bağlı)", key="th_aciklama" + G())
    benzer = km.mukerrer_tahsilatlar(con, sid, tarih, tutar) if tutar else []
    mukerrer_onay = False
    acik_borc = int(t["kalan"].sum()) if len(t) else 0
    fazla_onay = True
    if tutar and not km.sozlesme_borcu_var(con, sid):
        st.warning("Bu sözleşmenin tutarı 0 TL (tam burslu / ücretsiz): veliden alınacak ücret yok. Tahsilat velinin alacağı olarak kalır, kendiliğinden "
                   "kapanmaz" + (" (dönem başlamadan alınan tutar 340 hesabında bekler)" if ka.gelir_kipi(con) == "kayit" else "")
                   + ". Yanlış öğrenci seçilmediğinden emin olun; tutar fazla alındıysa Tahsilat › İade ile geri ödeyin.")
    if tutar and tutar > acik_borc:
        st.warning(f"Tutar açık borçtan {kv.tl(tutar - acik_borc)} TL fazla; fazlası velinin alacağı olarak kalır. Yazım hatası olmadığından emin olun. "
                   "Alacak sonra bu ekrandaki “Alacağı taksite mahsup et” bölümüyle açık bir taksite (kardeşin ya da gelecek yılın taksiti dahil) mahsup "
                   "edilir ya da Tahsilat › İade ile geri ödenir.")
        fazla_onay = st.checkbox("Tutar doğru, fazlası veliye alacak yazılsın", key=f"th_fazla|{sid}|{tutar}" + G())
    if benzer:
        st.warning("Bu sözleşmeye aynı tutarda yakın tarihli tahsilat var: "
                   + "; ".join(f"{kb.tr_tarih(b['tarih'])} · makbuz {b['belge_no']} · {kv.ARACLAR.get(b['arac'], b['arac'])} · giren {b['kullanici']}"
                               for b in benzer) + ". Aynı ödemeyi ikinci kez girmediğinizden emin olun.")
        mukerrer_onay = st.checkbox("Mükerrer değil, ayrı bir ödeme", key=f"th_mukerrer|{sid}|{tutar}" + G())
    _soz_gunu = km.sozlesmeden_once(con, sid, tarih)
    once_onay = False
    if _soz_gunu:
        st.warning(f"Tahsilat tarihi ({tarih:%d.%m.%Y}) sözleşme tarihinden ({kb.tr_tarih(_soz_gunu)}) önce. Tarihi denetleyin.")
        once_onay = st.checkbox("Tarih doğru, tahsilat sözleşmeden önce alındı", key=f"th_once|{sid}|{tarih}" + G())
    if not nakit_siniri_uygun(con, arac, tutar, f"th_nakit|{sid}|{tutar}" + G()):
        fazla_onay = False
    if st.button("Tahsilatı kaydet", type="primary", key="th_kaydet" + G(), disabled=tutar is None or (bool(benzer) and not mukerrer_onay) or not fazla_onay
                 or (bool(_soz_gunu) and not once_onay)):
        ok, r = dene(km.tahsilat, con, K(), sid, tarih, tutar, arac, hesap, aciklama, None, cek, mukerrer_onay, once_onay)
        if ok:
            st.session_state["son_makbuz"] = (r[0], r[1], kb.tr_tarih(tarih.isoformat()))
            st.session_state["_git_durum"] = {"th_soz": None}
            st.session_state.pop(th_anahtar, None)
            st.session_state["th_soz_kusak"] = _kusak + 1
            for a in [x for x in st.session_state if x.startswith("th_tutar") or x in ("th_aciklama", "th_cek_no", "th_cek_banka")]:
                st.session_state.pop(a, None)
            yenile()
    _makbuz_onizleme(con, sid, t, tarih, tutar, arac, aciklama, onizleme_yeri)


def _mahsup_bolumu(con, sid, t):
    hedefler = t[t["arac"] != "senet"] if len(t) else t
    if not len(hedefler) or not kv.izin(K(), "tahsilat_yaz"):
        return
    kaynaklar = km.mahsup_kaynaklari(con, sid, SUBELER(con))
    if km.mahsup_baska_sube(con, sid, SUBELER(con)):
        st.caption("Bu velinin başka bir şubede alacağı var; mahsup için yöneticinize başvurun.")
    if not kaynaklar:
        return
    with st.expander(f"Alacağı taksite mahsup et (velinin mahsup edilebilir alacağı: {kv.tl(sum(x['tutar'] for x in kaynaklar))} TL)"):
        st.caption("Para alınmaz; kasa, banka ve velinin cari toplamı değişmez.",
                   help="Velinin fazla ödemesi (ya da ayrılan kardeşin alacağı) seçilen taksitin borcundan düşülür. Yanlış yapılan mahsubu Muhasebe / Yönetici "
                        "velinin cari ekstresinden iptal eder.")
        m = st.columns(3)
        kaynak = m[0].selectbox("Alacağın olduğu sözleşme", [x["id"] for x in kaynaklar], key=f"mh_kaynak|{sid}",
                                format_func=lambda i: next(f"{x['ogrenci']} · {x['no']} · {kv.tl(x['tutar'])} TL" for x in kaynaklar if x["id"] == i))
        taksit = m[1].selectbox("Mahsup edilecek taksit", [int(x) for x in hedefler["id"]], key=f"mh_taksit|{sid}",
                                format_func=lambda i: next(f"{sira_adi(r.sira)} · {kb.tr_tarih(r.vade)} · kalan {kv.tl(int(r.kalan))} TL"
                                                           for r in hedefler.itertuples() if int(r.id) == i))
        en_cok = min(next(x["tutar"] for x in kaynaklar if x["id"] == kaynak), int(hedefler[hedefler["id"] == taksit]["kalan"].sum()))
        with m[2]:
            tutar = tutar_gir("Mahsup tutarı (TL)", f"mh_tutar|{sid}|{kaynak}|{taksit}", en_cok)
        if st.button("Mahsup et", key=f"mh_kaydet|{sid}" + G(), disabled=not tutar):
            if dene(km.mahsup, con, K(), kaynak, taksit, tutar, date.today(), basari="Alacak taksite mahsup edildi.")[0]:
                yenile()


def nakit_siniri_uyarisi(con, tutar, ad="Nakit tutar"):
    try:
        sinir = int(round(float(str(kv.ayar(con, "nakit_siniri") or kv.VARSAYILAN_AYARLAR["nakit_siniri"]).replace(".", "").replace(",", ".")) * 100))
    except ValueError:
        sinir = 0
    if not tutar or not sinir or tutar <= sinir:
        return False
    st.warning(f"{ad} {kv.tl(sinir)} TL sınırını aşıyor. Bu tutarın üstündeki tahsilat banka ya da PTT aracılığıyla yapılmalıdır "
               "(VUK md. 257 tebliği; aksi özel usulsüzlük cezasıdır). Mümkünse havale / EFT ya da kartla alın.")
    return True


def nakit_siniri_uygun(con, arac, tutar, anahtar):
    if arac != "nakit" or not nakit_siniri_uyarisi(con, tutar):
        return True
    return st.checkbox("Nakit alındı; durumu biliyorum", key=anahtar)


def _taksit_takibi(con, sirket):
    kisit = SUBELER(con)
    acik = km.taksit_durumu(con, sirket_id=sirket, yalniz_acik=True, sube_idler=kisit)
    if acik.empty:
        st.success("Açık taksit yok.")
        import alacak_takip_sayfa
        alacak_takip_sayfa.defter_bolumu(con, sirket)
        return
    gun = st.slider("Kaç gün içinde vadesi gelecekler de gösterilsin?", 0, 60, 15)
    sinir = (date.today() + pd.Timedelta(days=gun)).isoformat() if gun else date.today().isoformat()
    g = acik[(acik["gecikme"] > 0) | (acik["vade"] <= sinir)]
    tutar_gorur = kv.izin(K(), "tutar_gor")
    ozet([("Geciken taksit", int((acik["gecikme"] > 0).sum())),
          ("Vadesi geçmiş", kv.tl(int(acik[acik["gecikme"] > 0]["kalan"].sum()), False) + " TL" if tutar_gorur else None),
          ("Açık toplam", kv.tl(int(acik["kalan"].sum()), False) + " TL" if tutar_gorur else None)])
    g = g.reset_index(drop=True)
    import alacak_takip
    import alacak_takip_sayfa
    at_gor = alacak_takip.gorebilir(K())
    son_ = alacak_takip.son_gorusmeler(con, K(), sirket, kisit) if at_gor else {}
    tg, cc = tl_sutun(g.assign(arac=g["arac"].map(kv.ARACLAR), vade=g["vade"].map(kb.tr_tarih), sira=g["sira"].map(sira_adi),
                               gorusme=[alacak_takip.satir_ozeti(son_.get((int(v_), int(s_)))) for v_, s_ in zip(g["veli_id"], g["sozlesme_id"])])[
        ["vade", "gecikme", "ogrenci", "veli", "cep", "no", "sira", "kalan"] + (["gorusme"] if at_gor else []) + ["arac"]].rename(columns={
        "vade": "Vade", "gecikme": "Gecikme (gün)", "ogrenci": "Öğrenci", "veli": "Veli", "cep": "Telefon", "no": "Sözleşme No", "sira": "Taksit",
        "kalan": "Kalan", "arac": "Araç", "gorusme": "Son görüşme"}), ["Kalan"])
    sira = sutun_kipi("tk_sutun_kipi", list(tg.columns), ["Öğrenci", "Kalan", "Vade", "Gecikme (gün)"], ["Son görüşme", "Veli", "Telefon", "Sözleşme No"])
    sec = st.dataframe(tg, hide_index=True, width="stretch", height=380, column_config=sabitle(cc, "Öğrenci"), on_select="rerun", selection_mode="single-row",
                       key=f"tk_tablo|{gun}" + G(), column_order=sira)
    if sec.selection.rows:
        r_ = g.iloc[sec.selection.rows[0]]
        k1, k2, k3 = st.columns([3, 1, 1], vertical_alignment="center")
        k1.markdown(f"**{r_['ogrenci']}** · {r_['veli']} · {r_['cep'] or 'telefon yok'}")
        if kv.izin(K(), "tahsilat_yaz") and k2.button("💳 Tahsilat gir", key="tk_th", width="stretch"):
            git("tahsilat", "Tahsilat gir", th_soz=int(r_["sozlesme_id"]))
        if k3.button("👤 Öğrenci kartı", key="tk_kart", width="stretch"):
            git("kayit", "Öğrenci kartı", kart_ogrenci=int(r_["ogrenci_id"]))
        alacak_takip_sayfa.satir_bolumu(con, sirket, r_)
    else:
        st.caption("Tahsilat girmek" + (", görüşme eklemek" if at_gor else "") + " ya da öğrenci kartını açmak için bir satıra tıklayın.")
    alacak_takip_sayfa.defter_bolumu(con, sirket)
    if not tutar_gorur:
        _hatirlatma_bolumu(con, sirket, kisit)
        return
    st.markdown("**Veli bazında yaşlandırma**")
    ya, cc = tl_sutun(km.yaslandirma(con, sirket, sube_idler=kisit).drop(columns=["veli_id"]).rename(columns={
        "veli": "Veli", "vadesi_gelmemis": "Vadesi gelmemiş", "g1_30": "1–30 gün", "g31_60": "31–60 gün", "g61_90": "61–90 gün", "g90": "90+ gün",
        "toplam": "Toplam"}), ["Vadesi gelmemiş", "1–30 gün", "31–60 gün", "61–90 gün", "90+ gün", "Toplam"])
    st.dataframe(ya, hide_index=True, width="stretch", column_config=cc)
    st.download_button("⬇️ Excel olarak indir", ka.tutarli_xlsx_gec(K(), {"Taksitler": tg, "Yaşlandırma": ya}), file_name="acik_taksitler.xlsx", mime=XLSX, key="tk_excel",
                       on_click=_indirildi, args=("açık taksitler ve yaşlandırma",))
    _hatirlatma_bolumu(con, sirket, kisit)


def _hatirlatma_bolumu(con, sirket, kisit):
    import hatirlatma as hz
    import toplu_belge as tb
    if engel := hz.uygunsuz(con):
        st.warning(engel)
        return
    tb.bolum("✉️ Ödeme hatırlatma yazısı (seçilen veliler)", "hz", hz.gecikmis_veliler(con, sirket, kisit),
             lambda vid: hz.bloklar(con, sirket, vid, kisit), f"Odeme_hatirlatma_{date.today():%Y%m%d}",
             aciklama="Geciken taksiti olan velilere nazik bir hatırlatma yazısı: kurum başlığı, öğrenci, geciken taksitler, toplam ve ödeme bilgisi. "
                      "Seçilenler tek dosyada, her veli ayrı sayfadadır. Program SMS ya da e-posta göndermez; yazıyı siz yazdırırsınız. Metni "
                      "Kayıt ayarları › Sözleşme ve senet metni › “Veli borç hatırlatma yazısı”ndan değiştirebilirsiniz.",
             erisim=lambda: _erisim_cb("toplu dışa aktarım: ödeme hatırlatma yazısı", "liste", True), ek_imza=date.today().isoformat())


NOT_UYARISI = "Sağlık bilgisi ve başka özel nitelikli bilgi yazmayın."


def _iptal_makbuz_listesi(con, sirket, bas, bit):
    df = km.iptal_makbuzlari(con, sirket, bas, bit, SUBELER(con))
    if not kv.izin(K(), "tutar_gor"):
        df = df[df["giren"] == K()["ad"]].reset_index(drop=True)
    if df.empty:
        return
    with st.expander(f"🚫 İptal edilen makbuzlar ({len(df)})"):
        st.caption("Bu aralıkta alınmış ya da iptal edilmiş makbuzlar. Yalnız bilgidir; numaraları yeniden kullanılmaz, tahsilat toplamına katılmaz.")
        tg, cc = tl_sutun(df.assign(iptal_zamani=[f"{kb.tr_tarih(z[:10])} {z[11:16]}" if z else "" for z in df["iptal_zamani"]]).rename(columns={
            "makbuz": "Makbuz No", "tarih": "Tarih", "tutar": "Tutar", "veli": "Veli", "ogrenci": "Öğrenci", "sozlesme": "Sözleşme No", "giren": "Giren",
            "iptal_eden": "İptal eden", "iptal_zamani": "İptal zamanı", "neden": "Neden"}).drop(columns=["id", "sube_id", "sozlesme_id"]), ["Tutar"])
        st.dataframe(tg, hide_index=True, width="stretch", column_config=cc, key=f"tl_iptal|{bas}|{bit}",
                     column_order=["Makbuz No", "Tarih", "Tutar", "Öğrenci", "İptal eden", "İptal zamanı", "Neden", "Giren", "Veli", "Sözleşme No"])


def giris_zamani(z):
    z = str(z or "")
    return f"{kb.tr_tarih(z[:10])} {z[11:16]}".strip() if z else ""


def _tahsilat_listesi(con, sirket):
    bas, bit = arayuz.tarih_araligi("tl_bas", "tl_bit", date(kv.donem_bugun(), 9, 1))
    _iptal_makbuz_listesi(con, sirket, bas, bit)
    df = km.tahsilat_listesi(con, sirket, bas, bit, sube_idler=SUBELER(con))
    tutar_gorur = kv.izin(K(), "tutar_gor")
    if not tutar_gorur:
        df = df[df["kullanici"] == K()["ad"]].reset_index(drop=True)
        st.caption("Yalnız sizin girdiğiniz tahsilatlar listelenir (makbuzu yeniden yazdırmak için).")
    if df.empty:
        st.info("Bu aralıkta tahsilat yok.")
        return
    if tutar_gorur:
        ozet = df.groupby(df["arac"].map(kv.ARACLAR))["tutar"].sum()
        st.caption("Toplam **" + kv.tl(int(df["tutar"].sum())) + " TL** · " + " · ".join(f"{a} {kv.tl(int(t))}" for a, t in ozet.items()))
    durum_ = df["durum"].where(df["durum"] != "", df["cek_durumu"])
    tg, cc = tl_sutun(df.assign(arac=df["arac"].map(kv.ARACLAR), durum=durum_).rename(columns={
        "tarih": "Tarih", "makbuz": "Makbuz No", "veli": "Veli", "ogrenci": "Öğrenci", "sozlesme": "Sözleşme No", "arac": "Araç", "hesap": "Hesap",
        "tutar": "Tutar", "kullanici": "Giren", "giris": "Giriş zamanı", "durum": "Durum"}).assign(**{"Giriş zamanı": df["giris"].map(giris_zamani)}), ["Tutar"])
    tg = tg.drop(columns=["sozlesme_id", "sube_tarihi", "sube_zamani", "cek_durumu"] + ([] if (durum_ != "").any() else ["Durum"]), errors="ignore")
    sira = sutun_kipi("tl_sutun_kipi", [c for c in tg.columns if c != "id"], ["Öğrenci", "Tutar", "Tarih"] + [c for c in ("Durum",) if c in tg.columns] + ["Makbuz No"], ["Veli", "Araç", "Giriş zamanı"])
    if "Durum" in tg.columns:
        st.caption("İptal edilen tahsilat ve karşılıksız çek, işlem gününde eksi satırdır; tahsilat alındığı ayda kalır.")
    secim = st.dataframe(tg.drop(columns=["id"]), hide_index=True, width="stretch", height=360, on_select="rerun", selection_mode="single-row",
                         key=f"tl_tablo|{bas}|{bit}" + G(), column_config=sabitle(cc, "Öğrenci"), column_order=sira)
    if tutar_gorur:
        st.download_button("⬇️ Excel olarak indir", ka.tutarli_xlsx_gec(K(), {"Tahsilatlar": tg.drop(columns=["id"])}), file_name="tahsilatlar.xlsx", mime=XLSX, key="tl_excel",
                           on_click=_indirildi, args=("tahsilat listesi",))
    if secim.selection.rows and secim.selection.rows[0] < len(df):
        hid = int(df.iloc[secim.selection.rows[0]]["id"])
        if df.iloc[secim.selection.rows[0]]["durum"]:
            st.info(f"Bu satır: {df.iloc[secim.selection.rows[0]]['durum'].lower()}. Makbuzu yazdırılmaz ve yeniden iptal edilmez.")
            return
        st.markdown(f"**Makbuz {df.iloc[secim.selection.rows[0]]['makbuz']}**")
        belge_dugmeleri(kb.makbuz_bloklari(con, hid), f"Makbuz_{df.iloc[secim.selection.rows[0]]['makbuz']}", f"tlm|{hid}")
        _iptal_kutusu(con, hid, "Bu tahsilatı iptal et")
    import toplu_belge as tb
    tb.bolum("🖨️ Toplu yazdırma (seçilen makbuzlar tek dosyada)", "tmk",
             [(int(r.id), f"{r.makbuz or '–'} · {kb.tr_tarih(str(r.tarih))} · {r.ogrenci or r.veli or ''} · {kv.tl(int(r.tutar))} TL") for r in df.itertuples() if not r.durum],
             lambda h: kb.makbuz_bloklari(con, h), f"Makbuzlar_{bas:%Y%m%d}_{bit:%Y%m%d}",
             aciklama=f"Listedeki makbuzlardan seçtikleriniz tek Word dosyasında ya da tek yazdırılacak sayfada; her makbuz yeni sayfadan başlar. "
                      f"En çok {tb.SINIR} makbuz.",
             erisim=lambda: _erisim_cb("toplu dışa aktarım: makbuzlar", "liste", True), ek_imza=(str(bas), str(bit)))


def _iptal_kutusu(con, hid, etiket="Bu hareketi iptal et"):
    with st.expander(etiket):
        st.caption("Hareket silinmez; iptal olarak işaretlenir ve işlem günlüğüne yazılır.",
                   help="Luca'ya aktarılmışsa ya da ayı kapanmışsa bugünün tarihiyle ters kayıt atılır." if kv.duzey_acik(3) else None)
        with st.form(f"hipf|{hid}" + G(), border=False, enter_to_submit=False):
            neden = st.text_input("İptal nedeni", key=f"hip|{hid}" + G())
            onay = False
            if not kv.izin(K(), "onay"):
                st.caption("İptal yetkisi Muhasebe ve Yöneticidedir; makbuz / belge numarasıyla onlara bildirin.")
            bas = st.form_submit_button("İptal et", key=f"hipb|{hid}", disabled=not kv.izin(K(), "onay"))
        if bas:
            if dene(km.hareket_iptal, con, K(), hid, neden, onay, basari="Hareket iptal edildi.")[0]:
                yenile()


def _banka_plani(con, sirket):
    st.caption("Banka garantili taksit sistemleri (Vinov, OTS) için ödeme planı dosyası.",
               help="Veliyle anlaşılan ödeme planı bankaya verilecek dosya olarak çıkar. Sütunları Kayıt ayarları › Aktarım sütunları'ndan bankanın biçimine göre değiştirin.")
    c1, c2 = st.columns(2)
    donem = donem_kutusu("bp_donem", kutu=c1)
    arac = c2.selectbox("Ödeme aracı", [None] + list(kv.ARACLAR), index=1 + list(kv.ARACLAR).index("okul_odeme"), key="bp_arac",
                        format_func=lambda a: "Hepsi" if a is None else kv.ARACLAR[a])
    df = ka.banka_plani(con, sirket_id=sirket, donem=int(donem), arac=arac, sube_idler=kv.sube_kisiti(con, K()))
    if df.empty:
        st.info("Bu seçimde taksit yok. Ödeme planında aracı “Banka okul ödeme sistemi” olan taksitler burada listelenir.")
        return
    st.dataframe(ka._duzenle(df, con, "banka"), hide_index=True, width="stretch", height=320)
    if st.button("Banka dosyasını hazırla", key="bp_hazirla", disabled=not kv.izin(K(), "tahsilat_yaz")):
        ok, r = dene(ka.banka_dosyasi, con, K(), sirket_id=sirket, donem=int(donem), arac=arac)
        if ok:
            st.session_state["bp_dosya"] = r[0]
    if st.session_state.get("bp_dosya"):
        st.download_button("⬇️ Banka ödeme planını indir (Excel)", st.session_state["bp_dosya"], file_name=f"banka_odeme_plani_{donem}.xlsx", mime=XLSX, key="bp_indir",
                           on_click=_indirildi, args=("banka ödeme planı (kimlik no, telefon)",))


def _senet_iade_bolumu(con, sirket):
    ib = km.iade_bekleyen_senetler(con, sirket, kv.sube_kisiti(con, K()))
    st.markdown("**Veliye iade edilecek senetler**")
    if ib.empty:
        st.caption("Veliye iade edilmeyi bekleyen senet yok.")
        return
    st.caption("Senedi veliye verdikten sonra satırı seçip iadeyi kaydedin.",
               help="Taksiti ödenen senet veliye geri verilir ya da üzerine “ödendi” yazılarak iptal edilir. Borç bitince ya da sözleşme kapanınca kalan "
                    "senetler veliye teslim edilir.")
    g, cc = tl_sutun(ib[["vade", "senet_no", "veli", "ogrenci", "no", "tutar", "neden"]].rename(columns={
        "vade": "Vade", "senet_no": "Senet No", "veli": "Veli", "ogrenci": "Öğrenci", "no": "Sözleşme No", "tutar": "Tutar", "neden": "Neden"}),
        ["Tutar"])
    g["Vade"] = g["Vade"].map(kb.tr_tarih)
    secim = st.dataframe(g, hide_index=True, width="stretch", column_config=cc, on_select="rerun", selection_mode="single-row",
                         key="sn_iade" + G())
    if secim.selection.rows and kv.izin(K(), "muhasebe_yaz"):
        r = ib.iloc[secim.selection.rows[0]]
        c = st.columns([2, 3])
        gun = c[0].date_input("İade tarihi", value=date.today(), min_value=alt_sinir(con, sirket), max_value=date.today(), format="DD.MM.YYYY",
                              key=f"sn_iade_gun|{r['id']}")
        if c[1].button(f"Senet {r['senet_no'] or ''} veliye iade edildi", type="primary", key=f"sn_iade_kaydet|{r['id']}"):
            if dene(km.senet_iade_et, con, K(), int(r["id"]), gun, basari="Senedin iadesi kaydedildi.", kayit_gunu=gun)[0]:
                yenile()


def _onceki_aktarimlar(con, tur):
    liste = ka.aktarim_listesi(con, tur, K())
    if liste.empty:
        return
    adlar = {int(i): a for i, a in con.execute("SELECT id, dosya_adi FROM aktarimlar WHERE tur = ?", [tur])}
    with st.expander(f"Önceki dosyalar ({len(liste)}) – yeniden indir ya da geri al"):
        st.caption("Dosyayı indirmeden sayfa kapandıysa buradan yeniden indirin.",
                   help="Dosya Luca'ya / entegratöre hiç yüklenmediyse Yönetici aktarımı geri alabilir. Hareketler silinmez; yalnız “aktarıldı” işareti kalkar ve "
                        "hareket sonraki dosyaya yeniden girer.")
        k_ = K()
        for r in liste.itertuples():
            c1, c2, c3 = st.columns([4, 1.4, 1.4], vertical_alignment="center")
            durum_ = f" · **geri alındı** ({kb.tr_tarih(r.geri_alindi[:10])}, {r.geri_alan}: {r.geri_neden})" if r.geri_alindi else ""
            c1.markdown(f"#{r.id} · {kb.tr_tarih(r.zaman[:10])} {r.zaman[11:16]} · {r.kullanici} · {r.aciklama} · {r.adet} satır{durum_}")
            if r.dosya_var:
                c2.download_button("⬇️ İndir", _kendi_baglantisiyla(lambda c, i: ka.aktarim_dosyasi(c, i, k_)[0], int(r.id)),
                                   file_name=adlar.get(int(r.id)) or f"aktarim_{int(r.id)}.xlsx", mime=XLSX, key=f"ak_indir|{r.id}", width="stretch",
                                   on_click=_indirildi, args=(f"aktarım dosyası #{r.id}",))
            else:
                c2.caption("dosya saklanmamış")
            if not r.geri_alindi and kv.izin(K(), "yonetim"):
                with c3.popover("Geri al", width="stretch"):
                    neden = st.text_input("Neden", key=f"ak_neden|{r.id}" + G(), placeholder="Örnek: dosya Luca'ya yüklenmedi")
                    if st.button("Aktarımı geri al", key=f"ak_geri|{r.id}", type="primary", disabled=not neden.strip()):
                        ok, n = dene(ka.aktarim_geri_al, con, K(), int(r.id), neden)
                        if ok:
                            st.session_state["kayit_ileti"] = f"Aktarım #{r.id} geri alındı ({n} satır yeniden aktarılabilir)."
                            yenile()


AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def sayfa_kayit_ayar(ana, surum, durum, f):
    yalniz_sifre = not kv.izin(K(), "yonetim") and not kv.izin(K(), "muhasebe_yaz")
    st.title("Şifremi Değiştir" if yalniz_sifre else "Kayıt Ayarları")
    con = kv.baglan()
    try:
        ileti()
        if not kv.izin(K(), "yonetim"):
            st.caption("Ayarları Yönetici yapar. Burada kendi şifrenizi değiştirebilirsiniz.")
            _mh = kv.izin(K(), "muhasebe_yaz")
            adlar = ["Şifremi değiştir"] + (["İşlem günlüğü", "Hesap planı"] if _mh else [])
            t = sekmeler(adlar, "sk_ayar")
            with t[0]:
                _kullanicilar(con)
                if not kv.izin(K(), "analiz"):
                    import tema
                    st.divider()
                    tema.secim_kutusu(K(), on="tema_k")
            if _mh:
                with t[1]:
                    _gunluk_yedek(con)
            return
        modul_ayar_baglantilari("kayit_ayar")
        _hp = kv.ay_kapanisi_acik()
        adlar = ["Kurum", "Ücretler", "İndirimler", "Parametreler", "Sözleşme ve senet metni", "Aktarım sütunları", "İşlem günlüğü ve yedek",
                 "Kişisel veriler (KVKK)"] + (["Hesap planı"] if _hp else []) + ["Şifremi değiştir"]
        t = dict(zip(adlar, sekmeler(adlar, "sk_ayar")))
        with t["Kişisel veriler (KVKK)"]:
            _kvkk(con)
        with t["Şifremi değiştir"]:
            _kullanicilar(con)
        with t["Kurum"]:
            _kurum(con)
        with t["Ücretler"]:
            _ucretler(con)
        with t["İndirimler"]:
            _indirimler(con)
        with t["Parametreler"]:
            _parametreler(con)
        with t["Sözleşme ve senet metni"]:
            _metin(con)
        with t["Aktarım sütunları"]:
            _sutunlar(con)
        with t["İşlem günlüğü ve yedek"]:
            _gunluk_yedek(con)
    finally:
        con.close()


def sifremi_degistir(con):
    st.markdown("**Kendi şifrenizi değiştirin**")
    with st.form("ku_form" + G(), border=False):
        c = st.columns(3)
        eski = c[0].text_input("Mevcut şifre", type="password", key="ku_eski" + G(), autocomplete="current-password")
        y1 = c[1].text_input("Yeni şifre", type="password", key="ku_y1" + G(), help=kv.SIFRE_KURALI, autocomplete="new-password")
        y2 = c[2].text_input("Yeni şifre (tekrar)", type="password", key="ku_y2" + G(), autocomplete="new-password")
        gonder = st.form_submit_button("Şifremi değiştir", key="ku_degistir")
    if gonder:
        if not kv.sifre_dogru(con, K()["ad"], eski):
            st.error("Mevcut şifre yanlış.")
        elif y1 != y2:
            st.error(sifre_farki(y1, y2))
        elif dene(kv.sifre_degistir, con, K()["ad"], y1, basari="Şifreniz değişti.")[0]:
            K().pop("sifre_imza", None)
            yenile()


def _kullanicilar(con):
    sifremi_degistir(con)
    if kv.izin(K(), "yonetim"):
        st.divider()
        st.info("Kullanıcı ekleme, rol ve şube ataması, şifre sıfırlama, açık oturumlar ve yedek **Ayarlar** sayfasındadır "
                "(Kullanıcılar ve roller · Şifre ve yedek).")
        if st.button("Ayarlar › Kullanıcılar ve roller'e git", key="ku_ayara_git"):
            git("ayarlar")


ROL_YETKILERI = {
    "yonetici": (["Bütün sayfalar ve işlemler", "Kullanıcı ekler, rol ve şube atar, şifre sıfırlar", "Kurum, şube, ücret, indirim ve parametre ayarları",
                  "Kapalı ayın kilidini açar, yedekten geri yükler", "Fatura analizi, bütçe ve planlama"], []),
    "muhasebe": (["Öğrenci, sözleşme ve tahsilat", "Kasa, banka, POS, virman, gider belgeleri", "Cariler, çek ve senet, banka mutabakatı",
                  "Sınırı aşan indirimi onaylar, iptal ve iade yapar", "Luca aktarımı, ay kapanışı, mizan ve defterler", "Stok ve ürün tahsilatı",
                  "Fatura analizi ve bütçe sayfaları"], ["Kullanıcı ve kurum ayarları", "Kapalı ayın kilidini açma"]),
    "kayit": (["Öğrenci ve veli kaydı, sözleşme ve ödeme planı", "Sınır içindeki sözleşmeyi onaylar", "Tahsilat girer, makbuz yazdırır",
               "Geciken taksitleri ve görüşmeleri izler", "Ürün teslimi"],
              ["Kasa, banka, cari ve muhasebe sayfaları", "Kurumun toplam tutarları", "Fatura analizi ve bütçe", "İptal, iade, ayarlar"]),
    "on_kayit": (["Öğrenci ve veli girer", "İndirimli fiyatla taslak sözleşme açar"],
                 ["Onay ve tahsilat", "Tutar toplamları", "Muhasebe ve analiz sayfaları"]),
    "izleyici": (["Bütün sayfaları görür (öğrenci, muhasebe, analiz, raporlar)", "Rapor ve Excel indirir"], ["Hiçbir kayıt giremez ve değiştiremez"]),
    "mudur_yardimcisi": (["Ders programı hazırlar ve yayınlar", "Öğretmen yokluğu girer, ikame atar", "Puantaj ve ders saatleri",
                          "Telefondan kullanım (boş ders kartları)"],
                         ["Öğrenci, veli, sözleşme ve tutarlar", "Ek ders ücretleri", "Muhasebe ve analiz sayfaları"]),
    "destek": (["Kıyafet / kırtasiye gibi ürünleri öğrenciye teslim eder (telefondan)", "Aynı gün, kendi yaptığı, ödenmemiş teslimi iade alır",
                "Kendi teslimlerinin gün sonu listesi"],
               ["Fiyat değiştirme, maliyet ve stok değeri", "Tahsilat ve veli borcu", "Diğer bütün sayfalar"]),
    "asci": (["Gelen malı teslim alır (e-İrsaliye onayı ya da elle giriş, telefondan)", "Yemekhane deposunu ve malzeme fiyatlarını görür",
              "Malzeme kartı açar, açılış sayımını girer", "Şubeye bağlanırsa yalnız kendi mutfağının deposu"],
             ["Öğrenci, veli, sözleşme ve tutarlar", "Kasa, banka, cari ve muhasebe sayfaları", "Açılış fiyatı onayı, depo ve hesap ayarları"]),
}


ROL_DUZEY12 = {
    "Kapalı ayın kilidini açar, yedekten geri yükler": "Yedekten geri yükler",
    "Kasa, banka, POS, virman, gider belgeleri": "", "Cariler, çek ve senet, banka mutabakatı": "",
    "Luca aktarımı, ay kapanışı, mizan ve defterler": "", "Kapalı ayın kilidini açma": "",
    "Kasa, banka, cari ve muhasebe sayfaları": "",
}


def rol_bilgisi(rol):
    yap, yapma = ROL_YETKILERI.get(rol, ([], []))
    if not kv.ay_kapanisi_acik():
        yap = [ROL_DUZEY12.get(x, x) for x in yap if ROL_DUZEY12.get(x, x)]
        yapma = [ROL_DUZEY12.get(x, x) for x in yapma if ROL_DUZEY12.get(x, x)]
    with st.container(border=True):
        st.markdown(f"**{kv.ROLLER.get(rol, rol)}** rolü")
        st.markdown("\n".join(f"- ✅ {x}" for x in yap) or "–")
        if yapma:
            st.markdown("**Göremez / yapamaz**\n" + "\n".join(f"- ⛔ {x}" for x in yapma))


def kullanici_yonetimi(con):
    if not kv.izin(K(), "yonetim"):
        st.info("Kullanıcıları Yönetici tanımlar.")
        return
    oturumlar = st.session_state.get("oturum_sozlugu")
    if oturumlar is not None:
        import time as _t
        acik = [(a, o) for a, o in list(oturumlar.items()) if _t.time() - o.get("nabiz", 0) < 120]
        st.divider()
        st.markdown(f"**Açık oturumlar** ({len(acik)})")
        st.caption("Şu an programı kullanan kişiler ve bağlandıkları bilgisayar. Tanımadığınız bir adres görürseniz oturumu kapatın ve "
                   "o kullanıcının şifresini sıfırlayın.")
        import hashlib as _hl
        for anahtar, o in sorted(acik, key=lambda x: -x[1].get("son", 0)):
            ot_kimlik = _hl.sha256(str(anahtar).encode("utf-8")).hexdigest()[:10]
            c = st.columns([2, 2, 2, 1])
            c[0].write(f"**{o['k']['ad']}** · {kv.ROLLER.get(o['k']['rol'], '')}")
            c[1].write(f"Adres: {o.get('adres') or 'bu bilgisayar'}")
            c[2].write("Son işlem: " + __import__("datetime").datetime.fromtimestamp(o.get("son", 0)).strftime("%H:%M"))
            if anahtar != st.session_state.get("kullanici_anahtari") and c[3].button("Kapat", key=f"ot_kapat|{ot_kimlik}"):
                oturumlar.pop(anahtar, None)
                kv.gunluk(con, K()["ad"], "Oturum kapatıldı", o["k"]["ad"], None, f"adres {o.get('adres') or 'yerel'}"); con.commit()
                st.session_state["kayit_ileti"] = f"{o['k']['ad']} kullanıcısının oturumu kapatıldı."
                yenile()
    with st.expander("Başka bilgisayardan bağlanma (istemci kurulumu)"):
        import ag
        b_ = ag.sertifika_bilgisi()
        if not b_:
            st.info("Ağdan kullanım için sunucu bilgisayarda “Sunucu Başlat (ağdan kullanım)” kısayolunu bir kez çalıştırın; şifreli bağlantı sertifikası "
                    "orada üretilir. Sonra bu bölümden istemci kurulum dosyası indirilebilir.")
        else:
            st.markdown("Diğer bilgisayarların adresi: " + " · ".join(f"`{a}`" for a in ag.adresler_metni(b_))
                        + f"  \nSertifika parmak izi: `{b_['parmak_izi']}` · geçerlilik: {kb.tr_tarih(b_['bitis'])}")
            st.caption(f"Kurulum dosyası o bilgisayara program kurmaz ve veri yazmaz; masaüstüne “{ag.istemci_urun_adi()}” kısayolu koyar.",
                       help="Yalnız kayıt alacak kişiye “Ön kayıt” rolü verin: mali bilgileri görmez, tahsilat giremez.")
            try:
                st.download_button("⬇️ İstemci kurulum dosyasını indir (zip)", lambda: ag.istemci_paketi(), file_name=f"{ag.ISTEMCI_KLASORU}.zip",
                                   mime="application/zip", key="ist_indir")
            except Exception as e:
                st.error(str(e))
    st.divider()
    st.markdown("**Kullanıcılar**")
    df = pd.read_sql_query("SELECT ad, tam_ad, rol, aktif, olusturma, subeler FROM kullanicilar ORDER BY ad", con)
    et = kv.kullanici_etkinligi(con)
    sb_ad = {r[0]: r[1] for r in con.execute("SELECT id, ad FROM subeler")}
    zaman = lambda z: pd.to_datetime(z, errors="coerce").strftime("%d.%m.%Y %H:%M") if z else "–"
    st.dataframe(df.assign(rol=df["rol"].map(kv.ROLLER), aktif=df["aktif"].map({1: "Açık", 0: "Kapalı"}),
                           olusturma=pd.to_datetime(df["olusturma"], errors="coerce").dt.strftime("%d.%m.%Y"),
                           subeler=df["subeler"].map(lambda s_: ", ".join(sb_ad.get(int(i), "?") for i in str(s_).split(",") if i.strip()) if s_ else "hepsi"),
                           son_giris=df["ad"].map(lambda a: zaman((et.get(a.lower()) or {}).get("son_giris"))),
                           son_islem=df["ad"].map(lambda a: zaman((et.get(a.lower()) or {}).get("son_islem"))),
                           islem=df["ad"].map(lambda a: (et.get(a.lower()) or {}).get("islem", 0)))
                 [["ad", "tam_ad", "rol", "aktif", "subeler", "son_giris", "son_islem", "islem", "olusturma"]].rename(columns={
        "ad": "Kullanıcı adı", "tam_ad": "Adı soyadı", "rol": "Rol", "aktif": "Durum", "subeler": "Şubeler", "son_giris": "Son giriş",
        "son_islem": "Son işlem", "islem": "İşlem sayısı", "olusturma": "Eklendi"}), hide_index=True, width="stretch",
                 column_config={"İşlem sayısı": arayuz.TAM, "Son giriş": st.column_config.TextColumn(width=130),
                                "Son işlem": st.column_config.TextColumn(width=130)})
    st.caption("Rol seçtiğinizde yanında o rolün yapabildikleri ve göremedikleri görünür.")
    st.markdown("**Yeni kullanıcı ekle**")
    with st.container(border=True):
        c1, c2 = st.columns(2)
        with c1:
            with st.form("ky_form" + G(), border=False):
                ad = st.text_input("Kullanıcı adı (boşluksuz)", key="ky_ad" + G(), autocomplete="off")
                tam = st.text_input("Adı soyadı", key="ky_tam" + G(), autocomplete="off")
                rol = st.selectbox("Rol", list(kv.acik_roller()), format_func=kv.ROLLER.get, key="ky_rol" + G())
                sifre = st.text_input(f"İlk şifre (en az {kv.EN_AZ_SIFRE} karakter)", type="password", key="ky_sifre" + G(), autocomplete="new-password",
                                      help="Basit bir şifre verebilirsiniz (ör. 123456). Kullanıcı ilk girişinde kendine özel, kolay tahmin "
                                           "edilemeyen bir şifre belirlemek zorundadır.")
                ekle = st.form_submit_button("Kullanıcıyı ekle", key="ky_ekle", type="primary")
            if ekle:
                if dene(kv.kullanici_ekle, con, ad, tam, rol, sifre, K()["ad"], basari=f"Kullanıcı eklendi: {ad}")[0]:
                    yenile()
        with c2:
            _bak = st.selectbox("Rolün yetkilerine bakın", list(kv.acik_roller()), format_func=kv.ROLLER.get, key="ky_rol_bak",
                                help="Yalnız bilgi içindir; yeni kullanıcının rolü soldaki formda seçilir.")
            rol_bilgisi(_bak)
    with st.expander("Kullanıcıyı değiştir / şifresini sıfırla"):
        c1, c2 = st.columns(2)
        with c1:
            sec = st.selectbox("Kullanıcı", list(df["ad"]), key="kd_ad")
            k = df.set_index("ad").loc[sec]
            _roller = list(kv.acik_roller()) + ([k["rol"]] if k["rol"] not in kv.acik_roller() else [])
            with st.form(f"kd_duzen|{sec}" + G(), border=False):
                yrol = st.selectbox("Rol", _roller, index=_roller.index(k["rol"]), format_func=kv.ROLLER.get, key=f"kd_rol|{sec}" + G())
                yaktif = st.checkbox("Hesap açık", value=bool(k["aktif"]), key=f"kd_aktif|{sec}" + G())
                kaydet_ = st.form_submit_button("Değişikliği kaydet", key="kd_kaydet")
        with c2:
            rol_bilgisi(k["rol"])
        if kaydet_:
            if dene(kv.kullanici_guncelle, con, sec, K()["ad"], yrol, yaktif, basari="Kullanıcı güncellendi.")[0]:
                yenile()
        sb_ = con.execute("SELECT id, ad FROM subeler ORDER BY ad").fetchall()
        if len(sb_) > 1 and yrol != "yonetici":
            mevcut_s = kv.sube_kisiti(con, {"ad": sec}) or []
            with st.form(f"kd_sube_form|{sec}" + G(), border=False):
                ysube = st.multiselect("Görebileceği şubeler (boş: hepsi)", [s["id"] for s in sb_], default=[i for i in mevcut_s if i in {s["id"] for s in sb_}],
                                       format_func=lambda i: next(s["ad"] for s in sb_ if s["id"] == i), key=f"kd_sube|{sec}" + G(),
                                       help="Şubeyle sınırlanan kullanıcı yalnız o şubelerin öğrencilerini, sözleşmelerini ve tahsilatını görür; kasa, banka, "
                                            "cari, çek, rapor ve fatura analizi sayfaları ona kapalıdır. Yeni şube ataması bir sonraki girişte menüye yansır.")
                sube_kaydet_ = st.form_submit_button("Şubeleri kaydet", key="kd_sube_kaydet")
            if sube_kaydet_:
                if dene(kv.sube_ata, con, K(), sec, ysube, basari="Kullanıcının şubeleri kaydedildi.")[0]:
                    yenile()
        with st.form(f"kd_form|{sec}" + G(), border=False):
            ys = st.text_input(f"Yeni şifre (en az {kv.EN_AZ_SIFRE} karakter; basit olabilir)", type="password", key=f"kd_sifre|{sec}" + G(), autocomplete="new-password",
                               help="Kullanıcı ilk girişinde kendine özel, kolay tahmin edilemeyen bir şifre belirler.")
            sifirla = st.form_submit_button("Şifreyi sıfırla", key="kd_sifirla")
        if sifirla:
            if dene(kv.sifre_degistir, con, sec, ys, K()["ad"], True, basari="Şifre sıfırlandı; kullanıcı ilk girişte değiştirecek.")[0]:
                yenile()
        if sec != K()["ad"] and kv.kullanici_kaydi_var(con, sec):
            st.divider()
            st.info(kv.KAYITLI_SILINMEZ)
        elif sec != K()["ad"]:
            st.divider()
            st.caption("Bu kullanıcının programda işlemi yok; hesap silinebilir. Silinen hesabın adı yeni bir kullanıcıya verilemez.")
            onay_sil = st.checkbox(f"“{sec}” hesabını kalıcı olarak silmek istiyorum", key=f"kd_sil_onay|{sec}" + G())
            if st.button("🗑️ Kullanıcıyı sil", key="kd_sil", disabled=not onay_sil):
                if dene(kv.kullanici_sil, con, K(), sec, basari=f"Kullanıcı silindi: {sec}")[0]:
                    yenile()


def _kurum(con):
    if yetki_yoksa_dur("yonetim"):
        return
    st.markdown("**Şirketler ve şubeler**")
    sb = pd.read_sql_query("SELECT si.ad AS Şirket, si.vkn AS 'Vergi No', su.ad AS Şube, su.okul_adi AS 'Sözleşmedeki okul adı', su.kod AS Kod "
                           "FROM sirketler si LEFT JOIN subeler su ON su.sirket_id = si.id ORDER BY si.ad, su.ad", con)
    if sb.empty:
        st.info("Henüz şirket yok. Önce aşağıdan şirketi, sonra şubesini (okulu) ekleyin.")
    else:
        st.dataframe(sb.fillna("–"), hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    with c1.expander("Şirket ekle"):
        ad = st.text_input("Şirketin unvanı", key="si_ad" + G()); vkn = st.text_input("Vergi no", key="si_vkn" + G())
        if st.button("Şirketi ekle", key="si_ekle") and ad.strip():
            if dene(kv.sirket_ekle, con, ad, vkn, K()["ad"], basari="Şirket eklendi; kasa ve çek hesapları açıldı.")[0]:
                yenile()
    sirketler = con.execute("SELECT id, ad FROM sirketler ORDER BY ad").fetchall()
    with c2.expander("Şube ekle"):
        if sirketler:
            sid = st.selectbox("Şirket", [s["id"] for s in sirketler], format_func=lambda i: next(s["ad"] for s in sirketler if s["id"] == i), key="su_sirket")
            ad = st.text_input("Şube adı", key="su_ad" + G()); okul = st.text_input("Sözleşmede yazacak okul adı", key="su_okul" + G(), placeholder="ÖZEL … OKULLARI")
            kod = st.text_input("Kısa kod (sözleşme numarasında kullanılır)", key="su_kod" + G(), max_chars=4)
            if st.button("Şubeyi ekle", key="su_ekle") and ad.strip():
                if dene(kv.sube_ekle, con, sid, ad, okul, kod, K()["ad"], basari="Şube eklendi.")[0]:
                    yenile()
    if sirketler:
        with st.expander("Şirketi ya da şubeyi düzelt"):
            st.caption("Yazım yanlışı, unvan ya da okul adı değişikliği için. Şube kodu değişirse yalnız bundan sonra verilecek sözleşme "
                       "numaraları yeni kodu taşır.")
            dz = st.selectbox("Şirket", [s["id"] for s in sirketler], format_func=lambda i: next(s["ad"] for s in sirketler if s["id"] == i), key="sd_sirket")
            sr = con.execute("SELECT ad, vkn FROM sirketler WHERE id = ?", [dz]).fetchone()
            k1, k2 = st.columns(2)
            y_ad = k1.text_input("Şirketin unvanı", value=sr["ad"], key=f"sd_ad|{dz}" + G()); y_vkn = k2.text_input("Vergi no", value=sr["vkn"] or "", key=f"sd_vkn|{dz}" + G())
            if st.button("Şirketi kaydet", key="sd_kaydet"):
                if dene(kv.sirket_guncelle, con, dz, y_ad, y_vkn, K()["ad"], basari="Şirket bilgisi güncellendi.")[0]:
                    yenile()
            sbl = con.execute("SELECT id, ad, okul_adi, kod FROM subeler WHERE sirket_id = ? ORDER BY ad", [dz]).fetchall()
            if sbl:
                st.divider()
                sb_id = st.selectbox("Şube", [s["id"] for s in sbl], format_func=lambda i: next(s["ad"] for s in sbl if s["id"] == i), key=f"sd_sube|{dz}")
                su = next(s for s in sbl if s["id"] == sb_id)
                k1, k2, k3 = st.columns([2, 3, 1])
                s_ad = k1.text_input("Şube adı", value=su["ad"], key=f"sd_sad|{sb_id}" + G())
                s_okul = k2.text_input("Sözleşmede yazacak okul adı", value=su["okul_adi"] or "", key=f"sd_sokul|{sb_id}" + G())
                s_kod = k3.text_input("Kısa kod", value=su["kod"] or "", key=f"sd_skod|{sb_id}" + G(), max_chars=4)
                if st.button("Şubeyi kaydet", key="sd_skaydet"):
                    if dene(kv.sube_guncelle, con, sb_id, s_ad, s_okul, s_kod, K()["ad"], basari="Şube bilgisi güncellendi.")[0]:
                        yenile()
    if sirketler:
        with st.expander("Kurum logosu (sözleşme, ödeme planı, makbuz ve senette çıkar)"):
            st.caption("PNG ya da JPG yükleyin; arka planı beyaz ya da saydam olan logo en iyi sonucu verir.",
                       help="Sözleşmenin ilk sayfasında solda Millî Eğitim Bakanlığı amblemi, sağda okulunuzun logosu yer alır. Ödeme planı, makbuz ve senedin "
                            "başında da logonuz çıkar.")
            lg_s = st.selectbox("Şirket", [s["id"] for s in sirketler], format_func=lambda i: next(s["ad"] for s in sirketler if s["id"] == i), key="lg_sirket")
            lg_subeler = con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? ORDER BY ad", [lg_s]).fetchall()
            lg_kime = st.selectbox("Logo hangi okul için?", [None] + [s["id"] for s in lg_subeler], key=f"lg_sube|{lg_s}",
                                   format_func=lambda i: "Şirketin bütün okulları" if i is None else next(s["ad"] for s in lg_subeler if s["id"] == i),
                                   help="Okula özel logo yüklenmişse o kullanılır; yoksa şirketin bütün okulları için yüklenen logo çıkar.")
            mevcut = kb.kurum_logosu(lg_kime, None) if lg_kime else kb.kurum_logosu(None, lg_s)
            k1, k2 = st.columns([1, 2])
            if mevcut:
                k1.image(mevcut, width=150)
                if k1.button("Logoyu kaldır", key="lg_sil"):
                    if dene(kb.logo_sil, con, K(), lg_s, lg_kime, basari="Logo kaldırıldı.")[0]:
                        yenile()
            else:
                k1.caption("Bu seçim için logo yüklenmemiş." + (" Şirket logosu kullanılır." if lg_kime and kb.kurum_logosu(None, lg_s) else ""))
            dosya = k2.file_uploader("Logo dosyası", type=["png", "jpg", "jpeg"], key="lg_dosya" + G())
            if dosya is not None and k2.button("Logoyu kaydet", type="primary", key="lg_kaydet"):
                if dene(kb.logo_kaydet, con, K(), dosya.getvalue(), lg_s, lg_kime, basari="Logo kaydedildi; belgelerde kendiliğinden çıkar.")[0]:
                    yenile()
    if sirketler:
        with st.expander("Bütçe bağı (şubeyi fatura analizindeki kuruma bağla)"):
            st.caption("Şube, fatura analizi ve Bütçe – Gerçekleşen'deki hangi kuruma / şubeye karşılık geliyorsa onu seçin.",
                       help="Bağlanınca bütçe planındaki gelir, öğrenci sözleşmeleri ve tahsilatla karşılaştırılır (Bütçe – Gerçekleşen ve ana sayfa).")
            birimler = _analiz_birimleri()
            for s in con.execute("SELECT su.id, su.ad, su.birim, si.ad AS sirket FROM subeler su JOIN sirketler si ON si.id = su.sirket_id "
                                 "ORDER BY si.ad, su.ad").fetchall():
                secenek = [""] + sorted(set(birimler) | ({s["birim"]} if s["birim"] else set()))
                y = st.selectbox(f"{s['ad']} ({s['sirket']})", secenek, index=secenek.index(s["birim"] or ""),
                                 format_func=lambda b: b or "— bağlı değil —", key=f"bb|{s['id']}")
                if (y or None) != (s["birim"] or None) and st.button("Bağı kaydet", key=f"bb_kaydet|{s['id']}"):
                    if dene(kr.sube_birim_yaz, con, K(), s["id"], y, basari="Bütçe bağı kaydedildi.")[0]:
                        yenile()
    st.markdown("**Kasa, banka ve POS hesapları**")
    hs = pd.read_sql_query("SELECT s.ad AS Şirket, h.ad AS Hesap, h.tur, h.komisyon AS 'Komisyon %', h.valor_gun AS 'Bankaya geçiş (gün)', "
                           "h.luca_kod AS 'Luca hesap kodu' FROM hesaplar h JOIN sirketler s ON s.id = h.sirket_id WHERE h.aktif = 1 ORDER BY 1, 3, 2", con)
    if hs.empty:
        st.info("Henüz hesap yok. Şirket eklenince kasa ve çek hesapları kendiliğinden açılır; banka ve POS hesaplarını siz eklersiniz.")
    else:
        st.dataframe((hs if kv.duzey_acik(3) else hs.drop(columns=["Luca hesap kodu"])).assign(tur=hs["tur"].map(kv.HESAP_TURLERI)).rename(columns={"tur": "Tür"}), hide_index=True, width="stretch",
                     column_config={"Komisyon %": st.column_config.NumberColumn(format="%.2f")})
    for sirket_adi, kod, adlar in kv.ortak_kodlu_hesaplar(con) if kv.duzey_acik(3) else ():
        st.warning(f"**{kod}** kodu {sirket_adi} şirketinde birden çok hesapta kullanılıyor: {', '.join(adlar)}. Luca'da hangi hesabın hareketi "
                   f"olduğu ayrılamaz. Her hesabı **Hesabı düzelt ya da kapat** bölümünden kendi alt hesap koduna çevirin (ör. {kod}.01, {kod}.02).")
    if sirketler:
        with st.expander("Hesap ekle"):
            c = st.columns(3)
            sid = c[0].selectbox("Şirket", [s["id"] for s in sirketler], format_func=lambda i: next(s["ad"] for s in sirketler if s["id"] == i), key="he_sirket")
            tur = c[1].selectbox("Tür", ["banka", "pos", "kasa"], format_func=kv.HESAP_TURLERI.get, key="he_tur")
            ad = c[2].text_input("Hesabın adı", key="he_ad" + G(), placeholder="Örnek: Vakıfbank TL, Kuveyt Türk POS")
            kom = gun = bagli = None
            if tur == "pos":
                c = st.columns(3)
                kom = c[0].number_input("Komisyon %", 0.0, 20.0, 0.0, step=0.1, key="he_kom"); gun = c[1].number_input("Bankaya geçiş (gün)", 0, 90, 1, key="he_gun")
                with c[2]:
                    bagli = hesap_sec(con, sid, "Bağlı banka hesabı", "he_bagli", ("banka",))
            luca = kv.hesap_alt_kodu(con, sid, tur) or ""
            if kv.duzey_acik(3):
                luca = st.text_input("Luca hesap kodu (alt hesap)", value=luca, key=f"he_luca|{sid}|{tur}" + G(),
                                 help="Program ana hesabın altında sıradaki alt hesabı önerir (ör. 102.01, 102.02). Luca'da bu banka için "
                                      "açtığınız alt hesabın kodu farklıysa onu yazın; iki hesap aynı koda yazılamaz.")
            if st.button("Hesabı ekle", key="he_ekle") and ad.strip():
                if dene(kv.hesap_ekle, con, sid, tur, ad, K()["ad"], kom, gun, bagli, luca.strip() or None, basari="Hesap eklendi.")[0]:
                    yenile()
        tum = con.execute("SELECT h.*, s.ad AS sirket FROM hesaplar h JOIN sirketler s ON s.id = h.sirket_id ORDER BY s.ad, h.aktif DESC, h.tur, h.ad").fetchall()
        with st.expander("Hesabı düzelt ya da kapat"):
            hid = st.selectbox("Hesap", [h["id"] for h in tum], key="hd_hesap", format_func=lambda i: next(
                (f"{h['sirket']} · " if len(sirketler) > 1 else "") + f"{h['ad']} ({kv.HESAP_TURLERI[h['tur']]})" + ("" if h["aktif"] else " – kapalı")
                for h in tum if h["id"] == i))
            h = next(x for x in tum if x["id"] == hid)
            c = st.columns(2)
            h_ad = c[0].text_input("Hesabın adı", value=h["ad"], key=f"hd_ad|{hid}" + G())
            h_luca = c[1].text_input("Luca hesap kodu", value=h["luca_kod"] or "", key=f"hd_luca|{hid}" + G()) if kv.duzey_acik(3) else h["luca_kod"] or ""
            h_kom = h_gun = h_bagli = None
            if h["tur"] == "pos":
                c = st.columns(3)
                h_kom = c[0].number_input("Komisyon %", 0.0, 20.0, float(h["komisyon"] or 0), step=0.1, key=f"hd_kom|{hid}" + G())
                h_gun = c[1].number_input("Bankaya geçiş (gün)", 0, 90, int(h["valor_gun"] or 0), key=f"hd_gun|{hid}" + G())
                bankalar = [x for x in tum if x["tur"] == "banka" and x["sirket_id"] == h["sirket_id"] and x["aktif"]]
                if bankalar:
                    h_bagli = c[2].selectbox("Bağlı banka hesabı", [x["id"] for x in bankalar], key=f"hd_bagli|{hid}" + G(),
                                             index=next((i for i, x in enumerate(bankalar) if x["id"] == h["bagli_hesap_id"]), 0),
                                             format_func=lambda i: next(x["ad"] for x in bankalar if x["id"] == i))
            h_aktif = st.checkbox("Hesap açık", value=bool(h["aktif"]), key=f"hd_aktif|{hid}" + G(),
                                  help="Kapatılan hesap seçim listelerinde görünmez; geçmiş hareketleri durur. Bakiyesi sıfır olmalıdır.")
            h_onay = kapali_kod_onayi(con, h["sirket_id"], (h_luca or "").strip() not in ("", (h["luca_kod"] or "").strip()), f"hd_onay|{hid}")
            if st.button("Hesabı kaydet", key="hd_kaydet"):
                if dene(kv.hesap_guncelle, con, hid, K()["ad"], h_ad, h_kom, h_gun, h_bagli, h_luca, h_aktif, h_onay, basari="Hesap bilgisi güncellendi.")[0]:
                    yenile()


def kapali_kod_onayi(con, sirket, degisti, anahtar):
    if not degisti:
        return False
    try:
        kv.kapali_kod_notu(con, sirket)
        return False
    except ValueError as e:
        st.warning(str(e))
        return st.checkbox("Kapalı aylar eski kodla kalsın, açık aylardan itibaren bu kod geçerli olsun", key=anahtar + G())


def _analiz_birimleri():
    try:
        import satis
        ana = vt.baglan()
        try:
            return sorted(set(vt.birimler(ana)) | set(satis.birimler(ana)))
        finally:
            ana.close()
    except Exception:
        return []


def _veli_ucret_listesi(con, sube, donem):
    with st.expander("🖨️ Veli ücret listesi (Word / yazdırılacak sayfa)"):
        st.caption("Seçili şube ve dönemin **kaydedilmiş** ilan ücretleri (yıllık, KDV dahil) ve altta seçtiğiniz indirimler yazılır.",
                   help="Ücretler sınıf sınıf, kalem kalem ve toplam olarak yazılır. Kardeş, personel çocuğu, başarı gibi kişiye özel indirimler varsayılan "
                        "olarak yazılmaz. Ödeme ve taksit bilgisi listede yer almaz.")
        if not con.execute("SELECT 1 FROM ilan_ucretleri WHERE sube_id = ? AND donem = ? AND tutar > 0", [sube, donem]).fetchone():
            st.info("Bu şube ve dönem için kaydedilmiş ilan ücreti yok. Yukarıdaki tabloya ücretleri yazıp **Ücretleri kaydet**'e basın.")
            return
        tum = ks.indirim_kalemleri(con, yalniz_acik=True)
        varsayilan = [i["id"] for i in kb.acik_indirimler(con)]
        ad = {i["id"]: f"{i['ad']} (%{float(i['oran']):g})".replace(".", ",") for i in tum}
        secim = st.multiselect("Listede yazılacak indirimler", list(ad), default=varsayilan, format_func=ad.get,
                               key=f"vul_ind|{sube}|{donem}", placeholder="İndirim yazılmasın")
        ok, bl = dene(kb.veli_ucret_listesi_bloklari, con, sube, donem, secim, yazma=False)
        if ok:
            belge_dugmeleri(bl, f"Ucret_Listesi_{donem}_{donem + 1}", f"vul|{sube}|{donem}")

def _ucretler(con):
    if yetki_yoksa_dur("yonetim"):
        return
    st.markdown("**İlan edilen ücretler** (yıllık, KDV dahil)")
    subeler = con.execute("SELECT id, ad FROM subeler ORDER BY ad").fetchall()
    if not subeler:
        st.info("Önce şube ekleyin.")
        return
    c = st.columns(2)
    sube = c[0].selectbox("Şube", [s["id"] for s in subeler], format_func=lambda i: next(s["ad"] for s in subeler if s["id"] == i), key="uc_sube")
    donem = donem_kutusu("uc_donem", kutu=c[1])
    kalemler = con.execute("SELECT id, kod, ad FROM kalemler WHERE aktif = 1 ORDER BY sira").fetchall()
    mevcut = {(r[0], r[1]): r[2] for r in con.execute("SELECT sinif, kalem_id, tutar FROM ilan_ucretleri WHERE sube_id = ? AND donem = ?", [sube, int(donem)])}
    tablo = pd.DataFrame([{"Sınıf": s, **{k["ad"].split(" Ücreti")[0]: mevcut.get((s, k["id"]), 0) / 100 for k in kalemler}} for s in ks.SINIFLAR])
    st.caption("Kayıt Ücreti planındaki uygulanan ücretleri buraya yazın; sözleşme açılırken sınıfın ücretleri buradan gelir. Kullanılmayan kalem 0 bırakılır.")
    import dosya_aktar as da
    import dosya_aktar_ekran as dae
    _sut, _ = ks.ilan_sutunlari(con)
    dae.bolum(f"ilan_ucretleri_{int(donem)}", _sut, ["Sınıf"], tablo.values.tolist(), lambda df: ks.ilan_ice_aktar(con, K(), sube, int(donem), df),
             baslik="Ücretleri Excel / CSV dosyasından içe aktar",
             aciklama="Şablon, seçili şube ve dönemin bugünkü ücretleriyle dolu iner; üzerinde değiştirip geri yükleyebilirsiniz. Tutarlar yıllık ve KDV dahildir.", con=con)
    _uc_s = [k["ad"].split(" Ücreti")[0] for k in kalemler]
    gir, uc_hata = arayuz.tutar_duzenle(tablo, _uc_s, hide_index=True, width="stretch", key=f"uc_tablo|{sube}|{donem}" + G(), disabled=["Sınıf"])
    if st.button("Ücretleri kaydet", type="primary", key="uc_kaydet", disabled=bool(uc_hata)):
        def yaz():
            for r in gir.to_dict("records"):
                ks.ilan_yaz(con, K(), sube, int(donem), r["Sınıf"], {k["id"]: kv.kurus(float(r[k["ad"].split(" Ücreti")[0]] or 0)) for k in kalemler})
        if dene(yaz, basari="İlan edilen ücretler kaydedildi.", baglanti=con)[0]:
            yenile()
    _asim = ks.ilan_artis_asimlari(con, sube, int(donem))
    if _asim:
        st.warning(f"{len(_asim)} ilan ücreti geçen yılın aynı sınıfına göre yasal artış sınırını aşıyor (sınırlar: Parametreler):\n\n"
                   + "\n".join(f"- {x}" for x in _asim))
    _veli_ucret_listesi(con, sube, int(donem))
    st.divider()
    st.markdown("**Sınıf kontenjanları** (ana sayfadaki doluluk için)")
    sbr = con.execute("SELECT birim FROM subeler WHERE id = ?", [sube]).fetchone()
    plan = _plan_gelirleri([sbr["birim"]], int(donem)).get(sbr["birim"]) if sbr and sbr["birim"] else None
    pk, _ = kr.kontenjan(con, -1, int(donem), plan[2] if plan else None)
    mk, kaynak = kr.kontenjan(con, sube, int(donem), plan[2] if plan else None)
    st.caption("Kontenjan, şube bütçeye bağlıysa Kayıt Ücreti planındaki sınıf öğrenci sayısından kendiliğinden gelir.",
               help="Bağ: Kurum › Bütçe bağı (şubenin Bütçe – Gerçekleşen'deki kurumu). Farklı olacaksa “Kontenjan” sütununu değiştirip kaydedin; boşaltıp "
                    "kaydederseniz plana döner.")
    kt_ = pd.DataFrame([{"Sınıf": s, "Plandan": pk.get(s), "Kontenjan": mk.get(s)} for s in ks.SINIFLAR])
    kg_ = st.data_editor(kt_, hide_index=True, width="stretch", key=f"kn_tablo|{sube}|{donem}|{kaynak}", disabled=["Sınıf", "Plandan"],
                         column_config={"Kontenjan": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
                                        "Plandan": st.column_config.NumberColumn(format="%d")})
    k1, k2 = st.columns(2)
    if k1.button("Kontenjanları kaydet", key="kn_kaydet"):
        yeni = {r["Sınıf"]: int(r["Kontenjan"]) for r in kg_.to_dict("records") if r["Kontenjan"] is not None and not pd.isna(r["Kontenjan"])}
        if yeni == pk:
            yeni = {}
        if dene(kr.kontenjan_yaz, con, K(), sube, int(donem), yeni, basari="Kontenjanlar kaydedildi.")[0]:
            yenile()
    if kaynak == "ayar" and k2.button("Elle girileni sil (plana dön)", key="kn_sil"):
        if dene(kr.kontenjan_yaz, con, K(), sube, int(donem), {}, basari="Kontenjan plana döndü.")[0]:
            yenile()
    st.divider()
    _luca = kv.duzey_acik(3)
    st.markdown("**Ücret kalemleri: KDV oranı" + (" ve Luca gelir hesabı" if _luca else "") + "**")
    kt = pd.read_sql_query("SELECT id, ad AS Kalem, kdv_oran AS 'KDV %', luca_kod AS 'Luca gelir hesabı' FROM kalemler ORDER BY sira", con)
    kt["Luca gelir hesabı"] = kt["Luca gelir hesabı"].fillna("").astype(str)
    st.caption("Luca gelir hesabı boş bırakılan kalem, Parametreler'deki genel gelir hesabına yazılır." if _luca else "Kalemlerin KDV oranları.",
               help="KDV oranı değiştirilirse yeni oran **bugünden itibaren** muhasebeleşir: bugünden sonraki fatura aylarında matrah aynı kalır, KDV yeni "
                    "oranla hesaplanır ve fark veliye yansıtılır (artışta borç, düşüşte iade). Önceki aylar eski oranla kalır.")
    kg = st.data_editor(kt, hide_index=True, width="stretch", key="uc_kalem" + G(), disabled=["Kalem"],
                        column_config={"id": None, **({} if _luca else {"Luca gelir hesabı": None})})
    _kod = lambda v: str(v or "").strip()
    _kod_degisen = {int(y["id"]): (_kod(e["Luca gelir hesabı"]), _kod(y["Luca gelir hesabı"])) for e, y in zip(kt.to_dict("records"), kg.to_dict("records"))
                    if _kod(e["Luca gelir hesabı"]) != _kod(y["Luca gelir hesabı"])}
    _kod_onay = kapali_kod_onayi(con, None, bool(_kod_degisen), "uc_kalem_onay")
    if st.button("Kalemleri kaydet", key="uc_kalem_kaydet"):
        def yaz():
            degisen = 0
            kod_notu = kv.kapali_kod_notu(con, None, _kod_onay) if _kod_degisen else ""
            for r in kg.to_dict("records"):
                degisen += bool(kv.kalem_kdv_yaz(con, K(), int(r["id"]), float(r["KDV %"] or 0), commit=False))
                con.execute("UPDATE kalemler SET luca_kod = ? WHERE id = ?", [(str(r["Luca gelir hesabı"] or "").strip() or None), int(r["id"])])
            kv.gunluk(con, K()["ad"], "Ücret kalemleri değişti", None, "; ".join(f"#{i}: {a or '–'}" for i, (a, _) in _kod_degisen.items()) or None,
                      ("; ".join(f"#{i}: {b or '–'}" for i, (_, b) in _kod_degisen.items()) + kod_notu) or None)
            farklar = ks.kdv_farklarini_esitle(con, K(), commit=False) if degisen else []
            con.commit()
            return degisen, farklar
        ok, sonuc_ = dene(yaz, baglanti=con)
        if ok:
            n, f_ = sonuc_
            ileti_ = "Kalemler kaydedildi." + (f" {n} kalemin KDV oranı bugünden itibaren değişti." if n else "")
            if n:
                if f_:
                    ileti_ += (f" KDV farkı {len(f_)} sözleşmenin veli hesabına yazıldı (toplam {kv.tl(sum(x for _, x in f_))} TL; artı tutar "
                               "“KDV farkı” taksiti olarak tahsil edilecekler listesine girdi, eksi tutar veliye iade edilecek alacaktır).")
            st.session_state["kayit_ileti"] = ileti_
            yenile()
    gc = pd.read_sql_query("SELECT k.ad AS Kalem, g.baslangic AS 'Geçerlilik başlangıcı', g.oran AS 'KDV %', g.yapan AS Değiştiren "
                           "FROM kdv_gecmisi g JOIN kalemler k ON k.id = g.kalem_id ORDER BY g.baslangic DESC", con)
    if not gc.empty:
        with st.expander(f"KDV oranı değişiklikleri ({len(gc)})"):
            st.dataframe(gc.assign(**{"Geçerlilik başlangıcı": gc["Geçerlilik başlangıcı"].map(kb.tr_tarih)}), hide_index=True, width="stretch")


def _indirim_etiketi(k):
    return f"{k['ad']} · %{k['oran']:g}".replace(".", ",") + ("" if k["aktif"] else " (kapalı)")


def _cesit_kutusu(anahtar, ad, deger=None):
    kodlar = list(ks.INDIRIM_CESITLERI)
    secim = st.selectbox(ks.CESIT_ADI, kodlar, index=kodlar.index(deger) if deger in kodlar else None, format_func=ks.INDIRIM_CESITLERI.get,
                         key=anahtar, placeholder="– seçin –",
                         help="Burs, liste fiyatı üzerinden toplam indirimdir: burslu öğrencide erken kayıt ve sadakat indirimi ayrıca uygulanmaz (büyük olan uygulanır); "
                              "öbür indirimler burstan sonra kalan tutara uygulanır.")
    oneri = ks.cesit_onerisi(ad) if ad and not secim else None
    if oneri:
        st.caption(f"Adına göre öneri: {ks.INDIRIM_CESITLERI[oneri]}. Seçim size aittir.")
    return secim


def _indirimler(con):
    if yetki_yoksa_dur("yonetim"):
        return
    st.markdown("**İndirim kalemleri**")
    st.caption("İndirimler burada bir kez tanımlanır; kayıt ekranında bu listeden seçilir, oran elle yazılmaz.",
               help="Aynı indirimin farklı bir oranı gerekiyorsa **yeni kalem** açın (ör. “Başarı %25”, “Başarı %50”). İstisnalar da birer kalemdir (ör. “Eksik "
                    "kontenjan indirimi”): kime, niçin uygulandığı açıklamasına yazılır ve raporda ayrıca görünür. Bir sözleşmede kullanılmış kalemin adı, "
                    "türü ve oranı değiştirilemez, kalem silinemez; yalnız kapatılır.")
    kalemler = ks.indirim_kalemleri(con)
    if not kalemler:
        st.info("Henüz indirim kalemi yok. Aşağıdan ekleyin; eklenenler “Yeni kayıt” ekranındaki indirim listesinde görünür.")
    else:
        _bosk = ks.cesidi_secilmemis(con)
        if _bosk:
            with st.container(border=True, key="cesit_ayar"):
                st.markdown(f"**{ks.CESIT_ADI}** – {len(_bosk)} indirim için seçilmedi")
                _cesit_toplu(con, _bosk, "ayar")
        tablo = pd.DataFrame([{"İndirim": k["ad"], "Sözleşme formundaki türü": ks.INDIRIM_TUR_ADLARI[k["tur"]], "Oran %": k["oran"],
                               ks.CESIT_ADI: ks.INDIRIM_CESITLERI.get(k["cesit"], "Seçilmedi").split(" (")[0],
                               "Kime, niçin uygulanır": k["kural"] or "–", "Kullanıldığı sözleşme": k["kullanim"],
                               "Durum": "Açık" if k["aktif"] else "Kapalı"} for k in kalemler])
        st.dataframe(tablo, hide_index=True, width="stretch",
                     column_config={"Oran %": st.column_config.NumberColumn(format="localized"),
                                    "Kullanıldığı sözleşme": st.column_config.NumberColumn(format="localized")})
    c1, c2 = st.columns(2)
    with c1.expander("Yeni indirim kalemi ekle", expanded=not kalemler):
        ad = st.text_input("İndirimin adı", key="ik_ad" + G(), placeholder="Örnek: Kardeş indirimi, Erken kayıt, Eksik kontenjan indirimi")
        k1, k2 = st.columns([2, 1])
        tur = k1.selectbox("Sözleşme formundaki türü", list(ks.INDIRIM_TUR_ADLARI), format_func=ks.INDIRIM_TUR_ADLARI.get, key="ik_tur" + G(),
                           index=list(ks.INDIRIM_TUR_ADLARI).index("diger"),
                           help="Bakanlığın sözleşme formunda kardeş, personel çocuğu, başarı ve şehit / gazi indirimleri ayrı satırdır; "
                                "bunların dışındakiler “Diğer indirimler” satırına adıyla yazılır.")
        oran = k2.number_input("Oran %", 0.0, 100.0, 0.0, step=1.0, key="ik_oran" + G())
        cesit = _cesit_kutusu("ik_cesit" + G(), ad)
        _uygun = _cesit_onayli("ik_cesit", ad, cesit)
        kural = st.text_input("Kime, niçin uygulanır? (isteğe bağlı; raporda görünür)", key="ik_kural" + G(),
                              placeholder="Örnek: 31 Mart'a kadar kesin kayıt yaptıranlara")
        if st.button("İndirimi ekle", type="primary", key="ik_ekle", disabled=not _uygun):
            if not cesit:
                st.error(f"“{ks.CESIT_ADI}” kutusundan seçin.")
            elif dene(ks.indirim_ekle, con, K(), ad, tur, oran, kural, cesit, basari="İndirim kalemi eklendi.")[0]:
                yenile()
    if kalemler:
        with c2.expander("Kalemi kapat, aç, düzelt ya da sil"):
            kid = st.selectbox("İndirim kalemi", [k["id"] for k in kalemler], key="id_kalem",
                               format_func=lambda i: next(_indirim_etiketi(k) for k in kalemler if k["id"] == i))
            k = next(x for x in kalemler if x["id"] == kid)
            kullanildi = bool(k["kullanim"])
            if kullanildi:
                st.caption(f"Bu kalem {k['kullanim']} sözleşmede kullanıldı: adı, formdaki türü ve oranı değiştirilemez; kapatılabilir, açıklaması ve burslu öğrencide nasıl sayılacağı düzeltilebilir.")
            d_ad = st.text_input("İndirimin adı", value=k["ad"], key=f"id_ad|{kid}" + G(), disabled=kullanildi)
            k1, k2 = st.columns([2, 1])
            d_tur = k1.selectbox("Sözleşme formundaki türü", list(ks.INDIRIM_TUR_ADLARI), format_func=ks.INDIRIM_TUR_ADLARI.get, key=f"id_tur|{kid}" + G(),
                                 index=list(ks.INDIRIM_TUR_ADLARI).index(k["tur"]), disabled=kullanildi)
            d_oran = k2.number_input("Oran %", 0.0, 100.0, float(k["oran"]), step=1.0, key=f"id_oran|{kid}" + G(), disabled=kullanildi)
            d_cesit = _cesit_kutusu(f"id_cesit|{kid}" + G(), d_ad, k["cesit"])
            if kullanildi and k["cesit"] and d_cesit != k["cesit"]:
                st.caption(":orange[Bu seçim bundan sonraki burslu sözleşmelerde geçerli olur; yürürlükteki sözleşmeler değişmez.]")
            _uygun = d_cesit == k["cesit"] or _cesit_onayli(f"id_cesit|{kid}", d_ad, d_cesit)
            d_kural = st.text_input("Kime, niçin uygulanır?", value=k["kural"] or "", key=f"id_kural|{kid}" + G())
            d_aktif = st.checkbox("Açık (yeni kayıtlarda seçilebilir)", value=bool(k["aktif"]), key=f"id_aktif|{kid}" + G())
            b1, b2 = st.columns(2)
            if b1.button("Değişikliği kaydet", key="id_kaydet", disabled=not _uygun):
                if dene(ks.indirim_guncelle, con, K(), kid, None if kullanildi else d_ad, None if kullanildi else d_tur,
                        None if kullanildi else d_oran, d_kural, d_aktif, d_cesit, basari="İndirim kalemi güncellendi.")[0]:
                    yenile()
            if b2.button("Kalemi sil", key="id_sil", disabled=kullanildi,
                         help="Yalnız hiç kullanılmamış kalem silinebilir." if kullanildi else None):
                if dene(ks.indirim_sil, con, K(), kid, basari="İndirim kalemi silindi.")[0]:
                    yenile()


PARAMETRELER = [
    ("indirim_siniri", "İndirim sınırı (%)", "İlan edilen eğitim ücretinin yüzdesi; burs dahil toplam indirimi bunu aşan sözleşme yetkili onayı ister (Yönetmelik md. 54)."),
    ("iade_kesinti", "Ayrılışta kesinti (%)", "Ayrılan öğrencide yıllık eğitim ücretinden kurumda kalan yüzde (Yönetmelik md. 56)."),
    ("fatura_ay_sayisi", "Fatura kesilen ay sayısı", "Yıllık tutar Eylül'den başlayarak kaç aya bölünüp faturalanır (varsayılan 10)."),
    ("oturum_bosta_dakika", "Hareketsizlikte kilit (dakika)", "Bu süre boyunca fare ve klavye kullanılmazsa program kendiliğinden "
     "kilitlenir ve yeniden şifre ister. 0 yazılırsa kilitlenmez (önerilmez)."),
    ("mahkeme", "Yetkili mahkeme", "Sözleşmede ve senette yazar (ör. İstanbul Anadolu)."),
    ("kademe_basi_siniflar", "Kademe başı sınıflar (artış sınırı uygulanmaz)", "Virgülle ayırın. Bu sınıflara geçen öğrenci yeni kayıt gibi "
     "fiyatlanır; yasal artış sınırı yalnız ara sınıfa devam edende uygulanır (Yönetmelik md. 53). Varsayılan: 1., 5. ve 9. Sınıf."),
    ("nakit_siniri", "Nakit tahsilat uyarı sınırı (TL)", "Bu tutarı aşan nakit tahsilatta banka / PTT aracılığı uyarısı çıkar (VUK mük. md. 257, "
     "459 s.n. Tebliğ; 2026: 30.000 TL). Tutar değişince buraya yazın."),
    ("fatura_siniri", "Fatura düzenleme sınırı (TL)", "Gider belgelerinde bu tutarı aşan perakende fiş (ÖKC) için “faturayla belgelenmeli” "
     "uyarısı çıkar (VUK md. 232; 2026: 12.000 TL, 588 s.n. Tebliğ). Her yıl yeniden değerleme oranıyla değişir; yeni tutarı buraya yazın."),
    ("ogretmen_saklama_yil", "Ayrılan öğretmenin adı en erken kaç yıl sonra silinir", "Puantaj ücretin dayanağıdır (5510 md. 86: 10 yıl). "
     "Varsayılan 10."),
    ("kvkk_eposta", "KVKK başvuru e-postası", "Aydınlatma metninde yazar."), ("kvkk_adres", "KVKK başvuru adresi", "Aydınlatma metninde yazar."),
    ("kamera_gun", "Güvenlik kamerası kayıtlarının saklama süresi (gün)", "Aydınlatma metninin “Saklama Süreleri” bölümünde yazar; kamera "
     "sisteminizin kayıtları gerçekte kaç gün tuttuğunu yazın. Boş bırakılırsa metinde boşluk (……) basılır."),
    ("luca_kasa", "Luca: kasa", ""), ("luca_banka", "Luca: banka", ""), ("luca_pos", "Luca: POS / kredi kartı alacakları", ""),
    ("luca_cek", "Luca: alınan çekler", ""), ("luca_verilen_cek", "Luca: verilen çekler", ""), ("luca_veli", "Luca: veliler (alıcılar)", ""),
    ("luca_tedarikci", "Luca: tedarikçiler (satıcılar)", ""), ("luca_gelir", "Luca: gelir", ""), ("luca_kdv", "Luca: hesaplanan KDV", ""),
    ("luca_gider", "Luca: gider", ""),
    ("luca_gelecek_ay", "Luca: gelecek aylara ait gelirler", "Yalnız “gelir aylara dağıtılsın” kipinde kullanılır (380 ya da 480)."),
    ("luca_avans", "Luca: alınan avanslar", "Dönem başlamadan (1 Eylül'den önce) yapılan tahsilat bu hesaba yazılır; dönemin ilk günü veli hesabına aktarılır. Ayrılan öğrencinin fazla ödemesi de iade edilene kadar buradadır (kayıt günü gelir kipi)."),
    ("luca_alacak_senet", "Luca: alacak senetleri", "Senetli taksitler sözleşme fişinde veli hesabından bu hesaba geçer; senet tahsil edilince kapanır."),
    ("luca_satis_iade", "Luca: satıştan iadeler (ayrılış)", "Ayrılan öğrencinin faturası kesilmiş ama hak edilmemiş (iade faturası çıkacak) tutarı; faturası kesilmemiş ayların geliri kendi gelir hesabından geri alınır."),
    ("luca_diger_gelir", "Luca: diğer gelirler", "Kasa ve banka › “Diğer gelir” (kira, vade geliri vb.)."),
    ("luca_indirilecek_kdv", "Luca: indirilecek KDV", "Gider belgelerinde (fiş, çalışan adına olmayan fatura) indirilecek KDV bu hesaba yazılır."),
    ("odenecek_kdv_hesabi", "Ödenecek KDV hesabı (isteğe bağlı)", "KDV'nin ödenecek vergiler içindeki alt hesabı (ör. 360.02). Nakit akışı, dönem başında önceki "
     "aydan kalan KDV borcunu açılış / devir fişindeki bu hesaptan okur. Boşsa 360'taki borcun KDV kısmı ayrılmaz, tahmine girmez."),
    ("luca_kart_borcu", "Luca: şirket kredi kartı", "“Şirket kredi kartı (borç)” türündeki hesapların varsayılan kodu (300 / 309 alt hesabı)."),
    ("luca_stopaj", "Luca: gelir vergisi stopajı", "SMM, gider pusulası ve kira ödemesinde kesilen stopaj (360)."),
    ("stopaj_smm", "Stopaj: serbest meslek makbuzu (%)", "Gider belgesinde SMM seçilince önerilen oran; mali müşavirinizle teyit edin."),
    ("stopaj_pusula|esnaf", "Stopaj: gider pusulası – esnaf muaflığı, sayılı ürünler (%)", "Boşsa ilk kullanımda sorulur; kesinti yoksa 0 yazın. Mali müşavirinizden teyit edin."),
    ("stopaj_pusula|mal", "Stopaj: gider pusulası – diğer mal (%)", "Boşsa ilk kullanımda sorulur; kesinti yoksa 0 yazın. Mali müşavirinizden teyit edin."),
    ("stopaj_pusula|hizmet", "Stopaj: gider pusulası – hizmet (%)", "Boşsa ilk kullanımda sorulur; kesinti yoksa 0 yazın. Mali müşavirinizden teyit edin."),
    ("stopaj_pusula|ikinci_el", "Stopaj: gider pusulası – mükellef olmayandan ikinci el eşya (%)", "Boşsa ilk kullanımda sorulur; kesinti yoksa 0 yazın. Mali müşavirinizden teyit edin."),
    ("stopaj_kira", "Stopaj: kira (%)", "Gider belgesinde “Kira (stopajlı)” seçilince önerilen oran (gerçek kişiye ödenen faturasız kira); belgede "
     "değiştirilebilir, mali müşavirinizle teyit edin."),
] + [(f"luca_gider|{_t}", f"Luca: {_t}", "Kasa ve banka › “Gider ödemesi” bu türle girilince borç yazılan hesap.") for _t in km.GIDER_TURLERI]


def parametre_grubu(anahtar):
    if anahtar.startswith("luca_") or anahtar == "odenecek_kdv_hesabi":
        return "luca"
    if anahtar.startswith(("kvkk_", "kamera_")) or anahtar == "ogretmen_saklama_yil":
        return "kvkk"
    if anahtar.startswith("stopaj_") or anahtar in ("nakit_siniri", "fatura_siniri"):
        return "vergi"
    return "genel"


def _parametreler(con):
    if yetki_yoksa_dur("yonetim"):
        return
    st.caption("Yüzdeler ve hesap kodları kurumunuzun uygulamasına göre değiştirilebilir. Hukuki oranları hukukçunuza teyit ettirin.")
    deger = {}

    def alanlar(grup):
        secili = [x for x in PARAMETRELER if parametre_grubu(x[0]) == grup]
        for i in range(0, len(secili), 2):
            c = st.columns(2)
            for kutu, (a, ad, yardim) in zip(c, secili[i:i + 2]):
                deger[a] = kutu.text_input(ad, value=kv.ayar(con, a) or "", key=f"pr|{a}", help=yardim or None)

    b_genel, b_kvkk = st.expander("Genel kurallar", expanded=True), st.expander("KVKK", expanded=True)
    b_luca = st.expander("Luca hesap kodları") if kv.duzey_acik(3) else None
    b_vergi = st.expander("Vergi ve stopaj", expanded=True)
    with b_kvkk:
        alanlar("kvkk")
    if b_luca is not None:
        with b_luca:
            alanlar("luca")
    with b_vergi:
        alanlar("vergi")
    with b_genel:
        alanlar("genel")
        st.markdown("**Öğretim yılı ve artış sınırı** (dönem bazında)")
        donem = donem_kutusu("pr_donem")
        bas, bit = ks.ogretim_yili(con, int(donem))
        if not ks.ogretim_yili_girildi(con, int(donem)):
            st.warning("Bu dönemin öğretim yılı tarihleri henüz kaydedilmedi (aşağıdaki tarihler yaklaşıktır). Ayrılış işlemi tarihler kaydedilmeden yapılmaz.")
        c = st.columns(2)
        ybas = c[0].date_input("Öğretim yılının başladığı gün", value=bas, format="DD.MM.YYYY", key=f"pr_bas|{donem}")
        ybit = c[1].date_input("Öğretim yılının bittiği gün", value=bit, format="DD.MM.YYYY", key=f"pr_bit|{donem}")
        _oran = lambda a: str(kv.artis_orani(con, a, donem) or "").replace(".", ",")
        if int(donem) in kv.ARTIS_SINIRLARI and not any(kv.ayar(con, f"{a}|{int(donem)}") for a in kv.ARTIS_SINIRLARI[int(donem)]):
            st.caption(f"{kv.donem_etiketi(donem)} artış sınırları programda hazır tanımlıdır (ara sınıf eğitim %{_oran('tavan_orani')}, kademe başı "
                       f"%{_oran('kademe_tavan_orani')}, yan hizmetler %{_oran('diger_tavan_orani')}). Farklıysa değiştirip kaydedin.")
        c = st.columns(3)
        tavan = c[0].text_input(f"{kv.donem_etiketi(donem)} ara sınıflar eğitim ücreti artış sınırı (%)", value=_oran("tavan_orani"), key=f"pr_tavan|{donem}",
                                help="Devam eden öğrencide: [(Aralık Yİ-ÜFE + Aralık TÜFE) / 2] × 1,05 (Yönetmelik md. 53). Kayıt yenilemede öneri bu oranla hesaplanır.")
        kademe = c[1].text_input(f"{kv.donem_etiketi(donem)} kademe başı sınıflar eğitim ücreti artış sınırı (%)", value=_oran("kademe_tavan_orani"),
                                 key=f"pr_ktavan|{donem}", help="Kademe başı (giriş) sınıfların ilan edilen eğitim ücreti, geçen yılın aynı sınıfının ilan "
                                                               "ücretine göre bu oranı aşamaz: [(Aralık Yİ-ÜFE + Aralık TÜFE) / 2] × 1,5. Ücretler "
                                                               "sekmesinde aşan ilan ücreti için uyarı çıkar.")
        diger = c[2].text_input(f"{kv.donem_etiketi(donem)} yan hizmetler (kitap, kırtasiye, kıyafet …) artış sınırı (%)", value=_oran("diger_tavan_orani"),
                                key=f"pr_dtavan|{donem}", help="Sözleşme Genel md. 1(b): yemek, kahvaltı ve servis dışındaki hizmet ücretleri için "
                                                              "[(Aralık Yİ-ÜFE + Aralık TÜFE) / 2]. Aşan kalem sözleşmeyi onaya gönderir.")
        st.markdown("**Sözleşme gelirinin muhasebeleşmesi**")
        kipler = {"aylik": "Gelir aylara dağıtılır (380 → her ay 600 / 391) – yeni kurulumda varsayılan",
                  "kayit": "Yıllık gelir kayıt gününde yazılır"}
        _aylik_kip = ka.gelir_kipi(con) == "aylik"
        st.caption("Şu an gelir **" + ("aylara dağıtılarak" if _aylik_kip else "yıllık olarak kayıt gününde") + "** kaydediliyor. Kayıtlı seçim kendiliğinden değiştirilmez.",
                   help="Sözleşme borcu 380 Gelecek aylara ait gelirler hesabına, her ay o ayın payı 600 / 391'e aktarılır." if _aylik_kip else
                   "Sözleşmenin yıllık geliri kayıt gününde 600 / 391'e yazılır.")
        _kip_engel = ka.kip_engeli(con)
        kip = st.radio("Gelir kipi", list(kipler), format_func=kipler.get, index=list(kipler).index(ka.gelir_kipi(con)), key="pr_kip", disabled=bool(_kip_engel),
                       help="Yıllık kipte sözleşme fişi 120 / 600 / 391 olarak kayıt gününde yazılır. Aylık kipte sözleşme fişi 120 / 380 olur; "
                            "her ay fatura listesi üretilirken aynı dosyaya “Luca gelir fişi” sayfası eklenir (380 borç / 600 ve 391 alacak). "
                            "Kip değişikliği Luca'ya aktarılmamış bütün hareketlerin fişini değiştirir; aktarılmış fişler aynı kalır. Kapatılmış ay ya da Luca'ya verilmiş sözleşme / gelir fişi varken kip değiştirilemez.")
        if _kip_engel:
            st.caption(_kip_engel)
        if kip == "kayit":
            st.caption(":orange[Mali müşavir notu: hangi kipin kullanılacağına mali müşaviriniz karar verir.]",
                       help="Bu kipte yılın bütün KDV'si sözleşme fişinde 391'e yazılır; aylık KDV beyanı ise o ay kesilen faturaların KDV'siyle yapılır. Ay sonu "
                            "391 → 360 mahsubunda Öğrenci ve sözleşme › Fatura listesindeki aylık KDV'yi esas alın ya da aylık kipi seçin.")
    luca_degisen = [a for a, d_ in deger.items() if a.startswith("luca_") and d_.strip() != (kv.ayar(con, a) or "")]
    luca_onay = kapali_kod_onayi(con, None, bool(luca_degisen), "pr_kod_onay")
    if st.button("Parametreleri kaydet", type="primary", key="pr_kaydet") and not _yonetim_yazilamaz():
        if luca_degisen:
            ok, not_ = dene(kv.kapali_kod_notu, con, None, luca_onay)
            if not ok:
                return
            if not_:
                kv.gunluk(con, K()["ad"], "Luca hesap kodu parametresi değişti", ", ".join(luca_degisen), None, not_.strip(" ·"))
        if kip != ka.gelir_kipi(con) and not dene(ka.gelir_kipi_yaz, con, K(), kip)[0]:
            return
        for a, d in deger.items():
            kv.ayar_yaz(con, a, d.strip(), K()["ad"])
        kv.ayar_yaz(con, f"ogretim_bas|{int(donem)}", ybas.isoformat(), K()["ad"]); kv.ayar_yaz(con, f"ogretim_bit|{int(donem)}", ybit.isoformat(), K()["ad"])
        for a, d in (("tavan_orani", tavan), ("kademe_tavan_orani", kademe), ("diger_tavan_orani", diger)):
            kv.ayar_yaz(con, f"{a}|{int(donem)}", d.strip().replace("%", "").replace(",", "."), K()["ad"])
        st.session_state["kayit_ileti"] = "Parametreler kaydedildi."; yenile()


def _metin(con):
    if yetki_yoksa_dur("yonetim"):
        return
    tur = st.radio("Metin", list(kv.METIN_TURLERI), format_func=kv.METIN_TURLERI.get, horizontal=True, key="mt_tur")
    if tur == "sozlesme":
        st.caption("Sözleşmenin özel hususları ve KVKK aydınlatma metni. Değişiklikten önce hukukçunuza danışın.",
                   help="Genel hususlar MEB'in standart metnidir, değiştirilemez. Biçim: “# ” başlık, “## ” ara başlık, “===” yeni sayfa, “[IMZA]” imza alanı. "
                        "{sirket}, {mahkeme}, {kvkk_eposta}, {kvkk_adres}, {kamera_gun} yer tutucuları Parametreler'den, {saklama_yil} Kişisel veriler "
                        "bölümündeki saklama süresinden dolar. Metin en az 12 punto basılır.")
    else:
        st.caption("Senedin (bononun) gövde metni. Hukuki metindir; değişiklikten önce hukukçunuza danışın.",
                   help="Yer tutucular: {gun} {ay} {yil} (vade), {vade}, {sirket}, {tutar_yazi}, {tutar}, {donem}, {mahkeme}. Gecikme vade farkı gibi ek cümleleri "
                        "buraya yazabilirsiniz.")
    st.caption("Her kayıt yeni bir **sürüm** açar; eski sürüm silinmez.",
               help="Sözleşme onaylanırken o günkü sürüm sözleşmeye bağlanır. Metin sonradan değişse de eski sözleşme ve senetleri aynı metinle yeniden basılır.")
    sid, mevcut = kv.metin_surumu(con, tur)
    for u in kv.metin_eski_mi(mevcut, tur):
        st.warning(u + " Programın güncel varsayılan metnini aşağıdaki “özgün metni yükle” düğmesiyle yeni sürüm olarak alabilirsiniz.")
    if tur == "sozlesme":
        genel, kalan = kv.sozlesme_bolumleri(mevcut)
        meb = kv.meb_genel_hususlar()
        if genel.strip() != meb.strip():
            st.warning("Geçerli metindeki genel hususlar MEB'in standart metninden farklı. Kaydettiğinizde genel hususlar MEB metniyle "
                       "değiştirilir; özel hususlarınız ve KVKK metniniz korunur.", icon=":material/gavel:")
        with st.expander(":material/lock: Genel hususlar – MEB'in standart sözleşme metni (değiştirilemez)"):
            st.text_area("Genel hususlar (MEB, 24.10.2025)", value=meb.strip(), height=320, disabled=True, key=f"mt_genel|{sid}")
        duz = st.text_area(f"Özel hususlar ve KVKK metni (geçerli sürüm {sid})", value=(kalan or "# ÖZEL HUSUSLAR\n").strip(), height=480,
                           key=f"mt_metin|{tur}|{sid}")
        metin = meb.rstrip("\n") + "\n" + (duz or "").replace("\r\n", "\n").strip() + "\n"
    else:
        metin = st.text_area(kv.METIN_TURLERI[tur] + f" (geçerli sürüm {sid})", value=mevcut, height=200, key=f"mt_metin|{tur}|{sid}")
    c1, c2 = st.columns(2)
    if c1.button("Yeni sürüm olarak kaydet", type="primary", key="mt_kaydet"):
        ok, yeni = dene(kv.metin_kaydet, con, K(), tur, metin)
        if ok:
            st.session_state["kayit_ileti"] = f"Kaydedildi (sürüm {yeni})." if yeni != sid else "!Metin değişmediği için yeni sürüm açılmadı."
            yenile()
    ozgun = kv.SENET_VARSAYILAN if tur == "senet" else kb.SABLON.read_text(encoding="utf-8")
    if c2.button("Programın özgün metnini yeni sürüm olarak yükle", key="mt_ozgun"):
        if dene(kv.metin_kaydet, con, K(), tur, ozgun, basari="Özgün metin yeni sürüm olarak kaydedildi.")[0]:
            yenile()
    sur = kv.metin_surumleri(con, tur)
    if len(sur) > 1:
        with st.expander(f"Sürüm geçmişi ({len(sur)})"):
            kullanan = {r[0]: r[1] for r in con.execute(f"SELECT {'metin_surum' if tur == 'sozlesme' else 'senet_surum'}, COUNT(*) FROM sozlesmeler "
                                                        "GROUP BY 1")}
            st.dataframe(pd.DataFrame([{"Sürüm": r["id"], "Kaydeden": r["yapan"], "Tarih": (r["zaman"] or "")[:16].replace("T", " "),
                                        "Uzunluk (harf)": r["uzunluk"], "Bu sürümle onaylanan sözleşme": kullanan.get(r["id"], 0)} for r in sur]),
                         hide_index=True, width="stretch")
    _hatirlatma_metni(con)


def _hatirlatma_metni(con):
    import hatirlatma as hz
    with st.expander("✉️ Veli borç hatırlatma yazısı"):
        st.caption("Geciken taksitler listesinden seçilen velilere basılan nazik hatırlatma yazısı. Yer tutucular: "
                   + ", ".join(hz.YER_TUTUCULAR) + ". Taksit dökümü ve toplam tabloyu program ekler.",
                   help="Yazı yalnız hatırlatmadır: ihtar, faiz ya da yasal işlem ifadesi içermemelidir; böyle bir ifade yazılırsa uyarı çıkar. "
                        "SMS / e-posta gönderilmez, yazı Word ya da yazdırılacak sayfa olarak alınır.")
        m = st.text_area("Yazı metni", value=hz.metin(con)[:hz.METIN_SINIRI], height=220, max_chars=hz.METIN_SINIRI, key="hzm_metin" + G())
        o = st.text_input("Ödeme bilgisi satırı", value=hz.odeme_satiri(con)[:hz.ODEME_SINIRI], max_chars=hz.ODEME_SINIRI, key="hzm_odeme" + G(),
                          help="Yazının sonunda görünür (ör. banka adı, şube kodu ve IBAN). Boş bırakılabilir.")
        yasak = hz.engel(m, o)
        if yasak:
            st.warning(yasak)
        c1, c2 = st.columns(2)
        if c1.button("Hatırlatma yazısını kaydet", key="hzm_kaydet", type="primary", disabled=bool(yasak)):
            if dene(hz.kaydet, con, K(), m, o, basari="Hatırlatma yazısı kaydedildi.")[0]:
                yenile()
        if c2.button("Programın özgün metnine dön", key="hzm_ozgun"):
            if dene(hz.kaydet, con, K(), hz.VARSAYILAN_METIN, hz.VARSAYILAN_ODEME, basari="Özgün hatırlatma metni yüklendi.")[0]:
                yenile()


def _kvkk(con):
    if yetki_yoksa_dur("yonetim"):
        return
    st.markdown("**Açık rıza amaçları**")
    st.caption("Sözleşmenin KVKK bölümündeki her ayrı rıza bir amaçtır; öğrenci kartında kutu olarak görünür.",
               help="Kullanılmış amaç silinmez, “Etkin” işareti kaldırılarak kapatılır. Amaçların metni hukukçunuzun onayladığı sözleşme metniyle aynı "
                    "olmalıdır. " + kvk.IYS_NOTU)
    am = pd.DataFrame(kvk.riza_amaclari(con))
    duz = st.data_editor(am.rename(columns={"kod": "Kod", "ad": "Amaç", "aktif": "Etkin"}), hide_index=True, width="stretch", num_rows="dynamic",
                         disabled=["Kod"], key="kv_amac" + G(),
                         column_config={"Kod": None, "Amaç": st.column_config.TextColumn(width="large")})
    if st.button("Amaçları kaydet", key="kv_amac_kaydet"):
        liste = [{"kod": (r["Kod"] if isinstance(r["Kod"], str) else ""), "ad": r["Amaç"] if isinstance(r["Amaç"], str) else "",
                  "aktif": bool(r["Etkin"]) if r["Etkin"] is not None else True} for _, r in duz.iterrows()]
        if dene(kvk.riza_amaclari_yaz, con, K(), liste, basari="Rıza amaçları kaydedildi.")[0]:
            yenile()
    if not any(r["kod"] == kvk.SERVIS_TELEFON for r in kvk.riza_amaclari(con, yalniz_aktif=True)):
        st.caption(f"Listenizde servis firmasıyla telefon paylaşımı amacı yok; telefonlu servis listesinde telefonlar boş çıkar. Eklenecek satır: “{kvk.SERVIS_TELEFON_METNI}”")
        if st.button("Servis amacını listeye ekle", key="kv_amac_servis") and dene(kvk.servis_amaci_ekle, con, K(), basari="Rıza amacı eklendi.")[0]:
            yenile()
    st.divider()
    st.markdown("**Saklama süresi ve imha (anonimleştirme)**")
    c = st.columns(2)
    yil = c[0].text_input("Ayrılan / mezun öğrencinin verisi kaç yıl saklanır?", value=kv.ayar(con, "saklama_yil") or "", key="kv_yil" + G(),
                          placeholder="boş: imha kapalı", help="Hukukçunuzun belirlediği süre. Süre, öğrencinin okulla ilişiğinin kesildiği "
                          "tarihten (ayrılış ya da son kayıtlı dönemin sonu, 31 Ağustos) başlar. Boş bırakılırsa hiçbir kayıt imha listesine girmez.")
    eyil = c[1].text_input("Erişim kayıtları kaç yıl saklanır?", value=kv.ayar(con, "erisim_saklama_yil") or "2", key="kv_eyil" + G(),
                           help="En az 1 yıl, tam sayı. Boş bırakılırsa 2 yıl.")
    st.caption("Alt sınır 10 yıldır; daha kısa süre kaydedilmez.",
               help="Sözleşme ve senet alacaklarında genel zamanaşımı (TBK md. 146) ve ticari defter / belge saklama süresi (TTK md. 82) 10 yıldır.")
    if st.button("Süreleri kaydet", key="kv_yil_kaydet"):
        try:
            _y = float(yil.strip().replace(",", ".")) if yil.strip() else None
        except ValueError:
            _y = -1
        _e = eyil.strip() or "2"
        if _y is not None and _y < 10:
            st.error("Saklama süresi 10 yıldan kısa olamaz (ya da boş bırakın: imha kapalı).")
        elif not (_e.isdigit() and int(_e) >= 1):
            st.error("Erişim kayıtlarının saklama süresi: en az 1 yıl, tam sayı.")
        else:
            kv.ayar_yaz(con, "saklama_yil", yil.strip().replace(",", "."), K()["ad"]); kv.ayar_yaz(con, "erisim_saklama_yil", str(int(_e)), K()["ad"])
            st.session_state["kayit_ileti"] = "Süreler kaydedildi."; yenile()
    aday = kvk.imha_adaylari(con)
    if aday is None:
        st.info("Saklama süresi girilmediği için imha kapalı. Süreyi hukukçunuz belirledikten sonra yukarıya yazın.")
    elif not aday:
        st.success("Saklama süresi dolmuş kayıt yok.")
    else:
        st.warning(f"Saklama süresi dolmuş {len(aday)} öğrenci var. Anonimleştirilince ad, kimlik no, telefon, e-posta ve adres silinir; "
                   "mali kayıtlar ve sözleşme numaraları kalır; yüklenmiş belgeler silinir. **Güncelleme ve veri tabanı yükseltmesi öncesi alınan "
                   "kopyalar da hemen silinir;** bu işlemden sonra programın önceki sürümüne o kopyalarla dönülemez. **Geri alınamaz.** Carisinde bakiye olan veli listeye girmez.")
        df = pd.DataFrame(aday)
        secim = st.dataframe(df.assign(ilisik=df["ilisik"].map(kb.tr_tarih))[["ogrenci", "veli", "ilisik"]].rename(columns={
            "ogrenci": "Öğrenci", "veli": "Veli", "ilisik": "İlişik kesilme"}), hide_index=True, width="stretch", on_select="rerun",
            selection_mode="multi-row", key="kv_aday" + G())
        secilen = [int(df.iloc[i]["ogrenci_id"]) for i in secim.selection.rows]
        st.caption(f"Seçilen: {len(secilen)} öğrenci (tablodan satır seçin).")
        if secilen:
            ok1 = st.checkbox("Seçilen kayıtların saklama süresinin dolduğunu ve hukuken saklanmasına gerek olmadığını denetledim", key="kv_ok1" + G())
            yazi = st.text_input("Onaylamak için ANONİMLEŞTİR yazın", key="kv_ok2" + G(), disabled=not ok1)
            if st.button("🗑️ Anonimleştir", type="primary", key="kv_imha", disabled=not ok1):
                ok, tid = dene(kvk.anonimlestir, con, K(), secilen, yazi)
                if ok:
                    kalan = kvk.bekleyen_belge_sayisi(con)
                    st.session_state["kayit_ileti"] = f"{len(secilen)} öğrenci anonimleştirildi. Tutanak no {tid}." + (
                        f" {kalan} belgenin dosyası silinemedi (başka programda açık ya da yedek klasörüne ulaşılamıyor olabilir); program her açılışta yeniden dener." if kalan else "")
                    yenile()
    tut = con.execute("SELECT id, zaman, yapan, ogrenci, veli FROM imha_tutanaklari ORDER BY id DESC").fetchall()
    if tut:
        with st.expander(f"İmha tutanakları ({len(tut)})"):
            tid = st.selectbox("Tutanak", [t["id"] for t in tut], key="kv_tut",
                               format_func=lambda i: next(f"#{t['id']} · {kb.tr_tarih(t['zaman'])} · {t['ogrenci']} öğrenci, {t['veli']} veli · {t['yapan']}"
                                                          for t in tut if t["id"] == i))
            belge_dugmeleri(kvk.imha_tutanagi_bloklari(con, tid), f"Imha_tutanagi_{tid}", f"kvt|{tid}", onizle=False)
    with st.expander("İlgili kişi başvuruları (30 gün)"):
        st.caption("KVKK başvurusu en geç 30 gün içinde yanıtlanır (md. 13). Burada yalnız tarih ve tür tutulur.",
                   help="Veli ya da başka bir ilgili kişi KVKK md. 11 kapsamında başvurabilir (bilgi, düzeltme, silme, itiraz). Başvuru dilekçesi kâğıtta / "
                        "e-postada kalır. Süresi yaklaşan ve geçen başvuru ana sayfada uyarı olarak görünür.")
        b1, b2, b3 = st.columns([1.2, 1.5, 1])
        bt = b1.date_input("Başvuru tarihi", date.today(), max_value=date.today(), format="DD.MM.YYYY", key="kvb_tarih" + G())
        btur = b2.selectbox("Türü", list(kvk.BASVURU_TURLERI), format_func=kvk.BASVURU_TURLERI.get, key="kvb_tur" + G())
        b3.write("")
        if b3.button("Başvuruyu kaydet", key="kvb_kaydet" + G(), width="stretch"):
            if dene(kvk.basvuru_ekle, con, K(), bt, btur, basari="Başvuru kaydedildi; 30 günlük süre izleniyor.", kayit_gunu=bt)[0]:
                yenile()
        bl_ = kvk.basvurular(con)
        if bl_:
            st.dataframe(pd.DataFrame([{"No": b["id"], "Başvuru": kb.tr_tarih(b["tarih"]), "Tür": kvk.BASVURU_TURLERI.get(b["tur"], b["tur"]),
                                        "Son gün": kb.tr_tarih(b["son_gun"]), "Durum": ("Açık – " + (f"{b['kalan']} gün kaldı" if b["kalan"] >= 0 else f"{-b['kalan']} gün geçti"))
                                        if b["durum"] == "acik" else ("Yanıtlandı " + kb.tr_tarih(b["yanit_tarihi"] or "") + ("" if b["sure_icinde"] else " (süre geçmişti)"))}
                                       for b in bl_]), hide_index=True, width="stretch")
            acik_ = [b for b in bl_ if b["durum"] == "acik"]
            if acik_:
                y1, y2, y3 = st.columns([1.5, 1.2, 1])
                ys = y1.selectbox("Yanıtlanan başvuru", [b["id"] for b in acik_], format_func=lambda i: f"#{i}", key="kvb_ysec" + G())
                yt = y2.date_input("Yanıt tarihi", date.today(), max_value=date.today(), format="DD.MM.YYYY", key="kvb_ytarih" + G())
                y3.write("")
                if y3.button("Yanıtlandı", key="kvb_yanit" + G(), width="stretch"):
                    if dene(kvk.basvuru_yanitla, con, K(), ys, yt, basari="Başvuru yanıtlandı olarak işaretlendi.")[0]:
                        yenile()
    with st.expander("Erişim kayıtları"):
        st.caption("Kim, ne zaman, hangi öğrenci kartını / sözleşmeyi açtı, hangi listeyi Excel'e indirdi.",
                   help="Ad ve kimlik numarası yazılmaz, kayıt numarası yazılır. Belirli bir veliye kimlerin baktığını öğrenmek için öğrenci kartındaki “Kişisel "
                        "veri başvurusu” bölümünü kullanın.")
        yalniz_toplu = st.checkbox("Yalnız toplu dışa aktarımlar (liste indirme)", key="kv_toplu")
        er = kvk.erisimler(con, toplu=True if yalniz_toplu else None, limit=500)
        if er:
            st.dataframe(pd.DataFrame(er).drop(columns=["kod"]).assign(zaman=lambda d: d["zaman"].str[:16].str.replace("T", " "), toplu=lambda d: d["toplu"].map({1: "evet", 0: ""}))
                         .rename(columns={"zaman": "Tarih", "kullanici": "Kullanıcı", "tur": "İşlem", "hedef": "Kayıt", "toplu": "Toplu"}),
                         hide_index=True, width="stretch", height=260)
        else:
            st.caption("Kayıt yok.")
    with st.expander("Veri envanteri"):
        st.caption("Programın tuttuğu kişisel veri kategorileri, amaçları, erişen roller ve saklama süreleri (VERBİS / envanter çalışmasına girdi). "
                   "Hukuki dayanağı hukukçunuz tamamlar.")
        st.dataframe(pd.DataFrame(kvk.veri_envanteri(con)).rename(columns={"kategori": "Kategori", "veri": "Veriler", "kisi": "İlgili kişi", "amac": "Amaç",
                                                                          "tablo": "Tablo", "erisen": "Erişen roller", "saklama": "Saklama"}),
                     hide_index=True, width="stretch")
        belge_dugmeleri(kvk.veri_envanteri_bloklari(con), "Veri_envanteri", "kv_env", onizle=False)


def _sutunlar(con):
    if yetki_yoksa_dur("yonetim"):
        return
    st.caption("Dışarı verilen dosyaların sütun başlıkları ve sırası.",
               help="Luca'nın, entegratörün ya da bankanın istediği biçime göre başlığı değiştirin, satırları sürükleyerek sıralayın, gereksiz sütunu silin. "
                    "Tablo boş kaydedilirse varsayılana dönülür.")
    tur = st.radio("Dosya", ["luca", "fatura", "banka"], horizontal=True, key="st_tur",
                   format_func={"luca": "Luca fiş dosyası", "fatura": "Fatura listesi (entegratör)", "banka": "Banka ödeme planı"}.get)
    alanlar = {a: b for b, a in ka.secilebilir_sutunlar(tur)}
    df = pd.DataFrame(ka.sutunlar(con, tur), columns=["Başlık", "alan"]).assign(İçerik=lambda d: d["alan"].map(alanlar))[["Başlık", "İçerik"]]
    gir = st.data_editor(df, hide_index=True, width="stretch", num_rows="dynamic", key=f"st_tablo|{tur}",
                         column_config={"İçerik": st.column_config.SelectboxColumn(options=list(alanlar.values()), required=True)})
    if st.button("Sütunları kaydet", type="primary", key="st_kaydet") and not _yonetim_yazilamaz():
        ters = {b: a for a, b in alanlar.items()}
        liste = [[r["Başlık"], ters.get(r["İçerik"])] for r in gir.to_dict("records") if r.get("Başlık") and r.get("İçerik")]
        if not liste:
            kv.ayar_yaz(con, f"sutunlar|{tur}", "", K()["ad"]); st.session_state["kayit_ileti"] = "Varsayılan sütunlara dönüldü."; yenile()
        elif dene(ka.sutunlari_yaz, con, K(), tur, liste, basari="Sütunlar kaydedildi.")[0]:
            yenile()


_ARKA_YEDEK = {"gun": None}


def gunluk_yedek(con):
    import threading
    bugun = date.today().isoformat()
    if _ARKA_YEDEK["gun"] == bugun:
        return None
    try:
        if (ky.klasor(con) / ky.yedek_adi(date.today())).exists():
            _ARKA_YEDEK["gun"] = bugun
            return None
    except Exception:
        pass
    _ARKA_YEDEK["gun"] = bugun

    def _calistir():
        c = None
        try:
            c = kv.baglan()
            r = ky.yedek_al(c)
            if r.get("durum") == "hata":
                _ARKA_YEDEK["gun"] = None
                print(f"[{__import__('datetime').datetime.now():%Y-%m-%d %H:%M:%S}] Günlük yedek alınamadı: {r.get('ileti')}", file=__import__("sys").stderr, flush=True)
        except Exception as e:
            _ARKA_YEDEK["gun"] = None
            print(f"[{__import__('datetime').datetime.now():%Y-%m-%d %H:%M:%S}] Günlük yedek hatası: {e!r}", file=__import__("sys").stderr, flush=True)
        finally:
            if c is not None:
                c.close()
    threading.Thread(target=_calistir, name="gunluk_yedek", daemon=True).start()
    return None


def _gunluk_yedek(con):
    if not (kv.izin(K(), "yonetim") or kv.izin(K(), "muhasebe_yaz")):
        st.info("Bu bölüm Yönetici'ye açıktır (Okulist Tam'da Muhasebe rolüne de).")
        return
    st.markdown("**İşlem günlüğü**")
    kul = [r[0] for r in con.execute("SELECT DISTINCT kullanici FROM gunluk WHERE kullanici IS NOT NULL ORDER BY 1")]
    c = st.columns([1.2, 1.2, 1.2, 2])
    g_k = c[0].selectbox("Kullanıcı", [None] + kul, format_func=lambda x: "Hepsi" if x is None else x, key="gl_kul")
    g_b = c[1].date_input("Başlangıç", value=date.today() - pd.Timedelta(days=30), format="DD.MM.YYYY", key="gl_bas")
    g_s = c[2].date_input("Bitiş", value=date.today(), format="DD.MM.YYYY", key="gl_bit")
    g_a = c[3].text_input("İşlem ya da kayıt ara", key="gl_ara", placeholder="ör. iptal, sözleşme 2026-ORN-0003, şifre")
    kosul, d = ["substr(zaman, 1, 10) BETWEEN ? AND ?"], [g_b.isoformat(), g_s.isoformat()]
    if g_k:
        kosul.append("kullanici = ?"); d.append(g_k)
    gl = pd.read_sql_query(f"SELECT zaman, kullanici, islem, hedef, onceki, yeni FROM gunluk WHERE {' AND '.join(kosul)} ORDER BY id DESC LIMIT 5000",
                           con, params=d)
    if g_a.strip():
        a_ = ks.arama(g_a)
        gl = gl[[a_ in ks.arama(f"{r.islem} {r.hedef or ''} {r.onceki or ''} {r.yeni or ''}") for r in gl.itertuples()]]
    if gl.empty:
        st.info("Bu süzgeçte kayıtlı işlem yok.")
    else:
        gl = gl.assign(hedef=[kv.gunluk_adlandir(con, x) for x in gl["hedef"]])
        gl = gl.assign(zaman=pd.to_datetime(gl["zaman"].str[:19].str.replace("T", " "), errors="coerce")).rename(columns={
            "zaman": "Zaman", "kullanici": "Kullanıcı", "islem": "İşlem", "hedef": "Kayıt", "onceki": "Önceki", "yeni": "Yeni"})
        st.caption(f"{len(gl)} işlem" + (" (en yeni 5.000)" if len(gl) >= 5000 else ""))
        st.dataframe(gl, hide_index=True, width="stretch", height=360)
        st.download_button("⬇️ Günlüğü Excel olarak indir", ka.xlsx_gec({"İşlem günlüğü": gl}), file_name=f"islem_gunlugu_{g_b:%Y%m%d}_{g_s:%Y%m%d}.xlsx",
                           mime=XLSX, key="gl_excel")
        st.caption("Günlükte kişi adı ve kimlik numarası tutulmaz; kayıtlar numarasıyla geçer. Günlük programdan silinemez.")
    if kv.izin(K(), "yonetim"):
        c1, c2 = st.columns([1, 3])
        if c1.button("Günlüğü doğrula", key="gl_dogrula"):
            st.session_state["gl_sonuc"] = kv.gunluk_dogrula(con, ky.capalar(con))
        if st.session_state.get("gl_sonuc"):
            r = st.session_state["gl_sonuc"]
            if r["tamam"]:
                c2.success(f"Günlük zinciri sağlam ({r['satir']} satır). Hiçbir satır sonradan değiştirilmemiş ya da silinmemiş."
                           + (f" {r['maskeli']} satırın içeriği anonimleştirme nedeniyle maskeli." if r.get("maskeli") else ""))
            else:
                c2.error(f"Günlük bozulmuş: {r['bozuk_id']} numaralı satırdan itibaren. {r['neden']} Yedekten karşılaştırın; durumu kayıt altına alın.")
        st.caption("Her günlük satırı bir öncekine zincirlenir; veri tabanı dosyasında elle yapılan bir değişiklik bu denetimde ortaya çıkar.")
    if not kv.izin(K(), "yonetim"):
        return
    st.divider()
    st.markdown("**Yedek**")
    ydu = ky.yedek_durumu(con)
    st.caption(f"Yedek klasörü: `{ky.klasor(con)}` · Son yedek: {kb.tr_tarih(ydu['son']) if ydu['son'] else 'henüz yok'}",
               help=f"Saklanan: son {ky.GUN_SAKLA} gün ve her ayın ilk yedeği {ky.AY_SAKLA} ay. Yedekler veli ve öğrenci bilgisi içerir; klasörün diski "
                    "BitLocker'lı değilse yedek yazılmaz.")
    if ydu["hata"]:
        st.error(ydu["hata"])
    if not kv.izin(K(), "yonetim"):
        return
    if not _sunucu_basinda():
        st.caption("Yedek klasörü, geri yükleme ve elle yedek yalnız programın kurulu olduğu bilgisayarın başında değiştirilir.",
                   help="Güvenlik: ağdan / telefondan bağlanan bir hesap verinin tamamını başka yere gönderemesin ya da eski bir yedekle değiştiremesin.")
        return
    c1, c3, c2 = st.columns([3, 1, 1], vertical_alignment="bottom")
    secilen = st.session_state.pop("yd_secilen", None)
    yeni_k = c1.text_input("Yedek klasörü", value=secilen or kv.ayar(con, "yedek_klasoru") or "", key="yd_klasor" + G(),
                           placeholder=str(vt.VERI_KLASORU / "yedek_kayit"),
                           help="Ana (sunucu) bilgisayarda bir klasör. Boş bırakılırsa veri klasörünün içindeki yedek_kayit kullanılır. "
                                "Ayrı bir disk varsa (ve BitLocker'lıysa) oraya almak, disk arızasına karşı daha güvenlidir.")
    if secilen:
        st.info("Seçilen klasör kutuya yazıldı; geçerli olması için **Klasörü kaydet**'e basın.")
    if c3.button("📂 Klasör seç", key="yd_sec", width="stretch", help="Bu bilgisayarda yedeklerin yazılacağı klasörü seçin."):
        import secici
        yol = secici.klasor_sec(baslik="Yedeklerin yazılacağı klasörü seçin", baslangic=yeni_k.strip() or str(ky.klasor(con)))
        if yol:
            st.session_state["yd_secilen"] = yol
            yenile()
    with c2:
        if st.button("Klasörü kaydet", key="yd_kaydet", width="stretch") and not _yonetim_yazilamaz():
            yk = yeni_k.strip()
            if yk and not Path(yk).is_absolute():
                st.error("Klasörün tam yolunu yazın (ör. E:\\Yedek\\Kayit).")
            else:
                korumali, durum = kv.surucu_durumu(Path(yk) if yk else vt.VERI_KLASORU)
                if korumali is False:
                    st.error(f"Bu klasörün diski şifreli değil ({durum}); yedek oraya yazılamaz.")
                else:
                    kv.ayar_yaz(con, "yedek_klasoru", yk, K()["ad"]); con.commit()
                    st.session_state["kayit_ileti"] = "Yedek klasörü kaydedildi."
                    yenile()
    if st.button("Şimdi yedek al", key="yd_simdi"):
        r = ky.yedek_al(con, K()["ad"], zorla=True)
        (st.success if r["durum"] == "alindi" else st.warning)(r["ileti"])
    liste = ky.yedekler(con)
    with st.expander(f"Yedekten geri yükle ({len(liste)} yedek)"):
        st.warning("Geri yükleme, Okulist modüllerindeki bütün veriyi seçilen yedekteki hâline döndürür. O andan sonra girilenler kaybolur "
                   "(o anki veri ayrıca “geri_yukleme_oncesi_…” dosyası olarak saklanır). Yükleme sırasında kimse çalışmamalıdır.")
        if liste:
            sec = st.selectbox("Yedek", range(len(liste)), key="gy_sec",
                               format_func=lambda i: f"{liste[i]['tarih']:%d.%m.%Y} · {liste[i]['boyut'] / 1e6:.1f} MB")
            try:
                oz = ky.yedek_denetle(liste[sec]["yol"])
                st.caption(f"Yedekte: {oz['sozlesme']} sözleşme, {oz['tahsilat']} tahsilat, {oz['veli']} veli, {oz['kullanici']} kullanıcı · "
                           f"son işlem {kb.tr_tarih(oz['son_islem'] or '')}")
                onay = st.checkbox("Bu yedeğe dönmek istediğimi anladım", key="gy_onay" + G())
                if st.button("Geri yükle", type="primary", key="gy_yukle", disabled=not onay) and not _yonetim_yazilamaz():
                    try:
                        r, ok = ky.geri_yukle(con, K(), liste[sec]["yol"]), True
                    except (ks.Hata, ValueError, kv.Yetkisiz, sqlite3.Error) as e:
                        ok = False; st.error(f"Geri yüklenemedi: {vt.hata_metni(e)}")
                    if ok:
                        st.session_state["kayit_ileti"] = (f"Yedek geri yüklendi. Önceki veri saklandı: {r['onceki'].name}"
                                                           + "".join(f" ⚠️ {r[a]}" for a in ("ad_notu", "anonim_hata") if r.get(a)))
                        yenile()
            except ValueError as e:
                st.error(str(e))
        else:
            st.caption("Yedek klasöründe yedek yok.")
    _disa_yedek_bolumu(con)
    if kv.izin(K(), "yonetim"):
        _deneme_temizle_bolumu(con)

def _deneme_temizle_bolumu(con):
    import kayit_temizle as kt
    with st.expander("🧹 Deneme verilerini temizle"):
        st.caption("Gerçek kullanıma geçmeden önce deneme için girilen kayıtları buradan toplu silebilirsiniz. Önce o anki veri ayrı bir dosyada saklanır; bu kopya 30 gün sonra silinir.",
                   help="Program kayıtları silmez, iptal eder; bu bölüm deneme kayıtları içindir. **Silinir:** öğrenci, veli, sözleşme, taksit, tahsilat, "
                        "kasa / banka / cari hareketleri, cari kartları, çek / senet, gider belgeleri, ürün satışları ve stok hareketleri, açılış fişi, "
                        "görüşmeler (aday ve ödeme), kayıt yenileme durumları, servis atamaları ve güzergâh maliyetleri, sınıf listeleri ve yoklama, KVKK başvuruları. "
                        "**Kalır:** şirket, şube, kasa / banka hesapları, ücretler, indirim kalemleri, sözleşme metni, hesap planı, ürün kartları, "
                        "kullanıcılar, ayarlar, ders programı ve yemekhane verisi, kredi ve leasing kartları, servis güzergâhları, satın alma talepleri, zimmetler, "
                        "işlem günlüğü. **Bağı kesilir:** “ödendi” işaretli bütün kredi taksitleri yeniden bekler; gider belgesiyle kapanmış talep yeniden "
                        "siparişte görünür; zimmetin silinen belgeye ve personel kartına bağı kalkar, demirbaşın ve kişinin adı kalır.")
        engel = kt.engeller(con)
        for e in engel:
            st.error(e)
        oz = kt.ozet(con)
        st.markdown("Silinecek: " + (", ".join(f"**{n}** {ad}" for ad, n in oz) if oz else "silinecek deneme kaydı yok") + ".")
        onay = st.text_input(f"Onay için “{kt.ONAY_YAZISI}” yazın", key="dt_onay" + G(), disabled=bool(engel) or not oz)
        if st.button("Deneme verilerini temizle", type="primary", key="dt_temizle", disabled=bool(engel) or not oz or not onay.strip()) and not _yonetim_yazilamaz():
            try:
                r = kt.temizle(con, K(), onay)
            except (kt.Engel, kv.Yetkisiz, sqlite3.Error) as e:
                st.error(vt.hata_metni(e))
            else:
                st.session_state["kayit_ileti"] = ("Deneme verileri temizlendi: " + ", ".join(f"{n} {ad}" for ad, n in r["silinen"])
                                                   + f". Önceki veri saklandı: {r['onceki'].name}")
                yenile()


def _disa_yedek_bolumu(con):
    import yedek_sifre as ys
    with st.expander("Dışarıya şifreli yedek (USB bellek, başka bilgisayar)"):
        uy = ys.disk_uyarisi(con)
        if uy:
            st.warning(uy)
        d = ys.sifre_durumu(con)
        kurtarma = st.session_state.pop("ys_kurtarma", None)
        if kurtarma:
            st.success("Yedek şifresi kaydedildi. Kurtarma sayfasını ŞİMDİ indirip yazdırın; şifre bir daha gösterilmez.")
            st.download_button("🖨️ Kurtarma sayfasını indir (yazdırmak için)", kurtarma.encode("utf-8"), file_name="yedek_sifresi_kurtarma_sayfasi.html",
                               mime="text/html", key="ys_kurtarma_indir")
        st.caption((f"Yedek şifresi {kb.tr_tarih(d['tarih'])} tarihinde belirlendi. " if d else "Yedek şifresi henüz belirlenmedi. ")
                   + "Dışarıya alınan yedek bu şifreyle şifrelenir.",
                   help="Program şifreyi değil yalnız doğrulama özetini saklar. Günlük yedekler şifreli diskte olduğu gibi kalır.")
        with st.form("ys_belirle" + G(), clear_on_submit=True):
            st.markdown("**" + ("Yedek şifresini değiştir" if d else "Yedek şifresini belirle") + "**")
            st.warning(ys.UYARI)
            s1 = st.text_input("Yeni yedek şifresi", type="password", autocomplete="new-password")
            s2 = st.text_input("Yeni yedek şifresi (tekrar)", type="password", autocomplete="new-password")
            if d:
                st.caption("Şifre değişince daha önce alınmış dış yedekler ESKİ şifreyle açılmaya devam eder; eski kurtarma sayfasını atmayın.")
            if st.form_submit_button("Şifreyi kaydet"):
                try:
                    st.session_state["ys_kurtarma"] = ys.sifre_belirle(con, K(), s1, s2)
                    yenile()
                except (ks.Hata, kv.Yetkisiz) as e:
                    st.error(str(e))
        if d:
            st.markdown("**Dışarıya yedek al**")
            with st.form("ys_al_form" + G(), border=False):
                c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
                sf = c1.text_input("Yedek şifresi", type="password", key="ys_al_sifre" + G())
                uret = c2.form_submit_button("Şifreli yedek üret", key="ys_al", width="stretch")
            if uret:
                try:
                    st.session_state["ys_dosya"] = ys.disa_yedek(con, K(), sf)
                except (ks.Hata, kv.Yetkisiz, sqlite3.Error) as e:
                    st.error(vt.hata_metni(e))
            dosya = st.session_state.get("ys_dosya")
            if dosya:
                st.download_button(f"⬇️ {dosya[0]} ({len(dosya[1]) / 1e6:.1f} MB)", dosya[1], file_name=dosya[0],
                                   mime="application/octet-stream", key="ys_indir", on_click=lambda: st.session_state.pop("ys_dosya", None))
        st.markdown("**Dışarıya alınan yedeği geri yükle**")
        st.caption("Geri yükleme bütün veriyi yedekteki hâline döndürür (o anki veri “geri_yukleme_oncesi_…” olarak saklanır). Şifre yanlışsa ya da "
                   "dosya değiştirilmişse yedek açılmaz.")
        yuk = st.file_uploader("Şifreli yedek dosyası (" + ys.UZANTI + ")", key="ys_dosya_sec" + G())
        gs = st.text_input("Bu yedeğin şifresi", type="password", key="ys_gy_sifre" + G())
        if yuk is not None and gs:
            icerik = yuk.getvalue()
            try:
                oz = ys.disaridan_geri_yukle(con, K(), icerik, gs, sadece_denetle=True)
                st.caption(f"Yedekte: {oz['sozlesme']} sözleşme, {oz['tahsilat']} tahsilat, {oz['veli']} veli, {oz['kullanici']} kullanıcı, "
                           f"{oz['logo_sayisi']} logo, {oz['belge_sayisi']} belge taraması · son işlem {kb.tr_tarih(oz['son_islem'] or '')}")
                onay = st.checkbox("Bu yedeğe dönmek istediğimi anladım", key="ys_gy_onay" + G())
                if st.button("Şifreli yedeği geri yükle", type="primary", key="ys_gy", disabled=not onay):
                    r = ys.disaridan_geri_yukle(con, K(), icerik, gs)
                    st.session_state["kayit_ileti"] = (f"Yedek geri yüklendi ({r['logo_sayisi']} logo, {r['belge_sayisi']} belge taraması dahil). "
                                                       f"Önceki veri saklandı: {r['onceki'].name}"
                                                       + "".join(f" ⚠️ {r[a]}" for a in ("ad_notu", "anonim_hata") if r.get(a))
                                                       + (f" ⚠️ {r['logo_uyarisi']}" if r.get("logo_uyarisi") else ""))
                    yenile()
            except (ks.Hata, ValueError, kv.Yetkisiz, sqlite3.Error) as e:
                st.error(f"Geri yüklenemedi: {vt.hata_metni(e)}")


def _yonetim_yazilamaz():
    n = kv.modul_kapali_nedeni("yonetim_yaz") if not kv.izin(K(), "yonetim_yaz") else None
    if n:
        st.error(n)
    return bool(n)


def urun_logo_html(duzey, ad, koyu=False, yukseklik=44):
    import base64
    import html
    import modul
    yol = modul.logo_yolu(duzey, koyu)
    if not yol:
        return None
    veri = base64.b64encode(Path(yol).read_bytes()).decode("ascii")
    return (f'<img src="data:image/png;base64,{veri}" alt="{html.escape(ad, quote=True)}" title="{html.escape(ad, quote=True)}" '
            f'style="height:{int(yukseklik)}px;max-width:100%">')


def _koyu_tema():
    try:
        import tema
        return tema.koyu_mu()
    except Exception:
        return False


def modulu_ac_bolumu(ana):
    import modul
    st.subheader("Okulist modülleri")
    md = modul.durum(ana)
    if md["saat_ileti"]:
        st.warning(md["saat_ileti"])
    c = st.columns([3, 3, 4])
    c[0].markdown("**Kurulum numarası**",
                  help="Modül anahtarı bu numaraya verilir: anahtar isterken bu numarayı bildirin. Numara bu bilgisayardan gelir; program aynı "
                     "bilgisayarda başka klasöre taşınırsa değişmez, sunucu bilgisayar değişirse değişir (yeni anahtar gerekir).")
    c[0].code(md["kurulum"] or "okunamadı", language=None, wrap_lines=True)
    _ulogo = urun_logo_html(md["duzey"], md["urun"], _koyu_tema())
    if _ulogo:
        c[1].markdown("**Ürün**", help=modul.DUZEY_ACIKLAMASI[md["duzey"]])
        c[1].markdown(_ulogo, unsafe_allow_html=True)
    else:
        c[1].metric("Ürün", md["urun_etiket"], help=modul.DUZEY_ACIKLAMASI[md["duzey"]])
    st.markdown("\n".join(f"- **{ad}: {metin} ← sizin paketiniz**" if d == md["duzey"] else f"- {ad}: {metin}"
                           for d, ad, metin in modul.paket_satirlari()))
    if md["bitis"]:
        c[2].caption(f"{md['urun_etiket']} · anahtar no {md['no']} · {md['kurum']} · bitiş {md['bitis'].strftime('%d.%m.%Y')}")
    if modul.deneme_satiri(md):
        st.info(modul.deneme_satiri(md), icon=":material/hourglass_top:")
    if not md["kurulum"]:
        st.error(modul.KURULUM_NO_YOK)
    modul_durum_iletisi(md)
    if st.button("Anahtar iste", key="modul_anahtar_iste", disabled=not md["kurulum"], icon=":material/mail:",
                 help=None if md["kurulum"] else modul.KURULUM_NO_YOK):
        anahtar_istegi_penceresi()
    if st.session_state.get("modul_ileti"):
        (st.warning if st.session_state.pop("modul_ileti_uyari", False) else st.success)(st.session_state.pop("modul_ileti"))
    acik = kv.acik_mi(ana)
    giren = st.session_state.get("kullanici")
    if acik and (giren or {}).get("rol") != "yonetici":
        st.caption("Modül anahtarını yalnız Yönetici değiştirir.")
    else:
        with st.form("modul_anahtar_form", clear_on_submit=True, border=False):
            metin = st.text_area("Modül anahtarı", key="modul_anahtar_metni", height=90, placeholder="OKL1.…",
                                 help="Size verilen anahtarın tamamını (OKL1. ile başlayan) yapıştırın. Yeni anahtar eskisinin yerine geçer; "
                                      "daha düşük paketli anahtar girilirse kapanan bölümlerin verisi silinmez, yalnız gizlenir.")
            kaydet = st.form_submit_button("Anahtarı kaydet", type="primary" if md["duzey"] == 0 else "secondary", key="modul_anahtar_kaydet")
        if kaydet and (metin or "").strip():
            kayip = anahtar_kaybi(md, metin)
            if kayip:
                st.session_state["modul_bekleyen"] = (metin, kayip)
            else:
                _anahtari_kaydet(ana, metin)
        bekleyen = st.session_state.get("modul_bekleyen")
        if bekleyen:
            st.warning("Bu anahtar kaydedilirse:\n\n" + "\n".join(f"- {x}" for x in bekleyen[1])
                       + "\n\nKapanan bölümlerin verisi silinmez, yalnız gizlenir. Şimdiki anahtar aşağıdaki “Önceki anahtar” kutusunda "
                         "saklanır; gerekirse yeniden yapıştırılabilir.", icon=":material/warning:")
            e1, e2 = st.columns(2)
            if e1.button("Evet, bu anahtarı kaydet", key="modul_kayip_onay", type="primary"):
                st.session_state.pop("modul_bekleyen", None)
                _anahtari_kaydet(ana, bekleyen[0])
            if e2.button("Vazgeç", key="modul_kayip_vazgec"):
                st.session_state.pop("modul_bekleyen", None)
                st.rerun()
        onceki = vt.ayar_oku(ana, ONCEKI_ANAHTAR_AYARI)
        if onceki:
            with st.expander("Önceki anahtar"):
                st.caption("Son anahtar değişikliğinden önce kayıtlı olan anahtar. Yanlışlıkla değiştirildiyse kopyalayıp yukarıdaki kutuya "
                           "yapıştırarak geri alabilirsiniz.")
                st.code(onceki, language=None)
    korumali, durum = kv.disk_durumu(yenile=True)
    if acik:
        st.success(f"Modüller açık ({md['urun_etiket']}). Kullanıcılar ve roller bu sayfanın “Kullanıcılar ve roller” sekmesinde; şirket, şube ve "
                   "ücret ayarları sol menüdeki “Kayıt ayarları” sayfasındadır.")
        (st.caption if korumali else st.warning)(f"Disk şifrelemesi: {durum}." + ("" if korumali else " Şifresiz diskte veri girişi kapalıdır."))
        return
    if md["duzey"] < 1 or md["salt_okunur"]:
        st.info("Öğrenci kaydı, sözleşme ve tahsilat bölümleri (Okulist Kayıt, Kampüs, Tam) geçerli bir modül anahtarıyla açılır. Kurulum "
                "numaranızı bize bildirin; size verilen anahtarı yukarıdaki kutuya yapıştırın.")
        return
    if korumali is False:
        st.warning("Disk şifreli değil. Modülleri açabilir ve ayarları yapabilirsiniz, ama öğrenci ve veli bilgisi girişi disk şifrelenene "
                   "kadar kapalı kalır. " + kv.DISK_UYARISI.format(durum=durum).split("\n\n")[1])
    st.caption(f"{modul.DUZEY_ACIKLAMASI[md['duzey']]} bölümlerini açar. Önce yönetici hesabını oluşturun.",
               help="Modüller veli ve öğrencinin kimlik ve iletişim bilgilerini saklar; bu yüzden açıldığında programa giriş **kişiye özel "
                    "kullanıcı adı ve şifreyle** zorunlu olur.")
    if st.session_state.pop("myp_anahtar_yeni", False) or st.button("Yönetici hesabını oluştur", type="primary", key="ma_ac"):
        yonetici_penceresi()


ONCEKI_ANAHTAR_AYARI = "modul_anahtari_onceki"


def anahtar_kaybi(md, metin):
    import modul
    if md.get("evre") in ("yok", "bozuk") or not md.get("bitis"):
        return []
    yeni = modul.coz_sessiz(metin)
    if not yeni:
        return []
    sonuc = []
    if yeni["duzey"] < md["duzey"]:
        sonuc.append(f"Paket {modul.URUN_ADLARI[md['duzey']]} yerine {modul.URUN_ADLARI[yeni['duzey']]} olur; şu bölümler kapanır: "
                     + "; ".join(f"{ad} ({metin_})" for d, ad, metin_ in modul.paket_satirlari() if yeni["duzey"] < d <= md["duzey"]))
    yb = date.fromisoformat(yeni["bitis"])
    if yb < md["bitis"]:
        sonuc.append(f"Geçerlilik kısalır: {md['bitis'].strftime('%d.%m.%Y')} yerine {yb.strftime('%d.%m.%Y')} günü biter.")
    return sonuc


def _anahtari_kaydet(ana, metin):
    import modul
    eski = modul.anahtar_metni(ana)
    try:
        y = modul.kaydet(ana, metin)
    except modul.AnahtarHatasi as e:
        st.error(str(e))
        return
    if eski and "".join(eski.split()) != "".join(str(metin).split()):
        vt.ayar_yaz(ana, ONCEKI_ANAHTAR_AYARI, eski)
        ana.commit()
    ileti = f"Modül anahtarı kaydedildi: {y['urun']} – {y['kurum']}, bitiş {y['bitis'].strftime('%d.%m.%Y')}."
    if y["evre"] == "ek_sure":
        ileti = ("Modül anahtarı kaydedildi, ancak süresi " + y["bitis"].strftime("%d.%m.%Y") + " günü BİTMİŞ: program "
                 + y["ek_sure_bitis"].strftime("%d.%m.%Y") + " gününe kadar ek sürede çalışır, sonra salt okunur açılır. Yeni anahtar isteyin.")
        st.session_state["modul_ileti_uyari"] = True
    st.session_state["modul_ileti"] = ileti
    st.session_state["myp_anahtar_yeni"] = True
    st.session_state.pop("myp_ertele", None)
    st.rerun()


def istek_kurum_adi(ana):
    for b in vt.birimler(ana):
        if b and not str(b).startswith("Şubesi belirsiz"):
            return b
    return ""


@st.dialog("Anahtar iste")
def anahtar_istegi_penceresi():
    import modul
    ana = vt.baglan()
    md = modul.durum(ana)
    if not md["kurulum"]:
        st.error(modul.KURULUM_NO_YOK)
        return
    paketler = {modul.URUN_ADLARI[d]: d for d in (1, 2, 3)}
    secim = st.radio("İstenen paket", list(paketler), index=0, horizontal=True, key="ai_paket")
    kurum = st.text_input("Kurum adı", value=istek_kurum_adi(ana), key="ai_kurum",
                          help="Anahtarın verileceği kurumun adı (şirket / okul). Kurum bilgilerinden gelir; yoksa yazın.").strip()
    if not kurum:
        st.warning("İstek metni için kurum adını yazın.")
        return
    metin = modul.anahtar_istegi_metni(kurum, md["kurulum"], vt.PROGRAM_SURUMU, paketler[secim])
    st.caption("Metni kopyala: kutunun sağ üstündeki simgeye basın.")
    st.code(metin, language=None)
    st.link_button("E-posta taslağı aç", modul.anahtar_istegi_baglantisi(kurum, metin), icon=":material/drafts:")
    st.caption(modul.GONDERMEZ + " Gelen anahtarı bu sayfadaki “Modül anahtarı” kutusuna yapıştırıp “Anahtarı kaydet”e basın.")


YONETICI_ACIK_ILETI = "Bu veri klasöründe zaten kullanıcı var; modüller yeniden açıldı. Var olan kullanıcı adınızla giriş yapın."


def yonetici_penceresi_gerekli(ana):
    import modul
    md = modul.durum(ana)
    return md["duzey"] >= 1 and not md["salt_okunur"] and not kv.acik_mi(ana)


def yonetici_ac(ana, con, ad, tam, giris_sifresi=None, yeni1=None, yeni2=None):
    import modul
    md = modul.durum(ana)
    if md["duzey"] < 1 or md["salt_okunur"]:
        return "hata", "Geçerli bir modül anahtarı yok."
    ad = " ".join(str(ad or "").split())
    if kv.kullanici_var(con):
        vt.ayar_yaz(ana, "kayit_modulu", "1")
        ana.commit()
        return "tamam", YONETICI_ACIK_ILETI
    if yeni1 is not None or not vt.sifre_var(ana):
        if (yeni1 or "") != (yeni2 or ""):
            return "hata", sifre_farki(yeni1 or "", yeni2 or "")
        sifre = yeni1 or ""
    else:
        if not giris_sifresi or not vt.sifre_dogrula(ana, giris_sifresi):
            return "hata", "Giriş şifresi yanlış. Okulist Analiz'e girerken kullandığınız şifreyi yazın."
        try:
            kv.sifre_denetle(giris_sifresi, ad)
        except ValueError as e:
            return "yeni_sifre", f"Giriş şifreniz yönetici şifresi kuralını karşılamıyor ({e}); yönetici için yeni bir şifre belirleyin."
        sifre = giris_sifresi
    try:
        kv.kullanici_ekle(con, ad, tam, "yonetici", sifre, None, False)
    except (ValueError, sqlite3.IntegrityError) as e:
        con.rollback()
        return "hata", str(e)
    vt.ayar_yaz(ana, "kayit_modulu", "1")
    ana.commit()
    return "tamam", f"Kullanıcı adınız: {ad}. Bundan sonra bu ad ve şifreyle girersiniz."


@st.dialog("Son adım: yönetici hesabı")
def yonetici_penceresi():
    import modul
    ss = st.session_state
    ss["myp_gosterildi"] = True
    ana, con = vt.baglan(), kv.baglan()
    try:
        md = modul.durum(ana)
        st.markdown(f"**{md['urun']} hazır.** Son adım: yönetici hesabı.")
        korumali, _ = kv.disk_durumu()
        if korumali is False:
            st.caption(":orange[Disk şifreli değil: öğrenci ve veli bilgisi girişi disk şifrelenene kadar kapalı kalır.]")
        ad = st.text_input("Kullanıcı adı", value="yonetici", key="myp_ad", autocomplete="off")
        tam = st.text_input("Adı soyadı", key="myp_tam", autocomplete="off")
        if not vt.sifre_var(ana):
            st.warning("Bu bilgisayarı başka kişiler de kullanıyorsa Ayarlar › Şifre ve yedek'ten giriş şifresi koyun: oturum kapalıyken burada Okulist Analiz açılır, "
                       "şifre yoksa fatura, personel gideri ve bütçe rakamlarını herkes görür.")
        neden = ss.get("myp_neden") or (None if vt.sifre_var(ana) else "Giriş şifresi tanımlı değil; yönetici için yeni bir şifre belirleyin.")
        gs = s1 = s2 = None
        if neden:
            st.caption(neden)
            s1 = st.text_input(f"Yeni şifre (en az {kv.EN_AZ_SIFRE} karakter)", type="password", key="myp_s1", help=kv.SIFRE_KURALI,
                               autocomplete="new-password")
            s2 = st.text_input("Şifre (tekrar)", type="password", key="myp_s2", autocomplete="new-password")
        else:
            gs = st.text_input("Giriş şifreniz", type="password", key="myp_gs", autocomplete="current-password",
                               help="Okulist Analiz'e girerken kullandığınız şifre; yönetici şifreniz de bu olur.")
        c = st.columns(2)
        if c[0].button("Modülleri aç", type="primary", key="myp_ac", width="stretch"):
            durum, metin = yonetici_ac(ana, con, ad, tam, gs, s1, s2)
            if durum == "yeni_sifre":
                ss["myp_neden"] = metin
                st.rerun(scope="fragment")
            elif durum == "hata":
                st.error(metin)
            else:
                ss.pop("myp_neden", None)
                ss["kayit_ileti"] = metin
                yenile()
        if c[1].button("Şimdilik Analiz ile devam", key="myp_sonra", width="stretch"):
            ss["myp_ertele"] = True
            st.rerun()
    finally:
        con.close()
        ana.close()


def giris_formu():
    con = kv.baglan()
    try:
        ileti()
        if getattr(st.context, "ip_address", None) in (None, "127.0.0.1", "::1", "localhost"):
            kurtarilan = kv.yonetici_kurtar(con)
            if kurtarilan:
                st.session_state["kayit_kurtarma"] = kurtarilan
        if st.session_state.get("kayit_kurtarma"):
            k_ad, k_sifre = st.session_state["kayit_kurtarma"]
            st.warning(f"“{k_ad}” kullanıcısının şifresi sıfırlandı. Geçici şifre: **{k_sifre}** – bu şifreyle girin; program sizden "
                       "hemen yeni bir şifre isteyecek. Bu ileti sayfa kapatılınca kaybolur.")
        with st.form("kayit_giris"):
            ad = st.text_input("Kullanıcı adı", key="kg_ad")
            sifre = st.text_input("Şifre", type="password", key="kg_sifre")
            gonder = st.form_submit_button("Giriş", type="primary")
        if gonder:
            k, ileti_ = kv.giris(con, ad, sifre, adres=getattr(st.context, "ip_address", None) or "yerel")
            if k:
                st.session_state.pop("kayit_kurtarma", None)
                return k
            import time
            time.sleep(1.2)
            st.error(ileti_)
        return None
    finally:
        con.close()


def _sunucu_basinda():
    import modul
    test = modul.sinama("MAB_ERISIM_TESTI")
    if test in ("yerel", "uzak"):
        return test == "yerel"
    return getattr(st.context, "ip_address", None) in (None, "127.0.0.1", "::1", "localhost")


def sifre_degistirme_zorunlu(kullanici):
    st.info("İlk girişiniz: devam etmek için kendinize özel bir şifre belirleyin. Yönetici'nin verdiği şifre ve kolay tahmin edilen "
            "şifreler kabul edilmez.")
    st.caption(kv.SIFRE_KURALI + " Örnek biçim: harf, rakam ve işaret karışık (Kalem.47 gibi).")
    with st.form("zs_form", border=False):
        y1 = st.text_input(f"Yeni şifre (en az {kv.EN_AZ_SIFRE} karakter)", type="password", key="zs_y1", autocomplete="new-password")
        y2 = st.text_input("Yeni şifre (tekrar)", type="password", key="zs_y2", autocomplete="new-password")
        belirle = st.form_submit_button("Şifremi belirle", type="primary", key="zs_kaydet")
    if belirle:
        if y1 != y2:
            st.error(sifre_farki(y1, y2))
            return False
        con = kv.baglan()
        try:
            ok = dene(kv.sifre_degistir, con, kullanici["ad"], y1)[0]
            if ok:
                kullanici.pop("sifre_imza", None)
            return ok
        finally:
            con.close()
    return False


def yardim_sorusu_kaydet(soru, bulundu):
    import yardim
    if not K() or st.session_state.get("yd_son") == soru:
        return
    st.session_state["yd_son"] = soru
    try:
        con = kv.baglan()
        try:
            con.execute("INSERT INTO yardim_sorular (zaman, rol, soru, bulundu) VALUES (?, ?, ?, ?)",
                        [kv.simdi(), K().get("rol"), yardim.soru_temizle(soru), 1 if bulundu else 0])
            con.commit()
        finally:
            con.close()
    except Exception:
        pass


def yardim_sorulari_bolumu():
    import pandas as pd
    st.markdown("**Kullanıcıların sorduğu sorular** (yalnız Yönetici görür)")
    con = kv.baglan()
    try:
        df = pd.read_sql_query("SELECT soru, rol, bulundu, COUNT(*) AS kez, MAX(zaman) AS son FROM yardim_sorular GROUP BY soru, rol, bulundu "
                               "ORDER BY bulundu, kez DESC, son DESC LIMIT 300", con)
        if df.empty:
            st.caption("Henüz soru sorulmadı.")
            return
        yanitsiz = df[df["bulundu"] == 0]
        st.caption(f"{int(df['kez'].sum())} soru; {int(yanitsiz['kez'].sum())} tanesine hazır yanıt bulunamadı. Yanıtsız kalanlar, yardım içeriğine eklenecek konuları gösterir. "
                   "Kayıtta kullanıcı adı tutulmaz, yalnız rol tutulur.")
        st.dataframe(pd.DataFrame({"Soru": df["soru"], "Rol": df["rol"].map(lambda r: kv.ROLLER.get(r, r or "")),
                                   "Yanıt bulundu mu": df["bulundu"].map({1: "evet", 0: "HAYIR"}), "Kaç kez": df["kez"],
                                   "Son": df["son"].str.replace("T", " ")}), hide_index=True, width="stretch")
        if st.button("Soru kayıtlarını temizle", key="yd_temizle"):
            def sil():
                kv.izin_iste(K(), "yonetim")
                con.execute("DELETE FROM yardim_sorular")
                kv.gunluk(con, K()["ad"], "Yardım soru kayıtları temizlendi", None)
            if dene(sil, basari="Soru kayıtları temizlendi.", baglanti=con)[0]:
                yenile()
    finally:
        con.close()


def butce_kayit_bolumu_izinli(kullanici, *a, **k):
    if kv.izin(kullanici, "tutar_gor"):
        butce_kayit_bolumu(*a, **k)
