"""ÜFE / TÜFE on iki aylık ortalamaları (MEB kayıt ücreti artış sınırının dayanağı) – istek 26.11.2026.

Kaynak: Bursa Ticaret ve Sanayi Odası'nın yayımladığı tablo (TÜİK verisi):
    https://www.btso.org.tr/bilgi-bankasi/istatistikler-ve-raporlar/ufe-tufe-oranlari
Her ay için “Oniki Aylık Ortalamalara Göre” satırındaki Üfe(%) ve Tüfe(%) okunur; en son açıklanan ayın oranları ve
ortalaması ((ÜFE + TÜFE) / 2) saklanır.

Güvenlik: internete yalnız kullanıcı “Güncelle” düğmesine basınca, yalnız bu sabit adrese gidilir (HTTPS, okuma); hiçbir bilgi
gönderilmez. Sayfadan yalnız ay adı ve rakamlar alınır; makul aralık dışındaki değer kabul edilmez. Sayfa okunamazsa son
alınan değer korunur. Sonuç ayar tablosunda (ufe_tufe_son) JSON olarak durur. Tüm hakları Dijital Eğitim'e aittir."""
import html as _html
import json
import re
import urllib.request
from datetime import datetime

import veritabani as vt

ADRES = "https://www.btso.org.tr/bilgi-bankasi/istatistikler-ve-raporlar/ufe-tufe-oranlari"
KAYNAK_ADI = "BTSO – ÜFE / TÜFE oranları (TÜİK)"
AYAR = "ufe_tufe_son"
EN_BUYUK_SAYFA = 3 * 1024 * 1024
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
_AY_NO = {a.lower(): i for i, a in enumerate(AYLAR, 1)}
_AY_NO.update({"subat": 2, "mayis": 5, "agustos": 8, "eylul": 9, "kasim": 11, "aralik": 12})


class UfeTufeHatasi(Exception):
    pass


def _metin(h):
    return " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _sayi(s):
    """'29,57' / '29.57' / '%29,57' / '1.234,5' → sayı (yazılımcı incelemesi 27.11.2026: nokta ondalık da okunur)."""
    s = str(s).strip().replace("%", "").replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")              # binlik ayırıcı
    try:
        v = float(s)
    except ValueError:
        return None
    return v if -50 <= v <= 300 else None


def coz(sayfa):
    """Sayfanın HTML'i → [{ay: 'YYYY-MM', ad: 'Ekim 2026', ufe: %, tufe: %}] (on iki aylık ortalamalara göre), aya göre sıralı."""
    sonuc = {}
    for tablo in re.findall(r"<table[^>]*>.*?</table>", sayfa, flags=re.S | re.I):
        satirlar = [[_metin(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S | re.I)]
                    for tr in re.findall(r"<tr[^>]*>.*?</tr>", tablo, flags=re.S | re.I)]
        if not satirlar or len(satirlar[0]) < 3:
            continue
        m = re.fullmatch(r"([A-Za-zÇĞİÖŞÜçğıöşü]+)\s*-\s*(\d{4})", satirlar[0][0])
        if not m or "ÜFE" not in satirlar[0][1].upper().replace("Ü", "Ü") and "UFE" not in satirlar[0][1].upper():
            continue
        ay_no = _AY_NO.get(m.group(1).replace("İ", "i").replace("I", "ı").lower())      # "NİSAN", "KASIM" de tanınır
        if not ay_no:
            continue
        for s in satirlar[1:]:
            if len(s) >= 3 and re.search(r"on\s*iki\s*ayl", s[0], flags=re.I):
                ufe, tufe = _sayi(s[1]), _sayi(s[2])
                if ufe is not None and tufe is not None:
                    ay = f"{m.group(2)}-{ay_no:02d}"
                    sonuc[ay] = {"ay": ay, "ad": f"{AYLAR[ay_no - 1]} {m.group(2)}", "ufe": ufe, "tufe": tufe}
    return [sonuc[a] for a in sorted(sonuc)]


def son_ay(kayitlar):
    """En son açıklanan ayın sonucu: {ay, ad, ufe, tufe, ortalama} ya da None."""
    if not kayitlar:
        return None
    s = dict(kayitlar[-1])
    s["ortalama"] = round((s["ufe"] + s["tufe"]) / 2, 2)
    return s


def _cek(zaman_asimi=20):
    istek = urllib.request.Request(ADRES, headers={"User-Agent": "Mozilla/5.0 (Okulist)"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
        veri = yanit.read(EN_BUYUK_SAYFA + 1)
    if len(veri) > EN_BUYUK_SAYFA:
        raise UfeTufeHatasi("Sayfa beklenenden büyük; okunmadı.")
    return veri.decode("utf-8", errors="replace")


def guncelle(con, sayfa=None):
    """Sayfayı okur (sayfa verilmezse internetten alır), son ayı saklar. Dönen: saklanan sözlük.
    Okunamazsa UfeTufeHatasi (son alınan değer korunur)."""
    try:
        metin = sayfa if sayfa is not None else _cek()
    except UfeTufeHatasi:
        raise
    except Exception as e:                     # bağlantı yok, zaman aşımı, sertifika …
        raise UfeTufeHatasi(f"Sayfaya ulaşılamadı ({type(e).__name__}). İnternet bağlantısını kontrol edin; son alınan değer korunur.")
    s = son_ay(coz(metin))
    if not s:
        raise UfeTufeHatasi("Sayfada ÜFE / TÜFE tablosu bulunamadı (sitenin düzeni değişmiş olabilir); son alınan değer korunur.")
    s.update(kaynak=KAYNAK_ADI, adres=ADRES, alindi=datetime.now().isoformat(timespec="minutes"))
    vt.ayar_yaz(con, AYAR, json.dumps(s, ensure_ascii=False))
    con.commit()
    return s


def son(con):
    """Son alınan değer (sözlük) ya da None."""
    try:
        v = json.loads(vt.ayar_oku(con, AYAR) or "null")
    except ValueError:
        return None
    return v if isinstance(v, dict) and {"ay", "ufe", "tufe", "ortalama"} <= set(v) else None


def metin(s):
    """“Ekim 2026: ÜFE %27,83 · TÜFE %31,23 → ortalama %29,53” (on iki aylık ortalamalara göre)."""
    f = lambda x: f"{x:.2f}".replace(".", ",")          # noqa: E731
    return f"{s['ad']}: ÜFE %{f(s['ufe'])} · TÜFE %{f(s['tufe'])} → ortalama %{f(s['ortalama'])}"
