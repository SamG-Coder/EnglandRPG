@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
if not exist "out\holding\village.json" goto missing
echo EnglandRPG    /    Wharram Percy    /    September 1368
echo WASD walks. Hold Shift to run. Click inside to hide the cursor and look.
echo Tab releases or captures the mouse.
echo Follow the lane through the open gate. Press R to return here.
echo 1 lane    2 cart    3 dough    4 oven    5 churchyard    6 nave
echo 7 pond    8 garden    9 north house    0 east house    F7 North Manor barn
echo F8 takes you to the gate. Look at the end and press X to move or stop it.
echo X lifts the trough, puts it back or sets it down at the oven.
echo DLSS 4.5 Quality. F1 controls. F11 fullscreen.
echo Esc releases the mouse or exits.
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
