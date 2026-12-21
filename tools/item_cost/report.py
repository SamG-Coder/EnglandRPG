"""Combine paired item measurements from the identical scene, camera and pose."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_text(encoding="utf8"))


def lines(folder, name):
    with (folder / (name + ".jsonl")).open(encoding="utf8") as f:
        return {v["id"]: v for s in f if (v := json.loads(s))}


def labels(audit):
    if not audit:
        return {}
    names = {}
    for tree, spec in json.loads(audit.read_text(encoding="utf8"))["tree_assets"].items():
        for part, obj in spec["parts"].items():
            key = (part, obj["triangles"])
            names[key] = None if key in names else tree
    return names


def evidence(deltas):
    # Two-sided exact sign test. An isolated 8-pair screen is exploratory.
    n = len(deltas)
    count = min(sum(x > 0 for x in deltas), sum(x < 0 for x in deltas))
    ties = deltas.count(0.0)
    p = 2 * sum(math.comb(n, k) for k in range(count + ties + 1)) / 2**n
    return n >= 32 and p < 0.01


def combine(folders, audit):
    meta = read(folders[0], "summary")
    groups = lines(folders[0], "groups")
    tests = {}
    dispatch = {}
    names = labels(audit)
    for folder in folders:
        info = read(folder, "summary")
        for k in ["pose_seconds", "groups", "output", "render_size", "rays", "view", "sky_pixels"]:
            if info[k] != meta[k]:
                raise ValueError(f"{folder} has a different {k}")
        more = lines(folder, "groups")
        for idx, g in groups.items():
            if any(g[k] != more[idx][k] for k in g if k != "refits_ms"):
                raise ValueError(f"{folder} changed geometry for {idx}")
        if (folder / "control.json").exists() and any(read(folder, "control")["rays_delta"]):
            raise ValueError("The control changed ray counts")
        for i, v in lines(folder, "costs").items():
            # A follow-up replaces the screening run so it tests independently.
            t = v["trace"]
            if i in tests and t["rays_delta"] != tests[i]["rays_delta"]:
                raise ValueError(f"Inconsistent ray differences at {i}")
            tests[i] = t
        if (folder / "deformation.json").exists():
            dispatch.update({p["id"]: p["cost"] for p in read(folder, "deformation")})
    if sum(g["primary_pixels"] for g in groups.values()) + meta["sky_pixels"] != math.prod(
        meta["render_size"]
    ):
        raise ValueError("Unaccounted primary hits")
    rows = []
    for i, g in groups.items():
        if g["copies"] and i not in tests:
            raise ValueError(f"Missing trace comparison for {i}")
        dynamic = bool(g["refits_ms"])
        if dynamic != (i in dispatch):
            raise ValueError(f"Missing or unexpected dispatch for {i}")
        d = dispatch.get(i, {})
        cloth = d.get("cloth")
        t = tests.get(i, {})
        samples = t.get("samples_ms", [])
        rays = t.get("rays_delta", [0] * 4)
        name = g["item"]
        if tree := names.get((name, g["triangles"])):
            name = f"{tree} | {name}"
        rows.append(
            dict(
                id=i,
                item=name,
                kind=g["kind"],
                copies=g["copies"],
                triangles=g["triangles"],
                placed=g["triangles"] * g["copies"],
                primary=g["primary_pixels"],
                blas_mib=round(g["blas_bytes"] / 1048576, 4),
                dynamic_vertices=d.get("vertices", 0),
                refit_ms=round(median(g["refits_ms"]), 6) if dynamic else 0.0,
                deform_ms=round(d["dispatch_ms"]["p50"], 6) if dynamic else 0.0,
                cloth_points=cloth["points"] if cloth else 0,
                cloth_us=round(cloth["step_us"]["p50"], 3) if cloth else 0.0,
                trace_ms=round(median(samples), 5) if samples else None,
                pairs=len(samples),
                consistent=evidence(samples),
                ray_delta=sum(rays),
                path_delta=rays[0],
                shadow_delta=rays[1],
                reflection_delta=rays[2],
            )
        )
    return dict(rows=rows, scene=meta)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", nargs="+", type=Path)
    p.add_argument("--audit", type=Path)
    args = p.parse_args()
    output = args.runs[0]
    data = combine(args.runs, args.audit)
    rows = data["rows"]
    with (output / "items.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    template = Path(__file__).with_name("report.html").read_text(encoding="utf8")
    table = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    (output / "index.html").write_text(template.replace("/*DATA*/", table), encoding="utf8")
    print(
        f"{len(rows)} groups, {sum(v['pairs'] for v in rows)} pairs, {sum(v['copies'] for v in rows)} placements"
    )


if __name__ == "__main__":
    main()
