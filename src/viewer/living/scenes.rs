//! What stands round the talks of the story (`parish::scenes`): people go to
//! where a scene needs them, he does what there is to do, and what belongs to
//! it lies there. Two who have agreed to go at each other do so here as well.
use super::*;
use crate::parish::{Did, Errand, HIM, Stand};
use glam::{Mat4, Quat};

/// Seconds between two looks at who has to be where.
const LOOKS: f32 = 0.4;
/// Metres a second at which people go there, and how high they look.
const PACE: f32 = 1.3;
const FACE: f32 = 1.5;
/// Who is so far away, in metres, for so many seconds has had enough of it.
const PARTS: f32 = 14.;
const PATIENCE: f32 = 4.;
/// Seconds in which the other one comes at him at the latest.
const BEGINS: f32 = 20.;
/// Whoever is farther than this from where he has to be is there at once, if
/// nobody can see him go or come, in metres. Farther away than `TINY` nobody
/// does.
const LATE: f32 = 9.;
const TINY: f32 = 110.;
/// So many seconds after he has come to a place, or after hours have gone by at
/// once, nobody has seen yet where anybody is.
const FRESH: f32 = 2.5;
const LEAPS: f64 = 120.;
const HOLDER: &str = "scenes";

#[derive(Default)]
pub(super) struct Scenes {
    since: f32,
    /// Seconds since nobody knew where the others were, and when that was
    /// looked up last.
    fresh: f32,
    last: Option<parish::Moment>,
    /// Whom this has sent somewhere, and with what.
    sent: Vec<(String, Errand)>,
    /// Who has to be where from the next picture on.
    brings: Vec<(String, [Vec2; 2])>,
    /// What lies there now.
    lies: Vec<(&'static str, Mat4)>,
    round: Option<Round>,
}

/// How far a bout has come.
#[derive(Default)]
struct Round {
    begun: bool,
    age: f32,
    apart: f32,
}

/// He could not see anybody who stands there.
fn hides(at: Vec2, now: &Now) -> bool {
    let head = at.extend(now.floor.ground_height(at) + FACE);
    let way = head - now.lens.eye;
    let aside = way.normalize_or_zero().dot(now.lens.forward) < ASIDE && way.length() > LATE;
    now.is_dark() || way.length() > TINY || aside || !now.floor.in_sight(head, now.lens.eye)
}

impl Scenes {
    /// People go to where the scene needs them, and back to their day when it
    /// does not any more. Whoever has something to say to him goes first.
    fn sends(&mut self, now: &mut Now) {
        let calm = !now.parish.is_accused() && now.parish.fight.foes.is_empty();
        let due = if calm {
            now.parish.who_stands()
        } else {
            vec![]
        };
        let mut sent = vec![];
        for (who, [at, to], sits) in due {
            let goes = now.cast.iter().any(|it| it == who)
                && !now.parish.is_dead(who)
                && !now.parish.is_on_the_road(who);
            let own = |it: &Errand| self.sent.iter().any(|(own, has)| own == who && has == it);
            let free = now.parish.errands.get(who).is_none_or(own);
            if !goes || !free {
                continue;
            }
            let errand = Errand {
                to: at.into(),
                near: 0.,
                pace: PACE,
                post: Some(Stand {
                    faces: (to - at).into(),
                    looks: to.extend(now.floor.ground_height(to) + FACE).into(),
                    busy: false,
                    touches: false,
                    sits,
                }),
            };
            now.parish.errands.insert(who.to_owned(), errand);
            sent.push((who.to_owned(), errand));
        }
        for (who, errand) in std::mem::take(&mut self.sent) {
            let gone = !sent.iter().any(|(it, _)| *it == who);
            if gone && now.parish.errands.get(&who) == Some(&errand) {
                now.parish.errands.remove(&who);
            }
        }
        self.sent = sent;
    }

    /// Nobody waits for somebody who has the whole town to cross. As long as he
    /// is not seen, he has come in time.
    fn hurries(&mut self, now: &Now) {
        let talks = now.parish.who_is_due().flat_map(|talk| &talk.stands);
        let talks = talks.map(|(who, at)| (who.as_str(), at.map(Vec2::from)));
        let stands = now.parish.who_stands().into_iter();
        for (who, [at, to]) in stands.map(|(who, at, _)| (who, at)).chain(talks) {
            let Some(it) = now.parish.folk.get(who) else {
                continue;
            };
            let from = Vec2::from(it.at);
            let goes = now.parish.errands.contains_key(who) && !now.parish.is_on_the_road(who);
            let unseen = || [from, at].iter().all(|it| hides(*it, now));
            if goes && from.distance(at) > LATE && (self.fresh < FRESH || unseen()) {
                self.brings.push((who.to_owned(), [at, to]));
            }
        }
    }

    /// Who has to be where from the next picture on, once.
    pub fn brings(&mut self) -> Vec<(String, [Vec2; 2])> {
        std::mem::take(&mut self.brings)
    }

    fn lays(&mut self, now: &Now) {
        let lies = |it: &'static parish::Prop| {
            let [x, y, z] = it.at;
            let at = Vec3::new(x, y, now.floor.ground_height(Vec2::new(x, y)) + z);
            let [east, north] = it.leans.map(f32::to_radians);
            let turn = Quat::from_rotation_y(east) * Quat::from_rotation_x(-north);
            let turn = turn * Quat::from_rotation_z(it.turn.to_radians());
            (
                it.object.as_str(),
                Mat4::from_rotation_translation(turn, at),
            )
        };
        self.lies = now.parish.props().map(lies).collect();
        // Until somebody shuts it the barn stands open.
        if now.parish.place == parish::Place::Wharram {
            for (leaf, hinge) in parish::LEAVES {
                if !self.lies.iter().any(|(object, _)| *object == leaf) {
                    let at = hinge.extend(now.floor.ground_height(hinge));
                    self.lies.push((leaf, Mat4::from_translation(at)));
                }
            }
        }
    }

    /// The other one comes at him once they have done talking, and it is over
    /// when one of them lies there, gives up or goes away.
    fn fights(&mut self, now: &mut Now) {
        let Some(bout) = now.parish.story.bout.clone() else {
            return;
        };
        let round = self.round.get_or_insert_with(|| {
            now.parish.fight.wants = Some(bout.who.clone());
            Round::default()
        });
        round.age += now.dt;
        let mut ends = None;
        for it in &now.parish.fight.news {
            let his = it.by == HIM;
            if !his && it.by != bout.who {
                continue;
            }
            round.begun = true;
            ends = match it.did {
                Did::Felled | Did::Killed | Did::Disarmed if his => Some("won"),
                Did::Felled | Did::Killed | Did::Disarmed => Some("lost"),
                Did::GaveUp if his => Some("lost"),
                Did::GaveUp => Some("won"),
                _ => ends,
            };
        }
        let him = now.view.eye.truncate();
        let other = now.parish.folk.get(&bout.who);
        let far = other.is_none_or(|it| Vec2::from(it.at).distance(him) > PARTS);
        round.apart = if far { round.apart + now.dt } else { 0. };
        let late = !round.begun && round.age > BEGINS;
        if round.apart > PATIENCE || late {
            ends = ends.or(Some("left"));
        }
        let Some(how) = ends else {
            return;
        };
        let story = &mut now.parish.story;
        story.flags.insert(bout.id.clone(), how.into());
        (story.bout, self.round) = (None, None);
        now.parish.has_had(&bout.id);
        now.parish.fight.wants = None;
    }
}

impl System for Scenes {
    fn offers(&self, now: &Now) -> Vec<Offer> {
        if !now.at_peace() {
            return vec![];
        }
        let all = now.parish.deeds_of_the_story().enumerate();
        all.map(|(id, (it, at))| Offer {
            at: at.extend(now.floor.ground_height(at) + it.high),
            reach: it.reach,
            line: &it.line,
            id,
        })
        .collect()
    }

    fn take(&mut self, id: usize, now: &mut Now) -> Result<()> {
        let Some((it, _)) = now.parish.deeds_of_the_story().nth(id) else {
            return Ok(());
        };
        now.parish.does(it);
        if !it.says.is_empty() {
            now.say(it.says.clone());
        }
        if it.passes > 0. {
            now.let_pass(3600. * it.passes, false);
        }
        self.since = LOOKS;
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        // Not while they still speak.
        if !now.parish.speaks {
            self.fights(now);
        }
        self.since += now.dt;
        let time = now.parish.now;
        let last = self.last.replace(time);
        let leaps = last.is_none_or(|last| time.since(last).abs() > LEAPS);
        self.fresh = if leaps { 0. } else { self.fresh + now.dt };
        if self.since < LOOKS && !leaps {
            return Ok(());
        }
        self.since = 0.;
        for line in now.parish.was_not_there() {
            now.say(line);
        }
        self.sends(now);
        self.hurries(now);
        self.lays(now);
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, _: &mut Pose) {
        for (n, (name, at)) in self.lies.iter().enumerate() {
            objects.put(name, (HOLDER, n as u64), *at);
        }
    }
}
