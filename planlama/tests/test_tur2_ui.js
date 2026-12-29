// Görülen = uygulanan fiyat, veli listesi tek hesap, geçersiz hesap kapısı, öğrenci artışı
// tabanı, yazım koruması, tek hedef / başa baş. Veriler HAYALİDİR; beklenen değerler elle hesaplanmıştır (yanlarında yazılıdır).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
const uyari = []; w.confirm = () => true; w.alert = (m) => uyari.push(String(m));
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
const y = (a, b, t) => Math.abs(a - b) < (t || 0.01);
const msg = (s) => ev(`$('${s}') ? $('${s}').textContent.replace(/\\s+/g, ' ') : ''`);
const kontrol = (bas) => J('R.ozet.kontrol').find((k) => k.ad.indexOf(bas) >= 0);
const ornek = (kod) => ev(`(() => { ACT.sample(); ${kod || ''}; buildAll(); touch(); })()`);
setTimeout(() => {
  console.log('P1) denemede görülen fiyat = uygulanan fiyat');
  for (const tur of ['mebbis', 'paket', 'kademe']) for (const [ad, dn] of [['ücret +%5', 'ucret: 0.05'], ['ücret −%7', 'ucret: -0.07'], ['ücret +%5, maaş +%10', 'ucret: 0.05, maas: 0.1'], ['ücret +%3, öğrenci −%10', 'ucret: 0.03, ogr: -0.1'], ['üçü birden', 'ucret: -0.04, ogr: 0.08, maas: 0.05']]) {
    ornek(`S.params.fiyatKurali = '${tur}'; S.ui.deneme = Object.assign({}, S.ui.deneme, { ${dn} })`);
    const g = J('denemeHesap().u.sinif'), k = ev('denemeHesap().kar'); ev(`ACT['deneme-uygula']()`);
    const m = J('R.motor.map((o) => [o.R, o.E > 0 ? o.Y : 0, o.AO])'), fark = g.reduce((a, s) => a + Math.abs(s.egitim - m[s.i][0]) + Math.abs(s.etut - m[s.i][1]) + Math.abs(s.yemek - m[s.i][2]), 0);
    ok(g.length > 0 && fark < 0.005 && y(k, ev('R.ozet.vok'), 0.5), `${tur}, ${ad}: ${g.length} sınıfta fark ${fark.toFixed(2)} TL; kâr da aynı`);
  }
  console.log('P2) Veli Ücret Listesi = Fiyatlar');
  for (const eE of [1, 0]) for (const eY of [1, 0]) {
    ornek(`S.params.erkenEtut = ${eE}; S.params.erkenYemek = ${eY}; S.params.listeEtut = 1; S.params.listeYemek = 1; S.params.listeKitap = 0; S.params.listeTakviye = 0`);
    const a = J('ucretListesi().map((x) => x.yeni)'), b = J('donemFiyatlari().map((x, i) => x.donem.map((d) => d.paket - R.ozet.tablo[i].kitap))'), o = J('[R.motor[1].R, R.motor[1].Y, R.motor[1].AO, S.params.donem[0].indirim]');
    const el = o[0] * (1 - o[3]) + o[1] * (eE ? 1 - o[3] : 1) + o[2] * (eY ? 1 - o[3] : 1);
    ok(a.every((r, i) => r.every((v, j) => y(v, b[i][j]))) && y(a[1][0], el), `etüt ${eE ? 'evet' : 'hayır'}, yemek ${eY ? 'evet' : 'hayır'}: 1. sınıf 1. dönem ${Math.round(el)} – iki liste aynı`);
  }
  ev(`window.__d = []; window.download = (a, m) => window.__d.push([a, m]); ACT['csv-veli']()`); ok(/erken kayıt indirimi: eğitim; kişiye/.test(J('window.__d')[0][1]), 'CSV başlığı seçime göre yazar');

  console.log('P3, P4, P8) geçersiz hesap kapısı');
  const kapali = (ad) => {
    ev(`['pano', 'yonetim', 'sonuc', 'ozet', 'senaryo'].forEach((v) => go(v)); go('sonuc')`);
    const vok = ev(`fmt(R.ozet.vok, 'int')`), t = ['#v-pano', '#v-yonetim', '#v-sonuc', '#v-senaryo'].map(msg).join(' ') + ev(`$$('#v-ozet .card').filter((c) => c.style.display !== 'none' && !(c.parentNode.style || {}).display).map((c) => c.textContent).join(' ')`);
    ok(ev('gecersizMi()') && t.indexOf(vok) < 0 && msg('#v-pano').includes('Hesap tamamlanamıyor') && msg('#v-yonetim').includes('Hesap tamamlanamıyor') && msg('#v-sonuc').includes('Hesap tamamlanamıyor'), `${ad}: hiçbir sayfada kâr yazmıyor`);
    uyari.length = 0; ev(`window.__d = []; ACT['plan-indir']()`); ok(J('window.__d').length === 0 && /Plan dosyası hazırlanmadı/.test(uyari[0] || ''), `${ad}: plan dosyası üretilmedi, nedeni yazıldı`);
  };
  ornek(); ok(!ev('gecersizMi()'), 'örnek veride hesap geçerli ' + JSON.stringify(J('R.gecersiz')));
  ornek('S.params.asgOcak1 = null'); kapali('asgari ücret boş'); ok(J('R.gecersiz')[0].go === 'varsayim', 'Varsayımlar’a yönlendirir');
  const ig = ev(`(() => { ACT.sample(); return S.ig.findIndex((r) => r.tip === 'veri' && r.kod === '740.05'); })()`);
  ornek(`S.ig[${ig}].karar = -500000`); kapali('gider kararı eksi'); ok(kontrol('kesirli değer').v === 1 && !kontrol('kesirli değer').ok && /eksi tutar/.test(J('R.gecersiz')[0].neden) && J('R.gecersiz')[0].go === 'ig', 'Kontroller’de hata; İşletme Giderleri’ne yönlendirir');
  ornek('S.params.tahsilKayip = 1.5'); kapali('tahsil kaybı %150');
  ornek(`okunamadiYaz('ig.${ig}.karar', '12,3,4')`); kapali('okunamayan gider'); ok(kontrol('okunamayan').v === 1, 'okunamayan değer Kontroller’de');
  ornek('S.ui.deneme.ucret = 9'); ok(!ev('gecersizMi()'), 'hızlı deneme kutusu planı geçersiz kılmaz');

  console.log('P5) öğrenci artışının tabanı');
  // El hesabı: 9 sınıf × 45 = 405 öğrenci bu yıl da gelecek yıl da. “Geçecek” = 8 × 45 = 360 (Ana sınıfına kimse geçmez); mezun olacak 8. sınıf 45.
  // Önceki taban 360 → 405 ÷ 360 − 1 = %12,5; doğru taban 360 + 45 = 405 → %0.
  const okul = (kural, s) => ornek(`S.params.giderYontem = 'endeks'; S.params.ogrTabanKurali = ${kural}; S.params.mezunOgr = null; S.ogr.forEach((r, i) => { const x = (${s})(i); r.mevcut = x[0]; r.yen = [x[0], null, null, null, null]; r.yeni = [x[1], null, null, null, null]; r.sube = x[0] + x[1] > 0 ? 2 : null; r.etutAlan = r.takviyeAlan = r.kiz = r.kizSube = null; ['kardes', 'personelCocuk', 'idariCocuk', 'pesin', 'burslu', 'muaf'].forEach((k) => { r[k] = null; }); if (x[2]) S.ucret.ilan[i] = [null, null, null, null, null]; })`);
  const art = () => ev('R.ig.top.ogr.artisBy'), tam = '(i) => [i === 0 ? 0 : 45, i === 0 ? 45 : 0]';
  okul('null', tam); const g0 = ev('R.ozet.isletme'), k0 = J('[R.ozet.vok, R.ozet.topGelir]'); ok(ev('R.ogrToplam') === 405 && y(art(), 0.125, 1e-9), 'önceki hesap: 405 → 405 öğrenci %12,5 sayılıyordu');
  ev(`go('baslangic')`); ok(/360 \+ mezun olacak 45 = 405/.test(msg('#ogrtabanMsg')) && /%12,5 → %0/.test(msg('#ogrtabanMsg')), 'kayıtlı çalışmada Başlangıç’ta sorulur: ' + msg('#ogrtabanMsg').slice(0, 90));
  ev(`S = kayittanYukle(JSON.parse(JSON.stringify(S))); buildAll(); touch()`); ok(y(ev('R.ozet.isletme'), g0) && ev('S.params.ogrTabanKurali') === null, 'seçilmeden yeniden açılınca gider aynı');
  ev(`ACT['ogrtaban-uygula']()`); const g1 = ev('R.ozet.isletme'); ok(y(art(), 0, 1e-9) && g1 < g0, `uygulanınca %0; işletme gideri ${Math.round(g0)} → ${Math.round(g1)}`);
  ok(/uygulandı/.test(msg('#ogrtabanGeriMsg')), 'aynı satırda “Geri al”'); ev(`ACT['kural-geri']({ dataset: { kural: 'ogrtaban' } })`);
  ok(y(ev('R.ozet.isletme'), g0) && y(ev('R.ozet.vok'), k0[0]) && !!msg('#ogrtabanMsg'), 'geri alınca önceki sonuç birebir, yeniden seçilebilir');
  ev(`ACT['ogrtaban-kalsin']()`); ok(!msg('#ogrtabanMsg') && y(ev('R.ozet.isletme'), g0), '“kalsın” denince sorulmaz, hesap değişmez');
  okul("'toplam'", tam); ev('S.params.mezunOgr = 60; touch()'); ok(y(art(), 405 / 420 - 1, 1e-9), 'mezun olacak 60 yazılınca taban 420 → −%3,6');
  // yalnız ilkokul (1.–4. sınıf × 40): geçecek 2., 3., 4. sınıfa 120; mezun olacak 4. sınıf 40 → taban 160, artış %0
  okul("'toplam'", '(i) => (i >= 1 && i <= 4 ? [i === 1 ? 0 : 40, i === 1 ? 40 : 0] : [0, 0])'); ok(ev('R.ogrToplam') === 160 && ev('R.ig.top.ogr.mezunOneri') === 40 && y(art(), 0, 1e-9), 'yalnız ilkokul: 120 + 40 = 160 → %0');
  // büyüyen okul: bu yıl 1.–3. sınıf (4. sınıfın geçen yıl fiyatı yok), gelecek yıl 1.–4.: mezun yok → 120 → 160 = %33,3
  okul("'toplam'", '(i) => (i >= 1 && i <= 4 ? [i === 1 ? 0 : 40, i === 1 ? 40 : 0, i === 4] : [0, 0, true])'); ok(ev('R.ig.top.ogr.mezunOneri') === 0 && y(art(), 40 / 120, 1e-9), 'büyüyen okul: mezun yok, 120 → 160 = %33,3');
  ok(ev('DEFAULTS.params.ogrTabanKurali') === 'toplam' && ev('SAMPLE.params.ogrTabanKurali') === 'toplam', 'yeni çalışma ve örnek veri toplam öğrenciyle');
  okul("'toplam'", tam); ok(ev('yearRollover(S, R).params.mezunOgr') === 45, 'yıl devrinde mezun olacak sayısı bu yılın 8. sınıfından gelir');

  console.log('P6, P7) yazım koruması, kayıt tarihleri');
  ornek('S.params.enflasyon = 0.0027'); ev(`go('baslangic')`); ok(/%0,27 yazılı – %27 mi demek istediniz/.test(msg('#girisKontrol')), 'enflasyona 0,27 yazılınca sorulur');
  ev(`$('#girisKontrol [data-act="oran-duzelt"]').click()`); ok(y(ev('S.params.enflasyon'), 0.27, 1e-9) && ev('R.kucukOran.length') === 0, '“%27 yap” düzeltir');
  ornek(`S.ig[${ig}].karar = Math.round(R.ig.rows[${ig}].H * 10)`); ev(`go('baslangic')`); ok(/programın tahmini/.test(msg('#girisKontrol')) && !/maaşı/.test(msg('#girisKontrol')), 'gidere bir basamak fazla: “programın tahmini”yle karşılaştırır');
  ornek('S.ucret.ilan[2][0] *= 10'); ev(`go('baslangic')`); ok(/benzer sınıfların ortadaki ücreti/.test(msg('#girisKontrol')) && !/maaşı/.test(msg('#girisKontrol')), 'ücret satırında maaş yazmaz');
  ornek(); ok(ev('R.donemUyari.length') === 0, 'örnek veride tarih uyarısı yok ' + JSON.stringify(J('R.donemUyari')));
  ornek('const a = S.params.donem[1].bit; S.params.donem[1].bit = S.params.donem[3].bit; S.params.donem[3].bit = a'); ok(/önceki dönemin bitişinden/.test(J('R.donemUyari').join()) && !kontrol('Kayıt dönemi').ok, 'ters tarihler uyarı');
  ornek('S.params.donem[2].bit = null'); ok(/3\. dönemin bitişi boş/.test(J('R.donemUyari').join()), 'boş tarih uyarı');
  ornek('S.meta.butceYili = Number(S.meta.butceYili) + 1'); ok(/uymuyor/.test(J('R.donemUyari').join()), 'bütçe yılı değişip tarihler eski kalınca uyarı');

  console.log('P9–P13, P15, P17)');
  ornek(`S.params.bursKurali = null; S.ogr[1].burslu = 2; S.ogr[1].bursOran = 0.5`); const b0 = ev('R.ozet.vok'); ev(`ACT['burs-uygula'](); go('baslangic')`);
  ok(/uygulandı/.test(msg('#bursGeriMsg')), 'burs: uygulandıktan sonra “Geri al”'); ev(`$('#bursGeriMsg [data-act="kural-geri"]').click()`); ok(y(ev('R.ozet.vok'), b0) && !!msg('#bursMsg'), 'geri alınca önceki kâr, soru yeniden gelir');
  ornek(`S.params.indirimKurali = null; S.ogr[1].kardes = R.og[1].R; S.params.kardesIndirim = 0.7; S.ogr[1].personelCocuk = R.og[1].R; S.params.personelIndirim = 0.6`); const i0 = ev('R.ozet.vok'); ev(`ACT['indirim-uygula'](); go('baslangic')`); ok(!!msg('#indirimGeriMsg'), '%100’ü aşan indirim: “Geri al”'); ev(`ACT['kural-geri']({ dataset: { kural: 'indirim' } })`); ok(y(ev('R.ozet.vok'), i0), 'geri alınca önceki kâr');
  ornek('S.params.saatMax2 = 1'); ev(`go('baslangic')`); ok(ev(`$$('#v-baslangic a[data-go="ozet"]').some((a) => /Sonuç \\(ayrıntı\\) › Kontroller/.test(a.textContent))`) && !/Özet sayfasındaki Kontroller|Ayrıntılar › İşletme|Ayrıntılar’dadır/.test(msg('#v-baslangic')), 'yönlendirmeler gerçek sayfa adlarıyla');
  ornek('S.params.tahsilKayip = 0.02; S.params.posPay = 0.5; S.params.posOran = 0.02; S.params.ayrilisOran = [0.02, 0.02, 0.02]; S.params.odenekNet = 7299.75'); ev(`go('sonuc'); go('yonetim')`);
  ok(['Hazırlık ödeneği', 'POS komisyonu', 'Tahsil edilemeyen', 'Yıl içi ayrılış'].every((x) => msg('#tblTahmini').includes(x) && msg('#v-yonetim').includes('bunun içinde: ' + x)), 'tahmini kalemler Özet ve Yönetim Özeti’nde ayrı satır');
  ev(`go('ozet')`); ok(/Eklenen: tahsil edilemeyen alacak \(kanunen kabul edilmeyen gider\)/.test(msg('#v-ozet')) && !msg('#supheliNot'), 'tahsil edilemeyen alacak vergi matrahına eklenir'); ok(/hiç kesilmediği varsayılır\)/.test(msg('#v-varsayim')) && !/gelir vergisi kesilmez;/.test(msg('#v-varsayim')), 'hazırlık ödeneği: varsayım notu');
  for (const t of ['mebbis', 'paket', 'kademe']) {
    ornek(`S.params.fiyatKurali = '${t}'`); ev(`['sonuc', 'yonetim', 'pano', 'ozet'].forEach((v) => go(v))`); const f = ev(`fmt(R.hedef.fark, 'int')`), bb = ev(`fmt(basabasOgr(), 'int')`);
    ok(['#hedefBilgi', '#v-yonetim', '#v-pano', '#v-ozet'].every((s) => msg(s).includes(f)), `${t}: hedefe göre fark dört sayfada aynı (${f})`);
    ok(['#hedefBilgi', '#v-yonetim', '#v-pano', '#v-ozet'].every((s) => msg(s).includes(bb)), `${t}: başa baş dört sayfada aynı (${bb})`);
    if (t === 'mebbis') ok(kontrol('Hedef kâra').ok && !/Yemek ücretine yansır|Eğitim \+ Etüt toplamı aynıdır/.test(msg('#v-yonetim') + msg('#v-ozet')), 'Ücret Esaslı: hedef farkı uyarı sayılmaz, uymayan metin yok');
  }
  ornek('S.params.senDelta = -0.1'); ev(`go('senaryo')`); const su = ev(`ogrUygulaSonuc(-0.1).kar`); ok(msg('#senPlan').includes(ev(`fmt(${su}, 'int')`)) && ev('S.ogr[1].yen[0]') === ev('SAMPLE.ogr[1].yen[0]'), 'Senaryolar: plana işlenince çıkacak kâr ve farkın nedeni; plan değişmedi');
  ornek('S.ui.deneme.ogr = -0.1'); ok(y(su, ev('denemeHesap().kar')), 'aynı rakam hızlı denemede');
  ok(ev(`[fmt(0.125, 'pct'), fmt(-0.16, 'pct'), fmt(0.125, 'p100'), fmt(-0.0001, 'pct')].join(' ')`) === '%12,5 −%16,0 %12,5 %0,0' && ev(`parseNum('−%12,5', true)`) === -0.125, 'yüzde biçimi tek: %12,5');
  ornek(); ev(`go('ozet')`); ok(!/[−-]%?[\d,]+%? altı/.test(msg('#v-ozet')) && /planın %[\d,]+ altı/.test(msg('#v-ozet')), '“planın %16,0 altı”');
  ornek(`S.params.etutKurali = 'doldur'; S.params.kitapKurali = null; S.params.giderYontem = 'eski'`); ev(`Object.keys(TITLES).forEach((v) => go(v))`);
  ok(ev(`$$('[id^="v-"]').length`) > 10 && !ev(`$$('[id^="v-"]').some((x) => /yeni kural|yeni yöntem/i.test(x.textContent))`), 'hiçbir sayfada “yeni kural / yeni yöntem” sözü yok');

  console.log('P16) plan dosyası denetimi');
  ok(J('planHatalari(planVerisi(S, R))').length === 0, 'örnek planda sorun yok ' + JSON.stringify(J('planHatalari(planVerisi(S, R))').slice(0, 2)));
  const bozuk = (k) => J(`(() => { const p = planVerisi(S, R), g = p.gider[0]; ${k}; return planHatalari(p); })()`).join();
  ok(/yıllık tutar eksi/.test(bozuk('g.tutar = -100; g.aylik = g.aylik.map(() => -100 / 12)')) && /sayı olmayan/.test(bozuk('g.tutar = NaN')) && /tutmuyor/.test(bozuk('g.tutar += 5')) && /12 ay değil/.test(bozuk('g.aylik.pop()')), 'eksi, sayı olmayan, 12 ay ≠ yıllık, eksik ay');
  uyari.length = 0; ev(`window.__pv = planVerisi; planVerisi = (a, b) => { const p = window.__pv(a, b); p.gider[0].tutar += 50; return p; }; window.__d = []; ACT['plan-indir'](); planVerisi = window.__pv`); ok(J('window.__d').length === 0 && /tutmuyor/.test(uyari[0] || ''), 'tutmayan plan indirilmez, nedeni yazılır');
  ok(errors.length === 0, 'betik hatası yok ' + JSON.stringify(errors.slice(0, 2)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\n2. DÜZELTME TURU TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 300);
