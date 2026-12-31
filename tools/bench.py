"""Speed figures from the live loop, on the same walk and fight every time.

    python tools/bench.py NEW_FOLDER EXECUTABLE [MORE_EXECUTABLES] [--neural] [--quick]
    python tools/bench.py NEW_FOLDER EXECUTABLE [MORE_EXECUTABLES] --pictures 30
    python tools/bench.py --table FOLDER

Each run opens a hidden window at 2560 x 1440, DLSS Quality, Preset M, with
Reflex, VSync and Frame Generation off. The scene clock steps one sixtieth of
a second per drawn frame and the controls are scripted, so every build draws
the same pictures. Figures cover rendered frames only. Three plain runs give
the times. A fourth, slightly slower run splits them by pass. Builds take
turns, so a warming card or a busy desktop cannot favour one of them. The
last picture of every run lands beside its figures.

The driver recompiles the tracing shader while it is in use and swaps the
faster version in after some twenty seconds. It also rounds differently, so
the noise changes with it. Every build therefore draws each case once before
anything counts. --prime N sets how often, and 0 skips it.

Other programs may use the card as well, and a steady looking median does not
prove that they did not. The table says how much of the card they took during
the plain runs. --quiet SECONDS waits for a quiet card before each run that
counts and repeats a disturbed one, but gives up once it has lost that long.

--pictures N gives no speed figures. It takes a digest of every picture and
saves each Nth one, then compares every run with the first run of the first
build. Name one build with --runs 2 to see how far it repeats itself. The
warm frames do not count. Each round after them starts with fresh history.
"""

import argparse
import json
import math
import re
import shlex
import subprocess
import time
from pathlib import Path

import card_load

HOLDING = Path("out/holding")
PEOPLE = Path("out/people")
VILLAGE = [HOLDING / "village.json", "--plantings", HOLDING / "village.plants.json", "--view",
           "--animate", "--leaf-normals", "surface", "--micromap", "auto",
           "--coverage", 4, "--exposure", 0.95]  # fmt: skip
SHOWROOM = ["fixtures/arms/showroom.json", "--view", "--exposure", 0.64]
CASES = {
    "walk": "Village walk",
    "resident": "Village, one man",
    "fight": "Village fight",
    "showroom": "Showroom fight",
    "live": "Living village, a walk",
}
WARM, ROUND = 60, 360
BUDGET = 1000 / 60
# Per cent of the card that other programs may use in a run that counts. The
# desktop itself takes two or three.
QUIET = 6


def command(executable, case, target, args, extra):
    line = [executable, *(SHOWROOM if case == "showroom" else VILLAGE)]
    if case == "live":
        line += ["--live", args.cast, *(["--hour", args.hour] if args.hour is not None else [])]
    elif case != "walk":
        line += ["--third-person", "--resident", args.resident]
    if case in ("fight", "showroom"):
        line += ["--opponent", args.opponent]
    line += [
        "--depth", 8, "--nee", 2, "--bounce-nee", 1, "--filmic",
        "--width", args.width, "--height", args.height,
        "--dlss", "quality", "--dlss-model", "m", "--ray-reconstruction", "off",
        "--dlss-nr", "on" if args.neural else "off",
        "--reflex", "off", "--frame-generation", "off", "--vsync", "off",
        "--review-live", WARM + ROUND * args.rounds, "--bench", target,
    ]  # fmt: skip
    if args.neural:
        line += ["--nr-style", 0, "--nr-intensity", 50]
    return [str(v) for v in line + args.extra + extra]


def rank(values, percent):
    """Nearest rank, as in docs/engineering/motion/performance-method.md."""
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * percent / 100) - 1]


def mean(values):
    return sum(values) / len(values)


class Run:
    def __init__(self, path):
        r = self.report = json.loads(path.read_text(encoding="utf8"))
        if (r["version"] != 1 or r["validation"] or r.get("pictures")
                or r["presentation"]["generation"] != "off"):  # fmt: skip
            raise ValueError(f"{path} is not a plain speed run")
        self.gpu, self.cpu, self.passes = r["gpu"], r["cpu"], r["passes"]
        # The laps tile the loop, so their sum is the time between frames.
        self.frame = [sum(row) for row in zip(*self.cpu.values(), strict=True)]
        self.host = [a - b for a, b in zip(self.frame, self.cpu["wait"], strict=True)]
        # Older builds submitted once per frame and waited right after it.
        flight = r.get("flight", self.cpu["wait"])
        self.late = [a - b for a, b in zip(flight, self.gpu, strict=True)]
        self.card = sum(h["usage"] for h in r["memory"]["driver_device_local_bytes"])


class Set:
    """Every run of one build in one case."""

    def __init__(self, folder, case, others):
        runs = [Run(p) for p in sorted(folder.glob(f"{case}-*.json"))]
        self.plain = [r for r in runs if not r.passes]
        self.split = next((r for r in runs if r.passes), None)
        self.pictures = {r.report["picture"] for r in runs}
        if not self.plain:
            raise ValueError(f"no plain {case} run in {folder}")
        loads = [v["mean"] for n, v in others.items() if v and re.fullmatch(rf"{case}-\d+", n)]
        self.others = max(loads, default=None)

    def pool(self, name):
        return [v for r in self.plain for v in getattr(r, name)]

    def steady(self, name):
        """The middle run of each frame. Every run draws the same frames."""
        runs = zip(*(getattr(r, name) for r in self.plain), strict=True)
        return [rank(same, 50) for same in runs]

    def disturbed(self):
        """Share of frames a tenth slower than the same frame in its quickest run."""
        runs = zip(*(r.frame for r in self.plain), strict=True)
        return mean([v > 1.1 * min(same) for same in runs for v in same])

    def section(self, name):
        return mean([v for r in self.plain for v in r.cpu.get(name, [0.0])])


def grid(head, rows):
    widths = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]

    def line(row):
        cells = [str(c).ljust(w) if i == 0 else str(c).rjust(w)
                 for i, (c, w) in enumerate(zip(row, widths, strict=True))]  # fmt: skip
        return "| " + " | ".join(cells) + " |"

    rule = ["-" * w if i == 0 else "-" * (w - 1) + ":" for i, w in enumerate(widths)]
    return "\n".join([line(head), line(rule), *map(line, rows)])


def difference(a, b):
    """Two stored pictures. Steps are out of 255 in the colour channels."""
    import numpy as np
    from PIL import Image

    a, b = (np.asarray(Image.open(p).convert("RGB"), dtype=np.int16) for p in (a, b))
    d = b - a
    worst = np.abs(d).max(axis=2)
    return [f"{np.abs(d).mean():.3f}", f"{d.mean():+.4f}", str(worst.max()),
            f"{(worst > 0).mean():.2%}", f"{(worst > 8).mean():.3%}"]  # fmt: skip


def number(path):
    """Which run of its case it was."""
    return int(path.stem.rpartition("-")[2])


def recorded(folder, case):
    """The reports of all runs of a case, the first one first."""
    return sorted((p for p in folder.glob(f"{case}-*.json") if p.stem[len(case) + 1 :].isdigit()), key=number)


def pictures(folder, note):
    out = ["Every picture against the first run of the first build. Differences are in steps of "
           "1/255 over the saved pictures."]  # fmt: skip
    rows, saved = [], []
    for case in note["cases"]:
        runs = [(b, p) for b in note["builds"] for p in recorded(folder / b, case)]
        shown = [json.loads(p.read_text(encoding="utf8"))["pictures"][WARM:] for _, p in runs]
        for (build, path), seen in list(zip(runs, shown, strict=True))[1:]:
            unlike = [i for i, (x, y) in enumerate(zip(shown[0], seen, strict=True)) if x != y]
            rows.append([CASES[case], f"{build} {number(path)}", len(seen), len(seen) - len(unlike),
                         unlike[0] if unlike else "none"])  # fmt: skip
            for a in sorted(runs[0][1].parent.glob(f"{runs[0][1].stem}-*.png")) if unlike else []:
                b = path.parent / a.name.replace(runs[0][1].stem, path.stem)
                saved.append([f"{CASES[case]}, {build} {number(path)}, {int(a.stem[-4:])}",
                              *difference(a, b)])  # fmt: skip
    out.append(grid(["Case", "Run", "Pictures", "Identical", "First unlike"], rows))
    if saved:
        out.append(grid(["Saved picture", "Mean", "Signed", "Largest", "Pixels changed",
                         "Above 8"], saved))  # fmt: skip
    return "\n\n".join(out)


def table(folder):
    note = json.loads((folder / "bench.json").read_text(encoding="utf8"))
    if note.get("pictures") is not None:
        return pictures(folder, note)
    builds = note["builds"]
    others = note.get("others", {})
    sets = {(c, b): Set(folder / b, c, others.get(b, {})) for c in note["cases"] for b in builds}
    out = [f"{note['output'][0]} x {note['output'][1]}, DLSS Quality, Preset M, Neural Rendering "
           f"{'on at 50%' if note['neural'] else 'off'}. Milliseconds, {note['runs']} runs of "
           f"{ROUND * note['rounds']} frames per row."]  # fmt: skip
    rows = []
    for (case, build), s in sets.items():
        frame, gpu, host = (s.pool(n) for n in ("frame", "gpu", "host"))
        each = [rank(r.frame, 95) for r in s.plain]
        p95 = rank(frame, 95)
        rows.append([CASES[case], build, *(f"{rank(frame, p):.2f}" for p in (50, 95, 99)),
                     f"{min(each):.2f} to {max(each):.2f}", f"{rank(s.steady('frame'), 95):.2f}",
                     f"{s.disturbed():.1%}", "-" if s.others is None else f"{s.others:.0f}%",
                     f"{1000 / p95:.0f}",
                     f"{rank(gpu, 50):.2f}", f"{rank(gpu, 95):.2f}",
                     f"{rank(host, 50):.2f}", f"{rank(host, 95):.2f}", f"{mean(s.pool('late')):.2f}",
                     f"{max(r.card for r in s.plain) / 2**30:.2f}",
                     "yes" if p95 <= BUDGET else "no"])  # fmt: skip
    out.append(grid(["Case", "Build", "Frame p50", "p95", "p99", "p95 by run", "Steady p95",
                     "Disturbed", "Others on card", "Frames/s at p95", "GPU p50", "GPU p95",
                     "CPU p50", "CPU p95", "Late wake", "Card GiB", "60 at p95"], rows))  # fmt: skip
    if any((s.others or 0) > QUIET for s in sets.values()):
        out.append("Other programs used the card during these runs. Repeat them when it is quiet.")
    for title, pick in (("GPU pass, mean", lambda s: s.split and s.split.passes),
                        ("CPU section, mean", lambda s: s.plain[0].cpu)):  # fmt: skip
        names = {}
        for s in sets.values():
            for name in pick(s) or ():
                names.setdefault(name, None)
        head = [title] + [f"{CASES[c]}, {b}" for c, b in sets]

        def value(s, name, pick=pick):
            if pick(s) is None:
                return "-"
            if pick(s) is s.plain[0].cpu:
                return f"{s.section(name):.3f}"
            return f"{mean(pick(s)[name]):.3f}" if name in pick(s) else "-"

        body = [[name, *(value(s, name) for s in sets.values())] for name in names]
        if body:
            body.sort(key=lambda r: -max(float(v) for v in r[1:] if v != "-"))
            out.append(grid(head, body))
    for case in note["cases"]:
        seen = [sets[case, b].pictures for b in builds]
        whole = set().union(*seen)
        out.append(f"{CASES[case]}: " + (
            "every run ended on the same picture, bit for bit." if len(whole) == 1 else
            "pictures differ. " + ", ".join(f"{b} {'/'.join(sorted(p))}"
                                            for b, p in zip(builds, seen, strict=True))))  # fmt: skip
    return "\n\n".join(out)


def run(line, args, log):
    """One run of the engine and what other programs did to the card meanwhile."""
    watch = card_load.watch(line[len(shlex.split(args.front))])
    try:
        # Relative scene and fixture paths resolve from the prepared checkout.
        with log.open("w", encoding="utf8") as out:
            subprocess.run(line, cwd=args.project, check=True, stdout=out, stderr=subprocess.STDOUT)
    finally:
        load = watch and watch.close()
    return load


def wait_for_quiet(patience):
    """Returns the time it took, which can be more than there was."""
    begin = time.monotonic()
    while time.monotonic() - begin < patience and (watch := card_load.watch()):
        time.sleep(2.5)
        if watch.close()["mean"] <= QUIET:
            break
    return time.monotonic() - begin


def measure(args):
    folder = args.folder.resolve()
    if folder.exists():
        raise FileExistsError(f"Choose a new folder. {folder} already exists")
    builds = {p.stem.lower(): p.resolve() for p in args.executables}
    if len(builds) != len(args.executables) or not all(
        re.fullmatch(r"[\w.-]+", b) and p.is_file() for b, p in builds.items()
    ):
        raise ValueError("Give each executable a distinct plain name")
    for b in builds:
        (folder / b).mkdir(parents=True)
    note = dict(builds=list(builds), cases=args.cases, runs=args.runs, rounds=args.rounds,
                neural=args.neural, output=[args.width, args.height],
                pictures=args.pictures, prime=args.prime)  # fmt: skip
    note["others"] = {b: {} for b in builds}
    front, patience = shlex.split(args.front), args.quiet
    for case in args.cases:
        # Set and pictures() read names that begin with the case.
        names = [f"prime-{case}-{i + 1}" for i in range(args.prime)]
        names += [f"{case}-{i + 1}" for i in range(args.runs)]
        names += [f"{case}-passes"] * args.split
        for name in names:
            extra = ["--passes"] if name.endswith("passes") else []
            if args.pictures is not None and not name.startswith("prime"):
                extra = ["--pictures", args.pictures]
            for build, executable in builds.items():
                target = folder / build / f"{name}.json"
                line = [*front, *command(executable, case, target, args, extra)]
                counts = args.pictures is None and not name.startswith("prime")
                while True:
                    if counts:
                        patience -= wait_for_quiet(patience)
                    for old in (target, target.with_suffix(".png")):
                        old.unlink(missing_ok=True)
                    begin = time.monotonic()
                    load = run(line, args, target.with_suffix(".log"))
                    note["others"][build][name] = load
                    (folder / "bench.json").write_text(json.dumps(note, indent=2) + "\n", encoding="utf8")
                    busy = load["mean"] if load else 0
                    print(build, name, f"others {busy:.0f}%" if load else "", flush=True)
                    if not counts or busy <= QUIET or patience <= 0:
                        break
                    patience -= time.monotonic() - begin


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("folder", type=Path, help="new folder, or a finished one with --table")
    p.add_argument("executables", type=Path, nargs="*", help="the first is the reference")
    p.add_argument("--table", action="store_true", help="print a finished folder again")
    p.add_argument("--project", type=Path, default=Path("."), help="checkout with the prepared out")
    p.add_argument("--cases", nargs="+", choices=CASES, default=[c for c in CASES if c != "live"],
                   help="live needs a cast and is left out unless you name it")
    p.add_argument("--runs", type=int, help="three, or one with --quick or --pictures")
    p.add_argument("--rounds", type=int, help=f"times {ROUND} timed frames per run, normally two")
    p.add_argument("--prime", type=int, default=1, help="runs thrown away before the first")
    p.add_argument("--pictures", type=int, help="compare every picture and save each Nth")
    p.add_argument("--no-split", dest="split", action="store_false", help="skip the run by pass")
    p.add_argument("--quick", action="store_true", help="one round, one run and the split")
    p.add_argument("--neural", action="store_true", help="add Neural Rendering at 50%%")
    p.add_argument("--quiet", type=float, default=0, metavar="SECONDS",
                   help="time that may be lost in all to other programs on the card")  # fmt: skip
    p.add_argument("--front", default="", help="command put before every run, such as a shared lock")
    p.add_argument("--resident", type=Path, default=PEOPLE / "duel-player/resident.json")
    p.add_argument("--opponent", type=Path, default=PEOPLE / "second/resident.json")
    p.add_argument("--cast", type=Path, default=PEOPLE / "cast.json", help="who is in the live case")
    p.add_argument("--hour", type=float, help="of the live case")
    p.add_argument("--width", type=int, default=2560)
    p.add_argument("--height", type=int, default=1440)
    p.add_argument("--extra", type=shlex.split, default=[], help="further engine options, quoted")
    args = p.parse_args()
    short = args.quick or args.pictures is not None
    args.runs = args.runs or (1 if short else 3)
    args.rounds = args.rounds or (1 if short else 2)
    args.split &= args.pictures is None
    if not args.table:
        if not args.executables:
            p.error("name at least one executable")
        measure(args)
    text = table(args.folder)
    if not args.table:
        (args.folder / "table.md").write_text(text + "\n", encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
