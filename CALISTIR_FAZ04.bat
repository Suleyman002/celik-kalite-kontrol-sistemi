@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m steelai.ui
) else (
  py -3 -m steelai.ui
)
if errorlevel 1 echo Check Python installation or port 8765.
pause
