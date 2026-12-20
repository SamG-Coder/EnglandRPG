"""Check the motion Studio replay and the hidden window test from the checkout root."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from base_check import check
from films import OUT, read, require


def check_kernel():
    """Check the shader embedded in the local build and the 10x10 halo."""
    shader, = (OUT/"target").glob("release/build/englandrpg-*/out/fused3.spv")
    data = shader.read_bytes()
    require(data in (OUT/"ReconstructionStudioMotion.exe").read_bytes(), "different embedded shader")
    subprocess.run(["spirv-val","--target-env","vulkan1.2",shader],check=True)
    asm = subprocess.check_output(["spirv-dis",shader],text=True)
    require(asm.count("OpEntryPoint GLCompute")==1 and asm.count("OpControlBarrier")==1
            and not any(x in asm for x in ("RayQuery","AccelerationStructure","TraceRay")),
            "unexpected orthographic kernel")
    # Each axis is independent. Include extreme jitter, 1-pixel films, odd
    # dimensions and incomplete workgroups, including the final row at 900p.
    sizes = [*range(1,65),431,432,601,768,899,900,1080,1440,1599,1600,1920,2160,3840]
    for n in sizes:
        film = max(1,(2*n+1)//3)
        jitter = np.linspace(0,1,65,dtype=np.float32)[:,None]
        p = np.arange(n,dtype=np.float32)
        def nearest(x):
            return np.floor((x+.5)*np.float32(film/n)-jitter+.5)
        origin = np.clip(nearest(p - p%8),0,film-1)-1
        q = np.clip(nearest(p),0,film-1)
        require(np.all(np.maximum(q-1,0)>=origin) and np.all(np.minimum(q+1,film-1)<origin+10),
                f"unstaged tap at size {n}")
    def radical(i, base):
        scale, value = np.float32(1), np.float32(0)
        while i:
            scale = np.float32(scale/base)
            value = np.float32(value+scale*(i%base))
            i //= base
        return value

    # Mirrors sample_offsets(frame, 1). A change in shared slot numbering
    # must still recover the exact same valid film coordinates at 1600x900.
    for n,base in [(1600,2),(900,3)]:
        film = (2*n+1)//3
        p = np.arange(n,dtype=np.float32)
        jitter = np.array([radical(i+2,base) for i in range(250)])[:,None]
        first = nearest(p - p%8)
        q = np.clip(nearest(p),0,film-1)
        for offset in (-1,0,1):
            tap = np.clip(q+offset,0,film-1)
            for origin in (first-1, np.clip(first,0,film-1)-1):
                slot = tap-origin
                require(np.all((0<=slot)&(slot<10)) and np.array_equal(origin+slot,tap),
                        "replay tap mismatch")
    return dict(sha256=hashlib.sha256(data).hexdigest(), compute_entries=1, ray_instructions=0,
                tested_extents=len(sizes), jitter_positions=65, equivalent_replay_coordinates=250,
                binary=hashlib.sha256((OUT/"ReconstructionStudioMotion.exe").read_bytes()).hexdigest())


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--kernel-only", action="store_true")
    cli.add_argument("--stress", action="store_true", help="score all seven extra key 3 runs against the simultaneous harness DLSS controls")
    cli.add_argument("--series", default="fused", help="prefix of the new captures, e.g. fused3-focus")
    cli.add_argument("--controls", help="separate prefix for earlier control captures")
    args = cli.parse_args()
    args.controls = args.controls or args.series
    require(args.series.isalnum() and args.series != "base" and args.controls.isalnum(), "bad prefix")
    kernel = check_kernel()
    if args.kernel_only:
        print(json.dumps(kernel,indent=2))
        return
    result = check("focus", args.series, args.controls)
    smoke = (OUT/"motion-smoke.log").read_text(encoding="utf-8-sig")
    lines, data = smoke.split("WSI ", 1)
    wsi = json.loads(data.splitlines()[0])
    require(wsi["validation"] and "Presented 18 frames" in data, "missing validation")
    require(lines.count("SWITCH ")==6 and lines.count("PRESENT ")==7, "incomplete switch test")
    require(lines.count("PRESENT [3] Orthographic - base only - one pass")==2, "unexpected mode")
    require(all(int(x.split()[-1])<=1 for x in lines.splitlines() if x.startswith("PRESENT ")), "bad display")
    replay = read(OUT/f"{args.series}3-focus/report.json")
    require(wsi["device"]==replay["device"] and wsi["render_size"]==replay["render_size"]
            and wsi["hidden"] and len(replay["frames"])==250, "unexpected replay settings")
    result.update(smoke=lines.splitlines(), validation=wsi["validation"], kernel=kernel,
                  device=wsi["device"], render_size=wsi["render_size"], discard=24, frames_rendered=250)
    if args.stress:
        result["stress"] = {}
        for name in ("check","room","glass","panels","embers","thorn","oak"):
            extra = check(name, args.series, args.controls)
            result["stress"][name] = dict(summary=extra["summary"], frames=len(extra["frames"]),
                studio=extra["builds"]["orthographic"], control=f"second-{name}",
                control_provenance=read(OUT/f"second-{name}/provenance.json"))
    dest = Path(__file__).with_name("motion-results.json") if args.series=="fused" else OUT/f"{args.series}-results.json"
    dest.write_text(json.dumps(result, indent=2,allow_nan=False)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()
