@echo off
chcp 65001 >nul
title Baium 8000013 - Crash Bisection Tester
setlocal
set "PYCMD="
where python >nul 2>nul
if %errorlevel%==0 set "PYCMD=python"
if not defined PYCMD (
  where py >nul 2>nul
  if %errorlevel%==0 set "PYCMD=py -3"
)
if not defined PYCMD (
  echo [FAIL] Python 3 not found on PATH. Install Python 3 and re-run this file.
  echo.
  pause
  exit /b 1
)
set "PATCH=%~dp0patcher.py"
set "VARS=%~dp0variants"

:menu
cls
echo ===================================================================
echo    Baium NPC 8000013   -   client-crash BISECTION tester
echo ===================================================================
echo.
echo    Confirmed so far:
echo      - 8000012  (juggernaut,  model 586) ..... RENDERS fine
echo      - 8000013  (baium_statue, model 8000010)  CRASHES on render
echo      - The two DB rows are IDENTICAL except the model_file,
echo        i.e. only the asset chain differs.
echo      - After BaiumRestore: 8000013 = invisible + damageable,
echo        no crash.  So the crash happens INSIDE the baium .chr parse.
echo.
echo    Each test installs ONE variant, you test in-game, then [R]estore.
echo    Change ONE variable per test.
echo.
echo      [1] FULL ..... 8 files, PhysicalProxies + .cal ... expect CRASH
echo      [2] no_pp .... .chr WITHOUT PhysicalProxies, +.cal   isolates PP
echo      [3] no_cal ... .cal/.bonelodxml REMOVED, PP kept .... isolates .cal
echo      [4] legacy6 .. ball-era 6-file package ......... expect yellow ball
echo      [S] Status ... current pak + DB state
echo      [R] Restore .. full undo (back to invisible baseline)
echo      [Q] Quit
echo.
set "C="
set /p C="   Pick a test: "
if "%C%"=="1" goto t_full
if "%C%"=="2" goto t_nopp
if "%C%"=="3" goto t_nocal
if "%C%"=="4" goto t_legacy
if /I "%C%"=="S" goto do_status
if /I "%C%"=="R" goto do_restore
if /I "%C%"=="Q" exit /b 0
goto menu

:t_full
echo.
echo [TEST 1 / FULL] installing 8-file package (PhysicalProxies + .cal) ...
%PYCMD% "%PATCH%"
goto post

:t_nopp
echo.
echo [TEST 2 / no_pp] installing .chr WITHOUT PhysicalProxies ...
%PYCMD% "%PATCH%" --assets "%VARS%\no_pp"
goto post

:t_nocal
echo.
echo [TEST 3 / no_cal] installing package WITHOUT .cal/.bonelodxml ...
%PYCMD% "%PATCH%" --assets "%VARS%\no_cal"
goto post

:t_legacy
echo.
echo [TEST 4 / legacy6] installing ball-era 6-file package ...
%PYCMD% "%PATCH%" --assets "%VARS%\legacy6"
goto post

:do_status
echo.
echo [STATUS] current pak + DB state ...
%PYCMD% "%PATCH%" --status
goto post

:do_restore
echo.
echo [RESTORE] full undo (pak tail rollback + 4 DB rows removed) ...
%PYCMD% "%PATCH%" --full-restore
goto post

:post
echo.
echo -------------------------------------------------------------------
echo    TEST IN-GAME NOW:
echo      1. Launch the client and enter the world.
echo      2. /spawn npc 8000013        (control: /spawn npc 8000012)
echo      3. Record exactly what happens:
echo           CRASH  /  yellow ball  /  RENDERS  /  invisible
echo      4. Come back here, pick [R] Restore, then run the next test.
echo.
echo    How to read the bisection:
echo      [2] no_pp  renders or yellow-balls (no crash)
echo            -^> PhysicalProxies chunk is the culprit.
echo      [2] no_pp  STILL crashes
echo            -^> run [3] no_cal next.
echo      [3] no_cal renders or yellow-balls
echo            -^> .cal / .bonelodxml (juggernaut anim DB) is the culprit.
echo      [3] no_cal STILL crashes
echo            -^> deeper in the .chr (skeleton / skinning / mesh),
echo                not the proxies and not the .cal.
echo.
echo    Note: the patcher is idempotent, so you MAY chain tests without
echo    restoring between them - but restoring first keeps each test a
echo    clean single-variable comparison.
echo -------------------------------------------------------------------
pause
goto menu