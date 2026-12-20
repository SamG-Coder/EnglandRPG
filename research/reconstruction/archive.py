"""Reconstruct and check the historical v486 control without an archived executable."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SNAPSHOT = "9979d0b2297795300c86b8fef1ca0b6dd4692136"
FILTERING = "37de33d1f781e1cd5c7398884376a0329ea85090"
# The 101-file manifest recorded in studio-results.json, including its Windows line endings.
MANIFEST = "1286243faf53a21b034ee4b2b425b3d6bde9df90547367e621883c9ee5dd1fcd"
FILES = ("Cargo.toml", "Cargo.lock", "build.rs", "fixtures/aperture/walk.json",
         "native/dlss_bridge.cpp")

# SHA-256 of the original 21 modules (glslc / shaderc v2026.3, Vulkan 1.2, -O).
# Each complete payload was located byte-for-byte in the control executable
# 0bf4fda02972243a89a2958266161ab0b341bf2514b8212365603a97ecfacbab.
MODULES = {
    "trace": "f50ee414222e026b57f2b22ed28e7e513775ac9592287080a80292a895cfb84d",
    "burn": "ad0d4848e913f57be96c9c83bbff46eeb80d73b1a03459a74f19305921b4adb2",
    "fire_distribution": "e515451f94fe4413df1acc82f47e9049cf8315af769766b44ea1b82ffb5c821b",
    "fire_samples": "ae3b02ebd444602db7a2aa114d38ab8a9d221c16506ee8dab790772683fcf567",
    "cloud_noise": "2ae838dfbf3c2b9a894b6d425b8063169aacff5fa11551c45dbe6136cc5ec463",
    "air": "a397ec6788d724137aa4354553b964978101bfd6a41d685334439323d6eb7a3a",
    "clouds": "36b1e901c4242511621a2ac885cf9c1907e9342690859a7cd6bb09e7127797b6",
    "cloud_shadow": "3c6cb4bba58214c1a989acb5278a79ddb73c21089c9c703ef5f4f8a70066550b",
    "breeze": "c7ceafa4845a9730960adcd6c7f099453f59f0a25e9aedff8348da2241464b72",
    "sr_input": "2bf5ecde7b36a0b4a217603fe50baba2063efc241b287b481ac7162a6e202131",
    "sr_display": "e7afbdf1d6892ebedbd8bd029e47d73473b1aaee2ffb82e37d9d5ccd3d9c6567",
    "resolve": "beb218c713551eef536e133c36520c0ceef57fb2ca504c6afd6c8b5862c5be48",
    "deform": "ddc8b780bac50a1af7ebfbc573e631579dd296c6c07d5dd3f3c75d4dc6880ec6",
    "reproject": "97bfbb1995bb6146dd0fd00971d3b6838a1e29521202bb77566aae3a2baf63d6",
    "atrous": "06cf7b629d85054a78bffbd0cea99c5c8d2e53312e30b826c6d409c6092d0b09",
    "coverage": "dce1e011f431ac53c8a3ba0f140ed2185a094c47f1e0867767fd5d0f2a411d23",
    "field_edges": "d65267f4e1f21b63e84a15e5244aa3d32527977e2095aa0ea1eef7aa61eadf53",
    "transmission": "c2be24420ac8f67bf2b12c87aff55505d22bd02d11d6436bddbccd1c7d5bcdf5",
    "support": "eb9acc5e0fb6e3c298d2c5c8bfc490dd3b201d40371846068e0d5d3e78fcace7",
    "glass_aa": "5b48ae14a7efae1c7b823100ce6abad3a833a4a2d7f38c1a53d50fc1cc99a7b9",
    "counters": "2d360e2ebedbe45abca9df1be1fc5d304db07ca53c979c2c3b1b688483f401e9"
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(root, *args):
    try:
        return subprocess.check_output(["git", *args], cwd=root)
    except subprocess.CalledProcessError as exc:
        raise SystemExit("Could not restore the renderer archive. Use a full Git clone "
                         "with both historical revisions and the unmodified v486.patch.") from exc


def restore(root, dest):
    # Extract into a private staging directory without switching revisions.
    data = git(root, "archive", "--format=tar", SNAPSHOT, *FILES, "shaders", "src")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tree:
        for entry in tree:
            name = entry.name
            if entry.isfile() and (name in FILES or name.endswith((".rs", ".comp", ".glsl"))):
                path = dest / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(tree.extractfile(entry).read())
    # Two edits had not yet been committed when the experiment started.
    git(root, "apply", "--no-index", "--whitespace=error",
        "--directory=" + dest.relative_to(root).as_posix(), HERE / "v486.patch")
    files = sorted(p for folder in ("shaders", "src")
                   for p in (dest / folder).rglob("*") if p.is_file())
    manifest = {name: digest(dest / name) for name in FILES}
    manifest.update((p.relative_to(dest).as_posix(), digest(p)) for p in files)
    text = json.dumps(manifest, indent=2) + "\n"
    (dest / "manifest.json").write_bytes(text.replace("\n", "\r\n").encode("utf8"))


def verify(base):
    manifest = base / "manifest.json"
    if not manifest.is_file() or digest(manifest) != MANIFEST:
        raise SystemExit("Frozen file list does not match the historical renderer manifest")
    entries = json.loads(manifest.read_bytes())
    present = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
    if present != set(entries) | {"manifest.json"}:
        raise SystemExit("Missing or unexpected files in the frozen renderer")
    for name, expected in entries.items():
        if digest(base / name) != expected:
            raise SystemExit(f"Frozen source differs from the archive: {name}")
    print(f"Engine snapshot {MANIFEST} ({len(entries)} files)", flush=True)


def freeze(base):
    root = Path(git(HERE, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    if base.exists():
        verify(base)
    else:
        base.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=base.parent) as work:
            staged = Path(work) / "frozen"
            restore(root, staged)
            verify(staged)
            staged.rename(base)
    return root


def control(root, base, dest):
    """Return from the material work in progress to the original filtering contract."""
    # Preserve fresh mtimes when returning from an overlay to an older source.
    # A copied historical timestamp can otherwise leave Cargo's last build fresh.
    shutil.copytree(base, dest, dirs_exist_ok=True, copy_function=shutil.copyfile)
    for name in ("src/scene/surface_table.rs", "src/scene.rs", "shaders/ground.glsl"):
        (dest / name).write_bytes(git(root, "show", f"{FILTERING}:{name}"))
    shader = dest / "shaders/material.glsl"
    original = b"!groove && uv.w==0. && frame.daylight.z"
    source = shader.read_bytes()
    if source.count(original) != 1:
        raise SystemExit("Missing v486 surface guard")
    shader.write_bytes(source.replace(original, b"!groove && uv.z>0. && uv.w==0. && frame.daylight.z"))


def compile_control(root, base):
    """Independently compile the control before applying any experimental overlays."""
    with TemporaryDirectory(dir=base.parent) as work:
        folder = Path(work)
        control(root, base, folder)
        print(subprocess.check_output(["glslc", "--version"], text=True).splitlines()[0], flush=True)
        result = {}
        for name in MODULES:
            path = folder / (name + ".spv")
            subprocess.run(["glslc", "--target-env=vulkan1.2", "-O", f"shaders/{name}.comp",
                            "-o", path], cwd=folder, check=True)
            subprocess.run(["spirv-val", "--target-env", "vulkan1.2", path], check=True)
            result[name] = digest(path)
        return result


def check_modules(actual, reference=None):
    """Exact historical hashes by default. Never label a local rebuild as historical."""
    if actual.keys() != MODULES.keys():
        raise SystemExit("Unexpected engine shader list")
    changed = [name for name, sha in MODULES.items() if actual[name] != sha]
    if reference is not None and actual != reference:
        mismatch = [name for name in MODULES if actual.get(name) != reference.get(name)]
        raise SystemExit(f"Independent control parity failed: {mismatch}")
    if not changed:
        print(f"Verified all {len(MODULES)} engine modules against the historical v486 hashes")
    elif reference is not None:
        print(f"Verified all {len(MODULES)} modules against the independent local control. "
              f"Historical v486 hashes differ for {changed}.")
    else:
        raise SystemExit(f"Historical v486 shader hashes differ for {changed}. "
                         "Use --local-reference on the full build to compare with a "
                         "separate control compiled by your installed toolchain.")
