//! Whoever stands together talks. One of them speaks, the others look at him
//! and nod, and after a while it is somebody else's turn. Nothing is written
//! below it, for it is not meant for the player.
use super::*;
use crate::{
    parish::Act,
    people::{
        Walk,
        mouth::Bite,
        speech::{Gesture, Line, Speaking},
    },
};
use std::{collections::BTreeMap, sync::Arc};

/// Nobody sees a mouth from farther away, in metres.
const SEEN: f32 = 32.;
/// So near to each other they are of one company.
const NEAR: f32 = 2.8;
/// Seconds of quiet between two of them.
const QUIET: f32 = 1.3;
/// Seconds in which a head turns to somebody, and a hand comes up.
const TURNS: f32 = 0.8;
const LIFTS: f32 = 0.55;
/// He nods for so long, and so far, in radians.
const NODS: f32 = 0.7;
const NOD: f32 = 0.05;
/// How such talk runs. Only its breath and its length are used.
const TALK: [&str; 8] = [
    "And I said to him, if you want it done before the rain then you'll have to come yourself.",
    "Well, he never did.",
    "She told me the same thing on Sunday, only then it was twopence and not three.",
    "Is that right?",
    "You ask Maud, she was there, and she heard every word of it.",
    "I shouldn't wonder, with that roof of theirs.",
    "They've been out since sunrise and there's still all of the far strip to do.",
    "Not this year, no.",
];

#[derive(Clone, Copy, Default)]
struct Head {
    looks: Vec3,
    share: f32,
    raised: f32,
    hand: Option<Gesture>,
    nodded: f32,
}

struct Company {
    /// Who speaks, by his number among them, and to whom.
    who: usize,
    to: usize,
    line: Line,
    at: f32,
    turn: u32,
}

#[derive(Default)]
pub(super) struct Gossip {
    walks: Vec<Arc<Walk>>,
    heads: Vec<Head>,
    all: BTreeMap<usize, Company>,
}

/// He has nothing in his hands that he would need them for.
fn is_free(now: &Now, k: usize) -> bool {
    let (who, day) = (&now.cast[k], now.parish.now.day_number());
    let place = now.parish.folk.get(who).map(|it| it.place.as_str());
    place.is_none_or(|place| crafts::is_idle(who, place, day))
}

fn dice(a: usize, b: u32) -> usize {
    let x = (a as u64 + 1).wrapping_mul(0x9e37_79b9_7f4a_7c15) ^ u64::from(b).wrapping_mul(0xd6e8);
    ((x ^ (x >> 31)).wrapping_mul(0xbf58_476d_1ce4_e5b9) >> 33) as usize
}

impl Gossip {
    pub fn settle(&mut self, walks: Vec<Arc<Walk>>) {
        // Nobody has just listened to somebody.
        let head = Head {
            nodded: NODS,
            ..Default::default()
        };
        self.heads = vec![head; walks.len()];
        self.walks = walks;
    }

    /// Everybody who stands about and could talk, by his number.
    fn idle(&self, now: &Now, frames: &[Frame], eye: Vec3) -> Vec<usize> {
        let parish = &now.parish;
        let free = |i: &usize| {
            let who = &now.cast[*i];
            let there = parish.folk.get(who).is_some_and(|it| {
                matches!(it.does, Some(Act::Rest | Act::Eat)) && it.called.is_none()
            });
            there
                && frames[*i].root.distance(eye) < SEEN
                && !parish.hidden.contains(who)
                && !parish.errands.contains_key(who)
                && !parish.is_dead(who)
        };
        let all = frames.len().min(now.cast.len()).min(self.walks.len());
        (1..all).filter(free).collect()
    }

    /// Everybody looks up to it, each a little later than the other and not
    /// quite to the same point, and many a mouth stands open.
    fn marvels(&mut self, at: Vec3, since: f32, now: &Now, frames: &mut [Frame]) {
        let parish = &now.parish;
        let all = frames.iter_mut().zip(now.cast);
        for (k, (frame, who)) in all.enumerate().take(self.walks.len()).skip(1) {
            let far = frame.root.distance(now.lens.eye);
            if far > SEEN || parish.hidden.contains(who) || parish.is_dead(who) {
                continue;
            }
            let own = |n: u32| (dice(k, n) % 1000) as f32 / 1000.;
            let to = at + Vec3::new(own(1) - 0.5, own(2) - 0.5, own(3) - 0.5) * 40.;
            let late = 0.25 + 0.7 * own(4);
            let head = &mut self.heads[k];
            if head.share <= 0. {
                head.looks = to;
            } else if since > late {
                let step = (now.dt * (1.6 + 1.8 * own(5))).min(1.);
                head.looks = head.looks.lerp(to, step);
            }
            head.share = (head.share + now.dt / TURNS).min(1.);
            let wonder = if own(6) < 0.6 {
                0.02 + 0.13 * own(7)
            } else {
                0.
            };
            let comes = ((since - late) / 0.4).clamp(0., 1.);
            let open = wonder * comes * (1. - (since - late - 1.) / 2.5).clamp(0., 1.);
            let how = Speaking {
                mouth: Bite {
                    jaw: open,
                    aside: 0.,
                    lips: 3. * open,
                },
                lean: 0.10 * (own(8) - 0.5),
                looks: Some((head.looks, head.share)),
                ..Speaking::default()
            };
            let time = f64::from(frame.time);
            self.walks[k].speaks(frame, &how, time);
        }
    }

    /// Those who stand together: a chain of neighbours leads from each of them
    /// to all the others. Whoever stands alone is left out.
    fn companies(all: impl Iterator<Item = (usize, Vec3)>) -> Vec<Vec<usize>> {
        let mut companies: Vec<Vec<(usize, Vec3)>> = vec![];
        for (i, at) in all {
            // He may stand between two companies, which are one with him.
            let near = |it: &mut Vec<(usize, Vec3)>| it.iter().any(|k| k.1.distance(at) < NEAR);
            let mut own: Vec<_> = companies.extract_if(.., near).flatten().collect();
            own.push((i, at));
            own.sort_unstable_by_key(|it| it.0);
            companies.push(own);
        }
        companies.retain(|it| it.len() > 1);
        let numbers = |it: Vec<(usize, Vec3)>| it.into_iter().map(|it| it.0).collect();
        companies.into_iter().map(numbers).collect()
    }
}

impl System for Gossip {
    fn waits(&self, _: Bound) -> bool {
        false
    }

    fn advance(&mut self, now: &mut Now, frames: &mut Vec<Frame>) -> Result<()> {
        if let Some((at, since)) = now.marvel {
            self.marvels(at, since, now, frames);
            return Ok(());
        }
        // Nobody goes on talking beside a fight.
        let idle = if now.fights() {
            vec![]
        } else {
            self.idle(now, frames, now.lens.eye)
        };
        // The first of them gives the company its number.
        let companies = Self::companies(idle.into_iter().map(|i| (i, frames[i].root)));
        self.all
            .retain(|first, _| companies.iter().any(|all| all[0] == *first));
        let mut busy = vec![false; self.heads.len()];
        for all in &companies {
            let it = self.all.entry(all[0]).or_insert_with(|| Company {
                who: 0,
                to: 1,
                line: Line::default(),
                at: 0.,
                turn: dice(all[0], 7) as u32 % 1000,
            });
            it.at += now.dt;
            if it.at > it.line.seconds + QUIET || it.who >= all.len() || it.to >= all.len() {
                it.turn += 1;
                let next = dice(all[0], it.turn);
                let who = (it.who + 1 + next % (all.len() - 1).max(1)) % all.len();
                it.to = if all.len() == 2 { 1 - who } else { it.who };
                it.who = who;
                if it.to == who || it.to >= all.len() {
                    it.to = (who + 1) % all.len();
                }
                it.line = Line::of(TALK[(next / 7) % TALK.len()]);
                it.at = 0.;
            }
            let eyes: Vec<Vec3> = (all.iter())
                .map(|&k| self.walks[k].gaze_of(&frames[k]))
                .collect();
            let speaks = it.at < it.line.seconds;
            for (n, &k) in all.iter().enumerate() {
                busy[k] = true;
                let head = &mut self.heads[k];
                let own = n == it.who && speaks;
                let whom = eyes[if n == it.who { it.to } else { it.who }];
                head.looks = if head.share <= 0. {
                    whom
                } else {
                    let step = (now.dt / TURNS * 2.5).min(1.);
                    head.looks.lerp(whom, step)
                };
                head.share = (head.share + now.dt / TURNS).min(1.);
                if own && head.hand.is_none() && it.line.seconds > 2. {
                    let all = [None, Some(Gesture::Open), Some(Gesture::Calm), None];
                    let free = is_free(now, k);
                    head.hand = all[dice(k, it.turn) % all.len()].filter(|_| free);
                }
                let up = own && head.hand.is_some() && it.at < it.line.seconds - 0.4;
                let step = now.dt / LIFTS;
                head.raised = (head.raised + if up { step } else { -step }).clamp(0., 1.);
                if head.raised <= 0. && !own {
                    head.hand = None;
                }
                // Whoever has listened nods when the other one is done.
                head.nodded += now.dt;
                let done = !speaks && it.at - now.dt < it.line.seconds;
                if done && n == it.to && it.line.seconds > 1.6 {
                    head.nodded = 0.;
                }
                let t = head.nodded / NODS;
                let nod = if t < 1. {
                    NOD * (std::f32::consts::PI * t).sin().powi(2)
                } else {
                    0.
                };
                let how = Speaking {
                    mouth: if own {
                        it.line.mouth(it.at)
                    } else {
                        Default::default()
                    },
                    beat: if own { it.line.beat(it.at) } else { 0. },
                    nod,
                    looks: Some((head.looks, head.share)),
                    hands: [head.hand.map(|hand| (hand, head.raised)), None],
                    ..Speaking::default()
                };
                let time = f64::from(frames[k].time);
                self.walks[k].speaks(&mut frames[k], &how, time);
            }
        }
        // Whoever has gone on looks before him again.
        for (k, head) in self.heads.iter_mut().enumerate() {
            if busy[k] || head.share <= 0. || k >= frames.len() {
                continue;
            }
            head.share = (head.share - now.dt / TURNS).max(0.);
            head.raised = (head.raised - now.dt / LIFTS).max(0.);
            let how = Speaking {
                looks: Some((head.looks, head.share)),
                hands: [head.hand.map(|hand| (hand, head.raised)), None],
                ..Speaking::default()
            };
            let time = f64::from(frames[k].time);
            self.walks[k].speaks(&mut frames[k], &how, time);
        }
        Ok(())
    }
}

#[test]
fn whoever_stands_between_two_companies_makes_them_one() {
    let at = |x: f32| Vec3::new(x, 0., 0.);
    let all = |places: &[f32]| Gossip::companies(places.iter().copied().map(at).enumerate());
    assert_eq!(
        all(&[0., 4., 2., 20., 30., 31.]),
        [vec![0, 1, 2], vec![4, 5]]
    );
    assert!(all(&[0., 4.]).is_empty());
}
