"""Require identical full motion films with and without Vulkan opacity maps."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from check_foliage import TREE, route
from check_foliage_front import face_route
from check_motion import require


def compare(a, b, level):
    x, y = [json.loads((path/"report.json").read_text(encoding="utf8")) for path in (a, b)]
    require(x["mode"] == y["mode"] == "Analysis" and x["validation"] and y["validation"],
            "need two validated analysis films")
    require(x["as"]["opacity_level"] == 0 and y["as"]["opacity_level"] == level > 0
            and y["as"]["opacity_unique"] > 0, "no active micromap or missing control")
    for key in ("device", "driver_raw", "width", "height", "scene", "elder", "portal",
                "primary_nee", "bounce_nee", "coverage", "seed", "samples", "depth",
                "temporal", "display", "filter", "power", "exposure", "reinhard", "parts", "rebuild"):
        require(x[key] == y[key], f"mismatched {key}")
    for key in ("vertices", "triangles", "blas_count", "deforming_blas"):
        require(x["as"][key] == y["as"][key], f"mismatched geometry {key}")
    require(len(x["frames"]) == len(y["frames"]) >= 120, "incomplete walk")
    digest = sha256()
    for i, (p, q) in enumerate(zip(x["frames"], y["frames"], strict=True)):
        for key in ("axes", "light", "step", "updates", "rays"):
            require(p[key] == q[key], f"mismatched {key} at {i}")
        name = f"{i:05}.bin"
        raw, fast = (f.joinpath(name).read_bytes() for f in (a, b))
        require(len(raw) == len(fast) == x["width"]*x["height"]*68, f"bad size at {i}")
        require(raw == fast, f"changed film at {i}")
        digest.update(fast)
    print(b.name, len(x["frames"]), "identical frames", y["as"]["opacity_bytes"], "bytes",
          digest.hexdigest())


def run(args):
    args.out.mkdir(exist_ok=True, parents=True)
    for name, steps, ev in [("crown", route(), -3.25), ("front", face_route(), .75),
                            ("combined", None, 1.65)]:
        base = args.out/f"{args.tag}-{name}-0"
        if steps:
            config = ["--width", "192", "--height", "108", "--route", args.out/f"{name}.json"]
            scene = TREE
            if args.exe:
                if config[-1].is_file():
                    require(json.loads(config[-1].read_text()) == steps, "different route")
                else:
                    with config[-1].open("x", encoding="utf8") as dst:
                        json.dump(steps, dst)
        else:
            config = ["--width", "384", "--height", "240", "--frames", "120",
                      "--elder", TREE, "--nee", "16", "--bounce-nee", "8", "--reinhard"]
            scene = Path("out/grain/grain.json")
        for level in (0, *args.levels):
            dest = args.out/f"{args.tag}-{name}-{level}"
            if args.exe:
                subprocess.run([args.exe.resolve(), scene, *config, "--exposure", str(ev),
                                "--record", "analysis", "--temporal", "--validate",
                                "--micromap", str(level), "--sequence", dest], check=True)
            if level:
                compare(base, dest, level)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--tag", default="check")
    parser.add_argument("--exe", type=Path, help="omit to verify an existing set of films")
    parser.add_argument("--levels", type=int, nargs="+", choices=range(1, 7), default=[5, 6])
    run(parser.parse_args())
