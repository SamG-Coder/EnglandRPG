# The ride to Loch Ness

[The places it goes through](highlands.md) · [The journey in 1369](../history/highland-road.md) · [York](york.md) · [How a place is held in memory](residency.md) · [How feet stand](soles.md)

He goes from York to Castle Urquhart with other people: on a carter's cart through the forest and over the border, behind a woman with two ponies over the pass, and in a boat along the loch. The same way leads home. Every stretch is a leg with its own scene. Nobody opens a menu for it: he speaks to the carter, climbs up and sits beside him.

## Legs

[`highlands-legs.json`](../../assets/life/highlands-legs.json) has the legs from south to north. [`journey.rs`](../../src/parish/journey.rs) reads it and says what each of them costs and does.

| Leg | By | Who takes him | Metres | Before it |
| --- | --- | --- | --- | --- |
| York, Bootham | cart | Simon Tait | 135 | |
| Forest of Galtres | cart | Simon Tait | 155 | 18 km, the same day |
| The border before Berwick | cart | Simon Tait | 155 | 225 km, 10 days |
| Pass of Drumochter | pony | Bethoc | 155 | 265 km, 13 days |
| Loch Ness | boat | Gillecrist | 255 | 122 km, 4 days |

`Travels` in the saved game says on which leg he is, whether he goes home, how far he has come, and whether he sits up there or works for his seat. All of it is one line of the state, so a game that was saved on the cart goes on there.

Between two legs the days go by as they do elsewhere: he pays for bread and a bed each night as long as he has money, he is hungry and tired if he has none, and whoever takes him on wants his fare. On a day without a night between two legs he comes at the hour of the next leg, or later if the cart could not have done the kilometres by then.

York and Loch Ness are places in which he can stay. If he walks away from the cart or the boat there, the journey is over, and they stand ready for the next one as soon as he does not look. The three places between them are only seen on the way (`JOURNEY.is_only_seen`), and there they wait for him however long he is gone.

## From one leg to the next

The next place is read and built beside the game, as behind the locks on the road to York ([`locks.rs`](../../src/viewer/locks.rs), `Gate::Leg`). A place whose scene has another form than this one brings its own programs, which are made on the same thread (`Place::suits`). Seventeen metres before the end of a leg the next one may take its place.

Days lie between the two, so nothing goes on from one picture into the other. The last picture stays on the card and lies over the first ones of the next place, softer from one to the next, for 1.3 seconds ([`held.rs`](../../src/renderer/held.rs)). Meanwhile the new place becomes clear below it. A line of text waits until the one in the old picture is gone. If the next place is not ready, the cart stands at the end of its leg and waits.

He can also shut his eyes with T. Then it stays dark until the next leg, and X opens them.

## Seats

[`board.rs`](../../src/people/board.rs) has him climb up, sit, drive, row and climb down. A `Perch` says where he stands before it, the tread, the board under his feet, the seat, and where his hands take hold. The cart and the boat make one for each of the two from their own pose, so both sit still on something that moves.

- He climbs up in 3.9 seconds and down in 3.2. At every moment one foot stands or one hand holds.
- On the seat he looks round freely. The view does not turn him, and the lens stays above the load behind him (`player::Seat`).
- On his way up the view comes round to the way ahead. On his way down it comes round to the cart, so that he is seen from the road.
- A sword would go through the seat, so it lies on the packs behind him, or beside him in the boat.
- Where the way ends, X lets him out, even if he looks at whoever has brought him.

## Cart, ponies and boat

**Cart** ([`cart.rs`](../../src/viewer/living/horses/carrier/cart.rs)). The horse walks with the same `Strider` as every other horse and looks for the line 2.4 m before him. The cart is a trailer: its axle follows the hitch and never moves sideways. The wheels turn by the metres that each of them does, and the body pitches and rolls with the ground under the wheels. The reins go from the bit through the rings of the saddle to the carter's fists. Somebody before the horse stops him, and after a while the carter says so.

**Ponies** ([`ponies.rs`](../../src/viewer/living/horses/carrier/ponies.rs)). Bethoc walks ahead with the first one on a rope, and his own follows by herself. He may take the reins, get off and lead her at any time. All of them keep to the line, for beside it there are stones, and distances are measured along it. `carriage.py` bends the line round every stone that the finished scene has.

**Boat** ([`boat.rs`](../../src/viewer/living/horses/carrier/boat.rs)). The man at the oars looks back. One stroke takes 2.5 seconds and 38 hundredths of it are in the water. With each stroke the boat runs on a little and lifts its stem. At the shore it lies along the shingle, and he steps over the side.

## Events

The day decides what happens on a leg, so the same day always brings the same, and a list can ask for it. `odds` in the data are the share of all days. The rules are in [`journey.rs`](../../src/parish/journey.rs), and [`events.rs`](../../src/viewer/living/horses/carrier/events.rs) plays them.

| Event | What he can do | If he does nothing |
| --- | --- | --- |
| Toll in the forest | pay two pence, or leave it to the carter | the carter pays |
| Search at the border | let them look, or pay four pence for looking away. They keep armour and what is more than a noble | they look |
| Robbers | pay, or get down and fight with the usual fight | they take the money |
| A wheel comes off | get down and lift, for a penny | the carter does it alone after 75 seconds |

No event can keep him there. Robbers go when they have the money, when one of them is beaten, after ten blows without an answer, or when they have not got at him for 45 seconds. They come out of the wood where he does not look.

## Law at the end of the way

Castle Urquhart has a garrison, and [`courts.json`](../../assets/life/courts.json) says what a place with officers of its own does: who they are, what they call their prison, where they let him go, and which words of the village they replace. The castle has no pillory, so nobody is whipped or beheaded there. Somebody who has killed lies in the gatehouse for forty days and pays with all that he has. The prison cannot be seen, and the days in it go by in the dark.

## Into the castle

The way from the shingle to the court goes over a ramp and a drawbridge. The walking map has the bridge, and the earth of the ditch is drawn finer below it. `Support` in [`support.rs`](../../src/footing/chase/support.rs) takes the finer earth for his feet, but not where it lies more than a quarter of a metre under the map: there a floor or a bridge covers it.

## Files

| File | What it says | Made by |
| --- | --- | --- |
| `assets/life/highlands-legs.json` | the legs: lines, days, hours, fares, words, events | `carriage.py` |
| `assets/life/road-places.json` | where the people of the road stand, and their days | `carriage.py` |
| `assets/life/road-people.json` | who they are | by hand |
| `assets/life/courts.json` | the law of York and of the castle | by hand |
| `fixtures/life/cart*.bin`, `ferry*.bin` | cart, wheel, load, harness, rein, boat and oar | `carrier.py` |

~~~powershell
python tools/highlands/carriage.py YORK.json DRUMOCHTER.json
python tools/highlands/carrier.py VILLAGE PONY
~~~

`YORK.json` and `DRUMOCHTER.json` are the finished scenes. Run the first line again whenever the road in Bootham or the stones of the pass change.

The game takes every place that he can reach on its command line, and a second scene for the months without leaves:

~~~powershell
EnglandRPG.exe YORK.json --view --live york-cast.json --place galtres GALTRES.json galtres-cast.json --place urquhart URQUHART.json castle-cast.json --winter urquhart WINTER.json
~~~

The cast of a leg needs the player, a second man who can fight, the guide, and everybody whom its events name. Whoever is meant to fight needs a body with flesh. A cart and the ponies need the horses that the leg names.

## What a new leg needs

1. A scene with a road, and its name in `Place` ([`place.rs`](../../src/parish/place.rs)).
2. An entry in `legs()` of [`carriage.py`](../../tools/highlands/carriage.py) with its place in the order, the guide, what carries him, days, kilometres, hours and pace. The line comes from the land.
3. A place in `halts()` where the guide stands before it begins, and places for whoever comes for an event.
4. The people in `road-people.json`, and lines for them in `words.json`.
5. A cast.
6. `cargo test journey carrier` runs every leg, both ways, without a picture.

## How it is tested

The tests in [`carrier/tests.rs`](../../src/viewer/living/horses/carrier/tests.rs) ride without a picture: at 30, 60 and 144 pictures a second both of them sit side by side and arrive at the same place, whoever gets down can climb up again, everything that is shown keeps its shape, nobody is kept by an event, and the ponies come through the stones of the pass on both ways. The tests in [`board/tests.rs`](../../src/people/board/tests.rs) hold knees and wrists to what is comfortable.

In a review list `{"arrives": "border"}` waits until the journey has come to that place.

## What is missing

- The cart makes no sound, and the carter only walks round it while it is loaded.
- There is no pillory and no court at the castle, and the days in the gatehouse are not seen.
- The strength of the wind does not change how the boat goes.
