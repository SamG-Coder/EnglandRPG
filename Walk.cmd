@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
echo EnglandRPG   /   Walk to the opening
echo WASD to walk, hold Shift to run, click to look, Tab to release, F11 for fullscreen.
echo Q and E for flight, C to return to the floor. Brackets change exposure.
echo O switches power. J moves the panel instantly. K snaps the shutter open or closed.
echo L resumes panel travel. G resumes shutter travel.
echo Space pauses motion, P follows the walk, R resets, Esc releases the mouse or exits.
"out\EnglandRPG.exe" --play %*
if not errorlevel 1 goto done
pause
goto done
:missing
echo Build first by running .\tools\prepare.ps1 from PowerShell.
pause
:done
popd
endlocal
