@echo off
cd /d "%~dp0"
echo === Sovereign AI POC setup ===
where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
if errorlevel 1 (echo Could not create virtual environment. Is Python installed and on PATH? & pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (echo Package install failed. & pause & exit /b 1)
echo.
echo Checking Ollama models...
ollama list
echo.
echo If qwen3:4b, mistral or bge-m3 are missing, run:
echo    ollama pull qwen3:4b ^& ollama pull mistral ^& ollama pull bge-m3
echo.
echo Next: double-click ingest.bat, then start.bat
pause
