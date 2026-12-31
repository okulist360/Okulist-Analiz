# Tüm hakları Dijital Eğitim'e aittir.
import hashlib
import hmac
import json
import os
import re
import sqlite3
import threading
from datetime import date, datetime
from pathlib import Path

import veritabani as vt

DB_ADI = "kayit.db"
SIFRE_TUR = 200_000
EN_AZ_SIFRE = 6
YAYGIN_SIFRELER = vt.YAYGIN_SIFRELER
GIRIS_HAK, GIRIS_PENCERE_DK, GIRIS_KILIT_DK = 5, 15, 5
ADRES_HAK = 60
_BILINMEYEN = {}
_BILINMEYEN_TUZ = os.urandom(16)
HESAP_YAYGIN_HAK, HESAP_BEKLE_SN = 20, 30
HESAP_AG_KILIT_DK = 15

ROLLER = {"on_kayit": "Ön kayıt", "kayit": "Kayıt", "muhasebe": "Muhasebe", "yonetici": "Yönetici", "izleyici": "İzleyici",
          "mudur_yardimcisi": "Müdür yardımcısı", "destek": "Destek hizmetleri", "asci": "Aşçı"}
IZINLER = {
    "gor": {"on_kayit", "kayit", "muhasebe", "yonetici", "izleyici"},
    "kayit_yaz": {"on_kayit", "kayit", "muhasebe", "yonetici"},
    "sozlesme_onay": {"kayit", "muhasebe", "yonetici"},
    "tutar_gor": {"muhasebe", "yonetici", "izleyici"},
    "odeme_gor": {"kayit", "muhasebe", "yonetici", "izleyici"},
    "on_muhasebe_gor": {"muhasebe", "yonetici", "izleyici"},
    "tahsilat_yaz": {"kayit", "muhasebe", "yonetici"},
    "onay": {"muhasebe", "yonetici"},
    "muhasebe_yaz": {"muhasebe", "yonetici"},
    "gider_gor": {"muhasebe", "yonetici", "izleyici"},
    "gider_yaz": {"muhasebe", "yonetici"},
    "yonetim": {"yonetici"},
    "analiz": {"muhasebe", "yonetici", "izleyici"},
    "analiz_yaz": {"muhasebe", "yonetici"},
    "egitim_gor": {"mudur_yardimcisi", "muhasebe", "yonetici", "izleyici"},
    "egitim_yaz": {"mudur_yardimcisi", "yonetici"},
    "egitim_ucret": {"muhasebe", "yonetici"},
    "servis_maliyet": {"muhasebe", "yonetici"},
    "satis_teslim": {"destek", "muhasebe", "yonetici"},
    "stok_gor": {"muhasebe", "yonetici", "izleyici"},
    "stok_yaz": {"muhasebe", "yonetici"},
    "yemekhane_gor": {"asci", "muhasebe", "yonetici", "izleyici"},
    "yemekhane_yaz": {"asci", "muhasebe", "yonetici"},
    "yemekhane_fiyat": {"asci", "muhasebe", "yonetici", "izleyici"},
    "yemekhane_muhasebe": {"muhasebe", "yonetici"},
    "kvkk_yaz": {"on_kayit", "kayit", "muhasebe", "yonetici"},
    "kayit_muhasebe_yaz": {"muhasebe", "yonetici"},
    "yonetim_yaz": {"yonetici"},
}
MODUL_IZINLERI = {
    "gor": 1, "kayit_yaz": 1, "sozlesme_onay": 1, "tutar_gor": 1, "odeme_gor": 1, "tahsilat_yaz": 1, "onay": 1, "yonetim": 1, "kvkk_yaz": 1,
    "kayit_muhasebe_yaz": 1, "yonetim_yaz": 1,
    "egitim_gor": 2, "egitim_yaz": 2, "egitim_ucret": 2, "servis_maliyet": 2, "satis_teslim": 2, "stok_gor": 2, "stok_yaz": 2,
    "yemekhane_gor": 2, "yemekhane_yaz": 2, "yemekhane_fiyat": 2, "yemekhane_muhasebe": 2,
    "on_muhasebe_gor": 3, "muhasebe_yaz": 3, "gider_gor": 3, "gider_yaz": 3,
}
IZINLER["satinalma_talep"] = {"mudur_yardimcisi", "asci", "destek", "muhasebe", "yonetici"}
MODUL_IZINLERI["satinalma_talep"] = 3
IZINLER["alacak_takip"] = {"kayit", "muhasebe", "yonetici"}
MODUL_IZINLERI["alacak_takip"] = 1
IZINLER["ayrilma_nedeni"] = {"kayit", "muhasebe", "yonetici"}
MODUL_IZINLERI["ayrilma_nedeni"] = 1
IZINLER["servis_telefon"] = {"muhasebe", "yonetici"}
MODUL_IZINLERI["servis_telefon"] = 2

SEMA = """
CREATE TABLE IF NOT EXISTS kullanicilar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ad TEXT NOT NULL UNIQUE COLLATE NOCASE, tam_ad TEXT, rol TEXT NOT NULL,
    sifre TEXT NOT NULL, aktif INTEGER NOT NULL DEFAULT 1, yanlis INTEGER NOT NULL DEFAULT 0, kilit_bitis TEXT,
    degistir INTEGER NOT NULL DEFAULT 0, olusturma TEXT);
CREATE TABLE IF NOT EXISTS ayar (anahtar TEXT PRIMARY KEY, deger TEXT);
CREATE TABLE IF NOT EXISTS sirketler (id INTEGER PRIMARY KEY AUTOINCREMENT, ad TEXT NOT NULL UNIQUE, vkn TEXT, aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS subeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ad TEXT NOT NULL,
    okul_adi TEXT, kod TEXT, aktif INTEGER DEFAULT 1, UNIQUE (sirket_id, ad));
CREATE TABLE IF NOT EXISTS kalemler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kod TEXT NOT NULL UNIQUE, ad TEXT NOT NULL, kdv_oran REAL NOT NULL DEFAULT 0,
    sira INTEGER, istege_bagli INTEGER DEFAULT 1, luca_kod TEXT, aktif INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS ilan_ucretleri (
    sube_id INTEGER NOT NULL, donem INTEGER NOT NULL, sinif TEXT NOT NULL, kalem_id INTEGER NOT NULL, tutar INTEGER NOT NULL,
    PRIMARY KEY (sube_id, donem, sinif, kalem_id));
CREATE TABLE IF NOT EXISTS veliler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, tckn TEXT, ad TEXT NOT NULL, meslek TEXT, cep TEXT, is_tel TEXT, eposta TEXT,
    ev_adres TEXT, is_adres TEXT, surum INTEGER NOT NULL DEFAULT 1, zaman TEXT);
CREATE TABLE IF NOT EXISTS ogrenciler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, tckn TEXT, ad TEXT NOT NULL, adres TEXT, ilk_kayit TEXT,
    veli_id INTEGER REFERENCES veliler(id), surum INTEGER NOT NULL DEFAULT 1, zaman TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS ogrenci_tckn ON ogrenciler(tckn) WHERE tckn IS NOT NULL AND tckn <> '';
CREATE TABLE IF NOT EXISTS cariler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), tur TEXT NOT NULL,
    ad TEXT NOT NULL, vkn TEXT, veli_id INTEGER REFERENCES veliler(id), luca_kod TEXT, aktif INTEGER DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS cari_veli ON cariler(sirket_id, veli_id) WHERE veli_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS cari_vkn ON cariler(sirket_id, tur, vkn) WHERE vkn IS NOT NULL AND vkn <> '';
CREATE TABLE IF NOT EXISTS cari_donem_kodlari (
    cari_id INTEGER NOT NULL REFERENCES cariler(id), donem INTEGER NOT NULL, sirket_id INTEGER NOT NULL, luca_kod TEXT NOT NULL,
    zaman TEXT, PRIMARY KEY (cari_id, donem));
CREATE UNIQUE INDEX IF NOT EXISTS cari_donem_kod_tek ON cari_donem_kodlari(sirket_id, luca_kod);
CREATE TABLE IF NOT EXISTS cari_kod_eslemeleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, cari_id INTEGER NOT NULL, donem INTEGER, eski_kod TEXT,
    yeni_kod TEXT NOT NULL, luca_satir INTEGER NOT NULL DEFAULT 0, kaynak TEXT NOT NULL, kullanici TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS sozlesmeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, no TEXT UNIQUE, ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id),
    veli_id INTEGER NOT NULL REFERENCES veliler(id), sube_id INTEGER NOT NULL REFERENCES subeler(id),
    donem INTEGER NOT NULL, sinif TEXT NOT NULL, tarih TEXT NOT NULL, durum TEXT NOT NULL DEFAULT 'taslak',
    odeme_sekli TEXT, indirimler TEXT, burs_oran REAL DEFAULT 0, ucretsiz_neden TEXT, fiyat_notu TEXT,
    tavan_ucret INTEGER, onceki_id INTEGER, onay_notu TEXT, onaylayan TEXT, ayrilis_tarihi TEXT, ayrilis_neden TEXT,
    olusturan TEXT, zaman TEXT, surum INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS sozlesme_tek ON sozlesmeler(ogrenci_id, donem) WHERE durum <> 'iptal';
CREATE TABLE IF NOT EXISTS sozlesme_kalem (
    sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id), kalem_id INTEGER NOT NULL REFERENCES kalemler(id),
    ilan INTEGER NOT NULL DEFAULT 0, belirlenen INTEGER NOT NULL DEFAULT 0, indirim INTEGER NOT NULL DEFAULT 0,
    net INTEGER NOT NULL DEFAULT 0, kdv_oran REAL NOT NULL DEFAULT 0, PRIMARY KEY (sozlesme_id, kalem_id));
CREATE TABLE IF NOT EXISTS taksitler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id), sira INTEGER NOT NULL,
    vade TEXT NOT NULL, tutar INTEGER NOT NULL, arac TEXT NOT NULL DEFAULT 'havale', senet_no TEXT,
    iptal INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS hesaplar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), tur TEXT NOT NULL,
    ad TEXT NOT NULL, komisyon REAL DEFAULT 0, valor_gun INTEGER DEFAULT 0, bagli_hesap_id INTEGER, luca_kod TEXT,
    aktif INTEGER DEFAULT 1, UNIQUE (sirket_id, ad));
CREATE TABLE IF NOT EXISTS evraklar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), tur TEXT NOT NULL,
    yon TEXT NOT NULL, cari_id INTEGER REFERENCES cariler(id), no TEXT, banka TEXT, vade TEXT NOT NULL,
    tutar INTEGER NOT NULL, durum TEXT NOT NULL, taksit_id INTEGER, aciklama TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS hareketler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), tarih TEXT NOT NULL,
    tur TEXT NOT NULL, tutar INTEGER NOT NULL, cari_id INTEGER REFERENCES cariler(id), cari_tutar INTEGER NOT NULL DEFAULT 0,
    hesap_id INTEGER REFERENCES hesaplar(id), hesap_tutar INTEGER NOT NULL DEFAULT 0,
    karsi_hesap_id INTEGER REFERENCES hesaplar(id), karsi_tutar INTEGER NOT NULL DEFAULT 0, arac TEXT, aciklama TEXT,
    belge_no TEXT, gider_turu TEXT, sozlesme_id INTEGER, evrak_id INTEGER, fatura_uuid TEXT, iptal_id INTEGER,
    iptal INTEGER NOT NULL DEFAULT 0, aktarim_id INTEGER, kullanici TEXT, zaman TEXT);
CREATE INDEX IF NOT EXISTS hareket_cari ON hareketler(cari_id);
CREATE INDEX IF NOT EXISTS hareket_hesap ON hareketler(hesap_id);
CREATE UNIQUE INDEX IF NOT EXISTS hareket_fatura ON hareketler(fatura_uuid) WHERE fatura_uuid IS NOT NULL AND iptal = 0 AND iptal_id IS NULL;
CREATE TABLE IF NOT EXISTS esleme (
    hareket_id INTEGER NOT NULL REFERENCES hareketler(id), taksit_id INTEGER NOT NULL REFERENCES taksitler(id),
    tutar INTEGER NOT NULL, PRIMARY KEY (hareket_id, taksit_id));
CREATE INDEX IF NOT EXISTS esleme_taksit ON esleme(taksit_id);
CREATE INDEX IF NOT EXISTS hareket_iptal_id ON hareketler(iptal_id);
CREATE INDEX IF NOT EXISTS hareket_sozlesme ON hareketler(sozlesme_id);
CREATE INDEX IF NOT EXISTS taksit_sozlesme ON taksitler(sozlesme_id);
CREATE TABLE IF NOT EXISTS aktarimlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, tur TEXT NOT NULL, zaman TEXT, kullanici TEXT, aciklama TEXT, adet INTEGER);
CREATE TABLE IF NOT EXISTS fatura_listesi (
    sozlesme_id INTEGER NOT NULL, ay TEXT NOT NULL, kalem_id INTEGER NOT NULL, tutar INTEGER NOT NULL, aktarim_id INTEGER,
    PRIMARY KEY (sozlesme_id, ay, kalem_id));
CREATE TABLE IF NOT EXISTS sayaclar (anahtar TEXT PRIMARY KEY, son INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS indirim_kalemleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ad TEXT NOT NULL, tur TEXT NOT NULL DEFAULT 'diger', oran REAL NOT NULL,
    kural TEXT, aktif INTEGER NOT NULL DEFAULT 1, ekleyen TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS sozlesme_indirim (
    sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id), sira INTEGER NOT NULL,
    kalem_id INTEGER NOT NULL REFERENCES indirim_kalemleri(id), oran REAL NOT NULL, tutar INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (sozlesme_id, sira));
CREATE TABLE IF NOT EXISTS gunluk (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT NOT NULL, kullanici TEXT, islem TEXT NOT NULL, hedef TEXT,
    onceki TEXT, yeni TEXT, onceki_ozet TEXT, ozet TEXT, anonim TEXT);
CREATE TABLE IF NOT EXISTS belgeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sozlesme_id INTEGER REFERENCES sozlesmeler(id), ogrenci_id INTEGER REFERENCES ogrenciler(id),
    tur TEXT NOT NULL, ad TEXT NOT NULL, dosya TEXT NOT NULL, boyut INTEGER, ozet TEXT, yukleyen TEXT, zaman TEXT,
    iptal INTEGER NOT NULL DEFAULT 0, iptal_eden TEXT, iptal_neden TEXT);
CREATE TABLE IF NOT EXISTS giris_denemeleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT NOT NULL, adres TEXT, ad TEXT, basarili INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS giris_adres ON giris_denemeleri(adres, zaman);
CREATE INDEX IF NOT EXISTS giris_ad ON giris_denemeleri(ad, zaman);
CREATE TABLE IF NOT EXISTS mutabakat (
    hareket_id INTEGER NOT NULL REFERENCES hareketler(id), hesap_id INTEGER NOT NULL, dokum_tarih TEXT, dokum_tutar INTEGER,
    dokum_anahtar TEXT NOT NULL, onaylayan TEXT, zaman TEXT, UNIQUE (hareket_id, hesap_id));
CREATE UNIQUE INDEX IF NOT EXISTS mutabakat_anahtar ON mutabakat(hesap_id, dokum_anahtar);
CREATE TABLE IF NOT EXISTS erisim (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT NOT NULL, kullanici TEXT, tur TEXT NOT NULL, hedef TEXT, toplu INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS erisim_hedef ON erisim(hedef, zaman);
CREATE TABLE IF NOT EXISTS rizalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, veli_id INTEGER, ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id), amac TEXT NOT NULL,
    verildi INTEGER NOT NULL, tarih TEXT, geri_alma TEXT, kaydeden TEXT, zaman TEXT, gecersiz TEXT);
CREATE INDEX IF NOT EXISTS riza_ogrenci ON rizalar(ogrenci_id, amac, id);
CREATE TABLE IF NOT EXISTS metin_surumleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, tur TEXT NOT NULL, metin TEXT NOT NULL, ozet TEXT, yapan TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS imha_tutanaklari (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT, yapan TEXT, ogrenci INTEGER, veli INTEGER, saklama_yil TEXT, aciklama TEXT);
CREATE TABLE IF NOT EXISTS gorusmeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER REFERENCES subeler(id), donem INTEGER NOT NULL, tarih TEXT NOT NULL,
    ogrenci_ad TEXT, veli_ad TEXT, telefon TEXT, eposta TEXT, sinif TEXT, kaynak TEXT, durum TEXT NOT NULL DEFAULT 'gorusuldu',
    notlar TEXT, ogrenci_id INTEGER REFERENCES ogrenciler(id), kaydeden TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS kdv_gecmisi (
    kalem_id INTEGER NOT NULL REFERENCES kalemler(id), baslangic TEXT NOT NULL, oran REAL NOT NULL, yapan TEXT, zaman TEXT,
    PRIMARY KEY (kalem_id, baslangic));
CREATE TABLE IF NOT EXISTS kapali_aylar (
    sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ay TEXT NOT NULL, kapatan TEXT, zaman TEXT, PRIMARY KEY (sirket_id, ay));
CREATE TABLE IF NOT EXISTS ay_kapanis_izi (
    id INTEGER PRIMARY KEY, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ay TEXT NOT NULL, kapatan TEXT, zaman TEXT,
    fis INTEGER NOT NULL, borc INTEGER NOT NULL, alacak INTEGER NOT NULL, ozet TEXT NOT NULL, fisler TEXT NOT NULL,
    degisen INTEGER NOT NULL DEFAULT 0, fark INTEGER NOT NULL DEFAULT 0, acan TEXT, acma_zaman TEXT, acma_neden TEXT);
CREATE TABLE IF NOT EXISTS kapali_ay_tahakkuk (
    sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ay TEXT NOT NULL, sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id), donem INTEGER NOT NULL,
    sube_id INTEGER NOT NULL, tutar INTEGER NOT NULL, PRIMARY KEY (sirket_id, ay, sozlesme_id));
CREATE TABLE IF NOT EXISTS kapali_ay_kodlari (
    sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ay TEXT NOT NULL, icerik TEXT NOT NULL, zaman TEXT, PRIMARY KEY (sirket_id, ay));
CREATE TABLE IF NOT EXISTS kapali_ay_butce (
    sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ay TEXT NOT NULL, birim TEXT NOT NULL DEFAULT '', icerik TEXT NOT NULL, zaman TEXT,
    PRIMARY KEY (sirket_id, ay, birim));
CREATE TABLE IF NOT EXISTS kapali_ay_fis (
    sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ay TEXT NOT NULL, icerik TEXT NOT NULL, zaman TEXT, PRIMARY KEY (sirket_id, ay));
CREATE TABLE IF NOT EXISTS hesap_plani (
    kod TEXT PRIMARY KEY, ad TEXT NOT NULL, aktif INTEGER NOT NULL DEFAULT 1, ekleyen TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS gider_belgeleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), sube_id INTEGER REFERENCES subeler(id),
    hareket_id INTEGER NOT NULL REFERENCES hareketler(id), tur TEXT NOT NULL, belge_tarihi TEXT NOT NULL, odeme_tarihi TEXT NOT NULL,
    belge_no TEXT, ettn TEXT, satici_unvan TEXT, satici_vkn TEXT, vergi_dairesi TEXT, aciklama TEXT,
    matrah INTEGER NOT NULL, kdv INTEGER NOT NULL, toplam INTEGER NOT NULL, kdv_indirilir INTEGER NOT NULL DEFAULT 1,
    isletme_adina INTEGER NOT NULL DEFAULT 1, odeme TEXT NOT NULL, hesap_id INTEGER REFERENCES hesaplar(id),
    cari_id INTEGER REFERENCES cariler(id), kaynak TEXT, dosya_ozeti TEXT, okuma TEXT, kullanici TEXT, zaman TEXT);
CREATE INDEX IF NOT EXISTS gider_belge_hareket ON gider_belgeleri(hareket_id);
CREATE INDEX IF NOT EXISTS gider_belge_tarih ON gider_belgeleri(sirket_id, belge_tarihi);
CREATE TABLE IF NOT EXISTS gider_belge_kalemleri (
    belge_id INTEGER NOT NULL REFERENCES gider_belgeleri(id), sira INTEGER NOT NULL, hesap_kodu TEXT NOT NULL, hesap_adi TEXT,
    butce_kodu TEXT, aciklama TEXT, oran REAL NOT NULL, tutar INTEGER NOT NULL, matrah INTEGER NOT NULL, kdv INTEGER NOT NULL,
    gider INTEGER NOT NULL, PRIMARY KEY (belge_id, sira));
CREATE TABLE IF NOT EXISTS gider_belge_fis (
    belge_id INTEGER NOT NULL REFERENCES gider_belgeleri(id), sira INTEGER NOT NULL, hesap_kodu TEXT NOT NULL, hesap_adi TEXT,
    borc INTEGER NOT NULL DEFAULT 0, alacak INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (belge_id, sira));
CREATE TABLE IF NOT EXISTS gider_belge_gorsel (
    belge_id INTEGER NOT NULL REFERENCES gider_belgeleri(id), sira INTEGER NOT NULL, tur TEXT NOT NULL DEFAULT 'image/jpeg',
    veri BLOB NOT NULL, PRIMARY KEY (belge_id, sira));
CREATE TABLE IF NOT EXISTS yardim_sorular (
    id INTEGER PRIMARY KEY AUTOINCREMENT, zaman TEXT, rol TEXT, soru TEXT, bulundu INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS aktarilan_fis (
    hareket_id INTEGER NOT NULL REFERENCES hareketler(id), sira INTEGER NOT NULL, hesap_kodu TEXT NOT NULL, hesap_adi TEXT,
    borc INTEGER NOT NULL DEFAULT 0, alacak INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (hareket_id, sira));
CREATE TABLE IF NOT EXISTS hareket_fis (
    hareket_id INTEGER NOT NULL REFERENCES hareketler(id), sira INTEGER NOT NULL, hesap_kodu TEXT NOT NULL, hesap_adi TEXT,
    borc INTEGER NOT NULL DEFAULT 0, alacak INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (hareket_id, sira));
CREATE TABLE IF NOT EXISTS eg_ogretmenler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), ad TEXT NOT NULL, kisa TEXT, brans TEXT,
    gorev TEXT, tur TEXT NOT NULL DEFAULT 'kadrolu', maas_saat INTEGER NOT NULL DEFAULT 20, ucretli_saat INTEGER NOT NULL DEFAULT 20,
    ek_ders_ucret INTEGER NOT NULL DEFAULT 0, giris TEXT, cikis TEXT, gunluk_max INTEGER, aktif INTEGER NOT NULL DEFAULT 1, zaman TEXT,
    cinsiyet TEXT);
CREATE TABLE IF NOT EXISTS eg_dersler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), ad TEXT NOT NULL, kisa TEXT, brans TEXT,
    aktif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS eg_siniflar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), ad TEXT NOT NULL, kademe TEXT,
    gunluk_max INTEGER, aktif INTEGER NOT NULL DEFAULT 1, zil_id INTEGER, cinsiyet TEXT);
CREATE TABLE IF NOT EXISTS eg_derslikler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), ad TEXT NOT NULL,
    aktif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS eg_zil (
    sube_id INTEGER NOT NULL, saat INTEGER NOT NULL, baslangic TEXT, bitis TEXT, PRIMARY KEY (sube_id, saat));
CREATE TABLE IF NOT EXISTS eg_zil_cizelge (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ad TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS eg_zil_ek (
    cizelge_id INTEGER NOT NULL, saat INTEGER NOT NULL, baslangic TEXT NOT NULL, bitis TEXT NOT NULL, PRIMARY KEY (cizelge_id, saat));
CREATE TABLE IF NOT EXISTS eg_kapali (
    sube_id INTEGER NOT NULL, tur TEXT NOT NULL, hedef_id INTEGER NOT NULL, gun INTEGER NOT NULL, saat INTEGER NOT NULL,
    PRIMARY KEY (sube_id, tur, hedef_id, gun, saat));
CREATE TABLE IF NOT EXISTS eg_zumre (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, brans TEXT NOT NULL, gun INTEGER NOT NULL, saat INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS eg_atamalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), ders_id INTEGER NOT NULL REFERENCES eg_dersler(id),
    ogretmen_id INTEGER NOT NULL REFERENCES eg_ogretmenler(id), sinif_id INTEGER NOT NULL REFERENCES eg_siniflar(id),
    saat INTEGER NOT NULL, blok TEXT NOT NULL, grup TEXT, derslik_id INTEGER, aktif INTEGER NOT NULL DEFAULT 1,
    gunde_cok INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS eg_programlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), ad TEXT NOT NULL, baslangic TEXT,
    durum TEXT NOT NULL DEFAULT 'taslak', aciklama TEXT, olusturan TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS eg_kartlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, program_id INTEGER NOT NULL REFERENCES eg_programlar(id), atama_id INTEGER,
    ders_id INTEGER NOT NULL, ogretmen_id INTEGER NOT NULL, sinif_id INTEGER NOT NULL, derslik_id INTEGER, uzunluk INTEGER NOT NULL,
    blok_sira INTEGER NOT NULL DEFAULT 0, grup TEXT, gun INTEGER, saat INTEGER, kilit INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS eg_kart_program ON eg_kartlar(program_id);
CREATE TABLE IF NOT EXISTS eg_yokluk (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ogretmen_id INTEGER NOT NULL REFERENCES eg_ogretmenler(id),
    baslangic TEXT NOT NULL, bitis TEXT NOT NULL, saat_bas INTEGER, saat_bit INTEGER, tur TEXT NOT NULL,
    iptal INTEGER NOT NULL DEFAULT 0, kullanici TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS eg_ikame (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, tarih TEXT NOT NULL, saat INTEGER NOT NULL, sinif_id INTEGER NOT NULL,
    ders_id INTEGER, asil_id INTEGER NOT NULL, islem TEXT NOT NULL, ikame_id INTEGER, aciklama TEXT, kullanici TEXT, zaman TEXT,
    UNIQUE (sube_id, tarih, saat, sinif_id, asil_id));
CREATE TABLE IF NOT EXISTS eg_tatil (
    sube_id INTEGER NOT NULL, tarih TEXT NOT NULL, kod TEXT NOT NULL, ad TEXT, PRIMARY KEY (sube_id, tarih));
CREATE TABLE IF NOT EXISTS eg_ek_saat (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ogretmen_id INTEGER NOT NULL, tarih TEXT NOT NULL,
    saat INTEGER NOT NULL, tur TEXT NOT NULL DEFAULT 'takviye', aciklama TEXT, kullanici TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS st_urunler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), ad TEXT NOT NULL, kategori TEXT,
    beden TEXT NOT NULL DEFAULT '', kdv_oran REAL NOT NULL DEFAULT 10, fiyat INTEGER NOT NULL DEFAULT 0, en_az INTEGER NOT NULL DEFAULT 0,
    stok INTEGER NOT NULL DEFAULT 0, stok_deger INTEGER NOT NULL DEFAULT 0, son_maliyet INTEGER NOT NULL DEFAULT 0,
    aktif INTEGER NOT NULL DEFAULT 1, zaman TEXT, UNIQUE (sirket_id, ad, beden));
CREATE TABLE IF NOT EXISTS st_fiyat_gecmisi (
    urun_id INTEGER NOT NULL REFERENCES st_urunler(id), zaman TEXT NOT NULL, eski INTEGER, yeni INTEGER, kullanici TEXT);
CREATE TABLE IF NOT EXISTS st_esleme (
    sirket_id INTEGER NOT NULL, satici_vkn TEXT NOT NULL, satir_adi TEXT NOT NULL, urun_id INTEGER NOT NULL REFERENCES st_urunler(id),
    PRIMARY KEY (sirket_id, satici_vkn, satir_adi));
CREATE TABLE IF NOT EXISTS st_hareket (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, urun_id INTEGER NOT NULL REFERENCES st_urunler(id),
    tarih TEXT NOT NULL, tur TEXT NOT NULL, miktar INTEGER NOT NULL, maliyet INTEGER NOT NULL DEFAULT 0, kaynak TEXT, satir INTEGER,
    aciklama TEXT, kullanici TEXT, zaman TEXT);
CREATE INDEX IF NOT EXISTS st_hareket_urun ON st_hareket(urun_id);
CREATE UNIQUE INDEX IF NOT EXISTS st_hareket_fatura ON st_hareket(kaynak, satir) WHERE tur IN ('alis', 'alis_iade');
CREATE TABLE IF NOT EXISTS st_katman (
    id INTEGER PRIMARY KEY AUTOINCREMENT, urun_id INTEGER NOT NULL REFERENCES st_urunler(id), tarih TEXT NOT NULL,
    kalan INTEGER NOT NULL, deger INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS st_katman_urun ON st_katman(urun_id);
CREATE TABLE IF NOT EXISTS st_satis_katman (
    satis_id INTEGER NOT NULL REFERENCES st_satislar(id), sira INTEGER NOT NULL, katman_id INTEGER NOT NULL, tarih TEXT NOT NULL,
    miktar INTEGER NOT NULL, maliyet INTEGER NOT NULL, iade_miktar INTEGER NOT NULL DEFAULT 0, iade_maliyet INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (satis_id, sira, katman_id));
CREATE TABLE IF NOT EXISTS st_fatura_atla (uuid TEXT NOT NULL, satir INTEGER NOT NULL, PRIMARY KEY (uuid, satir));
CREATE TABLE IF NOT EXISTS st_satislar (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), sube_id INTEGER, no TEXT,
    tarih TEXT NOT NULL, ogrenci_id INTEGER, veli_id INTEGER, alici TEXT, cari_id INTEGER NOT NULL REFERENCES cariler(id),
    toplam INTEGER NOT NULL, kdv INTEGER NOT NULL, maliyet INTEGER NOT NULL DEFAULT 0, odenen INTEGER NOT NULL DEFAULT 0,
    iade INTEGER NOT NULL DEFAULT 0, durum TEXT NOT NULL DEFAULT 'acik', hareket_id INTEGER REFERENCES hareketler(id),
    fatura_no TEXT, teslim_eden TEXT, zaman TEXT, UNIQUE (sirket_id, no));
CREATE TABLE IF NOT EXISTS st_satis_kalem (
    satis_id INTEGER NOT NULL REFERENCES st_satislar(id), sira INTEGER NOT NULL, urun_id INTEGER NOT NULL REFERENCES st_urunler(id),
    miktar INTEGER NOT NULL, fiyat INTEGER NOT NULL, kdv_oran REAL NOT NULL, tutar INTEGER NOT NULL, kdv INTEGER NOT NULL,
    maliyet INTEGER NOT NULL DEFAULT 0, iade_miktar INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (satis_id, sira));
CREATE TABLE IF NOT EXISTS st_odeme (
    satis_id INTEGER NOT NULL REFERENCES st_satislar(id), hareket_id INTEGER NOT NULL REFERENCES hareketler(id), tutar INTEGER NOT NULL,
    PRIMARY KEY (satis_id, hareket_id));
CREATE TABLE IF NOT EXISTS eg_puantaj_kesin (
    sube_id INTEGER NOT NULL, ay TEXT NOT NULL, veri TEXT NOT NULL, zaman TEXT NOT NULL, kullanici TEXT, PRIMARY KEY (sube_id, ay));
CREATE TABLE IF NOT EXISTS eg_maas_gecmis (
    ogretmen_id INTEGER NOT NULL, gecerli TEXT NOT NULL, maas_saat INTEGER NOT NULL, kullanici TEXT, zaman TEXT, PRIMARY KEY (ogretmen_id, gecerli));
CREATE TABLE IF NOT EXISTS eg_nobet_yer (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ad TEXT NOT NULL, saat INTEGER, sira INTEGER NOT NULL DEFAULT 0,
    aktif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS eg_nobet_cizelge (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ad TEXT NOT NULL, baslangic TEXT, durum TEXT NOT NULL DEFAULT 'taslak',
    olusturan TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS eg_nobet (
    cizelge_id INTEGER NOT NULL, gun INTEGER NOT NULL, yer_id INTEGER NOT NULL, ogretmen_id INTEGER NOT NULL,
    PRIMARY KEY (cizelge_id, gun, yer_id, ogretmen_id));
CREATE TABLE IF NOT EXISTS eg_nobet_islem (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, tarih TEXT NOT NULL, yer_id INTEGER NOT NULL, asil_id INTEGER NOT NULL,
    islem TEXT NOT NULL, ikame_id INTEGER, kullanici TEXT, zaman TEXT, UNIQUE (sube_id, tarih, yer_id, asil_id));
CREATE TABLE IF NOT EXISTS kvkk_basvurular (
    id INTEGER PRIMARY KEY AUTOINCREMENT, tarih TEXT NOT NULL, tur TEXT NOT NULL, veli_id INTEGER, durum TEXT NOT NULL DEFAULT 'acik',
    yanit_tarihi TEXT, kayit_eden TEXT, yanitlayan TEXT, zaman TEXT);
CREATE TABLE IF NOT EXISTS st_teslim_imza (
    satis_id INTEGER PRIMARY KEY REFERENCES st_satislar(id), imza BLOB NOT NULL, teslim_alan TEXT, zaman TEXT NOT NULL, kullanici TEXT);
-- Kitap satışı veli onayı (karar 27.11.2026; urun_onay.py) – yapı 40
CREATE TABLE IF NOT EXISTS st_kitap_onay (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), sube_id INTEGER,
    ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id), veli_id INTEGER, donem INTEGER NOT NULL, no TEXT NOT NULL,
    toplam INTEGER NOT NULL, durum TEXT NOT NULL DEFAULT 'bekliyor', hazirlayan TEXT, hazirlama TEXT NOT NULL,
    kaydeden TEXT, onay_zamani TEXT, tarama BLOB, tarama_tur TEXT, iptal_eden TEXT, iptal_zamani TEXT, iptal_nedeni TEXT, UNIQUE (sirket_id, no));
CREATE TABLE IF NOT EXISTS st_kitap_onay_kalem (
    onay_id INTEGER NOT NULL REFERENCES st_kitap_onay(id), sira INTEGER NOT NULL, urun_id INTEGER NOT NULL REFERENCES st_urunler(id),
    adet INTEGER NOT NULL, fiyat INTEGER NOT NULL, kdv_oran REAL NOT NULL DEFAULT 0, tutar INTEGER NOT NULL, PRIMARY KEY (onay_id, sira));
CREATE INDEX IF NOT EXISTS st_kitap_onay_ogrenci ON st_kitap_onay (ogrenci_id, donem, durum);
CREATE TRIGGER IF NOT EXISTS hareket_kapali_ay BEFORE INSERT ON hareketler
WHEN EXISTS (SELECT 1 FROM kapali_aylar WHERE sirket_id = NEW.sirket_id AND ay = substr(NEW.tarih, 1, 7))
BEGIN SELECT RAISE(ABORT, 'DONEM_KAPALI: bu ay kapatıldı'); END;
CREATE TRIGGER IF NOT EXISTS hareket_kapali_ay_iptal BEFORE UPDATE OF iptal ON hareketler
WHEN NEW.iptal <> OLD.iptal AND EXISTS (SELECT 1 FROM kapali_aylar WHERE sirket_id = OLD.sirket_id AND ay = substr(OLD.tarih, 1, 7))
BEGIN SELECT RAISE(ABORT, 'DONEM_KAPALI: bu ay kapatıldı'); END;
"""
ACILIS_TABLOLARI = [
    "CREATE TABLE IF NOT EXISTS acilis_fisleri (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), "
    "tur TEXT NOT NULL, donem INTEGER NOT NULL, tarih TEXT NOT NULL, aciklama TEXT, onceki_id INTEGER, kullanici TEXT, zaman TEXT, "
    "iptal INTEGER NOT NULL DEFAULT 0, iptal_neden TEXT, iptal_eden TEXT, iptal_zaman TEXT, imza TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS acilis_fis_tek ON acilis_fisleri(sirket_id) WHERE tur = 'acilis' AND iptal = 0",
    "CREATE UNIQUE INDEX IF NOT EXISTS devir_fis_tek ON acilis_fisleri(sirket_id, tur, donem) WHERE tur <> 'acilis' AND iptal = 0",
    "CREATE TABLE IF NOT EXISTS acilis_fis_satirlari (fis_id INTEGER NOT NULL REFERENCES acilis_fisleri(id), sira INTEGER NOT NULL, "
    "hesap_kodu TEXT NOT NULL, hesap_adi TEXT, borc INTEGER NOT NULL DEFAULT 0, alacak INTEGER NOT NULL DEFAULT 0, "
    "cari_id INTEGER REFERENCES cariler(id), hesap_id INTEGER REFERENCES hesaplar(id), hareket_id INTEGER REFERENCES hareketler(id), "
    "kaynak TEXT NOT NULL DEFAULT 'elle', aciklama TEXT, eslesme TEXT, PRIMARY KEY (fis_id, sira))",
    "CREATE INDEX IF NOT EXISTS acilis_satir_hareket ON acilis_fis_satirlari(hareket_id)",
    "CREATE TRIGGER IF NOT EXISTS acilis_fis_kapali_ay BEFORE INSERT ON acilis_fisleri "
    "WHEN NEW.tur = 'acilis' AND EXISTS (SELECT 1 FROM kapali_aylar WHERE sirket_id = NEW.sirket_id AND ay = substr(NEW.tarih, 1, 7)) "
    "BEGIN SELECT RAISE(ABORT, 'DONEM_KAPALI: bu ay kapatıldı'); END",
    "CREATE TRIGGER IF NOT EXISTS acilis_fis_kapali_ay_iptal BEFORE UPDATE OF iptal ON acilis_fisleri "
    "WHEN OLD.tur = 'acilis' AND NEW.iptal <> OLD.iptal AND EXISTS (SELECT 1 FROM kapali_aylar WHERE sirket_id = OLD.sirket_id AND ay = substr(OLD.tarih, 1, 7)) "
    "BEGIN SELECT RAISE(ABORT, 'DONEM_KAPALI: bu ay kapatıldı'); END",
]
SEMA += "".join(s + ";\n" for s in ACILIS_TABLOLARI)

DEGISIKLIK_TABLOLARI = [
    "CREATE TABLE IF NOT EXISTS sozlesme_degisiklik (id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id), durum TEXT NOT NULL DEFAULT 'bekliyor', veri TEXT NOT NULL, eski TEXT, "
    "neden TEXT NOT NULL, ozet TEXT, fark INTEGER NOT NULL DEFAULT 0, olusturan TEXT, zaman TEXT, karar_veren TEXT, karar_zaman TEXT, "
    "red_neden TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS sozlesme_degisiklik_tek ON sozlesme_degisiklik(sozlesme_id) WHERE durum = 'bekliyor'",
]
SEMA += "".join(s + ";\n" for s in DEGISIKLIK_TABLOLARI)

YEMEKHANE_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS ym_depolar (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), "
    "sube_id INTEGER, ad TEXT NOT NULL, aktif INTEGER NOT NULL DEFAULT 1, zaman TEXT, kip TEXT NOT NULL DEFAULT 'stok', UNIQUE (sirket_id, ad))",
    "CREATE TABLE IF NOT EXISTS ym_malzemeler (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), "
    "ad TEXT NOT NULL, anahtar TEXT NOT NULL, kategori TEXT NOT NULL DEFAULT 'gida', grup TEXT, birim TEXT NOT NULL DEFAULT 'kg', "
    "asgari INTEGER NOT NULL DEFAULT 0, alerjen TEXT, aktif INTEGER NOT NULL DEFAULT 1, zaman TEXT, UNIQUE (sirket_id, anahtar))",
    "CREATE TABLE IF NOT EXISTS ym_stok (depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), malzeme_id INTEGER NOT NULL REFERENCES ym_malzemeler(id), "
    "miktar INTEGER NOT NULL DEFAULT 0, deger INTEGER NOT NULL DEFAULT 0, son_fiyat INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (depo_id, malzeme_id))",
    "CREATE TABLE IF NOT EXISTS ym_katman (id INTEGER PRIMARY KEY AUTOINCREMENT, depo_id INTEGER NOT NULL, malzeme_id INTEGER NOT NULL, "
    "tarih TEXT NOT NULL, kalan INTEGER NOT NULL, deger INTEGER NOT NULL, gecici INTEGER NOT NULL DEFAULT 0, satir_id INTEGER, hareket_id INTEGER, kesin_tarih TEXT)",
    "CREATE INDEX IF NOT EXISTS ym_katman_malzeme ON ym_katman(depo_id, malzeme_id)",
    "CREATE TABLE IF NOT EXISTS ym_hareket (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL, "
    "malzeme_id INTEGER NOT NULL REFERENCES ym_malzemeler(id), tarih TEXT NOT NULL, tur TEXT NOT NULL, miktar INTEGER NOT NULL, "
    "deger INTEGER NOT NULL DEFAULT 0, gecici INTEGER NOT NULL DEFAULT 0, ogun TEXT, belge_id INTEGER, satir_id INTEGER, ters_id INTEGER, "
    "aciklama TEXT, kullanici TEXT, zaman TEXT, islem_id INTEGER, sayim_id INTEGER)",
    "CREATE INDEX IF NOT EXISTS ym_hareket_malzeme ON ym_hareket(depo_id, malzeme_id)",
    "CREATE TABLE IF NOT EXISTS ym_esleme (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, satici_vkn TEXT NOT NULL, "
    "satir_adi TEXT NOT NULL, malzeme_id INTEGER NOT NULL REFERENCES ym_malzemeler(id), UNIQUE (sirket_id, satici_vkn, satir_adi))",
    "CREATE TABLE IF NOT EXISTS ym_esleme_birim (esleme_id INTEGER NOT NULL REFERENCES ym_esleme(id), birim_kodu TEXT NOT NULL, "
    "carpan INTEGER NOT NULL, PRIMARY KEY (esleme_id, birim_kodu))",
    "CREATE TABLE IF NOT EXISTS ym_irsaliyeler (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), "
    "depo_id INTEGER, satici_vkn TEXT, satici_unvan TEXT, no TEXT, tarih TEXT NOT NULL, kaynak TEXT NOT NULL, uuid TEXT, "
    "durum TEXT NOT NULL DEFAULT 'bekliyor', yerine_id INTEGER, fatura_no TEXT, siparis_no TEXT, dosya TEXT, teslim_tarihi TEXT, "
    "hareket_id INTEGER, aciklama TEXT, kullanici TEXT, zaman TEXT, onaylayan TEXT, onay_zaman TEXT, asil_kaynak TEXT, asil_no TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ym_irsaliye_uuid ON ym_irsaliyeler(uuid) WHERE uuid IS NOT NULL AND uuid <> ''",
    "CREATE TABLE IF NOT EXISTS ym_irsaliye_satir (id INTEGER PRIMARY KEY AUTOINCREMENT, irsaliye_id INTEGER NOT NULL REFERENCES ym_irsaliyeler(id), "
    "sira INTEGER NOT NULL, ad TEXT NOT NULL, satici_kodu TEXT, miktar INTEGER, birim_kodu TEXT, fiyat INTEGER, malzeme_id INTEGER, "
    "carpan INTEGER, teslim INTEGER, giris_fiyat INTEGER, fiyat_kaynak TEXT, aciklama TEXT, fatura_uuid TEXT, fatura_sira INTEGER, fatura_tutar INTEGER, "
    "UNIQUE (irsaliye_id, sira))",
)
SEMA += "".join(s + ";\n" for s in YEMEKHANE_TABLOLARI)

YEMEKHANE_TABLOLARI_56 = (
    "CREATE TABLE IF NOT EXISTS ym_receteler (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), "
    "ad TEXT NOT NULL, anahtar TEXT NOT NULL, tur TEXT NOT NULL DEFAULT 'yemek', aktif INTEGER NOT NULL DEFAULT 1, zaman TEXT, kisilik INTEGER NOT NULL DEFAULT 0, "
    "alerjen TEXT, belirsiz INTEGER NOT NULL DEFAULT 0, recete_kaynak TEXT, recete_onaylayan TEXT, recete_zaman TEXT, UNIQUE (sirket_id, anahtar))",
    "CREATE TABLE IF NOT EXISTS ym_islemler (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), "
    "tarih TEXT NOT NULL, tur TEXT NOT NULL, ogun TEXT, recete_id INTEGER REFERENCES ym_receteler(id), hedef_depo_id INTEGER, neden TEXT, aciklama TEXT, "
    "iptal INTEGER NOT NULL DEFAULT 0, iptal_neden TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE INDEX IF NOT EXISTS ym_islem_gun ON ym_islemler(depo_id, tarih)",
    "CREATE TABLE IF NOT EXISTS ym_cikis_katman (hareket_id INTEGER NOT NULL REFERENCES ym_hareket(id), katman_id INTEGER NOT NULL, miktar INTEGER NOT NULL, "
    "deger INTEGER NOT NULL, gecici INTEGER NOT NULL DEFAULT 0, maliyet INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (hareket_id, katman_id))",
    "CREATE TABLE IF NOT EXISTS ym_kisi (depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), tarih TEXT NOT NULL, ogun TEXT NOT NULL, kisi INTEGER NOT NULL, "
    "kaynak TEXT NOT NULL DEFAULT 'elle', kullanici TEXT, zaman TEXT, PRIMARY KEY (depo_id, tarih, ogun))",
    "CREATE TABLE IF NOT EXISTS ym_sayimlar (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), "
    "tarih TEXT NOT NULL, durum TEXT NOT NULL DEFAULT 'bekliyor', hareket_id INTEGER, aciklama TEXT, kullanici TEXT, zaman TEXT, onaylayan TEXT, onay_zaman TEXT)",
    "CREATE TABLE IF NOT EXISTS ym_sayim_satir (sayim_id INTEGER NOT NULL REFERENCES ym_sayimlar(id), malzeme_id INTEGER NOT NULL REFERENCES ym_malzemeler(id), "
    "sayilan INTEGER NOT NULL, kayitli INTEGER NOT NULL DEFAULT 0, fark INTEGER NOT NULL DEFAULT 0, deger INTEGER, PRIMARY KEY (sayim_id, malzeme_id))",
)
YEMEKHANE_SUTUNLARI_56 = (("ym_hareket", "islem_id", "INTEGER"), ("ym_hareket", "sayim_id", "INTEGER"), ("ym_katman", "hareket_id", "INTEGER"))
SEMA += "".join(s + ";\n" for s in YEMEKHANE_TABLOLARI_56)
YEMEKHANE_TABLOLARI_57 = (
    "CREATE TABLE IF NOT EXISTS ym_irsaliye_gorsel (id INTEGER PRIMARY KEY AUTOINCREMENT, irsaliye_id INTEGER NOT NULL REFERENCES ym_irsaliyeler(id), "
    "sira INTEGER NOT NULL, veri BLOB NOT NULL, zaman TEXT, UNIQUE (irsaliye_id, sira))",
)
YEMEKHANE_SUTUNLARI_57 = (("ym_irsaliyeler", "asil_kaynak", "TEXT"), ("ym_irsaliyeler", "asil_no", "TEXT"))
SEMA += "".join(s + ";\n" for s in YEMEKHANE_TABLOLARI_57)
YEMEKHANE_TABLOLARI_58 = (
    "CREATE TABLE IF NOT EXISTS ym_fatura_bag (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, satir_id INTEGER NOT NULL REFERENCES ym_irsaliye_satir(id), "
    "fatura_uuid TEXT NOT NULL, fatura_sira INTEGER NOT NULL, fatura_no TEXT, fatura_tarih TEXT, fatura_gun TEXT NOT NULL, fatura_miktar INTEGER, fatura_tutar INTEGER, "
    "fatura_fiyat INTEGER, deger INTEGER NOT NULL, eski_deger INTEGER NOT NULL, eski_fiyat INTEGER, eski_kaynak TEXT, kesin_tarih TEXT NOT NULL, "
    "iptal INTEGER NOT NULL DEFAULT 0, iptal_neden TEXT, iptal_eden TEXT, iptal_zaman TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ym_fatura_bag_satir ON ym_fatura_bag(satir_id) WHERE iptal = 0",
    "CREATE INDEX IF NOT EXISTS ym_fatura_bag_fatura ON ym_fatura_bag(fatura_uuid, fatura_sira)",
    "CREATE TABLE IF NOT EXISTS ym_fark_durum (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, tur TEXT NOT NULL, anahtar TEXT NOT NULL, "
    "durum TEXT NOT NULL, aciklama TEXT, kullanici TEXT, zaman TEXT, UNIQUE (sirket_id, tur, anahtar))",
    "CREATE TABLE IF NOT EXISTS ym_ay_fis (sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL, ay TEXT NOT NULL, hareket_id INTEGER NOT NULL, tutar INTEGER NOT NULL, "
    "zaman TEXT, PRIMARY KEY (sirket_id, depo_id, ay))",
)
YEMEKHANE_SUTUNLARI_58 = (("ym_katman", "kesin_tarih", "TEXT"), ("ym_cikis_katman", "gecici", "INTEGER NOT NULL DEFAULT 0"),
                          ("ym_cikis_katman", "maliyet", "INTEGER NOT NULL DEFAULT 0"), ("ym_irsaliye_satir", "fatura_uuid", "TEXT"),
                          ("ym_irsaliye_satir", "fatura_sira", "INTEGER"), ("ym_irsaliye_satir", "fatura_tutar", "INTEGER"))
SEMA += "".join(s + ";\n" for s in YEMEKHANE_TABLOLARI_58)
YEMEKHANE_TABLOLARI_60 = (
    "CREATE TABLE IF NOT EXISTS ym_recete_satir (recete_id INTEGER NOT NULL REFERENCES ym_receteler(id), malzeme_id INTEGER NOT NULL REFERENCES ym_malzemeler(id), "
    "miktar INTEGER NOT NULL, fire INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (recete_id, malzeme_id))",
    "CREATE TABLE IF NOT EXISTS ym_menu (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), "
    "tarih TEXT NOT NULL, bolum TEXT NOT NULL, recete_id INTEGER NOT NULL REFERENCES ym_receteler(id), sira INTEGER NOT NULL DEFAULT 0, kullanici TEXT, zaman TEXT, "
    "UNIQUE (depo_id, tarih, bolum, recete_id))",
    "CREATE INDEX IF NOT EXISTS ym_menu_gun ON ym_menu(depo_id, tarih)",
    "CREATE INDEX IF NOT EXISTS ym_menu_yemek ON ym_menu(recete_id)",
)
YEMEKHANE_SUTUNLARI_60 = (("ym_receteler", "kisilik", "INTEGER NOT NULL DEFAULT 0"), ("ym_receteler", "alerjen", "TEXT"),
                          ("ym_receteler", "belirsiz", "INTEGER NOT NULL DEFAULT 0"), ("ym_receteler", "recete_kaynak", "TEXT"),
                          ("ym_receteler", "recete_onaylayan", "TEXT"), ("ym_receteler", "recete_zaman", "TEXT"))
SEMA += "".join(s + ";\n" for s in YEMEKHANE_TABLOLARI_60)
_YM_KAPALI = "EXISTS (SELECT 1 FROM kapali_aylar WHERE sirket_id = {t}.sirket_id AND ay = substr({t}.tarih, 1, 7))"
_YM_RED = " BEGIN SELECT RAISE(ABORT, 'DONEM_KAPALI: bu ay kapatıldı'); END"
YEMEKHANE_KILITLERI = (
    "CREATE TRIGGER IF NOT EXISTS ym_hareket_kapali_ay BEFORE INSERT ON ym_hareket WHEN " + _YM_KAPALI.format(t="NEW") + _YM_RED,
    "CREATE TRIGGER IF NOT EXISTS ym_hareket_kapali_ay_ters BEFORE UPDATE OF ters_id ON ym_hareket "
    "WHEN NEW.ters_id IS NOT OLD.ters_id AND " + _YM_KAPALI.format(t="OLD") + _YM_RED,
    "CREATE TRIGGER IF NOT EXISTS ym_islem_kapali_ay BEFORE INSERT ON ym_islemler WHEN " + _YM_KAPALI.format(t="NEW") + _YM_RED,
    "CREATE TRIGGER IF NOT EXISTS ym_islem_kapali_ay_iptal BEFORE UPDATE OF iptal ON ym_islemler "
    "WHEN NEW.iptal <> OLD.iptal AND " + _YM_KAPALI.format(t="OLD") + _YM_RED,
    "CREATE TRIGGER IF NOT EXISTS ym_sayim_kapali_ay BEFORE INSERT ON ym_sayimlar WHEN " + _YM_KAPALI.format(t="NEW") + _YM_RED,
    "CREATE TRIGGER IF NOT EXISTS ym_sayim_kapali_ay_onay BEFORE UPDATE OF durum ON ym_sayimlar "
    "WHEN NEW.durum = 'onayli' AND OLD.durum <> 'onayli' AND " + _YM_KAPALI.format(t="OLD") + _YM_RED,
)
SEMA += "".join(s + ";\n" for s in YEMEKHANE_KILITLERI)
YEMEKHANE_TABLOLARI_62 = (
    "CREATE TABLE IF NOT EXISTS ym_porsiyon_belge (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), "
    "tarih TEXT NOT NULL, belge_no TEXT NOT NULL DEFAULT '', firma TEXT, durum TEXT NOT NULL DEFAULT 'gecerli', iptal_neden TEXT, iptal_eden TEXT, iptal_zaman TEXT, "
    "kullanici TEXT, zaman TEXT)",
    "CREATE INDEX IF NOT EXISTS ym_porsiyon_belge_gun ON ym_porsiyon_belge(depo_id, tarih)",
    "CREATE TABLE IF NOT EXISTS ym_porsiyon_satir (belge_id INTEGER NOT NULL REFERENCES ym_porsiyon_belge(id), tur TEXT NOT NULL, porsiyon INTEGER NOT NULL, "
    "PRIMARY KEY (belge_id, tur))",
    "CREATE TABLE IF NOT EXISTS ym_porsiyon_ek (belge_id INTEGER NOT NULL REFERENCES ym_porsiyon_belge(id), sira INTEGER NOT NULL, ad TEXT NOT NULL, "
    "miktar INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (belge_id, sira))",
    "CREATE TABLE IF NOT EXISTS ym_porsiyon_gorsel (id INTEGER PRIMARY KEY AUTOINCREMENT, belge_id INTEGER NOT NULL REFERENCES ym_porsiyon_belge(id), "
    "sira INTEGER NOT NULL, veri BLOB NOT NULL, zaman TEXT)",
    "CREATE TABLE IF NOT EXISTS ym_porsiyon_fatura (fatura_uuid TEXT PRIMARY KEY, sirket_id INTEGER NOT NULL, depo_id INTEGER NOT NULL REFERENCES ym_depolar(id), "
    "ay TEXT NOT NULL, kullanici TEXT, zaman TEXT)",
    "CREATE TABLE IF NOT EXISTS ym_porsiyon_esleme (sirket_id INTEGER NOT NULL, satici_vkn TEXT NOT NULL, anahtar TEXT NOT NULL, tur TEXT NOT NULL, "
    "PRIMARY KEY (sirket_id, satici_vkn, anahtar))",
)
YEMEKHANE_SUTUNLARI_62 = (("ym_depolar", "kip", "TEXT NOT NULL DEFAULT 'stok'"),)
SEMA += "".join(s + ";\n" for s in YEMEKHANE_TABLOLARI_62)
YEMEKHANE_IADE_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS ym_iade_fatura (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, islem_id INTEGER NOT NULL REFERENCES ym_islemler(id), "
    "fatura_uuid TEXT NOT NULL, fatura_no TEXT, fatura_siralar TEXT NOT NULL, fatura_gun TEXT NOT NULL, tutar INTEGER NOT NULL, maliyet INTEGER NOT NULL, "
    "iptal INTEGER NOT NULL DEFAULT 0, "
    "iptal_neden TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ym_iade_fatura_islem ON ym_iade_fatura(islem_id) WHERE iptal = 0",
)
SEMA += "".join(s + ";\n" for s in YEMEKHANE_IADE_TABLOLARI)
PUANTAJ_ARSIV_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS eg_puantaj_kesin_eski (id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ay TEXT NOT NULL, veri TEXT NOT NULL, "
    "zaman TEXT NOT NULL, kullanici TEXT, kaldiran TEXT, kaldirma_zaman TEXT, neden TEXT)",
)
SEMA += "".join(s + ";\n" for s in PUANTAJ_ARSIV_TABLOLARI)

VARSAYILAN_KALEMLER = [
    ("egitim", "Eğitim Ücreti", 10, 0), ("kiyafet", "Kıyafet Ücreti", 10, 1), ("yemek", "Yemek Ücreti", 10, 1),
    ("kahvalti", "Kahvaltı Ücreti", 10, 1), ("takviye", "Takviye Kursu Ücreti", 10, 1), ("yatakhane", "Yatakhane Ücreti", 10, 1),
    ("kitap", "Kitap-Kırtasiye Ücreti (Ders Kitabı Hariç)", 10, 1), ("servis", "Servis Ücreti", 10, 1),
    ("etut", "Etüt Ücreti", 10, 1), ("diploma", "Uluslararası Diploma ve Sertifika Programı Ücreti", 10, 1),
]
MEB_SIRASI = [k for k, *_ in VARSAYILAN_KALEMLER]
EKRAN_SIRASI = ["egitim", "etut", "takviye", "yemek", "kitap", "kiyafet", "servis", "kahvalti", "yatakhane", "diploma"]
VARSAYILAN_AYARLAR = {
    "indirim_siniri": "50",
    "iade_kesinti": "10",
    "iade_gun": "30",
    "oturum_dakika": "480",
    "oturum_bosta_dakika": "15",
    "luca_kasa": "100", "luca_banka": "102", "luca_pos": "108", "luca_cek": "101", "luca_verilen_cek": "103",
    "luca_veli": "120", "luca_tedarikci": "320", "luca_gelir": "600", "luca_kdv": "391", "luca_gider": "770",
    "luca_avans": "340", "luca_alacak_senet": "121", "luca_satis_iade": "610", "luca_diger_gelir": "649",
    "luca_gider|Maaş ve ücret": "335", "luca_gider|Avans": "195", "luca_gider|SGK primi": "361", "luca_gider|Vergi ve stopaj": "360",
    "luca_gider|SGK ve vergi": "361", "luca_gider|Kira": "770", "luca_gider|Fatura dışı masraf": "770",
    "luca_gider|Banka ve POS komisyonu": "780", "luca_gider|Diğer": "770",
    "mahkeme": "",
    "saklama_yil": "",
    "erisim_saklama_yil": "2",
    "riza_amaclari": "",
    "gelir_kipi": "aylik",
    "cari_ilk_donem": "2026",
    "luca_gelecek_ay": "380",
    "luca_indirilecek_kdv": "191",
    "luca_kart_borcu": "309",
    "luca_urun_gelir": "600", "luca_smm": "621", "luca_stok": "153", "luca_sayim_fazla": "397", "luca_sayim_noksan": "197",
    "stok_yontem": "ortalama",
    "stok_kdv": "10",
    "stok_ikaz_gun": "1",
    "luca_stopaj": "360",
    "stopaj_kira": "20",
    "stopaj_smm": "20", "stopaj_gider_pusulasi": "2",
    "gider_belge_gorsel": "1",
    "kademe_basi_siniflar": "1. Sınıf, 5. Sınıf, 9. Sınıf",
    "nakit_siniri": "30000",
    "fatura_siniri": "12000",
    "ogretmen_saklama_yil": "10",
}
HESAP_TURLERI = {"kasa": "Kasa", "banka": "Banka", "pos": "POS (kredi kartı)", "cek": "Çek portföyü",
                 "verilen_cek": "Verilen çekler", "kart_borcu": "Şirket kredi kartı (borç)"}
ARACLAR = {"nakit": "Nakit", "havale": "Havale / EFT", "kart": "Kredi kartı", "kart_taksit": "Kredi kartı (taksitli)",
           "senet": "Senet", "cek": "Çek", "okul_odeme": "Banka okul ödeme sistemi"}


class Yetkisiz(Exception):
    pass


class DiskSifresiz(Yetkisiz):
    pass


VERI_GIRISI = ("kayit_yaz", "tahsilat_yaz", "onay", "muhasebe_yaz", "gider_yaz", "kayit_muhasebe_yaz", "sozlesme_onay", "egitim_yaz", "satis_teslim", "stok_yaz", "yemekhane_yaz", "servis_maliyet")
_DISK_KODLARI = {0: "bu sürücü şifrelenemiyor", 1: "BitLocker açık", 2: "BitLocker kapalı", 3: "şifreleme sürüyor",
                 4: "şifre çözülüyor (BitLocker kapatılıyor)", 5: "BitLocker askıya alınmış", 6: "BitLocker açık",
                 8: "şifreleme etkinleştirilmemiş (koruma anahtarı yok)"}
_disk_onbellek = {"zaman": 0.0, "sonuc": None}


def _disk_kodu():
    import subprocess
    surucu = os.path.splitdrive(str(vt.VERI_KLASORU.resolve()))[0]
    if os.name != "nt" or len(surucu) != 2 or surucu[1] != ":":
        return None
    komut = (f"(New-Object -ComObject Shell.Application).NameSpace('{surucu}').Self."
             "ExtendedProperty('System.Volume.BitLockerProtection')")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", komut], capture_output=True, text=True,
                           timeout=20, creationflags=0x08000000)
        return int(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def ag_yolu_mu(klasor):
    s = str(klasor).strip()
    if s.startswith(("\\\\", "//")):
        return True
    surucu = os.path.splitdrive(s)[0]
    if os.name == "nt" and len(surucu) == 2 and surucu[1] == ":":
        try:
            import ctypes
            return ctypes.windll.kernel32.GetDriveTypeW(surucu + "\\") == 4
        except (AttributeError, OSError):
            return False
    return False


def surucu_durumu(klasor):
    if ag_yolu_mu(klasor):
        return False, "ağ klasörü – yedek yalnız bu bilgisayarın kendi diskine (ya da takılı harici diske) alınır"
    if modul.sinama("KAYIT_DISK_DENETIMI") == "kapali":
        return True, "denetim kapalı"
    surucu = os.path.splitdrive(str(Path(klasor).resolve()))[0]
    if surucu.upper() == os.path.splitdrive(str(vt.VERI_KLASORU.resolve()))[0].upper():
        return disk_durumu()
    import time
    on = _surucu_onbellek.get(surucu.upper())
    if on and time.time() - on[0] < 300:
        return on[1]
    if os.name != "nt" or len(surucu) != 2 or surucu[1] != ":":
        return None, f"{surucu or klasor} – durum öğrenilemedi (ağ klasörü olabilir)"
    import subprocess
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            f"(New-Object -ComObject Shell.Application).NameSpace('{surucu}').Self.ExtendedProperty('System.Volume.BitLockerProtection')"],
                           capture_output=True, text=True, timeout=20, creationflags=0x08000000)
        kod = int(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        kod = None
    sonuc = (None if kod not in _DISK_KODLARI else kod in (1, 3, 5, 6)), f"{surucu} – " + _DISK_KODLARI.get(kod, "durum öğrenilemedi")
    _surucu_onbellek[surucu.upper()] = (time.time(), sonuc)
    return sonuc


_surucu_onbellek = {}


def disk_durumu(yenile=False):
    import time
    if modul.sinama("KAYIT_DISK_DENETIMI") == "kapali":
        return True, "denetim kapalı"
    surucu = os.path.splitdrive(str(vt.VERI_KLASORU.resolve()))[0] or "veri klasörü"
    o = _disk_onbellek
    if yenile or o["sonuc"] is None or time.time() - o["zaman"] > (300 if o["sonuc"][0] else 20):
        kod = _disk_kodu()
        aciklama = f"{surucu} – " + _DISK_KODLARI.get(kod, "durum öğrenilemedi")
        o["sonuc"] = (None if kod is None or kod not in _DISK_KODLARI else kod in (1, 3, 5, 6), aciklama)
        o["zaman"] = time.time()
    return o["sonuc"]


DISK_UYARISI = ("Veli, öğrenci ve çalışan bilgileri bu bilgisayarın diskinde duruyor ve disk şifreli değil ({durum}). Bilgisayar çalınır ya da disk "
                "sökülürse bu bilgiler okunabilir. Bu yüzden disk şifrelenene kadar veri girişi kapalıdır; kayıtlar yalnız görüntülenir.\n\n"
                "Açmak için: Başlat menüsüne “BitLocker” yazın › “BitLocker'ı yönet” › bu sürücü için “BitLocker'ı aç”. Kurtarma "
                "anahtarını güvenli bir yerde saklayın. Şifreleme başladıktan kısa süre sonra program veri girişine kendiliğinden izin verir.")


def erisim_kaydi(con, kullanici, tur, hedef=None, toplu=False):
    con.execute("INSERT INTO erisim (zaman, kullanici, tur, hedef, toplu) VALUES (?, ?, ?, ?, ?)",
                [simdi(), kullanici, str(tur)[:120], None if hedef is None else str(hedef)[:120], 1 if toplu else 0])
    if con.execute("SELECT last_insert_rowid()").fetchone()[0] % 200 == 0:
        erisim_budama(con)
    con.commit()


def erisim_saklama_yili(con):
    try:
        y = float(str(ayar(con, "erisim_saklama_yil", "2")).strip().replace(",", "."))
    except (TypeError, ValueError):
        return 2
    return int(y) if y >= 1 and y == int(y) else 2


def erisim_budama(con):
    simdi_ = datetime.now()
    yil = max(1, erisim_saklama_yili(con))
    try:
        sinir = simdi_.replace(year=simdi_.year - yil)
    except ValueError:
        sinir = simdi_.replace(year=simdi_.year - yil, day=28)
    con.execute("DELETE FROM erisim WHERE zaman < ?", [sinir.isoformat(timespec="seconds")])


SENET_VARSAYILAN = (
    "İşbu bono mukabilinde {gun} {ay} {yil} tarihinde {sirket}'ne yukarıda yazılı yalnız {tutar_yazi} ödeyeceğim. Bu senet nama "
    "yazılıdır, emre değildir. Bedeli {donem} eğitim ve öğretim yılı öğrenim ücreti taksitidir. Uyuşmazlıkta 6502 sayılı Kanun'un "
    "tüketici hakem heyeti ve tüketici mahkemesine ilişkin hükümleri saklıdır.")
ESKI_VARSAYILAN_OZETLER = {"sozlesme": {"70af1cabf1c2929f", "c1f24b228435e34c", "484343c356098ce8", "2b06c8857038bebc",
                                        "e9a79b54740fa964", "91fa2d82476f404f", "7625f7c41c3415ca", "c1ad00ed3ff4a3fc",
                                        "436543171080f68c"},
                           "senet": {"6dfb46b0be4c6d92", "3be6203b228d1156"}}
ESKI_MEB_GENEL_OZETLER = {"0b1ae4e441f8d2c5"}
METIN_TURLERI = {"sozlesme": "Sözleşme metni (genel / özel hususlar, KVKK)", "senet": "Senet (bono) metni"}


def _ilk_metin(tur):
    if tur == "senet":
        return SENET_VARSAYILAN
    ozel = vt.VERI_KLASORU / "sozlesme_metni.txt"
    sablon = Path(__file__).parent / "sablon" / "sozlesme_metni.txt"
    return (ozel if ozel.exists() else sablon).read_text(encoding="utf-8")


def varsayilan_metinleri_guncelle(con):
    sonuc = []
    for tur in METIN_TURLERI:
        r = con.execute("SELECT id, metin FROM metin_surumleri WHERE tur = ? ORDER BY id DESC LIMIT 1", [tur]).fetchone()
        if not r:
            continue
        oz = hashlib.sha256(r["metin"].replace("\r\n", "\n").strip().encode("utf-8")).hexdigest()[:16]
        if oz in ESKI_VARSAYILAN_OZETLER[tur]:
            yeni = _ilk_metin(tur).replace("\r\n", "\n").strip() + "\n"
            con.execute("INSERT INTO metin_surumleri (tur, metin, ozet, yapan, zaman) VALUES (?, ?, ?, 'program', ?)",
                        [tur, yeni, hashlib.sha256(yeni.encode("utf-8")).hexdigest()[:16], simdi()])
            gunluk(con, "program", "Metin şablonu güncellendi (yeni varsayılan)", METIN_TURLERI[tur], str(r["id"]), None)
            sonuc.append(tur)
        elif tur == "sozlesme":
            genel, kalan = sozlesme_bolumleri(r["metin"])
            if kalan.strip() and hashlib.sha256(genel.strip().encode("utf-8")).hexdigest()[:16] in ESKI_MEB_GENEL_OZETLER:
                yeni = meb_genel_hususlar().rstrip("\n") + "\n" + kalan.strip() + "\n"
                con.execute("INSERT INTO metin_surumleri (tur, metin, ozet, yapan, zaman) VALUES (?, ?, ?, 'program', ?)",
                            [tur, yeni, hashlib.sha256(yeni.encode("utf-8")).hexdigest()[:16], simdi()])
                gunluk(con, "program", "Metin şablonu güncellendi (MEB'in yeni genel hususları; özel hususlar aynı)", METIN_TURLERI[tur],
                       str(r["id"]), None)
                sonuc.append(tur)
    con.commit()
    return sonuc


def metin_eski_mi(metin, tur):
    m = (metin or "").lower()
    u = []
    if tur == "senet" and ("emre muharrer" in m or "emrühavale" in m or "muacceliyet" in m):
        u.append("Senet metni “emre yazılı” ya da “müteakip bonoların muacceliyeti” ifadesi içeriyor. Tüketiciye (veliye) düzenletilen "
                 "senet nama yazılı olmalıdır (6502 sayılı Kanun md. 4/5); hukukçunuza danışarak metni güncelleyin.")
    if tur == "sozlesme" and "açıkça rızasının olduğunu" in m:
        u.append("Sözleşme metninde sözleşmeye gömülü genel bir açık rıza maddesi var. Açık rıza sözleşme şartına bağlanamaz; rıza "
                 "programın ürettiği ayrı “Açık Rıza Beyanı” sayfasıyla alınır. Hukukçunuza danışarak maddeyi çıkarın.")
    if "mahkeme" in m and "hakem heyet" not in m:
        u.append(("Senet" if tur == "senet" else "Sözleşme") + " metnindeki yetkili mahkeme şartı tüketiciye karşı geçersizdir (HMK md. 17); "
                 "parasal sınır içinde tüketici hakem heyeti, aşanda arabuluculuk sonrası tüketici mahkemesi yetkilidir ve veli kendi "
                 "yerleşim yerinde de başvurabilir (6502 md. 68, 73, 73/A). Programın yeni varsayılan maddesine bakıp hukukçunuzla güncelleyin.")
    return u


def metin_surumu(con, tur, surum_id=None):
    if surum_id:
        r = con.execute("SELECT id, metin FROM metin_surumleri WHERE id = ? AND tur = ?", [surum_id, tur]).fetchone()
        if r:
            return r["id"], r["metin"]
    r = con.execute("SELECT id, metin FROM metin_surumleri WHERE tur = ? ORDER BY id DESC LIMIT 1", [tur]).fetchone()
    if r:
        return r["id"], r["metin"]
    metin = _ilk_metin(tur)
    con.execute("INSERT INTO metin_surumleri (tur, metin, ozet, yapan, zaman) VALUES (?, ?, ?, 'program', ?)",
                [tur, metin, hashlib.sha256(metin.encode("utf-8")).hexdigest()[:16], simdi()])
    yeni = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.commit()
    return yeni, metin


_OZEL_BASLIK = re.compile(r"^# *ÖZEL HUSUSLAR *$", re.M | re.I)


def sozlesme_bolumleri(metin):
    m = (metin or "").replace("\r\n", "\n")
    r = _OZEL_BASLIK.search(m)
    return (m[:r.start()], m[r.start():]) if r else (m, "")


def meb_genel_hususlar():
    return sozlesme_bolumleri((Path(__file__).parent / "sablon" / "sozlesme_metni.txt").read_text(encoding="utf-8"))[0]


def genel_hususlar_meb_mi(metin):
    return sozlesme_bolumleri(metin)[0].strip() == meb_genel_hususlar().strip()


def metin_kaydet(con, k, tur, metin):
    izin_iste(k, "yonetim_yaz")
    if tur not in METIN_TURLERI:
        raise ValueError("Geçersiz metin türü.")
    metin = (metin or "").replace("\r\n", "\n").strip() + "\n"
    if len(metin.strip()) < 20:
        raise ValueError("Metin boş ya da çok kısa.")
    if tur == "sozlesme" and (not genel_hususlar_meb_mi(metin) or not sozlesme_bolumleri(metin)[1].strip()):
        raise ValueError("Genel hususlar MEB'in standart sözleşme metnidir ve değiştirilemez. Yalnız özel hususları ve KVKK metnini "
                         "düzenleyebilirsiniz (metin “# ÖZEL HUSUSLAR” satırıyla başlamalı).")
    sid, eski = metin_surumu(con, tur)
    if eski.strip() == metin.strip():
        return sid
    con.execute("INSERT INTO metin_surumleri (tur, metin, ozet, yapan, zaman) VALUES (?, ?, ?, ?, ?)",
                [tur, metin, hashlib.sha256(metin.encode("utf-8")).hexdigest()[:16], k["ad"], simdi()])
    yeni = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    gunluk(con, k["ad"], "Metin şablonu değişti", f"{METIN_TURLERI[tur]} · sürüm {yeni}", str(sid), str(yeni))
    con.commit()
    return yeni


def metin_surumleri(con, tur):
    return [dict(r) for r in con.execute("SELECT id, ozet, yapan, zaman, length(metin) AS uzunluk FROM metin_surumleri WHERE tur = ? "
                                         "ORDER BY id DESC", [tur])]


def kdv_orani(con, kalem_id, tarih, varsayilan):
    t = tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih)[:10]
    r = con.execute("SELECT oran FROM kdv_gecmisi WHERE kalem_id = ? AND baslangic <= ? ORDER BY baslangic DESC LIMIT 1",
                    [kalem_id, t]).fetchone()
    return float(r[0]) if r else float(varsayilan or 0)


def kalem_kdv_yaz(con, k, kalem_id, oran, tarih=None, commit=True):
    izin_iste(k, "yonetim_yaz")
    oran = float(oran)
    if not 0 <= oran <= 100:
        raise ValueError("KDV oranı 0 ile 100 arasında olmalı.")
    eski = con.execute("SELECT kdv_oran, ad FROM kalemler WHERE id = ?", [kalem_id]).fetchone()
    if not eski:
        raise ValueError("Kalem bulunamadı.")
    if float(eski["kdv_oran"]) == oran:
        return False
    t = (tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih)[:10]) if tarih else datetime.now().date().isoformat()
    for r in con.execute("SELECT DISTINCT f.ay, sk.kdv_oran FROM fatura_listesi f JOIN sozlesme_kalem sk ON sk.sozlesme_id = f.sozlesme_id AND "
                         "sk.kalem_id = f.kalem_id WHERE f.kalem_id = ? AND f.oran IS NULL", [kalem_id]).fetchall():
        con.execute("UPDATE fatura_listesi SET oran = ? WHERE kalem_id = ? AND ay = ? AND oran IS NULL AND (SELECT sk.kdv_oran FROM sozlesme_kalem sk "
                    "WHERE sk.sozlesme_id = fatura_listesi.sozlesme_id AND sk.kalem_id = fatura_listesi.kalem_id) = ?",
                    [kdv_orani(con, kalem_id, r["ay"] + "-31", r["kdv_oran"]), kalem_id, r["ay"], r["kdv_oran"]])
    con.execute("INSERT INTO kdv_gecmisi (kalem_id, baslangic, oran, yapan, zaman) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(kalem_id, baslangic) DO UPDATE SET oran = excluded.oran, yapan = excluded.yapan, zaman = excluded.zaman",
                [kalem_id, t, oran, k["ad"], simdi()])
    con.execute("UPDATE kalemler SET kdv_oran = ? WHERE id = ?", [oran, kalem_id])
    gunluk(con, k["ad"], "KDV oranı değişti", f"{eski['ad']} · {t} itibarıyla", f"%{float(eski['kdv_oran']):g}", f"%{oran:g}")
    if commit:
        con.commit()
    return True


class DonemKapali(ValueError):
    pass


def _ay(tarih):
    s = tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih or "")
    return s[:7]


class DonemKilidi:

    def __init__(self, con, sirket_id, kendi=None):
        self.con, self.s = con, sirket_id
        self.kendi = {r["ay"]: r["zaman"] or "" for r in kapali_aylar(con, sirket_id)} if kendi is None else kendi
        self.agustoslar = sorted(a for a in self.kendi if a[5:7] == "08")
        self._acilan = None

    def sonraki_agustos(self, ay):
        a = next((a for a in self.agustoslar if a > ay), None)
        if a and self._acilan is None:
            on = f"şirket #{self.s} · "
            self._acilan = {str(h)[len(on):] for h, in self.con.execute("SELECT DISTINCT hedef FROM gunluk WHERE islem = 'Ay kilidi açıldı' AND hedef LIKE ?", [on + "%"])}
        return a if a and ay not in self._acilan else None

    def kapali(self, ay):
        return ay in self.kendi or self.sonraki_agustos(ay) is not None

    def zaman(self, ay):
        if ay in self.kendi:
            return self.kendi[ay]
        a = self.sonraki_agustos(ay)
        return self.kendi[a] if a else None


def ay_kapali_mi(con, sirket_id, tarih):
    return DonemKilidi(con, sirket_id).kapali(_ay(tarih))


def donem_denetle(con, sirket_id, tarih, ne="Bu işlem"):
    if sirket_id is not None and ay_kapali_mi(con, sirket_id, tarih):
        a = _ay(tarih)
        if a not in DonemKilidi(con, sirket_id).kendi:
            raise DonemKapali(f"{ne} {a[5:7]}/{a[:4]} ayına düşüyor; bu ay hiç kapatılmadı ama ondan sonraki Ağustos kapandığı (yıllık devir yazıldığı) için "
                              "kapalı sayılır. Tarihi açık bir aya alın.")
        raise DonemKapali(f"{ne} {a[5:7]}/{a[:4]} ayına düşüyor; bu ay kapatıldı (ay kapanışı). Tarihi açık bir aya alın ya da "
                          "yöneticiden ayın kilidini açmasını isteyin.")


def kapali_kod_notu(con, sirket_id=None, onay=False):
    aylar = [r["ay"] for r in kapali_aylar(con, sirket_id)]
    if not aylar:
        return ""
    aylar = sorted(set(aylar), reverse=True)
    if not onay:
        raise ValueError(KAPALI_KOD_UYARISI.format(aylar=", ".join(a[5:7] + "/" + a[:4] for a in aylar[:4]) + (" …" if len(aylar) > 4 else ""))
                         + " Kaydetmek için uyarıyı onaylayın.")
    return f" · yalnız açık aylardan itibaren geçerli, uyarı onaylandı ({len(aylar)} kapalı ay)"


KAPALI_KOD_UYARISI = ("Kapalı aylar var ({aylar}). Bu ayların fişleri, mizanı ve Luca dosyası kapandığı günkü kodla kalır; yazdığınız kod yalnız açık "
                      "aylardan itibaren geçerlidir. Kapalı ve açık ayları birlikte gösteren mizanda iki kod ayrı satırda görünür.")


def kapali_aylar(con, sirket_id=None):
    k, d = "", []
    if sirket_id:
        k, d = " WHERE sirket_id = ?", [sirket_id]
    return [dict(r) for r in con.execute(f"SELECT sirket_id, ay, kapatan, zaman FROM kapali_aylar{k} ORDER BY ay DESC", d)]


class Catisma(Exception):
    pass


def yol():
    return vt.VERI_KLASORU / DB_ADI


def kimlik_maskele(metin):
    return vt.kimlik_no_maskele(metin, vt.KIMLIK_YILDIZ)


def simdi():
    return datetime.now().isoformat(timespec="seconds")


def _gunluk_ozeti(onceki, *alanlar):
    metin = "\x1f".join(["" if a is None else str(a) for a in (onceki, *alanlar)])
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def cari_kodu(con, sirket_id, ana):
    ana = str(ana or "").strip()
    if not ana:
        return None
    if ana == veli_kebiri(con):
        return yeni_cari_donem_kodu(con, sirket_id, donem_bugun())
    en = 0
    for (kod,) in con.execute("SELECT luca_kod FROM cariler WHERE sirket_id = ? AND luca_kod LIKE ?", [sirket_id, ana + ".%"]):
        kalan = str(kod)[len(ana) + 1:]
        if kalan.isdigit():
            en = max(en, int(kalan))
    return f"{ana}.{en + 1:02d}"


def cari_kodlarini_ata(con):
    varsayilan = {"veli": "luca_veli", "musteri": "luca_veli", "tedarikci": "luca_tedarikci", "personel": "luca_gider|Avans"}
    n = 0
    for c in con.execute("SELECT id, sirket_id, tur, luca_kod FROM cariler ORDER BY id").fetchall():
        kod = str(c["luca_kod"] or "").strip()
        if kod and "." in kod:
            continue
        ana = kod or ayar(con, varsayilan.get(c["tur"], "luca_tedarikci")) or VARSAYILAN_AYARLAR.get(varsayilan.get(c["tur"], "luca_tedarikci"))
        yeni = cari_kodu(con, c["sirket_id"], ana)
        if yeni:
            con.execute("UPDATE cariler SET luca_kod = ? WHERE id = ?", [yeni, c["id"]])
            n += 1
    return n


VELI_CARI_TURLERI = ("veli", "musteri")


def veli_kebiri(con):
    return str(ayar(con, "luca_veli") or VARSAYILAN_AYARLAR["luca_veli"]).strip() or "120"


def _ilk_donem(con):
    try:
        return int(float(str(ayar(con, "cari_ilk_donem") or VARSAYILAN_AYARLAR["cari_ilk_donem"]).strip()))
    except ValueError:
        return int(VARSAYILAN_AYARLAR["cari_ilk_donem"])


def donem_ara_kodu(con, donem, kebir=None):
    n = int(donem) - _ilk_donem(con) + 1
    if n < 1:
        n = 99 + n
    return f"{kebir or veli_kebiri(con)}.{max(n, 1):02d}"


def yeni_cari_donem_kodu(con, sirket_id, donem):
    ara = donem_ara_kodu(con, donem)
    en = 0
    for (kod,) in con.execute("SELECT luca_kod FROM cari_donem_kodlari WHERE sirket_id = ? AND luca_kod LIKE ? UNION ALL "
                              "SELECT luca_kod FROM cariler WHERE sirket_id = ? AND luca_kod LIKE ?",
                              [sirket_id, ara + ".%", sirket_id, ara + ".%"]):
        kalan = str(kod)[len(ara) + 1:]
        if kalan.isdigit():
            en = max(en, int(kalan))
    return f"{ara}.{en + 1:02d}"


def _gorunen_kodu_yaz(con, cari_id):
    r = con.execute("SELECT luca_kod FROM cari_donem_kodlari WHERE cari_id = ? ORDER BY donem DESC LIMIT 1", [cari_id]).fetchone()
    if r:
        con.execute("UPDATE cariler SET luca_kod = ? WHERE id = ? AND COALESCE(luca_kod, '') <> ?", [r[0], cari_id, r[0]])


def cari_donem_ac(con, cari_id, donem):
    c = con.execute("SELECT id, sirket_id, tur, luca_kod FROM cariler WHERE id = ?", [cari_id]).fetchone()
    if not c:
        return None
    if c["tur"] not in VELI_CARI_TURLERI or donem is None:
        return c["luca_kod"]
    donem = int(donem)
    r = con.execute("SELECT luca_kod FROM cari_donem_kodlari WHERE cari_id = ? AND donem = ?", [cari_id, donem]).fetchone()
    if r:
        return r[0]
    ara, kod = donem_ara_kodu(con, donem), str(c["luca_kod"] or "")
    kendi = (kod.startswith(ara + ".") and kod[len(ara) + 1:].isdigit()
             and not con.execute("SELECT 1 FROM cari_donem_kodlari WHERE sirket_id = ? AND luca_kod = ?", [c["sirket_id"], kod]).fetchone()
             and not con.execute("SELECT 1 FROM cariler WHERE sirket_id = ? AND luca_kod = ? AND id <> ?", [c["sirket_id"], kod, cari_id]).fetchone())
    if not kendi:
        kod = yeni_cari_donem_kodu(con, c["sirket_id"], donem)
    con.execute("INSERT INTO cari_donem_kodlari (cari_id, donem, sirket_id, luca_kod, zaman) VALUES (?, ?, ?, ?, ?)",
                [cari_id, donem, c["sirket_id"], kod, simdi()])
    _gorunen_kodu_yaz(con, cari_id)
    return kod


def hareket_donemi(con, sozlesme_id=None, tarih=None, iptal_id=None):
    if sozlesme_id:
        r = con.execute("SELECT donem FROM sozlesmeler WHERE id = ?", [sozlesme_id]).fetchone()
        if r and r[0]:
            return int(r[0])
    if iptal_id:
        o = con.execute("SELECT sozlesme_id, tarih, iptal_id FROM hareketler WHERE id = ?", [iptal_id]).fetchone()
        if o:
            return hareket_donemi(con, o["sozlesme_id"], o["tarih"], o["iptal_id"] if o["iptal_id"] != iptal_id else None)
    try:
        return donem_bugun(date.fromisoformat(str(tarih)[:10]))
    except (TypeError, ValueError):
        return donem_bugun()


class CariKodlari:

    def __init__(self, con):
        self.con = con
        self.cari = {r["id"]: r for r in con.execute("SELECT id, tur, ad, luca_kod FROM cariler")}
        self.kod, self.donemler = {}, {}
        for r in con.execute("SELECT cari_id, donem, luca_kod FROM cari_donem_kodlari ORDER BY donem"):
            self.kod[(r[0], r[1])] = r[2]
            self.donemler.setdefault(r[0], []).append(r[1])
        self._soz, self._har = {}, {}

    def _sozlesme_donemi(self, sid):
        if sid not in self._soz:
            r = self.con.execute("SELECT donem FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
            self._soz[sid] = int(r[0]) if r and r[0] else None
        return self._soz[sid]

    def donem(self, h, _derinlik=0):
        if h["sozlesme_id"]:
            d = self._sozlesme_donemi(h["sozlesme_id"])
            if d:
                return d
        if "iptal_id" in h.keys() and h["iptal_id"] and _derinlik < 5:
            if h["iptal_id"] not in self._har:
                self._har[h["iptal_id"]] = self.con.execute("SELECT id, sozlesme_id, tarih, iptal_id FROM hareketler WHERE id = ?",
                                                            [h["iptal_id"]]).fetchone()
            o = self._har[h["iptal_id"]]
            if o:
                return self.donem(o, _derinlik + 1)
        try:
            return donem_bugun(date.fromisoformat(str(h["tarih"])[:10]))
        except (TypeError, ValueError):
            return donem_bugun()

    def veli_mi(self, cari_id):
        c = self.cari.get(cari_id)
        return bool(c) and c["tur"] in VELI_CARI_TURLERI

    def kodlar(self, cari_id):
        c = self.cari.get(cari_id)
        return {k for (ci, _), k in self.kod.items() if ci == cari_id} | ({c["luca_kod"]} if c and c["luca_kod"] else set())

    def bul(self, cari_id, donem):
        c = self.cari.get(cari_id)
        if not c:
            return None
        if c["tur"] in VELI_CARI_TURLERI and donem is not None:
            k = self.kod.get((cari_id, int(donem)))
            if k:
                return k
            ds = self.donemler.get(cari_id) or []
            once = [d for d in ds if d <= int(donem)]
            if once or ds:
                return self.kod[(cari_id, (once or ds)[-1 if once else 0])]
        return c["luca_kod"]

    def hareket_kodu(self, h):
        return self.bul(h["cari_id"], self.donem(h)) if h["cari_id"] else None


def cari_kod_esleme_yaz(con, sirket_id, cari_id, donem, eski, yeni, kaynak, kullanici=None):
    luca = 0
    if eski:
        q = ("SELECT COUNT(*) FROM aktarilan_fis f JOIN hareketler h ON h.id = f.hareket_id WHERE h.cari_id = ? AND f.hesap_kodu = ?")
        luca = con.execute(q, [cari_id, eski]).fetchone()[0]
    con.execute("INSERT INTO cari_kod_eslemeleri (sirket_id, cari_id, donem, eski_kod, yeni_kod, luca_satir, kaynak, kullanici, zaman) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [sirket_id, cari_id, donem, eski or "", yeni, luca, kaynak, kullanici, simdi()])


def _goc_39_veli_donem_hesaplari(con):
    for s in (
        "CREATE TABLE IF NOT EXISTS cari_donem_kodlari (cari_id INTEGER NOT NULL REFERENCES cariler(id), donem INTEGER NOT NULL, "
        "sirket_id INTEGER NOT NULL, luca_kod TEXT NOT NULL, zaman TEXT, PRIMARY KEY (cari_id, donem))",
        "CREATE UNIQUE INDEX IF NOT EXISTS cari_donem_kod_tek ON cari_donem_kodlari(sirket_id, luca_kod)",
        "CREATE TABLE IF NOT EXISTS cari_kod_eslemeleri (id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL, "
        "cari_id INTEGER NOT NULL, donem INTEGER, eski_kod TEXT, yeni_kod TEXT NOT NULL, luca_satir INTEGER NOT NULL DEFAULT 0, "
        "kaynak TEXT NOT NULL, kullanici TEXT, zaman TEXT)"):
        con.execute(s)
    kebir = veli_kebiri(con)
    kaynak = "Yapı yükseltmesi 39 (dönemli veli hesapları)"
    islenmis = {r[0] for r in con.execute("SELECT DISTINCT cari_id FROM cari_donem_kodlari")}
    caris = [c for c in con.execute("SELECT id, sirket_id, tur, luca_kod, veli_id FROM cariler WHERE tur IN ('veli', 'musteri') ORDER BY id")
             if c["id"] not in islenmis]
    bulucu = CariKodlari(con)
    ciftler, har_donem = [], {}
    for c in caris:
        donemler = set()
        for h in con.execute("SELECT id, sozlesme_id, tarih, iptal_id FROM hareketler WHERE cari_id = ?", [c["id"]]).fetchall():
            d = bulucu.donem(h)
            har_donem[h["id"]] = (c["id"], d)
            donemler.add(d)
        if c["veli_id"]:
            donemler |= {int(r[0]) for r in con.execute(
                "SELECT DISTINCT s.donem FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.veli_id = ? AND su.sirket_id = ? "
                "AND s.durum IN ('onayli', 'ayrildi')", [c["veli_id"], c["sirket_id"]])}
        if not donemler:
            donemler = {donem_bugun()}
        eski = str(c["luca_kod"] or "")
        anahtar = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in (eski or "~").split("."))
        for d in donemler:
            ciftler.append((d, anahtar, c))
    yeni_kod = {}
    for d, _, c in sorted(ciftler, key=lambda x: (x[2]["sirket_id"], x[0], x[1], x[2]["id"])):
        kod = yeni_cari_donem_kodu(con, c["sirket_id"], d)
        con.execute("INSERT INTO cari_donem_kodlari (cari_id, donem, sirket_id, luca_kod, zaman) VALUES (?, ?, ?, ?, ?)",
                    [c["id"], d, c["sirket_id"], kod, simdi()])
        yeni_kod[(c["id"], d)] = kod
    eski_kod = {c["id"]: (str(c["luca_kod"] or "").strip() or kebir) for c in caris}
    for hid, (cid, d) in har_donem.items():
        for tablo in ("aktarilan_fis", "hareket_fis"):
            con.execute(f"UPDATE {tablo} SET hesap_kodu = ? WHERE hareket_id = ? AND hesap_kodu = ?", [yeni_kod[(cid, d)], hid, eski_kod[cid]])
    for c in caris:
        for (cid, d), kod in sorted(yeni_kod.items()):
            if cid != c["id"]:
                continue
            luca = con.execute("SELECT COUNT(*) FROM aktarilan_fis f JOIN hareketler h ON h.id = f.hareket_id WHERE h.cari_id = ? "
                               "AND h.aktarim_id IS NOT NULL AND f.hesap_kodu = ?", [cid, kod]).fetchone()[0]
            con.execute("INSERT INTO cari_kod_eslemeleri (sirket_id, cari_id, donem, eski_kod, yeni_kod, luca_satir, kaynak, zaman) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [c["sirket_id"], cid, d, c["luca_kod"] or "", kod, luca, kaynak, simdi()])
        _gorunen_kodu_yaz(con, c["id"])


def _yukselt(con):
    sutunlar = lambda t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
    for tablo, sutun, tanim in YENI_SUTUNLAR:
        if sutun not in sutunlar(tablo):
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tanim}")
    if con.execute("SELECT 1 FROM gunluk WHERE ozet IS NULL LIMIT 1").fetchone():
        p = ""
        for r in con.execute("SELECT id, zaman, kullanici, islem, hedef, onceki, yeni, ozet FROM gunluk ORDER BY id").fetchall():
            if r["ozet"] is None:
                oz = _gunluk_ozeti(p, r["zaman"], r["kullanici"], r["islem"], r["hedef"], r["onceki"], r["yeni"])
                con.execute("UPDATE gunluk SET onceki_ozet = ?, ozet = ? WHERE id = ?", [p, oz, r["id"]])
                p = oz
            else:
                p = r["ozet"]


YENI_SUTUNLAR = [("gunluk", "anonim", "TEXT"),
                 ("st_esleme", "carpan", "INTEGER"),
                 ("st_esleme", "birim", "TEXT"),
                 ("eg_siniflar", "cinsiyet", "TEXT"),
                 ("eg_ogretmenler", "cinsiyet", "TEXT"),
                 ("eg_siniflar", "zil_id", "INTEGER"),
                 ("eg_atamalar", "gunde_cok", "INTEGER NOT NULL DEFAULT 0"),
                 ("gider_belgeleri", "vade", "TEXT"),
                 ("hareketler", "fis_yerinde", "INTEGER"),
                 ("hareketler", "fatura_tarihi", "TEXT"),
                 ("gunluk", "onceki_ozet", "TEXT"), ("gunluk", "ozet", "TEXT"), ("taksitler", "senet_durum", "TEXT"),
                 ("taksitler", "senet_not", "TEXT"), ("subeler", "birim", "TEXT"),
                 ("taksitler", "senet_iade", "TEXT"), ("taksitler", "senet_iade_eden", "TEXT"),
                 ("sozlesmeler", "ayrilis_teslim", "TEXT"),
                 ("sozlesmeler", "ayrilis_oran", "REAL"),
                 ("sozlesmeler", "burs_kurali", "TEXT"),
                 ("sozlesmeler", "burs_uygulanan", "REAL"), ("sozlesmeler", "burs_dusen", "TEXT"),
                 ("sozlesmeler", "tur_bekliyor", "TEXT"),
                 ("indirim_kalemleri", "cesit", "TEXT"),
                 ("sozlesmeler", "metin_surum", "INTEGER"), ("sozlesmeler", "senet_surum", "INTEGER"),
                 ("sozlesmeler", "red_neden", "TEXT"), ("sozlesmeler", "reddeden", "TEXT"), ("sozlesmeler", "red_zaman", "TEXT"),
                 ("kullanicilar", "subeler", "TEXT"), ("hareketler", "senet_tutar", "INTEGER NOT NULL DEFAULT 0"),
                 ("hareketler", "senet_borc", "INTEGER"),
                 ("hareketler", "iade_satiri", "INTEGER"),
                 ("hareketler", "ayrilis_dagilim", "TEXT"),
                 ("hareketler", "avans_tutar", "INTEGER"),
                 ("hareketler", "gecmis_onay", "TEXT"),
                 ("hareketler", "cari_kod_sabit", "TEXT"),
                 ("hareketler", "cari_ad_sabit", "TEXT"),
                 ("fatura_listesi", "oran", "REAL"),
                 ("hareketler", "fis_gunu", "TEXT"), ("hareketler", "avans", "INTEGER"),
                 ("kapali_aylar", "senet_avans", "INTEGER"),
                 ("kapali_aylar", "gider_payi", "TEXT"),
                 ("kapali_aylar", "tahakkuk", "INTEGER"),
                 ("aktarimlar", "dosya", "BLOB"), ("aktarimlar", "dosya_adi", "TEXT"), ("aktarimlar", "geri_alindi", "TEXT"),
                 ("aktarimlar", "geri_alan", "TEXT"), ("aktarimlar", "geri_neden", "TEXT"),
                 ("imha_tutanaklari", "kisiler", "TEXT"), ("gorusmeler", "aydinlatma", "INTEGER NOT NULL DEFAULT 0"),
                 ("hareketler", "kdv_oran", "REAL"), ("gider_belgeleri", "stopaj", "INTEGER NOT NULL DEFAULT 0"),
                 ("gider_belgeleri", "stopaj_oran", "REAL"),
                 ("st_satis_kalem", "iade_kdv", "INTEGER NOT NULL DEFAULT 0"), ("st_satis_kalem", "iade_maliyet", "INTEGER NOT NULL DEFAULT 0"),
                 ("veliler", "fatura_unvan", "TEXT"), ("veliler", "fatura_vkn", "TEXT"), ("veliler", "fatura_vd", "TEXT"),
                 ("veliler", "fatura_adres", "TEXT"),
                 ("cariler", "vergi_dairesi", "TEXT"), ("cariler", "adres", "TEXT"), ("cariler", "telefon", "TEXT"),
                 ("cariler", "eposta", "TEXT"), ("cariler", "yetkili", "TEXT"), ("cariler", "iban", "TEXT"),
                 ("acilis_fis_satirlari", "eslesme", "TEXT"), ("acilis_fisleri", "imza", "TEXT"),
                 ("sozlesmeler", "ilan_dokum", "TEXT"),
                 ("sozlesmeler", "imza_dokum", "TEXT"),
                 ("sozlesmeler", "neden_vardi", "INTEGER"),
                 ("rizalar", "gecersiz", "TEXT"),
                 ("gider_belgeleri", "duzeltilen_id", "INTEGER"),
                 ("ym_irsaliyeler", "foto_onaylayan", "TEXT"), ("ym_irsaliyeler", "foto_onay_zaman", "TEXT"),
                 ("gider_belge_kalemleri", "evrak_no", "TEXT"), ("gider_belge_kalemleri", "evrak_tarihi", "TEXT"),
                 ("gider_belge_kalemleri", "evrak_tur", "TEXT"), ("gider_belge_fis", "evrak_no", "TEXT"), ("gider_belge_fis", "evrak_tarihi", "TEXT"),
                 ("gider_belge_fis", "evrak_tur", "TEXT"), ("gider_belgeleri", "ek_alacak", "TEXT"),
                 ("gider_belgeleri", "pusula_turu", "TEXT"),
                 ("kr_krediler", "ertelenmis", "TEXT"), ("kr_krediler", "ertelenmis_hesabi", "TEXT"), ("kr_taksitler", "fatura_uuid", "TEXT"),
                 ("kr_taksitler", "fatura_no", "TEXT"), ("kr_taksitler", "fatura_hesap", "TEXT"), ("kr_taksitler", "fatura_birim", "TEXT"),
                 ("kr_taksitler", "mahsup_id", "INTEGER"),
                 ("ay_kapanis_izi", "gecen", "TEXT")]


KAYIT_TABAN = 38
import goc
import modul
def _goc_40_kitap_onay(con):
    import urun_onay
    urun_onay.tablo_kur(con)


def _goc_41_acilis_fisleri(con):
    for s in ACILIS_TABLOLARI:
        con.execute(s)


def _no_sirket_basina_tekil(con, tablo, eski_parca, yeni_parca):
    r = con.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", [tablo]).fetchone()
    if not r or eski_parca not in r[0]:
        return None
    yeni_sql = r[0].replace(eski_parca, yeni_parca, 1).rstrip()
    if not yeni_sql.endswith(")"):
        raise RuntimeError(f"{tablo} tablosunun tanımı beklenen biçimde değil.")
    yeni_sql = yeni_sql[:-1].rstrip() + ", UNIQUE (sirket_id, no))"
    ekler = [x[0] for x in con.execute("SELECT sql FROM sqlite_master WHERE type IN ('index', 'trigger') AND tbl_name = ? AND sql IS NOT NULL", [tablo])]
    sutunlar = ", ".join(x[1] for x in con.execute(f"PRAGMA table_info({tablo})"))
    adet = con.execute(f"SELECT COUNT(*) FROM {tablo}").fetchone()[0]
    sayac = con.execute("SELECT seq FROM sqlite_sequence WHERE name = ?", [tablo]).fetchone()
    cift = con.execute(f"SELECT sirket_id, no, COUNT(*) FROM {tablo} WHERE no IS NOT NULL GROUP BY 1, 2 HAVING COUNT(*) > 1").fetchone()
    if cift:
        raise RuntimeError(f"{tablo}: aynı şirkette aynı numara iki kez var ({cift[1]}).")
    con.execute("PRAGMA defer_foreign_keys = ON")
    con.execute(f"DROP TABLE IF EXISTS temp.{tablo}_tasima")
    con.execute(f"CREATE TEMP TABLE {tablo}_tasima AS SELECT {sutunlar} FROM {tablo}")
    con.execute(f"DROP TABLE {tablo}")
    con.execute(yeni_sql)
    con.execute(f"INSERT INTO {tablo} ({sutunlar}) SELECT {sutunlar} FROM temp.{tablo}_tasima ORDER BY id")
    con.execute(f"DROP TABLE temp.{tablo}_tasima")
    for s in ekler:
        con.execute(s)
    if sayac:
        con.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) WHERE name = ?", [sayac[0], tablo])
    if con.execute(f"SELECT COUNT(*) FROM {tablo}").fetchone()[0] != adet:
        raise RuntimeError(f"{tablo}: taşınan satır sayısı tutmuyor.")
    return adet


def _goc_42_no_sirket_basina(con):
    _no_sirket_basina_tekil(con, "st_satislar", "no TEXT UNIQUE", "no TEXT")
    _no_sirket_basina_tekil(con, "st_kitap_onay", "no TEXT UNIQUE NOT NULL", "no TEXT NOT NULL")
    for bagli in ("st_satis_kalem", "st_odeme", "st_teslim_imza", "st_kitap_onay_kalem"):
        if con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [bagli]).fetchone():
            bozuk = [x for x in con.execute(f"PRAGMA foreign_key_check({bagli})").fetchall() if x[2] in ("st_satislar", "st_kitap_onay")]
            if bozuk:
                raise RuntimeError(f"{bagli} tablosunda bağlı olduğu kaydı bulunmayan {len(bozuk)} satır var.")


def _goc_43_sozlesme_degisiklik(con):
    for s in DEGISIKLIK_TABLOLARI:
        con.execute(s)


ZIL_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS eg_zil_cizelge (id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ad TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS eg_zil_ek (cizelge_id INTEGER NOT NULL, saat INTEGER NOT NULL, baslangic TEXT NOT NULL, bitis TEXT NOT NULL, "
    "PRIMARY KEY (cizelge_id, saat))")


def _goc_44_zil_cizelgeleri(con):
    for s in ZIL_TABLOLARI:
        con.execute(s)
    if "zil_id" not in {r[1] for r in con.execute("PRAGMA table_info(eg_siniflar)")}:
        con.execute("ALTER TABLE eg_siniflar ADD COLUMN zil_id INTEGER")


def _goc_45_yemekhane(con):
    for s in YEMEKHANE_TABLOLARI:
        con.execute(s)


def _goc_46_yemekhane_cikis(con):
    for s in YEMEKHANE_TABLOLARI_56:
        con.execute(s)
    for tablo, sutun, tur in YEMEKHANE_SUTUNLARI_56:
        if sutun not in {r[1] for r in con.execute(f"PRAGMA table_info({tablo})")}:
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tur}")
    con.execute("UPDATE ym_katman SET hareket_id = (SELECT h.id FROM ym_hareket h WHERE h.satir_id = ym_katman.satir_id AND h.depo_id = ym_katman.depo_id "
                "AND h.malzeme_id = ym_katman.malzeme_id AND h.miktar > 0 ORDER BY h.id LIMIT 1) WHERE hareket_id IS NULL AND satir_id IS NOT NULL")


def _goc_47_yemekhane_kagit(con):
    for s in YEMEKHANE_TABLOLARI_57:
        con.execute(s)
    for tablo, sutun, tur in YEMEKHANE_SUTUNLARI_57:
        if sutun not in {r[1] for r in con.execute(f"PRAGMA table_info({tablo})")}:
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tur}")


def _goc_48_yemekhane_fatura(con):
    sutunlar = lambda t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
    yeni_maliyet = "maliyet" not in sutunlar("ym_cikis_katman")
    for s in YEMEKHANE_TABLOLARI_58:
        con.execute(s)
    for tablo, sutun, tur in YEMEKHANE_SUTUNLARI_58:
        if sutun not in sutunlar(tablo):
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tur}")
    if not yeni_maliyet:
        return
    con.execute("UPDATE ym_cikis_katman SET gecici = COALESCE((SELECT k.gecici FROM ym_katman k WHERE k.id = ym_cikis_katman.katman_id), 0)")
    for hid, deger in con.execute("SELECT DISTINCT c.hareket_id, h.deger FROM ym_cikis_katman c JOIN ym_hareket h ON h.id = c.hareket_id").fetchall():
        paylar = con.execute("SELECT katman_id, miktar, deger FROM ym_cikis_katman WHERE hareket_id = ? ORDER BY katman_id", [hid]).fetchall()
        agirlik = [p[2] for p in paylar] if sum(p[2] for p in paylar) > 0 else [p[1] for p in paylar]
        toplam, t, kum, verilen = abs(int(deger or 0)), sum(agirlik), 0, 0
        for p, a in zip(paylar, agirlik):
            kum += a
            hedef = toplam if kum == t else ((toplam * kum * 2 + t) // (2 * t) if t else 0)
            con.execute("UPDATE ym_cikis_katman SET maliyet = ? WHERE hareket_id = ? AND katman_id = ?", [hedef - verilen, hid, p[0]])
            verilen = hedef


def _goc_49_yemekhane_recete(con):
    sutunlar = lambda t: {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
    for s in YEMEKHANE_TABLOLARI_60:
        con.execute(s)
    for tablo, sutun, tur in YEMEKHANE_SUTUNLARI_60:
        if sutun not in sutunlar(tablo):
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tur}")


def _goc_50_yemekhane_hazir_yemek(con):
    for s in YEMEKHANE_TABLOLARI_62:
        con.execute(s)
    for tablo, sutun, tur in YEMEKHANE_SUTUNLARI_62:
        if sutun not in {r[1] for r in con.execute(f"PRAGMA table_info({tablo})")}:
            con.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun} {tur}")


def _goc_51_mutabakat_hesap_basina(con):
    r = con.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'mutabakat'").fetchone()
    eski_parca, yeni_parca = "hareket_id INTEGER NOT NULL UNIQUE REFERENCES", "hareket_id INTEGER NOT NULL REFERENCES"
    if not r or eski_parca not in r[0]:
        tekil = [[x[2] for x in con.execute(f"PRAGMA index_info('{d[1]}')")] for d in con.execute("PRAGMA index_list('mutabakat')") if d[2]] if r else []
        if ["hareket_id"] in tekil:
            raise RuntimeError("mutabakat tablosunun tanımı beklenen biçimde değil.")
        return None
    yeni_sql = r[0].replace(eski_parca, yeni_parca, 1).rstrip()
    if not yeni_sql.endswith(")"):
        raise RuntimeError("mutabakat tablosunun tanımı beklenen biçimde değil.")
    yeni_sql = yeni_sql[:-1].rstrip() + ", UNIQUE (hareket_id, hesap_id))"
    ekler = [x[0] for x in con.execute("SELECT sql FROM sqlite_master WHERE type IN ('index', 'trigger') AND tbl_name = 'mutabakat' AND sql IS NOT NULL")]
    sutunlar = ", ".join(x[1] for x in con.execute("PRAGMA table_info(mutabakat)"))
    once = [tuple(x) for x in con.execute(f"SELECT {sutunlar} FROM mutabakat ORDER BY rowid")]
    con.execute("DROP TABLE IF EXISTS temp.mutabakat_tasima")
    con.execute(f"CREATE TEMP TABLE mutabakat_tasima AS SELECT {sutunlar} FROM mutabakat ORDER BY rowid")
    con.execute("DROP TABLE mutabakat")
    con.execute(yeni_sql)
    con.execute(f"INSERT INTO mutabakat ({sutunlar}) SELECT {sutunlar} FROM temp.mutabakat_tasima ORDER BY rowid")
    con.execute("DROP TABLE temp.mutabakat_tasima")
    for s in ekler:
        con.execute(s)
    if [tuple(x) for x in con.execute(f"SELECT {sutunlar} FROM mutabakat ORDER BY rowid")] != once:
        raise RuntimeError("mutabakat: taşınan satırlar tutmuyor.")
    return len(once)


EG_MAAS_GECMIS_52 = ("CREATE TABLE IF NOT EXISTS eg_maas_gecmis (ogretmen_id INTEGER NOT NULL, gecerli TEXT NOT NULL, maas_saat INTEGER NOT NULL, "
                     "kullanici TEXT, zaman TEXT, PRIMARY KEY (ogretmen_id, gecerli))")


def _goc_52_maas_saat_gecmisi(con):
    con.execute(EG_MAAS_GECMIS_52)


def _goc_53_aciklama_kimlik_maskesi(con):
    for hid, ac in con.execute("SELECT id, aciklama FROM hareketler WHERE aciklama IS NOT NULL").fetchall():
        yeni = kimlik_maskele(ac)
        if yeni != ac:
            con.execute("UPDATE hareketler SET aciklama = ? WHERE id = ?", [yeni, hid])


EG_NOBET_55 = [
    "CREATE TABLE IF NOT EXISTS eg_nobet_yer (id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ad TEXT NOT NULL, saat INTEGER, "
    "sira INTEGER NOT NULL DEFAULT 0, aktif INTEGER NOT NULL DEFAULT 1)",
    "CREATE TABLE IF NOT EXISTS eg_nobet_cizelge (id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, ad TEXT NOT NULL, baslangic TEXT, "
    "durum TEXT NOT NULL DEFAULT 'taslak', olusturan TEXT, zaman TEXT)",
    "CREATE TABLE IF NOT EXISTS eg_nobet (cizelge_id INTEGER NOT NULL, gun INTEGER NOT NULL, yer_id INTEGER NOT NULL, ogretmen_id INTEGER NOT NULL, "
    "PRIMARY KEY (cizelge_id, gun, yer_id, ogretmen_id))",
    "CREATE TABLE IF NOT EXISTS eg_nobet_islem (id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL, tarih TEXT NOT NULL, yer_id INTEGER NOT NULL, "
    "asil_id INTEGER NOT NULL, islem TEXT NOT NULL, ikame_id INTEGER, kullanici TEXT, zaman TEXT, UNIQUE (sube_id, tarih, yer_id, asil_id))",
]


def _goc_55_nobet_cizelgesi(con):
    for s in EG_NOBET_55:
        con.execute(s)


HIZ_INDEKSLERI_56 = ["CREATE INDEX IF NOT EXISTS esleme_taksit ON esleme(taksit_id)",
                     "CREATE INDEX IF NOT EXISTS hareket_iptal_id ON hareketler(iptal_id)",
                     "CREATE INDEX IF NOT EXISTS hareket_sozlesme ON hareketler(sozlesme_id)",
                     "CREATE INDEX IF NOT EXISTS taksit_sozlesme ON taksitler(sozlesme_id)"]


def _goc_56_hiz_indeksleri(con):
    for s in HIZ_INDEKSLERI_56:
        con.execute(s)


def _goc_57_yemekhane_iade_faturasi(con):
    for s in YEMEKHANE_IADE_TABLOLARI:
        con.execute(s)


def _goc_58_puantaj_arsivi(con):
    for s in PUANTAJ_ARSIV_TABLOLARI:
        con.execute(s)


def _goc_54_yemekhane_kapali_ay(con):
    for s in YEMEKHANE_KILITLERI:
        con.execute(s)


SATINALMA_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS sa_talepler ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), sube_id INTEGER REFERENCES subeler(id),"
    " tarih TEXT NOT NULL, talep_eden TEXT NOT NULL, ne TEXT NOT NULL, miktar TEXT, tutar INTEGER NOT NULL DEFAULT 0, butce_kodu TEXT,"
    " durum TEXT NOT NULL DEFAULT 'bekliyor', karar_notu TEXT, karar_veren TEXT, karar_zaman TEXT,"
    " siparis_tarihi TEXT, siparis_notu TEXT, siparis_veren TEXT,"
    " eslesen_tur TEXT, eslesen_ref TEXT, eslesen_no TEXT, eslesen_tutar INTEGER, kapatan TEXT, kapanis_zaman TEXT,"
    " acan TEXT, zaman TEXT)",
    "CREATE INDEX IF NOT EXISTS sa_talep_durum ON sa_talepler(sirket_id, durum)",
)
SEMA += "".join(s + ";\n" for s in SATINALMA_TABLOLARI)


def _goc_59_satinalma(con):
    for s in SATINALMA_TABLOLARI:
        con.execute(s)


ZIMMET_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS zm_zimmet ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, kiymet TEXT NOT NULL, kiymet_adi TEXT, kisi_tur TEXT NOT NULL, kisi_ref TEXT NOT NULL,"
    " kisi_ad TEXT NOT NULL, yer TEXT, adet INTEGER NOT NULL DEFAULT 1, teslim TEXT NOT NULL, bitis TEXT, bitis_neden TEXT, bitis_not TEXT,"
    " bitis_kullanici TEXT, onceki_id INTEGER, aciklama TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE INDEX IF NOT EXISTS zm_zimmet_kiymet ON zm_zimmet(kiymet)",
    "CREATE INDEX IF NOT EXISTS zm_zimmet_kisi ON zm_zimmet(kisi_tur, kisi_ref)",
)
SEMA += "".join(s + ";\n" for s in ZIMMET_TABLOLARI)


def _goc_60_zimmet(con):
    for s in ZIMMET_TABLOLARI:
        con.execute(s)


YOKLAMA_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS yk_sinif_ogrenci ("
    " ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id), donem INTEGER NOT NULL, sinif_id INTEGER NOT NULL REFERENCES eg_siniflar(id),"
    " kullanici TEXT, zaman TEXT, PRIMARY KEY (ogrenci_id, donem))",
    "CREATE TABLE IF NOT EXISTS yk_yoklama ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, sinif_id INTEGER NOT NULL REFERENCES eg_siniflar(id), ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id),"
    " tarih TEXT NOT NULL, saat INTEGER NOT NULL, durum TEXT NOT NULL CHECK (durum IN ('var', 'yok', 'gec', 'izinli')),"
    " kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS yk_yoklama_tek ON yk_yoklama(ogrenci_id, tarih, saat)",
    "CREATE INDEX IF NOT EXISTS yk_yoklama_sinif ON yk_yoklama(sinif_id, tarih)",
)
SEMA += "".join(s + ";\n" for s in YOKLAMA_TABLOLARI)
ALACAK_TAKIP_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS at_gorusmeler ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), veli_id INTEGER NOT NULL REFERENCES veliler(id),"
    " tarih TEXT NOT NULL, yol TEXT NOT NULL, sonuc TEXT NOT NULL, soz_tarihi TEXT, soz_tutari INTEGER, notlar TEXT,"
    " geciken INTEGER NOT NULL DEFAULT 0, son_hareket INTEGER NOT NULL DEFAULT 0, duzeltilen_id INTEGER REFERENCES at_gorusmeler(id), sira_id INTEGER,"
    " kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS at_gorusme_duzeltme ON at_gorusmeler(duzeltilen_id) WHERE duzeltilen_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS at_gorusme_veli ON at_gorusmeler(veli_id)",
    "CREATE TABLE IF NOT EXISTS at_gorusme_sozlesme ("
    " gorusme_id INTEGER NOT NULL REFERENCES at_gorusmeler(id), sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id),"
    " PRIMARY KEY (gorusme_id, sozlesme_id))",
    "CREATE INDEX IF NOT EXISTS at_gorusme_soz ON at_gorusme_sozlesme(sozlesme_id)",
)
SEMA += "".join(s + ";\n" for s in ALACAK_TAKIP_TABLOLARI)
YENILEME_TAKIP_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS yt_durum ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, ogrenci_id INTEGER NOT NULL REFERENCES ogrenciler(id), donem INTEGER NOT NULL, durum TEXT NOT NULL,"
    " neden TEXT, notlar TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE INDEX IF NOT EXISTS yt_durum_donem ON yt_durum(donem, ogrenci_id)",
)
SEMA += "".join(s + ";\n" for s in YENILEME_TAKIP_TABLOLARI)


KREDI_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS kr_krediler ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, sirket_id INTEGER NOT NULL REFERENCES sirketler(id), sube_id INTEGER REFERENCES subeler(id),"
    " ad TEXT NOT NULL, banka TEXT NOT NULL, tur TEXT NOT NULL CHECK (tur IN ('kredi', 'leasing')), baslangic TEXT NOT NULL,"
    " anapara INTEGER NOT NULL, anapara_hesabi TEXT NOT NULL DEFAULT '300', faiz_hesabi TEXT NOT NULL DEFAULT '780.01', aciklama TEXT,"
    " durum TEXT NOT NULL DEFAULT 'acik', iptal_neden TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE TABLE IF NOT EXISTS kr_taksitler ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, kredi_id INTEGER NOT NULL REFERENCES kr_krediler(id), vade TEXT NOT NULL,"
    " anapara INTEGER NOT NULL DEFAULT 0, faiz INTEGER NOT NULL DEFAULT 0, masraf INTEGER NOT NULL DEFAULT 0,"
    " durum TEXT NOT NULL DEFAULT 'bekliyor', odeme_tarihi TEXT, belge_id INTEGER, iptal INTEGER NOT NULL DEFAULT 0,"
    " kullanici TEXT, zaman TEXT)",
    "CREATE INDEX IF NOT EXISTS kr_taksit_kredi ON kr_taksitler(kredi_id, vade)",
    "CREATE TABLE IF NOT EXISTS kr_aktarma ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, kredi_id INTEGER NOT NULL REFERENCES kr_krediler(id), donem INTEGER NOT NULL,"
    " tutar INTEGER NOT NULL, hesap TEXT NOT NULL, hedef TEXT NOT NULL, faiz INTEGER NOT NULL DEFAULT 0, faiz_hesap TEXT, faiz_hedef TEXT,"
    " hareket_id INTEGER, iptal INTEGER NOT NULL DEFAULT 0, kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS kr_aktarma_tek ON kr_aktarma(kredi_id, donem) WHERE iptal = 0",
)
SEMA += "".join(s + ";\n" for s in KREDI_TABLOLARI)


SERVIS_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS sv_guzergah ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, sube_id INTEGER NOT NULL REFERENCES subeler(id), donem INTEGER NOT NULL, ad TEXT NOT NULL,"
    " arac TEXT, kapasite INTEGER, firma TEXT, fatura_firma TEXT, yon TEXT NOT NULL DEFAULT 'ikisi' CHECK (yon IN ('sabah', 'aksam', 'ikisi')),"
    " aktif INTEGER NOT NULL DEFAULT 1, kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS sv_guzergah_ad ON sv_guzergah(sube_id, donem, ad)",
    "CREATE TABLE IF NOT EXISTS sv_durak ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, guzergah_id INTEGER NOT NULL REFERENCES sv_guzergah(id), sira INTEGER NOT NULL, ad TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS sv_durak_guzergah ON sv_durak(guzergah_id, sira)",
    "CREATE TABLE IF NOT EXISTS sv_atama ("
    " id INTEGER PRIMARY KEY AUTOINCREMENT, sozlesme_id INTEGER NOT NULL REFERENCES sozlesmeler(id),"
    " yon TEXT NOT NULL CHECK (yon IN ('sabah', 'aksam')), guzergah_id INTEGER NOT NULL REFERENCES sv_guzergah(id),"
    " durak_id INTEGER REFERENCES sv_durak(id), baslangic TEXT NOT NULL, bitis TEXT, kullanici TEXT, zaman TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS sv_atama_tek ON sv_atama(sozlesme_id, yon, baslangic)",
    "CREATE INDEX IF NOT EXISTS sv_atama_guzergah ON sv_atama(guzergah_id)",
    "CREATE TABLE IF NOT EXISTS sv_maliyet ("
    " guzergah_id INTEGER NOT NULL REFERENCES sv_guzergah(id), ay TEXT NOT NULL, tutar INTEGER NOT NULL,"
    " kaynak TEXT NOT NULL DEFAULT 'elle' CHECK (kaynak IN ('elle', 'fatura')), kullanici TEXT, zaman TEXT, PRIMARY KEY (guzergah_id, ay))",
)
SEMA += "".join(s + ";\n" for s in SERVIS_TABLOLARI)


def _goc_61_yoklama(con):
    for s in YOKLAMA_TABLOLARI:
        con.execute(s)


KAYIT_GOCLERI = [
    (39, "veli carileri dönemli hesap planına taşınır (120 > 120.01 dönem > 120.01.01 veli)", _goc_39_veli_donem_hesaplari),
    (40, "kitap satışı veli onayı tabloları (st_kitap_onay, st_kitap_onay_kalem)", _goc_40_kitap_onay),
    (41, "açılış, kapanış ve devir fişi tabloları (acilis_fisleri, acilis_fis_satirlari)", _goc_41_acilis_fisleri),
    (42, "ürün satış numarası ve kitap onay formu numarası şirket başına tekil (ikinci şirketin ilk satışı yazılabilsin)", _goc_42_no_sirket_basina),
    (43, "onaylı sözleşme değişikliği tablosu (sozlesme_degisiklik)", _goc_43_sozlesme_degisiklik),
    (44, "şube başına birden çok zil çizelgesi (eg_zil_cizelge, eg_zil_ek, eg_siniflar.zil_id)", _goc_44_zil_cizelgeleri),
    (45, "yemekhane modülü tabloları (ym_depolar, ym_malzemeler, ym_stok, ym_katman, ym_hareket, ym_esleme, ym_irsaliyeler …)", _goc_45_yemekhane),
    (46, "yemekhane günlük çıkış, fire, aktarma, sayım, kişi sayısı (ym_islemler, ym_cikis_katman, ym_receteler, ym_kisi, ym_sayimlar …)", _goc_46_yemekhane_cikis),
    (47, "yemekhane kâğıt irsaliye fotoğrafı ve e-İrsaliye yer değiştirmesi (ym_irsaliye_gorsel, ym_irsaliyeler.asil_kaynak / asil_no)", _goc_47_yemekhane_kagit),
    (48, "yemekhane irsaliye–fatura eşleşmesi, kesin değer, ay kapanış fişi (ym_fatura_bag, ym_fark_durum, ym_ay_fis, ym_cikis_katman.maliyet …)", _goc_48_yemekhane_fatura),
    (49, "yemekhane reçete ve menü (ym_recete_satir, ym_menu, ym_receteler.kisilik / alerjen / belirsiz …)", _goc_49_yemekhane_recete),
    (50, "yemekhane hazır yemek kipi ve günlük porsiyon irsaliyesi (ym_depolar.kip, ym_porsiyon_belge / satir / ek / gorsel / fatura / esleme)", _goc_50_yemekhane_hazir_yemek),
    (51, "banka mutabakatı hesap başına (virmanın iki bacağı ayrı ayrı mutabık sayılabilsin: tekillik hareket + hesap)", _goc_51_mutabakat_hesap_basina),
    (52, "öğretmenin maaş karşılığı saati geçerlilik tarihiyle (eg_maas_gecmis; mevcut değer en baştan beri geçerli sayılır)", _goc_52_maas_saat_gecmisi),
    (53, "hareket açıklamalarındaki T.C. kimlik numarası *** ile maskelenir (07.12.2026)", _goc_53_aciklama_kimlik_maskesi),
    (54, "yemekhane hareketleri kapalı ayda veri tabanı düzeyinde de korunur (giriş / çıkış / geri alma / sayım onayı)", _goc_54_yemekhane_kapali_ay),
    (55, "nöbet çizelgesi (eg_nobet_yer, eg_nobet_cizelge, eg_nobet, eg_nobet_islem)", _goc_55_nobet_cizelgesi),
    (56, "büyük kurumda hız: taksit, tahsilat ve iptal aramalarına indeks (yalnız indeks; veri değişmez)", _goc_56_hiz_indeksleri),
    (57, "yemekhane tedarikçiye iade ↔ iade faturası bağı (ym_iade_fatura; iade 150'den düşer)", _goc_57_yemekhane_iade_faturasi),
    (58, "kesinleştirmesi kaldırılan puantaj silinmez, arşive taşınır (eg_puantaj_kesin_eski)", _goc_58_puantaj_arsivi),
    (59, "satın alma talepleri (sa_talepler; talep → onay → sipariş → fatura eşleştirme)", _goc_59_satinalma),
    (60, "demirbaş zimmeti (zm_zimmet; kimde, nerede, teslim / iade / devir geçmişi)", _goc_60_zimmet),
    (61, "öğrenci yoklaması (yk_sinif_ogrenci, yk_yoklama; e-Okul'un yerine geçmez)", _goc_61_yoklama),
]
YAPI_SURUMU = goc.son_surum(KAYIT_GOCLERI, KAYIT_TABAN)


class YeniVeri(RuntimeError):
    pass


def _yapi_denetle(con):
    s = con.execute("PRAGMA user_version").fetchone()[0]
    if s > YAPI_SURUMU:
        con.close()
        raise YeniVeri(f"Kayıt veri tabanı programın daha yeni bir sürümüyle oluşturulmuş (yapı {s}, program {YAPI_SURUMU}). "
                       "Veriyi korumak için program açılmadı; programın güncel sürümünü kurun.")
    if s < YAPI_SURUMU and con.execute("SELECT 1 FROM sqlite_master WHERE name = 'hareketler'").fetchone():
        hedef = vt.VERI_KLASORU / "yedek_kayit"
        hedef.mkdir(exist_ok=True)
        gun = f"{datetime.now():%Y%m%d}"
        goc.yukseltme_kopyasi(con, hedef / f"yukseltme_oncesi_{gun}_yapi{s}.db", f"yukseltme_oncesi_{gun}*_yapi{s}.db",
                              "yukseltme_oncesi_*_yapi*.db")
    return s


_HAZIR = set()


class Baglanti(sqlite3.Connection):
    pass


def onbellekli(con, anahtar, hesap):
    if not isinstance(con, Baglanti) or con.in_transaction:
        return hesap()
    surum = (con.total_changes, con.execute("PRAGMA data_version").fetchone()[0])
    d = getattr(con, "_onbellek", None)
    if d is None or d.get("_surum") != surum:
        d = con._onbellek = {"_surum": surum}
    if anahtar not in d:
        d[anahtar] = hesap()
    return d[anahtar]


def onbellekte(con, anahtar):
    if not isinstance(con, Baglanti) or con.in_transaction:
        return False
    d = getattr(con, "_onbellek", None)
    return bool(d) and anahtar in d and d["_surum"] == (con.total_changes, con.execute("PRAGMA data_version").fetchone()[0])


def baglan():
    vt.VERI_KLASORU.mkdir(exist_ok=True)
    con = sqlite3.connect(yol(), timeout=15, factory=Baglanti)
    con.row_factory = sqlite3.Row
    con.create_function("gunluk_ozeti", 7, _gunluk_ozeti, deterministic=True)
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=15000")
    anahtar = str(Path(yol()).resolve())
    if anahtar in _HAZIR and con.execute("PRAGMA user_version").fetchone()[0] == YAPI_SURUMU:
        return con
    with _KURULUM_KILIDI:
        if anahtar in _HAZIR and con.execute("PRAGMA user_version").fetchone()[0] == YAPI_SURUMU:
            return con
        return _kur(con, anahtar)


_KURULUM_KILIDI = threading.RLock()


def _kur(con, anahtar):
    con.execute("PRAGMA journal_mode=WAL")
    eski_yapi = _yapi_denetle(con)
    bos = not con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hareketler'").fetchone()
    con.executescript(SEMA)
    _yukselt(con)
    if eski_yapi < KAYIT_TABAN:
        con.execute(f"PRAGMA user_version = {YAPI_SURUMU if eski_yapi == 0 and bos else KAYIT_TABAN}")
        con.commit()
    goc.uygula(con, KAYIT_GOCLERI, "Kayıt veri tabanı")
    if not con.execute("SELECT 1 FROM kalemler LIMIT 1").fetchone():
        con.executemany("INSERT INTO kalemler (kod, ad, kdv_oran, sira, istege_bagli) VALUES (?, ?, ?, ?, ?)",
                        [(k, a, o, i, ib) for i, (k, a, o, ib) in enumerate(VARSAYILAN_KALEMLER)])
    for a, d in VARSAYILAN_AYARLAR.items():
        con.execute("INSERT OR IGNORE INTO ayar (anahtar, deger) VALUES (?, ?)", [a, d])
    if not con.execute("SELECT 1 FROM ayar WHERE anahtar = 'cari_alt_kod' AND deger = '1'").fetchone():
        cari_kodlarini_ata(con)
        con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('cari_alt_kod', '1')")
    if not con.execute("SELECT 1 FROM ayar WHERE anahtar = 'kalem_sirasi' AND deger = '2'").fetchone():
        for i, kod in enumerate(EKRAN_SIRASI):
            con.execute("UPDATE kalemler SET sira = ? WHERE kod = ?", [i, kod])
        con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('kalem_sirasi', '2')")
    con.commit()
    if not con.execute("SELECT 1 FROM ayar WHERE anahtar = 'ayrilis_bakiye_tamam'").fetchone():
        import kayit_sozlesme
        kayit_sozlesme.ayrilis_bakiyelerini_tamamla(con)
        con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('ayrilis_bakiye_tamam', '1')")
        con.commit()
    if not con.execute("SELECT 1 FROM ayar WHERE anahtar = 'ayrilis_kismi_onarim'").fetchone():
        import kayit_sozlesme
        kayit_sozlesme.ayrilis_kismi_taksitleri_onar(con)
        con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('ayrilis_kismi_onarim', '1')")
        con.commit()
    if not con.execute("SELECT 1 FROM ayar WHERE anahtar = 'karar_46'").fetchone():
        for a_, eski_, yeni_ in (("kademe_basi_siniflar", ("1. Sınıf", ""), VARSAYILAN_AYARLAR["kademe_basi_siniflar"]),
                                 ("nakit_siniri", ("",), "30000"), ("fatura_siniri", ("",), "12000"),
                                 ("stopaj_gider_pusulasi", ("20", ""), "2")):
            r_ = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [a_]).fetchone()
            if r_ is None or (r_[0] or "") in eski_:
                con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES (?, ?)", [a_, yeni_])
        con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('karar_46', '1')")
        con.commit()
    for _bayrak in ("riza_guncelleme_27_11", "riza_guncelleme_04_12", "riza_guncelleme_26_12"):
        if not con.execute("SELECT 1 FROM ayar WHERE anahtar = ?", [_bayrak]).fetchone():
            try:
                import kayit_kvkk
                kayit_kvkk.riza_amaclari_guncelle(con)
            except Exception:
                pass
            con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES (?, '1')", [_bayrak])
            con.commit()
    for _bayrak in ("metin_guncelleme_25", "metin_guncelleme_44", "metin_guncelleme_27_11", "metin_guncelleme_27_11b", "metin_guncelleme_27_11c",
                    "metin_guncelleme_04_12", "metin_guncelleme_04_12b", "metin_guncelleme_20_12"):
        if not con.execute("SELECT 1 FROM ayar WHERE anahtar = ?", [_bayrak]).fetchone():
            varsayilan_metinleri_guncelle(con)
            con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES (?, '1')", [_bayrak])
            con.commit()
    try:
        import kayit_kvkk
        kayit_kvkk.bekleyen_belgeleri_sil(con)
    except Exception:
        con.rollback()
    _HAZIR.add(anahtar)
    import birim_ad
    try:
        birim_ad.kayit_denetimi(con)
    except vt.KapaliAy:
        _HAZIR.discard(anahtar)
        return con
    return con


def acik_mi(ana_con):
    if vt.ayar_oku(ana_con, "kayit_modulu") != "1":
        return False
    import modul
    return modul.durum(ana_con)["duzey"] >= 1


def ayar(con, anahtar, varsayilan=None):
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [anahtar]).fetchone()
    return r[0] if r and r[0] is not None else varsayilan


ARTIS_SINIRLARI = {2026: {"tavan_orani": "30.74", "kademe_tavan_orani": "43.92", "diger_tavan_orani": "29.28"}}


def artis_orani(con, ad, donem):
    deger = str(ayar(con, f"{ad}|{int(donem)}") or "").strip().replace("%", "")
    return deger or ARTIS_SINIRLARI.get(int(donem), {}).get(ad)


def ayar_sayi(con, anahtar, varsayilan=0.0):
    try:
        return float(str(ayar(con, anahtar, varsayilan)).replace(",", "."))
    except (TypeError, ValueError):
        return float(varsayilan)


def ayar_yaz(con, anahtar, deger, kullanici=None):
    onceki = ayar(con, anahtar)
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger",
                [anahtar, None if deger is None else str(deger)])
    if kullanici and str(onceki) != str(deger):
        gunluk(con, kullanici, "Ayar değişti", anahtar, onceki, deger)
    con.commit()


def sayac(con, anahtar):
    con.execute("INSERT INTO sayaclar (anahtar, son) VALUES (?, 1) ON CONFLICT(anahtar) DO UPDATE SET son = son + 1", [anahtar])
    return con.execute("SELECT son FROM sayaclar WHERE anahtar = ?", [anahtar]).fetchone()[0]


NEDEN_KAYITTA = "neden kaydın kendisinde"


def gunluk(con, kullanici, islem, hedef=None, onceki=None, yeni=None):
    kisa = lambda v: None if v is None else vt.kimlik_no_maskele(str(v))[:300]
    d = [simdi(), kullanici, islem, kisa(hedef), kisa(onceki), kisa(yeni)]
    con.execute("INSERT INTO gunluk (zaman, kullanici, islem, hedef, onceki, yeni, onceki_ozet, ozet) "
                "SELECT ?, ?, ?, ?, ?, ?, p, gunluk_ozeti(p, ?, ?, ?, ?, ?, ?) "
                "FROM (SELECT COALESCE((SELECT ozet FROM gunluk ORDER BY id DESC LIMIT 1), '') AS p)", d + d)


_GUNLUK_ADLARI = {"hesap": "SELECT ad FROM hesaplar WHERE id = ?", "şube": "SELECT ad FROM subeler WHERE id = ?",
                  "şirket": "SELECT ad FROM sirketler WHERE id = ?",
                  "ürün": "SELECT ad || CASE WHEN beden <> '' THEN ' – ' || beden ELSE '' END FROM st_urunler WHERE id = ?",
                  "ders": "SELECT ad FROM eg_dersler WHERE id = ?", "program": "SELECT ad FROM eg_programlar WHERE id = ?"}


def gunluk_adlandir(con, metin):
    import re
    if not metin or "#" not in str(metin):
        return metin
    onbellek = {}

    def ad(tur, no):
        if (tur, no) not in onbellek:
            try:
                r = con.execute(_GUNLUK_ADLARI[tur], [int(no)]).fetchone()
            except sqlite3.Error:
                r = None
            onbellek[(tur, no)] = r[0] if r and r[0] else None
        return onbellek[(tur, no)]

    def degis(m):
        tur, no, ok, no2 = m.group(1), m.group(2), m.group(3), m.group(4)
        a, b = ad(tur, no), (ad(tur, no2) if no2 else None)
        return (f"{tur} #{no}" + (f" ({a})" if a else "") + (f"{ok}#{no2}" + (f" ({b})" if b else "") if no2 else ""))
    return re.sub(r"(hesap|şube|şirket|ürün|ders|program) #(\d+)(?:( → )#(\d+))?", degis, str(metin))


MASKE = "(anonimleştirildi)"
MASKE_ISLEMI = "Günlük satırları maskelendi (anonimleştirme)"


def gunluk_maskele(con, kullanici, idler):
    idler, an = sorted({int(i) for i in idler}), simdi()
    con.executemany("UPDATE gunluk SET onceki = CASE WHEN onceki IS NULL THEN NULL ELSE ? END, yeni = CASE WHEN yeni IS NULL THEN NULL ELSE ? END, "
                    "anonim = ? || '|' || gunluk_ozeti(ozet, zaman, kullanici, islem, hedef, NULL, NULL) WHERE id = ? AND anonim IS NULL", [(MASKE, MASKE, an, i) for i in idler])
    araliklar = []
    for i in idler:
        if araliklar and araliklar[-1][1] == i - 1:
            araliklar[-1][1] = i
        else:
            araliklar.append([i, i])
    parca, adet = [], 0
    for a, b in [*araliklar, (None, None)]:
        yazi = "" if a is None else str(a) if a == b else f"{a}–{b}"
        if parca and (a is None or len(", ".join([*parca, yazi])) > 250):
            gunluk(con, kullanici, MASKE_ISLEMI, None, None, f"{adet} satır: {', '.join(parca)}")
            parca, adet = [], 0
        if a is not None:
            parca.append(yazi); adet += b - a + 1
    return len(idler)


def _maske_kaydi(yeni):
    return [(int(p[0]), int(p[-1])) for p in (x.split("–") for x in str(yeni or "").partition(" satır: ")[2].split(", ") if x)]


def gunluk_dogrula(con, capalar=()):
    p, n, maskeli, kayitli, alani_degisen = "", 0, [], [], set()
    bozuk = lambda no, neden: {"tamam": False, "satir": n, "maskeli": len(maskeli), "bozuk_id": no, "neden": neden}
    for r in con.execute("SELECT id, zaman, kullanici, islem, hedef, onceki, yeni, onceki_ozet, ozet, anonim FROM gunluk ORDER BY id"):
        n += 1
        if r["anonim"] is not None:
            maskeli.append(r["id"])
            if r["onceki_ozet"] != p or not r["ozet"]:
                return bozuk(r["id"], "Satır sonradan değiştirilmiş, silinmiş ya da araya eklenmiş.")
            if any(r[a] not in (None, MASKE) for a in ("onceki", "yeni")):
                return bozuk(r["id"], "Maskeli satırın içeriği sonradan değiştirilmiş.")
            if r["anonim"].partition("|")[2] != _gunluk_ozeti(r["ozet"], r["zaman"], r["kullanici"], r["islem"], r["hedef"], None, None):
                alani_degisen.add(r["id"])
        elif r["onceki_ozet"] != p or r["ozet"] != _gunluk_ozeti(p, r["zaman"], r["kullanici"], r["islem"], r["hedef"], r["onceki"], r["yeni"]):
            return bozuk(r["id"], "Satır sonradan değiştirilmiş, silinmiş ya da araya eklenmiş.")
        elif r["islem"] == MASKE_ISLEMI:
            kayitli += [(a, min(b, r["id"] - 1)) for a, b in _maske_kaydi(r["yeni"])]
        p = r["ozet"]
    if maskeli:
        kayitli.sort()
        i, son = 0, 0
        for no in maskeli:
            while i < len(kayitli) and kayitli[i][0] <= no:
                son = max(son, kayitli[i][1])
                i += 1
            if no > son:
                return bozuk(no, "Kaydı olmayan maskeleme: satır anonimleştirme dışında maskelenmiş.")
            if no in alani_degisen:
                return bozuk(no, "Maskeli satırın zamanı, kullanıcısı, işlemi ya da hedefi sonradan değiştirilmiş.")
    for cid, coz in capalar:
        r = con.execute("SELECT ozet FROM gunluk WHERE id = ?", [int(cid)]).fetchone()
        if not r or r[0] != coz:
            return bozuk(int(cid), "Günlük, yedekte saklanan o günkü özetle uyuşmuyor (zincir baştan yeniden yazılmış olabilir).")
    return {"tamam": True, "satir": n, "maskeli": len(maskeli), "bozuk_id": None, "neden": ""}


def gunluk_capasi(con):
    r = con.execute("SELECT id, ozet FROM gunluk ORDER BY id DESC LIMIT 1").fetchone()
    return (r["id"], r["ozet"]) if r else None


def _ozet(sifre, tuz):
    return hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), tuz, SIFRE_TUR).hex()


SIFRE_KURALI = (f"En az {EN_AZ_SIFRE} karakter. Kolay tahmin edilen şifre (123456, qwerty, parola, isim, takım adı), ardışık ya da aynı "
                "rakamlar ve kullanıcı adınızı içeren şifre kabul edilmez.")


def sifre_denetle(sifre, ad=None, basit_serbest=False):
    s = sifre or ""
    if len(s) < EN_AZ_SIFRE:
        raise ValueError(f"Şifre en az {EN_AZ_SIFRE} karakter olmalı.")
    if basit_serbest:
        return
    kucuk = s.lower().replace("İ", "i").replace("I", "ı")
    sade = "".join(ch for ch in kucuk if ch.isalnum())
    if kucuk in YAYGIN_SIFRELER or sade in YAYGIN_SIFRELER or len(set(s)) <= 2:
        raise ValueError("Bu şifre çok kolay tahmin edilir. Harf, rakam ve işaret karışık, size özel bir şifre seçin.")
    if sade.isdigit() and (sade in "01234567890123456789" or sade in "98765432109876543210"):
        raise ValueError("Ardışık rakamlardan oluşan şifre kullanılamaz.")
    ad_k = (ad or "").strip().lower()
    if ad_k and len(ad_k) >= 3 and ad_k in kucuk:
        raise ValueError("Şifre kullanıcı adını içeremez.")


def _sifre_kaydi(sifre, ad=None, basit_serbest=False):
    sifre_denetle(sifre, ad, basit_serbest)
    tuz = os.urandom(16)
    return f"pbkdf2${SIFRE_TUR}${tuz.hex()}${_ozet(sifre, tuz)}"


def _sifre_tutar(kayit, sifre):
    try:
        _, tur, tuz, ozet = kayit.split("$")
        hesap = hashlib.pbkdf2_hmac("sha256", (sifre or "").encode("utf-8"), bytes.fromhex(tuz), int(tur)).hex()
        return hmac.compare_digest(hesap, ozet)
    except (ValueError, AttributeError):
        return False


def kullanici_var(con):
    return bool(con.execute("SELECT 1 FROM kullanicilar WHERE aktif = 1 LIMIT 1").fetchone())


AYRILMIS_ADLAR = {"program", "kurtarma", "kurtarma dosyası", "sistem", "system"}


def _yonetim_denetle(con, yapan, veri=False):
    modul_gerekli(1, salt_okunur_da=not veri)
    if yapan is None:
        return
    if isinstance(yapan, str) and yapan.strip().lower() in AYRILMIS_ADLAR:
        if not con.execute("SELECT 1 FROM kullanicilar WHERE ad = ?", [yapan.strip()]).fetchone():
            return
    if isinstance(yapan, dict):
        izin_iste(yapan, "yonetim")
        return
    r = con.execute("SELECT rol, aktif FROM kullanicilar WHERE ad = ?", [yapan]).fetchone()
    if r is None:
        if con.execute("SELECT 1 FROM kullanicilar LIMIT 1").fetchone():
            raise Yetkisiz("Bu işlemi yalnız Yönetici yapabilir.")
        return
    if r["rol"] != "yonetici" or not r["aktif"]:
        raise Yetkisiz("Bu işlemi yalnız Yönetici yapabilir.")


def kullanici_ekle(con, ad, tam_ad, rol, sifre, yapan=None, degistir=True):
    _yonetim_denetle(con, yapan)
    if isinstance(yapan, dict):
        yapan = yapan.get("ad")
    ad = (ad or "").strip()
    if not ad or " " in ad:
        raise ValueError("Kullanıcı adı boş olamaz ve boşluk içeremez.")
    if ad.lower() in AYRILMIS_ADLAR:
        raise ValueError(f"“{ad}” adı programın kendi işlemleri için ayrılmıştır; başka bir kullanıcı adı seçin.")
    if rol not in ROLLER:
        raise ValueError("Geçersiz rol.")
    if rol not in acik_roller():
        raise ValueError(f"“{ROLLER[rol]}” rolü bu kurulumun modüllerinde yok.")
    if con.execute("SELECT 1 FROM kullanicilar WHERE ad = ?", [ad]).fetchone():
        raise ValueError("Bu kullanıcı adı zaten var.")
    if ad_kullanilmis(con, ad):
        raise ValueError(f"“{ad}” adı daha önce kullanılmış bir hesabındır; işlem günlüğünde o kişiyle karışmaması için aynı ad yeniden "
                         "verilemez. Başka bir kullanıcı adı seçin (ör. sonuna rakam ekleyin).")
    con.execute("INSERT INTO kullanicilar (ad, tam_ad, rol, sifre, degistir, olusturma) VALUES (?, ?, ?, ?, ?, ?)",
                [ad, (tam_ad or "").strip(), rol, _sifre_kaydi(sifre, ad, basit_serbest=bool(degistir)), int(bool(degistir)), simdi()])
    gunluk(con, yapan or ad, "Kullanıcı eklendi", ad, None, ROLLER[rol])
    con.commit()


def kullanici_guncelle(con, ad, yapan, rol=None, aktif=None, tam_ad=None):
    _yonetim_denetle(con, yapan)
    k = con.execute("SELECT * FROM kullanicilar WHERE ad = ?", [ad]).fetchone()
    if not k:
        raise ValueError("Kullanıcı bulunamadı.")
    yeni_rol = rol if rol is not None else k["rol"]
    yeni_aktif = int(aktif) if aktif is not None else k["aktif"]
    if yeni_rol not in ROLLER:
        raise ValueError("Geçersiz rol.")
    if yeni_rol != k["rol"] and yeni_rol not in acik_roller():
        raise ValueError(f"“{ROLLER[yeni_rol]}” rolü bu kurulumun modüllerinde yok.")
    if k["rol"] == "yonetici" and k["aktif"] and (yeni_rol != "yonetici" or not yeni_aktif):
        kalan = con.execute("SELECT COUNT(*) FROM kullanicilar WHERE rol = 'yonetici' AND aktif = 1 AND ad <> ?", [ad]).fetchone()[0]
        if not kalan:
            raise ValueError("Son yönetici kapatılamaz ya da rolü değiştirilemez.")
    con.execute("UPDATE kullanicilar SET rol = ?, aktif = ?, tam_ad = ? WHERE ad = ?",
                [yeni_rol, yeni_aktif, tam_ad if tam_ad is not None else k["tam_ad"], ad])
    gunluk(con, yapan, "Kullanıcı değişti", ad, f"{ROLLER[k['rol']]} / {'açık' if k['aktif'] else 'kapalı'}",
           f"{ROLLER[yeni_rol]} / {'açık' if yeni_aktif else 'kapalı'}")
    con.commit()


_KAYIT_SAYILMAYAN = ("Giriş", "Yanlış giriş denemesi", "Şifre değişti")


def _ad_esit_sql(sutun):
    return f"lower(trim({sutun})) = lower(trim(?))"


def ad_kullanilmis(con, ad):
    a = (ad or "").strip()
    return bool(con.execute(f"SELECT 1 FROM gunluk WHERE ({_ad_esit_sql('kullanici')} AND islem <> 'Yanlış giriş denemesi') "
                            f"OR (islem IN ('Kullanıcı silindi', 'Kullanıcı eklendi') AND {_ad_esit_sql('hedef')}) LIMIT 1",
                            [a, a]).fetchone())


def kullanici_kaydi_var(con, ad):
    return bool(con.execute(f"SELECT 1 FROM gunluk WHERE {_ad_esit_sql('kullanici')} AND islem NOT IN (?, ?, ?) "
                            "AND NOT (islem = 'Kullanıcı eklendi' AND " + _ad_esit_sql('hedef') + ") LIMIT 1",
                            [ad, *_KAYIT_SAYILMAYAN, ad]).fetchone())


KAYITLI_SILINMEZ = ("Bu kullanıcının programda kayıtları (işlemleri) var; hesap silinmez, yalnız kapatılır (pasif). Kapatılan hesapla giriş "
                    "yapılamaz, eski kayıtlarda adı görünmeye devam eder. Kullanıcı listesinde “Hesap açık” işaretini kaldırın.")


def kullanici_sil(con, yapan, ad):
    izin_iste(yapan, "yonetim")
    k = con.execute("SELECT * FROM kullanicilar WHERE ad = ?", [ad]).fetchone()
    if not k:
        raise ValueError("Kullanıcı bulunamadı.")
    if k["ad"].lower() == (yapan.get("ad") or "").lower():
        raise ValueError("Kendi hesabınızı silemezsiniz.")
    if k["rol"] == "yonetici" and k["aktif"] and not con.execute(
            "SELECT 1 FROM kullanicilar WHERE rol = 'yonetici' AND aktif = 1 AND ad <> ?", [ad]).fetchone():
        raise ValueError("Son yönetici silinemez.")
    if kullanici_kaydi_var(con, k["ad"]):
        raise ValueError(KAYITLI_SILINMEZ)
    con.execute("DELETE FROM kullanicilar WHERE ad = ?", [ad])
    con.execute("DELETE FROM giris_denemeleri WHERE ad = ?", [k["ad"].lower()])
    gunluk(con, yapan["ad"], "Kullanıcı silindi", k["ad"], ROLLER.get(k["rol"], k["rol"]))
    con.commit()


def kullanici_etkinligi(con):
    sonuc = {}
    for r in con.execute("SELECT kullanici, MAX(CASE WHEN islem = 'Giriş' THEN zaman END), "
                         "MAX(CASE WHEN islem NOT IN ('Giriş', 'Yanlış giriş denemesi') THEN zaman END), "
                         "SUM(CASE WHEN islem NOT IN ('Giriş', 'Yanlış giriş denemesi') THEN 1 ELSE 0 END) FROM gunluk GROUP BY kullanici"):
        sonuc[(r[0] or "").lower()] = {"son_giris": r[1], "son_islem": r[2], "islem": r[3] or 0}
    return sonuc


def sifre_degistir(con, ad, yeni, yapan=None, zorla_degistir=False):
    if yapan is not None and (yapan.get("ad") if isinstance(yapan, dict) else yapan) != ad:
        _yonetim_denetle(con, yapan)
    k = con.execute("SELECT sifre FROM kullanicilar WHERE ad = ?", [ad]).fetchone()
    if not k:
        raise ValueError("Kullanıcı bulunamadı.")
    kendisi = yapan is None or (yapan.get("ad") if isinstance(yapan, dict) else yapan) == ad
    if kendisi and _sifre_tutar(k["sifre"], yeni):
        raise ValueError("Yeni şifre şimdiki şifreyle aynı olamaz; size özel yeni bir şifre belirleyin.")
    con.execute("UPDATE kullanicilar SET sifre = ?, yanlis = 0, kilit_bitis = NULL, degistir = ? WHERE ad = ?",
                [_sifre_kaydi(yeni, ad, basit_serbest=bool(zorla_degistir) and not kendisi), int(bool(zorla_degistir)), ad])
    gunluk(con, yapan or ad, "Şifre değişti" if (yapan or ad) == ad else "Şifre sıfırlandı", ad)
    con.commit()


KURTARMA_DOSYASI = "yonetici_sifre_sifirla.txt"


def yonetici_kurtar(con):
    import secrets
    dosya = vt.VERI_KLASORU / KURTARMA_DOSYASI
    if not dosya.exists():
        return None
    try:
        istenen = (dosya.read_text(encoding="utf-8-sig", errors="ignore").split() or [""])[0]
    except OSError:
        istenen = ""
    k = con.execute("SELECT ad FROM kullanicilar WHERE rol = 'yonetici' AND ad = ?", [istenen]).fetchone() or \
        con.execute("SELECT ad FROM kullanicilar WHERE rol = 'yonetici' ORDER BY aktif DESC, id LIMIT 1").fetchone()
    try:
        dosya.unlink()
    except OSError:
        return None
    if not k:
        return None
    gecici = secrets.token_hex(2) + "-" + secrets.token_hex(2) + "-" + secrets.token_hex(2)
    con.execute("UPDATE kullanicilar SET aktif = 1 WHERE ad = ?", [k["ad"]])
    sifre_degistir(con, k["ad"], gecici, "kurtarma dosyası", True)
    ayar_yaz(con, "kurtarma_son", f"{simdi()}|{k['ad']}")
    con.commit()
    return k["ad"], gecici


def sifre_dogru(con, ad, sifre):
    k = con.execute("SELECT sifre FROM kullanicilar WHERE ad = ? AND aktif = 1", [ad]).fetchone()
    return bool(k and _sifre_tutar(k["sifre"], sifre))


def _bilinmeyen_anahtari(adres, ad):
    return adres, hashlib.sha256(_BILINMEYEN_TUZ + ad.encode("utf-8")).hexdigest()


def giris_engeli(con, adres, ad, an):
    from datetime import timedelta
    pencere = (an - timedelta(minutes=GIRIS_PENCERE_DK)).isoformat(timespec="seconds")
    simdi_, kilit = an.isoformat(timespec="seconds"), (an - timedelta(minutes=GIRIS_KILIT_DK)).isoformat(timespec="seconds")
    ad_ = (ad or "").strip().lower()
    r = con.execute("SELECT COUNT(*), MAX(zaman) FROM giris_denemeleri WHERE adres = ? AND ad = ? AND basarili = 0 AND zaman >= ? AND zaman <= ?",
                    [adres, ad_[:60], pencere, simdi_]).fetchone()
    b = [z for z in _BILINMEYEN.get(_bilinmeyen_anahtari(adres, ad_), ()) if pencere <= z <= simdi_]
    if (r[0] >= GIRIS_HAK and r[1] > kilit) or (len(b) >= GIRIS_HAK and max(b) > kilit):
        return "Bu bilgisayardan bu kullanıcı adıyla çok sayıda yanlış deneme yapıldı. Birkaç dakika sonra yeniden deneyin."
    r = con.execute("SELECT COUNT(*), MAX(zaman) FROM giris_denemeleri WHERE adres = ? AND basarili = 0 AND zaman >= ? AND zaman <= ?", [adres, pencere, simdi_]).fetchone()
    if r[0] >= ADRES_HAK and r[1] > kilit:
        return "Bu bilgisayardan çok sayıda yanlış deneme yapıldı. Birkaç dakika sonra yeniden deneyin."
    r = con.execute("SELECT COUNT(*), MAX(zaman) FROM giris_denemeleri WHERE ad = ? AND basarili = 0 AND zaman >= ? AND zaman <= ?",
                    [(ad or "").strip().lower(), pencere, an.isoformat(timespec="seconds")]).fetchone()
    yerel = adres in ("yerel", "127.0.0.1", "::1", "localhost")
    if r[0] >= HESAP_YAYGIN_HAK and not yerel and r[1] > (an - timedelta(minutes=HESAP_AG_KILIT_DK)).isoformat(timespec="seconds"):
        return (f"Bu hesaba çok sayıda yanlış deneme geldi; ağdan giriş {HESAP_AG_KILIT_DK} dakika kapalı. Programın kurulu olduğu "
                "bilgisayardan giriş yapılabilir; şüpheli bir durumsa yöneticiye haber verin.")
    if r[0] >= HESAP_YAYGIN_HAK and r[1] > (an - timedelta(seconds=HESAP_BEKLE_SN)).isoformat(timespec="seconds"):
        return f"Bu hesaba çok sayıda yanlış deneme geldi. {HESAP_BEKLE_SN} saniye sonra yeniden deneyin."
    return None


def giris(con, ad, sifre, an=None, adres=None):
    an = an or datetime.now()
    adres = (adres or "yerel")[:60]
    ad_k = (ad or "").strip()
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    engel = giris_engeli(con, adres, ad_k, an)
    if engel:
        con.commit()
        return None, engel
    k = con.execute("SELECT * FROM kullanicilar WHERE ad = ?", [ad_k]).fetchone()
    deneme = con.execute("INSERT INTO giris_denemeleri (zaman, adres, ad, basarili) VALUES (?, ?, ?, 0)",
                         [an.isoformat(timespec="seconds"), adres, k["ad"].lower()[:60] if k else None]).lastrowid
    if not k:
        if len(_BILINMEYEN) > 5000:
            _BILINMEYEN.clear()
        _BILINMEYEN.setdefault(_bilinmeyen_anahtari(adres, ad_k.lower()), []).append(an.isoformat(timespec="seconds"))
    con.commit()
    dogru = bool(k and k["aktif"] and _sifre_tutar(k["sifre"], sifre))
    if not k or not k["aktif"]:
        _sifre_tutar(f"pbkdf2${SIFRE_TUR}$00$00", sifre)
    kayit_adi = k["ad"] if k else None
    if dogru:
        con.execute("UPDATE giris_denemeleri SET basarili = 1 WHERE rowid = ?", [deneme])
    if not dogru:
        gunluk(con, kayit_adi or "?", "Yanlış giriş denemesi", kayit_adi or "bilinmeyen kullanıcı adı", None, f"adres {adres}")
        con.commit()
        return None, "Kullanıcı adı ya da şifre yanlış."
    gunluk(con, k["ad"], "Giriş", k["ad"], None, f"adres {adres}")
    con.execute("DELETE FROM giris_denemeleri WHERE zaman < ?", [(an.replace(microsecond=0) - __import__("datetime").timedelta(days=30)).isoformat()])
    con.commit()
    return {"ad": k["ad"], "tam_ad": k["tam_ad"] or k["ad"], "rol": k["rol"], "degistir": bool(k["degistir"]),
            "subeler": _sube_listesi(k["subeler"]), "sifre_imza": _imza(k["sifre"])}, ""


def kisi_adi(con, ad):
    r = con.execute("SELECT tam_ad FROM kullanicilar WHERE ad = ?", [ad]).fetchone() if ad else None
    return (r["tam_ad"] if r else None) or ad or ""


def _imza(sifre_ozeti):
    return hashlib.sha256(str(sifre_ozeti or "").encode("utf-8")).hexdigest()[:16]


def oturum_dogrula(con, kullanici):
    r = con.execute("SELECT rol, aktif, sifre, subeler, tam_ad FROM kullanicilar WHERE ad = ?", [kullanici.get("ad")]).fetchone()
    if not r or not r["aktif"]:
        return False, "Hesabınız kapatıldı ya da silindi."
    imza = _imza(r["sifre"])
    if kullanici.get("sifre_imza") and kullanici["sifre_imza"] != imza:
        return False, "Şifreniz değiştirildi; yeni şifrenizle giriş yapın."
    kullanici["sifre_imza"] = imza
    kullanici["rol"], kullanici["subeler"], kullanici["tam_ad"] = r["rol"], _sube_listesi(r["subeler"]), r["tam_ad"] or kullanici["ad"]
    return True, ""


def _sube_listesi(metin):
    try:
        s = [int(x) for x in str(metin or "").split(",") if x.strip()]
    except ValueError:
        return None
    return s or None


def sube_kisiti(con, kullanici):
    if kullanici is None:
        return None
    r = con.execute("SELECT subeler FROM kullanicilar WHERE ad = ?", [kullanici.get("ad")]).fetchone()
    return _sube_listesi(r[0]) if r else []


def sube_izni_iste(con, kullanici, sube_id):
    kisit = sube_kisiti(con, kullanici)
    if kisit is not None and sube_id is not None and int(sube_id) not in kisit:
        raise Yetkisiz("Bu kayıt sizin şubenizin dışında.")


PROGRAM = {"ad": "(program)", "rol": None}


def okuma_izni(con, kullanici, is_adi, subeler=None):
    if kullanici is PROGRAM:
        return subeler
    izin_iste(kullanici, is_adi)
    kisit = sube_kisiti(con, kullanici)
    if kisit is None:
        return subeler
    if subeler is None:
        return kisit
    if {int(s) for s in subeler} - set(kisit):
        raise Yetkisiz("Bu kayıt sizin şubenizin dışında.")
    return subeler


def sube_ata(con, yapan, ad, sube_idler):
    izin_iste(yapan, "yonetim")
    k = con.execute("SELECT rol, subeler FROM kullanicilar WHERE ad = ?", [ad]).fetchone()
    if not k:
        raise ValueError("Kullanıcı bulunamadı.")
    idler = sorted({int(i) for i in (sube_idler or [])})
    if idler and k["rol"] == "yonetici":
        raise ValueError("Yönetici bütün şubeleri görür; şubeyle sınırlanamaz.")
    yeni = ",".join(map(str, idler)) or None
    con.execute("UPDATE kullanicilar SET subeler = ? WHERE ad = ?", [yeni, ad])
    gunluk(con, yapan["ad"], "Kullanıcının şubeleri değişti", ad, k["subeler"] or "hepsi", yeni or "hepsi")
    con.commit()


SUBE_KISITLI_YASAK = {"on_muhasebe_gor", "muhasebe_yaz", "analiz", "yonetim", "yonetim_yaz", "stok_gor", "stok_yaz", "egitim_ucret", "yemekhane_muhasebe"}


SALT_OKUNURDA_KAPALI = set(VERI_GIRISI) | {"yemekhane_muhasebe", "yonetim_yaz"}
ROL_DUZEYI = {"mudur_yardimcisi": 2, "destek": 2, "asci": 2}


def acik_roller():
    import modul
    d = modul.etkin_durum()["duzey"]
    return {r: a for r, a in ROLLER.items() if ROL_DUZEYI.get(r, 1) <= max(d, 1)}


def duzey_acik(duzey):
    import modul
    return modul.etkin_durum()["duzey"] >= duzey


def modul_gerekli(duzey, salt_okunur_da=False):
    import modul
    d = modul.etkin_durum()
    if d["duzey"] < duzey:
        raise Yetkisiz(f"Bu işlem {modul.URUN_ADLARI[duzey]} ve üstünde yapılır (bu kurulum: {d['urun']}).")
    if d["salt_okunur"] and not salt_okunur_da:
        raise Yetkisiz(d["ileti"])


def izin(kullanici, is_adi):
    if not kullanici or kullanici.get("rol") not in IZINLER.get(is_adi, ()):
        return False
    if kullanici.get("subeler") and (is_adi in SUBE_KISITLI_YASAK or (is_adi == "gider_gor" and kullanici["rol"] == "izleyici")):
        return False
    gerek = MODUL_IZINLERI.get(is_adi, 0)
    if gerek:
        import modul
        d = modul.etkin_durum()
        if d["duzey"] < gerek or (d["salt_okunur"] and is_adi in SALT_OKUNURDA_KAPALI):
            return False
    return True


def ay_kapanisi_acik():
    import modul
    return modul.etkin_durum()["duzey"] >= MODUL_IZINLERI["muhasebe_yaz"]


def modul_kapali_nedeni(is_adi):
    gerek = MODUL_IZINLERI.get(is_adi, 0)
    if not gerek:
        return None
    import modul
    d = modul.etkin_durum()
    if d["duzey"] < gerek:
        return f"Bu bölüm {modul.URUN_ADLARI[gerek]} ve üstünde açılır (bu kurulum: {d['urun']})."
    if d["salt_okunur"] and is_adi in SALT_OKUNURDA_KAPALI:
        return d["ileti"]
    return None


def izin_iste(kullanici, is_adi):
    if is_adi in VERI_GIRISI and izin(kullanici, is_adi):
        korumali, durum = disk_durumu()
        if korumali is False:
            raise DiskSifresiz(DISK_UYARISI.format(durum=durum).split("\n\n")[0])
    if not izin(kullanici, is_adi):
        neden = modul_kapali_nedeni(is_adi) if kullanici and kullanici.get("rol") in IZINLER.get(is_adi, ()) else None
        raise Yetkisiz(neden or f"Bu işlem için yetkiniz yok ({ROLLER.get((kullanici or {}).get('rol'), 'giriş yapılmadı')}).")


def _ayni_ad(con, tablo, ad, kosul="", d=(), haric=0):
    aranan = _buyuk(ad)
    return any(_buyuk(r["ad"]) == aranan for r in con.execute(f"SELECT id, ad FROM {tablo} WHERE id <> ? {kosul}", [haric, *d]))


def _buyuk(s):
    return str(s or "").strip().replace("i", "İ").replace("ı", "I").upper()


def sirket_ekle(con, ad, vkn, yapan):
    _yonetim_denetle(con, yapan, veri=True)
    if not (ad or "").strip():
        raise ValueError("Şirketin unvanı boş olamaz.")
    if _ayni_ad(con, "sirketler", ad):
        raise ValueError("Bu unvanla bir şirket zaten var.")
    con.execute("INSERT INTO sirketler (ad, vkn) VALUES (?, ?)", [ad.strip(), (vkn or "").strip() or None])
    sid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    for tur, hesap_adi in (("kasa", "Kasa"), ("cek", "Çek portföyü"), ("verilen_cek", "Verilen çekler")):
        con.execute("INSERT INTO hesaplar (sirket_id, tur, ad, luca_kod) VALUES (?, ?, ?, ?)",
                    [sid, tur, hesap_adi, ayar(con, {"kasa": "luca_kasa", "cek": "luca_cek", "verilen_cek": "luca_verilen_cek"}[tur])])
    gunluk(con, yapan, "Şirket eklendi", ad)
    con.commit()
    return sid


def sirket_guncelle(con, sirket_id, ad, vkn, yapan):
    _yonetim_denetle(con, yapan, veri=True)
    eski = con.execute("SELECT ad, vkn FROM sirketler WHERE id = ?", [sirket_id]).fetchone()
    if not eski:
        raise ValueError("Şirket bulunamadı.")
    if not (ad or "").strip():
        raise ValueError("Şirketin unvanı boş olamaz.")
    if _ayni_ad(con, "sirketler", ad, haric=sirket_id):
        raise ValueError("Bu unvanla başka bir şirket var.")
    con.execute("UPDATE sirketler SET ad = ?, vkn = ? WHERE id = ?", [ad.strip(), (vkn or "").strip() or None, sirket_id])
    gunluk(con, yapan, "Şirket bilgisi değişti", ad.strip(), eski["ad"], ad.strip())
    con.commit()


def _sube_kodu(con, kod, ad, haric=None):
    dolu = {r[0] for r in con.execute("SELECT kod FROM subeler WHERE id <> ? AND kod IS NOT NULL", [haric or 0])}
    if (kod or "").strip():
        k_ = kod.strip().upper()
        if k_ in dolu:
            raise ValueError(f"“{k_}” kodu başka bir şubede kullanılıyor. Sözleşme numaraları karışmasın diye her şubenin kodu farklı olmalı.")
        return k_
    taban = (ad or "").strip()[:3].upper() or "SB"
    k_, i = taban, 2
    while k_ in dolu:
        k_, i = f"{taban}{i}", i + 1
    return k_


def sube_guncelle(con, sube_id, ad, okul_adi, kod, yapan):
    _yonetim_denetle(con, yapan, veri=True)
    eski = con.execute("SELECT sirket_id, ad, okul_adi, kod FROM subeler WHERE id = ?", [sube_id]).fetchone()
    if not eski:
        raise ValueError("Şube bulunamadı.")
    if not (ad or "").strip():
        raise ValueError("Şube adı boş olamaz.")
    if _ayni_ad(con, "subeler", ad, "AND sirket_id = ?", [eski["sirket_id"]], haric=sube_id):
        raise ValueError("Bu şirkette aynı adla başka bir şube var.")
    yeni_kod = _sube_kodu(con, kod, ad, haric=sube_id)
    con.execute("UPDATE subeler SET ad = ?, okul_adi = ?, kod = ? WHERE id = ?",
                [ad.strip(), (okul_adi or "").strip() or ad.strip(), yeni_kod, sube_id])
    gunluk(con, yapan, "Şube bilgisi değişti", ad.strip(), f"{eski['ad']} / {eski['okul_adi']} / {eski['kod']}",
           f"{ad.strip()} / {(okul_adi or '').strip() or ad.strip()} / {yeni_kod}")
    con.commit()


def _bagli_denetle(con, sirket_id, bagli_hesap_id):
    if not bagli_hesap_id:
        return
    b = con.execute("SELECT sirket_id, tur, aktif FROM hesaplar WHERE id = ?", [bagli_hesap_id]).fetchone()
    if not b or not b["aktif"] or b["tur"] != "banka":
        raise ValueError("POS'un bağlı olduğu hesap açık bir banka hesabı olmalı.")
    if b["sirket_id"] != sirket_id:
        raise ValueError("POS'un bağlı olduğu banka hesabı aynı şirkete ait olmalı.")


def hesap_bakiyesi(con, hesap_id):
    return con.execute("SELECT COALESCE((SELECT SUM(hesap_tutar) FROM hareketler WHERE hesap_id = ? AND iptal = 0), 0) + "
                       "COALESCE((SELECT SUM(karsi_tutar) FROM hareketler WHERE karsi_hesap_id = ? AND iptal = 0), 0)",
                       [hesap_id, hesap_id]).fetchone()[0]


def hesap_guncelle(con, hesap_id, yapan, ad, komisyon=None, valor_gun=None, bagli_hesap_id=None, luca_kod=None, aktif=True, kapali_onay=False):
    _yonetim_denetle(con, yapan, veri=True)
    h = con.execute("SELECT * FROM hesaplar WHERE id = ?", [hesap_id]).fetchone()
    if not h:
        raise ValueError("Hesap bulunamadı.")
    if not (ad or "").strip():
        raise ValueError("Hesabın adı boş olamaz.")
    if _ayni_ad(con, "hesaplar", ad, "AND sirket_id = ?", [h["sirket_id"]], haric=hesap_id):
        raise ValueError("Bu şirkette aynı adla başka bir hesap var.")
    if not aktif:
        if h["tur"] in ("cek", "verilen_cek"):
            raise ValueError("Çek hesapları kapatılamaz.")
        if h["tur"] == "kasa" and not con.execute("SELECT 1 FROM hesaplar WHERE sirket_id = ? AND tur = 'kasa' AND aktif = 1 AND id <> ?",
                                                  [h["sirket_id"], hesap_id]).fetchone():
            raise ValueError("Şirketin tek kasası kapatılamaz.")
        bakiye = hesap_bakiyesi(con, hesap_id)
        if bakiye:
            raise ValueError(f"Bakiyesi sıfır olmayan hesap kapatılamaz (bakiye {tl(bakiye)} TL). Önce virmanla boşaltın.")
        if con.execute("SELECT 1 FROM hesaplar WHERE bagli_hesap_id = ? AND aktif = 1", [hesap_id]).fetchone():
            raise ValueError("Bu hesaba bağlı POS hesabı var. Önce POS'un bağlı bankasını değiştirin.")
    pos = h["tur"] == "pos"
    if pos:
        _bagli_denetle(con, h["sirket_id"], bagli_hesap_id)
    yeni = [ad.strip(), float(komisyon or 0) if pos else 0, int(valor_gun or 0) if pos else 0, bagli_hesap_id if pos else None,
            (luca_kod or "").strip() or h["luca_kod"], 1 if aktif else 0]
    if aktif and yeni[4] and (str(yeni[4]).strip() != str(h["luca_kod"] or "").strip() or not h["aktif"]):
        _hesap_kodu_denetle(con, h["sirket_id"], yeni[4], hesap_id)
    kod_notu = kapali_kod_notu(con, h["sirket_id"], kapali_onay) if str(yeni[4] or "").strip() != str(h["luca_kod"] or "").strip() else ""
    con.execute("UPDATE hesaplar SET ad = ?, komisyon = ?, valor_gun = ?, bagli_hesap_id = ?, luca_kod = ?, aktif = ? WHERE id = ?", yeni + [hesap_id])
    ozet = lambda a, k, g, l, ak: f"{a}" + (f" · %{float(k or 0):g} · {int(g or 0)} gün" if pos else "") + f" · {l or ''}" + ("" if ak else " · kapalı")
    gunluk(con, yapan, "Hesap bilgisi değişti", ad.strip(), ozet(h["ad"], h["komisyon"], h["valor_gun"], h["luca_kod"], h["aktif"]),
           ozet(yeni[0], yeni[1], yeni[2], yeni[4], yeni[5]) + kod_notu)
    con.commit()


def sube_ekle(con, sirket_id, ad, okul_adi, kod, yapan):
    _yonetim_denetle(con, yapan, veri=True)
    if not (ad or "").strip():
        raise ValueError("Şube adı boş olamaz.")
    if _ayni_ad(con, "subeler", ad, "AND sirket_id = ?", [sirket_id]):
        raise ValueError("Bu şirkette aynı adla bir şube zaten var.")
    con.execute("INSERT INTO subeler (sirket_id, ad, okul_adi, kod) VALUES (?, ?, ?, ?)",
                [sirket_id, ad.strip(), (okul_adi or "").strip() or ad.strip(), _sube_kodu(con, kod, ad)])
    yeni = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    gunluk(con, yapan, "Şube eklendi", ad)
    con.commit()
    return yeni


HESAP_KOD_AYARI = {"kasa": "luca_kasa", "banka": "luca_banka", "pos": "luca_pos", "cek": "luca_cek", "verilen_cek": "luca_verilen_cek",
                   "kart_borcu": "luca_kart_borcu"}
ALT_HESAPLI_TURLER = ("banka", "pos", "kart_borcu")


def hesap_alt_kodu(con, sirket_id, tur):
    ana = str(ayar(con, HESAP_KOD_AYARI[tur]) or "").strip()
    if not ana:
        return None
    if tur not in ALT_HESAPLI_TURLER and not con.execute(
            "SELECT 1 FROM hesaplar WHERE sirket_id = ? AND aktif = 1 AND TRIM(luca_kod) = ?", [sirket_id, ana]).fetchone():
        return ana
    en = 0
    for (kod,) in con.execute("SELECT luca_kod FROM hesaplar WHERE sirket_id = ? AND luca_kod LIKE ?", [sirket_id, ana + ".%"]):
        kalan = str(kod).strip()[len(ana) + 1:]
        if kalan.isdigit():
            en = max(en, int(kalan))
    return f"{ana}.{en + 1:02d}"


def _hesap_kodu_denetle(con, sirket_id, kod, haric_id=None):
    diger = con.execute("SELECT ad FROM hesaplar WHERE sirket_id = ? AND aktif = 1 AND TRIM(luca_kod) = ? AND id <> ?",
                        [sirket_id, str(kod or "").strip(), haric_id or 0]).fetchone()
    if diger:
        raise ValueError(f"{str(kod).strip()} kodu bu şirkette “{diger['ad']}” hesabında kullanılıyor. Her hesap kendi alt hesap koduyla "
                         "izlenmelidir (ör. 102.01, 102.02); Luca'daki alt hesap kodunu yazın.")


def ortak_kodlu_hesaplar(con):
    return [(r["sirket"], r["kod"], r["adlar"].split("\x1f")) for r in con.execute(
        "SELECT s.ad AS sirket, TRIM(h.luca_kod) AS kod, group_concat(h.ad, char(31)) AS adlar FROM hesaplar h JOIN sirketler s ON s.id = h.sirket_id "
        "WHERE h.aktif = 1 AND COALESCE(TRIM(h.luca_kod), '') <> '' GROUP BY h.sirket_id, TRIM(h.luca_kod) HAVING COUNT(*) > 1 ORDER BY 1, 2")]


def hesap_ekle(con, sirket_id, tur, ad, yapan, komisyon=0.0, valor_gun=0, bagli_hesap_id=None, luca_kod=None):
    _yonetim_denetle(con, yapan, veri=True)
    if tur not in HESAP_TURLERI:
        raise ValueError("Geçersiz hesap türü.")
    if not (ad or "").strip():
        raise ValueError("Hesabın adı boş olamaz.")
    if _ayni_ad(con, "hesaplar", ad, "AND sirket_id = ?", [sirket_id]):
        raise ValueError("Bu şirkette aynı adla bir hesap zaten var.")
    if tur == "pos":
        _bagli_denetle(con, sirket_id, bagli_hesap_id)
    else:
        bagli_hesap_id = None
    kod = str(luca_kod or "").strip() or hesap_alt_kodu(con, sirket_id, tur)
    if kod:
        _hesap_kodu_denetle(con, sirket_id, kod)
    con.execute("INSERT INTO hesaplar (sirket_id, tur, ad, komisyon, valor_gun, bagli_hesap_id, luca_kod) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [sirket_id, tur, ad.strip(), komisyon or 0, valor_gun or 0, bagli_hesap_id, kod])
    yeni = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    gunluk(con, yapan, "Hesap eklendi", ad, None, HESAP_TURLERI[tur])
    con.commit()
    return yeni


def donem_etiketi(donem):
    return f"{int(donem)}–{str(int(donem) + 1)[2:]}"


def donem_bugun(gun=None):
    gun = gun or date.today()
    return gun.year if gun.month >= 9 else gun.year - 1


def kurus(deger):
    if deger is None or deger == "":
        return 0
    if isinstance(deger, bool):
        raise ValueError("Tutar okunamadı.")
    if isinstance(deger, int):
        return deger * 100
    if isinstance(deger, float):
        return int(round(deger * 100))
    s = (str(deger).strip().replace("TL", "").replace("TRY", "").replace("₺", "").replace(" ", "").replace(" ", ""))
    eksi = s.startswith("-") or s.endswith("-") or (s.startswith("(") and s.endswith(")"))
    s = s.strip("-()+")
    if not s:
        raise ValueError(f"Tutar okunamadı: {deger}")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        if re.fullmatch(r"\d+,\d+", s):
            s = s.replace(",", ".")
        else:
            raise ValueError(f"Tutar okunamadı (biçim belirsiz): {deger}")
    elif "." in s:
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
            s = s.replace(".", "")
        elif not re.fullmatch(r"\d+\.\d{1,2}", s):
            raise ValueError(f"Tutar okunamadı (biçim belirsiz): {deger}")
    if not re.fullmatch(r"\d+(\.\d+)?", s):
        raise ValueError(f"Tutar okunamadı: {deger}")
    from decimal import Decimal, ROUND_HALF_UP
    sonuc = int((Decimal(s) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if sonuc > 10 ** 15:
        raise ValueError(f"Tutar çok büyük: {deger}")
    return -sonuc if eksi else sonuc


_BIRLER_EKI = {1: "i", 2: "si", 3: "ü", 4: "ü", 5: "i", 6: "sı", 7: "si", 8: "i", 9: "u"}
_ONLAR_EKI = {1: "u", 2: "si", 3: "u", 4: "ı", 5: "si", 6: "ı", 7: "i", 8: "i", 9: "ı"}


def yuzde_iyelik(oran):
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


def tl(k, kurus_goster=True):
    k = int(k or 0)
    isaret, k = ("-" if k < 0 else ""), abs(k)
    if not kurus_goster:
        tam = (k + 50) // 100
        return f"{isaret if tam else ''}{tam:,}".replace(",", ".")
    tam = f"{k // 100:,}".replace(",", ".")
    return f"{isaret}{tam},{k % 100:02d}"


def tckn_gecerli(no):
    s = "".join(ch for ch in str(no or "") if ch.isdigit())
    if len(s) != 11 or s[0] == "0":
        return False
    r = [int(c) for c in s]
    if ((sum(r[0:9:2]) * 7) - sum(r[1:8:2])) % 10 != r[9]:
        return False
    return sum(r[:10]) % 10 == r[10]

def _salt_oku(yol, tablo, sorgu, hata_yut=True):
    yol = Path(yol)
    if not yol.exists():
        return []
    kc = sqlite3.connect(yol, timeout=15)
    try:
        if not kc.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [tablo]).fetchone():
            return []
        return kc.execute(sorgu).fetchall()
    except sqlite3.Error:
        if not hata_yut:
            raise
        return []
    finally:
        kc.close()


def sirket_vknleri(yol):
    return {str(v).strip() for v, in _salt_oku(yol, "sirketler", "SELECT vkn FROM sirketler") if v and str(v).strip().isdigit()}


def fatura_hareket_aylari(yol):
    sonuc = {}
    for u, t in _salt_oku(yol, "hareketler", "SELECT fatura_uuid, tarih FROM hareketler WHERE fatura_uuid IS NOT NULL AND iptal = 0", hata_yut=False):
        sonuc.setdefault(u, set()).add(str(t or "")[:7])
    return sonuc


def kapali_birim_aylari(yol, hata_yut=True):
    return {(b, a): z or "" for b, a, z in _salt_oku(yol, "kapali_aylar", "SELECT su.birim, k.ay, MIN(k.zaman) FROM kapali_aylar k "
                                                   "JOIN subeler su ON su.sirket_id = k.sirket_id WHERE su.birim IS NOT NULL "
                                                   "AND su.birim <> '' GROUP BY su.birim, k.ay", hata_yut=hata_yut)}


def fis_kapanislari(yol):
    subeler = _salt_oku(yol, "subeler", "SELECT sirket_id, birim FROM subeler WHERE birim IS NOT NULL AND birim <> ''", hata_yut=False)
    aylar = {(s, a): z or "" for s, a, z in _salt_oku(yol, "kapali_aylar", "SELECT sirket_id, ay, zaman FROM kapali_aylar", hata_yut=False)}
    kapali = {}
    for s, b in subeler:
        for (s_, a), z in aylar.items():
            if s_ == s:
                kapali[(b, a)] = max(z, kapali.get((b, a), ""))
    if not kapali:
        return {}, set(), {}
    acilan = set()
    if any(a[5:7] == "08" for _, a in kapali):
        hedefler = {h for h, in _salt_oku(yol, "gunluk", "SELECT DISTINCT hedef FROM gunluk WHERE islem = 'Ay kilidi açıldı'", hata_yut=False)}
        acilan = {(b, h.rsplit(" · ", 1)[1]) for s, b in subeler for h in hedefler if h and h.startswith(f"şirket #{s} · ")}
    islenen = {}
    for u, t, ft in _salt_oku(yol, "hareketler", "SELECT fatura_uuid, tarih, CASE WHEN fis_yerinde = 1 THEN NULL ELSE fatura_tarihi END FROM hareketler WHERE fatura_uuid IS NOT NULL AND "
                              "tur = 'alis_fatura' AND iptal = 0 AND iptal_id IS NULL", hata_yut=False):
        islenen.setdefault(u, set()).add(str(t or "")[:7] if ft else "")
    return kapali, acilan, islenen


def kapali_butce():
    bolum = None
    return bolum


def kapali_ay_listesi(yol):
    return [a for a, in _salt_oku(yol, "kapali_aylar", "SELECT DISTINCT ay FROM kapali_aylar ORDER BY ay DESC", hata_yut=False)]


def fatura_cari_durumu(yol, uuid):
    u = str(uuid or "").replace("'", "''")
    r = _salt_oku(yol, "hareketler", "SELECT substr(o.tarih, 1, 7), ko.zaman, substr(t.tarih, 1, 7), kt.ay, t.fatura_uuid, o.sirket_id, t.id FROM hareketler o "
                  "LEFT JOIN kapali_aylar ko ON ko.sirket_id = o.sirket_id AND ko.ay = substr(o.tarih, 1, 7) "
                  "LEFT JOIN hareketler t ON t.iptal_id = o.id AND t.iptal = 0 "
                  "LEFT JOIN kapali_aylar kt ON kt.sirket_id = t.sirket_id AND kt.ay = substr(t.tarih, 1, 7) "
                  f"WHERE o.fatura_uuid = '{u}' AND o.tur = 'alis_fatura' AND o.iptal = 0 AND o.iptal_id IS NULL "
                  "AND (ko.ay IS NOT NULL OR kt.ay IS NOT NULL)", hata_yut=False)
    if not r:
        yerinde = _salt_oku(yol, "hareketler", f"SELECT 1 FROM hareketler WHERE fatura_uuid = '{u}' AND tur = 'alis_fatura' AND fis_yerinde = 1 LIMIT 1", hata_yut=False)
        return {"yerinde": True} if yerinde else None
    ay, kapanis, ters_ay, ters_kapali, ters_uuid, sirket, ters_id = r[0]
    while ters_id:
        geri = _salt_oku(yol, "hareketler", f"SELECT id FROM hareketler WHERE iptal_id = {int(ters_id)} AND iptal = 0", hata_yut=False)
        if not geri:
            break
        son = _salt_oku(yol, "hareketler", "SELECT t.id, substr(t.tarih, 1, 7), t.fatura_uuid, k.ay FROM hareketler t LEFT JOIN kapali_aylar k ON k.sirket_id = "
                        f"t.sirket_id AND k.ay = substr(t.tarih, 1, 7) WHERE t.iptal_id = {int(geri[0][0])} AND t.iptal = 0", hata_yut=False)
        ters_id, ters_ay, ters_uuid, ters_kapali = son[0] if son else (None, None, None, None)
    return dict(sirket=sirket, ay=ay, kapanis=kapanis or "", ters_ay=ters_ay, ters_kapali=bool(ters_kapali), mizanda=bool(ters_uuid))


def fis_kodlarini_sabitle(ana_con):
    import bolumler
    mu = bolumler.yukle("muhasebe")
    if mu:
        mu.fis_kodlarini_sabitle(ana_con)


def fis_satir_kodlari(ana_con, df):
    import bolumler
    mu = bolumler.yukle("muhasebe") if vt.VERI_KLASORU.joinpath("kayit.db").exists() else None
    return mu._satir_kodlari(ana_con, df) if mu else None


def _var(con, tablo):
    return bool(con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [tablo]).fetchone())


def birim_hazir_mi(con):
    return _var(con, "subeler") and any(r[1] == "birim" for r in con.execute("PRAGMA table_info(subeler)"))


def _birim_sahipleri(con, ana, kart_yeter=False):
    import birim_ad
    bilinen = birim_ad.bilinen_vknler(ana)
    kart = {s: str(v or "").strip() for s, v in con.execute("SELECT id, vkn FROM sirketler")}
    onbellek = {}

    def bul(s, birim):
        if (s, birim) not in onbellek:
            aylar = {}
            alici = set().union(*aylar.values())
            onbellek[s, birim] = (next(iter(alici)) if len(alici) == 1 else kart.get(s) or None if not alici and (kart_yeter or kart.get(s) in bilinen) else None,
                                  {a: sorted(v) for a, v in aylar.items() if v} if len(alici) > 1 else None)
        return onbellek[s, birim]
    return bul


def birim_izleri(con, ana, anahtar, kart_yeter=False):
    sahip, sonuc = _birim_sahipleri(con, ana, kart_yeter), {}

    def ekle(tablo, yer, s, ad, n=1):
        if ad and vt.g.ad_anahtari(ad) == anahtar:
            sonuc[tablo, yer, s, ad] = sonuc.get((tablo, yer, s, ad), 0) + n
    for s, b, n in con.execute("SELECT sirket_id, birim, COUNT(*) FROM subeler WHERE birim IS NOT NULL GROUP BY 1, 2").fetchall():
        ekle("subeler", "şube bağı", s, b, n)
    for a, d in con.execute("SELECT anahtar, deger FROM ayar WHERE anahtar LIKE 'fatura_birimleri|%'").fetchall():
        for b in json.loads(d or "[]"):
            ekle("ayar", "hatırlanan şube seçimi", int(a.split("|")[1]), b)
    return [{"tablo": t_, "yer": y, "ad": ad, "vkn": sahip(s, ad)[0], "alici": sahip(s, ad)[1], "adet": n, "sirket": s, "kayit": True} for (t_, y, s, ad), n in sonuc.items()]


def birim_adlari(con):
    adlar = {(s, b) for s, b in con.execute("SELECT DISTINCT sirket_id, birim FROM subeler WHERE birim IS NOT NULL AND birim <> ''")}
    adlar |= {(int(a.split("|")[1]), b) for a, d in con.execute("SELECT anahtar, deger FROM ayar WHERE anahtar LIKE 'fatura_birimleri|%'") for b in json.loads(d or "[]") if b}
    return adlar


def birim_cakisan_aylar(con, eski, yeni, sirketler=None):
    return []


def birim_tasi(con, eski, yeni, sirketler=None):
    icinde = "" if sirketler is None else f" AND sirket_id IN ({', '.join(str(int(s)) for s in sirketler) or 'NULL'})"
    con.execute("UPDATE subeler SET birim = ? WHERE birim = ?" + icinde, [yeni, eski])
    for a, d in con.execute("SELECT anahtar, deger FROM ayar WHERE anahtar LIKE 'fatura_birimleri|%'").fetchall():
        liste = json.loads(d or "[]")
        if eski in liste and (sirketler is None or int(a.split("|")[1]) in sirketler):
            con.execute("UPDATE ayar SET deger = ? WHERE anahtar = ?",
                        [json.dumps(list(dict.fromkeys(yeni if b == eski else b for b in liste)), ensure_ascii=False), a])


def hareket_fatura_uuidleri(yol):
    return {u for u, in _salt_oku(yol, "hareketler", "SELECT DISTINCT fatura_uuid FROM hareketler WHERE fatura_uuid IS NOT NULL")}


def stoktaki_faturalar(yol):
    stokta = {r[0] for r in _salt_oku(yol, "st_hareket", "SELECT DISTINCT kaynak FROM st_hareket WHERE tur IN ('alis', 'alis_iade') AND kaynak IS NOT NULL",
                                      hata_yut=False)}
    return stokta | {r[0] for r in _salt_oku(yol, "ym_fatura_bag", "SELECT DISTINCT fatura_uuid FROM ym_fatura_bag WHERE iptal = 0", hata_yut=False)}


def son_gunluk_zamani():
    kc = baglan()
    try:
        return kc.execute("SELECT MAX(zaman) FROM gunluk").fetchone()[0]
    finally:
        kc.close()


def aktif_sirket_adlari():
    kc = baglan()
    try:
        return [r[0] for r in kc.execute("SELECT ad FROM sirketler WHERE aktif = 1 ORDER BY ad")]
    finally:
        kc.close()


STOK_GERI_AL_IPUCU = "Önce stok girişini geri alın (Stok › Faturadan giriş › “Stok girişini geri al”)."


def stok_engeli_iletisi(fatura_no):
    return (f"{fatura_no} numaralı faturanın satırları stoğa alınmış. Faturayı reddedildi / iptal diye işaretlemeden önce stok girişini geri alın "
            "(ürün stoğu: Stok › Faturadan giriş › “Stok girişini geri al”; yemekhane: Yemekhane › Fatura karşılaştırma › “Eşleşmeyi geri al”); "
            "sonra durumu yeniden kaydedin.")


def aktif_kullanici_var(yol):
    return bool(_salt_oku(yol, "kullanicilar", "SELECT 1 FROM kullanicilar WHERE aktif = 1 LIMIT 1", hata_yut=False))
