// MEB tavanı aşılamaz (karar 09.12.2026
// 3.3 Karar'a elle yazılan fiyat ve gösterge “Plana uygula”). Tek paket kipinde eğitim, etüt, takviye ve
// kitap fiyatı tavanı olan kalemde tavana indirilir; yemek serbest; geçen yıl 0 olan kalemde tavan yok. Excel başvurusu ('kademe') eskisi gibi.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; const uyarilar = []; w.confirm = () => true; w.alert = (m) => uyarilar.push(String(m));
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
setTimeout(() => {
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; buildAll(); touch();`);   // örnek veri 12.12.2026: Ücret Esaslı; bu test tek paketten başlar
  const t = ev('E.takviyeSinifi(S.ogr)');
  const i = ev(`R.motor.findIndex((o) => o.D > 0 && o.K > 0 && o.U > 0)`);
  ok(i >= 0, 'eğitim ve etüt tavanı olan sınıf: ' + ev(`S.ogr[${i}].ad`));
  // elle hesap: tavan = rounddown(geçen yıl × (1 + (ÜFE+TÜFE)/2 × katsayı)); geçen yıl ilanı 100.000, oran %30, katsayı 1 → 130.000
  ev(`S.params.tefeTufe = 0.3; S.params.mebGiris = 1; S.params.mebDevam = 1; S.params.mebDiger = 1;
      S.ucret.ilan.forEach((r) => { r[0] = 100000; r[1] = 20000; r[4] = 5000; }); S.ucret.ilan[${t}][2] = 10000; touch();`);
  const o0 = J(`R.motor[${i}]`);
  ok(o0.K === 130000 && o0.U === 26000 && o0.AR === 6500, `tavanlar: eğitim 130.000, etüt 26.000, kitap 6.500 (${o0.K} / ${o0.U} / ${o0.AR})`);
  // 1) 3.3 Karar'a tavandan yüksek yazılan fiyat: hesap tavanı kullanır
  ev(`S.ucret.karar[${i}] = [150000, 30000, null, 90000, 9000]; S.ucret.karar[${t}][2] = 20000; touch();`);
  const o1 = J(`R.motor[${i}]`), tk = J(`R.motor[${t}]`);
  ok(o1.R === 130000 && o1.Y === 26000 && o1.AW === 6500, 'eğitim 150.000 → 130.000, etüt 30.000 → 26.000, kitap 9.000 → 6.500 (hesapta)');
  ok(o1.AO === 90000, 'yemek serbest: 90.000 aynen');
  ok(tk.AG === 13000, '8. sınıf takviye 20.000 → 13.000 (kendi geçen yıl fiyatı 10.000 × 1,3)');
  ok(J('R.tavanKirpilan').length === 4, 'kırpılan dört fiyat listelenir: ' + J('R.tavanKirpilan').map((x) => x.sinif + ' ' + x.kalem).join(', '));
  ev(`go('baslangic')`);
  ok(q('#v-baslangic').textContent.indexOf('MEB tavanını aşan karar fiyatı tavana indirildi') >= 0, 'Başlangıç’ta not');
  // 2) kutuya tavandan yüksek yazılınca kutudan çıkarken tavana iner, ileti çıkar
  ev(`go('ucret')`);
  const el = q(`[data-path="ucret.karar.${i}.0"]`);
  el.value = '140.000'; fire(el, 'input'); fire(el, 'change');
  ok(ev(`S.ucret.karar[${i}][0]`) === 130000 && uyarilar.some((m) => m.indexOf('MEB tavanını aşamaz') >= 0 && m.indexOf('130.000') >= 0), 'kutu 140.000 → 130.000, ileti: ' + (uyarilar[uyarilar.length - 1] || '').slice(0, 90));
  const el2 = q(`[data-path="ucret.karar.${i}.3"]`); const n0 = uyarilar.length;
  el2.value = '95.000'; fire(el2, 'input'); fire(el2, 'change');
  ok(ev(`S.ucret.karar[${i}][3]`) === 95000 && uyarilar.length === n0, 'yemek kutusu sınırlanmaz');
  // 3) geçen yıl 0 olan kalemde tavan yok
  ev(`S.ucret.ilan[${i}][1] = 0; S.ucret.karar[${i}][1] = 30000; touch();`);
  ok(J(`R.motor[${i}]`).Y === 30000, 'geçen yıl etüdü 0 olan sınıfta etüt 30.000 aynen (tavan yok)');
  // 4) gösterge “Plana uygula”: tavanın üstüne yazmaz
  ev(`S.ucret.karar = S.ucret.karar.map(() => [null, null, null, null, null]); S.ucret.ilan[${i}][1] = 20000; touch();`);
  ev(`gstSifirla(); GST.u = gstTaban().u0 * 1.4;`);
  const h = J(`(() => { const h = gstUygulaHesap(); return { kr: h.s.ucret.karar, metin: h.metin, K: h.r.motor.map((o) => [o.K, o.U, o.AR]) }; })()`);
  const asan = h.kr.filter((kr, j) => { const tv = J(`[R.motor[${j}].K, R.motor[${j}].U, R.motor[${j}].AB, 0, R.motor[${j}].AR]`); return kr.some((v, c) => tv[c] > 0 && v > tv[c]); });
  ok(asan.length === 0, 'Plana uygula (+%40): hiçbir eğitim / etüt / takviye / kitap fiyatı tavanı aşmaz');
  ok(h.metin.indexOf('MEB tavanı aşılamaz; şu fiyatlar tavanda kalır') >= 0, 'onay metninde tavanda kalanlar yazılır');
  // 5) eski kural (Excel başvurusu): kırpma yok
  ev(`S.params.fiyatKurali = 'kademe'; S.ucret.karar[${i}][0] = 150000; touch();`);
  ok(J(`R.motor[${i}]`).R === 150000 && J('R.tavanKirpilan').length === 0, 'kademe kuralında eskisi gibi (yalnız uyarı sayacı)');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nMEB TAVANI AŞILAMAZ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
