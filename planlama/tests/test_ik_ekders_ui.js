// İK dosyasının kartı: atölye / kulüp ek ders gideri değişiyorsa saat, tutar ve toplam gider yazar; değişmiyorsa kart önceki metniyle kalır. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const ac = (f) => { const w = new JSDOM(fs.readFileSync(f, 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: new VirtualConsole() }).window; w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {}; return w; };
const w = ac(process.env.SAYFA || path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html')), eski = process.env.ESKI ? ac(process.env.ESKI) : null;      // ESKI: önceki sayfa verilirse kart metni onunla karşılaştırılır
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), q = (s) => w.document.querySelector(s), yazi = (s) => (q(s) ? q(s).textContent.replace(/\s+/g, ' ').trim() : '');
const KULUP = 'Diğer Kulüp ve Atölye Öğretmeni', BR = 'Görsel Sanatlar Öğretmeni', EK = '[7, 8, 13].forEach((i) => [1, 2, 3].forEach((k) => { S.norm.cizelge[i]["ek" + k] = 1; }));';
const USTA = `Object.assign(S.personel.find((p) => !p.ad), { ad: 'Hay.. Usta..', sinif: 'Eğitim personeli', tur: 'Ders Saat Ücretli', ucretliSaat: 500, maasaDahil: 30, dagitim: 'İlkokul', gorev: '${BR}' });`;
const kur = (x, kod) => x.eval(`IK_BEKLEYEN = null; IK_GERI = null; ACT.sample(); S.params.kulupGrup = 10; ${kod}; S = normalize(S); buildAll(); touch(); go('personel')`);
const al = (x, v) => { x.__v = v; x.eval('ikIceriHazirla({ okul: S.meta.okul, butceYili: S.meta.butceYili }, JSON.parse(window.__v))'); return x.document.querySelector('#ikIceriKart').textContent.replace(/\s+/g, ' '); };
const veri = (ik, t) => JSON.stringify({ personel: ik, taban: Object.fromEntries(t.map((p) => [p.id, p])) }), kisiler = () => J('S.personel').filter((p) => p.ad), kopya = (l) => JSON.parse(JSON.stringify(l)), F = (v, t) => ev(`F(${v}, '${t || 'int'}')`);
setTimeout(() => {
  kur(w, `${EK} S.params.ekDersMahsup = 'dus'; ${USTA}`);
  const t = kisiler(), ik = kopya(t), a = J('[R.ekDers.saat, R.ekDers.atolye, R.ozet.topGider]'), s0 = ev('JSON.stringify([S, R])'); ik.find((p) => p.ad === 'Hay.. Usta..').gorev = KULUP; al(w, veri(ik, t));
  ok(ev('JSON.stringify([S, R])') === s0, 'kart çizilince canlı çalışma değişmez');
  const e = yazi('#ikEkDers'), g = yazi('#ikToplamGider'); ev("ACT['ik-uygula']()"); const b = J('[R.ekDers.saat, R.ekDers.atolye, R.ozet.topGider]');
  ok(a[0] === 160 && b[0] === 130 && e === `Ek ders gideri: atölye / kulüp 160 → 130 saat, ${F(a[1])} → ${F(b[1])} TL.`, 'ek ders satırı: ' + e);
  ok(b[2] < a[2] && g === `Toplam gider (yıllık): ${F(a[2])} → ${F(b[2])} TL; fark −${F(a[2] - b[2])} TL.`, 'toplam gider uygulamadan sonraki tutar: ' + g);
  ok(!/\+0 TL/.test(yazi('#ikGeriMsg')) && yazi('#ikGeriMsg').includes('ek ders gideri: atölye / kulüp 160 → 130 saat'), 'alındıktan sonraki not da yazar: ' + yazi('#ikGeriMsg').slice(0, 330));
  // kart açıkken yalnız ek ders tutarı değişirse kart bayattır: önce yenilenir, sonra uygulanır
  kur(w, `${EK} S.params.ekDersMahsup = 'dus'; ${USTA}`); al(w, veri(ik, t)); const e1 = yazi('#ikEkDers'); ev("S.params.atolyeKatsayi = E.N(S.params.atolyeKatsayi) === 3 ? 2 : 3; R = E.compute(S)"); ev("ACT['ik-uygula']()");
  ok(!!q('#ikIceriKart') && !!q('#ikYenilendi') && yazi('#ikEkDers') !== e1 && kisiler().find((p) => p.ad === 'Hay.. Usta..').gorev === BR, 'bayat ek ders satırı uygulanmaz, kart yenilenir'); ev("ACT['ik-uygula']()"); ok(!q('#ikIceriKart') && kisiler().find((p) => p.ad === 'Hay.. Usta..').gorev === KULUP, 'ikinci basışta uygulanır');
  // rastgele turlar: ek ders gideri değişti ⇔ kart yazdı; tutarlar uygulanınca çıkan tutarlardır; değişmediyse ek satır ve etiket yok
  // (sayfa çizilmeden: kart ikBekleyenHtml'den okunur)
  [w, eski].forEach((x) => x && x.eval('persYenidenCiz = buildAll = go = () => {}; touch = () => recalc()'));
  const kart = (x, v) => { al2(x, v); const k = x.document.createElement('div'); k.innerHTML = x.eval('ikBekleyenHtml()'); return k; }, al2 = (x, v) => { x.__v = v; x.eval('ikIceriHazirla({ okul: S.meta.okul, butceYili: S.meta.butceYili }, JSON.parse(window.__v))'); }, duz = (k) => (k ? k.textContent.replace(/\s+/g, ' ').trim() : '');
  let toh = 7, kotu = [], deg = 0, ayni = 0, esk = 0; const r = () => (toh = (toh * 1103515245 + 12345) % 2147483648) / 2147483648, sec = (...l) => l[Math.floor(r() * l.length)];
  for (let n = 0; n < 220; n++) {
    const mod = n % 4;       // 0–1 mahsup açık, 2 ek ders açık mahsup kapalı, 3 ek ders yok
    kur(w, `${mod < 3 ? EK : ''} S.params.ekDersMahsup = ${mod < 2 ? "'dus'" : 'null'}; ${USTA}`); const tb = kisiler(), y = kopya(tb);
    for (let m = 0; m < 1 + Math.floor(r() * 3); m++) { const p = r() < 0.6 ? y.find((x) => x.ad === 'Hay.. Usta..') || y[0] : sec(...y); [() => { p.gorev = sec(KULUP, BR); }, () => { p.maasaDahil = Math.floor(r() * 40); }, () => { p.mevcutNet = 40000 + Math.floor(r() * 40000); }, () => { p.dagitim = sec('İlkokul', 'Ortaokul'); }, () => { if (y.length > 3) y.splice(y.indexOf(p), 1); }, () => { p.ekDers = sec(0, 5); }][Math.floor(r() * 6)](); }
    const v = veri(y, tb), o0 = J('[R.ekDers.saat, R.ekDers.atolye, R.ozet.topGider]'), k1 = kart(w, v), metin = duz(k1), e2 = duz(k1.querySelector('#ikEkDers')), g2 = duz(k1.querySelector('#ikToplamGider')), pm = duz(k1.querySelector('#ikIceriToplam')); ev("ACT['ik-uygula']()"); const o1 = J('[R.ekDers.saat, R.ekDers.atolye, R.ozet.topGider]');
    const d = Math.abs(o0[0] - o1[0]) >= 0.005 || Math.abs(o0[1] - o1[1]) >= 0.5;
    if (d) { deg++; if (!e2.includes(`${F(o0[1])} → ${F(o1[1])} TL`) || !g2.includes(`${F(o0[2])} → ${F(o1[2])} TL`) || /\+0 TL/.test(pm + g2)) kotu.push([n, o0, o1, e2, g2, pm]); }
    else { ayni++; if (e2 || g2 || /hariç/.test(pm)) kotu.push([n, 'boşuna', e2, g2]); }
    if (eski && mod === 3) { kur(eski, USTA); esk++; const m2 = duz(kart(eski, v)); if (m2 !== metin) kotu.push([n, 'eski kart farklı', metin.slice(-500), m2.slice(-500)]); }
  }
  ok(!kotu.length && deg > 40 && ayni > 40, `220 rastgele tur: ek ders gideri ${deg} turda değişti, ${ayni} turda aynı; kartın yazmadığı ya da yanlış yazdığı ${kotu.length}${eski ? `; ek ders yokken önceki sayfayla aynı metin ${esk} tur` : ''} ` + JSON.stringify(kotu.slice(0, 2)));
  if (fail) { console.log('KALDI:', fail); process.exit(1); }
  console.log('İK KARTINDA EK DERS GİDERİ TESTLERİ GEÇTİ'); process.exit(0);
}, 250);
