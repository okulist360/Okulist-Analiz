// İşletme gideri tahmini – enflasyon + öğrenci endeksi (/ karar 17.12.2026)
// 1) Ortak aylık enflasyon işlevi (kayan 12 ay) elle hesapla
// 2) İki kalemlik el hesabı (fatura verili): bu yıl ve bütçe yılı tahmini, öğrenci etkisi, yeni kalem, kaleme özel oran, bütçe kararı
// 3) Kontrol: ±25 puan sapma uyarısı; geçen yıl öğrenci sayısı yoksa öğrenci etkisi 0
// 4) Dondurulmuş başvuru senaryoları (sc_*.json) yeni yöntemle: fark YALNIZ işletme gideri / kira kaynaklı mı?
//    (kalem tutarları eski yöntemin tutarına bütçe kararıyla sabitlenince öteki bütün bölümler birebir aynı kalmalı)
// 5) E2: beyanname neti + ek ders uyarısı
const fs = require('fs'), path = require('path');
const E = require('../web/engine.js');
let fail = 0;
const ok = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ ') + m); if (!c) fail++; };
const yakin = (a, b, t = 0.5) => Math.abs(a - b) <= t;
const WEB = path.join(__dirname, '..', 'web');
const D = JSON.parse(fs.readFileSync(path.join(WEB, 'defaults_state.json'), 'utf8'));

// ---------------------------------------------------------------- 1) aylık enflasyon
console.log('1) aylık enflasyon (kayan 12 ay)');
const P0 = { tefeTufe: 0.30, enflasyon: 0.27, enflasyon2: 0.40 };
// Aralık 2027: 12 ayın tamamı 2027 → 1,27
ok(yakin(E.ayKat(P0, 2027, 2027, 12), 1.27, 1e-12), 'Aralık Y: (1 + oran(Y)) = 1,27');
// Mart 2028: 9 ay 2027 + 3 ay 2028 → 1,27^(9/12) × 1,40^(3/12)
ok(yakin(E.ayKat(P0, 2027, 2028, 3), Math.pow(1.27, 9 / 12) * Math.pow(1.40, 3 / 12), 1e-12), 'Mart Y+1: 1,27^(9/12) × 1,40^(3/12)');
// Ekim 2026: 2 ay 2025 (oran yok → (ÜFE+TÜFE)/2 kutusu) + 10 ay 2026 ((ÜFE+TÜFE)/2 kutusu) → 1,30
ok(yakin(E.ayKat(P0, 2027, 2026, 10), 1.30, 1e-12), 'Ekim Y−1: (ÜFE + TÜFE) / 2 kutusu (Y−2 için de aynı kutu)');
// Şubat 2027: 10 ay 2026 + 2 ay 2027
ok(yakin(E.ayKat(P0, 2027, 2027, 2), Math.pow(1.30, 10 / 12) * Math.pow(1.27, 2 / 12), 1e-12), 'Şubat Y: 1,30^(10/12) × 1,27^(2/12)');
// Y+1 kutusu boşsa Y oranı (bugünkü kural)
ok(yakin(E.ayKat({ tefeTufe: 0.30, enflasyon: 0.27, enflasyon2: null }, 2027, 2028, 6), 1.27, 1e-12), 'Y+1 boş → Y oranı');

// ---------------------------------------------------------------- 2) iki kalemlik el hesabı
console.log('2) iki kalemlik el hesabı');
function durum(kalemler, aylar, ek) {
  const S = E.clone(D);
  S.meta.butceYili = 2027;
  Object.assign(S.params, P0, { giderYontem: 'endeks', giderSurum: 1 });
  S.ogr.forEach((r) => { r.mevcut = 0; });
  S.ogr[1].mevcut = 100; S.ogr[1].yen = S.ogr[1].yen.map(() => 0); S.ogr[1].yeni = S.ogr[1].yeni.map((v, k) => (k === 0 ? 120 : 0)); S.ogr[1].sube = 5;   // mevcut 100; bütçe yılı (kendi sınıfına 120 yeni kayıt)
  S.fatura = { gider: { gercekAy: 3, gercekDonem: 'Eylül–Kasım 2026', kalemler }, satis: { ogrenciAy: '2026-11', aylar } };
  S.ig.forEach((r) => { if (r.tip === 'veri') { ['c', 'd', 'e', 'da', 'ea', 'enf', 'karar'].forEach((k) => { r[k] = null; }); r.degisken = null; } });
  if (ek) ek(S);
  return S;
}
const kod1 = '740.03', kod2 = '740.08';
const aylik = (ilk3, kalan9) => [...ilk3, ...kalan9];
// Kalem A: geçen yıl her ay 1.000 (Eyl–Ağu), bu yıl Eyl–Kas 1.300 / ay; değişen pay %50
// Kalem B: geçen yıl yok, bu yıl Eyl–Kas 600 / ay (yeni kalem → gerçekleşen yıla oranlanır: 600 × 3 × 12 / 3 = 7.200)
const KA = { kod: kod1, gecenDonem: 12000, gecenAyni: 3000, gercek: 3900, gecenKalan: 9000, buyumeKaynak: 'kalem', gecenAylik: Array(12).fill(1000), buAylik: aylik([1300, 1300, 1300], Array(9).fill(0)) };
const KB = { kod: kod2, gecenDonem: 0, gecenAyni: 0, gercek: 1800, gecenKalan: 0, buyumeKaynak: 'yeni', gecenAylik: Array(12).fill(0), buAylik: aylik([600, 600, 600], Array(9).fill(0)) };
// öğrenci: Kasım 2026 110, Kasım 2025 100 → bu yıl artışı %10; bütçe yılı toplamı / mevcut 100
const OGR = [{ ay: '2025-11', ogrenci: 100 }, { ay: '2026-11', ogrenci: 110 }];
const S2 = durum([KA, KB], OGR, (S) => { S.ig.find((r) => r.kod === kod1).degisken = 0.5; });
const R2 = E.compute(S2);
const iA = S2.ig.findIndex((r) => r.kod === kod1), iB = S2.ig.findIndex((r) => r.kod === kod2);
const rA = R2.ig.rows[iA], rB = R2.ig.rows[iB];
const artisBy = R2.ig.top.ogr.artisBy;      // bütçe yılı öğrenci artışı (Öğrenci sayfası toplamı ÷ mevcut − 1; girilmediyse 0)
// el hesabı – kalem A, bu yıl: Eyl–Kas 3.900 + Σ (Ara 2026 … Ağu 2027) 1.000 × ayKat × (1 + 0,5 × 0,10)
const kat = (y, m) => Math.pow(1 + (y - 1 >= 2028 ? 0.40 : y - 1 === 2027 ? 0.27 : 0.30), (12 - m) / 12) * Math.pow(1 + (y >= 2028 ? 0.40 : y === 2027 ? 0.27 : 0.30), m / 12);
const ayList = (bas) => [9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8].map((m, i) => [i < 4 ? bas : bas + 1, m]);
const buAy = ayList(2026), byAy = ayList(2027);
let gA = 3900; const GA = [1300, 1300, 1300];
for (let i = 3; i < 12; i++) { const t = 1000 * kat(...buAy[i]) * 1.05; gA += t; GA.push(t); }
const hA = GA.reduce((s, g, i) => s + g * kat(...byAy[i]), 0) * (1 + 0.5 * artisBy);
ok(yakin(rA.G, Math.round(gA)), `A bu yıl tahmini ${Math.round(gA)} (motor ${rA.G})`);
ok(yakin(rA.H, Math.round(hA)), `A bütçe yılı tahmini ${Math.round(hA)} (motor ${rA.H}; bütçe yılı öğrenci artışı ${(artisBy * 100).toFixed(1)}%)`);
ok(yakin(R2.ig.top.ogr.artisBu, 0.10, 1e-12) && !R2.ig.top.ogr.gecenYok, 'bu yıl öğrenci artışı %10 (Kasım ↔ Kasım)');
// el hesabı – kalem B (yeni): 7.200 eşit 12 ay; bütçe yılı = Σ 600 × ayKat (değişen pay 0)
const hB = byAy.reduce((s, a) => s + 600 * kat(...a), 0);
ok(yakin(rB.G, 7200) && rB.buyumeKaynak === 'yeni', `B yeni kalem: bu yıl 7.200 (motor ${rB.G})`);
ok(yakin(rB.H, Math.round(hB)), `B bütçe yılı ${Math.round(hB)} (motor ${rB.H})`);
ok(rA.J === rA.H && rB.J === rB.H, 'kullanılan bütçe = bütçe yılı tahmini (karar boş)');
// kaleme özel oran: bütün yıla yalnız o (öğrenci etkisiyle); bütçe kararı önce gelir
const S3 = durum([KA, KB], OGR, (S) => { const a = S.ig.find((r) => r.kod === kod1); a.degisken = 0.5; a.enf = 0.20; S.ig.find((r) => r.kod === kod2).karar = 5000; });
const R3 = E.compute(S3);
ok(yakin(R3.ig.rows[iA].H, Math.round(R3.ig.rows[iA].G * 1.20 * (1 + 0.5 * artisBy))), 'kaleme özel oran %20: H = G × 1,20 × öğrenci etkisi');
ok(R3.ig.rows[iB].J === 5000, 'bütçe kararı doluysa o kullanılır');
// tek seferlik yeni kalem: oranlanmaz
const KT = { kod: kod2, gecenDonem: 0, gecenAyni: 0, gercek: 900, gecenKalan: 0, buyumeKaynak: 'tek_seferlik', gecenAylik: Array(12).fill(0), buAylik: aylik([0, 900, 0], Array(9).fill(0)) };
const R4 = E.compute(durum([KA, KT], OGR));
ok(R4.ig.rows[iB].G === 900 && R4.ig.rows[iB].buyumeKaynak === 'tek_seferlik', 'tek seferlik yeni kalem yıla oranlanmaz (G = E)');

// ---------------------------------------------------------------- 3) Kontrol ve öğrenci notu
console.log('3) Kontrol: ±25 puan; geçen yıl öğrenci sayısı yok');
const kont = (R) => R.ozet.kontrol.find((k) => k.ad.indexOf('25 puandan') >= 0);
ok(kont(R2) && kont(R2).v === 0, 'A: gerçek %30, beklenen ≈ %35 → uyarı yok');
const KS = Object.assign({}, KA, { gercek: 6000, buAylik: aylik([2000, 2000, 2000], Array(9).fill(0)) });
const R5 = E.compute(durum([KS], OGR));
ok(kont(R5).v === 1 && R5.ig.top.sapma[0] === kod1, 'gerçek %100 ↔ beklenen ≈ %30 → 1 kalemde uyarı (kodu yazar)');
const R6 = E.compute(durum([KA], [{ ay: '2026-11', ogrenci: 110 }], (S) => { S.ig.find((r) => r.kod === kod1).degisken = 1; }));
ok(R6.ig.top.ogr.gecenYok && R6.ig.top.ogr.artisBu === 0 && R6.ig.rows[iA].etkiBu === 1, 'geçen yıl sayısı yok → bu yılın öğrenci etkisi 0');

// ---------------------------------------------------------------- 4) dondurulmuş başvuru: fark yalnız işletme gideri / kira
console.log('4) sc_*.json yeni yöntemle: fark yalnız işletme gideri / kira kaynaklı');
const IZINLI = /^(ig\.(rows|top)|ozet\.kontrol\.\d+\.ad$|ozet\.kontrol$)/;   // kalem ara sonuçları (G, H, F, enf …) ve kontrol listesinin yeni satırları
function duz(o, p, out, d) {
  if (d > 9 || o === null || typeof o !== 'object') { out[p] = o; return out; }
  if (Array.isArray(o)) { out[p + '#'] = o.length; o.forEach((v, i) => duz(v, p + '.' + i, out, d + 1)); return out; }
  Object.keys(o).forEach((k) => duz(o[k], p ? p + '.' + k : k, out, d + 1)); return out;
}
const esit = (a, b) => (typeof a === 'number' && typeof b === 'number') ? Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b)) : JSON.stringify(a) === JSON.stringify(b);
const ozetSatir = [];
for (const n of ['normal', 'stres', 'tavan', 'uc', 'plan', 'plan2', 'plan3', 'fatura', 'nakit']) {
  const S = JSON.parse(fs.readFileSync(path.join(WEB, `sc_${n}.json`), 'utf8')).state;
  const R0 = E.compute(S);
  const S1 = E.clone(S); S1.params.giderYontem = 'endeks';
  const R1 = E.compute(S1);
  const veri = R0.ig.rows.map((r, i) => (r.tip === 'veri' ? i : -1)).filter((i) => i >= 0);
  const fJ = veri.reduce((s, i) => s + (R1.ig.rows[i].J - R0.ig.rows[i].J), 0);
  const kiraVar = (S.personel || []).some((p) => Number(p.kira) > 0);
  // izolasyon: yeni yöntemin kalem tutarları eski tutara (bütçe kararı) sabitlenince öteki bölümler birebir aynı mı?
  const S2_ = E.clone(S1); veri.forEach((i) => { S2_.ig[i].karar = R0.ig.rows[i].J; });
  const R2_ = E.compute(S2_);
  // yeni yöntemin Kontrol satırı (±25 puan sapma) eski yöntemde yok: karşılaştırmadan çıkarılır, uyarı sayısı ondan arındırılır
  const sp = R2_.ozet.kontrol.findIndex((k) => k.ad.indexOf('25 puandan') >= 0);
  ok(sp === R2_.ozet.kontrol.length - 1, `sc_${n}: sapma satırı Kontrol listesinin sonunda (${R2_.ig.top.sapma.length} kalem)`);
  if (!R2_.ozet.kontrol[sp].ok) R2_.ozet.uyariSayisi--;
  R2_.ozet.kontrol.splice(sp, 1);
  const a = duz(JSON.parse(JSON.stringify(R0)), '', {}, 0), b = duz(JSON.parse(JSON.stringify(R2_)), '', {}, 0);
  const farkli = Object.keys(Object.assign({}, a, b)).filter((k) => !IZINLI.test(k) && !esit(a[k], b[k]));
  ok(farkli.length === 0, `sc_${n}: kalem farkı ${Math.round(fJ).toLocaleString('tr-TR')} TL; kalemler sabitlenince başka fark ${farkli.length}${farkli.length ? ' – ' + farkli.slice(0, 5).join(', ') : ''}${kiraVar ? ' (kiralı personel var)' : ''}`);
  ozetSatir.push(`${n}: işletme gideri farkı ${Math.round(fJ).toLocaleString('tr-TR')} TL`);
}
// kira: aylık bileşik (endeks) ↔ eski (her yılın oranı ÷ 12) – yalnız kiralı personelin kira satırları değişir
{
  const S = E.clone(D); S.meta.butceYili = 2027; Object.assign(S.params, P0);
  const p = S.personel[0]; Object.assign(p, { ad: 'Den.. Kiş..', sinif: 'Eğitim personeli', tur: 'Kadrolu', mevcutNet: 40000, kira: 10000, kiraAy: 'Mart', kiraBrut: 'Dahil değil' });
  const R0 = E.compute(S); const S1 = E.clone(S); S1.params.giderYontem = 'endeks'; const R1 = E.compute(S1);
  // bordro ayı 3 (Mart 2027): önceki 12 ay Mart 2026 … Şubat 2027 → artış = ayKat(2027, 2) − 1
  ok(R1.pers[0].kiraAy[2] === Math.round(10000 * E.ayKat(P0, 2027, 2027, 2)) && R1.pers[0].kiraAy[1] === 10000, `kira Mart'ta ${R1.pers[0].kiraAy[2]} (eski yöntem ${R0.pers[0].kiraAy[2]})`);
  ok(R1.pers[0].kiraAy[14] === Math.round(R1.pers[0].kiraAy[2] * E.ayKat(P0, 2027, 2028, 2)), '12 ay sonra (Mart 2028) yeniden: × ayKat(Şubat 2028)');
}

// ---------------------------------------------------------------- 5) E2: beyanname neti + ek ders
console.log('5) beyanname neti + ek ders uyarısı');
{
  const S = E.clone(D); S.meta.butceYili = 2027; S.params.saatDuzeni = 'ayri';
  const p = S.personel[0]; Object.assign(p, { ad: 'Den.. Öğr..', sinif: 'Eğitim personeli', tur: 'Kadrolu', mevcutNet: null, maasaDahil: 20, ekDers: 6, belge: { brut: 60000, net: 45000, gun: 30 } });
  const q = S.personel[1]; Object.assign(q, { ad: 'Örn.. Kiş..', sinif: 'İdari personel', tur: 'Kadrolu', mevcutNet: null, maasaDahil: null, ekDers: null, belge: { brut: 50000, net: 38000, gun: 30 } });
  const uy = (R, i) => (R.pers[i].uyari || '').indexOf('Beyanname neti ek ders ve yan haklar dahil') >= 0;
  const K = (R) => R.ozet.kontrol.find((k) => k.ad.indexOf('Beyanname neti') === 0).v;
  let R = E.compute(S);
  ok(uy(R, 0) && K(R) === 1, 'ek dersi olan, neti beyannameden gelen kişide uyarı; Kontrol satırında 1');
  ok(!uy(R, 1), 'ek dersi olmayan kişide uyarı yok');
  p.mevcutNet = 38000; R = E.compute(S);
  ok(!uy(R, 0) && K(R) === 0, 'mevcut net elle yazılınca uyarı kalkar');
  q.digerEk = 2000; R = E.compute(S);
  ok(uy(R, 1), 'diğer aylık ek ödeme girilince de uyarı');
}
console.log(ozetSatir.join('; '));
console.log(fail ? `✗ ${fail} hata` : 'GEÇTİ');
process.exit(fail ? 1 : 0);
