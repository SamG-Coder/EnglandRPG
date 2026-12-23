//! Boots, balance and the other man's manners, with no blow struck.
use super::*;

/// Walk about on guard by the keys, as a player does, until the time is up
/// or somebody is hurt. Returns how far each man's hips sank at most.
fn wander(duel: &mut Duel, floor: &Footing, seed: u32, seconds: f32, engaged: bool) -> [f32; 2] {
    let mut seed = seed.wrapping_mul(2654435761).wrapping_add(97);
    let mut chance = move || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / 16777216.
    };
    let mut eye = Vec3::Z * EYE;
    duel.reset(eye, Vec3::NEG_Y, floor).unwrap();
    duel.rival.rouse(engaged);
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    let (mut v, mut keys, mut left) = (Vec2::ZERO, Vec2::ZERO, 0.);
    let mut stand = [0.; 2];
    let mut sunk = [0f32; 2];
    for i in 0..(seconds / STEP) as usize {
        let dt = if i == 0 { 0. } else { STEP };
        let forward = (duel.rival.eye - eye).truncate().normalize_or(Vec2::NEG_Y);
        gait.face(forward);
        if left <= 0. {
            left = 0.12 + 0.8 * chance();
            let key = |c: f32| (c * 3.).floor() - 1.;
            keys = Vec2::new(key(chance()), key(chance())).normalize_or_zero();
        }
        left -= dt;
        v = v.move_towards(keys.rotate(forward) * 1.85, 28. * dt);
        eye = duel.constrain(floor, eye, eye + (v * dt).extend(0.), dt);
        let frame = gait
            .step(&duel.fighters[0].walk, eye - Vec3::Z * EYE, dt, |_| 0.)
            .frame;
        duel.step(floor, frame, eye, dt);
        if duel.fighters.iter().any(|f| f.response.wounds > 0) {
            break;
        }
        for (k, man) in duel.fighters.iter().enumerate() {
            let hips = man.last.as_ref().unwrap().joint(0).point(Vec3::Z * 0.9).z;
            if i == 0 {
                stand[k] = hips;
            }
            sunk[k] = sunk[k].max(stand[k] - hips);
            assert!(
                !man.response.down(),
                "man {k} fell unhurt after {:.2} s of walk {seed}: {:?}",
                i as f32 * STEP,
                man.support.gauge.overbalance_s
            );
        }
    }
    sunk
}

#[test]
fn combat_walking_about_fells_nobody() {
    let (mut duel, floor) = mannequins();
    duel.skill(0.);
    let mut worst = 0f32;
    for seed in 0..12 {
        // Some of the time both wear a harness.
        let trunk = [0., 0., 20.][seed as usize % 3];
        let burden = Burden {
            trunk,
            head: 0.2 * trunk,
        };
        duel.dress(&[0; 2], &[burden; 2]);
        for engaged in [false, true] {
            let sunk = wander(&mut duel, &floor, seed, 10., engaged);
            worst = worst.max(sunk[0]).max(sunk[1]);
        }
    }
    assert!(worst < 0.16, "hips sank {worst:.2} m");
}

/// Run a fight with the player standing still until `done`, for at most
/// `seconds`.
fn stand(
    duel: &mut Duel,
    floor: &Footing,
    seconds: f32,
    mut done: impl FnMut(&mut Duel, usize) -> bool,
) -> bool {
    let mut gait = Locomotion::new(Vec3::ZERO, 0.);
    gait.face(Vec2::NEG_Y);
    (0..(seconds / STEP) as usize).any(|i| {
        let dt = if i == 0 { 0. } else { STEP };
        let walk = duel.fighters[0].walk.clone();
        let frame = gait.step(&walk, Vec3::ZERO, dt, |_| 0.).frame;
        duel.step(floor, frame, Vec3::Z * EYE, dt);
        done(duel, i)
    })
}

/// A touch too light to stop his stroke must not leave him rooted with his
/// arm drawn back.
#[test]
fn combat_a_light_touch_does_not_freeze_the_other_man() {
    let (mut duel, floor) = mannequins();
    duel.skill(0.);
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
    duel.rival.rouse(true);
    let mut touched = None;
    let struck = stand(&mut duel, &floor, 12., |duel, i| {
        let rival = &mut duel.fighters[1];
        match touched {
            None if rival.stroke.aiming() => {
                rival.response.jolt(Vec3::Y, 2.);
                touched = Some(rival.swings);
            }
            Some(before) => return rival.swings > before,
            _ => {}
        }
        i > 100_000
    });
    assert!(touched.is_some() && struck);
}

/// Between two strokes he waits a step out of reach. He still comes in near
/// enough for his cuts to land.
#[test]
fn combat_he_waits_out_of_reach_and_steps_in_to_cut() {
    let (mut duel, floor) = mannequins();
    duel.skill(0.);
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
    duel.rival.rouse(true);
    let (mut idle, mut near) = (vec![], f32::MAX);
    let struck = stand(&mut duel, &floor, 20., |duel, _| {
        let distance = duel.rival.eye.truncate().length();
        let stroke = &duel.fighters[1].stroke;
        if stroke.attacking() {
            near = near.min(distance);
        } else if !stroke.aiming() {
            idle.push(distance);
        }
        duel.fighters[0].response.wounds > 2
    });
    idle.sort_by(f32::total_cmp);
    let middle = idle[idle.len() / 2];
    println!("waits at {middle:.2} m, strikes from {near:.2} m, struck {struck}");
    // With his step forward the blade reaches as far as 1.6 metres.
    assert!((1.8..2.2).contains(&middle), "waits at {middle:.2} m");
    assert!(struck && near < 1.4, "came as near as {near:.2} m");
}

/// Without a sword he keeps away. He does not trail after the man who has
/// one, and a wall behind him does not trip him up.
#[test]
fn combat_a_man_without_a_sword_only_keeps_away() {
    let (mut duel, floor) = mannequins();
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
    duel.rival.rouse(true);
    stand(&mut duel, &floor, 0.5, |_, _| false);
    duel.fighters[1].sword.gauge.released = true;
    duel.rival.eye = Vec3::new(0., -7.7, EYE);
    let mut near = f32::MAX;
    stand(&mut duel, &floor, 6., |duel, _| {
        near = near.min(duel.rival.eye.truncate().length());
        assert!(!duel.fighters[1].response.down());
        false
    });
    assert!(near > 7.5, "came as near as {near}");
}
