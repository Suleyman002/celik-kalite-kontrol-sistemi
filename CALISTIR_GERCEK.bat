@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.13 -m venv .venv || goto :error
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto :error
if not exist data\steelai.sqlite3 goto :error
if not exist artifacts\run_uci_20261217\RandomForest.joblib goto :error
set /p "STEELAI_OLLAMA_MODEL=Ollama model name (blank = skip LLM): "
"%PY%" -m steelai.ui || goto :error
exit /b 0
:error
echo Setup failed. Check Python 3.13 and extracted files.
pause
exit /b 1
