"""Hesap dönemi (özel hesap dönemi).

Kurumların hesap dönemi 1 Eylül – 31 Ağustos'tur. Analizlerde "yıl" yerine bu dönem kullanılır.
Dönemin başladığı ay ayarlarda tutulur (varsayılan 9 = Eylül); 1 seçilirse dönem takvim yılıdır.

Dönem anahtarı, dönemin başladığı yıldır (metin, 4 hane): '2026' = 1 Eylül 2026 – 31 Ağustos 2027.
Etiket: '2026–27' (takvim yılında '2026').

Kur, KDV gibi takvim yılına bağlı yasal hesaplar bu modülü KULLANMAZ. VUK sabit kıymet sınırı varsayılan olarak
takvim yılına göredir; amortisman ve (ayarla seçilirse) sınır yılı bu modülü kullanır (bkz. demirbas.py).
"""

AYAR_ANAHTARI = "hesap_donemi_bas_ay"
VARSAYILAN = 9
AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
             "Kasım", "Aralık"]


def bas_ay(con):
    """Ayarlardaki dönem başlangıç ayı (1–12). Ayar yoksa ya da bozuksa varsayılan (Eylül)."""
    try:
        r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [AYAR_ANAHTARI]).fetchone()
        b = int(r[0]) if r and r[0] is not None else VARSAYILAN
    except Exception:
        b = VARSAYILAN
    return b if 1 <= b <= 12 else VARSAYILAN


def anahtar(tarih, b):
    """'2027-03-15' -> '2026' (b = 9)."""
    y, m = int(str(tarih)[:4]), int(str(tarih)[5:7])
    return f"{y if m >= b else y - 1:04d}"


def anahtar_sql(b, sutun="tarih"):
    """SQL ifadesi: satırın dönem anahtarı (metin)."""
    b = int(b)
    if b == 1:
        return f"substr({sutun}, 1, 4)"
    return (f"(CASE WHEN CAST(substr({sutun}, 6, 2) AS INTEGER) >= {b} THEN substr({sutun}, 1, 4) "
            f"ELSE printf('%04d', CAST(substr({sutun}, 1, 4) AS INTEGER) - 1) END)")


def etiket(k, b):
    """'2026' -> '2026–27' (takvim yılında '2026')."""
    k = str(k)
    if int(b) == 1:
        return k
    return f"{k}–{(int(k) + 1) % 100:02d}"


def etiketten_anahtar(e):
    """'2026–27' ya da '2026' -> '2026'."""
    return str(e)[:4]


def aralik(k, b):
    """Dönemin [başlangıç, sonraki dönemin başlangıcı) tarihleri: ('2026-09-01', '2027-09-01').

    Üst sınır dahil değildir; böylece saat bilgisi taşıyan tarihler de doğru süzülür.
    """
    y = int(k)
    return f"{y:04d}-{int(b):02d}-01", f"{y + 1:04d}-{int(b):02d}-01"


def aylar(k, b):
    """Dönemin 12 ayı sırayla: ['2026-09', ..., '2027-08']."""
    y, m, sonuc = int(k), int(b), []
    for _ in range(12):
        sonuc.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return sonuc


def gecen(k):
    return f"{int(k) - 1:04d}"


def aciklama(b):
    """'1 Eylül – 31 Ağustos' gibi."""
    b = int(b)
    son = 12 if b == 1 else b - 1
    gun = {2: "28/29"}.get(son, "30" if son in (4, 6, 9, 11) else "31")
    return f"1 {AY_ADLARI[b - 1]} – {gun} {AY_ADLARI[son - 1]}"
