//! What he learns by doing it. Nobody hands out points: whoever cuts wood gets
//! better at cutting wood, and heavy work makes him strong.
//! assets/life/skills.json says what each skill is called, what it is good for
//! and how it grows.
use super::Parish;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::LazyLock};

/// The highest level.
pub const MOST: u32 = 20;
/// Hours of practice from the first level to the second. A level takes this
/// times the square of those below it, so the first ones come within a day and
/// the last ones take weeks.
const HOURS: f32 = 1.2;
/// Whoever is worn out learns as much less as he is weaker, and that so many
/// times over.
const DULL: i32 = 2;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Skill {
    Strength,
    Sword,
    Fists,
    Wood,
    Herbs,
    Smithing,
}

/// How a page speaks of a skill, and the level at which he comes home.
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct About {
    pub id: Skill,
    pub name: String,
    #[cfg_attr(not(test), expect(dead_code, reason = "a page of them comes next"))]
    pub does: String,
    #[cfg_attr(not(test), expect(dead_code, reason = "a page of them comes next"))]
    pub grows: String,
    pub start: u32,
}

static SKILLS: LazyLock<Vec<About>> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/skills.json");
    serde_json::from_str(text).expect("assets/life/skills.json")
});

impl Skill {
    /// All of them, in the order of a page.
    #[cfg_attr(not(test), expect(dead_code, reason = "a page of them comes next"))]
    pub fn all() -> &'static [About] {
        &SKILLS
    }

    pub fn about(self) -> &'static About {
        let own = SKILLS.iter().find(|it| it.id == self);
        own.expect("every skill is in assets/life/skills.json")
    }
}

/// The hours of practice that somebody at this level has behind him.
fn hours(level: u32) -> f32 {
    let below = level.saturating_sub(1) as f32;
    HOURS * below * below
}

/// The hours that he has practised each, on top of what he brought home.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct Skills(BTreeMap<Skill, f32>);

impl Skills {
    fn hours(&self, skill: Skill) -> f32 {
        hours(skill.about().start) + self.0.get(&skill).copied().unwrap_or(0.)
    }

    /// From one up to `MOST`.
    pub fn level(&self, skill: Skill) -> u32 {
        let own = self.hours(skill);
        (2..=MOST)
            .take_while(|level| hours(*level) <= own)
            .last()
            .unwrap_or(1)
    }

    /// The share of the way to the next level that he has gone. The last one
    /// is full.
    #[cfg_attr(not(test), expect(dead_code, reason = "a page of them comes next"))]
    pub fn way(&self, skill: Skill) -> f32 {
        let level = self.level(skill);
        if level == MOST {
            return 1.;
        }
        let [from, to] = [hours(level), hours(level + 1)];
        ((self.hours(skill) - from) / (to - from)).clamp(0., 1.)
    }

    /// How far he has come since he came home: nothing at first, and one at
    /// the highest level. What a skill changes goes by this, so on the first
    /// day everything is as it would be without skills.
    #[cfg_attr(not(test), expect(dead_code, reason = "what they change comes next"))]
    pub fn grown(&self, skill: Skill) -> f32 {
        let start = skill.about().start;
        (self.level(skill) - start) as f32 / (MOST - start) as f32
    }

    /// He has learnt nothing yet.
    pub(super) fn is_new(&self) -> bool {
        self.0.is_empty()
    }

    pub(super) fn is_sound(&self) -> bool {
        self.0.values().all(|it| it.is_finite() && *it >= 0.)
    }
}

impl Parish {
    /// He has done something for so many hours that trains a skill. `grown`
    /// keeps the levels that he reaches until somebody tells him.
    pub fn practise(&mut self, skill: Skill, hours: f32) {
        let before = self.man.skills.level(skill);
        let awake = self.man.body.vigour().powi(DULL);
        let done = self.man.skills.0.entry(skill).or_default();
        *done += awake * hours.max(0.);
        let level = self.man.skills.level(skill);
        if level > before {
            self.grown.retain(|(of, _)| *of != skill);
            self.grown.push((skill, level));
        }
    }

    /// He has been at work for so many seconds that trains all of these, each
    /// by a share of the time.
    pub fn trains(&mut self, by: &[(Skill, f32)], seconds: f64) {
        for (skill, share) in by {
            self.practise(*skill, share * (seconds / 3600.) as f32);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Kinds, Man, folk::tests::parish};

    /// Noon of a day on which he is fed and has slept.
    fn fresh() -> Parish {
        let mut it = parish(12., &[]);
        (it.man.body.hunger, it.man.body.tired) = (0., 0.);
        it
    }

    #[test]
    fn every_skill_is_described_once() {
        let all: Vec<_> = Skill::all().iter().map(|it| it.id).collect();
        use Skill::*;
        assert_eq!(all, [Strength, Sword, Fists, Wood, Herbs, Smithing]);
        for it in Skill::all() {
            assert!((1..MOST).contains(&it.start) && !it.name.is_empty());
            assert!(it.does.ends_with('.') && it.grows.ends_with('.'));
        }
    }

    #[test]
    fn he_begins_with_what_he_brought_home() {
        let skills = Skills::default();
        for it in Skill::all() {
            assert_eq!(skills.level(it.id), it.start);
            assert_eq!((skills.way(it.id), skills.grown(it.id)), (0., 0.));
        }
    }

    #[test]
    fn practice_makes_him_better_and_ever_more_slowly() {
        let mut it = fresh();
        let mut last = [0., 0.];
        let mut hours = 0.;
        for level in 2..=MOST {
            let from = hours;
            while it.man.skills.level(Skill::Herbs) < level {
                it.practise(Skill::Herbs, 0.25);
                hours += 0.25;
            }
            assert_eq!(it.man.skills.level(Skill::Herbs), level);
            let took = hours - from;
            assert!(took + 0.25 > last[0], "{took} after {}", last[0]);
            let grown = it.man.skills.grown(Skill::Herbs);
            assert!(grown > last[1]);
            last = [took, grown];
        }
        // The second level takes an hour or two, the last one forty-four.
        assert!((430.0..435.).contains(&hours), "{hours} hours");
        assert_eq!((last[1], it.man.skills.way(Skill::Herbs)), (1., 1.));
        // More of it changes nothing.
        it.practise(Skill::Herbs, 100.);
        assert_eq!(it.man.skills.level(Skill::Herbs), MOST);
    }

    #[test]
    fn a_new_level_is_told_once_and_the_highest_of_them() {
        let mut it = fresh();
        it.practise(Skill::Wood, 0.1);
        assert!(it.grown.is_empty() && it.man.skills.way(Skill::Wood) > 0.);
        it.practise(Skill::Wood, 30.);
        it.practise(Skill::Wood, 30.);
        let level = it.man.skills.level(Skill::Wood);
        assert_eq!(it.grown, [(Skill::Wood, level)]);
    }

    #[test]
    fn a_worn_out_man_learns_less() {
        let learnt = |tired: f32| {
            let mut it = fresh();
            it.man.body.tired = tired;
            it.practise(Skill::Strength, 1.);
            it.man.skills.way(Skill::Strength)
        };
        assert!(learnt(1.) < 0.7 * learnt(0.));
    }

    #[test]
    fn a_village_from_before_there_were_skills_still_opens() {
        let mut man = Man::default();
        let text = serde_json::to_value(&man).unwrap();
        assert!(text.get("skills").is_none(), "nothing to keep yet");
        assert_eq!(serde_json::from_value::<Man>(text).unwrap(), man);
        man.skills.0.insert(Skill::Wood, 3.5);
        let text = serde_json::to_string(&man).unwrap();
        assert_eq!(serde_json::from_str::<Man>(&text).unwrap(), man);
        let mut it = fresh();
        it.man.skills.0.insert(Skill::Wood, -1.);
        assert!(it.check(&Kinds::read().unwrap()).is_err());
    }
}
