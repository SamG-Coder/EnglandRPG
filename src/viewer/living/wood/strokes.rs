//! What his hands do with hazel: the hatchet in the right one and a rod in the
//! left one, both of them at a bond, and both under a faggot that goes on his
//! shoulder. All of it is as he sees it himself, who looks towards -Y and has
//! his left at +X. The feet stay where they are.
//!
//! The keys come from `people::stroke::search`, which the tests at the end can
//! run again.
use crate::people::{
    Rigid,
    stroke::{Held, Key},
    work::{Trunk, part},
};
use glam::Vec3;

// The hatchet. Its origin is the middle of his hand.

/// He stands so far from the rod that he cuts, in metres.
pub(super) const STANDS: f32 = 0.72;
/// Seconds from one stroke to the next, and until the edge is in the wood.
pub(super) const STROKE: f32 = 0.95;
pub(super) const BITES: f32 = 0.52;
/// The middle of the edge.
const EDGE: Vec3 = Vec3::new(0.110, 0., 0.262);

/// From before him up to his right and down to the foot of a rod, aslant from
/// the right, and back.
const CUT: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [-0.254, -0.426, 0.627],
        along: [0.028, -0.885, 0.465],
        palm: [0.670, 0.183, 0.719],
        elbow: [-0.424, 0.382, -0.821],
        trunk: [-0.141, 0.974],
        grip: 0.00,
    },
    Key {
        at: 0.32,
        hand: [-0.351, -0.455, 0.830],
        along: [-0.340, -0.576, 0.744],
        palm: [0.488, -0.015, 0.873],
        elbow: [-0.188, -0.065, -0.980],
        trunk: [-0.219, 0.974],
        grip: 0.00,
    },
    Key {
        at: 0.52,
        hand: [-0.132, -0.407, 0.416],
        along: [-0.179, -0.967, -0.179],
        palm: [0.677, 0.312, 0.666],
        elbow: [-0.282, -0.205, -0.937],
        trunk: [-0.198, 1.000],
        grip: 0.00,
    },
    Key {
        at: 0.58,
        hand: [-0.132, -0.407, 0.416],
        along: [-0.179, -0.967, -0.179],
        palm: [0.677, 0.312, 0.666],
        elbow: [-0.282, -0.205, -0.937],
        trunk: [-0.198, 1.000],
        grip: 0.00,
    },
    Key {
        at: 0.95,
        hand: [-0.254, -0.426, 0.627],
        along: [0.028, -0.885, 0.465],
        palm: [0.670, 0.183, 0.719],
        elbow: [-0.424, 0.382, -0.821],
        trunk: [-0.141, 0.974],
        grip: 0.00,
    },
];

/// The hatchet at his side, while his left hand lays a rod down.
const RESTS: [Key; 2] = [
    Key {
        at: 0.00,
        hand: [-0.270, -0.360, 0.665],
        along: [0.050, -0.931, -0.361],
        palm: [0.999, 0.036, 0.036],
        elbow: [-0.359, 0.599, -0.716],
        trunk: [0.304, 0.501],
        grip: 0.00,
    },
    Key {
        at: 0.30,
        hand: [-0.270, -0.360, 0.665],
        along: [0.050, -0.931, -0.361],
        palm: [0.999, 0.036, 0.036],
        elbow: [-0.359, 0.599, -0.716],
        trunk: [0.304, 0.501],
        grip: 0.00,
    },
];

/// His right hand with the hatchet, so long after the stroke began. The edge
/// comes down on `goal`.
pub(super) fn cuts(at: f32, goal: Vec3) -> Key {
    cuts_by(&CUT, at, goal)
}

fn cuts_by(keys: &[Key], at: f32, goal: Vec3) -> Key {
    let end = Key::between(keys, BITES).held().thing.point(EDGE);
    Key::between(keys, at).moved(goal - end)
}

/// How much of his back is with a rod that came off so long ago, and how much
/// of his right hand is at his side.
pub(super) fn turns(at: f32) -> [f32; 2] {
    [part(0., 0.3, at), part(0.1, LETS_GO, at)]
}

/// His right hand on its way there.
pub(super) fn hangs(right: Key, share: f32) -> Key {
    right.towards(&RESTS[0], share)
}

// The rod.

/// His left hand holds it so far above the cut, in metres.
pub(super) const HOLDS: f32 = 0.60;
/// Seconds until he lets go of it when it is off, until his hands have gone
/// with him to where he stands for the next one, and until it lies there.
pub(super) const LETS_GO: f32 = 0.62;
pub(super) const GOES_ON: f32 = 1.15;
pub(super) const LANDS: f32 = 1.42;
/// The butt is down after so much of the time that it falls.
const BUTT: f32 = 0.7;

/// The left hand on a rod that stands, and with it to his left side. The palm
/// is behind it (`Key`).
const LAY: [Key; 4] = [
    Key {
        at: 0.00,
        hand: [-0.022, -0.684, 0.840],
        along: [-0.066, -0.077, 0.995],
        palm: [0.669, -0.161, -0.726],
        elbow: [-0.136, -0.160, -0.978],
        trunk: [0.079, 0.896],
        grip: 0.00,
    },
    Key {
        at: 0.25,
        hand: [0.224, -0.632, 0.998],
        along: [0.242, -0.040, 0.970],
        palm: [0.532, 0.085, -0.842],
        elbow: [0.214, -0.481, -0.850],
        trunk: [0.083, 0.750],
        grip: 0.00,
    },
    Key {
        at: 0.62,
        hand: [0.538, -0.392, 1.026],
        along: [0.457, 0.152, 0.877],
        palm: [0.341, 0.643, -0.686],
        elbow: [0.376, -0.126, -0.918],
        trunk: [0.307, 0.401],
        grip: 0.00,
    },
    Key {
        at: 0.80,
        hand: [0.538, -0.392, 1.026],
        along: [0.457, 0.152, 0.877],
        palm: [0.341, 0.643, -0.686],
        elbow: [0.376, -0.126, -0.918],
        trunk: [0.307, 0.401],
        grip: 0.00,
    },
];

/// His left hand so long after the rod came off that he holds at this place,
/// and the rod, which goes with the hand until he lets go of it. The other way
/// round the empty hand comes back for the next one.
pub(super) fn lays(at: f32, rod: Rigid) -> (Key, Rigid) {
    lays_by(&LAY, at, rod)
}

fn lays_by(keys: &[Key], at: f32, rod: Rigid) -> (Key, Rigid) {
    let off = rod.point(Vec3::Z * HOLDS) - Vec3::from(keys[0].hand);
    let hand = |at: f32| Key::between(keys, at).moved((1. - part(0., LETS_GO, at)) * off);
    let by = hand(at.min(LETS_GO)).held().thing;
    let from = hand(0.).held().thing;
    (hand(at), by.then(from.undo()).then(rod))
}

/// The way of a rod from his hand to the ground, so long after it came off.
pub(super) fn falls(from: Rigid, to: Rigid, at: f32) -> Rigid {
    let gone = ((at - LETS_GO) / (LANDS - LETS_GO)).clamp(0., 1.);
    let down = (gone / BUTT).min(1.).powi(2);
    Rigid {
        rotation: from.rotation.slerp(to.rotation, gone.powi(2)),
        offset: from.offset.lerp(to.offset, down),
    }
}

/// How he bends between the hatchet in one hand and the rod in the other.
/// `back` says how much of him is still with the last rod, which he has laid
/// down.
pub(super) fn stoops(right: Key, left: Key, back: f32) -> Trunk {
    let own = right.trunk(1.25);
    let there = left.trunk(1.25);
    let between = |a: f32, b: f32| a + back * (b - a);
    Trunk {
        deep: between(own.deep, there.deep),
        turn: between(own.turn, there.turn),
        ..own
    }
}

// A bond.

/// Seconds for one of them, until his hands are at it, until it is round the
/// rods, and until it is tight.
pub(super) const BINDS: f32 = 3.4;
pub(super) const GATHERS: f32 = 0.6;
pub(super) const WINDS: f32 = 1.5;
pub(super) const TIGHT: f32 = 2.5;
/// The bond that the keys are made for lies there.
const BOND: Vec3 = Vec3::new(0., -0.45, 0.10);

/// The right hand at it. The left one is its mirror.
const BIND: [Key; 7] = [
    Key {
        at: 0.00,
        hand: [-0.160, -0.431, 0.193],
        along: [0.104, -0.939, 0.328],
        palm: [0.989, -0.071, 0.131],
        elbow: [-0.137, 0.489, -0.862],
        trunk: [-0.001, 1.208],
        grip: 0.00,
    },
    Key {
        at: 0.60,
        hand: [-0.111, -0.470, 0.151],
        along: [0.099, -0.930, 0.355],
        palm: [0.966, 0.245, 0.075],
        elbow: [-0.143, 0.043, -0.989],
        trunk: [-0.002, 1.254],
        grip: 0.00,
    },
    Key {
        at: 1.10,
        hand: [-0.070, -0.421, 0.181],
        along: [0.111, -0.947, 0.302],
        palm: [0.349, 0.922, -0.170],
        elbow: [-0.227, 0.509, -0.830],
        trunk: [-0.001, 1.223],
        grip: 0.00,
    },
    Key {
        at: 1.50,
        hand: [-0.080, -0.479, 0.171],
        along: [0.095, -0.929, 0.358],
        palm: [0.692, 0.715, -0.098],
        elbow: [-0.199, 0.203, -0.959],
        trunk: [0.000, 1.252],
        grip: 0.00,
    },
    Key {
        at: 2.00,
        hand: [-0.070, -0.431, 0.190],
        along: [0.104, -0.935, 0.338],
        palm: [0.950, 0.041, 0.310],
        elbow: [-0.133, -0.099, -0.986],
        trunk: [-0.000, 1.223],
        grip: 0.00,
    },
    Key {
        at: 2.40,
        hand: [-0.189, -0.431, 0.234],
        along: [0.098, -0.945, 0.312],
        palm: [0.960, 0.269, -0.079],
        elbow: [-0.132, 0.070, -0.989],
        trunk: [-0.001, 1.160],
        grip: 0.00,
    },
    Key {
        at: 3.40,
        hand: [-0.160, -0.431, 0.193],
        along: [0.104, -0.939, 0.328],
        palm: [0.989, -0.071, 0.131],
        elbow: [-0.137, 0.489, -0.862],
        trunk: [-0.001, 1.208],
        grip: 0.00,
    },
];

/// Both his hands at a bond that lies there, so long after he has begun.
pub(super) fn binds(at: f32, bond: Vec3) -> (Trunk, [Option<Held>; 2]) {
    let share = part(0., GATHERS, at) * (1. - part(TIGHT + 0.15, BINDS, at));
    binds_by(&BIND, at, bond, share)
}

fn binds_by(keys: &[Key], at: f32, bond: Vec3, share: f32) -> (Trunk, [Option<Held>; 2]) {
    let key = Key::between(keys, at).moved(bond - BOND);
    let hands = [key, key.other()].map(|key| {
        Some(Held {
            share,
            ..key.held()
        })
    });
    (key.trunk(1.35), hands)
}

// The faggot. Its origin is where it balances, and its Z goes from the butts to
// the tips.

/// Seconds until his hands are under it, and until it is on his shoulder.
pub(super) const GRASPS: f32 = 0.6;
pub(super) const LIFTS: f32 = 2.9;
/// So far before his feet, and so high, is the middle of one on the ground.
pub(super) const BEFORE: f32 = 0.45;
#[cfg(test)]
const HALF: f32 = 0.075;
/// The rods that his hands are at are so far from its middle.
#[cfg(test)]
const OUTER: f32 = 0.055;
/// Seconds in which his right hand lets go. The left one keeps it there.
const FREES: [f32; 2] = [2.05, 2.55];

/// Its middle, the way to its tips and the side that looks up, and how he
/// bends. It lies across before him, with the butts to his right. He takes it
/// up to his breast, and it goes round on to his left shoulder, with the butts
/// before him.
const LIFT: [Key; 7] = [
    way(
        0.00,
        [0.000, -0.450, 0.075],
        [1.000, 0.000, 0.000],
        [0.000, 1.300],
    ),
    way(
        0.60,
        [0.000, -0.450, 0.075],
        [1.000, 0.000, 0.000],
        [0.000, 1.300],
    ),
    way(
        1.15,
        [0.000, -0.400, 0.660],
        [1.000, 0.000, 0.000],
        [0.000, 0.550],
    ),
    way(
        1.60,
        [0.020, -0.420, 1.100],
        [1.000, 0.000, 0.000],
        [0.000, 0.060],
    ),
    way(
        2.05,
        [0.100, -0.330, 1.360],
        [0.800, 0.600, 0.060],
        [0.100, 0.000],
    ),
    way(
        2.45,
        [0.200, -0.060, 1.555],
        [0.200, 0.980, 0.020],
        [0.050, 0.000],
    ),
    way(
        2.75,
        [0.200, 0.000, 1.530],
        [0.000, 0.998, -0.060],
        [0.000, 0.000],
    ),
];

const fn way(at: f32, middle: [f32; 3], tips: [f32; 3], trunk: [f32; 2]) -> Key {
    Key {
        at,
        hand: middle,
        along: tips,
        palm: [0., 0., 1.],
        elbow: [0., 0., -1.],
        trunk,
        grip: 0.,
    }
}

/// His hands on it, as it sees itself: X looks to him while it lies there, and
/// Y up. The right one is under the butts and lets go when the left one has
/// come round to them. That one stays there.
const UNDER: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [0.054, -0.009, -0.320],
        along: [-0.002, -0.030, -1.000],
        palm: [-0.548, 0.168, -0.820],
        elbow: [0.410, 0.658, -0.631],
        trunk: [0.001, 0.001],
        grip: 0.00,
    },
    Key {
        at: 0.60,
        hand: [0.054, -0.009, -0.320],
        along: [-0.002, -0.030, -1.000],
        palm: [-0.548, 0.168, -0.820],
        elbow: [0.410, 0.658, -0.631],
        trunk: [0.001, 0.001],
        grip: 0.00,
    },
    Key {
        at: 1.15,
        hand: [0.038, -0.038, -0.321],
        along: [0.007, 0.002, -1.000],
        palm: [-0.742, 0.611, -0.278],
        elbow: [0.487, 0.660, -0.573],
        trunk: [0.004, 0.001],
        grip: 0.00,
    },
    Key {
        at: 1.60,
        hand: [0.006, -0.053, -0.330],
        along: [-0.031, -0.002, -1.000],
        palm: [-0.194, 0.976, -0.102],
        elbow: [0.206, 0.512, -0.834],
        trunk: [0.003, 0.003],
        grip: 0.00,
    },
    Key {
        at: 2.10,
        hand: [-0.008, -0.053, -0.358],
        along: [0.030, 0.158, -0.987],
        palm: [0.106, 0.858, 0.503],
        elbow: [0.048, -0.261, -0.964],
        trunk: [0.000, 0.001],
        grip: 0.00,
    },
];
const ROUND: [Key; 7] = [
    Key {
        at: 0.00,
        hand: [0.052, -0.017, 0.300],
        along: [-0.003, -0.017, 1.000],
        palm: [0.695, -0.204, -0.689],
        elbow: [0.401, 0.194, -0.895],
        trunk: [-0.001, 0.001],
        grip: 0.00,
    },
    Key {
        at: 0.60,
        hand: [0.052, -0.017, 0.300],
        along: [-0.003, -0.017, 1.000],
        palm: [0.695, -0.204, -0.689],
        elbow: [0.401, 0.194, -0.895],
        trunk: [-0.001, 0.001],
        grip: 0.00,
    },
    Key {
        at: 1.15,
        hand: [0.033, -0.042, 0.300],
        along: [0.005, -0.066, 0.998],
        palm: [0.663, -0.713, 0.227],
        elbow: [0.481, 0.564, -0.671],
        trunk: [-0.003, 0.002],
        grip: 0.00,
    },
    Key {
        at: 1.60,
        hand: [0.002, -0.053, 0.187],
        along: [-0.332, 0.003, 0.943],
        palm: [0.124, -0.958, 0.258],
        elbow: [-0.040, 0.755, -0.655],
        trunk: [-0.005, 0.003],
        grip: 0.00,
    },
    Key {
        at: 2.05,
        hand: [-0.036, -0.041, -0.095],
        along: [-0.678, 0.622, 0.391],
        palm: [-0.408, -0.873, -0.267],
        elbow: [-0.310, 0.119, -0.943],
        trunk: [0.008, 0.005],
        grip: 0.00,
    },
    Key {
        at: 2.45,
        hand: [-0.054, -0.009, -0.359],
        along: [-0.053, 0.744, 0.666],
        palm: [-0.995, -0.051, -0.091],
        elbow: [-0.092, 0.348, -0.933],
        trunk: [0.002, 0.007],
        grip: 0.00,
    },
    Key {
        at: 2.75,
        hand: [-0.055, 0.007, -0.400],
        along: [0.020, 0.730, 0.683],
        palm: [-0.941, -0.241, -0.237],
        elbow: [-0.177, -0.087, -0.980],
        trunk: [-0.087, 0.007],
        grip: 0.00,
    },
];

/// The faggot at a moment, and his hands on it.
#[derive(Clone, Copy, Debug)]
pub(super) struct Load {
    pub thing: Rigid,
    pub trunk: Trunk,
    pub hands: [Option<Held>; 2],
}

/// So long after he has begun to lift it. The other way round he sets it down.
pub(super) fn lifts(at: f32) -> Load {
    lifts_by([&LIFT, &UNDER, &ROUND], at)
}

fn lifts_by([way, right, left]: [&[Key]; 3], at: f32) -> Load {
    let way = Key::between(way, at);
    let thing = way.held().thing;
    let taken = part(0., GRASPS, at);
    let hand = |keys: &[Key], share: f32| {
        let held = Key::between(keys, at).held();
        Some(Held {
            thing: thing.then(held.thing),
            share,
            ..held
        })
    };
    let frees = 1. - part(FREES[0], FREES[1], at);
    Load {
        thing,
        trunk: way.trunk(1.35),
        hands: [hand(right, taken * frees), hand(left, taken)],
    }
}

impl Load {
    /// The same with all of it moved by so much.
    pub fn moved(self, by: Rigid) -> Self {
        let hand = |it: Held| Held {
            thing: by.then(it.thing),
            ..it
        };
        Self {
            thing: by.then(self.thing),
            hands: self.hands.map(|it| it.map(hand)),
            ..self
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{
        Frame, Walk,
        stroke::{hold, placed, search::Wish},
    };
    use glam::{Mat4, Quat};

    /// Rods that lean to his right and to his left, and away from him. He
    /// stands before each of them.
    const RODS: [[f32; 3]; 2] = [[-0.087, 0.10, 0.27], [0.083, 0.06, 0.22]];

    /// Each of the two men that the search looks at has a rod of his own.
    fn rod(walk: &Walk) -> Rigid {
        let [side, away, high] = RODS[usize::from(walk.stature > 0.)];
        Rigid {
            rotation: Quat::from_rotation_y(side) * Quat::from_rotation_x(away),
            offset: Vec3::new(0., -STANDS, high),
        }
    }

    /// Both hands at the stool.
    fn stool(
        keys: [&[Key]; 2],
        at: f32,
        off: f32,
        walk: &Walk,
        frame: &mut Frame,
    ) -> (Mat4, [f32; 2]) {
        let rod = rod(walk);
        let [back, down] = turns(off);
        let right = hangs(cuts_by(keys[0], at, rod.offset), down);
        let (left, _) = lays_by(keys[1], off, rod);
        let trunk = stoops(right, left, back);
        let missed = hold(walk, frame, trunk, [Some(right.held()), Some(left.held())]);
        (placed(frame, right.held().thing), missed)
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_cut() {
        let hit = Vec3::new(0.70, 0., -0.714);
        Wish {
            keys: &CUT,
            round: [0.; 2],
            alike: &[(0, 4), (2, 3)],
            strict: &|k| Some(if k == 2 || k == 3 { 2. } else { 0.7 }),
            ends: [Vec3::Z * -0.09, Vec3::new(0.05, 0., 0.27)],
            hands: &[0, 1],
            pose: &|keys, _, walk, frame, at| stool([keys, &LAY], at, 0., walk, frame),
            also: &|at, thing| {
                let edge = thing.transform_vector3(Vec3::X);
                let off = edge.angle_between(hit).to_degrees();
                if (0.51..0.59).contains(&at) {
                    (off / 6.).powi(2)
                } else {
                    0.
                }
            },
        }
        .find("CUT", 8_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_rest() {
        Wish {
            keys: &RESTS,
            round: [0.; 2],
            alike: &[(0, 1)],
            strict: &|_| Some(1.),
            ends: [Vec3::Z * -0.09, Vec3::new(0.05, 0., 0.27)],
            hands: &[0],
            pose: &|keys, _, walk, frame, _| {
                let (left, _) = lays(LETS_GO, rod(walk));
                let right = keys[0];
                let trunk = stoops(right, left, 1.);
                let missed = hold(walk, frame, trunk, [Some(right.held()), Some(left.held())]);
                (placed(frame, right.held().thing), missed)
            },
            also: &|_, _| 0.,
        }
        .find("RESTS", 4_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_way_to_his_side() {
        Wish {
            keys: &LAY,
            round: [0.; 2],
            alike: &[(2, 3)],
            strict: &|_| Some(1.),
            ends: [Vec3::Z * -0.05, Vec3::Z * 0.05],
            hands: &[1],
            pose: &|keys, _, walk, frame, at| {
                let (_, missed) = stool([&CUT, keys], 0., at, walk, frame);
                let (left, _) = lays_by(keys, at, rod(walk));
                (placed(frame, left.held().thing), missed)
            },
            also: &|_, _| 0.,
        }
        .find("LAY", 8_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_bond() {
        Wish {
            keys: &BIND,
            round: [0.; 2],
            alike: &[(0, 6)],
            strict: &|_| Some(0.5),
            ends: [Vec3::Z * -0.05, Vec3::Z * 0.05],
            hands: &[0, 1],
            pose: &|keys, _, walk, frame, at| {
                let (trunk, hands) = binds_by(keys, at, BOND, 1.);
                let missed = hold(walk, frame, trunk, hands);
                (placed(frame, Key::between(keys, at).held().thing), missed)
            },
            also: &|_, thing| {
                // The two fists are beside each other and not in the ground.
                let at = thing.transform_point3(Vec3::ZERO);
                let near = (0.055 - at.x.abs()).max(0.) / 0.005;
                near.powi(2) + ((0.11 - at.z).max(0.) / 0.01).powi(2)
            },
        }
        .find("BIND", 7_000);
    }

    /// The keys of the left hand come after those of the right one, so much
    /// later, and are looked for together with them.
    const LATER: f32 = 10.;

    fn both(keys: &[Key], right: usize) -> [Vec<Key>; 2] {
        let (a, b) = keys.split_at(right);
        let back = |key: &Key| Key {
            at: key.at - LATER,
            ..*key
        };
        [a.to_vec(), b.iter().map(back).collect()]
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_lift() {
        let way = &LIFT;
        let (right, left) = (&UNDER, &ROUND);
        let late = left.iter().map(|key| Key {
            at: key.at + LATER,
            ..*key
        });
        let keys: Vec<Key> = right.iter().copied().chain(late).collect();
        let n = right.len();
        let when = |at: f32| {
            if at < 0.5 * LATER {
                (0, at)
            } else {
                (1, (at - LATER).max(0.))
            }
        };
        Wish {
            keys: &keys,
            round: [0.; 2],
            alike: &[(0, 1), (n, n + 1)],
            strict: &|_| Some(0.5),
            ends: [Vec3::Z * -0.05, Vec3::Z * 0.05],
            hands: &[0, 1],
            pose: &|keys, _, walk, frame, at| {
                let (i, at) = when(at);
                let [right, left] = both(keys, n);
                let load = lifts_by([way, &right, &left], at);
                let hands = load.hands.map(|it| {
                    it.map(|it| Held {
                        share: if at < GRASPS { 1. } else { it.share },
                        ..it
                    })
                });
                let missed = hold(walk, frame, load.trunk, hands);
                (placed(frame, hands[i].unwrap().thing), missed)
            },
            also: &|at, hand| {
                // It stays on the rods, with the palm to them.
                let (i, at) = when(at);
                if i == 0 && at > FREES[1] {
                    return 0.;
                }
                let load = lifts_by([way, right, left], at);
                let own = load.thing.matrix().inverse() * hand;
                let at = own.transform_point3(Vec3::ZERO).with_z(0.);
                let palm = own.transform_vector3(Vec3::Y) * if i == 1 { -1. } else { 1. };
                let off = palm.angle_between(-at).to_degrees();
                ((at.length() - OUTER) / 0.002).powi(2) + ((off - 12.).max(0.) / 6.).powi(2)
            },
        }
        .find("BOTH", 12_000);
        assert_eq!(way[0].hand, [0., -BEFORE, HALF]);
    }
}
