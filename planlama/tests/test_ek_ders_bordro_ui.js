// Ek ders gideri kuralının ekranı (V.1.2.1): kayıtlı çalışma aynı kalır, “Uygula / Geri al”, dağıtım notu, hızlı deneme. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), msg = (s) => ev(`$('${s}') ? $('${s}').textContent.replace(/\\s+/g, ' ') : ''`), y = (a, b) => Math.abs(a - b) < 0.01;
setTimeout(() => {
  ok(ev('DEFAULTS.params.ekDersKurali') === 'bordro' && ev('SAMPLE.params.ekDersKurali') === 'bordro', 'yeni çalışma ve örnek veri bordrodan hesaplar');
  ev(`ACT.sample(); S.params.atolyeOkutan = 'ekders'; S.params.kulupGrup = 10; buildAll(); touch()`);
  const yeni = ev('R.ekDers.atolye'), gider = ev('R.ozet.topGider');
  // V.1.2'de kaydedilmiş dosya: alan yok
  ev(`(() => { const s = JSON.parse(JSON.stringify(S)); delete s.params.ekDersKurali; loadObj(s); go('baslangic'); })()`);
  const e = ev('R.ekDers.atolye'), g0 = ev('R.ozet.topGider');
  ok(ev('S.params.ekDersKurali') === null && y(e, ev('R.ekDers.saat * R.ekDers.katsayi * R.ekDers.yil')) && !y(e, yeni), `eski dosya önceki kuralla açılır (${Math.round(e)}; bordrodan ${Math.round(yeni)})`);
  const F = (x) => Math.round(x).toLocaleString('tr-TR'), m = msg('#ekdersMsg');
  ok(m.includes('Ek ders gideri kişinin kendi bordrosuyla hesaplanırsa') && m.includes(F(yeni + ev('ekDersAcik(etkiHesap(ekDersUygula).r)')) + ' TL olur (fark') && m.includes('siz seçmeden değişmez'), 'satır yeni gideri ve farkı söyler: ' + m.slice(0, 420));
  ev(`go('norm'); go('baslangic')`); ok(y(ev('R.ozet.topGider'), g0), 'seçilmeden rakam değişmez');
  ev(`ACT['ekders-uygula']()`); ok(y(ev('R.ekDers.atolye'), yeni) && y(ev('R.ozet.topGider'), gider) && ev('S.params.ekDersKurali') === 'bordro' && msg('#ekdersGeriMsg').includes('Geri al'), '“Uygula” yeni çalışmayla aynı rakamı verir');
  ev(`$('#ekdersGeriMsg [data-act="kural-geri"]').click()`); ok(y(ev('R.ozet.topGider'), g0) && ev('S.params.ekDersKurali') === null && !!msg('#ekdersMsg'), '“Geri al” önceki rakamı getirir');
  ev(`ACT['ekders-kalsin']()`); ok(y(ev('R.ozet.topGider'), g0) && !msg('#ekdersMsg'), '“Bu çalışmadaki kalsın” sorar mı: hayır, rakam aynı');
  ev(`go('norm')`); ok(!msg('#ekDersDagitim'), 'önceki kuralda dağıtım notu yok');
  ev(`S.params.ekDersKurali = 'bordro'; buildAll(); touch(); go('norm')`); ok(/ilgili \d+ öğretmene çalışma oranına göre dağıtılmış varsayılır/.test(msg('#ekDersDagitim')), msg('#ekDersDagitim'));
  // yalnız atölyesi / açığı olmayan kayıtta sorulmaz
  ev(`(() => { ACT.sample(); S.params.ekDersKurali = null; S.params.atolyeOkutan = 'ogretmen'; S.norm.gorevler.forEach((g) => { if (g.kapatma === 'Ek ders') g.kapatma = 'Yeni kadro'; }); buildAll(); touch(); go('baslangic'); })()`);
  ok(!msg('#ekdersMsg'), 'ek ders gideri olmayan çalışmada sorulmaz');
  // hızlı deneme: maaş oranı ek dersin dilimini ve tutarını da büyütür
  const dn = (k) => { ev(`(() => { ACT.sample(); S.params.atolyeOkutan = 'ekders'; S.params.ekDersKurali = ${k}; buildAll(); touch(); go('ozet'); })()`); const a = ev('R.ekDers.atolye'); return [a, ev(`(() => { const s = clone(S); s.params.maasEk = 0.1; return E.compute(s).ekDers.atolye; })()`)]; };
  const n1 = dn("'bordro'"), n0 = dn('null'); ok(n1[1] > n1[0] * 1.09 && y(n0[1], n0[0]), `maaş +%10: bordrodan ${Math.round(n1[0])} → ${Math.round(n1[1])}; önceki kuralda değişmez`);
  ok(errors.length === 0, 'sayfa hatası yok ' + errors.slice(0, 2).join(' '));
  console.log(fail ? `EK DERS BORDRO EKRAN TESTİ: ${fail} HATA` : 'EK DERS BORDRO EKRAN TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 50);
