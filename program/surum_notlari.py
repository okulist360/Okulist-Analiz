"""Sürüm notları (istek 02.12.2026): her güncellemede nelerin eklendiği, değiştiği ve kaldırıldığı, güncelleme kurulduktan
sonraki ilk 3 açılışta ana sayfada bilgi olarak görünür. Kaynak `sablon/surum_notlari.json` (sürüm → {tarih, eklenen, degisen,
kaldirilan}); güncelleme paketiyle birlikte gelir. Sayım `ayar` tablosunda sürüm ve kullanıcı başınadır (girişsiz kipte tek sayaç);
bir oturum (program penceresi / tarayıcı sekmesi) bir açılış sayılır. Notta kişisel ya da kuruma özel bilgi yazılmaz.
Tüm hakları Dijital Eğitim'e aittir."""
import json
from pathlib import Path

import veritabani as vt

NOT_DOSYASI = Path(__file__).resolve().parent / "sablon" / "surum_notlari.json"
GOSTERIM = 3
BOLUMLER = (("eklenen", "Eklenenler"), ("degisen", "Değişenler"), ("kaldirilan", "Kaldırılanlar"))


def _yalin(surum):
    """'V.1.1' / 'v1.1' / '1.1' → '1.1'."""
    s = str(surum or "").strip()
    if s[:1] in "vV":
        s = s[1:].lstrip(".")
    return s


def notlar(dosya=None):
    """{sürüm: {tarih, eklenen [..], degisen [..], kaldirilan [..]}}; dosya yoksa ya da bozuksa {} (program açılışı engellenmez)."""
    try:
        veri = json.loads(Path(dosya or NOT_DOSYASI).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(veri, dict):
        return {}
    sonuc = {}
    for s, n in veri.items():
        if not isinstance(n, dict):
            continue
        temiz = {k: [str(x).strip() for x in (n.get(k) or []) if str(x).strip()] for k, _ in BOLUMLER}
        if any(temiz.values()):
            sonuc[_yalin(s)] = {"tarih": str(n.get("tarih") or ""), **temiz}
    return sonuc


def yayin_tarihi(dosya=None):
    """Sürüm notlarındaki en yeni yayın tarihi (date) ya da None. Bilgisayar saatinin bariz yanlışlığını anlamak için (13.12.2026).
    Maddesiz sürümün (Okulist V.1.0 – yeni ürün, karar 14.12.2026: kutu görünmesin) tarihi de sayılır."""
    from datetime import date
    try:
        veri = json.loads(Path(dosya or NOT_DOSYASI).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    tarihler = []
    for n in (veri.values() if isinstance(veri, dict) else []):
        try:
            tarihler.append(date.fromisoformat(str(n.get("tarih") or "")[:10]))
        except (AttributeError, ValueError):
            pass
    return max(tarihler) if tarihler else None


def _anahtar(surum, kullanici):
    return f"surum_notu|{_yalin(surum)}|{kullanici or '*'}"


def gosterilecek(con, surum, kullanici=None, dosya=None):
    """Bu sürümün notu ve kaçıncı gösterim olduğu: (not, sayı) ya da None (not yok ya da 3 kez gösterildi)."""
    n = notlar(dosya).get(_yalin(surum))
    if not n:
        return None
    try:
        sayi = int(vt.ayar_oku(con, _anahtar(surum, kullanici), "0") or 0)
    except (TypeError, ValueError):
        sayi = 0
    return (n, sayi) if sayi < GOSTERIM else None


def say(con, surum, kullanici=None):
    """Bir açılış daha sayılır."""
    try:
        sayi = int(vt.ayar_oku(con, _anahtar(surum, kullanici), "0") or 0)
    except (TypeError, ValueError):
        sayi = 0
    vt.ayar_yaz(con, _anahtar(surum, kullanici), str(sayi + 1))
    con.commit()


def kapat(con, surum, kullanici=None):
    """“Bir daha gösterme”: sayaç doldurulur."""
    vt.ayar_yaz(con, _anahtar(surum, kullanici), str(GOSTERIM))
    con.commit()
