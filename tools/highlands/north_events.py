"""What can happen on the way north, for the game: assets/life/road-events.json.

    python tools/highlands/north_events.py FOLDER

FOLDER is that of north_scene.py. The places are given in metres of the road of
north.py. The game wants them in the measures of the place that shows them."""
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import north  # noqa: E402

ABOUT = ("What can happen on the road north to whoever comes by, on a cart, on a horse or on foot. 'at' is the point of the road where it begins, in the measures of the place, and 'north' the way "
         "that the road goes north there. With 'home' it happens to whoever goes south and not to whoever goes north, with 'cart' only to somebody on a cart. 'odds' are the share of days on which "
         "it does, and on one day nothing happens twice. 'who' are those who come for it. Made by tools/highlands/north_events.py, so change it there. The basis says E for evidence, R for "
         "reconstruction and C for something we decided.")

WATCH, THIEVES = ['road-watch-1', 'road-watch-2'], ['road-robber-1', 'road-robber-2']
LAW = 'R The laws of the march forbade horses, corn, armour and coin to go to the Scots. That they stood at the road here is C'
OATH = 'C Whoever rode into Scotland had to give surety for his horse. That his word is enough here, and that the same men see him come home, is decided'
WOOD = 'R The statute of Winchester has the wood cut back beside the roads because of robbers. These two and their place are C'
# what, piece, metres of the road, whether for the way home, only for a cart, odds, who, basis
EVENTS = (('toll', 'vale', 392., False, True, .34, ['road-forester'], 'R A toll for carts through the forest of the king. The hour and the odds are C'),
          ('robbers', 'vale', 508., False, False, .22, THIEVES, WOOD), ('robbers', 'vale', 532., True, False, .22, THIEVES, WOOD),
          ('wheel', 'vale', 590., False, True, .25, [], 'C'), ('wheel', 'tweed', 1650., True, True, .25, [], 'C'),
          ('search', 'tweed', 1777., False, False, 1., WATCH, LAW), ('oath', 'tweed', 1796., True, False, 1., WATCH, OATH))


def main():
    folder = Path(sys.argv[1])
    p = north.line()
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    out = []
    for what, place, metres, home, cart, odds, who, basis in EVENTS:
        zero = np.array(json.loads((folder/place/'zero.json').read_text(encoding="utf8")))[:2]
        k = int(np.searchsorted(s, metres))
        way = p[k+4]-p[k-4]
        out.append(dict(what=what, place=place, at=np.round(p[k]-zero, 2).tolist(), north=np.round(way/np.hypot(*way), 4).tolist(),
                        **({'home': True} if home else {}), **({'cart': True} if cart else {}), odds=odds, who=who, basis=basis))
    text = json.dumps(dict(about=ABOUT, events=out), ensure_ascii=False, indent=1)
    text = re.sub(r'\[\s+([^\[\]]*?)\s+\]', lambda it: '['+re.sub(r',\s+', ', ', it[1])+']', text)
    (HERE.parent.parent/'assets/life/road-events.json').write_text(text+'\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
