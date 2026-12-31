//! Who has a body. A cast is a file beside the fitted men that names them.
use super::HIM;
use anyhow::{Context, Result, ensure};
use serde::Deserialize;
use std::{
    fs,
    path::{Path, PathBuf},
};

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Role {
    /// The person's name in `assets/story/residents.json`, or "william".
    pub who: String,
    /// His `resident.json`, as seen from the file.
    pub body: PathBuf,
    /// Others who look like that. The body is with one of them when he is near
    /// the player and this one is not.
    #[serde(default)]
    pub doubles: Vec<String>,
}

/// The first is the player. The second can fight him.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Cast {
    version: u32,
    pub men: Vec<Role>,
    /// The horses that stand in the village, each with his `horse.json`.
    #[serde(default)]
    pub beasts: Vec<Role>,
    /// The yard with the horses, which stands in the living village only.
    #[serde(default)]
    pub yard: Option<PathBuf>,
    /// What else is added to the place, such as the lane that leads to York.
    #[serde(default)]
    pub land: Vec<PathBuf>,
    /// What was put into the church and the houses of the living village.
    #[serde(default)]
    pub rooms: Option<PathBuf>,
}

impl Cast {
    /// Everybody with a body, and those who share it with him.
    pub fn names(&self) -> (Vec<String>, Vec<Vec<String>>) {
        let men = self.men.iter();
        men.map(|m| (m.who.clone(), m.doubles.clone())).unzip()
    }

    pub fn read(path: &Path) -> Result<Self> {
        let text = fs::read(path).with_context(|| format!("opening {}", path.display()))?;
        let mut it: Self = serde_json::from_slice(&text)?;
        ensure!(
            it.version == 1 && it.men.len() >= 2,
            "a cast names two men or more"
        );
        let folder = path.parent().unwrap_or(Path::new(""));
        it.beasts
            .iter_mut()
            .for_each(|b| b.body = folder.join(&b.body));
        for (i, role) in it.men.iter_mut().enumerate() {
            ensure!(
                (i == 0) == (role.who == HIM),
                "{HIM} is the first of a cast, and only once"
            );
            role.body = folder.join(&role.body);
        }
        it.yard = it.yard.map(|file| folder.join(file));
        for file in &mut it.land {
            *file = folder.join(&file);
        }
        it.rooms = it.rooms.map(|file| folder.join(file));
        let all = (it.men.iter()).flat_map(|m| std::iter::once(&m.who).chain(&m.doubles));
        let mut names: Vec<_> = all.collect();
        let count = names.len();
        names.sort_unstable();
        names.dedup();
        ensure!(names.len() == count, "one man is twice in the cast");
        Ok(it)
    }
}

#[test]
fn a_cast_begins_with_the_player_and_names_everybody_once() {
    let folder = std::env::temp_dir().join(format!("englandrpg-cast-{}", std::process::id()));
    fs::create_dir_all(&folder).unwrap();
    let file = folder.join("cast.json");
    let read = |names: &[&str]| {
        let men: Vec<_> = (names.iter())
            .map(|who| serde_json::json!({ "who": who, "body": format!("{who}/resident.json") }))
            .collect();
        let bay = serde_json::json!({ "who": "bay", "body": "bay/horse.json" });
        let text = serde_json::json!({ "version": 1, "men": men, "beasts": [bay],
                                       "rooms": "rooms.json" });
        let text = text.to_string();
        fs::write(&file, text).unwrap();
        Cast::read(&file)
    };
    let cast = read(&["william", "nicholas", "alan"]).unwrap();
    assert_eq!(cast.men[2].body, folder.join("alan/resident.json"));
    assert_eq!(cast.beasts[0].body, folder.join("bay/horse.json"));
    assert_eq!(
        (cast.yard, cast.rooms),
        (None, Some(folder.join("rooms.json")))
    );
    for names in [
        &["william"][..],
        &["alan", "william"],
        &["william", "william"],
        &["william", "alan", "alan"],
    ] {
        assert!(read(names).is_err(), "{names:?}");
    }
    fs::remove_dir_all(&folder).unwrap();
}
