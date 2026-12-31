"""Kurum / şube adı (bütçe birimi) – adın kullanıldığı yerler, ad denetimi ve adın iki veri tabanında birlikte değişmesi (V.1.2.1).

Kural: başka bir birimin adı hiçbir yolla verilemez (birleştirme yoktur); adın geçtiği tek bir kayıt ya da bir vergi numarasına kayıtlı kurum adı
(`kurum_adlari`, faturası olmasa da) bile yeter; büyük / küçük harf, noktalama ve boşluk ayırmaz (gruplama.ad_anahtari).
Ad değişikliği addaki bütün kayıtları taşır ve iki dosyada (faturalar.db, kayit.db) ya bütünüyle yapılır ya hiç yapılmaz.
İkinci dosya yazılamazsa iş yarım kalır: her sayfada yeniden denenir, bitene kadar o adlarda yazma kapalıdır (yarim_denetle).
Birim adı tutan yeni bir sütun eklenince ANALIZ listesine (kayıt bölümünde `kayit_vt.birim_izleri` ve `birim_tasi`'ya) eklenir;
testler şemayı tarayıp listede olmayan sütunda durur."""
import json
import sqlite3
from datetime import datetime

import gruplama as g

TASIMA_AYARI = "birim_tasima"            # iki dosyadan yalnız birine yazılabilmiş ad değişikliği (açılışta tamamlanır)
BILGI_AYARI = "birim_tasima_bilgi"       # tamamlanan yarım işin yöneticiye bir kez gösterilecek satırı
SAHIP_NOTU = "birim_sahip_notu"          # eski biçimli yedekten dönüşte sahibi denetlenemeyen adlar: yönetici “Anladım” diyene kadar ana sayfada
MESGUL = "Kayıt bölümünün dosyası şu anda başka bir işlemde. Hiçbir değişiklik kaydedilmedi; birkaç dakika sonra yeniden deneyin."

_BEYAN = "(SELECT m.vkn FROM muhtasar m WHERE m.id = t.muhtasar_id)"
# (tablo, sütun, ekrandaki adı, kaydın ait olduğu vergi numarası – kayıtta yoksa None)
ANALIZ = (
    ("faturalar", "birim", "alış faturası", "t.alici_vkn"),
    ("satirlar", "birim", "fatura satırı", "(SELECT f.alici_vkn FROM faturalar f WHERE f.uuid = t.fatura_uuid)"),
    ("satis_faturalar", "birim", "satış faturası", "t.satici_vkn"),
    ("sube_kurallari", "sube", "şube tanımı", "t.vkn"),
    ("sube_serileri", "sube", "fatura serisi eşlemesi", "t.vkn"),
    ("sube_firmalari", "sube", "firma kuralı", "t.vkn"),
    ("muhtasar_calisan", "birim", "beyannamedeki personel", _BEYAN),
    ("muhtasar", "kira_birimi", "beyannamedeki kira", "t.vkn"),
    ("isyeri_sube", "birim", "işyeri eşlemesi", "(SELECT MIN(m.vkn) FROM muhtasar_calisan c JOIN muhtasar m ON m.id = c.muhtasar_id WHERE c.isyeri = t.isyeri)"),
    ("kisi_sube", "birim", "kişi eşlemesi", None),
    ("personel_ek", "birim", "ek personel gideri", None),
    ("kurum_bilgileri", "birim", "kurum bilgisi", None),
    ("butce_planlari", "birim", "bütçe planı", None),
    ("kayit_takip", "birim", "kayıt takibi", None),
    ("kurum_sozlesmeleri", "birim", "sözleşme takibi", None),
    ("sabit_kural", "birim", "demirbaş kuralı", None),
)
BIRIMLI_IKAZ = ("kapasite", "parcali", "parcali3", "yilsonu", "yeni", "sicrama", "mukerrer", "yogunlasma")          # ikaz_durum anahtarı “tür|birim|…” olan türler (ikaz.py)
KURUM_ADI = "kurum_adlari"               # vergi numarasına kayıtlı kısa ad: faturası olmayan kurumun adı da ayrılmıştır
TANIM = ("sube_kurallari", "sube_serileri", "sube_firmalari")      # şube tanımı ekranının kendi tabloları: tanim_yaz günceller
KAPALI = "kapalı ay kaydı"
BEKLEYEN = False                         # yarım kalmış ad değişikliği var: vt.baglan her bağlantıda yeniden dener


def _vt():
    import veritabani
    return veritabani


def _kayit():
    """(kayit_vt, kayit.db yolu); kayıt bölümü ya da dosyası yoksa (None, None)."""
    vt = _vt()
    kv, yol = vt._kayit_vt(), vt.VERI_KLASORU / "kayit.db"
    return (kv, yol) if kv and yol.exists() else (None, None)


def izler(con, ad, kc=None, kart=False):
    """Adın geçtiği kayıtlar: [{"tablo", "yer", "ad" (kayıttaki yazılışı), "vkn" (belli değilse None), "adet"}]. kc: kayit.db bağlantısı;
    kart: kayıt bölümünde sahip, analizde hiç geçmese de şirket kartındaki vergi numarasından okunur."""
    k = g.ad_anahtari(ad)
    sonuc = [{"tablo": KURUM_ADI, "yer": "kayıtlı kurum adı", "ad": a, "vkn": str(v).strip(), "adet": 1}
             for v, a in con.execute(f"SELECT vkn, ad FROM {KURUM_ADI}") if g.ad_anahtari(a) == k]
    for tablo, sutun, yer, sahip in ANALIZ:
        adlar = [a for a, in con.execute(f"SELECT DISTINCT {sutun} FROM {tablo} WHERE {sutun} IS NOT NULL AND {sutun} <> ''") if g.ad_anahtari(a) == k]
        for a in adlar:
            for v, n in con.execute(f"SELECT NULLIF(TRIM(COALESCE({sahip or 'NULL'}, '')), ''), COUNT(*) FROM {tablo} t WHERE t.{sutun} = ? GROUP BY 1", [a]):
                sonuc.append({"tablo": tablo, "yer": yer, "ad": a, "vkn": v, "adet": n})
    if kc is not None:
        sonuc += _vt()._kayit_vt().birim_izleri(kc, con, k, kart)
    return sonuc


def bilinen_vknler(con):
    """Analizde kurum olarak geçen vergi numaraları."""
    return {str(v).strip() for v, in con.execute(
        "SELECT alici_vkn FROM faturalar UNION SELECT satici_vkn FROM satis_faturalar UNION SELECT vkn FROM sube_kurallari "
        "UNION SELECT vkn FROM muhtasar UNION SELECT vkn FROM kurum_adlari") if v and str(v).strip()}


# ---------------------------------------------------------------- ad denetimi
def _yerler(iz):
    say = {}
    for i in iz:
        say[i["yer"]] = say.get(i["yer"], 0) + i["adet"]
    return ", ".join(f"{n} {y}" for y, n in say.items())


def _ret(yeni, iz, neden, ne_yap):
    vknler = sorted({i["vkn"] for i in iz if i["vkn"]})
    kimin = f" Vergi numarası: {', '.join(vknler)}." if vknler else ""
    return ValueError(f"“{yeni}” adı verilemedi: {neden} (bulunan: {_yerler(iz)}).{kimin} Hiçbir değişiklik kaydedilmedi. {ne_yap}")


FARKLI_AD = ("Farklı bir ad yazın. İki şubenin adı yer değiştirecekse üç adımda yapın, her adımda kaydedin: önce öbür şubeye geçici bir ad verin, "
             "sonra bu adı yazın, sonra geçici adı düzeltin.")
SAHIPSIZ = ("Bu kayıtların hangi kuruma ait olduğu belli değil. Kayıt ayarları › Kurum'da şirket kartına vergi numarasını yazıp yeniden deneyin "
            "ya da farklı bir ad yazın.")


def denetle(con, kc, eski, yeni, kendi, sube):
    """Ad verilebilir mi; verilemezse ValueError. eski: None = yeni şube. kendi: adı alacak kurumun vergi numaraları. sube: şube tanımı ekranından."""
    vt = _vt()
    if g.ad_anahtari(yeni).startswith(g.ad_anahtari(vt.sb.BELIRSIZ_ONEK)):
        raise ValueError(f"Ad “{vt.sb.BELIRSIZ_ONEK}” ile başlayamaz.")
    iz = [i for i in izler(con, yeni, kc) if not (i["tablo"] == KURUM_ADI and i["vkn"] in kendi)]          # kurumun kendi kayıtlı adı engel değildir
    if eski is not None and g.ad_anahtari(eski) == g.ad_anahtari(yeni):      # yalnız harf / boşluk / noktalama değişikliği
        baska = [i for i in iz if i["ad"] != eski and not (not sube and i["tablo"] in TANIM and i["vkn"] in kendi)]
        if baska:
            raise _ret(yeni, baska, f"bu adın başka bir yazılışı (“{baska[0]['ad']}”) ayrı bir birim olarak kayıtlı", FARKLI_AD)
        return
    if eski is not None and sube and all(i["tablo"] in (*TANIM, KURUM_ADI) for i in izler(con, eski, kc)):
        eski = None                      # adı değişen şubenin hiçbir kaydı yok: taşınacak bir şey yok, yeni şube gibidir
    if eski is None:
        yabanci = [i for i in iz if i["vkn"] and i["vkn"] not in kendi]
        if yabanci:
            raise _ret(yeni, yabanci, "bu ad başka bir kurumun kayıtlarında kullanılıyor", FARKLI_AD)
        belirsiz = [i for i in iz if not i["vkn"]]
        if any(i["yer"] == KAPALI for i in belirsiz):
            raise _ret(yeni, belirsiz, "bu adla kapatılmış ay var", FARKLI_AD if any(i.get("alici") for i in belirsiz) else SAHIPSIZ)
        if belirsiz and not _bilgiler_kendinin(con, yeni, iz, kendi):
            raise _ret(yeni, belirsiz, "bu ad, hangi kuruma ait olduğu yazmayan kayıtlarda kullanılıyor", SAHIPSIZ if all(i.get("kayit") for i in belirsiz) else
                       "Farklı bir ad yazın.")
        return
    if not sube:                         # kurumun kendi, henüz ayrılmamış şube tanımı
        iz = [i for i in iz if not (i["tablo"] in TANIM and i["vkn"] in kendi)]
    if iz and all(i.get("kayit") and i["vkn"] in kendi for i in iz):
        return                           # önceki sürümden kalan kendi kaydı: analizde izi yok, kapalı ayın faturaları bu kurumun
    if iz:
        sahipsiz = all(i.get("kayit") and not i["vkn"] and not i.get("alici") for i in iz)
        raise _ret(yeni, iz, "bu ad başka bir kurumun kayıtlarında kullanılıyor" if any(i["vkn"] and i["vkn"] not in kendi for i in iz) else "bu ad kullanılıyor",
                   SAHIPSIZ if sahipsiz else FARKLI_AD)


def _bilgiler_kendinin(con, ad, iz, kendi):
    """Sahibi yazmayan kayıtlar (ek personel gideri, bütçe planı, şube bağı …; kapalı ay değil) bu kurumun mu: ad zaten kurumun kendi kayıtlarında
    geçiyor, kurum bu şubeyi önce kullanıp silmiş ya da programda başka kurum yok."""
    if any(i["vkn"] in kendi for i in [*iz, *izler(con, ad)]):
        return True
    k = g.ad_anahtari(ad)
    if any(v in kendi and g.ad_anahtari(a) == k for v, a in con.execute("SELECT hedef, onceki FROM islem_gunlugu WHERE islem = 'Şube silindi'")):
        return True
    return bilinen_vknler(con) <= kendi


def _kapsam(con, kc, eski, vkn):
    """Taşınacak kayıtlar: {"hepsi": bool, "sirketler": None (hepsi) | [no], "kalan": eski adda kalan sahipsiz kayıtlar}. vkn None: kurum yolu."""
    iz = izler(con, eski, kc)
    iz = [i for i in iz if i["ad"] == eski and i["tablo"] != KURUM_ADI]
    if vkn is None or not any(i["vkn"] and i["vkn"] != vkn for i in iz):
        return {"hepsi": True, "sirketler": None, "kalan": []}
    sahipsiz = [i for i in iz if not i["vkn"]]
    karisik = {a: v for i in sahipsiz for a, v in (i.get("alici") or {}).items() if set(v) != {vkn}}
    if karisik:
        aylar, digerleri = ", ".join(f"{a[5:7]}/{a[:4]}" for a in sorted(karisik)), ", ".join(sorted({v for x in karisik.values() for v in x} - {vkn}))
        raise ValueError(f"“{eski}” adı değiştirilemedi: kapatılmış {aylar} ayında bu şubede başka bir kuruma kesilmiş fatura var (vergi numarası: {digerleri}). "
                         f"Kapalı ayın rakamı değişmediği için ad değişince tutarı iki kez sayılırdı. Hiçbir değişiklik kaydedilmedi. Önce Yönetici {aylar} ayının "
                         "kilidini açsın. Sonra faturanın şubesini düzeltin (fatura başka kurumunsa) ya da doğrudan adı değiştirin; ardından “Faturaları işle”ye "
                         "basıp ayı yeniden kapatın.")
    if any(i["yer"] == KAPALI for i in sahipsiz):
        raise ValueError(f"“{eski}” adı değiştirilemedi: bu adı başka bir kurum da kullanıyor ve kapatılmış ayların hangi kuruma ait olduğu belli değil. "
                         "Hiçbir değişiklik kaydedilmedi. Kayıt ayarları › Kurum'da şirket kartına vergi numarasını yazıp yeniden deneyin.")
    return {"hepsi": False, "sirketler": sorted({i["sirket"] for i in iz if i.get("kayit") and i["vkn"] == vkn}), "kalan": sahipsiz}


def _kapali_cakisma(con, kc, eski, yeni, sirketler, ayirma):
    """İki adın aynı ayı ayrı ayrı kapatılmışsa ValueError: kapalı ayın saklanan rakamı hiçbir yolda değişmez."""
    if kc is None:
        return
    aylar = _vt()._kayit_vt().birim_cakisan_aylar(kc, eski, yeni, sirketler)
    if not aylar:
        return
    import butce_takip as bt
    import donem as dn
    from analiz import tl

    def tutar(birim, ay):
        d = int(ay[:4]) - (ay[5:7] < "09")
        i = [f"{d + (m < 9)}-{m:02d}" for m in (9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8)].index(ay)
        return sum(v[i] or 0 for v in bt.aylik_gider(con, birim, d, "2099-12").values())
    satir = "; ".join(f"{a[5:7]}/{a[:4]}: “{eski}” {tl(tutar(eski, a), 2)} TL, “{yeni}” {tl(tutar(yeni, a), 2)} TL" for a in aylar)
    if ayirma:
        raise ValueError(f"Şubelere ayrılmadı: kurumun (“{eski}”) ve ilk sıradaki şubenin (“{yeni}”) aynı ayı ayrı ayrı kapatılmış – {satir}. Kapalı ayın "
                         "rakamı değişmediği için ikisi birleştirilemez. Hiçbir değişiklik kaydedilmedi. İlk sıraya kapatılmış ayı olmayan bir şube yazıp "
                         "yeniden deneyin ya da Ay kapanışı'nda bu ayı açın, şubelere ayırın, sonra ayı yeniden kapatın.")
    raise ValueError(f"“{yeni}” adı verilemedi: iki adın aynı ayı ayrı ayrı kapatılmış – {satir}. Kapalı ayın rakamı değişmediği için ikisi "
                     f"birleştirilemez. Hiçbir değişiklik kaydedilmedi. {FARKLI_AD}")


# ---------------------------------------------------------------- taşıma
def analizde_tasi(con, eski, yeni, vkn=None):
    """Analiz veri tabanındaki kayıtlar yeni ada geçer (commit etmez). vkn: yalnız sahibi bu vergi numarası olan kayıtlar; None: addaki her şey."""
    for tablo, sutun, _, sahip in ANALIZ:
        if tablo in TANIM or (vkn and not sahip):
            continue
        kosul = f" AND rowid IN (SELECT t.rowid FROM {tablo} t WHERE t.{sutun} = ? AND TRIM(COALESCE({sahip}, '')) = ?)" if vkn else ""
        # kurum_bilgileri: yeni adda aynı yılın bilgisi zaten varsa o satır eski adda kalır (silinmez, birincil anahtar çakışmaz)
        con.execute(f"UPDATE {'OR IGNORE ' if tablo == 'kurum_bilgileri' else ''}{tablo} SET {sutun} = ? WHERE {sutun} = ?" + kosul,
                    [yeni, eski] + ([eski, vkn] if vkn else []))
    if not vkn:
        con.execute("UPDATE OR IGNORE ikaz_durum SET anahtar = REPLACE(anahtar, ?, ?) WHERE instr(anahtar, ?)", [f"|{eski}|", f"|{yeni}|", f"|{eski}|"])


def degistir(con, adlar, vkn=None, yeni_subeler=(), once=None, sonra=None, ayirma=False):
    """Adları değiştirir: önce hepsi denetlenir, sonra iki veri tabanı tek işlem gibi yazılır. adlar: [(eski, yeni)]. vkn: şube yolu (kurumun vergi
    numarası); None: kurum yolu. yeni_subeler: aynı kayıtta eklenen şube adları. once / sonra: aynı işlemde analiz veri tabanına yazan işlevler.
    ayirma: ilk “Şubelere ayır” (yeni ad kurumun kendi şube tanımıdır). Olmazsa ValueError ve iki dosya da aynı kalır.
    Dönen: eski adda bırakılan sahipsiz kayıtların notu ('' = yok)."""
    vt = _vt()
    vt.sb.ad_zinciri_denetle(adlar)
    if con.in_transaction:
        con.commit()
    try:
        tamamla(con)
    except sqlite3.Error:
        con.rollback()
        raise ValueError(yarim_iletisi(con) + " Hiçbir değişiklik kaydedilmedi.") from None
    kv, yol = _kayit()
    kc = None
    if kv:
        kc = sqlite3.connect(str(yol), timeout=15)
        if not kv.birim_hazir_mi(kc):
            kc.close()
            kc = None

    def denetim():
        planlar = []
        for ad in yeni_subeler:
            denetle(con, kc, None, ad, {vkn}, True)
        for eski, yeni in adlar:
            kendi = {vkn} if vkn else {v for v, in con.execute("SELECT alici_vkn FROM faturalar WHERE birim = ? UNION SELECT satici_vkn FROM satis_faturalar "
                                                              "WHERE birim = ?", [eski, eski]) if v}
            denetle(con, kc, None if ayirma else eski, yeni, kendi, bool(vkn))
            k = _kapsam(con, kc, eski, vkn)
            _kapali_cakisma(con, kc, eski, yeni, k["sirketler"], ayirma)
            planlar.append((eski, yeni, k))
        return planlar

    try:
        denetim()                        # yazmadan önce: reddedilen işlemde iki dosyaya da dokunulmaz
        if adlar:
            vt.fis_kodlarini_sabitle(con)
        if con.in_transaction:
            con.commit()
        con.execute("BEGIN IMMEDIATE")
        try:
            if kc is not None:
                kc.execute("BEGIN IMMEDIATE")
            planlar = denetim()          # kilit alındıktan sonra yeniden: araya giren işlem sonucu değiştirmiş olabilir
            if once:
                once(con)
            for eski, yeni, k in planlar:
                analizde_tasi(con, eski, yeni, None if k["hepsi"] else vkn)
                if kc is not None:
                    kv.birim_tasi(kc, eski, yeni, k["sirketler"])
            if sonra:
                sonra(con)
            if kc is not None and planlar:
                vt.ayar_yaz(con, TASIMA_AYARI, json.dumps([[e, y, k["sirketler"]] for e, y, k in planlar], ensure_ascii=False))
            con.commit()                 # bundan sonra iş geri dönmez: kayıt tarafı yazılamazsa açılışta tamamlanır
        except BaseException:
            con.rollback()
            if kc is not None:
                kc.rollback()
            raise
        if kc is not None:
            try:
                kc.commit()
            except sqlite3.Error:
                kc.rollback()
                global BEKLEYEN
                BEKLEYEN = True          # sonraki bağlantı yarım işi tamamlar
                return YAZILAMADI
            con.execute("DELETE FROM ayar WHERE anahtar = ?", [TASIMA_AYARI])
            con.commit()
    except sqlite3.OperationalError as e:
        if con.in_transaction:
            con.rollback()
        if not vt.mesgul_mu(e):
            raise
        raise ValueError(MESGUL) from None
    finally:
        if kc is not None:
            kc.close()
    kalan = [(e, i) for e, _, k in planlar for i in k["kalan"]]
    if not kalan:
        return ""
    return (f"“{kalan[0][0]}” adını başka bir kurum da kullandığı için kime ait olduğu yazmayan {sum(i['adet'] for _, i in kalan)} kayıt eski adda kaldı "
            f"({_yerler([i for _, i in kalan])}).")


YAZILAMADI = ("Kayıt bölümünün dosyası yazılamadı (disk dolu olabilir ya da dosya başka bir programda açık). Ad değişikliğinin kalan yarısı yeniden "
              "denenir ve kendiliğinden tamamlanır; tamamlanana kadar fatura yüklenemez, kurum ya da şube adı değiştirilemez, bu adın faturaları ve ay kapanışı "
              "değiştirilemez.")


def yarim_planlar(con):
    """Yarım kalmış ad değişikliği: [[eski, yeni, şirketler]] ([] = yok)."""
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [TASIMA_AYARI]).fetchone()
    return json.loads(r[0]) if r else []


def yarim_iletisi(con):
    return ("Önceki ad değişikliği (" + ", ".join(f"“{e}” → “{y}”" for e, y, _ in yarim_planlar(con)) + ") henüz tamamlanmadı: kayıt bölümünün dosyası yazılamıyor. "
            "Rakamlar iki ada bölünmesin diye şu işler bekletiliyor: bütün kurumlarda fatura yükleme, kurum ve şube adı değişikliği, şubelere ayırma ve "
            "yedekten dönüş; bu iki adda ayrıca fatura düzeltme ve ay kapanışı. Dosya yazılabilir olunca ad değişikliği kendiliğinden tamamlanır ve bu işler "
            "açılır; ad değişikliğini yeniden yapmanız gerekmez. Diskte yer olduğundan ve dosyanın başka bir programda açık olmadığından emin olup sayfayı yenileyin.")


def yarim_notu(con):
    """Yarım iş dururken her sayfada görünen uyarı ('' = yok)."""
    return (yarim_iletisi(con) + " O zamana kadar tutarlar iki adda görünebilir.") if yarim_planlar(con) else ""


def yarim_denetle(con=None, birimler=None, sirket=None, kc=None):
    """Yarım iş dururken o adlara yazan işlem yapılmaz (KapaliAy): kayıt bölümü eski adı bildiği için kapalı ay koruması çalışmaz. birimler: işlemin
    dokunduğu adlar (None: hepsi); sirket + kc: kayıt şirketinin işi. con None: analiz veri tabanı açılır (açılırken yarım iş yeniden denenir)."""
    vt = _vt()
    if kc is not None:
        kayit_denetimi(kc)               # geri yüklenmiş kayıt yedeğinin bekleyen ad denetimi
        not_ = denetim_notu(kc)
        if not_:                         # ekrandaki şube seçimi eski adlarla yapılmıştı: işlem onunla sürmez
            raise vt.KapaliAy("Geri yüklenen kayıt yedeğindeki adlar bugünkü adlarla karşılaştırıldı. " + not_ + " Seçiminizi denetleyip işlemi yeniden yapın.")
    bag = con or vt.baglan()
    try:
        planlar = yarim_planlar(bag)
        if not planlar:
            return
        adlar = {a for e, y, _ in planlar for a in (e, y)}
        if sirket is not None:
            bagli = {b for b, in kc.execute("SELECT birim FROM subeler WHERE sirket_id = ? AND birim IS NOT NULL", [sirket])}
            ilgili = bool(bagli & adlar) or any(s and sirket in s for _, _, s in planlar)
        else:
            ilgili = birimler is None or bool(adlar & set(birimler))
        if ilgili:
            raise vt.KapaliAy(yarim_iletisi(bag))
    finally:
        if con is None:
            bag.close()


def tamamla(con, bekle=15):
    """Yarım kalmış ad değişikliğinin kayıt tarafını yazar (her ad değişikliğinden önce, açılışta ve yarım iş varken her bağlantıda; tekrarı
    zararsız). Dönen: tamamlandı mı. Yazılamazsa işaret kalır, hata çağırana gider. bekle: kayıt dosyası meşgulse beklenecek saniye."""
    global BEKLEYEN
    vt = _vt()
    BEKLEYEN = True
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [TASIMA_AYARI]).fetchone()
    if not r:
        BEKLEYEN = False
        return False
    planlar = json.loads(r[0])
    kv, yol = _kayit()
    if kv:
        kc = sqlite3.connect(str(yol), timeout=bekle)
        try:
            if kv.birim_hazir_mi(kc):
                kc.execute("BEGIN IMMEDIATE")
                for eski, yeni, sirketler in planlar:
                    kv.birim_tasi(kc, eski, yeni, sirketler)
                kc.commit()
        except BaseException:
            kc.rollback()
            raise
        finally:
            kc.close()
    metin = "Yarım kalan ad değişikliği tamamlandı: " + ", ".join(f"“{e}” → “{y}”" for e, y, _ in planlar) + "."
    con.execute("DELETE FROM ayar WHERE anahtar = ?", [TASIMA_AYARI])
    vt.ayar_yaz(con, BILGI_AYARI, metin)
    vt.gunluk(con, "Yarım kalan ad değişikliği tamamlandı", ", ".join(e for e, _, _ in planlar), None, ", ".join(y for _, y, _ in planlar), commit=False)
    con.commit()
    BEKLEYEN = False
    return True


def acilista(con):
    """Program açılışı ve yarım iş varken her bağlantı: yarım işi tamamlar; dosya yazılamazsa program durmaz, işaret kalır, sonra yeniden denenir."""
    try:
        tamamla(con, 2)
    except sqlite3.Error:
        if con.in_transaction:
            con.rollback()


def bilgi_al(con):
    """Tamamlanan yarım işin satırı ('' = yok); okununca silinir (bir kez gösterilir)."""
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [BILGI_AYARI]).fetchone()
    if not r:
        return ""
    con.execute("DELETE FROM ayar WHERE anahtar = ?", [BILGI_AYARI])
    con.commit()
    return r[0]


def sahip_notu(con):
    """Eski biçimli yedekten dönüşte sahibi denetlenemeyen adların notu ('' = yok); sahip_notu_kapat'a kadar durur."""
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [SAHIP_NOTU]).fetchone()
    return r[0] if r and r[0] else ""


def sahip_notu_kapat(con):
    con.execute("DELETE FROM ayar WHERE anahtar = ?", [SAHIP_NOTU])
    con.commit()


# ---------------------------------------------------------------- yeni yüklenen kurumun kısa adı
def bos_ad(con, vkn, unvan, digerleri):
    """Unvandan üretilen kısa ad; başka bir kurum kullanıyorsa unvanın sonraki kelimeleri, yetmezse “ (2)” eklenir. digerleri: aynı yüklemede
    başka kurumlara verilmiş adlar. Kayıt bölümünde başka bir şirketin (kartındaki vergi numarası) kullandığı ad da alınmıştır. Sahibi yazmayan kayıt
    engel sayılmaz: çoğu, kurumun faturası yüklenmeden önce girilmiş kendi bilgisidir."""
    vt = _vt()
    kisa = vt.kisa_kurum_adi(unvan)
    if not vkn:
        return kisa
    alinmis = {g.ad_anahtari(x) for x in digerleri}
    kv, yol = _kayit()
    kc = sqlite3.connect(str(yol), timeout=15) if kv else None
    try:
        if kc is not None and not kv.birim_hazir_mi(kc):
            kc.close()
            kc = None
        dolu = lambda ad: g.ad_anahtari(ad) in alinmis or any(i["vkn"] and i["vkn"] != vkn for i in izler(con, ad, kc, True))      # noqa: E731
        if not dolu(kisa):
            return kisa
        for n in range(4, len((unvan or "").split()) + 1):
            ad = vt.kisa_kurum_adi(unvan, n)
            if not dolu(ad):
                return ad
        return _ekli(kisa, dolu)
    finally:
        if kc is not None:
            kc.close()


def _ekli(ad, dolu):
    n = 2
    while dolu(f"{ad} ({n})"):
        n += 1
    return f"{ad} ({n})"


# ---------------------------------------------------------------- yedekten dönüş
def sahipler(con):
    """{ad anahtarı: adı kullanan vergi numaraları}."""
    sonuc = {}
    for tablo, sutun, sahip in [(KURUM_ADI, "ad", "t.vkn")] + [(t, s, v) for t, s, _, v in ANALIZ if v and t != "satirlar"]:
        for a, v in con.execute(f"SELECT DISTINCT t.{sutun}, TRIM(COALESCE({sahip}, '')) FROM {tablo} t WHERE t.{sutun} IS NOT NULL AND t.{sutun} <> ''"):
            if v:
                sonuc.setdefault(g.ad_anahtari(a), set()).add(v)
    return sonuc


def bugunku_adlar(con):
    """{vergi numarası: kurumun programdaki bugünkü adı}; yeni fatura da bu ada düşer (veritabani.SubeBulucu ile aynı sıra). Yedeğe de yazılır:
    yedekteki adların hangi kurumun olduğu yalnız bundan kesin bilinir."""
    adlar = dict(con.execute(f"SELECT vkn, ad FROM {KURUM_ADI}").fetchall())
    for tablo, sutun, kaynak in (("faturalar", "alici_vkn", "alıcı unvanı"), ("satis_faturalar", "satici_vkn", "satıcı unvanı")):
        for v, b in con.execute(f"SELECT {sutun}, birim FROM {tablo} WHERE birim_kaynak = ? AND {sutun} <> '' AND birim <> '' GROUP BY 1, 2 "
                                "ORDER BY COUNT(*) DESC, birim", [kaynak]).fetchall():
            adlar.setdefault(v, b)
    return adlar


def _yedek_satirlari(veri, tablo):
    """Yedekteki tablonun satırları sözlük olarak ([] = yedekte yok)."""
    t = veri["tablolar"].get(tablo) or {"sutunlar": [], "satirlar": []}
    return [dict(zip(t["sutunlar"], r)) for r in t["satirlar"]]


def gunluk_izi(con):
    """Yedeğe yazılan işaret: işlem günlüğünün son satırı [numara, zaman]. Dönüşte yedekten sonraki ad değişiklikleri buradan sonrası okunarak bulunur."""
    return list(con.execute("SELECT id, zaman FROM islem_gunlugu ORDER BY id DESC LIMIT 1").fetchone() or (0, ""))


def sonraki_ad_islemleri(con, iz, zaman):
    """Yedekten sonra günlüğe yazılmış ad işlemleri, sondan başa: [(işlem, hedef, önceki, yeni)]. iz: yedekteki işaret (yoksa ya da bu günlükten
    değilse yedeğin zamanı kullanılır)."""
    iz = iz or [0, ""]
    ayni = iz[0] and con.execute("SELECT 1 FROM islem_gunlugu WHERE id = ? AND zaman = ?", iz).fetchone()
    kosul, deger = ("id > ?", iz[0]) if ayni else ("zaman > ?", str(zaman or ""))
    return con.execute("SELECT islem, hedef, onceki, yeni FROM islem_gunlugu WHERE islem IN ('Kurumun adı değişti', ?, 'Şube tanımları kaydedildi') "
                       f"AND {kosul} ORDER BY id DESC", [SUBE_ADI_ISLEMI, deger]).fetchall()


SUBE_ADI_ISLEMI = "Şubenin adı değişti"


def subelerin_eski_adi(islemler, vkn, subeler):
    """{bugünkü şube adı: yedek alındığı andaki adı; None = o gün yoktu; '' = günlükten anlaşılamadı}. islemler: sonraki_ad_islemleri. Önceki sürümün
    günlüğünde yalnız şubelerin önceki ve yeni listesi vardır: listeden tek ad çıkıp tek ad girdiyse o şubenin adı değişmiştir."""
    ad, geri = {s: s for s in subeler}, {}
    liste = lambda m: set((m or "").split(", ")) - {""}          # noqa: E731
    for islem, hedef, onceki, yeni in islemler:
        if hedef != vkn or islem == "Kurumun adı değişti":
            continue
        if islem == SUBE_ADI_ISLEMI:             # aynı kaydın ad değişiklikleri birlikte geri alınır (kaydın liste satırı bunlardan önce yazılır)
            geri[yeni] = onceki
            continue
        o, y = liste(onceki), liste(yeni)
        cikan, giren, tam = o - y, y - o, max(len(onceki or ""), len(yeni or "")) < 300          # günlük uzun metni 300 harfte keser
        if not geri and cikan and tam and len(cikan) == len(giren) == 1:
            geri = {next(iter(giren)): next(iter(cikan))}
        bos = None if geri or not cikan and tam else ""
        ad = {s: geri[a] if a in geri else bos if a in giren else a for s, a in ad.items()}
        geri = {}
    return {s: geri.get(a, a) for s, a in ad.items()}


def baska_kurulumun(con, veri):
    """Yedek başka bir kurulumda alınmış olduğu kesin mi? Lisansın kabul edildiği an hem yedeğe hem o kurulumun işlem günlüğüne yazılır. Bu günlükte yoksa
    yedek başka yerdendir; yalnız program yedekten önce de bir yedeğe dönmüşse o an başka kurulumdan gelmiş olabilir, bir şey söylenemez."""
    anlar = set()
    for k, v in (veri.get("ayarlar") or {}).items():
        if k.startswith("lisans_kabul|"):
            try:
                anlar.add(str(json.loads(v)["tarih"]))
            except (ValueError, TypeError, KeyError):
                pass
    if not anlar or con.execute("SELECT 1 FROM islem_gunlugu WHERE islem = 'Yedekten geri yükleme' AND zaman <= ?", [str(veri.get("zaman") or "")]).fetchone():
        return False
    return not any(a in (y or "") for y, in con.execute("SELECT yeni FROM islem_gunlugu WHERE islem = 'Lisans kabul edildi'") for a in anlar)


def yedekteki_adlar(con, veri, bugun, islemler):
    """({vergi numarası: yedek alındığı andaki adı}, o günkü adı kanıtlanamayan vergi numaraları, faturası yedekten önce de yüklü olanlar). Yedekte yazmıyorsa (önceki sürümün yedeği) bugünkü
    addan, işlem günlüğündeki ad değişiklikleri sondan başa geri alınarak bulunur. Günlükte de yoksa: bugün kayıtlı adı olup yedekte olmayan kurumun
    adı yedekten sonra verilmiştir, önceki adı unvanından üretilen kısa addır. İlk faturası yedekten sonra yüklenen kurumun o gün adı yoktu; faturaların
    hepsi yedekten sonra yüklendiyse (yeni bilgisayar) bu ayrım yapılmaz."""
    adlar, kayitli = dict(veri.get("kurumlar") or {}), {r["vkn"]: r["ad"] for r in _yedek_satirlari(veri, KURUM_ADI)}
    zaman, belirsiz = str(veri.get("zaman") or ""), set()
    ilk = dict(con.execute("SELECT v, MIN(z) FROM (SELECT alici_vkn AS v, COALESCE(yuklenme_zamani, '') AS z FROM faturalar UNION ALL "
                           "SELECT satici_vkn, COALESCE(yuklenme_zamani, '') FROM satis_faturalar) GROUP BY v").fetchall())
    onceden = {v for v, z in ilk.items() if z < zaman}
    baska_yer = "kurumlar" not in veri and baska_kurulumun(con, veri)
    sonradan = {v for v, z in ilk.items() if z > zaman and v not in kayitli and v not in adlar} if onceden else set()
    if "kurumlar" not in veri:
        adlar = dict(bugun)
        for islem, _, eski, yeni in islemler:
            for v, a in adlar.items() if islem == "Kurumun adı değişti" else ():
                if a == yeni:
                    adlar[v] = eski
        vt, ak = _vt(), g.ad_anahtari
        # günlük bu adı o gün başka bir kurumun taşıdığını gösteriyor: adı yedekten önce de taşıdığı kanıtlanamayan kurum onu sonradan almıştır
        izli = {ak(a) for v, a in adlar.items() if a != bugun[v]}
        sonradan |= {v for v, a in adlar.items() if a == bugun[v] and ak(a) in izli and v not in kayitli and v not in onceden}
        # adı verilmiş kurum: kayıtlı adı var ya da yalnız satış faturası var (önceki sürüm onun adını kaydetmiyordu)
        verilmis = {v for v, in con.execute(f"SELECT vkn FROM {KURUM_ADI} UNION SELECT satici_vkn FROM satis_faturalar WHERE satici_vkn NOT IN "
                                            "(SELECT alici_vkn FROM faturalar WHERE alici_vkn IS NOT NULL)")}
        izsiz = {v: vt.kisa_kurum_adi(vt.sb.unvan(con, v)) for v, a in bugun.items() if v in verilmis and v not in kayitli and v not in sonradan and adlar[v] == a}
        izsiz = {v: a for v, a in izsiz.items() if ak(a) != ak(adlar[v])}
        dolu = {ak(a) for v, a in {**adlar, **kayitli}.items() if v not in izsiz and v not in sonradan}
        dolu |= {k for k in map(ak, izsiz.values()) if len({adlar[v] for v, a in izsiz.items() if ak(a) == k}) > 1}      # iki ayrı kurumun önceki adı olabilir
        gecen = {ak(r[s]) for t, s, _, _ in ANALIZ for r in _yedek_satirlari(veri, t) if r.get(s)}
        for v, a in izsiz.items():
            if ak(a) in gecen - dolu:
                adlar[v] = a
            else:
                belirsiz.add(v)
        # önceki adı bilinmeyenin unvanından çıkan adı bugün taşıyan kurum: o adı yedekten önce de taşıdığı kanıtlanamıyorsa bilgiler onun sayılmaz
        olasi = {ak(vt.kisa_kurum_adi(u)) for v in belirsiz for u, in con.execute(
            "SELECT DISTINCT alici_unvan FROM faturalar WHERE alici_vkn = ? UNION SELECT DISTINCT satici_unvan FROM satis_faturalar WHERE satici_vkn = ?", [v, v]) if u}
        belirsiz |= {v for v, a in adlar.items() if ak(a) in olasi and v not in kayitli and v not in onceden and a == bugun[v]}
        # yedek bu adın sahibini yazıyor ve o, yedekten önce burada yüklü değildi: adı bugün taşıyan başka kurum sahibi sayılmaz
        yazili = {}
        for v, a in [*kayitli.items(), *((r["vkn"], r["sube"]) for t in TANIM for r in _yedek_satirlari(veri, t))]:
            yazili.setdefault(ak(a), set()).add(v)
        belirsiz |= {v for v, a in adlar.items() if v not in kayitli and (s := yazili.get(ak(a))) and v not in s and (baska_yer or not s & onceden)}
    adlar.update(kayitli)
    belirsiz |= sonradan
    return {v: a for v, a in adlar.items() if v not in belirsiz}, belirsiz, set() if baska_yer else onceden


def donusu_hazirla(con, veri):
    """Yedek yazılmadan önce adlarını bugüne çevirir; canlı veriye dokunmaz. Dönen: (yazılacak yedek, kullanıcıya söylenecek not – '' = yok).
    - Kurum ya da şube yedekten sonra ad değiştirdiyse bugünkü adında kalır, yedekteki bilgileri de o adla gelir (bütün adlar birlikte çevrilir: iki
      kurum / şube adlarını değiş tokuş etmiş olabilir). Bir vergi numarasının tek adı kalır, yeni faturası da o ada düşer.
    - Bugünkü adı bulunamayan bir ad (silinmiş şube, faturası silinmiş kurum, sahibi yazmayan bilgi) bugün başkasınınsa ya da sahibi kanıtlanamıyorsa
      “ (2)” ekiyle kaydedilir: şüphede birleştirilmez, ayrılır.
    - Önceki sürümün yedeğinde sahibi bulunamayan ve bugün hiçbir yerde geçmeyen ad aynen kalır, söylenir.
    - Önceki sürümün yedeğindeki ad, faturaları yedekten sonra yüklenmiş bir kuruma yalnız adı tuttuğu için bağlandıysa (yeni bilgisayar, silinip yeniden
      yüklenen faturalar) kurum söylenir: yedekte vergi numarası yazmaz, aynı kısa adlı başka bir kurum olabilir. Başka kurulumda alındığı
      kesin olan yedekte (baska_kurulumun) bugünkü faturaların yükleme günü bir şey kanıtlamaz. Bu not “sahip_notu”nda da durur."""
    ak, bugun = g.ad_anahtari, bugunku_adlar(con)
    islemler = sonraki_ad_islemleri(con, veri.get("gunluk"), veri.get("zaman"))
    eskiden, belirsiz, onceden = yedekteki_adlar(con, veri, bugun, islemler)
    canli, ayrik_simdi = sahipler(con), {v for v, in con.execute("SELECT DISTINCT vkn FROM sube_kurallari")}
    ayrik_yedek = {r["vkn"] for r in _yedek_satirlari(veri, "sube_kurallari")}
    faturali = {v for v, in con.execute("SELECT alici_vkn FROM faturalar UNION SELECT satici_vkn FROM satis_faturalar")}
    sube_adi, kayip, subesi_degisen = {}, set(), set()          # {(vergi no, yedekteki şube adı): bugünkü adı}; bugün karşılığı olmayan şubeler
    for v in ayrik_simdi & ayrik_yedek:
        simdi = {s for s, in con.execute("SELECT sube FROM sube_kurallari WHERE vkn = ?", [v])}
        yedek = {r["sube"] for r in _yedek_satirlari(veri, "sube_kurallari") if r["vkn"] == v}
        eski_adi = subelerin_eski_adi(islemler, v, simdi)
        sube_adi.update({(v, e): s for s, e in eski_adi.items() if e in yedek})
        sube_adi.update({(v, s): s for s, e in eski_adi.items() if e is None and s in yedek and (v, s) not in sube_adi})      # silinip aynı adla yeniden açılmış
        kayip |= {(v, e) for e in yedek if (v, e) not in sube_adi}
        if any((v, e) in kayip for e in yedek) or simdi - {s for (w, _), s in sube_adi.items() if w == v}:
            subesi_degisen.add(v)
    yedek_sahip = {}                     # yedekteki ad anahtarı → vergi numaraları
    for v, a in [*eskiden.items(), *((r["vkn"], r["sube"]) for t in TANIM for r in _yedek_satirlari(veri, t))]:
        yedek_sahip.setdefault(ak(a), set()).add(v)
    adli = [(t, s) for t, s, _, _ in ANALIZ if t in veri["tablolar"]]        # yedeğin birim adı tutan tabloları
    gecen = {r[s] for t, s in adli for r in _yedek_satirlari(veri, t) if r.get(s)} | {b for l in ("elle_subeler", "liste_subeler") for _, b in veri.get(l, []) if b}
    parca = lambda r: str(r["anahtar"]).split("|")          # noqa: E731
    yalniz_ikaz = {p[1] for r in _yedek_satirlari(veri, "ikaz_durum") if len(p := parca(r)) > 2 and p[0] in BIRIMLI_IKAZ and p[1]} - gecen
    gecen |= yalniz_ikaz
    kayitli = {r["vkn"]: r["ad"] for r in _yedek_satirlari(veri, KURUM_ADI)}
    kv, yol = _kayit()
    kc = sqlite3.connect(str(yol), timeout=15) if kv else None
    try:
        if kc is not None and not kv.birim_hazir_mi(kc):
            kc.close()
            kc = None
        verilen, gecen_k = set(), {ak(x) for x in gecen}
        # sahibi yazmayan bilgi yedektekiyle değişecek: önceki dönüşte verilmiş “ (2)” adı yeniden kullanılır
        dolu = lambda ad: (ak(ad) in verilen or ak(ad) in yedek_sahip or ak(ad) in gecen_k      # noqa: E731
                           or any(i["vkn"] or i.get("kayit") or i["tablo"] not in veri["tablolar"] for i in izler(con, ad, kc)))
        hedef, tasinan, ekli, sahipsiz, tasinan_sube, ortak = {}, [], [], [], [], []          # hedef: {(vergi no, yedekteki ad): yazılacak ad}
        for v, ad in [*sorted(eskiden.items()), *sorted({(r["vkn"], r["sube"]) for t in TANIM for r in _yedek_satirlari(veri, t)}), *((None, x) for x in sorted(gecen))]:
            k, geciyor = ak(ad), ak(ad) in gecen_k or kayitli.get(v) == ad
            if (v, ad) in hedef:
                continue
            if v is None and k in yedek_sahip:
                if len({y for (_, e), y in hedef.items() if e == ad}) > 1:          # yedekte iki kurum aynı adı kullanıyormuş, bugün adları ayrı
                    hedef[v, ad] = _ekli(ad, dolu)
                    verilen.add(ak(hedef[v, ad]))
                    ortak.append((ad, hedef[v, ad]))
                continue
            if (v, ad) in sube_adi:
                hedef[v, ad] = sube_adi[v, ad]
                if hedef[v, ad] != ad:
                    tasinan_sube.append((v, ad, hedef[v, ad]))
                continue
            simdiki = bugun.get(v) if ad == eskiden.get(v) and v not in ayrik_simdi | ayrik_yedek else None
            if simdiki and v not in faturali and (canli.get(ak(simdiki), set()) - {v}) & faturali:          # adını bugün faturası olan başka bir kurum da taşıyor
                if geciyor:
                    hedef[v, ad] = _ekli(simdiki, dolu)
                    verilen.add(ak(hedef[v, ad]))
                    ekli.append((v, ad, hedef[v, ad]))
                    continue
            if simdiki:
                hedef[v, ad] = simdiki
                if simdiki != ad and geciyor:
                    tasinan.append((v, ad, simdiki))
                continue
            baska = canli.get(k, set()) - {v}
            if v is None:                # sahibi yazmıyor: adı bugün taşıyan kurum onu yedekten sonra almış ya da ne zaman aldığı kanıtlanamıyor
                baska = {x for x in baska if x in belirsiz or x in eskiden and ak(eskiden[x]) != k}
            if (v, ad) in kayip and v in canli.get(k, set()) or geciyor and baska and v not in canli.get(k, set()) and not baska & yedek_sahip.get(k, set()):
                hedef[v, ad] = _ekli(ad, dolu)
                verilen.add(ak(hedef[v, ad]))
                ekli.append((v, ad, hedef[v, ad]))
            else:
                hedef[v, ad] = ad
                if v is None and "kurumlar" not in veri and bugun and ad not in yalniz_ikaz and not izler(con, ad, kc):
                    sahipsiz.append(ad)
    finally:
        if kc is not None:
            kc.close()

    def cevir(ad, v=None):
        if not ad:
            return ad
        if (v, ad) in hedef:
            return hedef[v, ad]
        olasi = {(ak(e), y) for (_, e), y in hedef.items() if e == ad} or {(ak(e), y) for (_, e), y in hedef.items() if ak(e) == ak(ad) != ak(y)}
        return min(olasi)[1] if olasi else ad
    alici = dict(con.execute("SELECT uuid, alici_vkn FROM faturalar WHERE birim_kaynak IS NOT NULL")) if veri.get("elle_subeler") or veri.get("liste_subeler") else {}
    yeni = {**veri, "tablolar": dict(veri["tablolar"])}

    def yaz(tablo, cevrilen):
        t = veri["tablolar"][tablo]
        yeni["tablolar"][tablo] = {"sutunlar": t["sutunlar"], "satirlar": [[r.get(s) for s in t["sutunlar"]] for r in cevrilen]}
    for t, s in adli:
        yaz(t, [{**r, s: cevir(r.get(s), r.get("vkn") if t in TANIM else None)} for r in _yedek_satirlari(veri, t)])
    for l in ("elle_subeler", "liste_subeler"):
        if l in veri:
            yeni[l] = [[u, cevir(b, alici.get(u))] for u, b in veri[l]]
    if "ikaz_durum" in veri["tablolar"]:           # bu türlerin anahtarında ikinci parça birim adıdır (tür|birim|…)
        def ikaz_adi(p):
            return "|".join([p[0], cevir(p[1]), *p[2:]] if p[0] in BIRIMLI_IKAZ and len(p) > 2 else p)
        yaz("ikaz_durum", [{**r, "anahtar": ikaz_adi(parca(r))} for r in _yedek_satirlari(veri, "ikaz_durum")])
    # şubelere ayrılmış kurumun adı, aynı adlı şubesinin adı değişince değişmez
    son = {v: a if (v, a) in sube_adi and canli.get(ak(a), set()) <= {v} else cevir(a, v) for v, a in kayitli.items()}
    for v, a in con.execute(f"SELECT vkn, ad FROM {KURUM_ADI}"):       # yedekten sonra verilmiş ad: yedekte satırı yok diye kaybolmaz
        son.setdefault(v, a)
    for v, a, y in tasinan + ekli:
        if v and eskiden.get(v) == a:
            son[v] = y
    yeni["tablolar"][KURUM_ADI] = {"sutunlar": ["vkn", "ad"], "satirlar": [[v, a] for v, a in son.items()]}
    notlar = []
    if ekli:
        notlar.append("Yedekteki bazı adlar bugün başka bir kurumda ya da şubede kullanılıyor: kayıtlar karışmasın diye yedekten gelenler şu adla kaydedildi – "
                      + "; ".join(f"“{a}” → “{y}”" + (f" (vergi numarası {v})" if v else "") for v, a, y in ekli) + ".")
    if tasinan:
        notlar.append("Yedekteki adı bugünkünden farklı olan kurum bugünkü adında kaldı, yedekteki bilgileri de bu adla geldi – "
                      + "; ".join(f"yedekte “{a}”, şimdi “{y}” (vergi numarası {v})" for v, a, y in tasinan) + ".")
    if tasinan_sube:
        notlar.append("Yedekteki adı bugünkünden farklı olan şube bugünkü adında kaldı, yedekteki tanımı ve bilgileri de bu adla geldi – "
                      + "; ".join(f"yedekte “{a}”, şimdi “{y}” (vergi numarası {v})" for v, a, y in tasinan_sube) + ".")
    if ortak:
        notlar.append("Yedekte iki kurumun birlikte kullandığı adın bilgileri hangisine ait yazmıyor, ayrı adla kaydedildi – "
                      + "; ".join(f"“{a}” → “{y}”" for a, y in ortak) + ". Bu bilgileri ait olduğu kuruma elle girin.")
    denetlenemeyen = set()               # (yedekteki ad, yazıldığı ad, vergi no): sahibi yedekte yazmıyor, kurum yedekten önce burada yoktu
    if "kurumlar" not in veri:
        yazili = {(v, ak(a)) for v, a in [*kayitli.items(), *((r["vkn"], r["sube"]) for t in TANIM for r in _yedek_satirlari(veri, t))]}
        yeni_adlar = {ak(y) for _, _, y in ekli} | {ak(y) for _, y in ortak}
        for (v, a), y in hedef.items():
            if a in gecen and ak(y) not in yeni_adlar:
                denetlenemeyen |= {(a, y, x) for x in ({v} if v else canli.get(ak(y), set())) if x in canli.get(ak(y), set()) and x not in onceden and (x, ak(a)) not in yazili}
    if denetlenemeyen:
        yeni["sahip_notu"] = ("Bu yedek eski biçimde alındığı için adların hangi kuruma ait olduğu denetlenemedi. Yedekteki bilgiler adı tutan şu kurumlara bağlandı – "
                              + "; ".join(f"“{a}”" + (f" (şimdi “{y}”)" if y != a else "") + f" → {_vt().sb.unvan(con, x) or y} (vergi numarasının sonu {x[-4:]})"
                                          for a, y, x in sorted(denetlenemeyen))
                              + ". Kurum bu değilse bilgilerini Veri ve ayarlar › Kurum bilgileri'nden düzeltin.")
        notlar.append(yeni["sahip_notu"])
    ayrimi_degisen = sorted({v for v in ayrik_simdi ^ ayrik_yedek if v in bugun and v in eskiden} | subesi_degisen)
    if ayrimi_degisen:
        notlar.append("Şube tanımı yedekten sonra değişmiş kurumun (vergi numarası " + ", ".join(ayrimi_degisen) + ") faturaları bugünkü şubelerinde kaldı. "
                      "Veri ve ayarlar › Kurum bilgileri › Şubeler'de tanımı kontrol edin; tanım varsa “Şubelere ayır”a basın.")
    if sahipsiz:
        notlar.append("Şu adların hangi kuruma ait olduğu bu yedekten anlaşılamadı, bilgileri kendi adlarında kaldı: " + ", ".join(f"“{a}”" for a in sahipsiz)
                      + ". Bugünkü kurumlardan birinin eski adıysa bilgileri o kuruma elle girin.")
    if ekli or tasinan or tasinan_sube:
        notlar.append("Adı Veri ve ayarlar › Kurum bilgileri'nden değiştirebilirsiniz.")
    return yeni, " ".join(notlar)


# ---------------------------------------------------------------- kayıt yedeğinden dönüş
KAYIT_IZI = "birim_adlari_izi"           # kayıt yedeğinin içindeki ayar: o günkü adların sahibi
DENETIM_AYARI = "birim_denetimi_bekliyor"          # kayit.db ayarı: dönüşten sonra ad denetimi bekliyor
DENETIM_NOTU = "birim_denetimi_notu"


def kayit_izi(con):
    """Kayıt yedeğine yazılan iz: yedek anında hangi adı hangi vergi numarası kullanıyordu (dönüşte kayit_donusu okur)."""
    subeler = {}
    for v, s in con.execute("SELECT vkn, sube FROM sube_kurallari"):
        subeler.setdefault(v, []).append(s)
    return {"zaman": datetime.now().isoformat(timespec="seconds"), "gunluk": gunluk_izi(con), "adlar": {k: sorted(v) for k, v in sahipler(con).items()},
            "kurumlar": bugunku_adlar(con), "subeler": subeler}


def _onceki_baglar(yol):
    """Geri yüklemeden önceki kayıt dosyasından ({şube no: bağlı ad}, {(şirket, ad)}); dosya okunamıyorsa boş."""
    import guncelleme as gn
    try:
        c = gn.salt_okunur_baglan(yol)
        try:
            return dict(c.execute("SELECT id, birim FROM subeler").fetchall()), _kayit_vt_().birim_adlari(c)
        finally:
            c.close()
    except (sqlite3.Error, OSError, TypeError):
        return {}, set()


def _kayit_vt_():
    return _vt()._kayit_vt()


def _bugunku_adi(con, v, ad, iz, islemler, bugun, canli):
    """Kurumun (vergi numarası v) o günkü adının / şubesinin bugünkü adı; None = bugün karşılığı bilinmiyor. İkinci değer: ad bugün aynı kurumun başka
    bir şubesinde mi."""
    simdi = {s for s, in con.execute("SELECT sube FROM sube_kurallari WHERE vkn = ?", [v])}
    if not simdi:
        if canli.get(g.ad_anahtari(ad)) == {v}:          # ad bugün de yalnız bu kurumun
            return ad, False
        return (bugun.get(v) if not iz or v not in iz["subeler"] else None), False
    if iz and v not in iz["subeler"]:
        return None, False
    eski_adi = subelerin_eski_adi(islemler, v, simdi)
    for s, e in eski_adi.items():
        if e == ad:
            return s, False
    return None, eski_adi.get(ad) is not None


def kayit_donusu(con, kc, onceki, zaman):
    """Kayıt yedeği geri yüklendikten sonra: şube bağları, hatırlanan fatura seçimi ve kapalı ay kayıtları yedekteki kurum / şube adlarını taşır; ad o günden
    sonra değişmiş ya da başka kuruma verilmiş olabilir. Sahibinin bugünkü adı kanıtlanan kayıt o ada geçer; ad bugün başkasınınsa ve sahibinin adı
    kanıtlanamıyorsa “ (2)” ekiyle bırakılır (o bağın faturası işlenmez). Rakamlar değişmez. con: analiz veri tabanı (yalnız okunur), kc: geri yüklenmiş
    kayıt dosyası, onceki: geri yüklemeden önceki kopyası, zaman: yedekteki son işlem (izi olmayan önceki sürüm yedeği için). Commit etmez.
    Dönen: kullanıcıya söylenecek not ('' = yok)."""
    kv, ak = _kayit_vt_(), g.ad_anahtari
    r = kc.execute("SELECT deger FROM ayar WHERE anahtar = ?", [KAYIT_IZI]).fetchone()
    iz = json.loads(r[0]) if r and r[0] else None
    kc.execute("DELETE FROM ayar WHERE anahtar = ?", [KAYIT_IZI])
    adlar = kv.birim_adlari(kc)
    canli, bugun = sahipler(con), bugunku_adlar(con)
    if not adlar or not canli:
        return ""
    islemler = sonraki_ad_islemleri(con, iz and iz["gunluk"], iz["zaman"] if iz else zaman)
    onceki_sube, onceki_adlar = _onceki_baglar(onceki)
    sahip = kv._birim_sahipleri(kc, con, True)
    subesi = {}
    for i, s, b in kc.execute("SELECT id, sirket_id, birim FROM subeler WHERE birim IS NOT NULL AND birim <> ''"):
        subesi.setdefault((s, b), set()).add(i)
    hedef, kopuk = {}, set()             # {(şirket, yedekteki ad): bugünkü ad}; sahibi kanıtlanamayan ve bugün başkasında olan
    for s, ad in sorted(adlar):
        k, no = ak(ad), subesi.get((s, ad), set())
        bagli = {onceki_sube.get(i) for i in no}
        if not iz and (bagli == {ad} if no else (s, ad) in onceki_adlar):          # bağ yedekten beri değişmemiş
            continue
        v, onceki_bag = sahip(s, ad)[0], next(iter(bagli)) if len(bagli) == 1 else None          # aynı kayıt şubesinin dönüşten önceki bağı
        if iz and iz["adlar"].get(k):
            v = v if v in iz["adlar"][k] else iz["adlar"][k][0] if len(iz["adlar"][k]) == 1 else None
        if onceki_bag and v and v not in canli.get(ak(onceki_bag), set()):
            onceki_bag = None            # bağ sonradan başka kuruma çevrilmiş
        y, baska_sube = _bugunku_adi(con, v, ad, iz, islemler, bugun, canli) if v else (None, False)
        y = (y or onceki_bag) if iz else (onceki_bag or y)          # önceki sürümün yedeğinde günlüğün hangi satırının yedekten sonra olduğu kesin değildir
        if y and y != ad:
            hedef[s, ad] = y
        elif not v and iz and canli.get(k) == set(iz["adlar"].get(k, ())):          # adı yedekte birlikte kullananlar bugün de aynı
            continue
        elif not y and canli.get(k) and (baska_sube or v not in canli[k]):
            kopuk.add((s, ad))
    alinan = {(s, a) for s, a in adlar if (s, a) not in hedef and (s, a) not in kopuk}
    for x in sorted(hedef):              # iki ayrı kayıt tek ada birleşmez
        if (x[0], hedef[x]) in alinan:
            kopuk.add(x)
        alinan.add((x[0], hedef[x]))
    kullanilan = {ak(a) for _, a in adlar} | {ak(a) for a in hedef.values()}
    ekli = {}
    for x in sorted(kopuk):
        ekli[x] = hedef[x] = _ekli(x[1], lambda a: ak(a) in kullanilan or bool(izler(con, a, kc)))
        kullanilan.add(ak(hedef[x]))
    for n, ((s, ad), _) in enumerate(sorted(hedef.items())):          # adlar yer değiştirmiş olabilir: önce hepsi geçici ada
        kv.birim_tasi(kc, ad, f"⇄{n}", [s])
    for n, ((s, _), y) in enumerate(sorted(hedef.items())):
        kv.birim_tasi(kc, f"⇄{n}", y, [s])
    sirket, notlar = dict(kc.execute("SELECT id, ad FROM sirketler").fetchall()), []
    satir = lambda d: "; ".join(f"{sirket.get(s, s)}: yedekte “{a}”, şimdi “{y}”" for (s, a), y in sorted(d.items()))          # noqa: E731
    tasinan = {x: y for x, y in hedef.items() if x not in ekli}
    if tasinan:
        notlar.append("Adı yedektekinden farklı olan kurum ve şubelerin bütçe bağı bugünkü adıyla kuruldu – " + satir(tasinan) + ".")
    if ekli:
        notlar.append("Şu bütçe bağları kurulmadı, çünkü yedekteki adı bugün başka bir kurum ya da şube kullanıyor – " + satir(ekli) + ". Bu bağların faturaları işlenmez; "
                      "doğru kurumu Kayıt ayarları › Kurum › Bütçe bağı'ndan seçin.")
    bos = sorted({a for (s, a), no in subesi.items() if (s, a) not in hedef and ak(a) not in {ak(b) for b, in con.execute("SELECT DISTINCT birim FROM faturalar")}
                  and {onceki_sube.get(i) for i in no} - ({a, None} if iz else {a})})          # sahibi yazmayan yedekte dönüşten önce kaldırılmış bağ da söylenir
    if bos:
        notlar.append("Şu bütçe bağları yedekteki adda kaldı, bugün bu adda fatura yok: " + ", ".join(f"“{a}”" for a in bos)
                      + ". Kayıt ayarları › Kurum › Bütçe bağı'ndan denetleyin.")
    return " ".join(notlar)


DENETLENEMEDI = ("Geri yüklenen kayıt yedeğindeki kurum adları bugünkü adlarla karşılaştırılamadı (fatura analizinin dosyası okunamadı). Bir kurumun faturası başka "
                 "kurumun defterine yazılmasın diye bu adlara bağlı işlemler bekletiliyor. Program dosyaya ulaşınca karşılaştırma kendiliğinden "
                 "yapılır; sayfayı yenileyip yeniden deneyin.")


def denetim_iste(kc, onceki, zaman):
    """Geri yüklenen dosyaya, kullanılmadan önce ad denetiminin yapılacağı yazılır (program arada kapansa da unutulmaz)."""
    kc.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES (?, ?)", [DENETIM_AYARI, json.dumps([str(onceki), zaman])])
    kc.commit()


def kayit_denetimi(kc):
    """Bekleyen ad denetimini (denetim_iste) yapar ve yazar; notu denetim_notu verir. Yapılamazsa iş bekler ve KapaliAy yükselir: denetlenmemiş bağla ne
    fatura işlenir ne kapalı ay kaydı üretilir."""
    vt, oku = _vt(), lambda: kc.execute("SELECT deger FROM ayar WHERE anahtar = ?", [DENETIM_AYARI]).fetchone()          # noqa: E731
    if not oku():
        return
    con = None
    if kc.in_transaction:
        kc.commit()
    try:
        con = vt.baglan()
        kc.execute("BEGIN IMMEDIATE")
        r = oku()                        # başka bir bağlantı bu arada tamamlamış olabilir
        if r:
            not_ = kayit_donusu(con, kc, *json.loads(r[0]))
            kc.execute("DELETE FROM ayar WHERE anahtar = ?", [DENETIM_AYARI])
            if not_:
                kc.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES (?, ?)", [DENETIM_NOTU, not_])
        kc.commit()
    except Exception as e:               # hangi nedenle olursa olsun denetlenmemiş bağla yazılmaz
        if kc.in_transaction:
            kc.rollback()
        raise vt.KapaliAy(DENETLENEMEDI) from e
    finally:
        if con is not None:
            con.close()


def denetim_notu(kc):
    """Ad denetiminin kullanıcıya söylenecek notu ('' = yok); okununca silinir. Denetim hâlâ bekliyorsa nedeni."""
    if kc.execute("SELECT 1 FROM ayar WHERE anahtar = ?", [DENETIM_AYARI]).fetchone():
        return DENETLENEMEDI
    r = kc.execute("SELECT deger FROM ayar WHERE anahtar = ?", [DENETIM_NOTU]).fetchone()
    if r:
        kc.execute("DELETE FROM ayar WHERE anahtar = ?", [DENETIM_NOTU])
        kc.commit()
    return r[0] if r else ""
