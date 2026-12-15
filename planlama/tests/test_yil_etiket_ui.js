// Açık yıl etiketleri (karar 09.12.2026)
// Yıllar çalışmanın bütçe yılından
// türer (2027 → 2026 / 2027 / 2028; dönem 2027–28); bütçe yılı değişince ve yıl devrinde etiketler tazelenir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c);
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const metin = () => { const c = w.document.body.cloneNode(true); c.querySelectorAll('script, style').forEach((x) => x.remove()); return c.textContent.replace(/\s+/g, ' '); };
const etiket = (yol) => { const el = w.document.querySelector(`[data-path="${yol}"]`); const f = el && el.closest('.fld'); return f ? f.querySelector('label').textContent.replace(/\s+/g, ' ') : null; };
setTimeout(() => {
  ev('ACT.sample()');
  ev(`S.meta.butceYili = 2027; touch();`);
  const SAYFALAR = ['baslangic', 'varsayim', 'ogrenci', 'personel', 'bordro', 'ig', 'dagilim', 'mizan', 'nakit', 'norm', 'ucret', 'senaryo', 'ozet', 'pano', 'veli', 'yonetim', 'yildevri'];
  const kalinti = [];
  SAYFALAR.forEach((s) => { try { ev(`go('${s}')`); } catch (e) { errors.push(s + ': ' + e.message); } const t = metin(); if (/\$\{(YIL|DONEM)|\[object|undefined–|NaN–/.test(t)) kalinti.push(s); });
  ok(!kalinti.length, 'hiçbir sayfada çözülmemiş yıl kalıntısı yok' + (kalinti.length ? ': ' + kalinti.join(', ') : ''));
  ev(`go('varsayim')`);
  ok(etiket('params.asgOcak0') === 'Asgari ücret net – 2026 Ocak (şu an geçerli)', 'Varsayımlar: ' + etiket('params.asgOcak0'));
  ok(etiket('params.asgOcak1') === 'Asgari ücret net – 2027 Ocak', 'Varsayımlar: ' + etiket('params.asgOcak1'));
  ok(etiket('params.asgOcak2') === 'Asgari ücret net – 2028 Ocak', 'Varsayımlar: ' + etiket('params.asgOcak2'));
  ok(etiket('params.enflasyon') === 'Yıllık enflasyon tahmini – 2027 (işletme giderleri)' && etiket('params.enflasyon2') === 'Yıllık enflasyon tahmini – 2028',
    'enflasyon tahminleri 2027 / 2028');
  ok(etiket('params.ekUcret') === 'Mevcut ek ders saat ücreti (net, tüm öğretmenler için aynı; 2026 Aralık)' || /2026 Aralık/.test(etiket('params.ekUcret') || ''), 'ek ders: 2026 Aralık');
  let t = metin();
  ok(t.indexOf('2027 Ocak artış oranı') >= 0 && t.indexOf('2028 Ocak artış oranı') >= 0 && t.indexOf('(2027 → 2028 net maaş)') >= 0, 'maaş artışı tablosu: 2027 Ocak / 2028 Ocak artış oranı');
  ok(t.indexOf('Üst sınır – 2027') >= 0 && t.indexOf('Sabit (2028)') >= 0, 'gelir vergisi dilimleri: 2027 / 2028');
  ok(t.indexOf('2027–28 tutarı (TL)') >= 0, 'diğer giderler: 2027–28 tutarı');
  const tv = (() => { const c = w.document.querySelector('#v-varsayim').cloneNode(true); c.querySelectorAll('script, style').forEach((x) => x.remove()); return c.textContent.replace(/\s+/g, ' '); })();
  ok(/Bütçe yılı|bütçe yılı/.test(tv.split('Bütçe yılı (eğitim-öğretim yılının başladığı yıl)').join('')) === false, 'Varsayımlar’da “bütçe yılı” yalnız bütçe yılı alanının kendi adında');
  ok(/sonraki yıl/i.test(tv) === false, 'Varsayımlar’da “sonraki yıl” kalmadı');
  ev(`go('baslangic')`);
  ok(etiket('params.asgOcak1') === 'Asgari ücret net – 2027 Ocak' && etiket('params.asgOcak0') === 'Asgari ücret net – 2026 Ocak (şu an geçerli)', 'Başlangıç: 2026 / 2027 Ocak');
  const tb = w.document.querySelector('#ekTakvimTablo');
  ok(tb && /Ocak 2027/.test(tb.textContent) && /Tem–Ağu 2028/.test(tb.textContent) && /Ocak 2029/.test(tb.textContent) && /2028–29 dönemi/.test(tb.textContent),
    'ek ders takvimi gerçek takvim yılıyla: Ocak 2027 … Tem–Ağu 2028, Ocak 2029 (2028–29 dönemi)');
  ev(`go('personel')`);
  const ths = [...w.document.querySelectorAll('#tblpers thead tr:first-child th')].map((x) => x.textContent.replace(/\s+/g, ' ').trim());
  ok(ths.indexOf('2027 net maaş') >= 0 && ths.indexOf('2028 net maaş') >= 0 && ths.indexOf('2027 net maaş (elle)') >= 0 && ths.indexOf('2028 net maaş (elle)') >= 0
     && !ths.some((x) => /Yeni net|Bir sonraki/.test(x)), 'personel listesi: 2027 / 2028 net maaş (gelişmiş: elle)');
  ev(`S.personel[0].mevcutNet = 100; S.personel[0].yeniNetOverride = null; touch();`);
  ok(/⛔ 2027 net maaş 2027 Ocak asgari ücretinin altında/.test(ev('R.pers[0].uyari')), 'asgari ücret uyarısı açık yılla: ' + ev('R.pers[0].uyari').slice(0, 80));
  ev(`ACT.sample(); S.meta.butceYili = 2027; touch();`);
  ev(`go('ig')`);
  t = metin();
  ok(t.indexOf('2027–28 tahmini') >= 0 && t.indexOf('2026–27 (bu yıl) tahmini') >= 0, 'işletme giderleri: 2026–27 (bu yıl) / 2027–28 tahmini');
  // bütçe yılı değişince etiketler yeniden çizilmeden tazelenir
  ev(`go('varsayim')`);
  const el = w.document.querySelector('[data-path="meta.butceYili"]');
  el.value = '2028'; el.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(etiket('params.asgOcak1') === 'Asgari ücret net – 2028 Ocak' && etiket('params.asgOcak2') === 'Asgari ücret net – 2029 Ocak'
    && etiket('params.asgOcak0') === 'Asgari ücret net – 2027 Ocak (şu an geçerli)', 'bütçe yılı 2028 yazılınca etiketler hemen 2027 / 2028 / 2029');
  ok(metin().indexOf('2028–29 tutarı (TL)') >= 0, 'dönem etiketi de: 2028–29');
  // yıl devri: yeni çalışmada bir yıl kayar
  ev(`S.meta.butceYili = 2027; touch();`);
  ev(`go('yildevri')`);
  const yd = metin();
  ok(yd.indexOf('Asgari ücret net – Ocak (bütçe yılı: 2027 / 2028)') >= 0 && yd.indexOf('Asgari ücret net – Ocak (2028 / 2029)') >= 0 && yd.indexOf('Ağustos 2028 maaşına') >= 0,
    'yıl devri tablosu: iki sütunun yılları açık (2027 / 2028, 2028 / 2029)');
  ev(`ACT['roll-apply']()`); ev(`go('varsayim')`);
  ok(etiket('params.asgOcak1') === 'Asgari ücret net – 2028 Ocak', 'yıl devrinden sonra: ' + etiket('params.asgOcak1'));
  ok(errors.length === 0, 'betik hatası yok' + (errors.length ? ': ' + errors.join(' | ') : ''));
  console.log(fail ? `\n${fail} test başarısız` : '\nYIL ETİKETİ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
