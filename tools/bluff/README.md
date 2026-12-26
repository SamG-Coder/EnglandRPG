# A winter wood above a river

A place of its own, made after one photograph and apart from the village. `Bluff.cmd` in the main folder opens it. WASD walks, Shift runs, a click takes the mouse, Esc has the menu. It keeps its settings in `out/bluff/play/settings`, taken over from the game at the first start.

The photograph, the pictures made from it and all that is built stay in `out/bluff` and out of Git.

| File | What it does |
| --- | --- |
| `view.py` | The camera of the photograph, the edge, the ridge and the 29 stems, measured in its pixels |
| `spur.py` | The ground, the river and the other shore |
| `trace.py` | Reads every limb and twig off the photograph and off a sheet of whole trees |
| `limbs.py` | Makes solid trees of those lines, each fastened to what carries it |
| `trunks.py`, `trees.mjs` | Bark with real plates and furrows, young trees and bushes from TreeGen |
| `loose.py`, `maps.py` | Leaves, stones, twigs and the fine grain of the surfaces |
| `make.py` | Puts it all together and writes the scene |
| `joined.py` | Checks that no piece of wood floats |
| `compare.py`, `match.py` | The engine's picture against the photograph, square by square, and the colours for each material |
| `clouds.py` | Looks for the piece of sky that is most like the one in the photograph |

What the photograph does not show, which is the tops of the trees and the wood to the sides and behind, follows pictures that were generated from it. They are guides and not evidence of the real place.

```powershell
python -X utf8 tools/bluff/trace.py CANVAS ROWS_ABOVE SHEET out/bluff/trace/wood.npz
python -X utf8 tools/bluff/make.py out/bluff/one VILLAGE
python -X utf8 tools/bluff/joined.py out/bluff/trace/wood.npz out/bluff/trees
```

The finished files and the engine then go to `out/bluff/play/scene` and `out/bluff/play/EnglandRPG.exe`. Whether one can walk everywhere without falling is tested by `a_wanderer_stays_on_the_ground_of_a_place` with `ENGLANDRPG_PLACE` set to the scene.
