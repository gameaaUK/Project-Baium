@echo off
REM =====================================================================
REM  Baium statue — ROLLBACK. Restores game_pak byte-identically:
REM  writes the backed-up original FAT+header tail back and truncates
REM  to the original size. The 24.9 GB data region was never touched.
REM
REM  Usage:  restore_baium_statue.cmd [path-to-game_pak]
REM =====================================================================
setlocal
set "PY=python"
where python >nul 2>nul || set "PY=py"

set "PAK=%~1"
if "%PAK%"=="" set "PAK=%~dp0..\game_pak"
if not exist "%PAK%" (
  echo [ERROR] game_pak not found at: %PAK%
  pause & exit /b 1
)
if not exist "%~dp0backup\game_pak.tail.bak" (
  echo [ERROR] no backup found at %~dp0backup — nothing to restore?
  pause & exit /b 1
)

%PY% "%~dp0pak_add.py" restore "%PAK%" "%~dp0backup" || (pause & exit /b 1)
echo.
echo ROLLBACK DONE — game_pak is byte-identical to its pre-install state.
pause