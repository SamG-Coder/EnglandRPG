//! When his hooves land and lift in each gait, and what the rest of him does
//! meanwhile. The numbers hold for a pony of 1.28 m, and
//! docs/engineering/people/horse.md says where they come from. A stride begins
//! as his left hind hoof lands, and everything is a share of it.
use crate::people::Curve;
use std::f32::consts::{PI, TAU};

/// The right fore hoof, the left fore one, the right hind one, the left hind one.
pub(super) const HOOVES: [(bool, bool); 4] =
    [(false, false), (true, false), (false, true), (true, true)];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Gait {
    Walk,
    Trot,
    Canter,
}

pub(super) const GAITS: [Gait; 3] = [Gait::Walk, Gait::Trot, Gait::Canter];

/// How long a stride takes, in seconds, and which share of it a fore and a hind
/// hoof stay on the ground.
#[derive(Clone, Copy, Debug)]
pub(super) struct Beat {
    pub time: f32,
    pub holds: [f32; 2],
}

impl Gait {
    /// What he does next at this speed. He does not change to and fro.
    pub(super) fn after(self, speed: f32) -> Self {
        match self {
            Self::Walk if speed > 2.0 => Self::Trot,
            Self::Trot if speed < 1.7 => Self::Walk,
            Self::Trot if speed > 4.1 => Self::Canter,
            Self::Canter if speed < 3.5 => Self::Trot,
            same => same,
        }
    }

    pub(super) fn beat(self, speed: f32) -> Beat {
        let v = speed;
        let (time, holds) = match self {
            Self::Walk => (
                0.98 * (v.max(0.4) / 1.37).powf(-0.45),
                (0.62 + 0.07 * (1.37 - v)).clamp(0.56, 0.72),
            ),
            Self::Trot => (
                0.60 * (v.max(1.) / 2.9).powf(-0.28),
                (0.40 - 0.05 * (v - 2.9)).clamp(0.30, 0.47),
            ),
            Self::Canter => (
                0.46 * (v.max(2.) / 5.).powf(-0.2),
                (0.355 - 0.03 * (v - 5.)).clamp(0.27, 0.42),
            ),
        };
        Beat {
            time,
            holds: [holds, holds + if self == Self::Canter { 0.03 } else { 0. }],
        }
    }

    /// When each hoof lands. At a canter one side leads, the left one or the
    /// right one.
    pub(super) fn lands(self, left: bool) -> [f32; 4] {
        match self {
            Self::Walk => [0.73, 0.23, 0.50, 0.],
            Self::Trot => [0.01, 0.51, 0.50, 0.],
            Self::Canter if left => [0.26, 0.47, 0., 0.23],
            Self::Canter => [0.47, 0.26, 0.23, 0.],
        }
    }

    /// What his body does as this share of the stride has gone.
    pub(super) fn sway(self, phase: f32, holds: [f32; 2], left: bool) -> Sway {
        let wave = |times: f32, top: f32| (TAU * times * (phase - top)).cos();
        // The middle of the time in which a hoof carries him.
        let lands = self.lands(left);
        let middle = |i: usize| lands[i] + 0.5 * holds[i / 2];
        match self {
            // He goes over each leg as if it were a stilt.
            Self::Walk => Sway {
                high: [0.013 * wave(2., middle(1)), 0.015 * wave(2., middle(3))],
                sink: 0.017,
                side: 0.010 * wave(1., middle(1)),
                croup: [
                    1.2 * wave(2., 0.05),
                    2.6 * wave(1., middle(2)),
                    -3.2 * wave(1., 0.),
                ],
                neck: 3.2 * wave(2., middle(1) + 0.02),
                head: -1.6 * wave(2., middle(1)),
                tail: [2., 5. * wave(1., 0.30)],
            },
            // He falls into each pair of legs and springs off again.
            Self::Trot => {
                let down = -wave(2., middle(3));
                Sway {
                    high: [0.021 * down, 0.019 * down],
                    sink: 0.018,
                    side: 0.,
                    croup: [0.8 * down, 1.4 * wave(1., middle(2)), -2. * wave(1., 0.)],
                    neck: -7. - 1.2 * down,
                    head: 4. + 0.8 * down,
                    tail: [14. + 3. * down, 2.5 * wave(1., 0.3)],
                }
            }
            // He rocks from the hind legs over the pair to the leading one.
            Self::Canter => {
                let lead = if left { 1. } else { -1. };
                let (rise, rock) = (0.030 * wave(1., 0.92), 0.028 * wave(1., 0.));
                Sway {
                    high: [rise + rock, rise - rock],
                    sink: 0.022,
                    side: 0.,
                    croup: [-5. * wave(1., 0.97), 1.5 * lead * wave(1., 0.4), -3. * lead],
                    neck: -5. + 6. * wave(1., 0.62),
                    head: 3. - 3. * wave(1., 0.62),
                    tail: [20. + 6. * wave(1., 0.3), 0.],
                }
            }
        }
    }
}

/// What his body does beside his legs, in metres and degrees.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Sway {
    /// How far he is up over his fore and over his hind legs, and how much
    /// lower he goes all the time than he stands.
    pub high: [f32; 2],
    pub sink: f32,
    /// How far he is over to his left.
    pub side: f32,
    /// How far his croup is tipped up behind, down on his left and turned to his
    /// left.
    pub croup: [f32; 3],
    /// How far down he has his neck, and his head on it.
    pub neck: f32,
    pub head: f32,
    /// How far up the tail is, and how far out to the left.
    pub tail: [f32; 2],
}

impl Sway {
    /// The same with a share of another one on top.
    pub(super) fn with(self, other: Self, share: f32) -> Self {
        let add = |a: f32, b: f32| a + share * b;
        Self {
            high: std::array::from_fn(|i| add(self.high[i], other.high[i])),
            sink: add(self.sink, other.sink),
            side: add(self.side, other.side),
            croup: std::array::from_fn(|i| add(self.croup[i], other.croup[i])),
            neck: add(self.neck, other.neck),
            head: add(self.head, other.head),
            tail: std::array::from_fn(|i| add(self.tail[i], other.tail[i])),
        }
    }
}

// The way of a hoof through the air, over the time that it is there. The fore
// hoof comes first, the hind one second.

/// How high its toe is, as a share of its most.
const LIFT: [Curve<9>; 2] = [
    Curve([
        [0., 0.],
        [0.08, 0.12],
        [0.2, 0.60],
        [0.33, 1.],
        [0.47, 0.78],
        [0.6, 0.46],
        [0.74, 0.34],
        [0.89, 0.22],
        [1., 0.],
    ]),
    Curve([
        [0., 0.],
        [0.08, 0.14],
        [0.2, 0.66],
        [0.32, 1.],
        [0.46, 0.84],
        [0.62, 0.52],
        [0.78, 0.32],
        [0.92, 0.14],
        [1., 0.],
    ]),
];

/// How far its heel is up behind the toe, as a share of the most. He puts it
/// down with the heel a little first.
const TIP: [Curve<9>; 2] = [
    Curve([
        [0., 0.45],
        [0.1, 0.76],
        [0.23, 0.98],
        [0.36, 1.],
        [0.5, 0.74],
        [0.66, 0.27],
        [0.8, -0.02],
        [0.92, -0.09],
        [1., 0.],
    ]),
    Curve([
        [0., 0.47],
        [0.1, 0.80],
        [0.22, 1.],
        [0.34, 0.94],
        [0.5, 0.58],
        [0.66, 0.20],
        [0.8, -0.03],
        [0.92, -0.10],
        [1., 0.],
    ]),
];

/// How far the knee of a fore leg is bent, as a share of the most.
const KNEE: Curve<9> = Curve([
    [0., 0.08],
    [0.09, 0.32],
    [0.23, 0.82],
    [0.38, 1.],
    [0.52, 0.90],
    [0.66, 0.52],
    [0.79, 0.14],
    [0.9, 0.],
    [1., 0.],
]);

/// Metres that the toe rises, degrees that the hoof tips and the knee bends.
struct Most {
    lift: [f32; 2],
    tip: [f32; 2],
    knee: f32,
    /// Degrees that the pastern gives under the load.
    gives: f32,
    /// The last share of a stride on the ground, in which the heel comes up.
    heel: f32,
}

impl Gait {
    const fn most(self) -> Most {
        match self {
            Self::Walk => Most {
                lift: [0.052, 0.042],
                tip: [82., 74.],
                knee: 50.,
                gives: 7.,
                heel: 0.21,
            },
            Self::Trot => Most {
                lift: [0.125, 0.09],
                tip: [106., 92.],
                knee: 78.,
                gives: 15.,
                heel: 0.16,
            },
            Self::Canter => Most {
                lift: [0.17, 0.13],
                tip: [112., 98.],
                knee: 84.,
                gives: 19.,
                heel: 0.16,
            },
        }
    }

    /// A hoof in the air, or on the ground.
    pub(super) fn hoof(self, hind: bool, at: Way) -> Hoof {
        let (most, end) = (self.most(), hind as usize);
        match at {
            Way::Air(u) => Hoof {
                high: most.lift[end] * LIFT[end].at(u),
                tip: most.tip[end] * TIP[end].at(u),
                knee: most.knee * KNEE.at(u),
                pastern: 15. * (PI * u.powf(0.8)).sin().powi(2),
            },
            Way::Ground {
                done,
                left,
                drawn,
                heel,
            } => {
                let leaves = heel * (1. - left / most.heel).clamp(0., 1.).max(drawn);
                Hoof {
                    high: 0.,
                    tip: most.tip[end] * TIP[end].0[0][1] * leaves * leaves,
                    knee: most.knee * KNEE.0[0][1] * leaves.powi(3),
                    pastern: most.gives * (PI * done.clamp(0., 1.)).sin(),
                }
            }
        }
    }
}

/// How far a hoof is on its way.
#[derive(Clone, Copy, Debug)]
pub(super) enum Way {
    /// The share of its time in the air.
    Air(f32),
    /// The share of its time on the ground, the share of a stride that is left
    /// of it, how far the leg is drawn out behind him, and how far the heel may
    /// come up for these two.
    Ground {
        done: f32,
        left: f32,
        drawn: f32,
        heel: f32,
    },
}

/// Metres of its toe over the ground, and degrees of the hoof, the knee above it
/// and the pastern in it.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Hoof {
    pub high: f32,
    pub tip: f32,
    pub knee: f32,
    pub pastern: f32,
}

impl Hoof {
    pub(super) fn with(self, other: Self, share: f32) -> Self {
        let add = |a: f32, b: f32| a + share * b;
        Self {
            high: add(self.high, other.high),
            tip: add(self.tip, other.tip),
            knee: add(self.knee, other.knee),
            pastern: add(self.pastern, other.pastern),
        }
    }
}
