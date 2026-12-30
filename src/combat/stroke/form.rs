//! How a stroke goes: where he draws each joint of his arm back to, where it
//! runs out, and when it sets off. Every joint goes its way with the least
//! jerk, and each one farther out sets off a little after the one before it:
//! hips and trunk, shoulder, elbow, forearm, wrist. People throw and strike
//! in this order.
mod tables;

use super::{Angles, SHOULDER, ease};
use crate::people::Guard;
use glam::{Mat3, Quat, Vec2, Vec3};

/// How far a cut may turn about the shoulder to meet what he aims at, in
/// radians: to either side, down and up.
const ASIDE: f32 = 0.34;
const DOWN: f32 = 0.62;
const UP: f32 = 0.36;
/// Where every stroke passes in front of him if he aims at nothing, in the
/// frame of a guard.
pub(super) const PLACE: Vec3 = Vec3::new(0., -1.08, 1.27);
/// How much farther away that is with a blade for two hands.
pub(in super::super) const FARTHER: f32 = 0.14;
/// How much farther he turns to his right with both hands on the sword, to
/// bring it back for a cut that rises from there, in radians.
const LOW: f32 = 0.42;
/// How much of the turn, the lean and the way of the hips in a full swing a
/// quick cut with one hand has. With both hands on the sword it would push a
/// cut that rises off its line.
const TRUNK: f32 = 0.45;

fn place(both: bool) -> Vec3 {
    PLACE - Vec3::Y * if both { FARTHER } else { 0. }
}

fn map(f: impl Fn(usize) -> f32) -> Angles {
    std::array::from_fn(f)
}

/// The way with the least jerk from rest to rest, and one that leads out and
/// back again in the same time.
fn smooth(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * t * (10. + t * (6. * t - 15.))
}

fn bulge(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    16. * (t * (1. - t)).powi(2)
}

/// Something between a quick cut and a full swing.
pub(super) fn mix(a: f32, b: f32, wind: f32) -> f32 {
    a + (b - a) * wind
}

/// Seconds in which he stops an arm that moves another way than he means.
const RUNS_ON: f32 = 0.22;

/// Where an arm is, how fast its joints move and how fast that grows.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Motion {
    pub place: Angles,
    pub pace: Angles,
    pub gain: Angles,
}

/// Radians a second in a second that an arm carries over into the next way.
const GAIN: f32 = 150.;

impl Motion {
    /// The arm has come to this place in so many seconds.
    pub fn goes_on(&self, to: Angles, dt: f32) -> Self {
        let pace = map(|k| (to[k] - self.place[k]) / dt);
        Self {
            place: to,
            pace,
            gain: map(|k| ((pace[k] - self.pace[k]) / dt).clamp(-GAIN, GAIN)),
        }
    }
}

/// What is left of a way to where he means to be. It begins where the arm is
/// and just as that moves, and has the least jerk that such a way can have.
/// People go over into another reach like this when the mark moves.
#[derive(Clone, Copy, Debug)]
pub(super) struct Glide {
    off: Angles,
    from: Motion,
    long: f32,
    t: f32,
}

impl Glide {
    /// From this movement to rest at a goal, in so many seconds.
    pub fn new(from: Motion, goal: Angles, long: f32) -> Self {
        Self {
            off: map(|k| from.place[k] - goal[k]),
            from,
            long: long.max(1e-3),
            t: 0.,
        }
    }

    pub fn go_on(&mut self, dt: f32) {
        self.t += dt;
    }

    pub fn left(&self) -> Angles {
        let part = |long: f32| (self.t / long).min(1.);
        // On a long way he does not run on for longer than on a short one.
        let long = self.long.min(RUNS_ON);
        let t = part(long);
        let pace = (t - 6. * t.powi(3) + 8. * t.powi(4) - 3. * t.powi(5)) * long;
        let gain = 0.5 * t * t * (1. - t).powi(3) * long * long;
        let off = 1. - smooth(part(self.long));
        map(|k| self.off[k] * off + self.from.pace[k] * pace + self.from.gain[k] * gain)
    }
}

/// The farthest that any joint has to go from one arm to another.
pub(super) fn way(a: Angles, b: Angles) -> f32 {
    (0..7).map(|k| (a[k] - b[k]).abs()).fold(0., f32::max)
}

/// One stroke on his own screen: where the blade goes, how far he has wound
/// up for it from a quick cut to a full swing, and how far his sword is from
/// the first one to the heavy one that strokes were found for.
#[derive(Clone, Copy, Debug)]
pub(super) struct Line {
    pub dir: Vec2,
    pub wind: f32,
    pub heft: f32,
    /// He has both hands on it.
    pub both: bool,
}

/// One stroke by its figures: the arm drawn back and run out, how far each
/// joint leaves the straight way between them, when shoulder, elbow, forearm
/// and wrist set off, how many seconds it takes, and when his trunk has
/// turned. Times are shares of the whole.
pub(super) const FIGURES: usize = 27;
/// So many of them say how the arm goes.
const ARM: usize = 25;
pub(super) type Row = [f32; FIGURES];

#[derive(Clone, Copy, Debug)]
pub(super) struct Form {
    pub drawn: Angles,
    pub end: Angles,
    pub by: Angles,
    pub sets: [f32; 4],
    pub time: f32,
    pub lead: f32,
}

impl From<Row> for Form {
    fn from(v: Row) -> Self {
        Self {
            drawn: map(|k| v[k]),
            end: map(|k| v[7 + k]),
            by: map(|k| v[14 + k]),
            sets: std::array::from_fn(|k| v[21 + k]),
            time: v[25],
            lead: v[26],
        }
    }
}

/// The figures of one of the sixteen directions.
fn figures(i: usize, line: Line, wind: f32) -> Row {
    let i = i % 16;
    let heft = line.heft;
    // Halfway between two swords the arm does not go halfway between two
    // strokes. It takes the nearer one, and only the time lies between them.
    let level = |[light, heavy]: [&[Row; 16]; 2]| -> Row {
        std::array::from_fn(|k| {
            let heft = if k < ARM { heft.round() } else { heft };
            mix(light[i][k], heavy[i][k], heft)
        })
    };
    let quick = if line.both {
        tables::LONG_QUICK[i]
    } else {
        level([&tables::QUICK, &tables::HEAVY_QUICK])
    };
    if wind <= 0. {
        return quick;
    }
    let full = if line.both {
        tables::LONG_FULL[i]
    } else {
        level([&tables::FULL, &tables::HEAVY_FULL])
    };
    std::array::from_fn(|k| mix(quick[k], full[k], wind))
}

/// The row before this direction and how far it is to the next one.
fn row(dir: Vec2) -> (usize, f32) {
    let turns = dir.to_angle().rem_euclid(std::f32::consts::TAU) / std::f32::consts::TAU * 16.;
    (turns as usize % 16, turns.fract())
}

/// Two arms that lie on either side of him, or fold different ways, have
/// nothing useful between them.
fn apart(a: &Row, b: &Row) -> bool {
    let far = |from: usize| {
        (0..7)
            .map(move |k| (b[from + k] - a[from + k]).powi(2))
            .sum::<f32>()
    };
    far(0).max(far(7)) > 1.3 * 1.3
}

/// The row before this direction, how far it is to the next one, and whether
/// he has to choose between two such arms. He chooses alike however far he
/// winds up, or his arm would go over to the other one on the way.
fn beside(line: Line) -> (usize, f32, bool) {
    let (i, t) = row(line.dir);
    let choose = [0., 1.].into_iter().any(|wind| {
        let [a, b] = [i, i + 1].map(|i| figures(i, line, wind));
        apart(&a, &b)
    });
    (i, t, choose)
}

/// Where he has to choose he also cuts more along the line that suits the
/// arm he takes.
pub(super) fn settle(line: Line) -> Vec2 {
    let (i, t, choose) = beside(line);
    if !choose {
        return line.dir;
    }
    let near = t.round();
    let t = near + (t - near) * 0.3;
    Vec2::from_angle((i as f32 + t) * std::f32::consts::TAU / 16.)
}

pub(super) fn form(line: Line) -> Form {
    let (i, t, choose) = beside(line);
    let [a, b] = [i, i + 1].map(|i| figures(i, line, line.wind));
    let t = if choose { t.round() } else { t };
    let v: Row = std::array::from_fn(|k| a[k] + (b[k] - a[k]) * t);
    v.into()
}

/// How far he can wind up for the stroke that he takes. For a cut from his
/// left the arm lies across his own chest and comes little more than half as
/// far.
pub(super) fn room(line: Line) -> f32 {
    1. - 0.45 * ease((settle(line).x - 0.5) / 0.45)
}

/// How far this arm has come from a quick cut to a full swing.
pub(super) fn wound(line: Line, arm: Angles) -> f32 {
    let [quick, full] = [0., 1.].map(|wind| form(Line { wind, ..line }).drawn);
    let (mut along, mut whole) = (0., 0.);
    for k in 0..7 {
        let way = full[k] - quick[k];
        along += (arm[k] - quick[k]) * way;
        whole += way * way;
    }
    (along / whole.max(1e-4)).clamp(0., 1.)
}

impl Form {
    /// The arm at this share of the stroke.
    pub fn arm(&self, t: f32) -> Angles {
        const PART: [usize; 7] = [0, 0, 0, 1, 2, 3, 3];
        const OVER: [f32; 4] = [0.90, 0.94, 0.97, 1.];
        map(|k| {
            let from = self.sets[PART[k]].max(0.);
            let t = (t - from) / (OVER[PART[k]] - from);
            let way = self.end[k] - self.drawn[k];
            self.drawn[k] + way * smooth(t) + self.by[k] * bulge(t)
        })
    }

    /// How the body goes along with it follows from the way of the blade. He
    /// turns his chest to the side that he strikes from and then after the
    /// blade, bends into the cut, and brings his weight over the foot that
    /// steps out. The hips lead.
    pub fn body(&self, line: Line, t: f32) -> Guard {
        let Line { dir, wind, .. } = line;
        // Even a quick cut comes out of his whole body.
        let wind = mix(if line.both { 0. } else { TRUNK }, 1., wind);
        let axis = Vec3::new(-dir.x, 0., dir.y);
        let turned = smooth(t / self.lead);
        let swing = 2. * turned - 1.;
        let weight = smooth(t / 0.62);
        let arm = ease(t);
        let round = mix(0.42, 0.70, wind) * axis.x;
        let back = if line.both {
            LOW * mix(0.7, 1., wind) * axis.z.max(0.) * (1. - ease(-axis.x / 0.4))
        } else {
            0.
        };
        let turn = [0.10 - round - back, 0.18 + 0.10 * axis.z.abs() + round];
        let lean = [0.04 + 0.10 * axis.z, 0.14 - 0.08 * axis.z];
        Guard {
            turn: mix(turn[0], turn[1], turned),
            lean: mix(lean[0], lean[1], ease(t / 0.70)),
            bank: mix(1., 1.6, wind) * (0.106 * axis.x * swing - 0.035 * axis.z.abs()),
            brace: mix(0.76 + 0.96 * arm * (1. - arm), 1., wind),
            drive: if line.both {
                wind
            } else {
                wind.max(super::BODY)
            },
            hips: Vec3::new(
                mix(0.025, 0.05, wind) * axis.x * swing,
                mix(0.19, 0.27, wind) * (0.3 - weight),
                -0.006 - mix(0.008, 0.016, wind) * weight,
            ),
            ..Guard::READY
        }
    }
}

/// How far a whole cut turns about the shoulder, to his left and up, so that
/// the blade meets what he aims at.
pub(super) fn toward(aim: Option<Vec3>, both: bool) -> Vec2 {
    let Some(aim) = aim else {
        return Vec2::ZERO;
    };
    let [at, own] = [aim, place(both)].map(|place| {
        let from = place - SHOULDER;
        let far = from.truncate().length().max(0.5);
        Vec2::new(from.x.atan2((-from.y).max(0.3)), from.z.atan2(far))
    });
    let by = at - own;
    Vec2::new(by.x.clamp(-ASIDE, ASIDE), by.y.clamp(-DOWN, UP))
}

/// How much of that turn he has made. The drawn arm knows nothing of it,
/// and he comes out of a low cut the usual way.
pub(super) fn meets(t: f32) -> f32 {
    ease(t / 0.42) * (1. - 0.6 * ease((t - 0.70) / 0.30))
}

/// This arm turned about the shoulder, to his left and up as he faces, while
/// his chest is turned to his left by `chest`. Only the shoulder itself
/// moves.
pub(super) fn about(a: Angles, by: Vec2, chest: f32) -> Angles {
    if by == Vec2::ZERO {
        return a;
    }
    let chest = Quat::from_rotation_z(chest);
    let turn = Quat::from_rotation_z(by.x) * Quat::from_rotation_x(-by.y);
    let own =
        Quat::from_rotation_x(-a[0]) * Quat::from_rotation_y(a[1]) * Quat::from_rotation_z(a[2]);
    let m = Mat3::from_quat(chest.conjugate() * turn * chest * own);
    let mut to = a;
    to[0] = m.z_axis.y.atan2(m.z_axis.z);
    to[1] = m.z_axis.x.clamp(-1., 1.).asin();
    to[2] = (-m.y_axis.x).atan2(m.x_axis.x);
    to
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The shoulder alone brings the whole arm round, and by nothing it stays
    /// where it is.
    #[test]
    fn an_arm_turns_about_its_shoulder() {
        let upper = |a: Angles| {
            Quat::from_rotation_x(-a[0]) * Quat::from_rotation_y(a[1]) * Quat::from_rotation_z(a[2])
        };
        for a in [
            [0.3, 0.4, -0.7, 1., 0., 0., 0.],
            [1.8, 0.9, 1.1, 1., 0., 0., 0.],
            [-0.2, 0.2, 0.1, 1., 0., 0., 0.],
        ] {
            for by in [
                Vec2::new(0.3, 0.),
                Vec2::new(-0.2, 0.3),
                Vec2::new(0., -0.6),
            ] {
                let to = about(a, by, 0.);
                let turn = Quat::from_rotation_z(by.x) * Quat::from_rotation_x(-by.y);
                assert!(
                    (turn * upper(a)).angle_between(upper(to)) < 1e-3,
                    "{a:?} {by}"
                );
            }
        }
    }

    /// It begins where the arm is and as fast as that moves, and ends at rest.
    #[test]
    fn a_glide_takes_the_arm_along() {
        let from = Motion {
            place: [1.; 7],
            pace: [2.; 7],
            gain: [30.; 7],
        };
        let glide = Glide::new(from, [0.; 7], 0.4);
        let at = |t: f32| Glide { t, ..glide }.left()[0];
        let pace = |t: f32| (at(t + 0.001) - at(t)) / 0.001;
        assert!((at(0.) - 1.).abs() < 1e-6 && (pace(0.) - 2.).abs() < 0.05);
        assert!(((pace(0.001) - pace(0.)) / 0.001 - 30.).abs() < 4.);
        assert!(at(0.4).abs() < 1e-5 && (at(0.4) - at(0.398)).abs() < 1e-4);
    }
}
