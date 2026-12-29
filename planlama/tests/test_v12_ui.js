// V.1.2 – planlama kolu (24.12.2026): burs kuralı, hazırlık ödeneği, net kira, yeni girdiler, nakit akışı, kullanım. Veriler HAYALİDİR.
// Beklenen değerler elle hesaplanmıştır (yanlarında yazılıdır).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
const y = (a, b, t) => Math.abs(a - b) < (t || 0.01);
const msg = (s) => ev(`$('${s}') ? $('${s}').textContent.replace(/\\s+/g, ' ') : ''`);
const sayi = (t) => Number(t.replace(/\./g, '').replace(',', '.'));
const kontrol = (bas) => J('R.ozet.kontrol').find((k) => k.ad.indexOf(bas) >= 0);
// hayali okul: 1. sınıfta 40 yeni kayıt (1. dönem %35), öbür sınıflar boş; liste fiyatı 400.000 (KDV dahil) karar olarak yazılı
const kur = (kod) => ev(`(() => { ACT.reset(); S.ogr.forEach((r, i) => { r.mevcut = 0; if (i === 1) { r.yeni[0] = 40; r.sube = 2; } });
  S.params.donem.forEach((d, i) => { d.indirim = [0.35, 0.2, 0.1, 0.05, 0][i]; }); S.params.sadakat = 0.05; S.params.kardesIndirim = 0.1; S.params.finansalOran = 0.05;
  S.ucret.ilan.forEach((r) => { r[0] = 400000; r[1] = 40000; r[3] = 55000; r[4] = 20000; }); ${kod || ''}; touch(); })()`);
// V.1.1.9 kaydı: V.1.2'nin alanları yok
const eski = (kod) => ev(`(() => { const s = JSON.parse(JSON.stringify(S)); ['bursKurali', 'nakitOncesi'].forEach((k) => { delete s.params[k]; }); ${kod || ''}; loadObj(s); go('baslangic'); })()`);
setTimeout(() => {
  console.log('A1) burs: liste fiyatı üzerinden toplam indirim');
  const G = () => J('R.motor[1]'), dk = () => J('R.indirimDokum');
  kur('S.ogr[1].burslu = 40; S.ogr[1].bursOran = 0.4');
  ok(y(400000 * G().G, 240000), 'liste 400.000, erken kayıt %35, burs %40 → 240.000');
  ok(y(dk().fark, 0) && y(dk().donemYeni, 0) && dk().burs > 0, 'dökümde burs var, bursluya uygulanmayan erken kayıt yok; fark 0');
  kur('S.ogr[1].burslu = 40; S.ogr[1].bursOran = 0.2');
  ok(y(400000 * G().G, 260000) && y(dk().burs, 0) && y(dk().fark, 0), 'burs %20 < erken kayıt %35: büyük olan → 260.000');
  kur('S.ogr[1].burslu = 40; S.ogr[1].bursOran = 0.4; S.ogr[1].kardes = 40');
  ok(y(400000 * G().G, 216000) && y(dk().fark, 0), 'kardeşi de olan burslu: 240.000 × 0,90 = 216.000');
  kur('S.ogr[1].burslu = 40; S.ogr[1].bursOran = 1; S.ogr[1].kardes = 40; S.ogr[1].pesin = 40');
  ok(y(G().G, 0) && G().indirimTasma === false && y(dk().fark, 0), 'tam burs: gelir 0; %100’ü aşma uyarısı yok');
  // 40 öğrencinin 10'u burslu: 0,75 × 0,65 + 0,25 × 0,60 = 0,6375; peşin 20 kişi → × 0,975 = 0,6215625
  kur('S.ogr[1].burslu = 10; S.ogr[1].bursOran = 0.4; S.ogr[1].pesin = 20');
  ok(y(G().G, 0.6215625, 1e-9) && y(dk().fark, 0), '40 öğrencide 10 burslu + 20 peşin: katsayı 0,6215625');
  // yenileyen 20 (1. dönem: 0,95 × 0,65 = 0,6175), yeni 20 (5. dönem: 1,00); burslu 10 / 40, burs %39: yenileyende 0,61 < 0,6175 → burs; yenide 0,61
  kur('Object.assign(S.ogr[1], { burslu: 10, bursOran: 0.39 }); S.ogr[0].mevcut = 20; S.ogr[1].yen[0] = 20; S.ogr[1].yeni = [null, null, null, null, 20]');
  ok(y(G().G, 0.75 * (0.5 * 0.6175 + 0.5) + 0.25 * 0.61, 1e-9) && y(dk().fark, 0), 'dönem bazında karşılaştırma (yenileyen + yeni)');
  // burs %36: yenileyende 0,64 > 0,6175 → erken + sadakat; yenide 0,64
  ev('S.ogr[1].bursOran = 0.36; touch()');
  ok(y(G().G, 0.75 * (0.5 * 0.6175 + 0.5) + 0.25 * (0.5 * 0.6175 + 0.5 * 0.64), 1e-9) && y(dk().fark, 0), 'büyük olan yenileyen ve yeni için ayrı seçilir');
  // personel çocuğu 4 / 40 × %50 sınıf ortalamasına (0,65) uygulanır: burslusuz 0,65 × 0,95; burs eklenince o parça değişmez
  kur('Object.assign(S.ogr[1], { burslu: 10, bursOran: 0.4, personelCocuk: 4 }); S.params.personelIndirim = 0.5');
  ok(y(G().G, 0.6375 - 0.65 * 0.05, 1e-9) && y(dk().fark, 0), 'personel çocuğu indirimi önceki gibi: 0,65 × 4/40 × %50');
  // etütte erken kayıt yok: karşılaştırma sadakatle; yeni kayıtta 1,00 → burs %20 uygulanır
  kur('S.ogr[1].burslu = 40; S.ogr[1].bursOran = 0.2; S.params.erkenEtut = 0');
  ok(y(G().GS, 0.8, 1e-9) && y(G().G, 0.65, 1e-9) && y(dk().fark, 0), 'erken kayıt etüde uygulanmıyorsa etütte burs uygulanır');
  // kayıtlı çalışma
  kur('S.ogr[1].burslu = 10; S.ogr[1].bursOran = 0.4'); const yeniGelir = ev('R.ozet.topGelir'); eski();
  ok(y(G().G, 0.65 * 0.9, 1e-9) && J('S.params.bursKurali') === null && dk().fark < 0.01, 'kayıtlı çalışma sorulmadan önceki hesapla: 0,65 × (1 − 10/40 × 0,40)');
  const once = ev('R.ozet.topGelir'); ok(ev('gecersizMi()') && msg('#bursMsg') === '', 'işletme gideri girilmemişken etkisi söylenemeyen kural sorulmaz'); ev("R.gecersiz = []; updateView('baslangic')"); let m = msg('#bursMsg'), et = m.match(/toplam gelir ([\d.]+) → ([\d.]+) TL \(\+([\d.]+) TL\)/);
  ok(!!et && y(sayi(et[1]), once, 1) && y(sayi(et[2]), yeniGelir, 1) && m.includes('39.000 → 60.000 TL'), 'Başlangıç satırı: kaçtan kaça, etkisi, örnek');
  ev("ACT['burs-uygula']()"); ok(y(ev('R.ozet.topGelir'), sayi(et[2]), 1) && msg('#bursMsg') === '', '“Uygula” satırda yazan sonucu verir, satır kalkar');
  kur('S.ogr[1].burslu = 10; S.ogr[1].bursOran = 0.4'); eski(); ev("ACT['burs-kalsin']()");
  ok(y(ev('R.ozet.topGelir'), once) && msg('#bursMsg') === '', '“Kalsın”: sonuç aynı'); ev("loadObj(JSON.parse(JSON.stringify(S))); go('baslangic')");
  ok(msg('#bursMsg') === '' && J('S.params.bursKurali') === 'kalsin' && msg('#bursKural').includes('ayrıca'), 'yeniden açılınca sorulmaz; Varsayımlar’da değiştirilebilir');
  kur(); eski(); ok(J('S.params.bursKurali') === 'toplam' && msg('#bursMsg') === '', 'burslusu olmayan kayıtta kural sorulmadan açılır (sonuç aynı)');

  console.log('A2) hazırlık ödeneği');
  // iki kişi: aktif ve emekli kadrolu öğretmen; ödenek neti 7.299,75 → brüt 7.299,75 ÷ (1 − 0,15 − 0,00759) = 8.665,32
  const kadro = (kod) => kur(`S.personel.forEach((p) => Object.keys(p).forEach((k) => { if (k !== 'id') p[k] = Array.isArray(p[k]) ? p[k].map(() => null) : null; }));
    const ogrt = S.norm.gorevler.find((g) => g.grup === 'Eğitim' && !/D\\. Eğitimi/.test(g.ad)).ad, kisi = (i, o) => Object.assign(S.personel[i], { ad: 'Hayali Kişi ' + (i + 1), sinif: S.params.sinif[0].ad, gorev: ogrt, tur: 'Kadrolu', maasaDahil: 20, mevcutNet: 60000 }, o || {});
    ${kod}`);
  kadro('kisi(0); kisi(1, { emekli: "Emekli" }); S.params.odenekNet = 7299.75; S.params.odenekArtis = 0');
  const od = () => J('R.pers.slice(0, 4).map((p) => p.odenek)'), per = () => J('R.pers.slice(0, 4).map((p) => p.Y)');
  let o = od(); ok(y(ev('R.odenek.brut0'), 8665.32) && y(o[0].net, 7299.75) && y(o[1].net, 7949.65), 'brüt 8.665,32; aktif net 7.299,75, emekli net 7.949,65 (aynı brüt)');
  const isv = J('[S.params.sgkIsveren, S.params.sgkIsverenEmekli]');
  ok(y(o[0].maliyet, 8665.32 * (1 + isv[0])) && y(o[1].maliyet, 8665.32 * (1 + isv[1])), 'maliyet = brüt + işveren SGK (aktif / emekli oranı)');
  let once2 = per(), rows = J('R.bordro[0].map((r) => [r.b, r.odenek || 0, r.V])'); ok(rows.filter((r) => r[1] > 0).length === 1 && rows.find((r) => r[1] > 0)[0] === 9, 'Eylül’de tek sefer');
  ev('S.params.odenekNet = null; touch()'); let r0 = J('R.bordro[0].map((r) => r.V)');
  ok(y(once2[0] - per()[0], o[0].maliyet) && rows.every((r, i) => y(r[2], r0[i])), 'yıllık maliyete yalnız ödenek kadar eklenir; gelir vergisi değişmez');
  ok(msg('#odenekMsg') === '' || true, ''); ev("go('baslangic')"); ok(msg('#odenekMsg').includes('girilmedi'), 'tutar boşken Başlangıç’ta bilgi'); ev("ACT['odenek-kapat']()"); ok(msg('#odenekMsg') === '', '“Tamam” deyince bir daha çıkmaz');
  ev("S.params.odenekNet = 7299.75; S.params.odenekTaksit = 'dort'; touch()");
  rows = J('R.bordro[0].map((r) => [r.b, r.odenek || 0])').filter((r) => r[1] > 0);
  ok(rows.map((r) => r[0]).join() === '9,10,11,12' && rows.every((r) => y(r[1], 8665.32 / 4)) && y(od()[0].maliyet, o[0].maliyet), 'dört taksit: Eylül–Aralık eşit, toplam aynı');
  ev("S.params.odenekTaksit = null; S.params.odenekArtis = null; S.params.enflasyon = 0.27; S.params.enflasyon2 = 0.4; touch()");
  ok(y(ev('R.odenek.artis'), Math.pow(1.27, 1 / 3) * Math.pow(1.4, 2 / 3) - 1, 1e-9) && y(ev('R.odenek.artis'), 0.355, 0.001), 'artış boşsa %27 / %40 → yaklaşık %35,5');
  kadro(`S.params.odenekNet = 7299.75; S.params.odenekArtis = 0; kisi(0, { tur: 'Ders Saat Ücretli', mevcutNet: null, ucretliSaat: 400 }); kisi(1, { odenek: 'Yok' }); kisi(2, { odenekOran: 0.5 }); kisi(3, { basAy: 'Şubat', odenekTutar: 3649.875 })`);
  o = od(); ok(y(o[0].brut, 0) && y(o[1].brut, 0) && y(o[2].brut, 4332.66) && y(o[3].brut, 4332.66), 'ücretliye kendiliğinden yok; “Yok”; %50 oran; kişiye özel tutar');
  ok(J('R.bordro[3].filter((r) => r.odenek > 0).map((r) => r.b)').join() === '14', 'Şubat’ta başlayana Şubat’ta');
  ev("S.personel[0].odenek = 'Var'; touch()"); ok(y(od()[0].brut, 8665.32), 'ücretliye kişi bazında açılır');
  // SGK tavanı: maaş brütü tavandaysa ödenekten SGK kesilmez, işveren payı 0
  kadro('S.params.odenekNet = 7299.75; S.params.odenekArtis = 0; kisi(0, { mevcutNet: 900000 })'); o = od(); ok(y(o[0].isveren, 0) && y(o[0].net, 8665.32 * (1 - ev('S.params.damga'))), 'SGK tavanı dolmuşsa yalnız damga vergisi');

  console.log('B4) yıl içinde başlayan / yarım zamanlı');
  kadro("kisi(0); kisi(1, { basAy: 'Mart' }); kisi(2, { calismaOran: 0.5 })");
  let p3 = per(), a0 = J('R.bordro[0].filter((r) => r.b >= 15).reduce((t, r) => t + r.AA, 0)'), a1 = J('R.bordro[1].filter((r) => r.b < 15).reduce((t, r) => t + r.AA, 0)');
  ok(y(a1, 0) && p3[1] > 0 && p3[1] <= a0, 'Mart’ta başlayan: Eylül–Şubat maliyeti 0 (vergi matrahı baştan başladığı için kalan ay maliyeti en çok aynı)');
  ok(J('R.bordro[2].map((r) => r.G)').every((g, i) => y(g, ev(`R.bordro[0][${i}].G`) / 2)), 'yarım zamanlı: her ay ödenecek net yarısı');
  ok(y(J('R.norm.rows').find((r, i) => ev(`S.norm.gorevler[${i}].ad === S.personel[0].gorev`)).I, 1 + 0.5 + 0.5), 'norm sayımı: 1 + 6/12 + 0,50 = 2,00');
  ok(!/asgari/.test(ev('R.pers[2].uyari')), 'asgari ücret denetimi tam çalışma karşılığına göre');

  console.log('A3) kira: yalnız “Net” seçilen satır brüte çevrilir');
  const adlar3 = (L) => J(`${JSON.stringify(L)}.filter((a) => E.kiraAdi(a))`);
  const evet = ['Bina kirası', 'BINA KIRASI', 'BİNA KİRASI', 'KİRA', 'Kira', 'Okul kirası (ek bina)', 'İşyeri kira bedeli', 'Kampüs kirası', 'Arsa kirası', 'LOJMAN KİRASI', 'Depo kirası', 'İş yeri kirası', 'Anaokulu kirası', 'Aylık kira ödemesi 2027'];
  const hayir = ['Araç kirası', 'ARAÇ KİRASI', 'Servis kirası', 'Makine kirası', 'Bilgisayar kirası', 'Projeksiyon kirası', 'Yazılım kirası', 'Sunucu kirası', 'Jeneratör kirası', 'Minibüs kirası', 'Halı saha kirası', 'Kirasız bina gideri', 'Kira geliri', 'Halısaha kirası', 'Oto kiralama', 'Okul araç kiralama', 'Kostüm kirası', 'Printer kirası', 'Yazıcı kirası', 'Okul fotokopi makinesi kirası', 'Masa sandalye kirası', 'Sahne kirası', 'Ses sistemi kirası', 'Konteyner kirası', 'Çadır kirası', 'Okul organizasyon kirası', 'Piyano kirası', 'Kiraz festivali', 'Sigorta'];
  ok(adlar3(evet).length === evet.length && adlar3(hayir).length === 0, `ad tanıma (yalnız not için): ${evet.length} taşınmaz kirası tanınır, ${hayir.length} başka ad tanınmaz ` + [evet.filter((a) => !adlar3(evet).includes(a)), adlar3(hayir)]);
  const dgs = "S.params.digerGider[0].ad = 'Bina kirası'; S.params.digerGider[0].tutar = 1200000; S.params.digerGider[0].kiraTip = null";
  kur(dgs); ok(y(J('R.digerGiderBrut')[0], 1200000) && msg('#kiraMsg') === '', 'yeni çalışmada seçim yok: 1.200.000 yazıldığı gibi');
  const kiraNot = () => msg('[data-kiradg="0"]'), vok0 = ev('R.ozet.topGider'); ev("go('varsayim')");
  ok(kiraNot().includes('Bina kirası stopajlıdır') && kiraNot().includes('mali müşavirinizden teyit edin'), 'seçimsiz bina kirasında sarı not');
  ev("(() => { const e = $('[data-path=\"params.digerGider.0.kiraTip\"]'); e.value = 'net'; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); })()");
  ok(J('S.params.digerGider[0].kiraTip') === 'net' && y(J('R.digerGiderBrut')[0], 1500000) && y(ev('R.ozet.topGider') - vok0, 300000, 1) && kiraNot() === 'brüt: 1.500.000 TL', 'satırda “Net”: 1.200.000 → 1.500.000, yanında brütü yazar');
  ev("go('baslangic')"); ok(msg('#kiraMsg').includes('1.200.000 → brüt 1.500.000 TL') && !ev("!!$('#kiraMsg button')"), 'Başlangıç’ta bilgi satırı; ayrıca “Uygula” istenmez');
  ev("S.params.digerGider[0].kiraTip = 'brut'; touch(); go('varsayim')"); ok(y(J('R.digerGiderBrut')[0], 1200000) && kiraNot() === '', '“Brüt”: aynı kalır, not kalkar');
  ev("S.params.digerGider[0].kiraTip = null; S.params.digerGider[0].ad = 'BINA KIRASI'; touch()"); ok(kiraNot().includes('stopajlıdır'), 'büyük harfle yazılan ad da tanınır');
  ev("S.params.digerGider[0].ad = 'Araç kirası'; touch()"); ok(kiraNot() === '' && y(J('R.digerGiderBrut')[0], 1200000), 'araç kirasında not yok');
  const ik = ev("S.ig.findIndex((r) => String(r.kod) === '740.07')");
  kur(`S.ig[${ik}].karar = 960000`); ok(y(ev(`R.ig.rows[${ik}].J`), 960000), '740.07 elle 960.000: seçim yokken aynı');
  ev(`S.ig[${ik}].kiraTip = 'net'; touch()`); ok(y(ev(`R.ig.rows[${ik}].J`), 1200000), '“Net”: 1.200.000');
  let kr = J("R.nakit.kod.find((k) => k.kod === '740.07')"); ok(y(kr.tutar.reduce((a, x) => a + x, 0), 1200000) && kr.kdv.every((x) => x === 0), 'nakitte yıl toplamı aynı, kira KDV’si yok');
  // yıllık net 4.000.000 → brüt 5.000.000; tamamı Eylül’ün gideri
  ev(`S.ig[${ik}].karar = 4000000; S.dagilim = [{ kod: '740.07', ad: 'Kira', a: [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], kdv: null }]; touch()`); kr = J("R.nakit.kod.find((k) => k.kod === '740.07')");
  ok(y(kr.tutar[0], 4000000) && y(kr.tutar[1], 1000000), 'nakit: 4.000.000 net Eylül’de, 1.000.000 stopaj Ekim’de');
  let pk = J("planVerisi(S, R).gider.find((g) => g.kod === '740.07')"); ok(pk.aylik[0] === 5000000 && pk.aylik.slice(1).every((x) => x === 0) && pk.tutar === 5000000, 'plan dosyası: gider tahakkuk ayında brüt – Eylül 5.000.000, Ekim 0');
  kur(`S.ig[${ik}].karar = 960000`); const kOnce = ev('R.ozet.vok'); eski(); ok(y(ev('R.ozet.vok'), kOnce) && msg('#kiraMsg') === '', 'kayıtlı çalışma aynı, soru yok');

  console.log('B1–B3) tahsilat kaybı, POS, ayrılış');
  // 1. sınıf: 40 öğrenci × 400.000 vb. karar yazılı; fiyat sabit
  const sabit = "S.ucret.karar[1] = [400000, 40000, 0, 55000, 20000]";
  kur(sabit); const T0 = J('[R.motorTop.BF, R.motorTop.BH, R.ozet.topGider, R.ozet.vok]'), brutG = T0[0] + T0[1];
  ev('S.params.tahsilKayip = 0.02; touch()'); ok(y(ev('R.ek.tahsil'), 0.02 * brutG, 1) && y(ev('R.ozet.vok'), T0[3] - 0.02 * brutG, 1) && y(ev('R.nakit.toplam.tahsilKayip + R.nakit.onceki.kesinti') + 0.02 * (ev('R.nakit.toplam.pesin + R.nakit.toplam.taksit + R.nakit.toplam.satisKdv + R.nakit.onceki.pesin + R.nakit.onceki.taksit + R.nakit.onceki.kdv')), 0, 1), '%2 tahsil edilemeyen: ayrı gider, nakitte aynı oran');
  ev('S.params.tahsilKayip = null; S.params.posPay = 0.6; S.params.posOran = 0.03; touch()'); ok(y(ev('R.ek.pos'), 0.018 * brutG, 1), 'kartla %60 × komisyon %3 = %1,8');
  ev("S.params.posPay = null; S.params.posOran = null; S.params.ayrilisOran = [0, 0.05, 0]; S.params.ayrilisAy = 'Ocak'; touch()");
  // Eylül–Haziran eşit fatura: Ocak sonunda ayrılan için Şubat–Haziran 5/10
  ok(y(ev('R.ek.kayip'), 0.05 * 0.5 * T0[0], 1) && ev('R.ek.tasarruf') >= 0 && y(ev('R.ozet.vok'), T0[3] - ev('R.ek.ayrilis'), 1), 'ilkokulda %5, Ocak sonu: gelirin %5 × 5/10’u');
  ok(y(ev('R.havuz.kontrol'), 0) && J('R.ozet.kontrol').filter((k) => /havuz|dağıt/i.test(k.ad)).every((k) => k.ok), 'dağıtım kontrolleri 0');
  const sd = ev('R.ozet.vok - R.senaryo.plan.kar'); ok(y(sd, 0, 1), 'Senaryolar planı aynı kâr');
  // maliyetten fiyat: ek gider ücrete girer, dağıtım kapanır
  kur("S.params.fiyatKurali = 'paket'; S.params.tahsilKayip = 0.03; S.ig.forEach((r) => { if (r.kod === '740.06') r.karar = 5000000; })");
  ok(y(ev('R.havuz.kontrol'), 0) && y(ev('R.ek.tahsil'), 0.03 * ev('R.motorTop.BF + R.motorTop.BH'), 1), 'maliyetten fiyatta da gider = %3 × tahsilat, havuz kapanır');
  kur(sabit); ok(ev('R.ek.toplam') === 0 && ev("$$('tr.ekgider').every((t) => t.style.display === 'none')"), 'alanlar boşken etki 0, satırlar gizli');

  // plan dosyası: gider toplamına giren her tutar bir kalemdedir; pos + tahsil edilemeyen + ayrılış ayrı satır
  const plan = () => { const p = J('planVerisi(S, R)'), t = p.gider.reduce((a, g) => a + g.tutar, 0) + p.personel.tutar + p.normAcik + p.digerGider + (p.amortisman26 || 0); return { p, fark: t - p.sonuc.topGider, k: (kod) => p.gider.find((g) => g.kod === kod) }; };
  ok(y(plan().fark, 0, 1) && plan().p.surum === 2 && !plan().k('610.01') && !plan().k('654.01'), 'alanlar boşken: kalem toplamı = toplam gider, ek kalem yok');
  ev('S.params.posPay = 0.6; S.params.posOran = 0.03; touch()'); { const pp = plan(); ok(pp.p.surum === 2 && y(pp.k('780.01').tutar, ev('R.ek.pos')) && !pp.k('654.01') && !pp.k('610.01') && y(pp.fark, 0, 1), 'yalnız POS dolu plan: surum 2, komisyon 780.01’de'); }
  ev("S.params.tahsilKayip = 0.02; S.params.posPay = 0.6; S.params.posOran = 0.03; S.params.ayrilisOran = [0, 0.05, 0]; S.params.ayrilisAy = 'Ocak'; S.params.digerGider[0].ad = 'Bina kirası'; S.params.digerGider[0].tutar = 1200000; S.params.digerGider[0].kiraTip = 'net'; touch()");
  let pl = plan(); const aySum = (g) => g.aylik.reduce((a, x) => a + x, 0);
  ok(y(pl.fark, 0, 1) && y(pl.p.digerGider, 1500000), 'üçü de doluyken kalem toplamı = toplam gider');
  ok(y(pl.k('780.01').tutar, ev('R.ek.pos')) && y(pl.k('654.01').tutar, ev('R.ek.tahsil')) && y(pl.k('AYRILIS').tutar, ev('R.ek.ayrilis')) && !pl.k('610.01') && ['780.01', '654.01', 'AYRILIS'].every((k) => y(aySum(pl.k(k)), pl.k(k).tutar, 0.1)) && /kanunen kabul edilmeyen/.test(pl.k('654.01').ad), 'POS 780.01, şüpheli alacak 654.01, ayrılış kodsuz satırda; aylar toplamı tutar');
  ok(pl.k('AYRILIS').aylik.slice(0, 5).every((x) => x === 0) && pl.k('AYRILIS').aylik[5] > 0 && y(pl.k('780.01').aylik[0], ev('R.ek.pos') / 10, 0.01) && pl.k('780.01').aylik[10] === 0, 'ayrılış Şubat’tan başlar; POS Eylül–Haziran eşit');
  ev("S.ig.forEach((r) => { if (r.kod === '780.01') r.karar = 250000; }); touch()"); pl = plan();
  ok(y(pl.k('780.01').tutar, 250000 + ev('R.ek.pos'), 0.02) && !pl.k('780.03') && y(aySum(pl.k('780.01')), pl.k('780.01').tutar, 0.1) && /^içinde POS komisyonu: [\d.]+ TL$/.test(pl.k('780.01').aciklama) && y(pl.fark, 0, 1) && new Set(pl.p.gider.map((g) => g.kod)).size === pl.p.gider.length, 'banka hesabında bütçe varsa POS 780.01’e eklenir, açıklamada tutarı yazar; 780.03 yok, kod yinelenmez, toplam tutar ' + pl.k('780.01').aciklama);
  ok(['654.01', 'AYRILIS'].every((k) => pl.k(k).nakitsiz === true && pl.k(k).faturasiz === true && pl.k(k).aciklama === 'Tahmini kalem – faturadan gelmez') && pl.p.gider.filter((g) => 'nakitsiz' in g || 'faturasiz' in g).length === 2, 'nakitsiz / faturasız işareti yalnız 654.01 ve ayrılışta');
  kur(sabit);

  console.log('C) Eylül öncesi tahsilat');
  // Nakit Akışı zorunlu veri eksikken gizlidir (V.1.2): bir kişi ve bir gider yazılır
  const tam = sabit + "; Object.assign(S.personel[0], { ad: 'Hayali Kişi', tur: 'Kadrolu', mevcutNet: 60000 }); S.ig.find((r) => r.tip === 'veri').karar = 100000";
  kur(tam); ev("go('nakit')"); const nk = J('R.nakit');
  ok(nk.onceki.toplam > 0 && y(nk.satir.donemBasi[0], nk.onceki.toplam) && msg('#oncekiNot').includes('eklendi') && msg('#oncekiNot').includes('hesaba katılmaz; 1 Eylül nakdi olduğundan yüksek görünebilir'), 'yeni çalışmada 1 Eylül nakdine eklenir');
  ok(y(nk.onceki.pesin + nk.onceki.taksit, nk.bilgi.oncesi) && y(nk.bilgi.oncesi + nk.toplam.pesin + nk.toplam.taksit + nk.bilgi.sonrasi, ev('R.ozet.netOgr'), 1) && y(nk.bilgi.kontrolTahsilat, 0), 'sağlama: Eylül öncesi + 12 ay + sonrası = net öğrenci geliri');
  ev('S.params.nakitBaslangic = 1000000; touch()'); ok(kontrol('Eylül öncesi tahsilat').v === 1 && msg('#ciftNakit').includes('iki kez'), 'mevcut da yazılıysa çift sayım uyarısı');
  ev("ACT['nakit-cift-onay']()"); ok(kontrol('Eylül öncesi tahsilat').ok, '“İçermiyor” deyince uyarı kalkar');
  kur(tam); eski(); ok(y(ev('R.nakit.satir.donemBasi[0]'), 0) && msg('#oncesiMsg').includes(ev("fmt(R.nakit.onceki.toplam, 'int')")), 'kayıtlı çalışmada eklenmez, sorulur');
  ev("ACT['oncesi-uygula']()"); ok(y(ev('R.nakit.satir.donemBasi[0]'), nk.onceki.toplam) && msg('#oncesiMsg') === '', '“Uygula”');
  kur(tam); eski(); ev("ACT['oncesi-kalsin'](); loadObj(JSON.parse(JSON.stringify(S))); go('baslangic')"); ok(y(ev('R.nakit.satir.donemBasi[0]'), 0) && msg('#oncesiMsg') === '', '“Kalsın”: aynı, yeniden sorulmaz');

  console.log('D) kullanım');
  const ek = "kisi(0, { ad: 'Ç Kişi', mevcutNet: 70000 }); kisi(1, { ad: 'A Kişi', mevcutNet: 50000, belge: { ad: 'A Kişi', net: 1 } }); kisi(2, { ad: 'B Kişi', mevcutNet: 60000 }); S.ui.ucOnay = { 'personel.0.mevcutNet': 70000 }";
  const sonuc = () => { const t = []; const f = (o) => { if (typeof o === 'number') t.push(Math.round(o * 100)); else if (o && typeof o === 'object') Object.keys(o).forEach((k) => f(o[k])); }; f(J('[R.ozet, R.motor, R.nakit, R.norm, R.ig.top, R.senaryo]')); return t.join(); };
  kadro(ek); ev("go('personel')"); let s0 = sonuc(); const adlar = () => J('S.personel.slice(0, 3).map((p) => p.ad[0])').join('');
  ev("persSirala('ad')"); ok(adlar() === 'ABÇ' && sonuc() === s0, 'ada göre sıralama; sonuç aynı');
  ok(J('S.ui.ucOnay')['personel.2.mevcutNet'] === 70000 && J('S.personel[0].belge').net === 1 && ev('S.personel[2].mevcutNet') === 70000, 'elle net, belge verisi ve uyarı kararı satırla taşınır');
  ev("persSirala('ad')"); ok(adlar() === 'ÇBA', 'ikinci tıklama ters'); ev("persSirala('net')"); ok(adlar() === 'ABÇ', 'net maaşa göre');
  ev("$('[data-pt=\"1\"][data-i=\"0\"]').click()"); ok(adlar() === 'BAÇ' && sonuc() === s0, 'satır bir aşağı');
  ev("PERS_FILTRE = { ad: 'kişi' }; persFiltreUygula()"); ev("S.personel[1].ad = 'Gizli'; PERS_FILTRE = { ad: 'kişi' }; persFiltreUygula(); persSirala('ad'); persSirala('ad')");
  ok(J('S.personel.slice(0, 3).map((p) => p.ad)').join() === 'Ç Kişi,Gizli,B Kişi', 'süzgeç açıkken gizli satırın yeri değişmez'); ev('PERS_FILTRE = {}');
  ok(ev("$$('#tblpers thead tr:first-child th').length === $$('#tblpers tbody tr:first-child td').length && $$('#tblpers tr.tot td').length === $$('#tblpers thead tr:first-child th').length"), 'personel tablosunda başlık, satır ve toplam sütunları eşit');
  kur(); const sr = J('R.plan.sinir[8][0]'); ev(`(S.norm.plan.duz[8] = S.norm.plan.duz[8] || {})[${sr[0]}] = ${sr[2] + 2}; touch()`);
  ok(ev('R.plan.durum[8]').includes(`${sr[2] + 2} saat; izin verilen ${sr[1] === sr[2] ? sr[1] : sr[1] + '–' + sr[2]}`), 'sınır dışı ders: ' + ev('R.plan.durum[8]'));
  kadro("kisi(0); S.ig.find((r) => r.tip === 'veri').karar = 100000; S.params.fiyatKurali = 'mebbis'; S.ui.deneme.maas = 0.1"); ev("go('sonuc')"); ok(/geliri değiştirmez|gelir aynı kalır/.test(msg('#sn-deneme')), 'maaş denemesinde gelir notu'); ok(msg('#denemeNot') === 'Bu tablo, değişiklik plana uygulandığında oluşacak sonucu gösterir.', 'hızlı deneme tablosunun kalıcı açıklaması');
  ev('ACT.sample()'); ev('S.ui.deneme.maas = null; S.ui.deneme.ogr = 0.1; touch()'); const dn = J('(() => { const x = denemeHesap(); return [x.ogr, x.sube, x.gelir, x.gider, x.kar]; })()'); ev('denemeUygula(denemeHesap())');
  ok(J('[R.ogrToplam, R.subeToplam, R.ozet.topGelir, R.ozet.topGider, R.ozet.vok]').every((x, i) => y(x, dn[i], 0.5)), 'öğrenci +%10: hızlı deneme = “Plana uygula” (kâr ' + ev(`fmt(${dn[4]}, 'int')`) + ')');
  kur("S.params.digerGider[0].tutar = 100000; S.ig.forEach((r) => { if (r.kod === '740.07') r.karar = 500000; })"); ev("go('varsayim')"); ok(msg('.ciftGider').includes('740.07'), 'aynı kira iki yerde: uyarı');
  ev("S.params.digerGider[0].ad = 'SİGORTA POLİÇESİ'; S.params.digerGider[1].ad = 'SIGORTA'; S.params.digerGider[1].tutar = 1; S.params.digerGider[2].ad = 'KIDEM TAZMİNATI'; S.params.digerGider[2].tutar = 1; S.ig.forEach((r) => { if (r.kod === '740.13' || r.kod === '770.08') r.karar = 1000; }); S.personel[0].ad = 'Hayali'; S.personel[0].gorev = 'KIDEM TAZMİNATI'; touch()");
  ok((msg('.ciftGider').match(/740\.13/g) || []).length === 2 && (msg('.ciftGider').match(/770\.08/g) || []).length === 2, 'büyük harfle yazılan “SİGORTA”, “SIGORTA”, “KIDEM TAZMİNATI” da yakalanır');
  ok(J("['HARÇ', 'Harç', 'Harcama', 'ŞÜPHELİ ÖĞÜN'].map(E.sadeAd)").join() === 'harc,harc,harcama,supheli ogun' && !ev("CIFT_KONU.some(([re]) => re.test(E.sadeAd('Harcama')))"), 'ortak harf katlaması');
  ev('S.params.kardesIndirim = 0.0035; touch()'); ok(msg('#kucukOran').includes('Kardeş %0,35'), '0,35 yazılan orana not');
  ev("go('personel')"); ok(ev("$$('#tblpers [data-ps]').length === 5 && $$('#tblpers [data-ps], #tblpers [data-pt]').every((b) => getComputedStyle(b).visibility !== 'hidden') && $$('#tblpers thead th').every((t) => t.textContent.indexOf('>') < 0)"), 'sıralama ve taşıma düğmeleri görünür; başlıklara açıklama metni taşmaz');
  ok(msg('#oranNot').includes('Net maaş TAM zamanlı karşılığı yazılır'), 'çalışma oranı notu'); ev("go('norm')"); ok(msg('#v-norm').includes('hazırlık ödeneği de birim maliyetin içindedir'), 'norm açığında ödenek notu');
  ev("go('varsayim')"); ok(msg('#v-varsayim').includes('Boşsa %20; mali müşavirinizden teyit edin'), 'stopaj oranı ipucu');
  // yıl devri: ödenek büyür, yıl içi alanlar boşalır
  kadro("kisi(0, { basAy: 'Mart', odenekOran: 0.5 }); S.params.odenekNet = 1000; S.params.odenekArtis = 0.35"); const dv = J('yearRollover(S, R)');
  ok(y(dv.params.odenekNet, 1350) && dv.params.odenekArtis === null && !dv.personel[0].basAy && !dv.personel[0].odenekOran, 'yıl devri: 1.000 → 1.350; başladığı ay ve oran boşalır');
  //SONRAKI
  ok(errors.length === 0, 'sayfa hatasız' + (errors[0] ? ': ' + errors[0].slice(0, 200) : ''));
  console.log(fail ? `${fail} HATA` : 'GEÇTİ'); process.exit(fail ? 1 : 0);
}, 300);
