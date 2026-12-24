//! Water that flies off him and runs down from him. Each splash and each drop
//! goes its own way until it falls back, and its way is a formula of its age,
//! so that it is the same at any frame rate.
use super::super::objects::Objects;
use crate::scene::drops::{DROP, SPLASH, splash};
use glam::{Mat4, Quat, Vec3};
use std::f32::consts::TAU;

const GRAVITY: f32 = 9.81;
/// Seconds after which one is gone, wherever it may be.
const LONGEST: f32 = 1.2;
/// The balls of a splash come off a ring that is as wide as this many seconds
/// make it.
const BEGINS: f32 = 0.07;
/// The smallest and the largest drop, by the radius in millimetres.
const SIZES: [f32; 2] = [1.3, 2.4];

#[derive(Clone, Copy, Debug)]
struct Flight {
    from: Vec3,
    /// All of it goes this way.
    speed: Vec3,
    /// How fast it flies apart, in metres a second, or the size of a drop.
    size: f32,
    turn: f32,
    drop: bool,
    age: f32,
    holder: u64,
}

impl Flight {
    fn at(&self, age: f32) -> Vec3 {
        self.from + age * self.speed - 0.5 * GRAVITY * age * age * Vec3::Z
    }

    fn pose(&self) -> Mat4 {
        let size = match self.drop {
            true => Vec3::new(1., 1., 1. + 0.15 * GRAVITY * self.age) * self.size,
            false => Vec3::splat(self.size * (self.age + BEGINS)),
        };
        let turn = Quat::from_rotation_z(self.turn);
        Mat4::from_scale_rotation_translation(size, turn, self.at(self.age))
    }

    /// Where each ball of it is after so many seconds.
    fn balls(&self, age: f32) -> impl Iterator<Item = Vec3> + '_ {
        let grown = if self.drop {
            0.
        } else {
            self.size * (age + BEGINS)
        };
        let turn = Quat::from_rotation_z(self.turn);
        let count = if self.drop { 1 } else { usize::MAX };
        (splash().take(count)).map(move |(way, _)| self.at(age) + turn * (grown * way))
    }
}

/// Numbers from nothing to one that look as if they came by chance.
#[derive(Clone, Copy, Debug)]
pub(super) struct Chance(u32);

impl Default for Chance {
    fn default() -> Self {
        Self(0x9e37_79b9)
    }
}

impl Chance {
    pub fn next(&mut self) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 17;
        self.0 ^= self.0 << 5;
        self.0 as f32 / u32::MAX as f32
    }
}

#[derive(Default)]
pub(super) struct Drops {
    all: Vec<Flight>,
    next: u64,
    chance: Chance,
}

impl Drops {
    fn add(&mut self, from: Vec3, speed: Vec3, size: f32, drop: bool) {
        let most = if drop { DROP.1 } else { SPLASH.1 };
        if self.all.iter().filter(|it| it.drop == drop).count() < most {
            self.next += 1;
            self.all.push(Flight {
                from,
                speed,
                size,
                turn: TAU * self.chance.next(),
                drop,
                age: 0.,
                holder: self.next,
            });
        }
    }

    /// Something breaks the surface there at this speed, and water flies up
    /// round it.
    pub fn splash(&mut self, at: Vec3, speed: Vec3) {
        let hard = (0.55 + 0.45 * speed.length()).min(2.4) * (0.85 + 0.3 * self.chance.next());
        self.add(at, 0.25 * speed.truncate().extend(0.), hard, false);
    }

    /// One lets go of him there.
    pub fn drip(&mut self, at: Vec3) {
        let size = SIZES[0] + (SIZES[1] - SIZES[0]) * self.chance.next();
        self.add(at, Vec3::ZERO, size, true);
    }

    /// The time of one picture passes. `ground` is the height of what they fall
    /// on. Returns where they have met it.
    pub fn advance(&mut self, dt: f32, ground: impl Fn(Vec3) -> f32) -> Vec<Vec3> {
        let mut met = vec![];
        self.all.retain_mut(|it| {
            let before = it.age;
            it.age += dt;
            let mut flies = false;
            for (was, is) in it.balls(before).zip(it.balls(it.age)) {
                let level = ground(is);
                flies |= is.z >= level || is.z > was.z;
                if is.z < level && was.z >= level {
                    met.push(is);
                }
            }
            flies && it.age < LONGEST
        });
        met
    }

    pub fn show(&self, objects: &mut Objects) {
        for it in &self.all {
            let name = if it.drop { DROP.0 } else { SPLASH.0 };
            objects.put(name, ("swim", it.holder), it.pose());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_flies_up_comes_down_again_and_there_are_never_too_many() {
        for dt in [1. / 30., 0.01] {
            let mut it = Drops::default();
            for _ in 0..9 {
                it.splash(Vec3::ZERO, Vec3::new(0., 0., -2.));
                it.drip(0.4 * Vec3::Z);
            }
            assert_eq!(it.all.len(), SPLASH.1 + DROP.1);
            let (mut highest, mut fallen) = (0f32, 0);
            while !it.all.is_empty() {
                fallen += it.advance(dt, |_| 0.).len();
                let balls = it.all.iter().filter(|it| !it.drop);
                let balls = balls.flat_map(|it| it.balls(it.age));
                highest = balls.map(|at| at.z).fold(highest, f32::max);
            }
            assert!((0.06..0.35).contains(&highest), "{highest}");
            assert_eq!(fallen, SPLASH.1 * splash().count() + DROP.1);
        }
    }

    #[test]
    fn the_picture_shows_the_balls_where_they_are_counted() {
        let mut it = Drops::default();
        it.splash(Vec3::new(3., 4., 5.), Vec3::new(1., 0., -2.));
        it.advance(0.1, |_| 0.);
        let it = it.all[0];
        for ((way, _), at) in splash().zip(it.balls(it.age)) {
            assert!(it.pose().transform_point3(way).distance(at) < 1e-4);
        }
    }
}
