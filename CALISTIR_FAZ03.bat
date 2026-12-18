@echo off
cd /d "%~dp0"
py -3 -m venv .venv || goto :error
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto :error
.venv\Scripts\python.exe -m steelai.fetch_data || goto :error
.venv\Scripts\python.exe -m steelai.train data\raw\Faults.NNA || goto :error
echo Completed. See artifacts folder.
pause
exit /b 0
:error
echo Failed. See the error above. No success claimed.
pause
exit /b 1
