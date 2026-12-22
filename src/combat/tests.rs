mod blows;
mod calibration;
mod footwork;
mod limbs;
mod strokes;
use super::*;
use crate::{footing::EYE, people::Locomotion};
use std::{env, fs::File, path::PathBuf};

/// Two men facing each other on a level floor, without a scene to draw.
fn stage(fighters: [Fighter; 2]) -> (Duel, Footing) {
    let floor = Footing::level([Vec2::splat(-8.), Vec2::splat(8.)], Vec2::ZERO).unwrap();
    let duel = Duel {
        fighters,
        settings: Default::default(),
        slots: Default::default(),
        drops: vec![],
        effects: Default::default(),
        rival: opponent::Opponent::new(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap(),
        bind: Default::default(),
        near: Default::default(),
        steps: 0,
        cue: ("", 0.),
        history: Default::default(),
    };
    (duel, floor)
}

pub(crate) fn fitted() -> (Duel, Footing) {
    stage(["ENGLANDRPG_PLAYER", "ENGLANDRPG_OPPONENT"].map(|key| {
        let path = PathBuf::from(
            env::var_os(key).unwrap_or_else(|| panic!("set {key} to a fitted resident.json")),
        );
        let v: serde_json::Value = serde_json::from_reader(File::open(&path).unwrap()).unwrap();
        let walk: Walk = serde_json::from_value(v["motion"].clone()).unwrap();
        Fighter::load(Arc::new(walk), &path).unwrap()
    }))
}

/// Rounded shells in place of the local fitted men.
pub(crate) fn mannequins() -> (Duel, Footing) {
    stage([0.015, -0.035].map(|stature| {
        let walk = Arc::new(crate::people::tests::level(stature));
        let anatomy = anatomy::tests::mannequin(&walk);
        Fighter::new(walk, anatomy)
    }))
}

impl Duel {
    pub(crate) fn walk(&self, i: usize) -> Arc<Walk> {
        self.fighters[i].walk.clone()
    }

    /// Nought never sees a stroke coming.
    pub(crate) fn skill(&mut self, skill: f32) {
        self.rival.skill = skill;
    }

    pub(crate) fn grip(&mut self, percent: u8) {
        self.settings[0].grip = percent;
    }

    /// Swings, contacts and whether each man still stands.
    pub(crate) fn tally(&self) -> [(u32, u32, bool); 2] {
        self.fighters
            .each_ref()
            .map(|f| (f.swings, f.contacts, !f.response.down()))
    }

    /// Joints and blade stay finite, and the peak of the player's grip.
    pub(crate) fn sound(&self) -> [f32; 2] {
        assert!(self.fighters.iter().all(|f| {
            f.sword.transform().is_finite() && f.muscles.angle.iter().all(|a| a.is_finite())
        }));
        let g = &self.fighters[0].sword.gauge;
        [g.speed, g.slip_mm]
    }
}

#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn free_sword_trials() {
    let (mut duel, floor) = fitted();
    let mut releases = 0;
    let mut struck = 0;
    let mut drops_with_cut = 0;
    let mut misses = 0;
    for degrees in (0..360).step_by(15) {
        let dir = Vec2::from_angle((degrees as f32).to_radians()) * 7.;
        for grip in [0, 10, 20, 25, 30, 35, 40, 45, 50, 55, 65, 80, 100] {
            let eye = Vec3::Z * EYE;
            duel.settings[0].grip = grip;
            duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
            let mut gait = Locomotion::new(Vec3::ZERO, 0.);
            gait.face(Vec2::NEG_Y);
            for (i, dt) in [0.].into_iter().chain([STEP; 250]).enumerate() {
                if i == 33 {
                    duel.press(true);
                }
                if i % 2 == 1 && (33..73).contains(&i) {
                    duel.drag(dir);
                }
                if i == 73 {
                    duel.press(false);
                }
                let frame = gait
                    .step(&duel.fighters[0].walk, Vec3::ZERO, dt, |_| 0.)
                    .frame;
                duel.step(&floor, frame, eye, dt);
            }
            if duel.fighters[0].sword.held() {
                continue;
            }
            releases += 1;
            let self_contact = duel
                .history
                .iter()
                .find(|e| e["kind"] == "contact" && e["by"] == 0 && e["target"] == 0);
            if let Some(hit) = self_contact {
                if struck < 5 {
                    println!("self contact at {degrees} {grip}% {hit}");
                }
                assert_eq!(hit["loose"], true);
                struck += 1;
                drops_with_cut += usize::from(hit["cut"] == true);
            } else if duel.fighters[0].response.wounds == 0 {
                misses += 1;
            }
        }
    }
    println!("releases {releases}, self contacts {struck}, cuts {drops_with_cut}, misses {misses}");
    assert!(misses > 0 && struck > drops_with_cut && drops_with_cut > 0);
    assert!(releases < 24 * 13);
}
