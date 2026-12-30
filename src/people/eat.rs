//! Eating and drinking with his right hand, for any fitted man. The pose is
//! made from the one that walking or sitting gave him. The food goes to his
//! lips, the hand follows the food, and the arm is solved to the hand. The
//! same moment of a bite always gives the same pose.
use super::{
    Frame, Rigid, Walk,
    digits::{self, ACROSS, PALM},
    mouth::Bite,
    skeleton::*,
};
use glam::{Mat3, Mat4, Quat, Vec3};
use std::f32::consts::{FRAC_PI_2, PI, TAU};

mod ale;
#[cfg(test)]
mod tests;
pub(crate) use ale::surface as ale;

/// What he eats or drinks. tools/blender/food.py makes it, in the hand as it
/// is held: bread and cheese lead away from the palm along Z, and the cup
/// stands along Z.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Food {
    Loaf,
    Cheese,
    Cup,
}

/// What his hand and his mouth do.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Eating {
    /// How far the hand has gone to his hip, up from there before his chest,
    /// and from there to his mouth. Each up to one.
    pub reach: f32,
    pub lift: f32,
    pub near: f32,
    /// How many bites or draughts he had had before this one, and how many
    /// seconds it has been at his lips.
    pub bite: usize,
    pub at: f32,
    /// How far he has pushed the food out of his hand for the last bites, and
    /// how far his fingers are closed round it. Up to one.
    pub out: f32,
    pub holds: f32,
    pub mouth: Bite,
}

/// Where the food is in the world, and the piece that is in his teeth.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Served {
    pub food: Mat4,
    pub piece: Mat4,
}

/// Where something lies in the hand, from the middle of the palm out of it, to
/// the finger tips and to the thumb, in metres. The fingers are in the terms
/// of `digits::all`. Fitted to the skin of three men, so that every finger
/// touches it and none sinks in.
struct Grip {
    seat: [f32; 3],
    digits: [[f32; 6]; 5],
}

/// Whole, and pushed out for the last bites.
const LOAF: [Grip; 2] = [
    Grip {
        seat: [-0.008, 0.003, -0.002],
        digits: [
            [-0.096, 0.730, 0.293, 0.009, 0., 0.],
            [-0.071, 0.934, 0.319, -0.001, 0., 0.],
            [0.029, 0.916, 0.224, -0.003, 0., 0.],
            [0.030, 0.883, 0.194, 0.018, 0., 0.],
            [-0.207, 1.050, 1.039, 0.053, 0.313, -0.048],
        ],
    },
    Grip {
        seat: [0.016, 0.001, -0.002],
        digits: [
            [0.435, 0.789, 0.336, -0.002, 0., 0.],
            [0.116, 1.223, 0.514, -0.002, 0., 0.],
            [-0.015, 1.281, 0.534, 0., 0., 0.],
            [0.055, 1.180, 0.450, 0.020, 0., 0.],
            [-0.066, 1.003, 0.811, 0.009, 0.223, 0.184],
        ],
    },
];
const CHEESE: [Grip; 2] = [
    Grip {
        seat: [-0.009, 0.005, -0.002],
        digits: [
            [-0.067, 0.716, 0.405, -0.001, 0., 0.],
            [0.011, 0.985, 0.362, 0., 0., 0.],
            [0.031, 1.060, 0.305, 0.001, 0., 0.],
            [-0.031, 0.940, 0.312, 0.022, 0., 0.],
            [0.501, 1.021, 1.040, -0.709, 0.154, 0.109],
        ],
    },
    Grip {
        seat: [0.015, 0.005, -0.002],
        digits: [
            [0.200, 0.837, 0.223, 0., 0., 0.],
            [-0.013, 1.031, 0.342, -0.003, 0., 0.],
            [0.070, 1.017, 0.299, 0.003, 0., 0.],
            [-0.060, 1.168, 0.309, 0.014, 0., 0.],
            [0.115, 0.965, 0.704, -0.254, 0.443, -0.321],
        ],
    },
];
const CUP: Grip = Grip {
    seat: [0.030, 0.004, 0.016],
    digits: [
        [0.681, -0.001, 0.057, 0.204, 0., 0.],
        [0.385, 0.076, 0.430, -0.007, 0., 0.],
        [0.287, 0.207, 0.280, 0., 0., 0.],
        [-0.019, 0.304, 0.235, 0.005, 0., 0.],
        [0.136, 0.088, 0.315, -0.308, 0.639, -0.049],
    ],
};
/// The cup leans in his palm by so much, in radians.
const SLANT: f32 = 0.175;

/// The bites as `food.py` prints them: where his lips close, in millimetres,
/// the way from the hand to there in degrees towards the thumb, and how far he
/// has pushed it out by then. The last row is what is left in his fingers.
const LOAF_BITES: [[f32; 5]; 18] = [
    [29., 4., 153., 42., 0.],
    [63., 4., 118., 46., 0.],
    [-13., 4., 157., 39., 0.],
    [24., 7., 119., 37., 0.],
    [64., 5., 85., 51., 0.],
    [-34., 5., 140., 34., 0.],
    [6., 8., 102., 33., 0.],
    [-51., 5., 121., 31., 0.],
    [51., 5., 62., 70., 0.],
    [27., 7., 58., 54., 0.],
    [-15., 8., 83., 39., 0.],
    [-62., 5., 96., 25., 0.],
    [-65., 4., 69., 23., 0.],
    [-11., 7., 51., 22., 0.07],
    [33., 4., 32., 53., 0.88],
    [-13., 5., 32., 39., 0.88],
    [-57., 0., 23., 17., 0.88],
    [0., 4., 20., 36., 1.],
];
const CHEESE_BITES: [[f32; 5]; 8] = [
    [52., 0., 66., 53., 0.],
    [15., 0., 62., 38., 0.],
    [35., 0., 34., 63., 0.88],
    [-37., 0., 65., 30., 0.88],
    [2., 0., 33., 33., 0.93],
    [-59., 0., 48., 21., 0.93],
    [-39., 0., 29., 17., 1.],
    [0., 0., 20., 36., 1.],
];
const DRAUGHTS: usize = 4;
/// Seconds that a bite and a draught take at his lips. By these times his teeth
/// have pressed the piece flat, he has torn the rest off, and it is in his
/// mouth. The ale runs from the first of the last two on and until the other.
pub(crate) const BITING: f32 = 0.44;
pub(crate) const DRINKING: f32 = 2.0;
const PRESS: [f32; 2] = [0., 0.17];
const TEAR: [f32; 2] = [0.15, 0.36];
const SWALLOW: [f32; 2] = [0.20, BITING];
const POUR: [f32; 2] = [0.12, 1.85];

/// Radians that his jaw opens for a bite, and for the rim of a cup.
const OPEN: f32 = 0.21;
const SIPS: f32 = 0.06;
/// It closes so far on the bread, and stays so far open over a full mouth.
const TEETH: f32 = 0.10;
const FULL: f32 = 0.06;
/// Seconds that he chews a bite, and seconds for once.
pub(crate) const CHEWING: f32 = 5.0;
const CHEW: f32 = 0.74;
/// Metres that the jaw goes to the side with each.
const GRINDS: f32 = 0.0026;

/// The middle of his palm at his hip and before his chest, from the middle of
/// the chest without his stature, and which way Z and Y of the food look there.
const BREAD_AT: [[Vec3; 3]; 2] = [
    [
        Vec3::new(-0.270, -0.280, 1.080),
        Vec3::new(1., 0.01, 0.07),
        Vec3::new(0.03, -0.96, -0.26),
    ],
    [
        Vec3::new(-0.146, -0.309, 1.282),
        Vec3::new(0.88, 0.44, -0.17),
        Vec3::new(0.47, -0.84, 0.26),
    ],
];
const CUP_AT: [[Vec3; 3]; 2] = [
    [
        Vec3::new(-0.241, -0.269, 1.214),
        Vec3::Z,
        Vec3::new(-0.11, 0.99, 0.),
    ],
    [
        Vec3::new(-0.159, -0.309, 1.250),
        Vec3::Z,
        Vec3::new(-0.49, 0.87, 0.),
    ],
];
/// Where his elbow would like to be, as seen from his shoulder: with the hand
/// at his hip, before his chest, and at his mouth with bread and with a cup.
/// It stays clear of his ribs, and his wrist is nearly straight.
const ELBOW: [Vec3; 4] = [
    Vec3::new(-0.35, 0.45, -1.),
    Vec3::new(-0.60, -0.10, -1.),
    Vec3::new(-0.23, -0.63, -0.74),
    Vec3::new(-0.50, -0.75, -0.40),
];
/// It sinks to here while the cup begins to lean, by so many radians. Held
/// higher it draws his shirt away from the skin behind the armpit.
const SINKS: Vec3 = Vec3::new(-0.40, -0.65, -0.65);
const LEANING: [f32; 2] = [0.28, 0.80];

/// How neck and head bend forward and to his left to meet a bite, in radians.
const NOD: [[f32; 2]; 2] = [[0.05, 0.06], [0.07, 0.09]];
/// They go back by these shares of the whole while he drinks. It is so many
/// degrees when the cup leans by so many.
const BACK: [f32; 2] = [0.42, 0.58];
const LEANS: [[f32; 2]; 5] = [[0., 0.], [10., 2.], [35., 9.], [60., 17.], [90., 26.]];
/// How a bite lies between his lips: how far its thumb side rises and how far
/// it comes from his left, in radians, and how much nearer his lips are to the
/// upper crust than to the lower, in metres.
const ROLLS: f32 = 0.45;
const COMES: f32 = 0.05;
const UPPER: f32 = 0.004;
/// The place on the rim that he drinks from, in radians from the palm round to
/// the finger tips, its radius and its height, how far the cup comes from his
/// left, and where his lips have it.
const SIP: f32 = 0.60;
const RIM: [f32; 2] = [0.0450, 0.0565];
const TURNED: f32 = 0.25;
const TO_LIPS: Vec3 = Vec3::new(0., -0.004, -0.003);
/// Before he drinks the ale stays this far from the rim, in radians.
const SPARE: f32 = 0.05;

/// The rest is this far from his teeth when he has torn it off, in metres, and
/// the piece goes this far into his mouth. He presses it to this share of its
/// height before, and nothing larger than the last three goes in.
const TORN: f32 = 0.014;
const INTO: f32 = 0.022;
const PRESSED: f32 = 0.55;
const FOLDED: Vec3 = Vec3::new(0.5, 0.35, 0.4);

/// From nothing at `a` to all of it at `b`, without a jerk at either end.
pub(crate) fn part(a: f32, b: f32, t: f32) -> f32 {
    let t = ((t - a) / (b - a)).clamp(0., 1.);
    t * t * t * (10. - 15. * t + 6. * t * t)
}

/// The rotation that turns Z to the first way and Y as near as it can to the
/// second.
pub(crate) fn facing(z: Vec3, y: Vec3) -> Quat {
    let z = z.normalize();
    let y = y.reject_from_normalized(z).normalize();
    Quat::from_mat3(&Mat3::from_cols(y.cross(z), y, z))
}

impl Food {
    pub(crate) fn of(kind: &str) -> Option<Self> {
        match kind {
            "loaf" | "white-loaf" => Some(Self::Loaf),
            "cheese" | "bacon" | "salt-beef" => Some(Self::Cheese),
            "ale-cup" => Some(Self::Cup),
            _ => None,
        }
    }

    /// The name of the thing and of its model.
    pub(crate) fn model(self) -> &'static str {
        match self {
            Self::Loaf => "loaf",
            Self::Cheese => "cheese",
            Self::Cup => "ale-cup",
        }
    }

    /// He has had all of it after so many bites or draughts.
    pub(crate) fn bites(self) -> usize {
        match self {
            Self::Loaf => LOAF_BITES.len(),
            Self::Cheese => CHEESE_BITES.len(),
            Self::Cup => DRAUGHTS,
        }
    }

    /// How far he has pushed it out of his hand for this bite.
    pub(crate) fn pushed(self, bite: usize) -> f32 {
        self.bite(bite)[4]
    }

    fn bite(self, i: usize) -> [f32; 5] {
        match self {
            Self::Loaf => LOAF_BITES[i.min(LOAF_BITES.len() - 1)],
            Self::Cheese => CHEESE_BITES[i.min(CHEESE_BITES.len() - 1)],
            Self::Cup => [0.; 5],
        }
    }

    /// Where it is in the hand of a man of this stature, and his fingers.
    fn held(self, h: f32, out: f32) -> (Rigid, [[f32; 6]; 5]) {
        let [a, b] = match self {
            Self::Loaf => &LOAF,
            Self::Cheese => &CHEESE,
            Self::Cup => &[CUP, CUP],
        };
        let mix = |a: f32, b: f32| a + (b - a) * out;
        let [far, on, up] = std::array::from_fn(|k| mix(a.seat[k], b.seat[k]));
        let digits =
            std::array::from_fn(|d| std::array::from_fn(|k| mix(a.digits[d][k], b.digits[d][k])));
        let [palm, across] = [PALM, ACROSS].map(Vec3::normalize);
        let along = palm.cross(across);
        let rotation = match self {
            Self::Cup => {
                let z = Quat::from_axis_angle(palm, SLANT) * across;
                facing(z, z.cross(palm))
            }
            _ => facing(palm, along),
        };
        let offset = middle(h) + palm * far + along * on + across * up;
        (Rigid { rotation, offset }, digits)
    }
}

/// The middle of the right palm as it was fitted.
pub(super) fn middle(h: f32) -> Vec3 {
    Vec3::new(-0.2321, -0.0372, 0.7426 + 0.478 * h)
}

/// How far the head goes back when the cup leans, in radians.
fn back(lean: f32) -> f32 {
    let lean = lean.to_degrees();
    let k = LEANS.partition_point(|p| p[0] < lean).clamp(1, 4);
    let [a, b] = [LEANS[k - 1], LEANS[k]];
    (a[1] + (b[1] - a[1]) * (lean - a[0]) / (b[0] - a[0])).to_radians()
}

/// What his mouth does while the food comes near and is at his lips.
pub(crate) fn opens(food: Food, near: f32, at: f32) -> Bite {
    if food == Food::Cup {
        let lips = part(0.80, 1., near);
        let jaw = SIPS * lips;
        return Bite {
            jaw,
            lips,
            aside: 0.,
        };
    }
    let open = part(0.45, 0.97, near);
    let shut = part(PRESS[0], PRESS[1], at);
    let full = part(SWALLOW[0], SWALLOW[1], at);
    Bite {
        jaw: OPEN * open + (TEETH - OPEN) * shut + (FULL - TEETH) * full,
        aside: 0.,
        lips: part(0.40, 0.70, near) * (1. - full),
    }
}

/// What it does so many seconds after it has closed over a bite. The jaw goes
/// round, down in the middle and up at the side.
pub(crate) fn chews(t: f32) -> Bite {
    let still = 1. - part(CHEWING - 1.3, CHEWING, t);
    let (sin, cos) = (TAU * t / CHEW).sin_cos();
    Bite {
        jaw: 0.5 * FULL * (1. + cos) * still,
        aside: GRINDS * sin * part(0., 0.5, t) * still,
        lips: 0.,
    }
}

impl Eating {
    /// The share of the ale that is left.
    pub(crate) fn left(&self) -> f32 {
        let drunk = self.bite as f32 + part(POUR[0], POUR[1], self.at);
        (1. - drunk / DRAUGHTS as f32).max(0.)
    }

    /// How far the cup leans at his lips.
    fn lean(&self) -> f32 {
        let runs = part(0., POUR[0], self.at);
        (ale::reaches(self.left()) - SPARE * (1. - runs)).max(0.)
    }
}

impl Walk {
    /// Lead his right hand and his mouth out of the pose that he has. Trunk,
    /// legs and left arm keep theirs.
    pub(crate) fn eat(&self, frame: &mut Frame, food: Food, how: &Eating) -> Served {
        let h = self.stature;
        let arm = limb(0);
        let j = &mut frame.joints;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));

        // The head comes to meet it, straight ahead.
        let near = part(0., 1., how.near);
        let nods = match food {
            Food::Cup => BACK.map(|share| [-share * back(how.lean()), 0.]),
            _ => NOD,
        };
        for (i, z, [nod, aside]) in [
            (NECK, 1.443 + 0.956 * h, nods[0]),
            (HEAD, 1.524 + h, nods[1]),
        ] {
            let turn = Quat::from_rotation_y(aside * near) * Quat::from_rotation_x(nod * near);
            let bent = Rigid::about(Vec3::Z * z, turn);
            own[i] = bent.then(own[i].between(Rigid::ID, 0.9 * near));
            j[i] = j[i - 1].then(own[i]);
        }
        for i in FACE.into_iter().filter(|&i| i != HEAD) {
            j[i] = j[HEAD].then(own[i]);
        }
        self.bite(j, how.mouth);

        // The arm for a hand in this place, each joint in the one above it.
        let (held, digits) = food.held(h, how.out);
        let [chest, collar, undo] = [j[CHEST], j[arm + CLAVICLE], self.arm_bind(0)];
        let solved = |hand: Rigid, pole: Vec3| {
            let bones = self.arm_at(collar, hand, chest.rotation * pole);
            let [upper, fore, hand] = bones.map(|bone| bone.then(undo));
            [
                collar.undo().then(upper),
                upper.undo().then(fore),
                fore.undo().then(hand),
            ]
        };
        let (places, at_mouth, level) = match food {
            Food::Cup => {
                let up = chest.rotation * Vec3::Z;
                let sinks = part(LEANING[0], LEANING[1], how.lean());
                let elbow = ELBOW[3].lerp(SINKS, sinks);
                (CUP_AT, elbow, Quat::from_rotation_arc(up, Vec3::Z))
            }
            _ => (BREAD_AT, ELBOW[2], Quat::IDENTITY),
        };
        let [hip, ready] = std::array::from_fn(|k| {
            let [at, z, y] = places[k];
            let rotation = level * chest.rotation * facing(z, y) * held.rotation.conjugate();
            let at = chest.point(at + Vec3::Z * (0.956 * h));
            let offset = at - rotation * middle(h);
            solved(Rigid { rotation, offset }, ELBOW[k])
        });
        let head = j[HEAD];
        let served = self.at_lips(food, how, head);
        let mouth = solved(served.then(held.undo()), at_mouth);

        // On the way every joint goes from the one to the other, so that none
        // of them is ever bent further than there.
        let lift = part(0., 1., how.lift);
        let share = part(0., 1., how.reach);
        for (n, k) in (arm + ARM..=arm + HAND).enumerate() {
            let goal = (hip[n].between(ready[n], lift)).between(mouth[n], near);
            j[k] = j[k - 1].then(own[k].between(goal, share));
        }
        let hand = j[arm + HAND].then(undo.undo());
        let fingers = digits::all(digits, hand, h);
        let shut = part(0.3, 1., how.reach) * how.holds;
        for (n, goal) in fingers.into_iter().enumerate() {
            let k = finger(0, 0) + n;
            let (by, from) = if n % 3 == 0 {
                (hand, j[arm + HAND])
            } else {
                (fingers[n - 1], j[k - 1])
            };
            let goal = by.then(undo).undo().then(goal.then(undo));
            j[k] = from.then(own[k].between(goal, shut));
        }

        let lips = head.point(self.lips());
        let world = frame.placement(false);
        Served {
            food: world * hand.then(held).matrix(),
            piece: world * self.between_teeth(food, how, head, lips),
        }
    }

    /// The food where his lips meet it, and a little way off once he has torn
    /// the rest from the piece.
    fn at_lips(&self, food: Food, how: &Eating, head: Rigid) -> Rigid {
        if food == Food::Cup {
            // It leans as the world sees it, whatever his head does.
            let ahead = head.rotation * Vec3::NEG_Y;
            let yaw = Quat::from_rotation_z(ahead.x.atan2(-ahead.y) + TURNED);
            let rotation =
                yaw * Quat::from_rotation_x(-how.lean()) * Quat::from_rotation_z(FRAC_PI_2 - SIP);
            let rim = Vec3::new(RIM[0] * SIP.cos(), RIM[0] * SIP.sin(), RIM[1]);
            return Rigid {
                rotation,
                offset: head.point(self.lips() + TO_LIPS) - rotation * rim,
            };
        }
        let (rotation, at) = bitten(food, how.bite);
        let away = Vec3::new(0., -TORN, -0.3 * TORN) * part(TEAR[0], TEAR[1], how.at);
        head.then(Rigid {
            rotation,
            offset: self.lips() + away - rotation * at,
        })
    }

    /// The piece that he has bitten off, on its way behind his lips.
    fn between_teeth(&self, food: Food, how: &Eating, head: Rigid, lips: Vec3) -> Mat4 {
        let (rotation, at) = bitten(food, how.bite);
        let gone = part(SWALLOW[0], SWALLOW[1], how.at);
        let flat = part(PRESS[0], PRESS[1], how.at);
        let size = Vec3::new(1., 1. + (PRESSED - 1.) * flat, 1.).lerp(FOLDED, gone);
        let into = head.rotation * Vec3::Y * (INTO * gone);
        Mat4::from_rotation_translation(head.rotation * rotation, lips + into)
            * Mat4::from_scale(size)
            * Mat4::from_translation(-at)
    }

    /// The right arm to a hand in this place, its bones as they were fitted.
    /// The elbow goes as far towards the pole as it can. A hand that is too
    /// far away stays on the arm.
    pub(super) fn arm_at(&self, collar: Rigid, hand: Rigid, pole: Vec3) -> [Rigid; 3] {
        let [_, elbow, wrist] = self.right_arm();
        let [upper, hinge] = self.folded(collar, wrist, hand.point(wrist), pole);
        // The forearm rolls along with the hand, the wrist bends the rest.
        let axis = (wrist - elbow).normalize();
        let turn = hinge.rotation.conjugate() * hand.rotation;
        let roll = 2. * turn.xyz().dot(axis).atan2(turn.w);
        let roll = (roll + PI).rem_euclid(TAU) - PI;
        let fore = hinge.child(elbow, Quat::from_axis_angle(axis, 0.72 * roll));
        let hand = Rigid {
            offset: fore.point(wrist) - hand.rotation * wrist,
            ..hand
        };
        [upper, fore, hand]
    }

    /// An upper arm on this collar bone, and the forearm that hangs in its
    /// elbow, so that the `end` of it is at `to` or in line with that.
    pub(super) fn folded(&self, collar: Rigid, end: Vec3, to: Vec3, pole: Vec3) -> [Rigid; 2] {
        let [shoulder, elbow, _] = self.right_arm();
        let from = collar.point(shoulder);
        let way = to - from;
        let (u, f) = (elbow - shoulder, end - elbow);
        // The elbow bends about X alone: how far, for the wrist to be so far
        // away from the shoulder.
        let same = u.length_squared() + f.length_squared() + 2. * u.x * f.x;
        let (c, s) = (2. * (u.y * f.y + u.z * f.z), 2. * (u.y * f.z - u.z * f.y));
        let open = (way.length_squared() - same) / c.hypot(s);
        let bend = s.atan2(c) + open.clamp(-1., 1.).acos();
        let folded = u + Quat::from_rotation_x(-bend) * f;
        let ahead = way.normalize();
        let arc = Quat::from_rotation_arc(folded.normalize(), ahead);
        let side = (arc * u).reject_from_normalized(ahead);
        let pole = pole.reject_from_normalized(ahead);
        let swing = side.cross(pole).dot(ahead).atan2(side.dot(pole));
        let rotation = Quat::from_axis_angle(ahead, swing) * arc;
        let upper = Rigid {
            rotation,
            offset: from - rotation * shoulder,
        };
        [upper, upper.child(elbow, Quat::from_rotation_x(-bend))]
    }
}

/// How a bite lies at his head, and where on the food his lips are then.
fn bitten(food: Food, bite: usize) -> (Quat, Vec3) {
    let [x, y, z, turn, _] = food.bite(bite);
    let (sin, cos) = turn.to_radians().sin_cos();
    let into = Vec3::new(sin, cos, 0.);
    let turned = Quat::from_mat3(&Mat3::from_cols(Vec3::new(-cos, sin, 0.), Vec3::Z, into));
    let rotation = Quat::from_rotation_z(COMES) * Quat::from_rotation_y(ROLLS) * turned;
    (rotation, 0.001 * Vec3::new(x, y, z) + Vec3::Y * UPPER)
}
