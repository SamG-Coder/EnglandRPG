//! What stands round the talks of the story (`parish::scenes`): people go to
//! where a scene needs them, he does what there is to do, and what belongs to
//! it lies there. Two who have agreed to go at each other do so here as well.
use super::*;
use crate::footing::{Obstacle, Shut};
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
    /// The doors of the barn that somebody has shut.
    shut: Vec<Shut>,
    /// Where he is when it gets light again.
    comes: Option<[Vec2; 2]>,
    round: Option<Round>,
    /// Somebody is dead without whom there is no story: why, and seconds since
    /// then.
    lost: Option<(&'static str, f32)>,
    /// How many were dead in which place when that was looked up last.
    dead: Option<(parish::Place, usize)>,
}

/// Seconds in which he sees what he has done, and in which it gets dark then.
const SEES: f32 = 2.5;
const DARKENS: f32 = 2.;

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

/// Two leaves that meet between their hinges keep everybody out.
fn across(one: Vec3, other: Vec3) -> Shut {
    let way = (other - one).truncate();
    let low = one.z.min(other.z);
    Shut {
        solid: Obstacle {
            centre: one.truncate() + 0.5 * way,
            along: way.normalize_or(Vec2::X),
            half: Vec2::new(0.5 * way.length(), 0.06),
        },
        heights: [low - 0.3, low + 3.4],
    }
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
        self.shut.clear();
        if now.parish.place != parish::Place::Wharram {
            return;
        }
        // Until somebody shuts it the barn stands open.
        for pair in parish::LEAVES.chunks_exact(2) {
            let shut = |(leaf, _): &(&str, Vec2)| {
                let it = self.lies.iter().find(|(object, _)| object == leaf);
                it.map(|(_, at)| at.w_axis.truncate())
            };
            if let [Some(one), Some(other)] = [shut(&pair[0]), shut(&pair[1])] {
                self.shut.push(across(one, other));
                continue;
            }
            for (leaf, hinge) in pair {
                let at = hinge.extend(now.floor.ground_height(*hinge));
                self.lies.push((*leaf, Mat4::from_translation(at)));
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

/// Whoever is missing in the story.
impl Scenes {
    /// Why there is no way on from here.
    pub fn lost(&self) -> Option<&'static str> {
        self.lost.map(|(why, _)| why)
    }

    pub fn dark(&self) -> f32 {
        let since = self.lost.map_or(0., |(_, since)| since);
        ((since - SEES) / DARKENS).clamp(0., 1.)
    }

    /// It is another morning, and nobody is missing.
    pub fn forget(&mut self) {
        (self.lost, self.dead, self.round) = (None, None, None);
    }

    /// Somebody has died. He reads what becomes of the story without that one.
    fn mourns(&mut self, now: &mut Now) {
        if let Some((_, since)) = &mut self.lost {
            *since += now.dt;
            return;
        }
        let killed = |it: &&parish::Deed| it.what == parish::What::Killed;
        let count = now.parish.deeds.iter().filter(killed).count();
        // Another place has its own.
        let (here, old) = (now.parish.place, self.dead);
        self.dead = Some((here, count));
        if old.is_none_or(|(place, old)| place != here || count <= old) {
            return;
        }
        self.lost = now.parish.is_lost().map(|why| (why, 0.));
        let who = now.parish.deeds.iter().rfind(killed);
        let who = who.and_then(|it| it.to.clone());
        let line = who.and_then(|who| now.parish.goes_without(&who));
        if let Some(line) = line.filter(|_| self.lost.is_none()) {
            now.reads(&line);
        }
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
        let time = now.parish.now;
        let sleeps = it.wakes.map(|hour| time.next(hour).since(time));
        let passes = sleeps.unwrap_or(3600. * it.passes);
        if passes <= 0. {
            if !it.says.is_empty() {
                now.reads(&it.says);
            }
        } else {
            now.let_pass_with(&it.says, passes, sleeps.is_some());
            self.comes = it.to.map(|to| to.map(Vec2::from));
        }
        self.since = LOOKS;
        Ok(())
    }

    fn advance(&mut self, now: &mut Now, _frames: &mut Vec<Frame>) -> Result<()> {
        // Not while they still speak.
        if !now.parish.speaks {
            self.fights(now);
        }
        self.mourns(now);
        if now.parish.place == parish::Place::Wharram {
            now.floor.doors.clone_from(&self.shut);
        }
        if now.is_dark()
            && let Some(to) = self.comes.take()
        {
            *now.moved = Some(to);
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_shut_leaves_fill_their_door_and_nothing_else() {
        let [one, other] = [[-51.67, 125.13, 10.], [-51.32, 121.95, 10.1]].map(Vec3::from);
        let it = across(one, other);
        for share in [0.02, 0.3, 0.5, 0.98] {
            let at = one.lerp(other, share).truncate();
            assert!(it.solid.distance(at) == 0.);
            assert!(it.solid.distance(at + Vec2::X) > 0.9);
        }
        assert!(it.heights[0] < 10. && it.heights[1] > 12.);
    }
}
