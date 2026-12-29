# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date, timedelta

import kayit_vt as kv


def _dene(fonk, varsayilan=None):
    try:
        return fonk()
    except Exception:
        return varsayilan


def veli_iade_isi(con, sirket_id, bugun=None, sube_idler=None):
    bugun = bugun or date.today()

    def _iadeler():
        gun, n, gec = int(kv.ayar_sayi(con, "iade_gun", 30)), 0, 0
        for r in con.execute("SELECT s.sube_id, s.ayrilis_tarihi, s.veli_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? "
                             "AND s.durum = 'ayrildi' AND s.ayrilis_tarihi IS NOT NULL", [sirket_id]).fetchall():
            if sube_idler is not None and r["sube_id"] not in sube_idler:
                continue
            c = con.execute("SELECT id FROM cariler WHERE sirket_id = ? AND veli_id = ?", [sirket_id, r["veli_id"]]).fetchone()
            if c and con.execute("SELECT COALESCE(SUM(cari_tutar), 0) FROM hareketler WHERE cari_id = ? AND iptal = 0", [c[0]]).fetchone()[0] < 0:
                n += 1
                gec += (date.fromisoformat(r["ayrilis_tarihi"]) + timedelta(days=gun)) < bugun
        return n, gec
    n_i, gec_i = _dene(_iadeler, (0, 0))
    if not n_i:
        return None
    return {"metin": f"Veliye iade bekleyen **{n_i}** ayrılış" + (f" – :red[**{gec_i}** tanesinin süresi geçti]" if gec_i else ""),
            "sayfa": "tahsilat", "sekme": "İade", "durum": {}, "gecikti": bool(gec_i)}


