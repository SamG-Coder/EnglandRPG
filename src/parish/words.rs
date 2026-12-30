//! What people say. The lines stand in `assets/life/words.json`, several for
//! each case. Some people have their own, in their own manner. Nobody says the
//! same line twice in a row.
use super::{Act, Moment, local};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::LazyLock};

/// Whose lines are for everybody who has none of his own.
const ANYBODY: &str = "anybody";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Book {
    #[serde(rename = "about")]
    _about: String,
    /// How people name a place: where somebody goes, and where he is.
    places: BTreeMap<String, [String; 2]>,
    /// How they name a feast, where the calendar has only the saint.
    feasts: BTreeMap<String, String>,
    /// What the player asks, by the case that answers it, and how he ends.
    asks: BTreeMap<String, String>,
    /// The lines of each case, by who says them.
    lines: BTreeMap<String, BTreeMap<String, Vec<String>>>,
}

static BOOK: LazyLock<Book> = LazyLock::new(|| {
    let file = include_str!("../../assets/life/words.json");
    serde_json::from_str(file).expect("the words of the parish")
});

/// The name of a place without the number of a stop.
fn plain(place: &str) -> &str {
    place.trim_end_matches(|c: char| c.is_ascii_digit() || c == '-')
}

/// Where somebody goes who goes to this place, and where he is when he is
/// there.
pub fn place(id: &str) -> Option<[&'static str; 2]> {
    let (_, words) = named(id)?;
    Some(words.each_ref().map(String::as_str))
}

/// The words of a place, and what they stand under. A room of a house has those
/// of all such rooms, and so has a street by which people leave York. A place
/// in one of its quarters has those of this kind there, or of the quarter.
fn named(id: &str) -> Option<(&'static String, &'static [String; 2])> {
    let id = plain(id);
    let own = local(id);
    let away = own.starts_with("to-").then_some("to");
    let room = away.or_else(|| id.rsplit('-').next());
    let wider = std::iter::successors(Some(id), |it| Some(it.rsplit_once('-')?.0));
    let wider = wider.filter(|_| own != id).skip(1);
    let mut all = [id, room?].into_iter().chain(wider);
    all.find_map(|it| BOOK.places.get_key_value(it))
}

/// What people call a day on which nobody works.
pub fn feast(name: &'static str) -> &'static str {
    BOOK.feasts.get(name).map_or(name, String::as_str)
}

/// What the player says to hear of this, or of what is done at a place.
pub fn asks(case: &str, holes: &[(&str, &str)]) -> Option<String> {
    let own = BOOK.asks.get(case).or_else(|| BOOK.asks.get("work"))?;
    fill(own, holes)
}

/// With what the player ends it.
pub fn ends() -> &'static str {
    BOOK.asks
        .get("ends")
        .map_or("God keep you.", String::as_str)
}

/// Whether there are lines for this case that he would say.
pub fn has(case: &str, who: &str) -> bool {
    (BOOK.lines.get(case)).is_some_and(|it| it.contains_key(who) || it.contains_key(ANYBODY))
}

/// The case for a thing of this kind, such as "long for sale", if he has
/// something to say about that.
pub fn about(kind: &str, how: &str, who: &str) -> Option<&'static str> {
    let (case, lists) = BOOK.lines.get_key_value(&format!("{kind} {how}"))?;
    lists.contains_key(who).then_some(case)
}

/// Everything that he could say in this case.
#[cfg(test)]
pub(crate) fn all(case: &str, who: &str) -> Vec<&'static str> {
    let lists = BOOK.lines.get(case);
    let own = |name| lists.and_then(|it| it.get(name)).into_iter().flatten();
    own(who).chain(own(ANYBODY)).map(String::as_str).collect()
}

/// The case for somebody who is at a place: its own one, or that of what is
/// done there.
pub fn case(place: &'static str, does: Act, who: &str) -> &'static str {
    let own = plain(local(place));
    if has(own, who) {
        return own;
    }
    match does {
        Act::Eat => "eat",
        Act::Pray => "pray",
        Act::Watch => "watch",
        Act::Rest => "rest",
        Act::Work | Act::Sleep | Act::Away => "work",
    }
}

fn begins(text: &str) -> String {
    let mut letters = text.chars();
    let first = letters.next().map(|c| c.to_uppercase().to_string());
    format!("{}{}", first.unwrap_or_default(), letters.as_str())
}

/// The line with everything in its place, or nothing if a hole stays empty.
/// {Who} is {who} at the beginning of a sentence.
fn fill(line: &str, holes: &[(&str, &str)]) -> Option<String> {
    let mut line = line.to_owned();
    for (name, word) in holes {
        line = line.replace(&format!("{{{name}}}"), word);
        line = line.replace(&format!("{{{}}}", begins(name)), &begins(word));
    }
    (!line.contains('{')).then_some(line)
}

/// Which line of each list comes next, and what everybody has said last.
#[derive(Default)]
pub struct Words {
    next: BTreeMap<[&'static str; 2], usize>,
    last: BTreeMap<String, String>,
}

impl Words {
    /// What somebody says in this case, with the words for the holes. Nothing
    /// if there is no other line than the one that he has just said.
    pub fn say(
        &mut self,
        case: &str,
        who: &str,
        now: Moment,
        holes: &[(&str, &str)],
    ) -> Option<String> {
        let (case, lists) = BOOK.lines.get_key_value(case)?;
        let (list, n, line) = [who, ANYBODY].into_iter().find_map(|name| {
            let (name, all) = lists.get_key_value(name)?;
            // Each day begins with another line.
            let today = now.day_number().rem_euclid(all.len() as i64) as usize;
            let list = [case.as_str(), name.as_str()];
            let first = self.next.get(&list).copied().unwrap_or(today);
            (first..first + all.len()).find_map(|n| {
                let line = fill(&all[n % all.len()], holes)?;
                (self.last.get(who) != Some(&line)).then_some((list, n % all.len(), line))
            })
        })?;
        self.next.insert(list, n + 1);
        self.last.insert(who.to_owned(), line.clone());
        Some(line)
    }
}

#[cfg(test)]
mod tests {
    use super::super::{Date, PEOPLE, Place, Rounds};
    use super::*;

    fn now() -> Moment {
        let (year, month, day) = (1368, 9, 5);
        Moment::at(Date { year, month, day }, 9.)
    }

    #[test]
    fn nobody_says_the_same_line_twice_in_a_row() {
        let mut words = Words::default();
        let mut last = BTreeMap::new();
        for (case, lists) in &BOOK.lines {
            for who in lists.keys().filter(|who| *who != ANYBODY) {
                let all = super::all(case, who).len();
                let holes = [
                    "to", "at", "until", "who", "he", "him", "feast", "thing", "owner",
                ];
                for _ in 0..2 * all {
                    let Some(line) = words.say(case, who, now(), &holes.map(|it| (it, "x"))) else {
                        assert!(all == 1, "{who} has nothing to say: {case}");
                        continue;
                    };
                    assert_ne!(last.get(who), Some(&line));
                    last.insert(who, line);
                }
            }
        }
        assert_eq!(words.say("no such case", "alan", now(), &[]), None);
    }

    #[test]
    fn a_list_is_said_to_its_end_before_it_begins_again() {
        let mut words = Words::default();
        let all = &BOOK.lines["way"]["alan"];
        let holes = [("to", "home")];
        let mut said: Vec<_> = (0..all.len())
            .map(|_| words.say("way", "alan", now(), &holes).unwrap())
            .collect();
        said.sort();
        said.dedup();
        assert_eq!(said.len(), all.len());
        // Tomorrow somebody begins with another one.
        let first = |day: f64| {
            let day = now().after(day * super::super::DAY);
            Words::default().say("way", "alan", day, &holes)
        };
        assert_ne!(first(0.), first(1.));
    }

    #[test]
    fn a_line_leaves_no_hole_open() {
        let line = "{Who} is {at} {until}.";
        let holes = [("who", "the constable"), ("at", "at home")];
        assert_eq!(fill(line, &holes), None);
        let all = [&holes[..], &[("until", "until noon")]].concat();
        let all = fill(line, &all).unwrap();
        assert_eq!(all, "The constable is at home until noon.");
    }

    #[test]
    fn every_line_is_plain_and_said_by_somebody_we_know() {
        const HOLES: [&str; 9] = [
            "to", "at", "until", "who", "he", "him", "feast", "thing", "owner",
        ];
        for (case, lists) in &BOOK.lines {
            for (who, lines) in lists {
                assert!(who == ANYBODY || PEOPLE.contains_key(who), "{who}");
                assert!(!lines.is_empty(), "{who} says nothing: {case}");
                for line in lines {
                    let plain = line.is_ascii()
                        && !line.contains(['!', ';'])
                        && !line.contains("  ")
                        && !line.contains(" - ")
                        && line.ends_with(['.', '?']);
                    assert!(plain && line.len() < 100, "{line}");
                    for hole in line.split('{').skip(1) {
                        let name = hole.split('}').next().unwrap().to_lowercase();
                        assert!(HOLES.contains(&name.as_str()), "{line}");
                    }
                }
            }
        }
    }

    #[test]
    fn everybody_can_say_where_he_goes_and_where_somebody_is() {
        let all = [Place::Wharram, Place::York].map(|it| &Rounds::at(it).places);
        for it in all.into_iter().flatten() {
            assert!(place(&it.id).is_some(), "{} has no words", it.id);
        }
        assert_eq!(place("west-5-table"), place("table"));
        assert_eq!(place("manor-round-3"), place("manor-round"));
        for name in BOOK.places.keys() {
            let mut places = all.into_iter().flatten();
            let known = places.any(|it| named(&it.id).is_some_and(|(own, _)| own == name));
            assert!(known, "where is {name}?");
        }
    }

    #[test]
    fn a_line_about_a_thing_names_one_that_there_is() {
        let kinds = super::super::Kinds::read().unwrap();
        let mut all = 0;
        for how in ["for sale", "at his side"] {
            for kind in BOOK.lines.keys().filter_map(|case| case.strip_suffix(how)) {
                let kind = kind.trim_end();
                assert!(kinds.get(kind).is_some(), "there is no {kind}");
                all += 1;
            }
        }
        assert!(all > 1);
        assert_eq!(about("long", "for sale", "nicholas"), Some("long for sale"));
        assert_eq!(about("long", "for sale", "maud"), None);
        assert_eq!(about("loaf", "for sale", "nicholas"), None);
    }

    #[test]
    fn a_feast_has_a_name_that_one_can_say() {
        assert_eq!(feast("Sunday"), "Sunday");
        assert_eq!(feast("Matthew"), "Saint Matthew's day");
        for name in BOOK.feasts.keys() {
            assert!(
                super::super::WORK.contains(&format!("\"{name}\"")),
                "{name}"
            );
        }
    }
}
