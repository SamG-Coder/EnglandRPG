"""Work surface, tool cuts and the rubbed edges of the portable trough."""
import numpy as np

from aperture_craft import colour, mix, noise, ramp, section, sin, cos


def board(g, centre, length, breadth, thickness, key, tint):
    """Keep the bearing area flat. Dress only the shoulders and exposed ends."""
    profile = section(breadth, thickness, .0062, 43, 6, segments=4)
    v, h = profile.T
    t = np.r_[-.50, -.499, -.496, np.linspace(-.488, .487, 81), .495, .499, .50][:, None]
    face = ramp(h, .21*thickness, .491*thickness)
    shoulder = ramp(abs(v), .404*breadth, .489*breadth)
    end = ramp(abs(t), .475, .499)
    u = t*length+centre[0]
    broad = noise(u*7.1, v*16.+sin(12.*u)*.21, key)
    iron = noise(u*21.31, v*56.4+.431*broad, key+3)
    rough = noise(u*46.31, v*107., key+4)
    # Old knocks on the working edge and a short shake breaking the end.
    chip = ramp(-iron+.63*rough, .261, .923)*shoulder
    shake = ramp(abs(v-.112+.022*sin(14.*u)+.007*rough), .0094, .002)*ramp(t, .359, .50)
    cut = ramp(abs(t), .43, .50)*ramp(rough-.37*broad, .36, .82)
    x = u+end*(.0021*sin(72*v+key)-.0046*chip)-.012*shake*end
    y = v+shoulder*(.0021*broad+.0011*sin(37.*u))-np.sign(v)*.003*chip
    z = h-.0024*chip-.0031*end*face-.0029*cut*face-.0038*shake*face
    xyz = np.stack((x, y, z), axis=-1)+[0., centre[1], centre[2]]
    scar = np.zeros_like(x)
    for i, (x0, y0, rake) in enumerate(((-.374, .143, .41), (-.181, .194, -.087),
                                        (.232, .19, -.309), (.26, .181, -.27))):
        d = u-x0+(v-y0)*rake+.002*rough
        scar += np.exp(-np.square(d/.0051)-np.square((v-y0)/.044))
    # Dark damp wood around the working area, an incomplete mark where
    # the hoop was knocked against the board, flour rubbed into the grain.
    work = np.hypot(u*.51, v)+.023*broad+.016*iron
    halo = ramp(work, .262, .111)
    trace = abs(np.hypot(u+.538, v-.041)-.128+.005*rough)
    trace = ramp(trace, .012, .0011)*ramp(iron+.51*broad, -.824, .109)
    meal = ramp(rough+.321*iron, .231, .772)*ramp(work, .273, .116)*face
    gain = (.936+.138*broad+.118*iron+.081*rough-.217*halo-.241*end-
            .214*chip-.434*shake-.377*trace-.22*scar)
    wood = colour(tint, gain*(.827+.17*face))
    washed = mix(wood, [.42, .29, .157], .311*meal)
    g.grid(xyz, washed, .017+.012*face, .79-.183*face+.083*rough+.09*meal,
           around=True, caps=True)


def carved(x, y, z, h, inside, side, wear, tint, gouge, rim, alder):
    """Uneven wet meal line, knife scars and the shallow heel of the adze."""
    # A darkened end where the palm turns the vessel, rubbed smooth
    # over the outer lip. Several overlapping cuts remain in the hollow.
    broad = noise(12.73*x, 9.829*y+15.13*h, 194)
    fibre = noise(31.491*x+.282*broad, 119.*y+71.15*h, 1238)
    knot_r = np.hypot((x+.216)/.021, (y+.109)/.012)
    eye = ramp(knot_r+.19*gouge, 1.306, .218)*rim
    return_cut = np.zeros_like(x)
    cut_edge = np.zeros_like(x)
    rng = np.random.default_rng(40471)
    for i in range(42):
        a, b = rng.uniform(-.21, .21), rng.uniform(.039, .119)
        width, reach = rng.uniform(.011, .032), rng.uniform(.018, .049)
        dx = (x-a+(.086+.141*sin(i))*(h-b))/width
        dz = (h-b)/reach
        q = np.hypot(dx, dz)+.034*fibre
        hit = ramp((-1.)**i*y, .087, .126)
        return_cut += ramp(q, 1., .173)*hit
        cut_edge += ramp(abs(q-.86), .196, .039)*hit
    bowl = ramp(h, .023, .046)*ramp(h, .141, .121)
    cut = (return_cut-.351*cut_edge)*bowl
    y += np.sign(y)*cut*np.where(inside, .00149, -.000823)*side
    # Chips on the bearer-facing rim, clear of both hand positions.
    lip = ramp(y, .129, .153)*rim
    chip = np.zeros_like(x)
    for a, w, size in ((-.187, .0098, .0049), (-.207, .011, .0021),
                       (-.067, .0168, .0014), (.241, .0073, .0029)):
        chip += size*ramp(abs(x-a+.0011*fibre), w, .002)
    z -= chip*lip+.00044*eye
    scar = np.zeros_like(x)
    for x0, y0, r in ((-.308, .048, .35), (-.319, .051, .38),
                      (.329, .026, -.17), (-.247, -.122, -.48)):
        t = y-y0
        mark = x-x0+.00055*gouge+r*t
        scar += ramp(abs(mark), .0022, .00063)*ramp(abs(t), .04, .0062)
    z -= .00067*scar*rim
    # The bottom stays level against the kneaded dough.
    soak = ramp(h+.014*fibre+.019*broad, .101, .058)*inside
    caked = ramp(abs(h-.089-.019*sin(23.*x)-.014*broad-.004*fibre), .019, .003)
    caked *= ramp(fibre+.31*gouge, -.244, .483)*inside
    pulled = ramp(abs(x+.204+.227*y), .082, .024)*rim
    powder = ramp(.651*gouge+.426*fibre+.38*broad, .22, .757)
    powder *= rim*(.971*pulled+.487*ramp(y, .106, .139))+.249*inside
    polish = wear*(.797-.348*gouge)+.124*rim
    shade = (1.+.231*broad+.122*fibre-.318*soak-.323*polish-.489*eye-
             .356*scar*rim-.062*cut-.127*bowl*cut_edge)
    rgb = colour(alder, tint*shade)
    rgb = mix(rgb, [.498, .363, .201], .491*caked+.584*powder)
    gloss = .014+.058*polish+.011*soak-.007*powder
    rough = .716+.079*gouge-.264*polish-.081*soak+.162*powder
    return np.stack((x, y, z), axis=2), rgb, gloss, rough
