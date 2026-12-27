//! How people walk and run. The keys are general values from the study of gait
//! (docs/engineering/gait.md), fitted to legs of his length. A beat is the time
//! from one footfall to the next, so that a stride has two of them.
use super::ramp;
use crate::people::Curve;

// The shoe in the air, over the time that it is there. First how much of its
// way beside the body it has gone. At a run it passes the place where it will
// land and comes back to it.
const WAY: [Curve<12>; 2] = [
    Curve([
        [0., 0.],
        [0.05, 0.019],
        [0.1, 0.06],
        [0.15, 0.101],
        [0.22, 0.15],
        [0.32, 0.228],
        [0.43, 0.335],
        [0.55, 0.562],
        [0.67, 0.844],
        [0.78, 0.967],
        [0.89, 1.046],
        [1., 1.],
    ]),
    Curve([
        [0., 0.],
        [0.05, 0.009],
        [0.1, 0.022],
        [0.15, 0.028],
        [0.22, 0.03],
        [0.32, 0.067],
        [0.43, 0.176],
        [0.55, 0.411],
        [0.67, 0.764],
        [0.78, 1.067],
        [0.89, 1.077],
        [1., 1.],
    ]),
];

/// How high the ball of the foot is, as a share of its most.
const LIFT: [Curve<12>; 2] = [
    Curve([
        [0., 0.],
        [0.05, 0.206],
        [0.1, 0.479],
        [0.15, 0.705],
        [0.22, 0.879],
        [0.32, 0.844],
        [0.43, 0.682],
        [0.55, 0.276],
        [0.67, 0.294],
        [0.78, 0.25],
        [0.89, 0.25],
        [1., 0.],
    ]),
    Curve([
        [0., 0.],
        [0.05, 0.113],
        [0.1, 0.32],
        [0.15, 0.528],
        [0.22, 0.768],
        [0.32, 0.924],
        [0.43, 0.807],
        [0.55, 0.42],
        [0.67, 0.24],
        [0.78, 0.411],
        [0.89, 0.12],
        [1., 0.],
    ]),
];

/// How far the sole is turned, from one as he pushes off to none as he lands.
/// The heel goes on rising behind him, and the toes are up before he lands.
const ROLL: [Curve<12>; 2] = [
    Curve([
        [0., 1.],
        [0.05, 1.062],
        [0.1, 1.044],
        [0.15, 1.008],
        [0.22, 0.959],
        [0.32, 0.866],
        [0.43, 0.695],
        [0.55, 0.405],
        [0.67, 0.204],
        [0.78, 0.079],
        [0.89, -0.027],
        [1., 0.],
    ]),
    Curve([
        [0., 1.],
        [0.05, 1.189],
        [0.1, 1.252],
        [0.15, 1.317],
        [0.22, 1.409],
        [0.32, 1.482],
        [0.43, 1.394],
        [0.55, 1.09],
        [0.67, 0.556],
        [0.78, 0.188],
        [0.89, -0.041],
        [1., 0.],
    ]),
];

/// How far the heel has come up over the time in which he pushes off.
const PUSH: [Curve<7>; 2] = [
    Curve([
        [0., 0.],
        [0.2, 0.032],
        [0.4, 0.11],
        [0.6, 0.278],
        [0.8, 0.571],
        [0.9, 0.744],
        [1., 1.],
    ]),
    Curve([
        [0., 0.],
        [0.2, 0.057],
        [0.4, 0.092],
        [0.6, 0.303],
        [0.8, 0.594],
        [0.9, 0.765],
        [1., 1.],
    ]),
];

/// Height of the hips over one beat of a run, in metres against standing. They
/// sink on the leg that catches him and fly on from the one that throws him.
const FLIGHT: Curve<13> = Curve([
    [-0.2, -0.015],
    [-0.1, -0.023],
    [0., -0.04],
    [0.12, -0.063],
    [0.24, -0.076],
    [0.36, -0.076],
    [0.48, -0.061],
    [0.6, -0.035],
    [0.7, -0.02],
    [0.8, -0.015],
    [0.9, -0.023],
    [1., -0.04],
    [1.12, -0.063],
]);

fn between<const N: usize>(pair: &[Curve<N>; 2], t: f32, run: f32) -> f32 {
    let walk = pair[0].at(t);
    walk + (pair[1].at(t) - walk) * run
}

pub(super) fn way(t: f32, run: f32) -> f32 {
    between(&WAY, t, run)
}

pub(super) fn lift(t: f32, run: f32) -> f32 {
    between(&LIFT, t, run)
}

pub(super) fn roll(t: f32, run: f32) -> f32 {
    between(&ROLL, t, run)
}

/// The shoe leaves the ground at rest while the body goes on. So much of the
/// body's way it is behind, over its time in the air.
pub(super) fn drift(t: f32, run: f32) -> f32 {
    let over = 0.25 + 0.25 * run;
    -t * (1. - t / over).max(0.).powi(2)
}

/// Height of the hips against standing, for steps of this length. Walking he
/// is lowest on both legs and highest over one. Climbing he is highest late,
/// when the leg below him is straight.
pub(super) fn bob(beat: f32, step: f32, run: f32, climb: f32) -> f32 {
    let walk = bank(climb, 0.5, 0.);
    let beat = beat - walk - (bank(climb, 0.36, -0.5) - walk) * run;
    let beat = beat.rem_euclid(1.);
    let low = 0.5 + 0.5 * (std::f32::consts::TAU * (beat - 0.013)).cos();
    let walk = -(0.018 + 0.050 * low) * step * step;
    walk + (FLIGHT.at(beat) - walk) * run
}

/// How far he has turned the sole up on the ball of the foot, and then on the
/// very tip of the toe, before it leaves the ground. In radians.
pub(super) fn push(phase: f32, support: f32, run: f32) -> [f32; 2] {
    let start = 0.634 - 0.4925 * run;
    let x = ((phase - start) / (support - start).max(0.1)).clamp(0., 1.);
    let tip = (0.384 - 0.03 * run) * ramp(0.70, 1., x);
    [(1.22 - 0.256 * run) * between(&PUSH, x, run) - tip, tip]
}

/// How much of the landing is left so many beats after the heel came down.
pub(super) fn settle(beats: f32) -> f32 {
    let x = (beats / 0.2).clamp(0., 1.);
    (1. - x).powi(2) * (1. + x)
}

/// Something that a bank changes: by `up` for each metre that he climbs on a
/// metre of his way, or by `down` for each that he comes down.
pub(super) fn bank(climb: f32, up: f32, down: f32) -> f32 {
    up * climb.max(0.) + down * (-climb).max(0.)
}

/// What a stride is made of at one speed.
#[derive(Clone, Copy, Debug)]
pub(super) struct Stride {
    /// Footfalls a second.
    pub rate: f32,
    /// Beats that a foot stays on the ground. Below one he flies.
    pub support: f32,
    /// Where he puts his foot down, as a share of a step before the hips.
    pub lead: f32,
}

impl Stride {
    /// He goes `straight` ahead, or with nought to a side or backwards.
    pub fn at(speed: f32, bank: f32, straight: f32, run: f32) -> Self {
        let mix = |walk: f32, fast: f32| walk + (fast - walk) * run;
        // Only whoever faces the bank can push himself off with his toes.
        // Any other way he climbs it with quick short steps.
        let climb = bank * straight;
        let quick = (bank - climb).abs();
        let at = self::bank;
        let rate = mix((0.2 + 2.44 * speed).sqrt(), 2.4 + 0.125 * speed);
        let walk = (0.615 + 0.06 * (1.3 - speed)).clamp(0.57, 0.67);
        let fast = (0.302 + 0.05 * (4. - speed) + at(climb, 0., -0.13)).clamp(0.27, 0.46);
        Self {
            // On a bank the steps are shorter, more so on the way down.
            rate: rate * (1. + mix(at(climb, 0.22, 0.6), at(climb, 0.19, 0.22)) + quick),
            support: 2. * mix(walk, fast),
            // Uphill he steps farther ahead of himself, so that the boot
            // behind him is not left too far below. Downhill he catches
            // himself nearer to his weight.
            lead: 0.46 - 0.02 * ramp(1.2, 1.9, speed) - 0.25 * run
                + mix(at(climb, 0.76, -0.8), at(climb, 0.21, -0.47)),
        }
    }
}

/// The most that the ball of the foot is lifted, in metres.
pub(super) fn clearance(speed: f32, amount: f32, run: f32) -> f32 {
    let walk = 0.066 * (0.55 + 0.45 * amount);
    walk + (0.21 * (0.35 + 0.1625 * speed).min(1.15) - walk) * run
}
