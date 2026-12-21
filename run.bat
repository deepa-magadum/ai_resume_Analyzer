@echo off
echo ================================================
echo   AI Resume Analyzer - Starting Flask Server
echo ================================================
if not exist "venv\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv venv
)
call venv\Scripts\activate.bat
echo Installing/verifying dependencies...
pip install -r requirements.txt --quiet
if not exist ".env" (
    copy .env.example .env >nul
    echo Created .env from .env.example - verify MySQL password if needed.
)
echo Starting app at http://127.0.0.1:5000 ...
python app.py
pause
