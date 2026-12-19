"""Reopen the packed Blender source and verify it against the native sidecar."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grain import ROOT, SOURCE
from grain_layout import array
from grain_transfer import UV


def check(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    header = json.loads(path.with_suffix('.json').read_text(encoding='utf8'))
    with path.with_suffix('.bin').open('rb') as f:
        vertices = np.fromfile(f, '<f4', 16*header['vertices']).reshape(-1, 16)
        triangles = np.fromfile(f, '<u4').reshape(-1, 3)
    check(len(triangles) == header['triangles'], "Truncated triangle buffer")
    check(np.isfinite(vertices).all() and triangles.max() < len(vertices), "Invalid vertex stream")
    return header, vertices, triangles


def check_maps(source, vertices):
    offsets = np.unique(vertices[vertices[:, 14] >= 0, 14])
    names = ("Trestle board", "Shutter", "End sections", "Frame and finishes")
    check(len(offsets) == len(names), "Missing atlas")
    reports = {}
    with source.with_suffix('.maps').open('rb') as fp:
        for offset, name in zip(offsets, names):
            check(fp.tell()/4 == offset and offset <= 16777216, "Offset out of range")
            w, h = map(int, np.fromfile(fp, "<u4", 2))
            check(1 <= w <= 8192 and 1 <= h <= 8192, "Invalid dimension")
            reports[name] = dict(offset_words=int(offset), width=w, height=h)
            for plane in ("Pigment", "Tangent", "Roughness"):
                data = np.fromfile(fp, np.uint8, w*h*4).reshape(h, w, 4)
                check(np.all(data[..., 3] == 255), "Expected fully opaque map")
                img = bpy.data.images[name+" | "+plane]
                space = 'sRGB' if plane == "Pigment" else 'Non-Color'
                check(img.packed_file and img.colorspace_settings.name == space,
                      f"Image packing or transfer function differs for {img.name}")
                check(tuple(img.size) == (w, h), "Dimension mismatch")
                raw = np.empty(data.shape, np.float32)
                img.pixels.foreach_get(raw.ravel())
                check(np.array_equal(data, np.rint(255*raw).astype(np.uint8)),
                      f"Readback differs for {img.name}")
                if plane == "Tangent":
                    check(np.all(data[..., 2] > 127), "Normal crosses the tangent plane")
            print("ATLAS", name, int(offset), w, h)
        check(not fp.read(1), "Unexpected bytes after the last map")
    return reports


def check_meshes(model, control, reports):
    scene = bpy.context.scene
    head, v, t = model
    old, before, tris = control
    check(head['maps'] is True and {**old, 'maps': True, 'vertices': len(v)} == head,
          "Control track, rig, portal or parts changed")
    check(np.array_equal(before[:, :3], v[:len(before), :3]), "Original point order changed")
    ids = {"Grain | "+label: a["offset_words"] for label, a in reports.items()}
    compare = [0, 1, 2, 4, 5, 6, 7, 11]
    groups = {}
    start = 0
    for part in head['parts']:
        name = part["name"]
        end = start+part["triangles"]
        a, b = before[tris[start:end]], v[t[start:end]]
        start = end
        check(np.array_equal(a[..., compare], b[..., compare]),
              f"Position, normal, gloss weight or emitter changed on {name}")
        check(np.all(b[..., 15] == 0), "Unexpected coverage data")
        check(np.all(b[..., 14] == b[:, :1, 14]), "Mixed map within a triangle")
        mapped = b[:, 0, 14] >= 0
        check(np.array_equal(a[~mapped], b[~mapped]), f"Unmapped corners changed on {name}")
        if not mapped.any():
            continue
        groups[name.split(" |")[0]] = int(mapped.sum())
        me = scene.objects[name].data
        me.calc_loop_triangles()
        loops = array(me.loop_triangles, 'loops', 3)
        uv = array(me.uv_layers[UV].uv, 'vector', 2, np.float32)
        check(np.array_equal(uv[loops], b[..., 12:14]), f"Packed UVs differ for {name}")
        slot = array(me.polygons, "material_index")
        tags = np.array([ids.get(m.name, -1) for m in me.materials])
        face = array(me.loop_triangles, "polygon_index")
        check(np.array_equal(tags[slot[face]], b[:, 0, 14]), f"Material mismatch for {name}")
        points = array(me.loop_triangles, 'vertices', 3)
        pigment = array(me.color_attributes['surface'].data, "color", 4, np.float32)
        roughness = array(me.attributes["roughness"].data, "value", dtype=np.float32)
        check(np.array_equal(pigment[points], b[..., [8, 9, 10, 7]]) and
              np.array_equal(roughness[points], b[..., 3]), f"Material data differs for {name}")
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='?')
    parser.add_argument('--seat-fruit', action='store_true',
                        help='check the optional three-apple placement in out/seated')
    parser.add_argument('--round-upright', action='store_true',
                        help='compare the finer post with the unchanged seated export')
    parser.add_argument('--seat-views', type=Path,
                        help='also project fruit gaps into frames 275 and 413 of a walk report')
    args = parser.parse_args()
    if args.seat_views and not args.seat_fruit:
        parser.error("--seat-views requires --seat-fruit")
    if args.round_upright and not args.seat_fruit:
        parser.error("--round-upright requires --seat-fruit")
    variant = "rounded" if args.round_upright else ("seated" if args.seat_fruit else "grain")
    folder = args.directory or ROOT/"out"/variant
    source = folder.resolve()/"grain"
    bpy.ops.wm.open_mainfile(filepath=str(source.with_suffix('.blend')))
    model = read(source)
    control = read(SOURCE)
    if args.round_upright:
        from grain_post import check_stock
        refined = read(source.with_name("post-control"))
        check_stock(control, refined)
        control = refined
    maps = check_maps(source, model[1])
    if args.seat_fruit:
        from grain_seating import translate, verify
        seating = verify(model, control, bpy.context.scene, args.seat_views)
        # Apply the declared placement to the in-memory control, then compare
        # every corner with exactly the same checks as the material study.
        translate(*control)
    groups = check_meshes(model, control, maps)
    sizes, hashes = {}, {}
    for ext in (".bin", ".json", ".maps"):
        file = source.with_suffix(ext)
        sizes[file.name] = file.stat().st_size
        hashes[file.name] = sha256(file.read_bytes()).hexdigest()
    result = dict(bytes=sizes, sha256=hashes, control_vertices=len(control[1]),
                  vertices=len(model[1]), triangles=len(model[2]), mapped=sum(groups.values()),
                  mapped_by_part=groups, maps=maps)
    if args.seat_fruit:
        reference = ROOT/"docs"/"engineering"/"grain"/"materials.json"
        expected = json.loads(reference.read_text(encoding="utf8"))["sha256"]
        if args.round_upright:
            baseline = ROOT/"out"/"seated"/"grain"
            check(hashes["grain.maps"] == expected["grain.maps"], "Shared timber atlas changed")
            result["upright"] = check_stock(read(baseline), model)
        else:
            restored = {**hashes, "grain.bin": seating["restored_sha256"]}
            check(restored == expected, "Changes beyond fruit placement in grain data")
        result["seating"] = seating
    source.with_name("materials.json").write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print("VERIFIED", result["triangles"], "triangles", result["mapped"], "textured")


if __name__ == '__main__':
    main()
