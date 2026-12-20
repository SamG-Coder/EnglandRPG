"""Freeze just the renderer sources, then instrument a disposable tree. Run from repo root."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "out/reconstruction"
BASE = OUT / "frozen"
LAB = OUT / "lab"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze():
    if not (BASE / "manifest.json").exists():
        BASE.mkdir(parents=True, exist_ok=True)
        files = [ROOT / f for f in ("Cargo.toml", "Cargo.lock", "build.rs",
                 "fixtures/aperture/walk.json", "native/dlss_bridge.cpp")]
        for folder in ("shaders", "src"):
            files.extend(sorted(p for p in (ROOT/folder).rglob("*")
                                if p.suffix in {".rs", ".comp", ".glsl"}))
        hashes = {p.relative_to(ROOT).as_posix(): digest(p) for p in files}
        for name, h in hashes.items():
            dest = BASE / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/name, dest)
            if digest(dest) != h or digest(ROOT/name) != h:
                raise RuntimeError("source changed during snapshot")
        (BASE/"manifest.json").write_text(json.dumps(hashes, indent=2)+"\n")
    for name, h in json.loads((BASE/"manifest.json").read_text()).items():
        if digest(BASE/name) != h:
            raise RuntimeError(f"changed frozen file {name}")
    print("Engine snapshot", digest(BASE/"manifest.json"), flush=True)


def edit(name, *pairs):
    path = LAB/name
    data = path.read_text(encoding="utf8")
    for old, new in pairs:
        if data.count(old) != 1:
            raise RuntimeError(f"expected one occurrence in {name}: {old}")
        data = data.replace(old, new)
    path.write_text(data, encoding="utf8", newline="\n")


def instrument():
    from overlay import patch
    # The snapshot here already had the subsequent material change. Restore
    # v486's texture filtering contract in the disposable source only.
    for name in ["src/scene/surface_table.rs", "src/scene.rs", "shaders/ground.glsl"]:
        (LAB/name).write_bytes(subprocess.check_output(
            ["git", "show", "37de33d1f781e1cd5c7398884376a0329ea85090:"+name], cwd=ROOT))
    if "!groove && uv.w==0. && frame.daylight.z" in (LAB/"shaders/material.glsl").read_text():
        edit("shaders/material.glsl", ("!groove && uv.w==0. && frame.daylight.z",
                                      "!groove && uv.z>0. && uv.w==0. && frame.daylight.z"))
    if "--studio" in sys.argv:
        from studio import studio
        studio(edit, HERE, LAB)
        if "--edge" in sys.argv or "--tune" in sys.argv:
            from edge_build import edge
            edge(edit, "--tune" in sys.argv)
            from viewport import viewport
            viewport(edit,LAB)
            if "--linear-table" in sys.argv:
                if "--tune" in sys.argv:
                    sys.exit("Use --linear-table only for an embedded Studio build")
                from trace_options import embed
                embed(edit)
            if "--profile" in sys.argv:
                if "--tune" not in sys.argv:
                    sys.exit("Use --profile with --studio --tune")
                from edge_build import profile
                profile(edit)
            if "--camera" in sys.argv:
                from camera_build import camera
                camera(edit, "--tune" in sys.argv)
            if "--8k" in sys.argv:
                edit("src/renderer.rs",("display_pixels <= 16_777_216", """(display_pixels <= 16_777_216
                || (output == [7680,4320] && (!temporal || (w,h)==(5120,2880))))"""))
                edit("src/main.rs", ("ensure!(o.settings.dlss == dlss::Mode::Quality &&",
                    """ensure!((o.settings.dlss == dlss::Mode::Quality ||
                        (o.sequence.output.is_some() && o.sequence.record==replay::Record::Reference)) &&"""))
                edit("src/replay.rs", ('"reconstruction":crate::viewer::studio_label(r.studio)',
                    '"reconstruction":if play {crate::viewer::studio_label(r.studio)} else {r.mode().label()}'))
        return
    patch(edit, HERE, LAB)
    if "--focus" in sys.argv:
        from focus import add_focus
        add_focus(edit, HERE, LAB)
    if "--first" in sys.argv:
        edit("shaders/resolve_lab.comp", ("#define REVISION 2", "#define REVISION 1"))
    if "--response" in sys.argv:
        edit("shaders/resolve_lab.comp", ("#define REVISION 2", "#define REVISION 3"))


if __name__ == "__main__":
    if not os.getenv("DLSS_SDK"):
        sys.exit("Set DLSS_SDK to the installed NGX SDK before building")
    freeze()
    shutil.copytree(BASE, LAB, dirs_exist_ok=True)
    if "--prime" not in sys.argv:
        instrument()
    target = OUT/"target"
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "--target-dir", target],
                   cwd=LAB, check=True)
    if "--prime" not in sys.argv:
        control = (ROOT/"out/motion/v486.exe").read_bytes()
        modules = list(target.glob("release/build/englandrpg-*/out/*.spv"))
        engine = [m for m in modules if m.stem not in {"spatial", "gather", "resolve_lab",
                                                        "perspective", "parallel", "fused2", "fused3"}]
        changed = [m.name for m in engine if m.read_bytes() not in control]
        if len(engine) != 21 or changed:
            sys.exit(f"v486 parity failed. Found {len(engine)} modules, different {changed}")
        binary = OUT/("patches.exe" if "--focus" in sys.argv else "compare.exe")
        if "--response" in sys.argv:
            binary = OUT/"response.exe"
        if "--studio" in sys.argv:
            binary = OUT/"ReconstructionStudioMotion.exe"
            module, = [m for m in modules if m.stem == "fused3"]
            code = subprocess.check_output(["spirv-dis", module], text=True)
            if "--tune" in sys.argv:
                binary = OUT/("EdgePreview8K.exe" if "--8k" in sys.argv else "EdgePreview.exe")
                if "--profile" in sys.argv:
                    binary = OUT/"ProfileEdges.exe"
                original = OUT/"variants/original.spv"
                original.parent.mkdir(exist_ok=True)
                if not original.exists():
                    shutil.copyfile(module,original)
                elif original.read_bytes()!=module.read_bytes():
                    sys.exit("Stored base-only control does not match the frozen build")
            elif "--edge" in sys.argv:
                binary = OUT/"ReconstructionStudioEdge.exe"
                if code.count("OpEntryPoint GLCompute") != 1:
                    sys.exit("Unexpected entry point count")
            elif any(x in code for x in ("RayQuery", "AccelerationStructure", "TraceRay")):
                sys.exit("Unexpected ray instruction in the base-only shader")
            if "--camera" in sys.argv:
                binary=OUT/("CameraTrial.exe" if "--tune" in sys.argv else "ReconstructionStudioCamera.exe")
            (OUT/(binary.stem+".spvasm")).write_text(code)
        shutil.copyfile(target/"release/englandrpg.exe", binary)
        print("Research binary", digest(binary))
