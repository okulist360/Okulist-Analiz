// Tek paket fiyat: 3.3 Karar satırında bütün fiyatlar elle yazılınca paket maliyeti karşılayamıyor. Önceden arama sınırı (1000 × 2^60 TL =
// 1.152.921.504.606.850.000.000) “Uygulanan paket” ve 3.5 yemek sütununda, 1e12 nöbet değeri “Ortak eğitim + etüt”te görünüyordu
// (düzeltme 09.12.2026).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
// ekrandaki her sayıyı (nokta binlik) okuyup en büyüğünü verir
const enBuyuk = (t) => Math.max(0, ...(t.match(/\d{1,3}(?:\.\d{3})+/g) || []).map((x) => Number(x.replace(/\./g, ''))));
setTimeout(() => {
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; S.params.ortaokulAyri = 1; S.ucret.karar = S.ucret.karar.map(() => [150000, 10000, 0, 20000, null]); touch();`);
  const g = J('R.paket.gruplar.map((x) => ({ id: x.id, paket: x.paket, ortak: x.ortak, uyari: x.uyari, ok: x.ortakKademe.map((k) => k.ortak) }))');
  ok(g.length >= 2 && g.every((x) => x.paket < 1e7 && x.ortak < 1e7 && x.ok.every((v) => v < 1e7)), 'paket ve ortak eğitim + etüt makul: ' + g.map((x) => `${x.id} ${x.paket} / ${x.ortak}`).join(', '));
  ok(g.every((x) => x.paket >= 180000), 'paket en az elle yazılan eğitim + etüt + yemek (180.000)');
  ok(g.filter((x) => x.id !== 'A').every((x) => x.uyari.some((u) => /3\.3 Karar.*boşaltın ya da paketi elle yazın/.test(u) && /sınıflarında/.test(u))), 'uyarı karar fiyatı elle olan sınıfları ve yapılacağı söyler');
  const m = J('R.motor.map((o) => [o.R, o.Y, o.AO, o.AK, o.paket, o.N])');
  ok(m.every((r) => r.every((v) => !(Math.abs(Number(v)) >= 1e9))), 'sınıf satırlarında dev sayı yok (eğitim, etüt, yemek, 3.5 gerekli yemek, paket, ortak)');
  ok(m.every((r) => r[0] === 150000 && r[1] === 10000 && r[2] === 20000), 'veli fiyatları Karar fiyatları (150.000 / 10.000 / 20.000)');
  const oz = J('{ n: R.ozet.netOgr, g: R.ozet.topGelir }');
  ok(oz.n > 0 && oz.n < 1e10 && oz.g < 1e10, 'gelir ve sonuç makul');
  ['ucret', 'veli', 'ozet', 'yonetim', 'nakit', 'senaryo', 'pano'].forEach((v) => {
    ev(`go('${v}')`);
    const el = w.document.querySelector('#v-' + v);
    const b = el ? enBuyuk(el.textContent) : 0;
    ok(el && b < 1e11, `${v} ekranında dev sayı yok (en büyük ${b.toLocaleString('tr-TR')})`);
  });
  // elle paket yazılınca uyarı (karşılayamıyor) çıkmaz, paket elle değer
  ev(`S.params.paketElle.IO = 250000; S.params.paketElle.I = 250000; S.params.paketElle.O = 250000; touch();`);
  ok(J('R.paket.gruplar.filter((x) => x.id !== "A").map((x) => x.paket)').every((p) => p === 250000), 'elle paket aynen kullanılır');
  // karar boşaltılınca bugünkü hesap (örnek veri) aynen
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; touch();`);
  const a = J('R.paket.gruplar.map((x) => [x.paket, x.uyari.length])');
  ok(a.every((x) => x[0] > 0 && x[0] < 1e7), 'karar boşken otomatik paket olağan: ' + a.map((x) => x[0]).join(', '));
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nPAKET KARAR (DEV SAYI) TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
