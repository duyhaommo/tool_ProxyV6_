@echo off
setlocal
title V6Gate build - dung dong cua so nay
cd /d "%~dp0"
set "LOG=%~dp0build_log.txt"
echo ==== V6Gate build %date% %time% > "%LOG%"
echo Dang build V6Gate... Log: %LOG%

set "CHK=import sys,struct;print(sys.executable, sys.version, struct.calcsize('P')*8, 'bit');sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P')==8 else 1)"
set "PYEXE="
py -3.12 -c "%CHK%" >> "%LOG%" 2>&1 && set "PYEXE=py -3.12"
if not defined PYEXE py -3.11 -c "%CHK%" >> "%LOG%" 2>&1 && set "PYEXE=py -3.11"
if not defined PYEXE python -c "%CHK%" >> "%LOG%" 2>&1 && set "PYEXE=python"
if not defined PYEXE goto nopython
echo [OK] Dung Python: %PYEXE% >> "%LOG%"

set "VENV=%LOCALAPPDATA%\V6Gate_buildenv"
echo ==== Tao venv %VENV% >> "%LOG%"
if not exist "%VENV%\Scripts\python.exe" %PYEXE% -m venv "%VENV%" >> "%LOG%" 2>&1
if not exist "%VENV%\Scripts\python.exe" goto fail
set "VIRTUAL_ENV=%VENV%"
set "PATH=%VENV%\Scripts;%PATH%"

echo ==== pip install >> "%LOG%"
python -m pip install --upgrade pip >> "%LOG%" 2>&1
python -m pip install -r requirements.txt nuitka >> "%LOG%" 2>&1
if errorlevel 1 goto fail

echo ==== Nuitka build (lan dau tai MinGW, 5-15 phut) >> "%LOG%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1" -Version 3.0.0 >> "%LOG%" 2>&1
if errorlevel 1 goto fail
if not exist "%~dp0dist\V6Gate\V6Gate.exe" goto fail

echo ==== SUCCESS %date% %time% >> "%LOG%"
echo Xong! dist\V6Gate\V6Gate.exe
goto end

:nopython
echo [LOI] Khong tim thay Python 3.11/3.12 ban 64-bit. >> "%LOG%"
python --version >> "%LOG%" 2>&1
where python >> "%LOG%" 2>&1
py -0p >> "%LOG%" 2>&1
:fail
echo ==== FAILED %date% %time% >> "%LOG%"
echo Build loi, xem build_log.txt

:end
endlocal
