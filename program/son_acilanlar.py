# Tüm hakları Dijital Eğitim'e aittir.
import json

import kayit_vt as kv

EN_COK = 10
TURLER = ("ogrenci", "sozlesme", "cari")
SIMGE = {"ogrenci": "🎓", "sozlesme": "📄", "cari": "📒"}


def _anahtar(k):
    return f"son_acilan|{(k or {}).get('ad') or ''}"


def liste_ham(con, k):
    if not (k or {}).get("ad"):
        return []
    try:
        v = json.loads(kv.ayar(con, _anahtar(k)) or "[]")
    except (ValueError, TypeError):
        return []
    return [(t, int(i)) for t, i in v if t in TURLER and str(i).lstrip("-").isdigit()][:EN_COK]


def ekle(con, k, tur, kimlik):
    if tur not in TURLER or not (k or {}).get("ad") or kimlik is None:
        return False
    try:
        eski = liste_ham(con, k)
        yeni = [(tur, int(kimlik))] + [x for x in eski if x != (tur, int(kimlik))]
        yeni = yeni[:EN_COK]
        if yeni == eski:
            return False
        kv.ayar_yaz(con, _anahtar(k), json.dumps(yeni))
        return True
    except Exception:
        return False


def gorunenler(con, k, kisit, gidilebilir):
    sonuc = []
    kayit_ok, cari_ok = gidilebilir("kayit"), gidilebilir("cari")
    kisit_ = None if kisit is None else set(kisit)
    sirketler = None
    if kisit_ is not None and kisit_:
        sirketler = {r[0] for r in con.execute(f"SELECT DISTINCT sirket_id FROM subeler WHERE id IN ({','.join('?' * len(kisit_))})",
                                               list(kisit_))}
    elif kisit_ is not None:
        sirketler = set()
    for tur, i in liste_ham(con, k):
        if tur == "ogrenci" and kayit_ok:
            r = con.execute("SELECT ad FROM ogrenciler WHERE id = ?", [i]).fetchone()
            if not r:
                continue
            if kisit_ is not None:
                sb = {x[0] for x in con.execute("SELECT sube_id FROM sozlesmeler WHERE ogrenci_id = ?", [i])}
                if sb and not (sb & kisit_):
                    continue
            sonuc.append({"tur": tur, "id": i, "etiket": r[0]})
        elif tur == "sozlesme" and kayit_ok:
            r = con.execute("SELECT s.no, s.sube_id, o.ad FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE s.id = ?",
                            [i]).fetchone()
            if not r or (kisit_ is not None and r[1] not in kisit_):
                continue
            sonuc.append({"tur": tur, "id": i, "etiket": f"{r[0] or 'taslak'} · {r[2]}"})
        elif tur == "cari" and cari_ok:
            r = con.execute("SELECT ad, sirket_id FROM cariler WHERE id = ?", [i]).fetchone()
            if not r or (sirketler is not None and r[1] not in sirketler):
                continue
            sonuc.append({"tur": tur, "id": i, "etiket": r[0], "sirket_id": r[1]})
    return sonuc
