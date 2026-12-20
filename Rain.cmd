@echo off
setlocal
call "%~dp0Village.cmd" --weather rain %*
exit /b %errorlevel%
