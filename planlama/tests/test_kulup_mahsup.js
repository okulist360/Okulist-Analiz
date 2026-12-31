// Atölye / kulüp: ek ders seçimi okutan kutusunda (ek1 / ek2 / ek3) ve dışarıdan gelen öğretmenin saatlerinin düşülmesi – motor hesabı.
// Bütün rakamlar hayalidir, elle hesaplanmıştır. Ortak zemin test_ek_ders_gider.js ile aynı: haftada 1 ücret birimi = yılda 4.500 TL.
const E = require('../web/engine.js'), fs = require('fs'), path = require('path');
const BOS = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'defaults_state.json'), 'utf8'));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const yakin = (a, b) => Math.abs(a - b) < 0.005, esit = (a, b) => a.length === b.length && a.every((x, i) => yakin(x, b[i]));
const KULUP = 'Diğer Kulüp ve Atölye Öğretmeni', GORSEL = 'Görsel Sanatlar Öğretmeni', AT = [7, 8, 13];
const metin = (r) => JSON.stringify(r, (k, v) => (typeof v === 'function' ? undefined : v));
// ogr: { sınıf: [öğrenci, şube] }; ek: ek ders seçili kademeler; kisiler: personel satırları
function kur(ogr, p, ek, kisiler) {
  const s = E.clone(BOS);
  Object.assign(s.params, { ekUcret: 68, ekTakvim: 'enflasyon', enflasyon: 0, enflasyon2: 0, sgkIsci: 0.15, sgkIsveren: 0.25, damga: 0, saatDuzeni: 'ayri', adsizKurali: 'sayilmaz', atolyeKatsayi: 1 }, p || {});
  s.params.gvOran[1] = 0.2;
  Object.keys(ogr).forEach((j) => { const [n, b] = ogr[j]; s.ogr[j].yeni[0] = n; s.ogr[j].mevcut = n; s.ogr[j].sube = b; });
  AT.forEach((i) => (ek || []).forEach((k) => { s.norm.cizelge[i]['ek' + k] = 1; }));
  (kisiler || []).forEach((x, i) => Object.assign(s.personel[i], { ad: 'Hay.. ' + i, gorev: KULUP, tur: 'Ders Saat Ücretli', sinif: 'Eğitim personeli', ucretliSaat: 500 }, x));
  return s;
}
const rowOf = (R, s, ad) => R.norm.rows[s.norm.gorevler.findIndex((g) => g.ad === ad)];
const DUS = { ekDersMahsup: 'dus' };
// 2. sınıf: Atölye Görsel 1 + Akıl ve Zekâ 1 + Kulüp 2 = şube başına 4 saat; şubesi 25 kişi ve grup 10 ise 3 grup → 12 öğretmen saati
const saat = (j) => { const R = E.compute(kur({ [j]: [20, 1] }, null, [1, 2, 3])); return R.ekDers.saat; };

console.log('Kutu seçimi = önceki okul geneli seçim');
{
  let t = 11; const r = () => (t = (t * 1103515245 + 12345) % 2147483648) / 2147483648;
  let fark = 0, dolu = 0;
  for (let n = 0; n < 40; n++) {
    const ogr = {}; for (let j = 0; j < 9; j++) if (r() < 0.8) ogr[j] = [10 + Math.floor(r() * 90), 1 + Math.floor(r() * 4)];
    const p = { kulupGrup: r() < 0.5 ? 10 : null, atolyeKatsayi: r() < 0.5 ? null : 3, ekDersKurali: r() < 0.5 ? 'bordro' : null, cinsiyetAyri: r() < 0.5 ? 1 : 0 };
    const k = [{ maasaDahil: 5 }, { gorev: GORSEL, tur: 'Kadrolu', mevcutNet: 50000, maasaDahil: 20, ekDers: 2 }];
    const b = E.compute(kur(ogr, p, [1, 2, 3], k)), a = E.compute(kur(ogr, Object.assign({ atolyeOkutan: 'ekders' }, p), null, k));
    const c = E.compute(kur(ogr, p, null, k)), d = E.compute(kur(ogr, Object.assign({ atolyeOkutan: 'ogretmen' }, p), null, k));
    if (metin(a) !== metin(b) || metin(c) !== metin(d) || metin(a.senaryoAt(-0.2)) !== metin(b.senaryoAt(-0.2))) fark++;
    if (b.ekDers.atolye > 0 && c.ekDers.atolye === 0) dolu++;
  }
  ok(fark === 0 && dolu >= 35, `40 rastgele çalışmada iki yön de bayt bayt aynı (ek ders gideri olan ${dolu})`);
}
console.log('Karışık seçim: ilkokul öğretmen, ortaokul ek ders');
{
  // 2. sınıf 20 öğrenci 1 şube: 4 saat; 6. sınıf 20 öğrenci 1 şube: planındaki atölye + kulüp saati
  const o = { 2: [20, 1], 6: [20, 1] }, a6 = saat(6), s = kur(o, null, [3]), R = E.compute(s), e = R.ekDers, K = rowOf(R, s, KULUP);
  ok(saat(2) === 4 && a6 > 0, `2. sınıf 4, 6. sınıf ${a6} saat`);
  ok(esit(e.saatK, [0, 0, a6]) && yakin(e.atolye, a6 * 4500) && esit(e.kademe, [0, 0, a6 * 4500]), `ek ders yalnız ortaokulda: ${a6} × 4.500 = ${a6 * 4500} TL`);
  ok(K.R === 3 && K.S === 0 && rowOf(R, s, GORSEL).R === 1 && rowOf(R, s, GORSEL).S === 0, 'ilkokul saatleri norm kadroda kalır (3 + 1), ortaokulunki çıkar');
  const yalniz = kur(o, null, null); AT.filter((i) => i !== 13).forEach((i) => { yalniz.norm.cizelge[i].ek2 = 1; });
  ok(esit(E.compute(yalniz).ekDers.saatK, [0, 2, 0]), 'satır satır da seçilir: yalnız iki atölye satırı ek ders → 2 saat');
  const x = R.senaryoAt(-0.5), c6 = x.sinif[6]; ok(yakin(x.need.toplam - x.need.deger.reduce((a, b) => a + b, 0), c6.senSube * a6 * 4500), 'senaryoda da yalnız ortaokul');
  const d = E.clone(kur(o, null, [3])); d.norm.cizelge[1].ek3 = 1; ok(metin(E.compute(d)) === metin(R), 'atölye / kulüp olmayan satırdaki işaret hesaba girmez');
}
console.log('Mahsup: 30 − 12 = 18');
{
  // 2. sınıf 150 öğrenci, 5 şube; grup 20 → şube 30 kişi, 30 ÷ 20 = 1,5 → 2 grup; 4 × 5 × 2 = 40 saat. 1. sınıf yok. 30 saat için Görsel (10 saat) öğretmende kalır.
  const o = { 2: [150, 5] }, ek = (p, k) => { const s = kur(o, Object.assign({ kulupGrup: 20 }, p), [2], k); delete s.norm.cizelge[7].ek2; return s; };
  const K12 = [{ maasaDahil: 12, dagitim: 'İlkokul' }], R = E.compute(ek(DUS, K12)), m = R.ekDers.mahsup;
  ok(esit(m.gerek, [0, 30, 0]) && esit(m.dus, [0, 12, 0]) && esit(m.kalan, [0, 18, 0]) && yakin(R.ekDers.saat, 18) && yakin(R.ekDers.atolye, 18 * 4500), '30 saat gerekiyor, 12’si dışarıdan, ek ders 18 saat → 81.000 TL');
  ok(yakin(E.compute(ek(DUS, [{ maasaDahil: 12 }])).ekDers.saat, 18), 'maliyet dağıtımı boş kişi de aynı');
  ok(yakin(E.compute(ek(Object.assign({ atolyeKatsayi: 2 }, DUS), K12)).ekDers.atolye, 162000) && yakin(E.compute(ek(Object.assign({ atolyeKatsayi: 3 }, DUS), K12)).ekDers.atolye, 243000), 'katsayı düşüldükten sonra: 18 × 2 → 162.000; 18 × 3 → 243.000');
  const iki = E.compute(ek(DUS, [K12[0], { tur: 'Kadrolu', mevcutNet: 50000, ucretliSaat: null, maasaDahil: 8, ekDers: 3, dagitim: 'İlkokul' }]));
  ok(yakin(iki.ekDers.saat, 10) && iki.ekDers.mahsup.kisi === 2, 'ders saat ücretli 12 + kadrolu 8 (ek dersi sayılmaz) → 10 saat kalır');
  const faz = E.compute(ek(DUS, [{ maasaDahil: 34, dagitim: 'İlkokul' }])); ok(faz.ekDers.saat === 0 && faz.ekDers.atolye === 0 && esit(faz.ekDers.mahsup.fazla, [0, 4, 0]), '34 saat gelirse ek ders 0, fazla 4 saat');
  const brans = E.compute(ek(DUS, [{ gorev: GORSEL, maasaDahil: 12, dagitim: 'İlkokul' }, { gorev: 'Akıl ve Zeka Oyunları Öğretmeni', maasaDahil: 6, dagitim: 'İlkokul' }]));
  ok(yakin(brans.ekDers.saat, 30) && brans.ekDers.mahsup.kisi === 0, 'branş görevindeki kişi sayılmaz');
  const yarim = E.compute(ek(DUS, [{ maasaDahil: 12, dagitim: 'İlkokul', basAy: 'Mart' }])); ok(yakin(yarim.ekDers.saat, 24), 'Mart’ta başlayan yılın yarısı sayılır (normdaki gibi): 30 − 6 = 24');
  const adsiz = E.compute(ek(DUS, [{ ad: null, maasaDahil: 12, dagitim: 'İlkokul' }])); ok(yakin(adsiz.ekDers.saat, 30), 'adı boş satır sayılmaz');
  const ad = ek(DUS, K12); ad.norm.gorevler.forEach((g) => { if (g.ad === KULUP) { g.ad = 'Hayali Usta Öğretici'; g.atolye = 1; } }); ad.norm.cizelge.forEach((c) => ['okutan1', 'okutan2', 'okutan3'].forEach((k) => { if (c[k] === KULUP) c[k] = 'Hayali Usta Öğretici'; })); ad.personel[0].gorev = 'Hayali Usta Öğretici';
  ok(yakin(E.compute(ad).ekDers.saat, 18), 'görev adı değişse de işaretli görev tanınır');
  // seçilmemiş / kalsın / alan yok: önceki hesap
  const yok = E.compute(ek({}, K12)), kal = E.compute(ek({ ekDersMahsup: 'kalsin' }, K12)), oncu = ek({}, K12); delete oncu.params.ekDersMahsup;
  ok(yakin(yok.ekDers.atolye, 135000) && metin(yok) === metin(kal) && metin(yok) === metin(E.compute(oncu)) && yakin(yok.ekDers.mahsup.kalan[1], 18), 'seçilmeden düşülmez: 30 saat, 135.000 TL; uygulanırsa kalacak saat yine bilinir');
  ok(yok.ekDers.cift.length === 1 && R.ekDers.cift.length === 0 && faz.ekDers.cift.length === 1, 'aynı saat iki kez uyarısı: düşülmezken var, düşülünce yok, fazla saat varsa var');
  const x = R.senaryoAt(-0.4), c = x.sinif[2], g = Math.max(1, E.xround(c.senOgr / c.senSube / 20, 0)), kalan = Math.max(0, c.senSube * 3 * g - 12);
  ok(yakin(x.need.toplam - x.need.deger.reduce((a, b) => a + b, 0), kalan * 4500), `senaryoda da düşülür (${kalan} saat)`);
  ok(R.havuz.kontrol === 0 && yakin(R.ekDers.kademe[1], 81000) && yakin(R.nakit.toplam.ekDers, 81000), 'havuz, kademe ve nakit kalan saatle');
}
console.log('Kademelere dağıtım');
{
  const o = { 2: [150, 5], 6: [100, 5] }, a6 = saat(6) * 5, R = (k, ek) => E.compute(kur(o, DUS, ek || [2, 3], k)).ekDers;
  ok(esit(R([{ maasaDahil: 10, pay: [0, 40, 60] }]).saatK, [0, 20 - 4, a6 - 6]), 'yüzde 40 / 60: 10 saatin 4’ü ilkokuldan, 6’sı ortaokuldan');
  const f = R([{ maasaDahil: 26, dagitim: 'İlkokul' }]); ok(esit(f.saatK, [0, 0, a6]) && esit(f.mahsup.fazla, [0, 6, 0]), 'ilkokulda fazla 6 saat ortaokula geçmez');
  const b = R([{ maasaDahil: 10 }]); ok(esit(b.saatK, [0, 20 - 10 * 20 / (20 + a6), a6 - 10 * a6 / (20 + a6)]), 'dağıtımı boş kişi: okutulacak saat oranında');
  const t = R([{ maasaDahil: 10, dagitim: 'İlkokul' }], [3]); ok(esit(t.saatK, [0, 0, a6]) && t.mahsup.dus[1] === 0, 'öğretmen seçili ilkokulda mahsup yok');
  // ilkokul öğretmende (bu görevin normu 3 × 5 = 15 saat); tek kişi 18 saat, dağıtımı Ortaokul: norm 15 saatini kullanır, yalnız 3 saat düşülür
  const n = R([{ maasaDahil: 18, dagitim: 'Ortaokul' }], [3]); ok(yakin(n.mahsup.dus[2], Math.min(3, a6)), 'normun kullandığı saat ikinci kez düşülmez');
}
console.log('Çift sayım sınırı ve kişinin maliyeti');
{
  const o = { 2: [150, 5], 6: [100, 5] }, a6 = saat(6) * 5, C = (k, ek, p) => E.compute(kur(o, Object.assign({}, DUS, p), ek, k)), top = (a) => a.reduce((x, y) => x + y, 0);
  // yalnız ilkokul normda (bu görevin normu 15 saat), ortaokul ek derste (15 saat): yazılı 21 → 15'i normda, 6 düşülür, 9 kalır
  const n = C([{ maasaDahil: 21, dagitim: 'Ortaokul' }], [3]).ekDers;
  ok(a6 === 15 && yakin(n.mahsup.dus[2], 6) && yakin(n.saat, 9), 'yazılı 21, normda 15 → 6 düşülür, ek ders 9 saat');
  ok(n.mahsup.sinir.length === 1 && yakin(n.mahsup.sinir[0].yazili, 21) && yakin(n.mahsup.sinir[0].norm, 15) && yakin(n.mahsup.sinir[0].dus, 6), 'sınır bilgisi: 21 saatin 15 saati normda');
  ok(C([{ maasaDahil: 10, dagitim: 'Ortaokul' }], [3]).ekDers.mahsup.dus[2] === 0, 'normdan az yazılı saat eksiye inmez, hiç düşülmez');
  const uc = C([{ maasaDahil: 21, pay: [0, 50, 50] }], [1, 2, 3]).ekDers; ok(uc.mahsup.sinir.length === 0 && yakin(top(uc.mahsup.dus), 21), 'üç kademe ek dersteyken sınır etkisiz: 21 saatin tamamı düşülür');
  // norm yalnız anaokulunda kalsın: kulüp satırına anaokulunda okula özgü 2 saat × 3 şube = 6 saat; ilkokul / ortaokul ek derste, kişi yüzde 25 / 75, yazılı 16 → 10 saat 2,5 / 7,5 bölünür
  const s = kur(Object.assign({ 0: [30, 3] }, o), DUS, [2, 3], [{ maasaDahil: 16, pay: [0, 25, 75] }]); s.norm.cizelge.forEach((c) => { c.okutan1 = null; });
  const i = 17; s.norm.cizelge[i].ders = 'Hayali etkinlik'; s.norm.cizelge[i].okutan1 = KULUP; s.norm.cizelge[i].saat = [2, null, null, null, null, null, null, null, null];
  const b = E.compute(s), m = b.ekDers.mahsup, G = rowOf(b, s, KULUP).Q;
  ok(G === 6 && yakin(top(m.dus), 10) && yakin(m.dus[1], 2.5) && yakin(m.dus[2], 7.5), `iki ek ders kademesine kişinin saati oranında: ${m.dus[1]} + ${m.dus[2]} = 10`);
  // kişinin maliyeti ve kademelere dağıtımı mahsuptan etkilenmez
  const kisi = [{ maasaDahil: 10 }, { tur: 'Kadrolu', mevcutNet: 50000, ucretliSaat: null, maasaDahil: 8 }, { gorev: GORSEL, tur: 'Kadrolu', mevcutNet: 45000, ucretliSaat: null, maasaDahil: 20 }];
  ok([[1, 2, 3], [3], [2]].every((ek) => ['bordro', null].every((k) => { const a = C(kisi, ek, { ekDersKurali: k }), y = C(kisi, ek, { ekDersKurali: k, ekDersMahsup: null }); return metin(a.pers) === metin(y.pers) && metin(a.norm.rows.map((r) => [r.R, r.S])) === metin(y.norm.rows.map((r) => [r.R, r.S])) && a.ekDers.saat < y.ekDers.saat; })), 'mahsup açık / kapalı: kişilerin bordrosu ve kademe dağıtımı bayt bayt aynı');
}
console.log('Birden çok işaretli görev');
{
  // 2. ve 6. sınıf 100'er öğrenci / 5'er şube; ilkokul öğretmende (kulüp görevinin normu 15 saat), ortaokul ek derste (15 saat)
  const o = { 2: [100, 5], 6: [100, 5] }, ROB = 'Robotik Atölyesi', EB = 'Ebru Atölyesi', top = (a) => a.reduce((x, y) => x + y, 0);
  const C = (k, ek, p) => { const s = kur(o, Object.assign({}, DUS, p), ek || [3], k); [ROB, EB].forEach((ad, i) => Object.assign(s.norm.gorevler[45 + i], { ad, atolye: 1, grup: 'Eğitim', yontem: 'Sabit', olcut: 1, dagitim: 'Ortaokul', kalem: 'Eğitim' })); return s; };
  const M = (k, ek) => E.compute(C(k, ek)).ekDers;
  // programın varsayılan ücret takvimi: 253 → 458,09 × 16 + 304 → 550,44 × 20 = yılda 18.338,24 TL; katsayı 2
  const s = C([{ maasaDahil: 12, dagitim: 'Ortaokul' }, { gorev: ROB, maasaDahil: 10, dagitim: 'Ortaokul' }], [3]), P0 = E.clone(BOS).params;
  Object.assign(s.params, P0, { saatDuzeni: 'ayri', adsizKurali: 'sayilmaz', ekDersMahsup: 'dus', cinsiyetAyri: 0, ekTakvim: 'enflasyon', enflasyon: 0.27, enflasyon2: 0.4, atolyeKatsayi: null });
  const e = E.compute(s).ekDers, m = e.mahsup;
  ok(esit(m.gerek, [0, 0, 15]) && yakin(e.saat, 5) && yakin(e.atolye, 183382.40), `biri normda dolu (12 < 15), öbürü 10 saat → ek ders 5 saat, 183.382,40 TL (${e.saat} saat, ${e.atolye.toFixed(2)})`);
  ok(yakin(m.gorevDus[KULUP], 0) && yakin(m.gorevDus[ROB], 10) && m.sinir.length === 1 && m.sinir[0].ad === KULUP && m.sinir[0].dus === 0, 'görev başına: 0 ve 10 saat; sınıra takılan yalnız ilki');
  // kulüp 25 saat (normda 15 → 10 kullanılabilir), dağıtımı Ortaokul; Robotik 6 saat → 15 gerekiyor: ilk paylaşım 12,1 / 2,9; sınırdan artan Robotik’e geçer → 15
  const a = M([{ maasaDahil: 25, dagitim: 'Ortaokul' }, { gorev: ROB, maasaDahil: 6, dagitim: 'Ortaokul' }]); ok(yakin(a.saat, 0) && yakin(a.mahsup.gorevDus[KULUP], 10) && yakin(a.mahsup.gorevDus[ROB], 5) && yakin(a.mahsup.bosta[2], 1), '10 + 6 kullanılabilir, 15 gerekiyor → ek ders 0, 1 saat fazla');
  // iki kademe ek derste: ilkokul 20, ortaokul 15; norm yok, sınır etkisiz. Kulüp 10 İlkokul; Robotik 30, yüzde 50 / 50 → ilkokul 10 + 15 = 25 → 20, ortaokul 15
  const b = M([{ maasaDahil: 10, dagitim: 'İlkokul' }, { gorev: ROB, maasaDahil: 30, pay: [0, 50, 50] }], [2, 3]); ok(esit(b.mahsup.dus, [0, 20, 15]) && yakin(b.mahsup.bosta[1], 5) && b.mahsup.sinir.length === 0, 'iki görev, iki kademe: 20 + 15; ilkokulda 5 saat fazla');
  const c = M([{ maasaDahil: 26, dagitim: 'İlkokul' }, { gorev: ROB, maasaDahil: 5, dagitim: 'Ortaokul' }], [2, 3]); ok(esit(c.saatK, [0, 0, 10]), 'bir görevin ilkokuldaki fazlası ortaokula geçmez');
  // üç görev, birinin kullanılabilir saati 0: 0 + 4 + 7 = 11 → 4 saat kalır
  const d = M([{ maasaDahil: 14, dagitim: 'Ortaokul' }, { gorev: ROB, maasaDahil: 4, dagitim: 'Ortaokul' }, { gorev: EB, maasaDahil: 7, dagitim: 'Ortaokul' }]); ok(yakin(d.saat, 4) && yakin(d.mahsup.gorevDus[KULUP], 0) && yakin(d.mahsup.gorevDus[ROB], 4) && yakin(d.mahsup.gorevDus[EB], 7), 'üç görev, birinin sınırı 0: 4 + 7 = 11 düşülür, 4 saat kalır');
  // rastgele: hiçbir görev kendi kullanılabilir saatini aşmaz; ek ders kalan kademede boşta saat kalmaz; mahsup kapalıyken tutar değişmez
  let t = 29; const r = () => (t = (t * 1103515245 + 12345) % 2147483648) / 2147483648; let kotu = 0, sinirli = 0;
  for (let n = 0; n < 60; n++) {
    const k = [KULUP, KULUP, ROB, EB].map((g) => ({ gorev: g, maasaDahil: Math.floor(r() * 24), pay: r() < 0.3 ? null : [0, Math.floor(r() * 100), Math.floor(r() * 100)] })).map((x) => { if (!x.pay) { delete x.pay; x.dagitim = r() < 0.5 ? 'Ortaokul' : null; } return x; });
    const ek = r() < 0.5 ? [3] : [2, 3], q = C(k, ek), R = E.compute(q), z = R.ekDers.mahsup, hak = (g) => Math.max(0, rowOf(R, q, g).J - rowOf(R, q, g).G);
    if ([KULUP, ROB, EB].some((g) => (z.gorevDus[g] || 0) > hak(g) + 1e-6) || Math.abs(top(z.dus) - top(Object.values(z.gorevDus))) > 1e-6 || z.dus.some((x, i) => x > z.gerek[i] + 1e-6 || x < 0 || (z.kalan[i] > 1e-6 && z.bosta[i] > 1e-6))) kotu++;
    if (z.sinir.length) sinirli++;
  }
  ok(kotu === 0 && sinirli >= 10, `60 rastgele çalışma: sınır aşılmaz, ek ders kalan kademede boşta saat kalmaz (sınıra takılan ${sinirli})`);
}
console.log('Aynı adlı görev satırları, azami düşüm, boş dağıtım, elle kaldırılan kutu');
{
  // programın varsayılan ücret takvimi: 1 saat × katsayı 2 = yılda 36.676,48 TL. 2. sınıf 20, 6. sınıf 15 saat (100'er öğrenci / 5'er şube)
  const ROB = 'Robotik Atölyesi', EB = 'Ebru Atölyesi', P0 = E.clone(BOS).params, o = { 2: [100, 5], 6: [100, 5] }, top = (a) => a.reduce((x, y) => x + y, 0);
  const C = (ogr, ek, gor, k, f) => { const s = kur(ogr, null, ek, k); Object.assign(s.params, E.clone(P0), { saatDuzeni: 'ayri', adsizKurali: 'sayilmaz', ekDersMahsup: 'dus', cinsiyetAyri: 0, ekTakvim: 'enflasyon', enflasyon: 0.27, enflasyon2: 0.4, atolyeKatsayi: null });
    gor.forEach((g, i) => Object.assign(s.norm.gorevler[45 + i], { grup: 'Eğitim', yontem: 'Sabit', olcut: 1, dagitim: 'Ortaokul', kalem: 'Eğitim' }, g)); if (f) f(s); return s; };
  const M = (...x) => E.compute(C(...x)).ekDers, tl = (e, saat, t) => yakin(e.saat, saat) && yakin(e.atolye, t);
  // aynı ad: 6 saatlik kişi, gereken 35 → 29 saat; işaret hangi satırda olursa olsun kişi bir kez sayılır
  const k6 = [{ gorev: ROB, maasaDahil: 6, dagitim: 'Ortaokul' }], ad2 = (a, b, k, ek) => M(o, ek || [1, 2, 3], [{ ad: ROB, atolye: a }, { ad: ROB, atolye: b }], k || k6), tek = M(o, [1, 2, 3], [{ ad: ROB, atolye: 1 }], k6);
  ok(tl(tek, 29, 1063617.92) && [[1, 1], [1, 0], [0, 1]].every(([a, b]) => { const e = ad2(a, b); return tl(e, 29, 1063617.92) && e.mahsup.kisi === 1 && e.mahsup.yazili === 6 && e.mahsup.gorevler.filter((g) => g.ad === ROB).length === 1 && yakin(e.mahsup.gorevDus[ROB], 6); }), 'aynı adlı iki satır (ikisi ya da biri işaretli): 1 kişi, 6 saat → 29 saat, 1.063.617,92 TL');
  ok(yakin(ad2(0, 0).saat, 35) && ad2(0, 0).mahsup.kisi === 0, 'iki satırın ikisi de işaretsiz: düşülmez');
  const b60 = M({ 2: [400, 20], 6: [400, 20] }, [1, 2, 3], [{ ad: ROB, atolye: 1 }, { ad: ROB, atolye: 1 }], [{ gorev: ROB, maasaDahil: 60, dagitim: 'İlkokul' }]); ok(yakin(b60.saat, 80), '60 saat İlkokul, gereken 80 + 60 → 80 saat kalır (60 değil)');
  // sınır da bir kez: kulüp görevi iki satır, normu 15 (ilkokul öğretmende), yazılı 21 → 6 düşülür
  const s2 = M(o, [3], [{ ad: KULUP, atolye: 1 }], [{ maasaDahil: 21, dagitim: 'Ortaokul' }]); ok(yakin(s2.saat, 9) && s2.mahsup.sinir.length === 1, 'aynı adlı iki satırda çift sayım sınırı bir kez: 21 − 15 = 6');
  // iki kademede azami: kulüp 24 saat yüzde 50 / 50, normu 12 (12 şube anasınıfı) → 12 kullanılabilir; Robotik 20 saat İlkokul. Azami: Robotik 20 ilkokul + kulüp 12 ortaokul → 3 saat
  const x2 = M(Object.assign({ 0: [120, 12] }, o), [2, 3], [{ ad: ROB, atolye: 1, dagitim: 'İlkokul' }], [{ maasaDahil: 24, pay: [0, 50, 50] }, { gorev: ROB, maasaDahil: 20, dagitim: 'İlkokul' }], (s) => { s.norm.cizelge[8].okutan1 = KULUP; });
  ok(tl(x2, 3, 110029.44) && esit(x2.mahsup.dus, [0, 20, 12]) && yakin(x2.mahsup.gorevDus[KULUP], 12) && yakin(x2.mahsup.gorevDus[ROB], 20), `sınırlı görevin saati, öbür görevin karşılayamadığı kademeye gider: 20 + 12 → 3 saat, 110.029,44 TL (${x2.saat})`);
  // dağıtımı boş kişi, görev “Ders saati” yöntemli ve dağıtımı bir kademe: norm 20 (ilkokul) + ek ders 15 (ortaokul) oranında; 30 × 15 / 35 = 12,86; sınır 30 − 20 = 10
  const x3 = (dg) => M(o, [3], [{ ad: ROB, atolye: 1, yontem: 'Ders saati', olcut: 20, dagitim: dg }], [{ gorev: ROB, maasaDahil: 30 }], (s) => AT.forEach((i) => { s.norm.cizelge[i].okutan2 = ROB; }));
  ok(['Ortaokul', 'İlkokul', 'Öğrenci', 'Branş saatleri'].every((d) => tl(x3(d), 5, 183382.40)), 'dağıtımı boş kişi, “Ders saati” yöntemli görev: 10 saat düşülür → 5 saat, 183.382,40 TL (görevin dağıtımı ne olursa olsun)');
  ok(yakin(M(o, [2, 3], [{ ad: ROB, atolye: 1 }], [{ gorev: ROB, maasaDahil: 10 }]).mahsup.dus[2], 10), 'ders saatiyle bulunmayan görevde kişi görevin dağıtımını izler');
  // aynı adlı satırların dağıtımı farklı: tanım ilk satırdan (kişinin maliyet payı gibi), işaret herhangi birinden. Kişi 30 saat, payı Ortaokul → 15 düşülür → 20 saat
  const z1 = (a, b, d1, d2) => M(o, [2, 3], [{ ad: ROB, atolye: a, dagitim: d1 }, { ad: ROB, atolye: b, dagitim: d2 }], [{ gorev: ROB, maasaDahil: 30 }]);
  ok([[0, 1], [1, 0], [1, 1]].every(([a, b]) => { const e = z1(a, b, 'Ortaokul', 'Branş saatleri'); return tl(e, 20, 733529.60) && esit(e.mahsup.dus, [0, 0, 15]); }), 'aynı ad, farklı dağıtım: işaret hangi satırda olursa olsun ilk satırın dağıtımı → 20 saat, 733.529,60 TL');
  ok([[0, 1], [1, 0], [1, 1]].every(([a, b]) => tl(z1(a, b, 'Branş saatleri', 'Ortaokul'), 5, 183382.40)), 'ilk satır Branş saatleri: 30 saat 20 / 15 oranında düşülür → 5 saat, 183.382,40 TL');
  // görevin normda saati yoksa “Ders saati” yönteminde de seçilen dağıtım izlenir: ilkokulda 20 saat ek ders, kişi 10 saat, payı Ortaokul → düşülmez
  const n0 = M({ 2: [100, 5] }, [2], [{ ad: ROB, atolye: 1, yontem: 'Ders saati', olcut: 20 }], [{ gorev: ROB, maasaDahil: 10 }]); ok(tl(n0, 20, 733529.60) && top(n0.mahsup.dus) === 0, 'normda saati olmayan “Ders saati” görevi seçilen dağıtımı izler → 20 saat, 733.529,60 TL');
  // Sabit yöntemde normda saat olsa da seçilen dağıtım izlenir: normu 6 (anaokulu), kişi 30 → 24 kullanılabilir, payı Ortaokul → 15 düşülür
  const sb = M(Object.assign({ 0: [20, 1] }, o), [2, 3], [{ ad: ROB, atolye: 1 }], [{ gorev: ROB, maasaDahil: 30 }], (s) => Object.assign(s.norm.cizelge[17], { ders: 'Hayali etkinlik', okutan1: ROB, saat: [6, null, null, null, null, null, null, null, null] }));
  ok(tl(sb, 20, 733529.60) && esit(sb.mahsup.dus, [0, 0, 15]), 'Sabit yöntemli görev, normda saati olsa da seçilen dağıtımı izler → 20 saat, 733.529,60 TL');
  // kaydırmada sınıra takılan: kulüp 40 saat yüzde 50 / 50, normu 20 → 20; Robotik 20 saat İlkokul, normu 6 → 14. Oranlı paylaşımda Robotik 12 ile sınırına varmaz; kaydırmayla 14 olur → 34 düşülür, 1 kalır
  const kd2 = M(Object.assign({ 0: [20, 1] }, o), [2, 3], [{ ad: ROB, atolye: 1, dagitim: 'İlkokul' }], [{ maasaDahil: 40, pay: [0, 50, 50] }, { gorev: ROB, maasaDahil: 20, dagitim: 'İlkokul' }], (s) => { s.norm.cizelge.forEach((c) => { c.okutan1 = null; }); [[KULUP, 20], [ROB, 6]].forEach(([g, h], i) => Object.assign(s.norm.cizelge[17 + i], { ders: 'Hayali etkinlik ' + i, okutan1: g, saat: [h, null, null, null, null, null, null, null, null] })); });
  const kr = kd2.mahsup.sinir.find((x) => x.ad === ROB); ok(yakin(kd2.saat, 1) && kd2.mahsup.sinir.length === 2 && !!kr && yakin(kr.yazili, 20) && yakin(kr.norm, 6) && yakin(kr.dus, 14), 'kaydırmayla sınırına varan görev de “sınıra takıldı” bilgisinde: yazılı 20, normda 6, düşülen 14');
  // elle kaldırılan kutu: ad kulüp / atölye olsa da kişi sayılmaz
  const isr = (ad, a) => M(o, [1, 2, 3], [Object.assign({ ad }, a === undefined ? {} : { atolye: a })], [{ gorev: ad, maasaDahil: 6, dagitim: 'Ortaokul' }]);
  ok([ROB, 'Satranç Kulübü'].every((ad) => yakin(isr(ad, 0).saat, 35) && isr(ad, 0).mahsup.kisi === 0 && !(ad in isr(ad, 0).mahsup.gorevDus) && yakin(isr(ad, 1).saat, 29) && yakin(isr(ad).saat, 29)), 'adı kulüp / atölye, kutusu elle kaldırılmış: 35 saat; işaretli ya da işaret alanı yok: 29 saat');
  ok(yakin(isr('Hayali Usta', 1).saat, 29) && yakin(isr('Hayali Usta').saat, 35), 'adı kulüp olmayan görev yalnız işaretliyse sayılır');
  // kaba kuvvet: küçük tam sayılı çalışmalarda bütün bölüşümler denenir (görev × kademe tam saat); motorun toplamı en büyüğüyle aynı olmalı
  let t = 71; const r = () => (t = (t * 1103515245 + 12345) % 2147483648) / 2147483648, z = (n) => Math.floor(r() * n); let n = 0, fark = 0, sinirli = 0, cok = 0, ornek = '';
  const enCok = (ger, G) => { let son = new Set(['0,0,0']); G.forEach(({ h, hak }) => { const y = new Set(); son.forEach((q) => { const d = q.split(',').map(Number); for (let a = 0; a <= h[0]; a++) for (let b = 0; b <= h[1]; b++) for (let c = 0; c <= h[2]; c++) if (a + b + c <= hak && d[0] + a <= ger[0] && d[1] + b <= ger[1] && d[2] + c <= ger[2]) y.add([d[0] + a, d[1] + b, d[2] + c].join()); }); son = y; }); return Math.max(...[...son].map((q) => top(q.split(',').map(Number)))); };
  while (n < 600) {
    const ogr = { 0: [20, 1 + z(2)], 2: [20, 1 + z(2)], 6: [20, 1 + z(2)] }, ad = [KULUP, ROB, EB], kd = ['Anaokulu', 'İlkokul', 'Ortaokul'];
    const k = ad.flatMap((g) => kd.map((d) => ({ gorev: g, maasaDahil: z(3) ? z(7) : 0, dagitim: d }))), nr = ad.map(() => [z(2), z(3), z(3)]);
    const s = C(ogr, [1, 2, 3], [{ ad: ROB, atolye: 1 }, { ad: EB, atolye: 1 }], k, (q) => ad.forEach((g, i) => Object.assign(q.norm.cizelge[17 + i], { ders: 'Hayali etkinlik ' + i, okutan1: g, okutan2: g, okutan3: g, okutan3E: null, saat: [nr[i][0], null, nr[i][1], null, null, null, nr[i][2], null, null] })));
    const R = E.compute(s), m = R.ekDers.mahsup, G = ad.map((g, i) => { const w = rowOf(R, s, g), h = [0, 1, 2].map((q) => k[i * 3 + q].maasaDahil); return { h, hak: Math.max(0, w.J - w.G), G: w.G }; });
    if (![...m.gerek, ...G.map((x) => x.hak)].every(Number.isInteger)) { fark++; ornek = 'tam sayı değil'; break; }
    n++; const d = top(m.dus), b = enCok(m.gerek, G); if (m.sinir.length) sinirli++; if (G.filter((x) => x.hak > 0).length > 1) cok++;
    if (Math.abs(d - b) > 1e-6 || m.dus.some((x, i) => x > m.gerek[i] + 1e-6 || x < -1e-9) || G.some((x, i) => (m.gorevDus[ad[i]] || 0) > x.hak + 1e-6) || Math.abs(top(Object.values(m.gorevDus)) - d) > 1e-6) { fark++; ornek = ornek || JSON.stringify([m.gerek, G, m.dus, b]); }
  }
  ok(fark === 0 && n === 600 && sinirli > 200 && cok > 300, `kaba kuvvet: ${n} rastgele çok görevli çalışmada düşülen saat = bütün bölüşümlerin en büyüğü, fark ${fark} (sınıra takılan ${sinirli}, birden çok görevi saatli ${cok}) ${ornek}`);
}
console.log('Tek işaretli görev: önceki sonuç');
{
  // 2. sınıf 20 saat, 6. sınıf 15 saat; elle: [saat, dağıtım, ek ders kademeleri] → kademe başına düşülen (norm 15 saat ilkokul öğretmendeyken)
  [[12, 'İlkokul', [2, 3], [0, 12, 0]], [26, 'İlkokul', [2, 3], [0, 20, 0]], [20, 'Ortaokul', [3], [0, 0, 5]], [12, 'Ortaokul', [3], [0, 0, 0]], [24, null, [3], [0, 0, 9]], [32, null, [3], [0, 0, 15]], [30, 'İlkokul', [3], [0, 0, 0]]].forEach(([h, dg, ek, d]) => {
    const m = E.compute(kur({ 2: [100, 5], 6: [100, 5] }, DUS, ek, [{ maasaDahil: h, dagitim: dg }])).ekDers.mahsup; ok(esit(m.dus, d), `${h} saat, ${dg || 'dağıtımı boş'}, ek ders ${ek.length === 2 ? 'iki kademede' : 'ortaokulda'} → ${d.join(' / ')}`); });
}
console.log('Görev adı kuralı');
ok(['ATÖLYE ÖĞRETMENİ', 'Atolye ogretmeni', 'Kulup Öğretmeni', 'KULÜP', 'Robotik Kulübü Öğretmeni', KULUP].every((a) => E.atolyeGorevi({ ad: a })) && ![GORSEL, 'Akıl ve Zeka Oyunları Öğretmeni', 'Sınıf Öğretmeni', ''].some((a) => E.atolyeGorevi({ ad: a })), 'büyük / küçük ve Türkçe harf duyarsız; branş görevleri almaz');
ok(['Klüp Öğretmeni', 'KLUP', 'Satranç Klübü', 'Atelye Öğretmeni', 'ATELYE', 'Bilim Kulübü', 'Kulüpler Koordinatörü', 'Robotik Kulübünde Görevli', 'Kulüb Öğretmeni'].every((a) => E.atolyeGorevi({ ad: a })), 'Klüp / Klup, Atelye, Kulübü, Kulüpler, Kulübünde tanınır');
ok(!['Kulübe Bekçisi', 'KULÜBE BEKÇİSİ', 'Kulübeci', 'Kulübede Görevli', 'Kulüb', 'Kulvar', 'Görsel Sanatlar', 'Akıl ve Zeka Oyunları'].some((a) => E.atolyeGorevi({ ad: a })), '“Kulübe …” (yazılırken “Kulüb” de), Kulvar ve branşlar tanınmaz');
ok(!E.atolyeMi('Satranç Klübü') && E.atolyeMi('Satranç Kulübü'), 'ders adı kuralı değişmez: kayıtlı çalışmada başka yazılmış ders ek derse geçmez');
if (fail) { console.log('KALDI:', fail); process.exit(1); }
console.log('KULÜP EK DERS VE MAHSUP (MOTOR) TESTLERİ GEÇTİ');
