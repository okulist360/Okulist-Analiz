# Tüm hakları Dijital Eğitim'e aittir.
def cikis_dagit(katmanlar, miktar, stok, stok_deger, fifo):
    ortalama = stok_deger if miktar == stok else int(round(stok_deger * miktar / stok))
    kalan, katman_maliyeti, paylar = miktar, 0, []
    for kid, k_kalan, k_deger in katmanlar:
        if kalan <= 0:
            break
        al = min(kalan, k_kalan)
        pay = k_deger if al == k_kalan else int(round(k_deger * al / k_kalan))
        paylar.append((kid, al, pay))
        katman_maliyeti += pay
        kalan -= al
    maliyet = katman_maliyeti if fifo and kalan == 0 else ortalama
    return min(maliyet, stok_deger), paylar


def en_dusuk_gun(gunluk, tarih, miktar):
    eldeki, en_az, en_az_gun = 0, None, None
    for g in sorted(set(gunluk) | {tarih}):
        eldeki += gunluk.get(g, 0) - (miktar if g == tarih else 0)
        if g >= tarih and (en_az is None or eldeki < en_az):
            en_az, en_az_gun = eldeki, g
    return en_az, en_az_gun
