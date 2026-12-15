@echo off
chcp 65001 >nul
title Baium crash-log extractor
setlocal
set "PYCMD="
where python >nul 2>nul
if %errorlevel%==0 set "PYCMD=python"
if not defined PYCMD (
  where py >nul 2>nul
  if %errorlevel%==0 set "PYCMD=py -3"
)
if not defined PYCMD (
  echo [FAIL] Python 3 not found on PATH. Install Python 3 and re-run.
  echo.
  pause
  exit /b 1
)
echo Searches your client folder for the game log, then prints the
echo ~40 lines immediately before the last crash (the EXCEPTION block).
echo.
echo Run this AFTER reproducing the crash (spawn the test NPC, e.g.
echo /spawn npc 8000019, let it crash).
echo.
%PYCMD% "%~dp0crashlog.py" %*
echo.
pause