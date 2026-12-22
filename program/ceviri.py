"""Ekran kitaplığından (Streamlit) gelen İngilizce yazıların Türkçesi (tek kaynak). Tüm hakları Dijital Eğitim'e aittir.

V.1.1.5 (sınama T3-26): betik iki yerden çalışır – (1) pencere.acilis_basligi Streamlit'in açılış sayfasına (index.html) koyar: sayfa ilk
çizilirken çeviri hazırdır, İngilizce yazı bir an bile görünmez; (2) app.py her çizimde st.html ile verir (açılış sayfası yazılamadıysa,
ör. salt okunur kurulum). İkisi aynı betiktir; ikinci kez çalışırsa kendini atlar (window.__trCeviri)."""

JS = r"""(function () {
  // Ekran kitaplığından gelen İngilizce yazıların Türkçesi. Yalnız görünen yazı değişir; davranış değişmez.
  if (window.__trCeviri) return; window.__trCeviri = true;
  var esler = [[/^Select all$/, "Tümünü seç"], [/^Choose an option$/, "Seçin"], [/^Choose options$/, "Seçin"],
    [/^Drag and drop files? here$/, "Dosyayı buraya sürükleyin"], [/^Browse files$/, "Dosya seç"], [/^Upload$/, "Yükle"],
    [/^Limit (.+) per file(.*)$/, "Dosya başına en çok $1$2"], [/^(\d+(?:\.\d+)?\s?[KMG]B) per file(.*)$/, "Dosya başına en çok $1$2"],
    [/^Press Enter to apply$/, "Uygulamak için Enter'a basın"], [/^Press Enter to submit form$/, "Göndermek için Enter'a basın"],
    // çok satırlı kutu (text_area): ekran kitaplığı "Press Ctrl+Enter …" (Mac'te ⌘) yazar – Ayarlar › modül anahtarı kutusunda İngilizce kalıyordu
    [/^Press (Ctrl|⌘)\+Enter to apply$/, "Uygulamak için $1+Enter'a basın"], [/^Press (Ctrl|⌘)\+Enter to submit form$/, "Göndermek için $1+Enter'a basın"],
    [/^Please fill out this cell\.?$/, "Bu hücre boş bırakılamaz."], [/^Add row$/, "Satır ekle"], [/^Delete row\(s\)$/, "Seçili satırları sil"],
    [/^Show\/hide columns$/, "Sütunları göster / gizle"], [/^Download as CSV$/, "CSV olarak indir"],
    [/^No results$/, "Sonuç yok"], [/^No options to select\.?$/, "Seçenek yok"], [/^Clear all$/, "Tümünü temizle"],
    [/^Show password$/, "Şifreyi göster"], [/^Hide password$/, "Şifreyi gizle"], [/^Help for (.+)$/, "$1 için yardım"],
    [/^Skip to main content$/, "Ana içeriğe geç"], [/^Help$/, "Yardım"], [/^Collapse sidebar$/, "Kenar çubuğunu daralt"],
    [/^Expand sidebar$/, "Kenar çubuğunu genişlet"], [/^Copy to clipboard$/, "Panoya kopyala"],
    [/^Show data$/, "Veriyi göster"], [/^Download as PNG$/, "PNG olarak indir"], [/^Download as SVG$/, "SVG olarak indir"],
    [/^Download as CSV$/, "CSV olarak indir"], [/^Copy Vega-Lite spec$/, "Grafik tanımını kopyala"], [/^Fullscreen$/, "Tam ekran"],
    [/^Close fullscreen$/, "Tam ekrandan çık"], [/^Search$/, "Ara"], [/^Main menu$/, "Ana menü"], [/^Open$/, "Aç"],
    [/^Clear value$/, "Temizle"], [/^Close$/, "Kapat"],
    // V.1.1.4 (sınama T3-24 / T3-26): tarih kutusu, çoklu seçim, yetkisiz / bulunmayan sayfa penceresi
    [/^Choose (?:a )?date$/, "Tarih seçin"], [/^Choose date, selected date is (.+)$/, "Tarih seçin (seçili: $1)"],
    [/^Remove (.+)$/, "$1 kaldır"], [/^Page not found$/, "Sayfa açılamadı"],
    [/^The page that you have requested does not seem to exist\.? ?Running the app's main page\.?$/, "Bu sayfa yok ya da görme yetkiniz yok; ana sayfa açıldı."],
    [/^You have requested page .+ but no corresponding file was found.*$/, "Bu sayfa yok ya da görme yetkiniz yok; ana sayfa açıldı."]];
  function cevir(m) { for (var i = 0; i < esler.length; i++) { if (esler[i][0].test(m)) return m.replace(esler[i][0], esler[i][1]); } return null; }
  function isle(kok) {
    var y = document.createTreeWalker(kok, NodeFilter.SHOW_TEXT, null), n, t;
    while ((n = y.nextNode())) { t = cevir(n.nodeValue.trim()); if (t !== null) n.nodeValue = t; }
    (kok.querySelectorAll ? kok.querySelectorAll('input[placeholder],[aria-label]') : []).forEach(function (e) {
      var p = e.getAttribute('placeholder'); if (p) { var c = cevir(p); if (c !== null) e.setAttribute('placeholder', c); }
      var a = e.getAttribute('aria-label'); if (a) { var d = cevir(a); if (d !== null) e.setAttribute('aria-label', d); }
    });
    // Şifre kutusundaki göz düğmesi Tab sırasından çıkar: Tab doğrudan sonraki kutuya geçer (kayit_sayfalar SIFRE_FORMU notu, 14.12.2026)
    // Formdaki “?” yardım simgeleri de Tab sırasında değil (şifre değiştirme: Tab bir sonraki kutuya gider)
    // Yeniden sınama (14.12.2026, gerçek Edge): tabindex özniteliği olmayan düğme öğesi de seçilir (yorumda HTML etiketi yazmayın: st.html betiği atar); formun içindeki bütün yardım düğmeleri
    (kok.querySelectorAll ? kok.querySelectorAll('[data-testid="stTextInputRootElement"] button, '
        + '[data-testid="stForm"] [data-testid="stTooltipIcon"] button, [data-testid="stForm"] [data-testid="stTooltipIcon"] [role="button"], '
        + '[data-testid="stForm"] [data-testid="stTooltipIcon"] [tabindex], [data-testid="stForm"] [data-testid="stTooltipHoverTarget"] button, '
        + '[data-testid="stForm"] [data-testid="stTooltipHoverTarget"] [tabindex]') : []).forEach(function (b) {
      if (b.tabIndex !== -1) b.tabIndex = -1; });
  }
  var bekliyor = false;
  function calis() { if (!bekliyor) return; bekliyor = false; isle(document.body); }
  // V.1.1.5: çizim karesi beklenir; sekme arka plandayken kare gelmeyebilir, kısa süre sonra yine çevrilir
  new MutationObserver(function () { if (bekliyor) return; bekliyor = true;
    requestAnimationFrame(calis); setTimeout(calis, 250); })
    .observe(document.body, {childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ['placeholder', 'aria-label']});   // V.1.1.5: ekran kitaplığı yer tutucuyu yeniden yazınca da
  isle(document.body);
})();
"""

TURKCE_JS = "<script>\n" + JS + "</script>"
ISARET_BAS, ISARET_SON = "<!--okulist-ceviri-->", "<!--/okulist-ceviri-->"
# açılış sayfasında <head> içinde çalışır: gövde hazır olunca başlar (Streamlit'in kendi betikleri ekranı ondan sonra çizer)
INDEX_JS = (ISARET_BAS + "<script>document.addEventListener('DOMContentLoaded', function () {\n" + JS + "});</script>" + ISARET_SON)
