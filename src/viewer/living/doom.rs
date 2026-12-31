//! What the law does to him on the green, before everybody: the whip at the
//! pillory, and the axe (`parish::sentence`). He is held there. He can look
//! round, and one key is left to him. All of it goes by steps of its own, so
//! that it is the same at every rate.
//! docs/history/punishments.md says what is known of it.
use super::{law::Law, *};
use crate::{
    combat::{Trunk, Wood},
    footing::Obstacle,
    parish::{Errand, Lying, Place, Sentence, What, local},
    people::{BEFORE, BEHIND, Block, Board, Held, Locomotion, Walk, joint, work::part},
    sound::{Blow, Strike, Swish},
};
use glam::{Mat4, Quat};
use std::sync::Arc;

mod acts;
mod cords;
#[cfg(test)]
mod tests;
pub(super) use cords::bonds;
use cords::{Cords, Near};

/// Steps a second.
const RATE: f32 = 120.;
/// Where the pillory stands, under the hole for his neck, and where they put
/// the block. He looks the same way at both.
#[derive(Clone, Copy, Debug)]
struct Yard {
    pillory: Vec2,
    block: Vec2,
    looks: Vec2,
}

/// On the green he looks west over the lane, so that the sun of the morning
/// stands on his back. The ground is level there, which it is not in many places
/// of the green. C
const GREEN: Yard = Yard {
    pillory: Vec2::new(5.5, 23.75),
    block: Vec2::new(9.75, 27.75),
    looks: Vec2::NEG_X,
};
/// York's stands in the open field of Thursday Market, and he looks north west
/// over it. R, C
const MARKET: Yard = Yard {
    pillory: Vec2::new(-228.15, -335.70),
    block: Vec2::new(-222.32, -335.57),
    looks: Vec2::new(-0.743, 0.669),
};
/// The holes of the pillory above the ground, and those for the wrists from
/// the one for the neck. The bottom of the hollow in the block. From
/// tools/blender/pillory.py and block.py.
const HIGH: f32 = 1.30;
const WIDE: f32 = 0.46;
const HOLLOW: f32 = 0.26;
/// The hollow is so far from the middle of the block, towards his head, and so
/// wide and deep. Half the width of the block, and its height.
const AHEAD: f32 = 0.09;
const DIPS: [f32; 2] = [0.15, 0.02];
const BROAD: f32 = 0.23;
const TALL: f32 = 0.28;
/// The hinge of the upper board as the pillory sees it, and how far it opens
/// round Y, in radians.
const HINGE: Vec3 = Vec3::new(-0.640, 0., 1.465);
const OPENS: f32 = -1.66;
/// Half of what stops a walker there. He stands close behind it when they let
/// him out, so it is less deep than the posts are.
const COVERS: Vec2 = Vec2::new(0.78, 0.025);
/// The same of the block, before which he kneels.
const STANDS: Vec2 = Vec2::new(0.23, 0.18);
/// The middle of his back in the boards: behind his neck, and above the
/// ground.
const BACK: [f32; 2] = [0.20, 1.24];

/// How many strokes he gets. C
const STROKES: u32 = 8;
/// How far each of them goes beside the keys of `acts`, to his left and up as
/// the other one sees it, in metres. The third one is how high it crosses his
/// spine in the bind pose. They are spread over his back, and some of them
/// cross.
const ASIDE: [[f32; 3]; STROKES as usize] = [
    [-0.100, -0.200, 1.27],
    [-0.150, -0.025, 1.36],
    [-0.025, -0.100, 1.24],
    [-0.075, 0.025, 1.32],
    [-0.025, -0.175, 1.18],
    [-0.075, -0.025, 1.29],
    [-0.150, -0.200, 1.34],
    [0.000, -0.175, 1.14],
];
/// The marks of a stroke are there so many seconds after the first cord could
/// be on him. The end of a cord is the last of it.
const MARKS: f32 = 0.09;
/// He stays there until this hour.
const UNTIL: f64 = 12.;
/// Seconds until somebody speaks, and between his words and what he does.
const QUIET: f32 = 1.2;
const BREATH: f32 = 0.7;
/// Seconds for a line, and for each letter of it.
const LINE: f32 = 1.4;
const LETTER: f32 = 0.05;
/// Seconds in which they open the boards, until he moves, and until he stands.
const UNLOCKS: [f32; 2] = [0.4, 1.5];
const RISES: [f32; 2] = [1.7, 4.3];
/// Seconds after which they no longer wait for him, in which his head goes
/// down, and until the other one begins with the axe.
const PATIENCE: f32 = 8.;
const BOWS: f32 = 2.4;
const BEGINS: f32 = 2.9;
/// Seconds from the stroke until it begins to be dark, and until it is.
const SEES: f32 = 2.6;
const DIMS: f32 = 1.6;
/// How thick the axe is behind its edge, for the air that it goes through.
const BLADE: f32 = 0.02;
/// Nothing that somebody has in his hands goes that fast, in metres a second.
const LEAPS: f32 = 80.;
/// Metres from his feet to his clothes, and from one to the next.
const CLOTHES: [f32; 2] = [0.85, 0.42];
/// Metres to his clothes at which he can still reach them.
const REACH: f32 = 2.5;

/// Where the others stand who see it: metres from the middle of it, and
/// degrees from the west towards the north. Nobody stands before the lens,
/// which is in the south. C
const RING: [[f32; 2]; 7] = [
    [3.2, 8.],
    [3.6, 42.],
    [3.4, -30.],
    [3.9, 74.],
    [4.1, 24.],
    [4.4, -10.],
    [4.5, 58.],
];
/// How much nearer than that they want to be, so that nobody has to move.
const NEARER: f32 = 0.4;

/// X does this.
const LOOKS_AWAY: usize = 0;
const LAYS_DOWN: usize = 1;
const DRESSES: usize = 2;

/// What goes on there, one after the other.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Part {
    /// He hears what it is for.
    Hears,
    Whipped,
    /// He is left there until noon.
    Left,
    /// They open the boards.
    Freed,
    /// His hands are tied, and he can lay down his head himself.
    Kneels,
    /// It lies there until the axe comes down.
    Lies,
    Dead,
}

/// Something that happens at one step.
#[derive(Clone, Debug, PartialEq)]
enum Turn {
    Says(String),
    /// The stick goes back for the next stroke.
    Strikes,
    Lashes(u32),
    Leaves,
    Frees,
    Cuts,
}

struct Scene {
    sentence: Sentence,
    /// Why, in the words of the one who does it.
    why: String,
    /// Who does it, if anybody lives who can.
    hand: Option<String>,
    part: Part,
    /// Steps since that part began, and how far the picture is ahead of the
    /// last one.
    steps: u32,
    ahead: f32,
    /// How long the last words take.
    speaks: f32,
    strokes: u32,
    place: Place,
    /// How he stands there by himself.
    gait: Locomotion,
}

#[derive(Default)]
pub(super) struct Doom {
    walks: Vec<Arc<Walk>>,
    yard: Yard,
    /// Where the pillory and the block stand.
    places: [Mat4; 2],
    scene: Option<Scene>,
    /// Who has to be where at once.
    brings: Vec<(String, [Vec2; 2])>,
    /// What is in the hands of the other one.
    thing: Option<Thing>,
    cords: Cords,
    /// What they come upon, and how he was held in the last picture.
    trunk: Option<Trunk>,
    held: Option<Frame>,
    /// The pieces of cord in this picture, and the knots in them.
    pieces: [Vec<Mat4>; 2],
    /// How far the upper board is open.
    open: f32,
    aside: Vec3,
    /// Where the edge of the axe was one step ago.
    edge: Option<Vec3>,
    /// The fastest thing in the air since the last picture: how fast it goes
    /// and where. What has come down since then.
    flies: (f32, Vec3),
    blow: Option<Blow>,
}

/// Something by its name, and where it is.
type Thing = (&'static str, Mat4);

/// The clothes that they have taken off him, as they lie on the grass at his
/// left. X puts all of them on at once.
pub(super) fn bared(parish: &Parish, floor: &Footing) -> Vec<Lying> {
    let doom = parish
        .doom
        .iter()
        .filter(|it| it.sentence == Sentence::Whipped);
    let things = doom.flat_map(|it| it.bared.values()).enumerate();
    let looks = Yard::of(parish.place).looks;
    let lies = |(k, thing): (usize, &parish::Thing)| {
        let [feet, _] = before(parish.place, Sentence::Whipped);
        let at = feet + CLOTHES[0] * looks.perp() - CLOTHES[1] * k as f32 * looks;
        Lying {
            thing: thing.clone(),
            at: at.extend(floor.ground_height(at)).into(),
            turn: looks.perp().to_angle() + 0.35 * (k as f32 - 1.),
            since: parish.now,
            lent: false,
        }
    };
    things.map(lies).collect()
}

/// Where he stands while it is done, and what he has before him in the first
/// picture. The lens is behind that, so that he sees himself from his left.
pub(super) fn before(place: Place, sentence: Sentence) -> [Vec2; 2] {
    let yard = Yard::of(place);
    let at = match sentence {
        Sentence::Beheaded => yard.block - BEHIND * yard.looks,
        _ => yard.pillory - BEFORE * yard.looks,
    };
    // To his right, and a little back.
    [at, at + yard.turned(Vec2::new(0.25, 1.))]
}

impl Default for Yard {
    fn default() -> Self {
        GREEN
    }
}

impl Yard {
    fn of(place: Place) -> Self {
        match place {
            Place::York => MARKET,
            _ => GREEN,
        }
    }

    /// What lies so on the green, where he looks west, as it lies here.
    fn turned(self, it: Vec2) -> Vec2 {
        (-self.looks).rotate(it)
    }
}

/// What stands there and looks this way along its own Y.
fn placed(at: Vec2, looks: Vec2, floor: &Footing) -> Mat4 {
    let turn = Quat::from_rotation_z(looks.to_angle() - std::f32::consts::FRAC_PI_2);
    Mat4::from_rotation_translation(turn, at.extend(floor.ground_height(at)))
}

/// Where a stroke lands of which nobody sees anything, in the bind pose.
fn unseen(n: u32, trunk: &Trunk) -> Vec<Vec<Vec3>> {
    let [.., high] = ASIDE[n as usize];
    let line = |i: usize| {
        let at = |k: i32| {
            let x = 0.02 * k as f32;
            trunk.back(x, high + 0.012 * i as f32 + 0.55 * x)
        };
        (-6..=6).rev().filter_map(at).collect()
    };
    (0..cords::CORDS).map(line).collect()
}

/// Why he is there.
fn why(now: &Now) -> String {
    let last = now.parish.judged.last();
    let (sentence, what) =
        last.map_or((Sentence::Whipped, What::Took), |it| (it.sentence, it.what));
    match (sentence, what) {
        (Sentence::Beheaded, What::Killed) => {
            let mut deeds = now.parish.deeds.iter().rev();
            let killed = deeds.find(|it| it.what == What::Killed);
            let who = killed.and_then(|it| it.to.as_deref());
            let who = who.map_or("a man of this village", law::words::name);
            format!("This man has killed {who}, and he is to lose his head for it.")
        }
        (Sentence::Beheaded, _) => {
            "He was whipped once, and he has not changed, so he is to lose his head.".into()
        }
        (_, What::Wounded) => match now.parish.place {
            Place::York => "He has shed blood in this city, and he is to have eight strokes for it.".into(),
            _ => "He has shed a neighbour's blood, and he is to have eight strokes for it.".into(),
        },
        (_, What::Took) => {
            "He took what was not his, and he had been let off once before. He is to have eight strokes.".into()
        }
        _ => "He has broken the king's peace again, and he is to have eight strokes for it.".into(),
    }
}

impl Scene {
    fn begin(sentence: Sentence, now: &Now) -> Self {
        let [at, _] = before(now.parish.place, sentence);
        let looks = Yard::of(now.parish.place).looks;
        // Saved at noon, when all of it was done to him and he waited for the
        // boards to open.
        let done = sentence != Sentence::Beheaded && now.parish.now.hour() >= UNTIL;
        let feet = at.extend(now.floor.ground_height(at));
        let hand = Law::serves(now, None);
        let hand = Some(hand).filter(|who| now.cast.contains(who) && !now.parish.is_dead(who));
        Self {
            sentence,
            why: why(now),
            hand,
            part: if done { Part::Freed } else { Part::Hears },
            steps: 0,
            ahead: 0.,
            speaks: 0.,
            strokes: 0,
            place: now.parish.place,
            gait: Locomotion::idle(feet, looks.x.atan2(-looks.y)),
        }
    }

    /// Seconds since this part began, for the picture.
    fn age(&self) -> f32 {
        (self.steps as f32 + self.ahead) / RATE
    }

    fn goes_to(&mut self, part: Part) {
        (self.part, self.steps, self.speaks) = (part, 0, 0.);
    }

    /// Whether this moment of the part has just come.
    fn is(&self, seconds: f32) -> bool {
        self.steps == (seconds * RATE).round() as u32
    }

    fn says(&mut self, line: &str) -> Turn {
        let line = law::words::by_place(line, self.place);
        let who = self.hand.as_deref().unwrap_or_default();
        let line = format!("{}: {line}", law::words::speaker(who, true));
        self.speaks = LINE + LETTER * line.chars().count() as f32;
        Turn::Says(line)
    }

    /// One step of it.
    fn step(&mut self) -> Option<Turn> {
        self.steps += 1;
        let after = |it: &Self| QUIET + it.speaks + BREATH;
        match self.part {
            Part::Hears if self.is(QUIET) => {
                let why = self.why.clone();
                return Some(self.says(&why));
            }
            Part::Hears if self.speaks > 0. && self.is(after(self)) => {
                self.goes_to(match self.sentence {
                    Sentence::Beheaded => Part::Kneels,
                    _ => Part::Whipped,
                });
            }
            Part::Whipped => {
                let begins = self.strokes as f32 * acts::PERIOD;
                if self.strokes == STROKES {
                    if self.is(begins + 0.3) {
                        self.goes_to(Part::Left);
                    }
                } else if self.is(begins + 0.6) {
                    return Some(Turn::Strikes);
                } else if self.is(begins + acts::LANDS + MARKS) {
                    self.strokes += 1;
                    return Some(Turn::Lashes(self.strokes - 1));
                }
            }
            Part::Left if self.is(QUIET) => {
                return Some(self.says("He is to stand here until noon."));
            }
            Part::Left if self.speaks > 0. && self.is(after(self)) => return Some(Turn::Leaves),
            Part::Freed if self.is(UNLOCKS[0]) => {
                return Some(self.says("Go home. Next time it'll cost you your head."));
            }
            Part::Freed if self.is(RISES[1] + 0.1) => return Some(Turn::Frees),
            Part::Kneels if self.is(PATIENCE) => self.goes_to(Part::Lies),
            Part::Lies if self.is(BEGINS + acts::FALLS) => {
                self.goes_to(Part::Dead);
                return Some(Turn::Cuts);
            }
            _ => {}
        }
        None
    }

    /// How he is held in the boards.
    fn held(&self) -> Held {
        let age = self.age();
        let mut how = Held {
            shut: 1.,
            strain: 0.,
            weary: 1.,
        };
        match self.part {
            Part::Hears => how.weary = 0.,
            Part::Whipped => {
                let since = (age - acts::LANDS).rem_euclid(acts::PERIOD);
                if (acts::LANDS..STROKES as f32 * acts::PERIOD + 0.3).contains(&age) {
                    how.strain = part(0., 0.09, since) * (1. - part(0.16, 0.95, since));
                }
                let whole = STROKES as f32 * acts::PERIOD;
                how.weary = 0.7 * part(0., whole, age);
            }
            Part::Left => how.weary = 0.7,
            Part::Freed => how.shut = 1. - part(RISES[0], RISES[1], age),
            _ => {}
        }
        how
    }

    /// How far his head is down on the block.
    fn bowed(&self) -> f32 {
        match self.part {
            Part::Lies => part(0.1, BOWS, self.age()),
            Part::Dead => 1.,
            _ => 0.,
        }
    }

    /// How dark it is before his eyes at the end.
    fn dark(&self) -> f32 {
        if self.part != Part::Dead {
            return 0.;
        }
        ((self.age() - SEES) / DIMS).clamp(0., 1.)
    }

    /// Who stands where, and what they look at.
    fn places(&self, now: &Now) -> Vec<(String, Errand, [Vec2; 2])> {
        let yard = Yard::of(now.parish.place);
        let (middle, back) = match self.sentence {
            Sentence::Beheaded => (yard.block, 0.),
            _ => (yard.pillory, BACK[0]),
        };
        let mut all = vec![];
        let mut add = |who: &String, to: Vec2, at: Vec2| {
            let errand = Errand {
                to: to.into(),
                near: at.distance(to) + NEARER,
                pace: 1.25,
                post: None,
            };
            all.push((who.clone(), errand, [at, to - at]));
        };
        if let Some(hand) = &self.hand {
            // Behind him at his right, or on that side of the block.
            let side = match self.sentence {
                Sentence::Beheaded => yard.turned(Vec2::Y) * acts::CUTS,
                _ => yard.turned(Vec2::from_angle(acts::ROUND_HIM)) * acts::WHIPS,
            };
            let to = middle - back * yard.looks;
            add(hand, to, to + side);
        }
        if self.part >= Part::Freed && self.sentence != Sentence::Beheaded {
            return all;
        }
        let others = now.cast.iter().skip(1);
        let others = others.filter(|who| Some(*who) != self.hand.as_ref());
        let others = others.filter(|who| !now.parish.is_dead(who));
        // In York there are too many of them, and those come who are near.
        let far = |who: &&String| {
            let person = now.parish.folk.get(*who);
            person.map_or(f32::MAX, |it| Vec2::from(it.at).distance(middle))
        };
        let shut = |who: &&String| {
            let person = now.parish.folk.get(*who);
            person.is_some_and(|it| {
                ["cell-", "sells-"]
                    .iter()
                    .any(|to| local(&it.place).starts_with(to))
            })
        };
        let mut others: Vec<_> = others.collect();
        if now.parish.place == Place::York {
            others.retain(|who| !shut(who));
            others.sort_by(|a, b| far(a).total_cmp(&far(b)));
        }
        for (who, [far, turn]) in others.into_iter().zip(RING) {
            let turn = turn.to_radians();
            let side = yard.looks.rotate(Vec2::new(turn.cos(), -turn.sin()));
            add(who, middle, middle + far * side);
        }
        all
    }
}

impl Doom {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>, place: Place, floor: &mut Footing) {
        if !place.has_pillory() {
            return;
        }
        self.walks = walks;
        let yard = Yard::of(place);
        self.yard = yard;
        self.places = [yard.pillory, yard.block].map(|at| placed(at, yard.looks, floor));
        floor.put(Obstacle {
            centre: yard.pillory,
            along: yard.looks.perp(),
            half: COVERS,
        });
        floor.put(Obstacle {
            centre: yard.block - AHEAD * yard.looks,
            along: yard.looks.perp(),
            half: STANDS,
        });
    }

    /// Both sentences can be carried out here.
    pub fn is_ready(&self) -> bool {
        !self.walks.is_empty()
    }

    /// It stands in the other place from now on.
    #[cfg(test)]
    pub fn moves(&mut self, place: Place, floor: &mut Footing) {
        let walks = std::mem::take(&mut self.walks);
        self.settle(walks, place, floor);
    }

    /// Who has to be where from the next picture on, once.
    pub fn brings(&mut self) -> Vec<(String, [Vec2; 2])> {
        std::mem::take(&mut self.brings)
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    /// He has lost his head, and nothing goes on for him.
    pub fn is_dead(&self) -> bool {
        (self.scene.as_ref()).is_some_and(|scene| scene.part == Part::Dead)
    }

    pub fn dark(&self) -> f32 {
        self.scene.as_ref().map_or(0., Scene::dark)
    }

    /// What he hears of it who stands there, once.
    pub fn heard(&mut self, ears: scene::Camera) -> (Swish, Option<Strike>) {
        let (speed, at) = std::mem::take(&mut self.flies);
        let way = at - ears.eye;
        let right = ears.forward.cross(Vec3::Z).normalize_or_zero();
        let axe = (self.scene.as_ref()).is_some_and(|it| it.sentence == Sentence::Beheaded);
        let swish = Swish {
            speed,
            thick: if axe { BLADE } else { 2. * cords::HALF },
            near: 1. / way.length().max(1.),
            side: way.normalize_or_zero().dot(right),
        };
        // It comes down on himself.
        let (near, side) = (1., 0.);
        let strike = |blow| Strike { blow, near, side };
        (swish, self.blow.take().map(strike))
    }

    /// Everybody who has to be there comes, and has nothing else to do.
    fn gather(&mut self, now: &mut Now) {
        let Some(scene) = &self.scene else {
            return;
        };
        for (who, errand, place) in scene.places(now) {
            now.parish.errands.insert(who.clone(), errand);
            self.brings.push((who, place));
        }
    }

    /// Everybody goes back to his day.
    fn disperse(now: &mut Now) {
        now.parish.errands.clear();
    }

    /// What happens at one step.
    fn happens(&mut self, turn: Turn, now: &mut Now) {
        match turn {
            Turn::Says(line) => {
                let lasts = LINE + LETTER * line.chars().count() as f32;
                *now.cue = Some((legend::kept(line), lasts));
            }
            Turn::Strikes => self.cords.clear(),
            Turn::Lashes(n) => {
                let mut lines = self.cords.lines();
                if lines.is_empty() {
                    // He has shut his eyes, and nothing was seen of it.
                    lines = (self.trunk.as_ref()).map_or(vec![], |trunk| unseen(n, trunk));
                }
                if let Some(bout) = &mut now.bout {
                    bout.duel.lash(lines);
                }
            }
            Turn::Leaves => {
                let noon = now.parish.now.next(UNTIL);
                now.let_pass(noon.since(now.parish.now), false);
            }
            Turn::Frees => {
                now.parish.let_go();
                if now.parish.place == Place::York {
                    now.parish.hand_back();
                }
                self.scene = None;
                (self.trunk, self.held) = (None, None);
                self.cords.drop();
                Self::disperse(now);
                if let Some(bout) = &mut now.bout {
                    bout.duel.hold_him(None, None);
                }
            }
            Turn::Cuts => {
                self.blow = Some(Blow::Axe);
                if let Some(bout) = &mut now.bout {
                    bout.duel.behead();
                }
            }
        }
    }

    /// The block, for all that comes to lie on it.
    fn wood(&self) -> Wood {
        let block = self.places[1];
        Wood {
            at: block.transform_point3(Vec3::NEG_Y * AHEAD),
            ahead: self.yard.looks,
            half: BROAD,
            high: TALL,
            hollow: [AHEAD, DIPS[0], DIPS[1]],
        }
    }

    /// He is as they hold him, whatever the walk makes of him.
    fn pose(&mut self, now: &mut Now, frames: &mut [Frame]) {
        let (wood, looks) = (self.wood(), self.yard.looks);
        let (Some(scene), Some(walk)) = (&mut self.scene, self.walks.first()) else {
            return;
        };
        let wood = (scene.sentence == Sentence::Beheaded).then_some(wood);
        if scene.part == Part::Dead {
            // Nobody holds him any more, and he falls.
            if let Some(bout) = &mut now.bout {
                bout.duel.hold_him(None, wood);
            }
            return;
        }
        let [at, _] = before(now.parish.place, scene.sentence);
        let floor = &*now.floor;
        let ground = |p: Vec2| floor.ground_height(p);
        let feet = at.extend(ground(at));
        let mut frame = scene.gait.step(walk, feet, now.dt, ground).frame;
        let middle = |frame: &Frame| {
            let waist = Vec3::Z * (0.965 + 0.69 * walk.stature);
            frame.joint(joint::WAIST).point(waist)
        };
        let stood = middle(&frame);
        if scene.sentence == Sentence::Beheaded {
            let block = Block {
                at: self.places[1].w_axis.truncate(),
                ahead: looks,
                high: HOLLOW,
            };
            walk.kneel(&mut frame, block, scene.bowed());
        } else {
            let board = Board {
                at: self.places[0].w_axis.truncate(),
                ahead: looks,
                high: HIGH,
                wide: WIDE,
            };
            walk.pilloried(&mut frame, board, scene.held());
        }
        self.aside = middle(&frame) - stood;
        frame.time = frames[0].time;
        if let Some(bout) = &mut now.bout {
            bout.duel.hold_him(Some(&frame), wood);
            if scene.part == Part::Lies && scene.steps < RATE as u32 {
                bout.duel.await_axe();
            }
        }
        self.held = Some(frame.clone());
        frames[0] = frame;
    }

    /// What the other one has in his hands, `at` seconds after this part of
    /// it began, and how he stands with it.
    fn grips(&self, scene: &Scene, walk: &Walk, frame: &mut Frame, at: f32) -> Option<Thing> {
        match (scene.sentence, scene.part) {
            (Sentence::Beheaded, part) => {
                let at = match part {
                    Part::Lies => at - BEGINS,
                    Part::Dead => acts::FALLS + at,
                    _ => 0.,
                };
                let neck = self.places[1].transform_point3(Vec3::Z * HOLLOW);
                Some(("axe", acts::cuts(walk, frame, at, neck).0))
            }
            (_, Part::Freed) => None,
            (_, part) => {
                let (n, at) = match part {
                    Part::Whipped => {
                        let n = (at / acts::PERIOD).floor().min((STROKES - 1) as f32);
                        (n as usize, (at - n * acts::PERIOD).min(acts::PERIOD))
                    }
                    _ => (0, 0.),
                };
                let [side, up, _] = ASIDE[n];
                let whip = acts::whips(walk, frame, at, Vec2::new(side, up)).0;
                Some(("whip", whip))
            }
        }
    }

    /// Who it is that does it, by his place in the cast.
    fn hand(&self, now: &Now) -> Option<usize> {
        let who = self.scene.as_ref()?.hand.as_ref()?;
        (now.cast.iter()).position(|it| it == who)
    }

    /// One step of the cords, one ahead of the picture.
    fn swings(&mut self, now: &Now, frames: &[Frame]) {
        let i = self.hand(now);
        let man = i.and_then(|i| self.walks.get(i).zip(frames.get(i)));
        let (Some(scene), Some((walk, frame))) = (&self.scene, man) else {
            return;
        };
        let at = (scene.steps + 1) as f32 / RATE;
        let thing = self.grips(scene, walk, &mut frame.clone(), at);
        let whip = match thing {
            Some(("whip", whip)) => whip,
            other => {
                self.cords.drop();
                let edge = other.map(|(_, axe)| axe.transform_point3(acts::EDGE));
                if let Some((last, now)) = self.edge.zip(edge) {
                    self.passes((last.distance(now) * RATE, now));
                }
                self.edge = edge;
                return;
            }
        };
        let him = self.trunk.as_ref().zip(self.held.as_ref());
        let near = Near {
            ground: now.floor.ground_height(whip.w_axis.truncate().truncate()),
            him: him.map(|(trunk, frame)| trunk.posed(frame)),
        };
        let struck = self.cords.step(whip, &near);
        if struck > 0 {
            let more = match self.blow {
                Some(Blow::Cords(more)) => more,
                _ => 0,
            };
            self.blow = Some(Blow::Cords(struck + more));
        }
        if let Some(fastest) = self.cords.fastest() {
            self.passes(fastest);
        }
    }

    fn passes(&mut self, it: (f32, Vec3)) {
        // Whoever is put somewhere else flies faster than that.
        if it.0 > self.flies.0 && it.0 < LEAPS {
            self.flies = it;
        }
    }

    /// What the other one does.
    fn does(&mut self, now: &Now, frames: &mut [Frame]) {
        (self.thing, self.pieces) = (None, Default::default());
        let Some(scene) = &self.scene else {
            return;
        };
        if let Some(i) = self.hand(now)
            && let Some((walk, frame)) = self.walks.get(i).zip(frames.get_mut(i))
        {
            self.thing = self.grips(scene, walk, frame, scene.age());
        }
        let bound = scene.sentence == Sentence::Beheaded;
        if let Some(walk) = self.walks.first().filter(|_| bound) {
            self.pieces = bonds(walk, &frames[0]);
        } else if self.thing.is_some() {
            self.pieces = self.cords.pieces(scene.ahead.clamp(0., 1.));
        }
    }
}

impl System for Doom {
    /// Whatever is done with him there cannot wait.
    fn waits(&self, _bound: Bound) -> bool {
        false
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        let offer = |line, id| Offer {
            // Wherever he looks.
            at: now.view.eye + 0.02 * now.view.forward,
            reach: 1.,
            line,
            id,
        };
        let over = now.parish.doom.as_ref().is_some_and(|it| it.over);
        let near = now
            .view
            .eye
            .truncate()
            .distance(before(now.parish.place, Sentence::Whipped)[0])
            < REACH;
        if over && near {
            return vec![offer("Put your clothes on", DRESSES)];
        }
        let part = self
            .scene
            .as_ref()
            .map(|scene| (scene.sentence, scene.part));
        match part {
            Some((Sentence::Beheaded, Part::Kneels)) => {
                vec![offer("Lay your head on the block", LAYS_DOWN)]
            }
            Some((Sentence::Whipped, Part::Hears | Part::Whipped)) => {
                vec![offer("Shut your eyes", LOOKS_AWAY)]
            }
            _ => vec![],
        }
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        if id == DRESSES {
            now.parish.puts_on();
            return Ok(());
        }
        let Some(scene) = &mut self.scene else {
            return Ok(());
        };
        if id == LAYS_DOWN {
            scene.goes_to(Part::Lies);
            return Ok(());
        }
        // It is done to him all the same.
        let left = scene.strokes..STROKES;
        scene.strokes = STROKES;
        scene.goes_to(Part::Left);
        for n in left {
            self.happens(Turn::Lashes(n), now);
        }
        self.happens(Turn::Leaves, now);
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if !self.is_dead() {
            self.aside = Vec3::ZERO;
        }
        self.thing = None;
        let Some(doom) = now.parish.doom.as_ref().filter(|it| !it.over) else {
            // Nothing is left of the cord round his hands either.
            (self.scene, self.pieces) = (None, Default::default());
            let away = now
                .view
                .eye
                .truncate()
                .distance(before(now.parish.place, Sentence::Whipped)[0]);
            if now.parish.doom.is_some() && away > REACH {
                now.parish.takes_along();
                now.say("You have your clothes under your arm");
            }
            if now.passed > 0. && now.dt == 0. {
                self.open = 0.;
            }
            return Ok(());
        };
        if self.scene.is_none() {
            self.scene = Some(Scene::begin(doom.sentence, now));
            self.open = 0.;
            let bout = now.bout.as_ref();
            let bared = doom.sentence == Sentence::Whipped;
            self.trunk = bout.filter(|_| bared).map(|bout| bout.duel.trunk());
            self.gather(now);
        }
        let scene = self.scene.as_mut().unwrap();
        if scene.part == Part::Left && now.passed > 0. && now.dt == 0. {
            // The light finds the other one there, who opens the boards.
            scene.goes_to(Part::Freed);
            if let Some(bout) = &mut now.bout {
                bout.duel.dry(now.passed as f32);
            }
            self.gather(now);
        } else if now.passage.is_none_or(|it| it.dark() < 1.) {
            scene.ahead += now.dt * RATE;
            let whole = (scene.ahead + 1e-3).floor();
            scene.ahead = (scene.ahead - whole).max(0.);
            for _ in 0..whole as u32 {
                let turn = self.scene.as_mut().and_then(Scene::step);
                if let Some(turn) = turn {
                    self.happens(turn, now);
                }
                self.swings(now, frames);
            }
        }
        if let Some(scene) = self.scene.as_ref().filter(|it| it.part == Part::Freed) {
            self.open = part(UNLOCKS[0], UNLOCKS[1], scene.age());
        }
        self.pose(now, frames);
        self.does(now, frames);
        Ok(())
    }

    fn show(&self, _parish: &Parish, objects: &mut Objects, _pose: &mut Pose) {
        let [pillory, block] = self.places;
        let holder = ("doom", 0);
        if self.walks.is_empty() || !objects.put("pillory", holder, pillory) {
            return;
        }
        let hinge = Mat4::from_translation(HINGE)
            * Mat4::from_rotation_y(OPENS * self.open)
            * Mat4::from_translation(-HINGE);
        for board in [2, 3] {
            objects.part("pillory", holder, board, pillory * hinge);
        }
        // It stands there all the time, so that everybody knows of it. C
        let block = block * Mat4::from_translation(Vec3::NEG_Y * AHEAD);
        objects.put("block", holder, block);
        if let Some((name, at)) = self.thing {
            objects.put(name, holder, at);
        }
        for (name, all) in ["cord", "cord-knot"].into_iter().zip(&self.pieces) {
            for (k, at) in all.iter().enumerate() {
                objects.put(name, ("doom", k as u64), *at);
            }
        }
    }

    fn keeps_him(&self) -> bool {
        self.scene.is_some()
    }
}
