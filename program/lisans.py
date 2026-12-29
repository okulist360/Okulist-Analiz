"""Lisans kabul kutusu (Okulist Analiz, Kayıt ve Kampüs; 14.12.2026, V.1.2). Tüm hakları Dijital Eğitim'e aittir.

Kural:
- Yalnız lisans metni dosyası olan düzeyde sorulur (DOSYALAR: Okulist Analiz, Kayıt, Kampüs – tek metin). Düzey 3'te (Tam) sorulmaz.
- Metin aynı olduğundan bir düzeyde kabul edilen sürüm öbüründe yeniden sorulmaz. Düzey 1–2'de girişten sonra sorulur (kabul eden kullanıcı yazılsın).
- Dosya yoksa kutu yoktur, program bugünkü gibi açılır.
- İlk açılışta kaydırılabilir kutuda metin; “Lisans koşullarını okudum, kabul ediyorum” işaretlenmeden “Devam” çalışmaz; kabul edilmezse
  yalnız bu ekran görünür.
- Kabul `ayar` tablosunda tek satırdır (`lisans_kabul|<düzey>`: lisans sürümü, tarih-saat, kim); yedeğe girer, işlem
  günlüğüne yazılır. Lisans sürümü değişince bir kez yeniden sorulur. Veritabanı yapısı değişmez (yalnız ayar satırı).
- Ağdan bağlanan kullanıcıya sorulmaz (kabul, programın kurulu olduğu bilgisayarda verilir).
"""
import json
import re
from datetime import datetime
from pathlib import Path

import veritabani as vt

SABLON = Path(__file__).resolve().parent / "sablon"
# Düzey → lisans metni dosyası (sablon klasöründe). Başka düzeye lisans gerekirse buraya eklenir.
DOSYALAR = dict.fromkeys((0, 1, 2), "lisans_analiz.txt")
KABUL_IFADESI = "Lisans koşullarını okudum, kabul ediyorum"
def ag_kullanimi(duzey):
    """Ağdan kullanım (sunucu kipi) yalnız Okulist modülleriyle (düzey 1+) vardır; Okulist Analiz'de (düzey 0) ağ cümlesi gösterilmez."""
    return duzey >= 1


AG_KURALI = "Ağdan bağlanan kullanıcılara lisans sorulmaz; kabul, programın kurulu olduğu bilgisayarda bir kez verilir."


def ayar_anahtari(duzey):
    return f"lisans_kabul|{int(duzey)}"


def metin(duzey, klasor=None):
    """Düzeyin lisans metni; dosya yoksa None."""
    ad = DOSYALAR.get(int(duzey))
    if not ad:
        return None
    yol = Path(klasor or SABLON) / ad
    return yol.read_text(encoding="utf-8") if yol.exists() else None


def surum(t):
    """Lisans metninin sürümü (“Sürüm: 1.0” satırından); bulunamazsa metnin ilk satırı."""
    m = re.search(r"Sürüm:\s*([0-9][0-9.]*)", t or "")
    return m.group(1) if m else (t or "").strip().splitlines()[0][:40] if t else ""


def kabul(con, duzey):
    """Kayıtlı kabul (sözlük) ya da None."""
    kayitlar = [k for d in (duzey, *DOSYALAR) if (k := _kabul_oku(con, d))]          # aynı metin: bir düzeydeki kabul öbüründe de geçerli
    guncel = surum(metin(duzey))
    return next((k for k in kayitlar if k.get("surum") == guncel), kayitlar[0] if kayitlar else None)


def _kabul_oku(con, duzey):
    try:
        return json.loads(vt.ayar_oku(con, ayar_anahtari(duzey)) or "null")
    except (ValueError, TypeError):
        return None


def sorulmali(con, duzey, yerel=True, klasor=None):
    """Kutu gösterilmeli mi? Metin dosyası var, bağlantı programın kurulu olduğu bilgisayardan ve bu sürüm henüz kabul edilmemiş."""
    t = metin(duzey, klasor)
    if t is None or not yerel:
        return False
    return not any((_kabul_oku(con, d) or {}).get("surum") == surum(t) for d in {duzey, *DOSYALAR})


def kabul_et(con, duzey, kim, klasor=None):
    """Kabulü yazar (ayar satırı + işlem günlüğü). Dönen: yazılan kayıt."""
    t = metin(duzey, klasor)
    kayit = {"surum": surum(t), "tarih": datetime.now().isoformat(timespec="seconds"), "kim": kim or ("sunucu bilgisayar" if duzey >= 1 else "bu bilgisayar")}
    vt.ayar_yaz(con, ayar_anahtari(duzey), json.dumps(kayit, ensure_ascii=False))
    con.commit()
    vt.gunluk(con, "Lisans kabul edildi", f"lisans sürümü {kayit['surum']}", yeni=f"{kayit['kim']} · {kayit['tarih']}")
    return kayit


def metin_html(t):
    """Lisans metni DÜZ METİN olarak (15.12.2026: Markdown'a bırakılınca “3.” madde numarası “5.” oluyor, e-posta bağlantıya
    dönüyor, satır araları açılıyordu). Tek satırlık HTML bloğu: boş satır yok (Markdown araya giremez), satır sonları &#10; + pre-wrap ile
    dosyadaki gibi, e-postanın @ işareti varlıkla (bağlantıya çevrilmez)."""
    import html
    govde = html.escape(t.strip("\r\n")).replace("\r\n", "\n").replace("\n", "&#10;").replace("@", "&#64;")
    return f"<div class='okulist-lisans' style='white-space:pre-wrap; font-size:0.92rem; line-height:1.45'>{govde}</div>"


def _metin_kutusu(st, t, yukseklik=380):
    with st.container(height=yukseklik, border=True):
        st.markdown(metin_html(t), unsafe_allow_html=True)


def kabul_ekrani(st, con, duzey, kim):
    """İlk açılış ekranı. Kabul edilince True (çağıran yeniden çizer); edilmezse yalnız bu ekran kalır (çağıran st.stop eder)."""
    t = metin(duzey)
    onceki = kabul(con, duzey)
    st.subheader("Kullanım lisansı")
    if onceki:
        st.info(f"Lisans koşulları güncellendi (sürüm {surum(t)}). Programı kullanmaya devam etmek için yeni metni okuyup kabul edin.")
    else:
        st.info("Programı kullanmadan önce lisans koşullarını okuyup kabul edin.")
    _metin_kutusu(st, t)
    isaret = st.checkbox(KABUL_IFADESI, key="lisans_kabul_kutusu")
    if ag_kullanimi(duzey):
        st.caption(AG_KURALI)
    if st.button("Devam", type="primary", key="lisans_devam", disabled=not isaret) and isaret:
        kabul_et(con, duzey, kim)
        return True
    return False


def okuma_bolumu(st, con, duzey, acik=False):
    """Ayarlar'da ve giriş ekranında: lisans metnini okuma bağlantısı (açılır kutu) ve kayıtlı kabul. Metin yoksa hiçbir şey çizmez."""
    t = metin(duzey)
    if t is None:
        return False
    with st.expander("📄 Lisans koşulları", expanded=acik):
        _metin_kutusu(st, t, 320)
        k = kabul(con, duzey) if con is not None else None
        if k:
            gun = str(k.get("tarih", ""))[:16].replace("T", " ")
            try:
                gun = datetime.fromisoformat(k["tarih"]).strftime("%d.%m.%Y %H:%M")
            except (KeyError, ValueError, TypeError):
                pass
            st.caption(f"Kabul: sürüm {k.get('surum', '')} · {gun} · {k.get('kim', '')}")
        if ag_kullanimi(duzey):
            st.caption(AG_KURALI)
    return True
