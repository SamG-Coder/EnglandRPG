# Two fitted residents and a sword

This optional experiment uses the native renderer, character deformation and path tracer in both the Village and a measured room. The normal Village and the one-person walk remain independent. Run from the repository root so the fixture paths resolve.

## Local inputs

1. [Prepare the engine and Village](../../docs/running.md#first-build). The room uses the same engine and runtimes.
2. [Fit both men and their separate garments](../people/README.md#fit-both-duel-participants). Keep the full exterior, opaque underlayer, meshes, maps and notices together. The generated residents and contact fields stay local.
3. Run [anatomy.py](anatomy.py) on the registered Full pages and both manifests as shown in the fitting instructions. A valid `anatomy.hga` beside each manifest is required. The loader checks the manifest digest and fit. Use a fresh directory after changing the wearer or clothing.

The tested bake used uncompressed Full pages. For compressed pages the optional `--decoder FILE` is a local executable supplied by the developer. It accepts the expected uncompressed byte count as its sole argument, reads one compressed page on standard input and writes the raw page on standard output. The baker checks the decoded length and digest. No decoder executable ships here. The compressed path still needs an end-to-end check.

## Play

~~~powershell
$pair = @('--resident','out/people/duel-player/resident.json',
          '--opponent','out/people/second/resident.json',
          '--dlss','quality','--dlss-model','m','--ray-reconstruction','off','--dlss-nr','off')
.\out\EnglandRPG.exe --showroom @pair --fullscreen --width 2560 --height 1440
.\out\EnglandRPG.exe --village --third-person @pair --fullscreen --width 2560 --height 1440
~~~

Click to capture the pointer. Move with WASD and hold Shift to run. Hold the left mouse button, drag in the intended direction, then release. A short tap cancels. Hold right mouse for a guard. The blade must intersect the other blade for a parry. Use R to restart the encounter, Tab to release the pointer and Esc for the menu.

For a new run, append `--grip 25`, `--thumb 0`, `--wrist 0` or `--traction 0` individually to test different constraints. The other controls are `--shoulder`, `--elbow`, `--lead-leg` and `--rear-leg`. Values are percentages from 0 to 100 and apply to the player. These are session controls on the command line. The graphics menu retains its normal settings.

## What the simulation measures

- The [Royal Armouries IX.13 entry](https://royalarmouries.org/collection/object/object-29) informed the sword dimensions and mass. The blade, hilt and surface finish are original [BlenderCLI geometry](../blender/arming_sword.py). `python tools/combat/inertia.py` integrates the generated shells. The balance and inertias depend on estimated material distribution.
- [MS I.33](https://wiktenauer.com/wiki/Liber_de_Arte_Dimicatoria) and [Fiore's one-handed material](https://www.wiktenauer.com/wiki/Fiore_de%27i_Liberi/Sword_in_One_Hand) provide comparative movement references. Neither documents a fight at Wharram Percy. [Modern practice footage](https://thearma.org/Videos/NTCvids/testingbladesandmaterials.htm) supplied timing observations. [motion.py](motion.py) measures image change and optical flow. It cannot measure contact force or identify impact time on its own.
- The gesture requests a pose. The seven coordinates of the weapon arm respond to gravity, contact, inertia, passive stops and 25 aggregate muscle paths. The design draws on [upper limb modelling](https://mobl.wordpress.ncsu.edu/files/2018/06/Holzbaur2005.pdf#page=4) and [force and velocity curves](https://opensimconfluence.atlassian.net/wiki/spaces/OpenSim33/pages/53674396/Characteristic%2BMusculotendon%2BCurves). The fitted angles, capacities, fatigue and controller gains are game parameters.
- Five digit controls drive the visible finger chains. Deep and superficial flexor paths cross [different hinges](https://pmc.ncbi.nlm.nih.gov/articles/PMC4981463/). Gripping changes the [wrist moment](https://pmc.ncbi.nlm.nih.gov/articles/PMC6755327/) and [wrist posture affects available force](https://pmc.ncbi.nlm.nih.gov/articles/PMC6920170/). Sixteen opposed contacts transfer impulses to the rigid sword. Missing thumb opposition, slip or excess rotation can release it. A loose blade may miss, glance off or hit its former holder.
- Five samples under each boot bound support and available traction. [Extrapolated centre of mass](https://pubmed.ncbi.nlm.nih.gov/17935808/) informs the balance estimate. Gait targets and trunk motion remain controlled. Collapse uses a constrained articulated fall.
- The 8 mm rest-space field combines the fitted skin and clothing with internal tissue categories. The moving blade sweeps the posed field. A hit can generate a reaction, bleeding, accumulating loss or immediate collapse. These are fictional game rules with unitless injury tuning. The field is an approximation of the body and the fitted cloth at rest. It has no clinical validation.
- Blood is a reduced fluid model on the fitted surfaces. Skin and steel hold it in cells of 1.25 mm, linen of 3 mm and wool of 3.5 mm, each with its real area. A cut bleeds by the skin, flesh and vessels that the edge went through. Beads cling, run and feed each other. Yarns draw blood along warp and weft until they are full, and garments that touch share it. Hems, fingers and the blade drip. Hair and eyes beside wet skin take on its colour. It stands on boards and stone, sinks into earth and dries from red to brown. Every microlitre is booked from the wound to the place where it lies. It moves in fixed steps on a thread of its own, so its look does not depend on the frame rate. The amounts are tuned by eye and make no medical claim.

## Repeatable checks

With the same `$pair` and a fresh output directory, run a six-second replay. The two optional environment variables record poses and compressed trace guides. Guide capture can consume considerable disk space. Omit both for a lightweight check.

~~~powershell
$dir = 'out/combat/review-01'
$env:ENGLANDRPG_COMBAT_POSES = '1'
$env:ENGLANDRPG_COMBAT_GUIDES = '1'
.\out\EnglandRPG.exe --showroom @pair --width 1280 --height 720 --validate --smoke-village $dir --mute
python tools/combat/guides.py $dir $pair[1] $pair[3] --label Showroom
~~~

[replay.py](replay.py) wraps the same run for any build, indoors or with `--village`, and records which rendering options were used on its command line.

[blood.py](blood.py) cuts either man at a chosen place and saves close pictures while he bleeds, drips and dries. The fight runs at its real rate and stands still while each picture settles, so half a minute of bleeding takes a few seconds.

~~~powershell
python tools/combat/blood.py out/EnglandRPG.exe out/combat/blood-01 --scene wool --village
~~~

`--scene` selects `linen`, `wool`, `face`, `arm`, `thigh`, `blade`, `moving` or `fall`. The sets `none`, `one` and `eight` give the cost of that many wounds in `blood.json`. There `thread_ms` is the work of the blood thread for each picture and `waited_ms` is how long the fight had to wait for it. The player wears linen alone and the opponent wool over linen. `--script` takes a file with your own cuts and cameras, in the form of the `script.json` that each run leaves in its folder. `--start 2.2 8.5 2.2 14` places the player in the lane of the settlement, facing along it. A fight normally begins on the grass beside it.

[guides.py](guides.py) uses Python, NumPy, Pillow and OpenCV. Inspect `zones.png` and `analysis.json` with the actual colour frames. The depth, reprojected motion and pose trails help locate suspect regions. Check the native frames before interpreting a visible-skin sample near a collar or cuff. Use `--village --third-person` in place of `--showroom` for the settlement. `ENGLANDRPG_COMBAT_SETTLE=1` extends capture to nine seconds. Timings with validation or readbacks do not measure live frame rate.

In the [configured build shell](../../docs/running.md#first-build), use the same manifests and a recorded full-grip run to enable the local tests.

~~~powershell
$env:ENGLANDRPG_PLAYER = $pair[1]
$env:ENGLANDRPG_OPPONENT = $pair[3]
$env:ENGLANDRPG_GRIP_POSES = "$dir/poses.ndjson"
$env:ENGLANDRPG_ARM_DUMP = 'out/combat/analysis-01'
cargo test --release --locked combat -- --include-ignored --nocapture
$dump = $env:ENGLANDRPG_ARM_DUMP
python tools/combat/loads.py "$dump/pair-60-100.ndjson" "$dump/pair-60-25.ndjson" --labels 'Full grip' '25% grip' -o "$dump/loads.png"
~~~

**Known failure at this checkpoint.** The fitted replay records four contacts from five full-grip swings at 30, 60, 90 and 120 Hz. The final states diverge. Read the [project handover](../../docs/production/handover.md) before changing solver tuning. A green test result currently verifies the mechanical checks and output generation, with no assertion of equal outcomes across cadences.
