@echo off
REM Builds MechKeyboard.exe (Windows). Requires Python 3.9+ installed and on PATH.
echo Installing dependencies...
python -m pip install --upgrade pip
python -m pip install pynput sounddevice numpy pyinstaller

echo Building exe...
python -m PyInstaller --onefile --noconsole --name MechKeyboard ^
  --collect-all sounddevice ^
  --hidden-import pynput.keyboard._win32 ^
  --hidden-import pynput.mouse._win32 ^
  mech_keyboard_app.py

echo.
echo Done! Your app is at: dist\MechKeyboard.exe
pause
