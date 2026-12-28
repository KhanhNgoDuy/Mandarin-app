@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\ok.txt (
  echo Cai dat lan dau, can mang...
  if not exist .venv\Scripts\python.exe py -3.14 -m venv .venv || goto :nopython
  .venv\Scripts\python -m pip install --no-cache-dir -q -r requirements.txt || goto :fail
  .venv\Scripts\python scripts\setup_data.py || goto :fail
  echo ok> .venv\ok.txt
)
if not exist data\strokes.db .venv\Scripts\python scripts\setup_data.py --strokes || echo Chua tai duoc du lieu net chu, phan tap viet tam thoi chua dung duoc.
echo Dang chay tai http://127.0.0.1:8765  -  dong cua so nay de tat.
.venv\Scripts\python -m app
if errorlevel 1 goto :fail
exit /b
:nopython
echo.
echo Can Python 3.14 ban 64-bit. Tai tai https://www.python.org/downloads/ roi chay lai.
pause
exit /b 1
:fail
echo.
echo Co loi, xem thong bao o tren.
pause
