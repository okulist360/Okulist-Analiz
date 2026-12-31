// Ek ders yükünün işverene maliyeti ilgili öğretmenlerin kendi bordrosundan (V.1.2.1). Rakamlar hayalidir. Beklenen değerler burada AYRI yazılmış
// bordroyla bulunur: brüt, neti verene kadar ikili aramayla aranır; motorun kapalı formülü kullanılmaz.
const E = require('../web/engine.js'), fs = require('fs'), path = require('path');
const BOS = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'defaults_state.json'), 'utf8'));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const UCRET = 300, ASG = 30000, SGK = 0.15, ISV = 0.2175, EM = 0.075, EMI = 0.2475, DV = 0.00759, SINIR = [190000, 400000, 1500000, 5300000], ORAN = [0.15, 0.2, 0.27, 0.35, 0.4];
const HAFTA = { 9: 4, 10: 4, 11: 4, 12: 4, 13: 4, 14: 2, 15: 4, 16: 4, 17: 4, 18: 2, 19: 0, 20: 0 };          // 36 hafta
const vergi = (m) => { let t = 0, alt = 0; ORAN.forEach((o, i) => { const ust = i < 4 ? SINIR[i] : Infinity; if (m > alt) t += (Math.min(m, ust) - alt) * o; alt = ust; }); return t; };
// Eylül–Ağustos işveren maliyeti; ek: haftalık ek ders ücreti birimi
function elle(net, ek, emekli) {
  const s = emekli ? EM : SGK, iv = emekli ? EMI : ISV, asgB = ASG / (1 - SGK), tavan = asgB * 9; let mat = 0, asgMat = 0, top = 0;
  for (let a = 1; a <= 20; a++) {
    if (a === 13) { mat = 0; asgMat = 0; }
    const ist = vergi(asgMat + ASG) - vergi(asgMat); asgMat += ASG;
    const hedef = net + (a >= 9 ? ek * UCRET * HAFTA[a] : 0);
    const eline = (b) => { const k = b - s * Math.min(b, tavan); return k - Math.max(0, vergi(mat + k) - vergi(mat) - ist) - Math.max(0, b * DV - asgB * DV); };
    let lo = 0, hi = hedef * 4 + 1; for (let i = 0; i < 200; i++) { const o = (lo + hi) / 2; if (eline(o) < hedef) lo = o; else hi = o; }
    mat += lo - s * Math.min(lo, tavan); if (a >= 9) top += lo + iv * Math.min(lo, tavan);
  }
  return top;
}
// 2. sınıf; atölye / kulüp şube başına 4 saat, katsayı 1 → yük = 4 × şube
function kur(kisiler, sube, p) {
  const s = E.clone(BOS);
  Object.assign(s.params, { ekUcret: UCRET, ekTakvim: 'enflasyon', enflasyon: 0, enflasyon2: 0, asgOcak0: ASG, asgOcak1: ASG, asgOcak2: ASG, sgkIsci: SGK, sgkIsveren: ISV, sgkIsciEmekli: EM, sgkIsverenEmekli: EMI, sgkTavanKat: 9,
    damga: DV, gvOran: ORAN.slice(), gvLimit1: SINIR.slice(), dilimKurali: null, saatDuzeni: 'ayri', atolyeOkutan: 'ekders', atolyeKatsayi: 1, odenekNet: null, ekDersKurali: 'bordro' }, p || {});
  s.ogr[2].yeni[0] = 25 * sube; s.ogr[2].sube = sube; s.ogr[2].mevcut = 25 * sube;
  kisiler.forEach((k, i) => Object.assign(s.personel[i], { ad: 'Kiş' + (i + 1), tur: 'Kadrolu', sinif: 'Eğitim personeli', gorev: 'Sınıf Öğretmeni', maasaDahil: 20, mevcutNet: k.net, yeniNetOverride: k.net, sonrakiNetOverride: k.net }, k.ek || {}));
  return s;
}
const f = (x) => x.toFixed(2), yakin = (a, b) => Math.abs(a - b) < 0.05;

console.log('Kişi başı 1, 4 ve 8 birim; altı ücret düzeyi');
const eskiKural = E.compute(kur([{ net: 45000 }], 1, { ekDersKurali: null })).ekDers;
for (const [net, em] of [[30000], [45000], [75000], [150000], [300000], [45000, 'Emekli']]) {
  for (const [kisi, sube, u] of [[4, 1, 1], [1, 1, 4], [1, 2, 8]]) {
    const r = E.compute(kur(Array.from({ length: kisi }, () => ({ net, ek: em ? { emekli: em } : {} })), sube)).ekDers, b = kisi * (elle(net, u, !!em) - elle(net, 0, !!em));
    ok(yakin(r.atolye, b) && r.kisi === kisi && Math.abs(r.enCok - u) < 1e-9, `${net} net${em ? ' emekli' : ''}, kişi başı ${u}: ${f(r.atolye)} = ${f(b)}`);
    ok(yakin(r.aylik.reduce((x, y) => x + y, 0), r.atolye) && yakin(r.kademe.reduce((x, y) => x + y, 0), r.atolye) && [10, 11].every((m) => r.aylik[m] > -0.01 && r.aylik[m] < r.aylik[9] + r.aylik[8]), '  aylar ve kademeler toplamı = yıl');
  }
}
{
  const g = (n) => E.compute(kur([{ net: n }], 1)).ekDers.atolye;
  ok(g(30000) < eskiKural.atolye && g(150000) > eskiKural.atolye && elle(300000, 4) - elle(300000, 0) > 0 && g(300000) < 4 * 36 * UCRET / (1 - 0.35 - DV) * (1 + ISV), 'düşük ücrette önceki kuraldan az, yüksekte çok; tavanı aşan kişide ek ödemeden SGK yok');
}
console.log('Temmuz ve Ağustos: ek ders ödenmez, ama biriken matrah yaz maaşını üst dilime taşıyabilir');
{
  const a = E.compute(kur([{ net: 75000 }], 1)).ekDers.aylik, b = E.compute(kur([{ net: 150000 }], 1)).ekDers.aylik;
  ok(Math.abs(a[10]) + Math.abs(a[11]) < 0.01 && b[10] + b[11] > 100, `75.000 nette 0; 150.000 nette ${f(b[10] + b[11])} (artan vergi)`);
}
console.log('Dilim sınırına yakın maaş: yük kişinin dilimini değiştirir');
{
  // 4 birim → ayda 4.800 TL net. Ek matrah yıl içinde birikir: 8 birimin maliyeti, 1 birimin sekiz katından çoktur
  const m = [1, 2].map((s) => E.compute(kur([{ net: 27200 }], s)).ekDers.atolye), bir = elle(27200, 1) - elle(27200, 0);
  ok(yakin(m[0], elle(27200, 4) - elle(27200, 0)) && yakin(m[1], elle(27200, 8) - elle(27200, 0)) && m[1] > 8 * bir * 1.01, `27.200 net: 4 birim ${f(m[0])}, 8 birim ${f(m[1])}; 1 birim × 8 = ${f(8 * bir)}`);
}
console.log('Yarım gün çalışan yarım pay alır');
{
  // yük 4: tam gün 4 × 1 ÷ 1,5 = 2,667; yarım gün 1,333 birim; yarım günün bordrosu 60.000 × 0,5 = 30.000 net
  const r = E.compute(kur([{ net: 60000 }, { net: 60000, ek: { calismaOran: 0.5 } }], 1)).ekDers, b = elle(60000, 8 / 3) - elle(60000, 0) + elle(30000, 4 / 3) - elle(30000, 0);
  ok(yakin(r.atolye, b) && Math.abs(r.enCok - 8 / 3) < 1e-9, `${f(r.atolye)} = ${f(b)}`);
}
console.log('Yıl içinde başlayan: başlamadan önceki ayların yükü çalışana kalır');
{
  const r = E.compute(kur([{ net: 60000 }, { net: 60000, ek: { basAy: 'Şubat' } }], 1)).ekDers, t = E.compute(kur([{ net: 60000 }], 1)).ekDers;
  ok(yakin(r.aylik[0], t.aylik[0]) && r.aylik[8] < t.aylik[8] && r.aylik[8] > 0 && !r.formul, 'Eylül tek kişinin yüküyle, Mayıs iki kişiye bölünerek');
  const y = E.compute(kur([{ net: 60000, ek: { basAy: 'Şubat' } }], 1)).ekDers; ok(y.formul && yakin(y.aylik[0], eskiKural.aylik[0]), 'kimsenin çalışmadığı ay önceki formülle, işaretli');
}
console.log('İlgili kişi seçimi');
{
  const iki = [{ net: 60000 }, { net: 200000, ek: { maasaDahil: null } }], r = E.compute(kur(iki, 1)).ekDers, t = E.compute(kur([{ net: 60000 }], 1)).ekDers;
  ok(r.kisi === 1 && yakin(r.atolye, t.atolye), 'derse girmeyen eğitim personeli pay almaz');
  ok(E.compute(kur([{ net: 200000, ek: { maasaDahil: null } }], 1)).ekDers.kisi === 1, 'derse giren yoksa eğitim grubu');
  const y = E.compute(kur([], 1)).ekDers; ok(y.kisi === 0 && y.formul && yakin(y.atolye, eskiKural.atolye) && yakin(y.aylik[0], eskiKural.aylik[0]), 'personel yoksa önceki formül');
}
console.log('Norm açığı ek dersle: açık saat görevin kendi kişilerine bölünür');
{
  const ING = 'İngilizce Öğretmeni Türk';          // 2. sınıfta haftada 5 saat; iki kişi 1'er saat → açık 3
  const ac = (kural, k, sube) => { const s = kur(k, sube || 1, { atolyeOkutan: 'ogretmen', ekDersKurali: kural, dersHaftasi: 36, normAcikDahil: 1 }); s.norm.gorevler.forEach((g) => { if (g.ad === ING) g.kapatma = 'Ek ders'; }); const R = E.compute(s), r = R.norm.rows[s.norm.gorevler.findIndex((g) => g.ad === ING)]; return { R, r }; };
  const { R, r } = ac('bordro', [{ net: 60000, ek: { maasaDahil: 1, gorev: ING } }, { net: 100000, ek: { maasaDahil: 1, gorev: ING } }, { net: 500000, ek: { gorev: 'Müdür' } }]), u = r.M / 2;
  const b = elle(60000, u) - elle(60000, 0) + elle(100000, u) - elle(100000, 0);
  ok(r.M === 3 && r.ekOwn === 2 && yakin(r.P, b), `açık ${f(r.M)} saat, kişi başı ${f(u)}: ${f(r.P)} = ${f(b)}`);
  ok(Math.abs(R.ozet.normAcik - R.norm.top.P) < 0.01, 'özet aynı tutarı okur');
  const e = ac(null, [{ net: 60000, ek: { maasaDahil: 1, gorev: ING } }]); ok(yakin(e.r.P, e.r.M * R.norm.ekDersBirim * 36), 'alan boşsa önceki formül'); ok(e.r.M > 0, 'açık var');
}
console.log('Ağır yük uyarısı ve eski çalışma');
{
  const uy = (R) => R.ozet.kontrol.filter((k) => !k.ok && k.ad.includes('haftada 10')).length;
  ok(uy(E.compute(kur([{ net: 60000 }], 3))) === 1 && uy(E.compute(kur([{ net: 60000 }], 2))) === 0, 'kişi başı 12 → uyarı, 8 → yok; gider ikisinde de hesaplanır');
  const o = (k) => E.compute(kur([{ net: 60000 }], 1, { ekDersKurali: k })); const a = o(null), k = o('kalsin'), y = (() => { const s = kur([{ net: 60000 }], 1); delete s.params.ekDersKurali; return E.compute(s); })();
  ok(a.ozet.topGider === k.ozet.topGider && a.ozet.topGider === y.ozet.topGider && yakin(a.ekDers.atolye, 4 * 36 * a.norm.ekDersBirim), 'boş, “kalsın” ve alanı olmayan kayıt aynı: 4 × 36 × ek ders birim maliyeti');
  const b = o('bordro'); ok(Math.abs(b.ozet.topGider - a.ozet.topGider - (b.ekDers.atolye - a.ekDers.atolye)) < 0.01 && Math.abs(b.havuz.kontrol) < 0.01 && Math.abs(b.nakit.toplam.ekDers - b.ekDers.atolye) < 0.01, 'toplam gider, maliyet havuzu ve nakit yalnız farkı alır');
}
console.log(fail ? `EK DERS BORDRO TESTİ: ${fail} HATA` : 'EK DERS BORDRO TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
