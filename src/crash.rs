//! When the game stops by a mistake of its own. The reason is written down
//! beside the saved games, and whoever plays hears of it in plain words.
use crate::viewer::preferences;
use anyhow::{Result, anyhow};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    panic::{self, AssertUnwindSafe},
    path::Path,
    sync::atomic::{AtomicBool, Ordering},
    thread,
};

const FILE: &str = "crash.txt";

/// Every mistake is written down from now on. It does not have to end the
/// game: a few are expected, and what they spoil is done in another way.
pub fn listen() {
    static ANEW: AtomicBool = AtomicBool::new(true);
    let usual = panic::take_hook();
    panic::set_hook(Box::new(move |mistake| {
        usual(mistake);
        let who = thread::current();
        let line = format!("{}: {mistake}", who.name().unwrap_or("a thread"));
        let anew = ANEW.swap(false, Ordering::AcqRel);
        if let Ok(folder) = preferences::folder() {
            let _ = write(&folder, &line, anew);
        }
    }));
}

/// One mistake often leads to others, so what this run has written stays.
fn write(folder: &Path, line: &str, anew: bool) -> Result<()> {
    fs::create_dir_all(folder)?;
    let mut how = OpenOptions::new();
    how.create(true).write(true).truncate(anew).append(!anew);
    let mut file = how.open(folder.join(FILE))?;
    writeln!(file, "EnglandRPG {}, {line}", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}

/// Runs the game. A mistake that ends it is told like any other reason.
pub fn watch(play: impl FnOnce() -> Result<()>) -> Result<()> {
    panic::catch_unwind(AssertUnwindSafe(play)).unwrap_or_else(|_| {
        let place = preferences::folder().map(|it| it.join(FILE).display().to_string());
        let place = place.unwrap_or_else(|_| FILE.into());
        Err(anyhow!(
            "The game had to stop because of a mistake in it. The village is saved every few minutes, so little is lost. What went wrong is written in {place}"
        ))
    })
}

#[test]
fn a_mistake_in_the_game_is_written_down_and_told_in_plain_words() -> Result<()> {
    let told = watch(|| panic!("index out of bounds")).unwrap_err();
    let told = format!("{told:#}");
    assert!(told.contains("saved every few minutes") && told.contains(FILE));
    assert!(!told.contains("bounds"));
    let own = watch(|| Err(anyhow!("no card"))).unwrap_err();
    assert_eq!(own.to_string(), "no card");

    let folder = std::env::temp_dir().join(format!("englandrpg-crash-{}", std::process::id()));
    write(&folder, "of the last run", true)?;
    write(&folder, "the first", true)?;
    write(&folder, "what came of it", false)?;
    let text = fs::read_to_string(folder.join(FILE))?;
    fs::remove_dir_all(&folder)?;
    let ends: Vec<_> = text.lines().map(|line| line.rsplit(", ").next()).collect();
    assert_eq!(ends, [Some("the first"), Some("what came of it")]);
    Ok(())
}
