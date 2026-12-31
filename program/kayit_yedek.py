# Tüm hakları Dijital Eğitim'e aittir.
import json
import os
import shutil
import sqlite3
import sys
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

import birim_ad
import guncelleme as gn
import kayit_vt as kv
import veritabani as vt

GUN_SAKLA, AY_SAKLA = 30, 12
SICRAMA_GUN = 400
UYARI_GUN = 3
CAPA_DOSYASI = "gunluk_capasi.txt"


def klasor(con):
    deger = (kv.ayar(con, "yedek_klasoru") or "").strip()
    return Path(deger) if deger else vt.VERI_KLASORU / "yedek_kayit"


def belge_klasoru():
    return vt.VERI_KLASORU / "belgeler"


def yedek_adi(gun):
    return f"kayit_{gun:%Y-%m-%d}.db"


def yedekler(con):
    k = klasor(con)
    sonuc = []
    for y in k.glob("kayit_????-??-??.db"):
        try:
            sonuc.append({"yol": y, "tarih": date.fromisoformat(y.stem[6:]), "boyut": y.stat().st_size})
        except (ValueError, OSError):
            continue
    return sorted(sonuc, key=lambda x: x["tarih"], reverse=True)


def _sakla_ya_da_sil(liste, bugun):
    if not liste:
        return []
    gunler = sorted({y["tarih"] for y in liste})
    if bugun < gunler[-1]:
        return []
    korunan_son = None
    for once, sonra in zip(gunler, gunler[1:] + ([bugun] if bugun > gunler[-1] else [])):
        if (sonra - once).days > SICRAMA_GUN:
            korunan_son = once
    if korunan_son:
        liste = [y for y in liste if y["tarih"] > korunan_son]
    ilk = {}
    for y in sorted(liste, key=lambda x: x["tarih"]):
        ilk.setdefault((y["tarih"].year, y["tarih"].month), y["yol"])
    sinir_gun, sinir_ay = bugun - timedelta(days=GUN_SAKLA), date(bugun.year, bugun.month, 1)
    for _ in range(AY_SAKLA - 1):
        sinir_ay = (sinir_ay - timedelta(days=1)).replace(day=1)
    sil = []
    for y in liste:
        if y["tarih"] >= sinir_gun:
            continue
        if y["yol"] == ilk[(y["tarih"].year, y["tarih"].month)] and y["tarih"] >= sinir_ay:
            continue
        sil.append(y["yol"])
    return sil


def ayni_surucu(con):
    try:
        return Path(klasor(con)).resolve().drive.upper() == Path(vt.VERI_KLASORU).resolve().drive.upper()
    except OSError:
        return True


def _ekleri_esitle(hedef):
    n = 0
    for ad in ("logo", "sertifika"):
        kaynak = vt.VERI_KLASORU / ad
        if not kaynak.exists():
            continue
        for d in kaynak.rglob("*"):
            if d.is_file() and d.suffix.lower() != ".key":
                h = hedef / "ek" / ad / d.relative_to(kaynak)
                if not h.exists() or h.stat().st_size != d.stat().st_size or h.stat().st_mtime < d.stat().st_mtime:
                    h.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(d, h)
                    n += 1
    return n


def _analiz_yedegi(hedef_klasor, bugun):
    if not Path(vt.DB_YOLU).exists():
        return None
    hedef = hedef_klasor / f"analiz_{bugun:%Y-%m-%d}.db"
    gecici = hedef.with_suffix(".yeni")
    kaynak = gn.salt_okunur_baglan(vt.DB_YOLU, timeout=15)
    try:
        h = sqlite3.connect(gecici)
        kaynak.backup(h)
        h.execute("PRAGMA journal_mode=DELETE")
        vt.sifre_ozetini_kopyadan_sil(h)
        h.close()
    finally:
        kaynak.close()
    os.replace(gecici, hedef)
    liste = []
    for y in hedef_klasor.glob("analiz_????-??-??.db"):
        try:
            liste.append({"yol": y, "tarih": date.fromisoformat(y.stem[7:])})
        except ValueError:
            continue
    for eski in _sakla_ya_da_sil(liste, bugun):
        eski.unlink(missing_ok=True)
    return hedef


def _eski_geri_yukleme_kopyalarini_sil(gun=30):
    sinir = datetime.now() - timedelta(days=gun)
    for y in [y for kalip in ("geri_yukleme_oncesi_*.db", "deneme_temizleme_oncesi_*.db") for y in Path(vt.VERI_KLASORU).glob(kalip)]:
        try:
            if datetime.fromtimestamp(y.stat().st_mtime) < sinir:
                y.unlink()
        except OSError:
            continue


def _belgeleri_esitle(hedef):
    kaynak = belge_klasoru()
    if not kaynak.exists():
        return 0
    n = 0
    for d in kaynak.rglob("*"):
        if d.is_file():
            h = hedef / "belgeler" / d.relative_to(kaynak)
            if not h.exists() or h.stat().st_size != d.stat().st_size:
                h.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(d, h)
                n += 1
    return n


_YEDEK_KILIDI = threading.Lock()


def izi_yaz(h):
    if not Path(vt.DB_YOLU).exists():
        return
    try:
        a = gn.salt_okunur_baglan(vt.DB_YOLU, timeout=15)
        try:
            iz = birim_ad.kayit_izi(a)
        finally:
            a.close()
        h.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES (?, ?)", [birim_ad.KAYIT_IZI, json.dumps(iz, ensure_ascii=False)])
        h.commit()
    except sqlite3.Error:
        h.rollback()


def yedek_al(con, yapan="program", zorla=False, bugun=None):
    with _YEDEK_KILIDI:
        return _yedek_al(con, yapan, zorla, bugun)


def _yedek_al(con, yapan="program", zorla=False, bugun=None):
    bugun = bugun or date.today()
    k = klasor(con)
    hedef = k / yedek_adi(bugun)
    if hedef.exists() and not zorla:
        return {"durum": "vardi", "ileti": "Bugünün yedeği zaten alınmış.", "yol": hedef}
    if not con.execute("SELECT 1 FROM sozlesmeler LIMIT 1").fetchone() and not con.execute("SELECT 1 FROM hareketler LIMIT 1").fetchone():
        return {"durum": "bos", "ileti": "Henüz yedeklenecek kayıt yok.", "yol": None}
    hata = (kv.ayar(con, "yedek_hata") or "").split("|", 1)
    if not zorla and len(hata) == 2 and hata[0] > (datetime.now() - timedelta(hours=1)).isoformat(timespec="seconds"):
        return {"durum": "hata", "ileti": hata[1], "yol": None}
    korumali, durum = kv.surucu_durumu(k.parent if not k.exists() else k)
    if korumali is False:
        ileti = (f"Yedek alınmadı: yedek klasörünün diski şifreli değil ({durum}). Veli ve öğrenci bilgileri şifresiz diske yazılmaz. "
                 "Yedek klasörünü BitLocker'lı bir diske alın ya da o diskte BitLocker'ı açın.")
        kv.ayar_yaz(con, "yedek_hata", f"{kv.simdi()}|{ileti}"); con.commit()
        return {"durum": "hata", "ileti": ileti, "yol": None}
    try:
        k.mkdir(parents=True, exist_ok=True)
        gecici = hedef.with_suffix(f".yeni{os.getpid()}_{threading.get_ident()}")
        if gecici.exists():
            gecici.unlink()
        h = sqlite3.connect(gecici)
        try:
            con.backup(h)
            izi_yaz(h)
            h.execute("PRAGMA journal_mode=DELETE")
            h.close()
            os.replace(gecici, hedef)
        except (OSError, sqlite3.Error):
            h.close()
            for ek in ("", "-journal", "-wal", "-shm"):
                Path(str(gecici) + ek).unlink(missing_ok=True)
            raise
        yedek_denetle(hedef)
        _belgeleri_esitle(k)
        _ekleri_esitle(k)
        _analiz_yedegi(k, bugun)
        _eski_geri_yukleme_kopyalarini_sil()
        capa = kv.gunluk_capasi(con)
        if capa:
            with open(k / CAPA_DOSYASI, "a", encoding="utf-8") as d:
                d.write(f"{bugun.isoformat()} {capa[0]} {capa[1]}\n")
        for eski in _sakla_ya_da_sil(yedekler(con), bugun):
            eski.unlink()
    except (OSError, ValueError, sqlite3.DatabaseError) as e:
        dolu = getattr(e, "errno", None) == 28 or getattr(e, "winerror", None) in (39, 112) or "is full" in str(e)
        ileti = (f"Yedek alınamadı: diskte yer kalmadı ({k}). Yer açın ya da yedek klasörünü başka diske alın." if dolu else
                 f"Yedek klasörüne yazılamadı ya da yedek denetimden geçmedi ({k}): {getattr(e, 'strerror', None) or e}")
        kv.ayar_yaz(con, "yedek_hata", f"{kv.simdi()}|{ileti}"); con.commit()
        return {"durum": "hata", "ileti": ileti, "yol": None}
    kv.ayar_yaz(con, "yedek_son", kv.simdi())
    kv.ayar_yaz(con, "yedek_hata", "")
    kv.gunluk(con, yapan, "Yedek alındı", hedef.name)
    con.commit()
    return {"durum": "alindi", "ileti": f"Yedek alındı: {hedef}", "yol": hedef}


def yedek_durumu(con, bugun=None):
    bugun = bugun or date.today()
    son = (kv.ayar(con, "yedek_son") or "")[:10]
    if not son:
        y = yedekler(con)
        son = y[0]["tarih"].isoformat() if y else ""
    hata = (kv.ayar(con, "yedek_hata") or "").split("|", 1)
    gun = (bugun - date.fromisoformat(son)).days if son else None
    veri_var = bool(con.execute("SELECT 1 FROM sozlesmeler LIMIT 1").fetchone())
    return {"son": son or None, "gun": gun, "hata": hata[1] if len(hata) > 1 else "",
            "uyari": veri_var and (gun is None or gun >= UYARI_GUN or bool(hata[0]))}


def capalar(con):
    d = klasor(con) / CAPA_DOSYASI
    if not d.exists():
        return []
    sonuc = []
    for satir in d.read_text(encoding="utf-8").splitlines():
        p = satir.split()
        if len(p) == 3 and p[1].isdigit():
            sonuc.append((int(p[1]), p[2]))
    return sonuc


def yedek_denetle(yol):
    yol = Path(yol)
    c = None
    try:
        c = gn.salt_okunur_baglan(yol)
        if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Yedek dosyası bozuk (bütünlük denetimi geçmedi).")
        surum = c.execute("PRAGMA user_version").fetchone()[0]
        if surum > kv.YAPI_SURUMU:
            raise ValueError(f"Bu yedek programın daha yeni bir sürümüyle alınmış (yapı {surum}, program {kv.YAPI_SURUMU}). "
                             "Önce programı güncelleyin, sonra geri yükleyin.")
        tablolar = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not {"sozlesmeler", "hareketler", "kullanicilar", "gunluk"} <= tablolar:
            raise ValueError("Bu dosya Okulist kayıt verisinin yedeği değil.")
        say = lambda sql: c.execute(sql).fetchone()[0]
        ozet = {"sozlesme": say("SELECT COUNT(*) FROM sozlesmeler WHERE durum <> 'iptal'"),
                "tahsilat": say("SELECT COUNT(*) FROM hareketler WHERE tur = 'tahsilat' AND iptal = 0"),
                "veli": say("SELECT COUNT(*) FROM veliler"), "kullanici": say("SELECT COUNT(*) FROM kullanicilar"),
                "son_islem": say("SELECT MAX(zaman) FROM gunluk")}
        return ozet
    except sqlite3.DatabaseError as e:
        print(f"kayit_yedek.yedek_denetle: {e}", file=sys.stderr)
        raise ValueError("Bu dosya bir yedek dosyası değil ya da bozuk.") from None
    finally:
        if c is not None:
            c.close()


def _capalari_kirp(con):
    d = klasor(con) / CAPA_DOSYASI
    if not d.exists():
        return 0
    son = con.execute("SELECT COALESCE(MAX(id), 0) FROM gunluk").fetchone()[0]
    kalan, tasinan = [], []
    for satir in d.read_text(encoding="utf-8").splitlines():
        p = satir.split()
        (tasinan if len(p) == 3 and p[1].isdigit() and int(p[1]) > son else kalan).append(satir)
    if tasinan:
        arsiv = d.with_name(f"{d.stem}_geri_yukleme_{datetime.now():%Y%m%d_%H%M%S}{d.suffix}")
        arsiv.write_text("\n".join(tasinan) + "\n", encoding="utf-8")
        d.write_text("\n".join(kalan) + ("\n" if kalan else ""), encoding="utf-8")
    return len(tasinan)


def geri_yukle(con, k, yol):
    kv.izin_iste(k, "yonetim_yaz")
    ozet = yedek_denetle(yol)
    try:
        birim_ad.yarim_denetle()
    except sqlite3.Error:
        pass
    if con.in_transaction:
        con.commit()
    onceki = vt.VERI_KLASORU / f"geri_yukleme_oncesi_{datetime.now():%Y%m%d_%H%M%S}.db"
    h = sqlite3.connect(onceki)
    con.backup(h)
    izi_yaz(h)
    h.close()
    kaynak = gn.salt_okunur_baglan(yol)
    hedef = sqlite3.connect(kv.yol(), timeout=30)
    try:
        kaynak.backup(hedef)
        birim_ad.denetim_iste(hedef, onceki, ozet["son_islem"])
    finally:
        hedef.close()
        kaynak.close()
    kv._HAZIR.clear()
    kv.baglan().close()
    kv._yukselt(con)
    ad_notu = birim_ad.denetim_notu(con)
    anonim_hata = None
    try:
        import kayit_kvkk
        kayit_kvkk.tutanaklari_yeniden_uygula(con, onceki)
    except Exception as e:
        anonim_hata = (f"Geri yüklenen yedekteki, daha önce imha edilmiş kişiler yeniden anonimleştirilemedi ({type(e).__name__}). "
                       "Kayıt ayarları › KVKK'dan imha tutanaklarını kontrol edin; gerekirse anonimleştirmeyi yeniden yapın.")
        kv.gunluk(con, k["ad"], "UYARI: yeniden anonimleştirme yapılamadı", Path(yol).name, None, str(e)[:200])
    _capalari_kirp(con)
    kv.gunluk(con, k["ad"], "Yedekten geri yüklendi", Path(yol).name, None, f"önceki veri: {onceki.name}")
    con.commit()
    return {"onceki": onceki, "anonim_hata": anonim_hata, "ad_notu": ad_notu, **ozet}
