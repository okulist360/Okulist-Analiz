// V.1.2 – tek eksik giriş işlevi (eksikGiris). Değişmez: bir kutu boşaltılınca sonuç dolu çalışmadan farklıysa ya gizlidir ya da kutunun adıyla
// yazılıdır; aynısı Veli Ücret Listesi, Fiyatlar, yazdırma ve CSV için de geçerlidir. Kutu listesi, motorun okuduğu alanlarla karşılaştırılır.
//   node test_eksik_giris_ui.js            hepsi (üç tür ayrı süreçlerde, aynı anda)
//   node test_eksik_giris_ui.js <tür> [birleşim sayısı] [tohum]
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const HTML = path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), TURLER = ['mebbis', 'paket', 'kademe'], tur = process.argv[2];
if (!tur) {
  let kaldi = 0; Promise.all(TURLER.map((t) => new Promise((b) => { let c = ''; const p = spawn(process.execPath, [__filename, t], { stdio: ['ignore', 'pipe', 'pipe'] }); p.stdout.on('data', (x) => { c += x; }); p.stderr.on('data', (x) => { c += x; }); p.on('close', (k) => { console.log(c.trim()); if (k) kaldi++; b(); }); })))
    .then(() => { console.log(kaldi ? 'HATA VAR' : 'TÜMÜ GEÇTİ – eksik giriş'); process.exit(kaldi ? 1 : 0); });
} else {
  const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String((e.detail && e.detail.stack) || e.message).slice(0, 300)));
  const w = new JSDOM(fs.readFileSync(HTML, 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window; w.confirm = () => true; w.alert = () => {};
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)); let sayac = 0, kaldi = 0; const ok = (k, ad) => { sayac++; if (!k) { kaldi++; if (kaldi <= 40) console.log('  ✗ ' + ad); } };
  const ADET = Number(process.argv[3] || 80); let r_ = Number(process.argv[4] || 1200 + TURLER.indexOf(tur)); const rast = () => { r_ = (r_ * 1103515245 + 12345) % 2147483648; return r_ / 2147483648; };
  setTimeout(() => {
    // Dolu çalışma: örnek veri + boş gelen sınıf, personel ve varsayım kutularının çoğu (hayali)
    ev(`ACT.sample(); S.params.fiyatKurali = '${tur}'; recalc();
      S.ogr.forEach((r, i) => { r.etutAlan = Math.round(R.motor[i].D * .8); Object.entries({ kardes: 5, personelCocuk: 2, idariCocuk: 1, pesin: 6, burslu: 2, bursOran: .5, muaf: 1 }).forEach(([k, v]) => { r[k] = r[k] || v; }); r.takviyeAlan = i === 8 ? 20 : r.takviyeAlan; });
      Object.assign(S.params, { ayrilisOran: [.01, .02, .02], ayrilisAy: S.params.ayrilisAy || null, tahsilKayip: .01, odenekNet: 5000, posPay: .3, posOran: .02, kitapUygulamaOran: ${tur === 'kademe' ? 'null' : '.9'}, amortOnceki: 100000 });
      S.params.digerGider[0].tutar = 250000; Object.assign(S.params.digerGelir[0], { fiyat: 30000, adet: 10 }); S.personel[1].calismaOran = .5; S.personel[2].emekli = S.personel[2].emekli || null; S.ig.filter((r) => r.tip === 'veri')[3].karar = 900000; recalc(); window.__T = JSON.stringify(S);`);
    // boşaltılabilen kutular: bütün sayfalardaki giriş kutuları (boş seçeneği olmayan seçim kutuları ve hızlı deneme dışarıda)
    ev("Object.keys(TITLES).filter((v) => !['dagilim', 'yildevri', 'yardim'].includes(v)).forEach((v) => go(v))");      // Aylık Dağılım (6.000 boş kutu) açılmaz: örnekte boştur
    const kutular = J(`[...new Set([...document.querySelectorAll('[data-path], select[data-okutan]')].filter((e) => e.tagName !== 'SELECT' || [...e.options].some((o) => o.value === '')).map((e) => e.dataset.path || (e.dataset.okutan.startsWith('N.') ? 'norm.native.' + e.dataset.okutan.slice(2) : 'norm.cizelge.' + e.dataset.okutan)))].filter((p) => !/^ui\\./.test(p))`);
    ev('go("baslangic")'); const dolu = kutular.filter((p) => ev(`!E.blank(gp(S, ${JSON.stringify(p)}))`));
    // engine çıktısı: kâr ve ücretler (gizlemeden önceki ham hesap)
    ev(`window.__ham = (s) => { const r = E.compute(s); return { v: [r.ozet.vok, r.ozet.vsk], f: r.motor.map((o) => FIYAT_SON.map((k) => Math.round(E.N(o[k])))) }; };
      window.__ayni = (a, b) => a.v.every((x, i) => Math.abs(x - b.v[i]) < .5); window.__ayniF = (a, b) => JSON.stringify(a.f) === JSON.stringify(b.f);
      window.__bos = (l) => { S = JSON.parse(window.__T); l.forEach((p) => sp(S, p, null)); recalc(); };
      window.__yol = () => { const e = R.eksik, m = [e.kapi, e.uyari, e.not, e.motor].flatMap((x) => x.map((y) => y.yol)).flat(); Object.values(e.istege).forEach((g) => Object.values(g).forEach((y) => m.push(...y))); return new Set(m); };
      S = JSON.parse(window.__T); recalc(); window.__D = window.__ham(S); window.__U = R.ozet.uyariSayisi; window.__N = R.eksik.not.length;`);
    ok(!ev('gecersizMi()'), 'dolu çalışma açık: ' + ev('R.zorunluEksik.join()')); ok(!ev('R.fiyatEksik.length || R.fiyatNot.length'), 'dolu çalışmada ücret notu yok');

    // 1) motorun okuduğu alanlar listede mi: her giriş kutusu boşken eksikGiris onu bir sınıfa koyar
    const iz = J(`(() => { const o = {}; const sar = (x, p) => new Proxy(x, { get(t, k) { const v = t[k]; if (typeof k === 'symbol' || typeof v === 'function') return v; const q = p ? p + '.' + k : k; if (v && typeof v === 'object') return sar(v, q); if (k !== 'length') o[q] = 1; return v; } }); E.compute(sar(JSON.parse(window.__T), '')); return Object.keys(o); })()`);
    const okunan = new Set(iz), genel = (p) => p.replace(/\.\d+(?=\.|$)/g, '.#'), sinanan = dolu.filter((p) => okunan.has(p));
    ok(iz.length > 1500 && sinanan.length > 300, `motorun okuduğu alan ${iz.length}, dolu giriş kutusu ${sinanan.length}`);

    // 2) tek tek: her desenden (büyük tablolarda desen başına en çok 6 kutu; sınıf kutularının hepsi)
    const say = {}, tek = sinanan.filter((p) => { const g = genel(p); say[g] = (say[g] || 0) + 1; return /^(ogr|ucret|params)\./.test(p) || say[g] <= 6; });
    const durum = { gizli: 0, yazili: 0, istege: 0, etkisiz: 0 }, adsiz = {};
    // karşılığı kendi ekranında yazan, boş bırakılması olağan kutular: karar (hesaplanan fiyat), kitap uygulama fiyatı (sınıf kutusu; oran kutusu boşken uyarı ve Fiyatlar'da not), çalışma oranı (tam),
    // tahsil kaybı / hazırlık ödeneği / diğer gider (o gider yok), takviye alan öğrencisi olmayan sınıfın geçen yıl takviye ücreti (satılmayan hizmet), norm görevinin birim maliyeti
    // (o görevin personelinden hesaplanır; personeli de yoksa beklenenKutular uyarır)
    // ayrıca kabul edilenler: zarar mahsubu, diğer gelir adedi (o gelir yok)
    // vergi matrahından düşülen iki isteğe bağlı tutar: geçmiş yıl zararı ve önceki demirbaşların amortismanı (boş = yok; ekranda yazar)
    const KABUL_ISTEGE = /^params\.(kvMahsup|amortOnceki|digerGelir\.\d+\.adet)$/;
    const KABUL_YAZILI = /^ucret\.(karar|kitapUyg)\.|^ig\.\d+\.karar$|^personel\.\d+\.calismaOran$|^params\.(tahsilKayip|odenekNet|digerGider\.\d+\.tutar)$|^ucret\.ilan\.\d\.2$|^norm\.gorevler\.\d+\.birim$/; let cikti_ = false; const sina = (l, ad) => {
      if (l.length === 1 && ev(`(() => { const s = JSON.parse(window.__T); sp(s, '${l[0]}', null); const h = window.__ham(s); return window.__ayni(h, window.__D) && window.__ayniF(h, window.__D); })()`) && !cikti_) { durum.etkisiz++; return { k: true, f: true, y: [] }; }
      ev(`window.__bos(${JSON.stringify(l)})`); const s = J(`(() => { const h = window.__ham(JSON.parse(JSON.stringify(S))); return { k: window.__ayni(h, window.__D), f: window.__ayniF(h, window.__D), g: gecersizMi(), u: R.ozet.uyariSayisi > window.__U || R.eksik.uyari.length > 0, n: R.eksik.not.length > window.__N, y: ${JSON.stringify(l)}.filter((p) => window.__yol().has(p)), fe: R.fiyatEksikSon.length, fn: R.fiyatNot.length, ay: R.motor.every((o, i) => FIYAT_SON.every((k, j) => Number.isNaN(o[k]) || Math.round(E.N(o[k])) === window.__D.f[i][j])) }; })()`);
      if (s.k && s.f) { durum.etkisiz++; return s; }
      ok(s.g || s.y.length, `${ad}: sonuç değişti, ne gizli ne yazılı`);
      if (!s.k) durum[s.g ? 'gizli' : s.u || s.n ? 'yazili' : 'istege']++;
      // yalnız Kontroller'in altındaki “isteğe bağlı” listede yazan kutu: sonucu 1.000 TL'den çok ya da ücreti değiştiriyorsa kabul listesinde olmalı
      const sessiz = !s.g && !s.u && !s.n, buyuk = !s.f || J(`(() => { const h = window.__ham(clone(S)); return h.v.map((x, i) => Math.abs(x - window.__D.v[i])); })()`).some((x) => x > 1000);
      if (sessiz && buyuk) ok(l.every((p) => KABUL_YAZILI.test(p) || KABUL_ISTEGE.test(p)), `${ad}: sonuç değişti, yalnız isteğe bağlı listede: ${l.filter((p) => !KABUL_YAZILI.test(p) && !KABUL_ISTEGE.test(p)).join(', ')}`);
      // ücret değiştiyse: ya “—” ya da ücret sayfalarında yazılı not; isteğe bağlı kutunun etkisi Kontroller'de
      const kabulYazili = !s.g && !s.u && !s.n && l.every((p) => KABUL_YAZILI.test(p)); if (!s.ay && !kabulYazili) ok(s.fn > 0 || (l.includes('params.kitapUygulamaOran') && ev('/maliyet \\+ kârdan \\(/.test(kitapBosNot())')), `${ad}: ücret değişti, ne “—” ne not`);
      return s;
    };
    tek.forEach((p) => { const s = sina([p], p); if (!(s.k && s.f) && !s.y.length) adsiz[genel(p)] = p; });
    ok(!Object.keys(adsiz).length, 'listede olmayan kutu: ' + Object.values(adsiz).join(', '));

    // 3) satır satır: bir sınıfın bütün ücret, yenileme, yeni kayıt kutuları; bütün satır
    const satir = []; for (let i = 0; i < 9; i++) { satir.push([`ucret.ilan.${i}`, dolu.filter((p) => p.startsWith(`ucret.ilan.${i}.`))], [`ogr.${i}.yeni`, dolu.filter((p) => p.startsWith(`ogr.${i}.yeni.`))], [`ogr.${i}.yen`, dolu.filter((p) => p.startsWith(`ogr.${i}.yen.`))], [`ogr.${i}`, dolu.filter((p) => p.startsWith(`ogr.${i}.`))]); }
    ['ucret.ilan.#.0', 'ucret.ilan.#.1', 'ucret.ilan.#.3', 'ucret.ilan.#.4', 'ogr.#.yeni.#', 'ogr.#.yen.#', 'params.donem.#.indirim', 'personel.#.mevcutNet', 'personel.#.ekDers', 'personel.#.maasaDahil', 'ig.#.degisken', 'norm.gorevler.#.olcut', 'params.gvOran.#'].forEach((g) => satir.push([g, dolu.filter((p) => genel(p) === g)]));
    satir.forEach(([ad, l]) => { if (l.length) sina(l, `satır ${ad}`); });

    // 4) sayfa ve dosyalar: kapı kapalı ya da ücret değişmişken Veli Ücret Listesi, Fiyatlar, yazdırma ve CSV
    ev('window.__c = {}; download = (a, b) => { window.__c[a.split("_2")[0]] = b; }; window.print = () => {};');
    const metin = (v) => ev(`(updateView('${v}'), $('#v-${v}').textContent)`), cikti = () => { ev("window.__c = {}; ACT['csv-veli'](); ACT['csv-ozet']()"); return { veli: metin('veli'), fiyat: metin('fiyat'), liste: ev("$('#r-ucretliste') ? $('#r-ucretliste').textContent : ''"), csv: ev("Object.entries(window.__c).find(([k]) => /^Veli/.test(k))[1]") }; };
    ev('window.__bos([])'); const D = cikti(); let sayfaSay = 0;
    const ciktiSina = (l, ad) => {
      cikti_ = true; const s = sina(l, ad); cikti_ = false; const c = cikti(), e = J('R.fiyatEksikSon'), n = J('R.fiyatNot'), adVar = (x) => (e.length ? /Boş kutu: /.test(x) && x.includes(e[0].split(' (')[0]) : n.length ? /Boş kutu var/.test(x) : false); sayfaSay++;
      const govde = (x) => (x.match(/\d{1,3}(\.\d{3})+|\d{5,}/g) || []).join(' '), istege = !s.g && !s.u && !s.n;
      ['veli', 'liste', 'csv'].forEach((k) => { if (govde(c[k]) !== govde(D[k]) && !s.f && !istege) ok(k === 'csv' ? /Ücretler kesin değildir/.test(c[k]) : adVar(c[k]), `${ad}: ${k} çıktısındaki ücret değişti, neden yazmıyor`); ok(!/NaN|undefined|Infinity|\d{1,3}(\.\d{3}){3,}/.test(c[k]), `${ad}: ${k} çıktısında okunmaz sayı`); });
      // veliye giden yazdırma ve CSV'de kutu adı yok; en çok tek cümle
      const kagit = ev("['#v-veli', '#r-ucretliste'].map((q) => { const e = $(q); if (!e) return ''; const k = e.cloneNode(true); k.querySelectorAll('.noprint').forEach((x) => x.remove()); return k.textContent; }).join(' ')") + ' ' + c.csv;
      ok(!/Boş kutu|parantezdeki kabul|girilmedi/.test(kagit) && (/Ücretler kesin değildir/.test(kagit) === (e.length > 0 || n.length > 0)), `${ad}: veliye giden çıktıda okulun iç bilgisi`);
      if (s.g) { const t = ['sonuc', 'ozet', 'pano', 'yonetim', 'senaryo', 'nakit'].filter((v) => !/Hesap tamamlanamıyor/.test(metin(v))); ok(!t.length, `${ad}: kapı kapalı, sayfa söylemiyor: ${t.join()}`); }
      if (s.n) ok(['sonuc', 'ozet', 'yonetim'].every((v) => /Hesap tamamlanamıyor/.test(metin(v)) || /girilmedi/.test(metin(v))), `${ad}: bilgi notu sonuç sayfalarında`);
    };
    ['params.tefeTufe', 'params.enflasyon', 'params.asgOcak1', 'params.sgkIsveren', 'params.kdv', 'params.yemekMarj', 'params.hedefMarj', 'params.dersHaftasi', 'params.ekUcret', 'params.yuvarlama', 'params.fiyatKurali', 'ucret.ilan.0.0', 'ucret.ilan.3.3', 'ogr.2.yen.0'].forEach((p) => ciktiSina([p], 'çıktı ' + p));
    satir.filter(([a]) => /^ucret\.ilan\.\d$|^ogr\.\d\.yeni$/.test(a)).forEach(([a, l]) => ciktiSina(l, 'çıktı satır ' + a));

    // 5) rastgele birleşimler: her birinde değişmez; söylenen kutular doldurulunca (yenisi söylendikçe yinelenir) sonuç dolu çalışmaya döner
    let tur_ = 0;
    for (let n = 0; n < ADET; n++) {
      const l = new Set(), m = 2 + Math.floor(rast() * 7); while (l.size < m) { if (rast() < .25) { const q = satir[Math.floor(rast() * satir.length)][1]; q.forEach((p) => l.add(p)); } else { const h = rast() < .7 ? sinanan.filter((p) => /^(ogr|ucret|params)\./.test(p)) : sinanan; l.add(h[Math.floor(rast() * h.length)]); } }
      const L = [...l], ad = `birleşim ${n} (${L.slice(0, 4).join(', ')}${L.length > 4 ? ' …' : ''})`;
      if (n % 5 === 0) ciktiSina(L, ad); else sina(L, ad);
      const kalan = J(`(() => { let b = ${JSON.stringify(L)}, z = 0; const T = JSON.parse(window.__T); for (; z < 6; z++) { const y = window.__yol(), x = b.filter((p) => y.has(p)); if (!x.length) break; b = b.filter((p) => !y.has(p)); x.forEach((p) => sp(S, p, gp(T, p))); recalc(); } const h = window.__ham(JSON.parse(JSON.stringify(S))); return { z, b, k: window.__ayni(h, window.__D), f: window.__ayniF(h, window.__D) }; })()`);
      tur_ = Math.max(tur_, kalan.z); ok(kalan.k && kalan.f, `${ad}: söylenen kutular dolunca sonuç dönmüyor, adı yazmayan: ${kalan.b.join(', ')}`);
    }

    // 6) haksız kilitleme yok: bilerek yazılmış 0, öğrencisiz sınıf, kararı yazılı sınıf, eski kayıt
    const bak = (kod) => { ev(`S = JSON.parse(window.__T); ${kod}; recalc()`); return J('({ g: gecersizMi(), z: R.zorunluEksik, u: eksikAd(R.eksik.uyari), n: eksikAd(R.eksik.not) })'); };
    let b = bak('S.ucret.ilan[3] = [0, 0, 0, 0, 0]'); ok(!b.g, 'ücretlerine 0 yazılmış (yeni açılan) sınıf kilitlemez: ' + b.z.join());
    if (tur !== 'kademe') ok(/yeni açılan sınıf/.test(b.u.join()), 'yeni açılan sınıf uyarıda yazar');
    b = bak('S.ogr[4].yen = [0,0,0,0,0]; S.ogr[4].yeni = [0,0,0,0,0]; S.ogr[4].mevcut = 0; S.ucret.ilan[4] = [null,null,null,null,null]'); ok(!b.z.some((x) => /4\. Sınıf$/.test(x)), 'öğrencisiz sınıfın boş satırı kapatmaz: ' + b.z.join());
    if (tur !== 'kademe') { b = bak('S.ucret.ilan[4] = [null,null,null,null,null]'); ok(tur === 'paket' || (b.g && b.z.some((x) => /4\. Sınıf/.test(x))), '4. sınıfın bütün satırı boş: ' + b.z.join()); b = bak('S.ucret.ilan[2] = [null,null,null,null,null]'); ok(b.g && b.z.some((x) => /2\. Sınıf/.test(x)), '2. sınıfın bütün satırı boş: ' + b.z.join()); }
    b = bak('S.ogr[2].yeni = [null,null,null,null,null]'); ok(!b.g && b.n.join() === '2. Sınıf: yeni kayıt sayısı girilmedi, yeni kayıt geliri 0 sayıldı.', 'yeni kaydı boş sınıf: ' + b.n.join());
    b = bak('S.ogr[2].yeni = [0,0,0,0,0]'); ok(!b.g && !b.n.length, 'yeni kaydı 0 yazılmış sınıfta not yok');
    // 7) hiç öğrenci / hiç ücret yokken Senaryolar'daki tavan tablosunda dayanaksız sayı yok
    [['S.ogr.forEach((r) => { r.yen = [null,null,null,null,null]; r.yeni = [null,null,null,null,null]; r.mevcut = null; })', 'öğrenci'], ['S.ucret.ilan = S.ucret.ilan.map(() => [null,null,null,null,null]); S.ucret.karar = S.ucret.karar.map(() => [null,null,null,null,null])', 'ücret']].forEach(([kod, ad]) => {
      bak(kod); ok(ev("R.tavanKontrol.length > 0 && R.tavanKontrol.every((x) => !(typeof x.uygulanan === 'number' && x.uygulanan === x.uygulanan) && (x.artis === '' || x.artis !== x.artis) && x.donem.every((v) => typeof v !== 'number'))"), `hiç ${ad} yok: tavan tablosu “—”`);
      ok(!/dönemde bile aşım|100,0/.test(metin('senaryo').split('sözleşme tavanı')[1] || ''), `hiç ${ad} yok: Senaryolar sayfasında aşım / −%100 yazmaz`); });
    // 8) dolu olması beklenen boş kutu uyarıdır (çip “TAMAM” demez), kapıyı kapatmaz; karşılığı olmayan boş kutu uyarı değildir
    b = bak('S.personel.forEach((p) => { p.maasaDahil = null; })'); ok(!b.g && b.u.some((x) => /maaşa dahil saat/.test(x)) && ev("(updateChrome(), !/TAMAM/.test($('#chip').textContent))"), 'boş “maaşa dahil saat” uyarıda: ' + b.u.join());
    b = bak('S.params.digerGelir[0].fiyat = null'); ok(!b.g && b.u.some((x) => /diğer gelir birim fiyat: /.test(x)), 'adedi yazılı gelirin boş fiyatı uyarıda: ' + b.u.join());
    b = bak('S.params.digerGelir[1].adet = null; S.params.digerGelir[1].fiyat = null; S.ucret.karar[3][0] = null; S.personel[0].yeniNetOverride = null'); ok(!b.u.length, 'kullanılmayan kutular uyarı vermez: ' + b.u.join());
    // 8b) saat kutuları: tek kişi, branşın tek öğretmeni, çoğunluk ve bütün sütun; her türde uyarı, kapı açık. Ücret değişiyorsa not
    const saat = { maasaDahil: [1, 2, 7], ekDers: [1, 2], takviyeSaat: [1, 2], ucretliSaat: [7] };
    Object.keys(saat).forEach((k) => saat[k].map((i) => [i]).concat([saat[k]]).forEach((l) => { const ad = `boş ${k} (${l.join()})`, once = JSON.stringify(J('window.__D.f'));
      b = bak(l.map((i) => `S.personel[${i}].${k} = null`).join(';')); const h = J('window.__ham(clone(S))');
      if (Math.abs(h.v[0] - ev('window.__D.v[0]')) <= 1000 && JSON.stringify(h.f) === once) return;
      ok(!b.g && b.u.some((x) => /saat/.test(x)) && ev("(updateChrome(), !/TAMAM/.test($('#chip').textContent))"), `${ad}: uyarıda, kapı açık: ${b.u.join()}`); if (JSON.stringify(h.f) !== once) ok(J('R.fiyatNot').length > 0, `${ad}: ücret notu`); }));
    b = bak('S.personel[1].ekDers = null; S.personel[2].ekDers = null; S.personel[0].ekDers = null'); ok(b.u.some((x) => /ek ders saati/.test(x)), 'hiçbir öğretmende yazılı olmayan ek ders de sorulur');
    b = bak('S.personel[4].ekDers = null; S.personel[5].takviyeSaat = null'); ok(!b.u.length, 'öğretmen olmayan personelin boş saat kutusu sorulmaz: ' + b.u.join());
    b = bak('S.norm.plan.secim[5] = null'); ok(!b.g && b.u.some((x) => /ders programı/.test(x)), '5. sınıfın boş ders programı uyarıda');
    // 8c) M5: görev adı ve mizan hesap kodu boşken ücret değişiyorsa ücret sayfalarında not
    [['norm.gorevler', 'ad'], ['mizan', 'kod']].forEach(([d, k]) => { const n = ev(`S = JSON.parse(window.__T), gp(S, '${d}').length`); for (let i = 0; i < n; i++) { if (ev(`E.blank(gp(JSON.parse(window.__T), '${d}.${i}.${k}'))`)) continue; bak(`S.${d}[${i}].${k} = null`); if (ev('!gecersizMi() && !window.__ayniF(window.__ham(clone(S)), window.__D)')) ok(J('R.fiyatNot').length > 0, `${d}.${i}.${k} boş, ücret değişti: not yok`); } });
    // 8d) M2: tek kademenin öğrencisi boşken yalnız o satırlar “—”
    [[1, 4], [5, 8]].forEach(([a, z]) => { bak(`for (let i = ${a}; i <= ${z}; i++) { S.ogr[i].yen = [null,null,null,null,null]; S.ogr[i].yeni = [null,null,null,null,null]; S.ogr[i].mevcut = null; }`);
      ok(J('R.tavanKontrol.map((x) => [x.uygulanan, x.artis])').every(([u, r], j) => (j + 1 >= a && j + 1 <= z ? u === null && r === null : u > 0)), `${a}.–${z}. sınıf boş: tavan tablosunda yalnız o satırlar “—”`); ok(!/−%?100,0|-100,0/.test(metin('senaryo').split('sözleşme tavanı')[1] || ''), `${a}.–${z}. sınıf boş: −%100 yazmaz`); });
    // 9) ücret notu, okunduğu andaki değil hesaplandığı andaki çalışmaya göredir
    { const yazar = tur !== 'mebbis'; bak('S.norm.gorevler[1].yontem = null'); const s1 = J('R.fiyatNot'); bak('S.norm.gorevler[1].yontem = null'); if (yazar) ok(s1.some((x) => /norm yöntemi/.test(x)), 'boş norm yöntemi ücret notunda'); ok(ev("(() => { const eski = S; S = clone(S); S.norm.gorevler[1].yontem = 'Sabit'; S.params.tefeTufe = null; const n = JSON.stringify(R.fiyatNot); S = eski; return n; })()") === JSON.stringify(s1), 'not hesaplandığı çalışmaya göre'); }
    ok(!hata.length, 'betik hatası: ' + hata.slice(0, 2).join(' | '));
    console.log(`${kaldi ? 'KALDI' : 'TAMAM'} ${tur}: ${sayac - kaldi}/${sayac} · tek kutu ${tek.length}, satır ${satir.length}, birleşim ${ADET}, çıktı denemesi ${sayfaSay} · gizli ${durum.gizli}, yazılı ${durum.yazili}, isteğe bağlı ${durum.istege}, etkisiz ${durum.etkisiz} · en çok ${tur_} tur`);
    process.exit(kaldi ? 1 : 0);
  }, 600);
}
