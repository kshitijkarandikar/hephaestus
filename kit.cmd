@echo off
rem Runs the kit program. Needs Python 3 (python3, python or the py launcher).
setlocal
set "ROOT=%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set PYTHONUTF8=1
rem Try each name and check it really is Python 3 (the Microsoft Store "python" stub is not).
set "PY="
python3 -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul
if not errorlevel 1 set "PY=python3"
if defined PY goto run
python -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto run
py -3 -c "import sys; sys.exit(0)" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto run
echo Python 3 is not installed. Run: winget install Python.Python.3.12 1>&2
exit /b 1

:run
%PY% "%ROOT%core\kit.py" %*
rem On its own line, so the exit code is read after Python has finished.
exit /b %ERRORLEVEL%
