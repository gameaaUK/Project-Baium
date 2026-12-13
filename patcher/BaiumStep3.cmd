@echo off
chcp 65001 >nul
title Baium STEP 3 - juggernaut-cdf isolation test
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
set "PY=%~dp0step3_model_file.py"

:menu
cls
echo ===================================================================
echo    Baium STEP 3  -  controlled isolation test  (NPC 8000013)
echo ===================================================================
echo.
echo    Points NPC 8000013's model (actor_models 8000009) at the
echo    KNOWN-GOOD juggernaut CDF. ONE variable, fully reversible.
echo.
echo      [1] Apply   point 8000013 at the JUGGERNAUT cdf   (test)
echo      [2] Undo    point it back at the BAIUM cdf         (rollback)
echo      [S] Status  show the current model_file + chain
echo      [Q] Quit
echo.
echo    Close the game client before Apply or Undo.
echo    (Requires the baium registration - run BaiumPatcher.cmd first
echo     if you pressed [R] Restore after a bisect test.)
echo.
set "C="
set /p C="   Pick: "
if "%C%"=="1" goto apply
if "%C%"=="2" goto undo
if /I "%C%"=="S" goto status
if /I "%C%"=="Q" exit /b 0
goto menu

:apply
echo.
%PYCMD% "%PY%" --apply
goto post

:undo
echo.
%PYCMD% "%PY%" --undo
goto post

:status
echo.
%PYCMD% "%PY%" --status
goto post

:post
echo.
pause
goto menu