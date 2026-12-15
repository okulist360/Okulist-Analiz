// Nöbet çizelgesi → planlama (N5, 09.12.2026): Okulist Analiz aktarımındaki personel kişisinin "nobet" alanı (programın nöbet çizelgesinden
// haftalık nöbet saati, kısaltılmış adla) beyannameden gelen satıra öneri olarak yazılır (p.belge.nobet). Nöbet (Haftalık) hücresi BOŞSA
// hesap bu öneriyi kullanır ve hücrede mavi yer tutucu olarak görünür; elle yazılan değer her zaman önce gelir. Bütün kişiler hayalidir.
// Elle hesap (ek ders katsayısı 1, ayda 4 hafta, maaş eki 0): kadroluda 3 saat nöbet önerisi ödenen ek ders saatini 3 artırır;
// toplam haftalık saat = maaşa dahil + ek ders + nöbet.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const HTML = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const gom = (veri) => HTML.replace('<!--FATURA_VERISI-->', '<script id="fatura-verisi" type="application/json">' + JSON.stringify(veri).replace(/<\//g, '<\\/').replace(/<!--/g, '\\u003c!--') + '</script>');
const FV = (ek) => Object.assign({ tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'K|2027|n', olusturma: '2026-12-09T10:00:00', kurum: 'Deneme Okulu', butceYili: 2027, mizan: [], dagilim: [], digerGelir: [], satis: null, ufeTufe: null, gider: null, personel: null }, ek);
const kisi = (ad, brut, nobet) => Object.assign({ ad, grup: 'Eğitim', meslek: '2341.04', gun: 30, brut, giris: null, gorev: 'Sınıf Öğretmeni' }, nobet === undefined ? {} : { nobet });

(async () => {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(gom(FV({ personel: { ay: '2026-11', kisiler: [kisi('Ada.. Hay..', 40000, 3), kisi('Can.. Örn..', 42000)] } })),
    { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; w.confirm = () => true; w.alert = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const ev = (c) => w.eval(c);
  const i = ev(`S.personel.findIndex((p) => p.ad === 'Ada.. Hay..')`), j = ev(`S.personel.findIndex((p) => p.ad === 'Can.. Örn..')`);
  ok(i >= 0 && j >= 0 && ev(`S.personel[${i}].belge.nobet`) === 3 && ev(`S.personel[${j}].belge.nobet`) == null, 'beyannameden eklenen kişiye nöbet önerisi yazıldı (nöbeti olmayana yazılmadı)');
  ok(ev(`S.personel[${i}].nobet`) == null, 'Nöbet (Haftalık) hücresi boş kalır (öneri ayrı tutulur)');
  ev(`S.params.ekKats = S.params.ekKats.map(() => 1); S.params.maasEk = 0; S.params.ayHafta = 4; Object.assign(S.personel[${i}], { maasaDahil: 20, ekDers: 2, takviyeSaat: null }); touch();`);
  const r1 = JSON.parse(ev(`JSON.stringify({ O: R.pers[${i}].O, P: R.pers[${i}].P, on: R.pers[${i}].nobetOneri, nb: R.personelToplam.NB })`));
  ok(r1.O === 25 && r1.P === 5 && r1.on === 3 && r1.nb >= 3, `hücre boşken öneri hesaba girer: toplam 20 + 2 + 3 = 25, ödenen ek ders 2 + 3 = 5 (${JSON.stringify(r1)})`);
  ev(`go('personel')`);
  const el = w.document.querySelector(`#tblpers input[data-path="personel.${i}.nobet"]`);
  ok(el && el.placeholder === '3' && el.classList.contains('belge'), 'Personel ekranında nöbet hücresinde mavi öneri (3) görünür');
  ev(`S.personel[${i}].nobet = 1; touch();`);
  const r2 = JSON.parse(ev(`JSON.stringify({ O: R.pers[${i}].O, P: R.pers[${i}].P, on: R.pers[${i}].nobetOneri })`));
  ok(r2.O === 23 && r2.P === 3 && r2.on == null, 'elle yazılan nöbet (1) öneriden önce gelir');
  ev(`S.personel[${i}].nobet = null; touch();`);
  ev(`faturaDosyasi(${JSON.stringify(FV({ kimlik: 'K|2027|m', personel: { ay: '2026-12', kisiler: [kisi('Ada.. Hay..', 40000, 4), kisi('Can.. Örn..', 42000)] } }))})`);
  ok(ev(`S.personel[${i}].belge.nobet`) === 4 && ev(`R.pers[${i}].P`) === 6, 'yeni aktarımda öneri tazelenir (4 saat → ödenen ek ders 6)');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nNÖBET ÖNERİSİ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
