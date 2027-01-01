//! The file that keeps the village. It is written beside the old one, which
//! is only replaced when all of the new one is on the disk. One program at a
//! time plays a village. A small file beside it is locked meanwhile, so that
//! no other one writes over it.
use super::{Kinds, Parish, VERSION, sword};
use anyhow::{Context, Result, ensure};
use serde::Deserialize;
use std::{
    fs::{self, File, TryLockError},
    io::{ErrorKind, Write},
    path::{Path, PathBuf},
    sync::{Mutex, MutexGuard},
};

/// No field and no kind of thing has ever been taken away, so whatever this
/// version does not know comes from a later one.
pub(super) const NEWER: &str = "it seems to come from a newer version of the game";

type Held = Option<(PathBuf, File)>;

fn held() -> MutexGuard<'static, Held> {
    static HELD: Mutex<Held> = Mutex::new(None);
    HELD.lock().unwrap_or_else(|e| e.into_inner())
}

/// This program plays the village in that file from now on, and no other one
/// besides. False if another program plays it. The lock ends with the program,
/// however that ends.
pub fn hold(path: &Path) -> Result<bool> {
    let mut held = held();
    if held.as_ref().is_some_and(|(it, _)| it == path) {
        return Ok(true);
    }
    let folder = path.parent().context("a folder for the saved village")?;
    let beside = path.with_extension("lock");
    let file = fs::create_dir_all(folder).and_then(|()| File::create(&beside));
    let file = file.with_context(|| format!("nothing can be saved in {}", folder.display()))?;
    match file.try_lock() {
        Ok(()) => *held = Some((path.into(), file)),
        Err(TryLockError::WouldBlock) => return Ok(false),
        Err(TryLockError::Error(e)) => {
            return Err(e).with_context(|| format!("locking {}", beside.display()));
        }
    }
    Ok(true)
}

/// Another program may play it again.
pub fn let_go() {
    *held() = None;
}

/// What stands in the file of every version.
#[derive(Deserialize)]
struct Mark {
    version: u32,
}

impl Parish {
    /// The village as it was left, or nothing if there is no file.
    pub fn load(path: &Path, kinds: &Kinds) -> Result<Option<Self>> {
        let text = match fs::read(path) {
            Ok(text) => text,
            Err(e) if e.kind() == ErrorKind::NotFound => return Ok(None),
            Err(e) => return Err(e).context("the file cannot be opened"),
        };
        let mark = serde_json::from_slice::<Mark>(&text);
        ensure!(!mark.is_ok_and(|it| it.version > VERSION), NEWER);
        let mut it: Self = serde_json::from_slice(&text).map_err(|reason| {
            let words = reason.to_string();
            let new = ["unknown field", "unknown variant"].map(|it| words.starts_with(it));
            let why = if new.contains(&true) {
                NEWER
            } else {
                "the file is damaged"
            };
            anyhow::Error::new(reason).context(why)
        })?;
        if it.version == 1 {
            it.version = VERSION;
            it.man.sword.get_or_insert_with(sword);
        }
        it.man.put_girdle_on(kinds);
        it.check(kinds)?;
        it.counts_the_dead();
        it.begins_the_day_again();
        it.furnish();
        if let Some(morning) = &mut it.morning {
            morning.check(kinds)?;
            morning.furnish();
        }
        Ok(Some(it))
    }

    /// Write the whole file beside the old one before it takes its place.
    pub fn save(&self, path: &Path) -> Result<()> {
        let folder = path.parent().context("a folder for the saved village")?;
        fs::create_dir_all(folder)?;
        let fresh = path.with_extension("new");
        let text = serde_json::to_vec_pretty(self)?;
        let write = || {
            let mut file = File::create(&fresh)?;
            file.write_all(&text)?;
            // If the power fails now one of the two is whole.
            file.sync_all()
        };
        write().with_context(|| format!("writing {}", fresh.display()))?;
        fs::rename(&fresh, path).with_context(|| format!("replacing {}", path.display()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn folder(name: &str) -> PathBuf {
        std::env::temp_dir().join(format!("englandrpg-{name}-{}", std::process::id()))
    }

    #[test]
    fn a_village_from_a_newer_version_says_so_and_one_that_is_damaged_too() {
        let kinds = Kinds::read().unwrap();
        let folder = folder("newer");
        let path = folder.join("001.json");
        let it = Parish::begin(&kinds, &["linen-shirt".into()]);
        it.save(&path).unwrap();
        let whole = fs::read_to_string(&path).unwrap();
        let says = |text: String| {
            fs::write(&path, &text).unwrap();
            let reason = Parish::load(&path, &kinds).unwrap_err().to_string();
            // Nobody touches it.
            assert_eq!(fs::read_to_string(&path).unwrap(), text);
            reason
        };
        let first = |new: &str| whole.replacen('{', &format!("{{ {new},"), 1);
        let version = |n: u32| format!("\"version\": {n}");
        assert!(whole.contains(&version(VERSION)));
        let later = whole.replace(&version(VERSION), &version(VERSION + 1));
        assert_eq!(says(later), NEWER);
        assert_eq!(says(first("\"weather\": 3")), NEWER);
        assert_eq!(says(whole.replace("\"torch\"", "\"telescope\"")), NEWER);
        let half = whole[..whole.len() / 2].to_owned();
        for text in [half, String::new(), "{}".into()] {
            assert_eq!(says(text), "the file is damaged");
        }
        fs::write(&path, &whole).unwrap();
        assert_eq!(Parish::load(&path, &kinds).unwrap(), Some(it));
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn one_program_at_a_time_plays_a_village() {
        let folder = folder("lock");
        let path = folder.join("001.json");
        fs::create_dir_all(&folder).unwrap();
        // Another program has it.
        let other = File::create(path.with_extension("lock")).unwrap();
        other.try_lock().unwrap();
        assert!(!hold(&path).unwrap());
        drop(other);
        assert!(hold(&path).unwrap() && hold(&path).unwrap());
        // Saving goes on beside the lock.
        let it = Parish::begin(&Kinds::read().unwrap(), &[]);
        it.save(&path).unwrap();
        it.save(&path).unwrap();
        let_go();
        fs::remove_dir_all(&folder).unwrap();
    }

    #[test]
    fn what_cannot_be_written_leaves_the_old_village_as_it_was() {
        let kinds = Kinds::read().unwrap();
        let folder = folder("half");
        let path = folder.join("001.json");
        let old = Parish::begin(&kinds, &[]);
        old.save(&path).unwrap();
        // Nothing can be written where a folder lies.
        fs::create_dir(path.with_extension("new")).unwrap();
        let mut new = old.clone();
        new.pass(3600., false);
        let reason = new.save(&path).unwrap_err().to_string();
        assert!(reason.starts_with("writing"), "{reason}");
        assert_eq!(Parish::load(&path, &kinds).unwrap(), Some(old));
        fs::remove_dir_all(&folder).unwrap();
    }
}
