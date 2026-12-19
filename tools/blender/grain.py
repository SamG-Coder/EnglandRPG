"""Aperture material study with optional fruit placement. Run using BlenderCLI."""

import argparse
from math import radians, tan
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aperture
import bench
from aperture_views import GRAIN as DETAILS
from grain_transfer import Transfer

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/"fixtures"/"aperture"/"aperture"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs='?')
    parser.add_argument('--seat-fruit', action='store_true',
                        help='export the optional three-apple placement to out/seated')
    parser.add_argument('--round-upright', action='store_true',
                        help='refine the 9 mm corners of the nearest post on a seated copy')
    parser.add_argument('--size', type=int, default=512)
    parser.add_argument('--samples', type=int, default=0)
    parser.add_argument('--seed', type=int, default=37)
    parser.add_argument('--cpu', action='store_true')
    parser.add_argument('--exposure', type=float, default=.65)
    parser.add_argument('--tag', help='stem for rendered images only')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--control', action='store_true', help='render the frozen vertex materials')
    source.add_argument('--packed', action='store_true', help='reopen the packed grain variant')
    source.add_argument('--preview', action='store_true', help='build new surfaces without saving a model')
    views = parser.add_mutually_exclusive_group()
    views.add_argument('--phases', type=float, nargs='+', default=[0., .5, 1.])
    views.add_argument('--inspect', nargs='+', choices=DETAILS)
    parser.add_argument('--no-bump-correction', action='store_true',
                        help='diagnostic uncorrected Cycles glossy normals after export')
    parser.add_argument('--zero-upright-offset', action='store_true',
                        help='diagnose the rear view with no Cycles geometry offset on the upright')
    args = parser.parse_args()
    if args.size < 1 or args.samples < 0 or any(not 0 <= t <= 1 for t in args.phases):
        parser.error("Positive image size, non-negative samples and phases in [0,1] required")
    variant = "rounded" if args.round_upright else ("seated" if args.seat_fruit else "grain")
    folder = (args.directory or ROOT/"out"/variant).resolve()
    if args.round_upright and (not args.seat_fruit or folder == (ROOT/"out"/"seated").resolve()):
        parser.error("Use --round-upright with --seat-fruit and a separate output directory")
    if args.seat_fruit:
        if args.control or args.packed or args.preview:
            parser.error("Use --seat-fruit when exporting a fresh copy")
        if folder == (ROOT/"out"/"grain").resolve() or folder.is_relative_to((ROOT/"fixtures").resolve()):
            parser.error("Use a separate directory for the seated variant")
    if args.zero_upright_offset:
        if not (args.packed and args.inspect == ['rear'] and args.tag and args.samples
                and not args.no_bump_correction):
            parser.error("Use --packed --inspect rear, positive samples and a fresh --tag")
        if any((folder/(args.tag+"-rear."+ext)).exists() for ext in ("pfm", "exr", "png")):
            parser.error("Use a fresh --tag for the upright experiment")
    folder.mkdir(exist_ok=True, parents=True)
    path = folder/"grain"
    blend = path if args.packed else SOURCE
    bpy.ops.wm.open_mainfile(filepath=str(blend.with_suffix(".blend")))
    scene = bpy.context.scene
    if not (args.control or args.packed):
        source, chart = SOURCE, None
        if args.round_upright:
            from grain_post import refine
            source = folder/"post-control"
            chart = refine(scene, SOURCE, source)
        transfer = Transfer(scene, source, upright_chart=chart)
        transfer.apply(pack=not args.preview)
        if not args.preview:
            if args.seat_fruit:
                from grain_seating import translate
                translate(transfer.header, transfer.v, transfer.t, scene)
            transfer.save(path)
        del transfer
    if not args.samples:
        return
    if args.zero_upright_offset:
        upright = scene.objects["Upright | near occlusion edge and prop"]
        print("Upright geometry offset", upright.shadow_terminator_geometry_offset, "to 0")
        upright.shadow_terminator_geometry_offset = 0.
    if args.no_bump_correction:
        for mat in bpy.data.materials:
            if mat.name.startswith(("Grain |", "Aperture |")):
                mat.cycles.use_bump_map_correction = False
                mat.update_tag()
                mat.node_tree.update_tag()
    scene.cycles.blur_glossy = 0.
    scene.cycles.transmission_bounces = 16
    leaf = next(o for o in scene.objects if o.name.startswith("Shutter |"))
    tag = args.tag or ("control" if args.control else "grain")
    if args.inspect:
        for label in args.inspect:
            t, eye, aim, fov = DETAILS[label]
            aperture.pose(scene, leaf, t)
            cam = scene.camera
            cam.location = Vector(eye)
            cam.rotation_euler = (Vector(aim)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
            cam.data.lens = .5*cam.data.sensor_width/tan(.5*radians(fov))
            bench.cycles(scene, args, folder/(tag+"-"+label))
    else:
        for t in args.phases:
            aperture.pose(scene, leaf, t)
            bench.cycles(scene, args, folder/(tag+"-"+f"{round(t*1000):04}"))


if __name__ == "__main__":
    main()
