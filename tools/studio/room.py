"""Build the two-panel laboratory with BlenderCLI.

    blender.exe tools/studio/room.py out/room_lab/v5
    blender.exe tools/studio/room.py out/room_lab/v4 --control

Use room.json for the native camera, materials and both light rectangles.
The editable Blender scene retains the geometry and base material swatches.
The bind pose is open. Set rigid to one to cover the west aperture. The
hearth room adds a separate prop channel for sliding the jug on the table.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from joinery import FRAME, LIME, OAK, beam, bench, block, export, pin
from samples import comparisons, rosettes, still_life


EYE = (.14, -2.22, 1.44)
AIM = (0., 1.10, 1.12)
FOV = 56.
LIGHT = ((-3.45, -.95, 2.44), (0., .018, 0.), (0., 0., .155), (2850., 1830., 1080.))
FILL = ((1.73, -1.20, 2.05), (-.33, -.49, 0.), (0., 0., .58), (1.50, 2.35, 3.50))
TRACK = dict(eye_end=(-.42, -1.84, 1.32), aim_end=(.08, 1.04, 1.17),
             light_delta=(0., .72, -.34), power_end=1.)
SHUTTER = dict(pivot=(0., 0., 0.), axis=(0., 0., 1.), degrees=0.,
               translation=(0., 1.805, 0.))
PORTAL = dict(center=(-2.16, .185, 1.895), half_size=(.745, .745), thickness=.12)
BENCH = .83
PROP = dict(pivot=(0., 0., 0.), axis=(0., 0., 1.), degrees=0.,
            translation=(.23, .19, 0.), channel="prop")
WIDE = dict(eye=(.36, -2.46, 1.39), aim=(.70, 1.15, 1.07), fov=74.)
WIDE_TRACK = dict(TRACK, eye_end=(-.20, -2.15, 1.29), aim_end=(.53, 1.12, 1.03))


def chamber(control):
    # Seat the shell below the joints between the rounded floorboards.
    extra = 0. if control else 1.55
    recess = 0. if control else .10
    cut = 0. if control else .46
    block("Lime | Rear receiver", (-.5 * cut, 2.06, 1.46), (4.44 - cut, .12, 3.08), LIME, 0.)
    block("Lime | East", (2.16 + extra, -.35 + .5 * recess, 1.46),
          (.12, 4.72 + recess, 3.08), LIME, 0.)
    block("Lime | South", (.5 * extra, -2.76, 1.46), (4.44 + extra, .12, 3.08), LIME, 0.)
    block("Lime | Ceiling", (.5 * extra, -.35 + .5 * recess, 3.06),
          (4.44 + extra, 4.94 + recess, .12), LIME, 0.)
    # Four solid reveals around a genuinely open wall. Both faces agree
    # with the rectangular sampling proposal, including its thickness.
    for label, lo, hi, sill, head in (("Jamb A", -2.71, -.56, -.08, 3.),
                                      ("Jamb B", .93, 2.01, -.08, 3.),
                                      ("Sill", -.56, .93, -.08, 1.15),
                                      ("Head", -.56, .93, 2.64, 3.)):
        block("Lime | " + label, (-2.16, .5 * (lo + hi), .5 * (sill + head)),
              (.12, hi - lo, head - sill), LIME, 0.)
    # Thin oak bars leave a broad area of plain plaster between shadows.
    for y in (-.170, -.071, .052, .152):
        block("Window | Upright", (-2.158, y, 1.895), (.024, .024, 1.49), FRAME, .0018)
    # Seat the blade flush with the outer reveal. A gap lets indirect
    # paths reach the lit exterior wall around the closed panel's edges.
    block("Shutter", (-2.2465, -1.62, 1.895), (.053, 1.87, 1.87), FRAME, .004, grain=2)
    block("Floor | Underside", (.5 * extra, -.35 + .5 * recess, -.079),
          (4.2 + extra, 4.7 + recess, .06), FRAME, 0.)
    for i in range(20 if control else 27):
        block("Floor | Adzed oak", ((i - 9.5) * .21, -.35, -.025), (.2083, 4.7, .05),
              OAK, .0024, scale=.64 + .082 * np.sin(i * 8.9))
    for x in (-1.855, -.285, 1.855 if control else 1.577):
        block("Frame | Upright", (x, 1.924, 1.5), (.125, .152, 3.), FRAME, .008)
        for z in (.22, .291, 2.125, 2.186):
            pin("Frame | Oak peg", (x, 1.848, z), .012, OAK)
    for z in (.245, 2.155):
        block("Frame | Tie", (-.5 * cut, 1.94, z), (4.2 - cut, .12, .14), FRAME, .006)
    beam("Frame | Left brace", (-1.84, 1.934, 1.51), (-1.55, 1.934, 2.133), .109, .119)
    beam("Frame | Right brace", (1.84 if control else 1.575, 1.934, 1.39),
         (1.25 if control else 1.085, 1.934, 2.133), .109, .119)
    for x in (-1.856, 1.856 if control else 1.577):
        block("Frame | Foot", (x, 1.9, .395), (.157, .126, .076), FRAME)


def table(*, artist=False):
    for i in range(4):
        block("Trestle | Plank", (0., .654 + i * .238, BENCH - .031),
              (3.14, .237, .062), OAK, .004, scale=1.11 + .055 * np.cos(i * 5.))
    for x in (-1.23, 1.23):
        block("Trestle | Saddle", (x, 1.011, .718), (.159, .925, .1), FRAME, .005)
        for y, flare in ((.689, -.073), (1.333, .073)):
            beam("Trestle | Leg", (x, y + flare, .009), (x, y, .714),
                 .12, .12, OAK, .009)
            for z in (.11, .625):
                block("Trestle | Collar", (x, y + flare * (1. - z / .714), z),
                      (.137, .14, .046), FRAME)
        block("Trestle | Foot rail", (x, 1.011, .16), (.098, .842, .104), OAK)
        for y in (.59, .756, .918, 1.096, 1.272, 1.43):
            peg = pin("Trestle | Top peg", (x, y, BENCH), .0075, FRAME)
            peg.rotation_euler.x = np.pi * .5
    block("Trestle | Stretcher", (0., 1.011, .16), (2.76, .089, .113), OAK)
    block("Trestle | Apron", (0., .633, .695), (2.303, .064, .142), FRAME)
    for z in (.636, .653, .741):
        block("Trestle | Moulding", (0., .599, z), (2.304, .014, .013), OAK, .006)
    rosettes(artist=artist)
    for x in (-1.23, 1.23):
        pin("Trestle | Wedge", (x, .548, .716), .018, OAK)


def build(directory, control):
    directory.mkdir(parents=True, exist_ok=True)
    stem = directory / "room"
    scene = bench.reset()
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.resolution_percentage = 100
    scene.render.use_file_extension = True
    scene.render.fps = 60
    chamber(control)
    table(artist=not control)
    comparisons()
    still_life(BENCH, artist=not control)
    if control:
        data = bench.setup_view(EYE, AIM, FOV, LIGHT)
    else:
        from fireplace import masonry
        fires = masonry()
        data = bench.setup_view(**WIDE, light=LIGHT)
        data["fires"] = fires
    bench.rect("Fill", *FILL, emitter=True)["emitter"] = 2
    data.update(fill=FILL, portal=PORTAL, track=TRACK if control else WIDE_TRACK)
    bpy.context.view_layer.update()
    export(stem, data, SHUTTER, None if control else PROP)
    stem.with_suffix(".json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(stem.with_suffix(".blend")), compress=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--control", action="store_true", help="export the original two-panel room")
    args = parser.parse_args()
    build(args.directory.resolve(), args.control)
