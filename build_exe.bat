@echo off
python -m pip install -r requirements.txt pyinstaller
python -m playwright install chromium
pyinstaller --noconsole --onefile --name OfflineSiteSaver --collect-all playwright --hidden-import saver_core --hidden-import viewer OfflineSiteSaverDesktop.py
echo.
echo Your exe is in the dist folder (dist\OfflineSiteSaver.exe). Google Chrome must be installed on the PC that runs it.
pause
