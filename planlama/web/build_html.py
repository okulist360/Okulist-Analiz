"""Tek dosyalık planlama uygulamasını (web/Kayit_Ucreti_Planlama.html) üretir. planlama/ klasöründen çalıştırılır.
Excel'e bağımlılık yoktur: yardım tabloları web/yardim_icerik.json dosyasından okunur (eski Excel kılavuzundan donduruldu)."""
import json, os, re, sys, html
_yol = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = _yol[0] if _yol else 'web/Kayit_Ucreti_Planlama.html'
SABLON = '../program/sablon/Kayit_Ucreti_Planlama.html'
rd = lambda p: open(p, encoding='utf8').read()
engine, css, core, views = rd('web/engine.js'), rd('web/style.css'), rd('web/app_core.js'), rd('web/app_views.js') + '\n' + rd('web/app_norm.js') + '\n' + rd('web/app_ozet.js') + '\n' + rd('web/app_ozel.js')   # app_norm.js: Norm Kadro İngilizce satırları, dışarı / içeri alma (11.12.2026)
D = json.load(open('web/defaults_state.json', encoding='utf8'))
# Açıklanan asgari ücret tek değerdir: beyanname tarafındaki brüt (program/muhtasar.py ACIKLANAN_ASGARI) ile planlamanın neti tutmazsa derleme durur
_asg = re.search(r'^ACIKLANAN_ASGARI = \{(\d{4}): ([\d.]+)\}', rd('../program/muhtasar.py'), re.M)
if not _asg or int(_asg[1]) != D['meta']['butceYili'] or round(float(_asg[2]) * (1 - D['params']['sgkIsci']), 2) != D['params']['asgOcak1']:
    sys.exit('HATA: açıklanan asgari ücret program/muhtasar.py (ACIKLANAN_ASGARI, brüt) ile web/defaults_state.json (asgOcak1, net) arasında tutmuyor')
D['params']['ekUcretYeni'] = None; D['params']['ekUcretSonraki'] = None
for p in D['personel']: p['yeniNetOverride'] = None; p['sonrakiNetOverride'] = None; p['zamAyiOverride'] = None; p['zamSayisiOverride'] = None
D['mizan'] = []
Sm = json.load(open('web/sc_normal.json', encoding='utf8'))['state']
Sm['params']['ekUcretYeni'] = None; Sm['params']['ekUcretSonraki'] = None
for p in Sm['personel']: p['yeniNetOverride'] = None; p['sonrakiNetOverride'] = None; p['zamAyiOverride'] = None; p['zamSayisiOverride'] = None
Sm['mizan'] = []; Sm['meta']['okul'] = 'Örnek Okul'
if Sm['meta']['butceYili'] == D['meta']['butceYili']: Sm['params']['asgOcak1'] = D['params']['asgOcak1']      # örnek veride de açıklanan asgari ücret
Sm['params']['gvLimit1'] = list(D['params']['gvLimit1'])      # ve vergi dilimi beklentisi (24.12.2026)
# İşletme Giderleri yer tutucuları (17.12.2026): sc_normal'de ig satırlarının C sütunu 50.000, 51.000 … (Excel başvurusunun
# deneme tutarları). Örnek veride bunlar satırı “elle” yapıyordu; sonradan aktarılan fatura / mizan verisi o satırlarda hiç kullanılmıyordu. Örnek
# veride satırlar boş kalır, aynı tutarlar örnek MİZAN satırı olarak gelir (örneğin sonuçları değişmez); planlama, kayıtlı çalışmada ve veri
# aktarımında bu dizinin birebir aynısını temizler (ORNEK_IG). sc_normal başvurusu değişmez.
ORNEK_IG = {str(_r['kod']): _r['c'] for _r in Sm['ig'] if _r.get('tip') == 'veri' and _r.get('c') is not None}
Sm['mizan'] = [{'kod': str(_r['kod']), 'ad': _r.get('ad'), 'c': _r['c'], 'd': None, 'e': None, 'da': None, 'ea': None}
               for _r in Sm['ig'] if _r.get('tip') == 'veri' and _r.get('c') is not None]
for _r in Sm['ig']:
    if _r.get('tip') == 'veri':
        for _k in ('c', 'd', 'e', 'da', 'ea'): _r[_k] = None
Sm.setdefault('ui', {})['ornekVeri'] = True            # “Örnek veri yüklü” şeridi (bayrak; okul adına bakılmaz) – gerçek veri aktarılınca kalkar
D['params']['igTemizSurum'] = 1; Sm['params']['igTemizSurum'] = 1   # yer tutucu onarımı yeni çalışmada ve örnek veride gerekmez
# işletme gideri tahmini enflasyon + öğrenci endeksiyle (17.12.2026); yeni çalışmada ve örnek veride geçiş notu çıkmaz
for _x in (D, Sm): _x['params']['giderYontem'] = 'endeks'; _x['params']['giderSurum'] = 1
Sm.setdefault('ui', {})['tahminKapat'] = True   # örnek veride “güncel tahminlerden farklı” uyarısı çıkmaz (26.11.2026)
Sm['params']['fiyatKurali'] = 'mebbis'   # örnek veri varsayılan türü gösterir: Ücret Esaslı (karar 12.12.2026; önce tek paket)
Sm['params']['etutKurali'] = 'tavan'; Sm['params']['fiyatSurum'] = 3   # fiyat politikası 2 (karar 09.12.2026): etüt her sınıfta kendi MEB tavanından
D['params']['etutKurali'] = 'tavan'; D['params']['fiyatSurum'] = 3
D['params']['kitapUygulamaOran'] = None; Sm['params']['kitapUygulamaOran'] = None
D['ucret']['kitapUyg'] = [None] * 9; Sm['ucret']['kitapUyg'] = [None] * len(Sm['ucret']['karar'])   # kitap uygulama fiyatı sütunu (11.12.2026); oran boş = maliyetten
D['params']['yemekArtisYok'] = 0; Sm['params']['yemekArtisYok'] = 0   # “Hedef aşılırsa yemeğe artış yapılmaz” (karar 09.12.2026) varsayılan kapalı
Sm['params']['ortaokulAyri'] = 0
D['norm']['native']['ikiSatir'] = 1   # İngilizce iki ayrı satır (11.12.2026): yeni çalışmada geçiş notu çıkmaz
# ortaokulda kız ve erkek ayrı şube varsayılan işaretli (karar 11.12.2026); örnek veride 5.–8. sınıf 4 şube (2 kız + 2 erkek), 36 kız / 39 erkek.
# sc_normal başvurusu değişmez (seçenek yok = kapalı)
for _st in (D, Sm):
    _st['params']['cinsiyetAyri'] = 1; _st['params']['cinsSurum'] = 2
for _r in Sm['ogr']:
    if _r.get('kademe') == 'Ortaokul': _r['sube'] = 4; _r['kiz'] = 36; _r['kizSube'] = 2
# norm görev varsayılanları (karar 11.12.2026): yeni çalışmada yeni değerler; örnek veride kayıtlı çalışmayla aynı kural (görevin değişen
# alanlarının hepsi eski varsayılandaysa). sc_normal başvurusu değişmez
_GOREV_DEGISIM = json.loads('''{"Kurumsal İletişim Sorumlusu": {"olcut": [0, 1]}, "Destek Hizmetleri Sorumlusu": {"olcut": [0, 1]},
  "D. Eğitimi Öğretmeni Erkek": {"yontem": ["Ders saati", "Öğrenci"], "olcut": [20, 25], "dagitim": ["Branş saatleri", "Ortaokul erkek"]},
  "D. Eğitimi Öğretmeni Hanım": {"yontem": ["Ders saati", "Öğrenci"], "olcut": [20, 25], "dagitim": ["Branş saatleri", "Ortaokul erkek dışı"]},
  "Rehber Öğretmen": {"olcut": [300, 250]},
  "Mali İşler Personeli": {"yontem": ["Sabit", "Öğrenci"], "olcut": [0, 300]},
  "Kurumsal İletişim Personeli": {"yontem": ["Sabit", "Öğrenci"], "olcut": [0, 400]},
  "Danışma Personeli / Sekreter": {"yontem": ["Sabit", "Öğrenci"], "olcut": [0, 250]},
  "Öğrenci İşleri / Memur": {"olcut": [2, 1]}, "Hizmetli / Temizlik Personeli": {"olcut": [5, 6]},
  "Güvenlik (Gece) Personeli": {"olcut": [1, 0]}, "Çay Ocağı Personeli": {"olcut": [0, 1]}, "Bulaşık Personeli": {"olcut": [0, 1]}}''')
# D. Eğitimi yazımı (karar 15.12.2026): örnek veri sc_normal'den gelir (başvuru dosyası değişmez); adlar burada çevrilir, yeni çalışma
# defaults_state.json'da zaten yeni adla. Planlamadaki DE_AD_CEVIRI ile aynı tablo; params.deAdSurum 2 = çeviri yapıldı.
_DE_AD = {'Değerler Eğitimi Öğretmeni Erkek': 'D. Eğitimi Öğretmeni Erkek', 'Değerler Eğitimi Öğretmeni Hanım': 'D. Eğitimi Öğretmeni Hanım'}
for _st in (D, Sm):
    for _g in _st['norm']['gorevler']:
        _g['ad'] = _DE_AD.get(_g.get('ad'), _g.get('ad'))
    for _c in _st['norm']['cizelge'] + ([_st['norm']['native']] if isinstance(_st['norm'].get('native'), dict) else []):
        for _k in ('okutan1', 'okutan2', 'okutan3', 'okutan3E'):
            if _k in _c: _c[_k] = _DE_AD.get(_c[_k], _c[_k])
        if _c.get('ders') == 'D. Eğitimi (Değerler Eğitimi)': _c['ders'] = 'D. Eğitimi'
    for _p in _st.get('personel') or []:
        if isinstance(_p, dict) and 'gorev' in _p: _p['gorev'] = _DE_AD.get(_p['gorev'], _p['gorev'])
    _st['params']['deAdSurum'] = 2
for _st in (D, Sm):
    for _g in _st['norm']['gorevler']:
        _dg = _GOREV_DEGISIM.get(_g.get('ad'))
        if _dg and all(_g.get(k) == v[0] for k, v in _dg.items()):
            for k, v in _dg.items(): _g[k] = v[1]
    _st['params']['gorevSurum'] = 2
    _st['params']['kiraSurum'] = 2
    _st['params']['dilimKurali'] = 'enflasyon'
# kişi bazlı görevlerin elle birim maliyeti (24.12.2026): eski varsayılanlar boşalır, motor hesaplar; örnek veride yeni çalışmayla aynı
_BIRIM = {_g['ad']: _g['birim'] for _g in D['norm']['gorevler'] if _g.get('ad')}
for _g in Sm['norm']['gorevler']:
    if _g.get('ad') in _BIRIM and _BIRIM[_g['ad']] is None: _g['birim'] = None
for _st in (D, Sm): _st['params']['birimKurali'] = 'hesapla'; _st['params']['indirimKurali'] = 'sinirla'; _st['params']['adsizKurali'] = 'sayilmaz'; _st['params']['bursKurali'] = 'toplam'; _st['params']['ogrTabanKurali'] = 'toplam'; _st['params']['mezunOgr'] = None; _st['params']['nakitOncesi'] = 'ekle'; _st['params']['veliKurali'] = 'secim'; _st['params']['tahsilKurali'] = 'kkeg'; _st['params']['ayrilisKurali'] = 'faturasiz'; _st['params']['ekDersKurali'] = 'bordro'; _st['params']['ekDersMahsup'] = 'dus'
# branş öğretmeni ölçütü 22 → 24 (karar 11.12.2026; D. Eğitimi 20 kalır); sc_normal başvurusu değişmez
for _st in (D, Sm):
    for _g in _st['norm']['gorevler']:
        if _g.get('yontem') == 'Ders saati' and _g.get('olcut') == 22: _g['olcut'] = 24
    _st['params']['normSurum'] = 2
# Faiz yerine vade dili (karar 14.12.2026): örnek veride satır adları; sc_normal başvurusu
# değişmez, kullanıcının kaydedilmiş planındaki adlar da değişmez . Yeni çalışmanın adları defaults_state.json'da.
_VADE_ADLARI = {'Faiz (banka vadeli) gelirleri': 'Vade gelirleri (banka)', 'Banka faiz ve komisyonları': 'Banka vade farkı ve komisyonları'}
for _r in Sm['params'].get('digerGelir') or []:
    _r['ad'] = _VADE_ADLARI.get(_r.get('ad'), _r.get('ad'))
for _r in Sm.get('ig') or []:
    _r['ad'] = _VADE_ADLARI.get(_r.get('ad'), _r.get('ad'))
Sm['params']['ekUcret'] = 186           # güncel ek ders saat ücreti (karar 07.12.2026; sc_normal Excel başvurusunda 180 kalır)
Sm['params']['takUcret'] = 650          # takviye ders saat ücreti (karar 09.12.2026; yalnız yeni çalışma ve örnek veri)
# takviye ders yalnız ortaokulun son sınıfında (karar 09.12.2026); sc_normal başvurusu değişmez
_tak = max(i for i, r in enumerate(Sm['ogr']) if r.get('kademe') == 'Ortaokul')
for _i, _r in enumerate(Sm['ogr']):
    if _i != _tak: _r['takviyeAlan'] = None
Sm['params'].update(ekTakvim='enflasyon', ekArtis=None, takArtis=None)   # ek ders ücreti takvimi (09.12.2026): örnek veri yeni kuralla
Sm['params'].update(hedefMarj=0.2, yemekMarj=0.2, kitapMarj=0.5)   # hedef kâr oranları (karar 09.12.2026; yeni çalışma ve örnek veri)
Sm['params'].update(enflasyon=0.27, enflasyon2=0.4)   # yıllık enflasyon tahmini: bütçe yılı %27, sonraki yıl %40 (karar 12.12.2026; 09.12'de %29,5 idi – o oran MEB dayanağı (ÜFE + TÜFE) / 2'dir)

# ---- yardım içeriği (kılavuz metinlerinden)
CAP = json.load(open('web/yardim_icerik.json', encoding='utf8'))
e = html.escape
def table(headers, rows, cls=''):
    t = '<div class="tw"><table><thead><tr>' + ''.join(f'<th>{e(h)}</th>' for h in headers) + '</tr></thead><tbody>'
    for r in rows:
        if len(r) == 1: t += f'<tr class="sec"><td colspan="{len(headers)}">{e(r[0])}</td></tr>'
        else: t += '<tr>' + ''.join(f'<td>{e(str(c))}</td>' for c in r) + '</tr>'
    return t + '</tbody></table></div>'
hm = [r for r in CAP['Hesaplama Mantığı']['rows'] if not (len(r) == 2 and r[0] in ('Baskı', 'Mizan eşleştirme'))]
idx = next(k for k, r in enumerate(hm) if len(r) == 2 and r[0] == 'Dağıtım ve kalem')
hm.insert(idx + 1, ('Mizan eşleştirme', 'Mizan sayfasına yapıştırılan satırlar (Okulist Analiz programı Bütçe Tablosu ya da mizan; 7 sütun: kod, ad, geçen yıl tam dönem, geçen yıl Eylül–Kasım, bu yıl Eylül–Kasım, geçen yıl Ağustos, bu yıl Ağustos), hesap kodunun İşletme Giderleri’ndeki koduyla başlamasına göre toplanır (740.03.001 → 740.03; 255.01 → 255). Beş tutar sütunu ilgili İşletme Giderleri sütunlarına gider; iade (eksi) tutarlar düşülür; hücreye elle yazılan değer yapıştırılanın önüne geçer. Eşleşmeyen satırlar işaretlenir ve Özet’te uyarı verir. Okulist Analiz verisi yüklüyse mizan programdan dolar ve İşletme Giderleri mizanın özetinden beslenir; mizanda elle düzeltilen (ya da elle eklenen) satırın hesap kodunda yalnız düzeltmenin farkı eklenir (gerçekleşen + Δ bu yıl Eylül–Kasım, geçen dönem + Δ tam dönem, kalan aylar + Δ tam dönem − Δ geçen yıl Eylül–Kasım; büyüme ve tek seferlik işareti faturadan). Düzeltilen hücre sarı görünür, satırdaki düğmeyle programdan gelen değere dönülür; program verisi yeniden yüklenince düzeltmeler korunur.'))
kar = [r for r in CAP['Kararlar']['rows'] if r[1] not in ('Biçim', 'Paket yapısı', 'Geçerli kriter')] + [('X', 'Uygulama', 'Çalışma tek dosyalık bir web uygulamasıdır; tarayıcıda çevrimdışı çalışır, veriler bilgisayarda kalır. Hesap kuralları 2026’ya kadar Excel modeliyle birebir doğrulanmıştır; Excel çıktısı üretilmez. Son hali ve son varsayımlar geçerli kriterlerdir.'), ('X', 'Fiyat politikası (tek paket)', 'Fiyat grupları: Anaokulu; İlkokul + Ortaokul (seçenekle Ortaokul ayrı). Grup başına tek paket (Eğitim + Etüt + Yemek). Eğitim kendi MEB tavanından; Etüt, Eğitim + Etüt’ü kademenin ortak tutarına tamamlar (İlkokul ve Ortaokul ayrı); Yemek = paket − eğitim − etüt, yemek maliyeti + kârının altına inmez. Kullanılmayan tavan sonraki yıllara taşınmadığı için eğitim tavandan alınır; fark yemekte dengelenir. Anaokulundan 1. sınıfa geçen öğrenci yeni kayıt gibi fiyatlanır.'), ('X', 'Gider tahmini (fatura verisi)', 'Bu yılın beklenen gideri Okulist Analiz programında hesaplanır: bu dönemin gerçekleşen ayları + geçen dönemin kalan ayları × (1 + kalemin son 12 aylık değişimi; verisi az ya da olağan dışıysa kurum geneli). Planlamada tek sütun olarak gelir; bütçe yılı tutarı = × (1 + enflasyon).'), ('X', 'Kolay veri girişi (yalnız web)', 'Öğrenci ekranı ayrıntılı girişle açılır; isteyen “Basit giriş”e geçer: sınıf başına yenileme ve yeni kayıt toplamı girilir, kayıt dönemlerine dağılım ve indirim / muafiyet adetleri okul geneli girilip sınıflara dağıtılır. Personelde görev seçilince boş sınıf, çalışma türü ve maaşa dahil ders saati dolar; branş ders saatleri ders planından dağıtılabilir. Varsayımlar’da her yıl değişen parametreler tek kartta toplanmıştır. Norm Kadro ve İşletme Giderleri’nde kullanılmayan satırlar gizlenebilir. Başlangıç ekranı eksik zorunlu verileri listeler.')]
kar = [(str(i + 1), r[1], r[2]) for i, r in enumerate(kar)]
kon = CAP['Kontroller']['rows'] + [
    ('–', 'Sınır dışı değer yazılmış kutu', 'Başlangıç’taki ya da Sonuç (ayrıntı) › Kontroller’deki bağlantıyla ekrana gidin; kırmızı kutunun üzerine gelince neden sınır dışı olduğu yazar. Elle eksi gider yazılamaz (faturadan ya da mizandan gelen iade fazlası geçerlidir). Düzeltilmeden kâr / zarar gösterilmez.'),
    ('–', 'Okunamayan değer yazılmış kutu', 'Kutu yazdığınız metni kırmızı gösterir; sayı yazın (nokta binlik, virgül ondalık). Düzeltilmeden kâr / zarar gösterilmez, plan dosyası üretilmez.'),
    ('–', 'Oran kutusuna %1’in altında değer yazılmış', 'Kutuya yüzde yazılır: %27 için 27 (0,27 değil). “%27 yap” düğmesi düzeltir; değer gerçekten bu kadar küçükse “Doğru” deyin.'),
    ('–', 'Kayıt dönemi tarihleri boş, ters ya da bütçe yılına uymuyor', 'Varsayımlar › Kayıt dönemleri tarihlerini düzeltin; taksit ayları ve 1 Eylül nakdi bu tarihlerden bulunur.'),
    ('–', 'Yazım hatası olabilecek ücret / maaş / gider', 'Ücrette aynı kademenin, maaşta aynı personel sınıfının ortancasından üç kattan; giderde programın tahmininden ya da üç aylık gerçekleşenden beş kattan uzak değer. Bir sıfır fazla ya da eksik olabilir; değer doğruysa yanındaki “Doğru” düğmesine basın.'),
    ('–', 'HATA: adı boş ama görevi ya da maaşı dolu personel satırı', 'Adı boş satır maliyete girmez, norm kadroda mevcut sayılmaz; açığın ne kadar arttığı uyarıda yazar. Kişi belli değilse “Öğretmen 1” gibi bir ad yazın; satır gereksizse boşaltın.'),
    ('–', 'Mevcut net maaşı Ocak zammını içeriyor görünen personel', 'Mevcut net maaş, bütçe yılının Ocak zammından önceki Aralık maaşıdır. Zamlı maaş yazıldıysa Aralık maaşıyla değiştirin; yoksa zam iki kez hesaplanır. Ocak ya da sonrasının beyannamesinden gelen mavi netin üzerine Aralık netini yazın. Değer gerçekten Aralık maaşıysa Personel satırındaki “Doğru” düğmesine basın.'),
    ('–', 'Net maaşı asgari ücretin altında kalan personel', 'Personel sayfasında kırmızı satırlara bakın; hangi dönemin maaşının altta kaldığı satırda yazar.'),
    ('–', 'Norm kadro açığında birim maliyet boş ya da çok küçük / asgari ücretlinin yıllık maliyetinin altında', '“Birim maliyet kaynağı” sütununa bakın. “Elle” yazıyorsa yıllık (kişi başı) işveren maliyetini yazın ya da Norm Kadro › Ayrıntılar’daki “Birimleri programa hesaplat” düğmesini kullanın. “Görev ortalaması” ya da “Grup ortalaması” yazıyorsa elle değerin etkisi yoktur; o personelin maaşını ve çalışma türünü kontrol edin.'),
    ('–', 'Burslu öğrencisi olup burs oranı boş olan sınıf', 'Öğrenci sayfasında o sınıfın burs oranını yazın; oran boşken burs indirimi 0 sayılır.'),
    ('–', 'İndirimlerin toplamı %100’ü aşan sınıf', 'Aynı öğrenci birden çok indirimde sayılmış olabilir; her öğrenciyi tek indirimde sayın. Bu sınıfta gelir 0’ın altına inmez; önceden kaydedilmiş çalışmada ise Başlangıç’ta “Uygula” diyene kadar eksi indirimle hesaplanır (hangisi olduğu uyarıda yazar).'),
    ('–', 'Diğer gelirlerde birim fiyatı yazılı, adedi boş satır', 'Adedi yazın; adedi olmayan gelirde adet 1 yazıp tutarı birim fiyata girin.'),
    ('–', 'POS payı ya da komisyon oranından yalnız biri yazılı', 'Varsayımlar’daki tahsilat kaybı kartında ikisini de yazın ya da ikisini de boşaltın.'),
    ('–', 'Çalışma oranı 0 yazılmış personel', 'Personel sayfasında oranı yazın; tam zamanlıysa boş bırakın.'),
    ('–', 'Eylül öncesi tahsilat ve nakit mevcudu birlikte yazılı', 'Nakit Akışı sayfasında, yazdığınız mevcudun erken kayıtta alınan parayı içerip içermediğini seçin.'),
]
soz = CAP['Sözlük']['rows']
sin = [
    ('1', 'Ocak 2027 asgari ücreti açıklanan net tutardır ({V:asgOcak1}). Ocak 2028 asgari ücreti ({V:asgOcak2}) ve 2027 gelir vergisi dilimleri (240.000 / 500.000 / 1.900.000 / 6.700.000; yeniden değerleme oranı beklentisine göre) tahmindir; 2028 dilimleri 2027 enflasyon tahminiyle hesaplanır (önceden kaydedilmiş çalışmada siz seçene kadar sınırlar ve kural eski hâliyle kalır); resmî değerler açıklanınca güncellenmelidir. Asgari ücret uyarıları bu değerlere dayanır.'),
    ('2', 'Kişiye özel ek ders saat ücreti ve ders saat ücretlinin saat ücreti girilen mevcut tutardan başlar ve program bunları enflasyon tahminleriyle artırır (kişiye özel ücret ek ders takvimiyle: Ocak ve Temmuz basamakları). Diğer aylık ek ödeme enflasyonla artırılmaz ve ek ders ay katsayısıyla ödenir: kadroluda Şubat ve Haziran’da yarım, Temmuz ve Ağustos’ta yok, diğer aylarda tam (yılda 9 aylık tutar); ders saat ücretlide Eylül–Haziran tam (10 aylık). 12 ay ödenen yardımı mevcut net maaşa ekleyin (yalnız Özet › Hızlı deneme’deki ek maaş oranı ona da yansır).'),
    ('3', 'Takviye için erken kayıt, kardeş ve burs indirimi uygulanmaz; yalnız personel çocuğu, peşin ödeme ve muafiyet uygulanır.'),
    ('4', 'Kademe bazında yöntemde yemek ücreti okul geneli tek rakamdır. Tek paket yönteminde yemek her sınıfta paketten kalandır; giriş sınıflarında eğitim tavanı yüksek olduğundan yemek düşük çıkabilir.'),
    ('5', 'Etüt alan öğrenci elle girilir ve sınıf mevcudundan azsa kademede Eğitim + Etüt toplamının eşitliği yaklaşık kalır; fark Yemek açığına yansır.'),
    ('6', 'Muaf öğrencilerin takviye alanlar içindeki oranı toplam öğrenci içindeki oranıyla aynı varsayılır.'),
    ('7', 'Fiyat grubu içinde paket aynıdır; sınıf bazlı farklılaştırma Karar tablosuyla elle yapılır. Etüt almayan öğrencinin paketi etüt kadar düşüktür.'),
    ('8', 'Görev tablosu 48 satırla sınırlıdır (3 yedek satır vardır). Personel listesi 100 satırla başlar, doldukça kendiliğinden uzar.'),
    ('9', 'İndirim üst sınırları ve toplam indirimin %50 sınırı modelde denetlenmez.'),
    ('10', 'Veriler tarayıcının yerel depolamasında saklanır: tarayıcı geçmişi / site verisi silinirse ya da başka bir bilgisayarda açılırsa kaybolur veya görünmez. Düzenli Yedek al (JSON) kullanın.'),
    ('11', 'Mizan eşleştirmesi hesap kodunun metin olmasına dayanır; kodlar yanlış yazılırsa “Eşleşmedi” görünür.'),
    ('12', 'Bursluların kayıt dönemlerine dağılımı, sınıfın yenileyen ve yeni öğrencilerinin dağılımıyla aynı varsayılır.'),
    ('13', 'Yıl içi ayrılışta kalan ayların ücreti hiç alınmamış sayılır (Yönetmelikteki kesinti hesaba katılmaz); kitap gideri azalmaz.'),
    ('14', 'Hazırlık ödeneğinin resmî tutarı ve bina kirası stopajı oranı girdidir; mali müşavirinizden teyit edin.'),
]
steps = [   # ana akış: altı adım (soldaki menüyle aynı numaralar); diğer ekranlar Ayrıntılar'da
    ('–', 'Başlangıç / Program verisi', 'Okulist Analiz programının “Bütçe › Kayıt Ücreti” sayfasından hazır dosyayı (HTML) açın ya da veri dosyasını (JSON) “Program verisini yükle” ile yükleyin (program verisi: gider, mizan, aylık dağılım, satış (öğrenci ve ücret) ve personel; açık çalışmayı silmeden güncellemek için çalışmadaki veri yükle düğmesiyle kullanılır). Bu yılın beklenen gideri (hesap kodu bazında tek rakam), aylık dağılım, diğer gelirler ve satış faturalarından öğrenci, fiili ücret ve KDV gelir; elle girilenler değişmez. '),
    ('1', 'Varsayımlar', 'Okul adı, enflasyon, asgari ücret, (ÜFE + TÜFE) / 2, kayıt dönemleri ve indirim oranları, KDV, SGK ve vergi. İndirim oranları geliri düşürür: okulunuzun oranlarını yazın ya da “gözden geçirildi” deyin.'),
    ('2', 'Öğrenci', 'Sınıf bazında mevcut öğrenci, yenileme ve yeni kayıt, şube sayısı, indirimli / burslu / muaf (%3 kontenjan) ve takviye alan öğrenci. Etüt alan boş bırakılırsa etüt ücreti uygulanan sınıfta tüm öğrenciler öder.'),
    ('3', 'Norm Kadro', 'Okula özgü ders planı, dersi okutan görevler ve öğretmen başına haftalık ders saati ölçütü.'),
    ('4', 'Personel', 'Her personel bir satır: ad, personel sınıfı, görev, tür, ders saatleri, mevcut net maaş. Yeni ve bir sonraki net maaş, ek ders ve bordro otomatik hesaplanır.'),
    ('5', 'İşletme Giderleri', 'Program verisi varsa yalnız kontrol edin; yoksa tutarları girin ya da Mizan sayfasına mizanı yapıştırın. Personel gideri buraya yazılmaz.'),
    ('6', 'Fiyatlar', 'Geçen yıl MEBBİS’e bildirilen ücretleri girin; program MEB tavanını hesaplar ve fiyatı önerir. Farklı fiyat gerekiyorsa yeşil kutuya yazın. Çalışma türü (Ücret Esaslı / Maliyet Esaslı) sayfanın başındadır; Maliyet Esaslı’nın ayrıntısı Ayrıntılar › Fiyat Politikası’ndadır.'),
    ('Özet', 'Kâr / zarar', 'Sonuç (ayrıntı) › Kontroller’in TAMAM olduğunu doğrulayın; bütçe sonucunu okuyun. Eksik ya da sınır dışı değer varken kâr / zarar gösterilmez. Pano, Yönetim Özeti, Veli Ücret Listesi ve Nakit Akışı “Çıktılar”dadır.'),
    ('–', 'Ayrıntılar', 'Fiyat Politikası, Mizan, Bordro, Senaryolar, Aylık Dağılım ve Yıl Devri gerektiğinde açılır.'),
]
tips = [
    'Yeşil hücreler girdidir; gri / beyaz hücreler otomatik hesaplanır.',
    'Excel’den kopyaladığınız bir bloğu (çok satır ve sütun) bir tabloya yapıştırabilirsiniz: yapıştırmayı başlatacağınız hücreye tıklayıp Ctrl+V yapın. Sütun sırası, tablonun sütun sırasıyla aynı olmalıdır (hesaplanan sütunlar atlanır).',
    'Enter bir alt satıra, Shift+Enter bir üst satıra geçer; Tab sağdaki hücreye.',
    'Oranları yüzde olarak yazın (ör. %10 için 10). Ondalık ayracı virgüldür (1,05); binlik ayraç nokta olabilir (1.200.000).',
    'Personel tablosunda başlığın altındaki ⇅ düğmesi satırları sıralar, satır numarasının yanındaki ↑ ↓ taşır; sıra sonucu değiştirmez.',
    'Kırmızı hücre geçersiz ya da sınır dışı değerdir; imleci üzerine getirince açıklama görünür.',
    'Veriler otomatik, bu tarayıcıda saklanır. Yedek al (JSON) ile dosyaya kaydedin; Yedekten yükle ile geri açın.',
    'Bir hücre okunamazsa kırmızı kalır ve yapıştırdığınız metni gösterir; yapıştırma sonunda kaç hücrenin alındığı ve alınamadığı yazılır. “280.000 TL”, “₺190.000” gibi yazımlar okunur.',
    'Aynı çalışma iki sekmede açıksa bir sekme ötekinin kaydının üstüne yazmaz; üstteki uyarıdan hangisinin kalacağını siz seçersiniz.',
    'Yazdır düğmesi sonuç ekranlarındadır (Sonuç, Özet, Nakit Akışı, Pano, Veli Ücret Listesi …); Sonuç, Özet ve Nakit Akışı yatay A4 basılır. Tarayıcının yazdır penceresinden PDF olarak kaydedebilirsiniz.',
]
# yardımdaki sayılar programın başlangıç değerlerinden yazılır ({V:alan}); elle yazılan sayı eskiyordu (V.1.2)
def _vars(t):
    def f(m):
        v = D['params'][m.group(1)]
        return ('%' + f'{v * 100:g}'.replace('.', ',')) if abs(v) <= 5 else f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.').removesuffix(',00')
    return re.sub(r'\{V:(\w+)\}', f, t)
H = '<div class="card help"><h2>Yardım</h2><p class="sub">Kayıt Ücreti Planlama – çevrimdışı web uygulaması; veriler yalnız bu bilgisayarda kalır. Çalışmanın son hali ve son varsayımlar geçerli kriterlerdir.</p>'
H += '<h3>Hızlı başlangıç</h3>' + table(['Adım', 'Bölüm', 'Ne yapılır'], steps)
H += '<h3>Veri girişi ipuçları</h3><ul>' + ''.join(f'<li>{e(t)}</li>' for t in tips) + '</ul>'
H += '<h3>Hesaplama mantığı</h3>' + table(['Konu', 'Kural'], hm)
H += '<h3>Kontroller (Sonuç – ayrıntı sayfası)</h3>' + table(['No', 'Kontrol', 'UYARI verirse ne yapılmalı'], kon)
H += '<h3>Kararlar</h3>' + table(['No', 'Konu', 'Karar'], kar)
H += '<h3>Bilinen sınırlamalar</h3>' + table(['No', 'Sınırlama'], sin)
H += '<h3>Sözlük</h3>' + table(['Terim', 'Anlamı'], soz) + '</div>'

TELIF = "Tüm hakları Dijital Eğitim'e aittir."
TELIF_YIL = '© 2026 Dijital Eğitim. ' + TELIF
nav_secs = ['baslangic', 'fiyat', 'sonuc', 'pano', 'ozet', 'yonetim', 'varsayim', 'ogrenci', 'personel', 'norm', 'ig', 'mizan', 'dagilim', 'ucret', 'senaryo', 'bordro', 'nakit', 'veli', 'yildevri', 'yardim']
body = f'''<div id="app"><nav id="nav"></nav><main><div class="top noprint"><h1 id="vt"></h1><span class="chip" id="chip"></span>
<button class="btn" data-act="backup">Yedek al</button><button class="btn" data-act="restore">Yedekten yükle</button><button class="btn" data-act="sample">Örnek veri</button><button class="btn warn" data-act="reset">Sıfırla</button><button class="btn" data-act="print">Yazdır</button></div>
<div class="ornek-serit noprint" id="ornekSerit" style="display:none"><b>Örnek veri yüklü</b> – ekrandaki rakamlar örnek okulundur. Kendi verinizi (Okulist Analiz verisi, mizan, öğrenci, personel) girmeden önce boş bir çalışma başlatın. <button class="btn sm" data-act="reset">Yeni çalışma başlat (Sıfırla)</button></div>
<div id="views">{''.join(f'<section class="view" id="v-{n}"></section>' for n in nav_secs)}<footer class="telif" id="telif">{e(TELIF_YIL)}</footer></div></main></div><input type="file" id="file" accept=".json,application/json" hidden>
<!--FATURA_VERISI-->'''
page = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="copyright" content="' + e(TELIF_YIL) + '"><title>Kayıt Ücreti Planlama</title><style>' + css + '</style></head><body>' + body +
        '<script>const PLAN_LIB_DATA=' + json.dumps(json.load(open('web/plan_lib.json', encoding='utf8')), ensure_ascii=False) + ';</script><script>' + engine + '</script><script>const DEFAULTS=' + json.dumps(D, ensure_ascii=False) + ';const SAMPLE=' + json.dumps(Sm, ensure_ascii=False) + ';const ORNEK_IG=' + json.dumps(ORNEK_IG, ensure_ascii=False) + ';const HELP_HTML=' + json.dumps(_vars(H), ensure_ascii=False) + ';</script><script>' + core + '</script><script>' + views + '</script></body></html>')
if '--denetle' in sys.argv:
    # Yayındaki sayfa bu kaynaktan mı üretilmiş (V.1.2)? Hiçbir dosya yazmaz; fark varsa çıkış kodu 1. Satır sonu farkı sayılmaz.
    yol = _yol[0] if _yol else SABLON
    with open(yol, encoding='utf8') as f:
        ayni = f.read() == page.replace('\r\n', '\n')
    print('sayfa kaynakla aynı' if ayni else 'SAYFA ESKİ: ' + os.path.basename(yol) + ' bu kaynaktan üretilmemiş – planlama klasöründe  web/build_html.py --sablon  çalıştırıp sayfayı da commit edin')
    sys.exit(0 if ayni else 1)
if '--sablon' in sys.argv:
    with open(SABLON, 'w', encoding='utf8') as f: f.write(page)
    print('yazıldı: program/sablon/Kayit_Ucreti_Planlama.html')
open(OUT, 'w', encoding='utf8').write(page)
print('yazıldı:', OUT, len(page) // 1024, 'KB')
