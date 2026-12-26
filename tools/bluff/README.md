# A winter wood above a river

![Bare trees with long shadows on a spur above a wide river](winter-wood.webp)

The picture comes from the engine, from the place where the photograph was taken.

A place of its own, made after one photograph and apart from the village. `Bluff.cmd` in the main folder opens it. WASD walks, Shift runs, a click takes the mouse, Esc has the menu. A trodden way goes from the edge of the spur across the slope down to a gravel shore, and in the river one can wade and swim, with W to swim and S to stay on the spot. It keeps its settings in `out/bluff/play/settings`, taken over from the game at the first start.

The photograph, the pictures made from it and all that is built stay in `out/bluff` and out of Git.

| File | What it does |
| --- | --- |
| `view.py` | The camera of the photograph, the edge, the ridge and the 29 stems, measured in its pixels |
| `spur.py` | The ground, the shore, the river with its bed and the other shore |
| `descent.py` | The way down. It is found on the slope, no steeper than one walks with ease |
| `trace.py` | Reads every limb and twig off the photograph and off a sheet of whole trees |
| `limbs.py` | Makes solid trees of those lines, each fastened to what carries it |
| `trunks.py`, `trees.mjs` | Bark with real plates and furrows, young trees and bushes from TreeGen |
| `loose.py`, `maps.py` | Leaves, gravel, rolled stones, driftwood, twigs and the fine grain of the surfaces with the waves of the river |
| `sounds.py`, `sounds.json` | What one hears there: wind, water, leaves, a few birds and the steps |
| `make.py` | Puts it all together and writes the scene |
| `joined.py` | Checks that no piece of wood floats |
| `compare.py`, `match.py` | The engine's picture against the photograph, square by square, and the colours for each material |
| `clouds.py` | Looks for the piece of sky that is most like the one in the photograph |
| `film.py` | Films the walk down to the river as a small camera on somebody's chest sees it |

What the photograph does not show, which is the tops of the trees and the wood to the sides and behind, follows pictures that were generated from it. They are guides and not evidence of the real place.

```powershell
python -X utf8 tools/bluff/trace.py CANVAS ROWS_ABOVE SHEET out/bluff/trace/wood.npz
python -X utf8 tools/bluff/make.py out/bluff/two VILLAGE
python -X utf8 tools/bluff/joined.py out/bluff/trace/wood.npz out/bluff/trees
python -X utf8 tools/bluff/sounds.py make out/bluff/sound/takes
python -X utf8 tools/bluff/sounds.py lay out/bluff/sound/takes out/bluff/two/bluff.json
```

The recordings were generated with the Sound plugin of Codex and are kept with the scene. [Listening to the Village](../../docs/engineering/holding/sound.md#a-place-with-sounds-of-its-own) describes the file that `sounds.py` writes.

The finished files and the engine then go to `out/bluff/play/scene` and `out/bluff/play/EnglandRPG.exe`. Whether one can walk everywhere without falling is tested by `a_wanderer_stays_on_the_ground_of_a_place` with `ENGLANDRPG_PLACE` set to the scene. `he_goes_a_way_through_a_place_and_its_water` walks from point to point down to the river, swims and comes back. It takes the points from `ENGLANDRPG_WAY`, and `descent.py` prints those of the way.

`film.py` works out how somebody goes down there: 135 steps, slower in the bends and where it is steep, with looks ahead, to the feet and out to the river. The camera is lowest where a foot comes down, and there the engine lets one hear the step. It records a small draft with the sound, renders the walk in pieces at 3200 × 1800, bends each picture as a wide lens does, and joins them:

```powershell
python -X utf8 tools/bluff/film.py route out/bluff/film
python -X utf8 tools/bluff/film.py draft out/bluff/film out/bluff/play/EnglandRPG.exe out/bluff/play/scene/bluff.json
python -X utf8 tools/bluff/film.py shoot out/bluff/film out/bluff/play/EnglandRPG.exe out/bluff/play/scene/bluff.json
python -X utf8 tools/bluff/film.py cut out/bluff/film out/bluff/walk.mp4
```

The river lets one swim out to about 65 metres from the shore and 38 to either side. One cannot dive there or drown, and the swimmer has no body that could be seen.
