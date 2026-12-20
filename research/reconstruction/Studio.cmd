@echo off
setlocal
echo EnglandRPG Studio
echo 1 DLSS 4.5 Quality    2 Perspective + extra paths    3 Orthographic adaptive edges
echo M moves the jug. F6 shakes the camera. Space pauses time. Esc exits.
echo Waiting for the shared GPU if another capture is running...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0studio.ps1"
if errorlevel 1 pause
