//! Somebody climbs up to a seat that goes about with a cart or a boat, sits
//! there while it goes, and gets down again by the same way. Everything is in
//! the world, as the seat lies at that moment. The way up begins and ends in the
//! pose that standing alone gives him, and from there he sits down like on any
//! other seat (rest.rs).
use super::{
    Frame, Posture, Rigid, Seat, Walk,
    ride::way,
    skeleton::*,
    stride::side,
    work::{Grip, Hand, Trunk, part},
};
use glam::{Quat, Vec2, Vec3};

/// Seconds to climb up and sit down, and to get down again.
pub(crate) const UP: f32 = 3.9;
pub(crate) const DOWN: f32 = 3.2;
/// He stands up there after this share of the way, and sits down in the rest.
const STANDS: f32 = 0.70;
/// The middle of a sole lies so far before its ankle.
const SOLE: f32 = -0.05;
/// A foot in the air lets his hips rise so many metres higher for each share of
/// the way up.
const LETS_GO: f32 = 4.;
/// How deep he bows on the way, by pelvis, waist and chest, in radians.
const BOWS: [f32; 3] = [0.30, 0.16, 0.14];
/// The elbows of somebody who holds the reins or a rail, as the right shoulder
/// sees it.
const ELBOW: Vec3 = Vec3::new(-0.55, 0.45, -0.70);
/// The way that the reins run up through a left fist.
const RUNS: Vec3 = Vec3::new(-0.20, -0.42, 0.88);

/// A seat on something that goes about, and the way up to it.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Perch {
    /// Between his feet before he climbs up, and where he looks there.
    pub from: Vec3,
    pub faces: Vec2,
    /// Something half way up on which one of his feet finds a hold, and between
    /// his feet where he sits.
    pub step: Vec3,
    pub board: Vec3,
    /// On the seat, below the middle between his hips, where he looks from there
    /// and how far the seat goes on that way.
    pub seat: Vec3,
    pub ahead: Vec2,
    pub edge: f32,
    /// What he holds with his right and his left hand on the way up, and which
    /// way that runs, and how his hands lie on it.
    pub holds: [[Vec3; 2]; 2],
    pub grip: Grip,
}

/// How somebody on such a seat goes with it: how far he leans forward and to his
/// left, in radians.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct Lean {
    pub ahead: f32,
    pub left: f32,
}

fn yaw(way: Vec2) -> f32 {
    way.x.atan2(-way.y)
}

impl Perch {
    /// Which side of him the seat is on as he stands below it: he goes up with
    /// the foot first that is farther back.
    fn first(&self) -> usize {
        usize::from(self.ahead.perp_dot((self.from - self.board).truncate()) < 0.)
    }

    /// Where his eyes would be over the ground that he stands on, and where he
    /// is on the way from there to the seat.
    pub(crate) fn between(&self, up: f32) -> Vec3 {
        self.from
            .lerp(self.seat, part(0.1, STANDS + 0.1, up.clamp(0., 1.)))
    }
}

impl Walk {
    /// Takes a man who stands there to so much of the way up, from nothing to
    /// one. Only the joints of the frame count before that.
    pub(crate) fn boards(&self, frame: &mut Frame, perch: &Perch, up: f32, lean: Lean) {
        let up = up.clamp(0., 1.);
        if up < STANDS {
            return self.climbs(frame, perch, up / STANDS);
        }
        frame.root = perch.board;
        frame.facing = Some(Quat::from_rotation_z(yaw(perch.ahead)));
        let level = |v: Vec3| v.truncate().to_array();
        let seat = Seat {
            id: String::new(),
            house: String::new(),
            part: String::new(),
            sort: super::rest::Sort::Stool,
            at: perch.seat.to_array(),
            front: perch.ahead.to_array(),
            edge: perch.edge,
            feet: level(perch.board),
            sword: [level(perch.board); 2],
            bed: None,
        };
        let down = (up - STANDS) / (1. - STANDS);
        let how = Posture {
            down,
            ..Posture::default()
        };
        self.rest(frame, &seat, how);
        let share = part(0.4, 1., down);
        self.leans(
            frame,
            Lean {
                ahead: lean.ahead * share,
                left: lean.left * share,
            },
        );
    }

    fn climbs(&self, frame: &mut Frame, perch: &Perch, t: f32) {
        let h = self.stature;
        let stood = frame.joints;
        let mut own: [Rigid; JOINTS] = std::array::from_fn(|i| {
            carrier(i).map_or(stood[i], |by| stood[by].undo().then(stood[i]))
        });
        let ends = [perch.faces, perch.ahead].map(yaw);
        let round = (ends[1] - ends[0] + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU)
            - std::f32::consts::PI;
        let turn = |share: f32| Quat::from_rotation_z(ends[0] + round * share);
        let (from, step, board) = (perch.from, perch.step, perch.board);
        let out = (from - step).with_z(0.).normalize_or(Vec3::X);
        let goes = way(
            &[
                (0., from),
                (0.28, from.lerp(step, 0.22).with_z(from.z - 0.02)),
                (0.46, (step + 0.13 * out).with_z(step.z - 0.03)),
                (
                    0.62,
                    step.lerp(board, 0.5).with_z(0.4 * step.z + 0.6 * board.z),
                ),
                (0.80, board.with_z(board.z - 0.02)),
                (1., board),
            ],
            t,
        );
        let base = Rigid {
            rotation: turn(part(0.34, 0.80, t)),
            offset: goes,
        };

        // He bows over what he climbs.
        let bow = part(0.05, 0.35, t) * (1. - part(0.55, 0.92, t));
        let pitch = |z: f32, by: f32| Rigid::about(Vec3::Z * z, Quat::from_rotation_x(by * bow));
        let mut j = stood;
        j[PELVIS] = pitch(0.876 + 0.696 * h, BOWS[0]).then(stood[PELVIS]);
        own[WAIST] = pitch(0.965 + 0.69 * h, BOWS[1]).then(own[WAIST]);
        own[CHEST] = pitch(1.175 + 0.79 * h, BOWS[2]).then(own[CHEST]);
        let up = -0.45 * BOWS.iter().sum::<f32>();
        own[NECK] = pitch(1.443 + 0.956 * h, up).then(own[NECK]);
        own[HEAD] = pitch(1.524 + h, up).then(own[HEAD]);

        // Each foot stands until it is lifted, and comes down where it stays.
        let legs = [0, 1].map(|i| Leg::new(side(i), h));
        let first = perch.first();
        let mut feet = [Rigid::ID; 2];
        // Where one is in the air it holds his hips less and less.
        let mut free = [0.; 2];
        let since = |t: f32, [a, b]: [f32; 2]| LETS_GO * (t - a).min(b - t).max(0.);
        for i in [0, 1] {
            let sole = Vec3::new(legs[i].ankle.x, SOLE, self.sole_z);
            let foot = |root: Vec3, turn: Quat| {
                Rigid {
                    rotation: turn,
                    offset: root,
                }
                .then(stood[limb(i) + FOOT])
            };
            let [low, high] = [foot(from, turn(0.)), foot(board, turn(1.))];
            let [a, b] = [low, high].map(|it| it.point(sole));
            let air = |a: Vec3, b: Vec3, t: [f32; 2], clear: f32| {
                let middle = a.lerp(b, 0.4) + 0.05 * out;
                let middle = middle.with_z(a.z.max(b.z) + clear);
                let now = [t[0], 0.5 * (t[0] + t[1]), t[1]];
                let keys = [(now[0], a), (now[1], middle), (now[2], b)];
                move |t: f32| way(&keys, t.clamp(keys[0].0, keys[2].0))
            };
            let rises = |t: f32, [a, b]: [f32; 2]| {
                let t = ((t - a) / (b - a)).clamp(0., 1.);
                Quat::from_rotation_x(0.38 * (4. * t * (1. - t)).powi(2))
            };
            let (at, rotation) = if i == first {
                let (one, two) = ([0.06, 0.29], [0.62, 0.90]);
                let on = step;
                let (goes, on_again) = (air(a, on, one, 0.05), air(on, b, two, 0.10));
                free[i] = since(t, one).max(since(t, two));
                let at = if t < 0.45 { goes(t) } else { on_again(t) };
                let turned = low.rotation.slerp(high.rotation, part(two[0], two[1], t));
                (at, turned * rises(t, one) * rises(t, two))
            } else {
                let one = [0.32, 0.61];
                free[i] = since(t, one);
                let turned = low.rotation.slerp(high.rotation, part(one[0], one[1], t));
                (air(a, b, one, 0.12)(t), turned * rises(t, one))
            };
            let world = Rigid {
                rotation,
                offset: at - rotation * sole,
            };
            feet[i] = base.undo().then(world);
        }
        // His hips go no higher than the leg on which he stands lets them.
        let pelvis = j[PELVIS];
        let low = [0, 1].map(|i| legs[i].limit(pelvis, feet[i]) + free[i]);
        j[PELVIS].offset.z += low[0].min(low[1]).min(0.);
        for i in [0, 1] {
            if free[i] > 0. {
                feet[i].offset += legs[i].shortfall(j[PELVIS], feet[i]);
            }
        }
        let leg = |i: usize| {
            let mut all = [0, 1].map(limb).into_iter();
            all.any(|k| (k + THIGH..=k + TOE).contains(&i))
        };
        for i in WAIST..JOINTS {
            if let Some(by) = carrier(i).filter(|_| !leg(i)) {
                j[i] = j[by].then(own[i]);
            }
        }
        for (i, leg) in legs.iter().enumerate() {
            let k = limb(i);
            j[k + FOOT] = feet[i];
            j[k + TOE] = feet[i].then(own[k + TOE]);
            leg.solve(j[PELVIS], &mut j[k..]);
        }
        frame.joints = j;
        (frame.root, frame.facing, frame.press) = (base.offset, Some(base.rotation), None);

        // The hand farther back takes hold first and lets go first, and the other
        // one draws him up.
        let hands = [0, 1].map(|i| {
            let holds = if i == first {
                part(0.02, 0.22, t) * (1. - part(0.38, 0.54, t))
            } else {
                part(0.08, 0.30, t) * (1. - part(0.46, 0.64, t))
            };
            let [at, along] = perch.holds[i];
            self.on(frame, i, perch.grip, [at, along], holds)
        });
        self.work(frame, Trunk::default(), hands);
    }

    /// Hold something with this hand, as far as that has gone. The wrist stays in
    /// line with the forearm as well as it can.
    fn on(
        &self,
        frame: &Frame,
        i: usize,
        grip: Grip,
        [at, along]: [Vec3; 2],
        share: f32,
    ) -> Option<Hand> {
        let [at, along, palm] = self.easy(frame, i, grip, [at, along, ELBOW], Vec3::ZERO);
        (share > 0.).then_some(Hand {
            at,
            along,
            palm,
            elbow: ELBOW,
            grip,
            share,
        })
    }

    /// Waist, chest and head of somebody who sits go to one side or forward.
    /// Half of that the head takes back.
    pub(crate) fn leans(&self, frame: &mut Frame, lean: Lean) {
        if lean == Lean::default() {
            return;
        }
        let h = self.stature;
        let j = &mut frame.joints;
        let own: [Rigid; JOINTS] =
            std::array::from_fn(|i| carrier(i).map_or(j[i], |by| j[by].undo().then(j[i])));
        let by = |z: f32, share: f32| {
            let turn = Quat::from_rotation_x(share * lean.ahead)
                * Quat::from_rotation_y(share * lean.left);
            Rigid::about(Vec3::Z * z, turn)
        };
        let bent = [
            (WAIST, 0.965 + 0.69 * h, 0.5),
            (CHEST, 1.175 + 0.79 * h, 0.5),
            (NECK, 1.443 + 0.956 * h, -0.25),
            (HEAD, 1.524 + h, -0.25),
        ];
        let legs = [0, 1].map(|i| limb(i) + THIGH..=limb(i) + TOE);
        for i in WAIST..JOINTS {
            let Some(carried) = carrier(i).filter(|_| !legs.iter().any(|leg| leg.contains(&i)))
            else {
                continue;
            };
            let more = bent.iter().find(|it| it.0 == i);
            let more = more.map_or(Rigid::ID, |(_, z, share)| by(*z, *share));
            j[i] = j[carried].then(more.then(own[i]));
        }
    }

    /// His eyes shut, up to one.
    pub(crate) fn dozes(&self, frame: &mut Frame, share: f32) {
        if share <= 0. {
            return;
        }
        let mut shut = frame.joints;
        super::lids::settle(&mut shut, [0, 1].map(|i| self.eye(i)), 1.);
        let lids = frame.joints[LID..BREATH].iter_mut();
        for (lid, shut) in lids.zip(&shut[LID..BREATH]) {
            *lid = lid.between(*shut, share.min(1.));
        }
    }

    /// Somebody who sits holds a rail beside him with this hand.
    pub(crate) fn holds_on(&self, frame: &mut Frame, i: usize, rail: [Vec3; 2], share: f32) {
        let hand = self.on(frame, i, Grip::Rail(0.), rail, share);
        let hands = if i == 0 { [hand, None] } else { [None, hand] };
        self.work(frame, Trunk::default(), hands);
    }

    /// Somebody who sits has a rein in each hand. Returns where they leave his
    /// fists.
    pub(crate) fn drives(&self, frame: &mut Frame, at: [Vec3; 2], share: f32) -> [Vec3; 2] {
        let turn = frame.facing.unwrap_or(Quat::IDENTITY);
        let hands = [0, 1].map(|i| {
            let runs = turn * (RUNS * Vec3::new(side(i), 1., 1.)).normalize();
            self.on(frame, i, Grip::Rein, [at[i], runs], share)
        });
        self.work(frame, Trunk::default(), hands);
        [0, 1].map(|i| hands[i].map_or(at[i], |it| it.at + 0.045 * it.along))
    }

    /// Both fists of somebody who sits are at the end of an oar each. The oars run
    /// that way there, from the inside out.
    pub(crate) fn rows(&self, frame: &mut Frame, oars: [[Vec3; 2]; 2], share: f32) {
        let hands = [0, 1].map(|i| self.on(frame, i, Grip::Shaft, oars[i], share));
        self.work(frame, Trunk::default(), hands);
    }
}

#[cfg(test)]
mod tests;
