# Filming a walk

`walk.py` films a walk as a small camera on somebody's chest sees it: with a wide lens, a step every 0.55 to 0.7 seconds, looks ahead, to the feet and to the side. The camera is lowest where a foot comes down, and there the engine lets one hear the step. It works in every scene that has a ground to walk on.

`WAY.json` holds the points of the way on the map, in metres, and what there is to see. Only `points` is needed:

```json
{
  "points": [[0, 0], [0.1, 2.8], [-1.1, 5.9], [4, 12]],
  "slow": [0.3],
  "looks": [{"along": 0.3, "to": [0, 400], "seconds": 2.4, "much": 0.6, "pitch": -12}],
  "feet": [0.17, 0.6],
  "end": {"to": [-40, 400], "pitch": -6.5},
  "rest": 5,
  "options": ["--exposure", "0.75", "--filmic", "--weather", "fair", "--dlss-nr", "on"]
}
```

| Entry | What it does |
| --- | --- |
| `slow` | Parts of the way, from nought to one, where he slows down |
| `looks` | From `along` on he looks at the point `to` for so many seconds. `much` is how far he turns his head, one is all the way |
| `feet` | Where he looks down before his feet |
| `end` | When he stands there he looks down once and then up at this point |
| `rest` | Seconds that he stands there |
| `options` | Goes to the engine as it is: weather, light and colours |

```powershell
python -X utf8 tools/film/walk.py route out/film/lane WAY.json SCENE.json
python -X utf8 tools/film/walk.py draft out/film/lane ENGINE.exe SCENE.json
python -X utf8 tools/film/walk.py shoot out/film/lane ENGINE.exe SCENE.json
python -X utf8 tools/film/walk.py cut out/film/lane out/film/lane.mp4
```

`route` takes no time and no graphics card. It does not know walls or trees, so look at the draft. `shoot` renders at 3200 × 1800 and bends each picture to 1920 × 1080 at 60 pictures a second. 105 seconds took 35 minutes on an RTX 5080, and a piece needs up to 22 GB on the drive while it is made. `shoot ... 3` makes piece 3 again alone. The film is rendered picture by picture and is not a recording of the game in real time.

It needs `numpy`, `scipy`, `opencv-python` and `ffmpeg`.
