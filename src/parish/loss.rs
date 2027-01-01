//! What it means for the story that somebody is dead. Most of them can die, and
//! it goes on without what they had to say. Without a few it cannot go on at all
//! (`assets/story/losses.json`).
use super::{Basis, Deed, PEOPLE, Parish, Place, What, quests::State, story::Talk};
use serde::Deserialize;
use std::sync::LazyLock;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Loss {
    /// Anybody in that place if it has no name.
    #[serde(default)]
    who: Option<String>,
    #[serde(default)]
    place: Option<Place>,
    /// It only holds before he has done this.
    #[serde(default)]
    until: Option<String>,
    #[serde(rename = "basis")]
    _basis: Basis,
    says: String,
}

static LOSSES: LazyLock<Vec<Loss>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Book {
        #[serde(rename = "about")]
        _about: String,
        losses: Vec<Loss>,
    }
    let text = include_str!("../../assets/story/losses.json");
    let book: Book = serde_json::from_str(text).expect("without whom the story cannot go on");
    book.losses
});

/// What the choices of the story call it.
fn flag(who: &str) -> String {
    format!("dead.{who}")
}

impl Parish {
    /// Everybody whom he has killed in this place and elsewhere.
    fn dead(&self) -> impl Iterator<Item = (&str, Place)> {
        let killed = |it: &&Deed| it.what == What::Killed;
        let here = self.deeds.iter().map(|it| (it, self.place));
        let there = (self.cases.iter()).flat_map(|(place, all)| all.iter().map(|it| (it, *place)));
        let all = here.chain(there).filter(move |(it, _)| killed(it));
        all.filter_map(|(it, place)| Some((it.to.as_deref()?, place)))
    }

    /// The story can ask who is dead, in games from before it could as well.
    pub(super) fn counts_the_dead(&mut self) {
        let all: Vec<_> = self.dead().map(|(who, _)| flag(who)).collect();
        for it in all {
            self.story.flags.insert(it, "yes".into());
        }
    }

    /// Why there is no way on from here, if somebody is dead without whom there
    /// is no story.
    pub fn is_lost(&self) -> Option<&'static str> {
        let all = LOSSES.iter().filter(|it| {
            let had = |id: &String| self.story.had.contains_key(id);
            !it.until.as_ref().is_some_and(had)
        });
        let all = all.filter(|it| {
            self.dead().any(|(who, place)| {
                it.who.as_ref().is_none_or(|own| own == who)
                    && it.place.is_none_or(|own| own == place)
            })
        });
        // Only the one whom he plays has all that to lose.
        let mut all = all.filter(|_| self.story.who == super::story::PLAYER);
        all.next().map(|it| it.says.as_str())
    }

    /// Nobody of those who have to speak in it is dead.
    pub fn all_live(&self, talk: &Talk) -> bool {
        !talk.cast().any(|who| self.is_dead(who))
    }

    /// What he reads when somebody has died who still had something to say:
    /// which quests go on without that one, and which are over.
    pub fn goes_without(&self, who: &str) -> Option<String> {
        let name = PEOPLE.get(who)?.known();
        let mut before = self.clone();
        let his = |it: &Deed| it.what == What::Killed && it.to.as_deref() == Some(who);
        before.deeds.retain(|it| !his(it));
        before.story.flags.remove(&flag(who));
        let gone = |it: &super::quests::Told| {
            let states = it.stages.iter();
            states.filter(|(_, it)| *it == State::Gone).count()
        };
        let old = before.quests();
        let lost = self.quests().into_iter().filter(|new| {
            let old = old.iter().find(|it| it.name == new.name);
            old.is_some_and(|old| gone(new) > gone(old))
        });
        let lost: Vec<_> = lost.collect();
        let first = lost.iter().find(|it| it.is_over()).or(lost.first())?;
        Some(if first.is_over() {
            format!("{name} is dead. {} ends here", first.name)
        } else {
            format!("{name} is dead. {} goes on without that", first.name)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::{Date, Kinds, Moment};
    use glam::Vec3;

    fn on(day: &str, hour: f64, had: &[&str]) -> Parish {
        let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.now = Moment::at(Date::read(day), hour);
        had.iter().for_each(|id| it.has_had(id));
        it
    }

    fn kill(it: &mut Parish, who: &str) {
        it.did(What::Killed, Some(who), None, Vec3::ZERO);
    }

    #[test]
    fn everybody_named_there_lives_somewhere() {
        for it in LOSSES.iter() {
            assert!(it.who.is_some() || it.place.is_some());
            assert!(it.who.as_ref().is_none_or(|who| PEOPLE.contains_key(who)));
            assert!(!it.says.is_empty());
        }
    }

    #[test]
    fn nobody_waits_for_a_word_from_the_dead() {
        let mut it = on("1368-10-03", 10., &["court", "terms"]);
        let waits = |it: &Parish, id: &str| it.who_is_due().any(|talk| talk.id == id);
        assert!(waits(&it, "tallies") && !waits(&it, "tallies-ellen"));
        kill(&mut it, "richard");
        assert!(!waits(&it, "tallies"));
        // His daughter has the sticks now, and the quest goes on.
        assert!(waits(&it, "tallies-ellen"));
        assert!(it.is_lost().is_none());
        let court = it
            .quests()
            .into_iter()
            .find(|it| it.name == "Keeper of the tallies");
        assert_eq!(court.unwrap().stages[2].1, State::Now);
        assert!(it.goes_without("richard").is_none());
        assert!(it.goals().iter().all(|goal| !goal.name.contains("Richard")));
    }

    #[test]
    fn what_only_the_dead_could_have_said_is_crossed_out_with_what_follows() {
        let mut it = on(
            "1368-09-05",
            8.,
            &["home-table", "first-night", "first-work"],
        );
        kill(&mut it, "alan");
        let all = it.quests();
        let reapers = all.iter().find(|it| it.name == "Reapers' bread");
        assert_eq!(reapers.unwrap().stages[0].1, State::Done);
        let line = it.goes_without("alan");
        assert!(line.is_none_or(|it| it.starts_with("Alan is dead. ")));
        // Sir Thomas had a day of work for him, and nobody else has.
        let mut it = on("1368-09-13", 8., &["thresh"]);
        kill(&mut it, "thomas");
        let all = it.quests();
        let sacks = all
            .iter()
            .find(|it| it.name == "Threshing for Sir Thomas")
            .unwrap();
        assert_eq!(
            (sacks.stages[1].1, sacks.stages[3].1),
            (State::Now, State::Gone)
        );
        let line = it.goes_without("thomas").unwrap();
        assert!(line.contains("Threshing for Sir Thomas goes on"), "{line}");
    }

    #[test]
    fn without_his_mother_or_his_company_there_is_no_story() {
        let mut it = on("1368-09-05", 8., &[]);
        kill(&mut it, "walter");
        assert!(it.is_lost().is_none());
        kill(&mut it, "margaret");
        assert!(it.is_lost().is_some());
        let mut it = on("1367-07-29", 19., &[]);
        it.place = Place::Camp;
        kill(&mut it, "stephen");
        assert!(it.is_lost().is_some());
        it.has_had("march");
        assert!(it.is_lost().is_none());
    }
}
