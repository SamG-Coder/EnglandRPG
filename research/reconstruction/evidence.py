"""Summarize the native evidence without checking large films into source control."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

from films import OUT, DYN, LOOK, read, png, report, require, verify_control

HERE = Path(__file__).resolve().parent
METRICS = ["mae", "coarse", "gradient", "p95", "linear_mae", "temporal", "bias", "over20",
           "energy_ratio", "slab", "hearth", "wind_crop", "wind_crop_temporal",
           "spheres", "reveal", "cover", "reveal_prior", "cover_prior"]


def gather():
    verify_control(OUT/"second-quick", OUT/"frozen-quick")
    hashes, counts = {}, {}
    for case, original in [("room",DYN/"support"),("panels",LOOK/"labPanelsA"),("embers",LOOK/"labEmbersA")]:
        run = OUT/f"second-{case}"
        keys = sorted(set(report(run)["keyframes"]) & set(report(original)["keyframes"]))
        match = []
        for k in keys:
            name = f"{k:05}.png"
            if np.array_equal(png(run/name),png(original/name)):
                match.append(k)
        counts[case] = {"common":len(keys),"identical":len(match),"other":sorted(set(keys)-set(match))}
    print("Archive checks",counts)
    with (HERE/"measurements.csv").open("w",newline="",encoding="utf8") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["version","sequence","group","frames","method","pass_p50_ms","pass_p95_ms",*METRICS])
        for version in ["first","second","third"]:
            for case in (["quick","check","panels","embers","glass","thorn","oak"] if version=="first"
                         else (["room","quick","check","panels","embers","glass","thorn","oak"]
                               if version=="second" else ["response"])):
                r = read(OUT/f"{version}-{case}"/"scores.json")
                h = r["provenance"]["binary"]
                require(h==hashes.setdefault(version,h),"mixed binaries")
                for group,methods in r["summary"].items():
                    for name,m in methods.items():
                        t = r["gpu_ms"][name]
                        w.writerow([version,case,group,len(r["groups"][group]),name,t["median"],t["p95"],
                                    *[f"{m[k]:.7g}" if k in m else "" for k in METRICS]])
    studio = read(OUT/"studio-check.json")
    f = read(OUT/"ortho-focus/scores.json")
    smoke = (OUT/"studio-smoke.log").read_text(encoding="utf-8-sig")
    require(smoke.count("SWITCH ")==6 and smoke.count("PRESENT ")==7 and "Presented 18 frames" in smoke,
            "incomplete hidden window check")
    require(all(row["gt1"]==0 for row in studio["summary"].values()),"fusion exceeds one code")
    require(all(hashlib.sha256((OUT/"ReconstructionStudio.exe").read_bytes()).hexdigest().upper()==t["binary"]
                for t in studio["timing"].values()),"stale Studio")
    evidence = dict(archive=counts,builds=hashes,engine_manifest_sha256=hashlib.sha256(
        (OUT/"frozen/manifest.json").read_bytes()).hexdigest(),
        smoke=smoke.split("WSI ")[0].splitlines(), studio=studio, extra_ray_test=f)
    (HERE/"studio-results.json").write_text(json.dumps(evidence,indent=2,allow_nan=False)+"\n",encoding="utf8")


if __name__ == "__main__":
    gather()
