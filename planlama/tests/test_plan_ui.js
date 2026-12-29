const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
const ev = (c) => w.eval(c); let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const q = (s) => w.document.querySelector(s);
const opts = (s) => Array.from(q(s).options).map((o) => o.value).filter(Boolean);
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ev(`go('norm')`);
  // Tek tablo (istek 27.11.2026): plan seçim tablosu yok; yalnız 5. sınıf sütun başında program seçimi
  ok(ev('R.plan.toplam.every(t=>t===40)'), 'varsayılan planlarda tüm sınıflar 40 saat');
  ok(!q('[data-path="norm.plan.secim.0"]') && !q('[data-path="norm.plan.secim.6"]') && !!q('th [data-path="norm.plan.secim.5"]'),
     'plan seçim tablosu kalktı; yalnız 5. sınıf sütun başında program seçimi');
  ok(opts('[data-path="norm.plan.secim.5"]').length === 6 && opts('[data-path="norm.plan.secim.5"]')[5] === 'Okul Programı', '5. sınıf: 5 hazır program + Okul Programı');
  // İngilizce (satır 6) iki ayrı satır (11.12.2026): toplam “İngilizce – Türk öğretmen” hücresinden girilir; Native 0 iken Türk = toplam.
  // Yeşil (değiştirilebilen) İngilizce hücresi: Türk hücresinin gri olmadığı sınıf.
  ev(`S.norm.native.saat = [0, 0, 0, 0, 0, 0, 0, 0, 0]; buildAll(); touch(); go('norm')`);
  const d = (j, r) => { if (r !== 6) return q(`[data-path="norm.plan.duz.${j}.${r}"]`); const el = q(`[data-turk="${j}"]`); return el && !el.closest('td').classList.contains('gri') ? el : null; };
  const yaz = (j, r, v) => { const el = d(j, r); el.value = String(v); fire(el, 'input'); return el; };
  ok(d(0, 6) && !d(0, 0) && d(1, 6) && d(1, 8) && !d(1, 1) && !d(3, 6) && d(3, 8) && d(6, 6) && d(6, 4) && !d(6, 1) && d(8, 12),
     'yeşil hücreler yalnız değiştirilebilen derslerde (Anasınıfı İngilizce; 1. sınıf İngilizce + atölye; 3. sınıf atölye; 6. sınıf Fen + İngilizce; 8. sınıf Rehberlik)');
  yaz(0, 6, 8);
  ok(ev('R.plan.eff[0][6]') === 8 && ev('R.plan.eff[0][0]') === 17 && ev('R.plan.toplam[0]') === 40, 'Anasınıfı İngilizce 8 → Okul öncesi 17 (2 saat kendiliğinden düştü), toplam 40');
  yaz(0, 6, 12);
  ok(d(0, 6).classList.contains('ortakFark') && /^⚠ Sınır dışı ders: Ana Sınıfı – İngilizce 12 saat; izin verilen/.test(ev('R.plan.durum[0]')) && ev('R.plan.eff[0][6]') === 12 && ev('R.plan.toplam[0]') === 42,
     'Anasınıfı İngilizce 12 → açık sarı + Eğitim Birimi uyarısı; hesap 12 saatle (Okul öncesi 10 saatlik plandaki gibi, toplam 42) – 09.12.2026');
  yaz(0, 6, 6);
  yaz(1, 6, 10); yaz(1, 8, 2);
  ok(ev('R.plan.eff[1][10]') === 0 && ev('R.plan.eff[1][1]') === 10 && ev('R.plan.toplam[1]') === 40, '1. sınıf İngilizce 10 + Atölye 2 → Oyun 0, Türkçe 10, toplam 40');
  yaz(4, 8, 2);
  ok(ev('R.plan.eff[4][1]') === 8 && ev('R.plan.toplam[4]') === 40, '4. sınıf Atölye 2 → Türkçe 8, toplam 40');
  let s = q('[data-path="norm.plan.secim.5"]'); s.value = 'İngilizce Hazırlık 1'; fire(s, 'change');
  ok(ev('R.plan.eff[5][6]') === 15 && ev('R.plan.eff[6][6]') === 8 && ev('R.plan.toplam[5]') === 40, '5. sınıf İngilizce Hazırlık 1 → yalnız 5. sınıf değişti');
  yaz(5, 6, 14);
  ok(ev('R.plan.toplam[5]') === 39 && ev('R.plan.durum[5]') === '⚠ Toplam 39 saat (40 olmalı)', '5. sınıf İngilizce 14 → toplam 39, uyarı');
  const altTop = w.document.querySelectorAll('tr.tot [data-p="plan.toplam.5"]');
  ok(altTop.length > 0 && Array.from(altTop).every((x) => x.classList.contains('redc')), 'alt toplam hücresi kırmızı');
  yaz(5, 1, 6);
  ok(ev('R.plan.toplam[5]') === 40 && ev('R.plan.durum[5]') === '✔ Uygun' && ev('R.plan.ad[5]') === 'İngilizce Hazırlık 1 (değiştirildi)', 'Türkçe 6 → 40 tamam, plan “değiştirildi”');
  yaz(5, 1, 8);
  ok(d(5, 1).classList.contains('ortakFark') && /^⚠ Sınır dışı ders: .*8 saat; izin verilen/.test(ev('R.plan.durum[5]')), 'Türkçe 8 → izin verilen aralık dışı');
  s.value = 'Okul Programı'; fire(s, 'change');
  ok(ev('JSON.stringify(S.norm.plan.duz[5])') === '{}' && d(5, 1).value === '' && ev('R.plan.toplam[5]') === 37 && ev('R.plan.durum[5]') === '⚠ Toplam 37 saat (40 olmalı)',
     'program değişince eski değişiklikler silinir; Okul Programı 37 saat, uyarı');
  yaz(5, 1, 6); yaz(5, 2, 5); yaz(5, 6, 9);
  ok(ev('R.plan.toplam[5]') === 40 && ev('R.plan.durum[5]') === '✔ Okul programı', 'Okul Programı: Türkçe 6, Mat 5, İng 9 → 40 tamam');
  yaz(5, 6, 8);
  ok(ev('R.plan.toplam[5]') === 39 && ev('R.ozet.kontrol.find(x=>x.ad.indexOf("40 olmayan")>=0).v') === 1, 'İngilizce 8 → 39, Özet uyarısı');
  yaz(5, 6, 9);
  yaz(7, 1, 5); yaz(7, 2, 7);
  ok(ev('R.plan.eff[7][1]') === 5 && ev('R.plan.eff[7][2]') === 7 && ev('R.plan.toplam[7]') === 40, '7. sınıf 2. Program saatleri (Türkçe 5, Mat 7) elle → 40');
  yaz(7, 2, 9);
  ok(d(7, 2).classList.contains('ortakFark') && /^⚠ Sınır dışı ders: .*Matematik 9 saat; izin verilen 6–7$/.test(ev('R.plan.durum[7]')), '7. sınıf Matematik 9 → iki programın aralığı (6–7) dışında');
  yaz(7, 2, 6);
  ok(ev('R.plan.toplam[7]') === 39 && ev('R.plan.durum[7]') === '⚠ Toplam 39 saat (40 olmalı)', '7. sınıf Türkçe 5 + Mat 6 → 39, uyarı');
  const old = ev(`(function(){ const o = clone(S); o.norm.plan = { secim: 'İngilizce Hazırlık 2', okul: [6, 5, 4, 3, 9] }; return JSON.stringify(o); })()`);
  ev(`loadObj(JSON.parse(${JSON.stringify(old)}))`);
  ok(ev('S.norm.plan.secim[5]') === 'İngilizce Hazırlık 2' && ev('S.norm.plan.secim[6]') === '1. Program' && ev('Array.isArray(S.norm.plan.duz) && S.norm.plan.duz.length') === 9,
     'eski tek seçimli yedek yeni yapıya taşındı');
  const eski2 = ev(`(function(){ const o = clone(S); o.norm.plan = { secim: ['Sabit program','Sabit program','Sabit program','Sabit program','Sabit program','Akademik + İngilizce','2. Program','1. Program','1. Program'], okul: [5,5,4,3,7] }; return JSON.stringify(o); })()`);
  ev(`loadObj(JSON.parse(${JSON.stringify(eski2)}))`);
  ok(ev('R.plan.eff[0][0]') === 19 && ev('R.plan.eff[6][6]') === 7 && ev('R.plan.toplam.every(t=>t===40)'), 'eski kayıt: Anasınıfı eski sabit saatlerle, 6. sınıf 2. Program saatleriyle açılır');
  ev(`go('norm')`); ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'PLAN ARAYÜZ TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 500);
