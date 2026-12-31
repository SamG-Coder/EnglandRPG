//! Sitting, lying and sleeping. The pose is made from the one that standing
//! alone gives him. His feet stay where they are while he lowers himself, his
//! weight stays over them until the seat is near, and getting up is the same
//! way back. lying.rs has the way over the bed. The same posture always gives
//! the same man.
use super::{Frame, Rigid, Walk, lids, skeleton::*, stride::side};
use glam::{Quat, Vec2, Vec3};

mod lying;
mod press;
mod seats;
#[cfg(test)]
mod tests;
use lying::Lying;
pub(crate) use press::Press;
use press::{Flat, Top};
pub(super) use seats::Sort;
pub(crate) use seats::{Seat, check_seats, seats};

/// How far he has gone, each from nothing to one.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Posture {
    /// From his feet to the seat.
    pub down: f32,
    /// From the edge of the bed to lying on his back.
    pub laid: f32,
    /// He gets up by another way than he lies down. From the one to the other.
    pub rises: f32,
    /// From awake to asleep.
    pub asleep: f32,
}

/// From the surface up to his hip joints while he sits.
const SEATED: f32 = 0.100;
/// How far pelvis, waist and chest each bend forward, in radians: on the seat
/// and on the way to it.
const SITS: [f32; 3] = [-0.20, 0.22, 0.12];
const BOWS: [f32; 3] = [0.53, 0.29, 0.23];
/// The same for neck and head each, as a share of a bow.
const NODS: f32 = -0.30;
/// The share of the way down after which the seat carries him.
const TOUCHES: f32 = 0.72;
/// His knees go forward by this much more on the way, in radians of the shin.
const KNEES: f32 = 0.31;
/// The left palm on the thigh, seen from the knee, and on the belly, seen from
/// the waist: where it is, where its fingers point and which way it looks.
const ON_THIGH: [Vec3; 3] = [
    Vec3::new(0.055, -0.065, 0.090),
    Vec3::new(-0.15, 0., -1.),
    Vec3::new(-0.90, 1., 0.),
];
const ON_BELLY: [Vec3; 3] = [
    Vec3::new(0.085, -0.180, 0.040),
    Vec3::new(-0.90, -0.45, -0.60),
    Vec3::new(-0.50, 1., 0.),
];
/// The left hand lies this much higher on the belly than the right one.
const OTHER: f32 = 0.09;
/// How far his hands slide to his knees when he bows, and how far they stay off
/// until the cloth has fallen.
const SLIDES: f32 = 0.14;
const HOVER: f32 = 0.03;
/// An arm that lies on something in front of him with the palm down, in the
/// joints of the sword arm.
const LEANT: [f32; 7] = [0.25, 0.30, 0.35, 1.05, -0.95, -0.27, -0.10];

/// From nothing at `a` to all of it at `b`, without a jerk at either end.
fn part(a: f32, b: f32, t: f32) -> f32 {
    let t = ((t - a) / (b - a)).clamp(0., 1.);
    t * t * t * (10. - 15. * t + 6. * t * t)
}

impl Posture {
    /// How far he has got on his way to the seat.
    fn sunk(self) -> f32 {
        part(0., TOUCHES, self.down)
    }

    /// How deep he bows on it.
    fn bow(self) -> f32 {
        part(0., 0.5, self.down) * (1. - part(0.52, 1., self.down))
    }

    /// How far pelvis, waist and chest bend forward now.
    fn bends(self) -> [f32; 3] {
        let bow = self.bow();
        let sit = part(0.3, 1., self.down);
        std::array::from_fn(|i| BOWS[i] * bow + SITS[i] * sit)
    }
}

/// How his trunk is: the middle between his hips, his pelvis, and how waist,
/// chest, neck and head bend from there.
#[derive(Clone, Copy, Debug)]
struct Trunk {
    hips: Vec3,
    pelvis: Quat,
    spine: [Quat; 4],
}

/// How far the shin leans forward and the thigh back in a leg seen from the
/// side, with its hip `ahead` of the ankle and `up` from it.
fn folded(leg: &Leg, ahead: f32, up: f32) -> [f32; 2] {
    let (a, b) = (leg.a, leg.b);
    let far = ahead.hypot(up).min(a + b);
    let open = (b * b + far * far - a * a) / (2. * b * far);
    let shin = ahead.atan2(up) + open.clamp(-1., 1.).acos();
    let thigh = (b * shin.sin() - ahead).atan2(up - b * shin.cos());
    [shin, thigh]
}

impl Walk {
    /// Where his trunk bends, as he stands in his own form.
    fn belt(&self) -> Vec3 {
        Vec3::Z * (0.965 + 0.69 * self.stature)
    }

    /// The same in this frame.
    pub(crate) fn waist(&self, frame: &Frame) -> Vec3 {
        frame.joint(WAIST).point(self.belt())
    }

    /// Take a man who stands with his back to the seat as far as the posture
    /// says. The frame holds how he stands there.
    pub(crate) fn rest(&self, frame: &mut Frame, seat: &Seat, how: Posture) {
        if how.down <= 0. {
            return;
        }
        let h = self.stature;
        let home = frame.facing.unwrap_or(Quat::IDENTITY).conjugate();
        let here = |p: [f32; 3]| home * (Vec3::from(p) - frame.root);
        let flat = |v: [f32; 2]| (home * Vec2::from(v).extend(0.)).truncate();
        let legs = [0, 1].map(|i| Leg::new(side(i), h));
        let middle = legs[0].hip.with_x(0.);

        let j = &mut frame.joints;
        let mut own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        let stood = j[PELVIS];
        let planted = [0, 1].map(|i| j[limb(i) + FOOT]);
        let ankles = [0, 1].map(|i| planted[i].point(legs[i].ankle));

        // The hips go round the knees, and the knees round the ankles.
        let from = stood.point(middle);
        let sat = here(seat.at) + Vec3::Z * SEATED;
        let foot = 0.5 * (ankles[0] + ankles[1]);
        let fold = |hip: Vec3| folded(&legs[0], foot.y - hip.y, hip.z - foot.z);
        let sunk = how.sunk();
        let [a, b] = [fold(from), fold(sat)];
        let shin = a[0] + (b[0] - a[0]) * sunk + KNEES * 4. * sunk * (1. - sunk);
        let thigh = a[1] + (b[1] - a[1]) * sunk;
        let hips = Vec3::new(
            from.x + (sat.x - from.x) * sunk,
            foot.y - legs[0].b * shin.sin() + legs[0].a * thigh.sin(),
            foot.z + legs[0].b * shin.cos() + legs[0].a * thigh.cos(),
        );
        let pitch = Quat::from_rotation_x;
        let [lean, waist, chest] = how.bends();
        let nod = NODS * (lean + waist + chest).max(0.);
        let mut trunk = Trunk {
            hips,
            pelvis: pitch(lean) * stood.rotation.slerp(Quat::IDENTITY, sunk),
            spine: [waist, chest, nod, nod].map(pitch),
        };
        let mut height = here(seat.at).z;
        let on = seat.bed.filter(|_| how.laid > 0.).map(|bed| {
            let front = flat(seat.front);
            let place = Rigid {
                rotation: Quat::from_rotation_z(front.x.atan2(-front.y)),
                offset: here(seat.at),
            };
            let there = place.undo().point(here(bed.hips));
            height += there.z * part(0.10, 0.70, how.laid);
            let feet = [place, planted[0], planted[1]];
            Lying::new(self, feet, (&bed, there), trunk, [how.laid, how.rises])
        });
        if let Some(on) = &on {
            trunk = on.trunk();
        }
        let pelvis = Rigid {
            rotation: trunk.pelvis,
            offset: trunk.hips - trunk.pelvis * middle,
        };
        j[PELVIS] = pelvis;
        // Whoever sleeps looks at nothing and holds nothing.
        for i in [WAIST, CHEST, NECK, HEAD, EYE, EYE + 1] {
            own[i] = own[i].between(Rigid::ID, how.asleep);
        }
        let joints = [
            0.965 + 0.69 * h,
            1.175 + 0.79 * h,
            1.443 + 0.956 * h,
            1.524 + h,
        ];
        for (i, bend) in trunk.spine.into_iter().enumerate() {
            own[WAIST + i] = Rigid::about(Vec3::Z * joints[i], bend).then(own[WAIST + i]);
        }
        let leg = |i: usize| {
            [0, 1]
                .map(limb)
                .iter()
                .any(|k| (k + THIGH..=k + TOE).contains(&i))
        };
        for i in WAIST..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !leg(i)) {
                j[i] = j[by].then(own[i]);
            }
        }

        for (i, leg) in legs.iter().enumerate() {
            let k = limb(i);
            if let Some(on) = &on {
                let bones = self.lay_leg(on, i, pelvis);
                j[k + THIGH..=k + FOOT].copy_from_slice(&bones);
                j[k + TOE] = j[k + FOOT].then(own[k + TOE]);
            } else {
                leg.solve(pelvis, &mut j[k..]);
            }
        }

        let front = flat(seat.front);
        let top = Top {
            height,
            front,
            edge: here(seat.at).truncate().dot(front) + seat.edge,
        };
        let knees = [0, 1].map(|i| j[limb(i) + THIGH].point(legs[i].knee));
        let knees = 0.5 * (knees[0] + knees[1]);
        frame.press = Flat::new(trunk.hips, knees, top).map(Press::Flat);

        self.lay_hands(j, &mut own, on.as_ref(), how);
        if how.asleep > 0. {
            let mut shut = *j;
            lids::settle(&mut shut, [0, 1].map(|i| self.eye(i)), 1.);
            for i in LID..BREATH {
                j[i] = j[i].between(shut[i], how.asleep.min(1.));
            }
        }
    }

    /// His hands find his thighs, and on the bed his belly.
    fn lay_hands(
        &self,
        j: &mut [Rigid; JOINTS],
        own: &mut [Rigid; JOINTS],
        on: Option<&Lying>,
        how: Posture,
    ) {
        let held = part(0.10, 0.52, how.down);
        let slides = Vec3::Z * (SLIDES * how.bow());
        let above = HOVER * (1. - part(0.62, 0.97, how.down));
        for i in [0, 1] {
            let k = limb(i);
            let s = Vec3::new(side(i), 1., 1.);
            let knee = Leg::new(side(i), self.stature).knee;
            let place = |by: Rigid, from: Vec3, [at, along, palm]: [Vec3; 3]| {
                let way = |v: Vec3| by.rotation * (v * s).normalize();
                [by.point(from + at * s), way(along), way(palm)]
            };
            let thigh = place(j[k + THIGH], knee - slides, ON_THIGH);
            let belly = place(j[WAIST], self.belt() + Vec3::Z * OTHER * i as f32, ON_BELLY);
            let folds = on.map_or(0., |on| on.folds(i));
            let [at, along, palm] = std::array::from_fn(|n| thigh[n].lerp(belly[n], folds));
            let along = along.normalize();
            let palm = palm.reject_from_normalized(along).normalize();
            let goal = [at - palm * above, along, palm];
            let mut arm = self.arm_to(i, j[k + CLAVICLE], LEANT, goal);
            if let Some(on) = on.filter(|_| i == 0) {
                arm = self.lean(on, j[k + CLAVICLE], arm);
            }
            for (n, bent) in (k + ARM..=k + HAND).zip(arm) {
                own[n] = own[n].between(bent, held);
                j[n] = j[n - 1].then(own[n]);
            }
            for n in finger(i, 0)..finger(i, 0) + 15 {
                if let Some(by) = carrier(n) {
                    j[n] = j[by].then(own[n]);
                }
            }
        }
    }
}
