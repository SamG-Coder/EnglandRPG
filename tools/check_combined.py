"""Replay the aperture and V01 together, then look down at the board.

Run from the repository root with a built native executable. All measurements
use renderer hit data and raw linear films, before display or exposure.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from check_motion import Film, Y, matched, require


ELDER = Path("fixtures/elder/V01.treegen")


def probe(wind, gain=1.):
    return dict(time=dict(camera=.74, rigid=.82, light=.61, wind=wind),
                eye=[-.1, -2., 1.6], aim=[-.35, -.6, .8], fov=34., gain=gain)


def capture(exe, scene, out):
    out.mkdir(parents=True, exist_ok=False)
    route = out / "probe.json"
    path = [probe(0.), probe(.85), probe(2.25), probe(0.), probe(.85, 0.)]
    route.write_text(json.dumps(path, indent=2) + "\n", encoding="utf8")
    base = [exe.resolve(), scene, "--elder", ELDER, "--validate",
            "--exposure", "1.65", "--reinhard"]
    subprocess.run([*base, "--sequence", out / "walk", "--frames", "33",
                    "--record", "analysis", "--temporal", "--coverage", "4",
                    "--width", "320", "--height", "200", "--depth", "12",
                    "--nee", "16", "--bounce-nee", "8"], check=True)
    for label, depth, seed in [("direct", 1, 1), ("repeat", 1, 60001),
                               ("rebuild", 1, 1), ("deep", 12, 1)]:
        command = [*base, "--route", route, "--sequence", out / label,
                   "--record", "reference", "--width", "128", "--height", "80",
                   "--samples", "512", "--batch", "8", "--seed", str(seed),
                   "--depth", str(depth), "--nee", "8", "--bounce-nee", "2"]
        if label == "rebuild":
            command.append("--rebuild")
        subprocess.run(command, check=True)


def visibility(film):
    parts = film.report["parts"]
    require(parts[-2:] == ["bark", "leaf"] and parts.count("Emitter") == 1
            and "Sweep" not in parts, "incorrect studio separation")
    labels = ("Emitter", "bark", "leaf")
    counts = []
    for index in range(len(film.frames)):
        tag = film.load(index)[2, ..., 2].view("<u4") & 65535
        require((tag > 0).all(), f"uncovered background at frame {index}")
        counts.append([np.count_nonzero(tag == parts.index(name) + 1) for name in labels])
    hits = np.asarray(counts)
    require((hits > 0).all(), "lost panel, bark or leaf coverage during the walk")
    return {name: dict(min_hits=int(x.min()), max_hits=int(x.max()))
            for name, x in zip(labels, hits.T)}


def below_sill(frame, portal):
    # All corner rays face +Y. On the near reveal plane the film projects
    # to a convex quadrilateral, so a corner attains its maximum height.
    eye, forward, right, up = np.asarray(frame["axes"])[:, :3]
    rays = np.array([forward + x*right + z*up for x in (-1, 1) for z in (-1, 1)])
    plane = portal["center"][1] - .5*portal["thickness"]
    require(plane > eye[1] and min(rays[:, 1]) > 0., "unsupported probe")
    points = eye + rays*((plane - eye[1])/rays[:, 1, None])
    sill = portal["center"][2] - portal["half_size"][1]
    clearance = float(sill - points[:, 2].max())
    require(clearance > 0 and np.abs(points[:, 0]).max() < 2., "camera can see the opening")
    return clearance


def shadows(direct, repeat, rebuild, deep, portal):
    matched(direct, repeat)
    matched(direct, rebuild)
    require(direct.report["depth"] == 1 and deep.report["depth"] == 12
            and rebuild.report["rebuild"] and not direct.report["rebuild"]
            and direct.report["seed"] != repeat.report["seed"], "invalid controls")
    frames = [f["axes"] for f in direct.frames]
    require(all(a == frames[0] for a in frames), "probe camera moved")
    for a, b in zip(direct.frames, deep.frames, strict=True):
        require(all(a[k] == b[k] for k in ("step", "axes", "light")), "depth pose mismatch")
    result = dict(clearance_below_sill_m=below_sill(direct.frames[0], portal))
    films = []
    for film in (direct, repeat, rebuild, deep):
        rgb = np.stack([film.load(i)[0, ..., :3] for i in range(5)])
        require(np.array_equal(rgb[0], rgb[3]), "wind return changed the raw film")
        require(not rgb[4].any(), "nonzero radiance with the only source off")
        films.append(rgb)
    result["rewind_max_rgb_error"] = max(float(np.abs(t[0] - t[3]).max()) for t in films)
    result["source_off_max_rgb"] = max(float(t[4].max()) for t in films)
    a, b, c, d = films
    result["refit_rebuild_max_rgb"] = float(np.abs(a - c).max())
    require(np.array_equal(a, c), "refit differs from rebuild, inspect the raw films")
    result["mean_y_direct"] = float((a[0] @ Y).mean())
    result["mean_y_depth12"] = float((d[0] @ Y).mean())
    require(result["mean_y_depth12"] > result["mean_y_direct"] > 0., "missing bounce light")
    result["wind"] = []
    for index in (1, 2):
        # Paired primary and source samples within a seed. Only the wind
        # changes. A second seed checks spatial agreement of the difference.
        x, y = [(rgb[0] - rgb[index]) @ Y for rgb in (a, b)]
        correlation = float(np.corrcoef(x.ravel(), y.ravel())[0, 1])
        require(correlation > 0.1, "weak evidence of moving shadows")
        result["wind"].append(dict(seconds=direct.frames[index]["step"]["time"]["wind"],
                                   changed_pixels=int(np.count_nonzero(x)),
                                   seed_correlation=correlation))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--scene", type=Path, default=Path("fixtures/aperture/aperture.json"))
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    header = json.loads(args.scene.read_text(encoding="utf8"))
    digest = sha256(args.exe.read_bytes()).hexdigest()
    capture(args.exe, args.scene, args.out)
    require(sha256(args.exe.read_bytes()).hexdigest() == digest, "binary changed during replay")
    walk = Film(args.out / "walk", "Analysis")
    probes = [Film(args.out / label, "Reference")
              for label in ("direct", "repeat", "rebuild", "deep")]
    for f in [walk, *probes]:
        r = f.report
        require(r["validation"] and r["portal"] and Path(r["elder"]) == ELDER
                and r["as"]["triangles"] == header["triangles"] + 234359
                and r["as"]["vertices"] == header["vertices"] + 202521
                and r["as"]["deforming_blas"] == 2, "unexpected scene or validation settings")
    report = dict(device=walk.report["device"], driver_raw=walk.report["driver_raw"],
                  scene=args.scene.as_posix(), binary_sha256=digest,
                  triangles=walk.report["as"]["triangles"], vertices=walk.report["as"]["vertices"],
                  walk_frames=len(walk.frames),
                  visible=visibility(walk), board=shadows(*probes, header["portal"]))
    summary = json.dumps(report, indent=2, allow_nan=False)
    (args.out / "checks.json").write_text(summary + "\n", encoding="utf8")
    print(summary)


if __name__ == "__main__":
    main()
