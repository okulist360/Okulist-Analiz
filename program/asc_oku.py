# Tüm hakları Dijital Eğitim'e aittir.
import re
import struct

UZANTI = "roz"
UZANTILAR = ("roz", "xml")
EN_BUYUK = 20 * 1024 * 1024
_ISARET = b"\x01\x00\x00\x00\xff\xff\xff\xff"
_GUN = {1 << i: i for i in range(7)}
_ON_BIR = re.compile(r"(?<!\d)\d{11}(?!\d)")


class AscHata(ValueError):
    pass


_ZIL_SAYISI = 50


class _Okur:
    def __init__(self, d):
        self.d, self.N = d, len(d)

    def i32(self, o):
        return struct.unpack_from("<i", self.d, o)[0] if 0 <= o <= self.N - 4 else None

    def dizgi(self, o):
        if not 0 <= o < self.N:
            return None, o
        n, s = self.d[o], o + 1
        if n == 255:
            if o + 3 > self.N:
                return None, o
            n, s = struct.unpack_from("<H", self.d, o + 1)[0], o + 3
        if s + n > self.N:
            return None, o
        m = self.d[s:s + n].decode("cp1254", "replace")
        if any(ord(c) < 9 or 13 < ord(c) < 32 for c in m):
            return None, o
        return m, s + n

    def iki_ad(self, o):
        a, e = self.dizgi(o)
        if a is None:
            return None
        b, e2 = self.dizgi(e)
        return None if b is None else (" ".join(a.split()), " ".join(b.split()), e2)


def _basliklar(d):
    N, bul, i, sonuc, yirmi_sekiz = len(d), d.find, 0, [], 0
    while True:
        i = bul(b"\x00\x01\x00", i)
        if i < 0:
            break
        p = i - 9
        if p >= 0 and p + 28 <= N and d[p] == 2 and d[p + 20:p + 24] == b"\x00\x00\x00\x00":
            sonuc.append(p)
            yirmi_sekiz += d[p + 24:p + 28] == b"\x00\x00\x00\x02"
        i += 1
    return sonuc, (28 if yirmi_sekiz > len(sonuc) * 0.6 else 24)


def _coz(d, bas, sira, OFF):
    o = _Okur(d)
    N, i32 = o.N, o.i32
    bolum = []
    x = d.find(b"\x00\x00\x00\x00")
    while 0 <= x and x + 13 < N:
        b0 = x - 4
        adet = i32(b0)
        if adet and 0 < adet < 100000 and d[b0 + 8] != 255:
            y0 = b0 + 9 + d[b0 + 8]
            tur = i32(y0 + 4)
            if i32(y0) == 1 and tur is not None and 0 <= tur < 64:
                for y in range(y0 + 8, min(y0 + 90, N)):
                    if y in sira:
                        if sira[y] + adet <= len(bas):
                            bolum.append((tur, sira[y], adet, b0))
                        break
        x = d.find(b"\x00\x00\x00\x00", x + 1)
    sinif_mi = lambda p: d[p + OFF:p + OFF + 8] == b"\x07CLASSTT"
    cs = next((k for k, p in enumerate(bas) if sinif_mi(p)), None)
    if cs is None:
        raise AscHata("Dosyada sınıf listesi bulunamadı.")
    ce = cs
    while ce < len(bas) and sinif_mi(bas[ce]):
        ce += 1

    def gecerli(b):
        return b is not None and all(o.iki_ad(bas[k] + OFF) for k in range(b[0], b[0] + min(b[1], 40)))

    def sec(tur, once=None, sonra=None):
        return next(((s, c) for t, s, c, _ in bolum if t == tur and (once is None or s + c <= once) and (sonra is None or s >= sonra)), None)
    bS = sec(2, cs)
    bT = sec(1, cs, bS[0] + bS[1] if bS else None)
    bR = sec(3, None, ce)
    bL = sec(7, None, bR[0] + bR[1] if bR else ce)
    if not (gecerli(bS) and gecerli(bT) and gecerli(bR) and bL):
        biten = lambda k: max(((s, c, konum) for _, s, c, konum in bolum if s + c == k), key=lambda t: t[2], default=None)
        baslayan = lambda k: next(((s, c) for _, s, c, _ in bolum if s == k), None)
        bG = biten(cs)
        bT = biten(bG[0]) if bG else None
        bS = biten(bT[0]) if bT else None
        bR = baslayan(ce)
        bL = baslayan(bR[0] + bR[1]) if bR else None
        bT, bS = (bT[:2] if bT else None), (bS[:2] if bS else None)
    for b, ne in ((bS, "Ders"), (bT, "Öğretmen"), (bR, "Derslik")):
        if not gecerli(b):
            raise AscHata(f"{ne} listesi bulunamadı.")
    if not bL:
        raise AscHata("Ders kayıtları bulunamadı.")

    def adlar(b):
        return [dict(zip(("ad", "kisa"), o.iki_ad(bas[k] + OFF)[:2])) for k in range(b[0], b[0] + b[1])]
    dersler, ogretmenler, derslikler = adlar(bS), adlar(bT), adlar(bR)
    siniflar, grup_sinif = [], {}
    for k in range(cs, ce):
        r = o.iki_ad(bas[k] + OFF + 8)
        if not r:
            raise AscHata("Sınıf adları okunamadı.")
        gruplar = []
        for g0 in range(r[2], r[2] + 16):
            n, ilk = i32(g0 + 4), i32(g0)
            if n and 0 < n < 64 and ilk is not None and 0 <= ilk < 16:
                gg = [i32(g0 + 8 + 4 * j) for j in range(n)]
                if all(v is not None and 0 <= v < 5000 for v in gg):
                    gruplar = gg
                    break
        son = d.find(b"\x0bCLASSTT_END", bas[k], bas[k + 1] if k + 1 < len(bas) else N)
        zil_no = i32(son - 9) if son > 0 else None
        siniflar.append({"ad": r[0], "kisa": r[1], "zil": zil_no if zil_no is not None and 0 <= zil_no < _ZIL_SAYISI else 0})
        for g in gruplar:
            grup_sinif.setdefault(g, k - cs)
    nS, nT, nR, nC, nL = len(dersler), len(ogretmenler), len(derslikler), len(siniflar), bL[1]

    def kayit(c, K):
        p = c + K
        ders = i32(p)
        if ders is None or not 0 <= ders < nS:
            return None
        p, listeler = p + 4, []
        for _ in range(3):
            n = i32(p)
            if n is None or not 0 <= n < 300:
                return None
            listeler.append([i32(p + 4 + 4 * z) for z in range(n)])
            p += 4 + 4 * n
        gr, og, dl = listeler
        if any(v is None for v in gr + og + dl):
            return None
        if not all(g in grup_sinif or 0 <= g < nC for g in gr) or not all(0 <= t < nT for t in og):
            return None
        if not all(-1 <= r_ < nR or r_ >= 10000 for r_ in dl):
            return None
        return ders, gr, og
    yer = [bas[k] + OFF for k in range(bL[0], bL[0] + nL)]
    K = next((k for k in [34] + [k for k in range(4, 161) if k != 34] if sum(1 for c in yer if kayit(c, k)) >= nL * 0.99), None)
    if K is None:
        raise AscHata("Ders kayıtları bu aSc sürümünde çözümlenemedi.")
    ham = [kayit(c, K) for c in yer]

    kS = bas[bL[0] + nL - 1] + 40
    kE = bas[bL[0] + nL] if bL[0] + nL < len(bas) else N

    def kartlar(saat_k, gun_k):
        sonuc, x = [], d.find(_ISARET, kS)
        while 0 <= x and x + 40 < kE:
            atla = 1
            saat, m = i32(x + saat_k), i32(x + gun_k)
            if saat is not None and 0 <= saat <= 20 and m in _GUN:
                for nr in range(9):
                    lp = x - 4 - 4 * nr
                    li, bayrak = i32(lp), i32(lp - 4)
                    if li is None or lp < 10 or not 0 <= li < nL or i32(lp - 10) != 1 or d[lp - 6] or d[lp - 5] or bayrak not in (0, 1):
                        continue
                    odalar = [i32(x - 4 * nr + 4 * z) for z in range(nr)]
                    if all(0 <= v < nR for v in odalar):
                        sonuc.append({"atama": li, "gun": _GUN[m], "saat_no": saat, "derslikler": odalar})
                        atla = 40
                        break
            x = d.find(_ISARET, x + atla)
        return sonuc
    kart = kartlar(8, 20)
    if len(kart) < nL * 0.5:
        for sk in range(8, 29, 4):
            for gk in range(sk + 4, sk + 25, 4):
                aday = kartlar(sk, gk)
                if len(aday) > len(kart):
                    kart = aday
    if not kart:
        raise AscHata("Dosyada yerleşmiş ders bulunamadı (program aSc'de henüz oluşturulmamış olabilir).")

    adet = [0] * nL
    for k_ in kart:
        adet[k_["atama"]] += 1
    J, uyum = max(((j, sum(1 for z in range(nL) if i32(yer[z] + j) == adet[z])) for j in range(K)), key=lambda t: t[1])
    sayi_var = uyum >= nL * 0.9
    sure_k = J - 4 if sayi_var and J >= 4 and all((i32(c + J - 4) or 0) in range(6) for c in yer) and any(i32(c + J - 4) for c in yer) else None
    atamalar = []
    for z, c in enumerate(yer):
        h = ham[z]
        siniflar_ = sorted({grup_sinif.get(g, g) for g in h[1]} & set(range(nC))) if h else []
        atamalar.append({"ders": h[0] if h else None, "ogretmenler": sorted(set(h[2])) if h else [], "siniflar": siniflar_,
                         "adet": i32(c + J) if sayi_var else adet[z], "sure": (i32(c + sure_k) + 1) if sure_k is not None else 1,
                         "okunamadi": h is None})

    saatler, zil_saat, gune_gore = {}, {z: {} for z in sorted({c["zil"] for c in siniflar})}, False
    for k in range(min(bS[0], bT[0])):
        c0 = bas[k] + OFF
        no = i32(c0)
        if no is None or not 0 <= no < 20 or c0 + 6 >= N or d[c0 + 5] != 0:
            continue
        e = c0 + 6
        for _ in range(3):
            m, e = o.dizgi(e)
            if m is None:
                break
        else:
            v = [i32(e + 4 * q) for q in range(4)]
            if None not in v and 5 <= v[0] <= 22 and 0 <= v[1] < 60 and 5 <= v[2] <= 23 and 0 <= v[3] < 60 and v[2] * 60 + v[3] > v[0] * 60 + v[1]:
                if no in saatler:
                    continue
                saatler[no] = ("%02d:%02d" % (v[0], v[1]), "%02d:%02d" % (v[2], v[3]))
                dizi_var = bas[k + 1] - (e + 16) >= 16 * 21 * _ZIL_SAYISI
                for z in zil_saat:
                    w = [i32(e + 16 + 16 * (z * 21 + 20) + 4 * q) if dizi_var else None for q in range(4)]
                    gecerli_ = None not in w and 5 <= w[0] <= 22 and 0 <= w[1] < 60 and 5 <= w[2] <= 23 and 0 <= w[3] < 60 and w[2] * 60 + w[3] > w[0] * 60 + w[1]
                    zil_saat[z][no] = ("%02d:%02d" % (w[0], w[1]), "%02d:%02d" % (w[2], w[3])) if gecerli_ else saatler[no]
                    gune_gore = gune_gore or (dizi_var and any(i32(e + 16 + 16 * (z * 21 + g_)) not in (None, -1) for g_ in range(20)))
    ziller = {}
    for z, s_ in zil_saat.items():
        sirali_ = [s_[no] for no in sorted(s_)]
        if s_ and all(a[1] <= b[0] for a, b in zip(sirali_, sirali_[1:])):
            ziller[z] = [(no, *s_[no]) for no in sorted(s_)]

    hata, uyari = [], []
    okunamayan = sum(1 for a in atamalar if a["okunamadi"])
    if okunamayan:
        hata.append(f"{okunamayan} ders kaydı okunamadı.")
    if not sayi_var:
        hata.append("Derslerin haftalık sayısı dosyadaki yerleşimlerle doğrulanamadı.")
    if any(_ON_BIR.search(x["ad"] + " " + x["kisa"]) for x in dersler + ogretmenler + derslikler + siniflar):
        hata.append("Adlarda 11 haneli numara var; bu dosya içeri alınmaz.")
    fazla = sum(1 for z in range(nL) if adet[z] > max(atamalar[z]["adet"] or 0, 0))
    if fazla:
        hata.append(f"{fazla} derste yerleşim sayısı haftalık sayıdan fazla okundu.")
    dolu_o, dolu_s, cakisma = {}, {}, 0
    for k_ in kart:
        a = atamalar[k_["atama"]]
        for q in range(a["sure"]):
            for t in a["ogretmenler"]:
                cakisma += dolu_o.setdefault((t, k_["gun"], k_["saat_no"] + q), k_["atama"]) != k_["atama"]
            for g in (ham[k_["atama"]][1] if ham[k_["atama"]] else []):
                cakisma += dolu_s.setdefault((g, k_["gun"], k_["saat_no"] + q), k_["atama"]) != k_["atama"]
    if cakisma > len(kart) * 0.02:
        hata.append(f"Okunan programda {cakisma} çakışma çıktı; dosya güvenilir okunamadı.")
    elif cakisma:
        uyari.append(f"aSc programında {cakisma} çakışma var (aynı öğretmen ya da grup aynı saatte iki derste).")
    if gune_gore:
        uyari.append("aSc'de bazı günler için ayrı zil saati tanımlanmış; yalnız her gün için geçerli saatler alınır.")
    eksik = sum(max(0, (atamalar[z]["adet"] or 0) - adet[z]) for z in range(nL))
    if eksik:
        uyari.append(f"aSc'de yerleşmemiş {eksik} ders kartı var; taslakta da yerleşmemiş gelir.")
    return {"bicim": i32(0), "dersler": dersler, "ogretmenler": ogretmenler, "siniflar": siniflar, "derslikler": derslikler,
            "atamalar": atamalar, "kartlar": kart, "saatler": [(no, *saatler[no]) for no in sorted(saatler)], "ziller": ziller,
            "hata": hata, "uyari": uyari}


def _xml_saat(m):
    m = str(m or "").strip()
    try:
        sa, dk = (int(x) for x in m.split(":")[:2])
    except ValueError:
        return None
    return "%02d:%02d" % (sa, dk) if 0 <= sa <= 23 and 0 <= dk < 60 else None


def _xml_oku(d):
    import xml.etree.ElementTree as ET
    bas = d[:65536].upper()
    if b"<!DOCTYPE" in bas or b"<!ENTITY" in d.upper():
        raise AscHata("Bu XML dosyası içeri alınmaz (aSc dışa aktarımında bulunmayan tanımlar içeriyor).")
    try:
        kok = ET.fromstring(d)
    except (ET.ParseError, LookupError, ValueError):
        raise AscHata("XML dosyası okunamadı; dosyayı aSc'den yeniden dışa aktarın.")
    if kok.tag != "timetable" or kok.find("periods") is None or kok.find("classes") is None or kok.find("teachers") is None:
        raise AscHata("Bu XML bir aSc Timetables dışa aktarımı değil.")
    ogeler = lambda ad: list(kok.find(ad)) if kok.find(ad) is not None else []
    no, tanim = {}, {}
    for tur, etiket in (("dersler", "subjects"), ("ogretmenler", "teachers"), ("siniflar", "classes"), ("derslikler", "classrooms")):
        no[tur] = {x.get("id"): i for i, x in enumerate(ogeler(etiket)) if x.get("id")}
        tanim[tur] = [{"ad": " ".join(str(x.get("name") or "").split()), "kisa": " ".join(str(x.get("short") or "").split())} for x in ogeler(etiket)]
    for k, x in zip(tanim["ogretmenler"], ogeler("teachers")):
        k["cinsiyet"] = {"F": "K", "M": "E"}.get(str(x.get("gender") or "").strip().upper())
    for k in tanim["siniflar"]:
        k["zil"] = 0
    saatler = {}
    for x in ogeler("periods"):
        b, s = _xml_saat(x.get("starttime")), _xml_saat(x.get("endtime"))
        if str(x.get("period") or "").isdigit() and b and s and s > b:
            saatler.setdefault(int(x.get("period")), (b, s))
    idler = lambda m, tur: [no[tur].get(p.strip()) for p in str(m or "").split(",") if p.strip() and p.strip() != "*"]
    gun_no = {x.get("day"): i for i, x in enumerate(ogeler("days")) if x.get("day") is not None}
    hata, uyari, bozuk = [], [], 0
    atamalar, kart, yer = [], [], {}

    def atama(ders, ogretmenler_, siniflar_, sure, adet=None):
        anahtar = (ders, tuple(ogretmenler_), tuple(siniflar_), sure) if adet is None else ("l", len(atamalar))
        if anahtar not in yer:
            yer[anahtar] = len(atamalar)
            atamalar.append({"ders": ders, "ogretmenler": list(ogretmenler_), "siniflar": list(siniflar_), "adet": adet or 0, "sure": sure, "okunamadi": False})
        return yer[anahtar]

    satirlar, kartlar_ = ogeler("TimeTableSchedules"), ogeler("cards")
    if len(satirlar) > len(kartlar_):
        ham = {}
        for x in satirlar:
            g = gun_no.get(x.get("DayID"), int(x.get("DayID")) - 1 if str(x.get("DayID") or "").isdigit() else None)
            sn, dr, og, od = idler(x.get("ClassID"), "siniflar"), idler(x.get("SubjectGradeID"), "dersler"), idler(x.get("TeacherID"), "ogretmenler"), \
                idler(x.get("SchoolRoomID"), "derslikler")
            if (g is None or not 0 <= g < 7 or not str(x.get("Period") or "").isdigit() or not str(x.get("LengthID") or "").isdigit()
                    or len(dr) != 1 or None in sn + dr + og + od or len(og) > 1):
                bozuk += 1
                continue
            ham.setdefault((tuple(sorted(sn)), dr[0], og[0] if og else None, g), []).append((int(x.get("Period")), int(x.get("LengthID")), tuple(od)))
        bloklar = []
        for (sn, dr, og, g), liste in ham.items():
            acik = None
            for p, L, od in sorted(liste):
                if L == 0:
                    acik = [p, 1, set(od)]
                    bloklar.append((sn, dr, og, g, acik))
                elif acik is not None and p == acik[0] + acik[1] and L == acik[1]:
                    acik[1] += 1
                    acik[2] |= set(od)
                else:
                    bozuk += 1
                    acik = None
        birlesen = {}
        for sn, dr, og, g, (p, sure, od) in bloklar:
            b = birlesen.setdefault((g, p, sn, dr, sure, None if sn else og), [set(), set()])
            if og is not None:
                b[0].add(og)
            b[1] |= od
        for anahtar in sorted(birlesen, key=lambda a: (a[0], a[1], a[2], a[3], a[4], -1 if a[5] is None else a[5])):
            g, p, sn, dr, sure, _ = anahtar
            og, od = birlesen[anahtar]
            z = atama(dr, sorted(og), sn, sure)
            atamalar[z]["adet"] += 1
            kart.append({"atama": z, "gun": g, "saat_no": p, "derslikler": sorted(od)})
    else:
        ders_no = {}
        for x in ogeler("lessons"):
            sn, dr = idler(x.get("classids"), "siniflar"), idler(x.get("subjectid"), "dersler")
            og = idler(x.get("teacherids") if x.get("teacherids") is not None else x.get("teacherid"), "ogretmenler")
            try:
                sure = int(float(x.get("periodspercard") or 1))
                adet = int(round(float(x.get("periodsperweek") or 0) / sure))
            except ValueError:
                sure = adet = 0
            if len(dr) != 1 or None in sn + dr + og or not 1 <= sure <= 6 or adet < 0 or not x.get("id"):
                bozuk += 1
                continue
            ders_no[x.get("id")] = atama(dr[0], sorted(set(og)), sorted(set(sn)), sure, adet)
        cok_gun = 0
        for x in kartlar_:
            z, od = ders_no.get(x.get("lessonid")), idler(x.get("classroomids") if x.get("classroomids") is not None else x.get("classroomid"), "derslikler")
            maske = str(x.get("days") or "")
            if x.get("day") is not None:
                g = gun_no.get(x.get("day"), int(x.get("day")) - 1 if str(x.get("day")).isdigit() else None)
            else:
                g = maske.index("1") if maske.count("1") == 1 and set(maske) <= {"0", "1"} else None
                cok_gun += maske.count("1") > 1
            if z is None or None in od or not str(x.get("period") or "").isdigit():
                bozuk += 1
            elif g is not None and 0 <= g < 7:
                kart.append({"atama": z, "gun": g, "saat_no": int(x.get("period")), "derslikler": sorted(set(od))})
        if cok_gun:
            uyari.append(f"aSc'de {cok_gun} ders kartının günü belli değil (birden çok güne tanımlı); taslakta yerleşmemiş gelir.")
    if not kart:
        raise AscHata("Dosyada yerleşmiş ders bulunamadı (program aSc'de henüz oluşturulmamış ya da dışa aktarıma eklenmemiş olabilir).")
    if bozuk:
        hata.append(f"{bozuk} kayıt okunamadı (tanımsız ders / öğretmen / sınıf numarası ya da bozuk blok).")
    if any(_ON_BIR.search(x["ad"] + " " + x["kisa"]) for tur in tanim for x in tanim[tur]):
        hata.append("Adlarda 11 haneli numara var; bu dosya içeri alınmaz.")
    if any(k_["saat_no"] + atamalar[k_["atama"]]["sure"] - 1 not in saatler or k_["saat_no"] not in saatler for k_ in kart):
        hata.append("Yerleşmiş derslerin ders saati, dosyadaki ders saati listesinde yok.")
    adet = [0] * len(atamalar)
    dolu_o, dolu_s, cakisma, cakisma_sinif = {}, {}, 0, 0
    for k_ in kart:
        a = atamalar[k_["atama"]]
        adet[k_["atama"]] += 1
        for q in range(a["sure"]):
            for t in a["ogretmenler"]:
                cakisma += dolu_o.setdefault((t, k_["gun"], k_["saat_no"] + q), k_["atama"]) != k_["atama"]
            for c in a["siniflar"]:
                ust = dolu_s.setdefault((c, k_["gun"], k_["saat_no"] + q), k_["atama"]) != k_["atama"]
                cakisma += ust
                cakisma_sinif += ust
    if any(adet[z] > a["adet"] for z, a in enumerate(atamalar)):
        hata.append("Bazı derslerde yerleşim sayısı haftalık sayıdan fazla okundu.")
    if cakisma > len(kart) * 0.02:
        hata.append(f"Okunan programda {cakisma} çakışma çıktı; dosya güvenilir okunamadı."
                    + (f" {cakisma_sinif} yerde aynı sınıf aynı saatte iki derste görünüyor: sınıf aSc'de gruplara bölünmüş (kız / erkek, seviye grubu) "
                       "ya da dersler iki haftada bir yapılıyor olabilir; program gruplara bölünmüş sınıfın aynı saatteki derslerini XML'den alamıyor."
                       if cakisma_sinif else ""))
    elif cakisma:
        uyari.append(f"aSc programında {cakisma} çakışma var (aynı öğretmen ya da sınıf aynı saatte iki derste).")
        if cakisma_sinif:
            uyari.append(f"{cakisma_sinif} yerde aynı sınıfın aynı saatinde iki ders var: sınıf aSc'de gruplara bölünmüş (kız / erkek, seviye grubu) ya da "
                         "dersler iki haftada bir yapılıyor olabilir. Bu dersler taslakta üst üste gelir ve taslak bu hâliyle yayınlanamaz; içe aktardıktan "
                         "sonra “Ders atamaları”nda bu dersleri aynı eşzamanlı grup koduyla yeniden ekleyin ya da birini başka saate taşıyın.")
    eksik = sum(max(0, a["adet"] - adet[z]) for z, a in enumerate(atamalar))
    if eksik:
        uyari.append(f"aSc'de yerleşmemiş {eksik} ders kartı var; taslakta da yerleşmemiş gelir.")
    dersli = {c for a in atamalar for c in a["siniflar"]}
    if len(dersli) * 2 < len(tanim["siniflar"]):
        uyari.append(f"Dosyadaki {len(tanim['siniflar'])} sınıftan yalnız {len(dersli)} sınıfın dersi var; aSc'den dışa aktarım eksik yapılmış olabilir. "
                     "Programın tamamı gelmediyse aSc'nin kayıt dosyasını (.roz) kullanın.")
    if hata:
        raise AscHata("aSc XML dosyası güvenilir biçimde okunamadı, içeri alınmadı. " + " ".join(hata)
                      + " aSc'nin kayıt dosyasını (.roz) deneyin ya da dosyayı destek hattına iletin.")
    sirali = [(n_, *saatler[n_]) for n_ in sorted(saatler)]
    return {"bicim": "xml", "dersler": tanim["dersler"], "ogretmenler": tanim["ogretmenler"], "siniflar": tanim["siniflar"],
            "derslikler": tanim["derslikler"], "atamalar": atamalar, "kartlar": kart, "saatler": sirali, "ziller": {0: sirali}, "uyari": uyari}


def oku(bayt):
    d = bytes(bayt)
    if len(d) > EN_BUYUK:
        raise AscHata("Dosya çok büyük; aSc ders programı dosyası birkaç MB'ı geçmez.")
    if d.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] == b"<":
        return _xml_oku(d)
    if len(d) < 64 or d[5:10] != b"ASCTT":
        raise AscHata("Bu dosya bir aSc Timetables kayıt dosyası (.roz) değil.")
    bas, ilk = _basliklar(d)
    if len(bas) < 10:
        raise AscHata("Dosyada tanınan kayıt yapısı bulunamadı; bu aSc sürümü okunamıyor.")
    sira = {p: k for k, p in enumerate(bas)}
    ilk_hata, sorunlu = None, None
    for OFF in (ilk, 24 if ilk == 28 else 28):
        try:
            s = _coz(d, bas, sira, OFF)
        except AscHata as e:
            ilk_hata = ilk_hata or e
            continue
        except (struct.error, IndexError, TypeError, ValueError):
            ilk_hata = ilk_hata or AscHata("Dosya okunurken beklenmeyen bir yapı çıktı.")
            continue
        if not s["hata"]:
            del s["hata"]
            return s
        sorunlu = sorunlu or s
    neden = " ".join(sorunlu["hata"]) if sorunlu else str(ilk_hata)
    raise AscHata("aSc dosyası güvenilir biçimde okunamadı, içeri alınmadı. " + neden
                  + " Dosyanın aSc sürümü bu programın tanıdığından farklı olabilir; dosyayı destek hattına iletin.")
