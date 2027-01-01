# Listening to the Village

[Audio controls](../../running.md#audio) · [Weather](weather.md) · [Recordings and generation](../../../assets/audio/README.md)

## A walk through rain

Start [Rain.cmd](../../../Rain.cmd). Move from exposed ruts to the verge, then cross the cottage sill. Listen to the shift from direct rainfall to small taps above the room. Stop in the nave to hear the flagstone return, then turn along the pond without moving to check where the water is. **After rain** keeps the wet footfalls while the rainfall dies away.

## How the sound follows the scene

[One compute group](../../../shaders/listen.comp) samples the path tracer’s acceleration structure at the listener. The two foot probes use the actual left and right contact positions, ground coverage, rain exposure and soil film. They also check the water surface between foot and eye so wading stays audible beyond ankle depth. A further 38 probes sample surfaces struck along the direction of rainfall. The final 24 inspect the surrounding walls and openings near ear height.

The CPU reads 1 KiB after the existing frame fence. [Gait](../../../src/sound.rs) integrates horizontal displacement after collision response. A stride depends on speed and load. It resets across cuts, flight and long pauses. Each step chooses a different contact from a per-material set of eight. Blending occurs at the contact, so one foot can be on a board while the other is still on the path.

The [mixer](../../../src/sound/mix.rs) places pond and canopy sounds relative to the camera. Openings admit outside rain. Shelter changes both the spectrum and the proportion of roof impacts. Early returns and four damped delays respond to the enclosed fraction and nearby hard surfaces. This approximates the acoustics of an opening or a masonry room. It does not trace individual sound waves or simulate the exact roof construction. At present a few materials share responses, including ceramic with stone, and cloth with straw.

The device receives bounded updates through a small queue. It resamples from the decoded bank at the system output rate and mixes in stereo, with a mono fold-down when necessary. The callback uses preallocated storage. If the default device cannot be opened, rendering continues silently. Use `--mute` to skip the live stream and the listener work.

## Roofs in the rain

[eaves.glsl](../../../shaders/eaves.glsl) finds where a roof ends above open ground in the grid of first contacts, and a few rays from above find its very edge. No scene has to mark anything. What has come together on the way down the roof says how much drips there: single drops that swell, let go and burst below, or threads in a downpour. The same places are drawn by [rain_fall.comp](../../../shaders/rain_fall.comp), wet the ground and put rings on water, and are heard on the side where they are. They go on for a while after the rain. Tiles, thatch, threads, drops and a running gutter have recordings of their own.

## Music

[music.rs](../../../src/sound/music.rs) picks a piece for the place, the hour and a fight, plays it to its end and leaves some minutes of quiet. While a menu, the book or the map is open the world is silent and the music goes on. It is read beside the game, one at a time. **Music** in the audio options says how loud it is. What is known of the music of the time is in [music.md](../../history/music.md).

## Blows and flames

Everything that comes down has [three to six takes](../../../src/sound/blow.rs), from the cords of a whip to a drop from wet clothes. Each time it is another one than before, and a little higher or lower. What comes from afar loses its bright part first. The recordings carry their own loudness, so that a staff on the ground stays far below a sword on a sword. Up to eight can be heard over each other.

[A torch](../../../src/sound/flame.rs) has a recording for the flame that is held still, one for the roar when it is swung or carried at a run, and one for drops that hiss on it. They go over into each other with its speed through the air.

The air past a blade, a whip or an axe is the one sound that is still computed. Its note follows the speed of the mouse from sample to sample. A recording that was sped up and slowed down lost against it twice.

## A place with sounds of its own

A scene can bring recordings that belong to it alone. `NAME.sounds.json` lies beside `NAME.json` and names 48 kHz mono Ogg Vorbis files in the folder `sounds` next to it. Without that file a place sounds as before. [place.rs](../../../src/sound/place.rs) reads four kinds:

| In the file | What it is |
| --- | --- |
| `beds` | Something steady that loops. `gusts` lets it swell with the wind. With a line in `from` it comes from the nearest point of that line, as loud as it gets within `near` metres |
| `calls` | Single sounds that come now and then, each time another take, from one of the places in `from` that lies between the two distances in `metres` |
| `hours`, `rain` | For both of these: from which hour to which they are heard, and how much of them is left in the rain |
| `tolls` | A bell: at which hours it strikes and how often. The nearest one in `from` is heard |
| `floor` | Two packs of eight footsteps and a chart that says how much of the second one lies where |
| `floor.twigs` | What some steps on the first floor break |

The village, the road and York have such plans inside the game, written by [places.py](../../../tools/audio/places.py). When he goes over from one place into the next, one fades and the other rises.

Steps on boards and in water stay those of the game. The volume for the place follows **Rain** in the audio options, and its floor follows **Footsteps**. The winter wood on the [branch of that name](https://github.com/SamG-Coder/EnglandRPG/tree/winter-wood/tools/bluff) uses this.

## Reproduce the listening test

From the root of a prepared Village, use a fresh route name and recording directory. The timing run writes the audio and report without saving a movie.

```powershell
python tools/studio/sound_walk.py out/holding/listen.json
.\out\EnglandRPG.exe out/holding/village.json --plantings out/holding/village.plants.json --leaf-normals surface --micromap auto --route out/holding/listen.json --sequence out/holding/listen-test --record timing --soundtrack --width 1280 --height 720 --depth 8 --nee 2 --bounce-nee 1 --coverage 4 --exposure .95 --filmic --seed 1 --warmup 6 --temporal --dlss quality
```

Each route pose advances audio by 800 stereo frames at 48 kHz, independently of GPU time. Use 60 Hz routes with a ground-level walking camera. A `cut` resets the stride. Each entry of `report.json` includes `sound` and an optional `footfall` with the selected foot and surface. Recordings use full mix levels independent of the player's settings.

| Seconds | Listening check |
| --- | --- |
| 0–5 | Dry dirt into grass |
| 5–11 | Drizzle, then a run in a downpour |
| 11–21 | Cottage sill, sheltered earth, turn towards the hearth, exit |
| 21–27 | Stone in the nave and a stationary hold |
| 27–39 | Pond direction, walk into water, run out |
| 39–44 | Wet ground in clearing weather |

Use `--record movie` without keyframes for synchronized RGBA video. At 1280 × 720 the raw 44-second stream occupies about 9.7 GB. An example from inside the new movie directory is

```powershell
ffmpeg -n -f rawvideo -pixel_format rgba -video_size 1280x720 -framerate 60 -i preview.rgba -i sound.wav -c:v libx264 -crf 17 -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -movflags +faststart walk.mp4
```
