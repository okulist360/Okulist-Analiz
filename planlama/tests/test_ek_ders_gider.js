// Ek ders gideri (V.1.2, 28.12.2026): atölye / kulüp ve ders dışı görevler – motor hesabı. Bütün rakamlar hayalidir, elle hesaplanmıştır.
const E = require('../web/engine.js'), fs = require('fs'), path = require('path');
const BOS = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'defaults_state.json'), 'utf8'));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const yakin = (a, b) => Math.abs(a - b) < 0.005;
// Ortak zemin: ek ders saat ücreti net 68 TL, enflasyon 0 (ücret yıl boyunca aynı); SGK işçi %15, damga 0, gelir vergisi 2. dilim %20, SGK işveren %25.
//   brüt = 68 ÷ (1 − 0,15 − 0,85 × 0,20) = 68 ÷ 0,68 = 100;  işverene maliyet = 100 × 1,25 = 125 TL
//   eğitim haftası: ayda 4 hafta; Eylül–Ocak ve Mart–Mayıs tam (8 ay), Şubat ve Haziran yarım → (8 + 2 × 0,5) × 4 = 36 hafta; Temmuz–Ağustos 0
//   haftada 1 ücret biriminin yıllık maliyeti = 125 × 36 = 4.500 TL
// Tek açık sınıf 2. sınıf (ders planında Atölye Görsel 1, Atölye Akıl ve Zekâ 1, Kulüp 2 saat).
function kur(ogr, sube, p, sinif) {
  const s = E.clone(BOS), j = sinif === undefined ? 2 : sinif;
  Object.assign(s.params, { ekUcret: 68, ekTakvim: 'enflasyon', enflasyon: 0, enflasyon2: 0, sgkIsci: 0.15, sgkIsveren: 0.25, damga: 0 }, p || {});
  s.params.gvOran[1] = 0.2;
  s.ogr[j].yeni[0] = ogr; s.ogr[j].sube = sube; s.ogr[j].mevcut = ogr;
  return s;
}
const norm = (R, s, ad) => R.norm.rows[s.norm.gorevler.findIndex((g) => g.ad === ad)];
const DIGER = 'Diğer Kulüp ve Atölye Öğretmeni', GORSEL = 'Görsel Sanatlar Öğretmeni';

console.log('Örnek 1 – mevcut öğretmenler, ek dersle; grup 10; katsayı 2');
{
  // 50 öğrenci, 2 şube → şube 25 kişi; 25 ÷ 10 = 2,5 → 3 grup.  Görsel 1 × 2 × 3 = 6; Akıl ve Zekâ 1 × 2 × 3 = 6; Kulüp 2 × 2 × 3 = 12 → 24 öğretmen saati.
  // 24 × 2 = 48 birim × 4.500 = 216.000 TL.  Eylül: 48 × 125 × 4 = 24.000; Şubat: 12.000; Temmuz ve Ağustos: 0.
  const s = kur(50, 2, { atolyeOkutan: 'ekders', kulupGrup: 10, atolyeKatsayi: 2 }), R = E.compute(s), e = R.ekDers, s0 = kur(50, 2), R0 = E.compute(s0);
  ok(e.hafta === 36 && e.ay[0].birim === 125, 'eğitim haftası 36, saat maliyeti 125 TL');
  ok(e.grup[2] === 3 && e.saat === 24 && yakin(e.atolye, 216000), `3 grup, 24 öğretmen saati, yıllık 216.000 TL (${e.atolye})`);
  ok(yakin(e.aylik[0], 24000) && yakin(e.aylik[5], 12000) && e.aylik[10] === 0 && e.aylik[11] === 0, 'Eylül 24.000, Şubat 12.000, Temmuz ve Ağustos 0');
  ok(yakin(e.aylik.reduce((a, b) => a + b, 0), 216000), 'aylar toplamı = yıl');
  ok(norm(R, s, DIGER).G === 0 && norm(R, s, GORSEL).G === 0 && norm(R0, s0, DIGER).G === 6 && norm(R0, s0, GORSEL).G === 2, 'atölye / kulüp saati norm kadroya girmez (seçilmeden önce 6 ve 2 saat)');
  ok(R.norm.rows.every((r, i) => [DIGER, GORSEL, 'Akıl ve Zeka Oyunları Öğretmeni'].includes(r.ad) || r.G === R0.norm.rows[i].G), 'öbür görevlerin normu değişmez');
  ok(JSON.stringify(R.norm.cizelge) === JSON.stringify(R0.norm.cizelge), 'öğrencinin gördüğü ders saati değişmez');
  const b = E.compute(kur(50, 2, { atolyeOkutan: 'ekders', kulupGrup: 10, atolyeKatsayi: null })); ok(yakin(b.ekDers.atolye, 216000), 'katsayı boşsa 2');
  const u = E.compute(kur(50, 2, { atolyeOkutan: 'ekders', kulupGrup: 10, atolyeKatsayi: 3 })); ok(yakin(u.ekDers.atolye, 324000), 'katsayı 3 → 324.000');
}
console.log('Örnek 2 – atölye öğretmeni; grup 10');
{
  // Kulüp 2 saat × 2 şube × 3 grup = 12; Akıl ve Zekâ atölyesi 1 × 2 × 3 = 6 → bu görevin norm saati 18; ölçüt 22 → 18 ÷ 22 = 0,818 kişi. Görsel 1 × 2 × 3 = 6.
  const s = kur(50, 2, { atolyeOkutan: 'ogretmen', kulupGrup: 10 }), R = E.compute(s), r = norm(R, s, DIGER);
  ok(r.G === 18 && Math.abs(r.H - 18 / 22) < 1e-12 && norm(R, s, GORSEL).G === 6, `norm saati 18, norm kişi ${r.H.toFixed(3)}; Görsel Sanatlar 6`);
  ok(R.ekDers.toplam === 0, 'ek ders gideri yok');
}
console.log('Örnek 3 – ders dışı görevler: iki görev, iki kişi');
{
  // Vergi oranı her dilimde %20, SGK tavanı yüksek; iki kişinin maaşı asgari ücretin üstünde (istisnalar maaşta tükenir) → 68 TL net = 125 TL maliyet.
  // Ayşe: ELS 2 saat × 1 + Zümre 1 saat × 3 = 5 birim → 5 × 4.500 = 22.500.  Burak: ELS 1 saat × 1 = 1 birim → 4.500.  Toplam 27.000 TL.
  // ELS: 2 kişi, 3 saat → 13.500;  Zümre: 1 kişi, 1 saat × 3 → 13.500.
  const D = [{ id: 'a', ad: 'ELS çalışması', katsayi: 1 }, { id: 'b', ad: 'Zümre çalışması', katsayi: 3 }];
  const hazir = (p, s1, s2, net) => {
    const s = kur(50, 2, p); s.params.saatDuzeni = 'ayri'; s.params.sgkTavanKat = 100; s.params.gvOran = [0.2, 0.2, 0.2, 0.2, 0.2];
    [['Ayş..', s1], ['Bur..', s2]].forEach(([ad, g], i) => { Object.assign(s.personel[i], { ad, tur: 'Kadrolu', sinif: 'Eğitim personeli', gorev: 'Sınıf Öğretmeni', mevcutNet: net || 60000, maasaDahil: 20 }); if (g) s.personel[i].gorevSaat = g; });
    return s;
  };
  const y1 = (a, b) => Math.abs(a - b) < 0.5;
  const R0 = E.compute(hazir({})), R = E.compute(hazir({ gorevDisi: D }, { a: 2, b: 1 }, { a: 1 })), e = R.ekDers;
  ok(y1(R.pers[0].gorevMal, 22500) && y1(R.pers[1].gorevMal, 4500), `kişilerin payı 22.500 ve 4.500 TL (${R.pers[0].gorevMal.toFixed(2)}, ${R.pers[1].gorevMal.toFixed(2)})`);
  ok(e.gorevler[0].kisi === 2 && e.gorevler[0].saat === 3 && y1(e.gorevler[0].tutar, 13500) && e.gorevler[1].kisi === 1 && y1(e.gorevler[1].tutar, 13500) && y1(e.gorev, 27000), 'görev görev: 2 kişi 3 saat 13.500; 1 kişi 1 saat 13.500; toplam 27.000');
  ok(y1(R.ozet.topGider - R0.ozet.topGider, 27000) && y1(R.ozet.personel - R0.ozet.personel, 27000) && y1(R.personelGider - R0.personelGider, 27000) && y1(R.ig.top.personel, R.ozet.personel), 'toplam gidere ve personel giderine bir kez girer');
  ok(yakin(R.ozet.normAcik, R0.ozet.normAcik) && yakin(R.ozet.isletme, R0.ozet.isletme), 'norm açığı ve işletme gideri değişmez');
  ok(R.havuz.kontrol === 0 && y1(R.havuz.toplamTumE - R0.havuz.toplamTumE, 27000), 'maliyet havuzuna da bir kez girer');
  ok(R.nakit.toplam.ekDers === 0 && R.nakit.toplam.net > R0.nakit.toplam.net && R.nakit.toplam.sgk > R0.nakit.toplam.sgk, 'nakitte net ücret, SGK ve muhtasar satırlarında; ayrı satır yok');
  ok(R.bordro[0][18].G === R0.bordro[0][18].G && R.bordro[0][19].G === R0.bordro[0][19].G, 'Temmuz ve Ağustos netinde görev ücreti yok');
  ok(R.norm.rows.every((r, i) => Math.abs(E.N(r.birim) - E.N(R0.norm.rows[i].birim)) < 0.01), 'açık kadronun birim maliyeti görevle artmaz');
  // V.1.2.1: kirası brüte dahil kişi – artan oranlı dilimde kira ve görev aynı kişide olsa da açık kadronun birim maliyeti görevsiz ve kirasız bordrodur
  const kirali = (gorev, kira, kural) => { const s = hazir(Object.assign({ gorevDisi: D }, kural ? { ekDersKurali: kural } : {}), gorev ? { a: 6, b: 2 } : null); s.params.gvOran = [0.15, 0.2, 0.27, 0.35, 0.4]; [1, 2].forEach((k) => { s.params['gvLimit' + k] = [190000, 400000, 1500000, 5300000, null]; }); s.params.sgkTavanKat = 9;
    if (kira) { s.personel[0].kira = 20000; s.personel[0].kiraBrut = 'Brüte dahil'; } s.personel[1].ad = null; return E.compute(s); };
  const dort = (kural) => [kirali(0, 0, kural), kirali(1, 0, kural), kirali(0, 1, kural), kirali(1, 1, kural)].map((r) => r.pers[0].Ykirasiz), kb = dort('bordro'), eski = dort('');
  ok(kb.every((x) => x > 0) && Math.abs(kb[1] - kb[0]) < 0.01 && Math.abs(kb[3] - kb[2]) < 0.01, `görev, kirası brüte dahil kişide de açık kadronun birim maliyetini oynatmaz (${kb.map((x) => x.toFixed(2)).join(', ')})`);
  // kural seçilmemiş kayıtlı çalışma V.1.2'nin rakamında kalır (956.883,89 ve 954.750,80 V.1.2 motorunun sonucudur)
  ok(Math.abs(eski[2] - 956883.89) < 0.01 && Math.abs(eski[3] - 954750.80) < 0.01, `kural seçilmemiş kayıtlı çalışma V.1.2 ile aynı (${eski.map((x) => x.toFixed(2)).join(', ')})`);
  ok(y1(E.compute(hazir({ gorevDisi: [{ id: 'a', ad: 'x', katsayi: null }] }, { a: 2 })).ekDers.gorev, 9000), 'katsayı boşsa 1: 2 saat → 9.000');
  // SGK tavanını aşan kişide görev ücretinden SGK kesilmez: 68 ÷ (1 − 0,20) = 85 TL → 1 birim 85 × 36 = 3.060 TL
  const u = hazir({ gorevDisi: D }, { a: 1 }, null, 900000); u.params.sgkTavanKat = 3;
  ok(y1(E.compute(u).ekDers.gorev, 3060), 'SGK tavanını aşan kişide 3.060 TL');
  // atölye / kulüp ile birlikte: 216.000 (bordro dışında) + 27.000 (bordroda)
  const iki = E.compute(hazir({ gorevDisi: D, atolyeOkutan: 'ekders', kulupGrup: 10 }, { a: 2, b: 1 }, { a: 1 }));
  ok(yakin(iki.ekDers.atolye, 216000) && y1(iki.ekDers.toplam, 243000) && yakin(iki.ozet.personel, iki.personelGider + 216000) && iki.havuz.kontrol === 0 && yakin(iki.ekDers.kademe.reduce((a, b) => a + b, 0), 216000), 'atölye / kulüp ile birlikte 216.000 + 27.000 = 243.000; kademelere bölünür, kaybolmaz');
  ok(yakin(iki.nakit.toplam.ekDers, 216000) && iki.nakit.satir.ekDers[10] === 0 && iki.nakit.satir.ekDers[11] === 0, 'nakitte atölye / kulüp ayrı satırda; tatil aylarına yazılmaz');
  // hesaba girmeyenler
  const ayni = (R1) => R1.personelGider === R0.personelGider && R1.ozet.topGider === R0.ozet.topGider && R1.ozet.vok === R0.ozet.vok && R1.ekDers.gorev === 0 && R1.ekDers.aylik.every((x) => x === 0);
  ok(ayni(E.compute(hazir({ gorevDisi: D }))) && ayni(E.compute(hazir({ gorevDisi: D }, { a: null, zzz: 5 }, {}))), 'saatsiz görev, boş kutu ve tanımı olmayan görev saati hesabı değiştirmez');
  ok(ayni(E.compute(hazir({ gorevDisi: D.map((x) => Object.assign({ ogretmen: 99, saat: 5 }, x)) }))), 'önceki dosyadan kalan toplu değer (99 öğretmen × 5 saat) hesaba girmez');
  const so = hazir({ gorevDisi: D }, { a: 1 }, { a: 1 }); so.personel[0].mevcutNet = null; so.personel[1].tur = null; so.personel[2].gorevSaat = { b: 2 };
  const rs = E.compute(so).ekDers; ok(rs.gorev === 0 && rs.sorun.net === 1 && rs.sorun.tur === 1 && rs.sorun.ad === 1, 'gideri hesaplanamayan satırlar sayılır: net maaş, çalışma türü, ad');
}
console.log('Grup sayısı sınırları');
{
  const g = (o, sb, b) => E.compute(kur(o, sb, { kulupGrup: b })).ekDers.grup[2];
  ok(g(24, 1, 10) === 2 && g(25, 1, 10) === 3 && g(26, 1, 10) === 3, '24 → 2, 25 → 3, 26 → 3 grup');
  ok(g(8, 1, 10) === 1 && g(4, 1, 10) === 1, 'mevcut gruptan küçükse 1 grup');
  ok(g(49, 2, 10) === 2 && g(51, 2, 10) === 3, 'şube ortalaması kesirli: 24,5 → 2, 25,5 → 3');
  ok(g(0, 0, 10) === 1 && g(24, 1, null) === 1, 'öğrencisiz sınıf ve boş kutu: 1');
}
console.log('Değişmezlik');
{
  const r = (p) => JSON.stringify(E.compute(kur(120, 5, p)), (k, v) => (typeof v === 'function' ? undefined : v));
  const A = r({ atolyeOkutan: undefined }), B = r({ atolyeOkutan: 'ogretmen', kulupGrup: null, atolyeKatsayi: null, gorevDisi: [] });
  ok(A === B, 'alanlar hiç yokken ve boş / varsayılanken bütün sonuçlar aynı');
  ok(JSON.stringify(E.compute(kur(120, 5, { atolyeOkutan: 'ogretmen', atolyeKatsayi: 3 })).ozet) === JSON.stringify(E.compute(kur(120, 5)).ozet), 'atölye öğretmeni seçiliyken katsayı sonucu etkilemez');
  const yok = kur(0, 0, { atolyeOkutan: 'ekders', kulupGrup: 10, gorevDisi: [{ id: 'a', ad: 'x', katsayi: 1 }] }); yok.ogr[2].yeni[0] = null;
  const R = E.compute(yok); ok(R.ekDers.toplam === 0 && R.havuz.kontrol === 0, 'öğrenci yokken gider yok, sayı bozulmaz');
}
console.log('Çift sayım uyarısı ve senaryo');
{
  const s = kur(50, 2, { atolyeOkutan: 'ekders' }); s.params.saatDuzeni = 'ayri';
  Object.assign(s.personel[0], { ad: 'Örn.. Kiş..', gorev: DIGER, tur: 'Kadrolu', sinif: 'Eğitim personeli', mevcutNet: 50000, maasaDahil: 6 });
  const R = E.compute(s), k = R.ozet.kontrol[R.ozet.kontrol.length - 1];
  ok(R.ekDers.cift.length === 1 && !k.ok && k.v === 1 && k.ad.indexOf(DIGER) > 0, 'saati ek derse geçen görevin öğretmeni Personel’de duruyorsa uyarı');
  s.params.atolyeOkutan = 'ogretmen'; ok(E.compute(s).ekDers.cift.length === 0, 'atölye öğretmeni seçilince uyarı yok');
  // senaryo: öğrenci %30 azalınca (50 → 35, kural 2 şubeyi korur ya da birleştirir) ek ders ihtiyacı da yeniden hesaplanır
  const R2 = E.compute(kur(50, 2, { atolyeOkutan: 'ekders', kulupGrup: 10 })), x = R2.senaryoAt(-0.3), c = x.sinif[2], gr = Math.max(1, E.xround(c.senOgr / c.senSube / 10, 0));
  const eskiN = E.compute(kur(50, 2)).senaryoAt(-0.3), at = c.senSube * 4 * gr * 2 * 4500;
  ok(yakin(R2.senaryo.needPlan.toplam - R2.senaryo.needPlan.deger.reduce((a, b) => a + b, 0), 216000) && yakin(x.need.toplam - x.need.deger.reduce((a, b) => a + b, 0), at) && eskiN.sube === x.sube, `senaryoda grup ve şube değişince ek ders de değişir (${Math.round(at)} TL)`);
}
if (fail) { console.log('KALDI:', fail); process.exit(1); }
console.log('EK DERS GİDERİ (MOTOR) TESTLERİ GEÇTİ');
