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

While both men are loaded, Options has a **Fight physics** page. It sets overall grip, each finger and the thumb, wrist, elbow, shoulder, both legs and ground traction from 0 to 100%, separately for the player and the opponent. Click or drag a slider, use its buttons, or use the arrow keys with Home, End and Enter. Every change takes effect together when the fight resumes. A dropped sword or a fallen man comes back only with **Restart fight** or R, which keep the chosen values. The values last until you quit and are never written to the saved display and audio settings. Without a second man the menu has no such page.

For a new run, append `--grip 25`, `--thumb 0`, `--wrist 0` or `--traction 0` individually to test different constraints. The other controls are `--shoulder`, `--elbow`, `--lead-leg` and `--rear-leg`. Values are percentages from 0 to 100, apply to the player and set the starting point of the Fight physics page. Restore on that page returns to 100%, not to the command line.

## What the simulation measures

- The [Royal Armouries IX.13 entry](https://royalarmouries.org/collection/object/object-29) informed the sword dimensions and mass. The blade, hilt and surface finish are original [BlenderCLI geometry](../blender/arming_sword.py). `python tools/combat/inertia.py` integrates the generated shells. The balance and inertias depend on estimated material distribution.
- [MS I.33](https://wiktenauer.com/wiki/Liber_de_Arte_Dimicatoria) and [Fiore's one-handed material](https://www.wiktenauer.com/wiki/Fiore_de%27i_Liberi/Sword_in_One_Hand) provide comparative movement references. Neither documents a fight at Wharram Percy. [Modern practice footage](https://thearma.org/Videos/NTCvids/testingbladesandmaterials.htm) supplied timing observations. [motion.py](motion.py) measures image change and optical flow. It cannot measure contact force or identify impact time on its own.
- The gesture requests a pose. The seven coordinates of the weapon arm respond to gravity, contact, inertia, passive stops and 25 aggregate muscle paths. The design draws on [upper limb modelling](https://mobl.wordpress.ncsu.edu/files/2018/06/Holzbaur2005.pdf#page=4) and [force and velocity curves](https://opensimconfluence.atlassian.net/wiki/spaces/OpenSim33/pages/53674396/Characteristic%2BMusculotendon%2BCurves). The fitted angles, capacities, fatigue and controller gains are game parameters.
- Five digit controls drive the visible finger chains. Deep and superficial flexor paths cross [different hinges](https://pmc.ncbi.nlm.nih.gov/articles/PMC4981463/). Gripping changes the [wrist moment](https://pmc.ncbi.nlm.nih.gov/articles/PMC6755327/) and [wrist posture affects available force](https://pmc.ncbi.nlm.nih.gov/articles/PMC6920170/). Sixteen opposed contacts transfer impulses to the rigid sword. Missing thumb opposition, slip or excess rotation can release it. A loose blade may miss, glance off or hit its former holder.
- Five samples under each boot bound support and available traction. [Extrapolated centre of mass](https://pubmed.ncbi.nlm.nih.gov/17935808/) informs the balance estimate. Gait targets and trunk motion remain controlled. Collapse uses a constrained articulated fall.
- The 8 mm rest-space field combines the fitted skin and clothing with internal tissue categories. The moving blade sweeps the posed field. A hit can generate a reaction, local marks, droplets, accumulating loss or immediate collapse. These are fictional game rules with unitless injury tuning. The field is an approximation of the body and the fitted cloth at rest. It has no clinical validation.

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

## One clock for the whole fight

[bout.rs](../../src/viewer/bout.rs) advances both men, their feet, muscles, blades and wounds together, 120 steps a second. The blade divides each step into three. Every key, press and drag keeps the time at which it reached the window and takes effect on the first step after that. A draw blends the two steps around its own time, so any display rate shows smooth motion without changing the fight. The view turns with the pointer at once. A pause shows the same moment until the clock resumes, and a stall never replays more than an eighth of a second.

`combat_ends_the_same_on_every_display` plays the same five swings at 30, 60, 75, 90, 120, 144 and 240 Hz and with three uneven sequences. The complete report and the final pose of both men must match exactly. It runs in the standard suite with two rounded stand-ins. The ignored version repeats it with the local fitted men. Equal results do not make the injury rules realistic. A few milliseconds in a swing can still separate a standing man from a fallen one.
