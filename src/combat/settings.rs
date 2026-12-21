//! Session-local controls used by the room, replay and Village.
use super::Fighter;
use anyhow::{Result, ensure};

#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize)]
pub(crate) struct Settings {
    pub grip: u8,
    pub shoulder: u8,
    pub elbow: u8,
    pub wrist: u8,
    pub fingers: [u8; 5],
    pub legs: [u8; 2],
    pub traction: u8,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            grip: 100,
            shoulder: 100,
            elbow: 100,
            wrist: 100,
            fingers: [100; 5],
            legs: [100; 2],
            traction: 100,
        }
    }
}

impl Settings {
    pub fn validate(&self, combat: bool) -> Result<()> {
        ensure!(
            combat || *self == Self::default(),
            "arm and support controls require two combatants"
        );
        ensure!(
            [
                self.grip,
                self.shoulder,
                self.elbow,
                self.wrist,
                self.traction
            ]
            .into_iter()
            .chain(self.fingers)
            .chain(self.legs)
            .all(|x| x <= 100),
            "physical capacities range from 0 to 100 percent"
        );
        Ok(())
    }

    pub(super) fn configure(self, f: &mut Fighter) {
        let scale = |n: u8| n as f32 / 100.;
        f.grip = scale(self.grip);
        let s = scale(self.shoulder);
        let e = scale(self.elbow);
        let w = scale(self.wrist);
        f.muscles.strength = [s, s, s, e, e, w, w];
        f.muscles.hand.drive = self.fingers.map(scale);
        f.legs = self.legs.map(scale);
        f.traction = scale(self.traction);
    }
}
