#!/usr/bin/env python3
"""Okulist – tek komutla derleme ve doğrulama. Proje kök klasöründen çalıştırın:

    program\\.venv\\Scripts\\python.exe derle.py            (her şey)
    program\\.venv\\Scripts\\python.exe derle.py --hizli    (arayüz testleri ve program testleri atlanır)

Adımlar:
  1. Planlama: ders planı kütüphanesi (planlama/web/plan_lib.json)
  2. Planlama: tek dosyalık uygulama (planlama/web/Kayit_Ucreti_Planlama.html)
  3. Dondurulmuş başvuru testi: motor ↔ eski Excel sonuçları (sc_*.json; beklenen 281.193 karşılaştırma, 0 fark)
  4. Planlama arayüz testleri (jsdom)
  5. Uygulamayı programın şablonuna kopyalama (program/sablon/Kayit_Ucreti_Planlama.html)
  6. Program testleri (program/acik_acilis_testi.py ve program/*_testler.py, geçici veritabanıyla)

Excel gerekmez. Herhangi bir adım başarısız olursa derleme durur ve şablon güncellenmez.
"""
import os, re, shutil, subprocess, sys, time

KOK = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(KOK, 'planlama')
PROG = os.path.join(KOK, 'program')
PY = sys.executable
HIZLI = '--hizli' in sys.argv
UI_TESTLERI = ('test_kayitli_v12_ui.js', 'test_ik_birlesme_ui.js', 'test_ik_kart_ui.js', 'test_ik_saat_ui.js', 'test_ek_ders_gider.js', 'test_ek_ders_gider_ui.js', 'test_ek_ders_bordro.js', 'test_ek_ders_bordro_ui.js', 'test_kulup_mahsup.js', 'test_kulup_mahsup_ui.js', 'test_personel_yapistir_ui.js', 'test_ik_ekders_ui.js', 'test_kulup_norm_dosya_ui.js', 'test_karar_v12j_ui.js', 'test_sinif_ozel_ui.js', 'test_eksik_giris_ui.js', 'test_dayanaksiz_ui.js', 'test_ornek_yer_tutucu_ui.js', 'test_kapsam_v12_ui.js', 'test_giris_kontrol_ui.js', 'test_tumevarim_ui.js', 'test_ui.js', 'test_plan_ui.js', 'test_share.js', 'test_senaryo_ui.js', 'test_giris_ui.js',
               'test_fatura_ui.js', 'test_nakit_ui.js', 'test_satis_ui.js', 'test_gider_ui.js', 'test_paket_ui.js', 'test_plan_aktar_ui.js', 'test_kesinlesme_ui.js', 'test_kadro_ui.js', 'test_sekme_yapistir_ui.js', 'test_depo_ui.js', 'test_amortisman_ui.js', 'test_yatirim_26x_ui.js', 'test_asgari_2027_ui.js', 'test_v119_ui.js', 'test_v12_ui.js', 'test_tur2_ui.js', 'test_tur5_ui.js', 'test_tur6_ui.js', 'test_tur7_ui.js', 'test_ig_sabit_ui.js', 'test_inceleme_ui.js', 'test_cinsiyet_ui.js', 'test_ucretli_ui.js', 'test_saat_duzeni_ui.js', 'test_nobet_oneri_ui.js', 'test_giris_sinifi_ui.js', 'test_marj_ui.js', 'test_ek_takvim_ui.js', 'test_zam_ayi_ui.js', 'test_yil_etiket_ui.js', 'test_veli_donem_ui.js', 'test_gosterge_ui.js', 'test_ortak_saat_ui.js', 'test_native_ui.js', 'test_paket_karar_ui.js', 'test_gosterge_uygula_ui.js', 'test_pers_sabit_ui.js', 'test_pers_temizle_ui.js', 'test_kira_ui.js', 'test_filtre_ui.js', 'test_takviye_ui.js', 'test_tavan_ui.js', 'test_etut_kural_ui.js', 'test_alt_sinir_ui.js', 'test_tek_oran_ui.js', 'test_kitap_oran_ui.js', 'test_norm24_ui.js', 'test_cins_varsayilan_ui.js', 'test_ing_iki_satir_ui.js', 'test_norm_aktar_ui.js', 'test_gorev_varsayilan_ui.js', 'test_zam_sayisi_ui.js', 'test_mizan_duzeltme_ui.js', 'test_mizan_eski_kayit_ui.js', 'test_de_ad_ui.js', 'test_gider_endeks.js', 'test_gider_endeks_ui.js', 'test_gider_model.js', 'test_ik_personel_ui.js', 'test_senaryo_tam_sayi_ui.js')
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
t0 = time.time()


def _yalniz_temizlik_hatasi(cikti):
    """Çıktıdaki hata izleri yalnız Windows'ta geçici klasörün silinememesinden mi? (dosya hâlâ açık – WinError 32; test sonucu etkilenmez)"""
    parcalar = cikti.split('Traceback (most recent call last):')[1:]
    return bool(parcalar) and all(('WinError 32' in x or 'PermissionError' in x) and ('tempfile' in x or 'rmtree' in x) for x in parcalar)


def calistir(cmd, ad, klasor, gerekli=None, kuyruk=1, sessiz=False):
    if not sessiz:
        print(f'▶ {ad}', flush=True)
    ortam = dict(os.environ, PYTHONIOENCODING='utf-8')
    p = subprocess.run(cmd, cwd=klasor, capture_output=True, text=True, encoding='utf8', errors='replace', env=ortam)
    cikti = (p.stdout or '') + (p.stderr or '')
    # 24.11.2026: yalnız geçici klasör temizliğindeki Windows kilit hatası derlemeyi kırmaz
    if p.returncode != 0 or ('Traceback' in cikti and not _yalniz_temizlik_hatasi(cikti)) or (gerekli and gerekli not in cikti):
        if sessiz:
            print(f'▶ {ad}')
        print(cikti[-3000:]); print(f'✗ HATA: {ad}'); sys.exit(1)
    for satir in [s for s in cikti.strip().split('\n') if s.strip()][-kuyruk:] if kuyruk else []:
        print('   ' + satir[:200])
    return cikti


def test_sonucu(cikti):
    """Test dosyasının sonucu: “82 / 82 test geçti” ya da geçmeyen varsa / sonuç yoksa None. Dosya birden çok sonuç satırı yazabilir: hepsine
    bakılır, sonuncusu döner."""
    satirlar = list(re.finditer(r'(\d+) / (\d+) test geçti', cikti))
    if not satirlar or any(m.group(1) != m.group(2) for m in satirlar) or satirlar[-1].group(2) == '0':
        return None
    return satirlar[-1].group(0)


def surum_notu_denetimi():
    """Uzun testlerden önce: her sürüm notunun geçerli bir tarihi (YYYY-AA-GG) olmalı; boş tarih program testlerini durdurur."""
    import json
    from datetime import date
    with open(os.path.join(PROG, 'sablon', 'surum_notlari.json'), encoding='utf-8') as f:
        notlar = json.load(f)
    for surum, n in notlar.items():
        try:
            date.fromisoformat(n['tarih'])
        except (KeyError, TypeError, ValueError):
            print(f'✗ HATA: sürüm notları – {surum} kaydının tarihi boş ya da yanlış (program/sablon/surum_notlari.json)'); sys.exit(1)


surum_notu_denetimi()
calistir([PY, 'web/plan_lib.py'], 'ders planı kütüphanesi', PLAN)
calistir([PY, 'web/build_html.py'], 'planlama uygulaması (HTML)', PLAN)


def sayfa_denetimi():
    """Kaynağı commit edilmiş ama derlenmiş sayfası yenilenmemiş depo derlenmez (V.1.2): depodaki sayfa kaynağın gerisinde kalırdı.
    Kaynakta commit edilmemiş değişiklik varken (geliştirme) denetlenmez; bu derleme sayfayı aşağıda yeniler. Açık kopyada (araçları yok) çalışmaz."""
    if not os.path.exists(os.path.join(KOK, 'araclar', 'acik_kopya.py')) or not os.path.exists(os.path.join(KOK, '.git')):
        return
    try:
        d = subprocess.run(['git', 'status', '--porcelain', '--', 'planlama/web'], cwd=KOK, capture_output=True, text=True, encoding='utf8', errors='replace')
    except OSError:
        return
    if d.returncode == 0 and not d.stdout.strip():
        calistir([PY, 'web/build_html.py', '--denetle'], 'depodaki planlama sayfası kaynakla aynı mı', PLAN, gerekli='sayfa kaynakla aynı')


sayfa_denetimi()
calistir(['node', 'web/test_engine.js'], 'dondurulmuş başvuru testi (motor ↔ eski Excel sonuçları)', PLAN,
         gerekli='GENEL: karşılaştırma 281193 sorunlu 0')
if not HIZLI:
    if os.path.isdir(os.path.join(PLAN, 'tests', 'node_modules')):
        for t in UI_TESTLERI:
            calistir(['node', f'tests/{t}'], f'arayüz testi: {t}', PLAN, gerekli='GEÇTİ')
    else:
        print('✗ HATA: arayüz testleri için önce  cd planlama\\tests ; npm install  çalıştırın'); sys.exit(1)

kaynak = os.path.join(PLAN, 'web', 'Kayit_Ucreti_Planlama.html')
hedef = os.path.join(PROG, 'sablon', 'Kayit_Ucreti_Planlama.html')
shutil.copyfile(kaynak, hedef)
print(f'▶ şablon güncellendi: program/sablon/Kayit_Ucreti_Planlama.html ({os.path.getsize(hedef) // 1024} KB)')

if not HIZLI:
    sys.path.insert(0, PROG)
    import bolumler
    c = calistir([PY, 'acik_acilis_testi.py'], 'Okulist Analiz açılış testi', PROG, kuyruk=1)
    if not test_sonucu(c):
        print(c[-3000:]); print('✗ HATA: program testlerinden geçmeyen var'); sys.exit(1)
    # 24.11.2026: birbirine bağlı olmayan test dosyaları (her biri kendi geçici klasöründe) aynı anda çalışır;
    # sayfa testleri (Streamlit AppTest) yine sırayla.
    from concurrent.futures import ThreadPoolExecutor
    PARALEL = (('gruplama_testler.py', 'alış faturası gruplama kuralları (27.11.2026)'),
               ('saglamlik_testler.py', 'bozuk / şifreli dosya, geçersiz tarih, tutar denetimi (28.11.2026)'),
               ('sube_liste_testler.py', 'şube listesiyle geçmiş alış faturalarını ayırma (09.12.2026)'),
               )
    # Okulist Analiz açık kopyası (14.12.2026): ücretli bölümün dosyası olmayan kurulumda o bölüme bağlı test dosyası hata sayılmaz, atlanır.
    # Hangi testin hangi bölüme bağlı olduğu kaynaktan okunur (bolumler.dosya_bolumleri: içe aktardığı ücretli modüller).
    _atlanan = [d for d, _ in PARALEL if not os.path.exists(os.path.join(PROG, d)) or not bolumler.test_calisir(d, PROG)]
    if _atlanan:
        print(f'   (bu kurulumda bölümü olmadığı için atlanan test dosyaları: {", ".join(_atlanan)})')
    PARALEL = tuple((d, a) for d, a in PARALEL if d not in _atlanan)
    print(f'▶ {len(PARALEL)} test dosyası aynı anda çalışıyor …', flush=True)
    with ThreadPoolExecutor(max_workers=4) as havuz:
        isler = [(dosya, ad, havuz.submit(calistir, [PY, dosya], ad, PROG, None, 0, True)) for dosya, ad in PARALEL]
        for dosya, ad, is_ in isler:
            c = is_.result()
            gecen = test_sonucu(c)
            if not gecen:
                print(c[-3000:]); print(f'✗ HATA: {dosya} testlerinden geçmeyen var'); sys.exit(1)
            print(f'   ✓ {ad}: {gecen}', flush=True)

if not HIZLI:
    # 24.11.2026: bütün testlerin geçtiği kaynak durumu damgalanır (.derle_gecti).
    sys.path.insert(0, os.path.join(KOK, 'araclar'))
    import kaynak_ozeti
    with open(os.path.join(KOK, '.derle_gecti'), 'w', encoding='utf-8') as f:
        f.write(kaynak_ozeti.ozet() + '\n')
print(f'\n✔ Tamam ({time.time() - t0:.0f} sn){" – hızlı kip: arayüz ve program testleri atlandı" if HIZLI else ""}')
