"""Draws the maps of the game anew from its own numbers.

    python tools/map/draw.py OUT_FOLDER [country] [north] [glen]

For each sheet it writes a picture of the skin, clear where the skin ends, and a
JSON with its size, a grid for each place that leads from metres to pixels, and the
boxes of the names. docs/history/map.md says what the sheets follow."""
import json
import sys
import time
from pathlib import Path

import skin


def country():
    from sheet_country import Country
    c = Country()
    return c.draw(), c.grids(skin.PAD[:2]), dict(seed=5, seam=2010, folds=(('y', 950), ('x', 1010)))


def north():
    from sheet_north import North
    c = North()
    return c.draw(), c.grids(skin.PAD[:2]), dict(seed=77, folds=(('y', 930), ('x', 1490)))


def glen():
    from sheet_glen import Glen
    c = Glen()
    return c.draw(), c.grids(skin.PAD[:2]), dict(seed=211, folds=(('y', 640), ('y', 1270), ('x', 760), ('x', 1510), ('x', 2260)))


def table(sheet, grids, pad=skin.PAD):
    """What the game reads."""
    move = (*pad[:2], *pad[:2])
    names = [dict(text=q['text'], box=[int(a+b) for a, b in zip(q['box'], move)]) for q in sheet.names]
    return dict(size=[sheet.size[0]+pad[0]+pad[2], sheet.size[1]+pad[1]+pad[3]], places=grids, names=names)


def main(folder, *which):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in which or ('country', 'north', 'glen'):
        begun = time.time()
        sheet, grids, how = globals()[name]()
        skin.save(skin.finish(sheet, **how), folder/f'{name}.png')
        (folder/f'{name}.json').write_text(json.dumps(table(sheet, grids), separators=(',', ':'))+'\n', encoding='utf-8', newline='\n')
        print(name, f'{time.time()-begun:.0f} s', f'{(folder/f"{name}.png").stat().st_size/1e6:.1f} MB')


if __name__ == '__main__':
    main(*sys.argv[1:])
