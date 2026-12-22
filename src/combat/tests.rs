mod calibration;
use super::*;
use crate::{footing::EYE, people::Locomotion};
use std::{env, fs::File, io::BufWriter, path::PathBuf};

fn fitted() -> (Duel, Footing) {
    let floor = Footing::level([Vec2::splat(-8.), Vec2::splat(8.)], Vec2::ZERO).unwrap();
    let fighters = ["ENGLANDRPG_PLAYER", "ENGLANDRPG_OPPONENT"].map(|key| {
        let path = PathBuf::from(
            env::var_os(key).unwrap_or_else(|| panic!("set {key} to a fitted resident.json")),
        );
        let v: serde_json::Value = serde_json::from_reader(File::open(&path).unwrap()).unwrap();
        let walk: Walk = serde_json::from_value(v["motion"].clone()).unwrap();
        Fighter::load(Arc::new(walk), &path).unwrap()
    });
    let duel = Duel {
        fighters,
        settings: Settings::default(),
        slots: Default::default(),
        drops: vec![],
        effects: Default::default(),
        flesh: Default::default(),
        rival: opponent::Opponent::new(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap(),
        previous: None,
        elapsed: 0.,
        cue: ("", 0.),
        history: Default::default(),
    };
    (duel, floor)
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
            duel.settings.grip = grip;
            duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
            let mut gait = Locomotion::new(Vec3::ZERO, 0.);
            gait.face(Vec2::NEG_Y);
            let dt = 1. / 60.;
            for i in 0..125 {
                if i == 16 {
                    duel.press(true);
                }
                if (16..36).contains(&i) {
                    duel.drag(dir);
                }
                if i == 36 {
                    duel.press(false);
                }
                let frame = gait
                    .step(&duel.fighters[0].walk, Vec3::ZERO, dt, |_| 0.)
                    .frame;
                duel.advance(&floor, frame, eye, dt);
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

#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn showroom_replay() {
    let (mut duel, floor) = fitted();
    let dir = env::var_os("ENGLANDRPG_ARM_DUMP").map(PathBuf::from);
    if let Some(dir) = &dir {
        std::fs::create_dir_all(dir).unwrap();
    }
    for (hz, grip) in [(60, 100), (60, 25), (30, 100), (120, 100), (90, 100)] {
        let mut eye = Vec3::Z * EYE;
        let mut gait = Locomotion::new(Vec3::ZERO, 0.);
        duel.settings.grip = grip;
        duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
        let dt = 1. / hz as f32;
        let name = format!("pair-{hz}-{grip}");
        let mut output = dir
            .as_ref()
            .filter(|_| hz == 60)
            .map(|p| BufWriter::new(File::create(p.join(format!("{name}.ndjson"))).unwrap()));
        let mut dropped = None;
        let mut peak = 0f32;
        let mut slip = 0f32;
        let mut cpu = std::time::Duration::ZERO;
        for frame in 0..6 * hz {
            let i = frame * 60 / hz;
            let prev = if frame == 0 {
                -1
            } else {
                (frame - 1) * 60 / hz
            };
            let before = std::time::Instant::now();
            for k in prev + 1..=i {
                for (start, x, y) in [
                    (16, -7., -1.),
                    (94, -8., -3.),
                    (155, 5., -7.),
                    (224, 2., 8.),
                    (287, -7., -5.),
                ] {
                    if k == start {
                        duel.press(true);
                    }
                    if (start..start + 20).contains(&k) {
                        duel.drag(Vec2::new(x, y));
                    }
                    if k == start + 20 {
                        duel.press(false);
                    }
                }
                if k == 192 {
                    duel.cover(true);
                }
                if k == 218 {
                    duel.cover(false);
                }
            }
            gait.face(Vec2::NEG_Y);
            let speed = if (72..=96).contains(&i) { 1.85 } else { 0. };
            eye = duel.constrain(&floor, eye, eye - Vec3::Y * speed * dt, dt);
            let frame = gait
                .step(&duel.fighters[0].walk, eye - Vec3::Z * EYE, dt, |_| 0.)
                .frame;
            duel.advance(&floor, frame, eye, dt);
            cpu += before.elapsed();
            let player = &duel.fighters[0];
            let g = &player.sword.gauge;
            if !player.sword.held() {
                dropped.get_or_insert(i);
            } else {
                slip = slip.max(g.slip_mm);
                peak = peak.max(g.speed);
            }
            assert!(
                duel.fighters
                    .iter()
                    .all(|actor| actor.sword.transform().is_finite()
                        && actor.muscles.angle.iter().all(|a| a.is_finite()))
            );
            if let Some(o) = &mut output {
                duel.export_poses(o).unwrap();
            }
        }
        let p = &duel.fighters[0];
        let r = &duel.fighters[1];
        println!(
            "{name} dropped {dropped:?} speed {peak:.2} slip {slip:.1} hits {}/{} swings {}/{} states {:?} {:?} avg {:.0} us",
            p.contacts,
            r.contacts,
            p.swings,
            r.swings,
            p.response.state,
            r.response.state,
            cpu.as_secs_f32() * 1e6 / (6 * hz) as f32
        );
        if let Some(path) = &dir {
            std::fs::write(path.join(format!("{name}.json")), duel.report().to_string()).unwrap();
        }
    }
}
