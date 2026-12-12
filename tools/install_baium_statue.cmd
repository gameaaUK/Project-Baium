@echo off
REM =====================================================================
REM  Baium statue — INSTALL into the ArcheAge 1.2 client game_pak.
REM  Adds 6 NEW entries under game/objects/characters/monster/baium/
REM  (fileCount 218068 -> 218074). Overwrites NOTHING. Reversible.
REM
REM  Usage:  install_baium_statue.cmd [path-to-game_pak]
REM          (default: ..\game_pak relative to this folder)
REM =====================================================================
setlocal
set "PY=python"
where python >nul 2>nul || set "PY=py"

set "PAK=%~1"
if "%PAK%"=="" set "PAK=%~dp0..\game_pak"
if not exist "%PAK%" (
  echo [ERROR] game_pak not found at: %PAK%
  echo         Pass it explicitly:  install_baium_statue.cmd "D:\ArcheAge\game_pak"
  echo         NOTE: if your client uses the compressed distribution
  echo         ^(game.aacm + .aacb files instead of game_pak^), STOP and report —
  echo         that variant needs the aaemu-pak diff/apply route instead.
  pause & exit /b 1
)

echo === pre-install manifest ===
%PY% "%~dp0pak_add.py" manifest "%PAK%" "%~dp0pre_install_manifest.json" || (pause & exit /b 1)

echo.
echo === add 6 entries ===
%PY% "%~dp0pak_add.py" add "%PAK%" "%~dp0objects" game/objects "%~dp0backup" || (pause & exit /b 1)

echo.
echo === verify ===
%PY% "%~dp0pak_add.py" verify "%PAK%" "%~dp0objects" game/objects || (pause & exit /b 1)

echo.
echo INSTALL OK. Rollback any time with:  restore_baium_statue.cmd
echo Backup kept at:  %~dp0backup\game_pak.tail.bak  (+ game_pak.added.json)
pause