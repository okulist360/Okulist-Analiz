# Tüm hakları Dijital Eğitim'e aittir.
import sqlite3
from datetime import datetime

import kayit_vt as kv
import veritabani as vt

ONAY_YAZISI = "DENEME VERİLERİNİ SİL"
KORUNAN_HAREKET = ("ym_fis",)
HAREKETE_BAGLI = ("hareket_fis", "aktarilan_fis")
SILINEN = (
    "sv_atama", "sv_maliyet", "yk_yoklama", "yk_sinif_ogrenci",
    "esleme", "mutabakat", "fatura_listesi", "kapali_ay_tahakkuk", "kapali_ay_kodlari", "kapali_ay_butce", "kapali_ay_fis", "sozlesme_indirim", "sozlesme_kalem", "taksitler",
    "sozlesme_degisiklik", "belgeler", "rizalar", "gorusmeler", "kvkk_basvurular",
    "at_gorusme_sozlesme", "at_gorusmeler", "yt_durum",
    "gider_belge_gorsel", "gider_belge_fis", "gider_belge_kalemleri", "gider_belgeleri",
    "st_teslim_imza", "st_kitap_onay_kalem", "st_kitap_onay", "st_odeme", "st_satis_katman", "st_satis_kalem", "st_satislar", "st_katman", "st_hareket",
    "st_fatura_atla",
    "acilis_fis_satirlari", "acilis_fisleri",
    "evraklar", "hareketler", "sozlesmeler", "ogrenciler", "cari_kod_eslemeleri", "cari_donem_kodlari", "cariler", "veliler",
    "aktarimlar", "sayaclar",
)
SAYIM = (("ogrenciler", "öğrenci"), ("veliler", "veli"), ("sozlesmeler", "sözleşme"), ("hareketler WHERE tur <> 'ym_fis'", "kasa / banka / cari hareketi"),
         ("cariler", "cari kartı"), ("evraklar", "çek / senet"), ("gider_belgeleri", "gider belgesi"), ("st_satislar", "ürün satışı"),
         ("acilis_fisleri", "açılış fişi"), ("gorusmeler", "görüşme"), ("at_gorusmeler", "ödeme görüşmesi"),
         ("yt_durum", "kayıt yenileme durumu"), ("sv_atama", "servis ataması"), ("yk_yoklama", "yoklama kaydı"))


class Engel(Exception):
    pass


def ozet(con):
    return [(ad, n) for t, ad in SAYIM if (n := con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])]


def engeller(con):
    e = []
    n = con.execute("SELECT COUNT(*) FROM kapali_aylar").fetchone()[0]
    gecmis = con.execute("SELECT COUNT(*) FROM gunluk WHERE islem = 'Ay kapatıldı'").fetchone()[0]
    if n:
        e.append(f"{n} ay kapatılmış. Ay kapatılmışsa kayıtlar gerçek kullanım sayılır; deneme verisi temizlenemez.")
    elif gecmis:
        e.append(f"Daha önce {gecmis} kez ay kapatılmış (kilidi sonradan açılmış olsa bile). Ay kapatılmışsa kayıtlar gerçek kullanım sayılır; "
                 "deneme verisi temizlenemez.")
    for tur, ad in (("luca", "Luca'ya fiş"), ("fatura", "e-fatura entegratörüne fatura listesi")):
        n = con.execute("SELECT COUNT(*) FROM aktarimlar WHERE tur = ? AND COALESCE(geri_alindi, 0) = 0", [tur]).fetchone()[0]
        if n:
            e.append(f"{ad} aktarımı yapılmış ({n} kez). Aktarılmış kayıtlar gerçek kullanım sayılır; deneme verisi temizlenemez.")
    return e


def temizle(con, k, onay):
    kv.izin_iste(k, "yonetim_yaz")
    if kv.sube_kisiti(con, k) is not None:
        raise Engel("Deneme verilerini yalnız bütün şubeleri gören Yönetici temizleyebilir.")
    if " ".join(str(onay or "").split()).replace("i", "İ").replace("ı", "I").upper() != ONAY_YAZISI:
        raise Engel(f"Onay için kutuya “{ONAY_YAZISI}” yazın.")
    e = engeller(con)
    if e:
        raise Engel(" ".join(e))
    silinen = ozet(con)
    if con.in_transaction:
        con.commit()
    onceki = vt.VERI_KLASORU / f"deneme_temizleme_oncesi_{datetime.now():%Y%m%d_%H%M%S}.db"
    h = sqlite3.connect(onceki)
    try:
        con.backup(h)
    finally:
        h.close()
    belgeler = [r[0] for r in con.execute("SELECT dosya FROM belgeler WHERE dosya IS NOT NULL AND dosya <> ''")]
    con.execute("BEGIN IMMEDIATE")
    try:
        e = engeller(con)
        if e:
            raise Engel(" ".join(e))
        con.execute("PRAGMA defer_foreign_keys = ON")
        kosul = f"tur NOT IN ({', '.join('?' for _ in KORUNAN_HAREKET)})"
        for t in HAREKETE_BAGLI:
            con.execute(f"DELETE FROM {t} WHERE hareket_id IN (SELECT id FROM hareketler WHERE {kosul})", list(KORUNAN_HAREKET))
        for t in SILINEN:
            if t == "hareketler":
                con.execute(f"DELETE FROM hareketler WHERE {kosul}", list(KORUNAN_HAREKET))
            else:
                con.execute(f"DELETE FROM {t}")
        _baglari_kes(con)
        con.execute(f"DELETE FROM sqlite_sequence WHERE name IN ({', '.join('?' for _ in SILINEN)})", list(SILINEN))
        con.execute("UPDATE st_urunler SET stok = 0, stok_deger = 0")
        con.execute("DELETE FROM ayar WHERE anahtar LIKE 'stok_gider_gecis|%' OR anahtar = 'kapali_fis_onceki'")
        kv.gunluk(con, k["ad"], "Deneme verileri temizlendi", None, None,
                  "; ".join(f"{n} {ad}" for ad, n in silinen)[:300] + f" · önceki veri: {onceki.name}")
        con.commit()
    except BaseException:
        con.rollback()
        raise
    _belge_dosyalarini_sil(con, belgeler)
    return {"onceki": onceki, "silinen": silinen}


def _baglari_kes(con):
    con.execute("UPDATE kr_taksitler SET durum = 'bekliyor', odeme_tarihi = NULL, belge_id = NULL, fatura_uuid = NULL, fatura_no = NULL, fatura_hesap = NULL, "
                "fatura_birim = NULL, mahsup_id = NULL WHERE durum = 'odendi' OR belge_id IS NOT NULL")
    con.execute("DELETE FROM kr_aktarma")
    con.execute("UPDATE sa_talepler SET durum = 'siparis', eslesen_tur = NULL, eslesen_ref = NULL, eslesen_no = NULL, eslesen_tutar = NULL, "
                "kapatan = NULL, kapanis_zaman = NULL WHERE eslesen_tur = 'gider'")
    con.execute("UPDATE zm_zimmet SET kiymet = 'g:0:' || id WHERE kiymet LIKE 'g:%'")
    import zimmet
    for zid, ad in con.execute("SELECT id, kisi_ad FROM zm_zimmet WHERE kisi_tur = 'personel'").fetchall():
        con.execute("UPDATE zm_zimmet SET kisi_tur = 'elle', kisi_ref = ? WHERE id = ?", [zimmet._elle_anahtar(ad), zid])


def _belge_dosyalarini_sil(con, dosyalar):
    kokler = [vt.VERI_KLASORU / "belgeler"]
    try:
        import kayit_yedek as ky
        kokler.append(ky.klasor(con) / "belgeler")
    except Exception:
        pass
    for d in dosyalar:
        for kok in kokler:
            try:
                p = (kok / d).resolve()
                if kok.resolve() in p.parents:
                    p.unlink(missing_ok=True)
            except OSError:
                pass
