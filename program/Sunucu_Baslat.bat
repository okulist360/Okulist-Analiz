@echo off
setlocal
rem Klasor ag yolundaysa (\\sunucu\paylasim) "cd" calismaz; bu yuzden asagidaki butun yollar "%~dp0" ile TAM yazilir.
cd /d "%~dp0" 2>nul
title Okulist - Sunucu

rem --- Paketle birlikte gelen Python varsa kurulum gerekmez
rem     -E -s: bilgisayardaki baska Python ayarlari (PYTHONPATH, PYTHONHOME) ve kullanici paketleri programa karismaz
if exist "%~dp0python\pythonw.exe" (
    start "" "%~dp0python\pythonw.exe" -E -s "%~dp0pencere.py" --sunucu
    goto son
)

rem --- Kurulum tamamsa ve paket listesi degismediyse dogrudan ac
if exist "%~dp0.venv\Scripts\python.exe" if exist "%~dp0.venv\kurulum_tamam" (
    fc /b "%~dp0requirements_kilit.txt" "%~dp0.venv\kurulum_tamam" >nul 2>nul && goto calistir
)

rem --- Gercek Python'u bul (Microsoft Store yonlendirme kisayolu degil)
set "PY="
rem Once Python 3.12 (paket listesi onunla sinandi): kullanici ve tum kullanicilar kurulumunda Python312, sonra py -3.12
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY if exist "%ProgramFiles%\Python312\python.exe" set "PY=%ProgramFiles%\Python312\python.exe"
if not defined PY if exist "%ProgramFiles(x86)%\Python312\python.exe" set "PY=%ProgramFiles(x86)%\Python312\python.exe"
if not defined PY (
    where py >nul 2>nul && for /f "delims=" %%P in ('py -3.12 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
)
rem 3.12 yoksa: (1) kullanici kurulumu, (2) tum kullanicilar kurulumu, (3) py -3, (4) PATH'teki python.exe (WindowsApps kisayolu sayilmaz)
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY for /d %%D in ("%ProgramFiles%\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY for /d %%D in ("%ProgramFiles(x86)%\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY (
    where py >nul 2>nul && for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
)
if not defined PY for /f "delims=" %%P in ('where python 2^>nul ^| findstr /v /i "WindowsApps"') do if not defined PY set "PY=%%P"
if not defined PY goto pythonyok
rem Paket listesi (requirements_kilit.txt) Python 3.12 ile sinandi; baska surumde uyarilir, kuruluma devam edilir
"%PY%" -c "import sys;sys.exit(0 if sys.version_info[:2]==(3,12) else 1)" >nul 2>nul || echo UYARI: Bulunan Python 3.12 degil; program Python 3.12 ile sinandi. Kuruluma devam ediliyor.

echo Kurulum yapiliyor, birkac dakika surebilir...
if not exist "%~dp0.venv\Scripts\python.exe" (
    "%PY%" -m venv "%~dp0.venv"
    if errorlevel 1 goto hata
)
"%~dp0.venv\Scripts\python.exe" -m pip install --upgrade pip -q
rem Sinanmis surumler (requirements_kilit.txt) kurulur; yeni surumler Akilli Uygulama Denetimi sorunlari cikarabilir
"%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements_kilit.txt" -q
if errorlevel 1 goto hata
copy /y "%~dp0requirements_kilit.txt" "%~dp0.venv\kurulum_tamam" >nul

:calistir
rem Sunucu kipi: ofis agindaki diger bilgisayarlar tarayicidan baglanir (Kayit ve Muhasebe modulu acik olmali).
rem Pencere kapatilinca program da kapanir.
start "" "%~dp0.venv\Scripts\pythonw.exe" -E -s "%~dp0pencere.py" --sunucu
goto son

:pythonyok
echo Python bulunamadi.
echo Python 3.12 kurun (https://www.python.org/downloads); kurulum ekraninda
echo "Add python.exe to PATH" kutusunu isaretleyin. Sonra bu dosyayi tekrar calistirin.
pause
goto son

:hata
echo.
echo Kurulum sirasinda bir hata olustu. Internet baglantinizi kontrol edip tekrar deneyin.
pause

:son
endlocal
