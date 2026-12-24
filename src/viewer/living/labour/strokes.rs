//! What hands do at a forge: the long hammer, the smith's small one, his tongs
//! and the bellows. All of it is as he sees it himself, who looks towards -Y
//! and has his left at +X. The feet stay where they are.
//!
//! The keys come from `people::stroke::search`, which the tests at the end can
//! run again.
use crate::people::{
    Frame, Rigid, Walk, joint,
    stroke::{Held, Key, hold, placed},
    work::{Grip, Hand, Trunk, part},
};
use glam::{Mat4, Vec2, Vec3};

// The long hammer. Its origin is the free end of the haft.

/// So far from the middle of the anvil stands whoever strikes with it.
pub(super) const STRIKES: f32 = 0.95;
/// Seconds from one blow to the next, and until it comes down.
pub(super) const BLOW: f32 = 1.6;
pub(super) const FALLS: f32 = 0.98;
/// The middle of the face that strikes, and where on the haft his left hand
/// is.
pub(super) const FACE: Vec3 = Vec3::new(0.075, 0., 0.7655);
const BUTT: f32 = 0.075;
const ROUND: [f32; 2] = [0.277, -0.313];

/// From before his breast over his head down to the iron, and back.
const SLEDGE: [Key; 7] = [
    Key {
        at: 0.00,
        hand: [-0.221, -0.433, 1.114],
        along: [-0.796, -0.343, 0.499],
        palm: [0.957, -0.120, 0.265],
        elbow: [-0.009, -0.363, -0.932],
        trunk: [-0.010, 0.010],
        grip: 0.50,
    },
    Key {
        at: 0.40,
        hand: [-0.171, -0.490, 1.483],
        along: [-0.461, -0.204, 0.863],
        palm: [0.977, 0.065, 0.205],
        elbow: [-0.046, -0.301, -0.953],
        trunk: [-0.055, 0.029],
        grip: 0.44,
    },
    Key {
        at: 0.68,
        hand: [-0.082, -0.316, 1.792],
        along: [-0.174, 0.420, 0.890],
        palm: [0.967, 0.175, 0.186],
        elbow: [-0.347, 0.240, -0.907],
        trunk: [-0.113, 0.000],
        grip: 0.36,
    },
    Key {
        at: 0.89,
        hand: [-0.076, -0.582, 1.081],
        along: [-0.219, -0.939, 0.265],
        palm: [0.992, 0.115, -0.059],
        elbow: [-0.140, -0.132, -0.981],
        trunk: [0.004, 0.130],
        grip: 0.30,
    },
    Key {
        at: 0.98,
        hand: [-0.018, -0.443, 0.927],
        along: [-0.040, -0.999, 0.004],
        palm: [0.975, 0.222, -0.001],
        elbow: [-0.212, 0.011, -0.977],
        trunk: [0.066, 0.340],
        grip: 0.26,
    },
    Key {
        at: 1.08,
        hand: [-0.018, -0.443, 0.927],
        along: [-0.040, -0.999, 0.004],
        palm: [0.975, 0.222, -0.001],
        elbow: [-0.212, 0.011, -0.977],
        trunk: [0.066, 0.340],
        grip: 0.26,
    },
    Key {
        at: 1.60,
        hand: [-0.221, -0.433, 1.114],
        along: [-0.796, -0.343, 0.499],
        palm: [0.957, -0.120, 0.265],
        elbow: [-0.009, -0.363, -0.932],
        trunk: [-0.010, 0.010],
        grip: 0.50,
    },
];

/// It leans on the rim of the block with its head and stands on the ground
/// with the end of its haft. He takes it up from there, at first with one hand,
/// and turns it in that.
const LEANS: [Key; 4] = [
    Key {
        at: 0.00,
        hand: [-0.085, -0.624, 0.432],
        along: [0.186, -0.717, 0.671],
        palm: [0.108, -0.421, -0.901],
        elbow: [-0.112, -0.668, -0.736],
        trunk: [0.215, 0.845],
        grip: 0.62,
    },
    Key {
        at: 0.45,
        hand: [-0.085, -0.624, 0.432],
        along: [0.186, -0.717, 0.671],
        palm: [0.108, -0.421, -0.901],
        elbow: [-0.112, -0.668, -0.736],
        trunk: [0.215, 0.845],
        grip: 0.62,
    },
    Key {
        at: 0.85,
        hand: [-0.216, -0.541, 0.791],
        along: [-0.446, -0.586, 0.676],
        palm: [0.751, 0.237, -0.617],
        elbow: [0.012, -0.320, -0.947],
        trunk: [-0.025, 0.350],
        grip: 0.55,
    },
    Key {
        at: 1.35,
        ..SLEDGE[0]
    },
];
/// Seconds of it in which the left hand joins.
const JOINS: [f32; 2] = [0.75, 1.20];
/// How far that hand is turned round the haft while it still leans there.
const LAIN: f32 = 1.56;
/// Seconds to reach for it, and until he holds it before him.
const BENDS: f32 = 0.45;
pub(super) const TAKES: f32 = 1.35;

// The small hammer. Its origin is the free end of the haft too.

/// Seconds until he has it, and those in which his hand goes there.
pub(super) const GRASPS: f32 = 0.8;
pub(super) const REACHES: f32 = 0.35;

/// So far from the middle of the anvil stands the smith.
pub(super) const HITS: f32 = 0.64;
/// Seconds from one blow to the next, and until it comes down.
pub(super) const TAP: f32 = 0.96;
pub(super) const TAPS: f32 = 0.50;
pub(super) const POLL: Vec3 = Vec3::new(0.057, 0., 0.3055);

const HAMMER: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [-0.200, -0.420, 0.980],
        along: [0.550, -0.600, 0.580],
        palm: [0.804, 0.530, -0.271],
        elbow: [-0.485, 0.205, -0.850],
        trunk: [0.000, 0.160],
        grip: 0.07,
    },
    Key {
        at: 0.26,
        hand: [-0.242, -0.367, 1.229],
        along: [0.147, -0.257, 0.955],
        palm: [0.889, -0.025, -0.456],
        elbow: [-0.502, 0.182, -0.846],
        trunk: [-0.059, 0.113],
        grip: 0.07,
    },
    Key {
        at: 0.50,
        hand: [-0.171, -0.458, 0.790],
        along: [0.679, -0.734, 0.000],
        palm: [0.667, 0.745, 0.000],
        elbow: [-0.506, 0.651, -0.566],
        trunk: [0.034, 0.224],
        grip: 0.07,
    },
    Key {
        at: 0.55,
        hand: [-0.171, -0.458, 0.790],
        along: [0.679, -0.734, 0.000],
        palm: [0.667, 0.745, 0.000],
        elbow: [-0.506, 0.651, -0.566],
        trunk: [0.034, 0.224],
        grip: 0.07,
    },
    Key {
        at: 0.96,
        hand: [-0.200, -0.420, 0.980],
        along: [0.550, -0.600, 0.580],
        palm: [0.804, 0.530, -0.271],
        elbow: [-0.485, 0.205, -0.850],
        trunk: [0.000, 0.160],
        grip: 0.07,
    },
];

/// It stands on its face at the end of the anvil, and he takes it from there.
const STANDS: [Key; 3] = [
    Key {
        at: 0.00,
        hand: [-0.055, -0.415, 0.774],
        along: [0.041, -0.999, 0.000],
        palm: [0.840, 0.542, 0.000],
        elbow: [-0.324, 0.588, -0.741],
        trunk: [0.030, 0.250],
        grip: 0.07,
    },
    Key {
        at: 0.35,
        hand: [-0.055, -0.415, 0.774],
        along: [0.041, -0.999, 0.000],
        palm: [0.840, 0.542, 0.000],
        elbow: [-0.324, 0.588, -0.741],
        trunk: [0.030, 0.250],
        grip: 0.07,
    },
    Key {
        at: 0.80,
        ..HAMMER[0]
    },
];

/// The jaws hold the iron so far from the middle of his grip, and it is so
/// thick. He stirs the coals for so many seconds.
pub(super) const JAWS: f32 = 0.340;
pub(super) const THICK: f32 = 0.0055;
pub(super) const STIRS: f32 = 2.4;
/// The rivet of the tongs, and the stages of the iron between a bar and a
/// shoe, as tools/blender/smith_tools.py and iron.py make them.
pub(super) const RIVET: f32 = 0.24;
pub(super) const STAGES: usize = 9;

/// His tongs with the iron: on the rim of the hearth, before him while he
/// turns, on the anvil, and over the water and in it.
const TONGS: [Key; 9] = [
    Key {
        at: 0.00,
        hand: [0.130, -0.420, 0.740],
        along: [-0.190, -0.982, -0.010],
        palm: [0.860, 0.170, -0.481],
        elbow: [-0.497, -0.394, -0.773],
        trunk: [-0.051, 0.380],
        grip: 0.00,
    },
    Key {
        at: 0.50,
        hand: [0.130, -0.420, 0.740],
        along: [-0.190, -0.982, -0.010],
        palm: [0.860, 0.170, -0.481],
        elbow: [-0.497, -0.394, -0.773],
        trunk: [-0.051, 0.380],
        grip: 0.00,
    },
    Key {
        at: 1.10,
        hand: [0.180, -0.340, 1.000],
        along: [-0.149, -0.951, 0.271],
        palm: [0.886, -0.372, -0.278],
        elbow: [-0.855, 0.322, -0.407],
        trunk: [-0.001, 0.080],
        grip: 0.00,
    },
    Key {
        at: 1.50,
        hand: [0.180, -0.340, 1.000],
        along: [-0.149, -0.951, 0.271],
        palm: [0.886, -0.372, -0.278],
        elbow: [-0.855, 0.322, -0.407],
        trunk: [-0.001, 0.080],
        grip: 0.00,
    },
    Key {
        at: 2.10,
        hand: [0.296, -0.146, 0.746],
        along: [-0.442, -0.896, -0.035],
        palm: [0.961, -0.231, -0.152],
        elbow: [-0.816, 0.315, 0.484],
        trunk: [0.126, 0.160],
        grip: 0.00,
    },
    Key {
        at: 2.60,
        hand: [0.296, -0.146, 0.746],
        along: [-0.442, -0.896, -0.035],
        palm: [0.961, -0.231, -0.152],
        elbow: [-0.816, 0.315, 0.484],
        trunk: [0.126, 0.160],
        grip: 0.00,
    },
    Key {
        at: 3.30,
        hand: [0.122, -0.362, 0.764],
        along: [-0.031, -0.836, -0.548],
        palm: [0.819, 0.011, -0.574],
        elbow: [-0.645, 0.764, -0.005],
        trunk: [-0.102, 0.152],
        grip: 0.00,
    },
    Key {
        at: 3.80,
        hand: [0.093, -0.362, 0.555],
        along: [-0.001, -0.710, -0.705],
        palm: [0.778, 0.541, -0.320],
        elbow: [-0.677, -0.109, -0.727],
        trunk: [-0.080, 0.455],
        grip: 0.00,
    },
    Key {
        at: 4.00,
        hand: [0.093, -0.362, 0.555],
        along: [-0.001, -0.710, -0.705],
        palm: [0.778, 0.541, -0.320],
        elbow: [-0.677, -0.109, -0.727],
        trunk: [-0.080, 0.455],
        grip: 0.00,
    },
];

/// The tongs with the next bar, which lies ready beside the fire to his left.
pub(super) const ASIDE: Key = Key {
    at: 0.,
    hand: [0.230, -0.420, 0.740],
    along: [0.120, -0.993, -0.010],
    palm: [0.765, 0.427, -0.481],
    elbow: [-0.497, -0.394, -0.773],
    trunk: [0.040, 0.380],
    grip: 0.,
};

// The bellows, as they are in tools/blender/bellows.py.

/// The man at the bellows is so far from their hinge, which is so high. Their
/// handles are so far beside him, so long, and so far above the board.
pub(super) const BLOWS: f32 = 1.55;
pub(super) const HINGE: f32 = 0.65;
pub(super) const BESIDE: f32 = 0.26;
const HANDLE: [f32; 2] = [1.12, 0.02];
/// How far the upper board is turned up when they are empty and full, in
/// radians.
pub(super) const TURNS: [f32; 2] = [0.075, 0.415];
/// Seconds in which both have been emptied once.
pub(super) const BREATH: f32 = 2.5;
/// The share of it in which a board goes down.
const DOWN: f32 = 0.46;

/// How a hand lies on the handle while that is low and while it is high. Only
/// the palm, the elbow and the trunk count, the bellows have the rest.
const PUSH: [Key; 3] = [
    Key {
        at: 0.00,
        hand: [-0.260, -0.430, 0.750],
        along: [1.000, 0.000, 0.000],
        palm: [-0.813, 0.518, -0.268],
        elbow: [-0.620, 0.681, 0.391],
        trunk: [0.082, 0.272],
        grip: 0.00,
    },
    Key {
        at: 1.00,
        hand: [-0.260, -0.530, 1.120],
        along: [1.000, 0.002, 0.000],
        palm: [-0.547, 0.408, -0.731],
        elbow: [-0.998, -0.043, 0.041],
        trunk: [-0.063, 0.225],
        grip: 0.00,
    },
    Key {
        at: 2.00,
        hand: [-0.260, -0.430, 0.750],
        along: [1.000, 0.000, 0.000],
        palm: [-0.813, 0.518, -0.268],
        elbow: [-0.620, 0.681, 0.391],
        trunk: [0.082, 0.272],
        grip: 0.00,
    },
];

/// How far the upper board of a bellows is turned up that is so full.
pub(super) fn turned(full: f32) -> f32 {
    TURNS[0] + full * (TURNS[1] - TURNS[0])
}

/// So much of that turn goes to each fold of the leather between the boards.
pub(super) const FOLDS: usize = 8;
pub(super) fn folded(k: usize) -> f32 {
    (k as f32 + 0.5) / FOLDS as f32
}

/// How full a bellows is, of one, so long after its board was down.
pub(super) fn full(phase: f32) -> f32 {
    let t = phase.rem_euclid(1.);
    let up = 1. - DOWN;
    if t < up {
        part(0., up, t)
    } else {
        1. - part(up, 1., t)
    }
}

/// His hands on the handles of bellows that are so full, the right one first.
/// `stand` is where he has to be for them, on the ground that they stand on.
/// Returns how far his hands miss them.
pub(super) fn blows(
    walk: &Walk,
    frame: &mut Frame,
    stand: Rigid,
    full: [f32; 2],
    share: f32,
) -> [f32; 2] {
    blows_by(&PUSH, walk, frame, stand, full, share)
}

fn blows_by(
    keys: &[Key],
    walk: &Walk,
    frame: &mut Frame,
    stand: Rigid,
    full: [f32; 2],
    share: f32,
) -> [f32; 2] {
    let (turn, root) = (stand.rotation, stand.offset);
    let see = |v: Vec3, i: usize| if i == 1 { Vec3::new(-v.x, v.y, v.z) } else { v };
    let own = full.map(|full| Key::between(keys, full));
    let hands = [0, 1].map(|i| {
        let up = turned(full[i]);
        let [long, over] = HANDLE;
        let (sin, cos) = up.sin_cos();
        let at = Vec3::new(
            -BESIDE,
            -(BLOWS - long * cos + over * sin),
            HINGE + long * sin + over * cos,
        );
        let way = |v: [f32; 3]| turn * see(Vec3::from(v), i);
        Some(Hand {
            at: root + turn * see(at, i),
            along: way([1., 0., 0.]),
            palm: way(own[i].palm).normalize(),
            elbow: own[i].elbow.into(),
            grip: Grip::Shaft,
            share,
        })
    });
    let [a, b] = own.map(|key| key.trunk);
    let trunk = Trunk {
        turn: 0.5 * (a[0] - b[0]),
        deep: 0.5 * (a[1] + b[1]),
        most: 0.6,
        shift: Vec2::ZERO,
    };
    walk.work(frame, trunk, hands)
}

/// What he has in his hands, the right one first, and how he stands with it.
#[derive(Clone, Copy, Debug)]
pub(super) struct Pose {
    pub hands: [Option<Held>; 2],
    pub trunk: Trunk,
}

impl Pose {
    /// His hands go there. Returns where each of the things is, and how far
    /// his hands miss them.
    pub fn take(self, walk: &Walk, frame: &mut Frame) -> ([Mat4; 2], [f32; 2]) {
        let missed = hold(walk, frame, self.trunk, self.hands);
        let thing = |it: Option<Held>| it.map_or(Mat4::IDENTITY, |it| placed(frame, it.thing));
        (self.hands.map(thing), missed)
    }
}

/// How far his breast is from where it would be if he stood like a post. What
/// he holds before it goes along.
pub(in crate::viewer::living) fn sways(walk: &Walk, frame: &Frame) -> Vec3 {
    let middle = Vec3::Z * (1.30 + walk.stature);
    frame.joints[joint::CHEST].point(middle) - middle
}

/// So long after he has begun with a blow of the long hammer. It comes down
/// on `goal`, as he sees it.
pub(super) fn strikes(at: f32, goal: Vec3, sway: Vec3) -> Pose {
    strikes_by(&SLEDGE, ROUND, at, goal, sway)
}

fn strikes_by(keys: &[Key], round: [f32; 2], at: f32, goal: Vec3, sway: Vec3) -> Pose {
    let end = Key::between(keys, FALLS).held().thing.point(FACE);
    let share = part(0.3, 0.8, at) * (1. - part(1.1, 1.5, at));
    let key = Key::between(keys, at).moved(sway.lerp(goal - end, share));
    both(key, round, 1.)
}

/// Both hands are on the long hammer, or the left one is on its way there.
fn both(key: Key, round: [f32; 2], share: f32) -> Pose {
    let it = key.held();
    Pose {
        hands: [
            Some(Held {
                round: round[0],
                ..it
            }),
            Some(Held {
                at: BUTT,
                round: round[1],
                share,
                ..it
            }),
        ],
        trunk: key.trunk(1.),
    }
}

/// He takes the long hammer up from the block. The hand goes there first.
pub(super) fn takes(at: f32, sway: Vec3) -> Pose {
    takes_by(&LEANS, LAIN, at, sway)
}

fn takes_by(keys: &[Key], lain: f32, at: f32, sway: Vec3) -> Pose {
    let free = part(BENDS, JOINS[1], at);
    let key = Key::between(keys, at).moved(free * sway);
    let left = part(JOINS[0], JOINS[1], at);
    let mut pose = both(key, [lain + (ROUND[0] - lain) * free, ROUND[1]], left);
    pose.hands[0] = pose.hands[0].map(|it| Held {
        share: part(0., BENDS, at),
        ..it
    });
    pose
}

/// Where the long hammer leans, as whoever strikes with it sees it.
pub(super) fn leans() -> Rigid {
    LEANS[0].held().thing
}

/// His tongs at a moment of `TONGS`.
pub(super) fn tongs(at: f32) -> Key {
    Key::between(&TONGS, at)
}

/// He takes the small hammer from the end of the anvil.
pub(super) fn grasps(at: f32) -> Key {
    Key::between(&STANDS, at)
}

/// One blow of the small hammer, on `goal`.
pub(super) fn taps(at: f32, goal: Vec3) -> Key {
    taps_by(&HAMMER, at, goal)
}

fn taps_by(keys: &[Key], at: f32, goal: Vec3) -> Key {
    let end = Key::between(keys, TAPS).held().thing.point(POLL);
    let share = part(0.28, 0.46, at) * (1. - part(0.6, 0.9, at));
    Key::between(keys, at).moved(share * (goal - end))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::stroke::{search::Wish, seen};

    /// How high the iron lies on the anvil, above the ground.
    const IRON: f32 = 0.735;
    const GOAL: Vec3 = Vec3::new(0., -STRIKES, IRON);
    const HIT: Vec3 = Vec3::new(0., -HITS, IRON);

    fn flat(thing: Mat4, unit: f32) -> f32 {
        let down = thing.transform_vector3(Vec3::X);
        (down.angle_between(Vec3::NEG_Z).to_degrees() / unit).powi(2)
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_long_hammer() {
        Wish {
            keys: &SLEDGE,
            round: ROUND,
            alike: &[(0, 6), (4, 5)],
            strict: &|k| Some(if k == 4 || k == 5 { 5. } else { 1. }),
            ends: [Vec3::ZERO, Vec3::Z * FACE.z],
            hands: &[0, 1],
            pose: &|keys, round, walk, frame, at| {
                let pose = strikes_by(keys, round, at, GOAL, Vec3::ZERO);
                let (things, missed) = pose.take(walk, frame);
                (things[0], missed)
            },
            also: &|at, thing| {
                if (0.9..1.09).contains(&at) {
                    flat(thing, if at > 0.97 { 2. } else { 8. })
                } else {
                    0.
                }
            },
        }
        .find("SLEDGE", 9_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_how_he_takes_it_up() {
        // Its head is so near the middle of his way to the anvil that the rim
        // of the block is under it.
        let lies = LEANS[0].held().thing;
        Wish {
            keys: &LEANS,
            round: [0.; 2],
            alike: &[(0, 1)],
            strict: &|k| (k < 3).then_some(1.),
            ends: [Vec3::Z * 0.1, Vec3::Z * FACE.z],
            hands: &[0],
            pose: &|keys, more, walk, frame, at| {
                let pose = takes_by(keys, LAIN + more[0], at.max(BENDS), Vec3::ZERO);
                let (things, missed) = pose.take(walk, frame);
                (things[0], missed)
            },
            also: &|at, thing| {
                let off = |p: Vec3| thing.transform_point3(p).distance(lies.point(p));
                let all = [Vec3::ZERO, Vec3::Z * FACE.z, FACE].map(|p| (off(p) / 0.002).powi(2));
                if at < BENDS + 0.01 {
                    all.iter().sum()
                } else {
                    0.
                }
            },
        }
        .find("LEANS", 9_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_small_hammer() {
        Wish {
            keys: &HAMMER,
            round: [0.; 2],
            alike: &[(0, 4), (2, 3)],
            strict: &|k| Some(if k == 2 || k == 3 { 3. } else { 1. }),
            ends: [Vec3::ZERO, Vec3::Z * POLL.z],
            hands: &[0],
            pose: &|keys, _, walk, frame, at| {
                let key = taps_by(keys, at, HIT);
                let it = key.held();
                let missed = hold(walk, frame, key.trunk(0.8), [Some(it), None]);
                (placed(frame, it.thing), missed)
            },
            also: &|at, thing| {
                if (0.49..0.56).contains(&at) {
                    flat(thing, 2.)
                } else {
                    0.
                }
            },
        }
        .find("HAMMER", 9_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_how_he_takes_the_small_one() {
        // It stands near the end of the anvil, beside the iron.
        const STANDS_AT: Vec3 = Vec3::new(-0.045, -HITS - 0.01, 0.715);
        Wish {
            keys: &STANDS,
            round: [0.; 2],
            alike: &[(0, 1)],
            strict: &|k| (k < 2).then_some(3.),
            ends: [Vec3::ZERO, Vec3::Z * POLL.z],
            hands: &[0],
            pose: &|keys, _, walk, frame, at| {
                let key = Key::between(keys, at);
                let it = key.held();
                let missed = hold(walk, frame, key.trunk(0.8), [Some(it), None]);
                (placed(frame, it.thing), missed)
            },
            also: &|at, thing| {
                if at < 0.36 {
                    let off = thing.transform_point3(POLL).distance(STANDS_AT);
                    flat(thing, 1.) + (off / 0.004).powi(2)
                } else {
                    0.
                }
            },
        }
        .find("STANDS", 9_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_tongs() {
        Wish {
            keys: &TONGS,
            round: [0.; 2],
            alike: &[(0, 1), (2, 3), (4, 5), (7, 8)],
            strict: &|k| (k > 5).then_some(3.),
            ends: [Vec3::Z * -0.12, Vec3::Z * 0.60],
            hands: &[1],
            pose: &|keys, _, walk, frame, at| {
                let key = Key::between(keys, at);
                let it = key.held();
                let missed = hold(walk, frame, key.trunk(0.9), [None, Some(it)]);
                (placed(frame, it.thing), missed)
            },
            also: &|_, _| 0.,
        }
        .find("TONGS", 9_000);
    }

    #[test]
    #[ignore = "finds new keys and prints them"]
    fn find_the_bellows() {
        Wish {
            keys: &PUSH,
            round: [0.; 2],
            alike: &[(0, 2)],
            strict: &|_| Some(1.),
            ends: [Vec3::Z; 2],
            hands: &[0, 1],
            pose: &|keys, _, walk, frame, at| {
                let full = [at, 1. - at].map(|x| if x > 1. { 2. - x } else { x.abs() });
                let there = seen(frame, Rigid::ID).undo();
                let missed = blows_by(keys, walk, frame, there, full, 1.);
                (Mat4::from_translation(Vec3::NEG_Y * 0.5), missed)
            },
            also: &|_, _| 0.,
        }
        .find("PUSH", 9_000);
    }
}
