@echo off
rem Runs the kit program. Uses Python 3 (python3, python or the py launcher).
rem Without Python the kit's tools are off. The assistant can still work with the files (see setup\BOOTSTRAP.md, "Without Python").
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
if /i "%~1"=="hook" goto nopyhook
echo Python 3 is not installed, so the kit's tools (work log, calculator, PDF, Google, security check) do not work. 1>&2
echo Run: winget install Python.Python.3.12 1>&2
exit /b 1

:nopyhook
rem Called by Claude Code before each action. Without Python the kit cannot check it, so it steps aside:
rem Claude Code's own permission questions and the deny list in .claude\settings.json still apply. Say so once a day.
set "D=%DATE:/=-%"
set "D=%D: =_%"
set "D=%D:.=-%"
set "M=%TEMP%\hephaestus-no-python-%D%"
if exist "%M%" exit /b 0
type nul > "%M%" 2>nul
echo {"systemMessage":"Python 3 is not installed, so the security check of the kit is off. Claude Code still asks before commands and file changes, and secrets stay blocked. Install Python 3 to turn the check on."}
exit /b 0

:run
%PY% "%ROOT%core\kit.py" %*
rem On its own line, so the exit code is read after Python has finished.
exit /b %ERRORLEVEL%
