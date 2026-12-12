@echo off
chcp 65001 >nul
title Baium Restore (undo patcher)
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
echo This restores the client to its PRE-PATCHER state:
echo   1. game_pak         rolls back to the pre-patch snapshot (state\)
echo   2. compact.sqlite3  removes the 4 Baium rows
echo                        (npcs 8000012 + 8000013, models 8000010, actor_models 8000009)
echo.
echo After this, neither Baium NPC will appear in-game. Re-run BaiumPatcher.cmd to re-apply.
echo.
%PYCMD% "%~dp0patcher.py" --full-restore %*
echo.
pause
