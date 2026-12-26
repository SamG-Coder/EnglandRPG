# Working after a photograph

Two tools for a place that is made after a photograph. Both need a picture of the engine from where the photograph was taken: the same eye, the same direction and the same lens. The photographs are references and stay out of Git, and so does everything that comes out here.

Take the same view three times, as it is, with `--nr-view depth` and with `--nr-view layers`. The depth view is black at a quarter of a metre, every doubling is as much lighter as the last, and the sky is white.

```powershell
python -X utf8 tools/photo/compare.py ENGINE.png PHOTO.png out/photo/barn --depth DEPTH.png
python -X utf8 tools/photo/colours.py ENGINE.png LAYERS.png PHOTO.png PATCHES.json OLD.args > NEW.args
```

`compare.py` cuts both pictures into 100 by 100 squares and says where they differ, by light, by colour and by how busy they are. It writes a sheet with the grid, one with the depth, one with the heat, and a list of the worst patches with where they lie in the photograph. With `--photo-depth FAR.npy`, an estimate of the metres to everything in the photograph, it judges the distance as well. A high number is a place to look at and not always a fault: a twig that stands elsewhere counts as much as a wrong stone.

`colours.py` finds the settings `--nr-colour` that bring the colours of each material closest to the photograph. `PATCHES.json` says where a material is seen in it, and the head of the file shows how. Two or three rounds are enough, each with a picture made with the settings of the last one. Very different settings for thin twigs and the sky behind them leave a row of beads; `--nr-soft-colour on` prevents that.
