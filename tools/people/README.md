# Village character review

The first adult is an illustrative fitting for [gate 5](../../docs/production/plan.md). He has no attributed identity. The ordinary game and Studio still open without a character pack. The mesh, maps and captures stay in `out/`.

## Prepare a local fitting

Build the native renderer as described in the [project README](../../README.md) and prepare the Village. Use Python 3.11 or newer with NumPy 2. The upstream [HumanGenProc draft](https://github.com/SamG-Coder/HumanGenProc/pull/2) describes the optional native exporter and verified public Full bake. Take its commit [`0a90a45`](https://github.com/SamG-Coder/HumanGenProc/commit/0a90a45752acfcf0aa7112d12994dd1a4e56219b), and leave `--natural-groom` out of the commands below, because that exporter does not know it. Our own men come from commit `6d629f4`, which adds the flag and writes all men but 3 and 4 with it. That commit is only on our computer and has not been published, so nobody else can make the same files yet. Do not substitute the decimated viewport or an internal anatomy export. Keep [the model credit](MODEL-CREDIT.txt) and the upstream public alpha notices with local copies.

In the HumanGenProc checkout, after staging the verified public site, run

```powershell
cargo run --release --locked -p human-host --features native-exterior --bin export-exterior -- .local/site/HumanGenProc/assets/bake 1 .local/english-01.hge --short-cover --natural-groom
```

From the EnglandRPG root, adjusting the sibling path as needed, run

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/first
./tools/people/review.ps1 out/people/first/resident.json
```

`--natural-groom` gives scalp hair, beard, brows and lashes loose borders and single tapered hairs for close views. [Hair](../../docs/engineering/hair.md) explains how the engine lights them. A pack exported without the flag still loads and keeps the earlier groom.

`--age 48` for `prepare.py` lets the years show on the skin of the head and the hands: folds beside the nose and the mouth, lines across the brow and the neck, a fan beside each eye, broad marks of the sun and more red threads. It goes from 30, where nothing changes, to 65. How deep each fold lies is chosen by eye, not measured.

Choose a fresh output directory per fitting. Pass `-Side Left`, `-Side Right` or `-Side Back` to the viewer to start in profile or behind him. The default is the front. Use `-Neural` only with the optional local neural rendering runtime. Super Resolution uses DLSS Quality. Skin, hair, eyes and cloth have their own material settings in the existing neural layer menu. `-SmokeFrames 68` tests presentation in a hidden window with Vulkan validation enabled. Quit the viewer before removing a local fitting. The normal Village needs none of these files.

## Play in third person

After exporting the full exterior above with `--short-cover`, make a fresh walking fit with the shirt, hose and boots. The linen braies come with the base fit. The player launcher reads this directory on each launch.

~~~powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/player --walk --wear hose boots shirt
.\ThirdPerson.cmd
~~~

[Movement and camera controls](../../docs/running.md#third-person-walk) apply in the regular Village. Here `--walk` prepares the skeleton and clothing. At play time the controller places each foot on local terrain and drives the pose from the distance actually travelled. The contact event selects which boot to sample for sound. Orbiting and camera collision never move the wearer.

To record a six-second walk, run, stop and turn through the live viewer, use a new output folder. Leave about 5 GiB free for the raw frames at 1440p.

~~~powershell
.\ThirdPerson.cmd --smoke-village out/people/player-review --record movie --validate
~~~

The review writes a 60 Hz path to `travel.json`, selected frames as PNGs, uncompressed RGBA frames to `preview.rgba` and the matching mix to `sound.wav`. Omit `--record movie` to skip the raw video. The subsequent viewpoint checks stay out of the recording. For a geometry check, set `PEOPLE_TRAVEL` to that JSON file and `PEOPLE_WALK` to the same player manifest before the [GPU fitting check](#walking-fit). Unset `PEOPLE_TRAVEL` to return to the authored inspection walk.

## Fit both duel participants

The second man is a fictional adult resident of Wharram Percy in September 1368.
The player wears a linen shirt and the second resident wears a wool cote over
linen. Both use the complete fitted exterior and opaque base cover. The two
review directories below are separate from `out/people/player`.

Use the [HumanGenProc exporter](https://github.com/SamG-Coder/HumanGenProc/pull/2)
and verified public Full bake described above. In the HumanGenProc checkout
export both men, or skip the first command if you already exported English 1.

~~~powershell
cargo run --release --locked -p human-host --features native-exterior --bin export-exterior -- .local/site/HumanGenProc/assets/bake 1 .local/english-01.hge --short-cover --natural-groom
cargo run --release --locked -p human-host --features native-exterior --bin export-exterior -- .local/site/HumanGenProc/assets/bake 6 .local/english-06.hge --short-cover --natural-groom
~~~

Return to the EnglandRPG root. These commands assume adjacent checkouts, the
prepared Village and Python with NumPy and SciPy. Adjust `$human` for another
location. Each call to `prepare.py` needs a new directory. Keep the notices
and model credit in both.

~~~powershell
$human = '../HumanGenProc/.local'
$player = 'out/people/duel-player'
$second = 'out/people/second'
python tools/people/prepare.py "$human/english-01.hge" $player --walk --wear hose boots shirt
python tools/people/prepare.py "$human/english-06.hge" $second --walk --wear grey-hose waxed-boots cote girdle
foreach ($fit in $player, $second) {
    Copy-Item -LiteralPath "$human/site/HumanGenProc/NOTICES.txt" -Destination "$fit/HUMANGENPROC-NOTICES.txt"
}
~~~

For the duel, add the local contact data to each fit. With the verified
**uncompressed** Full pages in `fitted-e-raw/bake`, use the same PowerShell
session and run

~~~powershell
$raw = "$human/fitted-e-raw/bake"
python tools/combat/anatomy.py $raw "$player/resident.json" "$second/resident.json"
~~~

This writes one `anatomy.hga` beside each manifest. Each file is bound to
the fitted character and its equipment. Refit and rebuild the contact data
after changing the clothes. For the compressed public site pages, follow the
[combat preparation instructions](../combat/README.md).

These are the SHA-256 digests of the inputs used for the local fits. The page
reader also verifies each chunk against the Full manifest.

| Input | SHA-256 |
| --- | --- |
| English 1 HGE2, only with our unpublished exporter | `2f2fcd5b221cb6675e89c641ee93d6e975b48a93cdea780b7152a6363070bf45` |
| English 6 HGE2, only with our unpublished exporter | `4fd1abb61a5222f7e936098ff1dc411a3df49cbf7f28d2b853d07d227ca0e10a` |
| English 1 HGE2 without `--natural-groom` | `76250894fc9bcebb3121fe6a562532d061abd49f0174c5c3f918a86c6aa8c8c3` |
| English 6 HGE2 without `--natural-groom` | `48d257292cf4f06c0bda58d0a2897a0739c4d6f5f0e74cce5a3e21d29dd1ef64` |
| Full `full.json` | `41db0384122479a99a953c2189e9d5a519401cc2e3ae09c83da128e4cac20daf` |

### Clothing choices

The `cote` selection fits the linen shirt first, then a separate long-sleeved
wool tunic with a deeper front slit and a flared hem. Both have their own
cloth mesh, movement limits and fitted sleeve joins. The optional `girdle`
gathers the wool, fits a leather strap over it and adds a rigid iron buckle.
Its keeper, turned edges and punched strap end follow the leather. Leave off
`girdle` to fit a loose cote, or replace `cote girdle` with `shirt` for the linen
outer layer. Each hose and each shoe has a separate slot. The grey hose has
extra fabric at the knee and ankle, and the waxed boots have shorter quarters
and a closer fit. Use `hose` and `boots` for the first resident's cuts.
Refit after changing the wearer or layers so the sleeves and enclosed pieces
still clear each other. Keep each fitting and its model notices together.

The same cote comes in four cloths. `cote` is blue, `russet-cote` brown,
`grey-cote` undyed and `madder-cote` a dull red. Only the colour differs. The
statute [M18](../../docs/history/sources.md) names russet and undyed blanket as
the cloth of ploughmen and shepherds in 1363. Which man wears which is ours.

`blue-hood`, `russet-hood`, `grey-hood` and `madder-hood` add a hood of thick
wool with a cape over the shoulders. It needs a cote below it. The solver
raises the hood over his head, draws the edge at the face back and lets it
fall, so it lies round his neck as a man leaves it at work. This takes about
two minutes. Each cloth has its own folds and its own length of tail. The hood
shares the texture of the cote, because the game has room for the skin and four
cloths of one man.

`purse` hangs a small leather purse on the girdle, in front on his left. The
hood and the purse follow the moving cote. What is known about them and what is
ours stands under [Hood and purse](../../docs/history/people.md#hood-and-purse).

A sword hangs from a belt over the shirt where no cote is worn. `belt.py` gives
a finished man the same shirt once more, gathered under a strap, and the strap
with its buckle. Nothing else of him changes. He owns both shapes of the shirt,
and the engine shows the gathered one while he has a girdle on and nothing over
it. The contact fields have to be baked again, because they belong to one list
of items.

```powershell
python tools/people/belt.py out/people/first out/people/first-belted
python tools/combat/anatomy.py $raw out/people/first-belted/resident.json
```

### A woman

```powershell
python tools/people/woman.py MAN.hge ellen out/women/ellen.hge
python tools/people/prepare.py out/women/ellen.hge out/women/ellen --walk --wear boots madder-kirtle
```

`woman.py` changes the export of a man into that of the woman whose numbers
stand in its table. `cover.py` puts linen in the place of her skin from below
the neck to the knee, and `plaits.py` grows her hair. A woman is always fitted
in smock and kirtle, and the files hold no skin below the linen. `cover.py`
needs scikit-image. `fair.py` gives her the skin of the town at the end, and
`python tools/people/fair.py FOLDER` does it again for a finished one, full or
light, and prints the tones. Where the numbers come from stands in
[The women](../../docs/engineering/people/women.md).

### A nobleman and other ranks

What men of rank wore stands in [Dress and rank](../../docs/history/ranks.md).
`cotehardie` is a short padded coat of figured silk with gilt buttons down the
front and along the forearms. `parted-hose`, `pointed-shoes`, `hip-belt` with a
dagger, `dagged-hood` and a `mantle` lined with fur go with it. The last three
need the coat. Gilt and silk are told apart from wool by how much a point
reflects, see `shaders/fabric.glsl`, so buttons and plaques belong to the same
item as the cloth or leather that carries them.

`attire.py` gives a finished man other clothes. His body is linked and not
copied, so several men can share one on the drive. He keeps the stance of the
first fitting, which therefore needs a coat of the same width and shoes.

```powershell
python tools/people/prepare.py $export out/people/base --walk --age 28 --wear hose boots cotehardie
python tools/people/attire.py out/people/base out/people/noble --wear parted-hose pointed-shoes cotehardie hip-belt dagged-hood mantle
```

### People of a market

These pieces dress the men of York. They go with `hose` and `boots`, or without both for a man with bare legs and feet.

| Man | Pieces |
|---|---|
| Merchant | `gown girdle purse felt-hat`, a gown to the calf over a shirt, with fur at its edges and silver buttons |
| Craftsman | `green-cote linen-apron coif`, or `leather-apron`. An apron has its own band and takes no girdle |
| Servant | `parted-cote girdle blue-hood`, a cote of two dyes with a seam down the middle |
| Poor man | `grey-cote patches linen-girdle` |
| Grey friar | `habit cord friar-hood`, one wide layer to the ankle without linen |

`robe.py` cuts the gown and the habit, `apron.py` the apron, `sash.py` the linen band and the rope, `mending.py` the patches, and `headwear.py` coif and hats. Coif and hat are stiff, belong to the head and hide the hair below them by a list of their own. They work for women as well: `headwear.coif(folder, body, skin, h)` and `apron.make(folder, outside, motion, waist, low, kind)` know nothing about the garment below.

`hood-up` with any hood leaves it on his head. That is for light forms alone. There the cloth follows the joints, and in the full model the hood would stay behind when he turns his head.

### Closer hose and braies for a finished man

```powershell
python tools/people/refit.py out/people/first-belted out/people/first-close --loose hose=0.1 braies=0.1
```

`wardrobe/loose.py` says how loose each garment sits: 0 is as close as its cloth
can lie, 1 hangs as the first fittings did. `refit.py` cuts the braies and the
hose of a finished man anew by that and links the rest of him, which takes about
six seconds. Close hose go up over the seat and are tied to the girdle in front
and behind. The braies are cut over the lining in his body file, so nothing else
is needed. Light people made from him want `light.py` again.

### New shirts for a finished man

```powershell
python tools/people/reshirt.py out/people/first-belted out/people/first-new-shirt
```

`reshirt.py` hangs the loose shirt again as `wardrobe/shirt.py` cuts it at that
time, and also the gathered one with its strap and buckle if he owns it. Use it
after a change to the cut. It never writes into the first folder and wants a
new one of about 1 GB for the second. The two shirts are fitted at the same
time, which took 92 to 134 seconds beside other work. Windows has to promise
4 GB for it, of which 1 GB is in use.

* The mesh with its marks of wear, the `.cloth` file and the list of hidden
  strands (`.cover`) come from the shirt. Strap and buckle follow the gathers
  below them. Wherever the loose shirt shows a strand of hair, the gathered one
  shows it too.
* The contact fields hold the cloth of all that he owns and the seal of
  `resident.json`. The skin and the clothes in them are read again from the new
  folder. The inside of his body is taken over from the old fields, so this
  needs no baked pages. The result is the same as that of `anatomy.py`. A man
  without contact fields gets none.
* Everything else is copied, and his items keep their order and what he wears.
  The engine finds out for itself which skin and cloth lie out of sight.

With an unchanged cut the same man comes out. A man who owns a cote is refused,
because his shirt and his cote hang as one cloth.

On some builds the upper arm lies so close to the ribs that the hung cloth
catches in itself there. After twenty vain rounds the two layers may be
pressed closer together where they cross, by up to six tenths of their usual
room. A cote that comes free before that is not touched by it.

### Armour

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/armed --walk --wear hose boots aketon mail girdle bascinet
```

`aketon` is the quilted coat and is worn instead of a shirt. `mail` and
`bascinet` need it below them. The `girdle` then goes round the mail. The arms
stand off by 12 degrees, which leaves room for padding and mail on both sides
of the armpit, so nothing else fits this man afterwards without a new fitting.
[Armour of a paid man](../../docs/history/armour.md) says what each piece
follows and what is ours.

```powershell
python tools/people/harness.py out/people/player out/people/player-with-harness
```

`harness.py` gives the same pieces to a finished man who keeps his body, his
clothes and their fit. It opens his arms for the fitting the way the engine
does, and brings every piece back to the rest pose that all his clothes share.
The engine opens his arms again while he wears the coat. He owns the harness
and has it in reach, or wears it from the start with `--worn`. Shirt, cote and
girdle do not show below the coat. Run
[anatomy.py](../combat/anatomy.py) on the new folder afterwards.

* `aketon.py` cuts and hangs the coat like a shirt. The hung surface is the
  middle of the padding. The quilting swells out from it between the seams and
  lies flat where arm and body press on it.
* `links.py` makes one link of iron, flattened, with its overlap and rivet.
  `mail.py` hangs the shirt as heavy limp cloth, puts a link at every place of
  the pattern and draws the links together until each reaches the four that it
  goes through. Holes at the armholes get single links. Where the shirt hangs
  clear of the coat, inside its folds and below the armpits, the coat has rows
  of links of its own, so that no padding shows when he lifts an arm. All links
  ride on the moving coat.
* `bascinet.py` shapes the skull round the head of the wearer. `aventail.py`
  hangs the mail collar from its edge link by link, lets it move by itself and
  leaves out the hair that lies below the iron.

`python -m unittest test_armour` in `tools/people` checks all of this without
a model.

### Evidence and interpretation

- The [Luttrell Psalter, Add MS 42130, fol. 74v](https://commons.wikimedia.org/wiki/File%3ATwo_men_threshing_sheaf_-_Luttrell_Psalter_%28c.1325-1335%29%2C_f.74v_-_BL_Add_MS_42130.jpg)
  shows two threshers a few decades earlier. It informs the belted silhouette
  and blue cloth. The figures are barefoot. The footwear here uses the separate
  turnshoe reconstruction described below.
- [The Material Culture of English Rural Households, chapter 6](https://orca.cardiff.ac.uk/id/eprint/164492/1/the-material-culture-of-english-rural-households.pdf#page=220)
  connects plain wool tunics with workers and records linen shirts over a
  wider period. [Cadw's clothing guide, pp. 2–3](https://cadw.gov.wales/sites/default/files/2019-05/Clothes.pdf#page=3)
  illustrates the linen braies and individual hose beneath them.
- [Ottaway and Rogers, *Medieval Finds from York*, fig. 1468](https://www.collections.yorkarchaeologicaltrust.co.uk/files/original/74504/GB2837-PUB-AY-17-15-Medieval-Finds-from-York_P-Ottaway-N-Rogers.pdf#page=238)
  describes D-shaped iron frames from Bedern, including 14093 and 14096.
  The latter has a looped pin and a 32 × 33 mm frame. The 24 mm strap, keeper,
  colour, twill, folds and exact cut are reconstruction choices. No excavated
  outfit or documented owner is assigned to this resident.

## What gets built

- `exterior.py` reads HGE2 skin, eye, groom and opaque fitted cover draws. The converted exterior keeps every evaluated guide as a ray-visible tube. It leaves out points that a strand does not need to stay within 0.02 mm of its full curve, which are mostly on the short, straight hairs of the body. The atlas carries base colour, tangent normals and roughness. The separate material ranges are retained in the manifest.
- `skin.py` repaints skin while a fitting is made. It reads melanin and blood from the generator's own colours and lays them down again with freckles, hair roots, veins, creases, lips and nails. Everything follows the rest position in millimetres, so a second run gives the same bytes. Skin outside the atlas takes the matching tint and carries its rest position in the free coordinates, so the pores of `shaders/skin_surface.glsl` cover it too. Older fittings load unchanged and get pores on the atlas alone. `grain.py` holds the noise and the chart tools.
- `eyes.py` paints the iris and a veined white, and closes four gaps around each eye. A small mound fills the hollow at the inner corner. The inner edge of each lid comes to rest on the globe. The wet film runs smoothly from the white over the rim of the cornea, and the upright rim of the white sinks beneath it. No point moves by a millimetre, no triangle is added and the rest of the face keeps its shape.
- `footing.py` tests the four foot contact patches against the actual Village triangles. `rig/` fits the shoulders, forearm twist, fingers, and individual toes to the selected stance. `--bind` preserves the unposed fitting for inspection.
- `wardrobe/` cuts and welds the linen panels, relaxes their strain and bending constraints, and builds the cloth surface, folded return, stitches and drawcord. The short braies are an interpretation of [medieval men's linen clothing](https://cadw.gov.wales/sites/default/files/2019-05/Clothes.pdf#page=2). The precise cut, weave, dye and knot are art choices. The long protected cover can also be inspected by omitting `--short-cover` at export.
- `resident.json` contains one body plus separate garment slots. A replacement item needs the same fitted wearer and bind convention. He wears no more than one item in each slot. Others for the same slot say `"worn": false`. The living village loads all of them so that he can change, and every other mode only what he wears. Keep the body and its opaque cover together. Prepare a new directory for a new wearer.
- `look.py` takes twelve matched stills of one fitting with any build, offscreen at the gallery settings, then pairs two folders as a before and after sheet. Use `--neural` for a separate Neural Rendering set. The setting is recorded beside the pictures.
- `falls.py` renders thirteen recorded [falls in the village](../../docs/engineering/motion/falling.md#see-it-in-the-village) as strips of ten moments and, on request, as films.
- `review.py` writes matching `standing`, `linen` and `detail` route and keyframe files. For the first two use 960 × 1440. Detail views were reviewed at 2560 × 1440. Route cameras are stationary between cuts. They test the fit without claiming a walking result.
- `steady.py` films a slow turn round one resident and measures whether the detail of the skin stays in place, keeps its strength and never flashes. See [pores that stay on the skin](../../docs/engineering/motion/skin.md).

## Verification

```powershell
python -m unittest discover -s tools/people
cargo test --release --locked
```

The model-free tests cover scene height queries, separated guides, chart boundaries, panel seam continuity, stitch normals, protected import failures and camera matching. Inspect the fitted geometry in motion before accepting a garment or adding a wearer to the settlement.


## Walking fit

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/walk --walk
./tools/people/review.ps1 out/people/walk/resident.json -Side Left -Neural
```

The optional walk starts at the fitted position and traverses a short strip of ground. It ends at ease, with the weight on one leg. Pick an unobstructed lane when changing the origin. This checks the terrain under the feet only. It does not plan a route around obstacles. Omit `--walk` for the original stationary fitting.

* `rig/steps.py` samples terrain triangles under the two sides of the heel and the ball, fits support planes and measures the rolling heel and toe clearances. Each man turns his feet out by a few degrees of his own and rests with one of them a little ahead. The resulting plan lives in `resident.json`. A fitting made before this rests on parallel feet until its steps are planned again.
* `src/people/` evaluates support intervals, solves two-link legs, transfers weight and poses the spine, shoulder girdle and arms. A fixed-rate height envelope anticipates changes in support. The interactive clock is independent of the wind switch. It advances the live gait in whole steps of 1/120 s and looks ahead on a copy for a draw between two of them, so the display rate cannot change a footfall. Recorded routes use the environment clock in seconds.
* `src/accel/articulate.rs` supplies the palette to `shaders/articulate.comp`. The same posed geometry drives primary, shadow and reflection rays. Store the preceding surface position separately from the instance transform so changes within a limb have motion vectors. The scalp follows the head. Fitted eye surfaces turn independently on the 58-joint walking rig. Its last five joints are the four lids and the front of the ribs and belly, which a breath moves forward. Older packs keep their original rigid eye groups.
* `digits.rs` gives each finger three pivots registered to the relaxed hand.
* `life.rs` holds what a body does of its own accord. He rests on one leg and changes over every eight seconds or so, breathes, sways, and lets his arms hang close with the two hands unlike each other. No hand comes nearer to the hips than in the fitting, so `dress.spread` still decides its room beside the skirts. Breath opens the ribs and moves the belly. It deepens with work and calms slowly. All of it is a function of the time and of his height, so a seek or a pause shows the same man, two men never move alike and a change of clothes leaves his habits alone.
* `gaze.rs` moves the eyes in jumps with rests between them. The head follows a moment later. On the walk he uses the coming footfalls, and the pursuit window uses the same route on a seek. A deliberate reach needs its own target and contact checks.
* `lids.rs` reads the opening of each eye from the skin when a fit is loaded. It weights the lids, the lashes and the wet lining to four lid joints that turn about the centre of the eye. Skin without an opening keeps its usual weights and never blinks.
* `poise.rs` does the same for a man behind a weapon. His eyes stay on the other man, the empty hand balances the cut, and fatigue and blows show in his breath, shoulders and grip. An arm he can no longer use hangs and swings by its own weight. A cut in progress keeps its exact path.
* `walking-route.json` follows a single walk from two sides, front and rear at 60 Hz. Use the portrait review aspect ratio of 2 to 3. The associated keys select inspection frames. The standing routes hold the initial pose for a walking fit.

For an optional GPU fitting check, prepare the Village and the local fitting first. Use a new output directory for each run. The test compares previous positions through motion, a hold and a seek. The Blender check compares sampled garment triangles against earlier sections and reports edge extension for edges longer than 0.25 mm.

```powershell
$env:PEOPLE_WALK = 'out/people/walk/resident.json'
$env:PEOPLE_CHECK_DIR = 'out/people/walk-check'
cargo test --release --locked posed_surface_history -- --ignored
blender --background --factory-startup --python-exit-code 1 --python tools/people/inspect_motion.py -- out/people/walk-check
```

The fitting samples are local geometry derivatives subject to the same model credit as the fitting. The checks do not cover every intermediate time or certify natural movement. Inspect the replay as well.


## Live cloth

The short braies on a newly prepared walk include a `.cloth` file beside the mesh. Swap the item with its matching mesh, map, fabric name and attachment data. The body always keeps its own opaque fitted lining. Static pre-existing fits and walking packs without a fabric entry still load.

`wardrobe/weave.py` registers a coarser shared grid to the sewn panel coordinates. The separate cuff returns and running stitches retain the same coordinates as the edge they follow. A tied accessory has a fixed fastening. The complete high-resolution textile is still present in ray queries.

`src/people/cloth/` validates the node budget and attachment ranges. One pass over the precomputed warp and weft springs on each 120 Hz step limits strain relative to the moving support. Wide panels have bias links across each quad as well. Gravity, drag, rain drift and friction act on the offset from the fitted shape. The renderer interpolates adjacent steps. The solver constrains each node against its registered side of the fitted surface. This supports close-fitting garments with bounded travel. Loose layers need their own collision and clearance checks. A backwards seek or long discontinuity starts a bounded pre-roll. The response coefficients are tuned for this reconstruction without measured historical cloth samples.


### Separate wool hose

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/hose --walk --wear hose
./tools/people/review.ps1 out/people/hose/resident.json -Side Left -Neural
```

Choose `hose-left` or `hose-right` for a single-leg fitting. Left is the wearer's left. Each entry has its own mesh, map and live cloth file. The current cut uses the short linen as its support. Fit against the same undergarment when changing the wearer. Changing a fabric name alone would leave the wrong cut.

[Cadw's account of single-leg hose](https://cadw.gov.wales/sites/default/files/2019-05/Clothes.pdf#page=3) informs the individual pieces and their attachment to the breech girdle. The [medieval tailoring reconstruction](https://codex.siah.ac/uploads/short-url/6eY5Q0ZnzZcMlAD0ipJQyWellm.pdf#page=104) informs the bias cut. The ankle finish, precise point, brown shade and twill are fitting choices for this worker. No specific pair is attributed to a recorded resident.

* `wardrobe/fit.py` slices the visible skin and underlying pieces in millimetres. `hose.py` shapes the rising top line, rear seam and cord fastenings. Turned edges and individual stitches share the main cloth coordinates. The swatch has its own normal and roughness response.
* Fit from the inside out. On load, each new garment reserves clearance near corresponding outward-facing patches of an underlayer. This limits the free travel available to the underlayer only where it is covered. It does not perform general triangle self-collision. The two tie ends stay anchored and the free span can bend.
* Check the deepest knee bends, the back and inside of each thigh, the two fastening points and the fingertips at the end of the step. `inspect_motion.py` checks the sampled intersections and reports the largest local edge stretch separately. Passing an overlap check does not imply zero local stretch.

### Material controls

With the local neural feature enabled, open **Options → Upscaler → Neural rendering → Surface layers**. Fitted linen and wool have independent controls alongside skin, eyes, hair and leather. Unclassified cloth keeps its original Textiles controls. The first visible material selects the layer. These are masks and optional trace samples for one full-frame neural evaluation. Each layer has a reset. Restore defaults on Surface layers resets the complete mix.

For a diagnostic run use `--nr-view layers` to see the assignments. With `--nr-view samples --nr-layer wool=97,33,94,4 --nr-layer linen=100,28,100,2`, orange means four paths and green means two paths. These are diagnostic overrides. Normal clothing uses the automatic path budget.

The optional `swatch` field names a local material file without its extension. Several pieces can share the same swatch. The loader keeps one copy in the resident map budget, regardless of how many pieces use it. A piece with its own `surface` still loads the map named after its mesh.


### Threads, hide and wear

[Linen, wool and leather](../../docs/engineering/people/fabric.md) gives the thread counts, the shading and the measurements. `cut.py` drafts the shirt and the cote flat and `chart.py` flattens the other pieces, so a thread has its real width everywhere. `textile.py` and `leather.py` draw the swatches, with the shared parts in `swatch.py`. `wear.py` marks each piece by its place on the body with sweat, dust, mud and rubbing. It changes tint, roughness and reflection, never the shape.

## Side-laced boots

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/boots --walk --wear hose boots
./tools/people/review.ps1 out/people/boots/resident.json -Neural
```

Use SciPy for the boot pattern solver and the chart tests (tested with 1.18.1). Each boot occupies its own slot. Fit the pair together to recompute the height and foot roll of the walk. Omitting `hose` measures the last against the feet alone.

The [London Museum boot dated 1330–50](https://www.londonmuseum.org.uk/collections/v/object-142701/boot/) informs the inner opening and the separate ankle extension. Compare the [York finds](https://www.collections.yorkarchaeologicaltrust.co.uk/files/original/74505/GB2837-PUB-AY-17-16_Leather-and-leatherworking-in-Anglo-Scandinavian-and-Medieval-York_Q-Mould-Ian-Carlisle-and-E-Cameron.pdf#page=159). The dye, number of holes, lace path, knot, measurements and wear are reconstructions. The laces of the London example have not survived.

* `wardrobe/last.py` builds sections over the toes, sole, instep and hose. `boot.py` turns the edge into the sole and cuts actual holes through the leather. Laces share the simulation with the upper. The sole follows the articulated foot and toe. The upper has a tighter limit over the instep.
* `wardrobe/chart.py` unrolls the two sections independently at their stitched join. A conformal solve followed by local rotations preserves grain scale on the curved surface. Check the refined chart for foldovers before writing it. Both feet use the same calfskin swatch with separate wear in rest space.
* The manifest stores the fitted sole height and two initial roll corrections. Older barefoot walks retain their previous defaults. Regenerate the step plan with the fitted soles whenever footwear changes.


## Linen shirt and articulated sleeves

```powershell
python tools/people/prepare.py ../HumanGenProc/.local/english-01.hge out/people/shirt --walk --wear hose boots shirt
./tools/people/review.ps1 out/people/shirt/resident.json -Side Front -Neural
```

The reconstruction uses a loose, collarless shirt with set-in sleeves, a deeper front neckline and a turned opening. It has no gusset under the arm. [How a linen shirt was cut](../../docs/history/linen-shirt.md) says what is known and what is ours. See the [shirt construction in Sarah Thursfield's tailoring guide](https://codex.siah.ac/uploads/short-url/6eY5Q0ZnzZcMlAD0ipJQyWellm.pdf#page=72). This guide describes a range of reconstructions across several centuries. The slit length, tone, fit and individual folds are choices for this worker. A shirt-only fitting makes the layers underneath a coat easier to inspect.

* `cut.py` holds the flat pieces of the shirt and the cote in millimetres of cloth: front and back, four half yokes that meet along the shoulders, and two set-in sleeves. Ease, sleeve width and length are numbers in `shirt.shape` and `cote.shape`. The armhole of the shirt is short and high, the seam of its sleeve lies 7 cm out on the arm and the head of the sleeve is low. A lower head leaves more cloth below the arm. The coats keep the deeper armhole of `cote.pit`. Four narrow gores in the front and four in the back widen the skirt from the waist down. Every piece is one grid, so the grain follows the cut, and sewn edges have equal lengths.
* `hang.py` sews the pieces on the standing man and lets them fall. Threads hardly stretch, the weave shears easily, and linen and fulled wool bend with their own stiffness, weight and sharpest fold. A felled seam resists bending more than plain cloth. The skirt starts with one uneven fold at each gore. A belt pleats the remaining width of the cote. The arms start lifted, come down, bend a few times and return, so folds stay at the armpit, inside the elbow and above the cuff. A firm facing round the slit keeps the neck line in one curve. This takes one to two minutes per garment.
* `tangle.py` finds cloth that has passed through itself, as deep in the armpit, and smooths the few nodes around it. A garment that still crosses itself is refused.
* `sewn.py` finishes the hung surface with felled seams, turned hems, a neck band and hand stitches. Wool and linen of the cote hang as one heavy cloth. The linen follows the wool closely behind its face, deeper only near the cuffs and the neck where it shows. In a fold that is too sharp for both, the layers are pressed together and the fold is opened until no thread of the linen crosses the wool.
* Linen on a man who works in it is never smooth. `shirt.crushed` says where the cloth gets pressed together: inside the elbow, across the lap, in the small of the back and under the arm. `sewn.creases` puts short keen creases there that run straight and turn at a point. They end before a hem and never reach into the body.
* The stance reserves space for the sleeves. The arm bind transform accounts for that spread at the wrist and all finger pivots. A bare fitting retains its original stance. Use pieces made for the same stance.

### Cloth that hangs

The shirt and the cote hang from the wearer at run time (`src/people/cloth/hung.rs`). The braies, hose, boots and girdle keep following the skin with a small free movement. At a sharply bent hip or knee their joints alone would carry them through it. [close.rs](../../src/people/cloth/close.rs) poses the skin below as well and keeps them on the outside. Over 26 recorded falls this brought the skin that shows through the hose from 15 to 9 cm² on average.

* `motion.py` writes the coarse grid of the cut to a `.cloth` file. WVE3 begins like WVE1 and adds the taut length of every thread, the sewn nodes, the neck slit and about 2,800 places on the skin and inner clothing. WVE4 has only nodes, cells and attachments. It rides on the nodes of the garment before it, so the wool and its linen are one simulation.
* Every node knows its fitted place, so a standing man wears the fitted folds. Gravity acts on the difference between the present and the fitted posture. Threads hold their length when pulled and fold when pushed. The skin, the legs, the arms, the other side of a sleeve and the ground hold the cloth off. Skin that lies under the body of the garment beside the armhole carries the body and the sleeve. A cuff stops where the hand is wider than the cuff.
* A tube of cloth round a limb cannot turn over without passing through itself. Each thread therefore runs on over the body by at least two fifths of its length, unless it already leans further in a fitted fold. Without this rule a hard bend can leave a patch inside out, and the linen shows through the wool.
* Skin that is even on a standing man can be hollow in another pose, as the upper arm is under a raised arm. The solver keeps the cloth over the rim of such a hollow, up to 15 mm. The fitted cloth keeps its own place, however close it lies.
* The solver runs at 120 Hz with six rounds per step and takes the recorded or live pose as it comes. Uneven frames change the number of steps, not the clock. Between two pictures every limb turns about its own joint, so an arm that moves far in a slow frame stays in its sleeve.
* The earlier WVE1 and WVE2 fittings still load and move as before. WVE2 adds one byte of sleeve influence per node to WVE1.

Three ignored tests judge a whole outfit without a graphics card. `audit_layers` replays the fitted walk or recorded fight poses and counts the area of every layer that lies outside the one above it. It gives separately what a player can see of that from the worst of 13 sides, including a layer that has turned inside out, and how far each cuff slides. `trace_outfit` follows the threads, sleeves and buried nodes from frame to frame. `time_outfit` times the solver alone. `src/people/cloth/audit.rs` lists their environment variables.

```powershell
$env:CLOTH_FIT='out/people/shirt/resident.json'
cargo test --release --locked audit_layers -- --ignored --nocapture
```

To measure cloth separately from drawing, run the following once per fresh fitting. The diagnostic writes `resident.panels.bin` next to the manifest. It samples the coarse positions or corrections, and rotations, every ten simulation ticks. The GPU check above remains the check of the final surface.

```powershell
$env:PEOPLE_WALK='out/people/shirt/resident.json'
cargo test --release --locked sample_sewn_panels -- --ignored --nocapture
```


### Light forms for a crowd

```powershell
& $env:BLENDER --background --python tools/people/light.py -- out/people/second out/people/second-light
```

`light.py` makes two light forms of any fitted man, one for a closer look and one for afar. It takes a minute. The folder can stand in a cast like any other. `"light": true` in its `resident.json` says that all of it follows the joints alone, and the items with `"far": true` take the place of the others beyond seven metres.

* What his clothes hide is left out, first by looking out from every face past all the others. Skin and linen under a sleeve go too, because they would come through the cloth as he moves.
* About 90,000 faces remain from near by and 37,000 from afar, the largest part for the skin. The seams of the maps and of the normals stay.
* His scalp, beard and brows together keep 6,000 strands with five pieces from near by and 2,000 with three from afar, each wider by as much as it stands for. The down on the body goes.
* The rims of his lids, the white and the iris stay, and from near by the clear front of the eye as well. Without them the eyes look dark.
* A coat is drawn in under its girdle, which the solver does for the full model. Every corner of a shirt or a coat carries the share that belongs to a sleeve (`"binding": "sewn"`), so that the skirt beside the hand hangs from the hips.
* The cape of a hood takes that share from the coat below it (`cape.py`). A cape that follows the chest alone lets the sleeve through on every backward swing of the arm.
* Mail is drawn anew, link by link ([`rings.py`](rings.py)): from near by as flat rings with six corners that are lit like round wire, from afar as one small plate for each link. Thinned like cloth it became splinters. `"link"` in the manifest says how many corners in a row are one ring, and all of these follow the joints as one, because a ring between the arm and the side would be drawn out to a thread. The padding below the mail is drawn in and dark, for it is what one sees through the links. Each link takes its share from the padding that faces the same way, since the inside of a sleeve and the flank lie closer together than two rows of links. From afar the helmet has no lining, which would come through so few faces. The steel of a helmet, the leather of straps and boots and the cloth of a quilted coat are thinned apart from their rings and stitches, which would otherwise keep nearly all the faces for themselves. The tool stops if clothes lose more than three tenths of their surface.
* A mantle hangs from the shoulders without the single hairs of its fur. The left arm below it is left out, because nothing would keep it from coming through.
* He neither blinks nor chews, and he has no wounds.

[How many of them fit](../../docs/production/more-people.md#how-many-fit) into one picture.

### A crowd from a few men

```powershell
python tools/people/crowd.py out/men/light out/men/crowd
```

Some sheets of the generator are far darker than the men of the village. `complexion.py FOLDER` brings the skin of such a man, full or light, to theirs, and leaves everybody else alone. Do it before `light.py`.

`crowd.py` makes several people from each light man in a few seconds. It changes the dyes of his clothes and hair, and cuts his beard or takes it off. Dirt, thread, patches, fur and metal keep their colours, and files that do not change are linked and not copied. `PEOPLE` in the script says who is made from whom. `crowd.json` beside the new folder `crowd` gives for each his folder, his rank, what he can be in York by the names in `assets/life/york-people.json`, and his `body`. His `age` is how old he looks. His skin follows from his rank, or from `skin` where his work says otherwise: whoever is outside all day is tanned.

Whoever shares a body would have the same face. The generator maps the skin of every head in the same way, so a place in the map is the same place on every face. `mix.py LIGHT_FOLDERS` uses that: it mixes a head for each name from all the heads that were fitted, within the range that they have themselves, both sides alike, and writes how far each place lies from the fitted head to `faces.npz`. `face.py` moves the skin by that table. Hair, beard, coif, hat and hood follow the skin nearest to them. The eyes stay in their place, because the game turns them about a fixed point, and the lower lids slide up by a millimetre, which the generator leaves too low. `seen.npz` holds what a comparison with generated photographs of the same men said about their shape. It is a second opinion and no evidence, and `mix.py` counts it in. `stoop` bends the back of an old man. It takes chest and shoulders back, and the head stays where the game has it.

`men.py` then makes him somebody of his own. The fitted men are cousins with the same eyes, nose and mouth, and mixing them only gives more cousins. `traits.py` turns thirty pairs of single shapes of MakeHuman, such as a hump on the nose, a long chin or a round head, into shifts on our map. Only what is broad in them is kept, so lids and lips stay those of an undamaged head. From his name, his age and his work `men.py` draws a share of each trait, brows, hairline, bald crown, cut, one of eight beards, grey hairs, how red or tanned he is, the colour of his eyes and a belly. The same name always gives the same man. `looks` in `crowd.py` sets what is known of somebody. No map is painted for a man, because the store of maps on the card is nearly full. `traits.npz` is made once:

```powershell
python tools/people/traits.py DATA out/women/light/maid-bare
```

`likeness.py FOLDER ...` compares all pairs by the shape of the face, by hair and beard and by clothes, and prints those who are most alike. The 48 men of York differed by 2.4 mm in the middle and by 0.7 at the least before, and by about 4 and 2 since.

The light men in LIGHT_FOLDERS have to have been through `lips.py`, or their lips are pale and end before the corners of the mouth.

`villagers.py` holds the grown people of `assets/story/residents.json` who have no full body, with the body, the dyes and the work of each. Nobody under 18 is in it.

```powershell
python tools/people/villagers.py out/men/light out/women/york out/women/light out/people/village
```

### The strangers of the story

```powershell
python tools/people/story.py out/men/light out/people/story stephen gilbert
python tools/people/story.py out/men/light out/people/story cecily FINISHED_WOMEN LIGHT_WOMEN
```

`story.py` makes the ten people who come into the first part of the story from outside. All light people stand in one frame, so one of them can wear the clothes of another. What is their own is sewn and hung at the end: a belt that is too long, a pen case, tears with linen behind them, straw round shoes, sleeves that are pushed up, boots for a horse. No measure of their faces is farther than two spreads from living people. Adam comes from a light form of the player's own body in shirt, hose and one shoe, which `light.py` makes. `LIGHTS` in the script is where the light men lie.

Whom one talks to is seen from a metre, and there the 6000 broad strands of a light man look like wire. `strands.py FULL_MAN OUT.npz` takes the hair, the beard and the brows off a full man, 50,000 to 70,000 hairs of 0.11 mm on his head, and `planted` puts them on the same places of another head, with skin that is a little darker where they grow. `Stranger.hairs` names the donors and the colours. The near form gets 34,000 hairs, 13,000 in a beard and 2200 in the brows, and he takes about 71 MB on the card instead of 48. The form from afar gets the same hair in few strands. `smile` and `calm` in `men.py` lift the corners of the mouth and weaken the red patches of the map.

A face is known by its eyes and brows first. `eye` in `men.py` gives the lids another form (`up` and `low` open them, `tilt` lifts the outer corners, `wide` makes them longer); the balls stay where the game turns them. `bags` puts pouches below the eyes, `broken` bends the nose. `shape` in the brows of `Stranger.hairs` moves, thins, bends and shortens them, and `scar` parts the left one. `keep` leaves a man the lengths of his source, as Adam, who has William's own head.

Neither the light nor the full men have teeth: when they speak one sees a black hollow. `teeth` in `story.py` gives the strangers an upper row as a piece of its own that is bound to the head. The game needs nothing new for it.

Every new head goes through these two first, and nobody looks at it with skin on before that:

```powershell
python tools/people/anthropometry.py FOLDER ...            # with --men for men
python tools/people/compare.py heat OUT.png LIGHT_MEN FOLDER ...
python tools/people/compare.py depth OUT.png FOLDER ...
```

The first prints the lengths and angles of a face beside those that are published for living women or men, and how many spreads each is off. More than 2 is a fault. The second lays each head over the measured average of `average.py`, and nothing should lie more than about 2 mm before or behind it unless that person is meant to be so. The neck and the skin under the jaw stay dark, because no measure was found for them. LIGHT_MEN is the folder of the light men of the generator. Sources and numbers stand in [women.md](../../docs/engineering/people/women.md).

`relief.py OUT.png FOLDER ...` draws faces as maps of depth, form, cuts and sides. Look at it whenever a face seems stiff or a line seems scratched.

`tuck.py` comes last. It puts the shirt under the gown where the coarser cloth of a light man lets it through, and the front of a hood below the chin. The skin under a hood was left away, so a hooded man gets the neck of the light man `apprentice`, laid to his own. A woman's gown also loses the turned strips at its hem and cuffs, and her cuffs of linen are drawn in below the sleeve.

`light.py` leaves the stitches out of a woman's clothes, see `unsewn.py`. They took a quarter of the faces of her gown. Hair as long as a plait keeps its points where it bends, see `tresses.py`, and `hairdo.py` gives the scalp under it the colour of the hair.

The generator paints the lips over only 60 percent of the mouth. `lips.py LIGHT_FOLDER` paints them anew from corner to corner, with a dark line between them, once for each light body and before `crowd.py`. A full man or a woman gets the shape of the mouth from `mouth.py`.

`townswomen.py` does the same for the women of York. It says which clothes each light woman was fitted in, and gives its people `"sex": "f"`. The second set of clothes for a body comes from `attire.py`, before `light.py`. A light woman with a cloth on her head is made with `bare` at the end of the command, which leaves the skin below the linen whole.

```powershell
& $env:BLENDER --background --python tools/people/light.py -- out/women/fit/goodwife out/women/bare/goodwife bare
python tools/people/townswomen.py out/women/bare out/women/york
```

This takes one to three minutes for a woman, most of it for her linen. For each it does three things: `heads.py` gives her the shape of a head from `casts.py`, `linen.py` lays veil, wimple or kerchief over it, and `heads.py` finishes skin, brows, hair and colours. `out/women/york-cast.json` says which woman of `york-people.json` has which body. Alone, `python tools/people/heads.py FOLDER NAME` changes a fitted woman in place, light or full. Do it once for each folder, and on a copy.

Whoever speaks in the story is seen from less than a metre, and a light body has too few corners for that. `veiled.py` makes another woman from a copy of a full one, with a head of `casts.py`, wimple, veil and a kirtle of another dye. Margaret is Ellen's body with the head of the widow:

```powershell
python tools/people/veiled.py out/women/margaret widow out/women/york/widow
```

After a change to a head in `casts.py`, make the tables `heads.npz` and `heads-skin.jpg` anew and see that nobody has become the sister of another:

```powershell
python tools/people/makehuman.py DATA SKINS out/women/light/maid-bare
python tools/people/apart.py out/women/york/maid out/women/york/wife
```

A finished woman gets her face anew without a new fitting. Her body, clothes and linen stay, and `resident.json` with them:

```powershell
python tools/people/anew.py out/women/york out/women/light out/men/light out/women/york-2 maid wife
```

DATA is the folder `data` of the add-on MPFB for Blender or of MakeHuman, SKINS the folder of its skins. `skull.npz` is the bald head on which linen lies where hair would make it uneven, the largest of seven fitted women.

The generator knows adult men only. The heads of the women take their shape from the adult female targets of [MakeHuman](https://github.com/makehumancommunity/makehuman), its base mesh and its female skins. `traits.py` also reads its grown man, for what sets a woman apart from him. Never its shapes of children, and never its body.

| Material | Terms |
|---|---|
| Base mesh, targets and skins of MakeHuman, also in `traits.npz` | [License](https://raw.githubusercontent.com/makehumancommunity/makehuman/master/LICENSE.md), read on 25 December 2026. It lists the base mesh, "Targets and modifiers" and textures as assets, "released under CC0 1.0 Universal". The [questions page](https://static.makehumancommunity.org/oldsite/faq/what_changed_regarding_the_license_in_2020.html) dates that to September 2020. The program itself is under the AGPL, and nothing of it is used here. |

### Archers of a company on the road

`soldiers.py YORK_MEN OUT` puts ten archers together from the finished men of York: body and maps of one, clothes of others, other dyes, dirt, dust and faded shoulders. A street of them needs no map that York has not. Each weighs 15 MB near and 4.5 MB from afar. Three wear the quilted jack of the watch; its collar is open where the mail hung, so they need a hood. `over` lifts it off the jack smoothly, and `tucked` pulls in what still lies too far out below it. `redyed` gives a garment one colour, whatever it had before. `sick` makes a man pale with hollows round his eyes. They need fight data like everybody (`tools/combat/townsfolk.py`).

### Skin that ends in sight

`light.py` keeps the skin that shows while a man stands. When he lifts his hand one sees what lay behind his coat: holes of a few triangles in palm and fingers, and a wrist that ends in a jagged rim just inside the cuff. Every light body has them, York's too. `seams.py FOLDER ...` lists holes in hands and throat, arms and necks that end less than 4 cm below cuff or collar, and faces of two materials, which the game refuses. `seams.py mend ARMS.npz FOLDER ...` mends them: small holes get faces between the corners of their rim, and wrists, necks and large holes get the skin of a full man (`seams.py arms FULL_MAN ARMS.npz`), laid there by the map that all bodies share, 0.3 mm below the old skin and inside the cloth. Nothing that was there changes. A body grows by 1 to 2 MB and needs new fight data.

### Covered strands

A walking fit with optional clothing keeps the complete groom in the body file. The fitter tests whole strand bounds against three nearby garment planes, with clearance for motion and an exclusion band at open seams. Each garment can supply a `.cover` file of sorted half-open vertex intervals on the named body. The loader validates these intervals against the hair triangles, then packs visible sections before upload. Swapping out a garment restores its covered strands on the next load. Refit changed patterns or poses and compare the animated result with the intact groom, especially around seams. Coverage is a rest-pose estimate.
