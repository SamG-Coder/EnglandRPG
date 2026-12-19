# Check the game in motion

Start [Village.cmd](../../../Village.cmd) for live play. Click to look, move with WASD and hold Shift to run. Try looking up at the roof as you pass the gate, through the house door as you enter and across the stone screen inside the church. Press 6 for a hard cut to the nave. Esc releases the cursor.

## Repeat a walk

The [route generator](../../../src/footing/review_walks.rs) takes four collision steps per 60 Hz frame on the prepared village. It checks terrain height, footing and the continuity of joined takes. The review walks keep the earlier speed limit of 1.25 m/s for comparison across builds. Interactive walking and running use separate speeds.

| Ten-second routes | What to inspect |
|---|---|
| `gate` and `hearth` | Yard to open door, changing light on the back wall, tongue of flame under the pot |
| `board` | Apparent delay and contact shadows as the camera approaches the dough board |
| `porch` and `nave` | Exterior to dim stone, then across the screen to the chancel windows |
| `thatch` | Barn hip at frames 142–187, worn edge at 554–599, and the walk between |
| `descent` and `oven` | Lane to working surface by the oven |
| `clouds` and `bank` | Changing cloud cover, grass roots, wet margin and reflections |

These are ten separate 600-frame routes. The 3,600-frame `village` reel joins gate to hearth and descent to oven, then visits the sky and bank. Its four takes share a continuous weather clock. Pauses in the gaze leave grass, sky and fire active.

In a PowerShell session configured for the [local build](../../../README.md), choose new output directories for each trial. The generator and recorder preserve prior runs.

~~~powershell
$env:ENGLANDRPG_SITE = 'out/holding/village.json'
$env:ENGLANDRPG_ROUTES = 'out/holding/look/new-routes'
cargo test --release --locked author_village_replays -- --ignored --nocapture
if ($LASTEXITCODE) { throw 'Walk checks failed' }

$review = @(
    $env:ENGLANDRPG_SITE, '--temporal', '--dlss', 'quality',
    '--width', '1600', '--height', '900', '--warmup', '6',
    '--leaf-normals', 'surface', '--micromap', 'auto',
    '--depth', '8', '--nee', '2', '--bounce-nee', '1', '--coverage', '4',
    '--exposure', '0.95', '--filmic'
)
./out/EnglandRPG.exe @review --record movie --frames 600 --route out/holding/look/new-routes/nave.json --sequence out/holding/look/new-nave --keyframes 0,1,3,7,31,144,145,159,189,384,554,559,599
~~~

`--keyframes` saves selected PNGs. Every intervening step still traces rays and updates reconstruction. To time a walk without copying each displayed frame, change the output directory, remove `--keyframes` and its argument and use `--record timing`. Host time includes the GPU fence. For interactive window timing see [presentation](../motion/pacing.md).

## Record the complete minute

Allow 20,736,000,000 bytes for the uncompressed 1600 × 900 RGBA stream, plus space for the video. The recorder writes one frame per step even on a slower machine. The encoded playback rate says nothing about the game's frame rate.

~~~powershell
./out/EnglandRPG.exe @review --record movie --frames 3600 --route out/holding/look/new-routes/village.json --sequence out/holding/look/new-film
if ($LASTEXITCODE) { throw 'Recording failed' }
ffmpeg.exe -n -f rawvideo -pixel_format rgba -video_size 1600x900 -framerate 60 -i out/holding/look/new-film/preview.rgba -c:v libx264 -crf 14 -vf 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p' -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart out/holding/look/new-film.mp4
ffprobe.exe -v error -count_frames -select_streams v:0 -show_entries stream=width,height,nb_read_frames,avg_frame_rate,duration out/holding/look/new-film.mp4
~~~

Look for 3,600 decoded frames over 60 seconds. Use the lossless PNG checks for fine detail and light changes. Video compression can add its own noise and blur.
