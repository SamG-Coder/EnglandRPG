//! The hot gas above a torch. It leaves the head with the speed of the hand,
//! which the air soon takes, and rises. So the flame stands upright at rest,
//! leans back when he walks and streams behind him when he runs.
use crate::renderer::FLAME_POINTS;
use glam::{Vec3, Vec4};
use std::collections::VecDeque;

/// Metres of flame that are drawn.
const LENGTH: f32 = 0.46;
/// Hot gas climbs at RISE times the root of its height, and from SEED on.
/// See torching in burn.comp.
const RISE: f32 = 4.2;
const SEED: f32 = 0.012;
/// Smoke of embers climbs at this share of it.
const COOL: f32 = 0.42;
/// Seconds in which the air takes most of the speed that the hand gave it.
const DRAG: f32 = 0.07;
/// Seconds from which the speed of the hand is taken, to either side.
const GLANCE: f32 = 0.025;
/// Seconds after which no gas is left, and between two looks at its way.
const SPAN: f32 = 0.8;
const STEP: f32 = 0.004;

#[derive(Debug, Default)]
pub(in crate::viewer::living) struct Plume {
    /// How long ago the root of the flame was where, latest first.
    past: VecDeque<(f32, Vec3)>,
    rise: f32,
}

impl Plume {
    pub fn shift(&mut self, by: Vec3) {
        self.past.iter_mut().for_each(|(_, at)| *at += by);
    }

    /// The root is there now, after so many seconds, and burns this well.
    /// Returns points at equal distances along the middle of the flame, with
    /// the age of the gas, and where this gas was so many seconds ago.
    pub fn follow(
        &mut self,
        root: Vec3,
        burns: f32,
        dt: f32,
    ) -> ([Vec4; FLAME_POINTS], [Vec3; FLAME_POINTS]) {
        self.rise = RISE * (COOL + (1. - COOL) * burns.clamp(0., 1.).sqrt());
        // He was set down somewhere else.
        let far = |(_, last): &(f32, Vec3)| last.distance(root) > 0.4 + 9. * dt;
        if self.past.front().is_some_and(far) {
            self.past.clear();
        }
        if dt > 0. || self.past.is_empty() {
            for (age, _) in &mut self.past {
                *age += dt;
            }
            self.past.push_front((0., root));
        } else if let Some((_, last)) = self.past.front_mut() {
            *last = root;
        }
        while self.past.len() > 2 && self.past[self.past.len() - 2].0 > SPAN + GLANCE {
            self.past.pop_back();
        }

        let apart = LENGTH / (FLAME_POINTS - 1) as f32;
        let mut last = self.gas(0., 0.);
        let mut line = [last.extend(0.); FLAME_POINTS];
        let (mut k, mut far) = (1, 0.);
        for i in 0..(SPAN / STEP) as usize {
            let age = STEP * i as f32;
            let next = self.gas(age + STEP, 0.);
            let span = next.distance(last);
            while k < FLAME_POINTS && far + span >= apart * k as f32 {
                let t = (apart * k as f32 - far) / span;
                line[k] = last.lerp(next, t).extend(age + STEP * t);
                k += 1;
            }
            (far, last) = (far + span, next);
        }
        (line, line.map(|p| self.gas(p.w, dt)))
    }

    /// Where gas was this long before now, if it leaves or left the root so
    /// long ago.
    fn gas(&self, age: f32, before: f32) -> Vec3 {
        let (late, early) = ((age - GLANCE).max(0.), age + GLANCE);
        let speed = (self.root(late) - self.root(early)) / (early - late);
        let flown = (age - before).max(0.);
        let gone = DRAG * (1. - (-flown / DRAG).exp());
        let up = SEED.sqrt() + 0.5 * self.rise * flown;
        self.root(age.max(before)) + speed * gone + Vec3::Z * (up * up - SEED)
    }

    fn root(&self, age: f32) -> Vec3 {
        let i = self.past.partition_point(|&(then, _)| then < age);
        let place = |i: usize| self.past[i].1;
        if i == 0 {
            return place(0);
        }
        if i == self.past.len() {
            return place(i - 1);
        }
        let [a, b] = [i - 1, i].map(|i| self.past[i].0);
        place(i - 1).lerp(place(i), (age - a) / (b - a))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The line after two seconds of a movement, at so many pictures a second.
    fn after(hz: f32, way: impl Fn(f32) -> Vec3) -> [Vec4; FLAME_POINTS] {
        let mut plume = Plume::default();
        let mut line = plume.follow(way(0.), 1., 0.).0;
        for i in 1..=(2. * hz) as usize {
            line = plume.follow(way(i as f32 / hz), 1., 1. / hz).0;
        }
        line
    }

    fn lean(line: &[Vec4; FLAME_POINTS]) -> f32 {
        let along = (line[FLAME_POINTS - 1] - line[0]).truncate();
        along.y.atan2(along.z).to_degrees()
    }

    #[test]
    fn it_stands_upright_leans_back_in_a_walk_and_streams_in_a_run() {
        let at = |speed: f32| after(60., move |t| Vec3::new(3., -speed * t, 1.8));
        let [still, walk, run] = [0., 1.4, 4.5].map(at);
        println!(
            "{:.0} {:.0} {:.0} degrees",
            lean(&still),
            lean(&walk),
            lean(&run)
        );
        assert!(lean(&still).abs() < 0.1);
        assert!((25.0..50.).contains(&lean(&walk)));
        assert!((60.0..85.).contains(&lean(&run)));
        for line in [still, walk, run] {
            for pair in line.windows(2) {
                let apart = (pair[1] - pair[0]).truncate().length();
                assert!((0.05..0.067).contains(&apart) && pair[1].w > pair[0].w);
            }
        }
    }

    #[test]
    fn it_is_the_same_at_any_frame_rate() {
        // A walk with a swinging arm and a turn on the way.
        let way = |t: f32| {
            let turn = 0.9 * t;
            let sway = 0.04 * (6. * t).sin();
            Vec3::new(
                1.4 * turn.sin() + sway,
                -1.4 * t,
                1.8 + 0.03 * (12. * t).cos(),
            )
        };
        let best = after(240., way);
        for hz in [30., 60., 144.] {
            let line = after(hz, way);
            for (a, b) in line.iter().zip(&best) {
                let off = (*a - *b).truncate().length();
                assert!(off < 0.006 && (a.w - b.w).abs() < 0.004, "{hz}: {off}");
            }
        }
    }

    #[test]
    fn it_begins_anew_where_he_is_set_down() {
        let mut plume = Plume::default();
        for i in 0..60 {
            plume.follow(Vec3::new(0., -0.05 * i as f32, 1.8), 1., 1. / 60.);
        }
        let (line, _) = plume.follow(Vec3::new(20., 4., 1.8), 1., 1. / 60.);
        assert!(lean(&line).abs() < 0.1 && line[0].x == 20.);
        // And it stays as it is while the time stands still.
        let (same, was) = plume.follow(Vec3::new(20., 4., 1.8), 1., 0.);
        assert_eq!(same, line);
        let off = |(now, was): (&Vec4, Vec3)| now.truncate().distance(was);
        assert!(line.iter().zip(was).map(off).all(|off| off < 1e-4));
    }

    #[test]
    fn it_knows_where_its_gas_was_in_the_last_picture() {
        let dt = 1. / 30.;
        let way = |i: usize| Vec3::new(0., -1.4 * dt * i as f32, 1.8);
        // The second one is always a picture late.
        let [mut plume, mut late] = [(); 2].map(|()| Plume::default());
        plume.follow(way(0), 1., dt);
        for i in 1..60 {
            late.follow(way(i - 1), 1., dt);
            let (line, was) = plume.follow(way(i), 1., dt);
            for (now, was) in line.iter().zip(was) {
                let there = if now.w > dt {
                    late.gas(now.w - dt, 0.)
                } else {
                    way(i - 1)
                };
                assert!(was.distance(there) < 1e-4, "{was} {there}");
            }
        }
    }
}
