@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo Repair Dispatch - LangSmith traces for two mock calls
echo A LangSmith account with available tracing quota is required.
echo The key will be requested privately by Python. Never paste it in chat.
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto setup
)
".venv\Scripts\python.exe" -m pip install -r lock.txt
if errorlevel 1 goto setup
".venv\Scripts\python.exe" main.py traces
if errorlevel 1 goto failed
echo If you chose public sharing, copy only the two links above.
pause
exit /b 0
:setup
echo Check Python 3.12, the Windows Python launcher and your internet connection.
pause
exit /b 1
:failed
echo No verified pair of public links. Check RepairDesk and your LangSmith access.
pause
exit /b 1
