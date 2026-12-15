@echo off
setlocal
rem Klasor ag yolundaysa (\\sunucu\paylasim) "cd" calismaz; bu yuzden asagidaki butun yollar "%~dp0" ile TAM yazilir.
cd /d "%~dp0" 2>nul
title Okulist

rem --- Paketle birlikte gelen Python varsa kurulum gerekmez
rem     -E -s: bilgisayardaki baska Python ayarlari (PYTHONPATH, PYTHONHOME) ve kullanici paketleri programa karismaz
if exist "%~dp0python\pythonw.exe" (
    start "" "%~dp0python\pythonw.exe" -E -s "%~dp0pencere.py"
    goto son
)

rem --- Kurulum tamamsa ve paket listesi degismediyse dogrudan ac
if exist "%~dp0.venv\Scripts\python.exe" if exist "%~dp0.venv\kurulum_tamam" (
    fc /b "%~dp0requirements_kilit.txt" "%~dp0.venv\kurulum_tamam" >nul 2>nul && goto calistir
)

rem --- Gercek Python'u bul (Microsoft Store yonlendirme kisayolu degil)
set "PY="
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY (
    where py >nul 2>nul && for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
)
if not defined PY goto pythonyok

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
rem Program kendi penceresinde acilir; bu siyah pencere hemen kapanir.
rem Pencere kapatilinca program da kapanir.
start "" "%~dp0.venv\Scripts\pythonw.exe" -E -s "%~dp0pencere.py"
goto son

:pythonyok
echo Python bulunamadi.
echo https://www.python.org/downloads adresinden kurun ve kurulum ekraninda
echo "Add python.exe to PATH" kutusunu isaretleyin. Sonra bu dosyayi tekrar calistirin.
pause
goto son

:hata
echo.
echo Kurulum sirasinda bir hata olustu. Internet baglantinizi kontrol edip tekrar deneyin.
pause

:son
endlocal
