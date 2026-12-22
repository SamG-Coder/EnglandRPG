//! The mechanical man. Twenty-one solid segments hang on the joints of the
//! visible skeleton, so the skin, hair and clothing follow without a copy
//! of the pose. Mass shares, centres and gyration come from the filled
//! volume of both fitted men. Contact balls follow their skin and boots.
use super::super::{Rigid, skeleton::*, stride::side};
use glam::{Mat3, Quat, Vec3};

pub(super) const PARTS: usize = 21;
/// Freedoms of a whole man, with room for several loose limbs.
pub(super) const MAX: usize = 64;
pub(super) const NONE: u8 = u8::MAX;
/// Same whole-body mass as the balance model.
const MASS: f32 = 74.;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Kind {
    /// Six freedoms. The pelvis, and the stump end of a loose limb.
    Free,
    Ball,
    /// Two crossed axes: bend, then roll or tilt.
    Pair,
    Hinge,
}

/// Relative mass, centre and radii of gyration, for a wearer's left side.
type Part = (f32, [f32; 3], [f32; 3]);
const PART: [Part; 13] = [
    (9.9, [0., 0.008, 0.902], [0.097, 0.086, 0.114]),
    (16.1, [0., -0.014, 1.068], [0.101, 0.107, 0.120]),
    (17.8, [0., 0.004, 1.282], [0.109, 0.116, 0.127]),
    (2.5, [0., 0.012, 1.466], [0.062, 0.053, 0.074]),
    (4.95, [0., -0.019, 1.612], [0.073, 0.066, 0.065]),
    (2.02, [0.137, 0.021, 1.408], [0.066, 0.044, 0.064]),
    (2.75, [0.213, 0.022, 1.282], [0.089, 0.083, 0.044]),
    (1.57, [0.236, 0.008, 1.012], [0.077, 0.077, 0.034]),
    (0.77, [0.249, -0.035, 0.775], [0.058, 0.054, 0.035]),
    (11.05, [0.097, 0.005, 0.713], [0.124, 0.114, 0.080]),
    (4.5, [0.092, 0.022, 0.3182], [0.109, 0.107, 0.048]),
    (2.1, [0.087, -0.033, 0.030], [0.062, 0.042, 0.061]),
    (0.35, [0.089, -0.166, 0.006], [0.027, 0.029, 0.034]),
];

/// Segment, centre and radius. Off-axis balls of the trunk are mirrored.
const BALLS: [(usize, [f32; 3], f32); 47] = [
    (PELVIS, [0.029, 0.117, 1.020], 0.0379),
    (PELVIS, [0.059, 0.029, 0.817], 0.1437),
    (PELVIS, [0.156, 0.010, 0.987], 0.0364),
    (PELVIS, [0.000, -0.149, 1.012], 0.0312),
    (PELVIS, [0.078, -0.047, 0.805], 0.1027),
    (WAIST, [0.109, 0.072, 1.014], 0.0615),
    (WAIST, [0.108, -0.094, 1.013], 0.0542),
    (WAIST, [0.015, 0.010, 1.013], 0.0577),
    (CHEST, [0.094, 0.083, 1.325], 0.0873),
    (CHEST, [0.054, -0.003, 1.179], 0.1667),
    (CHEST, [0.066, -0.089, 1.116], 0.0922),
    (CHEST, [0.038, -0.011, 1.271], 0.1684),
    (NECK, [0.000, -0.048, 1.469], 0.0790),
    (HEAD, [0.000, -0.000, 1.632], 0.0916),
    (HEAD, [0.000, -0.048, 1.624], 0.0790),
    (HEAD, [0.000, -0.113, 1.562], 0.0334),
    (HEAD, [0.000, 0.036, 1.505], 0.1119),
    (5 + CLAVICLE, [-0.037, 0.122, 1.418], 0.0258),
    (5 + CLAVICLE, [0.116, 0.014, 1.355], 0.1293),
    (5 + ARM, [0.198, 0.070, 1.366], 0.0445),
    (5 + ARM, [0.200, -0.034, 1.385], 0.0444),
    (5 + ARM, [0.178, -0.018, 1.226], 0.0406),
    (5 + ARM, [0.209, 0.034, 1.155], 0.0590),
    (5 + FOREARM, [0.266, -0.041, 0.869], 0.0197),
    (5 + FOREARM, [0.250, -0.015, 0.889], 0.0364),
    (5 + FOREARM, [0.216, 0.032, 1.097], 0.0497),
    (5 + HAND, [0.240, -0.098, 0.742], 0.0107),
    (5 + HAND, [0.220, -0.019, 0.715], 0.0232),
    (5 + HAND, [0.254, -0.038, 0.799], 0.0371),
    (5 + HAND, [0.231, -0.063, 0.691], 0.0205),
    (5 + THIGH, [0.128, 0.116, 0.726], 0.0188),
    (5 + THIGH, [0.158, -0.002, 0.722], 0.0314),
    (5 + THIGH, [0.128, -0.042, 0.668], 0.0489),
    (5 + THIGH, [0.054, -0.014, 0.555], 0.0573),
    (5 + THIGH, [0.092, -0.042, 0.500], 0.0520),
    (5 + SHIN, [0.094, -0.039, 0.492], 0.0347),
    (5 + SHIN, [0.045, -0.012, 0.463], 0.0244),
    (5 + SHIN, [0.092, 0.018, 0.323], 0.0745),
    (5 + SHIN, [0.084, -0.002, 0.139], 0.0684),
    (5 + FOOT, [0.084, 0.011, 0.054], 0.0605),
    (5 + FOOT, [0.081, -0.084, 0.035], 0.0509),
    (5 + FOOT, [0.105, 0.058, -0.006], 0.0150),
    (5 + FOOT, [0.058, 0.057, -0.001], 0.0200),
    (5 + FOOT, [0.137, -0.116, -0.001], 0.0200),
    (5 + FOOT, [0.042, -0.126, -0.010], 0.0110),
    (5 + TOE, [0.076, -0.199, -0.001], 0.0200),
    (5 + TOE, [0.130, -0.156, -0.008], 0.0130),
];

#[derive(Clone, Copy, Debug)]
pub(super) struct Contact {
    pub part: usize,
    pub centre: Vec3,
    pub radius: f32,
}

/// Rounded links that keep the limbs out of the body and each other.
#[derive(Clone, Copy, Debug)]
pub(super) struct Capsule {
    pub part: usize,
    pub a: Vec3,
    pub b: Vec3,
    pub ra: f32,
    pub rb: f32,
}

#[derive(Clone, Debug)]
pub(super) struct Body {
    pub parent: [u8; PARTS],
    pub kind: [Kind; PARTS],
    pub axis: [[Vec3; 2]; PARTS],
    pub pivot: [Vec3; PARTS],
    pub mass: [f32; PARTS],
    pub com: [Vec3; PARTS],
    /// Principal moments about the centre, on the bind axes.
    pub moment: [Vec3; PARTS],
    pub balls: Vec<Contact>,
    pub capsules: Vec<Capsule>,
    pub pairs: Vec<[u8; 2]>,
    /// False once a limb has been lost altogether.
    pub live: [bool; PARTS],
    pub first: [u8; PARTS],
    pub count: [u8; PARTS],
    pub part: [u8; MAX],
    pub up: [u8; MAX],
    pub linear: [bool; MAX],
    pub chain: [u64; MAX],
    pub dofs: usize,
}

/// Move a height of the base figure with the fitter's stature. The arms
/// and the rest of the body stretch about their own joints.
fn stretch(arm: bool, z: f32, h: f32) -> f32 {
    let table: &[(f32, f32)] = if arm {
        &[(0.854, 0.478), (1.111, 0.674), (1.409, 0.956)]
    } else {
        &[
            (0.069, 0.),
            (0.482, 0.414),
            (0.876, 0.696),
            (1.175, 0.79),
            (1.443, 0.956),
            (1.524, 1.),
        ]
    };
    let mut k = table[0].1;
    for w in table.windows(2) {
        let t = ((z - w[0].0) / (w[1].0 - w[0].0)).clamp(0., 1.);
        k += (w[1].1 - w[0].1) * t;
    }
    z + k * h
}

fn base(part: usize) -> usize {
    if part < 5 { part } else { 5 + (part - 5) % 8 }
}

pub(super) fn hand_side(part: usize) -> f32 {
    if part < 5 { 1. } else { side((part - 5) / 8) }
}

impl Body {
    pub fn new(h: f32) -> Self {
        let total: f32 = PART
            .iter()
            .enumerate()
            .map(|(i, p)| p.0 * if i < 5 { 1. } else { 2. })
            .sum();
        let point = |i: usize, p: [f32; 3]| {
            let arm = i >= 5 && (ARM..=HAND).contains(&((i - 5) % 8));
            Vec3::new(p[0] * hand_side(i), p[1], stretch(arm, p[2], h))
        };
        let pivot = std::array::from_fn(|i| {
            let s = hand_side(i);
            match base(i) {
                PELVIS => Vec3::Z * (0.876 + 0.696 * h),
                WAIST => Vec3::Z * (0.965 + 0.69 * h),
                CHEST => Vec3::Z * (1.175 + 0.79 * h),
                NECK => Vec3::Z * (1.443 + 0.956 * h),
                HEAD => Vec3::Z * (1.524 + h),
                k => match k - 5 {
                    CLAVICLE => Vec3::Z * (1.362 + 0.92 * h),
                    ARM => Vec3::new(0.204 * s, 0.019, 1.409 + 0.956 * h),
                    FOREARM => Vec3::new(0.220 * s, 0.016, 1.111 + 0.674 * h),
                    HAND => Vec3::new(0.246 * s, -0.041, 0.854 + 0.478 * h),
                    THIGH => Vec3::new(0.087 * s, 0.004, 0.876 + 0.696 * h),
                    SHIN => Vec3::new(0.086 * s, -0.015, 0.482 + 0.414 * h),
                    FOOT => Vec3::new(0.087 * s, 0.006, 0.069),
                    _ => Vec3::new(0.087 * s, -0.135, 0.0155),
                },
            }
        });
        let mut parent = [NONE; PARTS];
        let mut kind = [Kind::Ball; PARTS];
        let mut axis = [[Vec3::X, Vec3::Y]; PARTS];
        kind[PELVIS] = Kind::Free;
        parent[WAIST..=HEAD].copy_from_slice(&[0, 1, 2, 3]);
        for n in 0..2 {
            let k = limb(n);
            let s = side(n);
            for (i, up, class) in [
                (CLAVICLE, CHEST, Kind::Pair),
                (ARM, k + CLAVICLE, Kind::Ball),
                (FOREARM, k + ARM, Kind::Pair),
                (HAND, k + FOREARM, Kind::Pair),
                (THIGH, PELVIS, Kind::Ball),
                (SHIN, k + THIGH, Kind::Hinge),
                (FOOT, k + SHIN, Kind::Pair),
                (TOE, k + FOOT, Kind::Hinge),
            ] {
                parent[k + i] = up as u8;
                kind[k + i] = class;
            }
            // Positive: draw the shoulder back, then lift it.
            axis[k + CLAVICLE] = [Vec3::Z * s, Vec3::NEG_Y * s];
            // Positive: bend the elbow, then turn the palm backwards.
            let wrist: Vec3 = pivot[k + HAND];
            let along = (wrist - pivot[k + FOREARM]).normalize();
            axis[k + FOREARM] = [
                Vec3::NEG_X.reject_from_normalized(along).normalize(),
                along * s,
            ];
            // Positive: fold the palm in, then tilt towards the thumb.
            axis[k + HAND] = [Vec3::Y * s, Vec3::NEG_X];
            // Positive: point the toes, then turn the sole inwards.
            axis[k + FOOT] = [Vec3::X, Vec3::Y * s];
        }
        let mass = std::array::from_fn(|i| PART[base(i)].0 * MASS / total);
        let mut balls = Vec::with_capacity(96);
        for (i, p, radius) in BALLS {
            let parts: &[usize] = if i < 5 { &[0] } else { &[0, 8] };
            for &shift in parts {
                balls.push(Contact {
                    part: i + shift,
                    centre: point(i + shift, p),
                    radius,
                });
            }
            if i < 5 && p[0] > 0.005 {
                balls.push(Contact {
                    part: i,
                    centre: point(i, [-p[0], p[1], p[2]]),
                    radius,
                });
            }
        }
        balls.sort_by_key(|b| b.part);
        let mut body = Self {
            parent,
            kind,
            axis,
            pivot,
            mass,
            com: std::array::from_fn(|i| point(i, PART[base(i)].1)),
            moment: std::array::from_fn(|i| {
                let k = Vec3::from_array(PART[base(i)].2);
                k * k * mass[i]
            }),
            balls,
            capsules: Vec::new(),
            pairs: Vec::new(),
            live: [true; PARTS],
            first: [0; PARTS],
            count: [0; PARTS],
            part: [0; MAX],
            up: [NONE; MAX],
            linear: [false; MAX],
            chain: [0; MAX],
            dofs: 0,
        };
        body.links(&point);
        body.index();
        body
    }

    fn links(&mut self, point: &impl Fn(usize, [f32; 3]) -> Vec3) {
        let mut add = |part: usize, a: [f32; 3], b: [f32; 3], ra: f32, rb: f32| {
            self.capsules.push(Capsule {
                part,
                a: point(part, a),
                b: point(part, b),
                ra,
                rb,
            });
        };
        add(PELVIS, [0., 0., 0.900], [0., 0., 0.900], 0.160, 0.160);
        add(WAIST, [0., -0.012, 1.02], [0., -0.014, 1.12], 0.164, 0.164);
        add(CHEST, [0., -0.003, 1.23], [0., 0.004, 1.34], 0.158, 0.146);
        add(HEAD, [0., -0.030, 1.590], [0., -0.010, 1.635], 0.080, 0.088);
        for k in [5, 13] {
            let mut link = |i, a, b, ra, rb| add(k + i, a, b, ra, rb);
            link(ARM, [0.208, 0.02, 1.34], [0.219, 0.02, 1.13], 0.054, 0.048);
            link(
                FOREARM,
                [0.221, 0.016, 1.10],
                [0.243, -0.03, 0.88],
                0.046,
                0.030,
            );
            link(
                HAND,
                [0.248, -0.04, 0.83],
                [0.242, -0.05, 0.70],
                0.028,
                0.030,
            );
            link(
                THIGH,
                [0.092, 0.0, 0.80],
                [0.087, -0.005, 0.52],
                0.080,
                0.066,
            );
            link(
                SHIN,
                [0.088, 0.012, 0.44],
                [0.088, 0.012, 0.12],
                0.062,
                0.054,
            );
            link(
                FOOT,
                [0.087, 0.03, 0.022],
                [0.086, -0.165, 0.008],
                0.040,
                0.032,
            );
        }
        // Order above: pelvis, waist, chest, head, then six links a side.
        let id = |n: usize, i: usize| (4 + 6 * n + i) as u8;
        let mut pair = |a: u8, b: u8| self.pairs.push([a, b]);
        for n in 0..2 {
            let o = 1 - n;
            for trunk in [1, 2] {
                pair(id(n, 0), trunk);
            }
            pair(id(n, 0), 3);
            for link in [1, 2] {
                for b in [0, 1, 2, 3, id(n, 3), id(o, 3), id(n, 4), id(o, 4)] {
                    pair(id(n, link), b);
                }
                pair(id(n, link), id(o, 0));
            }
            pair(id(n, 1), id(o, 2));
            pair(id(n, 3), id(o, 4));
            pair(id(n, 5), id(o, 4));
            pair(id(n, 5), id(o, 3));
            pair(id(n, 5), 0);
        }
        for link in [1, 2, 3, 4, 5] {
            pair(id(0, link), id(1, link));
        }
    }

    /// Far end of a segment's bone in the bind pose.
    pub fn end(&self, i: usize) -> Vec3 {
        match base(i) {
            HEAD => self.pivot[i] + Vec3::Z * 0.22,
            k if k < HEAD => self.pivot[i + 1],
            k => match k - 5 {
                HAND => self.pivot[i] - Vec3::Z * 0.19,
                TOE => self.pivot[i] - Vec3::Y * 0.06,
                _ => self.pivot[i + 1],
            },
        }
    }

    /// How far a place lies along the bone from this joint to the next.
    pub fn share(&self, joint: usize, place: Vec3) -> f32 {
        let (from, bone) = (self.pivot[joint], self.end(joint) - self.pivot[joint]);
        ((place - from).dot(bone) / bone.length_squared()).clamp(0., 1.)
    }

    /// Whether a segment hangs on this joint.
    pub fn beyond(&self, joint: usize, mut part: usize) -> bool {
        loop {
            if part == joint {
                return true;
            }
            match self.parent[part] {
                NONE => return false,
                p => part = p as usize,
            }
        }
    }

    /// Cut across a segment, `along` its bone from this joint to the next,
    /// and keep the piece outside the cut or the man inside it.
    pub fn cut(&mut self, joint: usize, along: f32, outside: bool) {
        for i in 0..PARTS {
            self.live[i] &= self.beyond(joint, i) == outside || i == joint;
        }
        let (from, bone) = (self.pivot[joint], self.end(joint) - self.pivot[joint]);
        let at = |p: Vec3| (p - from).dot(bone) / bone.length_squared();
        let kept = |p: Vec3| (at(p) > along) == outside;
        self.balls.retain(|b| b.part != joint || kept(b.centre));
        // Pull the link of the cut segment back to what is left of it.
        for c in self.capsules.iter_mut().filter(|c| c.part == joint) {
            let (a, b) = (at(c.a), at(c.b));
            let trim = |p: Vec3, t: f32| {
                let t1 = if outside { t.max(along) } else { t.min(along) };
                p + bone * (t1 - t)
            };
            (c.a, c.b) = (trim(c.a, a), trim(c.b, b));
        }
        let share = if outside { 1. - along } else { along };
        if share < 0.03 {
            self.live[joint] = outside;
        }
        let share = share.max(0.03);
        let middle = if outside {
            0.5 * (1. + along)
        } else {
            0.5 * along
        };
        self.com[joint] += bone * (middle - at(self.com[joint]));
        self.mass[joint] *= share;
        let long = bone.normalize();
        let thin = long * long;
        self.moment[joint] *= share * (thin + (1. - thin) * share * share);
        if outside {
            self.parent[joint] = NONE;
            self.kind[joint] = Kind::Free;
        }
        self.index();
    }

    /// Number the freedoms from the pelvis outwards.
    pub fn index(&mut self) {
        let mut n = 0;
        for i in 0..PARTS {
            self.first[i] = n as u8;
            let count = match self.kind[i] {
                _ if !self.live[i] => 0,
                Kind::Free => 6,
                Kind::Ball => 3,
                Kind::Pair => 2,
                Kind::Hinge => 1,
            };
            self.count[i] = count;
            let root = match self.parent[i] {
                p if p == NONE || count == 0 => NONE,
                p => self.first[p as usize] + self.count[p as usize] - 1,
            };
            for k in 0..count {
                self.part[n] = i as u8;
                self.linear[n] = self.kind[i] == Kind::Free && k < 3;
                self.up[n] = if k == 0 { root } else { n as u8 - 1 };
                self.chain[n] = 1 << n
                    | match self.up[n] {
                        NONE => 0,
                        p => self.chain[p as usize],
                    };
                n += 1;
            }
        }
        self.dofs = n;
    }

    pub fn range(&self, part: usize) -> std::ops::Range<usize> {
        let a = self.first[part] as usize;
        a..a + self.count[part] as usize
    }

    /// Every freedom that can move this segment.
    pub fn reach(&self, part: usize) -> u64 {
        self.chain[(self.first[part] + self.count[part] - 1) as usize]
    }
}

/// Joint angles. Placed segments follow from these alone, so a link can
/// never stretch and no two bones can drift apart.
#[derive(Clone, Debug)]
pub(super) struct State {
    pub at: [Vec3; PARTS],
    pub turn: [Quat; PARTS],
    pub angle: [[f32; 2]; PARTS],
}

/// Parts of the first pose that the joints cannot express. They fade.
#[derive(Clone, Debug)]
pub(super) struct Remnant {
    pub turn: [Quat; PARTS],
    pub shift: [Vec3; PARTS],
}

impl State {
    /// Rotation of a segment relative to its parent, without the remnant.
    pub fn local(&self, body: &Body, i: usize) -> Quat {
        match body.kind[i] {
            Kind::Free | Kind::Ball => self.turn[i],
            Kind::Hinge => Quat::from_axis_angle(body.axis[i][0], self.angle[i][0]),
            Kind::Pair => {
                Quat::from_axis_angle(body.axis[i][0], self.angle[i][0])
                    * Quat::from_axis_angle(body.axis[i][1], self.angle[i][1])
            }
        }
    }

    pub fn place(&self, body: &Body, rest: Option<(&Remnant, f32)>) -> [Rigid; PARTS] {
        let mut out = [Rigid::ID; PARTS];
        for i in 0..PARTS {
            let mut q = self.local(body, i);
            let mut shift = Vec3::ZERO;
            if let Some((r, amount)) = rest {
                q *= Quat::IDENTITY.slerp(r.turn[i], amount);
                shift = r.shift[i] * amount;
            }
            let (at, rotation) = match body.parent[i] {
                NONE => (self.at[i], q),
                p => {
                    let p = out[p as usize];
                    (p.point(body.pivot[i] + shift), p.rotation * q)
                }
            };
            let rotation = rotation.normalize();
            out[i] = Rigid {
                rotation,
                offset: at - rotation * body.pivot[i],
            };
        }
        out
    }

    /// Read the joints of a posed body and keep what they cannot express.
    pub fn read(body: &Body, place: &[Rigid; PARTS]) -> (Self, Remnant) {
        let mut s = Self {
            at: [Vec3::ZERO; PARTS],
            turn: [Quat::IDENTITY; PARTS],
            angle: [[0.; 2]; PARTS],
        };
        let mut rest = Remnant {
            turn: [Quat::IDENTITY; PARTS],
            shift: [Vec3::ZERO; PARTS],
        };
        for i in 0..PARTS {
            let at = place[i].point(body.pivot[i]);
            let p = match body.parent[i] {
                NONE => {
                    s.at[i] = at;
                    s.turn[i] = place[i].rotation;
                    continue;
                }
                p => place[p as usize],
            };
            let back = p.rotation.conjugate();
            rest.shift[i] = back * (at - p.offset) - body.pivot[i];
            let q = (back * place[i].rotation).normalize();
            s.angle[i] = split(body, i, q);
            s.turn[i] = q;
            rest.turn[i] = match body.kind[i] {
                Kind::Free | Kind::Ball => Quat::IDENTITY,
                _ => (s.local(body, i).conjugate() * q).normalize(),
            };
        }
        (s, rest)
    }
}

/// Angles about the first two of three crossed axes.
pub(super) fn split(body: &Body, i: usize, q: Quat) -> [f32; 2] {
    let [a, b] = body.axis[i];
    let c = a.cross(b);
    let turned = Mat3::from_quat(q) * c;
    let m = Mat3::from_quat(q) * b;
    match body.kind[i] {
        Kind::Hinge => [m.dot(c).atan2(m.dot(b)), 0.],
        _ => [
            (-turned.dot(b)).atan2(turned.dot(c)),
            turned.dot(a).clamp(-1., 1.).asin(),
        ],
    }
}
