// Norm kadro ve İK dosyasında atölye / kulüp ek ders seçimi (ek1 / ek2 / ek3) ve görev işareti; önceki dosyaların çevrilmesi. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const w = new JSDOM(fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: new VirtualConsole() }).window;
w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), KULUP = 'Diğer Kulüp ve Atölye Öğretmeni';
const al = (d) => { w.__d = JSON.stringify(d); return J(`(() => { const s1 = normDosyaYaz(clone(S), normDosyaDenetle(JSON.parse(window.__d))), r1 = E.compute(s1), f = normFarkOzeti(S, R, s1, r1); return { s: s1, sat: f.sat, bos: f.bos, oz: JSON.stringify(E.compute(s1).ozet), ayni: JSON.stringify(r1.ozet) === JSON.stringify(E.compute(S).ozet) }; })()`); };
const hata = (d) => { try { al(d); return ''; } catch (e) { return e.message; } }, kutu = (s) => s.norm.cizelge.map((c) => [1, 2, 3].map((k) => (c['ek' + k] === 1 ? 1 : 0)).join('')).join(' ');
const eskiDosya = (d, o) => { const x = JSON.parse(JSON.stringify(d)); x.cizelge.forEach((c) => ['ek1', 'ek2', 'ek3'].forEach((k) => delete c[k])); x.gorevler.forEach((g) => delete g.atolye); delete x.atolyeOkutan; if (o) x.atolyeOkutan = o; return x; };
setTimeout(() => {
  ev(`ACT.sample(); S.params.kulupGrup = 10; buildAll(); touch(); go('norm')`);
  const d0 = J('normDisariVeri()');
  ev(`S.norm.cizelge[13].ek2 = 1; S.norm.cizelge[7].ek3 = 1; touch()`);
  const d1 = J('normDisariVeri()'), k1 = ev('JSON.stringify(E.compute(S).ozet)');
  ok(d1.cizelge[13].ek2 === 1 && d1.cizelge[13].ek1 === 0 && d1.cizelge[7].ek3 === 1 && !('atolyeOkutan' in d1) && d1.surum === 3 && d1.gorevler.filter((g) => g.atolye === 1).map((g) => g.ad).join() === KULUP && !('ekDersMahsup' in d1), 'dosya seçimi satır ve kademe olarak, görev işaretini de taşır');
  ok(al(d1).bos && al(d1).ayni, 'aynı dosya geri alınınca fark yok');
  const g = al(d0); ok(kutu(g.s) === kutu({ norm: { cizelge: d0.cizelge } }) && g.sat.length === 1 && /Kulüp Saati \(İlkokul\) → öğretmen/.test(g.sat[0]) && /Atölye \(Görsel Sanatlar\) \(Ortaokul\) → öğretmen/.test(g.sat[0]), 'fark özeti dersi ve kademeyi yazar: ' + g.sat.join(' '));
  ev(`S.norm.cizelge[13].ek2 = S.norm.cizelge[7].ek3 = 0; S = normalize(S); touch()`); const i = al(d1);
  ok(i.oz === k1 && /Kulüp Saati \(İlkokul\) → mevcut öğretmenler \(ek ders\)/.test(i.sat[0]) && i.s.norm.cizelge[13].okutan2 === KULUP, 'öğretmenli çalışmaya alınınca dosyanın sonucu gelir, öğretmen veride durur');
  // önceki dosyalar
  const e1 = al(eskiDosya(d0, 'ekders')); ok([7, 8, 13].every((n) => [1, 2, 3].every((k) => e1.s.norm.cizelge[n]['ek' + k] === 1)) && !('atolyeOkutan' in e1.s.params) && e1.oz === ev(`(() => { const s = clone(S); s.params.atolyeOkutan = 'ekders'; return JSON.stringify(E.compute(s).ozet); })()`), 'önceki dosya “ekders”: bütün kutulara çevrilir, sonuç önceki okul geneli seçimle aynı');
  ev(`[7, 8, 13].forEach((n) => { [1, 2, 3].forEach((k) => { S.norm.cizelge[n]['ek' + k] = 1; }); }); touch()`);
  const e2 = al(eskiDosya(d0, 'ogretmen')); ok(!/1/.test(kutu(e2.s)) && !e2.bos, 'önceki dosya “ogretmen”: kutular öğretmene döner');
  const e3 = al(eskiDosya(d0)); ok(kutu(e3.s) === kutu(J('S')) && e3.bos && e3.ayni, 'alanı hiç olmayan dosya seçimi değiştirmez, fark göstermez');
  // görev işareti
  ok(e3.s.norm.gorevler.filter((x) => x.atolye === 1).map((x) => x.ad).join() === KULUP, 'işareti olmayan dosyada adından türetilir');
  ev(`(() => { const x = S.norm.gorevler.find((y) => y.ad === ${JSON.stringify(KULUP)}); x.ad = 'Hayali Usta Öğretici'; S.norm.cizelge.forEach((c) => ['okutan1', 'okutan2', 'okutan3'].forEach((k) => { if (c[k] === ${JSON.stringify(KULUP)}) c[k] = x.ad; })); touch(); })()`);
  const d2 = J('normDisariVeri()'), say = (r) => r.s.norm.gorevler.filter((x) => x.atolye === 1).map((x) => x.ad).join();
  ok(say(al(d2)) === 'Hayali Usta Öğretici' && say(al(eskiDosya(d2))) === 'Hayali Usta Öğretici', 'adı değişmiş görevin işareti dosyayla taşınır, işaretsiz dosyada da kalır');
  const d3 = JSON.parse(JSON.stringify(d0)); ['Klüp Öğretmeni', 'Atelye Öğretmeni', 'Kulübe Bekçisi'].forEach((ad, n) => { Object.assign(d3.gorevler[45 + n], { ad, grup: 'Eğitim', yontem: 'Sabit', olcut: 1 }); });
  ok(say(al(eskiDosya(d3))) === KULUP + ',Klüp Öğretmeni,Atelye Öğretmeni', 'işaretsiz dosyada “Klüp” ve “Atelye” tanınır, “Kulübe Bekçisi” tanınmaz');
  ok(ev(`(() => { S.norm.gorevler[44].atolye = 1; const ad = S.norm.gorevler[44].ad; S.norm.gorevler[44].ad = null; window.__e = [ad]; return 1; })()`) === 1 && !al(eskiDosya(d0)).s.norm.gorevler.some((x) => !x.ad && x.atolye), 'adı boş işaretli satır, dosyadaki boş satırları işaretlemez'); ev('S.norm.gorevler[44].ad = window.__e[0]; delete S.norm.gorevler[44].atolye');
  const b1 = JSON.parse(JSON.stringify(d2)); b1.cizelge[13].ek2 = 'x'; const b2 = JSON.parse(JSON.stringify(d2)); b2.gorevler[0].atolye = 5; const b3 = eskiDosya(d2, 'baska');
  ok(/ek ders seçimi okunamadı/.test(hata(b1)) && /işareti okunamadı/.test(hata(b2)) && /okunamadı/.test(hata(b3)), 'bozuk seçim ve işaret kabul edilmez');
  // İK dosyası: seçim, işaret ve mahsup kararı aynen; kapalı mahsup varsayılana dönmez
  ok([null, 'kalsin', 'dus'].every((v) => { ev(`S.params.ekDersMahsup = ${JSON.stringify(v)}; S = normalize(S); touch()`); return ev(`(() => { const s = kayittanYukle(clone(ikDosyaVerisi().s)); return s.params.ekDersMahsup === ${JSON.stringify(v)} && JSON.stringify(s.norm) === JSON.stringify(S.norm); })()`); }), 'İK dosyası mahsup kararını, kutu seçimini ve işareti aynen taşır');
  // dosya sürümü: ek ders kutusu ya da elle konmuş / kaldırılmış işaret varsa 3, yoksa önceki sayfaların biçimi
  const kr = (kod) => { ev(`ACT.sample(); ${kod}; S = normalize(S); buildAll(); touch()`); return J('normDisariVeri()'); }, U = "S.norm.gorevler.find((g) => g.ad === 'Görsel Sanatlar Öğretmeni')", K = `S.norm.gorevler.find((g) => g.ad === ${JSON.stringify(KULUP)})`;
  const v1 = kr('0'); ok(v1.surum === 1 && v1.atolyeOkutan === 'ogretmen' && !v1.cizelge.some((c) => 'ek1' in c) && !v1.gorevler.some((x) => 'atolye' in x), 'seçim ve elle işaret yokken sürüm 1, alanlar önceki biçimde');
  ok(kr('S.norm.cizelge[7].ek1 = 1').surum === 3 && kr(U + '.atolye = 1').surum === 3 && kr(K + '.atolye = 0').surum === 3 && kr('S.norm.cizelge[1].ek2 = 1').surum === 1, 'kutu, elle konan ve elle kaldırılan işaret sürümü 3 yapar; atölye olmayan satırdaki değer saklanmaz');
  // özet: işaret, tek fark olsa da yazar ve uygulanır; ek ders giderini değiştiriyorsa tutar da yazar
  const KISI = `[7, 8, 13].forEach((i) => [1, 2, 3].forEach((k) => { S.norm.cizelge[i]['ek' + k] = 1; })); S.params.ekDersMahsup = 'dus'; S.params.kulupGrup = 10; Object.assign(S.personel.find((p) => !p.ad), { ad: 'Hay.. Usta..', sinif: 'Eğitim personeli', tur: 'Ders Saat Ücretli', ucretliSaat: 500, maasaDahil: 60, dagitim: 'İlkokul', gorev: 'Görsel Sanatlar Öğretmeni' })`;
  const onay = [], uyari = []; w.confirm = (m) => { onay.push(m); return true; }; w.alert = (m) => { uyari.push(m); };
  const di = kr(KISI + '; ' + U + '.atolye = 1'), g1 = ev('R.ozet.topGider'), e1s = ev('R.ekDers.saat'), dk = kr(KISI), g0 = ev('R.ozet.topGider'), e0s = ev('R.ekDers.saat'); w.__m = JSON.stringify(di); const r1 = ev('normIceAlMetin(window.__m)'), m1 = onay.pop() || '', nf = (v) => ev(`F(${v}, 'int')`);
  ok(r1 === 'ana' && /Atölye \/ kulüp işareti: Görsel Sanatlar Öğretmeni – işaretlenir/.test(m1) && m1.includes(`Ek ders gideri: atölye / kulüp ${ev(`F(${e0s}, 'num')`)} → ${ev(`F(${e1s}, 'num')`)} saat`) && m1.includes(`toplam gider ${nf(g0)} → ${nf(g1)} TL`) && g1 < g0 && ev('R.ozet.topGider') === g1, 'tek fark işaret: ' + m1.split('\n').slice(3, 8).join(' '));
  w.__m = JSON.stringify(dk); const r2 = ev('normIceAlMetin(window.__m)'), m2 = onay.pop() || ''; ok(r2 === 'ana' && /Görsel Sanatlar Öğretmeni – kaldırılır/.test(m2) && ev('R.ozet.topGider') === g0, 'işareti kaldıran dosya da yazar'); ok(ev('normIceAlMetin(window.__m)') === null && /aynı; değişecek/.test(uyari.pop()), 'aynı dosya ikinci kez: değişiklik yok');
  // aynı adlı iki satır tek görevdir: biri işaretliyken işaret satırı → özet işaret yazmaz; ikisi de kalkınca bir kez yazar
  const RB = 'Hayali Robotik', iki = (x, y) => kr(KISI + `; [${x}, ${y}].forEach((v, i) => Object.assign(S.norm.gorevler[45 + i], { ad: '${RB}', grup: 'Eğitim', yontem: 'Sabit', olcut: 1, dagitim: 'Öğrenci', kalem: 'Eğitim', atolye: v })); S.personel.find((p) => p.ad === 'Hay.. Usta..').gorev = '${RB}'`);
  const d00 = iki(0, 0), d11 = iki(1, 1), d01 = iki(0, 1), sat = (d) => al(d).sat.filter((x) => /işareti/.test(x)).join(' ');
  ok(sat(d01) === '' && al(d01).bos && sat(d11) === '' && al(d11).ayni && sat(d00) === `• Atölye / kulüp işareti: ${RB} – kaldırılır` && say(al(eskiDosya(d01))).split(',').includes(RB), 'aynı adlı iki satırdan biri işaretliyken: etkisi olmayan işaret farkı yazılmaz, işaretsiz dosya işareti düşürmez; ikisi de kalkınca bir kez yazılır');
  // rastgele dosyalar: dosyanın uyguladığı her alan özette yazılı; özet boşsa hiçbir şey uygulanmaz
  let t = 17, eksik = 0, uygulanan = 0, gosterilen = 0, gider = 0, bosN = 0, ornek = ''; const r = () => (t = (t * 1103515245 + 12345) % 2147483648) / 2147483648, sec = (l) => l[Math.floor(r() * l.length)]; kr(KISI); ev('window.__ana = JSON.stringify(S)');
  for (let n = 0; n < 220; n++) {
    const d = JSON.parse(JSON.stringify(n % 2 ? di : dk)), nk = Math.floor(r() * 4);
    for (let q = 0; q < nk; q++) { const c = sec(d.cizelge), x = sec(d.gorevler); [() => { c['ek' + sec([1, 2, 3])] = sec([0, 1]); }, () => { x.atolye = sec([0, 1]); }, () => { x.olcut = Math.floor(r() * 30); }, () => { c[sec(['okutan1', 'okutan2', 'okutan3', 'okutan3E'])] = sec(['Sınıf Öğretmeni', KULUP, null]); }, () => { d.kulupGrup = sec([null, 8, 12]); }, () => { d.native.saat[Math.floor(r() * 9)] = Math.floor(r() * 5); }, () => { x.grup = sec(['İdari', 'Destek']); }, () => { d.cizelge[17] = Object.assign({}, d.cizelge[17], { ders: sec(['Hayali Kulübü', 'Hayali ders']), ek2: 1 }); }, () => { if (x.ad) x.ad += ' 2'; }][Math.floor(r() * 9)](); }
    w.__d = JSON.stringify(d); const o = J(`(() => { const s0 = JSON.parse(window.__ana), r0 = E.compute(s0), s1 = normalize(normDosyaYaz(clone(s0), normDosyaDenetle(JSON.parse(window.__d)))), r1 = E.compute(s1), f = normFarkOzeti(s0, r0, s1, r1); return { a: s0.norm, b: s1.norm, pa: s0.params, pb: s1.params, m: f.sat.join('\\n') + ' ' + f.sonuc, bos: f.bos, fark: Math.abs(r0.ekDers.toplam - r1.ekDers.toplam) >= 0.5 }; })()`);
    const yok = (x) => (x === undefined ? null : x), B = [];      // [alan, özette aranan]
    o.a.cizelge.forEach((c, i) => { const e = o.b.cizelge[i]; [1, 2, 3].forEach((k) => { if (yok(c['ek' + k]) !== yok(e['ek' + k])) B.push([`ek${k} ${i}`, 'Atölye / kulüp dersini okutan']); }); ['okutan1', 'okutan2', 'okutan3', 'okutan3E'].forEach((k) => { if (yok(c[k]) !== yok(e[k])) B.push([k, 'Okutan ataması']); }); if (yok(c.ders) !== yok(e.ders)) B.push(['ders', 'Yedek ders satırı']); });
    o.b.gorevler.forEach((g, i) => { const e = o.a.gorevler[i]; if (!g.ad) return; if (yok(e.ad) !== yok(g.ad)) { B.push(['ad', g.ad]); if (g.atolye === 1) B.push(['atolye', g.ad + ' – işaretlenir']); return; } if ((e.atolye === 1) !== (g.atolye === 1)) B.push(['atolye', `${g.ad} – ${g.atolye === 1 ? 'işaretlenir' : 'kaldırılır'}`]); ['grup', 'olcut'].forEach((k) => { if (yok(e[k]) !== yok(g[k])) B.push([k, 'Tanımı değişen görev']); }); });
    if (JSON.stringify(o.a.gorevler.filter((g) => !g.ad)) !== JSON.stringify(o.b.gorevler.filter((g) => !g.ad))) B.push(['adsız', 'Adı boş görev satırlarındaki']); if (yok(o.pa.kulupGrup) !== yok(o.pb.kulupGrup)) B.push(['grup', 'grup büyüklüğü']); if (JSON.stringify(o.a.native.saat) !== JSON.stringify(o.b.native.saat)) B.push(['native', 'Native']);
    if (o.fark) { gider++; B.push(['gider', 'Ek ders gideri:']); }
    if (!B.length) bosN++; uygulanan += B.length; B.forEach(([a, m]) => { if (o.m.includes(m)) gosterilen++; else { eksik++; ornek = ornek || a + ' / ' + m + ' / ' + o.m; } }); if (o.bos !== !B.length) { eksik++; ornek = ornek || 'boş uyuşmuyor ' + JSON.stringify(B) + o.m; }
  }
  ok(eksik === 0 && uygulanan === gosterilen && uygulanan > 200 && gider > 20 && bosN > 5, `220 rastgele dosya: uygulanan ${uygulanan} = özette gösterilen ${gosterilen}; ek ders gideri değişen ${gider}, farksız ${bosN} ${ornek.slice(0, 400)}`);
  if (fail) { console.log('KALDI:', fail); process.exit(1); }
  console.log('NORM KADRO DOSYASINDA KULÜP EK DERS TESTLERİ GEÇTİ'); process.exit(0);
}, 250);
