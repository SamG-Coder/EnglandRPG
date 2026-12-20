"""Produce identical replay arguments for v486 and the same-frame comparison."""
from pathlib import Path
import json
import shutil

OUT = Path("out/reconstruction")
LOOK = Path("out/holding/look")
DYN = LOOK/"dynamicsA"
ROOM = Path("out/room_lab/v5/room.json")


def read(path):
    return json.loads(path.read_bytes())


def write(path, x):
    path.write_text(json.dumps(x, allow_nan=False, separators=(",", ":"))+"\n")


def job(name, route, keys, scene=ROOM, ev=2.3, width=1600, height=900, spp=1, forest=False):
    path = OUT/(name+".json")
    write(path, route)
    args = [scene, "--route", path, "--width", width, "--height", height, "--depth",
            8 if forest else 10, "--nee", 2, "--bounce-nee", 1, "--filmic", "--exposure", ev]
    if forest:
        args += ["--leaf-normals", "surface"]
    if spp == 1:
        args += ["--temporal", "--dlss", "quality", "--seed", 1,
                 "--record", "movie", "--keyframes", ",".join(map(str, sorted(keys)))]
    else:
        args += ["--record", "reference", "--seed", 73001, "--samples", spp, "--batch", 8]
    write(OUT/(name+".job.json"), dict(args=list(map(str, args))))


def pulses():
    # Fixed geometry, held flame time, unchanging gain. Separate hard
    # power steps from a panel change while the other panel stays on.
    for kind,source,ev in [("pulse","labPanelsA",2.3),("spark","labEmbersA",8.7)]:
        pose = read(LOOK/(source+"-route.json"))[0]
        levels = [3,0,3,1,3,2,3,0,1,0,2,0,3] if kind=="pulse" else [1,0,1,0,1,0,1,0,1]
        lengths = [20]+[8]*(len(levels)-7)+[1]*5+[8]
        route,keep = [],[]
        for level,count in zip(levels,lengths,strict=True):
            lamps = [level&1,level>>1] if kind=="pulse" else [0,0]
            for j in range(count):
                if j==count-1 or (route and len(route)>=20 and j<4):
                    keep.append(len(route))
                route.append(dict(pose,cut=not route,lamps=lamps,fire_power=level if kind=="spark" else 0))
        job(kind,route,keep,ev=ev)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile("out/motion/v486.exe", OUT/"v486.exe")
    steps = read(DYN/"motion.json")
    pulses()
    job("quick", steps[:90], [0, 16, 59, 88])
    job("timing", steps[:270], [269])
    job("focus", steps[:250], [197, 198, 209, 210, 233, 234, 248, 249])
    job("response", steps[:540], [273, 286, 300, 318, 344, 359, 364, 380, 390, 412, 443,
                                  450, 451, 454, 466, 480, 503, 539])
    job("room", steps, sorted(set(map(int, read(DYN/"frames.json"))) | {58, 197, 209, 233, 248}))
    panels = read(LOOK/"labPanelsA-route.json")
    embers = read(LOOK/"labEmbersA-route.json")
    job("panels", panels, [29, 30, 59, 60, *range(89, 116), 143])
    job("embers", embers, [149, 150, 152, 153, 154, 167, 168, 169, 170, 198], ev=8.7)
    for name, first, keys in [("thorn", 15, [55, 56, 201, 202]), ("oak", 10, [161, 162, 175, 176])]:
        report = read(LOOK/(name+"GroundTruth10001")/"report.json")
        pose = report["frames"][0]["step"]
        route = [dict(pose, time=dict(wind=first+i/60.), cut=i == 0) for i in range(max(keys)+1)]
        job(name, route, keys, report["scene"], .95, forest=True)
    # The slab ends inside a bright panel. Move the viewing ray across
    # the transmissive edge, with both spectra present at every pose.
    glass = LOOK/"glassEdge486/slab.json"
    poses = []
    for i in range(26):
        x = .25 + max(0, i-19)*.009
        poses.append(dict(time={}, lamps=[1, 1], eye=[x, 0, 0], aim=[x, 1, 0], fov=42, cut=i == 0))
    keys = [19, 20, 21, 22, 23, 24, 25]
    job("glass", poses, keys, glass, 0, 768, 432)
    job("glassRef", [dict(poses[k], cut=True) for k in keys], [], glass, 0, 768, 432, 256)
    # Consecutive shake frames. Independent reference from the disposable build.
    job("check", steps[:90], [86, 87, 88, 89])
    job("checkRef", [dict(steps[k], cut=True) for k in range(86, 90)], [], spp=256)


if __name__ == "__main__":
    main()
