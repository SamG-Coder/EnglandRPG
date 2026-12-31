"""The locks between York, the pieces of the road north and the castle, for the game: they go into assets/life/roads.json.

    python tools/highlands/north_locks.py FOLDER

FOLDER is that of north_scene.py, for each scene has a zero of its own, and holds
the lane before York of bootham.py as well."""
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import north  # noqa: E402

# half as long is a lock, in metres
HALF = 29.5


def locks(folder):
    zero = {}
    for name in ('york', *north.NAMES):
        file = Path(folder)/name/'zero.json'
        if file.exists():
            zero[name] = np.array(json.loads(file.read_text(encoding="utf8")))
    zero['urquhart'] = np.zeros(3)
    p = north.line()
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    names = ['york', *north.NAMES, 'urquhart']
    for a, b, at in zip(names[:-1], names[1:], north.LOCKS):
        if a not in zero or b not in zero:
            continue
        on = np.linspace(at-HALF, at+HALF, 7)
        q = np.stack([np.interp(on, s, p[:, k]) for k in (0, 1)], 1)
        for one, two, line in ((a, b, q), (b, a, q[::-1])):
            yield {'from': one, 'to': two, 'line': np.round(line-zero[one][:2], 2).tolist(), 'shift': np.round(zero[one]-zero[two], 3).tolist(), 'basis': 'C'}


def main():
    file = ROOT/'assets'/'life'/'roads.json'
    data = json.loads(file.read_text(encoding='utf8'))
    pieces = {'york', *north.NAMES, 'urquhart'}
    data['locks'] = [it for it in data['locks'] if not {it['from'], it['to']} <= pieces]+list(locks(sys.argv[1]))
    text = json.dumps(data, indent=2, ensure_ascii=False)
    # points on one line each, and the points of a line together
    number = r'(-?[\d.]+)'
    text = re.sub(rf'\[\s+{number},\s+{number}\s+\]', r'[\1, \2]', text)
    text = re.sub(rf'\[\s+{number},\s+{number},\s+{number}\s+\]', r'[\1, \2, \3]', text)
    text = re.sub(r'"line": \[(.*?\])\s+\]', lambda it: '"line": ['+re.sub(r'\s+', ' ', it[1]).strip()+']', text, flags=re.S)
    file.write_text(text+'\n', encoding='utf8', newline='\n')
    print(len(data['locks']), 'locks')


if __name__ == '__main__':
    main()
