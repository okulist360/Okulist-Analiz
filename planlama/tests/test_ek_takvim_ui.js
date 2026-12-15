// Ek ders / takviye saat ücreti takvimi (karar 09.12.2026)
// netleştirme: girilen ücret
// bütçe yılından önceki Aralık ücretidir, artış 6 ayda bir (Ocak, Temmuz), Ocak BY × (1 + enf / 2), sonraki her Temmuz / Ocak × (1 + enf2 / 2),
// her basamakta tam TL. Kayıtlı çalışma yeni kurala geçer; elle dönem ücretleri kalkar; kişiye özel ek ders ücreti de aynı takvimle artar.
// Elle hesap (186 TL, %29,5 / %40): 186 × 1,1475 = 213,435 → 213; × 1,2 = 255,6 → 256; 307,2 → 307; 368,4 → 368; 441,6 → 442.
//                     (650 TL):  745,875 → 746; 895,2 → 895; 1074; 1288,8 → 1289; 1546,8 → 1547.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state;
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
setTimeout(() => {
  ev('ACT.reset()');
  ok(J('[S.params.ekTakvim, S.params.ekArtis, S.params.ekUcret, S.params.enflasyon, S.params.enflasyon2]').join('/') === 'enflasyon//186/0.27/0.4',
    'yeni çalışma takvim kuralıyla açılır; artış oranı alanı boş (186 TL, %27 / %40)');
  ev('ACT.sample()');   // örnek veride personel var; elle hesabın varsayımları yazılır
  ok(ev('S.params.ekTakvim') === 'enflasyon', 'örnek veri de takvim kuralıyla');
  ev('Object.assign(S.params, { enflasyon: 0.295, enflasyon2: 0.4, ekUcret: 186, takUcret: 650 }); touch();');
  ok(J('R.derived.ucretTakvim.ek').join() === '213,256,307,368,442', 'ek ders: Oca 213, Tem 256, Oca 307, Tem 368, Oca 442 (' + J('R.derived.ucretTakvim.ek') + ')');
  ok(J('R.derived.ucretTakvim.tak').join() === '746,895,1074,1289,1547', 'takviye 650: 746 / 895 / 1.074 / 1.289 / 1.547 (' + J('R.derived.ucretTakvim.tak') + ')');
  ok(J('R.derived.ekUcret[2]') === 256 && J('R.derived.takUcret[2]') === 895, 'bütçe yılının Aralık ücreti (yıl devrinde yeni “mevcut”): 256 / 895');
  ok(Math.abs(J('R.derived.ekUcret[1]') - (4 * 256 + 6 * 307 + 2 * 368) / 12) < 1e-9, 'bütçe yılı (Eylül–Ağustos) ortalaması: (4 × 256 + 6 × 307 + 2 × 368) / 12');
  // bordro: 1. ay bütçe yılının Ocak'ı; 1–6 → 213, 7–12 → 256, 13–18 → 307, 19–20 → 368 (personel sınıfının zam ayına bağlı değil)
  const i = ev('S.personel.findIndex((p, k) => !E.blank(p.ad) && R.pers[k].active)');
  const ay = J(`R.bordro[${i}].map((r) => r.ekU)`), tay = J(`R.bordro[${i}].map((r) => r.takU)`);
  const bek = [...Array(6).fill(213), ...Array(6).fill(256), ...Array(6).fill(307), 368, 368];
  ok(ay.join() === bek.join(), 'bordro ek ders ücreti ay ay: Oca–Haz 213, Tem–Ara 256 (Eylül–Aralık dahil), Oca–Haz 307, Tem–Ağu 368');
  ok(tay[8] === 895 && tay[12] === 1074 && tay[19] === 1289, 'bordro takviye ücreti: Eylül 895, Ocak 1.074, Ağustos 1.289');
  // kişiye özel ek ders ücreti de aynı takvimle
  ev(`S.personel[${i}].ozelEkDers = 300; touch();`);
  const oz = J(`R.bordro[${i}].map((r) => r.ekU)`);
  // 300 × 1,1475 = 344,25 → 344; × 1,2 = 412,8 → 413; 495,6 → 496; 595,2 → 595
  ok(oz[0] === 344 && oz[8] === 413 && oz[12] === 496 && oz[19] === 595, 'kişiye özel 300 TL: 344 / 413 / 496 / 595 (' + [oz[0], oz[8], oz[12], oz[19]] + ')');
  const n = J('yearRollover(S, R)');
  ok(n.params.ekUcret === 256 && n.params.takUcret === 895 && n.personel[i].ozelEkDers === 413 && n.params.ekTakvim === 'enflasyon',
    'yıl devri: mevcut ücretler Aralık ücretine geçer (256 / 895; kişiye özel 413)');
  // ekran: artış oranı ve elle dönem ücreti alanları yok, hesaplanan tablo var
  ev(`go('varsayim')`);
  const d = w.document;
  ok(!d.querySelector('[data-path="params.ekArtis"]') && !d.querySelector('[data-path="params.takArtis"]') && !d.querySelector('[data-path="params.ekUcretYeni"]') && !d.querySelector('[data-path="params.ekUcretSonraki"]'),
    'Varsayımlar: artış oranı ve elle dönem ücreti alanları kaldırıldı');
  const tb = d.querySelector('#ekTakvimTablo');
  ok(tb && /Ocak 2027/.test(tb.textContent) && /Temmuz 2028/.test(tb.textContent) && /1\.547/.test(tb.textContent) && /442/.test(tb.textContent),
    'Varsayımlar: Ocak / Temmuz ücret tablosu (Ocak 2027 … Ocak 2029)');
  ok(d.querySelectorAll('[data-path="params.ekUcret"]').length >= 1 && /2026 Aralık/.test(d.body.textContent), 'mevcut ücret alanı “2026 Aralık” diye adlandırıldı');
  // kayıtlı (eski kurallı) çalışma açılışta geçer
  const s = JSON.parse(JSON.stringify(eski)); s.params.ekUcretYeni = 230;
  ev(`loadObj(${JSON.stringify(s)})`);
  ok(J('[S.params.ekTakvim, S.params.ekArtis, S.params.ekUcretYeni]').join('/') === 'enflasyon//', 'kayıtlı çalışma yeni kurala geçti; eski artış oranı ve elle ücret silindi');
  ev(`go('baslangic')`);
  ok(!!d.querySelector('#ekTakvimMsg'), 'Başlangıç’ta “ek ders ücreti artık enflasyon tahminlerinden” notu');
  ok(J('R.derived.ucretTakvim.ek[0]') === Math.round(180 * (1 + J('S.params.enflasyon') / 2)), 'kayıtlı çalışmanın ücreti kendi enflasyon tahmininden (180 TL)');
  ev('ACT.reset()'); ev(`go('baslangic')`);
  ok(!d.querySelector('#ekTakvimMsg'), 'yeni çalışmada not yok');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nEK DERS TAKVİMİ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
