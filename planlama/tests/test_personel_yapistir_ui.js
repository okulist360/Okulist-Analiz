// Personel tablosuna Excel'den yapıştırma: her sütunun değeri kendi başlığının altındaki kutuya yazılır. Sütun, sırasıyla değil BAŞLIK ADIYLA aranır. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const w = new JSDOM(fs.readFileSync(process.env.SAYFA || path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: new VirtualConsole() }).window;
w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), norm = (s) => s.replace(/\s+/g, ' ').trim();
// [başlık, alan, yapıştırılan yazı, beklenen değer]
const SUTUN = [[/^Ad soyad$/, 'ad', 'Hay.. Kişi..', 'Hay.. Kişi..'], [/^Personel sınıfı$/, 'sinif', 'Eğitim personeli', 'Eğitim personeli'], [/^Görev \/ branş$/, 'gorev', 'Türkçe Öğretmeni', 'Türkçe Öğretmeni'], [/^Çalışma türü$/, 'tur', 'Kadrolu', 'Kadrolu'],
  [/^Maliyet dağıtımı$/, 'dagitim', 'Ortaokul', 'Ortaokul'], [/^Anaokulu %$/, 'pay.0', '10', 10], [/^İlkokul %$/, 'pay.1', '20', 20], [/^Ortaokul %$/, 'pay.2', '70', 70], [/^Maaşa dahil ders saati/, 'maasaDahil', '21', 21], [/^Ek ders saati \(Haftalık\)$/, 'ekDers', '3', 3],
  [/^Nöbet/, 'nobet', '2', 2], [/^Takviye ders saati/, 'takviyeSaat', '4', 4], [/^MEVCUT NET MAAŞ$/, 'mevcutNet', '51000', 51000], [/ders saati net ücreti$/, 'ucretliSaat', '510', 510], [/Kişiye özel ek ders ücreti/, 'ozelEkDers', '310', 310], [/^Diğer aylık ek ödeme/, 'digerEk', '1100', 1100],
  [/^Emekli mi\?$/, 'emekli', 'Emekli', 'Emekli'], [/^Zam ayı \(elle\)$/, 'zamAyiOverride', 'Ocak', 'Ocak'], [/^Zam sayısı \(elle\)$/, 'zamSayisiOverride', 'Tek zam', 'Tek zam'], [/^.*net maaş \(elle\)$/, 'yeniNetOverride', '61000', 61000], [/net maaş \(elle\)$/, 'sonrakiNetOverride', '71000', 71000],
  [/^Aylık kira/, 'kira', '9000', 9000], [/^Kira artış ayı$/, 'kiraAy', 'Mart', 'Mart'], [/^Kira brüte dahil mi\?$/, 'kiraBrut', 'Brüte dahil', 'Brüte dahil'], [/^Başladığı ay/, 'basAy', 'Kasım', 'Kasım'], [/^Çalışma oranı/, 'calismaOran', '%50', 0.5], [/^Hazırlık ödeneği$/, 'odenek', 'Var', 'Var'],
  [/^Hazırlık ödeneği tutarı/, 'odenekTutar', '4200', 4200], [/^Hazırlık ödeneği oranı/, 'odenekOran', '%75', 0.75]];
const oku = (p, a) => a.split('.').reduce((x, k) => (x === null || x === undefined ? x : x[k]), p);
setTimeout(() => {
  for (const n of [0, 1, 3]) for (const acik of [false, true]) {
    ev(`ACT.sample(); S.params.gorevDisi = ${JSON.stringify([...Array(n)].map((_, i) => ({ id: 'g' + i, ad: 'Hayali görev ' + (i + 1), katsayi: 1 })))}; buildAll(); touch(); go('personel')`);
    const adv = w.document.querySelector('#advp'); if (adv.checked !== acik) adv.click();
    const bas = [...w.document.querySelectorAll('#tblpers thead tr:first-child th')].map((x) => norm(x.textContent)).slice(1), yer = {}, alan = SUTUN.map((x) => x.slice());
    let g = 0; bas.forEach((b, i) => { if (/^Ders dışı görev/.test(b)) { alan.push([null, 'gorevSaat.g' + g, String(5 + g), 5 + g]); yer['gorevSaat.g' + g] = i; g++; return; } const s = SUTUN.find((x) => yer[x[1]] === undefined && x[0].test(b)); if (s) yer[s[1]] = i; });
    const eksik = alan.filter((x) => yer[x[1]] === undefined).map((x) => x[1]), girdi = w.document.querySelectorAll('#tblpers tbody tr:first-child [data-path]').length;
    const satir = (tur) => bas.map((_, i) => { const s = alan.find((x) => yer[x[1]] === i); return !s ? '' : s[1] === 'tur' ? tur : s[2]; });
    const r0 = ev('S.personel.findIndex((p) => !p.ad)'), yanlis = [];
    [['Kadrolu', 0], ['Ders Saat Ücretli', 1]].forEach(([tur, k]) => {
      const r = r0 + k; ev(`Object.assign(S.personel[${r}], { sinif: 'Eğitim personeli', tur: ${JSON.stringify(tur)} }); buildAll(); touch(); go('personel')`);
      ev(`pasteGrid('pers', ${r}, 0, ${JSON.stringify(satir(tur).join('\t'))})`); const p = J(`S.personel[${r}]`);
      alan.forEach(([, a, , v]) => { const b = a === 'tur' ? tur : v, o = oku(p, a); if ((o === undefined ? null : o) !== b) yanlis.push(`${bas[yer[a]]}: ${JSON.stringify(o)} (beklenen ${JSON.stringify(b)})`); });
    });
    // satırın ortasından başlayan yapıştırma: “Aylık kira”dan “Başladığı ay”a
    const r = r0 + 2, a0 = yer.kira, kes = satir('Kadrolu').slice(a0, yer.basAy + 1); const hucre = [...w.document.querySelectorAll(`#tblpers tbody tr`)][r].children[a0 + 1].querySelector('[data-c]');
    ev(`pasteGrid('pers', ${r}, ${hucre.dataset.c}, ${JSON.stringify(kes.join('\t'))})`); const q = J(`S.personel[${r}]`);
    ['kira', 'kiraAy', 'kiraBrut', 'basAy'].forEach((a) => { const b = alan.find((x) => x[1] === a)[3]; if (q[a] !== b) yanlis.push(`ortadan ${a}: ${JSON.stringify(q[a])}`); });
    ok(!eksik.length && girdi === alan.length && !yanlis.length, `${n} görev, gelişmiş sütunlar ${acik ? 'açık' : 'kapalı'}: ${alan.length} sütunun hepsi kendi başlığının altında ${eksik.concat(yanlis).slice(0, 9).join('; ')}`);
  }
  if (fail) { console.log('KALDI:', fail); process.exit(1); }
  console.log('PERSONEL TABLOSUNA YAPIŞTIRMA TESTLERİ GEÇTİ'); process.exit(0);
}, 250);
