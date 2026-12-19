"""A denser 9 mm corner on the near post, leaving the shared atlas in place."""

from copy import deepcopy
from dataclasses import replace
import json

import bpy
import numpy as np

import bench
from aperture_craft import section
from aperture_shell import upright
from grain_layout import array, timber_sections


NAME = "Upright | near occlusion edge and prop"
SEGMENTS = 32
RINGS = 113
ORIGINAL = 60
REFINED = ORIGINAL+4*(SEGMENTS-2)


def stock_samples():
    x, y = (section(.076, .087, .009, 12, 10, n) for n in (2, SEGMENTS))
    nearest = np.linalg.norm(x[:, None]-y[None, :], axis=2).argmin(1)
    if not np.array_equal(x, y[nearest]) or np.any(np.diff(nearest) <= 0):
        raise ValueError("Original section points lost")
    return nearest


def pin_chart(old, new):
    """Carry each original fibre and cap UV through subdivision."""
    keep = np.r_[stock_samples(), REFINED]
    # Distribute the extra points within each original span. Normalising
    # the longer perimeter as a whole shifts the grain even on flat faces.
    arc = np.interp(new.around, new.around[keep], old.around)
    plane = new.section[1]+(old.section[1][0]-new.section[1][0])
    plane[keep] = old.section[1]
    return replace(new, section=(arc, plane), along=old.along)


def refine(scene, source, path):
    """Make a separate untextured control for the regular grain exporter."""
    obj = scene.objects[NAME]
    chart = next(timber_sections(obj, "Upright"))
    if chart.number or len(chart.around) != ORIGINAL+1 or len(chart.along) != RINGS:
        raise ValueError("Expected the original four rounded corners")
    # The extra perimeter points are all on the corners. Including them in
    # the median would change the colour of every original flat face.
    old = obj.data
    count = RINGS*ORIGINAL+2
    tint = array(old.color_attributes["surface"].data, "color", 4, np.float32)[:count, :3]
    median = np.median(tint, 0)
    replacement = upright(SEGMENTS)
    new = replacement.data
    # Keep the cap centres as authored, including the original end averages.
    for cap in (0, 1):
        a = ORIGINAL*RINGS+cap
        b = REFINED*RINGS+cap
        new.vertices[b].co = old.vertices[a].co
        new.color_attributes["surface"].data[b].color = old.color_attributes["surface"].data[a].color
        new.attributes["roughness"].data[b].value = old.attributes["roughness"].data[a].value
    new.update()
    # Reuse the old object to preserve its position in the draw list.
    obj.data = replacement.data
    bpy.data.objects.remove(replacement, do_unlink=True)
    bpy.context.view_layer.update()
    original = json.loads(source.with_suffix(".json").read_text(encoding="utf8"))
    control = deepcopy(original)
    bench.export(path, control)
    for old, new in zip(original["parts"], control["parts"], strict=True):
        if "motion" in old:
            new["motion"] = old["motion"]
    path.with_suffix(".json").write_text(json.dumps(control, indent=2)+"\n", encoding="utf8")
    return chart, median


def check_stock(before, after):
    """Verify the actual corner data in either an unpacked or a mapped pair."""
    old, v0, t0 = before
    header, v1, t1 = after
    expected = deepcopy(old)
    start = 0
    for part in expected["parts"]:
        if part["name"] == NAME:
            break
        start += part["triangles"]
    else:
        raise ValueError("Upright missing")
    delta = REFINED-ORIGINAL
    part["triangles"] += 2*RINGS*delta
    expected["triangles"] += 2*RINGS*delta
    expected["vertices"] += (RINGS+(2 if old.get("maps") else 0))*delta
    if header != expected:
        raise ValueError("Unexpected change to track, light, parts or counts")
    # The first stock includes the end fans. The second and third pieces
    # and the pin in the same object must agree with the previous export.
    old_end = start+2*RINGS*ORIGINAL
    new_end = start+2*RINGS*REFINED
    for a, b in ((t0[:start], t1[:start]), (t0[old_end:], t1[new_end:])):
        for j in range(0, len(a), 8192):
            s = slice(j, j+8192)
            if not np.array_equal(v0[a[s]], v1[b[s]]):
                raise ValueError("A surface outside the near post changed")
    # Every old section point has a counterpart, including each 45° point.
    nearest = stock_samples()

    def stock(v, t, count, indices):
        first = int(t[start:start+2*RINGS*count].min())
        side = first+np.arange(RINGS)[:, None]*count+indices
        chosen = np.r_[side.ravel(), first+RINGS*count+np.arange(2)]
        return v[chosen][:, [0, 1, 2, 3, 7, 8, 9, 10, 12, 13, 14]]

    if not np.array_equal(stock(v0, t0, ORIGINAL, np.arange(ORIGINAL)),
                          stock(v1, t1, REFINED, nearest)):
        raise ValueError("Old tool marks, colour, gloss, roughness or UV changed")
    return dict(quarter_segments=SEGMENTS, rings=RINGS, original_points=RINGS*ORIGINAL+2,
                unchanged_triangles=len(t0)-2*RINGS*ORIGINAL, extra_triangles=2*RINGS*delta)
