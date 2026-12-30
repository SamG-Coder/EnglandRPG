# York, looked at from the height of the eyes

[York as a scene](york.md) · [What stood there](../history/york.md)

On 30 December 2026 we put a grid of 25 m over the city. It has 688 spots that one can walk to, 489 of them within 14 m of a street. At each of these we took four pictures in the game at half past ten in the morning, along the street, back, and to both sides, and looked at them side by side.

| Where | What was wrong | Cause | Mended |
| --- | --- | --- | --- |
| Every narrow street with houses of the stock, first seen in the Shambles, Feasegate and Jubbergate | The picture went black when he turned towards the houses, because the lens stood in one of them. Whoever was behind a house could see him through it | The game knew only the walls of things that stand once. 2,500 houses, the churches, gates, walls and fences of the city are copies | Yes. The scene brings boxes for them, `site.solids`, from [`solids.py`](../../tools/city/solids.py) and `House.solid` |
| St Andrewgate at (-94, -284), Bedern at (-52, -82), King's Court at (-113, -313) | A house stood across the mouth of the street, and one could walk through its walls | The rows of the first quarter are older than the streets behind them | Yes. A house that has more than a fifth of its ground in a street gives way, `City.yields` |
| Ten more houses, such as Feasegate at (-251, -404) | A corner stood in the open street, and one walked through it | The same | Yes. The ground of every house is shut |
| Micklegate Bar at (-821, -771), and the other gates that are copies | One could walk into the stone beside the passage | The open ground before a gate is wider than its walls leave it | Yes. `solids.footprints` shuts what their stones take |
| Walmgate at (530, -862), Blossom Street, Bootham, Gillygate and ten more ends of streets | A field gate between two short fences stood alone in a meadow | Nothing went on beside it | Yes. Dead hedges lead on from both sides, `York.hedged` |
| Girdlergate at (-107, -297) and many ends of rows | A plastered end wall five metres wide without a single stud, like a sheet hung up in a frame | One of the drawings for end walls, `blind`, had no studs at all | Yes. They stand 1.3 m apart now |
| Blake Street at (-414, -178) and every other place where a gutter ends | The bed of the gutter stopped in the air like a cut sheet, 8 cm above the ground | The ground makes room for the bed, and half a metre past its end as well. The bed went under in a single step | Yes. It runs on for 80 cm, closes and sinks into the ground, `mire.drawn_out` |
| Every paved street that does not run straight north or east | The paving met the gutter in teeth half a metre deep | Paving is laid in squares of half a metre | Yes. Beside a gutter the stones are pitched one by one as far as its bank, in `setts.lay`. That takes about 115,000 copies more in the whole city |
| Bishophill at (-546, -760) | A straight line down the middle of the street, dark on one side | None. It is the shade of a roof in the morning sun | Not a fault |

What the scan of the finished scene reports as maps drawn out by factors of thousands are the bevels of squared timbers and iron, a few millimetres wide. We could not see any of them in the pictures.
