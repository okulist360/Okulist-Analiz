// Mizanda elle düzeltme işletme giderlerine yansır (istek 14.12.2026)
// Fatura verisiyle dolan mizan satırı programın değerini m.orj'da saklar; düzeltilen koda yalnız mizandaki fark eklenir (büyüme faturadan).
// Elle hesap (740.03, kalem büyümesi 0,244473): bu yıl Eylül–Kasım +10.000 TL → bu yıl tahmini +10.000 TL (gerçekleşene eklenir);
// bütçe yılı (bu çalışmanın oranları %27 ve %40) +10.000 × (1 + 4/12 × %27 + 8/12 × %40) = +10.000 × 1,356667 = +13.567 TL (yuvarlama ±1).
// 740.06 (büyüme yok → genel enflasyon %27): geçen yıl Eylül–Kasım +10.000 TL → kalan aylar −10.000 → bu yıl tahmini −12.700 TL.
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
  // mizan düzeltmesinin eski yöntemdeki (kalem büyümesi) sonuçları sınanır; enflasyon + öğrenci endeksi (17.12.2026) test_gider_endeks.js'te
  w.eval(`DEFAULTS.params.giderYontem = 'eski'; SAMPLE.params.giderYontem = 'eski'; S.params.giderYontem = 'eski'; touch();`);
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
  const { ev, J, w } = a;
  ok(a.errors.length === 0, 'gömülü veriyle açılışta hata yok ' + JSON.stringify(a.errors.slice(0, 3)));
  const idx = (kod) => ev(`S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '${kod}')`);
  const row = (kod) => J(`R.ig.rows[${idx(kod)}]`);
  const sayilar = () => J(`[R.ig.rows.map((r) => [r.G, r.H, r.J]), R.ig.top, R.toplamGider === undefined ? null : R.toplamGider]`);
  ok(ev(`S.mizan.slice(0, 3).every((m) => m.orj && m.orj.e === m.e)`), 'fatura verisiyle dolan mizan satırı programın değerini saklar (orj)');
  // Tutar görünümü (15.12.2026; kural 07.12.2026): nokta binlik, kuruş varsa virgül + iki hane – hesap / kayıt değişmez
  ev(`go('mizan')`);
  const mzDeger = (r, c) => ev(`(document.querySelector('[data-g="mz"][data-r="${r}"][data-c="${c}"]') || {}).value`);
  ok(mzDeger(0, 2) === '5.338.194,33' && mzDeger(1, 3) === '59.297,70' && mzDeger(1, 5) === '20.000' && mzDeger(1, 6) === '25.000' && mzDeger(2, 2) === '0',
    'mizan tutarları nokta binlik + iki kuruş hanesiyle görünür (59.297,70; tam sayı 20.000) ' + JSON.stringify([mzDeger(0, 2), mzDeger(1, 3), mzDeger(1, 5), mzDeger(2, 2)]));
  ok(ev(`tutarYazi(9592.5)`) === '9.592,50' && ev(`tutarYazi(5060224.4)`) === '5.060.224,40' && ev(`tutarYazi(512.5)`) === '512,50' && ev(`tutarYazi(-1234.5)`) === '-1.234,50'
    && ev(`dispBlur(512.5, 'tl')`) === '512,50' && ev(`dispBlur(28075.5, 'num')`) === '28.075,50' && ev(`dispBlur(12.5, 'num')`) === '12,5' && ev(`dispBlur(0.005, 'tl')`) === '0,01',
    'aynı biçimleyici: 9.592,50 · 5.060.224,40 · 512,50; büyük tutar giriş hücreleri (asgari ücret 28.075,50) de iki hane; küçük sayı (saat 12,5) değişmez');
  ok(ev(`S.mizan[1].d`) === 59297.7 && ev(`S.mizan[0].c`) === 5338194.33, 'görünüm değişti, kayıtlı değer aynı (59297,7)');
  const once = sayilar(), y0 = row('740.03'), e0 = row('740.06'), t0 = row('740.11');
  // düzeltme yokken rakamlar yalnız fatura verisiyle aynı: mizanı boş durumla karşılaştır
  const eski = J(`(() => { const s = E.clone(S); s.mizan = []; const r = E.compute(s); return r.ig.rows.map((x) => [x.G, x.H, x.J]); })()`);
  ok(JSON.stringify(eski) === JSON.stringify(once[0]), 'düzeltme yokken bütün işletme gideri rakamları yalnız fatura verisiyle birebir aynı');
  const tablo = (x) => x.J(`S.mizan.filter((m) => m.kod || m.orj).map((m) => [m.kod, m.c, m.d, m.e, m.da, m.ea, m.orj ? m.orj.kod : null])`);
  const sirali = (t) => JSON.stringify(t.slice().sort((a, b) => String(a[0]).localeCompare(String(b[0]))));
  ok(!y0.mizanElle && y0.kaynak === 'fatura', 'düzeltme yokken kaynak fatura, “elle düzeltildi” işareti yok');

  console.log('A) elle hesaplanmış örnek');
  ev(`go('mizan')`);
  const hucre = (i, c) => w.document.querySelector(`[data-g="mz"][data-r="${i}"][data-c="${c}"]`);
  const yaz = (i, c, v) => { const el = hucre(i, c); el.value = v; el.dispatchEvent(new w.Event('input', { bubbles: true })); el.dispatchEvent(new w.Event('change', { bubbles: true })); el.dispatchEvent(new w.Event('blur')); };
  yaz(0, 4, '1247874,24');
  ok(ev('S.mizan[0].e') === 1247874.24, 'Mizan › 740.03.001 bu yıl Eylül–Kasım 1.237.874,24 → 1.247.874,24 (+10.000)');
  const y1 = row('740.03');
  const etkin = y1.enf;
  ok(y1.mizanElle && y1.G - y0.G === 10000, `bu yıl tahmini +10.000 TL (${y0.G} → ${y1.G})`);
  ok(ev('E.N(S.params.enflasyon)') === 0.27 && ev('E.N(S.params.enflasyon2)') === 0.4 && near(etkin, 4 / 12 * 0.27 + 8 / 12 * 0.40, 1e-9) && near(y1.H - y0.H, 13566.67), `bütçe yılı +10.000 × ${(1 + etkin).toFixed(4)} = +${Math.round(10000 * (1 + etkin))} TL (${y1.H - y0.H})`);
  ok(near(y1.F, 0.244473, 1e-9) && y1.buyumeKaynak === 'kalem', 'büyüme oranı ve dayanağı faturadan kalır');
  const digerAyni = J(`R.ig.rows.map((r, i) => [r.kod, r.H])`).every(([kod, h], i) => kod === '740.03' || once[0][i][1] === h || [24, 49].includes(ev(`S.ig[${i}].row`)) || ev(`S.ig[${i}].tip`) !== 'veri');
  ok(digerAyni, 'yalnız düzeltilen kodun rakamı değişir');
  ok(hucre(0, 4).parentElement.classList.contains('mzElle') && !hucre(0, 2).parentElement.classList.contains('mzElle'), 'Mizan: yalnız değiştirilen hücre sarı (mzElle)');
  const btn = w.document.querySelector('[data-act="mizan-geri"][data-mi="0"]');
  ok(btn && btn.style.display !== 'none' && btn.textContent === 'Programdan gelen değere dön', 'satırda “Programdan gelen değere dön” düğmesi görünür');
  ok(w.document.querySelector('[data-act="mizan-geri"][data-mi="1"]').style.display === 'none', 'değişmeyen satırda düğme gizli');
  ok(/elle düzeltilen satır: 1/.test(w.document.getElementById('mizanSum').textContent), 'özet satırı: elle düzeltilen satır: 1');
  // geçen yıl Eylül–Kasım +10.000 → kalan aylar −10.000
  yaz(1, 3, '69297,70');
  const e1 = row('740.06');
  ok(e1.mizanElle && near(e1.kalan, e0.kalan - 10000, 1e-6) && near(e1.F, 0.27, 1e-12) && near(e1.G - e0.G, -12700), `740.06 geçen yıl Eylül–Kasım +10.000 → kalan −10.000, bu yıl tahmini ${e1.G - e0.G} (≈ −10.000 × ${(1 + e1.F).toFixed(3)})`);
  // elle eklenen satır (tek seferlik kalem): tek seferlik kural korunur, gerçekleşene eklenir
  const bos = ev(`S.mizan.findIndex((m, i) => i > 2 && E.blank(m.kod))`);
  yaz(bos, 0, '740.11.002'); yaz(bos, 1, 'Gezi'); yaz(bos, 4, '5000');
  const t1 = row('740.11');
  ok(t1.mizanElle && t1.G === t0.G + 5000 && t1.buyumeKaynak === 'tek_seferlik', `elle eklenen satır: tek seferlik kalem 120.000 → ${t1.G} (oranlanmaz)`);
  ok(w.document.querySelector(`[data-act="mizan-geri"][data-mi="${bos}"]`).textContent === 'Elle eklenen satırı sil', 'elle eklenen satırda düğme “Elle eklenen satırı sil”');
  ev(`go('ig')`);
  const dayanak = [...w.document.querySelectorAll('td[data-bk]')].map((td) => td.textContent);
  ok(dayanak.some((t) => t.indexOf('Mizandan (elle düzeltildi)') === 0), 'İşletme Giderleri dayanak sütununda “Mizandan (elle düzeltildi)”');
  ok(dayanak.filter((t) => t.indexOf('Mizandan (elle düzeltildi)') === 0).length === 3, 'üç düzeltilen kodda işaret var');

  console.log('B) kaydet, yeniden aç');
  const kayit = J('JSON.stringify(S)'), anahtar = ev('STORE_KEY');
  const b = await ac(gom(F), [anahtar, kayit]);
  ok(b.errors.length === 0, 'yeniden açılışta hata yok');
  ok(b.J(`R.ig.rows[${idx('740.03')}].G`) === y1.G && b.J(`R.ig.rows[${idx('740.03')}].mizanElle`), 'yeniden açınca düzeltme ve rakam korunur (fatura verisi yeniden uygulanmaz)');
  b.ev(`go('mizan')`);
  ok(b.w.document.querySelector('[data-g="mz"][data-r="0"][data-c="4"]').parentElement.classList.contains('mzElle'), 'yeniden açınca hücre yine sarı');

  console.log('C) programdan gelen değere dön');
  b.w.document.querySelector('[data-act="mizan-geri"][data-mi="0"]').click();
  ok(b.ev('S.mizan[0].e') === 1237874.24 && b.w.document.querySelector('[data-g="mz"][data-r="0"][data-c="4"]').value === '1.237.874,24', 'değer programdan gelene döner, kutuda da görünür');
  ok(b.J(`R.ig.rows[${idx('740.03')}].G`) === y0.G && !b.J(`R.ig.rows[${idx('740.03')}].mizanElle`), '740.03 eski rakamına döner, işaret kalkar');
  b.w.document.querySelector(`[data-act="mizan-geri"][data-mi="${bos}"]`).click();
  ok(b.ev(`E.blank(S.mizan[${bos}].kod)`) && b.J(`R.ig.rows[${idx('740.11')}].G`) === t0.G, 'elle eklenen satır silinir, tek seferlik kalem eski rakamına döner');

  console.log('D) fatura verisi yeniden yüklenince düzeltme korunur');
  const F2 = JSON.parse(JSON.stringify(F)); F2.kimlik = 'Deneme Koleji|2027|2026-12-14T10:00:00'; F2.mizan[1].c = 900000; F2.gider.kalemler[1].gecenDonem = 900000; F2.gider.kalemler[1].gecenKalan = 840702.30;
  b.ev(`faturaDosyasi(${JSON.stringify(F2)})`);
  ok(b.ev('S.mizan[1].d') === 69297.70 && b.ev('S.mizan[1].orj.d') === 59297.70 && b.ev('S.mizan[1].orj.c') === 900000 && b.ev('S.mizan[1].c') === 900000,
     'hücre bazında: düzeltilen hücre (geçen yıl Eylül–Kasım) korunur, dokunulmamış hücre (tam dönem) yeni veriden gelir, orj yeni veriden');
  ok(b.ev('S.mizan[0].e') === 1237874.24 && !b.ev('E.mizanSatirDegisti(S.mizan[0])'), 'düzeltilmemiş satır yeni veriyle güncellenir');
  ok(/elle düzeltilen 1 satır korundu/.test(b.ev('JSON.stringify(FATURA_MSG)')), 'yükleme iletisi: “elle düzeltilen 1 satır korundu”');
  ok(b.J(`R.ig.rows[${idx('740.06')}].mizanElle`), '740.06 hâlâ “elle düzeltildi”');

  // E) canlıdaki eski kayıt ve kendi kipi şeridi: test_mizan_eski_kayit_ui.js (ayrı süreç; bellek)

  console.log('F) yeniden yüklemede yalnız düzeltilen hücre korunur');
  const d = await ac(gom(F));
  const dr = (kod) => d.J(`R.ig.rows[${idx(kod)}]`);
  d.ev(`S.mizan[0].c = 5348194.33; touch();`);                     // yalnız tam dönem +10.000
  const F3 = JSON.parse(JSON.stringify(F)); F3.kimlik = 'Deneme Koleji|2027|2026-12-18T10:00:00';
  Object.assign(F3.mizan[0], { c: 5400000, d: 1000000, e: 1500000 });
  Object.assign(F3.gider.kalemler[0], { gecenDonem: 5400000, gecenAyni: 1000000, gercek: 1500000, gecenKalan: 4400000 });
  d.ev(`faturaDosyasi(${JSON.stringify(F3)})`);
  ok(d.ev('S.mizan[0].c') === 5348194.33 && d.ev('S.mizan[0].d') === 1000000 && d.ev('S.mizan[0].e') === 1500000 && d.ev('S.mizan[0].orj.c') === 5400000,
     'tam dönem düzeltmesi korunur; geçen yıl ve bu yıl Eylül–Kasım yeni veriden gelir');
  const d3 = dr('740.03');
  ok(d3.mizanElle && d3.E === 1500000 && near(d3.kalan, 4400000 + (5348194.33 - 5400000), 1e-6) && d3.G === Math.round(1500000 + (4400000 + 5348194.33 - 5400000) * 1.244473),
     `740.03: gerçekleşen yeni veriden (1.500.000), kalan = 4.400.000 + (düzeltme − yeni program değeri) → G ${d3.G}`);
  ok(/740\.03\.001 geçen yıl tam dönem: programın yeni değeri 5\.400\.000,00, sizin düzeltmeniz 5\.348\.194,33 korundu/.test(d.ev('FATURA_MSG.metin')),
     'iletide: “programın yeni değeri 5.400.000,00, sizin düzeltmeniz 5.348.194,33 korundu”');
  d.ev(`go('mizan')`);
  const dh = (i, c) => d.w.document.querySelector(`[data-g="mz"][data-r="${i}"][data-c="${c}"]`).parentElement.classList.contains('mzElle');
  ok(dh(0, 2) && !dh(0, 3) && !dh(0, 4), 'yalnız tam dönem hücresi sarı');
  d.ev(`S.mizan[0].ad = 'Yemek (elle ad)'; touch();`);
  const F4 = JSON.parse(JSON.stringify(F3)); F4.kimlik += '-2';
  d.ev(`faturaDosyasi(${JSON.stringify(F4)})`);
  ok(d.ev('S.mizan[0].ad') === 'Yemek (elle ad)' && !d.ev(`E.mizanHucreDegisti(S.mizan[0], 'ad')`), 'elle değiştirilen hesap adı yeniden yüklemede korunur, düzeltme sayılmaz');

  console.log('G) eksi kalanlı kodda sıçrama yok');
  const k0 = dr('770.02');
  d.ev(`S.mizan[3].e = 11000; touch();`);
  const k1 = dr('770.02');
  ok(k0.kalan === -20000 && k1.mizanElle && k1.kalan === -20000 && k1.G - k0.G === 1000, `770.02 (kalan −20.000): bu yıl +1.000 → bu yıl tahmini +1.000 (${k1.G - k0.G})`);
  d.ev(`S.mizan[3].d = 40000; touch();`);
  ok(dr('770.02').kalan === -10000, 'geçen yıl Eylül–Kasım −10.000 → kalan −10.000 (alt sınır yok, düzeltmesiz yolla aynı kural)');

  console.log('H) kararlar: Ağustos sütunu ve boşaltılan hücre');
  const e06 = dr('740.06');
  d.ev(`S.mizan[1].da = 99999; S.mizan[1].ea = 88888; touch();`);
  ok(!dr('740.06').mizanElle && dr('740.06').G === e06.G, 'fatura verili kalemde Ağustos sütunlarının değişmesi “elle düzeltildi” sayılmaz, rakam değişmez');
  ok(/Ağustos sütunları kullanılmaz/.test(d.w.document.getElementById('v-mizan').textContent), 'Mizan açıklaması: fatura verili kalemde Ağustos sütunları kullanılmaz');
  const y3 = dr('740.03');
  d.ev(`S.mizan[0].c = null; touch();`);
  ok(dr('740.03').C === 5400000 && dr('740.03').G === Math.round(1500000 + 4400000 * 1.244473), 'dolu hücre boşaltılınca programdan gelen değere dönülmüş sayılır (yeni kalem × 4 kuralına düşmez)');
  ok(y3.G !== dr('740.03').G && !d.ev(`E.mizanHucreDegisti(S.mizan[0], 'c')`), 'boş hücre düzeltme sayılmaz');
  d.ev(`go('mizan')`);
  const yer = (i, c) => d.w.document.querySelector(`[data-g="mz"][data-r="${i}"][data-c="${c}"]`);
  ok(/5\.400\.000/.test(yer(0, 2).placeholder) && yer(0, 3).placeholder === '', `boşaltılan hücrede programın değeri silik görünür (“${yer(0, 2).placeholder}”), dolu hücrede görünmez`);
  const sat1 = yer(1, 0).closest('tr');
  ok(!sat1.querySelector('td.mzElle') && sat1.querySelector('[data-act="mizan-geri"]').style.display === 'none',
     'Mizan sayfası da fatura verili kodda Ağustos sütunu değişikliğini düzeltme saymaz (sarı yok, düğme yok – İşletme Giderleri ile tutarlı)');

  console.log("I) 'kendi' kipi: “Tabloyu temizle” → mizanda satırı olan kodda mizan toplamı faturanın YERİNE (karar 14.12.2026)");
  // Elle hesap: temizle + yalnız 740.03.005'e bu yıl 10.000 → 740.03: C 0, D 0, E 10.000; kalan 0; C = 0 ve E > 0 → yeni kalem: 10.000 × 12 / 2 = 60.000.
  const f = await ac(gom(F));
  const fr = (kod) => f.J(`R.ig.rows[${idx(kod)}]`);
  const g0f = fr('740.03').G, fTemiz = tablo(f);
  ok(f.ev('S.ui.mizanKip') === 'program', 'fatura verisiyle açılış: tablo programın mizanı (kip program)');
  f.ev(`ACT['mizan-clear'](); S.mizan[0] = { kod: '740.03.005', ad: 'Elle', c: null, d: null, e: 10000, da: null, ea: null }; touch();`);
  ok(f.ev('S.ui.mizanKip') === 'kendi', '“Tabloyu temizle” → kip kendi');
  const i3 = fr('740.03');
  ok(i3.mizanYerine && i3.C === 0 && i3.D === 0 && i3.E === 10000 && near(i3.kalan, 0, 1e-6) && i3.G === 60000, `740.03: C 0, D 0, E 10.000, kalan 0 → G 60.000 (${i3.G})`);
  ok(!fr('740.06').mizanElle && fr('740.06').E === 75767.73, 'mizanda satırı olmayan kod faturadan');
  f.ev(`go('ig')`);
  ok(/Kendi mizanınızdan \(faturanın yerine\)/.test(f.w.document.getElementById('v-ig').textContent), 'İşletme Giderleri dayanağında “Kendi mizanınızdan (faturanın yerine)”');
  f.ev(`go('mizan')`);
  const serit = () => f.w.document.getElementById('mizanKip');
  ok(/Kendi mizanınız kullanılıyor: 1 hesap kodu mizanınızdan, 3 kod faturadan geliyor/.test(serit().textContent) && serit().querySelector('[data-act="mizan-programa-don"]'),
     'Mizan şeridi: “Kendi mizanınız kullanılıyor: 1 hesap kodu mizanınızdan, 3 kod faturadan geliyor” ve “Programın mizanına dön” düğmesi');
  const F5 = JSON.parse(JSON.stringify(F)); F5.kimlik += '-temiz';
  const once5 = f.J('JSON.stringify(S.mizan)');
  f.ev(`faturaDosyasi(${JSON.stringify(F5)})`);
  ok(f.J('JSON.stringify(S.mizan)') === once5 && f.ev('S.ui.mizanKip') === 'kendi', 'fatura yeniden yüklenince kendi mizanına HİÇ dokunulmaz, kip değişmez');
  ok(/kendi mizanınız kullanılıyor; 1 hesap kodu mizanınızdan, 3 kod faturadan geliyor/.test(f.ev('FATURA_MSG.metin')), 'yükleme iletisi: “kendi mizanınız kullanılıyor; 1 hesap kodu mizanınızdan, 3 kod faturadan geliyor”');
  ok(fr('740.03').G === 60000, 'yeniden yüklemede de yerine geçer (çift sayma yok)');
  f.ev(`ACT['mizan-programa-don']()`);
  ok(f.ev('S.ui.mizanKip') === 'program' && sirali(tablo(f)) === sirali(fTemiz) && fr('740.03').G === g0f && !fr('740.03').mizanElle,
     '“Programın mizanına dön”: bütün tablo programın son verisiyle kurulur, kip program, rakamlar temiz yüklemeyle aynı');
  const F6 = JSON.parse(JSON.stringify(F)); F6.kimlik += '-bos'; F6.mizan = [];
  const h = await ac(gom(F6));
  h.ev(`S.mizan[0] = { kod: '740.03.009', ad: 'Elle', c: null, d: null, e: 7000, da: null, ea: null }; touch();`);
  ok(h.ev('S.ui.mizanKip') === 'program' && !h.J(`R.ig.rows[${idx('740.03')}].mizanYerine`) && h.J(`R.ig.rows[${idx('740.03')}].E`) === 1237874.24 + 7000,
     'program kipinde (veri boş mizanla geldi) elle satır İLAVEDİR');

  console.log('J) Yol A / Yol B: elle yapıştırılan mizan fatura verisiyle çift sayılmaz');
  // Veri A: 740.03 tek kalem 700.000 / 180.000 / 200.000, kalan 520.000, büyüme %25 → G = 200.000 + 520.000 × 1,25 = 850.000 (çift sayılsa 1.700.000).
  const FA = JSON.parse(JSON.stringify(F)); FA.kimlik = 'Deneme Koleji|2027|A';
  FA.mizan = [{ kod: '740.03.001', ad: 'Yemek', c: 700000, d: 180000, e: 200000, da: 0, ea: 0 }];
  FA.gider = Object.assign({}, GIDER, { kalemler: [{ kod: '740.03', ad: 'İaşe ve yemek giderleri', gecenDonem: 700000, gecenAyni: 180000, gercek: 200000, gecenKalan: 520000, buyume: 0.25, kalemBuyume: 0.25, buyumeKaynak: 'kalem', beklenen: 850000, satir: 1 }] });
  const yap = `S.mizan[0] = { kod: '740.03.001', ad: 'Yemek', c: 700000, d: 180000, e: 200000, da: null, ea: null }; touch();`;
  const p = await ac(gom(FA));
  const pr = () => p.J(`R.ig.rows[${idx('740.03')}]`);
  ok(pr().G === 850000, `veri A: G 850.000 (${pr().G})`);
  p.ev(`S = normalize(yearRollover(S, R)); buildAll(); touch();`);
  ok(p.ev('S.ui.mizanKip') === 'program' && !p.ev('S.fatura') && p.ev('S.ui.mizanYerine === undefined'), 'yıl devri: fatura verisi yok, kip program, eski alanlar yok');
  p.ev(yap); p.ev(`go('mizan')`);
  ok(!p.w.document.querySelector('#v-mizan td.mzElle') && p.w.document.querySelector('[data-act="mizan-geri"]').style.display === 'none', 'fatura verisi yokken elle girilen mizan sarı görünmez');
  p.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, FA, { kimlik: FA.kimlik + '-2' }))})`);
  ok(p.ev('S.ui.mizanKip') === 'kendi' && pr().G === 850000 && pr().mizanYerine, `Yol A (yıl devri → yapıştır → veri A): kip kendi, G 850.000 (${pr().G})`);
  ok(/kendi mizanınız kullanılıyor; 1 hesap kodu mizanınızdan, 0 kod faturadan/.test(p.ev('FATURA_MSG.metin')), 'Yol A iletisi: kendi mizanınız kullanılıyor');
  const q = await ac(gom(FA));
  const qr = () => q.J(`R.ig.rows[${idx('740.03')}]`);
  q.ev(`ACT['mizan-clear'](); ${yap}`);
  ok(qr().G === 850000 && qr().mizanYerine && qr().E === 200000 && qr().C === 700000, `Yol B (veri A → temizle → aynı tabloyu yapıştır): G 850.000 (${qr().G})`);
  q.ev(`ACT['mizan-clear'](); ${yap}`);
  ok(qr().G === 850000, 'aynı tabloyu ikinci kez temizleyip yapıştırmak da fark yaratmaz');
  const pt = await ac(gom(FA));
  pt.ev(`S = normalize(yearRollover(S, R)); buildAll(); touch(); faturaDosyasi(${JSON.stringify(Object.assign({}, FA, { kimlik: FA.kimlik + '-3' }))})`);
  ok(pt.ev('S.ui.mizanKip') === 'program' && pt.ev(`S.mizan.some((m) => m.orj)`), 'yıl devrinden sonra tablo boşken yükleme → program kipi, tablo programdan dolar');

  console.log('L) “Programın mizanına dön” satır kaybetmez; kendi kipinde yeniden yükleme satır eklemez');
  const F6a = JSON.parse(JSON.stringify(F)); F6a.kimlik = 'Deneme Koleji|2027|ALTI';
  F6a.mizan = [1, 2, 3, 4, 5, 6].map((n) => ({ kod: `740.03.00${n}`, ad: `Yemek ${n}`, c: 5338194.33 / 6, d: 990117.64 / 6, e: 1237874.24 / 6, da: 0, ea: 0 })).concat(F.mizan.slice(1));
  const temiz = await ac(gom(F6a)), temizTablo = tablo(temiz), temizG = temiz.J('R.ig.rows.map((r) => r.G)');
  const u = await ac(gom(F6a));
  u.ev(`ACT['mizan-clear'](); S.mizan[0] = { kod: '740.03', ad: 'Yemek', c: 700000, d: 180000, e: 200000, da: null, ea: null }; touch();`);
  ok(u.J(`R.ig.rows[${idx('740.03')}].mizanYerine`), 'tekrar 1: temizle + tek satır → kendi, yerine geçti');
  u.ev(`ACT['mizan-programa-don']()`);
  ok(sirali(tablo(u)) === sirali(temizTablo) && u.ev('S.mizan.length') === 500 && JSON.stringify(u.J('R.ig.rows.map((r) => r.G)')) === JSON.stringify(temizG),
     'tekrar 1: dönüşte bütün program satırları (öbür kodlar dahil) geri gelir, rakamlar temiz yüklemeyle birebir');
  const v = await ac(gom(F6a));
  v.ev(`S = normalize(yearRollover(S, R)); buildAll(); touch(); S.mizan[0] = { kod: '740.03.001', ad: 'Yemek', c: 700000, d: 180000, e: 200000, da: null, ea: null }; touch();`);
  v.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F6a, { kimlik: F6a.kimlik + '-A' }))})`);
  ok(v.ev('S.ui.mizanKip') === 'kendi' && v.J(`R.ig.rows[${idx('740.03')}].mizanYerine`), 'tekrar 2 (Yol A, 6 alt hesap, kullanıcı 1 satır): kendi, yerine geçti');
  v.ev(`ACT['mizan-programa-don']()`);
  ok(sirali(tablo(v)) === sirali(temizTablo), 'tekrar 2: dönüşten sonra mizan tablosu temiz fatura yüklemesiyle birebir');
  const vr = await ac(gom(F6a));
  vr.ev(`S = normalize(yearRollover(S, R)); buildAll(); touch(); faturaDosyasi(${JSON.stringify(Object.assign({}, F6a, { kimlik: F6a.kimlik + '-A' }))})`);
  ok(JSON.stringify(v.J('R.ig.rows.map((r) => r.G)')) === JSON.stringify(vr.J('R.ig.rows.map((r) => r.G)')) && sirali(tablo(vr)) === sirali(temizTablo),
     'tekrar 2: bütün işletme gideri tutarları, yapıştırmasız aynı yüklemeyle birebir');
  const v2 = await ac(gom(F6a), [v.ev('STORE_KEY'), v.J('JSON.stringify(S)')]);
  ok(sirali(tablo(v2)) === sirali(temizTablo) && v2.ev('S.ui.mizanKip') === 'program', 'kaydet / aç sonrası da tablo ve kip aynı');
  const ww = await ac(gom(F6a));
  ww.ev(`ACT['mizan-clear'](); for (let i = 0; i < 500; i++) S.mizan[i] = { kod: '799.' + i, ad: 'Dolu', c: 1, d: null, e: null, da: null, ea: null }; S.mizan[0] = { kod: '740.03', ad: 'Yemek', c: 700000, d: 180000, e: 200000, da: null, ea: null }; touch();`);
  const ww0 = ww.J('JSON.stringify(S.mizan)');
  ww.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F6a, { kimlik: F6a.kimlik + '-dolu' }))})`);
  ok(ww.J('JSON.stringify(S.mizan)') === ww0 && !ww.errors.length && !/aştı/.test(ww.ev('FATURA_MSG.metin')), '500 satırı dolu kendi mizanı: yeniden yükleme satır eklemez, hiçbir satır kaybolmaz');

  console.log('M) program kipinde programın satır vermediği koda elle satır ilavedir; temizlenince kendi');
  const F7 = JSON.parse(JSON.stringify(F)); F7.kimlik += '-7'; F7.mizan = F.mizan.filter((m) => m.kod.indexOf('740.06') !== 0);
  const x = await ac(gom(F7));
  x.ev(`S.mizan[3] = { kod: '740.06.777', ad: 'Elle', c: 10000, d: 2000, e: 3000, da: null, ea: null }; touch();`);
  const x6 = x.J(`R.ig.rows[${idx('740.06')}]`);
  ok(!x6.mizanYerine && x6.mizanElle && near(x6.C, 891229.82 + 10000, 1e-6) && near(x6.E, 75767.73 + 3000, 1e-6), 'program kipinde programın satır vermediği koda eklenen elle satır ilavedir');
  x.ev(`ACT['mizan-clear'](); S.mizan[0] = { kod: '740.06.777', ad: 'Elle', c: 10000, d: 2000, e: 3000, da: null, ea: null }; touch();`);
  const x7 = x.J(`R.ig.rows[${idx('740.06')}]`);
  ok(x7.mizanYerine && x7.C === 10000 && x7.E === 3000, 'tablo temizlenip yazılınca (kendi) yerine geçer');

  console.log('K) yalnız adı değişen satır “düzeltilen” sayılmaz');
  const s = await ac(gom(F));
  s.ev(`S.mizan[0].ad = 'Yemek (yeni ad)'; touch();`);
  s.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { kimlik: F.kimlik + '-ad' }))})`);
  ok(s.ev('S.mizan[0].ad') === 'Yemek (yeni ad)' && !/elle düzeltilen/.test(s.ev('FATURA_MSG.metin')), 'ad korunur, iletide “elle düzeltilen” yok');

  console.log('O) sınamanın dört tekrarı (sabit)');
  // FX: 760.01 faturasız (gider kalemi yok) ama programın mizanında; 740.06 faturada kalem, programın mizanında satırı YOK.
  const FX = JSON.parse(JSON.stringify(F)); FX.kimlik = 'Deneme Koleji|2027|X';
  FX.mizan = F.mizan.filter((m) => m.kod.indexOf('740.06') !== 0).concat([{ kod: '760.01.001', ad: 'Reklam', c: 50000, d: 10000, e: 15000, da: 4000, ea: 5000 }]);
  const kendiTam = (k6) => `ACT['mizan-clear'](); [['740.03.001','Yemek',5338194.33,990117.64,1237874.24],['740.06.001','Enerji',${k6},60000,70000],['740.11.001','Etkinlik',0,0,120000],['770.02.001','Kira',30000,50000,10000],['760.01.001','Reklam',50000,10000,15000]].forEach((r, i) => { S.mizan[i] = { kod: r[0], ad: r[1], c: r[2], d: r[3], e: r[4], da: null, ea: null }; }); touch();`;
  const o1 = await ac(gom(FX));
  const o1r = (kod) => o1.J(`R.ig.rows[${idx(kod)}]`);
  o1.ev(kendiTam(240000));
  const o1a = o1r('740.06');
  ok(o1a.C === 240000 && o1a.mizanYerine, `tekrar 1 (KALDI 1): temizle + tam mizan → 740.06 = 240.000 (${o1a.C})`);
  const FX2 = JSON.parse(JSON.stringify(FX)); FX2.kimlik += '-2'; FX2.gider.kalemler[1].gercek = 80000;
  o1.ev(`faturaDosyasi(${JSON.stringify(FX2)})`);
  ok(o1r('740.06').C === 240000 && o1r('740.06').G === o1a.G && /kendi mizanınız kullanılıyor/.test(o1.ev('FATURA_MSG.metin')),
     `tekrar 1: fatura yeniden yüklenince 740.06 yine 240.000, tahmin aynı (${o1a.G} → ${o1r('740.06').G}); iletide kendi mizanı`);
  const o2 = await ac(gom(FX)), o2Temiz = tablo(o2), o2G = o2.J(`R.ig.rows[${idx('760.01')}]`);
  o2.ev(`ACT['mizan-clear'](); S.mizan[0] = { kod: '740.03.001', ad: 'Yemek', c: 1000, d: 100, e: 200, da: null, ea: null }; touch();`);
  ok(o2.J(`R.ig.rows[${idx('760.01')}]`).C === 0, 'tekrar 2 (KALDI 3): temizle + tek kod → faturasız 760.01 mizanda yok (0)');
  o2.ev(`ACT['mizan-programa-don']()`);
  ok(sirali(tablo(o2)) === sirali(o2Temiz) && o2.J(`R.ig.rows[${idx('760.01')}]`).C === 50000 && o2.J(`R.ig.rows[${idx('760.01')}]`).G === o2G.G
     && !o2.w.document.querySelector('#mizanKip [data-act="mizan-programa-don"]'),
     `tekrar 2: dönüşte öbür kodların program satırları da gelir; 760.01 = 50.000, G ${o2G.G}; değişiklik yokken düğme görünmez`);
  const o3 = await ac(gom(FX));
  o3.ev(kendiTam(240000));
  const o3a = o3.J(`R.ig.rows[${idx('760.01')}]`);
  o3.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, FX, { kimlik: FX.kimlik + '-3' }))})`);
  ok(o3a.C === 50000 && o3.J(`R.ig.rows[${idx('760.01')}]`).C === 50000 && o3.J(`R.ig.rows[${idx('760.01')}]`).G === o3a.G,
     `tekrar 3 (NOT): faturasız kodda temizle + tam mizan → yeniden yükleme → 760.01 yine 50.000 (100.000 değil)`);
  const F506 = JSON.parse(JSON.stringify(FX)); F506.kimlik += '-506';
  for (let i = 0; i < 502; i++) F506.mizan.push({ kod: '799.' + String(i).padStart(3, '0'), ad: 'Ek', c: 1, d: 0, e: 0, da: 0, ea: 0 });
  const o4 = await ac(gom(FX));
  o4.ev(`ACT['mizan-clear'](); for (let i = 0; i < 500; i++) S.mizan[i] = { kod: '798.' + i, ad: 'Kendi', c: 2, d: null, e: null, da: null, ea: null }; touch();`);
  const o40 = o4.J('JSON.stringify(S.mizan)');
  o4.ev(`faturaDosyasi(${JSON.stringify(F506)})`);
  ok(o4.J('JSON.stringify(S.mizan)') === o40 && o4.ev('S.fatura.mizan.length') === 506,
     'tekrar 4 (506 satır): kendi kipinde yeniden yükleme hiçbir satır eklemez / silmez; programın 506 satırı dönüş için saklanır');
  o4.ev(`ACT['mizan-programa-don']()`);
  ok(o4.ev('S.mizan.length') === 500 && o4.ev(`S.mizan.every((m) => m.orj)`) && o4.errors.some((e) => /ilk 500 satır/.test(e)), 'dönüşte 500 satır alınır ve kullanıcıya söylenir');
  o4.errors.length = 0;

  console.log('N) rastgele işlem dizileri (sabit tohum): her adımdan sonra kâhin kural');
  // kendi → kod toplamı mizandan ya da faturadan, ASLA ikisinin toplamı; program → fatura + farklar + ilaveler. Faturasız kod her iki kipte mizandan.
  let tohum = 20261214;
  const rnd = () => { tohum |= 0; tohum = (tohum + 0x6D2B79F5) | 0; let t = Math.imul(tohum ^ (tohum >>> 15), 1 | tohum); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const sec = (a) => a[Math.floor(rnd() * a.length)], tam = (a, b) => a + Math.floor(rnd() * (b - a + 1));
  const bl = (v) => v === null || v === undefined || v === '';
  const Nn = (v) => (bl(v) ? 0 : Number(v));
  const hc = (m, k) => (bl(m[k]) && m.orj ? Nn(m.orj[k]) : Nn(m[k]));
  const efk = (m) => (bl(m.kod) && m.orj ? m.orj.kod : m.kod);
  const KODLAR = ['740.03', '740.06', '740.11', '770.02'];
  const varyant = (n) => {
    const V = JSON.parse(JSON.stringify(F)); V.kimlik = 'Deneme Koleji|2027|R' + n;
    V.gider.kalemler.forEach((k) => { const o = 1 + (tam(-30, 30) / 100); k.gecenDonem = Math.round(k.gecenDonem * o); k.gecenAyni = Math.round(k.gecenAyni * o); k.gercek = Math.round(k.gercek * (1 + tam(-30, 30) / 100)); k.gecenKalan = k.gecenDonem - k.gecenAyni; });
    V.mizan = V.gider.kalemler.map((k) => ({ kod: k.kod + '.001', ad: k.ad, c: k.gecenDonem, d: k.gecenAyni, e: k.gercek, da: 0, ea: 0 }));
    if (rnd() < 0.3) V.mizan = V.mizan.filter((m) => m.kod.indexOf('740.06') !== 0);           // program satırı olmayan faturalı kod
    if (rnd() < 0.5) V.mizan.push({ kod: '760.01.001', ad: 'Reklam', c: tam(1, 9) * 10000, d: tam(1, 9) * 1000, e: tam(1, 9) * 1000, da: 0, ea: 0 });
    return V;
  };
  const satir = (kod) => ({ kod, ad: 'R', c: tam(0, 9) * 1000, d: tam(0, 9) * 100, e: tam(0, 9) * 100, da: null, ea: null });
  const r0 = await ac();
  // yalnız durum ve hesap sınanır (ekran yolu yukarıdaki sabit bölümlerde): çizim / kayıt işlevleri bu pencerede etkisiz – 200 dizi dakikalar içinde
  r0.ev(`buildAll = () => {}; updateAll = () => {}; saveSoon = () => {}; go = () => {};`);
  const kahin = (S, rows) => {
    const sorun = [];
    const fg = S.fatura && S.fatura.gider, kalem = fg ? fg.kalemler : [], fkod = kalem.map((k) => String(k.kod));
    kalem.forEach((k) => {
      const K = String(k.kod), es = (x) => !bl(x) && String(x).indexOf(K) === 0, r = rows[K]; if (!r) return;
      const v = { c: Nn(k.gecenDonem), d: Nn(k.gecenAyni), e: Nn(k.gercek) };
      if (S.ui.mizanKip === 'kendi') {
        const rs = S.mizan.filter((m) => m && es(efk(m)) && (m.orj || ['c', 'd', 'e'].some((x) => !bl(m[x]))));
        if (rs.length) ['c', 'd', 'e'].forEach((x) => { v[x] = rs.reduce((t, m) => t + hc(m, x), 0); });
      } else {
        S.mizan.forEach((m) => { if (!m) return; ['c', 'd', 'e'].forEach((x) => { if (es(efk(m))) v[x] += hc(m, x); if (m.orj && es(m.orj.kod)) v[x] -= Nn(m.orj[x]); }); });
      }
      if (!near(r.C, v.c, 1e-6) || !near(r.D, v.d, 1e-6) || !near(r.E, v.e, 1e-6)) sorun.push([K, S.ui.mizanKip, [r.C, r.D, r.E], [v.c, v.d, v.e]]);
    });
    const K = '760.01';
    if (fkod.indexOf(K) < 0 && rows[K]) {
      const c = S.mizan.filter((m) => m && !bl(efk(m)) && String(efk(m)).indexOf(K) === 0).reduce((t, m) => t + hc(m, 'c'), 0);
      if (!near(rows[K].C, c, 1e-6)) sorun.push([K, 'faturasız', rows[K].C, c]);
    }
    return sorun;
  };
  let dizi = 0, adim = 0; const hatalar = [];
  const DIZI = Number(process.env.MIZAN_DIZI || 200);
  for (dizi = 0; dizi < DIZI && hatalar.length < 3; dizi++) {
    r0.ev(`S = normalize(clone(DEFAULTS)); FATURA_MSG = null; buildAll(); touch();`);
    let kip = 'program', vno = 0; const iz = [];
    const yukle = () => { const V = varyant(dizi * 100 + (vno++)); const once = r0.J('[!!S.fatura, JSON.stringify(S.mizan), S.mizan.some((m) => !bl(m.kod) || m.orj)]'.replace(/bl\(/g, 'E.blank(')) ;
      r0.ev(`faturaDosyasi(${JSON.stringify(V)})`);
      if (!once[0]) kip = once[2] ? 'kendi' : 'program';
      if (kip === 'kendi' && r0.J('JSON.stringify(S.mizan)') !== once[1]) hatalar.push([dizi, 'kendi kipinde yeniden yükleme tabloyu değiştirdi', iz.slice()]);
      if (kip === 'program') { const ok_ = r0.ev(`(() => { const p = S.fatura.mizan || []; return p.slice(0, 500).every((x) => S.mizan.some((m) => m.orj && m.orj.kod === x.kod && m.orj.c === x.c)); })()`); if (!ok_) hatalar.push([dizi, 'program kipinde program satırları tazelenmedi', iz.slice()]); }
      return 'yükle'; };
    const islemler = [
      () => { r0.ev(`ACT['mizan-clear']()`); kip = r0.ev('!!S.fatura') ? 'kendi' : 'program'; return 'temizle'; },
      () => { const k = sec(KODLAR.concat(['760.01'])); const i = r0.ev(`S.mizan.findIndex((m) => E.blank(m.kod) && !m.orj)`); r0.ev(`S.mizan[${i}] = ${JSON.stringify(satir(k + '.0' + tam(10, 99)))}; touch();`); return 'tek kod ' + k; },
      () => { const rows_ = KODLAR.concat(['760.01']).map((k) => satir(k + '.001')); r0.ev(`${JSON.stringify(rows_)}.forEach((r, i) => { S.mizan[i] = r; }); touch();`); return 'tam mizan'; },
      () => { const i = r0.ev(`(() => { const d = S.mizan.map((m, i) => (!E.blank(m.kod) || m.orj ? i : -1)).filter((i) => i >= 0); return d.length ? d[${Math.floor(rnd() * 1000)} % d.length] : -1; })()`);
        if (i < 0) return 'düzelt (boş)'; const k = sec(['c', 'd', 'e']), deg = rnd() < 0.2 ? null : tam(0, 99) * 500; r0.ev(`S.mizan[${i}].${k} = ${deg}; touch();`); return `düzelt ${i}.${k}=${deg}`; },
      () => { const i = r0.ev(`(() => { const d = S.mizan.map((m, i) => (!E.blank(m.kod) || m.orj ? i : -1)).filter((i) => i >= 0); return d.length ? d[${Math.floor(rnd() * 1000)} % d.length] : -1; })()`);
        if (i < 0) return 'sil (boş)'; r0.ev(`mizanGeri({ dataset: { mi: ${i} } })`); return 'geri/sil ' + i; },
      yukle, yukle,
      () => { r0.ev(`loadObj(JSON.parse(JSON.stringify(S)))`); return 'kaydet-aç'; },
      () => { r0.ev(`S = normalize(yearRollover(S, R)); buildAll(); touch();`); kip = 'program'; return 'yıl devri'; },
      () => { const v_ = r0.ev(`!!(S.fatura && S.fatura.mizan)`); if (!v_) return 'dön (veri yok)'; r0.ev(`mizanProgramaDon(false)`); kip = 'program'; return 'programa dön'; },
    ];
    if (rnd() < 0.6) iz.push(yukle()); else { iz.push(islemler[2]()); iz.push(yukle()); }
    const n = tam(6, 12);
    for (let j = 0; j < n; j++) {
      iz.push(sec(islemler)()); adim++;
      const S = r0.J('S'), rows = r0.J(`Object.fromEntries(R.ig.rows.filter((r) => r.tip === 'veri').map((r) => [String(r.kod), { C: r.C, D: r.D, E: r.E }]))`);
      if (S.ui.mizanKip !== kip) hatalar.push([dizi, `kip ${S.ui.mizanKip}, beklenen ${kip}`, iz.slice()]);
      const sr = kahin(S, rows);
      if (sr.length) hatalar.push([dizi, sr, iz.slice()]);
      if (hatalar.length) break;
    }
  }
  ok(!hatalar.length && dizi === DIZI, `${DIZI} rastgele dizi, ${adim} adım: her adımda kip ve kod tutarları kâhinle aynı (kendi: mizan ya da fatura, asla toplam; program: fatura + farklar + ilaveler) ${hatalar.length ? JSON.stringify(hatalar[0]).slice(0, 900) : ''}`);
  ok(!r0.errors.length, 'rastgele dizilerde hata yok ' + JSON.stringify(r0.errors.slice(0, 3)));

  const hepsi = [a, b, d, f, h, p, q, pt, s, temiz, u, v, vr, v2, ww, x, o1, o2, o3, o4].reduce((t, x) => t.concat(x.errors), []);
  ok(hepsi.length === 0, 'hata yok ' + JSON.stringify(hepsi.slice(0, 3)));
  console.log(fail ? `\n✗ ${fail} test BAŞARISIZ` : '\nMİZAN DÜZELTME TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
