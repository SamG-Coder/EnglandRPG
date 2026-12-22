//! Fire that is carried. `Man::torch` is the torch in his left hand, and
//! `Parish::lights` is what the others see by. `Thing::lit` says whether one
//! of them burns. Arms, torches and flames follow that, whoever changes it.
use super::*;
use crate::{
    parish::{Man, Thing},
    people::{Grasp, joint},
    renderer::{CARRIED, Flame, Spark},
};
use bearer::Bearer;
use burn::{Fire, Moment};
use fall::Rod;
use glam::Vec2;
use walls::Walls;

mod bearer;
mod burn;
mod fall;
mod lamp;
mod plume;
mod sparks;
mod walls;

/// Seconds that he holds it into a hearth, and after which it has caught.
const HELD: f32 = 1.8;
const CAUGHT: f32 = 0.9;
/// Seconds that he presses it on the ground.
const PRESSED: f32 = 0.6;
/// How near his feet have to be to a hearth and to a torch on the ground to
/// think of them, in metres.
const HEARTH: f32 = 1.3;
const GROUND: f32 = 1.2;
/// Where he has the fire, or the shaft, when his hand is there: so far to his
/// left and ahead. The shaft points that far to his left. See aloft.rs.
const FIRE: Vec2 = Vec2::new(0.12, 0.78);
const SHAFT: Vec2 = Vec2::new(0.30, 0.36);
const SLANT: f32 = 0.20;
/// Other sides from which he does it if there is no room, in radians.
const ROUND: [f32; 11] = [0., 0.4, -0.4, 0.8, -0.8, 1.2, -1.2, 1.7, -1.7, 2.3, -2.3];
/// He gives up if he has not got there after so many seconds.
const PATIENCE: f32 = 6.;
/// So many lie about at most. The first one goes away for the next.
const LYING: usize = 3;
/// From the middle of one to a wall beside it, in metres.
const THICK: f32 = 0.04;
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
    /// He takes this one from the ground.
    Take(u64),
}

impl Act {
    fn hold(self) -> Grasp {
        match self {
            Self::Light => Grasp::Lit,
            Self::PressOut => Grasp::Out,
            Self::Take(_) => Grasp::Down,
        }
    }
}

#[derive(Clone, Copy, Debug)]
struct Deed {
    act: Act,
    /// Where he has to stand for it, and whether he does.
    way: Option<Way>,
    there: bool,
    /// Seconds he has been at it, and seconds that his hand has been where
    /// he needs it.
    age: f32,
    held: f32,
}

impl Deed {
    fn new(act: Act, way: Option<Way>) -> Self {
        Self {
            act,
            way,
            there: way.is_none(),
            age: 0.,
            held: 0.,
        }
    }
}

/// Where he has to stand to have something so far to his left and ahead of
/// him. He looks this way there if he can, or else about the way he goes.
fn stand(now: &Now, at: Vec2, [left, ahead]: [f32; 2], best: Option<Vec2>) -> Option<Way> {
    let from = now.view.eye;
    let looks = now.view.forward.truncate().normalize_or(Vec2::NEG_Y);
    let straight = (at - from.truncate()).normalize_or(looks);
    let round = ROUND.map(|turn| Vec2::from_angle(turn).rotate(straight));
    best.into_iter().chain(round).find_map(|front| {
        let to = at - ahead * front - left * front.perp();
        let end = now.floor.step(from, (to - from.truncate()).extend(0.));
        (end.truncate().distance(to) < 0.01).then_some(Way {
            to,
            front: Some(front),
        })
    })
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
    deed: Option<Deed>,
    /// He sits or lies, and cannot bend down.
    sits: bool,
    fallen: Vec<Fallen>,
    /// The number of the next copy that somebody takes up.
    next: u64,
    hearths: Vec<Vec3>,
    walls: Walls,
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

/// He lies on the ground.
fn struck(now: &Now) -> bool {
    now.bout.as_ref().is_some_and(|b| b.duel.down())
}

/// Both hands are at the trough.
fn laden(now: &Now) -> bool {
    now.bout.as_ref().is_some_and(|b| b.duel.laden())
}

fn put_away(man: &mut Man) {
    if let Some(torch) = man.torch.take() {
        man.carry(torch);
    }
}

impl Torch {
    pub fn settle(&mut self, scene: &Scene, floor: &Footing) {
        let men = scene.actors.iter().zip(0..);
        self.men = men.map(|(a, i)| Bearer::new(a.walk.clone(), i)).collect();
        self.next = self.men.len() as u64;
        let fires = scene.hearths().iter();
        self.hearths = fires.map(|f| Vec3::new(f[0], f[1], f[2])).collect();
        let rooms = (scene.site.as_ref()).map_or(vec![], |site| site.interiors.clone());
        self.walls = Walls::new(rooms, floor.solids());
    }

    /// Where he goes by himself.
    pub fn way(&self) -> Option<Way> {
        self.deed?.way
    }

    fn to_hearth(&self, id: usize, now: &Now) -> Option<Way> {
        stand(now, self.hearths.get(id)?.truncate(), FIRE.into(), None)
    }

    /// The way to a torch that lies there, so that its shaft comes into his
    /// hand as it lies.
    fn to_fallen(&self, copy: u64, now: &Now) -> Option<Way> {
        let it = self.fallen.iter().find(|it| it.copy == copy)?;
        let [along, at] = [it.rod.at().z_axis, it.rod.at().w_axis].map(|v| v.truncate().truncate());
        let front = Vec2::from_angle(-SLANT).rotate(along).try_normalize();
        stand(now, at, SHAFT.into(), front)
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
            self.men[0].let_go(self.next)
        };
        match own {
            Some(([at, was], fire, copy)) => {
                self.next += 1;
                if self.fallen.len() == LYING {
                    self.fallen.remove(0);
                }
                self.fallen.push(Fallen {
                    thing,
                    rod: Rod::let_go(at, was, self.last),
                    fire,
                    copy,
                });
            }
            // It was still at his belt, or he hangs a lantern there.
            None => now.parish.man.carry(thing),
        }
    }

    /// He goes on with what he is about to do.
    fn go_on(&mut self, now: &mut Now, his: &Frame) {
        let Some(mut deed) = self.deed else {
            return;
        };
        deed.age += now.dt;
        if let Some(Way { to, front }) = deed.way.filter(|_| !deed.there) {
            let ahead = his.facing.map(|q| (q * Vec3::NEG_Y).truncate());
            let turned = front.zip(ahead).is_none_or(|(a, b)| a.dot(b) > 0.995);
            deed.there = turned && now.view.eye.truncate().distance(to) < 0.01;
        }
        if deed.there && self.men[0].near(deed.act.hold()) {
            deed.held += now.dt;
        }
        let over = self.act(&deed, &mut now.parish.man);
        let late = !deed.there && deed.age > PATIENCE;
        self.deed = Some(deed).filter(|_| !over && !late);
    }

    /// Whatever comes of it by now. Returns whether he is done.
    fn act(&mut self, deed: &Deed, man: &mut Man) -> bool {
        let own = &mut self.men[0];
        if let Act::Take(copy) = deed.act {
            if man.torch.is_some() || deed.held == 0. {
                return man.torch.is_some();
            }
            if let Some(i) = self.fallen.iter().position(|it| it.copy == copy) {
                let it = self.fallen.remove(i);
                own.take_up(&it.thing, it.rod.at(), it.fire, it.copy);
                man.torch = Some(it.thing);
            }
            return true;
        }
        let Some(torch) = &mut man.torch else {
            return true;
        };
        if deed.act == Act::Light {
            if deed.held >= CAUGHT && !torch.lit {
                torch.lit = true;
                own.fire.burst(6);
            }
            return deed.held >= HELD;
        }
        if deed.held > 0. && torch.lit {
            torch.lit = false;
            own.fire.burst(14);
        }
        if deed.held < PRESSED {
            return false;
        }
        put_away(man);
        true
    }
}

impl System for Torch {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        if self.deed.is_some() || self.sits || fights(now) || laden(now) || struck(now) {
            return vec![];
        }
        let near = |at: Vec3, reach: f32| {
            let far = at.truncate().distance(now.view.eye.truncate());
            far < reach
        };
        let Some(torch) = &now.parish.man.torch else {
            let lying = self.fallen.iter().filter(|it| it.rod.lies());
            let offer = |it: &Fallen| {
                let at = it.rod.at().w_axis.truncate();
                let line = match &*it.thing.kind {
                    "stump" => "Take the burned torch",
                    _ => "Take the torch",
                };
                let id = self.hearths.len() + it.copy as usize;
                let offer = Offer {
                    at,
                    reach: GROUND,
                    line,
                    id,
                };
                (near(at, GROUND) && self.to_fallen(it.copy, now).is_some()).then_some(offer)
            };
            return lying.filter_map(offer).collect();
        };
        let burns = (now.kinds.of(torch)).is_some_and(|kind| kind.burns.is_some());
        if !burns || torch.lit || torch.worn >= 1. {
            return vec![];
        }
        let line = match hangs(torch) {
            true => "Light the lantern",
            false => "Light the torch",
        };
        let offer = |(id, fire): (usize, &Vec3)| {
            let offer = Offer {
                at: *fire + Vec3::Z * 0.4,
                reach: HEARTH,
                line,
                id,
            };
            (near(*fire, HEARTH) && self.to_hearth(id, now).is_some()).then_some(offer)
        };
        self.hearths.iter().enumerate().filter_map(offer).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        let (act, way) = match id.checked_sub(self.hearths.len()) {
            None => (Act::Light, self.to_hearth(id, now)),
            Some(copy) => {
                let copy = copy as u64;
                (Act::Take(copy), self.to_fallen(copy, now))
            }
        };
        self.deed = way.map(|way| Deed::new(act, Some(way)));
        Ok(())
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        // Whoever wants to walk turns back. The key still means a step.
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            self.deed = self.deed.filter(|deed| deed.there);
        }
        if key != K::KeyL {
            return Ok(false);
        }
        if self.deed.is_some() || self.men.is_empty() {
            return Ok(true);
        }
        let torch = now.parish.man.torch.as_ref();
        let burns = torch.map(|torch| torch.lit && !hangs(torch));
        match burns {
            Some(true) if fights(now) => self.let_fall(now),
            Some(true) if self.sits => now.say("Get up to put out the torch"),
            Some(true) => self.deed = Some(Deed::new(Act::PressOut, None)),
            Some(false) => put_away(&mut now.parish.man),
            None if laden(now) || struck(now) => now.say("Your hands are not free"),
            None => {
                let burns = |t: &Thing| now.kinds.of(t).is_some_and(|kind| kind.burns.is_some());
                let man = &mut now.parish.man;
                // He may have one in his other hand that he has just taken up.
                if let Some(torch) = man.held.take_if(|it| burns(it)) {
                    man.torch = Some(torch);
                } else if let Some(at) = man.pack.iter().position(burns) {
                    man.use_from_pack(at, now.kinds);
                } else {
                    now.say("You have no torch");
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
        if struck(now) {
            self.let_fall(now);
        } else if laden(now) {
            put_away(&mut now.parish.man);
        }
        // The waist of whoever sits is far lower than when he stands.
        let waist = frames[0].joint(joint::WAIST).point(Vec3::Z * 0.965);
        self.sits = waist.z - frames[0].root.z < 0.85;
        if fights(now) || laden(now) || struck(now) || self.sits {
            self.deed = None;
        }
        self.go_on(now, &frames[0]);

        let (dt, passed) = (now.dt, now.passed);
        let (lens, walls, weather) = (now.lens.eye, &self.walls, now.weather);
        let rain = |at: Vec3| if walls.roofed(at) { 0. } else { weather.rate };
        let (parish, kinds) = (&mut *now.parish, now.kinds);
        let mut line = "";
        for (i, (man, frame)) in self.men.iter_mut().zip(frames).enumerate() {
            let own = &mut parish.man.torch;
            let thing = match i {
                0 => own.as_mut(),
                _ => now.cast.get(i).and_then(|who| parish.lights.get_mut(who)),
            };
            let deed = self.deed.filter(|deed| i == 0 && deed.there);
            let act = deed.map(|deed| deed.act.hold());
            man.go(thing.as_deref(), act, frame, lens, walls, dt);
            let Some(thing) = thing else {
                man.burn(1., rain, dt);
                continue;
            };
            let drowned = man.burn(feeds(thing), rain, dt);
            thing.lit &= !drowned;
            // Only he has to look after his own.
            if i == 0 {
                if drowned {
                    line = "The rain has put out your torch";
                }
                if thing.burn(passed, kinds) {
                    line = "Your torch has burned down";
                }
            }
            if passed > LONG && !thing.lit {
                man.quench();
            }
        }
        if !line.is_empty() {
            now.say(line);
        }
        for it in &mut self.fallen {
            let shut = |p| walls.touch(p, THICK);
            (it.rod).go(dt, |p| now.floor.ground_height(p), shut);
            if it.rod.knock > 0.6 && it.thing.lit {
                it.fire.burst((6. * it.rod.knock) as usize);
            }
            let root = it.rod.at().transform_point3(Vec3::Z * bearer::HEAD);
            let state = Moment {
                root,
                lit: it.thing.lit,
                feeds: feeds(&it.thing),
                rain: rain(root),
                throat: None,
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
        self.deed.is_some_and(|deed| deed.there)
    }
}

#[cfg(test)]
mod tests;
