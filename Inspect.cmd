@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
echo.
echo    EnglandRPG    /    Vulkan study viewer
echo.
echo    1    Hard Orange jug
echo    2    Black Elder
echo    3    Diffuse room
echo    4    Exit
echo.
echo    WASD moves, Q and E change height, left drag looks around.
echo    Wheel zooms, left Shift slows movement, R resets the view.
echo    F toggles filtering, [ and ] change exposure, Esc closes.
echo.
choice /c 1234 /n /m "   Open a study [1-4] "
if errorlevel 4 goto done
if errorlevel 3 goto room
if errorlevel 2 goto tree
if not exist "out\studies\J01.json" goto missing
"out\EnglandRPG.exe" "out\studies\J01.json" --view --filter
goto check
:tree
"out\EnglandRPG.exe" "fixtures\elder\V01.treegen" --view --filter --exposure 0.75
goto check
:room
"out\EnglandRPG.exe" "fixtures\room\room.json" --view --filter
:check
if not errorlevel 1 goto done
echo See the error above. The viewer requires Vulkan hardware ray queries.
pause
goto done
:missing
echo Build first by running .\tools\prepare.ps1 from PowerShell.
pause
:done
popd
endlocal
