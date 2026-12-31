//! The fire at the head of one torch: how well it burns in this weather, how
//! wet its cloth is, how long it glows and smokes when it is out, and what is
//! seen and heard of all that.
use super::{plume::Plume, sparks::Sparks};
use crate::renderer::{Flame, Spark};
use glam::Vec3;

/// Seconds in which it catches, and in which it goes out.
const CATCHES: f32 = 1.1;
const DIES: f32 = 0.3;
/// The cloth takes up water, or dries, in so many seconds. R
const SOAKS: f32 = 14.;
/// Seconds in which the head has cooled down and the smoke has thinned out by
/// two thirds. R
const COOLS: f32 = 13.;
const CLEARS: f32 = 7.;
/// Smoke of a torch that burns well, against one that has just gone out.
const THIN: f32 = 0.08;
/// Of the daylight, so much falls on smoke in a house. After a door it is as
/// light as it should be in about so many seconds. R
const INDOORS: f32 = 0.08;
const PASSES: f32 = 0.4;
/// What is less than this is not seen.
const NONE: f32 = 0.015;
/// Its eddies begin again after so many seconds.
const ROUND: f32 = 512.;
/// Seconds of one look, in which a spark draws a line.
const LOOK: f32 = 1. / 125.;

/// How it is with the torch in this picture.
#[derive(Clone, Copy)]
pub(super) struct Moment {
    /// Where the flame stands on it.
    pub root: Vec3,
    pub lit: bool,
    /// How large a flame its cloth still feeds, up to one.
    pub feeds: f32,
    /// How hard it rains on it, up to one for a downpour. None under a roof.
    pub rain: Option<f32>,
    /// Between head and shoulders of whoever carries it.
    pub throat: Option<Vec3>,
}

#[derive(Default)]
pub(super) struct Fire {
    /// How large the flame is, up to one.
    burns: f32,
    /// How hot the head is and how thick the smoke, up to one.
    glows: f32,
    smokes: f32,
    day: f32,
    /// How wet the cloth is. At one the fire goes out.
    damp: f32,
    /// How loud the drops hiss on it, and how fast it goes through the air.
    pub hiss: f32,
    pub air: f32,
    clock: f32,
    plume: Plume,
    sparks: Sparks,
    last: Option<Vec3>,
    seen: Option<Flame>,
}

impl Fire {
    pub fn shift(&mut self, by: Vec3) {
        self.plume.shift(by);
        self.sparks.shift(by);
        self.last = self.last.map(|at| at + by);
        self.seen.iter_mut().for_each(|flame| flame.shift(by));
    }

    /// It has burned for a while, and no two of them alike.
    pub fn burning(copy: u64) -> Self {
        Self {
            burns: 1.,
            glows: 1.,
            smokes: THIN,
            clock: 37. * (copy % 13) as f32,
            ..Self::default()
        }
    }

    /// One picture goes by. Returns whether the rain has put it out.
    pub fn go(&mut self, now: Moment, dt: f32) -> bool {
        let rain = now.rain.unwrap_or(0.);
        let drops = rain * (1. + 0.25 * rain);
        self.damp += (drops - self.damp) * (1. - (-dt / SOAKS).exp());
        let drowned = now.lit && self.damp >= 1.;
        let lit = now.lit && !drowned;

        let before = self.burns;
        let goal = if lit {
            now.feeds * (1. - 0.55 * self.damp)
        } else {
            0.
        };
        let seconds = if goal > before { CATCHES } else { DIES };
        self.burns += (goal - before).clamp(-dt / seconds, dt / seconds);
        if lit {
            let warm = self.glows + dt / 1.5;
            (self.glows, self.smokes) = (warm.min(1.), self.smokes.max(THIN));
            self.smokes += (THIN - self.smokes) * (1. - (-dt / 1.5).exp());
        } else {
            if now.lit || before > 0.6 {
                self.smokes = 1.;
            }
            self.glows *= (-dt / COOLS * (1. + 4. * self.damp.min(1.))).exp();
            self.smokes *= (-dt / CLEARS).exp();
        }
        // Drops turn to steam on what is hot.
        let hiss = (3. * rain).min(1.) * self.glows.max(self.burns);
        self.hiss = if drowned { 1. } else { hiss };
        let day = if now.rain.is_some() { 1. } else { INDOORS };
        let share = self.last.map_or(1., |_| 1. - (-dt / PASSES).exp());
        self.day += (day - self.day) * share;

        self.clock = (self.clock + dt) % ROUND;
        let was = self.last.replace(now.root).unwrap_or(now.root);
        // He was set down somewhere else.
        let way = if was.distance(now.root) > 0.4 + 9. * dt {
            [now.root; 2]
        } else {
            [was, now.root]
        };
        if dt > 0. {
            let speed = way[0].distance(way[1]) / dt;
            self.air += (speed - self.air) * (1. - (-dt / 0.06).exp());
        }
        self.sparks.go(way, now.throat, self.burns, dt);
        let (line, was) = self.plume.follow(now.root, self.burns, dt);
        let flame = Flame {
            line,
            was,
            clock: self.clock,
            power: (6. * self.burns).min(1.),
            size: self.burns,
            glow: self.glows,
            smoke: self.smokes,
            day: self.day,
            lantern: None,
            coals: None,
        };
        self.seen = Some(flame).filter(|_| self.burns.max(self.glows).max(self.smokes) > NONE);
        drowned
    }

    /// It was somewhere out of sight, or has no fire of its own any more.
    pub fn clear(&mut self) {
        *self = Self::default();
    }

    pub fn burst(&mut self, count: usize) {
        if let Some(at) = self.last {
            self.sparks.burst(at, count);
        }
    }

    /// What is seen of it. None when there is nothing.
    pub fn flame(&self) -> Option<Flame> {
        self.seen
    }

    pub fn sparks(&self) -> impl Iterator<Item = Spark> + '_ {
        self.sparks.seen(LOOK)
    }

    /// How large its flame is, up to one, and where it stands.
    pub fn burns(&self) -> Option<(f32, Vec3)> {
        Some((self.burns, self.last?))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// So many seconds of it at so many pictures a second. Returns when the
    /// rain has put it out.
    fn go_on(fire: &mut Fire, lit: bool, rain: f32, seconds: f32, hz: f32) -> Option<f32> {
        let now = Moment {
            root: Vec3::Z * 1.7,
            lit,
            feeds: 1.,
            rain: Some(rain),
            throat: None,
        };
        (0..(seconds * hz).round() as usize)
            .find(|_| fire.go(now, 1. / hz))
            .map(|i| i as f32 / hz)
    }

    #[test]
    fn a_downpour_puts_it_out_and_a_drizzle_does_not() {
        for hz in [30., 60., 144.] {
            let mut fire = Fire::default();
            assert_eq!(go_on(&mut fire, true, 0., 3., hz), None);
            assert_eq!(fire.burns, 1.);
            // Drizzle, then steady rain, for ten minutes each.
            assert_eq!(go_on(&mut fire, true, 0.13, 600., hz), None);
            let drizzle = fire.burns;
            assert_eq!(go_on(&mut fire, true, 0.52, 600., hz), None);
            let steady = fire.burns;
            println!("{hz}: {drizzle:.2} in drizzle, {steady:.2} in steady rain");
            assert!(drizzle > 0.9 && (0.5..0.8).contains(&steady));
            assert!(fire.hiss > 0.5);
            // A dry torch lasts for a while even in a downpour.
            let mut fire = Fire::default();
            go_on(&mut fire, true, 0., 3., hz);
            let out = go_on(&mut fire, true, 1., 90., hz).unwrap();
            println!("{hz}: out after {out:.1} seconds of a downpour");
            assert!((18.0..28.).contains(&out));
        }
    }

    #[test]
    fn it_smokes_and_glows_for_a_while_after_it_has_gone_out() {
        let seen = |hz: f32| {
            let mut fire = Fire::default();
            assert!(fire.flame().is_none());
            go_on(&mut fire, true, 0., 5., hz);
            let all: [_; 60] = std::array::from_fn(|_| {
                go_on(&mut fire, false, 0., 1., hz);
                (fire.flame()).map_or([0.; 3], |f| [f.size, f.glow, f.smoke])
            });
            all
        };
        let best = seen(600.);
        let [size, glow, smoke] = best[0];
        assert!(size == 0. && glow > 0.85 && smoke > 0.75);
        assert!(best[19][1] > 0.15 && best[19][2] < 0.12 && best[59] == [0.; 3]);
        for hz in [30., 60., 144.] {
            let same = |(a, b): (f32, f32)| (a - b).abs() < 0.04;
            for (a, b) in seen(hz).into_iter().zip(best) {
                assert!(a.into_iter().zip(b).all(same), "{hz}: {a:?} {b:?}");
            }
        }
    }
}
