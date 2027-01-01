//! Sitting, lying down, sleeping, eating and drinking. He goes to the seat on
//! his own feet, and whatever he does there he can turn back from at any time.
use super::*;
use crate::people::{Posture, Rigid, Seat, Walk, seats};
use glam::{Mat3, Quat, Vec2};
use std::sync::Arc;

#[cfg(test)]
mod tests;

/// Steps a second of all that moves here, whatever the picture does.
pub(super) const RATE: f32 = 120.;
/// How near his feet have to be to a seat to think of it, in metres.
const REACH: f32 = 1.4;
/// Seconds to get up from the seat and to sit down, to rise from the bed and
/// to lie down, to wake and to fall asleep. The way over the bed takes as long
/// as it does people (docs/engineering/lying-down.md).
const SITTING: [f32; 2] = [1.9, 2.1];
const LYING: [f32; 2] = [3.8, 3.9];
const SLEEPING: [f32; 2] = [1.2, 1.6];
/// Seconds until he who turns back goes the other way over the bed.
const TURNS: f32 = 0.45;
/// Seconds until a movement is at its speed.
const EASE: f32 = 0.25;
/// He lies back once he has got this far on his way to the seat. He gets up
/// from there once he has got as far on the way back.
const SEATED: f32 = 0.94;
/// So near to the place, in metres, and to the side that he wants to the
/// front there, as a cosine, he begins with what he came for. Nobody stands
/// about first. His last step and the rest of the turn go into it.
const PLACE: f32 = 0.03;
const TURN: f32 = 0.966;
/// He gives up if he has not got there after so many seconds.
const PATIENCE: f32 = 9.;
/// A way round the seat keeps this far to the side of it.
const ROUND: f32 = 0.56;
/// Round a place of work he goes by one of so many points, in rings of so
/// many metres.
const DETOUR: usize = 12;
const DETOURS: [f32; 3] = [0.7, 1.2, 1.9];
/// The middle of a sword that lies flat is so high above the floor.
const FLAT: f32 = 0.017;

/// What he does with the seat he is on. The seats of the place have the
/// numbers from nothing on.
const GET_UP: usize = usize::MAX;
/// How he leaves a seat, beside whatever X does there.
pub(super) const UP: &str = "       W   Get up";
const SLEEP: usize = usize::MAX - 1;

#[derive(Clone, Copy, Debug, Default, PartialEq, PartialOrd)]
pub(super) enum Goal {
    #[default]
    Up,
    Sit,
    Lie,
    Sleep,
}

/// How long he sleeps when he has lain down in his own bed. Days go by as if he
/// had worked on each of them.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(super) enum Sleeps {
    #[default]
    Night,
    /// Until the morning on which the story needs him, and he knows of it.
    Scene,
    /// For a week, or until something comes that he does not know of yet.
    Week,
}

/// Nobody lets fewer nights than these go by at once.
const NIGHTS: f64 = 2.;

impl Sleeps {
    /// The first morning, and the last one of these.
    fn until(self, now: &Now) -> parish::Moment {
        let first = now.parish.now.next(MORNING);
        let next = now.parish.next_scene().map(|it| it.morning);
        let week = first.after(6. * parish::DAY);
        let until = match self {
            Self::Night => first,
            Self::Scene => next.unwrap_or(first),
            Self::Week => next.map_or(week, |next| if next < week { next } else { week }),
        };
        if until < first { first } else { until }
    }

    /// Whether he can do so here.
    fn is_open(self, now: &Now) -> bool {
        let far = self.until(now).since(now.parish.now.next(MORNING));
        let home = now.parish.place == Place::Wharram && now.parish.days_owed() == 0;
        let told = now.parish.next_scene().is_some_and(|it| it.name.is_some());
        match self {
            Self::Night => true,
            Self::Scene => home && told && far >= (NIGHTS - 1.) * parish::DAY - 1.,
            Self::Week => home && far >= (NIGHTS - 1.) * parish::DAY - 1.,
        }
    }

    fn after(self, now: &Now) -> Self {
        let all = [Self::Night, Self::Scene, Self::Week];
        let at = all.iter().position(|it| *it == self).unwrap_or(0);
        let mut next = (1..=all.len()).map(|k| all[(at + k) % all.len()]);
        next.find(|it| it.is_open(now)).unwrap_or_default()
    }

    fn line(self, now: &Now) -> &'static str {
        let until = match self {
            Self::Night => "until morning".to_owned(),
            Self::Scene => {
                let next = now.parish.next_scene();
                let name = next.and_then(|it| it.name).unwrap_or("morning");
                let name = name
                    .strip_prefix("The ")
                    .map_or(name.to_owned(), |it| format!("the {it}"));
                let day = self.until(now).day_name();
                format!("until {name}, {day}")
            }
            Self::Week => match self.until(now).since(now.parish.now) / parish::DAY {
                days if days > 6. => "for a week".to_owned(),
                _ => format!("until {}", self.until(now).day_name()),
            },
        };
        let more = if self.after(now) == self {
            ""
        } else {
            "       T   Longer"
        };
        let more = if self != Self::Night && self.after(now) == Self::Night {
            "       T   Only tonight"
        } else {
            more
        };
        legend::kept(format!("Sleep {until}{more}{UP}"))
    }
}

/// A movement from nothing to one and back.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Course {
    pub at: f32,
    rate: f32,
}

impl Course {
    /// One step of time. It takes so many seconds back, and on.
    pub fn step(&mut self, on: bool, seconds: [f32; 2], dt: f32) {
        let most = 1. / seconds[usize::from(on)];
        let rate = if on { most } else { -most };
        let gain = most * dt / EASE;
        self.rate += (rate - self.rate).clamp(-gain, gain);
        self.at += self.rate * dt;
        if self.at <= 0. || self.at >= 1. {
            *self = Self {
                at: self.at.clamp(0., 1.),
                rate: 0.,
            };
        }
    }
}

/// He goes to a place on his own feet, until he is there. Whoever leads him
/// goes on doing so then, until he stands as he should.
#[derive(Debug, Default)]
pub(super) struct Approach {
    /// Corners on the way there.
    corners: Vec<Vec2>,
    /// Seconds he has been on his way.
    age: f32,
}

/// Whether he could go straight from one point to the other.
pub(super) fn free(floor: &Footing, height: f32, [a, b]: [Vec2; 2]) -> bool {
    let end = floor.step(a.extend(height), (b - a).extend(0.));
    end.truncate().distance(b) < 0.01
}

impl Approach {
    pub fn round(corners: Vec<Vec2>) -> Self {
        Self {
            corners,
            ..Self::default()
        }
    }

    /// The shortest free way to a point that is not far away, over one corner
    /// if need be.
    pub fn find(floor: &Footing, eye: Vec3, to: Vec2) -> Option<Self> {
        let from = eye.truncate();
        if free(floor, eye.z, [from, to]) {
            return Some(Self::default());
        }
        let corners = DETOURS.iter().flat_map(|far| {
            (0..DETOUR).map(move |k| {
                let turn = std::f32::consts::TAU * k as f32 / DETOUR as f32;
                to + *far * Vec2::from_angle(turn)
            })
        });
        let long = |p: &Vec2| from.distance(*p) + p.distance(to);
        corners
            .filter(|&p| free(floor, eye.z, [from, p]) && free(floor, eye.z, [p, to]))
            .min_by(|a, b| long(a).total_cmp(&long(b)))
            .map(|corner| Self::round(vec![corner]))
    }

    pub fn way(&self, to: Vec2, front: Vec2) -> Way {
        match self.corners.first() {
            Some(&to) => Way { to, front: None },
            None => Way {
                to,
                front: Some(front),
            },
        }
    }

    /// One picture of it. Returns whether he is there, once he is, or has
    /// given up.
    pub fn step(&mut self, to: Vec2, front: Vec2, now: &Now, frame: &Frame) -> Option<bool> {
        self.age += now.dt;
        let eye = now.view.eye.truncate();
        if self.corners.first().is_some_and(|c| c.distance(eye) < 0.05) {
            self.corners.remove(0);
            self.age = 0.;
        }
        let ahead = frame.facing.map(|q| (q * Vec3::NEG_Y).truncate());
        let there = self.corners.is_empty()
            && eye.distance(to) < PLACE
            && ahead.is_some_and(|a| a.dot(front) > TURN);
        (there || self.age > PATIENCE).then_some(there)
    }
}

#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Body {
    down: Course,
    laid: Course,
    asleep: Course,
    rises: f32,
}

impl Body {
    pub fn step(&mut self, goal: Goal, dt: f32) {
        let sleeps = goal == Goal::Sleep && self.laid.at >= 1.;
        self.asleep.step(sleeps, SLEEPING, dt);
        let lies = goal >= Goal::Lie && self.down.at >= SEATED || self.asleep.at > 0.4;
        // At either end of the way over the bed he takes the right one at once.
        let free = self.laid.at > 0. && self.laid.at < 1.;
        let step = if free { dt / TURNS } else { 1. };
        self.rises = (self.rises + if lies { -step } else { step }).clamp(0., 1.);
        self.laid.step(lies, LYING, dt);
        let sits = goal >= Goal::Sit || self.laid.at > 1. - SEATED;
        self.down.step(sits, SITTING, dt);
    }

    /// He is on his feet.
    pub fn stands(self) -> bool {
        self.down.at <= 0.
    }

    pub fn posture(self) -> Posture {
        Posture {
            down: self.down.at,
            laid: self.laid.at,
            rises: self.rises,
            asleep: self.asleep.at,
        }
    }
}

#[derive(Default)]
pub(super) struct Rest {
    walk: Option<Arc<Walk>>,
    /// Every seat and every bed of the place.
    seats: Arc<[Seat]>,
    /// Which of them he goes to or is on, and how he goes there.
    seat: Option<usize>,
    approach: Approach,
    /// He is at the seat and has begun to use it.
    on: bool,
    goal: Goal,
    body: Body,
    /// The part of a step that the picture is ahead of the last one.
    ahead: f32,
    /// Seconds of the night that he sleeps through now.
    night: Option<f64>,
    rested: bool,
    sleeps: Sleeps,
    /// From where he would stand to where he is.
    aside: Vec3,
}

/// The corners on a free way to the place before a seat.
fn way_to(floor: &Footing, eye: Vec3, seat: &Seat) -> Option<Vec<Vec2>> {
    let free = |a: Vec2, b: Vec2| free(floor, eye.z, [a, b]);
    let from = eye.truncate();
    let to = Vec2::from(seat.feet);
    if free(from, to) {
        return Some(vec![]);
    }
    let side = Vec2::from(seat.front).perp() * ROUND;
    [to + side, to - side]
        .into_iter()
        .filter(|&corner| free(from, corner) && free(corner, to))
        .min_by(|a, b| from.distance(*a).total_cmp(&from.distance(*b)))
        .map(|corner| vec![corner])
}

/// How his sword lies on the floor beside the seat.
fn beside(seat: &Seat, floor: &Footing) -> Rigid {
    let there = |p: [f32; 2]| Vec2::from(p).extend(floor.ground_height(p.into()) + FLAT);
    let [hilt, point] = seat.sword.map(there);
    let blade = (point - hilt).normalize();
    let edge = blade.cross(Vec3::Z).normalize();
    Rigid {
        rotation: Quat::from_mat3(&Mat3::from_cols(edge, blade.cross(edge), blade)),
        offset: hilt,
    }
}

impl Rest {
    pub fn settle(&mut self, scene: &Scene) {
        self.walk = scene.actors.first().map(|a| a.walk.clone());
        let (home, own) = match &scene.site {
            Some(site) => (site.place == Place::Wharram, &site.seats[..]),
            None => (true, &[][..]),
        };
        // The village has a list, and rooms that were added bring theirs.
        let old = if home { seats() } else { &[] };
        self.seats = [old, own].concat().into();
    }

    pub fn way(&self) -> Option<Way> {
        let seat = &self.seats[self.seat?];
        Some(self.approach.way(seat.feet.into(), seat.front.into()))
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    /// He lies there and thinks of sleeping for more than one night.
    pub fn longer(&mut self, now: &Now) -> bool {
        let lies = self.goal == Goal::Lie && !self.rested && self.body.laid.at >= SEATED;
        if lies {
            self.sleeps = self.sleeps.after(now);
        }
        lies
    }

    /// His body in this picture, which lies between two steps.
    fn shown(&self) -> Body {
        let mut body = self.body;
        body.step(self.goal, self.ahead / RATE);
        body
    }

    /// He stands, or falls, or is somewhere else.
    fn leave(&mut self) {
        *self = Self {
            walk: self.walk.take(),
            seats: self.seats.clone(),
            ..Self::default()
        };
    }
}

impl System for Rest {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        let free = |bout: &&mut Bout| bout.duel.bare() && !bout.duel.on_guard();
        if !now.bout.as_ref().is_none_or(free) {
            return vec![];
        }
        if self.seat.is_some() {
            let done = |course: Course| course.at >= SEATED;
            let (line, id) = match self.goal {
                // X takes a bite of what he holds, and W gets him up.
                Goal::Sit if now.parish.man.held.is_some() => return vec![],
                Goal::Sit if done(self.body.down) => ("Get up", GET_UP),
                Goal::Lie if done(self.body.laid) && self.rested => ("Get up", GET_UP),
                Goal::Lie if done(self.body.laid) => (self.sleeps.line(now), SLEEP),
                _ => return vec![],
            };
            // Wherever he looks.
            let at = now.view.eye + now.view.forward;
            let reach = 2. * REACH;
            return vec![Offer {
                at,
                reach,
                line,
                id,
            }];
        }
        let near = |seat: &Seat| {
            let at = Vec3::from(seat.at);
            let way = at - now.view.eye;
            way.truncate().length() < REACH
                && way.z.abs() < 2.
                && way_to(now.floor, now.view.eye, seat).is_some()
        };
        let all = self.seats.iter().enumerate().filter(|(_, seat)| near(seat));
        all.map(|(id, seat)| Offer {
            at: seat.at.into(),
            reach: REACH,
            line: if seat.bed.is_some() {
                "Lie down"
            } else {
                "Sit down"
            },
            id,
        })
        .collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        match id {
            GET_UP => self.goal = Goal::Up,
            SLEEP if now.is_held_up() => {}
            SLEEP if now.is_needed(self.sleeps.until(now).since(now.parish.now)) => {}
            SLEEP => self.goal = Goal::Sleep,
            _ => {
                let seat = &self.seats[id];
                let lies = seat.bed.is_some();
                if let Some(corners) = way_to(now.floor, now.view.eye, seat) {
                    self.leave();
                    self.approach = Approach::round(corners);
                    self.seat = Some(id);
                    self.goal = if lies { Goal::Lie } else { Goal::Sit };
                }
            }
        }
        Ok(())
    }

    /// Whoever wants to walk gets up first. The key still means a step.
    fn press(&mut self, key: K, _now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            if self.on {
                self.goal = Goal::Up;
            } else {
                self.leave();
            }
        }
        Ok(false)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        let seats = self.seats.clone();
        let chosen = self.seat.map(|id| &seats[id]);
        let used = chosen.filter(|_| self.on);
        now.parish.man.aside = used.is_some() && now.parish.man.girt();
        if let Some(bout) = &mut now.bout {
            bout.duel
                .lay_aside(used.map(|seat| beside(seat, now.floor)));
        }
        let (Some(seat), Some(walk)) = (chosen, self.walk.clone()) else {
            return Ok(());
        };
        let duel = now.bout.as_ref().map(|bout| &bout.duel);
        let away = Vec2::from(seat.feet).distance(now.view.eye.truncate());
        if duel.is_some_and(|duel| duel.down()) || self.on && away > 0.3 {
            self.leave();
            return Ok(());
        }
        if duel.is_some_and(|duel| duel.on_guard() || !duel.bare()) {
            if !self.on {
                self.leave();
                return Ok(());
            }
            self.goal = Goal::Up;
        }
        if self.goal >= Goal::Lie && now.parish.man.put_away() {
            now.say("It goes back into the pack while you lie down");
        }
        // Not with fire in his hand, wherever he has it from.
        if self.goal >= Goal::Lie
            && let Some(torch) = now.parish.man.torch.take()
        {
            if torch.lit {
                now.say("The bed is straw, so the torch goes out");
            }
            now.parish.man.carry(torch);
        }
        let frame = &mut frames[0];
        if !self.on {
            match (self.approach).step(seat.feet.into(), seat.front.into(), now, frame) {
                Some(true) => self.on = true,
                Some(false) => self.leave(),
                None => {}
            }
            return Ok(());
        }
        self.ahead += now.dt * RATE;
        let whole = (self.ahead + 1e-3).floor();
        for _ in 0..whole as u32 {
            self.body.step(self.goal, 1. / RATE);
        }
        self.ahead = (self.ahead - whole).max(0.);
        let shown = self.shown();

        if self.goal == Goal::Sleep {
            match self.night {
                None if self.body.asleep.at >= 1. && self.sleeps != Sleeps::Night => {
                    let until = self.sleeps.until(now);
                    self.night = Some(until.since(now.parish.now));
                    self.sleeps = Sleeps::Night;
                    now.let_days_pass(until);
                }
                None if self.body.asleep.at >= 1. => {
                    let morning = now.parish.now.next(MORNING);
                    // After days on the road they go by now.
                    let night = now.parish.sleeps_off(morning.since(now.parish.now));
                    self.night = Some(night);
                    now.let_pass(night, true);
                }
                // The light finds him lying there.
                Some(night) if now.passed >= night => {
                    let paid = now.parish.has_come();
                    if paid > 0 {
                        let paid = parish::money::written(paid);
                        now.say(format!("You have paid {paid} for bed and board"));
                    }
                    self.night = None;
                    self.rested = true;
                    self.goal = Goal::Lie;
                }
                _ => {}
            }
        }
        if self.goal == Goal::Up && self.body.down.at <= 0. {
            self.leave();
            return Ok(());
        }
        let stood = walk.waist(frame);
        walk.rest(frame, seat, shown.posture());
        self.aside = walk.waist(frame) - stood;
        Ok(())
    }

    fn keeps_him(&self) -> bool {
        self.on
    }
}
