//! The way up and down again, and what each part of him does on it. Places
//! are those of the horse who stands square, so the saddle takes them along.
//! At nothing everything is as he stood, and at one it is as he sits.
use super::*;
use sway::Lean;

/// A smooth way through places at uneven times. It begins and ends at rest,
/// and nothing on it jolts.
pub(in crate::people) fn way<const N: usize>(keys: &[(f32, Vec3); N], t: f32) -> Vec3 {
    let gap = |i: usize| keys[i + 1].0 - keys[i].0;
    let rise = |i: usize| (keys[i + 1].1 - keys[i].1) / gap(i);
    // How fast it goes at each key, so that it bends evenly on both sides.
    let mut slope = [Vec3::ZERO; N];
    let mut share = [0f32; N];
    for i in 1..N - 1 {
        let [before, after] = [gap(i - 1).recip(), gap(i).recip()];
        let pull = 3. * (rise(i - 1) * before + rise(i) * after);
        let middle = 2. * (before + after) - before * share[i - 1];
        share[i] = after / middle;
        slope[i] = (pull - slope[i - 1] * before) / middle;
    }
    for i in (1..N - 1).rev() {
        let next = slope[i + 1];
        slope[i] -= next * share[i];
    }
    let i = (1..N - 1).find(|&i| t < keys[i].0).unwrap_or(N - 1) - 1;
    let u = ((t - keys[i].0) / gap(i)).clamp(0., 1.);
    let v = 1. - u;
    v * v * (1. + 2. * u) * keys[i].1
        + u * u * (1. + 2. * v) * keys[i + 1].1
        + u * v * gap(i) * (v * slope[i] - u * slope[i + 1])
}

fn degrees(yaw: f32, bend: f32, lean: f32) -> Vec3 {
    Vec3::new(yaw.to_radians(), bend.to_radians(), lean.to_radians())
}

/// From the ground he takes the saddle between his hands: the left one lies on
/// the outside of the front bow and the right one behind the rear bow, with
/// the thumbs up. Above it both are on the top of the front bow.
const FRONT: Vec3 = Vec3::new(0.125, -0.315, 1.340);
const REAR: Vec3 = Vec3::new(0.120, 0.170, 1.375);
const BOW: Vec3 = Vec3::new(0.070, -0.290, 1.398);
/// The left foot goes out so far while he stands in the stirrup.
const OUT: f32 = 0.05;
/// A wrist stays bent by so much when a hand lies otherwise than it would, in
/// radians.
const GIVES: f32 = 0.3;
/// Where his elbows would like to be meanwhile, as the right shoulder sees it.
const LOW: Vec3 = Vec3::new(-0.35, 0.20, -0.90);

/// From a wrist to what the hand holds, and how much of its length an arm may
/// need for the reins.
const PALM: f32 = 0.11;
const LOOSE: f32 = 0.97;

/// A foot that nothing holds hangs a little out of line with its shin, in
/// radians from how it stands on the ground.
const POINTS: f32 = 0.65;

/// Up and down again between nothing and one, at rest at both ends.
fn hump(t: f32) -> f32 {
    (4. * t * (1. - t)).powi(2)
}

pub(super) struct Stage<'a> {
    pub walk: &'a Walk,
    pub legs: [Leg; 2],
    /// How he stood beside the horse, and each joint of it in the one before.
    pub stands: &'a [Rigid; JOINTS],
    pub own: [Rigid; JOINTS],
    /// Takes a place of the square stance to where the saddle has it now.
    pub saddle: Rigid,
    /// How big the horse is, and where the seat and the reins are on him.
    pub size: f32,
    pub seat: Vec3,
    pub reins: [Vec3; 2],
    /// How far he lies forward because the horse runs, and back to stop her.
    pub leans: [f32; 2],
    /// How far he stood turned to his left from the way the horse looks.
    pub turned: f32,
    pub up: f32,
}

impl Stage<'_> {
    /// Pelvis, waist and chest.
    pub(super) fn trunk(&mut self, j: &mut [Rigid; JOINTS], sway: Lean) {
        let h = self.walk.stature;
        let up = self.up;
        let middle = self.legs[0].hip.with_x(0.);
        let stood = self.stands[PELVIS];
        let from = self.saddle.undo().point(stood.point(middle));

        // In the saddle he goes along with it, and stays upright above it.
        let rises = self.saddle.rotation * Vec3::Z;
        let (steep, lies) = (-rises.y.asin(), rises.x.asin());
        let Lean {
            ahead, left, light, ..
        } = sway;
        let [run, pull] = self.leans;
        let own = |i: usize| SITS[i] + run * RACES[i] + pull * STOPS[i];
        let sits = [
            own(0) + 0.7 * steep + 0.35 * ahead + 0.6 * light,
            own(1) + 0.3 * steep + 0.70 * ahead - 0.3 * light,
            own(2) + ahead,
        ];
        let leans = [0.8 * lies + 0.3 * left, 0.4 * lies + 0.7 * left, left];
        let rocks = -0.5 * SEATED * (sits[0] - own(0));
        let seat = self.seat + run * LIGHT + Vec3::new(0., rocks, SEATED + sway.over);

        let by = |x: f32, y: f32| self.size * Vec3::new(x, y, 0.);
        let low = |x, y, z: f32| by(x, y) + Vec3::Z * (from.z + z);
        let high = |x, y, z: f32| by(x, y) + Vec3::Z * (self.seat.z + z);
        let hips = way(
            &[
                (0., from),
                (0.20, low(0.62, 0.075, -0.015)),
                (0.30, low(0.56, 0.055, 0.03)),
                (0.42, high(0.44, 0.03, -0.143)),
                (0.53, high(0.32, -0.01, 0.157)),
                (0.64, high(0.30, -0.03, 0.217)),
                (0.76, high(0.16, -0.05, 0.222)),
                (0.88, high(0.046, -0.055, 0.096)),
                (1., seat),
            ],
            up,
        );
        let end = Vec3::new(0., sits[0], leans[0]);
        let turns = way(
            &[
                (0., Vec3::X * self.turned),
                (0.20, degrees(-58., 8., 0.)),
                (0.30, degrees(-58., 10., 0.)),
                (0.42, degrees(-52., 15., 4.)),
                (0.53, degrees(-42., 26., 10.)),
                (0.64, degrees(-35., 20., 26.)),
                (0.76, degrees(-6., 8., 27.)),
                (0.88, degrees(-2., 4., 3.)),
                (1., end),
            ],
            up,
        );
        let still = Quat::from_rotation_z(-self.turned) * stood.rotation;
        let settles = part(0., 0.3, up);
        let still = still.slerp(Quat::IDENTITY, settles);
        let turn = Quat::from_rotation_z(turns.x)
            * Quat::from_rotation_x(turns.y)
            * Quat::from_rotation_y(turns.z);
        let rotation = turn * still;
        let hips = self.saddle.point(hips);
        j[PELVIS] = Rigid {
            rotation,
            offset: hips - rotation * middle,
        };
        let spine = [0.965 + 0.69 * h, 1.175 + 0.79 * h];
        for (i, z, bends, last) in [
            (WAIST, spine[0], [5., 5., 9., 5.], 0),
            (CHEST, spine[1], [5., 5., 10., 5.], 1),
        ] {
            let end = Vec3::new(
                0.,
                sits[last + 1] - sits[last],
                leans[last + 1] - leans[last],
            );
            let [a, b, c, d] = bends;
            let bend = way(
                &[
                    (0., Vec3::ZERO),
                    (0.20, degrees(0., a, 0.)),
                    (0.42, degrees(0., b, -3.)),
                    (0.64, degrees(0., c, -15.)),
                    (0.86, degrees(0., d, -3.)),
                    (1., end),
                ],
                up,
            );
            // How he stood leaves him, only his breath stays.
            let own = self.own[i];
            let still = own.between(Rigid::ID, 0.85 * settles);
            self.own[i] = tilt(z, bend.y, bend.z).then(still);
            j[i] = j[i - 1].then(self.own[i]);
        }
        let holds = part(0.46, 0.62, up);
        if holds > 0. {
            let by = holds * self.reaches(j[PELVIS], spine);
            for (i, z) in [WAIST, CHEST].into_iter().zip(spine) {
                self.own[i] = tilt(z, by, 0.).then(self.own[i]);
                j[i] = j[i - 1].then(self.own[i]);
            }
        }
    }

    /// How far each hand has gone from the bows to the reins.
    fn takes(&self) -> [f32; 2] {
        [part(0.84, 0.97, self.up), part(0.87, 1., self.up)]
    }

    /// How far waist and chest bend each, so that no arm has to be straight
    /// on the front bow or with the reins in his hands.
    fn reaches(&self, pelvis: Rigid, spine: [f32; 2]) -> f32 {
        let [shoulder, elbow, wrist] = self.walk.right_arm();
        let long = LOOSE * (shoulder.distance(elbow) + elbow.distance(wrist) + PALM);
        let takes = self.takes();
        let far = |by: f32| {
            let [waist, chest] = [0, 1].map(|n| tilt(spine[n], by, 0.).then(self.own[WAIST + n]));
            let chest = pelvis.then(waist).then(chest);
            let arms = [0, 1].map(|i| {
                let out = Vec3::new(-side(i), 1., 1.);
                let from = chest
                    .then(self.own[limb(i) + CLAVICLE])
                    .point(shoulder * out);
                let s = Vec3::new(side(i), 1., 1.);
                let at = (self.size * BOW * s).lerp(self.reins[i], takes[i]);
                from.distance(self.saddle.point(at))
            });
            arms[0].max(arms[1]) - long
        };
        let (mut low, mut high) = (-0.3, 0.3);
        for _ in 0..12 {
            let half = 0.5 * (low + high);
            if far(half) > 0. {
                low = half
            } else {
                high = half
            }
        }
        // It comes softly.
        0.5 * (low + low.hypot(0.05))
    }

    /// His look stays as it was, seen from where he is turned now.
    pub(super) fn head(&mut self, j: &mut [Rigid; JOINTS]) {
        let h = self.walk.stature;
        let stood = Quat::from_rotation_z(-self.turned) * self.stands[HEAD].rotation;
        let looks = Quat::from_rotation_z(yaw(j[PELVIS].rotation)) * stood;
        let chest = j[CHEST].rotation.conjugate() * looks;
        let own = self.own[NECK].rotation * self.own[HEAD].rotation;
        let more = chest * own.conjugate();
        let (axis, angle) = more.to_axis_angle();
        let half = Quat::from_axis_angle(axis, 0.45 * angle.min(1.0));
        self.own[NECK] = Rigid::about(Vec3::Z * (1.443 + 0.956 * h), half).then(self.own[NECK]);
        let rest = Quat::from_axis_angle(axis, angle.min(1.0)) * own;
        let head = self.own[NECK].rotation.conjugate() * rest;
        let turn = head * self.own[HEAD].rotation.conjugate();
        self.own[HEAD] = Rigid::about(Vec3::Z * (1.524 + h), turn).then(self.own[HEAD]);
    }

    /// His shoulders come forward.
    pub(super) fn collars(&mut self) {
        let [first, last] = COMES;
        let by = first * part(0.05, 0.30, self.up) + (last - first) * part(0.82, 1., self.up);
        let joint = Vec3::Z * (1.362 + 0.92 * self.walk.stature);
        for i in 0..2 {
            let own = &mut self.own[limb(i) + CLAVICLE];
            *own = Rigid::about(joint, Quat::from_rotation_z(side(i) * by)).then(*own);
        }
    }

    /// The legs, and where each foot wants its stirrup.
    pub(super) fn feet(&self, j: &mut [Rigid; JOINTS]) -> [(Rigid, f32); 2] {
        let up = self.up;
        let saddle = self.saddle;
        std::array::from_fn(|i| {
            let (s, k, leg) = (side(i), limb(i), &self.legs[i]);
            let ball = Vec3::new(leg.ankle.x, -0.102, self.walk.sole_z);
            // How his foot lies in the stirrup while he sits.
            let turn_of =
                |out: f32| Quat::from_rotation_z(s * out) * Quat::from_rotation_y(-0.08 * s);
            let hip = self.seat + Vec3::new(leg.hip.x, 0., SEATED);
            let out = Vec3::new(s * self.size, 1., 1.);
            let ankle = hip + LONG * (leg.a + leg.b) * LEG.normalize() * out;
            let tread = ankle + turn_of(TOES) * (ball - leg.ankle);
            let place = |rotation: Quat, at: Vec3, by: Vec3| Rigid {
                rotation,
                offset: at - rotation * by,
            };
            let stood = saddle.undo().then(self.stands[k + FOOT]);
            let ahead = leg.ahead(self.stands[PELVIS], self.stands[k + FOOT]);
            let sits = Vec3::new(s * KNEES.sin(), -KNEES.cos(), 0.);
            let (mut at, turn, pole, lifts, most, holds, hangs);
            if i == 1 {
                // The left one goes into its stirrup from behind, and turns in it.
                let into = place(turn_of(-0.25), tread, ball);
                let [was, to] = [stood, into].map(|foot| foot.point(ball));
                at = way(
                    &[
                        (0.02, was),
                        (0.14, was.lerp(to, 0.35) + Vec3::new(0.03, 0.12, 0.10)),
                        (0.28, to),
                    ],
                    up.clamp(0.02, 0.28),
                );
                // The horse is too broad for a straight leg. The iron gives.
                at.x += OUT * hump(((up - 0.53) / 0.46).clamp(0., 1.));
                let out = -0.25 + (TOES + 0.25) * part(0.46, 0.84, up);
                turn = stood.rotation.slerp(turn_of(out), part(0.04, 0.27, up))
                    * Quat::from_rotation_x(0.25 * hump(part(0.02, 0.28, up)));
                pole = ahead
                    .lerp(Vec3::new(-0.15, -0.85, 0.5), part(0.02, 0.18, up))
                    .lerp(Vec3::new(-0.05, -1., 0.2), part(0.22, 0.40, up))
                    .lerp(sits, part(0.42, 0.88, up));
                (lifts, most) = (0., 1.1);
                holds = part(0.10, 0.28, up);
                hangs = 0.;
            } else {
                // The right one pushes off, goes over the croup and comes down.
                let to = place(turn_of(TOES), tread, ball);
                let by = |x, y, z| self.size * Vec3::new(x, y, z);
                at = way(
                    &[
                        (0.33, stood.point(ball)),
                        (0.42, by(0.53, 0.41, 0.28)),
                        (0.51, by(0.65, 0.58, 0.81)),
                        (0.60, by(0.39, 0.86, 1.28)),
                        (0.67, by(-0.03, 0.79, 1.49)),
                        (0.75, by(-0.36, 0.52, 1.30)),
                        (0.86, by(-0.50, -0.10, 0.78)),
                        (0.96, to.point(ball)),
                    ],
                    up.clamp(0.33, 0.96),
                );
                let back = Quat::from_rotation_z(-0.7) * Quat::from_rotation_x(1.2);
                let over = Quat::from_rotation_z(-0.6) * Quat::from_rotation_x(1.5);
                let down = Quat::from_rotation_z(-0.5) * Quat::from_rotation_x(0.5);
                turn = stood
                    .rotation
                    .slerp(back, part(0.31, 0.52, up))
                    .slerp(over, part(0.46, 0.66, up))
                    .slerp(down, part(0.64, 0.84, up))
                    .slerp(to.rotation, part(0.80, 0.97, up));
                let hips = saddle.rotation.conjugate() * j[PELVIS].rotation;
                pole = ahead
                    .lerp(hips * Vec3::new(-0.3, -1., 0.), part(0.05, 0.40, up))
                    .lerp(sits, part(0.72, 0.95, up));
                let pushes = 1. - part(0.36, 0.48, up);
                (lifts, most) = (0.8 * part(0.22, 0.36, up) * pushes, 1.1 * pushes);
                holds = part(0.84, 0.96, up);
                hangs = part(0.42, 0.54, up) * (1. - part(0.78, 0.92, up));
            }
            // The heel comes up over the toes when he pushes off, and wherever
            // his leg would be too short.
            let pelvis = j[PELVIS];
            let hip = pelvis.point(leg.hip);
            let toes = Vec3::new(leg.ankle.x, -0.135, self.walk.sole_z + 0.036);
            let long = 0.998 * (leg.a + leg.b);
            let stood = Quat::from_rotation_z(self.turned);
            let hinge = part(0.02, 0.25, up);
            let whole = |turn: Quat| {
                let flat = saddle.then(place(turn, at, ball));
                let heel = |by: f32| flat.then(Rigid::about(toes, Quat::from_rotation_x(by)));
                let far = |by: f32| heel(by).point(leg.ankle).distance(hip) - long;
                let (mut by, mut most) = (lifts, most);
                if far(by) > 0. && most > by {
                    for _ in 0..12 {
                        let half = 0.5 * (by + most);
                        if far(half) > 0. {
                            by = half
                        } else {
                            most = half
                        }
                    }
                    by = most;
                }
                let mut foot = heel(by);
                let mut toe = flat.then(self.own[k + TOE]);
                let ankle = foot.point(leg.ankle);
                let short = (hip - ankle) * (1. - long / ankle.distance(hip)).max(0.);
                foot.offset += short;
                toe.offset += short;
                let pole = saddle.rotation * pole;
                let [thigh, shin] = bones(leg, pelvis, foot, pole, (stood, hinge));
                [thigh, shin, foot, toe]
            };
            // In the air the foot follows its shin, and the shin in turn ends
            // where the foot has its ankle then.
            let mut turned = turn;
            let mut parts = whole(turn);
            if hangs > 0. {
                for _ in 0..5 {
                    let shin = saddle.rotation.conjugate() * parts[1].rotation;
                    turned = turn.slerp(shin * Quat::from_rotation_x(POINTS), hangs);
                    parts = whole(turned);
                }
            }
            for (joint, part) in [THIGH, SHIN, FOOT, TOE].into_iter().zip(parts) {
                j[k + joint] = part;
            }
            (place(turned, at, Vec3::ZERO), holds)
        })
    }

    /// Which way his hands are at this moment, and what they hold there: first
    /// the bows of the saddle, then the reins. They let go on the way from one
    /// to the next. Returns where the reins go through them.
    pub(super) fn hands(&self, frame: &mut Frame, home: Rigid) -> [Fist; 2] {
        let up = self.up;
        let takes = self.takes();
        let goes = [part(0.45, 0.62, up), part(0.34, 0.52, up)];
        let shuts = [part(0.05, 0.27, up), part(0., 0.28, up)];
        let first = [REAR, FRONT];
        let points = [Vec3::new(0.30, 0.10, 0.95), Vec3::new(0.40, 0., 0.92)];
        let turns = [Vec3::new(0.9, -0.45, 0.1), Vec3::new(-0.2, 0.95, 0.25)];
        let over = part(0.52, 0.78, up);
        let arcs = [0.11, 0.03];
        // Behind him as soon as the hands are below his shoulders.
        let elbow = LOW.lerp(ELBOW, part(0.36, 0.58, up));
        let saddle = home.then(self.saddle);
        let mut fists = [Fist {
            at: Vec3::ZERO,
            up: Vec3::Z,
        }; 2];
        for round in [Grip::Rail(0.), Grip::Rein, Grip::Open] {
            let hands = [0, 1].map(|i| {
                let s = Vec3::new(side(i), 1., 1.);
                let rein = self.reins[i];
                let lets = hump(goes[i]);
                let bows = first[i].lerp(BOW * s, goes[i]);
                let at = (self.size * bows).lerp(rein, takes[i]);
                let along = points[i]
                    .lerp(turns[i], goes[i])
                    .lerp(Vec3::new(-s.x, -0.1, 0.1), over)
                    .lerp(RUNS * s, takes[i]);
                let share = match round {
                    Grip::Rein => takes[i],
                    Grip::Open => 0.7 * lets,
                    _ => shuts[i],
                };
                let at = saddle.point(at + Vec3::Z * (arcs[i] * lets));
                let along = saddle.rotation * along.normalize();
                // From the ground each palm lies against its bow.
                let bow = saddle.rotation * [Vec3::NEG_Y, Vec3::Y][i];
                let lies = (1. - goes[i]) * bow;
                let way = [at, along, elbow];
                let [at, along, palm] = self.walk.easy(frame, i, round, way, lies);
                if matches!(round, Grip::Rein) {
                    fists[i] = Fist { at, up: along };
                }
                (share > 0.).then_some(Hand {
                    at,
                    along,
                    palm,
                    elbow,
                    grip: round,
                    share,
                })
            });
            self.walk.work(frame, Trunk::default(), hands);
        }
        fists
    }
}

/// Thigh and shin between the hip and a foot. The knee looks to `pole`. They
/// begin as walking has them in somebody who is turned like this. As far as
/// `hinge` says, each bone then turns about its own length until the knee
/// bends straight.
fn bones(
    leg: &Leg,
    pelvis: Rigid,
    foot: Rigid,
    pole: Vec3,
    (stood, hinge): (Quat, f32),
) -> [Rigid; 2] {
    let hip = pelvis.point(leg.hip);
    let ankle = foot.point(leg.ankle);
    let long = hip.distance(ankle).min(leg.a + leg.b - 1e-4);
    let axis = (ankle - hip).normalize();
    let along = (long * long + leg.a * leg.a - leg.b * leg.b) / (2. * long);
    let out = (leg.a * leg.a - along * along).max(0.).sqrt();
    let front = pole.reject_from_normalized(axis).normalize();
    let knee = hip + along * axis + out * front;
    let across = axis.cross(front);
    [
        (leg.hip, leg.knee, hip, knee),
        (leg.knee, leg.ankle, knee, ankle),
    ]
    .map(|(a, b, from, to)| {
        let [here, there] = [from, to].map(|p| stood.conjugate() * p);
        let plain = stood * bone(a, b, here, there).rotation;
        let turned = facing(to - from, across) * facing(b - a, Vec3::NEG_X).conjugate();
        let rotation = plain.slerp(turned, hinge);
        Rigid {
            rotation,
            offset: from - rotation * a,
        }
    })
}

impl Walk {
    /// How a hand lies round something: where, from the little finger to the
    /// thumb, and out of the palm. It goes on in line with its forearm, and
    /// stays so near that the arm does not have to be straight for it. It
    /// tilts on the thing where the wrist would bend too far. As far as `lies`
    /// is long the palm begins that way, so that it does not come out of
    /// another side from one picture to the next.
    pub(in crate::people) fn easy(
        &self,
        frame: &Frame,
        i: usize,
        grip: Grip,
        [at, along, elbow]: [Vec3; 3],
        lies: Vec3,
    ) -> [Vec3; 3] {
        let home = Rigid {
            rotation: frame.facing.unwrap_or(Quat::IDENTITY),
            offset: frame.root,
        };
        let flip = |v: Vec3| {
            if i == 1 {
                v * Vec3::new(-1., 1., 1.)
            } else {
                v
            }
        };
        let collar = seen(i, frame.joints[limb(i) + CLAVICLE]);
        let at = flip(home.undo().point(at));
        let mut along = flip(home.rotation.conjugate() * along).normalize();
        let pole = flip(frame.joints[CHEST].rotation * flip(elbow));
        let seat = grip.seat(self.stature);
        let [shoulder, joint, wrist] = self.right_arm();
        let long = shoulder.distance(joint) + joint.distance(wrist) + PALM;
        let from = collar.point(shoulder);
        let at = from + (at - from) * (LOOSE * long / at.distance(from)).min(1.);
        let own = (wrist - joint).normalize();
        let lies = flip(home.rotation.conjugate() * lies);
        let across = along.cross(at - from).normalize();
        let palm = (1. - lies.length()) * across + lies;
        let mut palm = palm.reject_from_normalized(along).normalize();
        for _ in 0..8 {
            let rotation = facing(along, palm) * seat.rotation.conjugate();
            let hand = Rigid {
                rotation,
                offset: at - rotation * seat.offset,
            };
            let goal = self.arm_at(collar, hand, pole)[1].rotation * own;
            let is = rotation * own;
            let [a, b] = [is, goal].map(|v| v.reject_from_normalized(along));
            let roll = a.cross(b).dot(along).atan2(a.dot(b));
            let roll = Quat::from_axis_angle(along, roll);
            let is = roll * is;
            let more = (is.angle_between(goal) - GIVES).max(0.);
            let tilt = Quat::from_axis_angle(is.cross(goal).normalize_or(Vec3::X), more);
            along = tilt * along;
            palm = tilt * roll * palm;
        }
        let [along, palm] = [along, palm].map(|v| home.rotation * flip(v));
        [home.point(flip(at)), along, palm]
    }
}
