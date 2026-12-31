// Personel ekranı (17.12.2026): (A) personel listesi yazarken / yapıştırırken büyür, “＋ 10 satır ekle”, kalıcı satır kimliği;
// (B) İK için parolalı personel düzenleme dosyası: tek HTML, parola olmadan kişi verisi yok, yalnız Personel sayfası, “Değişiklikleri kaydet”
// aynı parolayla şifreli; ana çalışmada “Personeli içeri al”: parola → özet (eklenen / çıkan, adı düzeltilen, maaşı değişen, ders saati çakışması,
// maliyet farkı) → onay → Geri al; yalnız personel değişir. Bütün adlar hayalidir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path'), nodeCrypto = require('crypto');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [];
function ac(h) {
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
  const d = new JSDOM(h, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { Object.defineProperty(win, 'crypto', { value: nodeCrypto.webcrypto, configurable: true }); } });
  const w = d.window; w.__onay = []; w.__uyari = [];
  w.confirm = (m) => { w.__onay.push(String(m)); return true; }; w.alert = (m) => { w.__uyari.push(String(m)); };
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), q = (s) => w.document.querySelector(s);
  const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
  return { w, ev, J, q, fire };
}
const bekle = (kosul, ms) => new Promise((coz, red) => { const t0 = Date.now(); const f = () => { let v = false; try { v = kosul(); } catch (x) { v = false; } if (v) coz(v); else if (Date.now() - t0 > (ms || 30000)) red(new Error('zaman aşımı')); else setTimeout(f, 25); }; f(); });
const uyu = (ms) => new Promise((c) => setTimeout(c, ms));
const PAROLA = 'Hayali-Parola-77';
const ADLAR = ['Hayali Ayşe Deneme', 'Hayali Can Örnek', 'Hayali Ece Sınama'], NETLER = [45678, 51234, 39876];

(async () => {
  const A = ac(html); const { w, ev, J, q, fire } = A;
  await uyu(50);
  // ================================================================ (A) satır büyümesi ve kalıcı kimlik
  ev(`loadObj(clone(DEFAULTS)); go('personel');`);
  ok(ev('S.personel.length') === 100 && ev('new Set(S.personel.map((p) => p.id)).size') === 100 && ev('S.personel.every((p) => typeof p.id === "string" && p.id.length > 0)'), '100 boş satır, her satırın tekil kalıcı kimliği var');
  ev(`for (let i = 0; i < 99; i++) S.personel[i].ad = 'Hayali Kişi ' + (i + 1); touch(); persYenidenCiz();`);
  const ad99 = q('input[data-path="personel.99.ad"]'); ad99.focus(); ad99.value = 'Hayali Kişi 100'; fire(ad99, 'input');
  ok(ev('S.personel.length') === 110 && w.document.querySelectorAll('#tblpers tbody tr[data-rc]').length === 110, '100. kişi yazılınca liste 110 satır (sonda 10 boş)');
  ok(w.document.activeElement && w.document.activeElement.dataset.path === 'personel.99.ad', 'yeniden çizimde odak yazılan hücrede kaldı');
  ok(/110 satır/.test(q('#v-personel h2:not(#ikKart h2)') ? w.document.querySelector('#v-personel').textContent : ''), 'başlıkta 110 satır');
  // yapıştırma: 120 satır → 130
  ev(`loadObj(clone(DEFAULTS)); go('personel');`);
  const metin = Array.from({ length: 120 }, (_, i) => 'Hayali Yapıştırılan ' + (i + 1)).join('\n');
  ok(ev(`pasteGrid('pers', 0, 0, ${JSON.stringify(metin)})`) === 120, '120 ad yapıştırıldı (hepsi yazıldı)');
  ok(ev('S.personel.length') === 130 && ev('S.personel[119].ad') === 'Hayali Yapıştırılan 120' && w.document.querySelectorAll('#tblpers tbody tr[data-rc]').length === 130, 'yapıştırınca liste 130 satır, son ad 120. satırda');
  ok(ev('R.personelToplam.kisi') === 120, 'toplam satırı eklenen satırları sayar (120 kişi)');
  fire(q('[data-act="pers-10"]'), 'click');
  ok(ev('S.personel.length') === 140 && w.document.querySelectorAll('#tblpers tbody tr[data-rc]').length === 140, '“＋ 10 satır ekle” → 140 satır');
  const kimlik = J('S.personel.map((p) => p.id)');
  ev(`loadObj(JSON.parse(JSON.stringify(S)))`);
  ok(ev('S.personel.length') === 130 && JSON.stringify(J('S.personel.slice(0, 120).map((p) => p.id)')) === JSON.stringify(kimlik.slice(0, 120)), 'yedekten açınca aynı 120 kişi aynı kimlikle (sondaki boşluk 10 satıra iner)');
  ev(`(() => { const x = JSON.parse(JSON.stringify(S)); x.personel.forEach((p) => delete p.id); x.personel[1].id = x.personel[0].id = 'ayni'; loadObj(x); })()`);
  ok(ev('S.personel.every((p) => typeof p.id === "string" && p.id) && new Set(S.personel.map((p) => p.id)).size === S.personel.length'), 'kimliksiz / çift kimlikli eski kayıtta kimlikler açılışta tekil üretilir');
  ok(ev('bosPersonelSatiri(S.personel[125])'), 'yalnız kimliği olan satır boş sayılır (beyannameden ekleme için)');

  // ================================================================ (B) İK dosyası oluşturma
  ev(`ACT.sample(); ${JSON.stringify(ADLAR)}.forEach((a, i) => { S.personel[i].ad = a; S.personel[i].mevcutNet = ${JSON.stringify(NETLER)}[i]; }); S.meta.okul = 'Hayali Kurum';
    S.params.hedefMarj = 0.333; S.params.kardesIndirim = 0.171; S.params.nakitGun = 77; S.params.donem[0].indirim = 0.123; S.params.kademeFark = { IO: 1234, I: 2345, O: 3456 }; S.params.paketElle = { IO: 99999 };
    S.ogr[3].kardes = 7; S.ogr[3].burslu = 4; S.ogr[3].etutAlan = 11; touch(); go('personel');`);
  // boş satıra ilk ad yazılınca satır yeni kimlik alır (elle)
  const bosI = ev('S.personel.findIndex((p) => !p.ad)'), bosId = ev(`S.personel[${bosI}].id`);
  { const el = q(`[data-path="personel.${bosI}.ad"]`); el.value = 'Hayali Geçici Kişi'; fire(el, 'input'); }
  ok(ev(`S.personel[${bosI}].id`) !== bosId && ev('new Set(S.personel.map((p) => p.id)).size') === ev('S.personel.length'), 'boş satıra ilk ad yazılınca yeni, benzersiz kimlik');
  { const el = q(`[data-path="personel.${bosI}.ad"]`); el.value = ''; fire(el, 'input'); }
  // beyannameden boş satıra eklenen kişi de yeni kimlik alır
  { const bi = ev('S.personel.findIndex((p) => bosPersonelSatiri(p))'), bid = ev(`S.personel[${bi}].id`), yedek = J('S');
    ev(`faturaUygula({ tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'h|1', kurum: 'Hayali Kurum', butceYili: S.meta.butceYili, mizan: [], dagilim: [], digerGelir: [], personel: { ay: '2027-09', kisiler: [{ ad: 'Bey.. Hay..', grup: 'Eğitim', meslek: '2341.04', gun: 30, brut: 50000, giris: null }] } })`);
    ok(ev(`S.personel[${bi}].ad`) === 'Bey.. Hay..' && ev(`S.personel[${bi}].id`) !== bid, 'beyannameden boş satıra eklenen kişi yeni kimlik aldı');
    ev(`loadObj(${JSON.stringify(yedek)}); FATURA_MSG = null; go('personel');`); }
  ok(!!q('[data-act="ik-olustur"]') && /İK için düzenleme dosyası oluştur/.test(q('[data-act="ik-olustur"]').textContent) && !!q('[data-act="ik-iceri"]') && /Personeli içeri al/.test(q('[data-act="ik-iceri"]').textContent), 'Personel sayfasında iki düğme');
  const dl = []; w.__dl = dl; ev(`download = function (n, t, ty) { window.__dl.push([n, t, ty]); }`);
  const anaS = J('S'), anaY = ev('R.personelToplam.Y');
  fire(q('[data-act="ik-olustur"]'), 'click');
  await bekle(() => q('#ikPerde #ikP2'));
  ok(/Kişisel veri içerir; yalnız yetkili kişiyle paylaşın; parolayı dosyayla aynı kanaldan göndermeyin\./.test(q('#ikPerde').textContent) && /kurtarma yolu yoktur/.test(q('#ikPerde').textContent), 'oluştururken kişisel veri uyarısı ve “kurtarma yolu yoktur”');
  ok(q('#ikP1').type === 'password' && q('#ikP2').type === 'password', 'parola kutuları gizli yazı (iki kez)');
  q('#ikP1').value = 'kisa1'; q('#ikP2').value = 'kisa1'; fire(q('#ikPTamam'), 'click');
  ok(/en az 8 karakter/.test(q('#ikPMsg').textContent) && dl.length === 0, '8 karakterden kısa parola reddedildi');
  q('#ikP1').value = PAROLA; q('#ikP2').value = PAROLA + 'x'; fire(q('#ikPTamam'), 'click');
  ok(/aynı değil/.test(q('#ikPMsg').textContent) && dl.length === 0, 'iki parola farklı → reddedildi');
  q('#ikP1').value = PAROLA; q('#ikP2').value = PAROLA; fire(q('#ikPTamam'), 'click');
  await bekle(() => dl.length === 1);
  ok(/^Personel_IK_Duzenleme_Hayali_Kurum_\d{4}_.*\.html$/.test(dl[0][0]) && dl[0][2] === 'text/html' && !q('#ikPerde'), 'dosya indi: ' + dl[0][0]);
  const h = dl[0][1];
  const duz = [...ADLAR, ...NETLER.map(String), ...NETLER.map((n) => n.toLocaleString('tr-TR')), PAROLA];
  ok(duz.every((s) => h.indexOf(s) < 0), 'dosyanın HTML’inde kişi adı, net tutar ve parola düz metin olarak YOK');
  const gd = new JSDOM(h).window.document, gel = gd.getElementById('ik-personel-verisi'), gom = gel ? JSON.parse(gel.textContent) : {};
  ok(h.startsWith('<!DOCTYPE html>') && gd.querySelectorAll('#ik-personel-verisi').length === 1 && !gd.getElementById('fatura-verisi') && !gd.getElementById('norm-kadro-verisi'), 'tek HTML: bir gömülü şifreli kap, program / norm verisi yok');
  ok(gom.tur === 'okulist-ik-personel' && gom.okul === 'Hayali Kurum' && gom.kap && gom.kap.tur >= 200000 && gom.kap.alg === 'PBKDF2-SHA256/AES-GCM-256' && gom.kap.tuz && gom.kap.iv, 'kap: PBKDF2-SHA256 ≥ 200.000 tur + AES-GCM, tuz ve iv');
  ok(JSON.stringify(Object.keys(gom).sort()) === JSON.stringify(['butceYili', 'kap', 'okul', 'surum', 'tarih', 'tur']), 'kabın dışında yalnız tür, sürüm, kurum, yıl ve tarih');
  {   // kap Node'un kendi Web Crypto'suyla çözülür: personel maliyeti / norm kadro dışındaki her şey varsayılan
    const wc = nodeCrypto.webcrypto, b = (x) => Buffer.from(x, 'base64');
    const hk = await wc.subtle.importKey('raw', Buffer.from(PAROLA), 'PBKDF2', false, ['deriveKey']);
    const k = await wc.subtle.deriveKey({ name: 'PBKDF2', salt: b(gom.kap.tuz), iterations: gom.kap.tur, hash: 'SHA-256' }, hk, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    const ds = JSON.parse(Buffer.from(await wc.subtle.decrypt({ name: 'AES-GCM', iv: b(gom.kap.iv) }, k, b(gom.kap.veri))).toString('utf8')).s;
    const V = J('normalize(clone(DEFAULTS))'), KALIR = J('IK_PARAM_KALIR');
    const pFark = Object.keys(Object.assign({}, ds.params, V.params)).filter((x) => KALIR.indexOf(x) < 0 && !/Surum$/.test(x) && JSON.stringify(ds.params[x]) !== JSON.stringify(V.params[x]));
    ok(KALIR.indexOf('donem') < 0 && JSON.stringify(ds.params.donem) === JSON.stringify(V.params.donem), 'kayıt dönemleri ve dönem indirimleri kapta varsayılan');
    ok(!pFark.length && ds.params.hedefMarj === V.params.hedefMarj && JSON.stringify(ds.params.kademeFark) === JSON.stringify(V.params.kademeFark), 'çözülen kapta fiyat, pazarlık, indirim, nakit varsayımları varsayılan' + (pFark.length ? ': ' + pFark.join(', ') : ''));
    const OGR_KALIR = ['mevcut', 'yen', 'yeni', 'sube', 'kiz', 'kizSube'];
    const oFark = ds.ogr.flatMap((r, j) => Object.keys(Object.assign({}, r, V.ogr[j])).filter((x) => OGR_KALIR.indexOf(x) < 0 && JSON.stringify(r[x]) !== JSON.stringify(V.ogr[j][x])));
    ok(!oFark.length && ds.ogr.every((r) => r.yen.slice(1).every((x) => x === null) && r.yeni.every((x) => x === null)), 'öğrenciden yalnız sınıf başına öğrenci, şube, kız öğrenci / şube' + (oFark.length ? ': ' + [...new Set(oFark)].join(', ') : ''));
    ok(['ucret', 'ig', 'mizan', 'dagilim', 'basit'].every((x) => JSON.stringify(ds[x]) === JSON.stringify(V[x])) && !ds.fatura, 'ücret, gider, mizan, aylık dağılım, basit giriş varsayılan; program verisi yok');
    ok(JSON.stringify(ds.personel.map((p) => p.ad)) === JSON.stringify(J('S.personel.map((p) => p.ad)')) && JSON.stringify(ds.norm) === JSON.stringify(J('S.norm')), 'personel ve norm kadro tam');
  }
  ok(h.indexOf('data:image/png') < 0 && h.indexOf('OkuList') < 0, 'dosyada logo yok');
  // ikinci dosya aynı veriden farklı tuz / iv
  fire(q('[data-act="ik-olustur"]'), 'click'); await bekle(() => q('#ikPerde #ikP2'));
  q('#ikP1').value = PAROLA; q('#ikP2').value = PAROLA; fire(q('#ikPTamam'), 'click'); await bekle(() => dl.length === 2);
  const gom2 = JSON.parse(new JSDOM(dl[1][1]).window.document.getElementById('ik-personel-verisi').textContent);
  ok(gom2.kap.tuz !== gom.kap.tuz && gom2.kap.iv !== gom.kap.iv, 'her dosyada rastgele tuz ve iv');

  // ================================================================ (B) İK dosyasının açılışı
  const I = ac(h);
  await uyu(80);
  ok(!!I.q('#ikPerde #ikP1') && !I.q('#ikPerde #ikP2') && /kurtarma yolu yoktur/.test(I.q('#ikPerde').textContent), 'dosya açılınca parola isteniyor');
  ok(I.ev('S.personel.every((p) => !p.ad)') && ADLAR.every((a) => I.w.document.body.textContent.indexOf(a) < 0), 'parola girilmeden sayfada ve çalışmada kişi verisi yok');
  I.q('#ikP1').value = 'Yanlis-Parola-1'; I.fire(I.q('#ikPTamam'), 'click');
  await bekle(() => I.q('#ikPMsg').textContent);
  ok(I.q('#ikPMsg').textContent === 'Parola yanlış ya da dosya bozuk.' && I.ev('S.personel.every((p) => !p.ad)') && !!I.q('#ikPerde'), 'yanlış parola: tek satır Türkçe ileti, veri yok');
  I.q('#ikP1').value = PAROLA; I.fire(I.q('#ikPTamam'), 'click');
  await bekle(() => !I.q('#ikPerde') && I.ev('IK_AKTIF'));
  ok(I.ev('CUR') === 'personel' && I.ev('S.personel[0].ad') === ADLAR[0] && I.ev('S.personel[1].mevcutNet') === NETLER[1], 'doğru parola: Personel sayfası, kişiler geldi');
  const gorunen = Array.from(I.w.document.querySelectorAll('#nav a')).filter((a) => a.style.display !== 'none').map((a) => a.dataset.v);
  ok(JSON.stringify(gorunen) === JSON.stringify(['personel', 'yardim']), 'menüde yalnız Personel ve Yardım: ' + gorunen.join(', '));
  I.ev(`go('ucret')`); ok(I.ev('CUR') === 'personel', 'başka sayfaya gidiş Personel’e döner');
  ok(!!I.q('#ikOzet') && !!I.q('[data-act="ik-kaydet"]') && !I.q('[data-act="ik-olustur"]') && !I.q('[data-act="ik-iceri"]'), 'salt okunur maliyet / maaş artışı özeti ve “Değişiklikleri kaydet”');
  ok(Math.abs(I.ev('R.personelToplam.Y') - anaY) < 0.5 && I.q('#ikOzet').querySelectorAll('input').length === 0, 'özetteki personel maliyeti ana çalışmayla aynı; özet salt okunur');
  ok(I.ev('S.ucret.ilan.every ? true : true') && I.ev('!S.fatura') && I.ev('JSON.stringify(S.ucret) === JSON.stringify(DEFAULTS.ucret) && JSON.stringify(S.ig) === JSON.stringify(DEFAULTS.ig)'), 'dosyada ücret, gider ve program verisi yok');
  // İK'nın düzeltmeleri: ad düzeltmesi, maaş, kişi çıkarma, yeni kişi, ders saati
  const yazI = (yol, v, t) => { const el = I.q(`[data-path="${yol}"]`); el.value = v; I.fire(el, t || 'input'); };
  yazI('personel.0.ad', 'Hayali Ayşe Denemeci');
  yazI('personel.1.mevcutNet', '55000');
  yazI('personel.2.ad', '');
  const yeniI = I.ev('S.personel.findIndex((p) => !p.ad)');
  yazI(`personel.${yeniI}.ad`, 'Hayali Yeni Kişi');
  I.ev(`S.personel[${yeniI}].sinif = S.personel[1].sinif; S.personel[${yeniI}].gorev = S.personel[1].gorev; S.personel[${yeniI}].tur = 'Kadrolu'; S.personel[${yeniI}].mevcutNet = 41000; touch();`);
  const md0 = anaS.personel[0].ekDers === null ? 0 : anaS.personel[0].ekDers;      // ek ders saati: maliyeti değiştirir
  yazI('personel.0.ekDers', String(md0 + 3));
  const yeniSatir = I.J(`S.personel[${yeniI}]`);
  // eski sürüm durumu: iki taraf aynı boş satıra (aynı kimlik) farklı kişi ekledi – kimlik yenilenmeden (doğrudan veri)
  const ortakI = I.ev('S.personel.findIndex((p) => !p.ad)'), ortakId = I.ev(`S.personel[${ortakI}].id`);
  I.ev(`S.personel[${ortakI}].ad = 'Hayali İK Eki'; S.personel[${ortakI}].sinif = S.personel[1].sinif; S.personel[${ortakI}].gorev = S.personel[1].gorev; S.personel[${ortakI}].tur = 'Kadrolu'; S.personel[${ortakI}].mevcutNet = 43000; touch();`);
  const ikEki = I.J(`S.personel[${ortakI}]`);
  { const k = I.ev('S.personel.findIndex((p) => !p.ad)'), el = I.q(`[data-path="personel.${k}.ad"]`); el.value = 'Hayali Ortak Ad'; I.fire(el, 'input'); }
  await uyu(1200);
  const depo = JSON.stringify(Object.keys(I.w.localStorage).map((k) => [k, I.w.localStorage.getItem(k)]));
  ok(/\|ik\|/.test(depo) && [...ADLAR, 'Hayali Ayşe Denemeci', 'Hayali Yeni Kişi', '55000'].every((s) => depo.indexOf(s) < 0), 'tarayıcı kaydı yalnız şifreli (kişi adı / tutar yok)');
  I.w.__dl = []; I.ev(`download = function (n, t, ty) { window.__dl.push([n, t, ty]); }`);
  I.fire(I.q('[data-act="ik-kaydet"]'), 'click');
  await bekle(() => I.w.__dl.length === 1);
  const akt = I.w.__dl[0][1], ao = JSON.parse(akt);
  ok(/^Personel_IK_Degisiklik_Hayali_Kurum_\d{4}_.*\.json$/.test(I.w.__dl[0][0]) && ao.tur === 'okulist-ik-aktarim' && ao.kap && ao.kap.tur >= 200000, 'Değişiklikleri kaydet → şifreli aktarım dosyası');
  ok([...ADLAR, 'Hayali Ayşe Denemeci', 'Hayali Yeni Kişi', '55000', '41000', PAROLA].every((s) => akt.indexOf(s) < 0), 'aktarım dosyasında kişi adı / tutar düz metin yok');
  // aynı dosya yeniden açılınca şifreli kayıttan düzeltmeler gelir
  const I2 = ac(h); I2.w.localStorage.setItem(Object.keys(I.w.localStorage).find((k) => /\|ik\|/.test(k)), I.w.localStorage.getItem(Object.keys(I.w.localStorage).find((k) => /\|ik\|/.test(k))));
  await uyu(60); I2.q('#ikP1').value = PAROLA; I2.fire(I2.q('#ikPTamam'), 'click');
  await bekle(() => I2.ev('IK_AKTIF'));
  ok(I2.ev('S.personel[0].ad') === 'Hayali Ayşe Denemeci', 'yeniden açılışta şifreli tarayıcı kaydındaki düzeltmeler geldi');

  // aynı İK dosyası iki sekmede (V.1.1.7): son yazan öbürünü sessizce ezmez
  const ikAnahtar = Object.keys(I2.w.localStorage).find((k) => /\|ik\|/.test(k)), ikKap = () => I2.w.localStorage.getItem(ikAnahtar);
  const olunca = (kosul) => bekle(kosul).catch(() => {}), ilkKap = ikKap();          // kayıt gecikmeli ve şifrelidir: süre değil sonuç beklenir
  I2.ev(`S.personel[1].mevcutNet = 55001; touch();`); await olunca(() => ikKap() !== ilkKap && /Şifreli kaydedildi/.test(I2.q('#savest').textContent));
  const kendi = ikKap(); ok(!I2.q('#depoCakisma') && /Şifreli kaydedildi/.test(I2.q('#savest').textContent), 'tek sekme: kayıt eskisi gibi, uyarı yok');
  const obur = JSON.stringify({ ...JSON.parse(kendi), obur: 1 });          // öbür sekmenin kaydı
  I2.w.localStorage.setItem(ikAnahtar, obur);
  I2.ev(`S.personel[1].mevcutNet = 55002; touch();`); await olunca(() => !!I2.q('#depoCakisma')); await uyu(300);
  ok(ikKap() === obur && !!I2.q('#depoCakisma') && !I2.q('#depoCakisma [data-act="backup"]'), 'başka sekme yazdıysa şifreli kayıt ezilmez, uyarı çıkar (şifresiz yedek önerilmez)');
  I2.ev(`ACT['depo-yaz']()`); await olunca(() => ikKap() !== obur && !I2.q('#depoCakisma'));
  ok(ikKap() !== obur && !I2.q('#depoCakisma'), '“Bu sekmedekini kaydet” onayla yazar');
  I2.w.localStorage.setItem(ikAnahtar, obur);
  I2.w.dispatchEvent(new I2.w.StorageEvent('storage', { key: ikAnahtar, newValue: obur }));
  ok(!!I2.q('#depoCakisma'), 'öbür sekme yazdığı anda uyarı çıkar');

  // ================================================================ (B) ana çalışmada içeri alma
  ev(`loadObj(${JSON.stringify(anaS)}); go('personel');`);
  ev(`S.personel[0].ekDers = ${md0 + 2}; touch();`);          // ana çalışmada da değişti (ör. norm kadro dosyasıyla) → çakışma
  ok(ev(`S.personel[${ortakI}].id`) === ortakId && !ev(`S.personel[${ortakI}].ad`), 'ana çalışmada aynı satır boş, aynı kimlik');
  ev(`S.personel[${ortakI}].ad = 'Hayali Ana Eki'; S.personel[${ortakI}].tur = 'Kadrolu'; S.personel[${ortakI}].mevcutNet = 42000; touch();`);
  const canId0 = ev('S.personel[1].id');
  { const el = q('[data-path="personel.1.ad"]'); el.value = ''; fire(el, 'input'); el.value = ADLAR[1]; fire(el, 'input'); }
  const canId1 = ev('S.personel[1].id');
  ok(canId1 !== canId0 && ev('S.personel[1].mevcutNet') === NETLER[1], 'ana çalışmada ad silinip yeniden yazıldı: yeni kimlik, maaş aynı');
  { const k = ev('S.personel.findIndex((p) => !p.ad)'), el = q(`[data-path="personel.${k}.ad"]`); el.value = 'Hayali Ortak Ad'; fire(el, 'input'); }
  const once = J('S'), y0 = ev('R.personelToplam.Y');
  const sonuc = ev(`ikIceriMetin(${JSON.stringify(akt)}); 1`);
  await bekle(() => q('#ikPerde #ikP1'));
  ok(sonuc === 1 && !q('#ikPerde #ikP2'), 'içeri alırken parola soruluyor');
  q('#ikP1').value = 'Yanlis-Parola-1'; fire(q('#ikPTamam'), 'click');
  await bekle(() => q('#ikPMsg').textContent);
  ok(q('#ikPMsg').textContent === 'Parola yanlış ya da dosya bozuk.' && !q('#ikIceriKart'), 'yanlış parola: ileti, özet yok');
  q('#ikP1').value = PAROLA; fire(q('#ikPTamam'), 'click');
  await bekle(() => q('#ikIceriKart'));
  ok(JSON.stringify(J('S')) === JSON.stringify(once), 'onaydan önce çalışma değişmedi');
  const kart = q("#ikIceriKart").textContent; if (process.env.IKD) { console.log(kart); console.log(JSON.stringify(J("IK_BEKLEYEN.f.cak")), JSON.stringify(J("IK_BEKLEYEN.f.maas"))); }
  ok(/Eklenen kişiler \(2\)/.test(kart) && kart.indexOf('Hayali Yeni Kişi') >= 0 && kart.indexOf('Hayali İK Eki') >= 0, 'özet: eklenen kişiler (aynı kimlikle iki tarafta eklenen İK kişisi yeni sayıldı)');
  ok(!/Hayali Ana Eki/.test(kart), 'ana çalışmanın aynı kimlikli kişisi “adı düzeltilen” değil');
  ok(/Ana çalışmada aynı adlı kişi \(2\)/.test(kart) && /Ana çalışmada aynı adlı kişi var; aynı kişiyse “Aynı kişi” seçin/.test(kart) && q('#ikAdEs').textContent.indexOf(ADLAR[1]) >= 0 && q('#ikAdEs').textContent.indexOf('Hayali Ortak Ad') >= 0
    && q('#ikAdEs').querySelectorAll('input[value="ayni"]:checked').length === 2, 'aynı adlı iki kişi (yeniden yazılan ad, iki tarafın ayrı eklediği) uyarıyla; varsayılan “Aynı kişi”');
  ok(!/Eklenen kişiler \(2\)[^]*Hayali Ortak Ad[^]*Çıkan/.test(kart) && J('IK_BEKLEYEN.f.ekl').indexOf(ADLAR[1]) < 0 && J('IK_BEKLEYEN.f.ekl').indexOf('Hayali Ortak Ad') < 0, 'aynı adlı kişiler “eklenen” sayılmadı');
  {   // “Ayrı kişi” seçilince eklenen olur, geri “Aynı kişi”
    const y1a = J('IK_BEKLEYEN.f').y1, r2 = Array.from(q('#ikAdEs').querySelectorAll('tr')).find((tr) => tr.textContent.indexOf('Hayali Ortak Ad') >= 0).querySelector('input[value="ayri"]');
    r2.checked = true; fire(r2, 'change');
    ok(J('IK_BEKLEYEN.f.ekl').indexOf('Hayali Ortak Ad') >= 0 && /Eklenen kişiler \(3\)/.test(q('#ikIceriKart').textContent) && J('IK_BEKLEYEN.f').y1 !== undefined && y1a !== null, '“Ayrı kişi” seçilince eklenen kişi oldu');
    const r3 = Array.from(q('#ikAdEs').querySelectorAll('tr')).find((tr) => tr.textContent.indexOf('Hayali Ortak Ad') >= 0).querySelector('input[value="ayni"]');
    r3.checked = true; fire(r3, 'change');
    ok(J('IK_BEKLEYEN.f.ekl').indexOf('Hayali Ortak Ad') < 0, 'yeniden “Aynı kişi”');
  }
  ok(/Çıkan kişiler \(1\)/.test(kart) && kart.indexOf(ADLAR[2]) >= 0, 'özet: çıkan kişi');
  ok(/Adı düzeltilen \(aynı kişi\) \(1\)/.test(kart) && kart.indexOf('Hayali Ayşe Denemeci') >= 0 && !/Eklenen kişiler \(1\)[^]*Hayali Ayşe Denemeci/.test(kart.split('Çıkan')[0]), 'ad düzeltmesi aynı kişi (yeni kişi sayılmadı)');
  ok(/Maaşı değişenler \(1\)/.test(kart) && kart.indexOf(ADLAR[1]) >= 0 && /51\.234 → 55\.000 TL/.test(kart), 'özet: maaşı değişen (51.234 → 55.000)');
  ok(!!q('#ikCakisma') && q('#ikCakisma').querySelectorAll('tbody tr').length === 1 && /Ders saati çakışması \(1\)/.test(kart), 'ders saati çakışması ayrıca listelendi');
  // beklenen maliyet: elle uygulanmış aday
  const beklenenY = ev(`(() => { const x = clone(S); const p0 = x.personel[0]; p0.ad = 'Hayali Ayşe Denemeci'; p0.ekDers = ${md0 + 3}; x.personel[1].mevcutNet = 55000;
    const b = ${JSON.stringify(yeniSatir)}; delete b.belge; x.personel[2] = b;
    const e2 = ${JSON.stringify(ikEki)}; e2.id = 'yeni-ik'; x.personel[x.personel.findIndex((p) => bosPersonelSatiri(p))] = e2;
    return E.compute(normalize(x)).personelToplam.Y; })()`);
  const f = J('IK_BEKLEYEN.f');
  ok(Math.abs(f.y0 - y0) < 0.5 && Math.abs(f.y1 - beklenenY) < 0.5 && Math.abs(f.y1 - f.y0) > 1, `maliyet farkı doğru: ${Math.round(f.y0)} → ${Math.round(f.y1)} (elle ${Math.round(beklenenY)})`);
  const F = (v) => Math.round(v).toLocaleString('tr-TR');
  ok(q('#ikIceriToplam').textContent.indexOf(F(f.y0)) >= 0 && q('#ikIceriToplam').textContent.indexOf(F(f.y1)) >= 0, 'özette toplam tutarlar yazılı');
  // çakışmada “Ana çalışma” seçimi
  const r = q('#ikCakisma input[value="ana"]'); r.checked = true; fire(r, 'change');
  ok(q('#ikCakisma input[value="ana"]').checked && Math.abs(J('IK_BEKLEYEN.f').y1 - f.y1) > 0.001, 'çakışmada “Ana çalışma” seçilince tutar yeniden hesaplandı');
  fire(q('[data-act="ik-uygula"]'), 'click');
  const son = J('S');
  const id0 = once.personel[0].id, p0 = son.personel.find((p) => p.id === id0);
  ok(p0 && p0.ad === 'Hayali Ayşe Denemeci' && p0.ekDers === md0 + 2, 'onay: ad düzeltildi, aynı kimlik; çakışmada ana çalışmanın saati geçerli');
  ok(son.personel.find((p) => p.ad === ADLAR[1]).mevcutNet === 55000 && !son.personel.some((p) => p.ad === ADLAR[2]) && son.personel.some((p) => p.ad === 'Hayali Yeni Kişi'), 'maaş değişti, çıkan kişi silindi, yeni kişi eklendi');
  ok(son.personel.filter((p) => p.ad === ADLAR[1]).length === 1 && son.personel.find((p) => p.ad === ADLAR[1]).id === canId1 && son.personel.find((p) => p.ad === ADLAR[1]).mevcutNet === 55000,
    'yeniden yazılan ad: tek satır, ana çalışmanın kimliğiyle, İK’nın maaşı (çift sayım yok)');
  ok(son.personel.filter((p) => p.ad === 'Hayali Ortak Ad').length === 1, 'iki tarafın ayrı eklediği aynı adlı kişi tek satır');
  ok(son.personel.some((p) => p.ad === 'Hayali Ana Eki' && p.id === ortakId) && son.personel.some((p) => p.ad === 'Hayali İK Eki' && p.id !== ortakId) && new Set(son.personel.map((p) => p.id)).size === son.personel.length, 'aynı kimlikli iki kişi de kaldı (İK kişisi yeni kimlikle); kimlikler tekil');
  ok(['ucret', 'ogr', 'norm', 'params', 'meta', 'ig', 'mizan'].every((k) => JSON.stringify(son[k]) === JSON.stringify(once[k])), 'yalnız personel değişti (ücret, öğrenci, norm kadro, varsayımlar, gider aynı)');
  ok(!!q('#ikGeriMsg') && !q('#ikIceriKart'), '“Geri al” iletisi');
  fire(q('[data-act="ik-geri"]'), 'click');
  ok(JSON.stringify(J('S.personel')) === JSON.stringify(once.personel) && !q('#ikGeriMsg'), 'Geri al: önceki personel listesi');
  // kurum / yıl uyuşmazlığı
  ev(`S.meta.okul = 'Başka Hayali Kurum'; S.meta.butceYili = S.meta.butceYili + 1; touch();`);
  ev(`ikIceriMetin(${JSON.stringify(akt)})`); await bekle(() => q('#ikPerde #ikP1'));
  q('#ikP1').value = PAROLA; fire(q('#ikPTamam'), 'click'); await bekle(() => q('#ikIceriKart'));
  ok(/Dosya başka bir kurumun/.test(q('#ikIceriKart').textContent) && /başka bir bütçe yılının/.test(q('#ikIceriKart').textContent), 'kurum / yıl uyuşmazlığında uyarı');
  fire(q('[data-act="ik-vazgec"]'), 'click'); ok(!q('#ikIceriKart'), 'Vazgeç: özet kapandı');
  ev(`ikIceriMetin('{"tur":"baska"}')`); ok(/İK personel dosyası değil/.test(w.__uyari[w.__uyari.length - 1] || ''), 'başka türde dosya reddedildi');

  ok(!errors.length, 'sayfa hatası yok' + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''));
  console.log(fail ? `\n${fail} DENETİM BAŞARISIZ` : '\nGEÇTİ');
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.log('  ✗ hata:', e && e.stack || e); process.exit(1); });
