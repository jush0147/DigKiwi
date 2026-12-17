@echo off
setlocal
cd /d "%~dp0"
if exist "runtime\node.exe" set "PATH=%~dp0runtime;%PATH%"
echo DigKiwi - OFFLINE simulator only
echo [1] Flux   [2] Kite   [3] Tilt   [4] BC-4 (slow)
choice /c 1234 /n /m "Strategy [1-4]? "
if errorlevel 5 exit /b 1
if errorlevel 4 (set "player=bc4") else if errorlevel 3 (set "player=tilt") else if errorlevel 2 (set "player=kite") else (set "player=flux")
choice /c OFB /n /m "[O] Opening only  [F] Full run  [B] Bound 161? "
if errorlevel 4 exit /b 1
if errorlevel 3 (set "mode=--bound 161") else if errorlevel 2 (set "mode=") else (set "mode=--opening")
node demo.mjs --strategy %player% --pps 2 %mode%
pause
