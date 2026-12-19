"""Compare two adjacent direct-light probes in the Blender rear view."""

import json

from check_grain import check, rear_witness
from check_rounded import ROUNDED, SEATED, check_files


def inspect(scene, response):
    header = json.loads(scene.read_text(encoding="utf8"))
    columns = {}
    for x in (420, 421):
        data = rear_witness(scene, header, response, pixel=(x, 210))
        coarse, fine = (data["panel"][n] for n in (256, 512))
        check(abs(coarse["direct"]-fine["direct"]) < .001,
              f"unresolved panel grid at {scene}, {x}")
        columns[x] = data
    values = [s["panel"][512]["direct"] for s in columns.values()]
    return dict(columns=columns, difference=abs(values[1]-values[0]))


def compare():
    geometry = check_files(SEATED, ROUNDED)
    report = dict(geometry=geometry, source=str(SEATED), trial=str(ROUNDED), results={})
    for response in (None, "projected_v1"):
        a, b = (inspect(s, response) for s in (SEATED, ROUNDED))
        check(b["difference"] < a["difference"], "larger adjacent step on refined post")
        # Treat the control that removes the blocker as a diagnostic only.
        # Removing the post must add no visible direction at these two points.
        for entry in b["columns"].values():
            panel = entry["panel"][512]
            check(panel["visible"] > 0 and panel["extra"] == 0, "unexpected post shadow")
        report["results"][response or "original"] = dict(seated=a, rounded=b)
    return report


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, allow_nan=False))
