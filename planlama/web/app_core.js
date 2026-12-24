'use strict';
/* Kayıt Ücreti Planlama – arayüz çekirdeği (durum, kayıt, giriş hücreleri, tablolar) */
const E = Engine;
const KADEME = E.KADEME, AYLAR = E.AYLAR;
// Tarayıcı kaydı KURUM BAŞINA ayrıdır (bildirim 26.11.2026: Kuzey dosyası açılınca tarayıcıdaki Güney çalışması geliyordu
// bütün Kayıt Ücreti dosyaları tarayıcıda aynı yeri kullanıyordu). Okulist Analiz'in ürettiği dosya kendi kurumunun yerini açar;
// boş çalışma (gömülü verisiz dosya) genel yeri kullanır. Eski sürümde genel yere kaydedilmiş kuruma bağlı çalışma kendi yerine taşınır.
const STORE_BASE = 'kucret_planlama_v1';
let STORE_KEY = STORE_BASE;
const kurumAdiAnahtar = (k) => String(k || '').trim().toLocaleLowerCase('tr-TR').replace(/\s+/g, ' ');
const kurumDepoAnahtari = (k) => STORE_BASE + '|kurum|' + kurumAdiAnahtar(k);
function okuDepo(k) { try { const t = localStorage.getItem(k); return t ? JSON.parse(t) : null; } catch (e) { STORAGE_OK = false; return null; } }
let DEPO_NOTU = null;
// Çalışmanın kimin olduğu: okul adı gerçek bir adsa (boş / “Örnek Okul” değilse) ve faturadaki kurumdan farklıysa çalışma OKUL ADININ
// kurumuna aittir (bildirim 26.11.2026: eski sürümde Güney çalışmasına Kuzey faturası işlenmiş, okul adı ve personel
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
// Tahminler (26.11.2026) – kayıtlı çalışmada farklıysa kendiliğinden değişmez; Başlangıç'ta uyarı + düğme
// Açık yıl etiketleri (karar 09.12.2026).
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
// Açıklanan (kesin) asgari ücret: başlangıç değerlerindeki bütçe yılının Ocak neti (2027: brüt 42.966,00 → net 36.521,10; karar 24.12.2026).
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
// Kayıtlı çalışmanın sonucu sorulmadan değişmez (24.12.2026): kural değişikliğinin etkisi önce kopyada hesaplanıp Başlangıç'ta gösterilir
function etkiHesap(degistir) { const s = clone(S); degistir(s); const r = E.compute(s); return { s, r, norm: r.ozet.normAcik - R.ozet.normAcik, kar: r.ozet.vok - R.ozet.vok, gelir: r.ozet.topGelir - R.ozet.topGelir }; }
const farkYaz = (x) => (x > 0.5 ? '+' : '') + fmt(Math.abs(x) < 0.5 ? 0 : x, 'int') + ' TL';
// uygulanan ücretlerden değişenler: aynı kalemde aynı değişimi gören ardışık sınıflar tek yazılır (“1–4. Sınıf eğitim 524.000 → 520.000 TL”)
function ucretNotu(e) {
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
let INDIRIM_AC = false;
const tasanSinif = () => R.motor.filter((o) => o.indirimTasma);
const sinirUygula = (s) => { s.params.indirimKurali = 'sinirla'; };
function indirimHtml() {
  if (!S || !S.params || !E.blank(S.params.indirimKurali)) return '';
  const t = tasanSinif(); if (!t.length) return '';
  const e = etkiHesap(sinirUygula);
  return `<div class="msg i" id="indirimMsg"><b>İndirimlerin toplamı %100’ü aşan sınıf:</b> bu çalışmada bu sınıfın geliri eksi indirimle (0’ın altında) hesaplanıyor; siz seçmeden değişmez.<ul>${t.map((o) => `<li><b>${esc(o.A)}</b>: kardeş, burs ve personel çocuğu indirimlerinin toplamı %${NF2.format(o.indirimOran * 100)}</li>`).join('')}</ul>Uygularsanız bu sınıfta gelir 0’ın altına inmez. Etkisi: toplam gelir <b>${farkYaz(e.gelir)}</b>, vergi öncesi kâr ${farkYaz(e.kar)}.${ucretNotu(e)} Aynı öğrenci iki indirimde sayıldıysa önce öğrenci sayılarını düzeltin.
<br><button class="btn sm noprint" data-act="indirim-uygula">Uygula</button> <button class="btn sm noprint" data-act="indirim-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// Gelir vergisi dilimleri: iki konu tek satır – (1) 2027 sınırları beklentisi (kayıttaki dört sınır eski varsayılanla birebir aynıysa), (2) sonraki
// yılın sınırlarının asgari ücret artışı yerine enflasyonla hesaplanması (params.dilimKurali: 'enflasyon' | 'asgari' | boş = henüz sorulmadı, eski kural)
const DILIM_ESKI = [228000, 480000, 1800000, 6360000];
const dilimEskiMi = () => Number(S.meta.butceYili) === Number(DEFAULTS.meta.butceYili) && DILIM_ESKI.every((x, i) => E.N((S.params.gvLimit1 || [])[i]) === x);
function dilimUygula(s, sinir) { if (sinir) s.params.gvLimit1 = DEFAULTS.params.gvLimit1.slice(); s.params.dilimKurali = 'enflasyon'; }
function dilimHtml() {
  if (!S || !S.params || !E.blank(S.params.dilimKurali)) return '';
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
// Tutar yazımı (kural 07.12.2026): nokta binlik, kuruş varsa virgül + İKİ hane (9.592,50; tam sayı 9.592). Yalnız görünüm.
const tutarYazi = (v) => { const r = Math.round(v * 100) / 100 || 0; return r.toLocaleString('tr-TR', { minimumFractionDigits: Math.round(Math.abs(r) * 100) % 100 ? 2 : 0, maximumFractionDigits: 2 }); };
const isNum = (v) => typeof v === 'number' && isFinite(v);
function fmt(v, f) {
  if (v === null || v === undefined || v === '') return '';
  if (typeof v === 'string') return v;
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
    case 'pct0': return (v * 100).toLocaleString('tr-TR', { maximumFractionDigits: 0 }) + '%';
    case 'pct': return (v * 100).toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
    case 'pct2': return (v * 100).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + '%';
    case 'date': return fmtDate(v);
    case 't40': return NF0.format(r);
    case 'cap': return Math.abs(v) < 0.5 ? '—' : NF0.format(r);
    case 'neg': return NF0.format(r);
    case 'p100': return (v * 100).toLocaleString('tr-TR', { maximumFractionDigits: 1 }) + '%';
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
// Personel satırının kalıcı kimliği (17.12.2026, İK dosyası eşleştirmesi): ad düzeltilse de aynı kişi; eski kayıtta açılışta üretilir
let PERS_ID_SAYAC = 0;
const persYeniId = () => 'p' + Date.now().toString(36) + (++PERS_ID_SAYAC).toString(36) + Math.random().toString(36).slice(2, 7);
// Giriş sınıfı ve MEB artış katsayıları kurumlara kapalı (karar 09.12.2026).
// Giriş sınıfı her kademenin ilk sınıfıdır (Ana Sınıfı, 1. ve 5. sınıf); katsayılar
// DEFAULTS'tan (mevzuat: giriş 1,5 / diğer 1,05). Kayıtlı çalışmadaki farklı değer açılışta kurala çekilir ve Başlangıç'ta bildirilir.
let MEB_KURAL_MSG = '';
// Ek ders / takviye saat ücreti takvimi (kararlar 09.12.2026): artış oranı alanları ve elle dönem ücretleri kalktı; ücret mevcut
// (Aralık) ücret + enflasyon tahminlerinden 6 ayda bir (Ocak / Temmuz) hesaplanır (engine.js “ucretTakvim”). Kayıtlı çalışma açılışta geçer.
const EK_ESKI_ALANLAR = ['ekArtis', 'takArtis', 'ekUcretYeni', 'ekUcretSonraki'];
let EK_TAKVIM_MSG = false;
// Branş öğretmeni ölçütü 22 → 24 (karar 11.12.2026; İngilizce gibi branşlarda da 24, kayıtlı çalışmalarda da;
// D. Eğitimi 20 kalır): kayıtlı çalışmada “Ders saati” yöntemli görevlerden ölçütü tam 22 olanlar BİR KEZ 24 olur (params.normSurum 2)
let NORM24_MSG = null;
// Norm görev varsayılanları revize (karar 11.12.2026): kayıtlı çalışmada görevin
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
// Norm kadro açığının birim maliyeti (inceleme 24.12.2026): D. Eğitimi görevleri “Ders saati”nden “Öğrenci”ye geçerken birimleri 1.000 TL (ders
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
function birimUygula(s) {
  const asg = R.derived.asgYillik;
  s.norm.gorevler.forEach((g) => { if (birimNeden(g, asg)) g.birim = null; });
  s.params.birimKurali = 'hesapla';
}
function birimHtml(id) {
  if (!S || !S.params || !E.blank(S.params.birimKurali) || !(R.derived.asgYillik > 0)) return '';
  const e = etkiHesap(birimUygula), n = [], digerleri = [];
  S.norm.gorevler.forEach((g, i) => {
    const a = R.norm.rows[i], b = e.r.norm.rows[i], ned = a.X === 'Grup ortalaması' ? '' : birimNeden(g, R.derived.asgYillik);
    if (Math.abs(b.P - a.P) > 0.5) n.push(`<li><b>${esc(g.ad)}</b>: ${fmt(a.W, 'int')} → <b>${fmt(b.W, 'int')} TL</b>${g.yontem === 'Ders saati' ? ' / ders saati' : ''} – ${ned || 'grup ortalaması asgari ücretlinin yıllık maliyetinin altında'}; etkisi ${farkYaz(b.P - a.P)}</li>`);
    else if (birimNeden(g, R.derived.asgYillik) && E.N(g.birim) > 0) digerleri.push(`${g.ad} (${fmt(E.N(g.birim), 'int')})`);
  });
  if (!n.length) return '';
  return `<div class="msg i" id="${id}"><b>Norm kadro açığının birim maliyeti:</b> bu çalışma yazılı birimlerle hesaplanıyor; siz seçmeden değişmez. Program ${n.length} görevin birimini personelin ortalamasından ya da asgari ücretlinin yıllık işveren maliyetinden (${fmt(R.derived.asgYillik, 'int')} TL) hesaplayabilir:<ul>${n.join('')}</ul>
Toplam etkisi: norm açığı <b>${farkYaz(e.norm)}</b>, vergi öncesi kâr ${farkYaz(e.kar)}.${ucretNotu(e)}${digerleri.length ? `<br>Uygularsanız bugün sonucu etkilemeyen şu birimler de boşaltılır: ${esc(digerleri.join(', '))}.` : ''}
<br>Uyguladıktan sonra istediğiniz görevin birimini Norm Kadro’da yeniden yazabilirsiniz.
<br><button class="btn sm noprint" data-act="birim-uygula">Hesaplanan birimleri uygula</button> <button class="btn sm noprint" data-act="birim-kalsin">Bu çalışmadaki kalsın</button></div>`;
}
// D. Eğitimi yazımı (karar 15.12.2026; ders adı 02.12.2026: beri “D. Eğitimi”): eski adla kaydedilmiş çalışmada iki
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
// Sonradan yüklenen eski aktarım dosyasındaki görev adı (15.12.2026): eski ad bu çalışmada görev olarak yoksa yeni adına çevrilir
function deGorevAdi(ad) {
  const gor = (S && S.norm && Array.isArray(S.norm.gorevler)) ? S.norm.gorevler : [];
  return (typeof ad === 'string' && Object.prototype.hasOwnProperty.call(DE_AD_CEVIRI, ad) && !gor.some((g) => g && g.ad === ad)) ? DE_AD_CEVIRI[ad] : ad;
}
// Brüte dahil kira elle yazılan netten de düşülür (karar 11.12.2026): kayıtlı çalışmada etkilenen kişi SAYISI
// Başlangıç'ta bir kez bildirilir (params.kiraSurum 2); ad yazılmaz
let KIRA_MSG = 0;
// İşletme Giderleri yer tutucuları (kullanıcı hata bildirimi 17.12.2026): eski örnek verinin ig satırlarındaki deneme tutarları (ORNEK_IG: kod →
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
// İşletme gideri tahmin modeli (/ karar 17.12.2026): kayıtlı çalışma açılınca bir kez enflasyon + öğrenci endeksine geçer (params.giderSurum 1)
let GIDER_MSG = false;
function giderMsgHtml() {
  return GIDER_MSG ? `<div class="msg i" id="giderMsg"><b>İşletme gideri tahmini enflasyon + öğrenci endeksine geçti.</b> Kalan aylar geçen yılın aynı aylarından, aylık enflasyon (kayan 12 ay) ve öğrenci sayısındaki değişimle hesaplanıyor; kalemin kendi büyüme oranı kullanılmıyor. Kaleme özel oran ve bütçe kararı aynen duruyor. Ayrıntı: <a class="lnk" data-go="ig">İşletme Giderleri</a>.</div>` : '';
}
function igTemizMsgHtml() {
  return IG_TEMIZ_MSG ? `<div class="msg i" id="igTemizMsg"><b>Örnek veriden kalan deneme tutarları temizlendi</b> (${IG_TEMIZ_MSG} gider satırı); satırlar fatura / mizan verisini kullanıyor. <a class="lnk" data-go="ig">İşletme Giderleri</a> sayfasında her satırın tutarının nereden geldiği yazar. Kendi elle yazdığınız tutarlara dokunulmadı.</div>` : '';
}
// Mizan tek kip (karar 14.12.2026): kipi kayıtlı olmayan eski çalışmada fatura verisi + dolu (programdan gelmemiş) mizan 'kendi' sayılır;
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
// Ortaokulda kız ve erkek ayrı şube varsayılan işaretli (karar 11.12.2026; kayıtlı çalışmalar da işaretlenir):
// işaretsiz kayıtlı çalışma BİR KEZ işaretlenir (params.cinsSurum 2), Başlangıç'ta not çıkar
let CINS_MSG = false;
function cinsMsgHtml() {
  return CINS_MSG ? `<div class="msg i" id="cinsMsg"><b>“5.–8. sınıflarda kız ve erkek öğrenciler ayrı şubede” seçeneği işaretlendi</b> (varsayılan). Kız öğrenci sayısı girilmeyen sınıfta hesap değişmez; sayıları <a class="lnk" data-go="ogrenci">Öğrenci</a> sayfasındaki “Ortaokulda kız ve erkek şubeleri” tablosuna girince şube sayısı ve norm kadro (D. Eğitimi okutanı) kız / erkek ayrı hesaplanır. İstemiyorsanız seçeneği “Hayır” yapın; bir daha işaretlenmez.</div>` : '';
}
function norm24Html() {
  return NORM24_MSG && NORM24_MSG.length ? `<div class="msg i" id="norm24Msg"><b>Branş öğretmenlerinin haftalık ders saati ölçütü 22’den 24’e çıkarıldı</b> (İngilizce öğretmenlerinde olduğu gibi): ${esc(NORM24_MSG.join(', '))}. Norm kadro ihtiyacı, açığı ve maliyeti yeniden hesaplandı. Farklı bir ölçüt isterseniz Norm Kadro sayfasından değiştirebilirsiniz; bu düzeltme bir daha yapılmaz.</div>` : '';
}
// Etüt kuralı (karar 09.12.2026): tek paket kipindeki kayıtlı çalışma yeni kurala geçer; Başlangıç'ta bir kez not
let ETUT_MSG = false, KITAP_MSG = false;
function kitapMsgHtml() {
  return KITAP_MSG ? '<div class="msg i" id="kitapMsg"><b>Kitap-kırtasiye fiyatı yeni kuralla hesaplanıyor.</b> Veli Ücret Listesi ve sözleşmedeki kitap fiyatı her sınıfta <b>MEB tavanı</b> (tavanı olmayan sınıfta maliyetten); gelir hesabı maliyet + kârdan çıkan uygulama fiyatıyla ya da Fiyat Politikası’ndaki “Kitap-kırtasiye uygulama oranı”yla yapılır. Gelecek yılın tavanı korunur.</div>' : '';
}
function etutMsgHtml() {
  return ETUT_MSG ? '<div class="msg i" id="etutMsg"><b>Fiyat politikası yeni kurallarla hesaplanıyor.</b> Etüt ücreti: <b>her sınıfta kendi MEB tavanından</b> (eğitim de kendi tavanından; paket aynı kalır, aradaki fark yemeğe yazılır – Fiyat Politikası’ndan “Önce etüt dolsun” ya da “Kademenin ortak tutarına tamamlar” seçilebilir). Yemek, geçen yıl ilan fiyatının enflasyon artışı + 30 puan üzerine çıkarsa fazlası geçen yıl etüdü olmayan sınıfta etüde eklenir. MEB tavanının üstüne fiyat yazılamaz; takviye ders yalnız 8. sınıfta. Bu çalışmadaki etüt ve yemek ücretleri yeniden hesaplandı (Fiyat Politikası › 3.2).</div>' : '';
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
  // Bozuk / eski yedek onarımı (inceleme 28.11.2026): eksik bölüm, boş (null) satır ve kısa diziler varsayılanla tamamlanır;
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
    // fatura verili eski kayıt (canlı; orj yok) 'program' kipine geçer ve tablodaki satırlar program satırı sayılır (orj = bugünkü
    // değer, fark 0): toplam gider canlıyla birebir; ilk veri yüklemesinde tablo programın verisiyle tazelenir. Not yalnız bilgi.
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
  ALAN26.concat(['vukSinir']).forEach((k) => { if (s.params[k] === undefined) s.params[k] = null; });   // 260 / 264 (K11): boş = hesaba katılmaz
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
  ['dilimKurali', 'birimKurali', 'indirimKurali'].forEach((k) => { if (s.params[k] === undefined) s.params[k] = null; });      // boş = eski kural, Başlangıç'ta sorulur (24.12.2026)
  s.params.adsizKurali = 'sayilmaz';       // adı boş satır norm kadroda da sayılmaz (24.12.2026; gider hesabıyla aynı koşul)
  if (!(E.N(s.params.kiraSurum) >= 2)) {
    const n = (s.personel || []).filter((p) => p && E.N(p.kira) > 0 && p.kiraBrut === 'Brüte dahil' && !E.blank(p.mevcutNet) && E.N(p.mevcutNet) > 0).length;
    if (n) KIRA_MSG = n;
    s.params.kiraSurum = 2;
  }
  if (!(E.N(s.params.giderSurum) >= 1)) {      // işletme gideri tahmini enflasyon + öğrenci endeksine – bir kez (17.12.2026)
    s.params.giderYontem = 'endeks'; s.params.giderSurum = 1; GIDER_MSG = true;
  }
  if (!(E.N(s.params.igTemizSurum) >= 1)) {     // eski örnek verinin İşletme Giderleri yer tutucuları – bir kez (17.12.2026)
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
  if (s.params.ekTakvim !== 'enflasyon') { if (EK_ESKI_ALANLAR.some((k) => !E.blank(s.params[k]))) EK_TAKVIM_MSG = true; s.params.ekTakvim = 'enflasyon'; }   // 09.12.2026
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
  s.ucret.kitapUyg = pad(s.ucret.kitapUyg, 9, () => null);   // kitap uygulama fiyatı (sınıf başına; 11.12.2026)
  s.params.ekKats = pad(s.params.ekKats, 20, () => 0); s.params.ucretli = pad(s.params.ucretli, 20, () => 0);
  if (!s.norm.cizelge.some((c) => 'okutan3' in c)) s.norm.cizelge = clone(d.norm.cizelge);
  s.norm.cizelge.forEach((c) => { if (c && c.ders === 'D. Eğitimi (Değerler Eğitimi)') c.ders = 'D. Eğitimi'; });   // istek 02.12.2026
  // kız / erkek ayrı şube (02.12.2026): ortaokul erkek şubelerinin okutanı; D. Eğitimi'nde varsayılan D. Eğitimi Öğretmeni Erkek
  if (s.params.cinsiyetAyri === undefined || s.params.cinsiyetAyri === null) s.params.cinsiyetAyri = 0;
  if (!(E.N(s.params.cinsSurum) >= 2)) { if (E.N(s.params.cinsiyetAyri) !== 1) { s.params.cinsiyetAyri = 1; CINS_MSG = true; } s.params.cinsSurum = 2; }
  s.norm.cizelge.forEach((c, i) => { if (c && c.okutan3E === undefined) c.okutan3E = (d.norm.cizelge[i] && d.norm.cizelge[i].okutan3E) || null; });   // eski sürüm çizelgesi: yeni plan yapısına geç
  // İngilizce (Native) (09.12.2026): saat ve okutanlar; bozuk / eksik alan düzeltilir (eski kayıtta kayittanYukle 0 saatle kurar)
  const nv = (s.norm.native && typeof s.norm.native === 'object' && !Array.isArray(s.norm.native)) ? s.norm.native : clone(d.norm.native);
  nv.saat = pad(Array.isArray(nv.saat) ? nv.saat : [], 9, () => 0).map((v) => (isNum(v) && Number(v) >= 0 ? Number(v) : 0));
  ['okutan1', 'okutan2', 'okutan3', 'okutan3E'].forEach((k) => { if (nv[k] === undefined || (nv[k] !== null && typeof nv[k] !== 'string')) nv[k] = null; });
  nv.ikiSatir = 1;      // İngilizce iki ayrı satır (11.12.2026): geçiş notu bir kez (ingGecisVar)
  s.norm.native = nv;
  s.ig.forEach((r, i) => { if (r.degisken === undefined) r.degisken = d.ig[i] ? d.ig[i].degisken : null; });
  const veriVar = s.ogr.some((r) => (r.yen || []).some((x) => E.N(x) > 0) || (r.yeni || []).some((x) => E.N(x) > 0));
  // fiyat politikası: kayıtlı çalışmalar önceki yöntemde kalır (rakamlar kendiliğinden değişmesin); yeni çalışma Ücret Esaslı
  // (karar 12.12.2026; önce tek paketti). Türü kayıtlı çalışma kendi türüyle açılır.
  if (s.params.fiyatKurali !== 'paket' && s.params.fiyatKurali !== 'kademe' && s.params.fiyatKurali !== 'mebbis') s.params.fiyatKurali = veriVar ? 'kademe' : 'mebbis';
  if (s.params.ortaokulAyri === undefined || s.params.ortaokulAyri === null) s.params.ortaokulAyri = 0;
  // erken kayıt indirimi hangi kalemde / listede ne görünür (12.12.2026): varsayılanlar önceki hesapla aynı
  [['erkenEtut', 1], ['erkenYemek', 0], ['listeEtut', 1], ['listeYemek', 1], ['listeTakviye', 0], ['listeKitap', 0], ['kademeAyni', 0]].forEach(([k, v]) => { if (s.params[k] !== 0 && s.params[k] !== 1) s.params[k] = v; });
  // etüt ücreti (07.12.2026): kayıtlı çalışma = bugünkü hesap (ortak); yeni çalışmada “Her sınıfta kendi MEB tavanından” seçili gelir (karar 07.12.2026)
  // Fiyat politikası 2 (kararlar 09.12.2026): kayıtlı çalışma açılışta yeni kurala geçer – etüt ücreti
  // “Her sınıfta kendi MEB tavanından” –, Başlangıç'ta bir kez not. Sonra kurumun seçimi (üç seçenek) korunur.
  if (!(E.N(s.params.fiyatSurum) >= 2) || ['tavan', 'doldur', 'ortak'].indexOf(s.params.etutKurali) < 0) s.params.etutKurali = 'tavan';
  s.params.fiyatSurum = 3;   // 3: kitap ilanı MEB tavanı (11.12.2026)
  // ders saat ücretli öğretmenin saat ücreti zam dönemleriyle artar (karar 07.12.2026: kayıtlı çalışmalar da yeni kurala geçer)
  if (s.params.ucretliZam !== 'zam' && s.params.ucretliZam !== 'sabit') s.params.ucretliZam = 'zam';
  s.params.artisKurali = 'zamAyi';        // ikinci zam zam ayına bağlı (karar 09.12.2026; eski kural yalnız dondurulmuş başvuruda)
  // haftalık saat düzeni (istek 09.12.2026): Maaşa dahil – Ek ders – Nöbet – Takviye. Eski kayıt bir kez taşınır, maliyet ve norm
  // kadro rakamları değişmez: kadroluda maaşa dahil = min(maaşa dahil, branş) (karar), ek ders = branş − maaşa dahil;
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
  s.params.kademeFark = Object.assign({ IO: null, I: null, O: null }, s.params.kademeFark || {});   // kademe başı farkı (02.12.2026; boş = yok)
  s.ui = Object.assign({ ogrMod: 'ayrinti', normGizle: true, igGizle: false, igAyrinti: false, maasaDahilVars: 20 }, s.ui || {});
  if (!s.ui.deneme || typeof s.ui.deneme !== 'object') s.ui.deneme = { maas: null, ogr: null, ucret: null, yemekAlt: 0 };
  if (!Array.isArray(s.ui.deneme.sinif)) s.ui.deneme.sinif = s.params.sinif.map(() => 1);                    // hangi personel sınıflarına uygulanacak (tik)
  if (!Array.isArray(s.params.maasEkSinif)) s.params.maasEkSinif = [];                                         // sınıfa özel ek maaş oranı (12.12.2026)
  s.params.maasEkSinif = s.params.sinif.map((x, i) => { const v = s.params.maasEkSinif[i]; return v === null || v === undefined || v === '' || !isFinite(Number(v)) ? null : Number(v); });   // Özet › Hızlı deneme (12.12.2026)
  if (!s.basit || !Array.isArray(s.basit.yenTop)) s.basit = basitFromDetail(s);
  s.basit.yenTop = pad(s.basit.yenTop, 9, () => null); s.basit.yeniTop = pad(s.basit.yeniTop, 9, () => null);
  s.basit.dagYen = pad(s.basit.dagYen, 5, () => 0); s.basit.dagYeni = pad(s.basit.dagYeni, 5, () => 0); s.basit.adet = Object.assign({}, s.basit.adet || {});
  s.norm.gorevler.forEach((g) => { if (g.kapatma === undefined) g.kapatma = (g.ad && g.yontem === 'Ders saati') ? 'Yeni kadro' : null; });
  const op = s.norm.plan || {}, dpn = d.norm.plan;
  let sec = Array.isArray(op.secim) ? op.secim.slice() : [null, null, null, null, null, op.secim, null, null, null];   // tek seçimli sürüm → sınıf bazlı
  sec = pad(sec, 9, () => null).map((v, j) => (planSecenek(j).indexOf(v) >= 0 ? v : dpn.secim[j]));   // eski "Sabit program" → ilk plan
  const duz = pad(Array.isArray(op.duz) ? op.duz : [], 9, () => ({})).map((x) => (x && typeof x === 'object' && !Array.isArray(x) ? x : {}));
  const ozel = pad(Array.isArray(op.ozel) ? op.ozel : [], 9, () => ({})).map((x) => (x && typeof x === 'object' && !Array.isArray(x) ? x : {}));   // gri saat değişikliği (09.12.2026)
  s.norm.plan = { secim: sec, okul: pad(op.okul, 5, (k) => dpn.okul[k]), duz, ozel };
  s.norm.plan.okul = s.norm.plan.okul.map((v, k) => (isNum(v) ? v : dpn.okul[k]));
  return s;
}
// Kayıtlı çalışma / yedek yükleme: varsayılanların üstüne yazılır. “Sonraki yıl enflasyonu” (26.11.2026) olmayan eski kayıtta boş kalır
// (yeni çalışmanın %40 varsayılanı eski kayda geçmez – rakamlar kendiliğinden değişmesin; kullanıcı Varsayımlar'dan girer).
function kayittanYukle(x) {
  MEB_KURAL_MSG = ''; EK_TAKVIM_MSG = false; NORM24_MSG = null; CINS_MSG = false; GOREV_MSG = null; KIRA_MSG = 0; MIZAN_KIP_MSG = false; IG_TEMIZ_MSG = 0; GIDER_MSG = false;
  ING_MSG = ingGecisVar(x);
  ETUT_MSG = !!(x && x.params && x.params.fiyatKurali === 'paket' && !(E.N(x.params.fiyatSurum) >= 2));
  KITAP_MSG = !!(x && x.params && x.params.fiyatKurali === 'paket' && !(E.N(x.params.fiyatSurum) >= 3));
  // yeni çalışmanın birim / vergi dilimi varsayılanları ve kuralları (24.12.2026) alanı olmayan eski kayda geçmesin: rakamlar kendiliğinden değişmez
  const taban = clone(DEFAULTS);
  Object.assign(taban.params, { gvLimit1: DILIM_ESKI.slice(), dilimKurali: null, birimKurali: null, indirimKurali: null }); INDIRIM_AC = true;
  taban.norm.gorevler.forEach((g) => { if (g && BIRIM_ESKI[g.ad] !== undefined) g.birim = BIRIM_ESKI[g.ad]; });
  const s = mergeInto(taban, x);
  if (!(x && x.params && E.N(x.params.fiyatSurum) >= 2)) s.params.fiyatSurum = null;
  else if (!(E.N(x.params.fiyatSurum) >= 3)) s.params.fiyatSurum = x.params.fiyatSurum;   // varsayılandaki 2 eski kayda geçmesin (normalize geçirir)
  // ek ders ücreti takvimi (09.12.2026): varsayılandaki işaret eski kayda geçmesin – geçişi normalize yapar ve Başlangıç'ta not çıkarır
  if (!(x && x.params && x.params.ekTakvim === 'enflasyon')) s.params.ekTakvim = null;
  if (!(x && x.params && E.N(x.params.normSurum) >= 2)) s.params.normSurum = null;   // 22 → 24 geçişini normalize bir kez yapar
  if (!(x && x.params && E.N(x.params.kiraSurum) >= 2)) s.params.kiraSurum = null;   // kira geçiş notunu normalize bir kez kurar
  if (!(x && x.params && E.N(x.params.igTemizSurum) >= 1)) s.params.igTemizSurum = null;   // ig yer tutucu onarımını normalize bir kez yapar (17.12.2026)
  // gider tahmin yöntemi: varsayılandaki 'endeks' kayda doğrudan geçmez – geçişi (ve notu) normalize yapar; geçişi görmüş kayıt kendi seçimini taşır
  if (!(x && x.params && E.N(x.params.giderSurum) >= 1)) { s.params.giderSurum = null; s.params.giderYontem = null; }
  else s.params.giderYontem = x.params.giderYontem || 'endeks';   // geçişi görmüş ama yöntemi boş (elle düzenlenmiş) kayıt yeni yönteme; eski yöntem yalnız açıkça 'eski'
  if (!(x && x.params && E.N(x.params.gorevSurum) >= 2)) s.params.gorevSurum = null;   // görev varsayılanları geçişini normalize bir kez yapar
  if (!(x && x.params && E.N(x.params.deAdSurum) >= 2)) s.params.deAdSurum = null;   // D. Eğitimi ad çevirisini normalize bir kez yapar (15.12.2026)
  if (!(x && x.params && E.N(x.params.cinsSurum) >= 2)) { s.params.cinsSurum = null; if (!(x && x.params && 'cinsiyetAyri' in x.params)) s.params.cinsiyetAyri = null; }   // kız / erkek varsayılanı: normalize bir kez işaretler
  if (!(x && x.params && 'enflasyon2' in x.params)) s.params.enflasyon2 = null;
  // Öğrenci giriş şekli (karar 09.12.2026): her açılışta ayrıntılı.
  // Basit kipte kaydedilmiş çalışmanın sınıf satırları (S.ogr) basit girişte zaten dağıtılmıştır; sayılar ve hesap aynen kalır.
  if (s.ui) s.ui.ogrMod = 'ayrinti';
  // İngilizce (Native) (karar 09.12.2026): yeni çalışmada her sınıfta 2 saat; alanı olmayan kayıtlı çalışma 0 saatle açılır (hesap değişmez).
  // Okutan, görev listesinde varsayılan Native görevi varsa odur.
  if (!(x && x.norm && x.norm.native)) {
    const ng = DEFAULTS.norm.native.okutan1, var_ = s.norm.gorevler.some((g) => g && g.ad === ng) ? ng : null;
    s.norm.native = { okutan1: var_, okutan2: var_, okutan3: var_, okutan3E: null, saat: [0, 0, 0, 0, 0, 0, 0, 0, 0] };
  }
  // takviye ücreti varsayılanı 650 TL (09.12.2026) yalnız yeni çalışmada; alanı olmayan eski kayıt boş kalır (ek ders ücreti – karar)
  if (!(x && x.params && 'takUcret' in x.params)) s.params.takUcret = null;
  // hedef kâr oranları varsayılanı %20 / %20 / %50 (karar 09.12.2026) yalnız yeni çalışma ve örnek veride; kayıtlı çalışmada kurumun oranı
  // değişmez, alanı olmayan (bozuk / elle hazırlanmış) kayıtta önceki varsayılan (%10 / %5 / %0) kalır – rakamlar değişmesin
  [['hedefMarj', 0.1], ['yemekMarj', 0.05], ['kitapMarj', 0]].forEach(([k, v]) => { if (!(x && x.params && k in x.params)) s.params[k] = v; });
  // plan adları (istek 01.12.2026): “Kasım planı” → “Kayıt Ücreti Çalışması”, “Eylül kesinleşen” → “Yıllık Bütçe”
  if (s.ui) s.ui.planAdi = ({ 'Kasım planı': 'Kayıt Ücreti Çalışması', 'Eylül kesinleşen': 'Yıllık Bütçe' })[s.ui.planAdi] || s.ui.planAdi;
  return normalize(s);
}
// Sabotaj incelemesi (26.11.2026): yüklenen yedek JSON'u “__proto__” gibi anahtarlarla bütün nesnelere alan ekleyemesin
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
// V.1.1.7 (B1): aynı çalışma iki sekmede açıksa son yazan öbürünü sessizce ezmesin. DEPO_SON bu sekmenin en son okuduğu / yazdığı kayıttır;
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
// Son yarım saniyede yazılan, sayfa kapanırsa kaybolmasın (V.1.2, B11): bekleyen kayıt hemen yazılır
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
function recalc() {
  R = E.compute(S);
  if (INDIRIM_AC) { INDIRIM_AC = false; if (E.blank(S.params.indirimKurali) && !tasanSinif().length) sinirUygula(S); }      // yalnız açılışta; sonuç değişmez
  R.V = computeV(); girisKontrolleri();
}
// Giriş kontrolleri (V.1.2, B5–B7): motorun kontrol listesinin sonuna eklenir; hesaba dokunmaz.
// SINIR: ekrandaki kutuların sınırları (inp yazar). Sınır dışı değer kutuda kırmızıydı ama hesaba giriyor, Kontroller saymıyordu.
const SINIR = {};
function sinirDisi(path, k) {
  const v = gp(S, path);
  if (typeof v !== 'number') return false;
  if (k.min !== undefined && v < Number(k.min)) return true;
  if (k.max !== undefined && v > Number(k.max)) return true;
  if (k.min === undefined && k.t !== 'pct' && v < 0 && /^(ogr|personel|ucret|params|basit)\./.test(path)) return true;
  return /^ogr\.\d+\./.test(path) && k.t === 'int' && Math.abs(v - Math.round(v)) > 1e-9;
}
// Yazım hatası olabilecek tutar (bir sıfır fazla / eksik): aynı sütundaki kademe ücretlerinin, maaşta aynı personel sınıfının ortancasından
// üç kattan uzak. “Doğru” denen değer (S.ui.ucOnay) değişmedikçe yeniden sorulmaz.
function ucDegerler() {
  const L = [], onay = (S.ui && S.ui.ucOnay) || {}, KAT = 3;
  const tara = (dizi) => {
    const x = dizi.filter((a) => typeof a.v === 'number' && a.v > 0); if (x.length < 3) return false;
    const s = x.map((a) => a.v).sort((a, b) => a - b), n = s.length, med = n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
    x.forEach((a) => { if ((a.v > KAT * med || a.v < med / KAT) && onay[a.path] !== a.v) L.push(Object.assign({ med }, a)); });
    return true;
  };
  const KL = ['eğitim', 'etüt', 'takviye ders', 'yemek', 'kitap-kırtasiye'];
  [['ilan', 'geçen yıl', 'fiyat'], ['karar', 'bu yıl', 'fiyat']].forEach(([alan, ne, go_]) => KL.forEach((kl, j) => {
    const hepsi = S.ogr.map((o, i) => ({ path: `ucret.${alan}.${i}.${j}`, v: ((S.ucret[alan] || [])[i] || [])[j], ad: `${o.ad} – ${ne} ${kl} ücreti`, go: go_, k: o.kademe }));
    Array.from(new Set(hepsi.map((a) => a.k))).forEach((k) => {
      const grup = hepsi.filter((a) => a.k === k);
      if (!tara(grup)) {                 // kademede üçten az fiyat varsa bütün sınıfların ortancasına bakılır
        const once = L.length; tara(hepsi); for (let q = L.length - 1; q >= once; q--) if (L[q].k !== k) L.splice(q, 1);
      }
    });
  }));
  const kadro = S.personel.map((p, i) => ({ path: `personel.${i}.mevcutNet`, v: p.mevcutNet, ad: `${p.ad} – net maaş`, go: 'personel', k: p.sinif, uy: !E.blank(p.ad) && p.tur === 'Kadrolu' })).filter((a) => a.uy);
  Array.from(new Set(kadro.map((a) => a.k))).forEach((k) => tara(kadro.filter((a) => a.k === k)));
  return L;
}
// Hesabın anlamlı olması için gereken veriler; eksikken “TAMAM / KÂRDA” denmez. Boş ana varsayım 0 sayılır, sonucu belirsizce değiştirir
// (24.12.2026); sonraki yılın enflasyonu boş kalabilir (ilk oran kullanılır).
function zorunluEksik() {
  const e = [];
  if (!(R.ogrToplam > 0)) e.push('öğrenci sayısı');
  if (!S.personel.some((p) => !E.blank(p.ad))) e.push('personel');
  if (!R.ig.rows.some((r) => r.tip === 'veri' && r.J > 0)) e.push('işletme gideri');
  if (!S.ucret.ilan.concat(S.ucret.karar).some((r) => r.some((x) => E.N(x) > 0))) e.push('ücret');
  const y = yilSay(0), P = S.params;
  [['asgOcak0', `${y - 1} asgari ücreti`], ['asgOcak1', `${y} asgari ücreti`], ['asgOcak2', `${y + 1} asgari ücreti`]].forEach(([k, ad]) => { if (!(E.N(P[k]) > 0)) e.push(ad); });
  if (E.blank(P.enflasyon)) e.push(`${y} enflasyon tahmini`);
  if (E.blank(P.tefeTufe)) e.push('(ÜFE + TÜFE) / 2 oranı');
  return e;
}
// Ocak zammı iki kez (24.12.2026): “mevcut net” bütçe yılının Ocak zammından ÖNCEKİ (Aralık) maaştır. İki belirti: (1) net, yeni asgari ücretin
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
}
function girisKontrolleri() {
  const oz = R.ozet; if (!oz || !oz.kontrol) return;
  const add = (ad, v) => { oz.kontrol.push({ ad, v, ok: v < 1 }); if (v >= 1) oz.uyariSayisi++; };
  R.sinirDisi = Object.keys(SINIR).filter((p) => sinirDisi(p, SINIR[p]));
  R.ucDeger = ucDegerler(); R.zorunluEksik = zorunluEksik();
  add('Sınır dışı değer yazılmış kutu (kırmızı; değer hesaba giriyor)', R.sinirDisi.length);
  add('Yazım hatası olabilecek ücret / maaş – kademenin ya da personel sınıfının ortancasından üç kattan uzak', R.ucDeger.length);
  yeniKontroller(add);
}
// İndirimler hâlâ programın başlangıç oranlarında ve “gözden geçirildi” denmemiş mi (V.1.2, B8)
function indirimOnaysiz() {
  if (S.ui && E.N(S.ui.indirimOnay) === 1) return false;
  const a = S.params, b = DEFAULTS.params, esit = (x, y) => Math.abs(E.N(x) - E.N(y)) < 1e-9;
  if (!a.donem.every((d, i) => b.donem[i] && esit(d.indirim, b.donem[i].indirim))) return false;
  return ['sadakat', 'kardesIndirim', 'personelIndirim', 'idariIndirim', 'finansalOran'].every((k) => esit(a[k], b[k])) && a.donem.some((d) => E.N(d.indirim) > 0);
}
// Kutunun bulunduğu ekran (Kontroller'deki “göster” bağlantısı)
const YOL_EKRAN = [[/^ogr\.|^basit\./, 'ogrenci'], [/^personel\./, 'personel'], [/^ucret\.(ilan|karar|kitapUyg)/, 'fiyat'], [/^ucret\.|^params\.paket/, 'ucret'], [/^norm\./, 'norm'], [/^ig\./, 'ig'], [/^mizan\./, 'mizan'], [/^dagilim\./, 'dagilim'], [/./, 'varsayim']];
const yolEkran = (p) => YOL_EKRAN.find(([r]) => r.test(p))[1];
function girisKontrolHtml() {
  const u = R.ucDeger || [], s = R.sinirDisi || []; if (!u.length && !s.length) return '';
  return `<div class="msg e" id="girisKontrol">${u.length ? `<b>Yazım hatası olabilir mi?</b><ul style="margin:6px 0">${u.slice(0, 12).map((x) => `<li>${esc(x.ad)}: <b>${F(x.v, 'int')} TL</b> (ortanca ${F(x.med, 'int')} TL) <a class="lnk" data-go="${x.go}">Düzelt ▸</a> <button class="btn" data-act="uc-onay" data-yol="${x.path}">Doğru</button></li>`).join('')}${u.length > 12 ? `<li>… ve ${u.length - 12} değer daha</li>` : ''}</ul>` : ''}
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
  let s = String(str).trim().replace(/\s/g, '').replace(/%/g, '').replace(/^(-?)(?:₺|TL|TRY)/i, '$1').replace(/(?:₺|TL|TRY)$/i, '');      // “280.000 TL”, “₺190.000”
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
// Okunamayan hücre (V.1.1.7, B3): yazılan / yapıştırılan metin sayıya çevrilemezse hesap önceki değerle sürer; metin S.ui.okunamadi'da durur ve
// hücre, sayfa yenilense de o metinle kırmızı görünür. Hücrenin değeri başka yoldan değişince (ya da satır başka kişinin olunca) not düşer.
const okKisi = (path) => { const m = /^personel\.(\d+)\./.exec(path); return m && S.personel[+m[1]] ? S.personel[+m[1]].id : null; };
const okDeger = (path) => { const v = /^turk\.\d$/.test(path) ? ingTurkDeger(Number(path.slice(5))) : gp(S, path); return v === undefined ? null : v; };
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
function inp(path, t, o) {
  o = o || {};
  const v = gp(S, path), ok = okunamadi(path);
  const g = o.g !== undefined ? ` data-g="${esc(String(o.g))}" data-r="${esc(String(o.r))}" data-c="${esc(String(o.c))}"` : '';
  if (t === 'date') return `<input type="date" class="in" data-path="${path}" data-t="date"${g} value="${esc(v || '')}">`;
  const mm = (o.min !== undefined ? ` data-min="${esc(o.min)}"` : '') + (o.max !== undefined ? ` data-max="${esc(o.max)}"` : '');
  SINIR[path] = { min: o.min, max: o.max, t };
  const ph = o.phf ? ` data-phf="${esc(o.phf)}"` : '';
  // belge: değer Okulist Analiz verisinden (fatura / beyanname) gelir; alan boşken yer tutucu olarak mavi görünür
  return `<input class="in${t === 'text' ? ' txt' : ''}${o.belge ? ' belge' : ''}${ok !== null ? ` bad" title="${esc(OK_BASLIK(ok))}` : ''}" data-path="${path}" data-t="${t}"${g}${mm}${ph} inputmode="${t === 'text' ? 'text' : 'decimal'}" autocomplete="off" value="${esc(ok !== null ? ok : dispBlur(v, t))}">`;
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
    let bad = false, msg = '';
    if (v !== null && mn !== undefined && v < Number(mn)) { bad = true; msg = 'En az ' + (t === 'pct' ? Number(mn) * 100 + '%' : mn); }
    if (v !== null && mx !== undefined && v > Number(mx)) { bad = true; msg = 'En çok ' + (t === 'pct' ? Number(mx) * 100 + '%' : mx); }
    if (t !== 'pct' && v !== null && v < 0 && mn === undefined) { bad = true; msg = '0 veya daha büyük bir sayı girin'; }
    if (!bad && v !== null && t === 'int' && /^ogr\.\d+\./.test(path) && Math.abs(v - Math.round(v)) > 1e-9) { bad = true; msg = 'Tam sayı girin'; }
    el.classList.toggle('bad', bad); el.title = bad ? msg : '';
  }
  el.classList.remove('bad-p'); okunamadiYaz(path, null);
  const pm = /^personel\.(\d+)\.ad$/.exec(path);   // beyannameden eklenen kişinin adı silinirse belge bağı da kalkar
  const adBostu = !!pm && !!S.personel[+pm[1]] && E.blank(S.personel[+pm[1]].ad);
  sp(S, path, v);
  // kimlik kişinindir (İK eşleştirmesi, 17.12.2026): adı silinen satır ve boş satıra ilk yazılan ad (elle / yapıştırma) yeni, benzersiz kimlik alır
  if (pm && v === null && S.personel[+pm[1]]) { delete S.personel[+pm[1]].belge; S.personel[+pm[1]].id = persYeniId(); }
  else if (pm && adBostu && v !== null && S.personel[+pm[1]]) S.personel[+pm[1]].id = persYeniId();
  if (pm) el.classList.toggle('belge', !!(S.personel[+pm[1]] && S.personel[+pm[1]].belge && S.personel[+pm[1]].belge.ad === v));
  return path;
}
let GT = null;
function hooks(path) {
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
// Personel listesi yazarken büyür (17.12.2026: 96 kişi yazılınca tablo 100 satırda kalıyordu – büyüme yalnız normalize'daydı): son dolu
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
// MEB tavanı aşılamaz (karar 09.12.2026): 3.3 Karar'a tavandan yüksek yazılan eğitim / etüt / takviye / kitap fiyatı kutudan çıkınca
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
// Kitap uygulama fiyatı ilanı aşamaz (karar 11.12.2026): kutudan çıkınca ilana indirilir ve söylenir (hesap zaten ilanı kullanır)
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
function fillAllGorev() { for (let i = 0; i < S.personel.length; i++) fillGorev(i); $$('select[data-okutan]').forEach((el) => { const [r, k] = el.dataset.okutan.split('.'); const v = r === 'N' ? S.norm.native[k] : S.norm.cizelge[r][k]; const names = S.norm.gorevler.filter((x) => !E.blank(x.ad)).map((x) => x.ad); if (v && names.indexOf(v) < 0) names.push(v); el.innerHTML = '<option value=""></option>' + names.map((a) => `<option value="${esc(a)}"${a === v ? ' selected' : ''}>${esc(a)}</option>`).join(''); }); }

// ---------------------------------------------------------------- çıktı bağları
function updateOuts(root) {
  $$('.o[data-p]', root).forEach((el) => {
    const v = gp(R, el.dataset.p), f = el.dataset.f;
    let txt = fmt(v, f);
    if (el.dataset.saat !== undefined && R.pers[el.dataset.saat] && R.pers[el.dataset.saat].ucretliZam && txt !== '—' && txt !== '') txt += ' /saat';   // ücretlide yeni / sonraki saat ücreti
    if (el.textContent !== txt) el.textContent = txt;
    if (el.dataset.cp !== undefined) { const c = gp(R, el.dataset.cp); el.classList.toggle('amber', typeof c === 'string' && c.indexOf('TAVAN') >= 0); }
    if (f === 'diff') el.classList.toggle('redc', typeof v === 'number' && v < -0.5);
    if (f === 'dur') el.classList.toggle('amber', typeof v === 'string' && v.indexOf('TAVAN') >= 0);
    if (f === 'es') { el.classList.toggle('redc', v === 'Eşleşmedi'); el.classList.toggle('okc', v === 'Eşleşti'); }
    if (f === 't40') el.classList.toggle('redc', typeof v === 'number' && Math.round(v * 1e6) / 1e6 !== 40);
    if (f === 'sen') { const s = String(v || ''); el.classList.toggle('redc', s === 'Şube açılmalı' || s.indexOf('Kapatma') === 0); el.classList.toggle('amber', s.indexOf('Birleş') === 0 || s.indexOf('Şube açıldı') === 0); el.classList.toggle('okc', s === 'Uygun'); }
    if (f === 'tav') { const s = String(v || ''); el.classList.toggle('redc', s.indexOf('aşım') >= 0); el.classList.toggle('amber', s.indexOf('En geç') === 0); el.classList.toggle('okc', s === 'Tümü uygun'); }
    if (f === 'cap') { const m_ = el.dataset.p.match(/^norm\.rows\.(\d+)\.cap$/); if (m_) { const i_ = Number(m_[1]), g_ = S.norm.gorevler[i_]; el.classList.toggle('redc', !!g_ && g_.kapatma === 'Ek ders' && g_.yontem === 'Ders saati' && R.norm.rows[i_].M > R.norm.rows[i_].cap); } }
    if (f === 'neg') el.classList.toggle('redc', typeof v === 'number' && v < -0.5);
    if (f === 'p100') el.classList.toggle('redc', typeof v === 'number' && Math.abs(v - 1) > 0.0005);
    if (f === 'dur40') { el.classList.toggle('redc', typeof v === 'string' && v.charAt(0) === '⚠'); el.classList.toggle('okc', typeof v === 'string' && v.charAt(0) === '✔'); }
  });
  $$('[data-rc]', root).forEach((tr) => { const v = gp(R, tr.dataset.rc); tr.classList.remove('sev-hata', 'sev-uyari'); if (v === 'hata' || v === 'uyari') tr.classList.add('sev-' + v); const b = tr.querySelector('.netOnay'); if (b) b.style.display = (R.pers[b.dataset.i] || {}).netSor ? '' : 'none'; });
  $$('input[data-phf]', root).forEach((el) => { const v = gp(R, el.dataset.phf); const ph = (v === null || v === undefined || !v) ? '' : (el.dataset.t === 'pct' ? String(fix(v * 100, 2)).replace('.', ',') : fmt(v, 'int')); if (el.placeholder !== ph) el.placeholder = ph; });   // % yer tutucu en çok 2 ondalık (35,67; “35,66666” değil – 28.11.2026)
  persKapat(root);
}
// Personel listesinde çalışma türüne göre kullanılmayan alanlar kapalı (karar 07.12.2026).
// Kapalı alandaki eski değer SİLİNMEZ (karar: saklansın, gizlensin) – hesapta zaten kullanılmaz; tür geri
// değişince görünür. Ücretlide gelişmiş “(bütçe yılı) / (sonraki yıl) net maaş (elle)” saat ücretidir, açık kalır.
const PERS_KAPALI = { 'Kadrolu': ['ucretliSaat'], 'Ders Saat Ücretli': ['mevcutNet'] };   // 09.12.2026: ücretlide maaşa dahil saat ve ek ders açık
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
function updateView(id) {
  const root = $('#v-' + id); if (!root) return;
  updateOuts(root);
  if (RENDER[id]) RENDER[id]();
  $$('.fatura-bilgi', root).forEach((el) => { el.innerHTML = faturaBilgiHtml(el.dataset.yer); });
}
function updateAll() {
  updateView(CUR);
  yillariGuncelle();
  updateChrome();
}
function updateChrome() {
  const u = R.ozet.uyariSayisi;
  const chip = $('#chip');
  const ze = R.zorunluEksik || [];
  chip.className = 'chip' + (u ? ' bad' : ze.length ? ' eksik' : ''); chip.textContent = (u ? `⚠ ${u} kontrol UYARI` : '') + (u && ze.length ? ' · ' : '') + (ze.length ? `Eksik veri: ${ze.length}` : u ? '' : '✔ Tüm kontroller TAMAM');
  chip.title = ze.length ? 'Girilmemiş: ' + ze.join(', ') : '';
  const setB = (id, txt, cls) => { const b = $(`#nav a[data-v="${id}"] .bd`); if (b) { b.textContent = txt; b.className = 'bd ' + (cls || ''); b.style.display = txt ? '' : 'none'; } };
  const nOg = R.og.filter((o) => o.R > 0).length;
  setB('ogrenci', nOg ? nOg + '/9' : '', nOg ? 'ok' : 'warn');
  setB('personel', R.personelToplam.kisi ? String(R.personelToplam.kisi) : '', R.personelToplam.kisi ? 'ok' : 'warn');
  setB('ig', R.ig.top.C > 0 ? '✔' : '', 'ok');
  setB('mizan', R.V.mizanSatir ? String(R.V.mizanSatir) : '', R.mizanEslesmeyen ? 'bad' : 'ok');
  setB('ozet', u ? String(u) : ze.length ? '' : '✔', u ? 'bad' : 'ok');
  setB('sonuc', ze.length ? '' : R.ozet.vok < 0 ? 'zarar' : 'kâr', R.ozet.vok < 0 ? 'bad' : 'ok');
  const os_ = $('#ornekSerit'); if (os_) os_.style.display = S.ui && S.ui.ornekVeri ? '' : 'none';   // “Örnek veri yüklü” (bayrakla; 17.12.2026)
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
// derse girilen haftalık saat (09.12.2026 düzeni: maaşa dahil + ek ders); “boş” = ikisi de girilmemiş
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
function digerGiderTablo() {      // Diğer Giderler: ad (değiştirilebilir) + bütçe yılı tutarı
  return `<div class="tw"><table class="dgt"><thead><tr><th class="inh">Gider (adı değiştirilebilir)</th><th class="inh">${DONEM(0)} tutarı (TL)</th></tr></thead><tbody>
${S.params.digerGider.map((d, i) => `<tr><td class="inc">${inp(`params.digerGider.${i}.ad`, 'text', { g: 'dgg', r: i, c: 0 })}</td><td class="inc">${inp(`params.digerGider.${i}.tutar`, 'num', { g: 'dgg', r: i, c: 1 })}</td></tr>`).join('')}
<tr class="tot"><td>TOPLAM DİĞER GİDERLER</td><td class="n">${outc('derived.digerGiderToplam')}</td></tr></tbody></table></div>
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
  ${fld(`Mevcut ek ders saat ücreti (net, tüm öğretmenler için aynı; ${YIL(-1)} Aralık)`, P('ekUcret'), 'num', { unit: 'TL', hint: 'Yönetmelik md. 43/5: özel okul ek ders ücreti resmî okul tutarından az olamaz.' })}
  ${fld('Mevcut takviye ders saat ücreti (net, tüm öğretmenler için aynı)', P('takUcret'), 'num', { unit: 'TL', phf: 'derived.takUcret.0', hint: 'Takviye saatleri maaşa dahil saate sayılmaz; kadrolu ve ders saat ücretli öğretmenlere ayrıca bu ücretle ödenir (kişiye özel ek ders ücreti takviyeyi etkilemez). Boşsa ek ders saat ücreti kullanılır.' })}
</div><div>
  <h3 style="margin-top:0">Kayıt dönemleri ve erken kayıt indirimi</h3>
  <div class="tw"><table><thead><tr><th>Dönem</th><th class="inh">Başlangıç</th><th class="inh">Bitiş</th><th class="inh">İndirim</th></tr></thead><tbody>
  ${S.params.donem.map((d, i) => `<tr><td class="l">${i + 1}. dönem</td><td class="inc c">${i === 0 ? inp('params.donem.0.bas', 'date') : outc(`V.donemBas.${i}`, 'date')}</td><td class="inc">${inp(`params.donem.${i}.bit`, 'date')}</td><td class="inc">${inp(`params.donem.${i}.indirim`, 'pct', { min: 0, max: 1 })}</td></tr>`).join('')}</tbody></table></div>
  <h3>Diğer giderler (faturasız; KDV hariç, ${DONEM(0)})</h3>
  ${digerGiderTablo()}
</div></div>
<h3>Diğer gelirler (KDV hariç; adet × birim fiyat)</h3>
${digerGelirTablo()}</div>
<div class="card" id="maasArtisKart"><h2>Personel maaş artışı</h2>
<!-- istek 09.12.2026 bölümünden Nakit akışı kartının üstüne taşındı (bölüm kapalıyken de görünür) -->
<div class="tw"><table><thead><tr><th>Personel sınıfı</th><th class="inh">Zam ayı</th><th class="inh">Ek puan (asgari ücret artışının üstüne)</th><th>${YIL(0)} Ocak artış oranı<br>(mevcut → ${YIL(0)} net maaş)</th><th>${YIL(1)} Ocak artış oranı<br>(${YIL(0)} → ${YIL(1)} net maaş)</th><th class="inh">Ek oran – yalnız bu sınıf<br>(Eylül–Ağustos net maaşlarına)</th></tr></thead><tbody>
${S.params.sinif.map((s, i) => `<tr><td class="l">${esc(s.ad)}</td><td class="inc">${sel(`params.sinif.${i}.zamAyi`, AYLAR)}</td><td class="inc">${inp(`params.sinif.${i}.ekPuan`, 'pct')}</td><td class="n o">${outc(`derived.artisOran1.${i}`, 'pct')}</td><td class="n o">${outc(`derived.artisOranGoster.${i}`, 'pct')}</td><td class="inc">${inp(`params.maasEkSinif.${i}`, 'pct', { min: -0.5, max: 1 })}</td></tr>`).join('')}
<tr class="tot"><td>Asgari ücret Ocak artışı (hesaplanan)</td><td></td><td></td><td class="n">${outc('derived.asgArtis1', 'pct')}</td><td class="n">${outc('derived.asgArtis', 'pct')}</td><td></td></tr></tbody></table></div>
<p class="sub">Zam ayı Eylül–Aralık olan sınıfta bütçe dönemine tek zam düşer (${YIL(1)} net maaş = ${YIL(0)} net maaş; ${YIL(1)} Ocak asgari ücret artışı tutarı değiştirmez). Zam ayı Ocak–Ağustos ise ikinci zam ${YIL(1)} oranıyla yapılır. Kişiye özel zam ayı da aynı kurala uyar.</p>
</div>
<div class="card"><h2>Nakit akışı</h2>
<div class="grid2"><div>
  ${fld('1 Eylül nakit mevcudu (isteğe bağlı; kümülatif nakit buradan başlar)', P('nakitBaslangic'), 'num', { unit: 'TL', min: -1e15 })}
  ${fld('Peşin ödemenin hesaba geçme süresi (kayıttan sonra)', P('nakitGun'), 'int', { unit: 'gün', min: 0, max: 365 })}
</div><div>
  ${fld('Taksit sayısı (peşin ödemeyenler; ilk taksit kayıt ayında)', P('nakitTaksit'), 'int', { unit: '', min: 1, max: 24 })}
  ${fld('Varsayılan alış KDV oranı (Aylık Dağılım’da oranı olmayan kodlar)', P('nakitAlisKdv'), 'pct', { min: 0, max: 1 })}
</div></div>
<p class="sub">Aylık tablo <a class="lnk" data-go="nakit">Nakit Akışı</a> ekranındadır; gider kodlarının aylara dağılımı <a class="lnk" data-go="dagilim">Aylık Dağılım</a> ekranına Okulist Analiz programından yapıştırılır (yoksa eşit dağılım). 1 Eylül nakit mevcudu Yıl Devri’nde temizlenir.</p></div>`;
  return yillik + `<details class="tumpar"><summary>Tüm parametreler (nadiren değişenler dahil)</summary>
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
  ${fld('<span id="hedefMarjEt">Hedef kâr marjı – eğitim ve takviye ders (toplam maliyet üzerine)</span>', P('hedefMarj'), 'pct', { min: 0, max: 5 })}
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
  ${fld('İndirim oranları gözden geçirildi mi? (kayıt dönemi indirimleri dahil)', 'ui.indirimOnay', 'sel-n', { sel: [[1, 'Evet – bu oranlar okulumuzun oranları'], [0, 'Hayır']], t: 'sel-n', unit: '', hint: 'Boş çalışma programın başlangıç oranlarıyla gelir ve bu oranlar geliri düşürür. Bir oranı değiştirince de gözden geçirilmiş sayılır.' })}
  ${fld('Kayıt yenileme / sadakat indirimi – mevcut öğrenci (eğitim ve etüt)', P('sadakat'), 'pct', { min: 0, max: 1 })}
  ${fld('Kardeş indirimi (eğitim ve etüt; erken kayıt ve sadakat sonrası fiyata)', P('kardesIndirim'), 'pct', { min: 0, max: 1 })}
  ${fld('Okul personeli çocuğu indirimi (tüm kalemler)', P('personelIndirim'), 'pct', { min: 0, max: 1 })}
  ${fld('İdari personel çocuğu indirimi (tüm kalemler)', P('idariIndirim'), 'pct', { min: 0, max: 1 })}
  ${S.params.indirimKurali === 'kalsin' ? '<p class="sub" id="indirimKural">İndirimlerin toplamı %100’ü aşan sınıfta gelir <b>eksi indirimle</b> hesaplanıyor. <button class="btn sm noprint" data-act="indirim-uygula">Gelir 0’ın altına inmesin</button></p>' : ''}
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
<!-- “Diğer giderler”in buradaki kopyası kaldırıldı (karar 09.12.2026); tablo yalnız üstteki “Bu yıl güncellenecekler”de -->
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
  return head + '<div class="fatura-bilgi" data-yer="ogrenci"></div>' + (basit ? viewOgrBasit() : viewOgrAyrinti()) + viewCinsiyet() + viewMevcut();
}
// Ortaokulda kız ve erkek ayrı şube (istek 02.12.2026): seçenek kapalıyken hesap değişmez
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
// Takviye ders yalnız ortaokulun son sınıfında (karar 09.12.2026); tek paket kipinde öbür sınıfların kutusu kapalı, 0 sayılır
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
<div class="tw"><table><thead><tr><th></th>${S.params.donem.map((d, p) => `<th class="inh">${p + 1}. dönem<br><small>indirim ${fmt(E.N(d.indirim), 'pct0')}</small></th>`).join('')}<th>Toplam</th></tr></thead><tbody>${dg('dagYen', 'Yenileme')}${dg('dagYeni', 'Yeni kayıt')}</tbody></table></div></div>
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
<div class="tw st"><table><thead>
<tr class="g"><th rowspan="2">Sınıf</th><th rowspan="2">Kademe</th><th rowspan="2" class="inh">Giriş sınıfı</th><th rowspan="2" class="inh">Bu sınıfa geçecek mevcut öğrenci</th><th colspan="5" class="inh">Yenileme (kayıt dönemine göre)</th><th rowspan="2">Yenileme toplam</th><th rowspan="2">Zayiat</th><th colspan="5" class="inh">Yeni kayıt (kayıt dönemine göre)</th><th rowspan="2">Yeni kayıt toplam</th><th rowspan="2">TOPLAM ÖĞRENCİ</th><th rowspan="2" class="inh">Şube sayısı</th><th rowspan="2">Şube başı öğrenci</th><th rowspan="2" class="inh">Kardeşi ile kayıtlı</th><th rowspan="2" class="inh">Okul personeli çocuğu</th><th rowspan="2" class="inh">İdari personel çocuğu</th><th rowspan="2" class="inh">Peşin ödeyen</th><th rowspan="2" class="inh">Burslu öğrenci</th><th rowspan="2" class="inh">Ortalama burs oranı</th><th rowspan="2" class="inh">Muaf öğrenci (%3 kontenjan)</th><th rowspan="2" class="inh">Etüt alan öğrenci</th><th rowspan="2" class="inh">Takviye ders alan öğrenci</th></tr>
<tr class="g">${[1, 2, 3, 4, 5].map((j) => th(j + '. dönem', 'inh')).join('')}${[1, 2, 3, 4, 5].map((j) => th(j + '. dönem', 'inh')).join('')}</tr></thead>
<tbody>${rows}
<tr class="tot"><td>TOPLAM</td><td></td><td></td><td class="n">${sm('mevcut')}</td>${[0, 1, 2, 3, 4].map((j) => `<td class="n">${sm('yen.' + j)}</td>`).join('')}<td class="n">${sm('J')}</td><td class="n">${sm('K')}</td>${[0, 1, 2, 3, 4].map((j) => `<td class="n">${sm('yeni.' + j)}</td>`).join('')}<td class="n">${sm('Q')}</td><td class="n">${outc('ogrToplam')}</td><td class="n">${outc('subeToplam')}</td><td class="n">${R && R.subeToplam ? '' : ''}</td><td class="n">${sm('kardes')}</td><td class="n">${sm('personelCocuk')}</td><td class="n">${sm('idariCocuk')}</td><td class="n">${sm('pesin')}</td><td class="n">${sm('burslu')}</td><td></td><td class="n">${sm('muaf')}</td><td class="n">${sm('etutAlan')}</td><td class="n">${sm('takviyeAlan')}</td></tr>
</tbody></table></div></div>`;
}

// ---------------------------------------------------------------- görünüm: Personel
function viewPers() {
  const SIN = S.params.sinif.map((s) => s.ad);
  const rows = S.personel.map((p, i) => {
    const I = (path, t, c, o) => `<td class="inc">${inp(`personel.${i}.${path}`, t, Object.assign({ g: 'pers', r: i, c }, o || {}))}</td>`;
    const Sx = (path, opts, c) => `<td class="inc">${sel(`personel.${i}.${path}`, opts, { g: 'pers', r: i, c })}</td>`;
    const bl = p.belge && !E.blank(p.ad);
    return `<tr data-rc="pers.${i}.sev"><td class="c">${i + 1}<input type="checkbox" class="persSec noprint" data-pid="${esc(p.id)}" aria-label="${i + 1}. satırı seç" title="Satırı seç"${PERS_SEC.has(p.id) ? ' checked' : ''}></td>${I('ad', 'text', 0, { belge: bl && p.ad === p.belge.ad })}${Sx('sinif', SIN, 1)}<td class="inc"><select class="in" data-path="personel.${i}.gorev" data-t="sel" data-g="pers" data-r="${i}" data-c="2"></select></td>
<td class="o">${outc(`pers.${i}.grup`, 'txt')}</td><td class="o c">${outc(`pers.${i}.hesap`, 'txt')}</td>
${Sx('tur', ['Kadrolu', 'Ders Saat Ücretli'], 5)}${Sx('dagitim', E.DAG_LIST, 6)}${I('pay.0', 'num', 7, { min: 0, max: 100 })}${I('pay.1', 'num', 8, { min: 0, max: 100 })}${I('pay.2', 'num', 9, { min: 0, max: 100 })}
${I('maasaDahil', 'num', 10, { min: 0, max: 60 })}${I('ekDers', 'num', 11, { min: 0, max: 60 })}${I('nobet', 'num', 12, Object.assign({ min: 0, max: 60 }, bl ? { phf: `pers.${i}.nobetOneri`, belge: true } : {}))}${I('takviyeSaat', 'num', 13, { min: 0, max: 60 })}
<td class="n o">${outc(`pers.${i}.O`, 'z')}</td><td class="n o">${outc(`pers.${i}.P`, 'z')}</td><td class="c o">${outc(`pers.${i}.zamAyi`, 'txt')}</td>
${I('mevcutNet', 'num', 17, bl ? { phf: `pers.${i}.netOneri`, belge: true } : {}).replace('</td>', `<span class="o kiraNet" data-p="pers.${i}.kiraNetYazi" data-f="txt" title="Kira brüte dahil seçildi: yazdığınız net maaş kira dahil sayılır; hesapta mevcut kira düşülmüş tutar kullanılır. Yazdığınız rakam değişmez."></span></td>`)}<td class="n o"><span class="o" data-p="pers.${i}.S" data-f="z" data-saat="${i}"></span></td><td class="n o"><span class="o" data-p="pers.${i}.T" data-f="z" data-saat="${i}"></span></td>
${I('ucretliSaat', 'num', 20)}${I('ozelEkDers', 'num', 21)}${I('digerEk', 'num', 22)}
<td class="n o"><b>${outc(`pers.${i}.Y`, 'z')}</b></td><td class="o" style="white-space:normal;min-width:260px;font-size:12px">${outc(`pers.${i}.uyari`, 'txt')} <button class="btn sm noprint netOnay" style="display:none" data-act="net-onay" data-i="${i}" title="Yazılı net Aralık maaşıdır; uyarıyı kaldır">Doğru</button></td>${Sx('emekli', ['Emekli'], 26)}<td class="inc adv">${sel(`personel.${i}.zamAyiOverride`, AYLAR, { g: 'pers', r: i, c: 27 })}</td><td class="inc adv">${sel(`personel.${i}.zamSayisiOverride`, ['Tek zam', 'İki zam'], { g: 'pers', r: i, c: 28 })}</td><td class="inc adv">${inp(`personel.${i}.yeniNetOverride`, 'num', { g: 'pers', r: i, c: 29 })}</td><td class="inc adv">${inp(`personel.${i}.sonrakiNetOverride`, 'num', { g: 'pers', r: i, c: 30 })}</td>
${I('kira', 'num', 31, { min: 0 })}${Sx('kiraAy', AYLAR, 32)}${Sx('kiraBrut', ['Brüte dahil', 'Brüte dahil değil'], 33)}<td class="n o">${outc(`pers.${i}.kiraBY`, 'z')}</td></tr>`;
  }).join('');
  return `${ikPersKartHtml()}<div id="kadroKarsi"></div><div class="card"><h2>Personel listesi (isim bazında, ${S.personel.length} satır)</h2>
<p class="sub">Her personel bir satırdır. Ad, personel sınıfı, görev, çalışma türü, <b>haftalık</b> ders saatleri ve mevcut net maaş girilir; yıllık işveren maliyeti kendiliğinden hesaplanır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Personel sınıfı</b> zam ayını ve artış oranını belirler. <b>Görev</b> listesi sınıfa göre süzülür (Norm Kadro görev tablosundan).</li><li><b>Maaşa dahil ders saati</b> – kadroluda: MEB sözleşmesindeki temel ücrete dahil ders saati (ör. 20 + 20 usulünde 20). Ders saat ücretlide: derse girdiği saat; saat ücretiyle ödenir.</li><li><b>Ek ders saati</b>: maaşa dahil saatin üstünde girdiği ders (çizelgedeki dersler, etüt dahil). Kadroluda da ücretlide de ek ders ücretiyle ödenir.</li><li><b>Nöbet</b>: haftalık nöbet saati; ek ders ücretiyle ödenir.</li><li><b>Takviye ders saati</b>: takviye ders saat ücretiyle ödenir (Varsayımlar; boşsa ek ders ücreti). Maliyeti Takviye Ders kalemine yazılır.</li><li><b>Toplam ders saati</b> = maaşa dahil + ek ders + nöbet + takviye. 40 / 45 saat sınırına nöbet dahildir.</li><li><b>Ek ders saati (ödenen)</b> = ek ders + nöbet. Ek ders sınırı bu toplama bakar.</li><li><b>Maliyet dağıtımı</b> boşsa görevin varsayılanı kullanılır. Kademe yüzdeleri doluysa onlar önce gelir.</li><li><b>İstisnai zam:</b> Gelişmiş sütunlardan o kişinin <i>zam ayını</i> (ör. Ocak) seçin. <i>${YIL(0)} net maaş</i> bu ayda, <i>${YIL(1)} net maaş</i> 12 ay sonra (ör. Ocak ${YIL(1)}) devreye girer.</li><li><b>Ders saat ücretli</b> öğretmende girilen ders saati net ücreti bugünkü ücrettir. Zam ayında personel sınıfının artış oranıyla artar; 12 ay sonra bir kez daha artar.</li><li>Ücretlinin yeni saat ücretleri ${YIL(0)} / ${YIL(1)} net maaş sütunlarında “/saat” ile görünür. Gelişmiş sütunlarda elle yazılan tutar saat ücretidir.</li><li>Çalışma türünde kullanılmayan alanlar gri ve kapalıdır (ücretlide mevcut net maaş; kadroluda ders saati ücreti). İçlerindeki eski değer silinmez, hesaba girmez.</li></ul></details>
<div class="row noprint"><span>Varsayılan maaşa dahil ders saati</span><span style="display:inline-block;width:70px">${inp('ui.maasaDahilVars', 'int', { min: 0, max: 40 })}</span><button class="btn sm" data-act="pers-brans-bos">Boş ders saatlerini ders planından doldur</button><button class="btn sm" data-act="pers-brans-tum">Tüm ders saatlerini yeniden dağıt</button><button class="btn sm" data-act="pers-10">＋ 10 satır ekle</button><button class="btn warn sm" data-act="pers-temizle">Personel tablosunu temizle</button><span id="persMsg" class="okc"></span></div>${persGeriHtml()}
${S.personel.some((p) => p.belge && !E.blank(p.ad)) ? '<p class="sub"><span class="belgeyazi">Mavi</span> satırlar muhtasar beyannamesinden kendiliğinden eklendi (kısaltılmış adla). Personel sınıfını ve görevi seçin; doğru net maaşı mavi sayının üzerine yazın.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Mevcut net maaş alanı boşsa beyannamedeki <b>gerçek net</b> kullanılır ve mavi görünür.</li><li>Gerçek net = brüt − SGK işçi payı − kesilen gelir ve damga vergisi; ek ödemeler dahildir.</li><li><b>Beyanname neti toplamdır</b> (temel ücret + ek ders + yan haklar). Ek ders saatini ya da diğer ek ödemeyi ayrıca giriyorsanız mevcut net maaşı ek derssiz yazın; yoksa ek ders iki kez sayılır (satırda uyarı çıkar).</li><li>Eksik gün varsa 30 güne tamamlanır; kısmi süreli çalışanda tamamlanmaz.</li></ul></details>' : ''}<p class="sub noprint"><b>Kolay giriş:</b> görev seçilince boş olan personel sınıfı, çalışma türü ve maaşa dahil ders saati kendiliğinden dolar. Yukarıdaki düğmeler ders saatlerini ders planından dağıtır.</p><details class="ayr noprint"><summary>Ayrıntılar</summary><ul><li>Maaşa dahil ders saati yalnız kadrolu eğitim personelinde kendiliğinden dolar.</li><li>Düğmeler, görevin ders planındaki haftalık saatini o görevdeki öğretmenlere eşit dağıtır.</li><li>Kadroluda önce maaşa dahil saat dolar, kalanı ek ders olur. Ücretlide hepsi maaşa dahil saattir.</li><li>Farklı olanı elle düzeltin.</li></ul></details>
<label class="noprint" style="font-size:13px"><input type="checkbox" id="advp"> Gelişmiş sütunlar: zam ayını, zam sayısını (tek / iki zam), ${YIL(0)} / ${YIL(1)} net maaşı kişiye özel elle yaz (boşsa sınıfa göre otomatik)</label>
<div class="tw st" style="max-height:72vh"><table id="tblpers"><thead><tr><th>#</th><th class="inh">Ad soyad</th><th class="inh">Personel sınıfı</th><th class="inh">Görev / branş</th><th>Grup</th><th>Muhasebe hesabı</th><th class="inh">Çalışma türü</th><th class="inh">Maliyet dağıtımı</th><th class="inh">Anaokulu %</th><th class="inh">İlkokul %</th><th class="inh">Ortaokul %</th><th class="inh">Maaşa dahil ders saati (Haftalık)</th><th class="inh">Ek ders saati (Haftalık)</th><th class="inh">Nöbet (Haftalık)</th><th class="inh">Takviye ders saati (Haftalık)</th><th>Toplam ders saati (Haftalık)</th><th title="Ek ders + nöbet: ek ders ücretiyle ödenen saat">Ek ders saati (Haftalık, nöbet dahil)</th><th>Zam ayı</th><th class="inh">MEVCUT NET MAAŞ</th><th>${YIL(0)} net maaş</th><th>${YIL(1)} net maaş</th><th class="inh"><div class="thust">Mevcut tutarlar (program enflasyonla artırır)</div>Ücretli: ders saati net ücreti</th><th class="inh"><div class="thust">Mevcut tutarlar (program enflasyonla artırır)</div>Kişiye özel ek ders ücreti (Merkezi Zümre vb.)</th><th class="inh" title="Ek ders ay katsayısıyla ödenir. Kadroluda: Şubat ve Haziran yarım, Temmuz ve Ağustos yok, diğer aylar tam (yılda 9 aylık tutar). Ders saat ücretlide: Eylül–Haziran tam (yılda 10 aylık tutar).">Diğer aylık ek ödeme (Temmuz–Ağustos hariç)</th><th>YILLIK İŞVEREN MALİYETİ</th><th>Kontrol ve uyarılar</th><th class="inh" title="Emekli çalışanda SGK işçi ve işveren payı, Varsayımlar'daki emekli oranlarıyla hesaplanır.">Emekli mi?</th><th class="adv inh">Zam ayı (elle)</th><th class="adv inh" title="Boş: zam ayına göre (Eylül–Aralık tek zam, Ocak–Ağustos iki zam). Tek zam: bütçe döneminde yalnız zam ayında bir artış (ör. D. Eğitimi personeli Ocak + Tek zam). Elle yazılan net maaş her şeyin üstündedir.">Zam sayısı (elle)</th><th class="adv inh">${YIL(0)} net maaş (elle)</th><th class="adv inh">${YIL(1)} net maaş (elle)</th><th class="inh" title="Kurumun bugün ödediği aylık kira (bütçe yılından önceki Aralık). Beyannameden gelen net maaş önerisinden düşülür.">Aylık kira (mevcut, kurum öder)</th><th class="inh" title="${S.params.giderYontem === 'endeks' ? 'Kira bu ayda, önceki 12 ayın aylık enflasyonuyla (yıllık oranlar aylık bileşik artışa çevrilir) artar; 12 ay sonra yeniden.' : 'Kira bu ayda, önceki 12 ayın enflasyon tahminleriyle (her yılın oranı ÷ 12) artar; 12 ay sonra yeniden.'}">Kira artış ayı</th><th class="inh" title="Brüte dahil: kira bordroda ödenir, SGK ve vergiyle brütleşir. Dahil değil: ödenen kira aynen gider olur.">Kira brüte dahil mi?</th><th>${YIL(0)} kira (12 ay)</th></tr></thead>
<tbody>${rows}<tr class="tot"><td></td><td>TOPLAM</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('personelToplam.MD')}</td><td class="n">${outc('personelToplam.ED')}</td><td class="n">${outc('personelToplam.NB')}</td><td class="n">${outc('personelToplam.N')}</td><td class="n">${outc('personelToplam.O')}</td><td class="n">${outc('personelToplam.P')}</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('personelToplam.Y')}</td><td>${outc('personelToplam.kisi', 'int')} kişi</td><td></td><td class="adv"></td><td class="adv"></td><td class="adv"></td><td class="adv"></td><td></td><td></td><td></td><td class="n">${outc('personelToplam.kira', 'z')}</td></tr></tbody></table></div></div>`;
}

// ---------------------------------------------------------------- görünüm: Norm Kadro
function planSecenek(j) { const n = PLAN_LIB_DATA.lib[String(j)].planlar.map((x) => x[0]); return j === 5 ? n.concat([PLAN_LIB_DATA.kendiAd]) : n; }
function viewNorm() {
  const G = S.norm.gorevler, DAG = E.DAG_LIST.concat(['Branş saatleri', 'Ortaokul erkek', 'Ortaokul erkek dışı']), PLB = PLAN_LIB_DATA, O5 = PLB.okul5, NCRS = PLB.courses.length;
  // ---- tek tablo (istek 27.11.2026): plan seçim tablosu kalktı; değiştirilebilen saatler yeşil hücrede (PLB.sinir)
  const duzenlenir = (j, i) => (PLB.sinir && PLB.sinir[String(j)] || []).some((x) => x[0] === i);
  // ---- 2) etkin program + okutan atamaları (tek tablo; son 5 satır yedek)
  const okut = (i, k, cc) => `<td class="inc"><select class="in" data-path="norm.cizelge.${i}.${k}" data-t="sel" data-g="cz" data-r="${i}" data-c="${cc}" data-okutan="${i}.${k}"></select></td>`;
  const prog = S.norm.cizelge.map((cz, i) => {
    const plan = i < NCRS;
    const ders = plan ? `<td>${esc(PLB.courses[i])}</td>` : `<td class="inc">${inp(`norm.cizelge.${i}.ders`, 'text', { g: 'cz', r: i, c: 0 })}</td>`;
    const saat = S.ogr.map((_, j) => {
      if (!plan) return `<td class="inc">${inp(`norm.cizelge.${i}.saat.${j}`, 'num', { g: 'cz', r: i, c: 4 + j, min: 0, max: 20 })}</td>`;
      // gri (belgedeki) saat de değiştirilebilir (09.12.2026); boşsa belgedeki saat, farklıysa açık sarı + Eğitim Birimi uyarısı
      if (!duzenlenir(j, i)) return `<td class="inc gri">${inp(`norm.plan.ozel.${j}.${i}`, 'num', { g: 'pd', r: i, c: j, phf: `plan.taban.${j}.${i}` }).replace('class="in', 'class="in pdoz')}</td>`;
      return `<td class="inc">${inp(`norm.plan.duz.${j}.${i}`, 'num', { g: 'pd', r: i, c: j, phf: `plan.eff.${j}.${i}` }).replace('class="in', 'class="in pdin')}</td>`;
    }).join('');
    // İngilizce iki ayrı satır (karar 11.12.2026): Türk öğretmen ve Native öğretmen
    // ayrı girilir, altında salt okunur toplam. Veri yapısı değişmez (toplam ders planında, Native S.norm.native'de): app_norm.js
    if (i === 6) {
      const nOk = (k, cc) => `<td class="inc${k === 'okutan3E' ? ' cins-alan' : ''}"><select class="in" data-path="norm.native.${k}" data-t="sel" data-g="cz" data-r="N" data-c="${cc}" data-okutan="N.${k}"></select></td>`;
      const nSaat = S.ogr.map((_, j) => `<td class="inc">${inp(`norm.native.saat.${j}`, 'num', { g: 'nat', r: 0, c: j, min: 0, max: 20 }).replace('class="in', 'class="in natin')}</td>`).join('');
      const tSaat = S.ogr.map((_, j) => `<td class="inc${duzenlenir(j, 6) ? '' : ' gri'}">${ingTurkInp(j)}</td>`).join('');
      return `<tr class="ingTurk"><td>İngilizce – Türk öğretmen</td>${okut(i, 'okutan1', 1)}${okut(i, 'okutan2', 2)}${okut(i, 'okutan3', 3)}${okut(i, 'okutan3E', 13).replace('<td class="inc">', '<td class="inc cins-alan">')}${tSaat}<td class="n o">${outc(`norm.cizelge.${i}.M`, 'int')}</td></tr>`
        + `<tr class="natRow"><td>İngilizce – Native öğretmen</td>${nOk('okutan1', 1)}${nOk('okutan2', 2)}${nOk('okutan3', 3)}${nOk('okutan3E', 13)}${nSaat}<td class="n o">${outc('norm.nativeM', 'int')}</td></tr>`
        + `<tr class="ingTop"><td title="Türk + Native; ders planı sınırları bu toplama bakar"><i>İngilizce toplam (bilgi)</i></td><td></td><td></td><td></td><td class="cins-alan"></td>${S.ogr.map((_, j) => `<td class="c o">${outc(`plan.eff.${j}.6`, 'int')}</td>`).join('')}<td class="n o"><span data-ingtopm></span></td></tr>`;
    }
    return `<tr>${ders}${okut(i, 'okutan1', 1)}${okut(i, 'okutan2', 2)}${okut(i, 'okutan3', 3)}${okut(i, 'okutan3E', 13).replace('<td class="inc">', '<td class="inc cins-alan">')}${saat}<td class="n o">${outc(`norm.cizelge.${i}.M`, 'int')}</td></tr>`;
  }).join('');
  const headCls = S.ogr.map((o, j) => (j === 5 ? `<th class="inh" style="min-width:150px">${esc(o.ad)}<br>${sel('norm.plan.secim.5', planSecenek(5), { g: 'pl', r: 5, c: 0 })}</th>` : th(esc(o.ad)))).join('');
  const lim = (j) => (PLB.sinir && PLB.sinir[String(j)] || []).map(([r, a, u]) => `${PLB.courses[r].replace(/ \(.*$/, '')} ${a}–${u}`).join(', ');
  const plan = `<div class="card"><h2>Ders planı ve okutan atamaları (her sınıfta haftalık toplam 40 saat)</h2>
<div id="ortakFarkMsg"></div><p class="sub">2027-28 Ders Saatleri Planlaması. Saatler belgedeki gibi gelir; <b>yeşil hücreler</b> izin verilen aralıkta değiştirilir. Okutan sütunlarında dersi veren görevi seçin. Norm kadro bu tablodan hesaplanır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Boş hücre belgedeki saati kullanır; silik sayı o saattir. Hücreyi boşaltınca belgedeki saate döner.</li><li>Öbür saatler de değiştirilebilir. Eğitim Birimi ortak saatlerinden ya da izin verilen aralıktan farklı her hücre <b>açık sarı</b> görünür ve uyarı çıkar; hesap yeni saatle yapılır.</li><li><b>Anasınıfı:</b> ${lim(0)}. İngilizceye eklenen her saat Okul öncesi eğitim programından kendiliğinden düşer.</li><li><b>1.–4. sınıf:</b> ${[1, 2, 3, 4].map((j) => `${j}. sınıf ${lim(j)}`).join('; ')}. Ek saat önce Oyun ve Fiziki Etkinlikler’den düşer; o yoksa ek verilen Türkçe’den düşer. Toplam 40 kalır.</li><li><b>5. sınıf:</b> program sütun başından seçilir: İngilizce Hazırlık 1–3, Akademik + İngilizce, Akademik + Atölyeler ya da Okul Programı.</li><li>5. sınıfta beş akademik ders izin verilen aralıkta değiştirilebilir: ${lim(5)}. Okul Programı’nda: ${O5.rows.map((r, k) => `${PLB.courses[r].replace(/ \(.*$/, '')} ${O5.alt[k]}–${O5.ust[k]}`).join(', ')}.</li><li><b>6.–8. sınıf:</b> 1. Program gelir. 2. Program’dan farklı olan dersler iki programın saatleri arasında değiştirilebilir.</li><li>5.–8. sınıfta toplam 40 değilse uyarı çıkar.</li><li><b>İngilizce:</b> Türk öğretmenin ve Native öğretmenin saatleri ayrı satırlara yazılır. Altındaki <i>İngilizce toplam</i> ikisinin toplamıdır ve ders planındaki İngilizce saatidir; izin verilen aralık ve 40 saat bu toplama bakar.</li><li>Türk öğretmen hücresi boşsa belgedeki İngilizce saatinden Native düşülür (silik sayı).</li><li><b>Okutan sütunları:</b> Anaokulu, İlkokul 1–4, Ortaokul 5–8.</li><li>Son 5 satır yedektir. Buraya ders ve saat yazarsanız alt toplam 40’ı aşar ve uyarı verir.</li></ul></details>
<div class="tw st" style="max-height:72vh"><table><thead><tr><th>Ders</th><th class="inh">Okutan (Anaokulu)</th><th class="inh">Okutan (İlkokul 1–4)</th><th class="inh">Okutan (Ortaokul 5–8)</th><th class="inh cins-alan" title="Kız ve erkek ayrı şube açıkken ortaokul erkek şubelerinde dersi veren görev; boşsa Ortaokul okutanı. Kız şubeleri Ortaokul okutanında kalır.">Okutan (Ortaokul erkek şube)</th>${headCls}<th>Haftalık toplam (tüm şubeler)</th></tr>
<tr class="g"><th colspan="4">Şube sayısı (Öğrenci sayfasından)</th><th class="cins-alan"></th>${S.ogr.map((o, i) => `<th>${outc(`og.${i}.sube`)}</th>`).join('')}<th></th></tr></thead>
<tbody>${prog}</tbody>
<tfoot class="yapisik"><tr class="tot"><td colspan="4">ALT TOPLAM (şube başı haftalık ders saati) – 40 olmalı<br><span style="font-weight:normal">Durum</span></td><td class="cins-alan"></td>${S.ogr.map((_, j) => `<td class="c">${outc(`plan.toplam.${j}`, 't40')}<br><span style="font-weight:normal;font-size:11px;white-space:normal">${outc(`plan.durum.${j}`, 'dur40')}</span></td>`).join('')}<td class="n">${outc('norm.czToplamHaftalik')}</td></tr></tfoot></table></div></div>`;
  // ---- 3) görev tablosu
  const rows = G.map((g, i) => {
    const I = (path, t, c, o) => `<td class="inc">${inp(`norm.gorevler.${i}.${path}`, t, Object.assign({ g: 'nk', r: i, c }, o || {}))}</td>`;
    const Sx = (path, opts, c) => `<td class="inc">${sel(`norm.gorevler.${i}.${path}`, opts, { g: 'nk', r: i, c })}</td>`;
    return `<tr data-gi="${i}"><td class="inc">${inp(`norm.gorevler.${i}.ad`, 'text', { g: 'nk', r: i, c: 0 })}</td>${Sx('grup', ['Eğitim', 'İdari', 'Destek'], 1)}${Sx('yontem', ['Ders saati', 'Şube', 'Öğrenci', 'Sabit'], 2)}${I('olcut', 'num', 3)}${Sx('dagitim', DAG, 4)}${Sx('kalem', ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'], 5)}
<td class="n o">${outc(`norm.rows.${i}.G`, 'd1')}</td><td class="n o"><b>${outc(`norm.rows.${i}.H`, 'd2')}</b></td><td class="n o">${outc(`norm.rows.${i}.I`)}</td><td class="n o">${outc(`norm.rows.${i}.J`, 'd1')}</td><td class="n o">${outc(`norm.rows.${i}.K`, 'd2')}</td><td class="c o">${outc(`norm.rows.${i}.L`, 'txt')}</td><td class="n o">${outc(`norm.rows.${i}.M`, 'z')}</td><td class="n o">${outc(`norm.rows.${i}.N`, 'z')}</td>${I('birim', 'num', 14, { phf: `norm.rows.${i}.W` })}<td class="n o">${outc(`norm.rows.${i}.W`, 'z')}</td><td class="o">${outc(`norm.rows.${i}.X`, 'txt')}</td><td class="inc">${sel(`norm.gorevler.${i}.kapatma`, ['Yeni kadro', 'Ek ders'], { g: 'nk', r: i, c: 17 })}</td><td class="n o">${outc(`norm.rows.${i}.cap`, 'cap')}</td><td class="n o">${outc(`norm.rows.${i}.P`, 'z')}</td></tr>`;
  }).join('');
  const gorev = `<div class="card"><h2>Görev tanımları ve norm ölçütleri</h2>
<p class="sub">Her görev için norm yöntemi ve ölçüt girilir; norm kişi, açık ve açık maliyeti kendiliğinden hesaplanır. Son 3 satır yedektir.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Norm yöntemi – Ders saati:</b> norm kişi = yukarıdaki tabloda o göreve yazılan haftalık ders saati ÷ ölçüt. Ölçüt, bir öğretmenin haftalık toplam ders saatidir (maaşa dahil + ek ders).</li><li><b>Şube:</b> her ölçüt kadar şubeye 1 kişi. <b>Öğrenci:</b> her ölçüt kadar öğrenciye 1 kişi. <b>Sabit:</b> ölçüt kadar kişi.</li><li><b>Açık maliyeti</b> = açık ders saati × uygulanan birim maliyet × yıllık ders haftası + açık kişi × uygulanan birim maliyet.</li><li><b>Uygulanan birim maliyet</b> otomatiktir. Görevde personel girilmişse o personelin yıllık işveren maliyeti ortalamasıdır (ders saatlilerde TL / haftalık ders saati-yıl; diğerlerinde TL / kişi-yıl).</li><li>Görevde personel yoksa aynı gruptaki (Eğitim / İdari / Destek) personelin ortalaması kullanılır. O da yoksa elle yazılan değer olduğu gibi kullanılır; görevin ya da grubun ortalaması varken elle değerin etkisi yoktur (hangisinin kullanıldığı “Birim maliyet kaynağı” sütununda yazar).</li>${S.params.birimKurali === 'hesapla' ? "<li><b>Boş birim</b> hesaplanır: gruptaki kadrolu personelin ortalaması. Boş birim ve grup ortalaması asgari ücretlinin yıllık işveren maliyetinden (" + outc('derived.asgYillik', 'int') + ' TL) az olamaz.</li>' : '<li>Bu çalışmada <b>boş birim 0</b> sayılır. <button class="btn sm noprint" data-act="birim-uygula">Birimleri programa hesaplat</button></li>'}<li><b>Açığı kapatma yöntemi – Yeni kadro:</b> açık saat uygulanan birim maliyetle fiyatlanır.</li><li><b>Ek ders:</b> mevcut öğretmenlere ek ders verileceği varsayılır; açık saat ek ders birim maliyetiyle fiyatlanır (${outc('norm.ekDersBirim', 'd2')} TL / ders saati, işveren maliyeti).</li><li>Ek dersle kapatılacak açık, o görevdeki öğretmenlerin kapasitesini aşarsa kapasite hücresi kırmızı olur.</li></ul></details>
<label class="noprint" style="font-size:13px"><input type="checkbox" data-ui="normGizle"${S.ui.normGizle ? ' checked' : ''}> Yalnız kullanılan görevleri göster (norm ihtiyacı ve personeli olmayan görevler gizlenir)</label>
<div class="tw st" style="max-height:60vh"><table id="tblnorm"><thead><tr><th class="inh">Görev / branş</th><th class="inh">Grup</th><th class="inh">Norm yöntemi</th><th class="inh">Ölçüt (öğretmen toplam ders saati / şube / öğrenci / adet)</th><th class="inh">Varsayılan dağıtım</th><th class="inh">Ücret kalemi</th><th>Norm haftalık ders saati</th><th>NORM KİŞİ</th><th>Mevcut kişi</th><th>Mevcut haftalık ders saati</th><th>Fark (kişi)</th><th>Durum</th><th>Açık ders saati</th><th>Açık kişi</th><th class="inh">Birim maliyet – elle (varsayılan; otomatik veri yoksa)</th><th>Uygulanan birim maliyet</th><th>Birim maliyet kaynağı</th><th class="inh">Açığı kapatma yöntemi (ders saati görevlerinde)</th><th>Ek ders kapasitesi (haftalık saat)</th><th>AÇIK MALİYETİ</th></tr></thead>
<tbody>${rows}<tr class="tot"><td>TOPLAM</td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('norm.top.G', 'd1')}</td><td class="n">${outc('norm.top.H', 'd2')}</td><td class="n">${outc('norm.top.I')}</td><td class="n">${outc('norm.top.J', 'd1')}</td><td></td><td></td><td class="n">${outc('norm.top.M')}</td><td class="n">${outc('norm.top.N')}</td><td></td><td></td><td></td><td></td><td></td><td class="n">${outc('norm.top.P')}</td></tr></tbody></table></div></div>`;
  const share = NK_DUZENLEME ? '' : `<div class="card noprint"><h2>Müdür yardımcılarıyla paylaş</h2>
<p class="sub"><b>Düzenleme dosyası:</b> tek başına açılan bir dosyadır; çift tıklanınca doğrudan norm kadro çalışması açılır. Müdür yardımcıları yalnız norm kadroyu, ders planını, okutan atamalarını ve ders saatlerini düzeltir, “Değişiklikleri kaydet” ile aldıkları dosyayı size gönderir; siz onu yukarıdaki “Norm kadroyu içeri al” ile alırsınız. Personel adı, ücret ve maliyet dosyaya girmez.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Dosyayı e-posta ya da ortak klasörle gönderebilirsiniz; tarayıcıda açılır, boş dosya ya da içeri alma adımı yoktur.</li><li>Öğrenci ve şube sayıları bilgi olarak gelir, dosyada değiştirilmez.</li><li>Kaydedilen dosya alınırken ne değişeceği gösterilir; onaydan sonra “Geri al” ile dönülebilir; başka kurumun ya da yılın dosyası uyarıyla gelir.</li><li><b>Maliyet sütunlarıyla oluştur (yönetim için):</b> salt okunur rapor (ders planı, okutanlar, norm kadro ve açık maliyeti); yazdırılabilir.</li></ul></details>
<div class="row"><button class="btn pri" data-act="nk-duzenleme">Müdür yardımcıları için düzenleme dosyası oluştur</button><button class="btn" data-act="share-norm-cost">Maliyet sütunlarıyla oluştur (yönetim için)</button></div></div>`;
  return '<div id="birimNorm"></div>' + normAktarHtml() + share + plan + gorev;      // dışarı / içeri alma kartı (app_norm.js)
}
// ---------------------------------------------------------------- görünüm: Senaryolar
// ---------------------------------------------------------------- Gösterge ekranı (istek 09.12.2026)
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
// ---- gösterge → plana uygula (karar 09.12.2026: göstergedeki değerleri plana aktaran düğme)
// Maaş: her personel sınıfının ek puanına x eklenir (göstergedeki hesabın aynısı; zam ayı kuralı aynen). Ücret: göstergenin öğrenci geliri
// ortalaması ÷ plandaki oranı, planın bugünkü uygulanan fiyatlarına uygulanır ve ELLE yazılır – her sınıfın karar fiyatları (eğitim, etüt,
// takviye, yemek, kitap), tek paket kipinde ayrıca grupların paket tutarı (params.paketElle). Kalan fark TL yuvarlamasıdır. Kârlılık plan girdisi değildir (ücret ve maaşın sonucu); hedef kâr oranı değişmez.
// Uygulamadan önceki plan bellekte tutulur: “Geri al” bir tıkla döner (sayfa yenilenince kalkar).
let GST_GERI = null;
function gstUygulaHesap() {
  // Fiyat kaynağı uygulamadan ÖNCEKİ planın uygulanan fiyatlarıdır (inceleme 09.12.2026: maaş sonrası yeniden hesaplanan otomatik fiyatlar
  // kullanılınca “Ücret sabit”te liste fiyatları düşüyor, kalemler arasında kayıyordu). Her sınıfın beş kalemi aynı oranla (gösterge ücret
  // ortalaması ÷ plandaki) çarpılıp elle yazılır; tek paket kipinde grup paketi de. Ücret sabitse oran 1: fiyatlar birebir aynı kalır.
  const t = gstTaban(), x = GST.x;
  if (Math.abs(x) < 1e-9 && Math.abs(GST.u - t.u0) < 0.005) return null;
  if (!(t.u0 > 0)) return { hata: 'Planda öğrenci geliri yok; göstergedeki ücret plana uygulanamaz.' };
  const f = Math.abs(GST.u - t.u0) < 0.005 ? 1 : GST.u / t.u0;
  const s = clone(S); s.params.sinif.forEach((c) => { c.ekPuan = E.N(c.ekPuan) + x; });
  const paket = !!(R.paket && R.paket.aktif && R.paket.gruplar.length);
  // MEB tavanı aşılamaz (karar 09.12.2026 da tavanın üstüne yazmaz) – tavanı olan kalem tavanda kalır
  const tavanda = [];
  const yaz = (v, tv, ad) => { const y = Math.round(E.N(v) * f); if (paket && tv > 0 && y > tv) { tavanda.push(ad); return tv; } return y; };
  // Ücret Esaslı çalışma (karar 12.12.2026): fiyatlar zaten MEB tavanında, beş kalemi eşit oranla çarpmak artışı tavana kırptırır (yalnız yemek
  // artardı). Bu kipte değişim ücret kısayolu kuralıyla yazılır (Engine.ucretDegistir – Özet › Hızlı deneme ile aynı): artışta eğitim (tavana
  // kadar) → etüt → yemek, azaltmada yemek (maliyete kadar) → etüt → eğitim; takviye ve kitap-kırtasiye değişmez. Ücret sabitse (f = 1)
  // fiyatlara hiç dokunulmaz – bu kipte fiyat maliyetten türemez, elle dondurmak gerekmez.
  const mb = R.fiyatKurali === 'mebbis';
  let ud = null;
  if (mb && f !== 1) { ud = E.ucretDegistir(S, R, f - 1, false); s.ucret.karar = ud.karar; }
  if (!mb) R.motor.forEach((o, i) => { s.ucret.karar[i] = [yaz(o.R, o.K, `${o.A} eğitim`), yaz(o.Y, o.U, `${o.A} etüt`), yaz(o.AG, o.AB, `${o.A} takviye`), yaz(o.AO, 0), yaz(o.AW, o.AR, `${o.A} kitap`)]; });
  // kitap uygulama fiyatı sütunu aynı oranla (ilanı aşmaz); boşsa boş kalır – gelir oran ya da maliyetten (karar 11.12.2026)
  if (paket) s.ucret.kitapUyg = s.ucret.kitapUyg.map((v, i) => (E.blank(v) ? null : Math.min(Math.round(E.N(v) * f), E.N(s.ucret.karar[i] && s.ucret.karar[i][4]) || Infinity)));
  if (paket) R.paket.gruplar.forEach((g) => { s.params.paketElle[g.id] = Math.round((g.paket + 0) * f); });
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
  const imza = JSON.stringify([R.ozet.topGelir, R.ozet.topGider, R.ozet.netOgr]);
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
  const gg = $('#gstGeri'); if (gg) gg.innerHTML = gstGeriHtml();
  $('#gstSonuc').innerHTML = `<div class="tw"><table><tbody>
<tr><td>Toplam gelir (KDV hariç)</td><td class="n">${tl(gelir)}</td><td class="sub0">plan ${tl(t.gelir0)}</td></tr>
<tr><td>Toplam gider</td><td class="n">${tl(gx.gider)}</td><td class="sub0">plan ${tl(t.gider0)}</td></tr>
<tr><td><b>Vergi öncesi kâr</b></td><td class="n"><b>${tl(kar)}</b></td><td class="sub0">plan ${tl(oz.vok)}</td></tr>
<tr><td>Liste paket ortalaması (KDV dahil, aynı oranda)</td><td class="n">${tl(oz.tabloTop.paket * oranU)}</td><td class="sub0">plan ${tl(oz.tabloTop.paket)}</td></tr>
<tr><td>Personel sınıflarının artış oranı (${YIL(0)} / ${YIL(1)})</td><td class="n" colspan="2">${S.params.sinif.map((c, i) => `${esc(c.ad)}: ${pct1(gx.oran1[i])} / ${gx.oran2[i] === null || typeof gx.oran2[i] === 'string' ? 'tek zam' : pct1(gx.oran2[i])}`).join(' · ')}</td></tr>
</tbody></table></div>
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
  const btn = [-0.15, -0.10, -0.05, 0, 0.05, 0.10].map((d) => `<button class="btn sm" data-act="sen:${d}">${d > 0 ? '+' : ''}${Math.round(d * 100)}%</button>`).join('');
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
</tbody></table></div><p class="sub" id="senSifir" style="display:none"></p></div>
<div class="card"><h2>Başa baş noktası</h2>
<div class="tw"><table><tbody>
<tr><td>Öğrenci başı katkı (net gelir − değişken gider), TL</td><td class="n o">${outc('senaryo.katki', 'int')}</td></tr>
<tr><td><b>Başa baş öğrenci sayısı</b> (şube ve kadro sabitken)</td><td class="n o"><b>${outc('senaryo.basabas', 'd1')}</b></td></tr>
<tr><td>Plana göre fark (− = plandan bu kadar eksikte kâr sıfırlanır)</td><td class="n o">${outc('senaryo.basabasFark', 'd1')}</td></tr>
<tr><td>Hedef kârı tutturan öğrenci sayısı (şube ve kadro sabitken)</td><td class="n o">${outc('senaryo.hedefOgr', 'd1')}</td></tr>
<tr><td><b>Başa baş öğrenci sayısı</b> (şube birleştirme dahil)</td><td class="n o"><b id="senBB"></b></td></tr>
</tbody></table></div>
<div id="senKapat"></div></div></div>
<div class="card"><h2>Devam eden öğrencide sözleşme tavanı kontrolü (eğitim ücreti)</h2>
<p class="sub">Devam eden öğrencide yasal artış sınırı, öğrencinin geçen yılki <b>sözleşme ücreti</b> üzerinden işler. Tablo, kayıt yenilemenin <b>en geç hangi dönemde</b> yapılırsa sınırın aşılmayacağını gösterir. Bilgi amaçlıdır; kesin kontrol sözleşme üzerinden yapılır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Tablo, geçen yıl belirtilen dönemde kaydolan öğrenci içindir: bu yıl en geç gösterilen dönemde yenilerse ödediği eğitim ücreti sınırı aşmaz.</li><li>Sınır = (ÜFE+TÜFE)/2 × ara sınıf katsayısı.</li><li>Varsayım: geçen yılın dönem indirimleri bu yılkilerle aynıdır.</li><li>Varsayım: öğrenci geçen yıl da sadakat indiriminden yararlanmıştır.</li></ul></details>
<div class="tw"><table><thead><tr><th>Sınıf (bu yıl)</th><th>Geçen yıl ilan (bir alt sınıf)</th><th>Bu yıl uygulanan eğitim ücreti</th><th>Liste artışı</th>${[1, 2, 3, 4, 5].map((p) => `<th>Geçen yıl ${p}. dönemde kaydolan</th>`).join('')}</tr></thead><tbody>${tav}</tbody></table></div></div>`;
}
RENDER.ogrenci = function () {
  document.querySelectorAll('#cins-kart .cins-alan').forEach((el) => { el.style.display = E.N(S.params.cinsiyetAyri) === 1 ? '' : 'none'; });
};
RENDER.senaryo = function () {
  gstCiz();
  const s = R.senaryo, bb = $('#senBB'), kp = $('#senKapat'), sf = $('#senSifir');
  // %0 satırı plandan farklıysa nedeni (V.1.1.2): yalnız değişim %0'ken ve fark varken görünür
  if (sf) { const v = s.delta === 0 && Math.abs(s.sifirFark) >= 0.5; sf.style.display = v ? '' : 'none';
    sf.textContent = v ? `%0 satırı, şube başı öğrenci sayısı birleştirme eşiğinin altında kalan şubeleri birleştirilmiş sayar; plan mevcut şube sayısını kullanır. Aradaki fark (${fmt(s.sifirFark, 'int')} TL) bu birleştirme tasarrufudur.` : ''; }
  if (bb) bb.textContent = s.basabasBirlesik ? `${fmt(s.basabasBirlesik.ogr, 'd1')}  (plana göre ${fmt(s.basabasBirlesik.delta, 'pct')})` : (s.plan.kar <= 0 ? 'Plan zaten zararda' : '—');
  if (kp) kp.innerHTML = s.kapatma.length ? `<h3>Kapatma önerilen sınıflar (senaryoda)</h3><div class="tw"><table><thead><tr><th>Sınıf</th><th>Öğrenci</th><th>Kapatılırsa kaybedilen katkı</th><th>Şube ve kadro tasarrufu</th><th>Kâra etkisi</th></tr></thead><tbody>${s.kapatma.map((k) => `<tr><td class="l">${esc(k.ad)}</td><td class="n">${fmt(k.ogr, 'int')}</td><td class="n">${fmt(k.kaybedilenKatki, 'int')}</td><td class="n">${fmt(k.tasarruf, 'int')}</td><td class="n ${k.etki < 0 ? 'redc' : 'okc'}"><b>${fmt(k.etki, 'int')}</b></td></tr>`).join('')}</tbody></table></div><p class="sub">Kâra etkisi artıysa şubeyi kapatmak finansal olarak daha iyidir; karar sizindir.</p>` : '';
};

// Norm Kadro ölçütü uyarısı (karar 11.12.2026
// yalnız branş öğretmenleri = “Ders saati” yöntemi): 30 (> 30), 24 (> 24), yoksa 0
function normSaatUyari(g) { if (!g || g.yontem !== 'Ders saati' || E.blank(g.olcut)) return 0; const v = E.N(g.olcut); return v >= 30 ? 30 : (v > 24 ? 24 : 0); }
RENDER.norm = function () {
  const bn = $('#birimNorm'); if (bn) bn.innerHTML = NK_DUZENLEME ? '' : birimHtml('birimNormMsg');
  document.querySelectorAll('.cins-alan').forEach((el) => { if (!el.closest('#cins-kart')) el.style.display = E.N(S.params.cinsiyetAyri) === 1 ? '' : 'none'; });
  const tn = $('#tblnorm'); if (tn) { tn.classList.toggle('gz', !!S.ui.normGizle); $$('tr[data-gi]', tn).forEach((tr) => { const i = Number(tr.dataset.gi), r = R.norm.rows[i]; tr.classList.toggle('kullanilmaz', !E.blank(S.norm.gorevler[i].ad) && !(r.H > 0) && !(r.I > 0));
    tr.classList.toggle('nk-eksik', r.L === 'EKSİK'); tr.classList.toggle('nk-fazla', r.L === 'FAZLA');   // satır boyama (karar 09.12.2026)
    // branş öğretmeni ölçütü 25–29 sarı, 30 ve üzeri kırmızı (24 boyanmaz) – yalnız ölçüt hücresi (karar 11.12.2026)
    const td = tr.querySelector(`[data-path="norm.gorevler.${i}.olcut"]`), uy = normSaatUyari(S.norm.gorevler[i]);
    if (td) { const c = td.closest('td'); c.classList.toggle('nk-24', uy === 24); c.classList.toggle('nk-30', uy === 30); c.title = uy === 30 ? 'Haftalık 30 saat ve üzeri' : (uy ? 'Haftalık 24 saatin üzerinde' : ''); } }); }
  // yeşil ders saati hücreleri: izin verilen aralığın dışı kırmızı (aralık 5. sınıfta seçilen programa göre değişir)
  $$('input.pdin').forEach((el) => {
    const p = el.dataset.path.split('.'), j = Number(p[3]), r = Number(p[4]), v = gp(S, el.dataset.path);
    const s = ((R.plan && R.plan.sinir[j]) || []).find((x) => x[0] === r);
    const bad = !!s && !E.blank(v) && (v !== Math.round(v) || v < s[1] || v > s[2]);
    el.classList.toggle('ortakFark', bad); el.title = s ? `İzin verilen aralık: ${s[1]}–${s[2]} saat` + (bad ? ' – Eğitim Birimi ortak saatlerinden farklı' : '') : '';
  });
  // gri (belgedeki) saat değiştirildiyse açık sarı; uyarı ve farklar listesi (istek 09.12.2026)
  $$('input.pdoz').forEach((el) => {
    const p = el.dataset.path.split('.'), j = Number(p[3]), r = Number(p[4]);
    const f = R.plan && R.plan.fark[j] ? R.plan.fark[j].find((x) => x.r === r && !x.yesil) : null;
    el.classList.toggle('ortakFark', !!f); el.title = f ? `Belgedeki ortak saat: ${f.belge} – Eğitim Birimi ortak saatlerinden farklı` : '';
  });
  ingRender();      // İngilizce – Türk öğretmen kutuları ve toplam satırı (app_norm.js)
  // İngilizce (Native): İngilizce saatinden fazlası kırmızı (eski kayıt; hesapta İngilizce saatine indirilir)
  $$('input.natin').forEach((el) => {
    const j = Number(el.dataset.path.split('.')[3]), f = !!(R.plan && R.plan.nativeFazla && R.plan.nativeFazla[j]);
    el.classList.toggle('bad', f); el.title = f ? `Native saati İngilizce saatinden (${R.plan.eff[j][6]}) fazla olamaz; hesapta ${R.plan.eff[j][6]} saat alındı` : '';
  });
  const fm = $('#ortakFarkMsg');
  if (fm) {
    const liste = [];
    (R.plan ? R.plan.fark : []).forEach((fs, j) => fs.forEach((f) => liste.push(`${esc(S.ogr[j] ? S.ogr[j].ad : (j + '. sınıf'))} – ${esc(PLAN_LIB_DATA.courses[f.r])}: ortak ${esc(f.belge)} → ${F(f.deger, 'd1').replace(/,0$/, '')} saat`)));
    fm.innerHTML = liste.length ? `<div class="msg w ortakFarkKutu"><b>⚠ Eğitim Birimi ortak saatlerinden farklı bir uygulama yapıldı; Eğitim Birimi ile görüşülmesi gerekir.</b> Hesap yeni saatlerle yapılıyor (${liste.length} hücre):<ul style="margin:4px 0 0 18px">${liste.map((x) => `<li>${x}</li>`).join('')}</ul></div>` : '';
  }
};

// ---------------------------------------------------------------- görünüm: İşletme Giderleri
// Okulist Analiz programının "gider" bölümü varsa (veri sözleşmesi 2) tek sütunlu görünüm: bu yıl tahmini faturalardan gelir;
// beş sütunlu giriş "ayrıntılı giriş" olarak açılabilir (orada elle yazılan satırda eski yöntem geçerlidir).
const FG = () => (S.fatura && S.fatura.gider && Array.isArray(S.fatura.gider.kalemler) && S.fatura.gider.kalemler.length ? S.fatura.gider : null);
const pctTr = (x) => { const v = Math.round(E.N(x) * 1000) / 10; return (v < 0 ? '−' : '') + '%' + Math.abs(v).toLocaleString('tr-TR'); };
// MEB artış sınırı dayanağı önerisi (26.11.2026): Okulist Analiz programı BTSO'nun ÜFE / TÜFE tablosundan son açıklanan ayın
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
// V.1.1.7 (R-8): geçen dönemin faturası olmayan ayları ortalamayla tamamlandıysa bildirilir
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
    if (r.tip === 'baslik') return `<tr class="sec"><td>${esc(r.kod)}</td><td colspan="14">${esc(r.ad)}</td></tr>`;
    if (r.tip === 'toplam') return `<tr class="tot"><td></td><td>${esc(r.ad)}</td>${'<td></td>'.repeat(9)}<td class="n">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td></td></tr>`;
    if (r.tip === 'personel') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="8" class="o"><i>Bordro (Personel sayfası) – otomatik</i></td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    if (r.tip === 'norm') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="8" class="o"><i>Norm Kadro sayfası – otomatik</i></td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    return `<tr data-ii="${i}"><td>${esc(r.kod || '')}</td><td>${esc(r.ad || '')}<span class="kyn" data-kyn="${i}"></span></td><td class="n o">${outc(`ig.rows.${i}.C`)}</td><td class="n o">${outc(`ig.rows.${i}.E`)}</td><td class="n o">${outc(`ig.rows.${i}.kalan`)}</td><td class="n o">${outc(`ig.rows.${i}.F`, 'pct')}</td><td class="l o" data-bk="${i}"></td><td class="n o">${outc(`ig.rows.${i}.G`)}</td><td class="inc">${inp(`ig.${i}.enf`, 'pct', { g: 'ig', r: i, c: 9, min: -1, max: 5, phf: `ig.rows.${i}.enf` })}</td><td class="n o">${outc(`ig.rows.${i}.H`)}</td><td class="inc">${inp(`ig.${i}.karar`, 'num', { g: 'ig', r: i, c: 11 })}</td><td class="n o"><b>${outc(`ig.rows.${i}.J`)}</b></td>
<td class="inc">${sel(`ig.${i}.dagitim`, E.DAG_LIST, { g: 'ig', r: i, c: 13 })}</td><td class="inc">${sel(`ig.${i}.kalem`, KAL, { g: 'ig', r: i, c: 14 })}</td><td class="inc">${inp(`ig.${i}.degisken`, 'pct', { g: 'ig', r: i, c: 15, min: 0, max: 1 })}</td></tr>`;
  }).join('');
  const bos = (n) => '<td></td>'.repeat(n);
  return `<div class="card"><h2>Genel işletme giderleri (7/A hesap planı ve sabit kıymet alımları)</h2>
${igYontemNotu()}
<p class="sub" id="igEnfOzet"></p><div id="igOgr"></div><div id="igBirikimli"></div>
<label class="noprint" style="font-size:13px"><input type="checkbox" data-ui="igGizle"${S.ui.igGizle ? ' checked' : ''}> Boş hesapları gizle (tutarı olmayan gider satırları)</label>
<div class="tw st" style="max-height:70vh"><table id="tblig"><thead><tr><th>Hesap</th><th>Gider kalemi</th><th>Geçen dönem gerçekleşen (Eylül–Ağustos)</th><th>Bu dönem gerçekleşen<br><small>${esc(S.fatura.gider.gercekDonem || '—')}</small></th><th>Geçen dönemin kalan ayları</th><th>${IG_ENDEKS() ? 'Kalan ayların beklenen artışı<br><small>enflasyon + öğrenci</small>' : 'Büyüme'}</th><th>${IG_ENDEKS() ? 'Tahminin dayanağı' : 'Büyümenin dayanağı'}</th><th>${DONEM(-1)} (bu yıl) tahmini</th><th class="inh">Kaleme özel enflasyon (%)<br><small>boşsa genel oran</small></th><th>${DONEM(0)} tahmini</th><th class="inh">Bütçe kararı</th><th>KULLANILAN BÜTÇE</th><th class="inh">Dağıtım anahtarı</th><th class="inh">Ücret kalemi</th><th class="inh">Öğrenciye göre değişen pay (%)<br><small>0 = sabit, 100 = tam değişken</small></th></tr></thead>
<tbody>${rows}
<tr><td></td><td>Diğer Giderler (Varsayımlar’dan)</td><td colspan="9" class="o"><i><a class="lnk" data-go="varsayim">Varsayımlar</a> – faturasız giderler, ${DONEM(0)} tutarı (büyüme ve enflasyon uygulanmaz)</i></td><td class="n o">${outc('ig.top.diger')}</td><td class="c o">Öğrenci</td><td class="c o">Eğitim</td><td class="c o">sabit</td></tr>
${satir26(9)}
<tr class="tot"><td></td><td>TOPLAM GİDER</td>${bos(9)}<td class="n">${outc('ig.top.giderToplam')}</td>${bos(3)}</tr>
<tr><td></td><td>Personel giderleri (740.01 + 740.02 + 770.01)</td><td colspan="9"></td><td class="n">${outc('ig.top.personel')}</td>${bos(3)}</tr>
<tr><td></td><td>Personel dışı işletme giderleri</td><td colspan="9"></td><td class="n">${outc('ig.top.isletmeGider')}</td>${bos(3)}</tr></tbody></table></div></div>`;
}
// 260 / 264 yatırımları (K11, 24.12.2026): fatura verisindeki gerçekleşen alım yalnız öneridir, “Hesaba kat” ile yazılır.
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
const IG_ENDEKS = () => S.params.giderYontem === 'endeks';
// İşletme Giderleri açıklaması (yönteme göre); fatura verili ve ayrıntılı görünüm ortak
function igYontemNotu() {
  if (!IG_ENDEKS()) return `<p class="sub"><b>Kaleme özel enflasyon</b> boşsa genel oran (silik rakam) kullanılır. <b>Bütçe kararı</b> doluysa o kullanılır. <b>253–255 sabit kıymet alımları</b> doğrudan maliyete eklenir. <b>Öğrenciye göre değişen pay</b> yalnız <a class="lnk" data-go="senaryo">Senaryolar</a> ekranında kullanılır. Faturasız giderler <a class="lnk" data-go="varsayim">Varsayımlar</a> ekranındaki Diğer Giderler’e yazılır.</p>`;
  return `<p class="sub"><b>${DONEM(-1)} (bu yıl) tahmini</b> = netleşen aylar + geçen yılın kalan ayları × aylık enflasyon × (1 + değişen pay × öğrenci artışı). <b>${DONEM(0)} tahmini</b> = bu yılın her ayı × aylık enflasyon × (1 + değişen pay × bütçe yılı öğrenci artışı).</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Aylık enflasyon (kayan 12 ay):</b> Varsayımlar’daki yıllık oranlar aylık bileşik artışa çevrilir; her ayın artışı geçen yılın aynı ayına göredir ve aradaki 12 ayın düştüğü takvim yıllarının oranlarıyla bulunur. ${YIL(-1)} ve öncesi için “(ÜFE + TÜFE) / 2” kutusu, ${YIL(0)} ve ${YIL(1)} için yıllık enflasyon tahmini kutuları kullanılır (${YIL(1)} boşsa ${YIL(0)} oranı).</li><li>Kalemin aylık dağılımı (fatura verisi) ağırlıktır: kışın yoğun gider kışın artışını alır. Mizan ya da elle girilen satırda Eylül–Kasım 3 ay, geçen yılın kalan tutarı 9 aya eşit sayılır; Ağustos tutarları kullanılmaz.</li><li><b>Öğrenciye göre değişen pay</b> hesaba girer: 0 = öğrenci sayısından bağımsız, 100 = öğrenciyle aynı oranda değişir. Senaryolar da bu payı kullanır.</li><li>Kalemin kendi büyüme oranı kullanılmaz; <a class="lnk" data-go="ozet">Özet</a> › Kontroller’de kalemin gerçek değişimi beklenenden 25 puandan çok saparsa uyarı çıkar.</li><li>Geçen yıl tutarı olmayan <b>yeni kalem</b> gerçekleşen aylardan yıla oranlanır; yalnız bir ayda görülen yeni kalem (tek seferlik olabilir) oranlanmaz.</li><li><b>Kaleme özel enflasyon</b> doluysa bütün yıla yalnız o oran (öğrenci etkisiyle) uygulanır; <b>Bütçe kararı</b> doluysa o kullanılır. <b>253–255 sabit kıymet alımları</b> doğrudan maliyete eklenir. Faturasız giderler <a class="lnk" data-go="varsayim">Varsayımlar</a> ekranındaki Diğer Giderler’e yazılır.</li></ul></details>`;
}
function igOgrNotu() {
  const o = R.ig && R.ig.top && R.ig.top.ogr; if (!o || !IG_ENDEKS()) return '';
  const bu = o.gecenYok ? `geçen yıl öğrenci sayısı bulunamadı – bu yılın öğrenci etkisi 0 (Okulist Analiz satış faturası verisiyle gelir)` : `bu yıl ${fmt(o.bu, 'int')} öğrenci (${esc(o.ay)}), geçen yıl ${fmt(o.gecen, 'int')} (${esc(o.gecenAy)}) → ${pctTr(o.artisBu)}`;
  const by = o.mevcut > 0 ? `bütçe yılı ${fmt(o.butce, 'int')} öğrenci, mevcut ${fmt(o.mevcut, 'int')} → ${pctTr(o.artisBy)}` : 'mevcut öğrenci girilmedi – bütçe yılı öğrenci etkisi 0';
  return `<p class="sub" style="margin-top:0">Öğrenci etkisi: ${bu}; ${by}.</p>`;
}
const BUYUME_DAYANAK = { enflasyon: 'Enflasyon ((ÜFE + TÜFE) / 2, aylık artış)', kalem: 'Kalemin kendi değişimi (bu dönemki aylar ÷ geçen dönemin aynı ayları)', kurum: 'Kurum geneli (kalemin verisi az)', olagandisi: 'Kurum geneli', yeni: 'Yeni kalem: gerçekleşen yıla oranlandı', tek_seferlik: 'Yeni kalem, yalnız bir ayda görüldü – tek seferlik olabilir: yıla oranlanmadı', yeni_tek: 'Yeni kalem: gerçekleşen yıla oranlandı – tek seferlik olabilir (henüz tek ay var)', yok: 'Genel enflasyon (ölçülemedi)', endeks: 'Geçen yılın aynı ayları × aylık enflasyon × öğrenci etkisi' };
function viewIgAyrinti() {
  const KAL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'];
  const rows = S.ig.map((r, i) => {
    if (r.tip === 'bos') return '';
    const FB = !!(S.fatura && (S.fatura.gider || (Array.isArray(S.mizan) && S.mizan.length)));
    const I = (path, c, o) => `<td class="inc">${inp(`ig.${i}.${path}`, 'num', Object.assign({ g: 'ig', r: i, c, belge: FB && !!(o && o.phf) }, o || {}))}</td>`;
    const a = `<td>${esc(r.kod || '')}</td><td>${esc(r.ad || '')}<span class="kyn" data-kyn="${i}"></span></td>`;
    if (r.tip === 'baslik') return `<tr class="sec"><td>${esc(r.kod)}</td><td colspan="15">${esc(r.ad)}</td></tr>`;
    if (r.tip === 'toplam') return `<tr class="tot"><td></td><td>${esc(r.ad)}</td>${'<td></td>'.repeat(10)}<td class="n">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td></td></tr>`;
    if (r.tip === 'personel') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="9" class="o"><i>Bordro (Personel sayfası) – otomatik</i></td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    if (r.tip === 'norm') return `<tr><td>${esc(r.kod)}</td><td>${esc(r.ad)}</td><td colspan="9" class="o"><i>Norm Kadro sayfası – otomatik</i></td><td></td><td class="n o">${outc(`ig.rows.${i}.J`)}</td><td></td><td></td><td class="c o">sabit</td></tr>`;
    const kn = String(r.kod) === '740.04' ? `<tr class="kitapnot" data-kn="${i}" style="display:none"><td></td><td colspan="15" class="o"><small>ⓘ Kitap alımının zamanı yıldan yıla değişebilir; bu oran olağandışı görünüyor. Gerekirse Bütçe Kararı’na tutarı elle yazın.</small></td></tr>` : '';
    return `<tr data-ii="${i}">${a}${I('c', 2, { phf: `ig.rows.${i}.C` })}${I('d', 3, { phf: `ig.rows.${i}.D` })}${I('e', 4, { phf: `ig.rows.${i}.E` })}${I('da', 5, { phf: `ig.rows.${i}.DA` })}${I('ea', 6, { phf: `ig.rows.${i}.EA` })}<td class="n o">${outc(`ig.rows.${i}.F`, 'pct')}</td><td class="n o">${outc(`ig.rows.${i}.G`)}</td><td class="inc">${inp(`ig.${i}.enf`, 'pct', { g: 'ig', r: i, c: 9, min: -1, max: 5, phf: `ig.rows.${i}.enf` })}</td><td class="n o">${outc(`ig.rows.${i}.H`)}</td>${I('karar', 11)}<td class="n o"><b>${outc(`ig.rows.${i}.J`)}</b></td>
<td class="inc">${sel(`ig.${i}.dagitim`, E.DAG_LIST, { g: 'ig', r: i, c: 13 })}</td><td class="inc">${sel(`ig.${i}.kalem`, KAL, { g: 'ig', r: i, c: 14 })}</td><td class="inc">${inp(`ig.${i}.degisken`, 'pct', { g: 'ig', r: i, c: 15, min: 0, max: 1 })}</td></tr>${kn}`;
  }).join('');
  const bos = (n) => '<td></td>'.repeat(n);
  return `<div class="card"><h2>Genel işletme giderleri (7/A hesap planı ve sabit kıymet alımları)</h2>
<p class="sub">Geçen yıl tam dönem (Eylül–Ağustos), Eylül–Kasım (3 ay)${IG_ENDEKS() ? '' : ' ve Ağustos (1 ay)'} gerçekleşenlerini girin ya da <a class="lnk" data-go="mizan">Mizan</a> sayfasına yapıştırın. Bu yıl tahmini ve ${DONEM(0)} tahmini kendiliğinden hesaplanır.</p>${IG_ENDEKS() ? igYontemNotu() + '<p class="sub" id="igEnfOzet"></p><div id="igOgr"></div><div id="igBirikimli"></div>' : ''}<details class="ayr"${IG_ENDEKS() ? ' style="display:none"' : ''}><summary>Ayrıntılar</summary><ul><li>Mizan sayfasına Okulist Analiz programının Bütçe Tablosu ya da mizan yapıştırılır. Hücre boşsa yapıştırılan tutar silik rakamla görünür ve kullanılır; elle yazarsanız o geçerlidir.</li><li><b>Büyüme (Ağustos–Kasım karşılaştırması)</b> = (bu yıl Ağustos + Eylül–Kasım) ÷ (geçen yıl Ağustos + Eylül–Kasım) − 1.</li><li>Okul açılışı alımları bazı yıllar Ağustos’a, bazı yıllar Eylül’e düştüğü için Ağustos da karşılaştırmaya katılır. Ağustos tutarları yalnız büyümede kullanılır.</li><li>Bu yıl tahmini = Eylül–Kasım gerçekleşeni + (geçen yıl tam dönem − geçen yıl Eylül–Kasım) × (1 + büyüme).</li><li>${DONEM(0)} tahmini = ${DONEM(-1)} (bu yıl) tahmini × (1 + enflasyon).</li><li><b>Kaleme özel enflasyon</b> boşsa genel oran (silik rakam) kullanılır.</li><li>Geçen yıl tutarı olmayan <b>yeni kalemde</b> bu yılın Eylül–Kasım tutarı yıllığa çevrilir (× 4). Mevsimlik ya da tek seferlik yeni giderde doğru tutarı Bütçe kararına yazın.</li><li><b>Bütçe kararı</b> doluysa o kullanılır.</li><li><b>253–255 sabit kıymet alımları</b> (demirbaş, taşıt, tesis) doğrudan maliyete eklenir; amortisman ayrıca girilmez.</li><li><b>Öğrenciye göre değişen pay</b> yalnız <a class="lnk" data-go="senaryo">Senaryolar</a> ekranında kullanılır.</li><li>Faturasız giderler <a class="lnk" data-go="varsayim">Varsayımlar</a> ekranındaki Diğer Giderler’e yazılır.</li></ul></details>
<p class="sub" id="igEnfOzet"></p><div id="igBirikimli"></div>
<label class="noprint" style="font-size:13px"><input type="checkbox" data-ui="igGizle"${S.ui.igGizle ? ' checked' : ''}> Boş hesapları gizle (tutarı olmayan gider satırları)</label>
<div class="tw st" style="max-height:70vh"><table id="tblig"><thead><tr><th>Hesap</th><th>Gider kalemi</th><th class="inh">Geçen yıl gerçekleşen (tam dönem)</th><th class="inh">Geçen yıl Eylül–Kasım</th><th class="inh">Bu yıl Eylül–Kasım</th><th class="inh">Geçen yıl Ağustos${IG_ENDEKS() ? '<br><small>(yeni yöntemde kullanılmaz)</small>' : ''}</th><th class="inh">Bu yıl Ağustos${IG_ENDEKS() ? '<br><small>(yeni yöntemde kullanılmaz)</small>' : ''}</th><th>${IG_ENDEKS() ? 'Kalan ayların beklenen artışı (enflasyon + öğrenci)' : 'Büyüme (Ağustos–Kasım karşılaştırması)'}</th><th>${DONEM(-1)} (bu yıl) tahmini</th><th class="inh">Kaleme özel enflasyon (%)<br><small>boşsa genel oran</small></th><th>${DONEM(0)} tahmini</th><th class="inh">Bütçe kararı</th><th>KULLANILAN BÜTÇE</th><th class="inh">Dağıtım anahtarı</th><th class="inh">Ücret kalemi</th><th class="inh">Öğrenciye göre değişen pay (%)<br><small>0 = sabit, 100 = tam değişken</small></th></tr></thead>
<tbody>${rows}
<tr><td></td><td>Diğer Giderler (Varsayımlar’dan)</td><td colspan="10" class="o"><i><a class="lnk" data-go="varsayim">Varsayımlar</a> – faturasız giderler, ${DONEM(0)} tutarı (büyüme ve enflasyon uygulanmaz)</i></td><td class="n o">${outc('ig.top.diger')}</td><td class="c o">Öğrenci</td><td class="c o">Eğitim</td><td class="c o">sabit</td></tr>
${satir26(10)}
<tr class="tot"><td></td><td>TOPLAM GİDER</td>${bos(10)}<td class="n">${outc('ig.top.giderToplam')}</td>${bos(3)}</tr>
<tr><td></td><td>Personel giderleri (740.01 + 740.02 + 770.01)</td><td colspan="10"></td><td class="n">${outc('ig.top.personel')}</td>${bos(3)}</tr>
<tr><td></td><td>Personel dışı işletme giderleri</td><td colspan="10"></td><td class="n">${outc('ig.top.isletmeGider')}</td>${bos(3)}</tr></tbody></table></div></div>`;
}

RENDER.ig = function () {
  RENDER.kart26();
  const t = $('#tblig'); if (!t) return;
  t.classList.toggle('gz', !!S.ui.igGizle);
  $$('tr[data-ii]', t).forEach((tr) => { const r = R.ig.rows[Number(tr.dataset.ii)]; tr.classList.toggle('kullanilmaz', !(r.J > 0) && !(r.C > 0) && !(r.D > 0) && !(r.E > 0) && !(r.DA > 0) && !(r.EA > 0)); });
  $$('tr[data-kn]', t).forEach((tr) => { tr.style.display = R.ig.rows[Number(tr.dataset.kn)].kitapNot ? '' : 'none'; });
  $$('td[data-bk]', t).forEach((td) => {     // tek sütunlu görünüm: büyümenin dayanağı
    const r = R.ig.rows[Number(td.dataset.bk)];
    td.textContent = r.kaynak === 'fatura' ? (r.mizanYerine ? 'Kendi mizanınızdan (faturanın yerine) · ' : (r.mizanElle ? 'Mizandan (elle düzeltildi) · ' : '')) + (BUYUME_DAYANAK[r.buyumeKaynak] || '') + (r.buyumeKaynak === 'olagandisi' && r.kalemBuyume !== null && r.kalemBuyume !== undefined ? ` (kalemin değişimi ${pctTr(r.kalemBuyume)}, olağan dışı)` : '')
      : (r.kaynak === 'elle' ? 'Ayrıntılı girişte elle yazıldı' : (r.kaynak === 'mizan' ? (IG_ENDEKS() ? 'Mizan · ' + BUYUME_DAYANAK.endeks : 'Mizan (Ağustos–Kasım karşılaştırması)') : ''));
  });
  // değerin kaynağı (17.12.2026): fatura / mizan / elle – ve mizanın “bu yıl Eylül–Kasım”ı geçen yılın tam döneminden küçük değilse birikimli olabilir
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
  // innerHTML: genel metnindeki YIL() etiketleri <span> üretir (textContent ile kod düz metin görünüyordu – 12.12.2026); n sayı, g / g2 fmt çıktısı, kullanıcı metni yok
  const eo = $('#igEnfOzet'); if (eo) eo.innerHTML = n ? `Kaleme özel enflasyon ${n} kalemde kullanılıyor; diğer kalemlerde ${genel}.` : `Tüm kalemlerde ${genel} kullanılıyor; kaleme özel oran girilmedi.`;
};
document.addEventListener('change', (e) => { const el = e.target; if (el && el.dataset && el.dataset.ui) { S.ui[el.dataset.ui] = !!el.checked; touch(); } });
document.addEventListener('change', (e) => { if (e.target && e.target.id === 'advp') { const t = $('#tblpers'); if (t) t.classList.toggle('showadv', e.target.checked); } });
