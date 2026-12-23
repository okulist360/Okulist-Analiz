// V.1.1.7 – B1: aynı çalışma iki sekmede: başka sekme yazdıysa üstüne yazılmaz, kullanıcıya sorulur; tek sekmede davranış aynı.
// B3: “280.000 TL”, “₺190.000”, boşluklu rakam; yapıştırma sonunda alınan / alınamayan hücre sayısı; alınamayan hücre yenilemede de belli.
// B2: Nakit Akışı / Sonuç / Özet yatay sayfada; giriş ekranlarında üstteki Yazdır görünmez. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const BASE = 'kucret_planlama_v1', bekle = (ms) => new Promise((r) => setTimeout(r, ms));
async function ac(depo) {
  const errors = [], vc = new VirtualConsole();
  vc.on('jsdomError', (e) => { const m = String((e.detail || e.message || e)); if (!/navigation/i.test(m)) errors.push(m); }); vc.on('error', (e) => errors.push(String(e)));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(w) { Object.entries(depo || {}).forEach(([k, v]) => w.localStorage.setItem(k, v)); w.fetch = () => { errors.push('ağ çağrısı'); }; } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  await bekle(250);
  return { w, errors, ev: (c) => w.eval(c), al: () => w.localStorage.getItem(BASE), $: (s) => w.document.querySelector(s) };
}
(async () => {
  console.log('B1) iki sekme');
  const a = await ac();
  a.ev(`S.meta.okul = 'Deneme Okulu'; S.ogr[3].mevcut = 20; touch();`); await bekle(550);
  const ilk = a.al();
  ok(JSON.parse(ilk).ogr[3].mevcut === 20 && !a.$('#depoCakisma'), 'tek sekme: kayıt eskisi gibi yazılır, uyarı yok');
  a.ev(`S.ogr[3].mevcut = 21; touch();`); await bekle(550);
  ok(JSON.parse(a.al()).ogr[3].mevcut === 21 && !a.$('#depoCakisma'), 'tek sekme: ikinci kayıt da yazılır');
  const b = JSON.parse(a.al()); b.ogr[4].mevcut = 33; const bMetin = JSON.stringify(b);
  a.w.localStorage.setItem(BASE, bMetin);                       // öbür sekmenin kaydı
  a.ev(`S.ogr[3].mevcut = 99; touch();`); await bekle(550);
  ok(a.al() === bMetin, 'başka sekme yazdıysa üstüne yazılmaz (öbür sekmenin kaydı bayt bayt durur)');
  ok(a.$('#depoCakisma') && /başka bir sekmede değiştirildi/.test(a.$('#depoCakisma').textContent) && /Kaydedilmedi/.test(a.$('#savest').textContent), 'kullanıcıya söylenir');
  a.ev(`ACT.reset()`); await bekle(550);
  ok(a.al() === bMetin, 'Sıfırla da öbür sekmenin kaydını silmez');
  a.ev(`ACT['depo-yaz']()`); await bekle(550);
  ok(JSON.parse(a.al()).ogr[3].mevcut === 99 && !a.$('#depoCakisma'), '“Bu sekmedekini kaydet” onayla yazar, uyarı kalkar');
  a.ev(`S.ogr[3].mevcut = 98; touch();`); await bekle(550);
  ok(JSON.parse(a.al()).ogr[3].mevcut === 98, 'sonraki kayıtlar yeniden olağan');
  a.w.localStorage.setItem(BASE, bMetin);
  a.w.dispatchEvent(new a.w.StorageEvent('storage', { key: BASE, newValue: bMetin }));
  ok(!!a.$('#depoCakisma'), 'öbür sekme yazdığı anda uyarı çıkar (yazmaya başlamadan)');
  ok(a.errors.length === 0, 'hata ve ağ çağrısı yok ' + JSON.stringify(a.errors.slice(0, 2)));

  console.log('B3) rakam okuma ve yapıştırma');
  const c = await ac(), P = (x) => c.ev(`parseNum(${JSON.stringify(x)}, false)`);
  [['280.000 TL', 280000], ['₺190.000', 190000], ['₺ 190.000,50', 190000.5], ['1 250 000', 1250000], ['1\u00a0250\u00a0000 TL', 1250000], ['280.000,25 TL', 280000.25],
    ['-1.500', -1500], ['12,5', 12.5], ['1234', 1234], ['', null]].forEach(([m, v]) => ok(P(m) === v, `“${m}” → ${v}`));
  ['12,345.67', '15.09.2026', 'yok', 'TL', '1,234,567'].forEach((m) => ok(P(m) === undefined, `“${m}” okunmaz (yanlış sayı üretilmez)`));
  c.ev(`S.ucret.ilan[3][0] = 111; buildAll(); go('fiyat');`);
  const hucre = (r, k) => c.$(`[data-g="${c.g}"][data-r="${r}"][data-c="${k}"]`);
  const ilkEl = Array.from(c.w.document.querySelectorAll('#v-fiyat input[data-path^="ucret.ilan."]'))[0];
  c.g = ilkEl.dataset.g;
  ok(!!c.g, 'geçen yıl ücretleri tablosu: ' + c.g);
  const p0 = hucre(3, 0).dataset.path;
  c.ev(`pasteGrid(${JSON.stringify(c.g)}, 2, 0, '280.000 TL\\t₺190.000\\nyok\\t1 250 000\\n');`);
  ok(c.ev(`gp(S, ${JSON.stringify(hucre(2, 0).dataset.path)})`) === 280000 && c.ev(`gp(S, ${JSON.stringify(hucre(2, 1).dataset.path)})`) === 190000
    && c.ev(`gp(S, ${JSON.stringify(hucre(3, 1).dataset.path)})`) === 1250000, 'TL / ₺ / boşluklu üç hücre alındı');
  const not = c.$('#yapisNot');
  ok(not && /3 hücre alındı, 1 hücre alınamadı/.test(not.textContent), 'sonuç yazılır: ' + (not && not.textContent.slice(0, 60)));
  ok(hucre(3, 0).value === 'yok' && hucre(3, 0).classList.contains('bad') && c.ev(`gp(S, ${JSON.stringify(p0)})`) === 111, 'alınamayan hücre kırmızı ve yapıştırılan metinle durur');
  await bekle(550);
  const d = await ac({ [BASE]: c.al() });
  const e = d.$(`[data-path="${p0}"]`);
  ok(e.value === 'yok' && e.classList.contains('bad') && /okunamadı/.test(e.title), 'sayfa yenilenince de belli: eski rakam sessizce görünmez');
  e.value = '120.000 TL'; e.dispatchEvent(new d.w.Event('input', { bubbles: true })); await bekle(550);
  ok(!e.classList.contains('bad') && d.ev(`gp(S, ${JSON.stringify(p0)})`) === 120000, 'düzeltilince kalkar');
  const f = await ac({ [BASE]: d.al() });
  ok(f.$(`[data-path="${p0}"]`).value.replace(/,00$/, '') === '120.000' && !f.$(`[data-path="${p0}"]`).classList.contains('bad'), 'yeniden açılışta düzeltilen değer: ' + f.$(`[data-path="${p0}"]`).value);

  console.log('B2) yazdırma');
  const css = fs.readFileSync(path.join(__dirname, '..', 'web', 'style.css'), 'utf8');
  ok(/@page yatay\{size:A4 landscape/.test(css) && /#v-nakit,#v-ozet,#v-sonuc\{page:yatay/.test(css), 'Nakit Akışı, Sonuç ve Özet yatay A4');
  c.ev(`go('nakit')`);
  ok(c.w.document.documentElement.dataset.ekran === 'nakit', 'açık ekranın adı sayfaya yazılır');
  const gorunur = (id) => { c.w.document.documentElement.dataset.ekran = id; return c.w.getComputedStyle(c.$('.top [data-act="print"]')).display !== 'none'; };
  ok(['varsayim', 'ogrenci', 'norm', 'personel', 'ig', 'fiyat', 'mizan', 'dagilim'].every((x) => !gorunur(x)), 'giriş ekranlarında üstteki Yazdır görünmez');
  ok(['nakit', 'ozet', 'sonuc', 'pano', 'veli', 'bordro'].every(gorunur), 'çıktı ekranlarında görünür');
  ok(c.errors.length === 0 && d.errors.length === 0, 'hata yok ' + JSON.stringify(c.errors.concat(d.errors).slice(0, 2)));
  console.log(fail ? `KALDI (${fail})` : 'GEÇTİ'); process.exit(fail ? 1 : 0);
})();
