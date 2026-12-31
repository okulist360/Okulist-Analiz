"""Şube ayrımı – kurumun kendi tanımladığı şubelerle eşleştirme (karar 28.11.2026).

Kural: koda hiçbir kuruma özel bilgi (vergi numarası, şube adı, adres kelimesi) yazılmaz.

1. Tanım: kullanıcı Veri ve ayarlar › Kurum bilgileri › Şubeler'de bir vergi numarasının şubelerini bir kez yazar – zorunlu olan yalnız şube adıdır;
   isteğe bağlı şube adresi (il / ilçe / mahalle, adres seçicisiyle) ve birkaç ek kelime (virgülle: kampüs adı, sokak…). Tanımlar
   `sube_kurallari` tablosundadır (sütunlar: sube = ad, ifade = ek kelimeler, yer = adres seçimi; eski sürümün adres / zayif sütunları
   okunur, “re:” önekli eski düzenli ifadeler yok sayılır).
2. İpuçları programca türetilir: şube adı (tam hâli ve “Şubesi / Kampüsü / Okulu” gibi genel kelimeler atılmış özü), mahalle adı
   (“Mah.” olmadan; ülkede çok yaygın bir adsa “… Mah.” ile), ek kelimeler GÜÇLÜ; ilçe ZAYIF ipucudur. Bir ipucu iki şubede birden
   geçiyorsa ayırt etmediği için kullanılmaz.
3. Arama faturanın kurum tarafındaki BÜTÜN metninde yapılır: alışta not, satır açıklamaları, teslimat adresi, alıcı adresi ve unvanı;
   satışta not, satır açıklamaları, satıcı adresi ve unvanı (öğrencinin / velinin adresi asla). Türkçe harf / büyük-küçük harf fark
   etmez; tam kelime / kelime öbeği aranır (“Eköy”, “Çekmeköy”ün içinden çıkmaz; yalnız “-de, -ye, -nin…” gibi ekler hoş görülür).
   Banka şubesi adı (“… Bankası X Şubesi”) ve e-posta / web adresi sayılmaz.
4. Kurumun her faturada geçen resmî unvanı ipucu değildir: unvan kelimeleri kurumun faturalarının %80'inden fazlasında geçiyorsa
   (kurumun yasal adı) bu kelimelerin oluşturduğu öbekler her bölümden, unvandan ise tek tek silinir. Alıcı (satışta satıcı) adresinde
   faturaların yarısından fazlasında geçen kelimeler kurumun resmî adresidir: yalnız bu kelimelerden oluşan ipucu zayıf sayılır (aynı
   resmî adres öbür şubenin faturalarında da basılıdır).
5. Karar: tek bir şubenin güçlü ipucu bulunursa o şube; güçlü ipucu yoksa tek bir şubenin zayıf ipucu bulunursa o şube; hiçbiri ya
   da aynı güçte birden çok şube bulunursa fatura “Şubesi belirsiz” olur (varsayılan şubeye sessizce yazılmaz). Satışta kullanıcının
   bir şubeye bağladığı fatura serisi (GİB numarasının ilk 3 hanesi) metinden önce gelir; alışta metin bir şey bulamazsa kullanıcının
   “bu firmanın faturaları hep bu şubeye” kuralı uygulanır (metin bulursa metin kazanır, çelişki sayılır). Elle atama hiç ezilmez.
6. Şubesi tanımlanmamış kurum bugünkü gibi tek ad altında kalır; farklı vergi numaraları her zaman ayrı kurumdur.

Kişisel veri: fatura başına saklanan kurum tarafı metin (`sube_metin`) satır metni süzgecinden (`vt.satir_metni_temizle`) geçer; satış
faturasının notundan yalnız yer adları (il / ilçe / mahalle), okul / şube kelimeleri ve kurumun kendi unvanının ve şube tanımlarının
kelimeleri saklanır (öğrenci / veli adı saklanmaz). Karşı tarafın (tedarikçi, öğrenci / veli) adresi hiçbir yere yazılmaz.
"""
import collections
import json
import re
from functools import lru_cache

import gruplama as g

ESKI = "re:"                 # eski sürümden kalan düzenli ifade öneki (yok sayılır)
ADAY_SINIRI = 400            # bir vergi numarası için tutulan en çok adres örneği (yalnız bilgi notu için)
BELIRSIZ_ONEK = "Şubesi belirsiz"
KARISIK = ""                 # fatura serisi eşlemesinde “karışık – metne bak”
SERI_DESENI = re.compile(r"^[A-Z0-9ÇĞİÖŞÜ]{3}\d{13}$")
GUCLU, ZAYIF = "güçlü", "zayıf"

UNVAN_ORANI = 0.8            # unvan kelimesi faturaların bu oranından fazlasında geçiyorsa kurumun yasal adıdır
UNVAN_SOZLUK_ORANI = 0.03    # yasal ad öbeğini oluşturan kısaltma / ek kelimeler (Şb., İkt., İşl. …)
RESMI_ORANI = 0.5            # alıcı (satışta satıcı) adresinde bu oranı aşan kelime kurumun resmî adresidir
RESMI_EN_AZ = 10             # resmî adres için en az bu kadar adresli fatura gerekir
YAYGIN_MAHALLE = 20          # ülkede bu kadar ya da daha çok yerde bulunan mahalle adı tek başına ipucu olmaz (“Merkez”)
TAMAMLAMA_EN_AZ, TAMAMLAMA_ORANI = 3, 0.9

# Şube adının özü çıkarılırken atılan genel kelimeler (sadeleştirilmiş)
GENEL_KELIMELER = frozenset("sube subesi sb kampus kampusu yerleske yerleskesi okul okulu okullari kolej koleji ozel".split())
# Tam kelime eşleşmesinde hoş görülen Türkçe ekler (sadeleştirilmiş: ı→i, ü→u, ö→o …)
EKLER = frozenset("e a i u ye ya yi yu de da te ta den dan ten tan in un nin nun deki daki teki taki li lu ki le la yle yla".split())
# Satış faturası notundan saklanan okul / şube kelimeleri (yer adlarına ek)
KURUM_KELIMELERI = frozenset(
    "okul okulu okullari kolej koleji kampus kampusu kampusumuz sube subesi yerleske yerleskesi anaokulu anaokullari ilkokulu "
    "ortaokulu lisesi lise egitim kurumlari merkezi etut kres ozel bina binasi blok".split())
# Kalem metninde (satır adı / notu) tek kelimelik, kısa (5 harften az) ya da yaygın (YAYGIN_ADLAR) şube adı / ilçe ancak bu kelimelerden
# biri yanındaysa ipucudur (“Merkez şube teslim”); yoksa gündelik anlamı olabilir (“merkezi ısıtma”, “ana kart”) – faturanın başka bölümü
# aynı şubeyi göstermiyorsa sayılmaz. Uzun tek kelimelik ad kalemde de güçlüdür (ölçüm 01.12.2026: hepsine uygulanınca kesinlik düştü).
# Gündelik dilde de geçen şube adları (kuruma özel değil)
YAYGIN_ADLAR = frozenset("merkez ana ek yeni eski kuzey guney dogu bati".split())
YER_KELIMELERI = GENEL_KELIMELER | frozenset("bina binasi blok teslim teslimat icin sevk sevkiyat".split())
KALEM_BOLUMLERI = ("s", "z")
BOLUMLER = ("r", "a", "t", "n", "s")       # unvan, alıcı (satışta satıcı) adresi, teslimat adresi, not, satırlar
BOLUM_SINIRI = {"r": 300, "a": 400, "t": 400, "n": 700, "s": 1200}     # saklanan metinde bölüm başına en çok harf


def tr_baslik(kelime):
    """Türkçe harflere uygun baş harf büyütme: "KOLEJİ" -> "Koleji", "IŞIK" -> "Işık"."""
    kucuk = kelime.replace("İ", "i").replace("I", "ı").lower()
    ilk = {"i": "İ", "ı": "I"}.get(kucuk[:1], kucuk[:1].upper())
    return ilk + kucuk[1:]


def _vt():
    import veritabani
    return veritabani


def _kaynak():
    vt = _vt()
    return vt.KAYNAK_METIN, vt.KAYNAK_SERI, vt.KAYNAK_FIRMA, vt.KAYNAK_GECMIS, vt.KAYNAK_BELIRSIZ, vt.KAYNAK_TEK


# =================================================================== metin
def jetonlar(metin):
    """Metni sadeleştirilmiş kelimelere böler: e-posta / web adresi ve 5 ya da daha çok rakam içeren parça (telefon, IBAN, numara)
    atılır."""
    sonuc = []
    for parca in g.sadelestir(metin or "").split():
        if "@" in parca or "www." in parca or "http" in parca or len(parca) > 80:
            continue
        for k in re.findall(r"[a-z0-9]+", parca):
            if sum(c.isdigit() for c in k) < 5:
                sonuc.append(k)
    return sonuc


def _adres(p):
    return " ".join(str(v) for v in ((p or {}).get("acik"), (p or {}).get("ilce"), (p or {}).get("il")) if v)


def kurum_bolumleri(fatura, yon):
    """Faturanın kurum tarafındaki metni, bölüm bölüm kelime listesi: {"r": unvan, "a": alıcı (satışta satıcı) adresi, "t": teslimat
    adresi, "n": not, "s": satır adı / açıklaması, "z": satır notları, "e": alıcı tarafının e-postaları (z ve e yalnız aramada;
    saklanmaz)}. Her parça önce satır metni
    süzgecinden geçer. Satışta alıcının hiçbir bilgisi alınmaz; alıcının adındaki kelimeler bütün bölümlerden atılır."""
    temizle = _vt().satir_metni_temizle
    t = lambda m: jetonlar(temizle(m) if m else m)

    def birlesik(alanlar):
        sonuc, gorulen = [], set()
        for s in fatura.get("satirlar") or []:
            metin = " ".join(str(s.get(a) or "") for a in alanlar).strip()
            if metin and metin not in gorulen:
                gorulen.add(metin)
                sonuc += t(metin)
        return sonuc
    if yon == "alis":
        b = {"r": t(fatura.get("alici_unvan")), "a": t(_adres(fatura.get("alici_adres_p"))), "t": t(_adres(fatura.get("teslim_adres_p")))}
    else:
        b = {"r": t(fatura.get("satici_unvan")), "a": t(_adres(fatura.get("satici_adres_p"))), "t": []}
    b["n"] = t(fatura.get("notlar"))
    b["s"] = birlesik(("mal_adi", "aciklama"))
    b["z"] = birlesik(("not",))
    if yon == "alis":
        b["e"] = [e for e in (fatura.get("alici_epostalari") or []) if "@" in e]      # yalnız aramada; saklanmaz
    if yon == "satis":
        alici = set(jetonlar(fatura.get("alici_unvan"))) - set(b["r"])
        if alici:
            b = {x: [k for k in j if k not in alici] for x, j in b.items()}
    return b


@lru_cache(maxsize=1)
def yer_sozlugu():
    """İl, ilçe ve mahalle / köy adlarının kelimeleri (adres.py verisi) ve mahalle adlarının ülkedeki sıklığı."""
    import adres
    kelime, mahalle = set(), collections.Counter()
    for il in adres.iller():
        kelime.update(jetonlar(il))
        for ilce in adres.ilceler(il):
            kelime.update(jetonlar(ilce))
            for ad, _ in adres.yerler(il, ilce):
                j = tuple(mahalle_kelimeleri(ad))
                kelime.update(j)
                mahalle[j] += 1
    return frozenset(kelime), mahalle


MAHALLE_EKLERI = frozenset(("mah", "mahallesi", "mh", "koyu", "koy"))


def mahalle_kelimeleri(ad):
    """“Lale Mah.” → ["lale"]; “Çınar Köyü” → ["cinar"]."""
    j = jetonlar(ad)
    while j and j[-1] in MAHALLE_EKLERI:
        j = j[:-1]
    return j


def sakla(bolumler, yon, ek_sozluk=()):
    """Saklanacak kısa metin ("r …\\na …\\nn …"). Bölümler sınırda kesilir. Satışta not bölümünden yalnız yer adları, okul / şube
    kelimeleri ve ek_sozluk (kurumun unvanı ve şube tanımlarının kelimeleri) kalır – öğrenci / veli adı saklanmaz."""
    satir = []
    for b in BOLUMLER:
        j = bolumler.get(b) or []
        if yon == "satis" and b == "n":
            yer, _ = yer_sozlugu()
            izin = set(ek_sozluk) | set(bolumler.get("r") or [])
            j = [k for k in j if k in yer or k in KURUM_KELIMELERI or k in izin]
        if yon == "satis" and b == "t":
            continue
        metin = " ".join(j)
        if len(metin) > BOLUM_SINIRI[b]:
            metin = metin[:BOLUM_SINIRI[b]].rsplit(" ", 1)[0]
        if metin:
            satir.append(f"{b} {metin}")
    return "\n".join(satir) or None


def oku(sakli):
    """sakla()'nın tersi: {"r": [...], ...}."""
    b = {x: [] for x in BOLUMLER}
    for satir in (sakli or "").split("\n"):
        if len(satir) > 2 and satir[0] in b and satir[1] == " ":
            b[satir[0]] = satir[2:].split()
    return b


# ============================================================== istatistik
def istatistik(bolumler_listesi):
    """Kurumun faturalarından: yasal ad kelimeleri (gurultu), yasal ad öbeğinin kelime dağarcığı (unvan) ve resmî adres kelimeleri."""
    r, a = collections.Counter(), collections.Counter()
    nr = na = 0
    for b in bolumler_listesi:
        if b.get("r"):
            nr += 1
            r.update(set(b["r"]))
        if b.get("a"):
            na += 1
            a.update(set(b["a"]))
    return {"gurultu": {w for w, c in r.items() if c > UNVAN_ORANI * nr and len(w) >= 2},
            "unvan": {w for w, c in r.items() if c >= max(2, UNVAN_SOZLUK_ORANI * nr)} if nr else set(),
            "resmi": {w for w, c in a.items() if c > RESMI_ORANI * na and len(w) >= 3} if na >= RESMI_EN_AZ else set()}


def gurultuyu_at(bolumler, ist):
    """Kurumun yasal adını metinden çıkarır: yasal ad kelimesi içeren ve en az iki kelimelik unvan öbekleri her bölümden, yasal ad
    kelimeleri unvandan tek tek silinir."""
    gur, unv = ist.get("gurultu") or set(), ist.get("unvan") or set()
    if not gur:
        return bolumler
    unvanda = lambda k: k in unv or k in gur
    sonuc = {}
    for ad, t in bolumler.items():
        sil = [False] * len(t)
        i = 0
        while i < len(t):
            if unvanda(t[i]):
                j, gorulen = i, set()
                while j < len(t) and unvanda(t[j]) and t[j] not in gorulen:      # unvanda her kelime bir kez geçer: tekrar yeni öbek
                    gorulen.add(t[j])
                    j += 1
                if j - i >= 2 and any(x in gur for x in t[i:j]):
                    for x in range(i, j):
                        sil[x] = True
                i = j
            else:
                i += 1
        if ad == "r":
            # unvanda tek başına kalan yasal ad kelimesi de silinir – yanında unvana ait olmayan bir kelime yoksa (“… Kuzey Kampüsü” kalır)
            for x, k in enumerate(t):
                if k in gur and not sil[x] and not any(0 <= y < len(t) and not sil[y] and not unvanda(t[y]) for y in (x - 1, x + 1)):
                    sil[x] = True
        sonuc[ad] = [k for x, k in enumerate(t) if not sil[x]]
    return sonuc


# ================================================================ ipuçları
def _liste(metin):
    try:
        v = json.loads(metin or "[]")
    except ValueError:
        return []
    return [x for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


def _sozluk_oku(metin):
    try:
        v = json.loads(metin or "{}")
    except ValueError:
        return {}
    return {k: str(v.get(k) or "") for k in ("il", "ilce", "mahalle", "acik")} if isinstance(v, dict) else {}


def kelime_listesi(deger):
    """Virgülle ayrılmış metni ya da listeyi temiz kelime listesine çevirir (boşlar ve yinelenenler atılır)."""
    parcalar = []
    for p in ([deger] if isinstance(deger, str) else list(deger or [])):
        parcalar += str(p).split(",")
    sonuc = []
    for p in parcalar:
        p = " ".join(p.split())
        if p and not p.startswith(ESKI) and p not in sonuc:
            sonuc.append(p)
    return sonuc


def tanimlar(con, vkn=None):
    """{vkn: [{"ad", "kelimeler": [...], "yer": {il, ilce, mahalle, acik}, "zayif": [...]}]} – tanım sırasıyla."""
    sonuc = {}
    sorgu = "SELECT vkn, sube, ifade, adres, zayif, yer FROM sube_kurallari" + (" WHERE vkn = ?" if vkn else "") + " ORDER BY vkn, rowid"
    for v, ad, ifade, adres, zayif, yer in con.execute(sorgu, [vkn] if vkn else []):
        sonuc.setdefault(v, []).append({"ad": ad, "kelimeler": kelime_listesi(_liste(ifade) + _liste(adres)),
                                        "zayif": kelime_listesi(_liste(zayif)), "yer": _sozluk_oku(yer)})
    return sonuc


def sube_adlari(con, vkn):
    return [t["ad"] for t in tanimlar(con, vkn).get(vkn, [])]


def ipuclari(tanim):
    """Bir şube tanımından ipuçları: [(kelimeler (tuple), güç, tür)]. tür: ad / mahalle / kelime / ilce."""
    sonuc = []
    ad = jetonlar(tanim["ad"])
    if ad:
        sonuc.append((tuple(ad), GUCLU, "ad"))
        oz = [k for k in ad if k not in GENEL_KELIMELER]
        if oz and oz != ad:
            # öz yalnız rakam / tek harf / çok kısa kelimeyse (“2. Kampüs” → “2”) her metinde geçer: yalnız tam ad öbeği aranır, iki
            # kelimelik adda ters sırayla da (“Kampüs 2” ↔ “2. Kampüs”)
            if any(len(k) >= 3 and any(c.isalpha() for c in k) for k in oz):
                sonuc.append((tuple(oz), GUCLU, "ad"))
            elif len(ad) == 2:
                sonuc.append((tuple(reversed(ad)), GUCLU, "ad"))
    yer = tanim.get("yer") or {}
    mah = tuple(mahalle_kelimeleri(yer.get("mahalle")))
    if mah:
        if yer_sozlugu()[1].get(mah, 0) >= YAYGIN_MAHALLE:
            sonuc += [(mah + (ek,), GUCLU, "mahalle") for ek in ("mah", "mahallesi", "mh")]
        else:
            sonuc.append((mah, GUCLU, "mahalle"))
    ilce = tuple(jetonlar(yer.get("ilce")))
    if ilce:
        sonuc.append((ilce, ZAYIF, "ilce"))
    sonuc += [(tuple(kelime_jetonlari(k)), GUCLU, "kelime") for k in tanim.get("kelimeler", []) if kelime_jetonlari(k)]
    sonuc += [(tuple(kelime_jetonlari(k)), ZAYIF, "kelime") for k in tanim.get("zayif", []) if kelime_jetonlari(k)]
    return sonuc


def eposta_mi(k):
    k = "".join(str(k or "").split())
    return "@" in k and "." in k.split("@")[-1]


def kelime_jetonlari(k):
    """Ek kelimenin aranacak kelimeleri. E-posta adresi tek parça kalır (faturadaki alıcı e-postasıyla birebir karşılaştırılır)."""
    if eposta_mi(k):
        return ["".join(str(k).split()).lower()]
    return jetonlar(k)


def yaygin_ad_mi(ad):
    """Şube adının özü tek kelimeyse ve kısa (4 harften az) ya da gündelik dilde yaygınsa True – faturada başka anlamda da geçebilir."""
    k = jetonlar(ad)
    oz = [x for x in k if x not in GENEL_KELIMELER] or k
    return len(oz) == 1 and (len(oz[0]) < 4 or oz[0] in YAYGIN_ADLAR)


TUR_ADI = {"ad": "şube adı", "mahalle": "mahalle", "kelime": "ek kelime", "ilce": "ilçe", "resmi": "resmî adres"}


class Eslestirici:
    """Bir kurumun (ve yönün) şube tanımları + istatistiği → faturanın kurum tarafı metninden şube."""

    def __init__(self, tanim_listesi, ist=None):
        self.ist = ist or {"gurultu": set(), "unvan": set(), "resmi": set()}
        self.subeler = [t["ad"] for t in tanim_listesi]
        ham = []
        for t in tanim_listesi:
            for kelimeler, guc, tur in ipuclari(t):
                oz = [k for k in kelimeler if k not in MAHALLE_EKLERI] if tur == "mahalle" else kelimeler
                if guc == GUCLU and oz and all(k in self.ist["resmi"] for k in oz):
                    guc, tur = ZAYIF, "resmi"           # yalnız resmî adres kelimelerinden oluşan ipucu öbür şubede de basılıdır
                ham.append((t["ad"], kelimeler, guc, tur))
        sahip = collections.defaultdict(set)
        for ad, k, _, _ in ham:
            sahip[k].add(ad)
        en_iyi = {}
        for ad, k, guc, tur in ham:
            if len(sahip[k]) == 1 and ((ad, k) not in en_iyi or (guc == GUCLU and en_iyi[(ad, k)][0] == ZAYIF)):
                en_iyi[(ad, k)] = (guc, tur)
        self.ipuclari = [(ad, k, guc, tur) for (ad, k), (guc, tur) in en_iyi.items()]

    @staticmethod
    def _yerler(t, k):
        """k kelime öbeğinin t içindeki yerleri [(başlangıç, bitiş)] – son kelimeye Türkçe ek hoş görülür; önündeki 3 kelimede banka adı
        geçen (banka şubesi) sayılmaz."""
        n, sonuc = len(k), []
        for i in range(len(t) - n + 1):
            if tuple(t[i:i + n - 1]) != k[:-1]:
                continue
            son = t[i + n - 1]
            if son != k[-1] and not (len(k[-1]) >= 4 and son.startswith(k[-1]) and son[len(k[-1]):] in EKLER):
                continue
            if any(x.startswith("bank") for x in t[max(0, i - 3):i]):
                continue
            sonuc.append((i, i + n))
        return sonuc

    @staticmethod
    def _yer_yaninda(t, s, e):
        """t[s:e] öbeğinin önündeki ya da ardındaki iki kelimeden biri yer / kurum kelimesi mi (“şube”, “kampüsüne”, “teslim” …)."""
        return any(x in YER_KELIMELERI or any(len(w) >= 4 and x.startswith(w) and x[len(w):] in EKLER for w in YER_KELIMELERI)
                   for x in t[max(0, s - 2):s] + t[e:e + 2])

    def bul(self, bolumler):
        """(şube ya da None, güç, gerekçe). gerekçe: bulunan ipucunun türü ("şube adı", "mahalle" …), "birden çok şube" ya da "ipucu yok"."""
        bolumler = gurultuyu_at(bolumler, self.ist)
        bulunan, bekleyen = [], []
        for b, t in bolumler.items():
            if not t:
                continue
            yerler = []
            for ad, k, guc, tur in self.ipuclari:
                yerler += [(s, e, ad, guc, tur, k) for s, e in self._yerler(t, k)]
            # daha uzun bir öbeğin içinde kalan başka şube ipucu sayılmaz (“Kuzey” ⊂ “Kuzey Ek Bina”)
            for y in yerler:
                if not any(z[2] != y[2] and z[0] <= y[0] and y[1] <= z[1] and z[1] - z[0] > y[1] - y[0] for z in yerler):
                    if (b in KALEM_BOLUMLERI and len(y[5]) == 1 and y[4] in ("ad", "ilce")
                            and (len(y[5][0]) < 5 or y[5][0] in YAYGIN_ADLAR) and not self._yer_yaninda(t, y[0], y[1])):
                        bekleyen.append((b, y))         # tek kelime kalem metninde: başka bölüm doğrularsa sayılır
                    else:
                        bulunan.append((b, y))
        bulunan += [(b, y) for b, y in bekleyen if any(c != b and z[2] == y[2] for c, z in bulunan)]
        bulunan = [y for _, y in bulunan]
        for guc in (GUCLU, ZAYIF):
            subeler = {y[2] for y in bulunan if y[3] == guc}
            if len(subeler) == 1:
                ad = subeler.pop()
                tur = next(y[4] for y in bulunan if y[3] == guc and y[2] == ad)
                return ad, guc, TUR_ADI.get(tur, tur)
            if len(subeler) > 1:
                return None, guc, "birden çok şube"
        return None, None, "ipucu yok"


def seri(fatura_no):
    """GİB biçimindeki fatura numarasının serisi (ilk 3 hane) ya da None."""
    no = (fatura_no or "").strip().upper()
    return no[:3] if SERI_DESENI.match(no) else None


# ================================================================ kayıt (tanım)
def kurum_adi(con, vkn):
    """Kurumun şubelere ayrılmamışken kullandığı kısa ad ya da ''."""
    vt = _vt()
    r = con.execute("SELECT ad FROM kurum_adlari WHERE vkn = ?", [vkn]).fetchone()
    if r:
        return r[0]
    r = con.execute("SELECT birim FROM faturalar WHERE alici_vkn = ? AND birim_kaynak = 'alıcı unvanı' GROUP BY 1 ORDER BY COUNT(*) DESC",
                    [vkn]).fetchone() or con.execute(
        "SELECT birim FROM satis_faturalar WHERE satici_vkn = ? AND birim_kaynak = ? GROUP BY 1 ORDER BY COUNT(*) DESC",
        [vkn, vt.KAYNAK_SATICI]).fetchone()
    return r[0] if r else ""


def unvan(con, vkn):
    return (con.execute("SELECT alici_unvan FROM faturalar WHERE alici_vkn = ? GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1", [vkn]).fetchone()
            or con.execute("SELECT satici_unvan FROM satis_faturalar WHERE satici_vkn = ? GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1",
                           [vkn]).fetchone() or [""])[0] or ""


def belirsiz_adi(con, vkn, adlar=None):
    """Şubesi belirsiz faturaların analizde görünen adı: “Şubesi belirsiz (<kurum>)”. Kurum adı bir şube adıyla aynıysa unvanın ilk
    kelimeleri kullanılır (karışmasın)."""
    adlar = sube_adlari(con, vkn) if adlar is None else adlar
    ad = kurum_adi(con, vkn)
    if not ad or any(g.ad_anahtari(ad) == g.ad_anahtari(a) for a in adlar):
        ad = _vt().kisa_kurum_adi(unvan(con, vkn) or vkn)
    sade, ekli = f"{BELIRSIZ_ONEK} ({ad})", f"{BELIRSIZ_ONEK} ({ad} · {str(vkn)[-4:]})"
    # aynı ad başka bir kurumun belirsiz faturalarında geçiyorsa iki kurum birleşmesin: vergi numarasının son dört hanesi eklenir (V.1.2.1)
    say = lambda b, op: con.execute(f"SELECT 1 FROM faturalar WHERE birim = ? AND alici_vkn {op} ? UNION SELECT 1 FROM satis_faturalar WHERE birim = ? "      # noqa: E731
                                    f"AND satici_vkn {op} ? LIMIT 1", [b, vkn, b, vkn]).fetchone()
    return ekli if say(ekli, "=") or say(sade, "<>") else sade


def kurumlar(con):
    """Faturası olan kurumlar: [(vkn, kısa ad, unvan, alış sayısı, satış sayısı, şube sayısı)] – çoktan aza."""
    alis = dict(con.execute("SELECT alici_vkn, COUNT(*) FROM faturalar WHERE alici_vkn <> '' GROUP BY 1"))
    satis = dict(con.execute("SELECT satici_vkn, COUNT(*) FROM satis_faturalar WHERE satici_vkn <> '' GROUP BY 1"))
    sube = dict(con.execute("SELECT vkn, COUNT(*) FROM sube_kurallari GROUP BY 1"))
    vknler = sorted(set(alis) | set(satis) | set(sube), key=lambda v: -(alis.get(v, 0) + satis.get(v, 0)))
    return [(v, kurum_adi(con, v), unvan(con, v), alis.get(v, 0), satis.get(v, 0), sube.get(v, 0)) for v in vknler if v]


def ad_zinciri_denetle(adlar):
    """adlar: [(eski, yeni)] – aynı kayıtta değişen şube adları. Bir şubenin yeni adı, adı aynı kayıtta değişen BAŞKA bir şubenin eski adıysa (yer
    değiştirme, zincir) ValueError: adlar sırayla taşındığından iki şubenin faturaları ve kapalı ay rakamları geri dönüşsüz birleşirdi (V.1.2)."""
    for i, (eski, yeni) in enumerate(adlar):
        for j, (oteki, _) in enumerate(adlar):
            if i != j and g.ad_anahtari(yeni) == g.ad_anahtari(oteki):
                raise ValueError(f"“{eski}” şubesine “{yeni}” adı verilemedi, çünkü “{oteki}” şubesinin adı da aynı kayıtta değişiyor. Adlar tek seferde yer "
                                 "değiştiremez ya da birinden öbürüne geçemez. Hiçbir değişiklik kaydedilmedi. "
                                 f"Önce yalnız “{oteki}” şubesinin adını değiştirip kaydedin (adlar yer değiştirecekse ona geçici bir ad verin); "
                                 "sonra öbür adı yazıp yeniden kaydedin.")


def tanim_yaz(con, vkn, satirlar):
    """Kurumun şube tanımlarını kaydeder. satirlar: [{"eski": önceki ad ya da None, "ad", "kelimeler" (metin / liste), "yer": {il, ilce,
    mahalle, acik}}]. Listede olmayan eski şube SİLİNMEZ (silme `sube_sil` ile). Adı değişen şubenin faturaları ve bağlı bilgileri yeni
    ada geçer (iki veri tabanında birlikte: birim_ad.degistir); faturalar yeniden AYRILMAZ (bunun için `subelere_ayir`). Hatalı girişte
    ValueError (Türkçe ileti). Dönen: eski adda bırakılan sahipsiz kayıtların notu ('' = yok)."""
    vt = _vt()
    vkn = str(vkn or "").strip()
    if not vkn.isdigit() or len(vkn) not in (10, 11):
        raise ValueError("Kurumun vergi numarası 10 (ya da 11) haneli olmalı.")
    eski = {t["ad"]: t for t in tanimlar(con, vkn).get(vkn, [])}
    yeni, adlar = [], []
    for s in satirlar:
        ad = " ".join(str(s.get("ad") or "").split())
        onceki = s.get("eski") if s.get("eski") in eski else None
        if not ad:
            if onceki:
                raise ValueError(f"“{onceki}” şubesinin adı boş bırakılamaz (silmek için “Şube sil”i kullanın).")
            continue
        # önceki sürümden kalan benzer adlı iki şube, adları değişmiyorsa öbür şubelerin kaydını engellemez
        if any(g.ad_anahtari(ad) == g.ad_anahtari(x["ad"]) and (ad == x["ad"] or not (onceki == ad and x["ayni"])) for x in yeni):
            raise ValueError(f"“{ad}” adı iki kez yazılmış; her şubenin adı farklı olmalı.")
        if g.ad_anahtari(ad).startswith(g.ad_anahtari(BELIRSIZ_ONEK)):
            raise ValueError("Şube adı “Şubesi belirsiz” ile başlayamaz.")
        yer = {k: " ".join(str((s.get("yer") or {}).get(k) or "").split()) for k in ("il", "ilce", "mahalle", "acik")}
        yeni.append({"ad": ad, "ayni": onceki == ad, "kelimeler": kelime_listesi(s.get("kelimeler")), "yer": yer,
                     "zayif": (eski.get(onceki) or {}).get("zayif", [])})
        if onceki and onceki != ad:
            adlar.append((onceki, ad))
    kalan = [t for a, t in eski.items() if a not in {s.get("eski") for s in satirlar}]
    if not yeni and not kalan:
        raise ValueError("En az bir şube adı yazın.")
    for t in yeni:
        var = None if t["ayni"] else next((k["ad"] for k in kalan if g.ad_anahtari(k["ad"]) == g.ad_anahtari(t["ad"])), None)
        if var:
            raise ValueError(f"Bu kurumun “{var}” adında bir şubesi zaten var; farklı bir ad verin.")
    import birim_ad
    yaz = lambda v: json.dumps(v, ensure_ascii=False)      # noqa: E731

    def tanimlari_yaz(c):
        c.execute("DELETE FROM sube_kurallari WHERE vkn = ?", [vkn])
        for t in kalan + yeni:
            c.execute("INSERT INTO sube_kurallari (vkn, sube, merkez, ifade, adres, zayif, temizle, logo, yer) "
                      "VALUES (?, ?, 0, ?, '[]', ?, '[]', '[]', ?)", [vkn, t["ad"], yaz(t["kelimeler"]), yaz(t["zayif"]), yaz(t["yer"])])

    def baglari_yaz(c):
        for onceki, ad in adlar:
            c.execute("UPDATE sube_serileri SET sube = ? WHERE vkn = ? AND sube = ?", [ad, vkn, onceki])
            c.execute("UPDATE sube_firmalari SET sube = ? WHERE vkn = ? AND sube = ?", [ad, vkn, onceki])
    adi_degisen = {ad for _, ad in adlar}
    kalan_not = birim_ad.degistir(con, adlar, vkn, [t["ad"] for t in yeni if t["ad"] not in eski and t["ad"] not in adi_degisen], tanimlari_yaz, baglari_yaz)
    vt.gunluk(con, "Şube tanımları kaydedildi", vkn, ", ".join(eski) or None, ", ".join(t["ad"] for t in kalan + yeni))
    for onceki, ad in adlar:                 # yedekten dönüşte şubenin o günkü adı buradan bulunur (birim_ad.subelerin_eski_adi)
        vt.gunluk(con, birim_ad.SUBE_ADI_ISLEMI, vkn, onceki, ad)
    vt.veri_degisti(con)
    return kalan_not


def sube_sil(con, vkn, ad):
    """Şubeyi siler. Başka şube kalıyorsa o şubenin faturaları (elle atanmışlar dahil – şube artık yok) “Şubesi belirsiz” olur; bağlı
    seri eşlemesi ve firma kuralları silinir. Son şube silinirse kurum şubesiz olur: bütün faturaları bu adla tek kurum olarak kalır.
    Dönen: şubesi değişen alış faturası sayısı."""
    vt = _vt()
    adlar = sube_adlari(con, vkn)
    if ad not in adlar:
        raise ValueError("Bu şube bulunamadı.")
    belirsiz = belirsiz_adi(con, vkn, adlar)
    if len(adlar) > 1:
        etkilenen, yeni_ad = con.execute("SELECT uuid FROM faturalar WHERE alici_vkn = ? AND birim = ?", [vkn, ad]).fetchall(), belirsiz
    else:
        etkilenen, yeni_ad = con.execute("SELECT uuid FROM faturalar WHERE alici_vkn = ? AND birim <> ?", [vkn, ad]).fetchall(), ad
    vt.kapali_ay_denetle(con, [u for u, in etkilenen], "şube silme", birim=yeni_ad)
    if con.in_transaction:
        con.commit()
    con.execute("BEGIN IMMEDIATE")
    try:
        con.execute("DELETE FROM sube_kurallari WHERE vkn = ? AND sube = ?", [vkn, ad])
        con.execute("DELETE FROM sube_serileri WHERE vkn = ? AND sube = ?", [vkn, ad])
        con.execute("DELETE FROM sube_firmalari WHERE vkn = ? AND sube = ?", [vkn, ad])
        if len(adlar) > 1:
            hedef, kaynak, kosul = belirsiz, vt.KAYNAK_BELIRSIZ, "birim = ?"
            deger = [ad]
            satis_kaynak = vt.KAYNAK_BELIRSIZ
        else:
            # kurum şubesiz olur: bütün faturaları (belirsiz kalanlar dahil) bu ada, “alıcı unvanı” dayanağıyla
            hedef, kaynak, kosul, deger = ad, "alıcı unvanı", "1 = 1", []
            satis_kaynak = vt.KAYNAK_SATICI
            con.execute("INSERT OR REPLACE INTO kurum_adlari (vkn, ad) VALUES (?, ?)", [vkn, ad])
        uuidler = [r[0] for r in con.execute(f"SELECT uuid FROM faturalar WHERE alici_vkn = ? AND {kosul}", [vkn] + deger)]
        for u in uuidler:
            con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [hedef, kaynak, u])
            con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [hedef, u])
        con.execute(f"UPDATE satis_faturalar SET birim = ?, birim_kaynak = ? WHERE satici_vkn = ? AND {kosul}",
                    [hedef, satis_kaynak, vkn] + deger)
        con.commit()
    except BaseException:
        con.rollback()
        raise
    vt.gunluk(con, "Şube silindi", vkn, ad, "kurum şubesiz" if len(adlar) == 1 else belirsiz)
    vt.veri_degisti(con)
    return len(uuidler)


# ======================================================= fatura serisi / firma kuralı
def seriler(con, vkn):
    """Kurumun satış faturalarında görülen seriler: [(seri, fatura sayısı, eşlenen şube ya da None)] – çoktan aza."""
    sayac = collections.Counter(seri(no) for (no,) in con.execute("SELECT fatura_no FROM satis_faturalar WHERE satici_vkn = ?", [vkn]))
    sayac.pop(None, None)
    esle = dict(con.execute("SELECT seri, sube FROM sube_serileri WHERE vkn = ?", [vkn]))
    return [(s, n, esle.get(s)) for s, n in sayac.most_common()]


def seri_yaz(con, vkn, eslemeler):
    """eslemeler: {seri: şube adı ya da '' (karışık – metne bak)}. Commit eder."""
    adlar = set(sube_adlari(con, vkn))
    for s, ad in eslemeler.items():
        if ad and ad not in adlar:
            raise ValueError(f"“{ad}” bu kurumun şubelerinden biri değil.")
    con.execute("DELETE FROM sube_serileri WHERE vkn = ?", [vkn])
    con.executemany("INSERT INTO sube_serileri (vkn, seri, sube) VALUES (?, ?, ?)",
                    [(vkn, s, ad or KARISIK) for s, ad in eslemeler.items()])
    con.commit()
    _vt().gunluk(con, "Fatura serisi eşlemesi", vkn, None, "; ".join(f"{s} → {ad or 'metne bak'}" for s, ad in eslemeler.items()))


def firma_kurallari(con, vkn=None):
    """[(vkn, satıcı vkn, firma adı, şube, fatura sayısı, metinle çelişen)]."""
    vt = _vt()
    sonuc = []
    for v, s, ad, sube in con.execute(
            "SELECT k.vkn, k.satici_vkn, COALESCE(sa.unvan, k.satici_vkn), k.sube FROM sube_firmalari k LEFT JOIN saticilar sa "
            "ON sa.vkn = k.satici_vkn" + (" WHERE k.vkn = ?" if vkn else "") + " ORDER BY 3", [vkn] if vkn else []):
        n, celisen = con.execute("SELECT COUNT(*), SUM(birim_kaynak = ? AND birim <> ?) FROM faturalar WHERE alici_vkn = ? AND satici_vkn = ?",
                                 [vt.KAYNAK_METIN, sube, v, s]).fetchone()
        sonuc.append((v, s, ad, sube, n or 0, celisen or 0))
    return sonuc


def firma_kurali_sil(con, vkn, satici_vkn):
    con.execute("DELETE FROM sube_firmalari WHERE vkn = ? AND satici_vkn = ?", [vkn, satici_vkn])
    con.commit()
    _vt().gunluk(con, "Firma → şube kuralı silindi", vkn, satici_vkn, None)


# =============================================================== belirsiz faturalar
def belirsiz_sayisi(con):
    vt = _vt()
    return (con.execute("SELECT COUNT(*) FROM faturalar WHERE birim_kaynak = ?", [vt.KAYNAK_BELIRSIZ]).fetchone()[0]
            + con.execute("SELECT COUNT(*) FROM satis_faturalar WHERE birim_kaynak = ?", [vt.KAYNAK_BELIRSIZ]).fetchone()[0])


def belirsizleri_ata(con, tablo, uuidler, sube, firma_kurali=False):
    """Seçilen “Şubesi belirsiz” faturaları şubeye yazar (elle atama). tablo: "alis" | "satis". firma_kurali (yalnız alış): seçilen
    faturaların firmaları için “bu firmanın faturaları hep bu şubeye” kuralı yazılır ve o firmaların öbür belirsiz faturaları da kurala
    göre bu şubeye geçer. Dönen: (yazılan, kuralla ayrıca geçen)."""
    vt = _vt()
    t = "faturalar" if tablo == "alis" else "satis_faturalar"
    vkn_alan = "alici_vkn" if tablo == "alis" else "satici_vkn"
    satirlar = []
    for u in uuidler:
        r = con.execute(f"SELECT uuid, {vkn_alan}, {'satici_vkn' if tablo == 'alis' else 'NULL'} FROM {t} WHERE uuid = ?", [u]).fetchone()
        if r:
            satirlar.append(r)
    for _, v, _ in satirlar:
        if sube not in sube_adlari(con, v):
            raise ValueError(f"“{sube}” bu faturanın kurumunun şubelerinden biri değil.")
    if tablo == "alis":
        vt.kapali_ay_denetle(con, [u for u, _, _ in satirlar], "şube ataması", birim=sube)
    if con.in_transaction:
        con.commit()
    con.execute("BEGIN IMMEDIATE")
    ek = 0
    try:
        for u, _, _ in satirlar:
            con.execute(f"UPDATE {t} SET birim = ?, birim_kaynak = 'elle' WHERE uuid = ?", [sube, u])
            if tablo == "alis":
                con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [sube, u])
        if firma_kurali and tablo == "alis":
            for v, s in {(v, s) for _, v, s in satirlar if s}:
                con.execute("INSERT OR REPLACE INTO sube_firmalari (vkn, satici_vkn, sube, zaman) VALUES (?, ?, ?, datetime('now', 'localtime'))",
                            [v, s, sube])
                for (u,) in con.execute("SELECT uuid FROM faturalar WHERE alici_vkn = ? AND satici_vkn = ? AND birim_kaynak IN (?, ?)",
                                        [v, s, vt.KAYNAK_BELIRSIZ, vt.KAYNAK_GECMIS]).fetchall():
                    if vt.kapali_ayin_faturalari(con, [u], sube):
                        continue                        # kapalı ayın faturası bugünkü şubesinde kalır
                    con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [sube, vt.KAYNAK_FIRMA, u])
                    con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [sube, u])
                    ek += 1
        con.commit()
    except BaseException:
        con.rollback()
        raise
    vt.gunluk(con, "Şubesi belirsiz faturalar şubeye yazıldı", f"{len(satirlar)} fatura", None,
              sube + (" (firma kuralıyla)" if firma_kurali and tablo == "alis" else ""))
    vt.veri_degisti(con)
    return len(satirlar), ek


# ===================================================================== tamamlama
def tamamla(con, vkn=None):
    """_tamamla; kapalı ayın faturası bugünkü şubesinde kalır (vt.kapali_ay_koru)."""
    with _vt().kapali_ay_koru(con) as korunan:
        n = _tamamla(con, vkn)
    return max(0, n - korunan[0])


def _tamamla(con, vkn=None):
    """Firmanın geçmişinden tamamlama: şubesi belirsiz alış faturası, aynı firmanın KESİNLEŞMİŞ (metinle, firma kuralıyla ya da elle
    ayrılmış ya da şube listesinden verilmiş) faturalarının en az TAMAMLAMA_EN_AZ tanesi var ve en az TAMAMLAMA_ORANI kadarı aynı şubedeyse o şubeye yazılır
    (“firmanın geçmişi”). Daha önce böyle doldurulmuş fatura koşul artık tutmuyorsa yeniden belirsiz olur. Dönen: tamamlanan sayı."""
    vt = _vt()
    dolan = 0
    for v, liste in tanimlar(con, vkn).items():
        if len(liste) < 2:
            continue
        belirsiz = belirsiz_adi(con, v, [t["ad"] for t in liste])
        dagilim = collections.defaultdict(collections.Counter)
        for s, b, n in con.execute("SELECT satici_vkn, birim, COUNT(*) FROM faturalar WHERE alici_vkn = ? AND birim_kaynak IN (?, ?, ?, 'elle') "
                                   "GROUP BY 1, 2", [v, vt.KAYNAK_METIN, vt.KAYNAK_FIRMA, vt.KAYNAK_LISTE]):
            dagilim[s][b] += n
        for u, s, simdi, kaynak in con.execute("SELECT uuid, satici_vkn, birim, birim_kaynak FROM faturalar WHERE alici_vkn = ? "
                                               "AND birim_kaynak IN (?, ?)", [v, vt.KAYNAK_BELIRSIZ, vt.KAYNAK_GECMIS]).fetchall():
            hedef, yeni_kaynak = belirsiz, vt.KAYNAK_BELIRSIZ
            c = dagilim.get(s)
            if c:
                sube, n = c.most_common(1)[0]
                if sum(c.values()) >= TAMAMLAMA_EN_AZ and n >= TAMAMLAMA_ORANI * sum(c.values()):
                    hedef, yeni_kaynak = sube, vt.KAYNAK_GECMIS
            if (hedef, yeni_kaynak) != (simdi, kaynak):
                con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [hedef, yeni_kaynak, u])
                con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [hedef, u])
            dolan += yeni_kaynak == vt.KAYNAK_GECMIS
    con.commit()
    return dolan


# ================================================================ yeniden ayırma
def _dosyadan(con, vkn, satirlar, ilerleme=None):
    """Dosyası hâlâ bulunabilen alış faturalarını yeniden okur: {uuid: okunan fatura}. Aynı dış dosya (ZIP) bir kez açılır; okunamayan
    dosya atlanır."""
    import fatura_gorunum
    from fatura_parser import dosyadan_oku
    vt = _vt()
    dosyalar = collections.defaultdict(set)
    for uuid, dosya_adi in satirlar:
        if not dosya_adi:
            continue
        try:
            dis, _ = fatura_gorunum.dosya_bul(con, dosya_adi)
        except fatura_gorunum.GorunumYok:
            continue
        dosyalar[str(dis)].add(uuid)
    okunan = {}
    for sira, (yol, uuidler) in enumerate(dosyalar.items(), start=1):
        if ilerleme:
            ilerleme(sira / len(dosyalar), f"Faturalar dosyalarından yeniden okunuyor: {sira} / {len(dosyalar)} dosya")
        try:
            with open(yol, "rb") as f:
                veri = f.read()
            for parca in dosyadan_oku(yol, veri):
                for fatura in parca["faturalar"]:
                    if fatura.get("uuid") in uuidler:
                        if fatura.get("alici_vkn") != vkn and fatura.get("satici_vkn") == vkn:
                            fatura = vt.Kaydedici.iadeyi_cevir(fatura)       # kurumun tedarikçiye kestiği iade: taraflar çevrilmişti
                        if fatura.get("alici_vkn") == vkn:
                            okunan[fatura["uuid"]] = fatura
        except Exception:
            continue
    return okunan


def kayittan_bolumler(con, tablo, uuid):
    """Saklı metni olmayan eski fatura için veri tabanındaki bilgiden kurum tarafı metin: unvan + satır açıklamaları."""
    if tablo == "alis":
        r = con.execute("SELECT alici_unvan FROM faturalar WHERE uuid = ?", [uuid]).fetchone()
        satir = con.execute("SELECT mal_adi, ham_ad, aciklama FROM satirlar WHERE fatura_uuid = ? ORDER BY sira", [uuid]).fetchall()
    else:
        r = con.execute("SELECT satici_unvan FROM satis_faturalar WHERE uuid = ?", [uuid]).fetchone()
        satir = con.execute("SELECT mal_adi, aciklama FROM satis_satirlar WHERE fatura_uuid = ? ORDER BY sira", [uuid]).fetchall()
    b = {x: [] for x in BOLUMLER}
    b["r"] = jetonlar(r[0] if r else "")
    gorulen = set()
    for s in satir:
        m = " ".join(x for x in s if x)
        if m and m not in gorulen:
            gorulen.add(m)
            b["s"] += jetonlar(m)
    return b


def ek_sozluk(con, vkn):
    """Satış notundan saklanabilecek kurum kelimeleri: şube tanımlarının kelimeleri."""
    sonuc = set()
    for t in tanimlar(con, vkn).get(vkn, []):
        for k, _, _ in ipuclari(t):
            sonuc.update(k)
    return sonuc


def subelere_ayir(con, vkn, dosyadan=True, ilerleme=None):
    """Kurumun kayıtlı faturalarını şube tanımlarına göre yeniden ayırır. Elle atanmış ve şube listesinden verilmiş faturalara dokunulmaz.
    Kaynak sırası: (1) dosyası bulunabilen alış faturası yeniden okunur; (2) yüklenirken saklanan kurum tarafı metin; (3) o da yoksa
    veri tabanındaki unvan ve satır açıklamaları – bunlarla şube bulunamazsa fatura bugünkü şubesinde kalır (bugünkü adı bir şubeyse),
    değilse “Şubesi belirsiz” olur. Sonda firmanın geçmişinden tamamlama yapılır. İlk ayırmada kurumun bugünkü adına bağlı bilgiler
    (kurum bilgileri, personel, bütçe planı…) bugünkü ad bir şube adı değilse ilk şubeye geçer; ikisinin aynı ayı ayrı ayrı kapatılmışsa ValueError
    (kapalı ayın saklanan rakamı değişmez, V.1.2.1).
    Dönen: {"toplam", "degisen", "elle", "liste", "dosyadan", "metinden", "kayittan", "korunan", "belirsiz", "tamamlanan", "firma",
            "satis", "satis_degisen", "satis_belirsiz", "seri", "celiski"}."""
    vt = _vt()
    sonuc = dict(toplam=0, degisen=0, elle=0, liste=0, dosyadan=0, metinden=0, kayittan=0, korunan=0, belirsiz=0, tamamlanan=0, firma=0,
                 satis=0, satis_degisen=0, satis_belirsiz=0, seri=0, celiski=0)
    liste = tanimlar(con, vkn).get(vkn, [])
    if not liste:
        return sonuc
    adlar = [t["ad"] for t in liste]
    eski_ad = kurum_adi(con, vkn)

    def adi_sabitle(c):          # kurumun adı sabitlenir (şubesi belirsiz faturaların adı ayırmadan sonra da aynı kalsın)
        if eski_ad:
            c.execute("INSERT OR IGNORE INTO kurum_adlari (vkn, ad) VALUES (?, ?)", [vkn, eski_ad])
    if eski_ad and eski_ad not in adlar and not con.execute(
            "SELECT 1 FROM faturalar WHERE alici_vkn = ? AND birim_kaynak NOT IN ('alıcı unvanı', 'elle', ?) LIMIT 1", [vkn, vt.KAYNAK_LISTE]).fetchone():
        import birim_ad          # ilk ayırma: kurumun bugünkü adına bağlı bilgiler ilk şubeye (yalnız yazılışı farklı aynı adlı şube varsa ona)
        hedef = next((a for a in adlar if g.ad_anahtari(a) == g.ad_anahtari(eski_ad)), adlar[0])
        if birim_ad.degistir(con, [(eski_ad, hedef)], vkn, once=adi_sabitle, ayirma=True) == birim_ad.YAZILAMADI:
            raise ValueError(birim_ad.YAZILAMADI + " Faturalar henüz şubelere ayrılmadı; ad değişikliği tamamlanınca “Şubelere ayır”a yeniden basın.")
    adi_sabitle(con)
    with vt.kapali_ay_koru(con) as kapali:
        satirlar, korunan = _ayir(con, vkn, vt, sonuc, liste, adlar, dosyadan, ilerleme)
    sonuc["kapali"] = kapali[0]
    return _ayir_sonu(con, vkn, vt, sonuc, satirlar, korunan)


def _ayir(con, vkn, vt, sonuc, liste, adlar, dosyadan, ilerleme):
    """subelere_ayir'in işi (kapalı ay koruması içinde çalışır)."""
    sozluk = ek_sozluk(con, vkn)
    bulucu = vt.SubeBulucu(con)
    # ---- alış
    satirlar = con.execute("SELECT uuid, dosya_adi, sube_metin, birim, birim_kaynak, satici_vkn FROM faturalar WHERE alici_vkn = ?",
                           [vkn]).fetchall()
    sonuc["toplam"] = len(satirlar)
    korunan = ("elle", vt.KAYNAK_LISTE)              # elle atanmış ve şube listesinden verilmiş (09.12.2026) faturaya dokunulmaz
    okunan = _dosyadan(con, vkn, [(u, d) for u, d, _, _, k, _ in satirlar if k not in korunan], ilerleme) if dosyadan else {}
    bol, kaynak_turu = {}, {}
    for u, _, sakli, _, k, _ in satirlar:
        if k in korunan:
            continue
        if u in okunan:
            bol[u] = kurum_bolumleri(okunan[u], "alis")
            kaynak_turu[u] = "dosyadan"
            yeni_metin = sakla(bol[u], "alis")
            if yeni_metin and yeni_metin != sakli:
                con.execute("UPDATE faturalar SET sube_metin = ? WHERE uuid = ?", [yeni_metin, u])
        elif sakli:
            bol[u], kaynak_turu[u] = oku(sakli), "metinden"
        else:
            bol[u], kaynak_turu[u] = kayittan_bolumler(con, "alis", u), "kayittan"
    es = Eslestirici(liste, istatistik(bol.values()))
    bulucu.eslestirici_ver(vkn, "alis", es)
    for u, _, _, birim, k, satici in satirlar:
        if k in korunan:
            sonuc["elle" if k == "elle" else "liste"] += 1
            continue
        sonuc[kaynak_turu[u]] += 1
        yeni, yeni_kaynak = bulucu.alis_karari(vkn, satici, bol[u])
        if yeni_kaynak == vt.KAYNAK_BELIRSIZ and kaynak_turu[u] == "kayittan" and birim in adlar:
            sonuc["korunan"] += 1
            continue                                   # bilgi yok ama daha önce bir şubeye ayrılmış: bugünkü şubesinde kalır
        if (yeni, yeni_kaynak) != (birim, k):
            con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [yeni, yeni_kaynak, u])
        if yeni != birim:
            con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [yeni, u])
    # ---- satış
    sat = con.execute("SELECT uuid, fatura_no, sube_metin, birim, birim_kaynak FROM satis_faturalar WHERE satici_vkn = ?", [vkn]).fetchall()
    bol_s = {u: (oku(s) if s else kayittan_bolumler(con, "satis", u)) for u, _, s, _, k in sat if k != "elle"}
    es_s = Eslestirici(liste, istatistik(bol_s.values()))
    bulucu.eslestirici_ver(vkn, "satis", es_s)
    for u, no, sakli, birim, k in sat:
        sonuc["satis"] += 1
        if k == "elle":
            continue
        yeni, yeni_kaynak = bulucu.satis_karari(vkn, no, bol_s[u])
        if yeni_kaynak == vt.KAYNAK_BELIRSIZ and not sakli and birim in adlar:
            continue
        if (yeni, yeni_kaynak) != (birim, k):
            con.execute("UPDATE satis_faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [yeni, yeni_kaynak, u])
            sonuc["satis_degisen"] += yeni != birim
    con.commit()
    sonuc["celiski"] = bulucu.celiski
    return satirlar, korunan


def _ayir_sonu(con, vkn, vt, sonuc, satirlar, korunan):
    """Firmanın geçmişinden tamamlama, sayılar ve günlük."""
    sonuc["tamamlanan"] = tamamla(con, vkn)
    simdi = dict(con.execute("SELECT uuid, birim FROM faturalar WHERE alici_vkn = ?", [vkn]).fetchall())
    sonuc["degisen"] = sum(1 for u, _, _, b, k, _ in satirlar if k not in korunan and simdi.get(u, b) != b)
    sonuc["belirsiz"] = con.execute("SELECT COUNT(*) FROM faturalar WHERE alici_vkn = ? AND birim_kaynak = ?",
                                    [vkn, vt.KAYNAK_BELIRSIZ]).fetchone()[0]
    sonuc["firma"] = con.execute("SELECT COUNT(*) FROM faturalar WHERE alici_vkn = ? AND birim_kaynak = ?",
                                 [vkn, vt.KAYNAK_FIRMA]).fetchone()[0]
    sonuc["satis_belirsiz"] = con.execute("SELECT COUNT(*) FROM satis_faturalar WHERE satici_vkn = ? AND birim_kaynak = ?",
                                          [vkn, vt.KAYNAK_BELIRSIZ]).fetchone()[0]
    sonuc["seri"] = con.execute("SELECT COUNT(*) FROM satis_faturalar WHERE satici_vkn = ? AND birim_kaynak = ?",
                                [vkn, vt.KAYNAK_SERI]).fetchone()[0]
    vt.gunluk(con, "Şubelere ayrıldı", vkn, None, ozet(sonuc)[:300])
    vt.veri_degisti(con)
    return sonuc


def ozet(s):
    """subelere_ayir sonucunun sade Türkçe özeti (ekranda gösterilir)."""
    parca = [f"{s['toplam']} alış faturasından {s['degisen']} tanesinin şubesi değişti"]
    if s["dosyadan"]:
        parca.append(f"{s['dosyadan']} fatura dosyasından yeniden okundu")
    if s["metinden"]:
        parca.append(f"{s['metinden']} fatura yüklenirken saklanan kurum bilgisiyle ayrıldı")
    if s["korunan"]:
        parca.append(f"{s['korunan']} faturanın dosyası ve saklı bilgisi olmadığı için bugünkü şubesinde kaldı")
    if s["tamamlanan"]:
        parca.append(f"{s['tamamlanan']} fatura aynı firmanın şubesi belli faturalarına bakılarak tamamlandı")
    if s["firma"]:
        parca.append(f"{s['firma']} fatura firma kuralıyla ayrıldı")
    if s.get("kapali"):
        parca.append(_vt().kapali_korunan_notu(s["kapali"]))
    if s["elle"]:
        parca.append(f"elle atanmış {s['elle']} faturaya dokunulmadı")
    if s.get("liste"):
        parca.append(f"şube listesinden verilmiş {s['liste']} faturaya dokunulmadı")
    if s["belirsiz"]:
        parca.append(f"{s['belirsiz']} alış faturasının şubesi belirsiz (Faturalar › Şubesi belirsiz faturalar)")
    if s["satis"]:
        parca.append(f"{s['satis']} satış faturasından {s['satis_degisen']} tanesinin şubesi değişti"
                     + (f", {s['seri']} tanesi fatura serisinden" if s["seri"] else "")
                     + (f", {s['satis_belirsiz']} tanesinin şubesi belirsiz" if s["satis_belirsiz"] else ""))
    if s["celiski"]:
        parca.append(f"{s['celiski']} faturada metin firma kuralından farklı şubeyi gösteriyor (metne uyuldu)")
    return "; ".join(parca) + "."


def onceden_ayrilmis(con):
    """Faturaları önceki sürümde şubelere ayrılmış ama şubeleri henüz tanımlanmamış kurumlar: [(vkn, ad, fatura sayısı)]. Ekranda
    “şubelerinizi tanımlayın” notu için."""
    vt = _vt()
    eski = (vt.KAYNAK_METIN, vt.KAYNAK_GECMIS, vt.KAYNAK_MERKEZ, vt.KAYNAK_KARISIK)
    return [(v, kurum_adi(con, v), n) for v, n in con.execute(
        "SELECT alici_vkn, SUM(birim_kaynak IN (?, ?, ?, ?)) AS n FROM faturalar WHERE alici_vkn <> '' "
        "AND alici_vkn NOT IN (SELECT vkn FROM sube_kurallari) GROUP BY alici_vkn HAVING n > 0 ORDER BY alici_vkn", eski)]


# ======================================================= adres örnekleri (yalnız bilgi)
# Kurumun KENDİ tarafındaki adresler (alışta alıcı / teslimat, satışta satıcı) faturalardan sayılır; Şubeler ekranında “faturalarınızda
# şu adresler de görülüyor” bilgisi olarak gösterilir. Hiçbir zaman kendiliğinden şube ayırmaz.
_TUR_KELIMELERI = frozenset(
    "mah mahallesi mahalle cad caddesi cadde sok sokak sokagi bulvari bulvar blv bul numara kat daire apt apartmani blok "
    "sitesi site turkiye posta kodu merkez ilce ili koyu mevkii mevki karsisi yani uzeri kapi".split())
_MAHALLE = ("mah", "mahallesi", "mahalle", "mh")


def _kelimeler(metin):
    sonuc = []
    for parca in g.sadelestir(metin).split():
        if "@" in parca or "www." in parca or len(parca) > 60:
            continue
        for k in re.findall(r"[a-z0-9]+", parca):
            if len(k) < 3 or any(c.isdigit() for c in k) or k in _TUR_KELIMELERI:
                continue
            if k not in sonuc:
                sonuc.append(k)
    return sonuc


def _ad_yaz(metin):
    return " ".join(tr_baslik(k) for k in re.findall(r"[^\W\d_]+", metin or "")[:3])


def _mahalle(acik):
    kelimeler = re.findall(r"[^\s,;/]+", acik or "")
    for i in range(1, len(kelimeler)):
        if g.sadelestir(kelimeler[i]).strip(".:") in _MAHALLE:
            ad = _ad_yaz(kelimeler[i - 1])
            if len(ad) >= 3:
                return ad
    return ""


def adres_imzasi(parca):
    """parca: {"acik", "ilce", "il"} → ("adres", imza, örnek, bilgi) ya da None. Örnek yalnız mahalle / ilçe adıdır."""
    if not parca:
        return None
    bolge = _kelimeler(f"{parca.get('ilce') or ''} {parca.get('il') or ''}")
    sokak = [k for k in _kelimeler(parca.get("acik")) if k not in bolge]
    if not sokak and not bolge:
        return None
    mah, ilce = _mahalle(parca.get("acik")), _ad_yaz(parca.get("ilce"))
    ornek = " / ".join(x for x in (f"{mah} Mah." if mah else "", ilce) if x)
    return ("adres", " ".join(sorted(sokak)) + "|" + " ".join(sorted(bolge)), ornek, {"mah": mah, "ilce": ilce})


def _kurum_vkn(v):
    return isinstance(v, str) and len(v) == 10 and v.isdigit()


def alis_imzalari(fatura):
    if not _kurum_vkn(fatura.get("alici_vkn")):
        return []
    sonuc = []
    for parca in (fatura.get("alici_adres_p"), fatura.get("teslim_adres_p")):
        a = adres_imzasi(parca)
        if a and all(a[1] != s[1] for s in sonuc):
            sonuc.append(a)
    return sonuc


def satis_imzalari(fatura):
    if not _kurum_vkn(fatura.get("satici_vkn")):
        return []
    a = adres_imzasi(fatura.get("satici_adres_p"))
    return [a] if a else []


def imza_yaz(con, vkn, yon, tarih, imzalar):
    """Adres örneklerini sayar (sayaç, ilk / son tarih) ve faturaya yazılacak numara listesini ("12,15") döndürür; yoksa None."""
    idler = []
    for tur, imza, ornek, bilgi in imzalar:
        satir = con.execute("SELECT id FROM sube_adaylari WHERE vkn = ? AND tur = ? AND imza = ?", [vkn, tur, imza]).fetchone()
        if satir:
            con.execute(f"UPDATE sube_adaylari SET {yon} = {yon} + 1, ilk = MIN(COALESCE(ilk, ?), ?), son = MAX(COALESCE(son, ?), ?) "
                        "WHERE id = ?", [tarih, tarih, tarih, tarih, satir[0]])
            idler.append(satir[0])
            continue
        if con.execute("SELECT COUNT(*) FROM sube_adaylari WHERE vkn = ?", [vkn]).fetchone()[0] >= ADAY_SINIRI:
            continue
        imlec = con.execute(
            "INSERT INTO sube_adaylari (vkn, tur, imza, ornek, kelimeler, alis, satis, ilk, son, durum) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'bilgi')",
            [vkn, tur, imza, ornek, json.dumps(bilgi, ensure_ascii=False), int(yon == "alis"), int(yon == "satis"), tarih, tarih])
        idler.append(imlec.lastrowid)
    return ",".join(str(i) for i in idler) or None


def adres_ornekleri(con, vkn, en_az=3, sinir=8):
    """Kurumun faturalarında görülen kendi adresleri (yalnız bilgi): [(“Mahalle Mah. / İlçe”, fatura sayısı)] – çoktan aza."""
    c = collections.Counter()
    for ornek, n in con.execute("SELECT ornek, alis + satis FROM sube_adaylari WHERE vkn = ? AND tur = 'adres'", [vkn]):
        if ornek:
            c[ornek] += n
    return [(o, n) for o, n in c.most_common() if n >= en_az][:sinir]


def artik_adaylari_sil(con):
    """Faturası kalmayan vergi numaralarının adres örneklerini siler."""
    con.execute("DELETE FROM sube_adaylari WHERE vkn NOT IN (SELECT alici_vkn FROM faturalar WHERE alici_vkn IS NOT NULL) "
                "AND vkn NOT IN (SELECT satici_vkn FROM satis_faturalar WHERE satici_vkn IS NOT NULL)")


def faturalar_silindi(con):
    """Bütün faturalar silinince adres örnekleri de silinir (şube tanımları, seri eşlemesi ve firma kuralları korunur)."""
    con.execute("DELETE FROM sube_adaylari")
