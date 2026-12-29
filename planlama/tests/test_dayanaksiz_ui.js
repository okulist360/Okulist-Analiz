// Öğrencisi olmayan sınıfın ücreti (V.1.2): fiyat maliyetten türüyorsa o sınıfın satırında bu yıla ait hiçbir tutar yazmaz – bütün ekranlarda ve iki
// CSV'de. İzin verilen sayılar yalnız geçen yılın yazılı fiyatları (ve toplamları) ile MEB tavanlarıdır. Hesap değişmez; dolu çalışmada satırlar doludur.
//   node test_dayanaksiz_ui.js [tür]
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const HTML = path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), TURLER = ['mebbis', 'paket', 'kademe'], tur = process.argv[2];
if (!tur) {
  let kaldi = 0; Promise.all(TURLER.map((t) => new Promise((b) => { let c = ''; const p = spawn(process.execPath, [__filename, t], { stdio: ['ignore', 'pipe', 'pipe'] }); p.stdout.on('data', (x) => { c += x; }); p.stderr.on('data', (x) => { c += x; }); p.on('close', (k) => { console.log(c.trim()); if (k) kaldi++; b(); }); })))
    .then(() => { console.log(kaldi ? 'HATA VAR' : 'TÜMÜ GEÇTİ – öğrencisiz sınıfın ücreti'); process.exit(kaldi ? 1 : 0); });
} else {
  const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String((e.detail && e.detail.stack) || e.message).slice(0, 300)));
  const w = new JSDOM(fs.readFileSync(HTML, 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window; w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)); let say = 0, kaldi = 0; const ok = (k, ad) => { say++; if (!k) { kaldi++; if (kaldi < 30) console.log('  ✗ ' + ad); } };
  setTimeout(() => {
    ev(`window.__kur = (a, z) => { S = JSON.parse(window.__T); for (let i = a; i <= z; i++) { S.ogr[i].yen = S.ogr[i].yen.map(() => null); S.ogr[i].yeni = S.ogr[i].yeni.map(() => null); S.ogr[i].mevcut = null; } buildAll(); recalc(); };
      window.__c = {}; download = (a, b) => { window.__c[a] = b; };
      ACT.sample(); S.params.fiyatKurali = '${tur}'; S.params.kitapUygulamaOran = .9; S.ucret.ilan.forEach((r, i) => { r[0] += i * 1111; }); recalc(); window.__T = JSON.stringify(S);`);
    // sınıfın bütün ekranlardaki satırları (kutuların içi dahil) + iki CSV'deki satırları: [yer, metin]
    const satirlar = (i) => J(`(() => { const ad = S.ogr[${i}].ad, o = []; Object.keys(TITLES).filter((v) => !['dagilim', 'yildevri', 'yardim', 'mizan', 'personel', 'bordro', 'norm', 'ogrenci'].includes(v)).forEach((v) => { go(v);
        [...document.querySelectorAll('#v-' + v + ' tr')].filter((r) => r.cells[0] && r.cells[0].textContent.trim() === ad).forEach((r) => o.push([v, [...r.cells].slice(1).map((c) => { const n = c.querySelector('input'); return n ? n.value || n.placeholder : c.textContent; }).join(' | ')])); });
      window.__c = {}; ACT['csv-veli'](); ACT['csv-ozet'](); Object.entries(window.__c).forEach(([d, m]) => m.split('\\n').filter((s) => s.replace(/"/g, '').startsWith(ad + ';')).forEach((s) => o.push(['csv ' + d.split('_2')[0], s]))); return o; })()`);
    const sayi = (m) => (m.match(/\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{4,}(?:[.,]\d+)?/g) || []).map((x) => (/\.\d{3}/.test(x) ? Math.round(Number(x.replace(/\./g, '').replace(',', '.'))) : Math.round(Number(x.replace(',', '.')))));
    // izin verilenler: geçen yılın beş fiyatı ve bunların her toplamı (yükselen öğrencinin geçen yılki fiyatı bir alt sınıfınkidir); sınıfın fiyat olmayan alanları (MEB tavanları)
    const gecenYil = (i) => { const g = J(`S.ucret.ilan[${i}].map((v) => Number(v) || 0)`), s = new Set(); for (let m = 0; m < 32; m++) s.add(Math.round(g.reduce((a, v, j) => a + (m & (1 << j) ? v : 0), 0))); return s; };
    const tavanlar = (i) => new Set(J(`Object.entries(R.motor[${i}]).filter(([k, v]) => !FIYAT_ALAN.includes(k) && typeof v === 'number' && isFinite(v)).map(([, v]) => Math.round(v))`));
    ev('S = JSON.parse(window.__T); buildAll(); recalc()'); const dolu = [0, 1, 5].map(satirlar), vok = ev('R.ozet.vok');
    dolu.forEach((l, j) => { ok(l.length > 8, `dolu çalışmada satır bulundu (${j}): ${l.length}`); ok(new Set(l.map((x) => x[0])).size > 7, 'ekran ve CSV: ' + [...new Set(l.map((x) => x[0]))].join()); ok(l.filter((x) => /^(veli|sonuc|ozet|fiyat|csv)/.test(x[0])).every((x) => !/NaN|undefined/.test(x[1])), 'dolu çalışmada bozuk hücre yok'); });
    [[0, 0], [1, 4], [5, 8], [1, 1]].forEach(([a, z]) => {
      ev(`window.__kur(${a}, ${z})`); const j = { 0: 0, 1: 1, 5: 2 }[a], gec = new Set([...gecenYil(a), ...(a ? gecenYil(a - 1) : [])]), l = satirlar(a);
      ok(ev('!gecersizMi()'), `${tur} ${a}–${z}: kapı açık`); ok(l.length === dolu[j].length || l.length > 8, `${a}–${z}: satır sayısı ${l.length}`);
      if (tur === 'mebbis') { ok(l.filter((x) => x[0] === 'veli').some((x) => sayi(x[1]).length > 3), `Ücret Esaslı ${a}–${z}: fiyat tavandan geldiği için yazar`); return; }
      const tv = tavanlar(a), yabanci = (m) => sayi(m).filter((x) => x > 999 && !gec.has(x) && !tv.has(x));
      ok(dolu[j].some((x) => x[0] === 'veli' && yabanci(x[1]).length > 3) && dolu[j].some((x) => /^csv/.test(x[0]) && yabanci(x[1]).length > 3), 'denetimin kendisi: dolu çalışmanın fiyatlarını yakalar');
      l.forEach(([yer, m]) => { const k = yabanci(m); ok(!k.length, `${tur} ${a}–${z} ${yer}: ${k.join()} ← ${m.slice(0, 160)}`); ok(!/NaN|undefined/.test(m), `${yer}: ${m.slice(0, 120)}`); });
      l.filter(([y]) => /^(veli|ozet|csv)/.test(y)).forEach(([y, m]) => ok(!/%\s?-?\d/.test(m) && !/altında|üstünde/.test(m), `${tur} ${a}–${z} ${y}: artış / tavan karşılaştırması ← ${m.slice(0, 160)}`));
    });
    // Ücret Esaslı: öğrencisi ve geçen yıl ücreti (tavanı) olmayan sınıfın fiyatı maliyetten gelir – öbür türler gibi “—”; hesap değişmez
    if (tur === 'mebbis') [[0, 0, '[0, 0, 0, 0, 0]'], [1, 1, '[0, 0, 0, 0, 0]'], [5, 5, '[0, 0, 0, 0, 0]'], [5, 8, '[null, null, null, null, null]']].forEach(([a, z, il]) => {
      ev(`window.__kur(${a}, ${z}); for (let i = ${a}; i <= ${z}; i++) S.ucret.ilan[i] = ${il}; buildAll(); recalc()`); const ad = `tavansız ${a}–${z}`, l = satirlar(a), gec = new Set(a ? gecenYil(a - 1) : [0]), tv = tavanlar(a);
      const h = J(`(() => { const r = E.compute(S); return [r.motor[${a}].R, R.hamMotor ? R.hamMotor[${a}].R : null, r.motor[${a}].K, r.ozet.vok === R.ozet.vok, r.ozet.topGelir === R.ozet.topGelir, r.ozet.topGider === R.ozet.topGider, r.motorTop.BF === R.motorTop.BF, r.motorTop.BA === R.motorTop.BA]; })()`);
      ok(ev('!gecersizMi()') && (a === 1 || a === 5 && z === 5 ? h[0] > 1000 : h[0] === 0) && h[1] === h[0] && h[2] === 0 && h.slice(3).every(Boolean), `${ad}: motorun tutarı, kâr ve toplamlar değişmez ${h}`);
      ok(l.length > 8 && ['sonuc', 'ozet', 'veli', 'csv'].every((y) => l.some((x) => x[0].startsWith(y))), `${ad}: satır sayısı ${l.length}`);
      l.forEach(([yer, m]) => { const k = sayi(m).filter((x) => x > 999 && !gec.has(x) && !tv.has(x)); ok(!k.length && !/NaN|undefined/.test(m), `${ad} ${yer}: ${k.join()} ← ${m.slice(0, 160)}`); });
      l.filter(([y]) => /^(veli|ozet|csv)/.test(y)).forEach(([y, m]) => ok(/—/.test(m) && !/%\s?-?\d/.test(m), `${ad} ${y}: “—” ← ${m.slice(0, 160)}`));
      // kademesinde hiç öğrenci yoksa motor tutar bulmaz (0); kararı yazılı sınıfın dayanağı vardır
      ev(`S.ucret.karar[${a}][0] = 456789; recalc()`); ok(ev(`R.motor[${a}].R`) === 456789, `${ad}: kararı yazılı ücret görünür`);
    });
    ev('S = JSON.parse(window.__T); buildAll(); recalc()'); ok(ev('R.ozet.vok') === vok && JSON.stringify([0, 1, 5].map(satirlar)) === JSON.stringify(dolu), 'dolu çalışmaya dönünce her hücre aynı');
    // geçen yılın eğitim kutusu boş, öğrencisi var: bu yılın ücreti yazar, artış ve geçen yıl karşılaştırması yazmaz
    if (tur !== 'mebbis') { ev('S = JSON.parse(window.__T); S.ucret.ilan[2][3] = null; recalc()'); ok(J('R.ozet.tablo[2]').paket > 0 && J('R.ozet.tablo[2].paketArtis') === null, 'geçen yıl yemek kutusu boş sınıfın paket artışı “—”: ' + ev('JSON.stringify([R.ozet.tablo[2].artis, R.ozet.tablo[2].paketArtis])')); }
    ok(!hata.length, 'betik hatası: ' + hata.slice(0, 2).join(' | ')); console.log(`${kaldi ? 'KALDI' : 'TAMAM'} ${tur}: ${say - kaldi}/${say}`); process.exit(kaldi ? 1 : 0);
  }, 500);
}
