@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv || goto :error
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto :error
"%PY%" -m unittest discover -s tests -v || goto :error
set "OUT=artifacts\verification_%RANDOM%_%RANDOM%"
set /p "MODE=Run real UCI verification? (Y/N, N = synthetic): "
if /I not "%MODE%"=="Y" goto :synthetic
"%PY%" -m steelai.fetch_data || goto :error
set /p "MODEL=Installed Ollama model name (blank = skip LLM): "
if "%MODEL%"=="" (
  "%PY%" -m steelai.verify --file data\raw\Faults.NNA --output "%OUT%" || goto :error
) else (
  "%PY%" -m steelai.verify --file data\raw\Faults.NNA --ollama-model "%MODEL%" --output "%OUT%" || goto :error
)
goto :success
:synthetic
"%PY%" -m steelai.verify --output "%OUT%" || goto :error
:success
echo Verification finished. See %OUT%\verification.json for PASS, FAIL and NOT_RUN.
echo To train the operational database, run CALISTIR_FAZ03.bat separately.
pause
exit /b 0
:error
echo Failed. Inspect the error above. No success claimed.
pause
exit /b 1
