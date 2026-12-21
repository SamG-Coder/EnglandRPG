# Village character review

The first adult is an illustrative fitting for [gate 5](../../docs/production/plan.md). He has no attributed identity. The ordinary game and Studio still open without a character pack. The mesh, maps and captures stay in `out/`.

## Prepare a local fitting

Build the native renderer as described in the [project README](../../README.md) and prepare the Village. Use Python 3.11 or newer with NumPy 2. The upstream [HumanGenProc draft](https://github.com/SamG-Coder/HumanGenProc/pull/2) describes the optional native exporter and verified public Full bake. The fitting was tested with commit `0a90a45`. Do not substitute the decimated viewport or an internal anatomy export. Keep [the model credit](MODEL-CREDIT.txt) and the upstream public alpha notices with local copies.

In the HumanGenProc checkout, after staging the verified public site, run

```powershell
cargo run --release --locked -p human-host --features native-exterior --bin export-exterior -- .local/site/HumanGenProc/assets/bake 1 .local/english-01.hge --short-cover
```

From the EnglandRPG root, adjusting the sibling path as needed, run

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/first
./tools/people/review.ps1 out/people/first/resident.json
```

Choose a fresh output directory per fitting. Pass `-Side Left`, `-Side Right` or `-Side Back` to the viewer to start in profile or behind him. The default is the front. Use `-Neural` only with the optional local neural rendering runtime. Super Resolution uses DLSS Quality. Skin, hair, eyes and cloth have their own material settings in the existing neural layer menu. `-SmokeFrames 68` tests presentation in a hidden window with Vulkan validation enabled. Quit the viewer before removing a local fitting. The normal Village needs none of these files.

## What gets built

- `exterior.py` reads HGE2 skin, eye, groom and opaque fitted cover draws. The converted exterior retains full evaluated guides as ray-visible tubes. The atlas carries base colour, tangent normals and roughness. The separate material ranges are retained in the manifest.
- `footing.py` tests the four foot contact patches against the actual Village triangles. `rig/` fits the shoulders, forearm twist, fingers, and individual toes to the selected stance. `--bind` preserves the unposed fitting for inspection.
- `wardrobe/` cuts and welds the linen panels, relaxes their strain and bending constraints, and builds the cloth surface, folded return, stitches and drawcord. The short braies are an interpretation of [medieval men's linen clothing](https://cadw.gov.wales/sites/default/files/2019-05/Clothes.pdf#page=2). The precise cut, weave, dye and knot are art choices. The long protected cover can also be inspected by omitting `--short-cover` at export.
- `resident.json` contains one body plus separate garment slots. A replacement item needs the same fitted wearer and bind convention. Keep the body and its opaque cover together. Prepare a new directory for a new wearer.
- `review.py` writes matching `standing`, `linen` and `detail` route and keyframe files. For the first two use 960 × 1440. Detail views were reviewed at 2560 × 1440. Route cameras are stationary between cuts. They test the fit without claiming a walking result.

## Verification

```powershell
python -m unittest discover -s tools/people
cargo test --release --locked
```

The model-free tests cover scene height queries, separated guides, chart boundaries, panel seam continuity, stitch normals, protected import failures and camera matching. Inspect the fitted geometry in motion before accepting a garment or adding a wearer to the settlement.
