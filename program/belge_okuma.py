# Tüm hakları Dijital Eğitim'e aittir.
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import threading
from collections import Counter
from datetime import date
from pathlib import Path

EN_COK_PIKSEL = 60_000_000
SAKLAMA_KENARI = 2400
SAKLAMA_GENISLIK = (520, 1600)
SAKLAMA_HARF_PIKSEL = 17
SAKLAMA_YEDEK_KENAR = 1000
SAKLAMA_KALITE = 40
class OkumaHatasi(Exception):
    pass


_TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosuCGIOSUaiuAIU")


def anahtar(metin):
    return re.sub(r"\s+", " ", str(metin or "").translate(_TR_ASCII).upper()).strip()


def buyuk(metin):
    return str(metin or "").replace("i", "İ").replace("ı", "I").upper()


def oranlar(tarih=None):
    return (1, 10, 20) if not tarih or str(tarih) >= "2023-07-10" else (1, 8, 18)


_HARF_RAKAM = str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0", "e": "0", "l": "1", "I": "1", "ı": "1", "i": "1", "|": "1",
                             "!": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "g": "9"})


def _rakamlastir(satir):
    def cevir(m):
        t = m.group(0)
        rakam = sum(ch.isdigit() for ch in t)
        if rakam and (rakam >= len(t.strip("*.,:;-")) / 2 or t.startswith("*")):
            return t.translate(_HARF_RAKAM)
        return t
    s = re.sub(r"(?<![\w.,])[x×+]\s?(\d{1,3}(?:\.\d{3})*|\d+)\s(\d{2})(?![\d,.])", r"*\1,\2", satir)
    s = re.sub(r"(?<=\d)\s?[/j]\s?(?=[0-9oO]{2}(?![\d/.\-]))",
               lambda m: m.group(0) if re.search(r"\d\s?/\s?\d{1,2}$", s_[:m.start()]) else ",", s_ := s)
    s = re.sub(r"\*\s+(?=[\dOoQDeIlı])", "*", s)
    s = re.sub(r"(\d)\s*,\s*([0-9OoeQDIlı|]{2})(?!\w)", lambda m: m.group(1) + "," + m.group(2).translate(_HARF_RAKAM), s)
    s = re.sub(r"[\w*|!.,]+", cevir, s)
    s = re.sub(r"(\d)\s*,\s*(\d{2})(?!\d)", r"\1,\2", s)
    s = re.sub(r"(\d)\s*\.\s*(\d{3})(?=[,.\s]|$)", r"\1.\2", s)
    return s


def vkn_gecerli(vkn):
    v = str(vkn or "")
    if not re.fullmatch(r"\d{10}", v):
        return False
    t = 0
    for i in range(9):
        a = (int(v[i]) + 10 - (i + 1)) % 10
        t += 9 if a == 9 else (a * 2 ** (10 - (i + 1))) % 9
    return (10 - t % 10) % 10 == int(v[9])


def _tarih_coz(satir):
    s = _rakamlastir(satir)
    for m in re.finditer(r"(?<!\d)(\d{1,2})\s?[./-]\s?(\d{1,2})(?:\s?[./-]\s?|\s)(\d{4}|\d{2})(?!\d)", s):
        g, a, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        try:
            t = date(y, a, g)
        except ValueError:
            continue
        if 2000 <= y <= date.today().year + 1:
            return t.isoformat()
    for m in re.finditer(r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})(?!\d)", s):
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            continue
    return None


def _sakla(img, kirp=True, harf=None):
    from PIL import Image, ImageOps
    g = None
    if kirp:
        try:
            import fis_ayir
            g = fis_ayir.en_buyuk(img)
        except Exception:
            g = None
    g = ImageOps.grayscale(g if g is not None else img)
    if harf:
        genislik = min(max(harf * SAKLAMA_HARF_PIKSEL, SAKLAMA_GENISLIK[0]), SAKLAMA_GENISLIK[1])
        o = min(1.0, genislik / g.width, SAKLAMA_KENARI / max(g.size))
    else:
        o = min(1.0, SAKLAMA_YEDEK_KENAR / max(g.size))
    if o < 1:
        g = g.resize((max(1, int(g.width * o)), max(1, int(g.height * o))), Image.LANCZOS)
    b = io.BytesIO()
    g.save(b, "JPEG", quality=SAKLAMA_KALITE, optimize=True, progressive=True)
    return b.getvalue()


def _resim_ac(veri):
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = EN_COK_PIKSEL
    try:
        img = Image.open(io.BytesIO(veri))
        if img.width * img.height > EN_COK_PIKSEL:
            raise OkumaHatasi("Görüntü çok büyük (60 megapiksel sınırı).")
        img = ImageOps.exif_transpose(img)
        img.load()
    except OkumaHatasi:
        raise
    except Exception:
        raise OkumaHatasi("Dosya bir görüntü olarak açılamadı (JPG, PNG, BMP, TIFF, GIF, WEBP ya da PDF yükleyin).")
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    return img


