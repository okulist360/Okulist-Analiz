// Tarayıcı kaydı kurum başına ayrı (bildirim 26.11.2026: Kuzey dosyası açılınca tarayıcıdaki Güney çalışması geliyordu)
// ve güncel tahminler uyarısı (asgari ücret / enflasyon kayıtlı çalışmada eski kalmıştı). Veriler HAYALİDİR.
//  A) eski sürümün genel kaydında Güney çalışması varken Kuzey dosyası açılır → Kuzey için ayrı çalışma; Güney'ya dokunulmaz
//  B) Güney dosyası açılınca Güney çalışması (personel, öğrenci, okul adı) aynen gelir
//  C) kayıtlı çalışmada eski tahminler → Başlangıç'ta uyarı; kendiliğinden değişmez; düğmeyle uygulanır / “kalsın” ile kapanır
//  D) boş çalışma dosyası (gömülü verisiz) kurum kayıtlarını açmaz, güncel tahminlerle başlar
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const BASE = 'kucret_planlama_v1';

async function ac(src, depo) {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(src, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { Object.entries(depo || {}).forEach(([k, v]) => win.localStorage.setItem(k, v)); } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
  const depoDok = (kaydetme) => { if (!kaydetme) w.eval('saveSoon()'); return new Promise((r) => setTimeout(() => { const d = {}; for (let i = 0; i < w.localStorage.length; i++) { const k = w.localStorage.key(i); d[k] = w.localStorage.getItem(k); } r(d); }, 600)); };
  return { w, errors, ev: (c) => w.eval(c), J, depoDok };
}
const gom = (F) => html.replace('<!--FATURA_VERISI-->', `<script id="fatura-verisi" type="application/json">${JSON.stringify(F)}</script>`);
const FV = (kurum, n) => ({ tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: `${kurum}|2027|2026-11-26T20:0${n}:00`, olusturma: '2026-11-26T20:00:00',
  kurum, butceYili: 2027, sahiplik: "Tüm hakları Dijital Eğitim'e aittir.",
  mizan: [{ kod: '740.03', ad: 'Enerji', c: 1000000 * n, d: 0, e: 0, da: 0, ea: 0 }], dagilim: [], digerGelir: [] });

(async () => {
  console.log('A) eski genel kayıtta Güney varken Kuzey dosyası');
  const h = await ac(gom(FV('Güney Eğitim Merkezi', 1)));
  h.ev(`S.personel[0].ad = 'Hayali Öğretmen'; S.personel[0].mevcutNet = 40000; S.ogr[3].mevcut = 22; S.params.asgOcak1 = 35000; S.params.asgOcak2 = 45000; S.params.enflasyon2 = null; buildAll();`);
  let depo = await h.depoDok();
  const guneyKaydi = depo[Object.keys(depo).find((k) => k.indexOf('güney') >= 0)];
  depo = { [BASE]: guneyKaydi };                                   // önceki sürüm: bütün dosyalar tek (genel) yerde
  const c = await ac(gom(FV('Kuzey Şubesi', 2)), depo);
  ok(c.errors.length === 0, 'açılışta hata yok ' + JSON.stringify(c.errors.slice(0, 2)));
  ok(c.J('S.meta.okul') === 'Kuzey Şubesi' && c.J('S.fatura.kurum') === 'Kuzey Şubesi', 'Kuzey dosyası Kuzey çalışmasını açar: ' + c.J('S.meta.okul'));
  ok(c.J('S.personel[0].ad') !== 'Hayali Öğretmen' && c.J('S.ogr[3].mevcut') !== 22, 'Güney personeli / öğrencisi Kuzey çalışmasına gelmez');
  ok(c.J('[S.params.asgOcak0, S.params.asgOcak1, S.params.asgOcak2, S.params.enflasyon, S.params.enflasyon2]').join() === '28075.5,36521.1,53000,0.27,0.4',
    'yeni çalışma güncel tahminlerle açılır (28.075,5 / 36.521,10 / 53.000; %27 / %40)');
  ok(c.ev(`$('#v-baslangic').textContent`).indexOf('Güney Eğitim Merkezi') >= 0, 'Başlangıç’ta bu tarayıcıdaki diğer çalışma (Güney) bilgi olarak yazar');
  depo = await c.depoDok();
  ok(!(BASE in depo) && Object.keys(depo).filter((k) => k.indexOf(BASE + '|kurum|') === 0).length === 2, 'iki kurumun kaydı ayrı yerde; eski genel kayıt kendi kurumunun yerine taşındı: ' + Object.keys(depo).join(' ; '));

  console.log('B) Güney dosyası yeniden açılır');
  const d = await ac(gom(FV('Güney Eğitim Merkezi', 1)), depo);
  ok(d.J('S.meta.okul') === 'Güney Eğitim Merkezi' && d.J('S.personel[0].ad') === 'Hayali Öğretmen' && d.J('S.personel[0].mevcutNet') === 40000 && d.J('S.ogr[3].mevcut') === 22,
    'Güney çalışması aynen gelir (personel, net maaş, öğrenci)');

  console.log('C) kayıtlı çalışmada eski tahminler');
  ok(d.J('[S.params.asgOcak1, S.params.asgOcak2, S.params.enflasyon2]').join() === '35000,45000,', 'kayıtlı değerler kendiliğinden DEĞİŞMEZ');
  const t0 = d.ev(`$('#tahminMsg') ? $('#tahminMsg').textContent : ''`);
  ok(t0.indexOf('45.000') >= 0 && t0.indexOf('53.000') >= 0 && t0.indexOf('boş') >= 0 && t0.indexOf('%40') >= 0, 'Başlangıç’ta uyarı: eski ve güncel değerler yan yana');
  ok(d.ev(`$('#asgariMsg').textContent`).indexOf('36.521,10') >= 0, 'açıklanan 2027 asgari ücreti ayrı bilgi satırında');
  d.ev(`ACT['tahmin-uygula'](); ACT['asgari-uygula']()`);
  ok(d.J('[S.params.asgOcak0, S.params.asgOcak1, S.params.asgOcak2, S.params.enflasyon, S.params.enflasyon2]').join() === '28075.5,36521.1,53000,0.27,0.4' && !d.ev(`$('#tahminMsg')`),
    '“Güncel tahminleri uygula” ile değerler gelir, uyarı kalkar');
  const k = await ac(gom(FV('Güney Eğitim Merkezi', 1)), depo);
  k.ev(`ACT['tahmin-kapat']()`);
  ok(k.J('S.params.asgOcak1') === 35000 && !k.ev(`$('#tahminMsg')`), '“Bu çalışmadakiler kalsın” ile değerler aynı kalır, uyarı kapanır');

  console.log('D) boş çalışma dosyası');
  const b = await ac(html, depo);
  ok(b.J('S.meta.okul') !== 'Güney Eğitim Merkezi' && b.J('S.meta.okul') !== 'Kuzey Şubesi' && b.J('S.params.asgOcak1') === 36521.1 && !b.ev(`$('#tahminMsg')`),
    'gömülü verisiz dosya kurum çalışmalarını açmaz; güncel tahminlerle boş başlar');
  const b2 = await ac(gom(FV('Batı Kampüsü', 3)), { [BASE]: JSON.stringify(Object.assign(JSON.parse(guneyKaydi), { fatura: null, meta: { okul: 'Batı Kampüsü', butceYili: 2027 } })) });
  ok(b2.J('S.meta.okul') === 'Batı Kampüsü' && b2.J('S.personel[0].ad') === 'Hayali Öğretmen', 'faturasız başlanmış çalışma, okul adı aynı kurumun dosyasıyla açılınca o kuruma geçer');
  ok([c, d, k, b, b2].every((x) => x.errors.length === 0), 'hiçbir açılışta hata yok');

  console.log('E) önceki sürümde karışmış kayıt (Güney çalışmasına Kuzey faturası işlenmiş) Kuzey yerinde');
  const karisik = Object.assign(JSON.parse(guneyKaydi), {});
  karisik.fatura = Object.assign({}, karisik.fatura, { kurum: 'Kuzey Şubesi', kimlik: 'Kuzey Şubesi|2027|eski' });
  const kd = { [BASE + '|kurum|kuzey şubesi']: JSON.stringify(karisik) };
  const e1 = await ac(gom(FV('Kuzey Şubesi', 2)), kd);
  ok(e1.J('S.meta.okul') === 'Kuzey Şubesi' && e1.J('S.personel[0].ad') !== 'Hayali Öğretmen', 'Kuzey dosyası Güney personeli OLMADAN, Kuzey için açılır');
  ok(e1.ev(`$('#depoNotu') ? $('#depoNotu').textContent : ''`).indexOf('Güney Eğitim Merkezi') >= 0, 'Başlangıç’ta ne yapıldığı yazar (karışık çalışma Güney olarak ayrıldı)');
  const kd2 = await e1.depoDok();
  const e2 = await ac(gom(FV('Güney Eğitim Merkezi', 1)), kd2);
  ok(e2.J('S.personel[0].ad') === 'Hayali Öğretmen' && e2.J('S.ogr[3].mevcut') === 22 && e2.J('S.fatura.kurum') === 'Güney Eğitim Merkezi',
    'Güney dosyası o çalışmayı açar (personel, öğrenci) ve Güney faturasını yeniden işler');
  const e3 = await ac(gom(FV('Kuzey Şubesi', 2)), { [BASE]: JSON.stringify(karisik) });
  const kd3 = await e3.depoDok();
  ok(e3.J('S.personel[0].ad') !== 'Hayali Öğretmen' && Object.keys(kd3).some((k) => k === BASE + '|kurum|güney eğitim merkezi'),
    'eski genel kayıttaki karışık çalışma da okul adına (Güney) taşınır');
  ok(e1.errors.length === 0 && e2.errors.length === 0 && e3.errors.length === 0, 'hata yok');
  const yeni = JSON.parse(JSON.stringify(karisik)); yeni.meta.okul = 'Kuzey Kampüsü (yeni ad)';
  const r1 = await ac(gom(FV('Kuzey Şubesi', 2)), { [BASE + '|kurum|kuzey şubesi']: JSON.stringify(yeni) });
  r1.ev(`location.reload = () => {}; ACT['depo-geri']()`);
  const rd = await r1.depoDok(true);
  const r2 = await ac(gom(FV('Kuzey Şubesi', 2)), rd);
  ok(r2.J('S.meta.okul') === 'Kuzey Kampüsü (yeni ad)' && r2.J('S.personel[0].ad') === 'Hayali Öğretmen' && !r2.ev(`$('#depoNotu')`),
    '“geri al” ile adı değiştirilmiş çalışma kendi kurumuna döner; bir daha ayrılmaz');

  console.log('F) zararlı yedek dosyası (sabotaj incelemesi 26.11.2026)');
  const z = await ac(html);
  z.ev(`loadObj(JSON.parse('{"meta":{"okul":"Z"},"params":{},"ogr":[],"personel":[],"__proto__":{"g":"\\\\"><img src=x onerror=window.SALDIRI=1>","enflasyon":9}}'))`);
  ok(z.ev('({}).g') === undefined && z.ev('({}).enflasyon') === undefined && !z.ev('window.SALDIRI') && z.J('S.params.enflasyon') === 0.27,
    '“__proto__” anahtarlı yedek bütün nesnelere alan ekleyemez, betik çalışmaz, parametreler bozulmaz');

  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKURUM KAYDI VE TAHMİN TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
