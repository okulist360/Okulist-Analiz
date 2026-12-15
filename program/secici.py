"""Windows'un klasör / dosya seçme pencereleri (Fatura yükle sayfası için).

Program bu bilgisayarda çalıştığı için seçim penceresi de bu bilgisayarda açılır. Ek kitaplık gerekmez: Windows ile
gelen PowerShell ve .NET (System.Windows.Forms) kullanılır. Pencere programın önünde açılır (en üstte duran sahibi
form). Seçim yapılmazsa None / boş liste döner.
"""
import os
import subprocess

GIZLI = 0x08000000 if os.name == "nt" else 0     # CREATE_NO_WINDOW (PowerShell'in siyah penceresi görünmesin)
# Sahip form GÖSTERİLİR (ekran dışında, 1 px, çerçevesiz): gösterilmeyen formun TopMost'u pencereye geçmiyordu ve seçim penceresi
# tarayıcının ARKASINDA açılıyordu (02.12.2026, sunucu kipinde Fatura yükle › Klasör seç “açılmıyor” şikâyeti; ölçüldü: önceki hâlde
# WS_EX_TOPMOST yoktu, bu hâlde var ve pencere en üstte).
_ONSOZ = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; "
          "Add-Type -AssemblyName System.Drawing; "
          "$sahip = New-Object System.Windows.Forms.Form; $sahip.TopMost = $true; $sahip.ShowInTaskbar = $false; "
          "$sahip.FormBorderStyle = 'None'; $sahip.StartPosition = 'Manual'; "
          "$sahip.Location = New-Object System.Drawing.Point(-32000, -32000); $sahip.Size = New-Object System.Drawing.Size(1, 1); "
          "$sahip.Show(); $sahip.Activate(); ")


def _tirnak(metin):
    return "'" + str(metin or "").replace("'", "''") + "'"


def _calistir(betik, zaman=900, baslangic=None):
    """Kullanıcının yazdığı yol (baslangic) betik metnine KONMAZ; MAB_BASLANGIC ortam değişkeniyle geçer (güvenlik incelemesi,
    24.11.2026: PowerShell ’ ‘ gibi tırnakları da tek tırnak sayar; yol metne gömülünce komut eklenebiliyordu)."""
    if os.name != "nt":
        return ""
    ortam = dict(os.environ)
    ortam["MAB_BASLANGIC"] = str(baslangic or "")
    try:
        sonuc = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", _ONSOZ + betik],
                               capture_output=True, timeout=zaman, creationflags=GIZLI, env=ortam)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return sonuc.stdout.decode("utf-8", "replace").strip()


def klasor_sec(baslik="Fatura XML / UBL / ZIP dosyalarının bulunduğu klasörü seçin", baslangic=None):
    betik = ("$d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.ShowNewFolderButton = $false; "
             f"$d.Description = {_tirnak(baslik)}; "
             + ("if ($env:MAB_BASLANGIC -and (Test-Path -LiteralPath $env:MAB_BASLANGIC)) { $d.SelectedPath = $env:MAB_BASLANGIC }; "
                if baslangic else "")
             + "if ($d.ShowDialog($sahip) -eq 'OK') { $d.SelectedPath }")
    yol = _calistir(betik, baslangic=baslangic)
    return yol or None


def dosya_sec(baslik="Fatura dosyalarını seçin (XML, UBL ya da ZIP; birden çok seçebilirsiniz)", baslangic=None,
              filtre="e-Fatura dosyaları (*.xml; *.ubl; *.zip)|*.xml;*.ubl;*.zip|Tüm dosyalar (*.*)|*.*"):    # fatura_parser.SECICI_FILTRE ile aynı (test)
    betik = ("$d = New-Object System.Windows.Forms.OpenFileDialog; $d.Multiselect = $true; "
             f"$d.Filter = {_tirnak(filtre)}; "
             f"$d.Title = {_tirnak(baslik)}; "
             + ("if ($env:MAB_BASLANGIC -and (Test-Path -LiteralPath $env:MAB_BASLANGIC)) { $d.InitialDirectory = $env:MAB_BASLANGIC }; "
                if baslangic else "")
             + "if ($d.ShowDialog($sahip) -eq 'OK') { $d.FileNames -join \"`n\" }")
    return [s.strip() for s in _calistir(betik, baslangic=baslangic).splitlines() if s.strip()]
