@echo off
rem ASCII only on purpose: cmd.exe parses .cmd with the system code page.
rem Runs mdviewer_setup.ps1 in the same folder.
rem   setup.cmd                    associate .md with md2html-viewer.exe
rem   setup.cmd uninstall          remove the association
rem   setup.cmd uninstall clean    also delete %APPDATA%\md2html-viewer
rem   setup.cmd clean              delete %APPDATA%\md2html-viewer only
rem   setup.cmd -DryRun            show what would be done (nothing removed)
setlocal
set "PS1=%~dp0mdviewer_setup.ps1"
set "PSARGS="
if /i "%~1"=="uninstall" set "PSARGS=-Uninstall"
if /i "%~1"=="clean" set "PSARGS=-Clean"
if /i "%~2"=="clean" set "PSARGS=%PSARGS% -Clean"
if defined PSARGS (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %PSARGS%
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %1 %2
)
echo.
pause
endlocal
