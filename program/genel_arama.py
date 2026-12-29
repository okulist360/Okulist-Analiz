# Tüm hakları Dijital Eğitim'e aittir.
import pandas as pd

import kayit_vt as kv

BOLUM_IZNI = {"senet": ("tahsilat", ("tutar_gor", "kayit_muhasebe_yaz")), "urun": ("stok", ("stok_gor",))}
SINIR = 200


def gorulen_bolumler(kullanici):
    return {b for b, (_, izinler) in BOLUM_IZNI.items() if any(kv.izin(kullanici, i) for i in izinler)}


def _buyuk(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def _hazirla(con):
    con.create_function("TRB", 1, _buyuk, deterministic=True)


def _sube_kosulu(sutun, sube_idler):
    if sube_idler is None:
        return "", []
    return f" AND {sutun} IN ({','.join('?' * len(sube_idler)) or 'NULL'})", list(sube_idler)


def ara(con, q, bolumler, sube_idler=None, sinir=SINIR):
    q = (q or "").strip()
    sonuc = {}
    if len(q) < 2:
        return {b: pd.DataFrame() for b in bolumler}
    _hazirla(con)
    desen = f"%{_buyuk(q)}%"
    import arayuz
    ta = list(arayuz.tutar_araligi(q) or (1, 0))
    if "senet" in bolumler:
        sk, sd = _sube_kosulu("s.sube_id", sube_idler)
        sonuc["senet"] = pd.read_sql_query(
            "SELECT t.id, su.sirket_id, sr.ad AS sirket, t.senet_no AS no, v.ad AS veli, o.ad AS ogrenci, s.no AS sozlesme, t.vade, t.tutar "
            "FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id JOIN veliler v ON v.id = s.veli_id "
            "JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN subeler su ON su.id = s.sube_id JOIN sirketler sr ON sr.id = su.sirket_id WHERE t.arac = 'senet' AND s.durum <> 'iptal' "
            "AND (TRB(t.senet_no) LIKE ? OR TRB(v.ad) LIKE ? OR t.tutar BETWEEN ? AND ?)" + sk +
            f" ORDER BY t.vade DESC LIMIT {int(sinir)}", con, params=[desen, desen, *ta] + sd)
    if "urun" in bolumler:
        sonuc["urun"] = pd.read_sql_query(
            "SELECT u.id, u.ad, COALESCE(u.kategori, '') AS kategori, u.beden, u.stok, u.fiyat, u.aktif, sr.ad AS sirket, sr.id AS sirket_id "
            "FROM st_urunler u JOIN sirketler sr ON sr.id = u.sirket_id "
            "WHERE TRB(u.ad) LIKE ? OR TRB(u.kategori) LIKE ? OR CAST(u.id AS TEXT) = ? "
            f"ORDER BY u.aktif DESC, u.ad LIMIT {int(sinir)}", con, params=[desen, desen, q])
    return sonuc
