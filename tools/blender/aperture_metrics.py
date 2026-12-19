"""Review the static Cycles references, unfiltered native captures and knife glint.

Run with regular Python and NumPy. This is a diagnostic, with no pass threshold.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_room import load_pfm, l2, Y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('native', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[2]/"fixtures"/"aperture"/"aperture.json"
    header = json.loads(source.read_text(encoding="utf8"))
    report = {"geometry": sha256(source.with_suffix('.bin').read_bytes()).hexdigest(),
              "frames": [], "files": {}}

    def read(folder, name):
        path = folder/(name+'.pfm')
        a = load_pfm(path)
        if a.shape != (512, 512, 3):
            raise ValueError(f"Expected 512 square RGB for {path}")
        report["files"][path.name] = sha256(path.read_bytes()).hexdigest()
        return a

    def native(name, seed, samples, phase):
        metadata = json.loads((args.native/(name+".json")).read_text(encoding='utf8'))
        expected = dict(seed=seed, samples=samples, preview_filter=False, validation=True,
                        max_vertices=18, batch=8, width=512, height=512)
        motion = metadata['motion']
        if (any(metadata.get(k) != v for k, v in expected.items()) or
                any(motion[k] != phase for k in ('camera', 'light', 'rigid')) or
                metadata.get('portal', False) or metadata.get('primary_nee', 1) != 1):
            raise ValueError(f"Unexpected estimator settings for {name}")
        return read(args.native, name)

    for p in (0, 5, 10):
        ref = read(args.reference, f"aperture-{100*p:04d}")
        obs = native(f"apertureA-{p}", 1, 4096, p*.1)
        radiance = np.array(header["light"][3])*(1+(header["track"]["power_end"]-1)*p*.1)
        report["frames"].append(dict(
            phase=p*.1, panel_fraction=float(np.mean(np.all(ref > .5*radiance, axis=2))),
            median_luminance=float(np.median(ref @ Y)),
            clipped_fraction=float(np.mean(ref.max(2) > 2**(-.65))),
            frame_l2=l2(obs, ref), shade_l2=l2(obs, ref, ref.max(2) < 1)))

    a = read(args.reference, "aperture-0000")
    b = read(args.reference, "apertureB-0000")
    uncorrected = read(args.reference, "apertureC-0000")
    va = native("apertureA-0", 1, 4096, 0)
    vb = native("apertureB-0", 90001, 16384, 0)
    y, x = np.indices(a.shape[:2])
    shade = a.max(2) < 1
    blade = (abs(x-243) < 24) & (abs(y-356) < 6)
    slit = (abs(x-270) < 70) & (abs(y-209) < 68)
    result = {"frame_l2": l2(vb, b), "shade_l2": l2(vb, b, b.max(2) < 1),
              "mask_changed_pixels": int(np.count_nonzero((b.max(2) < 1) != shade))}
    for name, m in [('fixed', shade), ('knife', shade & blade),
                    ('opening', shade & slit), ('rest', shade & ~(blade | slit))]:
        result[name] = dict(pixels=int(m.sum()), native_cycles_A=l2(va, a, m),
                            native_cycles_B=l2(vb, b, m), native_raw_B=l2(vb, uncorrected, m),
                            cycles_A_B=l2(a, b, m), native_A_B=l2(va, vb, m))
    result['pixel_242_355'] = {key: rgb[355, 242].tolist() for key, rgb in
                               [('cycles', b), ('cycles_raw', uncorrected), ('native', vb)]}
    report['repeat'] = result
    args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
