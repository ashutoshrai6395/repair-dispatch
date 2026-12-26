@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo Repair Dispatch - LangSmith traces for two mock calls
echo A LangSmith account with available tracing quota is required.
echo Use a personal access token with permission to write, read and share mock runs.
echo Enter the token only at the hidden Python prompt. Never paste it in chat.
echo Match your LangSmith workspace region. Do not guess based on where you live.
choice /C 1234 /N /M "1 US, 2 EU, 3 APAC, 4 AWS US - choose 1 to 4: "
if errorlevel 5 exit /b 1
if errorlevel 4 (set "LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com") else if errorlevel 3 (set "LANGSMITH_ENDPOINT=https://apac.api.smith.langchain.com") else if errorlevel 2 (set "LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com") else (set "LANGSMITH_ENDPOINT=https://api.smith.langchain.com")
set "LANGSMITH_API_KEY="
set "LANGSMITH_WORKSPACE_ID="
set /p "LANGSMITH_WORKSPACE_ID=Workspace ID from Settings - General (Enter for default workspace): "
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
