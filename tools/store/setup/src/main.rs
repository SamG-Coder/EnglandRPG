//! Unpacks the game with a double click: the folder `package` beside this
//! program becomes the folder `EnglandRPG`. What is there already and whole is
//! left alone, so it goes on where it was stopped, and mends what is damaged.
//! tools/store/blocks.py describes the package.
#![cfg_attr(windows, windows_subsystem = "windows")]

mod store;
mod window;

use anyhow::{Context, Result};
use std::{env, path::PathBuf};
use store::Package;
use window::{Progress, free, say};

const GAME: &str = "EnglandRPG";

/// Where the game lies in the end, or nothing if somebody stopped it.
fn run(named: &[PathBuf]) -> Result<Option<PathBuf>> {
    let here = env::current_exe()?;
    let here = here.parent().context("no folder")?;
    let from = named
        .first()
        .cloned()
        .unwrap_or_else(|| here.join("package"));
    let to = named.get(1).cloned().unwrap_or_else(|| here.join(GAME));
    let package = Package::open(&from)?;
    std::fs::create_dir_all(&to)?;
    let window = Progress::open("EnglandRPG", named.is_empty())?;
    window.line("Looking at what is there already");
    let missing = package.missing(&to);
    let bytes: u64 = missing.iter().map(|file| file.size).sum();
    let room = free(&to)?;
    anyhow::ensure!(
        room > bytes + (1 << 30),
        "This drive has {} GB free. The game needs {} GB.",
        room >> 30,
        (bytes >> 30) + 2
    );
    let whole = package.unpack(&missing, &to, |name, done| {
        window.line(name);
        window.show(done, bytes.max(1));
        !window.stopped()
    })?;
    Ok(whole.then(|| to.join("EnglandRPG.exe")))
}

fn main() {
    // With folders named it runs for a script, which looks at the exit code.
    let named: Vec<PathBuf> = env::args_os().skip(1).map(PathBuf::from).collect();
    let quiet = !named.is_empty();
    match run(&named) {
        Ok(Some(game)) if !quiet => say(
            &format!("The game is ready. Start it here:\n\n{}", game.display()),
            false,
        ),
        Ok(Some(_)) => {}
        Ok(None) => std::process::exit(2),
        Err(reason) => {
            if quiet {
                let _ = std::fs::write("setup-error.txt", format!("{reason:#}"));
            } else {
                say(&format!("{reason:#}"), true);
            }
            std::process::exit(1)
        }
    }
}
