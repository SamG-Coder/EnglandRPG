//! Who stands against him. The duel has one place for that, and whoever he
//! faces with a drawn sword or with his fists up gets it, or whoever has a
//! reason to come at him (`parish::Fight::wants`). Everybody who goes at him
//! because he has killed somebody (`parish::Fight::foes`) stands round him as
//! soon as he is near. All others go on with what they do, with their own
//! wounds and their own swords. What the fight has done stands in the state for
//! those who have to know it. How they fight, how several of them share him and
//! how somebody gives up is in `combat`.
use super::*;
use crate::{
    combat::{MOST, Make, Trained, Whereabouts},
    parish::{Did, HIM, News, PEOPLE, Skill, With},
    sound::{Blow, Strike, Swish},
    viewer::neighbours,
};
use glam::{Mat4, Vec2};

/// He faces somebody who is not farther away than so many metres and not more
/// than so many radians beside the middle of his view.
const NEAR: f32 = 8.;
/// With bare hands he means only a man whom he could reach with a step.
const FISTS: f32 = 2.6;
const BESIDE: f32 = 0.9;
/// A radian to the side counts as much as so many metres.
const TURN: f32 = 4.;
/// Whoever has the place keeps it until somebody else is so much nearer.
const KEEPS: f32 = 0.7;
/// A sound gets softer with this power of the distance.
const FADES: f32 = 0.8;
/// What the air has to go round at the point of a sword, in metres.
const BLADE: f32 = 0.008;
/// The same for one of wood, and what that is called among the small things.
const STICK: f32 = 0.015;
const WOOD: &str = "practice-blade";
const HOLDER: &str = "fight";
/// Whoever is to fight him begins when he is so near, in metres.
const BEGINS: f32 = 4.;
/// Whoever goes at him with others stands round him from so near on, and no
/// longer when he has fallen so far behind.
const ROUND: [f32; 2] = [4.5, 7.];
/// While one man fights him he can strike at somebody else who is this near.
const BESIDES: f32 = 3.;
/// A blow that lands teaches him as much as so many hours of practice.
const BLOW: f32 = 0.25;
/// One that he wards off is worth as much.
const WARD: f32 = 0.25;

#[derive(Default)]
pub(super) struct Fight {
    /// He showed his empty hands in the last picture.
    gave_up: bool,
    /// Something else that he does keeps him where he is.
    pub kept: bool,
    /// What has just met somebody or something, and where.
    met: Option<(Blow, Vec3)>,
    /// The point of a sword, how fast it goes and how thick it is.
    flies: Option<(Vec3, f32, f32)>,
    /// Where the blades of wood are, each with a number of its own.
    wood: Vec<(u64, Mat4)>,
    /// How many blows he had warded off by then, with his sword and with his
    /// forearms.
    warded: [u32; 2],
}

impl Fight {
    /// He goes on in the place of this one.
    pub fn takes_over(&mut self, from: &Self) {
        (self.gave_up, self.warded) = (from.gave_up, from.warded);
    }
}

/// Whom he faces out of those who could fight, not farther away than `near`.
/// The `second` stands against him already.
fn faces(
    view: &scene::Camera,
    all: impl Iterator<Item = (usize, Vec3)>,
    second: usize,
    near: f32,
) -> Option<usize> {
    let ahead = view.forward.truncate().normalize_or(Vec2::Y);
    let cost = |(i, at): (usize, Vec3)| {
        let way = (at - view.eye).truncate();
        let (far, off) = (way.length(), ahead.angle_to(way).abs());
        let share = if i == second { KEEPS } else { 1. };
        (far < near && off < BESIDE).then_some((share * (far + TURN * off), i))
    };
    all.filter_map(cost)
        .min_by(|a, b| a.0.total_cmp(&b.0))
        .map(|(_, i)| i)
}

impl System for Fight {
    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        now.parish.fight.news.clear();
        let Some(bout) = &mut now.bout else {
            return Ok(());
        };
        let [strength, sword, fists] = [Skill::Strength, Skill::Sword, Skill::Fists]
            .map(|skill| now.parish.man.skills.grown(skill));
        // He must put more into a cut with a dull edge. His fists lose nothing.
        let man = &now.parish.man;
        let dull = man
            .sword
            .as_ref()
            .filter(|_| man.drawn && !bout.duel.boxes());
        let edge = dull.map_or(1., |it| 1. - 0.12 * it.worn);
        bout.duel.feel(now.parish.vigour() * edge);
        bout.duel.knows(Trained {
            strength,
            sword,
            fists,
        });
        let (parish, man) = (&now.parish, &now.parish.man);
        // Whatever somebody asks him, he can answer with his fists.
        let bound = self.kept || Bound::of(now) != Bound::Nothing;
        let full = man.held.is_some() || parish.rope.is_some();
        // A torch is in his left hand.
        let free = [true, man.torch.is_none()].map(|hand| hand && !bound && !full);
        let Some(bout) = &mut now.bout else {
            return Ok(());
        };
        bout.duel.frees(free);
        bout.duel.one_hand(!free[1]);
        if !now.parish.speaks {
            Self::hands_out(now);
        }
        self.shows_wood(now);
        Self::arm(now, frames);
        self.hear(now);
        self.place(now, frames);
        Ok(())
    }

    fn show(&self, _: &Parish, objects: &mut Objects, _: &mut Pose) {
        for (who, at) in &self.wood {
            objects.put(WOOD, (HOLDER, *who), *at);
        }
    }
}

impl Fight {
    /// A blade in the air, and a blow that has just come down, as he hears
    /// them from here.
    pub fn heard(&mut self, ears: scene::Camera) -> (Swish, Option<Strike>) {
        let from = |at: Vec3| near_and_side(at, ears, FADES);
        let swish = self.flies.take().map(|(at, speed, thick)| {
            let (near, side) = from(at);
            Swish {
                speed,
                thick,
                near,
                side,
            }
        });
        let strike = self.met.take().map(|(blow, at)| {
            let (near, side) = from(at);
            Strike { blow, near, side }
        });
        (swish.unwrap_or_default(), strike)
    }

    /// Whoever has agreed with him on a bout with blades of wood has one in his
    /// hand, and so has he, as long as it lasts. True if they have just got
    /// them.
    pub(super) fn hands_out(now: &mut Now) -> bool {
        // Somewhere there may be none. They do it with their fists there.
        let some = now.objects.count(WOOD) > 1;
        let agreed = now.parish.story.bout.as_ref();
        let Some(bout) = &mut now.bout else {
            return false;
        };
        let second = now.cast.get(bout.duel.second());
        let his = agreed.filter(|it| Some(&it.who) == second);
        bout.duel.comes_so_hard(his.map_or(1., |it| it.hard));
        if agreed.is_some() && his.is_none() {
            return false;
        }
        let new = (bout.duel).practises(some && his.is_some_and(|it| it.with == With::Wood));
        if new {
            now.parish.man.drawn = false;
            bout.anew();
        }
        new
    }

    /// They lie there after a bout until nobody can see them.
    fn shows_wood(&mut self, now: &mut Now) {
        let mut lost = vec![];
        if let Some(bout) = &now.bout {
            let all = bout.wood().iter();
            let up = Mat4::from_translation(Make::waster().up * Vec3::Z);
            self.wood = all
                .map(|(who, at)| (*who as u64, at.matrix() * up))
                .collect();
            lost.extend(bout.wood().iter().map(|it| it.1.offset));
        }
        let seen = lost.iter().any(|at| !now.unseen(*at));
        if let Some(bout) = now.bout.as_mut().filter(|_| !seen) {
            bout.duel.clears();
        }
    }

    /// Everybody has his own sword at his side. One that he has lost comes
    /// back to him when nobody can see it. On the green, where somebody is
    /// punished, nobody wears one.
    fn arm(now: &mut Now, frames: &[Frame]) {
        let held = now.parish.is_held();
        for (i, (who, frame)) in now.cast.iter().zip(frames).enumerate().skip(1) {
            let his = now.parish.swords.get(who);
            let his = his.filter(|_| !held && !now.parish.buried.contains(who));
            let make = his.and_then(|sword| Make::of(&sword.kind));
            let duel = &now.bout.as_ref().unwrap().duel;
            let lost = duel.lost_by(i);
            let back = lost.is_some_and(|at| now.unseen(at) && now.unseen(frame.root));
            let duel = &mut now.bout.as_mut().unwrap().duel;
            if back {
                duel.give_back(i);
            }
            duel.arm(i, make);
        }
    }

    /// What has happened in the fight, for everybody else.
    fn hear(&mut self, now: &mut Now) {
        let duel = &mut now.bout.as_mut().unwrap().duel;
        let news = duel.news();
        let fist = duel.met().map(|at| (Blow::Fist, at));
        self.met = duel.rang().or(fist).or(self.met);
        let wood = duel.has_wood();
        let thick = if wood { STICK } else { BLADE };
        self.flies = duel.flies().map(|(at, speed)| (at, speed, thick));
        // He has thought better of it and wants his sword.
        let mut yields = duel.gives_up(0);
        if yields && self.gave_up && now.parish.man.drawn {
            duel.relent();
            yields = false;
        }
        let begins = yields && !self.gave_up;
        self.gave_up = yields;
        let duel = &now.bout.as_ref().unwrap().duel;
        let skill = if duel.boxes() {
            Skill::Fists
        } else {
            Skill::Sword
        };
        let lands = |([by, _], did): &([usize; 2], Did)| *by == 0 && *did != Did::GaveUp;
        let blows = news.iter().filter(|it| lands(it)).count();
        if skill == Skill::Sword
            && !wood
            && blows > 0
            && let Some(sword) = &mut now.parish.man.sword
        {
            sword.worn = (sword.worn + 0.01 * blows as f32).min(1.);
        }
        now.parish.practise(skill, BLOW * blows as f32);
        // A new fight counts from the beginning.
        let warded = duel.warded();
        for (i, skill) in [Skill::Sword, Skill::Fists].into_iter().enumerate() {
            let more = warded[i].checked_sub(self.warded[i]).unwrap_or(warded[i]);
            now.parish.practise(skill, WARD * more as f32);
        }
        self.warded = warded;
        let fight = &mut now.parish.fight;
        for ([by, to], did) in news {
            // Whoever has come from another place can have a number without a name.
            let (Some(by), Some(to)) = (now.cast.get(by).cloned(), now.cast.get(to).cloned())
            else {
                continue;
            };
            if did == Did::GaveUp {
                fight.gave_up.insert(by.clone());
            }
            fight.news.push(News { by, to, did });
        }
        // So long as he shows his hands, or his sword still lies there.
        fight.gave_up.retain(|who| {
            let i = now.cast.iter().position(|it| it == who);
            i.is_some_and(|i| duel.gives_up(i) || duel.lost_by(i).is_some())
        });
        let other = |it: &News| it.did == Did::GaveUp && it.by != HIM;
        if begins {
            now.parish.man.drawn = false;
            now.say("You give up");
        } else if let Some(it) = now.parish.fight.news.iter().find(|it| other(it)) {
            let woman = PEOPLE.get(&it.by).is_some_and(|who| !who.is_man());
            now.say(if woman { "She gives up" } else { "He gives up" });
        }
    }

    /// Who is to stand against him, and whether he comes at him.
    fn place(&mut self, now: &mut Now, frames: &[Frame]) {
        let duel = &mut now.bout.as_mut().unwrap().duel;
        let him = frames[0].root;
        let all: Vec<Whereabouts> = (frames.iter())
            .map(|frame| Whereabouts {
                far: frame.root.distance(him),
                hidden: !neighbours::seen(frame.root, true, &now.lens),
            })
            .collect();
        let fight = &mut now.parish.fight;
        let buried = |i: usize| now.parish.buried.contains(&now.cast[i]);
        let up = |i: &usize| duel.can_fight(*i) && !duel.lies(*i) && !buried(*i);
        let wanted = (fight.wants.as_ref())
            .and_then(|who| now.cast.iter().skip(1).position(|it| it == who))
            .map(|i| i + 1)
            .filter(|i| up(i) && !duel.down() && !duel.gives_up(0));
        if wanted.is_none() {
            fight.wants = None;
        }
        // As long as they still speak he only gets the place.
        let agreed = now.parish.story.bout.as_ref();
        let agreed = agreed.and_then(|it| now.cast.iter().position(|who| *who == it.who));
        let agreed = agreed.filter(|i| up(i));
        // He draws his sword before he strikes with it. With bare hands the
        // first blow says whom he means.
        let near = if now.parish.man.drawn {
            Some(NEAR)
        } else {
            (duel.boxes() && duel.on_guard()).then_some(FISTS)
        };
        // Locked on to somebody he means nobody else.
        let held = duel.locked_on();
        let faced = near.and_then(|near| {
            let all = (1..now.cast.len()).filter(up).map(|i| (i, frames[i].root));
            held.or_else(|| faces(&now.view, all, duel.second(), near))
        });
        let idle = duel.idle();
        let next = wanted.or(agreed).or(faced.filter(|_| idle));
        let beside = faced.filter(|i| !idle && all[*i].far < BESIDES);
        // Everybody who is after him comes at him, the nearest first.
        let is_foe = |i: &usize| fight.foes.contains(&now.cast[*i]);
        let foes: Vec<usize> = (1..now.cast.len()).filter(|i| is_foe(i) && up(i)).collect();
        duel.house(beside.or(next), &all);
        let led: Vec<usize> = duel.led().collect();
        let near = |i: &usize| all[*i].far < ROUND[usize::from(led.contains(i))];
        let ready = !duel.down() && !duel.gives_up(0);
        let mut round: Vec<usize> = foes.iter().copied().filter(|i| ready && near(i)).collect();
        round.sort_by(|a, b| all[*a].far.total_cmp(&all[*b].far));
        round.truncate(MOST);
        round.extend(beside);
        round.extend(held);
        round.sort_unstable();
        round.dedup();
        for &man in round
            .iter()
            .filter(|i| foes.contains(i) && all[**i].far < BEGINS)
        {
            duel.rouses(man);
        }
        duel.calls(round, foes);
        if wanted.is_some_and(|i| i == duel.second() && all[i].far < BEGINS) {
            duel.rouse();
            fight.wants = None;
        }
        let with = now.cast.get(next.unwrap_or(duel.second()));
        if fight.with.as_ref() != with {
            fight.with = with.cloned();
        }
    }
}

#[cfg(test)]
mod tests;
