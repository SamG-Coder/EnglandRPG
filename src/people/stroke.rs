//! Movements with something in his hands, told by a few moments of them. All
//! of it is as he sees it himself, who looks towards -Y and has his left at
//! +X. His feet stay where they are (`work.rs`).
use super::{
    Frame, Rigid, Walk,
    work::{Grip, Hand, Trunk, facing},
};
use glam::{Mat4, Quat, Vec2, Vec3};

#[cfg(test)]
pub(crate) mod search;

/// One moment of a movement: the middle of the hand, the way from there along
/// the thing and the one out of the palm, where the elbow wants to be, how far
/// he turns to his left and how far he stoops, and how far along the thing the
/// hand is. A thing in his left hand has that palm behind it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Key {
    pub at: f32,
    pub hand: [f32; 3],
    pub along: [f32; 3],
    pub palm: [f32; 3],
    pub elbow: [f32; 3],
    pub trunk: [f32; 2],
    pub grip: f32,
}

const NUMBERS: usize = 15;

impl Key {
    fn all(&self) -> [f32; NUMBERS] {
        let mut all = [0.; NUMBERS];
        let ways = [self.hand, self.along, self.palm, self.elbow];
        all[..12].copy_from_slice(ways.as_flattened());
        all[12..14].copy_from_slice(&self.trunk);
        all[14] = self.grip;
        all
    }

    fn from(at: f32, all: [f32; NUMBERS]) -> Self {
        let [a, b, c, d, e, f, g, h, i, j, k, l, turn, deep, grip] = all;
        Self {
            at,
            hand: [a, b, c],
            along: [d, e, f],
            palm: [g, h, i],
            elbow: [j, k, l],
            trunk: [turn, deep],
            grip,
        }
    }

    /// The movement at this moment, without a jerk from one key to the next.
    /// It never goes past a key, and comes to rest where two neighbours are
    /// alike, and at both ends.
    pub fn between(keys: &[Self], at: f32) -> Self {
        let at = at.clamp(keys[0].at, keys[keys.len() - 1].at);
        let k = (keys.partition_point(|key| key.at <= at)).clamp(1, keys.len() - 1);
        let rate = |k: usize| -> [f32; NUMBERS] {
            if k == 0 || k + 1 == keys.len() {
                return [0.; NUMBERS];
            }
            let [a, b, c] = [&keys[k - 1], &keys[k], &keys[k + 1]];
            let ([p, q, r], [s, t]) = ([a, b, c].map(Self::all), [b.at - a.at, c.at - b.at]);
            std::array::from_fn(|i| {
                let (before, after) = ((q[i] - p[i]) / s, (r[i] - q[i]) / t);
                if before * after <= 0. {
                    0.
                } else {
                    let mean = (before * t + after * s) / (s + t);
                    let most = 3. * before.abs().min(after.abs());
                    mean.clamp(-most, most)
                }
            })
        };
        let (a, b) = (&keys[k - 1], &keys[k]);
        let (from, to, out, into) = (a.all(), b.all(), rate(k - 1), rate(k));
        let long = b.at - a.at;
        let t = (at - a.at) / long;
        let (t2, t3) = (t * t, t * t * t);
        let all = std::array::from_fn(|i| {
            from[i] * (2. * t3 - 3. * t2 + 1.)
                + long * out[i] * (t3 - 2. * t2 + t)
                + to[i] * (3. * t2 - 2. * t3)
                + long * into[i] * (t3 - t2)
        });
        Self::from(at, all)
    }

    /// So much of the way to another one.
    pub fn towards(&self, to: &Self, share: f32) -> Self {
        let (from, to) = (self.all(), to.all());
        let all = std::array::from_fn(|i| from[i] + share * (to[i] - from[i]));
        Self::from(self.at, all)
    }

    /// The hand is moved by so much, and the thing with it.
    pub fn moved(mut self, by: Vec3) -> Self {
        self.hand = (Vec3::from(self.hand) + by).into();
        self
    }

    /// The same for the hand on the other side. A left palm is behind what it
    /// holds.
    pub fn other(self) -> Self {
        let [hand, along, palm] = [self.hand, self.along, self.palm].map(|[x, y, z]| [-x, y, z]);
        Self {
            hand,
            along,
            palm: palm.map(|x| -x),
            ..self
        }
    }

    pub fn trunk(&self, most: f32) -> Trunk {
        Trunk {
            deep: self.trunk[1].max(0.),
            most,
            turn: self.trunk[0],
            shift: Vec2::ZERO,
        }
    }

    pub fn held(&self) -> Held {
        let along = Vec3::from(self.along).normalize();
        Held {
            thing: Rigid {
                rotation: facing(along, self.palm.into()),
                offset: Vec3::from(self.hand) - along * self.grip,
            },
            at: self.grip,
            round: 0.,
            elbow: self.elbow.into(),
            share: 1.,
        }
    }
}

/// What one hand has: the thing as he sees it, how far along it the hand is
/// and how far it is turned round it, where the elbow wants to be, and how far
/// the hand has gone to it, up to one.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Held {
    pub thing: Rigid,
    pub at: f32,
    pub round: f32,
    pub elbow: Vec3,
    pub share: f32,
}

/// From what he sees to the world.
fn world(frame: &Frame) -> Rigid {
    Rigid {
        rotation: frame.facing.unwrap_or(Quat::IDENTITY),
        offset: frame.root,
    }
}

/// Where the thing is in the world.
pub(crate) fn placed(frame: &Frame, thing: Rigid) -> Mat4 {
    world(frame).then(thing).matrix()
}

/// Something in the world as he sees it.
pub(crate) fn seen(frame: &Frame, thing: Rigid) -> Rigid {
    world(frame).undo().then(thing)
}

/// His hands, the right one first, go to what they have. Returns how far each
/// of them is from it.
pub(crate) fn hold(
    walk: &Walk,
    frame: &mut Frame,
    trunk: Trunk,
    hands: [Option<Held>; 2],
) -> [f32; 2] {
    let world = world(frame);
    let hand = |i: usize, it: Held| {
        let thing = world.then(it.thing);
        let [along, palm] = [Vec3::Z, Vec3::Y].map(|v| thing.rotation * v);
        Hand {
            at: thing.point(Vec3::Z * it.at),
            along,
            // The left one holds it from the other side.
            palm: Quat::from_axis_angle(along, it.round) * if i == 1 { -palm } else { palm },
            elbow: it.elbow,
            grip: Grip::Shaft,
            share: it.share,
        }
    };
    let [right, left] = hands;
    walk.work(
        frame,
        trunk,
        [right.map(|it| hand(0, it)), left.map(|it| hand(1, it))],
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn key(at: f32, z: f32) -> Key {
        Key {
            at,
            hand: [0., 0., z],
            along: [0., -1., 0.],
            palm: [1., 0., 0.],
            elbow: [0., 0., -1.],
            trunk: [0.; 2],
            grip: 0.1,
        }
    }

    #[test]
    fn it_goes_through_every_key_and_past_none() {
        let keys = [
            key(0., 1.),
            key(0.5, 2.),
            key(0.9, 0.5),
            key(1., 0.5),
            key(1.6, 1.),
        ];
        for it in &keys {
            assert!((Key::between(&keys, it.at).hand[2] - it.hand[2]).abs() < 1e-6);
        }
        let mut last = 1.;
        for k in 0..=1600 {
            let z = Key::between(&keys, k as f32 / 1000.).hand[2];
            assert!(
                (0.5..=2.0).contains(&z) && (z - last).abs() < 0.007,
                "{k}: {z}"
            );
            last = z;
        }
        // It rests between two that are alike, and outside of all of them.
        for at in [0.9, 0.94, 1.] {
            assert_eq!(Key::between(&keys, at).hand[2], 0.5);
        }
        assert_eq!([-1., 9.].map(|at| Key::between(&keys, at).hand[2]), [1.; 2]);
    }

    #[test]
    fn a_hand_is_where_it_says_on_the_thing() {
        let held = key(0., 1.2).held();
        assert!(held.thing.point(Vec3::Z * held.at).distance(Vec3::Z * 1.2) < 1e-6);
        // The thing looks with its X to where the thumb side of the palm is not.
        assert!((held.thing.rotation * Vec3::X).distance(Vec3::NEG_Z) < 1e-6);
    }
}
