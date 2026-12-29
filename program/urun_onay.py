# Tüm hakları Dijital Eğitim'e aittir.
import io
import zipfile
from datetime import date

import pandas as pd
import pandas_ayar

import kayit_sozlesme as ks
import kayit_vt as kv
import stok
from kayit_sozlesme import Hata

KATEGORI = "Kitap"
BASLIK = "KİTAP SATIŞI VELİ ONAY VE SATIŞ SÖZLEŞMESİ"
DURUMLAR = {"bekliyor": "İmza bekliyor", "imzali": "İmzalı onay alındı", "iptal": "İptal"}
TARAMA_EN_FAZLA = 5 * 1024 * 1024
_TARAMA_TURLERI = ((b"%PDF-", "pdf"), (b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpeg"))
MIME = {"pdf": "application/pdf", "png": "image/png", "jpeg": "image/jpeg"}

_TABLOLAR = (
    """CREATE TABLE IF NOT EXISTS st_kitap_onay (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), sube_id INTEGER,
    ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id), veli_id INTEGER, donem INTEGER NOT NULL, no TEXT NOT NULL,
    toplam INTEGER NOT NULL, durum TEXT NOT NULL DEFAULT 'bekliyor', hazirlayan TEXT, hazirlama TEXT NOT NULL,
    kaydeden TEXT, onay_zamani TEXT, tarama BLOB, tarama_tur TEXT, iptal_eden TEXT, iptal_zamani TEXT, iptal_nedeni TEXT, UNIQUE (sirket_id, no))""",
    """CREATE TABLE IF NOT EXISTS st_kitap_onay_kalem (
    onay_id INTEGER NOT NULL REFERENCES st_kitap_onay(id), sira INTEGER NOT NULL, urun_id INTEGER NOT NULL REFERENCES st_urunler(id),
    adet INTEGER NOT NULL, fiyat INTEGER NOT NULL, kdv_oran REAL NOT NULL DEFAULT 0, tutar INTEGER NOT NULL, PRIMARY KEY (onay_id, sira))""",
    "CREATE INDEX IF NOT EXISTS st_kitap_onay_ogrenci ON st_kitap_onay (ogrenci_id, donem, durum)",
)


def tablo_kur(con):
    for komut in _TABLOLAR:
        con.execute(komut)


def _tablo_var(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'st_kitap_onay'").fetchone() is not None


def kitap_mi(kategori):
    return stok.kitap_kategorisi_mi(kategori)


def donem_araligi(donem):
    return f"{int(donem)}-09-01", f"{int(donem) + 1}-08-31"


def _donem(tarih=None):
    t = tarih if isinstance(tarih, date) else date.fromisoformat(str(tarih)[:10]) if tarih else date.today()
    return kv.donem_bugun(t)


def donem_secenekleri(tarih=None):
    d = _donem(tarih)
    return [d, d + 1]


def varsayilan_donem(con, ogrenci_id, tarih=None):
    d = _donem(tarih)
    if ogrenci_id and con.execute("SELECT 1 FROM sozlesmeler WHERE ogrenci_id = ? AND donem = ? AND durum = 'onayli'", [int(ogrenci_id), d + 1]).fetchone():
        return d + 1
    return d


def _urun_bilgisi(con, sirket_id, urun_idler):
    if not urun_idler:
        return {}
    yer = ", ".join("?" for _ in urun_idler)
    return {r["id"]: r for r in con.execute(f"SELECT * FROM st_urunler WHERE sirket_id = ? AND id IN ({yer})", [sirket_id, *urun_idler])}


def _birlestir(kalemler):
    b = {}
    for urun_id, adet in kalemler or []:
        try:
            adet = int(adet)
        except (TypeError, ValueError):
            raise Hata("Adet tam sayı olmalı.")
        if adet < 0:
            raise Hata("Adet eksi olamaz.")
        if adet:
            b[int(urun_id)] = b.get(int(urun_id), 0) + adet
    return b


def kitap_kalemleri(con, sirket_id, kalemler):
    b = _birlestir(kalemler)
    u = _urun_bilgisi(con, sirket_id, list(b))
    return {i: a for i, a in b.items() if i in u and kitap_mi(u[i]["kategori"])}


def onayli_durum(con, ogrenci_id, donem):
    if not _tablo_var(con):
        return {}
    return {r[0]: (int(r[1]), int(r[2])) for r in con.execute(
        "SELECT k.urun_id, SUM(k.adet), MAX(k.fiyat) FROM st_kitap_onay_kalem k JOIN st_kitap_onay o ON o.id = k.onay_id "
        "WHERE o.ogrenci_id = ? AND o.donem = ? AND o.durum = 'imzali' GROUP BY k.urun_id", [ogrenci_id, donem])}


def teslim_edilen(con, ogrenci_id, donem):
    bas, son = donem_araligi(donem)
    return {r[0]: int(r[1] or 0) for r in con.execute(
        "SELECT k.urun_id, SUM(k.miktar - k.iade_miktar) FROM st_satis_kalem k JOIN st_satislar s ON s.id = k.satis_id "
        "WHERE s.ogrenci_id = ? AND s.durum <> 'iptal' AND s.tarih BETWEEN ? AND ? GROUP BY k.urun_id", [ogrenci_id, bas, son])}


def eksik_onay(con, sirket_id, ogrenci_id, kalemler, tarih=None):
    if not ogrenci_id:
        return []
    kitaplar = kitap_kalemleri(con, sirket_id, kalemler)
    if not kitaplar:
        return []
    donem = _donem(tarih)
    onaylanan, verilen, u = onayli_durum(con, ogrenci_id, donem), teslim_edilen(con, ogrenci_id, donem), _urun_bilgisi(con, sirket_id, list(kitaplar))
    gelecek = onayli_durum(con, ogrenci_id, donem + 1)
    eksik = []
    for urun_id, adet in kitaplar.items():
        etiket = u[urun_id]["ad"] + (f" – {u[urun_id]['beden']}" if u[urun_id]["beden"] else "")
        onayli, en_fiyat = onaylanan.get(urun_id, (0, 0))
        kalan = onayli - verilen.get(urun_id, 0)
        if adet > kalan:
            neden = "imzalı veli onayı yok" if not onayli else f"onaylanan {onayli} adetten {max(kalan, 0)} adet kaldı"
            if not onayli and urun_id in gelecek:
                neden = (f"imzalı onay {donem + 1}–{donem + 2} öğretim yılı için alınmış; o formla teslim 1 Eylül {donem + 1}'den itibaren yapılır. "
                         f"Kitap şimdi verilecekse {donem}–{donem + 1} öğretim yılı için form gerekir")
            eksik.append({"urun_id": urun_id, "etiket": etiket, "adet": adet, "onayli": onayli, "teslim": verilen.get(urun_id, 0),
                          "eksik_adet": adet - max(kalan, 0), "neden": neden})
        elif u[urun_id]["fiyat"] > en_fiyat:
            eksik.append({"urun_id": urun_id, "etiket": etiket, "adet": adet, "onayli": onayli, "teslim": verilen.get(urun_id, 0),
                          "eksik_adet": adet, "neden": f"fiyat formdaki fiyattan ({kv.tl(en_fiyat)} TL) yüksek; yeni form gerekir"})
    return eksik


def engel_iletisi(eksik):
    return ("Kitap teslimi için imzalı veli onayı gerekiyor: " + "; ".join(f"{e['etiket']} ({e['neden']})" for e in eksik)
            + ". “Kitap Satışı Veli Onay ve Satış Sözleşmesi”ni yazdırıp veliye imzalatın; imzalı form Kayıt ya da Muhasebe tarafından "
              "“İmzalı onay alındı” olarak kaydedilmeden kitap teslim edilemez.")


def denetle(con, sirket_id, ogrenci_id, kalemler, tarih=None):
    eksik = eksik_onay(con, sirket_id, ogrenci_id, kalemler, tarih)
    if eksik:
        raise Hata(engel_iletisi(eksik))


def _hazirlama_izni(k):
    for ad in ("satis_teslim", "tahsilat_yaz"):
        if kv.izin(k, ad):
            kv.izin_iste(k, ad)
            return
    raise kv.Yetkisiz(f"Bu işlem için yetkiniz yok ({kv.ROLLER.get((k or {}).get('rol'), 'giriş yapılmadı')}).")


@stok.butun
def form_hazirla(con, k, sirket_id, ogrenci_id, kalemler, tarih=None, donem=None):
    _hazirlama_izni(k)
    if not ogrenci_id:
        raise Hata("Veli onay formu için öğrenciyi seçin.")
    ogrenci_id = int(ogrenci_id)
    if ogrenci_id not in {r["id"] for r in stok.ogrenci_listesi(con, sirket_id, kv.sube_kisiti(con, k))}:
        raise Hata("Bu öğrenci için form hazırlanamaz (kayıtlı öğrenci değil ya da şubenizin dışında).")
    b = _birlestir(kalemler)
    if not b:
        raise Hata("Formda yer alacak en az bir kitap ve adet seçin.")
    u = _urun_bilgisi(con, sirket_id, list(b))
    satirlar = []
    for sira, (urun_id, adet) in enumerate(sorted(b.items()), 1):
        r = u.get(urun_id)
        if not r:
            raise Hata("Ürün bulunamadı.")
        if not kitap_mi(r["kategori"]):
            raise Hata(f"“{r['ad']}” kitap değil; veli onay formu yalnız “{KATEGORI}” kategorisindeki ürünler içindir.")
        if not r["aktif"]:
            raise Hata(f"“{r['ad']}” satışa kapalı.")
        if r["fiyat"] <= 0:
            raise Hata(f"“{r['ad']}” için satış fiyatı tanımlanmamış; muhasebeden fiyatın girilmesini isteyin.")
        if adet > 999:
            raise Hata("Adet 999'dan büyük olamaz.")
        satirlar.append((sira, urun_id, adet, int(r["fiyat"]), float(r["kdv_oran"] or 0), int(r["fiyat"]) * adet))
    o = con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone()
    if not o or not o["veli_id"]:
        raise Hata("Öğrencinin velisi tanımlı değil; veli onay formu hazırlanamaz.")
    if donem in (None, ""):
        donem = _donem(tarih)
    else:
        try:
            donem = int(donem)
        except (TypeError, ValueError):
            raise Hata("Öğretim yılı okunamadı.")
        if donem not in donem_secenekleri(tarih):
            raise Hata("Veli onay formu yalnız bu öğretim yılı ya da gelecek öğretim yılı için hazırlanır.")
    tablo_kur(con)
    imza = sorted((s[1], s[2], s[3]) for s in satirlar)
    for f in con.execute("SELECT id FROM st_kitap_onay WHERE sirket_id = ? AND ogrenci_id = ? AND donem = ? AND durum = 'bekliyor'",
                         [sirket_id, ogrenci_id, donem]).fetchall():
        if sorted(tuple(x) for x in con.execute("SELECT urun_id, adet, fiyat FROM st_kitap_onay_kalem WHERE onay_id = ?", [f[0]])) == imza:
            con.commit()
            return f[0]
    no = f"KO{donem}-{kv.sayac(con, f'kitap_onay|{sirket_id}|{donem}'):05d}"
    toplam = sum(s[5] for s in satirlar)
    con.execute("INSERT INTO st_kitap_onay (sirket_id, sube_id, ogrenci_id, veli_id, donem, no, toplam, durum, hazirlayan, hazirlama) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'bekliyor', ?, ?)",
                [sirket_id, stok.ogrenci_subesi(con, ogrenci_id), ogrenci_id, o["veli_id"], donem, no, toplam, k["ad"], kv.simdi()])
    oid = con.execute("SELECT id FROM st_kitap_onay WHERE sirket_id = ? AND no = ?", [sirket_id, no]).fetchone()[0]
    con.executemany("INSERT INTO st_kitap_onay_kalem (onay_id, sira, urun_id, adet, fiyat, kdv_oran, tutar) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(oid, *s) for s in satirlar])
    kv.gunluk(con, k["ad"], "Kitap satışı veli onay formu hazırlandı", f"onay formu {no}", None,
              f"{sum(s[2] for s in satirlar)} adet · {kv.tl(toplam)} TL")
    con.commit()
    return oid


def _tarama_turu(veri):
    for imza, tur in _TARAMA_TURLERI:
        if veri.startswith(imza):
            return tur
    return None


@stok.butun
def onay_kaydet(con, k, onay_id, tarama=None):
    kv.izin_iste(k, "tahsilat_yaz"); kv.modul_gerekli(2)
    o = onay(con, onay_id)
    _sube_izni(con, k, o)
    tur = None
    if tarama is not None:
        tarama = bytes(tarama)
        if not tarama:
            tarama = None
        else:
            if len(tarama) > TARAMA_EN_FAZLA:
                raise Hata("Taranmış form 5 MB'tan büyük olamaz. Daha düşük çözünürlükle tarayın.")
            tur = _tarama_turu(tarama)
            if not tur:
                raise Hata("Taranmış form PDF, PNG ya da JPEG olmalı.")
    if o["durum"] != "bekliyor":
        raise Hata("Bu formun onayı zaten kaydedilmiş ya da form iptal edilmiş." if o["durum"] != "iptal" else "Bu form iptal edilmiş.")
    n = con.execute("UPDATE st_kitap_onay SET durum = 'imzali', kaydeden = ?, onay_zamani = ?, tarama = ?, tarama_tur = ? "
                    "WHERE id = ? AND durum = 'bekliyor'", [k["ad"], kv.simdi(), tarama, tur, int(onay_id)]).rowcount
    if n != 1:
        raise Hata("Bu form bu arada başka bir kullanıcı tarafından değiştirildi; sayfayı yenileyip yeniden bakın.")
    kv.gunluk(con, k["ad"], "Kitap satışı imzalı veli onayı alındı", f"onay formu {o['no']}", "İmza bekliyor",
              f"İmzalı · {kv.tl(o['toplam'])} TL" + (" · taranmış form eklendi" if tarama else ""))
    con.commit()


@stok.butun
def onay_iptal(con, k, onay_id, neden):
    o = onay(con, onay_id)
    if o["durum"] == "imzali":
        kv.izin_iste(k, "onay"); kv.modul_gerekli(2)
    elif o["durum"] == "bekliyor":
        if not (kv.izin(k, "tahsilat_yaz") or (kv.izin(k, "satis_teslim") and o["hazirlayan"] == k["ad"])):
            raise kv.Yetkisiz("İmza bekleyen formu yalnız hazırlayan ya da Kayıt / Muhasebe / Yönetici iptal eder.")
        _hazirlama_izni(k)
    else:
        raise Hata("Bu form zaten iptal edilmiş.")
    _sube_izni(con, k, o)
    neden = " ".join(str(neden or "").split())[:200]
    if len(neden) < 3:
        raise Hata("İptal nedenini yazın.")
    neden = stok._temiz(neden, 200)
    n = con.execute("UPDATE st_kitap_onay SET durum = 'iptal', iptal_eden = ?, iptal_zamani = ?, iptal_nedeni = ? WHERE id = ? AND durum = ?",
                    [k["ad"], kv.simdi(), neden, int(onay_id), o["durum"]]).rowcount
    if n != 1:
        raise Hata("Bu form bu arada başka bir kullanıcı tarafından değiştirildi; sayfayı yenileyip yeniden bakın.")
    kv.gunluk(con, k["ad"], "Kitap satışı veli onayı iptal edildi", f"onay formu {o['no']}", DURUMLAR[o["durum"]], f"İptal · {kv.NEDEN_KAYITTA}")
    con.commit()


def _sube_izni(con, k, o):
    kisit = kv.sube_kisiti(con, k)
    if kisit is not None and o["sube_id"] not in kisit:
        raise kv.Yetkisiz("Bu kayıt sizin şubenizin dışında.")


def onay(con, onay_id):
    r = con.execute("SELECT * FROM st_kitap_onay WHERE id = ?", [int(onay_id)]).fetchone() if _tablo_var(con) else None
    if not r:
        raise Hata("Veli onay formu bulunamadı.")
    return r


def onay_kalemleri(con, onay_id):
    return pd.read_sql_query("SELECT k.*, u.ad, u.beden FROM st_kitap_onay_kalem k JOIN st_urunler u ON u.id = k.urun_id "
                             "WHERE k.onay_id = ? ORDER BY k.sira", con, params=[int(onay_id)])


def tarama(con, onay_id):
    if not _tablo_var(con):
        return None
    r = con.execute("SELECT tarama, tarama_tur FROM st_kitap_onay WHERE id = ?", [int(onay_id)]).fetchone()
    return (bytes(r[0]), r[1]) if r and r[0] else None


def onaylar(con, sirket_id, ogrenci_id=None, donem=None, durum=None, sube_idler=None):
    sutunlar = ["id", "no", "donem", "ogrenci_id", "ogrenci", "toplam", "durum", "hazirlayan", "hazirlama", "kaydeden", "onay_zamani",
                "tarama_var", "iptal_eden", "iptal_nedeni", "kitaplar"]
    if not _tablo_var(con):
        return pd.DataFrame(columns=sutunlar)
    k, d = ["o.sirket_id = ?"], [sirket_id]
    if ogrenci_id:
        k.append("o.ogrenci_id = ?"); d.append(int(ogrenci_id))
    if donem:
        k.append("o.donem = ?"); d.append(int(donem))
    if durum:
        k.append("o.durum = ?"); d.append(durum)
    if sube_idler is not None:
        k.append(f"o.sube_id IN ({', '.join('?' for _ in sube_idler) or 'NULL'})"); d += list(sube_idler)
    return pd.read_sql_query(
        "SELECT o.id, o.no, o.donem, o.ogrenci_id, og.ad AS ogrenci, o.toplam, o.durum, o.hazirlayan, o.hazirlama, o.kaydeden, o.onay_zamani, "
        "o.tarama IS NOT NULL AS tarama_var, o.iptal_eden, o.iptal_nedeni, "
        "(SELECT group_concat(u.ad || CASE WHEN u.beden <> '' THEN ' – ' || u.beden ELSE '' END || ' × ' || x.adet, ', ') "
        " FROM st_kitap_onay_kalem x JOIN st_urunler u ON u.id = x.urun_id WHERE x.onay_id = o.id) AS kitaplar "
        f"FROM st_kitap_onay o LEFT JOIN ogrenciler og ON og.id = o.ogrenci_id WHERE {' AND '.join(k)} ORDER BY o.id DESC", con, params=d)


def _odeme_gunu(con):
    try:
        return max(int(stok.ikaz_gunu(con)), 1)
    except (TypeError, ValueError):
        return 1


def form_bloklari(con, onay_id):
    import kayit_belge as kb
    o = onay(con, onay_id)
    kl = onay_kalemleri(con, onay_id)
    sr = con.execute("SELECT ad, vkn FROM sirketler WHERE id = ?", [o["sirket_id"]]).fetchone()
    sube = con.execute("SELECT * FROM subeler WHERE id = ?", [o["sube_id"]]).fetchone() if o["sube_id"] else None
    og = con.execute("SELECT ad FROM ogrenciler WHERE id = ?", [o["ogrenci_id"]]).fetchone()
    veli = con.execute("SELECT ad FROM veliler WHERE id = ?", [o["veli_id"]]).fetchone() if o["veli_id"] else None
    sinif = con.execute("SELECT sinif FROM sozlesmeler WHERE ogrenci_id = ? AND durum = 'onayli' ORDER BY donem DESC, id DESC LIMIT 1",
                        [o["ogrenci_id"]]).fetchone()
    B = lambda m: {"m": m, "b": True}
    S = lambda m: {"m": m, "sag": True}
    unvan = sr["ad"] + (f" · VKN {sr['vkn']}" if sr["vkn"] else "")
    okul = (sube["okul_adi"] or sube["ad"]) if sube else ""
    satirlar = [[B("Yardımcı kaynak (kitap) adı"), B("Adet"), B("Birim fiyat"), B("KDV"), B("Tutar")]]
    for r in kl.itertuples():
        satirlar.append([f"{r.ad}{' – ' + r.beden if r.beden else ''}", {"m": str(r.adet), "c": True},
                         S(kv.tl(r.fiyat)), {"m": f"%{float(r.kdv_oran):g}", "c": True}, S(kv.tl(r.tutar))])
    satirlar.append([{"m": "TOPLAM (KDV dâhil, TL)", "b": True, "span": 4}, {"m": kv.tl(o["toplam"]), "b": True, "sag": True}])
    iade = " ".join(str(kv.ayar(con, "stok_iade_kosulu") or "").split())
    maddeler = [
        "1. Gönüllülük: Yukarıdaki kaynakların kurumdan alınması zorunlu değildir; veli bunları veya dengini dilediği yerden temin "
        "edebilir. Bu tercih öğrencinin kaydını, eğitimini ve değerlendirmesini hiçbir şekilde etkilemez.",
        "2. Ders kitapları: Millî Eğitim Bakanlığınca ücretsiz dağıtılan ders kitapları için ücret istenmez. Bu kaynaklar yardımcı kaynak "
        "niteliğindedir; öğrenim ücretine ve kayıt sözleşmesindeki ücretlere dâhil değildir.",
        f"3. Bedel ve ödeme: Fiyatlar KDV dâhildir ve teslimde artırılmaz. Bedel, teslimden itibaren en geç {_odeme_gunu(con)} gün içinde "
        "kurum muhasebesine nakit, havale / EFT veya kredi kartıyla ödenir.",
        "4. Teslim: Kaynaklar, bu form veli tarafından imzalanıp kuruma ulaştıktan sonra ürün teslim fişiyle teslim edilir. Veli, teslimden "
        "önce onayını yazılı olarak geri alabilir; bu durumda bedel doğmaz.",
        "5. İade ve ayıp: Satış kurum binasında yapıldığından 6502 sayılı Tüketicinin Korunması Hakkında Kanun'daki cayma hakkı (mesafeli ve "
        "iş yeri dışında kurulan sözleşmeler) uygulanmaz. "
        + (f"İade ve değişim: {iade} " if iade else "İade ve değişimde kurumun ilan ettiği koşullar uygulanır. ")
        + "Ayıplı kaynakta velinin aynı Kanun'un 11. maddesindeki seçimlik hakları saklıdır.",
        "6. Kişisel veriler ve diğer hükümler: Bu formdaki bilgiler 6698 sayılı Kişisel Verilerin Korunması Kanunu uyarınca yalnız bu satış, "
        "faturalandırma ve muhasebe kaydı için işlenir (kayıt sözleşmesindeki aydınlatma metni geçerlidir). Hüküm bulunmayan hâllerde "
        "5580 sayılı Özel Öğretim Kurumları Kanunu, Özel Öğretim Kurumları Yönetmeliği ve 6502 sayılı Kanun uygulanır. İki nüsha düzenlenmiştir.",
    ]
    bl = kb._belge_basligi(BASLIK, sube, o["sirket_id"], unvan if not okul else f"{okul} · {unvan}")
    sinif_ = (sinif["sinif"] if sinif else "") or ""
    bl.append(("t", [[B("Form No"), o["no"], B("Öğretim Yılı"), f"{o['donem']}–{o['donem'] + 1}"],
                     [B("Öğrenci"), og["ad"] + (f" ({sinif_})" if sinif_ else "") if og else "", B("Veli / Vasi"), veli["ad"] if veli else ""]],
               [15, 35, 17, 33]))
    bl.append(("t", satirlar, [58, 8, 13, 8, 13]))
    bl += [("p", m, {"kucuk_bosluk": True}) for m in maddeler]
    bl.append(("p", "Yukarıdaki kaynakları belirtilen fiyat ve koşullarla kendi isteğimle satın almayı onaylıyorum.", {"b": True}))
    bl.append(("imza", f"VELİ / VASİ\nAdı Soyadı: {veli['ad'] if veli else ''}\nTarih: ..... / ..... / ..........\nİmza:",
               "KURUM ADINA\nAdı Soyadı / Unvanı:\nTarih: ..... / ..... / ..........\nKaşe – İmza:"))
    return bl


def _sahipliksiz(metin):
    ibare = "Tüm hakları Dijital Eğitim'e aittir."
    return metin.replace("  ·  " + ibare, "").replace(ibare, "")


def html_yap(bloklar, ad):
    import kayit_belge as kb
    return _sahipliksiz(kb.html_yap(bloklar, ad))


def docx_yap(bloklar):
    import kayit_belge as kb
    giris, cikis = io.BytesIO(kb.docx_yap(bloklar)), io.BytesIO()
    with zipfile.ZipFile(giris) as zg, zipfile.ZipFile(cikis, "w", zipfile.ZIP_DEFLATED) as zc:
        for bilgi in zg.infolist():
            veri = zg.read(bilgi.filename)
            if bilgi.filename.endswith(".xml"):
                veri = _sahipliksiz(veri.decode("utf-8")).encode("utf-8")
            zc.writestr(bilgi.filename, veri)
    return cikis.getvalue()


def form_html(con, onay_id):
    return html_yap(form_bloklari(con, onay_id), f"kitap_onay_{onay(con, onay_id)['no']}")


def form_docx(con, onay_id):
    return docx_yap(form_bloklari(con, onay_id))
