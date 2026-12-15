"""Ders planı kütüphanesi: 2027-28 ders saati tahminleri (sınıf başına haftalık ders saatleri ve izin verilen aralıklar)."""
import json
KENDI = 'Okul Programı'
COURSES = [
    'Okul öncesi eğitim programı', 'Türkçe', 'Matematik', 'Hayat Bilgisi', 'Fen Bilimleri', 'Sosyal Bilgiler', 'İngilizce',
    'Atölye (Görsel Sanatlar)', 'Atölye (Akıl ve Zekâ Oyunları / Robotik Kodlama, Drama, Gastronomi, Binicilik vb.)', 'Beden Eğitimi ve Oyun / Spor',
    'Oyun ve Fiziki Etkinlikler', 'Bilişim Teknolojileri ve Yazılım (Robotik Kodlama)', 'Rehberlik, ELS, Ölçme ve Değerlendirme (Sınıf Eğitim Lideri)',
    'Kulüp Saati', 'Cuma Namazı', 'D. Eğitimi', 'Okula özgü dağılım (okul belirler)']
ST, TR, MT, FN, SB, EN = 'Sınıf Öğretmeni', 'Türkçe Öğretmeni', 'Matematik Öğretmeni', 'Fen Bilimleri Öğretmeni', 'Sosyal Bilgiler Öğretmeni', 'İngilizce Öğretmeni Türk'
GS, AZ, BE, BT, KL, OO = 'Görsel Sanatlar Öğretmeni', 'Akıl ve Zeka Oyunları Öğretmeni', 'Beden Eğitimi Öğretmeni', 'Bilişim Teknolojileri Öğretmeni', 'Diğer Kulüp ve Atölye Öğretmeni', 'Anasınıfı Öğretmeni'
DH, DE, RH = 'D. Eğitimi Öğretmeni Hanım', 'D. Eğitimi Öğretmeni Erkek', 'Rehber Öğretmen'
N = None
# okutan varsayılanları: (Anaokulu, İlkokul 1–4, Ortaokul 5–8)
OKUTAN = [(OO, N, N), (N, ST, TR), (N, ST, MT), (N, ST, N), (N, ST, FN), (N, ST, SB), (EN, EN, EN), (GS, GS, GS), (AZ, KL, N), (BE, BE, BE),
          (N, ST, N), (N, N, BT), (N, N, RH), (N, KL, KL), (N, DE, DE), (DH, DH, DH), (N, N, N)]
def row(**k):
    h = [0] * 17
    for key, v in k.items(): h[int(key[1:])] = v
    return h
# sütun sırası: r0 OÖ, r1 Türkçe, r2 Mat, r3 Hayat, r4 Fen, r5 Sosyal, r6 İng, r7 Atölye GS, r8 Atölye diğer, r9 Beden, r10 Oyun, r11 Bilişim, r12 Rehberlik, r13 Kulüp, r14 Cuma, r15 D.Eğitimi, r16 Okula özgü dağılım
P = lambda **k: row(**k)
CLASSES = ['Ana Sınıfı', '1. Sınıf', '2. Sınıf', '3. Sınıf', '4. Sınıf', '5. Sınıf', '6. Sınıf', '7. Sınıf', '8. Sınıf']
SABIT = 'Sabit program'
# Anasınıfı ve 1–4. sınıf (2027-28 ders saati tahminleri, 27.11.2026; eskiden tek "Sabit program"):
# - Anasınıfı: İngilizce 6–10 saat; İngilizceye eklenen her saat Okul öncesi eğitim programından düşülür (10 saatte OÖ 15).
# - 1. sınıf İngilizce 8–10, 2. sınıf 7–9 (3. ve 4. sınıf 7); artış Oyun ve Fiziki Etkinlikler'den alınır.
# - Atölyeye 1 yerine en çok 2 saat: önce Oyun ve Fiziki Etkinlikler'den, o İngilizceye ayrılmışsa ek verilen Türkçe'den.
# Listedeki ilk plan eski "Sabit program"ın aynısıdır (kayıtlı çalışmalar bu plana açılır).
def anasinifi():
    return [(f"İngilizce {e} saat", P(r0=19 - (e - 6), r6=e, r7=1, r8=1, r9=2, r15=11)) for e in range(6, 11)]


def ilkokul(taban, ingilizce, atolye=(1, 2)):
    sonuc = []
    for at in atolye:
        for ing in ingilizce:
            h = list(taban)
            ek = (ing - h[6]) + (at - h[8])
            h[6], h[8] = ing, at
            oyun = min(ek, h[10])
            h[10] -= oyun
            h[1] -= ek - oyun                       # Oyun yetmezse ek Türkçe saatinden (MEB'in üstünde verilen 1 saat)
            sonuc.append((f"İngilizce {ing} · Atölye {at}", h))
    return sonuc


LIB = {
    0: dict(planlar=anasinifi()),
    1: dict(planlar=ilkokul(P(r1=11, r2=6, r3=4, r6=8, r7=1, r8=1, r9=2, r10=2, r15=5), (8, 9, 10))),
    2: dict(planlar=ilkokul(P(r1=11, r2=5, r3=4, r6=7, r7=1, r8=1, r9=2, r10=2, r13=2, r15=5), (7, 8, 9))),
    3: dict(planlar=ilkokul(P(r1=9, r2=5, r3=3, r4=3, r6=7, r7=1, r8=1, r9=2, r10=2, r13=2, r15=5), (7,))),
    4: dict(planlar=ilkokul(P(r1=9, r2=6, r4=3, r5=3, r6=7, r7=1, r8=1, r9=2, r13=2, r14=1, r15=5), (7,))),
    5: dict(planlar=[
        ('İngilizce Hazırlık 1', P(r1=5, r2=5, r4=3, r5=3, r6=15, r9=1, r13=2, r14=1, r15=5)),
        ('İngilizce Hazırlık 2', P(r1=5, r2=5, r4=4, r5=3, r6=13, r9=2, r13=2, r14=1, r15=5)),
        ('İngilizce Hazırlık 3', P(r1=5, r2=5, r4=4, r5=3, r6=11, r9=2, r11=2, r13=2, r14=1, r15=5)),
        ('Akademik + İngilizce', P(r1=6, r2=6, r4=4, r5=3, r6=9, r9=2, r11=2, r13=2, r14=1, r15=5)),
        ('Akademik + Atölyeler', P(r1=6, r2=6, r4=5, r5=3, r6=7, r7=1, r9=2, r11=2, r13=2, r14=1, r15=5))]),
    6: dict(planlar=[('1. Program', P(r1=6, r2=6, r4=4, r5=3, r6=8, r7=1, r9=2, r11=2, r13=2, r14=1, r15=5)), ('2. Program', P(r1=6, r2=6, r4=5, r5=3, r6=7, r7=1, r9=2, r11=2, r13=2, r14=1, r15=5))]),
    7: dict(planlar=[('1. Program', P(r1=6, r2=6, r4=5, r5=3, r6=7, r7=1, r9=2, r11=2, r13=2, r14=1, r15=5)), ('2. Program', P(r1=5, r2=7, r4=5, r5=3, r6=7, r7=1, r9=2, r11=2, r13=2, r14=1, r15=5))]),
    8: dict(planlar=[('1. Program', P(r1=6, r2=7, r4=7, r5=4, r6=4, r9=2, r12=4, r14=1, r15=5)), ('2. Program', P(r1=7, r2=8, r4=7, r5=4, r6=4, r9=2, r12=2, r14=1, r15=5))]),
}
for j, d in LIB.items():
    for ad, h in d['planlar']: assert sum(h) == 40 and min(h) >= 0, (j, ad, sum(h))
# MEB'in altına inilmez: 1–2. sınıfta Türkçe en az 10, 3–4. sınıfta en az 8 (ek saat yalnız okulun verdiği 1 saattir)
for j, alt in ((1, 10), (2, 10), (3, 8), (4, 8)):
    assert all(h[1] >= alt for _, h in LIB[j]['planlar']), j
# 5. sınıf – 6. seçenek: "Okul Programı" (yalnız 5 akademik ders kriterlere göre değişir; diğer dersler sabit; kalan serbest saat Okula özgü dağılımda)
OKUL5 = dict(rows=[1, 2, 4, 5, 6], alt=[5, 5, 4, 3, 7], ust=[6, 6, 5, 4, 9], varsayilan=[5, 5, 4, 3, 7], sabit=P(r7=1, r9=2, r11=2, r13=2, r14=1, r15=5))
assert sum(OKUL5['sabit']) == 13 and sum(OKUL5['varsayilan']) + 13 + 3 == 40
SECIM_VARSAYILAN = [LIB[j]['planlar'][0][0] for j in range(5)] + ['Akademik + İngilizce', '1. Program', '1. Program', '1. Program']
# Tek tablo (istek 27.11.2026): her sınıfta değiştirilebilen (yeşil) dersler ve izin verilen aralık [satır, alt, üst].
# Anasınıfı–4: değer değişince plan kütüphanesinden ona uyan plan seçilir (OÖ / Oyun / Türkçe kendiliğinden düşer, toplam 40 kalır).
# 5. sınıf: sütun başında seçilen hazır programın beş akademik dersi, belgedeki programların izin verdiği aralıkta (Okul Programı'nda
# OKUL5 sınırları). 6–8. sınıf: 1. ve 2. Program'ın farklı olduğu dersler, iki programın değerleri arasında.
SINIR = {0: [[6, 6, 10]], 1: [[6, 8, 10], [8, 1, 2]], 2: [[6, 7, 9], [8, 1, 2]], 3: [[8, 1, 2]], 4: [[8, 1, 2]]}
SINIR[5] = [[r, min([h[r] for _, h in LIB[5]['planlar']] + [OKUL5['alt'][k]]), max([h[r] for _, h in LIB[5]['planlar']] + [OKUL5['ust'][k]])]
            for k, r in enumerate(OKUL5['rows'])]
for j in (6, 7, 8):
    p1, p2 = LIB[j]['planlar'][0][1], LIB[j]['planlar'][1][1]
    SINIR[j] = [[r, min(a, b), max(a, b)] for r, (a, b) in enumerate(zip(p1, p2)) if a != b]
LIBJSON = dict(kendiAd=KENDI, sabitAd=SABIT, courses=COURSES, classes=CLASSES, okutan=OKUTAN, lib={str(j): dict(planlar=[[a, h] for a, h in d['planlar']]) for j, d in LIB.items()},
               okul5=OKUL5, secimVarsayilan=SECIM_VARSAYILAN, sinir={str(j): v for j, v in SINIR.items()})
if __name__ == '__main__':
    json.dump(LIBJSON, open('web/plan_lib.json', 'w', encoding='utf8'), ensure_ascii=False)
    print('plan_lib.json yazıldı;', sum(len(d['planlar']) for d in LIB.values()) + 1, 'plan sütunu')
