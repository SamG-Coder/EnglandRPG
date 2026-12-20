"""Generate the two wind and held-camera replays and their reference pairs.

    python tools/studio/forest_motion.py

Prints PowerShell capture and verification commands. Does not run the
renderer. Each 480-frame movie takes 2.765 GB, roughly 17 GB for all
six tapes and both pairs of independent reference runs. Test one species
at a time to reduce peak scratch use. A fresh capture directory is needed
for each replay. The existing embedded forest can be used instead of
--plantings by substituting its scene on all oak commands.
"""
from argparse import ArgumentParser
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from forest_views import require
from check_foliage_rays import covered
from check_tree_reveal import Elder, rotation

WIDTH, HEIGHT = 1600, 900
HALF, SKIP = 240, 32
SEEDS = (10001, 20001)


@dataclass(frozen=True)
class Witness:
    eye: tuple
    aim: tuple
    fov: int
    start: int
    hold: int
    root: tuple
    crop: tuple
    # Initial frame IDs for the largest and smallest projected changes.
    # Recompute them from the moving geometry when checking a capture.
    fast: int
    slow: int

    def picks(self):
        return self.fast, self.fast+1, self.slow, self.slow+1

    def step(self, i, reference=False):
        phase = self.hold if i >= HALF else i
        return dict(eye=self.eye, aim=self.aim, fov=self.fov, time=dict(wind=self.start+phase/60.),
                    cut=reference or i in (0, HALF))


# Locations belong to these tests only. The shader knows neither location.
CASES = {
    "thorn": Witness((2.59085, 10.28782, .62872), (-5.42010, 4.31565, 1.02610), 78, 15, 0,
                     (-.84, 4.06), (94, 180, 159, 229), 55, 201),
    # Against the sun, the last film in forest_views.py.
    "oak": Witness((-1422.434, 524.458, -2.549629), (-1418.514, 518.378, 3.996259), 74, 10, 63,
                   (-1418.514, 518.378), (1314, 56, 1378, 116), 175, 161),
}


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, allow_nan=False, indent=2)+"\n", encoding="utf8")


def prepare(args):
    def quote(path):
        return "'"+str(path).replace("'", "''")+"'"

    args.output.mkdir(parents=True, exist_ok=True)
    for name, case in CASES.items():
        movie = args.output/(name+"-wind.json")
        control = args.output/(name+"-pairs.json")
        write(movie, [case.step(i) for i in range(2*HALF)])
        write(control, [case.step(i, True) for i in case.picks()])
        command = f"& {quote(args.exe)} {quote(args.scene)}"
        if args.mesh_stream:
            command += " --mesh-stream "+quote(args.mesh_stream)
        if name == "oak":
            command += " --plantings "+quote(args.plantings)
        command += (f" --width {WIDTH} --height {HEIGHT} --depth 8 --nee 2 --bounce-nee 1"
                    " --leaf-normals surface --filmic --exposure 0.95")
        tapes = [args.output/f"{name}-{n}" for n in (0, 4, 8)]
        refs = [args.output/f"{name}-s{seed}" for seed in SEEDS]
        for n, folder in zip((0, 4, 8), tapes):
            print(command, "--samples 1 --warmup 24 --seed 1 --temporal --dlss quality --validate",
                  "--record movie --route", quote(movie), "--sky-coverage", n, "--sequence", quote(folder))
        for seed, folder in zip(SEEDS, refs):
            print(command, "--samples 64 --batch 8 --seed", seed, "--record reference --route",
                  quote(control), "--sequence", quote(folder))
        print("python tools/studio/check_forest_motion.py", name,
              *(quote(p) for p in [tapes[0], *refs, *tapes[1:]]),
              "--output", quote(args.output/(name+"-review.json")))


def scales(directory, plants):
    # Native deformer uses the first scale of each prototype and one shared
    # height. A bound on horizontal radius suffices to establish the 80% cap.
    stock = read(directory/"species.json")["plants"]
    bounds = {p["id"]: np.array([p["bounds"]["min"], p["bounds"]["max"]]) for p in stock}
    first = {}
    for p in plants:
        first.setdefault(p["species"], np.float32(p["scale"]))
    height = max(float(np.float32(bounds[k][1, 1])*s) for k, s in first.items())
    radius = max(np.linalg.norm(np.abs(bounds[k][:, [0, 2]]).max(0))*s for k, s in first.items())
    require(.8*radius <= height, "wind driver shape changed")
    return height, first


class Canopy(Elder):
    """Apply the existing CPU wind equations to the actual TGE1 prototype."""

    def __init__(self, directory, plant, height, first):
        # Undo the prior room test's rigid transform after evaluating pose().
        self.transform = (rotation(-.25).T @ rotation(np.float32(plant["angle"]))
                          * (np.float32(plant["scale"])/first))
        self.root = np.asarray(plant["root"], np.float32).astype(float)
        with (directory/(plant["species"]+".treegen")).open("rb") as f:
            require(f.read(4) == b"TGE1", "expected TreeGen")
            header = json.loads(f.read(int.from_bytes(f.read(4), "little")))
            for m in header["materials"]:
                for j, t in enumerate(m["maps"]):
                    h, w = t["height"], t["width"]
                    if m["name"] == "leaf" and not j:
                        self.alpha = np.fromfile(f, "u1", 4*w*h).reshape(h, w, 4)[..., 3]/255.
                    else:
                        f.seek(4*w*h, 1)
            blocks, offset = [], 0
            for part in header["levels"][0]["parts"]:
                n = part["n"]
                xyz = np.fromfile(f, "<f4", n*3).reshape(n, 3)[:, [0, 2, 1]]*first
                xyz[:, 1] *= -1
                f.seek(n*24, 1)
                uv = np.fromfile(f, "<f4", n*2).reshape(n, 2)
                wind = np.fromfile(f, "<u4", n)
                tri = np.fromfile(f, "<u4", part["i"]).reshape(-1, 3)+offset
                blocks.append((xyz.astype(float), uv.astype(float), wind, tri))
                offset += n
            require(not f.read(1), "unexpected TreeGen data")
        self.rest, self.uv, self.wind, self.tri = (np.concatenate(q) for q in zip(*blocks))
        self.leaf = (self.wind >> 24) != 0
        self.h, self.share = height, .8
        self.pivot, self.axis = self.bind()
        self.leaf &= np.linalg.norm(self.axis, axis=1) >= .1

    def world(self, t):
        return (self.pose(t)-[-.15, 2.6, 0.]) @ self.transform+self.root

    def restrict(self, axes, crop):
        # Drop whole triangles outside a padded rest-pose frustum. Keep
        # each shoot's original hinge and indices across the subsequent poses.
        eye, d, r, u = axes
        xyz = self.world(0)-eye
        x, y, x1, y1 = crop
        planes = [d, r/(r@r)+(1.-2*x/WIDTH)*d, -r/(r@r)+(2*x1/WIDTH-1.)*d,
                  -u/(u@u)+(1.-2*y/HEIGHT)*d, u/(u@u)+(2*y1/HEIGHT-1.)*d]
        keep = np.ones(len(self.tri), bool)
        for normal in planes:
            keep &= (xyz@normal)[self.tri].max(axis=1) >= -.25*np.linalg.norm(normal)
        ids, indices = np.unique(self.tri[keep].ravel(), return_inverse=True)
        for field in ("rest", "uv", "pivot", "axis", "wind", "leaf"):
            setattr(self, field, getattr(self, field)[ids])
        self.tri = indices.reshape(-1, 3)

    def mask(self, axes, crop, t, n):
        # Union of bark and alpha-accepted leaf intersections against sky.
        # The crop is not a complete village visibility or shading solution.
        x0, y0, x1, y1 = crop
        w, h = (x1-x0)*n, (y1-y0)*n
        eye, d, r, u = axes
        xyz = self.world(t)-eye
        z = xyz@d
        require(len(z) and z.min() > .03, "invalid silhouette window")
        x = ((WIDTH*.5*(1.+(xyz@r)/(r@r)/z)-x0)*n)[self.tri]
        y = ((HEIGHT*.5*(1.-(xyz@u)/(u@u)/z)-y0)*n)[self.tri]
        a = np.maximum(0, np.ceil(x.min(axis=1)-.5)).astype(int)
        b = np.maximum(0, np.ceil(y.min(axis=1)-.5)).astype(int)
        m = np.minimum(w, np.floor(x.max(axis=1)-.5)+1).astype(int)-a
        k = np.minimum(h, np.floor(y.max(axis=1)-.5)+1).astype(int)-b
        keep = np.flatnonzero((k > 0) & (m > 0))
        counts = (m*k)[keep]
        row = np.repeat(keep, counts)
        loc = np.arange(len(row))-np.repeat(np.cumsum(counts)-counts, counts)
        xx, yy = a[row]+loc%m[row], b[row]+loc//m[row]
        dx, dy = xx+.5-x[row, 0], yy+.5-y[row, 0]
        e1, e2 = x[:, 1]-x[:, 0], x[:, 2]-x[:, 0]
        g1, g2 = y[:, 1]-y[:, 0], y[:, 2]-y[:, 0]
        det = (e1*g2-e2*g1)[row]
        with np.errstate(divide="ignore", invalid="ignore"):
            q = (dx*g2[row]-dy*e2[row])/det
            s = (dy*e1[row]-dx*g1[row])/det
        inside = (q >= 0) & (s >= 0) & (q+s <= 1.) & (det != 0.)
        tri = self.tri[row[inside]]
        bary = np.column_stack((1.-q[inside]-s[inside], q[inside], s[inside]))/z[tri]
        bary /= bary.sum(axis=1)[:, None]
        leaf = (self.wind[tri[:, 0]] >> 24) != 0
        surface = ~leaf
        tex = np.einsum("ij,ijk->ik", bary[leaf], self.uv[tri[leaf]])
        surface[leaf] = covered(self.alpha, tex)
        out = np.zeros((h, w), bool)
        out[yy[inside][surface], xx[inside][surface]] = True
        return out.reshape(y1-y0, n, x1-x0, n).mean(axis=(1, 3), dtype="f")


def coverage(name, scene, plants, frames):
    case = CASES[name]
    directory = scene.parent/"trees"
    height, first = scales(directory, plants)
    selected = [p for p in plants if p["species"] == name and np.allclose(
        p["root"][:2], case.root, atol=.001, rtol=0.)]
    require(len(selected) == 1, "missing or repeated witness")
    tree = Canopy(directory, selected[0], height, first[name])
    axes = np.array(frames[0]["axes"])[:, :3]
    tree.restrict(axes, case.crop)

    def masks(indices, n):
        return np.array([tree.mask(axes, case.crop, frames[i]["step"]["time"]["wind"], n)
                         for i in indices])

    area = masks(range(HALF), 8)
    check = [case.hold, *case.picks()]
    fine = masks(check, 16)
    error = float(np.mean((fine-area[check])**2)**.5)
    require(error < .02, "8x8 coverage has not converged against 16x16")
    change = np.mean(abs(np.diff(area, axis=0)), axis=(1, 2))[SKIP:]
    require(np.argmax(change)+SKIP == case.fast and np.argmin(change)+SKIP == case.slow,
            "reference frame selection changed with the planting or camera")
    return area, dict(plant=selected[0], crop=case.crop, reference=case.picks(),
                      grid_rms=error, mean_change=[float(change.max()), float(change.min())])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("out/forest/motion"))
    parser.add_argument("--scene", type=Path, default=Path("out/holding_world/village30.json"))
    parser.add_argument("--mesh-stream", type=Path)
    parser.add_argument("--plantings", type=Path, default=Path("out/forest/forest15000.json"))
    parser.add_argument("--exe", type=Path, default=Path("target/release/englandrpg.exe"))
    prepare(parser.parse_args())
