"""Açık programın altında dosya değişimi bekçisi (17.12.2026). Tüm hakları Dijital Eğitim'e aittir.

Canlıda görülen hata: program açıkken dosyalar güncellenince Streamlit app.py'yi her çalıştırmada yeniden okur, ama içe aktarılmış
yardımcı modülleri bellekteki ESKİ hâlleriyle kullanır (ör. AttributeError: module 'yardim_kayit' has no attribute …). Bu modül
program klasöründeki her modülün dosyasının, modül yüklenirken taşıdığı değişiklik zamanını tutar; app.py her çalıştırmanın başında
`eskiyen` ile sorar: yüklendikten sonra diskte değişen modül varsa çökme yerine tek satır ileti (ILETI) gösterilir ve sayfa durur.

Yükleme zamanı bir içe aktarma izleyicisiyle (sys.meta_path) modül yüklenmeden hemen önce kaydedilir; izleyici yalnız program
klasöründeki modülleri karşılar, öbür her şeyi olağan sıraya bırakır. İzleyiciden önce yüklenmiş modülün zamanı ilk soruşta yazılır.
Streamlit modülü yeniden yüklerse (geliştirmede) yeni yükleme yeniden kaydedilir.
"""
import importlib.machinery
import sys
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
ILETI = "Program güncellendi, kapatıp yeniden açın."
_YUKLENME = {}                 # modül adı → (dosya, değişiklik zamanı – ns) yüklenirken
_ILK = {}                      # izleyiciden önce yüklenmiş modül: ilk soruştaki zaman (modül nesnesinin kimliğiyle)


def _program_dosyasi(yol):
    try:
        p = Path(yol).resolve()
    except (OSError, TypeError, ValueError):
        return None
    return p if p.parent == KLASOR and p.suffix == ".py" else None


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


def eskiyen():
    """Yüklendikten sonra diskte değişen (ya da silinen) program modüllerinin adları (sıralı); yoksa boş liste."""
    sonuc = []
    for ad, m in list(sys.modules.items()):
        p = _program_dosyasi(getattr(m, "__file__", None))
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
    return sorted(sonuc)
