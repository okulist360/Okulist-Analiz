"""Alış faturası gruplama kurallarının testleri (27.11.2026 ölçümünde bulunan yanlış eşleşmeler).
Bütün kalem adları ve firmalar hayalidir; gerçek veriden yalnız kalıplar (ör. "ÇAM KARKAS PROFİL"in ete
gitmesi) alınmıştır. Veri tabanına dokunmaz.
Çalıştırma (program klasöründen): .venv\\Scripts\\python.exe gruplama_testler.py"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent))
import modul as _md_sinama; _md_sinama.SINAMA = __import__("os").environ

import gruplama as g  # noqa: E402

sonuclar = []


def kontrol(ad, kosul, ek=None):
    sonuclar.append((ad, bool(kosul)))
    print(("  TAMAM  " if kosul else "  HATA   ") + ad + ("" if kosul or ek is None else f"\n         → {str(ek)[:700]}"))


def grup(metin):
    e = g.kalem_kurali(metin)
    return e[0] if e else None


def alt(metin):
    e = g.kalem_kurali(metin)
    return e[1] if e else None


# --- 1. Kelime kuralları: genel kelimenin başka malı yakaladığı kalıplar
print("1) Yanlış eşleşen kalıplar")
ORNEKLER = [
    ("ÇAM KARKAS PROFİL 6 M", g.TAMIR),
    ("DANA KARKAS KG", g.YEME),
    ("BULAŞIK MAKİNESİ DETERJANI 20 KG", g.TEMIZLIK),
    ("ÖRNEK MARKA BULAŞIK MAKİNE PARLATICISI 20 LT", g.TEMIZLIK),
    ("ÖRNEK TABLET H1A 100'LÜ", g.TEMIZLIK),
    ("ENDÜSTRİYEL BULAŞIK MAKİNESİ", g.DEMIRBAS),
    ("ÖRNEK KABLOSUZ KLAVYE MOUSE SETİ", g.KIRTASIYE),
    ("NYA 2,5 MM KABLO 100 M", g.TAMIR),
    ("HOPARLÖR KABLOSU 2X1,5", g.TAMIR),
    ("4 GÖZLÜ YER OCAĞI DOĞALGAZLI", g.DEMIRBAS),
    ("Doğalgaz Tüketim Bedeli", g.ENERJI),
    ("DOĞALGAZ BACASI İMALATI", g.TAMIR),
    ("PVC ATIK SU BOR. 100*3000", g.TAMIR),
    ("Atık Su Bedeli", g.ENERJI),
    ("Hayvanlar Hikayeleri 3", g.EGITIM),
    ("Koridor Paspası 120 cm", g.TEMIZLIK),
    ("8 BAR 50 LT HAVA KOMPRESÖRÜ", g.DEMIRBAS),
    ("4. SINIF HAFTALIK KAZANIM DENEMESİ", g.EGITIM),
    ("ÇAY KAZANI 15 LT", g.DEMIRBAS),
    ("ÖRNEK ÇAM BALI 20 GR (100 ADET)", g.YEME),
    ("Örnek Redmi Note 13 Midnight Black", g.DEMIRBAS),
    ("ÖRNEK 85A BLACK TONER", g.KIRTASIYE),
    ("PORSELEN ÇAY BARDAĞI 6'LI", g.DEMIRBAS),
    ("KARTON ÇAY BARDAĞI 7 OZ", g.YEME),
    ("ÖRNEK ENT OTEL 19 CM DÜZ TABAK", g.DEMIRBAS),
    ("ŞÖLEN OCTAVIA KUTU 1 KG", None),           # çikolata; taşıt sayılmamalı
    ("Yeni Octavia Premium 1,5 TSI", g.DEMIRBAS),
    ("Robotik Güneş Enerjili Robot Kiti", g.EGITIM),
    ("SOLAR UÇAK SETİ", g.EGITIM),
    ("SEBZE DOĞRAMA MAKİNESİ", g.DEMIRBAS),
    ("TRUVA YEMEK KAŞIK 12'Lİ", g.DEMIRBAS),     # "yemek" yemek bedeli değil
    ("YEMEK KAŞIĞI", g.DEMIRBAS),
    ("OKUL ÖĞLE YEMEĞİ BEDELİ", g.YEME),
    ("BİNİCİLİK HİZMETİ 20 DERS", g.EGITIM),
    ("TERMAL RULO POS KAĞIDI 57 MM", g.KIRTASIYE),
    ("SİMLİ EVA 50X70 10'LU", g.KIRTASIYE),
    ("Süreç Değerlendirme / Helyum / 05", g.EGITIM),
    ("HELYUM GAZI TÜPÜ", g.ORGANIZASYON),
    ("KAZAN EŞANJÖR TEMİZLİĞİ", g.TAMIR),
    ("PE-Xb OKSİJEN BARİYERLİ BORU 16 MM", g.TAMIR),
    ("ÖRNEK MARKA DÖNER BORULU LAVABO BATARYASI", g.TAMIR),
    ("PİŞMİŞ TAVUK DÖNER 5 KG", g.YEME),
    ("Konuşan Et Bebek", g.EGITIM),
    ("DANA KIYMA 5 KG", g.YEME),
    ("KIYMA MAKİNESİ 22 NO", g.DEMIRBAS),
    ("SALAMURA YAPRAK 1 KG", None),              # "salam" değil
    ("MACAR SALAM 1 KG", g.YEME),
    ("TOZ TORBASIZ SÜPÜRGE", g.DEMIRBAS),
    ("SÜPÜRGE TOZ TORBASI 5'Lİ", g.TEMIZLIK),
    ("KOMBİNE GÖNYE 300 MM", None),              # kombi değil
    ("DUVAR TİPİ KOMBİ 24 KW", g.DEMIRBAS),
    ("ATIK SU POMPASI", g.TAMIR),
    ("MESCİT KİTAPLIK", g.DEMIRBAS),
    ("BLOK TAKVİM 2027", g.KIRTASIYE),
    ("HALI SAHA ÜCRETİ", g.KIRA),
    ("ASANSÖR MUAYENE ÜCRETİ", g.SAGLIK),
]
for metin, beklenen in ORNEKLER:
    kontrol(f"{metin!r} → {beklenen}", grup(metin) == beklenen, grup(metin))

# --- 2. Yumuşama ve kelime başı
print("2) Yumuşama ve kelime başı")
kontrol("'kaşık' yazılan kural 'kaşığı'nı bulur", alt("ÖRNEK TATLI KAŞIĞI") == "Mutfak Gereçleri & Züccaciye",
        alt("ÖRNEK TATLI KAŞIĞI"))
kontrol("sonu ğ ile yazılmış kural (tereyağ) 'TEREYAĞI'nı bulur", grup("YAYIK TEREYAĞI 1 KG") == g.YEME)
kontrol("'/' ile başlayan lastik ölçüsü '235/45R17'de bulunur (önceden hiç eşleşmiyordu)",
        alt("235/45R17 ÖRNEK KIŞ LASTİĞİ") == "Araç Bakım & Onarım", alt("235/45R17 ÖRNEK KIŞ LASTİĞİ"))
kontrol("kelime ortasında eşleşmez: 'Kütüphanedeki' → 'kitap' değil", grup("Kütüphanedeki Kedi") is None,
        g.kalem_eslesmesi("Kütüphanedeki Kedi"))

# --- 3. Türkçe ve kodlama
print("3) Türkçe karakter ve kodlama")
kontrol("İ / ı / I sadeleşir", g.sadelestir("KIRTASİYE ıslak") == "kirtasiye islak", g.sadelestir("KIRTASİYE ıslak"))
kontrol("bitişik nokta işareti (i + U+0307) silinir", grup("KİTAP SETİ") == g.EGITIM,
        g.sadelestir("KİTAP"))
kontrol("Kiril 'А' Latin 'a' sayılır", grup("KIRLANGIÇ FLAMА") == g.REKLAM)
kontrol("XML kaçışlı boşluk: 'DOMATES&amp;#160;SALÇASI' salça", grup("DOMATES&amp;#160;SALÇASI 4 KG") == g.YEME)
kontrol("'makina' = 'makine'", grup("PATATES SOYMA MAKİNASI") == g.DEMIRBAS)

# --- 4. Hız dizini sonucu değiştirmez
print("4) Önek dizini, bütün kuralları sırayla denemekle aynı sonucu verir")


def kaba(metin):
    mal = g._hazirla(metin)
    ic_ = zayif_ = None
    for gr, al, guclu, zayif, ic in g._KALEM:
        if guclu is not None and guclu.search(mal):
            return gr, al, False
        if ic_ is None and ic is not None and ic.search(mal):
            ic_ = (gr, al, False)
        if zayif_ is None and zayif is not None and zayif.search(mal):
            zayif_ = (gr, al, True)
    return ic_ or zayif_


metinler = [m for m, _ in ORNEKLER]
for _, _, kelimeler in g.KALEM_KURALLARI:  # her kelime kendi başına ve bir ad içinde
    for k in kelimeler:
        k = k.lstrip("=")
        metinler += [k, f"ÖRNEK {k.upper()} 10 ADET", f"x{k}"]
farkli = [m for m in metinler if kaba(m) != g.kalem_eslesmesi(m)]
kontrol(f"{len(metinler)} metinde fark yok", not farkli, farkli[:5])

# --- 5. Fatura bağlamı
print("5) Fatura bağlamı")
bos = g.Bilgi()
s = g.fatura_grupla([("ÖRNEK YÜZEY TEMİZLEYİCİ 30 KG", None, 3000), ("ÇAMAŞIR SUYU 30 KG", None, 2000),
                     ("ÖRNEK TÜRK KAHVESİ 100 GR", None, 150), ("TOZ ŞEKER 5 KG", None, 200)],
                    "1111111111", "Hayali Temizlik Ürünleri Ltd. Şti.", bos)
kontrol("temizlik faturasındaki kahve ve şeker yeme içmede kalır", [x[0] for x in s[2:]] == [g.YEME, g.YEME], s)
s = g.fatura_grupla([("ÖRNEK DİZÜSTÜ BİLGİSAYAR i5", None, 50000), ("A4 FOTOKOPİ KAĞIDI", None, 600),
                     ("ÖRNEK TONER 85A", None, 900), ("ÖRNEK ZIMBA", None, 150), ("KALEM", None, 100)],
                    "2222222222", "Hayali Büro Malzemeleri", bos)
kontrol("tek pahalı bilgisayar kırtasiye faturasındaki 'KALEM'i demirbaşa çekmez", s[4][0] == g.KIRTASIYE, s)
s = g.fatura_grupla([("KOMBİ BAKIMI", None, 1500), ("PETEK TEMİZLİĞİ İŞÇİLİK", None, 2500),
                     ("SERVİS BEDELİ", None, 500)], "3333333333", "Hayali Isı Sistemleri", bos)
kontrol("'SERVİS BEDELİ' tamir faturasında tamir bakıma girer", s[2][:2] == (g.TAMIR, "Genel Tamir, Bakım & Servis")
        or s[2][0] == g.TAMIR, s)
s = g.fatura_grupla([("ÖĞRENCİ SERVİS HİZMETİ EKİM", None, 90000), ("SERVİS BEDELİ", None, 500)],
                    "4444444444", "Hayali Turizm", bos)
kontrol("'SERVİS BEDELİ' servis faturasında ulaşıma girer", s[1][0] == g.ULASIM, s)
kontrol("'Notebook Servis Hizmet Bedeli' tamir (servis hizmeti zayıf sayılmaz)",
        grup("Notebook Servis Hizmet Bedeli") == g.TAMIR, g.kalem_eslesmesi("Notebook Servis Hizmet Bedeli"))

# --- 6. Elle atama her zaman geçerli, sonuç belirlenimci
print("6) Elle atama ve belirlenimcilik")
elle = g.Bilgi(elle_kalem={"ÇAM KARKAS PROFİL 6 M": (g.YEME, "Et, Tavuk & Balık")})
s = g.fatura_grupla([("ÇAM KARKAS PROFİL 6 M", None, 100)], "5555555555", "Hayali Yapı", elle)
kontrol("kalem için elle atama kuralı ezer", s[0] == (g.YEME, "Et, Tavuk & Balık", g.KAYNAK_ELLE), s)
elle = g.Bilgi(elle_firma={"6666666666": (g.DIGER, "")})
s = g.fatura_grupla([("BULAŞIK MAKİNESİ DETERJANI", None, 100), ("KALEM", None, 5)], "6666666666", "Hayali", elle)
kontrol("firma için elle atama bütün satırlara geçer", all(x == (g.DIGER, "", g.KAYNAK_ELLE) for x in s), s)
satirlar = [(m, None, 100 + i) for i, (m, _) in enumerate(ORNEKLER)]
ilk = g.fatura_grupla(satirlar, "7777777777", "Hayali Karışık", g.Bilgi())
kontrol("aynı girdi aynı sonucu verir", ilk == g.fatura_grupla(satirlar, "7777777777", "Hayali Karışık", g.Bilgi()))

# --- 7. Firma kuralları (desen yapısı değişti)
print("7) Firma kuralları")
kontrol("unvandan grup: elektrik dağıtım", g.firma_kurali("Hayali Elektrik Dağıtım A.Ş.") == (g.ENERJI, "Elektrik"))
kontrol("iki sektörlü unvanda tahmin yok", g.firma_kurali("Hayali İnşaat Gıda Ltd") is None)
kontrol("promosyon firması kesin", g.firma_kesin("Hayali Promosyon Ltd") == (g.REKLAM, "Promosyon Ürünleri"))
kontrol("bütün alt gruplar listelenir", "Mutfak Gereçleri & Züccaciye" in g.tum_alt_gruplar()[g.DEMIRBAS])

# --- 8. 01.12.2026 ölçümü: kelimenin başka anlamda eşleştiği kalıplar ve bozulmaması gereken komşuları
print("8) Başka anlamda eşleşen kelimeler (01.12.2026) ve komşuları")
SARF, ZUCCACIYE, SANAT, HIRDAVAT = "Mutfak Sarf & Ambalaj", "Mutfak Gereçleri & Züccaciye", "Sanat, Hobi & Etkinlik Malzemeleri", "Hırdavat & Nalburiye"
BILISIM_SARF, ATOLYE, YAPI = "Bilişim Sarf (USB, Bellek, Filament)", "Atölye Makineleri & El Aletleri", "Yapı & Tadilat Malzemeleri"
ORNEKLER2 = [
    # (kalem adı, grup, alt grup – None: bakılmaz)
    ("SÜT SÜZGEÇ 22 CM", g.DEMIRBAS, ZUCCACIYE), ("ÇAY SÜZGECİ", g.DEMIRBAS, ZUCCACIYE),
    ("YER SÜZGECİ 10X10 KROM", g.TAMIR, "Sıhhi Tesisat & Mekanik"),
    ("YARIM YAĞLI SÜT 1 LT", g.YEME, "Süt Ürünleri & Yumurta"),
    ("BAHÇE ÇİZMESİ 42 NO", g.GIYIM, None), ("ÇİZMEZ SÜNGER 4'LÜ", g.TEMIZLIK, None),
    ("BAHÇE DÜZENLEME İŞİ", g.TAMIR, "Bahçe & Peyzaj"), ("BAHÇE KÜREĞİ", g.TAMIR, "Bahçe & Peyzaj"),
    ("BAHÇE MUSLUĞU 1/2", g.TAMIR, "Sıhhi Tesisat & Mekanik"),
    ("KARTON TABAK 22 CM 50'Lİ", g.YEME, SARF), ("KÖPÜK TABAK 17 CM", g.YEME, SARF), ("KAĞIT TABAK 10'LU", g.YEME, SARF),
    ("PLASTİK TABAK 100'LÜ", g.YEME, SARF), ("PORSELEN TABAK 25 CM", g.DEMIRBAS, ZUCCACIYE),
    ("PLASTİK BARDAK 180 CC", g.DEMIRBAS, None),                      # değişmedi (ölçümde yoktu)
    ("KAĞIT PEÇETE 100'LÜ", g.TEMIZLIK, None),
    ("MARKET POŞETİ 30*60 CM ORTA BOY", g.YEME, SARF), ("KASA POŞETİ BÜYÜK 30*60*10", g.YEME, SARF),
    ("ALIŞVERİŞ POŞETİ", g.YEME, SARF), ("MAĞAZA POŞETİ 40*45", g.YEME, SARF),
    ("ÇÖP POŞETİ JUMBO 80X110", g.TEMIZLIK, "Çöp Poşeti"), ("KASA POŞETİ BATTAL BOY", g.TEMIZLIK, "Çöp Poşeti"),
    ("FAYANS 30*60", g.TAMIR, YAPI), ("ÖRNEK PARLAK BEYAZ 30*60", g.TAMIR, YAPI), ("ÖRNEK 15/90 COUNTRY BAL", g.TAMIR, YAPI),
    ("40W 60X60 LED PANEL", g.TAMIR, "Elektrik Malzemeleri & Tesisatı"),
    ("TEZGAH TİPİ TESTERE", g.DEMIRBAS, ATOLYE), ("SÜTUNLU MATKAP TEZGAHI", g.DEMIRBAS, ATOLYE),
    ("ÇALIŞMA TEZGAHI TABAN RAFLI", g.DEMIRBAS, "Endüstriyel Mutfak Ekipmanları"),
    ("TABAN ARA RAFLI TEZGAH 90*90*85", g.DEMIRBAS, "Endüstriyel Mutfak Ekipmanları"),
    ("EL TESTERESİ", g.TAMIR, HIRDAVAT), ("KIL TESTERE BIÇAK SETİ", g.TAMIR, HIRDAVAT),
    ("PİL YATAĞI", g.TAMIR, None), ("KUMANDA PİL KAPAĞI", g.TAMIR, None),
    ("PİL", g.KIRTASIYE, "Pil"), ("ALKALİN KALEM PİL 4'LÜ", g.KIRTASIYE, "Pil"), ("AA PİL", g.KIRTASIYE, "Pil"),
    ("AAA PİL 10'LU", g.KIRTASIYE, "Pil"), ("CR2032", g.KIRTASIYE, "Pil"), ("CR 2032 LİTYUM 5'Lİ", g.KIRTASIYE, "Pil"),
    ("ŞARJ EDİLEBİLİR AAA 4'LÜ", g.KIRTASIYE, "Pil"),
    ("ATIK SU BORUSU 100 MM", g.TAMIR, "Sıhhi Tesisat & Mekanik"), ("50 ATIK SU KAYAR MANŞON", g.TAMIR, "Sıhhi Tesisat & Mekanik"),
    ("SU FATURASI", g.ENERJI, "Su"), ("Su Tüketim Bedeli", g.ENERJI, "Su"), ("SU 0,5 LT 12'Lİ", g.YEME, "İçecek & Su"),
    ("ÇEKİRDEK KAHVE 250 GR", g.YEME, "Çay, Kahve & Sıcak İçecek"), ("TÜRK KAHVESİ 100 GR", g.YEME, "Çay, Kahve & Sıcak İçecek"),
    ("KAHVE", g.YEME, "Çay, Kahve & Sıcak İçecek"), ("FİLTRE KAHVE MAKİNESİ", g.DEMIRBAS, None),
    ("SİYAH ÇEKİRDEK TUZLU KG", g.YEME, "Atıştırmalık & Kuruyemiş"), ("ÇEKİRDEKSİZ ÜZÜM KG", g.YEME, "Sebze & Meyve"),
    ("RAFİNE TUZ 3 KG", g.YEME, "Kuru Gıda & Bakliyat"), ("TUZ RAFİNE İYOTLU 10 KG", g.YEME, "Kuru Gıda & Bakliyat"),
    ("RAFİNE ŞEKER", g.YEME, None), ("RAF", g.DEMIRBAS, "Raf & Kitaplık"), ("KİTAPLIK RAFI", g.DEMIRBAS, "Raf & Kitaplık"),
    ("İSTİF RAFI 4 KATLI", g.DEMIRBAS, "Raf & Kitaplık"), ("ÇELİK RAF 43*93", g.DEMIRBAS, "Raf & Kitaplık"),
    ("SİMLİ KARTON 50X70", g.KIRTASIYE, SANAT), ("SİMLİ FON KARTONU 50X70", g.KIRTASIYE, SANAT), ("SİMLİ EVA 10'LU", g.KIRTASIYE, SANAT),
    ("SİMLİ YAPIŞTIRICI", g.KIRTASIYE, SANAT), ("SİMLİ BALON 10'LU", g.ORGANIZASYON, None),
    ("BOYUTLU BOYA 60 ML KAHVERENGİ", g.KIRTASIYE, SANAT), ("PARMAK BOYASI KAHVERENGİ 500 ML", g.KIRTASIYE, SANAT),
    ("AKRİLİK BOYA KAHVE 500 ML", g.KIRTASIYE, SANAT), ("DUVAR BOYASI KAHVE 15 LT", g.TAMIR, YAPI),
    ("FON KARTONU KAHVERENGİ", g.KIRTASIYE, SANAT), ("ÇÖP KOVASI KAHVERENGİ", g.TEMIZLIK, None),
    ("%100 PAMUK İPLİK TİŞÖRT", g.GIYIM, None), ("PENYE İPLİK POLO YAKA", g.GIYIM, None),
    ("ÖRGÜ İPİ 100 GR", g.KIRTASIYE, SANAT), ("EL ÖRGÜ İPLİĞİ", g.KIRTASIYE, SANAT), ("İPLİK YUMAK", g.KIRTASIYE, SANAT),
    ("SSD 240 GB", g.KIRTASIYE, BILISIM_SARF), ("240GB SATA SSD 2.5", g.KIRTASIYE, BILISIM_SARF),
    ("8 GB DDR4 RAM BELLEK", g.KIRTASIYE, BILISIM_SARF), ("HARİCİ HARDDISK 1 TB", g.KIRTASIYE, BILISIM_SARF),
    ("KABLOLU KLAVYE", g.KIRTASIYE, BILISIM_SARF), ("KABLOLU Q KLAVYE VE OPTİK MOUSE SETİ", g.KIRTASIYE, BILISIM_SARF),
    ("KABLOSUZ MOUSE SİYAH", g.KIRTASIYE, BILISIM_SARF), ("OPTİK MOUSE", g.KIRTASIYE, BILISIM_SARF),
    ("DİZÜSTÜ BİLGİSAYAR 16 GB RAM 512 GB SSD", g.DEMIRBAS, "Bilgisayar, Dizüstü & Tablet"),
    ("UZATMA KABLOSU 5 M", g.TAMIR, "Elektrik Malzemeleri & Tesisatı"), ("KABLO KANALI 25X16", g.TAMIR, "Elektrik Malzemeleri & Tesisatı"),
    ("KABLOLU MAKARA 25 M", g.TAMIR, "Elektrik Malzemeleri & Tesisatı"),
    ("DAVLUMBAZ SÖNDÜRME SİSTEMİ 3,6 GALON", g.TAMIR, "Yangın Sistemleri Dolum & Bakım"),
    ("MUTFAK OTOMATİK DAVLUMBAZ YSS HAT REVİZESİ", g.TAMIR, "Yangın Sistemleri Dolum & Bakım"),
    ("DAVLUMBAZ 120 CM PASLANMAZ", g.DEMIRBAS, "Endüstriyel Mutfak Ekipmanları"),
    ("SOSİS TABANCASI ALÜMİNYUM", g.TAMIR, HIRDAVAT), ("DANA SOSİS 1 KG", g.YEME, None), ("SOSİS BALON 100'LÜ", g.ORGANIZASYON, None),
    ("SİLİKON TABANCASI 40W", g.TAMIR, HIRDAVAT), ("ZIMBA TABANCASI", g.KIRTASIYE, None),
    ("AMİGURUMİ İPİ", g.KIRTASIYE, SANAT), ("PUNCH İPİ", g.KIRTASIYE, SANAT), ("PUNCH İĞNESİ SETİ", g.KIRTASIYE, SANAT),
    ("RAFYA 200 M", g.KIRTASIYE, SANAT), ("SATEN KURDELE 10 MM", g.KIRTASIYE, SANAT), ("KEÇE 50X70", g.KIRTASIYE, SANAT),
    ("EVA 20X30 10 RENK", g.KIRTASIYE, SANAT), ("PONPON 100'LÜ", g.KIRTASIYE, SANAT), ("MAKROME İPİ 3 MM", g.KIRTASIYE, SANAT),
    ("KEÇELİ KALEM 12'Lİ", g.KIRTASIYE, "Kalem & Yazı Gereçleri"), ("PÜSKÜLLÜ PASPAS", g.TEMIZLIK, None),
    ("PANİK BAR", g.TAMIR, HIRDAVAT), ("YER MENTEŞESİ", g.TAMIR, HIRDAVAT), ("KÖŞEBENT PROFİL 30X30", g.TAMIR, HIRDAVAT),
    ("DÜBEL 8 MM", g.TAMIR, HIRDAVAT), ("GÖMLEKLİ ÇELİK DÜBEL M8", g.TAMIR, HIRDAVAT), ("MATKAP UCU 6 MM", g.TAMIR, HIRDAVAT),
    ("MATKAP UÇLU VİDA 3,5X25", g.TAMIR, HIRDAVAT), ("VİDA 4X40", g.TAMIR, HIRDAVAT), ("ERKEK GÖMLEK", g.GIYIM, None),
    ("ŞARJLI MATKAP", g.DEMIRBAS, ATOLYE), ("AKÜLÜ VİDALAMA 20 V", g.DEMIRBAS, ATOLYE), ("DARBELİ MATKAP", g.DEMIRBAS, ATOLYE),
    ("MASA ÖRTÜSÜ KAĞIT 100X120", g.YEME, SARF), ("TOPLANTI MASASI", g.DEMIRBAS, "Masa"),
    ("CAM TEMİZLEYİCİ 1 LT", g.TEMIZLIK, None), ("AHŞAP TEMİZLEYİCİ 750 ML", g.TEMIZLIK, None),
    ("HAVA TEMİZLEYİCİ CİHAZ", g.DEMIRBAS, None), ("ODA SPREYİ KAVUN 350 ML", g.TEMIZLIK, None), ("KARPUZ KG", g.YEME, "Sebze & Meyve"),
    ("60*60 KASA", g.TAMIR, YAPI), ("ÇELİK KASA", g.DEMIRBAS, None),
]
for metin, bek_grup, bek_alt in ORNEKLER2:
    e = g.kalem_kurali(metin)
    kontrol(f"{metin!r} → {bek_grup}" + (f" / {bek_alt}" if bek_alt else ""),
            e is not None and e[0] == bek_grup and (bek_alt is None or e[1] == bek_alt), e)
zayif_mi = lambda m: (g.kalem_eslesmesi(m) or (None, None, None))[2]
kontrol("ölçü tek başına zayıf sayılmaz (firma geçmişine girer), ama aynı kalemdeki belirleyici ada yol verir",
        zayif_mi("ÖRNEK PARLAK BEYAZ 30*60") is False and grup("PEÇETE 33X33 30'LU") == g.TEMIZLIK)
kontrol("'bahçe', 'iplik', 'simli', 'tezgah', 'kasa', 'kablosuz' tek başına zayıf ipucudur",
        all(zayif_mi(m) for m in ("BAHÇE KÜREĞİ", "İPLİK 4'LÜ", "SİMLİ ADET", "TEZGAH 140*70", "PLASTİK KASA", "KABLOSUZ ZİL")))
s = g.fatura_grupla([("ÖRNEK KAMERA 4 MP", None, 4000), ("NVR KAYIT CİHAZI 16 KANAL", None, 9000), ("HARDDISK 4 TB", None, 5000)],
                    "8888888888", "Hayali Güvenlik Sistemleri", bos)
kontrol("kamera faturasındaki harddisk demirbaşta kalır (zayıf ipucu, fatura bağlamı)", s[2][0] == g.DEMIRBAS, s)
kontrol("kayıt cihazı diski ('7/24 GÜVENLİK HARDDİSK') güvenlik sistemidir", alt("ÖRNEK 8 TB 7/24 GÜVENLİK HARDDİSK") == "Güvenlik Sistemleri")
# satıcının satış programının eklediği belge bilgisi malı anlatmaz
_belge = "319 - 05/09/2022 KASA=1 FISNO=28 NAKIT fatura tipi:EA-E-Arsiv Satis Faturasi"
s = g.fatura_grupla([("172-DOLMA BIBER", _belge, 50), (_belge, "178-DOMATES", 40)], "9999999999", "Hayali Manav", bos)
kontrol("'fatura tipi: … E-Arşiv Satış Faturası' eki satırı bilişim hizmeti yapmaz", [x[0] for x in s] == [g.YEME, g.YEME], s)
kontrol("gerçek e-arşiv hizmeti bilişimde kalır", grup("E-ARŞİV FATURA KONTÖRÜ 1000 ADET") == g.BILISIM and grup("e-Arşiv Kullanım Bedeli") == g.BILISIM)
kontrol("kural sürümü tamsayıdır ve en az 3'tür", isinstance(g.KURAL_SURUMU, int) and g.KURAL_SURUMU >= 3)

# ---- SSD / disk: VUK demirbaş sınırına göre (karar 01.12.2026). Elle hesap: sınır 12.000 TL (2026)
_sarf = (g.KIRTASIYE, g.BILISIM_SARF, g.KAYNAK_KURAL)
_dk = g.disk_sinir_karari
kontrol("disk: birim tutarı sınırı aşan SSD Demirbaş'a gider (1 adet 15.000 TL > 12.000)",
        _dk(_sarf, "SAMSUNG 990 PRO 4TB NVME SSD", None, 15000, 1, 12000) == (g.DEMIRBAS, g.DISK_DEMIRBAS_ALT, g.KAYNAK_KURAL))
kontrol("disk: sınırı aşmayan SSD Bilişim Sarf'ta kalır (1 adet 3.500 TL)",
        _dk(_sarf, "KINGSTON 1TB SSD", None, 3500, 1, 12000) == _sarf)
kontrol("disk: birim tutar = tutar ÷ miktar (10 adet toplam 40.000 → birim 4.000 < 12.000: Bilişim Sarf)",
        _dk(_sarf, "SEAGATE 2TB HDD", None, 40000, 10, 12000) == _sarf)
kontrol("disk: sınıra eşit tutar aşmış sayılmaz (12.000 = 12.000: Bilişim Sarf)",
        _dk(_sarf, "HARDDISK 8TB", None, 12000, 1, 12000) == _sarf)
kontrol("disk: Demirbaş'ta (güvenlik kayıt diski) duran ama sınırı aşmayan disk Bilişim Sarf'a döner",
        _dk((g.DEMIRBAS, "Güvenlik Sistemleri", g.KAYNAK_KURAL), "7/24 GÜVENLİK HARDDISK 4TB", None, 4000, 1, 12000) == _sarf)
kontrol("disk: sınırı aşan güvenlik kayıt diski kendi Demirbaş alt grubunda kalır",
        _dk((g.DEMIRBAS, "Güvenlik Sistemleri", g.KAYNAK_KURAL), "7/24 GÜVENLİK HARDDISK 20TB", None, 14000, 1, 12000)
        == (g.DEMIRBAS, "Güvenlik Sistemleri", g.KAYNAK_KURAL))
kontrol("disk: elle atanmış satıra dokunulmaz", _dk((g.DEMIRBAS, "Masa", g.KAYNAK_ELLE), "SSD 500GB", None, 2000, 1, 12000)
        == (g.DEMIRBAS, "Masa", g.KAYNAK_ELLE)
        and _dk((g.KIRTASIYE, g.BILISIM_SARF, g.KAYNAK_SATIR), "SSD 8TB", None, 50000, 1, 12000) == (g.KIRTASIYE, g.BILISIM_SARF, g.KAYNAK_SATIR))
kontrol("disk: RAM, USB bellek, hafıza kartı ve disk olmayan satır bu kuralın dışında",
        _dk(_sarf, "DDR4 16GB RAM", None, 50000, 1, 12000) == _sarf and _dk(_sarf, "USB BELLEK 64GB", None, 50000, 1, 12000) == _sarf
        and _dk((g.DEMIRBAS, "Masa", g.KAYNAK_KURAL), "OFİS MASASI", None, 3000, 1, 12000) == (g.DEMIRBAS, "Masa", g.KAYNAK_KURAL))
kontrol("disk: sınır ya da tutar bilinmiyorsa satır olduğu gibi kalır",
        _dk(_sarf, "SSD 4TB", None, 20000, 1, None) == _sarf and _dk(_sarf, "SSD 4TB", None, None, 1, 12000) == _sarf)
kontrol("disk tanıma: SSD / NVMe / HDD / harddisk / sabit disk / harici disk evet; 'disk fren', 'diskalifiye', 'SATA kablo' hayır",
        all(g.disk_mi(x) for x in ("1TB SSD", "M.2 NVME 512GB", "WD HDD 2TB", "HARD DISK 1TB", "harici disk 2tb", "SABİT DİSK"))
        and not any(g.disk_mi(x) for x in ("DİSK FREN BALATASI", "diskalifiye", "SATA KABLO", "SSDXY")))
kontrol("disk tanıma: diski özellik olarak anan cihaz (dizüstü, kayıt cihazı, kamera) disk sayılmaz; gruplaması değişmez",
        not any(g.disk_mi(x) for x in ("Asus Vivobook Go 15 Ryzen 5 8GB 512GB SSD", "LENOVO IDEAPAD 1TB SSD", "HIKVISION NVR 8 KANAL 2TB HDD",
                                         "DAHUA DVR + 1TB HARDDISK", "HP ALL IN ONE I5 512 SSD"))
        and _dk((g.DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", g.KAYNAK_KURAL), "Asus Vivobook Go 15 Ryzen 5 512GB SSD", None, 9167, 1, 12000)
        == (g.DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", g.KAYNAK_KURAL))
kontrol("yeni alt grup adı uydurulmadı (hepsi tek bir gruba bağlı)",
        all(len([gr for gr, l in g.tum_alt_gruplar().items() if a in l]) == 1 for l in g.tum_alt_gruplar().values() for a in l))

hatali = [a for a, ok in sonuclar if not ok]
print(f"\n{len(sonuclar) - len(hatali)} / {len(sonuclar)} test geçti.")
sys.exit(1 if hatali else 0)
