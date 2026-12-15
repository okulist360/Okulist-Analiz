// Kişiye özel zam sayısı (karar 14.12.2026):
// Gelişmiş sütunlar › “Zam sayısı (elle)” – boş (kural), Tek zam, İki zam.
// Elle hesap: asgari ücret 20.000 → 25.000 → 30.000; mevcut net 30.000 → yeni 37.500; iki zamda bir sonraki 37.500 × 1,2 = 45.000; tek zamda 37.500.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const yeniPencere = (kayit, anahtar) => {
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { if (kayit) win.localStorage.setItem(anahtar || 'kucret_planlama_v1', kayit); } });
  dom.window.confirm = () => true; dom.window.alert = () => {};
  return dom.window;
};
let w = yeniPencere();
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
setTimeout(() => {
  ev('ACT.sample()');
  ev(`Object.assign(S.params, { asgOcak0: 20000, asgOcak1: 25000, asgOcak2: 30000 }); S.params.sinif.forEach((s) => { s.ekPuan = 0; s.zamAyi = 'Eylül'; }); touch();`);
  const i = ev(`S.personel.findIndex((p, k) => !E.blank(p.ad) && R.pers[k].active && p.tur === 'Kadrolu')`);
  ok(i >= 0, 'örnekte etkin kadrolu personel var');
  const kur = (ay, sayi) => {
    ev(`Object.assign(S.personel[${i}], { sinif: 'Eğitim personeli', zamAyiOverride: ${JSON.stringify(ay || '')}, zamSayisiOverride: ${JSON.stringify(sayi || '')},
        mevcutNet: 30000, yeniNetOverride: null, sonrakiNetOverride: null }); touch();`);
    return J(`[R.pers[${i}].S, R.pers[${i}].T, R.bordro[${i}].map((r) => r.AD), R.pers[${i}].uyari]`);
  };
  // boş: bugünkü kural (Ocak iki zam, Eylül tek zam) – eski sonuçla aynı
  let [S_, T_, ad, uy] = kur('Ocak');
  ok(S_ === 37500 && T_ === 45000 && ad[12] === 3, `boş + Ocak: kural aynen, iki zam (${S_} / ${T_})`);
  ok(uy.indexOf('(elle)') < 0, 'boş seçimde uyarı sütununa zam satırı eklenmez');
  [S_, T_] = kur('Eylül');
  ok(S_ === 37500 && T_ === 37500, `boş + Eylül: kural aynen, tek zam (${S_} / ${T_})`);
  // Ocak + Tek zam: T = S, bordroda 3. dönem S ile aynı
  [S_, T_, ad, uy] = kur('Ocak', 'Tek zam');
  const bm = J(`R.bordro[${i}].map((r) => r.AD)`);
  ok(S_ === 37500 && T_ === 37500, `Ocak + Tek zam: bir sonraki net = yeni net (${S_} / ${T_})`);
  ok(ad[0] === 2 && ad[19] >= 2, 'Ocak + Tek zam: Ocak BY\'den itibaren yeni net (3. dönem tutarı yeni netle aynı)');
  ok(uy.indexOf('Zam: Ocak, tek zam (elle).') >= 0, `Kontrol ve uyarılar: “Zam: Ocak, tek zam (elle).” (${uy})`);
  // Eylül + İki zam: T > S
  [S_, T_, , uy] = kur('Eylül', 'İki zam');
  ok(S_ === 37500 && T_ === 45000, `Eylül + İki zam: bir sonraki net yeni netin üstünde (${S_} / ${T_})`);
  ok(uy.indexOf('Zam: Eylül, iki zam (elle).') >= 0, 'Kontrol ve uyarılar: “Zam: Eylül, iki zam (elle).”');
  ok(uy.indexOf('İkinci zam bütçe dönemine düşmez, maliyete etkisi yok.') >= 0, 'Eylül + İki zam: ikinci zam bütçe dönemine düşmez notu');
  [, , , uy] = kur('Ocak', 'İki zam');
  ok(uy.indexOf('bütçe dönemine düşmez') < 0, 'Ocak + İki zam: not yok (ikinci zam dönem içinde)');
  // elle yazılan net her şeyin üstünde
  ev(`S.personel[${i}].zamSayisiOverride = 'Tek zam'; S.personel[${i}].sonrakiNetOverride = 50000; touch();`);
  ok(ev(`R.pers[${i}].T`) === 50000, 'elle yazılan bir sonraki net, Tek zam seçiminin üstünde');
  ev(`S.personel[${i}].sonrakiNetOverride = null; touch();`);
  // ders saat ücretli: Tek zam saat ücretinde de T = S
  ev(`S.params.ucretliZam = 'zam'; Object.assign(S.personel[${i}], { tur: 'Ders Saat Ücretli', ucretliSaat: 400, maasaDahil: 10, zamAyiOverride: 'Ocak', zamSayisiOverride: 'Tek zam' }); touch();`);
  ok(ev(`R.pers[${i}].ucretliZam`) && ev(`R.pers[${i}].T`) === ev(`R.pers[${i}].S`) && ev(`R.pers[${i}].S`) > 400, 'ders saat ücretli + Tek zam: saat ücretinde de bir sonraki = yeni');
  ev(`S.personel[${i}].zamSayisiOverride = 'İki zam'; touch();`);
  ok(ev(`R.pers[${i}].T`) > ev(`R.pers[${i}].S`), 'ders saat ücretli + İki zam: ikinci artış var');
  ev(`Object.assign(S.personel[${i}], { tur: 'Kadrolu', zamAyiOverride: 'Ocak', zamSayisiOverride: 'Tek zam' }); touch();`);
  // arayüz: sütun ve bordro bilgi satırı
  ev(`go('personel')`);
  const sec = w.document.querySelector(`select[data-path="personel.${i}.zamSayisiOverride"]`);
  ok(!!sec && [...sec.options].map((o) => o.textContent).join('|') === '|Tek zam|İki zam', 'Personel › Gelişmiş sütunlar: “Zam sayısı (elle)” seçimi (boş / Tek zam / İki zam)');
  const secim = (v) => { sec.value = v; sec.dispatchEvent(new w.Event('change', { bubbles: true })); };
  secim('İki zam');
  ok(ev(`S.personel[${i}].zamSayisiOverride`) === 'İki zam' && ev(`R.pers[${i}].T`) > ev(`R.pers[${i}].S`), 'ekrandan “İki zam” seçilince kayda ve hesaba geçer');
  secim('Tek zam');
  ok(ev(`S.personel[${i}].zamSayisiOverride`) === 'Tek zam' && ev(`R.pers[${i}].T`) === ev(`R.pers[${i}].S`), 'ekrandan “Tek zam” seçilince bir sonraki net = yeni net');
  ok([...w.document.querySelectorAll('#tblpers thead th')].some((t) => t.textContent.trim() === 'Zam sayısı (elle)'), 'sütun başlığı “Zam sayısı (elle)”');
  ev(`go('bordro')`);
  const bs = w.document.querySelector('#bordroSel');
  if (bs) { bs.value = String(i); bs.dispatchEvent(new w.Event('change', { bubbles: true })); }
  const bilgi = w.document.querySelector('#bordroInfo').textContent;
  ok(/zam ayı: Ocak · tek zam \(elle\)/.test(bilgi), `bordro bilgi satırında zam sayısı (${bilgi})`);
  // kaydedip yeniden açınca korunur
  const anahtar = ev('STORE_KEY'), kayit = ev('JSON.stringify(S)');      // saveSoon'un yazdığı kayıt
  ok(!!kayit && kayit.indexOf('"zamSayisiOverride":"Tek zam"') >= 0, 'kayıtta alan var');
  w = yeniPencere(kayit, anahtar);
  setTimeout(() => {
    ok(ev(`S.personel[${i}].zamSayisiOverride`) === 'Tek zam' && ev(`R.pers[${i}].T`) === ev(`R.pers[${i}].S`), 'yeniden açınca seçim ve sonucu korunur');
    // alanı olmayan kayıtlı çalışma: boş sayılır
    ok(ev(`kayittanYukle(${JSON.stringify(JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state)}).personel.every((p) => !p.zamSayisiOverride)`),
       'alanı olmayan eski kayıt: zam sayısı boş (kural)');
    ok(errors.length === 0, 'betik hatası yok' + (errors.length ? ': ' + errors.join(' | ') : ''));
    console.log(fail ? `\n${fail} test başarısız` : '\nZAM SAYISI TESTLERİ GEÇTİ');
    process.exit(fail ? 1 : 0);
  }, 400);
}, 400);
