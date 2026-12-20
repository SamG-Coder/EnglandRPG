@echo off
setlocal
rem Use the prepared Village, including its ordinary movement and Options.
call "%~dp0Village.cmd" --width 2560 --height 1440 --fullscreen --dlss quality --dlss-nr on --nr-profile natural --camera -66.92,-290.9,-13.040777 -65.1374,-294.39853,-13.804013 80 --grounded %*
exit /b %errorlevel%
