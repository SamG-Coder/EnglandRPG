//! What he does who whips and beheads: where his hands are, how he turns and
//! stoops, and where the thing in them is. All of it is as he sees it himself,
//! who looks towards -Y and has his left at +X. The feet stay where they are.
use crate::people::{
    Frame, Rigid, Walk,
    work::{Grip, Hand, Trunk, facing, part},
};
use glam::{Mat4, Quat, Vec2, Vec3};

/// Seconds from one stroke of the whip to the next, and until its cords are on
/// him.
pub(super) const PERIOD: f32 = 2.4;
pub(super) const LANDS: f32 = 1.12;
/// Seconds from the moment when he begins with the axe until it has come down.
pub(super) const FALLS: f32 = 3.45;
/// So far from the middle of his back he stands to whip him, and so far from
/// his neck to behead him, in metres.
pub(super) const WHIPS: f32 = 1.56;
pub(super) const CUTS: f32 = 0.93;
/// So far round he stands to whip him, from right behind him to his right, in
/// radians. The cords come across his back from there, and miss his arm.
pub(super) const ROUND_HIM: f32 = 1.187;
/// The middle of the edge as the axe sees it, whose origin is the free end of
/// the haft, and where on it his left hand is.
pub(super) const EDGE: Vec3 = Vec3::new(0.168, 0., 0.795);
const BUTT: f32 = 0.075;
/// How far each hand is turned round the haft, in radians. With nothing the
/// edge is in line with its knuckles.
const ROUND: [f32; 2] = [0.233, -0.270];

/// One moment of a movement: the middle of the right hand, the way from there
/// along the thing and the one out of the palm, where the elbow wants to be,
/// how far he turns to his left and how far he stoops, and how far along the
/// haft the right hand is.
#[derive(Clone, Copy, Debug)]
struct Key {
    at: f32,
    hand: [f32; 3],
    along: [f32; 3],
    palm: [f32; 3],
    elbow: [f32; 3],
    trunk: [f32; 2],
    grip: f32,
}

const NUMBERS: usize = 15;

/// From his right shoulder down to his left hip, and back. The last moment is
/// the first one again.
const WHIP: [Key; 8] = [
    Key {
        at: 0.00,
        hand: [-0.288, -0.326, 0.998],
        along: [0.269, -0.941, -0.206],
        palm: [0.870, 0.461, 0.173],
        elbow: [-0.803, 0.455, 0.385],
        trunk: [0.011, 0.046],
        grip: 0.00,
    },
    Key {
        at: 0.52,
        hand: [-0.419, -0.122, 1.465],
        along: [-0.184, 0.113, 0.976],
        palm: [0.935, 0.349, 0.064],
        elbow: [-0.648, -0.109, -0.754],
        trunk: [-0.282, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.84,
        hand: [-0.361, 0.007, 1.752],
        along: [-0.184, 0.750, 0.635],
        palm: [0.899, -0.204, -0.388],
        elbow: [-0.763, -0.622, -0.176],
        trunk: [-0.431, 0.000],
        grip: 0.00,
    },
    Key {
        at: 0.98,
        hand: [-0.296, -0.319, 1.736],
        along: [-0.053, 0.047, 0.997],
        palm: [0.874, 0.462, -0.147],
        elbow: [-0.790, -0.597, -0.141],
        trunk: [-0.176, 0.039],
        grip: 0.00,
    },
    Key {
        at: 1.10,
        hand: [-0.116, -0.630, 1.379],
        along: [0.148, -0.723, 0.675],
        palm: [0.830, 0.513, 0.221],
        elbow: [-0.891, -0.010, -0.454],
        trunk: [0.108, 0.148],
        grip: 0.00,
    },
    Key {
        at: 1.26,
        hand: [0.123, -0.531, 1.002],
        along: [0.536, -0.839, 0.095],
        palm: [0.625, 0.611, 0.486],
        elbow: [-0.899, 0.296, -0.322],
        trunk: [0.368, 0.237],
        grip: 0.00,
    },
    Key {
        at: 1.66,
        hand: [-0.030, -0.409, 0.938],
        along: [0.419, -0.905, -0.070],
        palm: [0.831, -0.012, 0.557],
        elbow: [-0.752, -0.250, -0.610],
        trunk: [0.209, 0.160],
        grip: 0.00,
    },
    Key {
        at: 2.40,
        hand: [-0.288, -0.326, 0.998],
        along: [0.269, -0.941, -0.206],
        palm: [0.870, 0.461, 0.173],
        elbow: [-0.803, 0.455, 0.385],
        trunk: [0.011, 0.046],
        grip: 0.00,
    },
];

/// He holds the axe before him, lays its edge on the neck, lifts it over his
/// head and strikes. The hand is given at the place on the haft where it is.
const AXE: [Key; 9] = [
    Key {
        at: 0.00,
        hand: [-0.256, -0.357, 1.192],
        along: [-0.815, -0.247, 0.524],
        palm: [0.877, -0.142, 0.459],
        elbow: [-0.065, 0.025, -0.998],
        trunk: [0.005, 0.039],
        grip: 0.50,
    },
    Key {
        at: 0.90,
        hand: [-0.059, -0.478, 0.676],
        along: [0.007, -0.972, -0.237],
        palm: [0.912, -0.381, -0.151],
        elbow: [0.035, -0.315, -0.949],
        trunk: [0.084, 0.637],
        grip: 0.40,
    },
    Key {
        at: 1.45,
        hand: [-0.059, -0.478, 0.676],
        along: [0.007, -0.972, -0.237],
        palm: [0.912, -0.381, -0.151],
        elbow: [0.035, -0.315, -0.949],
        trunk: [0.084, 0.637],
        grip: 0.40,
    },
    Key {
        at: 2.30,
        hand: [-0.123, -0.548, 1.442],
        along: [-0.391, -0.542, 0.744],
        palm: [0.962, -0.033, 0.272],
        elbow: [-0.081, -0.125, -0.989],
        trunk: [-0.044, 0.107],
        grip: 0.40,
    },
    Key {
        at: 2.90,
        hand: [-0.087, -0.249, 1.862],
        along: [-0.064, 0.599, 0.798],
        palm: [0.896, 0.295, 0.333],
        elbow: [-0.132, -0.426, -0.895],
        trunk: [-0.060, 0.000],
        grip: 0.30,
    },
    Key {
        at: 3.17,
        hand: [-0.087, -0.245, 1.855],
        along: [-0.001, 0.640, 0.768],
        palm: [0.987, 0.099, 0.123],
        elbow: [-0.214, -0.310, -0.926],
        trunk: [-0.078, 0.000],
        grip: 0.28,
    },
    Key {
        at: 3.36,
        hand: [-0.059, -0.598, 1.314],
        along: [-0.003, -0.599, 0.801],
        palm: [0.998, -0.035, 0.046],
        elbow: [-0.328, 0.140, -0.934],
        trunk: [-0.044, 0.334],
        grip: 0.24,
    },
    Key {
        at: 3.45,
        hand: [-0.075, -0.405, 0.725],
        along: [-0.008, -0.982, -0.191],
        palm: [0.999, -0.037, -0.011],
        elbow: [-0.513, 0.536, -0.671],
        trunk: [-0.037, 0.612],
        grip: 0.23,
    },
    Key {
        at: 4.10,
        hand: [-0.075, -0.405, 0.725],
        along: [-0.008, -0.982, -0.191],
        palm: [0.999, -0.037, -0.011],
        elbow: [-0.513, 0.536, -0.671],
        trunk: [-0.037, 0.612],
        grip: 0.23,
    },
];

impl Key {
    fn all(&self) -> [f32; NUMBERS] {
        let mut all = [0.; NUMBERS];
        let ways = [self.hand, self.along, self.palm, self.elbow];
        all[..12].copy_from_slice(ways.as_flattened());
        all[12..14].copy_from_slice(&self.trunk);
        all[14] = self.grip;
        all
    }
}

/// The movement at this moment, without a jerk from one key to the next. It
/// comes to rest where two neighbours are alike, and at both ends.
fn moment(keys: &[Key], at: f32) -> [f32; NUMBERS] {
    let at = at.clamp(keys[0].at, keys[keys.len() - 1].at);
    let k = (keys.partition_point(|key| key.at <= at)).clamp(1, keys.len() - 1);
    let rate = |k: usize| -> [f32; NUMBERS] {
        if k == 0 || k + 1 == keys.len() {
            return [0.; NUMBERS];
        }
        let [a, b, c] = [&keys[k - 1], &keys[k], &keys[k + 1]];
        let ([p, q, r], [s, t]) = ([a, b, c].map(Key::all), [b.at - a.at, c.at - b.at]);
        std::array::from_fn(|i| {
            let (before, after) = ((q[i] - p[i]) / s, (r[i] - q[i]) / t);
            if before * after <= 0. {
                0.
            } else {
                // It never goes past a key.
                let mean = (before * t + after * s) / (s + t);
                let most = 3. * before.abs().min(after.abs());
                mean.clamp(-most, most)
            }
        })
    };
    let (a, b) = (&keys[k - 1], &keys[k]);
    let (from, to, out, into) = (a.all(), b.all(), rate(k - 1), rate(k));
    let long = b.at - a.at;
    let t = (at - a.at) / long;
    let (t2, t3) = (t * t, t * t * t);
    std::array::from_fn(|i| {
        from[i] * (2. * t3 - 3. * t2 + 1.)
            + long * out[i] * (t3 - 2. * t2 + t)
            + to[i] * (3. * t2 - 2. * t3)
            + long * into[i] * (t3 - t2)
    })
}

/// One moment of it: the thing as he sees it, where on it his hands are, and
/// how far they are turned round it.
struct Act {
    thing: Rigid,
    hands: [Option<f32>; 2],
    round: [f32; 2],
    elbow: Vec3,
    trunk: Trunk,
}

impl Act {
    fn of(it: [f32; NUMBERS], most: f32) -> Self {
        let [a, b, c, d, e, f, g, h, i, j, k, l, turn, deep, grip] = it;
        let along = Vec3::new(d, e, f).normalize();
        Self {
            thing: Rigid {
                rotation: facing(along, Vec3::new(g, h, i)),
                offset: Vec3::new(a, b, c) - along * grip,
            },
            hands: [Some(grip), None],
            round: [0.; 2],
            elbow: Vec3::new(j, k, l),
            trunk: Trunk {
                deep: deep.max(0.),
                most,
                turn,
                shift: Vec2::ZERO,
            },
        }
    }

    /// His hands go to where the thing is. Returns its place in the world, and
    /// how far they miss it.
    fn pose(&self, walk: &Walk, frame: &mut Frame) -> (Mat4, [f32; 2]) {
        let world = Rigid {
            rotation: frame.facing.unwrap_or(Quat::IDENTITY),
            offset: frame.root,
        };
        let thing = world.then(self.thing);
        let [along, palm] = [Vec3::Z, Vec3::Y].map(|v| thing.rotation * v);
        let hand = |i: usize, at: f32| Hand {
            at: thing.point(Vec3::Z * at),
            along,
            // The left one holds it from the other side.
            palm: Quat::from_axis_angle(along, self.round[i]) * if i == 1 { -palm } else { palm },
            elbow: self.elbow,
            grip: Grip::Shaft,
            share: 1.,
        };
        let [right, left] = self.hands;
        let hands = [right.map(|at| hand(0, at)), left.map(|at| hand(1, at))];
        let missed = walk.work(frame, self.trunk, hands);
        (thing.matrix(), missed)
    }
}

/// So long after a stroke began. `aside` moves the place that he hits, to his
/// left and up, in metres.
pub(super) fn whips(walk: &Walk, frame: &mut Frame, at: f32, aside: Vec2) -> (Mat4, [f32; 2]) {
    whips_by(&WHIP, walk, frame, at, aside)
}

fn whips_by(
    keys: &[Key],
    walk: &Walk,
    frame: &mut Frame,
    at: f32,
    aside: Vec2,
) -> (Mat4, [f32; 2]) {
    let mut it = moment(keys, at);
    let share = part(0.6, LANDS - 0.04, at) * (1. - part(1.3, 1.9, at));
    (it[0], it[2]) = (it[0] + share * aside.x, it[2] + share * aside.y);
    Act::of(it, 0.4).pose(walk, frame)
}

/// So long after he has begun with the axe. The edge comes down on `neck`,
/// which is a place in the world.
pub(super) fn cuts(walk: &Walk, frame: &mut Frame, at: f32, neck: Vec3) -> (Mat4, [f32; 2]) {
    cuts_by((&AXE, ROUND), walk, frame, at, neck)
}

fn cuts_by(
    (keys, round): (&[Key], [f32; 2]),
    walk: &Walk,
    frame: &mut Frame,
    at: f32,
    neck: Vec3,
) -> (Mat4, [f32; 2]) {
    let mut it = moment(keys, at);
    // Where the edge would come down by itself, and where it has to.
    let end = Act::of(moment(keys, FALLS), 0.).thing.point(EDGE);
    let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
    let off = home * (neck - frame.root) - end;
    let share = part(0., 0.8, at);
    for (sum, more) in it.iter_mut().zip((share * off).to_array()) {
        *sum += more;
    }
    let mut act = Act::of(it, 1.35);
    act.hands[1] = Some(BUTT);
    act.round = round;
    act.pose(walk, frame)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{joint, tests::level};

    const TALL: [f32; 3] = [-0.0654, -0.0114, 0.0146];
    /// The bottom of the hollow in the block above the ground.
    const LOW: f32 = super::super::HOLLOW;

    /// How far a wrist is bent, how far the arm is rolled with it, and how far
    /// the elbow is bent, in degrees.
    fn bends(walk: &Walk, frame: &Frame, i: usize) -> [f32; 3] {
        let j = &frame.joints[joint::limb(i)..];
        let [shoulder, elbow, wrist] = walk.right_arm();
        let s = Vec3::new(if i == 1 { -1. } else { 1. }, 1., 1.);
        let bone = ((wrist - elbow) * s).normalize();
        let rest = j[joint::FOREARM].rotation.conjugate() * j[joint::HAND].rotation;
        let roll = 2. * rest.xyz().dot(bone).atan2(rest.w);
        let bend = rest * Quat::from_axis_angle(bone, -roll);
        let hold = |n: usize, a: Vec3, b: Vec3| j[n].rotation * ((b - a) * s).normalize();
        let along = [
            hold(joint::ARM, shoulder, elbow),
            hold(joint::FOREARM, elbow, wrist),
        ];
        let half = |angle: f32| (angle + 540.).rem_euclid(360.) - 180.;
        [
            2. * bend.w.abs().min(1.).acos().to_degrees(),
            half(roll.to_degrees()) / 0.28,
            along[0].angle_between(along[1]).to_degrees(),
        ]
    }

    #[test]
    fn he_can_do_it_with_arms_like_his() {
        for h in TALL {
            let walk = level(h);
            let mut worst = [[0f32; 4]; 2];
            for (n, seconds) in [PERIOD, 4.1].into_iter().enumerate() {
                for k in 0..=(seconds * 60.) as usize {
                    let at = k as f32 / 60.;
                    let mut frame = walk.sample(0.4);
                    let missed = if n == 0 {
                        whips(&walk, &mut frame, at, Vec2::ZERO).1
                    } else {
                        cuts(&walk, &mut frame, at, Vec3::new(0., -CUTS, LOW)).1
                    };
                    for (i, missed) in missed.into_iter().enumerate().take(n + 1) {
                        let [bend, roll, elbow] = bends(&walk, &frame, i);
                        let all = [missed, bend, roll.abs(), elbow];
                        worst[n] = std::array::from_fn(|m| worst[n][m].max(all[m]));
                    }
                }
            }
            println!("{h}: {worst:.3?}");
            for [missed, bend, roll, elbow] in worst {
                let easy = missed < 0.02 && bend < 32. && roll < 75. && elbow < 125.;
                assert!(easy, "{h}: {worst:.3?}");
            }
        }
    }

    #[test]
    fn the_edge_comes_down_on_the_neck_and_flat() {
        for h in TALL {
            let walk = level(h);
            let mut frame = walk.sample(0.4);
            (frame.root, frame.facing) = (Vec3::new(3., 4., 0.5), Some(Quat::from_rotation_z(2.)));
            let ahead = Quat::from_rotation_z(2.) * Vec3::NEG_Y;
            let neck = frame.root + CUTS * ahead + Vec3::Z * LOW;
            let (axe, _) = cuts(&walk, &mut frame, FALLS, neck);
            assert!(axe.transform_point3(EDGE).distance(neck) < 1e-3);
            let along = axe.transform_vector3(Vec3::Z);
            let edge = axe.transform_vector3(Vec3::X);
            assert!(along.z.abs() < 0.30 && edge.z < -0.95, "{along} {edge}");
            // It comes down fast, and is over his head before.
            let at = |t: f32| {
                let mut frame = frame.clone();
                cuts(&walk, &mut frame, t, neck).0.transform_point3(EDGE)
            };
            let speed = (at(FALLS - 0.01) - at(FALLS - 0.02)).length() / 0.01;
            assert!((6.0..22.).contains(&speed), "{speed} m/s");
            assert!(at(2.9).z - frame.root.z > 2.);
        }
    }

    #[test]
    fn a_stroke_ends_as_it_began_and_never_jumps() {
        let walk = level(TALL[1]);
        let at = |t: f32| {
            let mut frame = walk.sample(0.4);
            let whip = whips(&walk, &mut frame, t, Vec2::new(0.05, 0.08)).0;
            whip.transform_point3(Vec3::Z * 0.42)
        };
        assert!(at(0.).distance(at(PERIOD)) < 1e-4);
        let mut most = 0f32;
        for k in 1..=(PERIOD * 240.) as usize {
            let [a, b] = [k - 1, k].map(|k| at(k as f32 / 240.));
            most = most.max(a.distance(b) * 240.);
        }
        assert!((8.0..22.).contains(&most), "{most} m/s");
    }
}
