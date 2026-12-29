"""Açık programın altında dosya değişimi bekçisi (17.12.2026). Tüm hakları Dijital Eğitim'e aittir.

Canlıda görülen hata: program açıkken dosyalar güncellenince Streamlit app.py'yi her çalıştırmada yeniden okur, ama içe aktarılmış
yardımcı modülleri bellekteki ESKİ hâlleriyle kullanır (ör. AttributeError: module 'yardim_kayit' has no attribute …). Bu modül
program klasöründeki her modülün dosyasının, modül yüklenirken taşıdığı değişiklik zamanını tutar; app.py her çalıştırmanın başında
`eskiyen` ile sorar: yüklendikten sonra diskte değişen modül varsa çökme yerine tek satır ileti (ILETI) gösterilir ve sayfa durur.

Yükleme zamanı bir içe aktarma izleyicisiyle (sys.meta_path) modül yüklenmeden hemen önce kaydedilir; izleyici yalnız program
klasöründeki modülleri karşılar, öbür her şeyi olağan sıraya bırakır. İzleyiciden önce yüklenmiş modülün zamanı ilk soruşta yazılır.
Streamlit modülü yeniden yüklerse (geliştirmede) yeni yükleme yeniden kaydedilir.

Hız (ölçümü 18.12.2026: her çizime 0,2–0,3 sn ekleniyordu): bellekteki ~1.600 modülün her biri için her çizimde yol çözümü
(Path.resolve) ve stat yapılıyordu. Artık bir modülün program modülü olup olmadığı modül nesnesi başına bir kez belirlenip saklanır;
her soruşta yalnız program modüllerinin (birkaç onlarca dosya) stat'ı okunur. Denetim en çok ARALIK saniyede bir yapılır, arada
önceki sonuç döner.
"""
import importlib.machinery
import os
import sys
import time
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
ILETI = "Program güncellendi, kapatıp yeniden açın."
_YUKLENME = {}                 # modül adı → (dosya, değişiklik zamanı – ns) yüklenirken
_ILK = {}                      # izleyiciden önce yüklenmiş modül: ilk soruştaki zaman (modül nesnesinin kimliğiyle)
_YOL = {}                      # modül adı → (modül nesnesinin kimliği, __file__, program dosyası ya da None) – yol çözümü bir kez
_ADLAR = [None]                # program klasöründeki dosya adları (son denetimde okunan)
ARALIK = 2.0                   # saniye: iki denetim arasında en az bu kadar süre; arada önceki sonuç
_SON = [None, None]            # [son denetimin zamanı (monotonic), sonucu]


def _program_dosyasi(yol):
    try:
        p = Path(yol).resolve()
    except (OSError, TypeError, ValueError):
        return None
    return p if p.parent == KLASOR and p.suffix == ".py" else None


def _program_adlari():
    try:
        return {a.casefold() for a in os.listdir(KLASOR)}
    except OSError:
        return None


def _olabilir(dosya, adlar):
    """Yol çözümünden önce ucuz ön eleme (V.1.2: ilk açılışta 1.500 kitaplık modülünün yolu çözülüyordu, 0,6–0,8 sn): program klasöründe
    aynı adlı dosya yoksa ve dosya yazılışıyla da bu klasörde değilse program modülü olamaz. Karar yine _program_dosyasi'nındır."""
    try:
        klasor, ad = os.path.split(os.fspath(dosya))
    except TypeError:
        return False
    return adlar is None or ad.casefold() in adlar or os.path.normcase(klasor) == os.path.normcase(str(KLASOR))


def _zaman(p):
    try:
        return p.stat().st_mtime_ns
    except OSError:
        return None


class _Izleyici:
    """Program klasöründeki modül bulunurken dosyasının zamanını yazar; bulmayı olağan yol bulucuya (PathFinder) bırakır."""

    @staticmethod
    def find_spec(ad, yol=None, hedef=None):
        if "." in ad:
            return None
        spec = importlib.machinery.PathFinder.find_spec(ad, yol, hedef)
        p = _program_dosyasi(spec.origin) if spec is not None and spec.origin else None
        if p is None:
            return None
        _YUKLENME[ad] = (p, _zaman(p))
        _ILK.pop(ad, None)
        return spec

    @staticmethod
    def invalidate_caches():
        pass


if not any(isinstance(f, _Izleyici) or getattr(f, "__name__", "") == "_Izleyici" for f in sys.meta_path):
    sys.meta_path.insert(0, _Izleyici)


def _program_modulu(ad, m):
    """Modülün program klasöründeki dosyası ya da None; modül nesnesi ve dosya adı aynı kaldıkça yeniden çözülmez."""
    dosya = getattr(m, "__file__", None)
    if not dosya:
        return None
    k = _YOL.get(ad)
    if k is None or k[0] != id(m) or k[1] != dosya:
        k = (id(m), dosya, _program_dosyasi(dosya) if _olabilir(dosya, _ADLAR[0]) else None)
        _YOL[ad] = k
    return k[2]


def eskiyen():
    """Yüklendikten sonra diskte değişen (ya da silinen) program modüllerinin adları (sıralı); yoksa boş liste.
    En çok ARALIK saniyede bir denetler; arada önceki sonucu döndürür (değişen dosya varsa ileti zaten sürer)."""
    simdi_t = time.monotonic()
    if _SON[0] is not None and simdi_t - _SON[0] < ARALIK:
        return list(_SON[1])
    sonuc, _ADLAR[0] = [], _program_adlari()
    for ad, m in list(sys.modules.items()):
        p = _program_modulu(ad, m)
        if p is None:
            continue
        simdi = _zaman(p)
        kayit = _YUKLENME.get(ad)
        if kayit is not None and kayit[0] == p:
            once = kayit[1]
        else:
            ilk = _ILK.get(ad)
            if ilk is None or ilk[0] != id(m):
                _ILK[ad] = (id(m), simdi)
                continue
            once = ilk[1]
        if simdi != once:
            sonuc.append(ad)
    sonuc = sorted(sonuc)
    _SON[0], _SON[1] = time.monotonic(), sonuc
    return list(sonuc)
