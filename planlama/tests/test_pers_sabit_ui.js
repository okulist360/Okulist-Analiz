// Personel listesi: sağa kaydırınca S. No ve Ad soyad sütunları solda sabit (istek 09.12.2026).
// Hesap değişmez.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const cs = (el, p) => w.getComputedStyle(el).getPropertyValue(p).trim();
setTimeout(() => {
  ev(`ACT.sample(); go('personel');`);
  const t = q('#tblpers'); ok(!!t, 'personel tablosu var');
  const once = ev('JSON.stringify([R.ozet.topGider, R.ozet.topGelir])');
  const h1 = q('#tblpers thead th:first-child'), h2 = q('#tblpers thead th:nth-child(2)');
  const r1 = q('#tblpers tbody tr td:first-child'), r2 = q('#tblpers tbody tr td:nth-child(2)');
  const tot = q('#tblpers tr.tot td:nth-child(2)');
  ok(h2.textContent === 'Ad soyad' && h1.textContent === '#', 'ilk iki sütun: # (S. No) ve Ad soyad');
  ok([h1, h2, r1, r2, tot].every((e) => cs(e, 'position') === 'sticky'), 'başlık, satır ve toplam satırında iki sütun da sticky');
  ok(cs(r1, 'left') === '0px' || cs(r1, 'left') === '0', 'birinci sütun left 0: ' + cs(r1, 'left'));
  // ikinci sütunun yeri ekranda ölçülür (sbtSabitle → --c2); jsdom yerleşim yapmaz, ölçüler burada verilir ve işlev gerçekten çalıştırılır
  const olc = (g) => {
    w.document.querySelectorAll('#tblpers thead th').forEach((h) => {
      const en = h === h1 || h.parentElement.children[0] === h ? g : 100;
      Object.defineProperty(h, 'offsetWidth', { value: en, configurable: true }); h.getBoundingClientRect = () => ({ width: en, height: 20, left: 0, top: 0, right: en, bottom: 20 });
    });
    t.tHead.getBoundingClientRect = () => ({ width: 1000, height: 40, left: 0, top: 0, right: 1000, bottom: 40 });
    w.__tw = t.closest('.sbt'); ev('sbtSabitle(__tw)');
  };
  const yer = (e) => cs(e, 'left').replace('var(--c2)', cs(t, '--c2'));
  const bitisik = (n) => ['width', 'min-width', 'max-width'].every((p) => cs(r1, p) === n && cs(h1, p) === n) && cs(t, '--c2') === n && [r2, h2, tot].every((e) => yer(e) === n);
  olc(84);
  ok(bitisik('84px'), `ikinci sütunun left değeri birinci sütunun genişliğine eşit: left ${yer(r2)} = genişlik ${cs(r1, 'width')}`);
  ok(cs(t, '--pc1') === '84px', 'varsayılan --pc1 84px');
  ok(+cs(h2, 'z-index') > +cs(r2, 'z-index') && +cs(h2, 'z-index') > 2, `sabit başlık hücresi dikey kaydırmada üstte (z ${cs(h2, 'z-index')} > ${cs(r2, 'z-index')}; başlık satırı 2)`);
  ok(cs(r2, 'background-color') !== '' && cs(r2, 'background-color') !== 'transparent' && cs(r2, 'background-color') !== 'rgba(0, 0, 0, 0)', 'sabit hücre opak: ' + cs(r2, 'background-color'));
  // ekranda gerçek genişlik: birinci sütun 50 px ölçülürse ikinci sütun 50 px'ten başlar
  olc(50); ev('RENDER.personel()'); ev('sbtSabitle(__tw)');
  ok(cs(t, '--pc1') === '50px' && bitisik('50px'), `ölçülen genişlik yazılır; ikinci sütun yine bitişik: left ${yer(r2)} = genişlik ${cs(r1, 'width')}`);
  // satır uyarı renkleri sabit hücrelerde de görünür (!important)
  const tr = r2.parentElement; tr.classList.add('sev-uyari');
  ok(cs(r2, 'background-color') === cs(tr.children[5], 'background-color'), 'sarı uyarı satırında sabit hücre de sarı: ' + cs(r2, 'background-color'));
  tr.classList.remove('sev-uyari');
  ok(ev('JSON.stringify([R.ozet.topGider, R.ozet.topGelir])') === once, 'hesap değişmez');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nPERSONEL SABİT SÜTUN TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
