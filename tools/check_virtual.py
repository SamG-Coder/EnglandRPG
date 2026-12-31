"""Paired off-axis walks through the Phase 2B optical controls."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from check_motion import Film, matched, neighborhood
from check_room import ROOT, Y, check, l2, opaque_response

FIXTURES = ROOT/"fixtures"/"optics"
JUMP, CUT = 96, 112
BRIGHT = .78
CENTER = np.array([0., 0., .345])
RADIUS = .345


def route(name):
    """Linear interpolation between authored poses. Only frame 112 is a cut."""
    if name == "stack":
        frames = [0, 7, 31, 55, 67, 87, 95, 96, 103, 111, 112, 127]
        travel = [0., 0., .92, -.92, -.92, .4, .4, -.7, -.7, .92, 0., 0.]
        turn = [0., 0., 0., 0., -.11, .05, .05, 0., 0., .02, 0., 0.]
        return [dict(eye=[float(np.interp(i, frames, travel)), -2., 0.],
                     aim=[float(np.interp(i, frames, turn)), .2, 0.],
                     time=dict(camera=0., light=0., rigid=0., wind=0.), cut=i == CUT)
                for i in range(128)]
    if name == "mirror":
        # frame, eye x, eye y, aim x, flag phase
        keys = [
            (0, 0., -2., 0., .5),
            (7, 0., -2., 0., .5),
            (31, -.24, -1.85, -.115, .10),
            (55, .245, -2.12, .122, .79),
            (67, .245, -2.12, -.05, .79),
            (87, -.205, -1.93, .085, .30),
            (95, -.205, -1.93, .085, .30),
            (96, -.205, -1.93, .085, .86),
            (103, -.205, -1.93, .085, .86),
            (111, .12, -2.04, .055, .20),
            (112, -.105, -1.96, -.08, .56),
            (127, -.105, -1.96, -.08, .56),
        ]
    else:
        # frame, eye x, eye y, aim x, eye height
        keys = [
            (0, 0., -1.92, 0., .606),
            (7, 0., -1.92, 0., .606),
            (31, -.45, -1.92, 0., .606),
            (55, .45, -1.92, 0., .606),
            (67, .45, -1.92, -.082, .606),
            (87, -.27, -1.94, .044, .56),
            (95, -.27, -1.94, .044, .56),
            (96, .28, -1.94, .044, .56),
            (103, .28, -1.94, .044, .56),
            (111, -.24, -1.88, -.035, .645),
            (112, .33, -2.05, .02, .608),
            (127, .33, -2.05, .02, .608),
        ]
    frames = []
    t, *cols = np.array(keys).T
    for i in range(128):
        x, y, u, k = [float(np.interp(i, t, c)) for c in cols]
        glass = name == "glass"
        frames.append(dict(eye=[x, y, k if glass else 0.], aim=[u, 0., .34 if glass else 0.],
                           time=dict(camera=0., light=0., rigid=0. if glass else k, wind=0.),
                           cut=i == CUT))
    return frames


def unit(x):
    return x/np.linalg.norm(x, axis=-1, keepdims=True)


def lens(step, fov):
    eye = np.array(step["eye"])
    forward = unit(np.array(step["aim"])-eye)
    right = unit(np.cross(forward, [0., 0., 1.]))
    up = np.cross(right, forward)
    scale = np.tan(np.radians(fov/2))
    return np.array([eye, forward, right*scale, up*scale])


def project(points, axes, size):
    eye, forward, right, up = axes
    d = points-eye
    return size*.5*(1+(d @ np.stack([right, -up], axis=1))/((d @ forward)[..., None]*(right @ right)))


def mirror_geometry(step, scene, vertices, size):
    """Check the actual shifted payload against the moving left clipping plane."""
    axes = lens(step, scene['fov'])
    eye, forward, right, _ = axes
    phase = step['time']['rigid']
    flag = vertices["Moving flag"]+[0., -1.36*phase, 0.]
    objects = np.vstack((flag, vertices["Emitter"]))
    left = -unit(right)-forward*np.linalg.norm(right)
    gap = float(np.min((objects-eye) @ unit(left)))
    check(gap > 0., "emitter or flag enters the primary frustum")
    # Reflect the flag across x+y=0. Both sides of its central waist
    # project as lines at fixed abscissae under horizontal panning.
    virtual = np.column_stack((-flag[:, 1], -flag[:, 0], flag[:, 2]))
    edges = project(virtual, axes, size)[:, 0]
    x0, x1 = float(edges.min()), float(edges.max())
    # Test the entire virtual silhouette against the finite panel.
    d = virtual-eye
    distance = -(eye[0]+eye[1])/(d[:, 0]+d[:, 1])
    plane = eye+distance[:, None]*d
    panel = vertices["Polished panel"][:, ::2]
    check(distance.min() > 0. and distance.max() < 1., "invalid mirror crossing")
    margin = float(min((plane[:, ::2]-panel.min(0)).min(), (panel.max(0)-plane[:, ::2]).min()))
    check(margin > 0., "cropped virtual flag")
    return dict(gap_m=gap, margin_m=margin, x=(x0+x1)/2, width=x1-x0)


def parts(name):
    path = FIXTURES/(name+'.json')
    scene = json.loads(path.read_text(encoding="utf8"))
    buf = path.with_suffix('.bin').read_bytes()
    points = np.frombuffer(buf, '<f4', count=16*scene['vertices']).reshape(-1, 16)
    triangles = np.frombuffer(buf, '<u4', offset=points.nbytes).reshape(-1, 3)
    first = 0
    data = {}
    for group in scene['parts']:
        end = first+group['triangles']
        data[group['name']] = points[np.unique(triangles[first:end]), :3].astype(float)
        first = end
    if name == 'mirror':
        panel = data['Polished panel']
        check(np.allclose(panel[:, 0]+panel[:, 1], 0.), "changed panel")
        move = next(p['motion'] for p in scene['parts'] if p['name'] == 'Moving flag')
        check(move['translation'] == [0., -1.36, 0.] and move['degrees'] == 0., 'changed motion')
    elif name == 'glass':
        sphere = data["Clear sphere"]
        check(np.allclose(np.linalg.norm(sphere-CENTER, axis=1), RADIUS, atol=.0001)
              and np.isclose(points[0, 15], 1.5), "changed sphere geometry or IOR")
    return scene, data


def runs(name, folder, args, steps=None):
    if steps is None:
        steps = route(name)
    scene, mesh = parts(name)
    if name == 'mirror':
        for s in steps:
            mirror_geometry(s, scene, mesh, args.width)
    folder.mkdir(exist_ok=True, parents=True)
    path = folder/"route.json"
    points = json.dumps(steps, indent=2)+"\n"
    if path.exists():
        check(path.read_text(encoding="utf8") == points, "route changed, use a new directory")
    else:
        path.write_text(points, encoding="utf8")
    common = [args.exe.resolve(), FIXTURES/(name+".json"), "--route", path, "--validate",
              "--depth", "12", "--width", str(args.width), "--height", str(args.width)]
    if args.make_reference:
        subprocess.run([*common, "--sequence", folder/args.reference, "--record", "reference",
                        "--samples", str(args.samples), "--batch", "8", "--seed", str(args.ref_seed)],
                       check=True)
    subprocess.run([*common, "--sequence", folder/args.analysis, "--temporal", "--samples", "1",
                    "--record", "analysis", "--seed", str(args.seed), *args.extra], check=True)


def rays(axes, size):
    y, x = (np.indices((size, size))+.5)*2/size-1
    return unit(axes[1]+x[..., None]*axes[2]-y[..., None]*axes[3])


def dot(a, b):
    return (a*b).sum(axis=-1)


def bend(direction, normal, eta):
    ci = -dot(direction, normal)
    ct = np.sqrt(np.maximum(0., 1.-eta**2*(1.-ci*ci)))
    return direction*eta+normal*(eta*ci-ct)[..., None]


def emitter(scene, origin, direction):
    center, u, v, _ = np.asarray(scene['light'])
    normal = np.cross(u, v)
    d = dot(direction, normal)
    t = dot(center-origin, normal)/np.minimum(d, -1.e-8)
    p = origin+direction*t[..., None]-center
    return ((d < 0.) & (t > 0.) & (abs(dot(p, u)) < u@u) & (abs(dot(p, v)) < v@v))


def reflected(d, n):
    return d-2.*dot(d, n)[..., None]*n


def refracted(axes, size, scene):
    """Trace central rays through a mathematical sphere into the painted ruler."""
    eye = axes[0]-CENTER
    ray = rays(axes, size)
    b = dot(ray, eye)
    d = b*b+RADIUS**2-eye@eye
    enter = eye+ray*(-b-np.sqrt(np.maximum(0., d)))[..., None]
    inside = bend(ray, unit(enter), 1/1.5)
    leave = enter-inside*(2*dot(enter, inside))[..., None]
    outside = bend(inside, -unit(leave), 1.5)
    t = (.77-leave[..., 1])/np.maximum(1e-8, outside[..., 1])
    board = leave+CENTER+t[..., None]*outside
    # Avoid the grazing limbus, side card, floor and the three registration
    # lines. They change what surface is observed before the vertical ruler.
    good = ((d > RADIUS**2*.1) & (outside[..., 1] > 0.) & (abs(board[..., 0]) < 1.1)
            & (board[..., 2] > .035) & (board[..., 2] < 1.7)
            & (abs(board[..., 2]-.232) > .022) & (abs(board[..., 2]-.517) > .009))
    first = emitter(scene, enter+CENTER, reflected(ray, unit(enter))) & (d > 0.)
    bounce = reflected(inside, unit(leave))
    second = leave-bounce*(2.*dot(leave, bounce))[..., None]
    last = bend(bounce, -unit(second), 1.5)
    internal = emitter(scene, second+CENTER, last) & (d > 0.)
    return d, board[..., 0], board[..., 2], good, first, internal


def flag_crossing(image, ideal):
    """The two .39 luminance crossings across the central band of the flag."""
    width = image.shape[1]
    dy = round(width*14/384)
    y = image[width//2-dy:width//2+dy].mean(axis=0)-BRIGHT*.5
    dark = y < 0.
    x = np.flatnonzero(np.diff(dark))
    pairs = []
    for a, b in zip(x, x[1:]):
        if not dark[a] and a+.5 < ideal['x'] < b+1.5:
            pairs.append((a, b))
    if not pairs:
        return None
    a, b = pairs[0]
    x0, x1 = [j+.5+y[j]/(y[j]-y[j+1]) for j in (a, b)]
    return float(.5*(x0+x1)), float(x1-x0)


def stack_theory(axes, size):
    """Incoherent returns of an air/glass/water/glass/air pencil."""
    from check_optics import fresnel
    region = np.s_[size*3//8:size*5//8, size*3//8:size*5//8]
    incident = rays(axes, size)[region]
    sine = np.sqrt(1.-incident[..., 1]**2)
    g = fresnel(sine, 1., 1.5)
    w = fresnel(sine/1.5, 1.5, 4/3)
    expected = 1./(1.+2*g/(1.-g)+2*w/(1.-w))
    return region, expected


def sample_x(image, y, x):
    """Sample projected film coordinates along one scanline per row."""
    j = x-.5
    i = np.floor(j).astype(int)
    check(i.min() >= 0 and i.max()+1 < image.shape[1], "projected profile clipped")
    return image[y, i]+(j-i)*(image[y, i+1]-image[y, i])


def stripe_profiles(current, ref, x, valid):
    """Subpixel profiles across two refracted dark-to-linen boundaries."""
    size = len(ref)
    y = np.arange(size)
    rows = (y >= size*.30) & (y < size*.73)
    offsets = np.arange(-4., 4.1, .25)
    stats = []
    for edge in (-.309, .294):
        crossed = (x[:, :-1] > edge) & (x[:, 1:] <= edge) & valid[:, :-1] & valid[:, 1:]
        rr, cc = np.where(crossed & rows[:, None])
        if len(rr) == 0:
            continue
        mid = cc+.5+(edge-x[rr, cc])/(x[rr, cc+1]-x[rr, cc])
        points = mid[:, None]+offsets
        r = sample_x(ref, rr[:, None], points)
        # Select rows with an unobscured transition in the reference alone.
        dark = r[:, 8:12].mean(axis=1)
        light = r[:, 21:25].mean(axis=1)
        ok = (dark < .065) & (light > .15) & (r[:, 17:20].mean(axis=1) > dark+.07)
        if ok.sum() < 6:
            continue
        profile = r[ok].mean(axis=0)
        value = sample_x(current, rr[ok, None], points[ok]).mean(axis=0)
        cutoff = (dark[ok]+light[ok]).mean()/2

        def crossing(a):
            j = np.flatnonzero((a[:-1] < cutoff) & (a[1:] >= cutoff))
            if len(j) == 0:
                return None
            k = j[np.argmin(abs(offsets[j]+.125))]
            return float(offsets[k]+.25*(cutoff-a[k])/(a[k+1]-a[k]))

        observed, target = crossing(value), crossing(profile)
        check(target is not None, "missing reference ruler boundary")
        contrast = value[21:25].mean()-value[8:12].mean()
        stats.append(dict(ruler_x=edge, rows=int(ok.sum()), center_x=float(mid[ok].mean()),
                          reference_offset=target,
                          error_px=None if observed is None else observed-target,
                          contrast=float(contrast/(light[ok]-dark[ok]).mean())))
    return stats


def verify(a, b, name, scene, steps=None):
    matched(a, b)
    opaque_response(a.report, b.report)
    check(a.w == a.h and a.w >= 96 and a.report["depth"] == 12, "unexpected lens or path cap")
    check(b.report['samples'] >= 256 and a.report['display'] in (0, 2), "incompatible replay")
    check(a.report["seed"]+len(a.frames) <= b.report["seed"] or
          b.report["seed"]+b.report["samples"] <= a.report["seed"], "shared sample range")
    for film in (a, b):
        m = film.report
        check(m["validation"] and Path(m["scene"]).resolve() == (FIXTURES/(name+'.json')).resolve()
              and not m.get("elder") and m["warmup"] == 0
              and m['power'] == 1 and not m['filter'] and m['exposure'] == 0
              and m['as']['triangles'] == scene['triangles'] and m['as']['vertices'] == scene['vertices']
              and m['parts'] == [p['name'] for p in scene['parts']], "changed test fixture")
    if steps is None:
        steps = route(name)
    check(len(a.frames) == len(steps), "changed route length")
    for i, (expected, frame) in enumerate(zip(steps, a.frames)):
        q = frame['step']
        check(q['cut'] == expected['cut']
              and all(np.isclose(q['time'][k], v) for k, v in expected['time'].items())
              and np.allclose(np.array(frame['axes'])[:, :3], lens(expected, scene['fov']), atol=1.e-6)
              and np.allclose(np.array(frame['light'])[:, :3], scene['light']),
              f"unexpected pose at {i}")


def relative(y, z, mask):
    return float(y[mask].mean()/z[mask].mean()-1.) if mask.any() else None


def sphere_regions(d, x, z, first, internal):
    """Partition the ideal sphere once. The outer incidence bands take priority."""
    cos2 = d/RADIUS**2
    bands = np.digitize(x, [-1.7, -.835, -.747, -.386, -.309, -.172,
                            .135, .222, .294, .618, .677, 1.7])
    bands[(z < 0.) | (z > 1.8)] = 99
    bands[abs(z-.224) < .010] = 100
    bands[abs(z-.239) < .0045] = 101
    bands[abs(z-.517) < .0045] = 102
    rim = (cos2 > 0.) & (cos2 < .10)
    grazing = (cos2 >= .10) & (cos2 < .20)
    core = cos2 >= .20
    edges = core & (~neighborhood(first) | ~neighborhood(internal))
    glints = core & ~edges & (first | internal)
    ruler = core & ~edges & ~glints & ~neighborhood(bands)
    return dict(rim=rim, grazing=grazing, glint_edges=edges, glints=glints, ruler_edges=ruler,
                other=core & ~edges & ~glints & ~ruler)


def describe(rows, field, absolute=False):
    a = np.array([r[field] for r in rows if r.get(field) is not None])
    if not len(a):
        return None
    if absolute:
        a = abs(a)
    return dict(n=len(a), mean=float(a.mean()), median=float(np.median(a)),
                min=float(a.min()), p95=float(np.quantile(a, .95)), max=float(a.max()))


def plateau(name, scene, mesh, step, axes, image, ref, tag, row):
    """Return the region being measured and guaranteed primary coverage."""
    size = len(image)
    if name == "mirror":
        ideal = mirror_geometry(step, scene, mesh, size)
        check(not np.any(tag > 2), "direct flag or emitter hit")
        r = rays(axes, size)
        hit = axes[0]-(axes[0, 0]+axes[0, 1])/(r[..., :2].sum(axis=2)[..., None])*r
        panel = (hit[..., 0] > -.875) & (hit[..., 0] < .465) & (abs(hit[..., 2]) < .505)
        observed, truth = flag_crossing(image, ideal), flag_crossing(ref, ideal)
        check(truth and abs(truth[0]-ideal['x']) < .5 and abs(truth[1]-ideal['width']) < .5,
              "reference mirror projection error")
        row.update(gap_m=ideal['gap_m'], margin_m=ideal['margin_m'], expected_x=ideal['x'],
                   reference_x=truth[0], reference_width=truth[1],
                   reference_deviation=truth[0]-ideal['x'],
                   error_px=observed[0]-truth[0] if observed else None,
                   width_error_px=observed[1]-truth[1] if observed else None)
        return panel, [], {}
    if name == "glass":
        d, x, z, good, front, back = refracted(axes, size, scene)
        ruler = good & ~(front | back)
        row.update(front_pixels=int(front.sum()), internal_pixels=int(back.sum()),
                   front_bias=relative(image, ref, front), internal_bias=relative(image, ref, back),
                   ruler_bias=relative(image, ref, ruler),
                   ruler_abs=float(abs(image-ref)[ruler].sum()/ref[ruler].sum()))
        return d > 0., stripe_profiles(image, ref, x, ruler), sphere_regions(d, x, z, front, back)
    mask = np.zeros_like(image, dtype=bool)
    crop, expected = stack_theory(axes, size)
    mask[crop] = True
    row.update(theory=float(expected.mean()), theory_bias=float(image[crop].mean()/expected.mean()-1),
               ref_theory_bias=float(ref[crop].mean()/expected.mean()-1))
    return mask, [], {}


def timeline(name, folder, args):
    scene, mesh = parts(name)
    a = Film(folder/args.analysis, 'Analysis')
    b = Film(folder/args.reference, 'Reference')
    verify(a, b, name, scene)
    rows, profiles = [], []
    sources, jump_sources = {}, {}
    raw_hash, ref_hash, guide_hash = sha256(), sha256(), sha256()
    low, high = (.10, .70) if name == 'mirror' else (.07, .15)
    for i, step in enumerate(route(name)):
        live, truth = a.load(i), b.load(i)[0]
        raw_hash.update(live[0])
        ref_hash.update(truth)
        guide_hash.update(live[2:4])
        raw, image, ref = live[0, ..., :3], live[1, ..., :3], truth[..., :3]
        tag = live[2, ..., 2].view('<u4') & 65535
        y, z = image @ Y, ref @ Y
        delta = y-z
        row = dict(frame=i, cut=step['cut'], max_age=float(live[1, ..., 3].max()),
                   raw_l2=l2(raw, ref), frame_l2=l2(image, ref))
        axes = lens(step, scene["fov"])
        mask, edges, regions = plateau(name, scene, mesh, step, axes, y, z, tag, row)
        profiles.extend(dict(frame=i, **edge) for edge in edges)
        # A common grid offset, the polygonal sphere and finite pixels can
        # disagree at the contour. Keep these in the radiance comparison.
        core = mask & neighborhood(mask)
        inside = core & neighborhood(core)
        floor = np.maximum(truth[..., 3]-z*z, 0.)/(b.report["samples"]-1)
        row.update(missing_primary=int(np.count_nonzero(inside & (tag != 1))),
                   dark_outliers=int(np.count_nonzero(mask & (z > high) & (y < .01))),
                   pixels=int(mask.sum()), raw_region_l2=l2(raw, ref, mask),
                   region_l2=l2(image, ref, mask), y_bias=relative(y, z, mask),
                   y_abs=float(abs(delta)[mask].sum()/z[mask].sum()),
                   y_l2=l2(y, z, mask), reference_y_floor=float(np.sqrt(floor[mask].sum()/(z[mask]**2).sum())))
        residual = np.zeros_like(y)
        if i and not step["cut"]:
            linked = core & old_core
            residual[linked] = (delta-old_delta)[linked]**2
            row["residual_rms"] = float(np.sqrt(residual.sum()/(z[linked]**2).sum()))
        if name != "stack":
            if i == JUMP:
                rise = mask & old_mask & (old_ref < low) & (z > high)
                fall = mask & old_mask & (old_ref > high) & (z < low)
                check(min(rise.sum(), fall.sum()) > a.w**2*.002, "insufficient jump contrast")
                before = old_ref
            if JUMP <= i < JUMP+8:
                row.update(new_light_bias=relative(y, z, rise),
                           new_light_abs=float(abs(delta)[rise].sum()/z[rise].sum()),
                           new_dark_excess=float(delta[fall].sum()/before[fall].sum()))
        for region, selected in regions.items():
            r = sources.setdefault(region, dict(pixels=0, rgb_squared=0., residual_squared=0.))
            r["pixels"] += int(selected.sum())
            r["rgb_squared"] += float(((image[selected]-ref[selected])**2).sum(dtype=float))
            r["residual_squared"] += float(residual[selected].sum())
            if i == JUMP+4:
                subset = selected & rise
                jump_sources[region] = dict(pixels=int(subset.sum()), y_abs=float(abs(delta)[subset].sum()))
        old_mask, old_core, old_delta, old_ref = mask, core, delta, z
        rows.append(row)
    desc = {k: describe(rows, k) for k in ("raw_l2", "frame_l2", "region_l2", "raw_region_l2",
            "y_bias", "y_abs", "y_l2", "reference_y_floor", "residual_rms")}
    result = dict(case=name, width=a.w, frames=len(a.frames), depth=a.report['depth'],
                  device=a.report['device'], driver_raw=a.report['driver_raw'],
                  samples=a.report['samples'], reference_samples=b.report['samples'],
                  seed=a.report['seed'], reference_seed=b.report['seed'],
                  raw_sha256=raw_hash.hexdigest(), reference_sha256=ref_hash.hexdigest(),
                  guide_sha256=guide_hash.hexdigest(),
                  fixture_sha256=sha256((FIXTURES/(name+'.bin')).read_bytes()).hexdigest(),
                  settings={k: a.report.get(k) for k in ("primary_nee", "bounce_nee", "coverage", "display")},
                  missing_primary=sum(r["missing_primary"] for r in rows),
                  dark_outliers=sum(r["dark_outliers"] for r in rows),
                  cut_max_age=rows[CUT]["max_age"], metrics=desc)
    if name != 'stack':
        result.update(jump=dict(frame=JUMP, dark=int(fall.sum()), bright=int(rise.sum()),
                               recovery=[{k: r[k] for k in ('frame', 'new_light_bias', 'new_light_abs',
                                                              'new_dark_excess')}
                                         for r in rows[JUMP:JUMP+8]]))
    if name == "mirror":
        result.update(minimum_gap_m=min(r['gap_m'] for r in rows),
                      minimum_margin_m=min(r['margin_m'] for r in rows),
                      missing_flag=sum(r['error_px'] is None for r in rows))
        for key in ("error_px", "width_error_px", "reference_deviation"):
            desc["abs_"+key] = describe(rows, key, True)
    elif name == "glass":
        check(profiles, "no usable reference stripe profiles")
        result.update(profiles=len(profiles), sums_by_region=sources, jump_four_sums=jump_sources,
                      missing_crossings=sum(r['error_px'] is None for r in profiles))
        for key in ("front_bias", "internal_bias", "ruler_bias", "ruler_abs"):
            desc[key] = describe(rows, key)
        desc["contrast"] = describe(profiles, 'contrast')
        desc["abs_error_px"] = describe(profiles, 'error_px', True)
        desc["abs_reference_offset"] = describe(profiles, 'reference_offset', True)
    else:
        for key in ("theory_bias", "ref_theory_bias"):
            desc["abs_"+key] = describe(rows, key, True)
    if "opaque_response" in a.report:
        result["opaque_response"] = a.report["opaque_response"]
    return result, rows, profiles


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        fields = dict.fromkeys(k for row in rows for k in row)
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", choices=("mirror", "glass", "stack", "all"))
    p.add_argument("--out", type=Path, default=ROOT/"out"/"virtual")
    p.add_argument("--exe", type=Path, help="record fresh analysis films before grading")
    p.add_argument("--analysis", required=True, help="analysis directory name under each case")
    p.add_argument("--reference", default="ref", help="reference directory name under each case")
    p.add_argument("--make-reference", action="store_true", help="render fresh matched references")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--ref-seed", type=int, default=47001)
    p.add_argument("--extra", nargs=argparse.REMAINDER, default=[], help="analysis options, must come last")
    args = p.parse_args()
    if args.make_reference and not args.exe:
        p.error("supply --exe when recording references")
    for key in (args.analysis, args.reference):
        if Path(key).name != key or key in ("", ".."):
            p.error("use single directory names for capture labels")
    for name in (("mirror", "glass", "stack") if args.case == "all" else [args.case]):
        folder = args.out/name
        args.width = 128 if name == "stack" else 192
        args.samples = 1024 if name == "glass" else 512
        if args.exe:
            runs(name, folder, args)
        result, rows, profiles = timeline(name, folder, args)
        dest = folder/args.analysis
        write_table(dest/"walk.csv", rows)
        if profiles:
            write_table(dest/"stripes.csv", profiles)
        (dest/"walk.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf8")
        print(f"{name} median RGB L2 {result['metrics']['region_l2']['median']:.2%}, "
              f"missing primary hits {result['missing_primary']}, cut history {result['cut_max_age']:.0f}")
        if "jump" in result:
            held = result['jump']['recovery'][4]
            print(f"  newly bright at +4 absolute {held['new_light_abs']:.2%}, "
                  f"bias {held['new_light_bias']:+.2%}, dark outliers {result['dark_outliers']}")
        if "profiles" in result:
            print(f"  {result['missing_crossings']} missing of {result['profiles']} stripes, "
                  f"median contrast {result['metrics']['contrast']['median']:.2%}")


if __name__ == "__main__":
    main()
