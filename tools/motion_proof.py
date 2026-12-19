"""Streaming takeover measurements. CPU only. See test_motion_proof.py.

The geometric score stores the union of age-zero and age-four events plus
the exact four-neighbour reference support. Full parked controls keep their
actual centre tags even when there are no events. The response score instead
uses every pixel and retains additive frame sums, not the entire image.
"""
from collections import defaultdict
from hashlib import sha256
import json

import numpy as np

from check_motion import Y, require
from check_reveal import jitter
from check_occlusion import PANEL, LEAF
from check_takeover import REST, metric
from check_response import Pose, measure, unpack, summary

# Five previous poses are needed to certify a four-frame-old reveal.
# The last moving step into the hold (170) is included. The two controls
# are unchanged from check_occlusion.SPARSE_FRAMES.
MOVING = tuple(range(5, REST + 1))
CONTROLS = (REST+11, REST+12)
GEOMETRY = MOVING + CONTROLS


def write(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, allow_nan=False)


def support(masks):
    """Geometric event coordinates, then all horizontal and vertical taps."""
    require(masks.dtype == np.uint8 and masks.ndim == 3 and masks.shape[0] == 3
            and masks.max() <= LEAF, "bad geometric mask")
    tag, blocked, onset = masks
    hit = (blocked | onset) != 0
    require(not np.any((blocked != 0) & (onset != 0)) and not np.any((tag == 0) & hit),
            "inconsistent physical reveals")
    halo = hit.copy()
    halo[1:] |= hit[:-1]
    halo[:-1] |= hit[1:]
    halo[:, 1:] |= hit[:, :-1]
    halo[:, :-1] |= hit[:, 1:]
    return np.flatnonzero(hit), np.flatnonzero(halo)


def extract(i, masks, buf, a, b, n, m):
    """Preserve all four native float32 moments, without quantization."""
    require(a.shape == b.shape == (*masks.shape[1:], 4) and buf.shape == (4, *a.shape),
            "wrong film dimensions")
    require(a.dtype == b.dtype == buf.dtype == np.float32, "expected native float32")
    hit, halo = support(masks)
    # Perform the matmul in the original image shape to preserve rounding.
    y = (buf[1, ..., :3] @ Y).ravel()[hit]
    ids = buf[2, ..., 2].view("<u4").ravel()[hit] & 65535
    if i > REST:
        require(len(hit) == 0, "stationary geometry produced false reveals")
    return dict(frame=i, masks=masks, samples=np.array([n, m], "<u4"),
                a=a.reshape(-1, 4)[halo], b=b.reshape(-1, 4)[halo],
                raw=buf[0].reshape(-1, 4)[hit], rgba=buf[1].reshape(-1, 4)[hit],
                y=y, jittered=ids.astype("u1"))


class Geometry:
    """Accumulate check_occlusion.grade in exactly the original reduction order."""

    def __init__(self, parts):
        self.names = ["miss"] + [s.split(" |")[0] for s in parts]
        self.post = self.names.index("Upright")
        self.totals = defaultdict(lambda: np.zeros(8))
        self.rows = []
        self.peaks = []
        self.frozen = None

    def add(self, data):
        i = int(data["frame"])
        masks = data["masks"]
        hit, halo = support(masks)
        h, w = masks.shape[1:]
        n, m = map(int, data["samples"])
        require(n >= 64 and m >= 64, "bad reference count")
        require(data["a"].shape == data["b"].shape == (len(halo), 4)
                and data["rgba"].shape == data["raw"].shape == (len(hit), 4)
                and data["jittered"].shape == data["y"].shape == (len(hit),),
                "bad evidence shape")
        for key in ("a", "b", "rgba", "raw", "y"):
            x = data[key]
            require(x.dtype == np.float32 and np.isfinite(x).all() and (x >= 0).all(),
                    f"invalid {key} in frame {i}")
        if i > REST:
            require(len(hit) == 0, "stationary reveal")
            if self.frozen is not None:
                require(np.array_equal(self.frozen, masks[0]), "changed centre visibility")
            self.frozen = masks[0].copy()
        require(not self.rows or i > self.rows[-1]["frame"], "out of order or duplicate frame")
        # Recreate only the tags and neighbourhood values that can affect
        # selection. Horizontal wrapping cannot introduce border interiors.
        ref = (data["a"].astype(float)*n + data["b"].astype(float)*m) / (n+m)
        require(np.max(data["jittered"], initial=0) <= LEAF, "invalid native object")
        all_tags = masks[0].ravel()
        tag, block, onset = masks.reshape(3, -1)[:, hit]
        is_dim = np.zeros(h*w, bool)
        is_dim[halo] = ref[:, :3].max(axis=-1) < 1.
        shade = (tag > 0) & (tag != PANEL) & is_dim[hit]
        revealed = block > 0
        chosen = shade & revealed & (hit >= w) & (hit < (h-1)*w)
        chosen &= (hit % w != 0) & (hit % w != w-1)
        good = np.flatnonzero(chosen)
        for delta in (-w, w, -1, 1):
            q = hit[good] + delta
            chosen[good] &= (all_tags[q] == tag[good]) & is_dim[q]
        here = ref[np.searchsorted(halo, hit)]
        target = here[:, :3] @ Y
        se = np.sqrt(np.maximum(0., here[:, 3] - target**2)/(n+m-1))
        den = np.maximum(.01, target)
        prediction = data["y"]
        err = prediction - target
        which = "moving" if i <= REST else "static"
        row = dict(frame=i)

        def score(name, mask):
            d = err[mask]
            e, sigma = np.abs(d), se[mask]
            low = data["rgba"][:, 3][mask] < 2.
            a = np.array([d.size, den[mask].sum(), e.sum(), d.sum(), sigma.sum(),
                          e[e > 3*sigma].sum(), low.sum(), e[low].sum()])
            self.totals[which+"/"+name] += a
            row[name] = metric(a)

        score("all", revealed)
        score("all_age0", onset > 0)
        score("post_to_lamp", (block == self.post) & (tag == PANEL))
        score("shaded", shade & revealed)
        score("interior", chosen)
        score("different_part", chosen & (tag != block))
        score("same_part", chosen & (tag == block))
        score("room", chosen & (tag < PANEL))
        score("tree", chosen & (tag > PANEL))
        score("post_to_interior", chosen & (block == self.post))
        for part in np.unique(tag[chosen]):
            score("receiver_"+self.names[part], chosen & (tag == part))
        jittered = data["jittered"]
        score("different_primary", chosen & (tag != jittered))
        score("jitter_sees_lamp", chosen & (jittered == PANEL))
        self.rows.append(row)
        indices = np.flatnonzero(chosen)
        for q in indices[np.argsort(abs(err[indices]))[-12:]]:
            y, x = divmod(int(hit[q]), w)
            self.peaks.append(dict(frame=i, x=x, y=y, receiver=self.names[tag[q]],
                                   blocker=self.names[block[q]], jittered=self.names[jittered[q]],
                                   live=float(prediction[q]), reference=float(target[q]),
                                   delta=float(err[q]), reference_se=float(se[q])))

    def report(self):
        require(all(self.totals["moving/"+k][0] for k in ("post_to_lamp", "tree", "room")),
                "missing dynamic control")
        return dict(summary={k: metric(a) for k, a in self.totals.items()}, rows=self.rows,
                    largest=sorted(self.peaks, key=lambda p: abs(p["delta"]), reverse=True)[:12])


class Pair:
    """The same per-pixel pooled and scaled difference as ReferencePair.load."""

    def __init__(self, a, b, n, m):
        self.a, self.b, self.n, self.m = a, b, n, m

    def load(self, i):
        a, b = self.a.astype(float), self.b.astype(float)
        scale = np.sqrt(self.n*self.m)/(self.n+self.m)
        residual = (a[..., :3] - b[..., :3])*scale
        pooled = (self.n*a + self.m*b)/(self.n+self.m)
        return pooled[..., :3], pooled[..., 3], residual


class Response:
    """Pass the previous full pose across blocks, never a previous raw film."""

    def __init__(self, parts, seed):
        self.bark = [i for i, s in enumerate(parts, 1) if s.split(" |")[0].lower() == "bark"]
        self.seed = seed
        self.old = None
        self.hash = sha256()
        self.rows = []
        self.totals = defaultdict(lambda: np.zeros(9))
        self.segments = {k: defaultdict(lambda: np.zeros(9)) for k in ("moving", "hold")}

    def add(self, i, buf, frame, a, b, n, m):
        require(i == len(self.rows) and not frame["step"]["cut"], "broken response sequence")
        self.hash.update(buf[0])
        pair = Pair(a, b, n, m)
        now = Pose.read(buf, pair, i, self.bark)
        # On Windows retaining these memmap views would lock the prior file.
        now.tag, now.normal, now.depth = (v.copy() for v in (now.tag, now.normal, now.depth))
        light = np.asarray(frame["light"])
        row = defaultdict(lambda: np.zeros(9))
        if self.old is not None:
            old, prior = self.old
            gain = light[3].max()/prior[3].max()
            require(.02 <= gain <= 50., "unexpected change of power")
            span = np.linalg.norm(light[1]) + np.linalg.norm(light[2])
            travel = np.linalg.norm(light[0]-prior[0])/max(span, .0001)
            motion = unpack(buf[2, ..., 0]) - jitter(i, self.seed) + jitter(i-1, self.seed)
            measure(now, old, buf, motion, gain, travel, pair, .01,
                    {"filtered": buf[1, ..., :3] @ Y}, {"filtered": row})
        self.old = (now, light)
        self.merge(i, dict(row))

    def merge(self, i, row):
        require(i == len(self.rows), "duplicate or missing response frame")
        segment = self.segments["moving" if i <= REST else "hold"]
        for name, values in row.items():
            self.totals[name] += values
            segment[name] += values
        self.rows.append({name: list(values) for name, values in row.items()})

    def report(self):
        require(self.totals["valid"][0], "no comparable interior pairs")
        return dict(frame_count=len(self.rows), frame_pairs=len(self.rows)-1, floor=.01,
                    sums_order=["pixels", "mass", "absolute", "noise_abs", "against_change",
                                "lag", "change_energy", "contrast", "detail_energy"],
                    results={k: summary(a) for k, a in self.totals.items()},
                    phases={g: {k: summary(a) for k, a in sums.items()}
                            for g, sums in self.segments.items()}, rows=self.rows)
