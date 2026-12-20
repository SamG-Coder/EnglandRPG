"""Independent CPU checks for the refracted-sun proposal in trace.comp.

    python -B tools/studio/check_pond_sampling.py
    python -B tools/studio/check_pond_sampling.py --report out/holding/look/pondA/report.json

Integrate on a unit sphere. Only the proposal changes, never Fresnel, the
solar radiance, the sampled solid angle of the source or the base surface.
"""
import argparse
import json
from math import cos, pi, sin, sqrt
from pathlib import Path
import sys

import numpy as np

RATE = .39
SLOPE = .00115
ETA = 1./1.333
TAU = 2.*pi


def require(ok, message):
    if not ok:
        raise ValueError(message)


def width(z):
    # Response of the direction below a flat interface to a normal tilt.
    z = min(1., max(abs(z), sqrt(1.-ETA*ETA)))
    return SLOPE*(z-sqrt(max(0., z*z-(1.-ETA*ETA))))**2


def inverse(u, c):
    return c*u/((1.-u)+.5*c)


def density(a, c):
    return c*(1.+.5*c)/(TAU*(c+a)**2)


def cap(c, angle, half):
    """Project a bright cap against a Lambert surface around the proposal axis.

    Solve the illuminated fraction of each latitude analytically. Integrate
    the sampler on its random-number axis, including both mixture arms and
    the combined transport denominator. The exact projected cap irradiance
    equals cos(angle) sin(half)^2 for unit radiance and unit diffuse tint.
    """
    lo, hi = 1.-cos(max(0., angle-half)), 1.-cos(angle+half)
    grid = (np.arange(65536)+.5)/65536.
    total = 0.
    for guided, chance in ((True, RATE), (False, 1.-RATE)):
        def cdf(a):
            return a*(1.+.5*c)/(c+a) if guided else a*(2.-a)
        span = cdf(hi)-cdf(lo)
        u = cdf(lo)+grid*span
        a = inverse(u, c) if guided else 1.-np.sqrt(1.-u)
        if angle > 0.:
            x = (cos(half)-cos(angle)*(1.-a))/(sin(angle)*np.sqrt(a*(2.-a)))
            coverage = np.arccos(np.clip(x, -1., 1.))/pi
        else:
            coverage = 1.
        base = (1.-a)/pi
        mixture = (1.-RATE)*base+RATE*density(a, c)
        total += span*chance*np.mean(base*coverage/mixture)
    return abs(total/(cos(angle)*sin(half)**2)-1.)


def validate():
    # Integrate the density in solid-angle space on a log grid. Test cap
    # transport separately so a shared sampler/PDF mistake cannot cancel.
    roots, weights = np.polynomial.legendre.leggauss(24)
    require(width(0.) > width(1.) > 0., 'grazing or vertical axis is singular')
    # A one-ULP change used to switch a near-boundary guided solar path
    # to an unguided PDF. Compare weights across the same angular boundary.
    old_edge = np.float32(1.-.00035)
    neighbours = old_edge+np.arange(-1, 2)*np.spacing(old_edge)
    max_mass_error, max_cap_error, max_float_error = 0., 0., 0.
    for mu in (.0, .025, .10, .25, .4, .625, .8, .995, 1.):
        z = sqrt(1.-ETA**2*(1.-mu*mu))
        c = width(z)
        base = z/pi
        throughput = base/((1.-RATE)*base+RATE*density(1.-neighbours, c))
        require(throughput.max()/throughput.min() < 1.001, 'discontinuous near the old cone edge')
        require(float(density(.0012, c)) > 6., 'insufficient support for strong slopes')
        bounds = np.r_[0., np.geomspace(c*.25, 2., 36)]
        mass = 0.
        for lo, hi in zip(bounds, bounds[1:]):
            a = lo+.5*(1.+roots)*(hi-lo)
            mass += .5*TAU*(hi-lo)*np.dot(weights, density(a, c))
        max_mass_error = max(max_mass_error, abs(mass-1.))
        for center in (0., .0264, .04, .075, .18, .60, 1.52):
            max_cap_error = max(max_cap_error, cap(c, center, .004675))
        # Float32 construction and the chord used in the shader. Include
        # both poles and samples within one float32 step of either limit.
        u = np.arange(65537, dtype='f')/65536.
        u = np.r_[u, np.float32(2.**-24), np.float32(1.-2.**-24)]
        a = inverse(u, np.float32(c))
        axis = np.array([sqrt(1.-z*z), 0., z], 'f')
        tangent = np.array([z, 0., -axis[0]], 'f')
        d = (1.-a[:, None])*axis+np.sqrt(np.maximum(0., a*(2.-a)))[:, None]*tangent
        d /= np.linalg.norm(d, axis=1)[:, None]
        chord = .5*np.sum((d-axis)**2, axis=1)
        pdf = density(chord, np.float32(c))
        require(np.isfinite(pdf).all() and pdf.min() > 0., 'lost proposal support')
        deviation = abs(pdf/density(inverse(u.astype(float), c), c)-1.)
        max_float_error = max(max_float_error, float(deviation.max()))
    require(max_mass_error < 1.e-12, 'non-normalized solid-angle proposal')
    require(max_cap_error < 2.e-6, 'biased cap response')
    require(max_float_error < 5.e-5, 'unstable narrow-angle PDF')
    print('Maximum absolute normalization error', max_mass_error)
    print('Maximum relative projected cap error', max_cap_error)
    print('Maximum relative float32 density error', max_float_error)


def dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def unit(x):
    return x/np.linalg.norm(x, axis=-1, keepdims=True)


def pond(source):
    """Use the actual packed triangle range, point normals, IOR and wave fields."""
    h = json.loads(source.read_text(encoding='utf8'))
    n, m = h['vertices'], h['triangles']
    v = np.memmap(source.with_suffix('.bin'), '<f4', 'r', shape=(n, 16))
    f = np.memmap(source.with_suffix('.bin'), '<u4', 'r', shape=(m, 3), offset=64*n)
    start = 0
    for q in h['parts']:
        end = start+q['triangles']
        if q['name'] == 'Pond | water over the southern bed':
            tri = f[start:end]
            break
        start = end
    else:
        raise ValueError('no pond in this scene')
    lo, hi = int(tri.min()), int(tri.max())
    v = v[lo:hi+1].copy()
    address = int(v[0, 14])
    require((v[:, 14] == address).all() and (v[:, 15] > 1.).all(), 'not mapped water')
    w, h = np.memmap(source.with_suffix('.maps'), '<u4', 'r', shape=(2,), offset=address*4)
    require(w == h and w > 0, 'expected square wave fields')
    tex = np.memmap(source.with_suffix('.maps'), 'u1', 'r', shape=(3, h, w, 4), offset=4*address+8)
    return v, tri-lo, tex


def bilinear(tex, uv):
    n = len(tex)
    p = uv*n-.5
    b = np.floor(p).astype('i4')
    f = p-b
    x, y = b.T
    low = tex[y%n, x%n, :2]*(1.-f[:, :1])+tex[y%n, (x+1)%n, :2]*f[:, :1]
    high = tex[(y+1)%n, x%n, :2]*(1.-f[:, :1])+tex[(y+1)%n, (x+1)%n, :2]*f[:, :1]
    return ((low*(1.-f[:, 1:])+high*f[:, 1:])*(2./255.)-1.)*.125


def under(source, normal, eta):
    ci = dot(source, normal)
    ct = np.sqrt(1.-eta**2*(1.-ci*ci))
    return eta*source+(ct-eta*ci)[..., None]*normal


def footprint(frame, times, source, count):
    """A surface-area sample in the camera frustum, excluding the buried apron."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'blender'))
    from holding_routes import _shore_distance
    eye, forward, right, up = np.asarray(frame['axes'])[:, :3]
    v, tri, tex = pond(source)
    a, b, c = v[:, :3].astype(float)[tri].transpose(1, 0, 2)
    center = (a+b+c)/3.
    delta = center-eye
    depth = delta@forward
    inside = (_shore_distance(center[:, 0], center[:, 1]) < -1.5) & (depth > 0.)
    for d in (right, up):
        inside &= abs(delta@d) < (d@d)*depth
    area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
    area[~inside] = 0.
    require(area.sum() > 0., 'no clear water in final camera frustum')
    rng = np.random.default_rng(837213)
    choice = rng.choice(len(tri), p=area/area.sum(), size=count)
    phi, r, az, el, t = rng.random((5, count))
    r = np.sqrt(r)
    w = np.column_stack((1.-r, r*phi, r*(1.-phi)))
    q = np.einsum('ij,ijk->ik', w, v[tri[choice]])
    t = min(times)+(max(times)-min(times))*t[:, None]
    n = unit(q[:, 4:7])
    for layer, speed in zip(tex, ((.31, .092), (.203, -.049), (.102, .082))):
        n[:, :2] += bilinear(layer, q[:, 12:14]-np.asarray(speed)*t)*n[:, 2:]
    return unit(n), unit(q[:, :3]-eye), 1./float(v[0, 15]), az*TAU, el*.0000109277926


def probe(report, count=400000):
    """Measure reciprocal density on real exit directions, independent of the sampler.

    This is a variance proxy. It does not solve for the bed intersection,
    neighbouring ray differentials, shadowing, Fresnel or absorption.
    """
    job = json.loads(report.read_text(encoding='utf8'))
    frame = job['frames'][-1]
    times = [q['step']['time']['wind'] for q in job['frames'] if q['axes'] == frame['axes']]
    n, view, eta, angle, k = footprint(frame, times, Path(job['scene']), count)
    sun = unit(np.asarray(frame['light'][0][:3]))
    horizontal = unit(np.array([sun[0], sun[1], 0.])) if abs(sun[2]) < 1. else np.array([1., 0., 0.])
    side = np.cross([0., 0., 1.], horizontal)
    reflection = view-2.*dot(view, n)[:, None]*n
    angle_min = np.degrees(np.arccos(np.clip(reflection@sun, -1., 1.))).min()
    rows = []
    for mu in (float(sun[2]), .025, .10, .25, .40, .8, .995):
        center = sqrt(1.-mu*mu)*horizontal+np.array([0., 0., mu])
        axis = under(center, np.array([0., 0., 1.]), eta)
        tangent = np.cos(angle[:, None])*side+np.sin(angle[:, None])*np.cross(center, side)
        source = (1.-k[:, None])*center+np.sqrt(k*(2.-k))[:, None]*tangent
        valid = dot(source, n) > 0.
        wi = under(source[valid], n[valid], eta)
        a = .5*dot(wi-axis, wi-axis)
        base = np.maximum(0., wi[:, 2])/pi
        old = (a <= .00035)/(TAU*.00035)
        new = density(a, width(axis[2]))
        row = dict(solar_z=float(mu), samples=len(a), outside_cone=float((old == 0.).mean()))
        for name, proposal in [('cone', old), ('tail', new)]:
            pdf = RATE*proposal+(1.-RATE)*base
            row[name] = dict(mean_reciprocal=float(np.mean(1./pdf)),
                             max_lambert_weight=float((base/pdf).max()))
        require(new.min() > 0., 'missing tail support')
        rows.append(row)
    return dict(scene=job['scene'], times=[min(times), max(times)], mirror_separation_degrees=float(angle_min),
                exit_directions=rows)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--report', type=Path, help='measure the final viewed pond in a native report')
    args = cli.parse_args()
    validate()
    if args.report:
        print(json.dumps(probe(args.report), indent=2))
