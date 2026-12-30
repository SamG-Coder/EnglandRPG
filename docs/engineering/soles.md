# Soles in the village

The baseline uses the level floors and the fitted landmarks of the village tests at 30 pictures a second. Run `cargo test --offline --bin englandrpg ::soles_ -- --nocapture` to see the current readings.

Seconds start at the request for each action. The lowest of both edges at the heel, ball and toe must stay within 1 cm of the floor for more than 0.1 s. The middle is halfway from heel to toe. The distances and absolute changes of heading add up through one continuous contact. A short lift between pictures can go unseen.

## Before the change

The table includes each contact over 2 cm or 15 degrees and the highest readings for each foot. A dash means neither foot touched the floor. The speaker is the villager who turns. All other rows follow the player. Lines are in `src/viewer/living/` and point to the source of the destination, turn or pose.

| Action | Foot | cm | Degrees | Seconds | Line |
|---|---|---:|---:|---|---|
| Approach stool and sit | right | 3.18 | 17.49 | 0.40–0.73 | rest.rs:249 |
| Approach stool and sit | left | 3.06 | 17.10 | 0.73–1.17 | rest.rs:249 |
| Get up from stool | right | 0.00 | 0.00 | 0.00–2.53 | rest.rs:433 |
| Get up from stool | left | 0.00 | 0.06 | 0.00–2.53 | rest.rs:433 |
| Approach bed and lie down | right | 5.67 | 11.37 | 0.60–0.77 | rest.rs:249 |
| Approach bed and lie down | right | 4.90 | 29.00 | 1.00–1.53 | rest.rs:249 |
| Lift feet onto bed | right | 3.63 | 2.01 | 2.50–5.33 | rest.rs:433 |
| Approach bed and lie down | left | 1.48 | 10.31 | 0.00–1.00 | rest.rs:249 |
| Approach bed and lie down | left | 5.04 | 4.58 | 1.33–1.97 | rest.rs:249 |
| Lift feet onto bed | left | 5.80 | 3.65 | 2.17–4.87 | rest.rs:433 |
| Sleep and wake | — | — | — | Overnight | rest.rs:165 |
| Rise from bed | right | 8.57 | 5.89 | 2.87–6.23 | rest.rs:433 |
| Rise from bed | left | 4.07 | 3.02 | 3.13–6.23 | rest.rs:433 |
| Pick yarrow | right | 8.28 | 4.49 | 0.60–0.90 | herbs.rs:389 |
| Pick yarrow | left | 2.26 | 16.98 | 0.00–0.63 | herbs.rs:389 |
| Pick waybread | right | 3.47 | 2.83 | 0.37–1.27 | herbs.rs:389 |
| Pick waybread | left | 5.21 | 0.08 | 0.00–0.53 | herbs.rs:389 |
| Pick waybread | left | 0.16 | 0.53 | 1.20–5.13 | herbs.rs:390 |
| Pick mugwort | right | 3.44 | 2.98 | 0.37–1.27 | herbs.rs:389 |
| Pick mugwort | left | 5.22 | 0.05 | 0.00–0.53 | herbs.rs:389 |
| Pick mugwort | left | 2.09 | 0.35 | 1.17–5.13 | herbs.rs:390 |
| Pick sloes at 1.03 m | right | 3.41 | 3.97 | 0.37–0.70 | herbs.rs:389 |
| Pick sloes at 1.03 m | left | 0.60 | 4.49 | 0.00–0.40 | herbs.rs:389 |
| Pick sloes at 1.03 m | left | 1.61 | 3.56 | 0.70–1.13 | herbs.rs:389 |
| Pick elderberries at 1.27 m | right | 5.55 | 36.49 | 0.40–1.07 | herbs.rs:389 |
| Pick elderberries at 1.27 m | left | 5.24 | 0.26 | 0.00–0.53 | herbs.rs:389 |
| Pick elderberries at 1.27 m | left | 12.69 | 5.52 | 1.03–1.50 | herbs.rs:390 |
| Pick sloes at 1.51 m | right | 4.62 | 10.99 | 0.43–1.03 | herbs.rs:389 |
| Pick sloes at 1.51 m | left | 7.16 | 21.43 | 0.00–0.60 | herbs.rs:389 |
| Pick sloes at 1.51 m | left | 5.56 | 39.34 | 1.03–1.97 | herbs.rs:389 |
| Pick elderberries at 1.75 m | right | 7.60 | 6.06 | 0.60–1.33 | herbs.rs:389 |
| Pick elderberries at 1.75 m | right | 8.50 | 57.15 | 1.63–2.43 | herbs.rs:389 |
| Pick elderberries at 1.75 m | left | 7.70 | 38.24 | 0.00–0.83 | herbs.rs:389 |
| Pick elderberries at 1.75 m | left | 7.93 | 29.11 | 1.27–1.77 | herbs.rs:389 |
| Pick elderberries at 1.75 m | left | 3.32 | 0.87 | 2.30–2.73 | herbs.rs:389 |
| Hang herbs | right | 3.96 | 0.77 | 1.07–1.23 | herbs.rs:389 |
| Hang herbs | left | 1.36 | 9.41 | 0.00–0.47 | herbs.rs:389 |
| Take down herbs | right | 4.23 | 0.51 | 0.37–1.23 | herbs.rs:389 |
| Take down herbs | left | 5.37 | 0.17 | 0.00–0.53 | herbs.rs:389 |
| Take down herbs | left | 14.88 | 0.22 | 1.03–5.13 | herbs.rs:390 |
| Pick up loaf | right | 1.51 | 0.48 | 1.43–3.70 | lying/takes.rs:194 |
| Pick up loaf | left | 2.49 | 0.10 | 0.00–0.70 | lying/takes.rs:194 |
| Pick up sword | right | 4.92 | 1.66 | 0.37–0.97 | lying/takes.rs:194 |
| Pick up sword | right | 8.29 | 56.72 | 1.27–2.07 | lying/takes.rs:194 |
| Pick up sword | left | 5.26 | 0.29 | 0.00–0.53 | lying/takes.rs:194 |
| Pick up sword | left | 1.03 | 2.36 | 0.97–1.27 | lying/takes.rs:194 |
| Pick up whetstone | right | 3.97 | 3.06 | 0.37–0.97 | lying/takes.rs:194 |
| Pick up whetstone | right | 8.55 | 56.12 | 1.27–2.07 | lying/takes.rs:194 |
| Pick up whetstone | left | 5.37 | 0.00 | 0.00–0.53 | lying/takes.rs:194 |
| Pick up whetstone | left | 0.98 | 2.52 | 0.97–1.27 | lying/takes.rs:194 |
| Take cup from table | right | 2.92 | 1.59 | 0.37–1.20 | lying/takes.rs:194 |
| Take cup from table | left | 4.03 | 0.08 | 0.00–0.60 | lying/takes.rs:194 |
| Work bellows | right | 4.02 | 1.69 | 0.40–0.83 | labour.rs:147 |
| Work bellows | right | 3.24 | 0.30 | 1.13–1.93 | labour.rs:147 |
| Work bellows | left | 4.17 | 12.27 | 0.00–0.53 | labour.rs:147 |
| Work bellows | left | 6.00 | 9.83 | 0.83–1.57 | labour.rs:147 |
| Use sledge | right | 8.93 | 5.43 | 0.60–0.87 | labour.rs:147 |
| Use sledge | right | 4.95 | 3.39 | 1.10–1.53 | labour.rs:147 |
| Use sledge | right | 2.10 | 0.06 | 2.13–10.80 | labour.rs:148 |
| Use sledge | left | 11.78 | 68.68 | 0.00–1.10 | labour.rs:147 |
| Lift charcoal | right | 10.05 | 4.38 | 0.60–1.00 | labour/coal.rs:264 |
| Lift charcoal | left | 4.64 | 34.34 | 0.00–0.80 | labour/coal.rs:264 |
| Lift charcoal | left | 6.06 | 6.43 | 0.97–1.73 | labour/coal.rs:264 |
| Tip charcoal | right | 1.53 | 4.07 | 0.37–0.73 | labour/coal.rs:264 |
| Tip charcoal | left | 0.91 | 6.79 | 0.00–0.43 | labour/coal.rs:264 |
| Tip charcoal | left | 1.65 | 3.50 | 0.73–1.17 | labour/coal.rs:264 |
| Lower basket | right | 0.00 | 0.00 | 0.00–2.23 | labour/coal.rs:346 |
| Lower basket | left | 0.00 | 0.00 | 0.00–2.23 | labour/coal.rs:346 |
| Cut rods | right | 2.04 | 0.37 | 10.43–10.63 | wood.rs:572 |
| Cut rods | right | 2.57 | 0.23 | 15.87–16.03 | wood.rs:572 |
| Cut rods | right | 2.97 | 0.88 | 21.20–25.20 | wood.rs:572 |
| Cut rods | right | 2.23 | 0.94 | 31.00–35.97 | wood.rs:572 |
| Cut rods | right | 10.70 | 0.28 | 36.40–42.00 | wood.rs:572 |
| Cut rods | right | 5.58 | 4.54 | 56.90–63.80 | wood.rs:572 |
| Cut rods | left | 5.14 | 3.17 | 0.00–0.53 | wood.rs:380 |
| Cut rods | left | 2.16 | 1.16 | 6.00–10.97 | wood.rs:572 |
| Cut rods | left | 2.07 | 1.37 | 41.77–45.77 | wood.rs:572 |
| Cut rods | left | 3.32 | 1.87 | 46.17–51.83 | wood.rs:572 |
| Cut rods | left | 3.23 | 0.60 | 52.03–57.17 | wood.rs:572 |
| Bind rods | right | 4.45 | 6.38 | 0.40–1.20 | wood.rs:380 |
| Bind rods | right | 5.98 | 15.59 | 1.40–4.87 | wood.rs:519 |
| Bind rods | right | 7.24 | 1.41 | 5.13–5.73 | wood.rs:519 |
| Bind rods | left | 6.67 | 30.89 | 4.70–5.13 | wood.rs:519 |
| Lift bundle | right | 0.88 | 0.59 | 0.40–0.90 | wood.rs:380 |
| Lift bundle | left | 0.17 | 0.00 | 0.00–0.40 | wood.rs:380 |
| Lift bundle | left | 0.03 | 0.16 | 0.87–3.97 | wood.rs:380 |
| Lower bundle | right | 0.00 | 0.00 | 0.00–3.47 | wood.rs:456 |
| Lower bundle | left | 0.00 | 0.00 | 0.00–3.47 | wood.rs:456 |
| Approach horse | right | 4.41 | 3.63 | 0.37–0.90 | horses/ride.rs:515 |
| Mount | right | 5.29 | 1.25 | 1.10–1.57 | horses/ride.rs:763 |
| Approach horse | left | 0.32 | 1.04 | 0.00–0.40 | horses/ride.rs:515 |
| Dismount | right | 4.07 | 0.24 | 1.60–2.93 | horses/ride.rs:763 |
| Dismount | left | 0.11 | 0.00 | 2.37–2.93 | horses/ride.rs:763 |
| Draw sword | right | 0.00 | 0.00 | 0.00–3.50 | hands.rs:132 |
| Draw sword | left | 0.00 | 0.00 | 0.00–3.50 | hands.rs:132 |
| Put sword away | right | 0.00 | 0.00 | 0.00–3.50 | hands.rs:132 |
| Put sword away | left | 0.00 | 0.00 | 0.00–3.50 | hands.rs:132 |
| Turn to speak and back | right | 3.53 | 27.64 | 0.00–0.73 | folk.rs:955 |
| Turn to speak and back | right | 4.25 | 28.68 | 1.80–4.90 | folk.rs:955 |
| Turn to speak and back | right | 2.66 | 12.83 | 5.13–5.67 | folk.rs:955 |
| Turn to speak and back | left | 1.67 | 8.48 | 0.60–1.13 | folk.rs:955 |
| Turn to speak and back | left | 2.44 | 1.45 | 1.40–4.50 | folk.rs:955 |

The ordinary approaches pass through `src/viewer/bout.rs:577` and `src/viewer/player.rs:212`. The shared gait turns a boot about the ball at `src/people/locomotion/contacts.rs:337–339` and moves it near the ends of a step at lines 704–718. The 14.88 cm on the way to the peg includes 11.50 cm between 1.03 and 1.07 s. It was already present before the herb pose. On the way to the sledge the left foot turned while he was still over half a metre away.

Two poses move the feet after the walk. The bed uses `src/people/rest/lying.rs:372`. The ankle starts sideways as the toe points down. On rising, the right boot travels 8.57 cm and the lowest corner goes about 9 mm below the floor. On the horse the right heel rolls up for the push and down on landing in `src/people/ride/mount.rs:306–345`. The reading includes the roll and the start or end of the swing.

## After the change

The ankle lifts up to 1.5 cm extra as the boot leaves or reaches the floor. The toe hangs later on the way up and levels sooner on the way back. Both ends of the motion stay as they were. The changes are in `src/people/rest/lying.rs` at lines 377 and 411.

| Action | Foot | cm | Degrees | Seconds | Line |
|---|---|---:|---:|---|---|
| Lift feet onto bed | right | 1.04 | 0.25 | 2.50–5.20 | rest.rs:433 |
| Lift feet onto bed | left | 1.36 | 0.42 | 2.17–4.60 | rest.rs:433 |
| Rise from bed | right | 0.39 | 0.03 | 3.20–6.23 | rest.rs:433 |
| Rise from bed | left | 0.34 | 0.06 | 3.40–6.23 | rest.rs:433 |

The other readings stand. The approach to the bed still includes a turn. The tests check the last contact before sleep separately so that this turn cannot hide a slide at the bed.

The work poses left the feet where the walk put them. The last step sometimes continued after the hands started moving. Delaying the hands would leave that step unchanged. Changing the walk or the push off the ground at the horse would affect other parts of the motion. These cases keep their measured limits for each foot.
