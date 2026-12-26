@echo off
rem The winter wood above the river. WASD walks, Shift runs, the mouse looks, Esc has the menu.
rem A way goes down to the shore, and in the river one can swim: W swims, S stays on the spot.
rem It has settings of its own, taken over from the game when it is opened for the first time.
setlocal
set "PLACE=%~dp0out\bluff\play"
if not exist "%PLACE%\EnglandRPG.exe" goto missing
if not exist "%PLACE%\scene\bluff.json" goto missing
set "ENGLANDRPG_SETTINGS_DIR=%PLACE%\settings"
if not exist "%PLACE%\settings\settings.json" (
  mkdir "%PLACE%\settings" 2>nul
  copy "%LOCALAPPDATA%\EnglandRPG\settings.json" "%PLACE%\settings\" >nul 2>&1
)
rem The files of NVIDIA lie in this folder or, for a worktree, in the main one.
for %%D in ("%~dp0..\..\..\out" "%~dp0out") do (
  if exist "%%~fD\dlss" set "ENGLANDRPG_DLSS_DIR=%%~fD\dlss"
  if exist "%%~fD\streamline" set "ENGLANDRPG_STREAMLINE_DIR=%%~fD\streamline"
)
set "LIGHT=--exposure 0.75 --filmic --weather fair --nr-profile natural"
set "COLOUR=--nr-layer sky=1,0,0,0 --nr-colour leaves=20,8,-16,50 --nr-colour stone=11,18,-16,25 --nr-colour sky=-50,-11,10,-11 --nr-colour bark=0,1,6,46 --nr-colour other=-5,5,0,20 --nr-colour water=14,10,-2,50 --nr-colour soil=12,13,-16,38 --nr-soft-colour on"
pushd "%PLACE%"
start "" "%PLACE%\EnglandRPG.exe" scene\bluff.json --view --grounded --animate --camera 0,0,1.65 0,9.9477,0.6290 105.530 --leaf-normals surface --micromap auto --nee 2 --bounce-nee 1 --depth 8 --coverage 4 %LIGHT% %COLOUR% %*
popd
exit /b 0
:missing
echo The wood has not been built yet. See tools\bluff\README.md.
pause
exit /b 1
