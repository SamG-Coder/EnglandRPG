//! Who is who. The people of the story stand in `assets/story`, and those who
//! are here for some weeks and are not in it in `assets/life`, as do those of
//! York and those on the way to the north.
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

const STORY: &str = include_str!("../../assets/story/residents.json");
const LIFE: &str = include_str!("../../assets/life/outsiders.json");
const ROAD: &str = include_str!("../../assets/life/road-people.json");
const NORTH: &str = include_str!("../../assets/life/highlands-people.json");
const YORK: &str = include_str!("../../assets/life/york-people.json");

/// Somebody, as far as others ask about him.
#[derive(Debug, Deserialize)]
pub struct Somebody {
    pub id: String,
    pub name: String,
    /// What the others call him. A stranger is called by what he does, such as
    /// "the baker".
    pub called: String,
    sex: String,
    pub age: u32,
    /// Where he lives, if he lives here.
    pub house: Option<String>,
    /// What he has been chosen or paid for besides his work.
    #[serde(default)]
    offices: Vec<String>,
    /// Who of the others is what to him.
    pub kin: BTreeMap<String, String>,
}

/// Everybody, by the short name in the files.
pub static PEOPLE: LazyLock<BTreeMap<String, Somebody>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct File {
        #[serde(default)]
        people: Vec<Somebody>,
        outsiders: Vec<Somebody>,
    }
    [STORY, LIFE, ROAD, NORTH, YORK]
        .into_iter()
        .map(|file| serde_json::from_str::<File>(file).expect("the people of the parish"))
        .flat_map(|file| file.people.into_iter().chain(file.outsiders))
        .map(|it| (it.id.clone(), it))
        .collect()
});

impl Somebody {
    pub fn is_man(&self) -> bool {
        self.sex == "m"
    }

    /// He keeps the peace in York, by day or by night.
    pub(super) fn is_officer(&self) -> bool {
        self.is_stranger() && self.offices.iter().any(|it| it == "serjeant")
    }

    /// "He" or "She", at the beginning of a sentence.
    pub fn he(&self) -> &'static str {
        if self.is_man() { "He" } else { "She" }
    }

    pub fn him(&self) -> &'static str {
        if self.is_man() { "him" } else { "her" }
    }

    /// Somebody of York, on the road or at Loch Ness. Nobody has told the player
    /// his name.
    fn is_stranger(&self) -> bool {
        ["york-", "road-", "north-"]
            .iter()
            .any(|it| self.id.starts_with(it))
    }

    /// How one speaks of him to somebody who may not know what the others call
    /// him: by his first name, or by all of it where several have the same.
    pub fn known(&'static self) -> &'static str {
        let first = |it: &'static Self| it.name.split(' ').next().unwrap_or_default();
        let own = first(self);
        let mut here = PEOPLE.values().filter(|it| !it.is_stranger());
        if self.is_stranger() || self.name.starts_with(&self.called) {
            &self.called
        } else if here.all(|it| std::ptr::eq(it, self) || first(it) != own) {
            own
        } else {
            &self.name
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nobody_from_elsewhere_has_the_name_of_a_neighbour() {
        #[derive(Deserialize)]
        struct File {
            outsiders: Vec<Somebody>,
        }
        let life: File = serde_json::from_str(LIFE).unwrap();
        for it in &life.outsiders {
            assert!(!STORY.contains(&format!("\"id\": \"{}\"", it.id)));
            for word in it.name.split(' ') {
                assert!(!STORY.contains(word), "{word} is somebody else's name");
            }
        }
        let york: File = serde_json::from_str(YORK).unwrap();
        for it in &york.outsiders {
            assert!(
                it.is_stranger() && it.called.starts_with("the "),
                "{}",
                it.id
            );
            let last = it.name.split(' ').next_back().unwrap();
            assert!(!STORY.contains(last), "{last} is somebody else's name");
        }
        let road: File = serde_json::from_str(ROAD).unwrap();
        let north: File = serde_json::from_str(NORTH).unwrap();
        for it in road.outsiders.iter().chain(&north.outsiders) {
            assert!(
                it.is_stranger() == it.called.starts_with("the "),
                "{}",
                it.id
            );
        }
        let more = [&life, &road, &north, &york].map(|it| it.outsiders.len());
        let all = 95 + 18 + more.iter().sum::<usize>();
        assert_eq!(PEOPLE.len(), all);
        assert!(PEOPLE["joan"].him() == "her" && PEOPLE["alan"].he() == "He");
    }

    #[test]
    fn whoever_is_named_cannot_be_anybody_else() {
        let names = [
            ("alan", "Alan"),
            ("nicholas", "Nicholas"),
            ("john-carter", "John Carter"),
            ("henry-rogerson", "Henry Rogerson"),
            ("thomas", "Sir Thomas"),
            ("edmund-tuke", "Edmund"),
        ];
        assert!(names.iter().all(|(id, name)| PEOPLE[*id].known() == *name));
        let here = PEOPLE.values().filter(|it| !it.is_stranger());
        let mut all: Vec<&str> = here.map(Somebody::known).collect();
        all.sort_unstable();
        assert!(all.windows(2).all(|two| two[0] != two[1]));
    }
}
