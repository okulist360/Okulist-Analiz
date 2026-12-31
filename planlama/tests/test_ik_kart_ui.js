// İK dosyasının içeri alma kartı: uygulanan her fark kartta satırdır, uygulanmayan hiçbir şey satır değildir; oran, tutar, alan adı ve otomatik fiyat yazısı. Adlar HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window; w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), q = (s) => w.document.querySelector(s), yazi = (s) => (q(s) ? q(s).textContent.replace(/\s+/g, ' ') : '');
const kisi = (id, ad, ek) => Object.assign(J('clone(DEFAULTS.personel[0])'), { id, ad, tur: 'Kadrolu', sinif: 'Eğitim personeli', gorev: 'Sınıf Öğretmeni', mevcutNet: 50000 }, ek);
const kur = (l) => { w.__p = JSON.stringify(l); ev(`(() => { const s = clone(DEFAULTS); JSON.parse(window.__p).forEach((p, i) => { s.personel[i] = p; }); s.personel.length = 12; s.params.gorevDisi = [{ id: 'g1', ad: 'Hayali görev', katsayi: 2 }]; loadObj(s); JSON.parse(window.__p).forEach((p, i) => { S.personel[i] = p; }); touch(); go('personel'); })()`); };
const al = (personel, taban) => { w.__v = JSON.stringify({ personel, taban: Object.fromEntries(taban.map((p) => [p.id, p])) }); ev('ikIceriHazirla({ okul: S.meta.okul, butceYili: S.meta.butceYili, tarih: "2026-12-29" }, JSON.parse(window.__v))'); };
const uygula = () => ev(`ACT['ik-uygula']()`), P = (ad) => J('S.personel').filter((p) => p.ad === ad);
const sec = (k, v) => { const e = Array.from(w.document.querySelectorAll('[data-ikc]')).find((x) => x.dataset.ikc === k && x.value === v); if (!e) return false; e.checked = true; e.dispatchEvent(new w.Event('change', { bubbles: true })); return true; };
setTimeout(() => {
  // kartta satır, uygulama yolunun gördüğü ham farktır: yuvarlanınca aynı görünen değer de yazar; oran yüzde, tutar kuruşuyla
  const kart = () => yazi('#ikIceriKart'), kapali = () => q('[data-act="ik-uygula"]').disabled, m0 = (ek) => kisi('m1', 'Hayali Dokuz', Object.assign({ calismaOran: 0.33, ekDers: 4.001, ozelEkDers: 100, digerEk: 100, kira: 9000, odenekOran: 0.5 }, ek));
  const tekli = (ana, ik, taban) => { ev('IK_BEKLEYEN = null'); kur([ana]); al([ik], [taban || ana]); };
  for (const [ana, ik, bek, taban] of [[{}, { calismaOran: 0.333 }, 'çalışma oranı: %33 → %33,3'], [{ calismaOran: 0.5 }, { calismaOran: 0.504 }, 'çalışma oranı: %50 → %50,4'], [{}, { ekDers: 4.004 }, 'ek ders: 4,001 → 4,004'],
    [{}, { calismaOran: 0.333 }, 'çalışma oranı: %33 → %33,3', { calismaOran: 0.3 }], [{}, { digerEk: 100.4 }, 'diğer ek ödeme: 100 → 100,40'], [{}, { kira: 9000.004 }, 'kira: 9.000,000 → 9.000,004'.replace(',000', '')], [{}, { odenekOran: 0.75 }, 'hazırlık ödeneği oranı: %50 → %75'], [{}, { netOnay: 60000 }, 'net onayı: boş → 60.000']]) {
    tekli(m0(ana), m0(Object.assign({}, ana, ik)), taban && m0(taban)); const v = Object.keys(ik)[0];
    ok(kart().includes('Hayali Dokuz – ' + bek) && !kapali() && !!q('#ikEzilecek') === !!taban && !kart().includes('netOnay'), `${v} ${m0(ana)[v]} → ${ik[v]}: kart “${bek}” yazar: ` + yazi('#ikDegisenAlan') + yazi('#ikEzilecek'));
    uygula(); ok(J('S.personel[0]')[v] === ik[v], 'uygulanan değer İK’nınkidir');
  }
  tekli(m0({ netOnay: 50000 }), m0({ netOnay: 60000 }), m0({ netOnay: 40000 })); ok(/net onayı: 50\.000 → 60\.000/.test(yazi('#ikEzilecek')), 'iki tarafın onayı okunur adıyla yazar: ' + yazi('#ikEzilecek')); uygula(); ok(/net onayı/.test(yazi('#ikEzilen')) && !/netOnay/.test(yazi('#v-personel')), 'alınca kalan listede de iç ad yok: ' + yazi('#ikEzilen').slice(-60)); ev("ACT['ik-ezilen-tamam']()");
  tekli(m0({}), m0({ mevcutNet: 50000.4 })); ok(kart().includes('Hayali Dokuz: mevcut net 50.000 → 50.000,40 TL') && !kapali(), 'kuruş farkı yazar: ' + kart().slice(200, 420));
  tekli(m0({ pay: [33.33, 33.33, 33.34] }), m0({ pay: [33.331, 33.329, 33.34] })); ok(yazi('#ikOranDegisen').includes('%33,33 / %33,33 / %33,34 → %33,331 / %33,329 / %33,34'), 'dağıtım oranının küçük farkı yazar: ' + yazi('#ikOranDegisen'));
  tekli(m0({ ekDers: 5 }), m0({ ekDers: 4.6 }), m0({ ekDers: 4 })); ok(yazi('#ikCakisma').includes('54,6'), 'çakışma tablosu saati yuvarlamaz: ' + yazi('#ikCakisma').slice(0, 120));
  // tek fark çakışmaysa ve ana çalışma seçilirse kart “aynı” demez
  sec('m1|ekDers', 'ana'); ok(!!q('#ikCakisma') && kapali() && /Uygulanacak değişiklik yok; ders saati çakışmasında ana çalışmadaki değer kalır\./.test(kart()) && !/çalışmadakiyle aynı|değişecek bir şey yok/.test(kart()), 'çakışmada ana çalışma seçildi: ' + kart().slice(150, 330));
  for (const ad of ['Hayali Dokuz ', ' Hayali Dokuz', 'Hayali  Dokuz']) { tekli(m0({}), Object.assign(m0({}), { ad })); ok(kart().includes('Hayali Dokuz – ad soyad: boşluk farkı') && !kapali(), `adda yalnız boşluk farkı (“${ad}”) yazar`); uygula(); ok(J('S.personel[0].ad') === ad, 'ad dosyadaki gibi yazılır'); }
  tekli(kisi('m1', 'Hayali Dokuz'), kisi('m1', 'Hayali Dokuz', { kiraAy: null })); ok(kapali() ? /değişecek bir şey yok/.test(kart()) : /Kişi, bilgi ve tutar değişmiyor/.test(kart()), 'yalnız boş kutu kaydı farklıysa düğmeyle kart çelişmez');
  // rastgele küçük adımlar: ana çalışma → uygulanan ham fark = kart satırı, iki yönde
  let tohum = 20261230; const r = () => { tohum = (tohum * 1103515245 + 12345) % 2147483648; return tohum / 2147483648; }, SAYILAR = ['maasaDahil', 'ekDers', 'nobet', 'takviyeSaat', 'mevcutNet', 'ucretliSaat', 'yeniNetOverride', 'sonrakiNetOverride', 'ozelEkDers', 'digerEk', 'kira', 'odenekTutar', 'calismaOran', 'odenekOran', 'netOnay'];
  const ORAN = ['calismaOran', 'odenekOran'], ALANAD = Object.assign(J('IK_ALAN_AD'), J('IK_DERS_AD'), { netOnay: 'net onayı' }), kotu = []; let satirSayi = 0;
  ev('IK_BEKLEYEN = null'); kur([0, 1, 2].map((i) => kisi('r' + i, 'Hayali R' + i)));
  for (let n = 0; n < 80; n++) {
    const tb = [0, 1, 2].map((i) => kisi('r' + i, 'Hayali R' + i, Object.fromEntries(SAYILAR.map((k) => [k, ORAN.includes(k) ? Math.round(r() * 900) / 1000 + 0.05 : 10 + Math.round(r() * 4000) / 100])))), oyna = (p, m) => { const c = Object.assign({}, p); for (let j = 0; j < m; j++) { const k = SAYILAR[Math.floor(r() * SAYILAR.length)], ad = 0.001 + Math.round(r() * 499) / 1000; c[k] = Number((c[k] + (ORAN.includes(k) ? ad / 100 : ad)).toFixed(6)); } return c; };
    const ana = tb.map((p) => (r() < 0.4 ? oyna(p, 1) : p)), ik = tb.map((p) => (r() < 0.8 ? oyna(p, 1 + Math.floor(r() * 2)) : p));
    w.__p = JSON.stringify(ana); w.__v = JSON.stringify({ personel: ik, taban: Object.fromEntries(tb.map((p) => [p.id, p])) });
    ev('JSON.parse(window.__p).forEach((p, i) => { S.personel[i] = p; }); R = E.compute(S); IK_BEKLEYEN = { o: { okul: S.meta.okul, butceYili: S.meta.butceYili }, uy: [], secim: {}, f: ikFark(JSON.parse(window.__v), {}) }'); const kutu = w.document.createElement('div'); kutu.innerHTML = ev('ikBekleyenHtml()');
    const A0 = J('S.personel'), li = Array.from(kutu.querySelectorAll('#ikDegisenAlan li, #ikEzilecek li, #ikIceriKart .grid2 li')).map((x) => x.textContent), ck = J('IK_BEKLEYEN.f.cak'), kap = kutu.querySelector('[data-act="ik-uygula"]').disabled, A1 = J('IK_BEKLEYEN.f.yeni.personel'); let bek = 0;
    A0.forEach((p, i) => SAYILAR.forEach((k) => { if (!p.ad || p[k] === A1[i][k]) return; bek++; const s = li.find((x) => x.startsWith(k === 'mevcutNet' ? `${p.ad}: mevcut net ` : `${p.ad} – ${ALANAD[k]}: `)), c = ck.some((x) => x.id === p.id && x.alan === k), m = s && s.match(/: (?:mevcut net )?(.*) → (.*?)(?: TL)?$/); if (!c && !(m && m[1] !== m[2] && (m[1][0] === '%') === ORAN.includes(k))) kotu.push([n, p.ad, k, p[k], A1[i][k], s]); }));
    const yazan = li.filter((x) => / → /.test(x)).length + ck.length; satirSayi += yazan; if (yazan !== bek || kap !== (bek === 0)) kotu.push([n, 'satır', yazan, 'fark', bek, 'kapalı', kap, li]);
  }
  ok(!kotu.length && satirSayi > 100, `80 küçük adımlı tur: uygulanan her fark satır, her satır uygulanan fark (${satirSayi} satır): ` + JSON.stringify(kotu.slice(0, 3)));
  // kartta iç alan adı görünmez: personelin sayfada yazılan bütün alanlarının okunur adı vardır
  const kod = Array.from(w.document.scripts).map((x) => x.textContent).join('\n'), tablo = kod.slice(kod.indexOf('<tr data-rc="pers.${i}.sev">')).slice(0, 7000), alanSet = new Set(Object.keys(J('DEFAULTS.personel[0]')));
  [/personel\.\$\{i\}\.([a-zA-Z]+)/g, /S\.personel\[\w+\]\.([a-zA-Z]+) = /g, /\b(?:I|Sx)\('([a-zA-Z]+)(?:\.\d)?', (?:'(?:num|pct|txt|text)'|\[|AY|E\.)/g].forEach((re, j) => { for (const x of (j === 2 ? tablo : kod).matchAll(re)) alanSet.add(x[1]); }); ['id', 'belge', 'gorevSaat'].forEach((k) => alanSet.delete(k));
  const adsiz = [...alanSet].filter((k) => !ALANAD[k] || ev(`typeof ikAlanAd === 'function' && ikAlanAd('${k}')`) !== ALANAD[k]); ok(alanSet.size >= 27 && !adsiz.length, `${alanSet.size} personel alanının hepsinin okunur adı var; adsız: ${adsiz}`);
  // yazılıp silinen kutu (boş → boş kaydı): “Ana çalışma” seçilince düğme açıksa kart neyin yazılacağını söyler
  const eksiz = (p) => { const x = Object.assign({}, p); delete x.kira; return x; }, sz = kisi('m1', 'Hayali Dokuz', { ekDers: 4 });
  ev('IK_BEKLEYEN = null'); kur([Object.assign(eksiz(sz), { ekDers: 6 })]); ev('delete S.personel[0].kira; recalc()'); al([Object.assign({}, sz, { ekDers: 5, kira: null })], [eksiz(sz)]); sec('m1|ekDers', 'ana');
  ok(!kapali() && /yalnız boş kutuların kaydını yeniler \(Hayali Dokuz – kira: boş → boş\)/.test(kart()), 'çakışmada ana çalışma + silinmiş kira: ' + kart().slice(150, 420)); uygula(); ok(P('Hayali Dokuz')[0].ekDers === 6 && 'kira' in P('Hayali Dokuz')[0] && P('Hayali Dokuz')[0].kira === null, 'yalnız boş kutu kaydı eklenir');
  // Fiyat satırı: kartın yazdığı eski / sonraki = alınmadan önce ve alındıktan sonra Fiyatlar sayfasında okunan yazı; sayfada değişmeyen fiyat yazılmaz
  const ornek = (ek) => { ev(`IK_BEKLEYEN = null; ACT.sample(); S.params.fiyatKurali = 'paket'; ${ek || ''} touch(); go('personel')`); return J('S.personel.filter((p) => p.ad)'); };
  const KAL = ['Eğitim', 'Etüt', 'Takviye ders', 'Yemek', 'Kitap-kırtasiye (ilan)', 'Kitap uygulama fiyatı'], TOP = 'Eğitim + Etüt + Yemek';
  const ekran = () => { ev("$('#v-fiyat').innerHTML = viewFiyat(); RENDER.fiyat()"); const o = {}; Array.from(w.document.querySelectorAll('#tblFiyat tbody tr')).forEach((tr) => { const ad = tr.cells[0].textContent; o[TOP + '|' + ad] = tr.querySelector('[data-fp]').textContent.trim(); Array.from(tr.querySelectorAll('input')).forEach((e, k) => { o[KAL[k] + '|' + ad] = e.value || e.placeholder || '—'; }); }); return o; };
  const kartFiyat = (kok) => { const o = {}, e = kok.querySelector('#ikFiyat'); if (!e) return null; const siniflar = J('S.ogr.map((x) => x.ad)');
    e.querySelectorAll('li').forEach((l) => { const b = Array.from(l.querySelectorAll('b')), ad = b[0].textContent.replace(/:$/, ''); b.slice(1).forEach((x) => { const t = x.textContent, m = t.match(/^(—|[\d.]+)(?: TL)? → (—|[\d.]+)(?: TL)?$/), kim = x.nextSibling.textContent.match(/\((.*)\)/)[1]; if (!m || !/ TL/.test(t)) { o['okunamadı|' + t] = ['', '']; return; } (kim === 'bütün sınıflar' ? siniflar : kim.split(', ')).forEach((c) => { o[ad + '|' + c] = [m[1], m[2]]; }); }); }); return o; };
  const CANLI = "JSON.stringify([S, R], (k, v) => (k === 'fiyatNot' ? 0 : v)) + JSON.stringify(Object.entries(localStorage)) + JSON.stringify(SINIR)";
  const olc = (ik, taban) => { const a = ekran(), c0 = ev(CANLI); al(ik, taban); const canli = ev(CANLI) === c0, k = kartFiyat(w.document), yz = yazi('#ikFiyat'); uygula(); const b = ekran(), s = { canli, yz, n: 0, sessiz: [], bosuna: [], yanlis: [], cizgi: 0 };
    Object.keys(a).forEach((x) => { const y = k && k[x]; if (a[x] !== b[x]) { s.n++; if (a[x] === '—' || b[x] === '—') s.cizgi++; if (!y) s.sessiz.push([x, a[x], b[x]]); else if (y[0] !== a[x] || y[1] !== b[x]) s.yanlis.push([x, y, a[x], b[x]]); } else if (y) s.bosuna.push([x, y]); }); if (k) Object.keys(k).forEach((x) => { if (!(x in a)) s.yanlis.push(x); }); if (k && !s.n) s.bosuna.push('satır var'); s.ok = canli && !s.sessiz.length && !s.bosuna.length && !s.yanlis.length; return s; };
  const oz = (s) => JSON.stringify([s.n, s.cizgi, s.canli, s.sessiz.slice(0, 2), s.bosuna.slice(0, 2), s.yanlis.slice(0, 2)]);
  const gorevDegis = (l) => { const t = l.findIndex((p) => p.gorev === 'Türkçe Öğretmeni'); return l.map((p, i) => (i === t ? Object.assign({}, p, { gorev: 'Fen Bilimleri Öğretmeni' }) : p)); };
  for (const [ad, ek] of [['alt sınırlı', ''], ['paket elle yazılı', "S.params.paketElle = { A: 300000, IO: 700000 };"], ['karar fiyatları yazılı', 'S.ucret.karar = S.ucret.karar.map(() => [200000, 30000, null, 60000, null]);']]) {
    const l = ornek(ek), o0 = ev('R.paket.g.IO.otomatik'), s = olc(gorevDegis(l), l), o1 = ev('R.paket.g.IO.otomatik');
    ok(s.ok && s.n === 0 && !s.yz && (o0 !== o1 || ad !== 'alt sınırlı'), `${ad}: otomatik hesap ${o0} → ${o1}, sayfadaki fiyat aynı; kartta fiyat satırı yok ${oz(s)} ${s.yz}`);
  }
  const DUSUK = 'S.ucret.ilan = S.ucret.ilan.map((u) => [u[0], 0, 0, 0, 0]);';      // geçen yıl yemeği yazılmamış: paket alt sınıra dayanmaz
  { const l = ornek(DUSUK), s = olc(gorevDegis(l), l); ok(s.ok && s.n > 0 && s.yz.includes(TOP + ': '), `alt sınır yokken sayfadaki fiyat değişir, kart yazar ${oz(s)} ${s.yz.slice(0, 200)}`); }
  const EKYOK = "S.params.ekUcret = null; S.norm.gorevler.forEach((g) => { if (g.kapatma === 'Ek ders') g.kapatma = 'Yeni kadro'; }); S.personel.forEach((p) => { p.ekDers = 0; p.nobet = 0; p.takviyeSaat = 0; });";
  for (const kural of ['paket', 'kademe']) for (const yon of [0, 1]) {
    const l = ornek(`S.params.fiyatKurali = '${kural}'; ${DUSUK} ${EKYOK}${yon ? 'S.personel[0].ekDers = 8;' : ''}`), s = olc(l.map((p, i) => (i ? p : Object.assign({}, p, { ekDers: yon ? 0 : 8 }))), l);
    ok(s.ok && s.cizgi > 0 && (yon ? /— → [\d.]+ TL/ : /[\d.]+ TL → —/).test(s.yz), `${kural}: ek ders ücreti silinmiş, İK ek dersi ${yon ? 'kaldırır (— → tutar)' : 'yazar (tutar → —)'} ${oz(s)} ${s.yz.slice(0, 170)}`);
  }
  // Kart açıkken ana çalışma değişirse: kart yenilenir; görülmeyen hâl uygulanmaz, ikinci basışta kartın gösterdiği uygulanır
  const YENI = /^Çalışma, dosya alındıktan sonra değişti; kart yenilendi\. Yeniden bakıp “Onayla ve personeli al” düğmesine basın\.$/, alT = (l, ik) => { al(ik, l); return kart(); };
  const yazKutu = (yol, v) => { const e = q(`[data-path="${yol}"]`); e.value = v; ['input', 'change', 'blur'].forEach((t) => e.dispatchEvent(new w.Event(t, { bubbles: true }))); };
  const net = (l, v) => l.map((p, i) => (i === 1 ? Object.assign({}, p, { mevcutNet: v }) : p)), kaldi = () => !!ev('IK_BEKLEYEN') && !!q('#ikIceriKart');
  {
    const PAKET = 'S.params.paketElle = { A: 700000, IO: 700000 }', ACIK = "JSON.stringify([S, R], (k, v) => (k === 'fiyatNot' ? 0 : v)) + JSON.stringify(Object.entries(localStorage)) + JSON.stringify(SINIR)";
    let l = ornek(DUSUK); alT(l, net(l, 250000)); ok(!!q('#ikFiyat'), 'paket kendiliğinden hesaplanırken fiyat satırı var: ' + yazi('#ikFiyat').slice(0, 130));
    ev(`go('ucret'); ${PAKET}; touch(); go('personel')`); ok(kaldi() && !yazi('#ikFiyat').includes(TOP) && !q('#ikYenilendi'), '(a) paket elle yazılıp Personel’e dönülünce kartta eski paket satırı kalmaz: ' + yazi('#ikFiyat').slice(0, 130));
    const a = ekran(), g = kartFiyat(w.document) || {}; uygula(); const b = ekran(), fk = Object.fromEntries(Object.keys(a).filter((x) => a[x] !== b[x]).map((x) => [x, [a[x], b[x]]])), sirali = (o) => JSON.stringify(Object.entries(o).sort()); ok(!kaldi() && J('S.personel[1].mevcutNet') === 250000 && sirali(g) === sirali(fk), '(a) yenilenmiş kart tek basışta uygulanır, sayfada değişen fiyatlar kartın yazdıklarıdır: ' + sirali(fk).slice(0, 160));
    l = ornek(DUSUK); alT(l, net(l, 250000)); ev(`${PAKET}; recalc()`); const c0 = ev(ACIK); uygula();
    ok(kaldi() && ev(ACIK) === c0 && !ev('IK_GERI && IK_GERI.s === S') && J('S.personel[1].mevcutNet') === l[1].mevcutNet && YENI.test(yazi('#ikYenilendi')) && !yazi('#ikFiyat').includes(TOP), '(a) eski kartta uygulanmaz, çalışma ve kayıt aynı kalır, kart yenilenir: ' + yazi('#ikYenilendi'));
    uygula(); ok(!kaldi() && J('S.personel[1].mevcutNet') === 250000, 'ikinci basışta uygulanır');
    // (b) aynı kişinin neti ana çalışmada da değişir
    l = ornek(DUSUK); alT(l, net(l, 250000)); ok(!q('#ikEzilecek'), 'başta iki tarafta değişen değer yok'); yazKutu('personel.1.mevcutNet', '111000');
    ok(/111\.000 → 250\.000/.test(yazi('#ikEzilecek')) && kart().includes(l[1].ad + ': mevcut net 111.000 → 250.000 TL') && !q('#ikYenilendi'), '(b) Personel sayfasında yazınca kart günceldir ve iki tarafta değişeni söyler: ' + yazi('#ikEzilecek'));
    uygula(); ok(!kaldi() && J('S.personel[1].mevcutNet') === 250000 && /111\.000 → 250\.000/.test(yazi('#ikEzilen')), '(b) gösterileni tek basışta uygular'); ev("ACT['ik-ezilen-tamam']()");
    l = ornek(DUSUK); alT(l, net(l, 250000)); ev('S.personel[1].mevcutNet = 111000; recalc()'); uygula();
    ok(kaldi() && J('S.personel[1].mevcutNet') === 111000 && YENI.test(yazi('#ikYenilendi')) && /111\.000 → 250\.000/.test(yazi('#ikEzilecek')), '(b) eski kartta 111.000’in üstüne yazılmaz: ' + yazi('#ikEzilecek'));
    uygula(); ok(!kaldi() && J('S.personel[1].mevcutNet') === 250000, '(b) ikinci basışta uygulanır'); ev("ACT['ik-ezilen-tamam']()");
    // ana çalışma İK'nın yazdığı değere gelirse uygulanacak bir şey kalmaz
    l = ornek(DUSUK); alT(l, net(l, 250000)); ev('S.personel[1].mevcutNet = 250000; recalc()'); uygula(); ok(kaldi() && kapali() && yazi('#ikYenilendi') === 'Çalışma, dosya alındıktan sonra değişti; kart yenilendi.', 'yenilenen kartta iş kalmadıysa düğme kapalıdır, basılması istenmez: ' + yazi('#ikYenilendi'));
    // çalışma değişmediyse ya da kartı etkilemiyorsa tek basış yeter; kartı yeniden çizmek çalışmayı değiştirmez
    l = ornek(DUSUK); alT(l, net(l, 250000)); const k0 = kart(), c1 = ev(ACIK); ev("persYenidenCiz(); go('ucret'); go('personel')"); ok(kart() === k0 && ev(ACIK) === c1, 'değişmeyen çalışmada kart ve çalışma aynı kalır'); ev("S.meta.hayaliNot = 'x'; recalc()"); uygula(); ok(!kaldi() && J('S.personel[1].mevcutNet') === 250000, 'kartı etkilemeyen değişiklikte ikinci onay istenmez');
    // başka kurumun çalışması açılırsa uyarı da yenilenir; vazgeçince kart kalkar
    l = ornek(DUSUK); alT(l, net(l, 250000)); ok(!/başka bir kurumun/.test(kart()), 'aynı kurumda uyarı yok'); ev("S.meta.okul = 'Hayali Başka Okul'; touch()"); ok(/Dosya başka bir kurumun/.test(kart()), 'kurum değişince kart uyarır'); ev("ACT['ik-vazgec']()"); ok(!kaldi() && J('S.personel[1].mevcutNet') === l[1].mevcutNet, 'vazgeçince hiçbir şey uygulanmaz');
  }
  // rastgele turlar: üç kural, elle fiyatlı / fiyatsız, alt sınırlı / sınırsız, hesaplanamayan ücretli
  ev('window.__asil = [buildAll, updateAll, go, persYenidenCiz, saveSoon]; updateAll = () => {}; go = () => {}; buildAll = () => {}; persYenidenCiz = () => { let e = document.getElementById("ikIceriKart"); if (e) e.remove(); if (IK_BEKLEYEN) { e = document.createElement("div"); e.innerHTML = ikBekleyenHtml(); document.body.appendChild(e.firstElementChild); } }; saveSoon = () => {}');
  const GOR = J('SAMPLE.norm.gorevler.filter((g) => g.ad).map((g) => g.ad)'), DAG = J('E.DAG_LIST'), se = (...a) => a[Math.floor(r() * a.length)];
  for (const kural of ['paket', 'kademe', 'mebbis']) {
    let deg = 0, ayni = 0, cizgi = 0; const kotuF = [];
    for (let n = 0; n < 48; n++) {
      const ek = [`S.params.fiyatKurali = '${kural}'`]; if (r() < 0.55) ek.push(DUSUK); if (kural === 'mebbis' && r() < 0.6) ek.push('S.ucret.ilan = S.ucret.ilan.map((u, i) => (i % 2 ? u : [0, 0, 0, 0, 0]))'); if (r() < 0.2 || n % 8 === 0) ek.push(EKYOK); if (kural === 'mebbis' && n % 8 === 0) ek.push('S.ucret.ilan = S.ucret.ilan.map(() => [0, 0, 0, 0, 0])'); if (r() < 0.3) ek.push(`S.params.etutKurali = '${se('doldur', 'ortak')}'`); if (r() < 0.25) ek.push('S.params.ortaokulAyri = 1'); if (r() < 0.3) ek.push('S.params.yuvarlama = ' + se(1, 10, 100)); if (r() < 0.2) ek.push('S.params.yemekArtisYok = 1'); if (r() < 0.2) ek.push('S.ogr[4].takviyeAlan = 20');
      if (r() < 0.25) ek.push(se("S.params.paketElle = { A: 300000, IO: 500000, I: 500000, O: 500000 }", 'S.ucret.karar[3] = [150000, 20000, null, 60000, null]', 'S.ucret.karar = S.ucret.karar.map(() => [200000, null, null, null, 9000])', 'S.ucret.kitapUyg = S.ogr.map(() => 5000)')); if (r() < 0.1) ek.push('S.ogr[7].yen = [0, 0, 0, 0, 0]; S.ogr[7].yeni = [0, 0, 0, 0, 0]');
      ev(`IK_BEKLEYEN = null; persYenidenCiz(); S = normalize(clone(SAMPLE)); ${ek.join('; ')}; S = normalize(S); recalc()`); const l = J('S.personel.filter((p) => p.ad)'), ik = J('S.personel.filter((p) => p.ad)');
      if (n % 8 === 0) ik[0].ekDers = 8; for (let m = 0; m < 1 + Math.floor(r() * 4); m++) { const p = ik[Math.floor(r() * ik.length)], t = se('gorev', 'gorev', 'maas', 'maas', 'ek', 'dag', 'yeni', 'sil', 'eksi'); if (t === 'gorev') p.gorev = se(...GOR); else if (t === 'maas') p.mevcutNet = Math.round((p.mevcutNet || 50000) * (0.7 + r() * 0.9)); else if (t === 'ek') p.ekDers = se(0, 6, 25); else if (t === 'dag') p.dagitim = se(...DAG); else if (t === 'yeni') ik.push(Object.assign({}, p, { id: 'yeni' + n + m, ad: 'Hayali Ek ' + m })); else if (t === 'sil') ik.splice(ik.indexOf(p), 1); else if (r() < 0.3) p.mevcutNet = -5; }
      const s = olc(ik, l); if (s.n) deg++; else ayni++; if (s.cizgi) cizgi++; if (!s.ok) kotuF.push([n, oz(s)]);
    }
    ok(!kotuF.length && deg > 5 && ayni > 0 && cizgi > 0, `${kural}: 48 tur, sayfadaki fiyat ${deg} turda değişti (${cizgi} turda “—”), ${ayni} turda aynı; sessiz, boşuna ya da yanlış yazan tur ${kotuF.length} ${JSON.stringify(kotuF.slice(0, 3))}`);
  }
  ev("IK_BEKLEYEN = null");
  ok(!hata.length, 'sayfa hatası yok ' + hata.slice(0, 2).join(' '));
  console.log(fail ? `İK KARTI TESTİ: ${fail} HATA` : 'İK KARTI TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 100);
