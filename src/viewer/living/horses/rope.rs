//! A rope between a horse and whoever leads him, or the ring that he is tied
//! to. The first one swings, and slips through the hand when he falls behind.
//! The other one only hangs there.
use glam::{Mat4, Quat, Vec2, Vec3};

/// The pieces it is shown as, their length, and how much thicker they are than
/// those of the whip, which is of the same hemp (tools/blender/whip.py).
pub(super) const MODEL: &str = "rope";
pub(super) const PIECE: f32 = 0.09;
const LONG: f32 = 0.045;
const THICK: f32 = 2.3;
const HALF: f32 = 0.0033 * THICK;
/// So much rope lies between his hand and the halter at the most, and so much
/// hangs out of his hand below. Some of that goes too when he is drawn along.
pub(super) const REACH: f32 = 1.9;
pub(super) const GIVES: f32 = 0.30;
const TAIL: f32 = 0.40;
/// The most points that one of them has.
const POINTS: usize = ((REACH + TAIL) / PIECE) as usize + 2;
/// It never hangs quite straight, and there is always a little of it before
/// his hand. It slips through it at so many metres a second.
const SLACK: f32 = 1.10;
const LEAST: f32 = 0.35;
const SLIPS: f32 = 1.3;
/// Steps a second, and how often its pieces are pulled together in each.
const RATE: f32 = 240.;
const PULLS: usize = 12;
/// How much of its speed it loses to the air and in itself in a second, and
/// how much of it on the ground.
const STALE: f32 = 2.2;
const RUBS: f32 = 0.5;

/// How a piece lies between two points.
pub(super) fn piece(a: Vec3, b: Vec3) -> Mat4 {
    let way = (b - a).normalize_or(Vec3::NEG_Z);
    let size = Vec3::new(THICK, THICK, (a.distance(b) / LONG).max(0.05));
    Mat4::from_scale_rotation_translation(size, Quat::from_rotation_arc(Vec3::Z, way), a)
}

fn long(points: &[Vec3]) -> f32 {
    points.windows(2).map(|p| p[0].distance(p[1])).sum()
}

/// It hangs still between two places and is so much longer than the way.
pub(super) fn hangs(from: Vec3, to: Vec3, more: f32) -> Vec<Vec3> {
    let wish = from.distance(to) + more;
    let arc = |deep: f32| -> [Vec3; 49] {
        std::array::from_fn(|i| {
            let t = i as f32 / 48.;
            from.lerp(to, t) - Vec3::Z * (4. * deep * t * (1. - t))
        })
    };
    let [mut least, mut most] = [0., wish];
    for _ in 0..14 {
        let deep = 0.5 * (least + most);
        if long(&arc(deep)) < wish {
            least = deep;
        } else {
            most = deep;
        }
    }
    let arc = arc(most);
    // Its points lie evenly along it.
    let count = (wish / PIECE).ceil().max(2.);
    let each = long(&arc) / count;
    let (mut points, mut gone) = (vec![from], 0.);
    for p in arc.windows(2) {
        let far = p[0].distance(p[1]);
        while points.len() < count as usize && gone + far >= each * points.len() as f32 {
            let share = (each * points.len() as f32 - gone) / far;
            points.push(p[0].lerp(p[1], share));
        }
        gone += far;
    }
    points.push(to);
    points
}

pub(super) struct Rope {
    now: [Vec3; POINTS],
    was: [Vec3; POINTS],
    /// How much of it is before his hand.
    held: f32,
    ends: [Vec3; 2],
    left: f32,
}

impl Rope {
    pub fn new([halter, hand]: [Vec3; 2]) -> Self {
        let held = (halter.distance(hand) * SLACK + 0.05).clamp(LEAST, REACH);
        let at = |i: usize| {
            let far = i as f32 * PIECE;
            if far < held {
                halter.lerp(hand, far / held)
            } else {
                hand - Vec3::Z * (far - held).min(TAIL)
            }
        };
        let now = std::array::from_fn(at);
        Self {
            now,
            was: now,
            held,
            ends: [halter, hand],
            left: 0.,
        }
    }

    pub fn shift(&mut self, by: Vec3) {
        let all = self.now.iter_mut().chain(&mut self.was);
        all.chain(&mut self.ends).for_each(|p| *p += by);
    }

    /// How many of its points are to be seen. The rest is in his hand.
    fn seen(&self) -> usize {
        (((self.held + TAIL) / PIECE).ceil() as usize + 1).min(POINTS)
    }

    /// The halter and his hand are here at the end of this picture.
    pub fn step(&mut self, ends: [Vec3; 2], ground: impl Fn(Vec2) -> f32, dt: f32) {
        let before = self.ends;
        self.left += dt;
        let steps = (self.left * RATE).floor();
        self.left -= steps / RATE;
        for i in 1..=steps as u32 {
            let t = i as f32 / steps;
            self.ends = [0, 1].map(|k| before[k].lerp(ends[k], t));
            let far = self.ends[0].distance(self.ends[1]);
            let wish = (far * SLACK + 0.05).clamp(LEAST, REACH.max(far).min(REACH + GIVES));
            let slips = SLIPS / RATE;
            self.held += (wish - self.held)
                .clamp(-slips, slips)
                .max(far.min(wish) - self.held);
            self.moves(&ground);
        }
        self.ends = ends;
        self.pull();
    }

    fn moves(&mut self, ground: &impl Fn(Vec2) -> f32) {
        let step = 1. / RATE;
        let seen = self.seen();
        for i in 0..seen {
            let p = self.now[i];
            let mut by = (p - self.was[i]).clamp_length_max(0.05) * (1. - STALE * step);
            by.z -= 9.81 * step * step;
            let mut next = p + by;
            let low = ground(next.truncate()) + HALF;
            if next.z < low {
                next = p.lerp(next, 1. - RUBS).with_z(low);
            }
            (self.was[i], self.now[i]) = (p, next);
        }
        for _ in 0..PULLS {
            self.pull();
        }
        // What is still in his hand comes out of it at the end of the rest.
        let last = self.now[seen - 1];
        self.now[seen..].fill(last);
        self.was[seen..].fill(last);
    }

    /// Its ends are where they are, and no piece is longer than it is.
    fn pull(&mut self) {
        let [halter, hand] = self.ends;
        self.now[0] = halter;
        let at = (self.held / PIECE).min(POINTS as f32 - 1.001);
        let (k, t) = (at as usize, at.fract());
        let gap = hand - self.now[k].lerp(self.now[k + 1], t);
        let whole = (1. - t) * (1. - t) + t * t;
        self.now[k] += gap * ((1. - t) / whole);
        self.now[k + 1] += gap * (t / whole);
        for i in 1..self.seen() {
            let way = self.now[i] - self.now[i - 1];
            let far = way.length().max(1e-6);
            // It can be folded a little, but not drawn out.
            let wish = far.clamp(0.85 * PIECE, PIECE);
            let gap = way * ((far - wish) / far);
            if i == 1 {
                self.now[1] -= gap;
            } else {
                self.now[i - 1] += 0.5 * gap;
                self.now[i] -= 0.5 * gap;
            }
        }
        self.now[0] = halter;
    }

    pub fn pieces(&self) -> impl Iterator<Item = Mat4> {
        let seen = &self.now[..self.seen()];
        seen.windows(2).map(|p| piece(p[0], p[1]))
    }

    #[cfg(test)]
    pub fn points(&self) -> &[Vec3] {
        &self.now[..self.seen()]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_hangs_between_two_places_and_is_as_long_as_it_should_be() {
        let from = Vec3::new(0., 0., 1.);
        for (to, more) in [
            (Vec3::new(1.2, 0., 1.1), 0.2),
            (Vec3::new(0.1, 0., 0.6), 0.35),
        ] {
            let points = hangs(from, to, more);
            assert_eq!((points[0], points[points.len() - 1]), (from, to));
            let (is, wish) = (long(&points), from.distance(to) + more);
            assert!((is - wish).abs() < 0.03 * wish, "{is} of {wish}");
            assert!(points.windows(2).all(|p| p[0].distance(p[1]) < 1.1 * PIECE));
        }
    }

    #[test]
    fn it_comes_to_rest_and_follows_a_hand_that_goes_away() {
        let halter = Vec3::new(0., 0., 1.05);
        let hand = Vec3::new(0.6, 0.2, 1.);
        for hz in [30., 60., 144.] {
            let mut rope = Rope::new([halter, hand]);
            for _ in 0..(4. * hz) as u32 {
                rope.step([halter, hand], |_| 0., 1. / hz);
            }
            let before = rope.now;
            rope.step([halter, hand], |_| 0., 1. / hz);
            let moves = (before.iter().zip(&rope.now)).map(|(a, b)| a.distance(*b));
            assert!(moves.fold(0., f32::max) < 0.002, "{hz}");
            // Some of it hangs out of his hand.
            let end = rope.points()[rope.points().len() - 1];
            assert!(end.z < hand.z - 0.25 && end.z > 0.3, "{end}");
            assert!((end - hand).truncate().length() < 0.1, "{end}");
            // He runs off until there is no more of it.
            let mut far = hand;
            for _ in 0..(1.2 * hz) as u32 {
                let next = far + Vec3::X * (1.05 / hz);
                far = if next.distance(halter) < REACH {
                    next
                } else {
                    far
                };
                rope.step([halter, far], |_| 0., 1. / hz);
                for p in rope.points().windows(2) {
                    assert!(p[0].distance(p[1]) < 1.35 * PIECE, "{hz} {p:?}");
                }
                assert!(rope.points().iter().all(|p| p.is_finite() && p.z > 0.));
            }
            assert!(far.distance(halter) > 1.7);
            assert!(rope.pieces().count() < POINTS);
        }
    }
}
