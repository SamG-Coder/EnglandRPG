//! Wounds at chosen frames, seen from close by. `ENGLANDRPG_FLESH_REVIEW`
//! names a JSON case for the ordinary fight review. See tools/combat/wounds.py.
use super::*;
use crate::combat::{Event, View};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Case {
    pub frames: u32,
    /// Also perform the five swings of the standard review.
    pub fight: bool,
    events: Vec<(u32, Event)>,
    views: Vec<(u32, View)>,
    save: Vec<u32>,
}

impl Case {
    pub fn read() -> Result<Option<Self>> {
        std::env::var_os("ENGLANDRPG_FLESH_REVIEW")
            .map(|path| Ok(serde_json::from_reader(File::open(path)?)?))
            .transpose()
    }

    pub fn saves(&self, frame: u32) -> bool {
        self.save.contains(&frame)
    }

    pub fn prepare(&self, live: &mut Live, frame: u32) {
        let duel = &mut live.bout.as_mut().unwrap().duel;
        duel.steady();
        for (_, event) in self.events.iter().filter(|e| e.0 == frame) {
            duel.injure(event);
        }
        for (_, view) in self.views.iter().filter(|v| v.0 == frame) {
            duel.watch(view);
            live.renderer.cut();
        }
    }
}
