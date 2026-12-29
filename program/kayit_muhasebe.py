# Tüm hakları Dijital Eğitim'e aittir.
import sqlite3
from datetime import date

import pandas as pd
import pandas_ayar

import kayit_sozlesme as ks
import kayit_vt as kv
from kayit_sozlesme import Hata

HAREKET_TURLERI = {
    "tahakkuk": "Sözleşme borcu", "tahakkuk_iptal": "Sözleşme iptali", "ayrilis": "Ayrılış düzeltmesi",
    "tahsilat": "Tahsilat", "iade": "Veliye iade", "alis_fatura": "Alış faturası", "odeme": "Tedarikçi ödemesi",
    "virman": "Virman", "gider": "Gider ödemesi", "gelir": "Diğer gelir", "acilis": "Açılış bakiyesi",
    "cek_tahsil": "Çek tahsili", "cek_karsiliksiz": "Karşılıksız / iade çek", "cek_ciro": "Çek cirosu",
    "cek_odeme": "Verilen çekin ödenmesi", "pos_aktarim": "POS'tan bankaya geçiş", "ters": "Ters kayıt",
    "avans": "Personel avansı", "avans_kapama": "Avans kapama", "gider_belgesi": "Gider belgesi", "gider_belgesi_odeme": "Gider belgesi (bölünmüş ödeme)",
    "urun_satis": "Ürün satışı (teslim)", "urun_tahsilat": "Ürün satışı tahsilatı", "urun_iade": "Ürün iadesi",
    "urun_para_iade": "Ürün iadesi ödemesi", "stok_sayim": "Stok sayım farkı", "kdv_farki": "KDV oranı farkı", "senet_aktarim": "Senet hesabı aktarması (120 ↔ 121)", "avans_aktarim": "Avans hesabı aktarması (120 ↔ 340)",
    "cari_odeme": "Cari ödemesi", "cari_tahsilat": "Cari tahsilatı",
    "ym_fis": "Yemekhane stok fişi", "kr_fis": "Kredi / leasing aktarması", "mahsup": "Alacağın taksite mahsubu",
}
GIDER_TURLERI = ["Maaş ve ücret", "Avans", "SGK primi", "Vergi ve stopaj", "Kira", "Fatura dışı masraf", "Banka ve POS komisyonu", "Diğer"]
EVRAK_DURUMLARI = {"portfoy": "Portföyde", "tahsil": "Tahsil edildi", "karsiliksiz": "Karşılıksız", "iade": "İade edildi",
                   "ciro": "Ciro edildi", "verildi": "Verildi (ödenecek)", "odendi": "Ödendi"}


def _tarih(t):
    if isinstance(t, date):
        return t.isoformat()
    s = str(t or "")[:10]
    date.fromisoformat(s)
    return s


def _hesap(con, hid, sirket_id=None):
    h = con.execute("SELECT * FROM hesaplar WHERE id = ?", [hid]).fetchone()
    if not h or not h["aktif"]:
        raise Hata("Hesap bulunamadı.")
    if sirket_id is not None and h["sirket_id"] != sirket_id:
        raise Hata("Hesap bu şirkete ait değil.")
    return h


def ileri_tarih_siniri():
    import modul
    return modul.sinama("KAYIT_ILERI_TARIH_SINIRI") or date.today().isoformat()


def ileri_tarih_denetle(tarih, ne="Hareketin tarihi"):
    t = _tarih(tarih)
    if t > ileri_tarih_siniri():
        raise Hata(f"{ne} ileri bir tarih olamaz ({t[8:10]}.{t[5:7]}.{t[:4]}). "
                   "Hareketi gerçekleştiği gün girin; ileri tarihli ödeme sözü için ödeme planını ya da çek / senet vadesini kullanın.")


def en_eski_tarih(con, sirket_id):
    at = acilis_fisi_tarihi(con, sirket_id) if sirket_id is not None else None
    return date.fromisoformat(at) if at else date(date.today().year - 1, 1, 1)


ALT_SINIRSIZ_TURLER = ("acilis", "alis_fatura", "ym_fis", "kdv_farki", "ters", "senet_aktarim", "avans_aktarim")


def alt_tarih_denetle(con, sirket_id, tarih, ne="Hareketin tarihi"):
    if sirket_id is None or not tarih:
        return
    t, en = _tarih(tarih), en_eski_tarih(con, sirket_id)
    if t < en.isoformat():
        g = lambda x: f"{x[8:10]}.{x[5:7]}.{x[:4]}"
        if acilis_fisi_tarihi(con, sirket_id):
            raise Hata(f"{ne} ({g(t)}) şirketin açılış tarihinden ({g(en.isoformat())}) önce olamaz. Açılıştan önceki tutarlar açılış "
                       "bakiyesinin içindedir" + (" (Mizan ve defterler › Açılış ve devir)." if kv.ay_kapanisi_acik() else "."))
        raise Hata(f"{ne} ({g(t)}) {g(en.isoformat())} tarihinden önce olamaz."
                   + (" Daha eski bakiyeler için Mizan ve defterler › Açılış ve devir'den açılış fişi girin." if kv.ay_kapanisi_acik() else ""))


def en_dusuk_gun_sonu(con, hesap_id, tarih, degisim=0):
    tarih = _tarih(tarih)
    satirlar = con.execute(
        "SELECT tarih, SUM(CASE WHEN hesap_id = :a THEN hesap_tutar ELSE 0 END + CASE WHEN karsi_hesap_id = :a THEN karsi_tutar ELSE 0 END) "
        "FROM hareketler WHERE iptal = 0 AND (hesap_id = :a OR karsi_hesap_id = :a) GROUP BY tarih ORDER BY tarih",
        {"a": hesap_id}).fetchall()
    bakiye, en_dusuk, en_dusuk_gun = 0, None, None
    gunluk_toplam = {r[0]: r[1] for r in satirlar}
    for g in sorted(set(gunluk_toplam) | {tarih}):
        bakiye += gunluk_toplam.get(g, 0) + (degisim if g == tarih else 0)
        if g >= tarih and (en_dusuk is None or bakiye < en_dusuk):
            en_dusuk, en_dusuk_gun = bakiye, g
    return en_dusuk, en_dusuk_gun


def pos_iptal_denetle(con, hesap_id, tarih, giris):
    r = con.execute("SELECT tur, ad FROM hesaplar WHERE id = ?", [hesap_id]).fetchone() if hesap_id else None
    if not r or r["tur"] != "pos" or giris <= 0:
        return
    en_dusuk, gun = en_dusuk_gun_sonu(con, hesap_id, tarih, -int(giris))
    if en_dusuk is not None and en_dusuk < 0:
        raise Hata(f"Bu hareket iptal edilirse “{r['ad']}” eksiye düşer: {kv.tl(-en_dusuk)} TL açık ({gun[8:10]}.{gun[5:7]}.{gun[:4]} gün sonu). "
                   "Tutarı POS'tan bankaya geçirilmiş görünüyor" + ("; önce Kasa ve banka'dan o bankaya geçişi iptal edin, sonra bu hareketi."
                                                                   if kv.ay_kapanisi_acik() else "."))


def pos_gecis_komisyonu(con, h):
    if not h or h["tur"] != "pos_aktarim":
        return None
    for g in con.execute("SELECT * FROM hareketler x WHERE x.sirket_id = ? AND x.id > ? AND x.tur = 'gider' AND x.hesap_id = ? AND x.tarih = ? "
                         "AND x.gider_turu = 'Banka ve POS komisyonu' AND x.hesap_tutar < 0 AND x.aciklama LIKE '% komisyonu%' "
                         "AND NOT EXISTS (SELECT 1 FROM hareketler p WHERE p.tur = 'pos_aktarim' AND p.hesap_id = x.hesap_id AND p.id > ? AND p.id < x.id) "
                         "ORDER BY x.id LIMIT 1", [h["sirket_id"], h["id"], h["hesap_id"], h["tarih"], h["id"]]).fetchall():
        if g["id"] == h["id"] + 1 or (g["zaman"] == h["zaman"] and g["kullanici"] == h["kullanici"]):
            gecerli = not g["iptal"] and not con.execute("SELECT 1 FROM hareketler WHERE iptal_id = ?", [g["id"]]).fetchone()
            return g if gecerli else None
    return None


def _gun_sonu_turu(con, hesap_id):
    if not hesap_id:
        return None
    r = con.execute("SELECT tur FROM hesaplar WHERE id = ?", [hesap_id]).fetchone()
    return r["tur"] if r and r["tur"] in ("kasa", "banka") else None


def kasa_denetle(con, hesap_id, tarih, degisim, zorla=False):
    tur = _gun_sonu_turu(con, hesap_id) if (degisim < 0 or zorla) else None
    if tur == "banka" and __import__("modul").sinama("KAYIT_BANKA_DENETIMI") == "kapali":
        return
    if not tur:
        return
    tarih = _tarih(tarih)
    satirlar = con.execute(
        "SELECT tarih, SUM(CASE WHEN hesap_id = :a THEN hesap_tutar ELSE 0 END + CASE WHEN karsi_hesap_id = :a THEN karsi_tutar ELSE 0 END) "
        "FROM hareketler WHERE iptal = 0 AND (hesap_id = :a OR karsi_hesap_id = :a) GROUP BY tarih ORDER BY tarih",
        {"a": hesap_id}).fetchall()
    bakiye, en_dusuk, en_dusuk_gun = 0, None, None
    gunler = sorted({r[0] for r in satirlar} | {tarih})
    gunluk_toplam = {r[0]: r[1] for r in satirlar}
    for g in gunler:
        bakiye += gunluk_toplam.get(g, 0) + (degisim if g == tarih else 0)
        if g >= tarih and (en_dusuk is None or bakiye < en_dusuk):
            en_dusuk, en_dusuk_gun = bakiye, g
    if en_dusuk is not None and en_dusuk < 0:
        ad = con.execute("SELECT ad FROM hesaplar WHERE id = ?", [hesap_id]).fetchone()["ad"]
        gun = f"{en_dusuk_gun[8:10]}.{en_dusuk_gun[5:7]}.{en_dusuk_gun[:4]}"
        if tur == "banka":
            raise Hata(f"“{ad}” banka hesabı {gun} gün sonunda eksiye düşer: {kv.tl(-en_dusuk)} TL açık. Bankada olmayan para çıkamaz; "
                       "o güne kadarki girişleri (tahsilat, virman, açılış bakiyesi) kaydedin ya da tutarı ve tarihi denetleyin. "
                       "Gün içinde ara eksi olabilir; denetim gün sonu bakiyesine bakar.")
        raise Hata(f"“{ad}” eksiye düşer: {kv.tl(-en_dusuk)} TL açık ({gun} gün sonu). "
                   "Kasada olmayan para çıkamaz; önce kasaya girişi (tahsilat, virman) kaydedin ya da tutarı ve tarihi denetleyin.")


def _ekle(con, k, **a):
    if isinstance(a.get("aciklama"), str):
        a["aciklama"] = kv.kimlik_maskele(a["aciklama"])
    kv.donem_denetle(con, a.get("sirket_id"), a.get("tarih"), "Hareketin tarihi")
    ileri_tarih_denetle(a.get("tarih"))
    if a.get("tur") not in ALT_SINIRSIZ_TURLER:
        alt_tarih_denetle(con, a.get("sirket_id"), a.get("tarih"))
    kasa_denetle(con, a.get("hesap_id"), a.get("tarih"), a.get("hesap_tutar") or 0)
    kasa_denetle(con, a.get("karsi_hesap_id"), a.get("tarih"), a.get("karsi_tutar") or 0)
    a.setdefault("kullanici", k["ad"]); a.setdefault("zaman", kv.simdi())
    sutun = list(a)
    con.execute(f"INSERT INTO hareketler ({', '.join(sutun)}) VALUES ({', '.join('?' for _ in sutun)})", [a[s] for s in sutun])
    hid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    if a.get("cari_id"):
        kv.cari_donem_ac(con, a["cari_id"], kv.hareket_donemi(con, a.get("sozlesme_id"), a.get("tarih"), a.get("iptal_id")))
    if a.get("sozlesme_id"):
        import kayit_aktarim as ka
        ka.fis_isaretle(con, hid)
    return hid


def _gunluk_izi(con, hid, aciklama=True):
    h = con.execute("SELECT tarih, belge_no, aciklama FROM hareketler WHERE id = ?", [hid]).fetchone()
    t = str(h["tarih"])
    return " · ".join([f" · hareket #{hid}"] + ([f"belge {h['belge_no']}"] if h["belge_no"] else []) + [f"{t[8:10]}.{t[5:7]}.{t[:4]} tarihli"]
                      + ([str(h["aciklama"])[:120]] if aciklama and h["aciklama"] else []))


def _hesap_turu(con, sirket_id, tur):
    r = con.execute("SELECT id FROM hesaplar WHERE sirket_id = ? AND tur = ? AND aktif = 1 ORDER BY id LIMIT 1", [sirket_id, tur]).fetchone()
    if not r:
        raise Hata(f"Bu şirkette “{kv.HESAP_TURLERI[tur]}” hesabı yok. Ayarlar'dan ekleyin.")
    return r[0]


def taksit_durumu(con, sirket_id=None, sozlesme_id=None, veli_id=None, bugun=None, yalniz_acik=False, donem=None, sube_idler=None):
    bugun = _tarih(bugun or date.today())
    anahtar = ("taksit_durumu", sirket_id, sozlesme_id, veli_id, bugun, bool(yalniz_acik), donem,
               None if sube_idler is None else tuple(sube_idler))
    def hesap():
        if sozlesme_id or veli_id:
            return _taksit_durumu(con, sirket_id, sozlesme_id, veli_id, bugun, yalniz_acik, donem, sube_idler)
        tum_ = ("taksit_tum", sirket_id, bugun)
        if donem and not kv.onbellekte(con, tum_):
            return _taksit_durumu(con, sirket_id, None, None, bugun, yalniz_acik, donem, sube_idler)
        df, donemler, subeler = kv.onbellekli(con, tum_, lambda: _taksit_durumu(con, sirket_id, None, None, bugun, False, None, None, ek=True))
        k = pd.Series(True, index=df.index)
        if donem:
            k &= donemler == int(donem)
        if sube_idler is not None:
            k &= subeler.isin(list(sube_idler))
        if yalniz_acik:
            k &= df["kalan"] > 0
        return df[k].reset_index(drop=True)
    return kv.onbellekli(con, anahtar, hesap).copy()


def _taksit_durumu(con, sirket_id, sozlesme_id, veli_id, bugun, yalniz_acik, donem, sube_idler, ek=False):
    k, d = ["t.iptal = 0", "s.durum IN ('onayli', 'ayrildi')"], []
    if sirket_id:
        k.append("su.sirket_id = ?"); d.append(sirket_id)
    if sozlesme_id:
        k.append("t.sozlesme_id = ?"); d.append(sozlesme_id)
    if veli_id:
        k.append("s.veli_id = ?"); d.append(veli_id)
    if donem:
        k.append("s.donem = ?"); d.append(donem)
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"); d += list(sube_idler)
    df = pd.read_sql_query(
        "SELECT t.id, t.sozlesme_id, s.no, o.ad AS ogrenci, s.ogrenci_id, v.ad AS veli, v.cep, s.veli_id, su.ad AS sube, su.sirket_id, s.sinif, "
        "t.sira, t.vade, t.tutar, t.arac, t.senet_no, COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler h "
        "ON h.id = e.hareket_id WHERE e.taksit_id = t.id AND h.iptal = 0), 0) AS odenen, s.donem AS _donem, s.sube_id AS _sube_id "
        "FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id JOIN ogrenciler o ON o.id = s.ogrenci_id "
        "JOIN veliler v ON v.id = s.veli_id JOIN subeler su ON su.id = s.sube_id "
        f"WHERE {' AND '.join(k)} ORDER BY t.vade, t.id", con, params=d)
    donemler, subeler = df.pop("_donem"), df.pop("_sube_id")
    df["kalan"] = df["tutar"] - df["odenen"]
    def _gecikme(v):
        try:
            return max(0, (date.fromisoformat(bugun) - date.fromisoformat(str(v)[:10])).days)
        except (TypeError, ValueError):
            return 0
    df["gecikme"] = [_gecikme(v) if kl > 0 else 0 for v, kl in zip(df["vade"], df["kalan"])]
    if ek:
        return df, donemler, subeler
    return df[df["kalan"] > 0].reset_index(drop=True) if yalniz_acik else df


MUKERRER_GUN = 3


def mukerrer_tahsilatlar(con, sozlesme_id, tarih, tutar, gun=MUKERRER_GUN):
    t = date.fromisoformat(_tarih(tarih))
    bas, bit = date.fromordinal(t.toordinal() - gun).isoformat(), date.fromordinal(t.toordinal() + gun).isoformat()
    return [dict(r) for r in con.execute(
        "SELECT tarih, belge_no, kullanici, arac FROM hareketler h WHERE tur = 'tahsilat' AND iptal = 0 AND sozlesme_id = ? AND tutar = ? "
        "AND tarih BETWEEN ? AND ? AND NOT EXISTS (SELECT 1 FROM hareketler x WHERE x.iptal_id = h.id) ORDER BY tarih",
        [sozlesme_id, int(tutar), bas, bit])]


def sozlesmeden_once(con, sozlesme_id, tarih):
    s = str(con.execute("SELECT tarih FROM sozlesmeler WHERE id = ?", [sozlesme_id]).fetchone()[0] or "")[:10]
    return s if s and _tarih(tarih) < s else None


def geri_tarih_serbest(k):
    import modul
    return kv.izin(k, "onay") or modul.sinama("KAYIT_GERI_TARIH_DENETIMI") == "kapali"


def geri_tarih_denetle(k, tarih, ne="Tahsilatın tarihi"):
    if geri_tarih_serbest(k):
        return
    t = _tarih(tarih)
    if t != date.today().isoformat():
        raise Hata(f"{ne} bugün olmalıdır ({t[8:10]}.{t[5:7]}.{t[:4]} girildi). Kayıt görevlisi tahsilatı yalnız alındığı gün, bugünün "
                   "tarihiyle girer; geçmiş tarihli tahsilatı Muhasebe girer.")


def _yazma_kilidiyle(fonk):
    import functools

    @functools.wraps(fonk)
    def sarili(con, *a, **k):
        if con.in_transaction:
            return fonk(con, *a, **k)
        con.execute("BEGIN IMMEDIATE")
        try:
            return fonk(con, *a, **k)
        except BaseException:
            if con.in_transaction:
                con.rollback()
            raise
    return sarili


@_yazma_kilidiyle
def tahsilat(con, k, sozlesme_id, tarih, tutar, arac, hesap_id=None, aciklama=None, taksit_ids=None, cek=None, mukerrer_onay=False,
             sozlesme_oncesi_onay=False):
    kv.izin_iste(k, "tahsilat_yaz")
    tutar = int(tutar)
    if tutar <= 0:
        raise Hata("Tahsilat tutarı sıfırdan büyük olmalı.")
    if arac not in kv.ARACLAR:
        raise Hata("Ödeme aracını seçin.")
    s = ks.sozlesme_ozeti(con, sozlesme_id)
    if s["durum"] not in ("onayli", "ayrildi"):
        raise Hata("Tahsilat yalnız onaylı sözleşmeye yapılır.")
    kv.sube_izni_iste(con, k, s["sube_id"])
    sirket_id = s["sube"]["sirket_id"]
    tarih = _tarih(tarih)
    geri_tarih_denetle(k, tarih)
    kv.donem_denetle(con, sirket_id, tarih, "Tahsilatın tarihi")
    ileri_tarih_denetle(tarih, "Tahsilatın tarihi")
    alt_tarih_denetle(con, sirket_id, tarih, "Tahsilatın tarihi")
    benzer = mukerrer_tahsilatlar(con, sozlesme_id, tarih, tutar)
    if benzer and not mukerrer_onay:
        b = benzer[0]
        raise Hata(f"Bu sözleşmeye aynı tutarda ({kv.tl(tutar)} TL) {b['tarih'][8:10]}.{b['tarih'][5:7]}.{b['tarih'][:4]} tarihli bir tahsilat "
                   f"zaten var (makbuz {b['belge_no']}, giren {b['kullanici']}). Mükerrer olabilir. Ayrı bir ödemeyse "
                   "“Mükerrer değil, ayrı bir ödeme” kutusunu işaretleyip yeniden kaydedin.")
    soz_gunu = sozlesmeden_once(con, sozlesme_id, tarih)
    if soz_gunu and not sozlesme_oncesi_onay:
        g_ = lambda t_: f"{t_[8:10]}.{t_[5:7]}.{t_[:4]}"
        raise Hata(f"Tahsilat tarihi ({g_(tarih)}) sözleşme tarihinden ({g_(soz_gunu)}) önce. Tarih doğruysa “Tarih doğru, tahsilat sözleşmeden "
                   "önce alındı” kutusunu işaretleyip yeniden kaydedin.")
    evrak_id = None
    if arac == "cek":
        if not cek or not cek.get("vade"):
            raise Hata("Çek için vade tarihini girin.")
        hesap_id = _hesap_turu(con, sirket_id, "cek")
    elif not hesap_id:
        raise Hata("Paranın girdiği hesabı (kasa, banka ya da POS) seçin.")
    h = _hesap(con, hesap_id, sirket_id)
    if arac != "cek":
        arac_hesap_denetle(arac, h["tur"], "tahsilat")
    cari_id = ks.veli_carisi(con, sirket_id, s["veli_id"])
    makbuz = f"M{tarih[:4]}-{kv.sayac(con, 'makbuz|' + str(sirket_id) + '|' + tarih[:4]):06d}"
    if arac == "cek":
        con.execute("INSERT INTO evraklar (sirket_id, tur, yon, cari_id, no, banka, vade, tutar, durum, zaman) "
                    "VALUES (?, 'cek', 'alinan', ?, ?, ?, ?, ?, 'portfoy', ?)",
                    [sirket_id, cari_id, cek.get("no"), cek.get("banka"), _tarih(cek["vade"]), tutar, kv.simdi()])
        evrak_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    hid = _ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="tahsilat", tutar=tutar, cari_id=cari_id, cari_tutar=-tutar,
                hesap_id=h["id"], hesap_tutar=tutar, arac=arac, aciklama=aciklama, belge_no=makbuz, sozlesme_id=sozlesme_id,
                evrak_id=evrak_id)
    acik = taksit_durumu(con, sozlesme_id=sozlesme_id, yalniz_acik=True)
    if taksit_ids:
        acik = pd.concat([acik[acik["id"].isin(taksit_ids)], acik[~acik["id"].isin(taksit_ids)]])
    kalan, eslenen, senet_payi = tutar, [], 0
    for t in acik.itertuples():
        if kalan <= 0:
            break
        pay = min(kalan, int(t.kalan))
        con.execute("INSERT INTO esleme (hareket_id, taksit_id, tutar) VALUES (?, ?, ?)", [hid, int(t.id), pay])
        eslenen.append((int(t.id), pay)); kalan -= pay
        if t.arac == "senet":
            senet_payi = senet_payi + pay
    if senet_payi:
        con.execute("UPDATE hareketler SET senet_tutar = ? WHERE id = ?", [senet_payi, hid])
    kv.gunluk(con, k["ad"], "Tahsilat", f"makbuz {makbuz} · sözleşme {s['no']} · {tarih[8:10]}.{tarih[5:7]}.{tarih[:4]} tarihli", None, f"{kv.tl(tutar)} {kv.ARACLAR[arac]}"
              + (" · sözleşme tarihinden önce – onaylandı" if soz_gunu else ""))
    con.commit()
    return hid, makbuz, eslenen, kalan


URUN_TURLERI = ("urun_satis", "urun_tahsilat", "urun_iade", "urun_para_iade", "stok_sayim", "ym_fis")
CEK_ISLEM_TURLERI = {"cek_tahsil": ("tahsil",), "cek_karsiliksiz": ("karsiliksiz", "iade"), "cek_ciro": ("ciro",), "cek_odeme": ("odendi",)}


def arac_hesap_denetle(arac, hesap_turu, yon="tahsilat"):
    if yon == "tahsilat":
        izinli = {"nakit": ("kasa",), "kart": ("pos", "banka"), "kart_taksit": ("pos", "banka")}.get(arac, ("banka", "kasa"))
    else:
        izinli = {"nakit": ("kasa",), "kart": ("kart_borcu",), "havale": ("banka",)}.get(arac, ("banka", "kasa", "kart_borcu"))
    if hesap_turu not in izinli:
        raise Hata(f"Ödeme aracı ({kv.ARACLAR.get(arac, arac)}) ile hesap ({kv.HESAP_TURLERI.get(hesap_turu, hesap_turu)}) uyuşmuyor: bu araçla "
                   + " ya da ".join(kv.HESAP_TURLERI[t].lower() for t in izinli) + " hesabı seçilir.")


def _cek_eslemesini_geri_yukle(con, e):
    t = con.execute("SELECT * FROM hareketler h WHERE h.evrak_id = ? AND h.tur = 'tahsilat' AND h.iptal = 0 AND h.sozlesme_id IS NOT NULL "
                    "AND NOT EXISTS (SELECT 1 FROM hareketler x WHERE x.iptal_id = h.id) ORDER BY h.id LIMIT 1", [e["id"]]).fetchone()
    if not t or con.execute("SELECT 1 FROM esleme WHERE hareket_id = ?", [t["id"]]).fetchone():
        return
    s = con.execute("SELECT durum, no FROM sozlesmeler WHERE id = ?", [t["sozlesme_id"]]).fetchone()
    if not s or s["durum"] != "onayli":
        raise Hata("Bu çekin sözleşmesi artık onaylı değil (ayrılış / iptal işlenmiş); karşılıksız – iade işlemi geri alınamaz. Çekin "
                   "tutarını tahsil ettiyseniz veliden yeni bir tahsilat olarak girin.")
    acik = taksit_durumu(con, sozlesme_id=t["sozlesme_id"], yalniz_acik=True)
    if len(acik):
        acik = acik[acik["sira"] != ks.KALAN_BORC_SIRA]
    kalan, senet_payi, satir = int(t["tutar"]), 0, []
    for x in acik.itertuples():
        if kalan <= 0:
            break
        pay = min(kalan, int(x.kalan))
        satir.append((t["id"], int(x.id), pay)); kalan -= pay
        if x.arac == "senet":
            senet_payi += pay
    if senet_payi != int(t["senet_tutar"] or 0):
        raise Hata("Bu çekin tahsilatı taksitlere ilk hâliyle yeniden eşlenemiyor (senetli taksitlere düşen pay değişmiş). Karşılıksız – iade "
                   "işlemi geri alınamaz; çek tahsil edildiyse veliden yeni bir tahsilat olarak girin.")
    con.executemany("INSERT INTO esleme (hareket_id, taksit_id, tutar) VALUES (?, ?, ?)", satir)


def _hareket_sube_izni(con, k, h):
    if h["sozlesme_id"]:
        r = con.execute("SELECT sube_id FROM sozlesmeler WHERE id = ?", [h["sozlesme_id"]]).fetchone()
        if r:
            kv.sube_izni_iste(con, k, r[0])
    elif h["tur"] in ("virman", "gider", "gelir", "odeme", "cari_odeme", "cari_tahsilat", "avans", "avans_kapama", "pos_aktarim",
                      "acilis", "cek_tahsil", "cek_ciro", "cek_odeme"):
        if kv.sube_kisiti(con, k) is not None:
            raise kv.Yetkisiz("Bu hareket şirket geneline aittir; şubeyle sınırlı kullanıcı iptal edemez.")


def _kisiye_bagli(con, h):
    return bool(h["sozlesme_id"] or h["cari_id"] and con.execute("SELECT 1 FROM cariler WHERE id = ? AND veli_id IS NOT NULL", [h["cari_id"]]).fetchone())


def hareket_iptal(con, k, hid, neden, mutabik_onay=False, urun_islemi=False, gecmis_duzeltme=False, kredi_islemi=False):
    kv.izin_iste(k, "onay")
    h = con.execute("SELECT * FROM hareketler WHERE id = ?", [hid]).fetchone()
    if not h:
        raise Hata("Hareket bulunamadı.")
    _hareket_sube_izni(con, k, h)
    if not (h["tur"] in ("tahsilat", "mahsup", "iade") or (urun_islemi and h["tur"] in URUN_TURLERI)):
        kv.modul_gerekli(3)
    if h["iptal"] or h["iptal_id"] or con.execute("SELECT 1 FROM hareketler WHERE iptal_id = ?", [hid]).fetchone():
        raise Hata("Bu hareket zaten iptal edilmiş.")
    if h["gecmis_onay"] and not gecmis_duzeltme:
        raise Hata("Bu kayıt onaylanmış bir geçmiş düzeltmesidir; "
                   + ("Mizan ve defterler › Geçmiş düzeltmeleri sekmesinden geri alınır." if kv.ay_kapanisi_acik() else "buradan iptal edilmez."))
    if h["tur"] in ("tahakkuk", "tahakkuk_iptal", "ayrilis", "senet_aktarim", "avans_aktarim") and not gecmis_duzeltme:
        raise Hata("Sözleşme hareketleri buradan iptal edilmez; sözleşme iptali ya da ayrılış işlemini kullanın.")
    if h["tur"] == "acilis" and con.execute("SELECT 1 FROM acilis_fis_satirlari WHERE hareket_id = ?", [hid]).fetchone():
        raise Hata("Bu bakiye açılış fişinin bir satırıdır; tek başına iptal edilmez (fiş dengesi bozulur)."
                   + (" Fişi Mizan ve defterler › Açılış ve devir sekmesinden düzeltin ya da iptal edin." if kv.ay_kapanisi_acik() else ""))
    if h["tur"] == "alis_fatura":
        raise Hata("Alış faturasının borç kaydı buradan iptal edilmez (fatura analizde durdukça mizanda kalır ve yeniden cariye işlenir). "
                   "Fatura geçersizse Faturalar sayfasında “reddedildi / iptal” olarak işaretleyin"
                   + ("; sonra Cariler › Tedarikçiler'de “Faturaları işle” borç kaydını kendiliğinden kapatır." if kv.ay_kapanisi_acik() else "."))
    if h["tur"] == "gider_belgesi_odeme":
        raise Hata("Bu hareket bir gider belgesinin bölünmüş ödeme satırıdır; tek başına iptal edilmez (fiş dengesi bozulur)."
                   + (" Belgeyi Gider belgeleri › Kayıtlı belgeler'den iptal edin ya da düzeltin." if kv.ay_kapanisi_acik() else ""))
    if h["tur"] == "kr_fis" and not kredi_islemi:
        raise Hata("Kredi ve leasing aktarması buradan iptal edilmez; Raporlar › Kredi ve leasing'den geri alın.")
    if h["tur"] in URUN_TURLERI and not urun_islemi:
        raise Hata("Ürün satışı ve stok hareketleri buradan iptal edilmez (stok ve satış kaydı tutmaz hâle gelir). Teslim ve tahsilat iptali için "
                   "Ürün satışı › Teslimler ve iade'yi, sayım düzeltmesi için Stok › Sayım'ı kullanın.")
    if not (neden or "").strip():
        raise Hata("İptal nedenini yazın.")
    neden = kv.kimlik_maskele(neden)
    mutabik = con.execute("SELECT 1 FROM mutabakat WHERE hareket_id = ?", [hid]).fetchone()
    if mutabik and not mutabik_onay:
        raise Hata("Bu hareket banka dökümüyle mutabık (bankada gerçekleşmiş görünüyor). Yine de iptal etmek istiyorsanız "
                   "“Mutabık hareketi iptal ettiğimi biliyorum” kutusunu işaretleyin.")
    senet_once = ks._senet_dondur(con, h["sozlesme_id"]) if h["tur"] in ("tahsilat", "cek_karsiliksiz") and h["sozlesme_id"] else None
    import kayit_aktarim as ka
    kapali = kv.ay_kapali_mi(con, h["sirket_id"], h["tarih"]) or ka.avansi_kesin(con, h)
    if kapali or h["aktarim_id"]:
        kv.donem_denetle(con, h["sirket_id"], date.today(), "Ters kayıt (bugünün tarihiyle)")
    for hs_id, etki in ((h["hesap_id"], h["hesap_tutar"] or 0), (h["karsi_hesap_id"], h["karsi_tutar"] or 0)):
        if etki > 0:
            kasa_denetle(con, hs_id, date.today() if (kapali or h["aktarim_id"]) else h["tarih"], -etki)
            pos_iptal_denetle(con, hs_id, date.today() if (kapali or h["aktarim_id"]) else h["tarih"], etki)
    komisyon = pos_gecis_komisyonu(con, h)
    ek_hareketler = []
    if komisyon is not None and komisyon["aktarim_id"] and not (kapali or h["aktarim_id"]):
        kv.donem_denetle(con, h["sirket_id"], date.today(), "Ters kayıt (bugünün tarihiyle)")
    if h["evrak_id"]:
        e = con.execute("SELECT * FROM evraklar WHERE id = ?", [h["evrak_id"]]).fetchone()
        ilk = {"tahsilat": "portfoy", "odeme": "verildi", "cari_odeme": "verildi", "cari_tahsilat": "portfoy"}.get(h["tur"])
        if ilk and e["durum"] != ilk:
            raise Hata("Bu harekete bağlı çek üzerinde işlem yapılmış; önce çek işlemini geri alın.")
        if ilk:
            con.execute("UPDATE evraklar SET durum = 'iade', aciklama = ? WHERE id = ?", ["Hareket iptali: " + neden.strip(), e["id"]])
        elif h["tur"] in CEK_ISLEM_TURLERI:
            if e["durum"] not in CEK_ISLEM_TURLERI[h["tur"]] or con.execute(
                    "SELECT 1 FROM hareketler WHERE evrak_id = ? AND id > ? AND iptal = 0 AND iptal_id IS NULL AND tur IN "
                    "('cek_tahsil', 'cek_karsiliksiz', 'cek_ciro', 'cek_odeme') AND NOT EXISTS (SELECT 1 FROM hareketler x WHERE x.iptal_id = hareketler.id)",
                    [e["id"], hid]).fetchone():
                raise Hata("Bu çek üzerinde daha sonra başka bir işlem yapılmış; önce o işlemi geri alın.")
            if h["tur"] == "cek_karsiliksiz":
                v = con.execute("SELECT c.veli_id, s.veli_id, s.no FROM hareketler t JOIN sozlesmeler s ON s.id = t.sozlesme_id JOIN cariler c ON c.id = ? "
                                "WHERE t.evrak_id = ? AND t.tur = 'tahsilat' LIMIT 1", [h["cari_id"], e["id"]]).fetchone()
                if v and v[0] is not None and v[0] != v[1]:
                    raise Hata(f"Bu çek işleminden sonra {v[2]} numaralı sözleşmenin velisi değişmiş; işlem geri alınırsa tutar önceki velinin carisine "
                               "yazılır. Çek ödendiyse Tahsilat'tan bugünkü veli adına yeni tahsilat girin.")
                _cek_eslemesini_geri_yukle(con, e)
            con.execute("UPDATE evraklar SET durum = ?, aciklama = ? WHERE id = ?",
                        ["verildi" if e["yon"] == "verilen" else "portfoy", "Çek işlemi geri alındı: " + neden.strip(), e["id"]])
    if h["tur"] == "tahsilat" and h["sozlesme_id"]:
        _disari = con.execute("SELECT COALESCE(SUM(e.tutar), 0) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id JOIN taksitler t "
                              f"ON t.id = e.taksit_id WHERE h.tur = 'mahsup' AND h.sozlesme_id = ? AND t.sozlesme_id <> ? AND {_GECERLI}",
                              [h["sozlesme_id"], h["sozlesme_id"]]).fetchone()[0]
        if _disari and sozlesme_alacagi(con, h["sozlesme_id"]) < h["tutar"]:
            raise Hata(f"Bu sözleşmenin alacağından başka bir sözleşmenin taksitine {kv.tl(_disari)} TL mahsup edilmiş. Tahsilatı iptal "
                       "etmeden önce o mahsubu iptal edin (velinin cari ekstresinde “Alacağın taksite mahsubu”).")
        _mahsup = con.execute(f"SELECT COALESCE(SUM(h.tutar), 0) FROM hareketler h WHERE h.tur = 'mahsup' AND h.sozlesme_id = ? AND {_GECERLI}",
                              [h["sozlesme_id"]]).fetchone()[0]
        _artan = h["tutar"] - con.execute("SELECT COALESCE(SUM(tutar), 0) FROM esleme WHERE hareket_id = ?", [hid]).fetchone()[0]
        if _mahsup and _artan > sozlesme_alacagi(con, h["sozlesme_id"]):
            raise Hata(f"Bu tahsilatın taksite bağlanmamış kısmı ({kv.tl(_artan)} TL) bir taksite mahsup edilmiş (toplam mahsup "
                       f"{kv.tl(_mahsup)} TL). Tahsilatı iptal etmeden önce o mahsubu iptal edin (velinin cari ekstresinde “Alacağın taksite "
                       "mahsubu”).")
        _net = ks.odenen_net(con, h["sozlesme_id"])
        if _net < h["tutar"] and con.execute(f"SELECT 1 FROM hareketler h WHERE h.tur = 'iade' AND h.sozlesme_id = ? AND {_GECERLI} LIMIT 1",
                                             [h["sozlesme_id"]]).fetchone():
            raise Hata("Bu tahsilattan veliye iade yapılmış; önce iadeyi iptal edin (velinin cari ekstresinde “Veliye iade”), sonra tahsilatı iptal "
                       "edin. İade doğruysa önce doğru tahsilatı girin.")
    _mahsup_hedefleri = [r[0] for r in con.execute("SELECT DISTINCT t.sozlesme_id FROM esleme e JOIN taksitler t ON t.id = e.taksit_id "
                                                   "WHERE e.hareket_id = ?", [hid])] if h["tur"] == "mahsup" else []
    _yeniden_acilan = {r[0] for r in con.execute("SELECT DISTINCT t.sozlesme_id FROM esleme e JOIN taksitler t ON t.id = e.taksit_id "
                                                 "WHERE e.hareket_id = ?", [hid])}
    con.execute("DELETE FROM esleme WHERE hareket_id = ?", [hid])
    con.execute("DELETE FROM mutabakat WHERE hareket_id = ?", [hid])
    if h["aktarim_id"] or kapali:
        _ekle(con, k, sirket_id=h["sirket_id"], tarih=date.today().isoformat(), tur="ters", tutar=h["tutar"],
              cari_id=h["cari_id"], cari_tutar=-h["cari_tutar"], hesap_id=h["hesap_id"], hesap_tutar=-h["hesap_tutar"],
              karsi_hesap_id=h["karsi_hesap_id"], karsi_tutar=-h["karsi_tutar"], arac=h["arac"], gider_turu=h["gider_turu"],
              aciklama=f"İptal ({h['belge_no'] or '#' + str(hid)}): {neden.strip()}", belge_no=h["belge_no"],
              sozlesme_id=h["sozlesme_id"], iptal_id=hid, senet_tutar=h["senet_tutar"] or 0)
    else:
        con.execute("UPDATE hareketler SET iptal = 1, aciklama = COALESCE(aciklama, '') || ' [İPTAL: ' || ? || ']' WHERE id = ?",
                    [neden.strip(), hid])
    for g in ek_hareketler:
        con.execute("DELETE FROM mutabakat WHERE hareket_id = ?", [g["id"]])
        if h["aktarim_id"] or kapali:
            _ekle(con, k, sirket_id=g["sirket_id"], tarih=date.today().isoformat(), tur="ters", tutar=g["tutar"], cari_id=g["cari_id"],
                  cari_tutar=-g["cari_tutar"], hesap_id=g["hesap_id"], hesap_tutar=-g["hesap_tutar"], arac=g["arac"],
                  aciklama=f"İptal ({g['belge_no'] or '#' + str(g['id'])}): {neden.strip()}", belge_no=g["belge_no"], iptal_id=g["id"])
        else:
            con.execute("UPDATE hareketler SET iptal = 1, aciklama = COALESCE(aciklama, '') || ' [İPTAL: ' || ? || ']' WHERE id = ?",
                        [neden.strip(), g["id"]])
    if komisyon is not None:
        g, g_neden = komisyon, f"bankaya geçiş iptal edildi – {neden.strip()}"
        if g["aktarim_id"] or kapali:
            _ekle(con, k, sirket_id=g["sirket_id"], tarih=date.today().isoformat(), tur="ters", tutar=g["tutar"], hesap_id=g["hesap_id"],
                  hesap_tutar=-g["hesap_tutar"], gider_turu=g["gider_turu"], aciklama=f"İptal (#{g['id']}): {g_neden}", belge_no=g["belge_no"],
                  iptal_id=g["id"])
        else:
            con.execute("UPDATE hareketler SET iptal = 1, aciklama = COALESCE(aciklama, '') || ' [İPTAL: ' || ? || ']' WHERE id = ?",
                        [g_neden, g["id"]])
        kv.gunluk(con, k["ad"], "Hareket iptal edildi", f"Gider #{g['id']} (POS komisyonu)", kv.tl(g["tutar"]), g_neden)
    if h["tur"] == "tahsilat" and h["sozlesme_id"]:
        ks.ayrilis_bakiyesi_guncelle(con, h["sozlesme_id"])
    for _sid in _mahsup_hedefleri:
        ks.ayrilis_bakiyesi_guncelle(con, _sid)
    for _sid in sorted(_yeniden_acilan):
        ks._artan_tahsilatlari_esle(con, _sid)
    if h["tur"] in ("tahsilat", "iade", "mahsup", "cek_karsiliksiz"):
        for _sid in sorted(_yeniden_acilan | set(_mahsup_hedefleri) | ({h["sozlesme_id"]} if h["sozlesme_id"] else set())):
            ks.kalan_borc_guncelle(con, _sid)
            ks._artan_tahsilatlari_esle(con, _sid)
    if senet_once is not None:
        ks.senet_dengesi(con, k, h["sozlesme_id"], senet_once, date.today().isoformat(), "Tahsilat iptali (ayrılmış öğrenci)")
    kv.gunluk(con, k["ad"], "Hareket iptal edildi", f"{HAREKET_TURLERI.get(h['tur'], h['tur'])} {h['belge_no'] or '#' + str(hid)}"
              + (f" (hareket #{hid})" if h["tur"] in ("gider_belgesi", "gider_belgesi_odeme") else ""),
              kv.tl(h["tutar"]), kv.NEDEN_KAYITTA if _kisiye_bagli(con, h) else neden.strip())
    con.commit()




def onceki_acilis(con, hesap_id=None, cari_id=None):
    alan, deger, sut = ("hesap_id", hesap_id, "hesap_tutar") if hesap_id else ("cari_id", cari_id, "cari_tutar")
    r = con.execute(f"SELECT COALESCE(SUM({sut}), 0), COUNT(*) FROM hareketler WHERE tur = 'acilis' AND iptal = 0 AND {alan} = ?", [deger]).fetchone()
    return int(r[0]), int(r[1])


def acilis(con, k, sirket_id, tarih, tutar, hesap_id=None, cari_id=None, aciklama="Açılış bakiyesi", ikinci_onay=False):
    kv.izin_iste(k, "muhasebe_yaz")
    tutar = int(tutar)
    if not tutar or (not hesap_id) == (not cari_id):
        raise Hata("Açılış için bir hesap ya da bir cari ve sıfırdan farklı bir tutar gerekir.")
    if hesap_id:
        _hesap(con, hesap_id, sirket_id)
    else:
        c = con.execute("SELECT sirket_id FROM cariler WHERE id = ?", [cari_id]).fetchone()
        if not c:
            raise Hata("Cari bulunamadı.")
        if c["sirket_id"] != sirket_id:
            raise Hata("Cari bu şirkete ait değil.")
    onceki, adet = onceki_acilis(con, hesap_id, cari_id)
    if adet and not ikinci_onay:
        raise Hata(f"Bu {'hesaba' if hesap_id else 'cariye'} daha önce açılış bakiyesi girilmiş ({kv.tl(onceki)} TL). Yanlışsa önce o kaydı iptal "
                   "edin; ek bir açılış (düzeltme) girmek istiyorsanız “İkinci açılış olduğunu biliyorum” kutusunu işaretleyin.")
    hid = _ekle(con, k, sirket_id=sirket_id, tarih=_tarih(tarih), tur="acilis", tutar=abs(tutar), hesap_id=hesap_id,
                hesap_tutar=tutar if hesap_id else 0, cari_id=cari_id, cari_tutar=tutar if cari_id else 0, aciklama=aciklama)
    kv.gunluk(con, k["ad"], "Açılış bakiyesi", f"{'hesap' if hesap_id else 'cari'} #{hesap_id or cari_id}" + _gunluk_izi(con, hid, False), None, kv.tl(tutar))
    con.commit()
    return hid


def sozlesme_borcu_var(con, sozlesme_id):
    return bool(ks.sozlesme_ozeti(con, sozlesme_id)["toplam"])


def veli_iade(con, k, sozlesme_id, tarih, tutar, hesap_id, aciklama=None):
    kv.izin_iste(k, "onay")
    s = ks.sozlesme_ozeti(con, sozlesme_id)
    kv.sube_izni_iste(con, k, s["sube_id"])
    sirket_id = s["sube"]["sirket_id"]
    tutar = int(tutar)
    cari_id = ks.veli_carisi(con, sirket_id, s["veli_id"])
    alacak = sozlesme_alacagi(con, sozlesme_id)
    if tutar <= 0 or tutar > alacak:
        raise Hata(f"İade tutarı bu sözleşmedeki alacağı ({kv.tl(max(0, alacak))} TL) aşamaz.")
    _hesap(con, hesap_id, sirket_id)
    hid = _ekle(con, k, sirket_id=sirket_id, tarih=_tarih(tarih), tur="iade", tutar=tutar, cari_id=cari_id, cari_tutar=tutar,
                hesap_id=hesap_id, hesap_tutar=-tutar, aciklama=aciklama or "Veliye iade", belge_no=s["no"], sozlesme_id=sozlesme_id)
    kv.gunluk(con, k["ad"], "Veliye iade", f"sözleşme {s['no']}" + _gunluk_izi(con, hid, False), None, kv.tl(tutar))
    con.commit()
    return hid


_GECERLI = "h.iptal = 0 AND h.id NOT IN (SELECT iptal_id FROM hareketler WHERE iptal_id IS NOT NULL)"


def sozlesme_bakiyesi(con, sid):
    b = con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND iptal = 0", [sid]).fetchone()[0]
    cikan = con.execute(f"SELECT COALESCE(SUM(h.tutar), 0) FROM hareketler h WHERE h.tur = 'mahsup' AND h.sozlesme_id = ? AND {_GECERLI}",
                        [sid]).fetchone()[0]
    giren = con.execute("SELECT COALESCE(SUM(e.tutar), 0) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id JOIN taksitler t "
                        f"ON t.id = e.taksit_id WHERE h.tur = 'mahsup' AND t.sozlesme_id = ? AND {_GECERLI}", [sid]).fetchone()[0]
    return int(b + cikan - giren)


def cari_taksit_farklari(con, sirket_id=None, sube_idler=None):
    q = lambda sql: {r[0]: int(r[1] or 0) for r in con.execute(sql) if r[0] is not None}
    bakiye = q("SELECT sozlesme_id, SUM(cari_tutar) FROM hareketler WHERE iptal = 0 AND sozlesme_id IS NOT NULL GROUP BY 1")
    for sid, t in q("SELECT (SELECT x.sozlesme_id FROM hareketler x WHERE x.evrak_id = h.evrak_id AND x.tur = 'tahsilat' AND x.sozlesme_id IS NOT NULL "
                    "ORDER BY x.id LIMIT 1), SUM(h.cari_tutar) FROM hareketler h WHERE h.tur = 'cek_karsiliksiz' AND h.iptal = 0 "
                    "AND h.sozlesme_id IS NULL AND h.evrak_id IS NOT NULL GROUP BY 1").items():
        bakiye[sid] = bakiye.get(sid, 0) + t
    ters = "h.id NOT IN (SELECT iptal_id FROM hareketler WHERE iptal_id IS NOT NULL)"
    cikan = q(f"SELECT h.sozlesme_id, SUM(h.tutar) FROM hareketler h WHERE h.tur = 'mahsup' AND h.iptal = 0 AND {ters} GROUP BY 1")
    giren = q("SELECT t.sozlesme_id, SUM(e.tutar) FROM hareketler h JOIN esleme e ON e.hareket_id = h.id JOIN taksitler t ON t.id = e.taksit_id "
              f"WHERE h.tur = 'mahsup' AND h.iptal = 0 AND {ters} GROUP BY 1")
    iade = q(f"SELECT h.sozlesme_id, SUM(h.cari_tutar) FROM hareketler h WHERE h.tur = 'iade' AND h.iptal = 0 AND {ters} GROUP BY 1")
    kdv = q("SELECT sozlesme_id, SUM(cari_tutar) FROM hareketler WHERE tur = 'kdv_farki' AND iptal = 0 AND sozlesme_id IS NOT NULL GROUP BY 1")
    odenen = q("SELECT e.taksit_id, SUM(e.tutar) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id WHERE h.iptal = 0 GROUP BY 1")
    acik, kalan_borc = {}, {}
    for tid, sid, tutar, sira in con.execute("SELECT id, sozlesme_id, tutar, sira FROM taksitler WHERE iptal = 0"):
        if sira == ks.KALAN_BORC_SIRA:
            kalan_borc[sid] = kalan_borc.get(sid, 0) + int(tutar)
        acik[sid] = acik.get(sid, 0) + max(0, int(tutar) - odenen.get(tid, 0))
    bagli = q("SELECT hareket_id, SUM(tutar) FROM esleme GROUP BY 1")
    artan = {}
    for hid, sid, tutar in con.execute("SELECT h.id, h.sozlesme_id, h.tutar FROM hareketler h LEFT JOIN evraklar ev ON ev.id = h.evrak_id WHERE "
                                       f"h.tur = 'tahsilat' AND h.iptal = 0 AND {ters} AND COALESCE(ev.durum, '') NOT IN ('karsiliksiz', 'iade')"):
        artan[sid] = artan.get(sid, 0) + int(tutar) - bagli.get(hid, 0)
    k, d = ["s.durum <> 'taslak'", "NOT (s.durum = 'iptal' AND s.no IS NULL)"], []
    if sirket_id:
        k.append("su.sirket_id = ?"); d.append(sirket_id)
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"); d += list(sube_idler)
    sonuc = []
    for r in con.execute("SELECT s.id, s.no, s.durum, v.ad AS veli, o.ad AS ogrenci, su.ad AS sube FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id "
                         f"JOIN veliler v ON v.id = s.veli_id JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE {' AND '.join(k)} ORDER BY v.ad, s.id", d):
        sid = r["id"]
        cari = bakiye.get(sid, 0) + cikan.get(sid, 0) - giren.get(sid, 0)
        taksit = acik.get(sid, 0)
        fark = cari - taksit
        if fark < 0 and r["durum"] != "iptal":
            alacak = max(0, artan.get(sid, 0) + max(0, -kdv.get(sid, 0)) - cikan.get(sid, 0) - iade.get(sid, 0) + kalan_borc.get(sid, 0))
            if taksit == 0 or -fark <= alacak:
                continue
        if fark:
            sonuc.append({"sozlesme_id": sid, "no": r["no"], "veli": r["veli"], "ogrenci": r["ogrenci"], "sube": r["sube"], "cari": cari,
                          "taksit": taksit, "fark": fark})
    return sonuc


_CARI_TAKSIT = {}


def cari_taksit_denetimi(con, sirket_id=None, sube_idler=None, bugun=None):
    anahtar = (str(kv.yol()), sirket_id, None if sube_idler is None else tuple(sorted(sube_idler)))
    imza = (str(bugun or date.today()), con.execute("SELECT MAX(id) FROM gunluk").fetchone()[0],
            con.execute("SELECT MAX(id) FROM hareketler").fetchone()[0])
    if con.in_transaction or _CARI_TAKSIT.get(anahtar, (None,))[0] != imza:
        sonuc = cari_taksit_farklari(con, sirket_id, sube_idler)
        if con.in_transaction:
            return sonuc
        _CARI_TAKSIT[anahtar] = (imza, sonuc)
    return _CARI_TAKSIT[anahtar][1]


def sozlesme_alacagi(con, sid):
    return max(0, -sozlesme_bakiyesi(con, sid))


def mahsup_edilebilir(con, kaynak_sid, hedef_sid):
    if int(kaynak_sid) != int(hedef_sid):
        return sozlesme_alacagi(con, kaynak_sid)
    acik = taksit_durumu(con, sozlesme_id=hedef_sid, yalniz_acik=True)
    return max(0, (int(acik["kalan"].sum()) if len(acik) else 0) - max(0, sozlesme_bakiyesi(con, hedef_sid)))


def mahsup_kaynaklari(con, hedef_sid, sube_idler=None):
    h = con.execute("SELECT s.veli_id, su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.id = ?", [hedef_sid]).fetchone()
    if not h:
        return []
    sonuc = []
    for r in con.execute("SELECT s.id, s.no, s.sube_id, o.ad AS ogrenci FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id JOIN ogrenciler o "
                         "ON o.id = s.ogrenci_id WHERE s.veli_id = ? AND su.sirket_id = ? AND s.durum IN ('onayli', 'ayrildi') "
                         "ORDER BY s.id = ? DESC, s.id", [h["veli_id"], h["sirket_id"], hedef_sid]).fetchall():
        if sube_idler is not None and r["sube_id"] not in sube_idler:
            continue
        tutar = mahsup_edilebilir(con, r["id"], hedef_sid)
        if tutar > 0:
            sonuc.append({"id": r["id"], "no": r["no"], "ogrenci": r["ogrenci"], "tutar": tutar})
    return sonuc


def mahsup_baska_sube(con, hedef_sid, sube_idler):
    return sube_idler is not None and len(mahsup_kaynaklari(con, hedef_sid)) > len(mahsup_kaynaklari(con, hedef_sid, sube_idler))


def iade_edilebilirler(con, sirket_id, sube_idler=None):
    satirlar = con.execute(
        "SELECT s.id, s.no, s.durum, s.sube_id, o.ad AS ogrenci, v.ad AS veli, c.id AS cari FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id "
        "JOIN veliler v ON v.id = s.veli_id JOIN subeler su ON su.id = s.sube_id JOIN cariler c ON c.veli_id = v.id AND c.sirket_id = su.sirket_id "
        "WHERE su.sirket_id = ? AND s.durum IN ('onayli', 'ayrildi')", [sirket_id]).fetchall()
    cb = cari_bakiyeleri(con, sirket_id, "veli")
    bakiye = {int(i): int(b) for i, b in zip(cb["id"], cb["bakiye"]) if b < 0}
    sonuc = []
    for r in satirlar:
        veli_alacagi = -bakiye.get(r["cari"], 0)
        if (sube_idler is not None and r["sube_id"] not in sube_idler) or (not veli_alacagi and r["durum"] != "ayrildi"):
            continue
        kendi = sozlesme_alacagi(con, r["id"])
        if kendi > 0 or veli_alacagi:
            sonuc.append({"id": r["id"], "no": r["no"], "ogrenci": r["ogrenci"], "veli": r["veli"], "alacak": kendi if sube_idler is not None else max(kendi, veli_alacagi)})
    return sonuc


def mahsup(con, k, kaynak_sid, taksit_id, tutar, tarih=None, aciklama=None):
    kv.izin_iste(k, "tahsilat_yaz")
    tutar = int(tutar or 0)
    if tutar <= 0:
        raise Hata("Mahsup tutarı sıfırdan büyük olmalı.")
    s = ks.sozlesme_ozeti(con, kaynak_sid)
    t = con.execute("SELECT t.id, t.sira, t.arac, t.sozlesme_id, s.veli_id, s.sube_id, s.no, s.durum, su.sirket_id FROM taksitler t "
                    "JOIN sozlesmeler s ON s.id = t.sozlesme_id JOIN subeler su ON su.id = s.sube_id WHERE t.id = ? AND t.iptal = 0",
                    [taksit_id]).fetchone()
    if not t or t["durum"] not in ("onayli", "ayrildi") or s["durum"] not in ("onayli", "ayrildi"):
        raise Hata("Mahsup yalnız onaylı (ya da ayrılmış) sözleşmenin açık taksitine yapılır.")
    kv.sube_izni_iste(con, k, s["sube_id"])
    kv.sube_izni_iste(con, k, t["sube_id"])
    sirket_id = s["sube"]["sirket_id"]
    if t["veli_id"] != s["veli_id"] or t["sirket_id"] != sirket_id:
        raise Hata("Mahsup yalnız aynı velinin aynı şirketteki sözleşmeleri arasında yapılır.")
    if t["arac"] == "senet":
        raise Hata("Senetli taksite mahsup yapılmaz. Senedi tahsilatla kapatın ya da alacağı senetsiz bir taksite mahsup edin.")
    tarih = _tarih(tarih or date.today())
    geri_tarih_denetle(k, tarih)
    kv.donem_denetle(con, sirket_id, tarih, "Mahsubun tarihi")
    acik = taksit_durumu(con, sozlesme_id=t["sozlesme_id"], yalniz_acik=True)
    kalan = int(acik[acik["id"] == int(taksit_id)]["kalan"].sum()) if len(acik) else 0
    if kalan <= 0:
        raise Hata("Bu taksitin açık borcu yok.")
    sinir = min(kalan, mahsup_edilebilir(con, kaynak_sid, t["sozlesme_id"]))
    if tutar > sinir:
        raise Hata(f"Mahsup edilebilecek tutar en çok {kv.tl(sinir)} TL (velinin bu sözleşmedeki alacağı ve taksitin kalanı kadar).")
    cari_id = ks.veli_carisi(con, sirket_id, s["veli_id"])
    no = f"MH{tarih[:4]}-{kv.sayac(con, 'mahsup|' + str(sirket_id) + '|' + tarih[:4]):06d}"
    hid = _ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="mahsup", tutar=tutar, cari_id=cari_id, cari_tutar=0,
                sozlesme_id=int(kaynak_sid), belge_no=no,
                aciklama=aciklama or (f"{s['no']} alacağından {t['no']} taksitine mahsup" if t["sozlesme_id"] != int(kaynak_sid)
                                      else f"{s['no']} fazla ödemesinin taksite mahsubu"))
    con.execute("INSERT INTO esleme (hareket_id, taksit_id, tutar) VALUES (?, ?, ?)", [hid, int(taksit_id), tutar])
    kv.gunluk(con, k["ad"], "Alacak taksite mahsup edildi", f"{no} · sözleşme {s['no']} → {t['no']}", None, kv.tl(tutar))
    con.commit()
    return hid


def acilis_fisi_tarihi(con, sirket_id):
    r = con.execute("SELECT tarih FROM acilis_fisleri WHERE sirket_id = ? AND tur = 'acilis' AND iptal = 0 ORDER BY id DESC LIMIT 1",
                    [sirket_id]).fetchone()
    return r[0] if r else None


def _ay_sonraki(ay):
    y, m = int(ay[:4]), int(ay[5:7])
    return f"{y + 1:04d}-01" if m == 12 else f"{y:04d}-{m + 1:02d}"


def ilk_acik_gun(con, sirket_id, fatura_tarihi, kapali=None, acilis_tarihi=None, onceki=False):
    kilit = kapali if isinstance(kapali, kv.DonemKilidi) else kv.DonemKilidi(con, sirket_id, kapali)
    kapali = kilit.kendi
    if acilis_tarihi is None:
        acilis_tarihi = acilis_fisi_tarihi(con, sirket_id)
    ay, sinir = _ay_sonraki(str(fatura_tarihi)[:7]), ileri_tarih_siniri()
    for _ in range(600):
        if ay + "-01" > sinir:
            return None
        if ay in kapali or (not onceki and kilit.kapali(ay)):
            ay = _ay_sonraki(ay)
            continue
        agustos = f"{int(ay[:4]) + (ay[5:7] >= '09'):04d}-08"
        if agustos in kapali:
            ay = _ay_sonraki(agustos)
            continue
        gun = max(ay + "-01", acilis_tarihi or "")
        return gun if gun <= sinir and gun[:7] not in kapali else None
    return None


def _kapanis_listeleri(con):
    sonuc = {}
    return sonuc


def _ay_listesi(gor, kilit, sirket_id, ay):
    g = gor.get((sirket_id, ay))
    if g is None and ay not in kilit.kendi and (sirket_id, kilit.sonraki_agustos(ay)) in gor:
        return {"fatura": frozenset(), "red": frozenset()}
    return g


def gec_yuklendi(yuklenme_zamani, kapanis_zamani, uuid=None, liste=None):
    if liste:
        return uuid not in liste["fatura"]
    return bool(yuklenme_zamani) and str(yuklenme_zamani) > str(kapanis_zamani or "")


def odeme(con, k, cari_id, tarih, tutar, arac, hesap_id=None, aciklama=None, cek=None):
    kv.izin_iste(k, "muhasebe_yaz")
    c = con.execute("SELECT * FROM cariler WHERE id = ?", [cari_id]).fetchone()
    if not c:
        raise Hata("Cari bulunamadı.")
    tutar = int(tutar)
    if tutar <= 0:
        raise Hata("Ödeme tutarı sıfırdan büyük olmalı.")
    kv.donem_denetle(con, c["sirket_id"], _tarih(tarih), "Ödemenin tarihi")
    evrak_id = None
    if arac == "cek":
        if not cek or not cek.get("vade"):
            raise Hata("Çek için vade tarihini girin.")
        hesap_id = _hesap_turu(con, c["sirket_id"], "verilen_cek")
        con.execute("INSERT INTO evraklar (sirket_id, tur, yon, cari_id, no, banka, vade, tutar, durum, zaman) "
                    "VALUES (?, 'cek', 'verilen', ?, ?, ?, ?, ?, 'verildi', ?)",
                    [c["sirket_id"], cari_id, cek.get("no"), cek.get("banka"), _tarih(cek["vade"]), tutar, kv.simdi()])
        evrak_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    elif not hesap_id:
        raise Hata("Paranın çıktığı hesabı seçin.")
    hs = _hesap(con, hesap_id, c["sirket_id"])
    if arac != "cek":
        arac_hesap_denetle(arac, hs["tur"], "odeme")
    hid = _ekle(con, k, sirket_id=c["sirket_id"], tarih=_tarih(tarih), tur="odeme", tutar=tutar, cari_id=cari_id, cari_tutar=tutar,
                hesap_id=hesap_id, hesap_tutar=-tutar, arac=arac, aciklama=aciklama, evrak_id=evrak_id)
    kv.gunluk(con, k["ad"], "Ödeme", f"cari #{cari_id}" + _gunluk_izi(con, hid, False), None, f"{kv.tl(tutar)} {kv.ARACLAR.get(arac, arac)}")
    con.commit()
    return hid


def cekler(con, sirket_id=None, yon=None, durum=None):
    k, d = ["e.tur = 'cek'"], []
    for alan, deger in (("e.sirket_id", sirket_id), ("e.yon", yon), ("e.durum", durum)):
        if deger:
            k.append(f"{alan} = ?"); d.append(deger)
    return pd.read_sql_query("SELECT e.id, e.yon, c.ad AS cari, e.no, e.banka, e.vade, e.tutar, e.durum FROM evraklar e "
                             f"LEFT JOIN cariler c ON c.id = e.cari_id WHERE {' AND '.join(k)} ORDER BY e.vade", con, params=d)


SENET_DURUMLARI = {None: "Vadesinde", "": "Vadesinde", "protesto": "Protesto edildi", "ertelendi": "Ertelendi"}


def senet_durum_adi(durum, vade, bugun=None):
    if durum != "protesto" and str(vade)[:10] < (bugun or date.today()).isoformat():
        return "Gecikti"
    return SENET_DURUMLARI.get(durum, "Vadesinde")


def senet_islem(con, k, taksit_id, islem, tarih=None, yeni_vade=None, aciklama=None):
    kv.izin_iste(k, "kayit_muhasebe_yaz")
    t = con.execute("SELECT t.*, s.no, s.sube_id FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id WHERE t.id = ?", [taksit_id]).fetchone()
    if not t or t["arac"] != "senet" or t["iptal"]:
        raise Hata("Senetli taksit bulunamadı.")
    kv.sube_izni_iste(con, k, t["sube_id"])
    kalan = int(taksit_durumu(con, sozlesme_id=t["sozlesme_id"]).set_index("id").loc[taksit_id, "kalan"])
    if kalan <= 0:
        raise Hata("Bu senet tahsil edilmiş.")
    ac = (aciklama or "").strip()
    if islem == "protesto":
        con.execute("UPDATE taksitler SET senet_durum = 'protesto', senet_not = ? WHERE id = ?",
                    [f"Protesto {_tarih(tarih or date.today())}" + (f": {ac}" if ac else ""), taksit_id])
        kv.gunluk(con, k["ad"], "Senet protesto edildi", f"senet {t['senet_no'] or '#' + str(taksit_id)} · sözleşme {t['no']}", None, kv.tl(kalan))
    elif islem == "ertele":
        if not yeni_vade:
            raise Hata("Yeni vadeyi girin.")
        yv = _tarih(yeni_vade)
        if yv <= t["vade"]:
            raise Hata("Yeni vade eski vadeden sonra olmalı.")
        con.execute("UPDATE taksitler SET vade = ?, senet_durum = 'ertelendi', senet_not = ? WHERE id = ?",
                    [yv, f"Ertelendi: {t['vade']} → {yv}" + (f" ({ac})" if ac else ""), taksit_id])
        kv.gunluk(con, k["ad"], "Senet ertelendi", f"senet {t['senet_no'] or '#' + str(taksit_id)} · sözleşme {t['no']}", t["vade"], yv)
    else:
        raise Hata("Geçersiz senet işlemi.")
    con.commit()


def iade_bekleyen_senetler(con, sirket_id=None, sube_idler=None):
    k, d = ["t.arac = 'senet'", "t.senet_iade IS NULL", "s.durum IN ('onayli', 'ayrildi', 'iptal')"], []
    if sirket_id:
        k.append("su.sirket_id = ?"); d.append(sirket_id)
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"); d += list(sube_idler)
    df = pd.read_sql_query(
        "SELECT t.id, t.senet_no, t.vade, t.tutar, t.iptal, v.ad AS veli, o.ad AS ogrenci, s.no, "
        "COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id WHERE e.taksit_id = t.id AND h.iptal = 0), 0) AS odenen "
        "FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id JOIN ogrenciler o ON o.id = s.ogrenci_id "
        "JOIN veliler v ON v.id = s.veli_id JOIN subeler su ON su.id = s.sube_id "
        f"WHERE {' AND '.join(k)} ORDER BY t.vade, t.id", con, params=d)
    df = df[(df["iptal"] == 1) | (df["odenen"] >= df["tutar"])].copy()
    df["neden"] = ["Taksit kapandı (ayrılış / plan değişikliği)" if i else "Taksit ödendi" for i in df["iptal"]]
    return df[["id", "senet_no", "vade", "tutar", "veli", "ogrenci", "no", "neden"]].reset_index(drop=True)


def senet_iade_et(con, k, taksit_id, tarih=None):
    kv.izin_iste(k, "kayit_muhasebe_yaz")
    t = con.execute("SELECT t.*, s.no, s.sube_id FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id WHERE t.id = ?", [taksit_id]).fetchone()
    if not t or t["arac"] != "senet":
        raise Hata("Senetli taksit bulunamadı.")
    kv.sube_izni_iste(con, k, t["sube_id"])
    if t["senet_iade"]:
        raise Hata("Bu senedin iadesi zaten kaydedilmiş.")
    odenen = con.execute("SELECT COALESCE(SUM(e.tutar), 0) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id "
                         "WHERE e.taksit_id = ? AND h.iptal = 0", [taksit_id]).fetchone()[0]
    if not t["iptal"] and odenen < t["tutar"]:
        raise Hata("Senedin taksiti henüz ödenmemiş; ödenmemiş senet veliye iade edilmez.")
    gun = _tarih(tarih or date.today())
    if con.execute("UPDATE taksitler SET senet_iade = ?, senet_iade_eden = ? WHERE id = ? AND senet_iade IS NULL",
                   [gun, k["ad"], taksit_id]).rowcount != 1:
        raise Hata("Senet başka bir kullanıcı tarafından değiştirildi; sayfayı yenileyin.")
    kv.gunluk(con, k["ad"], "Senet veliye iade edildi", f"senet {t['senet_no'] or '#' + str(taksit_id)} · sözleşme {t['no']}", None, gun)
    con.commit()


def vade_takvimi(con, sirket_id, baslangic=None, bitis=None):
    bugun = date.today()
    cek = cekler(con, sirket_id)
    satir = []
    for r in cek.itertuples():
        if r.durum in ("portfoy", "verildi"):
            satir.append({"vade": r.vade, "tur": "Alınan çek" if r.yon == "alinan" else "Verilen çek",
                          "yon": "tahsil" if r.yon == "alinan" else "odeme", "cari": r.cari or "", "no": r.no or "", "tutar": int(r.tutar),
                          "durum": EVRAK_DURUMLARI[r.durum], "id": int(r.id)})
    td = taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True)
    if not td.empty:
        dur = {r[0]: r[1] for r in con.execute("SELECT id, senet_durum FROM taksitler WHERE arac = 'senet'")}
        for r in td[td["arac"] == "senet"].itertuples():
            satir.append({"vade": r.vade, "tur": "Senet", "yon": "tahsil", "cari": r.veli, "no": r.senet_no or "", "tutar": int(r.kalan),
                          "durum": senet_durum_adi(dur.get(r.id), r.vade), "id": int(r.id)})
    df = pd.DataFrame(satir, columns=["vade", "tur", "yon", "cari", "no", "tutar", "durum", "id"])
    if baslangic:
        df = df[df["vade"] >= _tarih(baslangic)]
    if bitis:
        df = df[df["vade"] <= _tarih(bitis)]
    df["gecikme"] = [max(0, (bugun - date.fromisoformat(v)).days) for v in df["vade"]]
    return df.sort_values(["vade", "tur"]).reset_index(drop=True)


ETKIN = "h.iptal = 0"


def cari_bakiyesi(con, cari_id):
    return con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler h WHERE cari_id = ? AND iptal = 0", [cari_id]).fetchone()[0]


def hesap_bakiyeleri(con, sirket_id=None, tarih=None):
    kosul, d = "", []
    if tarih:
        kosul = " AND h.tarih <= ?"; d = [_tarih(tarih)] * 2
    df = pd.read_sql_query(
        "SELECT a.id, a.sirket_id, s.ad AS sirket, a.tur, a.ad, "
        f"COALESCE((SELECT SUM(h.hesap_tutar) FROM hareketler h WHERE h.hesap_id = a.id AND h.iptal = 0{kosul}), 0) + "
        f"COALESCE((SELECT SUM(h.karsi_tutar) FROM hareketler h WHERE h.karsi_hesap_id = a.id AND h.iptal = 0{kosul}), 0) AS bakiye "
        "FROM hesaplar a JOIN sirketler s ON s.id = a.sirket_id WHERE a.aktif = 1 ORDER BY s.ad, a.tur, a.ad", con, params=d)
    return df[df["sirket_id"] == sirket_id].reset_index(drop=True) if sirket_id else df


def cari_bakiyeleri(con, sirket_id=None, tur=None, sifirlar=False):
    k, d = ["1 = 1"], []
    if sirket_id:
        k.append("c.sirket_id = ?"); d.append(sirket_id)
    if tur:
        k.append("c.tur = ?"); d.append(tur)
    df = pd.read_sql_query(
        "SELECT c.id, c.sirket_id, c.tur, c.ad, c.vkn, c.luca_kod, COALESCE(SUM(CASE WHEN h.iptal = 0 THEN h.cari_tutar END), 0) AS bakiye, "
        "MAX(CASE WHEN h.iptal = 0 THEN h.tarih END) AS son_hareket FROM cariler c LEFT JOIN hareketler h ON h.cari_id = c.id "
        f"WHERE {' AND '.join(k)} GROUP BY c.id ORDER BY c.ad", con, params=d)
    return df if sifirlar else df[df["bakiye"] != 0].reset_index(drop=True)


def cari_ekstre(con, cari_id, baslangic=None, bitis=None):
    df = pd.read_sql_query("SELECT h.id, h.tarih, h.tur, h.belge_no, h.aciklama, h.arac, h.cari_tutar FROM hareketler h "
                           "WHERE h.cari_id = ? AND h.iptal = 0 AND h.cari_tutar <> 0 ORDER BY h.tarih, h.id", con, params=[cari_id])
    df["borc"] = df["cari_tutar"].clip(lower=0)
    df["alacak"] = (-df["cari_tutar"]).clip(lower=0)
    df["bakiye"] = df["cari_tutar"].cumsum()
    df["tur"] = df["tur"].map(lambda t: HAREKET_TURLERI.get(t, t))
    if baslangic:
        df = df[df["tarih"] >= _tarih(baslangic)]
    if bitis:
        df = df[df["tarih"] <= _tarih(bitis)]
    return df.drop(columns=["cari_tutar"]).reset_index(drop=True)


def yaslandirma(con, sirket_id=None, bugun=None, sube_idler=None):
    t = taksit_durumu(con, sirket_id=sirket_id, bugun=bugun, yalniz_acik=True, sube_idler=sube_idler)
    sutun = ["veli", "vadesi_gelmemis", "g1_30", "g31_60", "g61_90", "g90", "toplam"]
    if t.empty:
        return pd.DataFrame(columns=sutun)
    dilim = lambda g: "vadesi_gelmemis" if g <= 0 else "g1_30" if g <= 30 else "g31_60" if g <= 60 else "g61_90" if g <= 90 else "g90"
    t["dilim"] = t["gecikme"].map(dilim)
    p = t.pivot_table(index=["veli_id", "veli"], columns="dilim", values="kalan", aggfunc="sum", fill_value=0).reset_index()
    for s in sutun[1:-1]:
        if s not in p:
            p[s] = 0
    p["toplam"] = p[sutun[1:-1]].sum(axis=1)
    return p[["veli_id"] + sutun].sort_values("toplam", ascending=False).reset_index(drop=True)


def tahsilat_listesi(con, sirket_id=None, baslangic=None, bitis=None, sube_idler=None, urun=False):
    if sube_idler is not None and ks.sube_gecmisleri(con):
        return tarihli_sube_suz(con, tahsilat_listesi(con, sirket_id, baslangic, bitis, urun=urun), "sube_tarihi", sube_idler).reset_index(drop=True)
    t_ = "('tahsilat', 'urun_tahsilat')" if urun else "('tahsilat')"
    cek_ = f"(SELECT MIN(t.tarih) FROM hareketler t WHERE t.evrak_id = COALESCE(i.evrak_id, h.evrak_id) AND t.tur IN {t_})"
    cekz_ = f"(SELECT t.zaman FROM hareketler t WHERE t.evrak_id = COALESCE(i.evrak_id, h.evrak_id) AND t.tur IN {t_} ORDER BY t.tarih, t.id LIMIT 1)"
    k, d = [f"(h.tur IN {t_} OR (h.tur = 'ters' AND i.tur IN {t_}) OR ('cek_karsiliksiz' IN (h.tur, i.tur) AND {cek_} IS NOT NULL))", "h.iptal = 0"], []
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"); d += list(sube_idler)
    for kosul, deger in (("h.sirket_id = ?", sirket_id), ("h.tarih >= ?", baslangic and _tarih(baslangic)),
                         ("h.tarih <= ?", bitis and _tarih(bitis))):
        if deger:
            k.append(kosul); d.append(deger)
    return pd.read_sql_query(
        "SELECT h.id, h.tarih, h.belge_no AS makbuz, c.ad AS veli, o.ad AS ogrenci, s.no AS sozlesme, s.id AS sozlesme_id, "
        "CASE WHEN 'cek_karsiliksiz' IN (h.tur, COALESCE(i.tur, '')) THEN 'cek' ELSE h.arac END AS arac, a.ad AS hesap, "
        f"CASE WHEN h.tur IN {t_} OR i.tur = 'cek_karsiliksiz' THEN h.tutar ELSE -h.tutar END AS tutar, h.kullanici, h.zaman AS giris, "
        "CASE WHEN h.tur = 'cek_karsiliksiz' THEN CASE WHEN h.aciklama LIKE 'Çek iadesi%' THEN 'Çek iadesi' ELSE 'Karşılıksız çek' END "
        "WHEN i.tur = 'cek_karsiliksiz' THEN 'Çek işlemi geri alındı' WHEN h.tur = 'ters' THEN 'İptal' "
        "WHEN EXISTS (SELECT 1 FROM hareketler x WHERE x.iptal_id = h.id) THEN 'İptal edildi' ELSE '' END AS durum, "
        f"CASE WHEN 'cek_karsiliksiz' IN (h.tur, COALESCE(i.tur, '')) THEN {cek_} ELSE COALESCE(i.tarih, h.tarih) END AS sube_tarihi, "
        f"CASE WHEN 'cek_karsiliksiz' IN (h.tur, COALESCE(i.tur, '')) THEN {cekz_} ELSE COALESCE(i.zaman, h.zaman) END AS sube_zamani, "
        f"CASE WHEN h.tur IN {t_} THEN COALESCE((SELECT CASE e.durum WHEN 'karsiliksiz' THEN 'Karşılıksız çıktı' WHEN 'iade' THEN 'Çek iade edildi' END "
        "FROM evraklar e WHERE e.id = h.evrak_id AND e.tur LIKE '%cek%'), '') ELSE '' END AS cek_durumu "
        "FROM hareketler h LEFT JOIN hareketler i ON h.tur = 'ters' AND i.id = h.iptal_id JOIN cariler c ON c.id = h.cari_id "
        "LEFT JOIN sozlesmeler s ON s.id = COALESCE(h.sozlesme_id, i.sozlesme_id) "
        "LEFT JOIN ogrenciler o ON o.id = s.ogrenci_id LEFT JOIN hesaplar a ON a.id = h.hesap_id "
        f"WHERE {' AND '.join(k)} ORDER BY h.tarih DESC, h.id DESC", con, params=d)


def _iptal_nedeni(r):
    if r["t_neden"]:
        return r["t_neden"].split("): ", 1)[-1]
    a = r["aciklama"] or ""
    return a.split("[İPTAL: ", 1)[-1].rstrip("]") if "[İPTAL: " in a else ("[anonimleştirildi]" if a == "[anonimleştirildi]" else "")


def iptal_makbuzlari(con, sirket_id=None, baslangic=None, bitis=None, sube_idler=None):
    k, d = ["h.tur IN ('tahsilat', 'urun_tahsilat')", "(h.iptal = 1 OR t.id IS NOT NULL)"], []
    if sirket_id:
        k.append("h.sirket_id = ?"); d.append(sirket_id)
    gunluk = {}
    for hedef, kim, zaman, neden in con.execute("SELECT hedef, kullanici, zaman, yeni FROM gunluk WHERE islem IN ('Hareket iptal edildi', 'Ürün tahsilatı iptal edildi') ORDER BY id"):
        gunluk.setdefault(str(hedef or "").split(" ")[-1], (kim, zaman, neden))
    sonuc = []
    bas, bit = (baslangic and _tarih(baslangic)) or "", (bitis and _tarih(bitis)) or "9999"
    for r in con.execute(
            "SELECT h.id, h.tarih, h.belge_no, h.tutar, h.kullanici, h.aciklama, h.zaman, c.ad AS veli, o.ad AS ogrenci, s.no AS sozlesme, s.sube_id, h.sozlesme_id, "
            "t.kullanici AS t_kim, t.zaman AS t_zaman, t.aciklama AS t_neden FROM hareketler h LEFT JOIN hareketler t ON t.iptal_id = h.id AND t.tur = 'ters' "
            "LEFT JOIN cariler c ON c.id = h.cari_id LEFT JOIN sozlesmeler s ON s.id = h.sozlesme_id LEFT JOIN ogrenciler o ON o.id = s.ogrenci_id "
            f"WHERE {' AND '.join(k)} ORDER BY h.tarih DESC, h.id DESC", d):
        kim, zaman, neden = gunluk.get(str(r["belge_no"] or f"#{r['id']}"), (r["t_kim"], r["t_zaman"], None))
        neden = _iptal_nedeni(r) or (neden if neden != kv.NEDEN_KAYITTA else "") or ""
        if not (bas <= r["tarih"] <= bit or zaman and bas <= zaman[:10] <= bit):
            continue
        sonuc.append({"id": r["id"], "makbuz": r["belge_no"], "tarih": r["tarih"], "tutar": int(r["tutar"]), "veli": r["veli"], "ogrenci": r["ogrenci"], "sozlesme": r["sozlesme"],
                      "giren": r["kullanici"], "iptal_eden": kim, "iptal_zamani": zaman, "neden": neden, "sube_id": r["sube_id"], "sozlesme_id": r["sozlesme_id"], "sube_zamani": r["zaman"]})
    df = pd.DataFrame(sonuc, columns=["id", "makbuz", "tarih", "tutar", "veli", "ogrenci", "sozlesme", "giren", "iptal_eden", "iptal_zamani", "neden", "sube_id", "sozlesme_id", "sube_zamani"])
    if sube_idler is not None:
        df = (tarihli_sube_suz(con, df, "tarih", sube_idler) if len(df) and ks.sube_gecmisleri(con) else df[df["sube_id"].isin(list(sube_idler))]).reset_index(drop=True)
    return df.drop(columns="sube_zamani")


def _taksitsiz_ayrilanlar(con, sirket_id, donem, sube_idler=None):
    sk = "" if sube_idler is None else f" AND s.sube_id IN ({','.join(str(int(i)) for i in sube_idler) or 'NULL'})"
    satir = []
    for r in con.execute(
            "SELECT s.id, s.no, o.ad AS ogrenci, s.ogrenci_id, v.ad AS veli, v.cep, s.veli_id, su.ad AS sube, su.sirket_id, s.sinif, s.ayrilis_tarihi "
            "FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id JOIN subeler su ON su.id = s.sube_id "
            f"WHERE su.sirket_id = ? AND (? IS NULL OR s.donem = ?) AND s.durum = 'ayrildi'{sk} AND NOT EXISTS (SELECT 1 FROM taksitler t WHERE "
            "t.sozlesme_id = s.id AND t.iptal = 0)", [sirket_id, donem, donem]).fetchall():
        hak = _ayrilan_tutari(con, r["id"])
        satir.append({**{a: r[a] for a in r.keys() if a not in ("id", "ayrilis_tarihi")}, "id": -r["id"], "sozlesme_id": r["id"],
                      "sira": ks.AYRILIS_BAKIYESI_SIRA, "vade": str(r["ayrilis_tarihi"] or "")[:10], "tutar": hak, "arac": "havale", "senet_no": None,
                      "odenen": max(0, min(hak, ks.odenen_net(con, r["id"]))), "kalan": 0, "gecikme": 0})
    return satir


def _ayrilan_tutari(con, sid):
    return int(ks.ayrilis_hak_edilen(con, sid)) + int(con.execute(
        "SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0", [sid]).fetchone()[0])


def hak_edilene_gore(con, td, kapsam=None):
    ek_ = _taksitsiz_ayrilanlar(con, *kapsam) if kapsam else []
    if ek_:
        e_ = pd.DataFrame(ek_, columns=list(td.columns) if len(td.columns) else None)
        return pd.concat([hak_edilene_gore(con, td), e_], ignore_index=True) if not td.empty else e_
    if td.empty:
        return td
    ids = sorted({int(x) for x in td["sozlesme_id"]})
    ayr = {r[0] for r in con.execute(f"SELECT id FROM sozlesmeler WHERE durum = 'ayrildi' AND id IN ({','.join('?' * len(ids))})", ids)}
    kb_ = (td["sira"] == ks.KALAN_BORC_SIRA) & ~td["sozlesme_id"].isin(ayr)
    if kb_.any():
        td = td.assign(tutar=td["tutar"].where(~kb_, 0), odenen=td["odenen"].where(~kb_, 0))
    if not ayr:
        return td
    parcalar, degisti = [td[~td["sozlesme_id"].isin(ayr)]], False
    for sid in sorted(ayr):
        g = td[td["sozlesme_id"] == sid]
        hak = _ayrilan_tutari(con, sid)
        if int(g["tutar"].sum()) == hak:
            parcalar.append(g)
            continue
        r = g.iloc[[-1]].copy()
        r["tutar"], r["odenen"], r["kalan"] = hak, min(int(g["odenen"].sum()), hak), int(g["kalan"].sum())
        r["vade"], r["gecikme"] = (g[g["kalan"] > 0] if (g["kalan"] > 0).any() else g)["vade"].max(), g["gecikme"].max()
        parcalar.append(r)
        degisti = True
    return pd.concat(parcalar).sort_index() if degisti else td


def _ay_sonu_gunu(ay):
    import calendar
    y, a = int(str(ay)[:4]), int(str(ay)[5:7])
    return date(y, a, calendar.monthrange(y, a)[1]).isoformat()


def ay_paylari(con, sid, toplam, ayrilis=True):
    import kayit_aktarim as ka
    s = con.execute("SELECT donem, tarih, durum, ayrilis_tarihi FROM sozlesmeler WHERE id = ?", [int(sid)]).fetchone()
    s_aylar = ka.sozlesme_fatura_aylari(con, s["donem"], s["tarih"], int(sid)) if s else []
    if not s_aylar:
        return {}
    n = len(s_aylar)
    pay_ = lambda net, i: net // n if i < n - 1 else net - (net // n) * (n - 1)
    netler = [int(r[0]) for r in con.execute("SELECT net FROM sozlesme_kalem WHERE sozlesme_id = ? AND net > 0", [int(sid)])]
    if sum(netler) == int(toplam) or (ayrilis and s["durum"] == "ayrildi"):
        olagan = {a: sum(pay_(net, i) for net in netler) for i, a in enumerate(s_aylar)}
    else:
        olagan = {a: pay_(int(toplam), i) for i, a in enumerate(s_aylar)}
    ayr_ay = (s["ayrilis_tarihi"] or "")[:7] if ayrilis and s["durum"] == "ayrildi" else ""
    son_ay = max(ayr_ay, s_aylar[0]) if ayr_ay and ayr_ay <= s_aylar[-1] else None
    paylar = {a: olagan[a] for a in s_aylar if not son_ay or a < son_ay}
    son = son_ay or s_aylar[-1]
    paylar[son] = int(toplam) - sum(v for a, v in paylar.items() if a != son)
    return paylar


def ay_subeleri(con, sid, gecmis, guncel, aylar):
    liste = {r[0]: r[1] for r in con.execute(
        "SELECT f.ay, MIN(substr(a.zaman, 1, 10)) FROM fatura_listesi f JOIN aktarimlar a ON a.id = f.aktarim_id "
        "WHERE f.sozlesme_id = ? GROUP BY f.ay", [int(sid)])}
    sonuc = {}
    for ay in aylar:
        gun = _ay_sonu_gunu(ay)
        if liste.get(ay) and liste[ay] < gun:
            gun = liste[ay]
        sonuc[ay] = ks.sube_tarihte(gecmis, sid, guncel, gun)
    return sonuc


def subelere_bol(con, sid, toplam, gecmis, guncel, bugun=None, ayrilis=True):
    if int(sid) not in gecmis:
        return {guncel: int(toplam)}
    paylar = ay_paylari(con, sid, toplam, ayrilis)
    if not paylar:
        return {ks.sube_tarihte(gecmis, sid, guncel, _tarih(bugun or date.today())): int(toplam)}
    sonuc = {}
    for ay, sube in ay_subeleri(con, sid, gecmis, guncel, paylar).items():
        sonuc[sube] = sonuc.get(sube, 0) + paylar[ay]
    return sonuc


def tahsil_subeleri(con, sid, toplam, gecmis, guncel, bugun=None):
    if int(sid) not in gecmis:
        return {guncel: int(toplam)}
    sonuc, kalan = {}, int(toplam)
    for tarih, tutar, zaman in con.execute(
            "SELECT h.tarih, e.tutar, h.zaman FROM esleme e JOIN hareketler h ON h.id = e.hareket_id JOIN taksitler t ON t.id = e.taksit_id "
            "WHERE t.sozlesme_id = ? AND t.iptal = 0 AND h.iptal = 0 ORDER BY h.tarih, h.id", [int(sid)]).fetchall():
        x = min(int(tutar), kalan)
        if x <= 0:
            break
        sube = ks.tahsilat_subesi(con, gecmis, sid, guncel, tarih, zaman)
        sonuc[sube] = sonuc.get(sube, 0) + x
        kalan -= x
    if kalan:
        sube = ks.sube_tarihte(gecmis, sid, guncel, _tarih(bugun or date.today()))
        sonuc[sube] = sonuc.get(sube, 0) + kalan
    return sonuc


DAGITIM_SUTUNLARI = ["tutar", "tahsil", "vg", "vg_od", "vg_odm", "bu_ay", "kalan", "gec"]


def subeye_dagit(con, th, bugun=None):
    bugun = _tarih(bugun or date.today())
    if th.empty:
        return pd.DataFrame(columns=["sozlesme_id", "sube_id"] + DAGITIM_SUTUNLARI)
    gecmis = ks.sube_gecmisleri(con)
    ids = sorted({int(x) for x in th["sozlesme_id"]})
    guncel = {r[0]: r[1] for r in con.execute(f"SELECT id, sube_id FROM sozlesmeler WHERE id IN ({','.join('?' * len(ids))})", ids)}
    vg = th["vade"] <= bugun
    t = th.assign(sozlesme_id=th["sozlesme_id"].astype("int64"), sube_id=th["sozlesme_id"].astype("int64").map(guncel),
                  tahsil=th["odenen"], vg=th["tutar"].where(vg, 0), vg_od=th["odenen"].where(vg, 0),
                  vg_odm=th[["odenen", "tutar"]].min(axis=1).where(vg, 0), bu_ay=th["tutar"].where(th["vade"].str[:7] == bugun[:7], 0),
                  gec=th["kalan"].where(th["vade"] < bugun, 0))
    nakilli = t["sozlesme_id"].isin(set(gecmis))
    parcalar = [t[~nakilli][["sozlesme_id", "sube_id"] + DAGITIM_SUTUNLARI]]
    ek = []
    for sid, g in t[nakilli].groupby("sozlesme_id"):
        sid, gun = int(sid), guncel[int(sid)]
        bugunku = ks.sube_tarihte(gecmis, sid, gun, bugun)
        for r in g.itertuples():
            ek.append({"sozlesme_id": sid, "sube_id": ks.sube_tarihte(gecmis, sid, gun, r.vade), "vg": r.vg, "vg_od": r.vg_od,
                       "vg_odm": r.vg_odm, "bu_ay": r.bu_ay})
            ek.append({"sozlesme_id": sid, "sube_id": bugunku, "kalan": r.kalan, "gec": r.gec})
        for sube, x in subelere_bol(con, sid, int(g["tutar"].sum()), gecmis, gun, bugun).items():
            ek.append({"sozlesme_id": sid, "sube_id": sube, "tutar": x})
        for sube, x in tahsil_subeleri(con, sid, int(g["odenen"].sum()), gecmis, gun, bugun).items():
            ek.append({"sozlesme_id": sid, "sube_id": sube, "tahsil": x})
    if ek:
        parcalar.append(pd.DataFrame(ek).reindex(columns=["sozlesme_id", "sube_id"] + DAGITIM_SUTUNLARI).fillna(0))
    d = pd.concat(parcalar, ignore_index=True)
    d[DAGITIM_SUTUNLARI] = d[DAGITIM_SUTUNLARI].astype("int64")
    return d.groupby(["sozlesme_id", "sube_id"], as_index=False)[DAGITIM_SUTUNLARI].sum()


def nakil_gidenler(con, sirket_id, donem, sube_idler, bugun=None, durumlar=("onayli",)):
    bugun = _tarih(bugun or date.today())
    gecmis = ks.sube_gecmisleri(con)
    if not gecmis:
        return {}
    kume = None if sube_idler is None else {int(i) for i in sube_idler}
    sonuc = {}
    yer = ",".join("?" * len(durumlar))
    for sid, gun, durum, ayr in con.execute(
            f"SELECT s.id, s.sube_id, s.durum, s.ayrilis_tarihi FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? "
            f"AND s.donem = ? AND s.durum IN ({yer})", [sirket_id, donem, *durumlar]).fetchall():
        if sid not in gecmis:
            continue
        gun_ = min(bugun, str(ayr)[:10]) if durum == "ayrildi" and ayr else bugun
        simdi = ks.sube_tarihte(gecmis, sid, gun, gun_)
        for sube in {s_ for b_, s_ in gecmis[sid] if b_ <= gun_} - {simdi}:
            if kume is None or sube in kume:
                sonuc[sube] = sonuc.get(sube, 0) + 1
    return sonuc


def tarihli_sube_suz(con, df, tarih_sutun, sube_idler):
    if df.empty:
        return df
    gecmis = ks.sube_gecmisleri(con)
    kume = {int(i) for i in sube_idler}
    ids = sorted({int(x) for x in df["sozlesme_id"].dropna()})
    guncel = {r[0]: r[1] for r in con.execute(f"SELECT id, sube_id FROM sozlesmeler WHERE id IN ({','.join('?' * len(ids)) or 'NULL'})", ids)}
    zaman = df["sube_zamani"] if "sube_zamani" in df else [None] * len(df)
    tut = [sid == sid and int(sid) in guncel and ks.tahsilat_subesi(con, gecmis, int(sid), guncel[int(sid)], t, z) in kume
           for sid, t, z in zip(df["sozlesme_id"], df[tarih_sutun], zaman)]
    return df[tut]


def ana_ozet(con, sirket_id, donem, bugun=None, sube_idler=None):
    bugun = date.fromisoformat(_tarih(bugun or date.today()))
    gecen_yil = date(bugun.year - 1, bugun.month, min(bugun.day, 28)).isoformat()
    say = lambda sql, d: con.execute(sql, d).fetchone()[0] or 0
    sk = "" if sube_idler is None else f" AND s.sube_id IN ({','.join(str(int(i)) for i in sube_idler) or 'NULL'})"
    temel = "FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? AND s.donem = ?" + sk
    ogrenci = say(f"SELECT COUNT(*) {temel} AND s.durum = 'onayli'", [sirket_id, donem])
    onceki = say(f"SELECT COUNT(*) {temel} AND s.durum IN ('onayli', 'ayrildi') AND s.tarih <= ?", [sirket_id, donem - 1, gecen_yil])
    onceki_var = bool(say(f"SELECT COUNT(*) {temel}", [sirket_id, donem - 1]))
    taslak = say(f"SELECT COUNT(*) {temel} AND s.durum = 'taslak'", [sirket_id, donem])
    ayrilan = say(f"SELECT COUNT(*) {temel} AND s.durum = 'ayrildi'", [sirket_id, donem])
    td = taksit_durumu(con, sirket_id=sirket_id, donem=donem, bugun=bugun, sube_idler=sube_idler)
    th_ = hak_edilene_gore(con, td, (sirket_id, donem, sube_idler))
    acik = td[td["kalan"] > 0]
    geciken = acik[acik["gecikme"] > 0]
    ay = bugun.isoformat()[:7]
    bu_ay = td[td["vade"].str[:7] == ay]
    gecmis = ks.sube_gecmisleri(con) if sube_idler is not None else {}
    dag = nakil_giden = None
    if gecmis:
        kume = {int(i) for i in sube_idler}
        td_tum = taksit_durumu(con, sirket_id=sirket_id, donem=donem, bugun=bugun)
        dag = subeye_dagit(con, hak_edilene_gore(con, td_tum, (sirket_id, donem, None)), bugun)
        dag = dag[dag["sube_id"].isin(kume)]
        bu_ay = tarihli_sube_suz(con, td_tum[td_tum["vade"].str[:7] == ay], "vade", kume)
        nakil_giden = sum(nakil_gidenler(con, sirket_id, donem, kume, bugun, ("onayli", "ayrildi")).values())
    siniflar = pd.read_sql_query(
        "SELECT s.sinif, COUNT(*) AS ogrenci, COALESCE(SUM((SELECT SUM(net) FROM sozlesme_kalem WHERE sozlesme_id = s.id)), 0) AS tutar "
        f"{temel} AND s.durum = 'onayli' GROUP BY s.sinif", con, params=[sirket_id, donem])
    son_kayit = pd.read_sql_query(
        "SELECT s.id, s.tarih, s.no, o.ad AS ogrenci, s.sinif, su.ad AS sube FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id "
        f"JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE su.sirket_id = ? AND s.durum = 'onayli'{sk} ORDER BY s.tarih DESC, s.id DESC LIMIT 5",
        con, params=[sirket_id])
    th = (tarihli_sube_suz(con, tahsilat_listesi(con, sirket_id), "sube_tarihi", sube_idler) if gecmis
          else tahsilat_listesi(con, sirket_id, sube_idler=sube_idler))
    if gecmis:
        ek = {}
        for sid, gun, sinif, net in con.execute(
                "SELECT s.id, s.sube_id, s.sinif, (SELECT COALESCE(SUM(net), 0) FROM sozlesme_kalem WHERE sozlesme_id = s.id) FROM sozlesmeler s "
                "JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? AND s.donem = ? AND s.durum = 'onayli'", [sirket_id, donem]).fetchall():
            if sid in gecmis:
                pay = sum(x for s_, x in subelere_bol(con, sid, int(net), gecmis, gun, bugun).items() if s_ in kume)
                ek[sinif] = ek.get(sinif, 0) + pay - (int(net) if gun in kume else 0)
        for sinif, x in ek.items():
            if not x:
                continue
            if sinif in set(siniflar["sinif"]):
                siniflar.loc[siniflar["sinif"] == sinif, "tutar"] += x
            else:
                siniflar = pd.concat([siniflar, pd.DataFrame([{"sinif": sinif, "ogrenci": 0, "tutar": x}])], ignore_index=True)
    gecen_sinif = pd.read_sql_query(
        f"SELECT s.sinif, COUNT(*) AS gecen {temel} AND s.durum IN ('onayli', 'ayrildi') AND s.tarih <= ? GROUP BY s.sinif",
        con, params=[sirket_id, donem - 1, gecen_yil])
    siniflar = siniflar.merge(gecen_sinif, on="sinif", how="left") if onceki_var else siniflar.assign(gecen=None)
    yedi = date.fromordinal(bugun.toordinal() + 7).isoformat()
    vt7 = vade_takvimi(con, sirket_id, None, yedi)
    if sube_idler is not None:
        vt7 = vt7.iloc[0:0]
    yakin_cek = vt7
    if dag is not None:
        sozlesme_, tahsil_, vg_, vg_od_ = (int(dag[c].sum()) for c in ("tutar", "tahsil", "vg", "vg_odm"))
    else:
        sozlesme_ = int(th_["tutar"].sum()) if not th_.empty else 0
        tahsil_ = int(th_["odenen"].sum()) if not th_.empty else 0
        vg_ = int(th_[th_["vade"] <= bugun.isoformat()]["tutar"].sum()) if not th_.empty else 0
        vg_od_ = int(th_[th_["vade"] <= bugun.isoformat()][["odenen", "tutar"]].min(axis=1).sum()) if not th_.empty else 0
    return {
        "ogrenci": ogrenci, "onceki": onceki if onceki_var else None, "taslak": taslak, "ayrilan": ayrilan, "nakil_giden": nakil_giden or 0,
        "sozlesme": sozlesme_, "tahsil": tahsil_, "vadesi_gelen": vg_, "vadesi_gelen_odenen": vg_od_,
        "kalan": int(acik["kalan"].sum()) if not acik.empty else 0,
        "geciken": int(geciken["kalan"].sum()) if not geciken.empty else 0, "geciken_veli": int(geciken["veli_id"].nunique()) if not geciken.empty else 0,
        "bu_ay_plan": int(bu_ay["tutar"].sum()) if not bu_ay.empty else 0,
        "bu_ay_tahsil": int(th[(th["tarih"].str[:7] == ay) & th["sozlesme"].fillna("").str.startswith(str(donem))]["tutar"].sum()) if not th.empty else 0,
        "bugun_vade": int((acik["vade"] == bugun.isoformat()).sum()) if not acik.empty else 0,
        "bugun_vade_tutar": int(acik[acik["vade"] == bugun.isoformat()]["kalan"].sum()) if not acik.empty else 0,
        "yakin_cek": len(yakin_cek), "yakin_senet": int((yakin_cek["tur"] == "Senet").sum()), "vade7_tahsil": int(vt7[vt7["yon"] == "tahsil"]["tutar"].sum()),
        "vade7_odeme": int(vt7[vt7["yon"] == "odeme"]["tutar"].sum()), "vade7": vt7, "siniflar": siniflar, "son_kayit": son_kayit,
        "son_tahsilat": th[th["durum"] == ""].sort_values(["tarih", "id"], ascending=False).head(5) if not th.empty else th,
        "aylik": aylik_tahsilat(con, sirket_id, donem, sube_idler),
    }


def aylik_tahsilat(con, sirket_id=None, donem=None, sube_idler=None):
    if sube_idler is not None and ks.sube_gecmisleri(con):
        t = tarihli_sube_suz(con, taksit_durumu(con, sirket_id=sirket_id, donem=donem), "vade", sube_idler)
        th = tarihli_sube_suz(con, tahsilat_listesi(con, sirket_id), "sube_tarihi", sube_idler)
    else:
        t = taksit_durumu(con, sirket_id=sirket_id, donem=donem, sube_idler=sube_idler)
        th = tahsilat_listesi(con, sirket_id, sube_idler=sube_idler)
    plan = t.assign(ay=t["vade"].str[:7]).groupby("ay")["tutar"].sum() if not t.empty else pd.Series(dtype="int64")
    if donem and not th.empty:
        th = th[th["sozlesme"].fillna("").str.startswith(str(donem))]
    ger = th.assign(ay=th["tarih"].str[:7]).groupby("ay")["tutar"].sum() if not th.empty else pd.Series(dtype="int64")
    df = pd.concat([plan.rename("plan"), ger.rename("tahsilat")], axis=1).fillna(0).astype("int64").sort_index()
    return df.reset_index().rename(columns={"index": "ay"})
