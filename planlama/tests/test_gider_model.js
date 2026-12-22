// İşletme gideri tahmin modeli – enflasyon + öğrenci endeksi: bağımsız el hesabıyla sabit sayılar (V.1.1.6)
// Beklenen değerler motordan değil, ayrı bir el hesabından (her ayın artışı 12 aylık çarpanın tek tek çarpımı) alınıp buraya yazıldı.
// Oranlar: 2026 (ÜFE+TÜFE)/2 kutusu %30, 2027 yıllık tahmin %27, 2028 yıllık tahmin %40; bütçe yılı 2027–28, bu yıl 2026–27.
// Öğrenci: bu yıl Kasım 110 ÷ geçen yıl Kasım 100 → %10; bütçe yılı 120 ÷ mevcut 100 → %20.
// Kalem: geçen yıl aylar 900 950 1.000 1.050 1.100 1.000 1.000 1.000 1.000 1.000 1.100 1.200 (Eylül … Ağustos),
//        bu yıl netleşen aylar 1.200 1.250 1.300 1.350 1.400 1.300 1.300 1.300 1.300 1.300 1.400 1.500.
const fs = require('fs'), path = require('path');
const { JSDOM, VirtualConsole } = require('jsdom');
const E = require('../web/engine.js');
let fail = 0;
const ok = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ ') + m); if (!c) fail++; };
const WEB = path.join(__dirname, '..', 'web');
const D = JSON.parse(fs.readFileSync(path.join(WEB, 'defaults_state.json'), 'utf8'));
const P0 = { tefeTufe: 0.30, enflasyon: 0.27, enflasyon2: 0.40 };
const KOD = '740.03', KOD2 = '740.08';
const GEC = [900, 950, 1000, 1050, 1100, 1000, 1000, 1000, 1000, 1000, 1100, 1200];
const BU = [1200, 1250, 1300, 1350, 1400, 1300, 1300, 1300, 1300, 1300, 1400, 1500];
const top = (a, i0, i1) => a.slice(i0, i1).reduce((s, x) => s + x, 0);
const kalem = (n, ek) => Object.assign({ kod: KOD, gecenDonem: top(GEC, 0, 12), gecenAyni: top(GEC, 0, n), gercek: top(BU, 0, n), gecenKalan: top(GEC, n, 12),
  buyumeKaynak: 'kalem', gecenAylik: GEC.slice(), buAylik: BU.map((x, i) => (i < n ? x : 0)) }, ek || {});
function durum(n, kalemler, ogr, ek) {
  const S = E.clone(D);
  S.meta.butceYili = 2027;
  Object.assign(S.params, P0, { giderYontem: 'endeks', giderSurum: 1 });
  S.ogr.forEach((r) => { r.mevcut = 0; });
  S.ogr[1].mevcut = 100; S.ogr[1].yen = S.ogr[1].yen.map(() => 0); S.ogr[1].yeni = S.ogr[1].yeni.map((v, k) => (k === 0 ? 120 : 0)); S.ogr[1].sube = 5;
  S.fatura = { gider: { gercekAy: n, gercekDonem: 'deneme', kalemler }, satis: { ogrenciAy: '2026-11', aylar: [{ ay: '2025-11', ogrenci: 100 }, { ay: '2026-11', ogrenci: ogr || 110 }] } };
  S.ig.forEach((r) => { if (r.tip === 'veri') { ['c', 'd', 'e', 'da', 'ea', 'enf', 'karar'].forEach((k) => { r[k] = null; }); r.degisken = null; } });
  if (ek) ek(S);
  return S;
}
const satir = (S, R, kod) => R.ig.rows[S.ig.findIndex((r) => r.kod === kod)];
const pay = (dp) => (S) => { S.ig.find((r) => r.kod === KOD).degisken = dp; };

console.log('1) aylık enflasyon – madde 3 örneği');
// Mart 2027'nin Mart 2026'ya göre artışı = 2026 aylık^9 (Nisan–Aralık 2026) × 2027 aylık^3 (Ocak–Mart 2027) = 1,30^(9/12) × 1,27^(3/12)
ok(Math.abs(E.ayKat(P0, 2027, 2027, 3) - 1.2924342083421677) < 1e-12, `Mart 2027: 1,2924342083 (motor ${E.ayKat(P0, 2027, 2027, 3).toFixed(10)})`);

console.log('2) kalem tahmini – el hesabı (2026–27 G, 2027–28 H)');
const DURUM = [
  ['son netleşen ay Kasım, değişen pay %0', 3, 0, 110, 15938, 20781],
  ['son netleşen ay Kasım, değişen pay %50', 3, 0.5, 110, 16548, 23740],
  ['son netleşen ay Kasım, değişen pay %100', 3, 1, 110, 17157, 26858],
  ['son netleşen ay Şubat, değişen pay %50', 6, 0.5, 110, 16306, 23400],
  ['son netleşen ay Ağustos (kalan ay yok), değişen pay %50', 12, 0.5, 110, 15900, 22804],
  ['öğrenci azalışı (Kasım 90 ↔ 100), değişen pay %100', 3, 1, 90, 14720, 23018],
];
DURUM.forEach(([ad, n, dp, ogr, g, h]) => {
  const S = durum(n, [kalem(n)], ogr, pay(dp)); const r = satir(S, E.compute(S), KOD);
  ok(r.G === g && r.H === h && r.J === h, `${ad}: ${g.toLocaleString('tr-TR')} / ${h.toLocaleString('tr-TR')} (motor ${r.G} / ${r.H})`);
});
{
  const S = durum(12, [kalem(12)], 110, pay(0.5)); const r = satir(S, E.compute(S), KOD);
  ok(r.G === top(BU, 0, 12) && r.F === null, 'Ağustos netleşince 2026–27 = gerçekleşen toplam (geçen yıldan ay alınmaz)');
}
{
  // yeni kalem: netleşen aylar 500 / 700 / 600 aynen, kalan 9 ay ortalamaları (600) → 7.200; 2027–28 ay ay enflasyonla 9.381
  const KY = { kod: KOD2, gecenDonem: 0, gecenAyni: 0, gercek: 1800, gecenKalan: 0, buyumeKaynak: 'yeni', gecenAylik: Array(12).fill(0), buAylik: [500, 700, 600, 0, 0, 0, 0, 0, 0, 0, 0, 0] };
  const S = durum(3, [kalem(3), KY]); const R = E.compute(S); const r = satir(S, R, KOD2);
  ok(r.G === 7200 && r.H === 9381 && r.buyumeKaynak === 'yeni', `yeni kalem: 7.200 / 9.381 (motor ${r.G} / ${r.H})`);
  ok(r.Gay[0] === 500 && r.Gay[1] === 700 && r.Gay[3] === 600 && r.Gay[11] === 600, 'yeni kalem: netleşen aylar aynen, kalan aylar ortalamayla');
}

console.log('3) öncelik: kaleme özel oran, bütçe kararı');
{
  const S = durum(3, [kalem(3)], 110, (x) => { pay(0.5)(x); x.ig.find((r) => r.kod === KOD).enf = 0.20; }); const r = satir(S, E.compute(S), KOD);
  ok(r.G === 16548 && r.H === 21843 && r.J === 21843, `kaleme özel oran %20: 16.548 × 1,20 × 1,10 = 21.843 (motor ${r.H})`);
  const S2 = durum(3, [kalem(3)], 110, (x) => { pay(0.5)(x); Object.assign(x.ig.find((r) => r.kod === KOD), { enf: 0.20, karar: 25000 }); }); const r2 = satir(S2, E.compute(S2), KOD);
  ok(r2.H === 21843 && r2.J === 25000, 'bütçe kararı kaleme özel orandan da önce gelir (25.000)');
}

console.log('4) eski dosyanın kalem büyüme alanları yok sayılır');
{
  const S1 = durum(3, [kalem(3)], 110, pay(0.5));
  const S2 = durum(3, [kalem(3, { buyume: 10.72, kalemBuyume: 10.72, eylulAralikPay: 0.9 })], 110, pay(0.5));
  const a = satir(S1, E.compute(S1), KOD), b = satir(S2, E.compute(S2), KOD);
  ok(a.G === b.G && a.H === b.H && b.H === 23740, `kalem büyümesi %1.072 yazılı eski veri aynı sonucu verir (${b.G} / ${b.H})`);
  const S3 = durum(3, [kalem(3, { buyume: -0.316, kalemBuyume: -0.316 })], 110, pay(0.5));
  ok(satir(S3, E.compute(S3), KOD).H === 23740, 'kalem büyümesi −%31,6 yazılı eski veri de aynı');
}

console.log('5) senaryo: değişen pay bir kez');
{
  const S = durum(3, [kalem(3)], 110, (x) => { pay(0.5)(x); x.params.senDelta = 0.10; });
  const R = E.compute(S); const r = satir(S, R, KOD);
  const vg = R.senaryo.plan.degisken;
  const igVg = R.ig.rows.reduce((s, x, i) => s + (S.ig[i].tip === 'veri' ? x.J * E.N(S.ig[i].degisken) : 0), 0);
  ok(Math.abs(vg - igVg) < 1e-6 && Math.abs(r.J * 0.5 - (vg - R.ig.rows.reduce((s, x, i) => s + (S.ig[i].tip === 'veri' && S.ig[i].kod !== KOD ? x.J * E.N(S.ig[i].degisken) : 0), 0))) < 1e-6,
    `plan: kalemin değişen kısmı = bütçe tutarı × pay (23.740 × 0,5; öğrenci etkisi tutarın içinde)`);
  const S0 = durum(3, [kalem(3)], 110, (x) => { pay(0.5)(x); x.params.senDelta = 0; }); const R0 = E.compute(S0);
  ok(R0.senaryo.degisken === R0.senaryo.plan.degisken && satir(S0, R0, KOD).J === r.J, 'senaryo %0: değişen gider plana eşit; senaryo bütçe tutarını değiştirmez');
  const oran = R.senaryo.ogr / R.senaryo.plan.ogr;
  ok(Math.abs(R.senaryo.degisken - vg * oran) < 1e-6, `senaryo +%10: yalnız değişen kısım öğrenci oranıyla (${oran.toFixed(4)}) bir kez artar`);
}

console.log('6) Kontrol: ±25 puan sapma yalnız uyarı');
{
  const KS = kalem(3, { gercek: 6000, buAylik: [2000, 2000, 2000, 0, 0, 0, 0, 0, 0, 0, 0, 0] });
  const S = durum(3, [KS], 110, pay(0.5)); const R = E.compute(S); const r = satir(S, R, KOD);
  const k = R.ozet.kontrol.find((x) => x.ad.indexOf('25 puandan') >= 0);
  ok(k.v === 1 && R.ig.top.sapma[0] === KOD && r.sapma, 'gerçek %110 ↔ beklenen ≈ %36 → uyarı');
  const Sx = E.clone(S); Sx.ig.find((x) => x.kod === KOD).degisken = 0.5;
  ok(r.G === 6000 + satir(durum(3, [kalem(3)], 110, pay(0.5)), E.compute(durum(3, [kalem(3)], 110, pay(0.5))), KOD).G - top(BU, 0, 3), 'uyarı hesabı değiştirmez (kalan aylar aynı)');
}

console.log('7) kayıtlı eski çalışma (JSON) açılır');
(async () => {
  const html = fs.readFileSync(path.join(WEB, 'Kayit_Ucreti_Planlama.html'), 'utf8');
  const ac = async (onceki) => {
    const hatalar = []; const vc = new VirtualConsole(); vc.on('jsdomError', (e) => hatalar.push(String(e.message || e)));
    const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
      beforeParse(w) { if (onceki) w.localStorage.setItem('kucret_planlama_v1', JSON.stringify(onceki)); } });
    const w = dom.window; w.confirm = () => true; w.alert = (m) => hatalar.push('alert: ' + m);
    await new Promise((r) => setTimeout(r, 250));
    return { w, hatalar, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
  };
  const a = await ac();
  const eski = a.J('clone(S)');
  delete eski.params.giderYontem; delete eski.params.giderSurum;
  Object.assign(eski.params, P0); eski.meta.butceYili = 2027;
  eski.fatura = { gider: { gercekAy: 3, gercekDonem: 'Eylül–Kasım 2026', kalemler: [kalem(3, { buyume: 10.72, kalemBuyume: 10.72 })] },
    satis: { ogrenciAy: '2026-11', aylar: [{ ay: '2025-11', ogrenci: 100 }, { ay: '2026-11', ogrenci: 110 }] } };
  const b = await ac(eski);
  ok(b.hatalar.length === 0 && b.ev('S.params.giderYontem') === 'endeks', 'eski çalışma hatasız açılır, enflasyon + öğrenci endeksine geçer');
  const i = b.ev(`S.ig.findIndex((r) => r.kod === '${KOD}')`);
  const bozuk = b.ev(`R.ig.rows[${i}].G`) > 0 && Number.isFinite(b.ev(`R.ig.rows[${i}].H`));
  ok(bozuk && b.ev(`JSON.stringify(S.fatura.gider.kalemler[0].kalemBuyume)`) === '10.72', 'dosyadaki alan yerinde kalır (dosya bozulmaz), hesapta kullanılmaz');
  console.log(fail ? `✗ ${fail} hata` : 'GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
