//! Fire that is carried. `Man::torch` is the torch in his left hand,
//! `Parish::lights` is what the others see by, and `Parish::lying` has the
//! torches that nobody holds. `Thing::lit` says whether one of them burns.
//! Arms, torches and flames follow that, whoever changes it.
use super::*;
use crate::{
    parish::{self, Kind, Lying, Man, Rounds, Thing},
    people::{Grasp, joint},
    renderer::{CARRIED, Flame, Spark},
};
use bearer::Bearer;
use burn::{Fire, Moment};
use fall::Rod;
use glam::{Mat3, Mat4, Vec2};
use lamp::Lamp;
use legend::kept;
use pack::{owner, whose};
use walls::Walls;

mod bearer;
mod burn;
mod fall;
mod lamp;
pub(super) mod plume;
pub(super) mod sparks;
mod walls;

/// Seconds that he holds it into a hearth, and after which it has caught.
const HELD: f32 = 1.8;
const CAUGHT: f32 = 0.9;
/// Seconds that he presses it on the ground.
const PRESSED: f32 = 0.6;
/// How near his feet have to be to a hearth and to a torch on the ground to
/// think of them, in metres.
const HEARTH: f32 = 1.5;
const GROUND: f32 = 1.2;
/// Where he has the fire, or the shaft, when his hand is there: so far to his
/// left and ahead. The shaft points that far to his left. See aloft.rs.
const FIRE: Vec2 = Vec2::new(0.12, 0.78);
const SHAFT: Vec2 = Vec2::new(0.30, 0.36);
const SLANT: f32 = 0.20;
/// Other sides from which he does it if there is no room, in radians.
const ROUND: [f32; 11] = [0., 0.4, -0.4, 0.8, -0.8, 1.2, -1.2, 1.7, -1.7, 2.3, -2.3];
/// He goes round the stones of a hearth over a corner this far from the fire.
const CORNERS: [f32; 2] = [1.4, 1.8];
/// He gives up if he has not got there after so many seconds.
const PATIENCE: f32 = 6.;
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
    /// Where he has to stand for it, a corner before that, and whether he is
    /// there.
    way: Option<Way>,
    corner: Option<Vec2>,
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
            corner: None,
            there: way.is_none(),
            age: 0.,
            held: 0.,
        }
    }
}

/// Nothing is between him and this place.
fn free(floor: &Footing, eye: Vec3, to: Vec2) -> bool {
    let end = floor.step(eye, (to - eye.truncate()).extend(0.));
    end.truncate().distance(to) < 0.01
}

/// Where he has to stand to have something so far to his left and ahead of
/// him. He looks this way there if he can, or else about the way he goes.
fn stand(
    floor: &Footing,
    from: scene::Camera,
    at: Vec2,
    [left, ahead]: [f32; 2],
    best: Option<Vec2>,
) -> Option<Way> {
    let looks = from.forward.truncate().normalize_or(Vec2::NEG_Y);
    let straight = (at - from.eye.truncate()).normalize_or(looks);
    let round = ROUND.map(|turn| Vec2::from_angle(turn).rotate(straight));
    best.into_iter().chain(round).find_map(|front| {
        let to = at - ahead * front - left * front.perp();
        free(floor, from.eye, to).then_some(Way {
            to,
            front: Some(front),
        })
    })
}

/// A torch that nobody holds. The thing itself is in `Parish::lying`.
struct Fallen {
    /// Where it lies there. Nothing else has the same place.
    at: [f32; 3],
    rod: Rod,
    fire: Fire,
    copy: u64,
}

impl Fallen {
    /// Somebody has put it there, or it lay there when the village was saved.
    fn found(it: &Lying, floor: &Footing, copy: u64) -> Self {
        let fire = if it.thing.lit {
            Fire::burning(copy)
        } else {
            Fire::default()
        };
        Self {
            at: it.at,
            rod: Rod::lying(it, |p| floor.ground_height(p)),
            fire,
            copy,
        }
    }

    fn of<'a>(&self, parish: &'a Parish) -> Option<&'a Lying> {
        parish.lying.iter().find(|it| it.at == self.at)
    }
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
    /// Lanterns that hang outside, each from a grip that nobody holds.
    outside: Vec<(Lamp, Mat4)>,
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

/// He has his sword in the other hand, or is about to draw it.
fn armed(now: &Now) -> bool {
    now.bout.as_ref().is_some_and(|b| !b.duel.bare())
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

/// Whether he keeps watch and has a lantern for it. The neighbours have one from
/// when they set out until they go home. The lord's men and the officers of
/// York, who watch by day too, take one up in the dark, and as long as it is
/// neither dark nor light only where nobody sees it.
fn watches(parish: &Parish, who: &str, had: bool, unseen: bool) -> bool {
    let all = Rounds::at(parish.place);
    let goes = parish.folk.get(who).and_then(|it| all.place(&it.place));
    let watches = goes.is_some_and(|i| all.places[i].does == parish::Act::Watch);
    let needs = || {
        let [needs, now] = parish.needs_light();
        if now || unseen { needs } else { had }
    };
    // Only the watch of the night has nothing to do by day.
    let night = goes.is_some_and(|i| all.places[i].id.starts_with("watch-"));
    watches && (night || needs())
}

/// So many seconds have gone by at once while nobody looked.
pub(super) fn burn_down(parish: &mut Parish, seconds: f64, kinds: &Kinds) {
    let lying = parish.lying.iter_mut().map(|it| &mut it.thing);
    for thing in lying.chain(&mut parish.man.torch) {
        thing.burn(seconds, kinds);
    }
}

impl Torch {
    pub fn settle(&mut self, scene: &Scene, floor: &Footing) {
        let men = scene.men().iter().zip(0..);
        self.men = men.map(|(a, i)| Bearer::new(a.walk.clone(), i)).collect();
        self.next = self.men.len() as u64;
        let fires = scene.hearths().iter();
        self.hearths = fires.map(|f| Vec3::new(f[0], f[1], f[2])).collect();
        let lamps = scene.site.iter().flat_map(|site| &site.lamps);
        self.outside = lamps
            .map(|&[x, y, z, turn]| {
                let along = Vec2::from_angle(turn).extend(0.);
                let grip = Mat3::from_cols(Vec3::Z, along.cross(Vec3::Z), along);
                (
                    Lamp::default(),
                    Mat4::from_mat3_translation(grip, Vec3::new(x, y, z)),
                )
            })
            .collect();
        let rooms = (scene.site.as_ref()).map_or(vec![], |site| site.interiors.clone());
        self.walls = Walls::new(rooms, floor.solids());
    }

    /// Nothing is under way that he does with it where he stands.
    pub fn may_cross(&self) -> bool {
        self.deed.is_none()
    }

    /// He goes on with it in the place of this one, whose measures lie so far
    /// from those of the other one. Here it is a copy that nobody else has.
    /// Returns the number that it had there and the one that it has here.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) -> [u64; 2] {
        self.last = from.last;
        let (Some(own), Some(his)) = (self.men.first_mut(), from.men.first_mut()) else {
            return [0; 2];
        };
        std::mem::swap(own, his);
        std::mem::swap(&mut own.copy, &mut his.copy);
        own.shift(by);
        his.shift(-by);
        [his.copy, own.copy]
    }

    /// Where he goes by himself.
    pub fn way(&self) -> Option<Way> {
        let deed = self.deed?;
        let corner = deed.corner.map(|to| Way { to, front: None });
        corner.or(deed.way)
    }

    /// The way to a hearth, straight or round its stones over one corner.
    fn to_hearth(&self, id: usize, now: &Now) -> Option<(Way, Option<Vec2>)> {
        let at = self.hearths.get(id)?.truncate();
        let way = |from| stand(now.floor, from, at, FIRE.into(), None);
        if let Some(way) = way(now.view) {
            return Some((way, None));
        }
        let eye = now.view.eye;
        let corners = CORNERS.into_iter().flat_map(|far| {
            let turn = std::f32::consts::TAU / 16.;
            (0..16).map(move |k| at + far * Vec2::from_angle(k as f32 * turn))
        });
        let ways = corners.filter_map(|corner| {
            let there = scene::Camera {
                eye: corner.extend(eye.z),
                ..now.view
            };
            let clear = free(now.floor, eye, corner);
            let way = clear.then(|| way(there)).flatten()?;
            let far = corner.distance(eye.truncate()) + corner.distance(way.to);
            Some((far, way, corner))
        });
        ways.min_by(|a, b| a.0.total_cmp(&b.0))
            .map(|(_, way, corner)| (way, Some(corner)))
    }

    /// The way to a torch that lies there, so that its shaft comes into his
    /// hand as it lies.
    fn to_fallen(&self, copy: u64, now: &Now) -> Option<Way> {
        let it = self.fallen.iter().find(|it| it.copy == copy)?;
        let [along, at] = [it.rod.at().z_axis, it.rod.at().w_axis].map(|v| v.truncate().truncate());
        let front = Vec2::from_angle(-SLANT).rotate(along).try_normalize();
        stand(now.floor, now.view, at, SHAFT.into(), front)
    }

    /// All the flames that somebody hears who stands there.
    /// Another fire may burn somewhere: how much of a torch it is, how fast
    /// the air goes through it, and where.
    pub fn heard(
        &self,
        ears: scene::Camera,
        other: Option<(f32, f32, Vec3)>,
    ) -> crate::sound::Flame {
        let mut all = crate::sound::Flame::default();
        let right = ears.forward.cross(Vec3::Z).normalize_or_zero();
        let men = self.men.iter().map(|man| &man.fire);
        let fires = men.chain(self.fallen.iter().map(|it| &it.fire));
        let fires = fires.filter_map(|fire| Some((fire.burns()?, fire.air, fire.hiss)));
        let other = other.map(|(burns, air, at)| ((burns, at), air, 0.));
        for ((burns, at), air, hiss) in fires.chain(other) {
            let way = at - ears.eye;
            // As loud as it is at arm's length.
            let near = 0.36 / way.length_squared().max(0.36);
            let loud = near.sqrt() * burns;
            all.side += loud * way.normalize_or_zero().dot(right);
            all.air += loud * air;
            all.burns += loud;
            all.hiss += near.sqrt() * hiss;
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
        let Some(([at, was], fire, copy)) = own else {
            // It was still at his belt, or he hangs a lantern there.
            now.parish.man.carry(thing);
            return;
        };
        self.next += 1;
        let rod = Rod::let_go(at, was, self.last);
        let (at, turn) = rod.spot();
        now.parish.puts_down(thing, at, turn);
        self.fallen.push(Fallen {
            at,
            rod,
            fire,
            copy,
        });
    }

    /// Whoever keeps watch has a lantern with him. R
    fn hand_out(&mut self, parish: &mut Parish, cast: &[String], lens: Vec3) {
        for (man, who) in self.men.iter_mut().zip(cast).skip(1) {
            let at = parish.folk.get(who).map(|it| Vec2::from(it.at));
            let unseen = at.is_none_or(|at| at.distance(lens.truncate()) > AWAY);
            let watches = watches(parish, who, man.watches, unseen);
            if std::mem::replace(&mut man.watches, watches) == watches {
                continue;
            }
            if watches {
                let lantern = Thing {
                    lit: true,
                    ..Thing::new("lantern")
                };
                parish.lights.entry(who.clone()).or_insert(lantern);
            } else {
                parish.lights.remove(who);
            }
        }
    }

    /// He goes on with what he is about to do.
    fn go_on(&mut self, now: &mut Now, his: &Frame) {
        let Some(mut deed) = self.deed else {
            return;
        };
        deed.age += now.dt;
        let feet = now.view.eye.truncate();
        deed.corner = deed.corner.filter(|corner| corner.distance(feet) > 0.05);
        if let Some(Way { to, front }) = deed.way.filter(|_| !deed.there) {
            let ahead = his.facing.map(|q| (q * Vec3::NEG_Y).truncate());
            let turned = front.zip(ahead).is_none_or(|(a, b)| a.dot(b) > 0.995);
            deed.there = turned && feet.distance(to) < 0.01;
        }
        if deed.there && self.men[0].near(deed.act.hold()) {
            deed.held += now.dt;
        }
        let over = self.act(&deed, now);
        let late = !deed.there && deed.age > PATIENCE;
        self.deed = Some(deed).filter(|_| !over && !late);
    }

    /// He closes his hand round one that lies there.
    fn pick_up(&mut self, copy: u64, now: &mut Now) {
        let Some(i) = self.fallen.iter().position(|it| it.copy == copy) else {
            return;
        };
        let it = self.fallen.remove(i);
        let there = now.parish.lying.iter().position(|lies| lies.at == it.at);
        let Some(taken) = there.and_then(|i| now.parish.take_torch(i)) else {
            return;
        };
        self.men[0].take_up(&taken, it.rod.at(), it.fire, it.copy);
        if let Some(id) = taken.whose {
            now.say(format!("It belongs to {}", owner(&id)));
        }
    }

    /// Whatever comes of it by now. Returns whether he is done.
    fn act(&mut self, deed: &Deed, now: &mut Now) -> bool {
        if let Act::Take(copy) = deed.act {
            let over = now.parish.man.torch.is_some() || deed.held > 0.;
            if over && now.parish.man.torch.is_none() {
                self.pick_up(copy, now);
            }
            return over;
        }
        let own = &mut self.men[0];
        let man = &mut now.parish.man;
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
                let Lying { thing, .. } = (it.of(now.parish))
                    .filter(|it| it.low(now.floor.ground_height(at.truncate())))?;
                if !near(at, GROUND) || self.to_fallen(it.copy, now).is_none() {
                    return None;
                }
                let kind = now.kinds.of(thing)?;
                Some(Offer {
                    at,
                    reach: GROUND,
                    line: kept(format!("Take {}", whose(thing, kind))),
                    id: self.hearths.len() + it.copy as usize,
                })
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
        self.deed = match id.checked_sub(self.hearths.len()) {
            None => (self.to_hearth(id, now)).map(|(way, corner)| Deed {
                corner,
                ..Deed::new(Act::Light, Some(way))
            }),
            Some(copy) => {
                let copy = copy as u64;
                (self.to_fallen(copy, now)).map(|way| Deed::new(Act::Take(copy), Some(way)))
            }
        };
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
        self.men[0].armed = armed(now);
        self.hand_out(now.parish, now.cast, now.lens.eye);

        let (dt, passed) = (now.dt, now.passed);
        let (lens, walls, weather) = (now.lens.eye, &self.walls, now.weather);
        let rain = |at: Vec3| (!walls.roofed(at)).then_some(weather.rate);
        let (parish, kinds, floor) = (&mut *now.parish, now.kinds, &*now.floor);
        let mut line = "";
        for (i, (man, frame)) in self.men.iter_mut().zip(frames).enumerate() {
            let own = &mut parish.man.torch;
            let thing = match i {
                0 => own.as_mut(),
                _ => now.cast.get(i).and_then(|who| parish.lights.get_mut(who)),
            };
            let deed = self.deed.filter(|deed| i == 0 && deed.there);
            let act = deed.map(|deed| deed.act.hold());
            let waist = frame.joint(joint::WAIST);
            man.go(thing.as_deref(), act, frame, lens, walls, dt);
            let bent = frame.joint(joint::WAIST);
            if let Some(bout) = now.bout.as_mut().filter(|_| i == 0 && bent != waist) {
                bout.bend(bent.then(waist.undo()));
            }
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
        self.fallen
            .retain(|it| parish.lying.iter().any(|lies| lies.at == it.at));
        for lies in &mut parish.lying {
            if !kinds.of(&lies.thing).is_some_and(Kind::is_torch) {
                lies.thing.lit = false;
                continue;
            }
            let known = self.fallen.iter().position(|it| it.at == lies.at);
            let i = known.unwrap_or(self.fallen.len());
            if known.is_none() {
                self.fallen.push(Fallen::found(lies, floor, self.next));
                self.next += 1;
            }
            let it = &mut self.fallen[i];
            if !it.rod.lies() {
                let shut = |p| walls.touch(p, THICK);
                it.rod.go(dt, |p| floor.ground_height(p), shut);
                (lies.at, lies.turn) = it.rod.spot();
                it.at = lies.at;
                if it.rod.knock > 0.6 && lies.thing.lit {
                    it.fire.burst((6. * it.rod.knock) as usize);
                }
            }
            let thing = &mut lies.thing;
            let root = it.rod.at().transform_point3(Vec3::Z * bearer::HEAD);
            let state = Moment {
                root,
                lit: thing.lit,
                feeds: feeds(thing),
                rain: rain(root),
                throat: None,
            };
            thing.lit &= !it.fire.go(state, dt);
            thing.burn(passed, kinds);
            if passed > LONG && !thing.lit {
                it.fire.clear();
            }
        }
        // Whoever is far away does without a model first.
        let far = |it: &Fallen| lens.distance_squared(it.at.into());
        self.fallen.sort_by(|a, b| far(a).total_cmp(&far(b)));
        self.last = dt;
        if !line.is_empty() {
            now.say(line);
        }

        let [dark, _] = now.parish.needs_light();
        for (lamp, grip) in &mut self.outside {
            lamp.shine(*grip, dark, dt);
        }
        // Only so many flames fit into one picture, and the nearest count.
        let men = self.men.iter().map(|man| (man.flame(), Some(&man.fire)));
        let fallen = (self.fallen.iter()).map(|it| (it.fire.flame(), Some(&it.fire)));
        let lamps = self.outside.iter().map(|(lamp, _)| (lamp.flame(), None));
        let mut near: Vec<_> = (men.chain(fallen).chain(lamps))
            .filter_map(|(flame, fire)| {
                let flame = flame?;
                Some((flame.line[0].truncate().distance(lens), flame, fire))
            })
            .collect();
        near.sort_by(|a, b| a.0.total_cmp(&b.0));
        near.truncate(CARRIED);
        self.flames = near.iter().map(|(_, flame, _)| *flame).collect();
        let fires = near.iter().filter_map(|(_, _, fire)| *fire);
        self.sparks = fires.flat_map(Fire::sparks).collect();
        Ok(())
    }

    fn show(&self, parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        let held = self.men.iter().filter_map(|man| {
            let (thing, [at, _]) = man.shown()?;
            Some((thing, at, man.copy))
        });
        let fallen = (self.fallen.iter())
            .filter_map(|it| Some((&it.of(parish)?.thing, it.rod.at(), it.copy)));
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
