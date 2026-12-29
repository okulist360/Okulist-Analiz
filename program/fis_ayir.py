# Tüm hakları Dijital Eğitim'e aittir.
from collections import deque

import numpy as np

KUCUK = 400
INCE = 1600
BOLME_ORANI = 0.12
BOLME_ACILARI = list(range(-4, 5))
EN_AZ_ALAN = 0.012
EN_COK_FIS = 12
EN_AZ_GENISLIK = 180
EN_COK_ACI = 20.0


def _otsu(g):
    h, _ = np.histogram(g, bins=256, range=(0, 256))
    top, toplam = h.sum(), float((h * np.arange(256)).sum())
    bs = bt = 0.0
    en, esik = -1.0, 127
    for i in range(256):
        bs += h[i]
        if bs == 0 or bs == top:
            continue
        bt += i * h[i]
        v = bs * (top - bs) * (bt / bs - (toplam - bt) / (top - bs)) ** 2
        if v > en:
            en, esik = v, i
    return esik


def _beyazlik(img, kenar):
    from PIL import Image
    W, H = img.size
    o = kenar / max(W, H)
    k = np.asarray(img.convert("RGB").resize((max(1, int(W * o)), max(1, int(H * o))), Image.BILINEAR), dtype=np.float32)
    v = k.max(axis=2)
    return np.clip(v - 2.0 * (v - k.min(axis=2)), 0, 255), o


def _maske(img):
    from PIL import Image, ImageFilter
    f, o = _beyazlik(img, KUCUK)
    g = np.asarray(Image.fromarray(f.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32)
    zemin = float(np.median(np.concatenate([g[0], g[-1], g[:, 0], g[:, -1]])))
    esik = _otsu(g)
    if esik <= zemin + 12:
        return None
    m = Image.fromarray(((g > esik) * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(5))
    return np.asarray(m) > 0, o, zemin, esik


def _bilesenler(b):
    ata = []

    def bul(a):
        while ata[a] != a:
            ata[a] = ata[ata[a]]
            a = ata[a]
        return a

    kosular, onceki = [], []
    for y in range(b.shape[0]):
        d = np.diff(np.concatenate(([0], b[y].astype(np.int8), [0])))
        simdiki = []
        for x0, x1 in zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()):
            k = len(kosular)
            kosular.append((y, x0, x1))
            ata.append(k)
            for j, px0, px1 in onceki:
                if px0 < x1 and x0 < px1:
                    ra, rb = bul(k), bul(j)
                    if ra != rb:
                        ata[max(ra, rb)] = min(ra, rb)
            simdiki.append((k, x0, x1))
        onceki = simdiki
    gruplar = {}
    for k in range(len(kosular)):
        gruplar.setdefault(bul(k), []).append(kosular[k])
    sonuc = []
    for kok in sorted(gruplar):
        ks = gruplar[kok]
        ys = np.concatenate([np.full(x1 - x0, y) for y, x0, x1 in ks])
        xs = np.concatenate([np.arange(x0, x1) for _, x0, x1 in ks])
        sonuc.append((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1, len(ys), ys, xs))
    return sonuc


def _aci(ys, xs):
    if len(xs) < 20:
        return 0.0
    x, y = xs - xs.mean(), ys - ys.mean()
    c = np.cov(np.vstack([x, y]))
    deg, vec = np.linalg.eigh(c)
    if deg[1] < 1.3 * deg[0]:
        return 0.0
    vx, vy = vec[0, 1], vec[1, 1]
    a = np.degrees(np.arctan2(vx, vy))
    if a > 90:
        a -= 180
    if a < -90:
        a += 180
    if abs(a) > 45:
        a = a - 90 if a > 0 else a + 90
    return float(a)


def _sirala(bolgeler):
    bolgeler = sorted(bolgeler, key=lambda b: (b["kutu"][1] + b["kutu"][3]) / 2)
    satirlar = []
    for b in bolgeler:
        y0, y1 = b["kutu"][1], b["kutu"][3]
        if satirlar:
            s0 = min(x["kutu"][1] for x in satirlar[-1])
            s1 = max(x["kutu"][3] for x in satirlar[-1])
            if min(y1, s1) - max(y0, s0) >= 0.5 * min(y1 - y0, s1 - s0):
                satirlar[-1].append(b)
                continue
        satirlar.append([b])
    return [b for s in satirlar for b in sorted(s, key=lambda b: b["kutu"][0])]


def _bol(ys, xs, en_az, derinlik=0):
    if derinlik >= 4 or len(ys) < 200:
        return [(ys, xs)]
    en = None
    for eksen in ("x", "y"):
        a_, b_ = (xs, ys) if eksen == "x" else (ys, xs)
        uzunluk = b_.max() - b_.min() + 1
        for aci in BOLME_ACILARI:
            t = np.round(a_ - np.tan(np.radians(aci)) * (b_ - b_.min())).astype(np.int64)
            t0 = t.min()
            say = np.bincount(t - t0)
            if len(say) <= 2 * en_az:
                continue
            kum = np.cumsum(say)
            r = say / uzunluk
            ortanca = float(np.median(r[say > 0]))
            i = np.arange(len(say))
            uygun = (i >= en_az) & (i < len(say) - en_az) & (r <= 0.3 * ortanca) & (r < BOLME_ORANI)                 & (np.minimum(kum, kum[-1] - kum) > 0.08 * kum[-1])
            if uygun.any():
                j = int(np.flatnonzero(uygun)[np.argmin(r[uygun])])
                if en is None or r[j] < en[0]:
                    en = (float(r[j]), eksen, aci, int(t0 + j))
    if en is None:
        return [(ys, xs)]
    _, eksen, aci, kes = en
    a_, b_ = (xs, ys) if eksen == "x" else (ys, xs)
    t = np.round(a_ - np.tan(np.radians(aci)) * (b_ - b_.min())).astype(np.int64)
    sol = t < kes
    sag = t > kes
    return _bol(ys[sol], xs[sol], en_az, derinlik + 1) + _bol(ys[sag], xs[sag], en_az, derinlik + 1)


def fisler_bul(img, bol=True):
    m = _maske(img)
    if m is None:
        return None
    b, o, _, esik = m
    W, H = img.size
    ince = None
    bolgeler = []
    for x0, y0, x1, y1, alan, ys, xs in _bilesenler(b):
        if alan < EN_AZ_ALAN * b.size:
            continue
        pay = 6
        kutu = (max(0, int((x0 - pay) / o)), max(0, int((y0 - pay) / o)), min(W, int((x1 + pay) / o)), min(H, int((y1 + pay) / o)))
        if min(kutu[2] - kutu[0], kutu[3] - kutu[1]) < EN_AZ_GENISLIK:
            continue
        parcalar = []
        if bol and alan >= 4 * EN_AZ_ALAN * b.size:
            if ince is None:
                ince = _beyazlik(img, INCE)
            f, o2 = ince
            r = o2 / o
            bx0, by0, bx1, by1 = int(x0 * r), int(y0 * r), int(x1 * r) + 1, int(y1 * r) + 1
            alt = f[by0:by1, bx0:bx1] > esik
            bolge = np.zeros(b.shape, dtype=bool)
            bolge[ys, xs] = True
            from PIL import Image
            bolge = np.asarray(Image.fromarray(bolge[y0:y1, x0:x1].astype(np.uint8) * 255).resize((alt.shape[1], alt.shape[0]))) > 0
            iys, ixs = np.nonzero(alt & bolge)
            parcalar = _bol(iys, ixs, int(EN_AZ_GENISLIK * o2))
            if len(parcalar) < 2:
                parcalar = []
        if not parcalar:
            bolgeler.append({"kutu": kutu, "aci": _aci(ys, xs), "alan": round(alan / b.size, 4)})
            continue
        for pys, pxs in parcalar:
            if len(pys) < EN_AZ_ALAN * 0.5 * f.size:
                continue
            k2 = (max(0, int((bx0 + pxs.min() - pay) / o2)), max(0, int((by0 + pys.min() - pay) / o2)),
                  min(W, int((bx0 + pxs.max() + 1 + pay) / o2)), min(H, int((by0 + pys.max() + 1 + pay) / o2)))
            if min(k2[2] - k2[0], k2[3] - k2[1]) < EN_AZ_GENISLIK:
                continue
            bolgeler.append({"kutu": k2, "aci": _aci(pys, pxs), "alan": round(len(pys) / f.size, 4)})
    return _sirala(bolgeler)[:EN_COK_FIS]


def kirp(img, bolge):
    from PIL import Image
    k = img.convert("RGB").crop(bolge["kutu"])
    a = bolge.get("aci") or 0.0
    if 0.7 <= abs(a) <= EN_COK_ACI:
        zemin = tuple(int(v) for v in np.median(np.asarray(k)[np.r_[0, -1]].reshape(-1, 3), axis=0))
        k = k.rotate(-a, expand=True, resample=Image.BICUBIC, fillcolor=zemin)
        m = _maske(k)
        if m is not None:
            bb, o, _, _ = m
            parca = [c for c in _bilesenler(bb) if c[4] >= 0.2 * bb.size]
            if parca:
                x0, y0, x1, y1 = max(parca, key=lambda c: c[4])[:4]
                pay = 4
                k = k.crop((max(0, int((x0 - pay) / o)), max(0, int((y0 - pay) / o)), min(k.width, int((x1 + pay) / o)),
                            min(k.height, int((y1 + pay) / o))))
    return k


def en_buyuk(img, en_az_oran=0.15):
    onbellek = img.info.get("_mab_en_buyuk")
    if onbellek is not None and onbellek[0] == en_az_oran:
        return onbellek[1]
    sonuc = _en_buyuk(img, en_az_oran)
    img.info["_mab_en_buyuk"] = (en_az_oran, sonuc)
    return sonuc


def _en_buyuk(img, en_az_oran):
    try:
        b = fisler_bul(img, bol=False)
    except Exception:
        return None
    if not b:
        return None
    en = max(b, key=lambda x: x["alan"])
    return kirp(img, en) if en["alan"] >= en_az_oran else None
