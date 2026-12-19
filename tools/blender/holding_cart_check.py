"""CPU-only clearance and geometry checks on a laden cart. Run via BlenderCLI."""
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_cart
import holding_cart_path as cart_path
import holding_loam
import holding_yard
from holding_cart_frame import CENTRE, Park, RADIUS, TRACK
from holding_ground import Ground
from holding_yard_check import array, check, geometry, routes, seated


def exit_curve():
    """Two equal tangent arcs followed by a straight run through the opening."""
    end = np.array([-2.36, -10.30])
    dx, dy = end-CENTRE
    radius = (dx*dx+dy*dy)/(4.*dy)
    angle = 2.*np.arctan2(dy, dx)
    phi = np.linspace(0., angle, 301)
    delta = radius*np.stack((np.sin(phi), 1.-np.cos(phi)), axis=1)
    straight = np.linspace(end, [1.88, -10.3], 307)
    positions = np.vstack((CENTRE+delta, end-delta[-2::-1], straight[1:]))
    heading = np.r_[phi, phi[-2::-1], np.zeros(len(straight)-1)]
    return positions, heading, radius


def sweep(park, parts, boxes):
    """Conservative four-axis separation for the cart, each section independently.

    We remove the prop and chocks first. Sweeping an entire wheel envelope also
    includes rotation of each spoke, rim segment and nail about its own axis.
    """
    centres, heading, radius = exit_curve()
    c, s = np.cos(heading)[:, None], np.sin(heading)[:, None]
    rects = np.asarray(boxes+[[-17.75, -7.45, -3.6, -1.6]])
    bx, by = ((rects[:, :2]+rects[:, 2:])*.5).T
    wx, wy = ((rects[:, 2:]-rects[:, :2])*.5).T
    result = np.inf
    for j, (xyz, _) in enumerate(parts):
        if j == 10:
            continue
        coords = (xyz-park.centre) @ park.rotation.T
        lo, hi = coords[:, :2].min(0), coords[:, :2].max(0)
        if j in (2, 3, 4, 5):
            lo[0], hi[0] = -.67, .67
        x, y = (hi+lo)*.5
        a, b = (hi-lo)*.5
        # A side allowance for the measured lean and small slope changes.
        b += .13
        dx = bx-centres[:, :1]-c*x+s*y
        dy = by-centres[:, 1:]-s*x-c*y
        separation = np.maximum.reduce([
            abs(dx)-wx-abs(c)*a-abs(s)*b,
            abs(dy)-wy-abs(c)*b-abs(s)*a,
            abs(dx*c+dy*s)-a-abs(c)*wx-abs(s)*wy,
            abs(dy*c-dx*s)-b-abs(s)*wx-abs(c)*wy])
        result = min(result, separation.min())
    # Even the furthest end moves < 30 mm between adjacent samples.
    speed = (np.linalg.norm(np.diff(centres, axis=0), axis=1)+
             3.6*abs(np.diff(heading)))
    check(speed.max() < .03, "Under-sampled cart exit")
    check(result > .03, "South yard exit obstructed")
    return radius, result-.03


def breakover(ground, park, parts):
    """Sample the lower hull between the two tracks with the shafts held level.

    Fit a rigid roll through the projected tyre bottoms at each point on the
    exit. Retain the lowest vertex in 75 mm plan cells over the actual body,
    axle and shafts. The wheels are contact geometry. The rest stays behind.
    """
    centres, heading, _ = exit_curve()
    c, s = np.cos(heading)[:, None], np.sin(heading)[:, None]
    x0, y0 = centres[:, :1], centres[:, 1:]
    track = np.array([-.5, .5])*TRACK
    tilt = np.zeros_like(c)
    for _ in range(7):
        dy = track*np.cos(tilt)+RADIUS*np.sin(tilt)
        z = ground.height(x0-s*dy, y0+c*dy)
        required = z-track*np.sin(tilt)+RADIUS*np.cos(tilt)
        tilt += (required[:, 1:]-required[:, :1])/TRACK
    check(abs(required[:, 1]-required[:, 0]).max() < .001, "Uneven wheel support")
    height = required.mean(axis=1)[:, None]
    body = np.vstack([parts[j][0] for j in (0, 1, 6, 7, 8, 9, 12)])
    local = (body-park.centre) @ park.rotation.T
    local = local[np.argsort(local[:, 2])]
    _, keep = np.unique(np.floor(local[:, :2]/.075), axis=0, return_index=True)
    u, v, w = local[keep].T
    side = v*np.cos(tilt)-w*np.sin(tilt)
    h = height+v*np.sin(tilt)+w*np.cos(tilt)
    gap = h-ground.height(x0+u*c-side*s, y0+u*s+side*c)
    check(gap.min() > .1, "Body or shaft grounding on departure")
    return gap.min(), np.degrees(abs(tilt).max()), dy


def turn_wear(ground, offset):
    """Compare the marks with both actual contacts in the independent sweep."""
    centre, phi, _ = exit_curve()
    c, s = np.cos(phi)[:,None], np.sin(phi)[:,None]
    x, y = centre[:,:1]-s*offset, centre[:,1:]+c*offset
    station, side = cart_path.project(x,y)
    _, gap = cart_path.treads(ground,station,side)
    curved = station[:,0] <= cart_path.LENGTH+1.e-6
    error = np.max(abs(gap[curved]))
    check(np.max(abs(np.diff(station,axis=1))) < 1.e-8, "Separated wheel stations")
    check(error < .001, "Projected marks miss the loaded wheels")
    contact = ground.height(x,y)
    holding_loam.finish(ground)
    check(np.array_equal(contact,ground.height(x,y)), "Changed cart support")

    def sample(field, distance):
        return ground._lookup(x-s*distance,y+c*distance,field)[curved]

    check(sample(ground.sward,.0).max() < .25, "Grass across a wheel line")
    # The older chips and scuffs break the dark tread intermittently. Check
    # the run as a whole, including both shoulders on each side of the cart.
    pigment = ground.surface[:,1]
    lip = (sample(pigment,-.282)+sample(pigment,.282))*.5
    contrast = 1.-sample(pigment,.0)/lip
    median = np.median(contrast,axis=0)
    check(np.all((median > .12) & (median < .58)), "Missing or excessive wheel stain")
    check((contrast < .10).any(axis=0).all(), "Unbroken stripes in the turn")
    print("Turn", int(curved.sum()), "axle stations, peak miss", round(error*1000.,3),
          "mm, median contrast", np.round(median,3))


def main():
    bench.reset()
    ground = Ground()
    boxes = holding_yard.make(ground)
    before = set(bpy.context.scene.objects)
    barriers = holding_cart.make(ground)
    routes(boxes+barriers)
    objects = [obj for obj in bpy.context.scene.objects if obj not in before]
    check(len(objects) == 14 and "removable shaft rest" in objects[10].name,
          "Cart grouping has changed")
    parts = [geometry(obj) for obj in objects]
    park = Park(ground)
    # Old iron should never inherit timber grain on the strakes or linchpins.
    for j in (1, 3, 5):
        material = array(objects[j].data.attributes['holding_surface'].data, 'vector', 3)
        check((material[:, 2] == 5.).all(), "Missing iron finish")
    for j, sign in ((3, -1.), (5, 1.)):
        p = parts[j][0]
        h = (p[:, 2]-ground.height(p[:, 0], p[:, 1])).min()
        check(-.004 < h < .001, f"Tread at {h*1000:.2f} mm from terrain")
        local = (p-park.centre) @ park.rotation.T
        tread = local[np.linalg.norm(local[:, [0, 2]], axis=1) > .66]
        check(abs(tread[:, 1].mean()-sign*.5*TRACK) < .003, "Wheel track changed")
    for j in (6, 7, 8, 9, 11, 12, 13):
        # The outer nave shoulder ends below the bolsters. Above that, reserve
        # the whole rotating annulus of the two wheels, including wooden pegs.
        coords = (parts[j][0]-park.centre) @ park.rotation.T
        r = np.linalg.norm(coords[:, [0, 2]], axis=1)
        check((abs(coords[r < .67, 1]) < .69).all(), "Body cuts into wheel")
    grain = array(objects[11].data.attributes["holding_surface"].data, "vector", 3)
    check(np.sum((grain[:, 2] == 22.) & (grain[:, :2] == 0.).all(axis=1)) == 9,
          "Missing cut face on a bundle")
    count = seated(ground, parts)
    radius, margin = sweep(park, parts, boxes)
    clear, tilt, offset = breakover(ground, park, parts)
    turn_wear(ground, offset)
    print(f"Loaded departure, {clear:.3f} m lower hull sample, {tilt:.2f} degrees peak roll")
    print(f"CART PASS  {sum(len(f) for _, f in parts)} triangles, "
          f"{len(barriers)} barriers, {count} supported sections, "
          f"{radius:.2f} m radius, {margin:.3f} m horizontal clearance")


if __name__ == "__main__":
    main()
