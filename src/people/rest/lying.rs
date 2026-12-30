//! From the edge of the bed to his place on it, and back. He goes down over
//! his right arm while his legs come up one after the other, and ends on his
//! back. To get up he rises over his right elbow, lets his legs over the edge
//! and pushes himself up with that hand. This is another movement and not the
//! first one backwards. docs/engineering/lying-down.md has what was measured
//! on people.
//!
//! Every part has a line that it follows and a time from when to when. On its
//! line it speeds up and slows down once, as limbs of people do.
use super::{Trunk, part, seats::Bed};
use crate::people::{Rigid, Walk, skeleton::*, stride::side};
use glam::{Mat3, Quat, Vec3};
use std::f32::consts::FRAC_PI_2;

/// From the bed up to his hip joints when he lies on his side, on his back
/// and when he sits. In between he rolls over a body with these half axes.
const ROUND: Vec3 = Vec3::new(0.155, 0.115, 0.100);
/// On his back: how far pelvis, chest and head are off level, in radians.
const FLAT: [f32; 3] = [0.10, 0.08, -0.08];
/// How much more the waist bends than the chest: on the seat and there.
const HOLLOW: [f32; 2] = [0.05, 0.09];
/// His ankles there: over the bed, to the side, and how far down it as a
/// share of the length of a straight leg.
const HEEL: f32 = 0.068;
pub(super) const APART: f32 = 0.105;
pub(super) const LONG: f32 = 0.985;
/// Where the knee of his left leg points there, seen from the seat.
const KNEE: Vec3 = Vec3::new(0.30, 0.10, 1.);
/// The foot falls forward and out when nothing holds it, in radians, and
/// hangs by so much from a raised shin.
const LIMP: [f32; 2] = [0.45, 0.35];
const HANGS: f32 = 0.30;

/// From when to when a part moves, and what it passes between the edge and
/// his place. Places and ways are seen from the seat: along the bed to its
/// foot, away from its edge, and up.
struct Line<const N: usize>([f32; 2], &'static [[[f32; 3]; N]]);

/// One of the two movements. Both are written from the edge, at nothing, to
/// his place, at one.
struct Way {
    /// The middle between his hips, and how far that is over what they lie on.
    hips: Line<1>,
    /// Pelvis, chest and head: their way up, and the way they look.
    trunk: [Line<2>; 3],
    /// Right and left: the ankle, and where the knee points.
    legs: [Line<2>; 2],
    /// Right and left: from when to when the hand goes from his thigh to his
    /// belly.
    folds: [[f32; 2]; 2],
    /// From when to when his right hand comes to the bed, and leaves it.
    leans: [[f32; 2]; 2],
}

const DOWN: Way = Way {
    hips: Line([0.14, 0.88], &[[[-0.05, 0.13, 0.]]]),
    trunk: [
        Line([0.13, 0.83], &[[[-0.67, 0.28, 0.69], [0.30, -0.72, 0.62]]]),
        Line(
            [0.00, 0.85],
            &[
                [[-0.48, 0.06, 0.88], [0.05, -0.99, 0.10]],
                [[-0.80, 0.12, 0.58], [0.22, -0.76, 0.60]],
            ],
        ),
        Line(
            [0.04, 0.96],
            &[
                [[-0.18, -0.05, 0.98], [-0.18, -0.98, -0.10]],
                [[-0.42, 0.05, 0.90], [0.12, -0.93, 0.30]],
                [[-0.80, 0.05, 0.60], [0.45, -0.45, 0.75]],
            ],
        ),
    ],
    legs: [
        Line(
            [0.30, 0.86],
            &[
                [[0.20, -0.46, -0.06], [0.5, -0.8, 0.5]],
                [[0.54, -0.18, 0.18], [0.3, -0.5, 1.0]],
            ],
        ),
        Line(
            [0.14, 0.80],
            &[
                [[0.38, -0.40, -0.04], [0.5, -0.6, 0.8]],
                [[0.64, -0.06, 0.19], [0.3, -0.3, 1.0]],
            ],
        ),
    ],
    folds: [[0.30, 0.50], [0.26, 0.76]],
    leans: [[0.02, 0.24], [0.60, 0.94]],
};

const UP: Way = Way {
    hips: Line([0.04, 0.84], &[[[-0.05, 0.13, 0.]]]),
    trunk: [
        Line([0.04, 0.80], &[[[-0.70, 0.16, 0.69], [0.30, -0.72, 0.62]]]),
        Line(
            [0.07, 1.00],
            &[
                [[0.00, -0.41, 0.91], [0.12, -0.90, -0.41]],
                [[-0.38, -0.26, 0.89], [0.62, -0.78, 0.04]],
                [[-0.74, 0.00, 0.67], [0.58, -0.48, 0.65]],
            ],
        ),
        Line(
            [0.26, 1.00],
            &[
                [[-0.02, -0.06, 1.00], [0.06, -1.00, -0.06]],
                [[-0.28, -0.12, 0.95], [0.38, -0.92, -0.06]],
                [[-0.50, -0.04, 0.86], [0.52, -0.82, 0.26]],
                [[-0.56, 0.00, 0.83], [0.80, -0.20, 0.54]],
            ],
        ),
    ],
    legs: [
        Line(
            [0.14, 0.84],
            &[
                [[0.11, -0.42, -0.16], [0.4, -0.8, 0.5]],
                [[0.35, -0.41, -0.03], [0.4, -0.7, 0.7]],
                [[0.58, -0.14, 0.13], [0.3, -0.6, 0.9]],
            ],
        ),
        Line(
            [0.09, 0.78],
            &[
                [[0.42, -0.38, 0.00], [0.4, -0.7, 0.7]],
                [[0.64, -0.06, 0.17], [0.3, -0.5, 0.9]],
            ],
        ),
    ],
    folds: [[0.34, 0.60], [0.03, 0.34]],
    leans: [[0.08, 0.30], [0.62, 0.92]],
};

/// The hand that carries him on the bed: its wrist, the way its fingers point,
/// and where the elbow goes.
const LEANS: [Vec3; 3] = [
    Vec3::new(-0.37, -0.045, 0.040),
    Vec3::new(-0.20, -1., 0.),
    Vec3::new(-0.40, 1., -0.20),
];
/// Its fingers go down over the edge and its palm looks along the bed, the
/// first of both with a level forearm and the second with a steep one. So
/// neither the wrist nor the forearm has to turn as far as it can.
const DROOPS: [f32; 2] = [0.20, 1.10];
const PALMS: [f32; 2] = [0.90, 0.];
/// The joint of an elbow that lies on the bed is so far above it.
const ELBOW: f32 = 0.045;
/// How far this hand goes out of the straight way between the bed and his
/// thigh, and between the bed and his belly. It goes round its elbow.
const OVER: [[f32; 3]; 2] = [[0., 0., 0.07], [0.20, 0., 0.10]];

impl<const N: usize> Line<N> {
    /// Where the part is. The first `by` of its values say how long the line
    /// is between two points.
    fn at(&self, ends: [[Vec3; N]; 2], by: usize, laid: f32) -> [Vec3; N] {
        let Self([from, to], points) = self;
        let last = points.len() + 1;
        let key = |i: usize| match i {
            0 => ends[0],
            _ if i == last => ends[1],
            _ => points[i - 1].map(Vec3::from),
        };
        let long = |i: usize| {
            let [a, b] = [key(i), key(i + 1)];
            let far = |n: usize| a[n].distance_squared(b[n]);
            (0..by).map(far).sum::<f32>().sqrt().max(1e-4)
        };
        let mut gone = (0..last).map(long).sum::<f32>() * part(*from, *to, laid);
        let mut i = 0;
        while i + 1 < last && gone > long(i) {
            gone -= long(i);
            i += 1;
        }
        let far = long(i);
        let u = (gone / far).min(1.);
        let v = 1. - u;
        std::array::from_fn(|n| {
            let rise = |i: usize| (key(i + 1)[n] - key(i)[n]) / long(i);
            // Between two stretches the shorter one decides more.
            let slope = |i: usize| {
                let [before, after] = [long(i - 1), long(i)];
                (rise(i - 1) * after + rise(i) * before) / (before + after)
            };
            let [first, second] = match (i, i + 1 == last) {
                (0, true) => [rise(0); 2],
                (0, false) => [1.5 * rise(0) - 0.5 * slope(1), slope(1)],
                (_, true) => [slope(i), 1.5 * rise(i) - 0.5 * slope(i)],
                _ => [slope(i), slope(i + 1)],
            };
            v * v * (1. + 2. * u) * key(i)[n]
                + u * u * (1. + 2. * v) * key(i + 1)[n]
                + u * v * far * (v * first - u * second)
        })
    }
}

/// How high his hips are above the bed when he rests on it turned like this.
fn carried(pelvis: Quat) -> f32 {
    ((pelvis.conjugate() * Vec3::Z) * ROUND).length()
}

/// The turn of a part of his trunk, from its way up and the way it looks.
fn turned([up, front]: [Vec3; 2]) -> Quat {
    let up = up.normalize();
    let behind = -front.reject_from_normalized(up).normalize();
    Quat::from_mat3(&Mat3::from_cols(behind.cross(up), behind, up)).normalize()
}

/// The turn of a bone from here to there whose hinge points this way. X is the
/// hinge of the fitted knee.
fn hinged(bone: Vec3, way: Vec3, hinge: Vec3) -> Quat {
    let frame = |along: Vec3, hinge: Vec3| {
        let along = along.normalize();
        let hinge = hinge.reject_from_normalized(along).normalize();
        Mat3::from_cols(hinge, along, hinge.cross(along))
    };
    Quat::from_mat3(&(frame(way, hinge) * frame(bone, Vec3::X).transpose())).normalize()
}

/// His body somewhere on one of the ways, or between both.
#[derive(Clone, Copy)]
struct Body {
    hips: Vec3,
    trunk: [[Vec3; 2]; 3],
    legs: [[Vec3; 2]; 2],
    /// How far each foot is off the floor, and how far at its place on the
    /// bed.
    feet: [[f32; 2]; 2],
    /// How far each hand is from his thigh to his belly, and how much the right
    /// one leans on the bed instead.
    folds: [f32; 2],
    leans: f32,
}

impl Body {
    fn between(&self, other: &Self, t: f32) -> Self {
        let near = |a: [f32; 2], b: [f32; 2]| [0, 1].map(|n| a[n] + (b[n] - a[n]) * t);
        let ways = |a: [Vec3; 2], b: [Vec3; 2]| [0, 1].map(|n| a[n].lerp(b[n], t));
        Self {
            hips: self.hips.lerp(other.hips, t),
            trunk: [0, 1, 2].map(|i| ways(self.trunk[i], other.trunk[i])),
            legs: [0, 1].map(|i| ways(self.legs[i], other.legs[i])),
            feet: [0, 1].map(|i| near(self.feet[i], other.feet[i])),
            folds: near(self.folds, other.folds),
            leans: self.leans + (other.leans - self.leans) * t,
        }
    }
}

/// How his body is at the edge and at his place.
struct Ends {
    hips: [[Vec3; 1]; 2],
    trunk: [[[Vec3; 2]; 2]; 3],
    legs: [[[Vec3; 2]; 2]; 2],
}

impl Way {
    fn at(&self, laid: f32, ends: &Ends) -> Body {
        let share = |[from, to]: [f32; 2]| part(from, to, laid);
        Body {
            hips: self.hips.at(ends.hips, 1, laid)[0],
            trunk: [0, 1, 2].map(|i| self.trunk[i].at(ends.trunk[i], 2, laid)),
            legs: [0, 1].map(|i| self.legs[i].at(ends.legs[i], 1, laid)),
            feet: [0, 1].map(|i| {
                let [from, to] = self.legs[i].0;
                [share([from, from + 0.2]), share([to - 0.4, to])]
            }),
            folds: self.folds.map(share),
            leans: share(self.leans[0]) * (1. - share(self.leans[1])),
        }
    }
}

/// A man on the bed, with the seat seen from where he stands.
pub(super) struct Lying {
    seat: Rigid,
    body: Body,
    planted: [Rigid; 2],
    hollow: f32,
}

impl Lying {
    /// `laid` goes from the edge to his place, and `rises` from the way down
    /// to the way up. His hips at his place are seen from the seat.
    pub fn new(
        walk: &Walk,
        [seat, planted @ ..]: [Rigid; 3],
        (bed, hips): (&Bed, Vec3),
        sits: Trunk,
        [laid, rises]: [f32; 2],
    ) -> Self {
        let see = seat.undo();
        let legs = [0, 1].map(|i| Leg::new(side(i), walk.stature));
        let held = |turn: Quat| [turn * Vec3::Z, turn * Vec3::NEG_Y];
        let [waist, chest, neck, head] = sits.spine;
        let sat = see.rotation * sits.pelvis;
        let up = sat * waist * chest;
        let sat = [sat, up, up * neck * head];
        let flat = FLAT
            .map(|off| Quat::from_rotation_z(FRAC_PI_2) * Quat::from_rotation_x(off - FRAC_PI_2));
        let at = see.point(sits.hips);
        let ends = Ends {
            hips: [
                [at.with_z(at.z - carried(sat[0]))],
                [hips.with_z(hips.z + ROUND.y - carried(flat[0]))],
            ],
            trunk: [0, 1, 2].map(|i| [held(sat[i]), held(flat[i])]),
            legs: [0, 1].map(|i| {
                let foot = see.then(planted[i]);
                let ahead = legs[i].ahead(Rigid::turned(sat[0]), foot);
                let long = LONG * (legs[i].a + legs[i].b);
                let heel = bed.heels[i] - bed.hips[2] + hips.z + HEEL;
                let ankle = (hips + Vec3::new(long, APART * side(i), 0.)).with_z(heel);
                [
                    [foot.point(legs[i].ankle), ahead],
                    [ankle, KNEE * Vec3::new(1., side(i), 1.)],
                ]
            }),
        };
        let body = match rises {
            0. => DOWN.at(laid, &ends),
            1. => UP.at(laid, &ends),
            t => DOWN.at(laid, &ends).between(&UP.at(laid, &ends), t),
        };
        Self {
            seat,
            body,
            planted,
            hollow: HOLLOW[0] + (HOLLOW[1] - HOLLOW[0]) * laid,
        }
    }

    pub fn trunk(&self) -> Trunk {
        let [pelvis, chest, head] = self.body.trunk.map(turned);
        let hips = self.body.hips + Vec3::Z * carried(pelvis);
        // Both joints of the back bend alike, and both of the neck.
        let split = |from: Quat, to: Quat, hollow: f32| {
            let all = from.conjugate() * to;
            let first = Quat::IDENTITY.slerp(all, 0.5) * Quat::from_rotation_x(hollow);
            [first, first.conjugate() * all]
        };
        let [waist, breast] = split(pelvis, chest, self.hollow);
        let [neck, skull] = split(chest, head, 0.);
        Trunk {
            hips: self.seat.point(hips),
            pelvis: self.seat.rotation * pelvis,
            spine: [waist, breast, neck, skull],
        }
    }

    /// How far a hand is from his thigh to his belly.
    pub fn folds(&self, i: usize) -> f32 {
        self.body.folds[i]
    }
}

impl Rigid {
    fn turned(rotation: Quat) -> Self {
        Self {
            rotation,
            offset: Vec3::ZERO,
        }
    }
}

impl Walk {
    /// Thigh, shin and foot of a leg that comes onto the bed.
    pub(super) fn lay_leg(&self, on: &Lying, i: usize, pelvis: Rigid) -> [Rigid; 3] {
        let leg = Leg::new(side(i), self.stature);
        let [ankle, knee] = on.body.legs[i];
        let [off, there] = on.body.feet[i];
        // Clear the floor before the toe drops and the leg swings sideways.
        let ankle = ankle + Vec3::Z * (0.06 * off * (1. - off));
        let hip = pelvis.point(leg.hip);
        let way = (on.seat.point(ankle) - hip).clamp_length_max(LONG * (leg.a + leg.b));
        let mut simple = [on.planted[i]; 8];
        simple[FOOT] = Rigid::moved(hip + way - leg.ankle);
        let ahead = leg.ahead(pelvis, on.planted[i]);
        let ahead = ahead
            .normalize()
            .lerp((on.seat.rotation * knee).normalize(), off);
        leg.bend(pelvis, &mut simple, ahead);

        // The knee is a hinge, whichever way he lies.
        let joints = [
            hip,
            simple[SHIN].point(leg.knee),
            simple[SHIN].point(leg.ankle),
        ];
        let axis = (joints[2] - joints[0]).normalize();
        let hinge = ahead.reject_from_normalized(axis).cross(axis);
        let own = [leg.hip, leg.knee, leg.ankle];
        let bone = |n: usize| {
            let rotation = hinged(own[n + 1] - own[n], joints[n + 1] - joints[n], hinge);
            let offset = joints[n] - rotation * own[n];
            simple[THIGH + n].between(Rigid { rotation, offset }, off)
        };
        let [thigh, shin] = [bone(0), bone(1)];

        let hangs = shin.rotation * Quat::from_rotation_x(HANGS);
        let limp = on.seat.rotation
            * Quat::from_rotation_z(FRAC_PI_2)
            * Quat::from_rotation_x(LIMP[0] - FRAC_PI_2)
            * Quat::from_rotation_z(LIMP[1] * side(i));
        let rotation = on.planted[i]
            .rotation
            .slerp(hangs, off * off)
            .slerp(limp, there);
        let foot = Rigid {
            rotation,
            offset: shin.point(leg.ankle) - rotation * leg.ankle,
        };
        [thigh, shin, foot]
    }

    /// Upper arm, forearm and hand of his right arm, which carries him on the
    /// bed or is on its way there from where it lies otherwise, each as the one
    /// that carries it sees it.
    pub(super) fn lean(&self, on: &Lying, collar: Rigid, lies: [Rigid; 3]) -> [Rigid; 3] {
        let share = on.body.leans;
        if share <= 0. {
            return lies;
        }
        let way = |v: Vec3| on.seat.rotation * v;
        let bind = self.arm_bind(0);
        let own = self.right_arm();
        let bones = [own[0].distance(own[1]), own[1].distance(own[2])];
        let mut by = collar;
        let free = lies.map(|bone| {
            by = by.then(bone);
            by.then(bind.undo())
        });
        let shoulder = collar.point(own[0]);

        // How it would be if it did nothing but carry him.
        let [at, fingers, pole] = LEANS;
        let wrist = on.seat.point(at) - shoulder;
        let wrist = shoulder + stretched(wrist, bones[0] + bones[1]);
        let least = on.seat.offset.z + ELBOW;
        let elbow = propped([shoulder, wrist], bones, way(pole), least);
        let steep = ((elbow.z - wrist.z) / bones[1]).clamp(0., 1.);
        let by = |[level, up]: [f32; 2]| level + (up - level) * steep;
        let palm = Vec3::new(by(PALMS), 0.35, -1.);
        let fingers = fingers + Vec3::NEG_Z * by(DROOPS);
        let there = self.hand_with(wrist, way(fingers), way(palm));

        // Elbow and wrist go there on their own, at the ends of their bones.
        let [thigh, belly] = OVER.map(Vec3::from);
        let around = thigh.lerp(belly, on.body.folds[0]) * (4. * share * (1. - share));
        let bent = free[0].point(own[1]);
        let out = bent.lerp(elbow, share) - shoulder;
        let now = shoulder + out.normalize() * bones[0];
        let out = free[2].point(own[2]).lerp(wrist, share) + way(around) - now;
        let hold = |rotation: Quat, wrist: Vec3| Rigid {
            rotation,
            offset: wrist - rotation * own[2],
        };
        let hand = hold(
            free[2].rotation.slerp(there.rotation, share),
            now + out.normalize() * bones[1],
        );
        let solve = |hand, elbow| self.arm_at(collar, hand, elbow - shoulder);
        let [first, last, mut arm] = [solve(free[2], bent), solve(there, elbow), solve(hand, now)];
        // The bones roll as they did where he took the arm from, and the wrist
        // bends from the one hold to the other.
        for n in [0, 1] {
            let roll = first[n].rotation.conjugate() * free[n].rotation;
            let end = arm[n].point(own[n]);
            arm[n].rotation *= roll.slerp(Quat::IDENTITY, share);
            arm[n].offset = end - arm[n].rotation * own[n];
        }
        let bend = |arm: &[Rigid; 3]| arm[1].rotation.conjugate() * arm[2].rotation;
        arm[2] = hold(
            arm[1].rotation * bend(&free).slerp(bend(&last), share),
            arm[2].point(own[2]),
        );
        let mut by = collar;
        arm.map(|bone| {
            let bone = bone.then(bind);
            let own = by.undo().then(bone);
            by = bone;
            own
        })
    }
}

/// The way from his shoulder to a place on the bed, as far as an arm of this
/// length comes. The last bit of it takes ever longer, so that the elbow does
/// not snap straight. The hand leaves the bed instead, or is not there yet.
fn stretched(way: Vec3, arm: f32) -> Vec3 {
    let [near, rest] = [0.93 * arm, 0.06 * arm];
    let more = (way.length() - near).max(0.) / rest;
    way.normalize() * (way.length().min(near) + rest * (1. - (-more).exp()))
}

/// The elbow between a shoulder and a wrist that stay where they are. It goes
/// towards the pole, but rests on the bed and not in it.
fn propped([from, to]: [Vec3; 2], [u, f]: [f32; 2], pole: Vec3, least: f32) -> Vec3 {
    let far = from.distance(to).clamp((u - f).abs() + 1e-3, u + f - 1e-3);
    let ahead = (to - from).normalize();
    let along = (far * far + u * u - f * f) / (2. * far);
    let out = (u * u - along * along).max(1e-8).sqrt();
    let middle = from + ahead * along;
    let pole = pole.reject_from_normalized(ahead).normalize();
    let up = Vec3::Z.reject_from_normalized(ahead);
    let (steep, up) = (up.length(), up.normalize());
    let need = ((least - middle.z) / (out * steep)).min(1.);
    if pole.dot(up) >= need {
        return middle + pole * out;
    }
    let across = pole.reject_from_normalized(up).normalize();
    middle + (up * need + across * (1. - need * need).sqrt()) * out
}
