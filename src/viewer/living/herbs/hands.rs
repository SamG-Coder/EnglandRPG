//! How his right hand goes to a stem, to fruit on a twig and to a peg, and
//! from there into the bosom of his cote. All of it is as he sees it himself,
//! who looks towards -Y and has his left at +X (`people::stroke`).
use crate::people::{
    Frame, Walk,
    stroke::{Key, placed},
    work::{DEEPEST, Grip, Hand, Trunk, part},
};
use glam::{Quat, Vec3, Vec4Swizzles};

/// So far he stoops before his left hand looks for his knee, and until it is
/// there.
const LEANS: [f32; 2] = [0.35, 0.85];
/// Whoever bends farther than this has his hand below his hips.
const STOOPS: f32 = 0.3;

/// The right hand at a stem that comes out of the ground, low and higher up,
/// then on its way up from there, before his breast, where he looks at it, and
/// in the bosom of his cote.
pub(super) const STEM: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [-0.160, -0.520, 0.060],
        along: [0.032, -0.952, 0.304],
        palm: [0.989, 0.074, 0.127],
        elbow: [-0.187, -0.152, -0.971],
        trunk: [0.000, 1.300],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.180, -0.520, 0.300],
        along: [0.020, -0.950, 0.313],
        palm: [0.993, 0.054, 0.101],
        elbow: [-0.162, 0.269, -0.949],
        trunk: [0.000, 0.950],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.200, -0.380, 0.680],
        along: [-0.011, -0.922, 0.387],
        palm: [0.984, 0.059, 0.169],
        elbow: [-0.191, 0.417, -0.889],
        trunk: [0.000, 0.450],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.120, -0.300, 1.180],
        along: [-0.016, -0.376, 0.927],
        palm: [0.869, 0.454, 0.199],
        elbow: [-0.331, 0.544, -0.771],
        trunk: [0.000, 0.030],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.050, -0.200, 1.240],
        along: [-0.088, -0.379, 0.921],
        palm: [0.440, 0.815, 0.378],
        elbow: [-0.619, 0.604, -0.502],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];
/// Under fruit on a twig with the palm upwards, low, higher and as high as his
/// eyes, then the same before his breast and in his cote.
pub(super) const FRUIT: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [-0.160, -0.420, 0.900],
        along: [-0.916, -0.399, 0.052],
        palm: [0.265, -0.501, 0.824],
        elbow: [0.156, 0.711, -0.686],
        trunk: [0.000, 0.120],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.160, -0.420, 1.250],
        along: [-0.940, -0.235, 0.247],
        palm: [0.153, 0.358, 0.921],
        elbow: [0.026, -0.418, -0.908],
        trunk: [0.000, 0.020],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.160, -0.420, 1.650],
        along: [-0.994, -0.032, 0.106],
        palm: [0.030, 0.846, 0.533],
        elbow: [0.432, -0.750, -0.501],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.120, -0.300, 1.130],
        along: [-0.849, -0.423, 0.317],
        palm: [0.279, 0.152, 0.948],
        elbow: [-0.021, 0.057, -0.998],
        trunk: [0.000, 0.030],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.050, -0.200, 1.220],
        along: [-0.463, -0.358, 0.811],
        palm: [0.458, 0.686, 0.565],
        elbow: [-0.515, 0.744, -0.427],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];
/// At the peg: before it and higher, over it, and down on it.
pub(super) const PEG: [Key; 3] = [
    Key {
        at: 0.00,
        hand: [-0.150, -0.300, 1.760],
        along: [-0.063, 0.661, 0.748],
        palm: [0.942, 0.288, -0.174],
        elbow: [-0.226, 0.200, -0.950],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.150, -0.360, 1.760],
        along: [-0.041, 0.583, 0.811],
        palm: [0.970, 0.217, -0.107],
        elbow: [-0.128, 0.324, -0.937],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.150, -0.360, 1.728],
        along: [-0.044, 0.584, 0.810],
        palm: [0.966, 0.231, -0.114],
        elbow: [-0.138, 0.314, -0.939],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];

/// With the palm on something that lies there: on the ground, on a stool, on a
/// table and on a chest, and then before him with it.
pub(in super::super) const OVER: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [-0.160, -0.480, 0.050],
        along: [0.952, -0.307, -0.002],
        palm: [0.284, 0.881, -0.379],
        elbow: [-0.420, -0.903, 0.086],
        trunk: [0.000, 1.300],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.160, -0.480, 0.450],
        along: [0.951, -0.308, 0.033],
        palm: [0.290, 0.847, -0.445],
        elbow: [-0.760, 0.621, -0.193],
        trunk: [0.000, 0.700],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.170, -0.400, 0.850],
        along: [0.940, -0.302, 0.158],
        palm: [0.323, 0.641, -0.696],
        elbow: [-0.482, -0.215, -0.849],
        trunk: [0.000, 0.280],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.170, -0.380, 1.250],
        along: [0.964, 0.135, 0.230],
        palm: [0.241, -0.073, -0.968],
        elbow: [-0.715, 0.377, -0.588],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.160, -0.330, 1.050],
        along: [0.821, -0.349, 0.452],
        palm: [0.549, 0.263, -0.794],
        elbow: [-0.367, 0.928, -0.067],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];
/// Round a cup from its right side: on the ground, on a stool, on a table and
/// on a chest, and then before him.
pub(in super::super) const CUP: [Key; 5] = [
    Key {
        at: 0.00,
        hand: [-0.180, -0.480, 0.050],
        along: [0.114, -0.953, 0.281],
        palm: [0.989, 0.135, 0.056],
        elbow: [-0.262, 0.257, -0.930],
        trunk: [0.000, 1.300],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.180, -0.480, 0.450],
        along: [0.124, -0.917, 0.378],
        palm: [0.988, 0.149, 0.037],
        elbow: [-0.294, -0.006, -0.956],
        trunk: [0.000, 0.700],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.180, -0.400, 0.850],
        along: [0.033, -0.737, 0.675],
        palm: [0.993, 0.100, 0.061],
        elbow: [-0.107, -0.327, -0.939],
        trunk: [0.000, 0.280],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.180, -0.380, 1.250],
        along: [-0.058, 0.066, 0.996],
        palm: [0.944, 0.329, 0.033],
        elbow: [-0.322, 0.521, -0.790],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.160, -0.330, 1.050],
        along: [0.018, -0.387, 0.922],
        palm: [0.965, 0.248, 0.086],
        elbow: [-0.287, 0.814, -0.506],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];
/// With something in his whole hand before his breast, and in the bosom of his
/// cote.
pub(super) const STOWS: [Key; 2] = [
    Key {
        at: 0.00,
        hand: [-0.130, -0.320, 1.160],
        along: [0.227, -0.082, 0.970],
        palm: [0.819, 0.555, -0.145],
        elbow: [-0.609, 0.546, -0.575],
        trunk: [0.000, 0.030],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [-0.060, -0.220, 1.230],
        along: [-0.089, -0.130, 0.988],
        palm: [0.491, 0.857, 0.157],
        elbow: [-0.725, 0.387, -0.570],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];
/// With a sword before him, the point to his left, and at his left hip.
pub(in super::super) const SIDE: [Key; 2] = [
    Key {
        at: 0.00,
        hand: [-0.080, -0.380, 1.050],
        along: [0.721, -0.019, 0.693],
        palm: [0.525, 0.667, -0.528],
        elbow: [-0.742, 0.666, 0.072],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.00,
        hand: [0.060, -0.250, 1.020],
        along: [0.686, 0.678, 0.265],
        palm: [-0.110, 0.457, -0.883],
        elbow: [-0.884, 0.147, -0.444],
        trunk: [0.000, 0.000],
        grip: 0.00,
    },
];

/// What he does there.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(in super::super) enum Reach {
    /// He takes a plant so high above the ground, or fruit.
    Stem(f32),
    Twig(f32),
    /// He hangs a bunch on a peg, or takes one down.
    Up,
    Down,
    /// He takes something up that lies so high: food and a cup, which stay in
    /// his hand, a sword that goes to his side, and what goes into his cote.
    Food(f32),
    Cup(f32),
    Sword(f32),
    Thing(f32),
}

/// The whole of a movement.
#[derive(Debug)]
pub(in super::super) struct Course {
    keys: Vec<Key>,
    /// The key at which his hand is where the thing grows or hangs.
    meets: usize,
    pub grip: Grip,
    /// Seconds until his hand is at the first key, the time in which he has
    /// the thing, and the end, when his hand hangs down again.
    pub there: f32,
    pub has: [f32; 2],
    pub ends: f32,
    /// When that place does not matter for his hand, and when it is exactly
    /// there.
    near: [f32; 2],
    /// It goes into his cote, or comes out of there.
    stowed: bool,
    /// So far he leans to it where his arm is too short, though he need not
    /// stoop.
    leans: f32,
}

/// The hand at this height, between the two of these keys that are next to it.
fn high(keys: &[Key], z: f32) -> Key {
    let k = keys.partition_point(|key| key.hand[2] <= z);
    let k = k.clamp(1, keys.len() - 1);
    let [low, high] = [keys[k - 1], keys[k]];
    let share = (z - low.hand[2]) / (high.hand[2] - low.hand[2]);
    low.towards(&high, share.clamp(0., 1.))
}

impl Course {
    pub fn of(reach: Reach) -> Self {
        let [.., rising, breast, bosom] = STEM;
        let [.., handful, stowed] = FRUIT;
        let [before, over, on] = PEG;
        let shaft = |keys: Vec<(f32, Key)>, meets, [there, from, to, ends]: [f32; 4], near| Self {
            keys: (keys.into_iter())
                .map(|(at, key)| Key { at, ..key })
                .collect(),
            meets,
            grip: Grip::Shaft,
            there,
            has: [from, to],
            ends,
            near,
            stowed: true,
            leans: 0.,
        };
        // He is sooner at a table than at the ground.
        let up = |keys: [Key; 5], z: f32, then: &[(f32, Key)], end: f32| {
            let low = high(&keys[..4], z);
            let there = 0.50 + 0.35 * part(0.8, 0.1, z);
            let takes = there + 0.20;
            // Half way up his hand is as it would be at a table so high.
            let first = then[0];
            let half = high(&keys[..4], 0.5 * (low.hand[2] + first.1.hand[2]));
            let mut keys = vec![(0., low), (takes, low), (takes + 0.5 * first.0, half)];
            keys.extend(then.iter().map(|(at, key)| (takes + at, *key)));
            let last = takes + then[then.len() - 1].0;
            let lifted = takes + then[0].0;
            Self {
                grip: Grip::Full,
                leans: LEANS[1],
                ..shaft(keys, 1, [there, takes, last, last + end], [lifted, takes])
            }
        };
        match reach {
            Reach::Food(z) | Reach::Cup(z) => {
                let keys = if reach == Reach::Cup(z) { CUP } else { OVER };
                let before = keys[4];
                Self {
                    stowed: false,
                    ..up(keys, z, &[(0.80, before), (1.05, before)], 0.50)
                }
            }
            Reach::Sword(z) => {
                let [before, hip] = SIDE;
                Self {
                    stowed: false,
                    ..up(OVER, z, &[(0.80, before), (1.40, hip), (1.60, hip)], 0.45)
                }
            }
            Reach::Thing(z) => {
                let [breast, bosom] = STOWS;
                let then = [(0.75, breast), (0.90, breast), (1.35, bosom)];
                up(OVER, z, &then, 0.50)
            }
            Reach::Stem(z) => {
                let low = high(&STEM[..2], z);
                let keys = vec![
                    (0., low),
                    (1.40, low),
                    (1.90, rising),
                    (2.45, breast),
                    (2.75, breast),
                    (3.25, bosom),
                ];
                shaft(keys, 1, [1.05, 1.40, 3.25, 3.80], [2.30, 1.40])
            }
            Reach::Twig(z) => {
                let twig = high(&FRUIT[..3], z);
                let keys = vec![
                    (0., twig),
                    (1.05, twig),
                    (1.75, handful),
                    (2.00, handful),
                    (2.50, stowed),
                ];
                Self {
                    grip: Grip::Full,
                    ..shaft(keys, 1, [0.80, 1.05, 2.50, 3.00], [1.75, 1.05])
                }
            }
            Reach::Up => {
                let keys = vec![
                    (0., bosom),
                    (0.80, bosom),
                    (1.40, breast),
                    (2.20, before),
                    (2.50, over),
                    (2.70, on),
                    (2.85, on),
                ];
                shaft(keys, 5, [0.60, 0.80, 2.85, 3.50], [1.40, 2.15])
            }
            Reach::Down => {
                let keys = vec![
                    (0., on),
                    (1.05, on),
                    (1.30, over),
                    (1.60, before),
                    (2.35, breast),
                    (2.65, breast),
                    (3.15, bosom),
                ];
                shaft(keys, 1, [0.90, 1.05, 3.15, 3.70], [2.35, 1.60])
            }
        }
    }

    /// The hand where it takes or leaves the thing.
    pub fn meets(&self) -> Key {
        self.keys[self.meets]
    }

    /// His hand at this moment, how far it has gone there, and how far it
    /// keeps to that place.
    pub fn at(&self, at: f32) -> (Key, f32, f32) {
        let share = part(0., self.there, at) * (1. - part(self.has[1], self.ends, at));
        let [away, near] = self.near;
        (Key::between(&self.keys, at), share, part(away, near, at))
    }

    /// His hands go to where this key has them.
    pub fn reaches(&self, key: Key, share: f32, walk: &Walk, frame: &mut Frame) -> f32 {
        reaches(key, (self.grip, self.leans), share, walk, frame)
    }

    /// How far the thing is out of sight in his cote.
    pub fn hides(&self, at: f32) -> f32 {
        const SLIPS: f32 = 0.35;
        let [from, to] = self.has;
        if !self.stowed {
            0.
        } else if self.meets > 1 {
            1. - part(from, from + SLIPS, at)
        } else {
            part(to - SLIPS, to, at)
        }
    }
}

/// His right hand goes to this place, and the left one leans on his knee as
/// far as he stoops. Returns how far the right one is from it. He may lean so
/// far where his arm is too short.
pub(super) fn reaches(
    key: Key,
    (grip, leans): (Grip, f32),
    share: f32,
    walk: &Walk,
    frame: &mut Frame,
) -> f32 {
    let at = placed(frame, key.held().thing);
    let right = Hand {
        at: at.w_axis.xyz(),
        along: at.z_axis.xyz(),
        palm: at.y_axis.xyz(),
        elbow: key.elbow.into(),
        grip,
        share,
    };
    // He goes down farther where his arm is too short, but not for what is as
    // high as his breast.
    let deep = key.trunk[1];
    let most = if deep > STOOPS { DEEPEST } else { deep };
    let trunk = key.trunk(most.max(leans));
    // Only the right one says how far. The left one goes along with it, or he
    // would lean over a table until it is on his knee.
    let [missed, _] = walk.work(frame, trunk, [Some(right), None]);
    let [knee, up] = walk.knee(frame, 1);
    let left = Hand {
        at: knee,
        along: frame.facing.unwrap_or(Quat::IDENTITY) * Vec3::NEG_X,
        palm: -up,
        elbow: Vec3::new(-0.75, 0.25, -0.60),
        grip: Grip::Open,
        share: share * part(LEANS[0], LEANS[1], key.trunk[1]),
    };
    walk.work(frame, Trunk::default(), [None, Some(left)]);
    missed
}
