# Lighting and coverage on the front-lit walk

These results use the original V01 material and the [front walk](front.md) recorded before the back-face tangent correction. Keep the two 128-sample reference films with their matching material revision. A change in the normal convention requires a new pair.

## Where the error appears

The [checker](../../../tools/check_leaf_signal.py) partitions the 1,419,995 jittered leaf hits by the surrounding 3 × 3 primary samples. A nearby Sweep hit takes priority, then bark. Among leaf-only neighbourhoods, **layers** means any range differs from the centre by more than 3.5%. Of the rest, **fold** has a normal dot product at or below .85 with the centre and **coherent** has all nine above .85. The names describe observations. An unobserved gap can occur in any group.

| Neighbourhood | Hits | Share of squared error | Path variation within group | Original MAE | Eight coverage probes | Eight primary light samples |
|---|---:|---:|---:|---:|---:|---:|
| Sweep nearby | 572,790 | 52.49% | 23.42% | 48.75% | 27.56% | 43.68% |
| Bark nearby | 254,073 | 12.78% | 52.59% | 50.07% | 38.04% | 38.31% |
| Layers | 558,071 | 33.47% | 43.73% | 41.60% | 30.77% | 33.51% |
| Fold | 28,001 | 1.03% | 38.86% | 39.12% | 39.12% | 31.71% |
| Coherent | 7,060 | .24% | 36.09% | 15.90% | 15.90% | 12.95% |

The squared-error columns use the original profile and its independent seed repeat with identical jitter. Path variation is half the squared difference between repeats divided by their mean squared error. The remainder includes reference uncertainty, shared visibility, donor selection and systematic shading error. MAE uses the [same scene-linear normalization](front.md#what-was-measured) as the walk. The last two columns change one setting each. Spending rays on coverage helps most beside the bright Sweep. In dense leaf layers both visibility and lighting need work.

## Hold visibility fixed

On frame zero the CPU picker traces the original lattice through the cutout mesh. Keep pixels where the primary and every probe hit leaves and the original edge test ran. Rebuild the selected donors from the matching no-coverage recording, then change only their radiance. The trial averages leaf neighbours once per donor with normalized weights `exp(−(dz/.025)² − 4(1−dot(n_i,n_j)))`, where `dz = z_j/z_i − 1`.

| Original lattice | Reproduced within 0.00001 luminance | MAE before → after | RMS before → after |
|---|---:|---:|---:|
| 8 probes | 6,648 / 6,648 | 43.12% → 36.43% | .02462 → .01933 |
| 16 probes | 5,675 / 5,678 | 41.01% → 34.44% | .02440 → .01890 |

Scores include only reproduced pixels. This one-pose trial shows headroom in the lighting estimate at fixed donor selection. A wider filter can also smear real contrast. On the complete walk, the v52 preview including other shader changes measured 32.92%, 22.50% and 18.01% leaf MAE at 1/1/4, 8/1/8 and 16/4/16 respectively.

## Lighting unsupported fragments

A separate exploratory CPU test applied the v49 leaf matching thresholds to the same 6,648 eight-probe pixels. Of 7,713 unsupported hits in 3,572 pixels, 1,340 pixels had missing hits differing from the chosen representative by more than 2% in range or with normal agreement below .65. At pixel (159, 76), two missed leaves were 2.703 and 2.817 m away with normal dot product −.635.

The test traced panel shadows through the original alpha-tested mesh, comparing **only the missing direct contribution** with 256 bit-reversed panel positions per missing hit. The centre-nearest representative with 16 light samples gave 44.44% absolute error relative to total missing direct luminance. Giving the first missing hit eight samples and later hits four each gave 22.07% at 12.64 attempted samples per affected pixel. The first set used rows `(3k+2) mod 8`. For later sets, use `j = (pixelIndex + missRank + 4k) mod 16` and row `(7j+4) mod 16`. Both patterns sample cell centres. This one-off estimate uses pre-correction shading and excludes indirect transport, GPU timing and motion. The checker below covers the walk and fixed-donor experiment only.

## Repeat from saved films

~~~powershell
python tools/check_leaf_signal.py v32 v32-c8 v32-n8 --pair v32-s65537
python tools/check_leaf_signal.py v32-c8 --donors v29-noprobes
python tools/check_leaf_signal.py v32-c16 --donors v29-noprobes
python tools/check_leaf_signal.py v52n1b1c4 v52n8b1c8 v52n16b4c16 --refs out/foliage/front/refA out/foliage/front/refB
~~~

`--out` selects the analysis directory. Without `--refs` the checker reads its `refA` and `refB` subdirectories. Explicit reference paths are relative to the working directory or absolute. Compare matching primary guides together. The optional donor test requires the original lookup and lattice.
