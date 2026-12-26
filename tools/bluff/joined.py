"""Does anything float? Looks at the wood as it is drawn, not as it was meant.
    python -X utf8 tools/bluff/joined.py LINES TREES [near | far]
Every piece has to touch another one, and so on down to a foot in the ground."""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
import maps  # noqa: E402,F401
import spur  # noqa: E402
import trunks  # noqa: E402
import limbs  # noqa: E402

def drawn(work):
    """Runs work and keeps the middle and thickness of all that it would draw.
    The surfaces themselves are not made, which takes most of the time."""
    kept, tubes, stem = [], trunks.tubes, trunks.stem

    def note(mesh, p, r, *more):
        kept.extend(zip(np.asarray(p, float), np.broadcast_to(r, np.shape(p)[:2]).astype(float)))

    def bark(mesh, line, thin, seed, relief, *more, **named):
        kept.append((np.asarray(line, float), np.asarray(thin, float)-relief))
    trunks.tubes, trunks.stem = note, bark
    try:
        return work(), kept
    finally:
        trunks.tubes, trunks.stem = tubes, stem


def main():
    lines, folder = Path(sys.argv[1]), Path(sys.argv[2])
    for name in ('bark oak', 'bark red oak', 'bark beech', 'bark maple'):
        if name not in kit.KIND:
            maps.register(name, None, 1.)
    part, total = (sys.argv[3:] or ['both'])[0], 0
    if part != 'far':
        total += near(lines)
    if part != 'near':
        total += far(limbs.Forms(lines), folder)
    sys.exit(total > 0)


def near(lines):
    (_, _, _, fine, _), kept = drawn(lambda: limbs.everything(lines))
    bad = limbs.loose(kept, spur.height)
    print(f'in the photograph and round it: {len(kept)} pieces, {len(bad)} float')
    for k in bad[:12]:
        p, r = kept[k]
        print('   ', np.round(p[0], 2), 'long %.2f thick %.4f' % (np.linalg.norm(np.diff(p, axis=0), axis=1).sum(), 2.*r[0]))
    total = len(bad)
    if fine:
        tree = cKDTree(np.concatenate([np.stack([np.linspace(u, v, 12) for u, v in zip(p[:-1], p[1:])]).reshape(-1, 3) for p, r in kept if r.min() < .03]))
        off = int((tree.query(np.array([q for q, _ in fine]))[0] > .02).sum())
        print(f'hanging leaves: {len(fine)} places, {off} not on a twig')
        total += off
    return total


def far(forms, folder):
    total = 0
    flat = lambda x, y: 0.*np.asarray(x)
    jobs = [(f'oak-{k:02}', lambda k=k: limbs.far_tree(forms, k)) for k in range(12)]
    jobs += [(n, lambda n=n, sp=sp: trunks.lone(folder, n, sp, .9)) for n, (sp, _) in {**trunks.YOUNG, **trunks.BRUSH}.items()]
    for name, work in jobs:
        _, kept = drawn(work)
        bad = limbs.loose(kept, flat)
        total += len(bad)
        print(f'{name}: {len(kept)} pieces, {len(bad)} float')
    return total


if __name__ == '__main__':
    main()
