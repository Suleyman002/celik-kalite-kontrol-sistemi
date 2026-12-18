@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.13 -m venv .venv || goto :error
set "OUT=build\site_%RANDOM%_%RANDOM%"
.venv\Scripts\python.exe -m steelai.publish --output "%OUT%" || goto :error
start "" "%OUT%\index.html"
echo Static synthetic showcase only. No live predictions or LLM.
pause
exit /b 0
:error
echo Export failed. Check the messages above.
pause
exit /b 1
