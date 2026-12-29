# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import arayuz
import kayit_muhasebe as km
import kayit_sayfalar as kys
import kayit_sozlesme as ks
import kayit_vt as kv
import stok as sk
import urun_onay as uo

TR = lambda t: f"{str(t)[8:10]}.{str(t)[5:7]}.{str(t)[:4]}" if t else "–"
TL = lambda k: kv.tl(int(k or 0))


def _izin(ad):
    return kv.izin(kys.K(), ad)


def telefon_gorunumu():
    if (kys.K() or {}).get("rol") == "destek":
        st.session_state["us_telefon"] = True
        return True
    st.session_state["us_telefon"] = kys.telefon_anahtari("us_telefon_anahtar")
    return st.session_state["us_telefon"]


def teslim_tablosu(urunler):
    return pd.DataFrame({"Ürün": urunler["ad"].tolist(), "Beden": urunler["beden"].tolist(), "Fiyat (TL)": (urunler["fiyat"] / 100).tolist(),
                         "Eldeki": urunler["stok"].tolist(), "Adet": 0}, index=urunler["id"].tolist())


def iade_tablosu(kalemler):
    return pd.DataFrame({"Ürün": [f"{r.ad}{' – ' + r.beden if r.beden else ''}" for r in kalemler.itertuples()], "Teslim edilen": kalemler["miktar"].tolist(),
                         "Daha önce iade": kalemler["iade_miktar"].tolist(), "İade adedi": 0}, index=kalemler["sira"].tolist())


def sayfa_satis(ana, surum, durum, f):
    st.title("Ürün Satışı")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "us_sirket")
        if not sirket:
            return
        adlar = ((["Teslim", "Teslimler ve iade"] if _izin("satis_teslim") else [])
                 + (["Kitap onayları"] if _izin("satis_teslim") or _izin("tahsilat_yaz") else [])
                 + (["Ödeme bekleyenler"] if _izin("tahsilat_yaz") or _izin("stok_gor") else []))
        if not adlar:
            st.info("Bu sayfa Destek hizmetleri, Muhasebe ve Yönetici içindir.")
            return
        t = dict(zip(adlar, kys.sekmeler(adlar, "sk_urunsatis")))
        if "Teslim" in t:
            with t["Teslim"]:
                _teslim(con, sirket)
            with t["Teslimler ve iade"]:
                _teslimler(con, sirket)
        if "Kitap onayları" in t:
            with t["Kitap onayları"]:
                _kitap_onaylari(con, sirket)
        if "Ödeme bekleyenler" in t:
            with t["Ödeme bekleyenler"]:
                _odeme(con, sirket)
    finally:
        con.close()


_IMZA_HTML = '<div class="mab-imza"><canvas></canvas><button type="button">Temizle</button></div>'
_IMZA_CSS = (".mab-imza{position:relative}.mab-imza canvas{width:100%;height:190px;border:2px dashed #888;border-radius:8px;background:#fff;"
             "touch-action:none;display:block}.mab-imza button{position:absolute;right:8px;top:8px;padding:4px 12px;border-radius:6px;"
             "border:1px solid #888;background:#f4f4f4;font-size:14px}")
_IMZA_JS = """export default function(component){
  const {setStateValue, parentElement} = component;
  const cv = parentElement.querySelector('canvas'), btn = parentElement.querySelector('button');
  if (!cv || cv.dataset.hazir) return;
  cv.dataset.hazir = '1';
  const ctx = cv.getContext('2d');
  const r0 = cv.getBoundingClientRect();
  cv.width = Math.max(300, Math.round(r0.width)); cv.height = 190;
  ctx.lineWidth = 2.5; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#000';
  let ciz = false, cizildi = false;
  const nokta = e => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * cv.width / r.width, (e.clientY - r.top) * cv.height / r.height]; };
  cv.addEventListener('pointerdown', e => { ciz = true; try { cv.setPointerCapture(e.pointerId); } catch (_) {} const [x, y] = nokta(e); ctx.beginPath(); ctx.moveTo(x, y); e.preventDefault(); });
  cv.addEventListener('pointermove', e => { if (!ciz) return; const [x, y] = nokta(e); ctx.lineTo(x, y); ctx.stroke(); cizildi = true; e.preventDefault(); });
  const bitir = () => { if (!ciz) return; ciz = false; if (cizildi) setStateValue('imza', cv.toDataURL('image/png')); };
  cv.addEventListener('pointerup', bitir); cv.addEventListener('pointercancel', bitir);
  btn.addEventListener('click', () => { ctx.clearRect(0, 0, cv.width, cv.height); cizildi = false; setStateValue('imza', ''); });
}"""
_imza_bileseni = None


def imza_kutusu(key):
    global _imza_bileseni
    import base64
    if _imza_bileseni is None:
        _imza_bileseni = st.components.v2.component("mab_teslim_imza", html=_IMZA_HTML, css=_IMZA_CSS, js=_IMZA_JS)
    r = _imza_bileseni(key=key, on_imza_change=lambda: None)
    veri = getattr(r, "imza", None) if r is not None else None
    if not veri or not str(veri).startswith("data:image/png;base64,"):
        return None
    try:
        return base64.b64decode(str(veri).split(",", 1)[1], validate=True)
    except ValueError:
        return None


def _teslim_imzalat(con, sid):
    im = sk.teslim_imzasi(con, sid)
    if im:
        st.caption(f"✅ Teslim fişi dijital olarak imzalandı{(' – ' + im['teslim_alan']) if im['teslim_alan'] else ''}. İmza fişte görünür.")
        return
    with st.expander("✍️ Teslim alana telefondan imzalatın (isteğe bağlı)"):
        st.caption("Teslim alan kişi aşağıdaki kutuya parmağıyla imza atar. İmza zorunlu değildir.",
                   help="İmza teslim fişine basılır; muhasebe ödeme alırken çıktıyı veliye bu imzayla verir. Kâğıt fişe ıslak imza da alınabilir.")
        ad = st.text_input("Teslim alanın adı soyadı (isteğe bağlı)", key=f"us_imza_ad|{sid}" + kys.G())
        png = imza_kutusu(f"us_imza|{sid}")
        if png:
            st.image(png, caption="Kaydedilecek imza", width=240)
        if st.button("İmzayı kaydet", key=f"us_imza_kaydet|{sid}" + kys.G(), disabled=not png, type="primary"):
            tamam, _ = kys.dene(sk.imza_kaydet, con, kys.K(), sid, png, ad, baglanti=con)
            if tamam:
                st.session_state["kayit_ileti"] = "İmza kaydedildi; teslim fişine basıldı."
                kys.yenile()


def _son_teslim(con):
    sid = st.session_state.get("us_son")
    if not sid:
        return
    try:
        s = sk.satis(con, sid)
    except sk.Hata:
        return
    with st.container(border=True):
        st.success(f"Teslim kaydedildi: **{s['no']}** · {TL(s['toplam'])} TL. Veliyi ödeme için **muhasebeye yönlendirin**.")
        _teslim_imzalat(con, sid)
        kys.belge_dugmeleri(sk.teslim_fisi_bloklari(con, sid), f"teslim_fisi_{s['no']}", f"us_fis|{sid}", onizle=True)
        if st.button("Yeni teslim", key="us_yeni"):
            st.session_state.pop("us_son", None)
            st.rerun()


def _sepet():
    s = st.session_state.get("us_sepet")
    if not s or s["kusak"] != kys.G():
        s = st.session_state["us_sepet"] = {"kusak": kys.G(), "no": 0, "adet": {}}
    return s


def _sepeti_bosalt():
    s = _sepet()
    s["no"] += 1
    s["adet"] = {}


def _sepet_dokumu(ur, secim):
    u = ur.set_index("id")
    st.markdown("**Teslim edilecekler**")
    if not secim:
        st.caption("Henüz ürün seçilmedi.")
        return
    st.markdown("\n".join(f"- {arayuz.md_kacis(str(u.loc[i, 'etiket']))} · **{a} adet** · {TL(int(u.loc[i, 'fiyat']) * a)} TL" for i, a in secim))
    st.button("Sepeti boşalt", key="us_bosalt" + kys.G(), on_click=_sepeti_bosalt)


def _teslim(con, sirket):
    _son_teslim(con)
    ur = sk.urunler(con, sirket)
    if ur.empty:
        kys.bos_durum("Henüz ürün tanımlanmadı.", "➕ Ürün kartı ekle", "stok", "Ürün kartları", izin="stok_yaz", anahtar="bos_us_urun",
                      yoksa="Henüz ürün tanımlanmadı. Muhasebeden ürünlerin tanımlanmasını isteyin.")
        return
    c1, c2 = st.columns([3, 1])
    disi = (c2.checkbox("Öğrenci dışı satış", key="us_disi" + kys.G(), help="Alıcı öğrenci velisi değilse. Alıcı adı kaydedilmez; bedeli hemen "
                        "“Ödeme bekleyenler”den tahsil edin. Bu satışı yalnız tahsilat yetkisi olan kullanıcı yapar.")
            if _izin("tahsilat_yaz") else False)
    ogr = None
    if not disi:
        liste = sk.ogrenci_listesi(con, sirket, kys.SUBELER(con))
        if not liste:
            st.info("Kayıtlı öğrenci yok." + (" Öğrenci dışı satış için sağdaki kutuyu işaretleyin." if _izin("tahsilat_yaz") else ""))
        else:
            ad = {r["id"]: f"{r['ad']}" + (f" ({r['sinif']})" if r["sinif"] else "") for r in liste}
            from collections import Counter
            cift = {e for e, n in Counter(ad.values()).items() if n > 1}
            ad = {i: (e + f" · kayıt #{i}" if e in cift else e) for i, e in ad.items()}
            ogr = c1.selectbox("Öğrenci (adını yazarak arayın)", [None] + list(ad), format_func=lambda i: "– seçin –" if i is None else ad[i], key="us_ogr" + kys.G())
    kategoriler = sorted(ur["kategori"].fillna("Diğer").unique())
    kat = st.pills("Kategori", kategoriler, selection_mode="multi", key="us_kat", label_visibility="collapsed") if len(kategoriler) > 1 else []
    gos = ur[ur["kategori"].isin(kat)] if kat else ur
    sepet = _sepet()
    if telefon_gorunumu():
        ara = ks.arama(st.text_input("Ürün ara", key="us_ara", placeholder="🔍 Ürün adı ya da beden", label_visibility="collapsed"))
        st.caption("Verilecek ürünün adedini **+** ile artırın. Fiyat ürün kartından gelir; değiştirilemez.")
        gosterilen = set(gos["id"])
        for r in ur.itertuples():
            if r.id not in gosterilen or (ara and ara not in ks.arama(r.etiket)):
                continue
            anahtar = f"us_adet|{r.id}" + (f"|{sepet['no']}" if sepet["no"] else "") + kys.G()
            if anahtar not in st.session_state:
                st.session_state[anahtar] = min(sepet["adet"].get(int(r.id), 0), max(int(r.stok), 0))
            sepet["adet"][int(r.id)] = int(st.number_input(f"{r.etiket} · {TL(r.fiyat)} TL · eldeki {int(r.stok)}", 0, max(int(r.stok), 0), step=1, key=anahtar,
                                                           disabled=r.stok <= 0 or r.fiyat <= 0) or 0)
    else:
        t_anahtar = f"us_tablo|{','.join(kat)}" + (f"|{sepet['no']}" if sepet["no"] else "") + kys.G()
        if t_anahtar not in st.session_state:
            st.session_state["us_tablo_ilk"] = dict(sepet["adet"])
        tablo = teslim_tablosu(gos)
        tablo["Adet"] = [st.session_state["us_tablo_ilk"].get(int(i)) or a for i, a in zip(tablo.index, tablo["Adet"])]
        st.caption("Verilecek ürünlerin **Adet** sütununu doldurun. Fiyat ürün kartından gelir; bu ekranda değiştirilemez.")
        dz = st.data_editor(tablo, hide_index=True, width="stretch", disabled=["Ürün", "Beden", "Fiyat (TL)", "Eldeki"], key=t_anahtar,
                            column_config={"Fiyat (TL)": arayuz.para_sutunu(),
                                           "Adet": st.column_config.NumberColumn(min_value=0, max_value=999, step=1, format="%d")})
        sepet["adet"].update({int(i): int(a) for i, a in zip(dz.index, dz["Adet"].fillna(0))})
    secim = [(int(i), sepet["adet"][int(i)]) for i in ur["id"] if sepet["adet"].get(int(i), 0) > 0]
    toplam = sum(int(ur.set_index("id").loc[i, "fiyat"]) * a for i, a in secim)
    yetersiz = [ur.set_index("id").loc[i, "etiket"] for i, a in secim if a > ur.set_index("id").loc[i, "stok"]]
    fiyatsiz = [ur.set_index("id").loc[i, "etiket"] for i, a in secim if ur.set_index("id").loc[i, "fiyat"] <= 0]
    _sepet_dokumu(ur, secim)
    c1, c2 = st.columns([2, 1])
    c1.metric("Toplam (KDV dahil)", f"{TL(toplam)} TL", f"{sum(a for _, a in secim)} adet" if secim else None, delta_color="off", delta_arrow="off")
    if yetersiz:
        st.error("Stok yetmiyor: " + ", ".join(yetersiz) + ". Adedi azaltın ya da muhasebeye stok girişini sorun.")
    if fiyatsiz:
        st.error("Satış fiyatı tanımlı değil: " + ", ".join(fiyatsiz) + ". Muhasebeden fiyatın girilmesini isteyin.")
    eksik = uo.eksik_onay(con, sirket, int(ogr), secim) if ogr and not disi and secim else []
    hazir = bool(secim) and not yetersiz and not fiyatsiz and (disi or ogr) and not eksik
    if ogr and not disi:
        c1.markdown(f"#### Teslim alacak: {ad[ogr]}")
    if eksik:
        _kitap_onayi_gerekli(con, sirket, int(ogr), eksik)
    c2.write("")
    sube = None
    if disi and kys.SUBELER(con) is not None:
        subeler = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? ORDER BY ad", [sirket]) if r["id"] in kys.SUBELER(con)}
        if len(subeler) > 1:
            sube = c1.selectbox("Satışın yazılacağı şube", list(subeler), format_func=subeler.get, key="us_disi_sube" + kys.G())
        elif subeler:
            sube = next(iter(subeler))
    if c2.button("Teslim et", type="primary", disabled=not hazir, key="us_teslim" + kys.G(), width="stretch"):
        tamam, sid = kys.dene(sk.satis_olustur, con, kys.K(), sirket, secim, None if disi else int(ogr), sube)
        if tamam:
            st.session_state["us_son"] = sid
            kys.yenile()
    if not hazir and secim and not (disi or ogr):
        st.caption(":red[Öğrenciyi seçin.]" if not _izin("tahsilat_yaz") else ":red[Öğrenciyi seçin ya da “Öğrenci dışı satış” kutusunu işaretleyin.]")


def _ogrenci_adlari(liste):
    ad = {r["id"]: f"{r['ad']}" + (f" ({r['sinif']})" if r["sinif"] else "") for r in liste}
    from collections import Counter
    cift = {e for e, n in Counter(ad.values()).items() if n > 1}
    return {i: (e + f" · kayıt #{i}" if e in cift else e) for i, e in ad.items()}


def _zaman(z):
    return f"{TR(z)} {str(z)[11:16]}" if z else ""


def _form_dugmeleri(con, oid, anahtar):
    o = uo.onay(con, oid)
    bl = uo.form_bloklari(con, oid)
    ad = f"kitap_veli_onayi_{o['no']}"
    c1, c2 = st.columns(2)
    c1.download_button("🖨️ Onay formunu yazdır (sayfa)", lambda: uo.html_yap(bl, ad).encode("utf-8"), file_name=f"{ad}.html", mime="text/html",
                       key=f"{anahtar}_h", help="İndirilen sayfa tarayıcıda açılır; üstündeki düğmeyle yazdırılır. İki nüsha yazdırın: biri veliye, "
                                                "imzalı biri kuruma.")
    c2.download_button("⬇️ Word olarak indir", lambda: uo.docx_yap(bl), file_name=f"{ad}.docx", mime=kys.DOCX, key=f"{anahtar}_w")


def _onay_kaydet_alani(con, r, anahtar):
    if not _izin("tahsilat_yaz"):
        st.caption("İmzalı formu **Kayıt ya da Muhasebe birimine** teslim edin. Onay kaydedilince kitap teslim edilebilir; o zamana kadar "
                   "teslim yapılamaz.")
        return False
    tarama = st.file_uploader("Taranmış imzalı form (isteğe bağlı – PDF, PNG ya da JPG, en çok 5 MB)", type=["pdf", "png", "jpg", "jpeg"],
                              key=f"{anahtar}_tar" + kys.G())
    if st.button("✅ İmzalı veli onayı alındı", key=f"{anahtar}_kaydet" + kys.G(), type="primary",
                 help="Veli formu imzalayıp kuruma verdiyse basın. Kaydeden ve zaman işlem günlüğüne yazılır."):
        tamam, _ = kys.dene(uo.onay_kaydet, con, kys.K(), int(r["id"]), tarama.getvalue() if tarama else None)
        if tamam:
            st.session_state["kayit_ileti"] = f"İmzalı veli onayı kaydedildi ({r['no']}). Kitap artık teslim edilebilir."
            return True
    return False


def _iptal_alani(con, r, anahtar):
    k = kys.K() or {}
    yetkili = ((r["durum"] == "imzali" and _izin("onay"))
               or (r["durum"] == "bekliyor" and (_izin("tahsilat_yaz") or (_izin("satis_teslim") and r["hazirlayan"] == k.get("ad")))))
    if not yetkili:
        return
    c1, c2 = st.columns([3, 1])
    neden = c1.text_input("İptal nedeni", key=f"{anahtar}_ipt_neden" + kys.G(), placeholder="ör. veli kitapları dışarıdan alacak")
    c2.write("")
    if c2.button("Formu iptal et", key=f"{anahtar}_ipt" + kys.G(), disabled=len(neden.strip()) < 3):
        if kys.dene(uo.onay_iptal, con, k, int(r["id"]), neden, basari="Form iptal edildi.")[0]:
            kys.yenile()


def _kitap_onayi_gerekli(con, sirket, ogr, eksik):
    with st.container(border=True):
        st.warning("📚 **Kitap, imzalı veli onayı kaydedilmeden teslim edilemez.** " + "; ".join(f"{e['etiket']}: {e['neden']}" for e in eksik) + ".")
        st.caption("Adımlar: (1) veli onay formunu hazırlayıp iki nüsha yazdırın, (2) veliye imzalatın, (3) imzalı formu kaydettirin, (4) kitabı teslim edin.",
                   help="İmzalı formu Kayıt ya da Muhasebe birimi “İmzalı veli onayı alındı” olarak kaydeder. Kıyafet ve diğer ürünler için onay gerekmez.")
        kalemler = sorted((e["urun_id"], e["eksik_adet"]) for e in eksik)
        bekleyen = uo.onaylar(con, sirket, ogrenci_id=ogr, donem=kv.donem_bugun(), durum="bekliyor")
        ayni = False
        for r in bekleyen.to_dict("records"):
            kl = uo.onay_kalemleri(con, r["id"])
            ayni = ayni or sorted(zip(kl["urun_id"].tolist(), kl["adet"].tolist())) == kalemler
            st.markdown(f"**Form {r['no']}** – imza bekliyor · {r['kitaplar']} · {TL(r['toplam'])} TL")
            _form_dugmeleri(con, r["id"], f"us_ko|{r['id']}")
            if _onay_kaydet_alani(con, r, f"us_ko|{r['id']}"):
                st.rerun()
        if not ayni and st.button("📝 Veli onay formunu hazırla" if bekleyen.empty else "📝 Bu seçime göre yeni form hazırla", key="us_ko_hazirla",
                                  type="primary" if bekleyen.empty else "secondary"):
            if kys.dene(uo.form_hazirla, con, kys.K(), sirket, ogr, kalemler)[0]:
                st.session_state["kayit_ileti"] = "Veli onay formu hazırlandı. Yazdırıp veliye imzalatın."
                st.rerun()


def _yeni_form(con, sirket):
    ur = sk.urunler(con, sirket)
    kitaplar = ur[[uo.kitap_mi(x) for x in ur["kategori"]]] if not ur.empty else ur
    if kitaplar.empty:
        st.caption(f"“{uo.KATEGORI}” kategorisinde ürün tanımlı değil.")
        return
    with st.expander("📝 Yeni veli onay formu hazırla"):
        ad = _ogrenci_adlari(sk.ogrenci_listesi(con, sirket, kys.SUBELER(con)))
        ogr = st.selectbox("Öğrenci (adını yazarak arayın)", [None] + list(ad), format_func=lambda i: "– seçin –" if i is None else ad[i],
                           key="us_kol_ogr" + kys.G())
        yillar = uo.donem_secenekleri()
        donem = kys.donem_kutusu(f"us_kol_donem|{ogr}" + kys.G(), yillar, etiket="Formun öğretim yılı", varsayilan=uo.varsayilan_donem(con, ogr),
                             help="Erken kayıtta gelecek öğretim yılının kitapları için form hazırlanabilir. Öğrencinin gelecek yıl için onaylı "
                                  "sözleşmesi varsa gelecek yıl seçili gelir. Kitap, teslim tarihinin öğretim yılına ait imzalı formla teslim edilir.")
        st.caption("Formda yer alacak kitapların adedini yazın. Fiyat ürün kartından gelir ve formda sabitlenir.")
        secim = []
        for r in kitaplar.itertuples():
            a = st.number_input(f"{r.etiket} · {TL(r.fiyat)} TL", 0, 999, step=1, key=f"us_kol_adet|{r.id}" + kys.G(), disabled=r.fiyat <= 0)
            if a:
                secim.append((int(r.id), int(a)))
        if st.button("Formu hazırla", type="primary", disabled=not (ogr and secim), key="us_kol_hazirla" + kys.G()):
            if kys.dene(uo.form_hazirla, con, kys.K(), sirket, int(ogr), secim, None, int(donem))[0]:
                st.session_state["kayit_ileti"] = (f"{donem}–{donem + 1} öğretim yılı için veli onay formu hazırlandı; yukarıdan öğretim yılını seçip "
                                                   "“İmza bekleyen formlar” listesinden yazdırın.")
                kys.yenile()


def _kitap_onaylari(con, sirket):
    st.caption("Kitap, veliye onay formu imzalatılıp onay kaydedildikten sonra teslim edilir.",
               help="Teslimden önce veliye “Kitap Satışı Veli Onay ve Satış Sözleşmesi” imzalatılır. İmzalı onayı Kayıt, Muhasebe ya da Yönetici kaydeder.")
    bugun = kv.donem_bugun()
    yil = kys.donem_kutusu("us_kol_yil", [bugun + 1, bugun, bugun - 1], varsayilan=bugun)
    sube = kys.SUBELER(con)
    bek = uo.onaylar(con, sirket, donem=yil, durum="bekliyor", sube_idler=sube)
    st.markdown(f"**İmza bekleyen formlar ({len(bek)})**")
    if bek.empty:
        st.caption("İmza bekleyen form yok.")
    for r in bek.to_dict("records"):
        with st.expander(f"{r['no']} · {r['ogrenci'] or ''} · {TL(r['toplam'])} TL · hazırlayan {r['hazirlayan'] or ''} ({TR(r['hazirlama'])})"):
            st.caption(r["kitaplar"] or "")
            _form_dugmeleri(con, r["id"], f"us_kol|{r['id']}")
            if _onay_kaydet_alani(con, r, f"us_kol|{r['id']}"):
                kys.yenile()
            _iptal_alani(con, r, f"us_kol|{r['id']}")
    if yil >= bugun:
        _yeni_form(con, sirket)
    tum = uo.onaylar(con, sirket, donem=yil, sube_idler=sube)
    gecmis = tum[tum["durum"] != "bekliyor"]
    st.markdown("**Kaydedilen ve iptal edilen onaylar**")
    if gecmis.empty:
        st.caption("Bu öğretim yılında kaydedilmiş onay yok.")
        return
    st.dataframe(pd.DataFrame({"Form no": gecmis["no"].tolist(), "Öğrenci": gecmis["ogrenci"].fillna("").tolist(),
                               "Kitaplar": gecmis["kitaplar"].fillna("").tolist(), "Tutar": (gecmis["toplam"] / 100).tolist(),
                               "Durum": gecmis["durum"].map(uo.DURUMLAR).tolist(), "Onayı kaydeden": gecmis["kaydeden"].fillna("").tolist(),
                               "Onay zamanı": [_zaman(z) for z in gecmis["onay_zamani"]],
                               "Taranmış form": ["var" if x else "" for x in gecmis["tarama_var"]],
                               "İptal": [f"{e} – {n}" if e else "" for e, n in zip(gecmis["iptal_eden"].fillna(""), gecmis["iptal_nedeni"].fillna(""))]}),
                 hide_index=True, width="stretch", column_config={"Tutar": kys.para()})
    gi = gecmis.set_index("id")
    sec = st.selectbox("Formu görüntüle", [None] + gecmis["id"].tolist(), key="us_kol_sec" + kys.G(),
                       format_func=lambda i: "– seçin –" if i is None else f"{gi.loc[i, 'no']} · {gi.loc[i, 'ogrenci'] or ''} · {uo.DURUMLAR[gi.loc[i, 'durum']]}")
    if not sec:
        return
    r = uo.onay(con, int(sec))
    _form_dugmeleri(con, int(sec), f"us_kol_g|{sec}")
    tr = uo.tarama(con, int(sec))
    if tr:
        st.download_button("📎 Taranmış imzalı formu indir", tr[0], file_name=f"kitap_veli_onayi_{r['no']}_imzali.{'jpg' if tr[1] == 'jpeg' else tr[1]}",
                           mime=uo.MIME[tr[1]], key=f"us_kol_tar_ind|{sec}")
    if r["durum"] == "imzali":
        st.caption("İmzalı onay iptal edilirse bu kitapların bundan sonraki teslimi yeni bir imzalı form ister; yapılmış teslimler değişmez.")
        _iptal_alani(con, r, f"us_kol_g|{sec}")


def _teslimler(con, sirket):
    k = kys.K()
    hepsi = _izin("tahsilat_yaz") or _izin("stok_gor")
    c1, c2 = st.columns(2)
    b1 = c1.date_input("Başlangıç", date.today() - timedelta(days=0 if not hepsi else 14), format="DD.MM.YYYY", key="us_tl_b1")
    b2 = c2.date_input("Bitiş", date.today(), format="DD.MM.YYYY", key="us_tl_b2")
    df = sk.satislar(con, sirket, b1, b2, teslim_eden=None if hepsi else k["ad"], sube_idler=kys.SUBELER(con))
    if not hepsi:
        st.caption("Yalnız sizin yaptığınız teslimler listelenir.")
    if df.empty:
        st.caption("Bu aralıkta teslim yok.")
        return
    gecerli = df[df["durum"] != "iptal"]
    iade_ = int(gecerli["iade"].sum())
    st.markdown(f"**{TR(b1.isoformat())}" + ("" if b1 == b2 else f" – {TR(b2.isoformat())}") + f":** {len(gecerli)} teslim · "
                f"{TL(int(gecerli['toplam'].sum()) - iade_)} TL" + (f" ({TL(iade_)} TL iade düşüldü)" if iade_ else ""))
    import kayit_belge as kb
    bl = [("h", f"Ürün teslim listesi – {TR(b1.isoformat())}" + ("" if b1 == b2 else f" – {TR(b2.isoformat())}")),
          ("t", [[{"m": "Satış no", "b": True}, {"m": "Tarih", "b": True}, {"m": "Öğrenci", "b": True}, {"m": "Ürünler", "b": True},
                  {"m": "Durum", "b": True}]] + [[r.no, TR(r.tarih), r.ogrenci or "öğrenci dışı", r.urunler, sk.DURUMLAR.get(r.durum, r.durum)]
                                                 for r in df.itertuples()], [14, 12, 22, 40, 12]),
          ("p", f"Toplam {len(gecerli)} teslim. Teslim eden: {kv.kisi_adi(con, k['ad']) if not hepsi else '—'} · İmza: ....................", {})]
    st.download_button("🖨️ Gün sonu listesi (yazdırılacak sayfa)", kb.html_yap(bl, "teslim_listesi").encode("utf-8"),
                       file_name=f"teslim_listesi_{b1.isoformat()}.html", mime="text/html", key="us_tl_liste")
    st.dataframe(pd.DataFrame({"Satış no": df["no"], "Tarih": df["tarih"].map(TR), "Öğrenci": df["ogrenci"].fillna("öğrenci dışı"), "Ürünler": df["urunler"],
                               "Tutar": df["toplam"] / 100, "Durum": df["durum"].map(sk.DURUMLAR), "Teslim eden": df["teslim_eden"]}),
                 hide_index=True, width="stretch", column_config={"Tutar": kys.para()})
    di = df.set_index("id")
    sid = st.selectbox("İşlem yapılacak teslim", [None] + list(df["id"]), key="us_tl_sec" + kys.G(),
                       format_func=lambda i: "– seçin –" if i is None else f"{di.loc[i, 'no']} · {di.loc[i, 'ogrenci'] or 'öğrenci dışı'} · {TL(di.loc[i, 'toplam'])} TL")
    if not sid:
        return
    s = sk.satis(con, int(sid))
    kys.belge_dugmeleri(sk.teslim_fisi_bloklari(con, int(sid)), f"teslim_fisi_{s['no']}", f"us_tl_fis|{sid}", onizle=False)
    if s["durum"] == "iptal":
        st.caption("Bu teslim iptal edilmiş.")
        return
    kl = sk.satis_kalemleri(con, int(sid))
    kalan_adet = kl["miktar"] - kl["iade_miktar"]
    iade_yetkisi = _izin("onay") or (s["teslim_eden"] == k["ad"] and s["tarih"] == date.today().isoformat() and not s["odenen"])
    if (kalan_adet > 0).any() and not iade_yetkisi:
        st.caption("Bu teslimin iadesini Muhasebe ya da Yönetici kaydeder (Destek hizmetleri yalnız aynı gün kendi yaptığı, henüz ödenmemiş teslimi iade alabilir).")
    if (kalan_adet > 0).any() and iade_yetkisi:
        if s["fatura_no"]:
            st.warning(f"Bu teslimin faturası kesilmiş ({s['fatura_no']}). İade için veliden iade belgesi (iade faturası / gider pusulası) alınmalıdır; mali müşavirinize sorun.")
        st.markdown("**İade al**")
        st.caption("İade edilen ürün stoğa döner, velinin borcu azalır.",
                   help="Beden değişimi için: eskisini iade alın, yenisini “Teslim” sekmesinden verin. Ödenmiş satışta parayı muhasebe geri öder.")
        tablo = iade_tablosu(kl)
        if kys.telefon_mu():
            iade = []
            for sira, r in tablo.iterrows():
                kalan_ = int(r["Teslim edilen"]) - int(r["Daha önce iade"])
                if kalan_ > 0:
                    a = st.number_input(f"{r['Ürün']} · iade edilebilir {kalan_}", 0, kalan_, step=1, key=f"us_iade_adet|{sid}|{sira}" + kys.G())
                    if a:
                        iade.append((int(sira), int(a)))
        else:
            dz = st.data_editor(tablo, hide_index=True, disabled=["Ürün", "Teslim edilen", "Daha önce iade"], key=f"us_iade|{sid}" + kys.G(),
                                column_config={"İade adedi": st.column_config.NumberColumn(min_value=0, step=1, format="%d")})
            iade = [(int(i), int(a)) for i, a in zip(dz.index, dz["İade adedi"].fillna(0)) if a and a > 0]
        if st.button("İadeyi kaydet", disabled=not iade, key="us_iade_kaydet" + kys.G()):
            tamam, tutar = kys.dene(sk.satis_iade, con, k, int(sid), iade)
            if tamam:
                st.session_state["kayit_ileti"] = f"İade alındı: {TL(tutar)} TL."
                kys.yenile()
    odemeler = sk.satis_odemeleri(con, int(sid)) if _izin("onay") else []
    if odemeler:
        with st.expander("Yanlış girilen tahsilatı / geri ödemeyi iptal et"):
            st.caption("İptal edilen tahsilat kasadan / bankadan geri çıkar, satış yeniden ödeme bekler.")
            oi = {o["hareket_id"]: o for o in odemeler}
            hid = st.selectbox("Tahsilat", list(oi), key=f"us_ti_sec|{sid}" + kys.G(),
                               format_func=lambda i: f"{TR(oi[i]['tarih'])} · {oi[i]['belge_no'] or ''} · {TL(oi[i]['tutar'])} TL")
            neden_t = st.text_input("İptal nedeni", key=f"us_ti_neden|{sid}" + kys.G())
            if st.button("Tahsilatı iptal et", key="us_ti" + kys.G()):
                if kys.dene(sk.tahsilat_iptal, con, k, int(hid), neden_t, basari="Tahsilat iptal edildi; satış yeniden ödeme bekliyor.")[0]:
                    kys.yenile()
    if _izin("onay") and not s["odenen"] and not s["iade"]:
        with st.expander("Yanlış girilen teslimi iptal et"):
            neden = st.text_input("İptal nedeni", key=f"us_ipt_neden|{sid}" + kys.G())
            if st.button("Teslimi iptal et", key="us_ipt"):
                if kys.dene(sk.satis_iptal, con, k, int(sid), neden, basari="Teslim iptal edildi; ürünler stoğa döndü.")[0]:
                    kys.yenile()


def _odeme(con, sirket):
    yazar = _izin("tahsilat_yaz")
    tutar_gorur = _izin("tutar_gor")
    kisit = kys.SUBELER(con)
    acik = sk.acik_satislar(con, sirket, kisit)
    ikaz = sk.ikaz_gunu(con)
    geciken = acik[acik["gun"] >= ikaz]
    kys.ozet([("Ödeme bekleyen teslim", len(acik)),
              ("Bekleyen tutar", (TL(acik["kalan"].sum()) if len(acik) else "0,00") + " TL" if tutar_gorur else None),
              (f"{ikaz} gün ve üzeri bekleyen", len(geciken))])
    if len(geciken):
        st.warning(f"**{len(geciken)} teslim {ikaz} günden uzun süredir ödenmedi**" + (f" ({TL(geciken['kalan'].sum())} TL)" if tutar_gorur else "")
                   + ". Ürün teslim edilmiş, tahsilat yapılmamış; veliyi arayın.")
    if acik.empty:
        st.success("Ödeme bekleyen teslim yok.")
    else:
        st.dataframe(pd.DataFrame({"Satış no": acik["no"], "Teslim": acik["tarih"].map(TR), "Bekleyen gün": acik["gun"], "Öğrenci": acik["ogrenci"].fillna("öğrenci dışı"),
                                   "Alıcı (veli)": acik["alici"], "Ürünler": acik["urunler"], "Kalan": acik["kalan"] / 100, "Teslim eden": acik["teslim_eden"]}),
                     hide_index=True, width="stretch", column_config={"Kalan": kys.para()})
        if yazar:
            st.markdown("**Tahsil et**")
            cariler = acik.drop_duplicates("cari_id").set_index("cari_id")
            cid = kys.bos_secim("Alıcı", list(cariler.index), lambda i: f"{cariler.loc[i, 'alici']}"
                                + (f" – {cariler.loc[i, 'ogrenci']}" if cariler.loc[i, "ogrenci"] else ""), "us_od_cari" + kys.G())
            if cid is not None:
                onlar = acik[acik["cari_id"] == cid]
                oi = onlar.set_index("id")
                sec = st.multiselect("Tahsil edilecek teslim(ler)", list(onlar["id"]), default=list(onlar["id"]), key=f"us_od_sec|{cid}" + kys.G(),
                                     format_func=lambda i: f"{oi.loc[i, 'no']} · {TR(oi.loc[i, 'tarih'])} · kalan {TL(oi.loc[i, 'kalan'])} TL")
                toplam = int(onlar[onlar["id"].isin(sec)]["kalan"].sum())
                c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.5, 1.3])
                with c1:
                    tutar = kys.tutar_gir("Tutar (TL)", f"us_od_tutar|{cid}|{toplam}", toplam)
                arac = c2.selectbox("Ödeme aracı", list(sk.TAHSIL_ARACLARI), format_func=kv.ARACLAR.get, key="us_od_arac" + kys.G())
                with c3:
                    hesap = kys.hesap_sec(con, sirket, "Paranın girdiği hesap", "us_od_hesap" + kys.G(),
                                          turler=("kasa",) if arac == "nakit" else ("banka",) if arac == "havale" else ("pos", "banka"))
                gun = c4.date_input("Tarih", date.today(), min_value=kys.alt_sinir(con, sirket), format="DD.MM.YYYY", key="us_od_gun" + kys.G())
                nakit_ok = kys.nakit_siniri_uygun(con, arac, tutar, f"us_od_nakit|{cid}|{tutar}" + kys.G())
                if st.button("Tahsil et ve kapat", type="primary", disabled=not sec or not tutar or not hesap or not nakit_ok, key="us_od_kaydet" + kys.G()):
                    tamam, sonuc = kys.dene(sk.satis_tahsil, con, kys.K(), [int(x) for x in sec], gun, arac, hesap, tutar)
                    if tamam:
                        st.session_state["kayit_ileti"] = kys.gunlu(f"Tahsil edildi: makbuz {sonuc[1]} · {TL(tutar)} TL.", gun)
                        kys.yenile()
                velili = cariler.loc[cid, "ogrenci"]
                if velili and _izin("on_muhasebe_gor"):
                    st.caption(f"Bu velinin toplam cari bakiyesi (eğitim taksitleri dahil): {TL(km.cari_bakiyesi(con, int(cid)))} TL.")
    ib = sk.iade_bekleyenler(con, sirket, kisit)
    if not ib.empty:
        st.divider()
        st.markdown("**İade sonrası geri ödenecekler**")
        st.dataframe(pd.DataFrame({"Satış no": ib["no"], "Öğrenci": ib["ogrenci"].fillna("öğrenci dışı"), "Alıcı": ib["alici"], "Geri ödenecek": -ib["kalan"] / 100}),
                     hide_index=True, column_config={"Geri ödenecek": kys.para()})
        if _izin("onay"):
            ii = ib.set_index("id")
            c1, c2, c3 = st.columns([2, 1.5, 1])
            sid = kys.bos_secim("Satış", list(ib["id"]), lambda i: f"{ii.loc[i, 'no']} · {TL(-ii.loc[i, 'kalan'])} TL", "us_pi_sec" + kys.G(), kutu=c1)
            with c2:
                hesap = kys.hesap_sec(con, sirket, "Paranın çıkacağı hesap", "us_pi_hesap" + kys.G(), turler=("kasa", "banka"))
            c3.write("")
            if c3.button("Geri öde", key="us_pi_kaydet" + kys.G(), disabled=not hesap or sid is None):
                if kys.dene(sk.para_iade, con, kys.K(), int(sid), date.today(), hesap, basari="İade tutarı ödendi.", kayit_gunu=date.today())[0]:
                    kys.yenile()


def ana_sayfa_ikazi(con):
    if not kv.duzey_acik(kv.MODUL_IZINLERI["satis_teslim"]) or not (_izin("tahsilat_yaz") or _izin("stok_gor")):
        return
    adet, tutar = 0, 0
    kisit = kys.SUBELER(con)
    for s in con.execute("SELECT id FROM sirketler WHERE aktif = 1").fetchall():
        g = sk.gecikenler(con, s["id"], kisit)
        adet, tutar = adet + len(g), tutar + int(g["kalan"].sum() if len(g) else 0)
    if adet:
        st.warning(f"🛍️ **{adet} ürün teslimi {sk.ikaz_gunu(con)} günden uzun süredir ödenmedi**" + (f" ({TL(tutar)} TL)" if _izin("tutar_gor") else "")
                   + ". Ürün satışı › Ödeme bekleyenler.")
        if kys.gidilebilir("urunsatis") and st.button("Ödeme bekleyen teslimleri aç", key="oz_urun_ikaz"):
            kys.git("urunsatis", "Ödeme bekleyenler")


def sayfa_stok(ana, surum, durum, f):
    st.title("Stok")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "stk_sirket")
        if not sirket:
            return
        if not _izin("stok_yaz"):
            st.caption("Stoku yalnız görüntüleyebilirsiniz; ürün kartı, giriş ve sayım Muhasebe ya da Yönetici içindir.")
        adlar = ["Stok durumu", "Faturadan giriş", "Ürün kartları", "Sayım ve açılış", "Raporlar", "Kesilecek faturalar"] + (["Ayarlar"] if _izin("yonetim") else [])
        t = kys.sekmeler(adlar, "sk_stok")
        with t[0]:
            _durum(con, sirket)
        with t[1]:
            _fatura(con, ana, sirket)
        with t[2]:
            _kartlar(con, sirket)
        with t[3]:
            _sayim(con, sirket)
        with t[4]:
            _raporlar(con, sirket)
        with t[5]:
            _kesilecek(con, sirket)
        if len(t) > 6:
            with t[6]:
                kys.modul_ayar_baglantilari("stok")
                _ayarlar(con)
    finally:
        con.close()


def _durum(con, sirket):
    oz = sk.urun_ozeti(con, sirket)
    if oz.empty:
        kys.bos_durum("Henüz ürün yok.", "➕ Ürün kartı ekle", "stok", "Ürün kartları", izin="stok_yaz", anahtar="bos_stk_durum",
                      yoksa="Henüz ürün yok. Ürün kartlarını Muhasebe ya da Yönetici ekler.")
        return
    az = oz[oz["durum"] != ""]
    kys.ozet([("Ürün çeşidi", len(oz)), ("Toplam adet", int(oz["stok"].sum())), ("Stok değeri (KDV hariç)", TL(oz["stok_deger"].sum()) + " TL"),
              ("Azalan / tükenen", len(az)), ("Maliyet yöntemi", sk.YONTEMLER[sk.yontem(con)])])
    if len(az):
        st.warning("Azalan / tükenen ürünler: " + ", ".join(f"{e} ({int(s)})" for e, s in zip(az["etiket"], az["stok"])))
    sorun = sk.tutarlilik(con, sirket)
    if sorun:
        st.error("Stok kartı ile hareketler uyuşmuyor – yöneticinize bildirin: " + "; ".join(sorun[:3]))
    tablo = pd.DataFrame({"Kategori": oz["kategori"], "Ürün": oz["ad"], "Beden": oz["beden"], "Eldeki": oz["stok"], "En az": oz["en_az"],
                          "Ortalama maliyet": oz["ort_maliyet"] / 100, "Stok değeri": oz["stok_deger"] / 100, "Satış fiyatı (KDV dahil)": oz["fiyat"] / 100,
                          "KDV %": oz["kdv_oran"], "Marj %": oz["marj"].round(1), "Durum": oz["durum"]})
    st.dataframe(tablo, hide_index=True, width="stretch",
                 column_config={x: kys.para() for x in ("Ortalama maliyet", "Stok değeri", "Satış fiyatı (KDV dahil)")})
    st.download_button("⬇️ Excel olarak indir", kys.ka.xlsx_gec({"Stok durumu": tablo}), file_name="stok_durumu.xlsx", mime=kys.XLSX, key="stk_excel")
    zarar = oz[(oz["marj"].notna()) & (oz["marj"] < 0)]
    if len(zarar):
        st.error("Maliyetinin altında satılan ürünler: " + ", ".join(zarar["etiket"]) + ". Satış fiyatını gözden geçirin.")
    oi = oz.set_index("id")
    uid = st.selectbox("Hareketleri gösterilecek ürün", [None] + list(oz["id"]), format_func=lambda i: "–" if i is None else oi.loc[i, "etiket"], key="stk_har")
    if uid:
        h = sk.stok_hareketleri(con, int(uid))
        st.dataframe(pd.DataFrame({"Tarih": h["tarih"].map(TR), "İşlem": h["tur"], "Adet": h["miktar"], "Maliyet": h["maliyet"] / 100, "Kalan adet": h["bakiye"],
                                   "Kalan değer": h["deger"] / 100, "Açıklama": h["aciklama"].fillna(""), "Giren": h["kullanici"]}), hide_index=True, width="stretch",
                     column_config={"Maliyet": kys.para(), "Kalan değer": kys.para()})


def _fatura(con, ana, sirket):
    st.caption("Yüklenen alış faturalarının satırları burada ürünle eşleştirilir ve stoğa alınır.",
               help="Program eşleşmeyi hatırlar: aynı satıcının aynı adlı satırı sonraki faturada kendiliğinden önerilir. Faturanın 320 / 191 kaydı kendi "
                    "fişindedir; stoğa alınan satır Fiş dökümünde 153'e yazılır.")
    ur = sk.urunler(con, sirket)
    if ur.empty:
        kys.bos_durum("Önce ürün kartlarını ekleyin.", "➕ Ürün kartı ekle", "stok", "Ürün kartları", izin="stok_yaz", anahtar="bos_stk_fatura")
        return
    if not sk.sirket_birimleri(con, sirket):
        st.caption(":orange[Bu şirketin şubeleri bir bütçe birimine bağlı değil; bütün kurumların faturaları listelenir.]")
    yazar = _izin("stok_yaz")
    oto = sk.bekleyen_otomatik(con, ana, sirket)
    etiket = ur.set_index("id")["etiket"]
    if len(oto):
        with st.container(border=True):
            st.markdown(f"**Eşleşmesi bilinen {len(oto)} satır stoğa alınmayı bekliyor**")
            st.dataframe(pd.DataFrame({"Tarih": oto["tarih"].map(TR), "Fatura": oto["fatura_no"], "Firma": oto["firma"], "Satır": oto["mal_adi"],
                                       "Adet": [float(m) * int(c) for m, c in zip(oto["miktar"], oto["carpan"])],
                                       "Tutar (KDV hariç)": oto["tutar"], "Ürün": oto["urun_id"].map(lambda i: etiket.get(int(i), "?"))}), hide_index=True, width="stretch",
                         column_config={"Tutar (KDV hariç)": kys.para()})
            if yazar and st.button("Hepsini stoğa al", type="primary", key="stk_ft_oto"):
                tamam, s = kys.dene(sk.faturadan_al, con, kys.K(), ana, sirket, [(r.uuid, int(r.sira), int(r.urun_id)) for r in oto.itertuples()])
                if tamam:
                    st.session_state["kayit_ileti"] = f"{s[0]} satır stoğa alındı."
                    kys.yenile()
    if yazar:
        _giris_geri_al(con, sirket)
    bek = sk.fatura_satirlari(con, ana, sirket)
    if bek.empty:
        st.success("Stoğa alınmayı bekleyen fatura satırı yok.")
        return
    firmalar = bek.drop_duplicates("vkn").set_index("vkn")["firma"]
    eslesenler = {r[0] for r in con.execute("SELECT DISTINCT satici_vkn FROM st_esleme WHERE sirket_id = ?", [sirket])}
    sirali = sorted(firmalar.index, key=lambda v: (v not in eslesenler, str(firmalar[v])))
    vkn = st.selectbox("Satıcı (daha önce ürün alınanlar üstte)", sirali, format_func=lambda v: ("★ " if v in eslesenler else "") + str(firmalar[v]), key="stk_ft_vkn")
    fl = bek[bek["vkn"] == vkn]
    faturalar = fl.drop_duplicates("uuid").set_index("uuid")
    uuid = st.selectbox("Fatura", list(faturalar.index), format_func=lambda u: f"{TR(faturalar.loc[u, 'tarih'])} · {faturalar.loc[u, 'fatura_no']}", key=f"stk_ft_uuid|{vkn}")
    sat = fl[fl["uuid"] == uuid].reset_index(drop=True)
    STOK_DEGIL, SONRA = "— stok değil (bir daha sorma) —", "— şimdilik bekle —"
    secenek = [SONRA, STOK_DEGIL] + list(ur["etiket"])
    tablo = pd.DataFrame({"Satır": sat["mal_adi"], "Miktar": sat["miktar"], "Birim": sat["birim_adi"], "1 birimde adet": sat["carpan"],
                          "Tutar (KDV hariç)": sat["tutar"],
                          "Birim fiyat": [t / m if m else 0 for t, m in zip(sat["tutar"], sat["miktar"])],
                          "Ürün": [etiket.get(int(u), SONRA) if pd.notna(u) else SONRA for u in sat["urun_id"]]})
    dz, adet_hata = arayuz.miktar_duzenle(tablo, ["1 birimde adet"], hide_index=True, width="stretch", disabled=["Satır", "Miktar", "Birim", "Tutar (KDV hariç)", "Birim fiyat"] if yazar else True,
                        key=f"stk_ft_tablo|{uuid}" + kys.G(),
                        column_config={"Ürün": st.column_config.SelectboxColumn(options=secenek, required=True),
                                       "1 birimde adet": st.column_config.TextColumn(
                                                                                       help="Faturada koli, paket ya da kutu yazıyorsa içindeki adet. "
                                                                                            "Stoğa miktar × bu sayı girer; yazdığınız sayı hatırlanır. Nokta binliktir: 1.200."),
                                       "Tutar (KDV hariç)": arayuz.para_sutunu(), "Birim fiyat": arayuz.para_sutunu()})
    islenmis = st.checkbox("Deftere işlenmiş (kaydedildi işaretli) faturayı da stoğa al", key="stk_ft_islenmis",
                           help="Fatura muhasebe programına gider olarak işlendiyse, stoğa alınca orada gider → 153 Ticari Mallar düzeltme fişi gerekir.") if yazar else False
    if yazar and st.button("Seçilenleri işle", type="primary", key="stk_ft_kaydet" + kys.G(), disabled=bool(adet_hata)):
        ters = {e: int(i) for i, e in etiket.items()}
        secim = [(uuid, int(s), None if u == STOK_DEGIL else ters[u], None if pd.isna(c) else int(c))
                 for s, u, c in zip(sat["sira"], dz["Ürün"], dz["1 birimde adet"]) if u != SONRA]
        kesirli = [c for c in dz["1 birimde adet"] if not pd.isna(c) and (c != int(c) or not 1 <= c <= 10000)]
        if kesirli:
            st.error("“1 birimde adet” 1 ile 10.000 arasında tam sayı olmalı.")
        elif not secim:
            st.warning("Her satır için bir ürün ya da “stok değil” seçin.")
        else:
            tamam, s = kys.dene(sk.faturadan_al, con, kys.K(), ana, sirket, secim, islenmis)
            if tamam:
                st.session_state["kayit_ileti"] = f"{s[0]} satır stoğa alındı" + (f", {s[1]} satır stok dışı işaretlendi." if s[1] else ".")
                kys.yenile()


def _giris_geri_al(con, sirket):
    alinan = sk.stoga_alinan_faturalar(con, sirket)
    if not alinan:
        return
    with st.expander("Stok girişini geri al (fatura reddedildi / iptal edildiyse)"):
        st.caption("Satırları stoğa alınmış fatura, stok girişi geri alınmadan “reddedildi / iptal” diye işaretlenemez.",
                   help="Geri alınca faturayla giren adet stoktan faturadaki maliyetiyle çıkar. Ürün satılmışsa önce teslimin iade alınması gerekir.")
        yer = {r["uuid"]: r for r in alinan}
        uuid = st.selectbox("Fatura", list(yer), key="stk_ga_uuid" + kys.G(),
                            format_func=lambda u: f"{TR(yer[u]['tarih'])} · {yer[u]['aciklama'] or 'Fatura'} · {yer[u]['satir']} satır")
        onay = st.checkbox("Bu faturanın stok girişini geri almak istiyorum", key="stk_ga_onay" + kys.G())
        if st.button("Stok girişini geri al", key="stk_ga_dugme" + kys.G(), disabled=not onay):
            tamam, n = kys.dene(sk.fatura_girisini_geri_al, con, kys.K(), sirket, uuid)
            if tamam:
                st.session_state["kayit_ileti"] = f"{n} satırın stok girişi geri alındı. Fatura artık reddedildi / iptal diye işaretlenebilir."
                kys.yenile()


def _kartlar(con, sirket):
    ur = sk.urunler(con, sirket)
    tablo = pd.DataFrame({"id": ur["id"], "Ürün": ur["ad"], "Kategori": ur["kategori"], "Beden": ur["beden"],
                          "Satış fiyatı (TL, KDV dahil)": ur["fiyat"] / 100, "KDV %": ur["kdv_oran"], "En az stok": ur["en_az"]})
    if not _izin("stok_yaz"):
        st.dataframe(tablo.drop(columns=["id"]), hide_index=True, width="stretch", column_config={"Satış fiyatı (TL, KDV dahil)": kys.para()})
        return
    st.caption(f"Her beden ayrı satırdır. KDV boş bırakılırsa varsayılan %{sk.varsayilan_kdv(con):g} uygulanır.",
               help="“En az stok” altına düşen ürün için uyarı çıkar. Stokta duran ürün kaldırılamaz. Ürün adı boş bırakılan satır kaydedilmez.")
    import dosya_aktar as da
    import dosya_aktar_ekran as dae
    dae.bolum("urun_kartlari", sk.URUN_SUTUNLARI, ["Ürün"], sk.URUN_ORNEKLERI, lambda df: sk.urun_ice_aktar(con, kys.K(), sirket, df),
             baslik="Ürünleri ve fiyatları Excel / CSV dosyasından içe aktar", con=con)
    tablo[["Ürün", "Kategori", "Beden"]] = tablo[["Ürün", "Kategori", "Beden"]].fillna("")
    tablo["En az stok"] = [arayuz.miktar_metni(v) for v in tablo["En az stok"]]
    dz, fiyat_hata = arayuz.tutar_duzenle(tablo, ["Satış fiyatı (TL, KDV dahil)"], num_rows="dynamic", hide_index=True, width="stretch",
                                          key=f"stk_kart|{sirket}" + kys.G(),
                        column_config={"id": None, "Ürün": st.column_config.TextColumn(max_chars=80, default=""),
                                       "Kategori": st.column_config.SelectboxColumn(options=sorted(set(sk.KATEGORILER) | set(ur["kategori"].dropna())), default="Kıyafet"),
                                       "Beden": st.column_config.TextColumn(max_chars=20, default="", help="Örn. 8 yaş, S, 36. Bedeni olmayan üründe boş."),
                                       "Satış fiyatı (TL, KDV dahil)": {"label": "Satış fiyatı (TL, KDV dahil)"},
                                       "KDV %": st.column_config.SelectboxColumn(options=[0, 1, 10, 20], default=sk.varsayilan_kdv(con)),
                                       "En az stok": st.column_config.TextColumn(default="", alignment="right", help="Tam sayı; nokta binlik (1.200).")})
    dz, en_az_hata = arayuz.miktar_tablosu_oku(dz, ["En az stok"])
    if st.button("Ürün kartlarını kaydet", type="primary", key="stk_kart_kaydet", disabled=bool(fiyat_hata or en_az_hata)):
        bos = lambda v: None if v is None or (not isinstance(v, str) and pd.isna(v)) else v
        satirlar = [{"id": bos(r.get("id")), "ad": bos(r.get("Ürün")), "kategori": bos(r.get("Kategori")), "beden": bos(r.get("Beden")) or "",
                     "fiyat": bos(r.get("Satış fiyatı (TL, KDV dahil)")), "kdv_oran": bos(r.get("KDV %")), "en_az": bos(r.get("En az stok"))}
                    for r in dz.to_dict("records")]
        tamam, s = kys.dene(sk.urun_kaydet, con, kys.K(), sirket, satirlar)
        if tamam:
            st.session_state["kayit_ileti"] = f"Kaydedildi: {s[0]} eklendi, {s[1]} değişti, {s[2]} kaldırıldı."
            kys.yenile()
    gecmis = pd.read_sql_query("SELECT f.zaman, u.ad, u.beden, f.eski, f.yeni, f.kullanici FROM st_fiyat_gecmisi f JOIN st_urunler u ON u.id = f.urun_id "
                               "WHERE u.sirket_id = ? ORDER BY f.zaman DESC LIMIT 100", con, params=[sirket])
    if not gecmis.empty:
        with st.expander("Fiyat değişikliği geçmişi"):
            st.dataframe(pd.DataFrame({"Zaman": gecmis["zaman"].str.replace("T", " "), "Ürün": gecmis["ad"] + " " + gecmis["beden"], "Eski": gecmis["eski"] / 100,
                                       "Yeni": gecmis["yeni"] / 100, "Değiştiren": gecmis["kullanici"]}), hide_index=True,
                         column_config={"Eski": kys.para(), "Yeni": kys.para()})


def _sayim(con, sirket):
    ur = sk.urun_ozeti(con, sirket)
    if ur.empty:
        kys.bos_durum("Önce ürün kartlarını ekleyin.", "➕ Ürün kartı ekle", "stok", "Ürün kartları", izin="stok_yaz", anahtar="bos_stk_sayim")
        return
    st.caption("Raftaki gerçek adedi yazın. Ürünün **ilk** kaydı açılış stoğudur (fiş üretmez).",
               help="Sonraki sayımlarda fark için muhasebe fişi oluşur: fazla 153 / 397, noksan 197 / 153. Geçmiş tarihli sayım, o günün sonundaki kayıtlı "
                    "adetle karşılaştırılır (sonraki teslimler fark sayılmaz).")
    if not _izin("stok_yaz"):
        return
    ui = ur.set_index("id")
    c = st.columns([2.2, 1, 1.2, 1.2, 1])
    uid = c[0].selectbox("Ürün", list(ur["id"]), format_func=lambda i: f"{ui.loc[i, 'etiket']} (kartta {int(ui.loc[i, 'stok'])})", key="stk_sy_urun" + kys.G())
    sayilan, adet_hata = arayuz.miktar_kutusu(c[1], "Sayılan adet", int(ui.loc[uid, "stok"]), tam=True, key=f"stk_sy_adet|{uid}" + kys.G())
    with c[2]:
        maliyet = kys.tutar_gir("Birim maliyet (KDV hariç)", f"stk_sy_mal|{uid}", int(round(ui.loc[uid, "ort_maliyet"])) or None,
                                help="Açılışta ve sayım fazlasında kullanılır. Boşsa ürünün ortalama / son maliyeti alınır. Bedelsiz gelen ürün için 0 yazın.")
    sifir_yazildi = str(st.session_state.get(f"stk_sy_mal|{uid}" + kys.G()) or "").strip() != "" and maliyet == 0
    gun = c[3].date_input("Tarih", date.today(), format="DD.MM.YYYY", key="stk_sy_gun" + kys.G())
    c[4].write("")
    if c[4].button("Kaydet", type="primary", key="stk_sy_kaydet", disabled=bool(adet_hata) or sayilan is None or sayilan > 10 ** 6):
        tamam, fark = kys.dene(sk.sayim, con, kys.K(), sirket, int(uid), gun, int(sayilan), (maliyet / 100) if maliyet else (0 if sifir_yazildi else None))
        if tamam:
            st.session_state["kayit_ileti"] = "Fark yok; kayıt yapılmadı." if not fark else kys.gunlu(f"Sayım işlendi: {ui.loc[uid, 'etiket']} {arayuz.miktar_metni(int(sayilan))} adet (fark {arayuz.miktar_metni(fark) if fark < 0 else '+' + arayuz.miktar_metni(fark)}).", gun)
            kys.yenile()


def _raporlar(con, sirket):
    bugun = date.today()
    donem_basi = date(bugun.year if bugun.month >= 9 else bugun.year - 1, 9, 1)
    c1, c2 = st.columns(2)
    b1 = c1.date_input("Başlangıç", donem_basi, format="DD.MM.YYYY", key="stk_rp_b1")
    b2 = c2.date_input("Bitiş", bugun, format="DD.MM.YYYY", key="stk_rp_b2")
    r = sk.satis_raporu(con, sirket, b1, b2)
    if r.empty:
        st.caption("Bu aralıkta satış yok.")
        return
    kys.ozet([("Satılan adet", int(r["adet"].sum())), ("Net satış (KDV hariç)", TL(r["net"].sum())), ("Satılan malın maliyeti", TL(r["maliyet"].sum())),
              ("Brüt kâr", TL(r["kar"].sum()) + " TL" + (f" (%{r['kar'].sum() / r['net'].sum() * 100:.1f} marj)" if r["net"].sum() else ""))])
    tablo = pd.DataFrame({"Kategori": r["kategori"], "Ürün": r["ad"], "Beden": r["beden"], "Adet": r["adet"].astype(int), "Net satış": r["net"] / 100,
                          "Maliyet": r["maliyet"] / 100, "Brüt kâr": r["kar"] / 100, "Marj %": r["marj"].round(1)})
    st.dataframe(tablo, hide_index=True, width="stretch", column_config={x: kys.para() for x in ("Net satış", "Maliyet", "Brüt kâr")})
    ay = sk.aylik_ozet(con, sirket, b1, b2)
    st.markdown("**Aylık ürün geliri ve brüt kâr** (teslim tarihine göre; bütçe karşılaştırması için)")
    aylik = pd.DataFrame({"Ay": ay["ay"].map(lambda a: f"{a[5:7]}/{a[:4]}"), "Adet": ay["adet"].astype(int), "Net satış": ay["net"] / 100, "Maliyet": ay["maliyet"] / 100,
                          "Brüt kâr": ay["kar"] / 100})
    st.dataframe(aylik, hide_index=True, column_config={x: kys.para() for x in ("Net satış", "Maliyet", "Brüt kâr")})
    st.caption("Buradaki tablo, satılan malın maliyetine göre gerçek kârı gösterir.",
               help="Bütçe – Gerçekleşen sayfasında ürün ALIŞI fatura tarihinde gider olarak, ürün SATIŞI kesilen satış faturasıyla gelir olarak görünür. "
                    "İkisi arasındaki fark eldeki stoktur.")
    st.download_button("⬇️ Excel olarak indir", kys.ka.xlsx_gec({"Ürün bazında": tablo, "Aylık": aylik}), file_name="urun_satis_raporu.xlsx", mime=kys.XLSX, key="stk_rp_excel")


def _kesilecek(con, sirket):
    st.caption("Teslim edilen ürünler için kesilecek faturalar (teslim tarihiyle). Program fatura kesmez.",
               help="Listeyi e-Arşiv / e-fatura sisteminize girersiniz. Fatura numarasını işlediğiniz satış listeden düşer.")
    if not _izin("on_muhasebe_gor"):
        st.info("Bu liste Muhasebe, Yönetici ve İzleyici içindir.")
        return
    kf = sk.kesilecek_faturalar(con, sirket)
    if kf.empty:
        st.success("Fatura bekleyen teslim yok.")
        return
    gun_ = (pd.Timestamp(date.today()) - pd.to_datetime(kf["tarih"])).dt.days
    gec = kf.loc[gun_ > 7, "no"].nunique(); yakin = kf.loc[(gun_ >= 5) & (gun_ <= 7), "no"].nunique()
    if gec:
        st.error(f"{gec} teslimin faturası 7 günlük süre geçtiği hâlde kesilmedi (VUK md. 231/5: süresinde düzenlenmeyen fatura hiç "
                 "düzenlenmemiş sayılır, özel usulsüzlük cezası doğar). Hemen kesin.")
    elif yakin:
        st.warning(f"{yakin} teslimin faturasının kesilmesi için 7 günlük sürenin dolmasına 2 günden az kaldı.")
    tablo = pd.DataFrame({"Teslim tarihi": kf["tarih"].map(TR), "Bekleyen gün": gun_, "Satış no": kf["no"], "Alıcı": kf["alici"], "Kimlik no": kf["kimlik_no"], "Adres": kf["adres"].fillna(""),
                          "Öğrenci": kf["ogrenci"].fillna(""), "Ürün": kf["urun"], "Adet": kf["adet"], "Birim fiyat (KDV dahil)": kf["fiyat"] / 100, "KDV %": kf["kdv_oran"],
                          "Tutar (KDV dahil)": kf["tutar"] / 100})
    st.dataframe(tablo.drop(columns=["Kimlik no", "Adres"]), hide_index=True, width="stretch",
                 column_config={x: kys.para() for x in ("Birim fiyat (KDV dahil)", "Tutar (KDV dahil)")})
    if _izin("muhasebe_yaz"):
        st.download_button("⬇️ Excel olarak indir (kimlik no ve adres dahil)", kys.ka.xlsx_gec({"Kesilecek faturalar": tablo}), file_name="urun_kesilecek_faturalar.xlsx",
                           mime=kys.XLSX, key="stk_kf_excel", on_click=kys._indirildi, args=("ürün satışı kesilecek faturalar",))
    if _izin("muhasebe_yaz"):
        tek = kf.drop_duplicates("id").set_index("id")
        c1, c2, c3 = st.columns([2, 2, 1])
        sid = c1.selectbox("Faturası kesilen satış", list(tek.index), format_func=lambda i: f"{tek.loc[i, 'no']} · {tek.loc[i, 'alici']}", key="stk_kf_sec" + kys.G())
        no = c2.text_input("Fatura numarası", key="stk_kf_no" + kys.G())
        c3.write("")
        if c3.button("İşle", key="stk_kf_kaydet", disabled=not no.strip()):
            if kys.dene(sk.fatura_no_yaz, con, kys.K(), int(sid), no, basari="Fatura numarası işlendi.")[0]:
                kys.yenile()


def _ayarlar(con):
    st.caption("Bu ayarlar yeni işlemlere uygulanır; geçmiş kayıtlar değişmez.")
    mevcut = sk.yontem(con)
    y = st.radio("Maliyet yöntemi", list(sk.YONTEMLER), index=list(sk.YONTEMLER).index(mevcut), format_func=sk.YONTEMLER.get, key="stk_ay_yontem",
                 help="Ağırlıklı ortalama: her çıkış, eldeki stokun ortalama maliyetiyle. FIFO: en eski alışın maliyetiyle.")
    if y != mevcut:
        st.warning("Yöntem değişince stok değeri aynı kalır; yeni yöntem bundan sonraki satışlara uygulanır. Dönem ortasında değiştirmek kâr "
                   "karşılaştırmasını bozar: dönem başında değiştirin ve mali müşavirinize danışın.")
        if st.button("Maliyet yöntemini değiştir", key="stk_ay_yontem_kaydet"):
            if kys.dene(sk.yontem_degistir, con, kys.K(), y, basari="Maliyet yöntemi değişti.")[0]:
                kys.yenile()
    c1, c2 = st.columns(2)
    kdv = c1.selectbox("Yeni ürünün varsayılan KDV oranı (%)", [0, 1, 10, 20], index=[0, 1, 10, 20].index(int(sk.varsayilan_kdv(con))) if int(sk.varsayilan_kdv(con)) in (0, 1, 10, 20) else 2,
                       key="stk_ay_kdv")
    gun = c2.number_input("Ödenmeyen teslim için ikaz (gün)", 0, 60, sk.ikaz_gunu(con), key="stk_ay_gun", help="Teslimden bu kadar gün sonra ödenmemiş satış uyarı olarak görünür.")
    iade_k = st.text_input("Teslim fişine yazılacak iade ve değişim koşulu (boşsa yazılmaz)", kv.ayar(con, "stok_iade_kosulu") or "", max_chars=200, key="stk_ay_iade",
                           placeholder="Örn. Kullanılmamış ve etiketi üzerinde ürünler 14 gün içinde değiştirilir.")
    kodlar = {"luca_urun_gelir": ("Ürün satış geliri", "600"), "luca_smm": ("Satılan ticari mallar maliyeti", "621"), "luca_stok": ("Ticari mallar", "153"),
              "luca_sayim_fazla": ("Sayım fazlası", "397"), "luca_sayim_noksan": ("Sayım noksanı", "197")} if kv.duzey_acik(3) else {}
    girilen = {}
    if kodlar:
        st.markdown("**Luca hesap kodları**")
    for kolon, (anahtar, (ad, vars_)) in zip(st.columns(len(kodlar) or 1), kodlar.items()):
        girilen[anahtar] = kolon.text_input(ad, kv.ayar(con, anahtar) or vars_, key=f"stk_ay|{anahtar}")
    if st.button("Ayarları kaydet", type="primary", key="stk_ay_kaydet"):
        def yaz():
            kv.izin_iste(kys.K(), "yonetim_yaz")
            kv.ayar_yaz(con, "stok_kdv", str(kdv), kys.K()["ad"])
            kv.ayar_yaz(con, "stok_ikaz_gun", str(int(gun)), kys.K()["ad"])
            kv.ayar_yaz(con, "stok_iade_kosulu", " ".join(iade_k.split())[:200], kys.K()["ad"])
            for a, v in girilen.items():
                if not v.strip().replace(".", "").isdigit():
                    raise sk.Hata("Hesap kodu yalnız rakam ve nokta içerir.")
                kv.ayar_yaz(con, a, v.strip(), kys.K()["ad"])
        if kys.dene(yaz, basari="Ayarlar kaydedildi.", baglanti=con)[0]:
            kys.yenile()
