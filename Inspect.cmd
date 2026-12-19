@echo off
setlocal
pushd "%~dp0"
if not exist "out\EnglandRPG.exe" goto missing
echo.
echo    EnglandRPG    /    Phase 2B    /    Vulkan
echo.
echo    1    Walk to the opening with the elder outside
echo    2    Black Elder in the wind
echo    3    Hard Orange jug
echo    4    Moving light and shutter test
echo    5    Off-camera reflection
echo    6    Glass
echo    7    Diffuse room
echo    8    Opening without the elder
echo    0    Original fruit placement with the elder
echo    9    Exit
echo.
echo    WASD moves. Q and E fly, C switches between walking and flying in the room.
echo    Tab locks or releases mouse look. Left drag looks around. F11 for fullscreen.
echo    Wheel zooms, left Shift slows movement, R resets the view.
echo    Space pauses motion, P follows the camera route, O toggles power.
echo    G toggles the shutter, L the lamp, B the wind. Brackets change exposure.
echo    F compares filters, T shows history and motion, V shows light components.
echo    H switches the highlight curve. Esc releases the mouse or closes.
echo.
choice /c 1234567890 /n /m "   Open a study [0-9] "
if errorlevel 10 goto baseline
if errorlevel 9 goto done
if errorlevel 8 goto isolated
if errorlevel 7 goto room
if errorlevel 6 goto glass
if errorlevel 5 goto reflection
if errorlevel 4 goto slit
if errorlevel 3 goto jug
if errorlevel 2 goto tree
"out\EnglandRPG.exe" --play
goto check
:isolated
set "room=fixtures\aperture\aperture.json"
for %%S in (out\grain\grain out\seated\grain) do (
    if exist "%%S.json" if exist "%%S.bin" if exist "%%S.maps" set "room=%%S.json"
)
set "elder="
goto opening
:baseline
for %%E in (json bin maps) do if not exist "out\grain\grain.%%E" goto missing
if not exist "fixtures\elder\V01.treegen" goto missing
set "room=out\grain\grain.json"
set "elder=--elder fixtures\elder\V01.treegen --leaf-normals surface --micromap auto"
:opening
"out\EnglandRPG.exe" "%room%" %elder% --view --tour --width 1600 --height 900 --nee 16 --bounce-nee 8 --exposure 1.65 --reinhard
goto check
:jug
if not exist "out\studies\J01.json" goto missing
"out\EnglandRPG.exe" "out\studies\J01.json" --view --width 920 --height 920 --nee 4
goto check
:tree
"out\EnglandRPG.exe" "fixtures\elder\V01.treegen" --view --animate --leaf-normals surface --micromap auto --width 1100 --height 900 --exposure 0.75
goto check
:slit
"out\EnglandRPG.exe" "fixtures\slit\slit.json" --view --walk --width 1280 --height 854 --nee 4
goto check
:reflection
"out\EnglandRPG.exe" "fixtures\optics\mirror.json" --view --walk --width 900 --height 900
goto check
:glass
"out\EnglandRPG.exe" "fixtures\optics\glass.json" --view --walk --width 900 --height 900
goto check
:room
"out\EnglandRPG.exe" "fixtures\room\room.json" --view --width 900 --height 900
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
