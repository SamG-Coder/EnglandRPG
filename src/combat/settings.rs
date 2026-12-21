//! Session-local controls used by the room, replay and Village.
use super::{Duel, Fighter};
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

    /// Begin an encounter already holding the sword as hard as allowed.
    pub(super) fn ready(self, f: &mut Fighter) {
        self.configure(f);
        f.muscles.hand.start(f.grip);
    }
}

/// The pause menu reads and replaces both men between two simulation steps.
/// A restart keeps them. Nothing here is written to the player's profile.
impl Duel {
    pub(crate) fn settings(&self) -> [Settings; 2] {
        self.settings
    }

    /// Only the available strength changes. Position, momentum, wounds and
    /// a sword already lost stay as they are until the encounter restarts.
    pub(crate) fn configure(&mut self, settings: [Settings; 2]) {
        self.settings = settings;
        for (s, f) in settings.into_iter().zip(&mut self.fighters) {
            s.configure(f);
        }
    }

    pub(crate) fn dropped(&self) -> [bool; 2] {
        self.fighters.each_ref().map(|f| !f.sword.held())
    }

    pub(crate) fn fallen(&self) -> [bool; 2] {
        self.fighters.each_ref().map(|f| f.response.down())
    }
}

#[cfg(test)]
mod tests {
    use super::{super::tests::fitted, *};
    use crate::{
        footing::{EYE, Footing},
        people::Locomotion,
    };
    use glam::{Vec2, Vec3};

    /// Three seconds. The player swings while the opponent closes in.
    struct Bout {
        duel: Duel,
        floor: Footing,
        gait: Locomotion,
        eye: Vec3,
        frame: u32,
    }

    impl Bout {
        const DT: f32 = 1. / 60.;
        fn restart(&mut self) {
            self.eye = Vec3::Z * EYE;
            self.duel.reset(self.eye, Vec3::NEG_Y, &self.floor).unwrap();
            self.gait = Locomotion::new(Vec3::ZERO, 0.);
            self.frame = 0;
        }
        fn run(&mut self, frames: u32) {
            for i in self.frame..self.frame + frames {
                let t = i % 75;
                match t {
                    16 => self.duel.press(true),
                    36 => self.duel.press(false),
                    _ => {}
                }
                if (16..36).contains(&t) {
                    self.duel.drag(Vec2::new(-7., -1.));
                }
                let (dt, duel) = (Self::DT, &mut self.duel);
                self.gait.face(Vec2::NEG_Y);
                let speed = if (40..70).contains(&i) { 1.6 } else { 0. };
                let next = self.eye - Vec3::Y * speed * dt;
                self.eye = duel.constrain(&self.floor, self.eye, next, dt);
                let walk = duel.fighters[0].walk.clone();
                let at = self.eye - Vec3::Z * EYE;
                let live = self.gait.step(&walk, at, dt, |_| 0.).frame;
                duel.advance(&self.floor, live, self.eye, dt);
            }
            self.frame += frames;
        }
        /// Bodies and swords only. The full record repeats the strengths.
        fn poses(&self) -> Vec<serde_json::Value> {
            let mut out = Vec::new();
            self.duel.export_poses(&mut out).unwrap();
            let men: Vec<serde_json::Value> = serde_json::from_slice(&out).unwrap();
            men.iter()
                .map(|m| serde_json::json!([m["root"], m["facing"], m["joints"], m["hilt"]]))
                .collect()
        }
    }

    fn bout() -> Bout {
        let (duel, floor) = fitted();
        let mut b = Bout {
            duel,
            floor,
            gait: Locomotion::new(Vec3::ZERO, 0.),
            eye: Vec3::ZERO,
            frame: 0,
        };
        b.restart();
        b
    }

    fn weaken(i: usize) -> (&'static str, Settings) {
        let mut s = Settings::default();
        let name = match i {
            0 => (s.grip = 0, "grip").1,
            1 => (s.wrist = 0, "wrist").1,
            2 => (s.elbow = 0, "elbow").1,
            3 => (s.shoulder = 0, "shoulder").1,
            4 => (s.legs[0] = 0, "lead leg").1,
            5 => (s.legs[1] = 0, "rear leg").1,
            6 => (s.traction = 0, "traction").1,
            _ => {
                s.fingers[i - 7] = 0;
                ["index", "middle", "ring", "little", "thumb"][i - 7]
            }
        };
        (name, s)
    }

    #[test]
    #[ignore = "two fitted adult residents and their local anatomy fields"]
    fn each_strength_changes_the_live_fight_of_its_own_man() {
        let mut b = bout();
        b.run(180);
        let usual = b.poses();
        b.restart();
        b.run(180);
        assert_eq!(b.poses(), usual, "the reference must repeat");
        for man in 0..2 {
            for i in 0..12 {
                let (name, weak) = weaken(i);
                let mut pair = <[Settings; 2]>::default();
                pair[man] = weak;
                b.duel.configure(Default::default());
                b.restart();
                b.run(60);
                b.duel.configure(pair);
                for (j, f) in b.duel.fighters.iter().enumerate() {
                    let full = f.grip == 1.
                        && f.muscles.strength == [1.; 7]
                        && f.muscles.hand.drive == [1.; 5]
                        && f.legs == [1.; 2]
                        && f.traction == 1.;
                    assert_eq!(full, j != man, "{name} reached the wrong man");
                }
                b.run(120);
                assert_ne!(b.poses()[man], usual[man], "{name} did nothing");
                println!(
                    "{} {name:9} dropped {:?} fallen {:?}",
                    ["player  ", "opponent"][man],
                    b.duel.dropped(),
                    b.duel.fallen()
                );
                if matches!(name, "grip" | "thumb") {
                    assert!(b.duel.dropped()[man], "{name} at 0 must drop the sword");
                }
            }
        }
    }

    #[test]
    #[ignore = "two fitted adult residents and their local anatomy fields"]
    fn lost_sword_returns_only_on_restart_and_settings_survive_it() {
        let mut b = bout();
        b.run(10);
        for man in 0..2 {
            let mut pair = <[Settings; 2]>::default();
            pair[man] = weaken(0).1;
            b.duel.configure(pair);
            b.run(30);
            assert!(b.duel.dropped()[man] && !b.duel.dropped()[1 - man]);
            // Strength alone cannot put the sword back in his hand.
            b.duel.configure(Default::default());
            b.run(30);
            assert!(b.duel.dropped()[man]);
            b.restart();
            b.run(10);
            assert_eq!(b.duel.dropped(), [false; 2]);
        }
        let weak = weaken(1).1;
        let pair = [Settings::default(), weak];
        b.duel.configure(pair);
        b.restart();
        assert_eq!(b.duel.settings(), pair);
        assert_eq!(b.duel.fighters[1].muscles.strength[5..], [0.; 2]);
        assert_eq!(b.duel.fighters[0].muscles.strength, [1.; 7]);
    }

    #[test]
    #[ignore = "two fitted adult residents and their local anatomy fields"]
    fn values_restored_before_resuming_leave_no_trace() {
        let mut b = bout();
        b.run(120);
        let usual = b.poses();
        b.restart();
        b.run(47);
        for i in 0..12 {
            b.duel.configure([weaken(i).1; 2]);
        }
        b.duel.configure(Default::default());
        b.run(73);
        assert_eq!(b.poses(), usual);
    }
}
