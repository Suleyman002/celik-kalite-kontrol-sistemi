@echo off
cd /d "%~dp0"
echo SteelAI Faz 05 - Local backend and LLM
set /p "STEELAI_OLLAMA_MODEL=Installed local Ollama model name (Enter to leave unconfigured): "
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m steelai.ui
) else (
  py -3 -m steelai.ui
)
if errorlevel 1 echo Check Python installation and port 8765.
pause
