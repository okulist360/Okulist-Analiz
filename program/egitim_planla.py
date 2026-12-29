# Tüm hakları Dijital Eğitim'e aittir.
import random
import time


ZORLAMA_SINIRI = 12
IKINCI_SANS = (2, 4)
ISRAR = ((ZORLAMA_SINIRI, IKINCI_SANS, 400), (1000, (4, 200), 400))


class Birim:
    __slots__ = ("id", "ogretmenler", "siniflar", "derslikler", "uzunluk", "anahtarlar", "kilit", "kartlar", "gevsek", "zil")

    def __init__(self, id, ogretmenler, siniflar, uzunluk, anahtarlar, derslikler=(), kilit=None, kartlar=(), gevsek=False, zil=0):
        self.id, self.ogretmenler, self.siniflar = id, tuple(ogretmenler), tuple(siniflar)
        self.derslikler, self.uzunluk, self.anahtarlar = tuple(d for d in derslikler if d), int(uzunluk), tuple(anahtarlar)
        self.kilit, self.kartlar, self.gevsek, self.zil = kilit, tuple(kartlar), gevsek, int(zil or 0)


def saat_sayilari(S):
    return {int(z): int(n) for z, n in S.items()} if isinstance(S, dict) else {0: int(S)}


class _Durum:
    def __init__(self, G, S, kapali_ogr, kapali_sin, max_ogr, max_sin, cak_ogr=None, cak_oda=None):
        self.Sz = saat_sayilari(S)
        self.G, self.S = G, max(self.Sz.values())
        self.cak_ogr, self.cak_oda = cak_ogr or {}, cak_oda or {}
        self.kapali_ogr, self.kapali_sin, self.max_ogr, self.max_sin = kapali_ogr, kapali_sin, max_ogr, max_sin
        self.ogr, self.sin, self.oda = {}, {}, {}
        self.yuk_ogr, self.yuk_sin, self.gun_anahtar = {}, {}, {}
        self.yer = {}

    def duragan_uygun(self, u, g, s):
        if s + u.uzunluk > self.Sz.get(u.zil, 0):
            return False
        for i in range(u.zil * 100 + s, u.zil * 100 + s + u.uzunluk):
            if any((t, g, i) in self.kapali_ogr for t in u.ogretmenler) or any((c, g, i) in self.kapali_sin for c in u.siniflar):
                return False
        return True

    def catisanlar(self, u, g, s, birimler):
        c = set()
        for i in range(u.zil * 100 + s, u.zil * 100 + s + u.uzunluk):
            for t in u.ogretmenler:
                v = self.ogr.get((t, g, i))
                if v is not None:
                    c.add(v)
            for k in u.siniflar:
                v = self.sin.get((k, g, i))
                if v is not None:
                    c.add(v)
            for d in u.derslikler:
                v = self.oda.get((d, g, i))
                if v is not None:
                    c.add(v)
            for i2 in self.cak_ogr.get(i, ()):
                for t in u.ogretmenler:
                    v = self.ogr.get((t, g, i2))
                    if v is not None:
                        c.add(v)
            for i2 in self.cak_oda.get(i, ()):
                for d in u.derslikler:
                    v = self.oda.get((d, g, i2))
                    if v is not None:
                        c.add(v)
        if not u.gevsek:
            for a in u.anahtarlar:
                c |= self.gun_anahtar.get((a, g), set())
        c.discard(u.id)
        for t in u.ogretmenler:
            sinir = self.max_ogr.get(t)
            if sinir:
                kalan = self.yuk_ogr.get((t, g), 0) - sum(birimler[v].uzunluk for v in c if t in birimler[v].ogretmenler)
                if kalan + u.uzunluk > sinir:
                    return None
        for k in u.siniflar:
            sinir = self.max_sin.get(k)
            if sinir:
                kalan = self.yuk_sin.get((k, g), 0) - sum(birimler[v].uzunluk for v in c if k in birimler[v].siniflar)
                if kalan + u.uzunluk > sinir:
                    return None
        return c

    def koy(self, u, g, s):
        for i in range(u.zil * 100 + s, u.zil * 100 + s + u.uzunluk):
            for t in u.ogretmenler:
                self.ogr[(t, g, i)] = u.id
            for k in u.siniflar:
                self.sin[(k, g, i)] = u.id
            for d in u.derslikler:
                self.oda[(d, g, i)] = u.id
        for t in u.ogretmenler:
            self.yuk_ogr[(t, g)] = self.yuk_ogr.get((t, g), 0) + u.uzunluk
        for k in u.siniflar:
            self.yuk_sin[(k, g)] = self.yuk_sin.get((k, g), 0) + u.uzunluk
        for a in u.anahtarlar:
            self.gun_anahtar.setdefault((a, g), set()).add(u.id)
        self.yer[u.id] = (g, s)

    def kaldir(self, u):
        g, s = self.yer.pop(u.id)
        for i in range(u.zil * 100 + s, u.zil * 100 + s + u.uzunluk):
            for t in u.ogretmenler:
                self.ogr.pop((t, g, i), None)
            for k in u.siniflar:
                self.sin.pop((k, g, i), None)
            for d in u.derslikler:
                self.oda.pop((d, g, i), None)
        for t in u.ogretmenler:
            self.yuk_ogr[(t, g)] -= u.uzunluk
        for k in u.siniflar:
            self.yuk_sin[(k, g)] -= u.uzunluk
        for a in u.anahtarlar:
            self.gun_anahtar[(a, g)].discard(u.id)

    def _gun_puani(self, tablo, kaynak, g, kapali, bastan):
        bos = 0
        for z, n in self.Sz.items():
            dolu = [i for i in range(z * 100, z * 100 + n) if (kaynak, g, i) in tablo]
            if dolu:
                ilk = z * 100 if bastan else dolu[0]
                bos += sum(1 for i in range(ilk, dolu[-1]) if (kaynak, g, i) not in tablo and (kaynak, g, i) not in kapali)
        return bos

    def yer_puani(self, u, g, s):
        p = 0
        for k in u.siniflar:
            p += 12 * self._gun_puani(self.sin, k, g, self.kapali_sin, True) + self.yuk_sin.get((k, g), 0) ** 2
        for t in u.ogretmenler:
            p += 3 * self._gun_puani(self.ogr, t, g, self.kapali_ogr, False)
        return p + s * 0.2


def planla(birimler, gun_sayisi, saat_sayisi, kapali_ogr=(), kapali_sin=(), max_ogr=None, max_sin=None, sure=12.0, tohum=1,
           cakisma_ogr=None, cakisma_oda=None, kapali_ogr_kesin=None):
    B = {u.id: u for u in birimler}
    bitis = time.monotonic() + sure
    kesin_ayri = bool(cakisma_ogr or cakisma_oda or kapali_ogr_kesin is not None)

    def durum(kesin=False):
        if kesin:
            return _Durum(gun_sayisi, saat_sayisi, set(kapali_ogr if kapali_ogr_kesin is None else kapali_ogr_kesin), set(kapali_sin),
                          dict(max_ogr or {}), dict(max_sin or {}))
        return _Durum(gun_sayisi, saat_sayisi, set(kapali_ogr), set(kapali_sin), dict(max_ogr or {}), dict(max_sin or {}), cakisma_ogr, cakisma_oda)

    def kilitlileri_koy(d):
        dk, sorun = (durum(True) if kesin_ayri else d), []
        for u in birimler:
            if u.kilit is not None:
                g, s = u.kilit
                sigar = 0 <= g < gun_sayisi and 0 <= s and s + u.uzunluk <= d.Sz.get(u.zil, 0)
                c = dk.catisanlar(u, g, s, B) if sigar and dk.duragan_uygun(u, g, s) else None
                if c is None or c:
                    sorun.append(u.id)
                else:
                    d.koy(u, g, s)
                    if dk is not d:
                        dk.koy(u, g, s)
        return sorun

    d0 = durum()
    adaylar = {u.id: [(g, s) for g in range(gun_sayisi) for s in range(d0.Sz.get(u.zil, 0)) if d0.duragan_uygun(u, g, s)] for u in birimler}
    toplam_tur = 0

    def dene(rs, zorlama_siniri, ikinci_sans, tur_siniri):
        nonlocal toplam_tur
        d = durum()
        kilit_sorunu = kilitlileri_koy(d)
        kilitli = {u.id for u in birimler if u.kilit is not None and u.id in d.yer}
        kuyruk = [u.id for u in birimler if u.id not in d.yer and u.id not in kilit_sorunu]
        if zorlama_siniri > ISRAR[0][0]:
            rs.shuffle(kuyruk)
        kuyruk.sort(key=lambda i: (len(adaylar[i]), -B[i].uzunluk, -len(B[i].siniflar) - len(B[i].ogretmenler)))
        ceza, tur_sayisi = {}, 0
        en_iyi, en_iyi_say = dict(d.yer), len(kuyruk) + 1
        imkansiz, birakilan, zorlama, ikinci = [], [], {}, 0

        def bos_yerlere_koy():
            for i in list(birakilan):
                bos = [(g, s) for g, s in adaylar[i] if d.catisanlar(B[i], g, s, B) == set()]
                if bos:
                    d.koy(B[i], *min(bos, key=lambda gs: (gs[1], gs[0])))
                    birakilan.remove(i)

        while (kuyruk or birakilan) and tur_sayisi < tur_siniri and time.monotonic() < bitis:
            if not kuyruk:
                bos_yerlere_koy()
                if not birakilan or ikinci >= ikinci_sans[0]:
                    break
                ikinci += 1
                for i in birakilan:
                    zorlama[i] = zorlama_siniri - ikinci_sans[1]
                kuyruk, birakilan = list(birakilan), []
            tur_sayisi += 1
            sec, sec_bos, sec_say = None, None, None
            for i in kuyruk[:40]:
                u = B[i]
                bos = [(g, s) for g, s in adaylar[i] if d.catisanlar(u, g, s, B) == set()]
                if sec is None or len(bos) < sec_say:
                    sec, sec_bos, sec_say = i, bos, len(bos)
                    if not bos:
                        break
            kuyruk.remove(sec)
            u = B[sec]
            if not adaylar[sec]:
                imkansiz.append(sec)
                continue
            if sec_bos:
                en = None
                for g, s in sec_bos:
                    d.koy(u, g, s)
                    p = d.yer_puani(u, g, s) + rs.random() * 0.5
                    d.kaldir(u)
                    if en is None or p < en[0]:
                        en = (p, g, s)
                d.koy(u, en[1], en[2])
            else:
                en = None
                for g, s in adaylar[sec]:
                    c = d.catisanlar(u, g, s, B)
                    if c is None or c & kilitli:
                        continue
                    p = sum(3 + ceza.get((v, d.yer[v]), 0) for v in c) + ceza.get((sec, (g, s)), 0) * 2 + rs.random()
                    if en is None or p < en[0]:
                        en = (p, g, s, c)
                if en is None:
                    imkansiz.append(sec)
                    continue
                if zorlama.get(sec, 0) >= zorlama_siniri:
                    birakilan.append(sec)
                    continue
                zorlama[sec] = zorlama.get(sec, 0) + 1
                for v in en[3]:
                    ceza[(v, d.yer[v])] = ceza.get((v, d.yer[v]), 0) + 1
                    d.kaldir(B[v])
                    kuyruk.append(v)
                d.koy(u, en[1], en[2])
                ceza[(sec, (en[1], en[2]))] = ceza.get((sec, (en[1], en[2])), 0) + 1
            kalan = len(kuyruk) + len(imkansiz) + len(birakilan)
            if kalan < en_iyi_say:
                en_iyi, en_iyi_say = dict(d.yer), kalan
                if kalan == 0:
                    break
        if not kuyruk:
            bos_yerlere_koy()
        toplam_tur += tur_sayisi
        if len(d.yer) < len(en_iyi):
            d = durum()
            kilitlileri_koy(d)
            for i, (g, s) in en_iyi.items():
                if i not in d.yer:
                    d.koy(B[i], g, s)
        kalan = [i for i in B if i not in d.yer]
        return d, kalan, kilit_sorunu, [i for i in imkansiz if i not in d.yer], \
            [i for i in kalan if i not in imkansiz and i not in kilit_sorunu]

    asiri, kacinilmaz = _sigmayanlar(birimler, gun_sayisi, d0.S)
    en, deneme = None, 0
    while True:
        zs, iks, carpan = ISRAR[min(deneme, len(ISRAR) - 1)]
        sonuc = dene(random.Random(tohum + 7919 * deneme), zs, iks, carpan * max(1, len(birimler)))
        deneme += 1
        if en is None or len(sonuc[1]) < len(en[1]):
            en = sonuc
        if not sonuc[1] or not sonuc[4] or time.monotonic() >= bitis:
            break
        if set(sonuc[4]) <= asiri and len(sonuc[4]) <= kacinilmaz:
            break
    d, kalan, kilit_sorunu, imkansiz, birakilan = en
    kilitli = {u.id for u in birimler if u.kilit is not None and u.id in d.yer}
    rs = random.Random(tohum)
    iyilesen = _iyilestir(d, B, adaylar, kilitli, rs, bitis) if not kalan else 0
    return dict(d.yer), kalan, {"tur": toplam_tur, "kilit_sorunu": kilit_sorunu, "iyilestirme": iyilesen, "imkansiz": imkansiz,
                                "birakilan": birakilan, "deneme": deneme, "sure_doldu": bool(kalan) and time.monotonic() >= bitis}


def _sigmayanlar(birimler, G, S):
    oda, anahtar = {}, {}
    for u in birimler:
        for x in u.derslikler:
            oda.setdefault(x, []).append(u)
        if not u.gevsek:
            for a in u.anahtarlar:
                anahtar.setdefault(a, []).append(u)
    asiri, en_az = set(), 0
    for liste in oda.values():
        fazla = sum(u.uzunluk for u in liste) - G * S
        if fazla > 0:
            asiri |= {u.id for u in liste if u.kilit is None}
            en_az += -(-fazla // max(u.uzunluk for u in liste))
    for liste in anahtar.values():
        if len(liste) > G:
            asiri |= {u.id for u in liste if u.kilit is None}
            en_az += len(liste) - G
    return asiri, en_az


def _cevre_puani(d, birimler_):
    sg, og, p = set(), set(), 0.0
    for u in birimler_:
        g, s = d.yer[u.id]
        p += s * 0.2
        for k in u.siniflar:
            sg.add((k, g))
        for t in u.ogretmenler:
            og.add((t, g))
    return p, sg, og


def _gunler_puani(d, sg, og):
    return sum(12 * d._gun_puani(d.sin, k, g, d.kapali_sin, True) + d.yuk_sin.get((k, g), 0) ** 2 for k, g in sg) \
        + sum(3 * d._gun_puani(d.ogr, t, g, d.kapali_ogr, False) for t, g in og)


def _iyilestir(d, B, adaylar, kilitli, rs, bitis):
    aday_kume = {i: set(a) for i, a in adaylar.items()}
    sira = [i for i in B if i not in kilitli and i in d.yer]
    iyilesen, degisti = 0, True
    while degisti and time.monotonic() < bitis:
        degisti = False
        rs.shuffle(sira)
        for i in sira:
            if time.monotonic() >= bitis:
                break
            u = B[i]
            g0, s0 = d.yer[i]
            p0 = d.yer_puani(u, g0, s0)
            d.kaldir(u)
            p_bos = sum(12 * d._gun_puani(d.sin, k, g0, d.kapali_sin, True) + d.yuk_sin.get((k, g0), 0) ** 2 for k in u.siniflar) \
                + sum(3 * d._gun_puani(d.ogr, t, g0, d.kapali_ogr, False) for t in u.ogretmenler)
            en = (p0 - p_bos, g0, s0)
            for g, s in adaylar[i]:
                if (g, s) == (g0, s0) or d.catisanlar(u, g, s, B) != set():
                    continue
                once = sum(12 * d._gun_puani(d.sin, k, g, d.kapali_sin, True) + d.yuk_sin.get((k, g), 0) ** 2 for k in u.siniflar) \
                    + sum(3 * d._gun_puani(d.ogr, t, g, d.kapali_ogr, False) for t in u.ogretmenler)
                d.koy(u, g, s)
                katki = d.yer_puani(u, g, s) - once
                d.kaldir(u)
                if katki < en[0] - 1e-9:
                    en = (katki, g, s)
            d.koy(u, en[1], en[2])
            if (en[1], en[2]) != (g0, s0):
                degisti, iyilesen = True, iyilesen + 1
        for i in sira:
            if time.monotonic() >= bitis:
                break
            u = B[i]
            g0, s0 = d.yer[i]
            for g, s in adaylar[i]:
                if (g, s) == (g0, s0):
                    continue
                c = d.catisanlar(u, g, s, B)
                if c is None or len(c) != 1:
                    continue
                v = B[next(iter(c))]
                if v.id in kilitli or (g0, s0) not in aday_kume[v.id]:
                    continue
                gv, sv = d.yer[v.id]
                e0, sg, og = _cevre_puani(d, (u, v))
                d.kaldir(u)
                d.kaldir(v)
                tamam = d.catisanlar(u, g, s, B) == set()
                if tamam:
                    d.koy(u, g, s)
                    tamam = d.catisanlar(v, g0, s0, B) == set()
                    if tamam:
                        d.koy(v, g0, s0)
                        e1, sg1, og1 = _cevre_puani(d, (u, v))
                        sg, og = sg | sg1, og | og1
                        sonra = e1 + _gunler_puani(d, sg, og)
                        d.kaldir(v)
                    d.kaldir(u)
                d.koy(u, g0, s0)
                d.koy(v, gv, sv)
                if not tamam:
                    continue
                once = e0 + _gunler_puani(d, sg, og)
                if sonra < once - 1e-9:
                    d.kaldir(u)
                    d.kaldir(v)
                    d.koy(u, g, s)
                    d.koy(v, g0, s0)
                    degisti, iyilesen = True, iyilesen + 1
                    break
    return iyilesen


_GUN_ADLARI = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def denetle(birimler, yerlesim, gun_sayisi, saat_sayisi, kapali_ogr=(), kapali_sin=(), max_ogr=None, max_sin=None, adlar=None,
            cakisma_ogr=None, cakisma_oda=None):
    kapali_ogr, kapali_sin, max_ogr, max_sin = set(kapali_ogr), set(kapali_sin), dict(max_ogr or {}), dict(max_sin or {})
    adlar = adlar or {}
    Sz, cak_ogr, cak_oda = saat_sayilari(saat_sayisi), cakisma_ogr or {}, cakisma_oda or {}
    ogr, sin, oda, yuk_o, yuk_s, anahtar, ihlal = {}, {}, {}, {}, {}, {}, []

    def ad_(tur, kid):
        a = (adlar.get(tur) or {}).get(kid)
        return str(a) if a else f"{_TUR_ADI[tur]} no {kid}"

    def gun_(g):
        return _GUN_ADLARI[g] if 0 <= g < len(_GUN_ADLARI) else f"{g + 1}. gün"

    def birim_(bid):
        return (adlar.get("birim") or {}).get(bid) or f"{bid}. ders kartı"

    for u in birimler:
        if u.id not in yerlesim:
            continue
        g, s = yerlesim[u.id]
        if not (0 <= g < gun_sayisi) or s < 0 or s + u.uzunluk > Sz.get(u.zil, 0):
            ihlal.append(f"{birim_(u.id)}: gün / ders saati çizelgenin dışında"); continue
        if u.kilit is not None and tuple(u.kilit) != (g, s):
            ihlal.append(f"{birim_(u.id)}: kilitli yerinden oynatılmış")
        for i in range(s, s + u.uzunluk):
            kod = u.zil * 100 + i
            for tablo, kaynaklar, tur, kapali, cak in ((ogr, u.ogretmenler, "ogretmen", kapali_ogr, cak_ogr), (sin, u.siniflar, "sinif", kapali_sin, {}),
                                                       (oda, u.derslikler, "derslik", (), cak_oda)):
                for k in kaynaklar:
                    if (k, g, kod) in tablo:
                        ihlal.append(f"{ad_(tur, k)}: {gun_(g)} {i + 1}. saatte çakışma ({birim_(tablo[(k, g, kod)])} ile {birim_(u.id)})")
                    for k2 in cak.get(kod, ()):
                        if (k, g, k2) in tablo:
                            ihlal.append(f"{ad_(tur, k)}: {gun_(g)} {i + 1}. saatte çakışma – zil saatleri üst üste geliyor "
                                         f"({birim_(tablo[(k, g, k2)])} ile {birim_(u.id)})")
                    tablo[(k, g, kod)] = u.id
                    if (k, g, kod) in kapali:
                        ihlal.append(f"{ad_(tur, k)}: kapalı saate ders konmuş ({gun_(g)} {i + 1}. saat – {birim_(u.id)})")
        for t in u.ogretmenler:
            yuk_o[(t, g)] = yuk_o.get((t, g), 0) + u.uzunluk
        for k in u.siniflar:
            yuk_s[(k, g)] = yuk_s.get((k, g), 0) + u.uzunluk
        if not u.gevsek:
            for a in u.anahtarlar:
                if (a, g) in anahtar:
                    ders = ad_("sinif", a[1]) + " – " + ad_("ders", a[0]) if isinstance(a, tuple) and len(a) == 2 else str(a)
                    ihlal.append(f"{ders}: aynı güne iki kez konmuş ({gun_(g)})")
                anahtar[(a, g)] = u.id
    ihlal += [f"{ad_('ogretmen', t)}: {gun_(g)} günü günlük en çok ders saati aşıldı ({y} saat, sınır {max_ogr[t]})"
              for (t, g), y in yuk_o.items() if max_ogr.get(t) and y > max_ogr[t]]
    ihlal += [f"{ad_('sinif', k)}: {gun_(g)} günü günlük en çok ders saati aşıldı ({y} saat, sınır {max_sin[k]})"
              for (k, g), y in yuk_s.items() if max_sin.get(k) and y > max_sin[k]]
    return ihlal


_TUR_ADI = {"ogretmen": "öğretmen", "sinif": "sınıf", "derslik": "derslik", "ders": "ders"}
