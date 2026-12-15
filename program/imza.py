"""Ed25519 imza (RFC 8032) – saf Python, ek kitaplık yok (güvenlik incelemesi 26.11.2026: güncelleme paketi imzalı olmalı).

Program yalnız DOĞRULAR (`dogrula`); imzalama paketi üreten geliştirici bilgisayarında yapılır (`imzala`, özel anahtar program
klasörünün ve paketlerin DIŞINDA tutulur). Hız önemli değildir (paket başına bir doğrulama, ~50 ms).
Kaynak: RFC 8032 §5.1 ve §6 (başvuru uygulaması), test vektörleriyle sınanır (guncelleme_testler.py).
"""
import hashlib

_p = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_d = -121665 * pow(121666, _p - 2, _p) % _p
_I = pow(2, (_p - 1) // 4, _p)


def _h(m):
    return hashlib.sha512(m).digest()


def _xkurtar(y, isaret):
    if y >= _p:
        return None
    x2 = (y * y - 1) * pow(_d * y * y + 1, _p - 2, _p)
    if x2 == 0:
        return None if isaret else 0
    x = pow(x2, (_p + 3) // 8, _p)
    if (x * x - x2) % _p != 0:
        x = x * _I % _p
    if (x * x - x2) % _p != 0:
        return None
    if (x & 1) != isaret:
        x = _p - x
    return x


_Gy = 4 * pow(5, _p - 2, _p) % _p
_Gx = _xkurtar(_Gy, 0)
_G = (_Gx, _Gy, 1, _Gx * _Gy % _p)


def _topla(P, Q):
    A = (P[1] - P[0]) * (Q[1] - Q[0]) % _p
    B = (P[1] + P[0]) * (Q[1] + Q[0]) % _p
    C = 2 * P[3] * Q[3] * _d % _p
    D = 2 * P[2] * Q[2] % _p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _p, G * H % _p, F * G % _p, E * H % _p)


def _carp(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = _topla(Q, P)
        P = _topla(P, P)
        s >>= 1
    return Q


def _esit(P, Q):
    return (P[0] * Q[2] - Q[0] * P[2]) % _p == 0 and (P[1] * Q[2] - Q[1] * P[2]) % _p == 0


def _sikistir(P):
    zi = pow(P[2], _p - 2, _p)
    x, y = P[0] * zi % _p, P[1] * zi % _p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _ac(s):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    isaret = y >> 255
    y &= (1 << 255) - 1
    x = _xkurtar(y, isaret)
    return None if x is None else (x, y, 1, x * y % _p)


def _gizli_genislet(gizli):
    if len(gizli) != 32:
        raise ValueError("Özel anahtar 32 bayt olmalı.")
    h = _h(gizli)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def acik_anahtar(gizli):
    a, _ = _gizli_genislet(gizli)
    return _sikistir(_carp(a, _G))


def imzala(gizli, mesaj):
    a, onek = _gizli_genislet(gizli)
    A = _sikistir(_carp(a, _G))
    r = int.from_bytes(_h(onek + mesaj), "little") % _L
    Rs = _sikistir(_carp(r, _G))
    h = int.from_bytes(_h(Rs + A + mesaj), "little") % _L
    s = (r + h * a) % _L
    return Rs + int.to_bytes(s, 32, "little")


def dogrula(acik, mesaj, imza):
    """İmza geçerliyse True; her türlü bozuk girdide False (istisna fırlatmaz)."""
    try:
        if len(acik) != 32 or len(imza) != 64:
            return False
        A, R = _ac(acik), _ac(imza[:32])
        if A is None or R is None:
            return False
        s = int.from_bytes(imza[32:], "little")
        if s >= _L:
            return False
        h = int.from_bytes(_h(imza[:32] + acik + mesaj), "little") % _L
        return _esit(_carp(s, _G), _topla(R, _carp(h, A)))
    except (TypeError, ValueError):
        return False
