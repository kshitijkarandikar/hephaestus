@echo off
rem One command to get started on Windows:   start.cmd
rem   start.cmd            start the first AI tool found in this folder
rem   start.cmd claude     start a specific tool (also: codex, gemini, antigravity)
rem   start.cmd pack       make outputs\pack.md for a chat window (no AI tool needed)
setlocal
cd /d "%~dp0"

rem KITPROMPT, not PROMPT: PROMPT is the name of cmd's own prompt setting.
set "KITPROMPT=Read setup/BOOTSTRAP.md and do the first run of this kit."
rem Look for the real first-run entry (its notes field), not a logged command that mentions it.
findstr /r /m /c:"notes.: .First run, kit is healthy" worklog\*.json >nul 2>nul
if not errorlevel 1 set "KITPROMPT=What can you do in this folder?"
if errorlevel 1 set "FIRSTRUN=1"
rem Without Python the kit's tools are off. The assistant still works with the files, in a limited way.
set "HASPY="
python3 -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul && set "HASPY=1"
if not defined HASPY python -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" >nul 2>nul && set "HASPY=1"
if not defined HASPY py -3 -c "import sys" >nul 2>nul && set "HASPY=1"
if not defined HASPY set "KITPROMPT=Read setup/BOOTSTRAP.md, the part 'Without Python', and tell me what you can and cannot do in this folder."
if not defined HASPY set "FIRSTRUN="
if not defined HASPY echo Note: Python 3 is not installed. The kit works in a limited way: no security check, work log, calculator, PDF or Google.
if not defined HASPY echo Install it for the full kit: winget install Python.Python.3.12

if /i "%~1"=="pack" goto pack
set "CHOICE=%~1"
if not "%CHOICE%"=="" goto launch
for %%t in (claude codex gemini antigravity) do call :probe %%t
if "%CHOICE%"=="" goto none
goto launch

:probe
if not "%CHOICE%"=="" exit /b
where %1 >nul 2>nul
if not errorlevel 1 set "CHOICE=%1"
exit /b

:launch
where %CHOICE% >nul 2>nul
if errorlevel 1 call :askfolder
where %CHOICE% >nul 2>nul
if errorlevel 1 (
  echo %CHOICE% was not found.
  goto none
)
echo.
echo Starting %CHOICE% in this folder.
if defined FIRSTRUN echo First run: the AI checks the kit, about a minute.
echo If it does not start by itself, type:  %KITPROMPT%
echo.
if /i "%CHOICE%"=="antigravity" goto antigravity
if /i "%CHOICE%"=="gemini" (gemini) else (%CHOICE% "%KITPROMPT%")
exit /b

:antigravity
rem A desktop app cannot take a first message, so open the folder and copy the message.
<nul set /p "=%KITPROMPT%" | clip
echo The message is copied. Paste it into the Antigravity agent panel, or just say hello.
start "" antigravity "%CD%"
exit /b

:askfolder
rem Desktop apps (the ChatGPT/Codex app, Antigravity) often do not put their program on the PATH.
rem Ask the user where it is, instead of searching the disk.
echo %CHOICE% is not on your PATH. If it is installed, give the folder that holds the %CHOICE% program.
echo Tip: in File Explorer, right-click the program and choose "Copy as path", then paste it here.
set "DIR="
set /p "DIR=Folder (press Enter to skip): "
if not defined DIR exit /b
set "DIR=%DIR:"=%"
rem They may have given the program itself instead of its folder.
if not exist "%DIR%\" for %%f in ("%DIR%") do set "DIR=%%~dpf"
if "%DIR:~-1%"=="\" set "DIR=%DIR:~0,-1%"
set "PATH=%DIR%;%PATH%"
where %CHOICE% >nul 2>nul
if errorlevel 1 echo No %CHOICE% program found in: %DIR%
exit /b

:pack
if not exist outputs mkdir outputs
(
  echo # PACK: paste or upload this once at the start of a chat
  echo.
  echo You have no file access. Everything you need is below. When a task matches a skill, follow that skill's steps. Output files as text I can copy.
  echo.
  for %%f in (AGENTS.md security\policy.md context\business.md context\rates.csv context\clients.csv context\invoices-log.csv) do (
    echo ## FILE: %%f
    type "%%f"
    echo.
  )
  rem cmd cannot use a wildcard for the folder part, so walk the skill folders. make-it-mine needs file access, so it is left out.
  for /d %%d in (skills\*) do if exist "%%d\SKILL.md" if /i not "%%~nxd"=="make-it-mine" (
    echo ## FILE: %%d\SKILL.md
    type "%%d\SKILL.md"
    echo.
  )
) > outputs\pack.md
echo Made outputs\pack.md. Upload it to a Project or Gem, or paste it as your first message. See integrations\chat-only.md.
exit /b

:none
echo No AI tool found on your PATH.
echo.
echo Easiest: open this folder in your AI app or editor (Claude Code, the ChatGPT/Codex app,
echo Antigravity, VS Code with Copilot) and say hello. The assistant does the setup.
echo.
echo Installed the ChatGPT/Codex app or Antigravity? Run start.cmd codex or start.cmd antigravity
echo and give the folder when asked.
echo.
echo No AI tool yet? Install one:
echo.
echo   Claude Code    https://docs.claude.com/en/docs/claude-code/setup
echo   ChatGPT Codex  https://github.com/openai/codex
echo   Gemini CLI     https://github.com/google-gemini/gemini-cli
echo   Antigravity    https://antigravity.google
echo.
echo Only have a chat window? Run: start.cmd pack
exit /b 1
