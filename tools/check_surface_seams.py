"""Check the film's close approach to the fruit, including a shading discontinuity.

The original preview classified a hit as matte at a specular weight below
0.03. On one smooth, continuous apple this can change within a triangle.
Measure brightness differences at that boundary and on nearby controls
with a matched high-sample reference. Never use the boundary for shading.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from check_rounded import counts as room_counts
from check_dark import tone
from check_motion import Film, Y, leaf_profile, matched, require
from check_occlusion import CPU, Mesh, jitter, load_scene, unit
from check_takeover import ELDER
from walk_route import route

SCENE = Path("out/seated/grain.json")
MARKS = (360, 361, 362, 363, 364)
WIDTH, HEIGHT = 1920, 1080
CROP = (870, 604, 400, 315)
REFS = (("refA", 40001, 4096), ("refB", 83001, 8192))


def poses(scene=SCENE):
    return route(scene, 720, preroll=60)[:MARKS[-1]+1]


def capture(args, steps):
    common = [args.exe.resolve(), args.scene, "--elder", ELDER, "--leaf-normals", "surface",
              "--micromap", "5", "--validate", "--width", str(WIDTH), "--height", str(HEIGHT),
              "--depth", "12", "--reinhard", "--exposure", "1.65"]
    args.root.mkdir(exist_ok=True, parents=True)
    live, frozen = args.root/"live.json", args.root/"frozen.json"
    for path, data in ((live, steps), (frozen, [steps[i] for i in MARKS])):
        if path.exists():
            require(json.loads(path.read_text(encoding="utf8")) == data, f"changed route {path}")
        else:
            with path.open("x", encoding="utf8") as f:
                json.dump(data, f, allow_nan=False)
    require(not (args.root/args.label).exists(), "choose a new live recording name")
    if args.references:
        require(all(not (args.root/n).exists() for n, _, _ in REFS), "reference folders already present")
        for label, seed, spp in REFS:
            subprocess.run([*common, "--sequence", args.root/label, "--route", frozen,
                            "--record", "reference", "--samples", str(spp),
                            "--batch", "8", "--seed", str(seed)], check=True)
    subprocess.run([*common, "--sequence", args.root/args.label, "--route", live,
                    "--temporal", "--record", "analysis", "--seed", str(args.seed),
                    "--nee", "16", "--bounce-nee", "8", "--coverage", "4",
                    "--keyframes", ",".join(map(str, MARKS))], check=True)


def validate(film, refs, control, steps, scene=SCENE):
    vertices, triangles = room_counts(scene, True)
    r = film.report
    for item in [film, *refs] + ([control] if control else []):
        s = item.report
        require(s["validation"] and s["reinhard"] and abs(s["exposure"]-1.65) < 1.e-6
                and not s["filter"] and s["power"] == 1. and s["portal"]
                and s["display"] == s["warmup"] == 0 and s["depth"] == 12
                and (item.w, item.h) == (WIDTH, HEIGHT) and s["as"]["triangles"] == triangles
                and s["as"]["vertices"] == vertices and s["as"]["blas_count"] == 21
                and s["as"]["opacity_level"] == 5 and Path(s["scene"]).resolve() == scene.resolve()
                and Path(s["elder"]).resolve() == ELDER.resolve(), "unexpected capture settings")
        require(leaf_profile(s, "surface") == leaf_profile(r) and
                all(s[k] == r[k] for k in ("device", "driver_raw", "parts", "ray_order")),
                "inconsistent scene, GPU or normal map")
        if item.analysis:
            require(s.get("keyframes") == list(MARKS) and len(item.frames) == len(steps)
                    and s["primary_nee"] == 16 and s["bounce_nee"] == 8 and s["coverage"] == 4
                    and s["seed"] == r["seed"], "wrong live capture")
    require(0 <= r["seed"] < r["seed"] + len(steps) <= 2**32, "invalid live seed range")
    for i, (frame, want) in enumerate(zip(film.frames, steps, strict=True)):
        got = frame["step"]
        require(not got["cut"] and got["gain"] is None and got["time"]["camera"] == 0.
                and (frame["rays"] is not None) == (i in MARKS), f"override or missing frame {i}")
        for x, y in ((got, want), (got["time"], want["time"])):
            for k in y.keys()-{"time"}:
                require(np.array_equal(np.float32(x[k]), np.float32(y[k])), f"wrong {k} at {i}")
    for f, (_, seed, spp) in zip(refs, REFS, strict=True):
        q = f.report
        require((q["seed"], q["samples"], q["primary_nee"], q["bounce_nee"], q["coverage"]) ==
                (seed, spp, 1, 1, 0) and len(f.frames) == len(MARKS), "wrong reference samples")
        require(r["seed"]+len(steps) <= seed or seed+spp <= r["seed"], "overlapping path seeds")
        for i, frame in zip(MARKS, f.frames, strict=True):
            require(all(frame[k] == film.frames[i][k] for k in ("step", "axes", "light")),
                    f"reference pose mismatch at {i}")
    if control:
        matched(film, control)


def roi():
    x, y, w, h = CROP
    return np.s_[y:y+h, x:x+w]


def trace(mesh, v, tags, frame, sample, tag, depth):
    """Trace only this indoor patch. Both the shutter and elder are outside it."""
    x0, y0, w, h = CROP
    y, x = np.mgrid[y0:y0+h, x0:x0+w]
    eye, fw, right, up = np.array(frame["axes"])[:, :3]
    centre, u, z = np.array(frame["light"])[:3, :3]
    ox, oy = sample
    ray = unit(fw + right*(2*(x.ravel()[:, None]+ox)/WIDTH-1.)
               + up*(1.-2*(y.ravel()[:, None]+oy)/HEIGHT))
    face, t, bary = mesh.trace(eye, ray)
    require((face >= 0).all(), "patch leaves room")
    agree = (tags[face] == tag.ravel()) & (np.abs(t-depth.ravel()) <= .001)
    require(agree.mean() >= .999, "CPU and native guides disagree")
    g = v[mesh.tri[face]]
    pos = eye + t[:, None]*ray
    a, b, c = g[:, :, :3].transpose(1, 0, 2)
    normal = unit(np.cross(b-a, c-a))
    normal = np.where((normal*ray).sum(1)[:, None] > 0., -normal, normal)
    signed = ((centre-pos)*normal).sum(1)+abs(normal@u)+abs(normal@z)
    spec = (g[:, :, 7]*bary).sum(1)
    ns = unit((g[:, :, 4:7]*bary[..., None]).sum(1))
    return dict(ok=agree, weak=spec < .03, dark=signed < -.0001, normal=ns,
                face=face, depth=t, part=tags[face])


def boundaries(data, crop, width=CROP[2]):
    """Select adjacent, smoothly shaded fruit pairs before looking at any colour."""
    indices = np.arange(len(data["ok"])).reshape(-1, width)
    a = np.r_[indices[:, :-1].ravel(), indices[:-1].ravel()]
    b = np.r_[indices[:, 1:].ravel(), indices[1:].ravel()]
    fruit = data["ok"] & (data["part"] == crop)
    smooth = fruit[a] & fruit[b] & (abs(data["depth"][a]-data["depth"][b]) < .001)
    smooth &= (data["normal"][a]*data["normal"][b]).sum(1) > .998
    dark, weak = data["dark"], data["weak"]
    change = weak[a] != weak[b]
    shade = smooth & dark[a] & dark[b]
    groups = dict(crossing=shade & change, same_triangle=shade & change &
                  (data["face"][a] == data["face"][b]), control=shade & ~change,
                  lit_control=smooth & ~dark[a] & ~dark[b] & change,
                  horizon=smooth & (dark[a] != dark[b]))
    return fruit, {k: (a[q], b[q]) for k, q in groups.items()}


def paired(groups, brightness, reference):
    """Take the absolute difference between two signed spatial steps in display codes."""
    diff = brightness-reference
    result = {}
    for name, (a, b) in groups.items():
        require(len(a) > 0, f"missing {name} control")
        delta = np.abs(diff[b]-diff[a])
        require(np.isfinite(delta).all(), f"nonfinite {name} measurement")
        result[name] = dict(pairs=len(a), display_jump=float(np.abs(brightness[b]-brightness[a]).mean()),
                            expected_jump=float(np.abs(reference[b]-reference[a]).mean()),
                            jump_error=float(delta.mean()), over_5=int((delta > 5.).sum()),
                            p95=float(np.percentile(delta, 95)), peak=float(delta.max()))
    return result


def measure(args):
    steps = poses(args.scene)
    if args.exe:
        capture(args, steps)
    film = Film(args.root/args.label, "Analysis")
    refs = [Film(args.root/name, "Reference") for name, _, _ in REFS]
    control = Film(args.root/args.control, "Analysis") if args.control else None
    validate(film, refs, control, steps, args.scene)
    scene, v, tri, tags = load_scene(args.scene)
    crop = [p["name"].split(" |")[0] for p in scene["parts"]].index("Crop")+1
    cpu = CPU(args.embree)
    mesh = Mesh(cpu, v[:, :3], tri)
    report = dict(label=args.label, control=args.control, seed=film.report["seed"],
                  crop=CROP, frames=[], device=film.report["device"], refs=REFS, embree=cpu.version)
    try:
        for j, i in enumerate(MARKS):
            a = film.load(i)
            if control:
                b = control.load(i)
                for plane in (0, 2, 3):
                    require(np.array_equal(a[plane].view("u4"), b[plane].view("u4")),
                            f"changed raw input or guide {plane} at {i}")
                del b
            tag = a[2, ..., 2].view("u4")[roi()] & 65535
            sample = jitter(i, film.report["seed"])
            g = trace(mesh, v, tags, film.frames[i], sample, tag, a[3, ..., 3][roi()])
            fruit, groups = boundaries(g, crop)
            a0, b0 = [f.load(j)[0, ..., :3][roi()].astype(float).reshape(-1, 3) for f in refs]
            n, m = (f.report["samples"] for f in refs)
            target = (n*a0+m*b0)/(n+m)
            image = a[1, ..., :3][roi()].astype(float).reshape(-1, 3)
            ev = film.report["exposure"]
            y = tone(image, ev)
            ref = tone(target, ev)
            linear = (image[fruit]-target[fruit])@Y
            mass = np.maximum(.01, target[fruit]@Y).sum()
            stats = paired(groups, y, ref)
            split = paired(groups, tone(a0, ev), tone(b0, ev))
            row = dict(frame=i, pixels=int(fruit.sum()), cpu_mismatches=int((~g["ok"]).sum()),
                       absolute=float(abs(linear).sum()/mass), bias=float(linear.sum()/mass),
                       display_mae=float(abs(y[fruit]-ref[fruit]).mean()), groups=stats,
                       reference_disagreement={k: v["jump_error"] for k, v in split.items()})
            report["frames"].append(row)
            s, c = stats["same_triangle"], stats["control"]
            print(f"{i-60}   {row['absolute']:7.2%}   {row['display_mae']:5.2f}   "
                  f"{s['pairs']:5}   {s['jump_error']:5.2f}   {s['p95']:5.2f}   "
                  f"{s['over_5']:4}   {c['jump_error']:5.2f}")
    finally:
        mesh.close()
        cpu.close()
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("label", help="live capture name under --root")
    p.add_argument("--root", type=Path, default=Path("out/skin"))
    p.add_argument("--embree", type=Path, required=True)
    p.add_argument("--exe", type=Path, help="make a new live capture")
    p.add_argument("--references", action="store_true", help="also make both frozen captures")
    p.add_argument("--control", help="require identical raw and guide data")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--output", type=Path, help="new JSON for all five groups")
    p.add_argument("--scene", type=Path, default=SCENE)
    a = p.parse_args()
    if a.references and not a.exe:
        p.error("--references needs --exe")
    for name in (a.label, a.control):
        if name is not None and (name.lower() in ("", "..", "refa", "refb", "frozen.json", "live.json")
                                 or Path(name).name != name):
            p.error("use one new folder name for each recording")
    if not 0 <= a.seed < a.seed + MARKS[-1]+1 <= 2**32 or any(
            a.seed <= seed+spp-1 and seed <= a.seed+MARKS[-1] for _, seed, spp in REFS):
        p.error("unsafe or overlapping sample indices")
    if a.control and a.control.lower() == a.label.lower():
        p.error("choose a distinct control")
    if a.output and a.output.exists():
        p.error("--output must be new")
    print("film   abs Y     MAE   pairs    jump     p95    >5   control")
    data = measure(a)
    if a.output:
        with a.output.open("x", encoding="utf8") as f:
            json.dump(data, f, indent=2, allow_nan=False)
            f.write("\n")


if __name__ == "__main__":
    main()
