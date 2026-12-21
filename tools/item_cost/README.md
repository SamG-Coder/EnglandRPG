# Village item costs

Use the release test binary on the target GPU. Build with the same SDK and runtime as the game. The instrumented code runs only in an ignored Rust test. Run it with no other GPU jobs. The camera, preset, scene and actor come from a JSON array of viewer arguments. A full sweep takes several minutes. Use a fresh output directory for each run.

```powershell
$env:ITEM_DIR='out/cost-walk'
$env:ITEM_ARGS='out/cost-args.json'
$view=@('out/holding/village.json','--view','--animate',
  '--plantings','out/holding/village.plants.json','--resident','out/people/walker/resident.json',
  '--leaf-normals','surface','--micromap','auto','--camera','5.551153,13.510862,0.220215',
  '4.113531,10.210370,-0.209785','60','--width','2560','--height','1440','--temporal',
  '--depth','8','--coverage','4','--nee','2','--bounce-nee','1','--filmic','--exposure','0.95',
  '--dlss','quality','--dlss-model','m','--dlss-nr','off')
[IO.File]::WriteAllText([IO.Path]::GetFullPath($env:ITEM_ARGS),(ConvertTo-Json -InputObject $view))
cargo test --release --locked profile_scene_items -- --ignored --nocapture
python tools/item_cost/report.py out/cost-walk --audit out/holding/village.audit.json
```

Open `index.html` in the run directory. For a repeat, set `ITEM_FOCUS` to comma-separated group numbers from the initial report, `ITEM_REPEATS` to 64 and `ITEM_DIR` to another fresh path. Pass both output paths to the report script, first the full sweep, then the repeat. Repeated samples replace the screening values. Preserve the original arguments for the second run.

Each comparison holds one pose and the random sequence fixed. One member of each pair masks the selected group in the ray scene. This can uncover more expensive surfaces. The trace timing excludes display work. Hits, paths and shadow rays include indirect effects, so use another camera to check a different view. An invisible instance can still matter to a reflection. Use `--review-live` separately for wall-clock FPS with animation.

Geometry measurements are isolated commands. Their individual barriers and timings do not reproduce the parallel schedule of the complete scene. The frame does not pay the sum. CPU times are per garment per fixed tick, before cross-garment parallelism. Static groups can include instanced grass with animated transforms. They share a fixed mesh. The top-level acceleration structure update is a shared cost.
