//! Who stands against him. The duel has one place for that, and whoever he
//! faces with a drawn sword gets it, or whoever has a reason to come at him
//! (`parish::Fight::wants`). Everybody else goes on with what he does, with
//! his own wounds and his own sword. What the fight has done stands in the
//! state for those who have to know it. How they fight and how somebody gives
//! up is in `combat`.
use super::*;
use crate::{
    combat::{Make, Whereabouts},
    parish::{Did, HIM, News},
    viewer::neighbours,
};
use glam::Vec2;

/// He faces somebody who is not farther away than so many metres and not more
/// than so many radians beside the middle of his view.
const NEAR: f32 = 8.;
const BESIDE: f32 = 0.9;
/// A radian to the side counts as much as so many metres.
const TURN: f32 = 4.;
/// Whoever has the place keeps it until somebody else is so much nearer.
const KEEPS: f32 = 0.7;
/// Whoever is to fight him begins when he is so near, in metres.
const BEGINS: f32 = 4.;

#[derive(Default)]
pub(super) struct Fight {
    /// He showed his empty hands in the last picture.
    gave_up: bool,
}

/// Whom he faces out of those who could fight. The `second` stands against
/// him already.
fn faces(
    view: &scene::Camera,
    all: impl Iterator<Item = (usize, Vec3)>,
    second: usize,
) -> Option<usize> {
    let ahead = view.forward.truncate().normalize_or(Vec2::Y);
    let cost = |(i, at): (usize, Vec3)| {
        let way = (at - view.eye).truncate();
        let (far, off) = (way.length(), ahead.angle_to(way).abs());
        let share = if i == second { KEEPS } else { 1. };
        (far < NEAR && off < BESIDE).then_some((share * (far + TURN * off), i))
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
        bout.duel.feel(now.parish.vigour());
        Self::arm(now, frames);
        self.hear(now);
        self.place(now, frames);
        Ok(())
    }
}

impl Fight {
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
        // He has thought better of it and wants his sword.
        let mut yields = duel.gives_up(0);
        if yields && self.gave_up && now.parish.man.drawn {
            duel.relent();
            yields = false;
        }
        let begins = yields && !self.gave_up;
        self.gave_up = yields;
        let duel = &now.bout.as_ref().unwrap().duel;
        let fight = &mut now.parish.fight;
        for ([by, to], did) in news {
            let [by, to] = [by, to].map(|i| now.cast[i].clone());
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
        } else if now.parish.fight.news.iter().any(other) {
            now.say("He gives up");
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
        let draws = now.parish.man.drawn && duel.idle();
        let next = wanted.or_else(|| {
            let all = (1..now.cast.len()).filter(up).map(|i| (i, frames[i].root));
            faces(&now.view, all, duel.second()).filter(|_| draws)
        });
        duel.house(next, &all);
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
