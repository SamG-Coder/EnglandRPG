"""Replay a ground-level woodland study in an existing village export.

    python tools/studio/forest_views.py out/holding_world/village30.json
    python tools/studio/forest_views.py --omit-only

Generate the paired stock first with tools/holding_forest.py. Output includes
two native Step arrays, views.json (moving) and proof.json (static), plus
shots.json with zero-based frame picks, positions and a shadow witness.
Both commands write omitted.json, the paired control for --plantings.
Replay the same base scene and proof.json once with --plantings
out/forest/forest15000.json and once with --plantings out/forest/omitted.json.
An optional --mesh-stream directory must serve the same scene in both runs.
The standalone --omit-only command needs just the original full draw.
alternate.json contains two optional closer framings for shots four and
five, with static keys 63 and 127. None of the original keys move.
These are test cameras. Only the first three walks are on playable paths.
No geometry, lamps, weather, sampling counts or wind prototypes are edited.
"""
from argparse import ArgumentParser
from pathlib import Path
import json
import math
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tools"))
import holding_forest as forest

# Stable indices in both draws. Use actual named full-detail prototypes.
OAK, TWIN = 693, 696
PLANT_LIMIT = 131072
FLOAT_LIMIT = float(np.finfo(np.float32).max)
ROUTES = (
    ("West of the barn", "manor", "green_to_south_crop", 15, .80, .95, 1417, 59.,
     "Check the breaks between distant crowns and the barn-side turf in front of them."),
    ("East Row approach", "east", "lane_to_hall", 12, .28, .64, 486, 48.,
     "Check the small oak against the distant cultivated shoulder as the lane bends."),
    ("By the pond", "valley", "churchyard", 22, .43, .93, 771, 70.,
     "Watch the near willow cross the more distant dale. The far crown can be occluded."),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def planting_rows(path):
    """Read the plain Plant array used by Site::append_plantings."""
    require(path.stat().st_size <= 32 << 20, "planting file exceeds 32 MiB")
    rows = json.loads(path.read_bytes())
    require(isinstance(rows, list) and len(rows) <= PLANT_LIMIT, "invalid planting list")
    for i, row in enumerate(rows):
        require(isinstance(row, dict) and row.keys() == {"species", "root", "angle", "scale"},
                f"wrong Plant fields at {i}")
        name, root = row["species"], row["root"]
        require(isinstance(name, str) and 1 <= len(name) <= 64 and name.isascii() and
                all(c.isalnum() or c == "-" for c in name), f"invalid TreeGen species at {i}")
        require(isinstance(root, list) and len(root) == 3 and
                all(type(x) in (float, int) and abs(x) <= FLOAT_LIMIT
                    for x in (*root, row["angle"], row["scale"])) and .25 <= row["scale"] <= 3.,
                f"invalid planting transform at {i}")
    return rows


def write_omitted(directory, full):
    require(len(full) == 15000 and full[OAK]["species"] == "oak", "expected full oak trial")
    control = full[:OAK]+full[OAK+1:]
    target = directory/"omitted.json"
    target.write_text(json.dumps(control, separators=(",", ":"), allow_nan=False)+"\n", encoding="utf8")
    print(target, len(control), "stems, removed oak", OAK)


def unit(v):
    return v/np.linalg.norm(v)


def support(site, xy):
    """Triangular height interpolation and the 16 cm support of footing.rs."""
    cols, rows = site["shape"]
    floor = np.asarray(site["height_mm"], dtype="f").reshape(rows, cols)*.001
    lower = np.asarray(site["lower"])
    heights = []
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            g = (xy+.08*np.asarray([i, j])-lower)/site["pitch"]
            x, y = np.floor(g).astype(int).T
            require(np.all((x >= 0) & (x+1 < cols) & (y >= 0) & (y+1 < rows)), "outside foot grid")
            u, v = g.T - [x, y]
            heights.append((1.-np.maximum(u, v))*floor[y, x]+np.minimum(u, v)*floor[y+1, x+1]
                           + np.maximum(u-v, 0.)*floor[y, x+1]+np.maximum(v-u, 0.)*floor[y+1, x])
    return np.mean(heights, axis=0)


def _segment_clear(site, xy):
    boxes = np.asarray(site["barriers"])
    gap = np.maximum(0., np.maximum(boxes[None, :, :2]-xy[:, None],
                                   xy[:, None]-boxes[None, :, 2:]))
    least = np.linalg.norm(gap, axis=-1).min()
    # Any point on the segment is at most half a frame from a sample.
    step = np.linalg.norm(np.diff(xy, axis=0), axis=-1).max()
    require(least-.5*step > .2205, "walking path enters a barrier")
    return float(least-.5*step)


def _bark(path):
    """The same bind-pose geometry as the native TreeGen reader."""
    with path.open("rb") as src:
        require(src.read(4) == b"TGE1", "expected TreeGen")
        info = json.loads(src.read(int.from_bytes(src.read(4), "little")))
        for mat in info["materials"]:
            for t in mat["maps"]:
                src.seek(4*t["width"]*t["height"], 1)
        bark, leaf = info["levels"][0]["parts"]
        require(bark["name"] == "bark" and leaf["name"] == "leaf", "expected oak")
        n, m = bark["n"], bark["i"]
        p = np.fromfile(src, "<f4", 3*n).reshape(-1, 3)
        src.seek(36*n, 1)
        f = np.fromfile(src, "<u4", m).reshape(-1, 3)
        v = np.fromfile(src, "<f4", 3*leaf["n"]).reshape(-1, 3)
        src.seek(36*leaf["n"], 1)
        blades = np.fromfile(src, "<u4", leaf["i"]).reshape(-1, 3)
    return np.vstack((p, v))[:, (0, 2, 1)]*[1., -1., 1.], f, blades+n


def _world(points, p):
    a = p["angle"]
    c, s = np.cos(a), np.sin(a)
    return points@np.array([[c, s, 0.], [-s, c, 0.], [0., 0., 1.]])*p["scale"] + p["root"]


def _sun_rays(light):
    # Centre and four nested rings around the daylight.glsl solar disc.
    sun = unit(light[0])
    east = unit(light[1]-np.dot(sun, light[1])*sun)
    north = np.cross(sun, east)
    directions = [sun]
    for k in range(1, 5):
        c = 1.-.0000109277926*(k/4.)**2
        for a in np.arange(k*6)*np.pi/(3*k):
            directions.append(c*sun+math.sqrt(1.-c*c)*(np.cos(a)*east+np.sin(a)*north))
    return np.asarray(directions)


def _shadow(point, sun, vertices, faces):
    """Count true opaque bark intersections across the sun. Foliage omitted."""
    a, b, c = (vertices[faces]-point).transpose(1, 0, 2)
    u, v = b-a, c-a
    w = np.cross(-a, u)
    def dot(x, y):
        return np.einsum("ij,ij->i", x, y)

    area = dot(v, w)
    hits = []
    for d in sun:
        h = np.cross(d, v)
        det = dot(u, h)
        inv = np.divide(1., det, out=np.zeros_like(det), where=np.abs(det)>1.e-13)
        s = dot(-a, h)*inv
        t = np.sum(d*w, axis=1)*inv
        z = area*inv
        ok = (s >= 0.) & (t >= 0.) & (s+t <= 1.) & (z > .0001)
        if np.any(ok):
            hits.append(float(z[ok].min()))
    return hits


def _frame(position, aim, fov):
    forward = unit(aim-position)
    right = unit(np.cross(forward, [0., 0., 1.]))
    up = np.cross(right, forward)
    half = np.tan(np.deg2rad(fov/2.))
    return forward, right, up, half


def _project(point, eye, aim, fov):
    """Witness location in top-left-origin display coordinates, 16 by 9."""
    forward, right, up, half = _frame(eye, aim, fov)
    v = point-eye
    d = np.dot(v, forward)
    uv = .5+.5*np.array([np.dot(right, v), -np.dot(up, v)*16./9.])/(d*half)
    require(d > 0. and np.all((uv > .02) & (uv < .98)), "receiver outside frame")
    return np.round(uv, 6).tolist()


def _outside(vertices, faces, eye, aim, fov):
    """Prove every complete triangle lies outside at least one clip plane."""
    f, r, u, half = _frame(eye, aim, fov)
    rel = vertices-eye
    d, x, y = rel@f, rel@r, rel@u
    planes = (d, d*half+x, d*half-x, d*half*9/16+y, d*half*9/16-y)
    # The same clip plane must reject all three corners of a given face.
    gap = np.minimum.reduce([plane[faces].max(axis=1) for plane in planes])
    require(gap.max() < -.02, "oak may be visible in off-screen witness")
    return round(float(-gap.max()), 5)


def witness(plant, hills, light, path):
    sun = _sun_rays(np.asarray(light))
    along = -unit(sun[0, :2])
    across = np.array([along[1], -along[0]])
    origin = np.array(plant["root"])

    def spot(run, side, rise):
        xy = origin[:2]+along*run+across*side
        return np.r_[xy, float(hills.height(*xy))+rise]

    point = spot(2.5, -.14, 0.)
    trunk = spot(.0, .0, .35)
    observers = [
        (spot(1.8, -4.1, 1.6), .5*(point+trunk), 68.),
        (spot(1.07, 0., 1.6), point, 80.),
    ]
    local, bark, leaves = _bark(path)
    vertices = _world(local, plant)
    hits = _shadow(point, sun, vertices, bark)
    require(len(hits) == len(sun), "missing opaque solar intersections")
    # The opaque trunk alone already blocks each direction even if one
    # or more closer leaves intercept an individual ray first.
    margin = _outside(vertices, np.vstack((bark, leaves)), *observers[1])
    for eye, _, _ in observers:
        delta = eye-point
        line = _shadow(point, [unit(delta)], vertices, np.vstack((bark, leaves)))
        require(not line or min(line) > np.linalg.norm(delta), "oak hides the receiver")
    record = dict(oak_index=OAK, point=np.round(point, 6).tolist(),
                  receiver_uv=[_project(point, *view) for view in observers],
                  visible_base_uv=_project(trunk, *observers[0]),
                  sampled_solar_directions=len(sun), opaque_hits=len(hits),
                  distance_m=np.round([min(hits), max(hits)], 6).tolist(),
                  rejected_triangles=len(bark)+len(leaves), exclusion_margin=margin,
                  receiver_visible_past_oak=True)
    return observers, record


def build(scene, directory):
    data = json.loads(scene.read_bytes())
    site = data["site"]
    small, large = (planting_rows(directory/f"forest{n}.json") for n in (1500, 15000))
    require(len(small) == 1500 and len(large) == 15000 and small == large[:1500], "unpaired draws")
    missing = {p["species"] for p in large} - {p["species"] for p in site["plants"]}
    require(not missing, f"planting species absent from base scene: {sorted(missing)}")
    require(len(site["plants"])+len(large) <= PLANT_LIMIT, "too many TreeGen placements")
    require(all(small[i]["species"] == "oak" for i in (OAK, TWIN, 486, 771, 1417)),
            "unexpected canopy stock")
    stock, _ = forest._stock(scene.parent)
    roots = np.asarray([p["root"] for p in large])
    size = np.asarray([p["scale"] for p in large])
    _, foot, tops = np.asarray([stock[p["species"]] for p in large]).T*size
    origin = roots[OAK]
    require(np.linalg.norm(origin[:2]-[-1418.514, 518.378]) < .01,
            "review views against changed seed")
    hills = forest.reference_hills()
    t = np.clip((np.arange(96)-18.)/59., 0., 1.)
    t = (t*t*(3.-2.*t))[:, None]
    views, proof, descriptions = [], [], []

    def add(name, eye, aim, fov, inspect, metrics, freeze=False):
        first, start = len(views), len(proof)
        for i, pos in enumerate(eye):
            views.append(dict(time=dict(wind=0. if freeze else 10.+i/60.),
                              eye=np.round(pos, 6).tolist(), aim=np.round(aim, 6).tolist(),
                              fov=fov, cut=(i == 0)))
        for i in range(64):
            proof.append(dict(views[-1], time=dict(wind=0. if freeze else 10.+i/60.), cut=(i == 0)))
        descriptions.append(dict(name=name, inspect=inspect, moving=[first+17, first+47, first+95],
                                 proof=start+63, bind=freeze, **metrics))

    for title, layer, route, segment, a, b, focus, fov, note in ROUTES:
        path = ROOT/"fixtures"/"holding"/(layer+".json")
        pts = np.asarray(json.loads(path.read_bytes())[route])
        xy = pts[segment]+(pts[segment+1]-pts[segment])*(a+t*(b-a))
        eye = np.column_stack((xy, support(site, xy)+1.60))
        aim = roots[focus]+[0., 0., .66*tops[focus]]
        add(title, eye, aim, fov, note, dict(route=route, segment=segment, focus=focus,
            barrier_margin_m=round(_segment_clear(site, xy), 4)))

    def grove(title, a, b, focus, fov, note, lift=1.60):
        xy = origin[:2]+a+t*(np.array(b)-a)
        eye = np.column_stack((xy, hills.height(*xy.T)+lift))
        d = np.linalg.norm(xy[:, None]-roots[None, :, :2], axis=2)-foot
        gap = d.min()-.5*np.linalg.norm(np.diff(xy, axis=0), axis=1).max()
        require(gap > .30, "approach intersects a trunk")
        add(title, eye, origin+focus, fov, note,
            dict(eye_above_ground_m=lift, basal_margin_m=round(float(gap), 4)))

    grove("Across the hollow", [56., -50.4], [57.4, -48.23], [6., 5., 6.9], 47.,
          "Keep the break between the two oak crowns. Inspect the downhill contact line.")
    grove("Between the crowns", [2.2, -12.6], [2., -10.65], [4.2, 2., 5.95], 83.,
          "Check an advancing view with foreground hazel, two standards and sky through the forks.")
    grove("At the roots", [-1.69, -1.22], [-1.25, -1.38], [0., 0., .40], 72.,
          "Low camera. Inspect basal flare, the joint with the slope and moving shadows.", .76)
    grove("Under the boughs", [1.71, -2.2], [1.10, -1.96], [-.55, .35, 8.], 86.,
          "Look up along the trunk. Watch the wind, cut leaf edges and self-shadowing.")
    pair, info = witness(small[OAK], hills, data["light"], scene.parent/"trees/oak.treegen")
    for i, (eye, aim, fov) in enumerate(pair):
        add(("Oak and shadow", "Shadow only")[i], np.repeat(eye[None], 96, axis=0), aim, fov,
            "Compare the same shaded ground point in bind pose using the recorded UV.",
            dict(receiver_uv=info["receiver_uv"][i]), freeze=True)
    grove("Against the sun", [-4.94, 5.27], [-3.92, 6.08], [0., 0., 7.1], 74.,
          "Moving backlit canopy. Look for persistent sky holes, edge trails and lost lateral shoots.")
    require(len(views) == 960 and len(proof) == 640, "incorrect shot length")
    # Preserve the original ten-shot control. The first medium view
    # looks over a crest. The alternate prioritises both lower stems.
    alternate = []
    for b, focus, fov in (
            ([9.85, -34.43], [6., 5., 6.25], 53.),
            ([2., -10.65], [4.2, 2., 4.7], 83.)):
        eye = origin[:2]+b
        eye = np.r_[eye, float(hills.height(*eye))+1.60]
        for i in range(64):
            alternate.append(dict(time=dict(wind=10.+i/60.), eye=np.round(eye, 6).tolist(),
                                  aim=np.round(origin+focus, 6).tolist(), fov=fov, cut=(i == 0)))
    review = dict(scene=scene.name, display_aspect=[16, 9], fps=60, shots=descriptions,
                  alternate_keys=[63, 127],
                  shadow=info, first_oak=small[OAK], second_oak=small[TWIN],
                  heights_m=np.round(tops[[OAK, TWIN]], 3).tolist(),
                  validation=[
                      "Use identical scene, exposure, wind times and launch settings for both stock draws.",
                      "Retain the proof keyframes after 64 frames in each pose. Inspect the named subjects.",
                      "For the walking replay retain the listed start, moving and settled keys per shot.",
                      "The first three shots follow surveyed routes. The other views are inspection cameras on outer terrain.",
                      "With identical framing and seed compare the two shadow shots with and without planting index 693.",
                      "Check direct solar visibility at the recorded point before and after removing that oak.",
                      "The two views have different grazing angles. RGB equality is not a visibility test.",
                      "The solo bark test gives a sufficient blocker. It does not rule out other trees, clouds or indirect light."
                  ])
    for stem, records in (("views", views), ("proof", proof), ("shots", review), ("alternate", alternate)):
        text = json.dumps(records, allow_nan=False, indent=2 if stem == "shots" else None)
        (directory/(stem+".json")).write_text(text+"\n", encoding="utf8")
    write_omitted(directory, large)
    print("proof keys", ",".join(str(s["proof"]) for s in descriptions))
    print("movement keys", ",".join(str(i) for s in descriptions for i in s["moving"]))
    print("shadow", info)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("scene", type=Path, nargs="?")
    source.add_argument("--omit-only", action="store_true", help="only prepare the planting control")
    parser.add_argument("--draws", type=Path, default=Path("out/forest"))
    args = parser.parse_args()
    if args.omit_only:
        write_omitted(args.draws, planting_rows(args.draws/"forest15000.json"))
    else:
        build(args.scene, args.draws)
