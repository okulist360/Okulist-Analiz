// 260 Haklar ve 264 Özel maliyetler: VUK md. 313, 315, 327. Veriler HAYALİDİR.
//  A) alanlar boşken etkisi yok
//  B) elle hesap: 3.000.000 ÷ 6 + 600.000 ÷ 5 = 620.000
//  C) nakit, vergi, sınır
//  D) fatura verisi yalnız öneri; “Hesaba kat” düğmesiyle girer
//  E) yıl devri
//  F) ekran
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
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
const yaz = (p, v) => { const el = w.document.querySelector(`[data-path="${p}"]`); el.value = v; el.dispatchEvent(new w.Event(el.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); };
const OZET = `{ gider: R.ozet.topGider, vok: R.ozet.vok, kv: R.ozet.kv, matrah: R.ozet.kvDetay.matrah, havuz: R.havuz.kontrol, ucret: E.compute(S).ozet.tablo.map((t) => [t.gerekli, t.uygulanan, t.etut, t.yemek]),
  cikis: R.nakit.toplam.cikis, kdv: R.nakit.toplam.alisKdv, g26: R.nakit.satir.g26, kontrol: R.nakit.bilgi.kontrolGider, t26: R.ig.top.t26 }`;

setTimeout(() => {
  console.log('A) eski kayıt, alanlar boş');
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  const a = J(OZET);
  ok(a.t26 === 0 && a.g26.every((x) => x === 0) && a.havuz === 0, '260 / 264 etkisi 0, havuz denetimi 0');
  ok(ev('nakitSatirlari().length') === ev('NAKIT_SATIR.length') - 5, 'nakit tablosunda boş satır görünmez (260 / 264 ve dört isteğe bağlı satır)');

  console.log('B) el hesabı: kira 6 yıl, bu yıl 3.000.000, planlanan 600.000');
  ev(`go('ig')`);
  yaz('params.alim264', '3.000.000'); yaz('params.omur264', '6'); yaz('params.plan264', '600.000');
  const b = J(OZET);
  ok(near(b.t26, 620000), '3.000.000 ÷ 6 + 600.000 ÷ 5 = 620.000 → ' + b.t26);
  ok(near(b.gider - a.gider, 620000) && near(a.vok - b.vok + 0, 620000 - (J('E.compute(S).ozet.topGelir') - (a.gider + a.vok)), 1) && b.havuz === 0, 'gider 620.000 artar; ücret havuzuna girer (denetim 0)');
  ok(b.ucret.some((r, i) => r[0] > a.ucret[i][0]), 'gerekli ücret artar');
  ok(near(b.matrah - b.vok, a.matrah - a.vok), 'vergi matrahına ayrıca eklenmez / düşülmez (gider zaten amortisman)');
  yaz('params.kalanKira264', '4');
  ok(near(ev('R.ig.top.t26'), 650000), 'kalan kira 4 yıl yazılırsa 500.000 + 150.000 = 650.000');
  yaz('params.kalanKira264', '');
  ev(`S.params.omur264 = null; recalc();`);
  ok(near(ev('R.ig.top.t26'), 720000), 'kira süresi belli değilse 5 yıl: 600.000 + 120.000 = 720.000');
  ev(`S.params.omur264 = 10; recalc();`);
  ok(near(ev('R.ig.top.t26'), 300000 + 600000 / 9), '5 yıldan uzun kirada da kira süresi: 3.000.000 ÷ 10 + 600.000 ÷ 9');
  ev(`S.params.omur264 = 6; S.params.alim260 = 300000; S.params.omur260 = 3; S.params.plan260 = 90000; recalc();`);
  ok(near(ev('R.ig.top.t26'), 620000 + 100000 + 30000), '260: 300.000 ÷ 3 + 90.000 ÷ 3 (kendi süresi)');
  ev(`S.params.omur260 = 1; recalc();`);
  ok(near(ev('R.ig.top.t26'), 620000 + 90000), 'süresi 1 yıl olan bu yılki alımın payı bütçe yılına kalmaz');
  ev(`S.params.alim260 = S.params.omur260 = S.params.plan260 = null; recalc();`);

  console.log('C) nakit, sınır');
  const kd = ev('E.N(S.params.nakitAlisKdv)');
  ok(near(b.g26[11], 600000) && near(b.g26.slice(0, 11).reduce((x, y) => x + y, 0), 0), 'nakitte planlanan alımın tamamı Ağustos’ta (3.000.000 ve amortisman girmez)');
  ok(near(b.kdv - a.kdv, 600000 * kd) && kd > 0 && near(b.kontrol, a.kontrol), 'alış KDV’si 600.000 × oran; gider denetimi değişmez');
  ev(`S.params.planAy26 = 1; recalc();`);
  ok(near(ev('R.nakit.satir.g26[1]'), 600000), 'ay seçilince Ekim’de çıkar');
  ev(`S.params.planAy26 = null; S.params.plan264 = 10000; S.params.vukSinir = 12000; touch();`);
  ok(near(ev('R.ig.top.t26'), 510000), 'sınırı aşmayan planlanan alım (10.000 ≤ 12.000) doğrudan gider');
  ok(w.document.querySelector('#not26').textContent.indexOf('12.000') >= 0, 'ekranda not yazar');
  ev(`S.params.vukSinir = null; S.fatura = { kurum: 'Hayali', vukSinir: { yil: 2026, sinir: 9000 }, gider: { gercekDonem: 'Eylül – Kasım', kalemler: [{ kod: '264', gercek: 2500000, gecenKalan: 900000, beklenen: 4000000 }] } }; recalc();`);
  ok(near(ev('R.ig.top.t26'), 502000) && ev('R.ig.top.y26.sinir') === 9000, 'kutu boşsa Okulist Analiz’in sınırı (10.000 > 9.000 → ÷ 5)');

  console.log('C2) süre 0 ya da eksi = boş');
  ev(`S.params.alim264 = 1000000; S.params.plan264 = 100000; S.params.omur264 = 0; S.params.kalanKira264 = null; recalc();`);
  ok(near(ev('R.ig.top.t26'), 220000), 'süre 0: 1.000.000 ÷ 5 + 100.000 ÷ 5 = 220.000');
  ev(`S.params.omur264 = -3; S.params.kalanKira264 = 0; recalc();`);
  ok(near(ev('R.ig.top.t26'), 220000), 'süre eksi, kalan süre 0: yine 220.000');
  ev(`S.params.omur264 = 6; recalc();`);
  ok(near(ev('R.ig.top.t26'), 1000000 / 6 + 20000), 'kira süresi 6 yıl, kalan süre 0: planlanan alım 5 yıla');
  ev(`S.params.kalanKira264 = null; recalc();`);

  console.log('D) “Hesaba kat”');
  ev(`S.params.alim264 = null; S.params.plan264 = null; touch(); buildAll(); go('ig');`);
  ok(ev('R.ig.top.t26') === 0, 'fatura verisi kendiliğinden rakamı değiştirmez');
  const dg = w.document.querySelector('[data-act="kat-26"]');
  ok(!!dg && w.document.querySelector('#oneri26').textContent.indexOf('2.500.000') >= 0, 'öneri ve düğme görünür (gerçekleşen alım; tahmin değil)');
  dg.click();
  ok(ev('S.params.alim264') === 2500000 && near(ev('R.ig.top.t26'), 2500000 / 6) && !w.document.querySelector('[data-act="kat-26"]'), 'düğmeyle 2.500.000 girer, öneri kalkar');

  console.log('E) yıl devri');
  ev(`S.params.plan264 = 600000; S.params.amort26Onceki = 40000; recalc();`);
  const y = J('yearRollover(S, R).params');
  ok(y.alim264 === 600000 && y.omur264 === 5 && y.plan264 === null && near(y.amort26Onceki, 40000 + 2500000 / 6), 'planlanan alım yeni yılın alımı (kalan 5 yıl), süren amortisman önceki yıllara');

  console.log('F) ekran');
  ev(`go('ig')`);
  const t = w.document.querySelector('#kart26').textContent;
  ok(t.indexOf('alımın tamamı') >= 0 && t.indexOf('yalnız amortismanı') >= 0 && t.indexOf("Muhasebe Sistemi Tebliği'ne göre kayıt farklı olabilir") >= 0, 'iki kural yan yana, müşavir notu');
  ev(`go('varsayim')`);
  ok(!!w.document.querySelector('[data-path="params.vukSinir"]') && w.document.querySelector('#vukSinirNot').textContent.indexOf('2026') >= 0, 'sınır Varsayımlar’da değiştirilebilir kutu');
  yaz('params.vukSinir', '15.000');
  ok(w.document.querySelector('#vukSinirNot').textContent.indexOf('farklı') >= 0, 'Analiz’den farklıysa uyarır');
  // Nakit Akışı zorunlu veri eksikken gizlidir (V.1.2): eksik hayali veriler tamamlanır
  ev(`S.params.fiyatKurali = 'mebbis'; if (!(R.ogrToplam > 0)) { S.ogr[1].yeni[0] = 40; S.ogr[1].sube = 2; } S.ucret.ilan[1][0] = S.ucret.ilan[1][0] || 400000; if (!S.personel.some((p) => !E.blank(p.ad))) Object.assign(S.personel[0], { ad: 'Hayali Kişi', tur: 'Kadrolu', mevcutNet: 60000 }); S.ig.find((r) => r.tip === 'veri').karar = 100000; touch();`);
  ev(`go('nakit')`);
  ok(w.document.querySelector('#v-nakit').textContent.indexOf('260 / 264 Yatırım') >= 0, 'nakit akışında satır');
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 4)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : '260 / 264 TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
