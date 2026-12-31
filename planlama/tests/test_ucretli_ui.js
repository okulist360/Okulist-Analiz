// Ders saat ücretli öğretmen (kararlar 07.12.2026).
// Elle hesaplanmış örnek: asgari ücret 20.000 → 25.000 → 30.000 (asgari artış %25, sonraki %20); sınıfın ek puanı %5 →
// ilk zam %30, ikinci zam %25. Saat ücreti 350 → 350 × 1,30 = 455 → 455 × 1,25 = 568,75 ≈ 569 (tam TL).
// 10 maaşa dahil ders saati (ücretlide derse girdiği saat, 09.12.2026 düzeni) × ayda 4 hafta × katsayı 1: aylık ödenecek net 14.000 (mevcut) → 18.200 (zam ayından) → 22.760 (12 ay sonra).
//  A) yeni kural; B) eski kural (sabit saat ücreti, dondurulmuş Excel başvurusu) ve eski kayıt yeni kurala geçer; C) eksik veri uyarıları;
//  D) kapalı alanlar (yeşil / gri), eski değer silinmez; E) “/saat” gösterimi, elle saat ücreti, yıl devri
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ev(`ACT.sample();`);
  const i = ev(`S.personel.findIndex((p) => p.tur === 'Ders Saat Ücretli' && !E.blank(p.ad))`);
  ok(i >= 0, 'örnek veride ders saat ücretli öğretmen var (satır ' + (i + 1) + ')');
  ev(`S.params.asgOcak0 = 20000; S.params.asgOcak1 = 25000; S.params.asgOcak2 = 30000; S.params.maasEk = 0; S.params.ayHafta = 4;
      S.params.ucretli = S.params.ucretli.map(() => 1);
      { const p = S.personel[${i}]; S.params.sinif[0].ekPuan = 0.05; S.params.sinif[1].ekPuan = 0.05; p.sinif = S.params.sinif[1].ad;
        p.ucretliSaat = 350; p.maasaDahil = 10; p.ekDers = 0; p.nobet = null; p.takviyeSaat = null; p.digerEk = null; p.zamAyiOverride = 'Ocak';
        p.yeniNetOverride = null; p.sonrakiNetOverride = null; p.emekli = null; } touch();`);
  const si = ev(`S.params.sinif.findIndex((s) => s.ad === S.personel[${i}].sinif)`);
  ok(si > 0, 'ücretlinin personel sınıfı ilk sınıf değil (ikinci zam uygulanır)');

  console.log('A) yeni kural: saat ücreti zam dönemleriyle artar');
  // ikinci zam zam ayına bağlı (karar 09.12.2026; önce ilk sınıfa bağlıydı): kişiye özel Ocak → iki zam, Eylül → tek zam (kadrolu maaş gibi)
  ev(`S.personel[${i}].sinif = S.params.sinif[0].ad; touch();`);
  ok(J(`[R.pers[${i}].S, R.pers[${i}].T]`).join() === '455,569', 'ilk personel sınıfında da kişiye özel Ocak zammı: iki zam 455 / 569');
  ev(`S.personel[${i}].zamAyiOverride = 'Eylül'; touch();`);
  ok(J(`[R.pers[${i}].S, R.pers[${i}].T]`).join() === '455,455', 'zam ayı Eylül: bütçe döneminde tek zam 455 / 455');
  ev(`S.personel[${i}].zamAyiOverride = 'Ocak'; touch();`);
  ev(`S.personel[${i}].sinif = S.params.sinif[1].ad; touch();`);
  ok(ev('S.params.ucretliZam') === 'zam', 'örnek veri yeni kuralda');
  const o = J(`R.pers[${i}]`);
  ok(o.R === 350 && o.S === 455 && o.T === 569, `saat ücreti 350 → 455 → 569 (elle hesap): ${o.R} / ${o.S} / ${o.T}`);
  const rows = J(`R.bordro[${i}]`);
  const gAD = [1, 2, 3].map((ad) => [...new Set(rows.filter((r) => r.AD === ad).map((r) => Math.round(r.G * 100) / 100))]);
  ok(JSON.stringify(gAD) === JSON.stringify([[], [18200], [22760]]) || JSON.stringify(gAD) === JSON.stringify([[14000], [18200], [22760]]),
     'aylık ödenecek net dönemlere göre 14.000 / 18.200 / 22.760: ' + JSON.stringify(gAD));
  ok(rows.filter((r) => r.AD === 3).length > 0 && rows.filter((r) => r.AD === 2).length === 12, 'Ocak zammı: 12 ay yeni ücret, sonrası bir sonraki zamla');
  const yZam = ev(`R.pers[${i}].Y`);

  console.log('B) eski kural ve eski kayıt');
  ev(`S.params.ucretliZam = 'sabit'; touch();`);
  ok(J(`[...new Set(R.bordro[${i}].map((r) => r.G))]`).join() === '14000', 'eski kural (Excel başvurusu): 20 ay boyunca 14.000');
  ok(ev(`R.pers[${i}].Y`) < yZam, 'yeni kuralda yıllık maliyet eski kuraldan yüksek: ' + Math.round(ev(`R.pers[${i}].Y`)) + ' → ' + Math.round(yZam));
  ev(`(() => { const s = JSON.parse(JSON.stringify(S)); delete s.params.ucretliZam; loadObj(s); })()`);
  ok(ev('S.params.ucretliZam') === 'zam' && ev(`R.pers[${i}].T`) === 569, 'kural seçimi olmayan kayıtlı çalışma açılınca yeni kurala geçer');
  const sc = JSON.parse(fs.readFileSync(require('path').join(__dirname, '..', 'web', 'sc_normal.json'), 'utf8')).state;
  ok(sc.params.ucretliZam === undefined && ev(`E.compute(${JSON.stringify(sc)}).pers.every((p) => !p.ucretliZam)`), 'dondurulmuş başvuru (sc_normal) parametresiz: motor eski kuralda');

  console.log('C) eksik veri uyarıları');
  const uy = (k) => ev(`R.pers[${k}].uyari`) || '';
  ev(`S.personel[${i}].ucretliSaat = null; touch();`);
  ok(uy(i).indexOf('Ders saati net ücreti girilmedi') >= 0 && ev(`R.pers[${i}].Y`) === 0 && ev(`R.pers[${i}].sev`) === 'uyari', 'ücretlide saat ücreti boş → uyarı, maliyet 0, satır sarı');
  ev(`S.personel[${i}].ucretliSaat = 350; S.personel[${i}].maasaDahil = null; touch();`);
  ok(uy(i).indexOf('Maaşa dahil ders saati (derse girdiği saat) girilmedi') >= 0, 'ücretlide maaşa dahil (derse girdiği) saat boş → uyarı');
  ev(`S.personel[${i}].maasaDahil = 10; touch();`);
  ok(uy(i).indexOf('girilmedi') < 0, 'veri tamamlanınca uyarı kalkar');
  const k = ev(`S.personel.findIndex((p) => p.tur === 'Kadrolu' && !E.blank(p.ad) && !p.belge)`);
  const net = ev(`S.personel[${k}].mevcutNet`);
  ev(`S.personel[${k}].mevcutNet = null; touch();`);
  ok(uy(k).indexOf('Mevcut net maaş girilmedi') >= 0 && ev(`R.pers[${k}].Y`) === 0, 'kadroluda mevcut net boş → uyarı');
  ev(`S.personel[${k}].mevcutNet = ${net}; S.personel[${k}].tur = null; touch();`);
  ok(uy(k).indexOf('Çalışma türü seçilmedi') >= 0, 'çalışma türü boş → uyarı');
  ev(`S.personel[${k}].tur = 'Kadrolu'; touch();`);

  console.log('D) kapalı alanlar');
  ev(`S.personel[${i}].mevcutNet = 9999; go('personel');`);
  const el = (r, f) => q(`#tblpers input[data-path="personel.${r}.${f}"]`);
  ok(['mevcutNet'].every((f) => el(i, f).disabled && el(i, f).closest('td').classList.contains('kapali') && el(i, f).value === ''),
     'ücretlide mevcut net maaş kapalı (gri), değer görünmez');
  ok(['ucretliSaat', 'maasaDahil', 'ekDers', 'nobet', 'takviyeSaat', 'ozelEkDers', 'digerEk'].every((f) => !el(i, f).disabled && el(i, f).closest('td').classList.contains('inc') && !el(i, f).closest('td').classList.contains('kapali')),
     'ücretlide saat ücreti, maaşa dahil / ek ders / nöbet / takviye saati, kişiye özel ek ders, diğer ek ödeme açık (yeşil) – 09.12.2026');
  ok(el(k, 'ucretliSaat').disabled && !el(k, 'mevcutNet').disabled && !el(k, 'maasaDahil').disabled, 'kadroluda ders saati ücreti kapalı, maaş alanları açık');
  ok(ev(`R.pers[${i}].T`) === 569, 'kapalı alandaki eski değer hesaba girmez');
  const sel = q(`#tblpers select[data-path="personel.${i}.tur"]`);
  sel.value = 'Kadrolu'; sel.dispatchEvent(new w.Event('change', { bubbles: true }));
  ok(!el(i, 'mevcutNet').disabled && el(i, 'mevcutNet').value.replace(/\D/g, '') === '9999' && el(i, 'ucretliSaat').disabled && ev(`S.personel[${i}].ucretliSaat`) === 350,
     'tür Kadrolu yapılınca eski net maaş geri görünür; saat ücreti silinmeden kapanır');
  sel.value = 'Ders Saat Ücretli'; sel.dispatchEvent(new w.Event('change', { bubbles: true }));
  ok(el(i, 'mevcutNet').disabled && ev(`S.personel[${i}].mevcutNet`) === 9999, 'geri Ücretli: net maaş yine kapalı, değeri saklı');
  ok(ev(`setCell(document.querySelector('#tblpers input[data-path="personel.${i}.mevcutNet"]'), '5000')`) === null && ev(`S.personel[${i}].mevcutNet`) === 9999, 'kapalı alana yapıştırılmaz');

  console.log('E) gösterim, elle saat ücreti, yıl devri');
  const hS = q(`#tblpers span[data-p="pers.${i}.S"]`).textContent, hT = q(`#tblpers span[data-p="pers.${i}.T"]`).textContent;
  ok(/455 \/saat$/.test(hS) && /569 \/saat$/.test(hT), 'Yeni / Bir sonraki sütununda saat ücreti “/saat” ile: ' + hS + ' | ' + hT);
  ok(!/saat/.test(q(`#tblpers span[data-p="pers.${k}.S"]`).textContent), 'kadroluda “/saat” yok');
  ev(`S.personel[${i}].yeniNetOverride = 500; touch();`);
  ok(ev(`R.pers[${i}].S`) === 500 && ev(`R.pers[${i}].T`) === 625, 'elle yeni saat ücreti 500 → bir sonraki 500 × 1,25 = 625');
  ev(`S.personel[${i}].yeniNetOverride = null; touch();`);
  const n = J(`(() => { const n = yearRollover(S, R); return [n.personel[${i}].ucretliSaat, n.personel[${i}].mevcutNet, n.personel[${k}].mevcutNet]; })()`);
  const araAD = J(`R.bordro[${i}][11].AD`);      // yılın Aralık'ı: sonraki Ocak zammı yeni yılda bir kez uygulanır (24.12.2026)
  ok(n[0] === [350, 455, 569][araAD - 1] && n[0] === 455 && n[1] === 9999, 'yıl devri: ücretlinin saat ücreti Aralık ücretiyle devreder (' + n[0] + '), net maaşa dokunulmaz');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nDERS SAAT ÜCRETLİ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
