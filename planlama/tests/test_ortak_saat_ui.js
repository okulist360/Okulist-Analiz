// Norm Kadro › Ders planı: Eğitim Birimi ortak saatlerinden farklı uygulama (istek 09.12.2026).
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
// İngilizce (satır 6) iki ayrı satır (11.12.2026): toplam “İngilizce – Türk öğretmen” hücresinden girilir (örnek veride Native 0 → Türk = toplam)
const hucre = (j, r) => (r === 6 ? q(`[data-turk="${j}"]`) : q(`[data-path="norm.plan.ozel.${j}.${r}"]`) || q(`[data-path="norm.plan.duz.${j}.${r}"]`));
const yaz = (el, v) => { el.value = String(v); el.dispatchEvent(new w.Event('input', { bubbles: true })); return el; };
setTimeout(() => {
  ev(`ACT.sample(); go('norm');`);
  const once = J('{ eff: R.plan.eff, toplam: R.plan.toplam, norm: R.norm.rows.map((r) => [r.G, r.H, r.P]), gider: R.ozet.topGider }');
  ok(!q('#ortakFarkMsg').textContent.trim() && !w.document.querySelector('#v-norm input.ortakFark'), 'belgedeki saatlere dokunulmadıkça uyarı ve sarı hücre yok');
  ok(J('R.plan.fark').every((f) => f.length === 0), 'fark listesi boş');
  // 3. sınıf Matematik (gri, belgedeki sabit saat) 1 saat artırılır
  const r = J('PLAN_LIB_DATA.courses').findIndex((c) => /^Matematik/.test(c)), j = 3;
  const el = hucre(j, r), belge = once.eff[j][r];
  ok(el && el.classList.contains('pdoz') && el.value === '' && el.placeholder.replace(/\D/g, '') === String(belge), `gri hücre (3. sınıf Matematik, belgede ${belge} saat) girişe açık; boşken belgedeki saati gösterir`);
  // Matematik'i okutan görev (İlkokul 1–4 sütunu)
  const okutan = ev(`S.norm.cizelge[${r}].okutan2`), gi = J('S.norm.gorevler.map((g) => g.ad)').indexOf(okutan);
  yaz(el, belge + 1);
  ok(ev(`R.plan.eff[${j}][${r}]`) === belge + 1 && ev(`R.plan.toplam[${j}]`) === once.toplam[j] + 1, `hesap yeni saatle: ${belge} → ${belge + 1}, alt toplam ${once.toplam[j]} → ${once.toplam[j] + 1}`);
  ok(ev(`R.plan.durum[${j}]`).indexOf('40 olmalı') >= 0, '“40 olmalı” denetimi aynen: ' + ev(`R.plan.durum[${j}]`));
  const subeJ = ev(`Number(document.querySelector('[data-p="og.${j}.sube"]') ? document.querySelector('[data-p="og.${j}.sube"]').textContent : 0)`);
  const gNorm = J(`R.norm.rows[${gi}]`).G, dG = gNorm - once.norm[gi][0];
  ok(gi >= 0 && dG > 0 && Math.abs(dG - subeJ) < 1e-9, `elle: ${okutan} norm haftalık saati ${once.norm[gi][0]} → ${gNorm} (+1 saat × ${subeJ} şube)`);
  ok(el.classList.contains('ortakFark'), 'değiştirilen hücre açık sarı');
  const msg = q('#ortakFarkMsg').textContent;
  ok(/Eğitim Birimi ortak saatlerinden farklı bir uygulama yapıldı/.test(msg) && /Eğitim Birimi ile görüşülmesi gerekir/.test(msg) && msg.indexOf('3. Sınıf – Matematik') >= 0 && msg.indexOf(`ortak ${belge} → ${belge + 1}`) >= 0,
     'tablonun üstünde uyarı ve fark listesi: ' + msg.slice(0, 160));
  ok(J('S.norm.plan.ozel[3]')[r] === belge + 1, 'değer S.norm.plan.ozel’de saklanır');
  // aynı değeri yazmak fark sayılmaz; boşaltınca belgeye döner
  yaz(el, belge);
  ok(!el.classList.contains('ortakFark') && J('R.plan.fark[3]').length === 0, 'belgedeki saatin aynısı yazılırsa sarı yok');
  yaz(el, '');
  ok(ev(`R.plan.eff[${j}][${r}]`) === belge && !el.classList.contains('ortakFark') && !q('#ortakFarkMsg').textContent.trim() && JSON.stringify(J('R.norm.rows.map((r) => [r.G, r.H, r.P])')) === JSON.stringify(once.norm),
     'boşaltınca belgedeki saate döner; sarı ve uyarı kalkar, norm kadro ilk hâliyle aynı');
  // yeşil hücre aralık dışı: Anasınıfı İngilizce 12 (aralık 6–10) → hesaba girer, sarı + uyarı
  const ing = hucre(0, 6);
  yaz(ing, 12);
  ok(ev('R.plan.eff[0][6]') === 12 && ing.classList.contains('ortakFark') && !ing.classList.contains('bad') && q('#ortakFarkMsg').textContent.indexOf('Ana Sınıfı') >= 0, 'yeşil hücrede aralık dışı (Anasınıfı İngilizce 12) hesaba girer, açık sarı ve uyarıda');
  yaz(ing, '');
  ok(J('R.plan.fark').every((f) => f.length === 0) && JSON.stringify(J('R.plan.eff')) === JSON.stringify(once.eff) && ev('R.ozet.topGider') === once.gider, 'hepsi boşalınca hesap ve görünüm ilk hâliyle birebir');
  // kayıtlı çalışma (ozel alanı yok) değişmeden açılır; ozel'li çalışma farkıyla açılır
  const k = J('S'); delete k.norm.plan.ozel;
  ev(`loadObj(${JSON.stringify(k)}); go('norm');`);
  ok(ev('Array.isArray(S.norm.plan.ozel) && S.norm.plan.ozel.length') === 9 && JSON.stringify(J('R.plan.eff')) === JSON.stringify(once.eff), 'eski kayıtlı çalışma değişmeden açılır');
  k.norm.plan.ozel = Array.from({ length: 9 }, () => ({})); k.norm.plan.ozel[3][r] = belge + 2;
  ev(`loadObj(${JSON.stringify(k)}); go('norm');`);
  ok(ev(`R.plan.eff[3][${r}]`) === belge + 2 && hucre(3, r).classList.contains('ortakFark') && /Eğitim Birimi/.test(q('#ortakFarkMsg').textContent), 'değişiklikli çalışma yüklenince sarı ve uyarı görünür');
  const sh = ev('normShareHtml(false)');
  ok(sh.indexOf('Eğitim Birimi ile görüşülmesi gerekir') > 0 && sh.indexOf(`ortak ${belge} → ${belge + 2}`) > 0 && sh.indexOf('<script') < 0, 'salt okunur paylaşım dosyasında da uyarı ve fark listesi');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nORTAK SAAT UYARISI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
