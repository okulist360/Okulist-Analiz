"""Sürüm notları (istek 02.12.2026): her güncellemede nelerin eklendiği, değiştiği ve kaldırıldığı, güncelleme kurulduktan
sonraki ilk 3 açılışta ana sayfada bilgi olarak görünür. Kaynak `sablon/surum_notlari.json` (sürüm → {tarih, eklenen, degisen,
kaldirilan}); güncelleme paketiyle birlikte gelir. Sayım `ayar` tablosunda sürüm ve kullanıcı başınadır (girişsiz kipte tek sayaç);
bir oturum (program penceresi / tarayıcı sekmesi) bir açılış sayılır. Notta kişisel ya da kuruma özel bilgi yazılmaz.

V.1.1.4 (sınama T3-07, K-03, K-06; 22.12.2026):
- Yeni kurulumda kutu görünmez; yalnız güncellemeden sonra (güncelleme sonucu kaydında önceki sürüm varsa).
- Sürüm atlayan güncellemede önceki kurulu sürümden sonraki BÜTÜN sürümlerin notu gösterilir (kutu ve Ayarlar › Program güncelleme).
- Madde bir metin ya da {"metin": …, "duzey": n} olabilir: n, maddenin ilgilendirdiği en düşük paket düzeyi (0 Analiz, 1 Kayıt, 2 Kampüs,
  3 Tam). Düzeysiz madde her pakete görünür; Analiz kurulumu yalnız düzey 0 maddeleri görür.
- Sayaç program açılışlarını sayar (aynı program çalışırken sayfa yenilemek ya da yeni sekme açmak sayılmaz).
Tüm hakları Dijital Eğitim'e aittir."""
import json
import os
import time
from pathlib import Path

import veritabani as vt

NOT_DOSYASI = Path(__file__).resolve().parent / "sablon" / "surum_notlari.json"
GOSTERIM = 3
BASLATMA = f"{os.getpid()}-{time.time():.0f}"       # bu program açılışının kimliği (sunucu süreci bir kez yükler)
BOLUMLER = (("eklenen", "Eklenenler"), ("degisen", "Değişenler"), ("kaldirilan", "Kaldırılanlar"))


def _yalin(surum):
    """'V.1.1' / 'v1.1' / '1.1' → '1.1'."""
    s = str(surum or "").strip()
    if s[:1] in "vV":
        s = s[1:].lstrip(".")
    return s


def _madde(x):
    """(metin, düzey): düz metin her pakete (0); {"metin", "duzey"} biçiminde düzey verilir."""
    if isinstance(x, dict):
        try:
            return str(x.get("metin") or "").strip(), int(x.get("duzey") or 0)
        except (TypeError, ValueError):
            return str(x.get("metin") or "").strip(), 0
    return str(x).strip(), 0


def paket_icerigi(icerik, duzey=0):
    """surum_notlari.json baytları → yalnız düzeyi ≤ duzey olan maddelerle aynı dosya (karar 23.12.2026): Okulist Analiz paketine
    ve açık depoya ücretli bölümlerin notları girmez. Maddesi kalmayan sürüm boş bölümlerle kalır (sürüm sırası bozulmaz)."""
    veri = json.loads(icerik.decode("utf-8"))
    for n in veri.values():
        if isinstance(n, dict):
            for b, _ in BOLUMLER:
                n[b] = [x for x in n.get(b) or [] if _madde(x)[0] and _madde(x)[1] <= duzey]
    return (json.dumps(veri, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def notlar(dosya=None, duzey=None):
    """{sürüm: {tarih, eklenen [..], degisen [..], kaldirilan [..]}}; dosya yoksa ya da bozuksa {} (program açılışı engellenmez).
    duzey: kurulu paketin düzeyi – verilirse yalnız o pakete ait maddeler (düzeyi ≤ duzey) kalır; None: bütün maddeler."""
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
        temiz = {k: [m for m, d in map(_madde, n.get(k) or []) if m and (duzey is None or d <= duzey)] for k, _ in BOLUMLER}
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


def _sayi(s):
    try:
        return tuple(int(x) for x in _yalin(s).split("."))
    except ValueError:
        return (0,)


def onceki_kurulu(con, surum, veri=None):
    """Bu sürüm kurulmadan önce kurulu olan sürüm ('1.1.2'), yeni kurulumda ''. İlk bakışta güncelleme sonucu kaydından
    (`guncelleme_sonucu.json`: eski → yeni) okunur ve `ayar`a yazılır; sonraki bakışlar kayda bakmaz (kayıt sonradan değişse de)."""
    anahtar = f"surum_notu_onceki|{_yalin(surum)}"
    kayitli = vt.ayar_oku(con, anahtar)
    if kayitli is not None:
        return kayitli
    onceki = ""
    try:
        import guncelleme as gn
        r = gn.son_sonuc(veri or vt.VERI_KLASORU) or {}
        if r.get("durum") == "tamam" and r.get("eski") and _yalin(r.get("yeni")) == _yalin(surum) and _sayi(r["eski"]) < _sayi(surum):
            onceki = _yalin(r["eski"])
    except Exception:
        onceki = ""
    vt.ayar_yaz(con, anahtar, onceki)
    con.commit()
    return onceki


def aradaki_notlar(surum, onceki, dosya=None, duzey=None):
    """onceki < sürüm ≤ surum aralığındaki notlar, yeniden eskiye: [(sürüm, not)]. onceki boşsa yalnız bu sürümün notu."""
    tum = notlar(dosya, duzey)
    if not onceki:
        n = tum.get(_yalin(surum))
        return [(_yalin(surum), n)] if n else []
    alt, ust = _sayi(onceki), _sayi(surum)
    return sorted(((s, n) for s, n in tum.items() if alt < _sayi(s) <= ust), key=lambda x: _sayi(x[0]), reverse=True)


def _sayac(con, surum, kullanici):
    """(gösterim sayısı, son sayılan açılışın kimliği)."""
    d = str(vt.ayar_oku(con, _anahtar(surum, kullanici), "0") or "0").split("|", 1)
    try:
        return int(d[0] or 0), (d[1] if len(d) > 1 else "")
    except ValueError:
        return 0, ""


def gosterilecek(con, surum, kullanici=None, dosya=None, duzey=None, onceki=None):
    """Ana sayfa kutusu: ([(sürüm, not)], sayı) ya da None (yeni kurulum, not yok ya da 3 açılış gösterildi).
    onceki: önceki kurulu sürüm (verilmezse onceki_kurulu ile bulunur; '' = yeni kurulum → kutu yok)."""
    onceki = onceki_kurulu(con, surum) if onceki is None else _yalin(onceki)
    if not onceki:
        return None
    liste = aradaki_notlar(surum, onceki, dosya, duzey)
    if not liste:
        return None
    sayi, son = _sayac(con, surum, kullanici)
    if sayi < GOSTERIM or (sayi == GOSTERIM and son == BASLATMA):      # 3. açılış boyunca görünmeye devam eder
        return liste, sayi
    return None


def say(con, surum, kullanici=None):
    """Bu program açılışı sayılır (aynı açılışta ikinci kez sayılmaz: sayfa yenilemek, yeni sekme). Dönen: güncel sayı."""
    sayi, son = _sayac(con, surum, kullanici)
    if son == BASLATMA or sayi >= GOSTERIM:
        return sayi
    vt.ayar_yaz(con, _anahtar(surum, kullanici), f"{sayi + 1}|{BASLATMA}")
    con.commit()
    return sayi + 1


def kapat(con, surum, kullanici=None):
    """“Bir daha gösterme”: sayaç doldurulur."""
    vt.ayar_yaz(con, _anahtar(surum, kullanici), str(GOSTERIM))
    con.commit()
