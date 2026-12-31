//! What the others do with their hands where their day has led them: they
//! sweep, rake, fork litter, cut corn and drink their ale. The movements and
//! who does what where are data (`assets/life/crafts.json`). A thing lies
//! beside him until he takes it up, and he lays it down before he goes on.
use super::{eat::Meal, *};
use crate::{
    parish::{Act, PEOPLE, Person},
    people::{
        Food, Rigid, Walk,
        stroke::{Held, Key, hold, placed},
        work::part,
    },
};
use glam::{Mat4, Quat};
use serde::Deserialize;
use std::{
    f32::consts::FRAC_PI_2,
    sync::{Arc, LazyLock},
};

#[cfg(test)]
mod find;

const BOOK: &str = include_str!("../../../assets/life/crafts.json");
/// Nobody sees from farther away what somebody has in his hands, in metres.
const SEEN: f32 = 70.;
/// Seconds in which he takes a thing up, or lays it down.
const TAKES: f32 = 1.1;
/// He works for so many seconds, and then stands and breathes for so many.
/// Everybody has his own share of what lies between the two numbers.
const WORKS: [f32; 2] = [14., 34.];
const BREATHES: [f32; 2] = [3., 8.];
/// One is so much quicker than another.
const APART: f32 = 0.09;
/// Seconds from one draught or bite to the next.
const SIPS: [f32; 2] = [9., 24.];
/// A thread is never shorter than this, in metres.
const SHORTEST: f32 = 0.01;
/// Which part of the spindle its thread is.
const THREAD: usize = 2;
/// The craft of whoever only stands there.
const NOTHING: &str = "nothing";
/// From this age on somebody is old, and up to this one a child. R
const OLD: u32 = 60;
const CHILD: u32 = 14;
/// The share of a round in which the thread grows, and how fast the spindle
/// turns, in radians a second.
const DRAWN: f32 = 0.8;
const TURNS: f32 = 17.;
/// How deep he stoops at the most, if the craft does not say it.
const DEEPEST: f32 = 0.5;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "kebab-case")]
enum Who {
    Anybody,
    Man,
    Woman,
    Child,
    Old,
    OldWoman,
}

impl Who {
    fn is(self, who: &str) -> bool {
        let Some(it) = PEOPLE.get(who) else {
            return self == Self::Anybody;
        };
        let grown = (CHILD + 1..OLD).contains(&it.age);
        match self {
            Self::Anybody => true,
            Self::Man => it.is_man() && grown,
            Self::Woman => !it.is_man() && grown,
            Self::Child => it.age <= CHILD,
            Self::Old => it.age >= OLD,
            Self::OldWoman => it.age >= OLD && !it.is_man(),
        }
    }
}

/// One moment of a movement, as the data have it.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Moment {
    at: f32,
    hand: [f32; 3],
    along: [f32; 3],
    palm: [f32; 3],
    elbow: [f32; 3],
    trunk: [f32; 2],
    grip: f32,
}

impl From<Moment> for Key {
    fn from(it: Moment) -> Self {
        Self {
            at: it.at,
            hand: it.hand,
            along: it.along,
            palm: it.palm,
            elbow: it.elbow,
            trunk: it.trunk,
            grip: it.grip,
        }
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Craft {
    id: String,
    #[serde(rename = "basis")]
    _basis: String,
    /// The model of assets/life/objects.json that he has in his hands.
    #[serde(default)]
    thing: Option<String>,
    /// How far along it the left hand is from the right one, and how far each
    /// of them is turned round it.
    #[serde(default)]
    left: Option<f32>,
    #[serde(default)]
    round: [f32; 2],
    #[serde(default)]
    keys: Vec<Moment>,
    /// The left hand holds something else, or nothing.
    #[serde(default)]
    other: Vec<Moment>,
    /// What the left hand has, if that is a thing of its own.
    #[serde(default)]
    second: Option<String>,
    /// The first one turns on a thread below the right hand, and the thread
    /// grows from the one length to the other until it is wound up.
    #[serde(default)]
    thread: Option<[f32; 2]>,
    /// It hangs from his fist by so much, and he can walk with it.
    #[serde(default)]
    hangs: Option<f32>,
    #[serde(default)]
    walks: bool,
    /// It lies on his shoulder, with its middle so far along it. He can walk
    /// with that too.
    #[serde(default)]
    shoulder: Option<f32>,
    /// He only holds it.
    #[serde(default)]
    still: bool,
    #[serde(default)]
    food: Option<String>,
    /// How far he stoops at the most to get there.
    #[serde(default)]
    deep: Option<f32>,
    #[serde(default, rename = "tip")]
    _tip: f32,
    #[serde(default, rename = "down")]
    _down: Option<[f32; 3]>,
    #[serde(default, rename = "wish")]
    _wish: Vec<serde_json::Value>,
    #[serde(default, rename = "reach")]
    _reach: Option<serde_json::Value>,
}

impl Craft {
    fn keys(moments: &[Moment]) -> Vec<Key> {
        moments.iter().map(|it| Key::from(*it)).collect()
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Where {
    place: String,
    who: Who,
    does: Vec<String>,
}

/// Whoever goes away from there has this with him until he is where he goes.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Brings {
    from: String,
    /// Only on the way to this place, if it is not the same wherever he goes.
    #[serde(default)]
    to: Option<String>,
    does: String,
}

struct Book {
    crafts: Vec<Craft>,
    keys: Vec<[Vec<Key>; 2]>,
    places: Vec<Where>,
    brings: Vec<Brings>,
}

static ALL: LazyLock<Book> = LazyLock::new(|| {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct File {
        #[serde(rename = "about")]
        _about: String,
        crafts: Vec<Craft>,
        #[serde(rename = "where")]
        places: Vec<Where>,
        brings: Vec<Brings>,
    }
    // The search can try something new without another build.
    let own = std::env::var("CRAFTS").ok().filter(|_| cfg!(test));
    let own = own.and_then(|path| std::fs::read_to_string(path).ok());
    let text = own.as_deref().unwrap_or(BOOK);
    let it: File = serde_json::from_str(text).expect("the crafts of the village");
    let keys = |it: &Craft| [Craft::keys(&it.keys), Craft::keys(&it.other)];
    Book {
        keys: it.crafts.iter().map(keys).collect(),
        crafts: it.crafts,
        places: it.places,
        brings: it.brings,
    }
});

/// A number between nought and one that belongs to these words and stays.
fn chance(words: &[&str], number: i64) -> f32 {
    let mut sum = 0xcbf2_9ce4_8422_2325u64 ^ number as u64;
    for byte in words.iter().flat_map(|it| it.bytes().chain([0])) {
        sum = (sum ^ u64::from(byte)).wrapping_mul(0x0000_0100_0000_01b3);
    }
    sum ^= sum >> 29;
    (sum.wrapping_mul(0x9e37_79b9_7f4a_7c15) >> 40) as f32 / (1u64 << 24) as f32
}

fn between([low, high]: [f32; 2], share: f32) -> f32 {
    low + (high - low) * share
}

/// A place of a house is named by what it is.
fn is_place(place: &str, name: &str) -> bool {
    place == name || (place.strip_suffix(name)).is_some_and(|house| house.ends_with('-'))
}

/// What somebody carries from one place to the other.
fn brings(from: &str, to: &str) -> Option<usize> {
    let own = |it: &&Brings| {
        is_place(from, &it.from) && it.to.as_ref().is_none_or(|name| is_place(to, name))
    };
    let it = ALL.brings.iter().find(own)?;
    Some(named(&it.does)?.0)
}

/// What somebody could do there today, the likeliest first.
fn choices(who: &str, place: &str, day: i64) -> Vec<usize> {
    let own = |it: &&Where| is_place(place, &it.place) && it.who.is(who);
    let Some(it) = ALL.places.iter().find(own) else {
        return vec![];
    };
    let first = (chance(&[who, place], day) * it.does.len() as f32) as usize;
    let order = (0..it.does.len()).map(|k| &it.does[(first + k) % it.does.len()]);
    let number = |id: &String| ALL.crafts.iter().position(|craft| craft.id == *id);
    // Some do nothing there on some days.
    let order = order.take_while(|id| *id != NOTHING);
    order.filter_map(number).collect()
}

/// Whether his hands are free there today.
pub(super) fn is_idle(who: &str, place: &str, day: i64) -> bool {
    choices(who, place, day).is_empty()
}

/// Where somebody is in a movement that comes again and again.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Turn(f32);

impl Turn {
    /// He goes on, or comes to the end of this round and stops there. Returns
    /// whether he has done one more.
    pub fn goes_on(&mut self, craft: &str, works: bool, dt: f32) -> bool {
        let Some((k, _)) = named(craft) else {
            return false;
        };
        let end = ALL.keys[k][0].last().map_or(0., |key| key.at);
        if end <= 0. || !works && self.0 <= 0. {
            return false;
        }
        self.0 += dt;
        let whole = self.0 >= end;
        if whole {
            self.0 = if works { self.0 - end } else { 0. };
        }
        whole
    }
}

fn named(craft: &str) -> Option<(usize, &'static Craft)> {
    (ALL.crafts.iter().enumerate()).find(|(_, it)| it.id == craft)
}

/// He has the tool of a craft in his hands, up to `share`. Returns its name and
/// where it is.
pub(super) fn holds(
    craft: &str,
    turn: Turn,
    share: f32,
    walk: &Walk,
    frame: &mut Frame,
) -> Option<(&'static str, Mat4)> {
    let (k, craft) = named(craft)?;
    let [has, _] = takes(k, turn.0, part(0., 1., share), walk, frame)?;
    Some((craft.thing.as_deref()?, has))
}

/// Both hands and the trunk at a moment of a craft. Returns where the things
/// of the right and of the left hand are.
fn takes(k: usize, at: f32, share: f32, walk: &Walk, frame: &mut Frame) -> Option<[Mat4; 2]> {
    let (craft, [right, left]) = (&ALL.crafts[k], &ALL.keys[k]);
    let last = right.last()?;
    let key = if craft.still {
        *last
    } else {
        Key::between(right, at)
    };
    let mut held = key.held();
    (held.round, held.share) = (craft.round[0], share);
    let other = match (craft.left, left.last()) {
        (Some(along), _) => Some(Held {
            at: held.at + along,
            round: craft.round[1],
            ..held
        }),
        (None, None) => None,
        (None, Some(end)) => Some(Held {
            share,
            ..Key::between(left, at.min(end.at)).held()
        }),
    };
    let mut trunk = key.trunk(craft.deep.unwrap_or(DEEPEST));
    trunk.deep *= share;
    trunk.turn *= share;
    hold(walk, frame, trunk, [Some(held), other]);
    Some([held, other.unwrap_or(held)].map(|it| placed(frame, it.thing)))
}

/// How long the thread is at this share of a round, and how far the spindle has
/// turned, in radians.
fn spins([short, long]: [f32; 2], at: f32, end: f32) -> [f32; 2] {
    let wound = 1. - part(DRAWN * end, end, at);
    let drawn = part(0., DRAWN * end, at).min(wound);
    [short + (long - short) * drawn, TURNS * at]
}

/// One of them at his work.
struct Hands {
    who: String,
    place: String,
    craft: usize,
    /// How far he has taken it up, up to one.
    share: f32,
    /// Seconds that he has worked or breathed, and where in the movement he is.
    since: f32,
    at: f32,
    meal: Meal,
    /// Where the thing is in this picture, and where it lies until he has it.
    thing: Option<Mat4>,
    lies: Option<Mat4>,
    /// What his left hand has, and the thread.
    second: Option<Mat4>,
    thread: Option<Mat4>,
}

impl Hands {
    fn new(who: &str, place: &str, craft: usize) -> Self {
        let own = chance(&[who, "when"], 0);
        Self {
            who: who.to_owned(),
            place: place.to_owned(),
            craft,
            share: 0.,
            since: own * WORKS[1],
            at: own * 2.,
            meal: Meal::default(),
            thing: None,
            lies: None,
            second: None,
            thread: None,
        }
    }

    /// The time of one picture. He works and rests by turns, and never stops in
    /// the middle of a movement.
    fn goes_on(&mut self, end: f32, dt: f32) {
        let own = chance(&[&self.who, "long"], 0);
        let (works, breathes) = (between(WORKS, own), between(BREATHES, 1. - own));
        self.since += dt;
        if self.since > works + breathes {
            self.since = 0.;
        }
        let quick = 1. + APART * (2. * chance(&[&self.who, "quick"], 0) - 1.);
        let rests = self.since > works;
        let next = self.at + dt * quick;
        self.at = if next >= end {
            if rests { end } else { next - end }
        } else if rests && self.at <= 0. {
            0.
        } else {
            next
        };
    }
}

/// How it lies on the ground beside him: along his right side, with its upper
/// end before him.
fn beside(at: Vec2, front: Vec2, high: f32) -> Rigid {
    let right = Vec2::new(front.y, -front.x);
    let along = front.extend(0.);
    let up = Vec3::Z;
    let turn = Quat::from_mat3(&glam::Mat3::from_cols(up.cross(along), up, along));
    Rigid {
        rotation: turn,
        offset: (at + 0.42 * right - 0.5 * front).extend(high + 0.03),
    }
}

#[derive(Default)]
pub(super) struct Crafts {
    walks: Vec<Arc<Walk>>,
    /// By the number of the actor.
    all: Vec<Option<Hands>>,
    /// Where each of them was at last, for whoever is on his way.
    was: Vec<String>,
}

impl Crafts {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>) {
        self.all = walks.iter().map(|_| None).collect();
        self.was = vec![String::new(); walks.len()];
        self.walks = walks;
    }

    /// Whether he is free for it: at his place, not spoken to, and in no fight
    /// or errand.
    fn is_free(who: &str, it: &Person, now: &Now) -> bool {
        let parish = &now.parish;
        let there = matches!(it.does, Some(Act::Work | Act::Rest | Act::Eat));
        there
            && it.called.is_none()
            && !parish.errands.contains_key(who)
            && !parish.lights.contains_key(who)
            && !parish.hurt.contains_key(who)
            && !parish.fight.foes.iter().any(|foe| foe == who)
            && !parish.hidden.contains(who)
            && !parish.is_dead(who)
    }
}

impl System for Crafts {
    fn waits(&self, _: Bound) -> bool {
        false
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let day = now.parish.now.day_number();
        let eye = now.lens.eye;
        for i in 1..self.all.len().min(frames.len()) {
            let who = &now.cast[i];
            let Some(person) = now.parish.folk.get(who) else {
                self.all[i] = None;
                continue;
            };
            let goes = person.does.is_none();
            if !goes && self.was[i] != person.place {
                self.was[i].clone_from(&person.place);
            }
            // Nobody sees what whoever is far away has in his hands.
            if frames[i].root.distance(eye) >= SEEN {
                self.all[i] = None;
                continue;
            }
            // On his way he has what he brings, or what he needs there.
            let load = goes.then(|| brings(&self.was[i], &person.place)).flatten();
            let place = match load {
                Some(_) => format!("from {}", self.was[i]),
                None => person.place.clone(),
            };
            if let Some(it) = self.all[i].as_mut().filter(|it| Some(it.craft) == load) {
                it.place.clone_from(&place);
            }
            let stays = (self.all[i].as_ref())
                .is_some_and(|it| it.who == *who && it.place == place || it.share > 0.);
            if !stays {
                // So many of the others have one, so that two never share it.
                let others = self.all.iter().enumerate().filter(|(k, _)| *k != i);
                let others: Vec<_> = others.filter_map(|(_, it)| it.as_ref()).collect();
                let count = |name: &str| {
                    let has = |it: &&&Hands| ALL.crafts[it.craft].thing.as_deref() == Some(name);
                    others.iter().filter(has).count()
                };
                let free = |k: &usize| {
                    let name = ALL.crafts[*k].thing.as_deref();
                    name.is_none_or(|name| count(name) < now.objects.count(name))
                };
                let own = load.map_or_else(|| choices(who, &place, day), |load| vec![load]);
                let choice = own.into_iter().find(free);
                self.all[i] = choice.map(|craft| Hands::new(who, &place, craft));
            }
            let Some(it) = &mut self.all[i] else { continue };
            let craft = &ALL.crafts[it.craft];
            let there = it.who == *who
                && it.place == place
                && (Self::is_free(who, person, now) || craft.walks && goes);
            let (walk, frame) = (&self.walks[i], &mut frames[i]);
            if let Some(food) = craft.food.as_deref().and_then(Food::of) {
                it.eats(food, there, walk, frame, now.dt);
                continue;
            }
            let goal = f32::from(there);
            it.share += (goal - it.share).clamp(-now.dt / TAKES, now.dt / TAKES);
            let front = frame.facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
            let front = front.truncate().normalize_or(Vec2::NEG_Y);
            if it.share <= 0. {
                // He has not come yet, or has gone on.
                if person.does.is_none() {
                    it.thing = it.lies;
                    continue;
                }
                let at = frame.root.truncate();
                let ground = now.floor.ground_height(at);
                it.lies = (!craft.walks).then(|| beside(at, front, ground).matrix());
            }
            if let Some(middle) = craft.shoulder {
                it.bears(middle, front, now.floor, walk, frame);
                continue;
            }
            if let Some(hangs) = craft.hangs {
                it.carries(hangs, walk, frame);
                continue;
            }
            let Some(end) = ALL.keys[it.craft][0].last().map(|key| key.at) else {
                continue;
            };
            if there && !craft.still {
                it.goes_on(end, now.dt);
            }
            let share = part(0., 1., it.share);
            let Some([mut has, second]) = takes(it.craft, it.at, share, walk, frame) else {
                continue;
            };
            let lain = |has| it.lies.map_or(has, |lies| blend(lies, has, share));
            if let Some(thread) = craft.thread {
                let [long, turned] = spins(thread, it.at, end);
                let hand = has.w_axis.truncate();
                // Without any length it would be no thing any more.
                let grows = Mat4::from_scale(Vec3::new(1., 1., (long * share).max(SHORTEST)));
                has = Mat4::from_translation(hand - long * Vec3::Z);
                it.thread = Some(lain(has) * grows);
                has *= Mat4::from_rotation_z(turned);
            }
            it.second = craft.second.as_ref().map(|_| lain(second));
            it.thing = Some(lain(has));
        }
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, _: &mut Pose) {
        for (i, it) in self.all.iter().enumerate() {
            let Some(it) = it else { continue };
            let craft = &ALL.crafts[it.craft];
            let holder = ("crafts", i as u64);
            if craft.food.is_some() {
                it.meal.show(holder, objects);
            } else if let (Some(name), Some(at)) = (&craft.thing, it.thing) {
                objects.put(name, holder, at);
                if let Some(thread) = it.thread {
                    objects.part(name, holder, THREAD, thread);
                }
                if let (Some(name), Some(at)) = (&craft.second, it.second) {
                    objects.put(name, holder, at);
                }
            }
        }
    }
}

/// From where it lies into his hands.
fn blend(from: Mat4, to: Mat4, share: f32) -> Mat4 {
    if share >= 1. {
        return to;
    }
    let ([_, a, p], [_, b, q]) = (split(from), split(to));
    let turn = Quat::from_vec4(a).slerp(Quat::from_vec4(b), share);
    Mat4::from_rotation_translation(turn, p.truncate().lerp(q.truncate(), share))
}

fn split(at: Mat4) -> [glam::Vec4; 3] {
    let (scale, turn, place) = at.to_scale_rotation_translation();
    [scale.extend(0.), turn.into(), place.extend(1.)]
}

impl Hands {
    /// He has it before him, and now and then he takes some of it.
    fn eats(&mut self, food: Food, there: bool, walk: &Walk, frame: &mut Frame, dt: f32) {
        self.since += dt;
        let next = between(SIPS, chance(&[&self.who, "sips"], self.at as i64));
        let wants = there && self.since > next;
        // A new one when this one is empty.
        let gone = self.at as usize % food.bites();
        let held = there.then_some((food, gone));
        if self.meal.advance(walk, held, wants, false, dt, frame) {
            self.at = (self.at.floor() + 1.) % 1e4;
            self.since = 0.;
        }
        self.share = f32::from(!self.meal.idle());
    }

    /// It lies on his shoulder. Until he has lifted it, and when he has let it
    /// go, it is on the ground beside him.
    fn bears(&mut self, middle: f32, front: Vec2, floor: &Footing, walk: &Walk, frame: &mut Frame) {
        let share = part(0., 1., self.share);
        let at = frame.root.truncate();
        let has = wood::bears(walk, frame, share).then(Rigid::moved(-middle * Vec3::Z));
        let lies = beside(at, front, floor.ground_height(at));
        self.thing = Some(blend(lies.matrix(), has.matrix(), share));
    }

    /// It hangs from his right fist and goes where he goes.
    fn carries(&mut self, hangs: f32, walk: &Walk, frame: &mut Frame) {
        let share = part(0., 1., self.share);
        self.thing = Some(hung(hangs, walk, frame, [share, 0., share]));
    }
}

/// The pail in his right hand, up to `share`, while he stoops with it as far as
/// the ground, up to `low`.
pub(super) fn pail(walk: &Walk, frame: &mut Frame, share: f32, low: f32) -> Mat4 {
    let hangs = named("pail").and_then(|(_, it)| it.hangs).unwrap_or(0.42);
    let low = part(0., 1., low);
    hung(hangs, walk, frame, [part(0., 1., share), low, 1. - low])
}

/// It stands on the ground there.
pub(super) fn stands(at: Vec2, front: Vec2, floor: &Footing) -> Mat4 {
    let turn = Quat::from_rotation_z(front.y.atan2(front.x) + FRAC_PI_2);
    Mat4::from_rotation_translation(turn, at.extend(floor.ground_height(at)))
}

/// How far his hand is there, how far he stoops, and how far the thing is off
/// the ground. Returns where it is.
fn hung(hangs: f32, walk: &Walk, frame: &mut Frame, [share, low, up]: [f32; 3]) -> Mat4 {
    let upon = |high: f32, deep: f32| high + (deep - high) * low;
    let key = Key {
        at: 0.,
        hand: [-0.29, upon(0.02, -0.34), upon(0.76, 0.4)],
        along: [0., -1., 0.],
        palm: [1., 0., 0.],
        elbow: [-0.25, 0.55, -1.],
        trunk: [0.05, upon(0.02, 0.95)],
        grip: 0.,
    };
    let held = Held {
        share,
        ..key.held()
    };
    let mut trunk = key.trunk(upon(0.1, 0.8));
    trunk.deep *= share;
    trunk.turn *= share;
    hold(walk, frame, trunk, [Some(held), None]);
    let hand = placed(frame, held.thing).w_axis.truncate();
    // Its handle runs along the fist.
    let front = frame.facing.unwrap_or(Quat::IDENTITY) * Quat::from_rotation_z(FRAC_PI_2);
    let ground = frame.root.z;
    let high = ground.max(hand.z - hangs - 0.02);
    // It stands on the ground until he has lifted it.
    let at = hand.with_z(ground + (high - ground) * up);
    Mat4::from_rotation_translation(front, at)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_craft_has_what_it_needs() {
        let things = crate::scene::objects::list().unwrap();
        for (craft, [keys, _]) in ALL.crafts.iter().zip(&ALL.keys) {
            let id = &craft.id;
            if let Some(food) = &craft.food {
                assert!(Food::of(food).is_some(), "{id}");
                continue;
            }
            let thing = craft.thing.as_ref().expect(id);
            assert!(things.iter().any(|it| it.name == *thing), "{id}: {thing}");
            assert!(
                craft.hangs.or(craft.shoulder).is_some() || !keys.is_empty(),
                "{id} has no keys"
            );
            let end = keys.last().map_or(1., |key| key.at);
            assert!(craft.still || end > 0., "{id} never comes to an end");
            // One round ends as it began.
            if let [first, .., last] = keys.as_slice() {
                let apart = Vec3::from(first.hand).distance(last.hand.into());
                assert!(apart < 1e-3, "{id} jumps by {apart} m");
            }
        }
        let known = |id: &String| id == NOTHING || ALL.crafts.iter().any(|it| it.id == *id);
        assert!(ALL.places.iter().all(|it| it.does.iter().all(known)));
        assert!(ALL.brings.iter().all(|it| known(&it.does)));
    }

    #[test]
    fn whoever_has_fetched_water_brings_it_home() {
        let pail = named("pail").map(|(k, _)| k);
        assert_eq!(brings("ford", "west-6-yard"), pail);
        assert_eq!(brings("west-6-yard", "ford"), None);
        assert_eq!(brings("", "ford"), None);
    }

    #[test]
    fn somebody_does_the_same_thing_all_day_and_not_every_day() {
        let days: Vec<_> = (0..12)
            .map(|day| choices("magota", "west-1-yard", day)[0])
            .collect();
        assert_eq!(choices("magota", "west-1-yard", 3)[0], days[3]);
        assert!(days.iter().any(|it| *it != days[0]));
        assert!(choices("magota", "altar", 3).is_empty());
    }
}
