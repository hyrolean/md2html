@echo off
rem Thin wrapper for md2html.py  (Windows).  Usage:  md2html.bat README.md
rem Uses the Python launcher (py) when available, otherwise python.
rem NOTE: comments here are ASCII-only on purpose. cmd.exe reads .bat files with
rem the system code page, so non-ASCII text can break parsing.
setlocal
set "TOOL=%~dp0md2html.py"
where py >nul 2>nul
if errorlevel 1 (
  python "%TOOL%" %*
) else (
  py -3 "%TOOL%" %*
)
