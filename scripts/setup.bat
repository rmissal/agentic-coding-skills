@echo off
REM setup.bat - Windows launcher for scripts/setup.sh.
REM The real logic lives in setup.sh, which runs natively under Git Bash
REM (directory junctions via mklink /J need no admin rights).
set "BASH_EXE="
where bash >nul 2>nul
if %ERRORLEVEL%==0 set "BASH_EXE=bash"
if not defined BASH_EXE if exist "%ProgramFiles%\Git\bin\bash.exe" set "BASH_EXE=%ProgramFiles%\Git\bin\bash.exe"
if not defined BASH_EXE if exist "%ProgramFiles(x86)%\Git\bin\bash.exe" set "BASH_EXE=%ProgramFiles(x86)%\Git\bin\bash.exe"
if not defined BASH_EXE if exist "%LOCALAPPDATA%\Programs\Git\bin\bash.exe" set "BASH_EXE=%LOCALAPPDATA%\Programs\Git\bin\bash.exe"

if not defined BASH_EXE goto :missing
"%BASH_EXE%" "%~dp0setup.sh" %*
exit /b %ERRORLEVEL%

:missing
echo Git Bash not found. Install Git for Windows (https://git-scm.com/download/win),
echo then re-run setup.bat, or run scripts/setup.sh from any bash shell.
exit /b 1
