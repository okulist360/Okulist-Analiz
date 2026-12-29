# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import pandas as pd
import streamlit as st

import arayuz
import irsaliye_parser as ip
import kayit_sayfalar as kys
import kayit_vt as kv
import veritabani as vt
import yemekhane as ym

TR = lambda t: f"{str(t)[8:10]}.{str(t)[5:7]}.{str(t)[:4]}" if t else "–"
TL = lambda k: kv.tl(int(k or 0))
SAYI = lambda v: f"{float(v):.3f}".replace(".", ",")
FIYAT_METNI = lambda v: f"{float(v):.5f}".replace(".", ",")


def _izin(ad):
    return kv.izin(kys.K(), ad)


def _depo_sec(con, sirket, anahtar, hepsi=False, kip="stok"):
    d = ym.depolar(con, sirket, kys.K(), kip=kip)
    if not d and kip and ym.depolar(con, sirket, kys.K()):
        st.info("Bu kurumun mutfakları hazır yemek alıyor; depo tutulmuyor. Günlük irsaliye ve fatura karşılaştırması “Hazır yemek” sayfasındadır." if kip == "stok"
                else "Hazır yemek alan mutfak tanımlı değil. Yemek dışarıdan alınıyorsa “Malzeme ve ayarlar › Depolar”da mutfağı “Hazır yemek alınıyor” diye işaretleyin.")
        return False
    if not d:
        kys.bos_durum("Henüz yemekhane deposu yok.", "➕ Depo aç", "ymayar", "Depolar", izin="yemekhane_muhasebe", anahtar=f"bos_depo|{anahtar}",
                      yoksa="Henüz yemekhane deposu tanımlanmadı. Muhasebeden ya da yöneticinizden depoyu açmasını isteyin.")
        return False
    if len(d) == 1:
        return d[0]["id"]
    ad = {x["id"]: x["ad"] for x in d}
    sec = st.selectbox("Depo", [None] + list(ad), format_func=lambda i: ("Bütün depolar" if hepsi else "– depo seçin –") if i is None else ad[i], key=anahtar)
    if sec is None and not hepsi:
        st.info("Önce depoyu (mutfağı) seçin.")
        return False
    return sec


def _depo_adi(con, depo):
    r = con.execute("SELECT ad FROM ym_depolar WHERE id = ?", [depo]).fetchone()
    return r[0] if r else ""


def _miktar(kap, etiket, deger, durum, ad="", birim=None, **k):
    v, hata = arayuz.miktar_kutusu(kap, etiket, deger, **k)
    durum["hata"] = durum.get("hata") or bool(hata)
    if v and birim == "adet" and v != int(v):
        durum.setdefault("kesir", []).append(f"{ad or etiket}: {arayuz.miktar_metni(v)} adet")
    return None if v is None else float(v)


def _tablo_miktar(sutun, adlar, birimler, durum, hatalar):
    durum["hata"] = durum.get("hata") or bool(hatalar)
    for v, ad, b in zip(sutun, adlar, birimler):
        if v is not None and not pd.isna(v) and b in ("adet", ym.BIRIMLER["adet"]) and float(v) != int(v):
            durum.setdefault("kesir", []).append(f"{ad}: {arayuz.miktar_metni(v)} adet")


def _miktar_tamam(durum, anahtar):
    if durum.get("hata"):
        return False
    if durum.get("kesir"):
        st.warning("Adetle izlenen malda kesirli miktar: " + "; ".join(durum["kesir"]) + ".")
        return st.checkbox("Miktar doğru, böyle kaydet", key=f"{anahtar}_kesir" + kys.G())
    return True


def _miktar_dokumu(con, sirket, satirlar, alan="miktar", en_cok=6):
    m = {int(r.id): (r.ad, r.birim) for r in ym.malzemeler(con, sirket, k=kys.K()).itertuples()}
    p = [f"{ym.miktar_yaz(ym.miktar_oku(s[alan], sifir=True), m[int(s['malzeme_id'])][1])} {m[int(s['malzeme_id'])][0]}" for s in satirlar if int(s["malzeme_id"]) in m]
    return ", ".join(p[:en_cok]) + (f" ve {len(p) - en_cok} kalem daha" if len(p) > en_cok else "")


def _malzeme_secenekleri(con, sirket):
    m = ym.malzemeler(con, sirket, k=kys.K())
    etiket = {int(r.id): f"{r.ad} ({ym.BIRIMLER[r.birim]})" for r in m.itertuples()}
    birim = {int(r.id): r.birim for r in m.itertuples()}
    return etiket, birim


def ana_sayfa_ikazi(con):
    if not _izin("yemekhane_gor"):
        return
    s = ym.ana_sayfa_isleri(con, kys.K())
    if s["irsaliye"] and _izin("yemekhane_yaz"):
        st.info(f"🚚 **{s['irsaliye']} irsaliye mal kabul onayı bekliyor.** Yemekhane › Mal kabul.")
        if kys.gidilebilir("ymkabul") and st.button("Bekleyen irsaliyeleri aç", key="oz_ym_irs"):
            kys.git("ymkabul", "Bekleyen irsaliyeler")
    if s["acilis"] and _izin("yemekhane_muhasebe"):
        st.info(f"🥫 **{s['acilis']} deponun açılış sayımı fiyat onayı bekliyor.** Yemekhane › Depo › Açılış sayımı.")
        if kys.gidilebilir("ymdepo") and st.button("Açılış sayımını aç", key="oz_ym_acilis"):
            kys.git("ymdepo", "Açılış sayımı")
    if s["asgari"]:
        st.warning(f"🥫 **{s['asgari']} malzeme asgari stokun altında.** Yemekhane › Depo.")
    if s.get("sayim") and _izin("yemekhane_muhasebe"):
        st.info(f"🧮 **{s['sayim']} yemekhane sayımı fark onayı bekliyor.** Yemekhane › Depo › Sayım.")
        if kys.gidilebilir("ymdepo") and st.button("Sayımı aç", key="oz_ym_sayim"):
            kys.git("ymdepo", "Sayım")
    if s.get("fark") and _izin("yemekhane_muhasebe"):
        st.info(f"📑 **{s['fark']} yemekhane belge farkı inceleme bekliyor** (faturasız irsaliye, miktar / fiyat farkı). Yemekhane › Fatura karşılaştırma › Farklar.")
        if kys.gidilebilir("ymfatura") and st.button("Farkları aç", key="oz_ym_fark"):
            kys.git("ymfatura", "Farklar")
    if s.get("fiyat") and _izin("yemekhane_fiyat"):
        st.info(f"💹 **{s['fiyat']} yemekhane fiyat ikazı var** (fiyat artışı / pahalı tedarikçi). Yemekhane › Fiyatlar › İkazlar.")
        if kys.gidilebilir("ymfiyat") and st.button("Fiyat ikazlarını aç", key="oz_ym_fiyat"):
            kys.git("ymfiyat", "İkazlar")
    if s.get("tuketim"):
        st.info(f"⚖️ **{s['tuketim']} malzemede tüketim farkı var** (son 7 günde reçeteye göre beklenenle gerçek çıkış arasında). Yemekhane › Maliyet ve tüketim › Tüketim farkı.")
        if kys.gidilebilir("ymmaliyet") and st.button("Tüketim farkını aç", key="oz_ym_tuketim"):
            kys.git("ymmaliyet", "Tüketim farkı")


def sayfa_kabul(ana, surum, durum, f):
    st.title("Mal Kabul")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ym_sirket")
        if not sirket:
            return
        if not _izin("yemekhane_yaz"):
            st.caption("Mal kabulü yalnız görüntüleyebilirsiniz; giriş Aşçı, Muhasebe ya da Yönetici içindir.")
        t = kys.sekmeler(["Bekleyen irsaliyeler", "Elle giriş", "e-İrsaliye yükle", "Geçmiş"], "sk_ymkabul")
        with t[0]:
            _bekleyen(con, sirket)
        with t[1]:
            _elle(con, sirket)
        with t[2]:
            _yukle(con, sirket)
        with t[3]:
            _gecmis(con, sirket)
    finally:
        con.close()


def _yeni_kart(con, sirket, anahtar):
    with st.expander("➕ Listede olmayan malzeme için yeni kart aç"):
        c = st.columns([3, 2, 2])
        ad = c[0].text_input("Malzeme adı", key=f"{anahtar}_ad" + kys.G(), max_chars=80)
        kategori = c[1].selectbox("Kategori", list(ym.KATEGORILER), format_func=ym.KATEGORILER.get, key=f"{anahtar}_kat" + kys.G())
        birim = c[2].selectbox("Birim", list(ym.BIRIMLER), format_func=ym.BIRIMLER.get, key=f"{anahtar}_birim" + kys.G(),
                               help="Kartın birimi: depoda neyle sayıyorsanız o (kg, litre ya da adet). Koliyle gelen mal mal kabulde çarpanla çevrilir.")
        if st.button("Kartı aç", key=f"{anahtar}_ac" + kys.G(), disabled=not ad.strip()):
            tamam, _ = kys.dene(ym.malzeme_kaydet, con, kys.K(), sirket, [{"id": None, "ad": ad, "kategori": kategori, "birim": birim, "asgari": 0}])
            if tamam:
                st.session_state["kayit_ileti"] = f"“{ad.strip()}” kartı açıldı; satırda seçebilirsiniz."
                kys.yenile()


def _bekleyen(con, sirket):
    df = ym.irsaliyeler(con, sirket, kys.K(), durum="bekliyor")
    df = df[df["kaynak"] != "acilis"].reset_index(drop=True)
    if df.empty:
        kys.bos_durum("Onay bekleyen irsaliye yok. Kâğıt irsaliyeyle gelen mal “Elle giriş” sekmesinden girilir.", "e-İrsaliye yükle", "ymkabul",
                      "e-İrsaliye yükle", izin="yemekhane_yaz", anahtar="bos_ym_bekleyen",
                      yoksa="Onay bekleyen irsaliye yok.")
        return
    st.caption("**Mal gerçekten geldiyse** satırları malzemeyle eşleştirip teslim aldığınız miktarı onaylayın.",
               help="Yüklenen e-İrsaliyeler burada bekler. Onayla birlikte stok o an artar. Değer geçicidir; fatura gelince gerçek değerine düzelir.")
    etiket = {int(r.id): f"{TR(r.tarih)} · {r.satici_unvan or '–'} · {r.no or '–'} · {int(r.satir)} satır" for r in df.itertuples()}
    bid = st.selectbox("İrsaliye", list(etiket), index=None if st.session_state.get("ymk_onaylandi") else 0, placeholder="Sıradaki irsaliyeyi seçin",
                       format_func=etiket.get, key="ymk_belge")
    if not bid:
        return
    b = df[df["id"] == bid].iloc[0]
    yazar = _izin("yemekhane_yaz")
    _yerine_adayi(con, sirket, bid)
    satirlar = ym.irsaliye_satirlari(con, kys.K(), int(bid))
    secenek, kart_birimi = _malzeme_secenekleri(con, sirket)
    if yazar:
        _yeni_kart(con, sirket, "ymk_yeni")
    c = st.columns(2)
    with c[0]:
        depo = _depo_sec(con, sirket, f"ymk_depo|{bid}")
    if depo is False:
        return
    bugun = date.today()
    belge_gunu = date.fromisoformat(b["tarih"])
    en_eski = None if _izin("yemekhane_muhasebe") else min(belge_gunu, bugun)
    teslim_gunu = c[1].date_input("Teslim tarihi", value=min(max(belge_gunu, en_eski or belge_gunu), bugun), min_value=en_eski, max_value=bugun, format="DD.MM.YYYY",
                                  key=f"ymk_tarih|{bid}" + kys.G(), help="Malın depoya girdiği gün. Belge tarihi hazır gelir.")
    onay, eksik, md = [], [], {}
    for s in satirlar:
        with st.container(border=True):
            fiyat = f" · birim fiyat {kv.tl(round(s['fiyat'] / 1000))} TL" if s["fiyat"] and _izin("yemekhane_fiyat") else ""
            st.markdown(f"**{s['sira']}. {s['ad']}** — belgede {ym.miktar_yaz(s['miktar'])} {s['birim_adi']}{fiyat}")
            k1, k2, k3 = st.columns([3, 2, 2])
            idler = [None] + list(secenek)
            mid = k1.selectbox("Malzeme kartı", idler, index=idler.index(s["malzeme_id"]) if s["malzeme_id"] in secenek else 0,
                               format_func=lambda i: "— stok değil / gelmedi —" if i is None else secenek[i], key=f"ymk_m|{s['id']}" + kys.G(), disabled=not yazar)
            if mid is None:
                onay.append({"satir_id": s["id"], "malzeme_id": None})
                continue
            kb = kart_birimi[mid]
            _, belge_karti, dogrudan = ip.birim_bilgisi(s["birim_kodu"])
            oneri = s["carpan"] if s["malzeme_id"] == mid and s["carpan"] else ym.esleme_bul(con, sirket, b["satici_vkn"], s["ad"], s["birim_kodu"])[1] \
                or ym.carpan_onerisi(s["ad"], s["birim_kodu"], kb)
            if belge_karti == kb and dogrudan:
                carpan = float(dogrudan)
                k2.caption(f"Birim aynı ({ym.BIRIMLER[kb]}); çevirme gerekmez.")
            else:
                carpan = float(_miktar(k2, f"1 {s['birim_adi']} kaç {ym.BIRIMLER[kb]}?", (oneri or 0) / ym.BINDE or None, md,
                                         key=f"ymk_c|{s['id']}|{mid}" + kys.G(), disabled=not yazar,
                                         help="Bir kez yazılır; bu tedarikçinin bu ürünü aynı birimle geldiğinde program hatırlar.") or 0)
                if carpan <= 0:
                    eksik.append(s["sira"])
            belgedeki = round(s["miktar"] * carpan) / ym.BINDE
            teslim = _miktar(k3, f"Teslim alınan ({ym.BIRIMLER[kb]})", float(belgedeki), md, s["ad"], kb,
                                     key=f"ymk_t|{s['id']}|{mid}|{carpan}" + kys.G(), disabled=not yazar,
                                     help="Belgedeki miktar hazır gelir. Eksik, fazla ya da bozuk geldiyse gerçekte teslim aldığınızı yazın (hiç gelmediyse 0).")
            teslim = 0 if teslim is None else teslim
            notu = None
            if abs(teslim - belgedeki) > 0.0005:
                notu = st.text_input("Fark notu (isteğe bağlı)", key=f"ymk_n|{s['id']}" + kys.G(), max_chars=120, placeholder="örn. 2 kg ezik geldi, iade edildi")
            onay.append({"satir_id": s["id"], "malzeme_id": mid, "carpan": SAYI(carpan) if carpan > 0 else None, "teslim": SAYI(teslim), "aciklama": notu})
    if not yazar:
        return
    if eksik:
        st.warning(f"{', '.join(map(str, eksik))}. satırda birim çevirme çarpanı yazılmamış.")
    girecek = sum(1 for o in onay if o["malzeme_id"])
    bos_onay = not girecek and st.checkbox("Bu irsaliyede stoğa girecek malzeme yok", key=f"ymk_bos|{bid}" + kys.G(),
                                           help="Hiçbir satırda malzeme kartı seçilmedi. Mal geldiyse satırlarda kartını seçin; gelmediyse irsaliyeyi iptal edin.")
    miktar_tamam = _miktar_tamam(md, f"ymk|{bid}")
    if st.button(f"✅ Onayla – {girecek} kalemi stoğa al" if girecek else "✅ Onayla (stoğa girecek kalem yok)", type="primary", key=f"ymk_onay|{bid}" + kys.G(),
                 disabled=bool(eksik) or not (girecek or bos_onay) or not miktar_tamam, width="stretch"):
        tamam, n = kys.dene(ym.mal_kabul_onayla, con, kys.K(), int(bid), depo, onay, teslim_gunu)
        if tamam:
            st.session_state["ymk_onaylandi"] = True
            st.session_state["kayit_ileti"] = kys.gunlu(
                f"Mal kabul onaylandı – {_depo_adi(con, depo)}: {n} kalem stoğa girdi ({_miktar_dokumu(con, sirket, [o for o in onay if o['malzeme_id'] and o.get('teslim')], 'teslim')}).", teslim_gunu)
            kys.yenile()
    with st.expander("Bu irsaliyeyi iptal et (yanlış yüklendi / mal gelmedi)"):
        neden = st.text_input("İptal nedeni", key=f"ymk_ipt_n|{bid}" + kys.G(), max_chars=120)
        if st.button("İrsaliyeyi iptal et", key=f"ymk_ipt|{bid}" + kys.G(), disabled=not neden.strip()):
            tamam, _ = kys.dene(ym.irsaliye_iptal, con, kys.K(), int(bid), neden)
            if tamam:
                st.session_state["kayit_ileti"] = "İrsaliye iptal edildi; stoğa girmedi."
                kys.yenile()


def _elle(con, sirket):
    if not _izin("yemekhane_yaz"):
        st.info("Elle giriş Aşçı, Muhasebe ya da Yönetici içindir.")
        return
    st.caption("e-İrsaliyesi olmayan teslimat (kâğıt irsaliye, teslim fişi, küçük alım) buradan girilir. Miktarı kartın biriminde yazın.",
               help="İrsaliyenin fotoğrafını ekleyebilirsiniz. e-İrsaliyesi sonradan gelirse program bu kaydı aday gösterir, stok ikinci kez girmez. "
                    "Fiyatı biliyorsanız yazın; boş bırakırsanız program son alış fiyatını geçici değer olarak kullanır. Gerçek değer faturayla gelir.")
    secenek, kart_birimi = _malzeme_secenekleri(con, sirket)
    _yeni_kart(con, sirket, "yme_yeni")
    if not secenek:
        st.info("Önce malzeme kartı açın (yukarıdaki kutudan ya da “Malzeme ve ayarlar › Malzeme kartları”ndan).")
        return
    depo = _depo_sec(con, sirket, "yme_depo")
    if depo is False:
        return
    _kayitli_tedarikci(con, sirket, secenek)
    _okunani_uygula(secenek)
    c = st.columns([3, 2, 2, 2])
    tedarikci = c[0].text_input("Tedarikçi", key="yme_ted" + kys.G(), max_chars=150)
    vkn = c[1].text_input("Vergi no (isteğe bağlı)", key="yme_vkn" + kys.G(), max_chars=11, help="Yazılırsa fatura geldiğinde eşleşme kolaylaşır.")
    belge_no = c[2].text_input("İrsaliye no (varsa)", key="yme_no" + kys.G(), max_chars=40)
    bugun = date.today()
    tarih = c[3].date_input("Teslim tarihi", value=bugun, min_value=None if _izin("yemekhane_muhasebe") else bugun, max_value=bugun, format="DD.MM.YYYY",
                            key="yme_tarih" + kys.G(), help="Aşçı bugünün tarihiyle girer; geçmiş güne girişi Muhasebe yapar.")
    n = st.session_state.get("yme_satir", 3)
    satirlar, idler, fiyat_hatasi, md = [], [None] + list(secenek), False, {}
    ozet = st.session_state.get("yme_okuma_ozet") or []
    bekleyen = 0
    for i in range(n):
        foto_satir = i < len(ozet)
        k1, k2, k3, k4 = st.columns([6, 4, 4, 3], vertical_alignment="bottom")
        mid = k1.selectbox(f"{i + 1}. malzeme", idler, format_func=lambda x: "—" if x is None else secenek[x], key=f"yme_m|{i}" + kys.G(),
                           label_visibility="visible" if i == 0 or kys.telefon_mu() else "collapsed")
        gorunur = "visible" if i == 0 or kys.telefon_mu() else "collapsed"
        if foto_satir:
            oneri = mid is not None and mid == ozet[i]["malzeme_id"]
            if oneri:
                k1.caption(f"📷 öneri · fotoğrafta: {ozet[i]['ad'][:40]}")
            onayli = k1.checkbox("Karşılaştırdım", key=f"yme_ok|{i}" + kys.G(),
                                 help=f"İrsaliyeyle karşılaştırdım. Fotoğrafta okunan: {ozet[i]['ad']}. Malzemeyi ve miktarı kâğıt irsaliyeyle "
                                      "karşılaştırıp işaretleyin; işaretlenmeyen satır varken kayıt yapılmaz.")
            bekleyen += not onayli
        miktar = _miktar(k2, "Miktar" + (f" ({ym.BIRIMLER[kart_birimi[mid]]})" if mid else ""), None, md, secenek.get(mid, ""), kart_birimi.get(mid),
                         key=f"yme_q|{i}" + kys.G(), label_visibility=gorunur) or 0
        bedelsiz = k4.checkbox("Bedelsiz", key=f"yme_b|{i}" + kys.G(), help="Hediye / promosyon / bağış mal: 0 TL değerle girer, fatura beklenmez.")
        fiyat, f_hata = arayuz.tutar_kutusu(k3, "Birim fiyat (TL, KDV hariç; bilinmiyorsa boş)", ondalik=5, key=f"yme_f|{i}" + kys.G(),
                                            label_visibility=gorunur, disabled=bedelsiz)
        fiyat_hatasi = fiyat_hatasi or bool(f_hata and not bedelsiz)
        if mid and miktar > 0:
            satirlar.append({"malzeme_id": mid, "miktar": SAYI(miktar), "fiyat": "0" if bedelsiz else (FIYAT_METNI(fiyat) if fiyat and fiyat > 0 else None)})
    foto = _foto_kutusu("yme_foto")
    if foto and st.button("📷 Fotoğraftan satırları öner", key="yme_oku",
                          help="Fotoğraftaki irsaliye tablosu okunur, satırlar yukarıya öneri olarak dizilir. Emin olunmayan miktar boş kalır."):
        _fotodan_oku(con, sirket, foto, vkn)
    b1, b2 = st.columns([1, 3])
    if b1.button("➕ Satır ekle", key="yme_ekle"):
        st.session_state["yme_satir"] = n + 3
        st.rerun()
    if bekleyen:
        b2.caption(f":orange[{bekleyen} satır onay bekliyor] – fotoğraftan okunan satırları irsaliyeyle karşılaştırıp işaretleyin.")
    miktar_tamam = _miktar_tamam(md, "yme")
    if b2.button(f"✅ Kaydet – {len(satirlar)} kalemi stoğa al", type="primary", key="yme_kaydet" + kys.G(),
                 disabled=not satirlar or not tedarikci.strip() or foto is None or fiyat_hatasi or bekleyen > 0 or not miktar_tamam, width="stretch"):
        tamam, _ = kys.dene(ym.elle_mal_kabul, con, kys.K(), sirket, depo, tedarikci, belge_no, tarih, satirlar, vkn, foto, foto_onay=bool(ozet))
        if tamam:
            st.session_state.pop("yme_satir", None)
            st.session_state.pop("yme_okuma_ozet", None)
            st.session_state["kayit_ileti"] = kys.gunlu(f"Mal kabul kaydedildi – {_depo_adi(con, depo)}: {_miktar_dokumu(con, sirket, satirlar)} stoğa girdi.", tarih)
            kys.yenile()


def _yukle(con, sirket):
    if not _izin("yemekhane_yaz"):
        st.info("Dosya yükleme Aşçı, Muhasebe ya da Yönetici içindir.")
        return
    st.caption("Tedarikçinin gönderdiği **e-İrsaliye XML / UBL** dosyalarını (ya da ZIP'ini) yükleyin.",
               help="Dosya okunur ve “Bekleyen irsaliyeler”e düşer; stoğa onayla girer. Şoför adı, kimlik numarası ve plaka okunmaz, saklanmaz. Dosya "
                    "bilgisayarınızdan dışarı gönderilmez.")
    dosyalar = st.file_uploader("e-İrsaliye dosyaları (XML, UBL ya da ZIP)", type=ip.fp.YUKLEME_TURLERI, accept_multiple_files=True, key="ymy_dosya" + kys.G())
    if st.button("Dosyaları oku", type="primary", key="ymy_oku" + kys.G(), disabled=not dosyalar):
        tamam, s = kys.dene(ym.dosyalardan_kaydet, con, kys.K(), [(d.name, d.getvalue()) for d in dosyalar], sirket)
        if tamam:
            st.session_state["kayit_ileti"] = _yukleme_iletisi(s)
            kys.yenile()


def _yukleme_iletisi(s):
    parca = [f"{s['yeni']} e-İrsaliye okundu ve onay bekliyor" if s["yeni"] else "Yeni e-İrsaliye yok"]
    if s["mukerrer"]:
        parca.append(f"{s['mukerrer']} belge zaten kayıtlıydı (atlandı)")
    if s["sirketsiz"]:
        parca.append(f"{s['sirketsiz']} belgenin alıcısı bu şirket değil (alınmadı)")
    if s.get("hatalar"):
        parca.append(f"{len(s['hatalar'])} dosya okunamadı: " + "; ".join(f"{a}: {h}" for a, h in s["hatalar"][:3]))
    return ("!" if s.get("hatalar") or s["sirketsiz"] or not s["yeni"] else "") + " · ".join(parca) + "."


def _gecmis(con, sirket):
    df = ym.irsaliyeler(con, sirket, kys.K(), durum=None, gun=90)
    df = df[df["kaynak"] != "acilis"].reset_index(drop=True)
    if df.empty:
        st.info("Son 90 günde mal kabul belgesi yok.")
        return
    st.dataframe(pd.DataFrame({"Tarih": df["tarih"].map(TR), "Tedarikçi": df["satici_unvan"].fillna(""), "Belge no": df["no"].fillna(""),
                               "Kaynak": df["kaynak"].map(lambda x: ym.KAYNAKLAR.get(x, x)), "Durum": df["durum"].map(lambda x: ym.DURUMLAR.get(x, x)),
                               "Depo": df["depo"].fillna(""), "Teslim": df["teslim_tarihi"].map(lambda x: TR(x) if isinstance(x, str) else ""),
                               "Onaylayan": df["onaylayan"].fillna("")}), hide_index=True, width="stretch")
    onayli = df[df["durum"] == "onayli"]
    if onayli.empty:
        return
    etiket = {int(r.id): f"{TR(r.tarih)} · {r.satici_unvan or '–'} · {r.no or '–'}" for r in onayli.itertuples()}
    bid = st.selectbox("Satırları gösterilecek belge", [None] + list(etiket), format_func=lambda i: "–" if i is None else etiket[i], key="ymg_belge")
    if bid:
        s = ym.irsaliye_satirlari(con, kys.K(), int(bid))
        secenek, kart_birimi = _malzeme_secenekleri(con, sirket)
        ad = {int(r["id"]): r["ad"] for r in con.execute("SELECT id, ad FROM ym_malzemeler WHERE sirket_id = ?", [sirket])}
        birim = {int(r["id"]): r["birim"] for r in con.execute("SELECT id, birim FROM ym_malzemeler WHERE sirket_id = ?", [sirket])}
        tablo = pd.DataFrame({"Belgedeki ad": [x["ad"] for x in s], "Belgedeki miktar": [f"{ym.miktar_yaz(x['miktar'])} {x['birim_adi']}" for x in s],
                              "Malzeme": [ad.get(x["malzeme_id"], "stok değil") for x in s],
                              "Teslim alınan": [ym.miktar_yaz(x["teslim"], birim.get(x["malzeme_id"])) if x["malzeme_id"] else "" for x in s],
                              "Not": [x["aciklama"] or "" for x in s]})
        if _izin("yemekhane_fiyat"):
            tablo.insert(4, "Geçici birim fiyat (TL)", [ym.fiyat_tl(x["giris_fiyat"]) if x["malzeme_id"] else None for x in s])
            tablo.insert(5, "Fiyatın kaynağı", [ym.FIYAT_KAYNAKLARI.get(x["fiyat_kaynak"], "") if x["malzeme_id"] else "" for x in s])
        st.dataframe(tablo, hide_index=True, width="stretch", column_config={"Geçici birim fiyat (TL)": kys.para()})
        _belge_ekleri(con, sirket, bid)
        _mal_kabul_geri_al(con, bid)


def sayfa_depo(ana, surum, durum, f):
    st.title("Yemekhane Deposu")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymd_sirket")
        if not sirket:
            return
        t = kys.sekmeler(["Anlık stok", "Sayım", "Açılış sayımı"], "sk_ymdepo")
        with t[0]:
            _stok(con, sirket)
        with t[1]:
            _sayim(con, sirket)
        with t[2]:
            _acilis(con, ana, sirket)
    finally:
        con.close()


def _stok(con, sirket):
    depo = _depo_sec(con, sirket, "ymd_depo", hepsi=True)
    if depo is False:
        return
    oz = ym.stok_ozeti(con, sirket, depo, kys.K())
    if oz.empty:
        kys.bos_durum("Depoda henüz mal yok. İlk gün depo sayılır; gelen mal Mal kabul'den girilir.", "Açılış sayımı yap", "ymdepo", "Açılış sayımı",
                      izin="yemekhane_yaz", anahtar="bos_ym_stok")
        return
    fiyatli = _izin("yemekhane_fiyat")
    az = oz[oz["durum"] != ""]
    c = st.columns(4)
    c[0].metric("Malzeme çeşidi", int((oz["miktar"] > 0).sum()))
    if fiyatli:
        c[1].metric("Stok değeri (TL, KDV hariç)", TL(oz["deger"].sum()))
    c[2].metric("Asgarinin altında / tükenen", len(az), delta_color="off")
    c[3].metric("Faturası bekleyen (geçici değerli)", int(oz["gecici"].sum()), delta_color="off")
    if fiyatli:
        st.caption(f"Maliyet yöntemi: **{ym.YONTEMLER[ym.yontem(con)]}**. Faturası gelmemiş malın değeri geçicidir; fatura gelince düzelir.")
    if len(az):
        st.warning("Asgari stokun altındakiler: " + ", ".join(f"{r.malzeme} ({ym.miktar_yaz(r.miktar, r.birim)})" for r in az.itertuples()))
    sorun = ym.tutarlilik(con, sirket)
    if sorun:
        st.error("Stok kartı ile hareketler uyuşmuyor – yöneticinize bildirin: " + "; ".join(sorun[:3]))
    tablo = pd.DataFrame({"Depo": oz["depo"], "Kategori": oz["kategori"].map(lambda x: ym.KATEGORILER.get(x, x)), "Grup": oz["grup"], "Malzeme": oz["malzeme"],
                          "Miktar": oz["miktar"] / 1000, "Birim": oz["birim"].map(ym.BIRIMLER),
                          "Asgari": [a / 1000 if a else None for a in oz["asgari"]], "Son giriş": oz["son_giris"].map(lambda x: TR(x) if isinstance(x, str) else ""),
                          "Durum": [d or ("faturası bekliyor" if g else "") for d, g in zip(oz["durum"], oz["gecici"])]})
    if depo is not None or oz["depo"].nunique() == 1:
        tablo = tablo.drop(columns=["Depo"])
    if fiyatli:
        tablo.insert(tablo.columns.get_loc("Asgari"), "Ortalama birim fiyat", oz["ort_fiyat"].map(ym.fiyat_tl))
        tablo.insert(tablo.columns.get_loc("Asgari"), "Değer (TL)", oz["deger"] / 100)
    st.dataframe(tablo.assign(Miktar=[ym.miktar_yaz(m) for m in oz["miktar"]], Asgari=[ym.miktar_yaz(a) if a else "" for a in oz["asgari"]]),
                 hide_index=True, width="stretch", column_config={"Ortalama birim fiyat": kys.para(), "Değer (TL)": kys.para()})
    st.download_button("⬇️ Excel olarak indir", kys.ka.xlsx_gec({"Yemekhane stoğu": tablo}), file_name="yemekhane_stok.xlsx", mime=kys.XLSX, key="ymd_excel")
    secim = {(int(r.depo_id), int(r.malzeme_id)): f"{r.malzeme}" + (f" – {r.depo}" if depo is None and oz["depo"].nunique() > 1 else "") for r in oz.itertuples()}
    sec = st.selectbox("Hareketleri gösterilecek malzeme", [None] + list(secim), format_func=lambda i: "–" if i is None else secim[i], key="ymd_har")
    if sec:
        h = ym.stok_hareketleri(con, kys.K(), sec[0], sec[1])
        birim = oz[(oz["depo_id"] == sec[0]) & (oz["malzeme_id"] == sec[1])].iloc[0]["birim"]
        dokum = pd.DataFrame({"Tarih": h["tarih"].map(TR), "İşlem": h["tur"], "Miktar": [ym.miktar_yaz(m, birim) for m in h["miktar"]],
                              "Kalan": [ym.miktar_yaz(m, birim) for m in h["bakiye"]], "Tedarikçi": h["tedarikci"].fillna(""), "Belge": h["belge_no"].fillna(""),
                              "Açıklama": h["aciklama"].fillna(""), "Giren": h["kullanici"]})
        if fiyatli:
            dokum.insert(3, "Değer (TL)", h["deger"] / 100)
            dokum.insert(4, "Değeri", h["gecici"].map({1: "geçici", 0: "kesin"}))
        st.dataframe(dokum, hide_index=True, width="stretch", column_config={"Değer (TL)": kys.para()})


def _acilis(con, ana, sirket):
    depo = _depo_sec(con, sirket, "yma_depo")
    if depo is False:
        return
    st.caption("Yemekhane modülüne geçilen ilk gün depo sayılır: aşçı miktarları yazar, muhasebe birim fiyatları onaylar.",
               help="Onayla birlikte mal stoğa girer; fiş 150 borç / 740 alacak yazılır (önceden gider yazılmış mal stoka döner).")
    a = ym.acilis_durumu(con, depo)
    if a and a["durum"] == "onayli":
        st.success(f"Bu deponun açılış sayımı {TR(a['tarih'])} tarihiyle onaylandı ({a['onaylayan'] or ''}). Sonraki düzeltmeler sayımla yapılır.")
        _acilis_satirlari(con, a, fiyatli=_izin("yemekhane_fiyat"))
        if _izin("yemekhane_muhasebe"):
            _mal_kabul_geri_al(con, a["id"], "açılış")
        return
    if a and _izin("yemekhane_muhasebe"):
        _acilis_onay(con, ana, sirket, a)
        st.divider()
    elif a:
        st.info(f"Açılış sayımı {TR(a['tarih'])} tarihiyle girildi ({a['kullanici']}); muhasebenin fiyat onayını bekliyor. Aşağıdan yeniden girerseniz öncekinin yerini alır.")
    if not _izin("yemekhane_yaz"):
        return
    m = ym.malzemeler(con, sirket, k=kys.K())
    if m.empty:
        kys.bos_durum("Önce malzeme kartlarını açın (kendi malzeme listenizi Excel'den içe aktarabilirsiniz).", "➕ Malzeme kartı ekle", "ymayar",
                      "Malzeme kartları", anahtar="bos_ym_acilis")
        return
    if con.execute("SELECT 1 FROM ym_hareket WHERE depo_id = ? AND ters_id IS NULL LIMIT 1", [depo]).fetchone():
        st.info("Bu depoya mal girişi yapılmış; açılış sayımı yalnız ilk girişten önce yapılır.")
        return
    onceki = {r["malzeme_id"]: r["teslim"] / ym.BINDE for r in con.execute("SELECT malzeme_id, teslim FROM ym_irsaliye_satir WHERE irsaliye_id = ?", [a["id"]])} if a else {}
    with st.expander("Sayımı gir" if not a else "Sayımı yeniden gir", expanded=not a):
        bugun = date.today()
        tarih = st.date_input("Sayım tarihi", value=bugun, max_value=bugun, format="DD.MM.YYYY", key="yma_tarih" + kys.G())
        satirlar, md = [], {}
        if kys.telefon_mu():
            for grup, parca in m.groupby(m["kategori"].map(ym.KATEGORILER) + m["grup"].map(lambda g: f" › {g}" if g else ""), sort=True):
                with st.expander(f"{grup} ({len(parca)})"):
                    for r in parca.itertuples():
                        v = _miktar(st, f"{r.ad} ({ym.BIRIMLER[r.birim]})", onceki.get(r.id) or None, md, r.ad, r.birim, key=f"yma_q|{depo}|{r.id}" + kys.G())
                        if v:
                            satirlar.append({"malzeme_id": int(r.id), "miktar": SAYI(v)})
        else:
            tablo = pd.DataFrame({"Kategori": m["kategori"].map(ym.KATEGORILER).tolist(), "Grup": m["grup"].tolist(), "Malzeme": m["ad"].tolist(),
                                  "Birim": m["birim"].map(ym.BIRIMLER).tolist(), "Sayılan": [onceki.get(i) or None for i in m["id"]]}, index=m["id"].tolist())
            dz, hatalar = arayuz.miktar_duzenle(tablo, ["Sayılan"], hide_index=True, width="stretch", key=f"yma_tablo|{depo}" + kys.G(),
                                                disabled=["Kategori", "Grup", "Malzeme", "Birim"])
            _tablo_miktar(dz["Sayılan"], tablo["Malzeme"], tablo["Birim"], md, hatalar)
            satirlar = [{"malzeme_id": int(i), "miktar": SAYI(v)} for i, v in zip(dz.index, dz["Sayılan"]) if v is not None and not pd.isna(v) and v > 0]
        if st.button(f"Sayımı kaydet ({len(satirlar)} malzeme)", type="primary", key="yma_kaydet" + kys.G(), disabled=not _miktar_tamam(md, "yma") or not satirlar):
            tamam, _ = kys.dene(ym.acilis_kaydet, con, kys.K(), depo, tarih, satirlar)
            if tamam:
                st.session_state["kayit_ileti"] = kys.gunlu(f"Açılış sayımı kaydedildi – {_depo_adi(con, depo)}: {_miktar_dokumu(con, sirket, satirlar)}; muhasebenin fiyat onayından sonra stoğa girecek.", tarih)
                kys.yenile()


def _acilis_satirlari(con, a, fiyatli):
    s = pd.read_sql_query("SELECT s.ad, m.birim, s.teslim, s.giris_fiyat FROM ym_irsaliye_satir s JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.irsaliye_id = ? ORDER BY s.sira",
                          con, params=[a["id"]])
    tablo = pd.DataFrame({"Malzeme": s["ad"], "Sayılan": [ym.miktar_yaz(t, b) for t, b in zip(s["teslim"], s["birim"])]})
    if fiyatli:
        tablo["Birim fiyat (TL)"] = s["giris_fiyat"].map(lambda x: ym.fiyat_tl(x) if not pd.isna(x) else None)
        tablo["Değer (TL)"] = [ym.deger_hesapla(t, 0 if pd.isna(x) else x) / 100 for t, x in zip(s["teslim"], s["giris_fiyat"])]
    with st.expander(f"Sayım satırları ({len(s)})"):
        st.dataframe(tablo, hide_index=True, width="stretch", column_config={"Birim fiyat (TL)": kys.para(), "Değer (TL)": kys.para()})


def _acilis_onay(con, ana, sirket, a):
    st.subheader("Fiyat onayı (Muhasebe)")
    st.caption(f"Sayım: {TR(a['tarih'])} · giren {a['kullanici']}. Birim fiyat KDV hariç, kartın birimi başınadır.",
               help="Yüklü alış faturalarında bulunan son alış fiyatı öneri olarak hazır gelir; denetleyip düzeltin. Bedelsiz mal için 0 yazın.")
    s = pd.read_sql_query("SELECT s.id, s.ad, s.malzeme_id, m.birim, s.teslim FROM ym_irsaliye_satir s JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.irsaliye_id = ? ORDER BY s.sira",
                          con, params=[a["id"]])
    try:
        oneri = ym.son_fatura_fiyatlari(con, ana, sirket)
    except Exception:
        oneri = {}
    tablo = pd.DataFrame({"Malzeme": s["ad"].tolist(), "Sayılan": [ym.miktar_yaz(t, b) for t, b in zip(s["teslim"], s["birim"])],
                          "Birim fiyat (TL)": [ym.fiyat_tl(oneri[m][0]) if m in oneri else None for m in s["malzeme_id"]],
                          "Önerinin kaynağı": [f"fatura {TR(oneri[m][1])}" if m in oneri else "" for m in s["malzeme_id"]]}, index=s["id"].tolist())
    dz, fiyat_hata = arayuz.tutar_duzenle(tablo, ["Birim fiyat (TL)"], ondalik={"Birim fiyat (TL)": 5}, hide_index=True, width="stretch",
                                          key=f"yma_onay|{a['id']}" + kys.G(), disabled=["Malzeme", "Sayılan", "Önerinin kaynağı"])
    fiyatlar = {int(i): (None if v is None else FIYAT_METNI(v)) for i, v in zip(dz.index, dz["Birim fiyat (TL)"])}
    try:
        toplam = sum(ym.deger_hesapla(t, ym.fiyat_oku(fiyatlar[int(i)])) for i, t in zip(s["id"], s["teslim"]) if fiyatlar.get(int(i)) is not None)
    except ym.Hata as e:
        st.warning(str(e))
        toplam = 0
    bos = sum(1 for v in fiyatlar.values() if v is None)
    st.markdown(f"Toplam açılış değeri: **{TL(toplam)} TL**" + (f" · :orange[{bos} malzemenin fiyatı boş]" if bos else ""))
    c = st.columns(2)
    if c[0].button("✅ Fiyatları onayla – stoğa al", type="primary", key=f"yma_onayla|{a['id']}" + kys.G(), disabled=bool(bos or fiyat_hata), width="stretch"):
        tamam, deger = kys.dene(ym.acilis_onayla, con, kys.K(), int(a["id"]), fiyatlar)
        if tamam:
            st.session_state["kayit_ileti"] = f"Açılış sayımı onaylandı: {TL(deger)} TL stok değeri; fiş 150 / 740 yazıldı."
            kys.yenile()
    with c[1].popover("Sayımı iptal et"):
        neden = st.text_input("Neden", key=f"yma_ipt_n|{a['id']}" + kys.G(), max_chars=120)
        if st.button("İptal et", key=f"yma_ipt|{a['id']}" + kys.G(), disabled=not neden.strip()):
            tamam, _ = kys.dene(ym.irsaliye_iptal, con, kys.K(), int(a["id"]), neden)
            if tamam:
                st.session_state["kayit_ileti"] = "Açılış sayımı iptal edildi; yeniden girilebilir."
                kys.yenile()


def sayfa_ayar(ana, surum, durum, f):
    kys.modul_ayar_baglantilari("ymayar")
    st.title("Yemekhane – Malzeme ve Ayarlar")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymz_sirket")
        if not sirket:
            return
        adlar = ["Malzeme kartları"] + (["Depolar", "Maliyet ve hesaplar"] if _izin("yemekhane_muhasebe") else [])
        t = kys.sekmeler(adlar, "sk_ymayar")
        with t[0]:
            _kartlar(con, sirket)
        if len(t) > 1:
            with t[1]:
                _depolar(con, sirket)
            with t[2]:
                _maliyet(con)
    finally:
        con.close()


def _kartlar(con, sirket):
    m = ym.malzemeler(con, sirket, hepsi=True, k=kys.K())
    tablo = pd.DataFrame({"id": m["id"].tolist(), "Malzeme": m["ad"].tolist(), "Kategori": m["kategori"].map(ym.KATEGORILER).tolist(), "Grup": m["grup"].tolist(),
                          "Birim": m["birim"].tolist(), "Asgari stok": (m["asgari"] / ym.BINDE).tolist(), "Açık": m["aktif"].astype(bool).tolist()})
    if not _izin("yemekhane_yaz"):
        st.dataframe(tablo.drop(columns=["id"]), hide_index=True, width="stretch")
        return
    st.caption("Her malzeme için bir kart. **Birim**, depoda neyle sayıyorsanız odur (kg, lt ya da adet).",
               help="Koliyle / paketle gelen mal, mal kabulde çarpanla çevrilir. “Temizlik / sarf” kategorisi aynı depoda izlenir ama yemek maliyetine "
                    "katılmaz. Asgari stokun altına düşen malzeme için uyarı çıkar. Kart silinmez; kullanılmayan kartın “Açık” işaretini Muhasebe kaldırır. "
                    "Adı boş bırakılan satır kaydedilmez.")
    import dosya_aktar as da
    import dosya_aktar_ekran as dae
    dae.bolum("ym_malzeme", ym.MALZEME_SUTUNLARI, ["Malzeme"], ym.MALZEME_ORNEKLERI, lambda df: ym.malzeme_ice_aktar(con, kys.K(), sirket, df),
             baslik="Malzeme listesini Excel / CSV dosyasından içe aktar", aciklama="Kendi malzeme listenizi (ad, grup, birim) bir kerede alabilirsiniz.", con=con)
    dz, asgari_hata = arayuz.miktar_duzenle(tablo, ["Asgari stok"], num_rows="dynamic", hide_index=True, width="stretch", key=f"ymz_kart|{sirket}" + kys.G(),
                        column_config={"id": None, "Malzeme": st.column_config.TextColumn(max_chars=80, default=""),
                                       "Kategori": st.column_config.SelectboxColumn(options=list(ym.KATEGORILER.values()), default=ym.KATEGORILER["gida"]),
                                       "Grup": st.column_config.TextColumn(max_chars=40, default="", help="Örn. Et, Sebze, Bakliyat, Kahvaltılık. İsteğe bağlı."),
                                       "Birim": st.column_config.SelectboxColumn(options=list(ym.BIRIMLER), default="kg"),
                                       "Açık": st.column_config.CheckboxColumn(default=True, disabled=not _izin("yemekhane_muhasebe"))})
    if st.button("Malzeme kartlarını kaydet", type="primary", key="ymz_kart_kaydet", disabled=bool(asgari_hata)):
        bos = lambda v: None if v is None or (not isinstance(v, str) and pd.isna(v)) else v
        satirlar = [{"id": bos(r.get("id")), "ad": bos(r.get("Malzeme")), "kategori": bos(r.get("Kategori")), "grup": bos(r.get("Grup")),
                     "birim": bos(r.get("Birim")) or "kg", "asgari": SAYI(bos(r.get("Asgari stok")) or 0), "aktif": True if bos(r.get("Açık")) is None else bool(r.get("Açık"))}
                    for r in dz.to_dict("records")]
        tamam, s = kys.dene(ym.malzeme_kaydet, con, kys.K(), sirket, satirlar)
        if tamam:
            st.session_state["kayit_ileti"] = f"Kaydedildi: {s[0]} kart eklendi, {s[1]} kart değişti."
            kys.yenile()


def _depolar(con, sirket):
    st.caption("Her mutfak (şube) ayrı depodur. Şubeye bağlı depoyu, o şubeyle sınırlı aşçı görür; başka şubenin deposunu göremez.")
    d = ym.depolar(con, sirket, kys.K(), hepsi=True)
    if d:
        st.dataframe(pd.DataFrame({"Depo": [x["ad"] for x in d], "Şube": [x["sube"] or "(şubesiz – tek mutfak)" for x in d],
                                   "Yemek": ["Hazır alınıyor" if ym.depo_kipi(x) == "hazir" else "Mutfakta pişiriliyor" for x in d],
                                   "Durum": ["Açık" if x["aktif"] else "Kapalı" for x in d]}), hide_index=True, width="stretch")
    subeler = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? AND aktif = 1 ORDER BY ad", [sirket])}
    if st.button("Şubelerden depo aç" if subeler else "“Mutfak” deposunu aç", key="ymz_sube_depo" + kys.G(),
                 help="Deposu olmayan her şube için bir depo açar. Şube tanımlı değilse tek “Mutfak” deposu açılır."):
        tamam, n = kys.dene(ym.depolari_subelerden_ac, con, kys.K(), sirket)
        if tamam:
            st.session_state["kayit_ileti"] = f"{n} depo açıldı." if n else "!Açılacak depo yok; her şubenin deposu var."
            kys.yenile()
    with st.expander("Depo ekle / değiştir"):
        sec = st.selectbox("Depo", [None] + [x["id"] for x in d], format_func=lambda i: "+ Yeni depo" if i is None else next(x["ad"] for x in d if x["id"] == i), key="ymz_depo_sec")
        mevcut = next((x for x in d if x["id"] == sec), None)
        c = st.columns([3, 3, 1])
        ad = c[0].text_input("Depo adı", value=mevcut["ad"] if mevcut else "", key=f"ymz_depo_ad|{sec}" + kys.G(), max_chars=60)
        sidler = [None] + list(subeler)
        sube = c[1].selectbox("Şube", sidler, index=sidler.index(mevcut["sube_id"]) if mevcut and mevcut["sube_id"] in subeler else 0,
                              format_func=lambda i: "(şubesiz – tek mutfak)" if i is None else subeler[i], key=f"ymz_depo_sube|{sec}" + kys.G())
        aktif = c[2].checkbox("Açık", value=bool(mevcut["aktif"]) if mevcut else True, key=f"ymz_depo_aktif|{sec}" + kys.G())
        kip = st.radio("Yemek nereden geliyor?", list(ym.KIPLER), index=list(ym.KIPLER).index(ym.depo_kipi(mevcut)) if mevcut else 0, format_func=ym.KIPLER.get,
                       key=f"ymz_depo_kip|{sec}" + kys.G(), help="Hazır yemek alan mutfakta depo, mal kabul ve çıkış yoktur; yalnız menü, kişi sayısı ve yemek "
                       "şirketinin günlük irsaliyesi girilir, ay sonunda faturayla karşılaştırılır (Yemekhane › Hazır yemek).")
        if st.button("Depoyu kaydet", key="ymz_depo_kaydet" + kys.G(), disabled=not ad.strip()):
            tamam, _ = kys.dene(ym.depo_kaydet, con, kys.K(), sirket, ad, sube, sec, aktif, kip)
            if tamam:
                st.session_state["kayit_ileti"] = "Depo kaydedildi."
                kys.yenile()


def _maliyet(con):
    st.subheader("Maliyet yöntemi")
    mevcut = ym.yontem(con)
    st.caption("Yemekhane deposunun maliyet yöntemi ürün satış stoğundan ayrıdır. Yöntem değişince stok değeri aynı kalır; yeni yöntem sonraki çıkışlara uygulanır.")
    yeni = st.radio("Yöntem", list(ym.YONTEMLER), index=list(ym.YONTEMLER).index(mevcut), format_func=ym.YONTEMLER.get, key="ymz_yontem", horizontal=True,
                    disabled=not _izin("yonetim"), help=None if _izin("yonetim") else "Yöntemi yalnız Yönetici değiştirir.")
    if yeni != mevcut and st.button("Yöntemi değiştir", key="ymz_yontem_kaydet" + kys.G()):
        tamam, _ = kys.dene(ym.yontem_degistir, con, kys.K(), yeni)
        if tamam:
            st.session_state["kayit_ileti"] = f"Maliyet yöntemi: {ym.YONTEMLER[yeni]}."
            kys.yenile()
    if not kv.duzey_acik(3):
        return
    st.subheader("Fiş hesap kodları")
    st.caption("Yemekhane fişlerinde kullanılacak hesaplar. Boş bırakılırsa: stok 150, yemek gideri 740.",
               help="Temizlik / sarf gideri boşsa yemek gideriyle aynı hesaba yazılır. 150 ya da 740'ı alt hesapla izliyorsanız alt hesap kodunu yazın "
                    "(örn. 150.01).")
    h = {a: kv.ayar(con, a) or "" for a in ("luca_ym_stok", "luca_ym_gider", "luca_ym_sarf_gider")}
    c = st.columns(3)
    stok_kodu = c[0].text_input("Stok hesabı", value=h["luca_ym_stok"], placeholder="150", key="ymz_h_stok" + kys.G(), max_chars=30)
    gider = c[1].text_input("Yemek gideri hesabı", value=h["luca_ym_gider"], placeholder="740", key="ymz_h_gider" + kys.G(), max_chars=30)
    sarf = c[2].text_input("Temizlik / sarf gideri hesabı", value=h["luca_ym_sarf_gider"], placeholder="yemek gideriyle aynı", key="ymz_h_sarf" + kys.G(), max_chars=30)
    if st.button("Hesap kodlarını kaydet", key="ymz_h_kaydet" + kys.G()):
        tamam, _ = kys.dene(ym.hesap_kaydet, con, kys.K(), stok_kodu, gider, sarf)
        if tamam:
            st.session_state["kayit_ileti"] = "Hesap kodları kaydedildi."
            kys.yenile()


YENI_YEMEK = "+ Listede yok – yeni yemek adı yaz"


def sayfa_bugun(ana, surum, durum, f):
    st.title("Yemekhane – Bugün")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymb_sirket")
        if not sirket:
            return
        if not _izin("yemekhane_yaz"):
            st.caption("Çıkış kayıtlarını yalnız görüntüleyebilirsiniz; giriş Aşçı, Muhasebe ya da Yönetici içindir.")
        depo = _depo_sec(con, sirket, "ymb_depo")
        if depo is False:
            return
        if not _izin("yemekhane_yaz"):
            _kayitlar(con, sirket, depo)
            return
        t = kys.sekmeler(["Günlük çıkış", "Fire / iade", "Şubeye aktarma", "Kayıtlar"], "sk_ymbugun")
        with t[0]:
            _gunluk_cikis(con, sirket, depo)
        with t[1]:
            _fire_iade(con, sirket, depo)
        with t[2]:
            _aktarma(con, sirket, depo)
        with t[3]:
            _kayitlar(con, sirket, depo)
    finally:
        con.close()


def _islem_gunu(anahtar):
    bugun = date.today()
    if not _izin("yemekhane_muhasebe"):
        return bugun
    return st.date_input("Tarih", value=bugun, max_value=bugun, format="DD.MM.YYYY", key=anahtar + kys.G(), help="Geçmiş güne kayıt yalnız Muhasebe / Yönetici içindir.")


def _miktar_kutulari(con, depo, sirket, anahtar, varsayilan=None, yalniz_sarf=False):
    m = ym.malzemeler(con, sirket, k=kys.K())
    if yalniz_sarf and (m["kategori"] == "sarf").any():
        m = m[m["kategori"] == "sarf"]
    if m.empty:
        st.info("Önce malzeme kartı açın (“Malzeme ve ayarlar › Malzeme kartları”).")
        return [], False
    oz = ym.stok_ozeti(con, sirket, depo, kys.K())
    eldeki = {int(r.malzeme_id): int(r.miktar) for r in oz.itertuples()}
    birim = {int(r.id): r.birim for r in m.itertuples()}
    etiket = {int(r.id): f"{r.ad} ({ym.BIRIMLER[r.birim]})" for r in m.itertuples()}
    varsayilan = {i: v for i, v in (varsayilan or {}).items() if i in etiket}
    secili = st.multiselect("Malzemeler", list(etiket), default=list(varsayilan), format_func=etiket.get, key=f"{anahtar}_m" + kys.G(),
                            placeholder="Malzeme seçin (yazarak arayabilirsiniz)")
    satirlar, md = [], {}
    for mid in secili:
        var = eldeki.get(mid, 0)
        v = float(_miktar(st, f"{etiket[mid]} · depoda {ym.miktar_yaz(var)}", varsayilan.get(mid, 0) / ym.BINDE or None, md, etiket[mid], birim[mid],
                          key=f"{anahtar}_q|{mid}" + kys.G()) or 0)
        if v * ym.BINDE > var + 0.0005:
            st.caption(f":red[Depoda bu kadar yok (eldeki {ym.miktar_yaz(var, birim[mid])}). Önce mal kabulünü yapın.]")
        if v > 0:
            satirlar.append({"malzeme_id": int(mid), "miktar": SAYI(v)})
    return satirlar, _miktar_tamam(md, anahtar)


def _sonuc_iletisi(baslik, sonuc):
    ek = f" Maliyet: {TL(sonuc['maliyet'])} TL." if _izin("yemekhane_fiyat") and sonuc.get("maliyet") else ""
    if sonuc.get("asgari"):
        return "!" + baslik + ek + " Asgari stokun altına düşenler: " + ", ".join(sonuc["asgari"]) + "."
    return baslik + ek


def _gunluk_cikis(con, sirket, depo):
    st.caption("Yemeği seçin; geçen seferki malzemeler ve miktarlar hazır gelir. Miktarı düzeltin, gerekirse malzeme ekleyin ve kaydedin – stok o an düşer.")
    c = st.columns(3)
    with c[0]:
        tarih = _islem_gunu("ymb_tarih")
    ogunler = list(ym.OGUNLER)
    ogun = c[1].selectbox("Öğün", ogunler, index=ogunler.index(ym.ogun_onerisi()), format_func=ym.OGUNLER.get, key="ymb_ogun")
    kisi = ym.kisi(con, depo, tarih, ogun, k=kys.K())
    yeni_kisi = c[2].number_input("Kişi sayısı", min_value=0, max_value=20000, value=int(kisi["kisi"]), step=1, key=f"ymb_kisi|{tarih}|{ogun}" + kys.G(),
                                  help="Kayıt bölümündeki yemekli öğrenci sayısı + personel sayısından önerilir; o gün farklıysa düzeltin.")
    if kisi["kaynak"] == "oneri":
        c[2].caption("Öneridir (yemekli öğrenci + personel).")
    if int(yeni_kisi) != int(kisi["kisi"]) and st.button(f"Kişi sayısını {int(yeni_kisi)} olarak kaydet", key="ymb_kisi_k" + kys.G()):
        if kys.dene(ym.kisi_kaydet, con, kys.K(), depo, tarih, ogun, int(yeni_kisi))[0]:
            st.session_state["kayit_ileti"] = kys.gunlu("Kişi sayısı kaydedildi.", tarih)
            kys.yenile()
    with st.expander("Personel sayısı (bir kez girilir)"):
        ps = st.number_input("Bu mutfaktan yemek yiyen personel", min_value=0, max_value=5000, value=ym.personel_sayisi(con, depo), step=1, key="ymb_personel" + kys.G())
        if st.button("Personel sayısını kaydet", key="ymb_personel_k" + kys.G()):
            if kys.dene(ym.personel_kaydet, con, kys.K(), depo, int(ps))[0]:
                st.session_state["kayit_ileti"] = "Personel sayısı kaydedildi; kişi önerisine eklenir."
                kys.yenile()
    kayitli = ym.yemekler(con, sirket)
    sabit = [ad for ad, _ in ym.SABIT_BLOKLAR]
    sabit_tur = dict(ym.SABIT_BLOKLAR)
    menude = ym.gunun_menusu(con, kys.K(), depo, tarih, ogun)
    siradaki = [x["ad"] for x in menude if not x["girildi"]]
    if menude:
        st.caption("Menüde: " + " · ".join(("✅ " if x["girildi"] else "") + x["ad"] for x in menude) + (" (✅ çıkışı yazıldı)" if any(x["girildi"] for x in menude) else ""))
    adlar = siradaki + [a for a in sabit if a not in siradaki] + [y["ad"] for y in kayitli if y["ad"] not in sabit and y["ad"] not in siradaki] + [YENI_YEMEK]
    secim = st.selectbox("Yemek", adlar, index=None, placeholder="Yemeği seçin (yazarak arayabilirsiniz)", key="ymb_yemek" + kys.G(),
                         format_func=lambda a: f"{a} · menüde" if a in siradaki else a)
    if secim is None:
        return
    yemek = st.text_input("Yemeğin adı", key="ymb_yeni_ad" + kys.G(), max_chars=80, placeholder="örn. Kuru fasulye") if secim == YENI_YEMEK else secim
    tur = sabit_tur.get(yemek, "yemek")
    onceki, yid = {}, next((y["id"] for y in kayitli if y["ad"] == yemek), None)
    if yid:
        g = ym.gecen_sefer(con, kys.K(), depo, yid)
        onceki = {s["malzeme_id"]: s["miktar"] for s in g["satirlar"]}
        if g["tarih"]:
            st.caption(f"Son pişirim: {TR(g['tarih'])}" + (f" · {g['kisi']} kişi" if g["kisi"] else "") + ". Miktarlar o günden geldi; bugüne göre düzeltin.")
        elif not onceki:
            onceki = ym.recete_miktarlari(con, yid, int(yeni_kisi))
            if onceki:
                st.caption(f"Miktarlar reçeteden, {int(yeni_kisi)} kişi için hesaplandı; bugüne göre düzeltin.")
    satirlar, miktar_tamam = _miktar_kutulari(con, depo, sirket, f"ymb|{yid or 'yeni'}", onceki, yalniz_sarf=(tur == "sarf"))
    if st.button(f"✅ Kaydet – {len(satirlar)} malzemeyi depodan düş", type="primary", key="ymb_kaydet" + kys.G(), disabled=not miktar_tamam or not satirlar or not (yemek or "").strip(),
                 width="stretch"):
        tamam, sonuc = kys.dene(ym.cikis_kaydet, con, kys.K(), depo, tarih, ogun, yemek, satirlar, tur)
        if tamam:
            st.session_state["kayit_ileti"] = _sonuc_iletisi(kys.gunlu(f"“{yemek}” çıkışı kaydedildi – {_depo_adi(con, depo)}: {_miktar_dokumu(con, sirket, satirlar)}.", tarih), sonuc)
            kys.yenile()


def _fire_iade(con, sirket, depo):
    st.caption("Bozulan, dökülen, artan mal **fire**; tedarikçiye geri verilen mal **iade** olarak depodan düşülür.",
               help="Fire yemekhane giderinin içindedir; raporda ayrı satırda görünür.")
    tur = st.radio("İşlem", ["fire", "iade"], format_func=ym.ISLEM_TURLERI.get, horizontal=True, key="ymf_tur" + kys.G())
    tarih = _islem_gunu("ymf_tarih")
    neden = None
    if tur == "fire":
        neden = st.selectbox("Neden", list(ym.FIRE_NEDENLERI), format_func=ym.FIRE_NEDENLERI.get, key="ymf_neden" + kys.G())
    aciklama = st.text_input("Açıklama" + (" (isteğe bağlı)" if tur == "fire" and neden != "diger" else ""), key="ymf_acik" + kys.G(), max_chars=120,
                             placeholder="örn. tedarikçi adı ve iade nedeni" if tur == "iade" else "")
    satirlar, miktar_tamam = _miktar_kutulari(con, depo, sirket, "ymf")
    if st.button(f"Kaydet – {len(satirlar)} malzemeyi depodan düş", type="primary", key="ymf_kaydet" + kys.G(), disabled=not satirlar or not miktar_tamam, width="stretch"):
        tamam, sonuc = kys.dene(ym.diger_cikis, con, kys.K(), depo, tarih, tur, neden, satirlar, aciklama)
        if tamam:
            st.session_state["kayit_ileti"] = _sonuc_iletisi(kys.gunlu(f"{ym.ISLEM_TURLERI[tur]} kaydedildi – {_depo_adi(con, depo)}: {_miktar_dokumu(con, sirket, satirlar)}.", tarih), sonuc)
            kys.yenile()


def _aktarma(con, sirket, depo):
    hedefler = ym.aktarma_hedefleri(con, kys.K(), depo)
    if not hedefler:
        st.info("Aktarma için şirketin ikinci bir yemekhane deposu olmalı (Malzeme ve ayarlar › Depolar).")
        return
    st.caption("Mal bu depodan çıkar, seçilen depoya aynı değerle girer.")
    ad = {h["id"]: h["ad"] for h in hedefler}
    hedef = kys.bos_secim("Malın gideceği depo", list(ad), ad.get, "ymt_hedef" + kys.G())
    tarih = _islem_gunu("ymt_tarih")
    satirlar, miktar_tamam = _miktar_kutulari(con, depo, sirket, "ymt")
    if st.button(f"Aktar – {len(satirlar)} malzeme", type="primary", key="ymt_kaydet" + kys.G(), disabled=not satirlar or not miktar_tamam or hedef is None, width="stretch"):
        tamam, sonuc = kys.dene(ym.aktarma, con, kys.K(), depo, hedef, tarih, satirlar)
        if tamam:
            st.session_state["kayit_ileti"] = _sonuc_iletisi(kys.gunlu(f"Aktarma kaydedildi – {_depo_adi(con, depo)} → {ad[hedef]}: {_miktar_dokumu(con, sirket, satirlar)}.", tarih), sonuc)
            kys.yenile()


def _kayitlar(con, sirket, depo):
    bugun = date.today()
    gun = st.radio("Dönem", [0, 7, 31], format_func=lambda g: "Bugün" if g == 0 else f"Son {g} gün", horizontal=True, key="ymr_gun")
    df = ym.islemler(con, kys.K(), depo, baslangic=bugun - pd.Timedelta(days=gun).to_pytimedelta(), bitis=bugun)
    if df.empty:
        st.info("Bu dönemde çıkış kaydı yok.")
        return
    fiyatli = _izin("yemekhane_fiyat")
    tablo = pd.DataFrame({"Tarih": df["tarih"].map(TR), "İşlem": df["tur_adi"], "Öğün": df["ogun_adi"],
                          "Yemek / açıklama": [y or h or n or a for y, h, n, a in zip(df["yemek"], df["hedef"].map(lambda x: f"→ {x}" if x else ""), df["neden_adi"], df["aciklama"])],
                          "Malzeme": df["satir"], "Giren": df["kullanici"],
                          "Durum": ["geri alındı" if i else ("değeri geçici" if g and fiyatli else "") for i, g in zip(df["iptal"], df["gecici"])]})
    if fiyatli:
        tablo.insert(5, "Maliyet (TL)", df["maliyet"] / 100)
    st.dataframe(tablo, hide_index=True, width="stretch", column_config={"Maliyet (TL)": kys.para()})
    if fiyatli:
        gecerli = df[(df["iptal"] == 0) & (df["tur"].isin(["cikis", "fire"]))]
        st.caption(f"Dönemin tüketimi (günlük çıkış + fire, geri alınanlar hariç): **{TL(gecerli['maliyet'].sum())} TL**.")
    etiket = {int(r.id): f"{TR(r.tarih)} · {r.tur_adi} · {r.yemek or r.hedef or r.neden_adi or r.aciklama or '–'}" + (" (geri alındı)" if r.iptal else "") for r in df.itertuples()}
    iid = st.selectbox("Satırları gösterilecek kayıt", [None] + list(etiket), format_func=lambda i: "–" if i is None else etiket[i], key="ymr_islem")
    if not iid:
        return
    s = ym.islem_satirlari(con, kys.K(), int(iid))
    satir = pd.DataFrame({"Malzeme": s["malzeme"], "Miktar": [ym.miktar_yaz(mk, b) for mk, b in zip(s["miktar"], s["birim"])]})
    if fiyatli:
        satir["Maliyet (TL)"] = s["deger"] / 100
    st.dataframe(satir, hide_index=True, width="stretch", column_config={"Maliyet (TL)": kys.para()})
    kayit = df[df["id"] == iid].iloc[0]
    if kayit["iptal"]:
        st.caption(f"Geri alındı: {kayit['iptal_neden']}")
    elif _izin("yemekhane_yaz"):
        with st.expander("Bu kaydı geri al (yanlış girildi)"):
            st.caption("Kayıt silinmez; ters kayıtla geri alınır ve mal depoya döner. Aşçı yalnız bugün kendi girdiğini geri alabilir.")
            neden = st.text_input("Neden", key=f"ymr_n|{iid}" + kys.G(), max_chars=120)
            if st.button("Geri al", key=f"ymr_geri|{iid}" + kys.G(), disabled=not neden.strip()):
                if kys.dene(ym.islem_geri_al, con, kys.K(), int(iid), neden)[0]:
                    st.session_state["kayit_ileti"] = "Kayıt geri alındı; mal depoya döndü."
                    kys.yenile()


def _sayim(con, sirket):
    depo = _depo_sec(con, sirket, "yms_depo")
    if depo is False:
        return
    st.caption("Aşçı depoyu sayar ve saydığını yazar; fark muhasebenin onayıyla stoğa işlenir (fazla ya da noksan). Sayılmayan malzeme boş bırakılır.")
    fiyatli = _izin("yemekhane_fiyat")
    b = ym.sayim_bekleyen(con, kys.K(), depo)
    if b:
        s = b["satirlar"]
        st.info(f"{TR(b['tarih'])} tarihli sayım onay bekliyor (giren {b['kullanici']}): {len(s)} malzeme sayıldı, {int((s['fark'] != 0).sum())} malzemede fark var.")
        tablo = pd.DataFrame({"Malzeme": s["malzeme"], "Kayıtlı": [ym.miktar_yaz(v, br) for v, br in zip(s["kayitli"], s["birim"])],
                              "Sayılan": [ym.miktar_yaz(v, br) for v, br in zip(s["sayilan"], s["birim"])],
                              "Fark": [("+" if v > 0 else "") + ym.miktar_yaz(v, br) if v else "" for v, br in zip(s["fark"], s["birim"])]})
        if fiyatli:
            tablo["Farkın değeri (TL)"] = [d / 100 if f_ else None for d, f_ in zip(s["deger"], s["fark"])]
        st.dataframe(tablo, hide_index=True, width="stretch", column_config={"Farkın değeri (TL)": kys.para()})
        c = st.columns(2)
        if _izin("yemekhane_muhasebe"):
            if c[0].button("✅ Sayımı onayla – farkı stoğa işle", type="primary", key=f"yms_onay|{b['id']}" + kys.G(), width="stretch"):
                tamam, r = kys.dene(ym.sayim_onayla, con, kys.K(), int(b["id"]))
                if tamam:
                    st.session_state["kayit_ileti"] = f"Sayım onaylandı: fazla {TL(r['fazla'])} TL, noksan {TL(r['noksan'])} TL." + (" Fişi yazıldı." if r["fis"] else "")
                    kys.yenile()
        else:
            c[0].caption("Fark, muhasebenin onayından sonra stoğa işlenir.")
        if _izin("yemekhane_yaz") and c[1].button("Sayımı iptal et", key=f"yms_ipt|{b['id']}" + kys.G()):
            if kys.dene(ym.sayim_iptal, con, kys.K(), int(b["id"]))[0]:
                st.session_state["kayit_ileti"] = "Sayım iptal edildi; stok değişmedi."
                kys.yenile()
        st.divider()
    if not _izin("yemekhane_yaz"):
        return
    m = ym.malzemeler(con, sirket, k=kys.K())
    if m.empty:
        kys.bos_durum("Önce malzeme kartlarını açın.", "➕ Malzeme kartı ekle", "ymayar", "Malzeme kartları", anahtar="bos_ym_sayim")
        return
    oz = ym.stok_ozeti(con, sirket, depo, kys.K())
    eldeki = {int(r.malzeme_id): int(r.miktar) for r in oz.itertuples()}
    with st.expander("Sayım gir" if not b else "Sayımı yeniden gir (bekleyenin yerini alır)", expanded=not b):
        tarih = _islem_gunu("yms_tarih")
        satirlar, md = [], {}
        if kys.telefon_mu():
            etiket = {int(r.id): f"{r.ad} ({ym.BIRIMLER[r.birim]})" for r in m.itertuples()}
            birimler = {int(r.id): r.birim for r in m.itertuples()}
            secili = st.multiselect("Sayılan malzemeler", list(etiket), format_func=etiket.get, key="yms_m" + kys.G(), placeholder="Saydığınız malzemeleri seçin")
            for mid in secili:
                v = _miktar(st, f"{etiket[mid]} · kayıtlı {ym.miktar_yaz(eldeki.get(mid, 0))}", None, md, etiket[mid], birimler[mid],
                            key=f"yms_q|{depo}|{mid}" + kys.G(), placeholder="sayılan")
                if v is not None:
                    satirlar.append({"malzeme_id": int(mid), "sayilan": SAYI(v)})
        else:
            tablo = pd.DataFrame({"Kategori": m["kategori"].map(ym.KATEGORILER).tolist(), "Grup": m["grup"].tolist(), "Malzeme": m["ad"].tolist(),
                                  "Birim": m["birim"].map(ym.BIRIMLER).tolist(), "Kayıtlı": [eldeki.get(int(i), 0) / ym.BINDE for i in m["id"]],
                                  "Sayılan": [None] * len(m)}, index=m["id"].tolist())
            dz, hatalar = arayuz.miktar_duzenle(tablo, ["Sayılan"], hide_index=True, width="stretch", key=f"yms_tablo|{depo}" + kys.G(),
                                                disabled=["Kategori", "Grup", "Malzeme", "Birim", "Kayıtlı"], column_config={"Kayıtlı": arayuz.miktar_sutunu()})
            _tablo_miktar(dz["Sayılan"], tablo["Malzeme"], tablo["Birim"], md, hatalar)
            satirlar = [{"malzeme_id": int(i), "sayilan": SAYI(v)} for i, v in zip(dz.index, dz["Sayılan"]) if v is not None and not pd.isna(v)]
        if st.button(f"Sayımı kaydet ({len(satirlar)} malzeme)", type="primary", key="yms_kaydet" + kys.G(), disabled=not _miktar_tamam(md, "yms") or not satirlar):
            tamam, r = kys.dene(ym.sayim_kaydet, con, kys.K(), depo, tarih, satirlar)
            if tamam:
                st.session_state["kayit_ileti"] = kys.gunlu(f"Sayım kaydedildi – {_depo_adi(con, depo)}: {_miktar_dokumu(con, sirket, satirlar, 'sayilan')}. {r[1]} malzemede fark var; muhasebenin onayından sonra stoğa işlenecek.", tarih)
                kys.yenile()


def _mal_kabul_geri_al(con, bid, kaynak="mal kabul"):
    if not _izin("yemekhane_yaz"):
        return
    with st.expander("Bu mal kabulü geri al (yanlış onaylandı)" if kaynak == "mal kabul" else "Açılış sayımını geri al (yanlış onaylandı)"):
        st.caption("Girişler ters kayıtla depodan çıkar. O maldan çıkış yapıldıysa önce çıkış geri alınmalıdır. e-İrsaliye yeniden onay bekler; "
                   "elle girilen belge iptal olur." if kaynak == "mal kabul" else
                   "Açılış girişleri ters kayıtla depodan çıkar, açılış fişi iptal edilir; sayım yeniden düzenlenip onaylanabilir. O maldan çıkış yapıldıysa geri alınamaz.")
        neden = st.text_input("Neden", key=f"ymg_n|{bid}" + kys.G(), max_chars=120)
        if st.button("Geri al", key=f"ymg_geri|{bid}" + kys.G(), disabled=not neden.strip()):
            if kys.dene(ym.mal_kabul_geri_al, con, kys.K(), int(bid), neden)[0]:
                st.session_state["kayit_ileti"] = "Geri alındı; mal depodan çıkarıldı."
                kys.yenile()


FOTO_TURLERI = ["jpg", "jpeg", "png", "webp", "bmp"]


def _son_alimi_getir(con, sirket, t, secenek):
    ss, g = st.session_state, kys.G()
    try:
        satir = [s for s in ym.son_alim(con, kys.K(), sirket, t["unvan"], t["vkn"]) if s["malzeme_id"] in secenek]
    except Exception:
        satir = []
    for i in range(ss.get("yme_satir", 3)):
        for on in ("yme_m|", "yme_q|", "yme_f|"):
            ss.pop(f"{on}{i}" + g, None)
    ss["yme_ted" + g], ss["yme_vkn" + g] = t["unvan"], t["vkn"]
    ss["yme_satir"] = max(3, len(satir))
    for i, s in enumerate(satir):
        ss[f"yme_m|{i}" + g] = s["malzeme_id"]
    ss["yme_getirildi"] = len(satir)


def _kayitli_tedarikci(con, sirket, secenek):
    kayitli = ym.tedarikciler(con, sirket, k=kys.K())
    if not kayitli:
        return
    with st.expander("Daha önce mal alınan tedarikçiden seç – satırlar hazır gelsin"):
        i = st.selectbox("Tedarikçi", range(len(kayitli)), format_func=lambda x: kayitli[x]["unvan"], key="yme_kayitli")
        if st.button("Son alımın satırlarını getir", key="yme_getir"):
            _son_alimi_getir(con, sirket, kayitli[i], secenek)
        st.caption("Bu tedarikçiden son gelen malzemeler aşağıya satır olarak dizilir. Miktarları irsaliyeden siz yazarsınız; gelmeyen malzemeyi 0 bırakın.")
    n = st.session_state.pop("yme_getirildi", None)
    if n is not None:
        st.success(f"{n} malzeme satırı hazır geldi; miktarları yazın." if n else "Bu tedarikçinin geçmiş alımında malzeme bulunamadı; satırları elle seçin.")


def _fotodan_oku(con, sirket, foto, vkn):
    import irsaliye_okuma as iro
    satirlar, no = [], None
    try:
        for veri in foto:
            r_ = iro.oku(veri)
            satirlar += r_["satirlar"]
            no = no or r_["irsaliye_no"]
    except Exception:
        satirlar = []
    m = ym.malzemeler(con, sirket, k=kys.K())
    kartlar = [(int(x.id), x.ad, x.birim) for x in m.itertuples()]
    hat = {}
    if vkn and vkn.strip():
        for x in satirlar:
            mid = ym.esleme_bul(con, sirket, vkn.strip(), x["ad"], None)[0]
            if mid:
                hat[ip.sade_ad(x["ad"])] = mid
    iro.karta_bagla(satirlar, kartlar, hat)
    st.session_state["yme_okunan"] = {"no": no, "satirlar": [
        {"ad": x["ad"], "malzeme_id": x["malzeme_id"], "miktar": None if x["miktar"] is None else str(x["miktar"]), "birim": x["birim"],
         "kart_miktar": None if x["kart_miktar"] is None else float(x["kart_miktar"])} for x in satirlar]}
    st.rerun()


def _sade_sayi(m):
    m = str(m)
    return (m.rstrip("0").rstrip(".") if "." in m else m).replace(".", ",")


def _okunani_uygula(secenek):
    ss, g = st.session_state, kys.G()
    o = ss.pop("yme_okunan", None)
    if o is not None:
        sat = o["satirlar"]
        for i in range(max(ss.get("yme_satir", 3), len(sat))):
            for on in ("yme_m|", "yme_q|", "yme_ok|"):
                ss.pop(f"{on}{i}" + g, None)
        ss["yme_satir"] = max(3, len(sat))
        for i, x in enumerate(sat):
            if x["malzeme_id"] in secenek:
                ss[f"yme_m|{i}" + g] = x["malzeme_id"]
                if x["kart_miktar"]:
                    ss[f"yme_q|{i}" + g] = arayuz.miktar_metni(float(x["kart_miktar"])) if x["kart_miktar"] else ""
        if o.get("no") and not ss.get("yme_no" + g):
            ss["yme_no" + g] = o["no"]
        ss["yme_okuma_ozet"] = sat
    ozet = ss.get("yme_okuma_ozet")
    if ozet is None:
        return
    if not ozet:
        st.info("Fotoğrafta irsaliye satırı okunamadı; satırları elle girin. Fotoğraf yine belgeyle saklanır.")
        return
    bag = sum(1 for x in ozet if x["malzeme_id"] in secenek)
    st.info(f"Fotoğraftan {len(ozet)} satır okundu, {bag} tanesi malzeme kartına bağlandı. **Okuma öneridir:** miktarları irsaliyeyle "
            "(el yazısıyla düzeltilmiş miktarlar dahil) karşılaştırın; boş kalan malzemeyi ve miktarı siz yazın, sonra kaydedin.")
    with st.expander("Okunan satırlar"):
        st.dataframe(pd.DataFrame({"Okunan ad": [x["ad"] for x in ozet],
                                   "Okunan miktar": [f"{_sade_sayi(x['miktar'])} {x['birim'] or ''}".strip() if x["miktar"] else "— (emin değil)" for x in ozet],
                                   "Malzeme kartı": [secenek.get(x["malzeme_id"], "— (siz seçin)") for x in ozet]}),
                     hide_index=True, width="stretch")


def _foto_kutusu(anahtar):
    f = st.file_uploader(f"İrsaliyenin fotoğrafı (isteğe bağlı; en çok {ym.EN_COK_GORSEL})", type=FOTO_TURLERI, accept_multiple_files=True, key=anahtar + kys.G(),
                         help="Fotoğraf kırpılıp küçültülerek belgeyle birlikte saklanır; Mal kabul › Geçmiş'te görülür. “Fotoğraftan satırları öner” tablodaki satırları öneri olarak dizer; miktarı siz onaylarsınız.")
    if len(f or []) > ym.EN_COK_GORSEL:
        st.warning(f"En çok {ym.EN_COK_GORSEL} fotoğraf eklenir; fazlasını çıkarın.")
        return None
    return [x.getvalue() for x in f or []]


def _fark_tablosu(con, sirket, fark):
    birim = {int(r["id"]): r["birim"] for r in con.execute("SELECT id, birim FROM ym_malzemeler WHERE sirket_id = ?", [sirket])}
    yaz = lambda v, mid: "" if v is None else ym.miktar_yaz(v, birim.get(mid))
    st.dataframe(pd.DataFrame({"Kalem": [f["ad"] for f in fark],
                               "e-İrsaliyede": [yaz(f["e_miktar"], f["malzeme_id"]) if f["e_miktar"] is not None
                                                else (f"{ym.miktar_yaz(f['e_belge'])} {ip.birim_bilgisi(f['birim_kodu'])[0]}" if f["e_belge"] is not None else "") for f in fark],
                               "Elle girilen": [yaz(f["k_miktar"], f["malzeme_id"]) for f in fark],
                               "Fark": [yaz(f["fark"], f["malzeme_id"]) if f["fark"] else "" for f in fark],
                               "Durum": [ym.FARK_ADLARI[f["durum"]] for f in fark]}), hide_index=True, width="stretch")


def _yerine_adayi(con, sirket, bid):
    adaylar = ym.yerine_adaylari(con, kys.K(), int(bid))
    if not adaylar:
        return
    with st.container(border=True):
        st.warning("⚠️ **Bu teslimat daha önce elle / kâğıt irsaliyeyle girilmiş olabilir.** Öyleyse aşağıdan yeniden ONAYLAMAYIN (stok ikinci kez girer); "
                   "e-İrsaliyeyi o kayda bağlayın. Ayrı bir teslimatsa bu kutuyu dikkate almayın.")
        etiket = {a["id"]: f"{TR(a['teslim_tarihi'] or a['tarih'])} · {a['satici_unvan'] or '–'} · {a['no'] or 'numarasız'} · {a['depo'] or ''} · "
                           f"{a['ortak']} / {a['kalem']} kalem tutuyor" for a in adaylar}
        kid = st.selectbox("Elle girilmiş kayıt", list(etiket), format_func=etiket.get, key=f"ymk_aday|{bid}")
        fark = ym.yerine_farklari(con, kys.K(), int(bid), int(kid))
        _fark_tablosu(con, sirket, fark)
        if _izin("yemekhane_yaz") and st.button("🔗 Aynı teslimat – e-İrsaliyeyi bu kayda bağla (stok yeniden girmez)", key=f"ymk_bagla|{bid}" + kys.G()):
            tamam, farkli = kys.dene(ym.yerine_gecir, con, kys.K(), int(bid), int(kid))
            if tamam:
                st.session_state["kayit_ileti"] = ("e-İrsaliye elle girilen kayda bağlandı; stok değişmedi."
                                                   + (f" {len(farkli)} kalemde fark var – Mal kabul › Geçmiş'te belgeyi seçince görünür." if farkli else ""))
                kys.yenile()


def _belge_ekleri(con, sirket, bid):
    oz = ym.belge_ozeti(con, kys.K(), int(bid))
    yazar = _izin("yemekhane_yaz")
    if oz["asil_kaynak"]:
        st.info(f"Bu teslimat önce **{ym.KAYNAKLAR.get(oz['asil_kaynak'], oz['asil_kaynak']).lower()}** olarak kaydedildi"
                + (f" (belge no {oz['asil_no']})" if oz["asil_no"] else "") + "; sonra e-İrsaliyesi geldi ve bu kayda bağlandı. Stok tek kez girdi.")
        if oz["e_irsaliye_id"]:
            fark = ym.yerine_farklari(con, kys.K(), oz["e_irsaliye_id"], int(bid))
            if any(f["durum"] != "ayni" for f in fark):
                st.caption("e-İrsaliye ile teslim alınan arasındaki farklar (fatura geldiğinde muhasebe bunlara bakar):")
                _fark_tablosu(con, sirket, [f for f in fark if f["durum"] != "ayni"])
            if yazar:
                with st.expander("Birleştirmeyi geri al (yanlış kayda bağlandıysa)"):
                    neden = st.text_input("Neden", key=f"ymg_ayir_n|{bid}" + kys.G(), max_chars=120)
                    if st.button("Birleştirmeyi geri al", key=f"ymg_ayir|{bid}" + kys.G(), disabled=not neden.strip()):
                        tamam, _ = kys.dene(ym.yerine_geri_al, con, kys.K(), int(bid), neden)
                        if tamam:
                            st.session_state["kayit_ileti"] = "Birleştirme geri alındı; e-İrsaliye yeniden onay bekliyor. Stok değişmedi."
                            kys.yenile()
    if oz["gorsel"]:
        with st.expander(f"📷 İrsaliyenin fotoğrafı ({oz['gorsel']})"):
            for g in ym.belge_gorselleri(con, kys.K(), int(bid)):
                st.image(g, width="stretch")
    if yazar and oz["gorsel"] < ym.EN_COK_GORSEL and (oz["kaynak"] in ("elle", "kagit") or oz["asil_kaynak"]):
        with st.expander("Bu belgeye fotoğraf ekle"):
            foto = _foto_kutusu(f"ymg_foto|{bid}")
            if st.button("Fotoğrafı ekle", key=f"ymg_foto_ekle|{bid}" + kys.G(), disabled=not foto):
                tamam, n = kys.dene(ym.gorsel_ekle, con, kys.K(), int(bid), foto)
                if tamam:
                    st.session_state["kayit_ileti"] = f"{n} fotoğraf eklendi."
                    kys.yenile()


FATURA_DURUMU = {"bekliyor": "Eşleşme bekliyor", "bagli": "İrsaliyeyle eşleşti", "mal_kabul": "Mal kabule gönderildi", "gecersiz": "Geçersiz fatura"}


def sayfa_fatura(ana, surum, durum, f):
    st.title("Yemekhane – Fatura Karşılaştırma")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymf_sirket")
        if not sirket:
            return
        if not _izin("yemekhane_muhasebe"):
            st.info("Bu sayfa Muhasebe ve Yönetici içindir.")
            return
        t = kys.sekmeler(["Fatura eşleştirme", "İade faturaları", "Farklar", "Ay sonu"], "sk_ymfatura")
        with t[0]:
            _fatura_esle(con, ana, sirket)
        with t[1]:
            _iade_faturalari(con, ana, sirket)
        with t[2]:
            _farklar(con, ana, sirket)
        with t[3]:
            _ay_sonu(con, sirket)
    finally:
        con.close()


def _iade_faturalari(con, ana, sirket):
    st.caption("Tedarikçiye geri verilen malın iade faturası burada o iadeye bağlanır.",
               help="Bağlanınca iade faturası muhasebe fişinde gider hesabı yerine yemekhane stok hesabını (150) alacaklandırır: 320 borç / 150 alacak / 191 alacak. "
                    "İade edilen malın depodaki maliyeti fatura tutarından farklıysa fark, faturanın işlendiği ayın tüketim fişinde gidere yazılır.")
    df = ym.iade_faturalari(con, kys.K(), ana, sirket)
    bekleyen = ym.bekleyen_iadeler(con, kys.K(), sirket)
    if df.empty:
        st.info("Son bir yılda yemekhane tedarikçilerinden iade faturası yok." + (f" {len(bekleyen)} iade kaydı faturasını bekliyor." if bekleyen else ""))
        return
    st.dataframe(pd.DataFrame({"Tarih": df["tarih"].map(TR), "Fatura no": df["fatura_no"].fillna(""), "Tedarikçi": df["firma"].fillna(""),
                               "Tutar (KDV hariç)": df["tutar"], "Durum": ["iadeye bağlı (#" + ", #".join(map(str, x)) + ")" if x else "bağlanmadı" for x in df["islemler"]]}),
                 hide_index=True, width="stretch", column_config={"Tutar (KDV hariç)": kys.para()})
    etiket = {r.uuid: f"{TR(r.tarih)} · {r.firma or '–'} · {r.fatura_no or '–'}" for r in df.itertuples()}
    uuid = st.selectbox("İade faturası", list(etiket), format_func=etiket.get, key="ymf_iade_fatura")
    if not uuid:
        return
    satir = df[df["uuid"] == uuid].iloc[0]
    if satir["durum"] == "bagli":
        with st.popover("Bağı kaldır"):
            neden = st.text_input("Neden", key="ymf_iade_kaldir_n" + kys.G(), max_chars=120)
            if st.button("Bağı kaldır", key="ymf_iade_kaldir" + kys.G(), disabled=not neden.strip()):
                tamam, _ = kys.dene(ym.iade_bag_kaldir, con, kys.K(), sirket, uuid, neden)
                if tamam:
                    st.session_state["kayit_ileti"] = "İade faturasının bağı kaldırıldı; fatura fişte yeniden gider hesabında."
                    kys.yenile()
        return
    if not bekleyen:
        st.info("Faturasını bekleyen iade kaydı yok. Önce iade edilen malı Yemekhane › Bugün › Fire / iade'den depodan düşün.")
        return
    secenek = {b["id"]: f"#{b['id']} · {TR(b['tarih'])} · {b['depo']} · {TL(b['maliyet'])} TL" + ("" if b["kesin"] else " (alış değeri kesinleşmedi)")
               + (f" · {b['aciklama'][:40]}" if b["aciklama"] else "") for b in bekleyen}
    sec = st.multiselect("Bu faturanın karşılığı olan iade kayıtları (aynı depo)", list(secenek), format_func=secenek.get, key="ymf_iade_islem" + kys.G())
    if sec:
        maliyet = sum(b["maliyet"] for b in bekleyen if b["id"] in sec)
        fark = maliyet - round(float(satir["tutar"]) * 100)
        st.markdown(f"İade edilen malın maliyeti **{TL(maliyet)} TL** · fatura **{TL(round(float(satir['tutar']) * 100))} TL**"
                    + (f" · fark {TL(abs(fark))} TL gidere {'(borç)' if fark > 0 else '(alacak)'}" if fark else ""))
    if st.button("✅ İade faturasını bağla", type="primary", key="ymf_iade_bagla" + kys.G(), disabled=not sec):
        tamam, s = kys.dene(ym.iade_faturasi_bagla, con, kys.K(), ana, sirket, uuid, sec)
        if tamam:
            st.session_state["kayit_ileti"] = f"İade faturası bağlandı: fişte {TL(s['tutar'])} TL stok hesabından (150) düşer" + (f"; {TL(abs(s['fark']))} TL fark ay sonu fişinde gidere yazılır." if s["fark"] else ".")
            kys.yenile()


def _fatura_esle(con, ana, sirket):
    st.caption("Yemekhaneye mal getiren tedarikçilerin faturaları burada görünür. Faturayı irsaliyeleriyle eşleştirin.",
               help="Fatura her zamanki gibi Veri ve ayarlar › Fatura yükle'den yüklenir. Eşleştirince irsaliyeyle giren malın **geçici değeri faturadaki "
                    "kesin tutara döner** ve fatura satırı muhasebe fişinde gider yerine stok hesabına yazılır. Bütçe ve gider analizi değişmez.")
    tum = st.checkbox("Bütün tedarikçilerin faturalarını göster (yemekhaneye ilk kez mal getiren tedarikçi için)", key="ymf_tum")
    df = ym.fatura_listesi(con, kys.K(), ana, sirket, tum=tum)
    if df.empty:
        st.info("Son 120 günde yemekhane tedarikçilerinden fatura yok. Fatura yüklendiyse ve tedarikçi yemekhaneye ilk kez mal getirdiyse yukarıdaki kutuyu işaretleyin.")
        return
    st.dataframe(pd.DataFrame({"Tarih": df["tarih"].map(TR), "Fatura no": df["fatura_no"].fillna(""), "Tedarikçi": df["firma"].fillna(""),
                               "Tutar (KDV hariç)": [float(x or 0) for x in df["tutar"]], "Faturadaki irsaliye no": df["irsaliye_nolar"].fillna(""),
                               "Durum": df["durum"].map(FATURA_DURUMU)}), hide_index=True, width="stretch", column_config={"Tutar (KDV hariç)": kys.para()})
    sec = df[df["durum"] != "gecersiz"]
    if sec.empty:
        return
    etiket = {r.uuid: f"{TR(r.tarih)} · {r.firma or '–'} · {r.fatura_no or '–'} · {FATURA_DURUMU[r.durum]}" for r in sec.itertuples()}
    uuid = st.selectbox("Fatura", list(etiket), format_func=etiket.get, key="ymf_fatura")
    if not uuid:
        return
    d = sec[sec["uuid"] == uuid].iloc[0]["durum"]
    if d == "mal_kabul":
        st.info("Bu fatura irsaliye yerine mal kabule gönderildi. Mal kabul › Bekleyen irsaliyeler'de (onaylandıysa Geçmiş'te) görünür; geri almak için oradan işlem yapın.")
    if d in ("bagli", "mal_kabul"):
        _bagli_fatura(con, sirket, uuid, geri_alinir=d == "bagli")
    if d != "mal_kabul":
        _fatura_onerisi(con, ana, sirket, uuid, d == "bagli")


def _bagli_fatura(con, sirket, uuid, geri_alinir):
    b = ym.fatura_baglari(con, kys.K(), sirket, uuid)
    if not b:
        return
    st.markdown("**Eşleşen irsaliye satırları**")
    st.dataframe(pd.DataFrame({"İrsaliye": [x["no"] or "numarasız" for x in b], "Malzeme": [x["malzeme"] for x in b],
                               "Teslim alınan": [ym.miktar_yaz(x["teslim"], x["birim"]) for x in b], "Geçici değer": [x["eski_deger"] / 100 for x in b],
                               "Kesin değer (fatura)": [x["deger"] / 100 for x in b], "Fark": [(x["deger"] - x["eski_deger"]) / 100 for x in b],
                               "İşlendiği gün": [TR(x["kesin_tarih"]) for x in b]}), hide_index=True, width="stretch",
                 column_config={a: kys.para() for a in ("Geçici değer", "Kesin değer (fatura)", "Fark")})
    if geri_alinir:
        with st.expander("Eşleşmeyi geri al (yanlış irsaliyeyle eşleşti / fatura reddedilecek)"):
            neden = st.text_input("Neden", key=f"ymf_geri_n|{uuid}" + kys.G(), max_chars=120)
            if st.button("Eşleşmeyi geri al", key=f"ymf_geri|{uuid}" + kys.G(), disabled=not neden.strip()):
                tamam, n = kys.dene(ym.fatura_bag_geri_al, con, kys.K(), sirket, uuid, neden)
                if tamam:
                    st.session_state["kayit_ileti"] = f"Eşleşme geri alındı: {n} irsaliye satırı yeniden geçici değerde."
                    kys.yenile()


def _fatura_onerisi(con, ana, sirket, uuid, bagli):
    try:
        o = ym.fatura_onerisi(con, kys.K(), ana, sirket, uuid)
        adaylar = o["adaylar"]
        if adaylar:
            et = {a["id"]: f"{TR(a['teslim_tarihi'] or a['tarih'])} · {a['no'] or 'numarasız'} · {a['depo'] or ''} · {a['acik']} kalem"
                           + (" · numarası faturada" if a["yol"] == "no" else "") for a in adaylar}
            secim = st.multiselect("Bu faturanın kapsadığı irsaliyeler (mal kabuller)", list(et), default=o["secili"], format_func=et.get, key=f"ymf_irs|{uuid}" + kys.G(),
                                   help="Faturada irsaliye numarası yazıyorsa program o irsaliyeleri seçer; yazmıyorsa aynı tedarikçinin son bir haftalık teslimatlarını önerir. "
                                        "Haftalık / aylık faturada kapsanan bütün irsaliyeleri seçin.")
            if set(secim) != set(o["secili"]):
                o = ym.fatura_onerisi(con, kys.K(), ana, sirket, uuid, secim)
        else:
            secim = []
    except (ym.Hata, kv.Yetkisiz) as e:
        st.error(str(e))
        return
    birim = {int(r["id"]): r["birim"] for r in con.execute("SELECT id, birim FROM ym_malzemeler WHERE sirket_id = ?", [sirket])}
    ad = {int(r["id"]): r["ad"] for r in con.execute("SELECT id, ad FROM ym_malzemeler WHERE sirket_id = ?", [sirket])}
    bagli_sira = {x["fatura_sira"] for x in ym.fatura_baglari(con, kys.K(), sirket, uuid)} if bagli else set()
    s = [x for x in o["satirlar"] if x["sira"] not in bagli_sira or x["eslesen"]]
    if not s:
        return
    if bagli:
        st.markdown("**Henüz eşleşmemiş fatura satırları**")
    yaz = lambda v, mid: "" if v is None else ym.miktar_yaz(v, birim.get(mid))
    st.dataframe(pd.DataFrame({
        "Fatura satırı": [x["ad"] for x in s], "Faturada": [f"{ym.miktar_yaz(x['miktar'])} {x['birim_adi']}" for x in s], "Tutar": [x["tutar"] / 100 for x in s],
        "Eşleşen malzeme": [ad.get(x["malzeme_id"], "— eşleşmedi —") for x in s], "Teslim alınan": [yaz(x["teslim"], x["malzeme_id"]) for x in s],
        "Miktar farkı": [yaz(x["fark"], x["malzeme_id"]) if x["fark"] else "" for x in s],
        "Geçici değer": [sum(e["eski_deger"] for e in x["eslesen"]) / 100 if x["eslesen"] else None for x in s],
        "Değer farkı": [sum(e["deger"] - e["eski_deger"] for e in x["eslesen"] + x["onceki"]) / 100 if x["eslesen"] else None for x in s]}),
        hide_index=True, width="stretch", column_config={a: kys.para() for a in ("Tutar", "Geçici değer", "Değer farkı")})
    if o["irsaliye_fazla"]:
        st.caption("Seçili irsaliyelerde olup bu faturada karşılığı bulunmayan kalemler: "
                   + "; ".join(f"{x['malzeme']} {ym.miktar_yaz(x['teslim'], x['kart'])}" for x in o["irsaliye_fazla"][:12]) + ". Bunlar başka bir faturayla gelebilir.")
    sonradan = [x for x in s if x["onceki"]]
    if sonradan:
        st.info("Daha önce eşleşmiş fatura satırına sonradan gelen teslim katılacak (" + "; ".join(x["ad"][:40] for x in sonradan[:6])
                + "). Fatura tutarı bütün teslimlere miktar oranında yeniden bölünür; önceki teslimin değeri de buna göre düzelir.")
    n = sum(len(x["eslesen"]) for x in s)
    if n and st.button(f"✅ Eşleşmeyi onayla – {n} irsaliye satırının değeri kesinleşsin", type="primary", key=f"ymf_onay|{uuid}" + kys.G(), width="stretch"):
        tamam, r = kys.dene(ym.fatura_bagla, con, kys.K(), ana, sirket, uuid, secim)
        if tamam:
            st.session_state["kayit_ileti"] = f"Fatura eşleşti: {r['satir']} irsaliye satırı kesin değere döndü (değer farkı {TL(r['fark'])} TL)."
            kys.yenile()
    bos = [x for x in s if not x["eslesen"]]
    if bos:
        with st.expander(f"İrsaliyesi olmayan {len(bos)} satırı mal kabule gönder (irsaliye yerine geçen fatura / küçük alım)"):
            st.caption("Seçilen satırlar Mal kabul › Bekleyen irsaliyeler'e düşer. Nakliye, hizmet gibi stok olmayan satırları seçmeyin.",
                       help="Aşçı malzemeyle eşleştirip teslim aldığını onaylayınca stok faturadaki tutarla (kesin değerle) girer. Seçilmeyen satırlar gider "
                            "olarak kalır.")
            et2 = {x["sira"]: f"{x['sira']}. {x['ad'][:60]} – {ym.miktar_yaz(x['miktar'])} {x['birim_adi']}" for x in bos}
            sira = st.multiselect("Gönderilecek satırlar", list(et2), default=list(et2), format_func=et2.get, key=f"ymf_gonder_s|{uuid}" + kys.G())
            if st.button("Mal kabule gönder", key=f"ymf_gonder|{uuid}" + kys.G(), disabled=not sira):
                tamam, _ = kys.dene(ym.faturadan_belge, con, kys.K(), ana, sirket, uuid, sira)
                if tamam:
                    st.session_state["kayit_ileti"] = f"{len(sira)} fatura satırı mal kabule gönderildi; Mal kabul › Bekleyen irsaliyeler'de onay bekliyor."
                    kys.yenile()


def _farklar(con, ana, sirket):
    st.caption("Belgeler arasındaki farklar. Fark kendiliğinden kapanmaz; inceleyip “sorun yok” ya da “sorunlu” diye işaretlersiniz.",
               help=f"Fark türleri: faturası {ym.FATURASIZ_GUN} gündür gelmeyen irsaliye, irsaliyesi olmayan fatura, miktar ve fiyat farkı, bir belgede "
                    "olup öbüründe olmayan kalem.")
    liste = ym.farklar(con, kys.K(), sirket, ana)
    goster = st.radio("Göster", ["İncelenmemiş", "Sorunlu", "Hepsi"], horizontal=True, key="ymf_goster")
    liste = [x for x in liste if goster == "Hepsi" or (goster == "Sorunlu" and x["durum"] == "sorunlu") or (goster == "İncelenmemiş" and not x["durum"])]
    if not liste:
        st.success("Bu görünümde fark yok.")
        return
    st.dataframe(pd.DataFrame({"Tarih": [TR(x["tarih"]) for x in liste], "Tür": [ym.FARK_TURLERI[x["tur"]] for x in liste], "Tedarikçi": [x["tedarikci"] for x in liste],
                               "Belge": [x["belge"] for x in liste], "Kalem": [x["kalem"] for x in liste], "Ayrıntı": [x["ayrinti"] for x in liste],
                               "Durum": [ym.FARK_DURUMLARI[x["durum"]] for x in liste], "Not": [x["aciklama"] for x in liste]}), hide_index=True, width="stretch")
    et = {i: f"{TR(x['tarih'])} · {ym.FARK_TURLERI[x['tur']]} · {x['belge']} {('· ' + x['kalem']) if x['kalem'] else ''}" for i, x in enumerate(liste)}
    i = st.selectbox("İşaretlenecek fark", list(et), format_func=et.get, key="ymf_fark" + kys.G())
    x = liste[i]
    durumlar = list(ym.FARK_DURUMLARI)
    c = st.columns([2, 3])
    yeni = c[0].selectbox("Karar", durumlar, index=durumlar.index(x["durum"]), format_func=ym.FARK_DURUMLARI.get, key=f"ymf_fark_d|{x['tur']}|{x['anahtar']}" + kys.G())
    notu = c[1].text_input("Not (sorunluysa zorunlu)", value=x["aciklama"], max_chars=200, key=f"ymf_fark_n|{x['tur']}|{x['anahtar']}" + kys.G())
    if st.button("Kararı kaydet", key="ymf_fark_k" + kys.G(), disabled=yeni == x["durum"] and notu == x["aciklama"]):
        tamam, _ = kys.dene(ym.fark_isaretle, con, kys.K(), sirket, x["tur"], x["anahtar"], yeni, notu)
        if tamam:
            st.session_state["kayit_ileti"] = "Karar kaydedildi."
            kys.yenile()


def _ay_sonu(con, sirket):
    bugun = date.today()
    aylar = []
    y, a = bugun.year, bugun.month
    for _ in range(13):
        aylar.append(f"{y}-{a:02d}")
        y, a = (y - 1, 12) if a == 1 else (y, a - 1)
    ay = kys.ay_kutusu("ymf_ay", aylar)
    o = ym.ay_ozeti(con, kys.K(), sirket, ay)
    st.markdown("**Ayın mutabakatı: alış − tüketim = stok hesabındaki değişim**")
    satirlar = [("Faturadan stoğa yazılan (alış)", o["alis"]), ("Açılış sayımı", o["acilis"]), ("Sayım fazlası", o["fazla"]), ("Günlük tüketim (gıda)", -o["tuketim"]),
                ("Fire / bozulma", -o["fire"]), ("Temizlik / sarf tüketimi", -o["sarf"]), ("Sayım noksanı", -o["noksan"])] + ([("Tedarikçiye iade (faturası bağlı)", -o["iade_fatura"])] if o.get("iade_fatura") else []) + [
                ("= Stok hesabının ay içi değişimi", o["degisim"])]
    st.dataframe(pd.DataFrame({"Kalem": [x[0] for x in satirlar], "Tutar (TL)": [x[1] / 100 for x in satirlar]}), hide_index=True, width="stretch",
                 column_config={"Tutar (TL)": kys.para()})
    if not kv.ay_kapanisi_acik():
        pass
    elif o["kapali"]:
        st.caption(f"Bu ay kapalı. Ay kapanışında yazılan yemekhane tüketim fişlerinin toplamı: **{TL(o['fis'])} TL** (şube deposu başına bir fiş; gider borç / stok alacak).")
    else:
        st.caption("Bu ay açık. Ay kapatıldığında şube deposu başına tek tüketim fişi kendiliğinden yazılır.",
                   help="Ay kapanışı: Muhasebe › Ay kapanışı. Yalnız faturası gelmiş (değeri kesinleşmiş) tüketim fişe girer; faturası "
                        "sonradan gelen tüketim, faturanın işlendiği ayın fişine girer.")
    st.markdown("**Bugünkü durum**")
    durum = [("Depolardaki stok değeri", o["stok"]), ("Stok hesabının bakiyesi" + (" (aylar kapandığında)" if kv.ay_kapanisi_acik() else ""), o["hesap"]), ("Faturası bekleyen mal (geçici değer)", o["bekleyen_mal"]),
             ("Faturası bekleyen tüketim (fişe girmedi)", -o["bekleyen_tuketim"]), ("Tedarikçiye iade (iade faturası bekler)", -o["iade"])]
    st.dataframe(pd.DataFrame({"Kalem": [x[0] for x in durum], "Tutar (TL)": [x[1] / 100 for x in durum]}), hide_index=True, width="stretch",
                 column_config={"Tutar (TL)": kys.para()})
    fark = o["stok"] - (o["hesap"] + o["bekleyen_mal"] - o["bekleyen_tuketim"] - o["iade"])
    if fark:
        st.error(f"Stok değeri ile hesap bakiyesi arasında açıklanamayan {TL(fark)} TL fark var. Lütfen destek isteyin.")
    else:
        st.caption("Denetim: stok değeri = stok hesabı + faturası bekleyen mal − faturası bekleyen tüketim − tedarikçiye iade ✔")
    if not kv.ay_kapanisi_acik():
        return
    st.markdown("**Depo değeri – 150 hesabı**")
    kod = ym.hesaplar(con)["stok"]
    st.dataframe(pd.DataFrame({"Kalem": ["Depolardaki stok değeri", f"{kod} hesabının yazılmış fişlere göre bakiyesi", "Fark (depo − hesap)",
                                         "Bunun açıklanan kısmı: ay kapanışını bekleyen tüketim, faturası bekleyen mal ve tüketim, bekleyen iade"],
                               "Tutar (TL)": [x / 100 for x in (o["stok"], o["mizan"], o["stok"] - o["mizan"],
                                                                o["bekleyen_mal"] - o["bekleyen_tuketim"] - o["iade"] - o["fis_bekleyen"])]}),
                 hide_index=True, width="stretch", column_config={"Tutar (TL)": kys.para()})
    fis_farki = o["hesap"] - (o["mizan"] - o["fis_bekleyen"])
    if fis_farki:
        st.warning(f"{kod} hesabındaki kayıt depo değerini tutmuyor: açıklanamayan fark {TL(abs(fis_farki))} TL "
                   f"({'hesap fazla' if fis_farki < 0 else 'hesap eksik'}). Bir tüketim ya da sayım noksanı iki kez yazılmış olabilir; "
                   "Mizan ve defterler'de bu hesabın hareketlerine bakın.")


FIYAT = lambda f: None if f is None else f / 100_000


def sayfa_fiyat(ana, surum, durum, f):
    st.title("Yemekhane – Fiyatlar")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymfy_sirket")
        if not sirket:
            return
        if not _izin("yemekhane_fiyat"):
            st.info("Bu sayfayı görme yetkiniz yok.")
            return
        st.caption("Fiyatlar malzeme kartının biriminde (kg / lt / adet), KDV hariçtir.",
                   help="Koliyle gelen mal, mal kabuldeki çarpanla çevrilir. Kıyasa yalnız belgede yazan (irsaliye / elle giriş) ve faturayla kesinleşen "
                        "fiyatlar girer.")
        t = kys.sekmeler(["Tedarikçi kıyaslaması", "Fiyat geçmişi", "İkazlar"], "sk_ymfiyat")
        kiyas = ym.fiyat_kiyasi(con, kys.K(), sirket)
        with t[0]:
            _fiyat_kiyasi(kiyas)
        with t[1]:
            _fiyat_gecmisi(con, sirket, kiyas)
        with t[2]:
            _fiyat_ikazlari(con, sirket)
    finally:
        con.close()


def _fiyat_kiyasi(kiyas):
    if not kiyas:
        st.info(f"Son {ym.FIYAT_KIYAS_GUN} günde fiyatı belli alım yok. Mal kabulde irsaliyedeki fiyat yazıldıkça ve faturalar eşleştikçe burası dolar.")
        return
    cok = st.checkbox("Yalnız birden çok tedarikçiden alınan malzemeler", key="ymfy_cok")
    liste = [m for m in kiyas if not cok or len(m["tedarikciler"]) > 1]
    if not liste:
        st.info("Bu dönemde birden çok tedarikçiden alınan malzeme yok.")
        return
    st.dataframe(pd.DataFrame({
        "Malzeme": [m["ad"] for m in liste], "Birim": [ym.BIRIMLER.get(m["birim"], "") for m in liste], "Tedarikçi sayısı": [len(m["tedarikciler"]) for m in liste],
        "En ucuz tedarikçi": [m["en_ucuz"] for m in liste], "En ucuz son fiyat": [FIYAT(m["tedarikciler"][0]["son_fiyat"]) for m in liste],
        "En pahalı son fiyat": [FIYAT(m["tedarikciler"][-1]["son_fiyat"]) if len(m["tedarikciler"]) > 1 else None for m in liste],
        "Fark %": [m["fark_yuzde"] for m in liste]}), hide_index=True, width="stretch",
        column_config={"En ucuz son fiyat": kys.para(), "En pahalı son fiyat": kys.para(), "Fark %": st.column_config.NumberColumn(format="%.1f")})
    ad = {m["malzeme_id"]: f"{m['ad']} ({ym.BIRIMLER.get(m['birim'], '')})" for m in liste}
    mid = st.selectbox("Malzeme", list(ad), format_func=ad.get, key="ymfy_malzeme")
    m = next((x for x in liste if x["malzeme_id"] == mid), None)
    if not m:
        return
    td = m["tedarikciler"]
    st.dataframe(pd.DataFrame({
        "Tedarikçi": [x["tedarikci"] for x in td], "Son fiyat": [FIYAT(x["son_fiyat"]) for x in td], "Son alım": [TR(x["son_tarih"]) for x in td],
        "Fiyat kaynağı": ["fatura (kesin)" if x["kesin"] else "irsaliye / elle giriş" for x in td], "Dönem ortalaması": [FIYAT(x["ortalama"]) for x in td],
        "En düşük": [FIYAT(x["en_dusuk"]) for x in td], "En yüksek": [FIYAT(x["en_yuksek"]) for x in td], "Alım sayısı": [x["alim"] for x in td],
        "Toplam miktar": [ym.miktar_yaz(x["miktar"], m["birim"]) for x in td]}), hide_index=True, width="stretch",
        column_config={a: kys.para() for a in ("Son fiyat", "Dönem ortalaması", "En düşük", "En yüksek")})
    if len(td) > 1:
        st.caption(f"Son fiyata göre en ucuz: **{td[0]['tedarikci']}** ({TL(round(td[0]['son_fiyat'] / 1000))} TL). En pahalı tedarikçinin son fiyatı bundan "
                   f"%{str(m['fark_yuzde']).replace('.', ',')} yüksek. Dönem ortalaması miktara göre ağırlıklıdır.")


def _fiyat_gecmisi(con, sirket, kiyas):
    import altair as alt
    etiket, birim = _malzeme_secenekleri(con, sirket)
    fiyatli = [m["malzeme_id"] for m in kiyas] + [i for i in etiket if i not in {m["malzeme_id"] for m in kiyas}]
    fiyatli = [i for i in fiyatli if i in etiket]
    if not fiyatli:
        kys.bos_durum("Henüz malzeme kartı yok.", "➕ Malzeme kartı ekle", "ymayar", "Malzeme kartları", anahtar="bos_ym_fiyat")
        return
    mid = st.selectbox("Malzeme", fiyatli, format_func=etiket.get, key="ymfy_gecmis")
    df = ym.fiyat_gecmisi(con, kys.K(), sirket, mid)
    if df.empty:
        st.info("Bu malzemenin son bir yılda fiyatı belli alımı yok.")
        return
    cizim = df.assign(tarih=pd.to_datetime(df["tarih"]))
    st.altair_chart(alt.Chart(cizim).mark_line(point=True, interpolate="step-after").encode(
        x=alt.X("tarih:T", title="Alım günü"), y=alt.Y("fiyat:Q", title=f"TL / {ym.BIRIMLER.get(birim.get(mid), 'birim')}", scale=alt.Scale(zero=False)),
        color=alt.Color("tedarikci:N", title="Tedarikçi"), tooltip=["tarih:T", "tedarikci:N", "fiyat:Q", "miktar:Q"]), width="stretch")
    st.dataframe(pd.DataFrame({"Tarih": df["tarih"].map(TR), "Tedarikçi": df["tedarikci"], "Birim fiyat": df["fiyat"],
                               "Miktar": [ym.miktar_yaz(round(x * ym.BINDE), birim.get(mid)) for x in df["miktar"]],
                               "Fiyat kaynağı": ["fatura (kesin)" if x else "irsaliye / elle giriş" for x in df["kesin"]], "Belge": df["belge"]}).iloc[::-1],
                 hide_index=True, width="stretch", column_config={"Birim fiyat": kys.para()})


def _fiyat_ikazlari(con, sirket):
    st.caption(f"Son {ym.FIYAT_IKAZ_GUN} gündeki alımların fiyat ikazları. İkaz bilgi amaçlıdır; alım kararı sizindir.",
               help=f"**Fiyat artışı:** tedarikçinin fiyatı kendi önceki alımından en az %{ym.FIYAT_ARTIS_YUZDE} arttıysa. **Pahalı tedarikçi:** aynı "
                    f"malzemeyi getiren en ucuz tedarikçinin son fiyatından en az %{ym.FIYAT_PAHALI_YUZDE} pahalıysa.")
    liste = ym.fiyat_ikazlari(con, kys.K(), sirket)
    if not liste:
        st.success("Fiyat ikazı yok.")
        return
    st.dataframe(pd.DataFrame({
        "Tür": [ym.FIYAT_IKAZ_TURLERI[x["tur"]] for x in liste], "Malzeme": [x["malzeme"] for x in liste], "Tedarikçi": [x["tedarikci"] for x in liste],
        "Son alım": [TR(x["tarih"]) for x in liste], "Son fiyat": [FIYAT(x["fiyat"]) for x in liste], "Kıyaslanan fiyat": [FIYAT(x["kiyas_fiyat"]) for x in liste],
        "Neyle kıyaslandı": [x["kiyas"] for x in liste], "Fark %": [x["yuzde"] for x in liste]}), hide_index=True, width="stretch",
        column_config={"Son fiyat": kys.para(), "Kıyaslanan fiyat": kys.para(), "Fark %": st.column_config.NumberColumn(format="%.1f")})


RECETE_DURUMU = {"receteli": "reçeteli", "belirsiz": "malzemesi güne göre değişir", "recetesiz": "reçetesi yok"}


def sayfa_menu(ana, surum, durum, f):
    st.title("Yemekhane – Menü ve reçeteler")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymm_sirket")
        if not sirket:
            return
        depo = _depo_sec(con, sirket, "ymm_depo", kip=None)
        yazar = _izin("yemekhane_yaz")
        t = kys.sekmeler(["Menü", "Excel'den menü al", "Reçeteler", "Reçete önerileri"] if yazar else ["Menü", "Reçeteler"], "sk_ymmenu")
        with t[0]:
            if depo is not False:
                _menu(con, sirket, depo, yazar)
        if yazar:
            with t[1]:
                if depo is not False:
                    _menu_al(con, sirket, depo)
            with t[2]:
                _receteler(con, sirket, True)
            with t[3]:
                _recete_onerileri(con, sirket)
        else:
            with t[1]:
                _receteler(con, sirket, False)
    finally:
        con.close()


def _menu(con, sirket, depo, yazar):
    from datetime import timedelta
    bolumler = ym.menu_bolumleri(con, sirket)
    gun = st.date_input("Hafta (içinden bir gün seçin)", format="DD.MM.YYYY", key="ymm_hafta")
    pzt = gun - timedelta(days=gun.weekday())
    gunler = [pzt + timedelta(days=i) for i in range(7)]
    satirlar = ym.menu(con, kys.K(), depo, gunler[0], gunler[-1])
    hucre = {}
    for s in satirlar:
        hucre.setdefault((s["tarih"], s["bolum"]), []).append(s["ad"])
    gorunen = [b for b in ym.MENU_BOLUMLERI if b in bolumler or any(s["bolum"] == b for s in satirlar)]
    st.caption(f"{TR(gunler[0].isoformat())} – {TR(gunler[-1].isoformat())} haftası")
    if satirlar:
        st.dataframe(pd.DataFrame({"Gün": [f"{TR(g.isoformat())} {ym._GUN_ADLARI[g.weekday()]}" for g in gunler],
                                   **{ym.MENU_BOLUMLERI[b]: [" · ".join(hucre.get((g.isoformat(), b), [])) for g in gunler] for b in gorunen}}),
                     hide_index=True, width="stretch")
    else:
        st.info("Bu hafta için menü yazılmamış." + (" Aşağıdan gün gün yazabilir, önceki haftayı kopyalayabilir ya da “Excel'den menü al” sekmesinden aylık menüyü alabilirsiniz."
                                                    if yazar else ""))
    ay_bas = gun.replace(day=1)
    ay_son = (ay_bas + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    c = st.columns(2)
    c[0].download_button("Bu haftanın menüsünü indir (yazdırılabilir)", data=_menu_dosyasi(kys.K(), depo, gunler[0], gunler[-1]),
                         file_name=f"menu_{gunler[0].isoformat()}.html", mime="text/html", key="ymm_cikti_hafta", disabled=not satirlar)
    c[1].download_button("Bu ayın menüsünü indir (yazdırılabilir)", data=_menu_dosyasi(kys.K(), depo, ay_bas, ay_son),
                         file_name=f"menu_{ay_bas.isoformat()[:7]}.html", mime="text/html", key="ymm_cikti_ay")
    if not yazar:
        return
    with st.expander("Günün menüsünü yaz / düzelt"):
        c = st.columns(2)
        g = c[0].selectbox("Gün", gunler, format_func=lambda x: f"{TR(x.isoformat())} {ym._GUN_ADLARI[x.weekday()]}", key="ymm_gun",
                           index=gun.weekday())
        b = c[1].selectbox("Öğün / bölüm", bolumler, format_func=ym.MENU_BOLUMLERI.get, key="ymm_bolum")
        kayitli = [y["ad"] for y in ym.yemekler(con, sirket)]
        simdiki = hucre.get((g.isoformat(), b), [])
        secim = st.multiselect("Yemekler", kayitli + [a for a in simdiki if a not in kayitli], default=simdiki, key=f"ymm_yemek|{g}|{b}" + kys.G(), accept_new_options=True,
                               placeholder="Yemek seçin ya da yeni adı yazıp Enter'a basın")
        if st.button("Menüyü kaydet", type="primary", key="ymm_kaydet" + kys.G()):
            if kys.dene(ym.menu_kaydet, con, kys.K(), depo, g, b, list(secim))[0]:
                st.session_state["kayit_ileti"] = f"{TR(g.isoformat())} {ym.MENU_BOLUMLERI[b]} menüsü kaydedildi ({len(secim)} yemek)."
                kys.yenile()
    with st.expander("Haftayı kopyala"):
        st.caption("Yukarıda görünen haftanın menüsü, seçtiğiniz haftaya aynı günlere kopyalanır.")
        hedef = st.date_input("Hedef hafta (içinden bir gün)", value=gunler[0] + timedelta(days=7), format="DD.MM.YYYY", key="ymm_hedef")
        ustune = st.checkbox("Hedef haftada menü varsa üzerine yaz", key="ymm_ustune")
        if st.button("Haftayı kopyala", key="ymm_kopyala" + kys.G(), disabled=not satirlar):
            tamam, n = kys.dene(ym.menu_hafta_kopyala, con, kys.K(), depo, gunler[0], hedef, ustune)
            if tamam:
                st.session_state["kayit_ileti"] = f"Hafta kopyalandı ({n} menü satırı)."
                kys.yenile()
    if _izin("yemekhane_muhasebe"):
        with st.expander("Öğün / bölüm listesi"):
            st.caption("Menüde kullandığınız öğünleri seçin. “Salata köşesi” öğle yemeğinin bölümüdür: kişi sayısı ve günlük çıkış öğleyle birliktedir.")
            sec = st.multiselect("Öğünler", list(ym.MENU_BOLUMLERI), default=bolumler, format_func=ym.MENU_BOLUMLERI.get, key="ymm_bolumler" + kys.G())
            if st.button("Öğün listesini kaydet", key="ymm_bolum_kaydet" + kys.G()):
                if kys.dene(ym.menu_bolumleri_kaydet, con, kys.K(), sirket, sec)[0]:
                    st.session_state["kayit_ileti"] = "Öğün listesi kaydedildi."
                    kys.yenile()


def _menu_dosyasi(k, depo, bas, bit):
    def uret():
        c = kv.baglan()
        try:
            return ym.menu_html(c, k, depo, bas, bit).encode("utf-8")
        finally:
            c.close()
    return uret


def _menu_al(con, sirket, depo):
    st.caption("Kurumunuzun aylık menü dosyasını (.xlsx) olduğu gibi yükleyin.",
               help="Her günün başlık satırında **tarih** ve **öğün adları** (Kahvaltı, Öğle, Salata, İkindi), altında yemek adları olmalı. Sütunların yeri "
                    "önemli değildir. “Tarih – Öğün – Yemek” sütunlu düz liste de olur. Dosyadaki her gün ve öğün, kayıtlı menünün yerine geçer; dosyada "
                    "olmayan günlere dokunulmaz.")
    dosya = st.file_uploader("Menü dosyası", type=["xlsx", "xlsm"], key="ymm_dosya" + kys.G())
    if not dosya:
        return
    tamam, okunan = kys.dene(ym.menu_excel_oku, dosya.getvalue())
    if not tamam:
        return
    if not okunan["satirlar"]:
        st.warning("Dosyada menü satırı bulunamadı. Her günün başlık satırında tarih ve öğün adları (Kahvaltı, Öğle, Salata, İkindi) olmalı.")
        return
    o = ym.menu_onizleme(con, kys.K(), depo, okunan)
    st.success(f"Dosya okundu: **{o['gun']} gün**, **{o['satir']} menü satırı**, {o['ad']} farklı yemek / ürün adı ({TR(o['ilk'])} – {TR(o['son'])}). "
               f"Bunlardan {o['yeni']} ad listenizde yok; kaydedince açılır.")
    if o["dolu_gun"]:
        st.warning(f"Dosyadaki günlerden {o['dolu_gun']} tanesinin menüsü kayıtlı; dosyadaki öğünler eskisinin yerine yazılır.")
    birlestir = {}
    if o["ciftler"]:
        st.markdown("**Aynı yemek mi?** Yazımı birbirine çok yakın adlar bulundu. Aynı yemekse işaretleyin; işaretlemezseniz iki ayrı yemek olarak kalır.")
        for n, c in enumerate(o["ciftler"]):
            hedef = f"“{c['hedef']}”" + (" (listenizde kayıtlı)" if c["kayitli"] else f" ({c['hedef_sayi']} kez)")
            if st.checkbox(f"“{c['ad']}” ({c['sayi']} kez)  =  {hedef}", key=f"ymm_cift|{n}|{c['ad']}" + kys.G()):
                birlestir[c["ad"]] = c["hedef"]
    if st.button(f"✅ Menüyü kaydet – {o['gun']} gün", type="primary", key="ymm_al_kaydet" + kys.G()):
        tamam, s = kys.dene(ym.menu_ice_aktar, con, kys.K(), depo, okunan, birlestir)
        if tamam:
            st.session_state["kayit_ileti"] = (f"Menü kaydedildi: {s['gun']} gün, {s['satir']} satır; {s['yeni']} yeni yemek adı açıldı. Reçetesi eksik yemekler "
                                               "“Reçeteler” sekmesinde en çok geçenden başlayarak listelenir.")
            kys.yenile()


def _receteler(con, sirket, yazar):
    liste = ym.recete_listesi(con, sirket, k=kys.K())
    if not liste:
        st.info("Henüz yemek adı yok. Yemek adları menü yazıldıkça ve günlük çıkış girildikçe birikir.")
        return
    e = ym.recete_eksikleri(con, kys.K(), sirket)
    if e["satir"]:
        st.caption(f"Kapsam: menüdeki {e['satir']} satırın **%{str(e['oran']).replace('.', ',')}**'i reçeteli"
                   + (f"; {e['belirsiz']} satır malzemesi güne göre değişen kalem" if e["belirsiz"] else "")
                   + f". Reçetesi eksik {len(e['liste'])} yemek var – en çok geçen başta.",
                   help="Reçetesi olmayan yemek menüde durur; yalnız beklenen tüketim ve porsiyon maliyeti o yemek için hesaplanmaz.")
    sira = [x["id"] for x in e["liste"]] + [x["id"] for x in liste if x["id"] not in {y["id"] for y in e["liste"]}]
    bilgi = {x["id"]: x for x in liste}
    etiket = lambda i: (f"{bilgi[i]['ad']} – {RECETE_DURUMU[bilgi[i]['durum']]}"
                        + (f" · menüde {bilgi[i]['menude']} kez" if bilgi[i]["menude"] else "") + (f" · {bilgi[i]['pisirim']} pişirim" if bilgi[i]["pisirim"] else ""))
    rid = st.selectbox("Yemek", sira, format_func=etiket, key="ymr_yemek")
    r = ym.recete(con, sirket, rid, k=kys.K())
    m_etiket, m_birim = _malzeme_secenekleri(con, sirket)
    if not yazar:
        if not r["satirlar"]:
            st.info("Bu yemeğin reçetesi yok.")
            return
        st.dataframe(pd.DataFrame({"Malzeme": [s["ad"] for s in r["satirlar"]], f"{r['kisilik']} kişilik miktar": [ym.miktar_yaz(s["miktar"], s["birim"]) for s in r["satirlar"]],
                                   "Fire %": [s["fire"] for s in r["satirlar"]]}), hide_index=True, width="stretch")
        return
    if r["kaynak"]:
        st.caption(f"Reçete: {ym.RECETE_KAYNAKLARI.get(r['kaynak'], r['kaynak'])} · {r['onaylayan'] or ''} · {TR(r['zaman'])}")
    if not m_etiket:
        st.info("Önce malzeme kartı açın (“Malzeme ve ayarlar › Malzeme kartları”).")
        return
    st.caption("**Kaç kişilik** yazdığınızı ve o kadar kişi için depodan çıkan miktarları girin.",
               help="Tek malzemeli kalemde (Peynir, Süt, Zeytin …) “1 kişilik” yazıp kişi başı miktarı girin: 30 g peynir = 0,030 kg. Fire % isteğe "
                    "bağlıdır; beklenen tüketime eklenir.")
    kisilik = st.number_input("Kaç kişilik", min_value=1, max_value=20000, value=int(r["kisilik"] or 100), step=1, key=f"ymr_kisilik|{rid}" + kys.G())
    onceki = {s["malzeme_id"]: s for s in r["satirlar"] if s["malzeme_id"] in m_etiket}
    secili = st.multiselect("Malzemeler", list(m_etiket), default=list(onceki), format_func=m_etiket.get, key=f"ymr_m|{rid}" + kys.G(),
                            placeholder="Malzeme seçin (yazarak arayabilirsiniz)")
    satirlar, md = [], {}
    for mid in secili:
        c = st.columns([3, 1])
        v = _miktar(c[0], m_etiket[mid], float(onceki[mid]["miktar"]) / ym.BINDE if mid in onceki else None, md, key=f"ymr_q|{rid}|{mid}" + kys.G()) or 0
        fire = c[1].number_input("Fire %", min_value=0, max_value=90, value=int(onceki[mid]["fire"]) if mid in onceki else 0, step=1, key=f"ymr_f|{rid}|{mid}" + kys.G())
        if v > 0:
            satirlar.append({"malzeme_id": int(mid), "miktar": SAYI(v), "fire": int(fire)})
    alerjen = st.multiselect("Alerjenler (menü çıktısında görünür)", list(ym.ALERJENLER), default=r["alerjen"], format_func=ym.ALERJENLER.get, key=f"ymr_a|{rid}" + kys.G())
    c = st.columns(3)
    if c[0].button("Reçeteyi kaydet", type="primary", key="ymr_kaydet" + kys.G(), disabled=not satirlar or bool(md.get("hata"))):
        if kys.dene(ym.recete_kaydet, con, kys.K(), sirket, int(rid), int(kisilik), satirlar, alerjen)[0]:
            st.session_state["kayit_ileti"] = f"“{r['ad']}” reçetesi kaydedildi ({len(satirlar)} malzeme, {int(kisilik)} kişilik)."
            kys.yenile()
    if r["satirlar"] and c[1].button("Reçeteyi kaldır", key="ymr_kaldir" + kys.G()):
        if kys.dene(ym.recete_kaldir, con, kys.K(), sirket, int(rid))[0]:
            st.session_state["kayit_ileti"] = f"“{r['ad']}” reçetesi kaldırıldı."
            kys.yenile()
    if not r["satirlar"]:
        if not r["belirsiz"] and c[2].button("Malzemesi güne göre değişir", key="ymr_belirsiz" + kys.G(), help="Meyve, Mevsim salata gibi kalemler: reçete "
                                             "eksikleri listesinden çıkar, beklenen tüketim hesaplanmaz."):
            if kys.dene(ym.recete_kaldir, con, kys.K(), sirket, int(rid), True)[0]:
                st.session_state["kayit_ileti"] = f"“{r['ad']}” reçetesiz kalem olarak işaretlendi."
                kys.yenile()
        if r["belirsiz"] and c[2].button("İşareti kaldır", key="ymr_belirsiz_k" + kys.G()):
            if kys.dene(ym.recete_kaldir, con, kys.K(), sirket, int(rid), False)[0]:
                st.session_state["kayit_ileti"] = f"“{r['ad']}” yeniden reçetesi eksik yemekler arasında."
                kys.yenile()
    import dosya_aktar as da
    import dosya_aktar_ekran as dae
    dae.bolum("ym_recete", ym.RECETE_SUTUNLARI, ["Yemek", "Malzeme", "Miktar"], ym.RECETE_ORNEKLERI, lambda df: ym.recete_ice_aktar(con, kys.K(), sirket, df),
             baslik="Reçeteleri Excel / CSV dosyasından içe aktar", aciklama="Her satır bir malzemedir; aynı yemeğin satırları alt alta yazılır. Malzeme adı karttaki "
             "adla aynı olmalıdır. Dosyadaki yemeğin reçetesi bütünüyle dosyadakiyle değişir.", con=con)


def _recete_onerileri(con, sirket):
    st.caption(f"Bir yemek en az {ym.RECETE_ONERI_EN_AZ} kez piştikten sonra, çıkışlarınızdaki kişi başı kullanımdan reçete önerilir.",
               help="Öneri, günlük çıkışlarınızdaki **kişi başı kullanımın ortancasıdır**. Onaylayana kadar hiçbir hesaba girmez; onayladıktan sonra "
                    "Reçeteler sekmesinden düzeltebilirsiniz.")
    liste = ym.recete_onerileri(con, kys.K(), sirket)
    if not liste:
        st.info("Hazır öneri yok. Günlük çıkışlar yemek adıyla girildikçe öneriler burada birikir.")
        return
    for x in liste:
        o = x["oneri"]
        with st.expander(f"{x['ad']} – {o['pisirim']} pişirim (son: {TR(o['son'])})"):
            st.dataframe(pd.DataFrame({"Malzeme": [s["ad"] for s in o["satirlar"]],
                                       f"{o['kisilik']} kişilik miktar": [ym.miktar_yaz(s["miktar"], s["birim"]) for s in o["satirlar"]],
                                       "Kişi başı": [ym.miktar_yaz(round(s["miktar"] / o["kisilik"]), s["birim"]) for s in o["satirlar"]]}), hide_index=True, width="stretch")
            if st.button("Öneriyi reçete olarak onayla", type="primary", key=f"ymr_onay|{x['id']}" + kys.G()):
                tamam, n = kys.dene(ym.recete_oneri_onayla, con, kys.K(), sirket, int(x["id"]))
                if tamam:
                    st.session_state["kayit_ileti"] = f"“{x['ad']}” reçetesi onaylandı ({n} malzeme)."
                    kys.yenile()


def sayfa_maliyet(ana, surum, durum, f):
    st.title("Yemekhane – Maliyet ve tüketim")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymt_sirket")
        if not sirket:
            return
        depo = _depo_sec(con, sirket, "ymt_depo")
        if depo is False:
            return
        t = kys.sekmeler(["Maliyet", "Tüketim farkı", "İhtiyaç listesi"], "sk_ymmaliyet")
        with t[0]:
            _maliyet_ozeti(con, depo)
        with t[1]:
            _tuketim_farki(con, depo)
        with t[2]:
            _ihtiyac(con, depo)
    finally:
        con.close()


def _maliyet_ozeti(con, depo):
    from datetime import timedelta
    if not _izin("yemekhane_fiyat"):
        st.info("Maliyetleri görme yetkiniz yok.")
        return
    bugun = date.today()
    c = st.columns(2)
    bas = c[0].date_input("Başlangıç", value=bugun.replace(day=1), format="DD.MM.YYYY", key="ymt_bas")
    bit = c[1].date_input("Bitiş", value=bugun, format="DD.MM.YYYY", key="ymt_bit")
    if bit < bas:
        st.warning("Bitiş günü başlangıçtan önce olamaz.")
        return
    o = ym.maliyet_ozeti(con, kys.K(), depo, bas, bit)
    st.caption("Yemek maliyeti yalnız **gıda çıkışlarıdır**; temizlik / sarf ve fire ayrı gösterilir.",
               help="Kişi başı = öğünün maliyeti ÷ o öğünün kişi sayısı. Günün kişi başı maliyeti öğünlerin toplamıdır (her öğünde yemek yiyen bir kişi).")
    if not o["gunler"]:
        st.info("Bu aralıkta yemek çıkışı yok.")
    else:
        c = st.columns(3)
        c[0].metric("Yemek maliyeti", f"{TL(o['toplam'])} TL", help=f"{o['gun']} günün gıda çıkışı")
        c[1].metric("Öğün başı ortalama", "–" if o["ogun_basi"] is None else f"{TL(o['ogun_basi'])} TL",
                    help=f"Kişi sayısı girilmiş öğünlerin maliyeti ÷ yemek yiyen kişi-öğün sayısı ({o['kisi_ogun']:,}".replace(",", ".") + ").")
        c[2].metric("Kişi başı günlük ortalama", "–" if o["kisi_basi_gunluk"] is None else f"{TL(o['kisi_basi_gunluk'])} TL",
                    help="Her öğün türünde aralığın maliyeti ÷ aralığın kişi sayısı; öğün türleri toplanır (her öğünde yemek yiyen bir kişinin bir günü). "
                         "Kalabalık gün daha çok ağırlık taşır.")
        ogunler = [x for x in list(ym.OGUNLER) + [""] if any(x in g["ogunler"] for g in o["gunler"])]
        ad = lambda x: ym.OGUNLER.get(x, "Öğünsüz")
        tablo = {"Gün": [TR(g["tarih"]) for g in o["gunler"]]}
        for x in ogunler:
            tablo[ad(x)] = [g["ogunler"][x]["maliyet"] / 100 if x in g["ogunler"] else None for g in o["gunler"]]
            if x:
                tablo[f"{ad(x)} kişi"] = [g["ogunler"][x]["kisi"] if x in g["ogunler"] else None for g in o["gunler"]]
        tablo["Gün toplamı"] = [g["maliyet"] / 100 for g in o["gunler"]]
        tablo["Kişi başı"] = [g["kisi_basi"] / 100 for g in o["gunler"]]
        st.dataframe(pd.DataFrame(tablo), hide_index=True, width="stretch",
                     column_config={a: kys.para() for a in [ad(x) for x in ogunler] + ["Gün toplamı", "Kişi başı"]})
        notlar = [f"Fire / bozulma (gıda): **{TL(o['fire'])} TL**", f"temizlik / sarf: **{TL(o['sarf'])} TL** (yemek maliyetine girmez)",
                  f"bilgi için: personelin payı {TL(o['personel_payi'])} TL, öğrencilerin payı {TL(o['ogrenci_payi'])} TL"]
        st.caption(" · ".join(notlar) + (". Maliyetin bir kısmı faturası bekleyen (geçici fiyatlı) maldandır; fatura eşleşince kesinleşir." if o["gecici"] else "."))
    p = ym.porsiyon_maliyetleri(con, kys.K(), depo)
    st.subheader("Porsiyon maliyeti (reçeteli yemekler)")
    if not p:
        kys.bos_durum("Reçeteli yemek yok. Reçeteler elle girilir ya da çıkışlardan önerilir.", "Reçete gir", "ymmenu", "Reçeteler",
                      anahtar="bos_ym_recete")
    else:
        st.caption("Reçete × malzemenin depodaki güncel ortalama maliyeti (fire dahil), kişi başı.")
        st.dataframe(pd.DataFrame({"Yemek": [x["ad"] for x in p], "Kişi başı maliyet": [x["kisi_basi"] / 100 for x in p],
                                   "Fiyatı bilinmeyen malzeme": [", ".join(x["fiyatsiz"]) for x in p]}), hide_index=True, width="stretch",
                     column_config={"Kişi başı maliyet": kys.para()})
    mm = ym.menu_maliyeti(con, kys.K(), depo, bugun, bugun + timedelta(days=13))
    if mm:
        st.subheader("Menüye göre beklenen maliyet (önümüzdeki iki hafta)")
        st.dataframe(pd.DataFrame({"Gün": [TR(g["tarih"]) for g in mm], "Beklenen maliyet": [g["maliyet"] / 100 for g in mm], "Kişi başı": [g["kisi_basi"] / 100 for g in mm],
                                   "Reçeteli yemek": [g["receteli"] for g in mm], "Reçetesiz (hesaba girmeyen)": [g["recetesiz"] for g in mm]}), hide_index=True,
                     width="stretch", column_config={"Beklenen maliyet": kys.para(), "Kişi başı": kys.para()})


def _tuketim_farki(con, depo):
    from datetime import timedelta
    bit = st.date_input("Haftanın son günü", value=date.today(), max_value=date.today(), format="DD.MM.YYYY", key="ymt_tf_bit",
                        help=f"Seçilen gün dahil son {ym.TUKETIM_GUN} günün toplamı karşılaştırılır.")
    bas = bit - timedelta(days=ym.TUKETIM_GUN - 1)
    o = ym.tuketim_farki(con, kys.K(), depo, bas, bit)
    st.caption(f"{TR(bas.isoformat())} – {TR(bit.isoformat())}: {o['pisirim']} pişirim karşılaştırıldı"
               + (f"; {o['recetesiz']} pişirimin reçetesi olmadığı için karşılaştırılamadı" if o["recetesiz"] else "")
               + (f"; {o['kisisiz']} pişirimde kişi sayısı sıfır" if o["kisisiz"] else "") + ".",
               help=f"Reçeteli yemeklerin pişirimlerinde **beklenen** (reçete × o günün kişi sayısı) ile **gerçek** (yazılan çıkış) karşılaştırılır. "
                    f"Fark %{o['esik']} ve üstündeyse ikaz çıkar.")
    if not o["satirlar"]:
        st.info("Bu hafta karşılaştırılacak reçeteli pişirim yok.")
    else:
        fiyatli = _izin("yemekhane_fiyat")
        tablo = {"": ["⚠️" if s["ikaz"] else "" for s in o["satirlar"]], "Malzeme": [s["malzeme"] for s in o["satirlar"]],
                 "Beklenen": [ym.miktar_yaz(s["beklenen"], s["birim"]) for s in o["satirlar"]], "Gerçek": [ym.miktar_yaz(s["gercek"], s["birim"]) for s in o["satirlar"]],
                 "Fark": [("+" if s["fark"] > 0 else "−" if s["fark"] < 0 else "") + ym.miktar_yaz(abs(s["fark"]), s["birim"]) for s in o["satirlar"]],
                 "Fark %": [s["yuzde"] for s in o["satirlar"]]}
        if fiyatli:
            tablo["Farkın tutarı"] = [s["tutar"] / 100 for s in o["satirlar"]]
        st.dataframe(pd.DataFrame(tablo), hide_index=True, width="stretch",
                     column_config={"Fark %": st.column_config.NumberColumn(format="%.1f", help="Boş: malzeme reçetede yok"), "Farkın tutarı": kys.para()})
        st.caption("Fark hep aynı yöndeyse reçeteyi (“Menü ve reçeteler › Reçeteler”) ya da o günlerin kişi sayısını düzeltin; tek seferlikse çıkış kaydını denetleyin.")
    if _izin("yemekhane_muhasebe"):
        with st.expander("İkaz eşiği"):
            e = st.number_input("Fark yüzdesi (bu ve üstü ikaz verir)", min_value=1, max_value=100, value=int(o["esik"]), step=1, key="ymt_esik" + kys.G())
            if st.button("Eşiği kaydet", key="ymt_esik_kaydet" + kys.G()):
                if kys.dene(ym.tuketim_esigi_kaydet, con, kys.K(), int(e))[0]:
                    st.session_state["kayit_ileti"] = f"Tüketim farkı eşiği %{int(e)} oldu."
                    kys.yenile()


def _ihtiyac(con, depo):
    from datetime import timedelta
    import kayit_aktarim as ka
    bugun = date.today()
    pzt = bugun + timedelta(days=7 - bugun.weekday())
    c = st.columns(2)
    bas = c[0].date_input("Başlangıç", value=pzt, format="DD.MM.YYYY", key="ymt_ih_bas")
    bit = c[1].date_input("Bitiş", value=pzt + timedelta(days=6), format="DD.MM.YYYY", key="ymt_ih_bit")
    if bit < bas:
        st.warning("Bitiş günü başlangıçtan önce olamaz.")
        return
    o = ym.ihtiyac_listesi(con, kys.K(), depo, bas, bit)
    st.caption("İhtiyaç = seçilen günlerin **menüsü × kişi sayısı × reçete** − depodaki miktar + asgari stok. Liste sipariş göndermez.",
               help="Kişi sayısı öneridir (yemekli öğrenci + personel).")
    if not o["menu_satir"]:
        st.info("Bu günler için menü yazılmamış; liste yalnız asgari stokun altındaki malzemeleri gösterir.")
    if o["recetesiz"]:
        st.warning(f"Menüdeki {len(o['recetesiz'])} yemeğin reçetesi yok; ihtiyaca girmedi: " + ", ".join(o["recetesiz"][:12]) + (" …" if len(o["recetesiz"]) > 12 else "") + ".")
    if not o["satirlar"]:
        st.success("Alınacak malzeme yok.")
        return
    fiyatli = _izin("yemekhane_fiyat")
    s = o["satirlar"]
    tablo = {"Malzeme": [x["malzeme"] for x in s], "Grup": [x["grup"] for x in s], "Birim": [ym.BIRIMLER.get(x["birim"], "") for x in s],
             "İhtiyaç": [x["ihtiyac"] / ym.BINDE for x in s], "Depoda": [x["eldeki"] / ym.BINDE for x in s], "Asgari stok": [x["asgari"] / ym.BINDE for x in s],
             "Alınacak": [x["alinacak"] / ym.BINDE for x in s]}
    if fiyatli:
        tablo["Yaklaşık tutar"] = [x["tutar"] / 100 for x in s]
    df = pd.DataFrame(tablo)
    sayi = st.column_config.NumberColumn(format="%.3f")
    st.dataframe(df, hide_index=True, width="stretch", column_config={"İhtiyaç": sayi, "Depoda": sayi, "Asgari stok": sayi, "Alınacak": sayi, "Yaklaşık tutar": kys.para()})
    if fiyatli:
        st.caption(f"Alınacakların yaklaşık tutarı (güncel maliyetle, KDV hariç): **{TL(sum(x['tutar'] for x in s))} TL**.")
    st.download_button("Alınacaklar listesini indir (Excel)", data=ka.xlsx_gec({"Alınacaklar": df[df["Alınacak"] > 0]}), file_name=f"alinacaklar_{bas.isoformat()}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="ymt_ih_indir")


AY_ADLARI = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
AY_YAZ = lambda ay: f"{AY_ADLARI[int(ay[5:7]) - 1]} {ay[:4]}"


def sayfa_porsiyon(ana, surum, durum, f):
    st.title("Yemekhane – Hazır yemek")
    con = kv.baglan()
    try:
        kys.ileti()
        sirket = kys.sirket_sec(con, "ymp_sirket")
        if not sirket:
            return
        depo = _depo_sec(con, sirket, "ymp_depo", kip="hazir")
        if depo is False:
            return
        t = kys.sekmeler(["Günlük irsaliye", "Ay karşılaştırması", "Geçmiş"], "sk_ymporsiyon")
        with t[0]:
            _porsiyon_gunluk(con, sirket, depo)
        with t[1]:
            _porsiyon_ay(con, ana, sirket, depo)
        with t[2]:
            _porsiyon_gecmis(con, depo)
    finally:
        con.close()


def _porsiyon_ozeti(b):
    return ", ".join(f"{ym.PORSIYON_TURLERI[x]} {n}" for x, n in b["porsiyon"].items()) + (f" · {len(b['ekler'])} ek kalem" if b["ekler"] else "")


def _porsiyon_gunluk(con, sirket, depo):
    muh = _izin("yemekhane_muhasebe")
    gun = st.date_input("Gün", max_value=date.today(), format="DD.MM.YYYY", key="ymp_gun", disabled=not muh,
                        help=None if muh else "Günlük irsaliye bugünün tarihiyle girilir; geçmiş günü Muhasebe / Yönetici girer.")
    for b in ym.porsiyon_belgeleri(con, kys.K(), depo, gun, gun):
        st.success(f"Bu güne girilmiş irsaliye{' ' + b['belge_no'] if b['belge_no'] else ''}: {_porsiyon_ozeti(b)}. Yanlışsa “Geçmiş” sekmesinden iptal edip yeniden girin.")
    if not _izin("yemekhane_yaz"):
        st.info("Günlük irsaliyeyi Aşçı, Muhasebe ya da Yönetici girer.")
        return
    st.caption("Yemek şirketinin irsaliyesindeki **porsiyon sayılarını** ve okulun o günkü **kişi sayısını** yazın.",
               help="Ay sonunda fatura bu sayılarla karşılaştırılır.")
    no = st.text_input("İrsaliye no", key="ymp_no" + kys.G(), max_chars=30)
    bolumler = ym.menu_bolumleri(con, sirket) + ["ek"]
    st.markdown("**İrsaliyedeki porsiyon**")
    c = st.columns(2)
    por = {b: c[n % 2].number_input(ym.PORSIYON_TURLERI[b], min_value=0, max_value=ym.EN_COK_PORSIYON, value=0, step=1, key=f"ymp_p|{b}" + kys.G())
           for n, b in enumerate(bolumler)}
    st.markdown("**Okulun kişi sayısı**")
    ogunler = list(dict.fromkeys(ym.bolum_ogunu(b) for b in bolumler if b in ym.MENU_BOLUMLERI))
    c = st.columns(2)
    kisiler = {}
    for n, o in enumerate(ogunler):
        v = ym.kisi(con, depo, gun, o, k=kys.K())
        kisiler[o] = c[n % 2].number_input(ym.OGUNLER[o], min_value=0, max_value=ym.EN_COK_PORSIYON, value=int(v["kisi"]), step=1, key=f"ymp_k|{o}|{gun}" + kys.G(),
                                           help="Hazır gelen sayı öneridir (yemekli öğrenci + personel); o gün farklıysa düzeltin." if v["kaynak"] == "oneri" else None)
    ekler, md = [], {}
    with st.expander("Ek kalem (irsaliyede un, yağ gibi ek malzeme yazıyorsa)"):
        st.caption("Ad ve miktar yazılır; fiyat yoktur. Ay sonunda faturadaki “ekstra” satırların yanında listelenir.")
        for n in range(3):
            c = st.columns([3, 2])
            ekler.append({"ad": c[0].text_input(f"Ek kalem {n + 1}", key=f"ymp_ek_ad|{n}" + kys.G(), max_chars=80),
                          "miktar": SAYI(_miktar(c[1], "Miktar", None, md, key=f"ymp_ek_m|{n}" + kys.G()) or 0)})
    foto = _foto_kutusu("ymp_foto")
    if st.button("İrsaliyeyi kaydet", type="primary", key="ymp_kaydet" + kys.G(), disabled=foto is None or bool(md.get("hata"))):
        tamam, _ = kys.dene(ym.porsiyon_kaydet, con, kys.K(), depo, gun, no, por, [e for e in ekler if e["ad"].strip()], kisiler, None, foto)
        if tamam:
            st.session_state["kayit_ileti"] = f"{TR(gun.isoformat())} irsaliyesi kaydedildi – {_depo_adi(con, depo)}: " + ", ".join(
                f"{arayuz.miktar_metni(v)} {ym.PORSIYON_TURLERI[b]}" for b, v in por.items() if v) + "."
            kys.yenile()


def _porsiyon_ay(con, ana, sirket, depo):
    bugun = date.today()
    aylar = [f"{bugun.year - (bugun.month - n <= 0)}-{(bugun.month - n - 1) % 12 + 1:02d}" for n in range(14)]
    ay = kys.ay_kutusu("ymp_ay", aylar)
    muh = _izin("yemekhane_muhasebe")
    if muh:
        with st.expander("Yemek şirketinin faturası (bu aya bağla / bağı kaldır)"):
            aday = ym.porsiyon_fatura_adaylari(con, kys.K(), ana, sirket, ay)
            if not aday:
                st.info("Bu ay ve izleyen ay tarihli, satırlarında öğün adı geçen fatura bulunamadı. Fatura önce “Fatura yükle”den yüklenmiş olmalı.")
            for x in aday:
                c = st.columns([5, 2])
                c[0].text(f"{x['fatura_no']} · {TR(x['tarih'])} · {x['firma']} · {TL(x['tutar'])} TL")
                if x["depo_id"] == depo and x["ay"] == ay:
                    if c[1].button("Bağı kaldır", key=f"ymp_birak|{x['uuid']}" + kys.G()):
                        if kys.dene(ym.porsiyon_fatura_birak, con, kys.K(), x["uuid"])[0]:
                            st.session_state["kayit_ileti"] = "Faturanın ay bağı kaldırıldı."
                            kys.yenile()
                elif x["ay"]:
                    c[1].caption(f"{AY_YAZ(x['ay'])} ayına bağlı")
                elif c[1].button("Bu aya bağla", key=f"ymp_sec|{x['uuid']}" + kys.G()):
                    if kys.dene(ym.porsiyon_fatura_sec, con, kys.K(), ana, depo, ay, x["uuid"])[0]:
                        st.session_state["kayit_ileti"] = f"{x['fatura_no']} numaralı fatura {AY_YAZ(ay)} ayına bağlandı."
                        kys.yenile()
    o = ym.porsiyon_karsilastir(con, kys.K(), ana, depo, ay)
    if o["sorulacak"]:
        st.warning(f"Faturadaki {len(o['sorulacak'])} satırın hangi öğün olduğu anlaşılamadı; karşılaştırmaya girmedi."
                   + (" Aşağıdan bir kez seçin, sonraki aylarda hatırlanır." if muh else " Muhasebe bir kez seçer, sonra hatırlanır."))
        if muh:
            for x in o["sorulacak"]:
                c = st.columns([4, 3, 1])
                c[0].text(f"{x['ad']}" + (f" · {TL(x['tutar'])} TL" if x["tutar"] is not None else ""))
                tur = c[1].selectbox("Öğün türü", list(ym.FATURA_TURLERI), format_func=ym.FATURA_TURLERI.get, key=f"ymp_tur|{x['uuid']}|{x['sira']}" + kys.G(),
                                     label_visibility="collapsed")
                if c[2].button("Kaydet", key=f"ymp_tur_k|{x['uuid']}|{x['sira']}" + kys.G()):
                    if kys.dene(ym.porsiyon_esleme_kaydet, con, kys.K(), sirket, x["vkn"], x["ad"], tur)[0]:
                        kys.yenile()
    if not o["faturalar"] and not o["irsaliye_gun"]:
        st.info("Bu aya girilmiş günlük irsaliye ve bağlanmış fatura yok.")
        return
    st.caption(f"{AY_YAZ(ay)}: {o['irsaliye_gun']} günün irsaliyesi girilmiş; "
               + (", ".join(f"{x['fatura_no']} ({TR(x['tarih'])})" for x in o["faturalar"]) + " numaralı fatura bağlı." if o["faturalar"] else "fatura henüz bağlanmamış.")
               + (f" {o['eksik']} bağlı fatura analizde bulunamadı (silinmiş olabilir)." if o["eksik"] else ""))
    s = o["satirlar"]
    isaret = lambda v: None if v is None else int(v)
    tablo = {"Öğün": [x["ad"] for x in s], "Okulun kişi sayısı": [isaret(x["kisi"]) for x in s], "İrsaliye porsiyonu": [x["irsaliye"] for x in s],
             "İrsaliye − kişi": [isaret(x["fark_kisi"]) for x in s], "Fatura porsiyonu": [isaret(x["fatura"]) for x in s],
             "Fatura − irsaliye": [isaret(x["fark_fatura"]) for x in s]}
    para = []
    if o["fiyatli"]:
        tl = lambda v: None if v is None else v / 100
        tablo.update({"Birim fiyat": [tl(x["birim_fiyat"]) for x in s], "Önceki fiyat": [tl(x["onceki_fiyat"]) for x in s],
                      "Değişim %": [x["fiyat_degisim"] for x in s], "Fatura tutarı": [tl(x["tutar"]) for x in s], "Farkın tutarı": [tl(x["fark_tutar"]) for x in s]})
        para = ["Birim fiyat", "Önceki fiyat", "Fatura tutarı", "Farkın tutarı"]
    st.dataframe(pd.DataFrame(tablo), hide_index=True, width="stretch",
                 column_config={**{a: kys.para() for a in para}, "Değişim %": st.column_config.NumberColumn(format="%.1f")})
    st.caption("Tutarlar KDV hariçtir." + (f" Önceki fiyat: {AY_YAZ(o['onceki_ay'])}." if o["onceki_ay"] and o["fiyatli"] else ""),
               help="**Fatura − irsaliye:** artıysa yemek şirketi, bıraktığı irsaliyelerin toplamından fazla porsiyon faturalamış. **İrsaliye − kişi:** "
                    "yalnız hem irsaliyesi hem kişi sayısı girilen günlerden hesaplanır; artıysa okulun saydığından fazla porsiyon gelmiş.")
    if o["ekstra"] or o["ekler"]:
        st.subheader("Ekstra kalemler")
        st.caption("Faturada porsiyonu yazmayan “ekstra” satırları program doğrulayamaz; siz incelersiniz."
                   + (f" Ekstra satırların toplamı **{TL(o['ekstra_toplam'])} TL** – faturanın %{str(o['ekstra_pay']).replace('.', ',')}'i."
                      if o["fiyatli"] and o["ekstra"] else ""),
                   help="Ekstra satırlar, günlük irsaliyelere yazdığınız ek kalemlerle yan yana gösterilir.")
        c = st.columns(2)
        with c[0]:
            st.markdown("**Faturadaki ekstra satırlar**")
            if o["ekstra"]:
                e = {"Fatura": [x["fatura_no"] for x in o["ekstra"]], "Satır": [x["ad"] for x in o["ekstra"]]}
                if o["fiyatli"]:
                    e["Tutar"] = [x["tutar"] / 100 for x in o["ekstra"]]
                st.dataframe(pd.DataFrame(e), hide_index=True, width="stretch", column_config={"Tutar": kys.para()})
            else:
                st.caption("Yok.")
        with c[1]:
            st.markdown("**İrsaliyelerdeki ek kalemler**")
            if o["ekler"]:
                st.dataframe(pd.DataFrame({"Gün": [TR(x["tarih"]) for x in o["ekler"]], "İrsaliye": [x["belge_no"] for x in o["ekler"]],
                                           "Ek kalem": [x["ad"] for x in o["ekler"]], "Miktar": [ym.miktar_yaz(x["miktar"]) for x in o["ekler"]]}),
                             hide_index=True, width="stretch")
            else:
                st.caption("Yok.")
    if o["gunler"]:
        with st.expander("Gün gün: kişi sayısı ve irsaliye"):
            g = {"Gün": [TR(x["tarih"]) for x in o["gunler"]]}
            for t in o["turler"]:
                if t in ym.MENU_BOLUMLERI:
                    g[f"{ym.PORSIYON_TURLERI[t]} kişi"] = [x[t][0] for x in o["gunler"]]
                g[f"{ym.PORSIYON_TURLERI[t]} irsaliye"] = [x[t][1] for x in o["gunler"]]
            st.dataframe(pd.DataFrame(g), hide_index=True, width="stretch")


def _porsiyon_gecmis(con, depo):
    bugun = date.today()
    c = st.columns(2)
    bas = c[0].date_input("Başlangıç", value=bugun.replace(day=1), format="DD.MM.YYYY", key="ymp_g_bas")
    bit = c[1].date_input("Bitiş", value=bugun, format="DD.MM.YYYY", key="ymp_g_bit")
    b = ym.porsiyon_belgeleri(con, kys.K(), depo, bas, bit, iptal=True) if bas <= bit else []
    if not b:
        st.info("Bu aralıkta günlük irsaliye yok.")
        return
    st.dataframe(pd.DataFrame({"Gün": [TR(x["tarih"]) for x in b], "İrsaliye no": [x["belge_no"] for x in b], "Porsiyon": [_porsiyon_ozeti(x) for x in b],
                               "Fotoğraf": [x["gorsel"] or None for x in b], "Durum": ["İptal – " + (x["iptal_neden"] or "") if x["durum"] == "iptal" else "" for x in b],
                               "Giren": [x["kullanici"] for x in b]}), hide_index=True, width="stretch")
    ad = {x["id"]: f"{TR(x['tarih'])} · {x['belge_no'] or 'numarasız'} · {_porsiyon_ozeti(x)}" for x in b}
    sec = st.selectbox("İrsaliye", list(ad), format_func=ad.get, key="ymp_g_sec")
    x = next(y for y in b if y["id"] == sec)
    if x["ekler"]:
        st.caption("Ek kalemler: " + ", ".join(f"{e['ad']} {ym.miktar_yaz(e['miktar'])}" for e in x["ekler"]) + ".")
    if x["gorsel"]:
        with st.expander(f"Fotoğraf ({x['gorsel']})"):
            for g in ym.porsiyon_gorselleri(con, kys.K(), sec):
                st.image(g, width="stretch")
    if x["durum"] == "gecerli" and _izin("yemekhane_yaz"):
        with st.expander("Bu irsaliyeyi iptal et"):
            neden = st.text_input("İptal nedeni", key=f"ymp_ip_n|{sec}" + kys.G(), max_chars=120)
            if st.button("İptal et", key=f"ymp_ip|{sec}" + kys.G(), disabled=not neden.strip()):
                if kys.dene(ym.porsiyon_iptal, con, kys.K(), sec, neden)[0]:
                    st.session_state["kayit_ileti"] = "İrsaliye iptal edildi; doğrusunu “Günlük irsaliye”den yeniden girebilirsiniz."
                    kys.yenile()


def irsaliyeleri_kaydet_yuklemede(sonuc, okunan, kullanici):
    import sqlite3
    if not (kullanici and kv.izin(kullanici, "yemekhane_yaz")):
        return
    kcon = kv.baglan()
    try:
        sonuc["irsaliye_sonuc"] = ym.irsaliyeleri_kaydet(kcon, kullanici, okunan)
    except (kv.Yetkisiz, ValueError, sqlite3.Error) as e:
        sonuc["irsaliye_hata"] = vt.hata_metni(e)[:200]
    finally:
        kcon.close()


def irsaliye_iletisi(sonuc):
    _irs = sonuc.get("irsaliye_sonuc")
    if _irs:
        st.info(f"Dosyaların arasında {sonuc['irsaliye']} e-İrsaliye vardı: {_irs['yeni']} yeni belge **Yemekhane › Mal kabul**'de onay bekliyor"
                + (f", {_irs['mukerrer']} belge zaten kayıtlıydı" if _irs["mukerrer"] else "")
                + (f", {_irs['sirketsiz']} belgenin alıcısı tanımlı şirketlerden biri değil (alınmadı)" if _irs["sirketsiz"] else "")
                + ". İrsaliye fatura değildir; gider analizine girmez. Şoför adı ve kimlik numarası okunmaz.")
    else:
        st.info(f"Dosyaların arasında {sonuc['irsaliye']} e-İrsaliye vardı; " + (f"kaydedilemedi: {sonuc['irsaliye_hata']}" if sonuc.get("irsaliye_hata") else
                "kaydedilmedi (yemekhane bölümü kullanıcı girişiyle ve Aşçı / Muhasebe / Yönetici yetkisiyle çalışır). İrsaliye fatura değildir."))
