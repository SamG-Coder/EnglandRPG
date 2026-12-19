"""CPU white furnace and motion check for reciprocal two-facet bark.

Run with python -B tools/check_bark_furnace.py. Synthetic local directions only.
The model uses Ng=(0,0,1), a mapped slope toward -X and a +X return facet.
Both f and the native PDF below include a factor of pi. No room sampling.
"""
import argparse
import json
import math

import numpy as np

WIDTH = .16
SPEC = .021
PIGMENT = .127
PI = math.pi


def require(ok, message):
    if not ok:
        raise ValueError(message)


def strip(edges, power):
    # Two nodes per cell. Normalize their weights to the exact integral
    # of cos(angle)^power over that cell.
    a = np.unique(edges)
    a = a[np.r_[True, np.diff(a) > 1.e-13]]
    x = .5*(a[1:]+a[:-1])[:, None]+np.diff(a)[:, None]*np.array([-1., 1.])/math.sqrt(12.)
    primitive = (a, np.sin(a), .5*(a+np.cos(a)*np.sin(a)))[power]
    w = np.cos(x)**power
    w *= (np.diff(primitive)/w.sum(1))[:, None]
    return x.ravel(), w.ravel()


def disk(c, s, order, o):
    # On the projected disk y=sin(u), x=cos(u)sin(v). Each chord
    # has identical facet boundaries at v=0 and v=atan2(c,s).
    # dA=cos²(u)cos(v) du dv. Solid angle uses cos(u) du dv.
    a = math.acos(WIDTH)
    edges = np.r_[np.linspace(-PI/2, PI/2, order+1), -a, 0., a]
    cuts = np.r_[edges, math.atan2(c, s)]
    # Resolve the narrow visible-normal lobe opposite grazing directions.
    if o[2] < .4:
        band = .125**np.linspace(1., 3., 9)
        focus = -math.asin(o[1])
        edges = np.clip(np.r_[edges, focus, focus-band, focus+band], -PI/2, PI/2)
        cuts = np.r_[cuts, np.sign(o[0])*(band-PI/2)]
    u, av = strip(edges, 2)
    v, bv = strip(cuts, 1)
    space = np.outer(strip(edges, 1)[1], strip(cuts, 0)[1]).ravel()/PI
    area = np.outer(av, bv).ravel()/PI
    x = np.outer(np.cos(u), np.sin(v))
    y = np.broadcast_to(np.sin(u)[:, None], x.shape)
    z = np.outer(np.cos(u), np.cos(v))
    require(abs(area.sum()-1.) < 1.e-12 and abs(space.sum()-2.) < 1.e-12, "disk mass")
    return (x.ravel(), y.ravel(), z.ravel()), area, space


def fade(z):
    v = np.minimum(1., z/WIDTH)
    return v*v*(3.-2.*v)


def matte(o, i, c, s):
    h = s/(1.+c)
    m = h/(1.+h)
    L = (1.-h*h)/(2.+h+h*h)
    cap = min(m, .30*WIDTH**2*(.5-m))

    def term(w):
        q = np.clip(s*w[0]/(c*w[2]), 0., 1.)
        return fade(w[2])*(q-m)

    return (1.+L*term(o)*term(i)/max(m, 1.e-6))/(1.+L*cap)


def evaluate(o, i, c, s, alpha, pigment):
    zo, zi = o[2], i[2]
    h2 = (zo+zi)**2/sum((u+v)**2 for u, v in zip(o, i))
    D = alpha**2/(1.+(alpha**2-1.)*h2)**2

    def g1(z):
        return 2.*z/(z+np.sqrt(alpha**2+(1.-alpha**2)*z*z))

    go, gi = g1(zo), g1(zi)
    proposal = SPEC*D*go/(4.*zo)
    glossy = proposal*gi/(go+gi-go*gi)
    base = (1.-SPEC)*zi
    return base*pigment*matte(o, i, c, s)+glossy, base+proposal, glossy


def escape(i, area, c, s):
    # Clip the projected width of each face directly. The remaining
    # cosine-weighted fraction goes to the other face on the next bounce.
    x = i[0]/i[2]
    front = np.clip(c-s*x, 0., c)
    other = np.clip(x, 0., c/s) if s else np.zeros_like(x)
    return front, other, 1.-np.sum(area*front), 1.-np.sum(area*other)


def returns(o, geometry, c, s):
    # Explicitly sum white inter-facet bounces. Apply pigment only once,
    # after escape. No use of the closed-form multiple-scattering factor.
    front, other, back, forth = geometry
    a = min(1., max(0., (c*o[2]-s*o[0])/(c*o[2])))
    b = 1.-a
    total_a = total_b = 0.
    for _ in range(1024):
        total_a += a
        total_b += b
        a, b = b*forth, a*back
        if abs(a)+abs(b) < 1.e-14:
            return total_a*front+total_b*other
    raise ValueError("unconverged facet returns")


def null_probability(z, alpha):
    # An independent integral in visible slope space. With u=tan(theta_o),
    # valid reflection slopes form the disk centered on (u,0), radius 1/z.
    # The divergence of (x-u*a²,y)/(2*(a²+x²+y²)) is a²(1+u*x)/(a²+x²+y²)².
    # Its boundary integral times G1/pi gives the acceptance below.
    t = (1.-alpha**2)*z
    r = math.sqrt(alpha**2+t*z)
    live = (t+(t*t+2.*alpha**2)/math.sqrt(t*t+4.*alpha**2))/(z+r)
    return 1.-live


def sample_gloss(z, alpha, count=32768):
    # Deterministic sunflower disk in the shader's visible-normal frame.
    # Integrate *all* events including zeros for reflections below Ng.
    k = np.arange(count)
    radius = np.sqrt((k+.5)/count)
    angle = k*(PI*(3.-math.sqrt(5.)))
    x, y = radius*np.cos(angle), radius*np.sin(angle)
    r = math.sqrt(1.-z*z)
    length = math.hypot(alpha*r, z)
    vx, vz = alpha*r/length, z/length
    y = .5*((1.-vz)*np.sqrt(1.-x*x)+(1.+vz)*y)
    h = np.sqrt(np.maximum(0., 1.-x*x-y*y))
    mx, my, mz = alpha*(vx*h-vz*y), alpha*x, np.maximum(0., vz*h+vx*y)
    zi = 2.*(r*mx+z*mz)*mz/(mx*mx+my*my+mz*mz)-z
    dead = zi <= 0.
    ci = np.maximum(0., zi)
    ri = np.hypot(alpha*np.sqrt(np.maximum(0., 1.-ci*ci)), ci)
    weight = ci*(z+length)/(z*ri+ci*length)
    return dead.mean(), weight.mean()


def views(c, s):
    for k, z in enumerate((.01, .04, .08, .16, .33, .7, 1.)):
        r = math.sqrt(1.-z*z)
        x = [0.] if z == 1. else [-r, r]
        if s and .5*c*z < s*r:
            x.append(.5*c*z/s)
        for j, t in enumerate(x):
            yield (t, math.sqrt(max(0., r*r-t*t)), z), (.36, .64, 1.)[(k+j) % 3]


def turn(o, i, c, s, area, alpha, flux):
    # A one-degree turn in the plane of elevation or along the azimuth.
    # Directional L1 variation, independent of the total (almost flat) flux.
    x, y, z = o
    r = math.hypot(x, y)
    u, v = (x/r, y/r) if r else (1., 0.)
    a, b = math.cos(PI/360.), math.sin(PI/360.)
    worst = np.zeros(2)
    for delta in [(-z*u, -z*v, r), (-v, u, 0.)]:
        p = tuple(a*h+b*d for h, d in zip(o, delta))
        q = tuple(a*h-b*d for h, d in zip(o, delta))
        f0, _, g0 = evaluate(p, i, c, s, alpha, PIGMENT)
        f1, _, g1 = evaluate(q, i, c, s, alpha, PIGMENT)
        diffuse = np.abs((f0-g0)-(f1-g1))/((1.-SPEC)*PIGMENT)
        weight = area/i[2]
        worst = np.maximum(worst, (np.sum(weight*diffuse), np.sum(weight*np.abs(f1-f0))/flux))
    return worst


def audit(order=32):
    stats = dict(order=order, views=0, directions=0)

    def peak(key, x, bound):
        value = float(np.max(x))
        require(math.isfinite(value) and value <= bound, f"{key} = {value} exceeds {bound}")
        stats[key] = max(value, stats.get(key, -math.inf))

    sampled = {}
    for s in (0., 1.e-7, .00001, .04, .16, .45, .8, .94, math.sqrt(1.-.15**2)):
        c = math.sqrt(1.-s*s)
        for o, alpha in views(c, s):
            i, area, space = disk(c, s, order, o)
            geometry = escape(i, area, c, s)
            # The exact mean of q on the projected disk is (s+c-1)/(2c).
            # E[(1-b)(q-m)] is positive by monotonic covariance in z, and
            # bounded by (.5-m) integral_0^WIDTH (1-b)*2z dz and by m.
            m = (s+c-1.)/(2.*c)
            q = s*geometry[1]/c
            defect = np.sum(area*(1.-fade(i[2]))*(q-m))
            cap = min(m, .30*WIDTH**2*(.5-m))
            peak("mean_error", abs(np.sum(area*q)-m), 2.e-12)
            peak("bound_violation", max(-defect, defect-cap, 0.), 2.e-6)
            # Express the normalizer independently using the two return fractions.
            back, forth = geometry[2:]
            scale = c*c/((1.+c+s)*(1.-back*forth)) if s else .5
            raw = returns(o, geometry, c, s)
            amount = min(1., m/1.e-6)*fade(o[2])*fade(i[2])
            ref = (1.+amount*(raw-1.))/(1.+scale*cap)
            law = matte(o, i, c, s)
            peak("bounce_error", abs(ref-law), 2.e-11)
            peak("diffuse_mass", np.sum(area*law), 1.00001)
            f, pdf, gloss = evaluate(o, i, c, s, alpha, PIGMENT)
            rev = evaluate(i, o, c, s, alpha, PIGMENT)[0]
            require(np.all(pdf > 0.) and np.all(f >= gloss) and np.all(gloss >= 0.), "sign")
            peak("reciprocity", abs(f*o[2]-rev*i[2]), 2.e-12)
            peak("pigment_error", abs(f-gloss-PIGMENT*(1.-SPEC)*ref*i[2]), 2.e-12)
            white = evaluate(o, i, c, s, alpha, 1.)[0]
            peak("white", np.sum(area*white/i[2]), 1.00002)
            null = null_probability(o[2], alpha)
            require(0. < null < 1., "null probability")
            # Check the glossy density separately so the small specular
            # mixture coefficient cannot hide an incorrectly normalized PDF.
            glossy_pdf = (pdf-(1.-SPEC)*i[2])/SPEC
            peak("pdf_error", abs(np.sum(space*glossy_pdf)+null-1.), 5.e-5)
            key = o[2], alpha
            if key not in sampled:
                sampled[key] = sample_gloss(*key)
            dead, mean = sampled[key]
            peak("sample_null_error", abs(dead-null), .001)
            peak("sample_gloss_error", abs(mean-np.sum(area*gloss/i[2])/SPEC), .001)
            matte_turn, full_turn = turn(o, i, c, s, area, alpha, np.sum(area*f/i[2]))
            peak("diffuse_turn", matte_turn, .10)
            peak("full_turn", full_turn, .10)
            stats["views"] += 1
            stats["directions"] += len(area)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--order", type=int, choices=[32, 48, 64, 96], default=32)
    args = parser.parse_args()
    print(json.dumps(audit(args.order), indent=2, allow_nan=False))
