@echo off
chcp 65001 >nul
title Baium Auto-Patcher
setlocal
where python >nul 2>nul
if %errorlevel%==0 (set "PYCMD=python") else (
  where py >nul 2>nul
  if %errorlevel%==0 (set "PYCMD=py -3") else (
    echo [FAIL] Python not found on PATH. Install Python 3 and re-run this file.
    echo.
    pause
    exit /b 1
  )
)
%PYCMD% "%~dp0patcher.py" %*
echo.
pause
