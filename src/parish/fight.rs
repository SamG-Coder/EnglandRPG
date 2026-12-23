//! What a fight means to everybody else: who stands against the player, who
//! has given up, who has a sword at his side, and who did what to whom.
use super::Thing;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

/// Who has a sword beside the player at the start: the constable, who has to
/// keep the peace. C. A statute of 1285 wanted arms in every house by what it
/// was worth, and the forfeited sword is one that he looks after.
const OTHERS: [(&str, &str); 1] = [("henry-rogerson", "forfeit")];

pub(super) fn swords() -> BTreeMap<String, Thing> {
    let own = |(who, kind): (&str, &str)| (who.to_owned(), Thing::new(kind));
    OTHERS.into_iter().map(own).collect()
}

/// What one man did to another.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Did {
    /// A blade or a fist met him and drew no blood.
    Struck,
    Wounded,
    /// He lost his sword.
    Disarmed,
    /// He went down and stayed there.
    Felled,
    Killed,
    /// `by` gave up to him.
    GaveUp,
}

#[derive(Clone, Debug, PartialEq)]
pub struct News {
    pub by: String,
    pub to: String,
    pub did: Did,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Fight {
    /// Who is to fight the player. Whoever wants that writes it here. It goes
    /// away when the fight begins, or when this man cannot fight.
    pub wants: Option<String>,
    /// Who stands against the player, whether they fight or not.
    pub with: Option<String>,
    /// Everybody who goes at him until he gives up, lies there or has got away.
    /// Who that is follows from what each of them knows of him.
    pub foes: BTreeSet<String>,
    /// Who has laid down his arms, and has not taken them up again.
    pub gave_up: BTreeSet<String>,
    /// What has happened since the last picture.
    #[serde(skip)]
    pub news: Vec<News>,
}
