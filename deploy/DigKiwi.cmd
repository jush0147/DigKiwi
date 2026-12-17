@echo off
setlocal
cd /d "%~dp0"
set "NODE_OPTIONS="
set "NODE_PATH="
if exist "runtime\node.exe" (
  "runtime\node.exe" launcher.mjs
) else (
  node launcher.mjs
)
if errorlevel 1 (
  echo DigKiwi could not launch. Check Chrome and deploy/README.md.
  pause
)
