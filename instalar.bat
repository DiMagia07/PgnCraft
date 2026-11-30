@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto deps

echo Criando ambiente virtual (.venv)...
py -3.13 -m venv .venv 2>nul || py -3 -m venv .venv 2>nul || python -m venv .venv
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo Python nao encontrado.
    echo Instale em https://www.python.org/downloads/ e rode este arquivo de novo.
    pause
    exit /b 1
)

:deps
echo Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo Falhou a instalacao das dependencias.
    pause
    exit /b 1
)

echo.
echo Pronto! Abra o programa com "PgnCraft.bat".
pause
