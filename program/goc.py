"""Veri tabanı yapı yükseltmesi – numaralı adımlar (istek 26.11.2026: güncellemede veri asla bozulmasın).

Kural: veri tabanı yapısını değiştiren her iş bir ADIM olarak yazılır: (yapı numarası, açıklama, işlev). Adım
  - mevcut veriyi korur: tablo SİLMEZ, yeniden oluşturmaz; sütun ekler, yeni tabloya taşır, veriyi dönüştürür;
  - tek işlem (transaction) içinde çalışır: hata olursa o adımın her değişikliği geri alınır, yapı numarası ilerlemez,
    program açılmaz ve kullanıcıya anlaşılır bir ileti gösterilir (veri, adımdan önceki hâliyle kalır);
  - `con.execute` kullanır; `executescript` KULLANMAZ (işlemi kendiliğinden bitirir).
Adımlardan önce veri tabanının kopyası alınır (çağıran modül alır).
"""
import sqlite3


class GocHatasi(RuntimeError):
    """Yapı yükseltme adımı başarısız oldu; veri adımdan önceki hâlinde."""


GUNLUK_ADI = "yukseltme_hatalari.txt"


def _hata_gunlugune_yaz(con, ad, numara, aciklama, e):
    """Yükseltme adımının teknik hatası veri tabanının yanındaki metin dosyasına eklenir (kullanıcıya gösterilmez). Dönen: dosya adı ya da None."""
    try:
        from datetime import datetime
        from pathlib import Path
        yol = next((r[2] for r in con.execute("PRAGMA database_list") if r[1] == "main"), "")
        if not yol:
            return None
        p = Path(yol).with_name(GUNLUK_ADI)
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%d.%m.%Y %H:%M:%S}  {ad} · adım {numara} ({aciklama}) · {type(e).__name__}: {str(e)[:500]}\n")
        return p.name
    except Exception:          # noqa: BLE001 – günlük yazılamazsa ileti yine verilir
        return None


def son_surum(adimlar, taban):
    return max([taban] + [n for n, _, _ in adimlar])


def bekleyen_adimlar(adimlar, mevcut):
    numaralar = [n for n, _, _ in adimlar]
    if numaralar != sorted(numaralar) or len(set(numaralar)) != len(numaralar):
        raise ValueError("Yükseltme adımları artan ve tekil numaralı olmalı.")
    return [a for a in adimlar if a[0] > mevcut]


def uygula(con, adimlar, ad="veri tabanı"):
    """Mevcut yapıdan sonraki adımları sırayla, her biri ayrı işlemde uygular. Uygulanan adım numaralarını döndürür."""
    mevcut = con.execute("PRAGMA user_version").fetchone()[0]
    yapilan = []
    for numara, aciklama, islev in bekleyen_adimlar(adimlar, mevcut):
        if con.in_transaction:
            con.commit()
        eski_kip = con.isolation_level
        con.isolation_level = None                     # işlemi biz yönetiriz (DDL de işlemin içinde kalsın)
        try:
            con.execute("BEGIN IMMEDIATE")
            try:
                islev(con)
                con.execute(f"PRAGMA user_version = {int(numara)}")
                con.execute("COMMIT")
            except Exception as e:
                con.execute("ROLLBACK")
                # 07.12.2026: ileti İngilizce teknik ad içeriyordu ve “hiçbir değişiklik yapılmadı” diyordu – oysa önceki
                # adımlar uygulanmış olabilir. Kullanıcıya ne olduğu ve ne yapacağı; teknik ayrıntı veri klasöründeki günlük dosyasına.
                gunluk = _hata_gunlugune_yaz(con, ad, numara, aciklama, e)
                onceki = f" Önceki {len(yapilan)} adım tamamlandı ve yerinde duruyor." if yapilan else ""
                raise GocHatasi(f"{ad} güncellemesinin {numara} numaralı adımı ({aciklama}) tamamlanamadı. Bu adımda değişiklik yapılmadı; "
                                f"veri bu adımdan önceki hâlinde, tutarlı.{onceki} Ne yapmalı: programı kapatıp yeniden açın; sorun sürerse "
                                "programı hazırlayan kişiye haber verin"
                                + (f" ve veri klasöründeki “{gunluk}” dosyasını iletin (teknik ayrıntı oradadır)." if gunluk else ".")) from e
        finally:
            con.isolation_level = eski_kip
        yapilan.append(numara)
    return yapilan


KOPYA_SAKLA = 3


def yukseltme_kopyasi(con, hedef, ayni_gun, aile, sakla=KOPYA_SAKLA):
    """Yapı yükseltmesinden önceki veri tabanı kopyası (sürüm öncesi inceleme 28.11.2026).
    Bir adım başarısız olunca program açılmıyor, ama her açılış denemesi yeni bir tam kopya bırakıyordu (disk doluyordu). Artık:
      - aynı yapı ve aynı gün için TEK kopya: `ayni_gun` kalıbına (hedefin klasöründe) uyan dosya varsa yenisi alınmaz;
      - kopya önce geçici adla yazılır (yarım kopya “var” sayılmasın);
      - `aile` kalıbına uyan kopyalardan en yeni `sakla` tanesi kalır, eskiler silinir (az önce alınan / kullanılan hariç).
    Dönen: kopyanın yolu. Kopya alınamazsa istisna çağırana gider (çağıran programı açmaz)."""
    import os
    from pathlib import Path
    hedef = Path(hedef)
    var = sorted(p for p in hedef.parent.glob(ayni_gun) if p.is_file() and p.stat().st_size > 0)
    if var:
        kopya = var[-1]
    else:
        gecici = hedef.with_name(hedef.name + ".yaziliyor")
        gecici.unlink(missing_ok=True)
        h = sqlite3.connect(gecici)
        try:
            con.backup(h)
        finally:
            h.close()
        os.replace(gecici, hedef)
        kopya = hedef
    try:
        digerleri = sorted((p for p in hedef.parent.glob(aile) if p.is_file() and p != kopya), key=lambda p: (p.stat().st_mtime, p.name))
        for eski in digerleri[:max(0, len(digerleri) - (sakla - 1))]:
            eski.unlink(missing_ok=True)
    except OSError:
        pass            # eski kopya silinemese de yükseltme sürer
    return kopya


def sutun_var(con, tablo, sutun):
    return any(r[1] == sutun for r in con.execute(f"PRAGMA table_info({tablo})"))


def tablo_var(con, tablo):
    try:
        return bool(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", [tablo]).fetchone())
    except sqlite3.Error:
        return False
