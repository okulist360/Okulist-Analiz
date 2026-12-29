# Tüm hakları Dijital Eğitim'e aittir.
import hashlib
import os
import threading
from pathlib import Path

import numpy as np

MODEL_KLASORU = Path(__file__).resolve().parent / "modeller"
MODELLER = {
    "yazi_bulucu": ("detection/v3/det.onnx", "ee40e80071ba3a320d4efda75f3e22047a7d049e9bf7bcaaf9daea23fc21b935"),
    "tanici": ("languages/latin/rec.onnx", "614ffc2d6d3902d360fad7f1b0dd455ee45e877069d14c4e51a99dc4ef144409"),
    "sozluk": ("languages/latin/dict.txt", "3c0a8a79b612653c25f765271714f71281e4e955962c153e272b7b8c1d2b13ff"),
}
BULUCU_KENAR = 960
TANI_BOY = 48
_KILIT = threading.Lock()
_SIRA = threading.BoundedSemaphore(max(2, min(4, (os.cpu_count() or 4) // 4)))
_DURUM = {"hazir": None, "hata": None}


def son_hata():
    return _DURUM["hata"]


def _ozet(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            h.update(parca)
    return h.hexdigest()


def _yukle():
    with _KILIT:
        if _DURUM["hazir"] is not None or _DURUM["hata"]:
            return _DURUM["hazir"]
        try:
            import onnxruntime as ort
            for ad, (yol, ozet) in MODELLER.items():
                p = MODEL_KLASORU / yol
                if not p.is_file():
                    raise FileNotFoundError(f"model dosyası yok: {yol}")
                if _ozet(p) != ozet:
                    raise ValueError(f"model dosyası değişmiş (özet tutmuyor): {yol}")
            sec = ort.SessionOptions()
            sec.intra_op_num_threads = 2
            sec.inter_op_num_threads = 1
            sec.log_severity_level = 3
            bul = ort.InferenceSession(str(MODEL_KLASORU / MODELLER["yazi_bulucu"][0]), sec, providers=["CPUExecutionProvider"])
            tan = ort.InferenceSession(str(MODEL_KLASORU / MODELLER["tanici"][0]), sec, providers=["CPUExecutionProvider"])
            harf = (MODEL_KLASORU / MODELLER["sozluk"][0]).read_text(encoding="utf-8").splitlines()
            sinif = tan.get_outputs()[0].shape[-1]
            etiket = [""] + harf + [" "] * max(0, sinif - 1 - len(harf))
            _DURUM["hazir"] = {"bul": bul, "tan": tan, "etiket": etiket[:sinif]}
        except Exception as e:
            _DURUM["hata"] = f"{type(e).__name__}: {e}"
            _DURUM["hazir"] = None
        return _DURUM["hazir"]


def kullanilabilir():
    return _yukle() is not None


def _kosular(maske):
    d = np.diff(np.concatenate([[0], maske.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def _bilesenler(b):
    from collections import defaultdict
    ata = {}

    def bul(a):
        while ata[a] != a:
            ata[a] = ata[ata[a]]
            a = ata[a]
        return a

    kosu_listesi, onceki = [], []
    for y in range(b.shape[0]):
        simdiki = []
        for x0, x1 in _kosular(b[y]):
            k = len(kosu_listesi)
            kosu_listesi.append((y, x0, x1))
            ata[k] = k
            for j, (_, px0, px1) in onceki:
                if px0 <= x1 and x0 <= px1:
                    ra, rb = bul(k), bul(j)
                    if ra != rb:
                        ata[rb] = ra
            simdiki.append((k, (y, x0, x1)))
        onceki = simdiki
    gruplar = defaultdict(list)
    for k in range(len(kosu_listesi)):
        gruplar[bul(k)].append(kosu_listesi[k])
    sonuc = []
    for kosular_ in gruplar.values():
        ys = np.concatenate([np.full(x1 - x0, y) for y, x0, x1 in kosular_])
        xs = np.concatenate([np.arange(x0, x1) for _, x0, x1 in kosular_])
        sonuc.append((ys, xs))
    return sonuc


def _bul(img, m, esik=0.3):
    from PIL import Image
    W, H = img.size
    o = min(1.0, BULUCU_KENAR / max(W, H))
    w, h = max(32, int(round(W * o / 32)) * 32), max(32, int(round(H * o / 32)) * 32)
    r = np.asarray(img.convert("RGB").resize((w, h), Image.BILINEAR), dtype=np.float32)[:, :, ::-1] / 255.0
    r = (r - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32)
    harita = m["bul"].run(None, {"x": r.transpose(2, 0, 1)[None].astype(np.float32)})[0][0, 0]
    ox_, oy_ = W / w, H / h
    sonuc = []
    for ys, xs in _bilesenler(harita > esik):
        if len(xs) < 12:
            continue
        puan = float(harita[ys, xs].mean())
        if puan < 0.5:
            continue
        X, Y = xs * ox_, ys * oy_
        cx, cy = float(X.mean()), float(Y.mean())
        c = np.cov(np.vstack([X - cx, Y - cy]))
        deg, vec = np.linalg.eigh(c)
        vx, vy = vec[0, 1], vec[1, 1]
        if vx < 0:
            vx, vy = -vx, -vy
        aci = float(np.degrees(np.arctan2(vy, vx)))
        if abs(aci) > 60:
            aci = 0.0
        t = np.radians(aci)
        u = (X - cx) * np.cos(t) + (Y - cy) * np.sin(t)
        v = -(X - cx) * np.sin(t) + (Y - cy) * np.cos(t)
        uzun, kalin = float(u.max() - u.min() + 1), float(v.max() - v.min() + 1)
        uo = float((u.max() + u.min()) / 2)
        vo = float((v.max() + v.min()) / 2)
        cx, cy = cx + uo * np.cos(t) - vo * np.sin(t), cy + uo * np.sin(t) + vo * np.cos(t)
        sonuc.append((cx, cy, uzun + 1.2 * kalin, kalin * 2.2 + 4, aci, puan))
    return sonuc


def _kes(img, satir):
    from PIL import Image
    cx, cy, uzun, kalin, aci, _ = satir
    yari = int(np.hypot(uzun, kalin) / 2) + 4
    kutu = (int(cx) - yari, int(cy) - yari, int(cx) + yari, int(cy) + yari)
    parca = img.crop(kutu).rotate(aci, resample=Image.BICUBIC, fillcolor=(255, 255, 255))
    m = parca.width / 2
    return parca.crop((int(m - uzun / 2), int(m - kalin / 2), int(m + uzun / 2), int(m + kalin / 2)))


def _tani_girdisi(parca):
    from PIL import Image
    w, h = parca.size
    yw = max(8, min(1600, int(np.ceil(TANI_BOY * w / max(1, h)))))
    r = np.asarray(parca.convert("RGB").resize((yw, TANI_BOY), Image.BILINEAR), dtype=np.float32)[:, :, ::-1] / 255.0
    return ((r - 0.5) / 0.5).transpose(2, 0, 1)[None].astype(np.float32)


def _coz(olas, etiket, izin=None):
    if izin is not None:
        olas = olas[:, izin]
        idx = np.asarray(izin)[olas.argmax(axis=1)]
        p = olas.max(axis=1)
    else:
        idx, p = olas.argmax(axis=1), olas.max(axis=1)
    metin, pler, onceki = [], [], -1
    for i, pi in zip(idx, p):
        if i != onceki and i != 0:
            metin.append(etiket[i]); pler.append(float(pi))
        onceki = i
    return "".join(metin), pler


def satirlar(img):
    m = _yukle()
    if m is None:
        return []
    rgb = img.convert("RGB")
    with _SIRA:
        bulunan = _bul(rgb, m)
        sonuc = []
        for st in bulunan:
            cx, cy, uzun, kalin, aci, _ = st
            if uzun < 6 or kalin < 6:
                continue
            olas = m["tan"].run(None, {"x": _tani_girdisi(_kes(rgb, st))})[0][0]
            metin, pler = _coz(olas, m["etiket"])
            if metin.strip():
                sonuc.append({"metin": metin.strip(), "merkez": (cx, cy), "aci": aci, "kalin": kalin,
                              "kutu": (int(cx - uzun / 2), int(cy - kalin / 2), int(cx + uzun / 2), int(cy + kalin / 2)),
                              "guven": round(min(pler) if pler else 0.0, 3)})
    if not sonuc:
        return []
    t = np.radians(float(np.median([s_["aci"] for s_ in sonuc])))
    for s_ in sonuc:
        x, y = s_["merkez"]
        s_["_u"], s_["_v"] = x * np.cos(t) + y * np.sin(t), -x * np.sin(t) + y * np.cos(t)
    sonuc.sort(key=lambda s_: s_["_v"])
    satir_ = []
    for s_ in sonuc:
        if satir_ and abs(s_["_v"] - satir_[-1][0]["_v"]) < 0.5 * satir_[-1][0]["kalin"]:
            satir_[-1].append(s_)
        else:
            satir_.append([s_])
    sirali = [s_ for grup in satir_ for s_ in sorted(grup, key=lambda z: z["_u"])]
    for s_ in sirali:
        s_.pop("_u"); s_.pop("_v")
    return sirali


def metin_satirlari(img):
    s = satirlar(img)
    if not s:
        return []
    t = np.radians(float(np.median([x["aci"] for x in s])))
    grup = []
    for x in s:
        v = -x["merkez"][0] * np.sin(t) + x["merkez"][1] * np.cos(t)
        if grup and abs(v - grup[-1][0]) < 0.5 * x["kalin"]:
            grup[-1][1].append(x["metin"])
        else:
            grup.append([v, [x["metin"]]])
    return [" ".join(m) for _, m in grup]


def tutar_oku(serit):
    from PIL import Image
    m = _yukle()
    if m is None:
        return None
    if not isinstance(serit, Image.Image):
        serit = Image.fromarray(np.clip(np.asarray(serit), 0, 255).astype(np.uint8))
    izin = [0] + [i for i, c in enumerate(m["etiket"]) if c and c in "0123456789,.*"]
    with _SIRA:
        olas = m["tan"].run(None, {"x": _tani_girdisi(serit)})[0][0]
    ham, pler = _coz(olas, m["etiket"], izin)
    rakam = [(c, p) for c, p in zip(ham, pler) if c.isdigit()]
    if len(rakam) < 3:
        return None
    if "," in ham:
        sonra = ham.rsplit(",", 1)[1]
        if sum(c.isdigit() for c in sonra) != 2:
            return None
    return {"metin": "".join(c for c, _ in rakam), "ham": ham, "guven": round(min(p for _, p in rakam), 3)}
