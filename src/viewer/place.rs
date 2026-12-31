//! Where the window was when he left it, so that it opens there again.
use super::preferences::{self, Preferences};
use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use std::fs;
use winit::{
    dpi::{PhysicalPosition, PhysicalSize},
    event_loop::ActiveEventLoop,
    window::{Window, WindowAttributes},
};

const FILE: &str = "window.json";

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub(crate) struct Place {
    maximised: bool,
    at: [i32; 2],
    size: [u32; 2],
}

impl Place {
    fn load() -> Option<Self> {
        let text = fs::read(preferences::folder().ok()?.join(FILE)).ok()?;
        serde_json::from_slice(&text).ok()
    }

    /// Some of the title bar can still be reached there.
    fn is_on(self, [x, y]: [i32; 2], [w, h]: [u32; 2]) -> bool {
        let middle = self.at[0] + self.size[0] as i32 / 2;
        (x..x + w as i32).contains(&middle) && (y - 20..y + h as i32 - 60).contains(&self.at[1])
    }

    fn is_sound(self) -> bool {
        (self.size.iter()).all(|n| (200..=16384).contains(n))
    }
}

/// The first time it is as large as it can be, and later as he left it.
pub(crate) fn open(look: WindowAttributes, el: &ActiveEventLoop) -> WindowAttributes {
    let Some(place) = Place::load().filter(|it| it.is_sound()) else {
        return look.with_maximized(true);
    };
    let look = look
        .with_inner_size(PhysicalSize::new(place.size[0], place.size[1]))
        .with_maximized(place.maximised);
    let there = el.available_monitors().any(|m| {
        let (at, size) = (m.position(), m.size());
        place.is_on([at.x, at.y], [size.width, size.height])
    });
    if there {
        look.with_position(PhysicalPosition::new(place.at[0], place.at[1]))
    } else {
        look
    }
}

pub(crate) fn keep(window: &Window) -> Result<()> {
    let full = window.fullscreen().is_some();
    // His settings have nothing to do with where the window was.
    if let Ok(Some(mut video)) = Preferences::load()
        && video.fullscreen != full
    {
        video.fullscreen = full;
        video.save()?;
    }
    if full || window.is_minimized() == Some(true) {
        return Ok(());
    }
    let (at, size) = (window.outer_position()?, window.inner_size());
    let now = Place {
        maximised: window.is_maximized(),
        at: [at.x, at.y],
        size: [size.width, size.height],
    };
    // A window that fills the desktop goes back to where it was before.
    let old = Place::load().filter(|it| it.is_sound());
    let kept = match old {
        Some(old) if now.maximised => Place {
            maximised: true,
            ..old
        },
        None if now.maximised => Place {
            size: now.size.map(|n| n * 3 / 4),
            at: [at.x.max(0) + 80, at.y.max(0) + 60],
            ..now
        },
        _ => now,
    };
    let folder = preferences::folder()?;
    fs::create_dir_all(&folder)?;
    fs::write(folder.join(FILE), serde_json::to_vec(&kept)?).context("keeping the window")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_window_whose_screen_is_gone_opens_on_another() {
        let place = Place {
            maximised: false,
            at: [2700, 100],
            size: [1600, 900],
        };
        assert!(place.is_on([2560, 0], [2560, 1440]));
        assert!(!place.is_on([0, 0], [2560, 1440]));
    }
}
