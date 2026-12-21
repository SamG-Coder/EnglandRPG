@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
if not exist "out\holding\village.json" goto missing
if not exist "out\people\player\resident.json" goto fitting
echo EnglandRPG    /    Wharram Percy    /    September 1368
echo WASD walks relative to the camera. Hold Shift to run.
echo Click to look around. Scroll to change camera distance.
echo Tab releases the pointer. Esc opens Options and Quit.
"out\EnglandRPG.exe" --village --third-person --resident "out\people\player\resident.json" --fullscreen --width 2560 --height 1440 --dlss quality --dlss-model m --ray-reconstruction off --dlss-nr off %*
set "result=%errorlevel%"
if not "%result%"=="0" if "%~1"=="" pause
popd
exit /b %result%
:missing
echo Prepare the Village first with tools\prepare.ps1 from PowerShell.
goto error
:fitting
echo Follow tools\people\README.md to fit a walking resident in out\people\player.
:error
if "%~1"=="" pause
popd
exit /b 1
