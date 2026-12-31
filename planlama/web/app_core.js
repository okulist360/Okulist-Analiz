'use strict';
/* Kayıt Ücreti Planlama – arayüz çekirdeği (durum, kayıt, giriş hücreleri, tablolar) */
const E = Engine;
const KADEME = E.KADEME, AYLAR = E.AYLAR;
// Tarayıcı kaydı KURUM BAŞINA ayrıdır (Kuzey dosyası açılınca tarayıcıdaki Güney çalışması gelmesin:
// bütün Kayıt Ücreti dosyaları tarayıcıda aynı yeri kullanıyordu). Okulist Analiz'in ürettiği dosya kendi kurumunun yerini açar;
// boş çalışma (gömülü verisiz dosya) genel yeri kullanır. Eski sürümde genel yere kaydedilmiş kuruma bağlı çalışma kendi yerine taşınır.
const STORE_BASE = 'kucret_planlama_v1';
let STORE_KEY = STORE_BASE;
const kurumAdiAnahtar = (k) => String(k || '').trim().toLocaleLowerCase('tr-TR').replace(/\s+/g, ' ');
const kurumDepoAnahtari = (k) => STORE_BASE + '|kurum|' + kurumAdiAnahtar(k);
function okuDepo(k) { try { const t = localStorage.getItem(k); return t ? JSON.parse(t) : null; } catch (e) { STORAGE_OK = false; return null; } }
let DEPO_NOTU = null;
// Çalışmanın kimin olduğu: okul adı gerçek bir adsa (boş / “Örnek Okul” değilse) ve faturadaki kurumdan farklıysa çalışma OKUL ADININ
// kurumuna aittir (eski sürümde Güney çalışmasına Kuzey faturası işlenmiş, okul adı ve personel
// Güney'da kalmıştı). Kullanıcı “bu kuruma ait” derse (ui.kurumOnay) ad farkına bakılmaz.
const gercekAd = (a) => !!a && String(a).trim() !== '' && String(a).trim() !== 'Örnek Okul';
function calismaKurumu(x) {
  const okul = x && x.meta && x.meta.okul, fk = x && x.fatura && x.fatura.kurum;
  if (fk && x.ui && x.ui.kurumOnay === kurumAdiAnahtar(fk)) return fk;
  return gercekAd(okul) ? okul : (fk || null);
}
function depoSec(FV) {
  const tasi = (kaynak, hedef, x) => {        // hedef doluysa üzerine yazılmaz, ayrı bir yere konur; konduğu yeri döndürür
    try { const yer = localStorage.getItem(hedef) ? STORE_BASE + '|ayrilan|' + Date.now() : hedef; localStorage.setItem(yer, JSON.stringify(x)); localStorage.removeItem(kaynak); return yer; } catch (e) { return null; }
  };
  const g = okuDepo(STORE_BASE);
  if (g && g.fatura && g.fatura.kurum) tasi(STORE_BASE, kurumDepoAnahtari(calismaKurumu(g)), g);
  if (!FV || !FV.kurum) { STORE_KEY = STORE_BASE; return; }
  STORE_KEY = kurumDepoAnahtari(FV.kurum);
  const m = okuDepo(STORE_KEY), mk = m && calismaKurumu(m);
  if (m && mk && kurumAdiAnahtar(mk) !== kurumAdiAnahtar(FV.kurum)) {      // bu kurumun yerinde başka kurumun (adını taşıyan) çalışması
    DEPO_NOTU = { okul: mk, kurum: FV.kurum, hedef: tasi(STORE_KEY, kurumDepoAnahtari(mk), m) };
  }
  const g2 = okuDepo(STORE_BASE);              // faturasız başlanmış çalışma bu kurumun adını taşıyorsa ona aittir
  if (!okuDepo(STORE_KEY) && g2 && g2.meta && kurumAdiAnahtar(g2.meta.okul) === kurumAdiAnahtar(FV.kurum)) tasi(STORE_BASE, STORE_KEY, g2);
}
function depoNotuHtml() {
  if (!DEPO_NOTU) return '';
  return `<div class="msg e" id="depoNotu">Bu tarayıcıda <b>${esc(DEPO_NOTU.kurum)}</b> için kayıtlı çalışmanın okul adı <b>${esc(DEPO_NOTU.okul)}</b> idi
(önceki sürümde iki kurumun çalışması karışmış olabilir). O çalışmaya dokunulmadı: <b>${esc(DEPO_NOTU.okul)}</b> çalışması olarak ayrıldı
(kendi dosyasıyla açılır). <b>${esc(DEPO_NOTU.kurum)}</b> için yeni çalışma açıldı.
${DEPO_NOTU.hedef ? `<button class="btn sm noprint" data-act="depo-geri">Hayır, o çalışma ${esc(DEPO_NOTU.kurum)} çalışmasıydı (yalnız adını değiştirmiştim) – geri al</button>` : ''}</div>`;
}
function digerCalismalar() {       // bu tarayıcıda kayıtlı öbür kurumların çalışmaları (yalnız bilgi)
  const ad = [];
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k === STORE_KEY || !(k === STORE_BASE || k.indexOf(STORE_BASE + '|') === 0)) continue;
      const x = okuDepo(k); if (x) ad.push(k === STORE_BASE ? `${(x.meta && x.meta.okul) || 'adsız'} (boş çalışma dosyasıyla açılır)` : (calismaKurumu(x) || '?'));
    }
  } catch (e) { /* tarayıcı kaydı yok */ }
  return ad;
}
// Tahminler – kayıtlı çalışmada farklıysa kendiliğinden değişmez; Başlangıç'ta uyarı + düğme
// Açık yıl etiketleri.
// Yıl sabit yazılmaz: çalışmanın bütçe yılından (S.meta.butceYili; eğitim-öğretim yılının başladığı yıl)
// türer. YIL(k) = bütçe yılı + k (ör. 2027); DONEM(k) = bütçe dönemi (Eylül–Ağustos) etiketi (ör. 2027–28). Bütçe yılı değişince ya da
// yıl devrinde yillariGuncelle (updateAll) metni tazeler. Ocak 2027 asgari ücreti = bütçe yılının Ocak'ı; bütçe dönemi Eylül 2027 – Ağustos 2028.
const yilSay = (k) => { try { return S && S.meta ? E.N(S.meta.butceYili) + k : ''; } catch (e) { return ''; } };   // S henüz kurulmadıysa boş (updateAll doldurur)
const donemYaz = (y) => (y === '' ? '' : `${y}–${String(y + 1).slice(2)}`);
const YIL = (k) => `<span class="yil" data-yo="${k}">${yilSay(k)}</span>`;
const DONEM = (k) => `<span class="yil" data-yo="${k || 0}" data-donem="1">${donemYaz(yilSay(k || 0))}</span>`;
function yillariGuncelle(root) {
  $$('.yil[data-yo]', root).forEach((el) => { const y = yilSay(Number(el.dataset.yo)); const t = el.dataset.donem ? donemYaz(y) : String(y); if (el.textContent !== t) el.textContent = t; });
}
const TAHMIN_ALANLARI = [['asgOcak0', () => `Asgari ücret (net) – ${YIL(-1)} Ocak (şu an geçerli)`, 'tl'], ['asgOcak1', () => `Asgari ücret (net) – ${YIL(0)} Ocak`, 'tl'],
  ['asgOcak2', () => `Asgari ücret (net) – ${YIL(1)} Ocak`, 'tl'], ['enflasyon', () => `Yıllık enflasyon – ${YIL(0)} (işletme giderleri)`, 'pct'], ['enflasyon2', () => `Yıllık enflasyon – ${YIL(1)}`, 'pct']];
function tahminFarklari() {
  if (!S || !S.params || (S.ui && S.ui.tahminKapat) || Number(S.meta.butceYili) !== Number(DEFAULTS.meta.butceYili)) return [];
  return TAHMIN_ALANLARI.filter(([k]) => k !== 'asgOcak1' && S.params[k] !== DEFAULTS.params[k]);      // açıklanan asgari ücret: asgariHtml
}
// Açıklanan (kesin) asgari ücret: başlangıç değerlerindeki bütçe yılının Ocak neti (2027: brüt 42.966,00 → net 36.521,10).
// Tek giriş nettir; brüt, SGK tavanı ve asgari ücret istisnaları motorda ondan hesaplanır. Kayıtlı çalışma kendi değeriyle kalır; değeri
// farklıysa Başlangıç'ta bilgi satırı ve düğme çıkar. Alan takvim yılına göre bulunur (yılı devredilmiş çalışmada bir önceki kutudur).
function acikAsgari() {
  const p = DEFAULTS.params, net = p.asgOcak1, brut = net / (1 - p.sgkIsci);
  return { yil: Number(DEFAULTS.meta.butceYili), net, brut, tavan: brut * p.sgkTavanKat };
}
function asgariAlan() {
  if (!S || !S.params) return null;
  const k = 1 + acikAsgari().yil - Number(S.meta.butceYili);
  return k >= 0 && k <= 2 ? 'asgOcak' + k : null;
}
function asgariHtml() {
  const k = asgariAlan(); if (!k || (S.ui && S.ui.asgariKapat)) return '';
  const a = acikAsgari(), v = S.params[k];
  if (!E.blank(v) && Math.abs(E.N(v) - a.net) < 0.005) return '';
  return `<div class="msg i" id="asgariMsg"><b>${a.yil} asgari ücreti açıklandı:</b> net ${fmt(a.net, 'd2')} TL (brüt ${fmt(a.brut, 'd2')} TL). Bu çalışmada net <b>${E.blank(v) ? 'boş' : fmt(E.N(v), 'd2') + ' TL'}</b> yazıyor; kendiliğinden değiştirilmedi.
<button class="btn sm noprint" data-act="asgari-uygula">${a.yil} asgari ücretini uygula</button> <button class="btn sm noprint" data-act="asgari-kapat">Bu çalışmadaki kalsın</button></div>`;
}
const asgariNot = () => { const a = acikAsgari(); return `Açıklanan asgari ücret (${a.yil}): net ${fmt(a.net, 'd2')} TL, brüt ${fmt(a.brut, 'd2')} TL; SGK tavanı ${fmt(a.tavan, 'd2')} TL. ${a.yil + 1} Ocak tutarı tahmindir.`; };
// Kayıtlı çalışmanın sonucu sorulmadan değişmez: kural değişikliğinin etkisi önce kopyada hesaplanıp Başlangıç'ta gösterilir
function etkiHesap(degistir) { const s = clone(S); degistir(s); const r = E.compute(s); return { s, r, norm: r.ozet.normAcik - R.ozet.normAcik, kar: r.ozet.vok - R.ozet.vok, gelir: r.ozet.topGelir - R.ozet.topGelir }; }
// eksik giriş varken “etkisi şu kadar” da hesaplanamaz
const farkYaz = (x) => gecersizMi() || x !== x ? '—' : (x > 0.5 ? '+' : '') + fmt(Math.abs(x) < 0.5 ? 0 : x, 'int') + ' TL';
// uygulanan ücretlerden değişenler: aynı kalemde aynı değişimi gören ardışık sınıflar tek yazılır (“1–4. Sınıf eğitim 524.000 → 520.000 TL”)
function ucretNotu(e) {
  if ((R.fiyatEksik || []).length) return '';
  const p = [];
  [['R', 'eğitim'], ['Y', 'etüt'], ['AG', 'takviye'], ['AO', 'yemek'], ['AW', 'kitap']].forEach(([k, ad]) => {
    let son = null;
    R.motor.forEach((o, i) => {
      const a = E.N(o[k]), b = E.N(e.r.motor[i][k]);
      if (Math.abs(a - b) < 0.5) { son = null; return; }
      if (son && son.a === a && son.b === b) son.bit = o.A; else p.push(son = { a, b, ad, bas: o.A, bit: o.A });
    });
  });
  const sinif = (x) => (x.bas === x.bit ? x.bas : /^\d+\. /.test(x.bas) ? `${parseInt(x.bas, 10)}–${x.bit}` : `${x.bas} – ${x.bit}`);
  return p.length ? ` <span class="ucretNotu">Maliyete göre belirlenen ücretler de değişir: ${p.map((x) => `${esc(sinif(x))} ${x.ad} ${fmt(x.a, 'int')} → <b>${fmt(x.b, 'int')} TL</b>`).join('; ')}.</span>` : '';
}
// Kişiye bağlı indirimlerin toplamı %100'ü aşan sınıf: kayıtlı çalışmada eski hesap (gelir 0'ın altına inebilir) kullanıcı seçene kadar sürer
// (params.indirimKurali: 'sinirla' | 'kalsin' | boş = henüz sorulmadı). Böyle sınıfı olmayan kayıtta kural açılışta sessizce açılır – sonuç aynıdır.
let INDIRIM_AC = false, VELI_AC = false;
// Uygulanan kural aynı satırdan geri alınır (V.1.2): karar S.ui.kuralGeri'de durur; “Geri al” kuralı yeniden seçilebilir yapar (alan boşalır).
const KURAL_ALAN = { mahsup: ['ekDersMahsup', 'Dışarıdan gelen atölye / kulüp öğretmeni:', 'okuttuğu saat ek dersten düşülüyor'], ekders: ['ekDersKurali', 'Ek ders gideri:', 'öğretmenlerin kendi bordrosundan (vergi dilimi ve SGK tavanıyla) hesaplanıyor'], indirim: ['indirimKurali', 'İndirimlerin toplamı %100’ü aşan sınıf:', 'gelir 0’ın altına inmeyecek biçimde hesaplanıyor'], burs: ['bursKurali', 'Burs indirimi:', 'burs oranı liste fiyatı üzerinden toplam indirim olarak hesaplanıyor'], ogrtaban: ['ogrTabanKurali', 'Öğrenci artışı:', 'artış, bu yılın toplam öğrencisine (mezun olacaklar dahil) göre hesaplanıyor; hedef kâr toplam gider × hedef kâr oranıdır'], tahsil: ['tahsilKurali', 'Tahsil edilemeyen alacak:', 'kurumlar vergisi tahminini düşürmüyor (kanunen kabul edilmeyen gider)'], ayrilis: ['ayrilisKurali', 'Yıl içi ayrılış:', 'plan dosyasında 610 hesabında gösterilmiyor (fatura kesilmediği için gelir kaydı oluşmaz)'], veli: ['veliKurali', 'Veli Ücret Listesi’ndeki dönem fiyatları:', 'erken kayıt indiriminin etüde ve yemeğe uygulanma seçimine uyuyor'] };
const kuralKaydet = (id) => { S.ui = S.ui || {}; (S.ui.kuralGeri = S.ui.kuralGeri || {})[id] = 1; };
function kuralGeriHtml(id) {
  if (!S || !S.ui || !S.ui.kuralGeri || !S.ui.kuralGeri[id] || E.blank(S.params[KURAL_ALAN[id][0]])) return '';
  return `<div class="msg i" id="${id}GeriMsg"><b>${KURAL_ALAN[id][1]}</b> uygulandı – ${KURAL_ALAN[id][2]}. <button class="btn sm noprint" data-act="kural-geri" data-kural="${id}">Geri al</button> <button class="btn sm noprint" data-act="kural-tamam" data-kural="${id}">Tamam, kalsın</button></div>`;
}
const tasanSinif = () => R.motor.filter((o) => o.indirimTasma);
const sinirUygula = (s) => { s.params.indirimKurali = 'sinirla'; };
function indirimHtml() {
  if (!S || !S.params) return '';
  if (!E.blank(S.params.indirimKurali)) return kuralGeriHtml('indirim');
  const t = tasanSinif(); if (!t.length || gecersizMi()) return '';
  const e = etkiHesap(sinirUygula);
  return `<div class="msg i" id="indirimMsg"><b>İndirimlerin toplamı %100’ü aşan sınıf:</b> bu çalışmada bu sınıfın geliri eksi indirimle (0’ın altında) hesaplanıyor; siz seçmeden değişmez.<ul>${t.map((o) => `<li><b>${esc(o.A)}</b>: kardeş, burs ve personel çocuğu indirimlerinin toplamı %${NF2.format(o.indirimOran * 100)}</li>`).join('')}</ul>Uygularsanız bu sınıfta gelir 0’ın altına inmez. Etkisi: toplam gelir <b>${farkYaz(e.gelir)}</b>, vergi öncesi kâr ${farkYaz(e.kar)}.${ucretNotu(e)} Aynı öğrenci iki indirimde sayıldıysa önce öğrenci sayılarını düzeltin.
<br><button class="btn sm noprint" data-act="indirim-uygula">Uygula</button> <button class="btn sm noprint" data-act="indirim-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// Kayıtlı çalışmada sorulan üç kural (V.1.2): boş = henüz sorulmadı, önceki hesap sürer; “Uygula” / “kalsın” kararı kaydedilir. Etkisi
// olmayan kural sorulmaz. Yeni çalışma ve örnek veri yeni kuralla gelir (build_html.py).
const bursluVar = () => S.ogr.some((r) => E.N(r.burslu) > 0 && E.N(r.bursOran) > 0);
const bursUygula = (s) => { s.params.bursKurali = 'toplam'; };
function kuralSatiri(id, baslik, govde, e, ad) {
  return `<div class="msg i" id="${id}Msg"><b>${baslik}</b> bu çalışma önceki kuralla hesaplanıyor; siz seçmeden değişmez. ${govde} Etkisi: toplam gelir ${R.ozet.topGelir !== R.ozet.topGelir ? '' : `${fmt(R.ozet.topGelir, 'int')} → <b>${fmt(e.r.ozet.topGelir, 'int')} TL</b> `}(${farkYaz(e.gelir)}), vergi öncesi kâr ${farkYaz(e.kar)}.${ucretNotu(e)}
<br><button class="btn sm noprint" data-act="${ad}-uygula">Uygula</button> <button class="btn sm noprint" data-act="${ad}-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// kâr kapısı kapalıyken ya da fark bulunamıyorken etki söylenemez: soru da sorulmaz (V.1.2)
const etkisiz = (e) => gecersizMi() || !(Math.abs(e.gelir) >= 0.5 || Math.abs(e.kar) >= 0.5);
// Burs örneği: en çok burslusu olan sınıfta birinci dönemin tutarları (kardeş vb. yok; 100.000 TL liste fiyatı üzerinden)
function bursOrnek() {
  const r = S.ogr.reduce((a, x) => (E.N(x.burslu) * E.N(x.bursOran) > E.N(a.burslu) * E.N(a.bursOran) ? x : a), S.ogr[0]);
  const d = Math.max(...E.indirimOran(S, S.ogr.indexOf(r)).donem), b = E.N(r.bursOran), yz = (x) => '%' + NF2.format(x * 100);
  return `Örnek (liste 100.000 TL, erken kayıt ${yz(d)}, burs ${yz(b)}): ${fmt(100000 * (1 - d) * (1 - b), 'int')} → <b>${fmt(100000 * Math.min(1 - d, 1 - b), 'int')} TL</b>.`;
}
function bursHtml() {
  if (!S || !S.params || !bursluVar()) return '';
  if (!E.blank(S.params.bursKurali)) return kuralGeriHtml('burs');
  const e = etkiHesap(bursUygula); if (etkisiz(e)) return '';
  return kuralSatiri('burs', 'Burs indirimi:', `Uygularsanız burs oranı liste fiyatı üzerinden toplam indirim olur; burslu öğrenciye erken kayıt ve kayıt yenileme (sadakat) indirimi ayrıca uygulanmaz, büyük olan uygulanır. ${bursOrnek()}`, e, 'burs');
}
// Öğrenci artışının tabanı (V.1.2): önceki hesap yalnız “bu sınıfa geçecek mevcut öğrenci”ye bakar; bu yıl mezun olacak son sınıf tabanda yoktur ve
// öğrenci sayısı değişmeyen okul büyümüş sayılır. Kayıtlı çalışmada etkisiyle sorulur.
// Hedef kârın tek tanımı da bu karara bağlıdır (V.1.2): seçilmemiş / “kalsın” denmiş çalışmada hedef rakamları önceki hesapla kalır
function hedefNotu(e) {
  const o = E.clone(S.params); o.ogrTabanKurali = 'toplam';
  const a = R.hedef.tutar, b = hedefTutar(e.r, o), oa = hedefOgrSay(R, a), ob = hedefOgrSay(e.r, b);
  return Math.abs(a - b) < 0.5 ? '' : ` Hedef kâr da tek tanımla, toplam gider × hedef kâr oranı olarak bulunur: ${fmt(a, 'int')} → <b>${fmt(b, 'int')} TL</b>${oa > 0 && ob > 0 ? `; hedef kârı tutturan öğrenci sayısı ${fmt(oa, 'int')} → <b>${fmt(ob, 'int')}</b>` : ''}.`;
}
const ogrTabanUygula = (s) => { s.params.ogrTabanKurali = 'toplam'; };
function ogrTabanHtml() {
  const o = S && S.params && R.ig && R.ig.top && R.ig.top.ogr; if (!o || S.params.giderYontem !== 'endeks') return '';
  if (!E.blank(S.params.ogrTabanKurali)) return kuralGeriHtml('ogrtaban');
  if (!(o.mevcut > 0) || !(o.mezun > 0)) return '';
  const e = etkiHesap(ogrTabanUygula); if (etkisiz(e)) return '';
  return kuralSatiri('ogrtaban', 'Öğrenci artışı (işletme giderleri):', `Artış yalnız bir üst sınıfa geçecek ${fmt(o.mevcut, 'int')} öğrenciye göre bulunuyor; bu yıl mezun olacak son sınıf sayılmıyor. Uygularsanız bu yılın toplam öğrencisi (${fmt(o.mevcut, 'int')} + mezun olacak ${fmt(o.mezun, 'int')} = ${fmt(o.mevcut + o.mezun, 'int')}) ile bütçe yılının toplamı (${fmt(o.butce, 'int')}) karşılaştırılır: artış ${pctTr(o.artisBy)} → <b>${pctTr(e.r.ig.top.ogr.artisBy)}</b>.${E.blank(S.params.mezunOgr) ? ' Mezun olacak öğrenci sayısı tahmindir (son sınıfa geçecek öğrenci kadar); <a class="lnk" data-go="ogrenci">Öğrenci</a> sayfasından düzeltebilirsiniz.' : ''}${hedefNotu(e)}`, e, 'ogrtaban');
}
// Ek ders gideri (V.1.2.1): önceki hesap herkesi ikinci vergi diliminde ve SGK tavanının altında sayar. params.ekDersKurali 'bordro' = ilgili öğretmenlerin
// kendi bordrosundan; kayıtlı çalışmada etkisiyle sorulur, seçilmeden rakam değişmez.
const ekDersUygula = (s) => { s.params.ekDersKurali = 'bordro'; };
const ekDersAcik = (r) => r.norm.rows.reduce((t, x, i) => t + (x.M > 0 && S.norm.gorevler[i].kapatma === 'Ek ders' ? x.P : 0), 0);      // ek dersle kapatılan norm açığı
function ekDersHtml() {
  if (!S || !S.params || !R.ekDers) return '';
  if (!E.blank(S.params.ekDersKurali)) return kuralGeriHtml('ekders');
  // brüte dahil kirası olan kişinin ders dışı görevi de bu karara bağlıdır: görevin payı, norm açığının birim maliyetinden kirasız bordroyla ayrılır
  const n = ekDersAcik(R), a = R.ekDers.atolye, kg = R.pers.filter((x) => x.kiraBrut && x.gorevBirim > 0).length; if (!(n + a > 0.5) && !kg) return '';
  const e = etkiHesap(ekDersUygula), a1 = e.r.ekDers.atolye, n1 = ekDersAcik(e.r); if (etkisiz(e)) return '';
  const k0 = R.ozet.normAcik - n, k1 = e.r.ozet.normAcik - n1, kira = kg && Math.abs(k1 - k0) > 0.5 ? `Kirası brüte dahil olan ve ders dışı görevi bulunan ${kg} kişide görevin payı kirasız bordrodan ayrılır; yeni kadroyla kapatılan norm açığı ${fmt(k0, 'int')} → <b>${fmt(k1, 'int')} TL</b>.` : '';
  if (!(n + a > 0.5)) return kuralSatiri('ekders', 'Ders dışı görev ve kira:', `Uygularsanız: ${kira}`, e, 'ekders');
  const p = (ad, x, y) => (x > 0.5 || y > 0.5 ? `${ad} ${fmt(x, 'int')} → <b>${fmt(y, 'int')} TL</b>` : '');
  return kuralSatiri('ekders', 'Ek ders gideri:', `Önceki kural bütün öğretmenleri ikinci vergi diliminde sayıyor. Uygularsanız ek ders yükü ilgili öğretmenlere çalışma oranına göre bölünür ve her birinin kendi bordrosundan hesaplanır (vergi dilimi, SGK tavanı). Ek ders gideri kişinin kendi bordrosuyla hesaplanırsa <b>${fmt(a1 + n1, 'int')} TL</b> olur (fark ${farkYaz(a1 + n1 - a - n)}): ${[p('atölye / kulüp', a, a1), p('norm açığı', n, n1)].filter(Boolean).join(', ')}.${kira ? ' ' + kira : ''}`, e, 'ekders');
}
// Yıl içi ayrılışın alınmayacak ücreti plan dosyasında 610'da gösterilmez: params.ayrilisKurali 'faturasiz'; rakam değişmez
const ayrilisUygula = (s) => { s.params.ayrilisKurali = 'faturasiz'; };
function ayrilisHtml() {
  if (!S || !S.params || !R) return '';
  if (!E.blank(S.params.ayrilisKurali)) return kuralGeriHtml('ayrilis');
  if (!(Math.abs(R.ek.ayrilis) > 0.5)) return '';
  return `<div class="msg i" id="ayrilisMsg"><b>Yıl içi ayrılış:</b> bu çalışmanın plan dosyasında 610 (satıştan iadeler) hesabında gösteriliyor; siz seçmeden değişmez. Faturalar aylık kesildiği için ayrılan öğrencinin kalan aylarında gelir kaydı oluşmaz. Uygularsanız tutar hesap kodu olmadan, ayrı satırda gösterilir; ücretler, gelir, gider ve kâr değişmez.
<br><button class="btn sm noprint" data-act="ayrilis-uygula">Uygula</button> <button class="btn sm noprint" data-act="ayrilis-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// Tahsil edilemeyen alacak (654) vergi hesabında: params.tahsilKurali 'kkeg' = kanunen kabul edilmeyen gider
const tahsilUygula = (s) => { s.params.tahsilKurali = 'kkeg'; };
function tahsilHtml() {
  if (!S || !S.params) return '';
  if (!E.blank(S.params.tahsilKurali)) return kuralGeriHtml('tahsil');
  if (!(R.ek.tahsil > 0.5) || gecersizMi()) return '';
  const e = etkiHesap(tahsilUygula);
  return `<div class="msg i" id="tahsilMsg"><b>Tahsil edilemeyen alacak:</b> bu çalışmada kurumlar vergisi tahmininden düşülüyor; siz seçmeden değişmez. Dava ya da icra açılmamış alacak kanunen kabul edilmeyen giderdir. Uygularsanız ${fmt(R.ek.tahsil, 'int')} TL gider olarak kalır ama vergi tahminini düşürmez. Etkisi: kurumlar vergisi ${gecersizMi() ? '' : `${fmt(-R.ozet.kv, 'int')} → <b>${fmt(-e.r.ozet.kv, 'int')} TL</b> `}(${farkYaz(R.ozet.kv - e.r.ozet.kv)}); ücretler ve vergi öncesi kâr değişmez.
<br><button class="btn sm noprint" data-act="tahsil-uygula">Uygula</button> <button class="btn sm noprint" data-act="tahsil-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// Veli Ücret Listesi'nin dönem fiyatları (V.1.2): önceki hesap indirimi hep eğitim + etüde uygular, yemeğe hiç uygulamaz; Fiyatlar sayfasındaki
// seçime bakmaz. Kayıtlı çalışmada liste, seçilene kadar önceki değerleri gösterir (params.veliKurali: 'secim' | 'kalsin' | boş = sorulmadı).
const veliYeni = () => S.params.veliKurali === 'secim';
const veliUygula = (s) => { s.params.veliKurali = 'secim'; };
function veliFarki() {
  const L = [];
  donemFiyatlari(false).forEach((a, i) => { const b = donemFiyatlari(true)[i]; a.donem.forEach((x, j) => { const y = b.donem[j]; if (Math.abs(x.egEt - y.egEt) >= 0.005 || Math.abs(x.paket - y.paket) >= 0.005) L.push({ sinif: a.sinif, j, a: x, b: y }); }); });
  return L;
}
function veliHtml() {
  if (!S || !S.params) return '';
  if (!E.blank(S.params.veliKurali)) return kuralGeriHtml('veli');
  const L = veliFarki(); if (!L.length) return '';
  const o = L[0], eE = EVET(S.params.erkenEtut, true), eY = EVET(S.params.erkenYemek, false), sn = Array.from(new Set(L.map((x) => x.sinif))), sat = (ad, k) => (Math.abs(o.a[k] - o.b[k]) < 0.005 ? '' : `${ad} ${tutarYaz(o.a[k])} → <b>${tutarYaz(o.b[k])} TL</b>`);
  const n = L.map((x) => x.b.paket - x.a.paket), mn = Math.min(...n), mx = Math.max(...n);
  return `<div class="msg i" id="veliMsg"><b>Veli Ücret Listesi’ndeki dönem fiyatları:</b> bu çalışmada liste, erken kayıt indirimini etüde her zaman uygular, yemeğe hiç uygulamaz; siz seçmeden değişmez. Fiyatlar sayfasındaki seçiminiz ise “etüde ${eE ? 'uygulansın' : 'uygulanmasın'}, yemeğe ${eY ? 'uygulansın' : 'uygulanmasın'}”. Uygularsanız liste ve CSV dosyası bu seçime uyar. Etkisi: ${sn.length} sınıfın ${L.length} dönem fiyatı değişir; paket farkı ${Math.abs(mn - mx) < 0.005 ? farkYaz(mn) : `${farkYaz(mn)} ile ${farkYaz(mx)} arasında`}. Örnek – ${esc(o.sinif)}, ${o.j + 1}. dönem: ${[sat('Eğitim + Etüt', 'egEt'), sat('Paket', 'paket')].filter(Boolean).join(', ')}. Gelir ve kâr hesabı değişmez.
<br><button class="btn sm noprint" data-act="veli-uygula">Uygula</button> <button class="btn sm noprint" data-act="veli-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
const mezunAlani = () => `<div class="card" id="mezunKart">${fld('Bu yıl mezun olacak öğrenci (bugünkü son sınıf)', 'params.mezunOgr', 'int', { unit: 'öğrenci', min: 0, phf: 'ig.top.ogr.mezunOneri', hint: 'Tablodaki “bu sınıfa geçecek” sayılarında yer almaz. İşletme giderlerindeki öğrenci artışı bu yılın toplamına (geçecekler + mezun olacaklar) göre bulunur. Boşsa silik rakam kullanılır: son sınıfa geçecek öğrenci kadar sayılır.' })}</div>`;
// Net işaretlenen kira (V.1.2): yalnız kullanıcının “Net” seçtiği satır brüte çevrilir; Başlangıç'ta bilgi satırı
function kiraHtml() {
  if (!S || !S.params || !R.kiraNet.length) return '';
  return `<div class="msg i" id="kiraMsg"><b>Net yazılan kira:</b> ${R.kiraNet.map((x) => `${esc(x.ad)} ${fmt(x.net, 'int')} → brüt <b>${fmt(x.brut, 'int')} TL</b>`).join('; ')} (stopaj ${fmt(R.kiraStopajV, 'p100')}). Gidere brüt tutar yazılır.</div>`;
}
// Satırın yanındaki yazı: net seçiliyse brütü; seçim yapılmamış bina kirasında hatırlatma. elle = tutar elle yazılmış
const KIRA_SEC = [['brut', 'Brüt (stopaj dahil)'], ['net', 'Net (ele geçen) – stopaj eklensin']];
function kiraYazisi(ad, tip, elle, net, brut) {
  if (tip === 'net' && net > 0) return elle ? `brüt: ${fmt(brut, 'int')} TL` : 'Bu tutar faturadan / mizandan geliyor; zaten brüttür, çevrilmez.';
  if (E.blank(tip) && elle && E.kiraAdi(ad)) return '<span class="msg w" style="display:block;padding:5px 8px;font-size:12px;white-space:normal">Bina kirası stopajlıdır (%20 – mali müşavirinizden teyit edin). Yazdığınız tutar net ise “Net” seçin; program brüte çevirir.</span>';
  return '';
}
const kiraDgYaz = () => $$('[data-kiradg]').forEach((el) => { const i = Number(el.dataset.kiradg), d = S.params.digerGider[i], t = E.N(d.tutar); el.innerHTML = kiraYazisi(d.ad, d.kiraTip, t > 0, t, R.digerGiderBrut[i]); });
// Eylül öncesi tahsilat: params.nakitOncesi 'ekle' = erken kayıtta alınan para 1 Eylül nakit mevcuduna eklenir (gelir ve kâr değişmez)
const oncesiUygula = (s) => { s.params.nakitOncesi = 'ekle'; };
const oncesiCift = () => E.N(S.params.nakitBaslangic) > 0 ? ' <b>Dikkat:</b> 1 Eylül nakit mevcudu kutusuna ' + fmt(E.N(S.params.nakitBaslangic), 'int') + ' TL yazılmış; bu tutar erken kayıtta alınan parayı da içeriyorsa iki kez sayılır.' : '';
function oncesiHtml() {
  if (!S || !S.params || !E.blank(S.params.nakitOncesi) || !(R.nakit.onceki.toplam > 0.5) || gecersizMi()) return '';
  const e = etkiHesap(oncesiUygula), a = R.nakit.bilgi, b = e.r.nakit.bilgi;
  return `<div class="msg i" id="oncesiMsg"><b>Eylül’den önce alınan kayıt ücretleri:</b> bu çalışmada nakit akışına girmiyor; siz seçmeden değişmez. Uygularsanız erken kayıt dönemlerinde alınan ${fmt(R.nakit.onceki.toplam, 'int')} TL (KDV dahil) 1 Eylül nakit mevcuduna eklenir. Etkisi: 1 Eylül nakdi ${fmt(R.nakit.satir.donemBasi[0], 'int')} → <b>${fmt(e.r.nakit.satir.donemBasi[0], 'int')} TL</b>, en düşük kümülatif nakit ${fmt(a.enDusuk, 'int')} → <b>${fmt(b.enDusuk, 'int')} TL</b>; gelir, kâr ve ücretler değişmez.${oncesiCift()}
<br><button class="btn sm noprint" data-act="oncesi-uygula">Uygula</button> <button class="btn sm noprint" data-act="oncesi-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// Hazırlık ödeneği (V.1.2): tutar girilmemişse bir kez bilgi; hesap kendiliğinden değişmez
function odenekHtml() {
  if (!S || !S.params || !E.blank(S.params.odenekNet) || (S.ui && S.ui.odenekKapat)) return '';
  const n = S.personel.filter((p, i) => !E.blank(p.ad) && p.tur === 'Kadrolu' && R.pers[i] && R.pers[i].grup === 'Eğitim').length; if (!n) return '';
  return `<div class="msg i" id="odenekMsg"><b>Eğitim öğretim yılına hazırlık ödeneği:</b> eğitim personeline dönem başında yılda bir ödenen bu tutar girilmedi, gidere katılmıyor (${n} kadrolu eğitim personeli). Bu yıl ödediğiniz net tutarı <a class="lnk" data-go="varsayim">Varsayımlar</a>’a yazarsanız hesaba girer.
<button class="btn sm noprint" data-act="odenek-kapat">Tamam</button></div>`;
}
// Gelir vergisi dilimleri: iki konu tek satır – (1) 2027 sınırları beklentisi (kayıttaki dört sınır eski varsayılanla birebir aynıysa), (2) sonraki
// yılın sınırlarının asgari ücret artışı yerine enflasyonla hesaplanması (params.dilimKurali: 'enflasyon' | 'asgari' | boş = henüz sorulmadı, eski kural)
const DILIM_ESKI = [228000, 480000, 1800000, 6360000];
const dilimEskiMi = () => Number(S.meta.butceYili) === Number(DEFAULTS.meta.butceYili) && DILIM_ESKI.every((x, i) => E.N((S.params.gvLimit1 || [])[i]) === x);
function dilimUygula(s, sinir) { if (sinir) s.params.gvLimit1 = DEFAULTS.params.gvLimit1.slice(); s.params.dilimKurali = 'enflasyon'; }
function dilimHtml() {
  if (!S || !S.params || !E.blank(S.params.dilimKurali) || gecersizMi()) return '';
  const eski = dilimEskiMi(), y = yilSay(0), yaz = (d) => d.slice(0, 4).map((x) => fmt(x, 'int')).join(' / '), e = etkiHesap((s) => dilimUygula(s, eski));
  const l1 = eski ? `<li>${y} sınırları: ${yaz(S.params.gvLimit1)} → <b>${yaz(DEFAULTS.params.gvLimit1)} TL</b> (tahmin; yeniden değerleme oranı beklentisine göre)</li>` : `<li>${y} sınırlarınız aynen kalır: ${yaz(S.params.gvLimit1)} TL</li>`;
  return `<div class="msg i" id="dilimMsg"><b>Gelir vergisi dilimleri:</b> bu çalışma eski hâliyle hesaplanıyor; siz seçmeden değişmez. Uygularsanız:<ul>${l1}<li>${y + 1} sınırları asgari ücret artışı yerine enflasyonla hesaplanır: ${yaz(R.derived.lim2)} → <b>${yaz(e.r.derived.lim2)} TL</b></li></ul>Etkisi: vergi öncesi kâr ${farkYaz(e.kar)}.${ucretNotu(e)}
<button class="btn sm noprint" data-act="dilim-uygula">${eski ? 'İkisini uygula' : `Sınırlarım kalsın, ${y + 1} enflasyonla hesaplansın`}</button> <button class="btn sm noprint" data-act="dilim-kapat">Bu çalışmadaki kalsın</button></div>`;
}
function tahminHtml() {
  const f = tahminFarklari(); if (!f.length) return '';
  const g = (v, t) => (v === null || v === undefined || v === '' ? 'boş' : (t === 'pct' ? '%' + NF2.format(E.N(v) * 100) : NF2.format(E.N(v)) + ' TL'));
  return `<div class="msg i" id="tahminMsg"><b>Bu çalışmadaki tahminler, programın güncel tahminlerinden farklı</b> (${esc(String(DEFAULTS.meta.butceYili))}–${esc(String(DEFAULTS.meta.butceYili + 1).slice(2))} bütçe yılı):
<ul style="margin:6px 0">${f.map(([k, ad, t]) => `<li>${ad()}: bu çalışmada <b>${g(S.params[k], t)}</b> → güncel tahmin <b>${g(DEFAULTS.params[k], t)}</b></li>`).join('')}</ul>
Kendiliğinden değiştirilmedi (elle girdiğiniz değer olabilir). <button class="btn sm noprint" data-act="tahmin-uygula">Güncel tahminleri uygula</button> <button class="btn sm noprint" data-act="tahmin-kapat">Bu çalışmadakiler kalsın</button></div>`;
}
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const esc = (s) => String(s === null || s === undefined ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const clone = (o) => JSON.parse(JSON.stringify(o));
const NF0 = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 });
const NF2 = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 });
// Tutar yazımı: nokta binlik, kuruş varsa virgül + İKİ hane (9.592,50; tam sayı 9.592). Yalnız görünüm.
const tutarYazi = (v) => { if (Number.isNaN(v)) return '—'; const r = Math.round(v * 100) / 100 || 0; return r.toLocaleString('tr-TR', { minimumFractionDigits: Math.round(Math.abs(r) * 100) % 100 ? 2 : 0, maximumFractionDigits: 2 }); };
const isNum = (v) => typeof v === 'number' && isFinite(v);
const yuzde = (s) => (/^-0(,0*)?$/.test(s) ? '%' + s.slice(1) : s.charAt(0) === '-' ? '−%' + s.slice(1) : '%' + s);      // tek biçim: %12,5 / −%12,5
function fmt(v, f) {
  if (v === null || v === undefined || v === '') return '';
  if (typeof v === 'string') return v;
  if (Number.isNaN(v)) return '—';      // hesaplanamayan ücret (fiyatGizle)
  if (!isFinite(v)) return '';
  if (f === 'd2' && Math.abs(v) < 0.005) v = 0;
  if (f === 'd1' && Math.abs(v) < 0.05) v = 0;
  if (f === 'd4' && Math.abs(v) < 0.00005) v = 0;
  const r = Math.round(v) || 0;
  switch (f) {
    case 'int': return NF0.format(r);
    case 'z': return Math.abs(v) < 0.5 ? '—' : NF0.format(r);
    case 'd1': return v.toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    case 'd2': return v.toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    case 'd4': return v.toLocaleString('tr-TR', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
    case 'pct0': return yuzde((v * 100).toLocaleString('tr-TR', { maximumFractionDigits: 0 }), v);
    case 'pct': return yuzde((v * 100).toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
    case 'pct2': return yuzde((v * 100).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
    case 'date': return fmtDate(v);
    case 't40': return NF0.format(r);
    case 'cap': return Math.abs(v) < 0.5 ? '—' : NF0.format(r);
    case 'neg': return NF0.format(r);
    case 'p100': return yuzde((v * 100).toLocaleString('tr-TR', { maximumFractionDigits: 1 }));
    default: return NF2.format(v);
  }
}
function fmtDate(s) { if (!s) return ''; const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})/); return m ? `${m[3]}.${m[2]}.${m[1]}` : String(s); }
function addDays(s, n) { if (!s) return ''; const d = new Date(s + 'T00:00:00Z'); if (isNaN(d)) return ''; d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
function gp(o, p) { let x = o; for (const k of p.split('.')) { if (x === null || x === undefined) return undefined; x = x[k]; } return x; }
function sp(o, p, v) { const a = p.split('.'); let x = o; for (let i = 0; i < a.length - 1; i++) { if (x[a[i]] === undefined || x[a[i]] === null) x[a[i]] = /^\d+$/.test(a[i + 1]) ? [] : {}; x = x[a[i]]; } x[a[a.length - 1]] = v; }
const fix = (n, d) => Number(n.toFixed(d));

// ---------------------------------------------------------------- durum
let S = null, R = null, DIRTY = {}, CUR = 'baslangic', SAVE_T = null, STORAGE_OK = true;
const PERSONEL_EN_AZ = 100, PERSONEL_BOS_PAY = 10;      // personel tablosu: en az satır sayısı ve sondaki boş satır payı
// Personel satırının kalıcı kimliği (İK dosyası eşleştirmesi): ad düzeltilse de aynı kişi; eski kayıtta açılışta üretilir
let PERS_ID_SAYAC = 0;
const persYeniId = () => 'p' + Date.now().toString(36) + (++PERS_ID_SAYAC).toString(36) + Math.random().toString(36).slice(2, 7);
// Giriş sınıfı ve MEB artış katsayıları kurumlara kapalı.
// Giriş sınıfı her kademenin ilk sınıfıdır (Ana Sınıfı, 1. ve 5. sınıf); katsayılar
// DEFAULTS'tan (mevzuat: giriş 1,5 / diğer 1,05). Kayıtlı çalışmadaki farklı değer açılışta kurala çekilir ve Başlangıç'ta bildirilir.
let MEB_KURAL_MSG = '';
// Ek ders / takviye saat ücreti takvimi: artış oranı alanları ve elle dönem ücretleri kalktı; ücret mevcut
// (Aralık) ücret + enflasyon tahminlerinden 6 ayda bir (Ocak / Temmuz) hesaplanır (engine.js “ucretTakvim”). Kayıtlı çalışma açılışta geçer.
const EK_ESKI_ALANLAR = ['ekArtis', 'takArtis', 'ekUcretYeni', 'ekUcretSonraki'];
let EK_TAKVIM_MSG = false;
// Branş öğretmeni ölçütü 22 → 24 (İngilizce gibi branşlarda da 24, kayıtlı çalışmalarda da;
// D. Eğitimi 20 kalır): kayıtlı çalışmada “Ders saati” yöntemli görevlerden ölçütü tam 22 olanlar BİR KEZ 24 olur (params.normSurum 2)
let NORM24_MSG = null;
// Norm görev varsayılanları revize: kayıtlı çalışmada görevin
// değişen alanlarının HEPSİ eski varsayılanla aynıysa yeni değerlere BİR KEZ çekilir (params.gorevSurum 2); kurumun değiştirdiği göreve dokunulmaz
const GOREV_DEGISIM = {"Kurumsal İletişim Sorumlusu": {"olcut": [0, 1]}, "Destek Hizmetleri Sorumlusu": {"olcut": [0, 1]},
  "D. Eğitimi Öğretmeni Erkek": {"yontem": ["Ders saati", "Öğrenci"], "olcut": [20, 25], "dagitim": ["Branş saatleri", "Ortaokul erkek"]},
  "D. Eğitimi Öğretmeni Hanım": {"yontem": ["Ders saati", "Öğrenci"], "olcut": [20, 25], "dagitim": ["Branş saatleri", "Ortaokul erkek dışı"]},
  "Rehber Öğretmen": {"olcut": [300, 250]},
  "Mali İşler Personeli": {"yontem": ["Sabit", "Öğrenci"], "olcut": [0, 300]},
  "Kurumsal İletişim Personeli": {"yontem": ["Sabit", "Öğrenci"], "olcut": [0, 400]},
  "Danışma Personeli / Sekreter": {"yontem": ["Sabit", "Öğrenci"], "olcut": [0, 250]},
  "Öğrenci İşleri / Memur": {"olcut": [2, 1]}, "Hizmetli / Temizlik Personeli": {"olcut": [5, 6]},
  "Güvenlik (Gece) Personeli": {"olcut": [1, 0]}, "Çay Ocağı Personeli": {"olcut": [0, 1]}, "Bulaşık Personeli": {"olcut": [0, 1]}};
let GOREV_MSG = null;
// Norm kadro açığının birim maliyeti: D. Eğitimi görevleri “Ders saati”nden “Öğrenci”ye geçerken birimleri 1.000 TL (ders
// saati) kalmıştı, kişi-yıl okunuyordu; destek görevlerinin eski varsayılanları asgari ücretlinin yıllık maliyetinin altındaydı; boş birim 0
// sayılıyordu. Yeni çalışmada birimler boş gelir ve hesaplanır (engine.js, params.birimKurali 'hesapla'). Kayıtlı çalışmada hiçbir birim kendiliğinden
// değişmez: Başlangıç'ta ve Norm Kadro'da etkisiyle sorulur; karar kaydedilir ('hesapla' | 'kalsin'; boş = henüz sorulmadı).
const BIRIM_ESKI = {"D. Eğitimi Öğretmeni Erkek": 1000, "D. Eğitimi Öğretmeni Hanım": 1000, "Stajyer Öğretmen": 650000, "Yardımcı Öğretmen": 650000, "Mali İşler Personeli": 800000, "Kurumsal İletişim Personeli": 800000, "Danışma Personeli / Sekreter": 800000, "Öğrenci İşleri / Memur": 800000, "İT Personeli": 700000, "Teknik Personel": 700000, "Hizmetli / Temizlik Personeli": 650000, "Güvenlik (Gündüz) Personeli": 700000, "Güvenlik (Gece) Personeli": 700000, "Hemşire": 700000, "Çay Ocağı Personeli": 650000, "Kantin Personeli": 650000, "Bahçıvan": 650000, "Şoför": 700000, "Öğrenci Servis Rehberi (Hostes)": 650000, "Aşçı": 750000, "Aşçı Yardımcısı": 650000, "Bulaşık Personeli": 650000, "Yemekhane Personeli": 650000};
function birimNeden(g, asg) {      // hesaplanan birime geçince boşaltılacak birim mi (nedeni) – değilse ''
  if (!g || E.blank(g.ad)) return '';
  const b = E.N(g.birim);
  if (E.blank(g.birim) || b === 0) return 'birim boş';
  if (g.yontem === 'Ders saati') return '';
  if (b === 1000 || b < asg / 12) return 'yıllık kişi maliyeti olamayacak kadar küçük';
  if (b === BIRIM_ESKI[g.ad]) return 'programın eski varsayılanıyla aynı; kendi yazdığınız rakamsa “kalsın” deyin';
  return '';
}
function birimUygula(s, asg = R.derived.asgYillik) {
  s.norm.gorevler.forEach((g) => { if (birimNeden(g, asg)) g.birim = null; });
  s.params.birimKurali = 'hesapla';
}
// Kâr kapısı kapalıyken sorunun hangi rakamı söylenebilir (V.1.2): eksik ve bozuk kutular iki ayrı örnek değerle doldurulup etki yeniden bulunur;
// değişmeyen rakam o kutulara bağlı değildir ve yazılır. Öğrenci ya da personel hiç yokken norm açığının kendisi belli değildir. Kâr etkisi yazılmaz.
function birimBelli(e) {
  if (!gecersizMi()) return { gorev: () => true, birim: () => true, asg: true, norm: true };
  const kp = R.eksik.kapi.concat(bozukKutular()), temel = kp.filter((m) => m.ad === 'öğrenci sayısı' || m.ad === 'personel');
  const dene = (l, k) => { const s = clone(S); l.forEach((m) => m.doldur(s, k)); const a = E.compute(s); birimUygula(s, a.derived.asgYillik); const r = E.compute(s); return { a, r, norm: r.ozet.normAcik - a.ozet.normAcik }; };
  const x = [dene(kp, 1), dene(kp, 1.3)], ayni = (f, v) => x.every((d) => Math.abs(f(d) - v) < 0.5), norm = !temel.length && ayni((d) => d.norm, e.norm);
  const suc = norm ? [] : temel.length ? temel : kp.length > 1 && kp.length <= 8 ? kp.filter((m) => Math.abs(dene([m], 1.3).norm - e.norm) >= 0.5) : kp;
  const neden = (l) => { const ek = [...new Set(eksikAd(l.filter((m) => R.eksik.kapi.indexOf(m) >= 0)))], bz = [...new Set(eksikAd(l.filter((m) => R.eksik.kapi.indexOf(m) < 0)))], kisa = (a) => a.slice(0, 4).join(', ') + (a.length > 4 ? ` ve ${a.length - 4} kutu daha` : ''); return [ek.length ? `${kisa(ek)} eksik` : '', bz.length ? `${kisa(bz)} var` : ''].filter(Boolean).join('; '); };
  return { norm, normNeden: neden(suc.length ? suc : kp), karNeden: neden(kp), asg: ayni((d) => d.a.derived.asgYillik, R.derived.asgYillik), birim: (i) => ayni((d) => d.r.norm.rows[i].W, e.r.norm.rows[i].W),
    gorev: (i) => !temel.length && ayni((d) => d.r.norm.rows[i].P - d.a.norm.rows[i].P, e.r.norm.rows[i].P - R.norm.rows[i].P) };
}
function birimHtml(id) {
  if (!S || !S.params || !E.blank(S.params.birimKurali) || !(R.derived.asgYillik > 0)) return '';
  const e = etkiHesap(birimUygula), n = [], digerleri = [], tl = (x) => (x > 0.5 ? '+' : '') + fmt(Math.abs(x) < 0.5 ? 0 : x, 'int') + ' TL'; let bl = null;
  S.norm.gorevler.forEach((g, i) => {
    const a = R.norm.rows[i], b = e.r.norm.rows[i], ned = a.X === 'Grup ortalaması' ? '' : birimNeden(g, R.derived.asgYillik);
    if (Math.abs(b.P - a.P) > 0.5) { bl = bl || birimBelli(e); n.push(`<li><b>${esc(g.ad)}</b>: ${fmt(a.W, 'int')}${bl.birim(i) ? ` → <b>${fmt(b.W, 'int')} TL</b>` : ' TL'}${g.yontem === 'Ders saati' ? ' / ders saati' : ''} – ${ned || 'grup ortalaması asgari ücretlinin yıllık maliyetinin altında'}; etkisi ${bl.gorev(i) ? tl(b.P - a.P) : 'hesaplanamadı'}</li>`); }
    else if (birimNeden(g, R.derived.asgYillik) && E.N(g.birim) > 0) digerleri.push(`${g.ad} (${fmt(E.N(g.birim), 'int')})`);
  });
  if (!n.length) return '';
  const etki = !gecersizMi() ? `Toplam etkisi: norm açığı <b>${tl(e.norm)}</b>, vergi öncesi kâr ${tl(e.kar)}.` : bl.norm ? `Toplam etkisi: norm açığı <b>${tl(e.norm)}</b>; vergi öncesi kâr etkisi hesaplanamadı, çünkü ${esc(bl.karNeden)}.`
    : `Norm açığına toplam etkisi hesaplanamadı, çünkü ${esc(bl.normNeden)}; vergi öncesi kâr etkisi hesaplanamadı, çünkü ${esc(bl.karNeden)}.`;
  return `<div class="msg i" id="${id}"><b>Norm kadro açığının birim maliyeti:</b> bu çalışma yazılı birimlerle hesaplanıyor; siz seçmeden değişmez. Program ${n.length} görevin birimini personelin ortalamasından ya da asgari ücretlinin yıllık işveren maliyetinden${bl.asg ? ` (${fmt(R.derived.asgYillik, 'int')} TL)` : ''} hesaplayabilir:<ul>${n.join('')}</ul>
${etki}${gecersizMi() ? '' : ucretNotu(e)}${digerleri.length ? `<br>Uygularsanız bugün sonucu etkilemeyen şu birimler de boşaltılır: ${esc(digerleri.join(', '))}.` : ''}
<br>Uyguladıktan sonra istediğiniz görevin birimini Norm Kadro’da yeniden yazabilirsiniz.
<br><button class="btn sm noprint" data-act="birim-uygula">Hesaplanan birimleri uygula</button> <button class="btn sm noprint" data-act="birim-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// D. Eğitimi yazımı (ders adı “D. Eğitimi”): eski adla kaydedilmiş çalışmada iki
// varsayılan görevin adı açılışta BİR KEZ yeni ada çevrilir (params.deAdSurum 2) – görev listesi, çizelge ve İngilizce (Native) okutanları,
// personelin görevi. Ad yalnız eşleme anahtarıdır: sonuçlar değişmez. Yeni ad çalışmada zaten varsa (kurumun kendi görevi) o çifte dokunulmaz;
// kurumun kendi adlandırdığı görev tabloda olmadığı için çevrilmez.
const DE_AD_CEVIRI = {'Değerler Eğitimi Öğretmeni Erkek': 'D. Eğitimi Öğretmeni Erkek', 'Değerler Eğitimi Öğretmeni Hanım': 'D. Eğitimi Öğretmeni Hanım'};
function deAdCevir(s) {
  if (!s || !s.params || E.N(s.params.deAdSurum) >= 2) return;
  const gor = (s.norm && Array.isArray(s.norm.gorevler)) ? s.norm.gorevler : [], adlar = gor.map((g) => g && g.ad), tablo = {};
  Object.keys(DE_AD_CEVIRI).forEach((e) => { if (adlar.indexOf(DE_AD_CEVIRI[e]) < 0) tablo[e] = DE_AD_CEVIRI[e]; });
  const cev = (o, k) => { if (o && typeof o === 'object' && typeof o[k] === 'string' && Object.prototype.hasOwnProperty.call(tablo, o[k])) o[k] = tablo[o[k]]; };
  const OK = ['okutan1', 'okutan2', 'okutan3', 'okutan3E'];
  gor.forEach((g) => cev(g, 'ad'));
  ((s.norm && Array.isArray(s.norm.cizelge)) ? s.norm.cizelge : []).forEach((c) => OK.forEach((k) => cev(c, k)));
  if (s.norm) OK.forEach((k) => cev(s.norm.native, k));
  (Array.isArray(s.personel) ? s.personel : []).forEach((p) => { cev(p, 'gorev'); if (p) cev(p.belge, 'gorev'); });
  // beyannameden gelen kişilerin görev önerisi (S.fatura.personel.kisiler[].gorev): eski adla kalırsa öneri görev listesinde bulunmaz, alan boş kalırdı
  const kp = s.fatura && s.fatura.personel; if (kp && Array.isArray(kp.kisiler)) kp.kisiler.forEach((b) => cev(b, 'gorev'));
  s.params.deAdSurum = 2;
}
// Sonradan yüklenen eski aktarım dosyasındaki görev adı: eski ad bu çalışmada görev olarak yoksa yeni adına çevrilir
function deGorevAdi(ad) {
  const gor = (S && S.norm && Array.isArray(S.norm.gorevler)) ? S.norm.gorevler : [];
  return (typeof ad === 'string' && Object.prototype.hasOwnProperty.call(DE_AD_CEVIRI, ad) && !gor.some((g) => g && g.ad === ad)) ? DE_AD_CEVIRI[ad] : ad;
}
// Brüte dahil kira elle yazılan netten de düşülür: kayıtlı çalışmada etkilenen kişi SAYISI
// Başlangıç'ta bir kez bildirilir (params.kiraSurum 2); ad yazılmaz
let KIRA_MSG = 0;
// İşletme Giderleri yer tutucuları: eski örnek verinin ig satırlarındaki deneme tutarları (ORNEK_IG: kod →
// 50.000, 51.000 …) satırı “elle” yapıyor, aktarılan fatura / mizan verisi o satırlarda hiç kullanılmıyordu. Temizlik BİREBİR eşleşmeyle yapılır:
// kodun tutarı örnek dizideki tutarın aynısı, öbür dört sütun boş ve en az ORNEK_ESIK satır eşleşiyor (rastlantıyla aynı tutar yazılmış tek satır
// kullanıcının girişidir, dokunulmaz). Kayıtlı çalışma açılırken bir kez (params.igTemizSurum 1), veri aktarımında her zaman.
const ORNEK_ESIK = 5;
const ornekTutar = (kod) => (typeof ORNEK_IG === 'object' && ORNEK_IG && Object.prototype.hasOwnProperty.call(ORNEK_IG, String(kod)) ? ORNEK_IG[String(kod)] : null);
const ornekSatirMi = (r) => { const t = r ? ornekTutar(r.kod) : null; return t !== null && !E.blank(r.c) && E.N(r.c) === t && ['d', 'e', 'da', 'ea'].every((k) => E.blank(r[k])); };
function ornekIgTemizle(s) {          // ig satırlarındaki yer tutucular; dönen: temizlenen satır sayısı
  const es = ((s && s.ig) || []).filter((r) => r && r.tip === 'veri' && ornekSatirMi(r));
  if (es.length < ORNEK_ESIK) return 0;
  es.forEach((r) => { r.c = null; });
  return es.length;
}
function ornekMizanTemizle(s) {       // yeni örnek verinin mizan satırları (programdan gelmemiş, aynı kod / tutar); dönen: silinen satır sayısı
  const mz = (s && Array.isArray(s.mizan)) ? s.mizan : [];
  const es = mz.filter((m) => m && !m.orj && ornekSatirMi(m));
  if (es.length < ORNEK_ESIK) return 0;
  s.mizan = mz.filter((m) => es.indexOf(m) < 0);
  return es.length;
}
let IG_TEMIZ_MSG = 0;
// İşletme gideri tahmin modeli: kayıtlı çalışma açılınca bir kez enflasyon + öğrenci endeksine geçer (params.giderSurum 1)
let GIDER_MSG = false;
function giderMsgHtml() {
  return GIDER_MSG ? `<div class="msg i" id="giderMsg"><b>İşletme gideri tahmini enflasyon + öğrenci endeksine geçti.</b> Kalan aylar geçen yılın aynı aylarından, aylık enflasyon (kayan 12 ay) ve öğrenci sayısındaki değişimle hesaplanıyor; kalemin kendi büyüme oranı kullanılmıyor. Kaleme özel oran ve bütçe kararı aynen duruyor. Ayrıntı: <a class="lnk" data-go="ig">İşletme Giderleri</a>.</div>` : '';
}
function igTemizMsgHtml() {
  return IG_TEMIZ_MSG ? `<div class="msg i" id="igTemizMsg"><b>Örnek veriden kalan deneme tutarları temizlendi</b> (${IG_TEMIZ_MSG} gider satırı); satırlar fatura / mizan verisini kullanıyor. <a class="lnk" data-go="ig">İşletme Giderleri</a> sayfasında her satırın tutarının nereden geldiği yazar. Kendi elle yazdığınız tutarlara dokunulmadı.</div>` : '';
}
// Mizan tek kip: kipi kayıtlı olmayan eski çalışmada fatura verisi + dolu (programdan gelmemiş) mizan 'kendi' sayılır;
// eski sürüm fatura kodlarında mizanı yok saydığı için tutarlar değişir – Başlangıç'ta bir kez söylenir.
let MIZAN_KIP_MSG = false;
function mizanKipMsgHtml() {
  // yalnız bilgi: eski kayıtta tutarlar değişmedi; düğmeye yönlendirmez
  return MIZAN_KIP_MSG ? `<div class="msg i" id="mizanKipMsg"><b>Mizan sayfasındaki düzeltmeler İşletme Giderleri’ne yansır.</b> Bu çalışmanın tutarları değişmedi; bundan sonra <a class="lnk" data-go="mizan">Mizan</a> sayfasında düzelttiğiniz hücreler farkıyla, eklediğiniz satırlar ilave olarak hesaba girer.</div>` : '';
}
function kiraMsgHtml() {
  return KIRA_MSG ? `<div class="msg i" id="kiraMsg"><b>Kira hesabı değişti:</b> “Brüte dahil” kirası olan ve net maaşı elle yazılmış ${KIRA_MSG} kişide net maaş kira dahil sayılıyor; hesapta kira düşülüyor. Bu kişilerin maliyeti değişti. Yazdığınız rakamlar aynen duruyor; <a class="lnk" data-go="personel">Personel</a> sayfasında yanlarında “kira sonrası” tutarı görünür.</div>` : '';
}
function gorevMsgHtml() {
  return GOREV_MSG && GOREV_MSG.length ? `<div class="msg i" id="gorevMsg"><b>Norm kadro görev ölçütlerinin varsayılanları güncellendi</b>; şu görevler yeni değerlere çekildi (kendi değiştirdiğiniz görevlere dokunulmadı): ${esc(GOREV_MSG.join(', '))}. <a class="lnk" data-go="norm">Norm Kadro</a> sayfasından istediğiniz gibi değiştirebilirsiniz.</div>` : '';
}
// Ortaokulda kız ve erkek ayrı şube varsayılan işaretli (kayıtlı çalışmalar da işaretlenir):
// işaretsiz kayıtlı çalışma BİR KEZ işaretlenir (params.cinsSurum 2), Başlangıç'ta not çıkar
let CINS_MSG = false;
function cinsMsgHtml() {
  return CINS_MSG ? `<div class="msg i" id="cinsMsg"><b>“5.–8. sınıflarda kız ve erkek öğrenciler ayrı şubede” seçeneği işaretlendi</b> (varsayılan). Kız öğrenci sayısı girilmeyen sınıfta hesap değişmez; sayıları <a class="lnk" data-go="ogrenci">Öğrenci</a> sayfasındaki “Ortaokulda kız ve erkek şubeleri” tablosuna girince şube sayısı ve norm kadro (D. Eğitimi okutanı) kız / erkek ayrı hesaplanır. İstemiyorsanız seçeneği “Hayır” yapın; bir daha işaretlenmez.</div>` : '';
}
function norm24Html() {
  return NORM24_MSG && NORM24_MSG.length ? `<div class="msg i" id="norm24Msg"><b>Branş öğretmenlerinin haftalık ders saati ölçütü 22’den 24’e çıkarıldı</b> (İngilizce öğretmenlerinde olduğu gibi): ${esc(NORM24_MSG.join(', '))}. Norm kadro ihtiyacı, açığı ve maliyeti yeniden hesaplandı. Farklı bir ölçüt isterseniz Norm Kadro sayfasından değiştirebilirsiniz; bu düzeltme bir daha yapılmaz.</div>` : '';
}
// Etüt kuralı: tek paket kipindeki kayıtlı çalışma yeni kurala geçer; Başlangıç'ta bir kez not
let ETUT_MSG = false, KITAP_MSG = false;
function kitapMsgHtml() {
  return KITAP_MSG ? '<div class="msg i" id="kitapMsg"><b>Kitap-kırtasiye fiyatı MEB tavanı ve uygulama fiyatı kuralıyla hesaplanıyor.</b> Veli Ücret Listesi ve sözleşmedeki kitap fiyatı her sınıfta <b>MEB tavanı</b> (tavanı olmayan sınıfta maliyetten); gelir hesabı maliyet + kârdan çıkan uygulama fiyatıyla ya da Fiyat Politikası’ndaki “Kitap-kırtasiye uygulama oranı”yla yapılır. Gelecek yılın tavanı korunur.</div>' : '';
}
function etutMsgHtml() {
  return ETUT_MSG ? '<div class="msg i" id="etutMsg"><b>Fiyat politikası “kendi MEB tavanından” etüt kuralıyla hesaplanıyor.</b> Etüt ücreti: <b>her sınıfta kendi MEB tavanından</b> (eğitim de kendi tavanından; paket aynı kalır, aradaki fark yemeğe yazılır – Fiyat Politikası’ndan “Önce etüt dolsun” ya da “Kademenin ortak tutarına tamamlar” seçilebilir). Yemek, geçen yıl ilan fiyatının enflasyon artışı + 30 puan üzerine çıkarsa fazlası geçen yıl etüdü olmayan sınıfta etüde eklenir. MEB tavanının üstüne fiyat yazılamaz; takviye ders yalnız 8. sınıfta. Bu çalışmadaki etüt ve yemek ücretleri yeniden hesaplandı (Fiyat Politikası › 3.2).</div>' : '';
}
function ekTakvimHtml() {
  return EK_TAKVIM_MSG ? '<div class="msg i" id="ekTakvimMsg"><b>Ek ders ve takviye saat ücreti enflasyon tahminlerinden hesaplanıyor.</b> Girilen mevcut ücret ' + YIL(-1) + ' Aralık ücretidir; Ocak ' + YIL(0) + ' artışı ' + YIL(0) + ' enflasyon tahmininin yarısı, sonraki her Temmuz ve Ocak’ta ' + YIL(1) + ' tahmininin yarısı kadar artar (her basamak tam TL; kişiye özel ek ders ücreti de). Bu çalışmadaki artış oranları ve elle yazılan dönem ücretleri kaldırıldı; personel gideri yeniden hesaplandı (Varsayımlar › Ek ders ve ders saati sınırları).</div>' : '';
}
function ekTakvimTablo() {
  const y = E.N(S.meta.butceYili);
  const don = [[`Ocak ${YIL(0)}`, `Oca–Haz ${YIL(0)}`], [`Temmuz ${YIL(0)}`, `Tem–Ara ${YIL(0)} (Eylül–Aralık: ${DONEM(0)} döneminin ilk 4 ayı)`], [`Ocak ${YIL(1)}`, `Oca–Haz ${YIL(1)}`], [`Temmuz ${YIL(1)}`, `Tem–Ağu ${YIL(1)}`], [`Ocak ${YIL(2)}`, `${DONEM(1)} dönemi (bilgi)`]];
  return `<div class="fld"><label>Ek ders ve takviye saat ücreti (hesaplanan; Ocak ve Temmuz’da artar)</label></div>
  <div class="tw"><table id="ekTakvimTablo"><thead><tr><th>Artış</th><th>Geçerli olduğu aylar</th><th>Ek ders (TL)</th><th>Takviye (TL)</th></tr></thead><tbody>
  ${don.map(([a, b], i) => `<tr><td class="l">${a}</td><td class="l">${b}</td><td class="n">${outc(`derived.ucretTakvim.ek.${i}`, 'int')}</td><td class="n">${outc(`derived.ucretTakvim.tak.${i}`, 'int')}</td></tr>`).join('')}
  </tbody></table></div>
  <div class="hint" style="margin-bottom:10px">Mevcut ücret ${YIL(-1)} Aralık ücretidir. Ocak ${YIL(0)}: × (1 + ${YIL(0)} enflasyon tahmini / 2); sonraki her Temmuz ve Ocak: × (1 + ${YIL(1)} enflasyon tahmini / 2); her basamak tam TL’ye yuvarlanır. Kişiye özel ek ders ücreti (Merkezi Zümre vb.) de aynı takvimle artar. Enflasyon tahminleri Başlangıç’tadır.</div>`;
}
const girisSinifi = (ogr, i) => (i === 0 || (ogr[i] && ogr[i - 1] && ogr[i].kademe !== ogr[i - 1].kademe) ? 1 : 0);
function mebKuraliUygula(s) {
  const d = [];
  s.ogr.forEach((o, i) => { const g = girisSinifi(s.ogr, i); if (o.giris !== g) { if (o.giris === 0 || o.giris === 1) d.push(`${o.ad}: giriş sınıfı ${o.giris ? 'evet' : 'hayır'} → ${g ? 'evet' : 'hayır'}`); o.giris = g; } });
  ['mebGiris', 'mebDevam'].forEach((k) => { const v = DEFAULTS.params[k]; if (s.params[k] !== v) { if (!E.blank(s.params[k])) d.push(`${k === 'mebGiris' ? 'giriş sınıfları' : 'diğer sınıflar'} katsayısı ${String(s.params[k]).replace('.', ',')} → ${String(v).replace('.', ',')}`); s.params[k] = v; } });
  if (d.length) MEB_KURAL_MSG = d;
}
function mebKuralHtml() {
  if (!MEB_KURAL_MSG || !MEB_KURAL_MSG.length) return '';
  return `<div class="msg i" id="mebKuralMsg"><b>Giriş sınıfı ve MEB artış katsayıları mevzuattan gelir</b> (kurumlarca değiştirilemez; mevzuat değişirse program güncellemesiyle düzeltilir). Bu çalışmada farklı olan değerler kurala çekildi, önerilen ücretler buna göre yeniden hesaplandı:
<ul style="margin:6px 0">${MEB_KURAL_MSG.map((x) => `<li>${esc(x)}</li>`).join('')}</ul></div>`;
}
const ALAN26 = ['alim260', 'plan260', 'omur260', 'alim264', 'plan264', 'omur264', 'kalanKira264', 'planAy26', 'amort26Onceki'];
function normalize(s) {
  const d = DEFAULTS;
  const pad = (arr, n, mk) => { arr = Array.isArray(arr) ? arr : []; while (arr.length < n) arr.push(mk(arr.length)); return arr.slice(0, n); };
  const nesne = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);
  // Bozuk / eski yedek onarımı: eksik bölüm, boş (null) satır ve kısa diziler varsayılanla tamamlanır;
  // yükleme yarıda kalıp çalışmayı bozmaz.
  ['meta', 'params', 'ucret', 'norm'].forEach((k) => { if (!nesne(s[k])) s[k] = clone(d[k]); });
  // Personel listesi en az 100 satırdır ve GEREKTİKÇE BÜYÜR (eski 100 satır sınırı kalktı): dolu satır kesilmez, sonda her zaman
  // en az 10 boş satır bulunur. Boş (null) satır varsayılan boş satırla değiştirilir.
  const bosPers = () => clone(d.personel[0]);
  s.personel = (Array.isArray(s.personel) ? s.personel : []).map((p) => (nesne(p) ? p : bosPers()));
  s.personel.forEach((p) => { const b = d.personel[0]; for (const k in b) { if (p[k] === undefined || (Array.isArray(b[k]) && !Array.isArray(p[k]))) p[k] = clone(b[k]); } });   // eksik alanlı satır tamamlanır
  let sonDolu = -1; s.personel.forEach((p, i) => { if (!E.blank(p.ad)) sonDolu = i; });
  s.personel = s.personel.slice(0, Math.max(PERSONEL_EN_AZ, sonDolu + 1 + PERSONEL_BOS_PAY));
  while (s.personel.length < Math.max(PERSONEL_EN_AZ, sonDolu + 1 + PERSONEL_BOS_PAY)) s.personel.push(bosPers());
  {   // kalıcı satır kimliği (tekil). Kimliksiz satıra sırasından belirli kimlik ('r' + sıra; alınmışsa rastgele): aynı eski kayıt her açılışta aynı sonucu verir
    const var_ = new Set(s.personel.map((p) => p.id).filter((x) => typeof x === 'string' && x)), gorulen = new Set();
    s.personel.forEach((p, i) => {
      if (typeof p.id !== 'string' || !p.id || gorulen.has(p.id)) { const r = 'r' + i; p.id = (!var_.has(r) && !gorulen.has(r)) ? r : persYeniId(); }
      gorulen.add(p.id);
    });
  }
  s.ogr = pad(s.ogr, 9, (i) => clone(d.ogr[i])).map((o, i) => (nesne(o) ? o : clone(d.ogr[i])));
  s.ogr.forEach((o) => { ['yen', 'yeni'].forEach((k) => { o[k] = pad(o[k], 5, () => null); }); });
  mebKuraliUygula(s);
  s.params.donem = pad(s.params.donem, d.params.donem.length, (j) => clone(d.params.donem[j])).map((x, j) => (nesne(x) ? x : clone(d.params.donem[j])));
  s.mizan = pad(s.mizan, 500, () => ({ kod: null, ad: null, c: null, d: null, e: null, da: null, ea: null }));
  s.mizan.forEach((m) => { if (m.da === undefined) m.da = null; if (m.ea === undefined) m.ea = null; });   // 7 sütunlu yapıştırma (Ağustos sütunları)
  if (!nesne(s.ui)) s.ui = {};
  if (s.ui.mizanKip !== 'program' && s.ui.mizanKip !== 'kendi') {       // eski kayıt: kip bir kez belirlenir (engine.js mizanKip)
    s.ui.mizanKip = E.mizanKip(s);
    // fatura verili eski kayıt (orj yok) 'program' kipine geçer ve tablodaki satırlar program satırı sayılır (orj = bugünkü
    // değer, fark 0): toplam gider önceki hesapla birebir; ilk veri yüklemesinde tablo programın verisiyle tazelenir. Not yalnız bilgi.
    if (s.ui.mizanKip === 'program' && s.fatura) {
      let dolu = false;
      s.mizan.forEach((m) => {
        if (!m || m.orj || ['kod', 'ad', 'c', 'd', 'e', 'da', 'ea'].every((k) => E.blank(m[k]))) return;
        m.orj = { kod: E.blank(m.kod) ? null : String(m.kod), ad: E.blank(m.ad) ? null : String(m.ad), c: m.c, d: m.d, e: m.e, da: m.da, ea: m.ea };
        dolu = true;
      });
      if (dolu) MIZAN_KIP_MSG = true;
    }
  }
  delete s.ui.mizanProgram; delete s.ui.mizanYerine; delete s.ui.mizanTemiz;      // kod başına yedek düzeni kalktı (canlıya çıkmadı)
  s.norm.gorevler = pad(s.norm.gorevler, 48, () => clone(d.norm.gorevler[47]));
  s.norm.cizelge = pad(s.norm.cizelge, 22, () => clone(d.norm.cizelge[21]));
  s.ig = pad(s.ig, d.ig.length, (i) => clone(d.ig[i]));      // eski kayıt (40 satır): 253–255 bölümü varsayılanlarıyla eklenir, mevcut satırlar korunur
  s.ig.forEach((r, i) => {
    if (r.tip === 'veri') { ['da', 'ea', 'enf'].forEach((k) => { if (r[k] === undefined) r[k] = null; }); }
    if (r.kod === '740.14' && r.ad === 'Amortisman ve demirbaş' && d.ig[i] && d.ig[i].kod === '740.14') r.ad = d.ig[i].ad;   // yeni ad: Küçük Demirbaş Alım Giderleri
  });
  s.dagilim = pad(s.dagilim, 500, () => ({ kod: null, ad: null, a: Array(12).fill(null), kdv: null }));   // Aylık Dağılım (nakit akışı)
  s.dagilim.forEach((x) => { x.a = pad(Array.isArray(x.a) ? x.a : [], 12, () => null); if (x.kdv === undefined) x.kdv = null; });
  ['nakitBaslangic', 'nakitGun', 'nakitTaksit', 'nakitAlisKdv'].forEach((k) => { if (s.params[k] === undefined) s.params[k] = d.params[k]; });
  ALAN26.concat(['vukSinir']).forEach((k) => { if (s.params[k] === undefined) s.params[k] = null; });   // 260 / 264: boş = hesaba katılmaz
  ['takUcret', 'takArtis'].forEach((k) => { if (s.params[k] === undefined) s.params[k] = null; });   // eski kayıt: takviye ücreti boş → ek ders ücreti ve artışı kullanılır
  deAdCevir(s);      // görev varsayılanları (GOREV_DEGISIM) yeni adlarla eşlenir: önce ad çevrilir
  if (!(E.N(s.params.gorevSurum) >= 2)) {
    const n = [], esit = (a, b) => (E.blank(a) && E.blank(b)) || a === b || (!E.blank(a) && !E.blank(b) && typeof b === 'number' && E.N(a) === b);
    ((s.norm && s.norm.gorevler) || []).forEach((g) => {
      const dg = g && GOREV_DEGISIM[g.ad]; if (!dg) return;
      if (Object.keys(dg).every((k) => esit(g[k], dg[k][0]))) { Object.keys(dg).forEach((k) => { g[k] = dg[k][1]; }); n.push(g.ad); }
    });
    if (n.length) GOREV_MSG = n;
    s.params.gorevSurum = 2;
  }
  if (!Array.isArray(s.params.ayrilisOran)) s.params.ayrilisOran = [null, null, null];
  ['odenekNet', 'odenekIstisna', 'odenekArtis', 'odenekTaksit', 'kiraStopaj', 'tahsilKayip', 'posPay', 'posOran', 'ayrilisAy', 'dilimKurali', 'birimKurali', 'indirimKurali', 'bursKurali', 'ogrTabanKurali', 'mezunOgr', 'nakitOncesi', 'veliKurali', 'tahsilKurali', 'ayrilisKurali', 'ekDersKurali'].forEach((k) => { if (s.params[k] === undefined) s.params[k] = null; });      // boş = eski kural, Başlangıç'ta sorulur
  // atölye / kulüp ve ders dışı görevler (V.1.2): alanı olmayan kayıt “Atölye öğretmeni”, grupsuz ve boş listeyle açılır – sonuç değişmez
  ['kulupGrup', 'atolyeKatsayi', 'ekDersMahsup'].forEach((k) => { if (s.params[k] === undefined) s.params[k] = null; });
  s.params.gorevDisi = gorevDisiDuzenle(s.params.gorevDisi);
  if (s.ui && s.ui.ikEzilen !== undefined) {      // okunamayan satır listeden düşer; liste boşsa alan kalkar
    s.ui.ikEzilen = (Array.isArray(s.ui.ikEzilen) ? s.ui.ikEzilen : []).filter((x) => Array.isArray(x) && x.length === 4 && x.every((y) => y !== null && typeof y !== 'object'));
    if (!s.ui.ikEzilen.length) delete s.ui.ikEzilen;
  }
  s.personel.forEach((p) => {      // kişideki görev saatleri { görev kimliği: haftalık saat }: boş kutu saklanmaz
    if (p.gorevSaat === undefined) return;
    if (!p.gorevSaat || typeof p.gorevSaat !== 'object' || Array.isArray(p.gorevSaat)) { delete p.gorevSaat; return; }
    Object.keys(p.gorevSaat).forEach((k) => { if (E.blank(p.gorevSaat[k])) delete p.gorevSaat[k]; });
    if (!Object.keys(p.gorevSaat).length) delete p.gorevSaat;
  });
  s.params.adsizKurali = 'sayilmaz';       // adı boş satır norm kadroda da sayılmaz (gider hesabıyla aynı koşul)
  if (!(E.N(s.params.kiraSurum) >= 2)) {
    const n = (s.personel || []).filter((p) => p && E.N(p.kira) > 0 && p.kiraBrut === 'Brüte dahil' && !E.blank(p.mevcutNet) && E.N(p.mevcutNet) > 0).length;
    if (n) KIRA_MSG = n;
    s.params.kiraSurum = 2;
  }
  if (!(E.N(s.params.giderSurum) >= 1)) {      // işletme gideri tahmini enflasyon + öğrenci endeksine – bir kez
    s.params.giderYontem = 'endeks'; s.params.giderSurum = 1; GIDER_MSG = true;
  }
  if (!(E.N(s.params.igTemizSurum) >= 1)) {     // eski örnek verinin İşletme Giderleri yer tutucuları – bir kez
    const n = ornekIgTemizle(s);
    if (n) IG_TEMIZ_MSG = n;
    s.params.igTemizSurum = 1;
  }
  if (!(E.N(s.params.normSurum) >= 2)) {
    const n = [];
    ((s.norm && s.norm.gorevler) || []).forEach((g) => { if (g && g.yontem === 'Ders saati' && !E.blank(g.olcut) && E.N(g.olcut) === 22) { g.olcut = 24; n.push(g.ad || 'adsız görev'); } });
    if (n.length) NORM24_MSG = n;
    s.params.normSurum = 2;
  }
  if (s.params.ekTakvim !== 'enflasyon') { if (EK_ESKI_ALANLAR.some((k) => !E.blank(s.params[k]))) EK_TAKVIM_MSG = true; s.params.ekTakvim = 'enflasyon'; }
  EK_ESKI_ALANLAR.forEach((k) => { s.params[k] = null; });
  s.params.digerGider = pad(Array.isArray(s.params.digerGider) ? s.params.digerGider : [], d.params.digerGider.length, (i) => clone(d.params.digerGider[i]));
  s.params.digerGelir = pad(Array.isArray(s.params.digerGelir) ? s.params.digerGelir : [], d.params.digerGelir.length, (i) => clone(d.params.digerGelir[i]));
  s.params.digerGelir.forEach((g) => {        // eski kayıt: tek tutar → adet 1 × birim fiyat
    if ('tutar' in g && g.adet === undefined && g.fiyat === undefined) { const t = g.tutar; g.adet = E.blank(t) ? null : 1; g.fiyat = E.blank(t) ? null : t; }
    delete g.tutar;
    ['adet', 'fiyat', 'gAdet', 'gFiyat', 'gDonem', 'gYilFarki'].forEach((k) => { if (g[k] === undefined) g[k] = null; });
  });
  if (s.params.faturaYemekDahil === undefined) s.params.faturaYemekDahil = 0;   // yalnız bilgi paneli (hesaba girmez)
  if (s.fatura === undefined) s.fatura = null;
  s.ucret.ilan = pad(s.ucret.ilan, 9, () => [null, null, null, null, null]);
  s.ucret.karar = pad(s.ucret.karar, 9, () => [null, null, null, null, null]);
  s.ucret.kitapUyg = pad(s.ucret.kitapUyg, 9, () => null);   // kitap uygulama fiyatı (sınıf başına)
  s.params.ekKats = pad(s.params.ekKats, 20, () => 0); s.params.ucretli = pad(s.params.ucretli, 20, () => 0);
  if (!s.norm.cizelge.some((c) => 'okutan3' in c)) s.norm.cizelge = clone(d.norm.cizelge);
  s.norm.cizelge.forEach((c) => { if (c && c.ders === 'D. Eğitimi (Değerler Eğitimi)') c.ders = 'D. Eğitimi'; });
  // kız / erkek ayrı şube: ortaokul erkek şubelerinin okutanı; D. Eğitimi'nde varsayılan D. Eğitimi Öğretmeni Erkek
  if (s.params.cinsiyetAyri === undefined || s.params.cinsiyetAyri === null) s.params.cinsiyetAyri = 0;
  if (!(E.N(s.params.cinsSurum) >= 2)) { if (E.N(s.params.cinsiyetAyri) !== 1) { s.params.cinsiyetAyri = 1; CINS_MSG = true; } s.params.cinsSurum = 2; }
  s.norm.cizelge.forEach((c, i) => { if (c && c.okutan3E === undefined) c.okutan3E = (d.norm.cizelge[i] && d.norm.cizelge[i].okutan3E) || null; });   // eski sürüm çizelgesi: yeni plan yapısına geç
  atolyeKutulari(s);
  // İngilizce (Native): saat ve okutanlar; bozuk / eksik alan düzeltilir (eski kayıtta kayittanYukle 0 saatle kurar)
  const nv = (s.norm.native && typeof s.norm.native === 'object' && !Array.isArray(s.norm.native)) ? s.norm.native : clone(d.norm.native);
  nv.saat = pad(Array.isArray(nv.saat) ? nv.saat : [], 9, () => 0).map((v) => (isNum(v) && Number(v) >= 0 ? Number(v) : 0));
  ['okutan1', 'okutan2', 'okutan3', 'okutan3E'].forEach((k) => { if (nv[k] === undefined || (nv[k] !== null && typeof nv[k] !== 'string')) nv[k] = null; });
  nv.ikiSatir = 1;      // İngilizce iki ayrı satır: geçiş notu bir kez (ingGecisVar)
  s.norm.native = nv;
  s.ig.forEach((r, i) => { if (r.degisken === undefined) r.degisken = d.ig[i] ? d.ig[i].degisken : null; });
  const veriVar = s.ogr.some((r) => (r.yen || []).some((x) => E.N(x) > 0) || (r.yeni || []).some((x) => E.N(x) > 0));
  // fiyat politikası: kayıtlı çalışmalar önceki yöntemde kalır (rakamlar kendiliğinden değişmesin); yeni çalışma Ücret Esaslı
  // (önce tek paketti). Türü kayıtlı çalışma kendi türüyle açılır.
  if (s.params.fiyatKurali !== 'paket' && s.params.fiyatKurali !== 'kademe' && s.params.fiyatKurali !== 'mebbis') s.params.fiyatKurali = veriVar ? 'kademe' : 'mebbis';
  if (s.params.ortaokulAyri === undefined || s.params.ortaokulAyri === null) s.params.ortaokulAyri = 0;
  // erken kayıt indirimi hangi kalemde / listede ne görünür: varsayılanlar önceki hesapla aynı
  [['erkenEtut', 1], ['erkenYemek', 0], ['listeEtut', 1], ['listeYemek', 1], ['listeTakviye', 0], ['listeKitap', 0], ['kademeAyni', 0]].forEach(([k, v]) => { if (s.params[k] !== 0 && s.params[k] !== 1) s.params[k] = v; });
  // etüt ücreti: kayıtlı çalışma = bugünkü hesap (ortak); yeni çalışmada “Her sınıfta kendi MEB tavanından” seçili gelir
  // Fiyat politikası 2: kayıtlı çalışma açılışta yeni kurala geçer – etüt ücreti
  // “Her sınıfta kendi MEB tavanından” –, Başlangıç'ta bir kez not. Sonra kurumun seçimi (üç seçenek) korunur.
  if (!(E.N(s.params.fiyatSurum) >= 2) || ['tavan', 'doldur', 'ortak'].indexOf(s.params.etutKurali) < 0) s.params.etutKurali = 'tavan';
  s.params.fiyatSurum = 3;   // 3: kitap ilanı MEB tavanı
  // ders saat ücretli öğretmenin saat ücreti zam dönemleriyle artar (kayıtlı çalışmalar da yeni kurala geçer)
  if (s.params.ucretliZam !== 'zam' && s.params.ucretliZam !== 'sabit') s.params.ucretliZam = 'zam';
  s.params.artisKurali = 'zamAyi';        // ikinci zam zam ayına bağlı (eski kural yalnız dondurulmuş başvuruda)
  // haftalık saat düzeni: Maaşa dahil – Ek ders – Nöbet – Takviye. Eski kayıt bir kez taşınır, maliyet ve norm
  // kadro rakamları değişmez: kadroluda maaşa dahil = min(maaşa dahil, branş), ek ders = branş − maaşa dahil;
  // ücretlide branşın tamamı maaşa dahil saate geçer (ücretlide gizli kalan eski maaşa dahil değeri temizlenir), ek ders 0. Branş boşsa
  // ikisi de boş kalır (“Boş ders saatlerini doldur” düğmesi doldurur).
  if (s.params.saatDuzeni !== 'ayri') {
    s.personel.forEach((p) => {
      if (!p) return;
      const b = p.bransSaat, m = p.maasaDahil;
      if (E.blank(b)) { p.maasaDahil = null; p.ekDers = null; }
      else if (p.tur === 'Ders Saat Ücretli') { p.maasaDahil = E.N(b); p.ekDers = 0; }
      else { p.maasaDahil = E.blank(m) ? 0 : Math.min(E.N(m), E.N(b)); p.ekDers = Math.max(0, E.N(b) - E.N(m)); }
      if (p.nobet === undefined) p.nobet = null;
      delete p.bransSaat;
    });
    s.params.saatDuzeni = 'ayri';
  }
  if (s.params.senDusuk === undefined || s.params.senDusuk === null) s.params.senDusuk = -0.1;     // öğrenci olasılıkları
  if (s.params.senYuksek === undefined || s.params.senYuksek === null) s.params.senYuksek = 0.05;
  s.params.paketElle = Object.assign({ A: null, IO: null, I: null, O: null }, s.params.paketElle || {});
  s.params.kademeFark = Object.assign({ IO: null, I: null, O: null }, s.params.kademeFark || {});   // kademe başı farkı (boş = yok)
  s.ui = Object.assign({ ogrMod: 'ayrinti', normGizle: true, igGizle: false, igAyrinti: false, maasaDahilVars: 20 }, s.ui || {});
  if (!s.ui.deneme || typeof s.ui.deneme !== 'object') s.ui.deneme = { maas: null, ogr: null, ucret: null, yemekAlt: 0 };
  if (!Array.isArray(s.ui.deneme.sinif)) s.ui.deneme.sinif = s.params.sinif.map(() => 1);                    // hangi personel sınıflarına uygulanacak (tik)
  if (!Array.isArray(s.params.maasEkSinif)) s.params.maasEkSinif = [];                                         // sınıfa özel ek maaş oranı
  s.params.maasEkSinif = s.params.sinif.map((x, i) => { const v = s.params.maasEkSinif[i]; return v === null || v === undefined || v === '' || !isFinite(Number(v)) ? null : Number(v); });   // Özet › Hızlı deneme
  if (!s.basit || !Array.isArray(s.basit.yenTop)) s.basit = basitFromDetail(s);
  s.basit.yenTop = pad(s.basit.yenTop, 9, () => null); s.basit.yeniTop = pad(s.basit.yeniTop, 9, () => null);
  s.basit.dagYen = pad(s.basit.dagYen, 5, () => 0); s.basit.dagYeni = pad(s.basit.dagYeni, 5, () => 0); s.basit.adet = Object.assign({}, s.basit.adet || {});
  s.norm.gorevler.forEach((g) => { if (g.kapatma === undefined) g.kapatma = (g.ad && g.yontem === 'Ders saati') ? 'Yeni kadro' : null; });
  const op = s.norm.plan || {}, dpn = d.norm.plan;
  let sec = Array.isArray(op.secim) ? op.secim.slice() : [null, null, null, null, null, op.secim, null, null, null];   // tek seçimli sürüm → sınıf bazlı
  sec = pad(sec, 9, () => null).map((v, j) => (planSecenek(j).indexOf(v) >= 0 ? v : dpn.secim[j]));   // eski "Sabit program" → ilk plan
  const duz = pad(Array.isArray(op.duz) ? op.duz : [], 9, () => ({})).map((x) => (x && typeof x === 'object' && !Array.isArray(x) ? x : {}));
  const ozel = pad(Array.isArray(op.ozel) ? op.ozel : [], 9, () => ({})).map((x) => (x && typeof x === 'object' && !Array.isArray(x) ? x : {}));   // gri saat değişikliği
  s.norm.plan = { secim: sec, okul: pad(op.okul, 5, (k) => dpn.okul[k]), duz, ozel };
  s.norm.plan.okul = s.norm.plan.okul.map((v, k) => (isNum(v) ? v : dpn.okul[k]));
  ozelNormalize(s);      // sınıfa özel indirim, Anasınıfı yaş grupları (app_ozel.js; alan yoksa eklenmez)
  return s;
}
// Kayıtlı çalışma / yedek yükleme: varsayılanların üstüne yazılır. “Sonraki yıl enflasyonu” olmayan eski kayıtta boş kalır
// (yeni çalışmanın %40 varsayılanı eski kayda geçmez – rakamlar kendiliğinden değişmesin; kullanıcı Varsayımlar'dan girer).
// Ders dışı görev satırı: { id, ad, katsayi }; önceki deneme dosyasında toplu değer (ogretmen, saat) doluysa saklanır, hesaba girmez. Kimlik (id) görevin tanımına aittir; ad değişse de aynı kalır, iki satırda aynı olamaz.
const GOREV_DISI_ALAN = ['ad', 'katsayi'];
function gorevDisiKimlik(l) { let n = 1; while (l.some((x) => x && x.id === 'gd' + n)) n++; return 'gd' + n; }
// Eklenen görevin kimliği silinmiş bir görevinkini yeniden kullanmaz: başka dosyada (İK) kalmış saat yanlış göreve bağlanmaz.
let GOREV_SIRA = 0;
const gorevDisiYeniKimlik = () => 'gd' + Date.now().toString(36) + (GOREV_SIRA++).toString(36);
const gorevSaatYazilan = (id) => S.personel.filter((p) => p.gorevSaat && !E.blank(p.gorevSaat[id]));
// Atölye / kulüp satırlarında “Mevcut öğretmenler (ek ders)” seçimi okutan kutusundadır: çizelge satırında ek1 / ek2 / ek3 = 1. Kutudaki öğretmen (okutanN)
// silinmez; kutu yeniden öğretmene çevrilince geri gelir. Önceki okul geneli seçim (params.atolyeOkutan 'ekders') kutulara çevrilir, alan kalkar: tutar değişmez.
const AT_IPUCU = 'Bu görevdeki öğretmenlerin maaşa dahil ders saati, atölye / kulüp ek ders ihtiyacından düşülür. Ad yazılırken “atölye” ya da “kulüp” geçerse kendiliğinden işaretlenir; işareti siz kaldırabilir ya da koyabilirsiniz.';
const EK_SECIM = '__ek', EK_YAZI = 'Mevcut öğretmenler (ek ders)';
const dersAdi = (c, i) => (i < PLAN_LIB_DATA.courses.length ? PLAN_LIB_DATA.courses[i] : c.ders);
const ekKutusu = (c, i, k) => E.N(c['ek' + k]) === 1 && E.atolyeMi(dersAdi(c, i));      // k: 1 Anaokulu, 2 İlkokul, 3 Ortaokul
function atolyeKutulari(s) {
  const hep = s.params.atolyeOkutan === 'ekders';
  s.norm.cizelge.forEach((c, i) => { if (!c) return; const a = E.atolyeMi(dersAdi(c, i)); [1, 2, 3].forEach((k) => { if (hep && a) c['ek' + k] = 1; else if (!a || E.N(c['ek' + k]) !== 1) delete c['ek' + k]; }); });      // adında atölye / kulüp geçmeyen satırda seçim saklanmaz
  delete s.params.atolyeOkutan;
  s.norm.gorevler.forEach((g) => { if (g) gorevIsareti(g); });
}
// “Atölye / kulüp” kutusu (görev tablosu; gorevler[].atolye 1 / 0): mahsup, kutusu işaretli görevdeki kişileri sayar. Alan yoksa addan konur. Ad yazılırken atölye /
// kulüp içermeyen hâlden içeren hâle geçerse kutu işaretlenir (oncekiAd), kendiliğinden kaldırılmaz; elle kaldırılan (0), ad düzenlenince geri gelmez.
function gorevIsareti(g, oncekiAd) {
  if (g.atolye !== 1 && g.atolye !== 0) delete g.atolye;
  if (!E.blank(g.ad) && E.atolyeGorevAdi(g.ad) && (g.atolye === undefined || (oncekiAd !== undefined && !E.atolyeGorevAdi(oncekiAd)))) g.atolye = 1;
}
function gorevDisiDuzenle(l) {
  const y = [];
  (Array.isArray(l) ? l : []).forEach((x) => {
    if (!x || typeof x !== 'object') return;
    const r = { id: typeof x.id === 'string' && /^[\w-]+$/.test(x.id) && !y.some((k) => k.id === x.id) ? x.id : gorevDisiKimlik(y.concat(l)) };
    GOREV_DISI_ALAN.forEach((k) => { r[k] = x[k] === undefined ? null : x[k]; }); ['ogretmen', 'saat'].forEach((k) => { if (!E.blank(x[k])) r[k] = x[k]; }); y.push(r);
  });
  return y;
}
function kayittanYukle(x) {
  MEB_KURAL_MSG = ''; EK_TAKVIM_MSG = false; NORM24_MSG = null; CINS_MSG = false; GOREV_MSG = null; KIRA_MSG = 0; MIZAN_KIP_MSG = false; IG_TEMIZ_MSG = 0; GIDER_MSG = false;
  ING_MSG = ingGecisVar(x);
  ETUT_MSG = !!(x && x.params && x.params.fiyatKurali === 'paket' && !(E.N(x.params.fiyatSurum) >= 2));
  KITAP_MSG = !!(x && x.params && x.params.fiyatKurali === 'paket' && !(E.N(x.params.fiyatSurum) >= 3));
  // yeni çalışmanın birim / vergi dilimi varsayılanları ve kuralları alanı olmayan eski kayda geçmesin: rakamlar kendiliğinden değişmez
  const taban = clone(DEFAULTS);
  Object.assign(taban.params, { gvLimit1: DILIM_ESKI.slice(), dilimKurali: null, birimKurali: null, indirimKurali: null, bursKurali: null, ogrTabanKurali: null, mezunOgr: null, nakitOncesi: null, veliKurali: null, tahsilKurali: null, ayrilisKurali: null, ekDersKurali: null, ekDersMahsup: null }); INDIRIM_AC = true; VELI_AC = true;
  taban.norm.gorevler.forEach((g) => { if (g && BIRIM_ESKI[g.ad] !== undefined) g.birim = BIRIM_ESKI[g.ad]; });
  const s = mergeInto(taban, x);
  if (!(x && x.params && E.N(x.params.fiyatSurum) >= 2)) s.params.fiyatSurum = null;
  else if (!(E.N(x.params.fiyatSurum) >= 3)) s.params.fiyatSurum = x.params.fiyatSurum;   // varsayılandaki 2 eski kayda geçmesin (normalize geçirir)
  // ek ders ücreti takvimi: varsayılandaki işaret eski kayda geçmesin – geçişi normalize yapar ve Başlangıç'ta not çıkarır
  if (!(x && x.params && x.params.ekTakvim === 'enflasyon')) s.params.ekTakvim = null;
  if (!(x && x.params && E.N(x.params.normSurum) >= 2)) s.params.normSurum = null;   // 22 → 24 geçişini normalize bir kez yapar
  if (!(x && x.params && E.N(x.params.kiraSurum) >= 2)) s.params.kiraSurum = null;   // kira geçiş notunu normalize bir kez kurar
  if (!(x && x.params && E.N(x.params.igTemizSurum) >= 1)) s.params.igTemizSurum = null;   // ig yer tutucu onarımını normalize bir kez yapar
  // gider tahmin yöntemi: varsayılandaki 'endeks' kayda doğrudan geçmez – geçişi (ve notu) normalize yapar; geçişi görmüş kayıt kendi seçimini taşır
  if (!(x && x.params && E.N(x.params.giderSurum) >= 1)) { s.params.giderSurum = null; s.params.giderYontem = null; }
  else s.params.giderYontem = x.params.giderYontem || 'endeks';   // geçişi görmüş ama yöntemi boş (elle düzenlenmiş) kayıt yeni yönteme; eski yöntem yalnız açıkça 'eski'
  if (!(x && x.params && E.N(x.params.gorevSurum) >= 2)) s.params.gorevSurum = null;   // görev varsayılanları geçişini normalize bir kez yapar
  if (!(x && x.params && E.N(x.params.deAdSurum) >= 2)) s.params.deAdSurum = null;   // D. Eğitimi ad çevirisini normalize bir kez yapar
  if (!(x && x.params && E.N(x.params.cinsSurum) >= 2)) { s.params.cinsSurum = null; if (!(x && x.params && 'cinsiyetAyri' in x.params)) s.params.cinsiyetAyri = null; }   // kız / erkek varsayılanı: normalize bir kez işaretler
  if (!(x && x.params && 'enflasyon2' in x.params)) s.params.enflasyon2 = null;
  // Öğrenci giriş şekli: her açılışta ayrıntılı.
  // Basit kipte kaydedilmiş çalışmanın sınıf satırları (S.ogr) basit girişte zaten dağıtılmıştır; sayılar ve hesap aynen kalır.
  if (s.ui) s.ui.ogrMod = 'ayrinti';
  // İngilizce (Native): yeni çalışmada her sınıfta 2 saat; alanı olmayan kayıtlı çalışma 0 saatle açılır (hesap değişmez).
  // Okutan, görev listesinde varsayılan Native görevi varsa odur.
  if (!(x && x.norm && x.norm.native)) {
    const ng = DEFAULTS.norm.native.okutan1, var_ = s.norm.gorevler.some((g) => g && g.ad === ng) ? ng : null;
    s.norm.native = { okutan1: var_, okutan2: var_, okutan3: var_, okutan3E: null, saat: [0, 0, 0, 0, 0, 0, 0, 0, 0] };
  }
  // takviye ücreti varsayılanı 650 TL yalnız yeni çalışmada; alanı olmayan eski kayıt boş kalır (ek ders ücreti)
  if (!(x && x.params && 'takUcret' in x.params)) s.params.takUcret = null;
  // hedef kâr oranları varsayılanı %20 / %20 / %50 yalnız yeni çalışma ve örnek veride; kayıtlı çalışmada kurumun oranı
  // değişmez, alanı olmayan (bozuk / elle hazırlanmış) kayıtta önceki varsayılan (%10 / %5 / %0) kalır – rakamlar değişmesin
  [['hedefMarj', 0.1], ['yemekMarj', 0.05], ['kitapMarj', 0]].forEach(([k, v]) => { if (!(x && x.params && k in x.params)) s.params[k] = v; });
  // plan adları: “Kasım planı” → “Kayıt Ücreti Çalışması”, “Eylül kesinleşen” → “Yıllık Bütçe”
  if (s.ui) s.ui.planAdi = ({ 'Kasım planı': 'Kayıt Ücreti Çalışması', 'Eylül kesinleşen': 'Yıllık Bütçe' })[s.ui.planAdi] || s.ui.planAdi;
  return normalize(s);
}
// yüklenen yedek JSON'u “__proto__” gibi anahtarlarla bütün nesnelere alan ekleyemesin
// (prototip kirletme → her giriş kutusuna betik). Yalnız nesnenin kendi anahtarları kopyalanır.
const YASAK_ANAHTAR = new Set(['__proto__', 'constructor', 'prototype']);
function mergeInto(d, x) {
  for (const k of Object.keys(x || {})) {
    if (YASAK_ANAHTAR.has(k)) continue;
    if (x[k] !== null && typeof x[k] === 'object' && !Array.isArray(x[k]) && d[k] && typeof d[k] === 'object' && !Array.isArray(d[k])) mergeInto(d[k], x[k]);
    else d[k] = x[k];
  }
  return d;
}
// V.1.1.7: aynı çalışma iki sekmede açıksa son yazan öbürünü sessizce ezmesin. DEPO_SON bu sekmenin en son okuduğu / yazdığı kayıttır;
// kayıttan önce tarayıcıdaki kayıt buna eşit değilse başka bir sekme yazmıştır: yazılmaz, kullanıcıya sorulur. Yalnız tarayıcı kaydına bakılır.
let DEPO_SON = null;
const depoHam = () => { try { return localStorage.getItem(STORE_KEY); } catch (e) { return null; } };
const depoBaskaSekme = () => { const h = depoHam(); return h !== DEPO_SON && h !== null; };
function loadState() {
  DEPO_SON = depoHam();
  const x = okuDepo(STORE_KEY); return x ? kayittanYukle(x) : null;
}
function ustNot(id, html, cls) {          // sayfanın üstünde, bütün ekranlarda duran bilgi kutusu ('' = kaldır)
  let el = document.getElementById(id);
  if (!html) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement('div'); el.id = id; const v = $('#views'); v.parentNode.insertBefore(el, v); }
  el.className = 'msg noprint ' + cls; el.style.margin = '8px 14px 0'; el.innerHTML = html;
}
function depoUyari() {
  clearTimeout(SAVE_T); clearTimeout(IK_DEPO_T);
  const s = $('#savest'); if (s) s.textContent = 'Kaydedilmedi – başka sekmede değişti';
  ustNot('depoCakisma', '<b>Bu çalışma başka bir sekmede değiştirildi.</b> Öbür sekmenin kaydı ezilmesin diye bu sekmedeki değişiklikler kaydedilmiyor. Hangisi geçerli olsun?'
    + '<div class="row"><button class="btn pri" data-act="depo-oku">Öbür sekmenin kaydını aç</button><button class="btn" data-act="depo-yaz">Bu sekmedekini kaydet</button>' + (IK_KIP ? '' : '<button class="btn" data-act="backup">Yedek al</button>') + '</div>', 'w');
}
window.addEventListener('storage', (e) => { if (IK_KIP) { ikDepoOlayi(e); return; } if (!DEPO_KAPALI && e.key === STORE_KEY && e.newValue !== null && e.newValue !== DEPO_SON) depoUyari(); });
let DEPO_KAPALI = false;      // sayfa yeniden açılmak üzereyken (depo-geri) kayıt yapılmaz
// Son yarım saniyede yazılan, sayfa kapanırsa kaybolmasın (V.1.2): bekleyen kayıt hemen yazılır
let SAVE_IS = null;
function saveNow() { if (!SAVE_IS) return; clearTimeout(SAVE_T); const f = SAVE_IS; SAVE_IS = null; f(); }
window.addEventListener('pagehide', saveNow);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') saveNow(); });
function saveSoon() {
  clearTimeout(SAVE_T); SAVE_IS = null;
  if (IK_KIP) { ikDepoKaydet(); return; }            // İK personel dosyası: yalnız parolayla şifreli kayıt (app_norm.js)
  if (DEPO_KAPALI) return;
  SAVE_IS = () => {
    if (DEPO_KAPALI) return;
    if (depoBaskaSekme()) { depoUyari(); return; }
    try { const m = JSON.stringify(S); localStorage.setItem(STORE_KEY, m); DEPO_SON = m; STORAGE_OK = true; const t = new Date(); $('#savest').textContent = 'Kaydedildi ' + t.toTimeString().slice(0, 5); }
    catch (e) { STORAGE_OK = false; $('#savest').textContent = 'Tarayıcı kaydı kullanılamıyor – Yedek al'; }
  };
  SAVE_T = setTimeout(saveNow, 450);
}
function computeV() {
  const P = S.params, V = {};
  V.donemBas = P.donem.map((d, i) => (i === 0 ? d.bas : addDays(P.donem[i - 1].bit, 1)));
  const sumOg = (f) => S.ogr.reduce((a, r, i) => a + E.N(f(r, i)), 0);
  V.ogSum = { mevcut: sumOg((r) => r.mevcut), yen: [0, 1, 2, 3, 4].map((j) => sumOg((r) => r.yen[j])), yeni: [0, 1, 2, 3, 4].map((j) => sumOg((r) => r.yeni[j])), kardes: sumOg((r) => r.kardes), personelCocuk: sumOg((r) => r.personelCocuk), idariCocuk: sumOg((r) => r.idariCocuk), pesin: sumOg((r) => r.pesin), burslu: sumOg((r) => r.burslu), muaf: sumOg((r) => r.muaf), etutAlan: sumOg((r) => r.etutAlan), takviyeAlan: sumOg((r, i) => (takviyeKapali(i) ? 0 : r.takviyeAlan)) };
  V.ogSum.J = R.og.reduce((a, o) => a + o.J, 0); V.ogSum.K = R.og.reduce((a, o) => a + o.K, 0); V.ogSum.Q = R.og.reduce((a, o) => a + o.Q, 0);
  V.basit = { dagYen: S.basit.dagYen.reduce((a, x) => a + E.N(x), 0), dagYeni: S.basit.dagYeni.reduce((a, x) => a + E.N(x), 0) };
  V.yil = E.N(S.meta.butceYili);
  V.ekYeni = R.derived.ekUcret[1]; V.ekSonraki = R.derived.ekUcret[2];
  V.mizanSatir = S.mizan.filter((m) => !E.blank(m.kod)).length;
  const kods = S.ig.filter((r) => r.tip === 'veri').map((r) => r.kod);
  V.mizanEs = S.mizan.map((m) => (E.blank(m.kod) ? '' : (kods.some((k) => String(m.kod).indexOf(k) === 0) ? 'Eşleşti' : 'Eşleşmedi')));
  return V;
}
// “⚠ Sınır dışı ders var” yerine ders, yazılan saat ve izin verilen aralık (V.1.2)
function sinirDisiDersler(j) {
  return sinirDisiYaz(S.ogr[j].ad, { eff: R.plan.eff[j], sinir: R.plan.sinir[j] });
}
function sinirDisiYaz(ad, p) {
  const l = p.sinir.filter(([r, a, u]) => { const x = p.eff[r]; return x < a || x > u || x !== Math.round(x); })
    .map(([r, a, u]) => `${PLAN_LIB_DATA.courses[r].replace(/ \(.*$/, '')} ${fmt(p.eff[r], 'num')} saat; izin verilen ${a === u ? a : a + '–' + u}`);
  return l.length ? `⚠ Sınır dışı ders: ${ad} – ${l.join(' · ')}` : '';
}
function recalc() {
  R = E.compute(S);
  R.plan.durum = R.plan.durum.map((d, j) => (R.plan.sinirDisi[j] > 0 ? sinirDisiDersler(j) || d : d));
  yasDurumlari();
  if (INDIRIM_AC && E.blank(S.params.bursKurali) && !bursluVar()) bursUygula(S);
  if (INDIRIM_AC && E.blank(S.params.ayrilisKurali) && !(Math.abs(R.ek.ayrilis) > 0.5)) ayrilisUygula(S);
  if (INDIRIM_AC && E.blank(S.params.tahsilKurali) && !(R.ek.tahsil > 0)) tahsilUygula(S);      // yalnız açılışta; tutar yokken sonuç aynı
  if (INDIRIM_AC) { INDIRIM_AC = false; if (E.blank(S.params.indirimKurali) && !tasanSinif().length) sinirUygula(S); }      // yalnız açılışta; sonuç değişmez
  if (VELI_AC) { VELI_AC = false; if (E.blank(S.params.veliKurali) && !veliFarki().length) veliUygula(S); }      // yalnız açılışta; liste değişmez
  R.V = computeV(); girisKontrolleri();
}
// Giriş kontrolleri (V.1.2): motorun kontrol listesinin sonuna eklenir; hesaba dokunmaz.
// SINIR: ekrandaki kutuların sınırları (inp yazar). Sınır dışı değer kutuda kırmızıydı ama hesaba giriyor, Kontroller saymıyordu.
const SINIR = {};
function sinirDisi(path, k) {
  const v = gp(S, path);
  if (typeof v !== 'number') return false;
  if (k.min !== undefined && v < Number(k.min)) return true;
  if (k.max !== undefined && v > Number(k.max)) return true;
  if (k.min === undefined && k.t !== 'pct' && v < 0 && /^(ogr|personel|ucret|params|basit|ig)\./.test(path)) return true;      // gider: elle yazılan eksi (faturadan / mizandan gelen iade fazlası kutuya yazılmaz, geçerlidir)
  return /^(ogr\.\d+\.|params\.mezunOgr$|params\.kulupGrup$|norm\.yas\.sube\.)/.test(path) && k.t === 'int' && Math.abs(v - Math.round(v)) > 1e-9;
}
// Yazım hatası olabilecek tutar (bir sıfır fazla / eksik): aynı sütundaki kademe ücretlerinin, maaşta aynı personel sınıfının ortancasından
// üç kattan uzak. “Doğru” denen değer (S.ui.ucOnay) değişmedikçe yeniden sorulmaz.
function ucDegerler() {
  const L = [], onay = (S.ui && S.ui.ucOnay) || {}, KAT = 3;
  const tara = (dizi) => {
    const x = dizi.filter((a) => typeof a.v === 'number' && a.v > 0); if (x.length < 3) return false;
    const s = x.map((a) => a.v).sort((a, b) => a - b), n = s.length, med = n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
    x.forEach((a) => { if ((a.v > KAT * med || a.v < med / KAT) && onay[a.path] !== a.v) L.push(Object.assign({ med, medAd: 'benzer personelin ortadaki maaşı – ortanca' }, a)); });
    return true;
  };
  const KL = ['eğitim', 'etüt', 'takviye ders', 'yemek', 'kitap-kırtasiye'];
  [['ilan', 'geçen yıl', 'fiyat'], ['karar', 'bu yıl', 'fiyat']].forEach(([alan, ne, go_]) => KL.forEach((kl, j) => {
    const hepsi = S.ogr.map((o, i) => ({ path: `ucret.${alan}.${i}.${j}`, v: ((S.ucret[alan] || [])[i] || [])[j], ad: `${o.ad} – ${ne} ${kl} ücreti`, go: go_, k: o.kademe, medAd: 'benzer sınıfların ortadaki ücreti – ortanca' }));
    Array.from(new Set(hepsi.map((a) => a.k))).forEach((k) => {
      const grup = hepsi.filter((a) => a.k === k);
      if (!tara(grup)) {                 // kademede üçten az fiyat varsa bütün sınıfların ortancasına bakılır
        const once = L.length; tara(hepsi); for (let q = L.length - 1; q >= once; q--) if (L[q].k !== k) L.splice(q, 1);
      }
    });
  }));
  const kadro = S.personel.map((p, i) => ({ path: `personel.${i}.mevcutNet`, v: p.mevcutNet, ad: `${p.ad} – net maaş`, go: 'personel', k: p.sinif, uy: !E.blank(p.ad) && p.tur === 'Kadrolu' })).filter((a) => a.uy);
  Array.from(new Set(kadro.map((a) => a.k))).forEach((k) => tara(kadro.filter((a) => a.k === k)));
  // işletme gideri (V.1.2): elle yazılan tutar kendi dayanağından beş kattan uzaksa, dayanağı yoksa öbür bütün giderlerin toplamını aşıyorsa sorulur
  const gid = (a, med, medAd, kat) => { if (a.v > 0 && med > 0 && (a.v > kat * med || (kat > 1 && a.v < med / kat)) && onay[a.path] !== a.v) L.push(Object.assign({ med, medAd }, a)); };
  const topG = R.ozet.topGider;
  S.ig.forEach((r, i) => {
    if (r.tip !== 'veri') return;
    const o = R.ig.rows[i], ad = `${r.kod} ${r.ad}`, C = E.N(r.c);
    if (!E.blank(r.karar)) { const a = { path: `ig.${i}.karar`, v: E.N(r.karar), ad: ad + ' – bütçe kararı', go: 'ig' }; if (o.H > 0) gid(a, o.H, 'programın tahmini', 5); else gid(a, topG - o.J, 'öbür bütün giderlerin toplamı', 1); return; }
    const uc = E.N(o.E) > 0 ? E.N(o.E) : E.N(o.D);
    if (C > 0) { const a = { path: `ig.${i}.c`, v: C, ad: ad + ' – geçen yıl', go: 'ig' }; if (uc > 0) gid(a, uc * 4, 'üç aylık gerçekleşenin yıla çevrilmişi', 5); else gid(a, topG - o.J, 'öbür bütün giderlerin toplamı', 1); }
  });
  (S.params.digerGider || []).forEach((r, i) => gid({ path: `params.digerGider.${i}.tutar`, v: E.N(r.tutar), ad: `Diğer giderler – ${r.ad || (i + 1) + '. satır'}`, go: 'varsayim' }, topG - E.N((R.digerGiderBrut || [])[i]), 'öbür bütün giderlerin toplamı', 1));
  return L;
}
// Oran kutusuna 0,27 yazılması (%27 yerine binde 2,7): yalnız gerçekte %1'in altında olamayacak oranlar sorulur (damga vergisi vb. dışarıda)
const ORAN_KUTU = [['enflasyon', () => `${yilSay(0)} enflasyon tahmini`], ['enflasyon2', () => `${yilSay(1)} enflasyon tahmini`], ['tefeTufe', () => '(ÜFE + TÜFE) / 2 oranı'], ['odenekArtis', () => 'Hazırlık ödeneği artışı'], ['hedefMarj', () => 'Hedef kâr oranı'], ['kiraStopaj', () => 'Kira stopajı oranı'], ['kvOrani', () => 'Kurumlar vergisi oranı'], ['kdv', () => 'KDV oranı – eğitim ve etüt'], ['kdvTakviye', () => 'KDV oranı – takviye'], ['kdvYemek', () => 'KDV oranı – yemek'], ['sgkIsci', () => 'SGK işçi payı'], ['sgkIsveren', () => 'SGK işveren payı']];
const yilSayi = (v) => Math.round(v * 1e6) / 1e6;
function kucukOranlar() {
  const onay = (S.ui && S.ui.ucOnay) || {};
  const L = ORAN_KUTU.map(([k, ad]) => ({ path: 'params.' + k, v: S.params[k], ad: ad(), go: 'varsayim' })).concat(S.ig.map((r, i) => ({ path: `ig.${i}.enf`, v: r.enf, ad: `${r.kod || ''} ${r.ad || ''} – kaleme özel enflasyon`, go: 'ig' })));
  if (indAcik()) S.ucret.indSinif.oran.forEach((o, i) => IND_KALEM.forEach(([k, ad]) => L.push({ path: `ucret.indSinif.oran.${i}.${k}`, v: o[k], ad: `${S.ogr[i].ad} – ${ad} indirimi (sınıfa özel)`, go: 'fiyat' })));
  return L.filter((a) => typeof a.v === 'number' && a.v > 0 && a.v < 0.01 && onay[a.path] !== a.v).map((a) => Object.assign(a, { oneri: yilSayi(a.v * 100) }));
}
// Kayıt dönemi tarihleri (V.1.2): boş, ters ya da bütçe yılına uymayan tarih – taksitlerin ayı ve 1 Eylül nakdi bunlardan bulunur
function donemUyarilari() {
  const d = S.params.donem || [], Y = yilSay(0), u = [], t = (x) => fmtDate(x); let once = d[0] ? d[0].bas : null;
  if (d[0] && !d[0].bas) u.push('1. dönemin başlangıcı boş');
  d.forEach((x, i) => {
    if (!x.bit) { u.push(`${i + 1}. dönemin bitişi boş`); return; }
    if (once && x.bit < once) u.push(i === 0 ? `1. dönemin bitişi (${t(x.bit)}) başlangıcından (${t(once)}) önce` : `${i + 1}. dönemin bitişi (${t(x.bit)}) önceki dönemin bitişinden (${t(once)}) önce`);
    once = x.bit;
  });
  const bas = d[0] && d[0].bas, son = d.map((x) => x.bit).filter(Boolean).sort().pop();
  if (bas && (bas < `${Y - 1}-07-01` || bas > `${Y}-10-31`)) u.push(`kayıtların başlangıcı (${t(bas)}) ${Y}-${String(Y + 1).slice(2)} bütçe yılının kayıt zamanına uymuyor`);
  else if (son && (son > `${Y + 1}-08-31` || son < `${Y - 1}-09-01`)) u.push(`son dönemin bitişi (${t(son)}) ${Y}-${String(Y + 1).slice(2)} bütçe yılına uymuyor`);
  return u;
}
// Tek “hesap geçerli mi” kapısı (V.1.2): eksik zorunlu veri, sınır dışı ya da okunamayan değer varken hiçbir çıktı kâr / zarar göstermez, plan dosyası
// üretilmez. Hızlı deneme ve öğrenci olasılığı kutuları (planDisi) planın verisi değildir.
const gecersizMi = () => (R.gecersiz || []).length > 0;
function gecersizBul() {
  const L = R.eksik.kapi.map((e) => ({ neden: `Eksik veri: ${e.ad}`, go: e.go || 'varsayim' }));
  const kesir = (p) => { const k = SINIR[p]; return k.t === 'int' && !sinirDisi(p, Object.assign({}, k, { t: 'num' })); };      // tam sayı olmalı (öğrenci, şube)
  const grupla = (yollar, ad) => { const m = {}; yollar.forEach((p) => { const g = yolEkran(p); (m[g] = m[g] || []).push(p); }); Object.keys(m).forEach((g) => L.push({ neden: `${TITLES[g] || g}: ${m[g].length} kutuda ${ad}`, go: g })); };
  const sd0 = R.sinirDisi.filter((p) => !planDisi(p)), sd = sd0.filter((p) => !kesir(p)), ek = sd.filter((p) => /^ig\.|^params\.digerGider\./.test(p) && E.N(gp(S, p)) < 0);
  grupla(ek, 'eksi tutar (gider eksi yazılamaz)'); grupla(sd.filter((p) => ek.indexOf(p) < 0), 'sınır dışı değer');
  grupla(sd0.filter((p) => kesir(p) && p !== 'params.kulupGrup'), 'kesirli sayı (tam sayı yazın)');
  if (sd0.some((p) => kesir(p) && p === 'params.kulupGrup')) L.push({ neden: `Norm Kadro › Atölye ve kulüpler: ortalama grup büyüklüğü ${NF2.format(S.params.kulupGrup)} yazılı – tam sayı yazın`, go: 'norm' });
  grupla(R.okunamayan.filter((p) => !planDisi(p)), 'okunamayan değer');
  return L;
}
function gecersizHtml(ne) {
  if (!gecersizMi()) return '';
  return `<div class="msg e hesapGecersiz"><b>Hesap tamamlanamıyor – ${ne || 'kâr / zarar'} gösterilmiyor.</b> Önce şunları düzeltin:<ul style="margin:6px 0">${R.gecersiz.map((x) => `<li>${esc(x.neden)} – <a class="lnk" data-go="${x.go}">${esc(TITLES[x.go] || x.go)} ▸</a></li>`).join('')}</ul></div>`;
}
function gecersizUyar(ne) { if (!gecersizMi()) return false; alert(`${ne} hazırlanmadı: hesap tamamlanamıyor.\n\n${R.gecersiz.map((x) => `• ${x.neden} (${TITLES[x.go] || x.go} sayfası)`).join('\n')}`); go(R.gecersiz[0].go); return true; }
// Hedef kâr tek yerden (V.1.2): okul geneli oranla çalışan türlerde hedef = toplam gider × hedef kâr oranı; kademe bazında türde her kalemin kendi oranı
// (kayıtlı çalışmada öğrenci artışı kararıyla birlikte; karar verilmemişse önceki hesap: kalemlerin hedef kârları toplamı – V.1.2)
const hedefYeni = (p) => p.ogrTabanKurali === 'toplam';
const hedefTutar = (r, p) => (r.fiyatKurali === 'kademe' || !hedefYeni(p) ? r.ozet.hedefVok : r.ozet.topGider * E.N(p.hedefMarj));
const hedefOgrSay = (r, t) => (r.senaryo.katki > 0 ? (r.senaryo.plan.sabit - r.ozet.diger + t) / r.senaryo.katki : 0);
function hedefHesap() {
  const oz = R.ozet, tutar = hedefTutar(R, S.params);
  return { tutar, fark: oz.vok - tutar, oran: oz.topGider === 0 ? 0 : tutar / oz.topGider, bilgi: R.fiyatKurali === 'mebbis' };
}
// Başa baş öğrenci sayısı tek yerden: şube birleştirme dahil hesap; bulunamazsa (plan zararda) şube ve kadro sabitken
// Pano ve Yönetim Özeti: önceki tanımın sayısı da adıyla yanında durur (V.1.2)
const basabasSabit = () => (R.senaryo.basabasBirlesik && R.senaryo.basabas > 0 ? `; şube ve kadro hiç değişmezse ${fmt(R.senaryo.basabas, 'int')} öğrenci (plandan ${fmt(R.senaryo.basabasFark, 'int')})` : '');
const basabasOgr = () => (R.senaryo.basabasBirlesik ? R.senaryo.basabasBirlesik.ogr : R.senaryo.basabas);
// Giderin içindeki tahmini kalemler ve hazırlık ödeneği (Özet, Yönetim Özeti)
const EK_DERS_AD = 'Ek ders: atölye / kulüp ve ders dışı görev';
const ekDersSatirlari = () => (R.ekDers.toplam > 0.5 ? [[EK_DERS_AD, R.ekDers.toplam], ['– atölye / kulüp', R.ekDers.atolye], ['– ders dışı görev', R.ekDers.gorev]] : []);
const tahminiKalemler = () => [['Hazırlık ödeneği (personel giderinin içinde)', R.odenek.maliyet]].concat(ekDersSatirlari().map(([a, v], i) => [i ? a : a + ' (personel giderinin içinde)', v]), EK_GIDER.map(([, ad, k]) => [ad + ' (tahmini)', R.ek[k]])).filter(([, v]) => Math.abs(E.N(v)) > 0.5);
// ================================================================ TEK eksik giriş işlevi (V.1.2)
//  sorusunun tek yanıtı eksikGiris'tir. Sonuç gösteren her yer (Özet, Pano, Yönetim,
// Fiyatlar, Veli Ücret Listesi, senaryo, nakit, yazdırma, CSV, plan dosyası) onun R.eksik'ine bakar. Ölçüt: kutu hesapta KULLANILIYOR ve BOŞ mu
// doldurulup yeniden hesaplanır (doldur), sonuç oynuyorsa kullanılıyordur. 0 yazılmış kutu boş değildir. Her maddenin sınıfı:
//   kapi  : boşken sonuç yanlıştır; kâr ve bağlı ücretler gizlenir, kutunun adı yazar
//   uyari : boşluğun bilinen karşılığı vardır (parantezde); Kontroller'de sayılır, ücreti değiştiriyorsa ücret sayfa ve dosyalarında da yazar
//   not   : meşru olabilir; sonuç sayfalarında ve yazdırmada bilgi olarak yazar
//   istege: isteğe bağlı kutu, boş = 0 / yok; Kontroller'de tek bilgi satırı
//   motor : satırın kendi kontrolü (engine.js) zaten uyarır; burada yalnız kutusu bilinir
// Madde: { sinif, ad, yol: [kutular], doldur(s, k) }. Kutu listesinin tam olduğu test_eksik_giris_ui.js'te, motorun okuduğu alanlarla sınanır.
const karOynar = (degistir) => { const e = etkiHesap(degistir); return Math.abs(e.kar) > 0.5 || Math.abs(e.r.ozet.vsk - R.ozet.vsk) > 0.5; };
const hedefOynar = (degistir) => Math.abs(etkiHesap(degistir).r.ozet.hedefVok - R.ozet.hedefVok) > 0.5;
// Boş kutuya, yalnız “kullanılıyor mu” sorusu için konan değer (kayda geçmez); k ikinci deneme için ölçek
function ornekDeger(p, k) {
  const c = k || 1, u = p.match(/^ucret\.(?:ilan|karar)\.\d+\.(\d)$/), sy = (v) => (typeof v === 'number' ? v * c : v);
  if (u) { const v = S.ucret.ilan.map((r) => E.N((r || [])[u[1]])).filter((x) => x > 0); return (v.length ? Math.min(...v) : 1000) * c; }
  if (p === 'params.fiyatKurali') return c === 1 ? 'mebbis' : 'paket';
  if (/^params\./.test(p)) { const d = gp(DEFAULTS, p); return E.blank(d) || d === 0 ? 100 * c : sy(d); }
  return (/^ogr\./.test(p) ? 10 : /^personel\.\d+\.\w*[Nn]et/.test(p) ? 50000 : /^ig\.|^mizan\.\d+\.(c|d|e|da|ea)$/.test(p) ? 100000 : 1) * c;
}
// Seçim kutusunun olası değerleri sorusu her seçenekle ayrı denenir (sayı konamaz)
function secenek(p) {
  const saatli = () => S.norm.gorevler.filter((g) => g.yontem === 'Ders saati' && !E.blank(g.ad)).map((g) => g.ad).slice(0, 3);
  if (/^norm\.(cizelge\.\d+|native)\.okutan/.test(p)) return saatli(); if (/^norm\.plan\.secim\./.test(p)) return planSecenek(Number(p.split('.')[3])).slice(0, 3); if (/^params\.sinif\.\d+\.zamAyi$/.test(p)) return ['Ocak', 'Eylül'];
  // hesap kodu: önce aynı adlı gider satırınınki, sonra mizanda henüz olmayan gider kodları (her kalemden bir tane)
  if (/^mizan\.\d+\.kod$/.test(p)) { const ad = (S.mizan[Number(p.split('.')[1])] || {}).ad, v = S.ig.filter((r) => r.tip === 'veri' && !E.blank(r.kod)), yok = v.filter((r) => !S.mizan.some((m) => m.kod === r.kod)), kl = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'].flatMap((k) => [yok.find((r) => r.kalem === k), v.find((r) => r.kalem === k)]); return [...new Set(v.filter((r) => r.ad === ad).concat(kl).filter(Boolean).map((r) => r.kod))]; }
  if (/^ogr\.\d+\.sube$/.test(p)) { const n = Math.max(1, Math.ceil(E.N((R.og[Number(p.split('.')[1])] || {}).R) / 24)); return [n, n + 1]; } if (/^ogr\.\d+\.bursOran$/.test(p)) return [0.25, 1];
  const m = p.match(/^(norm\.gorevler|ig|personel)\.\d+\.(\w+)$/); if (!m) return null;
  const [, d, k] = m;
  if (k === 'dagitim') return E.DAG_LIST; if (k === 'kalem') return ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye']; if (k === 'yontem') return ['Ders saati', 'Şube', 'Öğrenci', 'Sabit']; if (k === 'grup') return ['Eğitim', 'İdari', 'Destek'];
  if (d === 'norm.gorevler' && k === 'ad') { const ad = new Set(S.norm.gorevler.map((g) => g.ad)), a = [...new Set(S.personel.map((x) => x.gorev).concat(...S.norm.cizelge.concat([S.norm.native]).map((c) => [c.okutan1, c.okutan2, c.okutan3, c.okutan3E])))].filter((x) => !E.blank(x) && !ad.has(x)); return a.length ? a.slice(0, 4) : null; }      // personelde ya da ders tablosunda geçip görev listesinde olmayan ad
  if (d === 'personel' && k === 'tur') return ['Kadrolu', 'Ders Saat Ücretli'];
  if (d === 'personel' && k === 'gorev') return ['Ders saati', 'Şube', 'Öğrenci', 'Sabit'].map((y) => (S.norm.gorevler.find((g) => g.yontem === y && !E.blank(g.ad)) || {}).ad).filter(Boolean);
  if (d === 'personel' && k === 'sinif') return S.params.sinif.map((x) => x.ad).filter(Boolean);
  return null;
}
// Varsayım kutuları. kul: hesapta kullanılıyor mu (yoksa doldurup bakılır); sf: 0 yazılmışsa “doğru mu” diye sorulur; art: 0 da eksiktir
function varsayimKutulari() {
  const y = yilSay(0), kal = (a, b) => R.motor.some((o, i) => o[a] > 0 && (b ? b(S.ogr[i], i) : true)), tur = (t) => S.personel.some((p) => !E.blank(p.ad) && (p.tur === 'Ders Saat Ücretli') === t);
  const kisi = tur(true) || tur(false), her = () => true, var_ = () => kisi, P = (k, ad, ek) => Object.assign({ sinif: 'kapi', yol: ['params.' + k], ad }, ek);
  const dizi = (k, ad, n, ek) => Object.assign({ sinif: 'kapi', yol: Array.from({ length: n }, (_, i) => `params.${k}.${i}`), ad }, ek), U = (k, ad, kabul, ek) => P(k, `${ad} (${kabul})`, Object.assign({ sinif: 'uyari', kul: her }, ek));
  return [
    P('asgOcak0', `${y - 1} asgari ücreti`, { kul: her, art: 1 }), P('asgOcak1', `${y} asgari ücreti`, { kul: her, art: 1 }), P('asgOcak2', `${y + 1} asgari ücreti`, { kul: her, art: 1 }),
    P('fiyatKurali', 'çalışma türü', { kul: her }), P('enflasyon', `${y} enflasyon tahmini`, { kul: her }), P('tefeTufe', '(ÜFE + TÜFE) / 2 oranı', { kul: her }),
    P('kdv', 'KDV oranı – eğitim ve etüt', { kul: her, sf: 1 }), P('kdvTakviye', 'KDV oranı – takviye ders', { kul: () => kal('AG', (r, i) => !takviyeKapali(i) && E.N(r.takviyeAlan) > 0), sf: 1 }),
    P('kdvYemek', 'KDV oranı – yemek', { kul: () => kal('AO'), sf: 1 }), P('sgkIsveren', 'SGK işveren payı – kadrolu', { kul: () => tur(false), sf: 1 }), P('sgkIsverenUcretli', 'SGK işveren payı – ders saat ücretli', { kul: () => tur(true), sf: 1 }),
    P('sgkIsci', 'SGK işçi payı', { kul: var_, sf: 1 }), P('damga', 'damga vergisi oranı', { kul: var_, sf: 1 }), P('sgkTavanKat', 'SGK tavanı katsayısı', { kul: var_, art: 1 }),
    dizi('gvOran', 'gelir vergisi dilim oranı', 5, { sf: 1, yoksa: { sinif: 'uyari', ad: 'gelir vergisi dilim oranı (kâr değişmiyor; Bordro sayfasındaki vergi 0 oranla yazılıyor)' } }), dizi('gvLimit1', 'gelir vergisi dilim sınırı', 4, { kul: var_, art: 1 }),
    P('ayHafta', 'aylık hafta katsayısı', { sf: 1 }), P('dersHaftasi', 'yıllık ders haftası', { sf: 1 }), P('mebDiger', 'diğer hizmetler MEB katsayısı', { sf: 1 }), P('ekUcret', 'saatlik net ek ders ücreti', { sf: 1 }),
    P('hedefMarj', 'hedef kâr marjı – eğitim ve takviye ders', { yoksa: { sinif: 'uyari', ad: 'hedef kâr oranı (hedef 0 sayılıyor)' } }), P('yemekMarj', 'hedef kâr marjı – yemek', { hedef: 1 }), P('kitapMarj', 'hedef kâr marjı – kitap-kırtasiye', { hedef: 1 }),
    P('kvOrani', 'kurumlar vergisi oranı', { sf: 1 }), P('normAcikDahil', 'norm kadro açığının ücrete eklenip eklenmeyeceği'),
    dizi('ekKats', 'ek ders takvimi katsayısı', 20), dizi('ucretli', 'ders saat ücretli takvimi katsayısı', 20),
    ...S.params.donem.map((_, i) => U(`donem.${i}.indirim`, `${i + 1}. dönem indirimi`, 'indirim yok', { kul: () => !indHepsiOzel('d' + i) })),
    U('sadakat', 'kayıt yenileme indirimi', 'indirim yok', { kul: () => !indHepsiOzel('sadakat') }), U('kardesIndirim', 'kardeş indirimi', 'indirim yok', { kul: () => !indHepsiOzel('kardesIndirim') }), U('personelIndirim', 'personel çocuğu indirimi', 'indirim yok', { kul: () => !indHepsiOzel('personelIndirim') }), U('idariIndirim', 'idari personel çocuğu indirimi', 'indirim yok', { kul: () => !indHepsiOzel('idariIndirim') }),
    U('finansalOran', 'peşin ödeme indirimi', 'indirim yok', { kul: () => !indHepsiOzel('finansalOran') }), U('yuvarlama', 'fiyat yuvarlama', 'yuvarlanmıyor'), U('enflasyon2', `${y + 1} enflasyon tahmini`, `${y} oranı kullanılıyor`),
    // boşken uygulama fiyatı ilan değil maliyet + kârdır; fark önemliyse kutu uyarıda, gerçekte kullanılan tutarla yazar (V.1.2)
    U('kitapUygulamaOran', 'kitap-kırtasiye uygulama oranı', `boş; maliyet + kâr ${kitapBosTutar()} TL uygulanıyor`, { kul: () => kitapBosFark() > 1000, ilanDisi: 1 }),
    U('takUcret', 'takviye ders saat ücreti', 'ek ders ücreti kullanılıyor', { kul: () => S.personel.some((p) => E.N(p.takviyeSaat) > 0) }),
  ];
}
// Uygulama oranı ve sınıfın uygulama fiyatı boş olan sınıflar: ilan fiyatı ile gerçekte kullanılan tutarın gelire etkisi (KDV hariç) ve tutarı
const kitapBos = () => (S.params.fiyatKurali === 'mebbis' || S.params.fiyatKurali === 'paket' ? R.motor.filter((o, i) => o.D > 0 && o.AP > 0 && E.blank((S.ucret.kitapUyg || [])[i])) : []);
const kitapBosFark = () => kitapBos().reduce((a, o) => a + Math.abs(E.N(o.AW) - E.N(o.AWu)) * o.AP, 0);
const kitapBosTutar = () => { const v = kitapBos().map((o) => E.N(o.AWu)), a = Math.min(...v), b = Math.max(...v); return !v.length ? '0' : b - a < 0.5 ? fmt(a, 'int') : `${fmt(a, 'int')} – ${fmt(b, 'int')}`; };
const kitapBosNot = () => (E.blank(S.params.kitapUygulamaOran) && kitapBos().length ? `Oran boş: gelir, ilan fiyatından değil maliyet + kârdan (${kitapBosTutar()} TL) hesaplanıyor${kitapBosFark() > 1000 ? '; ilan fiyatından alacaksanız %100 yazın' : ''}.` : '');
// İsteğe bağlı varsayım kutuları: boş = yok (0) ya da kutunun altında yazan karşılık. [yol ifadesi, ad]
const ISTEGE_PARAM = [[/^ayrilis(?!Kurali)/, 'yıl içinde ayrılan öğrenci'], [/^(maasEk|maasEkSinif\.\d+)$/, 'maaş tamponu'], [/^sinif\.\d+\.ekPuan$/, 'maaş artışı ek puanı'], [/^tahsilKayip$/, 'tahsil edilemeyen alacak'], [/^odenek/, 'hazırlık ödeneği'],
  [/^digerGider\.\d+\.tutar$/, 'diğer giderler'], [/^digerGelir\.\d+\.\w+$/, 'diğer gelirler'], [/^kitapPay\.\d+$/, 'kitap paketinin KDV payları (dağılım faturadan / %0 KDV)'], [/^kitapUygulamaOran$/, 'kitap-kırtasiye uygulama oranı (maliyet + kâr uygulanır, ilan fiyatını aşmaz)'],
  [/^(kvMahsup|digerMahsup)$/, 'mahsuplar'], [/^(amort|alim|omur|plan|kalanKira)\w*$/, 'sabit kıymet alımı ve amortismanı'], [/^pos(Pay|Oran)$/, 'POS komisyonu'], [/^mezunOgr$/, 'mezun öğrenci (tablodan bulunur)'], [/^(kiraStopaj|vukSinir)$/, 'kira stopajı oranı / demirbaş sınırı (yasal karşılığı kullanılır)'],
  [/^(paketElle|kademeFark)\.\w+$/, 'elle paket ve kademe başı farkı (program önerisi kullanılır)'], [/^nakit\w+$/, 'nakit akışı ayarları'], [/^muafKontenjan$/, 'muafiyet kontenjanı'], [/^(saatMax[12]|ekDersMax)$/, 'haftalık saat sınırları'],
  [/^(sgkIsciEmekli|sgkIsverenEmekli)$/, 'emekli çalışan SGK payları (normal oran kullanılır)'], [/^gvLimit1\.4$/, 'gelir vergisi son dilimi (üst sınır yok)'], [/^sen(Delta|Dusuk|Yuksek)$|^sube(Kap|Birles|Kapat)$/, 'olasılık ayarları'], [/^donem\.\d+\.(bas|bit)$/, 'kayıt dönemi tarihleri'], [/^sinif\.\d+\.zamAyi$/, 'zam ayı'], [/^cinsiyetAyri$/, 'kız ve erkek ayrı şube (ayrılmıyor)'], [/^(kulupGrup|atolyeKatsayi)$/, 'atölye / kulüp grubu (bölünmez) ve atölye / kulüp ek ders katsayısı (2)'], [/^(etutKurali|yemekArtisYok|digerGider\.\d+\.(ad|kiraTip))$/, 'ayar seçimleri']];
// Tablo satırları: dolu satırdaki boş kutu. [ad, sınıf, kabul]; motor: satırın kendi uyarısı var
const SATIR_KUTU = {
  personel: { ad: 'Personel', satir: () => S.personel, dolu: (p) => ['ad', 'gorev', 'mevcutNet', 'ucretliSaat'].some((k) => !E.blank(p[k])),
    kutu: { ad: ['ad', 'motor'], gorev: ['görev', 'motor'], sinif: ['personel sınıfı', 'motor'], tur: ['çalışma türü', 'motor'], mevcutNet: ['net maaş', 'motor'], ucretliSaat: ['ders saati net ücreti', 'uyari', 'maliyeti 0 sayılıyor'], maasaDahil: ['maaşa dahil saat', 'istege'], ekDers: ['ek ders saati', 'istege'],
      takviyeSaat: ['takviye saati', 'istege'], nobet: ['nöbet', 'istege'], calismaOran: ['çalışma oranı (tam)', 'istege'], basAy: ['başlama ayı (Eylül)', 'istege'], emekli: ['emekli', 'istege'], ozelEkDers: ['özel ek ders ücreti (genel)', 'istege'], digerEk: ['diğer ek ödeme', 'istege'], kira: ['kira yardımı', 'istege'],
      kiraAy: ['kira yardımı ayı', 'istege'], kiraBrut: ['kira yardımı net / brüt', 'istege'], odenek: ['hazırlık ödeneği', 'istege'], odenekOran: ['ödenek payı', 'istege'], odenekTutar: ['ödenek tutarı', 'istege'], dagitim: ['dağıtım (görevinki)', 'istege'], 'pay.0': ['kademe payı', 'istege'], 'pay.1': ['kademe payı', 'istege'], 'pay.2': ['kademe payı', 'istege'],
      yeniNetOverride: ['elle yeni net', 'istege'], sonrakiNetOverride: ['elle sonraki net', 'istege'], zamAyiOverride: ['zam ayı (sınıfınki)', 'istege'], zamSayisiOverride: ['zam sayısı', 'istege'] } },
  'norm.gorevler': { ad: 'Norm Kadro görevi', satir: () => S.norm.gorevler, dolu: (g) => ['ad', 'yontem', 'olcut'].some((k) => !E.blank(g[k])),
    kutu: { ad: ['görev adı', 'uyari', 'görev norm kadroya girmiyor'], yontem: ['norm yöntemi', 'uyari', 'norm hesaplanmıyor'], olcut: ['norm ölçütü', 'uyari', '0 sayılıyor'], grup: ['grup', 'uyari', 'personel sınıfı bilinmiyor'], dagitim: ['dağıtım', 'uyari', 'maliyet kademelere bölünmüyor'], kalem: ['ücret kalemi', 'uyari', 'eğitim sayılıyor'], birim: ['birim maliyet (personelden)', 'istege'], kapatma: ['açığı kapatma yöntemi', 'istege'] } },
  ig: { ad: 'İşletme Giderleri', satir: () => S.ig, dolu: (r) => r.tip === 'veri',
    kutu: { dagitim: ['dağıtım anahtarı', 'motor'], kalem: ['ücret kalemi', 'motor'], degisken: ['öğrenciye göre değişen pay', 'uyari', 'sabit gider sayılıyor'], c: ['geçen yıl tutarı', 'istege'], d: ['geçen yıl Eylül–Kasım', 'istege'], e: ['bu yıl Eylül–Kasım', 'istege'], da: ['geçen yıl Ağustos', 'istege'], ea: ['bu yıl Ağustos', 'istege'], enf: ['kaleme özel enflasyon (genel oran)', 'istege'], karar: ['bütçe kararı (tahmin kullanılır)', 'istege'], kiraTip: ['kira türü', 'istege'] } },
  mizan: { ad: 'Mizan', satir: () => S.mizan, dolu: (m) => ['kod', 'ad', 'c', 'd', 'e'].some((k) => !E.blank(m[k])),
    kutu: { kod: ['hesap kodu', 'uyari', 'satır hesaba girmiyor'], c: ['geçen yıl tutarı', 'uyari', '0 sayılıyor'], d: ['geçen yıl Eylül–Kasım', 'istege'], e: ['bu yıl Eylül–Kasım', 'istege'], da: ['geçen yıl Ağustos', 'istege'], ea: ['bu yıl Ağustos', 'istege'], ad: ['hesap adı', 'istege'] } },
  'params.gorevDisi': { ad: 'Ders dışı görevler', satir: () => S.params.gorevDisi || [], dolu: (g) => GOREV_DISI_ALAN.some((k) => !E.blank(g[k])),
    kutu: { ad: ['görev adı', 'istege'], katsayi: ['1 saat kaç ek ders ücreti', 'uyari', '1 sayılıyor'] } },
  dagilim: { ad: 'Aylık Dağılım', satir: () => S.dagilim || [], dolu: (m) => ['kod', 'kdv'].some((k) => !E.blank(m[k])) || (m.a || []).some((x) => !E.blank(x)), kutu: { kod: ['hesap kodu', 'uyari', 'satır hesaba girmiyor'], kdv: ['alış KDV oranı (varsayılan)', 'istege'], ad: ['hesap adı', 'istege'], ...Object.fromEntries(Array.from({ length: 12 }, (_, i) => ['a.' + i, ['ay payı', 'istege']])) } },
};
// Personel'deki görev saati kutuları tanımlı göreve göre çoğalır (kutu adı: gorevSaat.<kimlik>)
{ const k0 = SATIR_KUTU.personel.kutu;
  Object.defineProperty(SATIR_KUTU.personel, 'kutu', { get: () => (S.params.gorevDisi || []).reduce((a, g) => Object.assign(a, { ['gorevSaat.' + g.id]: ['ders dışı görev saati', 'istege'] }), Object.assign({}, k0)) }); }
const ILAN_AD = ['eğitim', 'etüt', 'takviye ders', 'yemek', 'kitap-kırtasiye'];
function eksikGiris() {
  const L = [], bos = (p) => E.blank(gp(S, p)), P = S.params, kisa = (a, n) => a.slice(0, n).join(', ') + (a.length > n ? ` (+${a.length - n})` : '');
  const ekle = (sinif, ad, yol, ek) => { const m = Object.assign({ sinif, ad, yol, doldur: (s, k) => yol.forEach((p) => sp(s, p, ornekDeger(p, k))) }, ek); L.push(m); return m; };
  const etkili = (yol) => karOynar((s) => yol.forEach((p) => sp(s, p, ornekDeger(p))));
  const istege = {}, topla = (grup, ad, p) => { const g = istege[grup] = istege[grup] || {}; (g[ad] = g[ad] || []).push(p); };
  // 1) hesabın temeli
  if (!(R.ogrToplam > 0)) ekle('kapi', 'öğrenci sayısı', ['ogr.1.yeni.0'], { go: 'ogrenci' });
  if (!S.personel.some((p) => !E.blank(p.ad))) ekle('kapi', 'personel', ['personel.0.ad'], { go: 'personel', doldur: (s, k) => { s.personel[0] = Object.assign({}, s.personel[0], { ad: 'x', tur: 'Kadrolu', sinif: 'Eğitim personeli', mevcutNet: 50000 * (k || 1) }); } });
  if (!R.ig.rows.some((r) => r.tip === 'veri' && r.J > 0)) { const i = S.ig.findIndex((r) => r.tip === 'veri'); ekle('kapi', 'işletme gideri', [`ig.${i}.karar`], { go: 'ig', doldur: (s, k) => { if (i >= 0) s.ig[i].karar = 1e6 * (k || 1); } }); }
  const ucretYok = !S.ucret.ilan.concat(S.ucret.karar).some((r) => (r || []).some((x) => E.N(x) > 0));
  if (ucretYok) ekle('kapi', 'ücret', S.ucret.ilan.map((_, i) => `ucret.ilan.${i}.0`), { go: 'fiyat' });
  // 2) varsayımlar
  varsayimKutulari().forEach((v) => {
    let b = v.yol.filter((p) => (v.art ? !(E.N(gp(S, p)) > 0) : bos(p))); if (!b.length) return;
    if (v.yol.length > 1 && !v.art) { const sf = b.filter((p) => gp(DEFAULTS, p) === 0); sf.forEach((p) => topla('Varsayımlar', `${v.ad} (olağan değeri 0)`, p)); b = b.filter((p) => sf.indexOf(p) < 0); if (!b.length) return; }      // olağan değeri 0 olan katsayı
    const f = (s) => b.forEach((p) => sp(s, p, ornekDeger(p))), kul = v.kul ? v.kul() : (karOynar(f) || (v.hedef && hedefOynar(f)));
    const x = kul ? v : v.yoksa; if (x) ekle(x.sinif, x.ad, b, x.ilanDisi ? { go: 'fiyat', ilanDisi: 1 } : { go: 'varsayim' });
  });
  // 3) geçen yıl ücretleri. Kutu, bütçe yılında onu kullanan sınıf için sorulur: ara sınıfın MEB tavanı bir alt sınıfın, giriş sınıfınınki (Ücret Esaslı ile
  // tek pakette takviye, her türde yemek) kendi geçen yıl ücretinden bulunur; kullanan sınıfın 3.3 Karar'ı yazılıysa ya da öğrencisi yoksa sorulmaz.
  const I = S.ucret.ilan, K = S.ucret.karar, M = R.motor, tur = P.fiyatKurali, okulda = ILAN_AD.map((_, j) => I.some((u) => E.N((u || [])[j]) > 0));
  const satirBos_ = (u) => (u || []).every((x) => E.blank(x));
  const kullanan = (i, j) => [i, i + 1].filter((t) => { const o = M[t]; return o && o.D > 0 && E.blank((K[t] || [])[j]) && t === (j === 3 || (j === 2 && tur !== 'kademe') || t === 0 || o.C === 1 ? i : i + 1); });
  if (!ucretYok) I.forEach((u, i) => {
    if (!M[i]) return;
    const yeniSinif = E.N(u[0]) === 0 && !E.blank(u[0]) && !u.some((x) => E.N(x) > 0);      // eğitim kutusuna 0 yazılmış, öbürleri de yok: sınıf bu yıl açılıyor
    if (yeniSinif && kullanan(i, 0).length) { if (tur !== 'kademe') ekle('uyari', `geçen yıl eğitim ücreti – ${M[i].A} (0 yazılmış: yeni açılan sınıf sayılıyor, MEB tavanı yok)`, [`ucret.ilan.${i}.0`], { go: 'fiyat' }); }
    else if (bos(`ucret.ilan.${i}.0`) && !kullanan(i, 0).length && okulda[0] && etkili([`ucret.ilan.${i}.0`])) ekle('uyari', `geçen yıl eğitim ücreti – ${M[i].A} (sınıf mezun sayısına katılmıyor)`, [`ucret.ilan.${i}.0`], { go: 'fiyat' });
    const tekil = [];      // tek başına kârı değiştirmeyen boş kutular
    ILAN_AD.forEach((ad, j) => {
      const p = `ucret.ilan.${i}.${j}`;
      if (j === 0 ? E.N(u[0]) > 0 || yeniSinif : !bos(p) || !okulda[j]) return;
      let t = kullanan(i, j);
      if (j === 1) t = t.filter((x) => E.blank(S.ogr[x].etutAlan) || E.N(S.ogr[x].etutAlan) > 0);
      if (j === 2) t = t.filter((x) => M[x].F > 0);
      if (!t.length) { if (j === 2) topla('Fiyatlar', 'geçen yıl takviye ders ücreti (takviye alan öğrencisi olmayan sınıf)', p); return; }
      const et = etkili([p]), isim = `geçen yıl ${ad} ücreti – ${M[i].A}`, baska = t.filter((x) => x !== i).map((x) => M[x].A), e = { go: 'fiyat', t };
      if (!et && tur === 'kademe') { ekle('uyari', `${isim} (kâr değişmez)`, [p], Object.assign(e, { yalnizFiyat: 1 })); return; }
      if (!et && j !== 1) tekil.push([isim, ekle('uyari', `${isim} (kâr değişmez; ${ad} fiyatı MEB tavanı olmadan bulunuyor)`, [p], e)]);
      else if (!et) ekle('uyari', `${isim} (kâr değişmez; ${ad} fiyatı MEB tavanı olmadan bulunuyor)`, [p], e);
      else if (j === 1 && !t.some((x) => E.N(S.ogr[x].etutAlan) > 0)) { const m = ekle('uyari', `${isim} (geçen yıl etüt yok sayılıyor)`, [p], e); if (satirBos_(u)) tekil.push([isim, m]); }
      else ekle('kapi', isim + (baska.length && t.length === baska.length ? ` (${baska.join(', ')} tavanı için)` : ''), [p], e);
    });
    // birlikte boşken kârı değiştiriyorlarsa (ör. satırın bütünü boş) hepsi eksik sayılır
    if (tekil.length > 1 && etkili([].concat(...tekil.map(([, m]) => m.yol)))) tekil.forEach(([isim, m]) => { m.sinif = 'kapi'; m.ad = isim; });
  });
  ILAN_AD.forEach((ad, j) => {      // hiçbir sınıfta yazılı olmayan ücret: hizmet geçen yıl yok sayılır (kapı kapanmaz, söylenir)
    if (!j || okulda[j] || ucretYok) return;
    const b = I.map((u, i) => i).filter((i) => M[i] && bos(`ucret.ilan.${i}.${j}`) && kullanan(i, j).length), yol = b.map((i) => `ucret.ilan.${i}.${j}`);
    if (b.length && etkili(yol)) ekle('uyari', `geçen yıl ${ad} ücreti – ${b.length > 5 ? 'bütün sınıflar' : b.map((i) => M[i].A).join(', ')} (geçen yıl bu hizmet yok sayılıyor)`, yol, { go: 'fiyat' });
  });
  K.forEach((u, i) => (u || []).forEach((x, j) => { if (E.blank(x)) topla('Fiyatlar', 'bu yılın kararı (hesaplanan fiyat kullanılır)', `ucret.karar.${i}.${j}`); }));
  (S.ucret.kitapUyg || []).forEach((x, i) => { if (E.blank(x)) topla('Fiyatlar', 'kitap-kırtasiye uygulama fiyatı (orandan bulunur)', `ucret.kitapUyg.${i}`); });
  // 4) öğrenci tablosu: sütunu başka sınıflarda dolu, bu sınıfta boş kutu (boş 0 sayılır, etüt alanda sınıfın tamamı); yeni kaydı hiç yazılmamış sınıf
  const O = S.ogr, sira = O.map((_, i) => i).filter((i) => R.og[i] && R.og[i].R > 0), satirBos = (a) => (a || []).every((x) => E.blank(x)), yeniYok = (r) => satirBos(r.yeni), yenYok = (r) => satirBos(r.yen) && !(E.N(r.mevcut) > 0);
  const bak = (yol, ad, kabul, atla) => {
    const b = sira.filter((i) => bos(`ogr.${i}.${yol}`) && !(atla && atla(O[i], i))), dolu = O.some((r, i) => E.N(gp(S, `ogr.${i}.${yol}`)) > 0);
    if (!b.length) return;
    if (dolu) ekle('uyari', `${ad} – ${b.slice(0, 5).map((i) => O[i].ad).join(', ')}${b.length > 5 ? ` (+${b.length - 5})` : ''} (${kabul})`, b.map((i) => `ogr.${i}.${yol}`), { go: 'ogrenci', tablo: 1 });
    else b.forEach((i) => topla('Öğrenci', `${ad} (${kabul})`, `ogr.${i}.${yol}`));
  };
  [['yen', 'kayıt yenileme', yenYok], ['yeni', 'yeni kayıt', yeniYok]].forEach(([k, ad, atla]) => P.donem.forEach((_, d) => bak(`${k}.${d}`, `${d + 1}. dönem ${ad}`, '0', atla)));
  [['kardes', 'kardeş indirimli'], ['burslu', 'burslu'], ['personelCocuk', 'personel çocuğu'], ['idariCocuk', 'idari personel çocuğu'], ['pesin', 'peşin ödeyen'], ['muaf', 'ücretsiz öğrenci']].forEach(([k, ad]) => bak(k, ad, '0'));
  O.forEach((r, i) => {      // takviye 8. sınıfta verilir; öbür sınıfların boş kutusu isteğe bağlıdır
    if (!sira.includes(i) || !bos(`ogr.${i}.takviyeAlan`)) return;
    if (i === O.length - 1 && okulda[2]) ekle('uyari', `takviye ders alan – ${r.ad} (0)`, [`ogr.${i}.takviyeAlan`], { go: 'ogrenci', tablo: 1 }); else topla('Öğrenci', 'takviye ders alan (0)', `ogr.${i}.takviyeAlan`);
  });
  bak('etutAlan', 'etüt alan', 'sınıfın tamamı', (r, i) => !(M[i].E > 0));
  if (P.cinsiyetAyri) bak('kiz', 'kız öğrenci', 'sınıf ayrılmıyor', (r, i) => !((R.cins && R.cins.kizBos) || []).includes(i));
  // mezun sayısı tahmini “tek ve kesintisiz” kademe dizisine göredir; arada açık olmayan sınıf varsa kutu istenir (hesap değişmez – V.1.2)
  if (P.ogrTabanKurali === 'toplam' && E.blank(P.mezunOgr) && sira.filter((i) => i + 1 < O.length && !sira.includes(i + 1)).length + (sira.includes(O.length - 1) ? 1 : 0) > 1) ekle('uyari', `bu yıl mezun olacak öğrenci (arada açılmayan sınıf var; ${fmt(R.ig.top.ogr.mezunOneri, 'int')} sayılıyor, tahmindir)`, ['params.mezunOgr'], { go: 'ogrenci' });
  const yenBos = sira.filter((i) => satirBos(O[i].yen) && E.N(O[i].mevcut) > 0);      // mevcudu yazılı, yenilemesi hiçbir sınıfta yazılmamış
  if (yenBos.length && !O.some((r) => (r.yen || []).some((x) => E.N(x) > 0))) ekle('uyari', `kayıt yenileme sayısı – ${yenBos.length > 5 ? 'bütün sınıflar' : yenBos.map((i) => O[i].ad).join(', ')} (0 sayılıyor)`, [].concat(...yenBos.map((i) => P.donem.map((_, d) => `ogr.${i}.yen.${d}`))), { go: 'ogrenci', tablo: 1 });
  const yk = sira.filter((i) => yeniYok(O[i]));
  if (yk.length) ekle('not', yk.map((i) => `${O[i].ad}: yeni kayıt sayısı girilmedi, yeni kayıt geliri 0 sayıldı.`).join(' '), [].concat(...yk.map((i) => P.donem.map((_, d) => `ogr.${i}.yeni.${d}`))), { go: 'ogrenci' });
  sira.forEach((i) => { if (yenYok(O[i])) P.donem.forEach((_, d) => topla('Öğrenci', 'kayıt yenileme (bu yıl mevcudu olmayan sınıf)', `ogr.${i}.yen.${d}`)); });
  const os = O.map((_, i) => i).filter((i) => M[i] && !sira.includes(i) && [].concat(O[i].yen, O[i].yeni).some((x) => E.blank(x)) && [].concat(I[i] || [], K[i] || []).some((x) => E.N(x) > 0));
  if (os.length && sira.length) ekle('not', os.map((i) => `${O[i].ad}: öğrenci sayısı girilmedi, sınıf yok sayıldı.`).join(' '), [].concat(...os.map((i) => ['yen', 'yeni'].flatMap((k) => P.donem.map((_, d) => `ogr.${i}.${k}.${d}`)).concat(i === O.length - 1 && okulda[2] && bos(`ogr.${i}.takviyeAlan`) ? [`ogr.${i}.takviyeAlan`] : []))), { go: 'ogrenci' });
  O.forEach((r, i) => ['mevcut', 'sube', 'bursOran', 'kiz', 'kizSube'].concat(sira.includes(i) ? [] : ['kardes', 'burslu', 'personelCocuk', 'idariCocuk', 'pesin', 'muaf', 'takviyeAlan', 'etutAlan']).forEach((k) => { if (bos(`ogr.${i}.${k}`)) topla('Öğrenci', k === 'mevcut' ? 'bu yılın mevcudu' : k === 'sube' || k === 'kizSube' ? 'şube sayısı' : k === 'bursOran' ? 'burs oranı' : 'öğrencisiz ya da kapalı sınıfın kutuları', `ogr.${i}.${k}`); }));
  // 5) tablo satırları
  Object.keys(SATIR_KUTU).forEach((d) => {
    const T = SATIR_KUTU[d], b = {}; let kullanilan = null;
    T.satir().forEach((r, i) => {
      if (!r || !T.dolu(r)) return;
      Object.keys(T.kutu).forEach((k) => { if (d === 'personel' && k === 'mevcutNet' && r.tur === 'Ders Saat Ücretli' && E.blank(r.mevcutNet)) { topla(T.ad, 'net maaş (ders saat ücretlide yazılmaz)', `personel.${i}.mevcutNet`); return; } if (d === 'personel' && k === 'ucretliSaat' && E.blank(r.ucretliSaat) && (r.tur !== 'Ders Saat Ücretli' || E.blank(r.ad))) { topla(T.ad, 'ders saati net ücreti (kadroluda yazılmaz)', `personel.${i}.ucretliSaat`); return; } if (!E.blank(k.indexOf('.') < 0 ? r[k] : (r[k.split('.')[0]] || [])[Number(k.split('.')[1])])) return; (b[k] = b[k] || []).push(i); });
    });
    Object.keys(b).forEach((k) => {
      const [ad, sinif, kabul] = T.kutu[k], yol = b[k].map((i) => `${d}.${i}.${k}`);
      if (sinif === 'istege') { yol.forEach((p) => topla(T.ad, ad, p)); return; }
      ekle(sinif, `${T.ad} – ${ad}: ${kisa(b[k].map((i) => { const r = T.satir()[i]; return [r.kod, r.ad].filter((x) => !E.blank(x)).join(' ') || `${i + 1}. satır`; }), 4)}${kabul ? ` (${kabul})` : ''}`, yol, { go: yolEkran(yol[0]) });
    });
  });
  (S.norm.plan.secim || []).forEach((x, i) => { if (i >= 5 && E.blank(x)) ekle(R.og[i] && R.og[i].R > 0 ? 'uyari' : 'motor', `Norm Kadro – ders programı: ${(O[i] || {}).ad} (seçmeli ders saatleri norma girmiyor)`, [`norm.plan.secim.${i}`], { go: 'norm' }); });
  // satırın kendi kontrolü olan öbür kutular: şube sayısı, burs oranı, zam ayı, POS'un yarım kalan kutusu
  const motorda = (p, ad, grup, istegeAd, go) => { const l = (istege[grup] || {})[istegeAd]; if (l) { l.splice(l.indexOf(p), 1); if (!l.length) delete istege[grup][istegeAd]; if (!Object.keys(istege[grup]).length) delete istege[grup]; } ekle('motor', ad, [p], { go }); };
  sira.forEach((i) => { if (bos(`ogr.${i}.sube`)) motorda(`ogr.${i}.sube`, `şube sayısı – ${O[i].ad}`, 'Öğrenci', 'şube sayısı', 'ogrenci'); if (E.N(O[i].burslu) > 0 && bos(`ogr.${i}.bursOran`)) motorda(`ogr.${i}.bursOran`, `burs oranı – ${O[i].ad}`, 'Öğrenci', 'burs oranı', 'ogrenci'); });
  P.sinif.forEach((x, i) => { if (E.blank(x.zamAyi) && !E.blank(x.ad)) ekle('motor', `zam ayı – ${x.ad}`, [`params.sinif.${i}.zamAyi`], { go: 'varsayim' }); });
  [['posPay', 'posOran', 'kartla ödenen pay', 0.3], ['posOran', 'posPay', 'POS komisyon oranı', 0.02]].forEach(([k, o, ad, v]) => { if (bos('params.' + k) && E.N(P[o]) > 0) ekle('motor', ad, ['params.' + k], { go: 'varsayim', doldur: (s) => sp(s, 'params.' + k, v) }); });
  // norm kadro: saati ve şubesi olan dersin öğretmeni seçilmemiş
  const okBos = [], okMesru = [];
  S.norm.cizelge.concat([S.norm.native]).forEach((c, n) => {
    const kok = c === S.norm.native ? 'norm.native' : `norm.cizelge.${n}`, sa = (c === S.norm.native ? (yasEtkinMi() ? R.plan.native : c.saat) : (R.norm.cizelge[n] || {}).saat) || [], var_ = (a, z) => sa.slice(a, z).some((x) => E.N(x) > 0);
    [['okutan1', 0, 1], ['okutan2', 1, 5], ['okutan3', 5, 9]].forEach(([k, a, z]) => { if (E.blank(c[k])) (var_(a, z) && !(c !== S.norm.native && ekKutusu(c, n, k.slice(-1))) ? okBos : okMesru).push(`${kok}.${k}`); });
    if (E.blank(c.okutan3E)) okMesru.push(`${kok}.okutan3E`);
  });
  if (okBos.length) ekle('uyari', `Norm Kadro – saati olan ${okBos.length} derste öğretmen seçilmemiş (norma girmiyor)`, okBos, { go: 'norm' });
  okMesru.forEach((p) => topla('Norm Kadro', 'saati olmayan ders / erkek şube öğretmeni', p));
  yedekSaat().forEach((x) => x.yol.forEach((p) => topla('Norm Kadro', 'yedek ders satırının boş saati (ders o sınıfta yok sayılır)', p)));
  // 6) isteğe bağlı varsayım kutuları (7: beklenen kutular bunların arasından ayrılır)
  const sayildi = new Set([].concat(...L.map((x) => x.yol))), gez = (o, p) => { if (o && typeof o === 'object') { Object.keys(o).forEach((k) => gez(o[k], p ? p + '.' + k : k)); return; } if (!E.blank(o) || sayildi.has('params.' + p)) return; const r = ISTEGE_PARAM.find(([x]) => x.test(p)); if (r) topla('Varsayımlar', r[1], 'params.' + p); };
  gez(P, '');
  beklenenKutular(istege).forEach((b) => {
    const e = etkiHesap((s) => b.kutu.forEach(([p, v]) => sp(s, p, v)));
    if (!(Math.abs(e.kar) > 1000 || fiyatFark(R, e.r).some((a) => a.some((k) => FIYAT_SON.includes(k))))) return;
    const yol = b.kutu.map(([p]) => p); yol.forEach((p) => { const g = istege[b.grup], l = g[b.ad]; l.splice(l.indexOf(p), 1); if (!l.length) delete g[b.ad]; if (!Object.keys(g).length) delete istege[b.grup]; });
    ekle('uyari', `${b.grup} – ${b.yaz}${b.kim ? ': ' + kisa(b.kim, 4) : ''} (boş; yoksa 0 yazın)`, yol, { go: yolEkran(yol[0]), doldur: (s) => b.kutu.forEach(([p, v]) => sp(s, p, v)) });
  });
  const al = (s) => L.filter((x) => x.sinif === s);
  return { kapi: al('kapi'), uyari: al('uyari'), not: al('not'), motor: al('motor'), istege };
}
// İsteğe bağlı kutulardan, bu çalışmada dolu olması BEKLENENLER (V.1.2): programın olağan değeri olan varsayım, aynı görevdeki kişilerin çoğunda dolu olan
// ya da ders saatiyle sayılan kadrolu öğretmende boş kalan saat, yarım kalmış satır. Karşılığı bu değerle denenir; sonucu 1.000 TL'den çok değiştiriyorsa uyarıdır.
// Başka hiçbir yerde karşılığı olmayan boş kutu (karar, elle yeni net, kullanılmayan gelir satırı …) isteğe bağlı kalır.
function beklenenKutular(istege) {
  const c = {}, P = S.params, ortanca = (a) => { const x = a.slice().sort((m, n) => m - n); return x[Math.floor(x.length / 2)]; }, yer = {};
  Object.keys(istege).forEach((g) => Object.keys(istege[g]).forEach((ad) => istege[g][ad].forEach((p) => { yer[p] = [g, ad]; })));
  const koy = (p, v, kim, yaz) => { if (!yer[p] || !(Math.abs(E.N(v)) > 0)) return; const [grup, ad] = yer[p], k = grup + '|' + ad + '|' + (yaz || ''), b = c[k] = c[k] || { grup, ad, yaz: yaz || ad.replace(/ \(.*\)$/, ''), kutu: [], kim: kim === undefined ? null : [] }; b.kutu.push([p, v]); if (b.kim) b.kim.push(kim); };
  Object.keys(yer).forEach((p) => { if (/^params\./.test(p) && typeof gp(DEFAULTS, p) === 'number') koy(p, gp(DEFAULTS, p)); });
  const ay = (P.ayrilisOran || []).filter((x) => !E.blank(x)).map(E.N); if (ay.length) P.ayrilisOran.forEach((x, i) => { if (E.blank(x)) koy(`params.ayrilisOran.${i}`, ortanca(ay), ['Anaokulu', 'İlkokul', 'Ortaokul'][i]); });
  const tkVar = R.motor.some((o) => o.D > 0 && o.F > 0);
  // saat kutuları: karşılık önce aynı görev ve türdekilerin, yoksa aynı personel sınıfındakilerin sıfırdan büyük yazılmış ortancası, o da yoksa örnek
  // değer; karşılık bulunamaması sessizlik gerekçesi değildir. Takviye saati, takviye alan öğrenci de yazılı takviye saati de yoksa sorulmaz
  const SAAT_ORNEK = { maasaDahil: (p) => (p.tur === 'Ders Saat Ücretli' ? 10 : E.N((S.ui || {}).maasaDahilVars) || 20), ekDers: () => 4, takviyeSaat: () => 2 };
  const saatKarsilik = (l, k, p0) => {
    const orta = (a) => { const x = a.map((p) => p[k]).filter((v) => typeof v === 'number' && v > 0); return x.length ? ortanca(x) : 0; }, egitim = /^Eğitim/.test(String(p0.sinif || ''));
    const g = orta(l.map((i) => S.personel[i])); if (g || !egitim) return g;
    const s = orta(S.personel.filter((p) => !E.blank(p.ad) && p.sinif === p0.sinif && (k !== 'maasaDahil' || p.tur === p0.tur))); return s || (k === 'takviyeSaat' && !tkVar ? 0 : SAAT_ORNEK[k](p0));
  };
  const gr = {}; S.personel.forEach((p, i) => { if (!E.blank(p.ad)) { const k = p.gorev + '|' + p.tur; (gr[k] = gr[k] || []).push(i); } });
  Object.values(gr).forEach((l) => {
    const p0 = S.personel[l[0]];
    ['maasaDahil', 'ekDers', 'nobet', 'takviyeSaat', 'calismaOran', 'ucretliSaat', 'digerEk', 'kira'].forEach((k) => {
      const dolu = l.filter((i) => typeof S.personel[i][k] === 'number'), bos = l.filter((i) => E.blank(S.personel[i][k])); if (!bos.length) return;
      const v = SAAT_ORNEK[k] ? saatKarsilik(l, k, p0) : dolu.length && dolu.length >= bos.length ? ortanca(dolu.map((i) => S.personel[i][k])) : 0;
      bos.forEach((i) => koy(`personel.${i}.${k}`, v, S.personel[i].ad));
    });
  });
  // takviye alan öğrenci: 8. sınıf dışında bir sınıfta yazılıysa ya da sınıfın geçen yıl takviye ücreti varsa boş kutu sorulur
  const tk = S.ogr.slice(0, -1).map((r) => E.N(r.takviyeAlan)).filter((x) => x > 0);
  S.ogr.slice(0, -1).forEach((r, i) => { if (E.blank(r.takviyeAlan) && (R.og[i] || {}).R > 0 && tk.length) koy(`ogr.${i}.takviyeAlan`, ortanca(tk), r.ad); });
  // yedek ders satırı (plan tablosundan gelmeyen): dersi ve öğretmeni yazılı, o öğretmenin sınıflarında hiç saat yok
  yedekSaat().forEach(({ i, ad, yol, hic }) => { if (hic) yol.forEach((p) => koy(p, 2, ad, 'ders saati')); });
  // elle birim maliyet: hesaplama kuralı seçilmemiş kayıtlı çalışmada boş kutu 0 sayılır
  S.norm.gorevler.forEach((g, i) => { const n = R.norm.rows[i]; if (!E.blank(g.ad) && E.blank(g.birim) && n && n.W === 0 && (n.M > 0 || n.N > 0)) koy(`norm.gorevler.${i}.birim`, 500000, g.ad); });
  (P.digerGelir || []).forEach((r, i) => [['adet', 'fiyat', 'adet'], ['fiyat', 'adet', 'birim fiyat'], ['gAdet', 'gFiyat', 'geçen yıl adedi'], ['gFiyat', 'gAdet', 'geçen yıl birim fiyatı']].forEach(([k, o, ad]) => { if (E.blank(r[k]) && E.N(r[o]) > 0) koy(`params.digerGelir.${i}.${k}`, Math.max(1, 2000 / E.N(r[o])), r.ad || `${i + 1}. satır`, 'diğer gelir ' + ad); }));
  [['ig', S.ig], ['mizan', S.mizan]].forEach(([d, T]) => T.forEach((r, i) => {
    if (!r || (d === 'ig' && r.tip !== 'veri')) return; const ad = [r.kod, r.ad].filter((x) => !E.blank(x)).join(' ');
    if (E.blank(r.d) && E.N(r.e) > 0) koy(`${d}.${i}.d`, r.e, ad); if (E.blank(r.e) && E.N(r.d) > 0) koy(`${d}.${i}.e`, r.d, ad); if (E.blank(r.c) && E.N(r.d) > 0 && E.N(r.e) > 0) koy(`${d}.${i}.c`, 4 * E.N(r.d), ad);
  }));
  return Object.values(c);
}
// Kullanıcının eklediği (yedek) ders satırlarında, seçilmiş öğretmenin sınıflarındaki boş saat kutuları. hic: o sınıfların hiçbirinde saat yok
function yedekSaat() {
  const L = [], pl = PLAN_LIB_DATA.courses.length;
  S.norm.cizelge.forEach((c, i) => { if (i < pl || E.blank(c.ders)) return;
    [['okutan1', 0, 1], ['okutan2', 1, 5], ['okutan3', 5, 9]].forEach(([k, a, z]) => {
      if (E.blank(c[k]) && !ekKutusu(c, i, k.slice(-1))) return; const s = [...Array(z - a).keys()].map((x) => a + x).filter((j) => (R.og[j] || {}).R > 0), b = s.filter((j) => E.blank((c.saat || [])[j]));
      if (b.length) L.push({ i, ad: c.ders, yol: b.map((j) => `norm.cizelge.${i}.saat.${j}`), hic: b.length === s.length });
    }); });
  return L;
}
const eksikAd = (l) => l.map((x) => x.ad);
const kisisiz = (m) => (/^Personel –/.test(m.ad) ? `${m.ad.split(':')[0]} (${m.yol.length} kişi)` : m.ad);      // veliye giden sayfada ve dosyada personel adı yazılmaz
// 0 yazılmış KDV, SGK, vergi, ek ders varsayımı: hesap 0 ile yapılır, sorulur
const sifirVarsayim = () => varsayimKutulari().filter((v) => { if (!v.sf) return false; const z = v.yol.filter((p) => !E.blank(gp(S, p)) && E.N(gp(S, p)) === 0); return z.length && (v.kul ? v.kul() : karOynar((s) => z.forEach((p) => sp(s, p, ornekDeger(p))))); }).map((v) => v.ad);
// Sonuç sayfalarında ve yazdırmada görünen bilgi notu
const eksikNotHtml = () => ((R.eksik || {}).not || []).map((x) => `<div class="msg i eksikNot">${esc(x.ad)} <a class="lnk noprint" data-go="${x.go}">${esc(TITLES[x.go] || x.go)} ▸</a></div>`).join('');
const istegeHtml = () => { const o = (R.eksik || {}).istege || {}, g = Object.keys(o); return g.length ? `<details class="ayr" id="istegeBos"><summary>Boş bırakılan isteğe bağlı kutular nasıl sayıldı</summary><p class="sub">Bu kutular boşken 0, “yok” ya da parantezde yazan karşılıkla hesaplanır. Sayı, boş kutu sayısıdır.</p><ul>${g.map((x) => `<li><b>${esc(x)}:</b> ${Object.keys(o[x]).map((a) => `${esc(a)} – ${o[x][a].length}`).join('; ')}</li>`).join('')}</ul></details>` : ''; };
// Hesaplanamayan ücret: kapıyı kapatan boş, sınır dışı ya da okunamayan kutu doldurulsaydı değişecek olan ücret ve ondan türeyen tutar ekranda,
// yazdırmada ve dosyada “—” görünür; değişmeyecek olan (ör. kararı yazılı ücret) kalır.
const FIYAT_ALAN = ['L', 'N', 'O', 'Q', 'R', 'V', 'X', 'Y', 'AC', 'AD', 'AG', 'AK', 'AL', 'AO', 'AS', 'AT', 'AW', 'AWu', 'AX', 'AZ', 'BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH', 'paket', 'paketYemek', 'paketAO', 'tavanKalan', 'gelecekEtki'];
const FIYAT_SON = ['R', 'Y', 'AG', 'AO', 'AW', 'AWu', 'AX'], TABLO_ALAN = ['gerekli', 'uygulanan', 'artis', 'etut', 'takviye', 'yemek', 'kitap', 'paket', 'paketArtis'];
const planDisi = (p) => /^ui\.|^params\.sen(Delta|Dusuk|Yuksek)$/.test(p);      // hızlı deneme ve öğrenci olasılığı kutuları planın verisi değildir
function bozukKutular() {      // sınır dışı ve okunamayan kutular, eksik giriş gibi (değer sınıra çekilir / örnek değer konur)
  const uiYok = (p) => !planDisi(p), ad = (p, n) => `${TITLES[yolEkran(p)] || yolEkran(p)} sayfasında ${n} değer`;
  const cek = (p) => { const k = SINIR[p], v = gp(S, p); let x = Math.max(k.min !== undefined ? Number(k.min) : 0, v); if (k.max !== undefined) x = Math.min(Number(k.max), x); return k.t === 'int' ? Math.ceil(x) : x; };
  return R.sinirDisi.filter(uiYok).map((p) => ({ ad: ad(p, 'sınır dışı ya da kesirli'), yol: [p], doldur: (s) => sp(s, p, cek(p)) })).concat(R.okunamayan.filter(uiYok).map((p) => ({ ad: ad(p, 'okunamayan'), yol: [p], doldur: (s, k) => sp(s, p, ornekDeger(p, k)) })));
}
// a'da olup b'de farklı olan ücret alanları: { i: [alan…] }
const fiyatFark = (a, b) => a.motor.map((o, i) => FIYAT_ALAN.filter((k) => typeof o[k] === 'number' && !(Math.abs(o[k] - E.N(b.motor[i][k])) < 0.5 && (Math.abs(o[k]) > 1.5 || Math.abs(o[k] - E.N(b.motor[i][k])) < 1e-7))));
function fiyatGizle() {
  R.fiyatEksik = []; R.fiyatEksikSon = [];      // Son: veliye giden ücretin kendisi hesaplanamıyor; öbürü yalnız tavan / gerekli ücret gibi ara sütunlar da olabilir
  const hesap = (l, k) => { const s = clone(S); l.forEach((m) => m.doldur(s, k)); return E.compute(s); }, son = (f) => f.some((a) => a.some((k) => FIYAT_SON.includes(k)));
  // uyarıyla geçen boş kutu ücreti değiştiriyorsa ücret sayfalarında ve dosyalarda da yazar; yalnız okununca hesaplanır (her tuşta değil)
  const U = R.eksik.uyari.concat(R.eksik.not, R.eksik.motor).filter((m) => !/0 yazılmış/.test(m.ad)), ham = { motor: R.motor.map((o) => Object.assign({}, o)) }; let not = U.length ? null : [], hepsi = false;
  const anlik = U.length ? JSON.stringify(S) : '';      // not, okunduğu andaki değil bu hesabın çalışmasıyla bulunur
  const etkili = (l) => { const n = Math.max(1, ...l.map((m) => Math.max(1, ...m.yol.map((p) => (secenek(p) || [0]).length)))); for (let v = 0; v < n; v++) { const s = clone(S); l.forEach((m) => { const sc = m.yol.some((p) => secenek(p)); if (!sc) m.doldur(s); else m.yol.forEach((p) => { const o = secenek(p); sp(s, p, o ? o[v % o.length] : ornekDeger(p)); }); }); if (son(fiyatFark(ham, E.compute(s)))) return true; } return false; };
  Object.defineProperty(R, 'fiyatNot', { enumerable: true, configurable: true, set: (v) => { not = v; }, get: () => {
    if (hepsi) return [];
    if (not) return not;
    // boş kutu uyarısı varsa her zaman yazar: silinen değerin ücreti değiştirip değiştirmediği bilinemez (V.1.2). Yalnız bilgi notları (yeni kaydı
    // yazılmamış sınıf vb.) ücreti değiştiriyorsa yazılır; ilan fiyatına girmeyen kitap uygulama oranı veliye giden listeyi değiştirmez
    const D = U.filter((m) => !m.ilanDisi && R.eksik.not.indexOf(m) < 0), U1 = U.filter((m) => R.eksik.not.indexOf(m) >= 0);
    let b = [];
    if (U1.length) { const simdi = S; S = JSON.parse(anlik); try { if (etkili(U1)) { b = U1.length === 1 || U1.length > 12 ? U1 : U1.filter((m) => etkili([m])); if (!b.length) b = U1; } } finally { S = simdi; } }
    return (not = [...new Set(D.concat(b).map(kisisiz))]);
  } });
  const kp = R.eksik.kapi.concat(bozukKutular()); if (!kp.length) return;
  const temel = kp.filter((m) => m.ad === 'öğrenci sayısı' || m.ad === 'ücret');      // bunlar yokken hiçbir ücret hesaplanamaz: deneme hesabı gerekmez
  if (temel.length) {
    (R.tavanKontrol || []).forEach((x) => { x.uygulanan = NaN; if (typeof x.artis === 'number') x.artis = NaN; x.donem = x.donem.map((v) => (v === '' ? '' : '—')); });      // tablo burada da “—”
    hepsi = true; R.fiyatEksik = eksikAd(temel); R.fiyatEksikSon = R.fiyatEksik.slice();
    const nan = (o, a) => a.forEach((x) => { if (typeof o[x] === 'number') o[x] = NaN; });
    R.motor.forEach((o, i) => { nan(o, FIYAT_ALAN); if (R.ozet.tablo[i]) nan(R.ozet.tablo[i], TABLO_ALAN); });
    nan(R.motorTop, ['BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH']); nan(R.ozet.tabloTop, TABLO_ALAN);
    if (S.params.fiyatKurali === 'paket') paketGizle(() => true);
    return;
  }
  const tam = hesap(kp, 1), tek = kp.length > 1 && kp.length <= 8 ? kp.map((m) => fiyatFark(hesap(kp.filter((x) => x !== m), 1), tam)) : [];
  const farklar = [fiyatFark(R, tam), fiyatFark(R, hesap(kp, 1.3))].concat(tek), nan = (o, a) => a.forEach((x) => { if (typeof o[x] === 'number') o[x] = NaN; });
  const alan = R.motor.map((_, i) => [...new Set([].concat(...farklar.map((f) => f[i])))]), kapali = alan.map((a) => a.some((k) => FIYAT_SON.includes(k)));
  if (!alan.some((a) => a.length)) return;
  const ad = tek.length ? kp.filter((m, i) => tek[i].some((a) => a.length)) : kp; R.fiyatEksik = [...new Set(eksikAd(ad.length ? ad : kp))];
  if (kapali.some(Boolean)) { const s = tek.length ? kp.filter((m, i) => son(tek[i])) : kp; R.fiyatEksikSon = [...new Set(eksikAd(s.length ? s : kp))]; }
  if (S.params.fiyatKurali === 'paket') { const g = new Set(R.motor.filter((_, i) => kapali[i]).map((o) => o.paketGrup)); R.motor.forEach((o, i) => { if (o.D > 0 && g.has(o.paketGrup)) kapali[i] = true; }); }
  const TB = { gerekli: 'Q', uygulanan: 'R', etut: 'Y', takviye: 'AG', yemek: 'AO', kitap: 'AW', paket: 'AX' };
  R.motor.forEach((o, i) => {
    nan(o, kapali[i] ? FIYAT_ALAN : alan[i]); const t = R.ozet.tablo[i]; if (!t) return;
    if (kapali[i]) nan(t, TABLO_ALAN); else TABLO_ALAN.forEach((k) => { if (TB[k] && alan[i].includes(TB[k])) nan(t, [k]); else if (typeof t[k] === 'number' && Math.abs(t[k] - E.N(tam.ozet.tablo[i][k])) > 1e-7) nan(t, [k]); });
  });
  if (alan.some((a, i) => R.motor[i].D > 0 && a.length)) nan(R.motorTop, ['BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH']);
  if (kapali.some(Boolean)) nan(R.ozet.tabloTop, TABLO_ALAN); else TABLO_ALAN.forEach((k) => { if (R.ozet.tablo.some((t) => Number.isNaN(t[k]))) nan(R.ozet.tabloTop, [k]); });
  if (R.motor.every((o, i) => kapali[i] || !(o.D > 0))) hepsi = true;      // hiçbir ücret gösterilmiyorsa kabul notu da yazılmaz
  (R.tavanKontrol || []).forEach((x, j) => { if (kapali[j + 1]) { x.uygulanan = NaN; if (typeof x.artis === 'number') x.artis = NaN; x.donem = x.donem.map((v) => (v === '' ? '' : '—')); } });
  if (S.params.fiyatKurali === 'paket') paketGizle((g) => R.motor.some((o, i) => kapali[i] && o.paketGrup === g.id));
}
// Bir sınıfın bu yılki fiyatının ve artışının dayanağı var mı (V.1.2) – bütün tablolar, listeler ve iki CSV buradan geçer:
//  fiyat : öğrencisi olmayan sınıfta maliyetten bulunan fiyat (Maliyet ve Tek paket türü) dayanaksızdır; kararı yazılı sınıfta ve fiyatı MEB
//          tavanından gelen Ücret Esaslı türde dayanağı vardır (tavanı da yoksa – K = 0, geçen yıl ücreti yazılmamış – fiyat maliyetten gelir: yoktur)
//  gecen : geçen yılki kutusu boş (0 yazılmamış) ve bu yıl tutarı olan kalemler [eğitim, etüt, takviye, yemek, kitap]; bunlara dayanan artış yazılmaz
function satirDayanagi(i) {
  const o = R.motor[i], kr = (S.ucret.karar[i] || [])[0], il = S.ucret.ilan[i] || [], tut = [o.R, o.E > 0 ? o.Y : 0, 0, o.AO, o.AW];
  const fiyat = o.D > 0 || E.N(kr) > 0 || (S.params.fiyatKurali === 'mebbis' && o.K > 0 && o.R > 0) || Number.isNaN(o.R);
  return { fiyat, gecen: tut.map((v, j) => E.blank(il[j]) && (v > 0 || Number.isNaN(v))) };
}
// Fiyatlar ve Özet'teki toplam (eğitim + etüt + yemek) ile geçen yıla göre artışı
const uclu = (o, i) => { const t = o.R + o.Y + o.AO, d = satirDayanagi(i).gecen, g = d[0] || d[1] || d[3] ? NaN : o.J + o.T + o.AI; return { t, g, artis: g !== g ? NaN : g > 0 && t > 0 ? t / g - 1 : t !== t ? NaN : '' }; };
// Gizlenen tutarların kendisi: yıl devri, plan dosyası ve deneme hesapları bunu okur (gizleme yalnız gösterimdir)
const hamMotor = (r = R) => r.hamMotor || r.motor, hamR = (r = R) => (r.hamMotor ? Object.create(r, { motor: { value: r.hamMotor } }) : r);
// Uygulanan ücreti olmayan satırda tavan karşılaştırması, ücreti gizlenen sınıf varken gelir ve indirim toplamı yazılmaz (V.1.2)
function dayanaksizGizle() {
  const nan = (o, a) => a.forEach((x) => { if (o && typeof o[x] === 'number') o[x] = NaN; }), dz = (a) => (a || []).forEach((_, i) => { a[i] = NaN; });
  // satır bazında: bütçe yılında öğrencisi ya da geçen yıl ücreti olmayan sınıfın satırı “—”
  (R.tavanKontrol || []).forEach((x, j) => { if (!(x.uygulanan > 0) || !(x.gecen > 0) || !(R.motor[j + 1].D > 0)) { x.uygulanan = NaN; x.artis = NaN; x.donem = x.donem.map(() => '—'); } });
  const ham = R.motor.map((o) => Object.assign({}, o)), T = R.ozet.tablo, tt = R.ozet.tabloTop; let gizli = false;
  R.motor.forEach((o, i) => {
    const d = satirDayanagi(i);
    if (T[i] && Number.isNaN(o.R)) T[i].durum = '';          // ücreti gizli satırda “Tavandan” da yazmaz
    if (!d.fiyat) { gizli = o.ucretYok = true; nan(o, FIYAT_ALAN); ['P', 'W', 'AE', 'AM', 'AU'].forEach((k) => { if (typeof o[k] === 'string') o[k] = ''; }); if (T[i]) { nan(T[i], TABLO_ALAN); T[i].durum = ''; } return; }
    if (d.gecen[0] || d.gecen[1] || d.gecen[3] || d.gecen[4]) { nan(o, ['AY', 'AZ']); nan(T[i], ['paketArtis']); if (o.D > 0) nan(tt, ['paketArtis']); }
    if (d.gecen[0] && o.D > 0) nan(tt, ['artis', 'gecenYil']);
  });
  if (gizli) {
    R.hamMotor = ham;
    ((R.paket || {}).gruplar || []).forEach((g) => { const u = R.motor.filter((o) => o.paketGrup === g.id); if (u.length && u.every((o) => o.ucretYok)) { g.hamPaket = g.paket; nan(g, ['paket', 'altSinir', 'otomatik', 'ortak', 'ustTutar', 'yemekMin', 'yemekMax']); } });
    if (R.kademe) KADEME.forEach((k, j) => { const u = R.motor.filter((o) => o.B === k); if (u.length && u.every((o) => o.ucretYok)) R.kademe.ortUygulanan[j] = NaN; });
  }
  if (!R.fiyatEksikSon.length) return;
  nan(R.ozet, ['brut', 'indirim', 'kdv', 'netOgr', 'topGelir']);
  if (R.indirimDokum) nan(R.indirimDokum, Object.keys(R.indirimDokum).filter((k) => !/Ogr$/.test(k)));
  (R.kalemKar || []).forEach((k) => nan(k, ['gelir']));
  if (R.kademe) { dz(R.kademe.ortUygulanan); nan(R.kademe, ['ortUygulananE']); R.kademe.satir.forEach((s) => { dz(s.uygulanan); dz(s.fark); }); }
  nan(R.ozet.gosterge, ['personelGelir', 'efektifIndirim', 'marj', 'marjMaliyet']);
  [R.senaryo, R.senaryo.plan, R.senaryo.fark].concat(R.senaryo.uc || []).forEach((x) => nan(x, ['net', 'katki']));
}
function paketGizle(kapaliMi) {
  const nan = (o, a) => a.forEach((x) => { if (typeof o[x] === 'number') o[x] = NaN; });
  R.paket.gruplar.forEach((g) => { if (!kapaliMi(g)) return; nan(g, ['paket', 'altSinir', 'otomatik', 'ortak', 'ustTutar', 'gelir', 'yemekMin', 'yemekMax', 'gelecekEtki']); g.ortakKademe.forEach((x) => nan(x, ['ortak'])); g.uyari = ['Hesaplanamıyor: ' + R.fiyatEksik.join(', ') + '.']; });
}
// Veliye giden liste (son = true): kutu adları yalnız okulun ekranında; yazdırmada ve CSV'de tek cümle (V.1.2)
const VELI_KESIN_DEGIL = 'Ücretler kesin değildir; okul hesabını tamamlamamıştır.';
const veliEksikMi = () => R.fiyatEksikSon.length > 0 || (R.fiyatNot || []).length > 0;
const fiyatEksikHtml = (son) => (son && veliEksikMi() ? `<p class="c yalnizYazdir veliNot"><b>${VELI_KESIN_DEGIL}</b></p>` : '') + ((son ? R.fiyatEksikSon : R.fiyatEksik).length ? `<div class="msg e fiyatEksik${son ? ' noprint' : ''}"><b>Hesaplanamayan ücretler “—” ile gösteriliyor.</b> Boş kutu: ${esc((son ? R.fiyatEksikSon : R.fiyatEksik).join(', '))}. Doldurulunca hesaplanır; geçen yıl verilmeyen hizmete ve bu yıl ilk kez açılan sınıfın beş kutusuna 0 yazın.</div>` : '')
  + ((R.fiyatNot || []).length ? `<div class="msg i fiyatNot${son ? ' noprint' : ''}"><b>Boş kutu var; ücretler parantezdeki kabulle hesaplandı:</b> ${esc(R.fiyatNot.join(', '))}.</div>` : '');
// Ocak zammı iki kez: “mevcut net” bütçe yılının Ocak zammından ÖNCEKİ (Aralık) maaştır. İki belirti: (1) net, yeni asgari ücretin
// kendisi (en çok %2 üstü); (2) net beyannameden geliyor ve beyanname bütçe yılının Ocak'ı ya da sonrası. Hesap değişmez, yalnız uyarı.
const beyanOcakSonrasi = (ay) => !!ay && String(ay).slice(0, 7) >= `${yilSay(0)}-01`;
function ocakZamliNet(p, o) {
  if (!E.blank(p.netOnay) && E.N(p.netOnay) === E.N(o.R)) return false;      // satırda “Doğru” denmiş; net değişirse yeniden sorulur
  if (!o.active || o.zamAyi !== 'Ocak' || p.tur !== 'Kadrolu' || !E.blank(p.yeniNetOverride)) return false;
  const a0 = E.N(S.params.asgOcak0), a1 = E.N(S.params.asgOcak1), net = E.N(o.R);
  if (a1 > a0 && a0 > 0 && net >= a1 - 2 && net <= a1 * 1.02) return true;
  return E.blank(p.mevcutNet) && !!o.netOneri && !!p.belge && beyanOcakSonrasi(p.belge.ay);
}
const adsizSatir = (p) => E.blank(p.ad) && (!E.blank(p.gorev) || E.N(p.mevcutNet) > 0 || E.N(p.ucretliSaat) > 0);
function satirUyarisi(o, t, sev) { o.uyari = t + (o.uyari || ''); o.sev = o.sev === 'hata' || sev === 'hata' ? 'hata' : 'uyari'; }
const adListesi = (a) => (a.length ? ': ' + a.slice(0, 6).join(', ') + (a.length > 6 ? ' …' : '') : '');
// adı boş satırların norm açığına etkisi: sayılsalardı açık ne kadar az olurdu
function adsizEtki() {
  const r = etkiHesap((s) => { s.params.adsizKurali = null; }).r, f = (k) => R.norm.top[k] - r.norm.top[k], kisi = f('N'), saat = f('M');
  const p = [kisi > 0.005 ? `${fmt(kisi, 'd2').replace(/,00$/, '')} kişi` : '', saat > 0.005 ? `${fmt(saat, 'd2').replace(/,00$/, '')} ders saati` : ''].filter(Boolean);
  return p.length ? `açık ${p.join(' ve ')} arttı (norm açığı ${farkYaz(R.ozet.normAcik - r.ozet.normAcik)}, vergi öncesi kâr ${farkYaz(R.ozet.vok - r.ozet.vok)})` : 'açık değişmedi';
}
function yeniKontroller(add) {
  let adsiz = 0, ocak = 0;
  const asg = R.pers.filter((o) => /asgari ücretin(in)? altında/.test(o.uyari || '')).length;
  S.personel.forEach((p, i) => {
    const o = R.pers[i]; if (!o) return;
    if (adsizSatir(p)) { adsiz++; satirUyarisi(o, '⛔ Ad yazılmadı – satır maliyete girmiyor, norm kadroda mevcut sayılmıyor. ', 'hata'); }
    else if (ocakZamliNet(p, o)) { ocak++; o.netSor = true; satirUyarisi(o, `⚠ Mevcut net maaş Ocak ${yilSay(0)} zammından ÖNCEKİ (Aralık) maaş olmalı; zamlı maaş yazılırsa zam iki kez hesaplanır. `, 'uyari'); }
  });
  add('HATA: adı boş ama görevi ya da maaşı dolu personel satırı – maliyete girmiyor' + (adsiz ? `, norm kadroda mevcut sayılmadı; ${adsizEtki()}` : ', norm kadroda mevcut sayılmaz') + '. Ad yazın (ör. “Hizmetli 1”)', adsiz);
  add(`Mevcut net maaşı Ocak ${yilSay(0)} zammını içeriyor görünen personel – Aralık maaşını yazın; zamlı maaş yazılırsa zam iki kez hesaplanır (Aralık maaşıysa satırında “Doğru” deyin)`, ocak);
  yasKontrol(add);
  add('Net maaşı asgari ücretin altında kalan personel (Personel satırlarında ayrıntısı yazar)', asg);
  const asgY = R.derived.asgYillik, brm = (f) => S.norm.gorevler.map((g, i) => (!E.blank(g.ad) && asgY > 0 && f(g, R.norm.rows[i]) ? g.ad : null)).filter(Boolean);
  const kucuk = brm((g, r) => (g.yontem === 'Ders saati' ? r.M > 0 && g.kapatma !== 'Ek ders' && !(r.W > 0) : r.N > 0 && r.W < asgY / 12));
  const bir = brm((g, r) => g.yontem !== 'Ders saati' && r.N > 0 && r.W >= asgY / 12 && r.W < asgY - 0.5);
  add('Norm kadro açığında birim maliyet boş ya da kişi-yıl maliyeti olamayacak kadar küçük' + adListesi(kucuk), kucuk.length);
  add(`Norm kadro açığında birim maliyeti asgari ücretlinin yıllık maliyetinin (${fmt(R.derived.asgYillik, 'int')} TL) altında olan görev` + adListesi(bir), bir.length);
  const sin = (f) => S.ogr.map((r, i) => (f(r, i) ? r.ad : null)).filter(Boolean);
  const burs = sin((r) => E.N(r.burslu) > 0 && !(E.N(r.bursOran) > 0)), tas = sin((r, i) => R.motor[i] && R.motor[i].indirimTasma);
  add('Burslu öğrencisi olup burs oranı boş ya da 0 olan sınıf – burs indirimi hesaplanmıyor' + adListesi(burs), burs.length);
  add('Kardeş, burs ve personel çocuğu indirimlerinin toplamı %100’ü aşan sınıf – ' + (S.params.indirimKurali === 'sinirla' ? 'geliri 0 alındı' : 'geliri eksi indirimle (0’ın altında) hesaplandı') + adListesi(tas), tas.length);
  const dg = (S.params.digerGelir || []).filter((d, i) => { const x = (R.derived.digerGelir || [])[i]; return E.N(d.fiyat) > 0 && !(x && E.N(x.adet) !== 0); }).map((d) => d.ad || 'adsız satır');
  add('Diğer gelirlerde birim fiyatı yazılı, adedi boş satır – gelir 0 sayılıyor' + adListesi(dg), dg.length);
  const Pm = S.params;
  add('POS payı ya da komisyon oranından yalnız biri yazılı – POS gideri hesaplanmıyor', (E.N(Pm.posPay) > 0) !== (E.N(Pm.posOran) > 0) ? 1 : 0);
  add('Çalışma oranı 0 yazılmış personel – maaşı gidere girmiyor', S.personel.filter((p) => !E.blank(p.ad) && !E.blank(p.calismaOran) && E.N(p.calismaOran) === 0).length);
  add('Eylül öncesi tahsilat 1 Eylül nakdine ekleniyor, nakit mevcudu da yazılı – aynı para iki kez sayılmış olabilir (Nakit Akışı)', Pm.nakitOncesi === 'ekle' && R.nakit.onceki.toplam > 0.5 && E.N(Pm.nakitBaslangic) > 0 && !(E.N(S.ui.nakitCiftOnay) === E.N(Pm.nakitBaslangic)) ? 1 : 0);
}
function girisKontrolleri() {
  const oz = R.ozet; if (!oz || !oz.kontrol) return;
  const add = (ad, v) => { oz.kontrol.push({ ad, v, ok: v < 1 }); if (v >= 1) oz.uyariSayisi++; };
  R.sinirDisi = Object.keys(SINIR).filter((p) => sinirDisi(p, SINIR[p]));
  R.okunamayan = Object.keys((S.ui && S.ui.okunamadi) || {}).filter((p) => okunamadi(p) !== null);
  R.eksik = eksikGiris(); R.zorunluEksik = eksikAd(R.eksik.kapi); R.ucDeger = ucDegerler(); R.kucukOran = kucukOranlar(); R.donemUyari = donemUyarilari(); R.hedef = hedefHesap();
  if (R.senaryo.katki > 0) R.senaryo.hedefOgr = hedefOgrSay(R, R.hedef.tutar);
  // hedef kontrolü ekrandaki tek hedef farkını yazar; Ücret Esaslı türde fiyat hedeften gelmez, bu yüzden bilgidir (uyarı sayılmaz)
  const hk = oz.kontrol.find((k) => /^Hedef kâra göre açık/.test(k.ad));
  if (hk) { const ok0 = hk.ok; hk.v = Math.min(0, Math.round(R.hedef.fark)) || 0; hk.ok = R.hedef.bilgi || Math.abs(hk.v) < 1; hk.bilgi = R.hedef.bilgi && Math.abs(hk.v) >= 1; if (R.hedef.bilgi) hk.ad = 'Hedef kâra göre açık, TL (bilgi: Ücret Esaslı çalışmada fiyat hedef kârdan belirlenmez)'; if (ok0 && !hk.ok) oz.uyariSayisi++; else if (!ok0 && hk.ok) oz.uyariSayisi--; }
  R.gecersiz = gecersizBul();
  const pl = (l) => l.filter((p) => !planDisi(p)), dn = R.sinirDisi.length + R.okunamayan.length - pl(R.sinirDisi).length - pl(R.okunamayan).length;
  add('HATA: sınır dışı, eksi ya da kesirli değer yazılmış kutu (kırmızı) – düzeltilmeden kâr / zarar gösterilmez', pl(R.sinirDisi).length);
  add('HATA: okunamayan değer yazılmış kutu (kırmızı) – düzeltilmeden kâr / zarar gösterilmez', pl(R.okunamayan).length);
  if (dn) add('Hızlı deneme ya da öğrenci olasılığı kutusunda sınır dışı ya da okunamayan değer (kırmızı) – denemeyi etkiler, planın kârı değişmez', dn);
  const sifir = sifirVarsayim(); if (sifir.length) add('KDV, SGK, vergi ya da ek ders varsayımı 0 yazılmış – hesap 0 ile yapılıyor, doğru mu?' + adListesi(sifir), sifir.length);
  const ob = eksikAd(R.eksik.uyari.filter((x) => x.tablo)), bs = eksikAd(R.eksik.uyari.filter((x) => !x.tablo));
  if (ob.length) add('Öğrenci tablosunda başka sınıflarda yazılı, bu sınıflarda boş kalan sayı – parantezdeki gibi sayılıyor: ' + ob.join('; ') + '. Öğrenci yoksa 0 yazın', ob.length);
  if (bs.length) add('Boş bırakılmış kutu – hesap parantezdeki kabulle yapılıyor: ' + bs.join(', ') + '. İndirim, yuvarlama ya da hizmet yoksa 0 yazın; ötekilerin değerini girin', bs.length);
  const is_ = R.eksik.istege, say = [].concat(...Object.keys(is_).map((g) => Object.keys(is_[g]).map((a) => is_[g][a].length))).reduce((a, b) => a + b, 0);
  if (say) oz.kontrol.push({ ad: 'İsteğe bağlı boş kutular 0, “yok” ya da kendi karşılığıyla sayıldı (listesi tablonun altında)', v: say, ok: true, bilgi: true, istege: true });
  add('Yazım hatası olabilecek ücret / maaş / gider – benzerinden ya da kendi dayanağından çok uzak', R.ucDeger.length);
  add('Oran kutusuna %1’in altında değer yazılmış (%27 için 27 yazılır; 0,27 değil)', R.kucukOran.length);
  add('Kayıt dönemi tarihleri boş, ters ya da bütçe yılına uymuyor' + (R.donemUyari.length ? ': ' + R.donemUyari.join('; ') : '') + ' – taksit ayları ve 1 Eylül nakdi bundan bulunur', R.donemUyari.length);
  yeniKontroller(add); fiyatGizle(); dayanaksizGizle();
}
// Başlangıç oranını kullanan indirim kalemleri (bütün sınıflarda özel oranı olan kalem kullanmaz)
const basOranKalem = () => IND_KALEM.filter((x) => !indHepsiOzel(x[0]));
// İndirimler hâlâ programın başlangıç oranlarında ve “gözden geçirildi” denmemiş mi (V.1.2)
function indirimOnaysiz() {
  if (!basOranKalem().length) return false;      // başlangıç oranını kullanan sınıf kalmadı (V.1.2)
  if (S.ui && E.N(S.ui.indirimOnay) === 1) return false;
  const a = S.params, b = DEFAULTS.params, esit = (x, y) => Math.abs(E.N(x) - E.N(y)) < 1e-9;
  if (!a.donem.every((d, i) => b.donem[i] && esit(d.indirim, b.donem[i].indirim))) return false;
  return ['sadakat', 'kardesIndirim', 'personelIndirim', 'idariIndirim', 'finansalOran'].every((k) => esit(a[k], b[k])) && a.donem.some((d) => E.N(d.indirim) > 0);
}
// Kutunun bulunduğu ekran (Kontroller'deki “göster” bağlantısı)
const YOL_EKRAN = [[/^ogr\.|^basit\.|^params\.(mezunOgr|cinsiyetAyri)$/, 'ogrenci'], [/^params\.(alim|omur|plan|kalanKira|amort)\d/, 'ig'], [/^params\.kademeFark\./, 'ucret'],
  [/^params\.kitapUygulamaOran$/, 'fiyat'], [/^params\.(senDelta|sube(Kap|Birles))/, 'senaryo'], [/^params\.sen(Dusuk|Yuksek)$/, 'ozet'], [/^personel\.|^params\.gorevDisi/, 'personel'], [/^params\.(atolye|kulupGrup)/, 'norm'], [/^ucret\.(ilan|karar|kitapUyg|indSinif)/, 'fiyat'], [/^ucret\.|^params\.paket/, 'ucret'], [/^norm\./, 'norm'], [/^ig\./, 'ig'], [/^mizan\./, 'mizan'], [/^dagilim\./, 'dagilim'], [/./, 'varsayim']];
const yolEkran = (p) => YOL_EKRAN.find(([r]) => r.test(p))[1];
function girisKontrolHtml() {
  const u = R.ucDeger || [], s = R.sinirDisi || [], k = R.kucukOran || [], d = R.donemUyari || [], o = R.okunamayan || []; if (!u.length && !s.length && !k.length && !d.length && !o.length) return '';
  return `<div class="msg e" id="girisKontrol">${u.length ? `<b>Yazım hatası olabilir mi?</b> <span class="sub0">${u.some((x) => /ortanca/.test(x.medAd)) ? 'Ortanca, benzer değerler küçükten büyüğe dizilince ortada kalandır; ondan üç kattan uzak olan burada sorulur.' : ''}</span><ul style="margin:6px 0">${u.slice(0, 12).map((x) => `<li>${esc(x.ad)}: <b>${F(x.v, 'int')} TL</b> (${esc(x.medAd)}: ${F(x.med, 'int')} TL) <a class="lnk" data-go="${x.go}">Düzelt ▸</a> <button class="btn" data-act="uc-onay" data-yol="${x.path}">Doğru</button></li>`).join('')}${u.length > 12 ? `<li>… ve ${u.length - 12} değer daha</li>` : ''}</ul>` : ''}
${k.length ? `<b>Oran yazımı:</b><ul style="margin:6px 0">${k.map((x) => `<li>${esc(x.ad)}: <b>%${NF2.format(x.v * 100)}</b> yazılı – %${NF2.format(x.oneri * 100)} mi demek istediniz? <button class="btn" data-act="oran-duzelt" data-yol="${x.path}">%${NF2.format(x.oneri * 100)} yap</button> <a class="lnk" data-go="${x.go}">Düzelt ▸</a> <button class="btn" data-act="uc-onay" data-yol="${x.path}">Doğru</button></li>`).join('')}</ul>` : ''}
${d.length ? `<p style="margin:6px 0"><b>Kayıt dönemi tarihleri:</b> ${esc(d.join('; '))}. <a class="lnk" data-go="varsayim">Varsayımlar ▸</a></p>` : ''}
${o.length ? `<p style="margin:6px 0"><b>Okunamayan değer:</b> ${Array.from(new Set(o.map(yolEkran))).map((v) => `<a class="lnk" data-go="${v}">${esc(TITLES[v] || v)} (${o.filter((p) => yolEkran(p) === v).length} kutu) ▸</a>`).join(' · ')}</p>` : ''}
${s.length ? `<b>Sınır dışı değer:</b> ${Array.from(new Set(s.map(yolEkran))).map((v) => `<a class="lnk" data-go="${v}">${esc(TITLES[v] || v)} (${s.filter((p) => yolEkran(p) === v).length} kutu) ▸</a>`).join(' · ')} – kırmızı kutunun üzerine gelince neden yazar.` : ''}</div>`;
}
function touch() { recalc(); DIRTY = {}; updateAll(); saveSoon(); }

// ---------------------------------------------------------------- giriş hücreleri
function dispIn(v, t) {
  if (v === null || v === undefined || v === '') return '';
  if (t === 'text' || t === 'date') return String(v);
  if (typeof v !== 'number') return String(v);
  if (t === 'pct') return String(fix(v * 100, 6)).replace('.', ',');
  return String(fix(v, 8)).replace('.', ',');
}
function dispBlur(v, t) {
  if (v === null || v === undefined || v === '') return '';
  if (t === 'text' || t === 'date' || typeof v !== 'number') return dispIn(v, t);
  if (t === 'pct') return dispIn(v, t);
  if (t === 'yil') return String(Math.round(v));          // yıl: binlik ayırıcı yok (2027, 2.027 değil)
  if (t === 'tl') return tutarYazi(v);                    // tutar hücresi (mizan, aylık dağılım): her büyüklükte iki kuruş hanesi
  return Math.abs(v) >= 1000 ? tutarYazi(v) : dispIn(v, t);
}
function parseNum(str, pct) {
  let s = String(str).trim().replace(/\s/g, '').replace(/^−/, '-').replace(/%/g, '').replace(/^(-?)(?:₺|TL|TRY)/i, '$1').replace(/(?:₺|TL|TRY)$/i, '');      // “280.000 TL”, “₺190.000”
  if (s === '') return str === null || String(str).trim() === '' ? null : undefined;
  if (/,.*[.,]/.test(s)) return undefined;                                        // “12,345.67”: virgülden sonra nokta / ikinci virgül okunmaz
  if ((s.match(/\./g) || []).length > 1 && !/^-?\d{1,3}(\.\d{3})+(,\d*)?$/.test(s)) return undefined;      // “15.09.2026” tutar değildir
  if (s.indexOf(',') >= 0) s = s.replace(/\./g, '').replace(',', '.');
  else if ((s.match(/\./g) || []).length > 1) s = s.replace(/\./g, '');
  else if (/^-?\d{1,3}\.\d{3}$/.test(s)) s = s.replace('.', '');
  const n = Number(s);
  if (!isFinite(n)) return undefined;
  return pct ? fix(n / 100, 10) : n;
}
// Okunamayan hücre (V.1.1.7): yazılan / yapıştırılan metin sayıya çevrilemezse hesap önceki değerle sürer; metin S.ui.okunamadi'da durur ve
// hücre, sayfa yenilense de o metinle kırmızı görünür. Hücrenin değeri başka yoldan değişince (ya da satır başka kişinin olunca) not düşer.
const okKisi = (path) => { const m = /^personel\.(\d+)\./.exec(path); return m && S.personel[+m[1]] ? S.personel[+m[1]].id : null; };
const okDeger = (path) => { const v = /^turk\.y?\d$/.test(path) ? ingTurkDeger(path.slice(5)) : gp(S, path); return v === undefined ? null : v; };
function okunamadi(path) {
  const d = S.ui && S.ui.okunamadi, r = d && d[path]; if (!r) return null;
  if (r.e !== okDeger(path) || (r.k || null) !== okKisi(path)) { delete d[path]; return null; }
  return r.m;
}
function okunamadiYaz(path, metin) {
  if (!path || !S.ui) return;
  if (metin === null) { if (S.ui.okunamadi) delete S.ui.okunamadi[path]; return; }
  (S.ui.okunamadi = S.ui.okunamadi || {})[path] = { m: String(metin).slice(0, 60), e: okDeger(path), k: okKisi(path) };
}
const OK_BASLIK = (m) => `“${m}” okunamadı; hesapta hücrenin önceki değeri kullanılıyor. Geçerli bir değer girin.`;
// Kutunun sınırı: değer aralığın dışındaysa neden (kutunun açıklaması), değilse ''
function sinirNeden(path, t, v, mn, mx) {
  if (typeof v !== 'number') return '';
  const y = (x) => (t === 'pct' ? '%' + Number(x) * 100 : x);
  if (t !== 'pct' && v < 0 && mn === undefined) return '0 veya daha büyük bir sayı girin';
  if (mx !== undefined && v > Number(mx)) return 'En çok ' + y(mx);
  if (mn !== undefined && v < Number(mn)) return 'En az ' + y(mn);
  return t === 'int' && /^((ogr\.\d+|norm\.yas\.sube)\.|params\.kulupGrup$)/.test(path) && Math.abs(v - Math.round(v)) > 1e-9 ? 'Tam sayı girin' : '';
}
function inp(path, t, o) {
  o = o || {};
  const v = gp(S, path), ok = okunamadi(path);
  const g = o.g !== undefined ? ` data-g="${esc(String(o.g))}" data-r="${esc(String(o.r))}" data-c="${esc(String(o.c))}"` : '';
  if (t === 'date') return `<input type="date" class="in" data-path="${path}" data-t="date"${g} value="${esc(v || '')}">`;
  const mm = (o.min !== undefined ? ` data-min="${esc(o.min)}"` : '') + (o.max !== undefined ? ` data-max="${esc(o.max)}"` : '');
  SINIR[path] = { min: o.min, max: o.max, t };
  const sn = ok === null && sinirDisi(path, SINIR[path]) ? sinirNeden(path, t, v, o.min, o.max) || 'Tam sayı girin' : '';      // kayıtta duran sınır dışı değer açılışta da kırmızıdır
  const ph = o.phf ? ` data-phf="${esc(o.phf)}"` : '';
  // belge: değer Okulist Analiz verisinden (fatura / beyanname) gelir; alan boşken yer tutucu olarak mavi görünür
  return `<input class="in${t === 'text' ? ' txt' : ''}${o.belge ? ' belge' : ''}${ok !== null || sn ? ` bad" title="${esc(sn || OK_BASLIK(ok))}` : ''}" data-path="${path}" data-t="${t}"${g}${mm}${ph} inputmode="${t === 'text' ? 'text' : 'decimal'}" autocomplete="off" value="${esc(ok !== null ? ok : dispBlur(v, t))}">`;
}
function sel(path, opts, o) {
  o = o || {};
  const v = gp(S, path), ok = okunamadi(path);
  const list = opts.map((x) => (Array.isArray(x) ? x : [x, x]));
  if (v !== null && v !== undefined && v !== '' && !list.some((a) => String(a[0]) === String(v))) list.push([v, v]);
  const g = o.g !== undefined ? ` data-g="${esc(String(o.g))}" data-r="${esc(String(o.r))}" data-c="${esc(String(o.c))}"` : '';
  return `<select class="in${ok !== null ? ` bad" title="${esc(OK_BASLIK(ok))}` : ''}" data-path="${path}" data-t="${o.t || 'sel'}"${g}><option value=""></option>` + list.map((a) => `<option value="${esc(a[0])}"${String(a[0]) === String(v) ? ' selected' : ''}>${esc(a[1])}</option>`).join('') + '</select>';
}
const outc = (p, f, cls) => `<span class="o${cls ? ' ' + cls : ''}" data-p="${p}" data-f="${f || 'int'}"></span>`;
function applyValue(el) {
  const path = el.dataset.path, t = el.dataset.t; let v;
  if (el.tagName === 'SELECT' && el.classList.contains('bad')) { el.classList.remove('bad'); el.title = ''; }
  if (t === 'text' || t === 'sel') v = el.value === '' ? null : el.value;
  else if (t === 'date') v = el.value || null;
  else if (t === 'sel-n') v = el.value === '' ? null : Number(el.value);
  else {
    const p = parseNum(el.value, t === 'pct');
    if (p === undefined) { okunamadiYaz(path, el.value); el.classList.add('bad'); el.title = OK_BASLIK(el.value); return null; }
    v = p;
    const mn = el.dataset.min, mx = el.dataset.max;
    const msg = sinirNeden(path, t, v, mn, mx);
    el.classList.toggle('bad', !!msg); el.title = msg;
  }
  el.classList.remove('bad-p'); okunamadiYaz(path, null);
  const pm = /^personel\.(\d+)\.ad$/.exec(path);   // beyannameden eklenen kişinin adı silinirse belge bağı da kalkar
  const adBostu = !!pm && !!S.personel[+pm[1]] && E.blank(S.personel[+pm[1]].ad);
  const ek = el.tagName === 'SELECT' && /^norm\.cizelge\.(\d+)\.okutan([123])$/.exec(path);
  if (ek) {      // “ek ders” seçimi öğretmeni silmez; ek dersten “Önceki öğretmen” satırına dönülünce o öğretmen geri gelir
    const c = S.norm.cizelge[+ek[1]], onceki = ekKutusu(c, +ek[1], ek[2]);
    if (v === EK_SECIM) { c['ek' + ek[2]] = 1; return path; }
    delete c['ek' + ek[2]]; if (onceki && v === null) return path;
  }
  const gorevAd = /^norm\.gorevler\.\d+\.ad$/.test(path) ? gp(S, path) : undefined;
  sp(S, path, v);
  if (gorevAd !== undefined) gorevIsareti(gp(S, path.slice(0, -3)), gorevAd);
  // kimlik kişinindir (İK eşleştirmesi): adı silinen satır ve boş satıra ilk yazılan ad (elle / yapıştırma) yeni, benzersiz kimlik alır
  if (pm && v === null && S.personel[+pm[1]]) { delete S.personel[+pm[1]].belge; S.personel[+pm[1]].id = persYeniId(); }
  else if (pm && adBostu && v !== null && S.personel[+pm[1]]) S.personel[+pm[1]].id = persYeniId();
  if (pm) el.classList.toggle('belge', !!(S.personel[+pm[1]] && S.personel[+pm[1]].belge && S.personel[+pm[1]].belge.ad === v));
  return path;
}
let GT = null, OT = null;
function hooks(path) {
  if (/^norm\.cizelge\.\d+\.(okutan[123]|ders)$/.test(path)) { clearTimeout(OT); OT = setTimeout(okutanDoldur, 0); }
  if (/^norm\.gorevler\.\d+\.ad$/.test(path)) gorevIsareti(gp(S, path.slice(0, -3)));
  if (/^norm\.gorevler\.\d+\.(ad|grup)$/.test(path)) { clearTimeout(GT); GT = setTimeout(fillAllGorev, 450); }
  if (path === 'norm.plan.secim.5') {           // 5. sınıfta başka program seçilince o programın saatleri gelir (eski değişiklikler silinir)
    S.norm.plan.duz[5] = {}; S.norm.plan.ozel[5] = {};
    $$('input[data-path^="norm.plan.ozel.5."]').forEach((el) => { el.value = ''; el.classList.remove('ortakFark'); });
    $$('input[data-path^="norm.plan.duz.5."]').forEach((el) => { el.value = ''; el.classList.remove('bad'); el.title = ''; });
  }
  if (/^basit\./.test(path) && S.ui.ogrMod === 'basit') applyBasit();
  const mg = path.match(/^personel\.(\d+)\.gorev$/); if (mg) gorevVarsayilan(Number(mg[1]));
  const m = path.match(/^personel\.(\d+)\.sinif$/);
  if (m) { const i = Number(m[1]); const row = S.personel[i]; const ok = gorevOpts(row.sinif).some((g) => g === row.gorev); if (row.gorev && !ok) { row.gorev = null; } fillGorev(i); }
}
document.addEventListener('input', (e) => {
  const el = e.target;
  if (!el.dataset || !el.dataset.path || el.tagName === 'SELECT') return;
  const p = applyValue(el); if (p) { hooks(p); syncDup(p, el); if (/^personel\.\d+\.ad$/.test(p) && persBuyut()) persYenidenCiz(); touch(); } else saveSoon();
});
// Personel listesi yazarken büyür (96 kişi yazılınca tablo 100 satırda kalıyordu – büyüme yalnız normalize'daydı): son dolu
// satırdan sonra en az PERSONEL_BOS_PAY boş satır; ek olarak `ek` kadar satır. Büyüdüyse true.
function persBuyut(ek) {
  let sonDolu = -1; S.personel.forEach((p, i) => { if (!E.blank(p.ad)) sonDolu = i; });
  const hedef = Math.max(PERSONEL_EN_AZ, sonDolu + 1 + PERSONEL_BOS_PAY, S.personel.length + (ek || 0));
  if (S.personel.length >= hedef) return false;
  while (S.personel.length < hedef) { const y = clone(DEFAULTS.personel[0]); y.id = persYeniId(); S.personel.push(y); }
  return true;
}
// personel tablosunu yeniden çizer; odak, imleç, kaydırma ve gelişmiş sütun seçimi korunur
function persYenidenCiz() {
  const v = $('#v-personel'); if (!v) return;
  const a = document.activeElement, yol = a && a.dataset ? a.dataset.path : null; let s0 = null, s1 = null;
  try { s0 = a.selectionStart; s1 = a.selectionEnd; } catch (x) { /* yok */ }
  const t0 = v.querySelector('#tblpers'), tw = t0 && t0.closest('.tw'), ust = tw ? tw.scrollTop : 0, sol = tw ? tw.scrollLeft : 0;
  const adv = !!($('#advp') && $('#advp').checked);
  v.innerHTML = viewPers(); fillAllGorev();
  if (adv && $('#advp')) { $('#advp').checked = true; const t = $('#tblpers'); if (t) t.classList.add('showadv'); }
  const t2 = v.querySelector('#tblpers'), tw2 = t2 && t2.closest('.tw'); if (tw2) { tw2.scrollTop = ust; tw2.scrollLeft = sol; }
  if (yol) { const el = v.querySelector(`[data-path="${yol}"]`); if (el) { el.focus(); try { if (s0 !== null) el.setSelectionRange(s0, s1); } catch (x) { /* yok */ } } }
  if (CUR === 'personel') updateView('personel');
}
document.addEventListener('change', (e) => {
  const el = e.target;
  if (!el.dataset || !el.dataset.path || el.tagName !== 'SELECT') return;
  const p = applyValue(el); if (p) { hooks(p); syncDup(p, el); touch(); }
});
document.addEventListener('change', (e) => { const el = e.target; if (el && el.dataset && el.dataset.atgorev !== undefined) { S.norm.gorevler[Number(el.dataset.atgorev)].atolye = el.checked ? 1 : 0; touch(); } });      // “Atölye / kulüp” kutusu elle
// MEB tavanı aşılamaz: 3.3 Karar'a tavandan yüksek yazılan eğitim / etüt / takviye / kitap fiyatı kutudan çıkınca
// tavana indirilir ve söylenir (hesap zaten tavanı kullanır – engine R.tavanKirpilan). Yalnız tek paket kipinde.
const KARAR_KALEM = ['eğitim', 'etüt', 'takviye', 'yemek', 'kitap-kırtasiye'];
function kararTavan(i, c) { const o = R.motor && R.motor[i]; return o ? [o.K, o.U, o.AB, 0, o.AR][c] || 0 : 0; }
document.addEventListener('change', (e) => {
  const el = e.target, m = el && el.dataset && el.dataset.path && el.dataset.path.match(/^ucret\.karar\.(\d+)\.(\d)$/);
  if (!m || S.params.fiyatKurali === 'kademe') return;
  const i = Number(m[1]), c = Number(m[2]), v = S.ucret.karar[i] && S.ucret.karar[i][c], tv = kararTavan(i, c);
  if (E.blank(v) || !(tv > 0) || E.N(v) <= tv) return;
  S.ucret.karar[i][c] = tv; el.value = dispBlur(tv, el.dataset.t); touch();
  alert(`${S.ogr[i].ad} ${KARAR_KALEM[c]} fiyatı MEB tavanını aşamaz: yazılan ${F(E.N(v), 'int')} TL, tavan ${F(tv, 'int')} TL. Fiyat tavana indirildi.`);
});
// Kitap uygulama fiyatı ilanı aşamaz: kutudan çıkınca ilana indirilir ve söylenir (hesap zaten ilanı kullanır)
document.addEventListener('change', (e) => {
  const el = e.target, m = el && el.dataset && el.dataset.path && el.dataset.path.match(/^ucret\.kitapUyg\.(\d+)$/);
  if (!m || S.params.fiyatKurali === 'kademe') return;
  const i = Number(m[1]), v = S.ucret.kitapUyg[i], o = R.motor && R.motor[i], il = o ? o.AW : 0;
  if (E.blank(v) || !(il > 0) || E.N(v) <= il) return;
  S.ucret.kitapUyg[i] = il; el.value = dispBlur(il, el.dataset.t); touch();
  alert(`${S.ogr[i].ad} kitap-kırtasiye uygulama fiyatı ilan fiyatını aşamaz: yazılan ${F(E.N(v), 'int')} TL, ilan ${F(il, 'int')} TL. Uygulama fiyatı ilana indirildi.`);
});
document.addEventListener('focusin', (e) => {
  const el = e.target;
  if (el.matches && el.matches('input.in[data-path]') && el.dataset.t !== 'text' && el.dataset.t !== 'date') { if (okunamadi(el.dataset.path) === null) el.value = dispIn(gp(S, el.dataset.path), el.dataset.t); setTimeout(() => { try { el.select(); } catch (x) { /* yok */ } }, 0); }
});
document.addEventListener('focusout', (e) => {
  const el = e.target;
  if (el.matches && el.matches('input.in[data-path]') && el.dataset.t !== 'text' && el.dataset.t !== 'date' && !el.classList.contains('bad')) el.value = dispBlur(gp(S, el.dataset.path), el.dataset.t);
});
function gridEl(g, r, c) { return document.querySelector(`[data-g="${g}"][data-r="${r}"][data-c="${c}"]`); }
document.addEventListener('keydown', (e) => {
  const el = e.target;
  if (!el.dataset || el.dataset.g === undefined) return;
  let dr = 0;
  if (e.key === 'Enter') dr = e.shiftKey ? -1 : 1; else if (e.key === 'ArrowDown' && el.tagName !== 'SELECT') dr = 1; else if (e.key === 'ArrowUp' && el.tagName !== 'SELECT') dr = -1;
  if (!dr) return;
  const n = gridEl(el.dataset.g, Number(el.dataset.r) + dr, el.dataset.c);
  if (n) { e.preventDefault(); n.focus(); }
});
const norm = (s) => String(s).toLocaleLowerCase('tr').trim();
function setCell(t, text) {
  if (t.disabled) return null;            // çalışma türünde kullanılmayan (kapalı) alana yapıştırılmaz
  if (t.dataset.turk !== undefined) { t.value = text; return ingTurkYaz(t); }   // İngilizce – Türk öğretmen (app_norm.js)
  if (t.tagName === 'SELECT') {
    const opt = Array.from(t.options).find((o) => norm(o.value) === norm(text) || norm(o.textContent) === norm(text));
    if (!opt && text !== '') { okunamadiYaz(t.dataset.path, text); t.classList.add('bad'); t.title = OK_BASLIK(text); return null; } t.value = opt ? opt.value : '';
  } else t.value = text;
  return applyValue(t);
}
document.addEventListener('paste', (e) => {
  const el = e.target;
  if (!el.dataset || el.dataset.g === undefined) return;
  const txt = (e.clipboardData || window.clipboardData).getData('text');
  if (!/[\t\n]/.test(txt.replace(/\n$/, ''))) return;
  e.preventDefault();
  pasteGrid(el.dataset.g, Number(el.dataset.r), Number(el.dataset.c), txt);
});
function pasteGrid(g, r0, c0, txt) {
  const rows = txt.replace(/\r/g, '').replace(/\n+$/, '').split('\n').map((r) => r.split('\t'));
  if (g === 'pers' && S.personel.length < r0 + rows.length) { persBuyut(r0 + rows.length - S.personel.length); persYenidenCiz(); }   // yapıştırılan satırlar sığsın
  const changed = []; let kotu = 0, disari = 0;
  rows.forEach((row, i) => row.forEach((cell, j) => {
    const t = gridEl(g, r0 + i, c0 + j), p = t ? setCell(t, cell) : null;
    if (p) changed.push(p); else if (cell.trim() !== '') { if (t && !t.disabled) kotu++; else disari++; }
  }));
  changed.forEach(hooks);
  if (g === 'pers' && persBuyut()) persYenidenCiz();
  $$(`[data-g="${g}"]`).forEach((t) => { if (t.tagName === 'INPUT' && t.dataset.path && t !== document.activeElement && t.dataset.t !== 'date' && okunamadi(t.dataset.path) === null) t.value = dispBlur(gp(S, t.dataset.path), t.dataset.t); });
  touch();
  ustNot('yapisNot', `<b>Yapıştırma:</b> ${changed.length} hücre alındı, ${kotu + disari} hücre alınamadı.`
    + (kotu ? ` Okunamayan ${kotu} hücre kırmızıdır ve yapıştırılan metni gösterir; hesapta önceki değeri kullanılır, düzeltin.` : '')
    + (disari ? ` ${disari} hücre tablonun dışına ya da kapalı alana denk geldi.` : '') + ' <a class="lnk" data-act="yapis-kapat">Kapat</a>', kotu + disari ? 'w' : 'i');
  return changed.length;
}

// ---------------------------------------------------------------- görev seçenekleri (personel)
const SINIF_GRUP = { 'Eğitim personeli': 'Eğitim', 'İdari personel': 'İdari', 'Destek personeli': 'Destek' };
function gorevOpts(sinif) {
  const g = SINIF_GRUP[sinif];
  return S.norm.gorevler.filter((x) => !E.blank(x.ad) && (!g || x.grup === g)).map((x) => x.ad);
}
function fillGorev(i) {
  const el = $(`select[data-path="personel.${i}.gorev"]`); if (!el) return;
  const v = S.personel[i].gorev, list = gorevOpts(S.personel[i].sinif);
  if (v && list.indexOf(v) < 0) list.push(v);
  el.innerHTML = '<option value=""></option>' + list.map((a) => `<option value="${esc(a)}"${a === v ? ' selected' : ''}>${esc(a)}</option>`).join('');
}
function fillAllGorev() { for (let i = 0; i < S.personel.length; i++) fillGorev(i); okutanDoldur(); }
function okutanDoldur() {
  $$('select[data-okutan]').forEach((el) => { const [r, k] = el.dataset.okutan.split('.'); const v = r === 'N' ? S.norm.native[k] : S.norm.cizelge[r][k]; const names = S.norm.gorevler.filter((x) => !E.blank(x.ad)).map((x) => x.ad); if (v && names.indexOf(v) < 0) names.push(v);
    const c = r === 'N' ? null : S.norm.cizelge[r], n = k.slice(-1), at = !!c && E.atolyeMi(dersAdi(c, Number(r))), erkek = k === 'okutan3E', ek = at && ekKutusu(c, Number(r), erkek ? 3 : n), ekSec = `<option value="${EK_SECIM}"${ek ? ' selected' : ''}>${EK_YAZI}</option>`;
    el.disabled = erkek && ek; el.title = ek ? (erkek ? 'Ortaokul kutusunda ek ders seçili: kız ve erkek şubelerin ikisine de uygulanır.' : 'Bu kademenin saatleri norm kadroya girmez, ek ders olarak ödenir.') : '';
    if (erkek && ek) { el.innerHTML = ekSec; return; }
    el.innerHTML = `<option value="">${ek && v ? esc('Önceki öğretmen: ' + v) : ''}</option>` + (at && !erkek ? ekSec : '') + names.map((a) => `<option value="${esc(a)}"${!ek && a === v ? ' selected' : ''}>${esc(a)}</option>`).join('');
  });
}

// ---------------------------------------------------------------- çıktı bağları
function updateOuts(root) {
  $$('.o[data-p]', root).forEach((el) => {
    const v = gp(R, el.dataset.p), f = el.dataset.f;
    let txt = fmt(v, f);
    if (gecersizMi() && /^senaryo\.((plan|fark)\.)?(kar|oran|katki|basabas|basabasFark|hedefOgr)$/.test(el.dataset.p)) txt = '–';
    if (el.dataset.saat !== undefined && R.pers[el.dataset.saat] && R.pers[el.dataset.saat].ucretliZam && txt !== '—' && txt !== '') txt += ' /saat';   // ücretlide yeni / sonraki saat ücreti
    if (el.textContent !== txt) el.textContent = txt;
    if (el.dataset.cp !== undefined) { const c = gp(R, el.dataset.cp); el.classList.toggle('amber', typeof c === 'string' && c.indexOf('TAVAN') >= 0); }
    if (f === 'diff') el.classList.toggle('redc', typeof v === 'number' && v < -0.5);
    if (f === 'dur') el.classList.toggle('amber', typeof v === 'string' && v.indexOf('TAVAN') >= 0);
    if (f === 'es') { el.classList.toggle('redc', v === 'Eşleşmedi'); el.classList.toggle('okc', v === 'Eşleşti'); }
    if (f === 't40') el.classList.toggle('redc', typeof v === 'number' && Math.round(v * 1e6) / 1e6 !== 40);
    if (f === 'sen') { const s = String(v || ''); el.classList.toggle('redc', s === 'Şube açılmalı' || s.indexOf('Kapatma') === 0); el.classList.toggle('amber', s.indexOf('Birleş') === 0 || s.indexOf('Şube açıldı') === 0); el.classList.toggle('okc', s === 'Uygun'); }
    if (f === 'tav') { const s = String(v || ''); el.classList.toggle('redc', s.indexOf('aşım') >= 0); el.classList.toggle('amber', /^(En geç|Yalnız)/.test(s)); el.classList.toggle('okc', s === 'Tümü uygun'); }
    if (f === 'cap') { const m_ = el.dataset.p.match(/^norm\.rows\.(\d+)\.cap$/); if (m_) { const i_ = Number(m_[1]), g_ = S.norm.gorevler[i_]; el.classList.toggle('redc', !!g_ && g_.kapatma === 'Ek ders' && g_.yontem === 'Ders saati' && R.norm.rows[i_].M > R.norm.rows[i_].cap); } }
    if (f === 'neg') el.classList.toggle('redc', typeof v === 'number' && v < -0.5);
    if (f === 'p100') el.classList.toggle('redc', typeof v === 'number' && Math.abs(v - 1) > 0.0005);
    if (f === 'dur40') { el.classList.toggle('redc', typeof v === 'string' && v.charAt(0) === '⚠'); el.classList.toggle('okc', typeof v === 'string' && v.charAt(0) === '✔'); }
  });
  $$('[data-rc]', root).forEach((tr) => { const v = gp(R, tr.dataset.rc); tr.classList.remove('sev-hata', 'sev-uyari'); if (v === 'hata' || v === 'uyari') tr.classList.add('sev-' + v); const b = tr.querySelector('.netOnay'); if (b) b.style.display = (R.pers[b.dataset.i] || {}).netSor ? '' : 'none'; });
  $$('input[data-phf]', root).forEach((el) => { const v = gp(R, el.dataset.phf); const ph = (v === null || v === undefined || !v) ? '' : (el.dataset.t === 'pct' ? String(fix(v * 100, 2)).replace('.', ',') : fmt(v, 'int')); if (el.placeholder !== ph) el.placeholder = ph; });   // % yer tutucu en çok 2 ondalık (35,67; “35,66666” değil)
  persKapat(root);
}
// Personel listesinde çalışma türüne göre kullanılmayan alanlar kapalı.
// Kapalı alandaki eski değer SİLİNMEZ (saklanır, gizlenir) – hesapta zaten kullanılmaz; tür geri
// değişince görünür. Ücretlide gelişmiş “(bütçe yılı) / (sonraki yıl) net maaş (elle)” saat ücretidir, açık kalır.
const PERS_KAPALI = { 'Kadrolu': ['ucretliSaat'], 'Ders Saat Ücretli': ['mevcutNet'] };   // ücretlide maaşa dahil saat ve ek ders açık
function persKapat(root) {
  $$('#tblpers input[data-path^="personel."]', root).forEach((el) => {
    const m = el.dataset.path.match(/^personel\.(\d+)\.(\w+)$/); if (!m) return;
    const p = S.personel[Number(m[1])]; if (!p) return;
    const kapali = !E.blank(p.ad) && (PERS_KAPALI[p.tur] || []).indexOf(m[2]) >= 0;
    if (el.disabled !== kapali) {
      el.disabled = kapali; el.closest('td').classList.toggle('kapali', kapali);
      el.title = kapali ? 'Bu çalışma türünde kullanılmaz' : '';
      if (!kapali && el !== document.activeElement) el.value = dispBlur(gp(S, el.dataset.path), el.dataset.t);
    }
    if (kapali) { if (el.value !== '') el.value = ''; if (el.placeholder) el.placeholder = ''; }
  });
}
const RENDER = {};
// Sonuç gösteren sayfaların başındaki ortak satır (ekranda ve yazdırmada): eksik giriş yüzünden gösterilmeyen sonuç ve bilgi notu – tek yerden
const SONUC_SAYFA = ['sonuc', 'ozet', 'pano', 'yonetim', 'senaryo', 'nakit', 'fiyat', 'ucret'];
function eksikUst(id, root) {
  if (!SONUC_SAYFA.includes(id)) return;
  let e = root.querySelector(':scope > .eksikUst');
  const h = (root.querySelector('.hesapGecersiz') || id === 'fiyat' || id === 'ucret' ? '' : gecersizHtml()) + (id === 'ozet' ? fiyatEksikHtml() : '') + eksikNotHtml();
  if (!h) { if (e) e.remove(); return; }
  if (!e) { e = document.createElement('div'); e.className = 'eksikUst'; root.insertBefore(e, root.firstChild); }
  if (e.innerHTML !== h) e.innerHTML = h;
}
function updateView(id) {
  const root = $('#v-' + id); if (!root) return;
  updateOuts(root);
  if (RENDER[id]) RENDER[id]();
  eksikUst(id, root);
  $$('.fatura-bilgi', root).forEach((el) => { el.innerHTML = faturaBilgiHtml(el.dataset.yer); });
  $$('.sbt', root).forEach(sbtSabitle);
}
function updateAll() {
  updateView(CUR);
  yillariGuncelle();
  updateChrome();
}
function updateChrome() {
  const u = R.ozet.uyariSayisi;
  const chip = $('#chip');
  const ze = R.zorunluEksik || [], gz = gecersizMi();
  chip.className = 'chip' + (u ? ' bad' : ze.length ? ' eksik' : ''); chip.textContent = (u ? `⚠ ${u} kontrol UYARI` : '') + (u && ze.length ? ' · ' : '') + (ze.length ? `Eksik veri: ${ze.length}` : u ? '' : '✔ Tüm kontroller TAMAM');
  chip.title = ze.length ? 'Girilmemiş: ' + ze.join(', ') : '';
  const setB = (id, txt, cls) => { const b = $(`#nav a[data-v="${id}"] .bd`); if (b) { b.textContent = txt; b.className = 'bd ' + (cls || ''); b.style.display = txt ? '' : 'none'; } };
  const nOg = R.og.filter((o) => o.R > 0).length;
  setB('ogrenci', nOg ? nOg + '/9' : '', nOg ? 'ok' : 'warn');
  setB('personel', R.personelToplam.kisi ? String(R.personelToplam.kisi) : '', R.personelToplam.kisi ? 'ok' : 'warn');
  setB('ig', R.ig.top.C > 0 ? '✔' : '', 'ok');
  setB('mizan', R.V.mizanSatir ? String(R.V.mizanSatir) : '', R.mizanEslesmeyen ? 'bad' : 'ok');
  setB('ozet', u ? String(u) : ze.length ? '' : '✔', u ? 'bad' : 'ok');
  setB('sonuc', gz ? '' : R.ozet.vok < 0 ? 'zarar' : 'kâr', R.ozet.vok < 0 ? 'bad' : 'ok');
  const os_ = $('#ornekSerit'); if (os_) os_.style.display = S.ui && S.ui.ornekVeri ? '' : 'none';   // “Örnek veri yüklü” (bayrakla)
  $('#ttl').textContent = (nkCalisma() ? 'Norm kadro çalışması · ' + (nkCalisma().okul || 'Okul') : (S.meta.okul || 'Okul')) + ' · ' + R.V.yil + '-' + String(R.V.yil + 1).slice(2);
}

// ---------------------------------------------------------------- görünüm: Varsayımlar
function fld(label, path, t, o) {
  o = o || {};
  const unit = o.unit !== undefined ? o.unit : (t === 'pct' ? '%' : '');
  const input = o.sel ? sel(path, o.sel, { t: o.t }) : inp(path, t, o);
  return `<div class="fld"><label>${label}</label>${input}<span class="unit">${unit}</span>${o.hint ? `<div class="hint">${o.hint}</div>` : ''}</div>`;
}
// ---------------------------------------------------------------- veri girişi kolaylıkları (yalnız arayüz; hesap motoru aynı alanları okur)
const BASIT_ADET = ['kardes', 'personelCocuk', 'idariCocuk', 'pesin', 'burslu', 'muaf'];
function dagit(total, w) {             // tam sayı dağıtımı (en büyük kalan yöntemi); toplam korunur
  total = Math.max(0, Math.round(E.N(total)));
  const ww = w.map((x) => Math.max(0, E.N(x))), sw = ww.reduce((a, b) => a + b, 0);
  if (total === 0 || sw <= 0) return w.map(() => 0);
  const raw = ww.map((x) => total * x / sw), fl = raw.map((x) => Math.floor(x + 1e-9));
  const rem = total - fl.reduce((a, b) => a + b, 0);
  const order = raw.map((x, i) => [x - fl[i], i]).sort((a, b) => (b[0] - a[0]) || (a[1] - b[1]));
  for (let k = 0; k < rem; k++) fl[order[k % order.length][1]]++;
  return fl;
}
function basitFromDetail(s) {
  const sm = (a) => a.reduce((x, y) => x + E.N(y), 0);
  const dg = (key) => { const t = [0, 1, 2, 3, 4].map((p) => s.ogr.reduce((a, r) => a + E.N(r[key][p]), 0)), tt = sm(t); return tt > 0 ? t.map((x) => fix(x / tt, 6)) : [0.4, 0.25, 0.15, 0.1, 0.1]; };
  const adet = {}; BASIT_ADET.forEach((k) => { adet[k] = sm(s.ogr.map((r) => r[k])) || null; });
  const bw = sm(s.ogr.map((r) => E.N(r.burslu))), bo = bw > 0 ? sm(s.ogr.map((r) => E.N(r.burslu) * E.N(r.bursOran))) / bw : (s.ogr.map((r) => r.bursOran).find((x) => !E.blank(x)) || null);
  return { yenTop: s.ogr.map((r) => sm(r.yen) || null), yeniTop: s.ogr.map((r) => sm(r.yeni) || null), dagYen: dg('yen'), dagYeni: dg('yeni'), adet, bursOran: bo === null ? null : fix(bo, 6) };
}
function applyBasit() {
  const B = S.basit, z = (x) => (x ? x : null);
  S.ogr.forEach((r, i) => { r.yen = dagit(B.yenTop[i], B.dagYen).map(z); r.yeni = dagit(B.yeniTop[i], B.dagYeni).map(z); });
  const tot = S.ogr.map((r) => r.yen.reduce((a, x) => a + E.N(x), 0) + r.yeni.reduce((a, x) => a + E.N(x), 0));
  BASIT_ADET.forEach((k) => { const d = dagit(B.adet[k], tot); S.ogr.forEach((r, i) => { r[k] = z(Math.min(d[i], tot[i])); }); });
  S.ogr.forEach((r) => { r.bursOran = B.bursOran; });
}
function syncDup(path, el) { $$(`[data-path="${path}"]`).forEach((o) => { if (o !== el) { if (o.tagName === 'SELECT') o.value = gp(S, path) === null || gp(S, path) === undefined ? '' : String(gp(S, path)); else o.value = dispBlur(gp(S, path), o.dataset.t); o.classList.remove('bad'); } }); }
function gorevVarsayilan(i) {           // görev seçilince boş alanları görevin varsayılanıyla doldur
  const p = S.personel[i], g = S.norm.gorevler.find((x) => x.ad === p.gorev); if (!g) return;
  const set = (k, v) => { p[k] = v; const el = $(`[data-path="personel.${i}.${k}"]`); if (el) el.value = (el.tagName === 'SELECT') ? String(v) : dispBlur(v, el.dataset.t); };
  const sinifAd = Object.keys(SINIF_GRUP).find((k) => SINIF_GRUP[k] === g.grup);
  if (E.blank(p.sinif) && sinifAd) { set('sinif', sinifAd); fillGorev(i); }
  if (E.blank(p.tur)) set('tur', 'Kadrolu');
  if (E.blank(p.maasaDahil) && p.tur === 'Kadrolu' && g.grup === 'Eğitim' && E.N(S.ui.maasaDahilVars) > 0) set('maasaDahil', E.N(S.ui.maasaDahilVars));
}
// derse girilen haftalık saat (maaşa dahil + ek ders); “boş” = ikisi de girilmemiş
const dersSaatiP = (p) => E.N(p.maasaDahil) + E.N(p.ekDers);
const dersBos = (p) => (p.tur === 'Ders Saat Ücretli' ? E.blank(p.maasaDahil) : E.blank(p.ekDers));
function bransDagit(tum) {               // görevin ders planındaki haftalık saatini öğretmenlere eşit dağıt (maaşa dahil + ek ders)
  let n = 0; const cap = E.N(S.params.saatMax1) || 40;
  S.norm.gorevler.forEach((g, gi) => {
    if (E.blank(g.ad)) return;
    const G = R.norm.rows[gi].G; if (!(G > 0)) return;
    const idx = S.personel.map((p, i) => ((!E.blank(p.ad) && p.gorev === g.ad) ? i : -1)).filter((i) => i >= 0); if (!idx.length) return;
    const hedef = tum ? idx : idx.filter((i) => dersBos(S.personel[i])); if (!hedef.length) return;
    const dolu = tum ? 0 : idx.filter((i) => !dersBos(S.personel[i])).reduce((a, i) => a + dersSaatiP(S.personel[i]), 0);
    const d = dagit(Math.max(0, G - dolu), hedef.map(() => 1));
    hedef.forEach((i, k) => {
      const p = S.personel[i], h = Math.max(0, Math.min(d[k], cap - E.N(p.takviyeSaat) - (E.blank(p.nobet) && p.belge ? E.N(p.belge.nobet) : E.N(p.nobet))));
      if (p.tur === 'Ders Saat Ücretli') { p.maasaDahil = h; p.ekDers = 0; }
      else {
        const m = E.blank(p.maasaDahil) ? (g.grup === 'Eğitim' ? E.N(S.ui.maasaDahilVars) : 0) : E.N(p.maasaDahil);
        p.maasaDahil = Math.min(m, h); p.ekDers = Math.max(0, h - m);
      }
      n++;
    });
  });
  return n;
}

const DIGER_GIDER_NOT = 'Faturalarda görünmeyen giderler (stopajlı bina kirası, vergi-harç, banka masrafı, sigorta poliçesi, fişle yapılan harcamalar vb.). Tutar <b>' + DONEM(0) + ' bütçe dönemi</b> tutarıdır (KDV hariç, yıllık); büyüme ve enflasyon uygulanmaz. Toplam, İşletme Giderleri’nin altında “Diğer Giderler (Varsayımlar’dan)” satırıyla gider toplamına ve Eğitim ücret havuzuna (Öğrenci anahtarıyla) eklenir. <b>Aynı gider hem burada hem İşletme Giderleri’nde yazılmamalı.</b>';
// Aynı gider iki yerde mi? Diğer Giderler'e yazılan kalemin konusu tutarı olan bir 7/A hesabında da varsa (V.1.2)
const CIFT_KONU = [[/kira/, '740.07'], [/sigorta/, '740.13'], [/banka|finansman|komisyon/, '780.01'], [/kidem|ihbar/, '770.08'], [/vergi|harc(?!a)/, '770.06']];      // E.sadeAd'dan geçen adda aranır
function ciftGiderHtml() {
  const l = [], hes = (kod) => R.ig.rows.find((r) => r.tip === 'veri' && String(r.kod) === kod && r.J > 0);
  S.params.digerGider.forEach((d) => { const k = E.N(d.tutar) > 0 && CIFT_KONU.find(([re]) => re.test(E.sadeAd(d.ad))), r = k && (k[1] !== '740.07' || E.kiraAdi(d.ad)) && hes(k[1]); if (r) l.push(`“${esc(d.ad)}” ${fmt(E.N(d.tutar), 'int')} TL – ${r.kod} ${esc(r.ad)} hesabında da ${fmt(r.J, 'int')} TL var`); });
  const kd = hes('770.08'), kp = S.personel.find((p) => /kidem|ihbar/.test(E.sadeAd(`${p.ad || ''} ${p.gorev || ''}`)));
  if (kd && kp) l.push(`770.08 ${esc(kd.ad)} ${fmt(kd.J, 'int')} TL – Personel’de de “${esc(kp.ad || kp.gorev)}” satırı var`);
  if (R.ek.pos > 0.5 && hes('780.01')) l.push(`POS komisyonu ${fmt(R.ek.pos, 'int')} TL – 780.01 hesabında da ${fmt(hes('780.01').J, 'int')} TL var`);
  return l.length ? `<div class="msg w">⚠ <b>Aynı gider iki yerde olabilir:</b><ul style="margin:6px 0">${l.map((x) => `<li>${x}</li>`).join('')}</ul>Aynı ödemeyse birini boşaltın.</div>` : '';
}
function digerGiderTablo() {      // Diğer Giderler: ad (değiştirilebilir) + bütçe yılı tutarı
  return `<div class="tw"><table class="dgt"><thead><tr><th class="inh">Gider (adı değiştirilebilir)</th><th class="inh">${DONEM(0)} tutarı (TL)</th><th class="inh" title="Seçilmezse tutar yazıldığı gibi (brüt) gidere girer. Net seçilirse stopaj eklenir.">Bu tutar</th><th>Hesaba giren (TL)</th></tr></thead><tbody>
${S.params.digerGider.map((d, i) => `<tr><td class="inc">${inp(`params.digerGider.${i}.ad`, 'text', { g: 'dgg', r: i, c: 0 })}</td><td class="inc">${inp(`params.digerGider.${i}.tutar`, 'num', { g: 'dgg', r: i, c: 1 })}</td><td class="inc">${sel(`params.digerGider.${i}.kiraTip`, KIRA_SEC, { g: 'dgg', r: i, c: 2 })}<small data-kiradg="${i}" style="display:block;padding:0 6px"></small></td><td class="n o">${outc(`digerGiderBrut.${i}`, 'z')}</td></tr>`).join('')}
<tr class="tot"><td>TOPLAM DİĞER GİDERLER</td><td></td><td></td><td class="n">${outc('derived.digerGiderToplam')}</td></tr></tbody></table></div>
<div class="ciftGider"></div>
<p class="sub">${DIGER_GIDER_NOT}</p>`;
}
const DIGER_GELIR_NOT = 'Ücret listesi dışındaki gelirler (yaz okulu, kıyafet, servis, vade geliri vb.), KDV hariç. Her kalem <b>kendi adediyle</b> hesaplanır (yaz okulu öğrencisi dönem öğrencisinden farklıdır). <b>Son gerçekleşen</b> adet ve birim fiyat Okulist Analiz programının satış faturalarından gelir (<a class="lnk" data-act="fatura-yukle">Program verisini yükle</a>); adet boşsa son gerçekleşen adet, fiyat boşsa son gerçekleşen fiyat × (1 + genel enflasyon) kullanılır; bu değerler alanın içinde <span class="belgeyazi">mavi</span> görünür, üzerine yazarsanız sizin değeriniz geçerli olur, silerseniz yeniden faturadaki değer kullanılır. Adedi olmayan gelirlerde (vade geliri, kur farkı) adet 1 yazıp tutarı birim fiyata girin. Giderleri İşletme Giderleri’ndedir.';
function digerGelirTablo() {      // Diğer Gelirler: adet × birim fiyat; son gerçekleşen (faturadan) yanında
  return `<div class="tw"><table class="dgt"><thead><tr><th>Gelir</th><th class="inh">Adet</th><th class="inh">Birim fiyat (TL, KDV hariç)</th><th class="inh">Son gerçekleşen adet (faturadan)</th><th class="inh">Son gerçekleşen birim fiyat (faturadan)</th><th>Dönem</th><th>${DONEM(0)} tutarı (TL)</th></tr></thead><tbody>
${S.params.digerGelir.map((d, i) => `<tr><td class="l">${esc(d.ad)}</td><td class="inc">${inp(`params.digerGelir.${i}.adet`, 'num', { g: 'dgl', r: i, c: 0, phf: `derived.digerGelir.${i}.adet`, belge: !!d.gAdet })}</td><td class="inc">${inp(`params.digerGelir.${i}.fiyat`, 'num', { g: 'dgl', r: i, c: 1, phf: `derived.digerGelir.${i}.fiyat`, belge: !!d.gFiyat })}</td><td class="inc">${inp(`params.digerGelir.${i}.gAdet`, 'num', { g: 'dgl', r: i, c: 2 })}</td><td class="inc">${inp(`params.digerGelir.${i}.gFiyat`, 'num', { g: 'dgl', r: i, c: 3 })}</td><td class="l sub0">${esc(d.gDonem || '')}${E.N(d.gYilFarki) > 1 ? `<br><small>${E.N(d.gYilFarki)} yıl enflasyon uygulanır</small>` : ''}</td><td class="n">${outc(`derived.digerGelir.${i}.tutar`)}</td></tr>`).join('')}
<tr class="tot"><td>TOPLAM DİĞER GELİRLER</td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('derived.digerToplam')}</td></tr></tbody></table></div>
<p class="sub">${DIGER_GELIR_NOT}</p>`;
}
function viewVars() {
  const P = (k) => 'params.' + k;
  const yillik = `<div class="card"><h2>Bu yıl güncellenecekler</h2>
<p class="sub">Her yıl değişen parametreler burada toplandı. Nadiren değişen oranlar (MEB katsayıları, indirimler, KDV, SGK ve vergi) sayfanın altındaki “Tüm parametreler” bölümündedir. Diğer giderler ve diğer gelirler yalnız burada girilir.</p>
<div class="grid2"><div>
  ${fld('Okul adı', 'meta.okul', 'text')}
  ${fld('Bütçe yılı (eğitim-öğretim yılının başladığı yıl)', 'meta.butceYili', 'yil', { min: 2000, max: 2100, unit: '', hint: `Etiketleri ve takvimi belirler. Bütçe dönemi Eylül ${YIL(0)} – Ağustos ${YIL(1)} (${DONEM(0)}); bordro takvimi Ocak ${YIL(0)} – Ağustos ${YIL(1)}.` })}
  ${fld(`Yıllık enflasyon tahmini – ${YIL(0)} (işletme giderleri)`, P('enflasyon'), 'pct', { min: 0, max: 1, hint: S.params.giderYontem === 'endeks' ? `İşletme giderlerinde ve kirada yıl sonu oranı aylık bileşik artışa çevrilir; her ayın artışı (bir yıl önceki aynı aya göre) aradaki 12 ayın düştüğü takvim yıllarının oranlarıyla bulunur (kayan 12 ay). ${YIL(-1)} için aşağıdaki (ÜFE + TÜFE) / 2 kutusu, ${YIL(1)} için sonraki kutu kullanılır; ${YIL(1)} boşsa bu oran.` : `Eylül–Aralık ${YIL(0)} ayları için beklenen işletme gideri artışı (bir yıl önceki aynı aylara göre). ${YIL(1)} tahmini boşsa bütün ${DONEM(0)} dönemine uygulanır.` })}
  ${fld(`Yıllık enflasyon tahmini – ${YIL(1)}`, P('enflasyon2'), 'pct', { min: 0, max: 2, hint: 'İşletme giderlerinde Ocak–Ağustos ' + YIL(1) + ' aylarına uygulanır (asgari ücret Ocak’ta artar, fiyatlar bir anda etkilenir); kalemin aylık dağılımına göre ağırlıklanır. İki yıl öteden gelen son gerçekleşen fiyatta (yaz okulu) ikinci yıla da uygulanır. Yıl devrinde bir üstteki kutuya geçer.' })}
  ${igOneriHtml() ? `<div class="hint enf-oneri" style="margin:-4px 0 10px">${igOneriHtml()}</div>` : ''}
  ${fld(`${YIL(-1)} enflasyonu – (ÜFE + TÜFE) / 2 – MEB artış sınırı dayanağı`, P('tefeTufe'), 'pct', { min: 0, max: 2, hint: 'Yönetmelik md. 53: bir önceki yıl Aralık ayı Yİ-ÜFE ve TÜFE on iki aylık ortalamalara göre değişimlerinin ortalaması. Okulist Analiz programı son açıklanan ayı BTSO’dan alıp aşağıda önerir; Ocak’ta Aralık verisiyle kesinleşir.' })}
  ${ufeTufeHtml() ? `<div class="hint enf-oneri" style="margin:-4px 0 10px">${ufeTufeHtml()}</div>` : ''}
  ${fld(`Asgari ücret net – ${YIL(-1)} Ocak (şu an geçerli)`, P('asgOcak0'), 'num', { unit: 'TL' })}
  ${fld(`Asgari ücret net – ${YIL(0)} Ocak`, P('asgOcak1'), 'num', { unit: 'TL' })}
  ${fld(`Asgari ücret net – ${YIL(1)} Ocak`, P('asgOcak2'), 'num', { unit: 'TL', hint: 'Yılda tek artış (Ocak). Resmî değer açıklanınca güncelleyin; asgari ücret uyarıları bu değerlere dayanır.' })}
  <div class="hint" id="asgariNot" style="margin:-4px 0 10px">${asgariNot()}</div>
  ${fld(`Mevcut ek ders saat ücreti (net, tüm öğretmenler için aynı; ${YIL(-1)} Aralık)`, P('ekUcret'), 'num', { unit: 'TL', hint: 'Yönetmelik md. 43/5: özel okul ek ders ücreti resmî okul tutarından az olamaz. Atölye / kulüp ve ders dışı görev ek dersi de bu ücretle hesaplanır.' })}
  ${fld(`Hazırlık ödeneği – bu yıl kişi başı ödenen NET tutar (${DONEM(-1)})`, P('odenekNet'), 'num', { unit: 'TL', min: 0, hint: `Eğitim öğretim yılına hazırlık ödeneği: kadrolu eğitim personeline dönem başında yılda bir ödenir. SGK ve damga vergisi kesilir; gelir vergisi yalnız aşağıdaki açıklanan tutarı aşan kısımdan kesilir (o kutu boşsa hiç kesilmediği varsayılır). İşveren SGK payı eklenir. Net, emekli olmayan çalışanın eline geçendir; emekliye aynı brüt ödenir. Brüt = 4.500 gösterge × memur aylık katsayısı; resmî tutarı mali müşavirinizden teyit edin. Boşsa gidere girmez. Kişi bazında <a class="lnk" data-go="personel">Personel</a> tablosunun sonundaki sütunlardan değişir.<span id="odenekNot"></span>` })}
  ${fld(`Hazırlık ödeneği – resmî olarak açıklanan BRÜT tutar (${DONEM(-1)})`, P('odenekIstisna'), 'num', { unit: 'TL', min: 0, hint: 'Brüt; mali müşavirinizle teyit edin. Gelir vergisi istisnası bu tutarla sınırlıdır: aşan kısım çalışanın vergi dilimine göre vergilenir, SGK ve damga vergisi bütününden kesilir. Gelecek dönem hesabında ödenekle aynı oranda artar. Boşsa ödeneğin bütünü gelir vergisinden istisna sayılır.' })}
  ${fld(`Hazırlık ödeneği – ${DONEM(0)} artışı`, P('odenekArtis'), 'pct', { min: -1, max: 3, phf: 'odenek.artisOneri', hint: 'Boşsa iki yılın enflasyon tahmininden bulunur (Eylül–Aralık payı ilk oranla, Ocak–Ağustos payı ikinci oranla).' })}
  ${fld('Hazırlık ödeneği ne zaman ödeniyor?', P('odenekTaksit'), 'sel', { sel: [['dort', 'Eylül–Aralık, dört eşit taksit']], unit: '', hint: 'Boşsa Eylül’de tek seferde.' })}
  ${fld('Mevcut takviye ders saat ücreti (net, tüm öğretmenler için aynı)', P('takUcret'), 'num', { unit: 'TL', phf: 'derived.takUcret.0', hint: 'Takviye saatleri maaşa dahil saate sayılmaz; kadrolu ve ders saat ücretli öğretmenlere ayrıca bu ücretle ödenir (kişiye özel ek ders ücreti takviyeyi etkilemez). Boşsa ek ders saat ücreti kullanılır.' })}
</div><div>
  <h3 style="margin-top:0">Kayıt dönemleri ve erken kayıt indirimi</h3>
  <div class="tw"><table><thead><tr><th>Dönem</th><th class="inh">Başlangıç</th><th class="inh">Bitiş</th><th class="inh">İndirim</th></tr></thead><tbody>
  ${S.params.donem.map((d, i) => `<tr><td class="l">${i + 1}. dönem</td><td class="inc c">${i === 0 ? inp('params.donem.0.bas', 'date') : outc(`V.donemBas.${i}`, 'date')}</td><td class="inc">${inp(`params.donem.${i}.bit`, 'date')}</td><td class="inc">${inp(`params.donem.${i}.indirim`, 'pct', { min: 0, max: 1 })}</td></tr>`).join('')}</tbody></table></div>
  <h3>Diğer giderler (faturasız; KDV hariç, ${DONEM(0)})</h3>
  ${fld('Kira stopajı oranı', P('kiraStopaj'), 'pct', { min: 0, max: 0.9, phf: 'kiraStopajV', hint: 'Boşsa %20; mali müşavirinizden teyit edin. Yalnız “Net” seçtiğiniz satırlarda kullanılır: gidere net ÷ (1 − stopaj) yazılır, nakit akışında net o ay, stopaj izleyen ay çıkar. Mal sahibi şirketse stopaj olmaz: satırda “Brüt” seçin.' })}
  ${digerGiderTablo()}
</div></div>
<h3>Diğer gelirler (KDV hariç; adet × birim fiyat)</h3>
${digerGelirTablo()}</div>
<div class="card" id="maasArtisKart"><h2>Personel maaş artışı</h2>
<!-- “Tüm parametreler” bölümü kapalıyken de görünür -->
<div class="tw"><table><thead><tr><th>Personel sınıfı</th><th class="inh">Zam ayı</th><th class="inh">Ek puan (asgari ücret artışının üstüne)</th><th>${YIL(0)} Ocak artış oranı<br>(mevcut → ${YIL(0)} net maaş)</th><th>${YIL(1)} Ocak artış oranı<br>(${YIL(0)} → ${YIL(1)} net maaş)</th><th class="inh">Ek oran – yalnız bu sınıf<br>(Eylül–Ağustos net maaşlarına)</th></tr></thead><tbody>
${S.params.sinif.map((s, i) => `<tr><td class="l">${esc(s.ad)}</td><td class="inc">${sel(`params.sinif.${i}.zamAyi`, AYLAR)}</td><td class="inc">${inp(`params.sinif.${i}.ekPuan`, 'pct')}</td><td class="n o">${outc(`derived.artisOran1.${i}`, 'pct')}</td><td class="n o">${outc(`derived.artisOranGoster.${i}`, 'pct')}</td><td class="inc">${inp(`params.maasEkSinif.${i}`, 'pct', { min: -0.5, max: 1 })}</td></tr>`).join('')}
<tr class="tot"><td>Asgari ücret Ocak artışı (hesaplanan)</td><td></td><td></td><td class="n">${outc('derived.asgArtis1', 'pct')}</td><td class="n">${outc('derived.asgArtis', 'pct')}</td><td></td></tr></tbody></table></div>
<p class="sub">Zam ayı Eylül–Aralık olan sınıfta bütçe dönemine tek zam düşer (${YIL(1)} net maaş = ${YIL(0)} net maaş; ${YIL(1)} Ocak asgari ücret artışı tutarı değiştirmez). Zam ayı Ocak–Ağustos ise ikinci zam ${YIL(1)} oranıyla yapılır. Kişiye özel zam ayı da aynı kurala uyar.</p>
</div>
<div class="card"><h2>Nakit akışı</h2>
<div class="grid2"><div>
  ${fld('1 Eylül nakit mevcudu (isteğe bağlı; kümülatif nakit buradan başlar)', P('nakitBaslangic'), 'num', { unit: 'TL', min: -1e15 })}
  ${fld('Eylül’den önce alınan kayıt ücretleri 1 Eylül nakdine eklensin mi?', P('nakitOncesi'), 'sel', { sel: [['ekle', 'Evet – üstteki mevcuda eklensin'], ['kalsin', 'Hayır']], unit: '', hint: 'Erken kayıt dönemlerindeki peşin ödemeler ve taksitler. Yaz aylarında bu tahsilattan yapılan ödemeler hesaba katılmaz; 1 Eylül nakdi olduğundan yüksek görünebilir. Üstteki kutuya bu parayı içeren bir tutar yazdıysanız “Hayır” seçin.' })}
  ${fld('Peşin ödemenin hesaba geçme süresi (kayıttan sonra)', P('nakitGun'), 'int', { unit: 'gün', min: 0, max: 365 })}
</div><div>
  ${fld('Taksit sayısı (peşin ödemeyenler; ilk taksit kayıt ayında)', P('nakitTaksit'), 'int', { unit: '', min: 1, max: 24 })}
  ${fld('Varsayılan alış KDV oranı (Aylık Dağılım’da oranı olmayan kodlar)', P('nakitAlisKdv'), 'pct', { min: 0, max: 1 })}
</div></div>
<p class="sub">Aylık tablo <a class="lnk" data-go="nakit">Nakit Akışı</a> ekranındadır; gider kodlarının aylara dağılımı <a class="lnk" data-go="dagilim">Aylık Dağılım</a> ekranına Okulist Analiz programından yapıştırılır (yoksa eşit dağılım). 1 Eylül nakit mevcudu Yıl Devri’nde temizlenir.</p></div>`;
  const riskKart = `<div class="card" id="riskKart"><h2>Tahsilat kaybı, POS komisyonu ve yıl içi ayrılış (isteğe bağlı)</h2>
<div class="grid2"><div>
  ${fld('Tahsil edilemeyen alacak payı (KDV dahil öğrenci tahsilatının)', P('tahsilKayip'), 'pct', { min: 0, max: 1, hint: 'Ödenmeyen taksitler. Gelirden düşülmez, ayrı gider satırıdır; KDV’si yine beyan edilir. ' + (S.params.tahsilKurali === 'kkeg' ? 'Dava ya da icra açılmamış alacak kanunen kabul edilmeyen giderdir: gider olarak görünür, kurumlar vergisi tahminini düşürmez.' : 'Kurumlar vergisi hesabında gider sayılıyor (Başlangıç’ta değiştirebilirsiniz).') })}
  ${S.params.tahsilKurali === 'kalsin' ? '<p class="sub" id="tahsilKural">Tahsil edilemeyen alacak kurumlar vergisi tahmininden düşülüyor. <button class="btn sm noprint" data-act="tahsil-uygula">Vergi tahminini düşürmesin</button></p>' : ''}
  ${fld('Kartla tahsil edilen pay', P('posPay'), 'pct', { min: 0, max: 1 })}
  ${fld('POS komisyonu / taksit maliyeti oranı', P('posOran'), 'pct', { min: 0, max: 1, hint: 'Kartla tahsil edilen tutarın bankaya kalan payı (780 Finansman giderleri).' })}
</div><div>
  ${['Anaokulu', 'İlkokul', 'Ortaokul'].map((ad, i) => fld(`Yıl içinde ayrılan öğrenci – ${ad}`, P('ayrilisOran.' + i), 'pct', { min: 0, max: 1 })).join('')}
  ${fld('Ortalama ayrılış ayı (bu ayın sonunda ayrılır)', P('ayrilisAy'), 'sel', { sel: ['Eylül', 'Ekim', 'Kasım', 'Aralık', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran'], unit: '', hint: 'Boşsa Ocak. Kalan ayların ücreti alınmaz ya da iade edilir; Yönetmelikteki kesinti hesaba katılmaz (temkinli). Öğrenciyle değişen giderler (kitap hariç) aynı oranda azalır.' })}
</div></div>
<div id="riskSonuc"></div></div>`;
  return yillik + riskKart + `<details class="tumpar"><summary>Tüm parametreler (nadiren değişenler dahil)</summary>
<div class="grid2">
 <div class="card"><h2>Maaş tamponu</h2>
  ${fld('Bütçe dönemi maaş tamponu (Eylül–Ağustos net maaşlarına ek)', P('maasEk'), 'pct', { min: -0.5, max: 1, hint: 'Beklenmeyen artış riski için; varsayılan %0.' })}
 </div>
</div>
<div class="grid2">
 <div class="card"><h2>MEB artış sınırı (Özel Öğretim Kurumları Yönetmeliği md. 53)</h2>
  <div class="fld"><label>Eğitim ücreti katsayısı – giriş sınıfları (Ana sınıfı, 1. ve 5. sınıf)</label><span class="ro" id="roMebGiris">${esc(String(S.params.mebGiris).replace('.', ','))}</span><span class="unit">×</span></div>
  <div class="fld"><label>Eğitim ücreti katsayısı – diğer sınıflar</label><span class="ro" id="roMebDevam">${esc(String(S.params.mebDevam).replace('.', ','))}</span><span class="unit">×</span><div class="hint">İki katsayı ve giriş sınıfları mevzuattan gelir, değiştirilemez; mevzuat değişirse program güncellemesiyle düzeltilir.</div></div>
  ${fld('Diğer hizmetler katsayısı (etüt, takviye ders, kitap-kırtasiye)', P('mebDiger'), 'num', { unit: '×', hint: 'Yemekte yasal üst sınır yoktur.' })}
 </div>
 <div class="card"><h2>Ücret belirleme parametreleri</h2>
  ${fld('<span id="hedefMarjEt">Hedef kâr marjı – eğitim ve takviye ders (toplam maliyet üzerine)</span>', P('hedefMarj'), 'pct', { min: 0, max: 5, hint: '<span id="hedefMarjNot"></span>' })}
  <div class="kalem-marj">${fld('Hedef kâr marjı – yemek', P('yemekMarj'), 'pct', { min: 0, max: 5 })}
  ${fld('Hedef kâr marjı – kitap-kırtasiye', P('kitapMarj'), 'pct', { min: 0, max: 5 })}
  ${fld('Diğer gelirlerin eğitim maliyetinden düşülecek payı', P('digerMahsup'), 'pct', { min: 0, max: 1, hint: '%0 = ihtiyatlı (diğer gelirler maliyetten düşülmez).' })}</div>
  ${fld('Fiyat yuvarlama (gerekli ücret bu tutarın katına yukarı yuvarlanır)', P('yuvarlama'), 'int', { unit: 'TL' })}
  ${fld('Norm kadro açığının maliyetini ücrete ekle', P('normAcikDahil'), 'sel-n', { sel: [[1, 'Evet'], [0, 'Hayır']], t: 'sel-n', unit: '' })}
  ${fld('Yıllık ders haftası (açık ders saati maliyeti için)', P('dersHaftasi'), 'int', { unit: 'hafta' })}
  ${fld('Aylık hafta katsayısı (aylık ek ders / ders saat ücreti = haftalık × bu sayı)', P('ayHafta'), 'num', { unit: '' })}
 </div>
</div>
<div class="bar">İndirimler ve diğer oranlar</div>
<div class="grid2" style="margin-top:12px">
 <div class="card"><h2>İndirimler</h2>
  <div id="kucukOran"></div>
  ${fld('İndirim oranları gözden geçirildi mi? (kayıt dönemi indirimleri dahil)', 'ui.indirimOnay', 'sel-n', { sel: [[1, 'Evet – bu oranlar okulumuzun oranları'], [0, 'Hayır']], t: 'sel-n', unit: '', hint: 'Boş çalışma programın başlangıç oranlarıyla gelir ve bu oranlar geliri düşürür. Bir oranı değiştirince de gözden geçirilmiş sayılır.' })}
  ${fld('Kayıt yenileme / sadakat indirimi – mevcut öğrenci (eğitim ve etüt)', P('sadakat'), 'pct', { min: 0, max: 1 })}
  ${fld('Kardeş indirimi (eğitim ve etüt; erken kayıt ve sadakat sonrası fiyata)', P('kardesIndirim'), 'pct', { min: 0, max: 1 })}
  ${fld('Okul personeli çocuğu indirimi (tüm kalemler)', P('personelIndirim'), 'pct', { min: 0, max: 1 })}
  ${fld('İdari personel çocuğu indirimi (tüm kalemler)', P('idariIndirim'), 'pct', { min: 0, max: 1 })}
  ${S.params.indirimKurali === 'kalsin' ? '<p class="sub" id="indirimKural">İndirimlerin toplamı %100’ü aşan sınıfta gelir <b>eksi indirimle</b> hesaplanıyor. <button class="btn sm noprint" data-act="indirim-uygula">Gelir 0’ın altına inmesin</button></p>' : ''}
  <p class="sub" id="bursKural">Burs oranları Öğrenci ekranında sınıf bazında girilir. ${S.params.bursKurali === 'toplam'
    ? '<b>Burs, liste fiyatı üzerinden toplam indirimdir:</b> burslu öğrenciye erken kayıt ve sadakat indirimi ayrıca uygulanmaz, büyük olan uygulanır; kardeş ve peşin indirimi kalan tutara uygulanır. Bursluların kayıt dönemlerine dağılımı, sınıfın yenileyen ve yeni öğrencilerinin dağılımıyla aynı varsayılır.'
    : 'Bu çalışmada burs, erken kayıt ve sadakat indiriminden sonra kalan tutara <b>ayrıca</b> uygulanıyor. <button class="btn sm noprint" data-act="burs-uygula">Liste fiyatı üzerinden toplam indirim olsun</button>'}</p>
  ${fld('Finansal (peşin ödeme) indirimi (tüm kalemler)', P('finansalOran'), 'pct', { min: 0, max: 1 })}
  ${fld('Muafiyet kontenjanı (%3: şehit-gazi çocukları, korunmaya muhtaç çocuklar) – toplam öğrencinin', P('muafKontenjan'), 'pct', { min: 0, max: 1, hint: 'Muaf öğrenciler yemek dahil tüm ücretlerden muaftır.' })}
 </div>
 <div class="card"><h2>KDV ve vergi</h2>
  ${fld('KDV oranı – Eğitim ve Etüt (ücretler KDV dahil ilan edilir)', P('kdv'), 'pct', { min: 0, max: 1 })}
  ${fld('KDV oranı – Takviye Ders', P('kdvTakviye'), 'pct', { min: 0, max: 1 })}
  ${fld('KDV oranı – Yemek', P('kdvYemek'), 'pct', { min: 0, max: 1 })}
  ${fld('Kitap-kırtasiye paketi – %0 KDV’li ürünlerin liste fiyatı payı', P('kitapPay.0'), 'pct', { min: 0, max: 1 })}
  ${fld('Kitap-kırtasiye paketi – %10 KDV’li ürünlerin liste fiyatı payı', P('kitapPay.1'), 'pct', { min: 0, max: 1 })}
  ${fld('Kitap-kırtasiye paketi – %20 KDV’li ürünlerin liste fiyatı payı', P('kitapPay.2'), 'pct', { min: 0, max: 1, hint: 'Üç payın toplamı %100 olmalıdır.' })}
  <div class="fld"><label>Kitap-kırtasiye etkin KDV oranı (otomatik)</label><span class="o" data-p="derived.kdvKitap" data-f="pct2"></span><span class="unit"></span></div>
  ${fld('Kurumlar vergisi oranı', P('kvOrani'), 'pct', { min: 0, max: 1 })}
  ${fld('Geçmiş yıl zararı / teşvik mahsubu', P('kvMahsup'), 'num', { unit: 'TL' })}
  <div class="hint" style="margin:10px 0 4px"><b>Sabit kıymet amortismanı (yalnız kurumlar vergisi):</b> 253–255 alımları ücret hesabında ve vergi öncesi kârda alındığı yılın gideri olarak kalır; kurumlar vergisi matrahında ise yalnız amortisman indirilir (VUK md. 313 ve 315). Normal (eşit) amortisman; alındığı yıl için tam yıl amortisman ayrılır. Kıst amortisman yalnız binek otomobillerde uygulanır; binek otomobil alımı varsa ilk yıl amortismanını mali müşavirinizle gözden geçiriniz.</div>
  ${fld('Faydalı ömür – 253 Tesis, makine ve cihazlar', P('amortOmur253'), 'int', { unit: 'yıl', min: 1, max: 50, hint: 'VUK amortisman listesine göre varsayılan 10 yıl.' })}
  ${fld('Faydalı ömür – 254 Taşıtlar', P('amortOmur254'), 'int', { unit: 'yıl', min: 1, max: 50, hint: 'Varsayılan 5 yıl.' })}
  ${fld('Faydalı ömür – 255 Demirbaşlar', P('amortOmur255'), 'int', { unit: 'yıl', min: 1, max: 50, hint: 'Varsayılan 5 yıl.' })}
  ${fld('Demirbaş sınırı (VUK md. 313; aşmayan alım doğrudan gider yazılır)', P('vukSinir'), 'num', { unit: 'TL', min: 0, phf: 'ig.top.y26.sinirAnaliz', hint: `<span id="vukSinirNot"></span>` })}
  ${fld('Önceki yıllarda alınan demirbaşların bu yılki amortismanı', P('amortOnceki'), 'num', { unit: 'TL', min: 0, hint: 'İsteğe bağlıdır; boş bırakılırsa 0 kabul edilir. Kurumlar vergisi matrahından düşülür.' })}
 </div>
</div>
<div class="grid2">
 <div class="card"><h2>Personel ve bordro</h2>
  ${fld('SGK işçi payı (işsizlik dahil)', P('sgkIsci'), 'pct', { min: 0, max: 1 })}
  ${fld('SGK işveren payı – kadrolu (indirimli, işsizlik dahil)', P('sgkIsveren'), 'pct', { min: 0, max: 1 })}
  ${fld('SGK işveren payı – ders saat ücretli', P('sgkIsverenUcretli'), 'pct', { min: 0, max: 1 })}
  ${fld('Emekli çalışan – SGK işçi payı (SGDP)', P('sgkIsciEmekli'), 'pct', { min: 0, max: 1 })}
  ${fld('Emekli çalışan – SGK işveren payı (SGDP)', P('sgkIsverenEmekli'), 'pct', { min: 0, max: 1 })}
  ${fld('Damga vergisi oranı', P('damga'), 'pct', { min: 0, max: 1 })}
  ${fld('SGK tavanı (asgari brüt ücretin katı)', P('sgkTavanKat'), 'num', { unit: '×' })}
 </div>
 <div class="card"><h2>Ek ders ve ders saati sınırları</h2>
  ${ekTakvimTablo()}
  ${fld('Haftalık toplam ders saati üst sınırı – normal (ders)', P('saatMax1'), 'num', { unit: 'saat' })}
  ${fld('Haftalık toplam ders saati üst sınırı – istisnai (ders + nöbet, takviye vb.; İş Kanunu 45 saat)', P('saatMax2'), 'num', { unit: 'saat' })}
  ${fld('Haftalık ek ders saati üst sınırı', P('ekDersMax'), 'num', { unit: 'saat' })}
 </div>
</div>
<div class="bar">Gelir vergisi dilimleri (kümülatif matrah)</div>
<div class="tw"><table><thead><tr><th>Dilim</th><th class="inh">Oran</th><th class="inh">Üst sınır – ${YIL(0)}</th><th>Üst sınır – ${YIL(1)} (${S.params.dilimKurali === 'enflasyon' ? 'enflasyona' : 'asgari ücret artışına'} göre)</th><th>Sabit (${YIL(0)})</th><th>Sabit (${YIL(1)})</th></tr></thead><tbody>
${[0, 1, 2, 3, 4].map((i) => `<tr><td class="l">${i + 1}. dilim</td><td class="inc">${inp(`params.gvOran.${i}`, 'pct', { min: 0, max: 1 })}</td><td class="inc">${i < 4 ? inp(`params.gvLimit1.${i}`, 'num') : '<span class="o">—</span>'}</td><td class="n o">${i < 4 ? outc(`derived.lim2.${i}`, 'int') : '—'}</td><td class="n o">${outc(`derived.gvS.0.${i}`, 'int')}</td><td class="n o">${outc(`derived.gvS.1.${i}`, 'int')}</td></tr>`).join('')}
</tbody></table></div>
<p class="sub">${YIL(0)} üst sınırları <b>tahmindir</b>${yilSay(0) === Number(DEFAULTS.meta.butceYili) ? ` (yeniden değerleme oranı beklentisi: ${DEFAULTS.params.gvLimit1.slice(0, 4).map((x) => fmt(x, 'int')).join(' / ')})` : ''}; resmî dilimler açıklanınca güncelleyin. <span id="dilimKural"><b>${YIL(1)} sınırları</b> ${S.params.dilimKurali === 'enflasyon'
    ? `<b>enflasyona göre</b> hesaplanıyor: ${YIL(0)} sınırı × (1 + ${YIL(0)} enflasyon tahmini), küsurat atılarak iki anlamlı basamağa indirilir (ör. 242.877 → 240.000). <button class="btn sm noprint" data-act="dilim-kapat">Asgari ücret artışına göre hesapla</button>`
    : `<b>asgari ücret artışına göre</b> hesaplanıyor: ${YIL(0)} sınırı × (${YIL(1)} ÷ ${YIL(0)} asgari ücreti), 1.000’e yuvarlanır. <button class="btn sm noprint" data-act="dilim-enflasyon">Enflasyona göre hesapla</button>`}</span></p>
<!-- “Diğer giderler”in buradaki kopyası kaldırıldı; tablo yalnız üstteki “Bu yıl güncellenecekler”de -->
<details class="card"><summary>Bordro takvimi katsayıları (gelişmiş)</summary>
<p class="sub">Ek ödeme katsayısı: ek ders ve nöbet ödemesinin o ay hangi oranda yapıldığı (Şubat ve Haziran yarım, Temmuz–Ağustos yok). Ücretli ödeme: ders saat ücretli öğretmenlere o ay ödeme yapılıp yapılmadığı (Eylül–Haziran).</p>
<div class="tw"><table><thead><tr><th>Ay no</th><th>Ay</th><th class="inh">Ek ödeme katsayısı</th><th class="inh">Ücretli ödeme</th></tr></thead><tbody>
${Array.from({ length: 20 }, (_, i) => `<tr><td class="c">${i + 1}</td><td>${AYLAR[i % 12]} ${i < 12 ? 'Y' : 'Y+1'}</td><td class="inc">${inp(`params.ekKats.${i}`, 'num', { min: 0, max: 1 })}</td><td class="inc">${inp(`params.ucretli.${i}`, 'num', { min: 0, max: 1 })}</td></tr>`).join('')}
</tbody></table></div></details></details>`;
}

// ---------------------------------------------------------------- görünüm: Öğrenci
function viewOgr() {
  const basit = S.ui.ogrMod === 'basit';
  const head = `<div class="card noprint"><div class="row"><b>Giriş şekli:</b><button class="btn sm${basit ? '' : ' pri'}" data-act="ogr-ayrinti">Ayrıntılı giriş</button><button class="btn sm${basit ? ' pri' : ''}" data-act="ogr-basit">Basit giriş</button>
<span class="sub" style="margin:0"><b>Ayrıntılı:</b> her sınıf için dönem ve indirim adetleri ayrı ayrı girilir. <b>Basit:</b> sınıf başına toplam yenileme ve yeni kayıt; dönem dağılımı ve indirim adetleri okul geneli girilir, sınıflara uygulama dağıtır.</span></div></div>`;
  return head + '<div class="fatura-bilgi" data-yer="ogrenci"></div>' + (basit ? viewOgrBasit() : viewOgrAyrinti()) + mezunAlani() + viewCinsiyet() + viewMevcut();
}
// Ortaokulda kız ve erkek ayrı şube: seçenek kapalıyken hesap değişmez
function viewCinsiyet() {
  const o = (p, f) => outc(`cins.satir.${p}`, f);
  const rows = S.ogr.map((r, j) => (r.kademe !== 'Ortaokul' ? '' : `<tr><td class="l">${esc(r.ad)}</td><td class="n o">${outc(`og.${j}.R`)}</td>
<td class="inc">${inp(`ogr.${j}.kiz`, 'int', { g: 'cins', r: j, c: 0, min: 0 })}</td><td class="n o">${o(j + '.erkek', 'int')}</td><td class="n o">${outc(`og.${j}.sube`)}</td>
<td class="inc">${inp(`ogr.${j}.kizSube`, 'int', { g: 'cins', r: j, c: 1, min: 0, phf: `cins.satir.${j}.oneriKizSube` })}</td><td class="n o">${o(j + '.erkekSube', 'int')}</td>
<td class="n o">${o(j + '.kizBasi', 'd1')}</td><td class="n o">${o(j + '.erkekBasi', 'd1')}</td></tr>`)).join('');
  return `<div class="card" id="cins-kart"><h2>Ortaokulda kız ve erkek şubeleri</h2>
<div class="fld"><label>5.–8. sınıflarda kız ve erkek öğrenciler ayrı şubede</label>${sel('params.cinsiyetAyri', [[0, 'Hayır'], [1, 'Evet – kız ve erkek ayrı şube']], { t: 'sel-n' })}<span class="unit"></span></div>
<div class="cins-alan"><p class="sub">Her sınıfın kız öğrenci sayısını girin; erkek = toplam − kız. Hiç kız öğrencisi olmayan sınıfa 0 yazın.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Kız sayısı boş olan sınıfta kız ve erkek ayrı hesaplanmaz; o sınıfta hesap, seçenek kapalıymış gibi yapılır.</li><li>Şube sayısı yukarıdaki tablodaki toplamdır. Kız şube boşsa öğrenci oranıyla bulunur (gri sayı).</li><li>Şube kuralları (birleştirme, yeni şube, kapatma) ve öğrenci olasılıkları her cinsiyete ayrı uygulanır.</li><li>Kız ve erkek şubeleri birleştirilmez.</li><li>Norm Kadro’da “Ortaokul erkek şube” okutanı yazılan derslerin erkek şube saatleri o göreve gider (varsayılan: D. Eğitimi → D. Eğitimi Öğretmeni Erkek).</li></ul></details>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Toplam öğrenci</th><th class="inh">Kız öğrenci</th><th>Erkek öğrenci</th><th>Toplam şube</th><th class="inh">Kız şube</th><th>Erkek şube</th><th>Kız şube başı</th><th>Erkek şube başı</th></tr></thead><tbody>${rows}</tbody></table></div></div></div>`;
}
// Sınıf mevcudu (şube başı öğrenci): planın eğitim tarafındaki sonucu tek bakışta
function viewMevcut() {
  const o = (p, f) => outc(`senaryo.sinif.${p}`, f);
  const rows = S.ogr.map((r, j) => `<tr><td class="l">${esc(r.ad)}</td><td class="n o">${o(j + '.ogr', 'int')}</td><td class="n o">${o(j + '.sube', 'int')}</td><td class="n o"><b>${o(j + '.subeBasi', 'd1')}</b></td><td class="n o">${o(j + '.doluluk', 'pct0')}</td><td class="c o">${o(j + '.oneri', 'sen')}</td><td class="n o">${o(j + '.kuralSube', 'int')}</td><td class="n o">${o(j + '.kuralBasi', 'd1')}</td></tr>`).join('');
  return `<div class="card" id="mevcut-kart"><h2>Sınıf mevcutları</h2>
<p class="sub">Bir şubede kaç öğrenci olacağını gösterir. <b>Şube birleştirmek gideri azaltır ama sınıf mevcudunu yükseltir</b>; kararı iki rakama birlikte bakarak verin.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Son iki sütun, öneri (birleştirme ya da yeni şube) uygulanırsa şube sayısının ve mevcudun kaç olacağını gösterir.</li><li>Kapasite ve eşikler <a class="lnk" data-go="senaryo">Senaryolar</a> ekranındadır: kapasite ${fmt(E.N(S.params.subeKap), 'int')}, birleştirme eşiği ${fmt(E.N(S.params.subeBirles), 'int')}, kapatma eşiği ${fmt(E.N(S.params.subeKapat), 'int')} öğrenci.</li></ul></details>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Öğrenci</th><th>Şube</th><th>Sınıf mevcudu (şube başı öğrenci)</th><th>Doluluk (kapasiteye göre)</th><th>Durum</th><th>Öneri uygulanırsa şube</th><th>Öneri uygulanırsa sınıf mevcudu</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}
// Takviye ders yalnız ortaokulun son sınıfında; tek paket kipinde öbür sınıfların kutusu kapalı, 0 sayılır
const takviyeKapali = (i) => S.params.fiyatKurali !== 'kademe' && i !== E.takviyeSinifi(S.ogr);
function takviyeHucre(i, path, o) {
  if (!takviyeKapali(i)) return `<td class="inc">${inp(path, 'int', o)}</td>`;
  return `<td class="n ro tak-kapali" title="Takviye ders yalnız ortaokulun son sınıfında uygulanır">0</td>`;
}
function takviyeDisiHtml() {
  const a = (R.takviyeDisi || []);
  return a.length ? `<div class="msg w" id="takviyeDisiMsg"><b>Takviye ders yalnız ${esc(S.ogr[E.takviyeSinifi(S.ogr)] ? S.ogr[E.takviyeSinifi(S.ogr)].ad : '8. sınıf')} öğrencilerine uygulanır.</b> Kayıtlı çalışmada ${esc(a.join(', '))} sınıflarına takviye ders alan öğrenci yazılmış; bu adetler hesaba katılmıyor. <button class="btn" data-act="takviye-temizle">Bu adetleri sil</button></div>` : '';
}
function viewOgrBasit() {
  const rows = S.ogr.map((r, i) => `<tr><td class="l">${esc(r.ad)}</td><td>${esc(r.kademe)}</td><td class="c ro" title="Mevzuattan gelir (her kademenin ilk sınıfı); değiştirilemez">${r.giris ? '1 (evet)' : '0'}</td>
<td class="inc">${inp(`ogr.${i}.mevcut`, 'int', { g: 'ob', r: i, c: 1 })}</td><td class="inc">${inp(`basit.yenTop.${i}`, 'int', { g: 'ob', r: i, c: 2 })}</td><td class="n o">${outc(`og.${i}.K`)}</td><td class="inc">${inp(`basit.yeniTop.${i}`, 'int', { g: 'ob', r: i, c: 3 })}</td>
<td class="n o"><b>${outc(`og.${i}.R`)}</b></td><td class="inc">${inp(`ogr.${i}.sube`, 'int', { g: 'ob', r: i, c: 4 })}</td><td class="n o">${outc(`og.${i}.T`, 'd1')}</td>${takviyeHucre(i, `ogr.${i}.takviyeAlan`, { g: 'ob', r: i, c: 5 })}</tr>`).join('');
  const sm = (k) => outc('V.ogSum.' + k);
  const dg = (key, lab) => `<tr><td class="l">${lab}</td>${[0, 1, 2, 3, 4].map((p) => `<td class="inc">${inp(`basit.${key}.${p}`, 'pct', { g: key, r: 0, c: p, min: 0, max: 1 })}</td>`).join('')}<td class="n o">${outc('V.basit.' + key, 'p100')}</td></tr>`;
  const ad = (lab, k, hint) => fld(lab, 'basit.adet.' + k, 'int', { unit: 'öğrenci', hint });
  return `${takviyeDisiHtml()}<div class="card"><h2>Öğrenci ve şube planı (basit giriş)</h2>
<p class="sub">Her sınıf için <b>yenileyecek</b> ve <b>yeni kayıt</b> toplamını girin; kayıt dönemlerine dağılım ve indirim adetleri aşağıdaki okul geneli değerlerden hesaplanıp sınıflara dağıtılır. Excel’den blok yapıştırabilirsiniz.</p>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Kademe</th><th class="inh">Giriş sınıfı</th><th class="inh">Bu sınıfa geçecek mevcut öğrenci</th><th class="inh">Yenileyecek (toplam)</th><th>Zayiat</th><th class="inh">Yeni kayıt (toplam)</th><th>TOPLAM ÖĞRENCİ</th><th class="inh">Şube sayısı</th><th>Şube başı öğrenci</th><th class="inh">Takviye ders alan öğrenci</th></tr></thead>
<tbody>${rows}<tr class="tot"><td>TOPLAM</td><td></td><td></td><td class="n">${sm('mevcut')}</td><td class="n">${sm('J')}</td><td class="n">${sm('K')}</td><td class="n">${sm('Q')}</td><td class="n">${outc('ogrToplam')}</td><td class="n">${outc('subeToplam')}</td><td></td><td class="n">${sm('takviyeAlan')}</td></tr></tbody></table></div></div>
<div class="grid2"><div class="card"><h2>Kayıt dönemlerine dağılım (okul geneli)</h2>
<p class="sub">Yenileyecek ve yeni kayıt öğrencilerin hangi dönemde kaydolacağına ilişkin beklenen oranlar; her satırın toplamı %100 olmalıdır.</p>
<div class="tw"><table><thead><tr><th></th>${S.params.donem.map((d, p) => `<th class="inh">${p + 1}. dönem<br><small>indirim ${fmt(E.N(d.indirim), 'pct0')}<span data-indbaslik="d${p}"></span></small></th>`).join('')}<th>Toplam</th></tr></thead><tbody>${dg('dagYen', 'Yenileme')}${dg('dagYeni', 'Yeni kayıt')}</tbody></table></div></div>
<div class="card"><h2>İndirim ve muafiyet adetleri (okul geneli)</h2>
${ad('Kardeşi ile kayıtlı öğrenci', 'kardes')}${ad('Okul personeli çocuğu', 'personelCocuk')}${ad('İdari personel çocuğu', 'idariCocuk')}${ad('Peşin ödeyen öğrenci', 'pesin')}${ad('Burslu öğrenci', 'burslu')}
${fld('Ortalama burs oranı', 'basit.bursOran', 'pct', { min: 0, max: 1 })}${ad('Muaf öğrenci (%3 kontenjan)', 'muaf', 'Adetler sınıflara öğrenci sayısıyla orantılı dağıtılır. Sınıf bazında farklı girmek için Ayrıntılı girişe geçin.')}</div></div>`;
}
function viewOgrAyrinti() {
  const th = (t, c) => `<th class="${c || ''}">${t}</th>`;
  const rows = S.ogr.map((r, i) => {
    const I = (path, t, c, o) => `<td class="inc">${inp(`ogr.${i}.${path}`, t, Object.assign({ g: 'ogr', r: i, c }, o || {}))}</td>`;
    return `<tr><td class="l">${esc(r.ad)}</td><td>${esc(r.kademe)}</td>
 <td class="c ro" title="Mevzuattan gelir (her kademenin ilk sınıfı); değiştirilemez">${r.giris ? '1 (evet)' : '0'}</td>${I('mevcut', 'int', 1)}
 ${[0, 1, 2, 3, 4].map((j) => I(`yen.${j}`, 'int', 2 + j)).join('')}
 <td class="n o">${outc(`og.${i}.J`)}</td><td class="n o">${outc(`og.${i}.K`)}</td>
 ${[0, 1, 2, 3, 4].map((j) => I(`yeni.${j}`, 'int', 9 + j)).join('')}
 <td class="n o">${outc(`og.${i}.Q`)}</td><td class="n o"><b>${outc(`og.${i}.R`)}</b></td>
 ${I('sube', 'int', 16)}<td class="n o">${outc(`og.${i}.T`, 'd1')}</td>
 ${I('kardes', 'int', 18)}${I('personelCocuk', 'int', 19)}${I('idariCocuk', 'int', 20)}${I('pesin', 'int', 21)}${I('burslu', 'int', 22)}${I('bursOran', 'pct', 23, { min: 0, max: 1 })}${I('muaf', 'int', 24)}${I('etutAlan', 'int', 25)}${takviyeHucre(i, `ogr.${i}.takviyeAlan`, { g: 'ogr', r: i, c: 26 })}</tr>`;
  }).join('');
  const sm = (k) => outc('V.ogSum.' + k);
  return `${takviyeDisiHtml()}<div class="card"><h2>Öğrenci ve şube planı</h2>
<p class="sub">Yeşil hücreler girdidir. Excel’den blok kopyalayıp bir hücreye yapıştırabilirsiniz (çok satır / sütun otomatik dağılır). <b>Etüt alan</b> boş bırakılırsa otomatik: etüt ücreti uygulanan sınıfta tüm öğrenciler, uygulanmayan sınıfta 0. Muaf öğrenciler yemek dahil tüm ücretlerden muaftır.</p>
<div class="tw st sbt s1"><table id="tblogr"><thead>
<tr class="g"><th rowspan="2">Sınıf</th><th rowspan="2">Kademe</th><th rowspan="2" class="inh">Giriş sınıfı</th><th rowspan="2" class="inh">Bu sınıfa geçecek mevcut öğrenci</th><th colspan="5" class="inh">Yenileme (kayıt dönemine göre)</th><th rowspan="2">Yenileme toplam</th><th rowspan="2">Zayiat</th><th colspan="5" class="inh">Yeni kayıt (kayıt dönemine göre)</th><th rowspan="2">Yeni kayıt toplam</th><th rowspan="2">TOPLAM ÖĞRENCİ</th><th rowspan="2" class="inh">Şube sayısı</th><th rowspan="2">Şube başı öğrenci</th><th rowspan="2" class="inh">Kardeşi ile kayıtlı</th><th rowspan="2" class="inh">Okul personeli çocuğu</th><th rowspan="2" class="inh">İdari personel çocuğu</th><th rowspan="2" class="inh">Peşin ödeyen</th><th rowspan="2" class="inh">Burslu öğrenci</th><th rowspan="2" class="inh">Ortalama burs oranı</th><th rowspan="2" class="inh">Muaf öğrenci (%3 kontenjan)</th><th rowspan="2" class="inh">Etüt alan öğrenci</th><th rowspan="2" class="inh">Takviye ders alan öğrenci</th></tr>
<tr class="g">${[1, 2, 3, 4, 5].map((j) => th(j + '. dönem', 'inh')).join('')}${[1, 2, 3, 4, 5].map((j) => th(j + '. dönem', 'inh')).join('')}</tr></thead>
<tbody>${rows}
<tr class="tot"><td>TOPLAM</td><td></td><td></td><td class="n">${sm('mevcut')}</td>${[0, 1, 2, 3, 4].map((j) => `<td class="n">${sm('yen.' + j)}</td>`).join('')}<td class="n">${sm('J')}</td><td class="n">${sm('K')}</td>${[0, 1, 2, 3, 4].map((j) => `<td class="n">${sm('yeni.' + j)}</td>`).join('')}<td class="n">${sm('Q')}</td><td class="n">${outc('ogrToplam')}</td><td class="n">${outc('subeToplam')}</td><td class="n">${R && R.subeToplam ? '' : ''}</td><td class="n">${sm('kardes')}</td><td class="n">${sm('personelCocuk')}</td><td class="n">${sm('idariCocuk')}</td><td class="n">${sm('pesin')}</td><td class="n">${sm('burslu')}</td><td></td><td class="n">${sm('muaf')}</td><td class="n">${sm('etutAlan')}</td><td class="n">${sm('takviyeAlan')}</td></tr>
</tbody></table></div></div>`;
}

// ---------------------------------------------------------------- görünüm: Personel
const AY_EYLUL = ['Ekim', 'Kasım', 'Aralık', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos'];
function viewPers() {
  const SIN = S.params.sinif.map((s) => s.ad);
  const rows = S.personel.map((p, i) => {
    const ks = (c) => (c >= 14 ? c + S.params.gorevDisi.length : c);      // ders dışı görev sütunları takviye saatinden sonradır: sonraki sütunların sırası kayar (yapıştırma)
    const I = (path, t, c, o) => `<td class="inc">${inp(`personel.${i}.${path}`, t, Object.assign({ g: 'pers', r: i, c: ks(c) }, o || {}))}</td>`;
    const Sx = (path, opts, c) => `<td class="inc">${sel(`personel.${i}.${path}`, opts, { g: 'pers', r: i, c: ks(c) })}</td>`;
    const bl = p.belge && !E.blank(p.ad);
    return `<tr data-rc="pers.${i}.sev"><td class="c" style="white-space:nowrap">${i + 1}<input type="checkbox" class="persSec noprint" data-pid="${esc(p.id)}" aria-label="${i + 1}. satırı seç" title="Satırı seç"${PERS_SEC.has(p.id) ? ' checked' : ''}>${bosPersonelSatiri(p) ? '' : `<button type="button" class="pf-s noprint" data-pt="-1" data-i="${i}" title="Satırı bir yukarı taşı" aria-label="${i + 1}. satırı yukarı taşı">↑</button><button type="button" class="pf-s noprint" data-pt="1" data-i="${i}" title="Satırı bir aşağı taşı" aria-label="${i + 1}. satırı aşağı taşı">↓</button>`}</td>${I('ad', 'text', 0, { belge: bl && p.ad === p.belge.ad })}${Sx('sinif', SIN, 1)}<td class="inc"><select class="in" data-path="personel.${i}.gorev" data-t="sel" data-g="pers" data-r="${i}" data-c="2"></select></td>
<td class="o">${outc(`pers.${i}.grup`, 'txt')}</td><td class="o c">${outc(`pers.${i}.hesap`, 'txt')}</td>
${Sx('tur', ['Kadrolu', 'Ders Saat Ücretli'], 5)}${Sx('dagitim', E.DAG_LIST, 6)}${I('pay.0', 'num', 7, { min: 0, max: 100 })}${I('pay.1', 'num', 8, { min: 0, max: 100 })}${I('pay.2', 'num', 9, { min: 0, max: 100 })}
${I('maasaDahil', 'num', 10, { min: 0, max: 60 })}${I('ekDers', 'num', 11, { min: 0, max: 60 })}${I('nobet', 'num', 12, Object.assign({ min: 0, max: 60 }, bl ? { phf: `pers.${i}.nobetOneri`, belge: true } : {}))}${I('takviyeSaat', 'num', 13, { min: 0, max: 60 })}${S.params.gorevDisi.map((g, k) => `<td class="inc">${inp(`personel.${i}.gorevSaat.${g.id}`, 'num', { g: 'pers', r: i, c: 14 + k, min: 0, max: 40 })}</td>`).join('')}
<td class="n o">${outc(`pers.${i}.O`, 'z')}</td><td class="n o">${outc(`pers.${i}.P`, 'z')}</td><td class="c o">${outc(`pers.${i}.zamAyi`, 'txt')}</td>
${I('mevcutNet', 'num', 17, bl ? { phf: `pers.${i}.netOneri`, belge: true } : {}).replace('</td>', `<span class="o kiraNet" data-p="pers.${i}.kiraNetYazi" data-f="txt" title="Kira brüte dahil seçildi: yazdığınız net maaş kira dahil sayılır; hesapta mevcut kira düşülmüş tutar kullanılır. Yazdığınız rakam değişmez."></span></td>`)}<td class="n o"><span class="o" data-p="pers.${i}.S" data-f="z" data-saat="${i}"></span></td><td class="n o"><span class="o" data-p="pers.${i}.T" data-f="z" data-saat="${i}"></span></td>
${I('ucretliSaat', 'num', 20)}${I('ozelEkDers', 'num', 21)}${I('digerEk', 'num', 22)}
<td class="n o"><b>${outc(`pers.${i}.Y`, 'z')}</b></td><td class="o" style="white-space:normal;min-width:260px;font-size:12px">${outc(`pers.${i}.uyari`, 'txt')} <button class="btn sm noprint netOnay" style="display:none" data-act="net-onay" data-i="${i}" title="Yazılı net Aralık maaşıdır; uyarıyı kaldır">Doğru</button></td>${Sx('emekli', ['Emekli'], 25)}<td class="inc adv">${sel(`personel.${i}.zamAyiOverride`, AYLAR, { g: 'pers', r: i, c: ks(26) })}</td><td class="inc adv">${sel(`personel.${i}.zamSayisiOverride`, ['Tek zam', 'İki zam'], { g: 'pers', r: i, c: ks(27) })}</td><td class="inc adv">${inp(`personel.${i}.yeniNetOverride`, 'num', { g: 'pers', r: i, c: ks(28) })}</td><td class="inc adv">${inp(`personel.${i}.sonrakiNetOverride`, 'num', { g: 'pers', r: i, c: ks(29) })}</td>
${I('kira', 'num', 30, { min: 0 })}${Sx('kiraAy', AYLAR, 31)}${Sx('kiraBrut', ['Brüte dahil', 'Brüte dahil değil'], 32)}<td class="n o">${outc(`pers.${i}.kiraBY`, 'z')}</td>${Sx('basAy', AY_EYLUL, 34)}${I('calismaOran', 'pct', 35, { min: 0, max: 1 })}${Sx('odenek', ['Var', 'Yok'], 36)}<td class="n o">${outc(`pers.${i}.odenek.maliyet`, 'z')}</td><td class="inc adv">${inp(`personel.${i}.odenekTutar`, 'num', { g: 'pers', r: i, c: ks(38), min: 0 })}</td><td class="inc adv">${sel(`personel.${i}.odenekOran`, [[1, '%100'], [0.75, '%75'], [0.5, '%50']], { g: 'pers', r: i, c: ks(39), t: 'sel-n' })}</td></tr>`;
  }).join('');
  return `${ikPersKartHtml()}<div id="kadroKarsi"></div><div class="card"><h2>Personel listesi (isim bazında, ${S.personel.length} satır)</h2>
<p class="sub">Her personel bir satırdır. Ad, personel sınıfı, görev, çalışma türü, <b>haftalık</b> ders saatleri ve mevcut net maaş girilir; yıllık işveren maliyeti kendiliğinden hesaplanır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Personel sınıfı</b> zam ayını ve artış oranını belirler. <b>Görev</b> listesi sınıfa göre süzülür (Norm Kadro görev tablosundan).</li><li><b>Maaşa dahil ders saati</b> – kadroluda: MEB sözleşmesindeki temel ücrete dahil ders saati (ör. 20 + 20 usulünde 20). Ders saat ücretlide: derse girdiği saat; saat ücretiyle ödenir.</li><li><b>Ek ders saati</b>: maaşa dahil saatin üstünde girdiği ders (çizelgedeki dersler, etüt dahil). Kadroluda da ücretlide de ek ders ücretiyle ödenir.</li><li><b>Nöbet</b>: haftalık nöbet saati; ek ders ücretiyle ödenir.</li><li><b>Takviye ders saati</b>: takviye ders saat ücretiyle ödenir (Varsayımlar; boşsa ek ders ücreti). Maliyeti Takviye Ders kalemine yazılır.</li><li><b>Toplam ders saati</b> = maaşa dahil + ek ders + nöbet + takviye. 40 / 45 saat sınırına nöbet dahildir.</li><li><b>Ek ders saati (ödenen)</b> = ek ders + nöbet. Ek ders sınırı bu toplama bakar.</li><li><b>Maliyet dağıtımı</b> boşsa görevin varsayılanı kullanılır. Kademe yüzdeleri doluysa onlar önce gelir.</li><li><b>İstisnai zam:</b> Gelişmiş sütunlardan o kişinin <i>zam ayını</i> (ör. Ocak) seçin. <i>${YIL(0)} net maaş</i> bu ayda, <i>${YIL(1)} net maaş</i> 12 ay sonra (ör. Ocak ${YIL(1)}) devreye girer.</li><li><b>Ders saat ücretli</b> öğretmende girilen ders saati net ücreti bugünkü ücrettir. Zam ayında personel sınıfının artış oranıyla artar; 12 ay sonra bir kez daha artar.</li><li>Ücretlinin yeni saat ücretleri ${YIL(0)} / ${YIL(1)} net maaş sütunlarında “/saat” ile görünür. Gelişmiş sütunlarda elle yazılan tutar saat ücretidir.</li><li><b>Çalışma oranı:</b> net maaş TAM zamanlı karşılığı yazılır; program orana göre böler. Kişinin eline geçen tutarı yazdıysanız oranı %100 bırakın.</li><li>Çalışma türünde kullanılmayan alanlar gri ve kapalıdır (ücretlide mevcut net maaş; kadroluda ders saati ücreti). İçlerindeki eski değer silinmez, hesaba girmez.</li></ul></details>
<div class="row noprint"><span>Varsayılan maaşa dahil ders saati</span><span style="display:inline-block;width:70px">${inp('ui.maasaDahilVars', 'int', { min: 0, max: 40 })}</span><button class="btn sm" data-act="pers-brans-bos">Boş ders saatlerini ders planından doldur</button><button class="btn sm" data-act="pers-brans-tum">Tüm ders saatlerini yeniden dağıt</button><button class="btn sm" data-act="pers-10">＋ 10 satır ekle</button><button class="btn warn sm" data-act="pers-temizle">Personel tablosunu temizle</button><span id="persMsg" class="okc"></span></div>${persGeriHtml()}
${S.personel.some((p) => p.belge && !E.blank(p.ad)) ? '<p class="sub"><span class="belgeyazi">Mavi</span> satırlar muhtasar beyannamesinden kendiliğinden eklendi (kısaltılmış adla). Personel sınıfını ve görevi seçin; doğru net maaşı mavi sayının üzerine yazın.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Mevcut net maaş alanı boşsa beyannamedeki <b>gerçek net</b> kullanılır ve mavi görünür.</li><li>Gerçek net = brüt − SGK işçi payı − kesilen gelir ve damga vergisi; ek ödemeler dahildir.</li><li><b>Beyanname neti toplamdır</b> (temel ücret + ek ders + yan haklar). Ek ders saatini ya da diğer ek ödemeyi ayrıca giriyorsanız mevcut net maaşı ek derssiz yazın; yoksa ek ders iki kez sayılır (satırda uyarı çıkar).</li><li>Eksik gün varsa 30 güne tamamlanır; kısmi süreli çalışanda tamamlanmaz.</li></ul></details>' : ''}<p class="sub noprint"><b>Kolay giriş:</b> görev seçilince boş olan personel sınıfı, çalışma türü ve maaşa dahil ders saati kendiliğinden dolar. Yukarıdaki düğmeler ders saatlerini ders planından dağıtır.</p><details class="ayr noprint"><summary>Ayrıntılar</summary><ul><li>Maaşa dahil ders saati yalnız kadrolu eğitim personelinde kendiliğinden dolar.</li><li>Düğmeler, görevin ders planındaki haftalık saatini o görevdeki öğretmenlere eşit dağıtır.</li><li>Kadroluda önce maaşa dahil saat dolar, kalanı ek ders olur. Ücretlide hepsi maaşa dahil saattir.</li><li>Farklı olanı elle düzeltin.</li></ul></details>
<p class="sub noprint" id="oranNot"><b>Çalışma oranı</b> yazdığınız kişide: Net maaş TAM zamanlı karşılığı yazılır; program orana göre böler. Kişinin eline geçen tutarı yazdıysanız oranı %100 bırakın.</p>
<label class="noprint" style="font-size:13px"><input type="checkbox" id="advp"> Gelişmiş sütunlar: zam ayını, zam sayısını (tek / iki zam), ${YIL(0)} / ${YIL(1)} net maaşı kişiye özel elle yaz (boşsa sınıfa göre otomatik)</label>
<div class="tw st sbt s2" style="max-height:72vh"><table id="tblpers"><thead><tr><th>#</th><th class="inh">Ad soyad</th><th class="inh">Personel sınıfı</th><th class="inh">Görev / branş</th><th>Grup</th><th>Muhasebe hesabı</th><th class="inh">Çalışma türü</th><th class="inh">Maliyet dağıtımı</th><th class="inh">Anaokulu %</th><th class="inh">İlkokul %</th><th class="inh">Ortaokul %</th><th class="inh">Maaşa dahil ders saati (Haftalık)</th><th class="inh">Ek ders saati (Haftalık)</th><th class="inh">Nöbet (Haftalık)</th><th class="inh">Takviye ders saati (Haftalık)</th>${S.params.gorevDisi.map((_, k) => `<th class="inh" title="Ders dışı görev: kişinin bu görevdeki haftalık saati. Görev adı ve kaç ek ders ücreti sayıldığı, tablonun altındaki listeden gelir."><div class="thust">Ders dışı görev</div>${outc(`ekDers.gorevler.${k}.baslik`, 'txt')}</th>`).join('')}<th>Toplam ders saati (Haftalık)</th><th title="Ek ders + nöbet: ek ders ücretiyle ödenen saat">Ek ders saati (Haftalık, nöbet dahil)</th><th>Zam ayı</th><th class="inh">MEVCUT NET MAAŞ</th><th>${YIL(0)} net maaş</th><th>${YIL(1)} net maaş</th><th class="inh"><div class="thust">Mevcut tutarlar (program enflasyonla artırır)</div>Ücretli: ders saati net ücreti</th><th class="inh"><div class="thust">Mevcut tutarlar (program enflasyonla artırır)</div>Kişiye özel ek ders ücreti (Merkezi Zümre vb.)</th><th class="inh" title="Ek ders ay katsayısıyla ödenir. Kadroluda: Şubat ve Haziran yarım, Temmuz ve Ağustos yok, diğer aylar tam (yılda 9 aylık tutar). Ders saat ücretlide: Eylül–Haziran tam (yılda 10 aylık tutar).">Diğer aylık ek ödeme (Temmuz–Ağustos hariç)</th><th>YILLIK İŞVEREN MALİYETİ</th><th>Kontrol ve uyarılar</th><th class="inh" title="Emekli çalışanda SGK işçi ve işveren payı, Varsayımlar'daki emekli oranlarıyla hesaplanır.">Emekli mi?</th><th class="adv inh">Zam ayı (elle)</th><th class="adv inh" title="Boş: zam ayına göre (Eylül–Aralık tek zam, Ocak–Ağustos iki zam). Tek zam: bütçe döneminde yalnız zam ayında bir artış (ör. D. Eğitimi personeli Ocak + Tek zam). Elle yazılan net maaş her şeyin üstündedir.">Zam sayısı (elle)</th><th class="adv inh">${YIL(0)} net maaş (elle)</th><th class="adv inh">${YIL(1)} net maaş (elle)</th><th class="inh" title="Kurumun bugün ödediği aylık kira (bütçe yılından önceki Aralık). Beyannameden gelen net maaş önerisinden düşülür.">Aylık kira (mevcut, kurum öder)</th><th class="inh" title="${S.params.giderYontem === 'endeks' ? 'Kira bu ayda, önceki 12 ayın aylık enflasyonuyla (yıllık oranlar aylık bileşik artışa çevrilir) artar; 12 ay sonra yeniden.' : 'Kira bu ayda, önceki 12 ayın enflasyon tahminleriyle (her yılın oranı ÷ 12) artar; 12 ay sonra yeniden.'}">Kira artış ayı</th><th class="inh" title="Brüte dahil: kira bordroda ödenir, SGK ve vergiyle brütleşir. Dahil değil: ödenen kira aynen gider olur.">Kira brüte dahil mi?</th><th>${YIL(0)} kira (12 ay)</th><th class="inh" title="Bütçe dönemi içinde sonradan başlayan personelin başladığı ay. Önceki aylarda maaşı ve SGK’sı hesaplanmaz; norm kadroda çalıştığı ay kadar sayılır. Boş: bütün yıl.">Başladığı ay (yıl içinde başlayan)</th><th class="inh" title="Yarım zamanlı çalışanın oranı (ör. %50). Net maaşı tam çalışmanın karşılığı olarak yazın; ödenen maaş ve norm kadrodaki sayısı bu oranla bulunur. Ek ders, nöbet ve diğer ek ödeme yazıldığı gibi kalır. Boş: tam.">Çalışma oranı (%)</th><th class="inh" title="Hazırlık ödeneği (Varsayımlar). Boş: kadrolu eğitim personeline kendiliğinden; ders saati ücretliye ve öbür gruplara yok. Var / Yok ile kişi bazında değişir.">Hazırlık ödeneği</th><th>${DONEM(0)} hazırlık ödeneği maliyeti</th><th class="adv inh" title="Boş: Varsayımlar’daki tutar. Bu yılın net tutarıdır; artış ayrıca uygulanır.">Hazırlık ödeneği tutarı (net, elle)</th><th class="adv inh" title="Yıl içinde göreve başlayana ödenen oran. Boş: %100.">Hazırlık ödeneği oranı</th></tr></thead>
<tbody>${rows}<tr class="tot"><td></td><td>TOPLAM</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('personelToplam.MD')}</td><td class="n">${outc('personelToplam.ED')}</td><td class="n">${outc('personelToplam.NB')}</td><td class="n">${outc('personelToplam.N')}</td>${S.params.gorevDisi.map((_, k) => `<td class="n">${outc(`ekDers.gorevler.${k}.saat`, 'z')}</td>`).join('')}<td class="n">${outc('personelToplam.O')}</td><td class="n">${outc('personelToplam.P')}</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('personelToplam.Y')}</td><td>${outc('personelToplam.kisi', 'int')} kişi</td><td></td><td class="adv"></td><td class="adv"></td><td class="adv"></td><td class="adv"></td><td></td><td></td><td></td><td class="n">${outc('personelToplam.kira', 'z')}</td><td></td><td></td><td></td><td class="n">${outc('odenek.maliyet', 'z')}</td><td class="adv"></td><td class="adv"></td></tr></tbody></table></div></div>${IK_KIP ? '' : gorevDisiKartHtml()}`;
}

// ---------------------------------------------------------------- görünüm: Norm Kadro
function planSecenek(j) { const n = PLAN_LIB_DATA.lib[String(j)].planlar.map((x) => x[0]); return j === 5 ? n.concat([PLAN_LIB_DATA.kendiAd]) : n; }
function viewNorm() {
  const G = S.norm.gorevler, DAG = E.DAG_LIST.concat(['Branş saatleri', 'Ortaokul erkek', 'Ortaokul erkek dışı']), PLB = PLAN_LIB_DATA, O5 = PLB.okul5, NCRS = PLB.courses.length;
  // ---- tek tablo: plan seçim tablosu kalktı; değiştirilebilen saatler yeşil hücrede (PLB.sinir)
  const duzenlenir = (j, i) => (PLB.sinir && PLB.sinir[String(j)] || []).some((x) => x[0] === i);
  // ---- 2) etkin program + okutan atamaları (tek tablo; son 5 satır yedek)
  const okut = (i, k, cc) => `<td class="inc"><select class="in" data-path="norm.cizelge.${i}.${k}" data-t="sel" data-g="cz" data-r="${i}" data-c="${cc}" data-okutan="${i}.${k}"></select></td>`;
  const KOL = dersKol(), kd = (k, i) => duzenlenir(kolSinif(k), i);      // sınıf sütunları (Anasınıfı yaş ayrımı açıksa 0 yerine y0, y1, y2 – app_ozel.js)
  const prog = S.norm.cizelge.map((cz, i) => {
    const plan = i < NCRS;
    const ders = plan ? `<td>${esc(PLB.courses[i])}</td>` : `<td class="inc">${inp(`norm.cizelge.${i}.ders`, 'text', { g: 'cz', r: i, c: 0 })}</td>`;
    const saat = KOL.map((j, c) => {
      const y = kolPlan(j);
      if (!plan) return `<td class="inc">${y ? inp(`norm.yas.yedek.${yasNo(j)}.${i}`, 'num', { g: 'cz', r: i, c: 4 + c, min: 0, max: 20, phf: `${y}.saat.${i}` }) : inp(`norm.cizelge.${i}.saat.${j}`, 'num', { g: 'cz', r: i, c: 4 + c, min: 0, max: 20 })}</td>`;
      // gri (belgedeki) saat de değiştirilebilir; boşsa belgedeki saat, farklıysa açık sarı + Eğitim Birimi uyarısı
      if (!kd(j, i)) return `<td class="inc gri">${inp(`${kolYol('ozel', j)}.${i}`, 'num', { g: 'pd', r: i, c, phf: y ? `${y}.eff.${i}` : `plan.taban.${j}.${i}` }).replace('class="in', 'class="in pdoz')}</td>`;
      return `<td class="inc">${inp(`${kolYol('duz', j)}.${i}`, 'num', { g: 'pd', r: i, c, phf: y ? `${y}.eff.${i}` : `plan.eff.${j}.${i}` }).replace('class="in', 'class="in pdin')}</td>`;
    }).join('');
    // İngilizce iki ayrı satır: Türk öğretmen ve Native öğretmen
    // ayrı girilir, altında salt okunur toplam. Veri yapısı değişmez (toplam ders planında, Native S.norm.native'de): app_norm.js
    if (i === 6) {
      const nOk = (k, cc) => `<td class="inc${k === 'okutan3E' ? ' cins-alan' : ''}"><select class="in" data-path="norm.native.${k}" data-t="sel" data-g="cz" data-r="N" data-c="${cc}" data-okutan="N.${k}"></select></td>`;
      const nSaat = KOL.map((j, c) => `<td class="inc">${inp(kolPlan(j) ? `norm.yas.native.${yasNo(j)}` : `norm.native.saat.${j}`, 'num', Object.assign({ g: 'nat', r: 0, c, min: 0, max: 20 }, kolPlan(j) ? { phf: `${kolPlan(j)}.native` } : {})).replace('class="in', 'class="in natin')}</td>`).join('');
      const tSaat = KOL.map((j, c) => `<td class="inc${kd(j, 6) ? '' : ' gri'}">${ingTurkInp(j, c)}</td>`).join('');
      return `<tr class="ingTurk"><td>İngilizce – Türk öğretmen</td>${okut(i, 'okutan1', 1)}${okut(i, 'okutan2', 2)}${okut(i, 'okutan3', 3)}${okut(i, 'okutan3E', 13).replace('<td class="inc">', '<td class="inc cins-alan">')}${tSaat}<td class="n o">${outc(`norm.cizelge.${i}.M`, 'int')}</td></tr>`
        + `<tr class="natRow"><td>İngilizce – Native öğretmen</td>${nOk('okutan1', 1)}${nOk('okutan2', 2)}${nOk('okutan3', 3)}${nOk('okutan3E', 13)}${nSaat}<td class="n o">${outc('norm.nativeM', 'int')}</td></tr>`
        + `<tr class="ingTop"><td title="Türk + Native; ders planı sınırları bu toplama bakar"><i>İngilizce toplam (bilgi)</i></td><td></td><td></td><td></td><td class="cins-alan"></td>${KOL.map((j) => `<td class="c o">${outc(kolPlan(j) ? `${kolPlan(j)}.eff.6` : `plan.eff.${j}.6`, 'int')}</td>`).join('')}<td class="n o"><span data-ingtopm></span></td></tr>`;
    }
    return `<tr>${ders}${okut(i, 'okutan1', 1)}${okut(i, 'okutan2', 2)}${okut(i, 'okutan3', 3)}${okut(i, 'okutan3E', 13).replace('<td class="inc">', '<td class="inc cins-alan">')}${saat}<td class="n o">${outc(`norm.cizelge.${i}.M`, 'int')}</td></tr>`;
  }).join('');
  const headCls = KOL.map((j) => [S.ogr[kolSinif(j)], j]).map(([o, j]) => (kolPlan(j) ? th(esc(kolAd(j))) : j === 5 ? `<th class="inh" style="min-width:150px">${esc(o.ad)}<br>${sel('norm.plan.secim.5', planSecenek(5), { g: 'pl', r: 5, c: 0 })}</th>` : th(esc(o.ad)))).join('');
  const lim = (j) => (PLB.sinir && PLB.sinir[String(j)] || []).map(([r, a, u]) => `${PLB.courses[r].replace(/ \(.*$/, '')} ${a}–${u}`).join(', ');
  const plan = `<div class="card"><h2>Ders planı ve okutan atamaları (her sınıfta haftalık toplam 40 saat)</h2>
<div id="ortakFarkMsg"></div><p class="sub">2027-28 Ders Saatleri Planlaması. Saatler belgedeki gibi gelir; <b>yeşil hücreler</b> izin verilen aralıkta değiştirilir. Okutan sütunlarında dersi veren görevi seçin. Norm kadro bu tablodan hesaplanır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Boş hücre belgedeki saati kullanır; silik sayı o saattir. Hücreyi boşaltınca belgedeki saate döner.</li><li>Öbür saatler de değiştirilebilir. Eğitim Birimi ortak saatlerinden ya da izin verilen aralıktan farklı her hücre <b>açık sarı</b> görünür ve uyarı çıkar; hesap yeni saatle yapılır.</li><li><b>Anasınıfı:</b> ${lim(0)}. İngilizceye eklenen her saat Okul öncesi eğitim programından kendiliğinden düşer.</li><li><b>1.–4. sınıf:</b> ${[1, 2, 3, 4].map((j) => `${j}. sınıf ${lim(j)}`).join('; ')}. Ek saat önce Oyun ve Fiziki Etkinlikler’den düşer; o yoksa ek verilen Türkçe’den düşer. Toplam 40 kalır.</li><li><b>5. sınıf:</b> program sütun başından seçilir: İngilizce Hazırlık 1–3, Akademik + İngilizce, Akademik + Atölyeler ya da Okul Programı.</li><li>5. sınıfta beş akademik ders izin verilen aralıkta değiştirilebilir: ${lim(5)}. Okul Programı’nda: ${O5.rows.map((r, k) => `${PLB.courses[r].replace(/ \(.*$/, '')} ${O5.alt[k]}–${O5.ust[k]}`).join(', ')}.</li><li><b>6.–8. sınıf:</b> 1. Program gelir. 2. Program’dan farklı olan dersler iki programın saatleri arasında değiştirilebilir.</li><li>5.–8. sınıfta toplam 40 değilse uyarı çıkar.</li><li><b>İngilizce:</b> Türk öğretmenin ve Native öğretmenin saatleri ayrı satırlara yazılır. Altındaki <i>İngilizce toplam</i> ikisinin toplamıdır ve ders planındaki İngilizce saatidir; izin verilen aralık ve 40 saat bu toplama bakar.</li><li>Türk öğretmen hücresi boşsa belgedeki İngilizce saatinden Native düşülür (silik sayı).</li><li><b>Okutan sütunları:</b> Anaokulu, İlkokul 1–4, Ortaokul 5–8.</li><li>Son 5 satır yedektir. Buraya ders ve saat yazarsanız alt toplam 40’ı aşar ve uyarı verir.</li>${yasAcik() ? '<li><b>Anasınıfı yaş grupları:</b> her yaşın saati ve şubesi kendi sütununa yazılır. Boş saat kutusu Anasınıfı saatini kullanır (silik sayı). Norm saati = yaşın saati × yaşın şubesi. Öğretmen (Okutan – Anaokulu) üç yaş için ortaktır. Öğrenci sayısı ve elle yazılan fiyat değişmez. Öğretmen ihtiyacı artarsa gider artar; fiyatı program hesaplıyorsa ücret de değişebilir.</li>' : ''}</ul></details>
${yasKutusu()}${yasAcik() ? '<div id="yasNot"></div>' : ''}
<div class="tw st sbt s1" style="max-height:72vh"><table id="tblders"><thead><tr><th>Ders</th><th class="inh">Okutan (Anaokulu)</th><th class="inh">Okutan (İlkokul 1–4)</th><th class="inh">Okutan (Ortaokul 5–8)</th><th class="inh cins-alan" title="Kız ve erkek ayrı şube açıkken ortaokul erkek şubelerinde dersi veren görev; boşsa Ortaokul okutanı. Kız şubeleri Ortaokul okutanında kalır.">Okutan (Ortaokul erkek şube)</th>${headCls}<th>Haftalık toplam (tüm şubeler)</th></tr>
<tr class="g"><th>Şube sayısı (Öğrenci sayfasından)</th><th colspan="3"></th><th class="cins-alan"></th>${KOL.map((j, c) => (kolPlan(j) ? `<th class="inc" style="font-weight:normal"><small>${YASLAR[yasNo(j)]} şubesi</small>${inp(`norm.yas.sube.${yasNo(j)}`, 'int', { g: 'ys', r: 0, c, min: 0 })}</th>` : `<th>${outc(`og.${j}.sube`)}</th>`)).join('')}<th></th></tr></thead>
<tbody>${prog}</tbody>
<tfoot class="yapisik"><tr class="tot"><td>ALT TOPLAM (şube başı haftalık ders saati) – 40 olmalı<br><span style="font-weight:normal">Durum</span></td><td colspan="3"></td><td class="cins-alan"></td>${KOL.map((j) => [kolPlan(j) ? `${kolPlan(j)}.toplam` : `plan.toplam.${j}`, kolPlan(j) ? `${kolPlan(j)}.durum` : `plan.durum.${j}`]).map(([t, d]) => `<td class="c">${outc(t, 't40')}<br><span style="font-weight:normal;font-size:11px;white-space:normal">${outc(d, 'dur40')}</span></td>`).join('')}<td class="n">${outc('norm.czToplamHaftalik')}</td></tr></tfoot></table></div>${yasAcik() ? ozelSurumNotu : ''}</div>`;
  // ---- 3) görev tablosu
  const rows = G.map((g, i) => {
    const I = (path, t, c, o) => `<td class="inc">${inp(`norm.gorevler.${i}.${path}`, t, Object.assign({ g: 'nk', r: i, c }, o || {}))}</td>`;
    const Sx = (path, opts, c) => `<td class="inc">${sel(`norm.gorevler.${i}.${path}`, opts, { g: 'nk', r: i, c })}</td>`;
    return `<tr data-gi="${i}"><td class="inc">${inp(`norm.gorevler.${i}.ad`, 'text', { g: 'nk', r: i, c: 0 })}</td>${Sx('grup', ['Eğitim', 'İdari', 'Destek'], 1)}${Sx('yontem', ['Ders saati', 'Şube', 'Öğrenci', 'Sabit'], 2)}${I('olcut', 'num', 3, { min: 0 })}${Sx('dagitim', DAG, 4)}${Sx('kalem', ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'], 5)}
<td class="c inc"><input type="checkbox" data-atgorev="${i}" aria-label="Atölye / kulüp görevi" title="${AT_IPUCU}"${S.norm.gorevler[i].atolye === 1 ? ' checked' : ''}></td><td class="n o">${outc(`norm.rows.${i}.G`, 'd1')}</td><td class="n o"><b>${outc(`norm.rows.${i}.H`, 'd2')}</b></td><td class="n o">${outc(`norm.rows.${i}.I`, 'num')}</td><td class="n o">${outc(`norm.rows.${i}.J`, 'd1')}</td><td class="n o">${outc(`norm.rows.${i}.K`, 'd2')}</td><td class="c o">${outc(`norm.rows.${i}.L`, 'txt')}</td><td class="n o">${outc(`norm.rows.${i}.M`, 'z')}</td><td class="n o">${outc(`norm.rows.${i}.N`, 'z')}</td>${I('birim', 'num', 15, { phf: `norm.rows.${i}.W` })}<td class="n o">${outc(`norm.rows.${i}.W`, 'z')}</td><td class="o">${outc(`norm.rows.${i}.X`, 'txt')}</td><td class="inc">${sel(`norm.gorevler.${i}.kapatma`, ['Yeni kadro', 'Ek ders'], { g: 'nk', r: i, c: 18 })}</td><td class="n o">${outc(`norm.rows.${i}.cap`, 'cap')}</td><td class="n o">${outc(`norm.rows.${i}.P`, 'z')}</td></tr>`;
  }).join('');
  const gorev = `<div class="card"><h2>Görev tanımları ve norm ölçütleri</h2>
<p class="sub">Her görev için norm yöntemi ve ölçüt girilir; norm kişi, açık ve açık maliyeti kendiliğinden hesaplanır. Son 3 satır yedektir. Birim maliyeti personelden hesaplanan görevlerde hazırlık ödeneği de birim maliyetin içindedir.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Norm yöntemi – Ders saati:</b> norm kişi = yukarıdaki tabloda o göreve yazılan haftalık ders saati ÷ ölçüt. Ölçüt, bir öğretmenin haftalık toplam ders saatidir (maaşa dahil + ek ders).</li><li><b>Şube:</b> her ölçüt kadar şubeye 1 kişi. <b>Öğrenci:</b> her ölçüt kadar öğrenciye 1 kişi. <b>Sabit:</b> ölçüt kadar kişi.</li><li><b>Açık maliyeti</b> = açık ders saati × uygulanan birim maliyet × yıllık ders haftası + açık kişi × uygulanan birim maliyet.</li><li><b>Uygulanan birim maliyet</b> otomatiktir. Görevde personel girilmişse o personelin yıllık işveren maliyeti ortalamasıdır (ders saatlilerde TL / haftalık ders saati-yıl; diğerlerinde TL / kişi-yıl).</li><li>Görevde personel yoksa aynı gruptaki (Eğitim / İdari / Destek) personelin ortalaması kullanılır. O da yoksa elle yazılan değer olduğu gibi kullanılır; görevin ya da grubun ortalaması varken elle değerin etkisi yoktur (hangisinin kullanıldığı “Birim maliyet kaynağı” sütununda yazar).</li>${S.params.birimKurali === 'hesapla' ? "<li><b>Boş birim</b> hesaplanır: gruptaki kadrolu personelin ortalaması. Boş birim ve grup ortalaması asgari ücretlinin yıllık işveren maliyetinden (" + outc('derived.asgYillik', 'int') + ' TL) az olamaz.</li>' : '<li>Bu çalışmada <b>boş birim 0</b> sayılır. <button class="btn sm noprint" data-act="birim-uygula">Birimleri programa hesaplat</button></li>'}<li><b>Açığı kapatma yöntemi – Yeni kadro:</b> açık saat uygulanan birim maliyetle fiyatlanır.</li><li><b>Ek ders:</b> mevcut öğretmenlere ek ders verileceği varsayılır; ${S.params.ekDersKurali === 'bordro' ? 'açık saat, o görevin öğretmenlerine (yoksa derse giren eğitim personeline) çalışma oranına göre dağıtılmış varsayılır ve her birinin kendi bordrosundan hesaplanır.' : `açık saat ek ders birim maliyetiyle fiyatlanır (${outc('norm.ekDersBirim', 'd2')} TL / ders saati, işveren maliyeti).`}</li><li>Ek dersle kapatılacak açık, o görevdeki öğretmenlerin kapasitesini aşarsa kapasite hücresi kırmızı olur.</li></ul></details>
<label class="noprint" style="font-size:13px"><input type="checkbox" data-ui="normGizle"${S.ui.normGizle ? ' checked' : ''}> Yalnız kullanılan görevleri göster (norm ihtiyacı ve personeli olmayan görevler gizlenir)</label>
<div class="tw st sbt s1" style="max-height:60vh"><table id="tblnorm"><thead><tr><th class="inh">Görev / branş</th><th class="inh">Grup</th><th class="inh">Norm yöntemi</th><th class="inh">Ölçüt (öğretmen toplam ders saati / şube / öğrenci / adet)</th><th class="inh">Varsayılan dağıtım</th><th class="inh">Ücret kalemi</th><th class="inh" title="${AT_IPUCU}">Atölye / kulüp</th><th>Norm haftalık ders saati</th><th>NORM KİŞİ</th><th>Mevcut kişi</th><th>Mevcut haftalık ders saati</th><th>Fark (kişi)</th><th>Durum</th><th>Açık ders saati</th><th>Açık kişi</th><th class="inh">Birim maliyet – elle (varsayılan; otomatik veri yoksa)</th><th>Uygulanan birim maliyet</th><th>Birim maliyet kaynağı</th><th class="inh">Açığı kapatma yöntemi (ders saati görevlerinde)</th><th>Ek ders kapasitesi (haftalık saat)</th><th>AÇIK MALİYETİ</th></tr></thead>
<tbody>${rows}<tr class="tot"><td>TOPLAM</td><td></td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('norm.top.G', 'd1')}</td><td class="n">${outc('norm.top.H', 'd2')}</td><td class="n">${outc('norm.top.I', 'num')}</td><td class="n">${outc('norm.top.J', 'd1')}</td><td></td><td></td><td class="n">${outc('norm.top.M')}</td><td class="n">${outc('norm.top.N')}</td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('norm.top.P')}</td></tr></tbody></table></div></div>`;
  const share = NK_DUZENLEME ? '' : `<div class="card noprint"><h2>Müdür yardımcılarıyla paylaş</h2>
<p class="sub"><b>Düzenleme dosyası:</b> tek başına açılan bir dosyadır; çift tıklanınca doğrudan norm kadro çalışması açılır. Müdür yardımcıları yalnız norm kadroyu, ders planını, okutan atamalarını ve ders saatlerini düzeltir, “Değişiklikleri kaydet” ile aldıkları dosyayı size gönderir; siz onu yukarıdaki “Norm kadroyu içeri al” ile alırsınız. Personel adı, ücret ve maliyet dosyaya girmez.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Dosyayı e-posta ya da ortak klasörle gönderebilirsiniz; tarayıcıda açılır, boş dosya ya da içeri alma adımı yoktur.</li><li>Öğrenci ve şube sayıları bilgi olarak gelir, dosyada değiştirilmez.</li><li>Kaydedilen dosya alınırken ne değişeceği gösterilir; onaydan sonra “Geri al” ile dönülebilir; başka kurumun ya da yılın dosyası uyarıyla gelir.</li><li><b>Maliyet sütunlarıyla oluştur (yönetim için):</b> salt okunur rapor (ders planı, okutanlar, norm kadro ve açık maliyeti); yazdırılabilir.</li></ul></details>
<div class="row"><button class="btn pri" data-act="nk-duzenleme">Müdür yardımcıları için düzenleme dosyası oluştur</button><button class="btn" data-act="share-norm-cost">Maliyet sütunlarıyla oluştur (yönetim için)</button></div></div>`;
  return '<div id="birimNorm"></div>' + normAktarHtml() + share + plan + atolyeKartHtml() + gorev;      // dışarı / içeri alma kartı (app_norm.js)
}
// ---------------------------------------------------------------- görünüm: Senaryolar
// ---------------------------------------------------------------- Gösterge ekranı
// Kararlar: hangisinin sabit kalacağını kullanıcı seçer (kilit); rasyolar: şube başı öğrenci, öğretmen başı öğrenci,
// öğrenci başı maliyet, personel / ciro. “Ne olur” aracıdır: plana (S) yazmaz, kaydedilmez.
// Tanımlar: Kârlılık = vergi öncesi kâr ÷ toplam gelir (KDV hariç; Sonuç’taki “Kâr marjı”). Öğrenci ücret ortalaması = öğrenci başı ortalama
// öğrenci geliri (KDV hariç, indirimler sonrası; öğrenci gelirleri ÷ öğrenci). Ücret değişimi bütün ücretlere aynı oranda yansır; giderler
// ücretle değişmez. Maaş artışı = bütün personel sınıflarının artış oranına eklenen puan (zam ayı kuralı – tek / iki zam – aynen; motor yeniden
// hesaplar: bordro, SGK, norm açığı birim maliyeti).
const gsum = (a) => a.reduce((x, y) => x + (Number(y) || 0), 0);
const GST = { kilit: 'ucret', u: null, m: null, x: 0, onbellek: {}, imza: '' };
function gstGider(x) {
  const k = String(Math.round(x * 1e6) / 1e6);
  if (!GST.onbellek[k]) {
    const s = clone(S);
    s.params.sinif.forEach((c) => { c.ekPuan = E.N(c.ekPuan) + x; });
    const r = E.compute(s);
    GST.onbellek[k] = { gider: r.ozet.topGider, personel: r.ozet.personel, normAcik: r.ozet.normAcik, isletme: r.ozet.isletme,
      oran1: r.derived.artisOran1.slice(), oran2: r.derived.artisOranGoster.slice() };
  }
  return GST.onbellek[k];
}
function gstTaban() {
  const oz = R.ozet, ogr = oz.gosterge.ogr;
  return { ogr, u0: ogr > 0 ? oz.netOgr / ogr : 0, diger: oz.diger, gelir0: oz.topGelir, gider0: oz.topGider, m0: oz.gosterge.marj };
}
function gstSifirla() { const t = gstTaban(); GST.u = t.u0; GST.m = t.m0; GST.x = 0; }
// kilitli olmayan iki değerden biri değişti → üçüncüsü hesaplanır
function gstCoz(degisen) {
  const t = gstTaban(), gelir = (u) => u * t.ogr + t.diger;
  const hedef = ['ucret', 'kar', 'maas'].find((k) => k !== GST.kilit && k !== degisen);
  GST.hesaplanan = hedef; GST.ulasilamaz = false;
  if (hedef === 'kar') { const g = gelir(GST.u); GST.m = g === 0 ? 0 : (g - gstGider(GST.x).gider) / g; }
  else if (hedef === 'ucret') {
    if (GST.m >= 1 || t.ogr === 0) { GST.ulasilamaz = true; return; }
    GST.u = Math.max(0, (gstGider(GST.x).gider / (1 - GST.m) - t.diger) / t.ogr);
  } else {                                   // maaş artışı: gider(x) = gelir × (1 − kârlılık); gider x'e göre artan → ikiye bölme
    const hedefGider = gelir(GST.u) * (1 - GST.m);
    let lo = -0.5, hi = 2;
    if (gstGider(lo).gider > hedefGider || gstGider(hi).gider < hedefGider) { GST.ulasilamaz = true; return; }
    for (let i = 0; i < 40 && hi - lo > 1e-5; i++) { const mid = (lo + hi) / 2; if (gstGider(mid).gider < hedefGider) lo = mid; else hi = mid; }
    GST.x = Math.round((lo + hi) / 2 * 1e4) / 1e4;
  }
}
// ---- gösterge → plana uygula (göstergedeki değerleri plana aktaran düğme)
// Maaş: her personel sınıfının ek puanına x eklenir (göstergedeki hesabın aynısı; zam ayı kuralı aynen). Ücret: göstergenin öğrenci geliri
// ortalaması ÷ plandaki oranı, planın bugünkü uygulanan fiyatlarına uygulanır ve ELLE yazılır – her sınıfın karar fiyatları (eğitim, etüt,
// takviye, yemek, kitap), tek paket kipinde ayrıca grupların paket tutarı (params.paketElle). Kalan fark TL yuvarlamasıdır. Kârlılık plan girdisi değildir (ücret ve maaşın sonucu); hedef kâr oranı değişmez.
// Uygulamadan önceki plan bellekte tutulur: “Geri al” bir tıkla döner (sayfa yenilenince kalkar).
let GST_GERI = null;
function gstUygulaHesap() {
  // Fiyat kaynağı uygulamadan ÖNCEKİ planın uygulanan fiyatlarıdır (maaş sonrası yeniden hesaplanan otomatik fiyatlar
  // kullanılınca “Ücret sabit”te liste fiyatları düşüyor, kalemler arasında kayıyordu). Her sınıfın beş kalemi aynı oranla (gösterge ücret
  // ortalaması ÷ plandaki) çarpılıp elle yazılır; tek paket kipinde grup paketi de. Ücret sabitse oran 1: fiyatlar birebir aynı kalır.
  const t = gstTaban(), x = GST.x;
  if (Math.abs(x) < 1e-9 && Math.abs(GST.u - t.u0) < 0.005) return null;
  if (!(t.u0 > 0)) return { hata: 'Planda öğrenci geliri yok; göstergedeki ücret plana uygulanamaz.' };
  const f = Math.abs(GST.u - t.u0) < 0.005 ? 1 : GST.u / t.u0;
  const s = clone(S); s.params.sinif.forEach((c) => { c.ekPuan = E.N(c.ekPuan) + x; });
  const paket = !!(R.paket && R.paket.aktif && R.paket.gruplar.length);
  // MEB tavanı aşılamaz (“Plana uygula” da tavanın üstüne yazmaz) – tavanı olan kalem tavanda kalır
  const tavanda = [];
  const yaz = (v, tv, ad) => { const y = Math.round(E.N(v) * f); if (paket && tv > 0 && y > tv) { tavanda.push(ad); return tv; } return y; };
  // Ücret Esaslı çalışma: fiyatlar zaten MEB tavanında, beş kalemi eşit oranla çarpmak artışı tavana kırptırır (yalnız yemek
  // artardı). Bu kipte değişim ücret kısayolu kuralıyla yazılır (Engine.ucretDegistir – Özet › Hızlı deneme ile aynı): artışta eğitim (tavana
  // kadar) → etüt → yemek, azaltmada yemek (maliyete kadar) → etüt → eğitim; takviye ve kitap-kırtasiye değişmez. Ücret sabitse (f = 1)
  // fiyatlara hiç dokunulmaz – bu kipte fiyat maliyetten türemez, elle dondurmak gerekmez.
  const mb = R.fiyatKurali === 'mebbis';
  let ud = null;
  if (mb && f !== 1) { ud = E.ucretDegistir(S, hamR(), f - 1, false); s.ucret.karar = ud.karar; }
  if (!mb) hamMotor().forEach((o, i) => { s.ucret.karar[i] = [yaz(o.R, o.K, `${o.A} eğitim`), yaz(o.Y, o.U, `${o.A} etüt`), yaz(o.AG, o.AB, `${o.A} takviye`), yaz(o.AO, 0), yaz(o.AW, o.AR, `${o.A} kitap`)]; });
  // kitap uygulama fiyatı sütunu aynı oranla (ilanı aşmaz); boşsa boş kalır – gelir oran ya da maliyetten
  if (paket) s.ucret.kitapUyg = s.ucret.kitapUyg.map((v, i) => (E.blank(v) ? null : Math.min(Math.round(E.N(v) * f), E.N(s.ucret.karar[i] && s.ucret.karar[i][4]) || Infinity)));
  if (paket) R.paket.gruplar.forEach((g) => { s.params.paketElle[g.id] = Math.round((g.hamPaket || g.paket) * f); });
  const r = E.compute(s);
  const pct1 = (v) => fmt(v, 'pct'), tl = (v) => F(v, 'int'), m = r.ozet.gosterge.marj;
  const satir = [];
  if (Math.abs(x) >= 1e-9) satir.push(`• Bütün personel sınıflarının artış oranı ${x > 0 ? '+' : ''}${F(x * 100, 'd1')} puan (ek puan; zam ayı kuralı aynen)`);
  if (mb) satir.push(f === 1 ? '• Fiyatlar değişmez (Ücret Esaslı çalışmada fiyat maliyetten türemez; fiyatlara dokunulmaz)'
    : `• Kayıt ücreti ${f > 1 ? '+' : ''}${pct1(f - 1)} değişir – ${f > 1 ? 'artış sırası: eğitim (MEB tavanına kadar) → etüt (tavanına kadar) → yemek' : 'azaltma sırası: yemek (maliyetine kadar) → etüt → eğitim'}; takviye ve kitap-kırtasiye değişmez`);
  if (mb && ud && ud.soru) satir.push('• ⚠ Yemek ücreti maliyetin altına indirilmedi; kalan indirim etüt ve eğitimden yapıldı');
  if (!mb) satir.push(f === 1 ? '• Fiyatlar değişmez: her sınıfın bugünkü eğitim, etüt, takviye, yemek ve kitap fiyatı elle yazılır (maliyet artsa da kendiliğinden değişmesin)'
    : `• Bütün fiyatlar ${f > 1 ? '+' : ''}${pct1(f - 1)} değişir: her sınıfın eğitim, etüt, takviye, yemek ve kitap fiyatı aynı oranla elle yazılır`);
  if (paket && f !== 1) r.paket.gruplar.forEach((g) => { const e0 = R.paket.g[g.id]; satir.push(`• ${g.ad}: paket ${tl(e0 ? e0.paket : 0)} → ${tl(g.paket)} TL`); });
  const asan = r.motor.filter((o) => o.D > 0 && o.K > 0 && o.R > o.K + 0.5).map((o) => o.A);
  const fark = m - GST.m;
  const not = Math.abs(fark) < 0.0005 ? '' : (mb && f !== 1 ? ` Göstergeden farkı ${pct1(fark)} puan: Ücret Esaslı çalışmada değişim kalem sırasıyla ve MEB tavanı içinde yapılır, indirimler kalemlere göre farklıdır.` : ` Göstergeden farkı ${pct1(fark)} puan: fiyatlar TL'ye yuvarlanır.`);
  return {
    s, r, f, paket, asan, m,
    metin: `Gösterge plana uygulansın mı?\n\nPlanda değişecekler:\n${satir.join('\n')}\n\nPlanın kârlılığı ${pct1(R.ozet.gosterge.marj)} → ${pct1(m)} olur (gösterge ${pct1(GST.m)}).${not}`
      + (mb ? `\nHedef kâr oranı (Varsayımlar) değişmez.${f !== 1 ? ' Değişen fiyatlar Fiyatlar sayfasına elle yazılır.' : ''}` : `\nHedef kâr oranı (Varsayımlar) değişmez; fiyatlar elle yazıldığı için otomatik fiyat hedef kârdan hesaplanmaz.`)
      + (asan.length ? `\n\n⚠ Şu sınıflarda eğitim ücreti MEB tavanını aşar: ${asan.join(', ')}.` : '')
      + (tavanda.length ? `\n\nMEB tavanı aşılamaz; şu fiyatlar tavanda kalır (fark yemeğe yansır): ${tavanda.slice(0, 8).join(', ')}${tavanda.length > 8 ? ` (+${tavanda.length - 8})` : ''}.` : '')
      + `\n\nUygulamadan sonra “Geri al” ile bu plana dönebilirsiniz.`,
    ozet: `${satir.join(' ')} Kârlılık ${pct1(R.ozet.gosterge.marj)} → ${pct1(m)}.`,
  };
}
function gstGeriHtml() {
  return GST_GERI ? `<div class="msg i"><b>Plan göstergeden güncellendi.</b> ${esc(GST_GERI.ozet)}${GST_GERI.asan.length ? ` <b>⚠ MEB tavanını aşan sınıf: ${esc(GST_GERI.asan.join(', '))}.</b>` : ''}
 <button class="btn sm noprint" data-act="gst-geri">Geri al (önceki plana dön)</button></div>` : '';
}
function gostergeHtml() {
  const kl = [['ucret', 'Öğrenci ücret ortalaması sabit'], ['kar', 'Kârlılık oranı sabit'], ['maas', 'Personel maaş artışı sabit']];
  return `<div class="card" id="gosterge"><h2>Gösterge ekranı – kârlılık, ücret ve maaş artışı</h2>
<p class="sub">“Ne olur” aracıdır: planı değiştirmez, kaydedilmez. Üç göstergeden birini değiştirin; <b>sabit</b> seçtiğiniz kalır, üçüncüsü anında hesaplanır.</p>
<div id="gstRasyo"></div>
<div class="row"><b>Sabit kalan:</b> ${kl.map(([k, ad]) => `<label style="margin-right:12px"><input type="radio" name="gstKilit" data-gst="kilit" value="${k}"> ${ad}</label>`).join('')}
<button class="btn sm noprint" data-act="gst-sifirla">Plana dön</button> <button class="btn sm pri noprint" data-act="gst-uygula">Plana uygula…</button></div>
<div id="gstGeri"></div>
<div class="tw"><table id="gstTablo"><thead><tr><th>Gösterge</th><th>Plan</th><th>Gösterge</th><th>Fark</th><th>Durum</th></tr></thead><tbody>
<tr data-gk="kar"><td><b>1. Kârlılık oranı</b><br><span class="sub0">vergi öncesi kâr ÷ toplam gelir (KDV hariç)</span></td><td class="n o" data-gp></td><td class="inc"><input class="in" data-gst="kar"></td><td class="n o" data-gf></td><td data-gd></td></tr>
<tr data-gk="ucret"><td><b>2. Öğrenci ücret ortalaması</b><br><span class="sub0">öğrenci başı, KDV hariç, indirimler sonrası (TL)</span></td><td class="n o" data-gp></td><td class="inc"><input class="in" data-gst="ucret"></td><td class="n o" data-gf></td><td data-gd></td></tr>
<tr data-gk="maas"><td><b>3. Personel maaş artışı</b><br><span class="sub0">bütün personel sınıflarının artış oranına eklenen puan</span></td><td class="n o" data-gp></td><td class="inc"><input class="in" data-gst="maas"></td><td class="n o" data-gf></td><td data-gd></td></tr>
</tbody></table></div>
<div id="gstSonuc"></div></div>`;
}
function gstCiz() {
  const kart = $('#gosterge'); if (!kart || !R.ozet) return;
  let gzk = $('#gstGecersiz'); if (!gzk) { gzk = document.createElement('div'); gzk.id = 'gstGecersiz'; kart.parentNode.insertBefore(gzk, kart.nextSibling); }
  gzk.innerHTML = gecersizHtml(); kart.style.display = gecersizMi() ? 'none' : '';
  if (gecersizMi()) { $('#gstSonuc').innerHTML = ''; $('#gstRasyo').innerHTML = ''; return; }
  const imza = JSON.stringify([R.ozet.topGelir, R.ozet.topGider, R.ozet.netOgr, R.ozet.vok]);
  if (GST.imza !== imza) { GST.imza = imza; GST.onbellek = {}; gstSifirla(); GST.hesaplanan = null; GST.ulasilamaz = false; }
  const t = gstTaban(), oz = R.ozet, gs = oz.gosterge, gx = gstGider(GST.x), gelir = GST.u * t.ogr + t.diger, kar = gelir - gx.gider;
  const pct1 = (v) => fmt(v, 'pct'), tl = (v) => F(v, 'int');
  const satir = { kar: [t.m0, GST.m, pct1, (a, b) => pct1(b - a).replace(/^(?!−|-)/, '+') + ' puan'],
    ucret: [t.u0, GST.u, tl, (a, b) => (b - a >= 0 ? '+' : '') + tl(b - a) + ' (' + (a ? (b / a - 1 >= 0 ? '+' : '') + pct1(b / a - 1) : '') + ')'],
    maas: [0, GST.x, pct1, (a, b) => (b - a >= 0 ? '+' : '') + pct1(b - a) + ' puan'] };
  $$('input[name="gstKilit"]', kart).forEach((r) => { r.checked = r.value === GST.kilit; });
  Object.keys(satir).forEach((k) => {
    const [p, v, f, fk] = satir[k], tr = $(`tr[data-gk="${k}"]`, kart), el = $(`input[data-gst="${k}"]`, kart);
    $('[data-gp]', tr).textContent = f(p);
    if (w8(el)) el.value = k === 'ucret' ? tl(v) : fmt(v, 'pct');
    el.readOnly = GST.kilit === k; tr.classList.toggle('gst-kilit', GST.kilit === k);
    $('[data-gf]', tr).textContent = fk(p, v);
    $('[data-gd]', tr).textContent = GST.kilit === k ? '🔒 sabit' : (GST.hesaplanan === k ? (GST.ulasilamaz ? '⚠ bu değerlerle ulaşılamaz' : '↻ hesaplandı') : '');
  });
  // MEB tavanı uyarısı: ücret artışı eğitim ücretini tavanın üstüne çıkarırsa
  const oranU = t.u0 > 0 ? GST.u / t.u0 : 1;
  const asan = oranU > 1 ? R.motor.filter((o) => o.D > 0 && o.K > 0 && o.R * oranU > o.K + 0.5).map((o) => o.A) : [];
  const ilk = (a) => (a.length ? a.map((x) => pct1(x)).join(' / ') : '—');
  const uy = GST.ulasilamaz ? null : gstUygulaHesap();
  const gg = $('#gstGeri'); if (gg) gg.innerHTML = gstGeriHtml();
  $('#gstSonuc').innerHTML = `<div class="tw"><table><tbody>
<tr><td>Toplam gelir (KDV hariç)</td><td class="n">${tl(gelir)}</td><td class="sub0">plan ${tl(t.gelir0)}</td></tr>
<tr><td>Toplam gider</td><td class="n">${tl(gx.gider)}</td><td class="sub0">plan ${tl(t.gider0)}</td></tr>
<tr><td><b>Vergi öncesi kâr</b></td><td class="n"><b>${tl(kar)}</b></td><td class="sub0">plan ${tl(oz.vok)}</td></tr>
<tr><td>Liste paket ortalaması (KDV dahil, aynı oranda)</td><td class="n">${tl(oz.tabloTop.paket * oranU)}</td><td class="sub0">plan ${tl(oz.tabloTop.paket)}</td></tr>
<tr><td>Personel sınıflarının artış oranı (${YIL(0)} / ${YIL(1)})</td><td class="n" colspan="2">${S.params.sinif.map((c, i) => `${esc(c.ad)}: ${pct1(gx.oran1[i])} / ${gx.oran2[i] === null || typeof gx.oran2[i] === 'string' ? 'tek zam' : pct1(gx.oran2[i])}`).join(' · ')}</td></tr>
<tr><td>Kâr ÷ toplam gider (Özet’teki “Kâr oranı”; yukarıdaki kârlılık kâr ÷ toplam <b>gelir</b>dir)</td><td class="n">${gx.gider > 0 ? pct1(kar / gx.gider) : '—'}</td><td class="sub0">plan ${oz.topGider > 0 ? pct1(oz.vok / oz.topGider) : '—'}</td></tr>
</tbody></table></div>
${uy && uy.r && Math.abs(uy.m - GST.m) >= 0.0005 ? `<p class="sub" id="gstFark">“Plana uygula” deyince plandaki kârlılık <b>${pct1(uy.m)}</b> olur (gösterge ${pct1(GST.m)}): uygulamada değişim kalem kalem, MEB tavanı içinde ve tam TL olarak yapılır.</p>` : ''}
${asan.length ? `<div class="msg w">⚠ Ücret ${pct1(oranU - 1)} artarsa şu sınıflarda eğitim ücreti MEB tavanını aşar: ${asan.map(esc).join(', ')}. Tek paket kipinde fark etüt / yemekle karşılanmalıdır.</div>` : ''}
${GST.ulasilamaz ? '<div class="msg e">Bu kilit ve değerlerle hesaplanan gösterge bulunamadı (maaş artışı −50 ile +200 puan arasında aranır; kârlılık %100’ün altında olmalı).</div>' : ''}`;
  // rasyo tablosu (öğrenci adetleri üstte)
  const sn = R.senaryo.sinif, kad = ['Anaokulu', 'İlkokul', 'Ortaokul'];
  const kadSat = kad.map((k) => { const ix = S.ogr.map((o, j) => j).filter((j) => S.ogr[j].kademe === k); const o = gsum(ix.map((j) => sn[j].ogr)), s = gsum(ix.map((j) => sn[j].sube)); return { k, ix, o, s }; }).filter((x) => x.ix.length);
  const sat = (ad, o, s, cls) => `<tr${cls ? ` class="${cls}"` : ''}><td class="l">${ad}</td><td class="n">${F(o, 'int')}</td><td class="n">${F(s, 'int')}</td><td class="n">${s > 0 ? fmt(o / s, 'd1') : '—'}</td></tr>`;
  const normOgr = gsum(R.norm.rows.map((r, i) => (S.norm.gorevler[i] && S.norm.gorevler[i].grup === 'Eğitim' ? E.N(r.H) : 0)));
  const ogrB = (v) => (t.ogr > 0 ? tl(v / t.ogr) : '—'), oran = (a, b) => (b ? pct1(a / b) : '—');
  const digerP = oz.normAcik + oz.isletme, digerG = gx.normAcik + gx.isletme;
  $('#gstRasyo').innerHTML = `<div class="grid2"><div class="tw"><table id="gstOgr"><thead><tr><th>Sınıf / kademe</th><th>Öğrenci</th><th>Şube</th><th>Şube başı öğrenci</th></tr></thead><tbody>
${kadSat.map((x) => x.ix.map((j) => sat(esc(S.ogr[j].ad), sn[j].ogr, sn[j].sube)).join('') + sat(`<b>${x.k}</b>`, x.o, x.s, 'tot')).join('')}
${sat('<b>TOPLAM</b>', gs.ogr, gs.sube, 'tot')}</tbody></table></div>
<div class="tw"><table id="gstOran"><thead><tr><th>Rasyo</th><th>Plan</th><th>Gösterge</th></tr></thead><tbody>
<tr><td>Öğretmen başı öğrenci – personel listesindeki öğretmen (${F(gs.ogretmen, 'int')} kişi)</td><td class="n">${gs.ogretmen ? fmt(gs.ogr / gs.ogretmen, 'd1') : '—'}</td><td class="n">${gs.ogretmen ? fmt(gs.ogr / gs.ogretmen, 'd1') : '—'}</td></tr>
<tr><td>Öğretmen başı öğrenci – norm kadroya göre (${fmt(normOgr, 'd1')} kişi)</td><td class="n">${normOgr ? fmt(gs.ogr / normOgr, 'd1') : '—'}</td><td class="n">${normOgr ? fmt(gs.ogr / normOgr, 'd1') : '—'}</td></tr>
<tr><td><b>Öğrenci başı maliyet</b> (toplam gider ÷ öğrenci)</td><td class="n"><b>${ogrB(oz.topGider)}</b></td><td class="n"><b>${ogrB(gx.gider)}</b></td></tr>
<tr><td>– personel (bordro)</td><td class="n">${ogrB(oz.personel)}</td><td class="n">${ogrB(gx.personel)}</td></tr>
<tr><td>– diğer (norm açığı + işletme giderleri)</td><td class="n">${ogrB(digerP)}</td><td class="n">${ogrB(digerG)}</td></tr>
<tr><td><b>Personel / ciro</b> (personel gideri ÷ toplam gelir)</td><td class="n"><b>${oran(oz.personel, oz.topGelir)}</b></td><td class="n"><b>${oran(gx.personel, gelir)}</b></td></tr>
<tr><td>Personel + norm açığı / ciro</td><td class="n">${oran(oz.personel + oz.normAcik, oz.topGelir)}</td><td class="n">${oran(gx.personel + gx.normAcik, gelir)}</td></tr>
</tbody></table></div></div>`;
}
const w8 = (el) => el && document.activeElement !== el;     // yazılırken kutunun içeriği ezilmez
document.addEventListener('change', (e) => {
  const el = e.target.closest && e.target.closest('[data-gst]'); if (!el) return;
  const k = el.dataset.gst;
  if (k === 'kilit') { GST.kilit = el.value; GST.hesaplanan = null; GST.ulasilamaz = false; gstCiz(); return; }
  if (k === GST.kilit) return;
  const v = parseNum(el.value, k !== 'ucret');
  if (v === null || v === undefined) { gstCiz(); return; }
  if (k === 'ucret') GST.u = Math.max(0, v); else if (k === 'kar') GST.m = v; else GST.x = Math.max(-0.5, Math.min(2, v));
  gstCoz(k); el.blur(); gstCiz();
});
function viewSenaryo() {
  const cls = S.ogr.map((o, j) => `<tr><td class="l">${esc(o.ad)}</td><td class="n o">${outc(`senaryo.sinif.${j}.ogr`, 'int')}</td><td class="n o">${outc(`senaryo.sinif.${j}.sube`, 'int')}</td><td class="n o">${outc(`senaryo.sinif.${j}.subeBasi`, 'd1')}</td><td class="n o">${outc(`senaryo.sinif.${j}.doluluk`, 'pct0')}</td><td class="c o">${outc(`senaryo.sinif.${j}.oneri`, 'sen')}</td><td class="n o">${outc(`senaryo.sinif.${j}.senOgr`, 'int')}</td><td class="n o">${outc(`senaryo.sinif.${j}.senSube`, 'int')}</td><td class="n o">${outc(`senaryo.sinif.${j}.senBasi`, 'd1')}</td><td class="c o">${outc(`senaryo.sinif.${j}.durum`, 'sen')}</td></tr>`).join('');
  const rw = (lab, k, f, tot) => `<tr${tot ? ' class="tot"' : ''}><td>${lab}</td><td class="n${tot ? '' : ' o'}">${outc(`senaryo.plan.${k}`, f)}</td><td class="n${tot ? '' : ' o'}">${outc(`senaryo.${k}`, f)}</td><td class="n${tot ? '' : ' o'}">${outc(`senaryo.fark.${k}`, f === 'pct' ? 'pct' : (f === 'd1' ? 'd1' : 'neg'))}</td></tr>`;
  const tav = S.ogr.slice(1).map((o, j) => `<tr><td class="l">${esc(o.ad)}</td><td class="n o">${outc(`tavanKontrol.${j}.gecen`, 'z')}</td><td class="n o">${outc(`tavanKontrol.${j}.uygulanan`, 'z')}</td><td class="n o">${outc(`tavanKontrol.${j}.artis`, 'pct')}</td>${[0, 1, 2, 3, 4].map((p) => `<td class="c o">${outc(`tavanKontrol.${j}.donem.${p}`, 'tav')}</td>`).join('')}</tr>`).join('');
  const btn = [-0.15, -0.10, -0.05, 0, 0.05, 0.10].map((d) => `<button class="btn sm" data-act="sen:${d}">${d > 0 ? '+' : d < 0 ? '−' : ''}%${Math.round(Math.abs(d) * 100)}</button>`).join('');
  return `${gostergeHtml()}<div class="card"><h2>Öğrenci sayısı senaryosu</h2>
<p class="sub">Öğrenci sayısı plandan saparsa ne olur? <b>Ücretler ilan edildiği gibi sabit kalır</b>; gelir ve öğrenciye bağlı giderler öğrenci sayısıyla değişir.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Şube sayısı aşağıdaki kurala göre yeniden belirlenir.</li><li>Kadronun norm ihtiyacına göre küçüldüğü ya da planlanan alımın yapılmadığı varsayılır.</li><li>Düşüş tüm sınıflara aynı oranda yansır.</li><li>Öğrenciye bağlı giderleri <a class="lnk" data-go="ig">İşletme Giderleri</a> ekranındaki “değişen pay” sütunu belirler${S.params.giderYontem === 'endeks' ? ' (aynı pay ana hesapta bütçe yılı öğrenci artışıyla da kullanılır)' : ''}.</li></ul></details>
<div class="row"><b>Öğrenci sayısı değişimi (%)</b><span style="display:inline-block;width:90px">${inp('params.senDelta', 'pct', { min: -0.9, max: 1 })}</span>${btn}</div>
<div class="row"><span>Şube kapasitesi</span><span style="display:inline-block;width:70px">${inp('params.subeKap', 'int', { min: 1, max: 60 })}</span><span>Birleştirme eşiği</span><span style="display:inline-block;width:70px">${inp('params.subeBirles', 'int', { min: 1, max: 60 })}</span><span>Kapatma eşiği</span><span style="display:inline-block;width:70px">${inp('params.subeKapat', 'int', { min: 1, max: 60 })}</span></div>
<p class="sub"><b>Şube kuralı:</b> şube başı öğrenci birleştirme eşiğinin altına düşerse şubeler birleştirilir (her şubede en az eşik kadar öğrenci kalır); tek şubede öğrenci kapatma eşiğinin altına düşerse kapatma önerilir (otomatik kapatılmaz); öğrenci plandan fazlaysa ve şube başı kapasiteyi aşıyorsa yeni şube açılır.</p></div>
<div class="card"><h2>Şube verimliliği ve senaryo (sınıf bazında)</h2>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Plan öğrenci</th><th>Plan şube</th><th>Şube başı öğrenci</th><th>Doluluk (kapasiteye göre)</th><th>Plan için öneri</th><th>Senaryo öğrenci</th><th>Senaryo şube</th><th>Senaryo şube başı</th><th>Senaryo durumu</th></tr></thead><tbody>${cls}
<tr class="tot"><td>TOPLAM</td><td class="n">${outc('senaryo.plan.ogr', 'int')}</td><td class="n">${outc('senaryo.plan.sube', 'int')}</td><td></td><td></td><td></td><td class="n">${outc('senaryo.ogr', 'int')}</td><td class="n">${outc('senaryo.sube', 'int')}</td><td></td><td></td></tr></tbody></table></div></div>
<div class="grid2"><div class="card"><h2>Senaryo sonucu</h2>
<div class="tw"><table><thead><tr><th>Kalem</th><th>Plan</th><th>Senaryo</th><th>Fark</th></tr></thead><tbody>
${rw('Öğrenci sayısı', 'ogr', 'int')}${rw('Şube sayısı', 'sube', 'int')}${rw('Net öğrenci geliri (KDV hariç)', 'net', 'int')}${rw('Diğer gelirler', 'diger', 'int')}${rw('Değişken giderler (öğrenciye bağlı)', 'degisken', 'int')}${rw('Sabit giderler (personel, norm açığı, sabit işletme giderleri)', 'sabit', 'int')}${rw('Şube ve kadro tasarrufu (+ tasarruf, − ek maliyet)', 'tasarruf', 'int')}${rw('VERGİ ÖNCESİ KÂR / ZARAR', 'kar', 'neg', true)}${rw('Kâr / maliyet oranı', 'oran', 'pct')}
</tbody></table></div><p class="sub" id="senSifir" style="display:none"></p><p class="sub" id="senPlan" style="display:none"></p></div>
<div class="card"><h2>Başa baş noktası</h2>
<div class="tw"><table><tbody>
<tr><td>Öğrenci başı katkı (net gelir − değişken gider), TL</td><td class="n o">${outc('senaryo.katki', 'int')}</td></tr>
<tr><td><b>Başa baş öğrenci sayısı</b> (şube birleştirme dahil; bütün sayfalarda bu sayı yazar)</td><td class="n o"><b id="senBB"></b></td></tr>
<tr><td>Şube ve kadro hiç değişmeseydi başa baş</td><td class="n o">${outc('senaryo.basabas', 'int')}</td></tr>
<tr><td>Plana göre fark (− = plandan bu kadar eksikte kâr sıfırlanır)</td><td class="n o">${outc('senaryo.basabasFark', 'int')}</td></tr>
<tr><td>Hedef kârı tutturan öğrenci sayısı (şube ve kadro sabitken)</td><td class="n o">${outc('senaryo.hedefOgr', 'int')}</td></tr>
</tbody></table></div>
<div id="senKapat"></div></div></div>
<div class="card"><h2>Devam eden öğrencide sözleşme tavanı kontrolü (eğitim ücreti)</h2>
<p class="sub">Devam eden öğrencide yasal artış sınırı, öğrencinin geçen yılki <b>sözleşme ücreti</b> üzerinden işler. Tablo, kayıt yenilemenin <b>en geç hangi dönemde</b> yapılırsa sınırın aşılmayacağını gösterir. Bilgi amaçlıdır; kesin kontrol sözleşme üzerinden yapılır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Tablo, geçen yıl belirtilen dönemde kaydolan öğrenci içindir: bu yıl en geç gösterilen dönemde yenilerse ödediği eğitim ücreti sınırı aşmaz.</li><li>Sınır = (ÜFE+TÜFE)/2 × ara sınıf katsayısı.</li><li>Varsayım: geçen yılın dönem indirimleri bu yılkilerle aynıdır.</li><li>Varsayım: öğrenci geçen yıl da sadakat indiriminden yararlanmıştır.</li></ul></details>
<div class="tw"><table><thead><tr><th>Sınıf (bu yıl)</th><th>Geçen yıl ilan (bir alt sınıf)</th><th>Bu yıl uygulanan eğitim ücreti</th><th>Liste artışı</th>${[1, 2, 3, 4, 5].map((p) => `<th>Geçen yıl ${p}. dönemde kaydolan</th>`).join('')}</tr></thead><tbody>${tav}</tbody></table></div><div id="tavanOzel"></div></div>`;
}
RENDER.ogrenci = function () {
  $$('#v-ogrenci [data-indbaslik]').forEach((el) => { el.textContent = indBaslik(el.dataset.indbaslik); });
  document.querySelectorAll('#cins-kart .cins-alan').forEach((el) => { el.style.display = E.N(S.params.cinsiyetAyri) === 1 ? '' : 'none'; });
};
// Öğrenci sayısı değişiminde iki hesabın kısa notu (V.1.2): Senaryolar, Pano, Yönetim Özeti ve Özet'te aynı
const ogrSenaryoNotu = (kar) => `Ücret ilanından sonra öğrenci sayısı değişirse bu rakama bakın; ilan edilen ücretler sabit kalır. Fiyat kararından önce deneme yapıyorsanız <a class="lnk" data-go="sonuc">Özet › Hızlı deneme</a>’ye bakın; orada plan baştan hesaplanır${kar === undefined ? '' : ` ve vergi öncesi kâr <b>${fmt(kar, 'int')} TL</b> çıkar`}.`;
RENDER.senaryo = function () {
  const to = $('#tavanOzel'), tn = tavanOzelNotu(); if (to) to.innerHTML = tn ? `<p class="sub">${tn}</p>` : '';
  gstCiz();
  const s = R.senaryo, bb = $('#senBB'), kp = $('#senKapat'), sf = $('#senSifir');
  // %0 satırı plandan farklıysa nedeni (V.1.1.2): yalnız değişim %0'ken ve fark varken görünür
  if (sf) { const v = s.delta === 0 && Math.abs(s.sifirFark) >= 0.5; sf.style.display = v ? '' : 'none';
    sf.textContent = v ? `%0 satırı, şube başı öğrenci sayısı birleştirme eşiğinin altında kalan şubeleri birleştirilmiş sayar; plan mevcut şube sayısını kullanır. Aradaki fark (${fmt(s.sifirFark, 'int')} TL) bu birleştirme tasarrufudur.` : ''; }
  const sp_ = $('#senPlan'), su = sp_ && s.delta !== 0 && !gecersizMi() ? ogrUygulaSonuc(s.delta) : null;
  if (sp_) { sp_.style.display = su ? '' : 'none'; sp_.innerHTML = su ? ogrSenaryoNotu(su.kar) : ''; }
  if (bb) bb.textContent = gecersizMi() ? '–' : s.basabasBirlesik ? `${fmt(s.basabasBirlesik.ogr, 'int')}  (plana göre ${fmt(s.basabasBirlesik.delta, 'pct')})` : (s.plan.kar <= 0 ? 'Plan zaten zararda' : '—');
  if (kp) kp.innerHTML = s.kapatma.length && !gecersizMi() ? `<h3>Kapatma önerilen sınıflar (senaryoda)</h3><div class="tw"><table><thead><tr><th>Sınıf</th><th>Öğrenci</th><th>Kapatılırsa kaybedilen katkı</th><th>Şube ve kadro tasarrufu</th><th>Kâra etkisi</th></tr></thead><tbody>${s.kapatma.map((k) => `<tr><td class="l">${esc(k.ad)}</td><td class="n">${fmt(k.ogr, 'int')}</td><td class="n">${fmt(k.kaybedilenKatki, 'int')}</td><td class="n">${fmt(k.tasarruf, 'int')}</td><td class="n ${k.etki < 0 ? 'redc' : 'okc'}"><b>${fmt(k.etki, 'int')}</b></td></tr>`).join('')}</tbody></table></div><p class="sub">Kâra etkisi artıysa şubeyi kapatmak finansal olarak daha iyidir; karar sizindir.</p>` : '';
};

// Norm Kadro ölçütü uyarısı (24 saatin üzeri sarı, 30 ve üzeri kırmızı;
// yalnız branş öğretmenleri = “Ders saati” yöntemi): 30 (> 30), 24 (> 24), yoksa 0
function normSaatUyari(g) { if (!g || g.yontem !== 'Ders saati' || E.blank(g.olcut)) return 0; const v = E.N(g.olcut); return v >= 30 ? 30 : (v > 24 ? 24 : 0); }
// ---- Atölye / kulüp; ders dışı görevler (V.1.2). Hesap: engine.js R.ekDers
function atolyeKartHtml() {
  const mal = !nkCalisma();      // norm kadro çalışmasında ücret ve maliyet yoktur
  return `<div class="card" id="atolyeKart"><h2>Atölye / kulüp</h2>
<p class="sub">Dersi kimin okutacağı ders planı tablosunda, adında “Atölye” ya da “Kulüp” geçen satırların okutan kutusunda seçilir. <b>Öğretmen</b> seçilirse saatler o görevin norm kadrosuna girer. <b>Mevcut öğretmenler (ek ders)</b> seçilirse saatler norm kadroya girmez, ek ders olarak ödenir.</p>
${fld('Atölye / kulüpte ortalama grup büyüklüğü (öğrenci)', 'params.kulupGrup', 'int', { min: 1, max: 60, hint: 'ör. 10. Sınıf gruplara bölünürse aynı saatte daha çok öğretmen gerekir. Boşsa sınıf bölünmez. Grup sayısı = şubedeki öğrenci ÷ grup büyüklüğü (en yakın tam sayı, en az 1).' })}
${mal ? fld('1 atölye / kulüp saati kaç ek ders ücreti sayılır?', 'params.atolyeKatsayi', 'num', { min: 1, max: 5, phf: 'ekDers.katsayi', hint: 'Yalnız okutan kutusunda “Mevcut öğretmenler (ek ders)” seçiliyken kullanılır. Boşsa 2.' }) : ''}
<div id="atolyeOzet"></div></div>`;
}
// Dışarıdan gelen atölye / kulüp öğretmeni: gereken – dışarıdan – ek ders saatleri; kayıtlı çalışmada etkisiyle sorulur, seçilmeden rakam değişmez
const mahsupUygula = (s) => { s.params.ekDersMahsup = 'dus'; };
function mahsupHtml() {
  const m = R.ekDers.mahsup, KD = ['Anaokulu', 'İlkokul', 'Ortaokul'], n = (v) => fmt(v, 'num'), top = (a) => a.reduce((x, y) => x + y, 0);
  if (nkCalisma() || !(top(m.gerek) > 0)) return '';
  const say = m.gorevler.map((g) => `${esc(g.ad)} (${fmt(g.kisi, 'int')} kişi, ${n(g.saat)} saat)${g.saat > 0 ? ` – ek dersten ${n(m.gorevDus[g.ad] || 0)} saat ${m.acik ? 'düşüldü' : 'düşülebilir'}` : ''}`).join(', ');
  const sayilan = `<p class="sub" id="mahsupGorev">Dışarıdan gelen öğretmen olarak sayılan görev: <b>${say || 'yok'}</b>. Aşağıdaki görev tablosunda “Atölye / kulüp” kutusu işaretli görevlerdeki, maaşa dahil ders saati yazılı kişiler sayılır; kutusu işaretsiz görevdeki kişiler sayılmaz.</p>`;
  const sinir = m.sinir.map((x) => `<p class="sub mahsupSinir">${esc(x.ad)}: yazılı ${n(x.yazili)} saatin ${n(x.norm)} saati öğretmenle okutulan kademelerde sayıldı; ek dersten ${n(x.dus)} saat ${m.acik ? 'düşüldü' : 'düşülebilir'}.</p>`).join('');
  if (!m.kisi) return sayilan;
  const l = [0, 1, 2].filter((k) => m.gerek[k] > 0), dus = top(m.dus), bosta = m.yazili - dus;
  if (!m.acik) {
    if (!(dus > 0.005)) return sayilan + sinir;
    const e = etkiHesap(mahsupUygula), fark = `haftalık ek ders saati ${n(top(m.gerek))} → <b>${n(top(m.kalan))}</b>`;
    if (S.params.ekDersMahsup === 'kalsin') return `<p class="sub" id="mahsupKalsin">Dışarıdan gelen atölye / kulüp öğretmeninin haftalık ${n(dus)} saati ek dersten düşülmüyor. <a class="lnk noprint" data-act="mahsup-uygula">Düş ▸</a></p>` + sayilan + sinir;
    return (etkisiz(e) ? `<p class="sub" id="mahsupBekler">Bu saatler ek dersten düşülmüyor: ${gecersizMi() ? 'zorunlu girişler eksik olduğu için tutar farkı hesaplanamıyor; girişler tamamlanınca düşme sorusu burada çıkar' : 'düşülmesi gideri değiştirmiyor'}.</p>` : `<div class="msg i" id="mahsupMsg"><b>Dışarıdan gelen atölye / kulüp öğretmeni:</b> Personel’de bu görevde ${fmt(m.kisi, 'int')} kişi var; okuttukları saat ek dersten düşülmüyor, siz seçmeden değişmez. Uygularsanız: ${fark}; atölye / kulüp ek ders gideri ${fmt(R.ekDers.atolye, 'int')} → <b>${fmt(e.r.ekDers.atolye, 'int')} TL</b> (${farkYaz(e.r.ekDers.atolye - R.ekDers.atolye)}), vergi öncesi kâr ${farkYaz(e.kar)}.${ucretNotu(e)}
<br><button class="btn sm noprint" data-act="mahsup-uygula">Uygula</button> <button class="btn sm noprint" data-act="mahsup-kalsin">Bu çalışmadaki kalsın</button></div>`) + sayilan + sinir;
  }
  const f = l.filter((k) => m.bosta[k] > 0.005 && !(m.kalan[k] > 0.005)).map((k) => `${KD[k]}: ${n(m.bosta[k])} saat fazla; ek ders 0.`), baska = m.sinir.length ? 0 : bosta - top(m.fazla);
  return `<div class="tw"><table id="tblmahsup"><thead><tr><th>Haftalık saat</th><th>Gereken</th><th>Dışarıdan gelen</th><th>Ek ders</th></tr></thead><tbody>${l.map((k) => `<tr><td>${KD[k]}</td><td class="n">${n(m.gerek[k])}</td><td class="n">${n(m.dus[k])}</td><td class="n">${n(m.kalan[k])}</td></tr>`).join('')}<tr class="tot"><td>TOPLAM</td><td class="n">${n(top(m.gerek))}</td><td class="n">${n(dus)}</td><td class="n">${n(top(m.kalan))}</td></tr></tbody></table></div>` + sayilan + sinir
    + `${f.length ? `<p class="sub" id="mahsupFazla">${f.join(' ')}</p>` : ''}${baska > 0.005 ? `<p class="sub" id="mahsupBaska">Bu öğretmenlerin ${n(baska)} saati ek dersten düşülmedi: kişinin maliyet dağıtımı ek ders seçili olmayan bir kademede.</p>` : ''}` + kuralGeriHtml('mahsup');
}
function atolyeOzetHtml() {
  const e = R.ekDers, P = S.params, mal = !nkCalisma(), n = (v) => fmt(v, 'num'); let h = '';
  if (E.N(P.kulupGrup) > 0) { const l = S.ogr.map((o, j) => [o.ad, e.mevcut[j], e.grup[j]]).filter(([, m]) => m > 0); if (l.length) h += `<p class="sub" id="kulupGruplar">Atölye / kulüp saatinde her şube kaç gruba bölünür: ${l.map(([a, m, g]) => `${esc(a)} (${fmt(m, 'd1')} öğrenci) <b>${g}</b>`).join(' · ')}</p>`; }
  if (e.mod === 'ekders') h += `<p class="sub" id="atolyeHesap">Haftalık öğretmen saati <b>${n(e.saat)}</b> (${e.mahsup.acik && e.mahsup.kisi ? 'dışarıdan gelen öğretmenin saatleri düşüldükten sonra kalan' : 'ders saati × şube × grup'}).${mal ? ` Yıllık ek ders gideri: ${n(e.saat)} saat × ${n(e.katsayi)} × ek ders ücreti × ${n(e.hafta)} eğitim haftası = <b>${fmt(e.atolye, 'int')} TL</b> (işverene maliyeti; ek ders saat ücreti Varsayımlar’dadır, öğretmenin eline geçen net tutardır).` : ' Bu saatler norm kadroya girmez.'}</p>` + mahsupHtml();
  if (mal && e.bordro && e.atolye > 0.5) h += `<p class="sub" id="ekDersDagitim">${e.kisi ? `Ek ders yükü ilgili ${fmt(e.kisi, 'int')} öğretmene çalışma oranına göre dağıtılmış varsayılır; maliyet her birinin kendi bordrosundandır (kişi başına haftada en çok ${n(e.enCok)} ek ders ücreti).` : 'Personel’de eğitim grubunda maliyeti hesaplanan kişi yok: ek ders gideri ikinci vergi dilimiyle hesaplandı.'}${e.kisi && e.formul ? ' İlgili öğretmenin çalışmadığı aylar ikinci vergi dilimiyle hesaplandı.' : ''}</p>`;
  if (e.saatsiz.length) h += `<div class="msg w" id="atolyeSaatsiz">⚠ Bu görevde kişi sayısı ders saatinden bulunmaz (${e.saatsiz.map(esc).join(', ')}): gruplar norm saatini artırır, öğretmen ihtiyacını artırmaz. Ek grubun öğretmeni gerekiyorsa atölye / kulüp dersine “Ders saati” yöntemli bir görev seçin ya da saatleri ek dersle okutun.</div>`;
  if (e.cift && e.cift.length) h += `<div class="msg w" id="atolyeCift">⚠ Atölye / kulüp ek dersle okutuluyor, ama Personel’de şu görevlerin yazılı ders saati kalan ihtiyaçtan fazla: ${e.cift.map(esc).join(', ')}. Aynı saat iki kez ödeniyor olabilir; Personel’deki ders saatlerini gözden geçirin.</div>`;
  return h;
}
// Kartın bilgi satırları: saatin nereye yazılacağı, gideri hesaplanamayan kişiler, önceki deneme dosyasından kalan toplu değerler
function gorevDisiNotHtml() {
  const L = S.params.gorevDisi, G = R.ekDers.gorevler, z = R.ekDers.sorun, h = [];
  if (!L.length) return '';
  const bos = L.filter((g) => !gorevSaatYazilan(g.id).some((p) => E.N(p.gorevSaat[g.id]) > 0)), ad = (g) => `“${esc(g.ad || (L.indexOf(g) + 1) + '. görev')}”`;
  if (bos.length) h.push(`<div class="msg i" id="gorevBos">Haftalık saatler yukarıdaki Personel tablosunda, kişinin satırında, “Takviye ders saati”nin sağındaki görev sütununa yazılır. Saati yazılmamış görev: ${bos.map(ad).join(', ')}.</div>`);
  const s = [z.net ? `${z.net} kişinin net maaşı` : '', z.tur ? `${z.tur} kişinin çalışma türü` : '', z.ad ? `${z.ad} satırın adı` : ''].filter(Boolean);
  if (s.length) h.push(`<div class="msg w" id="gorevSorun">⚠ Görev saati yazılmış ama ${s.join(', ')} boş; bu satırların görev gideri 0 sayılıyor. Personel tablosunda doldurun.</div>`);
  const t = L.filter((g) => !E.blank(g.ogretmen) || !E.blank(g.saat)), toplu = (g) => [E.blank(g.ogretmen) ? '' : fmt(E.N(g.ogretmen), 'num') + ' öğretmen', E.blank(g.saat) ? '' : fmt(E.N(g.saat), 'num') + ' saat'].filter(Boolean).join(' × ');
  if (t.length) h.push(`<div class="msg w" id="gorevToplu">${t.map((g) => `${ad(g)} görevinde toplu yazılmış ${toplu(g)} hesaba girmiyor.`).join(' ')} Gider, Personel tablosunda kişilere yazılan saatlerden hesaplanır. <a class="lnk noprint" data-act="gorevtoplu-sil">Toplu değeri sil ▸</a></div>`);
  return h.join('');
}
function gorevDisiKartHtml() {
  const L = S.params.gorevDisi, h = (i, k, t, c, o) => `<td class="inc">${inp(`params.gorevDisi.${i}.${k}`, t, Object.assign({ g: 'gdis', r: i, c }, o))}</td>`, o = (i, k, f) => `<td class="n o">${outc(`ekDers.gorevler.${i}.${k}`, f)}</td>`;
  return `<div class="card" id="gorevDisiKart"><h2>Ders dışı görevler (ek dersle ödenen)</h2>
<p class="sub">Öğretmenlere ders dışında verilen haftalık görevler (ör. ELS çalışması 1, zümre çalışması 3 ek ders ücreti). Görevi burada tanımlayın; haftalık saatleri Personel tablosunda kişinin satırına yazın. Yalnız eğitim yapılan haftalarda ödenir.</p>
${L.length ? `<div class="tw"><table id="tblgorevdisi"><thead><tr><th class="inh">Görev adı</th><th class="inh">1 saat kaç ek ders ücreti</th><th>Kişi sayısı</th><th>Toplam haftalık saat</th><th>Yıllık gider (TL)</th><th class="noprint"></th></tr></thead><tbody>
${L.map((g, i) => `<tr>${h(i, 'ad', 'text', 0)}${h(i, 'katsayi', 'num', 1, { min: 0, max: 10 })}${o(i, 'kisi', 'int')}${o(i, 'saat', 'num')}${o(i, 'tutar', 'int')}<td class="noprint"><button class="btn sm" data-act="gorevdisi-sil" data-id="${esc(g.id)}">Sil</button></td></tr>`).join('')}
<tr class="tot"><td>TOPLAM</td><td></td><td></td><td></td><td class="n">${outc('ekDers.gorev', 'int')}</td><td class="noprint"></td></tr></tbody></table></div>` : ''}
<div id="gorevDisiNot"></div>
<div class="row noprint"><button class="btn sm" data-act="gorevdisi-ekle">＋ Görev ekle</button></div>
<details class="ayr"><summary>Ayrıntılar</summary><ul><li>Tanımlı her görev için Personel tablosunda, “Takviye ders saati”nin sağında bir “haftalık saat” sütunu açılır. Kişi sayısı, toplam saat ve yıllık gider oradan hesaplanır.</li><li>Ödenen net ücret = saat × ek ders katsayısı × ek ders saat ücreti (Varsayımlar) × eğitim haftası. Kişinin bordrosuna eklenir; SGK tavanı ve gelir vergisi dilimi kişinin kendisininkidir.</li><li>Aynı görevi Personel tablosunda ek ders saati ya da diğer ek ödeme olarak ayrıca yazmayın; iki kez sayılır.</li></ul></details></div>`;
}
RENDER.norm = function () {
  const ao = $('#atolyeOzet'); if (ao) ao.innerHTML = atolyeOzetHtml();
  const bn = $('#birimNorm'); if (bn) bn.innerHTML = NK_DUZENLEME ? '' : birimHtml('birimNormMsg');
  document.querySelectorAll('.cins-alan').forEach((el) => { if (!el.closest('#cins-kart')) el.style.display = E.N(S.params.cinsiyetAyri) === 1 ? '' : 'none'; });
  const tn = $('#tblnorm'); if (tn) { tn.classList.toggle('gz', !!S.ui.normGizle); $$('tr[data-gi]', tn).forEach((tr) => { const i = Number(tr.dataset.gi), r = R.norm.rows[i]; tr.classList.toggle('kullanilmaz', !E.blank(S.norm.gorevler[i].ad) && !(r.H > 0) && !(r.I > 0));
    const at = tr.querySelector('[data-atgorev]'); if (at) at.checked = S.norm.gorevler[i].atolye === 1;
    tr.classList.toggle('nk-eksik', r.L === 'EKSİK'); tr.classList.toggle('nk-fazla', r.L === 'FAZLA');   // satır boyama
    // branş öğretmeni ölçütü 25–29 sarı, 30 ve üzeri kırmızı (24 boyanmaz) – yalnız ölçüt hücresi
    const td = tr.querySelector(`[data-path="norm.gorevler.${i}.olcut"]`), uy = normSaatUyari(S.norm.gorevler[i]);
    if (td) { const c = td.closest('td'); c.classList.toggle('nk-24', uy === 24); c.classList.toggle('nk-30', uy === 30); c.title = uy === 30 ? 'Haftalık 30 saat ve üzeri' : (uy ? 'Haftalık 24 saatin üzerinde' : ''); } }); }
  // yeşil ders saati hücreleri: izin verilen aralığın dışı kırmızı (aralık 5. sınıfta seçilen programa göre değişir)
  $$('input.pdin').forEach((el) => {
    const p = el.dataset.path.split('.'), j = Number(p[3]), r = Number(p[4]), v = gp(S, el.dataset.path);
    const s = ((kolSonuc(yolKol(el.dataset.path)) || {}).sinir || []).find((x) => x[0] === r);
    const bad = !!s && !E.blank(v) && (v !== Math.round(v) || v < s[1] || v > s[2]);
    el.classList.toggle('ortakFark', bad); el.title = s ? `İzin verilen aralık: ${s[1]}–${s[2]} saat` + (bad ? ' – Eğitim Birimi ortak saatlerinden farklı' : '') : '';
  });
  // gri (belgedeki) saat değiştirildiyse açık sarı; uyarı ve farklar listesi
  $$('input.pdoz').forEach((el) => {
    const p = el.dataset.path.split('.'), j = Number(p[3]), r = Number(p[4]);
    const f = ((kolSonuc(yolKol(el.dataset.path)) || {}).fark || []).find((x) => x.r === r && !x.yesil) || null;
    el.classList.toggle('ortakFark', !!f); el.title = f ? `Belgedeki ortak saat: ${f.belge} – Eğitim Birimi ortak saatlerinden farklı` : '';
  });
  ingRender();      // İngilizce – Türk öğretmen kutuları ve toplam satırı (app_norm.js)
  // İngilizce (Native): İngilizce saatinden fazlası kırmızı (eski kayıt; hesapta İngilizce saatine indirilir)
  $$('input.natin').forEach((el) => {
    const x = kolSonuc(yolKol(el.dataset.path)) || {}, f = !!x.nativeFazla;
    el.classList.toggle('bad', f); el.title = f ? `Native saati İngilizce saatinden (${x.eff[6]}) fazla olamaz; hesapta ${x.eff[6]} saat alındı` : '';
  });
  const yn = $('#yasNot'); if (yn) yn.innerHTML = yasNotHtml();
  const fm = $('#ortakFarkMsg');
  if (fm) {
    const liste = ortakFarklar().map(ortakFarkYaz);
    fm.innerHTML = liste.length ? `<div class="msg w ortakFarkKutu"><b>⚠ Eğitim Birimi ortak saatlerinden farklı bir uygulama yapıldı; Eğitim Birimi ile görüşülmesi gerekir.</b> Hesap yeni saatlerle yapılıyor (${liste.length} hücre):<ul style="margin:4px 0 0 18px">${liste.map((x) => `<li>${x}</li>`).join('')}</ul></div>` : '';
  }
};

// ---------------------------------------------------------------- görünüm: İşletme Giderleri
// Okulist Analiz programının "gider" bölümü varsa (veri sözleşmesi 2) tek sütunlu görünüm: bu yıl tahmini faturalardan gelir;
// beş sütunlu giriş "ayrıntılı giriş" olarak açılabilir (orada elle yazılan satırda eski yöntem geçerlidir).
const FG = () => (S.fatura && S.fatura.gider && Array.isArray(S.fatura.gider.kalemler) && S.fatura.gider.kalemler.length ? S.fatura.gider : null);
const pctTr = (x) => { const v = Math.round(E.N(x) * 1000) / 10; return (v < 0 ? '−' : '') + '%' + Math.abs(v).toLocaleString('tr-TR'); };
// MEB artış sınırı dayanağı önerisi: Okulist Analiz programı BTSO'nun ÜFE / TÜFE tablosundan son açıklanan ayın
// “on iki aylık ortalamalara göre” oranlarını alır; burada yalnız gösterilir, düğmeyle uygulanır (oran Aralık açıklanınca kesinleşir)
function ufeTufeGecerli(u) {
  return !!(u && typeof u === 'object' && /^\d{4}-\d{2}$/.test(String(u.ay || '')) && [u.ufe, u.tufe, u.ortalama].every((x) => typeof x === 'number' && isFinite(x) && x > -50 && x < 300));
}
function ufeTufeHtml() {
  const u = S.fatura && S.fatura.ufeTufe; if (!ufeTufeGecerli(u)) return '';
  const p = (x) => '%' + NF2.format(x);
  const uygun = Math.abs(E.N(S.params.tefeTufe) * 100 - u.ortalama) < 0.005;
  return `Son açıklanan (${esc(u.ad || u.ay)}, on iki aylık ortalamalara göre): ÜFE <b>${p(u.ufe)}</b>, TÜFE <b>${p(u.tufe)}</b> → ortalama <b>${p(u.ortalama)}</b>
<span class="sub0">(${esc(u.kaynak || 'BTSO')}${u.alindi ? ', ' + esc(String(u.alindi).slice(0, 10).split('-').reverse().join('.')) + ' alındı' : ''}; Aralık verisi açıklanınca kesinleşir)</span>
${uygun ? ' ✓ uygulandı' : ' <button class="btn sm noprint" data-act="ufe-uygula">Bu ortalamayı uygula</button>'}`;
}
// V.1.1.7: geçen dönemin faturası olmayan ayları ortalamayla tamamlandıysa bildirilir
function eksikGecmisHtml() {
  const fg = FG(), g = fg && fg.gecenEksik; if (!g || !g.metin) return '';
  return `<div class="msg w" id="eksikGecmis">${esc(g.metin)}. Eksik ayların faturaları yüklenip veri yeniden gönderilirse hesap gerçek tutarlarla yapılır.</div>`;
}
function igOneriHtml() {     // enflasyon önerisi (yalnız öneri; düğmeyle uygulanır)
  const fg = FG(); if (!fg || fg.kurumBuyume === null || fg.kurumBuyume === undefined) return '';
  return `Fatura verisine göre kurumun düzenli giderleri son 12 ayda <b>${pctTr(fg.kurumBuyume)}</b> değişti (${esc(fg.buyumeDonemi || '')}; ${E.N(fg.kurumKalemSayisi)} kalem). Bu oran fiyat artışıyla alım miktarındaki değişimi birlikte içerir; enflasyon tahmini için <b>öneridir</b>. <button class="btn sm noprint" data-act="enf-oneri">Öneriyi genel enflasyona uygula</button>`;
}
function viewIg() {
  const fg = FG();
  if (!fg) return viewIgAyrinti() + kart26();
  const ust = `<div class="card"><h2>Gider tahmini – Okulist Analiz verisi</h2>
<p class="sub">Bu yıl tahmini her hesap kodunda faturalardan hesaplanır: <b>bu dönemin gerçekleşen ayları</b> (${esc(fg.gercekDonem || 'henüz yok')}) + <b>geçen dönemin kalan ayları</b> (${esc(fg.tahminDonem || '—')}) × (1 + büyüme).</p>${eksikGecmisHtml()}<details class="ayr"><summary>Ayrıntılar</summary><ul><li>Büyüme, kalemin son 12 ayının önceki 12 aya göre değişimidir.</li><li>Kalemin verisi azsa ya da değişimi olağan dışıysa (−%50’nin altı, +%100’ün üstü) kurum geneli oran kullanılır.</li><li>Kurum geneli oran da ölçülemiyorsa genel enflasyon kullanılır.</li><li>${DONEM(0)} tahmini = ${DONEM(-1)} (bu yıl) tahmini × (1 + enflasyon).</li><li><a class="lnk" data-go="mizan">Mizan</a> programdan dolar; bir hesap kodunda mizanda elle düzeltme yaparsanız (ya da satır eklerseniz) o kodun tahmini mizandaki farkla yeniden hesaplanır: gerçekleşen, geçen dönem ve kalan aylar düzeltme kadar değişir, büyüme oranı faturadan kalır. Dayanak sütununda “Mizandan (elle düzeltildi)” yazar.</li></ul></details>
<p class="sub">${igOneriHtml() || 'Kurum geneli büyüme ölçülemedi (en az 24 aylık fatura gerekir); genel enflasyon kullanılır.'}</p>
<div class="row noprint"><button class="btn sm" data-act="ig-ayrinti">${S.ui.igAyrinti ? 'Tek sütunlu görünüme dön' : 'Ayrıntılı giriş (beş sütun, mizan)'}</button><span class="o">${S.ui.igAyrinti ? 'Ayrıntılı girişte bir satıra elle yazılan tutar o satırda faturadan gelen tahminin yerine geçer.' : ''}</span></div></div>`;
  return ust + (S.ui.igAyrinti ? viewIgAyrinti() : viewIgTek()) + kart26();
}
function viewIgTek() {
  const KAL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'];
  const rows = S.ig.map((r, i) => {
    if (r.tip === 'bos') return '';
    if (r.tip === 'baslik') return `<tr class="sec"><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="13"></td></tr>`;
    if (r.tip === 'toplam') return `<tr class="tot"><td></td><td>${esc(r.ad)}${icPersonel(r.ad)}</td>${'<td></td>'.repeat(9)}<td class="n">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td></td></tr>`;
    if (r.tip === 'personel') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="8" class="o"><i>Bordro – Personel sayfasından gelir; sonuçta bir kez sayılır</i>${r.row === 6 ? outc('ekDers.not', 'txt') : ''}</td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    if (r.tip === 'norm') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="8" class="o"><i>Norm Kadro sayfası – otomatik</i></td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    return `<tr data-ii="${i}"><td>${esc(r.kod || '')}</td><td>${esc(r.ad || '')}<span class="kyn" data-kyn="${i}"></span>${kiraSec(r, i)}</td><td class="n o">${outc(`ig.rows.${i}.C`)}</td><td class="n o">${outc(`ig.rows.${i}.E`)}</td><td class="n o">${outc(`ig.rows.${i}.kalan`)}</td><td class="n o">${outc(`ig.rows.${i}.F`, 'pct')}</td><td class="l o" data-bk="${i}"></td><td class="n o">${outc(`ig.rows.${i}.G`)}</td><td class="inc">${inp(`ig.${i}.enf`, 'pct', { g: 'ig', r: i, c: 9, min: -1, max: 5, phf: `ig.rows.${i}.enf` })}</td><td class="n o">${outc(`ig.rows.${i}.H`)}</td><td class="inc">${inp(`ig.${i}.karar`, 'num', { g: 'ig', r: i, c: 11 })}</td><td class="n o"><b>${outc(`ig.rows.${i}.J`)}</b></td>
<td class="inc">${sel(`ig.${i}.dagitim`, E.DAG_LIST, { g: 'ig', r: i, c: 13 })}</td><td class="inc">${sel(`ig.${i}.kalem`, KAL, { g: 'ig', r: i, c: 14 })}</td><td class="inc">${inp(`ig.${i}.degisken`, 'pct', { g: 'ig', r: i, c: 15, min: 0, max: 1 })}</td></tr>`;
  }).join('');
  const bos = (n) => '<td></td>'.repeat(n);
  return `<div class="card"><h2>Genel işletme giderleri (7/A hesap planı ve sabit kıymet alımları)</h2>
${igYontemNotu()}
<p class="sub" id="igEnfOzet"></p><div id="igOgr"></div><div id="igBirikimli"></div><div class="ciftGider"></div>
<label class="noprint" style="font-size:13px"><input type="checkbox" data-ui="igGizle"${S.ui.igGizle ? ' checked' : ''}> Boş hesapları gizle (tutarı olmayan gider satırları)</label>
<div class="tw st igTw"><table id="tblig"><thead><tr><th>Hesap</th><th>Gider kalemi</th><th>Geçen dönem gerçekleşen (Eylül–Ağustos)</th><th>Bu dönem gerçekleşen<br><small>${esc(S.fatura.gider.gercekDonem || '—')}</small></th><th>Geçen dönemin kalan ayları</th><th>${IG_ENDEKS() ? 'Kalan ayların beklenen artışı<br><small>enflasyon + öğrenci</small>' : 'Büyüme'}</th><th>${IG_ENDEKS() ? 'Tahminin dayanağı' : 'Büyümenin dayanağı'}</th><th>${DONEM(-1)} (bu yıl) tahmini</th><th class="inh">Kaleme özel enflasyon (%)<br><small>boşsa genel oran</small></th><th>${DONEM(0)} tahmini</th><th class="inh">Bütçe kararı</th><th>KULLANILAN BÜTÇE</th><th class="inh">Dağıtım anahtarı</th><th class="inh">Ücret kalemi</th><th class="inh">Öğrenciye göre değişen pay (%)<br><small>0 = sabit, 100 = tam değişken</small></th></tr></thead>
<tbody>${rows}
<tr><td></td><td>Diğer Giderler (Varsayımlar’dan)</td><td colspan="9" class="o"><i><a class="lnk" data-go="varsayim">Varsayımlar</a> – faturasız giderler, ${DONEM(0)} tutarı (büyüme ve enflasyon uygulanmaz)</i></td><td class="n o">${outc('ig.top.diger')}</td><td class="c o">Öğrenci</td><td class="c o">Eğitim</td><td class="c o">sabit</td></tr>
${satir26(9)}
${satirEk(9)}
<tr class="tot"><td></td><td>TOPLAM GİDER</td>${bos(9)}<td class="n">${outc('ig.top.giderToplam')}</td>${bos(3)}</tr>
<tr><td></td><td>TOPLAM GİDER’in içinde: Personel (740.01 + 740.02 + 770.01)</td><td colspan="9"></td><td class="n">${outc('ig.top.personel')}</td>${bos(3)}</tr>
<tr><td></td><td>TOPLAM GİDER’in içinde: Norm kadro açığı</td><td colspan="9"></td><td class="n">${outc('ozet.normAcik')}</td>${bos(3)}</tr>
<tr><td></td><td>TOPLAM GİDER’in içinde: Personel dışı işletme gideri</td><td colspan="9"></td><td class="n">${outc('ig.top.isletmeGider')}</td>${bos(3)}</tr></tbody></table></div></div>`;
}
// 260 / 264 yatırımları: fatura verisindeki gerçekleşen alım yalnız öneridir, “Hesaba kat” ile yazılır.
const ONERI26 = (kod) => { const fg = FG(); return fg ? Math.round(fg.kalemler.filter((k) => k && String(k.kod).indexOf(kod) === 0).reduce((t, k) => t + E.N(k.gercek), 0) * 100) / 100 : 0; };
function kart26() {
  const n = (k, o) => `<td class="inc">${inp('params.' + k, 'num', Object.assign({ g: 'i26', min: 0 }, o))}</td>`;
  const sat = (kod, ad, r) => `<tr><td>${kod}</td><td>${ad}</td><td class="n o">${ONERI26(kod) > 0 ? fmt(ONERI26(kod), 'int') : '–'}</td>${n('alim' + kod, { r, c: 0 })}${n('omur' + kod, { r, c: 1, phf: `ig.top.y26.satir.${r}.omur` })}${n('plan' + kod, { r, c: 2 })}${kod === '264' ? n('kalanKira264', { r, c: 3, phf: 'ig.top.y26.satir.1.omurPlan' }) : `<td class="n o">${outc('ig.top.y26.satir.0.omurPlan')}</td>`}<td class="n">${outc(`ig.top.y26.satir.${r}.amort`)}</td></tr>`;
  return `<div class="card" id="kart26"><h2>260 Haklar ve 264 Özel maliyetler (yatırım)</h2>
<div class="tw"><table><thead><tr><th></th><th>253–255 Sabit kıymetler</th><th>260 / 264 Haklar ve özel maliyetler</th></tr></thead><tbody>
<tr><td>Gider tablosu, ücret ve vergi öncesi kâr</td><td class="l">alımın tamamı</td><td class="l">yalnız amortismanı</td></tr>
<tr><td>Kurumlar vergisi</td><td class="l">yalnız amortismanı</td><td class="l">yalnız amortismanı</td></tr>
<tr><td>Nakit akışı</td><td class="l">alımın tamamı + KDV</td><td class="l">alımın tamamı + KDV</td></tr></tbody></table></div>
<div id="oneri26"></div>
<div class="tw"><table id="tbl26"><thead><tr><th>Hesap</th><th>Ad</th><th>Faturalardaki alım<br><small>${esc((FG() || {}).gercekDonem || '—')}</small></th><th class="inh">${DONEM(-1)} alımı</th><th class="inh">Süre (yıl)<br><small>264: kira süresi</small></th><th class="inh">${DONEM(0)} yılında planlanan alım</th><th class="inh">Planlanan alımın süresi (yıl)<br><small>264: kalan kira süresi</small></th><th>${DONEM(0)} amortismanı</th></tr></thead><tbody>
${sat('260', 'Haklar', 0)}${sat('264', 'Özel maliyetler', 1)}
<tr><td></td><td>Önceki yıllarda alınanların ${DONEM(0)} amortismanı</td><td colspan="5"></td>${n('amort26Onceki', { r: 2, c: 2 })}</tr>
<tr class="tot"><td></td><td>TOPLAM AMORTİSMAN (gidere yazılan)</td><td colspan="5"></td><td class="n">${outc('ig.top.t26')}</td></tr></tbody></table></div>
<div class="fld"><label>Planlanan alımın ödeneceği ay</label>${sel('params.planAy26', ['Eylül', 'Ekim', 'Kasım', 'Aralık', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos'].map((a, i) => [i, a]), { t: 'sel-n' })}<span class="unit"></span><div class="hint">Boşsa Ağustos.</div></div>
<p class="sub" id="not26"></p>
<details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Süre</b> boşsa: 260’ta 15 yıl (satın alınan yazılımda 3 yazılır), 264’te kira süresi belli değilse 5 yıl. Kira 5 yıldan uzunsa da kira süresi yazılır.</li><li>Her alım kendi yılından başlar: planlanan 264 alımı <b>kalan</b> kira süresine bölünür (boşsa kira süresi − 1).</li><li>Amortisman Eğitim ücretine, şube sayısına göre dağıtılır.</li><li>Planlanan alımın KDV’si Varsayımlar’daki varsayılan alış KDV oranıyla hesaplanır.</li><li>Yıl devrinde süren alımların amortismanı “önceki yıllarda alınanlar”a taşınır; süresi biteni oradan düşün.</li></ul></details>
<p class="sub">Vergi kuralı esas alınmıştır (VUK 327). Muhasebe Sistemi Tebliği'ne göre kayıt farklı olabilir; mali müşavirinizle teyit edin.</p></div>`;
}
RENDER.kart26 = function () {
  if (!$('#kart26')) return;
  const y = R.ig.top.y26, fark = ['260', '264'].filter((k) => ONERI26(k) > 0 && Math.abs(ONERI26(k) - E.N(S.params['alim' + k])) >= 1);
  $('#oneri26').innerHTML = fark.length ? `<div class="msg i">Faturalarda ${fark.map((k) => `<b>${k}</b> hesabında ${fmt(ONERI26(k), 'int')} TL`).join(', ')} alım var; ${fark.some((k) => !E.blank(S.params['alim' + k])) ? 'buradaki tutar farklı' : 'hesaba katılmadı'}. <button class="btn sm noprint" data-act="kat-26">Hesaba kat</button></div>` : '';
  const alt = y.satir.filter((x) => x.altinda);
  $('#not26').innerHTML = alt.length ? `${alt.map((x) => x.kod).join(' ve ')}: planlanan alım demirbaş sınırını (${fmt(y.sinir, 'int')} TL) aşmadığı için tamamı ${DONEM(0)} gideridir.` : '';
};
const satir26 = (bos) => `<tr><td></td><td>260 / 264 amortismanı</td><td colspan="${bos}" class="o"><i>Haklar ve özel maliyetler – aşağıdaki tablodan</i></td><td class="n o">${outc('ig.top.t26')}</td><td class="c o">Şube</td><td class="c o">Eğitim</td><td class="c o">sabit</td></tr>`;
// gelirle orantılı giderler (V.1.2): yalnız tutarı olan satır görünür (RENDER.ig)
const icPersonel = (ad) => (/^7[47]0/.test(String(ad)) ? `<br><small class="o">Personel sayfasından gelen ${/^740/.test(String(ad)) ? '740.01, 740.02 ve norm açığı' : '770.01'} dahil; sonuçta bir kez sayılır</small>` : '');
const EK_GIDER = [['780', 'POS komisyonu / taksit maliyeti', 'pos'], ['', 'Tahsil edilemeyen alacak', 'tahsil'], ['', 'Yıl içi ayrılış (alınmayan ücret − azalan gider)', 'ayrilis']];
const satirEk = (bos) => EK_GIDER.map(([kod, ad, k]) => `<tr class="ekgider" data-ek="${k}" style="display:none"><td>${kod}</td><td>${ad}</td><td colspan="${bos}" class="o"><i><a class="lnk" data-go="varsayim">Varsayımlar</a> – otomatik</i></td><td class="n o">${outc('ek.' + k)}</td><td class="c o">Öğrenci</td><td class="c o">Eğitim</td><td class="c o">değişken</td></tr>`).join('');
const kiraSec = (r, i) => (r.kiraTip || E.kiraAdi(r.ad) ? `<div style="max-width:210px" title="Yalnız elle yazılan tutar için; faturadan gelen kira brüttür.">${sel(`ig.${i}.kiraTip`, KIRA_SEC)}<small class="o" data-kira="${i}" style="display:block"></small></div>` : '');
const IG_ENDEKS = () => S.params.giderYontem === 'endeks';
// İşletme Giderleri açıklaması (yönteme göre); fatura verili ve ayrıntılı görünüm ortak
function igYontemNotu() {
  if (!IG_ENDEKS()) return `<p class="sub"><b>Kaleme özel enflasyon</b> boşsa genel oran (silik rakam) kullanılır. <b>Bütçe kararı</b> doluysa o kullanılır. <b>253–255 sabit kıymet alımları</b> doğrudan maliyete eklenir. <b>Öğrenciye göre değişen pay</b> yalnız <a class="lnk" data-go="senaryo">Senaryolar</a> ekranında kullanılır. Faturasız giderler <a class="lnk" data-go="varsayim">Varsayımlar</a> ekranındaki Diğer Giderler’e yazılır.</p>`;
  return `<p class="sub"><b>${DONEM(-1)} (bu yıl) tahmini</b> = netleşen aylar + geçen yılın kalan ayları × aylık enflasyon × (1 + değişen pay × öğrenci artışı). <b>${DONEM(0)} tahmini</b> = bu yılın her ayı × aylık enflasyon × (1 + değişen pay × bütçe yılı öğrenci artışı).</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Aylık enflasyon (kayan 12 ay):</b> Varsayımlar’daki yıllık oranlar aylık bileşik artışa çevrilir; her ayın artışı geçen yılın aynı ayına göredir ve aradaki 12 ayın düştüğü takvim yıllarının oranlarıyla bulunur. ${YIL(-1)} ve öncesi için “(ÜFE + TÜFE) / 2” kutusu, ${YIL(0)} ve ${YIL(1)} için yıllık enflasyon tahmini kutuları kullanılır (${YIL(1)} boşsa ${YIL(0)} oranı).</li><li>Kalemin aylık dağılımı (fatura verisi) ağırlıktır: kışın yoğun gider kışın artışını alır. Mizan ya da elle girilen satırda Eylül–Kasım 3 ay, geçen yılın kalan tutarı 9 aya eşit sayılır; Ağustos tutarları kullanılmaz.</li><li><b>Öğrenciye göre değişen pay</b> hesaba girer: 0 = öğrenci sayısından bağımsız, 100 = öğrenciyle aynı oranda değişir. Senaryolar da bu payı kullanır.</li><li>Kalemin kendi büyüme oranı kullanılmaz; <a class="lnk" data-go="ozet">Sonuç (ayrıntı)</a> › Kontroller’de kalemin gerçek değişimi beklenenden 25 puandan çok saparsa uyarı çıkar.</li><li>Geçen yıl tutarı olmayan <b>yeni kalem</b> gerçekleşen aylardan yıla oranlanır; yalnız bir ayda görülen yeni kalem (tek seferlik olabilir) oranlanmaz.</li><li><b>Kaleme özel enflasyon</b> doluysa bütün yıla yalnız o oran (öğrenci etkisiyle) uygulanır; <b>Bütçe kararı</b> doluysa o kullanılır. <b>253–255 sabit kıymet alımları</b> doğrudan maliyete eklenir. Faturasız giderler <a class="lnk" data-go="varsayim">Varsayımlar</a> ekranındaki Diğer Giderler’e yazılır.</li></ul></details>`;
}
function igOgrNotu() {
  const o = R.ig && R.ig.top && R.ig.top.ogr; if (!o || !IG_ENDEKS()) return '';
  const bu = o.gecenYok ? `geçen yıl öğrenci sayısı bulunamadı – bu yılın öğrenci etkisi 0 (Okulist Analiz satış faturası verisiyle gelir)` : `bu yıl ${fmt(o.bu, 'int')} öğrenci (${esc(o.ay)}), geçen yıl ${fmt(o.gecen, 'int')} (${esc(o.gecenAy)}) → ${pctTr(o.artisBu)}`;
  const by = o.mevcut > 0 ? `bütçe yılı ${fmt(o.butce, 'int')} öğrenci, ${o.taban !== o.mevcut ? `bu yıl toplam ${fmt(o.taban, 'int')} (mezun olacak ${fmt(o.mezun, 'int')} dahil)` : `mevcut ${fmt(o.mevcut, 'int')}`} → ${pctTr(o.artisBy)}` : 'mevcut öğrenci girilmedi – bütçe yılı öğrenci etkisi 0';
  return `<p class="sub" style="margin-top:0">Öğrenci etkisi: ${bu}; ${by}.</p>`;
}
const BUYUME_DAYANAK = { enflasyon: 'Enflasyon ((ÜFE + TÜFE) / 2, aylık artış)', kalem: 'Kalemin kendi değişimi (bu dönemki aylar ÷ geçen dönemin aynı ayları)', kurum: 'Kurum geneli (kalemin verisi az)', olagandisi: 'Kurum geneli', yeni: 'Yeni kalem: gerçekleşen yıla oranlandı', tek_seferlik: 'Yeni kalem, yalnız bir ayda görüldü – tek seferlik olabilir: yıla oranlanmadı', yeni_tek: 'Yeni kalem: gerçekleşen yıla oranlandı – tek seferlik olabilir (henüz tek ay var)', yok: 'Genel enflasyon (ölçülemedi)', endeks: 'Geçen yılın aynı ayları × aylık enflasyon × öğrenci etkisi' };
function viewIgAyrinti() {
  const KAL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'];
  const rows = S.ig.map((r, i) => {
    if (r.tip === 'bos') return '';
    const FB = !!(S.fatura && (S.fatura.gider || (Array.isArray(S.mizan) && S.mizan.length)));
    const I = (path, c, o) => `<td class="inc">${inp(`ig.${i}.${path}`, 'num', Object.assign({ g: 'ig', r: i, c, belge: FB && !!(o && o.phf) }, o || {}))}</td>`;
    const a = `<td>${esc(r.kod || '')}</td><td>${esc(r.ad || '')}<span class="kyn" data-kyn="${i}"></span>${kiraSec(r, i)}</td>`;
    if (r.tip === 'baslik') return `<tr class="sec"><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="14"></td></tr>`;
    if (r.tip === 'toplam') return `<tr class="tot"><td></td><td>${esc(r.ad)}${icPersonel(r.ad)}</td>${'<td></td>'.repeat(10)}<td class="n">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td></td></tr>`;
    if (r.tip === 'personel') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="9" class="o"><i>Bordro – Personel sayfasından gelir; sonuçta bir kez sayılır</i>${r.row === 6 ? outc('ekDers.not', 'txt') : ''}</td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    if (r.tip === 'norm') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="9" class="o"><i>Norm Kadro sayfası – otomatik</i></td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    const kn = String(r.kod) === '740.04' ? `<tr class="kitapnot" data-kn="${i}" style="display:none"><td></td><td colspan="15" class="o"><small>ⓘ Kitap alımının zamanı yıldan yıla değişebilir; bu oran olağandışı görünüyor. Gerekirse Bütçe Kararı’na tutarı elle yazın.</small></td></tr>` : '';
    return `<tr data-ii="${i}">${a}${I('c', 2, { phf: `ig.rows.${i}.C` })}${I('d', 3, { phf: `ig.rows.${i}.D` })}${I('e', 4, { phf: `ig.rows.${i}.E` })}${I('da', 5, { phf: `ig.rows.${i}.DA` })}${I('ea', 6, { phf: `ig.rows.${i}.EA` })}<td class="n o">${outc(`ig.rows.${i}.F`, 'pct')}</td><td class="n o">${outc(`ig.rows.${i}.G`)}</td><td class="inc">${inp(`ig.${i}.enf`, 'pct', { g: 'ig', r: i, c: 9, min: -1, max: 5, phf: `ig.rows.${i}.enf` })}</td><td class="n o">${outc(`ig.rows.${i}.H`)}</td>${I('karar', 11)}<td class="n o"><b>${outc(`ig.rows.${i}.J`)}</b></td>
<td class="inc">${sel(`ig.${i}.dagitim`, E.DAG_LIST, { g: 'ig', r: i, c: 13 })}</td><td class="inc">${sel(`ig.${i}.kalem`, KAL, { g: 'ig', r: i, c: 14 })}</td><td class="inc">${inp(`ig.${i}.degisken`, 'pct', { g: 'ig', r: i, c: 15, min: 0, max: 1 })}</td></tr>${kn}`;
  }).join('');
  const bos = (n) => '<td></td>'.repeat(n);
  return `<div class="card"><h2>Genel işletme giderleri (7/A hesap planı ve sabit kıymet alımları)</h2>
<p class="sub">Geçen yıl tam dönem (Eylül–Ağustos), Eylül–Kasım (3 ay)${IG_ENDEKS() ? '' : ' ve Ağustos (1 ay)'} gerçekleşenlerini girin ya da <a class="lnk" data-go="mizan">Mizan</a> sayfasına yapıştırın. Bu yıl tahmini ve ${DONEM(0)} tahmini kendiliğinden hesaplanır.</p>${IG_ENDEKS() ? igYontemNotu() + '<p class="sub" id="igEnfOzet"></p><div id="igOgr"></div><div id="igBirikimli"></div>' : ''}<details class="ayr"${IG_ENDEKS() ? ' style="display:none"' : ''}><summary>Ayrıntılar</summary><ul><li>Mizan sayfasına Okulist Analiz programının Bütçe Tablosu ya da mizan yapıştırılır. Hücre boşsa yapıştırılan tutar silik rakamla görünür ve kullanılır; elle yazarsanız o geçerlidir.</li><li><b>Büyüme (Ağustos–Kasım karşılaştırması)</b> = (bu yıl Ağustos + Eylül–Kasım) ÷ (geçen yıl Ağustos + Eylül–Kasım) − 1.</li><li>Okul açılışı alımları bazı yıllar Ağustos’a, bazı yıllar Eylül’e düştüğü için Ağustos da karşılaştırmaya katılır. Ağustos tutarları yalnız büyümede kullanılır.</li><li>Bu yıl tahmini = Eylül–Kasım gerçekleşeni + (geçen yıl tam dönem − geçen yıl Eylül–Kasım) × (1 + büyüme).</li><li>${DONEM(0)} tahmini = ${DONEM(-1)} (bu yıl) tahmini × (1 + enflasyon).</li><li><b>Kaleme özel enflasyon</b> boşsa genel oran (silik rakam) kullanılır.</li><li>Geçen yıl tutarı olmayan <b>yeni kalemde</b> bu yılın Eylül–Kasım tutarı yıllığa çevrilir (× 4). Mevsimlik ya da tek seferlik yeni giderde doğru tutarı Bütçe kararına yazın.</li><li><b>Bütçe kararı</b> doluysa o kullanılır.</li><li><b>253–255 sabit kıymet alımları</b> (demirbaş, taşıt, tesis) doğrudan maliyete eklenir; amortisman ayrıca girilmez.</li><li><b>Öğrenciye göre değişen pay</b> yalnız <a class="lnk" data-go="senaryo">Senaryolar</a> ekranında kullanılır.</li><li>Faturasız giderler <a class="lnk" data-go="varsayim">Varsayımlar</a> ekranındaki Diğer Giderler’e yazılır.</li></ul></details>
<p class="sub" id="igEnfOzet"></p><div id="igBirikimli"></div><div class="ciftGider"></div>
<label class="noprint" style="font-size:13px"><input type="checkbox" data-ui="igGizle"${S.ui.igGizle ? ' checked' : ''}> Boş hesapları gizle (tutarı olmayan gider satırları)</label>
<div class="tw st igTw"><table id="tblig"><thead><tr><th>Hesap</th><th>Gider kalemi</th><th class="inh">Geçen yıl gerçekleşen (tam dönem)</th><th class="inh">Geçen yıl Eylül–Kasım</th><th class="inh">Bu yıl Eylül–Kasım</th><th class="inh">Geçen yıl Ağustos${IG_ENDEKS() ? '<br><small>(enflasyon + öğrenci endeksi yönteminde kullanılmaz)</small>' : ''}</th><th class="inh">Bu yıl Ağustos${IG_ENDEKS() ? '<br><small>(enflasyon + öğrenci endeksi yönteminde kullanılmaz)</small>' : ''}</th><th>${IG_ENDEKS() ? 'Kalan ayların beklenen artışı (enflasyon + öğrenci)' : 'Büyüme (Ağustos–Kasım karşılaştırması)'}</th><th>${DONEM(-1)} (bu yıl) tahmini</th><th class="inh">Kaleme özel enflasyon (%)<br><small>boşsa genel oran</small></th><th>${DONEM(0)} tahmini</th><th class="inh">Bütçe kararı</th><th>KULLANILAN BÜTÇE</th><th class="inh">Dağıtım anahtarı</th><th class="inh">Ücret kalemi</th><th class="inh">Öğrenciye göre değişen pay (%)<br><small>0 = sabit, 100 = tam değişken</small></th></tr></thead>
<tbody>${rows}
<tr><td></td><td>Diğer Giderler (Varsayımlar’dan)</td><td colspan="10" class="o"><i><a class="lnk" data-go="varsayim">Varsayımlar</a> – faturasız giderler, ${DONEM(0)} tutarı (büyüme ve enflasyon uygulanmaz)</i></td><td class="n o">${outc('ig.top.diger')}</td><td class="c o">Öğrenci</td><td class="c o">Eğitim</td><td class="c o">sabit</td></tr>
${satir26(10)}
${satirEk(10)}
<tr class="tot"><td></td><td>TOPLAM GİDER</td>${bos(10)}<td class="n">${outc('ig.top.giderToplam')}</td>${bos(3)}</tr>
<tr><td></td><td>TOPLAM GİDER’in içinde: Personel (740.01 + 740.02 + 770.01)</td><td colspan="10"></td><td class="n">${outc('ig.top.personel')}</td>${bos(3)}</tr>
<tr><td></td><td>TOPLAM GİDER’in içinde: Norm kadro açığı</td><td colspan="10"></td><td class="n">${outc('ozet.normAcik')}</td>${bos(3)}</tr>
<tr><td></td><td>TOPLAM GİDER’in içinde: Personel dışı işletme gideri</td><td colspan="10"></td><td class="n">${outc('ig.top.isletmeGider')}</td>${bos(3)}</tr></tbody></table></div></div>`;
}

// Sabit başlık düzeni: sütun başlığının altında yalnız içinde bulunulan grubun başlığı durur; sonraki grup (ya da grubun toplamından
// sonraki satır) yukarı gelince onu iter. Konum yalnız kaydırmaya bağlıdır; hesaba ve kayda dokunmaz.
function igGrupSec(satirlar, ust) {      // satirlar: [{ bas, son, y, h }] (görünen satırlar, tablodaki yerleriyle); ust: görünen ilk satırın yeri
  let a = -1; satirlar.forEach((s, i) => { if (s.bas && s.y <= ust) a = i; });
  if (a < 0) return { i: -1, it: 0 };
  let b = satirlar.findIndex((s, i) => i > a && s.bas);
  if (b < 0) b = satirlar.length;
  for (let i = a + 1; i < b; i++) if (satirlar[i].son) { b = i + 1; break; }
  if (b >= satirlar.length) return { i: a, it: 0 };
  const it = Math.min(0, satirlar[b].y - ust - satirlar[a].h);
  return it <= -satirlar[a].h ? { i: -1, it: 0 } : { i: a, it };
}
function igSabitle() {
  const t = $('#tblig'), tw = t && t.closest('.tw'), bas = t && t.tHead; if (!bas) return;
  const hb = bas.getBoundingClientRect().height; if (!(hb > 0)) return;      // sayfa görünmüyor
  const g1 = bas.rows[0].cells[0].getBoundingClientRect().width, g2 = bas.rows[0].cells[1].getBoundingClientRect().width;
  const tr = Array.from(t.tBodies[0].rows).filter((r) => r.offsetHeight > 0);
  const s = igGrupSec(tr.map((r) => ({ bas: r.classList.contains('sec'), son: r.classList.contains('tot'), y: r.offsetTop, h: r.offsetHeight })), tw.scrollTop + hb);
  tr.forEach((r, i) => { if (r.classList.contains('sec')) r.classList.toggle('igSabit', i === s.i); });
  const yaz = (k, v) => { if (t.style.getPropertyValue(k) !== v) t.style.setProperty(k, v); };
  yaz('--ic1', g1 + 'px'); yaz('--igb', hb + 'px'); yaz('--igit', s.it + 'px');
  // klavyeyle gezinirken kutu sabit başlığın ya da sabit sütunların altında kalmaz
  tw.style.scrollPaddingTop = (hb + (tr.length ? Math.max(0, ...tr.filter((r) => r.classList.contains('sec')).map((r) => r.offsetHeight)) : 0)) + 'px';
  tw.style.scrollPaddingLeft = (g1 + (getComputedStyle(bas.rows[0].cells[1]).left === 'auto' ? 0 : g2)) + 'px';
}
// Öbür geniş tablolar (.sbt; s1 / s2 / s3: solda sabit kalan sütun sayısı): başlık satırları, içinde bulunulan grubun başlığı ve ilk sütunlar sabittir.
// Başlık birden çok satırsa ve hücreler birleşikse sabit hücre, hücrenin gerçek sütunundan bulunur.
function sbtSabitle(tw) {
  const t = tw.querySelector('table'), bas = t && t.tHead; if (!bas || !bas.rows.length) return;
  const hb = bas.getBoundingClientRect().height; if (!(hb > 0)) return;      // sayfa görünmüyor
  const n = tw.classList.contains('s3') ? 3 : tw.classList.contains('s2') ? 2 : 1, yaz = (e, k, v) => { if (e.style.getPropertyValue(k) !== v) e.style.setProperty(k, v); };
  const dolu = [], sol = []; let ust = 0;
  Array.from(bas.rows).forEach((r, i) => {
    let c = 0; dolu[i] = dolu[i] || [];
    Array.from(r.cells).forEach((h) => {
      if (!h.offsetWidth) return;
      while (dolu[i][c]) c++;
      const cs = h.colSpan || 1, rs = h.rowSpan || 1;
      for (let a = 0; a < rs; a++) { dolu[i + a] = dolu[i + a] || []; for (let b = 0; b < cs; b++) dolu[i + a][c + b] = 1; }
      if (cs === 1 && c < n && sol[c] === undefined) sol[c] = h.getBoundingClientRect().width;
      h.dataset.sk = c < n ? String(c + 1) : ''; yaz(h, '--st', (ust ? Math.floor(ust) - 1 : 0) + 'px'); c += cs;
    });
    ust += r.getBoundingClientRect().height;
  });
  yaz(t, '--c2', (sol[0] || 0) + 'px'); yaz(t, '--c3', (sol[0] || 0) + (sol[1] || 0) + 'px'); yaz(t, '--igb', hb + 'px');
  const tr = Array.from(t.tBodies[0].rows).filter((r) => r.offsetHeight > 0), var_ = tr.some((r) => r.classList.contains('sec'));
  if (var_) {
    const s = igGrupSec(tr.map((r) => ({ bas: r.classList.contains('sec'), son: false, y: r.offsetTop, h: r.offsetHeight })), tw.scrollTop + hb);
    tr.forEach((r, i) => { if (r.classList.contains('sec')) r.classList.toggle('igSabit', i === s.i); }); yaz(t, '--igit', s.it + 'px');
  }
  tw.style.scrollPaddingTop = hb + 'px'; tw.style.scrollPaddingLeft = sol.slice(0, n).reduce((a, b) => a + (b || 0), 0) + 'px';      // klavyeyle gezinirken kutu altta kalmaz
}
document.addEventListener('scroll', (e) => { const x = e.target; if (!x || !x.classList) return; if (x.classList.contains('igTw')) igSabitle(); else if (x.classList.contains('sbt')) sbtSabitle(x); }, true);
window.addEventListener('resize', () => { igSabitle(); $$('.view.act .sbt').forEach(sbtSabitle); });
RENDER.ig = function () {
  RENDER.kart26();
  const t = $('#tblig'); if (!t) return;
  t.classList.toggle('gz', !!S.ui.igGizle);
  $$('small[data-kira]', t).forEach((el) => { const r = R.ig.rows[Number(el.dataset.kira)]; el.innerHTML = kiraYazisi(r.ad, S.ig[Number(el.dataset.kira)].kiraTip, r.elleTutar, r.kiraNetJ || r.J, r.J); });
  $$('.ciftGider').forEach((el) => { el.innerHTML = ciftGiderHtml(); });
  $$('tr[data-ek]', t).forEach((tr) => { tr.style.display = Math.abs(R.ek[tr.dataset.ek]) > 0.5 ? '' : 'none'; });
  $$('tr[data-ii]', t).forEach((tr) => { const r = R.ig.rows[Number(tr.dataset.ii)]; tr.classList.toggle('kullanilmaz', !(r.J > 0) && !(r.C > 0) && !(r.D > 0) && !(r.E > 0) && !(r.DA > 0) && !(r.EA > 0)); });
  $$('tr[data-kn]', t).forEach((tr) => { tr.style.display = R.ig.rows[Number(tr.dataset.kn)].kitapNot ? '' : 'none'; });
  $$('td[data-bk]', t).forEach((td) => {     // tek sütunlu görünüm: büyümenin dayanağı
    const r = R.ig.rows[Number(td.dataset.bk)];
    td.textContent = r.kaynak === 'fatura' ? (r.mizanYerine ? 'Kendi mizanınızdan (faturanın yerine) · ' : (r.mizanElle ? 'Mizandan (elle düzeltildi) · ' : '')) + (BUYUME_DAYANAK[r.buyumeKaynak] || '') + (r.buyumeKaynak === 'olagandisi' && r.kalemBuyume !== null && r.kalemBuyume !== undefined ? ` (kalemin değişimi ${pctTr(r.kalemBuyume)}, olağan dışı)` : '')
      : (r.kaynak === 'elle' ? 'Ayrıntılı girişte elle yazıldı' : (r.kaynak === 'mizan' ? (IG_ENDEKS() ? 'Mizan · ' + BUYUME_DAYANAK.endeks : 'Mizan (Ağustos–Kasım karşılaştırması)') : ''));
  });
  // değerin kaynağı: fatura / mizan / elle – ve mizanın “bu yıl Eylül–Kasım”ı geçen yılın tam döneminden küçük değilse birikimli olabilir
  const bir = [];
  $$('span[data-kyn]', t).forEach((sp) => {
    const i = Number(sp.dataset.kyn), r = R.ig.rows[i], g_ = S.ig[i] || {};
    const mizandan = (r.kaynak === 'mizan' && E.blank(g_.e)) || (r.kaynak === 'fatura' && r.mizanYerine);
    const birikimli = mizandan && r.C > 0 && r.E > 0 && r.E >= r.C;
    if (birikimli) bir.push(String(r.kod));
    const tutarYok = !(r.C > 0 || r.D > 0 || r.E > 0 || r.DA > 0 || r.EA > 0);     // tutarı olmayan satırda kaynak yazılmaz
    const ad = tutarYok && r.kaynak !== 'elle' ? '' : r.kaynak === 'fatura' ? (r.mizanYerine ? 'mizan' : (r.mizanElle ? 'fatura + mizan düzeltmesi' : 'fatura')) : (r.kaynak === 'mizan' ? 'mizan' : (r.kaynak === 'elle' ? 'elle' : ''));
    sp.textContent = ad ? ` · ${ad}${birikimli ? ' ⚠' : ''}` : '';
    sp.className = 'kyn kyn-' + (r.kaynak || 'bos') + (birikimli ? ' kyn-uyari' : '');
    sp.title = ad ? 'Tutarın kaynağı: ' + ({ fatura: 'Okulist Analiz fatura verisi', mizan: 'Mizan sayfası', elle: 'bu sayfada elle yazıldı (fatura / mizan verisi bu satırda kullanılmaz)' })[r.kaynak] + (birikimli ? ' – mizan yıl başından birikimli olabilir' : '') : '';
  });
  const bu = $('#igBirikimli');
  if (bu) bu.innerHTML = bir.length ? `<div class="msg w">⚠ <b>Mizan yıl başından birikimli olabilir:</b> ${esc(bir.slice(0, 8).join(', '))}${bir.length > 8 ? ' …' : ''} hesabında mizandan gelen “Bu yıl Eylül–Kasım” tutarı aynı kodun “Geçen yıl tam dönem” tutarına eşit ya da ondan büyük. Mizan yalnız Eylül–Kasım dönemini değil yılın başından bugüne kadarki tutarı gösteriyor olabilir; <a class="lnk" data-go="mizan">Mizan</a> sayfasında dönemi denetleyin.</div>` : '';
  const n = R.ig.top.enfOzel, g = fmt(E.N(S.params.enflasyon), 'pct');
  const iki = !E.blank(S.params.enflasyon2), g2 = iki ? fmt(E.N(S.params.enflasyon2), 'pct') : '';
  const genel = IG_ENDEKS() ? `aylık enflasyon (kayan 12 ay): Eylül–Aralık ${YIL(0)} ortalama ${fmt(R.ig.top.enfEA, 'pct')}, Ocak–Ağustos ${YIL(1)} ortalama ${fmt(R.ig.top.enfOA, 'pct')} (kalemin aylık dağılımına göre ağırlıklı – silik rakam)`
    : (iki ? `Eylül–Aralık ${YIL(0)} ${g}, Ocak–Ağustos ${YIL(1)} ${g2} (${YIL(1)} tahmini; kalemin aylık dağılımına göre ağırlıklı – silik rakam)` : `genel oran (${g})`);
  const og = $('#igOgr'); if (og) og.innerHTML = igOgrNotu();
  // innerHTML: genel metnindeki YIL() etiketleri <span> üretir (textContent ile kod düz metin görünür); n sayı, g / g2 fmt çıktısı, kullanıcı metni yok
  const eo = $('#igEnfOzet'); if (eo) eo.innerHTML = n ? `Kaleme özel enflasyon ${n} kalemde kullanılıyor; diğer kalemlerde ${genel}.` : `Tüm kalemlerde ${genel} kullanılıyor; kaleme özel oran girilmedi.`;
  igSabitle();
};
document.addEventListener('change', (e) => { const el = e.target; if (el && el.dataset && el.dataset.ui) { S.ui[el.dataset.ui] = !!el.checked; touch(); } });
document.addEventListener('change', (e) => { if (e.target && e.target.id === 'advp') { const t = $('#tblpers'); if (t) t.classList.toggle('showadv', e.target.checked); } });
