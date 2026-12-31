//! The horses of the village. Whoever looks after them puts each of them where
//! he belongs at this hour, while nobody sees it (`parish::horses`). The player
//! takes one by the rope and leads him, ties him up or lets him go. He also
//! rides one that has a saddle on.
use super::*;
use crate::{
    beasts::{
        Build, Pose as Bearing,
        stride::{Strider, Want},
    },
    footing::{EYE, Obstacle},
    parish::{Horse as Kept, Stands, ties},
    people::{GONE, Walk},
    sound::Blow,
    ways::Body,
};
use carrier::{Carrier, drove::Drover, ponies::Ponies, route::Hauler, wayside::Wayside};
use glam::Vec2;
use lead::Lead;
use legend::kept;
use rail::Rail;
use ride::Ride;
use std::sync::Arc;

mod carrier;
mod crossing;
mod lead;
mod rail;
mod ride;
mod rope;
#[cfg(test)]
pub(super) mod tests;

pub(super) use carrier::route::WHO as CART;

/// The room that he takes up: half its length and its width, and how far its
/// middle lies before that between his hooves, in metres.
const HALF: Vec2 = Vec2::new(0.915, 0.275);
const BEFORE: f32 = 0.165;
/// Her haunches, her belly and her neck, each as wide as a man, in metres
/// before the point between her hooves.
const PARTS: [f32; 3] = [-0.55, 0.15, 0.85];
/// He comes no nearer to a man who stands there. He is solid for everybody but
/// a man who already stands closer than any step could bring him.
const KEEPS: f32 = 0.27;
const SOLID: f32 = 0.2201;
/// The steepest ground that he goes over, and where it is felt.
const STEEP: f32 = 0.6;
const FEELS: [Vec2; 4] = [
    Vec2::new(0.1, 0.6),
    Vec2::new(-0.1, 0.6),
    Vec2::new(0.1, -0.6),
    Vec2::new(-0.1, -0.6),
];
/// Metres from which nobody sees that he breathes, and from which nobody sees
/// a rope.
const FAR: f32 = 110.;
const THIN: f32 = 30.;
/// So near he can show at the edge of the picture, or throw a shadow into it.
const NEAR: f32 = 9.;
/// So near the man has to be to a halter, the halter to a ring and he himself
/// to that. Whoever has just got off beside the saddle ties her up from there.
const TAKES: f32 = 1.5;
const TIES: f32 = 1.7;
const STEPS: f32 = 2.2;
/// Whoever is led farther than this from his place has been taken.
const TAKEN: f32 = 12.;
/// Nobody goes so far in one picture, in metres. He has been put elsewhere.
const LEAP: f32 = 2.;
/// How much more rope than the way there is to a ring, and how long the end
/// is that hangs down there.
const MORE: f32 = 0.24;
const END: f32 = 0.26;

/// How loud a hoof comes down when he hardly goes, and by how much it is louder
/// for each metre a second.
const TREADS: f32 = 0.16;

/// What he offers: every horse has a number.
const FREE: usize = 100;
const TIE: usize = 101;

fn ahead(bearing: f32) -> Vec2 {
    Vec2::from_angle(bearing).rotate(Vec2::NEG_Y)
}

fn bearing(faces: Vec2) -> f32 {
    faces.x.atan2(-faces.y)
}

/// What he takes up on the ground.
fn body(at: Vec2, bearing: f32) -> Obstacle {
    let along = ahead(bearing);
    Obstacle {
        centre: at + BEFORE * along,
        along,
        half: HALF,
    }
}

/// Where he has room. Nobody is pushed aside: he comes no nearer to anybody
/// than he is already.
struct Room<'a> {
    floor: &'a Footing,
    /// Half of its length and its width, with whoever sits on it.
    half: Vec2,
    men: Vec<(Vec2, f32)>,
}

impl<'a> Room<'a> {
    /// `him` is what he takes up now.
    fn new(floor: &'a Footing, him: Obstacle, men: &[Vec2]) -> Self {
        let near = |at: &&Vec2| at.distance(him.centre) < 12.;
        let men = men.iter().filter(near);
        Self {
            floor,
            half: him.half,
            men: men
                .map(|at| {
                    let is = him.distance(*at);
                    let least = is.min(KEEPS) - 1e-4;
                    (*at, if is > SOLID { least.max(SOLID) } else { least })
                })
                .collect(),
        }
    }

    fn has(&self, at: Vec2, bearing: f32) -> bool {
        let body = Obstacle {
            half: self.half,
            ..body(at, bearing)
        };
        let aside = |(man, least): &(Vec2, f32)| body.distance(*man) >= *least;
        self.men.iter().all(aside) && self.floor.holds(body) && self.gentle(body)
    }

    fn gentle(&self, body: Obstacle) -> bool {
        let heights = FEELS.map(|p| {
            let at = body.centre + p.y * body.along + p.x * body.along.perp();
            self.floor.ground_height(at)
        });
        let [a, b, c, d] = heights;
        (0.5 * (a + b - c - d)).abs() < STEEP * 1.2
            && [a - b, c - d].iter().all(|by| by.abs() < STEEP * 0.2)
    }
}

struct Horse {
    own: &'static Kept,
    build: Arc<Build>,
    /// Everything that he has, as his file names it, and one bit for each that
    /// he wears.
    items: Vec<String>,
    dress: u32,
    strider: Strider,
    /// What he was last put to, if nobody has him by the rope.
    stands: Option<Stands>,
    /// The number of his solid among those that move.
    solid: usize,
    /// The pose that is on the card.
    last: Option<Frame>,
    /// A review holds him like this.
    held: Option<Bearing>,
}

#[derive(Default)]
pub(super) struct Horses {
    all: Vec<Horse>,
    /// The gait of the player, and how many men come before the horses.
    walk: Option<Arc<Walk>>,
    men: usize,
    lead: Option<Lead>,
    ride: Option<Ride>,
    /// Whoever takes him along to the north, and how everybody else walks.
    carrier: Option<Carrier>,
    ponies: Option<Ponies>,
    /// The carriers on roads of their own.
    hauls: Vec<Hauler>,
    droves: Vec<Drover>,
    /// What happens to him on the road.
    wayside: Wayside,
    walks: Vec<Arc<Walk>>,
    /// He has been told how to ride.
    taught: bool,
    /// He wants to ride fast where nobody does, and has been told so.
    hurries: bool,
    warned: bool,
    /// Where there is no stable somebody can tie his horse to this.
    rail: Option<Rail>,
    /// Where the other men were in the last picture.
    folk: Vec<Vec2>,
    /// A hoof that has just come down, and how loud that is.
    trod: Option<(Blow, Vec3, f32)>,
    /// Whether the ropes of the others can be seen, from here.
    eye: Vec3,
}

/// Whether somebody who looks through this lens sees anything move there.
fn seen(lens: &scene::Camera, at: Vec3) -> bool {
    seen_within(FAR, lens, at)
}

/// The same for something that is seen from so far.
fn seen_within(most: f32, lens: &scene::Camera, at: Vec3) -> bool {
    let way = at + Vec3::Z * 0.8 - lens.eye;
    let far = way.length();
    // The corner of a wide picture lies half as far out again as its side.
    let wide = (0.75 * lens.fov.to_radians()).min(3.);
    far < NEAR || far < most && way.angle_between(lens.forward) < wide + (NEAR / far).atan()
}

impl Horse {
    fn at(&self) -> Vec2 {
        self.strider.at()
    }

    /// What he wears from now on, and nothing else beside his skin and his
    /// hair.
    fn wear<S: AsRef<str>>(&mut self, things: &[S]) -> Result<()> {
        let bit = |name: &str| {
            let at = self.items.iter().position(|it| it == name);
            anyhow::Ok(1 << at.with_context(|| format!("he has no {name}"))?)
        };
        let things = things.iter().map(AsRef::as_ref);
        self.dress = (["skin", "mane"].into_iter().chain(things))
            .try_fold(0, |all, name| anyhow::Ok(all | bit(name)?))?;
        Ok(())
    }

    /// Put him there, as if he had stood there for a while.
    fn put(&mut self, who: u32, stands: Stands, floor: &Footing) -> Result<()> {
        let place = stands.place;
        let ground = |p| floor.ground_height(p);
        self.strider = Strider::new(&self.build, place.at, bearing(place.faces), who, ground);
        self.last = None;
        let rope = stands.loose.then_some("lead");
        self.wear(&(stands.wears.iter().map(String::as_str).chain(rope)).collect::<Vec<_>>())?;
        self.stands = Some(stands);
        Ok(())
    }

    /// He is in another place, and nobody sees him here.
    fn goes_away(&mut self, floor: &Footing) {
        let far = floor.bounds()[0] + Vec2::ONE;
        self.strider = Strider::new(&self.build, far, 0., 0, |_| 0.);
        (self.last, self.stands, self.dress) = (None, None, GONE);
    }

    /// A place on him as he is seen.
    fn point(&self, name: &str) -> Option<Vec3> {
        self.build.point(self.last.as_ref()?, name)
    }

    /// "the brown mare", or whose she is if he may not have her.
    fn name(&self, now: &Now) -> Option<String> {
        let kind = now.kinds.get(&self.own.id)?;
        let theirs = !now.parish.may_lead(self.own);
        let whose = theirs.then(|| now.parish.owner(self.own).to_owned());
        let thing = crate::parish::Thing {
            whose,
            ..crate::parish::Thing::new(&kind.id)
        };
        Some(pack::whose(&thing, kind))
    }
}

impl Horses {
    /// `herd` are the names of the horses in the order of the scene.
    pub fn settle(
        &mut self,
        scene: &Scene,
        [cast, herd]: [&[String]; 2],
        place: Place,
        floor: &mut Footing,
    ) -> Result<()> {
        self.rail = Rail::at(place, floor);
        self.men = scene.men().len();
        self.walks = scene.men().iter().map(|man| man.walk.clone()).collect();
        self.walk = self.walks.first().cloned();
        let actors = scene.actors.iter();
        let actors = actors.filter_map(|actor| Some((actor, actor.beast.clone()?)));
        for ((actor, build), who) in actors.zip(herd) {
            self.brings(who, build, &actor.items, floor)?;
        }
        self.carrier = Carrier::at(place, cast, &self.all, floor);
        self.ponies = Ponies::at(place, cast, &self.all);
        self.hauls = Hauler::all(place, cast, floor);
        self.droves = Drover::all(place, cast, &self.all);
        Ok(())
    }

    fn brings(
        &mut self,
        who: &str,
        build: Arc<Build>,
        items: &[String],
        floor: &mut Footing,
    ) -> Result<()> {
        let own = Kept::of(who);
        let own = own.with_context(|| format!("no {who} in assets/life/horses.json"))?;
        let solid = floor.moving.len();
        floor.moving.push(neighbours::NOWHERE);
        let number = self.all.len() as u32;
        let strider = Strider::new(&build, Vec2::ZERO, 0., number, |_| 0.);
        self.all.push(Horse {
            own,
            build,
            items: items.to_vec(),
            dress: 0,
            strider,
            stands: None,
            solid,
            last: None,
            held: None,
        });
        Ok(())
    }

    /// How many people come before them.
    pub fn men(&self) -> usize {
        self.men
    }

    /// Let one of them wear these things until he is put somewhere else.
    pub fn wear(&mut self, who: usize, things: &[&str]) -> Result<()> {
        self.all.get_mut(who).context("no such horse")?.wear(things)
    }

    /// Let a review hold one of them in a pose, by degrees about X, Y and Z for
    /// each joint that it names.
    pub fn hold(&mut self, who: usize, bends: Option<&[(String, [f32; 3])]>) -> Result<()> {
        let horse = self.all.get_mut(who).context("no such horse")?;
        horse.last = None;
        let bearing = |bends: &[(String, [f32; 3])]| {
            let mut bearing = Bearing::default();
            for (name, degrees) in bends {
                let joint = horse.build.joint(name);
                bearing.bend(joint.with_context(|| format!("no joint {name}"))?, *degrees);
            }
            horse.build.hang(&mut bearing);
            anyhow::Ok(bearing)
        };
        horse.held = bends.map(bearing).transpose()?;
        Ok(())
    }

    /// The village begins again, and everybody is where he belongs.
    pub fn forget(&mut self) {
        (self.lead, self.ride) = (None, None);
        self.hauls.iter_mut().for_each(Hauler::forget);
        self.droves.iter_mut().for_each(Drover::forget);
        for horse in &mut self.all {
            (horse.stands, horse.last) = (None, None);
        }
        self.wayside = Wayside::default();
    }

    /// Those that go with whoever takes him along: before a cart, or on the
    /// rope of the woman with the ponies.
    fn theirs(&self, parish: &Parish) -> Vec<usize> {
        let ponies = self.ponies.as_ref().map(Ponies::first);
        let carrier = self.carrier.as_ref().and_then(Carrier::draws);
        let hauls = self.hauls.iter().filter_map(Hauler::draws);
        let droves = self.droves.iter().flat_map(|it| it.draws(parish));
        let all = ponies.into_iter().chain(carrier).chain(hauls);
        all.chain(droves).collect()
    }

    /// Now the parish knows which places this start can show. Whoever goes his
    /// own road does not wait for anybody on the older journey.
    pub fn may_reach(&mut self, parish: &Parish) {
        let new = |guide: usize| {
            let mut all = self.hauls.iter().filter(|it| parish.is_open(it.route()));
            all.any(|it| it.driver() == guide)
        };
        if self.carrier.as_ref().is_some_and(|it| new(it.guide())) {
            self.carrier = None;
        }
    }

    /// He has this one by the rope, or sits on him.
    fn is_with_him(&self, who: usize) -> bool {
        let rides = (self.ride.as_ref()).is_some_and(|ride| ride.who == who && ride.is_on());
        rides || self.lead.as_ref().is_some_and(|lead| lead.who == who)
    }

    /// The hoof that has just come down, as he hears it from here.
    pub fn heard(&mut self, ears: scene::Camera) -> Option<Strike> {
        let (blow, at, loud) = self.trod.take()?;
        let (near, side) = labour::from(at, ears);
        let near = near * loud;
        Some(Strike { blow, near, side })
    }

    /// The rope that is in the hand of the man.
    pub fn tether(&self) -> Option<Tether> {
        let horse = &self.all[self.lead.as_ref()?.who];
        Some(Tether {
            at: horse.point("halter")?.truncate(),
            goes: horse.strider.speed() * ahead(horse.strider.bearing()),
            most: rope::REACH,
        })
    }

    /// The ring that he could tie him to.
    fn ring(&self, now: &Now) -> Option<Vec3> {
        let horse = &self.all[self.lead.as_ref()?.who];
        let halter = horse.point("halter")?;
        let near = |ring: &Vec3| {
            let him = now.view.eye.truncate();
            ring.distance(halter) < TIES && ring.truncate().distance(him) < STEPS
        };
        let taken = |ring: &Vec3| {
            let others = self
                .all
                .iter()
                .filter_map(|it| it.stands.as_ref()?.place.tie);
            others.into_iter().any(|it| it.distance(*ring) < 0.1)
        };
        let stable = ties().filter(|_| now.parish.is_in_village());
        let rail = self.rail.iter().flat_map(|rail| rail.rings);
        (stable.chain(rail))
            .filter(|ring| near(ring) && !taken(ring))
            .min_by(|a, b| {
                let far = |it: &Vec3| it.distance(halter);
                far(a).total_cmp(&far(b))
            })
    }

    /// He lets go of the rope, or has tied it to something.
    fn lets_go(&mut self, tie: Option<Vec3>, now: &mut Now) -> Result<()> {
        let Some(lead) = self.lead.take() else {
            return Ok(());
        };
        now.parish.rope = None;
        let horse = &mut self.all[lead.who];
        let place = [horse.at(), ahead(horse.strider.bearing())];
        now.parish.leaves(horse.own, place, tie, lead.saddled);
        let Some(stands) = now.parish.stands(horse.own) else {
            // Whoever has lent him has taken the rope.
            now.parish.left.remove(&horse.own.id);
            return horse.wear(&horse.own.out);
        };
        let rope = stands.loose.then_some("lead");
        horse.wear(&(stands.wears.iter().map(String::as_str).chain(rope)).collect::<Vec<_>>())?;
        horse.stands = Some(stands);
        Ok(())
    }

    /// He had him by the rope when they came here.
    fn leads_again(&mut self, now: &mut Now) -> Result<()> {
        if self.lead.is_some() || self.ride.is_some() {
            return Ok(());
        }
        let Some(id) = now.parish.rope.clone() else {
            return Ok(());
        };
        let who = self.all.iter().position(|it| it.own.id == id);
        let stands = who.and_then(|who| now.parish.stands(self.all[who].own));
        let Some((who, stands)) = who.zip(stands) else {
            now.parish.rope = None;
            return Ok(());
        };
        let horse = &mut self.all[who];
        let saddled = now.parish.left.get(&id).is_some_and(|it| it.saddled);
        let wears = stands.wears;
        horse.put(who as u32, stands, now.floor)?;
        horse.stands = None;
        let at = horse.at();
        let from = at.extend(now.floor.ground_height(at));
        let way = now.view.forward.truncate().normalize_or(Vec2::NEG_Y);
        let mut lead = Lead::new(who, from, [now.view.eye.truncate(), way], saddled);
        // Whatever has come of it has come of it already.
        lead.told = true;
        self.lead = Some(lead);
        self.all[who].wear(wears)
    }

    /// Whoever looks after them puts them where they belong, while nobody sees
    /// it.
    fn stables(&mut self, now: &mut Now) -> Result<()> {
        if let Some((who, horse)) = now.parish.takes_back() {
            let him = &horse.him;
            let name = pack::owner(&who);
            now.say(format!("You have not paid. {name} takes {him} back"));
            if now.parish.rope.as_ref() == Some(&horse.id) {
                now.parish.rope = None;
            }
        }
        let theirs = self.theirs(now.parish);
        for i in 0..self.all.len() {
            if self.is_with_him(i) || theirs.contains(&i) {
                continue;
            }
            let own = self.all[i].own;
            let here = self.all[i].at();
            let first = self.all[i].stands.is_none();
            let unseen = |now: &Now, at: Vec2| first || now.unseen(at.extend(now.view.eye.z - EYE));
            if now.parish.is_fetched(own)
                && unseen(now, here)
                && (!now.parish.is_in_village()
                    || (own.home(now.parish.now)).is_none_or(|it| unseen(now, it.place.at)))
            {
                now.parish.left.remove(&own.id);
            }
            let Some(stands) = now.parish.stands(own) else {
                // One that he has let go stays until nobody sees her.
                let horse = &mut self.all[i];
                let away = horse.last.is_none() || now.unseen(here.extend(now.view.eye.z - EYE));
                if horse.dress != GONE && away {
                    horse.goes_away(now.floor);
                }
                continue;
            };
            if self.all[i].stands.as_ref() != Some(&stands)
                && unseen(now, here)
                && unseen(now, stands.place.at)
            {
                self.all[i].put(i as u32, stands, now.floor)?;
            }
        }
        Ok(())
    }

    /// The one who is led goes on, and what follows from it.
    fn goes(&mut self, now: &mut Now, frames: &[Frame], men: &[Vec2]) -> Result<()> {
        let up = self.ride.as_ref().is_some_and(Ride::is_on);
        if up {
            self.lead.take_if(|lead| !lead.slips(now.dt));
            return Ok(());
        }
        let Some(lead) = &mut self.lead else {
            return Ok(());
        };
        let man = now.view.eye.truncate();
        let horse = &mut self.all[lead.who];
        // Where he has been put somewhere else, or has to fight, nobody holds
        // the rope any more.
        let far = horse.at().distance(man) > rope::REACH + 2. * LEAP;
        if far || now.fights() || now.parish.is_held() || now.parish.rope.is_none() {
            return self.lets_go(None, now);
        }
        lead.feels(man, now.dt);
        let him = body(horse.at(), horse.strider.bearing());
        let room = Room::new(now.floor, him, men);
        let holds = lead.holds(&horse.strider);
        let has = |at: Vec2, bearing: f32| room.has(at, bearing) && holds(at, bearing);
        // By the time he gets there the man has gone on.
        let mut soon = men.to_vec();
        if let Some(player) = soon.first_mut() {
            *player += lead.goes();
        }
        let later = Room::new(now.floor, him, &soon);
        let want = if self.ride.is_some() {
            Want::default()
        } else {
            lead.wants(&horse.strider, |at, bearing| {
                later.has(at, bearing) && holds(at, bearing)
            })
        };
        let ground = |p| now.floor.ground_height(p);
        horse.strider.advance(now.dt, want, ground, has);
        let place = [horse.at(), ahead(horse.strider.bearing())];
        now.parish.leaves(horse.own, place, None, lead.saddled);
        if !lead.told && lead.from.truncate().distance(horse.at()) > TAKEN {
            lead.told = true;
            now.parish.leads_off(horse.own, lead.from);
        }
        debug_assert!(!frames.is_empty());
        Ok(())
    }

    /// His hand goes to the rope, and the rope hangs between the two of them.
    fn holds(&mut self, now: &Now, frames: &mut [Frame]) {
        let (Some(lead), Some(walk)) = (&mut self.lead, &self.walk) else {
            return;
        };
        let Some(halter) = self.all[lead.who].point("halter") else {
            return;
        };
        let hand = lead.hand(&frames[0], halter);
        let trunk = crate::people::work::Trunk::default();
        walk.work(&mut frames[0], trunk, [Some(hand), None]);
        let ground = |p| now.floor.ground_height(p);
        lead.swings([halter, hand.at], ground, now.dt);
    }
}

impl System for Horses {
    fn waits(&self, bound: Bound) -> bool {
        matches!(bound, Bound::Law | Bound::Load | Bound::Shoulder)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        if now.fights() {
            return vec![];
        }
        let eye = now.view.eye;
        if let Some(happens) = self.wayside.offers(now, &self.hauls) {
            return vec![happens];
        }
        let carrier = self.carrier.as_ref();
        let along = carrier.map_or(vec![], |it| it.offers(now));
        if carrier.is_some_and(Carrier::has_him) {
            return along;
        }
        if let Some(own) = self.hauls.iter().find(|it| it.has_him()) {
            return own.offers(now);
        }
        let mut rides = self.ride_offers(now);
        rides.extend(along);
        rides.extend(self.hauls.iter().flat_map(|it| it.offers(now)));
        rides.extend(self.droves.iter().flat_map(|it| it.offers(now, &self.all)));
        if self.ride.is_some() {
            return rides;
        }
        if let Some(lead) = &self.lead {
            let him = &self.all[lead.who].own.him;
            // At his feet, so that everything else comes first.
            let free = Offer {
                at: eye.with_z(eye.z - 1.5),
                reach: 1.,
                line: kept(format!("Let {him} go")),
                id: FREE,
            };
            let tie = self.ring(now).map(|at| Offer {
                at,
                reach: STEPS,
                line: kept(format!("Tie {him} up")),
                id: TIE,
            });
            rides.extend([Some(free), tie].into_iter().flatten());
            return rides;
        }
        let near = |(id, horse): (usize, &Horse)| {
            if now.parish.is_hitched(&horse.own.id) {
                return None;
            }
            let at = horse.point("halter")?;
            let far = at.truncate().distance(eye.truncate());
            let name = (far < TAKES).then(|| horse.name(now))??;
            Some(Offer {
                at,
                reach: TAKES,
                line: kept(format!("Lead {name}")),
                id,
            })
        };
        rides.extend(self.all.iter().enumerate().filter_map(near));
        rides
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        if let Some(carrier) = &mut self.carrier
            && carrier.take(id, now)
        {
            return Ok(());
        }
        if self.wayside.take(id, &mut self.hauls, now) {
            return Ok(());
        }
        if self.hauls.iter_mut().any(|it| it.take(id, now)) {
            return Ok(());
        }
        let ponies = self.droves.iter_mut();
        if let Some((paid, his)) = { ponies }.find_map(|it| Some((it.take(id, now)?, it.his()))) {
            return if paid {
                self.gets_on(his, now).map(drop)
            } else {
                Ok(())
            };
        }
        if self.takes_ride(id, now)? {
            return Ok(());
        }
        match id {
            FREE => return self.lets_go(None, now),
            TIE => {
                let ring = self.ring(now);
                return self.lets_go(ring, now);
            }
            _ => {}
        }
        if now.parish.man.drawn {
            now.say("Put your sword away first");
            return Ok(());
        }
        let Some(horse) = self.all.get_mut(id) else {
            return Ok(());
        };
        let at = horse.at();
        let from = at.extend(now.floor.ground_height(at));
        let (man, way) = (now.view.eye.truncate(), now.view.forward.truncate());
        let way = way.normalize_or(Vec2::NEG_Y);
        let wears = horse.stands.take().map_or(&[][..], |it| it.wears);
        let saddled = wears.iter().any(|it| it == "saddle");
        self.lead = Some(Lead::new(id, from, [man, way], saddled));
        now.parish.rope = Some(horse.own.id.clone());
        horse.wear(wears)
    }

    fn press(&mut self, key: K, now: &mut Now) -> Result<bool> {
        // Whoever wants to walk somewhere else does.
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            self.ride.take_if(|ride| !ride.is_on());
            self.carrier.iter_mut().for_each(Carrier::is_left);
            self.hauls.iter_mut().for_each(Hauler::is_left);
            self.wayside.is_left();
        }
        if key == K::KeyN && self.wayside.is_answered(false, &mut self.hauls, now) {
            return Ok(true);
        }
        if key == K::KeyN && (self.carrier.as_mut()).is_some_and(|it| it.says_no(now)) {
            return Ok(true);
        }
        if self.lead.is_none() || key != K::KeyZ {
            return Ok(false);
        }
        now.say("Let go of the rope first");
        Ok(true)
    }

    fn keeps_him(&self) -> bool {
        let carried = self.carrier.as_ref().is_some_and(Carrier::keeps_him);
        let carried = carried || self.hauls.iter().any(Hauler::has_him);
        let carried = carried || self.wayside.holds_him();
        carried || self.ride.as_ref().is_some_and(Ride::is_on)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let mut men: Vec<Vec2> = frames.iter().map(|it| it.root.truncate()).collect();
        // The picture of the player lies a little behind his own place.
        if let Some(player) = men.first_mut() {
            *player = now.view.eye.truncate();
        }
        self.eye = now.lens.eye;
        // Nobody stands in his own way.
        for horse in &self.all {
            now.floor.moving[horse.solid] = neighbours::NOWHERE;
        }
        self.sits_again(now)?;
        self.leads_again(now)?;
        self.stables(now)?;
        for (i, horse) in self.all.iter().enumerate() {
            if !self.is_with_him(i) && horse.dress != GONE {
                now.floor.moving[horse.solid] = body(horse.at(), horse.strider.bearing());
            }
        }
        self.goes(now, frames, &men)?;
        self.ride_on(now, frames)?;
        if let Some(carrier) = &mut self.carrier {
            carrier.advance(now, frames, &self.all, &men);
        }
        for haul in &mut self.hauls {
            haul.advance(now, frames, &mut self.all, &men);
        }
        let rides = self.ride.as_ref().filter(|it| it.is_on());
        let rides = rides.map(|it| it.who);
        let theirs = (&self.all[..], &mut self.hauls[..]);
        self.wayside.advance(now, frames, theirs, rides);
        if self.wayside.takes_him_down()
            && let Some(ride) = &mut self.ride
        {
            ride.gets_off();
        }
        for drove in &mut self.droves {
            drove.advance(now, frames, &mut self.all, &men);
        }
        if let Some(ponies) = &mut self.ponies {
            ponies.agrees(now.parish, &mut self.all, now.floor);
            ponies.advance(now, frames, &mut self.all, &men);
        }
        self.folk = men.split_off(men.len().min(1));
        self.trod = None;
        let ridden = self.ride.as_ref().map(|ride| (ride.who, ride.is_on()));
        let theirs = self.theirs(now.parish);
        for (i, horse) in self.all.iter_mut().enumerate() {
            let at = horse.at();
            let at = at.extend(now.floor.ground_height(at));
            let led = self.lead.as_ref().is_some_and(|lead| lead.who == i);
            let him = body(horse.at(), horse.strider.bearing());
            // Whoever leads her can always get by, or a narrow place would hold
            // him fast behind her.
            let mounted = ridden == Some((i, true));
            // Something else has them go on already.
            let ridden = ridden.is_some_and(|(who, _)| who == i) || theirs.contains(&i);
            let player = men.first().filter(|_| !mounted);
            let clear = (self.folk.iter().chain(player)).all(|man| him.distance(*man) >= SOLID);
            let clear = !led && clear && horse.dress != GONE;
            now.floor.moving[horse.solid] = if clear { him } else { neighbours::NOWHERE };
            // The card does nothing for a pose that it has already.
            if horse.last.is_none() || led || ridden || seen(&now.lens, at) {
                let ground = |p| now.floor.ground_height(p);
                if !led && !ridden {
                    (horse.strider).advance(now.dt, Want::default(), ground, |_, _| true);
                }
                let mut frame = horse.strider.frame(&horse.build, ground);
                if let Some(held) = &horse.held {
                    let facing = frame.facing.unwrap_or_default();
                    frame = horse.build.frame(held, frame.root, facing, frame.time);
                }
                horse.last = Some(frame);
            }
            let fast = horse.strider.speed().abs();
            if let Some(at) = horse.strider.landed().last().filter(|_| led || ridden) {
                let hard = now.floor.earthen(*at) < 0.5;
                let loud = TREADS + TREADS * fast;
                let at = at.extend(now.floor.ground_height(*at));
                self.trod = Some((Blow::Hoof { hard }, at, loud.min(1.)));
            }
        }
        // Nothing of a horse who is led is solid, so people have to mind her.
        now.led.clear();
        if let Some(horse) = self.lead.as_ref().map(|lead| &self.all[lead.who]) {
            let her = &horse.strider;
            let along = ahead(her.bearing());
            now.led.extend(PARTS.map(|part| Body {
                at: her.at() + part * along,
                velocity: her.speed() * along,
            }));
        }
        now.stands.clear();
        if let Some(carrier) = &self.carrier {
            now.stands.extend(carrier.stands(&self.all));
            now.led.extend(carrier.bodies(&self.all));
        }
        for haul in &self.hauls {
            now.stands.extend(haul.stands(&self.all));
            now.led.extend(haul.bodies(&self.all));
        }
        for drove in &self.droves {
            now.led.extend(drove.bodies(&self.all));
        }
        if let Some(ponies) = &self.ponies {
            now.led.extend(ponies.bodies(&self.all[ponies.first()]));
        }
        self.holds(now, frames);
        self.sits(now, frames);
        if let Some(carrier) = &self.carrier {
            carrier.poses(&self.walks, frames, now.floor);
        }
        for haul in &self.hauls {
            haul.poses(&self.walks, frames, now.floor);
        }
        self.wayside.poses(&self.walks, frames, &self.hauls);
        for drove in &mut self.droves {
            drove.poses(&self.walks, frames, &self.all, (now.floor, now.dt));
        }
        if let Some(ponies) = &mut self.ponies {
            let first = &self.all[ponies.first()];
            ponies.poses(&self.walks, frames, first, (now.floor, now.dt));
        }
        frames.extend(self.all.iter().filter_map(|horse| horse.last.clone()));
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        for (dress, horse) in pose.dress[self.men..].iter_mut().zip(&self.all) {
            *dress = horse.dress;
        }
        if let Some(carrier) = &self.carrier {
            carrier.show(objects, &self.all);
        }
        for haul in &self.hauls {
            haul.show(objects, &self.all);
        }
        for drove in &self.droves {
            drove.show(objects);
        }
        if let Some(ponies) = &self.ponies {
            ponies.show(objects);
        }
        if let Some(rail) = &self.rail {
            objects.put(rail::MODEL, ("horses", u64::MAX), rail.pose);
        }
        let mut put = |who: usize, i: usize, at| {
            objects.put(rope::MODEL, ("horses", (who * 100 + i) as u64), at);
        };
        if let Some(lead) = &self.lead {
            let pieces = lead.rope().into_iter().flat_map(|rope| rope.pieces());
            pieces.enumerate().for_each(|(i, at)| put(lead.who, i, at));
        }
        for (who, horse) in self.all.iter().enumerate() {
            let tie = horse.stands.as_ref().and_then(|it| it.place.tie);
            let Some((ring, halter)) = tie.zip(horse.point("halter")) else {
                continue;
            };
            if ring.distance(self.eye) > THIN {
                continue;
            }
            let mut points = rope::hangs(halter, ring, MORE);
            points.extend([1., 2., 3.].map(|k| ring - Vec3::Z * (k * END / 3.)));
            for (i, p) in points.windows(2).enumerate() {
                put(who, i, rope::piece(p[0], p[1]));
            }
        }
    }
}
