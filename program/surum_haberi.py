"""GitHub'dan indirenlere yeni sürüm haberi (karar 19.12.2026).

Okulist Analiz, Kayıt ve Kampüs'te (düzey 0–2; karar 26.12.2026) çalışır; Okulist Tam'da (düzey 3) hiç denetlenmez, onun
güncellemesi kuruma ayrıca gider. Yayın notunda başka ürüne ait satır gösterilmez (not_satirlari). Program açılınca, günde en çok bir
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
SAKLANAN_SATIR = 60          # süzme gösterirken yapılır (anahtar değişince düzey değişir)
EN_UST_DUZEY = 2             # Okulist Tam kapsam dışı
_URUN = {"analiz": 0, "kayıt": 1, "kampüs": 2, "tam": 3}
_KILIT = threading.Lock()    # ağdan aynı anda açılan oturumlar aynı gün ikinci kez denetlemesin


def surum_coz(etiket):
    """'v1.1', 'okulist-v1.1', '1.1.2', 'V.1.1' → (1, 1, 0); çözülemezse None."""
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", str(etiket or ""))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def yeni_mi(etiket, kurulu):
    a, b = surum_coz(etiket), surum_coz(kurulu)
    return bool(a and b and a > b)


def haber_duzeyi(durum):
    """modul.etkin_durum() → denetimin düzeyi; Okulist Tam anahtarı, Muhasebe bölümleri olmayan pakette 2 sayılsa da 3'tür (kapsam dışı)."""
    return 3 if durum.get("paket_ileti") else durum["duzey"]


def not_satirlari(satirlar, duzey):
    """Yayın notundan bu ürüne ait ilk satırlar. Satır başındaki “[Kayıt]”, “[Kampüs]”, “[Tam]” o satırın, “## Okulist Tam” gibi bir başlık altındaki
    satırların en düşük ürünüdür; işaretsiz satırda “Okulist Tam” geçiyorsa Tam'a ait sayılır."""
    sonuc, bolum = [], 0
    for s in satirlar:
        s = str(s).strip()
        yalin = re.sub(r"^[#*\-–•\s]+|[*:\s]+$", "", s)
        m = re.fullmatch(r"\[?(?:Okulist )?(Analiz|Kayıt|Kampüs|Tam)\]?", yalin)
        if s.startswith("#") or m or (s.startswith("**") and s.rstrip(":").endswith("**")):
            bolum = _URUN[m.group(1).lower()] if m else 3 if "Okulist Tam" in s else 0
            if m or bolum > duzey:
                continue
        i = re.match(r"([#*\-–•\s]*)\[(?:Okulist )?(Analiz|Kayıt|Kampüs|Tam)\]\s*", s)
        d = max(bolum, _URUN[i.group(2).lower()] if i else 3 if "Okulist Tam" in s else 0)
        if d <= duzey and s:
            sonuc.append(i.group(1) + s[i.end():] if i else s)
    return sonuc[:NOT_SATIRI]


def acik_mi(con):
    import veritabani as vt
    return vt.ayar_oku(con, AYAR_ACIK, "1") != "0"


def acik_yaz(con, acik):
    import veritabani as vt
    vt.ayar_yaz(con, AYAR_ACIK, "1" if acik else "0")
    con.commit()


class _Yonlendirme(urllib.request.HTTPRedirectHandler):
    """Yalnız sabit adres okunur (. ): başka adrese yönlendirme izlenmez, denetim sessizce biter."""

    def redirect_request(self, *a, **k):
        return None


def _cek():
    istek = urllib.request.Request(ADRES, headers={"User-Agent": "Okulist", "Accept": "application/vnd.github+json"})
    with urllib.request.build_opener(_Yonlendirme).open(istek, timeout=ZAMAN_ASIMI) as yanit:
        return json.loads(yanit.read(200_000).decode("utf-8"))


def denetle(con, kurulu, duzey, bugun=None, cek=None):
    """Günde bir kez son sürümü okur; yeni sürüm varsa bilgisini saklar. Denetim yapıldıysa True. Hata sessizce geçer."""
    import veritabani as vt
    bugun = str(bugun or date.today().isoformat())[:10]
    with _KILIT:
        if not 0 <= duzey <= EN_UST_DUZEY or not surum_coz(kurulu) or not acik_mi(con) or vt.ayar_oku(con, AYAR_SON, "") == bugun:
            return False
        vt.ayar_yaz(con, AYAR_SON, bugun)
        con.commit()
    try:
        v = (cek or _cek)()
        etiket = str(v.get("tag_name") or "")
        if not yeni_mi(etiket, kurulu) or v.get("draft") or v.get("prerelease"):
            return True
        adres = str(v.get("html_url") or "")
        satirlar = [s.strip() for s in str(v.get("body") or "").splitlines() if s.strip()][:SAKLANAN_SATIR]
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
    if 0 <= duzey <= EN_UST_DUZEY and surum_coz(kurulu):
        threading.Thread(target=_is, daemon=True, name="surum_haberi").start()


def gosterilecek(con, kurulu, duzey):
    """Ana sayfa kutusunda gösterilecek yeni sürüm bilgisi ya da None."""
    import veritabani as vt
    if not 0 <= duzey <= EN_UST_DUZEY or not acik_mi(con):
        return None
    try:
        b = json.loads(vt.ayar_oku(con, AYAR_BILGI, "") or "null")
    except ValueError:
        return None
    if not isinstance(b, dict) or not yeni_mi(b.get("etiket"), kurulu) or vt.ayar_oku(con, AYAR_KAPAT, "") == b.get("etiket"):
        return None
    b["not"] = not_satirlari(b.get("not") or [], duzey)
    return b


def kapat(con, etiket):
    import veritabani as vt
    vt.ayar_yaz(con, AYAR_KAPAT, str(etiket))
    con.commit()
