// Sabit kıymet amortismanı ve kurumlar vergisi matrahı (muhasebeci incelemesi, karar 27.11.2026; VUK md. 313/315).
// 253/254/255 alımları ücret hesabında ve vergi öncesi kârda nakit gider olarak kalır (ücret DEĞİŞMEZ); kurumlar vergisi
// matrahında yalnız amortisman indirilir. Veriler HAYALİDİR.
//  A) eski kayıt (amortisman parametreleri yok) hatasız açılır, varsayılan ömürler (10 / 5 / 5 yıl) gelir
//  B) elle hesaplanmış örnek: 255 alımı 2.000.000 TL, ömür 5 yıl → amortisman 400.000; matrah eski yönteme göre +1.600.000;
//     KV (%25) +400.000; ücretler ve vergi öncesi kâr aynı
//  C) Varsayımlar'dan ömür ve önceki yılların amortismanı girilir; Özet'te KV hesabı satırları görünür
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state;
const errors = [];
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 0.01 : t);
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
  beforeParse(win) { win.localStorage.setItem('kucret_planlama_v1', JSON.stringify(eski)); } });
const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
const ev = (c) => w.eval(c);
const J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
const yaz = (p, v) => { const el = w.document.querySelector(`[data-path="${p}"]`); el.value = v; el.dispatchEvent(new w.Event('input', { bubbles: true })); return el; };

setTimeout(() => {
  console.log('A) eski kayıt (amortisman parametreleri yok)');
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ok(!('amortOmur255' in eski.params), 'fikstür gerçekten eski şemada (amortisman parametresi yok)');
  ok(J('[S.params.amortOmur253, S.params.amortOmur254, S.params.amortOmur255, S.params.amortOnceki]').join() === '10,5,5,', 'varsayılan ömürler geldi: 253 → 10, 254 → 5, 255 → 5 yıl; önceki yıllar boş');
  ok(J('R.ozet.kvDetay') && ev('R.ozet.kvDetay.alim') === 0 && near(ev('R.ozet.kvDetay.matrah'), ev('R.ozet.vok')), '25x alımı yokken matrah = vergi öncesi kâr');

  console.log('B) elle hesaplanmış örnek: 255 Demirbaşlar 2.000.000 TL, ömür 5 yıl');
  ev(`S.ig.forEach((r) => { if (['253', '254', '255'].indexOf(String(r.kod)) >= 0) r.karar = String(r.kod) === '255' ? 2000000 : 0; }); S.params.kvOrani = 0.25; S.params.kvMahsup = 0; S.params.amortOnceki = null;`);
  // eski yöntem (alım vergide tam gider) = ömür 1 yıl: amortisman alımın tamamı, matrah = VÖK
  ev(`S.params.amortOmur255 = 1; recalc();`);
  const eskiY = J('{ vok: R.ozet.vok, kv: R.ozet.kv, matrah: R.ozet.kvDetay.matrah, ucret: R.ozet.tablo.map((t) => [t.uygulanan, t.etut, t.yemek, t.paket]), gerekli: R.ozet.tablo.map((t) => t.gerekli), isletme: R.ozet.isletme }');
  ev(`S.params.amortOmur255 = 5; recalc();`);
  const yeni = J('{ vok: R.ozet.vok, kv: R.ozet.kv, vsk: R.ozet.vsk, d: R.ozet.kvDetay, ucret: R.ozet.tablo.map((t) => [t.uygulanan, t.etut, t.yemek, t.paket]), gerekli: R.ozet.tablo.map((t) => t.gerekli), isletme: R.ozet.isletme }');
  ok(yeni.vok > 2000000, 'örnekte vergi öncesi kâr pozitif (KV hesaplanır): ' + Math.round(yeni.vok));
  ok(yeni.d.alim === 2000000 && near(yeni.d.amortYeni, 400000), 'amortisman = 2.000.000 / 5 = 400.000');
  ok(near(eskiY.matrah, eskiY.vok) && near(-eskiY.kv, eskiY.vok * 0.25), 'eski yöntem (alım tam gider): matrah = VÖK, KV = VÖK × %25');
  ok(near(yeni.d.matrah, yeni.vok + 2000000 - 400000) && near(yeni.d.matrah - eskiY.matrah, 1600000), 'yeni matrah = VÖK + 2.000.000 − 400.000; eskiye göre +1.600.000');
  ok(near(yeni.kv - eskiY.kv, -400000) && near(yeni.vsk, yeni.vok + yeni.kv), 'kurumlar vergisi 400.000 TL artar (1.600.000 × %25); vergi sonrası kâr = VÖK − KV');
  ok(near(yeni.vok, eskiY.vok) && near(yeni.isletme, eskiY.isletme), 'vergi öncesi kâr ve işletme gideri değişmez (alım nakit gider olarak kalır)');
  ok(JSON.stringify(yeni.ucret) === JSON.stringify(eskiY.ucret) && JSON.stringify(yeni.gerekli) === JSON.stringify(eskiY.gerekli), 'kayıt ücretleri (eğitim, etüt, yemek, paket, gerekli) değişmez');

  console.log('C) Varsayımlar ve Özet');
  ev(`go('varsayim')`);
  ok(w.document.querySelector('#v-varsayim').textContent.indexOf('Kıst amortisman yalnız binek otomobillerde') >= 0, 'Varsayımlar’da açıklama (kıst amortisman yalnız binek otomobil)');
  ok(w.document.querySelector('[data-path="params.amortOmur253"]') && w.document.querySelector('[data-path="params.amortOmur254"]'), '253 ve 254 ömür alanları var');
  yaz('params.amortOmur255', '4');
  ok(ev('S.params.amortOmur255') === 4 && near(ev('R.ozet.kvDetay.amortYeni'), 500000), 'ömür 4 yıl girilince amortisman 500.000');
  yaz('params.amortOnceki', '300.000');
  ok(ev('S.params.amortOnceki') === 300000 && near(ev('R.ozet.kvDetay.matrah'), yeni.vok + 2000000 - 500000 - 300000), 'önceki yılların amortismanı (300.000) matrahtan düşülür');
  ok(near(-ev('R.ozet.kv'), Math.max(0, (yeni.vok + 1200000) * 0.25)), 'KV = (VÖK + 2.000.000 − 500.000 − 300.000) × %25');
  ev(`go('ozet')`);
  const oz = w.document.querySelector('#v-ozet').textContent;
  ok(!!w.document.querySelector('#kvHesap') && oz.indexOf('KURUMLAR VERGİSİ HESABI') >= 0 && oz.indexOf('Kurumlar vergisi matrahı') >= 0, 'Özet’te kurumlar vergisi hesabı bölümü');
  ok(oz.indexOf('2.000.000') >= 0 && (oz.indexOf('-500.000') >= 0 || oz.indexOf('−500.000') >= 0), 'Özet’te eklenen alım ve düşülen amortisman tutarları');
  ok(oz.indexOf('255: 4 yıl') >= 0, 'Özet’te kullanılan ömürler yazar');
  ev(`S.params.amortOmur255 = null; recalc();`);
  ok(near(ev('R.ozet.kvDetay.amortYeni'), 400000), 'ömür boş bırakılırsa varsayılan 5 yıl kullanılır');
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 4)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'AMORTİSMAN TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
