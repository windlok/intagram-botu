@echo off
title Instagram Botu - EXE Derleme
echo ============================================
echo  Instagram Hikaye Begeni Botu - EXE Derleme
echo ============================================
echo.

echo [1/3] Gerekli kutuphaneler yukleniyor...
pip install pyinstaller instagrapi python-dotenv
echo.

echo [2/3] EXE derleniyor...
pyinstaller --onefile --windowed --name "InstagramHikayeBegeni" ^
    --clean --noconfirm instagram_bot_gui.py
echo.

echo [3/3] Derleme tamamlandi!
echo.
echo EXE dosyasi surada: dist\InstagramHikayeBegeni.exe
echo.
echo Bunu istediginiz gibi kopyalayip dagitabilirsiniz.
echo Kullanici sadece .exe'yi calistirip kullanici adi/sifre girecek.
echo.

pause
