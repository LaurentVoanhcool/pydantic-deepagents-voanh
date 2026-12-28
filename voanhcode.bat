@echo off
setlocal enabledelayedexpansion
title VoanhCode - Installer et lancer
cd /d "%~dp0"

echo ============================================
echo   VoanhCode - Installation et lancement
echo ============================================

REM ---------- 1. Verifier Python ----------
set PY=
py -3.11 --version >nul 2>&1 && set PY=py -3.11
if not defined PY (python --version >nul 2>&1 && set PY=python)
if not defined PY (
    echo [ERREUR] Python 3.11+ introuvable. Telecharge-le sur https://www.python.org/downloads/
    echo Coche "Add Python to PATH" pendant l'installation.
    pause & exit /b 1
)
echo [OK] Python trouve : %PY%

REM ---------- 2. Environnement virtuel + dependances ----------
if not exist ".venv" (
    echo [..] Creation de l'environnement virtuel...
    %PY% -m venv .venv || (echo [ERREUR] venv impossible & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
echo [..] Installation des dependances Python...
python -m pip install --upgrade pip -q
pip install -r voanh\requirements.txt -q || (echo [ERREUR] pip a echoue & pause & exit /b 1)
echo [OK] Dependances Python installees.

REM ---------- 3. Lancer le serveur ----------
echo.
echo ============================================
echo   Serveur : http://localhost:8765
echo   (Ctrl+C pour arreter)
echo ============================================
start "" http://localhost:8765
python voanh\server.py --host 127.0.0.1 --port 8765
pause
