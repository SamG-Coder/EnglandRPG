@echo off
setlocal
echo EnglandRPG Studio - 3840 x 2160 - F11 toggles fullscreen
echo 1 DLSS 4.5 Quality    2 Perspective + extra paths    3 Orthographic adaptive edges
echo M moves the jug. F6 shakes the camera. U and I toggle lights. N toggles fire.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0studio.ps1" -FourK -Fullscreen -Ortho
if errorlevel 1 pause
