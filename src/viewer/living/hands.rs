//! The sword at his side in its scabbard, drawing it and putting it away. How
//! his arm does it is in `combat::gird`.
use super::*;
use crate::{
    combat::{Duel, Make},
    parish::Man,
    people::{Rigid, joint::WAIST},
};
use glam::{Mat3, Quat};

/// What holds a bare blade: a sleeve of leather, and as its second part the
/// strap by which it hangs on the belt.
const LOOP: &str = "sword-loop";
const STRAP: usize = 1;
const HOLDER: objects::Holder = ("hands", 0);

/// Where the scabbard or the loop is.
#[derive(Clone, Copy)]
struct Sheath {
    /// As his waist sees it, and the place on his belt.
    at: Rigid,
    belt: Vec3,
    /// Where he has laid the sword.
    laid: Option<Rigid>,
}

#[derive(Default)]
pub(super) struct Hands {
    sheath: Option<Sheath>,
    /// He had laid it aside in the last picture.
    aside: bool,
    /// Seconds by which his clock is ahead behind a page.
    ahead: f32,
}

/// Every sword has a scabbard of its own shape. An empty one could be for any
/// of them.
fn scabbard(man: &Man, objects: &Objects) -> String {
    let own = (man.sword.as_ref()).map(|sword| format!("scabbard-{}", sword.kind));
    let own = own.filter(|name| objects.count(name) > 0);
    own.unwrap_or_else(|| "scabbard".into())
}

/// The strap lies round the belt, before his body. Before his first step it
/// hangs nowhere yet, and any side will do.
fn strap(belt: Vec3) -> Rigid {
    let inwards = -belt.with_z(0.).normalize_or(Vec3::X);
    let along = inwards.cross(Vec3::Z);
    Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(along, inwards, Vec3::Z)),
        offset: belt,
    }
}

impl Hands {
    /// He sits on a horse in this picture, which has it somewhere else than it
    /// would be on foot.
    pub fn astride(&mut self, bout: &Bout) {
        if let Some((sheath, at)) = self.sheath.as_mut().zip(bout.sheath()) {
            (sheath.at, sheath.belt) = (at, Duel::belt_of(at));
        }
    }

    /// Where the scabbard or the loop is seen, by his waist.
    #[cfg(test)]
    pub fn hangs(&self) -> Option<Rigid> {
        self.sheath.map(|sheath| sheath.at)
    }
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
        let aside = duel.is_some_and(|duel| duel.laid_aside().is_some());
        // Held down it still means that he gives up.
        if duel.is_some_and(|duel| duel.has_wood()) {
            return Ok(true);
        }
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
        let make = man.sword.as_ref().and_then(|sword| Make::of(&sword.kind));
        if let Some(bout) = &mut now.bout {
            // On a page he is seen as he will be when it closes. His body and
            // his clothes follow a jump of his clock.
            if now.dt == 0. && bout.duel.change(make, drawn) {
                bout.anew();
                self.ahead += 1.;
            }
            bout.duel.sling(man.scabbard.is_some());
            bout.duel.gird(make, drawn);
            let laid = bout.duel.laid_aside();
            self.sheath = bout.sheath().map(|at| Sheath {
                at,
                belt: bout.duel.belt(),
                laid,
            });
            let before = std::mem::replace(&mut self.aside, laid.is_some());
            if laid.is_some() && !before && man.sword.is_some() {
                now.say("You lay your sword beside you");
            }
        }
        Ok(())
    }

    fn show(&self, parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        let man = &parish.man;
        let Some((sheath, his)) = self.sheath.zip(pose.actors.first()) else {
            return;
        };
        let waist = his.joint(WAIST);
        let hangs = waist.then(sheath.at);
        if man.scabbard.is_some() {
            let at = sheath.laid.unwrap_or(hangs);
            objects.put(&scabbard(man, objects), HOLDER, at.matrix());
        } else if man.sword.is_some() {
            objects.put(LOOP, HOLDER, hangs.matrix());
            let strap = waist.then(strap(sheath.belt));
            objects.part(LOOP, HOLDER, STRAP, strap.matrix());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        motion::Time,
        parish::{At, Slot, Sort, Thing},
    };
    use glam::Vec2;

    #[test]
    fn every_sword_that_he_can_own_can_be_held() {
        let kinds = Kinds::read().unwrap();
        for kind in kinds.iter().filter(|kind| kind.sort == Sort::Sword) {
            let make = Make::of(&kind.id).expect("a sword without a model");
            assert!((make.mass - kind.kilograms).abs() < 0.005, "{}", kind.id);
        }
    }

    #[test]
    fn a_strap_has_a_place_before_he_has_taken_his_first_step() {
        // Nothing hangs at his side yet, and he has been put on a cart.
        let nowhere = Rigid {
            offset: -16. * Vec3::Z,
            ..Rigid::ID
        };
        let at = strap(Duel::belt_of(nowhere)).matrix();
        assert!(
            at.is_finite() && (at.determinant() - 1.).abs() < 1e-4,
            "{at}"
        );
    }

    #[test]
    fn something_carries_his_sword_and_a_new_scabbard_is_seen_at_once() {
        let models = crate::scene::objects::list().unwrap();
        let room = "fixtures/room/room.json".as_ref();
        let scene = Scene::load_for_view(room, None, &[], &[], &models).unwrap();
        let mut objects = Objects::new(&scene);
        let mut pose = scene.pose(Time::default()).unwrap();
        pose.actors = vec![crate::people::tests::level(0.).sample(0.)];
        let sheath = Sheath {
            at: Rigid::ID,
            belt: Vec3::new(0.17, -0.12, 1.),
            laid: None,
        };
        let hands = Hands {
            sheath: Some(sheath),
            ..Hands::default()
        };
        let kinds = Kinds::read().unwrap();
        let mut parish = Parish::begin(&kinds, &[]);
        let mut seen = |hands: &Hands, parish: &Parish| {
            hands.show(parish, &mut objects, &mut pose);
            let all = [
                LOOP,
                "scabbard",
                "scabbard-durham",
                "scabbard-forfeit",
                "scabbard-long",
            ];
            let all = all.map(|name| objects.place(name, HOLDER));
            objects.show(&mut pose);
            assert!(all.iter().flatten().count() < 2);
            all.iter().position(|at| at.is_some())
        };
        assert_eq!(seen(&hands, &parish), Some(0));
        (parish.man).receive(Thing::new("scabbard"), &kinds);
        assert_eq!(seen(&hands, &parish), Some(1));
        for (kind, there) in [("durham", 2), ("forfeit", 3), ("long", 4)] {
            parish.man.sword = Some(Thing::new(kind));
            assert_eq!(seen(&hands, &parish), Some(there));
        }
        // An empty one hangs there as well, and nothing without a girdle.
        assert!(parish.man.pack_up(At::Sword));
        assert_eq!(seen(&hands, &parish), Some(1));
        assert!(parish.man.take_off(Slot::Girdle));
        assert_eq!(seen(&hands, &parish), None);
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
                marvel: None,
            };
            assert!(living.press(K::KeyZ, around));
            (living.parish.man.drawn, living.cue().map(|cue| cue.0))
        };
        assert_eq!(press(&mut living), (true, None));
        assert_eq!(press(&mut living), (false, None));
        living.parish.man.sword = Some(Thing::new("long"));
        assert_eq!(press(&mut living), (true, None));
        assert_eq!(press(&mut living), (false, None));
        living.parish.man.sword = None;
        assert_eq!(press(&mut living), (false, Some("You have no sword")));
    }

    /// He girds it on while the one that he had is in his hand.
    #[test]
    fn another_sword_is_in_his_hand_as_the_last_one_was() {
        let mut living = Living::new(vec!["william".into()], &[], None).unwrap();
        let mut floor = Footing::level([Vec2::splat(-9.), Vec2::splat(9.)], Vec2::ZERO).unwrap();
        let view = scene::Camera::new(Vec3::Z * 1.6, Vec3::new(0., 5., 1.), 60.).unwrap();
        for kind in ["castile", "long"] {
            living.parish.man.sword = Some(Thing::new(kind));
            living.parish.man.drawn = true;
            let around = Around {
                floor: &mut floor,
                bout: None,
                errand: None,
                gate: None,
                view,
                lens: view,
                weather: Default::default(),
                marvel: None,
            };
            let mut frames = vec![crate::people::tests::level(0.).sample(0.)];
            living.advance(0., around, &mut frames).unwrap();
            assert!(living.parish.man.drawn, "{kind}");
        }
    }
}
