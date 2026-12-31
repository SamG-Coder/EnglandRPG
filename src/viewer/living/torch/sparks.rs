//! Sparks: crumbs of burning cloth and fat that leave the flame. The air
//! takes the speed of the hand from them at once and carries them up. The
//! scale of hot iron is heavier. It flies off under the hammer and falls. Each
//! way is a formula of its age, so it is the same at any frame rate.
use crate::renderer::Spark;
use glam::Vec3;

/// So many leave a good flame in a second while he stands, and so many more
/// for each metre a second at which the head goes through the air.
const FEW: f32 = 2.2;
const MORE: f32 = 2.6;
/// Shortest and longest life, in seconds.
const LIFE: [f32; 2] = [0.25, 0.95];
/// Seconds in which the air takes most of the speed of the hand, and how fast
/// it carries a spark up, in metres a second.
const DRAG: f32 = 0.05;
const RISE: [f32; 2] = [0.7, 1.7];
/// How far they fly apart, in metres a second, and how wide they swirl. How
/// the smoke lets go of them, in metres a second squared.
const APART: f32 = 0.45;
const SWIRL: f32 = 0.022;
const SINKS: f32 = 0.7;
/// Scale of iron keeps its speed for longer, and falls. It has this speed at
/// least, and this much more at most, in metres a second.
const THROW: f32 = 0.24;
const FALLS: f32 = 7.;
const JUMPS: [f32; 2] = [0.7, 2.3];
/// The most that are in the air at once.
const MOST: usize = 24;
/// One that comes so near to his throat goes out, in metres. That is a foot
/// from his hair and from his shoulders.
const FACE: f32 = 0.62;

#[derive(Clone, Copy, Debug)]
struct Crumb {
    from: Vec3,
    /// What the hand and the flame gave it, and what the air does.
    speed: Vec3,
    drift: Vec3,
    age: f32,
    life: f32,
    turn: f32,
    scale: bool,
}

impl Crumb {
    fn at(&self, age: f32) -> Vec3 {
        let [drag, wide, falls] = if self.scale {
            [THROW, 0., FALLS]
        } else {
            [DRAG, SWIRL, SINKS]
        };
        let flown = drag * (1. - (-age / drag).exp());
        let (sin, cos) = (self.turn + 11. * age).sin_cos();
        let swirl = Vec3::new(cos, sin, 0.) * wide * (4. * age).min(1.);
        let sunk = Vec3::Z * 0.5 * falls * age * age;
        self.from + self.speed * flown + self.drift * age + swirl - sunk
    }
}

#[derive(Debug, Default)]
pub(in crate::viewer::living) struct Sparks {
    all: Vec<Crumb>,
    /// The share of the next one that is due, and how many there have been.
    due: f32,
    count: u32,
}

impl Sparks {
    pub fn shift(&mut self, by: Vec3) {
        self.all.iter_mut().for_each(|crumb| crumb.from += by);
    }

    /// The next number between nothing and one.
    fn draw(&mut self) -> f32 {
        self.count = self.count.wrapping_add(1);
        let mut x = self.count.wrapping_mul(0x9e37_79b9);
        x = (x ^ x >> 16).wrapping_mul(0x7feb_352d);
        x = (x ^ x >> 15).wrapping_mul(0x846c_a68b);
        (x ^ x >> 16) as f32 / u32::MAX as f32
    }

    /// Says whether there was room for one more.
    fn toss(&mut self, from: Vec3, speed: Vec3, wild: f32) -> bool {
        let [a, b, c, d, e, f] = std::array::from_fn(|_| self.draw());
        let (sin, cos) = (std::f32::consts::TAU * a).sin_cos();
        let out = Vec3::new(cos, sin, 0.) * b.sqrt();
        let up = RISE[0] + (RISE[1] - RISE[0]) * c;
        let room = self.all.len() < MOST;
        if room {
            self.all.push(Crumb {
                from: from + 0.025 * out,
                speed: speed + wild * (out * 2.6 + Vec3::Z * 2.2 * d),
                drift: APART * 0.35 * out + Vec3::Z * up,
                age: 0.,
                life: LIFE[0] + (LIFE[1] - LIFE[0]) * e * e,
                turn: std::f32::consts::TAU * f,
                scale: false,
            });
        }
        room
    }

    /// Sparks leave a flame that burns this well, whose root went from one
    /// place to another in this picture. The throat of whoever carries it is
    /// there.
    pub fn go(&mut self, way: [Vec3; 2], throat: Option<Vec3>, burns: f32, dt: f32) {
        for crumb in &mut self.all {
            crumb.age += dt;
        }
        self.leave(way, burns, dt);
        let near = |at: Vec3| throat.is_some_and(|throat| throat.distance(at) < FACE);
        self.all
            .retain(|crumb| crumb.age < crumb.life && !near(crumb.at(crumb.age)));
    }

    fn leave(&mut self, [was, root]: [Vec3; 2], burns: f32, dt: f32) {
        if dt <= 0. || burns <= 0. {
            return;
        }
        let speed = (root - was) / dt;
        self.due += (FEW + MORE * speed.length().min(6.)) * burns * burns * dt;
        while self.due >= 1. {
            self.due -= 1.;
            // It left somewhere on the way, not only where the picture is.
            let ago = self.draw();
            let height = 0.02 + 0.13 * self.draw();
            if self.toss(root.lerp(was, ago) + Vec3::Z * height, speed, 0.)
                && let Some(last) = self.all.last_mut()
            {
                last.age = ago * dt;
            }
        }
    }

    /// A blow, or a wet hiss: so many at once.
    pub fn burst(&mut self, from: Vec3, count: usize) {
        for _ in 0..count {
            self.toss(from, Vec3::ZERO, 1.);
        }
    }

    /// So much scale jumps off hot iron under a hammer, low and to all sides.
    pub fn flakes(&mut self, from: Vec3, count: usize, hard: f32) {
        for _ in 0..count.min(MOST - self.all.len().min(MOST)) {
            let [a, b, c, d, e] = std::array::from_fn(|_| self.draw());
            let (sin, cos) = (std::f32::consts::TAU * a).sin_cos();
            let out = Vec3::new(cos, sin, 0.);
            let speed = hard * (JUMPS[0] + JUMPS[1] * b);
            self.all.push(Crumb {
                from: from + 0.012 * out,
                speed: speed * out + Vec3::Z * hard * (0.2 + 1.5 * c * c),
                drift: Vec3::ZERO,
                age: 0.,
                life: 0.16 + 0.42 * d * e,
                turn: 0.,
                scale: true,
            });
        }
    }

    /// Where each of them is now, where it was at the beginning of this look,
    /// and how hot it still is.
    pub fn seen(&self, look: f32) -> impl Iterator<Item = Spark> + '_ {
        self.all.iter().map(move |crumb| {
            let left = 1. - crumb.age / crumb.life;
            Spark {
                ends: [crumb.at((crumb.age - look).max(0.)), crumb.at(crumb.age)],
                heat: left.sqrt(),
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// All sparks of three seconds of a run at so many pictures a second.
    fn after(hz: usize) -> Vec<Spark> {
        let mut it = Sparks::default();
        let way = |i: usize| Vec3::new(0.6, -4. * i as f32 / hz as f32, 1.9);
        for i in 1..=3 * hz {
            it.go([way(i - 1), way(i)], None, 1., 1. / hz as f32);
        }
        it.seen(0.01).collect()
    }

    #[test]
    fn some_are_always_in_the_air_and_never_many() {
        for (speed, few, many) in [(0., 0.3, 3.), (1.85, 1.5, 6.), (4., 4., 12.)] {
            let mut it = Sparks::default();
            let mut sum = 0;
            for i in 1..=1200 {
                let way = |i: usize| Vec3::Y * speed * i as f32 / 60.;
                it.go([way(i - 1), way(i)], None, 1., 1. / 60.);
                sum += it.seen(0.).count();
            }
            let mean = sum as f32 / 1200.;
            println!("{speed} m/s: {mean:.1} sparks in the air");
            assert!((few..many).contains(&mean));
        }
        let mut it = Sparks::default();
        it.burst(Vec3::ZERO, 100);
        assert_eq!(it.seen(0.).count(), MOST);
        // None is born without a flame, and the last one dies.
        for _ in 0..60 {
            it.go([Vec3::ZERO; 2], None, 0., 1. / 30.);
        }
        assert_eq!(it.seen(0.).count(), 0);
    }

    #[test]
    fn none_comes_near_his_face() {
        let mut it = Sparks::default();
        let throat = Vec3::new(0., 0., 1.5);
        for _ in 0..300 {
            it.burst(Vec3::new(0.1, -0.5, 0.1), 3);
            it.go([Vec3::ZERO; 2], Some(throat), 0., 1. / 60.);
            assert!(it.seen(0.).all(|s| s.ends[1].distance(throat) >= FACE));
        }
        assert!(it.seen(0.).count() > 3);
    }

    #[test]
    fn they_stay_behind_a_runner_and_rise() {
        for hz in [30, 60, 144] {
            let all = after(hz);
            assert!((3..20).contains(&all.len()), "{hz}: {}", all.len());
            for spark in all {
                let [before, now] = spark.ends;
                assert!(now.y > -12.05 && now.y < -8., "{now}");
                assert!((1.88..3.2).contains(&now.z) && now.distance(before) < 0.06);
                assert!((now.x - 0.6).abs() < 0.2 && (0.0..=1.).contains(&spark.heat));
            }
        }
    }
}
