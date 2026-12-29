# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date, timedelta

SABIT = ((1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29))
DINI_BAYRAMLAR = {
    2025: ((date(2025, 3, 30), 3), (date(2025, 6, 6), 4)),
    2026: ((date(2026, 3, 20), 3), (date(2026, 5, 27), 4)),
    2027: ((date(2027, 3, 9), 3), (date(2027, 5, 16), 4)),
    2028: ((date(2028, 2, 26), 3), (date(2028, 5, 5), 4)),
    2029: ((date(2029, 2, 14), 3), (date(2029, 4, 24), 4)),
    2030: ((date(2030, 2, 4), 3), (date(2030, 4, 13), 4)),
    2031: ((date(2031, 1, 24), 3), (date(2031, 4, 2), 4)),
}


def tatiller(yil):
    g = {date(yil, a, gun) for a, gun in SABIT}
    for bas, n in DINI_BAYRAMLAR.get(yil, ()):
        g.update(bas + timedelta(days=i) for i in range(n))
    return g


