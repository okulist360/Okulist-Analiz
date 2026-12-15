// Senaryolar › Gösterge ekranı › “Plana uygula” (karar 09.12.2026). Uygulayınca planın kârlılığı göstergedekine
// eşit (TL yuvarlaması kadar yakın) olmalı; “Geri al” planı birebir eski hâline döndürmeli.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window;
let onay = [], uyari = [], cevap = true;
w.confirm = (m) => { onay.push(m); return cevap; }; w.alert = (m) => { uyari.push(m); };
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
const S_YUV = 1000;   // yemek tabanı yuvarlama payı (fiyat yuvarlama birimi en çok 1.000 TL varsayılır)
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const kilit = (k) => { const r = q(`#gosterge input[name="gstKilit"][value="${k}"]`); r.checked = true; fire(r, 'change'); };
const yaz = (k, v) => { const el = q(`#gosterge input[data-gst="${k}"]`); el.value = v; fire(el, 'change'); };
const tik = (a) => { q(`[data-act="${a}"]`).dispatchEvent(new w.Event('click', { bubbles: true })); };
const deneme = (ad) => {
  console.log(ad);
  ev(`go('senaryo')`);
  const once = ev('JSON.stringify(S)'), ek0 = J('S.params.sinif.map((c) => E.N(c.ekPuan))'), ogr = ev('R.ozet.gosterge.ogr');
  const FY = 'R.motor.map((o) => [o.R, o.Y, o.AG, o.AO, o.AW, o.paket || 0])', fy0 = J(FY), TV0 = J('R.motor.map((o) => (S.params.fiyatKurali === "paket" ? [o.K, o.U, o.AB, 0, o.AR] : [0, 0, 0, 0, 0]))');   // sınıf × eğitim / etüt / takviye / yemek / kitap / paket
  // a) ücret sabit, maaş +5 puan
  kilit('ucret'); yaz('maas', '5');
  const mG = ev('GST.m'), uG = ev('GST.u');
  onay = []; cevap = false; tik('gst-uygula');
  ok(onay.length === 1 && /artış oranı \+5,0 puan/.test(onay[0]) && onay[0].indexOf('Hedef kâr oranı') >= 0 && ev('JSON.stringify(S)') === once, 'onay penceresi değişiklikleri yazar; “hayır” denince plan aynen: ' + onay[0].split('\n').slice(3, 5).join(' | '));
  cevap = true; tik('gst-uygula');
  const ek1 = J('S.params.sinif.map((c) => E.N(c.ekPuan))');
  ok(ek1.every((v, i) => Math.abs(v - ek0[i] - 0.05) < 1e-9), 'her personel sınıfının ek puanı +5');
  ok(Math.abs(ev('R.ozet.gosterge.marj') - mG) < 0.0005, `plan kârlılığı ${(ev('R.ozet.gosterge.marj') * 100).toFixed(3)}% ≈ gösterge ${(mG * 100).toFixed(3)}%`);
  ok(JSON.stringify(J(FY)) === JSON.stringify(fy0), 'ücret sabit: her sınıfın eğitim, etüt, takviye, yemek, kitap ve paket fiyatı birebir aynı');
  ok(Math.abs(ev('R.ozet.netOgr') / ogr - uG) < 1, `ücret ortalaması korunur: ${ev('R.ozet.netOgr / R.ozet.gosterge.ogr').toFixed(2)} ≈ ${uG.toFixed(2)}`);
  ok(q('#gstGeri').textContent.indexOf('Plan göstergeden güncellendi') >= 0 && q('[data-act="gst-geri"]'), '“Geri al” düğmesi görünür');
  ok(ev('GST.x') === 0 && Math.abs(ev('GST.m') - ev('R.ozet.gosterge.marj')) < 1e-12, 'gösterge yeni plana döner');
  tik('gst-geri');
  ok(ev('JSON.stringify(S)') === once && !q('#gstGeri').textContent.trim(), 'Geri al → plan birebir eski hâli');
  // b) maaş sabit, ücret %5 artar
  kilit('maas'); const u0 = ev('GST.u'); yaz('ucret', String(Math.round(u0 * 1.05)));
  const m2 = ev('GST.m'); tik('gst-uygula');
  // MEB tavanı aşılamaz (karar 09.12.2026): tavandaki kalem tavanda kalır; o zaman plan, göstergenin biraz altında kalır
  const tvd = TV0.some((tv, i) => tv.some((t, c) => t > 0 && Math.round(fy0[i][c] * Math.round(u0 * 1.05) / u0) > t));
  ok(tvd ? (ev('R.ozet.gosterge.marj') <= m2 + 0.0005 && ev('R.ozet.netOgr') / ogr <= Math.round(u0 * 1.05) + 1) : (Math.abs(ev('R.ozet.gosterge.marj') - m2) < 0.0005 && Math.abs(ev('R.ozet.netOgr') / ogr - Math.round(u0 * 1.05)) < 1), `ücret +%5: plan kârlılığı ${(ev('R.ozet.gosterge.marj') * 100).toFixed(3)}% ${tvd ? '≤' : '≈'} gösterge ${(m2 * 100).toFixed(3)}%${tvd ? ' (tavandaki kalemler tavanda kaldı)' : ''}`);
  ok(J('S.params.sinif.map((c) => E.N(c.ekPuan))').every((v, i) => Math.abs(v - ek0[i]) < 1e-12), 'maaş değişmedi');
  const oran = Math.round(u0 * 1.05) / u0, fy1 = J(FY);
  ok(fy1.every((r, i) => r.slice(0, 5).every((v, c) => { const b = Math.round(fy0[i][c] * oran), t = TV0[i][c]; return Math.abs(v - (t > 0 && b > t ? t : b)) <= 1; })), `ücret +%5: her kalem aynı oranla (×${oran.toFixed(5)}, TL yuvarlamasıyla), MEB tavanı olan kalem en çok tavanda`);
  tik('gst-geri'); ok(ev('JSON.stringify(S)') === once, 'Geri al → birebir');
  // c) ücret sabit, hedef kârlılık %10 → maaş hesaplanır, uygulanır
  kilit('ucret'); yaz('kar', '10');
  tik('gst-uygula');
  ok(Math.abs(ev('R.ozet.gosterge.marj') - 0.10) < 0.0005, `hedef %10: plan kârlılığı ${(ev('R.ozet.gosterge.marj') * 100).toFixed(3)}%`);
  tik('gst-geri'); ok(ev('JSON.stringify(S)') === once, 'Geri al → birebir');
  // d) değişiklik yokken uyarı
  uyari = []; tik('gst-uygula');
  ok(uyari.length === 1 && /uygulanacak değişiklik yok/.test(uyari[0]) && ev('JSON.stringify(S)') === once, 'gösterge planla aynıyken uygulanmaz');
};
setTimeout(() => {
  ev("ACT.sample(); S.params.fiyatKurali = 'paket'; buildAll(); touch();");   // örnek veri 12.12.2026: Ücret Esaslı; gösterge uygulaması tek paket / kademe kiplerinde sınanır
  const kip = ev('S.params.fiyatKurali');
  deneme(`1) örnek veri (${kip === 'paket' ? 'tek paket fiyat' : 'kademe'} kipi)`);
  // öbür kip
  ev(`S.params.fiyatKurali = ${JSON.stringify(kip === 'paket' ? 'kademe' : 'paket')}; touch();`);
  deneme(`2) ${kip === 'paket' ? 'kademe' : 'tek paket fiyat'} kipi`);
  // 3) Ücret Esaslı çalışma (karar 12.12.2026): ücret değişimi ücret kısayolu kuralıyla; fiyatlar tavanı aşmaz, ücret sabitse fiyatlara dokunulmaz
  console.log('3) Ücret Esaslı çalışma');
  ev("ACT.sample(); S.params.fiyatKurali = 'mebbis'; buildAll(); touch(); go('senaryo')");
  {
    const once = ev('JSON.stringify(S)'), ek0 = J('S.params.sinif.map((c) => E.N(c.ekPuan))');
    const FY = 'R.motor.map((o) => [o.R, o.Y, o.AG, o.AO, o.AW, o.K, o.U, R.yemekMaliyet[o.kIdx] || 0, o.D])', fy0 = J(FY), kr0 = ev('JSON.stringify(S.ucret.karar)');
    ok(ev('R.fiyatKurali') === 'mebbis' && fy0.every((r) => !(r[8] > 0) || !(r[5] > 0) || r[0] === r[5]), 'başlangıç: eğitim MEB tavanında');
    // a) ücret sabit, maaş +5 puan → fiyatlara dokunulmaz
    kilit('ucret'); yaz('maas', '5'); const mA = ev('GST.m');
    onay = []; cevap = true; tik('gst-uygula');
    ok(onay.length === 1 && /Fiyatlar değişmez \(Ücret Esaslı/.test(onay[0]) && onay[0].indexOf('Hedef kâr oranı') >= 0, 'onay metni: fiyatlara dokunulmaz');
    ok(ev('JSON.stringify(S.ucret.karar)') === kr0 && J('S.params.sinif.map((c) => E.N(c.ekPuan))').every((v, i) => Math.abs(v - ek0[i] - 0.05) < 1e-9), 'ücret sabit: karar fiyatlarına hiçbir şey yazılmadı; ek puan +5');
    ok(Math.abs(ev('R.ozet.gosterge.marj') - mA) < 0.002, `plan kârlılığı ${(ev('R.ozet.gosterge.marj') * 100).toFixed(3)}% ≈ gösterge ${(mA * 100).toFixed(3)}%`);
    tik('gst-geri'); ok(ev('JSON.stringify(S)') === once, 'Geri al → birebir');
    // b) maaş sabit, ücret +%5 → eğitim tavanda kalır, etüt tavanını aşmaz, artış yemeğe gider
    kilit('maas'); const u0 = ev('GST.u'), mj0 = ev('R.ozet.gosterge.marj'); yaz('ucret', String(Math.round(u0 * 1.05)));
    const mB = ev('GST.m'); onay = []; tik('gst-uygula');
    const fy1 = J(FY);
    ok(/artış sırası: eğitim/.test(onay[0]) && onay[0].indexOf('Bütün fiyatlar') < 0, 'onay metni artış sırasını yazar (“bütün fiyatlar” demez)');
    ok(fy1.every((r, i) => r[0] <= (r[5] > 0 ? r[5] : Infinity) && r[1] <= (r[6] > 0 ? r[6] : Infinity) && r[0] >= fy0[i][0] && r[1] >= fy0[i][1]), 'eğitim ve etüt MEB tavanını aşmıyor');
    ok(fy1.every((r, i) => !(r[8] > 0) || r[3] > fy0[i][3]) && fy1.every((r, i) => r[2] === fy0[i][2] && r[4] === fy0[i][4]), 'artış yemeğe gitti; takviye ve kitap-kırtasiye ilan fiyatı değişmedi');
    ok(ev('R.ozet.gosterge.marj') > mj0 + 0.005 && Math.abs(ev('R.ozet.gosterge.marj') - mB) < 0.01, `kârlılık ${(mj0 * 100).toFixed(2)}% → ${(ev('R.ozet.gosterge.marj') * 100).toFixed(2)}% (gösterge ${(mB * 100).toFixed(2)}%; fark 1 puanın altında)`);
    tik('gst-geri'); ok(ev('JSON.stringify(S)') === once, 'Geri al → birebir');
    // c) ücret −%5 → önce yemek iner (maliyetin altına inmez), eğitim / etüt ancak gerekirse
    kilit('maas'); yaz('ucret', String(Math.round(u0 * 0.95)));
    onay = []; tik('gst-uygula');
    const fy2 = J(FY);
    ok(/azaltma sırası: yemek/.test(onay[0]), 'onay metni azaltma sırasını yazar');
    ok(fy2.every((r, i) => !(r[8] > 0) || (r[3] < fy0[i][3] && r[3] >= Math.min(fy0[i][3], r[7]) - 1 && (r[0] === fy0[i][0] || r[3] <= Math.max(r[7], 0) + S_YUV)) ), 'önce yemek indi; yemek maliyetin altına inmedi; eğitim ancak yemek tabana inince azaldı');
    ok(ev('R.ozet.gosterge.marj') < mj0, 'kârlılık düştü');
    tik('gst-geri'); ok(ev('JSON.stringify(S)') === once, 'Geri al → birebir');
  }
  ev("ACT.sample(); S.params.fiyatKurali = 'paket'; buildAll(); touch(); go('senaryo')");
  // e) başka çalışma açılınca Geri al kalkar
  kilit('ucret'); yaz('maas', '3'); tik('gst-uygula');
  ok(ev('GST_GERI !== null'), 'uygulandı');
  ev('ACT.sample()'); ev(`go('senaryo')`);
  ok(ev('GST_GERI === null') && !q('#gstGeri').textContent.trim(), 'başka çalışma açılınca “Geri al” kalkar');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nGÖSTERGE → PLANA UYGULA TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
