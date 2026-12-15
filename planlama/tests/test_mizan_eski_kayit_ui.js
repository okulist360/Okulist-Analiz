// Kayıt Ücreti Planlama mizanı – canlıdaki eski kayıt ve 'kendi' kipi şeridi (sınama, 15.12.2026).
//  kaydında orj / mizanKip / fatura.mizan yoktur; fatura verisi varsa kip 'program', satırlar program satırı (fark 0) → canlıyla birebir.
// Veri test_mizan_duzeltme_ui.js ile aynı (hayali kurum).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const gom = (F) => html.replace('<!--FATURA_VERISI-->', '<script id="fatura-verisi" type="application/json">' + JSON.stringify(F).replace(/<\//g, '<\\/').replace(/<!--/g, '\\u003c!--') + '</script>');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 1 : t);

async function ac(sayfa, depo) {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(sayfa || html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { if (depo) win.localStorage.setItem(depo[0], depo[1]); } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  await new Promise((r) => setTimeout(r, 250));
  return { w, errors, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}

const GIDER = {
  calismaYili: 2026, kesim: '2026-10', gercekAy: 2, gercekDonem: 'Eylül–Ekim 2026', tahminDonem: 'Kasım 2026 – Ağustos 2027',
  kurumBuyume: 0.228585, kurumKalemSayisi: 9, buyumeDonemi: '',
  kalemler: [
    { kod: '740.03', ad: 'İaşe ve yemek giderleri', gecenDonem: 5338194.33, gecenAyni: 990117.64, gercek: 1237874.24, gecenKalan: 4348076.69, buyume: 0.244473, kalemBuyume: 0.244473, buyumeKaynak: 'kalem', beklenen: 6648939.19, satir: 280 },
    { kod: '740.06', ad: 'Elektrik, su, doğalgaz', gecenDonem: 891229.82, gecenAyni: 59297.70, gercek: 75767.73, gecenKalan: 831932.12, buyume: null, kalemBuyume: null, buyumeKaynak: 'yok', beklenen: 907699.85, satir: 36 },
    { kod: '740.11', ad: 'Etkinlik, gezi ve yarışma giderleri', gecenDonem: 0, gecenAyni: 0, gercek: 120000, gecenKalan: 0, buyume: null, kalemBuyume: null, buyumeKaynak: 'tek_seferlik', beklenen: 120000, satir: 1 },
    // geçen dönem kalanı eksi (aynı aylarda iade sonrası): düzeltmede alt sınır sıçraması olmamalı
    { kod: '770.02', ad: 'Kira', gecenDonem: 30000, gecenAyni: 50000, gercek: 10000, gecenKalan: -20000, buyume: 0.1, kalemBuyume: 0.1, buyumeKaynak: 'kalem', beklenen: -12000, satir: 4 },
  ],
};
const F = {
  tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'Deneme Koleji|2027|2026-11-18T10:00:00', olusturma: '2026-11-18T10:00:00', kurum: 'Deneme Koleji', butceYili: 2027,
  mizan: [{ kod: '740.03.001', ad: 'Yemek', c: 5338194.33, d: 990117.64, e: 1237874.24, da: 0, ea: 0 }, { kod: '740.06.001', ad: 'Enerji', c: 891229.82, d: 59297.70, e: 75767.73, da: 20000, ea: 25000 },
    { kod: '740.11.001', ad: 'Etkinlik', c: 0, d: 0, e: 120000, da: 0, ea: 0 }, { kod: '770.02.001', ad: 'Kira', c: 30000, d: 50000, e: 10000, da: 0, ea: 0 }],
  gider: GIDER, dagilim: [], digerGelir: [], satis: null,
};

(async () => {
  const a = await ac(gom(F));
  const idx = (kod) => a.ev(`S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '${kod}')`);
  console.log('E) canlıdaki eski kayıt: orj / kip / program mizanı yok → program kipi, canlıyla birebir; yeni veride tablo tazelenir');
  //  faturaUygula: S.mizan = F.mizan (orj yok); S.fatura saklanır (mizan alanı yok). Canlıda fatura verili kodda mizan etkisizdi:
  // canlının sonucu = mizansız hesap (bu örnekte bütün mizan kodları fatura kodu).
  const canliKayit = async (degistir) => {
    const x = await ac(); x.ev(`faturaDosyasi(${JSON.stringify(F)});`);
    const k = x.J('S'); k.mizan.forEach((m) => { delete m.orj; }); delete k.ui.mizanKip; delete k.fatura.mizan;
    if (degistir) degistir(k);
    x.w.close(); const y = await ac(); y.ev(`loadObj(${JSON.stringify(k)})`); return y;
  };
  const canliSonuc = (x) => x.J(`(() => { const s = E.clone(S); s.mizan = []; return E.compute(s).ig.rows.map((r) => [r.G, r.H, r.J]); })()`);
  const simdi = (x) => x.J(`R.ig.rows.map((r) => [r.G, r.H, r.J])`);
  const c = await canliKayit();
  ok(c.ev('S.ui.mizanKip') === 'program' && c.ev(`S.mizan.slice(0, 4).every((m) => m.orj && m.orj.e === m.e)`), 'dokunulmamış kayıt → program kipi, satırlar program satırı (orj = bugünkü değer)');
  ok(JSON.stringify(simdi(c)) === JSON.stringify(canliSonuc(c)), 'dokunulmamış kayıt: bütün işletme gideri rakamları canlıyla birebir');
  const not_ = c.w.document.getElementById('mizanKipMsg');
  ok(not_ && /düzeltmeler artık İşletme Giderleri’ne yansır/.test(not_.textContent) && !/dön/.test(not_.textContent), 'Başlangıç’ta bir kerelik bilgi notu (düğmeye yönlendirmez)');
  const F2c = JSON.parse(JSON.stringify(F)); F2c.kimlik = F.kimlik + '-aralik'; F2c.mizan[0].e = 1300000; F2c.gider.kalemler[0].gercek = 1300000;
  c.ev(`faturaDosyasi(${JSON.stringify(F2c)})`);
  ok(c.ev('S.mizan[0].e') === 1300000 && c.ev('S.mizan[0].orj.e') === 1300000 && !c.J(`R.ig.rows[${idx('740.03')}].mizanElle`) && !/korundu/.test(c.ev('JSON.stringify(FATURA_MSG)')),
     'sonraki ay verisi yüklenince tablo programın verisiyle tazelenir (740.03 bu yıl Eylül–Kasım 1.300.000), düzeltme sayılmaz');
  ok(c.J(`R.ig.rows[${idx('740.03')}].E`) === 1300000, '740.03 tahmini yeni gerçekleşenle hesaplanır (eski tablo değeri takılı kalmaz)');
  const c2 = await canliKayit((k) => { k.mizan[0].e = 1247874.24; k.mizan[1].d = 70000; });
  ok(c2.ev('S.ui.mizanKip') === 'program' && JSON.stringify(simdi(c2)) === JSON.stringify(canliSonuc(c2)),
     'mizanı canlıda elle değiştirilmiş kayıt: program kipi, canlıda etkisiz kalan değişiklik bugün de etkisiz (rakamlar canlıyla birebir)');
  const c3 = await canliKayit((k) => { delete k.fatura; });
  ok(c3.ev('S.ui.mizanKip') === 'kendi' && !c3.w.document.getElementById('mizanKipMsg'),
     'faturasız (yalnız elle mizan) kayıt → kendi (eskisi gibi)');
  c3.ev(`go('mizan')`);
  const s3 = c3.w.document.getElementById('mizanKip');
  ok(s3 && s3.style.display !== 'none' && /fatura\) verisini yükleyin/.test(s3.textContent), 'kendi kipinde fatura verisi yokken şerit görünür, dönmek için veriyi yüklemeyi söyler');
  const c4 = await ac(); c4.ev(`faturaDosyasi(${JSON.stringify(F)});`);
  const k4 = c4.J('S'); k4.ui.mizanKip = 'kendi'; delete k4.fatura.mizan; k4.mizan.forEach((m) => { delete m.orj; });
  c4.ev(`loadObj(${JSON.stringify(k4)})`);
  c4.ev(`go('mizan')`);
  const s4 = c4.w.document.getElementById('mizanKip');
  ok(s4 && s4.style.display !== 'none' && /yeniden yükleyin/.test(s4.textContent) && !s4.querySelector('[data-act="mizan-programa-don"]'), 'kendi kipinde program mizanı yokken şerit “yeniden yükleyin” der, düğme yok');
  c4.ev(`ACT['mizan-programa-don']()`);
  ok(c4.errors.some((e) => /yeniden yükleyin/.test(e)) && c4.ev('S.ui.mizanKip') === 'kendi', 'programın mizan verisi yoksa dönüş “verisi yeniden yükleyin” der, hiçbir şey değişmez');
  c4.errors.length = 0;
  c4.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { kimlik: F.kimlik + '-eski' }))})`);
  ok(c4.ev('S.ui.mizanKip') === 'kendi' && c4.ev('S.fatura.mizan.length') === F.mizan.length, 'yeniden yükleme kipi değiştirmez, programın mizanı saklanır');
  c4.ev(`ACT['mizan-programa-don']()`);
  ok(c4.ev('S.ui.mizanKip') === 'program' && c4.J(`R.ig.rows[${idx('740.03')}].E`) === 1237874.24, 'artık dönülebilir: kip program, 740.03 faturadan');

  console.log('E2) kendi kipinde mizanınızda olmayan faturasız kod görünür; düzeltilmiş satırın kodu yeni veride yoksa adıyla söylenir');
  const Fk3 = JSON.parse(JSON.stringify(F)); Fk3.kimlik = F.kimlik + '-f3'; Fk3.mizan.push({ kod: '760.01.001', ad: 'Reklam', c: 40000, d: 10000, e: 12000, da: 0, ea: 0 });
  const k5 = await ac(); k5.ev(`faturaDosyasi(${JSON.stringify(Fk3)});`);
  k5.ev(`ACT['mizan-clear']()`);
  k5.ev(`S.mizan[0] = Object.assign(MIZAN_BOS(), { kod: '740.03', ad: 'Yemek', c: 5000000, d: 900000, e: 1200000 }); touch(); buildAll();`);
  k5.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, Fk3, { kimlik: Fk3.kimlik + '-2' }))})`);
  k5.ev(`go('mizan')`);
  const s5 = k5.w.document.getElementById('mizanKip');
  ok(k5.ev('S.ui.mizanKip') === 'kendi' && s5 && /1 kod mizanınızda yok, sayılmıyor/.test(s5.textContent) && /760\.01\.001/.test(s5.textContent), 'şerit: “1 kod mizanınızda yok, sayılmıyor: 760.01.001 …”');
  ok(/1 kod mizanınızda yok/.test(k5.ev('JSON.stringify(FATURA_MSG)')), 'yükleme iletisi de aynı kodu sayar');
  const k6 = await ac(); k6.ev(`faturaDosyasi(${JSON.stringify(Fk3)});`);
  k6.ev(`S.mizan[4].e = 15000; touch();`);
  const Fk4 = JSON.parse(JSON.stringify(F)); Fk4.kimlik = F.kimlik + '-f4';
  k6.ev(`faturaDosyasi(${JSON.stringify(Fk4)})`);
  const m6 = k6.ev('JSON.stringify(FATURA_MSG)');
  ok(/1 düzeltilmiş satırın hesabı yeni veride yok; elle satır olarak korundu: 760\.01\.001 Reklam/.test(m6) && k6.ev(`S.mizan.some((m) => m.kod === '760.01.001' && !m.orj && m.e === 15000)`),
     'program kipinde kodu yeni veride olmayan düzeltilmiş satır elle satır olarak kalır ve iletide adıyla yazılır');
  const Fk5 = JSON.parse(JSON.stringify(F)); Fk5.kimlik = F.kimlik + '-f5';
  for (let i = 0; i < 505; i++) Fk5.mizan.push({ kod: '770.09.' + String(i).padStart(3, '0'), ad: 'Hayali ' + i, c: 1, d: 1, e: 1, da: 0, ea: 0 });
  const k7 = await ac(); k7.ev(`faturaDosyasi(${JSON.stringify(Fk5)})`);
  const m7 = k7.ev('JSON.stringify(FATURA_MSG)');
  ok(/500 satırı aştı/.test(m7) && !/tek tıkla/.test(m7), '500 satır iletisinde ilgisiz “(tek tıkla …)” eki yok');
  [c, c2, c3, c4, k5, k6, k7].forEach((x) => x.w.close());          // bellek: rastgele dizi bölümü çok pencere açar

  console.log(fail ? `✗ ${fail} test BAŞARISIZ` : 'MİZAN ESKİ KAYIT TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
