"""Reversible grading trials for one shared oven, in local metres east/north/up.

Both locations, the footprint, levels and access are hypotheses. W1 pp. 316
and 342 do not give the position of a working oven. The controlled option
overlaps a terrace occupied by much later farm buildings on W7.
"""
import numpy as np

import holding_oven_apron as apron
from holding_fields import Fields, _REFINEMENT, _retile
from holding_routes import Routed, _blend, _box, _noise, _smooth, _tint


SITES = {"common": (14., -55., -6.76), "controlled": (-8., -127., -11.72)}


def _patches(ground, x0, y0):
    """Spend the extra vertices on the working floor and its earth banks."""
    prior = _REFINEMENT if isinstance(ground, Fields) else {}
    result = dict(prior)

    def local(pitch, x, y):
        radius = {.125: 1.25, .25: 3.75, .50: 6.5}[pitch]
        area = ((x > x0-12.-radius) & (x < x0+3.+radius) &
                (abs(y-y0) < 3.5+radius))
        if pitch in prior:
            area |= prior[pitch][1](pitch, x, y)
        return area

    for pitch, right in ((.125, 24.), (.25, 28.), (.50, 32.)):
        left, east, south, north = prior[pitch][0] if pitch in prior else (-10., 0., 0., 0.)
        result[pitch] = ((left, max(right, east), south, north), local)
    return result


def _grade(g, old, x, y, z, trial):
    x0, y0, level = SITES[trial]
    ids = np.flatnonzero((x > x0-23.) & (x < x0+11.) & (abs(y-y0) < 10.))
    u, v = x[ids]-x0, y[ids]-y0
    # The route runs south at both candidate sites. Its signed transverse
    # distance is positive on the oven side. The opposite hillside and the
    # wheel beds retain the routed grade and vegetation.
    station, lane, _ = old.road.project(x[ids], y[ids])
    pad = _box(u, v, -3., 3., -3.5, 3.5)
    mouth = _box(u, v, -3.65, -2.98, -1.14, 1.14)
    court = _box(u, v, -10., -3., -2.5, 2.5)
    # The queue crosses the slope. Ease both ends before joining the lane
    # and preserve the sill under the first step west of the work floor.
    rise = .33 if trial == "common" else .13
    chip = _noise((u-v)*2.5, (u+v)*2.5, 21)
    tuft = _noise((u+v)/1.07, (u-v)/1.07, 35)
    grind = _noise(.87*u, 5.4*v, 18)
    flow = _smooth(-3.65, -9.35, u)
    path = _smooth(1.58, .67, abs(v+.10*tuft))*_smooth(-8.5, -9.66, u)
    throat = _smooth(3.9, 5.4, lane)
    approach = _smooth(1.4, 2.14, lane)*path
    use = np.maximum(_smooth(3.10, .05, court), .52*path)*throat
    step = _smooth(.05, .74, np.minimum(pad, mouth))
    worn = _smooth(1.04, .26, np.minimum(court, pad)+.136*tuft+.05*chip)
    worn = np.maximum(worn, _smooth(.99, 1.49, lane)*path)
    # Retain the old ruts and shoulder. The door and floor are level. The
    # upslope cut and downslope fill are allowed different widths.
    flat = _smooth(np.where(u > 0., 5.3, 3.55), .2, np.minimum(pad, mouth))
    target = level+2.*rise*flow+step*(.011*tuft+.006*chip-.014*grind)
    earth = level+step*(-.043+.01*tuft+.009*chip)
    grade = _blend(z[ids], earth, flat)
    grade = _blend(grade, target, use)
    # Leave both wheel beds intact. Take the measured edge height for the
    # short approach, avoiding a depression where the toes meet the lane.
    start = old.lane_x(y0)+1.69
    inlet = _blend(old.height(start, y0), level+2.*rise, _smooth(start, x0-9.35, x[ids]))
    inlet += .006*tuft+.004*chip-.006*grind
    grade = _blend(grade, inlet, approach)
    pressed, ash, chalk, fringe, relief = apron.traffic(u, v, lane, step, tuft, chip, grind)
    source = np.where((pad == 0.) | (mouth == 0.), level, grade+relief)
    z[ids] = source
    interior = _smooth(.16, .015, pad)
    soot = _smooth(1.73, .15, np.hypot(u+3.16, 1.34*v))
    soil = _tint((.141, .091, .041), (.252, .186, .109),
                 np.clip(.48+.21*tuft+.25*chip+.083*grind, 0., 1.))
    soil = _tint(soil, (.159, .109, .058), .56*interior)
    soil = _tint(soil, (.054, .040, .029), .48*soot)
    glare = .012+.008*interior+.004*approach
    roughness = .799-.078*interior+.052*chip-.039*path
    surface = np.column_stack((soil, glare, roughness))
    surface = apron.earth(surface, pressed, ash, chalk)
    base = g.surface[ids]
    apron.lane(base, station, lane, x[ids], y[ids], v, chip)
    g.surface[ids] = _tint(base, surface, worn*(1.-.79*fringe))
    g._cover[ids] *= 1.-np.maximum(worn, _smooth(.93, .12, np.minimum(court, pad)))
    g.sward[ids] *= 1.-worn*(1.-.79*fringe)


def apply(ground, trial):
    """Call after route and optional fields, before terrain or oven creation."""
    if not isinstance(ground, Routed) or "oven_trial" in vars(ground):
        raise ValueError("Choose one optional oven location per routed terrain")
    if trial not in SITES:
        raise ValueError("Choose common or controlled")
    result = object.__new__(type(ground))
    result.__dict__.update(vars(ground))
    result.oven_trial = trial
    x0, y0, _ = SITES[trial]
    x, y, z = _retile(result, ground, _patches(ground, x0, y0))
    _grade(result, ground, x, y, z, trial)
    for level in result.levels:
        centres = level.centre
        use = (abs(x[centres]-x0) < 32.) & (abs(y[centres]-y0) < 19.)
        for field in (z, result.surface, result._cover, result.sward):
            field[centres[use]] = field[level.diagonal[use]].mean(1)
    result.xyz = np.column_stack((x, y, z)).astype("f")
    return result
