# Tüm hakları Dijital Eğitim'e aittir.
import hashlib
import hmac
import json
import lzma
import secrets
import sqlite3
import tempfile
from datetime import date, datetime
from pathlib import Path

import kayit_vt as kv
from kayit_sozlesme import Hata
from merkez_rapor import _akis, _xor

BICIM = b"MABY"
SURUM = 2
OKUNAN_SURUMLER = (1, 2)
UZANTI = ".myedek"
KUSAK_BAYT = 6
TUZ_BAYT = 16
ETIKET_BAYT = 32
EN_AZ_UZUNLUK = 10
SCRYPT_N = 2 ** 15
AYAR = "disa_yedek_sifresi"
AYAR_GECMIS = "disa_yedek_kusaklari"
UYARI = "Bu şifreyi kâğıda yazıp kasada saklayın; şifre kaybolursa dışa alınan yedekler açılamaz."


def _anahtarlar(sifre, tuz):
    k = hashlib.scrypt(str(sifre).encode("utf-8"), salt=tuz, n=SCRYPT_N, r=8, p=1, maxmem=128 * 1024 * 1024, dklen=96)
    return k[:32], k[32:64], k[64:]


def sifre_durumu(con):
    try:
        d = json.loads(kv.ayar(con, AYAR) or "null")
    except ValueError:
        return None
    return {a: d.get(a) for a in ("kusak", "tarih", "kullanici")} if isinstance(d, dict) and d.get("ozet") else None


def _sifre_kurali(sifre):
    s = str(sifre or "")
    if len(s) < EN_AZ_UZUNLUK:
        raise Hata(f"Yedek şifresi en az {EN_AZ_UZUNLUK} karakter olmalı (kâğıda yazılıp kasada saklanacak; uzun ve tahmin edilemez olsun).")
    if s.strip() != s:
        raise Hata("Yedek şifresinin başında ya da sonunda boşluk olmasın (kâğıttan okunurken karışır).")
    if len(set(s)) < 4:
        raise Hata("Yedek şifresi çok basit (aynı karakterler tekrar ediyor).")
    return s


def sifre_belirle(con, k, sifre, sifre_tekrar, kurum_adi=None):
    kv.izin_iste(k, "yonetim")
    if str(sifre or "") != str(sifre_tekrar or ""):
        raise Hata("Şifreler aynı değil.")
    sifre = _sifre_kurali(sifre)
    tuz = secrets.token_bytes(TUZ_BAYT)
    ozet = _anahtarlar(sifre, tuz)[2]
    eski = sifre_durumu(con)
    kusak = secrets.token_hex(KUSAK_BAYT)
    bugun = date.today().isoformat()
    gecmis = kusaklar(con)
    gecmis.append({"kusak": kusak, "tarih": bugun})
    for anahtar, deger in ((AYAR, json.dumps({"kusak": kusak, "tuz": tuz.hex(), "ozet": ozet.hex(), "tarih": bugun, "kullanici": k["ad"]})),
                           (AYAR_GECMIS, json.dumps(gecmis))):
        con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [anahtar, deger])
    kv.gunluk(con, k["ad"], "Dışa yedek şifresi " + ("değiştirildi" if eski else "belirlendi"), None, None, f"kuşak {kusak[:4]}…")
    con.commit()
    return kurtarma_sayfasi(kurum_adi or _kurum_adi(con), bugun, sifre)


def kusaklar(con):
    try:
        g = json.loads(kv.ayar(con, AYAR_GECMIS) or "[]")
    except ValueError:
        g = []
    return [x for x in g if isinstance(x, dict) and x.get("kusak")]


def sifre_dogru_mu(con, sifre):
    try:
        d = json.loads(kv.ayar(con, AYAR) or "null")
    except ValueError:
        return False
    if not isinstance(d, dict) or not d.get("ozet"):
        return False
    return hmac.compare_digest(_anahtarlar(str(sifre or ""), bytes.fromhex(d["tuz"]))[2], bytes.fromhex(d["ozet"]))


def _kurum_adi(con):
    r = con.execute("SELECT ad FROM sirketler WHERE aktif = 1 ORDER BY id").fetchall()
    return " / ".join(x[0] for x in r) or "Kurum"


def _h(s):
    import html
    return html.escape(str(s))


def kurtarma_sayfasi(kurum_adi, tarih, sifre):
    t = f"{tarih[8:10]}.{tarih[5:7]}.{tarih[:4]}"
    return f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Dışa yedek şifresi – kurtarma sayfası</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;font-size:12pt;margin:2cm;color:#111}} h1{{font-size:16pt}}
.sifre{{font-family:Consolas,monospace;font-size:18pt;border:2px solid #111;padding:10px 16px;display:inline-block;letter-spacing:2px}}
.not{{border:1px solid #b00;padding:8px 12px;color:#700;margin-top:18px}} ol li{{margin:4px 0}} @media print{{button{{display:none}}}}</style></head>
<body><h1>Dışa alınan kayıt yedeği – kurtarma sayfası</h1>
<p><b>Kurum:</b> {_h(kurum_adi)}<br><b>Şifrenin belirlendiği tarih:</b> {t}</p>
<p><b>Yedek şifresi:</b><br><span class="sifre">{_h(sifre)}</span></p>
<p>Büyük / küçük harf ve boşluk dahil yukarıda yazıldığı gibi girilmelidir.</p>
<h2 style="font-size:13pt">Geri yükleme adımları</h2>
<ol><li>Programı, yedeğin yükleneceği bilgisayarın başında Yönetici hesabıyla açın.</li>
<li>Sol menüde Kayıt Ayarları › “İşlem günlüğü ve yedek” sekmesinde “Dışarıya şifreli yedek” bölümünü açın.</li>
<li>Şifreli yedek dosyasını (<code>{UZANTI}</code>) seçin, bu sayfadaki şifreyi yazın.</li>
<li>Özeti denetleyin, “Bu yedeğe dönmek istediğimi anladım” kutusunu işaretleyip “Geri yükle”ye basın.</li></ol>
<p>Şifre sonradan değiştirilirse, değişiklikten önce alınmış dış yedekler bu sayfadaki ESKİ şifreyle açılır; bu sayfayı atmayın.</p>
<div class="not"><b>{_h(UYARI)}</b><br>Bu sayfayı yedekle aynı yerde saklamayın.</div>
<button onclick="window.print()">Yazdır</button></body></html>"""


def sifrele(veri, sifre, kusak):
    tuz = secrets.token_bytes(TUZ_BAYT)
    sifre_anahtari, dogrulama_anahtari, _ = _anahtarlar(sifre, tuz)
    sik = lzma.compress(veri, preset=6)
    baslik = BICIM + bytes([SURUM]) + bytes.fromhex(kusak) + tuz
    sifreli = _xor(sik, _akis(sifre_anahtari, tuz, len(sik)))
    return baslik + sifreli + hmac.new(dogrulama_anahtari, baslik + sifreli, hashlib.sha256).digest()


def dosya_kusagi(icerik):
    if not isinstance(icerik, (bytes, bytearray)) or len(icerik) < len(BICIM) + 1 + KUSAK_BAYT + TUZ_BAYT + ETIKET_BAYT \
            or icerik[:len(BICIM)] != BICIM:
        return None
    return bytes(icerik[len(BICIM) + 1:len(BICIM) + 1 + KUSAK_BAYT]).hex()


def coz(icerik, sifre, con=None):
    kusak = dosya_kusagi(icerik)
    if kusak is None:
        raise Hata("Bu dosya şifreli bir kayıt yedeği değil (dışa alınan yedeğin uzantısı " + UZANTI + ").")
    if icerik[len(BICIM)] not in OKUNAN_SURUMLER:
        raise Hata("Bu yedek programın daha yeni bir sürümüyle alınmış; programı güncelleyin.")
    bas = len(BICIM) + 1 + KUSAK_BAYT
    tuz = bytes(icerik[bas:bas + TUZ_BAYT])
    baslik, sifreli, etiket = bytes(icerik[:bas + TUZ_BAYT]), bytes(icerik[bas + TUZ_BAYT:-ETIKET_BAYT]), bytes(icerik[-ETIKET_BAYT:])
    sifre_anahtari, dogrulama_anahtari, _ = _anahtarlar(str(sifre or ""), tuz)
    if not hmac.compare_digest(hmac.new(dogrulama_anahtari, baslik + sifreli, hashlib.sha256).digest(), etiket):
        ipucu = ""
        if con is not None:
            g = {x["kusak"]: x["tarih"] for x in kusaklar(con)}
            d = sifre_durumu(con)
            if kusak in g and d and d["kusak"] != kusak:
                t = g[kusak]
                ipucu = f" Bu yedek {t[8:10]}.{t[5:7]}.{t[:4]} tarihinde belirlenen ESKİ şifreyle alınmış; o tarihin kurtarma sayfasındaki şifreyi yazın."
        raise Hata("Şifre yanlış ya da dosya değiştirilmiş / bozulmuş (doğrulama tutmadı); yedek açılmadı." + ipucu)
    try:
        return lzma.LZMADecompressor(memlimit=2 * 1024 ** 3).decompress(_xor(sifreli, _akis(sifre_anahtari, tuz, len(sifreli))))
    except lzma.LZMAError as e:
        raise Hata(f"Yedek açılamadı ({e}).") from None


def disa_yedek(con, k, sifre):
    import kayit_yedek as ky
    kv.izin_iste(k, "yonetim")
    d = json.loads(kv.ayar(con, AYAR) or "null") if sifre_durumu(con) else None
    if not d:
        raise Hata("Önce yedek şifresini belirleyin (Yönetici, bir kez).")
    if not sifre_dogru_mu(con, sifre):
        raise Hata("Yedek şifresi yanlış. Kurtarma sayfasındaki şifreyi yazın.")
    if con.in_transaction:
        con.commit()
    with tempfile.TemporaryDirectory() as g:
        yol = Path(g) / "kayit.db"
        h = sqlite3.connect(yol)
        try:
            con.backup(h)
            ky.izi_yaz(h)
        finally:
            h.close()
        veri = _paketle(yol.read_bytes())
    icerik = sifrele(veri, sifre, d["kusak"])
    kv.gunluk(con, k["ad"], "Dışarıya şifreli yedek alındı", None, None, f"{len(icerik) / 1e6:.1f} MB")
    con.commit()
    return f"kayit_disa_yedek_{datetime.now():%Y-%m-%d_%H%M}{UZANTI}", icerik


def _ek_klasorleri():
    import kayit_yedek as ky
    return {"logo": kv.vt.VERI_KLASORU / "logo", "belgeler": ky.belge_klasoru()}


def _paketle(db):
    import io
    import zipfile
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_STORED) as z:
        z.writestr("kayit.db", db)
        for ad, klasor in _ek_klasorleri().items():
            if klasor.exists():
                for d in sorted(klasor.rglob("*")):
                    if d.is_file() and d.suffix.lower() != ".key":
                        z.write(d, f"{ad}/{d.relative_to(klasor).as_posix()}")
    return tampon.getvalue()


def _ac(veri):
    import io
    import zipfile
    if not veri.startswith(b"PK"):
        return veri, {}
    ekler, db = {}, None
    with zipfile.ZipFile(io.BytesIO(veri)) as z:
        for ad in z.namelist():
            parcalar = ad.split("/")
            if ad == "kayit.db":
                db = z.read(ad)
            elif parcalar[0] in _ek_klasorleri() and len(parcalar) > 1 and ".." not in parcalar and ":" not in ad and not ad.endswith("/"):
                ekler[ad] = z.read(ad)
    if db is None:
        raise Hata("Yedek dosyasında kayıt veri tabanı yok; yedek açılmadı.")
    return db, ekler


def _ekleri_yaz(ekler):
    klasorler = _ek_klasorleri()
    for ad, bayt in ekler.items():
        kok, _, kalan = ad.partition("/")
        hedef = klasorler[kok] / Path(*kalan.split("/"))
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_bytes(bayt)


LOGO_YOK = "Kurum logosu yok: yedekte logo bulunmadı. Sözleşme ve makbuzlarda yalnız MEB amblemi çıkar; logoyu Kayıt ayarları › Kurum'dan yeniden yükleyin."


def disaridan_geri_yukle(con, k, icerik, sifre, sadece_denetle=False):
    import kayit_yedek as ky
    kv.izin_iste(k, "yonetim")
    db, ekler = _ac(coz(icerik, sifre, con))
    sayi = {"logo_sayisi": sum(a.startswith("logo/") for a in ekler), "belge_sayisi": sum(a.startswith("belgeler/") for a in ekler)}
    with tempfile.TemporaryDirectory() as g:
        yol = Path(g) / "dis_yedek.db"
        yol.write_bytes(db)
        if sadece_denetle:
            return {**ky.yedek_denetle(yol), **sayi}
        sonuc = ky.geri_yukle(con, k, yol)
    _ekleri_yaz(ekler)
    logo_var = any(p.is_file() for p in _ek_klasorleri()["logo"].glob("*.png")) if _ek_klasorleri()["logo"].exists() else False
    return {**sonuc, **sayi, "logo_uyarisi": None if logo_var else LOGO_YOK}


def disk_uyarisi(con):
    import kayit_yedek as ky
    korumali, durum = kv.surucu_durumu(ky.klasor(con))
    if korumali is False:
        return (f"Yedek klasörünün diski şifreli değil ({durum}). Günlük yedekler bu diske yazılmaz; dışarıya alınan yedek şifreli olduğu "
                "için alınabilir, ama veri klasörünü ve yedekleri BitLocker'lı bir diske taşımanız önerilir.")
    return None
