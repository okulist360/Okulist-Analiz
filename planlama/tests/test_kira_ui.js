// Personel: kirası kurumca ödenen çalışan (kararlar 09.12.2026). Sütunlar tablonun sonunda: aylık kira (mevcut), kira artış ayı,
// brüte dahil mi (kişi başı), bütçe yılı kira toplamı. Artış: her ay kendi takvim yılının yıllık enflasyonu ÷ 12 (mevcut yıl = MEB artış
// dayanağı (ÜFE + TÜFE) / 2, bütçe yılı = enflasyon, sonraki yıl = enflasyon2); artış ayında önceki 12 ayın toplamı. Beyanname net (17.12.2026: aylık bileşik, kayan 12 ay – Engine.ayKat)
// önerisinden ve (11.12.2026) elle yazılan netten mevcut kira brüte dahilde düşülür. Kira boşsa hesap birebir eskisi gibi.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const ayni = (a, b) => JSON.stringify(a) === JSON.stringify(b);
setTimeout(() => {
  ev(`ACT.sample(); go('personel');`);
  const i = ev(`R.pers.findIndex((o, k) => o.active && S.personel[k].tur === 'Kadrolu' && o.R > 0 && !S.personel[k].belge)`);
  ok(i >= 0, 'örnek veride kadrolu kişi: satır ' + (i + 1));
  // 1) kira boş: hesap birebir (alan yok / null / 0)
  const OZ = (s) => `(function () { const r = E.compute(${s}); return { oz: r.ozet, motor: r.motor, y: r.pers.map((o) => [o.Y, o.R, o.S, o.T, o.netOneri]) }; })()`;
  const yok = J(OZ('S')), nul = J(OZ(`(function () { const s = clone(S); s.personel.forEach((p) => { p.kira = null; p.kiraAy = null; p.kiraBrut = null; }); return s; })()`));
  const sif = J(OZ(`(function () { const s = clone(S); s.personel.forEach((p) => { p.kira = 0; p.kiraAy = 'Mart'; p.kiraBrut = 'Brüte dahil'; }); return s; })()`));
  ok(ayni(yok, nul) && ayni(yok, sif), 'kira boş / 0: özet, motor ve personel maliyeti birebir aynı');
  // 2) elle hesaplanmış örnek: mevcut yıl %24, bütçe yılı %30, sonraki yıl %36; kira 10.000 TL
  ev(`S.params.tefeTufe = 0.24; S.params.enflasyon = 0.30; S.params.enflasyon2 = 0.36; touch();`);
  const y0 = ev(`R.pers[${i}].Y`), g0 = J(`R.bordro[${i}].map((r) => r.G)`), top0 = ev('R.ozet.topGider'), acik0 = ev('R.ozet.normAcik');
  const dene = (ay, brut) => { ev(`S.personel[${i}].kira = 10000; S.personel[${i}].kiraAy = ${JSON.stringify(ay)}; S.personel[${i}].kiraBrut = ${JSON.stringify(brut)}; touch();`); return J(`R.pers[${i}].kiraAy`); };
  const beklenen = {
    'Ocak': [...Array(12).fill(12400), ...Array(8).fill(16120)],                                         // 0,24 → 12.400; 13. ay 0,30 → 16.120
    // gider endeksi (17.12.2026): önceki 12 ayın aylık bileşik artışı – 1,24^(4/12) × 1,30^(8/12) = 1,27969
    'Eylül': [...Array(8).fill(10000), ...Array(12).fill(12797)],
    // 1,24^(10/12) × 1,30^(2/12) = 1,24978 → 12.498; 12.498 × 1,30^(10/12) × 1,36^(2/12) (1,30980) = 16.370
    'Mart': [10000, 10000, ...Array(12).fill(12498), ...Array(6).fill(16370)],
  };
  const byToplam = { 'Ocak': 178560, 'Eylül': 153564, 'Mart': 173208 };     // Eylül 12 × 12.797; Mart 6 × 12.498 + 6 × 16.370
  Object.keys(beklenen).forEach((ay) => {
    const k = dene(ay, 'Brüte dahil değil');
    ok(ayni(k, beklenen[ay]), `artış ayı ${ay}: aylık kira ${k[0]} → ${k[19]} (elle hesap)`);
    ok(ev(`R.pers[${i}].kiraBY`) === byToplam[ay] && Math.abs(ev(`R.pers[${i}].Y`) - y0 - byToplam[ay]) < 1e-6,
      `${ay}: bütçe yılı kira ${byToplam[ay]} TL; brüte dahil değil → işveren maliyetine aynen eklenir`);
  });
  ok(Math.abs(ev('R.ozet.topGider') - top0 - byToplam['Mart']) < 1e-3 && Math.abs(ev('R.ozet.normAcik') - acik0) < 1e-6,
    'kira toplam gidere aynen yansır; norm kadro açığının birim maliyeti değişmez (kira kişiye özel)');
  ok(ev(`R.pers[${i}].uyari`).indexOf('Kira') < 0, 'artış ayı ve seçim doluyken kira uyarısı yok');
  // 3) brüte dahil: ödenecek nete eklenir, brütleşir (maliyet artışı kiradan büyük)
  // 11.12.2026: brüte dahilde elle yazılan net kira dahil sayılır – karşılaştırma için net 10.000 artırılır (kira sonrası net = önceki net)
  ev(`S.personel[${i}].mevcutNet += 10000;`);
  dene('Mart', 'Brüte dahil');
  const g1 = J(`R.bordro[${i}].map((r) => r.G)`);
  ok(g1.every((g, b) => Math.abs(g - g0[b] - beklenen['Mart'][b]) < 1e-6), 'brüte dahil: her ayın ödenecek netine o ayın kirası eklenir');
  ok(Math.abs(ev('R.ozet.normAcik') - acik0) < 1e-6, 'brüte dahilde de norm kadro açığı değişmez (kirasız bordro ayrı izlenir)');
  ok(ev(`R.pers[${i}].Y`) - y0 > byToplam['Mart'], `brüte dahil: maliyet artışı ${Math.round(ev(`R.pers[${i}].Y`) - y0)} > kira ${byToplam['Mart']} (SGK + vergi)`);
  ev(`S.personel[${i}].mevcutNet -= 10000; touch();`);
  // 4) uyarılar
  ev(`S.personel[${i}].kiraAy = null; S.personel[${i}].kiraBrut = null; touch();`);
  const u = ev(`R.pers[${i}].uyari`);
  ok(u.indexOf('Kira artış ayı seçilmedi') >= 0 && u.indexOf('Kira brüte dahil mi seçilmedi') >= 0 && ayni(J(`R.pers[${i}].kiraAy`), Array(20).fill(10000)), 'artış ayı / seçim boş: uyarı; kira artmaz, aynen gider');
  // 5) beyanname net önerisinden mevcut kira yalnız brüte dahilde düşülür
  ev(`S.personel[${i}].belge = { ad: S.personel[${i}].ad, brut: 80000, net: 60000, gun: 30 }; S.personel[${i}].mevcutNet = null; S.personel[${i}].kira = null; touch();`);
  const o0 = ev(`R.pers[${i}].netOneri`);
  const oneri = (sec) => { ev(`S.personel[${i}].kira = 10000; S.personel[${i}].kiraBrut = ${JSON.stringify(sec)}; touch();`); return [ev(`R.pers[${i}].netOneri`), ev(`R.pers[${i}].R`)]; };
  ok(o0 === 60000 && ayni(oneri('Brüte dahil'), [50000, 50000]), 'brüte dahil: beyanname neti 60.000 − kira 10.000 = öneri 50.000');
  ok(ayni(oneri('Brüte dahil değil'), [60000, 60000]), 'brüte dahil değil: öneri beyanname netinin kendisi (60.000; karar 09.12.2026)');
  ok(ayni(oneri(null), [60000, 60000]), 'seçim boş: kira düşülmez (60.000)');
  oneri('Brüte dahil');
  // 5b) karar 11.12.2026: brüte dahilde elle yazılan net de kira dahil sayılır (elle hesap)
  const elle = (net, kira, sec) => { ev(`S.personel[${i}].mevcutNet = ${net}; S.personel[${i}].kira = ${kira}; S.personel[${i}].kiraBrut = ${JSON.stringify(sec)}; touch();`); return [ev(`R.pers[${i}].R`), ev(`S.personel[${i}].mevcutNet`), ev(`R.pers[${i}].kiraNetYazi`)]; };
  ok(ayni(elle(63600, 30000, 'Brüte dahil'), [33600, 63600, 'kira sonrası 33.600']), 'elle 63.600 + kira 30.000 brüte dahil: hesapta 33.600; yazılan rakam 63.600 kalır');
  ok(ayni(elle(63600, 30000, 'Brüte dahil değil'), [63600, 63600, '']), 'aynı kişi brüte dahil değil: 63.600, yazı yok');
  ok(ayni(elle(63600, 30000, null), [63600, 63600, '']), 'seçim boş: 63.600');
  const e0 = elle(20000, 30000, 'Brüte dahil');
  ok(e0[0] === 0 && ev(`R.pers[${i}].uyari`).indexOf('kira sonrası net 0 alındı') >= 0, 'kira netten büyük: 0 + uyarı');
  ev(`S.personel[${i}].belge = { ad: S.personel[${i}].ad, brut: 100000, net: 75000, gun: 30 }; S.personel[${i}].mevcutNet = null; S.personel[${i}].kira = 30000; S.personel[${i}].kiraBrut = 'Brüte dahil'; touch();`);
  ok(ev(`R.pers[${i}].R`) === 45000 && ev(`R.pers[${i}].kiraNetYazi`) === '', 'beyanname 75.000 + kira 30.000 brüte dahil: 45.000 (değişmedi)');
  ev(`go('personel'); 1`); const mn = q(`[data-path="personel.${i}.mevcutNet"]`); mn.value = '63.600'; fire(mn, 'input'); fire(mn, 'change');
  ok(q(`[data-p="pers.${i}.kiraNetYazi"]`).textContent === 'kira sonrası 33.600' && q(`[data-path="personel.${i}.mevcutNet"]`).value.replace(/\D/g, '') === '63600', 'ekran: kutuda 63.600, yanında “kira sonrası 33.600”');
  // kayıtlı çalışma: sürüm bayrağı yoksa Başlangıç'ta bir kez sayı ile not (ad yok)
  ev(`(function () { const x = clone(S); delete x.params.kiraSurum; loadObj(x); go('baslangic'); })()`);
  ok(!!q('#kiraMsg') && q('#kiraMsg').textContent.indexOf(' 1 kişide') >= 0 && ev('S.params.kiraSurum') === 2, 'eski kayıt: Başlangıç notu “1 kişide”, bayrak 2');
  ev(`loadObj(clone(S)); go('baslangic');`);
  ok(!q('#kiraMsg'), 'yeniden yüklenince not çıkmaz');
  ev(`delete S.personel[${i}].belge; S.personel[${i}].mevcutNet = ${yok.y[i][1]}; touch();`);
  // 6) ekran: dört sütun, V.1.2'nin altı sütunundan (başladığı ay, çalışma oranı, hazırlık ödeneği) önce; girişler S'ye yazar
  ev(`S.personel[${i}].kira = null; S.personel[${i}].kiraAy = null; S.personel[${i}].kiraBrut = null; go('personel');`);
  const ths = [...w.document.querySelectorAll('#tblpers thead tr:first-child th')].map((t) => t.textContent);
  ok(ths.slice(-10, -6).join(' | ') === 'Aylık kira (mevcut, kurum öder) | Kira artış ayı | Kira brüte dahil mi? | 2027 kira (12 ay)', 'kira sütunları: ' + ths.slice(-10, -6).join(' | '));
  const tr = w.document.querySelectorAll('#tblpers tbody tr')[i];
  ok(tr.children.length === ths.length && q('#tblpers tr.tot').children.length === ths.length, 'satır ve toplam satırında sütun sayısı başlıkla aynı');
  const kin = q(`[data-path="personel.${i}.kira"]`), ain = q(`[data-path="personel.${i}.kiraAy"]`), bin = q(`[data-path="personel.${i}.kiraBrut"]`);
  kin.value = '10.000'; fire(kin, 'input'); fire(kin, 'change');
  ain.value = 'Eylül'; fire(ain, 'change'); bin.value = 'Brüte dahil değil'; fire(bin, 'change');
  ok(ev(`S.personel[${i}].kira`) === 10000 && ev(`S.personel[${i}].kiraAy`) === 'Eylül' && ev(`S.personel[${i}].kiraBrut`) === 'Brüte dahil değil', 'ekrandan girilen kira, ay ve seçim kaydedilir');
  ok(ev(`R.pers[${i}].kiraBY`) === 153564 && ev('R.personelToplam.kira') === 153564, 'bütçe yılı kira ve toplam satırı 153.564');
  // çalışma türü boş: kira gidere girmez, sütun ve toplam da 0 (09.12.2026)
  const tur0 = ev(`S.personel[${i}].tur`);
  ev(`S.personel[${i}].tur = null; touch();`);
  ok(ev(`R.pers[${i}].kiraBY`) === 0 && ev('R.personelToplam.kira') === 0 && ev(`R.pers[${i}].uyari`).indexOf('Çalışma türü seçilmedi') >= 0, 'çalışma türü boş: kira sütunu ve toplam 0, uyarı var');
  ev(`S.personel[${i}].tur = ${JSON.stringify(tur0)}; touch();`);
  ok(ev(`R.pers[${i}].kiraBY`) === 153564, 'tür seçilince kira yeniden sayılır');
  // 7) yıl devri: yeni yılın mevcut kirası bütçe yılının Aralık kirası, artış ayı ve seçim aynen
  ev(`S.personel[${i}].kiraAy = 'Mart'; touch();`);
  const yeni = J(`yearRollover(S, R).personel[${i}]`);
  ok(yeni.kira === 12498 && yeni.kiraAy === 'Mart' && yeni.kiraBrut === 'Brüte dahil değil', `yıl devri: mevcut kira ${yeni.kira} (Aralık), ay ve seçim aynen`);
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKİRA TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
