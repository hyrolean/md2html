@echo off
rem ============================================================
rem  build_md2html-viewer.bat - build md2html-viewer.exe
rem  ASCII only on purpose: cmd.exe parses .bat with the system code page.
rem
rem  flow: guard(running?) -> pyinstaller -> copy to OUT -> cleanup
rem  output: dist\md2html-viewer.exe  ->  md2html-viewer\md2html-viewer.exe
rem ============================================================
setlocal EnableExtensions
cd /d "%~dp0"

set "NAME=md2html-viewer"
set "OUT=md2html-viewer"
set "EXE=%OUT%\%NAME%.exe"

echo.
echo  build %NAME%.exe
echo  ------------------------------------------------------------

rem ---- guard: refuse while the exe is running (file is locked) ----
tasklist /fi "imagename eq %NAME%.exe" 2>nul | find /i "%NAME%.exe" >nul
if not errorlevel 1 (
  echo   [ERROR] %NAME%.exe is running. Close all windows, then run again.
  echo           ^(unsaved documents will be lost if you force-kill it^)
  echo.
  pause
  exit /b 1
)

rem ---- preflight ----
if not exist mdviewer.py        ( echo   [ERROR] mdviewer.py not found &        goto :fail )
if not exist "%OUT%\markdown.ico" ( echo   [ERROR] %OUT%\markdown.ico not found & goto :fail )
if not exist version_info.txt   ( echo   [ERROR] version_info.txt not found &     goto :fail )

python -c "import PyInstaller; print('  PyInstaller', PyInstaller.__version__)" 2>nul
if errorlevel 1 (
  echo   [ERROR] PyInstaller not available: pip install pyinstaller
  goto :fail
)

echo.
echo  building...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name %NAME% --icon "%OUT%\markdown.ico" --version-file version_info.txt mdviewer.py
if errorlevel 1 (
  echo   [ERROR] build failed
  goto :fail
)

if not exist "dist\%NAME%.exe" (
  echo   [ERROR] dist\%NAME%.exe was not produced
  goto :fail
)

rem ---- deploy ----
copy /y "dist\%NAME%.exe" "%EXE%" >nul
if errorlevel 1 (
  echo   [ERROR] copy to %EXE% failed
  goto :fail
)

rem ---- cleanup (keep the workspace clean) ----
if exist build    rmdir /s /q build
if exist dist     rmdir /s /q dist
if exist %NAME%.spec del /q %NAME%.spec

echo.
echo  ------------------------------------------------------------
echo  OK  %EXE%
for %%F in ("%EXE%") do echo  size  %%~zF bytes   date %%~tF
echo.
echo  file properties:
echo    ProductName  md2html-viewer     Version  see version_info.txt
echo.
goto :end

:fail
echo.
echo  aborted. nothing was replaced.
echo.
:end
pause
endlocal
