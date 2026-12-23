//! Fire that is carried. `Man::torch` is the torch in his left hand, and it
//! burns there. His arm, the torch and the flame follow that.
use super::*;
use crate::{
    parish::{Sort, Thing},
    people::{Aloft, Walk},
    renderer::Flame,
};
use glam::Mat4;
use plume::Plume;
use std::sync::Arc;

mod plume;

/// Seconds that his hand needs to his hip and from there up, and that the
/// torch needs to burn well or to go out.
const REACH: f32 = 0.28;
const LIFT: f32 = 0.60;
const CATCH: f32 = 0.35;
/// From the hand to where the flame stands on the head, in metres.
const HEAD: f32 = 0.55;
/// Metres a second from which he holds it as a runner does, and at which he
/// does so altogether. And the seconds he takes for it.
const RUNS: [f32; 2] = [2.2, 3.6];
const WIDER: f32 = 0.45;
/// Its eddies begin again after so many seconds.
const ROUND: f32 = 512.;

#[derive(Default)]
pub(super) struct Torch {
    walk: Option<Arc<Walk>>,
    arm: Aloft,
    /// How well it burns, up to one.
    burns: f32,
    clock: f32,
    plume: Plume,
    /// Where his feet were in the last picture.
    stood: Option<Vec3>,
    /// It lies on the ground, and his arm goes down without it.
    empty: bool,
    /// Seconds by which his clock is ahead behind a page.
    ahead: f32,
    /// The torch and its flame in this picture.
    shown: Option<(Mat4, Flame)>,
}

impl Torch {
    pub fn settle(&mut self, scene: &Scene) {
        self.walk = scene.actors.first().map(|his| his.walk.clone());
    }

    /// He has put it down.
    pub fn let_go(&mut self) {
        self.empty = true;
    }

    /// Up over the hip, and down again the same way.
    fn raise(&mut self, up: bool, seconds: f32) {
        let (reach, lift) = if up {
            (1., f32::from(self.arm.reach >= 1.))
        } else {
            (f32::from(self.arm.lift > 0.), 0.)
        };
        Self::go(&mut self.arm.reach, reach, seconds, REACH);
        Self::go(&mut self.arm.lift, lift, seconds, LIFT);
        let lit = f32::from(up && self.arm.lift > 0.85);
        Self::go(&mut self.burns, lit, seconds, CATCH);
    }

    /// Go from one value towards another in so many seconds.
    fn go(at: &mut f32, goal: f32, dt: f32, seconds: f32) {
        let step = dt / seconds;
        *at += (goal - *at).clamp(-step, step);
    }
}

impl System for Torch {
    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key != K::KeyL {
            return Ok(false);
        }
        let laden = now.bout.as_ref().is_some_and(|b| b.duel.laden());
        let man = &mut now.parish.man;
        if let Some(torch) = man.torch.take() {
            man.carry(torch);
        } else if laden {
            now.say("You need both hands for the trough");
        } else {
            let fire = |t: &Thing| now.kinds.of(t).is_some_and(|kind| kind.sort == Sort::Fire);
            // He may have one in his other hand that he has just picked up.
            if let Some(torch) = man.held.take_if(|it| fire(it)) {
                man.torch = Some(torch);
            } else if let Some(at) = man.pack.iter().position(fire) {
                man.use_from_pack(at, now.kinds);
            } else {
                now.say("You have no torch");
            }
        }
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let (Some(walk), Some(his)) = (self.walk.clone(), frames.first_mut()) else {
            return Ok(());
        };
        let duel = now.bout.as_ref().map(|b| &b.duel);
        let man = &mut now.parish.man;
        if duel.is_some_and(|d| d.laden())
            && let Some(torch) = man.torch.take()
        {
            man.carry(torch);
        }
        let dt = now.dt;
        let fallen = duel.is_some_and(|d| d.down());
        let up = man.torch.is_some() && !fallen;
        self.empty &= !up;

        let was = self.arm;
        if dt > 0. {
            self.raise(up, dt);
            self.ahead = 0.;
        } else {
            // Behind a page the world stands still, and he is seen on it as
            // he will be. His body and his clothes follow a jump of his clock.
            self.raise(up, 1.);
            self.raise(up, 1.);
            self.ahead += f32::from(self.arm != was);
        }
        his.time += self.ahead;

        let far = self
            .stood
            .map_or(0., |was| (his.root - was).truncate().length());
        self.stood = Some(his.root);
        if dt > 0. && far < 0.4 + 9. * dt {
            let run = ((far / dt - RUNS[0]) / (RUNS[1] - RUNS[0])).clamp(0., 1.);
            Self::go(&mut self.arm.run, run, dt, WIDER);
        }
        self.clock = (self.clock + dt) % ROUND;

        if fallen {
            (self.arm, self.burns) = (Aloft::default(), 0.);
        }
        self.shown = None;
        if self.arm.reach > 0. {
            let torch = walk.raise(his, self.arm);
            let root = torch.transform_point3(Vec3::Z * HEAD);
            let (line, was) = self.plume.follow(root, dt);
            // It is in his hand from the moment his fist is closed.
            if !self.empty && (self.arm.reach >= 1. || self.arm.lift > 0.) {
                let flame = Flame {
                    line,
                    was,
                    clock: self.clock,
                    power: self.burns * self.burns,
                };
                self.shown = Some((torch, flame));
            }
        }
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, pose: &mut Pose) {
        if let Some((torch, flame)) = self.shown
            && objects.put("torch", ("torch", 0), torch)
            && flame.power > 0.
        {
            pose.flames.push(flame);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{footing::EYE, people::tests::level};
    use glam::Vec2;

    /// One man alone, and what the torch does with him.
    struct Alone {
        living: Living,
        floor: Footing,
        walk: Arc<Walk>,
        /// His clock in the last picture.
        time: f32,
    }

    impl Alone {
        fn new() -> Self {
            let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
            let walk = Arc::new(level(0.));
            living.systems.torch.walk = Some(walk.clone());
            Self {
                living,
                floor: Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap(),
                walk,
                time: 0.,
            }
        }

        fn around(&mut self) -> (Around<'_>, &mut Living) {
            let view = scene::Camera::new(Vec3::Z * EYE, Vec3::new(0., -5., EYE), 60.).unwrap();
            let around = Around {
                floor: &mut self.floor,
                bout: None,
                errand: None,
                gate: None,
                view,
                lens: view,
                weather: Default::default(),
            };
            (around, &mut self.living)
        }

        fn press(&mut self) {
            let (around, living) = self.around();
            assert!(living.press(K::KeyL, around));
        }

        /// Returns where the torch is, and how strongly it burns.
        fn go_on(&mut self, dt: f32) -> Option<(Vec3, f32)> {
            let mut frames = vec![self.walk.sample(0.)];
            let (around, living) = self.around();
            living.advance(dt, around, &mut frames).unwrap();
            self.time = frames[0].time;
            let (torch, flame) = self.living.systems.torch.shown?;
            Some((torch.w_axis.truncate(), flame.power))
        }
    }

    #[test]
    fn l_takes_it_in_hand_and_puts_it_away_and_nothing_is_lost() {
        let mut it = Alone::new();
        let before = it.living.parish.man.clone();
        assert_eq!(it.go_on(0.02), None);
        it.press();
        let man = &it.living.parish.man;
        assert!(man.pack.is_empty() && man.torch == Some(Thing::new("torch")));
        for _ in 0..100 {
            it.go_on(0.02);
        }
        let (_, power) = it.go_on(0.02).unwrap();
        assert_eq!(power, 1.);
        it.press();
        assert_eq!(it.living.parish.man, before);
        for _ in 0..100 {
            it.go_on(0.02);
        }
        assert_eq!(it.go_on(0.02), None);
        // What he puts down leaves his hand at once.
        it.press();
        for _ in 0..100 {
            it.go_on(0.02);
        }
        it.living.parish.man.torch = None;
        it.living.systems.torch.let_go();
        assert_eq!(it.go_on(0.02), None);
        assert!(it.living.systems.torch.arm.lift > 0.9);
        // On the page he is seen with it at once, and his arm goes with it.
        for (torch, time) in [(None, 1.), (Some(Thing::new("torch")), 2.), (None, 3.)] {
            it.living.parish.man.torch = torch.clone();
            for _ in 0..3 {
                let seen = it.go_on(0.).map(|(_, power)| power);
                assert_eq!((seen, it.time), (torch.as_ref().map(|_| 1.), time));
            }
        }
        it.go_on(0.02);
        assert_eq!(it.time, 0.);
        // One that he has just picked up needs not go into the pack before.
        let man = &mut it.living.parish.man;
        man.pack.clear();
        man.hold(Thing::new("torch"));
        it.press();
        let man = &mut it.living.parish.man;
        assert!(man.held.is_none() && man.torch.take().is_some());
        // Without one he only hears so, and other things stay in his hand.
        man.hold(Thing::new("loaf"));
        it.press();
        assert_eq!(it.living.cue().unwrap().0, "You have no torch");
        let man = &it.living.parish.man;
        assert!(man.torch.is_none() && man.held.is_some());
    }

    #[test]
    fn it_comes_up_the_same_way_at_any_frame_rate() {
        let seen = |hz: usize| {
            let mut it = Alone::new();
            it.press();
            let mut all = vec![];
            for i in 1..=2 * hz {
                let now = it.go_on(1. / hz as f32);
                if i % (hz / 6) == 0 {
                    all.push(now);
                }
            }
            all
        };
        let best = seen(600);
        assert!(best[0].is_none() && best.last().unwrap().unwrap().1 == 1.);
        for hz in [30, 60, 144] {
            for (i, (a, b)) in seen(hz).into_iter().zip(&best).enumerate() {
                let (Some((at, power)), Some((there, strong))) = (a, *b) else {
                    assert_eq!(a.is_some(), b.is_some(), "{hz} at {i}");
                    continue;
                };
                let off = at.distance(there);
                assert!(
                    off < 0.06 && (power - strong).abs() < 0.15,
                    "{hz} at {i}: {off}"
                );
            }
        }
    }
}
