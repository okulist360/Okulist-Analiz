// V.1.2, 5. düzeltme turu (25.12.2026): KDV / SGK oranı boşken ve Nakit Akışı'nda geçersiz veri kapısı, hedef rakamlarının kayıtlı çalışmada
// kendiliğinden değişmemesi, öğrenci senaryosunun kısa notu, kesirli öğrenci . Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
const uyari = []; w.confirm = () => true; w.alert = (m) => uyari.push(String(m));
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)), y = (a, b, t) => Math.abs(a - b) < (t || 0.01);
const msg = (s) => ev(`$('${s}') ? $('${s}').textContent.replace(/\\s+/g, ' ') : ''`);
const ornek = (kod) => ev(`(() => { ACT.sample(); ${kod || ''}; buildAll(); touch(); })()`);
const kontrol = (bas) => J('R.ozet.kontrol').filter((k) => k.ad.indexOf(bas) >= 0 && !k.ok)[0];
const nedenler = () => J('R.gecersiz').map((x) => x.neden).join(' | ');
const kapali = () => { ev(`['pano', 'yonetim', 'sonuc', 'nakit'].forEach((v) => go(v))`); return ['#v-pano', '#v-yonetim', '#sn-ust', '#v-nakit'].every((s) => ev(`!!$('${s} .hesapGecersiz')`)); };
setTimeout(() => {
  console.log('T4) geçersiz veri kapısı');
  ornek(); ok(J('R.gecersiz').length === 0 && !kapali() && /KÜMÜLATİF NAKİT/.test(msg('#v-nakit')), 'doğru veride kapı açık, Nakit Akışı görünür');
  const vok0 = ev('R.ozet.vok');
  for (const [k, ad] of [['kdv', 'KDV oranı – eğitim ve etüt'], ['kdvYemek', 'KDV oranı – yemek'], ['kdvTakviye', 'KDV oranı – takviye ders'], ['sgkIsveren', 'SGK işveren payı – kadrolu']]) {
    ornek(`S.params.${k} = null`); const kul = Math.abs(ev('E.compute(S).ozet.vok') - vok0) > 1;
    if (!kul) { ok(nedenler() === '', `${ad}: örnekte kullanılmıyor, boş olması engel değil`); continue; }
    ok(nedenler() === 'Eksik veri: ' + ad && kapali(), `${ad} boş: kâr ve nakit gizli, neden yazar`);
    ornek(`S.params.${k} = 0`); ok(nedenler() === '' && kontrol('varsayımı 0 yazılmış') && kontrol('varsayımı 0 yazılmış').ad.includes(ad), `${ad} 0 yazılmış: geçerli, uyarı verir`);
  }
  ornek('S.params.kdv = null'); ok(ev('R.ozet.vok') > vok0 + 1e6, 'örnek: KDV boşken hesap kârı milyonlarca TL yüksek bulurdu (bu yüzden gizli)');
  ornek('S.personel.forEach((p) => { if (p.tur === "Ders Saat Ücretli") p.ad = null; }); S.params.sgkIsverenUcretli = null'); ok(nedenler() === '', 'ders saat ücretli yoksa onun SGK payı istenmez');
  ornek('S.params.asgOcak1 = null'); ok(kapali() && /asgari ücreti/.test(msg('#v-nakit')) && !/KÜMÜLATİF NAKİT|en düşük kümülatif/.test(msg('#v-nakit')), 'asgari ücret boş: Nakit Akışı’nda rakam yok, aynı açıklama var');
  uyari.length = 0; let indi = 0; w.eval('window.__ind = 0; const __d = download; download = (...a) => { window.__ind++; };'); ev(`ACT['csv-nakit']()`); ok(ev('window.__ind') === 0 && /asgari ücreti/.test(uyari.join()), 'nakit CSV de verilmez');
  ev(`go('ozet')`); ok(/HESAPLANMADI/.test(msg('#v-ozet')), 'Kontroller’deki nakit satırı da gizli');
  ornek(); ev(`ACT['csv-nakit']()`); ok(ev('window.__ind') === 1, 'doğru veride CSV iner');

  console.log('T5) kayıtlı çalışmada hedef rakamları kendiliğinden değişmez');
  for (const t of ['mebbis', 'paket', 'kademe']) {
    ornek(`S.params.fiyatKurali = '${t}'; S.params.giderYontem = 'endeks'; S.params.ogrTabanKurali = null`);
    const el = ev(`(R.senaryo.plan.sabit - R.ozet.diger + R.ozet.hedefVok) / R.senaryo.katki`), mr = ev(`(R.senaryo.plan.sabit - R.ozet.diger + R.ozet.topGider * S.params.hedefMarj) / R.senaryo.katki`);
    ev(`['pano', 'yonetim', 'ozet', 'sonuc', 'senaryo', 'baslangic'].forEach((v) => go(v))`);
    ok(y(ev('R.senaryo.hedefOgr'), el) && ['#v-pano', '#v-yonetim', '#v-ozet'].every((s) => msg(s).includes(ev(`fmt(R.ozet.fark, 'int')`))) && msg('#hedefBilgi').includes(ev(`fmt(R.ozet.topGider * S.params.hedefMarj, 'int')`)),
      `${t}: karar yokken hedef öğrenci ${el.toFixed(1)} ve hedef farkı önceki hesapla (tek tanımda ${mr.toFixed(1)})`);
    const soru = msg('#ogrtabanMsg'), h = ev(`ogrTabanHtml()`);
    if (t !== 'kademe') ok(/Hedef kâr da tek tanımla/.test(h) && (h.match(/btn sm/g) || []).length === 2, `${t}: aynı soruda hedef kârın değişeceği yazar, ayrı soru yok ${soru.slice(-160)}`);
    ev(`ACT['ogrtaban-kalsin']()`); ok(y(ev('R.senaryo.hedefOgr'), el), `${t}: “kalsın” → aynı`);
    ev(`S.params.ogrTabanKurali = null; touch(); ACT['ogrtaban-uygula'](); go('sonuc')`);
    const yeni = ev(`(R.senaryo.plan.sabit - R.ozet.diger + ${t === 'kademe' ? 'R.ozet.hedefVok' : 'R.ozet.topGider * S.params.hedefMarj'}) / R.senaryo.katki`);
    ok(y(ev('R.senaryo.hedefOgr'), yeni) && msg('#hedefBilgi').includes(ev(`fmt(R.hedef.tutar, 'int')`)), `${t}: “Uygula” → tek tanım (${yeni.toFixed(1)})`);
    if (t !== 'kademe') ok(h.includes(ev(`fmt(R.senaryo.hedefOgr, 'int')`)) && h.includes(ev(`fmt(R.hedef.tutar, 'int')`)), `${t}: soruda yazan rakam uygulanınca çıkan rakamdır`);
    ev(`ACT['kural-geri']({ dataset: { kural: 'ogrtaban' } })`); ok(y(ev('R.senaryo.hedefOgr'), el), `${t}: “Geri al” → önceki rakam`);
  }

  console.log('T9) öğrenci senaryosunun kısa notu');
  ornek('S.params.senDelta = -0.1; S.ui.deneme.ogr = -0.1'); ev(`['senaryo', 'pano', 'yonetim', 'ozet', 'sonuc'].forEach((v) => go(v))`);
  const cumle = (t) => (t.match(/[a-zçğıöşüL](\.|;)?\s*\.(\s|$)|[^\d\s]\.(?=\s|$)/g) || []).length;
  ok(['#senPlan', '#panoOgrNot', '#yonOgrNot', '#ozetOgrNot'].every((s) => /^Ücret ilanından sonra öğrenci sayısı değişirse bu rakama bakın/.test(msg(s)) && /Fiyat kararından önce/.test(msg(s)) && cumle(msg(s)) === 2), 'Senaryolar, Pano, Yönetim Özeti ve Özet: aynı iki cümle ' + msg('#senPlan'));
  ok(/^Bu deneme fiyat kararından önce içindir/.test(msg('#denemeOgrNot')) && /Ücret ilanından sonra öğrenci sayısı değişirse Senaryolar/.test(msg('#denemeOgrNot')) && !/biraz farklı/.test(html), 'Hızlı denemede karşı yön; “biraz farklı” sözü yok');

  console.log('T11) kesirli öğrenci ve hızlı deneme kutusu');
  ornek('S.ogr[1].yeni[0] = 10.5'); ok(/kesirli sayı \(tam sayı yazın\)/.test(nedenler()) && kontrol('kesirli değer yazılmış kutu') && kapali(), 'kesirli öğrenci: yazı “gösterilmez” der, kâr gizlidir');
  ornek('S.ui.deneme.ucret = 5'); ok(nedenler() === '' && !kapali() && !kontrol('düzeltilmeden kâr') && !!kontrol('planın kârı değişmez'), 'hızlı deneme kutusunda sınır dışı oran: plan görünür, yazı da bunu söyler');
  ok(errors.length === 0, 'tarayıcı hatası yok ' + errors.slice(0, 2).join(' | '));
  console.log(fail ? `\n${fail} HATA` : '\nTÜMÜ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 600);
