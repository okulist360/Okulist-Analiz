"""GitHub'dan indirenlere yeni sürüm haberi (karar 19.12.2026).

Yalnız Okulist Analiz'de (düzey 0) çalışır; ücretli ürünlerin güncellemesi kurumlara ayrıca gider. Program açılınca, günde en çok bir
kez, arka planda ve kısa zaman aşımıyla (3 sn) SABİT adresi OKUR: GitHub'daki son yayımlanmış sürüm. Hiçbir bilgi gönderilmez – adres ve
başlıkta kurum adı, kurulum numarası ya da sürüm yoktur (User-Agent "Okulist"); hata ya da bağlantı yoksa sessizce geçer. Ayarlar ›
Program güncelleme'deki "Yeni sürümü açılışta denetle" kapatılırsa hiç denetlenmez. Geliştirme klasöründe (surum.txt yok) denetlenmez.
Tüm hakları Dijital Eğitim'e aittir."""
import json
import re
import threading
import urllib.request
from datetime import date

ADRES = "https://api.github.com/repos/okulist360/Okulist-Analiz/releases/latest"
SAYFA = "https://github.com/okulist360/Okulist-Analiz/releases/latest"
ZAMAN_ASIMI = 3
AYAR_ACIK = "surum_haberi_acik"          # "0" = kapalı; yoksa açık
AYAR_SON = "surum_haberi_son_denetim"    # son denetim günü (YYYY-AA-GG)
AYAR_BILGI = "surum_haberi_bilgi"        # bulunan yeni sürüm (JSON)
AYAR_KAPAT = "surum_haberi_kapatilan"    # kutusu kapatılan sürüm
NOT_SATIRI = 4


def surum_coz(etiket):
    """'v1.1', 'okulist-v1.1', '1.1.2', 'V.1.1' → (1, 1, 0); çözülemezse None."""
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", str(etiket or ""))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def yeni_mi(etiket, kurulu):
    a, b = surum_coz(etiket), surum_coz(kurulu)
    return bool(a and b and a > b)


def acik_mi(con):
    import veritabani as vt
    return vt.ayar_oku(con, AYAR_ACIK, "1") != "0"


def acik_yaz(con, acik):
    import veritabani as vt
    vt.ayar_yaz(con, AYAR_ACIK, "1" if acik else "0")
    con.commit()


def _cek():
    istek = urllib.request.Request(ADRES, headers={"User-Agent": "Okulist", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as yanit:
        return json.loads(yanit.read(200_000).decode("utf-8"))


def denetle(con, kurulu, duzey, bugun=None, cek=None):
    """Günde bir kez son sürümü okur; yeni sürüm varsa bilgisini saklar. Denetim yapıldıysa True. Hata sessizce geçer."""
    import veritabani as vt
    bugun = str(bugun or date.today().isoformat())[:10]
    if duzey != 0 or not surum_coz(kurulu) or not acik_mi(con) or vt.ayar_oku(con, AYAR_SON, "") == bugun:
        return False
    vt.ayar_yaz(con, AYAR_SON, bugun)
    con.commit()
    try:
        v = (cek or _cek)()
        etiket = str(v.get("tag_name") or "")
        if not yeni_mi(etiket, kurulu) or v.get("draft") or v.get("prerelease"):
            return True
        adres = str(v.get("html_url") or "")
        satirlar = [s.strip() for s in str(v.get("body") or "").splitlines() if s.strip()][:NOT_SATIRI]
        bilgi = {"etiket": etiket[:40], "surum": ".".join(str(x) for x in surum_coz(etiket)[:2]) + (
                     f".{surum_coz(etiket)[2]}" if surum_coz(etiket)[2] else ""),
                 "not": [s[:200] for s in satirlar],
                 "adres": adres if adres.startswith("https://github.com/okulist360/Okulist-Analiz/") else SAYFA}
        vt.ayar_yaz(con, AYAR_BILGI, json.dumps(bilgi, ensure_ascii=False))
        con.commit()
    except Exception:  # noqa: BLE001  (bağlantı yok, zaman aşımı, beklenmeyen yanıt: sessizce geçer)
        pass
    return True


def arka_planda(kurulu, duzey):
    """Ekranı bekletmeden kendi bağlantısıyla denetler (iş parçacığı)."""
    def _is():
        try:
            import veritabani as vt
            c = vt.baglan()
            try:
                denetle(c, kurulu, duzey)
            finally:
                c.close()
        except Exception:  # noqa: BLE001
            pass
    if duzey == 0 and surum_coz(kurulu):
        threading.Thread(target=_is, daemon=True, name="surum_haberi").start()


def gosterilecek(con, kurulu, duzey):
    """Ana sayfa kutusunda gösterilecek yeni sürüm bilgisi ya da None."""
    import veritabani as vt
    if duzey != 0 or not acik_mi(con):
        return None
    try:
        b = json.loads(vt.ayar_oku(con, AYAR_BILGI, "") or "null")
    except ValueError:
        return None
    if not isinstance(b, dict) or not yeni_mi(b.get("etiket"), kurulu) or vt.ayar_oku(con, AYAR_KAPAT, "") == b.get("etiket"):
        return None
    return b


def kapat(con, etiket):
    import veritabani as vt
    vt.ayar_yaz(con, AYAR_KAPAT, str(etiket))
    con.commit()
