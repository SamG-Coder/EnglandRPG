//! Work in the fields and at the barns that he does with his own hands for a
//! day's pay (`parish::calling`). He takes a place among the others, takes the
//! tool up, and works for as long as he holds the button down. The movements
//! are theirs (`crafts.rs`), and the day goes by faster meanwhile.
use super::{
    crafts::{self, Turn},
    labour::HASTE,
    rest::Approach,
    *,
};
use crate::{
    parish::{Place, Skill, Step, Task},
    people::{Walk, joint},
};
use glam::Mat4;
use std::sync::Arc;

/// So near he has to be to a place where he can work, in metres.
const REACH: f32 = 3.2;
/// Seconds until he has the tool in his hands.
const TAKES: f32 = 0.9;
/// X does this while his hands are at it. What comes after it is where he could
/// begin, with so many places for each kind of work.
const HOLD: usize = 100;
const WORK: usize = 64;
/// What such work teaches, as a share of the time.
const LEARNS: [(Skill, f32); 1] = [(Skill::Strength, 0.4)];

/// For whom it is: his master, who wants this done today, or somebody who has
/// asked him for it.
#[derive(Clone, Debug, PartialEq)]
enum Whose {
    Master(&'static str),
    Favour(String),
}

/// Something that could be done now, and where.
struct Want {
    whose: Whose,
    line: &'static str,
    craft: &'static str,
    rounds: u32,
    spots: Vec<[Vec2; 2]>,
}

/// Where he works, or goes to work.
struct At {
    whose: Whose,
    craft: &'static str,
    goal: u32,
    spot: [Vec2; 2],
    approach: Option<Approach>,
    /// How far he has the tool, up to one, and where in the movement he is.
    hands: f32,
    turn: Turn,
    /// How often he has done the whole movement here.
    rounds: u32,
    leaves: bool,
}

#[derive(Default)]
pub(super) struct Toil {
    walk: Option<Arc<Walk>>,
    at: Option<At>,
    tool: Option<(&'static str, Mat4)>,
    aside: Vec3,
    pulls: bool,
}

impl Toil {
    pub fn settle(&mut self, walk: Option<Arc<Walk>>) {
        self.walk = walk;
    }

    pub fn way(&self) -> Option<Way> {
        let at = self.at.as_ref()?;
        let [to, front] = at.spot;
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

    pub fn haste(&self) -> f64 {
        let on = |it: &At| it.hands >= 1. && self.pulls && !it.leaves;
        if self.at.as_ref().is_some_and(on) {
            HASTE
        } else {
            1.
        }
    }

    pub fn holds_on(&self) -> bool {
        self.at.as_ref().is_some_and(|at| at.approach.is_none())
    }

    /// What his master wants done next, if it is work of this kind, and what
    /// he has promised somebody.
    fn wanted(now: &Now) -> Vec<Want> {
        let parish = &*now.parish;
        let own = parish.next_task().and_then(|task| {
            let work = task.work.as_ref()?;
            Some(Want {
                whose: Whose::Master(&task.id),
                line: &task.line,
                craft: &work.craft,
                rounds: work.rounds,
                spots: work.spots.iter().map(|it| it.map(Vec2::from)).collect(),
            })
        });
        // Whoever asks for work has his yard in the parish, and in no other place
        // do its spots mean anything.
        let home = parish.place == Place::Wharram;
        let asked = parish
            .promises()
            .filter(|_| home)
            .filter_map(|(favour, it)| {
                let Step::Work(work) = favour.steps.get(it.step)? else {
                    return None;
                };
                Some(Want {
                    whose: Whose::Favour(favour.id.clone()),
                    line: &work.line,
                    craft: &work.work,
                    rounds: work.rounds,
                    spots: parish.yards_of(&it.who),
                })
            });
        own.into_iter().chain(asked).collect()
    }

    /// He has done one whole piece of it.
    fn counts(whose: &Whose, now: &mut Now) {
        match whose {
            Whose::Master(id) => {
                // Midnight can have come over it.
                if let Some(task) = now.parish.next_task().filter(|it| it.id == *id) {
                    Self::is_paid(task, now);
                }
            }
            Whose::Favour(id) => {
                now.parish.favour_goes_on(id);
                now.say("That is done");
            }
        }
    }

    fn is_paid(task: &'static Task, now: &mut Now) {
        let Some(calling) = now.parish.on_duty().ok() else {
            return;
        };
        let rank = now.parish.rank(calling);
        let wage = now.parish.did_task(&task.id);
        let next = now.parish.next_task();
        let line = match &wage {
            Some(_) if now.parish.rank(calling) > rank => calling.says("grown"),
            Some(_) => calling.says("paid"),
            None if next.is_some_and(|it| it.id == task.id) => calling.says("again"),
            None => calling.says("next"),
        };
        let master = calling.master.as_str();
        let there = now.parish.folk.get(master).is_some_and(|it| {
            Vec2::from(it.at).distance(now.view.eye.truncate()) < 40. && now.parish.awake(master)
        });
        if there {
            now.tell(master, line);
        } else if let Some(wage) = &wage {
            now.say(trade::paid(wage, "for the day"));
        } else {
            now.say(format!(
                "{} of {} done: {}",
                now.parish.done(&task.id),
                task.times,
                task.line
            ));
        }
    }
}

impl System for Toil {
    fn waits(&self, bound: Bound) -> bool {
        matches!(bound, Bound::Law | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        if self.walk.is_none() || !now.at_peace() || now.parish.asked.is_some() {
            return vec![];
        }
        if let Some(at) = &self.at {
            let offer = Offer {
                // Wherever he looks.
                at: now.view.eye + 0.02 * now.view.forward,
                reach: 1.,
                line: "Hold to work",
                id: HOLD,
            };
            let on = at.approach.is_none() && !at.leaves;
            return if on { vec![offer] } else { vec![] };
        }
        let eye = now.view.eye;
        let all = Self::wanted(now);
        let all = all.iter().enumerate().flat_map(|(n, want)| {
            let spots = want.spots.iter().enumerate();
            spots.map(move |(k, [to, _])| (n * WORK + k, *to, want.line))
        });
        let near = |(id, to, line): (usize, Vec2, &'static str)| {
            let far = to.distance(eye.truncate());
            let free = far < REACH && Approach::find(now.floor, eye, to).is_some();
            free.then(|| {
                let at = to.extend(now.floor.ground_height(to) + 0.4);
                (far, id, at, line)
            })
        };
        let best = all.filter_map(near).min_by(|a, b| a.0.total_cmp(&b.0));
        let offer = |(_, id, at, line)| Offer {
            at,
            reach: REACH,
            line,
            id: HOLD + 1 + id,
        };
        best.map(offer).into_iter().collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        if id <= HOLD || self.at.is_some() {
            return Ok(());
        }
        let (n, k) = ((id - HOLD - 1) / WORK, (id - HOLD - 1) % WORK);
        let Some(want) = Self::wanted(now).into_iter().nth(n) else {
            return Ok(());
        };
        let Some(&spot) = want.spots.get(k) else {
            return Ok(());
        };
        if now.parish.man.torch.is_some() || now.parish.man.held.is_some() {
            now.say("Both your hands have to be free");
            return Ok(());
        }
        self.at = Approach::find(now.floor, now.view.eye, spot[0]).map(|approach| At {
            whose: want.whose,
            craft: want.craft,
            goal: want.rounds,
            spot,
            approach: Some(approach),
            hands: 0.,
            turn: Turn::default(),
            rounds: 0,
            leaves: false,
        });
        Ok(())
    }

    /// Whoever wants to walk lets go first.
    fn press(&mut self, key: K, _now: &mut Now) -> Result<bool> {
        if matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD) {
            match &mut self.at {
                Some(at) if at.approach.is_none() => at.leaves = true,
                _ => self.at = None,
            }
        }
        Ok(false)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        (self.aside, self.tool) = (Vec3::ZERO, None);
        self.pulls = now.bout.as_ref().is_some_and(|bout| bout.pulls());
        let (Some(walk), Some(at)) = (self.walk.clone(), &mut self.at) else {
            return Ok(());
        };
        let bare = now.bout.as_ref().is_none_or(|bout| bout.duel.bare());
        if now.fights() || !bare {
            self.at = None;
            return Ok(());
        }
        let frame = &mut frames[0];
        if let Some(approach) = &mut at.approach {
            let [to, front] = at.spot;
            match approach.step(to, front, now, frame) {
                Some(true) => at.approach = None,
                Some(false) => self.at = None,
                None => {}
            }
            return Ok(());
        }
        let goal = if at.leaves { 0. } else { 1. };
        at.hands += (goal - at.hands).clamp(-now.dt / TAKES, now.dt / TAKES);
        if at.leaves && at.hands <= 0. {
            self.at = None;
            return Ok(());
        }
        let works = at.hands >= 1. && self.pulls && !at.leaves;
        if at.turn.goes_on(at.craft, works, now.dt) {
            at.rounds += 1;
        }
        if works {
            now.parish.trains(&LEARNS, now.passed);
        }
        let middle = |frame: &Frame| {
            let waist = Vec3::Z * (0.965 + 0.69 * walk.stature);
            frame.joint(joint::WAIST).point(waist)
        };
        let stood = middle(frame);
        self.tool = crafts::holds(at.craft, at.turn, at.hands, &walk, frame);
        self.aside = middle(frame) - stood;
        if at.rounds >= at.goal {
            let whose = at.whose.clone();
            at.rounds = 0;
            Self::counts(&whose, now);
            // What comes next may be done somewhere else.
            let next = Self::wanted(now).iter().any(|it| it.whose == whose);
            if let Some(at) = self.at.as_mut().filter(|_| !next) {
                at.leaves = true;
            }
        }
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, _: &mut Pose) {
        if let Some((name, at)) = self.tool {
            objects.put(name, ("toil", 0), at);
        }
    }

    fn keeps_him(&self) -> bool {
        self.at.is_some()
    }
}
