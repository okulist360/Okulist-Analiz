"""Analiz tarafının da kullandığı küçük ekran yardımcıları (Okulist Analiz açık kopyası, onaylı plan 14.12.2026). Tüm hakları Dijital Eğitim'e aittir.

Bu dosya ücretsizdir: ücretli bölüm (kayit_*) yüklemez. kayit_sayfalar bu adları buradan alır (kys.ozet, kys.git … aynen çalışır);
app.py düzey 0'da da çizilen yerlerde doğrudan buradan çağırır. Kodlar kayit_sayfalar'dan değiştirilmeden taşındı.
"""
import re
from datetime import date

import streamlit as st

import bolumler


_BIRLER_EKI = {1: "i", 2: "si", 3: "ü", 4: "ü", 5: "i", 6: "sı", 7: "si", 8: "i", 9: "u"}
_ONLAR_EKI = {1: "u", 2: "si", 3: "u", 4: "ı", 5: "si", 6: "ı", 7: "i", 8: "i", 9: "ı"}


def yuzde_iyelik(oran):
    """“%96'sı”, “%100'ü”, “%50'si”, “%0'ı” – kayit_vt.yuzde_iyelik ile aynı kural (analiz tarafı kayıt bölümünü yüklemez; iki yazımın
    aynı sonucu verdiği duzeltme_v114_testler'de denetlenir). V.1.1.4: ek hep 'i' idi."""
    n = int(abs(oran) + 0.5)
    if n == 0:
        ek = "ı"
    elif n % 10:
        ek = _BIRLER_EKI[n % 10]
    elif n % 100:
        ek = _ONLAR_EKI[n % 100 // 10]
    elif n % 1000:
        ek = "ü"
    else:
        ek = "i"
    return f"%{'-' if oran < 0 and n else ''}{n}'{ek}"


def K():
    return st.session_state.get("kullanici")


def _kv():
    """kayit_vt ya da (kayıt bölümü yoksa) yer tutucusu – yalnız izin sorusu için, ihtiyaç anında."""
    return bolumler.kayit_vt()


def telefon_mu():
    """Kullanıcı telefondan mı bağlı? Tarayıcının kendini tanıtmasına (User-Agent) bakılır; kullanıcı “Telefon görünümü” anahtarıyla
    oturum boyunca değiştirebilir (anahtar: st.session_state["telefon"]). Yalnız görünümü etkiler, yetkiyi etkilemez."""
    if "telefon" not in st.session_state:
        try:
            ua = str(st.context.headers.get("User-Agent") or "")
        except Exception:
            ua = ""
        st.session_state["telefon"] = any(x in ua for x in ("Mobi", "Android", "iPhone"))
    return bool(st.session_state["telefon"])


# Okulist modüllerinin sayfa / sekme anahtarları ve ayar bağlantıları kayıt bölümünün menü dosyasında; bölüm yoksa boş
_km = bolumler.yukle("kayit_menu")
SEKME_ANAHTARI = dict(_km.SEKME_ANAHTARI) if _km else {}


def git(sayfa, sekme=None, **durum):
    """Başka bir sayfaya (ya da aynı sayfanın başka sekmesine) geçer; durum: açılınca seçili gelecek değerler
    (ör. th_soz=sözleşme no'su, ce_cari=cari, acilacak_sozlesme=…)."""
    if durum:      # seçim kutularının değeri bir sonraki çalışmanın başında yazılır (aynı çalışmada çizilmiş kutuya yazılamaz)
        st.session_state["_git_durum"] = dict(durum)
    st.session_state["kayit_kusak"] = st.session_state.get("kayit_kusak", 0) + 1     # tablo seçimleri ve giriş kutuları sıfırlanır
    if sekme:
        st.session_state[f"{SEKME_ANAHTARI.get(sayfa, sayfa)}|zorla"] = sekme
    sayfalar = st.session_state.get("kayit_sayfalar") or {}
    if sayfa in sayfalar:
        st.switch_page(sayfalar[sayfa])
    st.rerun()


def bekleyen_gecis_uygula():
    """git() ile bırakılan değerleri, sayfa çizilmeden önce oturuma yazar (app.py her çalışmada çağırır)."""
    for a, d in (st.session_state.pop("_git_durum", None) or {}).items():
        st.session_state[a] = d


def gidilebilir(sayfa):
    """Kullanıcının yetkisi olan (menüde bulunan) sayfa mı?"""
    return sayfa in (st.session_state.get("kayit_sayfalar") or {})


def ozet(ciftler, kutu=None):
    """Tek satır özet (sadelik kuralı 11.12.2026: büyük gösterge kutuları yerine): [(etiket, değer)] → “**etiket** değer · …”."""
    (kutu or st).markdown(" · ".join(f"{e} **{v}**" for e, v in ciftler if v is not None))


# ---------------------------------------------------------------- dönem ve ay kutusu (V.1.2): dönem her sayfada aynı kutuyla sorulur
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
_DONEM = "_secilen_donem"       # izleme sayfalarında son seçilen dönem (oturum)


def donem_adi(donem):
    """2026 → “2026–27” (kayit_vt.donem_etiketi ile aynı yazım; ücretsiz dosya kayıt bölümünü yüklemez)."""
    return f"{int(donem)}–{(int(donem) + 1) % 100:02d}"


def donem_bugun(gun=None):
    gun = gun or date.today()
    return gun.year if gun.month >= 9 else gun.year - 1


def ay_adi(ay):
    """'2026-09' → “Eylül 2026”."""
    return f"{AYLAR[int(ay[5:7]) - 1]} {ay[:4]}"


def ay_ekle(ay, n):
    y, a = divmod(int(ay[:4]) * 12 + int(ay[5:7]) - 1 + n, 12)
    return f"{y:04d}-{a + 1:02d}"


def _sirasi(secenekler, *adaylar):
    return next((secenekler.index(a) for a in adaylar if a is not None and a in secenekler), 0)


def _donem_sakla(anahtar):
    st.session_state[_DONEM] = st.session_state.get(anahtar)


def donem_kutusu(anahtar, secenekler=None, kutu=None, etiket="Dönem", varsayilan=None, tasi=False, bos=None, bicim=None, **k):
    """Öğretim dönemi kutusu; dönen değer başlangıç yılı (tam sayı), ekranda “2026–27”. secenekler verilmezse 2020'den iki yıl sonrasına kadar.
    tasi=True (yalnız izleme sayfaları): seçilen dönem öbür izleme sayfalarında da seçili gelir. Kayıt / ayar girişinde kullanılmaz: orada
    dönem her açılışta bugünkü dönemdir ki rakam yanlış döneme yazılmasın.
    bos: ilk seçenek olarak “hepsi” yazısı (değeri None). bicim: dönem yazısı (analiz sayfalarında hesap dönemine göre)."""
    if secenekler is None:
        secenekler = list(range(donem_bugun() + 2, 2019, -1))
        varsayilan = donem_bugun() if varsayilan is None else varsayilan
        s = st.session_state.get(anahtar)
        if s is not None and s not in secenekler:
            secenekler = sorted({*secenekler, int(s)}, reverse=True)
    secenekler = [None] * bool(bos) + list(secenekler)
    if tasi:
        k["on_change"], k["args"] = _donem_sakla, (anahtar,)
    return (kutu or st).selectbox(etiket, secenekler, index=_sirasi(secenekler, st.session_state.get(_DONEM) if tasi else None, varsayilan),
                                  format_func=lambda d: bos if d is None else (bicim or donem_adi)(d), key=anahtar, **k)


def ay_kutusu(anahtar, aylar=None, kutu=None, etiket="Ay", varsayilan=None, bos=None, **k):
    """Ay kutusu; dönen değer 'YYYY-AA', ekranda “Eylül 2026”. aylar verilmezse geçen dönemin başından gelecek dönemin sonuna kadar.
    bos: ilk seçenek olarak “ay seçilmedi” yazısı (değeri ''). Oturumdaki ay listede yoksa listeye eklenir; ay değilse atılır."""
    if aylar is None:
        ilk = f"{donem_bugun() - 1}-09"
        aylar = [ay_ekle(ilk, n) for n in range(36)]
        varsayilan = varsayilan if varsayilan is not None else date.today().strftime("%Y-%m")
    aylar, s = list(aylar), st.session_state.get(anahtar)
    for a in (s, varsayilan):
        if a and a not in aylar and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(a)):
            aylar = sorted({*aylar, a}, reverse=len(aylar) > 1 and aylar[0] > aylar[-1])
    secenekler = ([""] if bos else []) + aylar
    if s is not None and s not in secenekler:
        st.session_state.pop(anahtar)
    return (kutu or st).selectbox(etiket, secenekler, index=_sirasi(secenekler, varsayilan), format_func=lambda a: ay_adi(a) if a else bos,
                                  key=anahtar, **k)


SUTUN_KIPLERI = ("Dar", "Orta", "Geniş")


def sabitle(cc, *sutunlar):
    """Tablo yana kaydırılınca yerinde kalan sütun (çoğu zaman ad). cc: column_config; dönen yeni sözlük. Tarih sütunu verilmez
    (biçimini arayuz.tablo_hazirla, sütunun ayarı yokken kurar)."""
    return {**(cc or {}), **{s: {**((cc or {}).get(s) or st.column_config.Column()), "pinned": True} for s in sutunlar}}


def sutun_kipi(anahtar, sutunlar, dar, orta=(), sirayla=True, bilgisayarda="Geniş", kutu=None):
    """Uzun listelerde sütun önceliği (Fiş dökümü örneği 12.12.2026; B.2): Dar yalnız `dar` (tarih, belge no, tutar),
    Orta + `orta`, Geniş bütün sütunlar. Tarayıcı genişliği sunucuya gelmediği için “Sütunlar” seçimi; varsayılan telefonda Dar,
    bilgisayarda `bilgisayarda`. Dönen liste st.dataframe'in column_order'ıdır: tablonun kendisi (satır seçimi, Excel) değişmez,
    gizlenen sütun Excel'de durur. sirayla=True: dar + orta + kalan sırası – ad ve tutar başta, ikincil sütunlar sonda (V.1.2: en
    önemli sütun ekranın dışında kalmasın); False: tablonun kendi sırası."""
    sutunlar = list(sutunlar)
    dar = [s for s in dar if s in sutunlar]
    orta = [s for s in orta if s in sutunlar and s not in dar]
    kalan = [s for s in sutunlar if s not in dar and s not in orta]
    yardim = (f"Dar: {', '.join(dar)}." + (f" Orta: + {', '.join(orta)}." if orta else "")
              + (f" Geniş: + {', '.join(kalan)}." if kalan else "") + " Excel dökümünde bütün sütunlar her zaman vardır.")
    vars_ = "Dar" if telefon_mu() else bilgisayarda
    kip = (kutu or st).radio("Sütunlar", SUTUN_KIPLERI, index=SUTUN_KIPLERI.index(vars_), horizontal=True, key=anahtar, help=yardim)
    secili = set(dar) | (set(orta) if kip != "Dar" else set()) | (set(kalan) if kip == "Geniş" else set())
    return [s for s in (dar + orta + kalan if sirayla else sutunlar) if s in secili]


# (21.12.2026): Ayarlar sayfasının başında “Ayar bölümleri” kartları; öbür ayar sayfalarının başında “← Ayarlar”.
# (sayfa, ad, sekme, izin, tek cümle). Menüde olmayan (yetkisi / modülü olmayan) sayfanın kartı görünmez.
AYAR_KARTLARI = (
    ("ayarlar", "Genel ayarlar", None, None, "Şifre ve yedek, kurallar, döviz kurları, görünüm, işlem günlüğü ve kullanıcılar (bu sayfa, aşağıda)."),
    ("kurum", "Kurum bilgileri", None, None, "Kurumların dönem dönem sınıf, öğrenci ve personel sayıları ile şubeleri."),
    ("kayit_ayar", "Kayıt ayarları", None, "yonetim", "Ücretler, indirimler, parametreler, sözleşme ve senet metni, aktarım sütunları."),
    ("stok", "Stok ayarları", "Ayarlar", "yonetim", "Ürün satışının maliyet yöntemi, KDV varsayılanı ve kategorileri."),
    ("ymayar", "Yemekhane malzeme ve ayarları", None, None, "Malzeme kartları, depolar ve yemekhane hesap kodları."),
    ("personel", "Personel ayarları", "Ayarlar", None, "Meslek kodundan grup ve görev / branş eşlemesi."),
)


def _ayar_kartlari():
    return [k for k in AYAR_KARTLARI if gidilebilir(k[0]) and (k[3] is None or _kv().izin(K(), k[3]))]


def modul_ayar_baglantilari(anahtar="mab"):
    """Ayarlar sayfasında (anahtar 'ayarlar') başta “Ayar bölümleri” kartları; öbür ayar sayfalarında başta “← Ayarlar” dönüş bağlantısı.
    (Önceki “Öbür ayar sayfaları” açılır kutusu 1.10 ile kalktı.)"""
    if anahtar != "ayarlar":
        if gidilebilir("ayarlar") and st.button("← Ayarlar", key=f"mab_don|{anahtar}", type="tertiary",
                                                 help="Ayar bölümlerinin hepsi Ayarlar sayfasının başındadır."):
            git("ayarlar", None)
        return
    kartlar = _ayar_kartlari()
    if len(kartlar) < 2:
        return
    st.markdown("**Ayar bölümleri**")
    c = st.columns(3)
    for i, (s_, ad, sekme, _, cumle) in enumerate(kartlar):
        with c[i % 3].container(border=True, key=f"ayar_kart_{s_}"):
            st.markdown(f"**{ad}**")
            st.caption(cumle)
            if s_ != "ayarlar" and st.button("Aç", key=f"mab|{anahtar}|{s_}", width="stretch"):
                git(s_, sekme)


SIFRE_FARKLI = ("Şifreler aynı değil. Tarayıcı kayıtlı eski bir şifreyi kutulardan birine kendiliğinden doldurmuş olabilir: iki kutuyu da "
                "silip yeniden yazın. Kutunun sağındaki göz simgesiyle yazdığınızı görebilirsiniz.")


def sifre_farki(s1, s2):
    """Şifre ile tekrarı tutmayınca gösterilecek ileti: tekrar kutusu boşsa (Tab-Tab ile düğmeye geçilmiş) bunu söyler (14.12.2026)."""
    return "Şifreyi tekrar kutusuna da yazın." if s1 and not s2 else SIFRE_FARKLI


def modul_durum_iletisi(md):
    """Modül anahtarı durumunun kullanıcı iletisi: ek süre / bitti / başka bilgisayar / bozuk kırmızı, yaklaşan bitiş sarı."""
    if md.get("ileti"):
        (st.warning if md["evre"] == "uyari" else st.error)(md["ileti"])
