# Reading the terrain

The road above the church descends across a steep natural slope. On the old mesh a short blend between the track and the hillside almost doubled the gradient. The revised section measures the ground on each side separately. It keeps the wheel beds, spreads the fill where the drop is large and picks up the slope at the far end. The hollow east of the churchyard receives more actual height samples. A worn path, a deliberate boundary bank and a narrow hollow can all register as steep for different reasons.

## Evidence and limits

**E** The [modern survey](hills.md) and its [four detail grids](../../../fixtures/holding/wolds-detail.json) are unchanged. Coordinates below are east and north of E485876.5 N464434.5 in metres. Heights are relative to 153.10 m ODN. [W2 and W7](../../history/sources.md) guide the watercourse and the study of routes. The [railway chronology](https://yorkshirewoldsrailway.org.uk/history/timeline/), [Wharram Quarry](https://www.ywt.org.uk/nature-reserves/wharram-quarry-nature-reserve), [Burdale Station](https://yorkshirewoldsrailway.org.uk/history/stations/burdale-station/) and [BGS locality 2](https://nora.nerc.ac.uk/id/eprint/15096/1/OR08047.pdf#page=13) distinguish later works in today's landscape.

**R** The following sections give heights on the exported triangles, west to east at 12 m intervals about the specified centre. The first column of heights is the preceding Village build at `a2707ed`. Its coarse outer cells already averaged some of the raw relief. The comparison shows the effect of the reconstruction in the game.

| Centre | Earlier Z in metres | Revised Z in metres | Intervention and uncertainty |
|---|---|---|---|
| −57, −165 | −3.43, −8.90, −11.06 | −3.95, −7.95, −11.06 | Vary the road margins from 6.2 to 9 m along Y −275 to −26. The medieval terrace might have been narrower. |
| −76, −231 | −4.96, −9.04, −12.84 | −4.96, −8.70, −12.84 | Continue the same treatment past the churchyard. A real retaining edge could have been steeper. |
| −20, −246 | −14.69, −18.60, −16.16 | −14.69, −18.60, −16.16 | Refine X −41 to −13, Y −283 to −223. The low ground survives. Later drainage may have deepened it. |
| 246, −25 | −21.74, −25.40, −20.90 | −21.50, −20.76, −19.78 | Rejoin the sides of the cutting within X 174 to 291, Y −52 to 256. Keep the older hollow to its west. |
| 248, 140 | −25.89, −24.69, −23.30 | −25.09, −24.86, −23.85 | In the same envelope an alternative alignment of the low point is possible. No new open channel is inferred. |
| 22, 864 | −23.81, −23.64, −23.70 | −25.07, −23.90, −22.72 | Wharram, X −100 to 338, Y 555 to 1110. A pre-existing scarp could have survived below the workings. |
| 1352, −1720 | −32.84, −32.77, −32.66 | −17.38, −15.24, −13.14 | Burdale, X 1208 to 1484, Y −1980 to −1548. A smaller earlier hollow is possible. |
| 1120, −1400 | −4.55, −8.90, −15.65 | −6.73, −9.91, −13.45 | Southern portal, X 1056 to 1204, Y −1512 to −1250. The former side slope is uncertain. |

The [railway sections](../../../tools/blender/holding_railway.py) and [three further outlines](../../../tools/blender/holding_quarries.py) specify the actual limits within those envelopes. The latter infer a gently tensioned surface from surrounding heights and changes of slope on a common 4 m grid. The transitions feather inward over 23 m. The original profiles remain recoverable. These edits cover selected works only.

**C** The exact crown, verge, scuffs, colour and runs of dry grass are choices for the September view. Ground colour responds to slope and hollows, with exposed chalk restricted to broken shoulders. The [field treatment](fields.md) carries over the survey join.

## Finding a bad section

```powershell
python tools/test_terrain.py
python tools/check_wolds.py
python tools/check_holding_routes.py
python tools/check_terrain.py out/holding/village.json --report out/holding/terrain.json --maps out/holding/terrain.npz
```

The last check reads the same triangle indices and millimetre walk grid as the game. It fits a plane to nine heights every 0.5 m at radii 0.5, 1, 2 and 5 m. Compare grade to the RMS height left after subtracting the plane. High grade with low residual highlights a ramp. A large signed centre offset distinguishes a point or hollow. The report spaces out the peaks so one bank cannot occupy every row. The NPZ arrays share local XY coordinates within a radius.

For each interior edge the crease measure is the vertical deviation from a straight chord joining the two adjacent face centres at the crossing. This measures a fold, not an open gap. All 372 joins between the Village and surrounding hills have opposite windings and shared indices.

| Largest value | Earlier | Revised |
|---|---:|---:|
| Face grade within walking bounds, rise over run | 1.980 | 1.000 |
| RMS height at 1 m radius | 32.9 cm | 19.6 cm |
| Crease inside walking bounds | 15.8 cm | 6.9 cm |
| Crease outside walking bounds within the 600 m half-width square | 98.8 cm | 34.0 cm |
| Crease beyond that square | 2.58 m | 1.74 m |

These maxima can occur at different places. Inspect the coordinates in the Village before changing the ground. The score alone cannot distinguish an engineered bank from an accidental ramp.
