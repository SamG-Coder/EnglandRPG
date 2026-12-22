//! Fire that is carried. `Man::torch` is the torch in his left hand, and
//! `Parish::lights` is what the others see by. `Thing::lit` says whether one
//! of them burns. Arms, torches and flames follow that, whoever changes it.
use super::*;
use crate::{
    parish::Thing,
    people::Grasp,
    renderer::{CARRIED, Flame, Spark},
    site::Interior,
};
use bearer::Bearer;
use burn::{Fire, Moment};
use fall::Rod;

mod bearer;
mod burn;
mod fall;
mod lamp;
mod plume;
mod sparks;

/// Seconds that he holds it into a hearth, and after which it has caught.
const HELD: f32 = 1.8;
const CAUGHT: f32 = 0.9;
/// Seconds that he presses it on the ground.
const PRESSED: f32 = 0.6;
/// When so much of it has burned, its flame gets smaller, down to this.
const LATE: f32 = 0.93;
const LAST: f32 = 0.4;
/// Seconds of the village in one picture, after which whatever has gone out
/// is cold.
const LONG: f64 = 120.;

/// Something he does with it that keeps him where he is.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Act {
    /// He holds it into a hearth.
    Light,
    /// He presses it out on the ground, and puts it away.
    PressOut,
}

impl Act {
    fn hold(self) -> Grasp {
        match self {
            Self::Light => Grasp::Lit,
            Self::PressOut => Grasp::Out,
        }
    }
}

/// A torch that nobody holds.
struct Fallen {
    thing: Thing,
    rod: Rod,
    fire: Fire,
    copy: u64,
}

#[derive(Default)]
pub(super) struct Torch {
    /// Everybody in the scene, the player first.
    men: Vec<Bearer>,
    /// What he does, and how long his hand has been where he needs it.
    act: Option<(Act, f32)>,
    fallen: Vec<Fallen>,
    hearths: Vec<Vec3>,
    rooms: Vec<Interior>,
    /// Seconds of the last picture.
    last: f32,
    flames: Vec<Flame>,
    sparks: Vec<Spark>,
}

/// How large a flame it can still feed.
fn feeds(thing: &Thing) -> f32 {
    let late = ((thing.worn - LATE) / (1. - LATE)).clamp(0., 1.);
    1. - (1. - LAST) * late
}

/// It hangs from the hand. A torch stands in it.
fn hangs(thing: &Thing) -> bool {
    thing.kind == "lantern"
}

/// What it looks like.
fn model(thing: &Thing) -> &str {
    if thing.kind == "torch" && !thing.lit && thing.worn == 0. {
        "torch-new"
    } else {
        &thing.kind
    }
}

fn fights(now: &Now) -> bool {
    now.bout.as_ref().is_some_and(|b| b.duel.on_guard())
}

/// Both hands are at the trough, or he lies on the ground.
fn helpless(now: &Now) -> bool {
    (now.bout.as_ref()).is_some_and(|b| b.duel.laden() || b.duel.down())
}

impl Torch {
    pub fn settle(&mut self, scene: &Scene) {
        let men = scene.actors.iter().zip(0..);
        self.men = men.map(|(a, i)| Bearer::new(a.walk.clone(), i)).collect();
        let fires = scene.hearths().iter();
        self.hearths = fires.map(|f| Vec3::new(f[0], f[1], f[2])).collect();
        self.rooms = (scene.site.as_ref()).map_or(vec![], |site| site.interiors.clone());
    }

    /// All the flames that somebody hears who stands there.
    pub fn heard(&self, ears: scene::Camera) -> crate::sound::Flame {
        let mut all = crate::sound::Flame::default();
        let right = ears.forward.cross(Vec3::Z).normalize_or_zero();
        let men = self.men.iter().map(|man| &man.fire);
        for fire in men.chain(self.fallen.iter().map(|it| &it.fire)) {
            let Some((burns, at)) = fire.burns() else {
                continue;
            };
            let way = at - ears.eye;
            // As loud as it is at arm's length.
            let near = 0.36 / way.length_squared().max(0.36);
            let loud = near.sqrt() * burns;
            all.side += loud * way.normalize_or_zero().dot(right);
            all.air += loud * fire.air;
            all.burns += loud;
            all.hiss += near.sqrt() * fire.hiss;
        }
        if all.burns > 0. {
            all.side /= all.burns;
            all.air /= all.burns;
        }
        all
    }

    /// Whatever is in his hand falls to the ground.
    fn let_fall(&mut self, now: &mut Now) {
        let Some(thing) = now.parish.man.torch.take() else {
            return;
        };
        let own = if hangs(&thing) {
            None
        } else {
            self.men[0].let_go()
        };
        match own {
            Some(([at, was], fire, copy)) => self.fallen.push(Fallen {
                thing,
                rod: Rod::let_go(at, was, self.last),
                fire,
                copy,
            }),
            // It was still at his belt, or he hangs a lantern there.
            None => now.parish.man.carry(thing),
        }
    }

    /// He goes on with what he is about to do.
    fn go_on(&mut self, now: &mut Now) {
        let near = |act: Act| self.men[0].near(act.hold());
        let Some((act, seconds)) = &mut self.act else {
            return;
        };
        if near(*act) {
            *seconds += now.dt;
        }
        let man = &mut now.parish.man;
        let Some(torch) = &mut man.torch else {
            self.act = None;
            return;
        };
        match act {
            Act::Light => {
                if *seconds >= CAUGHT && !torch.lit {
                    torch.lit = true;
                    self.men[0].fire.burst(6);
                }
                if *seconds >= HELD {
                    self.act = None;
                }
            }
            Act::PressOut => {
                if *seconds > 0. && torch.lit {
                    torch.lit = false;
                    self.men[0].fire.burst(14);
                }
                if *seconds >= PRESSED {
                    self.act = None;
                    if let Some(torch) = man.torch.take() {
                        man.carry(torch);
                    }
                }
            }
        }
    }
}

impl System for Torch {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let man = &now.parish.man;
        let burns = |t: &&Thing| now.kinds.of(t).is_some_and(|k| k.burns.is_some());
        let cold = man.torch.as_ref().filter(burns).filter(|t| !t.lit && t.worn < 1.);
        let Some(cold) = cold.filter(|_| self.act.is_none() && !fights(now) && !helpless(now))
        else {
            return vec![];
        };
        let line = match hangs(cold) {
            true => "Light the lantern",
            false => "Light the torch",
        };
        let offer = |(id, fire): (usize, &Vec3)| Offer {
            at: *fire + Vec3::Z * 0.4,
            reach: 1.3,
            line,
            id,
        };
        self.hearths.iter().enumerate().map(offer).collect()
    }

    fn take(&mut self, _: usize, _: &mut Now) -> Result<()> {
        self.act = Some((Act::Light, 0.));
        Ok(())
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        if key != K::KeyL {
            return Ok(false);
        }
        if self.act.is_some() || self.men.is_empty() {
            return Ok(true);
        }
        let torch = now.parish.man.torch.as_ref();
        let burns = torch.map(|torch| torch.lit && !hangs(torch));
        match burns {
            Some(true) if fights(now) => self.let_fall(now),
            Some(true) => self.act = Some((Act::PressOut, 0.)),
            Some(false) => {
                let man = &mut now.parish.man;
                if let Some(torch) = man.torch.take() {
                    man.carry(torch);
                }
            }
            None if helpless(now) => now.say("Your hands are not free"),
            None => {
                let burns = |t| now.kinds.of(t).is_some_and(|kind| kind.burns.is_some());
                let man = &mut now.parish.man;
                match man.pack.iter().position(burns) {
                    Some(at) => {
                        man.use_from_pack(at, now.kinds);
                    }
                    None => now.say("You have no torch"),
                }
            }
        }
        Ok(true)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if self.men.is_empty() {
            return Ok(());
        }
        // Nothing burns in a pack.
        for thing in &mut now.parish.man.pack {
            thing.lit = false;
        }
        if helpless(now) {
            self.let_fall(now);
        }
        if fights(now) || helpless(now) {
            self.act = None;
        }
        self.go_on(now);

        let (dt, passed) = (now.dt, now.passed);
        let (lens, rooms, weather) = (now.lens.eye, &self.rooms, now.weather);
        let rain = |at: Vec3| match rooms.iter().any(|room| room.margin(at) > 0.) {
            true => 0.,
            false => weather.rate,
        };
        let (parish, kinds) = (&mut *now.parish, now.kinds);
        let mut line = "";
        for (i, (man, frame)) in self.men.iter_mut().zip(frames).enumerate() {
            let own = &mut parish.man.torch;
            let thing = match i {
                0 => own.as_mut(),
                _ => now.cast.get(i).and_then(|who| parish.lights.get_mut(who)),
            };
            let act = self.act.filter(|_| i == 0).map(|(act, _)| act.hold());
            man.go(thing.as_deref(), act, frame, lens, dt);
            let Some(thing) = thing else {
                man.burn(1., rain, dt);
                continue;
            };
            if man.burn(feeds(thing), rain, dt) {
                thing.lit = false;
                line = "The rain has put out your torch";
            }
            // Only he has to look after his own.
            if i == 0 && thing.burn(passed, kinds) {
                line = "Your torch has burned down";
            }
            if passed > LONG && !thing.lit {
                man.quench();
            }
        }
        if !line.is_empty() {
            now.say(line);
        }
        for it in &mut self.fallen {
            it.rod
                .go(dt, |p| now.floor.ground_height(p));
            if it.rod.knock > 0.6 && it.thing.lit {
                it.fire.burst((6. * it.rod.knock) as usize);
            }
            let root = it.rod.at().transform_point3(Vec3::Z * bearer::HEAD);
            let state = Moment {
                root,
                lit: it.thing.lit,
                feeds: feeds(&it.thing),
                rain: rain(root),
                head: None,
            };
            it.thing.lit &= !it.fire.go(state, dt);
            it.thing.burn(passed, kinds);
            if passed > LONG && !it.thing.lit {
                it.fire.clear();
            }
        }
        self.last = dt;

        // Only so many flames fit into one picture, and the nearest count.
        let men = self.men.iter().map(|man| (man.flame(), &man.fire));
        let fallen = (self.fallen.iter()).map(|it| (it.fire.flame(), &it.fire));
        let mut near: Vec<_> = (men.chain(fallen))
            .filter_map(|(flame, fire)| {
                let flame = flame?;
                Some((flame.line[0].truncate().distance(lens), flame, fire))
            })
            .collect();
        near.sort_by(|a, b| a.0.total_cmp(&b.0));
        near.truncate(CARRIED);
        self.flames = near.iter().map(|(_, flame, _)| *flame).collect();
        self.sparks = near.iter().flat_map(|(_, _, fire)| fire.sparks()).collect();
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, pose: &mut Pose) {
        let held = self.men.iter().filter_map(|man| {
            let (thing, [at, _]) = man.shown()?;
            Some((thing, at, man.copy))
        });
        let fallen = (self.fallen.iter()).map(|it| (&it.thing, it.rod.at(), it.copy));
        for (thing, at, copy) in held.chain(fallen) {
            objects.put(model(thing), ("torch", copy), at);
        }
        pose.flames.extend(&self.flames);
        pose.sparks.extend(&self.sparks);
    }

    fn keeps_him(&self) -> bool {
        self.act.is_some()
    }
}

#[cfg(test)]
mod tests;
