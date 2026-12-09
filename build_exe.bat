@echo off
python -m pip install -r requirements.txt pyinstaller
python -m playwright install chromium
pyinstaller --noconsole --onefile --name WebsiteDownloader --icon icons\app.ico --add-data "icons;icons" --collect-all playwright --hidden-import saver_core --hidden-import viewer OfflineSiteSaverDesktop.py
echo.
echo Your exe is in the dist folder (dist\WebsiteDownloader.exe). Google Chrome must be installed on the PC that runs it.
pause
