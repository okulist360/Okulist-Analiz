// “Metni kopyala”: yalnız panoya yazar; ağ çağrısı yok. Betik kapalıysa düğme görünmez, metin elle seçilir.
(function () {
  var dugme = document.getElementById('kayit-kopyala'), kutu = document.getElementById('kayit-sablon'), durum = document.getElementById('kayit-kopya-durum');
  if (!dugme || !kutu) return;
  dugme.hidden = false;
  function bildir(tamam) { if (durum) durum.textContent = tamam ? 'Kopyalandı.' : 'Kopyalanamadı; metni seçip kopyalayın.'; }
  function eskiYol() {
    var secim = window.getSelection(), alan = document.createRange(), tamam = false;
    alan.selectNodeContents(kutu); secim.removeAllRanges(); secim.addRange(alan);
    try { tamam = document.execCommand('copy'); } catch (h) {}
    bildir(tamam);
  }
  dugme.addEventListener('click', function () {
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(kutu.textContent).then(function () { bildir(true); }, eskiYol);
    else eskiYol();
  });
})();
