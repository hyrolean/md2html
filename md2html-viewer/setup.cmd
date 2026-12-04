@echo off
rem ASCII only on purpose: cmd.exe parses .cmd with the system code page.
rem Runs mdviewer_setup.ps1 in the same folder.
rem   setup.cmd              associate .md with md2html-viewer.exe
rem   setup.cmd uninstall    remove the association
rem   setup.cmd -DryRun      show what would be written (registry untouched)
setlocal
set "PS1=%~dp0mdviewer_setup.ps1"
if /i "%~1"=="uninstall" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Uninstall
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %1 %2
)
echo.
pause
endlocal
