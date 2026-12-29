# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import arayuz
import egitim as eg
import kayit_sayfalar as kys
import kayit_vt as kv

TR = lambda t: f"{str(t)[8:10]}.{str(t)[5:7]}.{str(t)[:4]}" if t else "–"


def _yaz():
    return kv.izin(kys.K(), "egitim_yaz")


def _sube_sec(con, anahtar):
    kisit = kys.SUBELER(con)
    s = [r for r in con.execute("SELECT s.id, s.ad, COALESCE(s.okul_adi, s.ad) AS okul FROM subeler s WHERE s.aktif = 1 ORDER BY s.ad").fetchall()
         if kisit is None or r["id"] in kisit]
    if not s:
        st.info(kys.ayara_yonlendir("Henüz şube (okul) tanımlanmadı. Kayıt ayarları › Kurum sekmesinden şirket ve şube ekleyin."))
        return None
    if len(s) == 1:
        st.caption(f"Okul: **{s[0]['okul']}**")
        return s[0]["id"]
    return st.selectbox("Okul / şube", [x["id"] for x in s], format_func=lambda i: next(x["okul"] for x in s if x["id"] == i), key=anahtar)


def _yer_adi(con, sube, gun, saat):
    return f"{eg.GUNLER[int(gun)]} {int(saat) + 1}. saat"


def sayfa_program(ana, surum, durum, f):
    st.title("Ders Programı")
    con = kv.baglan()
    try:
        kys.ileti()
        sube = _sube_sec(con, "eg_sube")
        if not sube:
            return
        if not _yaz():
            st.caption("Bu bölümü yalnız görüntüleyebilirsiniz; tanım, atama ve planlama Müdür yardımcısı ya da Yönetici içindir.")
        t = kys.sekmeler(["Tanımlar", "Kısıtlamalar", "Ders atamaları", "Planlama", "Programlar ve çıktılar", "Nöbet çizelgesi"], "sk_egprog")
        with t[0]:
            _tanimlar(con, sube)
        with t[1]:
            _kisitlar(con, sube)
        with t[2]:
            _atamalar(con, sube)
        with t[3]:
            _planlama(con, sube)
        with t[4]:
            _ciktilar(con, sube)
        with t[5]:
            _nobet(con, sube)
    finally:
        con.close()


def _tanimlar(con, sube):
    tur = st.radio("Tanım", ["ogretmen", "ders", "sinif", "derslik", "zil"], horizontal=True, key="eg_tanim", label_visibility="collapsed",
                   format_func={"ogretmen": "Öğretmenler", "ders": "Dersler", "sinif": "Sınıflar", "derslik": "Derslikler", "zil": "Zil saatleri"}.get)
    if tur == "zil":
        return _zil(con, sube)
    df = eg.liste(con, sube, tur)
    ucret = kv.izin(kys.K(), "egitim_ucret")
    if tur == "ogretmen":
        g = pd.DataFrame({"id": df["id"], "Ad Soyad": df["ad"], "Branş": df["brans"], "Görev": df["gorev"],
                          "Tür": df["tur"].map(eg.OGRETMEN_TURLERI), "Maaş karşılığı saat": df["maas_saat"], "Ücretli ders saati": df["ucretli_saat"],
                          "Giriş": pd.to_datetime(df["giris"], errors="coerce").dt.date, "Çıkış": pd.to_datetime(df["cikis"], errors="coerce").dt.date,
                          "Programdaki kısa ad": df["kisa"]})
        if ucret:
            g.insert(7, "Ek ders saat ücreti (TL)", df["ek_ders_ucret"] / 100)
        if df["cinsiyet"].notna().any() or eg.liste(con, sube, "sinif")["cinsiyet"].notna().any():
            g.insert(3, "Hanım / Bey", df["cinsiyet"].map(eg.OGRETMEN_CINSIYET).fillna(""))
        ayar = {"id": None, "Ad Soyad": st.column_config.TextColumn(max_chars=80, default=""),
                "Hanım / Bey": st.column_config.SelectboxColumn(options=["", *eg.OGRETMEN_CINSIYET.values()], default="",
                                                                help="Kız / erkek şubeleri ayrı olan kurum için. “Kontrol Et”, kız şubesine Bey, erkek "
                                                                     "şubesine Hanım öğretmen yazılmışsa uyarır (engellemez). Boş bırakılabilir."),
                "Tür": st.column_config.SelectboxColumn(options=list(eg.OGRETMEN_TURLERI.values()), default="Kadrolu", required=True),
                "Maaş karşılığı saat": st.column_config.NumberColumn(min_value=0, max_value=40, step=1, default=20, format="%d",
                                                                     help="Aylık ücret karşılığı okutulan haftalık saat (öğretmen 20, yönetici 6; ders ücretlide 0)."),
                "Ücretli ders saati": st.column_config.NumberColumn(min_value=0, max_value=40, step=1, default=20, format="%d",
                                                                    help="Aylık karşılığının üstünde, saat başı ücretle okutulabilecek en çok haftalık saat."),
                "Giriş": st.column_config.DateColumn(format="DD.MM.YYYY"), "Çıkış": st.column_config.DateColumn(format="DD.MM.YYYY"),
                "Ek ders saat ücreti (TL)": {"label": "Ek ders saat ücreti (TL)"},
                "Programdaki kısa ad": st.column_config.TextColumn(max_chars=14, help="Boş bırakılırsa addan üretilir (A.Örnek).")}
        st.caption("Ayrılan öğretmeni silmeyin, **Çıkış** tarihini yazın (geçmiş puantaj korunur)."
                   + ("" if ucret else " Ek ders saat ücretini Muhasebe / Yönetici görür ve yazar."),
                   help="Öğretmenin tam adı yalnız bu bölümde tutulur; kimlik numarası yazılmaz.")
        with st.expander("Kişisel veri: çalışan aydınlatma metni ve ayrılan öğretmenin adının silinmesi"):
            st.markdown("Öğretmenlerin adı, ders programı, yokluk türü ve puantajı **kişisel veridir**. İlk kayıttan önce çalışan aydınlatma metnini "
                        "öğretmenlere imza karşılığı verin. Aşağıdaki metin taslaktır; hukukçunuza onaylatın.")
            kys.belge_dugmeleri(eg.calisan_aydinlatma_bloklari(con, sube), "calisan_aydinlatma_metni", f"eg_aydinlatma|{sube}", onizle=False)
            if kv.izin(kys.K(), "yonetim"):
                hepsi = eg.liste(con, sube, "ogretmen", hepsi=True)
                ayrilan = hepsi[hepsi["cikis"].notna() & (hepsi["cikis"].astype(str) < date.today().isoformat()) & ~hepsi["ad"].str.startswith("Ayrılan öğretmen #")]
                if not ayrilan.empty:
                    st.caption("Saklama süresi dolan öğretmenin adı silinebilir. Geri alınamaz.",
                               help=f"Süre: çıkıştan {kv.ayar_sayi(con, 'ogretmen_saklama_yil', 10):g} yıl sonra (puantaj ücretin dayanağıdır). Ders, yokluk "
                                    "ve puantaj saatleri kalır.")
                    c1, c2 = st.columns([3, 1])
                    kim = c1.selectbox("Adı silinecek öğretmen", [None] + list(ayrilan["id"]), key="eg_anon" + kys.G(),
                                       format_func=lambda i: "– seçin –" if i is None else f"{ayrilan.set_index('id').loc[i, 'ad']} (çıkış {TR(ayrilan.set_index('id').loc[i, 'cikis'])})")
                    c2.write("")
                    if kim and c2.button("Adı sil", key="eg_anon_dugme"):
                        if kys.dene(eg.ogretmen_anonimlestir, con, kys.K(), sube, int(kim), basari="Öğretmenin adı silindi.")[0]:
                            kys.yenile()
    elif tur == "ders":
        g = pd.DataFrame({"id": df["id"], "Ders": df["ad"], "Kısaltma": df["kisa"], "Branş": df["brans"]})
        ayar = {"id": None, "Ders": st.column_config.TextColumn(default=""), "Kısaltma": st.column_config.TextColumn(max_chars=8),
                "Branş": st.column_config.TextColumn(help="Öğretmen seçerken branşa göre süzmek ve ikame adayı önermek için.")}
    elif tur == "sinif":
        g = pd.DataFrame({"id": df["id"], "Sınıf / şube": df["ad"], "Kademe": df["kademe"]})
        ayar = {"id": None, "Sınıf / şube": st.column_config.TextColumn(default="", help="Örn. 1-A, 5-B"),
                "Kademe": st.column_config.TextColumn(help="Örn. İlkokul, Ortaokul (listelerde süzmek için)."),
                "Öğrenciler": st.column_config.SelectboxColumn(options=["", *eg.SINIF_CINSIYET.values()], default="",
                                                               help="Kız şubesi / erkek şubesi. Karma sınıfta boş bırakın.")}
        cins_var = bool(df["cinsiyet"].notna().any())
        if _yaz():
            cins_var = st.checkbox("Kız ve erkek öğrenciler ayrı şubelerde (5-A kız, 5-B erkek gibi)", value=cins_var, key=f"eg_cins|{sube}",
                                   disabled=cins_var, help="İşaretlenince tabloya “Öğrenciler” sütunu, Öğretmenler tablosuna “Hanım / Bey” sütunu gelir. "
                                                           "“Kontrol Et”, kız şubesine Bey, erkek şubesine Hanım öğretmen yazılmışsa uyarır; planlamayı engellemez.")
        if cins_var:
            g["Öğrenciler"] = df["cinsiyet"].map(eg.SINIF_CINSIYET).fillna("")
    else:
        g = pd.DataFrame({"id": df["id"], "Derslik": df["ad"]})
        ayar = {"id": None, "Derslik": st.column_config.TextColumn(default="", help="Yalnız paylaşılan yerleri yazın (spor salonu, laboratuvar, müzik odası).")}
    if not _yaz():
        st.dataframe(g.drop(columns=["id"]), hide_index=True, width="stretch")
        return
    import dosya_aktar as da
    import dosya_aktar_ekran as dae
    sutunlar, zorunlu, ornekler = eg.AKTARIM[tur]
    if tur == "ogretmen" and not ucret:
        ornekler = [o[:6] + o[7:] for o in ornekler]
        sutunlar = [s_ for s_ in sutunlar if s_ != "Ek ders saat ücreti (TL)"]
    bekleyen = dae.bolum(f"egitim_{tur}", sutunlar, zorunlu, ornekler, lambda df: eg.tanim_ice_aktar(con, kys.K(), sube, tur, df), con=con)
    metin_sutunlari = [c_ for c_ in g.columns if c_ != "id" and g[c_].dtype == object and c_ not in ("Giriş", "Çıkış")]
    g[metin_sutunlari] = g[metin_sutunlari].fillna("")
    for c_ in ("Branş", "Görev", "Kısaltma", "Kademe", "Programdaki kısa ad"):
        if c_ in g.columns and c_ not in ayar:
            ayar[c_] = st.column_config.TextColumn(default="")
    tutar_s = ["Ek ders saat ücreti (TL)"] if "Ek ders saat ücreti (TL)" in g.columns else []
    dz, tutar_hata = arayuz.tutar_duzenle(g, tutar_s, num_rows="dynamic", hide_index=True, width="stretch", column_config=ayar,
                                          key=f"eg_tablo|{sube}|{tur}" + kys.G())
    st.caption("Satır eklemek için tablonun altındaki boş satıra yazın; silmek için satırı seçip Delete tuşuna basın. Değişiklikler **Kaydet**'e basınca işlenir.")
    maas_gecerli = None
    if tur == "ogretmen" and (ucret or kv.izin(kys.K(), "yonetim")) and not df.empty:
        maas_gecerli = st.date_input("Maaş karşılığı saat değişikliği hangi tarihten geçerli?", date.today(), format="DD.MM.YYYY", key="eg_maas_gecerli" + kys.G(),
                                     help="Yalnız kayıtlı bir öğretmenin maaş karşılığı saatini değiştirdiğinizde kullanılır. Bu tarihten önceki haftaların ek dersi "
                                          "eski saatle kalır; hafta içine denk gelen değişiklik izleyen Pazartesi başlar. Puantajı kesinleştirilmiş aya denk gelen "
                                          "tarih kabul edilmez.")
    if st.button("Kaydet", type="primary", key=f"eg_kaydet|{tur}", disabled=bool(tutar_hata)):
        ters = {v: k for k, v in eg.OGRETMEN_TURLERI.items()}
        satirlar = []
        for r in dz.to_dict("records"):
            if tur == "ogretmen":
                satirlar.append({"id": r.get("id"), "ad": r.get("Ad Soyad"), "brans": r.get("Branş"), "gorev": r.get("Görev"), "tur": ters.get(r.get("Tür"), "kadrolu"),
                                 "maas_saat": r.get("Maaş karşılığı saat"), "ucretli_saat": r.get("Ücretli ders saati"),
                                 "ek_ders_ucret": r.get("Ek ders saat ücreti (TL)") if ucret and not pd.isna(r.get("Ek ders saat ücreti (TL)")) else None,
                                 "giris": r.get("Giriş"), "cikis": r.get("Çıkış"), "kisa": r.get("Programdaki kısa ad"),
                                 **({"cinsiyet": r.get("Hanım / Bey")} if "Hanım / Bey" in dz.columns else {})})
            elif tur == "ders":
                satirlar.append({"id": r.get("id"), "ad": r.get("Ders"), "kisa": r.get("Kısaltma"), "brans": r.get("Branş")})
            elif tur == "sinif":
                satirlar.append({"id": r.get("id"), "ad": r.get("Sınıf / şube"), "kademe": r.get("Kademe"),
                                 **({"cinsiyet": r.get("Öğrenciler")} if "Öğrenciler" in dz.columns else {})})
            else:
                satirlar.append({"id": r.get("id"), "ad": r.get("Derslik")})
        for s in satirlar:
            for a, v in list(s.items()):
                if v is not None and not isinstance(v, (str, date)) and pd.isna(v):
                    s[a] = None
        tamam, sonuc = kys.dene(eg.toplu_kaydet, con, kys.K(), sube, tur, satirlar, maas_gecerli)
        if tamam and bekleyen and not any(sonuc):
            st.warning("Tabloda değişiklik yok. Yüklediğiniz dosya henüz kaydedilmedi: yukarıdaki “Excel / CSV dosyasından içe aktar” "
                           "bölümünde **satırı içe aktar ve kaydet** düğmesine basın.")
        elif tamam:
            st.session_state["kayit_ileti"] = (f"Kaydedildi: {sonuc[0]} eklendi, {sonuc[1]} değişti, {sonuc[2]} silindi." if any(sonuc) else
                                               "Tabloda değişiklik yok; listedeki kayıtların hepsi zaten kayıtlı.") \
                + "".join(f" {n}" for n in getattr(sonuc, "notlar", ()))
            kys.yenile()


def _zil(con, sube):
    cz, gun = eg.zil_cizelgeleri(con, sube), eg.gun_sayisi(con, sube)
    cok = len(cz) > 1
    secili = cz[0]
    if cok:
        st.caption("Bu şubede birden çok zil çizelgesi var; her sınıf bir çizelgeye bağlıdır.",
                   help="Ders programı, çakışma denetimi ve çıktılar sınıfın kendi saatleriyle çalışır.")
        cid = st.radio("Zil çizelgesi", [c["id"] for c in cz], format_func={c["id"]: c["ad"] for c in cz}.get, horizontal=True, key="eg_zil_sec")
        secili = next(c for c in cz if c["id"] == cid)
    zl = secili["saatler"]
    g = pd.DataFrame({"Ders saati": [f"{i + 1}." for i in range(len(zl))], "Başlangıç": [a for a, _ in zl], "Bitiş": [b for _, b in zl]})
    if not _yaz():
        st.dataframe(g, hide_index=True)
        return
    st.caption("Günün ders saatleri sırasıyla. Satır ekleyip silerek günlük ders sayısını değiştirirsiniz (varsayılan 8).")
    c1, c2 = st.columns([1, 2])
    gun_y = c1.number_input("Haftada ders yapılan gün", 1, 7, gun, key="eg_zil_gun" + kys.G(),
                            help="5: Pazartesi–Cuma, 6: Cumartesi dahil." + (" Bütün çizelgeler için ortaktır." if cok else ""))
    ad_y = c1.text_input("Çizelgenin adı", secili["ad"], max_chars=40, key=f"eg_zil_ad|{secili['id']}" + kys.G()) if cok else None
    dz = c2.data_editor(g[["Başlangıç", "Bitiş"]], num_rows="dynamic", hide_index=True, key=f"eg_zil|{sube}|{secili['id']}" + kys.G(),
                        column_config={"Başlangıç": st.column_config.TextColumn(default="", help="08:30 biçiminde"),
                                       "Bitiş": st.column_config.TextColumn(default="")})
    if st.button("Zil saatlerini kaydet", type="primary", key="eg_zil_kaydet"):
        satirlar = [(r["Başlangıç"], r["Bitiş"]) for r in dz.to_dict("records") if str(r.get("Başlangıç") or "").strip() or str(r.get("Bitiş") or "").strip()]
        if kys.dene(eg.zil_kaydet, con, kys.K(), sube, satirlar, gun_y, secili["id"], ad_y, basari="Zil saatleri kaydedildi.")[0]:
            kys.yenile()
    if cok:
        st.divider()
        st.markdown("**Sınıfların zil çizelgesi**")
        sin, szil, adlar = eg.liste(con, sube, "sinif"), eg.sinif_zilleri(con, sube), {c["id"]: c["ad"] for c in cz}
        if sin.empty:
            st.info("Önce “Sınıflar” sekmesinden sınıfları girin.")
        else:
            tablo = pd.DataFrame({"Sınıf": sin["ad"].tolist(), "Zil çizelgesi": [adlar[szil.get(int(i), 0)] for i in sin["id"]]})
            sd = st.data_editor(tablo, hide_index=True, key=f"eg_zil_sinif|{sube}" + kys.G(), disabled=["Sınıf"],
                                column_config={"Zil çizelgesi": st.column_config.SelectboxColumn(options=list(adlar.values()))})
            if st.button("Sınıfların çizelgesini kaydet", key="eg_zil_sinif_kaydet"):
                no = {a: i for i, a in adlar.items()}
                baglar = {int(i): no.get(z, 0) for i, z in zip(sin["id"], sd["Zil çizelgesi"].tolist())}
                tamam, uymayan = kys.dene(eg.sinif_zil_yaz, con, kys.K(), sube, baglar, basari="Sınıfların zil çizelgesi kaydedildi.")
                if tamam:
                    if uymayan:
                        st.session_state["kayit_ileti"] = ("!Kaydedildi, ancak taslak programda yerleşmiş dersler yeni saatlerle çakışıyor: "
                                                           + " ".join(uymayan[:3]) + (f" (toplam {len(uymayan)} ders)" if len(uymayan) > 3 else ""))
                    kys.yenile()
        if secili["id"] and st.button(f"“{secili['ad']}” çizelgesini sil", key=f"eg_zil_sil|{secili['id']}"):
            if kys.dene(eg.zil_cizelge_sil, con, kys.K(), sube, secili["id"], basari="Zil çizelgesi silindi.")[0]:
                kys.yenile()
    with st.expander("Kademelerin ders saatleri ayrı mı? Ek zil çizelgesi ekleyin"):
        st.caption("Teneffüsleri ayrı saatlerde olan kademeler (ör. ilkokul ve ortaokul) için ayrı çizelge tanımlanır.",
                   help="Yeni çizelge bu şubenin genel saatleriyle açılır; sonra saatlerini düzeltip sınıfları ona bağlarsınız. Ders saatleri aynı olan "
                        "kurumun buna ihtiyacı yoktur.")
        yeni_ad = st.text_input("Yeni çizelgenin adı", "", max_chars=40, key="eg_zil_yeni_ad" + kys.G(), placeholder="örn. Ortaokul")
        if st.button("Ek çizelge aç", key="eg_zil_yeni"):
            if kys.dene(eg.zil_cizelge_ekle, con, kys.K(), sube, yeni_ad, basari="Zil çizelgesi eklendi; saatlerini düzenleyip sınıfları bağlayın.")[0]:
                kys.yenile()


def _kisitlar(con, sube):
    G, S = eg.gun_sayisi(con, sube), eg.saat_sayisi(con, sube, 0)
    tur = st.radio("Kısıt", ["ogretmen", "sinif"], horizontal=True, key="eg_kisit_tur", label_visibility="collapsed",
                   format_func={"ogretmen": "Öğretmen", "sinif": "Sınıf"}.get)
    df = eg.liste(con, sube, tur)
    cz = eg.zil_cizelgeleri(con, sube)
    if df.empty:
        kys.bos_durum("Önce " + ("öğretmenleri" if tur == "ogretmen" else "sınıfları") + " girin.", "Tanımlara git", "egprog", "Tanımlar",
                      izin="egitim_yaz", anahtar=f"bos_eg_kisit|{tur}")
    else:
        c1, c2 = st.columns([2, 1])
        hid = c1.selectbox("Öğretmen" if tur == "ogretmen" else "Sınıf", list(df["id"]), format_func=df.set_index("id")["ad"].get, key=f"eg_kisit_hedef|{tur}")
        zno = eg.sinif_zilleri(con, sube).get(int(hid), 0) if tur == "sinif" else 0
        S = eg.saat_sayisi(con, sube, zno)
        if len(cz) > 1:
            zad = next(c["ad"] for c in cz if c["id"] == zno)
            st.caption(f"Ders saatleri “{zad}” çizelgesine göredir." + (" Öğretmenin başka çizelgedeki sınıflarında, bu saatlerle üst üste gelen "
                                                                        "ders saatleri de kapalı sayılır." if tur == "ogretmen" else ""))
        mevcut_max = df.set_index("id").loc[hid, "gunluk_max"]
        gm = c2.number_input("Günlük en çok ders saati (0: sınır yok)", 0, S, 0 if pd.isna(mevcut_max) else int(mevcut_max), key=f"eg_kisit_max|{tur}|{hid}" + kys.G())
        kapali = eg.kapali_oku(con, sube, tur, hid)
        tablo = pd.DataFrame({eg.GUNLER[g]: [(g, s) not in kapali for s in range(S)] for g in range(G)}, index=[f"{s + 1}. saat" for s in range(S)])
        st.caption("İşaretli saatlere ders konabilir. Öğretmenin gelmediği gün ya da saatlerin işaretini kaldırın.")
        dz = st.data_editor(tablo, key=f"eg_kisit_tablo|{tur}|{hid}" + kys.G(), disabled=not _yaz())
        if _yaz() and st.button("Kısıtı kaydet", type="primary", key="eg_kisit_kaydet"):
            yeni = {(g, s) for g in range(G) for s in range(S) if not bool(dz.iloc[s, g])}
            tamam, uymayan = kys.dene(eg.kapali_yaz, con, kys.K(), sube, tur, int(hid), yeni, gm or None, basari="Kısıt kaydedildi.")
            if tamam:
                if uymayan:
                    st.session_state["kayit_ileti"] = ("!Kısıt kaydedildi, ancak taslak programda yerleşmiş dersler bu kısıta uymuyor: "
                                                       + " ".join(uymayan[:3]) + (f" (toplam {len(uymayan)} ders)" if len(uymayan) > 3 else ""))
                kys.yenile()
    st.divider()
    st.markdown("**Zümre / bölüm ortak saati**")
    st.caption("Seçilen branşın bütün öğretmenlerine o saatte ders konmaz (zümre toplantısı).")
    z = eg.zumre_listesi(con, sube)
    if not z.empty:
        st.dataframe(pd.DataFrame({"Branş": z["brans"], "Gün": z["gun"].map(lambda g: eg.GUNLER[g]), "Saat": z["saat"] + 1}), hide_index=True)
    if _yaz():
        branslar = sorted({b for b in eg.liste(con, sube, "ogretmen")["brans"].dropna() if b})
        if branslar:
            c = st.columns([2, 1.5, 1, 1])
            b = c[0].selectbox("Branş", branslar, key="eg_zumre_b")
            g = c[1].selectbox("Gün", range(G), format_func=lambda i: eg.GUNLER[i], key="eg_zumre_g")
            s = c[2].selectbox("Saat", range(S), format_func=lambda i: f"{i + 1}.", key="eg_zumre_s")
            c[3].write("")
            if c[3].button("Ekle", key="eg_zumre_ekle"):
                tamam, uymayan = kys.dene(eg.zumre_ekle, con, kys.K(), sube, b, g, s, basari="Zümre saati eklendi.")
                if tamam:
                    if uymayan:
                        st.session_state["kayit_ileti"] = ("!Zümre saati eklendi, ancak taslak programda yerleşmiş dersler bu saate denk geliyor: "
                                                           + " ".join(uymayan[:3]) + (f" (toplam {len(uymayan)} ders)" if len(uymayan) > 3 else ""))
                    kys.yenile()
        if not z.empty:
            sil = st.selectbox("Kaldırılacak zümre saati", [None] + list(z["id"]), key="eg_zumre_sil" + kys.G(),
                               format_func=lambda i: "–" if i is None else "{brans} · {gun} {saat}. saat".format(
                                   brans=z.set_index("id").loc[i, "brans"], gun=eg.GUNLER[z.set_index("id").loc[i, "gun"]], saat=z.set_index("id").loc[i, "saat"] + 1))
            if sil and st.button("Kaldır", key="eg_zumre_kaldir"):
                if kys.dene(eg.zumre_sil, con, kys.K(), sube, int(sil), basari="Zümre saati kaldırıldı.")[0]:
                    kys.yenile()


def _atamalar(con, sube):
    dersler, ogr, sin, dl = (eg.liste(con, sube, x) for x in ("ders", "ogretmen", "sinif", "derslik"))
    if dersler.empty or ogr.empty or sin.empty:
        kys.bos_durum("Ders ataması için önce dersleri, öğretmenleri ve sınıfları girin.", "Tanımlara git", "egprog", "Tanımlar",
                      izin="egitim_yaz", anahtar="bos_eg_atama")
        return
    at = eg.atamalar(con, sube)
    if _yaz():
        import dosya_aktar as da
        import dosya_aktar_ekran as dae
        dae.bolum("ders_atamalari", eg.ATAMA_SUTUNLARI, ["Sınıf", "Ders", "Öğretmen", "Haftalık saat"], eg.ATAMA_ORNEKLERI,
                 lambda df: eg.atama_ice_aktar(con, kys.K(), sube, df), baslik="Ders atamalarını Excel / CSV dosyasından içe aktar",
                 aciklama="Sınıf, ders, öğretmen ve derslik adları Tanımlar'daki adlarla aynı olmalı. Blok boşsa haftalık saate göre önerilen düzen kullanılır.", con=con)
        with st.expander("Yeni ders ataması (ders kartı)", expanded=at.empty):
            c1, c2 = st.columns(2)
            did = c1.selectbox("1) Ders", list(dersler["id"]), format_func=dersler.set_index("id")["ad"].get, key="eg_at_ders" + kys.G())
            brans = dersler.set_index("id").loc[did, "brans"]
            suz = c2.checkbox("Öğretmenleri dersin branşına göre süz", value=bool(brans), key="eg_at_suz")
            uygun = ogr[ogr["brans"].fillna("").str.casefold() == str(brans or "").casefold()] if suz and brans else ogr
            if uygun.empty:
                uygun = ogr
            oid = c2.selectbox("2) Öğretmen", list(uygun["id"]), format_func=ogr.set_index("id")["ad"].get, key="eg_at_ogr" + kys.G())
            sids = st.multiselect("3) Sınıf(lar)", list(sin["id"]), format_func=sin.set_index("id")["ad"].get, key="eg_at_sin" + kys.G(),
                                  help="Aynı ders aynı öğretmenle birden çok sınıfa bir kerede atanabilir.")
            c3, c4, c5, c6 = st.columns([1, 1.4, 1, 1.4])
            saat = c3.number_input("4) Haftalık saat", 1, 40, 2, key="eg_at_saat" + kys.G())
            oneri = eg.blok_onerileri(saat)
            blok = c4.selectbox("Blok düzeni", oneri + ["Elle yaz…"], key=f"eg_at_blok|{saat}" + kys.G(), help="2+2+1: iki çift ders ve bir tek ders, ayrı günlerde.")
            if blok == "Elle yaz…":
                blok = c4.text_input("Blok (örn. 3+2)", key="eg_at_blok_elle" + kys.G())
            grup = c5.text_input("Eşzamanlı grup kodu", key="eg_at_grup" + kys.G(),
                                 help="Aynı anda yapılacak dersleri (seviye grupları, seçmeli dersler; kız ve erkek öğrencinin ayrı öğretmenle "
                                      "aynı saatte yaptığı ders) aynı kodla bağlar. Çoğu derste boş kalır. Birden çok sınıf seçerseniz kod her "
                                      "sınıfa ayrı yazılır (BE → BE-5A, BE-5B); öbür öğretmenin dersini de aynı sınıfları ve aynı kodu yazarak ekleyin.")
            dlid = c6.selectbox("Derslik (isteğe bağlı)", [None] + list(dl["id"]), format_func=lambda i: "–" if i is None else dl.set_index("id")["ad"].get(i),
                                key="eg_at_dl" + kys.G())
            _sc, _oc = sin.set_index("id")["cinsiyet"], ogr.set_index("id")["cinsiyet"]
            ters = [sin.set_index("id").loc[x, "ad"] for x in sids if _oc.get(oid) in ("K", "E") and _sc.get(x) in ("K", "E") and _sc.get(x) != _oc.get(oid)]
            if ters:
                st.warning(f"{ogr.set_index('id').loc[oid, 'ad']} {eg.OGRETMEN_CINSIYET[_oc.get(oid)]} olarak tanımlı; "
                           f"{', '.join(ters)} {'kız' if _oc.get(oid) == 'E' else 'erkek'} şubesi. Yine de ekleyebilirsiniz (uyarıdır).")
            if st.button("Atama ekle", type="primary", key="eg_at_ekle"):
                ayri = len(sids) > 1 and str(grup or "").strip()
                if kys.dene(eg.atama_ekle, con, kys.K(), sube, int(did), int(oid), [int(x) for x in sids], saat, blok, grup, int(dlid) if dlid else None,
                            basari="Atama eklendi." + (" Grup kodu her sınıfa ayrı yazıldı; aynı anda yapılacak öbür dersi de aynı sınıfları "
                                                       "ve aynı kodu yazarak ekleyin." if ayri else ""))[0]:
                    kys.yenile()
    if at.empty:
        st.caption("Henüz atama yok.")
        return
    c1, c2 = st.columns(2)
    fs = c1.multiselect("Sınıfa göre süz", sorted(at["sinif"].unique()), key="eg_at_fs")
    fo = c2.multiselect("Öğretmene göre süz", sorted(at["ogretmen"].unique()), key="eg_at_fo")
    gos = at[(at["sinif"].isin(fs) | (not fs)) & (at["ogretmen"].isin(fo) | (not fo))]
    st.dataframe(pd.DataFrame({"Sınıf": gos["sinif"], "Ders": gos["ders"], "Öğretmen": gos["ogretmen"], "Haftalık saat": gos["saat"], "Blok": gos["blok"],
                               "Grup": gos["grup"].fillna(""), "Derslik": gos["derslik"].fillna("")}), hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.markdown("**Sınıfların haftalık saati**")
    sinif_top = at[at["grup"].isna()].groupby("sinif")["saat"].sum().add(at[at["grup"].notna()].drop_duplicates(["sinif", "grup"]).groupby("sinif")["saat"].sum(), fill_value=0)
    c1.dataframe(sinif_top.astype(int).rename("Saat").rename_axis("Sınıf").reset_index(), hide_index=True)
    c2.markdown("**Öğretmenlerin haftalık saati**")
    ot = at.groupby("ogretmen")["saat"].sum().rename("Saat").rename_axis("Öğretmen").reset_index()
    anlasma = ogr.set_index("ad")
    ot["Anlaşma"] = ot["Öğretmen"].map(lambda a: f"{anlasma.loc[a, 'maas_saat']}+{anlasma.loc[a, 'ucretli_saat']}" if a in anlasma.index else "")
    c2.dataframe(ot, hide_index=True)
    if _yaz():
        etiket = lambda i: "–" if i is None else "{sinif} · {ders} · {ogretmen} ({saat} saat)".format(**at.set_index("id").loc[i].to_dict())
        sil = st.selectbox("Silinecek atama", [None] + list(gos["id"]), format_func=etiket, key="eg_at_sil" + kys.G())
        if sil and st.button("Atamayı sil", key="eg_at_sil_dugme"):
            if kys.dene(eg.atama_sil, con, kys.K(), sube, int(sil), basari="Atama silindi (taslak programlardaki kartları da kaldırıldı).")[0]:
                kys.yenile()


def _asc_aktar(con, sube):
    import asc_oku
    with st.expander("aSc Timetables dosyasından içe aktar (.roz ya da XML)"):
        st.caption("Ders programını aSc'de hazırlayan şubeler için: aSc'nin kayıt dosyasını (.roz) ya da dışa aktarılan XML dosyasını seçin.",
                   help="Ayrı zil çizelgeleri yalnız .roz dosyasından gelir. Dersler, öğretmenler, sınıflar, derslikler, ders atamaları ve aSc'de yerleşmiş "
                        "program TASLAK olarak gelir. Yayındaki programa ve var olan atamalara dokunulmaz, hiçbir şey silinmez. Dosya programa kaydedilmez.")
        dosya = st.file_uploader("aSc dosyası (.roz ya da .xml)", type=list(asc_oku.UZANTILAR), key="eg_asc_dosya" + kys.G())
        if dosya is None:
            return
        try:
            veri = asc_oku.oku(dosya.getvalue())
        except asc_oku.AscHata as e:
            st.error(str(e))
            return
        tum = eg.asc_plan(veri)
        if not tum["dersli"]:
            st.error("Dosyada dersi olan sınıf bulunamadı.")
            return
        st.info(f"Dosya okundu: {len(tum['dersli'])} sınıf, {len(veri['ogretmenler'])} öğretmen, {len(veri['dersler'])} ders, "
                f"{len(veri['kartlar'])} yerleşmiş ders kartı.")
        kys.uyari_kutusu(veri.get("uyari", []))
        ad = lambda i: veri["siniflar"][i]["ad"] or veri["siniflar"][i]["kisa"]
        secili = st.multiselect("Alınacak sınıflar", tum["dersli"], default=tum["dersli"], format_func=ad, key="eg_asc_sinif" + kys.G(),
                                help="Dosyada bütün kampüs tek programdaysa, bu şubeye ait olmayan sınıfları listeden çıkarın.")
        plan = eg.asc_plan(veri, secili)
        st.caption(f"Alınacak: {len(plan['secili'])} sınıf, {sum(len(b['ogretmenler']) for b in plan['birlesik'])} ders ataması, "
                   f"haftalık {sum(sum(b['bloklar']) * len(b['siniflar']) for b in plan['birlesik'])} sınıf ders saati.")
        zil_say = len({int(veri["siniflar"][c].get("zil") or 0) for c in plan["secili"]})
        if zil_say > 1:
            st.caption(f"Seçilen sınıflar aSc'de {zil_say} ayrı zil çizelgesine bağlı; çizelgeler saatleriyle gelir ve sınıflar kendi çizelgesine bağlanır.")
        if plan["kapali"]:
            st.caption(f"Sınıfı olmayan kayıtlar (nöbet, toplantı): {len({x[0] for x in plan['kapali']})} öğretmenin {len(plan['kapali'])} saati "
                       "“kapalı saat” olarak gelir (o saatlere ders konmaz).")
        if plan["atlanan"]:
            st.warning(f"{len(plan['atlanan'])} ders kaydı içeri alınmayacak (programın ders ataması düzenine uymuyor); gerekirse sonradan elle ekleyin:")
            st.dataframe(pd.DataFrame({"Ders": [x[1] for x in plan["atlanan"]], "Sınıf(lar)": [x[2] or "–" for x in plan["atlanan"]],
                                       "Haftalık saat": [x[3] for x in plan["atlanan"]], "Neden": [eg.ASC_ATLAMA[x[0]] for x in plan["atlanan"]]}),
                         hide_index=True, width="stretch")
        c1, c2 = st.columns([3, 1])
        pad = c1.text_input("Taslak program adı", value="aSc programı", key="eg_asc_ad" + kys.G())
        c2.write("")
        if c2.button("İçe aktar", type="primary", key="eg_asc_al", disabled=not secili):
            tamam, s = kys.dene(eg.asc_ice_aktar, con, kys.K(), sube, veri, secili, pad)
            if tamam:
                e = s["eklenen"]
                st.session_state["kayit_ileti"] = (
                    f"aSc programı taslak olarak alındı: {s['sinif']} sınıf, {s['atama']} ders ataması; yeni eklenen {e['ogretmen']} öğretmen, {e['ders']} ders, "
                    f"{e['sinif']} sınıf, {e['derslik']} derslik."
                    + (f" {s['yerlesmeyen']} ders kartı yerleşmemiş." if s["yerlesmeyen"] else " Bütün dersler aSc'deki yerinde.")
                    + (f" {len(s['atlanan'])} ders kaydı alınmadı." if s["atlanan"] else "")
                    + (f" {s['cizelge']} zil çizelgesi kullanılıyor (Tanımlar › Zil saatleri)." if s["cizelge"] > 1 else "")
                    + (f" Nöbet / toplantı saatleri öğretmenlerin kapalı saati olarak alındı ({s['kapali']} saat)." if s["kapali"] else "")
                    + ((" Dikkat: " + " · ".join(s["uyari"][:3])) if s["uyari"] else "")
                    + " Öğretmenlerin branş, görev ve anlaşma saatlerini Tanımlar'dan tamamlayın.")
                st.session_state["eg_pr_sec"] = s["pid"]
                kys.yenile()


def _planlama(con, sube):
    pr = eg.programlar(con, sube)
    taslak = pr[pr["durum"] == "taslak"]
    if not _yaz():
        st.info("Planlama Müdür yardımcısı ya da Yönetici içindir. Yayındaki programları “Programlar ve çıktılar” sekmesinde görebilirsiniz.")
        return
    _asc_aktar(con, sube)
    with st.expander("Yeni taslak program aç", expanded=taslak.empty):
        st.caption("Taslak, güncel ders atamalarından üretilir. Yayındaki programı değiştirmek için “Programlar ve çıktılar” sekmesinden kopyasını alın.")
        c1, c2 = st.columns([3, 1])
        ad = c1.text_input("Program adı", placeholder="2026–27 1. dönem", key="eg_pr_ad" + kys.G())
        c2.write("")
        if c2.button("Taslak aç", key="eg_pr_ac"):
            tamam, pid = kys.dene(eg.program_olustur, con, kys.K(), sube, ad, basari="Taslak açıldı.")
            if tamam:
                st.session_state["eg_pr_sec"] = pid
                kys.yenile()
    if taslak.empty:
        return
    pid = st.selectbox("Taslak program", list(taslak["id"]), format_func=taslak.set_index("id")["ad"].get, key="eg_pr_sec")
    c1, c2, c3, c4 = st.columns([1, 1.3, 1.5, 1.2])
    if c1.button("Kontrol Et", key="eg_pl_kontrol"):
        st.session_state["eg_kontrol"] = eg.kontrol(con, sube)
    sure = c3.slider("Süre sınırı (sn)", 5, 90, 20, key="eg_pl_sure", help="Program dersleri en çok bu süre içinde yerleştirir, kalan sürede öğretmenlerin boş saatlerini azaltır. Yerleşmeyen ders "
                                                                    "kalırsa süreyi artırıp yeniden basın.")
    eksik = c4.checkbox("Yalnız yerleşmeyenleri dene", key="eg_pl_eksik", help="İşaretliyse yerleşmiş dersler yerinde kalır.")
    if c2.button("Otomatik Planla", type="primary", key="eg_pl_planla"):
        with st.spinner("Program yerleştiriliyor…"):
            try:
                st.session_state["eg_pl_tohum"] = st.session_state.get("eg_pl_tohum", 0) + 1
                plan = eg.otomatik_planla_hesapla(con, kys.K(), int(pid), float(sure), not eksik, st.session_state["eg_pl_tohum"])
            except (eg.Hata, kv.Yetkisiz) as e:
                st.error(str(e)); plan = None
            tamam, s = kys.dene(eg.otomatik_planla_yaz, con, kys.K(), int(pid), plan) if plan else (False, None)
        if tamam:
            nedenler = s.get("nedenler") or []
            st.session_state["kayit_ileti"] = (f"Yerleştirme tamamlandı: bütün dersler yerleşti." if not s["yerlesmeyen"]
                                               else f"!{s['yerlesmeyen']} ders birimi yerleşmedi; diğerleri yerleşti. "
                                                    + " · ".join(f"{a}: {n}" for a, n in nedenler[:6])
                                                    + (f" · … ve {len(nedenler) - 6} ders daha" if len(nedenler) > 6 else "")
                                                    + (". " if nedenler else "") + "Nedeni giderip yeniden deneyin ya da aşağıdan elle yerleştirin.")
            st.session_state.pop("eg_kontrol", None)
            kys.yenile()
    _kontrol = st.session_state.get("eg_kontrol", [])
    for duzey, metin in _kontrol:
        if duzey == "hata":
            st.error(metin)
    kys.uyari_kutusu([m for d, m in _kontrol if d == "uyari"])
    for duzey, metin in _kontrol:
        if duzey not in ("hata", "uyari"):
            st.info(metin)
    eklenen, kaldirilan = eg.kartlari_esitle(con, int(pid), kys.K())
    if eklenen or kaldirilan:
        st.caption(f"Ders atamaları değişmiş: {eklenen} kart eklendi, {kaldirilan} kart kaldırıldı.")
    kart = eg.kartlar(con, int(pid))
    if kart.empty:
        st.info("Bu taslakta ders kartı yok; önce ders atamalarını girin.")
        return
    eksen = st.radio("Görünüm", ["sinif", "ogretmen"], horizontal=True, format_func={"sinif": "Tüm sınıflar", "ogretmen": "Tüm öğretmenler"}.get, key="eg_pl_eksen")
    st.html(eg.matris_html(con, sube, int(pid), eksen))
    yok = kart[kart["gun"].isna()]
    st.markdown(f"**Yerleşmemiş kartlar ({len(yok)})**")
    if not yok.empty:
        st.dataframe(pd.DataFrame({"Sınıf": yok["sinif"], "Ders": yok["ders"], "Öğretmen": yok["ogretmen"], "Uzunluk (saat)": yok["uzunluk"],
                                   "Grup": yok["grup"].fillna("")}), hide_index=True)
    with st.expander("Elle düzeltme (kartı taşı, kaldır, kilitle)", expanded=not yok.empty):
        st.caption("Sürükle-bırak yoktur: kartı seçin, program yalnız çakışmasız yerleri listeler.")
        k_ = kart.set_index("id")

        def etiket(i):
            r = k_.loc[i]
            yer = "yerleşmedi" if pd.isna(r["gun"]) else _yer_adi(con, sube, r["gun"], r["saat"])
            return f"{r['sinif']} · {r['ders']} ({int(r['uzunluk'])} saat) · {r['ogretmen']} · {yer}" + (" 🔒" if r["kilit"] else "")
        sirali = list(yok["id"]) + list(kart[kart["gun"].notna()]["id"])
        kid = st.selectbox("Ders kartı", sirali, format_func=etiket, key="eg_pl_kart" + kys.G())
        yerler, uyarili = eg.uygun_yerler(con, int(kid), uyarili=True)
        yerler = yerler + uyarili
        c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
        hedef = c1.selectbox("Taşınacak yer (çakışmasız)", yerler, key=f"eg_pl_hedef|{kid}" + kys.G(),
                             format_func=lambda y: _yer_adi(con, sube, *y) + (" – başka çizelgeyle saat çakışması" if y in uyarili else "")) if yerler else None
        if not yerler:
            c1.caption(":red[Bu kart için çakışmasız yer yok; önce başka bir dersi kaldırın.]")
        if hedef and c2.button("Taşı", key="eg_pl_tasi"):
            tamam, uyari_ = kys.dene(eg.kart_tasi, con, kys.K(), int(kid), hedef[0], hedef[1], basari="Kart taşındı.")
            if tamam:
                if uyari_:
                    st.session_state["kayit_ileti"] = "!" + uyari_
                kys.yenile()
        if not pd.isna(k_.loc[kid, "gun"]):
            if c3.button("Kilidi aç" if k_.loc[kid, "kilit"] else "Kilitle", key="eg_pl_kilit", help="Kilitli kart yeniden planlamada yerinde kalır."):
                if kys.dene(eg.kart_kilitle, con, kys.K(), int(kid), not bool(k_.loc[kid, "kilit"]), basari="Kilit değişti.")[0]:
                    kys.yenile()
            if c4.button("Yerinden kaldır", key="eg_pl_kaldir"):
                if kys.dene(eg.kart_kaldir, con, kys.K(), int(kid), basari="Kart yerinden kaldırıldı.")[0]:
                    kys.yenile()
    st.divider()
    st.markdown("**Yayına al**")
    st.caption("Yayınlanan program seçtiğiniz Pazartesi'den itibaren geçerli olur; günlük takip ve puantaj ona göre hesaplanır. Yayındaki program değiştirilmez.")
    bugun = date.today()
    c1, c2, c3 = st.columns([1.2, 2, 1])
    bas = c1.date_input("Geçerlilik başlangıcı (Pazartesi)", bugun - timedelta(days=bugun.weekday()), format="DD.MM.YYYY", key="eg_pl_bas")
    eksikle = c2.checkbox("Yerleşmemiş kart olsa da yayınla", key="eg_pl_eksikle") if len(yok) else False
    c3.write("")
    if c3.button("Yayınla", type="primary", key="eg_pl_yayinla"):
        if kys.dene(eg.program_yayinla, con, kys.K(), int(pid), bas, eksikle, basari="Program yayına alındı.")[0]:
            kys.git("egprog", "Programlar ve çıktılar")
    if st.button("Bu taslağı sil", key="eg_pl_sil"):
        if kys.dene(eg.program_sil, con, kys.K(), int(pid), basari="Taslak silindi.")[0]:
            st.session_state.pop("eg_pr_sec", None)
            kys.yenile()


def _ciktilar(con, sube):
    pr = eg.programlar(con, sube)
    if pr.empty:
        kys.bos_durum("Henüz program yok. Planlama'da taslak açıp yerleştirin, sonra yayınlayın.", "Planlamaya git", "egprog", "Planlama",
                      izin="egitim_yaz", anahtar="bos_eg_program")
        return
    bugunku = eg.gecerli_program(con, sube, date.today())
    st.dataframe(pd.DataFrame({"Program": pr["ad"], "Durum": pr["durum"].map({"taslak": "Taslak", "yayinda": "Yayında"}) + pr["id"].map(lambda i: " · bugün geçerli" if i == bugunku else ""),
                               "Geçerlilik başlangıcı": pr["baslangic"].map(TR), "Ders kartı": pr["kart"], "Yerleşmeyen": pr["yerlesmeyen"]}), hide_index=True, width="stretch")
    varsayilan = list(pr["id"]).index(bugunku) if bugunku in list(pr["id"]) else 0
    pid = st.selectbox("Program", list(pr["id"]), index=varsayilan, key="eg_ck_pr",
                       format_func=lambda i: f"{pr.set_index('id').loc[i, 'ad']} ({'taslak' if pr.set_index('id').loc[i, 'durum'] == 'taslak' else 'yayında, ' + TR(pr.set_index('id').loc[i, 'baslangic'])})")
    eksen = st.radio("Görünüm", ["sinif", "ogretmen"], horizontal=True, format_func={"sinif": "Sınıf programları", "ogretmen": "Öğretmen programları"}.get, key="eg_ck_eksen")
    t = eg.matris(con, int(pid), eksen)
    if not t:
        st.caption("Bu programda yerleşmiş ders yok.")
        return
    st.html(eg.matris_html(con, sube, int(pid), eksen))
    adlar = st.multiselect("Yazdırılacak " + ("sınıflar" if eksen == "sinif" else "öğretmenler") + " (boş: hepsi)", sorted(t), key=f"eg_ck_ad|{eksen}")
    kys.belge_dugmeleri(eg.program_bloklari(con, sube, int(pid), eksen, adlar or None), f"ders_programi_{'sinif' if eksen == 'sinif' else 'ogretmen'}",
                        f"eg_ck|{pid}|{eksen}", onizle=True)
    if eksen == "ogretmen":
        ogr = eg.liste(con, sube, "ogretmen", hepsi=True).set_index("ad")
        st.dataframe(pd.DataFrame([{"Öğretmen": a, "Branş": ogr.loc[a, "brans"] if a in ogr.index else "",
                                    "Tür": eg.OGRETMEN_TURLERI.get(ogr.loc[a, "tur"], "") if a in ogr.index else "",
                                    "Haftalık ders saati": len(t[a])} for a in sorted(t)]), hide_index=True)
    if _yaz() and pr.set_index("id").loc[pid, "durum"] == "yayinda":
        st.divider()
        st.caption("Yıl içinde değişiklik: yayındaki programın kopyası taslak açılır; taslakta düzenleyip yeni bir başlangıç tarihiyle yayınlarsınız.")
        if st.button("Bu programın kopyasını taslak olarak aç", key="eg_ck_kopya"):
            tamam, yeni = kys.dene(eg.program_kopyala, con, kys.K(), int(pid), "", basari="Kopya taslak açıldı.")
            if tamam:
                st.session_state["eg_pr_sec"] = yeni
                kys.git("egprog", "Planlama")


def sayfa_gunluk(ana, surum, durum, f):
    st.title("Günlük Takip ve İkame")
    con = kv.baglan()
    try:
        kys.ileti()
        sube = _sube_sec(con, "eg_sube")
        if not sube:
            return
        t = kys.sekmeler(["Günün dersleri ve ikame", "Yokluk girişi", "Bugünün programı", "İzin özeti", "Tatil günleri", "Nöbet"], "sk_eggun")
        with t[0]:
            _gunun_dersleri(con, sube)
        with t[5]:
            _gunun_nobeti(con, sube)
        with t[4]:
            _tatiller(con, sube)
        with t[3]:
            _izin_ozeti(con, sube)
        with t[1]:
            _yokluk(con, sube)
        with t[2]:
            _gunun_programi(con, sube)
    finally:
        con.close()


def _bos_ders_kartlari(con, sube, gun, bos):
    zb = eg.zil_bul(con, sube)
    for n, r in enumerate(bos.sort_values(by="islem", key=lambda s: s.notna()).itertuples()):
        with st.container(border=True):
            st.markdown(f"**{r.saat + 1}. saat ({zb(r.sinif_id, r.saat)[0]}) · {r.sinif} · {r.ders}**  \nGelmeyen: {r.asil}")
            anahtar = f"|{gun}|{r.saat}|{r.sinif_id}|{r.asil_id}" + kys.G()
            if r.islem:
                st.caption("✅ " + (f"{r.ikame} girecek" if r.islem == "ikame" else "Etüt" + (f" – {r.ikame}" if r.ikame else "") if r.islem == "etut" else "Boş geçecek"))
                if st.button("Geri al", key="eg_tk_geri" + anahtar):
                    if kys.dene(eg.ikame_kaldir, con, kys.K(), sube, gun, int(r.saat), int(r.sinif_id), int(r.asil_id), basari="İşlem geri alındı.")[0]:
                        kys.yenile()
                continue
            adaylar = eg.ikame_adaylari(con, sube, gun, int(r.saat), int(r.sinif_id), int(r.asil_id))
            uygun = [a for a in adaylar if not a["asar"]] or adaylar
            if uygun:
                ilk = uygun[0]
                if st.button(f"✅ {ilk['ad']} girsin", key="eg_tk_ata" + anahtar, type="primary", width="stretch", help=ilk["gerekce"]):
                    if kys.dene(eg.ikame_ata, con, kys.K(), sube, gun, int(r.saat), int(r.sinif_id), int(r.asil_id), "ikame", ilk["ogretmen_id"],
                                basari=f"{ilk['ad']} atandı.")[0]:
                        kys.yenile()
                st.caption(ilk["gerekce"])
            else:
                st.caption(":orange[Bu saatte boşta öğretmen yok.]")
            with st.expander("Başka seçenek"):
                if len(adaylar) > 1:
                    kim = st.selectbox("Başka öğretmen", [a["ogretmen_id"] for a in adaylar], key="eg_tk_kim" + anahtar,
                                       format_func=lambda x: next(a["ad"] + (" – sınırı aşar" if a["asar"] else "") for a in adaylar if a["ogretmen_id"] == x))
                    if st.button("Seçilen öğretmeni ata", key="eg_tk_ata2" + anahtar, width="stretch"):
                        if kys.dene(eg.ikame_ata, con, kys.K(), sube, gun, int(r.saat), int(r.sinif_id), int(r.asil_id), "ikame", int(kim), basari="Öğretmen atandı.")[0]:
                            kys.yenile()
                c1, c2 = st.columns(2)
                if c1.button("Boş geçti", key="eg_tk_bos" + anahtar, width="stretch"):
                    if kys.dene(eg.ikame_ata, con, kys.K(), sube, gun, int(r.saat), int(r.sinif_id), int(r.asil_id), "bos", basari="Ders boş geçti olarak işlendi.")[0]:
                        kys.yenile()
                if c2.button("Etüt", key="eg_tk_etut" + anahtar, width="stretch"):
                    if kys.dene(eg.ikame_ata, con, kys.K(), sube, gun, int(r.saat), int(r.sinif_id), int(r.asil_id), "etut", basari="Ders etüde çevrildi.")[0]:
                        kys.yenile()


def _gunun_programi(con, sube):
    gun = st.date_input("Gün", date.today(), format="DD.MM.YYYY", key="eg_gp_gun")
    dersler = eg.gun_dersleri(con, sube, gun)
    if dersler.empty:
        st.info("Bu gün ders yok (tatil, hafta sonu ya da yayınlanmış program bulunmuyor).")
        return
    tur = st.radio("Kimin programı", ["ogretmen", "sinif"], format_func={"ogretmen": "Öğretmen", "sinif": "Sınıf"}.get, horizontal=True, key="eg_gp_tur",
                   label_visibility="collapsed")
    adlar = sorted(dersler[tur].unique())
    kim = st.selectbox("Öğretmen" if tur == "ogretmen" else "Sınıf", adlar, key=f"eg_gp_kim|{tur}")
    zb = eg.zil_bul(con, sube)
    secili = dersler[dersler[tur] == kim].sort_values("saat")
    karsi = "sinif" if tur == "ogretmen" else "ogretmen"
    st.markdown("\n".join(f"- **{r.saat + 1}.** {"–".join(zb(r.sinif_id, r.saat))} · {r.ders} · {getattr(r, karsi)}" for r in secili.itertuples()))
    st.caption(f"{eg.GUNLER[gun.weekday()]} · {len(secili)} ders saati")


def _gunun_dersleri(con, sube):
    telefon = kys.telefon_anahtari("eg_telefon_anahtar")
    gun = st.date_input("Gün", date.today(), format="DD.MM.YYYY", key="eg_gn_gun")
    if eg.gecerli_program(con, sube, gun) is None:
        kys.bos_durum("Bu tarihte geçerli (yayınlanmış) ders programı yok.", "Program yayınla", "egprog", "Planlama", izin="egitim_yaz",
                      anahtar="bos_eg_gunluk", yoksa="Bu tarihte geçerli (yayınlanmış) ders programı yok. Önce “Ders programı › Planlama”dan programı yayınlayın.")
        return
    dersler = eg.gun_dersleri(con, sube, gun)
    tatil = eg.tatiller(con, sube, gun, gun).get(gun.isoformat())
    if dersler.empty:
        st.info("Bugün ders yok" + (f" ({tatil[1] or 'tatil'})." if tatil else " (hafta sonu ya da programda ders bulunmuyor)."))
        return
    bos = eg.bos_dersler(con, sube, gun)
    kys.ozet([("Bugünkü ders saati", len(dersler)), ("Öğretmeni gelmeyen ders", len(bos)),
              ("Sonuçlanmayan", int(bos["islem"].isna().sum()) if not bos.empty else 0)])
    if bos.empty:
        st.success("Bugün öğretmeni gelmeyen ders yok; bütün dersler programdaki gibi yapılmış sayılır. Gelmeyen öğretmen varsa “Yokluk girişi” sekmesinden işleyin.")
        return
    if telefon:
        if _yaz():
            _bos_ders_kartlari(con, sube, gun, bos)
        else:
            st.caption("Atama Müdür yardımcısı ya da Yönetici içindir.")
        st.divider()
        kys.belge_dugmeleri(eg.gunluk_cizelge_bloklari(con, sube, gun), f"ikame_cizelgesi_{gun.isoformat()}", f"eg_gn_cz_t|{gun}", onizle=False)
        return
    zb = eg.zil_bul(con, sube)
    sonuc = lambda r: ("✅ " + (r.ikame or "")) if r.islem == "ikame" else ("Etüt" + (f" – {r.ikame}" if r.ikame else "")) if r.islem == "etut" \
        else "Boş geçti" if r.islem == "bos" else "⚠️ atanmadı"
    tur_gorur = _yaz() or kv.izin(kys.K(), "egitim_ucret")
    st.dataframe(pd.DataFrame([{"Saat": f"{r.saat + 1}. ({zb(r.sinif_id, r.saat)[0]})", "Sınıf": r.sinif, "Ders": r.ders, "Gelmeyen öğretmen": r.asil,
                                **({"Tür": eg.YOKLUK_TURLERI[r.tur]} if tur_gorur else {}), "Sonuç": sonuc(r)} for r in bos.itertuples()]),
                 hide_index=True, width="stretch")
    kys.belge_dugmeleri(eg.gunluk_cizelge_bloklari(con, sube, gun), f"ikame_cizelgesi_{gun.isoformat()}", f"eg_gn_cz|{gun}", onizle=False)
    if not _yaz():
        return
    st.divider()
    st.markdown("**Boş derse öğretmen ata**")
    sirali = bos.sort_values(by="islem", key=lambda s: s.notna()).reset_index(drop=True)
    i = st.selectbox("Ders", range(len(sirali)), key=f"eg_gn_ders|{gun}" + kys.G(),
                     format_func=lambda j: "{saat}. saat · {sinif} · {ders} (gelmeyen: {asil}){d}".format(
                         saat=sirali.loc[j, "saat"] + 1, sinif=sirali.loc[j, "sinif"], ders=sirali.loc[j, "ders"], asil=sirali.loc[j, "asil"],
                         d="" if pd.isna(sirali.loc[j, "islem"]) else " – işlendi"))
    r = sirali.loc[i]
    adaylar = eg.ikame_adaylari(con, sube, gun, int(r["saat"]), int(r["sinif_id"]), int(r["asil_id"]))
    if adaylar:
        st.dataframe(pd.DataFrame([{"Sıra": n, "Öğretmen": a["ad"], "Branş": a["brans"], "Neden uygun": a["gerekce"],
                                    "Bu hafta girdiği / sınırı": f"{a['hafta_yuk']} / {a['sinir']}"} for n, a in enumerate(adaylar, 1)]), hide_index=True, width="stretch")
    else:
        st.warning("Bu saatte boşta öğretmen yok. Dersi “boş geçti” ya da “etüt” olarak işleyebilirsiniz.")
    c1, c2, c3 = st.columns([2, 1.3, 1])
    islem = c2.selectbox("İşlem", list(eg.IKAME_ISLEMLERI), format_func=eg.IKAME_ISLEMLERI.get, key="eg_gn_islem" + kys.G(), index=0 if adaylar else 1)
    kim = None
    if islem != "bos" and adaylar:
        kim = c1.selectbox("Derse girecek öğretmen (en uygun aday üstte)", [a["ogretmen_id"] for a in adaylar] if islem == "ikame" else [None] + [a["ogretmen_id"] for a in adaylar],
                           format_func=lambda x: "– (gözetmensiz)" if x is None else next(a["ad"] + (" – sınırı aşar" if a["asar"] else "") for a in adaylar if a["ogretmen_id"] == x),
                           key=f"eg_gn_kim|{i}" + kys.G())
    c3.write("")
    if c3.button("Kaydet", type="primary", key="eg_gn_kaydet" + kys.G()):
        if kys.dene(eg.ikame_ata, con, kys.K(), sube, gun, int(r["saat"]), int(r["sinif_id"]), int(r["asil_id"]), islem, int(kim) if kim else None,
                    basari="Ders işlendi.")[0]:
            kys.yenile()
    if not pd.isna(r["islem"]) and st.button("Bu dersin işlemini geri al", key="eg_gn_geri"):
        if kys.dene(eg.ikame_kaldir, con, kys.K(), sube, gun, int(r["saat"]), int(r["sinif_id"]), int(r["asil_id"]), basari="İşlem geri alındı.")[0]:
            kys.yenile()
    with st.expander("Uzun yokluk: öğretmenin derslerini topluca bir vekile ver"):
        yoklar = sorted(set(bos["asil_id"]))
        ogr = eg.liste(con, sube, "ogretmen").set_index("id")["ad"]
        c1, c2 = st.columns(2)
        asil = c1.selectbox("Gelmeyen öğretmen", yoklar, format_func=ogr.get, key="eg_tp_asil")
        vekil = kys.bos_secim("Vekil öğretmen", [x for x in ogr.index if x != asil], ogr.get, "eg_tp_vekil", c2)
        c3, c4 = st.columns(2)
        b1 = c3.date_input("İlk gün", gun, format="DD.MM.YYYY", key="eg_tp_b1")
        b2 = c4.date_input("Son gün", gun, format="DD.MM.YYYY", key="eg_tp_b2")
        if st.button("Uygun olan dersleri vekile ver", key="eg_tp_kaydet", disabled=vekil is None):
            tamam, s = kys.dene(eg.toplu_ikame, con, kys.K(), sube, int(asil), b1, b2, int(vekil))
            if tamam:
                st.session_state["kayit_ileti"] = f"{s[0]} ders vekile verildi" + (f"; {s[1]} derste vekil uygun değildi, onlar açık kaldı." if s[1] else ".")
                kys.yenile()


def _yokluk(con, sube):
    ogr = eg.liste(con, sube, "ogretmen")
    if ogr.empty:
        kys.bos_durum("Önce öğretmenleri girin.", "Öğretmen ekle", "egprog", "Tanımlar", izin="egitim_yaz", anahtar="bos_eg_yokluk",
                      yoksa="Önce “Ders programı › Tanımlar”dan öğretmenleri girin.")
        return
    if _yaz():
        st.caption("Yokluğun yalnız **türü** kaydedilir; teşhis, rapor içeriği ya da açıklama yazılmaz, belge yüklenmez.")
        c1, c2, c3 = st.columns([2, 1.3, 1.2])
        oid = kys.bos_secim("Öğretmen", list(ogr["id"]), ogr.set_index("id")["ad"].get, "eg_yk_ogr" + kys.G(), c1)
        tur = c2.selectbox("Tür", list(eg.YOKLUK_TURLERI), format_func=eg.YOKLUK_TURLERI.get, key="eg_yk_tur" + kys.G())
        bicim = c3.radio("Süre", ["gun", "saat"], format_func={"gun": "Günlük", "saat": "Saatlik"}.get, horizontal=True, key="eg_yk_bicim")
        c4, c5, c6 = st.columns(3)
        b1 = c4.date_input("Başlangıç" if bicim == "gun" else "Gün", date.today(), format="DD.MM.YYYY", key="eg_yk_b1" + kys.G())
        S = eg.saat_sayisi(con, sube)
        if bicim == "gun":
            b2 = c5.date_input("Bitiş (dahil)", b1, format="DD.MM.YYYY", key=f"eg_yk_b2|{b1}" + kys.G())
            sb = se = None
        else:
            b2 = b1
            sb = c5.number_input("İlk ders saati", 1, S, 1, key="eg_yk_sb" + kys.G())
            se = c6.number_input("Son ders saati (dahil)", 1, S, max(1, int(sb)), key=f"eg_yk_se|{sb}" + kys.G())
        if st.button("Yokluğu kaydet", type="primary", key="eg_yk_kaydet", disabled=oid is None):
            if kys.dene(eg.yokluk_ekle, con, kys.K(), sube, int(oid), b1, b2, tur, sb, se,
                        basari="Yokluk kaydedildi. Boş kalan dersler “Günün dersleri ve ikame” sekmesinde.")[0]:
                st.session_state["kayit_ileti"] = "Yokluk kaydedildi. Boş kalan derslere aşağıdan öğretmen atayın."
                kys.git("eggun", "Günün dersleri ve ikame", eg_gn_gun=b1)
    y = eg.yokluklar(con, sube, date.today() - timedelta(days=60))
    st.markdown("**Son 60 günün ve ilerideki yokluklar**")
    if y.empty:
        st.caption("Kayıt yok.")
        return
    st.dataframe(pd.DataFrame({"Öğretmen": y["ogretmen"], "Tür": y["tur"].map(eg.YOKLUK_TURLERI) if (_yaz() or kv.izin(kys.K(), "egitim_ucret")) else "yok",
                               "Başlangıç": y["baslangic"].map(TR), "Bitiş": y["bitis"].map(TR),
                               "Saat": [("tüm gün" if pd.isna(a) else f"{int(a) + 1}–{int(b) + 1}. saat") for a, b in zip(y["saat_bas"], y["saat_bit"])],
                               "Giren": y["kullanici"]}), hide_index=True, width="stretch")
    if _yaz():
        yi = y.set_index("id")
        sil = st.selectbox("İptal edilecek yokluk", [None] + list(y["id"]), key="eg_yk_sil" + kys.G(),
                           format_func=lambda i: "–" if i is None else f"{yi.loc[i, 'ogretmen']} · {TR(yi.loc[i, 'baslangic'])}–{TR(yi.loc[i, 'bitis'])} · {eg.YOKLUK_TURLERI[yi.loc[i, 'tur']]}")
        if sil and st.button("Yokluğu iptal et", key="eg_yk_iptal", help="O yokluğa bağlı ikame kayıtları da kaldırılır."):
            if kys.dene(eg.yokluk_iptal, con, kys.K(), sube, int(sil), basari="Yokluk iptal edildi.")[0]:
                kys.yenile()


def _izin_ozeti(con, sube):
    bugun = date.today()
    donem_basi = date(bugun.year if bugun.month >= 9 else bugun.year - 1, 9, 1)
    c1, c2 = st.columns(2)
    b1 = c1.date_input("Başlangıç", donem_basi, format="DD.MM.YYYY", key="eg_iz_b1")
    b2 = c2.date_input("Bitiş", bugun, format="DD.MM.YYYY", key="eg_iz_b2")
    if b2 < b1 or (b2 - b1).days > 400:
        st.warning("Aralık en çok 400 gün olabilir ve bitiş başlangıçtan sonra olmalı.")
        return
    if not (_yaz() or kv.izin(kys.K(), "egitim_ucret")):
        st.info("İzin özeti (yokluk türleriyle) Müdür yardımcısı, Muhasebe ve Yönetici içindir.")
        return
    df = eg.izin_ozeti(con, sube, b1, b2)
    if df.empty:
        st.caption("Bu aralıkta yokluk kaydı yok.")
        return
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("⬇️ Excel olarak indir", kys.ka.xlsx_gec({"İzin özeti": df}), file_name="izin_ozeti.xlsx", mime=kys.XLSX, key="eg_iz_excel",
                       on_click=kys._indirildi, args=("öğretmen izin özeti",))


def _tatiller(con, sube):
    st.caption("Resmî tatil günlerinde ders yapılmaz; yarım gün tatilde günün ilk yarısındaki dersler sayılır. Hafta sonları kendiliğinden tatildir.")
    if _yaz():
        c = st.columns([1.2, 1.3, 2, 1])
        gun = c[0].date_input("Gün", date.today(), format="DD.MM.YYYY", key="eg_tt_gun" + kys.G())
        kod = c[1].selectbox("Tür", ["T", "K", ""], format_func={"T": "Resmî tatil (tam gün)", "K": "Yarım gün tatil", "": "Tatili kaldır"}.get, key="eg_tt_kod" + kys.G())
        ad = c[2].text_input("Ad (örn. 29 Ekim)", key="eg_tt_ad" + kys.G())
        c[3].write("")
        if c[3].button("Kaydet", key="eg_tt_kaydet"):
            if kys.dene(eg.tatil_yaz, con, kys.K(), sube, gun, kod or None, ad, basari="Tatil günü kaydedildi.", kayit_gunu=gun)[0]:
                kys.yenile()
    tt = eg.tatiller(con, sube)
    if tt:
        st.dataframe(pd.DataFrame([{"Gün": TR(t), "Tür": "Resmî tatil" if k == "T" else "Yarım gün", "Ad": a} for t, (k, a) in sorted(tt.items(), reverse=True)]), hide_index=True)
    else:
        st.caption("Tanımlı tatil günü yok.")


def sayfa_puantaj(ana, surum, durum, f):
    st.title("Puantaj ve Ders Saatleri")
    con = kv.baglan()
    try:
        kys.ileti()
        sube = _sube_sec(con, "eg_sube")
        if not sube:
            return
        bugun = date.today()
        aylar = []
        y, m = bugun.year, bugun.month
        for _ in range(18):
            aylar.append(f"{y:04d}-{m:02d}")
            y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        ay = kys.ay_kutusu("eg_pt_ay", aylar)
        adlar = ["Puantaj", "Ders saatleri", "Takviye ve düzeltme", "Kadro ve bordro karşılaştırması"] + (["Kurallar"] if kv.izin(kys.K(), "yonetim") else [])
        t = kys.sekmeler(adlar, "sk_egpt")
        ucret = kv.izin(kys.K(), "egitim_ucret")
        okul = con.execute("SELECT COALESCE(okul_adi, ad) FROM subeler WHERE id = ?", [sube]).fetchone()[0]
        with t[0]:
            p = eg.puantaj(con, sube, ay)
            if not p["satirlar"]:
                kys.bos_durum("Bu ay için öğretmen kaydı yok.", "Öğretmen ekle", "egprog", "Tanımlar", izin="egitim_yaz", anahtar="bos_eg_puantaj",
                              yoksa="Bu ay için öğretmen kaydı yok. Önce “Ders programı › Tanımlar”dan öğretmenleri girin.")
            else:
                if eg.gecerli_program(con, sube, p["gunler"][-1]) is None:
                    st.warning("Bu ayda geçerli (yayınlanmış) ders programı yok; saatler boş görünür.")
                if p.get("kesin"):
                    st.success(f"🔒 Bu ayın puantajı kesinleştirildi ({p['kesin']['zaman'][8:10]}.{p['kesin']['zaman'][5:7]}.{p['kesin']['zaman'][:4]} "
                               f"{p['kesin']['zaman'][11:16]}, {p['kesin']['kullanici']}). Görünen, o anki puantajdır; o aya kayıt girilemez.")
                st.html(eg.puantaj_html(p, gizli=not (_yaz() or ucret)))
                st.caption("Saatler ders programından, yokluklardan ve ikamelerden kendiliğinden gelir.",
                           help="Haftalık **Ek** = o hafta girilen saat − maaş karşılığı saat. Tatil ve raporlu günlerde temel ücret sürer, ek ders ödenmez: "
                                "o günlerin maaş karşılığı payı yapılmış sayılır. Ay sınırındaki haftanın ek dersi, derslerin verildiği günlere göre iki "
                                "aya bölünür.")
                c1, c2 = st.columns(2)
                c1.download_button("⬇️ Excel olarak indir" + (" (ücretli döküm)" if ucret else ""), kys.ka.xlsx_gec({f"Puantaj {ay}": eg.puantaj_tablosu(p, ucretli=ucret, gizli=not ucret)}),
                                   file_name=f"puantaj_{ay}.xlsx", mime=kys.XLSX, key="eg_pt_excel", on_click=kys._indirildi, args=("puantaj",))
                if not ucret:
                    c1.caption("Dosyada yokluğun türü yazmaz, yalnız “yok” yazar.")
                kural = ("Dersi düşülen yokluk türleri: " + (", ".join(eg.YOKLUK_TURLERI[x] for x in sorted(eg.dusulen_turler(con))) or "yok")
                         + " · İkameye ek ders: " + ("evet" if eg.ikame_ek_ders(con) else "hayır"))
                c2.download_button("🖨️ Yazdırılacak sayfayı indir (imza sütunlu)",
                                   eg.puantaj_sayfasi(p, okul, hazirlayan=(kys.K() or {}).get("tam_ad"), kurallar=kural).encode("utf-8"),
                                   file_name=f"puantaj_{ay}.html", mime="text/html", key="eg_pt_html",
                                   help="İmzaya dolaşan sayfada yokluğun türü (raporlu, izinli …) yazılmaz; yalnız “Y – yok” görünür.")
                _kesinlestirme(con, sube, ay, p)
        with t[1]:
            oz = eg.ders_saati_ozeti(con, sube, ay, ucretli=ucret)
            if oz.empty:
                st.caption("Kayıt yok.")
            else:
                uy = oz[oz["Uyarı"] != ""]
                if not uy.empty:
                    st.warning("Sınırı aşan öğretmenler: " + "; ".join(f"{r['Öğretmen']} ({r['Uyarı']})" for _, r in uy.iterrows())
                               + ". Özel Öğretim Kurumları Yönetmeliği: öğretmen haftada en çok 20 + 20 = 40, yönetici 6 + 6 = 12 saat (güncel metinle teyit edin).")
                st.dataframe(oz, hide_index=True, width="stretch")
                if ucret:
                    saat, tutar, eksik = eg.ek_ders_tutari(con, sube, ay)
                    st.metric("Ayın ek ders tutarı (tahmin)", f"{kv.tl(tutar)} TL", f"{saat} saat", delta_color="off")
                    if eksik:
                        st.caption(f":red[{eksik} öğretmenin ek ders saat ücreti yazılmamış (Ders programı › Tanımlar › Öğretmenler); tutarı sıfır görünür.]")
                st.download_button("⬇️ Excel olarak indir", kys.ka.xlsx_gec({"Ders saatleri": oz}), file_name=f"ders_saatleri_{ay}.xlsx", mime=kys.XLSX, key="eg_ds_excel")
        with t[2]:
            _ek_saat(con, sube, ay)
        with t[3]:
            _kopruler(con, ana, sube, ay, ucret)
        if len(t) > 4:
            with t[4]:
                _kurallar(con, sube)
    finally:
        con.close()


def _kesinlestirme(con, sube, ay, p):
    k = kys.K()
    eski = eg.puantaj_onceki_kesinler(con, sube, ay) if kv.izin(k, "egitim_ucret") else []
    if eski:
        with st.expander(f"Daha önce kesinleştirilen puantaj ({len(eski)}) – ek ders karşılaştırması"):
            e0, bugun = eski[0], {s.get("id"): s.get("ek_toplam") for s in p.get("satirlar", [])}
            st.caption(f"En son kesinleştirme: {arayuz.tr_zaman(e0['zaman'])} ({e0['kullanici'] or '–'}); kaldıran {e0['kaldiran'] or '–'}, {arayuz.tr_zaman(e0['kaldirma_zaman'] or '')} · neden: {e0['neden'] or '–'}")
            idler = list(dict.fromkeys(list(e0["ek"]) + list(bugun)))
            st.dataframe(pd.DataFrame({"Öğretmen": [(e0["ek"].get(i) or (None,))[0] or next((s.get("ad") for s in p.get("satirlar", []) if s.get("id") == i), "") for i in idler],
                                       "Kesinleşmiş ek ders (saat)": [(e0["ek"].get(i) or (None, None))[1] for i in idler],
                                       "Bugünkü ek ders (saat)": [bugun.get(i) for i in idler],
                                       "Fark": [(bugun.get(i) or 0) - ((e0["ek"].get(i) or (None, 0))[1] or 0) for i in idler]}), hide_index=True, width="stretch")
    if p.get("kesin"):
        if kv.izin(k, "yonetim"):
            with st.expander("Kesinleştirmeyi kaldır (Yönetici)"):
                neden = st.text_input("Neden", key=f"eg_pk_neden|{ay}" + kys.G(), placeholder="ör. raporlu gün sonradan bildirildi")
                if st.button("Kesinleştirmeyi kaldır", key=f"eg_pk_kaldir|{ay}" + kys.G(), disabled=not neden.strip()):
                    if kys.dene(eg.puantaj_kesin_kaldir, con, k, sube, ay, neden, basari="Kesinleştirme kaldırıldı; puantaj yeniden kayıtlardan hesaplanıyor.")[0]:
                        kys.yenile()
        return
    if kv.izin(k, "egitim_ucret") and ay <= date.today().isoformat()[:7]:
        st.caption("Ay kapanıp ek ders ödemesi hesaplanınca puantajı kesinleştirin.",
                   help="O anki puantaj saklanır; sonradan girilen yokluk / ikame / ek saat bu ayı değiştiremez.")
        if st.button("🔒 Puantajı kesinleştir", key=f"eg_pk|{ay}" + kys.G()):
            if kys.dene(eg.puantaj_kesinlestir, con, k, sube, ay, basari="Puantaj kesinleştirildi.")[0]:
                kys.yenile()


def _ek_saat(con, sube, ay):
    st.caption("Programda olmayan saatler (takviye kursu, etüt) ve puantaj düzeltmeleri. Aynı gün ve tür için yeni değer öncekinin yerine geçer; 0 yazınca silinir.")
    ogr = eg.liste(con, sube, "ogretmen")
    if _yaz() and not ogr.empty:
        c = st.columns([2, 1.2, 1.2, 1, 1])
        oid = c[0].selectbox("Öğretmen", list(ogr["id"]), format_func=ogr.set_index("id")["ad"].get, key="eg_ek_ogr" + kys.G())
        gun = c[1].date_input("Gün", date.today(), format="DD.MM.YYYY", key="eg_ek_gun" + kys.G())
        tur = c[2].selectbox("Tür", ["takviye", "duzeltme"], format_func={"takviye": "Takviye / etüt", "duzeltme": "Düzeltme (±)"}.get, key="eg_ek_tur" + kys.G())
        saat = c[3].number_input("Saat", -14 if tur == "duzeltme" else 0, 14, 0, key=f"eg_ek_saat|{tur}" + kys.G())
        c[4].write("")
        if c[4].button("Kaydet", key="eg_ek_kaydet" + kys.G()):
            if kys.dene(eg.ek_saat_yaz, con, kys.K(), sube, int(oid), gun, saat, tur, basari="Ek saat kaydedildi.", kayit_gunu=gun)[0]:
                kys.yenile()
    df = pd.read_sql_query("SELECT e.tarih, o.ad, e.tur, e.saat, e.kullanici FROM eg_ek_saat e JOIN eg_ogretmenler o ON o.id = e.ogretmen_id "
                           "WHERE e.sube_id = ? AND substr(e.tarih, 1, 7) = ? ORDER BY e.tarih, o.ad", con, params=[sube, ay])
    if df.empty:
        st.caption("Bu ayda elle girilmiş saat yok.")
    else:
        st.dataframe(pd.DataFrame({"Gün": df["tarih"].map(TR), "Öğretmen": df["ad"], "Tür": df["tur"].map({"takviye": "Takviye / etüt", "duzeltme": "Düzeltme"}),
                                   "Saat": df["saat"], "Giren": df["kullanici"]}), hide_index=True)


def _norm_plan_satiri(con, ana, sube, nk, ucret):
    try:
        k = eg.norm_plan_karsilastir(con, ana, sube, nk=nk)
    except Exception:
        k = None
    if not k:
        return
    tl = lambda v: f"{v:,.0f}".replace(",", ".")
    p = k["plan"]
    plan_metni = (f"açık **{tl(p['acikSaat'])}** saat / fazla {tl(p['fazlaSaat'])} saat" + (f", eksik {tl(p['eksik'])} kişi" if p["eksik"] else "")
                  if p else "saat bilgisi yok (plan eski sürümden; planlamadan yeniden indirin)")
    if ucret and k["plan_tl"]:
        plan_metni += f" (yıllık maliyeti {tl(k['plan_tl'])} TL)"
    st.markdown(f"**Norm kadro – plan ile karşılaştırma:** Planda ({arayuz.md_kacis(k['plan_ad'])}) {plan_metni} · Bugünkü ders programına göre açık "
                f"**{tl(k['acik_saat'])}** saat / fazla {tl(k['fazla_saat'])} saat.")
    st.caption("Haftalık ders saati, branş bazında.",
               help="Açık: atanan saatin kadronun toplam kapasitesini (maaş + ücretli) aşan kısmı. Fazla: boş kapasite. Kişi düzeyinde karşılaştırma "
                    "yapılmaz (planda kişi yok).")


def _kopruler(con, ana, sube, ay, ucret):
    st.markdown("**Norm kadro: ders yükü ↔ öğretmen kapasitesi (branş bazında)**")
    nk = eg.norm_kadro(con, sube)
    if nk.empty:
        st.caption("Ders ataması yok.")
    else:
        st.dataframe(nk, hide_index=True, width="stretch")
        st.caption("“Ek derse kalan saat”: atanan saatin maaş karşılığı saati aşan kısmı (ek ders maliyeti doğurur). “Boş kapasite”: kadronun kullanılmayan saati.")
    _norm_plan_satiri(con, ana, sube, nk, ucret)
    if not ucret:
        st.caption("Ek ders tutarı ve beyanname karşılaştırmasını Muhasebe ve Yönetici görür.")
        return
    st.divider()
    st.markdown("**Bordro karşılaştırması: programın hesapladığı ek ders ↔ beyannamedeki ek ödeme**")
    ozet, kisi = eg.personel_karsilastir(con, ana, sube, ay)
    if ozet is None:
        st.info(kys.ayara_yonlendir("Bu okul bir bütçe birimine bağlı değil; karşılaştırma yapılamaz. Kayıt ayarları › Kurum sekmesinden şubenin bütçe birimini seçin."))
    elif ozet["beyanname"] is None:
        st.info(f"{ozet['birim']} için bu ayın Muhtasar ve Prim Hizmet Beyannamesi yüklenmemiş (Bütçe ve analiz › Personel). Programın hesabı: "
                f"**{kv.tl(int(round(ozet['program'] * 100)))} TL**. Beyanname gelene kadar ayın ek ders maliyeti tahmini olarak kullanılabilir.")
    else:
        c = st.columns(3)
        c[0].metric("Programın hesabı", f"{kv.tl(int(round(ozet['program'] * 100)))} TL")
        c[1].metric("Beyannamedeki ek ödeme", f"{kv.tl(int(round(ozet['beyanname'] * 100)))} TL")
        c[2].metric("Fark", f"{kv.tl(int(round((ozet['beyanname'] - ozet['program']) * 100)))} TL")
        st.caption("Fark tek başına hata demek değildir.",
                   help="Beyannamedeki “ek ödeme” ek ders dışındaki ödemeleri de (ikramiye, prim) içerebilir. Kişiler beyannamedeki kısaltılmış adla "
                        "eşleştirilir.")
        if not kisi.empty:
            st.dataframe(kisi, hide_index=True, width="stretch")


def _kurallar(con, sube):
    st.caption("Bu kurallar puantajın nasıl hesaplanacağını belirler; geçmiş aylar da yeni kurala göre yeniden hesaplanır.")
    mevcut = eg.dusulen_turler(con)
    dus = st.multiselect("Gelmeyen öğretmenin dersinin ücretli saatten DÜŞÜLDÜĞÜ yokluk türleri", list(eg.YOKLUK_TURLERI), default=sorted(mevcut),
                         format_func=eg.YOKLUK_TURLERI.get, key="eg_kr_dus",
                         help="Seçilmeyen türlerde (ör. yıllık izin, görevli) öğretmen dersine girmiş gibi sayılır.")
    ik = st.checkbox("İkameye giren öğretmene o saat ek ders olarak yazılır", value=eg.ikame_ek_ders(con), key="eg_kr_ik")
    yarim = st.number_input("Yarım gün tatilde yapılan ders saati sayısı", 0, eg.saat_sayisi(con, sube), eg.yarim_gun_saati(con, sube), key="eg_kr_yarim")
    if st.button("Kuralları kaydet", type="primary", key="eg_kr_kaydet"):
        def yaz():
            kv.izin_iste(kys.K(), "yonetim_yaz")
            kv.ayar_yaz(con, "eg_dusulen_turler", ",".join(dus), kys.K()["ad"])
            kv.ayar_yaz(con, "eg_ikame_ek_ders", "1" if ik else "0", kys.K()["ad"])
            kv.ayar_yaz(con, f"eg_yarim|{sube}", str(int(yarim)), kys.K()["ad"])
        if kys.dene(yaz, basari="Kurallar kaydedildi.", baglanti=con)[0]:
            kys.yenile()


NOBET_NOTU = ("Nöbet ücretlidir: tutulan nöbet saati ek ders ücretiyle, ek dersin **üstüne** ödenir (Puantaj › Ödenecek ek ders = ek ders + nöbet). "
              "Nöbet derse engel değildir; “Kontrol Et”, ders + nöbet haftada **45 saati** aşan öğretmeni uyarır. Tatilde nöbet yoktur; yarım gün tatilde "
              "nöbet tutulmuş sayılır. Tam gün yok yazılan öğretmenin nöbeti ödenmez; yerine tutan olursa Günlük takip › Nöbet sekmesinden seçilir, ona ödenir.")


def _nobet(con, sube):
    G = eg.gun_sayisi(con, sube)
    st.caption(NOBET_NOTU)
    ayar = eg.nobet_saati_ayari(con, sube)
    c1, c2, c3 = st.columns([1.3, 0.7, 2])
    yeni = c1.number_input("Bir günlük nöbet = kaç ders saati", 0, 12, ayar or 0, step=1, key="eg_nb_saat" + kys.G(), disabled=not _yaz(),
                           help="Kurum ayarı. Nöbet yerine göre farklıysa aşağıdaki yer tablosunda o yerin saatini yazın.")
    if ayar is None:
        c3.warning("Bir günlük nöbetin ders saati girilmedi; girilene dek nöbet ödenmez ve 45 saat denetimine sayılmaz.")
    if _yaz():
        c2.write("")
        if c2.button("Kaydet", key="eg_nb_saat_kaydet", disabled=not yeni or yeni == ayar):
            if kys.dene(eg.nobet_saati_yaz, con, kys.K(), sube, int(yeni), basari="Nöbet saati kaydedildi.")[0]:
                kys.yenile()
    st.markdown("**Nöbet yerleri**")
    yer = eg.nobet_yerleri(con, sube, hepsi=True)
    g = pd.DataFrame({"id": yer["id"], "Nöbet yeri": yer["ad"], "Saat (boşsa kurum ayarı)": yer["saat"], "Kullanılıyor": yer["aktif"].astype(bool)})
    dz = st.data_editor(g, key="eg_nb_yer" + kys.G(), num_rows="dynamic" if _yaz() else "fixed", disabled=not _yaz(), hide_index=True,
                        column_config={"id": None, "Nöbet yeri": st.column_config.TextColumn(max_chars=40, default=""),
                                       "Saat (boşsa kurum ayarı)": st.column_config.NumberColumn(min_value=1, max_value=12, step=1, format="%d"),
                                       "Kullanılıyor": st.column_config.CheckboxColumn(default=True, help="Kullanılmayan yer silinmez, işareti kaldırılır.")})
    if _yaz() and st.button("Nöbet yerlerini kaydet", key="eg_nb_yer_kaydet"):
        satirlar = [{"id": None if pd.isna(r["id"]) else int(r["id"]), "ad": r["Nöbet yeri"], "saat": r["Saat (boşsa kurum ayarı)"],
                     "aktif": bool(r["Kullanılıyor"]) if not pd.isna(r["Kullanılıyor"]) else True} for _, r in dz.iterrows()]
        if kys.dene(eg.nobet_yerleri_kaydet, con, kys.K(), sube, satirlar, basari="Nöbet yerleri kaydedildi.")[0]:
            kys.yenile()
    yerler = eg.nobet_yerleri(con, sube)
    if yerler.empty:
        st.info("Nöbet çizelgesi için önce nöbet yerlerini (bahçe, kat, yemekhane …) yazıp kaydedin.")
        return
    st.divider()
    st.markdown("**Nöbet çizelgeleri**")
    cz = eg.nobet_cizelgeleri(con, sube)
    ogr = eg.liste(con, sube, "ogretmen")
    oad = ogr.set_index("id")["ad"].to_dict()
    if _yaz():
        with st.expander("Yeni nöbet çizelgesi (taslak)", expanded=cz.empty):
            c = st.columns([2, 2, 1])
            ad = c[0].text_input("Çizelgenin adı", key="eg_nb_yeni_ad" + kys.G(), placeholder="2026–27 1. dönem nöbet çizelgesi")
            kaynak = c[1].selectbox("Kopyalanacak çizelge (isteğe bağlı)", [None] + list(cz["id"]), key="eg_nb_kaynak",
                                    format_func=lambda i: "– boş başla –" if i is None else cz.set_index("id").loc[i, "ad"])
            c[2].write("")
            if c[2].button("Aç", key="eg_nb_yeni"):
                tamam, cid = kys.dene(eg.nobet_cizelge_olustur, con, kys.K(), sube, ad, None if kaynak is None else int(kaynak), basari="Taslak açıldı.")
                if tamam:
                    st.session_state["eg_nb_secili"] = cid
                    kys.yenile()
    if cz.empty:
        return
    secenek = list(cz["id"])
    if st.session_state.get("eg_nb_secili") not in secenek:
        st.session_state["eg_nb_secili"] = secenek[0]
    cid = st.selectbox("Çizelge", secenek, key="eg_nb_secili",
                       format_func=lambda i: "{ad} – {d}".format(ad=cz.set_index("id").loc[i, "ad"], d="taslak" if cz.set_index("id").loc[i, "durum"] == "taslak"
                                                                 else f"yayında, {TR(cz.set_index('id').loc[i, 'baslangic'])} tarihinden"))
    c_ = cz.set_index("id").loc[cid]
    mevcut = eg.nobet_cizelge_oku(con, int(cid))
    taslak = c_["durum"] == "taslak"
    secim = None
    if taslak and _yaz():
        st.caption("Her gün için nöbet yerlerine öğretmenleri seçin; bir öğretmen aynı gün tek yerde nöbet tutar. "
                   "**Yayınla** kutulardaki seçimi önce kaydeder.")
        aktif = [int(x) for x in ogr["id"]]
        with st.container(border=True):
            secim = {}
            sekmeler = st.tabs([eg.GUNLER[g] for g in range(G)])
            for g in range(G):
                with sekmeler[g]:
                    for y in yerler.itertuples():
                        varsayilan = [o for o in mevcut.get((g, int(y.id)), []) if o in oad]
                        secim[(g, int(y.id))] = st.multiselect(y.ad, sorted(set(aktif) | set(varsayilan), key=lambda o: oad.get(o, "")),
                                                               default=varsayilan, format_func=lambda o: oad.get(o, "?"), key=f"eg_nb_{cid}_{g}_{y.id}" + kys.G())
            if st.button("Çizelgeyi kaydet", key=f"eg_nb_kaydet|{cid}"):
                if kys.dene(eg.nobet_cizelge_yaz, con, kys.K(), int(cid), secim, basari="Nöbet çizelgesi kaydedildi.")[0]:
                    kys.yenile()
    tum_yer = eg.nobet_yerleri(con, sube, hepsi=True).set_index("id")["ad"].to_dict()
    yer_ids = list(dict.fromkeys(list(yerler["id"].astype(int)) + [y for (_, y) in mevcut]))
    st.dataframe(pd.DataFrame({eg.GUNLER[g]: [", ".join(oad.get(o, "?") for o in mevcut.get((g, y), [])) for y in yer_ids] for g in range(G)},
                              index=[tum_yer.get(y, "?") for y in yer_ids]), width="stretch")
    haft, eksik = eg.haftalik_nobet(con, sube, int(cid))
    if haft:
        at = eg.atamalar(con, sube)
        ders = at.groupby("ogretmen_id")["saat"].sum().to_dict() if not at.empty else {}
        tablo = pd.DataFrame([{"Öğretmen": oad.get(o, "?"), "Haftalık ders": int(ders.get(o, 0)), "Haftalık nöbet": n, "Toplam": int(ders.get(o, 0)) + n,
                               "Durum": f"⚠️ nöbet dahil {eg.NOBET_SINIR} saat aşılıyor" if int(ders.get(o, 0)) + n > eg.NOBET_SINIR else ""}
                              for o, n in sorted(haft.items(), key=lambda x: oad.get(x[0], ""))])
        st.markdown("**Öğretmen başına haftalık nöbet** (ders = Ders atamaları)")
        st.dataframe(tablo, hide_index=True, width="stretch")
    if eksik:
        st.warning(f"{eksik} nöbetin saati bilinmiyor (kurum ayarı ve yer saati boş).")
    if not _yaz():
        return
    if taslak:
        c = st.columns([1.5, 1, 1])
        bugun = date.today()
        pzt = bugun + timedelta(days=(7 - bugun.weekday()) % 7)
        bas = c[0].date_input("Başlangıç (Pazartesi)", pzt, format="DD.MM.YYYY", key=f"eg_nb_bas|{cid}")
        c[1].write("")
        if c[1].button("Yayınla", type="primary", key=f"eg_nb_yayinla|{cid}"):
            def kaydet_yayinla(c_on, k_, cid_, bas_):
                if secim is not None:
                    eg.nobet_cizelge_yaz(c_on, k_, cid_, secim)
                return eg.nobet_yayinla(c_on, k_, cid_, bas_)
            if kys.dene(kaydet_yayinla, con, kys.K(), int(cid), bas, basari="Nöbet çizelgesi yayınlandı.")[0]:
                kys.yenile()
        c[2].write("")
        if c[2].button("Taslağı sil", key=f"eg_nb_sil|{cid}"):
            if kys.dene(eg.nobet_cizelge_sil, con, kys.K(), int(cid), basari="Taslak silindi.")[0]:
                st.session_state.pop("eg_nb_secili", None)
                kys.yenile()
    else:
        st.caption("Yayındaki çizelge değiştirilmez.",
                   help="Değişiklik için “Yeni nöbet çizelgesi”nden bu çizelgeyi kopyalayıp taslakta düzenleyin ve yeni başlangıç tarihiyle yayınlayın.")


def _gunun_nobeti(con, sube):
    gun = st.date_input("Gün", date.today(), format="DD.MM.YYYY", key="eg_nb_gun")
    if eg.gecerli_nobet_cizelgesi(con, sube, gun) is None:
        kys.bos_durum("Bu tarihte geçerli (yayınlanmış) nöbet çizelgesi yok.", "Nöbet çizelgesi hazırla", "egprog", "Nöbet çizelgesi",
                      izin="egitim_yaz", anahtar="bos_eg_nobet",
                      yoksa="Bu tarihte geçerli (yayınlanmış) nöbet çizelgesi yok. “Ders programı › Nöbet çizelgesi” sekmesinden hazırlanıp yayınlanır.")
        return
    nb = eg.nobet_gunu(con, sube, gun)
    if nb.empty:
        st.info("Bu gün nöbet yok (tatil, hafta sonu ya da çizelgede o güne nöbet yazılmamış).")
        return
    if eg.nobet_saati_ayari(con, sube) is None and nb["saat"].isna().any():
        st.warning("Bir günlük nöbetin ders saati girilmedi (Ders programı › Nöbet çizelgesi); girilene dek nöbet ödenmez.")
    st.dataframe(pd.DataFrame({"Nöbet yeri": nb["yer"], "Nöbetçi öğretmen": nb["asil"], "Saat": nb["saat"].map(lambda x: "–" if pd.isna(x) else int(x)),
                               "Durum": nb["durum"]}), hide_index=True, width="stretch")
    st.caption("Nöbet, programdaki gibi tutulmuş sayılır. Tam gün yok yazılan öğretmenin nöbeti ödenmez. Yalnız farklı olanı işleyin.")
    if not _yaz():
        return
    st.markdown("**Nöbeti işle**")
    sira = list(range(len(nb)))
    c = st.columns([2, 1.6, 2, 1])
    i = c[0].selectbox("Nöbet", sira, key=f"eg_nb_i|{gun}", format_func=lambda j: f"{nb.loc[j, 'yer']} – {nb.loc[j, 'asil']}")
    r = nb.loc[i]
    secenek = ["programdaki gibi", "tutulmadi", "ikame"]
    islem = c[1].selectbox("Sonuç", secenek, key=f"eg_nb_islem|{gun}|{i}", index=secenek.index(r["islem"]) if r["islem"] in secenek else 0,
                           format_func=lambda x: {"programdaki gibi": "Tutuldu (programdaki gibi)", **eg.NOBET_ISLEMLERI}[x])
    ikame = None
    if islem == "ikame":
        ogr = eg.liste(con, sube, "ogretmen")
        adaylar = [int(x) for x in ogr["id"] if int(x) != int(r["asil_id"])]
        oad = ogr.set_index("id")["ad"].to_dict()
        ikame = c[2].selectbox("Nöbeti tutan öğretmen", adaylar, key=f"eg_nb_ikame|{gun}|{i}", format_func=lambda o: oad.get(o, "?"),
                               index=adaylar.index(int(r["ikame_id"])) if r["ikame_id"] and not pd.isna(r["ikame_id"]) and int(r["ikame_id"]) in adaylar else 0)
    c[3].write("")
    if c[3].button("Kaydet", key=f"eg_nb_kaydet|{gun}"):
        if kys.dene(eg.nobet_islem_yaz, con, kys.K(), sube, gun, int(r["yer_id"]), int(r["asil_id"]), None if islem == "programdaki gibi" else islem,
                    ikame, basari="Nöbet işlendi.")[0]:
            kys.yenile()
