@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
if not exist "out\holding\village.json" goto missing
echo EnglandRPG    /    Wharram Percy    /    September 1368
echo WASD walks. Hold Shift to run. Click inside to hide the cursor and look.
echo Tab releases or captures the mouse.
echo Esc opens the pause menu. Choose Options for display, audio and mouse settings.
echo Viewpoints takes you directly to the houses, church, pond or barn.
echo Scene controls include weather, the guided walk, wind and lighting.
echo X handles the gate or trough. Choose Quit from the pause menu.
"out\EnglandRPG.exe" --village %*
set "result=%errorlevel%"
if not "%result%"=="0" pause
popd
exit /b %result%
:missing
echo Prepare the village first with tools\prepare.ps1 from PowerShell.
pause
popd
exit /b 1
