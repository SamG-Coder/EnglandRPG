"""Check the optional 32-chord post against the seated room before grading.

Run at the project root. The positional contract uses complete vertex records
in triangle-corner order. Reindexing vertices alone is harmless.
"""
from argparse import ArgumentParser
from copy import deepcopy
from functools import lru_cache
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

SEATED = Path("out/seated/grain.json")
ROUNDED = Path("out/rounded/grain.json")
ROOM = 345393, 667788
TREE = 202521, 234359
RINGS, OLD, NEW = 113, 60, 180
START = 287542
END = START + 2*RINGS*OLD
STOP = START + 2*RINGS*NEW
COUNTS = ROOM[0]+(RINGS+2)*(NEW-OLD), ROOM[1]+STOP-END
# Release inputs from the seated fruit verification, independent of its report.
BASE = {
    ".json": "b6980932ac227840bebdd2204e18fb4104961b43013e243921c78c23fbccd748",
    ".bin": "121e3374a7f5e77078620ac17ffb56e0237167de8b4a811e2b9ed48036e68e64",
    ".maps": "4a4a38f29cba16d102d9fad4223e010c08bd45677c621d85e153806d2778b416",
}


def require(flag, message):
    if not flag:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def rounded_header(base):
    require((base["vertices"], base["triangles"]) == ROOM and base["maps"]
            and len(base["parts"]) == 19 and base["parts"][7]["name"].startswith("Upright |")
            and sum(p["triangles"] for p in base["parts"][:7]) == START
            and base["parts"][7]["triangles"] == 16320, "unknown seated partition")
    expected = deepcopy(base)
    expected["vertices"], expected["triangles"] = COUNTS
    expected["parts"][7]["triangles"] += STOP-END
    return expected


def read(scene, counts):
    h = json.loads(scene.read_text(encoding="utf8"))
    n, m = counts
    path = scene.with_suffix(".bin")
    require(path.stat().st_size == n*64 + m*12, "unexpected room binary length")
    v = np.memmap(path, "<f4", "r", shape=(n, 16))
    t = np.memmap(path, "<u4", "r", offset=n*64, shape=(m, 3))
    return h, v, t


def verify_post(v, t, orig):
    ids, labels = np.unique(t, return_inverse=True)
    require(len(ids) == NEW*(RINGS+2)+RINGS+2, "unexpected post UV splits")
    u = v[ids]
    require(np.all(np.isfinite(u)) and np.all(u[:, [11, 15]] == 0.)
            and np.max(abs(np.linalg.norm(u[:, 4:7], axis=1)-1.)) < 1.e-5,
            "post has invalid normal, emission or coverage")
    for attr in (3, 7, 8, 9, 10):
        require(u[:, attr].min() >= 0. and u[:, attr].max() <= (1. if attr < 8 else 2.),
                "post material factor out of bounds")
    # Chart IDs are offsets in the validated four-atlas stream.
    require(np.all(v[t[:-2*NEW], 14] == 16650246) and np.all(v[t[-2*NEW:], 14] == 15728644),
            "post lost its side or end chart")
    for address in (16650246, 15728644):
        old = orig[orig[:, 14] == address, 12:14]
        uv = u[u[:, 14] == address, 12:14]
        # Permit a small change in longitudinal arclength from denser rings.
        require((uv >= old.min(0)-.0001).all() and (uv <= old.max(0)+.0001).all(),
                "post UV escaped original chart")
    p, first, weld = np.unique(u[:, :3], axis=0, return_index=True, return_inverse=True)
    require(len(p) == NEW*RINGS+2 and
            np.array_equal(u[:, :12].view("<u4"), u[first[weld], :12].view("<u4")),
            "crack or shading mismatch across the UV seam")
    require(np.max(abs(p.min(0)-orig[:, :3].min(0))) < .0001 and
            np.max(abs(p.max(0)-orig[:, :3].max(0))) < .0001, "post moved")
    # The previous points, including both cap centres, must still occur
    # with their original pigment, lobe weights and UVs. Include both sides
    # of the meridian and the rim copies. Only the normals may change.
    cols = [0, 1, 2, 3, 7, 8, 9, 10, 12, 13, 14]
    all_points = np.concatenate((u[:, cols], orig[:, cols])).view("<u4")
    require(len(np.unique(all_points, axis=0)) == len(u), "old post points or finish changed")
    faces = weld[labels].reshape(-1, 3)
    a, b, c = p.astype(float)[faces].transpose(1, 0, 2)
    cross = np.cross(b-a, c-a)
    require(np.min(np.linalg.norm(cross, axis=1)) > 1.e-9, "degenerate post")
    volume = float(np.einsum("ij,ij->", a, cross)/6.)
    require(.020 < volume < .0204, "post volume or orientation differs")
    edges = np.stack((faces, np.roll(faces, -1, axis=1)), axis=-1).reshape(-1, 2)
    key = edges[:, 0]*len(p)+edges[:, 1]
    rev = edges[:, 1]*len(p)+edges[:, 0]
    require(len(np.unique(key)) == len(key) and np.array_equal(np.sort(key), np.sort(rev)),
            "open or inconsistent post edge")
    return dict(records=len(ids), positions=len(p), triangles=len(t), volume_m3=volume)


def compare(base, trial):
    old, a, ia = base
    h, b, ib = trial
    require(h == rounded_header(old), "metadata differs beyond the post counts")
    require(b.shape == (COUNTS[0], 16) and ib.shape == (COUNTS[1], 3)
            and ib.max() < len(b), "bad room indices or counts")
    # Ordered corners include split normals, UV seams, tangent map address,
    # pigment, roughness, lobe weights and all flags. Check every 32-bit word.
    for start, end, delta in [(0, START, 0), (END, len(ia), STOP-END)]:
        for lo in range(start, end, 8192):
            hi = min(end, lo+8192)
            x, y = a[ia[lo:hi]], b[ib[lo+delta:hi+delta]]
            require(np.array_equal(x.view("<u4"), y.view("<u4")),
                    f"changed corner outside post at seated triangles [{lo}, {hi})")
    stock = ib[START:STOP]
    used = np.zeros(len(b), bool)
    used[ib[:START]] = True
    used[ib[STOP:]] = True
    require(not used[stock].any(), "post shares vertices with another component")
    used[stock] = True
    require(used.all(), "unreferenced vertex")
    post = verify_post(b, stock, a[np.unique(ia[START:END])])
    return dict(vertices=len(b), triangles=len(ib), post=post,
                unchanged_triangles=len(ia)-(END-START))


def check_files(base, trial):
    for ext, expected in BASE.items():
        require(digest(base.with_suffix(ext)) == expected, f"seated control changed at {ext}")
    require(digest(trial.with_suffix(".maps")) == BASE[".maps"], "rounded maps changed")
    return compare(read(base, ROOM), read(trial, COUNTS))


@lru_cache(maxsize=1)
def _checked(base, trial, stamps):
    return check_files(base, trial)


def counts(scene, elder=False):
    """Return legacy dimensions unless the explicitly named trial is verified."""
    scene = Path(scene).resolve()
    answer = ROOM
    if scene == ROUNDED.resolve():
        source = SEATED.resolve()
        stamps = []
        for model in (source, scene):
            for ext in BASE:
                s = model.with_suffix(ext).stat()
                stamps.append((s.st_ino, s.st_mtime_ns, s.st_size))
        _checked(source, scene, tuple(stamps))
        answer = COUNTS
    return tuple(a+b for a, b in zip(answer, TREE)) if elder else answer


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, default=ROUNDED)
    args = parser.parse_args()
    require(args.scene.resolve() == ROUNDED.resolve(), "expected out/rounded/grain.json")
    print(json.dumps(check_files(SEATED, args.scene), indent=2, allow_nan=False))
