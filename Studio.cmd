@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
if not exist "out\studio\room.json" goto missing
echo EnglandRPG   /   Lighting studio
echo U toggles the warm key. I toggles the cool fill. O toggles all power.
echo N toggles the hearth. M moves the jug or returns it to its mark.
echo F6 starts a camera shake and a sharp jolt, then returns to your view.
echo J moves the key instantly. K moves the shutter instantly.
echo Space runs or pauses the experiment. L and G toggle continuous motion.
echo Brackets adjust exposure. R resets. F11 toggles fullscreen.
"out\EnglandRPG.exe" out/studio/room.json --view --experiment --animate --width 1600 --height 900 --depth 10 --nee 2 --bounce-nee 1 --filmic --exposure 2.3 --dlss quality %*
set "result=%errorlevel%"
if not "%result%"=="0" pause
popd
exit /b %result%
:missing
echo Prepare the lighting studio with tools\prepare.ps1 -BuildSet Studio first.
pause
popd
exit /b 1
