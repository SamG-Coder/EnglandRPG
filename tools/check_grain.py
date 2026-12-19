"""Compare packed Blender materials with unfiltered Vulkan films at the same poses."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import subprocess

import numpy as np

from check_rounded import counts as room_counts
from blender.aperture_views import GRAIN
from check_room import Y, check, l2, load_pfm, opaque_response

# Additional packed Cycles renders. Reproduction steps in
# docs/engineering/grain/crosscheck.md. PFMs themselves carry no sample counts.
REPEATS = {"0000": 8192, "daub": 8192, "rear": 4096}
REGIONS = {  # x, y, width, height from top left
    "0000": {"plaster": (64, 242, 116, 80), "jug_rim": (192, 271, 48, 80),
             "knife": (212, 346, 64, 22), "slit": (321, 160, 18, 100)},
    "daub": {"plaster": (48, 240, 352, 256), "light_strip": (476, 0, 36, 336),
             "jamb": (420, 36, 52, 292)},
    "rear": {"right_edge": (400, 0, 48, 448), "upright": (420, 160, 20, 96),
             "middle_board": (182, 106, 84, 228)},
}


def poses(header):
    for p in (0., .5, 1.):
        a, b = np.array(header['eye']), np.array(header['track']['eye_end'])
        eye = a+(b-a)*p
        aim = (1-p)*np.array(header['aim'])+p*np.array(header['track']['aim_end'])
        yield f"{round(1000*p):04}", 512, 4096, .65, p, eye, aim, header["fov"]
    for names, w, n, ev in [(("rear", "board"), 448, 2048, 0),
                             (("nail", "cloth"), 720, 1280, 0),
                             (("cruck", "daub", "rake"), 512, 1280, 1.55)]:
        for label in names:
            yield label, w, n, ev, *GRAIN[label]


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, "sha256").hexdigest()


def norm(x):
    return x / np.linalg.norm(x)


def native(folder, pose, seed, count, model):
    vertices, triangles = room_counts(model)
    name, size, _, ev, phase, eye, aim, fov = pose
    prefix = folder/("grain-"+name)
    m = json.loads(prefix.with_suffix(".json").read_text(encoding="utf8"))
    check(m['samples'] == count > 0 and m['seed'] == seed >= 0 and seed+count <= 2**32
          and m["width"] == m["height"] == size and m["batch"] == 8
          and Path(m["scene"].replace("\\", "/")).name == "grain.json"
          and Path(m["scene"].replace("\\", "/")).resolve() == model.resolve()
          and not m.get("elder") and m["as"]["triangles"] == triangles
          and m["as"]["vertices"] == vertices and m["as"]["blas_count"] == 19
          and m["max_vertices"] == 18 and m["power"] == 1 and m["validation"]
          and m["primary_nee"] == m["bounce_nee"] == 1 and m["portal"]
          and not m["preview_filter"] and not m["reinhard"]
          and m["path_rays"] >= size*size*count
          and np.allclose(m["eye"], eye, atol=1.e-6, rtol=0)
          and np.allclose(m["forward"], norm(np.subtract(aim, eye)), atol=1.e-6, rtol=0)
          and np.isclose(m["fov"], fov) and np.isclose(m["exposure_ev"], ev)
          and all(np.isclose(m["motion"][x], phase) for x in ("camera", "light", "rigid")),
          f"{prefix} mismatched settings")
    path = prefix.with_suffix(".pfm")
    rgb = load_pfm(path)
    check(rgb.shape == (size, size, 3)
          and np.allclose(rgb.mean((0, 1)), m["mean_rgb"], rtol=1.e-10, atol=1.e-12),
          f"{path} does not match metadata")
    return rgb, digest(path), (m["device"], m["driver_raw"]), opaque_response(m)


def stats(a, ref, mask):
    check(a.shape == ref.shape and mask.any(), "invalid comparison")
    y, u = ref[mask] @ Y, a[mask] @ Y
    check(np.all(ref[mask].mean(0) > 0), "unlit mask")
    return dict(frame_l2=l2(a, ref), shade_pixels=int(mask.sum()), shade_l2=l2(a, ref, mask),
                shade_mean_delta_rgb=(a[mask].mean(0)/ref[mask].mean(0)-1).tolist(),
                shade_y_bias=float(u.mean()/y.mean()-1),
                shade_y_abs=float(abs(u-y).sum()/np.maximum(.01, y).sum()))


def paired(name, films, samples, shade):
    """Compute scale of repeat noise and a signed cross product of independent residuals."""
    x, z, c, h = films
    a, b, n, m = samples
    check(x.shape == z.shape == c.shape == h.shape, f"{name} mismatched films")
    masks = {"shade": shade}
    for region, (col, row, w, height) in REGIONS[name].items():
        mask = np.zeros_like(shade)
        mask[row:row+height, col:col+w] = True
        masks[region] = mask & shade
    result = {}
    energy = np.square((z-h)[shade]).sum()
    for region, mask in masks.items():
        ref = h[mask]
        denom = np.square(ref).sum()
        check(denom > 0, f"{name} no energy in {region}")
        diff = (z-h)[mask]
        noise = np.square((x-z)[mask]).sum()/(1+b/a) + np.square((c-h)[mask]).sum()/(1+m/n)
        # Each split pairs disjoint recordings. Keep the sign, including
        # negative cross estimates in regions dominated by finite noise.
        cross = ((x-c)[mask]*diff + (x-h)[mask]*(z-c)[mask]).sum()/(2*denom)
        result[region] = dict(pixels=int(mask.sum()), l2=l2(z, h, mask),
                              bias=float((z[mask] @ Y).mean()/(ref @ Y).mean()-1),
                              noise_scale=float(np.sqrt(noise/denom)),
                              cross=float(cross),
                              error_share=float(np.square(diff).sum()/energy) if energy else None)
    return result


def rear_scene(model, header, pixel=(421, 210)):
    """Pose the packed triangles directly, without the renderer or Blender."""
    raw = model.with_suffix(".bin")
    v = np.fromfile(raw, "<f4", count=header["vertices"]*16).reshape(-1, 16).astype(float)
    t = np.fromfile(raw, "<u4", offset=len(v)*64).reshape(-1, 3)
    parts = np.array([p["name"].split(" |")[0] for p in header["parts"]])
    ids = np.repeat(np.arange(len(parts)), [p["triangles"] for p in header["parts"]])
    phase, eye, aim, fov = GRAIN["rear"]
    track = header["track"]
    light, u, w, power = np.array(header["light"], float)
    light += phase*np.array(track["light_delta"])
    power *= 1+phase*(track["power_end"]-1)
    ii = np.flatnonzero(parts == "Shutter").item()
    motion = header["parts"][ii]["motion"]
    pivot = np.array(motion["pivot"])
    check(motion["axis"] == [0, 0, 1] and not any(motion["translation"]), "new shutter motion")
    angle = np.radians(phase*motion["degrees"])
    c, s = np.cos(angle), np.sin(angle)
    jj = np.unique(t[ids == ii])
    v[jj, :3] = (v[jj, :3]-pivot) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])+pivot
    f = norm(np.subtract(aim, eye))
    r = norm(np.cross(f, [0, 0, 1]))
    x, y = pixel
    check(0 <= x < 448 and 0 <= y < 448, "rear probe out of bounds")
    d = norm(f+np.tan(np.radians(fov)/2)*(((x+.5)/224-1)*r+(1-(y+.5)/224)*np.cross(r, f)))
    return v, t, ids, parts, (light, u, w, power), np.array(eye), d


def determinants(points):
    a, b, c = points.transpose(1, 0, 2)
    cr = np.stack([np.cross(b, c), np.cross(c, a), np.cross(a, b)], axis=1)
    return cr, (a*cr[:, 0]).sum(axis=1)


def signs(w):
    return (w >= 0).all(axis=1) | (w <= 0).all(axis=1)


def panel_segments(q, t, ids, upright, panel, size):
    """Test a regular panel grid against all triangles between point and light.

    q and panel are relative to the hit. Candidate triangles are conservatively
    projected into the panel's coordinate system. Keep a second visibility
    result suppressing the entire upright as a diagnostic only.
    """
    center, u, v = panel
    dy = center[1]
    check(dy > 0 and u[0] > 0 and v[2] > 0 and not any([*u[1:], *v[:2]]), "new light axes")
    z = q[:, 1]
    st = (q[:, (0, 2)]*dy - z[:, None]*center[[0, 2]])/[u[0], v[2]]
    inside = (z[t].max(1) > 0) & (z[t].min(1) < dy)
    for a in st.T:
        inside &= ((a-z)[t].min(1) <= 0) & ((a+z)[t].max(1) >= 0)
    tri, groups = t[inside], ids[inside]
    points = (st/np.maximum(z[:, None], 1.e-12)+1)*(.5*size)
    lo = np.clip(np.floor(points[tri].min(1)), 0, size).astype(int)
    hi = np.clip(np.ceil(points[tri].max(1)), 0, size).astype(int)
    crossing = z[tri].min(1) <= 0
    lo[crossing], hi[crossing] = 0, size
    width = hi-lo
    counts = width.prod(1)
    ends = counts.cumsum()
    centers = (np.arange(size)+.5)*2/size-1
    rays = (center+centers[None, :, None]*u+centers[:, None, None]*v).reshape(-1, 3)
    visible = np.ones(len(rays), bool)
    omit = visible.copy()
    cr, det = determinants(q[tri])
    for start in range(0, ends[-1], 200_000):
        row = np.arange(start, min(ends[-1], start+200_000))
        i = np.searchsorted(ends, row, side="right")
        j = row+counts[i]-ends[i]
        px = (lo[i, 1]+j//width[i, 0])*size + lo[i, 0]+j % width[i, 0]
        weights = np.einsum("ijk,ik->ij", cr[i], rays[px])
        den = weights.sum(1)
        length = np.divide(det[i], den, out=np.zeros_like(den), where=den != 0)
        blocked = signs(weights) & (length > 1.e-6) & (length < 1-1.e-6)
        visible[px[blocked]] = False
        omit[px[blocked & (groups[i] != upright)]] = False
    return rays, visible, omit


def smooth(a, b, value):
    t = np.clip((value-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def projected_response(ng, n, wo, wi, rho, spec, roughness):
    """Return diffuse RGB and a white GGX term, both with incident cosine."""
    zi, zo = wi @ ng, wo @ ng
    check(zo > 0., "eye below witness")
    t = n-(n @ ng)*ng
    amp = np.clip(1./max(rho.max(), 1.e-6)-1., 0., .75)

    def factor(w, z):
        if amp == 0.:
            return 1.
        v = w @ t
        return 1.+v/np.sqrt((v/amp)**2+z*z+.16**2)

    response = .5+.5*factor(wi, zi)*factor(wo, zo)
    diffuse = (1.-spec)*(response*np.maximum(zi, 0.))[:, None]*rho/np.pi
    # Compute the symmetric BRDF directly. Rejected directions contribute
    # zero even in the diagnostic that omits the upright as a blocker.
    m = norm(n+smooth(.48, .67, roughness)*(ng-n))
    ci, co = wi @ m, wo @ m
    glossy = np.zeros_like(zi)
    keep = (zi > 0.) & (ci > 0.) & (co > 0.)
    if keep.any():
        h = wi[keep]+wo
        nh = np.clip((h @ m)/np.linalg.norm(h, axis=1), 0., 1.)
        alpha2 = max(.01, roughness**2)**2
        dist = alpha2/(np.pi*(1.-(1.-alpha2)*nh**2)**2)
        z, c = zi[keep], ci[keep]
        gi = np.sqrt(alpha2+(1.-alpha2)*c*c)
        go = np.sqrt(alpha2+(1.-alpha2)*co*co)
        glossy[keep] = spec*.5*dist*np.minimum(c, z*co/zo)/(co*gi+c*go)
    return diffuse, glossy


def rear_witness(model, header, response=None, pixel=(421, 210)):
    """Direct light at one pixel centre. No indirect transport or pixel integration."""
    check(response in (None, "projected_v1"), "unknown opaque response")
    v, t, ids, parts, light, eye, d = rear_scene(model, header, pixel)
    center, u, w, power = light
    # The emitter is behind the wall. It is the endpoint of panel segments.
    keep = ids != np.flatnonzero(parts == "Emitter").item()
    t, ids = t[keep], ids[keep]
    cr, det = determinants((v[:, :3]-eye)[t])
    vals = cr @ d
    den = vals.sum(1)
    candidates = np.flatnonzero(signs(vals) & (det*den > 0))
    k = candidates[np.argmin(det[candidates]/den[candidates])]
    check(parts[ids[k]] == "Upright", "rear ray missed the upright")
    a, b, c = corners = v[t[k]]
    hit = (vals[k]/den[k]) @ corners
    ng = norm(np.cross(b[:3]-a[:3], c[:3]-a[:3]))
    n = norm(hit[4:7])
    check(d @ ng < 0 and n @ ng > 0, "rear face orientation")
    # Bilinear lookup in the three packed planes. This UV lies inside one chart.
    maps = np.memmap(model.with_suffix(".maps"), dtype="<u4", mode="r")
    start = int(a[14])
    sw, sh = (int(j) for j in maps[start:start+2])
    uv = hit[12:14]*[sw, sh]-.5
    x, y = np.floor(uv).astype(int)
    check(0 <= x < sw-1 and 0 <= y < sh-1, "rear UV needs wrapping")
    fx, fy = uv-[x, y]
    taps = start+2+x+y*sw+np.array([0, 1, sw, sw+1])
    tex = maps[taps+sw*sh*np.arange(3)[:, None]].view("u1").reshape(3, 4, 4)[:, :, :3]/255.
    tex[0] = np.where(tex[0] <= .04045, tex[0]/12.92, ((tex[0]+.055)/1.055)**2.4)
    mix = [(1-fx)*(1-fy), fx*(1-fy), (1-fx)*fy, fx*fy]
    pigment, bump, orm = np.einsum("ijk,j->ik", tex, mix)
    delta = np.array([b-a, c-a])
    du, dv = np.linalg.solve(delta[:, 12:14], delta[:, :3])
    if response is not None:
        n = norm(ng+smooth(.15, .35, n @ ng)*(n-ng))
    tangent = norm(du-n*(du @ n))
    bitangent = np.cross(n, tangent)
    tx, ty, tz = 2*bump-1
    mapped = norm(tx*tangent+ty*np.sign(bitangent @ dv)*bitangent+tz*n)
    if response is not None:
        mapped = norm(n+smooth(.15, .35, mapped @ ng)*(mapped-n))
    co = mapped @ -d
    if response is None:
        check(mapped @ ng > .15 and co > .01 and (d+2*co*mapped) @ ng > .01,
              "witness requires a different normal treatment")
    valid = np.arange(len(t)) != k
    rows = {}
    for size in (256, 512):
        rays, visible, omit = panel_segments(v[:, :3]-hit[:3], t[valid], ids[valid], ids[k],
                                             (center-hit[:3], u, w), size)
        distances = np.linalg.norm(rays, axis=1)
        wi = rays/distances[:, None]
        if response is not None:
            diffuse, glossy = projected_response(
                ng, mapped, -d, wi, np.minimum(1., hit[8:11]*pigment), hit[7], hit[3]*orm[1])
        else:
            half = wi-d
            half /= np.linalg.norm(half, axis=1, keepdims=True)
            ci = wi @ mapped
            check(np.all(ci > 0) and np.all(wi @ n > 0), "witness crosses shading horizon")
            alpha2 = (hit[3]*orm[1])**4
            density = alpha2/(np.pi*(1+(alpha2-1)*(half @ mapped)**2)**2)
            gi, go = (2*z/(z+np.sqrt(alpha2+(1-alpha2)*z*z)) for z in (ci, co))
            smith = gi*go/(gi+go-gi*go)
            diffuse = (1-hit[7])*ci[:, None]*(hit[8:11]*pigment)/np.pi
            glossy = hit[7]*density*smith/(4*co)
        weight = 4*u[0]*w[2]*wi[:, 1]/(size**2*distances**2)
        y = weight*((diffuse+glossy[:, None])*power @ Y)
        front = wi @ ng > 0
        extra = omit & ~(visible & front)
        rows[size] = dict(visible=int((visible & front).sum()), extra=int(extra.sum()),
                          below=int((extra & ~front).sum()), direct=float(y[visible & front].sum()),
                          direct_without_upright=float(y[omit].sum()), delta=float(y[extra].sum()))
    return dict(point=hit[:3].tolist(), eye_range=float(np.linalg.norm(hit[:3]-eye)),
                wo_dot_ng=float(ng @ -d), wo_dot_mapped=float(co), panel=rows)


def controls(folder, tags, now, ref, shade):
    labels = ("original", "no_bump", "zero_offset")
    result = {}
    for label, stem in zip(labels, ("grain", *tags), strict=True):
        path = folder/f"{stem}-rear.pfm"
        rgb = load_pfm(path)
        check(rgb.shape == ref.shape and (label == "original" or not np.array_equal(rgb, ref)),
              f"{label} duplicate or wrong shape")
        row = dict(reference=digest(path), y_421_210=float(rgb[210, 421] @ Y))
        for key, rect in [("shade", (0, 0, 448, 448)), *REGIONS["rear"].items()]:
            x, y, w, h = rect
            crop = np.s_[y:y+h, x:x+w]
            row[key] = stats(now[crop], rgb[crop], shade[crop])
        result[label] = row
    check(result["no_bump"]["reference"] != result["zero_offset"]["reference"],
          "expected different reference controls")
    return result


def measure(args):
    model = args.source/"grain.json"
    header = json.loads(model.read_text(encoding="utf8"))
    check(header.get("maps") and (header["vertices"], header["triangles"]) == room_counts(model), "expected mapped aperture")
    check(args.out.resolve() != args.source.resolve(), "keep the Cycles films separate")
    inputs = {s: digest(model.with_suffix(s)) for s in ('.bin', '.maps', '.json')}
    report = {"inputs": inputs, "seed": args.seed, "depth": 18, "frames": {}}
    if args.exe:
        args.out.mkdir(exist_ok=True, parents=True)
        check(not any(args.out.glob("grain-*.pfm")), "capture into a fresh directory")
    if args.compare:
        base = json.loads((args.compare/"grain-check.json").read_text(encoding="utf8"))
        check(inputs == base["inputs"], "reference scene changed")
        report["paired_seed"] = base["seed"]
    device = None
    for pose in poses(header):
        name, size, spp, ev, phase, eye, aim, fov = pose
        prefix = args.out/("grain-"+name)
        source = args.source/(prefix.name+".pfm")
        ref = load_pfm(source)
        check(ref.shape == (size, size, 3), f"{name} size mismatch")
        count = spp if args.samples is None else args.samples
        if args.exe:
            extra = []
            if name in GRAIN:
                extra = ["--camera", ",".join(map(str, eye)), ",".join(map(str, aim)), str(fov)]
            subprocess.run([args.exe.resolve(), model, "--output", prefix, "--depth", "18",
                            "--batch", "8", "--validate", "--width", str(size), "--phase", str(phase),
                            "--samples", str(count), "--seed", str(args.seed), "--exposure", str(ev),
                            *extra], check=True, stdout=subprocess.PIPE)
        a, sha, adapter, response = native(args.out, pose, args.seed, count, model)
        if report["frames"]:
            check(response == opaque_response(report), f"{name} changed opaque response")
        elif response is not None:
            report["opaque_response"] = response
        check(device in (None, adapter), "device or driver changed between views")
        device = adapter
        shade = ref.max(axis=2) < 1
        frame = dict(phase=phase, size=size, samples=count, cycles_samples=spp, reference=digest(source),
                     native=sha, **stats(a, ref, shade))
        if args.compare:
            entry = base["frames"][name]
            first = entry["samples"]
            check(base["seed"]+first <= args.seed or args.seed+count <= base["seed"],
                  f"{name} overlapping native seeds")
            old, old_sha, previous_device, old_response = native(args.compare, pose, base["seed"], first, model)
            check(old_response == opaque_response(base) == response, f"{name} mixed opaque responses")
            check(sha != old_sha and old_sha == entry["native"] and entry["reference"] == frame["reference"]
                  and previous_device == adapter, f"{name} changed film or adapter")
            frame["base"] = dict(samples=first, native=old_sha, **stats(old, ref, shade))
            if args.cycles_repeat and name in REPEATS:
                path = args.source/f"{args.cycles_repeat}-{name}.pfm"
                second = load_pfm(path)
                check(not np.array_equal(ref, second), f"{name} repeat duplicated original")
                results = paired(name, (old, a, ref, second), (first, count, spp, REPEATS[name]), shade)
                frame["repeat"] = dict(reference=digest(path), assumed_samples=REPEATS[name],
                                       regions=results)
                if name == "rear":
                    frame["y_421_210"] = {k: float(img[210, 421] @ Y) for k, img in
                                         [("base", old), ("current", a), ("cycles", ref),
                                          ("repeat", second)]}
        if args.upright_controls and name == "rear":
            frame["controls"] = controls(args.source, args.upright_controls, a, ref, shade)
            frame["witness"] = rear_witness(model, header, response)
        report["frames"][name] = frame
        if not args.stdout:
            print(f"{name:6} frame {frame['frame_l2']:.3%}, shaded {frame['shade_l2']:.3%}, "
                  f"bias {frame['shade_y_bias']:+.3%}", flush=True)
    report.update(device=device[0], driver=device[1])
    payload = json.dumps(report, indent=2, allow_nan=False)
    if args.stdout:
        print(payload)
    else:
        filename = "paired-grain.json" if args.compare or args.upright_controls else "grain-check.json"
        (args.out/filename).write_text(payload+"\n", encoding="utf8")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="packed material study and its Cycles references")
    parser.add_argument("out", type=Path)
    parser.add_argument("--exe", type=Path, help="run new Vulkan captures")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--samples", type=int, help="override native samples for an independent repeat")
    parser.add_argument("--compare", type=Path, help="first run folder with grain-check.json")
    parser.add_argument("--cycles-repeat", metavar="TAG", help="packed Cycles repeats as documented")
    parser.add_argument("--upright-controls", nargs=2, metavar=("NO_BUMP", "ZERO_OFFSET"),
                        help="rear Cycles tags, also run the first-bounce CPU witness")
    parser.add_argument("--stdout", action="store_true", help="print JSON instead of writing a report")
    options = parser.parse_args()
    if options.cycles_repeat and not options.compare:
        parser.error("--cycles-repeat requires --compare")
    if options.samples is not None and options.samples < 1:
        parser.error("--samples must be positive")
    measure(options)
