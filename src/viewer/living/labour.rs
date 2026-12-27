//! A trade that he follows with his own hands (`parish::calling`). He goes to a
//! place of work, takes hold there, and works for as long as he holds down the
//! key. Whoever he works for is there too and has his own part in it.
use super::{rest::RATE, *};
use crate::{
    footing::Obstacle,
    parish::{self, Calling, Errand, Skill},
    people::{Walk, joint},
    sound::Blow,
};
use glam::Mat4;
use rest::Approach;
use smithy::{ANVIL, Event, GRIPS, HEARTH, HINGES, Post, SHELTER, SMITH, Sight, Smithy, TUB, Who};
use std::sync::Arc;
pub(super) use strokes::sways;

mod bench;
mod coal;
mod glow;
mod heat;
mod smithy;
pub(super) mod strokes;
#[cfg(test)]
mod tests;

/// Whose forge it is, and the place that he has there in his day.
const MASTER: &str = "nicholas";
const PLACE: &str = "smith-stand";
/// So near he has to be for anything to go on there, and for the two of them
/// to work together, in metres. So far he hears what is said.
const NEAR: f32 = 40.;
const WITH: f32 = 9.;
const HEARS: f32 = 14.;
const GREETS: f32 = 7.;
/// The smith goes to and fro so fast, in metres a second.
const PACE: f32 = 1.15;
/// He stands where he should if he is no farther from it, in metres.
const THERE: f32 = 0.1;
/// Metres at which he can take hold of something, and how high above the
/// ground he looks for it.
const REACH: f32 = 1.9;
/// While he works the day goes by so much faster.
pub(super) const HASTE: f64 = 4.;
/// What he learns at the bellows and with the long hammer, as shares of the
/// time.
const LEARNS: [(Skill, f32); 2] = [(Skill::Smithing, 1.), (Skill::Strength, 0.5)];

/// The end of the pipe is so high above the ground, and so wide, in metres.
/// The air comes out of it so fast when the boards go down as they should, in
/// metres a second.
const PIPE: f32 = 0.74;
const WIDE: f32 = 0.014;
const BLOWS: f32 = 22.;
/// So much less of a sound is left for every metre farther away.
const FADES: f32 = 0.8;

/// X does this while his hands are at it, and how he gets away from it.
const WORK: usize = 100;
pub(super) const OFF: &str = "       W   Let go";

/// How near a sound is to his ears that comes from there, and on which side.
pub(super) fn from(at: Vec3, ears: scene::Camera) -> (f32, f32) {
    let (way, right) = (at - ears.eye, ears.forward.cross(Vec3::Z));
    let side = way.normalize_or_zero().dot(right.normalize_or_zero());
    (way.length().max(1.).powf(-FADES), side)
}

/// Where he works, or goes to work.
struct At {
    post: Post,
    approach: Option<Approach>,
    /// Seconds that his hands have been on their way to it.
    hands: f32,
    leaves: bool,
}

impl At {
    /// Seconds until he has hold of it.
    fn takes(&self) -> f32 {
        match self.post {
            Post::Bellows => GRIPS[0],
            Post::Sledge => strokes::TAKES,
        }
    }

    fn has_it(&self) -> bool {
        self.approach.is_none() && self.hands >= self.takes()
    }
}

#[derive(Default)]
pub(super) struct Labour {
    walks: Vec<Arc<Walk>>,
    smithy: Smithy,
    /// Seconds that the picture is ahead of the last step.
    ahead: f32,
    at: Option<At>,
    coal: coal::Coal,
    glow: glow::Glow,
    /// The smith is at his work there.
    works: bool,
    sight: Sight,
    /// The long hammer, while he has it.
    sledge: Option<Mat4>,
    aside: Vec3,
    /// What has just come down, and where.
    struck: Option<(Blow, Vec3)>,
    /// A line that comes when the one before is over, and how long that is.
    later: Option<(String, f32)>,
    /// How far his hands are from what they hold.
    #[cfg(test)]
    missed: smithy::Missed,
}

/// What nobody walks through: the middle, and half its width and depth.
const SOLIDS: [[Vec2; 2]; 4] = [
    [HEARTH, Vec2::new(0.46, 0.42)],
    [Vec2::new(-13.80, HEARTH.y), Vec2::new(0.46, 0.46)],
    [ANVIL, Vec2::new(0.17, 0.17)],
    [TUB, Vec2::new(0.18, 0.18)],
];
const POLES: Vec2 = Vec2::new(1.55, 1.15);
/// The middle of that roof as its model has it, above the ground.
const RAISED: f32 = 1.30;

impl Labour {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>, floor: &mut Footing) {
        self.walks = walks;
        let poles = [[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]]
            .map(|side| [SHELTER + POLES * Vec2::from(side), Vec2::splat(0.055)]);
        let bench = bench::SOLIDS;
        for [centre, half] in SOLIDS.into_iter().chain(poles).chain(bench) {
            floor.put(Obstacle {
                centre,
                along: Vec2::X,
                half,
            });
        }
    }

    pub fn way(&self) -> Option<Way> {
        let Some(at) = &self.at else {
            return self.coal.way();
        };
        let [to, front] = at.post.place();
        Some(match &at.approach {
            Some(approach) => approach.way(to, front),
            None => Way {
                to,
                front: Some(front),
            },
        })
    }

    pub fn aside(&self) -> Vec3 {
        self.aside
    }

    /// How much faster the day goes by.
    pub fn haste(&self) -> f64 {
        let on = self.at.as_ref().is_some_and(At::has_it);
        if on { HASTE } else { 1. }
    }

    /// He serves the smith, and there is something left to do today.
    fn serves(now: &Now) -> Option<&'static Calling> {
        (now.parish.on_duty().ok()).filter(|it| it.master == MASTER)
    }

    /// Whether the smith is at his forge, and his alone.
    fn is_open(&self, now: &Now) -> bool {
        let parish = &*now.parish;
        let near = now.view.eye.truncate().distance(HEARTH) < NEAR;
        let sent = (parish.errands.get(MASTER)).is_some_and(|it| it.post.is_none());
        let day = (parish.folk.get(MASTER)).is_some_and(|it| it.place == PLACE);
        let there = self.works || day && parish.at_work(MASTER);
        near && there
            && !sent
            && (day || self.smithy.is_busy())
            && parish.awake(MASTER)
            && !parish.is_dead(MASTER)
    }

    /// The smith goes where his work is, for as long as nobody else needs him.
    fn sends(&mut self, open: bool, now: &mut Now) {
        if !open {
            let mine = (now.parish.errands.get(MASTER)).is_some_and(|it| it.post.is_some());
            if mine {
                now.parish.errands.remove(MASTER);
            }
            if self.works || now.passed > 0. && now.dt == 0. {
                let kept = now.parish.at_work(MASTER);
                self.smithy.settle(kept);
            }
            self.works = false;
            return;
        }
        self.works = true;
        let ([to, side], busy) = self.smithy.wants();
        let errand = Errand {
            to: to.into(),
            near: 0.,
            pace: PACE,
            post: Some(parish::Stand {
                faces: side.into(),
                looks: self.sight.spot.into(),
                busy,
                touches: false,
            }),
        };
        now.parish.errands.insert(MASTER.into(), errand);
    }

    /// He says something while his hands go on.
    fn says(&mut self, line: &str, now: &mut Now) -> f32 {
        let name = parish::PEOPLE
            .get(MASTER)
            .map_or("Somebody", |it| it.known());
        let line = format!("{name}: {line}");
        let lasts = LINE + LETTER * line.chars().count() as f32;
        if now.view.eye.truncate().distance(SMITH) < HEARS {
            *now.cue = Some((legend::kept(line), lasts));
        }
        lasts
    }

    fn happens(&mut self, event: Event, now: &mut Now) {
        match event {
            Event::Falls { long, on_iron } => {
                if on_iron {
                    self.glow.falls(self.sight.spot, self.smithy.iron(), long);
                }
                let blow = if on_iron {
                    Blow::Iron { long }
                } else {
                    Blow::Anvil
                };
                self.struck = Some((blow, self.sight.spot));
            }
            Event::Crackles => self.crackles(now),
            Event::Hisses => {
                let tub = TUB.extend(now.floor.ground_height(TUB));
                self.glow.hisses(tub);
                self.struck = Some((Blow::Quench, tub));
            }
            Event::Says(what) => {
                if let Some(calling) = Self::serves(now) {
                    self.says(calling.says(what), now);
                }
            }
            Event::Shoe(true) => self.counts("piece", now),
            Event::Shoe(false) => {}
        }
    }

    /// Something falls or is pushed into the coals.
    fn crackles(&mut self, now: &Now) {
        self.glow.crackles();
        let high = now.floor.ground_height(HEARTH) + PIPE;
        self.struck = Some((Blow::Coal, HEARTH.extend(high)));
    }

    /// The fire, for his ears.
    pub fn burns(&self) -> Option<(f32, f32, Vec3)> {
        self.glow.burns()
    }

    /// What else he hears of it: the breath of the bellows, and whatever has
    /// just come down.
    pub fn heard(&mut self, ears: scene::Camera) -> (Swish, Option<Strike>) {
        let [_, high, ..] = self.sight.ground;
        let (near, side) = from(HEARTH.extend(high + PIPE), ears);
        let breath = Swish {
            speed: BLOWS * self.smithy.fire().1.min(1.2),
            thick: WIDE,
            near,
            side,
        };
        let struck = self.struck.take().map(|(blow, at)| {
            let (near, side) = from(at, ears);
            Strike { blow, near, side }
        });
        (breath, struck)
    }

    /// He has done one of the things that the day needs.
    fn counts(&mut self, task: &str, now: &mut Now) {
        let Some(calling) = Self::serves(now) else {
            return;
        };
        let rank = now.parish.rank(calling);
        let wage = now.parish.did_task(task);
        let more = now.parish.next_task().is_some_and(|it| it.id == task);
        let line = match &wage {
            Some(_) if now.parish.rank(calling) > rank => "grown",
            Some(_) => "paid",
            None if task == "piece" => "again",
            None if more => "coal",
            None => "fired",
        };
        let done = now.parish.done(task);
        let lasts = if self.works {
            self.says(calling.says(line), now)
        } else {
            now.say(format!("Charcoal on the hearth: {done}"));
            SAID
        };
        self.later = wage.map(|wage| (trade::paid(&wage, "for the day"), lasts));
    }

    /// Once a day he is told what comes first.
    fn greets(&mut self, now: &mut Now) {
        let day = now.parish.now.day_number();
        let Some(calling) = Self::serves(now).filter(|_| now.parish.greeted != Some(day)) else {
            return;
        };
        let begun = calling.tasks.iter().any(|it| now.parish.done(&it.id) > 0);
        let near = now.view.eye.truncate().distance(SMITH) < GREETS;
        if begun || near && self.works {
            now.parish.greeted = Some(day);
            if !begun {
                self.says(calling.says("first"), now);
            }
        }
    }

    /// He goes to it, takes it, or lets go of it.
    fn goes(&mut self, now: &mut Now, frame: &Frame) {
        let Some(at) = &mut self.at else {
            return;
        };
        let bare = now.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        if now.fights() || !bare {
            self.at = None;
            return;
        }
        if let Some(approach) = &mut at.approach {
            let [to, front] = at.post.place();
            match approach.step(to, front, now, frame) {
                Some(true) => at.approach = None,
                Some(false) => self.at = None,
                None => {}
            }
        }
    }

    /// One step of time.
    fn step(&mut self, mut who: Who, pulls: bool, all: &mut Vec<Event>) {
        let dt = 1. / RATE;
        if let Some(at) = self.at.as_mut().filter(|at| at.approach.is_none()) {
            let most = at.takes();
            if !at.leaves {
                at.hands = (at.hands + dt).min(most);
            } else if !self.smithy.is_striking() {
                at.hands -= dt;
            }
            who.at = (at.hands >= most).then_some(at.post);
            who.pulls = pulls && !at.leaves;
            if at.leaves && at.hands <= 0. {
                self.at = None;
            }
        }
        self.smithy.step(who, dt, all);
    }
}

impl System for Labour {
    fn waits(&self, bound: Bound) -> bool {
        !matches!(bound, Bound::Nothing | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        let serves = Self::serves(now).is_some();
        let next = now.parish.next_task().map(|it| it.id.as_str());
        let fire = serves && next == Some("coal");
        if self.coal.is_wanted() {
            return self.coal.offers(fire, now);
        }
        if !now.at_peace() || !serves {
            return vec![];
        }
        if let Some(at) = &self.at {
            let line = match at.post {
                Post::Bellows => "Hold to blow",
                Post::Sledge => "Hold to strike",
            };
            // Wherever he looks.
            let offer = Offer {
                at: now.view.eye + 0.02 * now.view.forward,
                reach: 1.,
                line,
                id: WORK,
            };
            let asked = now.parish.asked.is_some();
            let on = at.approach.is_none() && !at.leaves && !asked;
            return if on { vec![offer] } else { vec![] };
        }
        let near = |(id, post): (usize, Post)| {
            let [to, _] = post.place();
            let at = post.thing();
            let at = at.with_z(at.z + now.floor.ground_height(to));
            let far = at.truncate().distance(now.view.eye.truncate());
            let free = far < REACH && !self.smithy.is_taken(post);
            (free && Approach::find(now.floor, now.view.eye, to).is_some()).then_some(Offer {
                at,
                reach: REACH,
                line: match post {
                    Post::Bellows => "Work the bellows",
                    Post::Sledge => "Take the long hammer",
                },
                id,
            })
        };
        let posts = Post::ALL.into_iter().enumerate().filter(|_| self.works);
        let coal = self.coal.offers(fire, now);
        posts.filter_map(near).chain(coal).collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        let Some(&post) = Post::ALL.get(id) else {
            // At the bellows he holds it down, and that is all.
            if id != WORK {
                self.coal.take(id, now);
            }
            return Ok(());
        };
        if now.parish.man.torch.is_some() {
            now.say("Both your hands have to be free");
            return Ok(());
        }
        let approach = Approach::find(now.floor, now.view.eye, post.place()[0]);
        self.at = approach.map(|approach| At {
            post,
            approach: Some(approach),
            hands: 0.,
            leaves: false,
        });
        Ok(())
    }

    /// Whoever wants to walk lets go first.
    fn press(&mut self, key: K, _now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            self.coal.leaves();
            match &mut self.at {
                Some(at) if at.approach.is_none() => at.leaves = true,
                _ => self.at = None,
            }
        }
        Ok(false)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        self.aside = Vec3::ZERO;
        if self.walks.is_empty() {
            return Ok(());
        }
        let open = self.is_open(now);
        self.sends(open, now);
        self.goes(now, &frames[0]);
        if self.haste() > 1. {
            now.parish.trains(&LEARNS, now.passed);
        }
        self.greets(now);
        if self.coal.step(now, &frames[0]) {
            self.crackles(now);
            self.counts("coal", now);
        }

        let smith = now.cast.iter().position(|who| who == MASTER);
        let ([to, side], _) = self.smithy.wants();
        let mut who = Who {
            smith: open && smith.is_some(),
            ..Who::default()
        };
        if let Some(frame) = smith.and_then(|i| frames.get(i)) {
            let ahead = frame.facing.map_or(Vec3::NEG_Y, |q| q * Vec3::NEG_Y);
            who.faces = ahead.truncate().dot(side);
            who.stands = frame.root.truncate().distance(to) < THERE;
        }
        if let Some(calling) = Self::serves(now) {
            let near = now.view.eye.truncate().distance(HEARTH) < WITH;
            let next = now.parish.next_task().is_some_and(|it| it.id == "piece");
            (who.helps, who.rank) = (near && next, now.parish.rank(calling));
            who.skill = now.parish.man.skills.grown(Skill::Smithing);
        }
        let pulls = now.bout.as_ref().is_some_and(|bout| bout.pulls());

        let dark = now.passage.is_some_and(|it| it.dark() >= 1.);
        let mut all = vec![];
        self.ahead += if dark { 0. } else { now.dt * RATE };
        let whole = (self.ahead + 1e-3).floor();
        self.ahead = (self.ahead - whole).max(0.);
        for _ in 0..whole as u32 {
            self.step(who, pulls, &mut all);
        }
        for event in all {
            self.happens(event, now);
        }
        if let Some((_, left)) = &mut self.later {
            *left -= now.dt;
        }
        if let Some((line, _)) = self.later.take_if(|(_, left)| *left <= 0.) {
            now.say(line);
        }

        let ahead = self.ahead / RATE;
        let floor = &*now.floor;
        let ground = |p: Vec2| floor.ground_height(p);
        let hands = smith.filter(|_| open && who.stands);
        let hands = hands.and_then(|i| Some((&**self.walks.get(i)?, frames.get_mut(i)?)));
        self.sight = self.smithy.show(ahead, hands, ground);
        let hearth = HEARTH.extend(ground(HEARTH));
        self.glow.go(self.smithy.fire(), hearth, now.dt);
        self.sledge = None;
        let own = self.at.as_ref().filter(|at| at.approach.is_none());
        if let Some(walk) = self.walks.first() {
            let frame = &mut frames[0];
            let middle = |frame: &Frame| {
                let waist = Vec3::Z * (0.965 + 0.69 * walk.stature);
                frame.joint(joint::WAIST).point(waist)
            };
            let stood = middle(frame);
            if let Some(at) = own {
                let (sledge, _missed) =
                    (self.smithy).helps((at.post, at.hands), ahead, ground, (walk, frame));
                self.sledge = sledge;
                #[cfg(test)]
                {
                    self.missed = _missed;
                }
            }
            self.coal.show(walk, frame, ground);
            self.aside = middle(frame) - stood;
        }
        Ok(())
    }

    fn show(&self, parish: &Parish, objects: &mut Objects, pose: &mut Pose) {
        if self.walks.is_empty() {
            return;
        }
        let Sight {
            boards,
            tongs,
            open,
            iron,
            stage,
            bar,
            hammer,
            ground: [hinges, hearth, anvil, tub, roof, bench],
            ..
        } = self.sight;
        let holder = |n: u64| ("labour", n);
        let mut stands = |name, at: Vec2, high: f32| {
            let at = Mat4::from_translation(at.extend(high));
            objects.put(name, holder(0), at);
        };
        stands("forge", HEARTH, hearth);
        stands("anvil", ANVIL, anvil);
        stands("forge-litter", ANVIL, anvil);
        stands("tub", TUB, tub);
        stands("shelter", SHELTER, roof + RAISED);
        for (n, board) in boards.into_iter().enumerate() {
            // From the fire to the handles it is westwards. His right hand has
            // the southern one.
            let side = if n == 0 {
                -strokes::BESIDE
            } else {
                strokes::BESIDE
            };
            let at = HINGES + Vec2::Y * side;
            let at = Mat4::from_translation(at.extend(hinges));
            let at = at * Mat4::from_rotation_z(std::f32::consts::PI);
            let hinge = Mat4::from_translation(Vec3::Z * strokes::HINGE);
            let turned = |by: f32| at * hinge * Mat4::from_rotation_y(-by) * hinge.inverse();
            objects.put("bellows", holder(n as u64), at);
            objects.part("bellows", holder(n as u64), 1, turned(board));
            for k in 0..strokes::FOLDS {
                let by = board * strokes::folded(k);
                objects.part("bellows", holder(n as u64), 2 + k, turned(by));
            }
        }
        objects.put("tongs", holder(0), tongs);
        for (part, side) in [(0, 1.), (1, -1.)] {
            let turn = Mat4::from_rotation_y(side * open);
            let rivet = Mat4::from_translation(Vec3::Z * strokes::RIVET);
            objects.part(
                "tongs",
                holder(0),
                part,
                tongs * rivet * turn * rivet.inverse(),
            );
        }
        for (n, at, shown) in [(0, iron, stage), (1, bar, 0)] {
            if objects.put("iron", holder(n), at) {
                for part in (0..strokes::STAGES).filter(|part| *part != shown) {
                    objects.part("iron", holder(n), part, crate::motion::AWAY);
                }
            }
        }
        // Only the one that he works on is ever hot.
        if let Some(part) = objects.number("iron", holder(0), stage) {
            pose.iron = glow::Glow::iron(iron, stage, self.smithy.iron(), part);
        }
        bench::show(objects, bench, parish.done("piece"));
        self.glow.show(pose);
        self.coal.put(objects);
        objects.put("smith-hammer", holder(0), hammer);
        objects.put(
            "sledge",
            holder(0),
            self.sledge.unwrap_or(self.sight.sledge),
        );
    }

    fn keeps_him(&self) -> bool {
        let works = self.at.as_ref().is_some_and(|at| at.approach.is_none());
        works || self.coal.keeps_him()
    }
}
