@echo off
setlocal
cd /d "%~dp0"
echo SteelAI 0.7.0 - Local release
if not exist .venv\Scripts\python.exe (
  py -3.13 -m venv .venv || goto :error
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto :error
"%PY%" -m pip check || goto :error
"%PY%" -m unittest discover -s tests -v || goto :error
"%PY%" -m steelai.doctor || goto :error
set /p "STEELAI_OLLAMA_MODEL=Installed Ollama model name (blank = disabled): "
echo Open the synthetic demo in the browser. Real results require actual UCI training.
"%PY%" -m steelai.ui || goto :error
exit /b 0
:error
echo Setup or tests failed. Check Python 3.13 installation, internet, and the error above.
pause
exit /b 1
