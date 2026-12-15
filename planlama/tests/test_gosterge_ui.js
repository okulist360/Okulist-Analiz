// Senaryolar › Gösterge ekranı (istek 09.12.2026): rasyo tablosu (öğrenci adetleri üstte) + kârlılık / ücret ortalaması / maaş artışı;
// biri değişince sabit seçilen kalır, üçüncüsü hesaplanır. “Ne olur” aracıdır: plan (S) değişmez.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const yakin = (a, b, t) => Math.abs(a - b) <= (t || 1e-6) * Math.max(1, Math.abs(b));
const d = w.document, q = (s) => d.querySelector(s);
const yaz = (k, v) => { const el = q(`#gosterge input[data-gst="${k}"]`); el.value = v; el.dispatchEvent(new w.Event('change', { bubbles: true })); };
const kilit = (k) => { const el = q(`#gosterge input[name="gstKilit"][value="${k}"]`); el.checked = true; el.dispatchEvent(new w.Event('change', { bubbles: true })); };
// bağımsız hesap: personel sınıflarına x puan eklenmiş planın toplam gideri (motor)
const giderX = (x) => ev(`(() => { const s = clone(S); s.params.sinif.forEach((c) => { c.ekPuan = E.N(c.ekPuan) + ${x}; }); return E.compute(s).ozet.topGider; })()`);
setTimeout(() => {
  ev(`ACT.sample(); go('senaryo');`);
  const planS = ev('JSON.stringify(S)');
  const oz = J('{ net: R.ozet.netOgr, diger: R.ozet.diger, gelir: R.ozet.topGelir, gider: R.ozet.topGider, vok: R.ozet.vok, marj: R.ozet.gosterge.marj, ogr: R.ozet.gosterge.ogr, sube: R.ozet.gosterge.sube, pers: R.ozet.personel }');
  ok(!!q('#gosterge') && q('#v-senaryo').firstElementChild.id === 'gosterge', 'Senaryolar sayfasının başında gösterge ekranı');
  // rasyo tablosu
  const ogrSat = [...q('#gstOgr tbody').rows].map((r) => [...r.cells].map((c) => c.textContent.trim()));
  const top = ogrSat[ogrSat.length - 1];
  ok(top[0] === 'TOPLAM' && top[1].replace(/\D/g, '') === String(oz.ogr) && top[2] === String(oz.sube), `rasyo tablosu: toplam ${top[1]} öğrenci, ${top[2]} şube`);
  ok(ogrSat.some((r) => r[0] === 'İlkokul') && ogrSat.some((r) => r[0] === 'Ortaokul') && ogrSat.some((r) => r[0] === '3. Sınıf'), 'sınıf ve kademe satırları');
  const oranT = q('#gstOran').textContent;
  ok(/Öğretmen başı öğrenci/.test(oranT) && /Öğrenci başı maliyet/.test(oranT) && /Personel \/ ciro/.test(oranT), 'rasyolar: öğretmen başı, öğrenci başı maliyet, personel / ciro');
  const pc = [...q('#gstOran').rows].find((r) => /^Personel \/ ciro/.test(r.cells[0].textContent));
  ok(pc.cells[1].textContent === ev(`fmt(${oz.pers / oz.gelir}, 'pct')`), `personel / ciro = personel ÷ toplam gelir (${pc.cells[1].textContent})`);
  const tPlan = q('#gosterge tr[data-gk="kar"] [data-gp]').textContent;
  ok(tPlan === ev(`fmt(${oz.marj}, 'pct')`) && yakin(oz.marj, oz.vok / oz.gelir), `plan kârlılığı ${tPlan} = vergi öncesi kâr ÷ toplam gelir`);
  const u0 = oz.net / oz.ogr;

  console.log('1) Ücret sabit; maaş artışına +5 puan → kârlılık düşer');
  kilit('ucret'); yaz('maas', '5');
  const G5 = giderX(0.05), m1 = (oz.gelir - G5) / oz.gelir;
  ok(G5 > oz.gider && yakin(ev('GST.m'), m1) && ev('GST.x') === 0.05 && yakin(ev('GST.u'), u0), `kârlılık ${(oz.marj * 100).toFixed(2)}% → ${(m1 * 100).toFixed(2)}% = (gelir − gider(+5 puan)) ÷ gelir; ücret aynı`);
  ok(q('#gosterge tr[data-gk="kar"] [data-gd]').textContent.indexOf('hesaplandı') >= 0 && q('#gosterge tr[data-gk="ucret"] [data-gd]').textContent.indexOf('sabit') >= 0 && q('#gosterge input[data-gst="ucret"]').readOnly, 'hesaplanan ve sabit olan ekranda görünür; sabit kutu yazılamaz');

  console.log('2) Kârlılık sabit; maaş +5 puan → gereken ücret ortalaması yükselir');
  ev('ACT["gst-sifirla"]()'); kilit('kar'); yaz('maas', '5');
  const u2 = (G5 / (1 - oz.marj) - oz.diger) / oz.ogr;
  ok(yakin(ev('GST.u'), u2) && ev('GST.u') > u0 && yakin(ev('GST.m'), oz.marj), `ücret ortalaması ${Math.round(u0)} → ${Math.round(u2)} TL = (gider ÷ (1 − kârlılık) − diğer gelir) ÷ öğrenci`);
  // elle doğrulanabilir: gelir yeni ücretle, kârlılık plandakine eşit
  ok(yakin(((u2 * oz.ogr + oz.diger) - G5) / (u2 * oz.ogr + oz.diger), oz.marj), 'yeni ücretle kârlılık plandakiyle aynı');

  console.log('3) Maaş sabit; ücret %5 artar → kârlılık');
  ev('ACT["gst-sifirla"]()'); kilit('maas'); yaz('ucret', String(Math.round(u0 * 1.05)));
  const g3 = Math.round(u0 * 1.05) * oz.ogr + oz.diger;
  ok(yakin(ev('GST.m'), (g3 - oz.gider) / g3) && ev('GST.x') === 0, `ücret ${Math.round(u0 * 1.05)} TL → kârlılık ${(((g3 - oz.gider) / g3) * 100).toFixed(2)}%`);

  console.log('4) Ücret sabit; hedef kârlılık %10 → karşılanabilecek maaş artışı');
  ev('ACT["gst-sifirla"]()'); kilit('ucret'); yaz('kar', '10');
  const x4 = ev('GST.x'), G4 = giderX(x4);
  ok(x4 > 0 && yakin(G4, oz.gelir * 0.9, 1e-4), `maaş artışına +${(x4 * 100).toFixed(2)} puan: gider ${Math.round(G4)} ≈ gelir × 0,90 = ${Math.round(oz.gelir * 0.9)}`);
  const t0 = Date.now(); yaz('kar', '12'); const sure = Date.now() - t0;
  ok(sure < 3000, `hesap hızlı (${sure} ms)`);

  console.log('5) plan değişmez; ulaşılamaz durum; MEB tavanı uyarısı');
  ok(ev('JSON.stringify(S)') === planS, 'gösterge kullanımı planı (S) değiştirmez');
  ev('ACT["gst-sifirla"]()'); kilit('maas'); yaz('kar', '150');
  ok(ev('GST.ulasilamaz') === true && /ulaşılamaz/.test(q('#gosterge').textContent), 'kârlılık %100 ve üstü: “ulaşılamaz” yazar');
  ev('ACT["gst-sifirla"]()'); kilit('maas'); yaz('ucret', String(Math.round(u0 * 1.5)));
  const asan = J('R.motor.filter((o) => o.D > 0 && o.K > 0 && o.R * 1.5 > o.K + 0.5).length');
  ok(asan === 0 || /MEB tavanını aşar/.test(q('#gstSonuc').textContent), `ücret %50 artınca tavanı aşan ${asan} sınıf uyarıda`);
  ev(`S.params.sinif[0].ekPuan = 0.01; touch(); go('senaryo');`);
  ok(ev('GST.x') === 0 && ev('GST.hesaplanan') === null, 'plan değişince gösterge plana döner');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nGÖSTERGE EKRANI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
