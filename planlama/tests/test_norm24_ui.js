// Norm kadro – branş öğretmeni ölçütü 24 saat ve 24 / 30 saat uyarısı (karar 11.12.2026): branş öğretmeninde
// de 24 saat (kayıtlı çalışmalarda da; D. Eğitimi 20 kalır); kurum 24 saatin üzerine çıkınca sarı, 30 saatin üzerine
// çıkınca kırmızı uyarı (yalnız “Ders saati” yöntemli görevler, Norm Kadro ölçütü). Elle: 66 saat ÷ 22 = 3; ÷ 24 = 2,75 kişi.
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
const yak = (a, b) => Math.abs(a - b) < 1e-9;
setTimeout(() => {
  ev(`ACT.sample();`);
  const G = J('S.norm.gorevler'), ds = G.map((g, i) => [i, g]).filter(([, g]) => g.yontem === 'Ders saati');
  ok(ds.length > 0 && ds.every(([, g]) => g.olcut === 24), 'örnek veri: branşlar 24 (İngilizce 24); D. Eğitimi 11.12.2026’dan beri “Öğrenci” yönteminde (test_gorev_varsayilan_ui.js)');
  ok(J('DEFAULTS.norm.gorevler').filter((g) => g.yontem === 'Ders saati').every((g) => g.olcut === 24) && ev('DEFAULTS.params.normSurum') === 2, 'yeni çalışma: aynı ölçütler, normSurum 2');
  // elle örnek: 66 saat ÷ 22 = 3 kişi; ÷ 24 = 2,75 kişi (norm kişi = branşın haftalık ders saati ÷ ölçüt)
  const mat = ds.find(([, g]) => /Matematik/.test(g.ad))[0];
  const Gs = ev(`R.norm.rows[${mat}].G`);
  ok(Gs > 0 && yak(ev(`R.norm.rows[${mat}].H`), Gs / 24), `Matematik: ${Gs} saat ÷ 24 = norm kişi`);
  ok(yak(66 / 22, 3) && yak(66 / 24, 2.75), '66 saat: ölçüt 22 → 3 kişi, 24 → 2,75 kişi');
  // kayıtlı çalışma (normSurum yok, ölçüt 22): bir kez 24'e çekilir; 22 dışındaki değere ve D. Eğitimi'ne dokunulmaz; Başlangıç'ta not
  const eski = J('S'); delete eski.params.normSurum;
  const tr = ds.find(([, g]) => /Türkçe/.test(g.ad))[0], fen = ds.find(([, g]) => /Fen/.test(g.ad))[0], deg = G.findIndex((g) => /D\. Eğitimi Öğretmeni/.test(g.ad));
  ds.forEach(([i, g]) => { if (!/D\. Eğitimi Öğretmeni|İngilizce/.test(g.ad)) eski.norm.gorevler[i].olcut = 22; });
  eski.norm.gorevler[fen].olcut = 23; const sabit = G.findIndex((g) => g.yontem === 'Şube' && g.olcut);
  eski.norm.gorevler[sabit].olcut = 22;
  ev(`loadObj(${JSON.stringify(eski)}); go('baslangic')`);
  ok(ev(`S.norm.gorevler[${tr}].olcut`) === 24 && ev(`S.norm.gorevler[${mat}].olcut`) === 24, 'kayıtlı: 22 yazılı branşlar 24 oldu');
  ok(ev(`S.norm.gorevler[${fen}].olcut`) === 23 && ev(`S.norm.gorevler[${deg}].olcut`) === 25 && ev(`S.norm.gorevler[${sabit}].olcut`) === 22, '23 yazılı branş, D. Eğitimi (Öğrenci 25) ve “Şube” yöntemli görev (22) değişmedi');
  ok(ev('S.params.normSurum') === 2 && !!q('#norm24Msg') && q('#norm24Msg').textContent.indexOf('22’den 24’e') >= 0, 'Başlangıç’ta bir kez not; normSurum 2');
  // kurum sonradan bilerek 22 yazarsa yeniden 24'e çekilmez
  ev(`S.norm.gorevler[${tr}].olcut = 22; touch();`);
  const yeni = J('S'); ev(`loadObj(${JSON.stringify(yeni)}); go('baslangic')`);
  ok(ev(`S.norm.gorevler[${tr}].olcut`) === 22 && !q('#norm24Msg'), 'sonradan yazılan 22 korunur, not çıkmaz');
  // 24 / 30 saat uyarısı: yalnız ölçüt hücresi; tam 24 boyanmaz
  ev(`S.norm.gorevler[${tr}].olcut = 26; S.norm.gorevler[${mat}].olcut = 32; S.norm.gorevler[${fen}].olcut = 24; S.norm.gorevler[${sabit}].olcut = 40; touch(); go('norm')`);
  const hucre = (i) => q(`[data-path="norm.gorevler.${i}.olcut"]`).closest('td');
  ok(hucre(tr).classList.contains('nk-24') && !hucre(tr).classList.contains('nk-30') && hucre(tr).title === 'Haftalık 24 saatin üzerinde', '26 saat: sarı, “Haftalık 24 saatin üzerinde”');
  ok(hucre(mat).classList.contains('nk-30') && !hucre(mat).classList.contains('nk-24') && hucre(mat).title === 'Haftalık 30 saat ve üzeri', '32 saat: kırmızı, “Haftalık 30 saat ve üzeri” (11.12.2026: 30 ve üzeri kırmızı)');
  ok(!hucre(fen).classList.contains('nk-24') && !hucre(fen).classList.contains('nk-30'), 'tam 24 boyanmaz');
  ok(!hucre(sabit).classList.contains('nk-24') && !hucre(sabit).classList.contains('nk-30'), '“Şube” yöntemli görev (40) boyanmaz');
  ok(w.getComputedStyle(hucre(tr).querySelector('input')).backgroundColor !== w.getComputedStyle(hucre(fen).querySelector('input')).backgroundColor, 'boyalı hücrenin rengi farklı');
  ev(`go('baslangic')`);
  const bas = q('#v-baslangic').textContent;
  ok(bas.indexOf('ölçütü 30 ve üzerinde: Matematik') >= 0 && bas.indexOf('ölçütü 24’ün üzerinde: Türkçe') >= 0, 'Başlangıç uyarı listesinde 24 / 30 satırları');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nNORM KADRO 24 SAAT TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
