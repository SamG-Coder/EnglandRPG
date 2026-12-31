//! Somebody who is out without a light. On most nights one of the neighbours
//! comes down the lane towards the watchman, once. He can call to him. The
//! man stops, says who he is and what he wants, and goes home or goes on.
use super::*;
use crate::parish::{Act as Does, Moment, words::Words};

/// A neighbour who has something to do at night, and where he goes.
struct Neighbour {
    who: &'static str,
    to: Vec2,
    faces: Vec2,
}

/// Alan looks for a light from the gate of the ale-wife, and the carter for his
/// horses at the south end of the lane.
const OUT: [Neighbour; 2] = [
    Neighbour {
        who: "alan",
        to: Vec2::new(-3., -26.8),
        faces: Vec2::NEG_X,
    },
    Neighbour {
        who: "john-carter",
        to: Vec2::new(-0.7, -58.),
        faces: Vec2::NEG_Y,
    },
];
/// Both of them come out of the south yard into the lane here, once the
/// watchman is so near on his way up, in metres.
const COMES: Vec2 = Vec2::new(2.12, -9.8);
const NEAR: f32 = 28.;
const PACE: f32 = 1.25;
/// So far one can call to him, and so near one has to be to see who he is.
const CALLS: f32 = 14.;
const SEES: f32 = 7.;
/// Seconds until he answers, and until he goes on by himself.
const ANSWERS: f32 = 1.6;
const WAITS: f32 = 30.;
/// Seconds of the village in which he stays where he wanted to go.
const STAYS: f64 = 1500.;

/// What he and the watchman have to do with each other.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Part {
    /// He is on his way.
    Walks,
    /// He has been called and stands for so many seconds.
    Stands(f32),
    /// He may go on, or has gone on by himself, since then.
    Free(Moment),
}

#[derive(Default)]
pub(super) struct Strays {
    on: Option<(usize, Part)>,
    /// Nobody of an earlier game is on such a way.
    begun: bool,
    words: Words,
}

impl Strays {
    /// Which of them is out in the night after this day. On every third night
    /// nobody is.
    pub fn of(night: Moment) -> Option<&'static str> {
        // Alan and the carter have the watch themselves in some of the others.
        let who = [Some(1), None, Some(0)][night.day_number().rem_euclid(3) as usize];
        who.map(|i: usize| OUT[i].who)
    }

    fn at(&self, now: &Now) -> Option<Vec2> {
        let (i, _) = self.on?;
        now.parish.folk.get(OUT[i].who).map(|it| it.at.into())
    }

    /// Whether somebody is on his way without a light.
    #[cfg(test)]
    pub fn is_out(&self) -> bool {
        self.on.is_some()
    }

    /// Where they come out, and where they want to go.
    #[cfg(test)]
    pub fn places() -> [Vec2; 3] {
        [COMES, OUT[0].to, OUT[1].to]
    }

    /// He stands before the watchman and waits.
    pub fn waits(&self) -> bool {
        matches!(self.on, Some((_, Part::Stands(_))))
    }

    /// What the watchman could do with him, and where he is.
    pub fn wants(&self, now: &Now) -> Option<(bool, Vec3, f32)> {
        let (_, part) = self.on?;
        let at = self.at(now)?;
        let far = at.distance(now.view.eye.truncate());
        let place = at.extend(now.floor.ground_height(at) + 1.4);
        match part {
            Part::Walks if far < CALLS && now.floor.in_sight(now.view.eye, place) => {
                Some((false, place, CALLS))
            }
            Part::Stands(age) if age > ANSWERS && far < SEES => Some((true, place, SEES)),
            _ => None,
        }
    }

    /// The watchman calls to him.
    pub fn called(&mut self) {
        if let Some((_, part @ Part::Walks)) = &mut self.on {
            *part = Part::Stands(0.);
        }
    }

    /// He says something in his own manner.
    fn says(&mut self, i: usize, case: &'static str, now: &mut Now) {
        let who = OUT[i].who;
        if let Some(line) = self.words.say(case, who, now.parish.now, &[]) {
            now.tell(who, &line);
        }
    }

    /// The watchman sends him home or lets him go on.
    pub fn told(&mut self, met: Met, now: &mut Now) {
        let Some((i, Part::Stands(_))) = self.on else {
            return;
        };
        now.parish.beat.met = Some(met);
        let case = match met {
            Met::Sent => "sent home by the watch",
            Met::Passed => "let through by the watch",
        };
        self.says(i, case, now);
        if met == Met::Sent {
            self.leaves(now);
        } else {
            self.on = Some((i, Part::Free(now.parish.now)));
        }
    }

    /// He goes home.
    pub fn leaves(&mut self, now: &mut Now) {
        if let Some((i, _)) = self.on.take() {
            now.parish.errands.remove(OUT[i].who);
        }
    }

    /// Nobody of a game that was saved in the middle is left on his way.
    fn begins(&mut self, now: &mut Now) {
        if !std::mem::replace(&mut self.begun, true) {
            for it in &OUT {
                let mine = |errand: &Errand| errand.to == it.to.to_array();
                if now.parish.errands.get(it.who).is_some_and(mine) {
                    now.parish.errands.remove(it.who);
                }
            }
        }
    }

    /// Somebody comes out of the yard, if it is his night and he is free.
    /// Returns who has to stand where then.
    fn comes(&mut self, now: &mut Now) -> Option<(String, [Vec2; 2])> {
        let eye = now.view.eye.truncate();
        let ahead = COMES - eye;
        let there = COMES.extend(now.floor.ground_height(COMES) + 1.5);
        let nears = ahead.y > 0. && ahead.length() < NEAR && now.unseen(there);
        if !nears || now.parish.beat.came || !now.parish.beat.out {
            return None;
        }
        let who = Self::of(now.parish.beat.night?)?;
        let sleeps = |parish: &Parish| {
            let it = parish.folk.get(who).map(|it| it.does);
            it == Some(Some(Does::Sleep)) && !parish.is_dead(who)
        };
        let i = OUT.iter().position(|it| it.who == who)?;
        let has_body = now.cast.iter().any(|it| it == who);
        if !has_body || !sleeps(now.parish) || now.parish.errands.contains_key(who) {
            return None;
        }
        now.parish.beat.came = true;
        self.on = Some((i, Part::Walks));
        Some((who.into(), [COMES, Vec2::NEG_Y]))
    }

    /// The time of one picture passes. Returns who has to be where in the next
    /// one.
    pub fn advance(&mut self, now: &mut Now) -> Option<(String, [Vec2; 2])> {
        self.begins(now);
        let brings = self.comes(now);
        let (i, part) = self.on?;
        let it = &OUT[i];
        if now.parish.is_dead(it.who) || now.passed > 180. || !now.parish.beat.out {
            self.leaves(now);
            return None;
        }
        let eye = now.view.eye;
        match part {
            Part::Stands(age) => {
                let next = age + now.dt;
                now.parish.call(it.who, eye.truncate(), hours::PACE);
                self.on = Some((i, Part::Stands(next)));
                if (age..next).contains(&ANSWERS) {
                    self.says(i, "answers the watch", now);
                }
                let far = self
                    .at(now)
                    .is_none_or(|at| at.distance(eye.truncate()) > 25.);
                if next > WAITS || far {
                    self.on = Some((i, Part::Free(now.parish.now)));
                }
            }
            Part::Free(since) if now.parish.now.since(since) > STAYS => {
                self.leaves(now);
                return None;
            }
            _ => {}
        }
        let looks = it.to + 5. * it.faces;
        let errand = Errand {
            to: it.to.into(),
            near: 0.,
            pace: PACE,
            post: Some(parish::Stand {
                faces: it.faces.into(),
                looks: looks.extend(now.floor.ground_height(looks) + 1.3).into(),
                busy: false,
                touches: false,
                sits: false,
            }),
        };
        now.parish.errands.insert(it.who.into(), errand);
        brings
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, words};

    #[test]
    fn on_the_first_night_somebody_is_out_and_he_has_words_for_all_of_it() {
        let (year, month) = (1368, 9);
        let night = |day| Strays::of(Moment::at(Date { year, month, day }, 0.));
        let nights: Vec<_> = (5..11).map(night).collect();
        let [alan, carter] = [Some("alan"), Some("john-carter")];
        assert_eq!(nights, [alan, carter, None, alan, carter, None]);
        for it in &OUT {
            for case in [
                "answers the watch",
                "sent home by the watch",
                "let through by the watch",
            ] {
                assert!(!words::all(case, it.who).is_empty(), "{case}");
            }
        }
    }
}
