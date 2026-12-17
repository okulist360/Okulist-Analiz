// Norm Kadro: dışarı al / içeri al (karar 11.12.2026
// seçimi “Planlama dosyası”). Dosyada personel adı, ücret, birim maliyet YOK; eğitim birimi boş planlama
// dosyasında çalışır; ana çalışmaya alınınca yalnız norm kadro değişir (özet + onay, Geri al); bozuk dosya hiçbir şey yazmaz.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window;
let sonOnay = '', onayCevap = true, sonUyari = '';
w.confirm = (m) => { sonOnay = String(m); return onayCevap; }; w.alert = (m) => { sonUyari = String(m); };
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const yaz = (sec, v, t) => { const el = q(sec); el.value = v; fire(el, t || 'input'); return el; };
const NORM = 'JSON.stringify(S.norm)', DIGER = 'JSON.stringify({ p: S.personel, u: S.ucret, o: S.ogr, pr: S.params, m: S.meta, ig: S.ig })';
setTimeout(() => {
  // 1) ana çalışma: örnek veri; dışarı al
  ev(`ACT.sample(); S.personel[0].ad = 'Zey.. Örn..'; S.personel[1].ad = 'Hayali Kişi Adı'; touch(); go('norm');`);
  ok(!!q('[data-act="nk-disari"]') && !!q('[data-act="nk-iceri"]') && !!q('#nkDosya'), 'Norm Kadro sayfasında “Norm kadroyu dışarı al” ve “Norm kadroyu içeri al” düğmeleri');
  const anaS = J('S'), anaG = J('R.norm.rows.map((r) => r.G)'), anaSube = J('R.og.map((o) => o.sube)'), anaOgr = J('R.og.map((o) => o.R)');
  const o = J('normDisariVeri()'), metin = JSON.stringify(o);
  ok(o.tur === 'norm_kadro_calismasi' && o.surum === 1 && o.okul === 'Örnek Okul' && o.butceYili === anaS.meta.butceYili, 'dosya türü, sürüm, kurum ve bütçe yılı');
  // örnek verideki personel “adları” görev adlarıdır (Müdür, Aşçı …); denetim hayali iki adla yapılır
  ok(['Zey.. Örn..', 'Hayali Kişi Adı'].every((a) => metin.indexOf(a) < 0) && !o.gorevler.some((g) => g.ad === 'Zey.. Örn..'), 'personel adı yok (hayali iki ad dosyada değil)');
  ok(o.gorevler.every((g) => JSON.stringify(Object.keys(g)) === JSON.stringify(['ad', 'grup', 'yontem', 'olcut', 'dagitim', 'kalem', 'kapatma'])) && metin.indexOf('"birim"') < 0, 'görevlerde yalnız ad, grup, yöntem, ölçüt, dağıtım, ücret kalemi, kapatma (birim maliyet yok)');
  ok(['personel', 'ucret', 'params', 'ig', 'mevcutNet', 'maas'].every((k) => metin.indexOf(`"${k}"`) < 0), 'ücret, maaş, personel ve gider alanı yok');
  ok(o.ogr.every((x, j) => x.ogrenci === anaOgr[j] && x.sube === anaSube[j]), 'öğrenci ve şube sayıları (bilgi) planla aynı');
  // 2) eğitim birimi: boş planlama dosyasında içeri al → norm kadro çalışması
  ev(`loadObj(clone(DEFAULTS))`);
  ok(ev(`normIceAl(${metin})`) === 'calisma' && /Norm kadro çalışması açılsın mı/.test(sonOnay), 'boş dosyada içeri al → “Norm kadro çalışması açılsın mı?”');
  ok(ev('S.ui.normCalisma.okul') === 'Örnek Okul' && /Norm kadro çalışması · Örnek Okul/.test(q('#ttl').textContent) && !!q('#nkCalismaMsg'), 'başlıkta “Norm kadro çalışması · Örnek Okul”, Norm Kadro sayfasında bilgi kutusu');
  ok(JSON.stringify(J('R.og.map((o) => o.sube)')) === JSON.stringify(anaSube) && JSON.stringify(J('R.og.map((o) => o.R)')) === JSON.stringify(anaOgr), 'çalışmada öğrenci ve şube sayıları ana çalışmayla aynı');
  ok(JSON.stringify(J('R.norm.rows.map((r) => r.G)')) === JSON.stringify(anaG), 'norm haftalık ders saatleri (her görev) ana çalışmayla birebir');
  ok(ev('S.personel.every((p) => !p.ad)') && ev('S.norm.gorevler.every((g) => g.birim === null)'), 'çalışmada personel yok, birim maliyet yok');
  ev(`go('ogrenci')`);
  ok(Array.from(w.document.querySelectorAll('#v-ogrenci input.in')).every((el) => el.disabled) && !!q('#nkOgrMsg'), 'Öğrenci sayfası salt okunur');
  ev(`go('baslangic')`);
  ok(!!q('#nkBasMsg'), 'Başlangıç’ta “Bu bir norm kadro çalışmasıdır” notu');
  ev(`go('norm')`);
  // eğitim biriminin değişiklikleri: 2. sınıf İngilizce Türk 7 → 8 (Native 0; toplam 8, aralık 7–9); İngilizce Öğretmeni Türk ölçütü 24 → 22;
  // yeni görev “Robotik Öğretmeni” (Ders saati, 24) ve yedek satır “Robotik” 5.–8. sınıfta 1 saat, okutanı Robotik Öğretmeni
  yaz('[data-turk="2"]', '8');
  const gAd = J('S.norm.gorevler.map((g) => g.ad)'), iT = gAd.indexOf('İngilizce Öğretmeni Türk'), bos = gAd.findIndex((a) => !a);
  yaz(`[data-path="norm.gorevler.${iT}.olcut"]`, '22');
  yaz(`[data-path="norm.gorevler.${bos}.ad"]`, 'Robotik Öğretmeni');
  yaz(`[data-path="norm.gorevler.${bos}.grup"]`, 'Eğitim', 'change'); yaz(`[data-path="norm.gorevler.${bos}.yontem"]`, 'Ders saati', 'change');
  yaz(`[data-path="norm.gorevler.${bos}.olcut"]`, '24'); yaz(`[data-path="norm.gorevler.${bos}.dagitim"]`, 'Ortaokul', 'change'); yaz(`[data-path="norm.gorevler.${bos}.kalem"]`, 'Eğitim', 'change');
  const NC = ev('PLAN_LIB_DATA.courses.length');
  yaz(`[data-path="norm.cizelge.${NC}.ders"]`, 'Robotik');
  [5, 6, 7, 8].forEach((j) => yaz(`[data-path="norm.cizelge.${NC}.saat.${j}"]`, '1'));
  ev(`fillAllGorev()`);
  yaz(`[data-okutan="${NC}.okutan3"]`, 'Robotik Öğretmeni', 'change');
  const subeOrta = anaSube.slice(5).reduce((a, b) => a + b, 0);
  ok(Math.abs(ev(`R.norm.rows[${bos}].G`) - subeOrta) < 1e-9 && Math.abs(ev(`R.norm.rows[${bos}].H`) - subeOrta / 24) < 1e-9, `elle: Robotik 1 saat × ${subeOrta} ortaokul şubesi = ${subeOrta} saat; norm kişi ${subeOrta} ÷ 24 = ${(subeOrta / 24).toFixed(3)}`);
  const o2 = J('normDisariVeri()');
  ok(o2.okul === 'Örnek Okul' && o2.butceYili === o.butceYili, 'çalışmadan dışarı alınan dosya aynı kurum ve yılı taşır');
  // 3) ana çalışmaya geri al: özet + onay; yalnız norm kadro değişir
  ev(`loadObj(${JSON.stringify(anaS)}); go('norm');`);
  const digerOnce = ev(DIGER), normOnce = ev(NORM), birimT = ev(`S.norm.gorevler[${iT}].birim`);
  onayCevap = false;
  ok(ev(`normIceAl(${JSON.stringify(o2)})`) === null && ev(NORM) === normOnce, 'onay verilmezse hiçbir şey değişmez');
  ok(/Ders planı \(2 değişiklik\): 2\. Sınıf İngilizce 7 → 8; 2\. Sınıf Oyun ve Fiziki Etkinlikler 2 → 1/.test(sonOnay) && /Yeni görev: Robotik Öğretmeni/.test(sonOnay) && /Tanımı değişen görev.*İngilizce Öğretmeni Türk/.test(sonOnay) && /Okutan ataması: 1 hücre/.test(sonOnay) && /Yedek ders satırı: 1 satır/.test(sonOnay) && /Norm kişi .* → /.test(sonOnay), 'onay metni “ne değişecek”: ders planı (İngilizce 8 → Oyun kendiliğinden 1), yeni görev, değişen görev, okutan, yedek satır, norm kişi');
  ok(!/başka bir kurumun|başka bir bütçe yılının/.test(sonOnay), 'aynı kurum ve yıl: uyarı yok');
  onayCevap = true;
  ok(ev(`normIceAl(${JSON.stringify(o2)})`) === 'ana', 'onaylanınca alınır');
  ok(ev(DIGER) === digerOnce, 'öğrenci, personel, ücret, varsayımlar ve giderler aynen');
  ok(ev('R.plan.eff[2][6]') === 8 && ev(`S.norm.gorevler[${iT}].olcut`) === 22 && ev(`S.norm.gorevler[${iT}].birim`) === birimT && ev(`S.norm.gorevler[${bos}].birim`) === null, 'ders planı ve görevler dosyadan; İngilizce Öğretmeni Türk birim maliyeti korundu, yeni görevde boş');
  ok(Math.abs(ev(`R.norm.rows[${bos}].G`) - subeOrta) < 1e-9 && ev(`S.norm.cizelge[${NC}].okutan3`) === 'Robotik Öğretmeni', 'Robotik satırı ve okutanı ana çalışmada');
  ok(!!q('#nkGeriMsg') && !!q('[data-act="nk-geri"]'), '“Norm kadro dosyadan alındı” notu ve Geri al düğmesi');
  // aynı dosya ikinci kez: değişecek bir şey yok
  sonUyari = '';
  ok(ev(`normIceAl(${JSON.stringify(o2)})`) === null && /değişecek bir şey yok/.test(sonUyari), 'aynı dosya yeniden alınırsa “değişecek bir şey yok”');
  ev(`ACT['nk-geri']()`);
  ok(ev(NORM) === normOnce && ev(DIGER) === digerOnce && !q('#nkGeriMsg'), 'Geri al → önceki norm kadro birebir');
  // 4) farklı kurum / yıl uyarısı; personelde kullanılan görev yeni tabloda yoksa uyarı
  const o3 = JSON.parse(JSON.stringify(o2)); o3.okul = 'Başka Kurum'; o3.butceYili = o2.butceYili + 1;
  const kul = ev('S.personel.find((p) => p.ad && p.gorev).gorev'), ki = o3.gorevler.findIndex((g) => g.ad === kul); o3.gorevler[ki].ad = kul + ' X';
  onayCevap = false; ev(`normIceAl(${JSON.stringify(o3)})`);
  ok(/⚠ Dosya başka bir kurumun: “Başka Kurum”/.test(sonOnay) && /⚠ Dosya başka bir bütçe yılının/.test(sonOnay), 'farklı kurum ve yıl uyarısı');
  ok(sonOnay.indexOf('⚠ Personel listesinde kullanılan şu görevler yeni görev tablosunda yok: ' + kul) >= 0, `personelde kullanılan “${kul}” yeni tabloda yok uyarısı`);
  ok(ev(NORM) === normOnce, 'onay verilmedi: değişmedi');
  onayCevap = true;
  // 5) bozuk dosyalar hiçbir şeyi yazmaz
  const bozuk = (ad, x, desen) => { sonUyari = ''; const r = ev(typeof x === 'string' ? `normIceAlMetin(${JSON.stringify(x)})` : `normIceAl(${JSON.stringify(x)})`); ok(r === null && desen.test(sonUyari) && ev(NORM) === normOnce && ev(DIGER) === digerOnce, `${ad}: alınmadı, çalışma değişmedi (“${sonUyari.split('\n')[0].slice(0, 90)}”)`); };
  const bz = (f) => { const x = JSON.parse(JSON.stringify(o2)); f(x); return x; };
  bozuk('JSON değil', '{bozuk', /JSON değil/);
  bozuk('yedek dosyası (başka tür)', anaS, /norm kadro çalışması dosyası değil/);
  bozuk('daha yeni sürüm', bz((x) => { x.surum = 99; }), /daha yeni bir sürüm/);
  bozuk('tanınmayan ders planı', bz((x) => { x.plan.secim[3] = 'Uydurma plan'; }), /3\. sınıf için ders planı tanınmadı/);
  bozuk('geçersiz saat', bz((x) => { x.plan.duz[2] = { 6: 'sekiz' }; }), /geçersiz saat/);
  bozuk('tanınmayan yöntem', bz((x) => { x.gorevler[0].yontem = 'Uydurma'; }), /1\. satır: “Uydurma” tanınmadı/);
  bozuk('eksik öğrenci sayıları', bz((x) => { x.ogr = x.ogr.slice(0, 4); }), /Öğrenci ve şube sayıları okunamadı/);
  bozuk('eksik Native', bz((x) => { delete x.native; }), /Native saatleri okunamadı/);
  // 6) müdür yardımcıları için düzenleme dosyası (17.12.2026): tek HTML, gömülü norm verisi, doğrudan norm kadro çalışması
  ev(`loadObj(${JSON.stringify(anaS)}); S.personel[0].ad = 'Hayali Yardımcı Adı'; S.norm.gorevler[${iT}].birim = 987654; touch(); go('norm');`);
  ok(!q('[data-act="share-norm"]') && !!q('[data-act="nk-duzenleme"]') && /Müdür yardımcıları için düzenleme dosyası oluştur/.test(q('[data-act="nk-duzenleme"]').textContent) && !!q('[data-act="share-norm-cost"]'),
    'salt okunur paylaşım düğmesi yok; “Müdür yardımcıları için düzenleme dosyası oluştur” ve maliyetli rapor düğmesi var');
  const dl = []; w.__dl = dl; ev(`download = function (n, t, ty) { window.__dl.push([n, t, ty]); }`);
  fire(q('[data-act="nk-duzenleme"]'), 'click');
  ok(dl.length === 1 && /^Norm_Kadro_Duzenleme_Örnek_Okul_\d{4}_.*\.html$/.test(dl[0][0]) && dl[0][2] === 'text/html', 'düzenleme dosyası indi: ' + (dl[0] && dl[0][0]));
  const h = dl[0][1], gd = new JSDOM(h).window.document, gel = gd.getElementById('norm-kadro-verisi');
  const gom = gel ? JSON.parse(gel.textContent) : {};
  ok(h.startsWith('<!DOCTYPE html>') && !!gel && gel.getAttribute('type') === 'application/json' && gd.querySelectorAll('#norm-kadro-verisi').length === 1 && !gd.getElementById('fatura-verisi'),
    'tek HTML: bir gömülü norm verisi, gömülü program verisi yok');
  ok(gom.tur === 'norm_kadro_calismasi' && JSON.stringify(Object.keys(gom)) === JSON.stringify(Object.keys(o)), 'gömülü veri “dışarı al” biçiminde');
  const gm = JSON.stringify(gom);
  ok(['personel', 'ucret', 'params', 'ig', 'mevcutNet', 'maas', 'birim'].every((k) => gm.indexOf(`"${k}"`) < 0), 'gömülü veride personel, ücret, maaş, birim maliyet alanı yok');
  ok(h.indexOf('Hayali Yardımcı Adı') < 0 && h.indexOf('987654') < 0 && h.indexOf('Zey.. Örn..') < 0, 'dosyanın hiçbir yerinde çalışmanın personel adı ve birim maliyeti yok');
  ok(h.indexOf('data:image/png') < 0 && h.indexOf('OkuList') < 0, 'dosyada logo yok');
  // dosya tek başına açılır: doğrudan norm kadro çalışması, yalnız Norm Kadro ve Yardım
  const err2 = [], vc2 = new VirtualConsole(); vc2.on('jsdomError', (e) => err2.push(String(e.detail || e.message || e)));
  const d2 = new JSDOM(h, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc2 }), w2 = d2.window;
  let uy2 = ''; w2.confirm = () => { uy2 = 'onay soruldu'; return true; }; w2.alert = (m) => { uy2 = String(m); };
  setTimeout(() => {
    const e2 = (c) => w2.eval(c), J2 = (c) => JSON.parse(e2(`JSON.stringify(${c})`)), q2 = (x) => w2.document.querySelector(x);
    ok(e2('NK_DUZENLEME') === true && e2('S.ui.normCalisma.okul') === 'Örnek Okul' && e2('CUR') === 'norm' && !uy2, 'çift tıklayınca doğrudan norm kadro çalışması (Norm Kadro sayfası; onay / içeri alma yok)');
    ok(/Norm kadro çalışması · Örnek Okul/.test(q2('#ttl').textContent) && !!q2('#nkCalismaMsg') && /düzenleme dosyası/.test(q2('#nkCalismaMsg').textContent), 'başlık ve “Norm kadro düzenleme dosyası” notu');
    const gorunen = Array.from(w2.document.querySelectorAll('#nav a')).filter((a) => a.style.display !== 'none').map((a) => a.dataset.v);
    ok(JSON.stringify(gorunen) === JSON.stringify(['norm', 'yardim']), 'menüde yalnız Norm Kadro ve Yardım: ' + gorunen.join(', '));
    e2(`go('personel')`); ok(e2('CUR') === 'norm', 'öbür sayfaya gidiş Norm Kadro’ya döner');
    ok(e2(`STORE_KEY`).indexOf('|norm|') > 0, 'tarayıcı kaydı ana çalışmanın anahtarından ayrı');
    ok(!q2('[data-act="nk-duzenleme"]') && !q2('[data-act="nk-disari"]') && !q2('[data-act="nk-iceri"]') && !!q2('[data-act="nk-kaydet"]'), 'dosyada yalnız “Değişiklikleri kaydet” düğmesi');
    ok(JSON.stringify(J2('R.norm.rows.map((r) => r.G)')) === JSON.stringify(J('R.norm.rows.map((r) => r.G)')) && e2('S.personel.every((p) => !p.ad)') && e2('S.norm.gorevler.every((g) => g.birim === null)'),
      'norm saatleri ana çalışmayla aynı; personel ve birim maliyet yok');
    // düzeltme + kaydet → ana çalışmaya içeri al
    const iT2 = J2('S.norm.gorevler.map((g) => g.ad)').indexOf('İngilizce Öğretmeni Türk');
    const el = q2(`[data-path="norm.gorevler.${iT2}.olcut"]`); el.value = '21'; el.dispatchEvent(new w2.Event('input', { bubbles: true }));
    const dl2 = []; w2.__dl = dl2; e2(`download = function (n, t, ty) { window.__dl.push([n, t, ty]); }`);
    q2('[data-act="nk-kaydet"]').dispatchEvent(new w2.Event('click', { bubbles: true }));
    ok(dl2.length === 1 && /^Norm_Kadro_Calismasi_Örnek_Okul_.*\.json$/.test(dl2[0][0]), 'Değişiklikleri kaydet → dışarı al biçiminde dosya: ' + (dl2[0] && dl2[0][0]));
    const o4 = JSON.parse(dl2[0][1]);
    ok(JSON.stringify(Object.keys(o4)) === JSON.stringify(Object.keys(o)) && o4.gorevler[iT2].olcut === 21, 'kaydedilen dosya aynı biçimde, düzeltme içinde');
    ok(err2.length === 0, 'düzenleme dosyasında hata yok ' + JSON.stringify(err2.slice(0, 2)));
    const digerA = ev(DIGER), normA = ev(NORM);
    onayCevap = true; sonOnay = '';
    ok(ev(`normIceAl(${JSON.stringify(o4)})`) === 'ana' && /Tanımı değişen görev/.test(sonOnay) && !/başka bir kurumun|başka bir bütçe yılının/.test(sonOnay), 'ana çalışmada içeri al: özet + onay');
    ok(ev(DIGER) === digerA && ev(NORM) !== normA && ev(`S.norm.gorevler[${iT}].olcut`) === 21 && ev(`S.norm.gorevler[${iT}].birim`) === 987654, 'yalnız norm kadro değişti (birim maliyet korundu)');
    ok(!!q('[data-act="nk-geri"]'), 'Geri al düğmesi');
    // eski “dışarı al” dosyası (ilk bölümdeki) yine alınır
    sonOnay = ''; sonUyari = '';
    const r5 = ev(`normIceAl(${JSON.stringify(o)})`);
    ok(r5 === 'ana' || /değişecek bir şey yok/.test(sonUyari), 'eski dışarı al dosyası yine alınabiliyor');
    // gömülü veri bozuksa çalışma açılmaz, ileti çıkar
    const hb = h.replace(/"tur":"norm_kadro_calismasi"/, '"tur":"baska"'), d3 = new JSDOM(hb, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/' });
    let uy3 = ''; d3.window.alert = (m) => { uy3 = String(m); };
    setTimeout(() => {
      ok(d3.window.eval('NK_DUZENLEME') === false && /düzenleme dosyası okunamadı/.test(uy3), 'bozuk gömülü veri: uyarı, düzenleme kipi açılmaz');
      // programın verisi gömülü dosyadan üretilen düzenleme dosyasına gömülü program verisi geçmez
      const hf = html.replace('<!--FATURA_VERISI-->', '<script id="fatura-verisi" type="application/json">{"tur":"x","kurum":"Hayali Gizli Kurum"}</script>');
      const d4 = new JSDOM(hf, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/' }); d4.window.alert = () => {};
      setTimeout(() => {
        const h4 = d4.window.eval('nkDuzenlemeHtml(normDisariVeri())');
        ok(hf.indexOf('Hayali Gizli Kurum') > 0 && h4.indexOf('Hayali Gizli Kurum') < 0 && h4.indexOf('fatura-verisi"') < 0 && h4.indexOf('norm-kadro-verisi') > 0, 'gömülü program verisi düzenleme dosyasına geçmez');
    ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
        console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nNORM KADRO DIŞARI / İÇERİ ALMA TESTLERİ GEÇTİ');
        process.exit(fail ? 1 : 0);
      }, 400);
    }, 400);
  }, 400);
  return;
  process.exit(fail ? 1 : 0);
}, 300);
