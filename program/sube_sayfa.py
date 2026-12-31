"""Şube ayrımının ekranları (karar 28.11.2026: kurum şubelerini kendisi tanımlar, program eşleştirir, emin olmadığında sorar):
Veri ve ayarlar › Kurum bilgileri › Şubeler sekmesi (şube tanımı, fatura serisi eşlemesi, firma kuralları) ve Faturalar › “Şubesi belirsiz faturalar” (toplu
atama). Hesap ve kayıt işleri sube.py'dedir; burada yalnız ekran vardır.

Sadelik: zorunlu tek bilgi şube adlarıdır; adres ve ek kelimeler isteğe bağlıdır."""
import pandas as pd
import streamlit as st

import arayuz
import sube as sb

ILETI = "_sube_ileti"
METNE_BAK = "– karışık, metne bak –"


def _salt():
    return bool(st.session_state.get(arayuz.SALT_OKUNUR_ANAHTAR))


def _kusak():
    """Giriş kutularının anahtarına eklenen kuşak: işlemden sonra artar, kutular yeniden dolar (ekran tuzakları)."""
    return st.session_state.get("_sube_kusak", 0)


def _yenile(ileti, tur="success"):
    st.session_state[ILETI] = (tur, ileti)
    st.session_state["_sube_kusak"] = _kusak() + 1
    st.rerun()


def _degisti(satirlar, liste):
    """Kutulardaki tanımlar kayıtlı olandan farklı mı (Kaydet'e basılmamış değişiklik)."""
    eski = {t["ad"]: t for t in liste}
    for s in satirlar:
        ad = " ".join(str(s.get("ad") or "").split())
        t = eski.get(s.get("eski"))
        if t is None:
            if ad:
                return True
            continue
        yer = {a: " ".join(str((s.get("yer") or {}).get(a) or "").split()) for a in ("il", "ilce", "mahalle", "acik")}
        if ad != t["ad"] or sb.kelime_listesi(s.get("kelimeler")) != t["kelimeler"] or yer != t["yer"]:
            return True
    return False


def ileti_goster():
    if ILETI in st.session_state:
        tur, metin = st.session_state.pop(ILETI)
        getattr(st, tur)(metin)


def onceki_ayrim_notu(con):
    """Önceki sürümde şubelere ayrılmış ama şubeleri henüz tanımlanmamış kurum varsa kısa not. Dönen: not gösterildi mi."""
    try:
        eksik = sb.onceden_ayrilmis(con)
    except Exception:          # not hiçbir zaman sayfayı düşürmez
        return False
    if not eksik:
        return False
    st.info("Faturaları önceki sürümde şubelere ayrılmış kurum: " +
            "; ".join(f"{arayuz.md_kacis(ad or 'Kurum')} ({n} fatura)" for _, ad, n in eksik) +
            ". Şube ayrımı sizin tanımladığınız şubelerle yapılır: **Veri ve ayarlar › Kurum bilgileri › Şubeler**'de şubelerinizin adlarını "
            "yazın ve **Şubelere ayır**'a basın. Siz ayırana kadar faturalar bugünkü şubelerinde kalır. Ayırmadan önce fatura klasörünüzü "
            "**Fatura yükle › Klasörden oku** ile bir kez daha okutursanız (kayıtlı faturalar yeniden eklenmez) satış faturaları da en iyi "
            "biçimde ayrılır.")
    return True


# ================================================================== tanım
def _yer_secici(k, yer, kapali):
    """İl → ilçe → mahalle (adres.py listesi; hepsi isteğe bağlı). Dönen: {il, ilce, mahalle, acik}."""
    import adres as adr
    c = st.columns(3)
    iller = adr.iller()
    il = c[0].selectbox("İl", iller, index=iller.index(yer.get("il")) if yer.get("il") in iller else None, placeholder="İl seçin",
                        key=f"{k}|il", disabled=kapali)
    ilceler = adr.ilceler(il)
    ilce = c[1].selectbox("İlçe", ilceler, index=ilceler.index(yer.get("ilce")) if yer.get("ilce") in ilceler else None,
                          placeholder="İlçe seçin" if il else "Önce il seçin", key=f"{k}|ilce|{il}", disabled=kapali or not il)
    yerler = [y for y, _ in adr.yerler(il, ilce)]
    mah = c[2].selectbox("Mahalle", yerler, index=yerler.index(yer.get("mahalle")) if yer.get("mahalle") in yerler else None,
                         placeholder="Mahalle seçin" if ilce else "Önce ilçe seçin", key=f"{k}|mah|{il}|{ilce}", disabled=kapali or not ilce)
    return {"il": il or "", "ilce": ilce or "", "mahalle": mah or "", "acik": ""}


def _sube_kutusu(k, tanim, kapali):
    """Bir şubenin tanım kutusu. Dönen: tanim_yaz satırı."""
    with st.container(border=True):
        c1, c2 = st.columns([1, 2])
        ad = c1.text_input("Şube adı", value=tanim.get("ad", ""), key=f"{k}|ad", disabled=kapali,
                           placeholder="ör. Kuzey Kampüsü" if not tanim.get("ad") else None)
        kelime = c2.text_input("Ek kelimeler (isteğe bağlı, virgülle)", value=", ".join(tanim.get("kelimeler", [])), key=f"{k}|kelime",
                               disabled=kapali, placeholder="ör. kampüs adı, sokak adı",
                               help="Faturalarda bu şubeyi gösteren birkaç kelime ya da kelime öbeği. Türkçe harf ve büyük / küçük "
                                    "harf fark etmez; kelimenin tamamı aranır. Şubeye ait bir e-posta adresi de yazılabilir: "
                                    "faturadaki alıcı e-postasıyla karşılaştırılır.")
        if ad and sb.yaygin_ad_mi(ad) and not kelime.strip():
            c1.caption("⚠️ Bu ad faturalarda başka anlamda da geçebilir; “Ek kelimeler”e kampüs / sokak adını yazmanız eşleşmeyi "
                       "güçlendirir.")
        yer = tanim.get("yer") or {}
        yeni_yer = {k_: yer.get(k_, "") for k_ in ("il", "ilce", "mahalle", "acik")}      # adres listesi yoksa kayıtlı yer korunur
        if __import__("adres").iller():        # adres listesi (sablon\\adres_veri.json) yoksa seçici gösterilmez (15.12.2026)
            with st.expander("Şubenin adresi (isteğe bağlı)" + (f": {yer.get('mahalle') or ''} {yer.get('ilce') or ''}".rstrip(": ")
                                                               if yer.get("ilce") else "")):
                yeni_yer = _yer_secici(f"{k}|yer", yer, kapali)
    return {"eski": tanim.get("ad") or None, "ad": ad, "kelimeler": kelime, "yer": yeni_yer}


def yeniden_yukle_metni(d):
    """Önceki sürümün satış tablosuna yazdığı ve yerinde çevrilemeyen faturalar için yeniden yükleme çağrısı (boşsa '')."""
    n_alis, n_iade = d.get("satista_kalan", 0), d.get("satista_iade", 0)
    if not (n_alis or n_iade):
        return ""
    ne = " ve ".join(x for x in (f"{n_alis} alış faturası" if n_alis else "", f"{n_iade} iade faturası" if n_iade else "") if x)
    return (f"Önceki sürüm {ne} satış faturası sanmış. Alıcı bilgisi saklanmadığı için program bunları kendisi çeviremez: **alış faturalarınızı ve "
            "kendi kestiğiniz faturaları** Fatura yükle'den bir kez daha yükleyin (klasörü yeniden okutmanız yeter); doğru yönle yazılırlar, "
            "satıştaki kopyaları kendiliğinden kalkar.")


def yon_duzeltme_metni(d, yapildi=False):
    """Yükleme sonucunda gösterilen özet: yapılan düzeltme + gerekirse yeniden yükleme çağrısı."""
    parca = []
    if d.get("iade_cevrilen") or d.get("satisa_tasinan") or d.get("satis_kopyasi"):
        parca.append(f"Fatura yönü düzeltildi: {d.get('iade_cevrilen', 0)} iade alış iadesine çevrildi, {d.get('satisa_tasinan', 0)} fatura "
                     f"satışa taşındı, {d.get('satis_kopyasi', 0)} satış kopyası kaldırıldı.")
    if d.get("bagli"):
        parca.append(f"Bağlı kaydı olduğu için dokunulmayan {len(d['bagli'])} fatura Kurum bilgileri › Şubeler'de listelenir.")
    y = yeniden_yukle_metni(d)
    if y:
        parca.append(y)
    return " ".join(parca)


def yon_duzeltme_bolumu(con):
    """Fatura yön hatası (karar 11.12.2026): kurum KESİN bilindiğinde (şube tanımı, öğrenci faturası, “kurumunuz mu?” Evet, şirket
    kartı) önceki sürümün ters yazdığı iade / satış faturaları varsa düğmeyle düzeltilir (vt.yon_duzelt; güncelleme adımı 9 aynı işi yapar)."""
    import veritabani as vt
    d = vt.yon_duzelt(con, uygula=False)
    n = d["iade_cevrilen"] + d["satisa_tasinan"] + d["satis_kopyasi"]
    if not (n or d["satista_kalan"] or d["satista_iade"] or d["bagli"]):
        return
    if n:
        st.warning(f"Önceki sürümde yönü yanlış kaydedilmiş faturalar var: kurumunuzun tedarikçiye kestiği **{d['iade_cevrilen']} iade** "
                   f"alış tablosunda karşı firmayı kurum gibi gösteriyor, firmaya kestiğiniz **{d['satisa_tasinan']} satış** alışta duruyor"
                   + (f", {d['satis_kopyasi']} faturanın satış tablosunda fazladan kopyası var" if d["satis_kopyasi"] else "")
                   + ". Düzeltince iade alış iadesi (eksi), satış satış olur; hiçbir fatura silinmez.")
        if st.button("Fatura yönünü düzelt", type="primary", key="yon_duzelt", disabled=_salt()):
            r = vt.yon_duzelt(con)
            con.commit()
            vt.veri_degisti(con)
            _yenile(f"Düzeltildi: {r['iade_cevrilen']} iade alış iadesine çevrildi, {r['satisa_tasinan']} fatura satışa taşındı, "
                    f"{r['satis_kopyasi']} satış kopyası kaldırıldı.")
    if d["satista_kalan"] or d["satista_iade"]:
        st.info(yeniden_yukle_metni(d))
    if d["bagli"]:
        with st.expander(f"Bağlı kaydı olduğu için dokunulmayan {len(d['bagli'])} fatura (elle düzeltin)"):
            st.dataframe(pd.DataFrame(d["bagli"], columns=["Fatura No", "Neden"]), hide_index=True, width="stretch")


def duzenleme(con):
    """Veri ve ayarlar › Kurum bilgileri › Şubeler sekmesi."""
    st.subheader("Şubeler")
    st.caption("Bir vergi numarasıyla birden çok şube işletiyorsanız şubelerinizi burada bir kez tanımlayın: yalnız **şube adları** yeter.",
               help="İsterseniz şubenin adresini (il / ilçe / mahalle) ve faturalarda geçen birkaç kelimeyi ekleyin. Program her faturanın kurumunuza ait "
                    "metninde (not, kalem açıklaması, teslimat ve alıcı adresi; satışta sizin adresiniz) bu bilgileri arar. Tek bir şube bulunursa o şubeye "
                    "yazar. Bulunamazsa ya da iki şube birden geçiyorsa **Şubesi belirsiz** der ve size sorar (Faturalar › Şubesi belirsiz faturalar). "
                    "Şube tanımlamadığınız kurum tek ad altında kalır.")
    ileti_goster()
    onceki_ayrim_notu(con)
    yon_duzeltme_bolumu(con)
    kurumlar = sb.kurumlar(con)
    if not kurumlar:
        st.info("Henüz fatura yok. Faturaları yükledikten sonra şubelerinizi burada tanımlayabilirsiniz.")
        return
    secim = st.selectbox("Kurum", kurumlar, key="sbd_kurum",
                         format_func=lambda x: f"{x[1] or x[2] or 'Kurum'} (vergi no {x[0]}) · {x[3] + x[4]} fatura"
                                               + (f" · {x[5]} şube" if x[5] else " · şube tanımlı değil"))
    vkn = secim[0]
    kapali = _salt()
    k = f"sbd|{vkn}|{_kusak()}"
    ornek = sb.adres_ornekleri(con, vkn)
    if ornek:
        st.caption("Bilgi – faturalarınızda kurumunuz için şu adresler görülüyor: " +
                   "; ".join(f"{arayuz.md_kacis(o)} ({n} fatura)" for o, n in ornek) + ".")
    liste = sb.tanimlar(con, vkn).get(vkn, [])
    satirlar = [_sube_kutusu(f"{k}|{i}", t, kapali) for i, t in enumerate(liste)]
    st.caption("Yeni şube:" if liste else "Şubelerinizi yazın (her kutuya bir şube; ikinci şube için kaydettikten sonra yeni kutu açılır):")
    satirlar.append(_sube_kutusu(f"{k}|yeni", {}, kapali))
    if not liste:
        satirlar.append(_sube_kutusu(f"{k}|yeni2", {}, kapali))
    c1, c2 = st.columns(2)
    if c1.button("Kaydet", type="primary" if not liste else "secondary", key=f"{k}|kaydet", disabled=kapali):
        try:
            not_ = sb.tanim_yaz(con, vkn, satirlar)
        except ValueError as e:
            st.error(str(e))
        else:
            _yenile("Kaydedildi. Kayıtlı faturalara uygulamak için **Şubelere ayır**'a basın; yeni yüklenen faturalar zaten bu "
                    "tanımlarla ayrılır." + (f" {arayuz.md_kacis(not_)}" if not_ else ""))
    if c2.button("Şubelere ayır", type="primary" if liste else "secondary", key=f"{k}|ayir", disabled=kapali or not liste,
                 help="Bu kurumun kayıtlı faturaları şube tanımlarına göre yeniden ayrılır. Elle atadığınız faturalara dokunulmaz."):
        kaydedildi, not_ = False, ""
        if _degisti(satirlar, liste):                  # Kaydet'e basılmamış değişiklik önce kaydedilir
            try:
                not_ = sb.tanim_yaz(con, vkn, satirlar)
                kaydedildi = True
            except ValueError as e:
                st.error(str(e))
                st.stop()
        try:
            with st.spinner("Faturalar şubelere ayrılıyor…"):
                sonuc = sb.subelere_ayir(con, vkn)
        except ValueError as e:
            st.error(("Şube tanımlarındaki değişiklikler kaydedildi, ancak faturalar ayrılmadı. " if kaydedildi else "") + str(e))
            st.stop()
        _yenile(("Şube tanımlarındaki değişiklikler kaydedildi. " + (not_ + " " if not_ else "") if kaydedildi else "") + sb.ozet(sonuc))
    if len(liste) >= 2:
        _seri_bolumu(con, vkn, liste, k, kapali)
    _firma_bolumu(con, vkn, k, kapali)
    if len(liste) >= 2:
        _liste_bolumu(con, vkn, liste, k, kapali)
    if liste:
        with st.expander("Şube sil"):
            s1, s2 = st.columns([2, 1], vertical_alignment="bottom")
            silinecek = s1.selectbox("Silinecek şube", [t["ad"] for t in liste], key=f"{k}|sil_sec", disabled=kapali)
            st.caption("Şubenin faturaları “Şubesi belirsiz” olur (başka şube kalıyorsa). Son şube silinirse kurum şubesiz olur ve "
                       "bütün faturaları bu adla kalır.")
            if s2.button("Şubeyi sil", key=f"{k}|sil", disabled=kapali):
                try:
                    n = sb.sube_sil(con, vkn, silinecek)
                except ValueError as e:
                    st.error(str(e))
                else:
                    _yenile(f"“{silinecek}” silindi" + (f"; {n} alış faturasının şubesi değişti." if n else "."))


def _seri_bolumu(con, vkn, liste, k, kapali):
    seri = sb.seriler(con, vkn)
    if not seri:
        return
    st.markdown("**Satış faturası serileri**")
    st.caption("Satış faturası numaranızın ilk üç hanesi (seri) şubeye göre ayrıysa seriyi şubesine bağlayın.",
               help="O serideki faturalar doğrudan o şubeye yazılır. İki şube aynı seriyi kullanıyorsa “karışık” bırakın; şube metinden aranır.")
    adlar = [t["ad"] for t in liste]
    df = pd.DataFrame({"Seri": [s for s, _, _ in seri], "Fatura": [n for _, n, _ in seri],
                       "Şube": [a if a in adlar else METNE_BAK for _, _, a in seri]})
    yeni = st.data_editor(df, hide_index=True, width="stretch", key=f"{k}|seri", disabled=kapali or ["Seri", "Fatura"],
                          column_config={"Şube": st.column_config.SelectboxColumn(options=[METNE_BAK] + adlar)})
    if st.button("Seri eşlemesini kaydet", key=f"{k}|seri_kaydet", disabled=kapali):
        try:
            sb.seri_yaz(con, vkn, {r["Seri"]: ("" if r["Şube"] in (None, METNE_BAK) else r["Şube"]) for _, r in yeni.iterrows()})
        except ValueError as e:
            st.error(str(e))
        else:
            _yenile("Seri eşlemesi kaydedildi. Kayıtlı satış faturalarına uygulamak için **Şubelere ayır**'a basın.")


def _firma_bolumu(con, vkn, k, kapali):
    kural = sb.firma_kurallari(con, vkn)
    if not kural:
        return
    st.markdown("**Firma kuralları** (“bu firmanın faturaları hep bu şubeye”)")
    st.caption("Faturasında şube bulunamayan alış faturaları firmanın kuralına uyar.",
               help="Faturanın metni açıkça başka bir şubeyi gösteriyorsa metin kazanır; o faturaların sayısı “Metinle çelişen” sütunundadır.")
    df = pd.DataFrame({"_s": [r[1] for r in kural], "Sil": [False] * len(kural), "Firma": [r[2] for r in kural],
                       "Şube": [r[3] for r in kural], "Fatura": [r[4] for r in kural], "Metinle çelişen": [r[5] for r in kural]})
    yeni = st.data_editor(df, hide_index=True, width="stretch", key=f"{k}|firma", disabled=kapali or ["Firma", "Şube", "Fatura", "Metinle çelişen"],
                          column_config={"_s": None, "Sil": st.column_config.CheckboxColumn(default=False)})
    sil = [r["_s"] for _, r in yeni.iterrows() if r["Sil"]]
    if st.button("Seçilen kuralları sil", key=f"{k}|firma_sil", disabled=kapali or not sil):
        for s in sil:
            sb.firma_kurali_sil(con, vkn, s)
        _yenile(f"{len(sil)} firma kuralı silindi (faturaların şubesi değişmedi; yeniden ayırmak için **Şubelere ayır**).")


# ============================================= geçmiş faturaların şube listesi (09.12.2026)
def _liste_bolumu(con, vkn, liste, k, kapali):
    """Kurumun kendi listesiyle geçmiş alış faturalarını şubeye yazma (sube_liste.py): her şube için ayrı dosya, önce ön izleme, sonra tek
    düğmeyle yazma; ardından firma kuralı önerileri."""
    import dosya_aktar as da
    import sube_liste as sl
    oneriler = sl.firma_onerileri(con, vkn)
    with st.expander("📥 Geçmiş faturaların şube listesi (Excel / CSV)" + (f" · {len(oneriler)} firma kuralı önerisi" if oneriler else ""),
                     expanded=bool(oneriler) or st.session_state.get("_sube_liste_acik", False)):
        st.caption("Geçmiş faturalarda şube yazmıyorsa, her şube için **fatura numarası ve firma adı** listesini yükleyin. Yalnız alış faturaları içindir.",
                   help="Listeyi muhasebe programınızdan alın. Program faturaları numarasıyla bulur, firma adıyla doğrular ve o şubeye yazar. Liste, faturanın "
                        "metninden bulunan şubenin önüne geçer; elle atadığınız faturalara dokunulmaz. Bulunamayan ya da tutmayan satırlar nedeniyle "
                        "gösterilir ve yazılmaz.")
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        sube = c1.selectbox("Listenin şubesi", [t["ad"] for t in liste], index=None, placeholder="Şube seçin", key=f"{k}|ls_sube",
                            disabled=kapali)
        c2.download_button("⬇️ Şablonu indir (Excel)", sl.sablon(), file_name="sube_listesi_sablon.xlsx", key=f"{k}|ls_sablon",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        dosya = st.file_uploader("Bu şubenin fatura listesi (.xlsx ya da .csv; “Fatura No” sütunu zorunlu, “Firma” ve “Firma Vergi No” "
                                 "isteğe bağlı)", type=["xlsx", "csv"], key=f"{k}|ls_dosya", disabled=kapali or not sube)
        if dosya is not None and sube:
            try:
                tablo, satir_no, yoksayilan = sl.dosya_oku(dosya.getvalue(), dosya.name)
                cozum = sl.cozumle(con, vkn, sube, tablo, satir_no)
            except (da.Hata, ValueError) as e:
                st.error(str(e))
            else:
                if yoksayilan:
                    st.caption(":orange[Kullanılmayan sütunlar: " + ", ".join(yoksayilan[:8]) + "]")
                parca = [f"{cozum['okunan']} satır okundu", f"**{len(cozum['yazilacak'])} fatura “{sube}” şubesine yazılacak**"]
                if cozum["celisen"]:
                    parca.append(f"bunların {len(cozum['celisen'])} tanesinde fatura metni başka şubeyi gösteriyor (liste geçerli)")
                if cozum["zaten"]:
                    parca.append(f"{cozum['zaten']} fatura zaten bu listeden yazılmış")
                if cozum["elle"]:
                    parca.append(f"elle atanmış {len(cozum['elle'])} faturaya dokunulmayacak")
                if cozum["tekrar"]:
                    parca.append(f"{cozum['tekrar']} satır dosyada tekrar ediyor")
                if cozum["sorun"]:
                    parca.append(f":orange[{len(cozum['sorun'])} satır yazılmayacak (aşağıda nedeni)]")
                st.markdown("; ".join(parca) + ".")
                if cozum["celisen"]:
                    with st.expander(f"Metinle çelişen {len(cozum['celisen'])} fatura"):
                        st.dataframe(pd.DataFrame(cozum["celisen"], columns=["Fatura No", "Firma", "Şimdiki şube", "Nereden"]),
                                     hide_index=True, width="stretch")
                if cozum["sorun"]:
                    st.dataframe(pd.DataFrame(cozum["sorun"], columns=["Satır", "Fatura No", "Firma", "Neden"]), hide_index=True,
                                 width="stretch")
                if cozum["elle"]:
                    with st.expander(f"Elle atanmış {len(cozum['elle'])} fatura (dokunulmaz)"):
                        st.dataframe(pd.DataFrame(cozum["elle"], columns=["Satır", "Fatura No", "Firma", "Şube"]), hide_index=True,
                                     width="stretch")
                if st.button(f"{len(cozum['yazilacak'])} faturayı “{sube}” şubesine yaz", type="primary", key=f"{k}|ls_yaz",
                             disabled=kapali or not cozum["yazilacak"]):
                    try:
                        s = sl.yaz(con, vkn, sube, cozum)
                    except ValueError as e:
                        st.error(str(e))
                    else:
                        st.session_state["_sube_liste_acik"] = True
                        _yenile(f"{s['yazilan']} fatura “{sube}” şubesine yazıldı ({s['degisen']} tanesinin şubesi değişti"
                                + (f"; {s['celisen']} tanesinde metin başka şubeyi gösteriyordu" if s["celisen"] else "")
                                + (f"; {s['tamamlanan']} belirsiz fatura aynı firmanın faturalarına bakılarak tamamlandı" if s["tamamlanan"] else "")
                                + "). Diğer şubelerin listelerini de aynı yolla yükleyin.")
        yuklu = sl.listeler(con, vkn)
        if yuklu:
            st.markdown("**Yüklenmiş listeler:** " + "; ".join(f"{s}: {n} fatura" for s, n in yuklu))
            g1, g2 = st.columns([2, 1], vertical_alignment="bottom")
            geri = g1.selectbox("Listesi geri alınacak şube", [s for s, _ in yuklu], index=None, placeholder="Şube seçin",
                                key=f"{k}|ls_geri_sube", disabled=kapali,
                                help="Yanlış şube seçilerek yüklenen listeyi geri alır: o faturalar şube tanımlarına göre yeniden ayrılır "
                                     "(bulunamayan “Şubesi belirsiz” olur). Elle atamalar ve firma kuralları değişmez.")
            if g2.button("Bu şubenin listesini geri al", key=f"{k}|ls_geri", disabled=kapali or not geri):
                try:
                    n, kalan = sl.liste_geri_al(con, vkn, geri)
                except ValueError as e:
                    st.error(str(e))
                else:
                    st.session_state["_sube_liste_acik"] = True
                    _yenile(f"“{geri}” listesinden verilen {n} faturanın şubesi geri alındı ve yeniden ayrıldı"
                            + (f"; {kalan} tanesinin şubesi belirsiz (Faturalar › Şubesi belirsiz faturalar)" if kalan else "") + ".")
        if oneriler:
            st.markdown("**Firma kuralı önerileri**")
            st.caption("Bu firmaların listelerinizdeki faturalarının hepsi aynı şubede.",
                       help="Onaylarsanız “bu firmanın faturaları hep bu şubeye” kuralı yazılır: şubesi bulunamayan (bugünkü ve gelecek) faturaları o şubeye "
                            "gider. Metninde başka şube yazan fatura metne uyar.")
            df = pd.DataFrame({"_s": [o[0] for o in oneriler], "Onayla": [False] * len(oneriler), "Firma": [o[1] for o in oneriler],
                               "Şube": [o[2] for o in oneriler], "Listedeki fatura": [o[3] for o in oneriler],
                               "Şubesi bulunamamış fatura": [o[4] for o in oneriler]})
            yeni = st.data_editor(df, hide_index=True, width="stretch", key=f"{k}|ls_oneri",
                                  disabled=kapali or [c for c in df.columns if c != "Onayla"],
                                  column_config={"_s": None, "Onayla": st.column_config.CheckboxColumn(default=False)})
            secilen = [(r["_s"], r["Şube"]) for _, r in yeni.iterrows() if r["Onayla"]]
            if st.button(f"Seçilen {len(secilen)} firma kuralını yaz", key=f"{k}|ls_kural", disabled=kapali or not secilen):
                try:
                    n, ek = sl.firma_kurallarini_yaz(con, vkn, secilen)
                except ValueError as e:
                    st.error(str(e))
                else:
                    st.session_state["_sube_liste_acik"] = True
                    _yenile(f"{n} firma kuralı yazıldı" + (f"; {ek} fatura kurala göre şubesine geçti" if ek else "") + ".")

# ======================================================= şubesi belirsiz faturalar
def belirsiz_bolumu(con):
    """Faturalar sayfasında “Şubesi belirsiz faturalar”: satırlar seçilir → şube → (alışta) isteğe bağlı firma kuralı. Dönen: sayı."""
    import veritabani as vt
    try:
        n = sb.belirsiz_sayisi(con)
    except Exception:          # bölüm hiçbir zaman sayfayı düşürmez
        return 0
    if not n:
        return 0
    with st.expander(f"⚠️ Şubesi belirsiz faturalar ({n})", expanded=st.session_state.get("_sube_belirsiz_acik", False)):
        ileti_goster()
        st.caption("Bu faturalarda şube bulunamadı ya da birden çok şube geçiyor. Satırları seçip şubeyi verin.",
                   help="Bir firmanın faturaları hep aynı şubeye aitse “Bu firmanın faturaları hep bu şubeye” kutusunu işaretleyin: o firmanın şube bulunamayan "
                        "faturaları bundan sonra kendiliğinden o şubeye yazılır. Faturalarda geçen bir kelimeyi şube tanımına eklemek de (Veri ve ayarlar › "
                        "Kurum bilgileri › Şubeler) benzer faturaları çözer.")
        say = {}
        for v, adet in con.execute("SELECT alici_vkn, COUNT(*) FROM faturalar WHERE birim_kaynak = ? GROUP BY 1", [vt.KAYNAK_BELIRSIZ]):
            say.setdefault(v, [0, 0])[0] = adet
        for v, adet in con.execute("SELECT satici_vkn, COUNT(*) FROM satis_faturalar WHERE birim_kaynak = ? GROUP BY 1", [vt.KAYNAK_BELIRSIZ]):
            say.setdefault(v, [0, 0])[1] = adet
        vknler = sorted(say, key=lambda v: -sum(say[v]))
        vkn = vknler[0] if len(vknler) == 1 else st.selectbox(
            "Kurum", vknler, key="sbb_kurum", format_func=lambda v: f"{sb.kurum_adi(con, v) or sb.unvan(con, v) or v} ({sum(say[v])} fatura)")
        turler = [t for t, i in (("alis", 0), ("satis", 1)) if say[vkn][i]]
        tur = turler[0] if len(turler) == 1 else st.radio(
            "Fatura türü", turler, horizontal=True, key="sbb_tur",
            format_func=lambda t: f"Alış faturaları ({say[vkn][0]})" if t == "alis" else f"Satış faturaları ({say[vkn][1]})")
        if tur == "alis":
            df = pd.read_sql_query(
                "SELECT f.uuid, f.tarih AS 'Tarih', f.fatura_no AS 'Fatura No', COALESCE(sa.unvan, f.satici_unvan) AS 'Firma', "
                "f.odenecek AS 'Ödenecek', f.para_birimi AS 'Para' FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
                "WHERE f.alici_vkn = ? AND f.birim_kaynak = ? ORDER BY 4, f.tarih LIMIT 1000", con, params=[vkn, vt.KAYNAK_BELIRSIZ])
        else:
            df = pd.read_sql_query(
                "SELECT uuid, tarih AS 'Tarih', fatura_no AS 'Fatura No', toplam AS 'Tutar (TL)' FROM satis_faturalar "
                "WHERE satici_vkn = ? AND birim_kaynak = ? ORDER BY tarih LIMIT 1000", con, params=[vkn, vt.KAYNAK_BELIRSIZ])
        k = f"sbb|{vkn}|{tur}|{_kusak()}"
        hepsi = st.checkbox("Tümünü seç", key=f"{k}|hepsi")
        df.insert(1, "Seç", hepsi)
        df["Tarih"] = df["Tarih"].map(arayuz.tr_tarih)
        para = arayuz.para_sutunu()       # düzenlenebilir tablo: '%.2f' İngilizce görünüyordu ("412193.76") – 14.12.2026
        yeni = st.data_editor(df, hide_index=True, width="stretch", key=f"{k}|tablo", disabled=[c for c in df.columns if c != "Seç"],
                              column_config={"uuid": None, "Seç": st.column_config.CheckboxColumn(default=False),
                                             "Ödenecek": para, "Tutar (TL)": para})
        if len(df) >= 1000:
            st.caption("İlk 1.000 fatura gösteriliyor.")
        secilen = [r["uuid"] for _, r in yeni.iterrows() if r["Seç"]]
        adlar = sb.sube_adlari(con, vkn)
        c1, c2 = st.columns([1, 1], vertical_alignment="bottom")
        sube = c1.selectbox("Şube", adlar, index=None, placeholder="Şube seçin", key=f"{k}|sube", disabled=_salt())
        kural = c2.checkbox("Bu firmanın faturaları hep bu şubeye", key=f"{k}|kural", disabled=_salt()) if tur == "alis" else False
        if st.button(f"Seçilen {len(secilen)} faturayı bu şubeye yaz", type="primary", key=f"{k}|yaz",
                     disabled=_salt() or not secilen or not sube):
            try:
                yazilan, ek = sb.belirsizleri_ata(con, tur, secilen, sube, firma_kurali=kural)
            except ValueError as e:
                st.error(str(e))
            else:
                st.session_state["_sube_belirsiz_acik"] = True
                _yenile(f"{yazilan} fatura “{sube}” şubesine yazıldı" + (f"; firma kuralıyla {ek} fatura daha bu şubeye geçti" if ek else "") + ".")
    return n
