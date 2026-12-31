"""Audit the packed native material inputs without a GPU or Blender.

    python tools/audit_materials.py --self-test
    python tools/audit_materials.py --output out/materials.json
    python tools/audit_materials.py out/studio/room.json

The default pair is the prepared village and studio. The village loader
also appends village.plants.json when present. Use --base-only to omit it.
A .surfaces.json beside a scene is verified against the packed bytes.
Records without a registry can reuse labels from another audited scene
only on exact payload and dimension matches. Numeric offsets are u32 words.

Counts describe stored prototypes and placed triangles separately. Areas,
UV distortion and tangent checks apply to source meshes in their rest poses.
Principal stretch uses registered tile metres, or texel dimensions for
unregistered records. Ratios above 32 flag long, thin charts for inspection.
The area and stretch flags are diagnostic, not material validity tests.
Neither triangle count nor area estimates how many pixels a surface occupies.
See shaders/{visibility,material,ground}.glsl for channel interpretation.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np

LIMIT = 128*1024*1024
CHUNK = 65536
STRETCH = 32.
DEFAULTS = (Path("out/holding/village.json"), Path("out/studio/room.json"))


def check(valid, message):
    if not valid:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def histogram(plane):
    # Do not materialise 2048^2 x 4 floating-point channels at once.
    counts = np.bincount(plane.ravel(), minlength=256)
    values = np.flatnonzero(counts)
    weights = counts[values].astype(float)/plane.size
    mean = weights @ values
    return dict(lo=int(values[0]), hi=int(values[-1]), levels=len(values),
                mean=round(float(mean), 4), sd=round(float(np.sqrt(weights @ (values-mean)**2)), 4))


def describe(offset, width, height, pixels, label=None, registry=None, catalog=None):
    check(offset == int(np.float32(offset)), "inexact float32 texture address")
    check(0 < width <= 8192 and 0 < height <= 8192, "invalid texture size")
    check(pixels.nbytes == 12*width*height, "truncated texture")
    digest = sha256(pixels).hexdigest()
    known = (catalog or {}).get((width, height, digest))
    if registry is not None:
        check(offset in registry, f"missing registration at {offset}")
        label, meta = registry[offset]
        check(meta["texels"] == [width, height] and meta["sha256"] == digest,
              f"wrong map dimensions or digest for {label}")
    elif known is not None and label is None:
        label, meta = known
    else:
        meta = {}
    if meta.get("metres") is not None:
        dims = np.asarray(meta["metres"], float)
        check(dims.shape == (2,) and np.isfinite(dims).all() and dims.min() > 0.,
              "invalid material dimensions")
    planes = pixels.reshape(3, -1, 4)
    channels = [{ch: histogram(plane[:, i]) for i, ch in enumerate("rgba")} for plane in planes]
    return dict(label=label or f"map@{offset}", address=offset, texels=[width, height],
                metres=meta.get("metres"), sha256=digest, channels=channels, uses=[])


def atlas(path, registry=None, catalog=None):
    size = path.stat().st_size
    check(20 <= size <= LIMIT*4 and size % 4 == 0, "invalid V01 length")
    raw = np.memmap(path, "<u4", "r") if size > 65536 else np.fromfile(path, "<u4")
    offset, maps = 0, {}
    while offset < len(raw):
        if raw[offset] == 0 and offset % 16:
            aligned = (offset+15)//16*16
            check(not raw[offset:aligned].any(), "non-zero texture padding")
            offset = aligned
        check(offset+2 <= len(raw), "truncated texture header")
        w, h = map(int, raw[offset:offset+2])
        end = offset+2+3*w*h
        check(end <= len(raw) and len(maps) < 4096, "invalid V01 record")
        maps[offset] = describe(offset, w, h, raw[offset+2:end].view("u1"),
                                registry=registry, catalog=catalog)
        offset = end
    check(registry is None or registry.keys() == maps.keys(), "stale map registry")
    return maps, offset


def role(offset, w, emitter):
    if emitter:
        return "panel"
    if offset == -2:
        return "dielectric"
    if offset == -1:
        return "unmapped"
    if w > 1:
        return "water"
    if w < 0:
        return "paired"
    return "cutout" if w > 0 else "opaque"


def bind(maps, offset, kind):
    tile = maps[offset]
    if kind not in tile["uses"]:
        tile["uses"].append(kind)
    if kind == "paired":
        w, h = tile["texels"]
        other = offset+2+3*w*h
        check(other in maps and maps[other]["texels"] == [w, h], "invalid adjacent blend tile")
        if "secondary" not in maps[other]["uses"]:
            maps[other]["uses"].append("secondary")
        tile["secondary"] = other
    return tile


def valid_vertices(v, maps):
    used = np.asarray(sorted(maps), dtype="f")
    for first in range(0, len(v), CHUNK):
        q = v[first:first+CHUNK]
        check(np.isfinite(q).all(), "non-finite vertex")
        off, w, light = q[:, 14], q[:, 15], q[:, 11]
        mapped = off >= 0
        check(np.all(mapped | (off == -1) | (off == -2)) and
              np.isin(np.unique(off[mapped]), used).all(), "unknown or fractional texture address")
        glass = (off == -2) | (mapped & (w > 1.))
        ok = ((w >= 0.) & (w <= 1.)) | (mapped & (w >= -2.) & (w <= -1.))
        # Only mapped water says there how fast it runs, and how deep.
        interface = ((w >= 1.) & (w <= 3.) & (light == 0.) &
                     (mapped | ((q[:, 3] == 0.) & (q[:, 7] == 0.))))
        check(np.where(glass, interface, ok).all(), "invalid transmission or terrain mix")
        check(((light == 0.) | (light == 1.) | (light == 2.)).all() and
              np.all((q[:, (3, 7)] >= 0.) & (q[:, (3, 7)] <= 1.)), "invalid emitter or BRDF weight")
        check(np.all(np.sum(q[:, 4:7]**2, axis=1) > .5), "degenerate normal")
        cap = np.where(glass, 10000., np.where(mapped, np.where(w > 0., 2.5, 2.), 1.))
        check(np.all(q[:, 8:11] >= 0.) and np.all((light > 0.) | (q[:, 8:11].max(axis=1) <= cap)),
              "invalid vertex pigment")


def inspect_group(name, vertices, faces, maps, placements=1):
    check(len(faces) and faces.max() < len(vertices) and placements > 0, "invalid face range "+name)
    materials, kinds = Counter(), set()
    lo = np.full(5, np.inf)
    hi = -lo
    collapsed = degenerate = tiny = outside = skewed = 0
    worst = skew_area = 0.
    peak = None
    examples = {}
    mapped_area = area = stretched = lost = 0.
    for first in range(0, len(faces), CHUNK):
        q = vertices[faces[first:first+CHUNK]]
        off, w, light = q[..., 14], q[..., 15], q[..., 11]
        check(np.all(off == off[:, :1]) and np.all(light == light[:, :1]) and
              np.all((w == w[:, :1]) | ((w < 0) & (w[:, :1] < 0))), "mixed corners on "+name)
        props = q[..., [3, 7, 8, 9, 10]]
        lo = np.minimum(lo, props.min(axis=(0, 1)))
        hi = np.maximum(hi, props.max(axis=(0, 1)))
        # Use float32 differences and determinants for the actual bump guard.
        e = q[:, 1, :3]-q[:, 0, :3]
        f = q[:, 2, :3]-q[:, 0, :3]
        world = .5*np.linalg.norm(np.cross(e.astype(float), f), axis=1)
        area += world.sum()
        flat = world <= 5.e-15
        degenerate += int(flat.sum())
        if flat.any() and "degenerate" not in examples:
            examples["degenerate"] = int(first+flat.argmax())
        uv = q[..., 12:14]
        u, v = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
        det = abs(u[:, 0]*v[:, 1]-v[:, 0]*u[:, 1])
        # Several materials can share one Blender group and one map can
        # use different sampling modes. Bin by offset plus shader branch.
        kind = np.select([light[:, 0] > 0, w[:, 0] > 1., w[:, 0] < 0., w[:, 0] > 0.],
                         [1, 2, 3, 4], default=0)
        keys = off[:, 0].astype(np.int64)*8+kind
        for key in np.unique(keys):
            active = keys == key
            i = active.argmax()
            address = int(off[i, 0])
            mode = role(address, w[i, 0], light[i, 0])
            kinds.add(mode)
            if address < 0:
                continue
            tile = bind(maps, address, mode)
            materials[tile["label"]] += int(active.sum())
            size = world[active]
            mapped_area += size.sum()
            if mode == "cutout":
                outside += int(np.any((uv[active] < 0.) | (uv[active] > 1.), axis=(1, 2)).sum())
            # Pond normals use animated bands of slopes in world coordinates.
            if mode == "water":
                continue
            under = det[active] <= 1.e-12
            collapsed += int(under.sum())
            lost += size[under].sum()
            # Projection can only reduce tangent length. This bound is
            # before instance scaling and interpolation of the normal.
            edge_a, edge_b = e[active], f[active]
            du = v[active, 1:2]*edge_a-u[active, 1:2]*edge_b
            uu = np.einsum('ij,ij->i', du, du)
            short = (uu <= 1.e-20) & ~under
            tiny += int(short.sum())
            # Adjacent UV triangles can have perfect area and severe shear.
            # The trace divided by the area product is r + 1/r where r >= 1
            # is the principal stretch ratio. Rescale rectangular charts.
            dv = u[active, 0:1]*edge_b-v[active, 0:1]*edge_a
            dx, dy = tile["metres"] or tile["texels"]
            trace = uu*(dy/dx)+np.einsum('ij,ij->i', dv, dv)*(dx/dy)
            valid = ~under & (size > 5.e-15)
            ratio_sum = np.divide(trace, 2.*size*det[active], out=np.zeros_like(size), where=valid)
            shear = ratio_sum > STRETCH+1./STRETCH
            skewed += int(shear.sum())
            skew_area += size[shear].sum()
            top = ratio_sum.argmax()
            if ratio_sum[top] > worst:
                worst = float(ratio_sum[top])
                peak = dict(triangle=int(first+np.flatnonzero(active)[top]), material=tile["label"],
                            unit="metres" if tile["metres"] else "texels",
                            ratio=.5*(worst+max(0., worst*worst-4.)**.5))
            for label, mask in (("collapsed", under), ("short_tangent_bound", short), ("high_stretch", shear)):
                if mask.any() and label not in examples:
                    examples[label] = int(first+np.flatnonzero(active)[mask.argmax()])
            if tile["metres"]:
                physical = .5*det[active]*np.prod(tile["metres"])
                stretched += size[(physical > size*10.) | (size > physical*10.)].sum()
    if "unmapped" in kinds:
        kinds.remove("unmapped")
        kinds.add("constant" if np.array_equal(lo, hi) else "vertex")
    return dict(name=name, triangles=len(faces), placements=placements, modes=sorted(kinds),
                materials=dict(materials), roughness=[float(lo[0]), float(hi[0])],
                specular=[float(lo[1]), float(hi[1])], linear_tint=[lo[2:].tolist(), hi[2:].tolist()],
                area_m2=float(area), mapped_m2=float(mapped_area), degenerate=degenerate, collapsed=collapsed,
                collapsed_m2=float(lost), short_tangent_bound=tiny, sheet_uv_outside=outside,
                high_stretch=skewed, high_stretch_m2=float(skew_area), peak_stretch=peak,
                tenfold_area_m2=float(stretched), first_local_triangle=examples)


def tree_groups(directory, species, count, first_scale, maps, offset, record):
    path = directory/(species+".treegen")
    data = path.read_bytes()
    check(data[:4] == b"TGE1", "invalid TreeGen asset")
    if record:
        check(sha256(data).hexdigest() == record["sha256"], "changed TreeGen asset "+species)
    pos = 8+int.from_bytes(data[4:8], "little")
    header = json.loads(data[8:pos])
    require_names = ("bark", "leaf")
    check(len(header["levels"]) == 1 and header["profile"] == "full", "expected full TreeGen")
    materials = header["materials"]
    check(tuple(t["name"] for t in materials) == require_names, "missing TreeGen maps")
    addresses = {}
    for mat in materials:
        layer = mat["maps"][0]
        w, h = layer["width"], layer["height"]
        check(1 <= w <= 1024 and 1 <= h <= 1024 and mat["maps"] == [layer]*3,
              "inconsistent TreeGen maps")
        offset = (offset+15)//16*16
        addresses[mat["name"]] = offset
        pixels = np.frombuffer(data, "u1", w*h*12, pos)
        maps[offset] = describe(offset, w, h, pixels, species+"/"+mat["name"])
        offset += 2+3*w*h
        check(offset <= LIMIT, "oversize combined material data")
        pos += w*h*12

    groups = []
    parts = header["levels"][0]["parts"]
    check(tuple(t["name"] for t in parts) == require_names, "incomplete TreeGen mesh")
    for part in parts:
        n, m, label = part["n"], part["i"], part["name"]
        check(3 <= n <= 750000 and 3 <= m <= 4500000 and m % 3 == 0 and
              pos+n*48+m*4 <= len(data), "bad TreeGen mesh")
        payload = np.frombuffer(data, "<f4", 11*n, pos)
        v = np.zeros((n, 16), dtype="<f4")
        # A rigid change from TreeGen Y-up to world Z-up preserves lengths.
        v[:, :3] = payload[:3*n].reshape(n, 3)*first_scale
        v[:, 4:7] = payload[3*n:6*n].reshape(n, 3)
        v[:, 8:11] = payload[6*n:9*n].reshape(n, 3)
        v[:, 12:14] = payload[9*n:].reshape(n, 2)
        v[:, 14] = addresses[label]
        v[:, 3] = 1.
        v[:, 7] = .036 if label == "leaf" else .021
        v[:, 15] = .26 if label == "leaf" else 0.
        valid_vertices(v, maps)
        faces = np.frombuffer(data, "<u4", m, pos+48*n).reshape(-1, 3)
        groups.append(inspect_group("TreeGen | "+species+" | "+label, v, faces, maps, count))
        pos += 48*n+m*4
    check(pos == len(data), "trailing TreeGen payload")
    return groups, offset


def load_trees(path, site, maps, words, extra):
    stems = list(site.get("plants", ()))
    if extra:
        if __package__:
            from .studio.forest_views import planting_rows
        else:
            from studio.forest_views import planting_rows
        rows = planting_rows(extra)
        check({p["species"] for p in rows} <= {p["species"] for p in stems},
              "unknown TreeGen sidecar species")
        stems.extend(rows)
    check(len(stems) <= 131072, "excessive plantings")
    counts = Counter(p["species"] for p in stems)
    directory = path.parent/"trees"
    info = directory/"species.json"
    records = {p["id"]: p for p in read(info)["plants"]} if counts and info.is_file() else {}
    first, groups = {}, []
    for p in stems:
        first.setdefault(p["species"], p["scale"])
    for name, n in counts.items():
        check(re.fullmatch(r"[a-zA-Z0-9-]{1,64}", name), "unsafe species name")
        rows, words = tree_groups(directory, name, n, first[name], maps, words, records.get(name))
        groups.extend(rows)
    return groups, words, dict(counts)


def classify(tile):
    uses, channels = tile["uses"], tile["channels"]
    if "water" in uses:
        check(uses == ["water"], "water and coating share one record")
        tile["planes"] = ["slope_1", "slope_2", "slope_3"]
        return
    tile["planes"] = ["albedo_srgb_alpha", "normal_xyz", "orm"]
    tile["varies"] = dict(albedo=any(channels[0][i]["levels"] > 1 for i in "rgb"),
                          normal=any(channels[1][i]["levels"] > 1 for i in "rg"),
                          roughness=channels[2]["g"]["levels"] > 1)
    if "cutout" in uses:
        mask = channels[0]["a"]
        tile["crosses_alpha_cutoff"] = mask["lo"] < .43*255 <= mask["hi"]


def totals(groups):
    rows = {}
    for group in groups:
        key = "+".join(group["modes"])
        item = rows.setdefault(key, Counter())
        item["groups"] += 1
        item["source_triangles"] += group["triangles"]
        item["placed_triangles"] += group["triangles"]*group["placements"]
        for field in ("collapsed", "degenerate", "short_tangent_bound", "sheet_uv_outside", "high_stretch"):
            item[field] += group[field]
    return rows


def audit(path, catalog, base_only=False):
    data = read(path)
    reg = path.with_suffix(".surfaces.json")
    inventory = read(reg) if reg.is_file() else None
    registry = None
    if inventory:
        registry = {v["address"]: (k, v) for k, v in inventory["maps"].items()}
        check(len(registry) == len(inventory["maps"]), "repeated map address")
    maps, words = atlas(path.with_suffix(".maps"), registry, catalog) if data.get("maps") else ({}, 0)
    n, m = data["vertices"], data["triangles"]
    mesh = path.with_suffix(".bin")
    check(n >= 3 and m >= 1 and mesh.stat().st_size == 64*n+12*m, "bad native mesh size")
    vertices = np.memmap(mesh, "<f4", "r", shape=(n, 16))
    indices = np.memmap(mesh, "<u4", "r", offset=64*n, shape=(m, 3))
    valid_vertices(vertices, maps)
    site = data.get("site", {})
    patches = site.get("patches", {})
    groups, start = [], 0
    for part in data["parts"]:
        name = part["name"]
        end = start+part["triangles"]
        check(start < end <= m, "bad mesh span "+name)
        count = len(patches[name]) if name in patches else 1
        group = inspect_group(name, vertices, indices[start:end], maps, count)
        if inventory and group["modes"] != ["panel"]:
            expected = inventory["parts"][name]
            check(expected["triangles"] == group["triangles"] and
                  expected["materials"] == group["materials"], "registered assignments changed on "+name)
        groups.append(group)
        start = end
    check(start == m and set(patches) <= {g["name"] for g in groups}, "missing native parts")
    if inventory:
        check(set(inventory["parts"]) == {g["name"] for g in groups if g["modes"] != ["panel"]},
              "stale part list")
    extra = path.with_suffix(".plants.json")
    if base_only or not extra.is_file():
        extra = None
    tree, combined, counts = load_trees(path, site, maps, words, extra)
    for tile in maps.values():
        classify(tile)
    checklist = dict(
        unused=[v["label"] for v in maps.values() if not v["uses"]],
        constant_channels={v["label"]: [key for key, q in v["varies"].items() if not q]
                           for v in maps.values() if "varies" in v and not all(v["varies"].values())},
        untextured=[g["name"] for g in groups if set(g["modes"]) & {"constant", "vertex"}],
        uv_failures=[g["name"] for g in groups+tree if g["collapsed"] or g["sheet_uv_outside"]],
        degenerate_faces=[g["name"] for g in groups+tree if g["degenerate"]],
        short_tangents=[g["name"] for g in groups+tree if g["short_tangent_bound"]],
        most_high_stretch=sorted([(round(g["high_stretch_m2"], 6), g["name"]) for g in groups+tree
                                  if g["high_stretch"]], reverse=True)[:10],
        most_scale_difference=sorted([(round(g["tenfold_area_m2"], 6), g["name"]) for g in groups
                                      if g["tenfold_area_m2"] > 0.], reverse=True)[:10])
    return dict(scene=str(path), plantings=str(extra) if extra else None,
                source_words=words, combined_words=combined, plant_counts=counts,
                template_groups=len(patches), template_placements=sum(map(len, patches.values())),
                packed=totals(groups), trees=totals(tree), issues=checklist,
                groups=groups+tree, records=list(maps.values()))


def run(paths, output, base_only=False):
    catalog = {}
    for path in paths:
        reg = path.with_suffix(".surfaces.json")
        if reg.is_file():
            for label, row in read(reg)["maps"].items():
                catalog[(*row["texels"], row["sha256"])] = label, row
    results = []
    for path in paths:
        report = audit(path, catalog, base_only)
        results.append(report)
        print(path, len(report["records"]), "records including TreeGen")
        for key in ("packed", "trees"):
            for mode, t in report[key].items():
                print(key, mode, t["groups"], "groups,", t["source_triangles"], "triangles,",
                      t["placed_triangles"], "placed,", t["collapsed"], "collapsed UVs,",
                      t["degenerate"], "degenerate,", t["short_tangent_bound"], "short tangents,",
                      t["high_stretch"], "high stretch")
        for key, value in report["issues"].items():
            if value:
                print(key, len(value), str(value)[:320])
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        result = dict(inputs=results, stretch_threshold=STRETCH,
                      interpretation="Albedo RGB is linearized. Alpha cuts positive sheet weights at 0.43. "
                                     "Normal XYZ is decoded to [-1,1]. ORM green scales vertex roughness. "
                                     "On mapped opaque surfaces, ORM blue sets bare metal coverage and alpha "
                                     "is the reflected share of diffuse scattering. Red is reserved. "
                                     "Ground normal alpha encodes relief for the soil and turf transition. "
                                     "Vertex n.w controls the dielectric glossy weight. "
                                     "Water uses three slope bands. Area and chart scale are rest-pose diagnostics. "
                                     "Principal stretch uses registered metres or falls back to texels.")
        output.write_text(json.dumps(result, allow_nan=False, indent=2)+"\n", encoding="utf8")


def self_test():
    def rejected(action):
        try:
            action()
        except ValueError:
            return
        raise AssertionError("malformed material accepted")

    # Two adjacent matching tiles followed by one aligned, unrelated tile.
    def record(w):
        raw = np.full((3, w, 4), 255, dtype="u1")
        raw[0, 0] = [20, 40, 10, 0]
        raw[1, 0] = [128, 128, 255, 255]
        raw[2, 0, 1] = 76
        return np.asarray([w, 1], dtype="<u4").tobytes()+raw.tobytes()

    with TemporaryDirectory() as folder:
        path = Path(folder)/"synthetic.maps"
        payload = record(3)*2
        valid = payload+bytes(40)+record(1)
        path.write_bytes(valid)
        maps, words = atlas(path)
        check(list(maps) == [0, 11, 32] and words == 37, "map indexing")
        check(bind(maps, 0, "paired")["secondary"] == 11, "ground pair")
        rejected(lambda: bind(maps, 11, "paired"))
        rejected(lambda: atlas(path, {}))
        for bad in (valid[:-4], payload+bytes(4)+b"X"+bytes(35)+record(1), bytes(20)):
            path.write_bytes(bad)
            rejected(lambda: atlas(path))
    v = np.zeros((3, 16), dtype="f")
    v[:, [3, 6, 7, 8, 9, 10]] = [.4, 1., .12, .3, .2, .1]
    v[1, [0, 12]], v[2, [1, 13]] = 1., 1.
    tri = np.array([[0, 1, 2]], dtype="u4")

    def sample(off, weight=0., light=0.):
        v[:, 14], v[:, 15], v[:, 11] = off, weight, light
        valid_vertices(v, maps)
        return inspect_group("test", v, tri, maps)

    check(sample(0)["modes"] == ["opaque"], "address zero")
    check(sample(0, [-1., -1.5, -2.])["modes"] == ["paired"], "paired interpolation")
    check(sample(11, .26)["modes"] == ["cutout"], "sheet")
    classify(maps[11])
    check(maps[11]["crosses_alpha_cutoff"] and all(maps[11]["varies"].values()), "channel variation")
    check(sample(-1)["modes"] == ["constant"], "plain material")
    v[0, 3] = .6
    check(sample(-1)["modes"] == ["vertex"] and sample(-1, 0., 1.)["modes"] == ["panel"], "vertex and light")
    rejected(lambda: sample(3.5))
    rejected(lambda: sample([0, 11, 11]))
    rejected(lambda: sample(0, [0., .5, .5]))
    # Equal chart areas. The second layout is nearly parallel along U.
    maps[0]["metres"] = [1., 1.]
    check(sample(0)["peak_stretch"]["ratio"] == 1., "square chart")
    v[2, 12] = 12.
    skew = sample(0)
    check(skew["high_stretch"] == 1 and skew["high_stretch_m2"] == .5
          and skew["tenfold_area_m2"] == 0. and skew["peak_stretch"]["ratio"] > 145., "chart shear")
    v[2, 12] = 0.
    v[1, 12] = 1./64.
    maps[0]["metres"] = [64., 1.]
    check(sample(0)["peak_stretch"]["ratio"] == 1., "rectangular chart")
    v[2, 13] = 0.
    check(sample(0)["collapsed"] == 1, "collapsed chart")
    v[:, [3, 7]] = 0.
    check(sample(-2, 1.5)["modes"] == ["dielectric"] and
          sample(32, 1.333)["modes"] == ["water"], "interface")
    v[:, 7] = [0., .75, 1.]
    sample(32, 1.333)
    rejected(lambda: sample(-2, 1.5))
    v[:, 7] = 1.01
    rejected(lambda: sample(32, 1.333))
    v[:, 7] = 0.
    classify(maps[32])
    check("varies" not in maps[32], "slope bands are independent of ORM")
    v[2, 1] = 0.
    check(sample(0)["degenerate"] == 1, "zero-area triangle")
    print("Material audit fixture checks passed")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scenes", type=Path, nargs="*", default=list(DEFAULTS))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--base-only", action="store_true", help="omit optional *.plants.json")
    parser.add_argument("--self-test", action="store_true", help="run synthetic fixture checks only")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        run(args.scenes, args.output, args.base_only)
