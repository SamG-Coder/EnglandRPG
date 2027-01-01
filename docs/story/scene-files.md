# A scene as a file

A talk says what two people say ([`assets/story/talks`](../../assets/story/talks)). A scene says everything round it: when it is, who stands where, what he can do there, what lies there, and what people say of it afterwards. Each scene that can be played has one file in [`assets/story/scenes`](../../assets/story/scenes), and nothing of it stands in the program. So another story, in another place and year, only needs other files.

Talks and acts have their names in common. Once he has had a talk or done an act, its name stands in his memory, and everything here can ask for it with `after` and `before`. `if` asks for choices, as in [`arc.json`](../../assets/story/arc.json): `"p1=made"`, `"market!=told"`, `"voices>=4"`. All that is left out holds always.

| In every condition | |
|---|---|
| `after` | Names of talks and acts that he must have had, all of them |
| `before` | Names of talks and acts of which he must not have had one |
| `if` | Choices |
| `days` | The first and the last day, `["1368-09-16", "1368-09-16"]` |
| `hours` | From when to when, by the clock, `[7, 18]` |

## The scene

```json
{
  "id": "chosen", "arc": "chosen", "basis": "C", "by": "william",
  "name": "The manor court",
  "when": ["1368-10-03", 8.0],
  "where": { "place": "wharram", "who": "gilbert" },
  "after": [], "if": [],
  "over": ["terms"],
  "missed": { "sets": { "court": "absent" }, "says": "The court was held without you." },
  "stands": [], "acts": [], "props": [], "news": []
}
```

- `name` stands on his page and in the question how long he waits: *Until the manor court*. At most 28 letters.
- `when` is the day and the hour at which he should be there. He can let the days go by until then. Without it the scene has no hour of its own. `until` is the last day on which he can still come, if it is another one.
- `where` is a person or a point, `"at": [east, north]` in metres.
- `over` are the talks and acts of which one ends the scene. If the day has gone by without it, `missed` happens once: what it `sets` and `gives`, and the line that he reads if he knew of the scene.
- `holds` are days that do not go by without him: `{ "day": "1367-07-30", "hours": [5.3, 11.0], "until": "march" }`. Until he has done that the clock stops at the second hour, and he can neither wait nor sleep any longer. Only for scenes without which the story cannot go on, such as the two days in Spain.

## Quests and their stages

[`quests.json`](../../assets/story/quests.json) puts talks, acts and steps into an order: a quest with at most nine stages, each with what there is to do. The seal on the compass and on the map has the number of the stage, and the page *Quests* of his book (J) has all of them, to do and completed. Every talk and every act with a `name` belongs to one stage, and a test says which one is missing there. What a neighbour asks for is a quest of its own and needs no line in the file. The compass shows one sign for each quest: what ends first, then the lowest number.

## Who stands where

```json
{ "place": "wharram", "days": ["1368-10-03", "1368-10-03"], "hours": [7.5, 12], "before": ["terms"],
  "who": { "gilbert": [[13, 22], [13, 30]], "richard": [[11, 24], [13, 22]] } }
```

Each of them goes there in time and looks at the second point. Whoever is named in `"sits": ["adam"]` sits there and stays so, whoever speaks to him. His point is the one where the feet are before the seat (`assets/life/seats.json`). Whoever is asleep, dead or on the road does not.

## What is open to him

```json
"opens": [ { "what": "barn", "after": ["thresh"], "days": ["1368-09-13", "1368-09-15"] } ]
```

The lord's men let him into the barn as long as that holds.

## What he does

```json
{ "id": "count-sacks", "place": "wharram", "at": [-47, 130], "high": 1.0, "reach": 1.8,
  "line": "Count the sacks", "name": "The sacks in the tithe barn",
  "says": "Sixteen sacks stand threshed on the floor.",
  "sets": { "sacks": "counted" }, "gives": { "tally": 1, "wool": -1 }, "pence": 0, "passes": 0.25 }
```

`line` is what the small key shows. `gives` counts things of `assets/life/things`, with a minus he hands them over, and without them he cannot do it. `passes` are hours that go by in the dark. With `"wakes": 5.3` he sleeps until this hour instead. With `"to": [[1.6, 27.2], [0, 28]]` he stands at the first of these points afterwards and looks at the second. With a `name` the compass leads there.

In `sets` a value with a sign counts: `"voices": "+1"` is one more than before, from nothing. The program sets `debt` to `paid` by itself, once nothing is left of what Margaret owes.

A choice in a talk can have the same `sets`, `pence` and `gives`, and besides that:

```json
{ "say": "All right, but give me the longer one.", "then": "yes",
  "fight": { "who": "alan", "id": "first-bout", "with": "fists" } }
```

They go at each other when the talk is over. `with` is `fists`, `wood` or `swords`. In a bout with fists or blades of wood nobody is hurt badly, and nobody runs for the constable. The choice `first-bout` is `won`, `lost` or `left` afterwards.

With `wood` both have a [blade of ash](../history/story-things.md) in the hand as the talk ends, and their own swords stay at their sides. Afterwards they put them down. They are the two copies of `practice-blade` in [`objects.json`](../../assets/life/objects.json). In a place without them it is a bout with fists.

`"hard": 0.3` says how hard the other one comes at him, from 0 to 1. With less he strikes less often and more softly, draws back so that one can see it coming, and wards off less. Without it he does what he can.

## What lies there

```json
{ "object": "bowl", "place": "wharram", "at": [-10.4, 15.9, 0.74], "turn": 20, "after": ["home-margaret"] }
```

An object of `assets/life/objects.json`, metres east, north and above the ground there. It lies there as long as the condition holds.

## What people say of it

```json
{ "id": "adam-bed", "who": ["nicholas", "joan"], "if": ["home=bed"], "days": ["1368-09-05", "1368-10-02"],
  "say": "I heard about Adam. Your mother says there was a priest with him, and that's more than most get." }
{ "id": "ask-court", "who": [], "ask": "Will they give us the land?", "say": "That's for the twelve to say." }
```

Without `ask` it is the first thing that this person says when they next speak, once. With `ask` it is something that William can ask. An empty `who` is anybody in the village who is grown up. The first one that fits is taken, so what is special comes before what is general.

## What somebody holds out

```json
{ "who": "stephen", "say": "It's all in here.", "to": "york-gilbert-kirkby", "holds": "sheet-roll" }
```

This is a line of a talk. He lifts the object of `assets/life/objects.json` in his right fist and holds it upright before him, for as long as the others speak with him. With the first line that is not for him he takes it away again. It has to be thin enough for a fist, and its middle lies 5.5 cm below the hand.
