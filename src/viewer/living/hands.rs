//! The sword at his side, drawing it and putting it away. How his arm does it
//! is in `combat::gird`.
use super::*;
use crate::combat::Make;

#[derive(Default)]
pub(super) struct Hands {
    /// He had laid it aside in the last picture.
    aside: bool,
    /// Seconds by which his clock is ahead behind a page.
    ahead: f32,
}

impl System for Hands {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let lost = now.bout.as_ref().and_then(|bout| bout.duel.lost());
        let offer = lost.map(|at| Offer {
            at,
            reach: 1.4,
            line: "Pick up your sword",
            id: 0,
        });
        offer.into_iter().collect()
    }

    fn take(&mut self, _id: usize, now: &mut Now) -> Result<()> {
        if let Some(bout) = &mut now.bout {
            bout.duel.regain();
        }
        now.parish.man.drawn = false;
        Ok(())
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key != K::KeyZ {
            return Ok(false);
        }
        let duel = now.bout.as_ref().map(|bout| &bout.duel);
        let laden = duel.is_some_and(|duel| duel.laden());
        let lost = duel.is_some_and(|duel| duel.lost().is_some());
        let aside = duel.is_some_and(|duel| duel.laid_aside());
        let man = &mut now.parish.man;
        if man.sword.is_none() {
            now.say("You have no sword");
        } else if lost {
            now.say("Your sword lies on the ground");
        } else if aside {
            now.say("Get up first");
        } else if laden {
            now.say("You need both hands for the trough");
        } else {
            man.drawn = !man.drawn;
        }
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if now.dt > 0. {
            self.ahead = 0.;
        }
        if let Some(his) = frames.first_mut() {
            his.time += self.ahead;
        }
        let man = &now.parish.man;
        // Bread or a cup goes down before that hand draws.
        let drawn = man.drawn && !eat::full(man);
        // A sword that has no model yet borrows that of the first.
        let make = (man.sword.as_ref()).map(|sword| Make::of(&sword.kind).unwrap_or_default());
        if let Some(bout) = &mut now.bout {
            // On a page he is seen as he will be when it closes. His body and
            // his clothes follow a jump of his clock.
            if now.dt == 0. && bout.duel.change(make, drawn) {
                bout.anew();
                self.ahead += 1.;
            }
            bout.duel.gird(make, drawn);
            let aside = bout.duel.laid_aside();
            let before = std::mem::replace(&mut self.aside, aside);
            if aside && !before {
                now.say("You lay your sword aside");
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Sort;
    use glam::Vec2;

    #[test]
    fn every_sword_that_he_can_own_can_be_held() {
        let kinds = Kinds::read().unwrap();
        let swords = kinds.iter().filter(|kind| kind.sort == Sort::Sword);
        for kind in swords.filter(|kind| kind.id != "durham") {
            let make = Make::of(&kind.id).expect("a sword without a model");
            assert!((make.mass - kind.kilograms).abs() < 0.005, "{}", kind.id);
        }
    }

    #[test]
    fn he_draws_the_sword_that_he_has() {
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let mut floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        let view = scene::Camera::new(Vec3::Z * 1.6, Vec3::new(0., 5., 1.), 60.).unwrap();
        let mut press = |living: &mut Living| {
            let around = Around {
                floor: &mut floor,
                bout: None,
                errand: None,
                gate: None,
                view,
                lens: view,
                weather: Default::default(),
            };
            assert!(living.press(K::KeyZ, around));
            (living.parish.man.drawn, living.cue().map(|cue| cue.0))
        };
        assert_eq!(press(&mut living), (true, None));
        assert_eq!(press(&mut living), (false, None));
        living.parish.man.sword = None;
        assert_eq!(press(&mut living), (false, Some("You have no sword")));
    }
}
