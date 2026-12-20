"""Finite white panel, flat GGX swatches and an independent linear HDR control.

    python -B tools/studio/check_metal.py prepare out/metal_test/run --exe out/EnglandRPG.exe
    # Run the two printed reference captures on the same build.
    python -B tools/studio/check_metal.py verify out/metal_test/run
    python -B tools/studio/check_metal.py control

Depth one has no continuation. At depth two the BSDF and direct estimators
share the same integrand via MIS. A bright near-normal highlight puts most
of the metallic signal on the continuation. No environment or other bounce
can light a swatch. Positions are metres. RGB values are linear radiance.
"""
import argparse
import json
from math import cos, pi, radians, sin, tan
from pathlib import Path

import numpy as np

WIDTH, HEIGHT, SAMPLES = 96, 64, 384
FOV, DISTANCE = 1.25, .4
PANEL_Z, HALF, POWER = 2., 1.6, 4.
LAMP = [[0., 0., PANEL_Z], [HALF, 0., 0.], [0., -HALF, 0.], [POWER]*3]
BASE = [239, 155, 73]
TINT = [.91, .74, .81]
COAT = .04
ROUGH = .30
# Unmapped and mapped dielectrics reflect the same spectrum on opposite
# sides of a symmetric panel. Metal is the blue ORM channel, an exact UNORM8.
SWATCHES = (('plain', None, -.03), ('dielectric', 0, .03),
            ('mixture', 128, -.09), ('metal', 255, .09))
# The last pose misses the panel in the perfect mirror direction.
POSES = (('near', 6, True), ('oblique', 50, True), ('grazing', 78, True), ('flank', 65, False))
PASSES = (('direct', 1, 11209), ('combined', 2, 33887))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pigment():
    u = np.array(BASE)/255.
    return np.where(u <= .04045, u/12.92, ((u+.055)/1.055)**2.4)*TINT


def views():
    for pose, angle, aligned in POSES:
        a = radians(angle)
        for name, code, y in SWATCHES:
            x = -PANEL_Z*tan(a) if aligned else 0.
            aim = np.array([x, y, 0.])
            eye = aim + DISTANCE*np.array([-sin(a), 0., cos(a)])
            yield pose+'/'+name, code, dict(eye=eye.tolist(), aim=aim.tolist(), time={}, cut=True)


def fixture():
    maps = bytearray()
    offsets = {None: -1}
    for _, code, _ in SWATCHES[1:]:
        offsets[code] = len(maps)//4
        maps.extend(np.asarray([2, 2], '<u4').tobytes())
        maps.extend(bytes(BASE+[255])*4)
        # UNORM8 has no exact neutral xy. Bilinear sample the midpoint of
        # two opposite slopes with a narrow, nondegenerate UV chart.
        for y in (127, 128):
            for x in (127, 128):
                maps.extend(bytes([x, y, 255, 255]))
        maps.extend(bytes([255, 153, code, 255])*4)

    vertices, indices, parts, route = [], [], [], []

    def quad(name, center, u, v, code, lamp=False):
        start = len(vertices)
        normal = [0., 0., -1. if lamp else 1.]
        tint = TINT if code is not None else pigment().tolist()
        rough = .5 if code is not None else ROUGH
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            point = center+a*u+b*v
            vertices.append([*point, rough, *normal, COAT, *tint, int(lamp),
                             .5+.0002*a, .5+.0002*b, offsets[code], 0])
        indices.extend(((start, start+1, start+2), (start, start+2, start+3)))
        parts.append(dict(name=name, triangles=2))

    for label, code, view in views():
        route.append(view)
        quad(label, np.array(view['aim']), np.array([.065, 0., 0.]), np.array([0., .023, 0.]), code)
    quad('Emitter', *np.array(LAMP[:3]), None, lamp=True)
    header = dict(version=1, eye=route[0]['eye'], aim=route[0]['aim'], fov=FOV, light=LAMP,
                  maps=True, vertices=len(vertices), triangles=len(indices), parts=parts)
    mesh = np.asarray(vertices, '<f4').tobytes()+np.asarray(indices, '<u4').tobytes()
    return {'board.json': json.dumps(header).encode(), 'board.bin': mesh,
            'board.maps': bytes(maps), 'route.json': json.dumps(route).encode()}


def quote(path):
    return "'"+str(path).replace("'", "''")+"'"


def prepare(root, exe):
    root.mkdir(parents=True, exist_ok=False)
    for name, content in fixture().items():
        (root/name).write_bytes(content)
    for tag, depth, seed in PASSES:
        print('&', quote(exe), quote(root/'board.json'), '--route', quote(root/'route.json'),
              '--sequence', quote(root/tag), '--record reference --width', WIDTH, '--height', HEIGHT,
              '--samples', SAMPLES, '--batch 8 --depth', depth, '--nee 1 --bounce-nee 1 --seed', seed)
    print('python -B tools/studio/check_metal.py verify', quote(root))


def unit(v):
    return v/np.linalg.norm(v)


def axes(view):
    eye = np.array(view['eye'], 'f')
    fwd = unit(np.array(view['aim'], 'f')-eye)
    right = unit(np.cross(fwd, [0., 0., 1.]))
    d = tan(radians(FOV)/2.)
    return np.array([eye, fwd, right*d, np.cross(right, fwd)*d*HEIGHT/WIDTH])


def panel_rule(order):
    u, w = np.polynomial.legendre.leggauss(order)
    x, y = np.meshgrid(HALF*u, HALF*u)
    return x.ravel(), y.ravel(), HALF**2*np.outer(w, w).ravel()


def response(wo, pos, metal, rule):
    """Integrate projected GGX over the physical area, without tracing samples."""
    x, y, da = rule
    dx, dy = x-pos[0], y-pos[1]
    r2 = dx**2+dy**2+PANEL_Z**2
    ci, co = PANEL_Z/np.sqrt(r2), wo[2]
    vh = np.sqrt(.5+.5*(dx*wo[0]+dy*wo[1]+PANEL_Z*wo[2])/np.sqrt(r2))
    nh2 = ((ci+co)/(2.*vh))**2
    # Correlated Smith masking from the two GGX slope integrals.
    a2 = ROUGH**4
    lo = .5*(np.sqrt(1.+a2*(1./co**2-1.))-1.)
    li = .5*(np.sqrt(1.+a2*(1./ci**2-1.))-1.)
    d = a2/(pi*((1.-nh2)+a2*nh2)**2)
    spec = d/(4.*co*(1.+li+lo))  # BRDF times the incident cosine
    diffuse = ci/pi
    rho = pigment()
    # Mix the actual dielectric and conductor responses. Only the conductor
    # sees RGB Schlick. The dielectric has its authored white coat weight.
    dielectric = (1.-COAT)*diffuse[:, None]*rho + COAT*spec[:, None]
    fresnel = rho+(1.-rho)*(1.-vh[:, None])**5
    rgb = POWER*((1.-metal)*dielectric+metal*spec[:, None]*fresnel)
    # The lamp normal faces down. Its projected cosine equals ci.
    domega = da*ci/r2
    light = r2/(ci*(2.*HALF)**2)
    glossy = d/(4.*co*(1.+lo))
    bsdf = (1.-metal)*((1.-COAT)*diffuse+COAT*glossy)+metal*glossy
    wl = light**2/(light**2+bsdf**2)
    wb = 1.-wl
    total = np.sum(rgb*domega[:, None], axis=0)
    bounce = np.sum(rgb*(wb*domega)[:, None], axis=0)
    # Depth one uses a single uniform panel sample. Depth two combines
    # independent light and BSDF estimates conditional on the same eye ray.
    y = np.sum(rgb*[.2126, .7152, .0722], axis=1)

    def moments(pdf, weight):
        value = y*weight/pdf
        base = domega*y*weight
        return [np.sum(base*value**k) for k in range(4)]

    one = moments(light, 1.)
    l, b = moments(light, wl), moments(bsdf, wb)
    m2 = l[1]+b[1]+2.*l[0]*b[0]
    m4 = l[3]+b[3]+4.*(l[2]*b[0]+l[0]*b[2])+6.*l[1]*b[1]
    rgb2 = np.sum(rgb**2*(domega/light)[:, None], axis=0)
    both2 = np.sum(rgb**2*(domega*(wl**2/light+wb**2/bsdf))[:, None], axis=0)
    both2 += 2.*(total-bounce)*bounce
    return np.array([[*total, one[1]], [*rgb2, one[3]], [*total, m2], [*both2, m4],
                     [*bounce, b[0]]])


def reference(order=112, eye_order=4):
    rule = panel_rule(order)
    nodes, weights = np.polynomial.legendre.leggauss(eye_order)
    result = {}
    for label, code, view in views():
        eye, f, r, u = axes(view)
        value = np.zeros((5, 4))
        for s, ws in zip(nodes, weights):
            for t, wt in zip(nodes, weights):
                wo = -unit(f+s*r+t*u)
                p = eye-wo*(eye[2]/wo[2])
                require(np.all(abs(p[:2]-view['aim'][:2]) < [.064, .022]), 'view leaves swatch')
                value += .25*ws*wt*response(wo, p, (code or 0)/255., rule)
        result[label] = value
    return result


def control():
    expected = reference()
    coarse = reference(64, 3)
    difference = max(np.max(np.abs(coarse[k]/v-1.)) for k, v in expected.items())
    require(difference < 2.e-6, 'panel or camera quadrature has not converged')
    for pose, _, _ in POSES:
        p = expected[pose+'/plain']
        require(np.allclose(p, expected[pose+'/dielectric'], rtol=1.e-8, atol=1.e-10),
                pose+' dielectric control lost mirror symmetry')
    near, edge = expected['near/metal'], expected['grazing/metal']
    share = near[4, :3]/near[0, :3]
    require(np.all(share > .75) and near[0, 3] > 5.*near[2, 3], 'weak continuation witness')
    require(edge[0, 2]/edge[0, 0] > 5.*near[0, 2]/near[0, 0], 'weak Schlick witness')
    print('Max relative quadrature change', f'{difference:.3g}')
    print('Near metal continuation fraction by channel', np.round(share, 5))
    print('Near and grazing metal RGB', np.round(near[0, :3], 6), np.round(edge[0, :3], 6))
    return expected


def records(root, tag, depth, seed):
    folder = root/tag
    report = json.loads((folder/'report.json').read_bytes())
    settings = dict(mode='Reference', temporal=False, filter=False, portal=False,
                    samples=SAMPLES, seed=seed, depth=depth, batch=8, power=1.,
                    width=WIDTH, height=HEIGHT, render_size=[WIDTH, HEIGHT],
                    primary_nee=1, bounce_nee=1, display=0, coverage=0)
    for key, value in settings.items():
        require(report[key] == value, f'{tag} wrong {key}')
    require(Path(report['scene']).resolve() == (root/'board.json').resolve(), tag+' wrong scene')
    require(len(report['frames']) == len(POSES)*len(SWATCHES), tag+' wrong route length')
    count = WIDTH*HEIGHT*SAMPLES
    for i, ((label, _, view), frame) in enumerate(zip(views(), report['frames'])):
        title = tag+' '+label
        require(np.allclose(np.array(frame['axes'])[:, :3], axes(view), atol=1.e-7, rtol=1.e-6)
                and np.allclose(np.array(frame['light'])[:, :3], LAMP, atol=1.e-7, rtol=1.e-6)
                and not frame.get('fill'), title+' wrong camera or panel')
        paths, shadows, _, _ = frame['rays']
        require(shadows == count and (paths == count if depth == 1 else 1.5*count < paths <= 2*count),
                title+' missing illumination or continuation rays')
        path = folder/f'{i:05d}.bin'
        require(path.stat().st_size == WIDTH*HEIGHT*16, title+' wrong film size')
        data = np.fromfile(path, '<f4').reshape(-1, 4)
        require(np.all(np.isfinite(data)) and np.all(data >= 0.), title+' invalid film')
        yield label, data.mean(axis=0, dtype=float)


def verify(root, expected):
    for name, content in fixture().items():
        require((root/name).read_bytes() == content, 'modified fixture '+name)
    checks = {}
    for tag, depth, seed in PASSES:
        errors = []
        for label, observed in records(root, tag, depth, seed):
            table = expected[label]
            mean, square = table[2*depth-2:2*depth]
            # The fourth film channel is E[Y²]. The corresponding reference
            # column integrates E[Y⁴] to bound the noise of that measurement.
            # Including between-pixel variance is conservative for this grid.
            se = np.sqrt(np.maximum(0., square-mean**2)/(WIDTH*HEIGHT*SAMPLES))
            error = np.abs(observed-mean)
            bound = 6.*se + .0004*mean + 1.e-7
            require(np.all(bound/mean < [.015, .015, .015, .025]), label+' insufficient samples')
            require(np.all(error <= bound),
                    f'{tag} {label} expected {mean}, measured {observed}, absolute tolerance {bound}')
            checks[tag+'/'+label] = dict(expected_rgb_y2=mean.tolist(), measured_rgb_y2=observed.tolist(),
                                         standard_error=se.tolist(), absolute_tolerance=bound.tolist(),
                                         expected_continuation_rgb=table[4, :3].tolist() if depth == 2 else [0.]*3)
            errors.append(error/mean)
        errors = np.asarray(errors)
        print(tag, len(errors), 'films, max RGB error', f'{errors[:, :3].max():.4%}',
              'max second moment error', f'{errors[:, 3].max():.4%}')
    (root/'metal-check.json').write_text(json.dumps(checks, indent=2, allow_nan=False)+'\n', encoding='utf8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='task', required=True)
    make = sub.add_parser('prepare')
    make.add_argument('root', type=Path)
    make.add_argument('--exe', type=Path, default=Path('out/EnglandRPG.exe'))
    sub.add_parser('verify').add_argument('root', type=Path)
    sub.add_parser('control')
    args = cli.parse_args()
    if args.task == 'prepare':
        prepare(args.root, args.exe)
    elif args.task == 'control':
        control()
    else:
        verify(args.root, control())
