"""Measure the exported jug itself and compare matching linear render pairs."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np
from check_room import check, l2, load_pfm, opaque_response


def measure(root):
    h = json.loads((root / "side.json").read_text(encoding="utf8"))
    check(h["parts"][0]["name"].startswith("J01"), "wrong scene")
    with (root / "side.bin").open("rb") as f:
        points = np.fromfile(f, "<f4", h["vertices"]*16).reshape(-1, 16)[:, :3]
        faces = np.fromfile(f, "<u4", h["parts"][0]["triangles"]*3).reshape(-1, 3)
    tris = (points.astype(float)*1000)[faces]
    a, b, c = tris.transpose(1, 0, 2)
    signed = np.sum(np.cross(a, b)*c, axis=1)
    volume = signed.sum()/6e6
    centre = (signed[:, None]*(a+b+c)).sum(axis=0)/(4*signed.sum())
    check(2.9 < volume < 3.2, "bad signed volume")
    # Plane y=0. Intersect rays along +x with triangles spanning this plane.
    a, b, c = tris[(tris[:, :, 1].min(1) <= 0) & (tris[:, :, 1].max(1) >= 0)].transpose(1, 0, 2)
    n = np.cross(b-a, c-a)
    rows = {}
    for z in [195, 260, 280, 290, 300, 310, 320, 330, 340, 360]:
        keep = np.abs(n[:, 0]) > 1e-12
        x = np.divide((n*a).sum(1)-n[:, 2]*z, n[:, 0], where=keep, out=np.zeros(len(a)))
        p = np.column_stack([x, x*0, x*0+z])
        for start, end in [(a, b), (b, c), (c, a)]:
            keep &= (np.cross(end-start, p-start)*n).sum(1) >= 0
        hits = np.unique(x[keep].round(2))
        check(len(hits) == (6 if 260 <= z <= 340 else 4), f"unexpected section at {z}")
        rows[z] = hits.tolist()
    check(325 <= rows[195][-1]-rows[195][0] <= 337, "span drift")
    return {"pottery_litres": volume, "uniform_centroid_mm": centre.tolist(),
            "x_intercepts_by_z_mm_at_y_zero": rows}


def compare(root):
    results = {}
    for tag, native in [("J01", "j-native"), ("grip", "j-grip")]:
        ref = load_pfm(root / (tag+".pfm"))
        raw = load_pfm(root / (native+".pfm"))
        report = json.loads((root / (native+".json")).read_text(encoding="utf8"))
        check(ref.shape == raw.shape and report["validation"], "mismatched run")
        err = l2(raw, ref)
        results[tag] = {"frame_l2": err, "difference_mean": (raw-ref).mean((0, 1)).tolist(),
                        "native": {k: v for k, v in report.items() if k != "scene"}}
        check(err < (.05 if tag == "J01" else .09), "check the pair visually for drift")
    opaque_response(*(row["native"] for row in results.values()))
    return results


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    print(json.dumps(dict(section=measure(root), views=compare(root)), indent=2))
