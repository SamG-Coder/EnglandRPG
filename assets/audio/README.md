# Rain, footsteps, blows and flames

These are edited, generated sound effects. No microphone recorded them, and they are an interpretation of soft shoes, rural surfaces, shelter, tools and weapons. The [historical footwear evidence](../../docs/history/people.md) informs the choice of a light flexible sole. It cannot establish the sound of a particular shoe, sword or anvil in 1368.

Two models made them. Every new take was set against the sound that the game had until then, both equally loud and without saying which was which, and a second time in the other order. It only went in where it won both times. The rain on roofs, the places and the music had nothing before them: there the judge named what does not belong to the time, and such takes were made anew or left out. The judge was Codex, which can hear, and no panel of people.

| Made with | Files |
| --- | --- |
| [Sound by OpenAI](https://help.openai.com/en/articles/20001764-generating-sound-in-chatgpt-and-codex), the plugin of Codex | 40: `earth` `grass` `straw` `brush` `wet` `boards` `wade`, `distant` `leaves` `verge` `eaves` `tiles` `thatch` `runoff` `drips` `gutter`, the three torches and every blow but `cut`. Also everything in `places` and `music` |
| [OpenMOSS MOSS-SoundEffect v2.0](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0) | 13: `sole` `floor` `grit` `turf` `mud` `stone`, `drizzle` `rain` `squall` `pond` `paving` `planks` `roof` |
| The game itself, by formulas that it no longer needs | 1: `cut` |

The files are mono at 48 kHz, encoded as Vorbis. The game embeds them at build time. It needs neither a model nor a network to play them.

| Source files | Intended use |
| --- | --- |
| `sole`, `floor` | Soft sole contact and packed sheltered earth |
| `earth`, `grit` | Dirt and loose particles on exposed paths |
| `turf`, `grass`, `brush` | Cushioned step, blade movement and taller vegetation |
| `mud`, `wet`, `wade` | Damp soil, puddles and moving through water |
| `stone`, `boards`, `straw` | Hard flags, wooden surfaces and loose straw |
| `drizzle`, `rain`, `squall`, `distant` | Weather intensity and distance |
| `leaves`, `pond`, `paving`, `planks`, `verge` | Rain on nearby exposed materials |
| `roof`, `eaves` | Rain heard from shelter and entrances |
| `tiles`, `thatch`, `runoff`, `drips`, `gutter` | Rain on the roofs about him, and the water that comes down from them |
| `places` | What one hears in the village, on the road and in York, with a plan for each |
| `music` | Six pieces in two channels, see [their history](../../docs/history/music.md) |
| `torch`, `torch-moving`, `torch-rain` | A flame that is held still, one that goes through the air, and drops on it |
| `cords`, `axe`, `hatchet`, `staff`, `door`, `fist` | The whip, oak and firewood, a staff on the ground, a barred door, a fist on wool |
| `tap`, `pound`, `anvil`, `quench`, `coal` | Work at the forge |
| `draw`, `blades`, `cut`, `mail`, `plate` | A fight with swords |
| `hoof`, `clop` | A horse on earth and on stone |
| `splash`, `stroke`, `legs`, `drip` | Falling into water, swimming, wading deep and dripping |

Each footstep file has eight half-second slots. A blow has three to six slots, as long as [bank.rs](../../src/sound/bank.rs) says, and is as loud as he hears it right before him. The rain beds and torches are 10.52 to 28.96 seconds long, with overlapping ends. The [mixer and listening route](../../docs/engineering/holding/sound.md) use the same sounds in play and replay.

## Optional authoring workflow

[The recipe](../../tools/audio/takes.json) records the text prompt, seed, length and edits for every selected file but `cut`. Packing needs NumPy, SciPy and FFmpeg with libvorbis. Listen before replacing any assets.

### Sound by OpenAI

This needs Codex, signed in to an account of one's own, with the Sound plugin. Every take counts against that account's allowance, so [the script](../../tools/audio/ask.py) wants names and submits each of them once. From the repository root, with fresh folders, run

```powershell
python tools/audio/ask.py out/foley/asked --only anvil hoof
python tools/audio/pack.py out/foley/asked out/foley/new-bank --only anvil hoof
```

The model is a service that changes. The same prompt and seed need not give the same take again, so find the marked times anew.

### MOSS-SoundEffect

Use the recorded [pipeline commit](https://github.com/OpenMOSS/MOSS-TTS/tree/6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0/moss_soundeffect_v2) and [model snapshot](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0/tree/517659da401f2702565ddafda9379efc7ccfc6ab). Install the upstream Python package in an isolated environment with CUDA PyTorch and soundfile. With a local model directory, run

```powershell
python tools/audio/generate.py out/foley/model out/foley/new-takes
python tools/audio/pack.py out/foley/new-takes out/foley/new-bank --only sole floor grit turf mud stone drizzle rain squall pond paving planks roof
```

Use `--only turf roof` on the first command to audition just two takes. The full 30-second inference window matters even for short clips. Shortening it introduced warbling in the trials. A seed helps reproduce timing, but a different GPU or library build may change individual samples. Check the marked contact times and listen to the loop joins again.

The Windows authoring environment used PyTorch 2.11 with CUDA 12.8, BF16 transformer weights, 100 steps, and an inference-only loader for the DAC checkpoint on Python 3.14. The local loader used `torch.load` with `weights_only=True`, instantiated DAC from the checkpoint's constructor arguments and loaded its state strictly. It replaced an unavailable training-library base class, preserving the decoder computation. The generation script expects an importable `moss_soundeffect_v2`. The model, upstream source and local Python environment stay outside the game.
