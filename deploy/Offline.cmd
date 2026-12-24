@echo off
setlocal
cd /d "%~dp0"
if exist "runtime\node.exe" set "PATH=%~dp0runtime;%PATH%"
echo DigKiwi - OFFLINE simulator only
echo [1] Flux   [2] Kite   [3] Tilt   [4] BC-4 (slow)   [5] Wide   [6] Pivot
echo [7] V2 Wide   [8] Convert   [9] V2 Wide 48
echo [0] V2 Wide 48 Net (default live player)
choice /c 1234567890 /n /m "Strategy [0-9]? "
if errorlevel 11 exit /b 1
if errorlevel 10 (set "player=wide_v2_48_net") else if errorlevel 9 (set "player=wide_v2_48") else if errorlevel 8 (set "player=convert") else if errorlevel 7 (set "player=wide_v2") else if errorlevel 6 (set "player=pivot") else if errorlevel 5 (set "player=wide") else if errorlevel 4 (set "player=bc4") else if errorlevel 3 (set "player=tilt") else if errorlevel 2 (set "player=kite") else (set "player=flux")
choice /c OFB /n /m "[O] Opening only  [F] Full run  [B] Bound 161? "
if errorlevel 4 exit /b 1
if errorlevel 3 (set "mode=--bound 161") else if errorlevel 2 (set "mode=") else (set "mode=--opening")
node demo.mjs --strategy %player% --pps 2 %mode%
pause
