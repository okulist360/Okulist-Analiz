# Tüm hakları Dijital Eğitim'e aittir.
import calendar
import json
import re
from datetime import date
from pathlib import Path

import kayit_vt as kv
import veritabani as vt

INDIRIM_TURLERI = {"kardes": "Kardeş İndirimi", "personel": "Personel Çocuğu İndirimi", "basari": "Başarı İndirimi",
                   "sehit_gazi": "Şehit/Gazi Çocuğu ve 2828 veya 5395 Sayılı Kanunlara Tabi Çocuk İndirimi"}
INDIRIM_TUR_ADLARI = {"kardes": "Kardeş", "personel": "Personel çocuğu", "basari": "Başarı",
                      "sehit_gazi": "Şehit / gazi çocuğu, 2828 / 5395", "diger": "Diğer"}
UCRETSIZ_NEDENLER = {"sehit_gazi": "Şehit Gazi Çocuğu", "kanun": "2828 veya 5395 Sayılı Kanunlara Tabi Öğrenci", "diger": "Diğer"}
UCRETSIZ_GIZLI = "_yetkili"
DURUMLAR = {"taslak": "Taslak", "onayli": "Onaylı", "iptal": "İptal", "ayrildi": "Ayrıldı"}
SINIFLAR = ["Ana Sınıfı"] + [f"{i}. Sınıf" for i in range(1, 13)]


DEGISTI = "Bu sözleşme bu arada başka bir kullanıcı tarafından değiştirildi; sayfayı yenileyip yeniden bakın."


from dosya_aktar import Hata


def _temiz(s):
    return vt.denetim_karakterlerini_at(s or "").strip() or None


def veliye_erisim(con, k, veli_id):
    kisit = kv.sube_kisiti(con, k)
    if kisit is None:
        return True
    return not _sube_disinda(kisit, veli_subeleri(con, veli_id).get(int(veli_id), set()))


VELI_BASKA_SUBE = "Bu veli başka bir şubede kayıtlı; bağlamak için yöneticinize başvurun."


def _sube_disinda(kisit, subeler):
    return kisit is not None and bool(subeler) and not (set(subeler) & set(kisit))


def veli_baglama_iste(con, k, veli_id):
    if veli_id is not None and not veliye_erisim(con, k, veli_id):
        raise kv.Yetkisiz(VELI_BASKA_SUBE)


def veli_subeleri(con, veli_id=None):
    ek, d = (" AND x.veli_id = ?", [veli_id]) if veli_id is not None else ("", [])
    sonuc = {}
    for vid, sube in con.execute("SELECT DISTINCT x.veli_id, x.sube_id FROM (SELECT veli_id, sube_id FROM sozlesmeler UNION "
                                 "SELECT o.veli_id, s.sube_id FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id) x "
                                 "WHERE x.veli_id IS NOT NULL" + ek, d):
        sonuc.setdefault(vid, set()).add(sube)
    return sonuc


def _birlestirme_engeli(kisit, yonetici, kalan_subeler, giden_subeler):
    if any(_sube_disinda(kisit, s) for s in (kalan_subeler, giden_subeler)):
        return "Bu veli sizin şubenizin dışında."
    if not yonetici and len(kalan_subeler | giden_subeler) > 1:
        return "Bu velilerin birden çok şubede kaydı var; iki şubede kaydı olan veliyi yalnız Yönetici birleştirir."
    return None


def birlestirme_adaylari(con, k, veli_id):
    kv.izin_iste(k, "onay")
    kisit, yonetici, subeler = kv.sube_kisiti(con, k), k.get("rol") == "yonetici", veli_subeleri(con)
    kalan = subeler.get(int(veli_id), set())
    return [r for r in con.execute("SELECT id, ad, tckn, cep FROM veliler WHERE id <> ? ORDER BY ad", [veli_id]).fetchall()
            if _birlestirme_engeli(kisit, yonetici, kalan, subeler.get(r["id"], set())) is None]


def ogrenci_izni_iste(con, k, ogrenci_id):
    if ogrenci_id is not None and not ogrenciye_erisim(con, k, ogrenci_id):
        raise kv.Yetkisiz("Bu öğrenci sizin şubenizin dışında.")


def _belge_izni_iste(con, k, sozlesme_id, ogrenci_id):
    if sozlesme_id:
        r = con.execute("SELECT sube_id FROM sozlesmeler WHERE id = ?", [sozlesme_id]).fetchone()
        if not r:
            raise Hata("Sözleşme bulunamadı.")
        kv.sube_izni_iste(con, k, r[0])
    else:
        ogrenci_izni_iste(con, k, ogrenci_id)


def sozlesme_belgesi_gorur(con, k, sozlesme_id):
    r = con.execute("SELECT ucretsiz_neden FROM sozlesmeler WHERE id = ?", [sozlesme_id]).fetchone()
    return not (r and r[0]) or ucretsiz_neden_gorur(con, k, sozlesme_id)


BELGE_ACAMAZ = "Bu belgeyi yetkili kullanıcı açabilir."


def neden_yazildi(con, sozlesme_id):
    r = con.execute("SELECT ucretsiz_neden, neden_vardi FROM sozlesmeler WHERE id = ?", [sozlesme_id]).fetchone()
    if r and (r[0] or r[1]):
        return True
    return any(json.loads(m or "{}").get("ucretsiz_neden") for m, in con.execute(
        "SELECT eski FROM sozlesme_degisiklik WHERE sozlesme_id = ? UNION ALL SELECT veri FROM sozlesme_degisiklik WHERE sozlesme_id = ?",
        [sozlesme_id, sozlesme_id]))


def belge_gorur(con, k, belge):
    if k is None:
        return True
    idler = [belge["sozlesme_id"]] if belge["sozlesme_id"] else [r[0] for r in con.execute("SELECT id FROM sozlesmeler WHERE ogrenci_id = ?", [belge["ogrenci_id"]])]
    return all(ucretsiz_neden_gorur(con, k, i) or not neden_yazildi(con, i) for i in idler)


def buyuk(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def arama(s):
    from gruplama import anahtar
    return anahtar(str(s or ""))


def _tckn(no, zorunlu=False, ad="T.C. kimlik no"):
    s = "".join(ch for ch in str(no or "") if ch.isdigit())
    if not s:
        if zorunlu:
            raise Hata(f"{ad} boş olamaz.")
        return None
    if not kv.tckn_gecerli(s):
        raise Hata(f"{ad} geçersiz (11 hane olmalı ve sağlama haneleri tutmalı).")
    return s


def _surum_denetle(con, tablo, kid, surum):
    r = con.execute(f"SELECT surum FROM {tablo} WHERE id = ?", [kid]).fetchone()
    if not r:
        raise Hata("Kayıt bulunamadı.")
    if surum is not None and r[0] != surum:
        raise kv.Catisma("Bu kayıt siz açtıktan sonra değişti; kaydedilmedi. Kaydı yenileyip güncel hâline bakın, değişikliğinizi ondan sonra yapın.")


def _telefon(deger, ad="Cep telefonu", cep=True):
    s = _temiz(deger)
    if not s:
        return None
    if s.startswith("+") and not s.startswith("+90"):
        rakam = re.sub(r"\D", "", s)
        if 8 <= len(rakam) <= 15:
            return "+" + rakam
        raise Hata(f"{ad} okunamadı. Yurt dışı numarayı ülke koduyla yazın (ör. +49 151 2345678).")
    rakam = re.sub(r"\D", "", s)
    if rakam.startswith("90") and len(rakam) == 12:
        rakam = rakam[2:]
    if len(rakam) == 11 and rakam.startswith("0"):
        rakam = rakam[1:]
    if len(rakam) != 10 or (cep and not rakam.startswith("5")) or rakam[0] in "01":
        raise Hata(f"{ad} okunamadı. " + ("Cep telefonunu 05xx xxx xx xx biçiminde yazın." if cep else "Numarayı alan koduyla 0xxx xxx xx xx biçiminde yazın."))
    return f"0{rakam[:3]} {rakam[3:6]} {rakam[6:8]} {rakam[8:]}"


def _eposta(deger):
    s = _temiz(deger)
    if not s:
        return None
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]{2,}", s):
        raise Hata("E-posta adresi geçerli değil (ör. ad.soyad@ornek.example).")
    return s.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


def _kimlik_baskasinda(con, k, tablo, tckn):
    r = con.execute(f"SELECT ad, id FROM {tablo} WHERE tckn = ?", [tckn]).fetchone() if tckn else None
    if r and not (ogrenciye_erisim if tablo == "ogrenciler" else veliye_erisim)(con, k, r[1]):
        raise Hata("Bu kimlik numarası başka bir kayıtta kullanılıyor. Numarayı doğru kutuya yazdığınızı denetleyin; doğruysa yöneticinize başvurun.")
    if r:
        kim = "öğrencinin" if tablo == "ogrenciler" else "velinin"
        raise Hata(f"Bu kimlik numarası {r[0]} adlı {kim} numarası olarak kayıtlı. Öğrencinin ve velinin kimlik numarası aynı olamaz; "
                   "numarayı doğru kutuya yazdığınızı denetleyin.")


VELI_ALANLARI = ["kimlik no", "ad", "meslek", "cep telefonu", "iş telefonu", "e-posta", "ev adresi", "iş adresi"]
OGRENCI_ALANLARI = ["kimlik no", "ad", "adres", "ilk kayıt tarihi", "veli"]


def veli_kaydet(con, k, veri, kid=None, surum=None):
    kv.izin_iste(k, "kayit_yaz")
    ad = _temiz(veri.get("ad"))
    if not ad:
        raise Hata("Velinin adı ve soyadı boş olamaz.")
    d = [_tckn(veri.get("tckn"), ad="Velinin T.C. kimlik numarası"), buyuk(ad) if veri.get("buyuk", True) else ad,
         _temiz(veri.get("meslek")), _telefon(veri.get("cep")), _telefon(veri.get("is_tel"), "İş telefonu", cep=False),
         _eposta(veri.get("eposta")),
         _temiz(veri.get("ev_adres")), _temiz(veri.get("is_adres"))]
    if kid is None and d[0]:
        var = con.execute("SELECT id FROM veliler WHERE tckn = ?", [d[0]]).fetchone()
        if var:
            veli_baglama_iste(con, k, var[0])
            return var[0]
        _kimlik_baskasinda(con, k, "ogrenciler", d[0])
    if kid is None:
        con.execute("INSERT INTO veliler (tckn, ad, meslek, cep, is_tel, eposta, ev_adres, is_adres, zaman) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", d + [kv.simdi()])
        kid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        kv.gunluk(con, k["ad"], "Veli eklendi", f"veli #{kid}")
    else:
        if not veliye_erisim(con, k, kid):
            raise kv.Yetkisiz("Bu veli sizin şubenizin dışında.")
        _surum_denetle(con, "veliler", kid, surum)
        eski = con.execute("SELECT tckn, ad, meslek, cep, is_tel, eposta, ev_adres, is_adres FROM veliler WHERE id = ?", [kid]).fetchone()
        degisen = [VELI_ALANLARI[i] for i, (a, b) in enumerate(zip(eski, d)) if (a or None) != (b or None)]
        if not degisen:
            return kid
        if (eski["tckn"] or None) != d[0] or eski["ad"] != d[1]:
            if not kv.izin(k, "onay"):
                raise kv.Yetkisiz("Velinin adını ve kimlik numarasını Muhasebe ya da Yönetici değiştirir.")
            ayni = con.execute("SELECT id FROM veliler WHERE tckn = ? AND id <> ?", [d[0], kid]).fetchone() if d[0] else None
            if ayni:
                veli_baglama_iste(con, k, ayni[0])
                raise Hata("Bu kimlik numarasıyla başka bir veli kayıtlı. İki kayıt aynı kişiyse “velileri birleştir”i kullanın.")
            if (eski["tckn"] or None) != d[0]:
                _kimlik_baskasinda(con, k, "ogrenciler", d[0])
        con.execute("UPDATE veliler SET tckn = ?, ad = ?, meslek = ?, cep = ?, is_tel = ?, eposta = ?, ev_adres = ?, "
                    "is_adres = ?, surum = surum + 1, zaman = ? WHERE id = ?", d + [kv.simdi(), kid])
        con.execute("UPDATE cariler SET ad = ? WHERE veli_id = ?", [d[1], kid])
        kv.gunluk(con, k["ad"], "Veli bilgisi değişti", f"veli #{kid}", None, "değişen: " + ", ".join(degisen))
    con.commit()
    return kid


def veli_fatura_bilgisi(con, k, veli_id, unvan=None, vkn=None, vergi_dairesi=None, adres=None, surum=None):
    kv.izin_iste(k, "onay")
    import belge_okuma as bo
    unvan, vkn, vd, adres = _temiz(unvan), (_temiz(vkn) or "").replace(" ", ""), _temiz(vergi_dairesi), _temiz(adres)
    if not con.execute("SELECT 1 FROM veliler WHERE id = ?", [veli_id]).fetchone():
        raise Hata("Veli bulunamadı.")
    if not veliye_erisim(con, k, veli_id):
        raise kv.Yetkisiz("Bu veli sizin şubenizin dışında.")
    _surum_denetle(con, "veliler", veli_id, surum)
    if bool(unvan) != bool(vkn):
        raise Hata("Şirket adına fatura için unvan ve vergi kimlik numarası birlikte girilir (ikisini de boş bırakınca veli adına kesilir).")
    if vkn and not bo.vkn_gecerli(vkn):
        raise Hata("Vergi kimlik numarası geçersiz (10 hane; son hane sağlama hanesidir).")
    if vkn and not vd:
        raise Hata("Vergi dairesini yazın.")
    con.execute("UPDATE veliler SET fatura_unvan = ?, fatura_vkn = ?, fatura_vd = ?, fatura_adres = ?, surum = surum + 1 WHERE id = ?",
                [unvan or None, vkn or None, (vd or None) if vkn else None, (adres or None) if vkn else None, veli_id])
    kv.gunluk(con, k["ad"], "Veli fatura bilgisi " + ("girildi" if vkn else "kaldırıldı"), f"veli #{veli_id}")
    con.commit()


def fatura_alicisi(v):
    if v is None:
        return "11111111111", "Nihai tüketici", "", ""
    g = lambda a: (v[a] if a in v.keys() else None) or ""
    if g("fatura_vkn"):
        return g("fatura_vkn"), g("fatura_unvan"), g("fatura_adres") or g("ev_adres"), g("fatura_vd")
    return g("tckn") or "11111111111", g("ad") or g("veli"), g("ev_adres"), ""


def ogrenci_kaydet(con, k, veri, kid=None, surum=None):
    kv.izin_iste(k, "kayit_yaz")
    ad = _temiz(veri.get("ad"))
    if not ad:
        raise Hata("Öğrencinin adı ve soyadı boş olamaz.")
    if kid is None or veri.get("veli_id") != (con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [kid]).fetchone() or [None])[0]:
        veli_baglama_iste(con, k, veri.get("veli_id"))
    tckn = _tckn(veri.get("tckn"), ad="Öğrencinin T.C. kimlik numarası")
    if tckn:
        ayni = con.execute("SELECT id, ad FROM ogrenciler WHERE tckn = ? AND id <> ?", [tckn, kid or 0]).fetchone()
        if ayni:
            if not ogrenciye_erisim(con, k, ayni[0]):
                raise Hata("Bu kimlik numarasıyla başka bir şubede kayıtlı bir öğrenci var. Kayıt için yöneticinize başvurun.")
            raise Hata(f"Bu kimlik numarasıyla {ayni[1]} kayıtlı. Aynı öğrenciyse “Öğrenci” kutusunda adını arayıp seçin.")
        if kid is None or (con.execute("SELECT tckn FROM ogrenciler WHERE id = ?", [kid]).fetchone() or [None])[0] != tckn:
            _kimlik_baskasinda(con, k, "veliler", tckn)
    elif kid is None and veri.get("veli_id") and not veri.get("ayni_ad_onay"):
        aranan = buyuk(ad)
        if any(buyuk(r[0]) == aranan for r in con.execute("SELECT ad FROM ogrenciler WHERE veli_id = ?", [veri["veli_id"]])):
            raise Hata(f"Bu veliye bağlı {aranan} adlı bir öğrenci zaten kayıtlı. Aynı öğrenciyse “Öğrenci” kutusunda adını arayıp seçin; "
                       "gerçekten ayrı bir öğrenciyse kimlik numarasını yazın ya da “aynı adlı ayrı bir öğrenci” kutusunu işaretleyin.")
    d = [tckn, buyuk(ad) if veri.get("buyuk", True) else ad, _temiz(veri.get("adres")), _temiz(veri.get("ilk_kayit")),
         veri.get("veli_id")]
    if kid is None:
        con.execute("INSERT INTO ogrenciler (tckn, ad, adres, ilk_kayit, veli_id, zaman) VALUES (?, ?, ?, ?, ?, ?)", d + [kv.simdi()])
        kid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        kv.gunluk(con, k["ad"], "Öğrenci eklendi", f"öğrenci #{kid}")
    else:
        ogrenci_izni_iste(con, k, kid)
        _surum_denetle(con, "ogrenciler", kid, surum)
        eski = con.execute("SELECT tckn, ad, adres, ilk_kayit, veli_id FROM ogrenciler WHERE id = ?", [kid]).fetchone()
        degisen = [OGRENCI_ALANLARI[i] for i, (a, b) in enumerate(zip(eski, d)) if (a or None) != (b or None)]
        if not degisen:
            return kid
        if ((eski["tckn"] or None) != d[0] or eski["ad"] != d[1]) and not kv.izin(k, "onay"):
            raise kv.Yetkisiz("Öğrencinin adını ve kimlik numarasını Muhasebe ya da Yönetici değiştirir.")
        import kayit_kvkk
        riza_once = kayit_kvkk.riza_velisi(con, kid)
        con.execute("UPDATE ogrenciler SET tckn = ?, ad = ?, adres = ?, ilk_kayit = ?, veli_id = ?, surum = surum + 1, "
                    "zaman = ? WHERE id = ?", d + [kv.simdi(), kid])
        kv.gunluk(con, k["ad"], "Öğrenci bilgisi değişti", f"öğrenci #{kid}", None, "değişen: " + ", ".join(degisen))
        kayit_kvkk.riza_veli_degisti(con, k["ad"], kid, riza_once)
    con.commit()
    return kid


def kardesler(con, ogrenci_id, k=None):
    satirlar = con.execute("SELECT o.id, o.ad FROM ogrenciler o WHERE o.veli_id = (SELECT veli_id FROM ogrenciler WHERE id = ?) "
                           "AND o.id <> ? AND o.veli_id IS NOT NULL", [ogrenci_id, ogrenci_id]).fetchall()
    return [r for r in satirlar if k is None or ogrenciye_erisim(con, k, r["id"])]


def veli_birlestir(con, k, kalan_id, giden_id):
    kv.izin_iste(k, "onay")
    if int(kalan_id) == int(giden_id):
        raise Hata("Aynı veli kendisiyle birleştirilemez.")
    engel = _birlestirme_engeli(kv.sube_kisiti(con, k), k.get("rol") == "yonetici", *(veli_subeleri(con, i).get(int(i), set())
                                                                                      for i in (kalan_id, giden_id)))
    if engel:
        raise kv.Yetkisiz(engel)
    kalan = con.execute("SELECT * FROM veliler WHERE id = ?", [kalan_id]).fetchone()
    giden = con.execute("SELECT * FROM veliler WHERE id = ?", [giden_id]).fetchone()
    if not kalan or not giden:
        raise Hata("Veli bulunamadı.")
    if kalan["tckn"] and giden["tckn"] and kalan["tckn"] != giden["tckn"]:
        raise Hata("İki velinin kimlik numaraları farklı; bunlar aynı kişi değil.")
    con.execute("SAVEPOINT veli_birlestir")
    try:
        for r in con.execute("SELECT id FROM sozlesmeler WHERE veli_id = ?", [giden_id]).fetchall():
            _senet_dondur(con, r[0])
        for c in con.execute("SELECT id, sirket_id FROM cariler WHERE veli_id = ?", [giden_id]).fetchall():
            hedef = con.execute("SELECT id FROM cariler WHERE veli_id = ? AND sirket_id = ?", [kalan_id, c["sirket_id"]]).fetchone()
            if hedef:
                con.execute("UPDATE hareketler SET cari_id = ? WHERE cari_id = ?", [hedef[0], c["id"]])
                con.execute("UPDATE evraklar SET cari_id = ? WHERE cari_id = ?", [hedef[0], c["id"]])
                con.execute("UPDATE st_satislar SET cari_id = ? WHERE cari_id = ?", [hedef[0], c["id"]])
                con.execute("UPDATE gider_belgeleri SET cari_id = ? WHERE cari_id = ?", [hedef[0], c["id"]])
                for d in con.execute("SELECT donem, luca_kod FROM cari_donem_kodlari WHERE cari_id = ?", [c["id"]]).fetchall():
                    var = con.execute("SELECT luca_kod FROM cari_donem_kodlari WHERE cari_id = ? AND donem = ?", [hedef[0], d["donem"]]).fetchone()
                    if var:
                        con.execute("DELETE FROM cari_donem_kodlari WHERE cari_id = ? AND donem = ?", [c["id"], d["donem"]])
                        kv.cari_kod_esleme_yaz(con, c["sirket_id"], hedef[0], d["donem"], d["luca_kod"], var[0], "Veli birleştirme", k["ad"])
                    else:
                        con.execute("UPDATE cari_donem_kodlari SET cari_id = ? WHERE cari_id = ? AND donem = ?", [hedef[0], c["id"], d["donem"]])
                con.execute("UPDATE cari_kod_eslemeleri SET cari_id = ? WHERE cari_id = ?", [hedef[0], c["id"]])
                con.execute("DELETE FROM cariler WHERE id = ?", [c["id"]])
                kv._gorunen_kodu_yaz(con, hedef[0])
            else:
                con.execute("UPDATE cariler SET veli_id = ?, ad = ? WHERE id = ?", [kalan_id, kalan["ad"], c["id"]])
        con.execute("UPDATE ogrenciler SET veli_id = ? WHERE veli_id = ?", [kalan_id, giden_id])
        con.execute("UPDATE sozlesmeler SET veli_id = ? WHERE veli_id = ?", [kalan_id, giden_id])
        con.execute("UPDATE rizalar SET veli_id = ? WHERE veli_id = ?", [kalan_id, giden_id])
        con.execute("UPDATE sozlesme_degisiklik SET eski = json_set(eski, '$.riza_veli_id', ?) WHERE durum = 'onaylandi' AND CASE WHEN json_valid(eski) "
                    "THEN COALESCE(json_extract(eski, '$.riza_veli_id'), json_extract(eski, '$.veli_id')) END = ?", [kalan_id, giden_id])
        for tablo in ("st_satislar", "st_kitap_onay", "kvkk_basvurular", "at_gorusmeler"):
            con.execute(f"UPDATE {tablo} SET veli_id = ? WHERE veli_id = ?", [kalan_id, giden_id])
        for alan in ("tckn", "meslek", "cep", "is_tel", "eposta", "ev_adres", "is_adres"):
            if not kalan[alan] and giden[alan]:
                con.execute(f"UPDATE veliler SET {alan} = ? WHERE id = ?", [giden[alan], kalan_id])
        con.execute("UPDATE veliler SET surum = surum + 1, zaman = ? WHERE id = ?", [kv.simdi(), kalan_id])
        con.execute("DELETE FROM veliler WHERE id = ?", [giden_id])
        kv.gunluk(con, k["ad"], "Veliler birleştirildi", f"veli #{kalan_id}", f"veli #{giden_id}", f"veli #{kalan_id}")
    except BaseException:
        con.execute("ROLLBACK TO veli_birlestir"); con.execute("RELEASE veli_birlestir")
        raise
    con.execute("RELEASE veli_birlestir")
    con.commit()


def ara(con, q, sube_idler=None, limit=50):
    q = (q or "").strip()
    if len(q) < 2:
        return []
    Q = arama(q)
    rakam = "".join(ch for ch in q if ch.isdigit())
    satirlar = con.execute(
        "SELECT o.id, o.ad, o.tckn, v.ad AS veli, v.tckn AS vtckn, v.cep, "
        "(SELECT s.sinif FROM sozlesmeler s WHERE s.ogrenci_id = o.id AND s.durum <> 'iptal' ORDER BY s.donem DESC LIMIT 1) AS sinif, "
        "(SELECT s.donem FROM sozlesmeler s WHERE s.ogrenci_id = o.id AND s.durum <> 'iptal' ORDER BY s.donem DESC LIMIT 1) AS donem, "
        "(SELECT group_concat(s.no, ' ') FROM sozlesmeler s WHERE s.ogrenci_id = o.id AND s.no IS NOT NULL) AS nolar, "
        "(SELECT group_concat(DISTINCT s.sube_id) FROM sozlesmeler s WHERE s.ogrenci_id = o.id) AS subeler "
        "FROM ogrenciler o LEFT JOIN veliler v ON v.id = o.veli_id").fetchall()
    makbuz = {}
    if any(ch.isalpha() for ch in q) and any(ch.isdigit() for ch in q):
        for r in con.execute("SELECT s.ogrenci_id, h.belge_no FROM hareketler h JOIN sozlesmeler s ON s.id = h.sozlesme_id "
                             "WHERE h.tur = 'tahsilat' AND upper(h.belge_no) LIKE ?", [f"%{q.upper()}%"]):
            makbuz.setdefault(r[0], r[1])
    sonuc = []
    for r in satirlar:
        if sube_idler is not None and not ({int(x) for x in (r["subeler"] or "").split(",") if x} & set(sube_idler)):
            continue
        eslesen = None
        if Q in arama(r["ad"]):
            eslesen = "öğrenci adı"
        elif r["veli"] and Q in arama(r["veli"]):
            eslesen = "veli adı"
        elif len(rakam) >= 4 and (rakam in (r["tckn"] or "") or rakam in (r["vtckn"] or "")):
            eslesen = "kimlik no"
        elif len(rakam) >= 4 and rakam in "".join(ch for ch in (r["cep"] or "") if ch.isdigit()):
            eslesen = "telefon"
        elif r["nolar"] and q.upper() in r["nolar"].upper():
            eslesen = "sözleşme no"
        elif r["id"] in makbuz:
            eslesen = f"makbuz {makbuz[r['id']]}"
        if eslesen:
            sonuc.append({"ogrenci_id": r["id"], "ogrenci": r["ad"], "veli": r["veli"], "sinif": r["sinif"], "donem": r["donem"],
                          "no": (r["nolar"] or "").split(" ")[-1] if r["nolar"] else None, "eslesen": eslesen})
            if len(sonuc) >= limit:
                break
    return sonuc


def ogrenci_karti(con, ogrenci_id, sube_idler=None, k=None):
    if sube_idler is None and k is not None:
        sube_idler = kv.sube_kisiti(con, k)
    o = con.execute("SELECT * FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone()
    if not o:
        raise Hata("Öğrenci bulunamadı.")
    v = con.execute("SELECT * FROM veliler WHERE id = ?", [o["veli_id"]]).fetchone() if o["veli_id"] else None
    if v and _sube_disinda(sube_idler, veli_subeleri(con, v["id"]).get(v["id"], set())):
        v = None
    sozlesmeler = [dict(r) for r in con.execute(
        "SELECT s.id, s.no, s.donem, s.sinif, s.durum, s.tarih, s.indirimler, s.burs_oran, su.ad AS sube, su.sirket_id, s.sube_id, "
        "(SELECT COALESCE(SUM(net), 0) FROM sozlesme_kalem WHERE sozlesme_id = s.id) AS tutar, "
        "(SELECT COALESCE(SUM(e.tutar), 0) FROM esleme e JOIN taksitler t ON t.id = e.taksit_id JOIN hareketler h ON h.id = e.hareket_id "
        " WHERE t.sozlesme_id = s.id AND h.iptal = 0) AS odenen "
        "FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.ogrenci_id = ? ORDER BY s.donem DESC, s.id DESC", [ogrenci_id])]
    if sube_idler is not None:
        sozlesmeler = [s for s in sozlesmeler if s["sube_id"] in sube_idler]
    for s in sozlesmeler:
        s["indirimler"] = [i.get("ad") or INDIRIM_TURLERI.get(i.get("tur"), "") for i in json.loads(s["indirimler"] or "[]")]
        s["kalan"] = s["tutar"] - s["odenen"] if s["durum"] == "onayli" else 0
    sids = [s["id"] for s in sozlesmeler] or [0]
    tahsilatlar = [dict(r) for r in con.execute(
        f"SELECT h.id, h.tarih, h.belge_no, h.tutar, h.arac, h.iptal, h.zaman, s.no, h.sozlesme_id, s.sube_id FROM hareketler h JOIN sozlesmeler s ON s.id = h.sozlesme_id "
        f"WHERE h.tur = 'tahsilat' AND h.sozlesme_id IN ({','.join('?' * len(sids))}) ORDER BY h.tarih DESC, h.id DESC", sids)]
    onceki = (0, 0)
    if sube_idler is not None:
        gecmis = sube_gecmisleri(con)
        disi = [h for h in tahsilatlar if tahsilat_subesi(con, gecmis, h["sozlesme_id"], h["sube_id"], h["tarih"], h["zaman"]) not in sube_idler]
        tahsilatlar = [h for h in tahsilatlar if h not in disi]
        onceki = (sum(1 for h in disi if not h["iptal"]), sum(h["tutar"] for h in disi if not h["iptal"]))
    belgeler = belge_listesi(con, ogrenci_id=ogrenci_id)
    if sube_idler is not None:
        belgeler = [b for b in belgeler if not b["sozlesme_id"] or b["sozlesme_id"] in sids]
    return {"ogrenci": dict(o), "veli": dict(v) if v else None, "kardesler": [dict(r) for r in kardesler(con, ogrenci_id, k)],
            "sozlesmeler": sozlesmeler, "tahsilatlar": tahsilatlar, "onceki_sube_tahsilat": onceki, "belgeler": belgeler}


BELGE_TURLERI = {"imzali_sozlesme": "İmzalı sözleşme", "imzali_senet": "İmzalı senet", "riza_beyani": "İmzalı açık rıza beyanı",
                 "kimlik": "Kimlik / nüfus belgesi", "okul_kayit": "Resmî okul kayıt belgesi (tam iade)", "diger": "Diğer belge"}
BELGE_EN_BUYUK = 10 * 1024 * 1024
_IMZALAR = {b"%PDF": ".pdf", b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png"}


def _belge_klasoru():
    return vt.VERI_KLASORU / "belgeler"


def belge_yukle(con, k, veri, ad, tur="imzali_sozlesme", sozlesme_id=None, ogrenci_id=None):
    import hashlib
    kv.izin_iste(k, "kayit_yaz")
    if tur not in BELGE_TURLERI:
        raise Hata("Belge türü geçersiz.")
    if not veri or len(veri) > BELGE_EN_BUYUK:
        raise Hata("Dosya boş ya da 10 MB'tan büyük.")
    uzanti = next((u for imza, u in _IMZALAR.items() if veri.startswith(imza)), None)
    if not uzanti:
        raise Hata("Yalnız PDF, JPG ya da PNG yüklenebilir (dosyanın içeriği bu türlerden biri değil).")
    if sozlesme_id and not ogrenci_id:
        ogrenci_id = con.execute("SELECT ogrenci_id FROM sozlesmeler WHERE id = ?", [sozlesme_id]).fetchone()[0]
    if not ogrenci_id:
        raise Hata("Belgenin ait olduğu öğrenci seçilmedi.")
    _belge_izni_iste(con, k, sozlesme_id, ogrenci_id)
    ozet = hashlib.sha256(veri).hexdigest()
    con.execute("INSERT INTO belgeler (sozlesme_id, ogrenci_id, tur, ad, dosya, boyut, ozet, yukleyen, zaman) VALUES (?, ?, ?, ?, '', ?, ?, ?, ?)",
                [sozlesme_id, ogrenci_id, tur, (_temiz(ad) or BELGE_TURLERI[tur])[:120], len(veri), ozet, k["ad"], kv.simdi()])
    bid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    goreli = f"{int(ogrenci_id)}/{bid}{uzanti}"
    hedef = _belge_klasoru() / goreli
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(veri)
    con.execute("UPDATE belgeler SET dosya = ? WHERE id = ?", [goreli, bid])
    kv.gunluk(con, k["ad"], "Belge yüklendi", f"belge #{bid}", None, BELGE_TURLERI[tur] + (f" · sözleşme #{sozlesme_id}" if sozlesme_id else ""))
    con.commit()
    return bid


def belge_listesi(con, sozlesme_id=None, ogrenci_id=None, iptaller=False):
    k, d = [], []
    if sozlesme_id:
        k.append("sozlesme_id = ?"); d.append(sozlesme_id)
    if ogrenci_id:
        k.append("ogrenci_id = ?"); d.append(ogrenci_id)
    if not iptaller:
        k.append("iptal = 0")
    return [dict(r) for r in con.execute(f"SELECT * FROM belgeler WHERE {' AND '.join(k) or '1 = 1'} ORDER BY id DESC", d)]


def belge_oku(con, k, belge_id):
    import hashlib
    r = con.execute("SELECT * FROM belgeler WHERE id = ?", [belge_id]).fetchone()
    if not r:
        raise Hata("Belge bulunamadı.")
    _belge_izni_iste(con, k, r["sozlesme_id"], r["ogrenci_id"])
    if not belge_gorur(con, k, r):
        raise kv.Yetkisiz(BELGE_ACAMAZ)
    yol = _belge_klasoru() / r["dosya"]
    if not yol.exists():
        raise Hata("Belgenin dosyası bulunamadı (silinmiş ya da taşınmış). Yedekten geri alınabilir.")
    veri = yol.read_bytes()
    if hashlib.sha256(veri).hexdigest() != r["ozet"]:
        raise Hata("Belgenin dosyası yüklendiği günden sonra değiştirilmiş (özeti tutmuyor).")
    return veri, r["ad"], Path(r["dosya"]).suffix


def belge_kaldir(con, k, belge_id, neden, yanlis_kisi=False):
    kv.izin_iste(k, "onay")
    if not _temiz(neden):
        raise Hata("Kaldırma nedenini yazın.")
    r = con.execute("SELECT dosya, sozlesme_id, ogrenci_id FROM belgeler WHERE id = ?", [belge_id]).fetchone()
    if not r:
        raise Hata("Belge bulunamadı.")
    _belge_izni_iste(con, k, r["sozlesme_id"], r["ogrenci_id"])
    con.execute("UPDATE belgeler SET iptal = 1, iptal_eden = ?, iptal_neden = ? WHERE id = ?",
                [k["ad"], _temiz(neden) + (" [dosya silindi: yanlış kişi / hatalı yükleme]" if yanlis_kisi else ""), belge_id])
    if yanlis_kisi and r["dosya"]:
        yollar = [_belge_klasoru() / r["dosya"]]
        try:
            import kayit_yedek
            yollar.append(kayit_yedek.klasor(con) / "belgeler" / r["dosya"])
        except Exception:
            pass
        for y in yollar:
            try:
                y.unlink(missing_ok=True)
            except OSError:
                pass
        con.execute("UPDATE belgeler SET dosya = '' WHERE id = ?", [belge_id])
    kv.gunluk(con, k["ad"], "Belge kaldırıldı" + (" ve dosyası silindi" if yanlis_kisi else ""), f"belge #{belge_id}", None, kv.NEDEN_KAYITTA)
    con.commit()


def imzali_nusha_var(con):
    return {r[0] for r in con.execute("SELECT DISTINCT sozlesme_id FROM belgeler WHERE tur = 'imzali_sozlesme' AND iptal = 0 AND sozlesme_id IS NOT NULL")}


def veli_carisi(con, sirket_id, veli_id, donem=None):
    r = con.execute("SELECT id FROM cariler WHERE sirket_id = ? AND veli_id = ?", [sirket_id, veli_id]).fetchone()
    if r:
        cid = r[0]
    else:
        ad = con.execute("SELECT ad FROM veliler WHERE id = ?", [veli_id]).fetchone()[0]
        kod = (kv.yeni_cari_donem_kodu(con, sirket_id, donem) if donem is not None
               else kv.cari_kodu(con, sirket_id, kv.veli_kebiri(con)))
        con.execute("INSERT INTO cariler (sirket_id, tur, ad, veli_id, luca_kod) VALUES (?, 'veli', ?, ?, ?)", [sirket_id, ad, veli_id, kod])
        cid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    if donem is not None:
        kv.cari_donem_ac(con, cid, donem)
    return cid


def ilan_sutunlari(con):
    kalemler = con.execute("SELECT id, kod, ad FROM kalemler WHERE aktif = 1 ORDER BY sira").fetchall()
    return ["Sınıf"] + [k_["ad"].split(" Ücreti")[0] for k_ in kalemler], kalemler


def ilan_ice_aktar(con, k, sube_id, donem, df):
    import dosya_aktar as da
    kv.izin_iste(k, "yonetim_yaz")
    sutunlar, kalemler = ilan_sutunlari(con)
    siniflar = {da.anahtar(s_): s_ for s_ in SINIFLAR}
    mevcut = {(r[0], r[1]): r[2] for r in con.execute("SELECT sinif, kalem_id, tutar FROM ilan_ucretleri WHERE sube_id = ? AND donem = ?", [sube_id, int(donem)])}
    hazir, gorulen = [], set()
    for n, r in enumerate(df.to_dict("records"), 2):
        sinif = siniflar.get(da.anahtar(da.metin(r.get("Sınıf"))))
        if not sinif:
            raise Hata(f"{n}. satır: “{da.metin(r.get('Sınıf'))}” tanımlı bir sınıf değil. Geçerli sınıflar: " + ", ".join(SINIFLAR) + ".")
        if sinif in gorulen:
            raise Hata(f"“{sinif}” dosyada iki kez yazılmış.")
        gorulen.add(sinif)
        tutarlar = {}
        for kalem, sutun in zip(kalemler, sutunlar[1:]):
            v = r.get(sutun)
            if da.bos(v):
                tutarlar[kalem["id"]] = mevcut.get((sinif, kalem["id"]), 0)
                continue
            try:
                t = kv.kurus(v)
            except ValueError:
                raise Hata(f"{n}. satırda “{sutun}” tutarı okunamadı: {v}")
            if t < 0:
                raise Hata(f"{n}. satırda “{sutun}” eksi olamaz.")
            tutarlar[kalem["id"]] = t
        hazir.append((sinif, tutarlar))
    for sinif, tutarlar in hazir:
        ilan_yaz(con, k, sube_id, int(donem), sinif, tutarlar)
    return f"İçe aktarıldı: {len(hazir)} sınıfın ilan edilen ücretleri yazıldı."


def ilan_yaz(con, k, sube_id, donem, sinif, tutarlar):
    kv.izin_iste(k, "yonetim_yaz")
    onceki = ilan_oku(con, sube_id, donem, sinif)
    if {i: int(t) for i, t in tutarlar.items() if t} == {i: t for i, t in onceki.items() if i in tutarlar}:
        return
    for kalem_id, tutar in tutarlar.items():
        if tutar:
            con.execute("INSERT INTO ilan_ucretleri (sube_id, donem, sinif, kalem_id, tutar) VALUES (?, ?, ?, ?, ?) "
                        "ON CONFLICT(sube_id, donem, sinif, kalem_id) DO UPDATE SET tutar = excluded.tutar",
                        [sube_id, donem, sinif, kalem_id, int(tutar)])
        else:
            con.execute("DELETE FROM ilan_ucretleri WHERE sube_id = ? AND donem = ? AND sinif = ? AND kalem_id = ?",
                        [sube_id, donem, sinif, kalem_id])
    kv.gunluk(con, k["ad"], "İlan ücreti değişti", f"şube #{sube_id} {kv.donem_etiketi(donem)} {sinif}",
              kv.tl(sum(onceki.get(i, 0) for i in tutarlar)), kv.tl(sum(int(t or 0) for t in tutarlar.values())))
    con.commit()


def ilan_oku(con, sube_id, donem, sinif):
    return {r[0]: r[1] for r in con.execute("SELECT kalem_id, tutar FROM ilan_ucretleri WHERE sube_id = ? AND donem = ? "
                                            "AND sinif = ?", [sube_id, donem, sinif])}


def ilan_dokumu(con, sube_id, donem, sinif):
    return {r[0]: r[1] for r in con.execute("SELECT k.kod, i.tutar FROM ilan_ucretleri i JOIN kalemler k ON k.id = i.kalem_id "
                                            "WHERE i.sube_id = ? AND i.donem = ? AND i.sinif = ? AND i.tutar > 0", [sube_id, donem, sinif])}


IMZA_AYARLARI = ("mahkeme", "kvkk_eposta", "kvkk_adres", "saklama_yil", "kamera_gun")
IMZA_VELI, IMZA_OGRENCI = ("ad", "meslek", "cep", "is_tel", "eposta", "ev_adres", "is_adres"), ("ad", "adres")


def _imza_kisi(satir, alanlar):
    return {a: satir[a] for a in alanlar}


def _imza_sube(sube):
    return {a: sube[a] for a in ("id", "ad", "okul_adi", "sirket")}


def imza_dokumu(con, s, gecmis=False):
    import kayit_kvkk
    return json.dumps({"zaman": kv.simdi(), "ayar": {a: (kv.ayar(con, a) or "").strip() for a in IMZA_AYARLARI},
                       "riza": [[a["kod"], a["ad"]] for a in kayit_kvkk.riza_amaclari(con, yalniz_aktif=True)
                                if not (gecmis and a["kod"] in kayit_kvkk.SONRADAN_EKLENEN_AMACLAR)],
                       "veli": _imza_kisi(s["veli"], IMZA_VELI), "ogrenci": _imza_kisi(s["ogrenci"], IMZA_OGRENCI), "sube": _imza_sube(s["sube"]),
                       "kalemler": [[r["id"], r["kod"], r["ad"], r["kdv_oran"], r["istege_bagli"]] for r in con.execute(
                           "SELECT id, kod, ad, kdv_oran, istege_bagli FROM kalemler WHERE aktif = 1 ORDER BY sira")]}, ensure_ascii=False)


def _imza_plani_yaz(con, sid):
    plan = [dict(r) for r in con.execute("SELECT sira, vade, tutar, arac, senet_no FROM taksitler WHERE sozlesme_id = ? AND iptal = 0 ORDER BY sira, vade", [sid])]
    con.execute("UPDATE sozlesmeler SET imza_dokum = json_set(imza_dokum, '$.plan', json(?)) WHERE id = ? AND imza_dokum IS NOT NULL", [json.dumps(plan, ensure_ascii=False), sid])


def _imza_dokumu_degisiklik(con, sid, onceki, veli_id, sube_id):
    ham = con.execute("SELECT imza_dokum FROM sozlesmeler WHERE id = ?", [sid]).fetchone()[0]
    if not ham or (veli_id == onceki["veli_id"] and sube_id == onceki["sube_id"]):
        return
    d, s = json.loads(ham), sozlesme_ozeti(con, sid)
    if veli_id != onceki["veli_id"]:
        d["veli"] = _imza_kisi(s["veli"], IMZA_VELI)
    if sube_id != onceki["sube_id"]:
        d["sube"] = _imza_sube(s["sube"])
    con.execute("UPDATE sozlesmeler SET imza_dokum = ? WHERE id = ?", [json.dumps(d, ensure_ascii=False), sid])


def ilan_artis_asimlari(con, sube_id, donem):
    donem = int(donem)
    kalemler = {r["id"]: r for r in con.execute("SELECT id, kod, ad FROM kalemler")}
    oran = lambda a: (lambda v: float(str(v).replace(",", ".")) if v not in (None, "") else None)(kv.artis_orani(con, a, donem))
    o_ara, o_kademe, o_diger = oran("tavan_orani"), oran("kademe_tavan_orani"), oran("diger_tavan_orani")
    eski = {(r[0], r[1]): r[2] for r in con.execute("SELECT sinif, kalem_id, tutar FROM ilan_ucretleri WHERE sube_id = ? AND donem = ?",
                                                     [sube_id, donem - 1])}
    sonuc = []
    for sinif, kalem_id, tutar in con.execute("SELECT sinif, kalem_id, tutar FROM ilan_ucretleri WHERE sube_id = ? AND donem = ? "
                                              "ORDER BY sinif, kalem_id", [sube_id, donem]).fetchall():
        k, gecen = kalemler.get(kalem_id), eski.get((sinif, kalem_id))
        if not k or not gecen:
            continue
        if k["kod"] == "egitim":
            o = o_kademe if kademe_basi_mi(con, sinif) else o_ara
        else:
            o = None if k["kod"] in SINIRSIZ_KALEMLER else o_diger
        if o is None:
            continue
        sinir = int(round(gecen * (1 + o / 100)))
        if tutar > sinir:
            sonuc.append(f"{sinif} – {k['ad']}: {kv.tl(tutar)} TL, geçen yıl {kv.tl(gecen)} TL; %{o:g} sınırla en çok {kv.tl(sinir)} TL"
                         .replace(f"%{o:g}", f"%{o:g}".replace(".", ",")))
    return sonuc


def _indirim_adi_var(con, ad, haric=0):
    aranan = buyuk(_temiz(ad) or "")
    return any(buyuk(r["ad"]) == aranan for r in con.execute("SELECT id, ad FROM indirim_kalemleri WHERE id <> ?", [haric]))


def _indirim_denetle(ad, tur, oran):
    ad = _temiz(ad)
    if not ad:
        raise Hata("İndirimin adını yazın.")
    if tur not in INDIRIM_TUR_ADLARI:
        raise Hata("İndirimin türünü seçin.")
    try:
        oran = float(oran)
    except (TypeError, ValueError):
        raise Hata("İndirim oranı sayı olmalı.")
    if not 0 < oran <= 100:
        raise Hata("İndirim oranı 0'dan büyük ve en çok 100 olmalı.")
    return ad, tur, oran


def _burstan_dusenler(con):
    sonuc = {}
    for sid, d in con.execute("SELECT id, burs_dusen FROM sozlesmeler WHERE burs_dusen IS NOT NULL").fetchall():
        for i in json.loads(d or "[]"):
            sonuc.setdefault(i.get("kalem_id"), set()).add(sid)
    return sonuc


def indirim_kullanimi(con, kalem_id):
    return len({r[0] for r in con.execute("SELECT DISTINCT sozlesme_id FROM sozlesme_indirim WHERE kalem_id = ?", [kalem_id])}
               | _burstan_dusenler(con).get(kalem_id, set()))


def _cesit_denetle(cesit):
    if cesit and cesit not in INDIRIM_CESITLERI:
        raise Hata(f"“{CESIT_ADI}” sorusunun yanıtını listeden seçin.")
    return cesit or None


def indirim_ekle(con, k, ad, tur, oran, kural=None, cesit=None):
    kv.izin_iste(k, "yonetim_yaz")
    ad, tur, oran = _indirim_denetle(ad, tur, oran)
    cesit = _cesit_denetle(cesit)
    if _indirim_adi_var(con, ad):
        raise Hata("Bu adla bir indirim kalemi zaten var. Farklı oran için ada oranı ya da kademeyi ekleyin (ör. “Başarı %50”).")
    con.execute("INSERT INTO indirim_kalemleri (ad, tur, oran, kural, ekleyen, zaman, cesit) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [ad, tur, oran, _temiz(kural), k["ad"], kv.simdi(), cesit])
    yeni = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    kv.gunluk(con, k["ad"], "İndirim kalemi eklendi", ad, None, f"%{oran:g}")
    if cesit:
        kv.gunluk(con, k["ad"], CESIT_ADI, ad, None, INDIRIM_CESITLERI[cesit])
    con.commit()
    return yeni


def indirim_guncelle(con, k, kalem_id, ad=None, tur=None, oran=None, kural=None, aktif=None, cesit=None):
    kv.izin_iste(k, "yonetim_yaz")
    r = con.execute("SELECT * FROM indirim_kalemleri WHERE id = ?", [kalem_id]).fetchone()
    if not r:
        raise Hata("İndirim kalemi bulunamadı.")
    y_ad, y_tur, y_oran = _indirim_denetle(r["ad"] if ad is None else ad, r["tur"] if tur is None else tur, r["oran"] if oran is None else oran)
    degisti = (y_ad, y_tur) != (r["ad"], r["tur"]) or abs(y_oran - r["oran"]) > 1e-9
    if degisti and indirim_kullanimi(con, kalem_id):
        raise Hata("Bu indirim sözleşmelerde kullanıldı; adı, türü ve oranı değiştirilemez (raporlar bozulur). Farklı bir oran için "
                   "yeni kalem ekleyin; bu kalemi kapatabilirsiniz.")
    y_cesit = _cesit_denetle(cesit) or r["cesit"]
    if degisti and _indirim_adi_var(con, y_ad, kalem_id):
        raise Hata("Bu adla başka bir indirim kalemi var.")
    y_aktif = r["aktif"] if aktif is None else int(bool(aktif))
    con.execute("UPDATE indirim_kalemleri SET ad = ?, tur = ?, oran = ?, kural = ?, aktif = ?, cesit = ? WHERE id = ?",
                [y_ad, y_tur, y_oran, r["kural"] if kural is None else _temiz(kural), y_aktif, y_cesit, kalem_id])
    if y_cesit != r["cesit"]:
        kv.gunluk(con, k["ad"], CESIT_ADI, y_ad, INDIRIM_CESITLERI.get(r["cesit"]) or "seçilmemiş", INDIRIM_CESITLERI[y_cesit])
    if degisti or y_aktif != r["aktif"] or y_cesit == r["cesit"]:
        kv.gunluk(con, k["ad"], "İndirim kalemi değişti" if degisti or y_aktif == r["aktif"] else ("İndirim kalemi açıldı" if y_aktif else "İndirim kalemi kapatıldı"),
                  y_ad, f"{r['ad']} %{r['oran']:g}", f"{y_ad} %{y_oran:g}")
    con.commit()
    return bekleyen_taslaklari_hesapla(con, k) if y_cesit != r["cesit"] else None


def indirim_cesitleri_yaz(con, k, secimler):
    kv.izin_iste(k, "yonetim_yaz")
    sonuc = {"hesaplanan": 0, "kalan": []}
    for kalem_id, cesit in secimler.items():
        if cesit:
            r = indirim_guncelle(con, k, kalem_id, cesit=cesit) or {"hesaplanan": 0, "kalan": []}
            sonuc = {"hesaplanan": sonuc["hesaplanan"] + r["hesaplanan"], "kalan": r["kalan"] or sonuc["kalan"]}
    return sonuc


def cesidi_secilmemis(con):
    bekleyen = [{i.get("kalem_id") for i in json.loads(r[0] or "[]")} for r in
                con.execute("SELECT indirimler FROM sozlesmeler WHERE durum = 'taslak' AND tur_bekliyor IS NOT NULL")]
    tum = [{"id": r["id"], "ad": r["ad"], "oran": r["oran"], "bekleyen": sum(r["id"] in b for b in bekleyen), "aktif": r["aktif"]} for r in
           con.execute("SELECT id, ad, oran, aktif FROM indirim_kalemleri WHERE COALESCE(cesit, '') = '' ORDER BY ad").fetchall()]
    return [{a: v for a, v in r.items() if a != "aktif"} for r in tum if r["aktif"] or r["bekleyen"]]


def bekleyen_taslaklari_hesapla(con, k):
    sonuc = {"hesaplanan": 0, "kalan": []}
    for sid in [r[0] for r in con.execute("SELECT id FROM sozlesmeler WHERE durum = 'taslak' AND tur_bekliyor IS NOT NULL ORDER BY id").fetchall()]:
        s = sozlesme_ozeti(con, sid)
        tanim = {r[0]: r[1] for r in con.execute("SELECT id, cesit FROM indirim_kalemleri")}
        if any(not tanim.get(i.get("kalem_id")) for i in s["indirimler"]):
            continue
        g = s["tur_bekliyor"]
        kl = [{"kalem_id": x["kalem_id"], "kod": x["kod"], "ilan": x["ilan"], "belirlenen": x["belirlenen"], "kdv_oran": x["kdv_oran"],
               "indirim_elle": x["indirim"] if x["kod"] != "egitim" else 0} for x in s["kalemler"]]
        veri = {**{a: s[a] for a in ("ogrenci_id", "veli_id", "sube_id", "donem", "sinif", "tarih", "burs_oran", "burs_kurali", "ucretsiz_neden", "fiyat_notu",
                                     "tavan_ucret", "onceki_id")}, "kalemler": kl, "indirimler": [{"kalem_id": i["kalem_id"]} for i in s["indirimler"]]}
        try:
            toplam = hesapla(kl, [{**i, "cesit": tanim[i["kalem_id"]]} for i in s["indirimler"]], s["burs_oran"], bool(s["ucretsiz_neden"]))["toplam"]
            _g = lambda a: date.fromisoformat(g[a]) if g.get(a) else None
            veri["plan"] = odeme_plani(toplam, toplam if g.get("pesin") else g.get("pesinat") or 0, 0 if g.get("pesin") else g.get("n") or 0, _g("ilk"),
                                       g.get("arac") or "havale", g.get("pesinat_arac") or "havale", _g("pesinat_tarihi")) if toplam else []
            _taslak_yaz(con, k, *_hazirla(con, k, veri, sid), sid, None)
            sonuc["hesaplanan"] += 1
        except (Hata, kv.Yetkisiz) as e:
            sonuc["kalan"].append((sid, str(e)))
    return sonuc


def indirim_sil(con, k, kalem_id):
    kv.izin_iste(k, "yonetim_yaz")
    r = con.execute("SELECT ad FROM indirim_kalemleri WHERE id = ?", [kalem_id]).fetchone()
    if not r:
        raise Hata("İndirim kalemi bulunamadı.")
    n = indirim_kullanimi(con, kalem_id)
    if n:
        raise Hata(f"Bu indirim {n} sözleşmede kullanıldı; silinemez. Yeni kayıtlarda görünmesin diye kapatabilirsiniz.")
    con.execute("DELETE FROM indirim_kalemleri WHERE id = ?", [kalem_id])
    kv.gunluk(con, k["ad"], "İndirim kalemi silindi", r["ad"])
    con.commit()


def _indirim_bul_ya_da_ekle(con, yapan, tur, ad, oran):
    tur = tur if tur in INDIRIM_TURLERI else "diger"
    oran = float(oran)
    temel = _temiz(ad) or (INDIRIM_TURLERI[tur].split(" ve ")[0] if tur != "diger" else "Diğer indirim")
    oranli = f"{temel} %{oran:g}".replace(".", ",")
    for r in con.execute("SELECT id, ad, oran FROM indirim_kalemleri WHERE tur = ?", [tur]):
        if abs(r["oran"] - oran) < 1e-9 and buyuk(r["ad"]) in (buyuk(temel), buyuk(oranli)):
            return r["id"]
    yeni_ad = oranli if _indirim_adi_var(con, temel) else temel
    if _indirim_adi_var(con, yeni_ad):
        yeni_ad = f"{oranli} ({INDIRIM_TUR_ADLARI[tur]})"
    con.execute("INSERT INTO indirim_kalemleri (ad, tur, oran, kural, ekleyen, zaman, cesit) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [yeni_ad, tur, oran, None, yapan, kv.simdi(), "diger" if not _temiz(ad) and tur in ("kardes", "personel", "sehit_gazi") else None])
    return con.execute("SELECT last_insert_rowid()").fetchone()[0]


def sozlesme_cesitleri(con, sid):
    s = con.execute("SELECT durum, burs_oran, burs_kurali, indirimler, burs_dusen FROM sozlesmeler WHERE id = ?", [sid]).fetchone() if sid else None
    if not s or s["durum"] == "taslak" or not s["burs_oran"] or s["burs_kurali"] != BURS_TOPLAM:
        return {}
    return {i["kalem_id"]: i["cesit"] for i in json.loads(s["indirimler"] or "[]") + json.loads(s["burs_dusen"] or "[]") if i.get("kalem_id") and i.get("cesit")}


def _indirim_coz(con, yapan, indirimler, cesitler=None):
    sonuc, gorulen_kalem, gorulen_tur = [], set(), set()
    for i in indirimler or []:
        oran = float(i.get("oran") or 0)
        if not oran and not i.get("kalem_id"):
            continue
        if i.get("kalem_id"):
            r = con.execute("SELECT * FROM indirim_kalemleri WHERE id = ?", [int(i["kalem_id"])]).fetchone()
            if not r:
                raise Hata("Seçilen indirim kalemi bulunamadı.")
        else:
            if oran < 0 or oran > 100:
                raise Hata("İndirim oranı 0 ile 100 arasında olmalı.")
            r = con.execute("SELECT * FROM indirim_kalemleri WHERE id = ?",
                            [_indirim_bul_ya_da_ekle(con, yapan, i.get("tur"), i.get("ad"), oran)]).fetchone()
        if r["id"] in gorulen_kalem:
            raise Hata(f"“{r['ad']}” indirimi iki kez seçilmiş.")
        if r["tur"] != "diger" and r["tur"] in gorulen_tur:
            raise Hata(f"{INDIRIM_TUR_ADLARI[r['tur']]} türünden birden çok indirim seçilmiş; sözleşme formunda her tür için tek satır var.")
        gorulen_kalem.add(r["id"]); gorulen_tur.add(r["tur"])
        satir = {"kalem_id": r["id"], "ad": r["ad"], "oran": float(r["oran"])}
        if r["tur"] != "diger":
            satir["tur"] = r["tur"]
        cesit = (cesitler or {}).get(r["id"]) or r["cesit"]
        if cesit:
            satir["cesit"] = cesit
        sonuc.append(satir)
    return sonuc


def _indirim_satirlari_yaz(con, sid, indirimler, egitim_ucreti, ucretsiz=False):
    con.execute("DELETE FROM sozlesme_indirim WHERE sozlesme_id = ?", [sid])
    egitim = kalan = int(egitim_ucreti or 0)
    carpan, satirlar = 1.0, []
    for sira, i in enumerate(indirimler):
        tutar = 0 if ucretsiz else int(round(kalan * float(i["oran"]) / 100))
        kalan -= tutar
        carpan *= 1 - float(i["oran"]) / 100
        satirlar.append([sid, sira, i["kalem_id"], float(i["oran"]), tutar])
    if satirlar and not ucretsiz:
        artik = (egitim - int(round(egitim * carpan))) - sum(x[4] for x in satirlar)
        if satirlar[-1][4] + artik >= 0:
            satirlar[-1][4] += artik
    con.executemany("INSERT INTO sozlesme_indirim (sozlesme_id, sira, kalem_id, oran, tutar) VALUES (?, ?, ?, ?, ?)", satirlar)


def indirim_gecis(con):
    if kv.ayar(con, "indirim_gecis") == "1":
        return
    for s in con.execute("SELECT id, indirimler, ucretsiz_neden FROM sozlesmeler").fetchall():
        eski = json.loads(s["indirimler"] or "[]")
        if not eski:
            continue
        yeni = _indirim_coz(con, "geçiş", eski)
        egitim = con.execute("SELECT COALESCE(SUM(sk.belirlenen), 0) FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id "
                             "WHERE sk.sozlesme_id = ? AND k.kod = 'egitim'", [s["id"]]).fetchone()[0]
        con.execute("UPDATE sozlesmeler SET indirimler = ? WHERE id = ?", [json.dumps(yeni, ensure_ascii=False), s["id"]])
        _indirim_satirlari_yaz(con, s["id"], yeni, egitim, bool(s["ucretsiz_neden"]))
    kv.ayar_yaz(con, "indirim_gecis", "1")
    con.commit()


def indirim_kalemleri(con, yalniz_acik=False):
    indirim_gecis(con)
    dusen = _burstan_dusenler(con)
    return [{**dict(r), "kullanim": indirim_kullanimi(con, r["id"]) if r["id"] in dusen else r["kullanim"]} for r in con.execute(
        "SELECT i.*, (SELECT COUNT(DISTINCT sozlesme_id) FROM sozlesme_indirim WHERE kalem_id = i.id) AS kullanim "
        "FROM indirim_kalemleri i " + ("WHERE i.aktif = 1 " if yalniz_acik else "") +
        "ORDER BY CASE i.tur WHEN 'kardes' THEN 1 WHEN 'personel' THEN 2 WHEN 'basari' THEN 3 WHEN 'sehit_gazi' THEN 4 ELSE 5 END, i.ad")]


def indirim_raporu(con, sirket_id=None, donem=None):
    indirim_gecis(con)
    kosul, d = ["s.durum <> 'iptal'"], []
    if sirket_id:
        kosul.append("su.sirket_id = ?"); d.append(sirket_id)
    if donem:
        kosul.append("s.donem = ?"); d.append(int(donem))
    ortak = ("s.id AS sozlesme_id, s.no, s.durum, s.donem, su.ad AS sube, s.sinif, o.ad AS ogrenci, v.ad AS veli, s.olusturan AS veren, s.onaylayan, ")
    burslar = []
    for r in con.execute(f"SELECT {ortak} s.burs_oran AS oran, s.burs_uygulanan, s.burs_kurali, s.ucretsiz_neden, "
                         "(SELECT COALESCE(SUM(sk.belirlenen), 0) FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id WHERE sk.sozlesme_id = s.id AND k.kod = 'egitim') AS egitim, "
                         "(SELECT COALESCE(SUM(sk.indirim), 0) FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id WHERE sk.sozlesme_id = s.id AND k.kod = 'egitim') AS dusen, "
                         "(SELECT COALESCE(SUM(si.tutar), 0) FROM sozlesme_indirim si WHERE si.sozlesme_id = s.id) AS diger "
                         "FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id "
                         "WHERE COALESCE(s.burs_oran, 0) > 0 AND " + " AND ".join(kosul) + " ORDER BY o.ad", d):
        b = dict(r)
        dusen, diger = b.pop("dusen"), b.pop("diger")
        uygulanan, kural, ucretsiz = b.pop("burs_uygulanan"), b.pop("burs_kurali"), b.pop("ucretsiz_neden")
        tutar = 0 if ucretsiz else max(0, int(dusen) - int(diger))
        burslar.append({"kalem_id": 0, "kalem": "Burs", "tur": "burs", "kural": "Burs Yönetmeliği", **b, "tutar": tutar})
    return burslar + [dict(r) for r in con.execute(
        f"SELECT i.id AS kalem_id, i.ad AS kalem, i.tur, si.oran, i.kural, {ortak} si.tutar, "
        "(SELECT COALESCE(SUM(sk.belirlenen), 0) FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id "
        " WHERE sk.sozlesme_id = s.id AND k.kod = 'egitim') AS egitim "
        "FROM sozlesme_indirim si JOIN indirim_kalemleri i ON i.id = si.kalem_id JOIN sozlesmeler s ON s.id = si.sozlesme_id "
        "JOIN subeler su ON su.id = s.sube_id JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id "
        "WHERE " + " AND ".join(kosul) + " ORDER BY i.ad, o.ad", d)]


def gercek_indirim_orani(ilan, belirlenen, carpan, tavan=None):
    taban = int(ilan or 0)
    if tavan and 0 < int(tavan) < taban:
        taban = int(tavan)
    if taban <= 0:
        return 0.0
    return round(max(0.0, 1 - int(belirlenen or 0) * carpan / taban) * 100, 4)


def burslu_indirim_orani(ilan, belirlenen, carpan, burs, tavan=None):
    c = carpan * (1 - float(burs or 0) / 100)
    return max(round((1 - c) * 100, 4), gercek_indirim_orani(ilan, belirlenen, c, tavan))


BURS_TOPLAM = "toplam"
BURS_ONCEKI = "onceki"
CESIT_ADI = "Burslu öğrencide nasıl sayılır?"
INDIRIM_CESITLERI = {"erken": "Erken kayıt / dönem", "sadakat": "Sadakat / yenileme", "diger": "Diğer (kardeş, peşin, kurum, personel …)"}
_CESIT_ONERI = (("diger", re.compile(r"PEŞİN|ERKEN ÖDEME|TEK ÇEKİM|KURUM|ANLAŞMA")),
                ("sadakat", re.compile(r"SADAKAT|YENİLEME|\bESKİ\b|DEVAM EDEN|MEVCUT ÖĞRENCİ|VEFA")),
                ("erken", re.compile(r"ERKEN|ÖN KAYIT|KAMPANYA|KAYIT İNDİRİM|KAYIT DÖNEM|DÖNEM İNDİRİM|\d\.? ?DÖNEM|YARIM DÖNEM|EARLY")),
                ("diger", re.compile(r"KARDEŞ|PERSONEL|ÇALIŞAN|BAŞARI|ŞEHİT|GAZİ")))


def cesit_onerisi(ad):
    ad = buyuk(ad or "")
    return next((c for c, d in _CESIT_ONERI if d.search(ad)), None)


def cesit_bos_mu(indirim):
    return not indirim.get("cesit")


def cesit_hatasi(adlar):
    return (f"“{CESIT_ADI}” seçilmemiş indirim: " + ", ".join(f"“{a}”" for a in adlar) + ". Burslu öğrencide erken kayıt ve sadakat indirimi ayrıca "
            "uygulanmaz; seçim yapılmadan tutar hesaplanamaz. Kayıt ayarları › İndirimler'den seçilir; yetkiniz yoksa yöneticinize bildirin.")


def erken_indirim_mi(indirim):
    return indirim.get("cesit") in ("erken", "sadakat")


def burs_uygula(indirimler, burs_oran, ucretsiz=False):
    indirimler, burs = list(indirimler or []), float(burs_oran or 0)
    erken = [i for i in indirimler if erken_indirim_mi(i) and float(i.get("oran") or 0) > 0]
    if burs <= 0 or ucretsiz or not erken:
        return indirimler, burs, ""
    kalan = 1.0
    for i in erken:
        kalan *= 1 - float(i["oran"]) / 100
    toplam = round((1 - kalan) * 100, 4)
    adlar, yz = ", ".join(i["ad"] for i in erken), lambda x: f"%{x:g}".replace(".", ",")
    if burs + 1e-9 >= toplam:
        return [i for i in indirimler if i not in erken], burs, (
            f"Burs ({yz(burs)}) liste fiyatı üzerinden toplam indirimdir; {adlar} ({yz(toplam)}) ayrıca uygulanmadı.")
    return indirimler, 0.0, f"{adlar} ({yz(toplam)}), burstan ({yz(burs)}) büyük olduğu için o uygulandı; burs ayrıca uygulanmadı."


def burs_kurali_sec(con, sid):
    s = con.execute("SELECT burs_kurali, burs_oran FROM sozlesmeler WHERE id = ?", [sid]).fetchone() if sid else None
    return s["burs_kurali"] if s and s["burs_oran"] else BURS_TOPLAM


def egitim_dokumu(egitim, indirimler, burs_oran):
    kalan, parca = int(egitim or 0), [kv.tl(int(egitim or 0))]
    for ad, oran in ([("burs", float(burs_oran or 0))] if burs_oran else []) + [(i.get("ad") or "indirim", float(i.get("oran") or 0)) for i in indirimler]:
        d = int(round(kalan * oran / 100)); kalan -= d
        parca.append(f"{ad if '%' in ad else f'{ad} %{oran:g}'.replace('.', ',')} ({kv.tl(d)})")
    return " − ".join(parca) + f" = {kv.tl(kalan)} TL"


def hesapla(kalemler, indirimler=(), burs_oran=0.0, ucretsiz=False, sinir=50.0, tavan=None, burs_kurali=BURS_TOPLAM):
    carpan, burs_notu, dusen, cesit_bos = 1.0, "", [], []
    if burs_kurali == BURS_TOPLAM and 0 <= float(burs_oran or 0) <= 100:
        ham = list(indirimler or [])
        cesit_bos = [i for i in ham if cesit_bos_mu(i)] if float(burs_oran or 0) > 0 and not ucretsiz else []
        indirimler, burs_oran, burs_notu = burs_uygula(ham, burs_oran, ucretsiz)
        dusen = [i for i in ham if i not in indirimler]
    for i in indirimler:
        oran = float(i.get("oran") or 0)
        if oran < 0 or oran > 100:
            raise Hata("İndirim oranı 0 ile 100 arasında olmalı.")
        carpan *= 1 - oran / 100
    burs = float(burs_oran or 0)
    if burs < 0 or burs > 100:
        raise Hata("Burs oranı 0 ile 100 arasında olmalı.")
    sonuc, toplam, ilan_toplam, kdv_toplam = [], 0, 0, 0
    for kl in kalemler:
        ilan, bel = int(kl.get("ilan") or 0), int(kl.get("belirlenen") or 0)
        if bel < 0 or ilan < 0:
            raise Hata("Ücret eksi olamaz.")
        if kl.get("kod") == "egitim":
            net = 0 if ucretsiz else int(round(bel * carpan * (1 - burs / 100)))
        else:
            net = bel - int(kl.get("indirim_elle") or 0)
            if net < 0:
                raise Hata("Bir kalemin indirimi ücretinden büyük olamaz.")
        oran = float(kl.get("kdv_oran") or 0)
        kdv = int(round(net * oran / (100 + oran))) if oran else 0
        sonuc.append({**kl, "ilan": ilan, "belirlenen": bel, "indirim": bel - net, "net": net, "kdv": kdv})
        toplam += net; ilan_toplam += ilan; kdv_toplam += kdv
    indirim_orani = round((1 - carpan) * 100, 4)
    eg_ = next((kl for kl in sonuc if kl.get("kod") == "egitim"), None)
    gercek = max(indirim_orani, gercek_indirim_orani(eg_["ilan"], eg_["belirlenen"], carpan, tavan) if eg_ and not ucretsiz else 0.0)
    burslu = burslu_indirim_orani(eg_["ilan"], eg_["belirlenen"], carpan, burs, tavan) if eg_ and burs and not ucretsiz else gercek
    return {"kalemler": sonuc, "toplam": toplam, "ilan_toplam": ilan_toplam, "indirim_orani": indirim_orani, "gercek_indirim_orani": gercek,
            "toplam_indirim_orani": burslu, "burs_asim": bool(burs and not ucretsiz) and burslu > float(sinir) + 1e-9,
            "asim": gercek > float(sinir) + 1e-9, "kdv": kdv_toplam, "indirimler": list(indirimler), "burs": burs, "burs_notu": burs_notu,
            "dusen": dusen, "cesit_bos": cesit_bos}


def ay_ekle(gun, n):
    y, a = divmod(gun.month - 1 + n, 12)
    yil, ay = gun.year + y, a + 1
    return date(yil, ay, min(gun.day, calendar.monthrange(yil, ay)[1]))


def odeme_plani(toplam, pesinat=0, taksit_sayisi=0, ilk_vade=None, arac="havale", pesinat_arac="havale",
                pesinat_tarihi=None):
    toplam, pesinat, n = int(toplam), int(pesinat or 0), int(taksit_sayisi or 0)
    if pesinat < 0 or pesinat > toplam:
        raise Hata("Peşinat, sözleşme tutarından büyük ya da eksi olamaz.")
    kalan = toplam - pesinat
    if kalan and n <= 0:
        raise Hata("Peşinattan kalan tutar için taksit sayısı girin (ya da peşinatı sözleşme tutarına eşitleyin).")
    if n and not ilk_vade:
        raise Hata("İlk taksitin vadesini girin.")
    plan = []
    if pesinat:
        plan.append({"sira": 0, "vade": (pesinat_tarihi or date.today()).isoformat(), "tutar": pesinat, "arac": pesinat_arac})
    if kalan:
        esit = kalan // n
        for i in range(n):
            tutar = esit if i < n - 1 else kalan - esit * (n - 1)
            plan.append({"sira": i + 1, "vade": ay_ekle(ilk_vade, i).isoformat(), "tutar": tutar, "arac": arac})
    return plan


def _sozlesme(con, sid):
    s = con.execute("SELECT * FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
    if not s:
        raise Hata("Sözleşme bulunamadı.")
    return s


def _kdv_kilidi(con, k, veri):
    if kv.izin(k, "onay"):
        return veri
    oranlar = {r[0]: r[1] for r in con.execute("SELECT id, kdv_oran FROM kalemler")}
    return {**veri, "kalemler": [{**kl, "kdv_oran": float(oranlar.get(kl.get("kalem_id")) or 0)} for kl in veri.get("kalemler") or []]}


def _ilansiz_kalemler(con, s):
    if s["ucretsiz_neden"]:
        return []
    resmi = ilan_oku(con, s["sube_id"], s["donem"], s["sinif"])
    adlar = [kl["ad"] for kl in s["kalemler"] if kl["kod"] != "egitim" and kl["ilan"] and kl["kalem_id"] not in resmi]
    return [f"{', '.join(adlar)}: ilan edilen ücret Kayıt ayarları › Ücretler'de tanımlı değil (elle yazıldı)"] if adlar else []


def sozlesme_kaydet(con, k, veri, sid=None, surum=None):
    veri, indirimler, sonuc, plan = _hazirla(con, k, veri, sid)
    return _taslak_yaz(con, k, veri, indirimler, sonuc, plan, sid, surum)


def _hazirla(con, k, veri, sid=None, kilitli=(), degisiklik=False):
    kv.izin_iste(k, "kayit_yaz")
    for alan, ad in (("ogrenci_id", "Öğrenci"), ("veli_id", "Veli"), ("sube_id", "Şube"), ("donem", "Dönem"),
                     ("sinif", "Sınıf"), ("tarih", "Kayıt tarihi")):
        if not veri.get(alan):
            raise Hata(f"{ad} seçilmedi.")
    if veri["sinif"] not in SINIFLAR:
        raise Hata(f"“{veri['sinif']}” tanımlı bir sınıf değil. Geçerli sınıflar: {SINIFLAR[0]}, {SINIFLAR[1]} … {SINIFLAR[-1]}.")
    tarih_s = str(veri["tarih"])[:10]
    try:
        if len(tarih_s) != 10:
            raise ValueError
        date.fromisoformat(tarih_s)
    except ValueError:
        raise Hata("Kayıt tarihi okunamadı.")
    kv.sube_izni_iste(con, k, veri["sube_id"])
    ogrenci_izni_iste(con, k, veri["ogrenci_id"])
    veli_baglama_iste(con, k, veri.get("veli_id"))
    veri = _kdv_kilidi(con, k, veri)
    if sid is not None:
        eski_sube = con.execute("SELECT sube_id FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
        if eski_sube:
            kv.sube_izni_iste(con, k, eski_sube[0])
    indirimler = _indirim_coz(con, k["ad"], veri.get("indirimler"), sozlesme_cesitleri(con, sid))
    if veri.get("gecmis_kayit"):
        kv.izin_iste(k, "kayit_muhasebe_yaz")
    elif float(veri.get("burs_oran") or 0) > 0 and "burs_kurali" in veri and veri["burs_kurali"] != BURS_TOPLAM and burs_kurali_sec(con, sid) == BURS_TOPLAM:
        raise Hata("Önceki burs hesabı yalnız o hesapla kurulmuş burslu sözleşmede sürdürülebilir. Bu sözleşmede burs, liste fiyatı üzerinden toplam indirimdir.")
    kurali = (None if veri.get("gecmis_kayit") else (veri["burs_kurali"] or None) if "burs_kurali" in veri else burs_kurali_sec(con, sid))
    sonuc = hesapla(veri["kalemler"], indirimler, veri.get("burs_oran") or 0,
                    bool(veri.get("ucretsiz_neden")), kv.ayar_sayi(con, "indirim_siniri", 50), burs_kurali=kurali)
    bekliyor = bool(sonuc["cesit_bos"])
    if bekliyor:
        if degisiklik or not veri.get("tur_bekliyor"):
            raise Hata(cesit_hatasi([i["ad"] for i in sonuc["cesit_bos"]]))
        sonuc = {**hesapla(veri["kalemler"]), "indirimler": indirimler, "dusen": [], "burs": None}
    veri = {**veri, "indirimler": indirimler, "burs_kurali": kurali, "burs_uygulanan": sonuc["burs"] if kurali == BURS_TOPLAM else None,
            "burs_dusen": json.dumps(sonuc["dusen"], ensure_ascii=False) if sonuc["dusen"] else None}
    veri["tur_bekliyor"] = json.dumps(veri["tur_bekliyor"], ensure_ascii=False, default=str) if bekliyor else None
    indirimler = sonuc["indirimler"]
    if not any(kl["ilan"] or kl["belirlenen"] for kl in sonuc["kalemler"]):
        raise Hata("Hiçbir ücret kalemi girilmemiş. Bu sınıfın ilan edilen ücreti tanımlı değilse Kayıt ayarları › Ücretler'den girilir "
                   "ya da ücret tabloya elle yazılır (elle yazılan ücret onaya gider).")
    if not veri.get("gecmis_kayit"):
        _secilen = {int(i["kalem_id"]) for i in (veri.get("indirimler") or []) if i.get("kalem_id")}
        _taslakta = {r[0] for r in con.execute("SELECT kalem_id FROM sozlesme_indirim WHERE sozlesme_id = ?", [sid or 0])}
        _taslakta |= {i for i, s_ in _burstan_dusenler(con).items() if sid in s_}
        for r in con.execute("SELECT id, ad, aktif FROM indirim_kalemleri").fetchall():
            if r["id"] in _secilen and not r["aktif"] and r["id"] not in _taslakta:
                raise Hata(f"“{r['ad']}” indirimi kapatılmış; yeni sözleşmede kullanılamaz.")
    if veri.get("onceki_id"):
        _o = con.execute("SELECT ogrenci_id FROM sozlesmeler WHERE id = ?", [veri["onceki_id"]]).fetchone()
        if not _o or _o[0] != veri["ogrenci_id"]:
            veri = {**veri, "onceki_id": None, "tavan_ucret": None}
    if not veri.get("onceki_id"):
        onceki = onceki_sozlesme(con, veri["ogrenci_id"], int(veri["donem"]))
        if onceki:
            veri = {**veri, "onceki_id": onceki}
            if not veri.get("tavan_ucret"):
                veri["tavan_ucret"] = yenileme_onerisi(con, onceki)["tavan"]
    plan = [] if bekliyor else veri.get("plan") or []
    if not bekliyor and sum(p["tutar"] for p in plan) != sonuc["toplam"]:
        raise Hata(f"Ödeme planının toplamı ({kv.tl(sum(p['tutar'] for p in plan))} TL) sözleşme tutarına "
                   f"({kv.tl(sonuc['toplam'])} TL) eşit değil.")
    if any(p["tutar"] <= 0 for p in plan):
        raise Hata("Ödeme planında tutarı sıfır ya da eksi olan satır var.")
    for _n, p in enumerate(plan, 1):
        _v = str(p.get("vade") or "")[:10]
        try:
            if len(_v) != 10:
                raise ValueError
            date.fromisoformat(_v)
        except ValueError:
            raise Hata(f"Ödeme planının {_n}. satırında vade boş ya da okunamıyor. Her satırın vadesini girin.")
        if _v < tarih_s and not veri.get("gecmis_kayit") and p.get("id") not in kilitli:
            raise Hata(f"Ödeme planının {_n}. satırının vadesi ({_v[8:10]}.{_v[5:7]}.{_v[:4]}) kayıt tarihinden "
                       f"({tarih_s[8:10]}.{tarih_s[5:7]}.{tarih_s[:4]}) önce olamaz.")
    baska = con.execute("SELECT no, id FROM sozlesmeler WHERE ogrenci_id = ? AND donem = ? AND durum <> 'iptal' AND id <> ?",
                        [veri["ogrenci_id"], veri["donem"], sid or 0]).fetchone()
    if baska:
        raise Hata(f"Bu öğrencinin {kv.donem_etiketi(veri['donem'])} döneminde zaten bir sözleşmesi var "
                   f"({baska[0] or 'taslak #' + str(baska[1])}).")
    if sid is not None and not degisiklik and _sozlesme(con, sid)["durum"] != "taslak":
        raise Hata("Onaylanmış sözleşme buradan değiştirilemez; sözleşmenin “İşlemler” bölümünden “Sözleşmeyi değiştir”i kullanın.")
    if not kv.izin(k, "onay"):
        resmi = ilan_oku(con, veri["sube_id"], int(veri["donem"]), veri["sinif"])
        adlar = {r[0]: r[1] for r in con.execute("SELECT id, ad FROM kalemler")}
        for kl in veri["kalemler"]:
            if kl["kalem_id"] in resmi and (kl.get("ilan") or kl.get("belirlenen")) and int(kl.get("ilan") or 0) != int(resmi[kl["kalem_id"]]):
                raise Hata(f"{adlar.get(kl['kalem_id'], 'Kalem')}: ilan edilen ücret Kayıt ayarları › Ücretler'deki tutardan "
                           f"({kv.tl(resmi[kl['kalem_id']])} TL) farklı. İlan edilen ücreti yalnız Muhasebe ya da Yönetici değiştirebilir.")
    return veri, indirimler, sonuc, plan


def _taslak_yaz(con, k, veri, indirimler, sonuc, plan, sid, surum):
    d = [veri["ogrenci_id"], veri["veli_id"], veri["sube_id"], int(veri["donem"]), veri["sinif"], str(veri["tarih"])[:10],
         veri.get("odeme_sekli") or ("pesin" if len(plan) <= 1 else "taksit"),
         json.dumps(indirimler, ensure_ascii=False), float(veri.get("burs_oran") or 0),
         _temiz(veri.get("ucretsiz_neden")), _temiz(veri.get("fiyat_notu")), veri.get("tavan_ucret"), veri.get("onceki_id"), veri.get("burs_kurali"),
         veri.get("burs_uygulanan"), veri.get("burs_dusen")]
    if sid is None:
        con.execute("INSERT INTO sozlesmeler (ogrenci_id, veli_id, sube_id, donem, sinif, tarih, odeme_sekli, indirimler, "
                    "burs_oran, ucretsiz_neden, fiyat_notu, tavan_ucret, onceki_id, burs_kurali, burs_uygulanan, burs_dusen, olusturan, zaman) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", d + [k["ad"], kv.simdi()])
        sid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        kv.gunluk(con, k["ad"], "Sözleşme taslağı açıldı", f"taslak #{sid}", None, _taslak_izi(veri, sonuc, indirimler))
    else:
        s = _sozlesme(con, sid)
        if s["durum"] != "taslak":
            raise Hata("Onaylanmış sözleşme değiştirilemez. Gerekirse iptal edip yenisini açın.")
        _surum_denetle(con, "sozlesmeler", sid, surum)
        onceki_iz = _kayitli_taslak_izi(con, s)
        if s["ucretsiz_neden"]:
            con.execute("UPDATE sozlesmeler SET neden_vardi = 1 WHERE id = ?", [sid])
        con.execute("UPDATE sozlesmeler SET ogrenci_id = ?, veli_id = ?, sube_id = ?, donem = ?, sinif = ?, tarih = ?, "
                    "odeme_sekli = ?, indirimler = ?, burs_oran = ?, ucretsiz_neden = ?, fiyat_notu = ?, tavan_ucret = ?, "
                    "onceki_id = ?, burs_kurali = ?, burs_uygulanan = ?, burs_dusen = ?, red_neden = NULL, reddeden = NULL, red_zaman = NULL, surum = surum + 1 WHERE id = ?", d + [sid])
        con.execute("DELETE FROM sozlesme_kalem WHERE sozlesme_id = ?", [sid])
        con.execute("DELETE FROM taksitler WHERE sozlesme_id = ?", [sid])
        kv.gunluk(con, k["ad"], "Sözleşme taslağı değişti", f"taslak #{sid}", onceki_iz, _taslak_izi(veri, sonuc, indirimler))
    con.execute("UPDATE sozlesmeler SET tur_bekliyor = ? WHERE id = ?", [veri.get("tur_bekliyor"), sid])
    con.executemany("INSERT INTO sozlesme_kalem (sozlesme_id, kalem_id, ilan, belirlenen, indirim, net, kdv_oran) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(sid, kl["kalem_id"], kl["ilan"], kl["belirlenen"], kl["indirim"], kl["net"], kl.get("kdv_oran") or 0)
                     for kl in sonuc["kalemler"] if kl["ilan"] or kl["belirlenen"]])
    con.executemany("INSERT INTO taksitler (sozlesme_id, sira, vade, tutar, arac) VALUES (?, ?, ?, ?, ?)",
                    [(sid, p["sira"], p["vade"], p["tutar"], p.get("arac") or "havale") for p in plan])
    _indirim_satirlari_yaz(con, sid, indirimler, _indirim_tabani(sonuc, veri), bool(veri.get("ucretsiz_neden") or veri.get("tur_bekliyor")))
    con.commit()
    return sid


def _indirim_izi(burs, indirimler):
    return (f" · burs %{float(burs):g}" if float(burs or 0) else "") + "".join(f" · {i.get('ad')} %{float(i.get('oran') or 0):g}" for i in indirimler or [])


def _kayitli_taslak_izi(con, s):
    if s["tur_bekliyor"]:
        return "tutar hesaplanmamıştı" + _indirim_izi(s["burs_oran"], json.loads(s["indirimler"] or "[]"))
    t = con.execute("SELECT COALESCE(SUM(net), 0) FROM sozlesme_kalem WHERE sozlesme_id = ?", [s["id"]]).fetchone()[0]
    return kv.tl(int(t)) + _indirim_izi(s["burs_oran"], json.loads(s["indirimler"] or "[]"))


def _taslak_izi(veri, sonuc, indirimler=()):
    if veri.get("tur_bekliyor"):
        return f"tutar hesaplanmadı: “{CESIT_ADI}” seçimi bekliyor" + _indirim_izi(veri.get("burs_oran"), indirimler)
    return kv.tl(sonuc["toplam"]) + _indirim_izi(veri.get("burs_oran"), indirimler) + (" · geçmiş kayıt aktarımı" if veri.get("gecmis_kayit") else "") + (
        " · önceki burs hesabı" if float(veri.get("burs_oran") or 0) and veri.get("burs_kurali") != BURS_TOPLAM else "")


def _indirim_tabani(sonuc, veri):
    egitim = sum(kl["belirlenen"] for kl in sonuc["kalemler"] if kl.get("kod") == "egitim")
    return int(round(egitim * (1 - float(veri.get("burs_uygulanan") or 0) / 100))) if veri.get("burs_kurali") == BURS_TOPLAM else egitim


def nakil_gecmisi(con, no):
    import re
    if not no:
        return []
    sonuc = []
    for zaman, yeni in con.execute("SELECT zaman, yeni FROM gunluk WHERE islem = 'Sözleşme değişikliği onaylandı' AND hedef = ? "
                                   "AND yeni LIKE '%Şube: %' ORDER BY id", [f"sözleşme {no}"]):
        m = re.search(r"Şube: (.+?) → ([^;]+)", yeni or "")
        if m:
            sonuc.append((m.group(1).strip(), m.group(2).strip(), str(zaman)[:10]))
    return sonuc


def sube_gecmisleri(con):
    def hesap():
        g = {}
        for sid, veri, eski, zaman in con.execute("SELECT sozlesme_id, veri, eski, karar_zaman FROM sozlesme_degisiklik "
                                                  "WHERE durum = 'onaylandi' ORDER BY karar_zaman, id").fetchall():
            try:
                es, ys = json.loads(eski or "{}").get("sube_id"), json.loads(veri or "{}").get("sube_id")
            except (ValueError, AttributeError):
                continue
            if es is None or ys is None or int(es) == int(ys):
                continue
            g.setdefault(int(sid), [("", int(es))]).append((str(zaman or "")[:10], int(ys)))
        return g
    return kv.onbellekli(con, ("sube_gecmisleri",), hesap)


def sube_tarihte(gecmis, sid, guncel, tarih):
    liste = gecmis.get(int(sid)) if sid is not None else None
    if not liste:
        return guncel
    t, sube = str(tarih or "")[:10], liste[0][1]
    for bas, s_ in liste[1:]:
        if bas > t:
            break
        sube = s_
    return sube


def nakil_anlari(con):
    def hesap():
        g = {}
        for sid, veri, eski, zaman in con.execute("SELECT sozlesme_id, veri, eski, karar_zaman FROM sozlesme_degisiklik WHERE durum = 'onaylandi' "
                                                  "ORDER BY karar_zaman, id").fetchall():
            try:
                es, ys = json.loads(eski or "{}").get("sube_id"), json.loads(veri or "{}").get("sube_id")
            except (ValueError, AttributeError):
                continue
            if es is not None and ys is not None and int(es) != int(ys):
                g.setdefault(int(sid), []).append(str(zaman)[:19].replace("T", " ") if len(str(zaman or "")) >= 19 else "")
        return g
    return kv.onbellekli(con, ("nakil_anlari",), hesap)


def tahsilat_subesi(con, gecmis, sid, guncel, tarih, zaman):
    liste = gecmis.get(int(sid)) if sid is not None else None
    if not liste or not zaman:
        return sube_tarihte(gecmis, sid, guncel, tarih)
    anlar, t, z, sube = nakil_anlari(con).get(int(sid), []), str(tarih or "")[:10], str(zaman)[:19].replace("T", " "), liste[0][1]
    for (bas, s_), an in zip(liste[1:], anlar):
        if bas > t or bas == t and z < an:
            break
        sube = s_
    return sube


def sozlesme_ozeti(con, sid):
    s = dict(_sozlesme(con, sid))
    s["indirimler"] = json.loads(s["indirimler"] or "[]")
    s["burs_dusen"] = json.loads(s["burs_dusen"] or "[]")
    s["tur_bekliyor"] = json.loads(s["tur_bekliyor"]) if s["tur_bekliyor"] else None
    if s["burs_uygulanan"] is None:
        s["burs_uygulanan"] = float(s["burs_oran"] or 0)
    s["burs_notu"] = (burs_uygula(s["indirimler"] + s["burs_dusen"], s["burs_oran"], bool(s["ucretsiz_neden"]))[2]
                      if s["burs_kurali"] == BURS_TOPLAM and not s["tur_bekliyor"] else "")
    s["kalemler"] = [dict(r) for r in con.execute(
        "SELECT sk.*, k.kod, k.ad, k.sira FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id "
        "WHERE sk.sozlesme_id = ? ORDER BY k.sira", [sid])]
    s["taksitler"] = [dict(r) for r in con.execute("SELECT * FROM taksitler WHERE sozlesme_id = ? ORDER BY sira, vade", [sid])]
    s["ogrenci"] = dict(con.execute("SELECT * FROM ogrenciler WHERE id = ?", [s["ogrenci_id"]]).fetchone())
    s["veli"] = dict(con.execute("SELECT * FROM veliler WHERE id = ?", [s["veli_id"]]).fetchone())
    sube = con.execute("SELECT su.*, si.ad AS sirket FROM subeler su JOIN sirketler si ON si.id = su.sirket_id WHERE su.id = ?",
                       [s["sube_id"]]).fetchone()
    s["sube"] = dict(sube)
    s["toplam"] = sum(kl["net"] for kl in s["kalemler"])
    s["ilan_toplam"] = sum(kl["ilan"] for kl in s["kalemler"])
    carpan = 1.0
    for i in s["indirimler"]:
        carpan *= 1 - float(i.get("oran") or 0) / 100
    s["indirim_orani"] = round((1 - carpan) * 100, 4)
    egitim = next((kl for kl in s["kalemler"] if kl["kod"] == "egitim"), None)
    s["gercek_indirim_orani"] = max(s["indirim_orani"], gercek_indirim_orani(egitim["ilan"], egitim["belirlenen"], carpan, s.get("tavan_ucret"))
                                    if egitim and not s.get("ucretsiz_neden") else 0.0)
    s["asim"] = s["gercek_indirim_orani"] > kv.ayar_sayi(con, "indirim_siniri", 50) + 1e-9
    _burs = bool(egitim and s["burs_uygulanan"] and not s.get("ucretsiz_neden") and not s["tur_bekliyor"])
    s["toplam_indirim_orani"] = (burslu_indirim_orani(egitim["ilan"], egitim["belirlenen"], carpan, s["burs_uygulanan"], s.get("tavan_ucret")) if _burs
                                 else s["gercek_indirim_orani"])
    s["burs_asim"] = _burs and s["toplam_indirim_orani"] > kv.ayar_sayi(con, "indirim_siniri", 50) + 1e-9
    s["farkli_kalemler"] = [kl["ad"] for kl in s["kalemler"] if kl["kod"] != "egitim" and kl["belirlenen"] != kl["ilan"]]
    s["fiyat_farki"] = bool((egitim and egitim["belirlenen"] != egitim["ilan"]) or s["farkli_kalemler"])
    s["elle_indirim"] = sum(kl["indirim"] or 0 for kl in s["kalemler"] if kl["kod"] != "egitim")
    return s


def ucretsiz_neden_gorur(con, k, sid):
    if (k or {}).get("rol") in ("muhasebe", "yonetici"):
        return True
    r = con.execute("SELECT olusturan FROM sozlesmeler WHERE id = ?", [sid]).fetchone() if sid else None
    return bool(r and (k or {}).get("ad") and r[0] == k["ad"])


def ucretsiz_neden_yazisi(con, k, sid, neden):
    if not neden:
        return ""
    return f"Ücretsiz okuma ({UCRETSIZ_NEDENLER.get(neden, neden)})" if ucretsiz_neden_gorur(con, k, sid) else "Ücretsiz"


def degisiklik_ucretsiz_nedeni(k, d):
    neden = (d.get("veri") or {}).get("ucretsiz_neden")
    if not neden or not any(x.startswith("Ücretsiz okuma:") for x in d.get("ozet") or []):
        return ""
    if (k or {}).get("rol") in ("muhasebe", "yonetici") or ((k or {}).get("ad") and d.get("olusturan") == k["ad"]):
        return UCRETSIZ_NEDENLER.get(neden, neden)
    return ""


def _degisiklik_ozeti(ham):
    return ["Ücretsiz okuma: ücretsiz" if x.startswith("Ücretsiz okuma: ") and x[16:].strip() in UCRETSIZ_NEDENLER else x for x in json.loads(ham or "[]")]


def onay_gerekli(con, sid):
    s = sozlesme_ozeti(con, sid)
    neden = [f"“{CESIT_ADI}” seçilmemiş indirim var"] if s["tur_bekliyor"] else []
    if s["asim"]:
        neden.append(f"toplam indirim %{s['gercek_indirim_orani']:g}" + (" (ilan altı belirlenen ücret dahil)" if s["gercek_indirim_orani"] > s["indirim_orani"] else "")
                     + f", sınırın (%{kv.ayar_sayi(con, 'indirim_siniri', 50):g}) üstünde")
    if any(kl["kod"] == "egitim" and kl["belirlenen"] != kl["ilan"] for kl in s["kalemler"]):
        neden.append("eğitim ücreti ilan edilen ücretten farklı belirlendi")
    if s["farkli_kalemler"]:
        neden.append(f"{', '.join(s['farkli_kalemler'])}: belirlenen ücret ilan edilen ücretten farklı")
    if s["ucretsiz_neden"]:
        neden.append("ücretsiz okuma")
    if s["elle_indirim"]:
        neden.append(f"eğitim dışı kalemlerde elle indirim ({kv.tl(s['elle_indirim'])} TL)")
    if s["burs_asim"]:
        neden.append((f"burs %{float(s['burs_oran']):g} dahil toplam indirim %{s['toplam_indirim_orani']:g}"
                      + (" (ilan altı belirlenen ücret dahil)" if s["gercek_indirim_orani"] > s["indirim_orani"] else "")
                      + f", sınırın (%{kv.ayar_sayi(con, 'indirim_siniri', 50):g}) üstünde").replace(".", ",")
                     + (" (önceki burs hesabıyla)" if s["burs_kurali"] == BURS_ONCEKI else ""))
    egitim = next((kl for kl in s["kalemler"] if kl["kod"] == "egitim"), None)
    if not egitim:
        neden.append("sözleşmede eğitim ücreti kalemi yok")
    if egitim and egitim["ilan"] and not s["ucretsiz_neden"]:
        resmi = ilan_oku(con, s["sube_id"], s["donem"], s["sinif"])
        if egitim["kalem_id"] not in resmi:
            neden.append("ilan edilen eğitim ücreti Kayıt ayarları › Ücretler'de tanımlı değil (elle yazıldı)")
    neden += _ilansiz_kalemler(con, s)
    neden += artis_asimlari(con, s)
    return neden


SINIRSIZ_KALEMLER = ("egitim", "yemek", "kahvalti", "servis")


def onceki_sozlesme(con, ogrenci_id, donem):
    r = con.execute("SELECT id FROM sozlesmeler WHERE ogrenci_id = ? AND donem = ? AND durum IN ('onayli', 'ayrildi') "
                    "ORDER BY id DESC LIMIT 1", [ogrenci_id, int(donem) - 1]).fetchone()
    return r[0] if r else None


def kademe_basi_mi(con, sinif):
    kume = {x.strip() for x in str(kv.ayar(con, "kademe_basi_siniflar") or kv.VARSAYILAN_AYARLAR["kademe_basi_siniflar"]).split(",") if x.strip()}
    return sinif in kume


def artis_asimlari(con, s):
    onceki = s.get("onceki_id") or onceki_sozlesme(con, s["ogrenci_id"], s["donem"])
    if not onceki or kademe_basi_mi(con, s.get("sinif")):
        return []
    eski = {kl["kod"]: kl for kl in sozlesme_ozeti(con, onceki)["kalemler"]}
    oran = lambda a: (lambda v: float(str(v).replace(",", ".").replace("%", "")) if v not in (None, "") else None)(kv.artis_orani(con, a, s["donem"]))
    t_egitim, t_diger = oran("tavan_orani"), oran("diger_tavan_orani")
    sonuc = []
    for kl in s["kalemler"]:
        e = eski.get(kl["kod"])
        if not e or not e["belirlenen"]:
            continue
        o = t_egitim if kl["kod"] == "egitim" else None if kl["kod"] in SINIRSIZ_KALEMLER else t_diger
        if o is None:
            continue
        gecen = e["belirlenen"]
        if kl["kod"] == "egitim":
            gecen = yenileme_tabani(con, onceki)[0] or gecen
        sinir = int(round(gecen * (1 + o / 100)))
        if kl["belirlenen"] > sinir:
            sonuc.append(f"{kl['ad']} yasal artış sınırını aşıyor (geçen yıl {kv.tl(gecen)} TL, sınır %{o:g} ile {kv.tl(sinir)} TL, "
                         f"belirlenen {kv.tl(kl['belirlenen'])} TL)")
    return sonuc


def sozlesme_reddet(con, k, sid, neden):
    kv.izin_iste(k, "onay")
    s = sozlesme_ozeti(con, sid)
    kv.sube_izni_iste(con, k, s["sube_id"])
    if s["durum"] != "taslak":
        raise Hata("Yalnız taslak geri çevrilir.")
    if not (neden or "").strip():
        raise Hata("Geri çevirme nedenini yazın; taslağı açan kişi görecek.")
    con.execute("UPDATE sozlesmeler SET red_neden = ?, reddeden = ?, red_zaman = ?, surum = surum + 1 WHERE id = ?",
                [neden.strip(), k["ad"], kv.simdi(), sid])
    kv.gunluk(con, k["ad"], "Taslak geri çevrildi", f"sözleşme taslağı #{sid}", None, kv.NEDEN_KAYITTA)
    con.commit()


def onay_bekleyenler(con, sube_idler=None):
    on_kayitcilar = {r[0] for r in con.execute("SELECT ad FROM kullanicilar WHERE rol = 'on_kayit'")}
    sonuc = []
    for r in con.execute("SELECT s.id, s.donem, s.sinif, s.tarih, s.olusturan, s.red_neden, s.sube_id, o.ad AS ogrenci, v.ad AS veli, su.ad AS sube "
                         "FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id "
                         "JOIN subeler su ON su.id = s.sube_id WHERE s.durum = 'taslak' ORDER BY s.id").fetchall():
        if sube_idler is not None and r["sube_id"] not in sube_idler:
            continue
        nedenler = onay_gerekli(con, r["id"])
        if r["olusturan"] in on_kayitcilar:
            nedenler = ["ön kayıttan geldi"] + nedenler
        if nedenler and not r["red_neden"]:
            sonuc.append({**dict(r), "nedenler": nedenler})
    return sonuc


def yetkili_onayi_sayisi(con, sube_idler=None):
    return len(onay_bekleyenler(con, sube_idler)) + len(bekleyen_degisiklikler(con, sube_idler))


def reddedilenler(con, olusturan):
    return [dict(r) for r in con.execute(
        "SELECT s.id, s.sinif, s.red_neden, s.reddeden, s.red_zaman, o.ad AS ogrenci FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id "
        "WHERE s.durum = 'taslak' AND s.red_neden IS NOT NULL AND s.olusturan = ? ORDER BY s.red_zaman DESC", [olusturan])]


def ogrenciye_erisim(con, k, ogrenci_id):
    kisit = kv.sube_kisiti(con, k)
    if kisit is None:
        return True
    subeler = {r[0] for r in con.execute("SELECT sube_id FROM sozlesmeler WHERE ogrenci_id = ?", [ogrenci_id])}
    if subeler:
        return bool(subeler & set(kisit))
    r = con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone()
    return not r or r[0] is None or veliye_erisim(con, k, r[0])


def sozlesme_onayla(con, k, sid, onay_notu=None, gecmis=False):
    kv.izin_iste(k, "sozlesme_onay")
    s = sozlesme_ozeti(con, sid)
    if s["durum"] != "taslak":
        raise Hata("Bu sözleşme zaten onaylanmış ya da iptal edilmiş.")
    kv.sube_izni_iste(con, k, s["sube_id"])
    if s["tur_bekliyor"]:
        raise Hata(cesit_hatasi([i["ad"] for i in s["indirimler"] if cesit_bos_mu(i)]))
    nedenler = onay_gerekli(con, sid)
    if nedenler:
        kv.izin_iste(k, "onay")
        if s["fiyat_farki"] and not (s["fiyat_notu"] or "").strip():
            raise Hata("Belirlenen ücret ilan edilen ücretten farklı. Nedenini “Ücrete ilişkin açıklama” alanına yazın; bu açıklama "
                       "sözleşmede görünür.")
    sirket_id = s["sube"]["sirket_id"]
    if s["toplam"]:
        kv.donem_denetle(con, sirket_id, s["tarih"], "Sözleşmenin tarihi")
    import kayit_muhasebe as km
    _t = str(s["tarih"])[:10]
    if _t > km.ileri_tarih_siniri():
        raise Hata(f"Sözleşmenin tarihi ileri bir tarih olamaz ({_t[8:10]}.{_t[5:7]}.{_t[:4]}). Sözleşme imzalandığı günün tarihiyle onaylanır; "
                   "gelecek öğretim yılının kaydı da bugünün tarihiyle yapılır (dönemi ayrıca seçilir).")
    no = f"{s['donem']}-{s['sube']['kod']}-{kv.sayac(con, 'sozlesme|' + str(s['donem']) + '|' + str(s['sube_id'])):04d}"
    cari_id = veli_carisi(con, sirket_id, s["veli_id"], s["donem"])
    import kayit_kvkk
    riza_once = kayit_kvkk.riza_velisi(con, s["ogrenci_id"])
    _ms, _ss = kv.metin_surumu(con, "sozlesme")[0], kv.metin_surumu(con, "senet")[0]
    if con.execute("UPDATE sozlesmeler SET durum = 'onayli', no = ?, onaylayan = ?, onay_notu = ?, surum = surum + 1, metin_surum = ?, "
                   "senet_surum = ?, ilan_dokum = ?, imza_dokum = ? WHERE id = ? AND durum = 'taslak'",
                   [no, k["ad"], _temiz(onay_notu) or ("; ".join(nedenler) if nedenler else None), _ms, _ss,
                    json.dumps(ilan_dokumu(con, s["sube_id"], s["donem"], s["sinif"])), imza_dokumu(con, s, gecmis), sid]).rowcount != 1:
        raise Hata(DEGISTI)
    if s["toplam"]:
        con.execute("INSERT INTO hareketler (sirket_id, tarih, tur, tutar, cari_id, cari_tutar, aciklama, belge_no, "
                    "sozlesme_id, kullanici, zaman, senet_borc) VALUES (?, ?, 'tahakkuk', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [sirket_id, s["tarih"], s["toplam"], cari_id, s["toplam"],
                     f"{kv.donem_etiketi(s['donem'])} kayıt sözleşmesi", no, sid, k["ad"], kv.simdi(),
                     sum(t["tutar"] for t in s["taksitler"] if t["arac"] == "senet")])
        _fis_isaretle(con)
    for t in s["taksitler"]:
        if t["arac"] == "senet":
            con.execute("UPDATE taksitler SET senet_no = ? WHERE id = ?",
                        [f"S{s['donem']}-{kv.sayac(con, 'senet|' + str(sirket_id)):05d}", t["id"]])
    if s["toplam"]:
        _kdv_farkini_yaz(con, k, sid, no, sirket_id, s["veli_id"], _t)
    _imza_plani_yaz(con, sid)
    kv.gunluk(con, k["ad"], "Sözleşme onaylandı", f"sözleşme {no}", None, kv.tl(s["toplam"]))
    kayit_kvkk.riza_veli_degisti(con, k["ad"], s["ogrenci_id"], riza_once)
    con.commit()
    return no


def odenen(con, sid):
    return con.execute("SELECT COALESCE(SUM(e.tutar), 0) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id "
                       "JOIN taksitler t ON t.id = e.taksit_id WHERE t.sozlesme_id = ? AND h.iptal = 0", [sid]).fetchone()[0]


def odenen_net(con, sid):
    import kayit_muhasebe as km
    borc = con.execute("SELECT COALESCE(SUM(h.cari_tutar), 0) FROM hareketler h LEFT JOIN hareketler x ON x.id = h.iptal_id WHERE h.sozlesme_id = ? "
                       "AND h.iptal = 0 AND CASE WHEN h.tur = 'ters' THEN x.tur ELSE h.tur END IN ('tahakkuk', 'tahakkuk_iptal', 'ayrilis', 'kdv_farki')",
                       [sid]).fetchone()[0]
    return int(borc) - km.sozlesme_bakiyesi(con, sid)


def kendi_taslagi(k, s):
    return s["durum"] == "taslak" and bool((k or {}).get("ad")) and s["olusturan"] == k["ad"]


def sozlesme_iptal(con, k, sid, neden):
    s = sozlesme_ozeti(con, sid)
    kv.izin_iste(k, "kayit_yaz" if kendi_taslagi(k, s) else "onay")
    kv.sube_izni_iste(con, k, s["sube_id"])
    if not (neden or "").strip():
        raise Hata("İptal nedenini yazın.")
    if s["durum"] == "taslak":
        if con.execute("UPDATE sozlesmeler SET durum = 'iptal', ayrilis_neden = ? WHERE id = ? AND durum = 'taslak'",
                       [neden.strip(), sid]).rowcount != 1:
            raise Hata(DEGISTI)
        con.execute("UPDATE taksitler SET iptal = 1 WHERE sozlesme_id = ?", [sid])
    elif s["durum"] == "onayli":
        kv.donem_denetle(con, s["sube"]["sirket_id"], date.today(), "İptal kaydı (bugünün tarihiyle)")
        if con.execute("SELECT 1 FROM fatura_listesi WHERE sozlesme_id = ? LIMIT 1", [sid]).fetchone():
            raise Hata("Bu sözleşme için fatura listelenmiş (entegratöre verilmiş); iptal edilemez. Öğrenci ayrılıyorsa “Kayıt silme / ayrılış” "
                       "işlemini kullanın; fazla faturalanan tutar ayrılış ayında iade faturası olarak çıkar.")
        if odenen(con, sid):
            raise Hata("Bu sözleşmeye tahsilat yapılmış; iptal edilemez. Öğrenci ayrılıyorsa “Kayıt silme / ayrılış” "
                       "işlemini kullanın, tahsilat yanlışsa önce tahsilatı iptal edin.")
        net_ = odenen_net(con, sid)
        if net_ < 0:
            import kayit_muhasebe as km
            iade_ = con.execute(f"SELECT COALESCE(SUM(h.tutar), 0) FROM hareketler h WHERE h.tur = 'iade' AND h.sozlesme_id = ? AND {km._GECERLI}",
                                [sid]).fetchone()[0]
            mahsup_ = con.execute("SELECT COALESCE(SUM(e.tutar), 0) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id JOIN taksitler t "
                                  f"ON t.id = e.taksit_id WHERE h.tur = 'mahsup' AND h.sozlesme_id = ? AND t.sozlesme_id <> ? AND {km._GECERLI}",
                                  [sid, sid]).fetchone()[0]
            ne = ([f"veliye {kv.tl(iade_)} TL iade yapılmış"] if iade_ else []) + (
                [f"başka bir sözleşmenin taksitine {kv.tl(mahsup_)} TL mahsup edilmiş"] if mahsup_ else [])
            yap = (["iadeyi iptal edin (velinin cari ekstresinde “Veliye iade”)"] if iade_ else []) + (
                ["mahsubu iptal edin (velinin cari ekstresinde “Alacağın taksite mahsubu”)"] if mahsup_ else [])
            raise Hata(f"Bu sözleşmeden {' ve '.join(ne) or kv.tl(-net_) + ' TL çıkmış'}, karşılığı olan tahsilat yok; sözleşme iptal edilemez. Önce "
                       + (" ve ".join(yap) + " ya da " if yap else "") + "eksik tahsilatı girin.")
        import kayit_kvkk
        riza_once = kayit_kvkk.riza_velisi(con, s["ogrenci_id"])
        if con.execute("UPDATE sozlesmeler SET durum = 'iptal', ayrilis_neden = ?, surum = surum + 1 WHERE id = ? AND durum = 'onayli'",
                       [neden.strip(), sid]).rowcount != 1:
            raise Hata(DEGISTI)
        kayit_kvkk.riza_veli_degisti(con, k["ad"], s["ogrenci_id"], riza_once)
        con.execute("UPDATE taksitler SET iptal = 1 WHERE sozlesme_id = ?", [sid])
        if s["toplam"]:
            cari_id = veli_carisi(con, s["sube"]["sirket_id"], s["veli_id"], s["donem"])
            con.execute("INSERT INTO hareketler (sirket_id, tarih, tur, tutar, cari_id, cari_tutar, aciklama, belge_no, "
                        "sozlesme_id, kullanici, zaman) VALUES (?, ?, 'tahakkuk_iptal', ?, ?, ?, ?, ?, ?, ?, ?)",
                        [s["sube"]["sirket_id"], date.today().isoformat(), s["toplam"], cari_id, -s["toplam"],
                         "Sözleşme iptali: " + neden.strip(), s["no"], sid, k["ad"], kv.simdi()])
            _fis_isaretle(con)
            _senet_dondur(con, sid)
        kdv_f = con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0",
                            [sid]).fetchone()[0]
        if kdv_f:
            import kayit_muhasebe as km
            km._ekle(con, k, sirket_id=s["sube"]["sirket_id"], tarih=date.today().isoformat(), tur="kdv_farki", tutar=abs(kdv_f),
                     cari_id=veli_carisi(con, s["sube"]["sirket_id"], s["veli_id"], s["donem"]), cari_tutar=-kdv_f, sozlesme_id=sid,
                     belge_no=s["no"], aciklama=f"{s['no']} – KDV oranı farkı: sözleşme iptaliyle geri alındı")
    else:
        raise Hata("Bu sözleşme zaten kapalı.")
    kv.gunluk(con, k["ad"], "Sözleşme iptal edildi", f"sözleşme {s['no'] or '#' + str(sid)}", DURUMLAR[s["durum"]], kv.NEDEN_KAYITTA)
    con.commit()


DEGISIKLIK_DURUMLARI = {"bekliyor": "onay bekliyor", "onaylandi": "onaylandı", "reddedildi": "geri çevrildi", "vazgecildi": "vazgeçildi"}


def _taksit_odenenleri(con, sid):
    return {r[0]: r[1] for r in con.execute(
        "SELECT e.taksit_id, SUM(e.tutar) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id JOIN taksitler t ON t.id = e.taksit_id "
        "WHERE t.sozlesme_id = ? AND h.iptal = 0 GROUP BY e.taksit_id HAVING SUM(e.tutar) <> 0", [sid])}


def degisiklik_engelleri(con, sid):
    fatura = bool(con.execute("SELECT 1 FROM fatura_listesi WHERE sozlesme_id = ? LIMIT 1", [sid]).fetchone())
    aktarildi = bool(con.execute("SELECT 1 FROM hareketler WHERE sozlesme_id = ? AND tur IN ('tahakkuk', 'tahakkuk_iptal') "
                                 "AND aktarim_id IS NOT NULL LIMIT 1", [sid]).fetchone())
    od = odenen(con, sid)
    tutar = ("bu sözleşmenin faturası listelenmeye başlandı" if fatura
             else "sözleşmenin borç kaydı Luca'ya aktarıldı" if aktarildi else None)
    veli = "bu sözleşmeye tahsilat yapılmış" if od else "bu sözleşmenin faturası listelenmeye başlandı" if fatura else None
    return {"fatura": fatura, "aktarildi": aktarildi, "odenen": od, "tutar_kilitli": tutar, "veli_kilitli": veli,
            "kilitli_taksitler": _taksit_odenenleri(con, sid)}


def _kalem_imzasi(kalemler):
    return sorted((int(kl["kalem_id"]), int(kl["net"]), float(kl.get("kdv_oran") or 0)) for kl in kalemler if kl.get("ilan") or kl.get("belirlenen"))


def _tr(t):
    t = str(t or "")[:10]
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if len(t) == 10 else t


def _degisiklik_denetle(con, k, s, veri):
    sid = s["id"]
    veri = {**veri, "ogrenci_id": s["ogrenci_id"], "donem": s["donem"], "tavan_ucret": s["tavan_ucret"], "onceki_id": s["onceki_id"]}
    yeni_sube = con.execute("SELECT sirket_id, ad FROM subeler WHERE id = ?", [veri.get("sube_id")]).fetchone()
    if not yeni_sube:
        raise Hata("Şube seçilmedi.")
    if yeni_sube["sirket_id"] != s["sube"]["sirket_id"]:
        raise Hata("Sözleşme başka bir şirketin şubesine taşınamaz (veli borcu ve faturalar şirkete aittir). Bu durumda sözleşmeyi iptal edin "
                   "(tahsilat varsa “Kayıt silme / ayrılış”) ve yeni şirkette yeni sözleşme açın.")
    eng = degisiklik_engelleri(con, sid)
    kilitli = eng["kilitli_taksitler"]
    veri, indirimler, sonuc, plan = _hazirla(con, k, veri, sid, set(kilitli), degisiklik=True)
    eski_t = {t["id"]: t for t in s["taksitler"] if not t["iptal"] and t["sira"] < 900}
    pid = {}
    for p in plan:
        if p.get("id") is not None:
            p["id"] = int(p["id"])
            if p["id"] not in eski_t or p["id"] in pid:
                raise Hata("Ödeme planında bu sözleşmeye ait olmayan (ya da iki kez yazılmış) bir taksit var. Sayfayı yenileyip yeniden deneyin.")
            pid[p["id"]] = p
    for tid in kilitli:
        t, p = eski_t.get(tid), pid.get(tid)
        if t and (not p or int(p["tutar"]) != t["tutar"] or str(p["vade"])[:10] != str(t["vade"])[:10] or (p.get("arac") or "havale") != t["arac"]):
            raise Hata(f"Ödemesi alınmış taksit ({_tr(t['vade'])}, {kv.tl(t['tutar'])} TL) değiştirilemez ve silinemez. Tahsilat yanlışsa "
                       "önce tahsilatı iptal edin.")
    for tid in set(eski_t) - set(pid):
        if con.execute("SELECT 1 FROM evraklar WHERE taksit_id = ? LIMIT 1", [tid]).fetchone():
            raise Hata(f"{_tr(eski_t[tid]['vade'])} vadeli taksite bağlı çek / senet evrakı var; bu taksit plandan çıkarılamaz.")
    tutar_degisti = _kalem_imzasi(s["kalemler"]) != _kalem_imzasi(sonuc["kalemler"])
    tarih_degisti = str(veri["tarih"])[:10] != str(s["tarih"])[:10]
    if eng["tutar_kilitli"] and (tutar_degisti or tarih_degisti):
        raise Hata(f"Ücret, indirim, burs ve kayıt tarihi değiştirilemez: {eng['tutar_kilitli']}. Ödeme planı, sınıf, şube (aynı şirket) "
                   "ve ücrete ilişkin açıklama değiştirilebilir. Tutar değişmesi gerekiyorsa Muhasebe ile görüşün.")
    if int(veri["veli_id"]) != s["veli_id"] and eng["veli_kilitli"]:
        raise Hata(f"Veli değiştirilemez: {eng['veli_kilitli']} (tahsilat ve faturalar eski veli adına). Tahsilat yanlış veliye yazıldıysa "
                   "önce tahsilatı iptal edin.")
    sn_eski = sum(t["tutar"] for t in eski_t.values() if t["arac"] == "senet")
    sn_yeni = sum(int(p["tutar"]) for p in plan if (p.get("arac") or "havale") == "senet")
    if eng["aktarildi"] and sn_eski != sn_yeni:
        raise Hata("Sözleşmenin borç kaydı Luca'ya aktarıldı; senetli taksitlerin toplamı değiştirilemez (121 hesabı aktarılan fişle tutmaz). "
                   "Vade ve tutarı değiştirebilir, senet dışı taksitleri yeniden düzenleyebilirsiniz.")
    _alinan = sum(v for tid, v in kilitli.items() if tid in eski_t)
    if _alinan > sonuc["toplam"]:
        raise Hata(f"Yeni sözleşme tutarı ({kv.tl(sonuc['toplam'])} TL) alınmış ödemelerden ({kv.tl(_alinan)} TL) az olamaz. "
                   "Fazla ödeme iadesi için önce iade işlemi yapın.")
    ozet = []
    if tutar_degisti:
        eski_top, yeni_top = s["toplam"], sonuc["toplam"]
        ozet.append(f"Sözleşme tutarı: {kv.tl(eski_top)} TL → {kv.tl(yeni_top)} TL"
                    + (f" ({'+' if yeni_top > eski_top else '−'}{kv.tl(abs(yeni_top - eski_top))} TL)" if yeni_top != eski_top else " (kalemler değişti)"))
    if veri["sinif"] != s["sinif"]:
        ozet.append(f"Sınıf: {s['sinif']} → {veri['sinif']}")
    if int(veri["sube_id"]) != s["sube_id"]:
        ozet.append(f"Şube: {s['sube']['ad']} → {yeni_sube['ad']}")
    if int(veri["veli_id"]) != s["veli_id"]:
        _v = con.execute("SELECT ad FROM veliler WHERE id = ?", [veri["veli_id"]]).fetchone()
        if not _v:
            raise Hata("Seçilen veli bulunamadı.")
        ozet.append(f"Veli: {s['veli']['ad']} → {_v[0]}")
    if tarih_degisti:
        ozet.append(f"Kayıt tarihi: {_tr(s['tarih'])} → {_tr(veri['tarih'])}")
    if [(i.get("kalem_id"), float(i.get("oran") or 0)) for i in s["indirimler"]] != [(i.get("kalem_id"), float(i.get("oran") or 0)) for i in indirimler]:
        yaz = lambda l: ", ".join(f"{i.get('ad', '')} %{float(i.get('oran') or 0):g}" for i in l) or "yok"
        ozet.append(f"İndirimler: {yaz(s['indirimler'])} → {yaz(indirimler)}" + (f" – {sonuc['burs_notu'].rstrip('.')}" if sonuc.get("burs_notu") else ""))
    if float(veri.get("burs_oran") or 0) != float(s.get("burs_oran") or 0):
        ozet.append(f"Burs: %{float(s.get('burs_oran') or 0):g} → %{float(veri.get('burs_oran') or 0):g}")
    if s.get("burs_oran") and (veri.get("burs_kurali") == BURS_TOPLAM) != (s.get("burs_kurali") == BURS_TOPLAM):
        ozet.append("Burs hesabı: önceki hesap → liste fiyatı üzerinden toplam indirim" if veri.get("burs_kurali") == BURS_TOPLAM else
                    "Burs hesabı: liste fiyatı üzerinden toplam indirim → önceki hesap")
    if (_temiz(veri.get("ucretsiz_neden")) or None) != (s["ucretsiz_neden"] or None):
        ozet.append("Ücretsiz okuma: " + ("kaldırıldı" if not _temiz(veri.get("ucretsiz_neden")) else "neden değişti" if s["ucretsiz_neden"] else "ücretsiz"))
    if (_temiz(veri.get("fiyat_notu")) or None) != (s["fiyat_notu"] or None):
        ozet.append("Ücrete ilişkin açıklama değişti")
    eski_plan = sorted((str(t["vade"])[:10], t["tutar"], t["arac"]) for t in eski_t.values())
    yeni_plan = sorted((str(p["vade"])[:10], int(p["tutar"]), p.get("arac") or "havale") for p in plan)
    if eski_plan != yeni_plan:
        ozet.append(f"Ödeme planı: {len(eski_plan)} satır → {len(yeni_plan)} satır (ödenmiş {len(set(kilitli) & set(eski_t))} taksit aynen kalır)")
    if not ozet:
        raise Hata("Sözleşmede bir değişiklik yok.")
    return veri, indirimler, sonuc, plan, ozet


def _gunluk_ozeti(ozet):
    return "; ".join("Veli değişti" if str(x).startswith("Veli: ") else str(x) for x in ozet)


def degisiklik_kaydet(con, k, sid, veri, neden, surum=None, bekleyen=None):
    kv.izin_iste(k, "kayit_yaz")
    s = sozlesme_ozeti(con, sid)
    kv.sube_izni_iste(con, k, s["sube_id"])
    if s["durum"] != "onayli":
        raise Hata("Yalnız onaylı (yürürlükteki) sözleşme değiştirilir; taslak “Taslağı düzenle” ile düzenlenir.")
    _surum_denetle(con, "sozlesmeler", sid, surum)
    if not (neden or "").strip():
        raise Hata("Değişikliğin nedenini yazın; onaylayan kişi ve sözleşmenin geçmişi bunu gösterir.")
    veri, indirimler, sonuc, plan, ozet = _degisiklik_denetle(con, k, s, veri)
    kayit = json.dumps({**{a: veri.get(a) for a in ("veli_id", "sube_id", "sinif", "tarih", "kalemler", "burs_oran", "burs_kurali",
                                                   "ucretsiz_neden", "fiyat_notu", "odeme_sekli")},
                        "tarih": str(veri["tarih"])[:10], "indirimler": veri["indirimler"], "plan": plan}, ensure_ascii=False, default=str)
    fark = sonuc["toplam"] - s["toplam"]
    var = con.execute("SELECT id, olusturan, zaman, ozet, veri FROM sozlesme_degisiklik WHERE sozlesme_id = ? AND durum = 'bekliyor'", [sid]).fetchone()
    if var and var["olusturan"] != k["ad"] and bekleyen != var["zaman"]:
        raise kv.Catisma(f"Bu sözleşmede {var['olusturan']} kullanıcısının onay bekleyen bir değişiklik önerisi var; sizinki kaydedilmedi. Kaydı yenileyip o öneriyi "
                         "inceleyin; yine de kaydederseniz sizin öneriniz onun yerine geçer.")
    if var:
        did = var[0]
        if json.loads(var["veri"] or "{}").get("ucretsiz_neden"):
            con.execute("UPDATE sozlesmeler SET neden_vardi = 1 WHERE id = ?", [sid])
        con.execute("UPDATE sozlesme_degisiklik SET veri = ?, neden = ?, ozet = ?, fark = ?, olusturan = ?, zaman = ? WHERE id = ?",
                    [kayit, neden.strip(), json.dumps(ozet, ensure_ascii=False), fark, k["ad"], kv.simdi(), did])
    else:
        con.execute("INSERT INTO sozlesme_degisiklik (sozlesme_id, veri, neden, ozet, fark, olusturan, zaman) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [sid, kayit, neden.strip(), json.dumps(ozet, ensure_ascii=False), fark, k["ad"], kv.simdi()])
        did = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    onceki = (f"yerine geçilen öneri ({var['olusturan']}): " if var["olusturan"] != k["ad"] else "önceki önerisi: ") + _gunluk_ozeti(_degisiklik_ozeti(var["ozet"]))[:240] if var else None
    kv.gunluk(con, k["ad"], "Sözleşme değişikliği önerildi", f"sözleşme {s['no']}", onceki, _gunluk_ozeti(ozet)[:300])
    con.commit()
    return did


def _degisiklik(con, did):
    d = con.execute("SELECT * FROM sozlesme_degisiklik WHERE id = ?", [did]).fetchone()
    if not d:
        raise Hata("Değişiklik önerisi bulunamadı.")
    return d


def bekleyen_degisiklik(con, sid):
    d = con.execute("SELECT * FROM sozlesme_degisiklik WHERE sozlesme_id = ? AND durum = 'bekliyor'", [sid]).fetchone()
    if not d:
        return None
    return {**dict(d), "ozet": _degisiklik_ozeti(d["ozet"]), "veri": json.loads(d["veri"])}


def degisiklik_gecmisi(con, sid):
    return [{**dict(d), "ozet": _degisiklik_ozeti(d["ozet"])} for d in con.execute(
        "SELECT id, durum, neden, ozet, fark, olusturan, zaman, karar_veren, karar_zaman, red_neden FROM sozlesme_degisiklik "
        "WHERE sozlesme_id = ? ORDER BY id DESC", [sid])]


def bekleyen_degisiklikler(con, sube_idler=None):
    sonuc = []
    for r in con.execute("SELECT d.id, d.sozlesme_id, d.olusturan, d.ozet, s.no, s.sinif, s.sube_id, o.ad AS ogrenci, su.ad AS sube "
                         "FROM sozlesme_degisiklik d JOIN sozlesmeler s ON s.id = d.sozlesme_id JOIN ogrenciler o ON o.id = s.ogrenci_id "
                         "JOIN subeler su ON su.id = s.sube_id WHERE d.durum = 'bekliyor' ORDER BY d.id").fetchall():
        if sube_idler is not None and r["sube_id"] not in sube_idler:
            continue
        sonuc.append({**dict(r), "ozet": _degisiklik_ozeti(r["ozet"])})
    return sonuc


def degisiklik_onayla(con, k, did, zaman=None):
    kv.izin_iste(k, "onay")
    d = _degisiklik(con, did)
    if zaman is not None and d["zaman"] != zaman:
        raise kv.Catisma("Öneri siz bakarken değişti; onaylanmadı. Yenilenen öneriyi inceleyip yeniden onaylayın.")
    if d["durum"] != "bekliyor":
        raise Hata("Bu değişiklik önerisi artık beklemede değil.")
    sid = d["sozlesme_id"]
    s = sozlesme_ozeti(con, sid)
    kv.sube_izni_iste(con, k, s["sube_id"])
    if s["durum"] != "onayli":
        raise Hata("Sözleşme artık yürürlükte değil (iptal edilmiş ya da öğrenci ayrılmış); değişiklik uygulanamaz.")
    veri, indirimler, sonuc, plan, ozet = _degisiklik_denetle(con, k, s, {"burs_kurali": None, **json.loads(d["veri"])})
    if any(kl["belirlenen"] != kl["ilan"] for kl in sonuc["kalemler"] if kl["ilan"] or kl["belirlenen"]) and not _temiz(veri.get("fiyat_notu")):
        raise Hata("Belirlenen ücret ilan edilen ücretten farklı. Nedenini “Ücrete ilişkin açıklama” alanına yazın; bu açıklama sözleşmede görünür.")
    sirket_id = s["sube"]["sirket_id"]
    bugun = date.today().isoformat()
    para = _kalem_imzasi(s["kalemler"]) != _kalem_imzasi(sonuc["kalemler"]) or int(veri["veli_id"]) != s["veli_id"]
    if para:
        kv.donem_denetle(con, sirket_id, bugun, "Sözleşme değişikliğinin borç kaydı (bugünün tarihiyle)")
    import kayit_kvkk
    riza_once = kayit_kvkk.riza_velisi(con, s["ogrenci_id"])
    con.execute("SAVEPOINT soz_degisiklik")
    try:
        senet_once = _senet_dondur(con, sid)
        if con.execute("UPDATE sozlesmeler SET veli_id = ?, sube_id = ?, sinif = ?, tarih = ?, odeme_sekli = ?, indirimler = ?, burs_oran = ?, "
                       "ucretsiz_neden = ?, fiyat_notu = ?, burs_kurali = ?, burs_uygulanan = ?, burs_dusen = ?, ilan_dokum = ?, surum = surum + 1 WHERE id = ? AND durum = 'onayli' AND surum = ?",
                       [int(veri["veli_id"]), int(veri["sube_id"]), veri["sinif"], str(veri["tarih"])[:10],
                        veri.get("odeme_sekli") or ("pesin" if len(plan) <= 1 else "taksit"), json.dumps(indirimler, ensure_ascii=False),
                        float(veri.get("burs_oran") or 0), _temiz(veri.get("ucretsiz_neden")), _temiz(veri.get("fiyat_notu")), veri.get("burs_kurali"),
                        veri.get("burs_uygulanan"), veri.get("burs_dusen"),
                        json.dumps(ilan_dokumu(con, int(veri["sube_id"]), s["donem"], veri["sinif"])), sid, s["surum"]]).rowcount != 1:
            raise Hata(DEGISTI)
        _imza_dokumu_degisiklik(con, sid, s, int(veri["veli_id"]), int(veri["sube_id"]))
        if int(veri["sube_id"]) != s["sube_id"]:
            import bolumler
            if bolumler.bolum_var("yoklama"):
                import yoklama
                yoklama.nakil_atamasini_kapat(con, k["ad"], s["ogrenci_id"], s["donem"], veri["sube_id"])
        con.execute("DELETE FROM sozlesme_kalem WHERE sozlesme_id = ?", [sid])
        con.executemany("INSERT INTO sozlesme_kalem (sozlesme_id, kalem_id, ilan, belirlenen, indirim, net, kdv_oran) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [(sid, kl["kalem_id"], kl["ilan"], kl["belirlenen"], kl["indirim"], kl["net"], kl.get("kdv_oran") or 0)
                         for kl in sonuc["kalemler"] if kl["ilan"] or kl["belirlenen"]])
        _indirim_satirlari_yaz(con, sid, indirimler, _indirim_tabani(sonuc, veri), bool(veri.get("ucretsiz_neden")))
        eski_t = {t["id"]: t for t in s["taksitler"] if not t["iptal"] and t["sira"] < 900}
        kalan_idler = {p["id"] for p in plan if p.get("id") is not None}
        for tid in set(eski_t) - kalan_idler:
            con.execute("DELETE FROM esleme WHERE taksit_id = ?", [tid])
            con.execute("DELETE FROM taksitler WHERE id = ?", [tid])

        def senet_no():
            return f"S{s['donem']}-{kv.sayac(con, 'senet|' + str(sirket_id)):05d}"
        for p in plan:
            arac = p.get("arac") or "havale"
            if p.get("id") is not None:
                t = eski_t[p["id"]]
                sn = (t["senet_no"] or senet_no()) if arac == "senet" else None
                con.execute("UPDATE taksitler SET sira = ?, vade = ?, tutar = ?, arac = ?, senet_no = ? WHERE id = ?",
                            [p["sira"], str(p["vade"])[:10], int(p["tutar"]), arac, sn, p["id"]])
            else:
                con.execute("INSERT INTO taksitler (sozlesme_id, sira, vade, tutar, arac, senet_no) VALUES (?, ?, ?, ?, ?, ?)",
                            [sid, p["sira"], str(p["vade"])[:10], int(p["tutar"]), arac, senet_no() if arac == "senet" else None])
        iptal_hid = yeni_hid = None
        if para:
            eski_cari = veli_carisi(con, sirket_id, s["veli_id"], s["donem"])
            yeni_cari = veli_carisi(con, sirket_id, int(veri["veli_id"]), s["donem"])
            if s["toplam"]:
                con.execute("INSERT INTO hareketler (sirket_id, tarih, tur, tutar, cari_id, cari_tutar, aciklama, belge_no, sozlesme_id, kullanici, zaman) "
                            "VALUES (?, ?, 'tahakkuk_iptal', ?, ?, ?, ?, ?, ?, ?, ?)",
                            [sirket_id, bugun, s["toplam"], eski_cari, -s["toplam"], "Sözleşme değişikliği: önceki tutar kapatıldı",
                             s["no"], sid, k["ad"], kv.simdi()])
                _fis_isaretle(con)
                iptal_hid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            if sonuc["toplam"]:
                con.execute("INSERT INTO hareketler (sirket_id, tarih, tur, tutar, cari_id, cari_tutar, aciklama, belge_no, sozlesme_id, kullanici, zaman, senet_borc) "
                            "VALUES (?, ?, 'tahakkuk', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            [sirket_id, bugun, sonuc["toplam"], yeni_cari, sonuc["toplam"], "Sözleşme değişikliği: yeni tutar",
                             s["no"], sid, k["ad"], kv.simdi(), sum(int(p["tutar"]) for p in plan if (p.get("arac") or "havale") == "senet")])
                _fis_isaretle(con)
                yeni_hid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            _kdv_farkini_yenile(con, k, sid, s["no"], sirket_id, int(veri["veli_id"]), yeni_cari, bugun)
            _artan_tahsilatlari_esle(con, sid)
        eski = {a: s[a] for a in ("no", "veli_id", "sube_id", "sinif", "tarih", "indirimler", "burs_oran", "ucretsiz_neden", "fiyat_notu",
                                   "burs_kurali", "burs_uygulanan", "burs_dusen", "toplam", "kalemler", "taksitler")}
        eski["iptal_hareket"], eski["yeni_hareket"] = iptal_hid, yeni_hid
        con.execute("UPDATE sozlesme_degisiklik SET durum = 'onaylandi', eski = ?, ozet = ?, fark = ?, karar_veren = ?, karar_zaman = ? WHERE id = ?",
                    [json.dumps(eski, ensure_ascii=False, default=str), json.dumps(ozet, ensure_ascii=False), sonuc["toplam"] - s["toplam"],
                     k["ad"], kv.simdi(), did])
        senet_dengesi(con, k, sid, senet_once, bugun, f"{s['no']} – ödeme planı değişikliği")
        _imza_plani_yaz(con, sid)
        kv.gunluk(con, k["ad"], "Sözleşme değişikliği onaylandı", f"sözleşme {s['no']}", kv.tl(s["toplam"]), _gunluk_ozeti(ozet)[:300])
        kayit_kvkk.riza_veli_degisti(con, k["ad"], s["ogrenci_id"], riza_once)
    except BaseException:
        con.execute("ROLLBACK TO soz_degisiklik"); con.execute("RELEASE soz_degisiklik")
        raise
    con.execute("RELEASE soz_degisiklik")
    con.commit()
    return ozet


def _fis_isaretle(con):
    import kayit_aktarim as ka
    ka.fis_isaretle(con, con.execute("SELECT MAX(id) FROM hareketler").fetchone()[0])


def _senet_dondur(con, sid):
    import kayit_aktarim as ka
    for h in con.execute("SELECT * FROM hareketler WHERE sozlesme_id = ? AND tur IN ('tahakkuk', 'tahakkuk_iptal', 'ayrilis') AND senet_borc IS NULL",
                         [sid]).fetchall():
        con.execute("UPDATE hareketler SET senet_borc = ? WHERE id = ?", [ka._ayrilis_senedi(con, h) if h["tur"] == "ayrilis" else ka._senet_borcu(con, h), h["id"]])
    return ka.senet_farki(con, sid)


def senet_dengesi(con, k, sid, once, tarih, aciklama):
    import kayit_aktarim as ka
    import kayit_muhasebe as km
    fark = ka.senet_farki(con, sid) - once
    if not fark:
        return None
    s = con.execute("SELECT s.no, s.veli_id, s.donem, su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.id = ?", [sid]).fetchone()
    a = con.execute("SELECT id, tarih FROM hareketler WHERE sozlesme_id = ? AND tur = 'ayrilis' AND iptal = 0 AND aktarim_id IS NULL "
                    "AND senet_borc IS NOT NULL ORDER BY id DESC LIMIT 1", [sid]).fetchone()
    if a and not kv.ay_kapali_mi(con, s["sirket_id"], a["tarih"]):
        con.execute("UPDATE hareketler SET senet_borc = senet_borc - ? WHERE id = ?", [fark, a["id"]])
        return None
    return km._ekle(con, k, sirket_id=s["sirket_id"], tarih=str(tarih)[:10], tur="senet_aktarim", tutar=abs(fark),
                    cari_id=veli_carisi(con, s["sirket_id"], s["veli_id"], s["donem"]), cari_tutar=0, sozlesme_id=sid, belge_no=s["no"],
                    senet_borc=fark, aciklama=aciklama + (": senetler alacak senetlerine alındı" if fark > 0 else ": geri verilen senetler cariye alındı"))


def _artan_tahsilatlari_esle(con, sid):
    import kayit_muhasebe as km
    sinir = km.mahsup_edilebilir(con, sid, sid)
    if sinir <= 0:
        return 0
    artanlar = con.execute(
        "SELECT h.id, h.tutar - COALESCE((SELECT SUM(e.tutar) FROM esleme e WHERE e.hareket_id = h.id), 0) AS artan FROM hareketler h "
        "LEFT JOIN evraklar ev ON ev.id = h.evrak_id WHERE h.sozlesme_id = ? AND h.tur = 'tahsilat' AND h.iptal = 0 "
        "AND NOT EXISTS (SELECT 1 FROM hareketler x WHERE x.iptal_id = h.id) AND COALESCE(ev.durum, '') NOT IN ('karsiliksiz', 'iade') "
        "ORDER BY h.tarih, h.id", [sid]).fetchall()
    acik = [t for t in km.taksit_durumu(con, sozlesme_id=sid, yalniz_acik=True).itertuples() if t.arac != "senet"]
    bagli, i = 0, 0
    for r in artanlar:
        kalan = min(int(r["artan"]), sinir - bagli)
        while kalan > 0 and i < len(acik):
            t = acik[i]
            pay = min(kalan, int(t.kalan))
            con.execute("INSERT INTO esleme (hareket_id, taksit_id, tutar) VALUES (?, ?, ?) "
                        "ON CONFLICT (hareket_id, taksit_id) DO UPDATE SET tutar = tutar + excluded.tutar", [r["id"], int(t.id), pay])
            acik[i] = t._replace(kalan=int(t.kalan) - pay)
            if acik[i].kalan <= 0:
                i += 1
            kalan -= pay; bagli += pay
    return bagli


def degisiklik_reddet(con, k, did, neden):
    kv.izin_iste(k, "onay")
    d = _degisiklik(con, did)
    s = _sozlesme(con, d["sozlesme_id"])
    kv.sube_izni_iste(con, k, s["sube_id"])
    if d["durum"] != "bekliyor":
        raise Hata("Bu değişiklik önerisi artık beklemede değil.")
    if not (neden or "").strip():
        raise Hata("Geri çevirme nedenini yazın; öneriyi yapan kişi görecek.")
    con.execute("UPDATE sozlesme_degisiklik SET durum = 'reddedildi', red_neden = ?, karar_veren = ?, karar_zaman = ? WHERE id = ?",
                [neden.strip(), k["ad"], kv.simdi(), did])
    kv.gunluk(con, k["ad"], "Sözleşme değişikliği geri çevrildi", f"sözleşme {s['no']}", None, kv.NEDEN_KAYITTA)
    con.commit()


def degisiklik_vazgec(con, k, did):
    kv.izin_iste(k, "kayit_yaz")
    d = _degisiklik(con, did)
    s = _sozlesme(con, d["sozlesme_id"])
    kv.sube_izni_iste(con, k, s["sube_id"])
    if d["durum"] != "bekliyor":
        raise Hata("Bu değişiklik önerisi artık beklemede değil.")
    if d["olusturan"] != k["ad"] and not kv.izin(k, "onay"):
        raise Hata("Öneriden yalnız öneriyi yapan kişi ya da Muhasebe / Yönetici vazgeçebilir.")
    con.execute("UPDATE sozlesme_degisiklik SET durum = 'vazgecildi', karar_veren = ?, karar_zaman = ? WHERE id = ?", [k["ad"], kv.simdi(), did])
    kv.gunluk(con, k["ad"], "Sözleşme değişikliğinden vazgeçildi", f"sözleşme {s['no']}")
    con.commit()


def ogretim_yili(con, donem):
    bas = kv.ayar(con, f"ogretim_bas|{donem}") or f"{donem}-09-08"
    bit = kv.ayar(con, f"ogretim_bit|{donem}") or f"{int(donem) + 1}-06-19"
    return date.fromisoformat(bas), date.fromisoformat(bit)


def ogretim_yili_girildi(con, donem):
    return bool(kv.ayar(con, f"ogretim_bas|{donem}") and kv.ayar(con, f"ogretim_bit|{donem}"))


TESLIMLI_KALEMLER = ("kitap",)


def ayrilis_teslimleri(con, sid):
    r = con.execute("SELECT ayrilis_teslim FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
    try:
        return tuple(json.loads(r[0])) if r and r[0] else ()
    except ValueError:
        return ()


def ayrilis_hesapla(con, sid, tarih, tam_iade=False, teslim_edilen=None):
    s = sozlesme_ozeti(con, sid)
    tarih = tarih if isinstance(tarih, date) else date.fromisoformat(str(tarih)[:10])
    bas, bit = ogretim_yili(con, s["donem"])
    try:
        kayit = date.fromisoformat(str(s.get("tarih") or "")[:10])
    except ValueError:
        kayit = bas
    sayim_bas = min(max(bas, kayit), bit)
    toplam_gun = max(1, (bit - sayim_bas).days + 1)
    gun = 0 if tarih < sayim_bas else min(toplam_gun, (tarih - sayim_bas).days + 1)
    basladi = tarih >= bas
    kesinti = kv.ayar_sayi(con, "iade_kesinti", 10) / 100
    teslim_edilen = ayrilis_teslimleri(con, sid) if teslim_edilen is None else tuple(teslim_edilen)
    kalemler, hak = [], 0
    for kl in s["kalemler"]:
        if tam_iade and not basladi:
            h = 0
        elif kl["kod"] == "egitim":
            h = min(kl["net"], int(round(kl["net"] * kesinti + kl["net"] * gun / toplam_gun)))
        elif kl["kod"] in TESLIMLI_KALEMLER:
            h = kl["net"] if kl["kod"] in teslim_edilen else 0
        else:
            h = int(round(kl["net"] * gun / toplam_gun))
        kalemler.append({"ad": kl["ad"], "net": kl["net"], "hak": h, "kod": kl["kod"]})
        hak += h
    od = odenen_net(con, sid)
    import kayit_aktarim as ka
    yazilan = con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0",
                          [sid]).fetchone()[0]
    kdv_kalan = int(ka.kdv_farki_hedefi(con, sid, ayrilis_tarihi=tarih)) if yazilan else 0
    hakli = hak + kdv_kalan
    return {"kalemler": kalemler, "hak": hak, "kdv_farki": kdv_kalan, "odenen": od, "iade": max(0, od - hakli), "borc": max(0, hakli - od),
            "gun": gun, "toplam_gun": toplam_gun, "basladi": basladi, "bas": bas, "bit": bit, "sayim_bas": sayim_bas, "toplam": s["toplam"]}


def ayrilis_orani(h, hak):
    return min(1.0, int(hak) / h["hak"]) if h["hak"] > 0 else 1.0


def ayrilis_sonucu(con, sid, tarih, h, hak=None):
    import kayit_aktarim as ka
    hak = h["hak"] if hak is None else int(hak)
    kdv = int(ka.kdv_farki_hedefi(con, sid, ayrilis_tarihi=tarih, oran=ayrilis_orani(h, hak))) if h["kdv_farki"] else 0
    return {"hak": hak, "kdv_farki": kdv, "iade": max(0, h["odenen"] - hak - kdv), "borc": max(0, hak + kdv - h["odenen"])}


AYRILIS_BAKIYESI_SIRA = 900
KDV_FARKI_SIRA = 950
KALAN_BORC_SIRA = 960


def _kdv_farkini_yaz(con, k, sid, no, sirket_id, veli_id, tarih):
    import kayit_aktarim as ka
    import kayit_muhasebe as km
    hedef = ka.kdv_farki_hedefi(con, sid)
    yazilan = con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0",
                          [sid]).fetchone()[0]
    fark = hedef - yazilan
    if not fark:
        return 0
    cari = veli_carisi(con, sirket_id, veli_id)
    km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="kdv_farki", tutar=abs(fark), cari_id=cari, cari_tutar=fark,
             sozlesme_id=sid, aciklama=f"{no} – KDV oranı değişikliği farkı" + (" (iade)" if fark < 0 else ""))
    t = con.execute("SELECT id FROM taksitler WHERE sozlesme_id = ? AND sira = ? AND iptal = 0", [sid, KDV_FARKI_SIRA]).fetchone()
    son_vade = con.execute("SELECT MAX(vade) FROM taksitler WHERE sozlesme_id = ? AND iptal = 0 AND sira < ?", [sid, KDV_FARKI_SIRA]).fetchone()[0]
    vade = max(son_vade or tarih, tarih)
    if t:
        con.execute("UPDATE taksitler SET tutar = ?, vade = ? WHERE id = ?", [max(hedef, 0), vade, t["id"]])
    elif hedef > 0:
        con.execute("INSERT INTO taksitler (sozlesme_id, sira, vade, tutar, arac) VALUES (?, ?, ?, ?, 'havale')",
                    [sid, KDV_FARKI_SIRA, vade, hedef])
    _kdv_farki_fazlasini_coz(con, sid)
    _artan_tahsilatlari_esle(con, sid)
    kalan_borc_guncelle(con, sid, vade)
    return fark


def _kdv_farki_fazlasini_coz(con, sid):
    import kayit_muhasebe as km
    for t in con.execute(f"SELECT id, {_TAKSIT_ODENEN_SQL} - tutar AS fazla FROM taksitler WHERE sozlesme_id = ? AND sira = ? AND iptal = 0",
                         [sid, KDV_FARKI_SIRA]).fetchall():
        fazla = int(t["fazla"])
        for e in con.execute("SELECT e.rowid AS r, e.tutar FROM esleme e JOIN hareketler h ON h.id = e.hareket_id WHERE e.taksit_id = ? AND h.iptal = 0 "
                             "AND h.tur = 'tahsilat' ORDER BY h.tarih DESC, h.id DESC", [t["id"]]).fetchall():
            if fazla <= 0:
                break
            pay = min(fazla, int(e["tutar"]))
            con.execute("UPDATE esleme SET tutar = tutar - ? WHERE rowid = ?", [pay, e["r"]])
            con.execute("DELETE FROM esleme WHERE rowid = ? AND tutar <= 0", [e["r"]])
            fazla -= pay
        if fazla <= 0:
            continue
        acik = [[int(x.id), int(x.kalan)] for x in km.taksit_durumu(con, sozlesme_id=sid, yalniz_acik=True).itertuples()
                if x.arac != "senet" and int(x.id) != t["id"]]
        for e in con.execute("SELECT e.rowid AS r, e.hareket_id, e.tutar FROM esleme e JOIN hareketler h ON h.id = e.hareket_id WHERE e.taksit_id = ? "
                             "AND h.iptal = 0 AND h.tur = 'mahsup' ORDER BY h.tarih DESC, h.id DESC", [t["id"]]).fetchall():
            elde = int(e["tutar"])
            for x in acik:
                pay = min(fazla, elde, x[1])
                if pay <= 0:
                    continue
                con.execute("INSERT INTO esleme (hareket_id, taksit_id, tutar) VALUES (?, ?, ?) "
                            "ON CONFLICT (hareket_id, taksit_id) DO UPDATE SET tutar = tutar + excluded.tutar", [e["hareket_id"], x[0], pay])
                x[1] -= pay; elde -= pay; fazla -= pay
            con.execute("UPDATE esleme SET tutar = ? WHERE rowid = ?", [elde, e["r"]])
            con.execute("DELETE FROM esleme WHERE rowid = ? AND tutar <= 0", [e["r"]])
        if fazla > 0:
            con.execute("UPDATE taksitler SET tutar = tutar + ? WHERE id = ?", [fazla, t["id"]])


def _kdv_farkini_yenile(con, k, sid, no, sirket_id, veli_id, yeni_cari, tarih):
    import kayit_muhasebe as km
    for r in con.execute("SELECT cari_id, SUM(cari_tutar) AS t FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0 "
                         "AND cari_id <> ? GROUP BY cari_id HAVING SUM(cari_tutar) <> 0", [sid, yeni_cari]).fetchall():
        for cari_id, t, aciklama in ((r["cari_id"], -r["t"], "önceki velide kapatıldı"), (yeni_cari, r["t"], "yeni veliye yazıldı")):
            km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="kdv_farki", tutar=abs(t), cari_id=cari_id, cari_tutar=t, sozlesme_id=sid,
                     belge_no=no, aciklama=f"{no} – KDV oranı farkı: veli değişti, {aciklama}")
    _kdv_farkini_yaz(con, k, sid, no, sirket_id, veli_id, tarih)


def kdv_farklarini_esitle(con, k, sirket_id=None, tarih=None, commit=True):
    import kayit_aktarim as ka
    import kayit_muhasebe as km
    kv.izin_iste(k, "yonetim_yaz")
    tarih = (tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih)[:10]) if tarih else date.today().isoformat()
    sonuc = []
    q = ("SELECT s.id, s.no, s.veli_id, su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.durum = 'onayli'"
         + (" AND su.sirket_id = ?" if sirket_id else ""))
    for s in con.execute(q, [sirket_id] if sirket_id else []).fetchall():
        fark = _kdv_farkini_yaz(con, k, s["id"], s["no"], s["sirket_id"], s["veli_id"], tarih)
        if fark:
            sonuc.append((s["no"], fark))
    if sonuc:
        kv.gunluk(con, k["ad"], "KDV oranı farkı velilere yansıtıldı", f"{len(sonuc)} sözleşme", None,
                  kv.tl(sum(f for _, f in sonuc)) + " TL")
    if commit:
        con.commit()
    return sonuc


def ayrilis_hak_edilen(con, sid):
    toplam = con.execute("SELECT COALESCE(SUM(net), 0) FROM sozlesme_kalem WHERE sozlesme_id = ?", [sid]).fetchone()[0]
    duzeltme = con.execute("SELECT COALESCE(SUM(tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'ayrilis' AND iptal = 0 "
                           "AND id NOT IN (SELECT iptal_id FROM hareketler WHERE iptal_id IS NOT NULL)", [sid]).fetchone()[0]
    return toplam - duzeltme


def _ayrilis_bakiyesi_ac(con, sid, vade):
    acik = con.execute("SELECT COALESCE(SUM(t.tutar - COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler h ON h.id = e.hareket_id "
                       "WHERE e.taksit_id = t.id AND h.iptal = 0), 0)), 0) FROM taksitler t WHERE t.sozlesme_id = ? AND t.iptal = 0",
                       [sid]).fetchone()[0]
    kdv_farki = con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0",
                            [sid]).fetchone()[0]
    borc = ayrilis_hak_edilen(con, sid) + kdv_farki - odenen(con, sid) - acik
    if borc <= 0:
        return 0
    con.execute("INSERT INTO taksitler (sozlesme_id, sira, vade, tutar, arac) VALUES (?, ?, ?, ?, 'havale')",
                [sid, AYRILIS_BAKIYESI_SIRA, str(vade)[:10], int(borc)])
    return int(borc)


def ayrilis_bakiyesi_guncelle(con, sid):
    s = con.execute("SELECT durum, ayrilis_tarihi FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
    if not s or s["durum"] != "ayrildi":
        return None
    odenen_sql = _TAKSIT_ODENEN_SQL
    _ayrilis_taksitlerini_kapat(con, sid, bakiye_haric=True)
    t = con.execute(f"SELECT id, {odenen_sql} AS odenen FROM taksitler WHERE sozlesme_id = ? AND sira = ? AND iptal = 0 ORDER BY id LIMIT 1",
                    [sid, AYRILIS_BAKIYESI_SIRA]).fetchone()
    acik_diger = con.execute(f"SELECT COALESCE(SUM(tutar - {odenen_sql}), 0) FROM taksitler WHERE sozlesme_id = ? AND iptal = 0 AND sira <> ?",
                             [sid, AYRILIS_BAKIYESI_SIRA]).fetchone()[0]
    import kayit_muhasebe as km
    kalan = max(0, int(km.sozlesme_bakiyesi(con, sid) - acik_diger))
    if t:
        if kalan + int(t["odenen"]) > 0:
            con.execute("UPDATE taksitler SET tutar = ? WHERE id = ?", [kalan + int(t["odenen"]), t["id"]])
        else:
            con.execute("UPDATE taksitler SET iptal = 1 WHERE id = ?", [t["id"]])
    elif kalan > 0:
        con.execute("INSERT INTO taksitler (sozlesme_id, sira, vade, tutar, arac) VALUES (?, ?, ?, ?, 'havale')",
                    [sid, AYRILIS_BAKIYESI_SIRA, str(s["ayrilis_tarihi"] or date.today().isoformat())[:10], kalan])
    return kalan


def kalan_borc_guncelle(con, sid, tarih=None):
    s = con.execute("SELECT durum FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
    if not s:
        return
    if s["durum"] == "ayrildi":
        ayrilis_bakiyesi_guncelle(con, sid)
        return
    if s["durum"] != "onayli":
        return
    import kayit_muhasebe as km
    t = con.execute(f"SELECT id, tutar, {_TAKSIT_ODENEN_SQL} AS odenen FROM taksitler WHERE sozlesme_id = ? AND sira = ? AND iptal = 0 LIMIT 1",
                    [sid, KALAN_BORC_SIRA]).fetchone()
    diger = con.execute(f"SELECT COALESCE(SUM(tutar - {_TAKSIT_ODENEN_SQL}), 0) FROM taksitler WHERE sozlesme_id = ? AND iptal = 0 AND sira <> ?",
                        [sid, KALAN_BORC_SIRA]).fetchone()[0]
    kalan = max(0, int(km.sozlesme_bakiyesi(con, sid) - diger))
    if t:
        yeni = kalan + int(t["odenen"])
        con.execute("UPDATE taksitler SET tutar = ?, iptal = ? WHERE id = ?", [yeni or t["tutar"], 0 if yeni else 1, t["id"]])
    elif kalan > 0:
        con.execute("INSERT INTO taksitler (sozlesme_id, sira, vade, tutar, arac) VALUES (?, ?, ?, ?, 'havale')",
                    [sid, KALAN_BORC_SIRA, str(tarih or date.today().isoformat())[:10], kalan])


_TAKSIT_ODENEN_SQL = ("COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler hh ON hh.id = e.hareket_id WHERE e.taksit_id = taksitler.id "
                      "AND hh.iptal = 0), 0)")


def _ayrilis_taksitlerini_kapat(con, sid, bakiye_haric=False):
    ek, d = (" AND sira <> ?", [sid, AYRILIS_BAKIYESI_SIRA]) if bakiye_haric else ("", [sid])
    con.execute(f"UPDATE taksitler SET iptal = 1 WHERE sozlesme_id = ? AND iptal = 0 AND tutar > 0 AND {_TAKSIT_ODENEN_SQL} <= 0" + ek, d)
    con.execute(f"UPDATE taksitler SET tutar = {_TAKSIT_ODENEN_SQL} WHERE sozlesme_id = ? AND iptal = 0 AND tutar > {_TAKSIT_ODENEN_SQL}" + ek, d)


def ayrilis_kismi_taksitleri_onar(con):
    n = con.execute(f"UPDATE taksitler SET iptal = 0, tutar = {_TAKSIT_ODENEN_SQL} WHERE iptal = 1 AND {_TAKSIT_ODENEN_SQL} > 0 "
                    "AND sozlesme_id IN (SELECT id FROM sozlesmeler WHERE durum = 'ayrildi')").rowcount
    con.commit()
    return n


def ayrilis_bakiyelerini_tamamla(con):
    n = 0
    for r in con.execute("SELECT id, ayrilis_tarihi FROM sozlesmeler WHERE durum = 'ayrildi' AND id NOT IN "
                         "(SELECT sozlesme_id FROM taksitler WHERE sira = ?)", [AYRILIS_BAKIYESI_SIRA]).fetchall():
        n += bool(_ayrilis_bakiyesi_ac(con, r["id"], r["ayrilis_tarihi"] or date.today().isoformat()))
    con.commit()
    return n


def ayrilis_denetle(s, h, hak=None, tam_iade=False):
    if tam_iade and s["sinif"] not in ("8. Sınıf", "9. Sınıf"):
        raise Hata("Tam iade yalnız sınavla öğrenci alan resmî bir okulun 9. sınıfına kayıt yaptıran öğrenciye uygulanır "
                   "(8. ya da 9. sınıf sözleşmesi). Bu sözleşmede normal ayrılış hesabını kullanın.")
    hak = h["hak"] if hak is None else int(hak)
    if hak < 0 or hak > s["toplam"]:
        raise Hata("Hak edilen tutar 0 ile sözleşme tutarı arasında olmalı.")
    if hak > h["hak"]:
        raise Hata(f"Hak edilen tutar Yönetmelik md. 56'ya göre hesaplanan tutarı ({kv.tl(h['hak'])} TL) aşamaz. Kurum daha azını "
                   "(ör. kesintiden vazgeçerek) yazabilir.")
    return hak


def ayrilis_uygula(con, k, sid, tarih, neden, hak=None, tam_iade=False, teslim_edilen=()):
    kv.izin_iste(k, "onay")
    s = sozlesme_ozeti(con, sid)
    if s["durum"] != "onayli":
        raise Hata("Yalnız onaylı sözleşmede ayrılış işlemi yapılır.")
    kv.sube_izni_iste(con, k, s["sube_id"])
    if not (neden or "").strip():
        raise Hata("Ayrılış nedenini yazın.")
    h = ayrilis_hesapla(con, sid, tarih, tam_iade, teslim_edilen)
    hak = ayrilis_denetle(s, h, hak, tam_iade)
    tarih_s = tarih.isoformat() if isinstance(tarih, date) else str(tarih)[:10]
    kv.donem_denetle(con, s["sube"]["sirket_id"], tarih_s, "Ayrılış tarihi")
    import modul
    if tarih_s > (modul.sinama("KAYIT_ILERI_TARIH_SINIRI") or date.today().isoformat()):
        raise Hata("Ayrılış tarihi ileri bir tarih olamaz; ayrılış gerçekleştiği gün işlenir.")
    if s.get("tarih") and tarih_s < str(s["tarih"])[:10]:
        raise Hata(f"Ayrılış tarihi kayıt tarihinden önce olamaz (kayıt tarihi {_tr(s['tarih'])}, ayrılış {_tr(tarih_s)}). Tarihi denetleyin.")
    if not ogretim_yili_girildi(con, s["donem"]):
        raise Hata(f"{kv.donem_etiketi(s['donem'])} öğretim yılının başlangıç ve bitiş günleri girilmemiş (Kayıt ayarları › Parametreler). "
                   "Okunan gün sayısı bu tarihlerle hesaplandığı için ayrılış önce bu tarihler girilerek yapılır.")
    fark = s["toplam"] - hak
    sonuc_ = ayrilis_sonucu(con, sid, tarih, h, hak)
    cari_id = veli_carisi(con, s["sube"]["sirket_id"], s["veli_id"], s["donem"])
    senet_once = _senet_dondur(con, sid)
    if con.execute("UPDATE sozlesmeler SET durum = 'ayrildi', ayrilis_tarihi = ?, ayrilis_neden = ?, ayrilis_teslim = ?, ayrilis_oran = ?, "
                   "surum = surum + 1 WHERE id = ? AND durum = 'onayli'",
                   [tarih_s, neden.strip(), json.dumps(list(teslim_edilen or ())), ayrilis_orani(h, hak), sid]).rowcount != 1:
        raise Hata(DEGISTI)
    if fark:
        con.execute("INSERT INTO hareketler (sirket_id, tarih, tur, tutar, cari_id, cari_tutar, aciklama, belge_no, "
                    "sozlesme_id, kullanici, zaman, senet_borc, iade_satiri) VALUES (?, ?, 'ayrilis', ?, ?, ?, ?, ?, ?, ?, ?, 0, 1)",
                    [s["sube"]["sirket_id"], tarih_s, fark, cari_id, -fark, "Ayrılış: " + neden.strip(), s["no"], sid,
                     k["ad"], kv.simdi()])
        _fis_isaretle(con)
    import kayit_aktarim as ka
    import kayit_muhasebe as km
    yazilan = con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE sozlesme_id = ? AND tur = 'kdv_farki' AND iptal = 0",
                          [sid]).fetchone()[0]
    kdv_duzeltme = ka.kdv_farki_hedefi(con, sid) - yazilan if yazilan else 0
    if kdv_duzeltme:
        km._ekle(con, k, sirket_id=s["sube"]["sirket_id"], tarih=tarih_s, tur="kdv_farki", tutar=abs(kdv_duzeltme), cari_id=cari_id,
                 cari_tutar=kdv_duzeltme, sozlesme_id=sid, belge_no=s["no"],
                 aciklama=f"{s['no']} – KDV oranı farkı: ayrılış ayı ve sonrası geri alındı")
    _ayrilis_taksitlerini_kapat(con, sid)
    _ayrilis_bakiyesi_ac(con, sid, tarih_s)
    ayrilis_bakiyesi_guncelle(con, sid)
    senet_dengesi(con, k, sid, senet_once, tarih_s, f"{s['no']} – ayrılış")
    kv.gunluk(con, k["ad"], "Kayıt silindi (ayrılış)", f"sözleşme {s['no']}", kv.tl(s["toplam"]),
              f"hak edilen {kv.tl(hak)}; {kv.NEDEN_KAYITTA}")
    fb = ka.ayrilis_fatura_bilgisi(con, sid)
    con.commit()
    return {**h, **sonuc_,
            "fatura_ayi": fb["ay"], "fatura_farki": fb["tutar"]}


def sonraki_sinif(sinif):
    try:
        i = SINIFLAR.index(sinif)
    except ValueError:
        return sinif
    return SINIFLAR[min(i + 1, len(SINIFLAR) - 1)]


KISMI_DONEM_NOTU = "Önceki yıl kısmi dönem: artış sınırı önceki yılın ilan edilen yıllık eğitim ücretinden hesaplanmıştır."


def yenileme_tabani(con, onceki_sid):
    r = con.execute("SELECT s.donem, s.tarih, COALESCE(SUM(sk.belirlenen), 0) AS belirlenen, COALESCE(SUM(sk.ilan), 0) AS ilan "
                    "FROM sozlesmeler s LEFT JOIN sozlesme_kalem sk ON sk.sozlesme_id = s.id AND sk.kalem_id IN "
                    "(SELECT id FROM kalemler WHERE kod = 'egitim') WHERE s.id = ?", [onceki_sid]).fetchone()
    if not r or r["donem"] is None:
        return 0, False
    kismi = str(r["tarih"] or "")[:7] > f"{int(r['donem'])}-09" and bool(r["ilan"])
    return (r["ilan"] if kismi else r["belirlenen"]), kismi


def yenileme_listesi(con, donem, sube_idler=None):
    adaylar = yenileme_adaylari(con, donem, sube_idler=sube_idler)
    yeni = int(donem) + 1
    oran = kv.artis_orani(con, "tavan_orani", yeni)
    egitim_id = con.execute("SELECT id FROM kalemler WHERE kod = 'egitim'").fetchone()[0]
    bilgi = {r["id"]: r for r in con.execute(
        "SELECT s.id, s.donem, s.tarih, s.indirimler, s.burs_oran, s.ucretsiz_neden, COALESCE(sk.belirlenen, 0) AS belirlenen, COALESCE(sk.ilan, 0) AS ilan "
        "FROM sozlesmeler s LEFT JOIN sozlesme_kalem sk ON sk.sozlesme_id = s.id AND sk.kalem_id = ? WHERE s.donem = ?", [egitim_id, donem])}
    ilanlar, kademe, sonuc = {}, {}, []
    for a in adaylar:
        s, sinif = bilgi[a["id"]], sonraki_sinif(a["sinif"])
        if (a["sube_id"], sinif) not in ilanlar:
            ilanlar[(a["sube_id"], sinif)] = ilan_oku(con, a["sube_id"], yeni, sinif).get(egitim_id, 0)
        if sinif not in kademe:
            kademe[sinif] = kademe_basi_mi(con, sinif)
        ilan = ilanlar[(a["sube_id"], sinif)]
        kismi = str(s["tarih"] or "")[:7] > f"{int(donem)}-09" and bool(s["ilan"])
        tavan = (int(round((s["ilan"] if kismi else s["belirlenen"]) * (1 + float(str(oran).replace(",", ".")) / 100)))
                 if oran not in (None, "") and s["belirlenen"] and not kademe[sinif] else None)
        ind = [i.get("ad") or INDIRIM_TURLERI.get(i.get("tur"), "") for i in json.loads(s["indirimler"] or "[]")]
        if s["burs_oran"]:
            ind.append(f"burs %{float(s['burs_oran']):g}".replace(".", ","))
        if s["ucretsiz_neden"]:
            ind.append("ücretsiz okuma")
        sonuc.append((a, {"sinif": sinif, "ilan_egitim": ilan, "onceki_egitim": s["belirlenen"], "tavan": tavan,
                          "oneri": min(ilan, tavan) if tavan and ilan else (ilan or tavan or 0), "onceki_indirimler": [x for x in ind if x]}))
    return sonuc


def yenileme_onerisi(con, onceki_sid):
    s = sozlesme_ozeti(con, onceki_sid)
    yeni_donem, sinif = s["donem"] + 1, sonraki_sinif(s["sinif"])
    ilan = ilan_oku(con, s["sube_id"], yeni_donem, sinif)
    egitim_id = con.execute("SELECT id FROM kalemler WHERE kod = 'egitim'").fetchone()[0]
    onceki = next((kl["belirlenen"] for kl in s["kalemler"] if kl["kod"] == "egitim"), 0)
    taban, kismi = yenileme_tabani(con, onceki_sid)
    oran = kv.artis_orani(con, "tavan_orani", yeni_donem)
    tavan = (int(round(taban * (1 + float(str(oran).replace(",", ".")) / 100))) if oran not in (None, "") and onceki
             and not kademe_basi_mi(con, sinif) else None)
    ilan_egitim = ilan.get(egitim_id, 0)
    oneri = min(ilan_egitim, tavan) if tavan and ilan_egitim else (ilan_egitim or tavan or 0)
    onceki_indirimler = [i.get("ad") or INDIRIM_TURLERI.get(i.get("tur"), "") for i in s["indirimler"]]
    if s.get("burs_oran"):
        onceki_indirimler.append(f"burs %{float(s['burs_oran']):g}".replace(".", ","))
    if s.get("ucretsiz_neden"):
        onceki_indirimler.append("ücretsiz okuma")
    return {"donem": yeni_donem, "sinif": sinif, "ilan": ilan, "ilan_egitim": ilan_egitim, "onceki_egitim": onceki,
            "tavan_orani": oran, "tavan": tavan, "oneri": oneri, "onceki_indirimler": [x for x in onceki_indirimler if x],
            "tavan_tabani": taban, "kismi_donem": kismi, "hizmetler": alinan_hizmetler(con, onceki_sid),
            "burs_oran": float(s.get("burs_oran") or 0), "ucretsiz_neden": s.get("ucretsiz_neden"),
            "ogrenci_id": s["ogrenci_id"], "veli_id": s["veli_id"], "sube_id": s["sube_id"]}


def alinan_hizmetler(con, sid):
    return {r[0] for r in con.execute("SELECT kalem_id FROM sozlesme_kalem WHERE sozlesme_id = ? AND belirlenen > 0", [sid])}


def devam_onerisi(con, ogrenci_id, donem, sinif, ilan_egitim):
    onceki = onceki_sozlesme(con, ogrenci_id, donem)
    if not onceki:
        return None
    eg = con.execute("SELECT COALESCE(SUM(sk.belirlenen), 0) FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id "
                     "WHERE sk.sozlesme_id = ? AND k.kod = 'egitim'", [onceki]).fetchone()[0]
    oran, tavan = kv.artis_orani(con, "tavan_orani", donem), None
    taban, kismi = yenileme_tabani(con, onceki)
    if oran not in (None, "") and eg and not kademe_basi_mi(con, sinif):
        try:
            tavan = int(round(taban * (1 + float(str(oran).replace(",", ".").replace("%", "")) / 100)))
        except ValueError:
            tavan = None
    ilan_egitim = int(ilan_egitim or 0)
    b = con.execute("SELECT burs_oran, ucretsiz_neden FROM sozlesmeler WHERE id = ?", [onceki]).fetchone()
    return {"hizmetler": alinan_hizmetler(con, onceki), "burs_oran": float(b["burs_oran"] or 0), "ucretsiz_neden": b["ucretsiz_neden"],
            "onceki_id": onceki, "onceki_egitim": eg, "tavan_orani": oran, "tavan": tavan, "tavan_tabani": taban, "kismi_donem": kismi,
            "oneri": min(ilan_egitim, tavan) if tavan and ilan_egitim else (ilan_egitim or tavan or 0)}


def _yenileme_hesabi(con, oid, tasi=True):
    kalem = {r["id"]: r for r in con.execute("SELECT id, kod, ad, kdv_oran FROM kalemler WHERE aktif = 1")}
    tanim = {r["id"]: r for r in con.execute("SELECT id, ad, tur, oran, cesit FROM indirim_kalemleri WHERE aktif = 1")}
    y, kl = yenileme_onerisi(con, int(oid)), []
    for kid_, tutar in y["ilan"].items():
        if kid_ not in kalem or (kalem[kid_]["kod"] != "egitim" and kid_ not in y["hizmetler"]):
            continue
        bel = y["oneri"] if kalem[kid_]["kod"] == "egitim" and y["oneri"] else tutar
        kl.append({"kalem_id": kid_, "kod": kalem[kid_]["kod"], "ilan": tutar, "belirlenen": bel, "kdv_oran": kalem[kid_]["kdv_oran"]})
    onceki = sozlesme_ozeti(con, int(oid))
    ind = [{"kalem_id": i["kalem_id"]} for i in onceki["indirimler"] + onceki["burs_dusen"] if i.get("kalem_id") in tanim] if tasi else []
    burs, ucretsiz = (y["burs_oran"], y["ucretsiz_neden"]) if tasi else (0.0, None)
    dolu = [{**i, **{a: tanim[i["kalem_id"]][a] for a in ("ad", "tur", "oran", "cesit")}} for i in ind]
    return {"y": y, "kalem": kalem, "kalemler": kl, "indirimler": ind, "dolu": dolu, "burs": burs, "ucretsiz": ucretsiz,
            "h": hesapla(kl, dolu, burs, bool(ucretsiz))}


def yenileme_burs_farki(con, onceki_idler):
    sonuc = []
    for oid in onceki_idler:
        if not con.execute("SELECT 1 FROM sozlesmeler WHERE id = ? AND burs_oran > 0 AND COALESCE(ucretsiz_neden, '') = ''", [int(oid)]).fetchone():
            continue
        a = _yenileme_hesabi(con, oid)
        sonuc.append({"id": int(oid), "burs": a["burs"], "yeni": None if a["h"]["cesit_bos"] else a["h"]["toplam"], "not": a["h"]["burs_notu"], "cesit_bos": [i["ad"] for i in a["h"]["cesit_bos"]],
                      "onceki": hesapla(a["kalemler"], a["dolu"], a["burs"], burs_kurali=BURS_ONCEKI)["toplam"]})
    return sonuc


def toplu_yenileme(con, k, onceki_idler, sablon):
    kv.izin_iste(k, "kayit_yaz")
    sonuc = {"acilan": [], "hatalar": [], "burslu": 0, "ilansiz": []}
    for oid in onceki_idler:
        try:
            if con.execute("SELECT sinif FROM sozlesmeler WHERE id = ?", [int(oid)]).fetchone()[0] == SINIFLAR[-1]:
                raise Hata(f"{SINIFLAR[-1]} öğrencisi mezun olur; gelecek dönem için yenileme açılmaz.")
            a = _yenileme_hesabi(con, oid, sablon.get("indirim_tasi", True))
            y, kalem, kl, ind, burs, ucretsiz = a["y"], a["kalem"], a["kalemler"], a["indirimler"], a["burs"], a["ucretsiz"]
            if not y["ilan"]:
                raise Hata(f"{kv.donem_etiketi(y['donem'])} {y['sinif']} için ilan edilen ücret girilmemiş.")
            if y["onceki_egitim"] and not y["ilan_egitim"]:
                raise Hata(f"{kv.donem_etiketi(y['donem'])} {y['sinif']} için eğitim ücreti ilan edilmemiş (Kayıt ayarları › Ücretler).")
            toplam = a["h"]["toplam"]
            pesinat = int(round(toplam * float(sablon.get("pesinat_oran") or 0) / 100))
            n = int(sablon.get("taksit_sayisi") or 0)
            if not n or pesinat >= toplam:
                pesinat, n = toplam, 0
            plan = odeme_plani(toplam, pesinat, n, sablon.get("ilk_vade"), sablon.get("arac") or "havale",
                               sablon.get("pesinat_arac") or "havale", sablon.get("tarih")) if toplam else []
            egitim = next((x for x in kl if x["kod"] == "egitim"), None)
            notu = ("Devam eden öğrenci: eğitim ücreti, önceki yılın ücretine uygulanan artış sınırına göre belirlenmiştir."
                    if egitim and egitim["belirlenen"] != egitim["ilan"] else None)
            if y["kismi_donem"] and y["tavan"]:
                notu = ((notu + " ") if notu else "Devam eden öğrenci. ") + KISMI_DONEM_NOTU
            yeni = sozlesme_kaydet(con, k, {"ogrenci_id": y["ogrenci_id"], "veli_id": y["veli_id"], "sube_id": y["sube_id"],
                                             "donem": y["donem"], "sinif": y["sinif"], "tarih": str(sablon.get("tarih") or date.today())[:10],
                                             "kalemler": kl, "indirimler": ind, "fiyat_notu": notu, "plan": plan,
                                             "burs_oran": burs, "ucretsiz_neden": ucretsiz,
                                             "tavan_ucret": y["tavan"], "onceki_id": int(oid)})
            sonuc["acilan"].append((int(oid), yeni))
            sonuc["burslu"] += 1 if ucretsiz or (burs and sozlesme_ozeti(con, yeni)["burs_asim"]) else 0
            eksik = [kalem[i]["ad"] for i in sorted(y["hizmetler"]) if i in kalem and i not in y["ilan"]]
            if eksik:
                sonuc["ilansiz"].append((int(oid), eksik))
        except (Hata, ValueError) as e:
            sonuc["hatalar"].append((int(oid), str(e)))
    return sonuc


def yenileme_adaylari(con, donem, sube_id=None, sube_idler=None):
    k, d = "s.donem = ? AND s.durum = 'onayli' AND s.sinif <> ?", [donem, SINIFLAR[-1]]
    if sube_id:
        k += " AND s.sube_id = ?"; d.append(sube_id)
    if sube_idler is not None:
        k += f" AND s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"; d += list(sube_idler)
    return con.execute(
        f"SELECT s.id, s.no, s.sinif, s.sube_id, o.ad AS ogrenci, v.ad AS veli FROM sozlesmeler s "
        f"JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id WHERE {k} AND NOT EXISTS "
        f"(SELECT 1 FROM sozlesmeler y WHERE y.ogrenci_id = s.ogrenci_id AND y.donem = s.donem + 1 AND y.durum <> 'iptal') "
        f"ORDER BY s.sinif, o.ad", d).fetchall()
