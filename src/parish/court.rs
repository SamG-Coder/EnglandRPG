//! Places with officers of their own (assets/life/courts.json): who they are,
//! what they call their prison, and what is never done there.
use super::{Basis, PEOPLE, Place, people::Somebody};
use serde::Deserialize;
use std::sync::LazyLock;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Court {
    place: Place,
    /// Those who keep the peace there, if the people do not say so themselves.
    #[serde(default)]
    officers: Vec<String>,
    /// Whoever has it in his chest keeps what they have taken from him.
    pub chest: String,
    /// What they call it.
    pub prison: String,
    /// The place in it where he goes about, if it can be seen.
    #[serde(default)]
    pub cell: Option<String>,
    /// Where they let him go.
    pub out: String,
    /// So often they only lock him in before anything worse. Without it there
    /// is nothing worse.
    #[serde(default)]
    pub cells: Option<usize>,
    /// The days for a killing where nobody dies for it. He pays with all that
    /// he has.
    #[serde(default)]
    pub killing: f64,
    /// Why he pays, for a bare blade and for blood.
    pub drew: String,
    pub blood: String,
    /// Their words in the place of those of the village.
    pub says: Vec<[String; 2]>,
    #[serde(rename = "basis")]
    _basis: Basis,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Courts {
    #[serde(rename = "about")]
    _about: String,
    courts: Vec<Court>,
}

static ALL: LazyLock<Vec<Court>> = LazyLock::new(|| {
    let text = include_str!("../../assets/life/courts.json");
    let all: Courts = serde_json::from_str(text).expect("assets/life/courts.json");
    all.courts
});

impl Court {
    /// The one of this place, if it has officers of its own.
    pub fn of(place: Place) -> Option<&'static Self> {
        ALL.iter().find(|it| it.place == place)
    }

    /// Everybody who keeps the peace there.
    pub fn officers(&'static self) -> impl Iterator<Item = &'static Somebody> {
        PEOPLE.values().filter(|it| {
            if self.officers.is_empty() {
                it.is_officer()
            } else {
                self.officers.contains(&it.id)
            }
        })
    }

    /// The one that this officer serves.
    pub fn served_by(who: &str) -> Option<&'static Self> {
        ALL.iter().find(|it| it.officers().any(|own| own.id == who))
    }

    /// They whip and behead there.
    pub fn is_hard(&self) -> bool {
        self.cells.is_some()
    }
}

/// He keeps the peace in one of these places.
pub fn is_officer(who: &str) -> bool {
    Court::served_by(who).is_some()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::parish::Rounds;

    #[test]
    fn every_court_has_its_officers_and_its_places() {
        for (place, least) in [(Place::York, 6), (Place::Urquhart, 5)] {
            let own = Court::of(place).unwrap();
            assert!(own.officers().count() >= least);
            assert!(own.officers().all(|it| it.is_man() && is_officer(&it.id)));
            assert!(own.officers.iter().all(|it| PEOPLE.contains_key(it)));
            let all = Rounds::at(place);
            let named = [Some(&own.out), own.cell.as_ref()];
            assert!(
                named
                    .into_iter()
                    .flatten()
                    .all(|it| all.place(it).is_some())
            );
            assert_eq!(own.is_hard(), own.killing == 0.);
        }
        assert!(Court::of(Place::Wharram).is_none() && !is_officer("north-mariota"));
    }
}
