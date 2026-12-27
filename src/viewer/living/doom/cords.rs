//! The three cords of the whip, as points that hang from one another. The
//! stick throws them, the air holds them back, and they come to lie round his
//! back. Where they touched him the marks of the stroke are. The cord round
//! his wrists is of the same pieces.
use crate::{
    combat::Posed,
    people::{Frame, Walk, joint},
};
use glam::{Mat3, Mat4, Quat, Vec3};
use std::f32::consts::TAU;

pub(super) const CORDS: usize = 3;
/// Pieces of each cord, their length, and half their thickness, from
/// tools/blender/whip.py.
pub(super) const PIECES: usize = 16;
const LONG: f32 = 0.045;
pub(super) const HALF: f32 = 0.0033;
/// No two of them are alike. So they come down beside one another: how long
/// the pieces of each are, and how much the air holds it back.
const SIZES: [f32; CORDS] = [1., 0.94, 1.05];
const HELD: [f32; CORDS] = [1., 1.5, 0.7];
/// Where they are tied to the stick, above the middle of its grip and beside
/// its middle.
const ROOT: [f32; 2] = [0.42, 0.004];
/// The knots in each of them, by the piece at whose end they are.
const KNOTS: [usize; 2] = [11, 15];
/// Steps a second, a whole number of them in each step of the scene, and how
/// often the pieces are pulled together in each.
const FINE: u32 = 4;
const RATE: f32 = super::RATE * FINE as f32;
const PULLS: usize = 14;
/// How much of its speed a cord of hemp loses to the air on every metre, and
/// in itself every second.
const AIR: f32 = 0.11;
const STALE: f32 = 1.4;
/// Two pieces are never folded more than to this share of their length.
const STIFF: f32 = 1.25;
/// How much of its way along him a cord loses that lies on him.
const RUB: f32 = 0.35;
/// How much of what bends a line on his skin was only the way down to it.
const TAUT: f32 = 0.85;
/// A cord that comes down faster than that is heard, in metres a second.
const HARD: f32 = 5.;
/// The cosine of the turn from which its end has curled up.
const CURLS: f32 = 0.7;

type Points = [Vec3; PIECES + 1];

struct Cord {
    /// Which of them it is.
    own: usize,
    now: Points,
    was: Points,
    /// How it lay one step of the scene ago.
    before: Points,
    /// Where each point first touched him in this stroke, in the bind pose.
    met: [Option<Vec3>; PIECES + 1],
}

/// All that a cord can come to lie on.
pub(super) struct Near<'a> {
    pub ground: f32,
    /// The man at the pillory.
    pub him: Option<Posed<'a>>,
}

#[derive(Default)]
pub(super) struct Cords {
    all: Vec<Cord>,
    whip: Mat4,
}

/// Where the cord starts at the stick.
fn root(whip: Mat4, i: usize) -> Vec3 {
    let (sin, cos) = (TAU * i as f32 / CORDS as f32).sin_cos();
    let [up, off] = ROOT;
    whip.transform_point3(Vec3::new(off * cos, off * sin, up))
}

/// How a piece lies between two points. It reaches from one to the other.
fn piece(a: Vec3, b: Vec3) -> Mat4 {
    let way = (b - a).normalize_or(Vec3::NEG_Z);
    let size = Vec3::new(1., 1., (a.distance(b) / LONG).max(0.1));
    Mat4::from_scale_rotation_translation(size, Quat::from_rotation_arc(Vec3::Z, way), a)
}

/// The bend of a taut cord closest to these places on his skin. Each of them
/// touched him a little sooner or later than its neighbours, while the cord
/// still went down.
fn taut(mut line: Vec<Vec3>) -> Vec<Vec3> {
    // Its very end curls up round his side and leaves nothing there.
    while line.len() > 3 {
        let way = (line[line.len() - 1] - line[1]).normalize_or_zero();
        if (line[1] - line[0]).normalize_or_zero().dot(way) > CURLS {
            break;
        }
        line.remove(0);
    }
    if line.len() < 4 {
        return line;
    }
    let mut far = vec![0.];
    for p in line.windows(2) {
        far.push(far[far.len() - 1] + p[0].distance(p[1]));
    }
    let whole = far[far.len() - 1].max(1e-6);
    let terms = |far: f32| {
        let t = 2. * far / whole - 1.;
        Vec3::new(1., t, t * t)
    };
    let (mut all, mut sums) = (Mat3::ZERO, Mat3::ZERO);
    for (p, far) in line.iter().zip(&far) {
        let t = terms(*far);
        all += Mat3::from_cols(t * t.x, t * t.y, t * t.z);
        sums += Mat3::from_cols(p * t.x, p * t.y, p * t.z);
    }
    let bend = sums * all.inverse();
    let own = line.iter().zip(&far);
    own.map(|(p, far)| p.lerp(bend * terms(*far), TAUT))
        .collect()
}

impl Cords {
    /// They hang down from the stick.
    fn hang(whip: Mat4) -> Self {
        let cord = |i: usize| {
            let from = root(whip, i);
            // Not one over the other, where they could not lie.
            let turn = Quat::from_rotation_z(TAU * i as f32 / CORDS as f32);
            let way = turn * Vec3::new(0.06, 0., -1.).normalize();
            let now = std::array::from_fn(|k| from + way * (SIZES[i] * LONG * k as f32));
            Cord {
                own: i,
                now,
                was: now,
                before: now,
                met: [None; PIECES + 1],
            }
        };
        Self {
            all: (0..CORDS).map(cord).collect(),
            whip,
        }
    }

    /// He has put it away.
    pub fn drop(&mut self) {
        self.all.clear();
    }

    /// One step of the scene. The stick is here at the end of it. Returns how
    /// many cords have come down on him in it.
    pub fn step(&mut self, whip: Mat4, near: &Near) -> u8 {
        if self.all.is_empty() {
            *self = Self::hang(whip);
            for _ in 0..240 {
                self.step(whip, near);
            }
        }
        let loose = self.all.iter().map(|cord| !cord.lies()).collect::<Vec<_>>();
        for cord in &mut self.all {
            cord.before = cord.now;
        }
        let (_, from, at) = self.whip.to_scale_rotation_translation();
        let (_, to, there) = whip.to_scale_rotation_translation();
        for n in 1..=FINE {
            let t = n as f32 / FINE as f32;
            let stick = Mat4::from_rotation_translation(from.slerp(to, t), at.lerp(there, t));
            for (i, cord) in self.all.iter_mut().enumerate() {
                cord.step(root(stick, i), near);
            }
        }
        self.whip = whip;
        let struck =
            |(cord, loose): &(&Cord, bool)| *loose && cord.lies() && cord.fastest().0 > HARD;
        self.all.iter().zip(loose).filter(struck).count() as u8
    }

    /// Where the fastest part of them is, and how many metres a second it
    /// goes.
    pub fn fastest(&self) -> Option<(f32, Vec3)> {
        let all = self.all.iter().map(Cord::fastest);
        all.max_by(|a, b| a.0.total_cmp(&b.0))
    }

    /// A stroke begins, and nothing has touched him yet.
    pub fn clear(&mut self) {
        for cord in &mut self.all {
            cord.met = [None; PIECES + 1];
        }
    }

    /// Where each cord lay on him, from its end on.
    pub fn lines(&self) -> Vec<Vec<Vec3>> {
        let line = |cord: &Cord| {
            let mut line: Vec<Vec3> = vec![];
            for p in cord.met.iter().rev().flatten() {
                // A cord that slipped has left two marks. The first counts.
                if line.last().is_none_or(|q| p.distance(*q) < 1.8 * LONG) {
                    line.push(*p);
                }
            }
            taut(line)
        };
        let lines = self.all.iter().map(line);
        lines.filter(|line| line.len() > 1).collect()
    }

    /// Every piece in its place, and the knots, so far into the step that is
    /// being made.
    pub fn pieces(&self, into: f32) -> [Vec<Mat4>; 2] {
        let mut all = [vec![], vec![]];
        for cord in &self.all {
            let at = |k: usize| cord.before[k].lerp(cord.now[k], into);
            for k in 0..PIECES {
                let (a, b) = (at(k), at(k + 1));
                all[0].push(piece(a, b));
                if KNOTS.contains(&k) {
                    all[1].push(piece(b, b + (b - a)));
                }
            }
        }
        all
    }
}

impl Cord {
    /// It has come down on him.
    fn lies(&self) -> bool {
        self.met.iter().any(Option::is_some)
    }

    fn fastest(&self) -> (f32, Vec3) {
        let all = self.before.iter().zip(&self.now);
        let all = all.map(|(a, b)| (a.distance(*b) * super::RATE, *b));
        all.max_by(|a, b| a.0.total_cmp(&b.0)).unwrap_or_default()
    }

    fn step(&mut self, root: Vec3, near: &Near) {
        let dt = 1. / RATE;
        let fall = Vec3::NEG_Z * (9.80665 * dt * dt);
        for k in 1..=PIECES {
            let went = self.now[k] - self.was[k];
            self.was[k] = self.now[k];
            let slows = 1. + AIR * HELD[self.own] * went.length() + STALE * dt;
            self.now[k] += went / slows + fall;
        }
        (self.was[0], self.now[0]) = (self.now[0], root);
        let long = SIZES[self.own] * LONG;
        for pull in 1..=PULLS {
            for k in 0..PIECES {
                self.pull(k, k + 1, long, long);
            }
            for k in 0..PIECES - 1 {
                self.pull(k, k + 2, STIFF * long, f32::MAX);
            }
            // Whatever they lie on has the last word.
            if pull % 7 == 0 {
                for k in 1..=PIECES {
                    self.lie(k, near, pull == PULLS);
                }
            }
        }
    }

    /// Two points are at least and at most so far from each other. The stick
    /// does not give.
    fn pull(&mut self, a: usize, b: usize, least: f32, most: f32) {
        let way = self.now[b] - self.now[a];
        let long = way.length().max(1e-6);
        let off = way * ((long - long.clamp(least, most)) / long);
        if a == 0 {
            self.now[b] -= off;
        } else {
            self.now[a] += 0.5 * off;
            self.now[b] -= 0.5 * off;
        }
    }

    /// This point is not in the ground and not in him.
    fn lie(&mut self, k: usize, near: &Near, last: bool) {
        let p = self.now[k];
        let mut to = p;
        to.z = to.z.max(near.ground + HALF);
        let met = near.him.as_ref().and_then(|him| him.out(p, HALF));
        if let Some((out, skin)) = met {
            to = out;
            self.met[k].get_or_insert(skin);
        }
        if to != p {
            self.now[k] = to;
            if last {
                self.was[k] = self.was[k].lerp(to, RUB);
            }
        }
    }
}

/// Turns of the cord round his wrists, how far apart, and how many pieces go
/// into each of them.
const TURNS: usize = 3;
const APART: f32 = 0.0072;
const ROUND: usize = 16;
/// Half the width and half the thickness of a wrist with a cord on it.
const WRIST: [f32; 2] = [0.034, 0.029];

/// The cord that binds his hands behind his back, and the knot on it.
pub(in crate::viewer::living) fn bonds(walk: &Walk, frame: &Frame) -> [Vec<Mat4>; 2] {
    let [_, elbow, wrist] = walk.right_arm();
    let arm = |i: usize| {
        let side = Vec3::new(if i == 1 { -1. } else { 1. }, 1., 1.);
        let bone = frame.joint(joint::limb(i) + joint::FOREARM);
        let [from, to] = [elbow, wrist].map(|p| bone.point(p * side));
        (to, (to - from).normalize())
    };
    let [(a, along), (b, other)] = [0, 1].map(arm);
    // They lie across each other, so the cord goes round where they do.
    let axis = (along + other).normalize_or(along);
    let off = (b - a).reject_from_normalized(axis);
    let u = off.normalize_or(axis.any_orthonormal_vector());
    let v = axis.cross(u);
    let slant = along.dot(axis).max(0.5);
    let [wide, thick] = [0.5 * off.length() + WRIST[1], WRIST[0] / slant];
    let middle = 0.5 * (a + b);
    let at = |k: usize| {
        let turn = k as f32 / ROUND as f32;
        let (sin, cos) = (TAU * turn).sin_cos();
        // Straight from one arm to the other, and round behind each of them.
        let bent = |x: f32| x.signum() * x.abs().powf(0.75);
        let rise = APART * (turn - 0.5 * TURNS as f32);
        middle + u * (wide * bent(cos)) + v * (thick * bent(sin)) + axis * rise
    };
    let pieces = (0..TURNS * ROUND).map(|k| {
        let [from, to] = [at(k), at(k + 1)];
        // Each one laps over its neighbours.
        let way = (to - from).normalize_or(axis) * (0.5 * LONG);
        let middle = 0.5 * (from + to);
        piece(middle - way, middle + way)
    });
    // On the side that is away from his back.
    let knot = at((TURNS / 2) * ROUND
        + if u.dot(frame.joint(joint::WAIST).rotation * Vec3::Y) > 0. {
            0
        } else {
            ROUND / 2
        });
    [pieces.collect(), vec![piece(knot, knot + v)]]
}

#[cfg(test)]
mod tests {
    use super::*;

    const NONE: Near = Near {
        ground: 0.,
        him: None,
    };

    /// It points down.
    fn stick(at: Vec3) -> Mat4 {
        Mat4::from_rotation_translation(Quat::from_rotation_x(std::f32::consts::PI), at)
    }

    #[test]
    fn they_keep_their_length_and_come_to_hang_still() {
        let mut cords = Cords::default();
        for k in 0..480 {
            let at = Vec3::new((k as f32 * 0.1).sin() * 0.3, 0., 1.6);
            cords.step(stick(at), &NONE);
            for cord in &cords.all {
                for p in cord.now.windows(2) {
                    let long = p[0].distance(p[1]) / SIZES[cord.own];
                    assert!((0.8 * LONG..1.12 * LONG).contains(&long), "{k}: {long}");
                }
            }
        }
        for _ in 0..1800 {
            cords.step(stick(Vec3::Z * 1.6), &NONE);
        }
        for cord in &cords.all {
            let [a, b] = [cord.now[0], cord.now[PIECES]];
            assert!((a - b).truncate().length() < 0.03, "{a} {b}");
            let long = SIZES[cord.own] * LONG * PIECES as f32;
            assert!((a.z - b.z - long).abs() < 0.03, "{a} {b}");
        }
    }

    #[test]
    fn they_lie_down_on_the_ground() {
        let mut cords = Cords::default();
        for _ in 0..1200 {
            cords.step(stick(Vec3::Z * 0.75), &NONE);
        }
        let low = cords.all.iter().flat_map(|cord| cord.now);
        let low = low.fold(f32::INFINITY, |low, p| low.min(p.z));
        assert!((0. ..0.006).contains(&low), "{low}");
        let [pieces, knots] = cords.pieces(1.);
        assert_eq!((pieces.len(), knots.len()), (CORDS * PIECES, 2 * CORDS));
    }
}
