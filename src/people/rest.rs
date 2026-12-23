//! Sitting, lying and sleeping. The pose is made from the one that standing
//! alone gives him. His feet stay where they are while he lowers himself, his
//! weight stays over them until the seat is near, and getting up is the same
//! way back. The same posture always gives the same man.
use super::{Frame, Rigid, Walk, lids, skeleton::*, stride::side};
use glam::{Quat, Vec2, Vec3};
use std::f32::consts::FRAC_PI_2;

mod press;
mod seats;
#[cfg(test)]
mod tests;
pub(crate) use press::Press;
use press::{Flat, Top};
pub(crate) use seats::{Seat, seats};

/// How far he has gone, each from nothing to one.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Posture {
    /// From his feet to the seat.
    pub down: f32,
    /// From the edge of the bed to lying on his back.
    pub laid: f32,
    /// From awake to asleep.
    pub asleep: f32,
}

/// From the surface up to his hip joints, while he sits and on his back.
const SEATED: f32 = 0.100;
const LAIN: f32 = 0.115;
/// How far pelvis, waist and chest each bend forward, in radians: on the
/// seat, on his back, on the way to the seat and on the way to the bed.
const SITS: [f32; 3] = [-0.20, 0.22, 0.12];
const LIES: [f32; 3] = [0.10 - FRAC_PI_2, 0.08, -0.10];
const BOWS: [f32; 3] = [0.53, 0.29, 0.23];
const CURLS: [f32; 3] = [0., 0.08, 0.08];
/// The same for neck and head each, on the pillow and as a share of a bow.
const NODS: [f32; 2] = [-0.08, -0.30];
/// The share of the way down after which the seat carries him.
const TOUCHES: f32 = 0.72;
/// His knees go forward by this much more on the way, in radians of the shin.
const KNEES: f32 = 0.31;
/// His ankles on the bed, over the surface, to the side and as a share of the
/// length of a straight leg. On the way they rise above that.
const HEEL: f32 = 0.068;
const APART: f32 = 0.105;
const LONG: f32 = 0.985;
const LIFT: f32 = 0.10;
/// Where the knee of his left leg points on the bed.
const DRAWN_UP: Vec3 = Vec3::new(0.10, -0.30, 1.);
/// The foot falls forward and out when nothing holds it, in radians.
const LIMP: [f32; 2] = [0.45, 0.35];
/// The left palm on the thigh, seen from the knee, and then seen from the waist,
/// free before his ribs while he swings his legs, and on the belly: where it is,
/// where its fingers point and which way it looks.
const ON_THIGH: [Vec3; 3] = [
    Vec3::new(0.055, -0.065, 0.090),
    Vec3::new(-0.15, 0., -1.),
    Vec3::new(-0.90, 1., 0.),
];
const FREE: [Vec3; 3] = [
    Vec3::new(0.180, -0.260, 0.240),
    Vec3::new(-0.45, -0.80, 0.30),
    Vec3::new(-0.85, 0.25, -0.35),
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

    /// How far he has got from the edge of the bed to his place on it.
    fn moved(self) -> f32 {
        part(0.10, 0.70, self.laid)
    }

    /// How far pelvis, waist and chest bend forward now.
    fn bends(self) -> [f32; 3] {
        let bow = self.bow();
        let sit = part(0.3, 1., self.down);
        let back = part(0.02, 0.95, self.laid);
        let curl = part(0.05, 0.45, self.laid) * (1. - part(0.5, 1., self.laid));
        std::array::from_fn(|i| {
            let still = SITS[i] + (LIES[i] - SITS[i]) * back;
            BOWS[i] * bow + still * sit + CURLS[i] * curl
        })
    }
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
        let mut hips = Vec3::new(
            from.x + (sat.x - from.x) * sunk,
            foot.y - legs[0].b * shin.sin() + legs[0].a * thigh.sin(),
            foot.z + legs[0].b * shin.cos() + legs[0].a * thigh.cos(),
        );
        // On the edge of the bed he turns and lies back.
        let mut height = here(seat.at).z;
        let bed = seat.bed.filter(|_| how.laid > 0.);
        let way = bed.map_or(0., |bed| Vec2::NEG_Y.angle_to(-flat(bed.head)));
        if let Some(bed) = bed {
            let lies = here(bed.hips) + Vec3::Z * LAIN;
            hips += (lies - sat) * how.moved();
            height += (bed.hips[2] - seat.at[2]) * how.moved();
        }

        let bends = how.bends();
        let pitch = Quat::from_rotation_x;
        let turn = Quat::from_rotation_z(way * part(0.10, 0.62, how.laid));
        let rotation = turn * pitch(bends[0]) * stood.rotation.slerp(Quat::IDENTITY, sunk);
        let pelvis = Rigid {
            rotation,
            offset: hips - rotation * middle,
        };
        j[PELVIS] = pelvis;
        // Whoever sleeps looks at nothing and holds nothing.
        for i in [WAIST, CHEST, NECK, HEAD, EYE, EYE + 1] {
            own[i] = own[i].between(Rigid::ID, how.asleep);
        }
        let bow = (bends[0] + bends[1] + bends[2]).max(0.) * (1. - part(0.1, 0.6, how.laid));
        let nod = NODS[0] * part(0.45, 1., how.laid) + NODS[1] * bow;
        for (i, z, bend) in [
            (WAIST, 0.965 + 0.69 * h, bends[1]),
            (CHEST, 1.175 + 0.79 * h, bends[2]),
            (NECK, 1.443 + 0.956 * h, nod),
            (HEAD, 1.524 + h, nod),
        ] {
            own[i] = Rigid::about(Vec3::Z * z, pitch(bend)).then(own[i]);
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

        for i in [0, 1] {
            let k = limb(i);
            let mut ahead = legs[i].ahead(pelvis, planted[i]);
            if let Some(bed) = bed {
                // The leg on the side of the bed goes first.
                let late = if (i == 1) == (way > 0.) { 0. } else { 0.10 };
                let t = ((how.laid - late) / 0.90).clamp(0., 1.);
                let start = ankles[i] - sat;
                let reach = part(0., 0.72, t);
                let raised = part(0., 0.45, t);
                let x = start.x + (APART * side(i) - start.x) * reach;
                let y = start.y - (LONG * (legs[i].a + legs[i].b) + start.y) * reach;
                let top = bed.heels[i] - frame.root.z + HEEL;
                let mut to = hips + turn * Vec3::new(x, y, 0.);
                to.z = ankles[i].z + (top - ankles[i].z + LIFT * (1. - part(0.45, 1., t))) * raised;
                let limp = pitch(LIMP[0] - FRAC_PI_2) * Quat::from_rotation_z(LIMP[1] * side(i));
                let rotation = turn * planted[i].rotation.slerp(limp, reach);
                j[k + FOOT] = Rigid {
                    rotation,
                    offset: to - rotation * legs[i].ankle,
                };
                j[k + TOE] = j[k + FOOT].then(own[k + TOE]);
                let up = turn * (DRAWN_UP * Vec3::new(side(i), 1., 1.)).normalize();
                ahead = ahead.lerp(up, part(0., 0.4, t));
            }
            // The knees turn with him, or he would lie there with wrung legs.
            let turned = Rigid {
                rotation: turn,
                offset: Vec3::ZERO,
            };
            let back = turned.undo();
            let mut leg: [Rigid; 8] = std::array::from_fn(|n| back.then(j[k + n]));
            legs[i].bend(back.then(pelvis), &mut leg, back.rotation * ahead);
            for n in [THIGH, SHIN] {
                j[k + n] = turned.then(leg[n]);
            }
        }

        let front = flat(seat.front);
        let top = Top {
            height,
            front,
            edge: here(seat.at).truncate().dot(front) + seat.edge,
        };
        let knees = [0, 1].map(|i| j[limb(i) + THIGH].point(legs[i].knee));
        frame.press = Flat::new(hips, 0.5 * (knees[0] + knees[1]), top).map(Press::Flat);

        self.lay_hands(j, &mut own, &legs, how);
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
        legs: &[Leg; 2],
        how: Posture,
    ) {
        let held = part(0.10, 0.52, how.down);
        let leaves = part(0., 0.18, how.laid);
        let folds = part(0.5, 0.95, how.laid);
        let slides = Vec3::Z * (SLIDES * how.bow());
        let above = HOVER * (1. - part(0.62, 0.97, how.down));
        for i in [0, 1] {
            let k = limb(i);
            let s = Vec3::new(side(i), 1., 1.);
            let place = |by: Rigid, from: Vec3, [at, along, palm]: [Vec3; 3]| {
                let way = |v: Vec3| by.rotation * (v * s).normalize();
                [by.point(from + at * s), way(along), way(palm)]
            };
            let thigh = place(j[k + THIGH], legs[i].knee - slides, ON_THIGH);
            let waist = Vec3::Z * (0.965 + 0.69 * self.stature);
            let free = place(j[WAIST], waist, FREE);
            let belly = place(j[WAIST], waist + Vec3::Z * OTHER * i as f32, ON_BELLY);
            let [at, along, palm] =
                std::array::from_fn(|n| thigh[n].lerp(free[n], leaves).lerp(belly[n], folds));
            let along = along.normalize();
            let palm = palm.reject_from_normalized(along).normalize();
            let goal = [at - palm * above, along, palm];
            let arm = self.arm_to(i, j[k + CLAVICLE], LEANT, goal);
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
