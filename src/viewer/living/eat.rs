//! Eating and drinking. X takes a bite or a draught of what he has in his
//! right hand, and what he has had of a thing is gone from it, wherever it is.
//! The pose is in `people::eat`. A `Meal` serves for any man: it wants to know
//! what he holds and whether he would like a bite, and says when his mouth has
//! closed over one.
use super::{
    objects::Holder,
    pack::whose,
    rest::{Course, RATE},
    *,
};
use crate::{
    motion::AWAY,
    parish::Sort,
    people::{
        Eating, Food, Served, Walk,
        eat::{BITING, CHEWING, DRINKING, ale, chews, opens},
        mouth::Bite,
    },
};
use legend::kept;
use std::sync::Arc;

#[cfg(test)]
mod tests;

/// Seconds that his hand needs back and forth: to his hip, from there to his
/// chest, and from there to his mouth.
const REACHING: [f32; 2] = [0.45, 0.42];
const LIFTING: [f32; 2] = [0.50, 0.55];
const RAISING: [f32; 2] = [0.75, 0.80];
/// He is so many times as quick when his hand is wanted for something else.
const HURRY: f32 = 2.;
/// Seconds in which the hand of a man who falls lets go of everything.
const FALLS: f32 = 0.12;
/// He takes the next bite when the last one is as good as gone.
const NEXT: f32 = CHEWING - 0.6;
/// A draught is drunk when so much of its time is over, even if he stops then.
const DRUNK: f32 = 0.4;
/// Seconds to push the food out of his hand, and to open or close his fingers.
const PUSHING: f32 = 0.45;
const OPENING: f32 = 0.30;
/// How fast his mouth can move: radians and metres a second for the jaw, and
/// times a second for the lips.
const JAW: f32 = 1.8;
const ASIDE: f32 = 0.05;
const LIPS: f32 = 8.;
/// Nobody eats while he goes faster than this, in metres a second.
const RUNS: f32 = 2.2;

/// What he would like to do with his hand.
#[derive(Clone, Copy, Debug, PartialEq, PartialOrd)]
enum Goal {
    Down,
    Hold,
    Bite,
}

/// His hand and his mouth between two steps.
#[derive(Clone, Copy, Debug, Default)]
struct Hand {
    reach: Course,
    lift: Course,
    near: Course,
    /// How many bites he had had before this one, how many seconds it has been
    /// at his lips, and whether he has had it.
    bite: usize,
    at: f32,
    done: bool,
    out: f32,
    holds: f32,
    /// Seconds that he has chewed what is in his mouth.
    chews: Option<f32>,
    mouth: Bite,
}

/// Go from one value towards another by no more than this.
fn go(at: &mut f32, goal: f32, most: f32) {
    *at += (goal - *at).clamp(-most, most);
}

impl Hand {
    /// It takes up something of which he has had so many bites.
    fn begin(&mut self, food: Food, gone: usize) {
        *self = Self {
            reach: self.reach,
            chews: self.chews,
            mouth: self.mouth,
            bite: gone,
            out: food.pushed(gone),
            holds: 1.,
            ..Self::default()
        };
    }

    /// One step of time. True when his mouth has closed over a bite.
    fn step(&mut self, food: Food, goal: Goal, gone: usize, pace: f32, dt: f32) -> bool {
        let cup = food == Food::Cup;
        let time = if cup { DRINKING } else { BITING };
        let room = self.chews.is_none_or(|t| t > NEXT);
        let wants = goal == Goal::Bite && room && !self.done && gone < food.bites();
        // Where his teeth are in he bites through, whatever happens.
        let bites = !cup && self.at > 0. && !self.done;
        let quick = pace * dt;
        (self.near).step(wants && self.lift.at >= 1. || bites, RAISING, quick);
        let up = goal >= Goal::Hold && self.reach.at >= 1. || self.near.at > 0.;
        self.lift.step(up, LIFTING, quick);
        let there = goal >= Goal::Hold || self.lift.at > 0.;
        self.reach.step(there, REACHING, quick);

        let was = self.done;
        if self.done || self.near.at >= 1. {
            self.at = (self.at + dt).min(time);
            self.done |= self.at >= time;
        } else if self.at > DRUNK * time {
            self.done = true;
        } else {
            self.at = (self.at - dt).max(0.);
        }
        let closed = self.done && !was;
        if closed && !cup {
            self.chews = Some(0.);
        } else {
            let t = self.chews.map(|t| t + dt);
            self.chews = t.filter(|t| *t < CHEWING);
        }
        if self.near.at <= 0. {
            (self.at, self.done, self.bite) = (0., false, gone);
        }

        go(&mut self.out, food.pushed(self.bite), dt / PUSHING);
        let holds = f32::from(cup || gone + usize::from(closed) < food.bites());
        go(&mut self.holds, holds, dt / OPENING);
        let mouth = match self.chews {
            _ if !self.done && (self.at > 0. || wants && self.near.at > 0.4) => {
                opens(food, self.near.at, self.at)
            }
            Some(t) => chews(t),
            None => Bite::default(),
        };
        go(&mut self.mouth.jaw, mouth.jaw, JAW * dt);
        go(&mut self.mouth.aside, mouth.aside, ASIDE * dt);
        go(&mut self.mouth.lips, mouth.lips, LIPS * dt);
        closed
    }

    fn eating(&self) -> Eating {
        Eating {
            reach: self.reach.at,
            lift: self.lift.at,
            near: self.near.at,
            bite: self.bite,
            at: self.at,
            out: self.out,
            holds: self.holds,
            mouth: self.mouth,
        }
    }

    /// Hand and mouth are back where they were before he had anything.
    fn rests(&self) -> bool {
        self.reach.at <= 0. && self.chews.is_none() && self.mouth == Bite::default()
    }

    /// Nothing moves any more but his jaw.
    fn still(&self, goal: Goal) -> bool {
        let at = f32::from(goal >= Goal::Hold);
        self.near.at <= 0. && self.lift.at == at && self.reach.at == at
    }
}

/// One man and what he eats.
#[derive(Default)]
pub(super) struct Meal {
    hand: Hand,
    /// The part of a step that the picture is ahead of the last one.
    ahead: f32,
    /// What he has in his hand, and how many bites of it are gone.
    food: Option<(Food, usize)>,
    /// He has given it out of his hand, which goes down without it.
    empty: bool,
    /// Where it is in this picture.
    served: Option<(Eating, Served)>,
}

impl Meal {
    /// It is not in his hand any more.
    pub fn let_go(&mut self) {
        self.empty = true;
    }

    /// Whether his hand is free for something else.
    pub fn idle(&self) -> bool {
        self.food.is_none() || self.hand.lift.at <= 0.
    }

    /// He falls, and his hand is where the fall has it.
    pub fn drop(&mut self, walk: &Walk, dt: f32, frame: &mut Frame) {
        let hand = &mut self.hand;
        go(&mut hand.reach.at, 0., dt / FALLS);
        (hand.chews, hand.mouth) = (None, Bite::default());
        self.empty = true;
        self.pose(walk, self.hand, frame);
        if self.hand.reach.at <= 0. {
            *self = Self::default();
        }
    }

    /// The time of one picture passes. `held` is what he has in his hand and
    /// how many bites of it he has had. True when his mouth has closed over a
    /// bite, which is gone from then on. Without any time his hand is at once
    /// where it wants to be.
    pub fn advance(
        &mut self,
        walk: &Walk,
        held: Option<(Food, usize)>,
        bites: bool,
        hurry: bool,
        dt: f32,
        frame: &mut Frame,
    ) -> bool {
        if let Some((food, gone)) = held
            && (self.idle() || self.food.is_some_and(|(before, _)| before == food))
        {
            if self.idle() && self.food != held {
                self.hand.begin(food, gone);
            }
            (self.food, self.empty) = (held, false);
        }
        let Some((food, _)) = self.food else {
            self.served = None;
            return false;
        };
        let mut goal = match held {
            Some((other, _)) if other == food && bites => Goal::Bite,
            Some((other, _)) if other == food => Goal::Hold,
            _ => Goal::Down,
        };
        let pace = if hurry { HURRY } else { 1. };
        let mut closed = false;
        let mut step = |it: &mut Self, goal| {
            let gone = it.food.map_or(0, |(_, gone)| gone);
            let now = it.hand.step(food, goal, gone, pace, 1. / RATE);
            if now {
                it.food = Some((food, gone + 1));
            }
            closed |= now;
            now
        };
        if dt > 0. {
            self.ahead += dt * RATE;
            let whole = (self.ahead + 1e-3).floor();
            for _ in 0..whole as u32 {
                if step(self, goal) {
                    goal = goal.min_hold();
                }
            }
            self.ahead = (self.ahead - whole).max(0.);
        } else {
            goal = goal.min_hold();
            for _ in 0..4 * RATE as u32 {
                if self.hand.still(goal) {
                    break;
                }
                step(self, goal);
            }
        }
        let mut shown = self.hand;
        let gone = self.food.map_or(0, |(_, gone)| gone);
        shown.step(food, goal, gone, pace, self.ahead / RATE);
        self.pose(walk, shown, frame);
        if goal == Goal::Down && self.hand.rests() {
            self.food = None;
        }
        closed
    }

    fn pose(&mut self, walk: &Walk, hand: Hand, frame: &mut Frame) {
        self.served = None;
        let Some((food, _)) = self.food.filter(|_| !hand.rests()) else {
            return;
        };
        let how = hand.eating();
        let served = walk.eat(frame, food, &how);
        // It is in his hand from the moment his fingers are closed round it.
        if !self.empty && (how.reach >= 1. || how.lift > 0.) {
            self.served = Some((how, served));
        }
    }

    /// What is left of it is in his hand, and a piece may be in his teeth.
    pub fn show(&self, holder: Holder, objects: &mut Objects) {
        let (Some((food, gone)), Some((how, served))) = (self.food, self.served) else {
            return;
        };
        if !objects.put(food.model(), holder, served.food) {
            return;
        }
        match food {
            Food::Cup => pour(objects, holder, served.food, how.left()),
            _ => {
                portion(objects, food, holder, gone);
                if how.at > 0. && how.bite == gone {
                    objects.part(food.model(), holder, gone, served.piece);
                }
            }
        }
    }
}

impl Goal {
    /// The same without a bite.
    fn min_hold(self) -> Self {
        if self == Self::Bite { Self::Hold } else { self }
    }
}

/// So many bites are gone from it.
fn portion(objects: &mut Objects, food: Food, holder: Holder, gone: usize) {
    for bite in 0..gone {
        objects.part(food.model(), holder, bite, AWAY);
    }
}

/// The ale in a cup at this place.
fn pour(objects: &mut Objects, holder: Holder, cup: glam::Mat4, left: f32) {
    let ale = ale(cup, left).unwrap_or(AWAY);
    objects.part(Food::Cup.model(), holder, 1, ale);
}

/// A thing that lies somewhere looks as he has left it.
pub(super) fn left_over(objects: &mut Objects, model: &str, holder: Holder, worn: f32) {
    let Some(food) = Food::of(model) else {
        return;
    };
    match food {
        Food::Cup => {
            if let Some(cup) = objects.place(model, holder) {
                pour(objects, holder, cup, 1. - worn);
            }
        }
        _ => portion(objects, food, holder, bites(food, worn)),
    }
}

/// How many bites of something he has had.
fn bites(food: Food, worn: f32) -> usize {
    (worn * food.bites() as f32).round() as usize
}

#[derive(Default)]
pub(super) struct Eat {
    pub walk: Option<Arc<Walk>>,
    pub meal: Meal,
    /// He would like a bite.
    wish: bool,
    /// Where his feet were in the last picture, and whether he runs.
    stood: Option<Vec3>,
    runs: bool,
    /// Seconds by which his clock is ahead behind a page.
    ahead: f32,
    /// Whether he was hungry and tired in the last picture.
    felt: [bool; 2],
}

impl Eat {
    /// He goes on with his meal in the place of this one, whose measures lie so
    /// far from those of the other one.
    pub fn takes_over(&mut self, from: &mut Self, by: Vec3) {
        std::mem::swap(self, from);
        for (it, by) in [(self, by), (from, -by)] {
            it.stood = it.stood.map(|at| at + by);
        }
    }

    pub fn settle(&mut self, scene: &Scene) {
        self.walk = scene.actors.first().map(|his| his.walk.clone());
    }
}

/// Something to eat or to drink in his hand. It has to go down before the hand
/// can do anything else.
pub(super) fn full(man: &crate::parish::Man) -> bool {
    man.held
        .as_ref()
        .is_some_and(|it| Food::of(&it.kind).is_some())
}

impl System for Eat {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let held = now.parish.man.held.as_ref();
        let Some((thing, kind)) = held.and_then(|it| Some((it, now.kinds.of(it)?))) else {
            return vec![];
        };
        if now.fights() || self.runs || !full(&now.parish.man) {
            return vec![];
        }
        let take = match kind.sort {
            Sort::Drink => "Drink from",
            _ => "Take a bite of",
        };
        vec![Offer {
            at: now.view.eye,
            reach: 1.,
            line: kept(format!("{take} {}", whose(thing, kind))),
            id: 0,
        }]
    }

    fn take(&mut self, _id: usize, _now: &mut Now) -> Result<()> {
        self.wish = true;
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let (Some(walk), Some(his)) = (self.walk.clone(), frames.first_mut()) else {
            return Ok(());
        };
        // One line when it begins, and none when it passes.
        let feels = now.parish.man.body.feels();
        let begins = (0..2).any(|i| feels[i] && !self.felt[i]);
        self.felt = feels;
        if let Some(line) = now.parish.man.body.told().filter(|_| begins) {
            now.say(line);
        }
        let dt = now.dt;
        if let Some(was) = self.stood.replace(his.root).filter(|_| dt > 0.) {
            let far = (his.root - was).truncate().length();
            self.runs = far > RUNS * dt && far < 0.4 + 9. * dt;
        }
        let duel = now.bout.as_ref().map(|bout| &bout.duel);
        let wanted = now.parish.man.drawn || now.loaded() || now.fights();
        let man = &mut now.parish.man;
        if duel.is_some_and(|duel| duel.down()) {
            if full(man) {
                man.put_away();
            }
            self.wish = false;
            self.meal.drop(&walk, dt, his);
            return Ok(());
        }
        // His hand goes down first, and then it is free.
        if wanted && full(man) && self.meal.idle() {
            man.put_away();
        }
        let held = (man.held.as_ref())
            .and_then(|it| Food::of(&it.kind).map(|food| (food, bites(food, it.worn))))
            .filter(|_| !wanted);
        self.wish &= held.is_some() && !self.runs;

        if dt > 0. {
            self.ahead = 0.;
        }
        let before = self.meal.hand.lift.at;
        let closed = (self.meal).advance(&walk, held, self.wish, wanted, dt, his);
        if closed {
            man.bite(now.kinds);
        }
        self.wish &= !closed && dt > 0.;
        // Behind a page he is seen as he will be, and his body and his clothes
        // follow a jump of his clock.
        if dt == 0. && self.meal.hand.lift.at != before {
            self.ahead += 1.;
        }
        his.time += self.ahead;
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, _: &mut Pose) {
        self.meal.show(("eat", 0), objects);
    }
}
