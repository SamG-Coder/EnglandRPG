"""Restore the public engine archive, then instrument and verify a disposable tree."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from archive import MODULES, check_modules, compile_control, control, digest, freeze

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "out/reconstruction"
BASE = OUT / "frozen"
LAB = OUT / "lab"


def options():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check-archive", action="store_true",
                        help="restore and validate the original 21 shaders without Rust or NGX")
    parser.add_argument("--local-reference", action="store_true",
                        help="compare to a separate control compiled with the installed glslc")
    parser.add_argument("--offline", action="store_true", help="require cached Cargo dependencies")
    parser.add_argument("--prime", action="store_true", help="build the uninstrumented control")
    parser.add_argument("--8k", dest="eight_k", action="store_true")
    for name in ("studio", "edge", "linear-table", "camera", "profile", "tune",
                 "focus", "first", "response"):
        parser.add_argument("--" + name, action="store_true")
    args = parser.parse_args()
    overlays = args.studio or args.focus or args.first or args.response
    if args.check_archive and (overlays or args.prime or args.local_reference):
        parser.error("--check-archive is a standalone verification")
    if args.prime and overlays:
        parser.error("--prime builds only the uninstrumented control")
    if args.studio and (args.focus or args.first or args.response):
        parser.error("the comparison overlays cannot be combined with --studio")
    if args.first and args.response:
        parser.error("choose one Resolve revision")
    if (args.edge or args.tune) and not args.studio:
        parser.error("--edge and --tune require --studio")
    if args.linear_table and (args.tune or not args.edge):
        parser.error("use --linear-table with --studio --edge")
    if args.profile and not args.tune:
        parser.error("use --profile with --studio --tune")
    if args.camera and not (args.linear_table or args.profile):
        parser.error("--camera requires an embedded --linear-table or runtime --profile")
    if args.eight_k and not (args.edge or args.tune):
        parser.error("--8k requires --edge or --tune")
    return args


def edit(name, *pairs):
    path = LAB/name
    data = path.read_text(encoding="utf8")
    for old, new in pairs:
        if data.count(old) != 1:
            raise RuntimeError(f"expected one occurrence in {name}: {old}")
        data = data.replace(old, new)
    path.write_text(data, encoding="utf8", newline="\n")


def instrument(args):
    from overlay import patch
    if args.studio:
        from studio import studio
        studio(edit, HERE, LAB)
        if args.edge or args.tune:
            from edge_build import edge
            edge(edit, args.tune)
            from viewport import viewport
            viewport(edit, LAB)
            if args.linear_table:
                from trace_options import embed
                embed(edit)
            if args.profile:
                from edge_build import profile
                profile(edit)
            if args.camera:
                from camera_build import camera
                camera(edit, args.tune)
            if args.eight_k:
                edit("src/renderer.rs",("display_pixels <= 16_777_216", """(display_pixels <= 16_777_216
                || (output == [7680,4320] && (!temporal || (w,h)==(5120,2880))))"""))
                edit("src/main.rs", ("ensure!(o.settings.dlss == dlss::Mode::Quality &&",
                    """ensure!((o.settings.dlss == dlss::Mode::Quality ||
                        (o.sequence.output.is_some() && o.sequence.record==replay::Record::Reference)) &&"""))
                edit("src/replay.rs", ('"reconstruction":crate::viewer::studio_label(r.studio)',
                    '"reconstruction":if play {crate::viewer::studio_label(r.studio)} else {r.mode().label()}'))
        return
    patch(edit, HERE, LAB)
    if args.focus:
        from focus import add_focus
        add_focus(edit, HERE, LAB)
    if args.first:
        edit("shaders/resolve_lab.comp", ("#define REVISION 2", "#define REVISION 1"))
    if args.response:
        edit("shaders/resolve_lab.comp", ("#define REVISION 2", "#define REVISION 3"))


def compile_lab(offline):
    command = ["cargo", "build", "--release", "--locked", "--target-dir", OUT / "target",
               "--message-format=json-render-diagnostics"]
    if offline:
        command.append("--offline")
    # Cargo may retain several builds and old experiment modules. Use this
    # invocation's executable and OUT_DIR, never a wildcard across targets.
    messages = [json.loads(line) for line in subprocess.check_output(command, cwd=LAB).splitlines()]
    binary, = [m for m in messages if m.get("executable") and m["target"]["name"] == "englandrpg"]
    script, = [m for m in messages if m["reason"] == "build-script-executed"
               and m["package_id"] == binary["package_id"]]
    if "ngx" not in script["cfgs"]:
        raise SystemExit("The linked experiments require NGX with the Windows x64 MSVC target")
    return Path(binary["executable"]), Path(script["out_dir"])


def check_binary(executable, modules, args):
    # All original shaders must still compile. Some embedded variants then
    # deliberately select a replacement trace or filter in the linked program.
    payload = {name: modules / (name + ".spv") for name in MODULES}
    if args.linear_table:
        payload["trace"] = LAB / "shaders/trace_table.spv"
    if args.camera and not args.tune:
        payload["atrous"] = LAB / "shaders/camera_filter.spv"
    if args.studio and not args.tune:
        payload["fused3"] = modules / "fused3.spv"
    data = executable.read_bytes()
    missing = [p.name for p in payload.values() if not p.stat().st_size or p.read_bytes() not in data]
    if missing:
        raise SystemExit(f"Linked research binary is missing shader modules: {missing}")


def destination(args, modules):
    if args.prime:
        return OUT / "archive-control.exe"
    if not args.studio:
        if args.response:
            return OUT / "response.exe"
        return OUT / ("patches.exe" if args.focus else "compare.exe")
    binary = OUT / "ReconstructionStudioMotion.exe"
    module = modules / "fused3.spv"
    code = subprocess.check_output(["spirv-dis", module], text=True)
    if args.tune:
        binary = OUT / ("EdgePreview8K.exe" if args.eight_k else "EdgePreview.exe")
        if args.profile:
            binary = OUT / "ProfileEdges.exe"
        original = OUT / "variants/original.spv"
        original.parent.mkdir(exist_ok=True)
        if not original.exists():
            shutil.copyfile(module, original)
        elif original.read_bytes() != module.read_bytes():
            raise SystemExit("Stored base-only control does not match the frozen build")
    elif args.edge:
        binary = OUT / "ReconstructionStudioEdge.exe"
        if code.count("OpEntryPoint GLCompute") != 1:
            raise SystemExit("Unexpected entry point count")
    elif any(x in code for x in ("RayQuery", "AccelerationStructure", "TraceRay")):
        raise SystemExit("Unexpected ray instruction in the base-only shader")
    if args.camera:
        binary = OUT / ("CameraTrial.exe" if args.tune else "ReconstructionStudioCamera.exe")
    (OUT / (binary.stem + ".spvasm")).write_text(code)
    return binary


def main():
    args = options()
    root = freeze(BASE)
    if args.check_archive:
        check_modules(compile_control(root, BASE))
        return
    if not os.getenv("DLSS_SDK"):
        raise SystemExit("Set DLSS_SDK to the installed NGX SDK before building")
    reference = compile_control(root, BASE) if args.local_reference else None
    control(root, BASE, LAB)
    if not args.prime:
        instrument(args)
    executable, modules = compile_lab(args.offline)
    check_modules({name: digest(modules / (name + ".spv")) for name in MODULES}, reference)
    check_binary(executable, modules, args)
    binary = destination(args, modules)
    shutil.copyfile(executable, binary)
    print("Research binary", binary.name, digest(binary))


if __name__ == "__main__":
    main()
