// İşletme gideri tahmini – enflasyon + öğrenci endeksi: arayüz (/ karar 17.12.2026)
//  A) yeni çalışma endeks yöntemiyle açılır, geçiş notu çıkmaz
//  B) kayıtlı eski çalışma açılınca bir kez yeni yönteme geçer ve Başlangıç'ta bir kez not çıkar
//  C) İşletme Giderleri ekranı: kalem büyümesi sütunları yok, açıklama satırı aylık enflasyonla, öğrenci etkisi notu
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };

async function ac(onceki) {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { if (onceki) win.localStorage.setItem('kucret_planlama_v1', JSON.stringify(onceki)); } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  return { w, errors, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}
const GIDER = { calismaYili: 2026, kesim: '2026-11', gercekAy: 3, gercekDonem: 'Eylül–Kasım 2026', tahminDonem: 'Aralık 2026 – Ağustos 2027',
  kalemler: [{ kod: '740.03', ad: 'İaşe ve yemek giderleri', gecenDonem: 12000, gecenAyni: 3000, gercek: 3900, gecenKalan: 9000, buyume: 0.3, kalemBuyume: 0.3, buyumeKaynak: 'kalem', satir: 30,
    gecenAylik: Array(12).fill(1000), buAylik: [1300, 1300, 1300, 0, 0, 0, 0, 0, 0, 0, 0, 0] }] };
const F = { tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'Deneme Koleji|2027|2026-12-17T10:00:00', olusturma: '2026-12-17T10:00:00', kurum: 'Deneme Koleji', butceYili: 2027,
  mizan: [], gider: GIDER, dagilim: [], digerGelir: [],
  satis: { ogrenciAy: '2026-11', aylar: [{ ay: '2025-11', ogrenci: 200 }, { ay: '2026-11', ogrenci: 220 }] } };

(async () => {
  console.log('A) yeni çalışma');
  const a = await ac();
  ok(a.errors.length === 0, 'açılışta hata yok ' + JSON.stringify(a.errors.slice(0, 3)));
  ok(a.ev('S.params.giderYontem') === 'endeks' && a.ev('S.params.giderSurum') === 1, 'yeni çalışma enflasyon + öğrenci endeksiyle');
  a.ev(`go('baslangic')`);
  ok(!a.w.document.querySelector('#giderMsg'), 'yeni çalışmada geçiş notu yok');

  console.log('B) kayıtlı eski çalışma');
  const eski = a.J('clone(S)'); delete eski.params.giderYontem; delete eski.params.giderSurum;
  const b = await ac(eski);
  ok(b.ev('S.params.giderYontem') === 'endeks' && b.ev('S.params.giderSurum') === 1, 'eski çalışma açılınca yeni yönteme geçti');
  b.ev(`go('baslangic')`);
  const msg = b.w.document.querySelector('#giderMsg');
  ok(msg && msg.textContent.indexOf('İşletme gideri tahmini enflasyon + öğrenci endeksine geçti') >= 0, 'Başlangıç’ta bir kez bilgi notu');
  const kayit = b.J('clone(S)');
  const c = await ac(kayit); c.ev(`go('baslangic')`);
  ok(!c.w.document.querySelector('#giderMsg') && c.ev('S.params.giderYontem') === 'endeks', 'geçişi görmüş kayıt yeniden açılınca not çıkmaz');
  const bosY = b.J('clone(S)'); delete bosY.params.giderYontem;           // elle düzenlenmiş: geçişi görmüş, yöntemi boş → yeni yöntem
  const e1 = await ac(bosY); ok(e1.ev('S.params.giderYontem') === 'endeks', 'giderSurum 1 + boş yöntem yeni yöntemle açılır');
  const eskiY = b.J('clone(S)'); eskiY.params.giderYontem = 'eski';
  const e2 = await ac(eskiY); ok(e2.ev('S.params.giderYontem') === 'eski', "açıkça 'eski' yazılmış kayıt eski yöntemde kalır");

  console.log('C) İşletme Giderleri ekranı');
  a.ev(`faturaDosyasi(${JSON.stringify(F)}); go('ig');`);
  const d = a.w.document;
  const bas = [...d.querySelectorAll('#tblig th')].map((t) => t.textContent).join(' | ');
  ok(bas.indexOf('Kalan ayların beklenen artışı') >= 0 && bas.indexOf('Tahminin dayanağı') >= 0 && bas.indexOf('Büyümenin dayanağı') < 0, 'başlıklar yeni yönteme göre: ' + bas.slice(0, 120));
  const oz = (d.querySelector('#igEnfOzet') || {}).textContent || '';
  ok(/kayan 12 ay/.test(oz) && /Eylül–Aralık 2027 ortalama/.test(oz) && /Ocak–Ağustos 2028 ortalama/.test(oz), 'açıklama satırı aylık enflasyonla: ' + oz.slice(0, 160));
  const og = (d.querySelector('#igOgr') || {}).textContent || '';
  ok(/220/.test(og) && /200/.test(og) && /%10/.test(og.replace(/\s/g, '')), 'öğrenci etkisi notu (bu yıl 220, geçen yıl 200 → %10): ' + og.slice(0, 160));
  const i = a.ev(`S.ig.findIndex((r) => r.kod === '740.03')`);
  ok((d.querySelector(`td[data-bk="${i}"]`) || {}).textContent === 'Geçen yılın aynı ayları × aylık enflasyon × öğrenci etkisi', 'tahminin dayanağı yazılı');
  ok(/Öğrenciye göre değişen pay<\/b> hesaba girer/.test(d.querySelector('#v-ig').innerHTML), 'Ayrıntılar: değişen pay ana hesapta');
  ok(a.errors.length === 0, 'hata yok ' + JSON.stringify(a.errors.slice(0, 3)));
  console.log(fail ? `${fail} test BAŞARISIZ` : 'GİDER ENDEKSİ ARAYÜZ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
