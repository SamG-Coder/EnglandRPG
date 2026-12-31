"""Test a single TreeGen fixture and falsify incorrect foliage coverage on the GPU.

The synthetic TGE1 below is measurement equipment. A square held one metre over
the sweep is viewed from above and then entirely outside the primary camera rays.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from check_room import ROOT, check, load_pfm


def panel(alpha):
    size = dict(width=2, height=2)
    parts = [dict(name="bark", n=3, i=3), dict(name="leaf", n=4, i=6)]
    meta = dict(height=4, profile="full", levels=[dict(parts=parts)], materials=[
        dict(name=p["name"], maps=[size]*3, opacity=1) for p in parts])
    header = json.dumps(meta).encode()
    stream = bytearray(b"TGE1"+struct.pack("<I", len(header))+header)
    for a in [255, alpha]:
        stream.extend(bytes([98, 170, 83, a])*4+bytes([128, 128, 255, 255])*4+
                      bytes([255, 130, 0, 0])*4)
    # Bark triangle behind the backdrop gives a known 4 m studio height.
    for points, indices in [
        ([(0, 0, -8), (1, 0, -8), (0, 4, -8)], [0, 1, 2]),
        ([(-1, 1, 1), (1, 1, 1), (1, 1, -1), (-1, 1, -1)], [0, 1, 2, 0, 2, 3]),
    ]:
        n = len(points)
        for field in [points, [(0, 1, 0)]*n, [(1, 1, 1)]*n, [(0, 0), (1, 0), (1, 1), (0, 1)][:n]]:
            stream.extend(np.array(field, "<f4").tobytes())
        stream.extend(bytes(n*4))
        stream.extend(np.array(indices, "<u4").tobytes())
    return stream


def controls(exe, root):
    result = {}
    for label, camera in [("primary", ["0,-0.1,3", "0,0,1", "24"]),
                          ("shadow", ["0.6,-3,0.8", "0.6,0.55,0", "8"])]:
        images = {}
        for alpha in [0, 109, 110, 255]:
            target = root / f"{label}-{alpha}"
            path = target.with_suffix(".treegen")
            path.write_bytes(panel(alpha))
            subprocess.run([str(exe), str(path), "--output", str(target), "--validate",
                            "--width", "96", "--depth", "1", "--samples", "64",
                            "--batch", "4", "--camera", *camera], check=True, stdout=subprocess.PIPE)
            images[alpha] = load_pfm(target.with_suffix(".pfm"))
        check(np.array_equal(images[0], images[109]), "below-threshold alpha failed")
        check(np.array_equal(images[255], images[110]), "above-threshold alpha failed")
        change = np.abs(images[0]-images[255]).mean()
        check(change > .025, label+" had no material effect")
        if label == "shadow":
            check(images[255].mean() < images[0].mean()*.35, "floor failed to darken")
        result[label] = {str(a): float(v.mean()) for a, v in images.items()}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    folder = ROOT / "fixtures/elder"
    meta = json.loads((folder/"recipe.json").read_text(encoding="utf8"))
    check(meta["sha256"] == sha256((folder/"V01.treegen").read_bytes()).hexdigest(),
          "TreeGen pack differs from recorded recipe")
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(controls(parser.parse_args().exe.resolve(), Path(tmp)), indent=2))
