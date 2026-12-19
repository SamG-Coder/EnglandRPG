"""Measure off-camera reflected motion *after* DLSS Quality.

Prepare prints a command without launching the GPU. Verify accepts a second
capture with --against to compare builds on the same path, seed and device.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from check_motion import Y, require
from check_optics_mirror import EMISSION, FIXTURE, HALF, geometry, observe, projected
from check_slit_transition import LINEAR, rgb


WIDTH = 540
JUMP = 52
TURN = 92
# Keep the historical 60-frame mirror walk intact. Repeat all 32 steps
# outward and backward without pausing at the right edge. Finish at rest.
ROUTE = json.loads(FIXTURE.with_name("mirror-route.json").read_bytes())
ROUTE += [dict(time=dict(rigid=n/32)) for n in (*range(1, 33), *range(31, -1, -1), 0, 0, 0, 0)]
PHASE = np.array([step["time"]["rigid"] for step in ROUTE])
CENTRES, SPAN = projected(WIDTH, PHASE)
SPEED = np.diff(CENTRES, prepend=CENTRES[0])
KEEP = list(range(len(ROUTE)))


def prepare(root, exe):
    root.mkdir(parents=True, exist_ok=True)
    with (root/"route.json").open("x", encoding="utf8") as stream:
        json.dump(ROUTE, stream, allow_nan=False)
    cmd = [exe, "fixtures/optics/mirror.json", "--temporal", "--dlss", "quality",
           "--width", WIDTH, "--height", WIDTH, "--linear", "--seed", 1,
           "--depth", 12, "--nee", 1, "--bounce-nee", 1, "--record", "movie",
           "--route", root/"route.json", "--sequence", root/"film",
           "--keyframes", ",".join(map(str, KEEP))]
    print("& "+" ".join("'"+str(a).replace("'", "''")+"'" for a in cmd))


def check_report(root):
    r = json.loads((root/"film"/"report.json").read_bytes())
    expected = dict(mode="Movie", temporal=True, reconstruction="DLSS 4.5 Quality",
                    width=WIDTH, height=WIDTH, keyframes=KEEP, seed=1, depth=12,
                    samples=1, primary_nee=1, bounce_nee=1, power=1., display=0,
                    exposure=0., curve="linear")
    for key, value in expected.items():
        require(r[key] == value, f"{root} unexpected {key} = {r[key]!r}")
    require(Path(r["scene"]).resolve() == FIXTURE and len(r["frames"]) == len(ROUTE),
            f"{root} wrong mirror route")
    scene = json.loads(FIXTURE.read_bytes())
    axes = [[0., -2., 0.], [0., 1., 0.], [HALF, 0., 0.], [0., 0., HALF]]
    for i, frame in enumerate(r["frames"]):
        step = frame["step"]
        require(step["time"]["rigid"] == PHASE[i] and not step["cut"]
                and np.allclose(np.asarray(frame["axes"])[:, :3], axes, atol=1e-6)
                and np.allclose(np.asarray(frame["light"])[:, :3], scene["light"], atol=1e-6),
                f"{root} changed view, source, flag or cut at {i}")
    return r


def metrics(root):
    # Use the same central rows as observe(). The camera and receiver are
    # fixed, so the measured crossing should track the *virtual* pinhole.
    mid, dy = WIDTH//2, round(WIDTH*14/384)
    rows, crossings = [], []
    for i in KEEP:
        y = LINEAR[rgb(root/"film", i, (WIDTH, WIDTH))] @ Y
        hit = observe(y)
        rows.append(y[mid-dy:mid+dy])
        crossings.append((hit["x"], hit["width"]))
    x, w = np.asarray(crossings).T
    error = CENTRES-x
    sweep = (SPEED != 0) & (np.arange(len(ROUTE)) != JUMP)
    edge = abs(error)+.5*abs(SPAN-w)
    lag = error*np.sign(SPEED)
    starts = sweep & (np.roll(SPEED, 1) == 0)
    values = {
        "move median signed lag px": np.median(lag[sweep]),
        "move p95 absolute lag px": np.percentile(abs(lag[sweep]), 95),
        "move max absolute lag px": max(abs(lag[sweep])),
        "move max edge error px": max(edge[sweep]),
        "worst moving edge frame": np.argmax(np.where(sweep, edge, -1.)),
        "first step max trailing lag px": max((lag+.5*(w-SPAN))[starts]),
        "turn first signed lag px": lag[TURN],
        "turn max edge error px (0..3)": max(edge[TURN:TURN+4]),
        "jump first signed lag px": lag[JUMP],
        "jump max edge error px (0..3)": max(edge[JUMP:JUMP+4]),
    }
    stripe = np.stack(rows)/EMISSION
    # Same projected flag position on opposite legs, excluding the turn.
    # This measures directional disagreement, including stochastic noise.
    forward, backward = stripe[60:91], stripe[122:91:-1]
    require(np.array_equal(PHASE[60:91], PHASE[122:91:-1]), "mirror pairing")
    values["opposite passes RMS %"] = 100*np.sqrt(np.mean((forward-backward)**2))
    # At frame 52 an instant jump reveals the right end and covers the
    # left. Keep both masks fixed to avoid losing a trailing dark image.
    # Compare to the earlier left hold, independent of the jump's history.
    columns = np.arange(WIDTH)+.5
    revealed = abs(columns-CENTRES[JUMP-1])/SPAN
    covered = abs(columns-CENTRES[JUMP])/SPAN
    before = stripe[8:12].mean(0)
    halos = (revealed >= .32) & (revealed < .68)
    require(before[:, revealed < .32].mean() > .90 and before[:, covered < .32].mean() < .10,
            "wrong silhouette or contrast on initial hold")
    for offset in (0, 1, 4):
        diff = stripe[JUMP+offset]-before
        values[f"jump +{offset} revealed bias %"] = 100*diff[:, revealed < .32].mean()
        values[f"jump +{offset} covered bias %"] = 100*diff[:, covered < .32].mean()
        values[f"jump +{offset} old edge MAE %"] = 100*abs(diff[:, halos]).mean()
    return values


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "verify"))
    p.add_argument("root", type=Path)
    p.add_argument("--exe", type=Path, default=Path("out/EnglandRPG.exe"))
    p.add_argument("--against", type=Path)
    args = p.parse_args()
    geometry()
    if args.action == "prepare":
        prepare(args.root, args.exe)
        return
    r = check_report(args.root)
    if args.against:
        other = check_report(args.against)
        for key in ("render_size", "driver_raw", "device", "warmup", "validation", "opaque_response"):
            require(r[key] == other[key], f"unmatched {key}")
        for a, b in zip(r["frames"], other["frames"], strict=True):
            require(all(a[k] == b[k] for k in ("axes", "step", "light")), "different trajectories")
    roots = [args.against, args.root] if args.against else [args.root]
    scores = [metrics(path) for path in roots]
    print("540 px mirror, jump 52, reverse 92. Columns", *roots)
    for key in scores[0]:
        print(f"{key:32}", " ".join(f"{m[key]:9.4f}" for m in scores))


if __name__ == "__main__":
    main()
