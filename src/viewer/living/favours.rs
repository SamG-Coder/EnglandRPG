//! What people ask him for, as he meets it (`parish::favour`). Whoever needs
//! something calls out to him when he comes by. He fills a pail where the water
//! is and sets it down in their yard. Work with a tool there goes on in
//! `toil.rs`, and what they say to each other in `folk/talk.rs`.
use super::{crafts, rest::Approach, *};
use crate::{
    parish::{Place, Step},
    people::Walk,
};
use glam::Mat4;
use std::{collections::BTreeMap, sync::Arc};

/// So near he has to come before somebody calls out to him, and so near he can
/// still see who it was, in metres.
const CALLS: f32 = 7.5;
/// Seconds until the next one calls.
const RESTS: f32 = 25.;
const FACE: f32 = 1.5;
/// So near he has to be to the water, and to the middle of the yard.
const REACH: f32 = 3.2;
const YARD: f32 = 5.;
/// Seconds in which he stoops with the pail and comes up again.
const STOOPS: f32 = 1.9;
/// It is still seen where he has set it down for so long, in metres.
const LEFT: f32 = 60.;
/// What a full pail teaches his arms, as a share of the time.
const LEARNS: [(crate::parish::Skill, f32); 1] = [(crate::parish::Skill::Strength, 0.3)];

/// He is on his way to where he fills it or sets it down, or stoops there.
struct Stoops {
    favour: String,
    spot: [Vec2; 2],
    approach: Option<Approach>,
    age: f32,
    /// It is full, and he sets it down.
    down: bool,
}

#[derive(Default)]
pub(super) struct Favours {
    walk: Option<Arc<Walk>>,
    at: Option<Stoops>,
    /// Where the pail is that he carries, and one that he has set down.
    pail: Option<Mat4>,
    left: Option<Mat4>,
    aside: Vec3,
    rests: f32,
    /// On which day each of them has called out to him.
    called: BTreeMap<&'static str, i64>,
}

impl Favours {
    pub fn settle(&mut self, walk: Option<Arc<Walk>>) {
        (self.walk, self.rests) = (walk, 4.);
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

    /// The water that he has promised somebody: whose it is, and whether the
    /// pail is full.
    fn water(now: &Now) -> Option<(String, bool)> {
        now.parish.promises().find_map(|(favour, it)| {
            let water = matches!(favour.steps.get(it.step)?, Step::Water { .. });
            water.then(|| (favour.id.clone(), it.done % 2 == 1))
        })
    }

    /// Where the water is and where it has to go. All who ask for some live in
    /// the parish, and nowhere else do these places mean anything.
    fn places(now: &Now, favour: &str) -> Option<[[Vec2; 2]; 2]> {
        let parish = &*now.parish;
        let who = &parish.favours.taken.get(favour)?.who;
        parish
            .water_for(who)
            .filter(|_| parish.place == Place::Wharram)
    }

    /// Where he stands, and what he has before him.
    fn here(now: &Now) -> [Vec2; 2] {
        let front = now.view.forward.truncate().normalize_or(Vec2::NEG_Y);
        [now.view.eye.truncate(), front]
    }

    /// Somebody who needs something sees him and calls.
    fn calls(&mut self, now: &mut Now) {
        self.rests -= now.dt;
        let busy = now.cue.is_some() || now.parish.is_accused() || now.parish.asked.is_some();
        if self.rests > 0. || busy || !now.at_peace() || now.passage.is_some() {
            return;
        }
        let (day, eye) = (now.parish.now.day_number(), now.view.eye);
        let near = |who: &str| {
            let it = now.parish.folk.get(who)?;
            let free = it.awake() && it.called.is_none() && !now.parish.hidden.contains(who);
            let at = Vec2::from(it.at);
            let face = at.extend(now.floor.ground_height(at) + FACE);
            let far = face.distance(eye);
            (free && far < CALLS && now.floor.in_sight(face, eye)).then_some(far)
        };
        // Whoever has a place in a scene of the story now asks for nothing else.
        // Nor does anybody who has something to say in it.
        let due: Vec<_> = now.parish.who_is_due().map(|it| &it.with).collect();
        let stands = now.parish.who_stands();
        let all = now.parish.asks().into_iter();
        let all = all.filter(|(_, who)| self.called.get(who) != Some(&day));
        let all = all.filter(|(_, who)| stands.iter().all(|(it, ..)| it != who));
        let all = all.filter(|(_, who)| !due.iter().any(|it| it == who));
        let all = all.filter_map(|(favour, who)| Some((near(who)?, favour, who)));
        if let Some((_, favour, who)) = all.min_by(|a, b| a.0.total_cmp(&b.0)) {
            now.tell(who, &favour.calls);
            self.called.insert(who, day);
            self.rests = RESTS;
        }
    }
}

impl System for Favours {
    fn waits(&self, bound: Bound) -> bool {
        !matches!(bound, Bound::Nothing | Bound::Load)
    }

    fn offers(&self, now: &Now) -> Vec<Offer> {
        let busy = self.at.is_some() || self.walk.is_none() || now.parish.asked.is_some();
        let water = Self::water(now).filter(|_| !busy);
        let water = water.and_then(|(id, full)| Some((full, Self::places(now, &id)?)));
        let Some((full, [from, to])) = water else {
            return vec![];
        };
        // With a full pail in his hand he is not free for anything else.
        if now.fights() || !full && !now.at_peace() {
            return vec![];
        }
        let ([goal, _], reach) = if full { (to, YARD) } else { (from, REACH) };
        let eye = now.view.eye;
        if goal.distance(eye.truncate()) > reach {
            return vec![];
        }
        // He sets it down wherever he is there.
        let at = if full { Self::here(now)[0] } else { goal };
        vec![Offer {
            at: at.extend(now.floor.ground_height(at) + 0.3),
            reach,
            line: if full {
                "Set the pail down"
            } else {
                "Fill the pail"
            },
            id: 0,
        }]
    }

    fn take(&mut self, _: usize, now: &mut Now) -> Result<()> {
        let Some((favour, down)) = Self::water(now) else {
            return Ok(());
        };
        let Some([from, _]) = Self::places(now, &favour) else {
            return Ok(());
        };
        if now.parish.man.torch.is_some() || now.parish.man.held.is_some() {
            now.say("Both your hands have to be free");
            return Ok(());
        }
        // Somebody may stand where the water is easiest to reach.
        let way = Approach::find(now.floor, now.view.eye, from[0]).filter(|_| !down);
        self.at = Some(Stoops {
            favour,
            spot: way.as_ref().map_or_else(|| Self::here(now), |_| from),
            approach: way,
            age: 0.,
            down,
        });
        Ok(())
    }

    fn press(&mut self, key: K, _: &mut Now) -> Result<bool> {
        let walks = matches!(key, K::KeyW | K::KeyA | K::KeyS | K::KeyD);
        if walks && self.at.as_ref().is_some_and(|at| at.approach.is_some()) {
            self.at = None;
        }
        Ok(false)
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        (self.aside, self.pail) = (Vec3::ZERO, None);
        if now.cue.is_none()
            && let Some(line) = now.parish.gained.take()
        {
            now.say(line);
        }
        self.calls(now);
        let eye = now.view.eye;
        if (self.left).is_some_and(|it| it.w_axis.truncate().distance(eye) > LEFT) {
            self.left = None;
        }
        let Some(walk) = self.walk.clone() else {
            return Ok(());
        };
        let mut full = Self::water(now).filter(|(_, full)| *full);
        if now.fights()
            && let Some((id, _)) = full.take()
        {
            // He lets it fall, and has to go for more.
            if let Some(it) = now.parish.favours.taken.get_mut(&id) {
                it.done -= 1;
            }
            self.at = None;
        }
        let frame = &mut frames[0];
        let mut low = 0.;
        if let Some(at) = &mut self.at {
            let [to, front] = at.spot;
            if let Some(approach) = &mut at.approach {
                match approach.step(to, front, now, frame) {
                    Some(true) => at.approach = None,
                    Some(false) => self.at = None,
                    None => {}
                }
            } else {
                let half = STOOPS / 2.;
                let before = at.age;
                at.age += now.dt;
                low = 1. - ((at.age - half) / half).abs().min(1.);
                if before < half && at.age >= half {
                    if at.down {
                        let down = crafts::stands(to + 0.45 * front, front, now.floor);
                        self.left = Some(down);
                    }
                    now.parish.moves_pail(&at.favour);
                    full = Self::water(now).filter(|(_, full)| *full);
                }
                if at.age >= STOOPS {
                    self.at = None;
                }
            }
        }
        if full.is_some() {
            now.parish.laden = Some(PAIL);
            now.parish.trains(&LEARNS, now.passed);
        } else if now.parish.laden == Some(PAIL) {
            now.parish.laden = None;
        }
        if full.is_some() || low > 0. {
            let stood = walk.waist(frame);
            let share = if full.is_some() { 1. } else { low };
            let pail = crafts::pail(&walk, frame, share, low);
            self.pail = full.is_some().then_some(pail);
            self.aside = walk.waist(frame) - stood;
        }
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, _: &mut Pose) {
        for (n, at) in [self.pail, self.left].into_iter().enumerate() {
            if let Some(at) = at {
                objects.put(PAIL, ("favours", n as u64), at);
            }
        }
    }

    fn keeps_him(&self) -> bool {
        self.at.is_some()
    }
}

const PAIL: &str = "pail-carried";
