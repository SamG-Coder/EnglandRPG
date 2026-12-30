"""Every search over a finished scene in one go, and one page of what it found.

    python tools/look_over.py SCENE.json FOLDER [--with ADDITION.json ...]

check_scene.py counts it against the limits of the program. bare.py looks for
ground with nothing on it, repeats.py for maps that come again and again, and
scan.py for faces that are too large, edges in steps of a grid, copies beside
their like and maps that are pulled. FOLDER gets what each of them wrote, the
pictures and FOUND.md. The last line says how many of the measures below are
missed, and so does the exit code. What may stay as it is, for a ploughed field
is bare, stands with its reason in FOLDER/kept.json: {"bare": "...", ...}.

--with lays additions over a prepared village first, as the game does, and searches what
comes of it (together.py).
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import together

HERE = Path(__file__).resolve().parent
# Of all land so much may lie farther than two metres from the next thing, in
# hundredths, and so much of it may be a lawn, green and three metres from anything
# taller than a hand; and so many square metres of one kind of piece may show a map that
# comes again within a metre.
BARE, LAWN, AGAIN, WITHIN = 2., 5., 40., 1.
# Findings of scan.py by the kind, that a scene may have.
FOUND = {'Coarse': 0, 'Squares': 0, 'Repeats': 0, 'Stretch': 0}


def run(folder, name, *words):
    done = subprocess.run([sys.executable, *map(str, words)], capture_output=True, text=True, encoding='utf8', errors='replace')
    text = done.stdout+done.stderr
    (folder/f'{name}.txt').write_text(text, encoding='utf8')
    return done.returncode, text


def bare(text):
    """Share of the land that is farther than two metres from anything, and the worst places."""
    text = text.split('\nlawn:')[0]
    land = float(re.search(r'all land ([\d.]+) ha', text)[1])
    far = sum(float(x) for x in re.findall(r'([\d.]+) ha more than 2\.0 m', text))
    return 100.*far/max(land, 1e-9), re.findall(r'^ *\d+ +(-?[\d.]+) +(-?[\d.]+) +([\d.]+) m', text, re.M)[:12]


def lawn(text):
    """The same for green ground without anything taller than a hand."""
    land, rest = float(re.search(r'all land ([\d.]+) ha', text)[1]), text.split('\nlawn:')[1]
    far = float(re.search(r'([\d.]+) ha more than 3\.0 m', rest)[1])
    return 100.*far/max(land, 1e-9), re.findall(r'^ *\d+ +(-?[\d.]+) +(-?[\d.]+) +([\d.]+) m', rest, re.M)[:8]


def again(text):
    """Pieces on which a map comes again too soon: map, piece, square metres, metres."""
    rows = re.findall(r'^(\S+) +(.+?) +(\d+) +([\d.]+) m +[\d.]+$', text, re.M)
    return [(m, p.strip(), int(a), float(d)) for m, p, a, d in rows if float(d) < WITHIN and int(a) > AGAIN]


def main():
    scene, folder = Path(sys.argv[1]), Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    if sys.argv[3:4] == ['--with']:
        scene = together.joined(scene, folder/f'{scene.stem}.json', sys.argv[4:])
    kept = json.loads((folder/'kept.json').read_text(encoding='utf8')) if (folder/'kept.json').exists() else {}
    jobs = {'limits': (HERE/'check_scene.py', scene), 'bare': (HERE/'city/bare.py', scene, folder/'bare.png'),
            'again': (HERE/'way/repeats.py', scene), 'scan': (HERE/'scan.py', scene, '--out', folder/'scan')}
    with ThreadPoolExecutor(2) as pool:
        said = dict(zip(jobs, pool.map(lambda k: run(folder, k, *jobs[k]), jobs)))
    page, missed = [f'# {scene.stem}\n'], []

    def tell(key, good, line, rows=()):
        why = kept.get(key)
        if not good and not why:
            missed.append(key)
        page.append(f"- {'ok' if good else 'kept' if why else 'MISSED'}  **{key}**: {line}{f' ({why})' if why and not good else ''}")
        page.extend(f'    - {row}' for row in rows if not good)
    code, text = said['limits']
    tell('limits', code == 0, 'within all limits' if code == 0 else 'refused or too much, see limits.txt')
    code, text = said['bare']
    if code:
        tell('bare', False, 'the search failed, see bare.txt')
    else:
        share, worst = bare(text)
        tell('bare', share <= BARE, f'{share:.1f} % of the land is farther than 2 m from anything', [f'{x}, {y}: nothing within {r} m' for x, y, r in worst])
        share, worst = lawn(text)
        tell('lawn', share <= LAWN, f'{share:.1f} % of the land is green and farther than 3 m from anything taller than a hand',
             [f'{x}, {y}: nothing taller within {r} m' for x, y, r in worst])
    code, text = said['again']
    rows = again(text)
    tell('again', bool(text) and 'Traceback' not in text and not rows, f'{len(rows)} kinds of piece show a map again within {WITHIN:g} m',
         [f'{m} on {p}: {a} square metres, again after {d} m' for m, p, a, d in sorted(rows, key=lambda r: -r[2])[:15]])
    code, text = said['scan']
    counts = {k: int(n) for k, n in re.findall(r'^(\w+) \((\d+)\)$', text, re.M)}
    counts['Repeats'] = sum(int(n) for n in re.findall(r'^Repeated \w+ \((\d+)\)$', text, re.M))
    for k, most in FOUND.items():
        worst = [re.sub(r'^ *\d* *'+k+' +', '', row) for row in re.findall(rf'^ *\d* +{k} +\(.*$', text, re.M)]
        tell(k.lower(), code == 0 and counts.get(k, 1) <= most, f'{counts.get(k, "?")} places, see scan.txt', worst[:8])
    page.append(f"\n{len(missed)} missed{': ' if missed else ''}{', '.join(missed)}")
    (folder/'FOUND.md').write_text('\n'.join(page)+'\n', encoding='utf8')
    print('\n'.join(page))
    sys.exit(min(len(missed), 100))


if __name__ == '__main__':
    main()
