// İkinci zam zam ayına bağlı (karar 09.12.2026)
// Genelleme: 20 aylık bordro penceresinde (Ocak BY … Ağustos BY+1) ikinci zam ayı varsa (Ocak–Ağustos) iki artış,
// yoksa (Eylül–Aralık) tek; sınıfın sırasına değil zam ayına bakılır; kişiye özel zam ayı da aynı kurala uyar.
// Elle hesap: asgari ücret 20.000 → 25.000 → 30.000: bütçe yılı artışı %25, sonraki %20; mevcut net 30.000 → yeni 37.500;
// iki artışta bir sonraki 37.500 × 1,2 = 45.000; tek artışta 37.500.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
setTimeout(() => {
  ev('ACT.sample()');
  ok(ev('S.params.artisKurali') === 'zamAyi', 'örnek veri zam ayı kuralıyla');
  ev(`Object.assign(S.params, { asgOcak0: 20000, asgOcak1: 25000, asgOcak2: 30000 }); S.params.sinif.forEach((s) => { s.ekPuan = 0; });
      S.params.sinif[0].zamAyi = 'Eylül'; S.params.sinif[1].zamAyi = 'Eylül'; S.params.sinif[2].zamAyi = 'Ocak'; touch();`);
  const i = ev(`S.personel.findIndex((p, k) => !E.blank(p.ad) && R.pers[k].active && p.tur === 'Kadrolu')`);
  ok(i >= 0, 'örnekte etkin kadrolu personel var');
  const kur = (sinif, ozel) => {
    ev(`Object.assign(S.personel[${i}], { sinif: ${JSON.stringify(sinif)}, zamAyiOverride: ${JSON.stringify(ozel || '')}, mevcutNet: 30000,
        yeniNetOverride: null, sonrakiNetOverride: null }); touch();`);
    return J(`[R.pers[${i}].S, R.pers[${i}].T, R.bordro[${i}].map((r) => r.AD)]`);
  };
  // İdari, Eylül: tek artış (önceki hata: ikinci oran gösteriliyor ve bir sonraki net hesaplanıyordu)
  let [S_, T_, ad] = kur('İdari personel');
  ok(S_ === 37500 && T_ === 37500, `İdari – Eylül: yeni 37.500, bir sonraki 37.500 (tek artış) (${S_} / ${T_})`);
  ok(ad.indexOf(3) < 0 && ad[7] === 1 && ad[8] === 2 && ad[19] === 2, 'İdari – Eylül: bordroda Eylül BY\'den Ağustos BY+1\'e yeni net');
  ok(J('R.derived.artisOranGoster[1]') === '— (tek zam)' && J('R.derived.artisOran[1]') === null, 'Varsayımlar: İdari sonraki artış oranı “— (tek zam)”');
  // İdari, Ocak: iki farklı oran
  ev(`S.params.sinif[1].zamAyi = 'Ocak'; touch();`);
  [S_, T_, ad] = kur('İdari personel');
  ok(S_ === 37500 && T_ === 45000, `İdari – Ocak: yeni 37.500 (%25), bir sonraki 45.000 (%20) (${S_} / ${T_})`);
  ok(ad[0] === 2 && ad[11] === 2 && ad[12] === 3 && ad[19] === 3, 'İdari – Ocak: Ocak BY yeni net, Ocak BY+1 bir sonraki net');
  ok(Math.abs(J('R.derived.artisOran[1]') - 0.2) < 1e-12 && Math.abs(J('R.derived.artisOran1[1]') - 0.25) < 1e-12, 'Varsayımlar: İdari %25 / %20');
  // Eğitim personeli de zam ayına bağlı (önceki hata: ilk sınıfa Ocak seçilse ikinci artış hiç verilmiyordu)
  [S_, T_] = kur('Eğitim personeli');
  ok(S_ === 37500 && T_ === 37500 && J('R.derived.artisOranGoster[0]') === '— (tek zam)', 'Eğitim – Eylül: tek artış');
  ev(`S.params.sinif[0].zamAyi = 'Ocak'; touch();`);
  [S_, T_, ad] = kur('Eğitim personeli');
  ok(S_ === 37500 && T_ === 45000 && ad[12] === 3, `Eğitim – Ocak: iki artış 37.500 / 45.000 (${S_} / ${T_})`);
  ev(`S.params.sinif[0].zamAyi = 'Eylül'; touch();`);
  // ara aylar: Ağustos iki artış (8 + 12 = 20), Ekim tek
  ev(`S.params.sinif[1].zamAyi = 'Ağustos'; touch();`);
  [S_, T_, ad] = kur('İdari personel');
  ok(T_ === 45000 && ad[19] === 3 && ad[18] === 2, 'Ağustos zammı: iki artış (Ağustos BY+1 bir sonraki net)');
  ev(`S.params.sinif[1].zamAyi = 'Ekim'; touch();`);
  [S_, T_] = kur('İdari personel');
  ok(T_ === 37500 && J('R.derived.artisOranGoster[1]') === '— (tek zam)', 'Ekim zammı: tek artış');
  // kişiye özel zam ayı
  [S_, T_, ad] = kur('Destek personeli', 'Eylül');
  ok(S_ === 37500 && T_ === 37500 && ad.indexOf(3) < 0, 'Destek sınıfı Ocak, kişiye özel Eylül: tek artış');
  [S_, T_] = kur('İdari personel', 'Ocak');
  ok(T_ === 45000, 'İdari sınıfı Ekim, kişiye özel Ocak: iki artış');
  // elle girilen bir sonraki net yine geçerli
  ev(`S.personel[${i}].sonrakiNetOverride = 40000; touch();`);
  ok(J(`R.pers[${i}].T`) === 40000, 'elle girilen “Bir sonraki net” korunur');
  // ekran
  ev(`go('varsayim')`);
  const metin = w.document.body.textContent;
  ok(metin.indexOf('— (tek zam)') >= 0 && metin.indexOf('yıllık sözleşme') < 0 && metin.indexOf('Kişiye özel zam ayı da aynı kurala uyar') >= 0,
    'Varsayımlar ekranı: “— (tek zam)” ve yeni açıklama; “yıllık sözleşme” notu yok');
  // yer (karar 09.12.2026): “Personel maaş artışı” Nakit akışı kartının üstünde, katlanan “Tüm parametreler” bölümünün dışında
  const kart = w.document.querySelector('#maasArtisKart'), nakitH = [...w.document.querySelectorAll('#v-varsayim .card > h2')].find((h) => h.textContent === 'Nakit akışı');
  ok(kart && !kart.closest('details') && nakitH && (kart.compareDocumentPosition(nakitH.parentNode) & w.Node.DOCUMENT_POSITION_FOLLOWING)
     && kart.querySelector('select[data-path="params.sinif.1.zamAyi"]') && w.document.querySelectorAll('select[data-path="params.sinif.1.zamAyi"]').length === 1,
     'Personel maaş artışı tablosu Nakit akışı’nın üstünde, “Tüm parametreler” dışında (tek kopya)');
  // “Diğer giderler” tek kopya (karar 09.12.2026: kopya kaldırıldı); hesap aynı
  const dg = () => [...w.document.querySelectorAll('#v-varsayim [data-path="params.digerGider.0.tutar"]')];
  ok(dg().length === 1 && !dg()[0].closest('details'), '“Diğer giderler” Varsayımlar’da tek kopya, “Tüm parametreler” dışında');
  const dgOnce = ev('R.derived.digerGiderToplam'), dgEski = ev('S.params.digerGider[0].tutar');
  dg()[0].value = '120000'; dg()[0].dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('S.params.digerGider[0].tutar') === 120000 && ev('R.derived.digerGiderToplam') === dgOnce - (Number(dgEski) || 0) + 120000 && ev('R.ig.top.diger') === ev('R.derived.digerGiderToplam'),
     'kalan tablodan girilen tutar hesaba girer (gider toplamı ve İşletme Giderleri “Diğer Giderler” satırı)');
  ev('S.params.digerGider[0].tutar = ' + JSON.stringify(dgEski === undefined ? null : dgEski) + '; touch();');
  // kayıtlı (parametresiz) çalışma yüklenince yeni kurala geçer
  const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state;
  delete eski.params.artisKurali;
  ok(ev(`kayittanYukle(${JSON.stringify(eski)}).params.artisKurali`) === 'zamAyi', 'kayıtlı (kuralsız) çalışma açılınca zam ayı kuralına geçer');
  ok(errors.length === 0, 'betik hatası yok' + (errors.length ? ': ' + errors.join(' | ') : ''));
  console.log(fail ? `\n${fail} test başarısız` : '\nZAM AYI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
