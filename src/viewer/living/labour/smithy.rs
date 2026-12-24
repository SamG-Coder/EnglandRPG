//! The open forge in the yard of the north house. Nicholas works there by
//! himself, and with the player if that one serves him: one of them blows, and
//! both strike. Nothing here knows of the village. It is told who is there and
//! says what becomes of the fire, the iron and the hands.
//! docs/history/trades.md says what is known of it.
use super::{
    bench::BENCH,
    heat::{self, COLD, Coals, READY, Round, WARNS},
    strokes::{self, BLOW, BLOWS, BREATH, FALLS, HITS, STRIKES, TAP, TAPS},
};
use crate::people::{
    Frame, Rigid, Walk,
    stroke::{Held, Key, hold, seen},
    work::{Trunk, part},
};
use glam::{Mat4, Quat, Vec2, Vec3};

/// Everything stands in one line from west to east: the bellows, the hearth,
/// the smith, the anvil, and whoever strikes with the long hammer. C
pub(super) const HINGES: Vec2 = Vec2::new(-13.40, 29.);
pub(super) const HEARTH: Vec2 = Vec2::new(-12.75, 29.);
pub(super) const ANVIL: Vec2 = Vec2::new(-11., 29.);
pub(super) const TUB: Vec2 = Vec2::new(-11.64, 29.70);
pub(super) const SHELTER: Vec2 = Vec2::new(-12.4, 29.);
/// Where the smith stands, and where the other two do.
pub(super) const SMITH: Vec2 = Vec2::new(ANVIL.x - HITS, 29.);
const BLOWER: Vec2 = Vec2::new(HINGES.x - BLOWS, 29.);
const STRIKER: Vec2 = Vec2::new(ANVIL.x + STRIKES, 29.);

/// The spot on the iron that is struck, along the tongs, and how far to
/// either side of it the smith touches next, in metres.
const SPOT: f32 = 0.55;
const TOUCHES: [f32; 5] = [0., 0.045, -0.03, 0.02, -0.05];
/// How much one blow of the small hammer does, against one of the long one.
const SMALL: f32 = 0.35;
/// So many blows of the long hammer in one heat, for a new one, a striker and
/// a forge hand. A shoe needs two heats.
const NEEDS: [f32; 3] = [10., 9., 8.];
const HEATS: f32 = 2.;
/// Whoever knows the work well needs so many fewer of them.
const EASES: f32 = 0.4;
/// He takes the iron out a little above the heat that it needs when he blows
/// himself.
const SURE: f32 = 25.;
/// The other one has helped with a shoe after so many blows, or so many
/// seconds at the bellows for each of them.
const HELPED: f32 = 6.;
const PUFFS: f32 = 3.;
/// Seconds: until he does something himself when nobody comes, from the blow
/// of the other one to his own, between his taps while he waits for the other
/// one, and between two looks at the iron.
const WAITS: f32 = 9.;
const ANSWERS: f32 = 0.3;
const SHOWS: f32 = 1.6;
const STIRS: f32 = 6.5;
const AGAIN: f32 = 16.;
/// Seconds into each movement: until the iron is back in the coals, until the
/// next bar is, and until the shoe is in the water.
const LAID: f32 = 0.6;
const FETCHED: f32 = 1.7;
const WETS: f32 = 0.75;
/// Seconds in which boards that nobody holds sink, and the fastest that they
/// follow a hand, in a second.
const SINKS: f32 = 2.2;
const FOLLOWS: f32 = 1.7;
/// Seconds in which hands take hold of the bellows, and let go of them.
pub(super) const GRIPS: [f32; 2] = [0.6, 0.45];
/// How far his tongs open, in radians on each side.
const OPEN: f32 = 0.075;
/// The cosine of how far he can be from the side that he wants, and still
/// begin.
const FACES: f32 = 0.995;

/// Where the other one works.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Post {
    Bellows,
    Sledge,
}

impl Post {
    pub const ALL: [Self; 2] = [Self::Bellows, Self::Sledge];

    /// Where he stands there, and what he has before him.
    pub fn place(self) -> [Vec2; 2] {
        match self {
            Self::Bellows => [BLOWER, Vec2::X],
            Self::Sledge => [STRIKER, Vec2::NEG_X],
        }
    }

    /// What he reaches for, above the ground.
    pub fn thing(self) -> Vec3 {
        match self {
            Self::Bellows => Vec3::new(BLOWER.x + 0.45, 29., 0.8),
            Self::Sledge => Vec3::new(ANVIL.x + 0.35, 29., 0.7),
        }
    }
}

/// What the smith does.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Does {
    /// He stands at the hearth. His tongs lie on its rim with the iron in the
    /// coals.
    Watches,
    /// He looks how far it is.
    Stirs,
    /// He goes to the bellows himself, lets go of them, and comes back.
    Blows,
    LetsGo,
    Comes,
    Lifts,
    ToAnvil,
    Lays,
    TakesHammer,
    Strikes,
    PutsHammer,
    TakesUp,
    ToHearth,
    Returns,
    /// With a shoe that is done.
    ToTub,
    Dips,
    Rises,
    Back,
    /// He takes the next bar.
    Fetches,
}

/// Something that somebody else has to know.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Event {
    /// A hammer comes down there on iron of this heat, the long one or his.
    Falls { long: bool, on_iron: bool },
    /// The iron goes into the water.
    Hisses,
    /// It is stirred about in the coals, or put into them.
    Crackles,
    /// He says this to the other one.
    Says(&'static str),
    /// A shoe is done, and whether the other one had his part in it.
    Shoe(bool),
}

/// What the smithy is told about the people there.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Who {
    /// The smith is at his work, and how far he faces where he wants to, as
    /// the cosine, and whether he stands there.
    pub smith: bool,
    pub faces: f32,
    pub stands: bool,
    /// The other one is here to make a shoe with him, and his rank.
    pub helps: bool,
    pub rank: usize,
    /// What he has learnt of the work, from nothing up to one.
    pub skill: f32,
    /// Where the hands of the other one are, once they are there, and whether
    /// he goes on.
    pub at: Option<Post>,
    pub pulls: bool,
}

/// One piece of iron.
#[derive(Clone, Copy, Debug)]
struct Piece {
    heat: f32,
    /// How far it is a shoe, up to one.
    done: f32,
}

const BAR: Piece = Piece {
    heat: heat::RAW,
    done: 0.,
};

pub(super) struct Smithy {
    coals: Coals,
    /// How full the bellows are and how fast that changes, whoever has them,
    /// and how far on he is with one breath.
    boards: [f32; 2],
    moves: [f32; 2],
    phase: f32,
    air: f32,
    piece: Piece,
    does: Does,
    age: f32,
    /// How far the smith's hands are at the bellows, up to one.
    grip: f32,
    /// He has given up waiting for the other one.
    alone: bool,
    /// His last blow with the small hammer, while it goes on, seconds since
    /// the one before, and until the next one if somebody asked for it.
    tap: Option<f32>,
    rested: f32,
    due: Option<f32>,
    touches: usize,
    /// The blow of the other one.
    blow: Option<f32>,
    /// How far this heat has to bring it.
    until: f32,
    helped: f32,
    /// Seconds since he last said something, and what.
    quiet: f32,
    said: &'static str,
    /// Seconds in which nobody has blown.
    still: f32,
}

impl Default for Smithy {
    fn default() -> Self {
        Self {
            coals: Coals::default(),
            boards: [0.; 2],
            moves: [0.; 2],
            phase: 0.,
            air: 0.,
            piece: BAR,
            does: Does::Watches,
            age: 0.,
            grip: 0.,
            alone: false,
            tap: None,
            rested: 0.,
            due: None,
            touches: 0,
            blow: None,
            until: 0.,
            helped: 0.,
            quiet: 99.,
            said: "",
            still: 0.,
        }
    }
}

impl Smithy {
    /// Hours have gone by, or nobody was near.
    pub fn settle(&mut self, kept: bool) {
        let done = self.piece.done;
        *self = Self::default();
        self.coals.settle(kept);
        self.piece.done = done;
        self.piece.heat = if kept { self.coals.heat() } else { heat::RAW };
    }

    /// Where the smith wants to stand, what he has before him there, and
    /// whether his hands are full.
    pub fn wants(&self) -> ([Vec2; 2], bool) {
        let busy = !matches!(self.does, Does::Watches | Does::Comes);
        let place = match self.does {
            Does::Blows | Does::LetsGo => [BLOWER, Vec2::X],
            _ => [SMITH, self.side()],
        };
        (place, busy)
    }

    fn side(&self) -> Vec2 {
        match self.does {
            Does::ToAnvil
            | Does::Lays
            | Does::TakesHammer
            | Does::Strikes
            | Does::PutsHammer
            | Does::TakesUp => Vec2::X,
            Does::ToTub | Does::Dips | Does::Rises => Vec2::Y,
            _ => Vec2::NEG_X,
        }
    }

    /// He cannot leave it alone now.
    pub fn is_busy(&self) -> bool {
        !matches!(
            self.does,
            Does::Watches | Does::Stirs | Does::Blows | Does::LetsGo | Does::Comes
        )
    }

    /// The smith is at the bellows himself, or on his way there.
    pub fn is_taken(&self, post: Post) -> bool {
        post == Post::Bellows && matches!(self.does, Does::Blows | Does::LetsGo)
    }

    /// The other one is in the middle of a blow.
    pub fn is_striking(&self) -> bool {
        self.blow.is_some()
    }

    /// The iron lies on the anvil, and it can be struck.
    fn open(&self) -> bool {
        self.does == Does::Strikes && self.piece.heat > COLD && !self.is_enough()
    }

    /// This heat has brought it as far as it should.
    fn is_enough(&self) -> bool {
        self.piece.done > self.until - 1e-3
    }

    fn goes(&mut self, does: Does) {
        (self.does, self.age) = (does, 0.);
    }

    /// He does not say the same thing twice, but for once in a while.
    fn says(&mut self, what: &'static str, all: &mut Vec<Event>) {
        if self.said != what || self.quiet > AGAIN {
            (self.said, self.quiet) = (what, 0.);
            all.push(Event::Says(what));
        }
    }

    /// How a board follows whoever holds it, or sinks.
    fn breathes(&mut self, blows: bool, held: bool, dt: f32) {
        if blows {
            self.phase += dt / BREATH;
        } else if held {
            // The breath that he has begun goes on to its end.
            let half = (2. * self.phase - 1e-4).ceil() / 2.;
            self.phase = (self.phase + dt / BREATH).min(half);
        }
        let mut air = 0.;
        for (i, board) in self.boards.iter_mut().enumerate() {
            let (goal, most) = if held {
                (strokes::full(self.phase + 0.5 * i as f32), FOLLOWS)
            } else {
                (0., 1. / SINKS)
            };
            let by = (goal - *board).clamp(-most * dt, most * dt);
            *board += by;
            self.moves[i] = by / dt;
            air += (-by).max(0.) / dt;
        }
        if !held && self.boards == [0.; 2] {
            self.phase = 0.;
        }
        // What nobody presses down blows only a little.
        self.air = if held { air } else { 0.4 * air };
    }

    /// One step of all of it.
    pub fn step(&mut self, who: Who, dt: f32, all: &mut Vec<Event>) {
        self.age += dt;
        self.quiet += dt;
        if !who.smith && self.does != Does::Watches {
            // He has left everything as it was.
            self.goes(Does::Watches);
        }
        let there = self.does == Does::Blows && who.stands && who.faces > FACES;
        let [takes, leaves] = GRIPS.map(|seconds| dt / seconds);
        self.grip = (self.grip + if there { takes } else { -leaves }).clamp(0., 1.);
        let his = self.grip >= 1.;
        let other = who.at == Some(Post::Bellows);
        let blows = other && who.pulls || his && self.piece.heat < READY + SURE;
        self.breathes(blows, his || other, dt);
        self.still = if blows { 0. } else { self.still + dt };
        if other && who.pulls {
            self.helped += dt / PUFFS;
        }
        self.coals.step(self.air, who.smith || other, dt);
        self.piece.heat = heat::cools(self.piece.heat, self.round(), self.coals, dt);
        if who.smith {
            self.smith(who, dt, all);
        }
        self.strikes(who, dt, all);
    }

    /// What the iron has round it.
    fn round(&self) -> Round {
        match self.does {
            Does::Watches | Does::Stirs | Does::Blows | Does::LetsGo | Does::Comes => Round::Coals,
            Does::Lifts if self.age < 0.5 => Round::Coals,
            Does::Returns if self.age > LAID => Round::Coals,
            Does::Fetches if self.age > FETCHED => Round::Coals,
            Does::Lays | Does::TakesHammer | Does::Strikes | Does::PutsHammer => Round::Anvil,
            Does::Dips if self.age > WETS => Round::Water,
            _ => Round::Air,
        }
    }

    /// The blow of the long hammer.
    fn strikes(&mut self, who: Who, dt: f32, all: &mut Vec<Event>) {
        if who.at != Some(Post::Sledge) {
            self.blow = None;
            return;
        }
        let Some(at) = &mut self.blow else {
            if who.pulls && self.open() {
                self.blow = Some(0.);
            }
            return;
        };
        let before = *at;
        *at += dt;
        if (before..*at).contains(&FALLS) {
            let on_iron = matches!(self.does, Does::Strikes | Does::PutsHammer);
            all.push(Event::Falls {
                long: true,
                on_iron,
            });
            if on_iron && self.piece.heat > COLD {
                let needs = NEEDS[who.rank.min(NEEDS.len() - 1)] * (1. - EASES * who.skill);
                self.piece.done += 1. / (needs * HEATS);
                self.helped += 1.;
            }
            self.due = Some(ANSWERS);
        } else if *at >= BLOW {
            // The next one follows without a rest.
            let goes_on = who.pulls && self.open();
            self.blow = goes_on.then_some(before + dt - BLOW);
        }
    }

    /// The small hammer.
    fn taps(&mut self, who: Who, dt: f32, all: &mut Vec<Event>) {
        self.rested += dt;
        if let Some(due) = &mut self.due {
            *due -= dt;
        }
        let striker = who.at == Some(Post::Sledge);
        if let Some(at) = &mut self.tap {
            let before = *at;
            *at += dt;
            if (before..*at).contains(&TAPS) {
                all.push(Event::Falls {
                    long: false,
                    on_iron: true,
                });
                self.touches += 1;
                if !striker {
                    let needs = NEEDS[0];
                    self.piece.done += SMALL / (needs * HEATS);
                }
            } else if *at >= TAP {
                self.tap = None;
            }
            return;
        }
        // With a striker he answers each blow, and shows the place until the
        // first one comes.
        let now = match self.due {
            Some(due) => due <= 0.,
            None if striker => self.blow.is_none() && self.rested > SHOWS,
            None => true,
        };
        if now && !self.is_enough() && self.piece.heat > COLD {
            (self.tap, self.rested, self.due) = (Some(0.), 0., None);
        }
    }

    /// What the smith does next.
    fn smith(&mut self, who: Who, dt: f32, all: &mut Vec<Event>) {
        let (age, turned) = (self.age, who.stands && who.faces > FACES);
        let holds = who.at == Some(Post::Sledge);
        let hot = self.piece.heat;
        match self.does {
            Does::Watches => {
                if !who.stands {
                    self.age = 0.;
                    return;
                }
                self.watches(who, all);
            }
            Does::Stirs if age > strokes::STIRS => self.goes(Does::Watches),
            Does::Blows => {
                // Somebody has come who can do it.
                let free = who.helps && !holds && !self.alone;
                if hot > READY + SURE || free {
                    self.goes(Does::LetsGo);
                }
            }
            Does::LetsGo if self.grip <= 0. => self.goes(Does::Comes),
            Does::Comes if turned && age > 0.5 => {
                self.goes(if hot > READY && (holds || !who.helps) {
                    Does::Lifts
                } else {
                    Does::Watches
                });
            }
            Does::Lifts if age > 1.1 => self.goes(Does::ToAnvil),
            Does::ToAnvil if turned && age > 0.4 => self.goes(Does::Lays),
            Does::Lays if age > 0.6 => self.goes(Does::TakesHammer),
            Does::TakesHammer if age > strokes::GRASPS => {
                self.goes(Does::Strikes);
                (self.tap, self.due, self.rested) = (None, Some(0.15), 0.);
                self.until = ((self.piece.done * HEATS + 0.02).floor() + 1.) / HEATS;
                if holds {
                    self.says("strike", all);
                }
            }
            Does::Strikes => {
                self.taps(who, dt, all);
                let over = self.is_enough() || self.piece.heat <= COLD;
                let still = self.tap.is_none() && self.blow.is_none_or(|at| at > FALLS + 0.3);
                if over && still {
                    self.goes(Does::PutsHammer);
                    if !self.is_enough() && holds {
                        self.says("cold", all);
                    }
                }
            }
            Does::PutsHammer if age > strokes::GRASPS => self.goes(Does::TakesUp),
            Does::TakesUp if age > 0.6 => {
                self.goes(if self.piece.done >= 0.999 {
                    Does::ToTub
                } else {
                    Does::ToHearth
                });
            }
            Does::ToHearth if turned && age > 0.4 => self.goes(Does::Returns),
            Does::Returns => {
                if (age - dt..age).contains(&LAID) {
                    all.push(Event::Crackles);
                    if who.helps {
                        self.says("back", all);
                    }
                }
                if age > 1.1 {
                    self.goes(Does::Watches);
                }
            }
            Does::ToTub if turned && age > 0.4 => self.goes(Does::Dips),
            Does::Dips => {
                if (age - dt..age).contains(&WETS) {
                    all.push(Event::Hisses);
                }
                if age > 2.9 {
                    self.goes(Does::Rises);
                    self.piece = BAR;
                    let helped = std::mem::take(&mut self.helped) >= HELPED;
                    all.push(Event::Shoe(helped));
                    self.said = "";
                }
            }
            Does::Rises if age > 0.9 => self.goes(Does::Back),
            Does::Back if turned && age > 0.4 => self.goes(Does::Fetches),
            Does::Fetches => {
                if (age - dt..age).contains(&FETCHED) {
                    all.push(Event::Crackles);
                }
                if age > 2.3 {
                    self.goes(Does::Watches);
                }
            }
            _ => {}
        }
    }

    /// He stands at the hearth and minds the iron.
    fn watches(&mut self, who: Who, all: &mut Vec<Event>) {
        let hot = self.piece.heat;
        let [blows, holds] = Post::ALL.map(|post| who.at == Some(post));
        self.alone &= who.helps && !blows && !holds;
        if !who.helps {
            if hot > READY {
                self.goes(Does::Lifts);
            } else if self.age > 2.5 && !blows {
                self.goes(Does::Blows);
            }
            return;
        }
        if hot > READY && holds || hot > WARNS {
            if hot > WARNS {
                self.says("enough", all);
            }
            self.goes(Does::Lifts);
        } else if hot > READY {
            self.says("hammer", all);
            // Nobody comes, and the iron does not wait.
            if self.still > WAITS {
                self.goes(Does::Lifts);
            }
        } else if holds && self.age > 1.5 {
            self.goes(Does::Blows);
        } else if !blows && self.still > 2. * WAITS && self.age > WAITS {
            self.alone = true;
            self.goes(Does::Blows);
        } else {
            let told = matches!(self.said, "blow" | "back") && self.quiet < AGAIN;
            if !blows && self.age > 0.8 && !told {
                self.says("blow", all);
            }
            if self.age > STIRS {
                self.goes(Does::Stirs);
                all.push(Event::Crackles);
            }
        }
    }
}

/// How the smith has his tongs.
struct Grasp {
    key: Key,
    /// They go with his body, up to one, or stay where they are.
    loose: f32,
    share: f32,
    open: f32,
}

/// Everything that is seen of it in one picture.
#[derive(Clone, Debug, Default)]
pub(super) struct Sight {
    /// How far each upper board is open, in radians.
    pub boards: [f32; 2],
    /// The tongs, and how far they are open.
    pub tongs: Mat4,
    pub open: f32,
    /// The iron and its stage on the way to a shoe, and the bar that lies
    /// ready.
    pub iron: Mat4,
    pub stage: usize,
    pub bar: Mat4,
    pub hammer: Mat4,
    pub sledge: Mat4,
    /// What his eyes are on.
    pub spot: Vec3,
    /// How high the ground is under the bellows, the hearth, the anvil, the
    /// tub, the middle of the roof and the bench.
    pub ground: [f32; 6],
    /// How far his hands are from what they hold.
    #[cfg(test)]
    pub missed: Missed,
}

/// How far each hand is from what it holds, once it is there.
pub(super) type Missed = [Option<f32>; 2];

/// Somebody at his post who looks to this side, on ground as high as it is
/// under what he works at.
fn stand(at: Vec2, side: Vec2, high: f32) -> Rigid {
    Rigid {
        rotation: Quat::from_rotation_z(side.x.atan2(-side.y)),
        offset: at.extend(high),
    }
}

/// A hand that is still on its way misses nothing.
fn there(hands: [Option<Held>; 2], missed: [f32; 2]) -> Missed {
    std::array::from_fn(|i| hands[i].and_then(|it| (it.share >= 1.).then_some(missed[i])))
}

/// How far the tongs go to and fro in the coals.
fn stirred(age: f32) -> Vec3 {
    let t = ((age - 0.5) / 1.4).clamp(0., 1.);
    let swing = (std::f32::consts::TAU * t).sin() * part(0., 0.15, t) * part(1., 0.85, t);
    Vec3::new(0.02, 0.05, 0.) * swing
}

impl Smithy {
    fn grasp(&self, ahead: f32) -> Grasp {
        let t = self.age + ahead;
        let still = |key: Key| Grasp {
            key,
            loose: 0.,
            share: 1.,
            open: 0.,
        };
        let before = strokes::tongs(1.3);
        let carried = Grasp {
            loose: 1.,
            ..still(before)
        };
        match self.does {
            Does::Watches | Does::Blows | Does::LetsGo | Does::Comes => Grasp {
                share: 0.,
                ..still(strokes::tongs(0.))
            },
            Does::Stirs => Grasp {
                share: part(0., 0.5, t) - part(1.9, strokes::STIRS, t),
                ..still(strokes::tongs(0.).moved(stirred(t)))
            },
            Does::Lifts => Grasp {
                share: part(0., 0.5, t),
                loose: part(0.8, 1.1, t),
                ..still(strokes::tongs(t.clamp(0.5, 1.1)))
            },
            Does::ToAnvil | Does::ToHearth | Does::ToTub => carried,
            Does::Back => Grasp {
                open: OPEN,
                ..carried
            },
            Does::Lays => Grasp {
                loose: 1. - part(0., 0.5, t),
                ..still(strokes::tongs(1.5 + t.min(0.6)))
            },
            Does::TakesHammer | Does::Strikes | Does::PutsHammer => still(strokes::tongs(2.3)),
            Does::TakesUp => Grasp {
                loose: part(0.1, 0.6, t),
                ..still(strokes::tongs(2.1 - t.min(0.6)))
            },
            Does::Returns => Grasp {
                loose: 1. - part(0., 0.5, t),
                share: 1. - part(LAID, 1.1, t),
                ..still(strokes::tongs(1.1 - t.min(LAID)))
            },
            Does::Dips => {
                let down = strokes::tongs(3.3 + 0.5 * part(0.45, 0.95, t));
                Grasp {
                    loose: 1. - part(0., 0.4, t),
                    open: OPEN * part(2.3, 2.6, t),
                    ..still(before.towards(&down, part(0., 0.5, t)))
                }
            }
            Does::Rises => {
                let up = strokes::tongs(3.8 - 0.5 * part(0., 0.45, t));
                Grasp {
                    loose: part(0.4, 0.9, t),
                    open: OPEN,
                    ..still(up.towards(&before, part(0.35, 0.9, t)))
                }
            }
            Does::Fetches => {
                let beside = part(0., 0.6, t) - part(1., 1.6, t);
                let high = 0.07 * (part(0.85, 1.1, t) - part(1.4, FETCHED, t));
                let down = strokes::tongs(1.1 - 0.6 * part(0., 0.6, t));
                let down = down.towards(&strokes::ASIDE, beside);
                Grasp {
                    loose: 1. - part(0., 0.5, t),
                    share: 1. - part(FETCHED + 0.1, 2.3, t),
                    open: OPEN * (1. - part(0.62, 0.82, t)),
                    ..still(down.moved(Vec3::Z * high))
                }
            }
        }
    }

    /// Whether the iron is in the tongs, or lies ready beside the fire.
    fn has_iron(&self, t: f32) -> bool {
        match self.does {
            Does::Dips => t < 2.45,
            Does::Rises | Does::Back => false,
            Does::Fetches => t > 0.72,
            _ => true,
        }
    }

    /// Everything in its place, `ahead` seconds after the last step, with the
    /// smith's hands on whatever he has. `ground` is how high the ground is.
    pub fn show(
        &self,
        ahead: f32,
        smith: Option<(&Walk, &mut Frame)>,
        ground: impl Fn(Vec2) -> f32,
    ) -> Sight {
        let t = self.age + ahead;
        // How he sees things from his place, whatever he does there.
        let stand = |at: Vec2, side: Vec2, on: Vec2| stand(at, side, ground(on));
        let hearth = stand(SMITH, Vec2::NEG_X, HEARTH);
        let anvil = stand(SMITH, Vec2::X, ANVIL);
        let here = match self.side() {
            side if side == Vec2::X => anvil,
            side if side == Vec2::Y => stand(SMITH, Vec2::Y, TUB),
            _ => hearth,
        };
        let grasp = self.grasp(ahead);
        let own = grasp.key.held().thing;
        let mut tongs = here.then(own);
        // What the ends of a shoe stand on in winter looks up on the anvil.
        let over = Rigid {
            rotation: Quat::from_rotation_z(std::f32::consts::PI),
            offset: Vec3::Z * strokes::JAWS,
        };
        let held = |thing: Rigid| thing.then(over);
        let ready = held(hearth.then(strokes::ASIDE.held().thing));

        let hammer = match self.does {
            Does::TakesHammer => strokes::grasps(t),
            Does::PutsHammer => strokes::grasps(strokes::GRASPS - t),
            _ => strokes::grasps(0.),
        };
        let (mut hammer, mut trunk) = (hammer, grasp.key.trunk);
        let right = match self.does {
            Does::TakesHammer => part(0., strokes::REACHES, t),
            Does::PutsHammer => 1. - part(strokes::GRASPS - strokes::REACHES, strokes::GRASPS, t),
            Does::Strikes => 1.,
            _ => 0.,
        };
        let spot = self.spot(&ground);
        if self.does == Does::Strikes {
            let at = self.tap.map_or(0., |at| at + ahead);
            hammer = strokes::taps(at, anvil.undo().point(spot));
        }
        // He bends for both of them.
        let mean = |i: usize| hammer.trunk[i] * right + trunk[i] * (1. - right);
        trunk = [mean(0), mean(1)];

        let mut _missed = [None; 2];
        if let Some((walk, frame)) = smith {
            if grasp.loose > 0. {
                let carried = Rigid {
                    rotation: frame.facing.unwrap_or(Quat::IDENTITY),
                    offset: frame.root,
                };
                tongs = tongs.between(carried.then(own), grasp.loose);
            }
            if self.grip > 0. {
                let grip = part(0., 1., self.grip);
                let there = stand(BLOWER, Vec2::X, HINGES);
                let missed = strokes::blows(walk, frame, there, self.boards(ahead), grip);
                _missed = missed.map(|it| (grip >= 1.).then_some(it));
            }
            let hand = |key: &Key, thing: Rigid, share: f32| {
                (share > 0.).then(|| Held {
                    thing: seen(frame, thing),
                    share,
                    ..key.held()
                })
            };
            if self.grip <= 0. {
                let hands = [
                    hand(&hammer, anvil.then(hammer.held().thing), right),
                    hand(&grasp.key, tongs, grasp.share),
                ];
                let trunk = Trunk {
                    turn: trunk[0],
                    deep: trunk[1].max(0.),
                    most: 0.9,
                    shift: Vec2::ZERO,
                };
                let missed = hold(walk, frame, trunk, hands);
                _missed = there(hands, missed);
            }
        }
        let iron = if self.has_iron(t) {
            held(tongs)
        } else {
            Rigid::moved(Vec3::Z * strokes::THICK).then(ready)
        };
        let striker = stand(STRIKER, Vec2::NEG_X, STRIKER);
        Sight {
            boards: self.boards(ahead).map(strokes::turned),
            tongs: tongs.matrix(),
            open: grasp.open,
            iron: iron.matrix(),
            stage: (self.piece.done * 8.).round().clamp(0., 8.) as usize,
            bar: ready.matrix(),
            hammer: anvil.then(hammer.held().thing).matrix(),
            sledge: striker.then(strokes::leans()).matrix(),
            spot: match self.side() {
                side if side == Vec2::X => spot,
                side if side == Vec2::Y => TUB.extend(ground(TUB) + 0.4),
                _ => HEARTH.extend(ground(HEARTH) + 0.74),
            },
            ground: [HINGES, HEARTH, ANVIL, TUB, SHELTER, BENCH].map(&ground),
            #[cfg(test)]
            missed: _missed,
        }
    }

    /// How full the bellows are, `ahead` seconds after the last step.
    pub fn boards(&self, ahead: f32) -> [f32; 2] {
        std::array::from_fn(|i| (self.boards[i] + ahead * self.moves[i]).clamp(0., 1.))
    }

    /// Puts the other one's hands to his work, which have been on their way
    /// there for so long. Returns where the long hammer is, if he has it, and
    /// how far his hands miss what they hold.
    pub fn helps(
        &self,
        (post, hands): (Post, f32),
        ahead: f32,
        ground: impl Fn(Vec2) -> f32,
        (walk, frame): (&Walk, &mut Frame),
    ) -> (Option<Mat4>, Missed) {
        match post {
            Post::Bellows => {
                let there = stand(BLOWER, Vec2::X, ground(HINGES));
                let share = part(0., 1., hands / GRIPS[0]);
                let missed = strokes::blows(walk, frame, there, self.boards(ahead), share);
                (None, missed.map(|it| (share >= 1.).then_some(it)))
            }
            Post::Sledge => {
                let sway = strokes::sways(walk, frame);
                let pose = match self.blow {
                    Some(at) => {
                        let own = seen(frame, Rigid::moved(self.spot(&ground))).offset;
                        strokes::strikes(at + ahead, own, sway)
                    }
                    None => strokes::takes(hands, sway),
                };
                let (things, missed) = pose.take(walk, frame);
                ((hands > 0.).then_some(things[0]), there(pose.hands, missed))
            }
        }
    }

    /// Where the iron on the anvil is struck next, on its upper side.
    fn spot(&self, ground: impl Fn(Vec2) -> f32) -> Vec3 {
        let on = stand(SMITH, Vec2::X, ground(ANVIL)).then(strokes::tongs(2.3).held().thing);
        let touch = TOUCHES[self.touches % TOUCHES.len()];
        on.point(Vec3::Z * (SPOT + touch)) + Vec3::Z * strokes::THICK
    }

    pub fn fire(&self) -> (Coals, f32) {
        (self.coals, self.air)
    }

    /// How hot the end of the iron is, in degrees.
    pub fn iron(&self) -> f32 {
        self.piece.heat
    }
}

#[cfg(test)]
impl Smithy {
    pub fn doing(&self) -> String {
        format!("{:?}", self.does)
    }

    pub fn blow(&self) -> Option<f32> {
        self.blow
    }
}
