"""Comparison shelf, cloth and tabletop objects for the two-panel room."""
import numpy as np
import bpy

from joinery import CLAY, FRAME, OAK, TIN, beam, bench, block, finish, pin
import jug


def turned(name, center, profile, material, sides=144, step=3.5, thrown=False, *, radial_caps=False):
    """A closed section in millimetres, including foot, lip, bore and inner floor."""
    section = jug.spline(profile, step)
    radius, height = section.T[:, :, None]
    # Keep the foot and seating planes flat through the spline's end turns.
    limits = np.asarray(profile)[:, 1]
    height = np.clip(height, limits.min(), limits.max())
    theta = np.arange(sides)[None, :] * (2. * np.pi / sides)
    if thrown:
        lift = jug.ramp(2., 17., height)
        radius = radius + lift * (.62 * np.sin(3. * theta + .012 * height)
                                  + .23 * np.sin(.52 * height + theta))
        height = height + lift * .76 * np.cos(2. * theta + .008 * height)
    xyz = np.stack(np.broadcast_arrays(radius * np.cos(theta), radius * np.sin(theta),
                                       height), axis=-1)
    obj = jug.solid(name, xyz, radial_caps=radial_caps)
    obj.location = center
    return finish(obj, material, smooth=True)


def comparisons():
    # A rack of untextured diffuse standards on the back wall. The four
    # spheres below vary only their microfacet spread, left to right.
    block("Gauge | Back rail", (-.878, 1.961, 1.898), (1.027, .078, .238), FRAME)
    for x, value in zip(np.linspace(-1.272, -.484, 5), (.03, .09, .18, .36, .72)):
        block(f"Grey {int(100 * value):02d}", (x, 1.914, 1.898), (.166, .016, .166),
              ((value,) * 3, .85, 0., None), .002)
    block("Gauge | Shelf", (-.878, 1.849, 1.425), (1.033, .302, .044), OAK, .006)
    for x in (-1.285, -.471):
        beam("Gauge | Bracket", (x, 1.968, 1.15), (x, 1.753, 1.41), .057, .052, OAK)
        pin("Gauge | Fastening", (x, 1.698, 1.425), .0074)
    for x, rough in zip(np.linspace(-1.25, -.506, 4), (.075, .19, .39, .68)):
        turned("Gauge | Seat", (x, 1.841, 1.447),
               [(1, 0), (70, 0), (74, 3), (74, 7), (64, 10), (57, 18),
                (56, 20), (59, 22), (57, 24), (1, 24)], FRAME, 72)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=.103,
                                             location=(x, 1.841, 1.574))
        ball = bpy.context.object
        ball.name = f"Roughness {rough:.3f}"
        finish(ball, ((.18,) * 3, rough, .56, None), smooth=True)


def rosettes(*, artist=False):
    """A carved six-petal boss between the two beads on the table apron."""
    angle = np.arange(96)[None, :] * (2. * np.pi / 96)
    face = np.linspace(28., .75, 21)[:, None]
    petals = np.maximum(0., np.sin(face * np.pi / 29.) - np.abs(np.sin(3. * angle)))
    height = 2.85 + 4.25 * petals
    radius = np.r_[1., 31., 34., 35., 34., 33., 31., 29., face[:, 0]][:, None]
    base = np.array([-.7, -.7, .3, 2., 3., 3.9, 3.9, 2.85])[:, None]
    depth = np.vstack((np.tile(base, (1, 96)), height))
    points = np.stack((radius * np.cos(angle), radius * np.sin(angle), depth), axis=-1)
    for x in (-.69, -.345, 0., .345, .69):
        obj = jug.solid("Trestle | Rosette", points, radial_caps=artist)
        obj.location = (x, .601, .697)
        obj.rotation_euler.x = np.pi * .5
        finish(obj, OAK, grain=0, smooth=True)


def spoon(top):
    # Continuous upper and lower surfaces. Depth vanishes into the neck
    # while the section changes from an oval bowl to a lenticular shaft.
    stations = jug.spline([
        (-63, .8, 30, 0), (-59, 15, 30, 3), (-36, 39, 29, 17),
        (-5, 45, 28, 24.8), (25, 38, 27, 18), (48, 21, 26, 7),
        (63, 11, 25, 1), (75, 9, 24, 0), (96, 8, 21, 0),
        (239, 9, 10, 0), (290, 14, 6, 0), (310, 16, 4.1, 0),
        (319, 12, 3.2, 0), (324, .8, 3.2, 0)], 3.)
    x, width, edge, drop = stations.T[:, :, None]
    angle = np.arange(48)[None, :] * (2. * np.pi / 48)
    s = np.sin(angle)
    y = width * np.cos(angle)
    z = np.maximum(3.2, edge - np.maximum(0., drop) * s ** 2) + 3.2 * s
    obj = jug.solid("Maple | Spoon", np.stack(np.broadcast_arrays(x, y, z), axis=-1))
    obj.location = (.763, .853, top)
    obj.rotation_euler.z = -.36
    finish(obj, ((.419, .235, .109), .51, .032, "timber"), grain=0, smooth=True)


def runner(top, *, artist=False):
    # Work in the flat pattern so warp length and woven bands continue
    # uninterrupted round the eased front of the table and down the drop.
    width = .603
    u, s = np.meshgrid(np.linspace(0., width, 161), np.linspace(-.399, .922, 232))
    r = .028
    turn = np.clip(s / r, 0., .5 * np.pi)
    advance = np.maximum(s - .5 * np.pi * r, 0.)
    hanging = np.minimum(s, 0.)
    base = jug.ramp(-.01, -.39, s)
    wave = 2. * np.pi * (u * 6.8 + .13 * np.sin(19. * u + 3. * s))
    folds = .5 + .5 * np.cos(wave)
    ripple = .0018 * np.sin(84. * u + 6. * s) + .0011 * np.cos(37. * s + 42. * u)
    ridge = .019 * folds ** 2 + .011 * np.sin(wave * .91 + 1.)
    relief = .005 + ripple + (1. - base) * .004 * folds + base * ridge
    x = -1.419 + u + .012 * np.sin(5. * s) + .003 * np.cos(15. * s + 6. * u)
    y = .5355 + advance - (r + relief) * np.cos(turn)
    z = top - r + hanging + (r + relief) * np.sin(turn)
    z += base * (.019 * np.sin(16. * u) - .021 * u + .005 * np.cos(wave))
    xyz = np.stack((x, y, z), axis=-1).reshape(-1, 3)
    index = np.arange(len(xyz)).reshape(u.shape)
    i = index[:-1, :-1].ravel()
    n = len(u[0])
    faces = np.column_stack((i, i + 1, i + n + 1, i + n))
    obj = bench.mesh("Wool | Indigo runner", xyz.tolist(), faces.tolist())
    blue, ochre = np.array([.028, .098, .128]), np.array([.674, .423, .161])
    finish(obj, (blue, .91, .018, "wool"), smooth=True)
    # Double selvedge, paired horizontal wefts and a stepped lozenge.
    side = np.minimum(u, width - u)
    across = np.abs(s + .325)
    motif = np.abs(np.abs((u / .044) % 1. - .5) + across / .047 - .49)
    braid = ((np.abs(side - .026) < .007) | (np.abs(side - .047) < .0032)
             | (np.abs(across - .037) < .006) | (np.abs(across - .051) < .0027)
             | ((motif < .113) & (side > .05)))
    colour = np.where(braid[..., None], ochre, blue)
    colour *= (1. + .068 * np.cos(107. * u + 10. * s))[..., None]
    rgba = np.column_stack((colour.reshape(-1, 3), np.full(len(xyz), .018)))
    attr = obj.data.color_attributes.new(name="surface", type='FLOAT_COLOR', domain='POINT')
    attr.data.foreach_set("color", rgba.astype("f").ravel())
    uv = np.stack((u, s), axis=-1).reshape(-1, 2)
    layer = obj.data.uv_layers.new(name="Warp and weft in metres")
    layer.data.foreach_set("uv", uv[faces.ravel()].astype("f").ravel())
    hem = obj.modifiers.new("Woven thickness", "SOLIDIFY")
    hem.thickness = .002
    if artist:
        obj["mapped_hem"] = True


def still_life(top, *, artist=False):
    runner(top, artist=artist)
    spoon(top)
    # Reuse the village's authored J01 section and pressed strap. Retain
    # the point-domain firing colours and the separate glazed shoulder.
    vessel, = jug.build(artist=artist)
    vessel.name = "J01 | Ewer"
    vessel.rotation_euler.z = -.34
    vessel.location = (-.492, 1.023, top)
    vessel.scale = (1.14,) * 3
    dish = turned("Clay | Slipware dish", (.324, .829, top),
                  [(2, 6), (68, 5), (76, 0), (87, 0), (92, 5), (90, 11), (113, 18),
                   (147, 31), (178, 51), (201, 76), (209, 93), (213, 97), (211, 103),
                   (205, 106), (198, 102), (194, 90), (181, 70), (154, 51), (130, 40),
                   (78, 25), (44, 21), (2, 21)], CLAY, 208, 2.5, True)
    p = np.empty((len(dish.data.vertices), 3), "f")
    dish.data.vertices.foreach_get("co", p.ravel())
    x, y, z = p.T
    a = np.arctan2(y, x)
    slip = (np.abs(z - .068 - .009 * np.sin(21. * a)) < .0038) | (np.abs(z - .093) < .003)
    rgb = np.where(slip[:, None], [.736, .544, .306], CLAY[0])
    attr = dish.data.color_attributes.new(name="surface", type="FLOAT_COLOR", domain="POINT")
    rgba = np.column_stack((rgb, np.full(len(rgb), CLAY[2])))
    attr.data.foreach_set("color", rgba.astype("f").ravel())
    turned("Pewter | Beaker", (.018, 1.201, top),
           [(1, 6), (50, 6), (54, 0), (61, 0), (64, 3), (64, 6), (60, 9), (57, 17),
            (58, 21), (59, 23), (58, 25), (57, 26), (68, 140), (71, 143), (71, 146),
            (69, 147), (70, 158), (74, 164), (73, 167), (70, 168), (67, 165),
            (53, 25), (47, 15), (1, 15)], TIN)
    turned("Clay | Storage jar", (1.023, 1.205, top),
           [(1, 4), (85, 4), (96, 0), (105, 0), (111, 9), (109, 21), (139, 56),
            (156, 100), (158, 152), (145, 198), (117, 229), (96, 239), (94, 244),
            (98, 256), (108, 261), (109, 274), (104, 281), (95, 281), (89, 274),
            (83, 245), (92, 233), (131, 196), (146, 148), (145, 100), (112, 46),
            (92, 25), (78, 18), (1, 18)], ((.21, .102, .045), .74, .021, "clay"),
           192, 3., True, radial_caps=artist)
    turned("Oak | Turned lid", (1.023, 1.205, top + .282),
           [(1, -6), (80, -6), (82, -1), (103, 0), (106, 4), (104, 8), (95, 12),
            (43, 25), (21, 26), (16, 35), (24, 43), (23, 50), (16, 55), (1, 56)], OAK)
