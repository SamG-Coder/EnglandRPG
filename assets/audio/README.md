# Rain and footsteps

These are edited, generated sound effects for the Village. They are an interpretation of soft shoes, rural surfaces and shelter. The [historical footwear evidence](../../docs/history/people.md) informs the choice of a light flexible sole. It cannot establish the sound of a particular shoe in 1368.

[OpenMOSS MOSS-SoundEffect v2.0](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0) generated mono 48 kHz takes. Listening tests covered 66 candidates. The final 24 recordings were cut, filtered, level matched and encoded as Vorbis. The game embeds the files at build time. It does not need model weights or network access to play them.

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

Each footstep file has eight half-second slots. The rain beds are 10.52 to 22.31 seconds long, with overlapping ends and independent positions for diffuse stereo. The [mixer and listening route](../../docs/engineering/holding/sound.md) use the same sounds in play and replay.

## Optional authoring workflow

[The recipe](../../tools/audio/takes.json) records the text prompt, seed, generation parameters and edits for every selected file. Use the recorded [pipeline commit](https://github.com/OpenMOSS/MOSS-TTS/tree/6d24d68d3cb785c9ce8b627e18e1ae83c162c7f0/moss_soundeffect_v2) and [model snapshot](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0/tree/517659da401f2702565ddafda9379efc7ccfc6ab) for generation. Install the upstream Python package in an isolated environment with CUDA PyTorch. Packing needs NumPy, SciPy, soundfile and FFmpeg with libvorbis. From the repository root, with a local model directory and a fresh destination, run

```powershell
python tools/audio/generate.py out/foley/model out/foley/new-takes
python tools/audio/pack.py out/foley/new-takes out/foley/new-bank
```

Use `--only turf roof` on the first command to audition just two takes. Packing expects all 24 source WAVs. Listen before replacing any assets. The full 30-second inference window matters even for short clips. Shortening it introduced warbling in the trials. A seed helps reproduce timing, but a different GPU or library build may change individual samples. Check the marked contact times and listen to the loop joins again.

The Windows authoring environment used PyTorch 2.11 with CUDA 12.8, BF16 transformer weights, 100 steps, and an inference-only loader for the DAC checkpoint on Python 3.14. The local loader used `torch.load` with `weights_only=True`, instantiated DAC from the checkpoint's constructor arguments and loaded its state strictly. It replaced an unavailable training-library base class, preserving the decoder computation. The generation script expects an importable `moss_soundeffect_v2`. The model, upstream source and local Python environment stay outside the game.
