@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
echo Warming up models (first load can take 20-40 seconds)...
python warmup.py
streamlit run app.py
