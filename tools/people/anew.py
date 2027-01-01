"""A finished light woman gets her face anew, with the body and the clothes that she has.

python tools/people/anew.py FINISHED LIGHT_FOLDERS LIGHT_MEN OUT NAME [NAME ...]

FINISHED holds women as townswomen.py made them, LIGHT_FOLDERS the light women
that they came from, LIGHT_MEN the men whose cheeks they get (`form` in casts.py),
and OUT gets the new ones. Nothing in the first three is changed. The skin of a finished woman is whole, but the fine shape of her lids,
lips and nose was lost when she got another head. The light woman still has it,
at the same places of the map. So each corner first goes back to where it was,
then heads.py brings the broad shape of her head and leaves the rest. Her linen
is laid anew.
"""

import json
import shutil
import sys
from pathlib import Path

import casts
import crowd
import face
import heads
import linen
import numpy as np
import townswomen
from front import rims
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import minimum_filter
from scipy.spatial import cKDTree
from skull import ramp

MIDDLE = np.array((0.0, -15.0, 1615.0))  # of a head
FAR = 16.0  # rows or columns to the next corner: beyond it something is missing


class Source:
    """The head that a light woman has from the generator, by the map."""

    def __init__(self, body):
        self.place = np.column_stack(body.at())
        self.at = LinearNDInterpolator(self.place, body.p[body.mapped])
        self.tree = cKDTree(self.place)

    def __call__(self, place):
        p = self.at(place)
        p[self.tree.query(place)[0] > FAR] = np.nan
        return p


def back(body, source):
    """The places of a finished form with the head that it once had."""
    p, by = body.p, np.zeros_like(body.p)
    own = np.flatnonzero(body.mapped)
    went = source(np.column_stack(body.at())) - p[own]
    known = np.isfinite(went[:, 0]) & (np.linalg.norm(np.nan_to_num(went), axis=1) < 25)
    tree = cKDTree(p[own[known]])

    def beside(q):
        far, who = tree.query(q, 12, workers=-1)
        w = np.exp(-0.5 * ((far - far[:, :1]) / np.maximum(0.6 * far[:, -1:], 2.0)) ** 2)
        return (went[known][who] * w[..., None]).sum(1) / w.sum(1, keepdims=True) * ramp(60, 15, far[:, :1])

    by[own[known]] = went[known]
    by[own[~known]] = beside(p[own[~known]])
    strand = np.zeros(len(p), bool)
    for t in body.hair:
        strand[t] = True
    high = p[:, 2] > heads.THROAT[0]
    rest = np.flatnonzero(~body.mapped & ~strand & high)
    by[rest] = beside(p[rest])
    for t in body.hair:
        lo, hi = heads.hairs(t)
        ids = np.arange(lo.min(), hi.max() + 1)
        rings = p[ids].reshape(-1, 3, 3).mean(1)
        up = rings[:, 2] > heads.THROAT[0]
        move = np.zeros_like(rings)
        move[up] = beside(rings[up])
        by[ids] = np.repeat(move, 3, 0)
    # Few corners are left at the edges of the lids, and they lie at other places of
    # the map than in the light woman. There and in the eyes she stays as she is.
    away = rims(p, body.skin).query(p[:, [0, 2]])[0]
    by *= (ramp(*heads.THROAT, p[:, 2]) * (1.0 - ramp(-70, -78, p[:, 1]) * ramp(11.0, 4.0, away)))[:, None]
    by[body.eyes()] = 0.0
    new = p + by
    solid = ~strand & ~body.eyes()
    new[solid] = p[solid] + face.joined(p[solid] / 1000.0, by[solid], body.mapped[solid])
    return new


def linened(folder, person):
    """What she wears on her head, laid on the new one."""
    man, _ = heads.woman(folder)
    if {i["slot"] for i in man["items"]} & {"veil", "wimple"}:
        linen.lay(folder, person.seed, person.kerchief, person.shade, person.long)


def under(folder, combed):
    """Where her linen stays as it lay, the hair of her head does so too, or it would
    come through. Only brows and lashes go with her face."""
    for body, was in zip(heads.woman(folder)[1], combed, strict=False):
        for t in body.hair:
            lo, hi = heads.hairs(t)
            root = was[lo]
            short = (np.linalg.norm(root - was[hi], axis=1) < heads.SHORT) & (root[:, 1] < -60) & (root[:, 2] < 1634)
            for i in np.flatnonzero(~short):
                body.p[lo[i] : hi[i] + 1] = was[lo[i] : hi[i] + 1]
        body.save()


def covered(folder):
    """Skin and hair of the crown under the linen that lies there already. A head of
    another shape would come through in places."""
    man, forms = heads.woman(folder)
    a = np.linspace(0, 1, 9)
    share = np.array([(1 - x - y, x, y) for x in a for y in a if x + y <= 1.0001])

    def seen(p):
        far = np.linalg.norm(p, axis=1)
        row = np.degrees(np.arccos(np.clip(p[:, 2] / np.maximum(far, 1e-9), -1, 1))).astype(int)
        return row, (np.degrees(np.arctan2(p[:, 1], p[:, 0])) + 180).astype(int) % 360, far

    for body in forms:
        reach = np.full((181, 360), np.inf)
        for item in man["items"]:
            if item["slot"] == "veil" and bool(item.get("far")) == body.far:
                cloth = heads.Body(folder, item, body.stature)
                row, column, far = seen(np.einsum("sk,fkj->fsj", share, cloth.p[cloth.t]).reshape(-1, 3) - MIDDLE)
                np.minimum.at(reach, (row, column), far)
        reach = minimum_filter(reach, (3, 3), mode=("nearest", "wrap"))
        for t, room in ((body.skin, 1.6), *((t, 1.0) for t in body.hair)):
            own = np.unique(t)
            own = own[body.p[own][:, 2] > 1600]
            row, column, far = seen(body.p[own] - MIDDLE)
            # Beside the face the edge of the cloth stands off, and nothing is under it.
            under = (row < 62) & np.isfinite(reach[row, column])
            much = np.where(under, np.minimum(1.0, (reach[row, column] - room) / far), 1.0)
            body.p[own] = MIDDLE + much[:, None] * (body.p[own] - MIDDLE)
        body.save()


def make(finished, light, men, out, person, lay=linened):
    shutil.copytree(finished, out)
    for path in Path(light).glob("english-*.maps"):
        shutil.copyfile(path, out / path.name)
    _, forms = heads.woman(out)
    _, old = heads.woman(light)
    source = Source(old[0])
    combed = [body.p.copy() for body in forms] if heads.covered(json.loads((out / "resident.json").read_text())) else []
    for body in forms:
        p = body.p
        body.p = back(body, source)
        heads.turned(body, p, body.p)
        body.save()
    like = casts.named(person.head).form
    heads.give(out, person.head, again=True, like=heads.on_grid(heads.woman(Path(men) / like)[1][0]), light=men)
    lay(out, person)
    if lay is not linened:
        under(out, combed)
    heads.finish(out, person.head, person.skin, crowd.HAIR.get(person.hair, ()), again=True)
    covered(out)


def main(finished, lights, men, out, *names):
    for person in townswomen.PEOPLE:
        if person.name in names:
            make(Path(finished) / person.name, Path(lights) / person.body, men, Path(out) / person.name, person)
            print(person.name, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
