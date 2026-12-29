// İşletme Giderleri tablosu (25.12.2026): sütun başlığı ve içinde bulunulan grubun başlığı üstte, Hesap ile Gider kalemi solda sabit; yazdırmada sabitleme yok.
// jsdom yerleşim yapmaz: stil değerleri hesaplanan stilden, grup seçimi elle verilen satır yerlerinden denetlenir. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
const st = (el) => w.getComputedStyle(el), z = (el) => Number(st(el).zIndex) || 0;
const DUZ = {}, KURAL = []; Array.from(w.document.styleSheets).forEach((s) => Array.from(s.cssRules).forEach((r) => { if (r.media) Array.from(r.cssRules).forEach((x) => KURAL.push([r.media.mediaText, x])); else if (r.selectorText) DUZ[r.selectorText] = (DUZ[r.selectorText] || '') + r.cssText; }));
const FG = { gercekDonem: 'Eylül–Kasım', kalemler: [{ kod: '740.03', ad: 'Hayali yemek', gercek: 100, tahmin: 400 }] };
setTimeout(() => {
  const denet = (ad, sutun) => {
    ev(`go('ig')`); const t = w.document.querySelector('#tblig'), b = t.tHead.rows[0].cells, satir = Array.from(t.tBodies[0].rows), sec = satir.filter((r) => r.classList.contains('sec'));
    ok(b.length === sutun && sec.length === 5 && satir.every((r) => Array.from(r.cells).reduce((n, c) => n + c.colSpan, 0) === sutun), `${ad}: ${sutun} sütun, 5 grup; her satır tam genişlikte`);
    ok(Array.from(b).every((c) => st(c).position === 'sticky' && st(c).top === '0px'), `${ad}: sütun başlığı üstte sabit`);
    const sabit = satir.filter((r) => !r.classList.contains('kitapnot'));
    ok(sabit.every((r) => [0, 1].every((i) => st(r.cells[i]).position === 'sticky' && /^(0px|var\(--ic1\)|76px)$/.test(st(r.cells[i]).left) && !/transparent|rgba\(0, 0, 0, 0\)/.test(st(r.cells[i]).backgroundColor))), `${ad}: Hesap ve Gider kalemi bütün satırlarda solda sabit, zemini dolu`);
    ok([0, 1].every((i) => st(b[i]).position === 'sticky' && st(b[i]).left !== 'auto' && st(b[i]).left !== ''), `${ad}: köşe iki yönde de sabit`);
    ok(/^7\d0 /.test(sec[0].cells[1].textContent) && sec[0].cells[1].colSpan === 1, `${ad}: grup adı Gider kalemi sütununda (sağa kaydırınca kalır)`);
    sec[2].classList.add('igSabit'); const g = sec[2].cells, veri = satir.find((r) => r.dataset.ii).cells;
    ok(st(g[2]).position === 'sticky' && /top: calc\(var\(--igb\) \+ var\(--igit\)\)/.test(DUZ['#tblig tr.igSabit td']) && st(sec[1].cells[2]).position !== 'sticky', `${ad}: yalnız işaretli grubun başlığı üstte sabit`);
    ok(z(b[1]) > z(b[3]) && z(b[0]) === z(b[1]) && z(b[3]) > z(g[1]) && z(g[1]) > z(g[2]) && z(g[2]) > z(veri[1]) && z(veri[1]) > z(veri[2]), `${ad}: katman sırası köşe > başlık > grup > sabit sütun > veri`);
    sec[2].classList.remove('igSabit');
  };
  ev('ACT.sample()'); denet('ayrıntılı giriş', 16);
  ev(`S.fatura = { gider: ${JSON.stringify(FG)} }; S.ui.igAyrinti = false; buildAll(); touch()`); denet('fatura verili', 15);

  console.log('grup seçimi (yerler elle verilir)');
  // 0 başlık, 1–2 veri, 3 toplam, 4 başlık, 5 veri, 6 toplam, 7 “TOPLAM GİDER” (gruptan sonra) – her satır 30, grup başlığı 40
  const S0 = [[1, 0, 100, 40], [0, 0, 140, 30], [0, 0, 170, 30], [0, 1, 200, 30], [1, 0, 230, 40], [0, 0, 270, 30], [0, 1, 300, 30], [0, 1, 330, 30]].map(([bas, son, y, h]) => ({ bas: !!bas, son: !!son, y, h }));
  const sec = (ust) => J(`igGrupSec(${JSON.stringify(S0)}, ${ust})`);
  ok(sec(90).i === -1, 'ilk gruptan önce başlık sabitlenmez');
  ok(sec(150).i === 0 && sec(150).it === 0 && sec(190).it === 0, 'birinci grubun satırlarında yalnız onun başlığı');
  ok(sec(210).i === 0 && sec(210).it === -20 && sec(229).it === -39, 'sonraki grup yaklaşınca başlık yukarı itilir (230 − 210 − 40 = −20)');
  ok(sec(230).i === 4 && sec(230).it === 0 && sec(285).i === 4, 'sonraki grup yerine geçer, önceki kalmaz');
  ok(sec(310).i === 4 && sec(310).it === -20 && sec(330).i === -1 && sec(345).i === -1, 'son grubun toplamından sonra (TOPLAM GİDER) grup başlığı kalkar');

  console.log('dar pencere ve yazdırma');
  const kural = (m, s) => KURAL.filter(([x, r]) => x.includes(m) && r.selectorText && r.selectorText.includes(s)).map(([, r]) => r.cssText).join(' ');
  ok(/max-width: 300px/.test(DUZ['#tblig th:nth-child(2), #tblig td:nth-child(2)']) && /white-space: normal/.test(DUZ['#tblig th:nth-child(2), #tblig td:nth-child(2)']), 'Gider kalemi en çok 300 px, uzun ad satır kırar');
  ok(/max-width: 210px/.test(kural('1100px', '#tblig td:nth-child(2)')) && /left: auto/.test(kural('600px', '#tblig td:nth-child(2)')) && /left: var\(--ic1\)/.test(kural('600px', '#tblig tr.sec')), '1100 px altında 210 px; telefonda yalnız Hesap (ve grup adı) sabit');
  const y = kural('print', '#tblig td'); ok(/position: static !important/.test(y) && kural('print', '#tblig td').includes('igSabit') && /max-height: none !important/.test(kural('print', '.igTw')), 'yazdırmada sabitleme ve yükseklik sınırı kapalı');
  const once = ev('JSON.stringify(S)'); ev('igSabitle(); RENDER.ig()'); ok(ev('JSON.stringify(S)') === once, 'sabitleme kayda bir şey yazmaz');
  ev(`S.ui.igGizle = true; RENDER.ig()`); ok(ev(`$('#tblig').classList.contains('gz')`), '“Boş hesapları gizle” çalışır');
  ok(errors.length === 0, 'tarayıcı hatası yok ' + errors.slice(0, 2).join(' | '));
  console.log(fail ? `\n${fail} HATA` : '\nTÜMÜ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 400);
