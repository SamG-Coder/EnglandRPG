//! One man strikes at the air from every guard and all round, as quickly as
//! anyone can ask for it. Another man would stand a metre away.
use super::*;

#[derive(Debug)]
struct Arrival {
    speed: f32,
    /// Share of the speed that the edge leads.
    edge: f32,
    /// How well it goes the way he meant, as he sees it.
    way: f32,
}

#[derive(Default, Debug)]
struct Trial {
    /// Furthest that the handle turned in his hand, in degrees.
    tilt: f32,
    /// Most of the blade inside his own body, in metres.
    own: f32,
    lost: bool,
    hit: Option<Arrival>,
}

/// Blade inside his own legs, trunk, head and free arm.
fn inside(man: &Fighter) -> f32 {
    let frame = man.last.as_ref().unwrap();
    let blade = man.sword.blade();
    let covered = |p: Vec3| {
        (0..5).chain(9..21).any(|j| {
            let place = frame.joint(j);
            let p = place.rotation.conjugate() * (p - place.offset);
            (man.anatomy.cell(p, j)).is_some_and(|(_, layers)| layers & !anatomy::CLOTH != 0)
        })
    };
    let step = 0.01;
    let count = (blade.base.distance(blade.tip) / step) as usize;
    let at = |i: usize| blade.base.lerp(blade.tip, i as f32 / count as f32);
    (0..=count).filter(|&i| covered(at(i))).count() as f32 * step
}

/// `guard` is a ward against a cut from there, 8 the closed guard and 9 the
/// open one. He lets go `wait` steps after he begins, and feels the `pain`
/// of an earlier wound.
fn strike(
    duel: &mut Duel,
    floor: &Footing,
    guard: usize,
    to: Vec2,
    wait: usize,
    pain: f32,
) -> Trial {
    let feet = Vec3::Y * 4.;
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, floor).unwrap();
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let from = Vec2::from_angle(guard as f32 * std::f32::consts::FRAC_PI_4);
    let mut trial = Trial::default();
    let mut last: Option<Blade> = None;
    for i in 0..50 + wait + 130 {
        duel.fighters[0].response.shock = pain;
        let hands = &mut duel.fighters[0].stroke;
        hands.measure(if guard == 9 { 4. } else { 1. }, 1.);
        match i {
            0..50 if guard < 8 => {
                hands.watch(Some(from), 1.);
                hands.cover(true);
            }
            50 => {
                hands.cover(false);
                assert!(hands.begin());
                hands.drag(to * 140.);
            }
            _ if i == 50 + wait => hands.release(),
            _ => {}
        }
        let dt = if i == 0 { 0. } else { STEP };
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, dt);
        let man = &duel.fighters[0];
        let gauge = &man.sword.gauge;
        if !man.sword.held() {
            trial.lost = true;
            return trial;
        }
        trial.tilt = trial.tilt.max(gauge.angle_deg);
        trial.own = trial.own.max(inside(man));
        let blade = man.sword.blade();
        if let Some(old) = last.replace(blade)
            && man.stroke.swinging()
            && trial.hit.is_none()
        {
            // The first part of the blade that meets an upright body.
            trial.hit = (0..60).find_map(|k| {
                let s = 1. - k as f32 / 59.;
                let q = blade.base.lerp(blade.tip, s);
                let v = (q - old.base.lerp(old.tip, s)) / STEP;
                let d = q - feet;
                let there = (d.truncate() + Vec2::Y).length() < 0.17 && (0.6..1.8).contains(&d.z);
                let v = v.reject_from_normalized((blade.tip - blade.base).normalize());
                (there && v.length() > 2.).then(|| Arrival {
                    speed: v.length(),
                    edge: v.normalize().dot(blade.edge).abs(),
                    way: Vec2::new(-v.x, v.z).normalize_or_zero().dot(to),
                })
            });
        }
    }
    assert_eq!(duel.fighters[0].swings, 1);
    trial
}

/// Both men strike from every guard and all round: man, guard, direction and
/// what came of it.
fn trials(
    stage: fn() -> (Duel, Footing),
    waits: &[usize],
    pain: f32,
) -> Vec<(usize, usize, usize, Trial)> {
    std::thread::scope(|s| {
        let threads: Vec<_> = (0..5)
            .map(|k| {
                s.spawn(move || {
                    let (mut duel, floor) = stage();
                    let mut rows = vec![];
                    for man in 0..2 {
                        for guard in [k, k + 5] {
                            for d in 0..16 {
                                let to = Vec2::from_angle(d as f32 * std::f32::consts::TAU / 16.);
                                for &wait in waits {
                                    let trial = strike(&mut duel, &floor, guard, to, wait, pain);
                                    rows.push((man, guard, d, trial));
                                }
                            }
                        }
                        duel.fighters.swap(0, 1);
                    }
                    rows
                })
            })
            .collect();
        threads
            .into_iter()
            .flat_map(|t| t.join().unwrap())
            .collect()
    })
}

/// Every stroke arrives, edge first and where he meant it to go. None of
/// them throws the sword or passes through its owner.
fn all_round(stage: fn() -> (Duel, Footing), waits: &[usize]) {
    let rows = trials(stage, waits, 0.);
    let mut faults = vec![];
    for d in 0..16 {
        let trials: Vec<_> = rows.iter().filter(|r| r.2 == d).collect();
        let hits: Vec<_> = trials.iter().filter_map(|r| r.3.hit.as_ref()).collect();
        let mean =
            |f: fn(&Arrival) -> f32| hits.iter().map(|h| f(h)).sum::<f32>() / hits.len() as f32;
        let (speed, edge, way) = (mean(|h| h.speed), mean(|h| h.edge), mean(|h| h.way));
        println!(
            "{:5.1} degrees: {} of {} arrive, {speed:4.1} m/s, edge {edge:.2}, way {way:.2}",
            d as f32 * 22.5,
            hits.len(),
            trials.len()
        );
        for (man, guard, _, trial) in trials.iter().filter(|r| r.3.lost || r.3.hit.is_none()) {
            println!("      man {man} from guard {guard}: {trial:?}");
        }
        let lost = trials.iter().any(|r| r.3.lost);
        if lost || hits.len() < trials.len() || speed < 6. || edge < 0.8 || way < 0.8 {
            faults.push(d);
        }
    }
    let most = |f: fn(&Trial) -> f32| {
        let of = |r: &&(usize, usize, usize, Trial)| f(&r.3);
        let r = (rows.iter())
            .max_by(|a, b| of(a).total_cmp(&of(b)))
            .unwrap();
        (f(&r.3), r.0, r.1, r.2)
    };
    let (tilt, own) = (most(|t| t.tilt), most(|t| t.own));
    println!("handle {tilt:.1?} degrees at most, own body {own:.2?} m (man, guard, direction)");
    assert!(faults.is_empty(), "directions {faults:?} arrive badly");
    assert!(tilt.0 < 44. && own.0 < 0.015);
}

#[test]
fn combat_strokes_arrive_and_spare_their_owner() {
    all_round(mannequins, &[14]);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_strokes_arrive_and_spare_their_owner() {
    all_round(fitted, &[14, 34, 58]);
}

/// A hurt man strikes more slowly. He does not throw his sword away.
fn in_pain(stage: fn() -> (Duel, Footing), waits: &[usize]) {
    let mut pace = f32::MAX;
    for (pain, most) in [(0.22, 0.), (0.5, 0.01), (1., 0.03)] {
        let rows = trials(stage, waits, pain);
        let lost: Vec<_> = (rows.iter())
            .filter(|r| r.3.lost)
            .map(|r| (r.0, r.1, r.2))
            .collect();
        let hits: Vec<_> = rows.iter().filter_map(|r| r.3.hit.as_ref()).collect();
        let speed = hits.iter().map(|h| h.speed).sum::<f32>() / hits.len() as f32;
        println!(
            "pain {pain}: {} of {} arrive at {speed:.1} m/s, sword lost in {lost:?}",
            hits.len(),
            rows.len()
        );
        assert!(hits.len() * 20 > rows.len() * 19);
        assert!(lost.len() as f32 <= most * rows.len() as f32);
        assert!(speed < pace && speed > 5.);
        pace = speed;
    }
}

#[test]
fn combat_a_hurt_man_strikes_more_slowly() {
    in_pain(mannequins, &[14]);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_hurt_men_strike_more_slowly() {
    in_pain(fitted, &[14, 34, 58]);
}

/// Degrees between his forearm and the back of his hand. Nought is straight.
fn bend(man: &Fighter) -> f32 {
    let frame = man.last.as_ref().unwrap();
    let h = man.walk.stature;
    let elbow = Vec3::new(-0.220, 0.016, 1.111 + 0.674 * h);
    let wrist = Vec3::new(-0.246, -0.041, 0.854 + 0.478 * h);
    let knuckle = wrist + Vec3::new(-0.0166, 0.0093, -0.1038);
    let hand = frame.joint(8);
    let fore = hand.point(wrist) - frame.joint(7).point(elbow);
    let back = hand.point(knuckle) - hand.point(wrist);
    fore.angle_between(back).to_degrees()
}

/// Stand on guard for `steps`: 0 to 7 a ward, 8 the closed guard, 9 the open
/// one and 10 a guard raised against nothing in particular.
fn stand(duel: &mut Duel, floor: &Footing, gait: &mut Locomotion, guard: usize, steps: usize) {
    let feet = Vec3::Y * 4.;
    let from = Vec2::from_angle(guard as f32 * std::f32::consts::FRAC_PI_4);
    for _ in 0..steps {
        let hands = &mut duel.fighters[0].stroke;
        hands.measure(if guard == 9 { 4. } else { 1. }, STEP);
        hands.watch((guard < 8).then_some(from), STEP);
        hands.cover(!(8..10).contains(&guard));
        let frame = gait.step(&duel.fighters[0].walk, feet, STEP, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, STEP);
    }
}

/// Nobody holds a sword for long on a folded wrist. He also finds the same
/// guard again from every other one, without winding up his arm.
fn guards(stage: fn() -> (Duel, Footing)) {
    let (mut duel, floor) = stage();
    for man in 0..2 {
        let place = |duel: &mut Duel, guards: &[usize]| {
            duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
            let mut gait = Locomotion::new(Vec3::Y * 4., 0.);
            gait.face(Vec2::NEG_Y);
            for &guard in guards {
                stand(duel, &floor, &mut gait, guard, 110);
            }
            duel.fighters[0].muscles.angle
        };
        for guard in 0..11 {
            let arm = place(&mut duel, &[guard]);
            let bent = bend(&duel.fighters[0]);
            println!("man {man} guard {guard:2}: wrist bent {bent:.0} degrees");
            assert!(
                bent < 24.,
                "man {man} guard {guard} bends it {bent:.0} degrees"
            );
            if guard == 8 {
                continue;
            }
            for before in 0..8 {
                let other = place(&mut duel, &[before, guard]);
                let off = (0..7).fold(0f32, |m, i| m.max((arm[i] - other[i]).abs()));
                assert!(
                    off < 0.2,
                    "man {man} from {before} to {guard}: {arm:.2?} {other:.2?}"
                );
            }
        }
        duel.fighters.swap(0, 1);
    }
}

#[test]
fn combat_every_guard_spares_the_wrist() {
    guards(mannequins);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_guards_spare_the_wrist() {
    guards(fitted);
}
