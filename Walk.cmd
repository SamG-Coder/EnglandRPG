@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
echo EnglandRPG   /   Opening and shutter
echo WASD to move, Q and E for height, left drag to look, Shift for a closer look.
echo Space pauses motion, P follows the walk, R resets, Esc exits.
"out\EnglandRPG.exe"
if not errorlevel 1 goto done
pause
goto done
:missing
echo Build first by running .\tools\prepare.ps1 from PowerShell.
pause
:done
popd
endlocal
