//! Charcoal for the fire. Two baskets of it stand before the lean-to. He takes
//! one up by its handles, carries it to the hearth, tips it out there and sets
//! it down where he likes. When he has been away they are back and full again.
use super::*;
use crate::people::{
    Rigid,
    stroke::{Held, Key, hold, placed, seen},
    work::{Trunk, part},
};
use glam::Quat;
use std::f32::consts::PI;

/// Where they stand, and how high above their bottoms the handles are.
const HOMES: [Vec2; 2] = [Vec2::new(-14.95, 30.72), Vec2::new(-14.40, 30.72)];
const HANDLES: f32 = 0.27;
/// He stands so far before the middle of a basket on the ground. At the hearth
/// he stands here and looks that way.
const BEFORE: f32 = 0.36;
const SIDE: [Vec2; 2] = [Vec2::new(HEARTH.x, 29.9), Vec2::NEG_Y];
/// What he has tipped out lies there, from the middle of the hearth and from
/// the ground. The lower part of it is in the ash and the old coals.
const HEAPS: [Vec3; 2] = [Vec3::new(-0.13, 0.21, 0.56), Vec3::new(0.13, 0.23, 0.55)];
/// Metres to a basket or to the hearth at which he can do something there.
const NEAR: f32 = 1.7;
/// So much room there has to be before him for a basket.
const ROOM: f32 = 0.32;

/// X does this with them. The first ids are the baskets.
pub(super) const TAKE: usize = 10;
const TIP: usize = 20;
const DOWN: usize = 21;

/// Seconds until his hands are at the handles, and until he stands with it.
const GRASPS: f32 = 0.7;
const LIFTS: f32 = 1.7;
/// Seconds until the basket is empty again before him, until the coal begins
/// to slide, and until it lies on the hearth.
const TIPS: f32 = 3.1;
const POURS: f32 = 1.15;
const POURED: f32 = POURS + 0.45;
/// How far the basket is tipped, in radians, and how far and how fast he
/// shakes it then.
const OVER: f32 = 0.72;
const SHAKES: [f32; 2] = [0.07, 19.];

/// The right hand on its handle, from the ground to his belly. The left one is
/// its mirror.
const LIFT: [Key; 4] = [
    Key {
        at: 0.00,
        hand: [-0.245, -0.360, 0.270],
        along: [0.000, -0.951, -0.311],
        palm: [0.860, -0.464, 0.215],
        elbow: [-0.291, 0.230, -0.929],
        trunk: [0.000, 1.000],
        grip: 0.00,
    },
    Key {
        at: 0.70,
        hand: [-0.245, -0.360, 0.270],
        along: [0.000, -0.951, -0.311],
        palm: [0.860, -0.464, 0.215],
        elbow: [-0.291, 0.230, -0.929],
        trunk: [0.000, 1.000],
        grip: 0.00,
    },
    Key {
        at: 1.20,
        hand: [-0.245, -0.360, 0.620],
        along: [0.000, -0.971, -0.238],
        palm: [0.902, -0.303, 0.308],
        elbow: [-0.301, 0.516, -0.802],
        trunk: [0.000, 0.450],
        grip: 0.00,
    },
    Key {
        at: 1.70,
        hand: [-0.245, -0.339, 0.900],
        along: [0.000, -0.985, 0.172],
        palm: [0.779, -0.489, 0.393],
        elbow: [-0.373, 0.482, -0.792],
        trunk: [0.000, 0.040],
        grip: 0.00,
    },
];

/// Over the rim of the hearth, and back.
const TILT: [Key; 6] = [
    Key {
        at: 0.00,
        ..LIFT[3]
    },
    Key {
        at: 0.70,
        hand: [-0.245, -0.524, 1.022],
        along: [0.024, -0.993, 0.113],
        palm: [0.983, 0.009, 0.185],
        elbow: [-0.845, 0.488, -0.217],
        trunk: [-0.001, 0.101],
        grip: 0.00,
    },
    Key {
        at: 1.25,
        hand: [-0.245, -0.495, 0.904],
        along: [0.151, -0.970, -0.191],
        palm: [0.734, 0.668, 0.128],
        elbow: [-0.995, 0.103, 0.006],
        trunk: [-0.003, 0.254],
        grip: 0.00,
    },
    Key {
        at: 1.95,
        hand: [-0.245, -0.495, 0.904],
        along: [0.151, -0.970, -0.191],
        palm: [0.734, 0.668, 0.128],
        elbow: [-0.995, 0.103, 0.006],
        trunk: [-0.003, 0.254],
        grip: 0.00,
    },
    Key {
        at: 2.45,
        hand: [-0.245, -0.524, 1.022],
        along: [0.024, -0.993, 0.113],
        palm: [0.983, 0.009, 0.185],
        elbow: [-0.845, 0.488, -0.217],
        trunk: [-0.001, 0.101],
        grip: 0.00,
    },
    Key {
        at: 3.10,
        ..LIFT[3]
    },
];

/// How far the basket is tipped at this moment of it.
fn tipped(at: f32) -> f32 {
    let [wide, fast] = SHAKES;
    let shaken = part(1.20, 1.35, at) - part(1.75, 1.95, at);
    OVER * (part(0.65, 1.30, at) - part(1.90, 2.50, at)) + wide * shaken * (fast * at).sin()
}

/// Both hands with it. It is turned by so much and moved by that. Returns how
/// far they miss the handles.
fn both(key: Key, turn: f32, by: Vec3, share: f32, walk: &Walk, frame: &mut Frame) -> [f32; 2] {
    let hands = [key, key.other()].map(|key| {
        let it = key.held();
        let place = Quat::from_rotation_z(turn) * Vec3::X * key.hand[0];
        let place = Vec3::new(place.x, key.hand[1] + place.y, key.hand[2]) + by;
        Some(Held {
            thing: Rigid {
                offset: place,
                ..it.thing
            },
            share,
            ..it
        })
    });
    let trunk = Trunk {
        turn: 0.,
        ..key.trunk(1.35)
    };
    hold(walk, frame, trunk, hands)
}

/// One basket: where it stands, how it is turned, and whether the coal is in
/// it. If not, that lies on the hearth.
#[derive(Clone, Copy, Debug)]
struct Basket {
    at: Vec2,
    turn: f32,
    full: bool,
}

impl Basket {
    /// Where he stands for it, and which way he looks then, on both sides.
    fn sides(&self) -> [[Vec2; 2]; 2] {
        let across = Vec2::from_angle(self.turn).perp();
        [across, -across].map(|front| [self.at - BEFORE * front, front])
    }
}

/// What he does with the one that he has, and for how many seconds by now.
#[derive(Debug)]
enum Does {
    /// He goes to it, or to the hearth with it.
    Goes(Approach),
    Lifts(f32),
    Walks,
    Brings(Approach),
    Tips(f32),
    Lowers(f32),
}

#[derive(Debug)]
struct Load {
    which: usize,
    does: Does,
    /// Where he stands for it, and which way he looks.
    spot: [Vec2; 2],
    /// Half a turn, if he has it by the other side.
    round: f32,
}

pub(super) struct Coal {
    baskets: [Basket; 2],
    load: Option<Load>,
    /// Where he stands and which way he looks now.
    stands: [Vec2; 2],
    /// Each basket and what was in it, as they are seen now.
    seen: [[Mat4; 2]; 2],
    /// Somebody has looked how many there are today.
    minded: bool,
    #[cfg(test)]
    pub missed: smithy::Missed,
}

impl Default for Coal {
    fn default() -> Self {
        Self {
            baskets: HOMES.map(|at| Basket {
                at,
                turn: 0.,
                full: true,
            }),
            load: None,
            stands: [Vec2::ZERO, Vec2::NEG_Y],
            seen: [[crate::motion::AWAY; 2]; 2],
            minded: false,
            #[cfg(test)]
            missed: [None; 2],
        }
    }
}

/// The nearer half turn, and what is left then, in radians.
fn halves(turn: f32) -> [f32; 2] {
    let near = (turn / PI).round() * PI;
    [near.rem_euclid(2. * PI), turn - near]
}

impl Coal {
    /// He is on his way to one, or has it.
    pub fn is_wanted(&self) -> bool {
        self.load.is_some()
    }

    /// He has one of them in his hands.
    pub fn is_carried(&self) -> bool {
        let goes = |it: &Load| matches!(it.does, Does::Goes(_));
        self.load.as_ref().is_some_and(|it| !goes(it))
    }

    /// His feet stay where they are.
    pub fn keeps_him(&self) -> bool {
        let stays = |it: &Load| matches!(it.does, Does::Lifts(_) | Does::Tips(_) | Does::Lowers(_));
        self.load.as_ref().is_some_and(stays)
    }

    pub fn way(&self) -> Option<Way> {
        let Load { does, spot, .. } = self.load.as_ref()?;
        let [to, front] = *spot;
        match does {
            Does::Walks => None,
            Does::Goes(it) | Does::Brings(it) => Some(it.way(to, front)),
            _ => Some(Way {
                to,
                front: Some(front),
            }),
        }
    }

    /// Whoever wants to walk somewhere else does.
    pub fn leaves(&mut self) {
        match &mut self.load {
            Some(it) if matches!(it.does, Does::Brings(_)) => it.does = Does::Walks,
            Some(it) if matches!(it.does, Does::Goes(_)) => self.load = None,
            _ => {}
        }
    }

    /// `needed` says whether the fire wants more of it today.
    pub fn offers(&self, needed: bool, now: &Now) -> Vec<Offer> {
        let eye = now.view.eye;
        let there = |at: Vec2, high: f32, line, id| Offer {
            at: at.extend(now.floor.ground_height(at) + high),
            // For the fire he does not have to stand at its middle.
            reach: if id == TIP {
                NEAR + SIDE[0].distance(HEARTH)
            } else {
                NEAR
            },
            line,
            id,
        };
        let free = |to: Vec2| {
            let near = to.distance(eye.truncate()) < NEAR;
            near && Approach::find(now.floor, eye, to).is_some()
        };
        match &self.load {
            None => (self.baskets.iter().enumerate())
                .filter(|(_, it)| needed && it.full && it.sides().iter().any(|side| free(side[0])))
                .map(|(k, it)| there(it.at, HANDLES, "Take the charcoal", TAKE + k))
                .collect(),
            Some(it) if matches!(it.does, Does::Walks) => {
                let tips = needed && self.baskets[it.which].full && free(SIDE[0]);
                let tips = tips.then(|| there(HEARTH, 0.9, "Tip it on the fire", TIP));
                // At his feet, so that everything before him comes first.
                let down = there(eye.truncate(), 0., "Set the basket down", DOWN);
                tips.into_iter().chain([down]).collect()
            }
            Some(_) => vec![],
        }
    }

    pub fn take(&mut self, id: usize, now: &mut Now) {
        let eye = now.view.eye;
        let Some(load) = &mut self.load else {
            let Some(basket) = id.checked_sub(TAKE).and_then(|k| self.baskets.get(k)) else {
                return;
            };
            let man = &now.parish.man;
            if man.torch.is_some() || man.held.is_some() {
                now.say("Both your hands have to be free");
                return;
            }
            let far = |side: &[Vec2; 2]| side[0].distance(eye.truncate());
            let ways = basket.sides().into_iter().filter_map(|side| {
                let approach = Approach::find(now.floor, eye, side[0])?;
                Some((side, approach))
            });
            let near = ways.min_by(|a, b| far(&a.0).total_cmp(&far(&b.0)));
            self.load = near.map(|(spot, approach)| Load {
                which: id - TAKE,
                does: Does::Goes(approach),
                spot,
                round: 0.,
            });
            return;
        };
        let [at, front] = self.stands;
        if id == TIP {
            if let Some(approach) = Approach::find(now.floor, eye, SIDE[0]) {
                (load.does, load.spot) = (Does::Brings(approach), SIDE);
            }
        } else if rest::free(now.floor, eye.z, [at, at + ROOM * front]) {
            (load.does, load.spot) = (Does::Lowers(0.), [at, front]);
            self.stands_down();
        } else {
            now.say("There is no room for it here");
        }
    }

    /// The one that he has gets its place on the ground before him.
    fn stands_down(&mut self) {
        let [at, front] = self.stands;
        if let Some(it) = &self.load {
            let basket = &mut self.baskets[it.which];
            basket.at = at + BEFORE * front;
            basket.turn = front.perp().to_angle() + it.round;
        }
    }

    /// One picture of it. Returns whether one has just been tipped out.
    pub fn step(&mut self, now: &mut Now, frame: &Frame) -> bool {
        let front = frame.facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
        let front = front.truncate().normalize_or(Vec2::NEG_Y);
        self.stands = [frame.root.truncate(), front];
        self.minds(now);
        let bare = now.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        let dark = now.passage.is_some_and(|it| it.dark() >= 1.);
        if self.is_wanted() && (now.fights() || !bare || dark || now.parish.is_held()) {
            if self.is_carried() {
                self.stands_down();
            }
            self.load = None;
        }
        let Some(load) = &mut self.load else {
            if now.parish.laden == Some("basket") {
                now.parish.laden = None;
            }
            return false;
        };
        let (dt, [to, front]) = (now.dt, load.spot);
        let mut poured = false;
        match &mut load.does {
            Does::Goes(approach) => match approach.step(to, front, now, frame) {
                Some(true) => {
                    let own = self.baskets[load.which].turn - front.perp().to_angle();
                    load.round = halves(own)[0];
                    load.does = Does::Lifts(0.);
                }
                Some(false) => self.load = None,
                None => {}
            },
            Does::Brings(approach) => {
                if let Some(there) = approach.step(to, front, now, frame) {
                    load.does = if there { Does::Tips(0.) } else { Does::Walks };
                }
            }
            Does::Walks => {}
            Does::Lifts(at) => {
                *at += dt;
                if *at >= LIFTS {
                    load.does = Does::Walks;
                }
            }
            Does::Tips(at) => {
                let before = *at;
                *at += dt;
                if *at >= POURS {
                    self.baskets[load.which].full = false;
                }
                poured = (before..*at).contains(&POURED);
                if *at >= TIPS {
                    load.does = Does::Walks;
                }
            }
            Does::Lowers(at) => {
                *at += dt;
                if *at >= LIFTS {
                    self.load = None;
                }
            }
        }
        now.parish.laden = self.is_carried().then_some("basket");
        poured
    }

    /// Nobody sees how they get back to their place.
    fn minds(&mut self, now: &Now) {
        let eye = now.view.eye;
        let mut all = self.baskets.iter().map(|it| it.at).chain([HEARTH]);
        let away = all.all(|at| now.unseen(at.extend(eye.z)));
        if self.load.is_none() && (away || !self.minded) {
            let left = HOMES.len().saturating_sub(now.parish.done("coal") as usize);
            let full = |k: usize| Basket {
                full: k < left,
                ..Self::default().baskets[k]
            };
            (self.baskets, self.minded) = ([0, 1].map(full), true);
        }
    }

    /// His hands go to it, and then it goes with them.
    pub fn show(&mut self, walk: &Walk, frame: &mut Frame, ground: impl Fn(Vec2) -> f32) {
        let hearth = HEARTH.extend(ground(HEARTH));
        for (k, it) in self.baskets.iter().enumerate() {
            let stands = Mat4::from_translation(it.at.extend(ground(it.at)));
            let stands = stands * Mat4::from_rotation_z(it.turn);
            let heap = Mat4::from_translation(hearth + HEAPS[k]);
            let heap = heap * Mat4::from_rotation_z(0.25 - 0.5 * k as f32);
            self.seen[k] = [stands, if it.full { stands } else { heap }];
        }
        #[cfg(test)]
        {
            self.missed = [None; 2];
        }
        let Some(load) = &self.load else {
            return;
        };
        let (at, key, tilt) = match load.does {
            Does::Goes(_) => return,
            Does::Lifts(at) => (at, Key::between(&LIFT, at), 0.),
            Does::Lowers(at) => (LIFTS - at, Key::between(&LIFT, LIFTS - at), 0.),
            Does::Walks | Does::Brings(_) => (LIFTS, Key::between(&LIFT, LIFTS), 0.),
            Does::Tips(at) => (LIFTS, Key::between(&TILT, at), tipped(at)),
        };
        let share = part(0., GRASPS, at);
        // At first it is where it stands, and in the end where he likes it.
        let free = part(GRASPS, LIFTS, at);
        let basket = self.baskets[load.which];
        let stands = Rigid {
            rotation: Quat::from_rotation_z(basket.turn),
            offset: basket.at.extend(ground(basket.at)),
        };
        let there = seen(frame, stands);
        let low = Vec3::from(LIFT[0].hand).with_x(0.);
        let off = there.point(Vec3::Z * HANDLES) - low;
        let own = (there.rotation * Vec3::X).truncate().to_angle();
        let turn = (1. - free) * halves(own - load.round)[1];
        let by = (1. - free) * off + free * strokes::sways(walk, frame);
        let _missed = both(key, turn, by, share, walk, frame);
        #[cfg(test)]
        if share >= 1. {
            self.missed = _missed.map(Some);
        }
        if share < 1. {
            return;
        }
        let rotation = Quat::from_rotation_x(tilt) * Quat::from_rotation_z(turn + load.round);
        let middle = Vec3::from(key.hand).with_x(0.) + by;
        let held = Rigid {
            rotation,
            offset: middle - rotation * (Vec3::Z * HANDLES),
        };
        let held = placed(frame, held);
        let heap = self.seen[load.which][1];
        let coal = match load.does {
            Does::Tips(at) if at >= POURS => {
                let down = ((at - POURS) / (POURED - POURS)).min(1.).powi(2);
                let [a, b] = [held, heap].map(|it| it.to_scale_rotation_translation());
                Mat4::from_rotation_translation(a.1.slerp(b.1, down), a.2.lerp(b.2, down))
            }
            _ if basket.full => held,
            _ => heap,
        };
        self.seen[load.which] = [held, coal];
    }

    pub fn put(&self, objects: &mut Objects) {
        for (k, [basket, coal]) in self.seen.into_iter().enumerate() {
            let holder = ("labour", k as u64);
            objects.put("coal-basket", holder, basket);
            objects.part("coal-basket", holder, 1, coal);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{
        super::tests::{FIRST, LAST, Pains, stage},
        *,
    };
    use crate::{
        parish::{Date, Moment},
        people::stroke::search::Wish,
        viewer::living::folk::tests::Stage,
    };

    /// He looks at this place and does what is offered there.
    fn does(it: &mut Stage, at: Vec3, line: &str) {
        let way = at - it.view.eye;
        it.view = chase::control(it.view.eye, way.normalize());
        it.draw(1. / 60.);
        it.draw(1. / 60.);
        assert!(
            it.living.hint().contains(line),
            "{line}: {}",
            it.living.hint()
        );
        assert!(it.press(K::KeyX), "{line}");
    }

    /// Somebody who watches him at it.
    #[derive(Default)]
    struct Watch {
        pains: Pains,
        last: Option<[[Mat4; 2]; 2]>,
        fast: f32,
    }

    impl Watch {
        /// Until it is so far. Returns how many seconds that took.
        fn sees(&mut self, it: &mut Stage, hz: f32, until: impl Fn(&Coal, &Parish) -> bool) -> f32 {
            for k in 0..(20. * hz) as usize {
                it.draw(1. / hz);
                let coal = &it.living.systems.labour.coal;
                let doing = match coal.load.as_ref().map(|it| &it.does) {
                    Some(Does::Lifts(at)) => format!("lifts {at:.1}"),
                    Some(Does::Tips(at)) => format!("tips {at:.1}"),
                    Some(Does::Lowers(at)) => format!("lowers {at:.1}"),
                    Some(Does::Goes(_)) => "goes".into(),
                    Some(_) => "carries".into(),
                    None => "free".into(),
                };
                self.pains.feel(it, 0, coal.missed, doing);
                if let Some(last) = self.last.replace(coal.seen) {
                    for (a, b) in last.iter().flatten().zip(coal.seen.iter().flatten()) {
                        let far = a.w_axis.distance(b.w_axis) * hz;
                        self.fast = self.fast.max(far);
                    }
                }
                if until(coal, &it.living.parish) {
                    return k as f32 / hz;
                }
            }
            panic!(
                "it is never so far: {:?}",
                it.living.systems.labour.coal.load
            );
        }
    }

    #[test]
    fn soles_with_the_basket() {
        let mut it = stage(FIRST, HOMES[0] + Vec2::new(0.4, -1.1), 7.5);
        assert_eq!(
            it.living.parish.serve(Calling::of("smith").unwrap()),
            Some(true)
        );
        let walks = |s: &Stage| {
            let load = &s.living.systems.labour.coal.load;
            matches!(load.as_ref().map(|l| &l.does), Some(Does::Walks))
        };
        does(&mut it, HOMES[0].extend(HANDLES), "Take the charcoal");
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, walks);
        feet.check(&mut it, "lift coal", [[10.2, 5.], [6.2, 35.]]);

        it.moves(Vec2::new(-12.9, 30.7));
        does(&mut it, HEARTH.extend(0.9), "Tip it on the fire");
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, walks);
        assert_eq!(it.living.parish.done("coal"), 1);
        feet.check(&mut it, "tip coal", [[1.7, 5.], [1.8, 8.]]);

        it.moves(Vec2::new(-13.4, 31.2));
        does(&mut it, Vec3::new(-14.2, 34., 1.6), "Set the basket down");
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, |s| !s.living.systems.labour.coal.is_wanted());
        feet.check(&mut it, "lower basket", [[0.1, 0.3], [0.1, 0.3]]);
    }

    #[test]
    fn he_brings_both_baskets_to_the_fire_and_it_never_hurts() {
        for (cast, hz) in [(FIRST, 60.), (LAST, 30.)] {
            let mut it = stage(cast, Vec2::new(-13.4, 31.2), 7.5);
            let calling = Calling::of("smith").unwrap();
            assert_eq!(it.living.parish.serve(calling), Some(true));
            let mut watch = Watch::default();
            for k in [0, 1] {
                it.moves(HOMES[k] + Vec2::new(0.4, -1.1));
                let handles = HOMES[k].extend(HANDLES);
                does(&mut it, handles, "Take the charcoal");
                let walks = |coal: &Coal, _: &Parish| {
                    matches!(coal.load.as_ref().map(|it| &it.does), Some(Does::Walks))
                };
                let took = watch.sees(&mut it, hz, walks);
                assert_eq!(it.living.parish.laden, Some("basket"));
                // With both arms full he does nothing else.
                assert!(
                    !it.living.hint().contains("bellows"),
                    "{}",
                    it.living.hint()
                );
                watch.last = None;
                it.moves(Vec2::new(-12.9, 30.7));
                does(&mut it, HEARTH.extend(0.9), "Tip it on the fire");
                let done = k as u32 + 1;
                let tipped = watch.sees(&mut it, hz, |coal, parish| {
                    walks(coal, parish) && parish.done("coal") == done
                });
                println!("{took:.1} s to lift it, {tipped:.1} s to tip it out");
                assert!(!it.living.systems.labour.coal.baskets[k].full);
                watch.last = None;
                // There is room before him.
                it.moves(Vec2::new(-13.4, 31.2));
                does(&mut it, Vec3::new(-14.2, 34., 1.6), "Set the basket down");
                watch.sees(&mut it, hz, |coal, _| !coal.is_wanted());
                assert_eq!(it.living.parish.laden, None);
                watch.last = None;
            }
            watch.pains.judge();
            println!("they go {:.1} m/s", watch.fast);
            assert!(watch.fast < 4.);
            assert_eq!(it.living.parish.next_task().unwrap().id, "piece");
            // Nobody has to see how they are brought back. They are filled
            // for the next morning.
            let homes = |it: &Stage, full: bool| {
                let baskets = &it.living.systems.labour.coal.baskets;
                (0..2).all(|k| baskets[k].at == HOMES[k] && baskets[k].full == full)
            };
            assert!(!homes(&it, false));
            it.moves(Vec2::new(19., 46.));
            it.draw(1. / hz);
            it.draw(1. / hz);
            assert!(homes(&it, false));
            let (year, month, day) = (1368, 9, 6);
            it.living.parish.now = Moment::at(Date { year, month, day }, 7.5);
            it.draw(1. / hz);
            it.draw(1. / hz);
            assert!(homes(&it, true), "{:?}", it.living.parish.service);
        }
    }

    /// The basket is not in his thighs, and hangs where his hands are.
    fn find(
        name: &str,
        keys: &[Key],
        alike: &[(usize, usize)],
        strict: &(dyn Fn(usize) -> Option<f32> + Sync),
    ) {
        Wish {
            keys,
            round: [0.; 2],
            alike,
            strict,
            ends: [Vec3::Z * -0.05, Vec3::Z * 0.05],
            hands: &[0, 1],
            pose: &|keys, _, walk, frame, at| {
                let key = Key::between(keys, at);
                let missed = both(key, 0., Vec3::ZERO, 1., walk, frame);
                (placed(frame, key.held().thing), missed)
            },
            also: &|_, thing| {
                // They stay at the handles, so far from the middle.
                let at = thing.transform_point3(Vec3::ZERO);
                ((at.x.abs() - 0.245) / 0.004).powi(2)
            },
        }
        .find(name, 7_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_lift() {
        find("LIFT", &LIFT, &[(0, 1)], &|k| {
            Some(if k < 2 { 0.8 } else { 0.6 })
        });
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_tilt() {
        find("TILT", &TILT, &[(2, 3), (1, 4)], &|k| {
            (k > 0 && k < 5).then_some(1.6)
        });
    }
}
