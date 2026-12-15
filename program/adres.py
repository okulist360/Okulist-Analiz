"""Adres listesi: il → ilçe → mahalle / köy ve posta kodu (istek 27.11.2026: öğrenci kaydında adresler her yerde tam
doğru olsun). Veri programın içindedir (sablon\\adres_veri.json; kaynak TürkiyeAPI – TÜİK MEDAS ve PTT posta kodları, MIT lisansı;
araclar\\adres_veri_uret.py ile üretilir). Program internete bağlanmaz.

Adres metni tek alanda saklanır (sözleşme, senet, fatura listesi ve aktarımlar aynen kullanır), biçim:
    "<Mahalle / Köy> <cadde, sokak, no, daire> <posta kodu> <İlçe>/<İl>"
Ekrandaki seçici (kayit_sayfalar.adres_girisi) bu metni üretir; kayıtlı metinden il / ilçe / mahalle geri okunur (coz)."""
import json
import re
from functools import lru_cache
from pathlib import Path

VERI = Path(__file__).parent / "sablon" / "adres_veri.json"


@lru_cache(maxsize=1)
def _veri():
    try:
        return json.loads(VERI.read_text(encoding="utf-8"))["iller"]
    except (OSError, ValueError, KeyError):
        return {}


def iller():
    return list(_veri())


def ilceler(il):
    return list(_veri().get(il or "", {}))


def yerler(il, ilce):
    """[(mahalle / köy adı, posta kodu), ...]"""
    return [tuple(x) for x in _veri().get(il or "", {}).get(ilce or "", [])]


def posta_kodu(il, ilce, yer):
    return next((pk for ad, pk in yerler(il, ilce) if ad == yer), "")


def birlestir(il, ilce, yer, acik):
    """Seçimlerden adres metni. Eksik seçimde boş döner (çağıran uyarır)."""
    acik = " ".join((acik or "").split())
    if not (il and ilce and yer and acik):
        return ""
    pk = posta_kodu(il, ilce, yer)
    return f"{yer} {acik} {(pk + ' ') if pk else ''}{ilce}/{il}"


def eksik(il, ilce, yer, acik):
    """Kısmen doldurulmuş adreste eksik parçaların adları (hepsi boşsa [] – adres girilmemiş sayılır)."""
    parca = {"il": il, "ilçe": ilce, "mahalle / köy": yer, "cadde, sokak ve kapı numarası": " ".join((acik or "").split())}
    if not any(parca.values()):
        return []
    return [ad for ad, v in parca.items() if not v]


def coz(metin):
    """Kayıtlı adres metninden (il, ilçe, mahalle / köy, açık adres). Programın biçiminde değilse (None, None, None, metin)."""
    m = " ".join((metin or "").split())
    if "/" not in m:
        return None, None, None, metin or ""
    sol, il = m.rsplit("/", 1)
    il = il.strip()
    if il not in _veri():
        return None, None, None, metin or ""
    ilce = next((i for i in sorted(_veri()[il], key=len, reverse=True) if sol.endswith(i) and (len(sol) == len(i) or sol[-len(i) - 1] == " ")), None)
    if not ilce:
        return None, None, None, metin or ""
    bas = re.sub(r"\s*\d{5}$", "", sol[: -len(ilce)].strip())
    # listede adı çift boşluklu yazılmış mahalleler var (ör. “İncili  Çeşme Mah.”); metin tek boşluğa indirildiği için karşılaştırma
    # da tek boşluklu yapılır, dönen ad listedeki hâlidir (seçici onu arar) – son inceleme 28.11.2026
    tek = lambda s: " ".join(s.split())
    yer = next((ad for ad, _ in sorted(yerler(il, ilce), key=lambda x: -len(tek(x[0]))) if bas == tek(ad) or bas.startswith(tek(ad) + " ")), None)
    if not yer:
        return il, ilce, None, bas
    return il, ilce, yer, bas[len(tek(yer)):].strip()


def gecerli(metin):
    """Adres programın biçiminde ve il / ilçe / mahalle listede mi?"""
    il, ilce, yer, acik = coz(metin)
    return bool(il and ilce and yer and acik)
