// Tahsil edilemeyen alacak (654) kanunen kabul edilmeyen gider; hazırlık ödeneğinde gelir vergisi istisnası açıklanan tutarla sınırlı.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0, top = 0; const ok = (c, m) => { top++; if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const y = (a, b, t) => Math.abs(a - b) < (t || 0.01), msg = (s) => { const e = w.document.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ') : ''; };
setTimeout(() => {
  console.log('tahsil edilemeyen alacak vergi tahminini düşürmez');
  ok(ev('DEFAULTS.params.tahsilKurali') === 'kkeg' && ev('SAMPLE.params.tahsilKurali') === 'kkeg', 'çalışma ve örnek veri kararla başlar');
  // belgedeki örnek: 265.980,00 TL alacak, %25 → 66.495,00 TL
  ev(`ACT.sample(); S.params.kvOrani = 0.25; touch();`); const t0 = J('{ vok: R.ozet.vok, kv: R.ozet.kv }');
  ev(`S.params.tahsilKayip = 265980 / (R.motorTop.BF + R.motorTop.BH); S.ogr.forEach((r, i) => { const m = R.motor[i]; S.ucret.karar[i] = [m.R, m.Y, m.AG, m.AO, m.AW]; }); touch();`);
  const taz = ev('R.ek.tahsil');
  ok(y(taz, 265980, 1), `tahsil edilemeyen ${Math.round(taz)} TL gider yazılır`);
  const yeni = J('{ vok: R.ozet.vok, kv: R.ozet.kv, m: R.ozet.kvDetay.matrah, k: R.ozet.kvDetay.kkeg, u: R.motor.map((m) => m.R) }');
  ev(`S.params.tahsilKurali = null; touch();`); const eski = J('{ vok: R.ozet.vok, kv: R.ozet.kv, m: R.ozet.kvDetay.matrah, k: R.ozet.kvDetay.kkeg, u: R.motor.map((m) => m.R) }');
  ok(y(eski.kv - yeni.kv, taz * 0.25, 0.01) && y(eski.kv - yeni.kv, 66495, 1), `vergi farkı ${Math.round(eski.kv - yeni.kv)} TL = 265.980,00 × %25 = 66.495,00`);
  ok(yeni.vok === eski.vok && y(yeni.m - eski.m, taz) && eski.k === 0 && JSON.stringify(yeni.u) === JSON.stringify(eski.u), 'vergi öncesi kâr ve ücretler aynı; matrah alacak kadar yüksek');
  ev(`go('ozet')`); ok(!!msg('#supheliNot') && !/kanunen kabul edilmeyen/.test(msg('#v-ozet')), 'karar verilmemiş çalışmada önceki not kalır');
  // kayıtlı çalışma sorulmadan değişmez
  ev(`S = kayittanYukle(JSON.parse(JSON.stringify(S))); buildAll(); touch(); go('baslangic')`);
  ok(ev('S.params.tahsilKurali') === null && ev('R.ozet.kv') === eski.kv && /siz seçmeden değişmez/.test(msg('#tahsilMsg')), 'kayıtlı çalışma aynı sonuçla açılır, Başlangıç’ta sorulur');
  ev(`ACT['tahsil-kalsin']()`); ok(!msg('#tahsilMsg') && ev('R.ozet.kv') === eski.kv && !!msg('#tahsilKural'), '“Kalsın”: sonuç aynı, soru kalkar, Varsayımlar’da değiştirilebilir');
  ev(`S.params.tahsilKurali = null; buildAll(); touch(); ACT['tahsil-uygula']()`);
  ok(ev('R.ozet.kv') === yeni.kv && /uygulandı/.test(msg('#tahsilGeriMsg')), '“Uygula”: karar uygulanır, geri alma satırı çıkar');
  ev(`go('ozet')`); ok(/Eklenen: tahsil edilemeyen alacak \(kanunen kabul edilmeyen gider\)/.test(msg('#v-ozet')) && !msg('#supheliNot'), 'Özet’te matraha eklenen satır');
  ok(/kanunen kabul edilmeyen gider/.test(J('planVerisi(S, R)').gider.find((g) => g.kod === '654.01').ad), 'plan dosyasında 654.01 adı');
  ev(`document.querySelector('[data-kural="tahsil"]').click()`); ok(ev('S.params.tahsilKurali') === null && ev('R.ozet.kv') === eski.kv, '“Geri al” önceki hesaba döner');
  // tutarı olmayan kayıt sorulmaz
  ev(`S.params.tahsilKayip = null; S.params.tahsilKurali = null; S = kayittanYukle(JSON.parse(JSON.stringify(S))); buildAll(); touch();`);
  ok(ev('S.params.tahsilKurali') === 'kkeg' && !msg('#tahsilMsg'), 'tahsil edilemeyen payı olmayan kayıtta soru çıkmaz (sonuç aynı)');
  console.log('hazırlık ödeneğinde istisna açıklanan brüt tutarla sınırlı');
  const kisi = (oran, ek) => { ev(`ACT.sample(); S.personel.forEach((p) => Object.keys(p).forEach((k) => { if (k !== 'id') p[k] = Array.isArray(p[k]) ? p[k].map(() => null) : null; }));
    const og_ = S.norm.gorevler.find((g) => g.grup === 'Eğitim' && !/D\\. Eğitimi/.test(g.ad)).ad; Object.assign(S.personel[0], { ad: 'Hayali Kişi', sinif: S.params.sinif[0].ad, gorev: og_, tur: 'Kadrolu', maasaDahil: 20, mevcutNet: 60000 });
    Object.assign(S.params, { odenekNet: 20000, odenekArtis: 0, sgkIsci: 0.15, damga: 0.00759 }); ${oran ? `S.params.gvOran = [${oran},${oran},${oran},${oran},${oran}];` : ''} ${ek || ''} touch();`); return J('R.pers[0].odenek'); };
  // elle: 20.000 ÷ (1 − 0,15 − 0,00759) = 23.741,41; istisna 10.000 brüt, dilim %15: B × 0,84241 − 0,15 × 0,85 × (B − 10.000) = 20.000 → B = 18.725 ÷ 0,71491 = 26.192,11
  const bos = kisi(0.15); ok(y(bos.brut, 23741.41) && bos.vergi === 0, 'kutu boş: brüt 23.741,41, gelir vergisi yok');
  const d15 = kisi(0.15, 'S.params.odenekIstisna = 10000;'); ok(y(d15.brut, 26192.11) && y(d15.vergi, (26192.11 - 10000) * 0.85 * 0.15) && y(d15.net, 20000), `açıklanan 10.000: brüt ${d15.brut.toFixed(2)} = 26.192,11; vergi ${d15.vergi.toFixed(2)} = 2.064,49; net 20.000`);
  // %27 dilim: (20.000 − 0,27 × 0,85 × 10.000) ÷ (0,84241 − 0,2295) = 17.705 ÷ 0,61291 = 28.886,79
  const d27 = kisi(0.27, 'S.params.odenekIstisna = 10000;'); ok(y(d27.brut, 28886.79) && y(d27.net, 20000), `%27 dilimde brüt ${d27.brut.toFixed(2)} = 28.886,79`);
  const isv = ev('S.params.sgkIsveren'); ok(y(d27.maliyet, d27.brut * (1 + isv)), 'işveren SGK payı ödeneğin bütününden');
  ok(y(kisi(0.15, 'S.params.odenekIstisna = 23741.42;').brut, 23741.41) && y(kisi(0.15, 'S.params.odenekIstisna = 90000;').vergi, 0), 'açıklanan tutarı aşmayan ödenek vergilenmez');
  const sifir = kisi(0.15, 'S.params.odenekIstisna = 0;'); ok(y(sifir.brut, 20000 / (0.84241 - 0.1275)), 'açıklanan tutara 0 yazılırsa bütünü vergilenir');
  const ger = kisi(0, 'S.params.odenekIstisna = 10000;'); ok(y(ger.net, 20000) && ger.vergi > d15.vergi, 'gerçek dilimlerle de ele geçen 20.000');
  const drt = kisi(0.15, "S.params.odenekIstisna = 10000; S.params.odenekTaksit = 'dort';"); ok(y(drt.brut, 26192.11) && y(drt.vergi, d15.vergi), 'dört taksitte toplam aynı');
  ok(y(kisi(0.15, 'S.params.odenekIstisna = 10000; S.params.odenekArtis = 0.4;').brut, 26192.11 * 1.4), 'ödenek ve açıklanan tutar aynı oranda artar');
  kisi(0, ''); const h0 = J('[R.ozet, R.bordro, R.motor]'); kisi(0, 'S.params.odenekIstisna = null;'); ok(JSON.stringify(h0) === JSON.stringify(J('[R.ozet, R.bordro, R.motor]')), 'boş kutu: bütün sonuçlar birebir aynı');
  kisi(0, 'S.params.odenekIstisna = 10000; S.params.odenekArtis = 0.35;'); ok(y(J('yearRollover(S, R)').params.odenekIstisna, 13500), 'yıl devri: 10.000 → 13.500');
  ev(`buildAll(); go('varsayim')`); ok(/Brüt; mali müşavirinizle teyit edin/.test(msg('#v-varsayim')) && /aşan kısmın gelir vergisi/.test(msg('#odenekNot')), 'Varsayımlar’da kutu, teyit notu ve hesap satırı');
  console.log('J9) yıl içi ayrılış plan dosyasında 610 hesabında gösterilmez; rakam değişmez');
  const OZ = () => J("[R.ozet, R.motor, R.nakit, R.gosterge || null, R.ek]"), pk = () => { const p = J('planVerisi(S, R)'); return { p, k: (kod) => p.gider.find((g) => g.kod === kod), oz: JSON.stringify([p.sonuc, p.gelir, p.personel, p.gider.reduce((t, g) => t + g.tutar, 0)]) }; };
  const kay = `ACT.sample(); { const s = JSON.parse(JSON.stringify(S)); s.params.ayrilisOran = [0.02, 0.02, 0.02]; s.params.ayrilisAy = 'Ocak'; delete s.params.ayrilisKurali; loadObj(s); go('baslangic'); }`;
  ev(kay); const o1 = JSON.stringify(OZ()), e1 = pk();
  ok(e1.k('610.01') && !e1.k('AYRILIS') && /610 \(satıştan iadeler\)/.test(msg('#ayrilisMsg')), 'kayıtlı çalışma 610.01 ile açılır, Başlangıç’ta sorulur');
  w.document.querySelector('#v-baslangic [data-act="ayrilis-uygula"]').click(); const e2 = pk();
  ok(!e2.k('610.01') && y(e2.k('AYRILIS').tutar, e1.k('610.01').tutar) && JSON.stringify(e2.k('AYRILIS').aylik) === JSON.stringify(e1.k('610.01').aylik) && e2.k('AYRILIS').nakitsiz === true && e2.k('AYRILIS').faturasiz === true, 'Uygula: aynı tutar kodsuz satırda');
  ok(JSON.stringify(OZ()) === o1 && e2.oz === e1.oz, 'fiyat, gelir, gider, kâr ve hedef birebir aynı');
  ev(kay); w.document.querySelector('#v-baslangic [data-act="ayrilis-kalsin"]').click(); ok(pk().k('610.01') && JSON.stringify(OZ()) === o1, 'kalsın: 610.01 sürer');
  ev(`loadObj(JSON.parse(JSON.stringify(S))); go('baslangic');`); ok(ev('S.params.ayrilisKurali') === 'kalsin' && !w.document.querySelector('#v-baslangic [data-act="ayrilis-kalsin"]'), 'bir daha sorulmaz');
  ev(`ACT.sample()`); ok(ev('S.params.ayrilisKurali') === 'faturasiz', 'örnek veri ve boş çalışma kodsuz satırla');
  ev(`{ const s = JSON.parse(JSON.stringify(S)); s.params.ayrilisOran = [null, null, null]; delete s.params.ayrilisKurali; loadObj(s); go('baslangic'); }`); ok(ev('S.params.ayrilisKurali') === 'faturasiz' && !msg('#ayrilisMsg'), 'ayrılış oranı boş kayıtta sorulmaz');
  ok(errors.length === 0, 'sayfa hatası yok ' + errors.slice(0, 2).join(' | '));
  console.log(`${top - fail} / ${top} test geçti${fail ? ' – HATA VAR' : ' – KARAR BELGESİ PLANLAMA TESTLERİ GEÇTİ'}`); process.exit(fail ? 1 : 0);
}, 300);
