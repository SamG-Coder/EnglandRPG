//! What he does who whips and beheads: where his hands are, how he turns and
//! stoops, and where the thing in them is. All of it is as he sees it himself,
//! who looks towards -Y and has his left at +X. The feet stay where they are.
use crate::people::{
    Frame, Walk,
    stroke::{Held, Key, hold, placed},
    work::part,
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
    let share = part(0.6, LANDS - 0.04, at) * (1. - part(1.3, 1.9, at));
    let key = Key::between(keys, at).moved(share * Vec3::new(aside.x, 0., aside.y));
    let whip = key.held();
    let missed = hold(walk, frame, key.trunk(0.4), [Some(whip), None]);
    (placed(frame, whip.thing), missed)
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
    // Where the edge would come down by itself, and where it has to.
    let end = Key::between(keys, FALLS).held().thing.point(EDGE);
    let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
    let off = home * (neck - frame.root) - end;
    let key = Key::between(keys, at).moved(part(0., 0.8, at) * off);
    let axe = key.held();
    let hands = [(axe.at, round[0]), (BUTT, round[1])];
    let hands = hands.map(|(at, round)| Some(Held { at, round, ..axe }));
    let missed = hold(walk, frame, key.trunk(1.35), hands);
    (placed(frame, axe.thing), missed)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::people::{
        stroke::search::{TALL, bends},
        tests::level,
    };

    /// The bottom of the hollow in the block above the ground.
    const LOW: f32 = super::super::HOLLOW;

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
