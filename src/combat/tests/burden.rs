//! The weight of a harness in his legs, his balance and his breath.
use super::*;

/// Aketon, mail shirt and bascinet.
const HARNESS: Burden = Burden {
    trunk: 12.8,
    head: 3.5,
};

/// One step of the fight, with this wish to move and the front that way.
fn go(duel: &mut Duel, floor: &Footing, gait: &mut Locomotion, eye: &mut Vec3, wish: Vec2) {
    *eye = duel.constrain(floor, *eye, *eye + (wish * STEP).extend(0.), STEP);
    let walk = duel.walk(0);
    let frame = gait.step(&walk, *eye - Vec3::Z * EYE, STEP, |_| 0.).frame;
    duel.step(floor, frame, *eye, STEP);
    assert!(
        !duel.down(),
        "he fell: {:?}",
        duel.fighters[0].support.gauge
    );
}

/// He stands at `y`, with the other man out of reach behind him.
fn ready(burden: Burden, y: f32) -> (Duel, Footing, Locomotion, Vec3) {
    let (mut duel, floor) = mannequins();
    let feet = Vec3::Y * y;
    let eye = feet + Vec3::Z * EYE;
    duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
    duel.dress(&[0; 2], &[burden; 2]);
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let frame = gait.step(&duel.walk(0), feet, 0., |_| 0.).frame;
    duel.step(&floor, frame, eye, 0.);
    (duel, floor, gait, eye)
}

/// Metres that he runs in the first half second and in the two after that,
/// and that he still slides on when he stops.
fn run(burden: Burden) -> [f32; 3] {
    let (mut duel, floor, mut gait, mut eye) = ready(burden, -4.5);
    gait.face(Vec2::Y);
    let mut leg = |duel: &mut Duel, seconds: f32, wish: Vec2| {
        let from = eye;
        for _ in 0..(seconds / STEP) as usize {
            go(duel, &floor, &mut gait, &mut eye, wish);
        }
        eye.distance(from)
    };
    let away = Vec2::Y * 4.;
    [(0.5, away), (2., away), (1., Vec2::ZERO)].map(|(time, wish)| leg(&mut duel, time, wish))
}

#[test]
fn combat_a_man_in_harness_starts_later_and_runs_nearly_as_fast() {
    let (bare, harness) = (run(Burden::default()), run(HARNESS));
    let share = |i: usize| harness[i] / bare[i];
    println!(
        "start {:.3}, run {:.3}, stop {:.3}",
        share(0),
        share(1),
        share(2)
    );
    assert!((0.85..0.97).contains(&share(1)));
    assert!(share(0) < share(1) && share(0) > 0.7);
}

/// How tired he is after a few seconds of cuts, and after a rest.
fn fight(burden: Burden) -> [f32; 2] {
    let (mut duel, floor, mut gait, mut eye) = ready(burden, 4.);
    duel.rival.eye = Vec3::new(0., -4., EYE);
    for i in 0..480 {
        match i % 120 {
            0 => duel.press(true),
            1..=40 => _ = duel.drag(Vec2::new(-7., -7.)),
            41 => duel.press(false),
            _ => {}
        }
        go(&mut duel, &floor, &mut gait, &mut eye, Vec2::ZERO);
    }
    let tired = duel.fighters[0].stroke.fatigue;
    assert!(duel.fighters[0].swings >= 3);
    for _ in 0..90 {
        go(&mut duel, &floor, &mut gait, &mut eye, Vec2::ZERO);
    }
    [tired, duel.fighters[0].stroke.fatigue]
}

#[test]
fn combat_a_harness_takes_his_breath_and_gives_him_weight() {
    let (bare, harness) = (fight(Burden::default()), fight(HARNESS));
    println!("tired {bare:?} without and {harness:?} with a harness");
    assert!(harness[0] > 1.15 * bare[0] && harness[0] <= 1.);
    assert!(harness[1] > bare[1]);
    // The same push moves him less.
    let pushed = |burden| {
        let (mut duel, floor, mut gait, mut eye) = ready(burden, 0.);
        duel.fighters[0].support.knock(Vec3::X * 20., burden);
        go(&mut duel, &floor, &mut gait, &mut eye, Vec2::ZERO);
        eye.x
    };
    let (light, heavy) = (pushed(Burden::default()), pushed(HARNESS));
    assert!((0.7..0.95).contains(&(heavy / light)), "{light} {heavy}");
}
