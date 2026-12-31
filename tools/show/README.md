# Fireworks over York

A display of fireworks that runs in the game, at night, over any place.

    python tools/show/york.py york.json york-sound.json
    englandrpg.exe <scene and options of York> --fireworks york.json

* `shells.py` knows the shells: calibre, height, spread, burning time and colour. A shell flies as the air lets it,
  and so does every star that comes out of it.
* `york.py` is the display itself, five minutes from boats on the Ouse, the bridge, the castle and the Minster.
* `shots.py` says where a film of it is taken from.
* `pack.py` packs the takes of the sounds into `assets/audio/show`. The game looks for them in a folder `sounds`
  beside the file of the display.

In the game `src/show.rs` says what burns at a moment and what it lights up, `src/renderer/show.rs` and the shaders
`stars*.comp` and `show*.glsl` draw it, and `src/sound/sky.rs` lets it be heard, as late as sound needs for its way.

What is measured and what is not: the speed at the mortar, the height and the spread of each calibre are those of
Poulton and Kosanke, "Fireworks and their hazards" (Fire Engineering, June 1995). How many stars a shell holds, how
big they are and how long they burn is a reasonable reconstruction. There were no such fireworks in England in the
time of the game. They are there for New Year.
