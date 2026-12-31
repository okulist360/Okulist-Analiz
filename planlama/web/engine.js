/* Kayıt Ücreti Planlama – hesap motoru (Excel modelinin birebir JavaScript karşılığı) */
const Engine = (function () {
  'use strict';
  const PLAN = (typeof PLAN_LIB_DATA !== 'undefined') ? PLAN_LIB_DATA : require('./plan_lib.json');
  const KADEME = ['Anaokulu', 'İlkokul', 'Ortaokul'];
  const AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  const blank = (x) => x === null || x === undefined || x === '' || (typeof x === 'number' && isNaN(x));
  const N = (x) => {
    if (typeof x === 'number') return isFinite(x) ? x : 0;
    if (typeof x === 'string' && x.trim() !== '') { const v = Number(x.replace(/\./g, '').replace(',', '.')); return isFinite(v) ? v : 0; }
    return 0;
  };
  const p15 = (x) => Number(x.toPrecision(15));
  const xround = (x, d) => { d = d || 0; const m = Math.pow(10, d); const v = p15(Math.abs(x) * m); return (x < 0 ? -1 : 1) * Math.round(v) / m; };
  const rounddown = (x) => (x < 0 ? -1 : 1) * Math.floor(p15(Math.abs(x)));
  const roundup = (x) => (x < 0 ? -1 : 1) * Math.ceil(p15(Math.abs(x)));
  const ceiling = (x, sig) => (sig === 0 ? 0 : Math.ceil(p15(x / sig)) * sig);
  const mround = (x, m) => (m === 0 ? 0 : (x < 0 ? -1 : 1) * Math.round(p15(Math.abs(x) / m)) * m);
  const sum = (a) => a.reduce((s, v) => s + (v || 0), 0);
  const idx = (arr, v) => arr.indexOf(v);
  // Mizan tablosu – TABLO DÜZEYİNDE TEK, KALICI KİP (kod başına yedek / bayrak düzeni kalktı):
  //   S.ui.mizanKip = 'program': tablo programın (Okulist Analiz) satırlarıdır; program değeri m.orj'da. Fatura verili kodda hücre
  //     düzeltmesi FARK olarak, elle eklenen satır İLAVE olarak yansır (program satırı olmayan kodda da). Yeniden yüklemede program
  //     satırları tazelenir, düzeltmeler ve elle satırlar korunur.
  //   S.ui.mizanKip = 'kendi': tablo kurumun kendi mizanıdır. Mizanda satırı olan fatura kodunda C / D / E mizandan (faturanın YERİNE;
  //     büyüme ve tek seferlik işareti faturadan); mizanda satırı olmayan kod faturadan. ASLA ikisinin toplamı değil.
  //   Faturasız kodlar her iki kipte de eskisi gibi mizandan okunur.
  // Hücre kuralı: boşaltılan hücre programdan gelen değerdir (0 isteyen 0 yazar); hesap adı düzeltme sayılmaz. Fatura verili kalemde
  // Ağustos sütunları (da / ea) kullanılmaz; onların değişmesi düzeltme sayılmaz.
  // mizanKip: kayıtlı kip; yoksa (eski kayıt) fatura verisi varsa 'program' (eski kayıtlarda orj yok; tablo programın
  // tablosudur, normalize satırları program satırı sayar → fark 0, sonuç önceki hesapla birebir); fatura verisi yoksa tablo doluysa 'kendi', boşsa 'program'.
  const MZ_SUT = ['c', 'd', 'e', 'da', 'ea'];
  const mizanDolu = (m) => !!m && !blank(m.kod) && MZ_SUT.some((k) => !blank(m[k]));
  const mizanKip = (S) => {
    const u = S && S.ui && S.ui.mizanKip;
    if (u === 'program' || u === 'kendi') return u;
    const mz = (S && S.mizan) || [];
    if (S && S.fatura) return 'program';
    return mz.some((m) => m && (m.orj || mizanDolu(m))) ? 'kendi' : 'program';
  };
  const mizanElleVar = (S) => mizanKip(S) === 'program' && !!(S && S.fatura);    // hücre işareti / geri düğmesi anlamlı mı
  const mizanHucre = (m, k) => (blank(m[k]) && m.orj ? N(m.orj[k]) : N(m[k]));      // hücrenin geçerli değeri (boş = program değeri)
  const mizanKodDegisti = (m) => !!m.orj && !blank(m.kod) && String(m.kod) !== String(blank(m.orj.kod) ? '' : m.orj.kod);
  const mizanHucreDegisti = (m, k) => (m.orj ? (k === 'kod' ? mizanKodDegisti(m) : (k === 'ad' ? false : !blank(m[k]) && N(m[k]) !== N(m.orj[k])))
    : (k === 'kod' || k === 'ad' ? false : !blank(m.kod) && !blank(m[k])));
  const mizanSatirDegisti = (m, sutunlar) => {
    if (!m) return false;
    const s = sutunlar || MZ_SUT;
    if (!m.orj) return !blank(m.kod) && s.some((k) => !blank(m[k]));
    return mizanKodDegisti(m) || s.some((k) => mizanHucreDegisti(m, k));
  };
  // ------------------------------------------------------------------ aylık enflasyon (kayan 12 ay)
  // Yıl sonu oranları aylık bileşik artışa çevrilir: (1 + yıllık oran)^(1/12). Bir takvim ayının artışı (geçen yılın aynı ayına göre), aradaki
  // 12 ayın düştüğü takvim yıllarının oranlarıyla bulunur: ayKat(yıl, ay) = (1 + oran(yıl − 1))^((12 − ay) / 12) × (1 + oran(yıl))^(ay / 12).
  // Oranlar Varsayımlar'daki MEVCUT kutulardan (yeni kutu yok): bütçe yılı Y'den önceki yıllar = "(ÜFE + TÜFE) / 2 – MEB artış sınırı dayanağı"
  // (P.tefeTufe; boşsa Y oranı), Y = "Yıllık enflasyon tahmini – Y" (P.enflasyon), Y + 1 ve sonrası = "Yıllık enflasyon tahmini – Y+1"
  // (P.enflasyon2; boşsa Y oranı – bugünkü kural). Kira ve işletme giderleri bu tek işlevi kullanır (P.giderYontem === 'endeks').
  const yilOran = (P, Y, yil) => {
    if (yil >= Y + 1) return blank(P.enflasyon2) ? N(P.enflasyon) : N(P.enflasyon2);
    if (yil === Y) return N(P.enflasyon);
    return blank(P.tefeTufe) ? N(P.enflasyon) : N(P.tefeTufe);
  };
  const ayKat = (P, Y, yil, ay) => Math.pow(1 + yilOran(P, Y, yil - 1), (12 - ay) / 12) * Math.pow(1 + yilOran(P, Y, yil), ay / 12);
  // dönem ayı i (0 = Eylül … 11 = Ağustos), dönem bas yılının Eylül'ünde başlar → takvim yılı ve ayı
  const donemAyi = (bas, i) => (i < 4 ? [bas, 9 + i] : [bas + 1, i - 3]);
  // mizanDuzeltme(S, kod): fatura verili hesap kodunun (alt hesaplar dahil) mizandan gelen katkısı.
  //   'kendi' → kodun dolu satırı varsa {yerine: true, c, d, e} mizan toplamı (faturanın yerine), yoksa null (faturadan);
  //   'program' → değişen satır varsa {c, d, e} fark: hücre farkları + elle satırlar (ilave), yoksa null.
  const mizanDuzeltme = (S, kod) => {
    const es = (k) => !blank(k) && String(k).indexOf(kod) === 0, SUT = ['c', 'd', 'e'];
    const efKod = (m) => (blank(m.kod) && m.orj ? m.orj.kod : m.kod);
    const d = { c: 0, d: 0, e: 0 }; let var_ = false;
    if (mizanKip(S) === 'kendi') {
      (S.mizan || []).forEach((m) => {
        if (!m || !es(efKod(m)) || !(m.orj || SUT.some((k) => !blank(m[k])))) return;
        var_ = true; SUT.forEach((k) => { d[k] += mizanHucre(m, k); });
      });
      return var_ ? Object.assign(d, { yerine: true }) : null;
    }
    const ilgili = (S.mizan || []).filter((m) => m && (es(efKod(m)) || (m.orj && es(m.orj.kod))));
    ilgili.forEach((m) => {
      const o = m.orj, a = es(blank(m.kod) && o ? o.kod : m.kod), b = !!(o && es(o.kod));
      if (!mizanSatirDegisti(m, SUT)) return;
      var_ = true;
      SUT.forEach((k) => { d[k] += (a ? mizanHucre(m, k) : 0) - (b ? N(o[k]) : 0); });
    });
    return var_ ? d : null;
  };

  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  // Takviye ders yalnız ortaokulun son sınıfında. Sınıf adla değil
  // kademe yapısından bulunur: Ortaokul kademesindeki son satır. Yalnız tek paket kipinde (fiyatKurali 'paket') uygulanır; Excel başvurusu
  // ('kademe') eski kuralla kalır.
  function takviyeSinifi(ogr) { let s = -1; (ogr || []).forEach((r, i) => { if (r && r.kademe === KADEME[2]) s = i; }); return s; }

  // Sınıfın indirim oranları tek yerden okunur: motor, indirim dökümü, tavan kontrolü ve bütün listeler bu işlevi kullanır.
  const IND_TEK = ['sadakat', 'kardesIndirim', 'personelIndirim', 'idariIndirim', 'finansalOran'];
  function indirimOran(S, i) {
    const P = S.params, o = { donem: P.donem.map((d) => N(d.indirim)) };
    IND_TEK.forEach((k) => { o[k] = N(P[k]); });
    // Sınıfa özel oran (S.ucret.indSinif, Fiyatlar'daki kutu; kapalıyken okunmaz): dolu kutu Varsayımlar oranının yerine geçer, boş kutu Varsayımlar
    // oranını kullanır, 0 = bu sınıfta indirim yok
    const oz = S.ucret && S.ucret.indSinif, x = oz && N(oz.acik) === 1 && Array.isArray(oz.oran) ? oz.oran[i] : null;
    if (x) {
      o.donem = o.donem.map((v, d) => (blank(x['d' + d]) ? v : N(x['d' + d])));
      IND_TEK.forEach((k) => { if (!blank(x[k])) o[k] = N(x[k]); });
    }
    return o;
  }

  // Burs kuralı (params.bursKurali 'toplam', boş / 'kalsin' = önceki hesap): burs oranı LİSTE fiyatı üzerinden toplam
  // indirimdir; burslu öğrencide erken kayıt (dönem) ve sadakat indirimi ayrıca uygulanmaz, ikisinden büyük olan uygulanır. Kardeş kalan tutara, personel
  // çocuğu indirimi önceki gibi sınıfın erken kayıt + sadakat sonrası ortalamasına uygulanır. Burslular sınıf başına SAYIYLA girildiği için sınıfın
  // yenileyen + yeni dönem dağılımıyla orantılı varsayılır; “büyük olan” her dönem ve yenileyen / yeni için ayrı seçilir.
  // Dönen { e: eğitim, t: erken kaydın uygulanmadığı etüt }: liste payı olarak A burssuz kalan, dYen/dYeni/sad/burs/kr/pe/id indirimler, pay kalan
  function bursHesap(P, r, Rr, IO) {
    const don = IO.donem;
    const bu = Rr > 0 ? Math.min(1, N(r.burslu) / Rr) : 0, bo = N(r.bursOran);
    if (P.bursKurali !== 'toplam' || !(bu > 0 && bo > 0)) return null;
    const sd = IO.sadakat, kat = (erken) => {
      const x = { A: 0, dYen: 0, dYeni: 0, sad: 0, burs: 0 };
      for (let j = 0; j < 5; j++) [[N(r.yen[j]) / Rr, sd, 'dYen'], [N(r.yeni[j]) / Rr, 0, 'dYeni']].forEach(([n, s, k]) => {
        const d = erken ? don[j] : 0, f = (1 - d) * (1 - s), w = 1 - bo <= f ? bu : 0;      // w: bursun uygulandığı pay
        x.A += n * f; x[k] += n * (1 - w) * d; x.sad += n * (1 - w) * (1 - d) * s; x.burs += n * w * bo;
      });
      const kalan = 1 - x.dYen - x.dYeni - x.sad - x.burs;
      x.kr = kalan * N(r.kardes) * IO.kardesIndirim / Rr; x.pe = x.A * N(r.personelCocuk) * IO.personelIndirim / Rr; x.id = x.A * N(r.idariCocuk) * IO.idariIndirim / Rr;
      x.pay = kalan - x.kr - x.pe - x.id;
      const top = x.kr + x.pe + x.id;
      if (P.indirimKurali === 'sinirla' && top > kalan) { const o = top > 0 ? kalan / top : 0; x.kr *= o; x.pe *= o; x.id *= o; }      // sınırlanınca paylar oranlanır
      return x;
    };
    return { e: kat(true), t: kat(false) };
  }

  // Bütçe yılında geliriyle orantılı giderler (V.1.2): tahsil edilemeyen alacak, POS komisyonu, yıl içi ayrılış. Fiyat maliyetten hesaplanınca bu
  // giderler fiyatı, fiyat da bu giderleri değiştirir: önceki adımın tutarı maliyete konup sonuç oturana dek yeniden hesaplanır. Alanlar boşken tek adım.
  function compute(S) {
    let R = hesap(S, 0);
    for (let i = 0, est = 0; i < 25 && Math.abs(R.ek.toplam - est) > 0.4; i++) { est = R.ek.toplam; R = hesap(S, est); }
    return R;
  }
  // Satış KDV'sinin / faturanın aylara payı: Aylık Dağılım'da 391 satırı varsa onun payları, yoksa Eylül–Haziran eşit
  function faturaPay(S) {
    const dg = S.dagilim || [], i = dg.findIndex((x) => x && !blank(x.kod) && String(x.kod).trim() === '391'), r = i >= 0 ? dg[i] : null;
    const t = r ? (r.a || []).slice(0, 12).reduce((s, v) => s + N(v), 0) : 0;
    return [...Array(12).keys()].map((m) => ((r && t > 0) ? N(r.a[m]) / t : (m <= 9 ? 0.1 : 0)));
  }
  // Ad karşılaştırması için tek yardımcı: küçük harf, Türkçe harfler sade karşılığına (I, ı, İ, i → i; ç → c; ğ → g; ö → o; ş → s; ü → u)
  const sadeAd = (ad) => String(ad || '').toLocaleLowerCase('tr-TR').replace(/ı/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  // Atölye / kulüp dersi adından; “atölye / kulüp öğretmeni” görevi işaretinden (Norm Kadro’daki “Atölye / kulüp” kutusu; atolye 1 / 0, alan yoksa adından) tanınır
  const atolyeMi = (ad) => /kulu[pb]|atolye/.test(sadeAd(ad));
  // Görev adında “Klüp”, “Atelye” yazımları da tanınır; “Kulübe …” kulüp değildir. Ders adı kuralı (atolyeMi) ayrıdır: kayıtlı çalışmanın ders saatleri değişmez
  const atolyeGorevAdi = (ad) => /k(?:ul|l)u(?:p|b(?!e|$))|at[oe]lye/.test(sadeAd(ad).trim());
  const atolyeGorevi = (g) => !!g && !blank(g.ad) && (g.atolye === 1 || (g.atolye !== 0 && atolyeGorevAdi(g.ad)));
  // Net girilen kira (V.1.2): brüt = net ÷ (1 − stopaj). Yalnız satırı kullanıcı “net” işaretlediyse (kiraTip 'net') ve tutar elle yazıldıysa çevrilir;
  // işaretsiz satır yazıldığı gibi kalır. Ad (kiraAdi) hesaba girmez, yalnız “bina kirası stopajlıdır” notunu çıkarır.
  const kiraAdi = (ad) => {      // yalnız taşınmaz kirası: ad bina / okul / işyeri … içerir ya da “kira”dan başka anlamlı kelime yoktur
    const a = sadeAd(ad);
    if (!/kira(?!z)/.test(a) || /kirasiz|gelir|\boto\b|arac|araba|tasit|servis|otobus|minibus|makin|cihaz|ekipman|fotokopi|yazici|printer|bilgisayar|laptop|tablet|projeksiyon|yazilim|lisans|sunucu|server|jenerator|hali ?saha|forklift|kamera|klima|kostum|kiyafet|masa|sandalye|sahne|ses sistem|konteyner|cadir|organizasyon|etkinlik|depozito/.test(a)) return false;
    return /\bbina|okul|\bis ?yeri|kampus|\barsa(?:nin|si)?\b|lojman|\bdepo/.test(a) || a.split(/[^a-z]+/).every((k) => !k || /^(kira(si|lar|lari|lama|lik)?|gider(i|leri)?|bedel(i|leri)?|odeme(si|leri)?|tutar(i)?|aylik|yillik|net|brut|stopaj(li)?)$/.test(k));
  };
  const kiraNetMi = (x) => x.kiraTip === 'net';
  const kiraStopaj = (P) => (blank(P.kiraStopaj) ? 0.2 : Math.min(0.9, Math.max(0, N(P.kiraStopaj))));
  function hesap(S, ekTahmin) {
    const P = S.params, R = {};
    const butceYili = N(S.meta.butceYili);
    // ------------------------------------------------------------------ türetilmiş parametreler
    const asgOcak0 = N(P.asgOcak0), asgOcak1 = N(P.asgOcak1), asgOcak2 = N(P.asgOcak2);
    const asgArtis1 = asgOcak0 === 0 ? 0 : asgOcak1 / asgOcak0 - 1;
    const asgArtis = asgOcak1 === 0 ? 0 : asgOcak2 / asgOcak1 - 1;
    const sinifAd = P.sinif.map((s) => s.ad);
    const artisOran1 = P.sinif.map((s) => asgArtis1 + N(s.ekPuan));
    // İkinci zam (bir sonraki net)
    // Kural ZAM AYINA bağlı: 20 aylık
    // bordro penceresinde (Ocak BY … Ağustos BY+1) ikinci zam ayı (zi + 12 ≤ 20, yani Ocak–Ağustos) varsa iki artış, yoksa (Eylül–Aralık) tek.
    // params.artisKurali === 'zamAyi' iken (kayıtlı ve yeni çalışma: app_core normalize). Parametresiz dondurulmuş başvuru (sc_*.json) eski
    // kuralla (yalnız ilk sınıf tek artış) birebir kalır.
    const zamKurali = P.artisKurali === 'zamAyi';
    const ayNo = (a) => { const z = AYLAR.indexOf(a) + 1; return z <= 0 ? 9 : z; };
    const sinifIkinci = P.sinif.map((s, i) => (zamKurali ? ayNo(s.zamAyi) + 12 <= 20 : i !== 0));
    const artisOran = P.sinif.map((s, i) => (sinifIkinci[i] ? asgArtis + N(s.ekPuan) : null));
    const artisOranGoster = artisOran.map((x) => (x === null ? '— (tek zam)' : x));
    const sgkGenel = N(P.sgkIsci), damga = N(P.damga);
    // Emekli çalışan (sosyal güvenlik destek primi): işçi payı %7,5, işveren payı %24,75 (işsizlik primi yok).
    // Eski kayıtlarda parametre yoksa bu varsayılanlar kullanılır.
    const sgkEmekli = (P.sgkIsciEmekli === undefined || P.sgkIsciEmekli === null || P.sgkIsciEmekli === '') ? 0.075 : N(P.sgkIsciEmekli);
    const sgkIsverenEmekli = (P.sgkIsverenEmekli === undefined || P.sgkIsverenEmekli === null || P.sgkIsverenEmekli === '') ? 0.2475 : N(P.sgkIsverenEmekli);
    const sgk = sgkGenel;
    const kitapPay = P.kitapPay.map(N);
    const kdvKitapDen = kitapPay[0] + kitapPay[1] / 1.1 + kitapPay[2] / 1.2;
    const kdvKitap = kdvKitapDen === 0 ? 0.1 : sum(kitapPay) / kdvKitapDen - 1;
    const kdv = N(P.kdv), kdvTak = N(P.kdvTakviye), kdvYem = N(P.kdvYemek);
    // gelir vergisi
    const gvR = P.gvOran.map(N), lim1 = P.gvLimit1.map(N);
    // Sonraki yılın vergi dilimi sınırları: sınır × (1 + bütçe yılının
    // enflasyonu), aşağı doğru iki anlamlı basamağa (küsurat atılır: 242.877 → 240.000; 6.774.990 → 6.700.000). Kural P.dilimKurali === 'enflasyon'
    // iken (yeni çalışma; kayıtlı çalışmada kullanıcı düğmeyle seçer – app_core dilimHtml); yoksa sınır asgari ücret oranıyla büyür.
    const ikiBasamak = (x) => { if (!(x > 0)) return 0; const b = Math.pow(10, Math.max(0, Math.floor(Math.log10(x)) - 1)); return Math.floor(x / b + 1e-9) * b; };
    const lim2 = P.dilimKurali === 'enflasyon' ? lim1.map((c) => ikiBasamak(c * (1 + N(P.enflasyon))))
      : lim1.map((c) => (asgOcak1 === 0 ? 0 : mround(c * asgOcak2 / asgOcak1, 1000)));
    const sabit = (lim) => { const s = [0]; for (let i = 1; i < 5; i++) s.push(s[i - 1] - (gvR[i] - gvR[i - 1]) * lim[i - 1]); return s; };
    const gvS = [sabit(lim1), sabit(lim2)];
    const tax = (x, yil) => { const s = gvS[yil - 1]; let m = -Infinity; for (let i = 0; i < 5; i++) { const v = gvR[i] * x + s[i]; if (v > m) m = v; } return m; };
    const taxMaxDiv = (fnum, fden) => { let m = -Infinity; for (let i = 0; i < 5; i++) { const v = fnum(i) / fden(i); if (v > m) m = v; } return m; };
    // takvim (20 ay)
    const tk = [];
    let Hprev = 0;
    for (let a = 1; a <= 20; a++) {
      const yil = a <= 12 ? 1 : 2;
      const asgNet = yil === 1 ? asgOcak1 : asgOcak2;
      const asgBrut = asgNet / (1 - sgk);
      const tavan = asgBrut * N(P.sgkTavanKat);
      const inc = asgBrut * (1 - sgk);
      const H = (a === 1 || a === 13) ? inc : Hprev + inc;
      Hprev = H;
      const gvIst = tax(H, yil) - tax(H - inc, yil);
      tk.push({ a, yil, asgNet, asgBrut, tavan, H, gvIst, dvIst: asgBrut * damga, ek: N(P.ekKats[a - 1]), ucretli: N(P.ucretli[a - 1]) });
    }
    // Asgari ücretli bir çalışanın bütçe dönemindeki (Eylül–Ağustos) yıllık işveren maliyeti: 12 ayın asgari brütü × (1 + SGK işveren payı).
    // Kişi bazlı norm görevlerinin birim maliyet tabanı ve uyarı eşiği. Eğitim biriminin norm kadro çalışmasında maliyet yoktur (0).
    const asgYillik = S.ui && S.ui.normCalisma ? 0 : sum(tk.slice(8, 20).map((c) => c.asgBrut * (1 + N(P.sgkIsveren))));
    const ekMevcut = N(P.ekUcret);
    // Ek ders / takviye saat ücreti takvimi (P.ekTakvim === 'enflasyon' – bütün çalışmalar açılışta bu kurala
    // geçer, dondurulmuş Excel başvurusu (sc_*.json) eski kuralla kalır). Girilen mevcut ücret bütçe yılından önceki ARALIK ayının ücretidir.
    // Ücret 6 ayda bir, takvim ayına bağlı artar (personel sınıfının zam ayına bağlı değildir): bütçe yılının Ocak'ında × (1 + yıllık enflasyon
    // tahmini / 2), sonraki her Temmuz ve Ocak'ta × (1 + sonraki yıl tahmini / 2); her basamak tam TL'ye yuvarlanır (ilan edilen ücret tek
    // rakamdır). Örnek: 186 TL, %29,5 / %40 → Oca 213, Tem 256, Oca 307, Tem 368, Oca 442. Kişiye özel ek ders ücreti de aynı takvimle artar.
    // Bordronun 1. ayı bütçe yılının Ocak'ıdır: 1–6 → Ocak basamağı, 7–12 → Temmuz, 13–18 → sonraki Ocak, 19–20 → sonraki Temmuz.
    const takvimli = P.ekTakvim === 'enflasyon';
    const enfA = N(P.enflasyon), enfB = blank(P.enflasyon2) ? N(P.enflasyon) : N(P.enflasyon2);
    const basamak = (u0) => { const s = [u0, xround(u0 * (1 + enfA / 2), 0)]; for (let k = 0; k < 4; k++) s.push(xround(s[s.length - 1] * (1 + enfB / 2), 0)); return s; };
    const ayBasamak = (a) => (a <= 6 ? 1 : (a <= 12 ? 2 : (a <= 18 ? 3 : 4)));
    const byOrt = (s) => (4 * s[2] + 6 * s[3] + 2 * s[4]) / 12;        // bütçe yılı (Eylül–Ağustos) ortalaması: Eyl–Ara, Oca–Haz, Tem–Ağu
    const ekS = basamak(ekMevcut);
    const ekYeni = takvimli ? byOrt(ekS) : (blank(P.ekUcretYeni) ? xround(ekMevcut * (1 + N(P.ekArtis)), 0) : N(P.ekUcretYeni));
    const ekSonraki = takvimli ? ekS[2] : (blank(P.ekUcretSonraki) ? xround(ekYeni * (1 + N(P.ekArtis)), 0) : N(P.ekUcretSonraki));
    const ekUcret = [ekMevcut, ekYeni, ekSonraki];
    // takviye ders saat ücreti (net): boşsa ek ders ücreti, artış boşsa ek ders artışı; ikisi de boşsa ek ders dönem ücretleri aynen
    const takBos = blank(P.takUcret) && blank(P.takArtis);
    const takMevcut = blank(P.takUcret) ? ekMevcut : N(P.takUcret);
    const takArtis = blank(P.takArtis) ? N(P.ekArtis) : N(P.takArtis);
    const takS = takBos ? ekS : basamak(takMevcut);
    const takYeni = takvimli ? byOrt(takS) : (takBos ? ekYeni : xround(takMevcut * (1 + takArtis), 0));
    const takSonraki = takvimli ? takS[2] : (takBos ? ekSonraki : xround(takYeni * (1 + takArtis), 0));
    const takUcret = [takMevcut, takYeni, takSonraki];
    // ucretTakvim: [Oca BY, Tem BY, Oca BY+1, Tem BY+1, Oca BY+2] (Aralık BY ücreti = 2. eleman; yıl devrinde yeni “mevcut” odur)
    const ucretTakvim = takvimli ? { ek: ekS.slice(1), tak: takS.slice(1) } : null;
    R.derived = { asgArtis1, asgArtis, artisOran1, artisOran, artisOranGoster, kdvKitap, gvS, lim2, tk, ekUcret, takUcret, takArtis, butceYili, ucretTakvim, asgYillik };

    // ------------------------------------------------------------------ öğrenci
    const og = S.ogr.map((r) => {
      const yenT = sum(r.yen.map(N)), yeniT = sum(r.yeni.map(N));
      const toplam = yenT + yeniT, sube = N(r.sube);
      return { J: yenT, K: N(r.mevcut) - yenT, Q: yeniT, R: toplam, T: sube > 0 ? toplam / sube : 0, sube };
    });
    const ogrToplam = sum(og.map((o) => o.R)), subeToplam = sum(og.map((o) => o.sube));
    const kademeAd = S.ogr.map((r) => r.kademe);
    const sumKademe = (key, k) => sum(og.map((o, i) => (kademeAd[i] === KADEME[k] ? o[key] : 0)));
    const dag = {
      'Öğrenci': KADEME.map((_, k) => (ogrToplam === 0 ? 0 : sumKademe('R', k) / ogrToplam)),
      'Şube': KADEME.map((_, k) => (subeToplam === 0 ? 0 : sumKademe('sube', k) / subeToplam)),
      'Anaokulu': [1, 0, 0], 'İlkokul': [0, 1, 0], 'Ortaokul': [0, 0, 1],
    };
    const DAG_LIST = ['Öğrenci', 'Şube', 'Anaokulu', 'İlkokul', 'Ortaokul'];
    R.og = og; R.ogrToplam = ogrToplam; R.subeToplam = subeToplam; R.dag = dag;
    // ---- Ortaokulda kız ve erkek ayrı şube (kapalıyken hiçbir hesap değişmez). Kız şube boşsa öğrenci
    // oranıyla bulunur (iki cinsiyet de varsa her birine en az bir şube). Şube kuralları ve senaryolar her cinsiyete ayrı uygulanır;
    // norm kadroda ortaokul erkek şubelerinin saati, çizelgede “Ortaokul erkek şube” okutanı yazılı dersler için o göreve gider.
    const cinsAyri = N(P.cinsiyetAyri) === 1;
    // Kız sayısı BOŞ olan sınıfta hesap seçenek kapalıymış gibidir; bilerek 0 = kız yok
    const cinsKademe = (j) => cinsAyri && kademeAd[j] === KADEME[2];
    const cinsSinif = (j) => cinsKademe(j) && !blank(S.ogr[j].kiz);
    const kizSubeHesap = (C, B, Bk, elle) => {
      if (C <= 0 || Bk <= 0) return 0;
      if (Bk >= B) return C;
      if (elle !== null) return Math.max(0, Math.min(C, Math.round(elle)));
      if (C < 2) return C;
      // boşsa: en kalabalık şubeyi en küçük tutan bölüşüm (eşitlikte öğrenci oranına en yakın olan)
      let en = 1, enMax = Infinity;
      for (let k = 1; k <= C - 1; k++) {
        const m = Math.max(Bk / k, (B - Bk) / (C - k));
        if (m < enMax - 1e-9 || (Math.abs(m - enMax) < 1e-9 && Math.abs(k - C * Bk / B) < Math.abs(en - C * Bk / B))) { en = k; enMax = m; }
      }
      return en;
    };
    const kizOgr = og.map((o, j) => (cinsSinif(j) ? Math.min(o.R, Math.max(0, N(S.ogr[j].kiz))) : 0));
    const kizSube = og.map((o, j) => (cinsSinif(j) ? kizSubeHesap(o.sube, o.R, kizOgr[j], blank(S.ogr[j].kizSube) ? null : N(S.ogr[j].kizSube)) : 0));
    R.cins = { aktif: cinsAyri, kizBos: og.map((o, j) => j).filter((j) => cinsKademe(j) && blank(S.ogr[j].kiz) && og[j].R > 0), satir: og.map((o, j) => {
      if (!cinsSinif(j)) return cinsKademe(j) ? { kizBos: true } : null;
      const Bk = kizOgr[j], Be = o.R - Bk, Ck = kizSube[j], Ce = o.sube - Ck;
      return { kiz: Bk, erkek: Be, kizSube: Ck, erkekSube: Ce, kizBasi: Ck > 0 ? Bk / Ck : 0, erkekBasi: Ce > 0 ? Be / Ce : 0,
               oneriKizSube: kizSubeHesap(o.sube, o.R, Bk, null), eksik: (Bk > 0 && Ck <= 0) || (Be > 0 && Ce <= 0) };
    }) };
    // Norm görev dağıtımı “Ortaokul erkek” / “Ortaokul erkek dışı” (D. Eğitimi “Öğrenciyi paylaştır”):
    // “Öğrenci” yönteminde sayılan öğrenci = 5.–8. sınıf erkek öğrenciler / geri kalan herkes (anasınıfı, ilkokul, ortaokul kız). Ayrım kapalıysa
    // ya da sınıfın kız sayısı boşsa o sınıfta erkek öğrenci 0 sayılır: hepsi “erkek dışı”ya. Görev adına bağlı değildir.
    const erkekOran = (j) => (cinsSinif(j) && og[j].R > 0 ? 1 - kizOgr[j] / og[j].R : 0);
    const kapsamOgr = (d, ogrV) => {
      if (d !== 'Ortaokul erkek' && d !== 'Ortaokul erkek dışı') return null;
      const kad = [0, 0, 0];
      ogrV.forEach((x, j) => { const k = KADEME.indexOf(kademeAd[j]); if (k >= 0) { const e = x * erkekOran(j); kad[k] += d === 'Ortaokul erkek' ? e : x - e; } });
      return kad;
    };
    { const t = kapsamOgr('Ortaokul erkek dışı', og.map((o) => o.R)), tt = sum(t);
      dag['Ortaokul erkek'] = [0, 0, 1]; dag['Ortaokul erkek dışı'] = tt > 0 ? t.map((x) => x / tt) : dag['Öğrenci']; }

    // ------------------------------------------------------------------ norm kadro (görev tablosu ve çizelge)
    // İngilizce (Native): S.norm.native = { okutan1, okutan2, okutan3, okutan3E, saat[9] }. Native saati İngilizce
    // dersinin (plan satırı 6) içinden ayrılır: İngilizce satırı = toplam − Native, Native satırı çizelgenin sonuna eklenir (alt toplam değişmez).
    // Alan yoksa (eski kayıt, dondurulmuş başvuru) çizelge ve hesap birebir eskisi gibidir.
    const NATR = (S.norm.native && Array.isArray(S.norm.native.saat)) ? S.norm.native : null;
    const gor = S.norm.gorevler, cz = NATR ? S.norm.cizelge.concat([NATR]) : S.norm.cizelge;
    const subeOg = S.ogr.map((_, i) => og[i].sube);
    const gorevIdx = {}; gor.forEach((g, i) => { if (!blank(g.ad) && gorevIdx[g.ad] === undefined) gorevIdx[g.ad] = i; });
    // ---- ders planları: seçilen plandan etkin haftalık program (Ders Planları sayfası)
    const NC = PLAN.courses.length, KENDI = PLAN.kendiAd, PL = S.norm.plan, O5 = PLAN.okul5;
    const plan = { eff: [], toplam: [], durum: [], sinirDisi: [], kalan: [], sinir: [], ad: [], taban: [], fark: [] };
    // Tek tablo: yeşil hücreye yazılan saat S.norm.plan.duz[sınıf][satır]; boşsa belgedeki saat.
    const SNR = PLAN.sinir || {}, sayi = (v) => v !== null && v !== undefined && v !== '' && isFinite(Number(v));
    const dersPlani = (j, sec, duz, ozel) => {
      const lib = PLAN.lib[String(j)], names = lib.planlar.map((x) => x[0]);
      let h, sd = 0, sn = SNR[String(j)] || [], ad = sec, degisti = false;
      const okul = (j === 5 && sec === KENDI);
      if (j < 5) {
        // Anasınıfı–4: girilen İngilizce / atölye saatine uyan plan (OÖ, Oyun ya da Türkçe kendiliğinden düşer); eski seçim başlangıçtır
        const k0 = Math.max(0, names.indexOf(sec)), taban = lib.planlar[k0][1], v = {};
        sn.forEach(([r, a, u]) => {
          const x = sayi(duz[r]) ? Number(duz[r]) : taban[r];
          if (x < a || x > u || x !== Math.round(x)) sd++;
          v[r] = Math.min(u, Math.max(a, Math.round(x)));     // plan seçimi aralık içindeki değerle; aralık dışı değer aşağıda uygulanır
        });
        const ing = v[6] !== undefined ? v[6] : taban[6], at = v[8] !== undefined ? v[8] : taban[8];
        const k = names.indexOf(j === 0 ? `İngilizce ${ing} saat` : `İngilizce ${ing} · Atölye ${at}`);
        h = lib.planlar[k >= 0 ? k : k0][1].slice(); ad = names[k >= 0 ? k : k0];
      } else if (okul) {
        h = O5.sabit.slice(); O5.rows.forEach((r, k) => { h[r] = N(Array.isArray(PL.okul) ? PL.okul[k] : O5.varsayilan[k]); });
        sn = O5.rows.map((r, k) => [r, O5.alt[k], O5.ust[k]]);
        sn.forEach(([r, a, u]) => { if (sayi(duz[r])) h[r] = Number(duz[r]); if (h[r] < a) sd++; if (h[r] > u) sd++; });
        h[16] = 0;
      } else {
        const k = names.indexOf(sec); h = k >= 0 ? lib.planlar[k][1].slice() : new Array(NC).fill(0);
        if (k >= 0) sn.forEach(([r, a, u]) => { if (sayi(duz[r]) && Number(duz[r]) !== h[r]) { h[r] = Number(duz[r]); degisti = true; if (h[r] < a || h[r] > u || h[r] !== Math.round(h[r])) sd++; } });
      }
      // Eğitim Birimi ortak saatlerinden farklı uygulama:
      // yeşil hücrede izinli aralığın dışı da hesaba girer (önceden Anasınıfı–4'te aralığa sınırlanıyordu); gri (belgedeki
      // sabit) saat S.norm.plan.ozel[sınıf][satır] ile değiştirilebilir. Boş = belgedeki saat. Her fark plan.fark'ta listelenir; hesap engellenmez.
      const fark = [];
      sn.forEach(([r, a, u]) => {
        if (!sayi(duz[r])) return;
        const x = Number(duz[r]);
        if (x < a || x > u || x !== Math.round(x)) { if (j < 5) h[r] = x; fark.push({ r, belge: a === u ? String(a) : `${a}–${u}`, deger: x, yesil: true }); }
      });
      const taban = h.slice();
      Object.keys(ozel).forEach((k) => {
        const r = Number(k);
        if (!(r >= 0 && r < NC) || sn.some((s) => s[0] === r) || !sayi(ozel[k])) return;
        const x = Number(ozel[k]);
        if (x !== h[r]) { fark.push({ r, belge: String(h[r]), deger: x, yesil: false }); h[r] = x; }
      });
      return { taban, fark, eff: h, sinirDisi: sd, sinir: sn, ad: ad + (degisti ? ' (değiştirildi)' : '') };
    };
    const duzOf = (j) => (Array.isArray(PL.duz) && PL.duz[j]) || {}, ozelOf = (j) => (Array.isArray(PL.ozel) && PL.ozel[j]) || {};
    for (let j = 0; j < 9; j++) { const x = dersPlani(j, PL.secim[j], duzOf(j), ozelOf(j)); ['taban', 'fark', 'eff', 'sinirDisi', 'sinir', 'ad'].forEach((k) => plan[k].push(x[k])); }
    R.plan = plan;
    // çizelge: ilk 17 satır plandan, kalan satırlar yedek (elle)
    const natS = [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => (NATR ? Math.max(0, Math.min(N(NATR.saat[j]), plan.eff[j][6])) : 0));
    plan.native = natS; plan.nativeFazla = [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => (NATR ? N(NATR.saat[j]) > plan.eff[j][6] : false));
    let czSaat = cz.map((c, i) => (c === NATR ? natS : (i < NC ? [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => plan.eff[j][i] - (i === 6 ? natS[j] : 0)) : c.saat.map(N))));
    const saatDurum = (top, sd, okul) => (sd > 0 ? '⚠ Sınır dışı ders var' : (Math.round(top * 1e6) / 1e6 !== 40 ? '⚠ Toplam ' + top + ' saat (40 olmalı)' : (okul ? '✔ Okul programı' : '✔ Uygun')));
    // Anasınıfı yaş grupları (4 – 5 – 6 yaş; S.norm.yas, Norm Kadro'daki kutu – kapalıyken okunmaz). Her yaşın saatleri Anasınıfı sütununun üstüne
    // yazılır (boş kutu Anasınıfı saatini kullanır), izin verilen aralık ve 40 saat her yaşta ayrı aranır. Yaş şubelerinden en az biri yazılıysa norm saati
    // Σ yaş saati × yaş şubesidir (boş yaş 0 şube); üçü de boşsa hesap Anasınıfı sütunu × Anasınıfı şubesiyle aynen sürer.
    const YS = S.norm.yas && N(S.norm.yas.acik) === 1 ? S.norm.yas : null, yasEtkin = !!YS && (YS.sube || []).some((x) => !blank(x));
    let yasTop = null;
    if (YS) {
      const ust = (a, b) => { const o = Object.assign({}, a); Object.keys(b || {}).forEach((k) => { if (sayi(b[k])) o[k] = b[k]; }); return o; };
      const yk = (k, a) => (Array.isArray(YS[k]) && YS[k][a]) || {};
      plan.yas = [0, 1, 2].map((a) => {
        const x = dersPlani(0, PL.secim[0], ust(duzOf(0), yk('duz', a)), ust(ozelOf(0), yk('ozel', a)));
        const nt = NATR ? (sayi((YS.native || [])[a]) ? Number(YS.native[a]) : N(NATR.saat[0])) : 0, nat = Math.max(0, Math.min(nt, x.eff[6])), yd = yk('yedek', a);
        x.saat = cz.map((c, i) => (c === NATR ? nat : (i < NC ? x.eff[i] - (i === 6 ? nat : 0) : (sayi(yd[i]) ? Number(yd[i]) : N(c.saat[0])))));
        x.native = nat; x.nativeFazla = NATR ? nt > x.eff[6] : false; x.sube = Math.max(0, N((YS.sube || [])[a]));
        x.toplam = sum(x.saat); x.durum = saatDurum(x.toplam, x.sinirDisi, false);
        return x;
      });
      plan.yasEtkin = yasEtkin; plan.yasSube = sum(plan.yas.map((x) => x.sube));
      if (yasEtkin) {
        yasTop = cz.map((c, i) => sum(plan.yas.map((x) => x.saat[i] * x.sube)));
        // Anasınıfı satırında gösterilen saat: üç yaş aynıysa o saat, değilse şubelerle ağırlıklı ortalama (hesap yasTop'tandır)
        czSaat = czSaat.map((s, i) => { const v = plan.yas.map((x) => x.saat[i]), y = s.slice(); y[0] = v[0] === v[1] && v[1] === v[2] ? v[0] : (plan.yasSube > 0 ? yasTop[i] / plan.yasSube : v[0]); return y; });
        if (NATR) plan.native = czSaat[czSaat.length - 1];
      }
    }
    const czRows = czSaat.map((saat, i) => { let top = yasEtkin ? yasTop[i] : saat[0] * subeOg[0]; for (let j = 1; j < 9; j++) top += saat[j] * subeOg[j]; return { saat, M: top }; });
    const czToplamSaat = [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => sum(czSaat.map((s) => s[j])));
    // alt toplam (yedek satırlar dahil), kalan saat ve durum
    for (let j = 0; j < 9; j++) {
      const top = czToplamSaat[j], okul = (j === 5 && PL.secim[5] === KENDI), sd = plan.sinirDisi[j];
      plan.toplam.push(top); plan.kalan.push(okul ? 40 - top : '');
      plan.durum.push(saatDurum(top, sd, okul));
    }
    const yasSayilan = yasEtkin ? plan.yas.filter((x) => x.sube > 0) : [];
    if (yasEtkin) {      // Anasınıfının durumu şubesi olan yaşlardan
      const x = yasSayilan.find((y) => y.durum.charAt(0) === '⚠') || yasSayilan[0] || plan.yas[0];
      plan.toplam[0] = x.toplam; plan.durum[0] = x.durum; plan.sinirDisi[0] = sum(yasSayilan.map((y) => y.sinirDisi));
    }
    const kirkDisi = (yasEtkin ? yasSayilan.map((x) => x.toplam).concat(czToplamSaat.slice(1)) : czToplamSaat).filter((t) => Math.round(t * 1e6) / 1e6 !== 40).length;
    // ortaokul erkek şube okutanı: ayrım açık ve çizelgede yazılıysa o görev; değilse dersin ortaokul okutanı (bugünkü hesap)
    const okutanE = (c) => (cinsAyri && !blank(c.okutan3E) ? c.okutan3E : c.okutan3);
    // okutan3'e giden şube sayısı: ayrımda kız şubeleri (erkek şubeleri okutanE'ye), yoksa bütün şubeler
    const kizPay = (j, subeV, kizV) => (cinsSinif(j) ? Math.min(subeV[j], kizV[j]) : subeV[j]);
    // Atölye ve kulüpler (V.1.2; alanlar boşken hesap birebir eskisi gibidir):
    //  çizelge satırında ek1 / ek2 / ek3 = 1 (Anaokulu / İlkokul / Ortaokul okutan kutusunda “Mevcut öğretmenler (ek ders)”) → adında atölye / kulüp geçen
    //  satırın o kademedeki saati norm kadroya girmez, mevcut öğretmenlere ek dersle ödenir (R.ekDers). P.atolyeOkutan 'ekders' önceki okul geneli seçimdir:
    //  bütün kutular ek ders sayılır (açılışta kutulara çevrilir – app_core);
    //  P.kulupGrup > 0 → atölye / kulüp saatinde (ikisi aynı şeydir) her şube gruplara bölünür, öğretmen saati grup sayısıyla çarpılır (iki seçenekte de). Grup sayısı =
    //  şube mevcudu ÷ grup büyüklüğü, en yakın tama (yarım yukarı), en az 1. Çizelgedeki ders saati (öğrencinin gördüğü saat) değişmez.
    const czTur = cz.map((c, i) => { if (c === NATR) return false; return atolyeMi(i < NC ? PLAN.courses[i] : c.ders); });
    const ekKutu = cz.map((c, i) => [1, 2, 3].map((k) => czTur[i] && (P.atolyeOkutan === 'ekders' || N(c['ek' + k]) === 1)));
    const atEk = ekKutu.some((x) => x.some((y) => y)), kulupG = N(P.kulupGrup);
    const grupSayisi = (j, subeV, ogrV) => (kulupG > 0 && subeV[j] > 0 ? Math.max(1, xround(ogrV[j] / subeV[j] / kulupG, 0)) : 1);
    const carpan = (i, j, subeV, ogrV) => (czTur[i] ? grupSayisi(j, subeV, ogrV) : 1);
    const kadNo = (j) => (j === 0 ? 0 : (j <= 4 ? 1 : 2)), atDisi = (i, k) => ekKutu[i][k], ogrOg = og.map((o) => o.R);
    const yasSaat = (i, subeV) => yasTop[i] * (og[0].sube > 0 ? subeV[0] / og[0].sube : 1);      // yaş şubeleri Anasınıfı şubesiyle aynı oranda değişir
    // ek dersle okutulan atölye / kulüp: kademe başına haftalık öğretmen saati (şube × grup dahil)
    const atolyeSaat = (subeV, ogrV) => {
      const k = [0, 0, 0];
      if (atEk) cz.forEach((c, i) => {
        for (let j = 0; j < 9; j++) if (atDisi(i, kadNo(j))) k[kadNo(j)] += (j === 0 && yasEtkin ? yasSaat(i, subeV) : czRows[i].saat[j] * subeV[j]) * carpan(i, j, subeV, ogrV);
      });
      return k;
    };
    const normSaat = (ad, atolyeleri, subeV, ogrV, kizV) => {
      if (blank(ad)) return [0, 0, 0];
      subeV = subeV || subeOg; ogrV = ogrV || ogrOg; kizV = kizV || kizSube;
      let q = 0, r = 0, s = 0;
      cz.forEach((c, i) => {
        const saat = czRows[i].saat, kt = (j) => carpan(i, j, subeV, ogrV), al = (k) => atDisi(i, k) === !!atolyeleri;
        if (c.okutan1 === ad && al(0)) q += (yasEtkin ? yasSaat(i, subeV) : saat[0] * subeV[0]) * kt(0);
        if (c.okutan2 === ad && al(1)) { for (let j = 1; j <= 4; j++) r += saat[j] * subeV[j] * kt(j); }
        if ((c.okutan3 === ad || okutanE(c) === ad) && al(2)) {
          for (let j = 5; j <= 8; j++) s += saat[j] * kt(j) * ((c.okutan3 === ad ? kizPay(j, subeV, kizV) : 0) + (okutanE(c) === ad ? subeV[j] - kizPay(j, subeV, kizV) : 0));
        }
      });
      return [q, r, s];
    };
    const personelList = S.personel;
    // Haftalık saat düzeni: girdiler Maaşa dahil ders saati – Ek ders saati – Nöbet – Takviye ders saati;
    // nöbet ek ders ücretiyle ödenir. Eski düzende tek “Branş ders saati” (ek ders dahil toplam) vardı; kayıtlı çalışma açılırken app_core
    // taşır (saatDuzeni = 'ayri'). Parametresiz dondurulmuş başvuru (sc_*.json) eski düzende birebir kalır.
    const ayri = P.saatDuzeni === 'ayri';
    const dersSaati = (p) => (ayri ? N(p.maasaDahil) + N(p.ekDers) : N(p.bransSaat));       // derse girilen saat (norm kadroya sayılır)
    // Nöbet (Haftalık): elle yazılan değer; boşsa programın nöbet çizelgesinden gelen öneri (p.belge.nobet – Okulist Analiz aktarımı)
    const nobetOneri = (p) => (ayri && blank(p.nobet) && p.belge && N(p.belge.nobet) > 0 ? N(p.belge.nobet) : null);
    const nobetS = (p) => (!ayri ? 0 : (!blank(p.nobet) ? N(p.nobet) : (nobetOneri(p) || 0)));
    // adı boş satır gidere girmez; norm kadroda da “mevcut” sayılmaz (ikisi aynı koşul; satırda ve Kontroller'de uyarı – app_core).
    // P.adsizKurali === 'sayilmaz' iken (bütün çalışmalar: app_core normalize); parametresiz dondurulmuş başvuru (sc_uc.json) eski sayımla kalır
    const mevcutSay = (p) => P.adsizKurali !== 'sayilmaz' || !blank(p.ad);
    // Yıl içinde başlayan / yarım zamanlı personel (V.1.2): başlangıç ayının bordro sırası (9 = Eylül … 20 = Ağustos; boş = bütün yıl), yılın çalışılan
    // payı ve kişi-yıl payı. Boşken 1 – önceki hesap birebir.
    const basNo = (p) => { const i = blank(p.basAy) ? -1 : AYLAR.indexOf(p.basAy) + 1; return i <= 0 ? 0 : (i >= 9 ? i : i + 12); };
    const payAy = (p) => { const b = basNo(p); return b ? (21 - b) / 12 : 1; };
    const calisma = (p) => (blank(p.calismaOran) ? 1 : Math.min(1, Math.max(0, N(p.calismaOran))));
    const payKisi = (p) => payAy(p) * calisma(p);
    const countGorev = (ad) => sum(personelList.filter((p) => mevcutSay(p) && p.gorev === ad).map(payKisi));
    const sumSaatGorev = (ad) => sum(personelList.filter((p) => mevcutSay(p) && p.gorev === ad).map((p) => dersSaati(p) * payAy(p)));
    const normRows = gor.map((g) => {
      const A = g.ad, row = { ad: A };
      const blankA = blank(A);
      const [Q, Rr, Ss] = normSaat(A); row.Q = Q; row.R = Rr; row.S = Ss; row.G = Q + Rr + Ss;
      row.atCikan = atEk ? sum(normSaat(A, true)) : 0;      // ek derse geçtiği için norm saatinden çıkan atölye / kulüp saati
      const olcut = N(g.olcut), y = g.yontem;
      let H = 0;
      if (!blankA) {
        if (y === 'Ders saati') H = olcut > 0 ? row.G / olcut : 0;
        else if (y === 'Şube') { const kp = KADEME.indexOf(g.dagitim) >= 0; H = olcut > 0 ? roundup((kp ? sumKademe('sube', KADEME.indexOf(g.dagitim)) : subeToplam) / olcut) : 0; }
        else if (y === 'Öğrenci') { const kp = KADEME.indexOf(g.dagitim) >= 0, kk = kapsamOgr(g.dagitim, og.map((o) => o.R)); H = olcut > 0 ? roundup((kk ? sum(kk) : (kp ? sumKademe('R', KADEME.indexOf(g.dagitim)) : ogrToplam)) / olcut) : 0; }
        else H = olcut;
      }
      row.H = H;
      row.I = blankA ? 0 : countGorev(A);
      row.J = blankA ? 0 : sumSaatGorev(A);
      row.K = blankA ? 0 : (y === 'Ders saati' ? (olcut > 0 ? (row.J - row.G) / olcut : 0) : row.I - row.H);
      const kr = xround(row.K, 2);
      row.L = blankA ? '' : (kr < 0 ? 'EKSİK' : kr > 0 ? 'FAZLA' : 'Uygun');
      row.M = y === 'Ders saati' ? Math.max(0, row.G - row.J) : 0;
      row.N = (!blankA && y !== 'Ders saati') ? Math.max(0, row.H - row.I) : 0;
      row.W = 0; row.X = ''; row.P = 0;
      const toplamQRS = row.Q + row.R + row.S;
      let pay;
      if (blankA) pay = [0, 0, 0];
      else if (y === 'Ders saati' && toplamQRS > 0) pay = [row.Q / toplamQRS, row.R / toplamQRS, row.S / toplamQRS];
      else pay = (dag[g.dagitim] || dag['Şube']).slice();
      row.pay = pay; row.T = pay[0]; row.U = pay[1]; row.V = pay[2];
      return row;
    });
    // ------------------------------------------------------------------ personel ve bordro
    const lsSinif = sinifAd;
    const bordro = [], pers = [], ekIz = [], ekBordro = P.ekDersKurali === 'bordro';
    const gorevBilgi = (ad) => (gorevIdx[ad] !== undefined ? gor[gorevIdx[ad]] : null);
    // Kirası kurumca ödenen çalışan: kira yılda bir, kişinin artış ayında artar
    // (artış; yıl = takvim yılı; mevcut yılın oranı MEB artış dayanağı
    // (ÜFE + TÜFE) / 2, P.tefeTufe); brüte dahil olup olmadığı kişi başı seçilir. Bordro ayı b = 1 bütçe yılının Ocak'ıdır: b ≤ 0 mevcut yıl,
    // 1–12 bütçe yılı (P.enflasyon), 13–20 sonraki yıl (P.enflasyon2; boşsa P.enflasyon). Her ayın oranı kendi yılının yıllık oranı ÷ 12; artış
    // ayında kira × (1 + önceki 12 ayın aylık oranları toplamı), tam TL'ye yuvarlanır; 12 ay sonra yeniden artar. Mevcut kira bütçe yılından
    // önceki Aralık'ın kirasıdır. Artış ayı boşsa kira artmaz (uyarı). Kira boşsa hesap birebir eskisi gibi.
    const kiraYilOran = (b) => (b <= 0 ? (blank(P.tefeTufe) ? N(P.enflasyon) : N(P.tefeTufe)) : (b <= 12 ? N(P.enflasyon) : (blank(P.enflasyon2) ? N(P.enflasyon) : N(P.enflasyon2))));
    const endeks = P.giderYontem === 'endeks', BY = N(S.meta.butceYili);
    // endeks yönteminde kira artışı = önceki 12 ayın aylık bileşik artışı (ortak ayKat işlevi); bordro ayı m = b − 1'in takvim karşılığı
    const kiraKat12 = (b) => { const m = b - 1, yil = BY + Math.floor((m - 1) / 12), ay = (((m - 1) % 12) + 12) % 12 + 1; return ayKat(P, BY, yil, ay) - 1; };
    const kiraTakvim = (k0, ay) => {
      const k = []; let cur = k0;
      for (let b = 1; b <= 20; b++) {
        if (ay > 0 && (b === ay || b === ay + 12)) { let o = 0; if (endeks) o = kiraKat12(b); else for (let m = b - 12; m < b; m++) o += kiraYilOran(m) / 12; cur = xround(cur * (1 + o), 0); }
        k.push(cur);
      }
      return k;
    };
    R.kiraYilOran = kiraYilOran;
    // Eğitim öğretim yılına hazırlık ödeneği (V.1.2): eğitim personeline yılda bir. Kurum BU YILIN tutarını aktif
    // sigortalının NETİ olarak girer; SGK ve damga kesilir, gelir vergisi yok. Emekliye aynı BRÜT ödenir. Bütçe yılı = × (1 + artış; boşsa enflasyon).
    const odArtis = blank(P.odenekArtis) ? Math.pow(1 + enfA, 4 / 12) * Math.pow(1 + enfB, 8 / 12) - 1 : N(P.odenekArtis);
    const odBrut = (net) => net / (1 - sgkGenel - damga);
    R.odenek = { artis: odArtis, artisOneri: Math.pow(1 + enfA, 4 / 12) * Math.pow(1 + enfB, 8 / 12) - 1, brut0: odBrut(N(P.odenekNet)), brut: odBrut(N(P.odenekNet)) * (1 + odArtis), kisi: 0, brutTop: 0, maliyet: 0, vergi: 0 };
    // Gelir vergisi istisnası resmî olarak açıklanan BRÜT tutarla sınırlıdır (P.odenekIstisna): aşan kısım (SGK payı
    // düşülerek) kişinin o aydaki dilimine göre vergilenir, brüt aynı neti verecek biçimde büyür. Boşsa bütünü istisna sayılır (önceki hesap).
    const odIst = blank(P.odenekIstisna) ? null : N(P.odenekIstisna) * (1 + odArtis);
    // Ders dışı görevler: tanım P.gorevDisi (id, ad, katsayi), haftalık saat yalnız kişi satırında p.gorevSaat[id] (tek giriş
    // yolu kişi bazında). Gider o kişinin bordrosuna girer (SGK tavanı, kişinin vergi dilimi); ücret tek ek ders saat ücretidir. Önceki deneme
    // dosyalarındaki toplu değerler (gorevDisi[].ogretmen / saat) hesaba girmez, ekranda bildirilir.
    const gorevDisi = P.gorevDisi || [], gdKat = (d) => (blank(d.katsayi) ? 1 : N(d.katsayi)), gdSaat = (p, d) => (blank(p.ad) || !p.gorevSaat ? 0 : Math.max(0, N(p.gorevSaat[d.id])));
    const gdKisi = gorevDisi.map(() => ({ kisi: 0, saat: 0, tutar: 0 }));
    personelList.forEach((p, pi) => {
      const emekli = p.emekli === 'Emekli';
      const sgk = emekli ? sgkEmekli : sgkGenel;          // bu kişinin SGK işçi payı (aşağıdaki bordro hesabının tamamında)
      const out = { active: !blank(p.ad) };
      const gb = gorevBilgi(p.gorev);
      out.grup = (!blank(p.gorev) && gb) ? (gb.grup || '') : '';
      out.hesap = out.grup === '' ? '' : (out.grup === 'Eğitim' ? '740.01' : (out.grup === 'İdari' ? '770.01' : '740.02'));
      // toplam haftalık saat (saat sınırları): ders + nöbet + takviye (nöbet dahil en çok 45; 40 ve ek ders sınırına da sayılır)
      out.O = out.active ? dersSaati(p) + nobetS(p) + N(p.takviyeSaat) : 0;
      out.nobetOneri = out.active ? nobetOneri(p) : null;
      // ödenen ek ders saati. Eski düzen: yalnız kadroluda branş saatinin maaşa dahil saati aşan kısmı. Yeni düzen: ek ders + nöbet (nöbet ek ders
      // tutarıyla ödenir), kadroluda ve ücretlide aynı kural.
      // Takviye saatleri ayrıca takviye ücretiyle ödenir.
      out.P = !out.active ? 0 : (ayri ? ((p.tur === 'Kadrolu' || p.tur === 'Ders Saat Ücretli') ? N(p.ekDers) + nobetS(p) : 0)
        : (p.tur === 'Kadrolu' ? Math.max(0, N(p.bransSaat) - N(p.maasaDahil)) : 0));
      const si = blank(p.sinif) ? -1 : lsSinif.indexOf(p.sinif);
      out.sinifIdx = si;
      out.zamAyi = !blank(p.zamAyiOverride) ? p.zamAyiOverride : (blank(p.sinif) || si < 0 ? '' : P.sinif[si].zamAyi);
      // Beyannameden eklenen kişi (p.belge): mevcut net boşsa beyannamedeki aylık brütten yaklaşık net (ilk bordro ayı
      // parametreleriyle: SGK işçi + işsizlik, gelir vergisi istisnası, damga istisnası). Eksik günlü ay 30 güne tamamlanır;
      // kısmi süreli çalışanda (belge.kismi: eksik gün nedeni 06 / 17) tamamlanmaz – ücret çalıştığı gün içindir, asgari ücret
      // istisnaları gün oranında uygulanır (ayda 10 gün çalışan kişi üç kat ücretli görünüyordu).
      // Beyanname gerçek neti verdiyse (belge.net: brüt − SGK işçi − kesilen GV − kesilen DV) öneri odur – brütten
      // tahmin yılın ilk ayının diliminde hesaplandığı için yüksek ücretlide %12'ye varan sapma veriyordu. Kısmi süreli çalışanda
      // istisnalar gün oranına bölünmez (gerçek beyanname: 10 günlük 21.000 matrahta GV ve DV sıfır).
      out.gorevBirim = sum(gorevDisi.map((d) => gdSaat(p, d) * gdKat(d))); out.gorevMal = 0;      // haftalık ders dışı görev, ek ders ücreti birimi
      out.netOneri = null;
      if (out.active && p.belge && N(p.belge.brut) > 0) {
        const gun = N(p.belge.gun), kismi = !!p.belge.kismi && gun > 0 && gun < 30, tamamla = !kismi && gun > 0 && gun < 30 ? 30 / gun : 1, c0 = tk[0];
        if (N(p.belge.net) > 0) out.netOneri = xround(N(p.belge.net) * tamamla, 0);
        else {
          const brut = N(p.belge.brut) * tamamla;
          const sk = sgk * Math.min(brut, c0.tavan), gv = Math.max(0, tax(brut - sk, c0.yil) - tax(0, c0.yil) - c0.gvIst);
          out.netOneri = xround(brut - sk - gv - Math.max(0, brut * damga - c0.dvIst), 0);
        }
      }
      out.kira0 = out.active ? Math.max(0, N(p.kira)) : 0;
      // beyanname neti kirayı yalnız kira bordrodan ödeniyorsa içerir: brüte dahil edilmeyen kişide
      // beyannameden gelen tutardan kira düşülmez, istenirse elle eklenir; boş seçimde de düşülmez. Brüte dahilde elle yazılan net de kira dahil sayılır,
      // hesapta kira düşülür; yazılan rakam S'de aynen kalır, ekranda yanında “kira sonrası” tutarı görünür (kiraNetYazi)
      if (out.netOneri && out.kira0 > 0 && p.kiraBrut === 'Brüte dahil') out.netOneri = Math.max(0, out.netOneri - out.kira0);
      out.kiraAyNo = out.kira0 > 0 && !blank(p.kiraAy) ? AYLAR.indexOf(p.kiraAy) + 1 : 0;
      out.kiraBrut = p.kiraBrut === 'Brüte dahil';
      out.kiraAy = out.kira0 > 0 ? kiraTakvim(out.kira0, out.kiraAyNo) : null;
      const kiraDus = out.kira0 > 0 && p.kiraBrut === 'Brüte dahil' && !blank(p.mevcutNet) && N(p.mevcutNet) > 0;
      const R_ = blank(p.mevcutNet) && out.netOneri ? out.netOneri : (kiraDus ? Math.max(0, N(p.mevcutNet) - out.kira0) : N(p.mevcutNet));
      out.kiraFazla = kiraDus && N(p.mevcutNet) - out.kira0 < 0;
      out.kiraNetYazi = kiraDus ? 'kira sonrası ' + Math.round(R_).toLocaleString('tr-TR') : '';
      let ikinciZam = zamKurali ? (lsSinif.length ? ayNo(out.zamAyi) : 9) + 12 <= 20 : si !== 0;     // kişiye özel zam ayı da aynı kurala uyar
      // kişiye özel zam sayısı: Tek zam / İki zam kuralın üstündedir;
      // boşsa kural aynen (kaydedilmiş çalışmalar ve sc_*.json başvurusu değişmez). Elle yazılan net maaşlar yine her şeyin üstünde.
      if (p.zamSayisiOverride === 'Tek zam') ikinciZam = false;
      else if (p.zamSayisiOverride === 'İki zam') ikinciZam = true;
      out.ikinciZam = ikinciZam;
      out.zamSayisiElle = p.zamSayisiOverride === 'Tek zam' || p.zamSayisiOverride === 'İki zam';
      // İki zam seçili ama ikinci zam ayı 20 aylık bordro penceresinin dışında (Eylül–Aralık): bütçeye etkisi yok, uyarıda not
      out.ikinciZamDisarida = p.zamSayisiOverride === 'İki zam' && (lsSinif.length ? ayNo(out.zamAyi) : 9) + 12 > 20;
      out.S = blank(p.yeniNetOverride) ? (R_ === 0 ? 0 : xround(R_ * (1 + (si >= 0 ? artisOran1[si] : asgArtis1)), 0)) : N(p.yeniNetOverride);
      out.T = blank(p.sonrakiNetOverride) ? (out.S === 0 ? 0 : (!ikinciZam ? out.S : xround(out.S * (1 + (si >= 0 ? asgArtis + N(P.sinif[si].ekPuan) : asgArtis)), 0))) : N(p.sonrakiNetOverride);
      out.R = R_;
      // Ders saat ücretli: saat ücreti kadrolu net maaş gibi
      // üç döneme ayrılır – girilen ücret mevcut; zam ayından sonra × (1 + sınıf oranı); 12 ay sonra bir kez daha (bordro penceresine ikinci zam
      // düşmüyorsa yok, kadroluda olduğu gibi). Tam TL'ye yuvarlanır. Gelişmiş sütunlardaki “Yeni / Bir sonraki net (elle)” ücretlide saat ücretidir.
      // R / S / T bu kişide saat ücretini tutar. Kural yalnız params.ucretliZam === 'zam' iken (kayıtlı ve yeni çalışma: app_core); Excel'in
      // hesapladığı dondurulmuş başvuru (sc_*.json) parametresizdir ve saat ücretini 20 ay sabit tutan eski hesapla birebir kalır.
      out.ucretliZam = p.tur === 'Ders Saat Ücretli' && P.ucretliZam === 'zam';
      if (out.ucretliZam) {
        const H0 = N(p.ucretliSaat);
        out.R = H0;
        out.S = blank(p.yeniNetOverride) ? (H0 === 0 ? 0 : xround(H0 * (1 + (si >= 0 ? artisOran1[si] : asgArtis1)), 0)) : N(p.yeniNetOverride);
        out.T = blank(p.sonrakiNetOverride) ? (out.S === 0 ? 0 : (!ikinciZam ? out.S : xround(out.S * (1 + (si >= 0 ? asgArtis + N(P.sinif[si].ekPuan) : asgArtis)), 0))) : N(p.sonrakiNetOverride);
      }
      const ozelS = takvimli && N(p.ozelEkDers) > 0 ? basamak(N(p.ozelEkDers)) : null;      // kişiye özel ücret de takvimle artar
      out.X =out.P === 0 ? 0 : out.P * (N(p.ozelEkDers) > 0 ? (ozelS ? byOrt(ozelS) : N(p.ozelEkDers)) : ekYeni) * N(P.ayHafta);
      out.kalem = out.active ? (gb ? (blank(gb.kalem) ? 0 : gb.kalem) : 'Eğitim') : '';
      const manual = N(p.pay[0]) + N(p.pay[1]) + N(p.pay[2]);
      let pay;
      if (!out.active) { pay = [0, 0, 0]; out.uygDagitim = ''; }
      else if (manual > 0) { pay = p.pay.map((x) => N(x) / manual); out.uygDagitim = 'Elle %'; }
      else if (!blank(p.dagitim)) { pay = (dag[p.dagitim] || [0, 0, 0]).slice(); out.uygDagitim = p.dagitim; }
      else { pay = (gb ? normRows[gorevIdx[p.gorev]].pay : [0, 0, 0]).slice(); out.uygDagitim = 'Görev varsayılanı'; }
      out.pay = pay;
      // ------------- bordro (20 ay)
      let zi = lsSinif.length ? AYLAR.indexOf(out.zamAyi) + 1 : 0; if (zi <= 0) zi = 9;
      const bas = basNo(p), oran = calisma(p);
      out.basB = bas; out.payKisi = payKisi(p); out.payAy = payAy(p); out.oran = oran;
      // çalışma oranı: yazılan net maaş tam çalışmanın karşılığıdır, orana göre ödenir (ek ders, nöbet, takviye ve diğer ek ödeme girildiği gibi).
      // Beyannamede kısmi çalışan kişinin beyannameden gelen neti zaten çalıştığı günündür: bir daha bölünmez
      const maasOran = p.tur !== 'Kadrolu' || (p.belge && p.belge.kismi && blank(p.mevcutNet)) ? 1 : oran;
      const odTutar = p.odenek === 'Yok' || !out.active || blank(p.tur) ? 0 : (blank(p.odenekTutar) ? N(P.odenekNet) : N(p.odenekTutar));
      const odVar = odTutar > 0 && (p.odenek === 'Var' || (out.grup === 'Eğitim' && p.tur === 'Kadrolu'));
      const odB = odVar ? odBrut(odTutar) * (blank(p.odenekOran) ? 1 : N(p.odenekOran)) * (1 + odArtis) : 0, odAy = [], odIs = [];
      for (let k = 0; k < 20; k++) { odAy.push(0); odIs.push(0); }
      if (odB > 0) (P.odenekTaksit === 'dort' ? [9, 10, 11, 12] : [9]).forEach((b, k, l) => { odAy[Math.max(b, bas || 9) - 1] += odB / l.length; odIs[Math.max(b, bas || 9) - 1] += N(odIst) / l.length; });      // sonradan başlayana başladığı ay
      out.odenek = { brut: odB, net: 0, isveren: 0, maliyet: 0, vergi: 0 };
      const iz = []; if (ekBordro) ekIz.push(iz);
      const rows = []; let Uprev = 0, Uprev0 = 0, UprevG = 0, Y = 0, Y0 = 0, AB = 0, takMal = 0, kiraTop = 0;
      const takSaat = N(p.takviyeSaat);
      for (let b = 1; b <= 20; b++) {
        const c = tk[b - 1];
        const AD = b < zi ? 1 : (b < zi + 12 ? 2 : 3);
        const mat = [out.R, out.S, out.T][AD - 1] * maasOran;
        const ekSaat = out.P;
        const ekU = takvimli ? (ozelS || ekS)[ayBasamak(b)] : (N(p.ozelEkDers) > 0 ? N(p.ozelEkDers) : ekUcret[AD - 1]);
        const takU = takvimli ? takS[ayBasamak(b)] : takUcret[AD - 1];
        let G = 0, takNet = 0;
        // sınıfa özel ek oran (P.maasEkSinif; Özet › Hızlı deneme’de yalnız seçili sınıflar) genel orana eklenir
        const maasEk = b >= 9 ? N(P.maasEk) + (si >= 0 && Array.isArray(P.maasEkSinif) ? N(P.maasEkSinif[si]) : 0) : 0;
        const calisir = !bas || b >= bas;
        const kiraB = out.kiraAy && calisir ? out.kiraAy[b - 1] : 0;
        if (!calisir) { /* henüz başlamadı: ay boş */ } else if (out.active && p.tur === 'Kadrolu') {
          G = (mat + (mat > 0 ? (ekSaat * ekU * N(P.ayHafta) + takSaat * takU * N(P.ayHafta) + N(p.digerEk)) * c.ek : 0));
          // eksi oran (Özet › Hızlı deneme): maaş asgari ücretin altına inmez (zaten altındaysa olduğu gibi kalır)
          G = maasEk < 0 ? Math.max(G * (1 + maasEk), Math.min(G, c.asgNet)) : G * (1 + maasEk);
          takNet = (mat > 0 ? takSaat * takU * N(P.ayHafta) * c.ek : 0) * (1 + maasEk);
        } else if (out.active && p.tur === 'Ders Saat Ücretli') {
          const saatU = out.ucretliZam ? mat : N(p.ucretliSaat);
          // yeni düzen: maaşa dahil saat × saat ücreti; ek ders + nöbet kadrolu gibi ek ders ücretiyle, ek ders ay katsayısıyla
          const ucretliDers = ayri ? N(p.maasaDahil) : N(p.bransSaat);
          G = ((saatU * ucretliDers * N(P.ayHafta) + takSaat * takU * N(P.ayHafta) + N(p.digerEk)) * c.ucretli + (ayri ? ekSaat * ekU * N(P.ayHafta) * c.ek : 0)) * (1 + maasEk);
          takNet = takSaat * takU * N(P.ayHafta) * c.ucretli * (1 + maasEk);
        }
        // ders dışı görev: ek ders gibi eğitim haftasında ödenir (ay katsayısı 0 olan ayda yok); net maaşı yazılmamış kadroluda ek ders gibi hesaplanmaz
        const Ggorevsiz = G;
        if (out.gorevBirim > 0 && calisir && ((p.tur === 'Kadrolu' && mat > 0) || p.tur === 'Ders Saat Ücretli')) G += out.gorevBirim * (takvimli ? ekS[ayBasamak(b)] : ekYeni) * N(P.ayHafta) * c.ek * (1 + maasEk);
        const kiraVar = kiraB > 0 && (p.tur === 'Kadrolu' || p.tur === 'Ders Saat Ücretli');
        const G0 = G;                                                     // kirasız ödenecek net (norm kadro birim maliyeti için)
        if (kiraVar && out.kiraBrut) G += kiraB;
        const H = c.yil;
        // ödenecek netten brüt (G → Rb); kümülatif vergi matrahı I'dan (aynı hesap kirasız iz için de kullanılır)
        const brutAy = (G, I) => {
          const J = tax(I, H), K = c.gvIst, L = c.dvIst, M = c.tavan;
          const Nn = G / (1 - sgk);
          const O = G === 0 ? 1 : ((tax(I + Nn * (1 - sgk), H) - J <= K && Nn * damga <= L && Nn <= M) ? 1 : 0);
          const Pp = taxMaxDiv((i) => G - K - L - J + gvR[i] * I + gvS[H - 1][i], (i) => 1 - sgk - damga - (1 - sgk) * gvR[i]);
          const Qq = taxMaxDiv((i) => G + sgk * M - K - L - J + gvR[i] * (I - sgk * M) + gvS[H - 1][i], (i) => 1 - damga - gvR[i]);
          let AC = 0;
          if (G !== 0) { const g1 = (G - L) / (1 - sgk - damga); AC = (tax(I + g1 * (1 - sgk), H) - J <= K && g1 <= M && g1 * damga >= L) ? g1 : 0; }
          let AE = 0;
          if (G !== 0) {
            const b1 = taxMaxDiv((i) => G - K - J + gvR[i] * I + gvS[H - 1][i], (i) => 1 - sgk - (1 - sgk) * gvR[i]);
            AE = (b1 * damga <= L && b1 <= M && tax(I + b1 * (1 - sgk), H) - J - K >= 0) ? b1 : 0;
          }
          const Rb = G === 0 ? 0 : (O === 1 ? Nn : (AC > 0 ? AC : (AE > 0 ? AE : (Pp <= M ? Pp : Qq))));
          const S_ = sgk * Math.min(Rb, M), T_ = Rb - S_, U = I + T_;
          const V = Math.max(0, tax(U, H) - J - K), W = Math.max(0, Rb * damga - L), X = Rb - S_ - V - W, Yf = X - G;
          const Z = (emekli ? sgkIsverenEmekli : (p.tur === 'Ders Saat Ücretli' ? N(P.sgkIsverenUcretli) : N(P.sgkIsveren))) * Math.min(Rb, M);
          return { Nn, O, Pp, Qq, Rb, S_, U, V, W, X, Yf, Z };
        };
        const I = (b === 1 || b === 13) ? 0 : Uprev;
        const { Nn, O, Pp, Qq, Rb, S_, U, V, W, X, Yf, Z } = brutAy(G, I);
        if (ekBordro && b >= 9) iz.push({ b, brutAy, G, I, U, mal: Rb + Z, pay: calisir && out.active && ((p.tur === 'Kadrolu' && mat > 0) || p.tur === 'Ders Saat Ücretli') ? oran : 0,
          net: (takvimli ? ekS[ayBasamak(b)] : ekYeni) * N(P.ayHafta) * c.ek * (1 + maasEk) });
        // görevin maliyeti = kişinin görevli ve görevsiz bordrosu arasındaki fark (görevsiz bordronun vergi matrahı ayrı birikir)
        let gorevFark = 0;
        if (out.gorevBirim > 0) {
          const k = brutAy(Ggorevsiz + (kiraVar && out.kiraBrut ? kiraB : 0), (b === 1 || b === 13) ? 0 : UprevG);
          UprevG = k.U; if (b >= 9) { gorevFark = Rb + Z - k.Rb - k.Z; out.gorevMal += gorevFark; }
        }
        const kiraGider = b >= 9 && kiraVar && !out.kiraBrut ? kiraB : 0;
        let AA = b >= 9 ? Rb + Z + kiraGider : 0; const AB_ = b >= 9 ? Math.abs(Yf) : 0;
        // kirasız ve görevsiz iz: brüte dahil kirada ayrı bordro (vergi matrahı ayrı birikir); değilse yalnız kira tutarı düşülür
        let AA0 = AA;
        // görevin payı kirasız bordronun kendi matrahından düşülür; P.ekDersKurali 'bordro' değilse önceki hesap: kiralı bordrodaki görev farkı düşülür
        if (kiraVar && out.kiraBrut) {
          const I0 = (b === 1 || b === 13) ? 0 : Uprev0, k = brutAy(ekBordro && out.gorevBirim > 0 ? Ggorevsiz : G0, I0);
          Uprev0 = k.U; AA0 = b >= 9 ? k.Rb + k.Z - (ekBordro ? 0 : gorevFark) : 0;
        }
        else { Uprev0 = U; AA0 = AA - kiraGider - gorevFark; }
        if (b >= 9 && kiraVar) kiraTop += kiraB;          // çalışma türü boşsa kira gidere girmez, sütunda da görünmez
        // takviyeye düşen işveren maliyeti: ayın toplam maliyeti (brüte dahil olmayan kira hariç) × takviye neti ÷ ödenecek net
        const AF = (b < 9 || G === 0) ? 0 : (out.gorevBirim > 0 ? (Ggorevsiz > 0 ? (AA - kiraGider - gorevFark) * takNet / (G - (G0 - Ggorevsiz)) : 0) : (AA - kiraGider) * takNet / G);
        // hazırlık ödeneği ücretin yanında ayrı satır gibi: SGK matrahı ayın tavanına kadar, gelir vergisi matrahına yalnız
        // açıklanan tutarı aşan kısmı girer (kutu boşsa hiç girmez). Norm açığının birim
        // maliyetine de girer (açık kapatılınca o kişiye de ödenir)
        let od = odAy[b - 1], oS = 0, oW = 0, oZ = 0, oV = 0, oM = 0;
        if (od > 0) {
          const ist = odIs[b - 1], asan = odIst !== null && od > ist, J0 = tax(I, H), ekGv = (m) => Math.max(0, tax(U + m, H) - J0 - c.gvIst) - V;
          if (asan) {
            const kes = 1 - sgkGenel - damga, hedef = od * kes; let a = od, z = od * 4;
            for (let k = 0; k < 60; k++) { const o = (a + z) / 2; if (o * kes - ekGv((o - ist) * (1 - sgkGenel)) < hedef) a = o; else z = o; }
            out.odenek.brut += z - od; od = z;
          }
          const sm = Math.max(0, Math.min(od, c.tavan - Rb));
          oS = sgk * sm; oW = od * damga; oZ = (emekli ? sgkIsverenEmekli : (p.tur === 'Ders Saat Ücretli' ? N(P.sgkIsverenUcretli) : N(P.sgkIsveren))) * sm;
          AA += od + oZ; AA0 += od + oZ; if (asan) { oM = (od - ist) * (1 - oS / od); oV = ekGv(oM); out.odenek.vergi += oV; }
          out.odenek.net += od - oS - oW - oV; out.odenek.isveren += oZ; out.odenek.maliyet += od + oZ;
        }
        Uprev = U + oM; if (oM > 0) { Uprev0 += oM; UprevG += oM; } Y += AA; Y0 += AA0;      // görev kişiye özeldir: açık kadronun birim maliyetine girmez
         AB += AB_; takMal += AF;
        rows.push({ b, G, N: Nn, O, P: Pp, Q: Qq, R: Rb + od, S: S_ + oS, V: V + oV, W: W + oW, X: X + od - oS - oW - oV, Y: Yf, Z: Z + oZ, AA, AB: AB_, AD, I, AF, ekU, takU, ...(kiraVar ? { kira: kiraB } : {}), ...(od > 0 ? { odenek: od } : {}), ...(oV > 0 ? { odenekVergi: oV } : {}) });
      }
      out.Y = Y; out.AA = AB; out.Z = Y / 12; out.kiraBY = out.active ? kiraTop : 0;
      out.Ykirasiz = Y0;                                                  // kira kişiye özeldir: norm kadro açığının birim maliyetine girmez
      out.takMal = takMal;
      if (out.gorevBirim > 0) gorevDisi.forEach((d, i) => { const s = gdSaat(p, d); if (s > 0) { gdKisi[i].kisi++; gdKisi[i].saat += s; gdKisi[i].tutar += out.gorevMal * s * gdKat(d) / out.gorevBirim; } });
      else gorevDisi.forEach((d, i) => { const s = gdSaat(p, d); if (s > 0) { gdKisi[i].kisi++; gdKisi[i].saat += s; } });      // katsayısı 0 yazılmış görev
      if (odB > 0) { R.odenek.kisi++; R.odenek.brutTop += out.odenek.brut; R.odenek.vergi += out.odenek.vergi; R.odenek.maliyet += out.odenek.maliyet; }
      out.takPay = (!out.active || Y === 0) ? 0 : takMal / Y;
      bordro.push(rows);
      pers.push(out);
    });
    R.bordro = bordro;
    const personelGider = sum(pers.map((p) => p.Y));
    // uyarı metinleri
    // tutar yazımı: nokta binlik, virgül kuruş ayracı – 45.000 TL; kuruşlu tutar 28.075,50 TL
    const fixed = (x) => { const r = Math.round(x * 100) / 100; return r.toLocaleString('tr-TR', { minimumFractionDigits: r % 1 ? 2 : 0, maximumFractionDigits: 2 }); };
    pers.forEach((o, i) => {
      const p = personelList[i];
      if (!o.active) { o.uyari = ''; return; }
      let t = '';
      // Mevcut net = bugün ödenen maaş → bugün geçerli asgari ücretle karşılaştırılır (asgOcak0). Bütçe yılındaki
      // asgari ücrete uyum "Yeni net" (asgOcak1) ve "Bir sonraki zamla net" (asgOcak2) denetimlerindedir.
      // Ders saati ücretli personel ve kısmi süreli çalışan (beyannamede eksik gün nedeni 06 / 17) aylık
      // tam ücret almaz: asgari ücret denetimi yapılmaz.
      // 2 TL pay: net tam TL'ye yuvarlanır (28.075,50 → 36.521; açıklanan 36.521,10) ve kuruşsuz yazılabilir (28.075 → 36.520)
      const lim = asgOcak0, asgDenetim = p.tur !== 'Ders Saat Ücretli' && !(p.belge && p.belge.kismi);
      if (asgDenetim && N(o.R) > 0 && o.R < lim - 2) t += '⛔ Mevcut net maaş asgari ücretin altında (' + fixed(lim) + ' TL). ';
      if (asgDenetim && N(o.S) > 0 && o.S < asgOcak1 - 2) t += '⛔ ' + butceYili + ' net maaş ' + butceYili + ' Ocak asgari ücretinin altında (' + fixed(asgOcak1) + ' TL). ';
      // tek zamda (zam ayı Eylül–Aralık) sonraki yılın Ocak'ından itibaren yeni net ödenir: o da sonraki yılın asgari ücretiyle denetlenir
      if (asgDenetim && N(o.T) > 0 && o.T < asgOcak2 - 2) t += (o.ikinciZam === false && blank(p.sonrakiNetOverride)
        ? '⛔ ' + butceYili + ' net maaş ' + (butceYili + 1) + ' Ocak asgari ücretinin altında (' + fixed(asgOcak2) + ' TL; zam ayına göre bütçe döneminde ikinci zam yok). '
        : '⛔ ' + (butceYili + 1) + ' net maaş ' + (butceYili + 1) + ' Ocak asgari ücretinin altında (' + fixed(asgOcak2) + ' TL). ');
      // eksik veri: maliyeti sıfırlayan boş alan satırda söylenir
      if (blank(p.tur)) t += '⚠ Çalışma türü seçilmedi – maliyet hesaplanamadı. ';
      else if (p.tur === 'Ders Saat Ücretli') {
        if (!(N(p.ucretliSaat) > 0)) t += '⚠ Ders saati net ücreti girilmedi – maliyet hesaplanamadı. ';
        if (ayri ? !(N(p.maasaDahil) > 0) : !(N(p.bransSaat) > 0)) t += ayri ? '⚠ Maaşa dahil ders saati (derse girdiği saat) girilmedi – ders ücreti hesaplanamadı. ' : '⚠ Branş ders saati girilmedi – ders ücreti hesaplanamadı. ';
      } else if (p.tur === 'Kadrolu' && !(N(o.R) > 0)) t += '⚠ Mevcut net maaş girilmedi – maliyet hesaplanamadı. ';
      if (o.kiraFazla) t += '⚠ Brüte dahil kira, yazılan net maaştan büyük – kira sonrası net 0 alındı. ';
      if (o.kira0 > 0 && !o.kiraAyNo) t += '⚠ Kira artış ayı seçilmedi – kira bütçe döneminde artmaz. ';
      if (o.kira0 > 0 && blank(p.kiraBrut)) t += '⚠ Kira brüte dahil mi seçilmedi – ödenen kira aynen gider sayıldı. ';
      if (o.O > N(P.saatMax2)) t += '⚠ Toplam ders saati ' + N(P.saatMax2) + ' saati aşıyor. ';
      else if (o.O > N(P.saatMax1)) t += 'Toplam ders saati ' + N(P.saatMax1) + ' saati aşıyor (istisnai sınır). ';
      if (o.P > N(P.ekDersMax)) t += 'Ek ders saati ' + N(P.ekDersMax) + ' saatini aşıyor. ';
      // beyanname neti toplamdır (temel ücret + ek ders + yan haklar): mevcut net boşken öneri kullanılıyor ve ek ders / ek ödeme
      // de giriliyorsa ek ders iki kez sayılabilir – hesap değişmez, yalnız görünür uyarı
      o.ekDersCift = !!(o.active && blank(p.mevcutNet) && o.netOneri && (N(o.P) > 0 || N(p.digerEk) > 0 || o.gorevBirim > 0));
      if (o.ekDersCift) t += '⚠ Beyanname neti ek ders ve yan haklar dahil; ek dersi ayrıca girdiyseniz mevcut neti ek derssiz yazın. ';
      if (o.zamSayisiElle) t += 'Zam: ' + (o.zamAyi || '—') + ', ' + (o.ikinciZam ? 'iki zam' : 'tek zam') + ' (elle). ';
      if (o.ikinciZamDisarida) t += 'İkinci zam bütçe dönemine düşmez, maliyete etkisi yok. ';
      o.uyari = t; o.sev = t.indexOf('⛔') >= 0 ? 'hata' : (t.indexOf('⚠') >= 0 ? 'uyari' : (t ? 'bilgi' : ''));
    });
    R.pers = pers; R.personelGider = personelGider;
    R.personelToplam = { M: sum(personelList.map((p) => dersSaati(p))), MD: sum(personelList.map((p) => N(p.maasaDahil))), ED: sum(personelList.map((p) => N(p.ekDers))), NB: sum(personelList.map((p) => nobetS(p))), N: sum(personelList.map((p) => N(p.takviyeSaat))), O: sum(pers.map((p) => p.O)), P: sum(pers.map((p) => p.P)), X: sum(pers.map((p) => p.X)), Y: personelGider, Z: personelGider / 12, AA: sum(pers.map((p) => p.AA)), kisi: personelList.filter((p) => !blank(p.ad)).length, kira: sum(pers.map((o) => o.kiraBY || 0)) };

    // ---- norm ikinci geçiş: birim maliyet (kişi bazlı ortalama) ve açık maliyeti, toplamlar
    // ek ders birim maliyeti (işveren): net ek ders ücreti → brüt (SGK işçi, GV 2. dilim, damga) → + SGK işveren
    // Ek ders gideri: atölye / kulüp (mevcut öğretmenlerle) ve ders dışı görevler (V.1.2). Aylık tutar = haftalık
    // ücret birimi × o ayın ek ders saat ücreti × o ayın eğitim haftası (P.ayHafta × P.ekKats – bordrodaki ek dersle aynı takvim; ders olmayan ay 0).
    // Ücret birimi: atölye / kulüp öğretmen saati × P.atolyeKatsayi (boş = 2) .
    // Ders dışı görevin tutarı bordrodadır, burada yalnız GÖSTERİLİR; .atolye bordro dışında eklenir, .toplam ikisinin toplamıdır. İşverene maliyet
    // ekDersBirim ile aynı çevrimdir (net → brüt, SGK işçi, gelir vergisi 2. dilim, damga; + SGK işveren). Çalışma verisinde alanlar boşsa 0.
    const ekMaliyet = (net) => xround(net / (1 - sgk - (1 - sgk) * N(P.gvOran[1]) - damga) * (1 + N(P.sgkIsveren)), 2);
    const ekDersBirim = ekMaliyet(ekYeni);
    const edKat = blank(P.atolyeKatsayi) ? 2 : N(P.atolyeKatsayi);
    // Ek ders yükünün işverene maliyeti, P.ekDersKurali === 'bordro' iken: haftalık yük (ücret birimi) ilgili
    // kişilere çalışma oranıyla bölünür; kişinin kendi bordrosuna o ayın ek ödemesi eklenince artan brüt + işveren SGK (vergi dilimi, SGK tavanı ve
    // istisnalar kendisinindir, matrah birikir). Alan boş / 'kalsin' ise önceki hesap: herkes için ikinci dilim, tavansız (ekMaliyet).
    // İlgili kişiler: verilen görevin kendi kişileri; yoksa Eğitim grubunda derse girenler; yoksa Eğitim grubu. O ay kimse yoksa ay önceki formülle.
    const ekKisi = (sec) => pers.map((x, i) => i).filter((i) => pers[i].Y > 0 && sec(personelList[i], pers[i]) && ekIz[i].some((z) => z.pay > 0));
    const ekIlgili = !ekBordro ? [] : [(p, x) => x.grup === 'Eğitim' && x.O > 0, (p, x) => x.grup === 'Eğitim'].map(ekKisi).find((l) => l.length) || [];
    const ekYuk = (yuk, kisiler) => {
      const top = edAy.map((x, m) => sum(kisiler.map((i) => ekIz[i][m].pay))), aylik = edAy.map((x, m) => (top[m] > 0 ? 0 : yuk * x.birim * x.hafta));
      let enCok = 0;
      if (yuk > 0) kisiler.forEach((i) => {
        let ek = 0;          // ek ödemenin o takvim yılında biriken vergi matrahı
        ekIz[i].forEach((z, m) => {
          if (z.b === 13) ek = 0;
          if (!(z.pay > 0)) return;
          const u = yuk * z.pay / top[m], k = z.brutAy(z.G + u * z.net, z.I + ek);
          ek = k.U - z.U; aylik[m] += k.Rb + k.Z - z.mal; enCok = Math.max(enCok, u);
        });
      });
      return { aylik, yil: sum(aylik), kisi: kisiler.length, enCok, formul: top.some((t, m) => !(t > 0) && edAy[m].hafta > 0) };
    };
    const atMal = {}, atolyeMaliyet = (saat) => (!ekBordro ? saat * edKat * edYil : !(ogrToplam > 0) ? 0 : (atMal[saat] = atMal[saat] || ekYuk(saat * edKat, ekIlgili)).yil);
    const edAy = tk.slice(8, 20).map((c, m) => ({ ucret: takvimli ? ekS[ayBasamak(m + 9)] : ekYeni, hafta: c.ek * N(P.ayHafta) })).map((x) => Object.assign(x, { birim: ekMaliyet(x.ucret) }));
    const edYil = ogrToplam > 0 ? sum(edAy.map((x) => x.birim * x.hafta)) : 0;      // haftada 1 ücret biriminin yıllık maliyeti
    const edGorev = gorevDisi.map((d, i) => {
      const k = gdKisi[i], kat = gdKat(d), baslik = (blank(d.ad) ? (i + 1) + '. görev' : d.ad) + ' (haftalık saat; 1 saat = ' + String(kat).replace('.', ',') + ' ek ders ücreti)';
      return { id: d.id, ad: d.ad, baslik, kisi: k.kisi, saat: k.saat, tutar: k.tutar };
    });
    // Atölye / kulüp öğretmeni görevindeki kişilerin (dışarıdan gelen ders saat ücretli ya da kadrolu) maaşa dahil ders saati, ek dersle okutulacak saatten
    // kademe kademe düşülür (P.ekDersMahsup 'dus'; boş / 'kalsin' = düşülmez, önceki hesap). Kademe, kişinin maliyet dağıtımındandır; dağıtımı görevin
    // “Branş saatleri” varsayılanından gelen kişide görevin normda ve ek derste okutacağı saatlerin oranıdır. Kademede ihtiyaçtan fazla saat başka kademeye
    // geçmez. Normun kullandığı saat ayrıca düşülmez: görevden düşülen toplam ≤ görevin yazılı saati − normdaki saati (norm toplama bakar). Bu sınıra
    // takılan görevin karşılayamadığı ihtiyaç, o kademede kullanılabilir saati kalan öbür işaretli göreve geçer (tur tur; her tur en az bir görev biter).
    // Düşülen toplam azamidir: oranlı paylaşımdan sonra ihtiyaç kalıyorsa sınırlı görevin saati, başka görevin karşılayabildiği kademeden buraya kaydırılır.
    // Aynı adlı satırlar tek görevdir (kişi görev adıyla bağlanır): biri işaretliyse işaretli sayılır, kişinin saati ve sınır bir kez uygulanır.
    // Görevin tanımı (yöntem, dağıtım) maliyet payındaki gibi her zaman ilk satırdandır (gorevIdx); işaret herhangi bir satırdan gelir.
    const atGorev = gor.map((g, i) => i).filter((i) => atolyeGorevi(gor[i])).map((i) => gorevIdx[gor[i].ad]).filter((i, n, l) => l.indexOf(i) === n);
    const ekSaat = (subeV, ogrV, kizV) => {
      const gerek = atolyeSaat(subeV, ogrV), dis = [0, 0, 0], grup = [];
      let kisi = 0, yazili = 0; const gorevler = [], sinir = [];
      if (sum(gerek) > 0) atGorev.forEach((i) => {
        const g = gor[i], G = normSaat(g.ad, false, subeV, ogrV, kizV), h = [0, 0, 0], w = G.map((x, k) => x + gerek[k]), wT = sum(w);
        const saatle = !dag[g.dagitim] || (g.yontem === 'Ders saati' && normRows[i].G > 0);      // görevin varsayılan dağıtımı ders saatinden mi gelir
        let ortak = 0, J = 0, md = 0, kg = 0;
        personelList.forEach((p, n) => {
          if (!mevcutSay(p) || p.gorev !== g.ad) return;
          const s = (ayri ? N(p.maasaDahil) : N(p.bransSaat)) * payAy(p); J += dersSaati(p) * payAy(p);
          if (!(s > 0)) return;
          kisi++; kg++; md += s;
          if (pers[n].uygDagitim === 'Görev varsayılanı' && saatle) ortak += s; else pers[n].pay.forEach((x, k) => { h[k] += s * x; });
        });
        gorevler.push({ ad: g.ad, kisi: kg, saat: md });
        if (md > 0) { yazili += md; if (wT > 0) w.forEach((x, k) => { h[k] += ortak * x / wT; }); grup.push({ i, h, J, norm: sum(G), ust: Math.max(0, J - sum(G)) }); }
      });
      grup.forEach((x) => x.h.forEach((s, k) => { if (gerek[k] > 0) dis[k] += s; }));
      const dus = [0, 0, 0], bosta = [0, 0, 0], gorevDus = {};
      grup.forEach((x) => { x.kal = x.h.slice(); x.hak = x.ust; x.dus = 0; x.takildi = false; x.ver = [0, 0, 0]; });
      for (let tur = 0; tur <= grup.length; tur++) {
        const ihtiyac = gerek.map((s, k) => (s - dus[k] > 1e-9 ? s - dus[k] : 0)), acikta = grup.filter((x) => tur === 0 || x.hak > 1e-9), top = [0, 1, 2].map((k) => sum(acikta.map((x) => x.kal[k])));
        let verilen = 0;
        acikta.forEach((x) => {
          const d = x.kal.map((s, k) => (ihtiyac[k] > 0 && top[k] > 0 ? s * Math.min(1, ihtiyac[k] / top[k]) : 0)), t = sum(d), o = t > x.hak ? x.hak / t : 1;
          if (t - x.hak > 1e-9) x.takildi = true;
          d.forEach((s, k) => { dus[k] += s * o; x.kal[k] -= s * o; x.ver[k] += s * o; }); x.dus += t * o; x.hak -= t * o; verilen += t * o;
        });
        if (!(verilen > 1e-9)) break;
      }
      // Azamiye tamamlama: sınırı dolmamış görevden, ihtiyacı kalan kademeye giden en kısa kaydırma zinciri; zincir kalmayınca toplam azamidir.
      for (;;) {
        const yol = grup.filter((x) => x.hak > 1e-9).map((x) => [{ x }]), gorulen = new Set(yol.map((y) => y[0].x)), kad = new Set();
        let bul = null;
        for (let q = 0; q < yol.length && !bul; q++) {
          const son = yol[q][yol[q].length - 1].x;
          for (let k = 0; k < 3 && !bul; k++) {
            if (kad.has(k) || !(son.kal[k] > 1e-9) || !(gerek[k] > 0)) continue;
            kad.add(k);
            if (gerek[k] - dus[k] > 1e-9) bul = { adim: yol[q], k };
            else grup.forEach((x) => { if (!gorulen.has(x) && x.ver[k] > 1e-9) { gorulen.add(x); yol.push(yol[q].concat({ x, k })); } });      // x bu kademeyi bırakır, başka kademeye geçer
          }
        }
        if (!bul) break;
        const ad = bul.adim, ilk = ad[0].x, hedef = ad.map((a, n) => (n + 1 < ad.length ? ad[n + 1].k : bul.k));
        const v = Math.min(ilk.hak, gerek[bul.k] - dus[bul.k], ...ad.map((a, n) => a.x.kal[hedef[n]]), ...ad.slice(1).map((a) => a.x.ver[a.k]));
        ad.forEach((a, n) => { if (n) { a.x.ver[a.k] -= v; a.x.kal[a.k] += v; } a.x.kal[hedef[n]] -= v; a.x.ver[hedef[n]] += v; });
        ilk.hak -= v; ilk.dus += v; dus[bul.k] += v;
        if (!(ilk.hak > 1e-9) && ilk.kal.some((s, k) => gerek[k] > 0 && s > 1e-9)) ilk.takildi = true;
      }
      grup.forEach((x) => {
        const ad = gor[x.i].ad; gorevDus[ad] = (gorevDus[ad] || 0) + x.dus;
        if (x.takildi) sinir.push({ ad, yazili: x.J, norm: Math.min(x.J, x.norm), dus: x.dus });      // normun kullandığı saat ikinci kez düşülmedi: kart söyler
        let q = x.hak; x.kal.forEach((s, k) => { if (gerek[k] > 0) { const v = Math.max(0, Math.min(s, q)); bosta[k] += v; q -= v; } });      // kademede artan, normun da kullanmadığı saat (kart yazar)
      });
      const kalan = gerek.map((s, k) => { const v = s - dus[k]; return v > 1e-9 ? v : 0; }), acik = P.ekDersMahsup === 'dus';
      return { acik, kisi, yazili, gorevler, sinir, gerek, dus, kalan, fazla: dis.map((s, k) => (gerek[k] > 0 && s - gerek[k] > 1e-9 ? s - gerek[k] : 0)), bosta, gorevDus, saatK: acik && kisi ? kalan : gerek };
    };
    const atM = ekSaat(subeOg, ogrOg, kizSube), atK = atM.saatK, atSaat = sum(atK);
    const ekDers = { mod: atEk ? 'ekders' : 'ogretmen', grup: subeOg.map((_, j) => grupSayisi(j, subeOg, ogrOg)), mevcut: og.map((o) => o.T), saat: atSaat, saatK: atK, katsayi: edKat, mahsup: atM,
      hafta: sum(edAy.map((x) => x.hafta)), ay: edAy, yil: edYil, atolyeBirim: atSaat * edKat, atolye: atolyeMaliyet(atSaat), gorevler: edGorev, gorev: sum(edGorev.map((d) => d.tutar)) };
    ekDers.toplam = ekDers.atolye + ekDers.gorev;
    // görev saati yazılmış ama gideri hesaplanamayan satırlar: ad yok, çalışma türü yok, kadroluda net maaş yok
    const gorevYazili = (p) => !!p.gorevSaat && gorevDisi.some((d) => N(p.gorevSaat[d.id]) > 0);
    ekDers.sorun = { ad: personelList.filter((p) => blank(p.ad) && gorevYazili(p)).length, tur: personelList.filter((p) => !blank(p.ad) && blank(p.tur) && gorevYazili(p)).length,
      net: personelList.filter((p, i) => !blank(p.ad) && p.tur === 'Kadrolu' && gorevYazili(p) && !(N(pers[i].R) > 0 || N(pers[i].S) > 0 || N(pers[i].T) > 0)).length };
    // atölyeyi / kulübü okutan görevin kişi sayısı ders saatinden bulunmuyorsa grup, norm saatini artırır ama kişi ihtiyacını artırmaz
    const okutanlar = new Set(cz.flatMap((c, i) => (czTur[i] ? [[c.okutan1, 0], [c.okutan2, 1], [c.okutan3, 2], [okutanE(c), 2]].filter(([, k]) => !atDisi(i, k)).map(([a]) => a) : [])).filter((a) => !blank(a)));
    ekDers.saatsiz = ekDers.grup.some((g, j) => g > 1 && subeOg[j] > 0 && czTur.some((t, i) => t && !atDisi(i, kadNo(j)))) ? normRows.filter((r, i) => r.H > 0 && gor[i].yontem !== 'Ders saati' && okutanlar.has(gor[i].ad)).map((r, i) => r.ad) : [];
    // önceki deneme dosyasından kalan toplu değer hesaba girmez
    ekDers.toplu = gorevDisi.filter((d) => !blank(d.ogretmen) || !blank(d.saat)).map((d) => (blank(d.ad) ? (gorevDisi.indexOf(d) + 1) + '. görev' : d.ad));
    ekDers.not = ekDers.atolye > 0 ? ' Ek ders (atölye / kulüp) dahildir.' : '';
    const atY = ekBordro && ogrToplam > 0 ? atMal[atSaat] : null;
    ekDers.aylik = atY ? atY.aylik.slice() : edAy.map((x) => (ogrToplam > 0 ? ekDers.atolyeBirim * x.birim * x.hafta : 0));
    ekDers.kademe = [0, 1, 2].map((k) => (atY ? (atSaat > 0 ? atY.yil * atK[k] / atSaat : 0) : atK[k] * edKat * edYil));
    ekDers.bordro = ekBordro; ekDers.kisi = atY && atSaat > 0 ? atY.kisi : 0; ekDers.enCok = atY ? atY.enCok : 0; ekDers.formul = !!atY && atSaat > 0 && atY.formul;
    ekDers.agir = ekDers.enCok > 10 ? [{ ad: 'Atölye / kulüp', saat: ekDers.enCok }] : [];      // kişi başına haftada 10 ücret biriminden çok (yalnız uyarı)
    R.ekDers = ekDers;
    normRows.forEach((row, idxG) => {
      const g = gor[idxG], A = g.ad, y = g.yontem, blankA = blank(A);
      let birim = 0, kaynak = '';
      // Birim hesabı P.birimKurali === 'hesapla' iken: yeni çalışma, ya da kayıtlı çalışmada kullanıcının düğmeyle seçimi (app_core
      // birimHtml). Seçilmemişse / “kalsın” denmişse eski kural: elle birim olduğu gibi, boşsa 0; grup ortalamasına taban uygulanmaz.
      const hesapla = P.birimKurali === 'hesapla' && asgYillik > 0;
      if (!blankA) {
        const own = personelList.map((p, i) => [p, pers[i]]).filter(([p]) => p.gorev === A);
        const sY = own.reduce((s, [, x]) => s + x.Ykirasiz, 0), sO = own.reduce((s, [, x]) => s + x.O * x.payAy, 0), nY = own.reduce((s, [, x]) => s + (x.Y > 0 ? x.payKisi : 0), 0);
        const grp = pers.filter((x) => x.grup === g.grup);
        const gdY = grp.filter((x) => x.O > 0).reduce((s, x) => s + x.Ykirasiz, 0), gdO = grp.filter((x) => x.O > 0).reduce((s, x) => s + x.O * x.payAy, 0);
        const gk = grp.filter((x) => x.O === 0), gkY = gk.reduce((s, x) => s + x.Ykirasiz, 0), gkN = gk.reduce((s, x) => s + (x.Y > 0 ? x.payKisi : 0), 0);
        if (y === 'Ders saati') {
          const dh = N(P.dersHaftasi);      // yıllık ders haftası 0 / boşsa bölme yapılmaz (Infinity / NaN üretmesin): elle değere düşer
          if (sY > 0 && sO > 0 && dh > 0) { birim = sY / (sO * dh); kaynak = 'Görev ortalaması'; }
          else if (gdY > 0 && gdO > 0 && dh > 0) { birim = gdY / (gdO * dh); kaynak = 'Grup ortalaması'; }
          // elle birim boş (kişi maliyetine dayanan görev ders saatine çevrilmiş): asgari ücretli taban ÷ (ölçüt × ders haftası)
          else if (hesapla && blank(g.birim) && dh > 0 && N(g.olcut) > 0) { birim = asgYillik / (N(g.olcut) * dh); kaynak = 'Asgari ücret tabanı'; }
          else { birim = N(g.birim); kaynak = 'Elle (varsayılan)'; }
        } else if (nY > 0) { birim = sY / nY; kaynak = 'Görev ortalaması'; }
        else if (gkN > 0) { birim = gkY / gkN; kaynak = 'Grup ortalaması'; if (hesapla && birim < asgYillik) { birim = asgYillik; kaynak = 'Asgari ücret tabanı'; } }
        // Elle birim boşsa hesaplanır: gruptaki kadrolu personelin (ders saati olanlar dahil) ortalaması, asgari ücretlinin yıllık maliyetinden az
        // olamaz; grupta personel yoksa asgari ücretlinin yıllık maliyeti. Yazılmış birim küçük de olsa olduğu gibi kullanılır (Kontroller uyarır).
        else if (hesapla && blank(g.birim)) {
          const kd = personelList.map((p, i) => [p, pers[i]]).filter(([p, x]) => x.active && x.grup === g.grup && p.tur === 'Kadrolu' && x.Y > 0 && x.payKisi > 0);
          const ort = kd.length ? kd.reduce((s, [, x]) => s + x.Ykirasiz, 0) / kd.reduce((s, [, x]) => s + x.payKisi, 0) : 0;
          birim = Math.max(ort, asgYillik); kaynak = ort > asgYillik ? 'Grup ortalaması' : 'Asgari ücret tabanı';
        }
        else { birim = N(g.birim); kaynak = 'Elle (varsayılan)'; }
      }
      row.W = birim; row.X = kaynak;
      // ek ders kapasitesi: bu görevdeki öğretmenlerin normal haftalık sınıra kadar alabileceği ilave saat
      row.cap = (!blankA && y === 'Ders saati') ? personelList.reduce((s, p, i) => s + ((p.gorev === A && pers[i].Y > 0) ? Math.max(0, N(P.saatMax1) - pers[i].O) * pers[i].payAy : 0), 0) : 0;
      const birimSaat = (y === 'Ders saati' && g.kapatma === 'Ek ders') ? ekDersBirim : birim;
      let acikSaat = row.M * birimSaat * N(P.dersHaftasi);
      if (ekBordro && y === 'Ders saati' && g.kapatma === 'Ek ders' && !blankA) {      // açık saat görevin kendi kişilerine bölünür
        const own = ekKisi((p) => p.gorev === A), k = ekYuk(row.M, own.length ? own : ekIlgili), hf = ekDers.hafta;
        acikSaat = hf > 0 ? k.yil / hf * N(P.dersHaftasi) : 0; row.ekKisi = k.kisi; row.ekOwn = own.length; row.ekCok = row.M > 0 ? k.enCok : 0; row.ekFormul = row.M > 0 && k.formul;
        if (row.ekCok > 10) ekDers.agir.push({ ad: A, saat: row.ekCok });
      }
      row.P = (acikSaat + row.N * birim) * N(P.normAcikDahil) * (ogrToplam > 0 ? 1 : 0);
    });
    const normTop = {};
    ['G', 'H', 'I', 'J', 'M', 'N', 'P', 'Q', 'R', 'S'].forEach((k) => { normTop[k] = sum(normRows.map((r) => r[k])); });
    normTop.fazlaSaat = sum(normRows.map((r, i) => (gor[i].yontem === 'Ders saati' && (r.J - r.G) > 0 ? r.J - r.G : 0)));
    const normAcikToplam = normTop.P;
    R.norm = { rows: normRows, top: normTop, cizelge: czRows, czToplamSaat, czToplamHaftalik: sum(czRows.map((r) => r.M)), ekDersBirim, nativeM: NATR ? czRows[czRows.length - 1].M : 0 };
    // ------------------------------------------------------------------ işletme giderleri
    const mizanSum = (kod, k) => sum((S.mizan || []).filter((m) => { const mk = blank(m.kod) && m.orj ? m.orj.kod : m.kod; return !blank(mk) && String(mk).indexOf(kod) === 0; }).map((m) => mizanHucre(m, k)));
    const enf = N(P.enflasyon);
    // fatura programı "gider" bölümü (veri sözleşmesi 2): hesap kodu bazında bu dönemin gerçekleşeni, geçen dönemin
    // kalan ayları ve kalemin büyümesi. Varsa "bu yıl tahmini" bunlardan hesaplanır (tek rakam); satırda beş
    // sütundan biri elle yazılmışsa eski (ayrıntılı) yol geçerlidir.
    const fg = (S.fatura && S.fatura.gider && Array.isArray(S.fatura.gider.kalemler)) ? S.fatura.gider : null;
    const fgKod = {}; if (fg) fg.kalemler.forEach((k) => { if (k && typeof k === 'object') fgKod[String(k.kod)] = k; });
    // Öğrenci endeksi: bu yıl artışı = bu yıl öğrenci ÷ geçen yıl − 1 (aynı kaynaktan: Okulist Analiz satış faturalarında son tam
    // ayın eğitim faturası adedi ÷ geçen yılın aynı ayı); bütçe yılı artışı = Öğrenci sayfasının bütçe yılı toplamı ÷ mevcut öğrenci − 1. Geçen
    // yıl sayısı yoksa bu yılın öğrenci etkisi 0 (bilgi notu). Kalemde etki = 1 + değişen pay × artış.
    const ogrE = (() => {
      const mevcut = sum(S.ogr.map((r) => N(r.mevcut)));
      // Öğrenci artışının tabanı (V.1.2; P.ogrTabanKurali 'toplam', boş / 'kalsin' = önceki hesap: yalnız “bu sınıfa geçecek mevcut öğrenci”):
      // bu yılın TOPLAM öğrencisi = geçecekler + bu yılın son sınıfı (mezun olacaklar, P.mezunOgr). Boşsa öneri: okulun son sınıfına geçecek
      // öğrenci sayısı (bu yılki son sınıf bir alt sınıfı kadar sayılır). Son sınıf: bütçe yılında öğrencisi olan, üst sınıfı olmayan sınıf.
      const dolu = (i) => !!og[i] && og[i].R > 0, ilanVar = S.ucret.ilan.some((r) => N(r[0]) > 0);
      const mezunOneri = sum(S.ogr.map((r, i) => (dolu(i) && !dolu(i + 1) && !(S.ogr[i + 1] && N(S.ogr[i + 1].mevcut) > 0) && !(ilanVar && !(N((S.ucret.ilan[i] || [])[0]) > 0)) ? N(r.mevcut) : 0)));
      const mezun = blank(P.mezunOgr) ? mezunOneri : N(P.mezunOgr), taban = mevcut + (P.ogrTabanKurali === 'toplam' ? mezun : 0);
      const sat = S.fatura && S.fatura.satis, ay = sat && sat.ogrenciAy;
      const bul = (a) => { const x = (sat && Array.isArray(sat.aylar) ? sat.aylar : []).find((m) => m && m.ay === a); return x ? N(x.ogrenci) : 0; };
      let bu = 0, gecen = 0, gAy = null;
      if (ay && /^\d{4}-\d{2}$/.test(ay)) { gAy = (Number(ay.slice(0, 4)) - 1) + ay.slice(4); bu = bul(ay); gecen = bul(gAy); }
      return { mevcut, mezun, mezunOneri, taban, butce: ogrToplam, bu, gecen, ay: ay || null, gecenAy: gAy, artisBu: bu > 0 && gecen > 0 ? bu / gecen - 1 : 0, gecenYok: !(bu > 0 && gecen > 0),
        artisBy: taban > 0 && ogrToplam > 0 ? ogrToplam / taban - 1 : 0 };      // bütçe yılı öğrencisi girilmediyse etki 0
    })();
    const igSapma = [];
    // Endeks yöntemi: bu yıl (Eylül Y−1 – Ağustos Y) = netleşen aylar + geçen yılın kalan ayları × ayKat × öğrenci etkisi; bütçe yılı = bu yılın her
    // ayı × ayKat × bütçe yılı öğrenci etkisi (kalemin aylık dağılımı ağırlıktır). Kaleme özel oran bütün yıla yalnız o; bütçe kararı önce gelir.
    const endeksIg = (o, r, a) => {
      const dp = blank(r.degisken) ? 0 : N(r.degisken), etBu = 1 + dp * ogrE.artisBu, etBy = 1 + dp * ogrE.artisBy, n = a.n;
      const katBu = (i) => { const [y, m] = donemAyi(BY - 1, i); return ayKat(P, BY, y, m); };
      const katBy = (i) => { const [y, m] = donemAyi(BY, i); return ayKat(P, BY, y, m); };
      const G = []; let kalanBaz = 0, kalanTah = 0;
      for (let i = 0; i < 12; i++) {
        if (a.yeni) G.push(i < n ? a.bu[i] : a.yeniOrt);     // yeni kalem: netleşen aylar aynen, kalan aylara onların ortalaması (yıla oranlama)
        else if (i < n) G.push(a.bu[i]);
        else if (a.tek) G.push(0);
        else { const t = a.gecen[i] * katBu(i) * etBu; G.push(t); kalanBaz += a.gecen[i]; kalanTah += t; }
      }
      o.Gay = G; o.G = xround(sum(G), 0);
      o.F = kalanBaz !== 0 ? kalanTah / kalanBaz - 1 : null;          // kalan ayların beklenen artışı (enflasyon + öğrenci etkisi)
      o.etkiBu = etBu; o.etkiBy = etBy; o.degisenPay = dp;
      o.enfOzel = !blank(r.enf);
      const byTop = sum(G.map((g, i) => g * katBy(i)));
      const sG = sum(G);
      o.enf = o.enfOzel ? N(r.enf) : (sG !== 0 ? byTop / sG - 1 : sum([...Array(12).keys()].map((i) => katBy(i) - 1)) / 12);     // etkin yıllık oran
      o.H = xround(o.enfOzel ? o.G * (1 + o.enf) * etBy : byTop * etBy, 0);
      // Kontrol (madde 6): kalemin gerçek değişimi (bu dönem ÷ geçen yılın aynı ayları) beklenenden ±25 puandan çok saparsa uyarı
      const D0 = sum(a.gecen.slice(0, n)), E0 = sum(a.bu.slice(0, n));
      o.sapma = null;
      if (!a.yeni && !a.tek && n > 0 && D0 > 0 && E0 > 0) {
        const bek = sum(a.gecen.slice(0, n).map((g, i) => g * katBu(i) * etBu)) / D0 - 1, ger = E0 / D0 - 1;
        if (Math.abs(ger - bek) > 0.25) { o.sapma = { gercek: ger, beklenen: bek }; igSapma.push(String(r.kod)); }
      }
    };
    // 12 aylık dilim: toplamı hedef olacak biçimde ölçekler (taban sıfırsa eşit dağıtır); yalnız i0 ile i1 arası, i1 hariç
    const olcekle = (dizi, i0, i1, hedef) => {
      const out = dizi.slice(); const t = sum(out.slice(i0, i1)), k = i1 - i0;
      for (let i = i0; i < i1; i++) out[i] = Math.abs(t) > 1e-9 ? out[i] * hedef / t : (k > 0 ? hedef / k : 0);
      return out;
    };
    const aylikDizi = (x) => (Array.isArray(x) && x.length === 12 ? x.map(N) : null);
    const igRows = S.ig.map((r) => {
      const o = { tip: r.tip, kod: r.kod, ad: r.ad };
      if (r.tip === 'veri' && endeks) {
        const mz = (S.mizan && S.mizan.length) ? true : false;
        const elle = !blank(r.c) || !blank(r.d) || !blank(r.e) || !blank(r.da) || !blank(r.ea);
        const fk = (!elle && fg) ? fgKod[String(r.kod)] : null;
        let a;
        if (fk) {
          const n = Math.max(0, Math.min(12, xround(N(fg.gercekAy), 0)));
          o.kaynak = 'fatura';
          let md = mizanDuzeltme(S, String(r.kod));
          o.mizanElle = !!md; o.mizanYerine = !!(md && md.yerine);
          if (md && md.yerine) md = { c: md.c - N(fk.gecenDonem), d: md.d - N(fk.gecenAyni), e: md.e - N(fk.gercek) };
          o.C = N(fk.gecenDonem) + (md ? md.c : 0); o.D = N(fk.gecenAyni) + (md ? md.d : 0); o.E = N(fk.gercek) + (md ? md.e : 0); o.DA = 0; o.EA = 0;
          o.kalan = N(fk.gecenKalan) + (md ? md.c - md.d : 0); o.buyumeKaynak = fk.buyumeKaynak || null; o.kalemBuyume = null;
          // aylık tutarlar (fatura verisi gecenAylik / buAylik); eski veri dosyasında yoksa dönem tutarları aylara eşit dağıtılır
          const ga = aylikDizi(fk.gecenAylik) || Array(12).fill(0), ba = aylikDizi(fk.buAylik) || Array(12).fill(0);
          const gecen = olcekle(olcekle(ga, 0, n, o.D), n, 12, o.kalan), bu = olcekle(ba, 0, n, o.E);
          const yeni = o.C === 0 && o.E > 0 && n > 0 && o.buyumeKaynak !== 'tek_seferlik';
          a = { n, gecen, bu, tek: o.buyumeKaynak === 'tek_seferlik', yeni, yeniOrt: yeni ? o.E / n : 0 };
          if (a.tek) o.buyumeKaynak = 'tek_seferlik'; else if (yeni) o.buyumeKaynak = 'yeni'; else o.buyumeKaynak = 'endeks';
        } else {
          o.kaynak = elle ? 'elle' : (mz ? 'mizan' : 'bos');
          const C = blank(r.c) ? (mz ? mizanSum(r.kod, 'c') : 0) : N(r.c);
          const D = blank(r.d) ? (mz ? mizanSum(r.kod, 'd') : 0) : N(r.d);
          const E = blank(r.e) ? (mz ? mizanSum(r.kod, 'e') : 0) : N(r.e);
          // Ağustos sütunları gösterilir ama hesaba girmez (yeni yöntem)
          o.C = C; o.D = D; o.E = E; o.kalan = Math.max(0, C - D);
          o.DA = blank(r.da) ? (mz ? mizanSum(r.kod, 'da') : 0) : N(r.da); o.EA = blank(r.ea) ? (mz ? mizanSum(r.kod, 'ea') : 0) : N(r.ea);
          // mizan / ayrıntılı giriş: Eylül–Kasım (3 ay) gerçekleşen, geçen yılın kalan 9 ayı eşit; Ağustos sütunları artık kullanılmaz
          const gecen = Array(12).fill(0).map((_, i) => (i < 3 ? D / 3 : o.kalan / 9)), bu = Array(12).fill(0).map((_, i) => (i < 3 ? E / 3 : 0));
          const yeni = C === 0 && E > 0;
          a = { n: 3, gecen, bu, tek: false, yeni, yeniOrt: E / 3 };
          o.buyumeKaynak = yeni ? 'yeni' : 'endeks';
        }
        endeksIg(o, r, a);
        o.kitapNot = false;
        o.J = !blank(r.karar) ? N(r.karar) : o.H;
        o.pay = (dag[r.dagitim] || [0, 0, 0]).slice(); o.kalem = r.kalem;
      } else if (r.tip === 'veri') {
        const mz = (S.mizan && S.mizan.length) ? true : false;
        const elle = !blank(r.c) || !blank(r.d) || !blank(r.e) || !blank(r.da) || !blank(r.ea);
        const fk = (!elle && fg) ? fgKod[String(r.kod)] : null;
        if (fk) {
          const gercekAy = N(fg.gercekAy);
          o.kaynak = 'fatura';
          // 'program' kipinde mizandaki düzeltmenin yalnız farkı eklenir: geçen yıl tam dönem + Δc, geçen yılın aynı ayları + Δd,
          // gerçekleşen + Δe, kalan aylar + Δc − Δd. Büyüme ve tek seferlik işareti faturadan kalır (mizanın Eylül–Kasım sütunları faturanın
          // gerçekleşen aylarıyla aynı olmayabilir – mutlak değer yerine fark bu yüzden). 'kendi' kipinde kodun mizan toplamı faturanın
          // C / D / E'sinin yerine geçer (fark = mizan − fatura).
          let md = mizanDuzeltme(S, String(r.kod));
          o.mizanElle = !!md; o.mizanYerine = !!(md && md.yerine);
          if (md && md.yerine) md = { c: md.c - N(fk.gecenDonem), d: md.d - N(fk.gecenAyni), e: md.e - N(fk.gercek) };
          o.C = N(fk.gecenDonem) + (md ? md.c : 0); o.D = N(fk.gecenAyni) + (md ? md.d : 0); o.E = N(fk.gercek) + (md ? md.e : 0); o.DA = 0; o.EA = 0;
          o.kalan = N(fk.gecenKalan) + (md ? md.c - md.d : 0); o.buyumeKaynak = fk.buyumeKaynak || null;
          o.kalemBuyume = (fk.kalemBuyume === null || fk.kalemBuyume === undefined) ? null : N(fk.kalemBuyume);
          o.F = (fk.buyume === null || fk.buyume === undefined || fk.buyume === '') ? enf : N(fk.buyume);
          // yeni kalem: yıla oranla; gerçekleşen aylardan yalnız birinde görülen yeni kalem (tek seferlik olabilir) oranlanmaz
          o.G = o.buyumeKaynak === 'tek_seferlik' ? xround(o.E, 0)
            : (o.C === 0 && o.E > 0 && gercekAy > 0) ? xround(o.E * 12 / gercekAy, 0) : xround(o.E + o.kalan * (1 + o.F), 0);
        } else {
        o.kaynak = elle ? 'elle' : (mz ? 'mizan' : 'bos');
        const C = blank(r.c) ? (mz ? mizanSum(r.kod, 'c') : 0) : N(r.c);
        const D = blank(r.d) ? (mz ? mizanSum(r.kod, 'd') : 0) : N(r.d);
        const E = blank(r.e) ? (mz ? mizanSum(r.kod, 'e') : 0) : N(r.e);
        const DA = blank(r.da) ? (mz ? mizanSum(r.kod, 'da') : 0) : N(r.da);    // geçen yıl Ağustos (yalnız büyümede)
        const EA = blank(r.ea) ? (mz ? mizanSum(r.kod, 'ea') : 0) : N(r.ea);    // bu yıl Ağustos (yalnız büyümede)
        o.C = C; o.D = D; o.E = E; o.DA = DA; o.EA = EA;
        o.F = (D + DA > 0 && E + EA > 0) ? (E + EA) / (D + DA) - 1 : enf;     // büyüme: Ağustos–Kasım karşılaştırması
        o.G = (C === 0 && E > 0) ? xround(E * 4, 0) : xround(E + Math.max(0, C - D) * (1 + o.F), 0);   // yeni kalem: 3 ay × 4
        }
        // B yöntemi: Eylül–Aralık ayları bütçe yılının enflasyonuyla, Ocak–Ağustos ayları (asgari ücret
        // Ocak'ta artar, fiyatlar bir anda etkilenir) sonraki yılın enflasyonuyla artar – ikisi de bir yıl önceki aynı aylara göre.
        // Pay, kalemin geçen dönemdeki aylık dağılımından (fatura verisi); bilinmiyorsa 4/12. Kaleme özel oran girildiyse yalnız o kullanılır.
        o.eaPay = (fk && !blank(fk.eylulAralikPay)) ? N(fk.eylulAralikPay) : 4 / 12;
        o.enfOzel = !blank(r.enf);
        o.enfIki = !o.enfOzel && !blank(P.enflasyon2);
        o.enf = o.enfOzel ? N(r.enf) : (o.enfIki ? o.eaPay * enf + (1 - o.eaPay) * N(P.enflasyon2) : enf);     // etkin yıllık oran
        o.H = xround(o.G * (1 + o.enf), 0);
        o.kitapNot = String(r.kod) === '740.04' && Math.abs(o.F - enf) > 0.2;   // yalnız bilgi notu
        o.J = !blank(r.karar) ? N(r.karar) : o.H;
        o.pay = (dag[r.dagitim] || [0, 0, 0]).slice(); o.kalem = r.kalem;
      } else if (r.tip === 'personel') {
        o.J = sum(pers.filter((p) => p.hesap === r.kod).map((p) => p.Y));
      } else if (r.tip === 'norm') {
        o.J = normAcikToplam;
      } else o.J = 0;
      // elle yazılan tutar: ayrıntılı girişteki rakam ya da fatura / mizan tutarı olmayan hesaba yazılan bütçe kararı (satır “net” işaretliyse her karar)
      if (r.tip === 'veri') o.elleTutar = o.J > 0 && (blank(r.karar) ? o.kaynak === 'elle' : (r.kiraTip === 'net' || o.kaynak === 'elle' || !(o.C || o.D || o.E)));
      if (o.elleTutar && kiraNetMi(r)) { o.kiraNetJ = o.J; o.J = xround(o.J / (1 - kiraStopaj(P)), 0); }
      return o;
    });
    const byRow = {}; S.ig.forEach((r, i) => { byRow[r.row] = igRows[i]; });
    const sumRows = (a, b) => { let t = 0; for (let r = a; r <= b; r++) if (byRow[r]) t += byRow[r].J || 0; return t; };
    const sumRowsK = (a, b, k) => { let t = 0; for (let r = a; r <= b; r++) if (byRow[r] && byRow[r].tip === 'veri') t += byRow[r][k] || 0; return t; };
    const digerGiderBrut = (P.digerGider || []).map((d) => (N(d.tutar) > 0 && kiraNetMi(d) ? xround(N(d.tutar) / (1 - kiraStopaj(P)), 0) : N(d.tutar)));
    const digerGiderT = sum(digerGiderBrut);   // Diğer Giderler (faturasız): bütçe yılı tutarı, büyüme/enflasyon yok
    const igTop = { t740: sumRows(6, 23), t760: sumRows(26, 28), t770: sumRows(31, 39), t780: sumRows(42, 43), t25: sumRows(46, 48), diger: digerGiderT };
    // 260 Haklar / 264 Özel maliyetler (VUK md. 313, 315, 327): gidere, ücrete ve vergiye yalnız amortisman;
    // nakit akışına planlanan alımın tamamı + KDV girer. Alanlar boşken etkisi yoktur. 253–255 kuralı (alımın tamamı) değişmez.
    igTop.y26 = yatirim26(P, S.fatura); igTop.t26 = igTop.y26.toplam;
    [[24, igTop.t740], [29, igTop.t760], [40, igTop.t770], [44, igTop.t780], [49, igTop.t25]].forEach(([r, v]) => { if (byRow[r]) byRow[r].J = v; });
    igTop.giderToplam = igTop.t740 + igTop.t760 + igTop.t770 + igTop.t780 + igTop.t25 + igTop.t26 + igTop.diger;
    byRow[6].J += ekDers.atolye;      // 740.01: atölye / kulüp ek dersi (bordroda kişi satırı yoktur; yalnız burada, bir kez)
    igTop.t740 += ekDers.atolye; igTop.giderToplam += ekDers.atolye;
    if (byRow[24]) byRow[24].J = igTop.t740;
    igTop.personel = byRow[6].J + byRow[8].J + byRow[31].J;
    igTop.isletmeGider = igTop.giderToplam - igTop.personel - byRow[7].J;
    ['C', 'D', 'E', 'DA', 'EA', 'G', 'H'].forEach((k) => { igTop[k] = sumRowsK(6, 49, k); });
    igTop.enfOzel = igRows.filter((r) => r.tip === 'veri' && r.enfOzel).length;
    igTop.kitapNot = igRows.some((r) => r.kitapNot);
    igTop.endeks = endeks; igTop.ogr = ogrE; igTop.sapma = igSapma;
    // açıklama satırı: bütçe yılının Eylül–Aralık ve Ocak–Ağustos aylarının ortalama aylık enflasyonu (kayan 12 ay)
    igTop.enfEA = sum([0, 1, 2, 3].map((i) => { const [y, m] = donemAyi(BY, i); return ayKat(P, BY, y, m) - 1; })) / 4;
    igTop.enfOA = sum([4, 5, 6, 7, 8, 9, 10, 11].map((i) => { const [y, m] = donemAyi(BY, i); return ayKat(P, BY, y, m) - 1; })) / 8;
    R.ig = { rows: igRows, top: igTop }; R.digerGiderBrut = digerGiderBrut; R.kiraStopajV = kiraStopaj(P);
    R.kiraNet = igRows.filter((o) => o.kiraNetJ).map((o) => ({ ad: o.kod + ' ' + o.ad, net: o.kiraNetJ, brut: o.J }))
      .concat((P.digerGider || []).map((d, i) => ({ ad: 'Diğer Giderler – ' + (d.ad || ''), net: N(d.tutar), brut: digerGiderBrut[i] })).filter((x) => x.brut !== x.net));

    // ------------------------------------------------------------------ ücret motoru: temel sütunlar
    // Fiyat kuralı 'mebbis': fiyat maliyet + hedef kârdan TÜREMEZ. Eğitim, etüt, takviye ve kitap
    // geçen yıl MEBBİS'e bildirilen fiyatın MEB tavanından; yemek geçen yıl fiyatı × (1 + enflasyon); geçen yıl fiyatı olmayan kalemde
    // maliyet + hedef kâr. 3.3 Karar'a yazılan fiyat önce gelir (tavanı aşamaz). Kâr / zarar sonuçtur; hedef kâr yalnız bilgidir.
    const yeniKural = P.fiyatKurali === 'mebbis';
    const kitapOran = (P.fiyatKurali === 'paket' || yeniKural) && !blank(P.kitapUygulamaOran) ? N(P.kitapUygulamaOran) : null;
    const kitapUyg = (S.ucret && S.ucret.kitapUyg) || []; R.kitapUygKirpilan = [];
    const takKisit = P.fiyatKurali === 'paket' || yeniKural, takI = takviyeSinifi(S.ogr);
    R.takviyeSinif = takKisit ? takI : -1;
    R.takviyeDisi = takKisit ? S.ogr.map((r, i) => (i !== takI && N(r.takviyeAlan) > 0 ? r.ad : null)).filter((x) => x !== null) : [];
    const indPay = (x) => (P.indirimKurali === 'sinirla' ? Math.max(0, x) : x);
    const M = S.ogr.map((r, i) => {
      const o = {}, g = og[i];
      o.A = r.ad; o.B = r.kademe; o.C = r.giris; o.D = g.R; o.F = (takKisit && i !== takI) ? 0 : N(r.takviyeAlan);
      const Rr = g.R, IO = indirimOran(S, i), don = IO.donem;
      const bk = o.burs = bursHesap(P, r, Rr, IO);
      let a_ = 0;
      for (let j = 0; j < 5; j++) a_ += (N(r.yen[j]) * (1 - IO.sadakat) + N(r.yeni[j])) * (1 - don[j]);
      // Kişiye bağlı indirimlerin toplamı sınıfın ücretini aşarsa (indirimTasma → Kontroller) P.indirimKurali === 'sinirla' iken gelir 0'da kalır; boş ya da
      // 'kalsin' iken eski hesap: eksiye inebilir (kayıtlı çalışmada kullanıcı seçer – app_core indirimHtml)
      o.indirimOran = Rr > 0 ? (N(r.kardes) * IO.kardesIndirim + N(r.burslu) * N(r.bursOran) + N(r.personelCocuk) * IO.personelIndirim + N(r.idariCocuk) * IO.idariIndirim) / Rr : 0; 
      if (bk && bk.e.A > 0) o.indirimOran = 1 - bk.e.pay / bk.e.A;
      o.indirimTasma = o.indirimOran > 1 + 1e-9;
      o.G = Rr === 0 ? 0 : a_ / Rr * indPay(1 - (N(r.kardes) * IO.kardesIndirim + N(r.burslu) * N(r.bursOran) + N(r.personelCocuk) * IO.personelIndirim + N(r.idariCocuk) * IO.idariIndirim) / Rr) * (1 - N(r.pesin) / Rr * IO.finansalOran);
      if (bk) o.G = indPay(bk.e.pay) * (1 - N(r.pesin) / Rr * IO.finansalOran);
      o.H = Rr === 0 ? 0 : indPay(1 - (N(r.personelCocuk) * IO.personelIndirim + N(r.idariCocuk) * IO.idariIndirim) / Rr) * (1 - N(r.pesin) / Rr * IO.finansalOran);
      const muaf = N(r.muaf);
      o.I = Math.max(0, o.D - muaf) * o.G;
      o.Z = o.D === 0 ? 0 : o.F * Math.max(0, o.D - muaf) / o.D * o.H;
      // Erken kayıt (dönem) indirimi hangi kalemde (Excel'deki “Erken kayıt indirimi uygulanacak mı?” tablosu):
      // eğitimde her zaman; etütte P.erkenEtut (boş / 1 = evet – önceki hesap), yemekte P.erkenYemek (boş / 0 = hayır – önceki hesap).
      // Sadakat indirimi eğitim ve etüde uygulanır, yemeğe uygulanmaz.
      let yenS = 0, dTop = 0;
      for (let j = 0; j < 5; j++) { yenS += N(r.yen[j]); dTop += (N(r.yen[j]) + N(r.yeni[j])) * don[j]; }
      const erkenEtut = blank(P.erkenEtut) ? true : N(P.erkenEtut) === 1, erkenYemek = N(P.erkenYemek) === 1;
      o.GS = erkenEtut || a_ === 0 ? o.G : o.G / a_ * (Rr - yenS * IO.sadakat);
      if (bk && !erkenEtut) o.GS = indPay(bk.t.pay) * (1 - N(r.pesin) / Rr * IO.finansalOran);
      o.AH = Math.max(0, o.D - muaf) * o.H * (erkenYemek && Rr > 0 ? 1 - dTop / Rr : 1);
      o.AP = Math.max(0, o.D - muaf) * o.H;
      o.kIdx = KADEME.indexOf(r.kademe);
      return o;
    });
    // ------------------------------------------------------------------ maliyet havuzları
    const KAL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'];
    const sumK = (key, k) => sum(M.map((o) => (o.kIdx === k ? o[key] : 0)));
    const havuz = {};
    // Tek kâr oranı (fiyatlar kalemden bağımsız – Eğitim, Etüt, Yemek, Takviye Ders,
    // Kırtasiye, vb. – tek kâr oranıyla dağıtılır; oran bütün okul için tektir, kalem bazında oranlar kalktı):
    // tek paket kipinde her kalemin hedef kârı okul geneli hedef kâr oranıdır. Diğer gelirlerin tamamı hedefe sayılır (kutu
    // kalktı). 'kademe' (Excel başvurusu) eski kalem oranlarıyla kalır.
    const marj = takKisit ? { 'Eğitim': N(P.hedefMarj), 'Takviye Ders': N(P.hedefMarj), 'Yemek': N(P.hedefMarj), 'Kitap-Kırtasiye': N(P.hedefMarj) }
      : { 'Eğitim': N(P.hedefMarj), 'Takviye Ders': N(P.hedefMarj), 'Yemek': N(P.yemekMarj), 'Kitap-Kırtasiye': N(P.kitapMarj) };
    const mahsupOran = takKisit ? 1 : N(P.digerMahsup);
    const katKey = { 'Eğitim': 'D', 'Takviye Ders': 'F', 'Yemek': 'D', 'Kitap-Kırtasiye': 'D' };
    const esdKey = { 'Eğitim': 'I', 'Takviye Ders': 'Z', 'Yemek': 'AH', 'Kitap-Kırtasiye': 'AP' };
    // Diğer Gelirler: adet × birim fiyat (KDV hariç); adet boşsa son gerçekleşen adet (faturadan), fiyat boşsa son gerçekleşen fiyat × (1 + enflasyon)
    const digerSatir = P.digerGelir.map((d) => {
      // son gerçekleşen fiyat, gerçekleştiği dönemden bütçe yılına kadar geçen yıl sayısı kadar enflasyonla artırılır
      // (gYilFarki; boşsa 1 yıl – ör. yaz okulu: son yaz 2026, bütçe yılının yazı 2028 → 2 yıl)
      // 2 ve daha çok yılda son yıl “sonraki yılın enflasyonu” (P.enflasyon2); boşsa genel oran
      const yf = blank(d.gYilFarki) ? 1 : Math.max(0, N(d.gYilFarki));
      const enfKat = yf >= 2 && !blank(P.enflasyon2) ? Math.pow(1 + N(P.enflasyon), yf - 1) * (1 + N(P.enflasyon2)) : Math.pow(1 + N(P.enflasyon), yf);
      const adet = blank(d.adet) ? N(d.gAdet) : N(d.adet), fiyat = blank(d.fiyat) ? xround(N(d.gFiyat) * enfKat, 0) : N(d.fiyat);
      return { adet, fiyat, tutar: adet * fiyat };
    });
    const digerG = sum(digerSatir.map((d) => d.tutar));
    KAL.forEach((kal) => {
      const h = { personel: [0, 0, 0], norm: [0, 0, 0], genel: [0, 0, 0], mahsup: [0, 0, 0] };
      for (let k = 0; k < 3; k++) {
        let pe = 0;
        pers.forEach((p) => { if (p.kalem === kal) pe += p.Y * (1 - p.takPay) * p.pay[k]; if (kal === 'Takviye Ders') pe += p.Y * p.takPay * p.pay[k]; });
        h.personel[k] = pe + (kal === 'Eğitim' ? ekDers.kademe[k] : 0);
        h.norm[k] = sum(normRows.map((r, i) => (gor[i].kalem === kal ? r.P * r.pay[k] : 0)));
        h.genel[k] = sum(igRows.map((r) => (r.tip === 'veri' && r.kalem === kal ? r.J * r.pay[k] : 0))) + (kal === 'Eğitim' ? digerGiderT * dag['Öğrenci'][k] + igTop.t26 * dag['Şube'][k] + ekTahmin * dag['Öğrenci'][k] : 0);
        h.mahsup[k] = kal === 'Eğitim' ? -digerG * mahsupOran * dag['Öğrenci'][k] : 0;
      }
      h.kat = [0, 1, 2].map((k) => sumK(katKey[kal], k)); h.esd = [0, 1, 2].map((k) => sumK(esdKey[kal], k));
      h.duzeltme = [0, 0, 0];
      if (kal === 'Takviye Ders') {
        const tot = sum(h.kat);
        const pool = [0, 1, 2].map((k) => h.personel[k] + h.norm[k] + h.genel[k]);
        h.duzeltme = [0, 1, 2].map((k) => (tot === 0 ? 0 : sum(pool) * h.kat[k] / tot - pool[k]));
      }
      h.toplam = [0, 1, 2].map((k) => h.personel[k] + h.norm[k] + h.genel[k] + h.mahsup[k] + h.duzeltme[k]);
      h.kar = h.toplam.map((x) => x * marj[kal]);
      h.gerekli = [0, 1, 2].map((k) => h.toplam[k] + h.kar[k]);
      h.basi = [0, 1, 2].map((k) => (h.kat[k] === 0 ? 0 : h.toplam[k] / h.kat[k]));
      h.tot = {};
      ['personel', 'norm', 'genel', 'mahsup', 'duzeltme', 'toplam', 'kar', 'gerekli', 'kat', 'esd'].forEach((k) => { h.tot[k] = sum(h[k]); });
      h.tot.basi = h.tot.kat === 0 ? 0 : h.tot.toplam / h.tot.kat;
      havuz[kal] = h;
    });
    R.derived.digerToplam = digerG; R.derived.digerGiderToplam = digerGiderT; R.derived.digerGelir = digerSatir;
    const hTop = [0, 1, 2].map((k) => KAL.reduce((s, kal) => s + havuz[kal].personel[k] + havuz[kal].norm[k] + havuz[kal].genel[k] + havuz[kal].duzeltme[k], 0));
    havuz.toplamTum = hTop; havuz.toplamTumE = sum(hTop); havuz.fark0 = sum(hTop) - igTop.giderToplam;
    R.havuz = havuz;

    // ------------------------------------------------------------------ ücret motoru: sınıf bazında
    const yuv = Math.max(1, N(P.yuvarlama));
    const ilan = S.ucret.ilan; let karar = S.ucret.karar;
    const tefe = N(P.tefeTufe);
    const ref = (i, col) => (i === 0 || M[i].C === 1) ? N(ilan[i][col]) : N(ilan[i - 1][col]);
    M.forEach((o, i) => {
      const k = o.kIdx;
      o.J = N(ilan[i][0]);
      const rE = ref(i, 0);
      o.K = rE === 0 ? 0 : rounddown(rE * (1 + tefe * (o.C === 1 ? N(P.mebGiris) : N(P.mebDevam))));
      o.L = (k >= 0 && havuz['Eğitim'].esd[k] !== 0) ? havuz['Eğitim'].gerekli[k] * (1 + kdv) / havuz['Eğitim'].esd[k] : 0;
      o.T = N(ilan[i][1]);
      const rT = ref(i, 1);
      o.U = rT === 0 ? 0 : rounddown(rT * (1 + tefe * N(P.mebDiger)));
      o.M_ = (o.K > 0 && o.U > 0) ? o.K + o.U : 1e12;
    });
    // MEB tavanı aşılamaz:
    // tek paket kipinde 3.3 Karar'a elle yazılan (ya da “Plana uygula” ile yazılan) eğitim, etüt, takviye ve
    // kitap fiyatı, geçen yıl ilan fiyatı olan kalemde kendi tavanına indirilir. Yemek serbesttir; tavanı olmayan (geçen yıl 0) kalem sınırsız.
    // Excel başvurusu ('kademe') eski kuralla kalır.
    R.tavanKirpilan = [];
    if (takKisit) {
      const KAL_AD = ['eğitim', 'etüt', 'takviye', null, 'kitap-kırtasiye'];
      const tvD = (r) => (r === 0 ? 0 : rounddown(r * (1 + tefe * N(P.mebDiger))));
      karar = karar.map((kr, i) => {
        const o = M[i];
        if (!o) return kr;
        const tv = [o.K, o.U, tvD(N(ilan[i][2])), 0, tvD(ref(i, 4))];
        return kr.map((v, c) => {
          if (blank(v) || !(tv[c] > 0) || N(v) <= tv[c]) return v;
          R.tavanKirpilan.push({ i, sinif: o.A, c, kalem: KAL_AD[c], yazilan: N(v), tavan: tv[c] });
          return tv[c];
        });
      });
    }
    M.forEach((o) => {
      const same = M.filter((x) => x.B === o.B);
      const minM = Math.min.apply(null, same.map((x) => x.M_));
      o.N = o.L <= 0 ? 0 : Math.min(ceiling(o.L, yuv), minM);
      o.O = o.N <= 0 ? 0 : (o.K > 0 ? Math.min(o.N, o.K) : o.N);
      o.P = o.L <= 0 ? '' : ((o.K > 0 && o.N < ceiling(o.L, yuv)) ? 'TAVAN SINIRLI' : (o.K === 0 ? 'Tavan yok' : (o.N > o.K ? 'Etüt ile tamamlanır' : 'Uygun')));
      if (yeniKural) {
        o.O = o.K > 0 ? o.K : (o.L <= 0 ? 0 : ceiling(o.L, yuv)); o.N = o.O + o.U; o.P = o.O <= 0 ? '' : (o.K > 0 ? 'Tavandan' : 'Tavan yok (maliyet + kâr)');
        // “Kademe içinde aynı fiyat” (P.kademeAyni = 1): kademenin ortak eğitim + etüt tutarı, öğrencisi olan sınıfların
        // en düşük (eğitim tavanı + etüt tavanı) toplamıdır; eğitim kendi tavanını, etüt kendi tavanını aşmaz. Tavanı olmayan sınıf ortak tutarı alır.
        o.ortakKademe = 0;
        if (N(P.kademeAyni) === 1) {
          const tv = M.filter((x) => x.B === o.B && x.D > 0 && x.K > 0).map((x) => x.K + x.U);
          if (tv.length) {
            const T = Math.min.apply(null, tv);
            o.ortakKademe = T; o.O = o.K > 0 ? Math.min(o.K, T) : T; o.N = T;
            o.P = o.K > 0 ? (o.O >= o.K ? 'Tavandan' : 'Kademe ortak tutarı (tavan altı)') : 'Kademe ortak tutarı (tavan yok)';
          }
        }
      }
    });
    M.forEach((o, i) => {
      const kar = karar[i];
      o.Q = blank(kar[0]) ? '' : N(kar[0]);
      o.R = o.Q !== '' ? o.Q : o.O;
      o.V = o.N <= 0 ? 0 : (o.U > 0 ? Math.min(Math.max(0, o.N - o.R), o.U) : Math.max(0, o.N - o.R));
      o.W = o.L <= 0 ? '' : (o.N < ceiling(o.L, yuv) ? 'TAVAN SINIRLI' : (o.V > 0 ? 'Eğitim tavanını tamamlar' : 'Eğitim yeterli'));
      if (yeniKural) {
        o.V = o.U; o.W = o.U > 0 ? 'Tavandan' : 'Geçen yıl etüt yok';
        if (o.ortakKademe > 0 && o.U > 0) { o.V = Math.min(o.U, Math.max(0, o.ortakKademe - o.R)); o.W = o.V >= o.U ? 'Tavandan' : 'Kademe ortak tutarına tamamlar'; }
      }
      o.X = blank(kar[1]) ? '' : N(kar[1]);
      o.Y = o.X !== '' ? o.X : o.V;
      const et = S.ogr[i].etutAlan;
      o.E = !blank(et) ? N(et) : (o.Y > 0 ? o.D : 0);
      o.S = Math.max(0, o.E - N(S.ogr[i].muaf)) * o.GS;
      // takviye
      o.AA = N(ilan[i][2]);
      // takviyenin MEB tavanı tek paket kipinde 8. sınıfın KENDİ geçen yıl takviye fiyatından
      // (devam sınıfı kuralının – bir alt sınıfın fiyatı – istisnası)
      const rA = takKisit ? N(ilan[i][2]) : ref(i, 2);
      o.AB = rA === 0 ? 0 : rounddown(rA * (1 + tefe * N(P.mebDiger)));
      const k = o.kIdx, ht = havuz['Takviye Ders'];
      o.AC = (k >= 0 && ht.esd[k] !== 0) ? ht.gerekli[k] * (1 + kdvTak) / ht.esd[k] : 0;
      o.AD = o.AC <= 0 ? 0 : (o.AB > 0 ? Math.min(ceiling(o.AC, yuv), o.AB) : ceiling(o.AC, yuv));
      o.AE = o.AC <= 0 ? '' : (o.AB === 0 ? 'Tavan yok' : (ceiling(o.AC, yuv) > o.AB ? 'TAVAN SINIRLI' : 'Uygun'));
      if (yeniKural && o.AB > 0 && (o.F > 0 || o.AC > 0)) { o.AD = o.AB; o.AE = 'Tavandan'; }
      o.AF = blank(kar[2]) ? '' : N(kar[2]);
      o.AG = o.AF !== '' ? o.AF : o.AD;
      // kitap
      o.AQ = N(ilan[i][4]);
      const rQ = ref(i, 4);
      o.AR = rQ === 0 ? 0 : rounddown(rQ * (1 + tefe * N(P.mebDiger)));
      const hk = havuz['Kitap-Kırtasiye'];
      o.AS = (k >= 0 && hk.esd[k] !== 0) ? hk.gerekli[k] * (1 + kdvKitap) / hk.esd[k] : 0;
      o.AT = o.AS <= 0 ? 0 : (o.AR > 0 ? Math.min(ceiling(o.AS, yuv), o.AR) : ceiling(o.AS, yuv));
      o.AU = o.AS <= 0 ? '' : (o.AR === 0 ? 'Tavan yok' : (ceiling(o.AS, yuv) > o.AR ? 'TAVAN SINIRLI' : 'Uygun'));
      o.AV = blank(kar[4]) ? '' : N(kar[4]);
      o.AW = o.AV !== '' ? o.AV : o.AT;
      // Kitap uygulama oranı (Veli listesinde “Yalnız ilan
      // fiyatı”): tek paket kipinde oran yazılıysa ilan fiyatı (AW) kendi MEB tavanı (tavan yoksa maliyetten), gelir uygulama fiyatından
      // (AWu = ilan × oran). Oran boşken de ilan tavan (listede MEB tavanı, gelecek yılın tavanı
      // korunur), uygulama maliyet + kârdan (AT, ilanı aşmaz). 3.3 Karar'daki kitap hücresi ilandır. Uygulama fiyatı sütunu:
      // sınıfa yazılan tutar orandan ve maliyetten önce gelir, ilanı aşamaz; boşsa oran, o da boşsa maliyet + kâr (ilanı aşmaz).
      if (takKisit) {
        if (o.AV === '' && o.AR > 0) o.AW = o.AR;
        const uy = kitapUyg[i];
        o.AWy = blank(uy) ? '' : N(uy);
        if (o.AWy !== '' && o.AWy > o.AW) R.kitapUygKirpilan.push({ i, sinif: o.A, yazilan: o.AWy, ilan: o.AW });
        o.AWu = o.AWy !== '' ? Math.min(o.AWy, o.AW) : (kitapOran !== null ? Math.round(o.AW * kitapOran * 100) / 100 : Math.min(o.AT, o.AW));
      } else o.AWu = o.AW;
      o.BB = (o.R * o.I + o.Y * o.S) / (1 + kdv);
      o.BC = o.AG * o.Z / (1 + kdvTak);
      o.BE = o.AWu * o.AP / (1 + kdvKitap);
    });
    // ------------------------------------------------------------------ fiyat politikası: tek paket fiyat
    // Gruplar: Anaokulu / İlkokul + Ortaokul (seçenek: Ortaokul ayrı). Grup başına tek paket (Eğitim + Etüt + Yemek):
    // elle girilen tutar ya da maliyet + hedef kârı (indirimler düştükten sonra) karşılayan en düşük tutar.
    // Yemek tabanı: grubun yemek maliyeti + yemek kârı (öğrenci başı, KDV dahil); yemek bunun altına inmez.
    // Sınıfta: Eğitim kendi tavanından (paket − yemek tabanını aşamaz) → Etüt, Eğitim + Etüt'ü kademenin ortak tutarına
    // tamamlar (ortak tutar = paket − yemek tabanı ile KADEMEDEKİ en düşük Eğitim + Etüt tavanından küçük olanı; etüt kendi
    // tavanını aşmaz) → Yemek = paket − eğitim − etüt. "Karar" sütununa elle yazılan fiyat her zaman önce gelir.
    // Ortak tutar kademe bazındadır: İlkokul + Ortaokul tek grupta da ortaokulun tavanı ilkokulun etüdünü düşürmez;
    // paket aynı kalır, aradaki fark yemeğe yansır (yemek = paket − eğitim − etüt).
    // 'doldur' kuralında etüt ortak tutara tamamlanmaz – aşağıdaki “önce etüt dolsun” kuralı (etutDoldur); ortak tutar (Tof) yalnız eğitim
    // tavanı olmayan sınıfın eğitiminde ve gösterimde kullanılır.
    const paketModu = P.fiyatKurali === 'paket';
    const sumNet = (key, k) => sum(M.map((o) => (o.kIdx === k ? o[key] : 0)));
    const PAKET_GRUP = [['A', 'Anaokulu', [0]], ['IO', 'İlkokul ve Ortaokul', [1, 2]], ['I', 'İlkokul', [1]], ['O', 'Ortaokul', [2]]];
    const paketGrup = (k) => (k === 0 ? 'A' : (k < 0 ? null : (N(P.ortaokulAyri) ? (k === 1 ? 'I' : 'O') : 'IO')));
    // Kademe başı farkı (boşsa bugünkü hesap aynen): giriş sınıflarında (1. ve 5. sınıf; Anaokulu grubunda
    // uygulanmaz) paket, grubun paketinden f kadar yüksek olabilir. Fark önce eğitime (kendi MEB tavanına kadar – giriş sınıfı katsayısı),
    // sonra etüde (kendi tavanına kadar) eklenir; yemek grubun öbür sınıflarıyla aynı kalır. Tavan yetmezse fark kendiliğinden küçülür.
    // Etüt ücreti – “önce etüt dolsun” (etutKurali 'doldur'):
    // her sınıfta etüt = paket − eğitim − yemek tabanı, kendi MEB tavanını aşmaz; geçen yıl etüdü boş / 0 olan sınıfta tavan yok sayılır
    // (eskiden: 'tavan' 0 yazıyordu, 'ortak' kademedeki en düşük tavana bağlıyordu). Yemek her sınıfta tabanda kalır; yalnız etüt tavanı yetmeyen sınıfta paket aynı kalır, fark o
    // sınıfın yemeğine eklenir. Eğitim tavanı olmayan sınıf (K = 0) eskisi gibi kademenin ortak tutarını alır.
    const etutDoldur = (o, kalan) => (o.U > 0 ? Math.min(o.U, Math.max(0, kalan)) : Math.max(0, kalan));
    // Etüt ücreti seçimi:
    //  'tavan'  (varsayılan) Her sınıfta kendi MEB tavanından: eğitim kendi tavanından, etüt kendi tavanından (tavan kaybolmaz); paket aynı,
    //           yemek = paket − eğitim − etüt (yemek tabanın altına inebilir – uyarı). Geçen yıl etüdü 0 olan
    //           (tavansız) sınıfta etüt 0'dan başlar, yalnız yemek sınırını aşan kısmı alır.
    //  'doldur' Önce etüt dolsun: etüt = paket − eğitim − yemek tabanı, kendi tavanını aşmaz.
    //  'ortak'  Kademenin ortak tutarına tamamlar.
    const etK = ['tavan', 'doldur', 'ortak'].indexOf(P.etutKurali) >= 0 ? P.etutKurali : 'tavan';
    const etutHesap = (o, R0, Pg, ust, Tg) => (etK === 'tavan' ? (o.U > 0 ? Math.min(o.U, Math.max(0, Pg - R0)) : 0)
      : (etK === 'ortak' ? (o.U > 0 ? Math.min(Math.max(0, Tg - R0), o.U) : Math.max(0, Tg - R0)) : etutDoldur(o, ust - R0)));
    // Yemek sınırı
    // (“Artış + 30 puan”: ilk 4 ay bütçe yılı enflasyonu, sonraki 8 ay sonraki yıl enflasyonu): sınır = geçen yıl ilan yemek fiyatı ×
    // (1 + 4/12 × enflasyon + 8/12 × sonraki yıl enflasyonu + 0,30). Geçen yıl yemeği boş / 0 olan sınıfta sınır yok. Sınırı aşan kısım geçen
    // yıl etüdü 0 olan (tavansız) etüde eklenir; tavansız etüt yoksa yemek sınırı mecburen aşar, uyarı yazılır. Elle yazılan yemeğe / etüde dokunulmaz.
    const enf1 = N(P.enflasyon), enf2 = blank(P.enflasyon2) ? enf1 : N(P.enflasyon2);
    const yemekSinirOran = 4 / 12 * enf1 + 8 / 12 * enf2 + 0.3;     // gider endeksine bağlanmaz
    const yemekSinir = (i) => (N(ilan[i][3]) > 0 ? rounddown(N(ilan[i][3]) * (1 + yemekSinirOran)) : 0);
    const paketDagit = (o, i, Pg, Tg, yt, f, ys) => {
      const kar = karar[i], ust = Math.max(0, Pg - yt);
      const egO = Pg <= 0 ? 0 : (o.K > 0 ? Math.min(o.K, etK === 'tavan' ? Pg : ust) : Tg);
      const Rr = blank(kar[0]) ? egO : N(kar[0]);
      const etO = Pg <= 0 ? 0 : etutHesap(o, Rr, Pg, ust, Tg);
      const Yy = blank(kar[1]) ? etO : N(kar[1]);
      let yemO = Math.max(0, Pg - Rr - Yy);
      let R2 = Rr, Y2 = Yy;
      if (f > 0 && Pg > 0) {
        if (blank(kar[0])) R2 = Math.max(Rr, o.K > 0 ? Math.min(o.K, (etK === 'tavan' ? Pg : ust) + f) : Tg + f);
        if (blank(kar[1])) Y2 = Math.max(Yy, etutHesap(o, R2, Pg + f, ust + f, Tg + f));
        if (R2 + Y2 < Rr + Yy) { R2 = Rr; Y2 = Yy; }
      }
      const fark = R2 + Y2 - Rr - Yy;
      const YL = yemekSinir(i);
      let sinirAktar = 0, sinirAsim = false, sabit = false;
      if (ys && Pg > 0 && blank(kar[3]) && N(ilan[i][3]) > 0) { yemO = N(ilan[i][3]); sabit = true; }   // “Hedef aşılırsa yemeğe artış yapılmaz”
      else if (Pg > 0 && YL > 0 && yemO > YL && blank(kar[3])) {
        if (blank(kar[1]) && o.U === 0) { sinirAktar = yemO - YL; Y2 += sinirAktar; yemO = YL; } else sinirAsim = true;
      }
      const AOo = blank(kar[3]) ? yemO : N(kar[3]);
      const et = S.ogr[i].etutAlan, Ee = !blank(et) ? N(et) : (Y2 > 0 ? o.D : 0);
      const Ss = Math.max(0, Ee - N(S.ogr[i].muaf)) * o.GS;
      return { egO, R: R2, etO, Y: Y2, E: Ee, S: Ss, yemO, AO: AOo, fark, YL, sinirAktar, sinirAsim, sabit,
               net: (R2 * o.I + Y2 * Ss) / (1 + kdv) + AOo * o.AH / (1 + kdvYem) };
    };
    const paket = { aktif: paketModu, gruplar: [], g: {} };
    if (paketModu) {
      const elle = P.paketElle || {};
      PAKET_GRUP.forEach(([id, ad, kad]) => {
        const uyeler = M.map((o, i) => [o, i]).filter(([o]) => paketGrup(o.kIdx) === id);
        if (!uyeler.length) return;
        const kfIst = id === 'A' ? 0 : Math.max(0, N((P.kademeFark || {})[id]));
        const kf = (o) => (o.C === 1 ? kfIst : 0);
        const ogr = sum(uyeler.map(([o]) => o.D));
        const minKU = kad.map((k) => Math.min.apply(null, uyeler.filter(([o]) => o.kIdx === k).map(([o]) => o.M_)));   // kademe başına
        const esdY = sum(kad.map((k) => havuz['Yemek'].esd[k]));
        const yt = esdY > 0 ? ceiling(sum(kad.map((k) => havuz['Yemek'].gerekli[k])) * (1 + kdvYem) / esdY, yuv) : 0;
        const Tof = (Pg, k) => Math.max(0, Math.min(Pg - yt, minKU[kad.indexOf(k)]));
        const gelir = (Pg) => sum(uyeler.map(([o, i]) => paketDagit(o, i, Pg, Tof(Pg, o.kIdx), yt, kf(o)).net));
        const gerekli = sum(kad.map((k) => havuz['Eğitim'].gerekli[k] + havuz['Yemek'].gerekli[k]
          + (havuz['Takviye Ders'].gerekli[k] - sumNet('BC', k)) + (havuz['Kitap-Kırtasiye'].gerekli[k] - sumNet('BE', k))));   // kâr nereden gelirse gelsin (takviye / kitap fazlası paketi düşürür)
        // otomatik paket: gelir(P) ≥ gerekli olan en düşük P (gelir P'ye göre artan), yuvarlama adımına yukarı yuvarlanır
        let oto = 0, ulasilamaz = false;
        if (gerekli > 0 && ogr > 0) {
          let lo = 0, hi = 1000, n = 0;
          while (gelir(hi) < gerekli && n < 60) { lo = hi; hi *= 2; n++; }
          // Karar fiyatları elle yazılmışsa gelir paketle artmaz ve maliyete ulaşılamayabilir: önceden arama sınırı (1000 × 2^60 TL) paket olarak
          // ekrana çıkardı. Bu yüzden paket, bu fiyatlarla ulaşılabilen en yüksek
          // gelirin en küçük paketidir (ve en az elle yazılan eğitim + etüt + yemek toplamı); uyarı hangi sınıfların karar fiyatı olduğunu söyler.
          const hedefG = gelir(hi) < gerekli ? (ulasilamaz = true, gelir(hi) - 0.5) : gerekli;
          if (ulasilamaz) lo = 0;
          for (let t = 0; t < 80; t++) { const m = (lo + hi) / 2; if (gelir(m) >= hedefG) hi = m; else lo = m; }
          oto = ceiling(hi, yuv);
          if (ulasilamaz) oto = Math.max(oto, ...uyeler.map(([, i]) => [0, 1, 3].reduce((a, c) => a + (blank(karar[i][c]) ? 0 : N(karar[i][c])), 0)));
        }
        const elleV = blank(elle[id]) ? null : N(elle[id]);
        // Paketin alt sınırı (yemek, geçen yıl ilan edilen yemek fiyatının altına inmez):
        // “Her sınıfta kendi MEB tavanından” kuralında eğitim ve etüt tavanda kalır, paket küçülünce tavanı yüksek sınıfta yemek düşer; paket,
        // geçen yıl yemek fiyatı olan her sınıfta yemeği o fiyatta tutan en küçük tutarın altına inmez (geçen yıl yemeği 0 olan sınıfta sınır yok).
        // Bu sınıra varılırsa hedef kâr aşılır; fazla kâr kalır, kurum isterse karar sayfasındaki yerleri düşürerek fiyatı dengeler.
        let altSinir = 0, hedefAsildi = false;
        if (etK === 'tavan') {
          // eğitim tavanı bulunamayan sınıf (geçen yıl eğitim ücreti boş) kademede tutar sınırı da yoksa paketin bütününü alır; yemeği hiçbir pakette
          // geçen yıl fiyatına çıkmaz, arama 1 trilyon TL'de duruyordu (V.1.2)
          const sinirsiz = (o, i) => o.K === 0 && blank(karar[i][0]) && minKU[kad.indexOf(o.kIdx)] >= 1e12;
          const bag = uyeler.filter(([o, i]) => o.D > 0 && blank(karar[i][3]) && N(ilan[i][3]) > 0 && !sinirsiz(o, i));
          const yeter = (Pg) => bag.every(([o, i]) => paketDagit(o, i, Pg, Tof(Pg, o.kIdx), yt, kf(o)).yemO >= N(ilan[i][3]) - 0.005);
          if (bag.length) {
            let lo = 0, hi = 1000, n = 0;
            while (!yeter(hi) && n < 60) { lo = hi; hi *= 2; n++; }
            for (let t = 0; t < 80; t++) { const m = (lo + hi) / 2; if (yeter(m)) hi = m; else lo = m; }
            altSinir = ceiling(hi, yuv);
          }
          if (elleV === null && altSinir > oto) hedefAsildi = true;
        }
        const ys = hedefAsildi && N(P.yemekArtisYok) === 1;
        const Pg = elleV !== null ? elleV : Math.max(oto, altSinir);
        const ortakKademe = kad.filter((k) => uyeler.some(([o]) => o.kIdx === k)).map((k) => ({ kademe: KADEME[k], ortak: Tof(Pg, k) }));
        const Tg = Math.min.apply(null, ortakKademe.map((x) => x.ortak));   // gösterim için en düşük (tek kademede o kademeninki)
        const yemekler = [], kfSinif = [], sinirAsan = [], tabanAlti = [];
        uyeler.forEach(([o, i]) => {
          const Tk = Tof(Pg, o.kIdx), a = paketDagit(o, i, Pg, Tk, yt, kf(o), ys);
          if (kf(o) > 0) kfSinif.push({ sinif: o.A, istenen: kf(o), uygulanan: a.fark });
          o.kademeFark = a.fark;
          o.paketGrup = id; o.paket = a.sabit ? a.R + a.Y + a.AO : Pg + a.fark; o.N = Tk; o.O = a.egO; o.Q = blank(karar[i][0]) ? '' : N(karar[i][0]); o.R = a.R;
          o.V = a.etO; o.X = blank(karar[i][1]) ? '' : N(karar[i][1]); o.Y = a.Y; o.E = a.E; o.S = a.S;
          o.paketYemek = a.yemO; o.paketAO = a.AO; o.yemekSinir = a.YL; o.yemekSinirAktar = a.sinirAktar; o.yemekSinirAsim = a.sinirAsim;
          if (a.sinirAsim && o.D > 0) sinirAsan.push(`${o.A} (yemek ${Math.round(a.yemO).toLocaleString('tr-TR')} TL, sınır ${a.YL.toLocaleString('tr-TR')} TL)`);
          if (o.D > 0 && blank(karar[i][3]) && Pg > 0 && a.yemO < yt) tabanAlti.push(o.A);
          o.P = Pg <= 0 ? '' : (o.K === 0 ? 'Tavan yok' : (o.R >= o.K ? 'Tavandan' : (blank(karar[i][0]) ? 'Paket yetiyor (tavan altı)' : 'Tavanın altında (karar)')));
          o.W = Pg <= 0 ? '' : (!blank(karar[i][1]) ? 'Karar (elle)' : a.sinirAktar > 0 ? 'Yemek sınırını aşan kısım etüde' : (o.Y <= 0 ? (etK === 'tavan' && o.U === 0 ? 'Tavan yok (geçen yıl etüt yok)' : 'Gerek yok (eğitim yeterli)')
            : (o.U === 0 ? 'Paketten tamamlar (tavan yok)' : (o.Y >= o.U && o.R + o.Y < Math.max(0, Pg - yt) + a.fark ? 'Tavan yetmiyor, fark yemeğe' : (o.Y >= o.U ? 'Tavandan' : 'Paketten tamamlar')))));
          o.BB = (o.R * o.I + o.Y * o.S) / (1 + kdv);
          o.tavanKalan = o.K > 0 ? Math.max(0, o.K - o.R) : 0;                                // öğrenci başı kullanılmayan eğitim tavanı
          o.gelecekEtki = o.tavanKalan * (1 + tefe * N(P.mebDevam)) * o.D;                   // gelecek yılın tavanına toplam etkisi
          if (o.D > 0) yemekler.push(a.AO);
        });
        const yemekMaliyet = sum(kad.map((k) => havuz['Yemek'].toplam[k])) / Math.max(1, sum(kad.map((k) => havuz['Yemek'].kat[k]))) * (1 + kdvYem);
        const yMin = yemekler.length ? Math.min.apply(null, yemekler) : 0, yMax = yemekler.length ? Math.max.apply(null, yemekler) : 0;
        const uyari = [];
        if (ulasilamaz && elleV === null) {
          const ks = uyeler.filter(([, i]) => [0, 1, 3].some((c) => !blank(karar[i][c]))).map(([o]) => o.A);
          uyari.push(`Paket maliyeti karşılayamıyor: ${ks.length ? ks.join(', ') + ' sınıflarında ' : ''}3.3 Karar satırına elle yazılan fiyatlar (eğitim / etüt / yemek) geliri sabitliyor; paket ne olursa olsun gelir artmıyor. 3.3 Karar'daki etüt / yemek kutularını boşaltın ya da paketi elle yazın. Gösterilen paket, bu fiyatlarla ulaşılan en yüksek gelirin paketidir.`);
        }
        if (yemekMaliyet > 0 && yemekler.length && (yMin < yemekMaliyet * 0.5 || yMax > yemekMaliyet * 2)) uyari.push('Yemek fiyatı gerçek yemek maliyetinden çok uzak (yarısının altında ya da iki katının üstünde).');
        if (Pg > 0 && Pg < yt) uyari.push('Paket, yemek maliyetini bile karşılamıyor.');
        if (hedefAsildi) uyari.push(ys ? `Hedef kâr aşıldı: “Hedef aşılırsa yemeğe artış yapılmaz” seçili – yemek her sınıfta geçen yıl fiyatında kaldı; paket sınıftan sınıfa değişebilir.`
          : `Hedef kâr aşıldı: paket, yemeği geçen yıl fiyatının altına düşürmeyen en küçük tutarda (${altSinir.toLocaleString('tr-TR')} TL; hedef kâr için ${oto.toLocaleString('tr-TR')} TL yeterdi). Fazla kâr kalır; isterseniz 3.3 Karar'daki fiyatları düşürerek dengeleyin.`);
        if (sinirAsan.length) uyari.push(`Yemek sınırı aşıldı (geçen yıl yemek × (1 + %${(yemekSinirOran * 100).toLocaleString('tr-TR', { maximumFractionDigits: 1 })}); sınırı aşan kısım geçen yıl etüdü olmayan sınıfta etüde eklenir, bu sınıflarda böyle bir etüt yok): ${sinirAsan.join(', ')}.`);
        if (etK === 'tavan' && tabanAlti.length) uyari.push(`Yemek tabanın (maliyet + kâr) altında: ${tabanAlti.join(', ')} – eğitim ve etüt tavanda, paket aynı; kâr okul genelinde aranır.`);
        if (Pg > 0) kfSinif.filter((x) => x.uygulanan < x.istenen - 0.5).forEach((x) => uyari.push(`${x.sinif}: kademe başı farkı MEB tavanı nedeniyle ${Math.round(x.uygulanan).toLocaleString('tr-TR')} TL'ye indi.`));
        paket.gruplar.push({
          id, ad, kademeler: kad.map((k) => KADEME[k]), ogr, paket: Pg, yemekSinirOran, altSinir, hedefAsildi, yemekSabit: ys, kademeFark: kfIst, kademeFarkSinif: kfSinif, otomatik: oto, elle: elleV !== null, ortak: Tg, ortakKademe, ustTutar: Math.max(0, Pg - yt), yemekTaban: yt, gerekli, gelir: gelir(Pg),
          yemekMin: yMin, yemekMax: yMax, yemekMaliyet, gelecekEtki: sum(uyeler.map(([o]) => o.gelecekEtki)),
          maliyet: kad.map((k) => { const n = sum(M.filter((o) => o.kIdx === k).map((o) => o.D)); return { kademe: KADEME[k], ogr: n, maliyetOgr: n > 0 ? (havuz['Eğitim'].toplam[k] + havuz['Yemek'].toplam[k]) / n : 0, gerekliOgr: n > 0 ? (havuz['Eğitim'].gerekli[k] + havuz['Yemek'].gerekli[k]) / n : 0 }; }),
          uyari,
        });
      });
    }
    paket.gruplar.forEach((x) => { paket.g[x.id] = x; });
    paket.gelecekEtki = sum(paket.gruplar.map((x) => x.gelecekEtki));
    R.paket = paket;
    // yemek: okul geneli tek ücret; diğer kalemlerin kalan açıkları eklenir
    let defs = 0;
    for (let k = 0; k < 3; k++) {
      defs += Math.max(0, havuz['Eğitim'].gerekli[k] - sumNet('BB', k));
      defs += Math.max(0, havuz['Takviye Ders'].gerekli[k] - sumNet('BC', k));
      defs += Math.max(0, havuz['Kitap-Kırtasiye'].gerekli[k] - sumNet('BE', k));
    }
    const esdY = sum(havuz['Yemek'].esd), gerY = sum(havuz['Yemek'].gerekli);
    const yemekGerekli = esdY === 0 ? 0 : (gerY + defs) * (1 + kdvYem) / esdY;
    M.forEach((o, i) => {
      o.AI = N(ilan[i][3]); o.AJ = 0;
      const pk = paketModu && o.paketGrup;
      o.AK = pk ? o.paketYemek : yemekGerekli;
      o.AL = pk ? o.paketYemek : (o.AK <= 0 ? 0 : ceiling(o.AK, yuv));
      o.AM = pk ? (o.paket > 0 ? 'Paketten kalan' : '') : (o.AK <= 0 ? '' : 'Serbest');
      if (yeniKural) {     // yemek: geçen yıl fiyatı × (1 + enflasyon); geçen yıl fiyatı yoksa maliyet + kâr (okul geneli)
        const yv = o.AI > 0 ? Math.round(o.AI * (1 + enf1) / yuv) * yuv : (esdY === 0 ? 0 : ceiling(gerY * (1 + kdvYem) / esdY, yuv));
        o.AK = yv; o.AL = yv; o.AM = yv <= 0 ? '' : (o.AI > 0 ? 'Geçen yıl + enflasyon' : 'Maliyet + kâr');
        o.yemekSinir = yemekSinir(i);                                                        // geçen yıl yemek × (1 + enflasyon ortalaması + 30 puan)
        o.tavanKalan = o.K > 0 ? Math.max(0, o.K - o.R) : 0;                                 // öğrenci başı kullanılmayan eğitim tavanı
        o.gelecekEtki = o.tavanKalan * (1 + tefe * N(P.mebDevam)) * o.D;                    // gelecek yılın tavanına toplam etkisi
      }
      o.AN = blank(karar[i][3]) ? '' : N(karar[i][3]);
      o.AO = o.AN !== '' ? o.AN : o.AL;
      if (yeniKural) o.yemekSinirAsim = o.yemekSinir > 0 && o.AO > o.yemekSinir;
      o.BD = o.AO * o.AH / (1 + kdvYem);
      o.AX = o.R + o.Y + o.AO + o.AW;
      o.AY = o.J + o.T + o.AI + o.AQ;
      o.AZ = o.AY === 0 ? '' : o.AX / o.AY - 1;
      o.BA = o.R * o.D + o.Y * o.E + o.AG * o.F + o.AO * o.D + o.AWu * o.D;   // kitap: uygulama fiyatı (ilan − uygulama farkı indirim sayılmaz)
      o.BF = o.BB + o.BC + o.BD + o.BE;
      o.BG = o.BA - (o.BB * (1 + kdv) + o.BC * (1 + kdvTak) + o.BD * (1 + kdvYem) + o.BE * (1 + kdvKitap));
      o.BH = o.BB * kdv + o.BC * kdvTak + o.BD * kdvYem + o.BE * kdvKitap;
    });
    const mTop = {};
    ['D', 'E', 'F', 'I', 'S', 'Z', 'AH', 'AP', 'BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH'].forEach((k) => { mTop[k] = sum(M.map((o) => o[k])); });
    R.motor = M; R.motorTop = mTop; R.fiyatKurali = yeniKural ? 'mebbis' : (paketModu ? 'paket' : 'kademe'); R.kararEtkin = karar;
    // Öğrenci başı yemek maliyeti (KDV dahil; kademe bazında) – ücret kısayolunda yemeğin inebileceği taban
    R.yemekMaliyet = [0, 1, 2].map((k) => (havuz['Yemek'].kat[k] > 0 ? (havuz['Yemek'].personel[k] + havuz['Yemek'].norm[k] + havuz['Yemek'].genel[k]) / havuz['Yemek'].kat[k] * (1 + kdvYem) : 0));
    // İndirimlerin dökümü (KDV dahil, yıllık). Tahsil katsayısının (o.G / o.H) çarpanları sırayla
    // açılır: muaf → erken kayıt (dönem) → sadakat (yalnız yenileyen; eğitim + etüt) → kardeş / burs / personel / idari → peşin. Toplam = mTop.BG.
    {
      const dk = { muaf: 0, donemYen: 0, donemYeni: 0, sadakat: 0, kardes: 0, burs: 0, personel: 0, idari: 0, pesin: 0, yenOgr: 0, yeniOgr: 0 };
      M.forEach((o, i) => {
        const r = S.ogr[i], Rr = o.D; if (!(Rr > 0)) return;
        const IO = indirimOran(S, i), don = IO.donem, sd = IO.sadakat;
        dk.yenOgr += sum(r.yen.map(N)); dk.yeniOgr += sum(r.yeni.map(N));
        const mf = N(r.muaf), kalan = Math.max(0, o.D - mf), eK = Math.max(0, o.E - mf);
        const bG = o.R * kalan, bT = o.Y * eK, bY = o.AO * kalan;                       // eğitim, etüt, yemek (muaf sonrası liste)
        const bD = o.AWu * kalan + o.AG * (o.D === 0 ? 0 : o.F * kalan / o.D);         // kitap + takviye
        dk.muaf += o.BA - bG - bT - bY - bD;
        let dy = 0, dn = 0, sk = 0, ys = 0;
        for (let j = 0; j < 5; j++) { dy += N(r.yen[j]) * don[j]; dn += N(r.yeni[j]) * don[j]; sk += N(r.yen[j]) * (1 - don[j]) * sd; ys += N(r.yen[j]) * sd; }
        const eE = blank(P.erkenEtut) ? true : N(P.erkenEtut) === 1, eY = N(P.erkenYemek) === 1;
        if (o.burs) {       // burs kuralı 'toplam': dönem / sadakat yalnız uygulandığı öğrencide, burs liste fiyatı üzerinden (bursHesap)
          const be = o.burs.e, bt = eE ? be : o.burs.t, pay = N(r.pesin) / Rr * IO.finansalOran, dY = eY ? bY : 0, bD_ = bY - dY * (dy + dn) / Rr + bD;
          const pE = N(r.personelCocuk) * IO.personelIndirim / Rr, iD = N(r.idariCocuk) * IO.idariIndirim / Rr, kY = P.indirimKurali === 'sinirla' ? Math.max(1, pE + iD) : 1;
          dk.donemYen += dY * dy / Rr; dk.donemYeni += dY * dn / Rr;
          [[bG, be], [bT, bt]].forEach(([b, x]) => {
            dk.donemYen += b * x.dYen; dk.donemYeni += b * x.dYeni; dk.sadakat += b * x.sad; dk.burs += b * x.burs;
            dk.kardes += b * x.kr; dk.personel += b * x.pe; dk.idari += b * x.id; dk.pesin += b * indPay(x.pay) * pay;
          });
          dk.personel += bD_ * pE / kY; dk.idari += bD_ * iD / kY; dk.pesin += bD_ * indPay(1 - pE - iD) * pay;
          return;
        }
        const dB = bG + (eE ? bT : 0) + (eY ? bY : 0);
        dk.donemYen += dB * dy / Rr; dk.donemYeni += dB * dn / Rr; dk.sadakat += (bG * sk + bT * (eE ? sk : ys)) / Rr;
        const aG = 1 - (dy + dn + sk) / Rr, aT = eE ? aG : 1 - ys / Rr, aY = eY ? 1 - (dy + dn) / Rr : 1;
        const kr = N(r.kardes) * IO.kardesIndirim / Rr, bu = N(r.burslu) * N(r.bursOran) / Rr, pe = N(r.personelCocuk) * IO.personelIndirim / Rr, id = N(r.idariCocuk) * IO.idariIndirim / Rr;
        const ps = N(r.pesin) / Rr * IO.finansalOran, bEa = bG * aG + bT * aT, bDa = bY * aY + bD;
        const sinirli = P.indirimKurali === 'sinirla', kE = sinirli ? Math.max(1, kr + bu + pe + id) : 1, kD = sinirli ? Math.max(1, pe + id) : 1;      // sınırlanınca paylar oranlanır
        dk.kardes += bEa * kr / kE; dk.burs += bEa * bu / kE; dk.personel += bEa * pe / kE + bDa * pe / kD; dk.idari += bEa * id / kE + bDa * id / kD;
        dk.pesin += bEa * indPay(1 - kr - bu - pe - id) * ps + bDa * indPay(1 - pe - id) * ps;
      });
      dk.toplam = dk.muaf + dk.donemYen + dk.donemYeni + dk.sadakat + dk.kardes + dk.burs + dk.personel + dk.idari + dk.pesin;
      dk.fark = dk.toplam - mTop.BG;
      R.indirimDokum = dk;
    }
    // ------------------------------------------------------------------ gelirle orantılı giderler (V.1.2; alanlar boşken hepsi 0)
    // Ayrılış: kademenin öğrencilerinin P.ayrilisOran kadarı P.ayrilisAy ayının sonunda ayrılır; izleyen ayların ücreti alınmaz / iade edilir
    // (Yönetmelik'teki %10 kesinti sayılmaz – temkinli), öğrenciyle değişen giderler (degisken; kitap-kırtasiye hariç, dönem başında verilir) azalır.
    // Tahsil edilemeyen: kalan tahsilatın (KDV dahil – KDV'si yine beyan edilir) payı. POS: kartla tahsil payı × komisyon.
    {
      const ay = AYLAR.indexOf(blank(P.ayrilisAy) ? 'Ocak' : P.ayrilisAy), m0 = ay < 0 ? 4 : (ay >= 8 ? ay - 8 : ay + 4), fp = faturaPay(S);
      const kalan = sum(fp.filter((x, m) => m > m0)), ao = [0, 1, 2].map((k) => (Array.isArray(P.ayrilisOran) ? Math.min(1, Math.max(0, N(P.ayrilisOran[k]))) : 0));
      const kade = (key, k) => sum(M.filter((o) => o.kIdx === k).map((o) => o[key]));
      const kayip = sum(ao.map((x, k) => x * kalan * kade('BF', k))), kayipKdv = sum(ao.map((x, k) => x * kalan * kade('BH', k)));
      const tasarruf = sum(igRows.map((o, i) => (o.tip === 'veri' && N(S.ig[i].degisken) > 0 && o.kalem !== 'Kitap-Kırtasiye' ? sum(ao.map((x, k) => x * kalan * o.J * N(S.ig[i].degisken) * o.pay[k])) : 0)));
      const oranT = Math.min(1, Math.max(0, N(P.tahsilKayip))), oranP = Math.max(0, N(P.posPay) * N(P.posOran)), taban = mTop.BF + mTop.BH - kayip - kayipKdv;
      const tahsil = oranT * taban, pos = oranP * (1 - oranT) * taban;
      R.ek = { m0, kalan, kayip, kayipKdv, tasarruf, ayrilis: kayip - tasarruf, tahsil, pos, oranT, oranP, fp, toplam: kayip - tasarruf + tahsil + pos };
      igTop.ek = R.ek.toplam; igTop.giderToplam += R.ek.toplam; igTop.isletmeGider += R.ek.toplam;
      havuz.kontrol = xround(havuz.fark0 - R.ek.toplam, 0); delete havuz.fark0;
    }
    // ------------------------------------------------------------------ kademe özeti ve duyarlılık
    const kd = {};
    const rowsK = [['Eğitim', 'BB'], ['Takviye Ders', 'BC'], ['Yemek', 'BD'], ['Kitap-Kırtasiye', 'BE']];
    kd.satir = rowsK.map(([kal, key]) => {
      const ger = havuz[kal].gerekli.slice(), uyg = [0, 1, 2].map((k) => sumNet(key, k));
      return { kal, gerekli: ger, uygulanan: uyg, fark: [0, 1, 2].map((k) => uyg[k] - ger[k]) };
    });
    kd.toplamFark = [0, 1, 2].map((k) => sum(kd.satir.map((s) => s.fark[k])));
    kd.karsilama = [0, 1, 2].map((k) => (hTop[k] === 0 ? 0 : sum(kd.satir.map((s) => s.uygulanan[k])) / hTop[k]));
    kd.karsilamaE = hTop.length && sum(hTop) !== 0 ? sum(kd.satir.map((s) => sum(s.uygulanan))) / sum(hTop) : 0;
    const katE = havuz['Eğitim'].kat;
    kd.ortUygulanan = [0, 1, 2].map((k) => (katE[k] === 0 ? 0 : sum(M.map((o) => (o.kIdx === k ? o.D * o.R : 0))) / katE[k]));
    const ortAll = sum(katE) === 0 ? 0 : sum(M.map((o) => o.D * o.R)) / sum(katE);
    kd.ortUygulananE = ortAll;
    const hE = havuz['Eğitim'], esdE = hE.esd;
    kd.gerekliEgitim = [0, 1, 2].map((k) => (esdE[k] === 0 ? 0 : hE.gerekli[k] * (1 + kdv) / esdE[k]));
    kd.gerekliEgitimE = sum(esdE) === 0 ? 0 : sum(hE.gerekli) * (1 + kdv) / sum(esdE);
    const dy = (f) => [0, 1, 2].map((k) => (esdE[k] === 0 ? 0 : f(k) * (1 + kdv) / esdE[k]));
    kd.duyarlilik = [
      { ad: 'Personel maaşlarında +1 puan ek artış', v: dy((k) => (hE.personel[k] - ekDers.kademe[k]) * 0.01 * (1 + N(P.hedefMarj))) },
      { ad: 'Genel işletme giderlerinde +%10', v: dy((k) => hE.genel[k] * 0.1 * (1 + N(P.hedefMarj))) },
      { ad: 'Öğrenci sayısı −%5 (giderler sabit kalırsa)', v: dy((k) => hE.gerekli[k] * (1 / 0.95 - 1)) },
      { ad: 'Hedef kâr marjı +1 puan', v: dy((k) => hE.toplam[k] * 0.01) },
      { ad: 'Norm kadro açığı kapatılmazsa (maliyetten düşer)', v: dy((k) => -hE.norm[k] * (1 + N(P.hedefMarj))) },
    ];
    R.kademe = kd;
    // kalem bazında gerçekleşen kâr – yalnız bilgi (tek oran; kalem kârı Sonuç'ta bilgi olarak görünür)
    R.kalemKar = rowsK.map(([kal, key]) => {
      const h = havuz[kal], gider = sum([0, 1, 2].map((k) => h.personel[k] + h.norm[k] + h.genel[k] + h.duzeltme[k])), gelir = mTop[key];
      return { kal, gider, gelir, kar: gelir - gider, oran: gider > 0 ? (gelir - gider) / gider : null };
    });

    // ------------------------------------------------------------------ özet
    const oz = {};
    oz.brut = mTop.BA; oz.indirim = -mTop.BG; oz.kdv = -mTop.BH; oz.netOgr = oz.brut + oz.indirim + oz.kdv;
    oz.diger = digerG; oz.topGelir = oz.netOgr + oz.diger;
    oz.personel = personelGider + ekDers.atolye; oz.normAcik = normAcikToplam; oz.isletme = igTop.isletmeGider; oz.topGider = oz.personel + oz.normAcik + oz.isletme;
    oz.vok = oz.topGelir - oz.topGider;
    oz.hedefVok = hE.kar.reduce((a, b) => a + b, 0) + havuz['Takviye Ders'].kar.reduce((a, b) => a + b, 0) + havuz['Yemek'].kar.reduce((a, b) => a + b, 0) + havuz['Kitap-Kırtasiye'].kar.reduce((a, b) => a + b, 0) + digerG * (1 - mahsupOran);
    oz.fark = oz.vok - oz.hedefVok;
    // Kurumlar vergisi matrahı: 253/254/255 alımları ücret hesabında ve vergi
    // öncesi kârda nakit olarak gider kalır (ücret değişmez); vergide yalnız amortisman indirilir (VUK md. 313/315). Matrah =
    // VÖK + bu yılın 25x alımları − bu alımların bu yılki amortismanı (normal yöntem, ilk yıl tam yıl) − önceki yıllarda alınanların
    // bu yılki amortismanı. Faydalı ömür boşsa VUK listesindeki varsayılan (253: 10, 254: 5, 255: 5 yıl).
    const amortSatir = [[46, 'amortOmur253', 10], [47, 'amortOmur254', 5], [48, 'amortOmur255', 5]].map(([r, k, v]) => {
      const alim = byRow[r] ? (byRow[r].J || 0) : 0, omur = blank(P[k]) || !(N(P[k]) > 0) ? v : N(P[k]);
      return { kod: byRow[r] ? byRow[r].kod : '', ad: byRow[r] ? byRow[r].ad : '', alim, omur, amort: alim / omur };
    });
    const kvd = { vok: oz.vok, alim: igTop.t25, amortYeni: sum(amortSatir.map((a) => a.amort)), amortOnceki: N(P.amortOnceki), satir: amortSatir };
    // Tahsil edilemeyen alacak (654): dava / icra açılmamış alacak kanunen kabul edilmeyen giderdir – gider görünür, vergi
    // tahminini düşürmez (P.tahsilKurali 'kkeg'; boş / 'kalsin' = önceki hesap)
    kvd.kkeg = P.tahsilKurali === 'kkeg' ? R.ek.tahsil : 0;
    kvd.matrah = kvd.vok + kvd.alim - kvd.amortYeni - kvd.amortOnceki + kvd.kkeg;
    kvd.vergi = Math.max(0, kvd.matrah * N(P.kvOrani) - N(P.kvMahsup));
    oz.kvDetay = kvd;
    oz.kv = -kvd.vergi;
    oz.vsk = oz.vok + oz.kv;
    oz.perOgr = (v) => (ogrToplam === 0 ? 0 : v / ogrToplam);
    // ücret önerisi tablosu
    oz.tablo = M.map((o, i) => ({ sinif: o.A, ogr: o.D, sube: og[i].sube, gecenYil: o.J, tavan: o.K, gerekli: o.L, uygulanan: o.R, artis: o.J === 0 ? '' : o.R / o.J - 1, durum: o.P, etut: o.E === 0 ? 0 : o.Y, takviye: o.F === 0 ? 0 : o.AG, yemek: o.AO, kitap: o.AW, paket: o.AX, paketArtis: o.AZ }));
    const wavg = (key) => (ogrToplam === 0 ? 0 : sum(oz.tablo.map((r) => r.ogr * (r[key] === '' ? 0 : r[key]))) / ogrToplam);
    const tt = { ogr: ogrToplam, sube: subeToplam };
    ['gecenYil', 'tavan', 'gerekli', 'uygulanan', 'yemek', 'kitap', 'paket'].forEach((k) => { tt[k] = wavg(k); });
    tt.artis = tt.gecenYil === 0 ? '' : tt.uygulanan / tt.gecenYil - 1;
    tt.etut = mTop.E === 0 ? 0 : sum(M.map((o, i) => o.E * oz.tablo[i].etut)) / mTop.E;
    tt.takviye = mTop.F === 0 ? 0 : sum(M.map((o, i) => o.F * oz.tablo[i].takviye)) / mTop.F;
    const ayT = sum(M.map((o, i) => o.D * o.AY));
    tt.paketArtis = ayT === 0 ? '' : tt.paket / (ayT / (ogrToplam || 1)) - 1;
    oz.tabloTop = tt;
    // göstergeler
    const g = {};
    g.ogr = ogrToplam; g.sube = subeToplam; g.subeBasi = subeToplam === 0 ? 0 : ogrToplam / subeToplam;
    g.personel = R.personelToplam.kisi; g.ogretmen = personelList.filter((p, i) => pers[i].grup === 'Eğitim').length;
    g.ogretmenBasi = g.ogretmen === 0 ? 0 : ogrToplam / g.ogretmen;
    g.personelGelir = oz.topGelir === 0 ? 0 : oz.personel / oz.topGelir;
    g.ogrMaliyet = ogrToplam === 0 ? 0 : oz.topGider / ogrToplam;
    g.marj = oz.topGelir === 0 ? 0 : oz.vok / oz.topGelir;
    g.marjMaliyet = oz.topGider === 0 ? 0 : oz.vok / oz.topGider; g.hedefOran = oz.topGider === 0 ? 0 : oz.hedefVok / oz.topGider;
    g.efektifIndirim = oz.brut === 0 ? 0 : -oz.indirim / oz.brut;
    g.tavanSinirli = M.reduce((s, o) => s + (o.P === 'TAVAN SINIRLI' ? 1 : 0) + (o.W === 'TAVAN SINIRLI' ? 1 : 0) + (o.AE === 'TAVAN SINIRLI' ? 1 : 0) + (o.AM === 'TAVAN SINIRLI' ? 1 : 0) + (o.AU === 'TAVAN SINIRLI' ? 1 : 0), 0);
    g.etutAlan = mTop.E; g.takviyeAlan = sum(M.map((o) => o.F));
    g.normEksik = normTop.N; g.normFazlaSaat = normTop.fazlaSaat; g.normAcikSaat = normTop.M;
    g.egitimPersonel = personelList.filter((p) => p.sinif === 'Eğitim personeli').length;
    g.idariPersonel = personelList.filter((p) => p.sinif === 'İdari personel').length;
    g.destekPersonel = personelList.filter((p) => p.sinif === 'Destek personeli').length;
    oz.gosterge = g;
    // kontroller
    const ks = [];
    const add = (ad, v) => ks.push({ ad, v, ok: Math.abs(v) < 1 });
    const act = (i) => !blank(personelList[i].ad);
    add('Personel sınıfı (Eğitim / İdari / Destek) seçilmemiş personel', personelList.filter((p) => !blank(p.ad) && blank(p.sinif)).length);
    add('Görevi seçilmemiş ya da norm tablosunda olmayan personel', pers.filter((p, i) => act(i) && p.grup === '').length);
    add('Türü seçilmemiş personel', personelList.filter((p) => !blank(p.ad) && blank(p.tur)).length);
    add('Kadrolu personelde mevcut net maaş boş', personelList.filter((p) => !blank(p.ad) && p.tur === 'Kadrolu' && N(p.mevcutNet) === 0).length);
    add('Haftalık toplam ders saati istisnai üst sınırı (' + N(P.saatMax2) + ') aşan öğretmen', pers.filter((p, i) => act(i) && p.O > N(P.saatMax2)).length);
    add('Haftalık ' + N(P.saatMax1) + ' saati aşan (istisnai) ya da ek ders sınırını (' + N(P.ekDersMax) + ') aşan öğretmen – bilgi', pers.filter((p, i) => act(i) && (p.O > N(P.saatMax1) || p.P > N(P.ekDersMax))).length);
    add('Bordro: net maaş ile brütten hesaplanan net arasındaki toplam fark, TL', xround(sum(pers.map((p) => p.AA)), 0));
    add('Kademelere dağıtılamayan maliyet, TL', havuz.kontrol);
    add('MEB tavanını aşan uygulanan ücret – eğitim, etüt, takviye, kitap', M.reduce((s, o) => s + (o.K > 0 && o.R > o.K ? 1 : 0) + (o.U > 0 && o.Y > o.U ? 1 : 0) + (o.AB > 0 && o.AG > o.AB ? 1 : 0) + (o.AR > 0 && o.AW > o.AR ? 1 : 0), 0));
    add('Takviye saati olup katılımcısı olmayan kalem', (sum(personelList.map((p) => N(p.takviyeSaat))) > 0 ? 1 : 0) * (g.takviyeAlan === 0 ? 1 : 0));
    add('Kayıt yenilemesi mevcut öğrenciden fazla olan sınıf', og.filter((o) => o.K < 0).length);
    add('İndirimli, etüt veya takviye öğrenci adedi sınıf toplamını aşan sınıf', S.ogr.reduce((s, r, i) => s + (N(r.kardes) + N(r.personelCocuk) + N(r.idariCocuk) > og[i].R ? 1 : 0) + (N(r.pesin) > og[i].R ? 1 : 0) + (N(r.burslu) > og[i].R ? 1 : 0) + (N(r.etutAlan) > og[i].R ? 1 : 0) + (N(r.takviyeAlan) > og[i].R ? 1 : 0), 0));
    add('Öğrencisi olup şubesi girilmemiş sınıf', og.filter((o) => o.R > 0 && o.sube === 0).length);
    add('Kitap-kırtasiye KDV paylarının toplamı %100’den farklı, puan', xround(Math.abs(sum(kitapPay) - 1) * 100, 1));
    const muafT = sum(S.ogr.map((r) => N(r.muaf)));
    add('Muaf (%3 kontenjan) öğrenci sayısı sınıf toplamını ya da kontenjanı aşıyor', S.ogr.reduce((s, r, i) => s + (N(r.muaf) > og[i].R ? 1 : 0), 0) + (muafT > roundup(N(P.muafKontenjan) * ogrToplam) ? 1 : 0));
    add('Ders planı: haftalık toplamı 40 olmayan sınıf sayısı (Norm Kadro çizelgesi)', kirkDisi);
    add('Ders planı: Okul Programı’nda sınır dışı ders sayısı (5. sınıf)', sum(plan.sinirDisi));
    add('Norm kadro: ek dersle kapatılacak açığı öğretmen kapasitesini aşan görev sayısı', normRows.filter((r, i) => gor[i].kapatma === 'Ek ders' && gor[i].yontem === 'Ders saati' && r.M > r.cap).length);
    const mizEs = (S.mizan || []).filter((m) => !blank(m.kod) && !(/^26[04]/.test(String(m.kod)) && !blank(P['alim' + String(m.kod).slice(0, 3)])) && !S.ig.some((r) => r.tip === 'veri' && String(m.kod).indexOf(r.kod) === 0)).length;
    add('Mizan’da İşletme Giderleri koduyla eşleşmeyen satır sayısı', mizEs);
    add('Hedef kâra göre açık, TL (uyarı: Karar tablosu veya maliyetler gözden geçirilmeli)', Math.min(0, xround(oz.fark, 0)));
    // yeni kontroller listenin SONUNA eklenir: dondurulmuş başvuru testi ilk 20 kontrolü sırasıyla karşılaştırır (test_engine.js)
    add('Kız ve erkek ayrı şubede öğrencisi olup şubesi kalmayan cinsiyet (ortaokul)', R.cins.satir.filter((x) => x && x.eksik).length);
    // beyanname neti (ek ders dahil) kullanılırken ek ders de girilmiş personel; gerçek değişimi beklenenden ±25 puan sapan gider kalemi
    add('Beyanname neti (ek ders ve yan haklar dahil) kullanılırken ek ders / ek ödeme de girilen personel – ek ders iki kez sayılabilir', pers.filter((p) => p.ekDersCift).length);
    if (igTop.endeks) add('Gerçek değişimi beklenenden (enflasyon + öğrenci) 25 puandan çok sapan gider kalemi – tek seferlik alım ya da miktar değişimi olabilir' + (igTop.sapma.length ? ' (' + igTop.sapma.slice(0, 6).join(', ') + (igTop.sapma.length > 6 ? ' …' : '') + ')' : ''), igTop.sapma.length);
    // çift sayım: saati ek derse geçen görevde Personel'de yazılı ders saati kalan ihtiyacı aşıyorsa aynı saat hem maaşta / ek derste hem burada durur
    const cift = atEk ? normRows.filter((r, i) => gor[i].yontem === 'Ders saati' && r.atCikan > 0 && r.J - (atM.acik ? atM.gorevDus[r.ad] || 0 : 0) > r.G + 1e-9) : [];
    ekDers.cift = cift.map((r) => r.ad);
    if (atEk) add('Atölye / kulüp ek dersle okutuluyor, ama bu dersin öğretmeni Personel’de duruyor – aynı saat iki kez ödeniyor olabilir' + (cift.length ? ' (' + ekDers.cift.join(', ') + ')' : ''), cift.length);
    if (ekDers.saatsiz.length) add('Atölye / kulüp grupları kişi sayısını artırmıyor: okutan görevin kişi sayısı ders saatinden bulunmuyor (' + ekDers.saatsiz.join(', ') + ')', ekDers.saatsiz.length);
    if (ekDers.agir.length) add('Ek ders yükü kişi başına haftada 10 ek ders ücretini aşıyor (' + ekDers.agir.map((x) => x.ad + ' ' + x.saat.toLocaleString('tr-TR', { maximumFractionDigits: 1 })).join(', ') + '); gider bu yükle hesaplandı', ekDers.agir.length);
    if (ekDers.toplu.length) add('Ders dışı görevde toplu yazılmış değer hesaba girmiyor; saatler Personel’de kişilere yazılır (' + ekDers.toplu.join(', ') + ')', ekDers.toplu.length);
    oz.kontrol = ks; oz.uyariSayisi = ks.filter((k) => !k.ok).length;
    R.ozet = oz;

    // ------------------------------------------------------------------ öğrenci senaryosu (ücretler sabit; şube kuralı; norm ihtiyacına göre kadro)
    const kapS = N(P.subeKap), birS = N(P.subeBirles), kptS = N(P.subeKapat);
    const normNeed = (subeV, ogrV, kizV) => {
      kizV = kizV || kizSube;
      const sK = [0, 0, 0], oK = [0, 0, 0];
      subeV.forEach((x, i) => { const k = KADEME.indexOf(kademeAd[i]); if (k >= 0) { sK[k] += x; oK[k] += ogrV[i]; } });
      const sT = sum(subeV), oT = sum(ogrV), saatA = [], kisiA = [], degerA = [];
      gor.forEach((g, i) => {
        const A = g.ad;
        if (blank(A)) { saatA.push(0); kisiA.push(0); degerA.push(0); return; }
        const y = g.yontem, olcut = N(g.olcut), birim = normRows[i].W, kp = KADEME.indexOf(g.dagitim);
        let saat = 0, kisi = 0;
        cz.forEach((c, k) => {
          const s = czRows[k].saat, kt = (j) => carpan(k, j, subeV, ogrV);
          if (c.okutan1 === A && !atDisi(k, 0)) saat += (yasEtkin ? yasSaat(k, subeV) : s[0] * subeV[0]) * kt(0);
          if (c.okutan2 === A && !atDisi(k, 1)) { for (let j = 1; j <= 4; j++) saat += s[j] * subeV[j] * kt(j); }
          if ((c.okutan3 === A || okutanE(c) === A) && !atDisi(k, 2)) {
            for (let j = 5; j <= 8; j++) saat += s[j] * kt(j) * ((c.okutan3 === A ? kizPay(j, subeV, kizV) : 0) + (okutanE(c) === A ? subeV[j] - kizPay(j, subeV, kizV) : 0));
          }
        });
        if (y === 'Ders saati') kisi = olcut > 0 ? saat / olcut : 0;
        else if (y === 'Şube') kisi = olcut > 0 ? roundup((kp >= 0 ? sK[kp] : sT) / olcut) : 0;
        else if (y === 'Öğrenci') { const kk = kapsamOgr(g.dagitim, ogrV); kisi = olcut > 0 ? roundup((kk ? sum(kk) : (kp >= 0 ? oK[kp] : oT)) / olcut) : 0; }
        else kisi = olcut;
        saatA.push(saat); kisiA.push(kisi); degerA.push(y === 'Ders saati' ? saat * birim * N(P.dersHaftasi) : kisi * birim);
      });
      return { saat: saatA, kisi: kisiA, deger: degerA, toplam: sum(degerA) + (atEk ? atolyeMaliyet(sum(ekSaat(subeV, ogrV, kizV).saatK)) : 0) };
    };
    const ogrPlan = og.map((o) => o.R), subePlan = og.map((o) => o.sube);
    const needPlan = normNeed(subePlan, ogrPlan);
    const vgPlan = sum(S.ig.map((r, i) => (r.tip === 'veri' ? igRows[i].J * N(r.degisken) : 0))) + R.ek.toplam;
    const sgPlan = oz.topGider - vgPlan;
    const katkiOgr = ogrToplam === 0 ? 0 : (oz.netOgr - vgPlan) / ogrToplam;
    const subeKural = (C, G, B) => {
      if (C === 0 || G <= 0) return 0;
      if (kapS > 0 && G / C > kapS && G > B) return roundup(G / kapS);      // yeni şube yalnız öğrenci plandan fazlaysa açılır
      if (birS > 0 && G / C < birS && C >= 2) return Math.max(1, Math.min(C, Math.floor(p15(G / birS))));
      return C;
    };
    // kız / erkek ayrı şubede kural her cinsiyete ayrı uygulanır (birleştirme yalnız aynı cinsiyetin şubeleri arasında)
    const ikiCins = (j) => cinsSinif(j) && kizOgr[j] > 0 && ogrPlan[j] - kizOgr[j] > 0 && kizSube[j] > 0 && subePlan[j] - kizSube[j] > 0;
    const cinsKural = (j, G, Gk) => {
      const B = ogrPlan[j], Bk = kizOgr[j], Ck = kizSube[j];
      const Hk = subeKural(Ck, Gk, Bk), He = subeKural(subePlan[j] - Ck, G - Gk, B - Bk);
      return { H: Hk + He, Hk };
    };
    // Senaryoda öğrenci tam sayıdır (V.1.1.2; kesirli öğrenci şube açıyordu – 46 × 1,05 = 48,3 > 2 × 24): her sınıfın sayısı
    // şube kuralından ÖNCE olağan yuvarlamayla (0,5 yukarı) tam sayı olur; kız / erkek ayrı sınıfta önce sınıf toplamı, sonra kız yuvarlanır,
    // erkek = toplam − kız. Gelir, değişken gider ve şube / kadro hesabı aynı tam sayıları kullanır. Değişim 0'da plan sayıları aynen kalır.
    const ogrPlanToplam = sum(ogrPlan);
    const netSinifPlan = og.map((o, j) => M[j].BA - M[j].BG - M[j].BH);
    // Eski kural kipi (yalnız dondurulmuş Excel başvurusu için, test_engine.js; ekranda seçeneği yok): öğrenci kesirli, gelir / değişken gider
    // toplamdan oranla – sc_*.json o hesabı tutar.
    const senKesirli = N(P.senaryoKesirli) === 1;
    const senaryoOgr = (delta) => {
      if (senKesirli) {
        const ogrS = ogrPlan.map((x) => xround(x * (1 + delta), 6));
        return { ogrS, kizOgrS: ogrS.map((G, j) => (ogrPlan[j] > 0 ? G * kizOgr[j] / ogrPlan[j] : 0)) };
      }
      if (delta === 0) return { ogrS: ogrPlan.slice(), kizOgrS: kizOgr.slice() };
      const ogrS = ogrPlan.map((x) => Math.max(0, xround(x * (1 + delta), 0)));
      const kizOgrS = kizOgr.map((x, j) => Math.min(ogrS[j], Math.max(0, xround(x * (1 + delta), 0))));
      return { ogrS, kizOgrS };
    };
    const senaryoAt = (delta, ayrinti) => {
      const { ogrS, kizOgrS } = senaryoOgr(delta);
      const kizS = subePlan.map((C, j) => kizSube[j]);
      const subeS = subePlan.map((C, j) => {
        if (!ikiCins(j)) return subeKural(C, ogrS[j], ogrPlan[j]);
        const x = cinsKural(j, ogrS[j], kizOgrS[j]); kizS[j] = x.Hk; return x.H;
      });
      const need = normNeed(subeS, ogrS, kizS), tasarruf = needPlan.toplam - need.toplam;
      const oranS = (j) => (ogrPlan[j] > 0 ? ogrS[j] / ogrPlan[j] : 0);
      const net = senKesirli ? oz.netOgr * (1 + delta) : (delta === 0 ? oz.netOgr : sum(netSinifPlan.map((x, j) => x * oranS(j))));
      const deg = senKesirli ? vgPlan * (1 + delta)
        : (delta === 0 ? vgPlan : (ogrPlanToplam === 0 ? vgPlan * (1 + delta) : vgPlan * sum(ogrS) / ogrPlanToplam));
      const kar = net + oz.diger - deg - sgPlan + tasarruf, gider = deg + sgPlan - tasarruf;
      const out = { delta, ogr: sum(ogrS), sinifOgr: ogrS, kizOgr: kizOgrS, sube: sum(subeS), net, diger: oz.diger, degisken: deg, sabit: sgPlan, tasarruf, kar, oran: gider === 0 ? 0 : kar / gider };
      if (ayrinti) {
        out.need = need;
        out.sinif = og.map((o, j) => {
          const B = o.R, C = o.sube, D = C > 0 ? B / C : 0, G = ogrS[j], H = subeS[j];
          const oneriF = (b, c) => (b === 0 || c === 0) ? '' : (kapS > 0 && b / c > kapS ? 'Şube açılmalı' : (b / c < birS && c >= 2 ? 'Birleştirme önerilir' : (c === 1 && b < kptS ? 'Kapatma değerlendirilebilir' : 'Uygun')));
          const ksF = (b, c) => (kapS > 0 && c > 0 && b / c > kapS) ? roundup(b / kapS) : subeKural(c, b, b);
          let oneri = oneriF(B, C), KS = ksF(B, C);
          if (ikiCins(j)) {
            const Bk = kizOgr[j], Ck = kizSube[j], ok = oneriF(Bk, Ck), oe = oneriF(B - Bk, C - Ck);
            oneri = ok === oe ? ok : `Kız: ${ok} · Erkek: ${oe}`;
            KS = ksF(Bk, Ck) + ksF(B - Bk, C - Ck);
          }
          const durum = H === 0 ? '' : (H === 1 && G < kptS ? 'Kapatma önerilir' : (H < C ? 'Birleştirildi (' + C + ' → ' + H + ')' : (H > C ? 'Şube açıldı (' + C + ' → ' + H + ')' : 'Değişmedi')));
          return { ad: S.ogr[j].ad, ogr: B, sube: C, subeBasi: D, doluluk: kapS > 0 ? D / kapS : 0, oneri, senOgr: G, senSube: H, senBasi: H > 0 ? G / H : 0, durum, kuralSube: KS, kuralBasi: KS > 0 ? B / KS : 0 };
        });
        // kapatma önerilen sınıf kapatılırsa kâr etkisi (yalnız web): kaybedilen katkı − o şubenin norm ihtiyacı
        out.kapatma = out.sinif.map((s, j) => {
          if (s.durum !== 'Kapatma önerilir') return null;
          const netSinif = netSinifPlan[j] * oranS(j), degSinif = sum(ogrS) === 0 ? 0 : deg * (ogrS[j] / sum(ogrS));
          const sube2 = subeS.slice(), ogr2 = ogrS.slice(); sube2[j] = 0; ogr2[j] = 0;
          const tas2 = need.toplam - normNeed(sube2, ogr2).toplam;
          return { ad: s.ad, ogr: s.senOgr, kaybedilenKatki: netSinif - degSinif, tasarruf: tas2, etki: tas2 - (netSinif - degSinif) };
        }).filter(Boolean);
      }
      return out;
    };
    const sen = senaryoAt(N(P.senDelta), true);
    const planKar = oz.netOgr + oz.diger - vgPlan - sgPlan;
    sen.plan = { ogr: ogrToplam, sube: subeToplam, net: oz.netOgr, diger: oz.diger, degisken: vgPlan, sabit: sgPlan, tasarruf: 0, kar: planKar, oran: (vgPlan + sgPlan) === 0 ? 0 : planKar / (vgPlan + sgPlan) };
    sen.fark = {}; ['ogr', 'sube', 'net', 'diger', 'degisken', 'sabit', 'tasarruf', 'kar', 'oran'].forEach((k) => { sen.fark[k] = sen[k] - sen.plan[k]; });
    sen.katki = katkiOgr; sen.basabas = katkiOgr <= 0 ? 0 : (sgPlan - oz.diger) / katkiOgr; sen.basabasFark = katkiOgr <= 0 ? 0 : sen.basabas - ogrToplam;
    sen.hedefOgr = katkiOgr <= 0 ? 0 : (sgPlan - oz.diger + oz.hedefVok) / katkiOgr;
    sen.needPlan = needPlan;
    // %0 satırı plandan farklı olabilir: senaryo şube başı öğrencisi birleştirme eşiğinin altındaki şubeleri %0'da da birleştirilmiş sayar
    // (hesap değişmez; yalnız açıklama – V.1.1.2). Fark = birleştirme tasarrufu.
    sen.sifirFark = senaryoAt(0).kar - planKar;
    // başabaş (şube birleştirme dahil): plan kârlıysa öğrenci azaldıkça kârın sıfıra indiği nokta (yalnız web)
    sen.basabasBirlesik = null;
    if (ogrToplam > 0 && planKar > 0) {
      let prev = { d: 0, k: planKar };
      for (let d = -0.005; d >= -0.9501; d -= 0.005) {
        const k = senaryoAt(d).kar;
        if (k < 0) { const dd = prev.d + (d - prev.d) * (prev.k / (prev.k - k)); sen.basabasBirlesik = { delta: dd, ogr: ogrToplam * (1 + dd) }; break; }
        prev = { d, k };
      }
    }
    // Kasım planında öğrenci için üç sayı: düşük / beklenen / yüksek (ücretler sabit; şube kuralı ve norm dahil)
    const ucSatir = (ad, d) => { const x = d === 0 ? sen.plan : senaryoAt(d); return { ad, oran: d, ogr: d === 0 ? ogrToplam : x.ogr, sube: d === 0 ? subeToplam : x.sube, net: x.net, kar: x.kar }; };
    sen.uc = [ucSatir('Düşük', blank(P.senDusuk) ? -0.1 : N(P.senDusuk)), ucSatir('Beklenen', 0), ucSatir('Yüksek', blank(P.senYuksek) ? 0.05 : N(P.senYuksek))];
    R.senaryo = sen; R.senaryoAt = (d) => senaryoAt(d, true);

    // ------------------------------------------------------------------ devam eden öğrencide sözleşme tavanı kontrolü (eğitim ücreti)
    const donG = P.donem.map((d) => N(d.indirim)), tavanOran = N(P.tefeTufe) * N(P.mebDevam);
    R.tavanKontrol = S.ogr.map((r, j) => {
      if (j === 0) return null;
      // sınıfa özel oran bu yılki fiyata işlenir, geçen yılki sözleşmeye Varsayımlar oranı (sadakat yalnız sınıfta farklıysa hesaba girer: iki yanda aynıysa sadeleşir)
      const IO = indirimOran(S, j), sadF = IO.sadakat === N(P.sadakat) || N(P.sadakat) >= 1 ? 1 : (1 - IO.sadakat) / (1 - N(P.sadakat)), donI = sadF === 1 ? IO.donem : IO.donem.map((d) => 1 - (1 - d) * sadF), B = N(M[j - 1].J), C = N(M[j].R), row = { ad: r.ad, gecen: B, uygulanan: C, artis: B > 0 ? C / B - 1 : '', donem: [] };
      for (let p = 0; p < 5; p++) {
        if (B === 0 || C === 0) { row.donem.push(''); continue; }
        const uy = [];
        for (let k = 0; k < 5; k++) if (C * (1 - donI[k]) <= B * (1 - donG[p]) * (1 + tavanOran) + 0.000001) uy.push(k + 1);
        // sınıfa özel oran dönem sırasını bozabilir: uygun dönemler baştan başlayıp ardışık gitmiyorsa tek tek yazılır (V.1.2)
        const q = uy.length, sirali = !donI.some((x, k) => x !== donG[k]) || uy.every((k, n) => k === n + 1);
        row.donem.push(q === 5 ? 'Tümü uygun' : q === 0 ? (donI.some((x, k) => x !== donG[k]) ? 'Her dönemde aşım' : '1. dönemde bile aşım') : sirali ? 'En geç ' + q + '. dönem' : 'Yalnız ' + uy.map((k) => k + '.').join(', ').replace(/, (?=[^,]*$)/, ' ve ') + ' dönem');
      }
      return row;
    }).filter(Boolean);
    R.mizanEslesmeyen = mizEs;
    R.nakit = nakitAkisi(S, R, M, igRows, digerG, digerGiderT, normAcikToplam, personelGider);
    return R;
  }

  // ------------------------------------------------------------------ aylık nakit akışı (Excel: Nakit Akışı sayfası, excel/stageC.py)
  const AY_NK = ['Eylül', 'Ekim', 'Kasım', 'Aralık', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos'];
  const seri = (s) => {                         // 'YYYY-MM-DD' → Excel seri günü (blank → null)
    if (blank(s)) return null;
    if (typeof s === 'number') return s;
    const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})/); if (!m) return null;
    return Date.UTC(+m[1], +m[2] - 1, +m[3]) / 86400000 + 25569;
  };
  const yilAy = (sr) => { const d = new Date((Math.floor(sr) - 25569) * 86400000); return [d.getUTCFullYear(), d.getUTCMonth() + 1]; };
  // 260 / 264: her alım kendi yılından başlar. Bu yılki alım ÷ süre (süre 1 ise payı bu yıl biter), bütçe yılında planlanan alım 264'te KALAN kira
  // süresine, 260'ta kendi süresine bölünür; planlanan alım VUK md. 313 sınırını aşmıyorsa tamamı o yılın gideridir. Kira süresi belli
  // değilse (boş, 0 ya da eksi) 5 yıl. Sınır koda yazılmaz: Varsayımlar'daki kutu, boşsa Okulist Analiz'in sınır tablosu; ikisi de yoksa sınır aranmaz.
  function yatirim26(P, fatura) {
    const poz = (v) => Math.max(0, N(v)), sure = (v, d) => (blank(v) || N(v) <= 0 ? d : Math.max(1, N(v)));
    const an = fatura && fatura.vukSinir && N(fatura.vukSinir.sinir) > 0 ? N(fatura.vukSinir.sinir) : null;
    const sinir = blank(P.vukSinir) ? an : poz(P.vukSinir);
    const kira = sure(P.omur264, 5), kalan = sure(P.kalanKira264, N(P.omur264) > 0 ? Math.max(1, kira - 1) : 5), hak = sure(P.omur260, 15);
    const satir = [['260', 'Haklar', hak, hak], ['264', 'Özel maliyetler', kira, kalan]].map(([kod, ad, omur, omurPlan]) => {
      const alim = poz(P['alim' + kod]), plan = poz(P['plan' + kod]), altinda = plan > 0 && sinir !== null && plan <= sinir;
      const amortAlim = omur > 1 ? alim / omur : 0, amortPlan = altinda ? plan : plan / omurPlan;
      return { kod, ad, alim, plan, omur, omurPlan, altinda, amortAlim, amortPlan, amort: amortAlim + amortPlan };
    });
    const onceki = poz(P.amort26Onceki);
    return { satir, onceki, sinir, sinirAnaliz: an, planToplam: sum(satir.map((x) => x.plan)), toplam: sum(satir.map((x) => x.amort)) + onceki,
      ay: blank(P.planAy26) ? 11 : Math.min(11, Math.max(0, Math.round(N(P.planAy26)))) };
  }

  function nakitAkisi(S, R, M, igRows, digerG, digerGiderT, normAcik, personelGider) {
    const P = S.params, Y = N(S.meta.butceYili), gun = N(P.nakitGun), TK = Math.max(1, xround(N(P.nakitTaksit), 0)), kdvVars = N(P.nakitAlisKdv);
    const ayNo = (sr) => { const [y, m] = yilAy(sr); return (y - Y) * 12 + m - 9; };
    // sınıflar: öğrenci, peşin / taksitli payı, net gelir, KDV, dönem payları
    const sinif = S.ogr.map((r, i) => {
      const D = R.og[i].R, p = D === 0 ? 0 : Math.min(1, N(r.pesin) / D);
      return { D, p, q: 1 - p, net: M[i].BF, kdv: M[i].BH, w: [0, 1, 2, 3, 4].map((j) => (D === 0 ? 0 : (N(r.yen[j]) + N(r.yeni[j])) / D)) };
    });
    const sp = (j, a, b) => sinif.reduce((s, c) => s + c[a] * c.w[j] * c[b], 0);
    // kayıt dönemleri: orta tarih, kayıt ayı, peşin ayı ve tutarlar
    const donem = [0, 1, 2, 3, 4].map((j) => {
      const bas = j === 0 ? seri(P.donem[0].bas) : (blank(P.donem[j - 1].bit) ? null : seri(P.donem[j - 1].bit) + 1);
      const bit = seri(P.donem[j].bit);
      const orta = (!bas || !bit) ? null : Math.floor((bas + bit) / 2);
      const m0 = orta === null ? 0 : ayNo(orta), mp = orta === null ? 0 : ayNo(Math.floor(orta + gun));
      return { orta, m0, mp, netP: sp(j, 'net', 'p'), netT: sp(j, 'net', 'q'), kdvP: sp(j, 'kdv', 'p'), kdvT: sp(j, 'kdv', 'q'), pre: Math.max(0, Math.min(TK, -m0)), post: Math.max(0, Math.min(TK, m0 + TK - 12)) };
    });
    const ay = [...Array(12).keys()];
    const topla = (f) => donem.reduce((s, d) => s + f(d), 0);
    const T = {};
    T.pesin = ay.map((m) => topla((d) => (d.mp === m ? 1 : 0) * d.netP));
    T.taksit = ay.map((m) => topla((d) => (d.m0 <= m ? 1 : 0) * (d.m0 + TK > m ? 1 : 0) * d.netT) / TK);
    T.satisKdv = ay.map((m) => topla((d) => (d.mp === m ? 1 : 0) * d.kdvP) + topla((d) => (d.m0 <= m ? 1 : 0) * (d.m0 + TK > m ? 1 : 0) * d.kdvT) / TK);
    T.digerGelir = ay.map(() => digerG / 12);
    // personel (bordro takvimi: ay 9 = Eylül Y); SGK ve muhtasar önceki ayın bordrosu
    const bs = (b, k) => R.bordro.reduce((s, rows) => s + (rows[b - 1] ? rows[b - 1][k] : 0), 0);
    T.net = ay.map((m) => bs(m + 9, 'X'));
    T.sgk = ay.map((m) => bs(m + 8, 'S') + bs(m + 8, 'Z'));
    T.muhtasar = ay.map((m) => bs(m + 8, 'V') + bs(m + 8, 'W'));
    T.norm = ay.map(() => normAcik / 12);
    T.ekDers = R.ekDers.aylik.slice();      // işverene maliyetin tamamı dersin yapıldığı ayda
    // gider kodları: Aylık Dağılım payı (yoksa eşit) ve alış KDV oranı
    const dg = (S.dagilim || []);
    const st = kiraStopaj(P);
    const kod = igRows.filter((r) => r.tip === 'veri').map((r) => {
      const k = String(r.kod), di = dg.findIndex((x) => x && !blank(x.kod) && String(x.kod) === k), row = di >= 0 ? dg[di] : null;
      const top = row ? (row.a || []).slice(0, 12).reduce((s, v) => s + N(v), 0) : 0;
      const pay = ay.map((m) => ((!row || top <= 0) ? 1 / 12 : N(row.a[m]) / top));
      // net girilen (stopajlı) kira: mal sahibine net o ay, stopaj izleyen ay ödenir (Eylül'e bu yılın Ağustos'u); KDV'si yoktur (oran yazılmadıysa)
      const oran = r.kiraNetJ && (!row || blank(row.kdv)) ? 0 : !row ? kdvVars : (blank(row.kdv) ? kdvVars : N(row.kdv) / 100);
      const grup = (k.slice(0, 2) === '25' || k.slice(0, 2) === '26') ? '25x' : k.slice(0, 3);   // 26x (260 haklar, 264 özel maliyet) yatırım
      const gider = pay.map((x) => r.J * x), tutar = r.kiraNetJ ? gider.map((x, m) => x * (1 - st) + gider[(m + 11) % 12] * st) : gider;
      return { kod: k, grup, J: r.J, satir: di + 1, top, pay, oran, gider, tutar, kdv: tutar.map((x) => x * oran) };
    });
    const gs = (g) => ay.map((m) => kod.reduce((s, c) => s + (c.grup === g ? c.tutar[m] : 0), 0));
    T.g740 = gs('740'); T.g760 = gs('760'); T.g770 = gs('770'); T.g780 = gs('780'); T.g25 = gs('25x');
    T.digerGider = ay.map(() => digerGiderT / 12);
    // 260 / 264: bütçe yılında planlanan alımın tamamı seçilen ayda çıkar (amortisman nakde girmez); KDV'si varsayılan alış oranıyla
    const y26 = R.ig.top.y26;
    T.g26 = ay.map((m) => (m === y26.ay ? y26.planToplam : 0));
    T.alisKdv = ay.map((m) => kod.reduce((s, c) => s + c.kdv[m], 0) + T.g26[m] * kdvVars);
    // KDV durumu: hesaplanan (satış) KDV fatura ayında doğar – Aylık Dağılım'da "391" satırı varsa onun payları, yoksa Eylül–Haziran eşit
    const kdvYil = sum(sinif.map((c) => c.kdv));
    const d391 = dg.findIndex((x) => x && !blank(x.kod) && String(x.kod).trim() === '391');
    const kdvPay = faturaPay(S), ek = R.ek, ayrPay = (m) => (m > ek.m0 && ek.kalan > 0 ? kdvPay[m] / ek.kalan : 0);
    T.kdvSatis = ay.map((m) => kdvYil * kdvPay[m] - ek.kayipKdv * ayrPay(m)); T.kdvAlis = T.alisKdv.slice(); T.kdvDevIn = []; T.kdvOdenecek = []; T.kdvDevOut = [];
    ay.forEach((m) => {
      const din = m === 0 ? 0 : T.kdvDevOut[m - 1], res = T.kdvSatis[m] - T.kdvAlis[m] - din;
      T.kdvDevIn.push(din); T.kdvOdenecek.push(Math.max(0, res)); T.kdvDevOut.push(Math.max(0, -res));
    });
    T.kdvOdeme = ay.map((m) => (m === 0 ? T.kdvOdenecek[11] : T.kdvOdenecek[m - 1]));
    // yıl içi ayrılış (alınmayan / iade edilen ücret, KDV dahil), tahsil edilemeyen alacak ve POS komisyonu (V.1.2; alanlar boşken 0)
    T.ayrilis = ay.map((m) => -(ek.kayip + ek.kayipKdv) * ayrPay(m));
    T.tahsilKayip = ay.map((m) => -ek.oranT * (T.pesin[m] + T.taksit[m] + T.satisKdv[m] + T.ayrilis[m]));
    T.pos = ay.map((m) => ek.oranP * (1 - ek.oranT) * (T.pesin[m] + T.taksit[m] + T.satisKdv[m] + T.ayrilis[m]));
    T.tasarruf = ay.map((m) => -ek.tasarruf * ayrPay(m));
    T.giris = ay.map((m) => T.pesin[m] + T.taksit[m] + T.satisKdv[m] + T.digerGelir[m] + T.ayrilis[m] + T.tahsilKayip[m]);
    // Eylül öncesi tahsilat (erken kayıt dönemlerinde alınan peşin ve taksitler; m < 0: −1 = Ağustos)
    const enErken = Math.min(0, ...donem.map((d) => Math.min(d.netP > 0 ? d.mp : 0, d.netT > 0 ? d.m0 : 0))), on = [];
    for (let m = enErken; m < 0; m++) {
      const taksitte = (d) => (d.m0 <= m && d.m0 + TK > m ? 1 : 0), o = { m, ay: AY_NK[((m % 12) + 12) % 12] + ' ' + (Y + Math.floor((m + 8) / 12)) };
      o.pesin = topla((d) => (d.mp === m ? d.netP : 0)); o.taksit = topla((d) => taksitte(d) * d.netT) / TK;
      o.kdv = topla((d) => (d.mp === m ? d.kdvP : 0)) + topla((d) => taksitte(d) * d.kdvT) / TK;
      const t = o.pesin + o.taksit + o.kdv; o.kesinti = -(ek.oranT + ek.oranP * (1 - ek.oranT)) * t; o.toplam = t + o.kesinti; on.push(o);
    }
    const onceki = { aylar: on }; ['pesin', 'taksit', 'kdv', 'kesinti', 'toplam'].forEach((k) => { onceki[k] = sum(on.map((o) => o[k])); });
    const basNakit = N(P.nakitBaslangic) + (P.nakitOncesi === 'ekle' ? onceki.toplam : 0);
    const CK = ['net', 'sgk', 'muhtasar', 'ekDers', 'norm', 'g740', 'g760', 'g770', 'g780', 'g25', 'g26', 'digerGider', 'alisKdv', 'kdvOdeme', 'pos', 'tasarruf'];
    T.cikis = ay.map((m) => CK.reduce((s, k) => s + T[k][m], 0));
    T.netAkis = ay.map((m) => T.giris[m] - T.cikis[m]);
    T.donemBasi = []; T.kumulatif = [];
    ay.forEach((m) => { const b = m === 0 ? basNakit : T.kumulatif[m - 1]; T.donemBasi.push(b); T.kumulatif.push(b + T.netAkis[m]); });
    // toplam sütunu (Excel N): akış satırlarında 12 ayın toplamı; ay başı = Eylül başı, kümülatif = Ağustos sonu
    const TOP = {};
    Object.keys(T).forEach((k) => { TOP[k] = sum(T[k]); });
    TOP.donemBasi = T.donemBasi[0]; TOP.kumulatif = T.kumulatif[11]; TOP.kdvDevIn = null; TOP.kdvDevOut = null;
    const tp = (f) => donem.reduce((s, d) => s + f(d), 0);
    const oncesi = tp((d) => (d.mp < 0 ? 1 : 0) * d.netP) + tp((d) => d.pre * d.netT) / TK;
    const sonrasi = tp((d) => (d.mp > 11 ? 1 : 0) * d.netP) + tp((d) => d.post * d.netT) / TK;
    const netOgr = sum(M.map((o) => o.BF));
    const aylar = AY_NK.map((a, m) => a + ' ' + (m < 4 ? Y : Y + 1));
    const enDusuk = Math.min.apply(null, T.kumulatif), enDusukIdx = T.kumulatif.indexOf(enDusuk);
    const bilgi = {
      oncesi, sonrasi,
      kontrolTahsilat: xround(oncesi + TOP.pesin + TOP.taksit + sonrasi - netOgr, 2),
      kontrolGider: xround(TOP.g740 + TOP.g760 + TOP.g770 + TOP.g780 + TOP.g25 - sum(kod.map((c) => c.J)), 2),
      farkPersonel: TOP.net + TOP.sgk + TOP.muhtasar - personelGider,
      enDusuk, enDusukAy: aylar[enDusukIdx],
    };
    return { ayrPay: ay.map(ayrPay), aylar, satir: T, toplam: TOP, onceki, bilgi, donem, sinif, kod, taksitSayisi: TK, kdvPay, kdv391: d391 + 1,
      dagilimEslesmeyen: dg.filter((x) => x && !blank(x.kod) && String(x.kod).trim() !== '391' && !kod.some((c) => c.kod === String(x.kod))).length };
  }

  // Kayıt ücreti kısayolu: her sınıfın Eğitim + Etüt + Yemek toplamı x oranında değişir.
  // Artış sırası: eğitim (MEB tavanına kadar) → etüt (yalnız geçen yıl fiyatı girilmişse ve etüt alan öğrenci varsa, tavanına kadar) → yemek.
  // Azaltma tersinden: yemek (öğrenci başı yemek maliyetine kadar) → etüt → eğitim. Yemeğin maliyetin altına inmesi gerekirse
  // 'soru' döner (kullanıcıya sorulur); yemekAlt = true ise yemek maliyetin altına (0'a kadar) iner, sonra etüt ve eğitim.
  // Denemede görülen fiyat, uygulanan fiyattır (V.1.2): fiyatı maliyetten bulunan türlerde (tek paket, kademe) boş bırakılan kalem ya da sınıf
  // yeniden hesaplanırdı; bu yüzden eğitim, etüt ve yemek bütün sınıflarda birlikte yazılır. Ücret Esaslı'da yalnız değişen hücre ve tavanı /
  // geçen yıl fiyatı olmadığı için maliyetten bulunan kalem yazılır. Veri değişmez (yeni karar matrisi döner).
  function ucretDegistir(S, R, x, yemekAlt) {
    const karar = S.ucret.karar.map((r) => r.slice()), yuv = Math.max(1, N(S.params.yuvarlama)), sinif = [];
    let soru = false;
    R.motor.forEach((o, i) => {
      if (!(o.D > 0) || !x) return;
      let e = o.R, t = o.E > 0 ? o.Y : 0, y = o.AO;
      const e0 = e, t0 = t, y0 = y, mal = R.yemekMaliyet[o.kIdx] || 0;
      let d = Math.round((e + t + y) * x / yuv) * yuv, alt = false;
      if (d > 0) {
        const a = o.K > 0 ? Math.min(d, Math.max(0, o.K - e)) : d; e += a; d -= a;
        if (d > 0 && o.U > 0 && o.E > 0) { const b = Math.min(d, Math.max(0, o.U - t)); t += b; d -= b; }
        y += d;
      } else if (d < 0) {
        d = -d;
        const taban = yemekAlt ? 0 : Math.min(y, Math.ceil(mal));
        const a = Math.min(d, y - taban); y -= a; d -= a;
        if (d > 0 && !yemekAlt) { soru = true; alt = true; }
        if (d > 0) { const b = Math.min(d, t); t -= b; d -= b; }
        if (d > 0) e -= Math.min(d, e);
      }
      const hepsi = R.fiyatKurali !== 'mebbis';
      if (e !== e0 || (e > 0 && (hepsi || !(o.K > 0)))) karar[i][0] = e;
      if (t !== t0 || (o.E > 0 && (hepsi || !(o.U > 0)))) karar[i][1] = t;
      else if (hepsi) karar[i][1] = o.Y;      // etüt öğrencisi olmayan sınıf: 0 da yazılır, yoksa eğitim değişince etüt fiyatı kendiliğinden çıkardı
      if (y !== y0 || hepsi || !(o.AI > 0)) karar[i][3] = y;
      sinif.push({ i, ad: o.A, egitim: e, etut: t, yemek: y, egitim0: e0, etut0: t0, yemek0: y0, yemekMaliyet: mal, tabanda: alt, maliyetAlti: y < mal - 0.5 && y < y0 });
    });
    return { karar, sinif, soru };
  }
  return { compute, indirimOran, clone, sadeAd, atolyeMi, atolyeGorevAdi, atolyeGorevi, kiraAdi, kiraNetMi, kiraStopaj, ucretDegistir, takviyeSinifi, ayKat, yilOran, donemAyi, mizanKip, mizanDolu, mizanElleVar, mizanSatirDegisti, mizanHucreDegisti, mizanDuzeltme, KADEME, AYLAR, N, blank, xround, ceiling, DAG_LIST: ['Öğrenci', 'Şube', 'Anaokulu', 'İlkokul', 'Ortaokul'] };
})();
if (typeof module !== 'undefined') module.exports = Engine;
