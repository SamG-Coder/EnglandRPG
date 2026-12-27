//! A man who does not fight carries his sword, and one who runs brings his
//! own weight along.
use super::*;
use crate::ways::Ways;

/// He goes straight on at `speed` and looks where he goes. `see` is asked
/// after every step. The other man stands before him, or far out of his way.
fn go(
    duel: &mut Duel,
    floor: &Footing,
    (from, way, alone): (Vec3, Vec2, bool),
    speed: f32,
    seconds: f32,
    mut see: impl FnMut(&mut Duel, f32),
) {
    let mut eye = from;
    duel.reset(eye, Vec3::NEG_Y, floor).unwrap();
    if alone {
        duel.rival.eye = Vec3::new(-7., -7., EYE);
    }
    let mut gait = Locomotion::new(eye - Vec3::Z * EYE, way.x.atan2(-way.y));
    let mut pace = Vec2::ZERO;
    for i in 0..(seconds / STEP) as usize {
        let dt = if i == 0 { 0. } else { STEP };
        if duel.on_guard() {
            gait.face(way);
        } else {
            gait.regard(None);
        }
        pace = pace.move_towards(way * speed, 28. * dt);
        eye = duel.constrain(floor, eye, eye + (pace * dt).extend(0.), dt);
        let feet = eye - Vec3::Z * EYE;
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, eye, dt);
        see(duel, i as f32 * STEP);
    }
}

/// Standing, walking and running the point stays off the ground, the blade
/// off his own legs and the wrist nearly straight.
fn carries(stage: fn() -> (Duel, Footing)) {
    let (mut duel, floor) = stage();
    duel.begin(false);
    let start = Vec3::new(3., -3., EYE);
    for speed in [0., 1.85, 4.] {
        let (mut low, mut high, mut bent, mut own) = (f32::MAX, 0f32, 0f32, 0f32);
        let mut last: Option<Vec3> = None;
        let mut fast = 0f32;
        go(
            &mut duel,
            &floor,
            (start, Vec2::NEG_X, true),
            speed,
            2.,
            |duel, t| {
                assert!(!duel.on_guard());
                let man = &duel.fighters[0];
                assert!(man.sword.held());
                if t < 1. {
                    return;
                }
                let blade = man.sword.blade();
                low = low.min(blade.tip.z);
                high = high.max(blade.tip.z);
                bent = bent.max(strokes::bend(man));
                own = own.max(strokes::inside(man));
                let hand = blade.base - man.last.as_ref().unwrap().root;
                let moved = last.replace(hand).map_or(0., |p| p.distance(hand) / STEP);
                fast = fast.max(moved);
            },
        );
        println!(
            "{speed} m/s: point {low:.2} to {high:.2} m, wrist {bent:.0} degrees, \
             {own:.2} m in his body, hand {fast:.1} m/s"
        );
        assert!(low > 0.12 && high < 0.75, "the point hangs badly");
        assert!(bent < 24., "a bent wrist");
        assert!(own < 0.015, "the blade is in his own leg");
        assert!(fast < 0.5 + 0.8 * speed, "the hand jumps");
    }
}

#[test]
fn combat_at_peace_he_carries_the_sword_low() {
    carries(mannequins);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_men_carry_the_sword_low() {
    carries(fitted);
}

/// A man who runs into another keeps half of his speed and gives him the
/// rest. That puts him off his stroke and does not throw him down.
#[test]
fn combat_a_charge_shares_its_momentum() {
    let (mut duel, floor) = mannequins();
    duel.begin(false);
    let mut speeds = vec![];
    let mut staggered = 0f32;
    let start = Vec3::new(0., 5., EYE);
    duel.reset(start, Vec3::NEG_Y, &floor).unwrap();
    let before = duel.rival.eye;
    go(
        &mut duel,
        &floor,
        (start, Vec2::NEG_Y, false),
        4.,
        1.6,
        |duel, _| {
            let v = duel.fighters.each_ref().map(|f| -f.support.velocity().y);
            speeds.push(v);
            staggered = staggered.max(duel.fighters[1].response.stagger);
        },
    );
    let met = speeds.iter().position(|v| v[1] > 1.).expect("no charge");
    let top = speeds[..met].iter().fold(0f32, |m, v| m.max(v[0]));
    let after = speeds[met..(met + 6).min(speeds.len())].iter();
    let mine = after.clone().fold(f32::MAX, |m, v| m.min(v[0]));
    let his = after.fold(0f32, |m, v| m.max(v[1]));
    println!("{top:.2} m/s, then {mine:.2} and {his:.2}; stagger {staggered:.2} s");
    assert!(top > 3.4 && mine < 0.75 * top && his > 0.3 * top);
    assert!(staggered > 0.1);
    assert!(duel.rival.eye.y < before.y - 0.15, "he stands like a post");
    assert!(duel.fighters.iter().all(|f| !f.response.down()));
}

/// The same full swing standing, walking on and running on: how fast the
/// first part of the blade meets a man, against the ground.
fn on_the_move(stage: fn() -> (Duel, Footing)) -> [f32; 3] {
    let (mut duel, floor) = stage();
    duel.skill(0.);
    [0., 1.85, 4.].map(|speed| {
        let turns: Vec<f32> = [7, 9, 11, 12, 13, 15]
            .map(|d| d as f32 * std::f32::consts::TAU / 16.)
            .into();
        let mut sum = 0.;
        for &turn in &turns {
            let to = Vec2::from_angle(turn);
            duel.begin(true);
            let mut best = 0f32;
            let mut last: Option<Blade> = None;
            let start = Vec3::new(4., 6., EYE);
            go(
                &mut duel,
                &floor,
                (start, Vec2::NEG_Y, true),
                speed,
                1.9,
                |duel, t| {
                    let hands = &mut duel.fighters[0].stroke;
                    let step = (t / STEP).round() as usize;
                    match step {
                        30 => {
                            assert!(hands.begin());
                            hands.drag(to * -520.);
                        }
                        104 => hands.release(),
                        _ => {}
                    }
                    let man = &duel.fighters[0];
                    assert!(man.sword.held(), "he loses the sword at {speed} m/s");
                    let blade = man.sword.blade();
                    if let Some(old) = last.replace(blade)
                        && man.stroke.swinging()
                    {
                        // Where the blade would cut best, two thirds of the way out.
                        let p = |b: &Blade| b.base.lerp(b.tip, 0.68);
                        let v = (p(&blade) - p(&old)) / STEP;
                        let along = (blade.tip - blade.base).normalize();
                        if p(&blade).y < man.last.as_ref().unwrap().root.y - 0.5 {
                            best = best.max(v.reject_from_normalized(along).length());
                        }
                    }
                },
            );
            sum += best;
        }
        sum / turns.len() as f32
    })
}

/// What he brings along by running is in the blade as well, and no stroke
/// brakes a running man.
#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_men_strike_harder_at_a_run() {
    let [still, walking, running] = on_the_move(fitted);
    println!("blade {still:.1} m/s standing, {walking:.1} walking, {running:.1} running");
    assert!(walking > still - 0.3 && running > still + 1.);
}

/// Walk, run, stop and turn about for ten seconds, by the keys as a player
/// does at peace and within four metres of `home`. How far his hips sank, or
/// how he came to grief.
fn roam(duel: &mut Duel, floor: &Footing, home: Vec2, seed: u32) -> Result<f32, String> {
    let ground = |p| floor.ground_height(p);
    let mut seed = seed.wrapping_mul(2654435761).wrapping_add(97);
    let mut chance = move || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / 16777216.
    };
    let mut eye = home.extend(ground(home) + EYE);
    duel.reset(eye, Vec3::NEG_Y, floor).unwrap();
    duel.begin(false);
    let corner = home - 7.;
    duel.rival.eye = corner.extend(ground(corner) + EYE);
    let mut gait = Locomotion::new(eye - Vec3::Z * EYE, 0.);
    let (mut v, mut goal, mut left) = (Vec2::ZERO, Vec2::ZERO, 0.);
    let (mut stand, mut worst) = (0., 0f32);
    for i in 0..(10. / STEP) as usize {
        let dt = if i == 0 { 0. } else { STEP };
        gait.regard(None);
        left -= dt;
        if left <= 0. {
            left = 0.10 + 0.9 * chance();
            let speed = [0., 1.85, 1.85, 4.][(chance() * 4.) as usize % 4];
            // Back towards the middle from the edge.
            let back = home - eye.truncate();
            let turn = std::f32::consts::TAU * (chance() - 0.5);
            let far = back.length() > 4.;
            goal = Vec2::from_angle(if far { back.to_angle() } else { turn }) * speed;
        }
        v = v.move_towards(floor.goes(eye.truncate(), goal), 28. * dt);
        eye = duel.constrain(floor, eye, eye + (v * dt).extend(0.), dt);
        let walk = duel.fighters[0].walk.clone();
        let feet = eye - Vec3::Z * EYE;
        let frame = gait.step(&walk, feet, dt, ground).frame;
        duel.step(floor, frame, eye, dt);
        let man = &duel.fighters[0];
        let hips = man.last.as_ref().unwrap().joint(0).point(Vec3::Z * 0.9).z;
        let hips = hips - ground(eye.truncate());
        if i == 0 {
            stand = hips;
        }
        worst = worst.max(stand - hips);
        if man.response.down() || man.response.wounds > 0 || !man.sword.held() {
            let (at, stance, grip) = (i as f32 * STEP, man.support.gauge, man.sword.gauge);
            return Err(format!("{home:.1} after {at:.2} s: {stance:?} {grip:?}"));
        }
    }
    Ok(worst)
}

/// Nobody falls and nobody loses his sword, from level ground to a bank of 27
/// degrees. The hips never drop far.
fn roams(stage: fn() -> (Duel, Footing)) {
    let (mut duel, mut floor) = stage();
    let mut worst = 0f32;
    for seed in 0..50u32 {
        let grade = [0., 0.14, 0.28, 0.39, 0.5][seed as usize % 5];
        floor = floor.rising(Vec2::from_angle(seed as f32 * 2.4) * grade);
        let sank = roam(&mut duel, &floor, Vec2::ZERO, seed);
        let sank = sank.unwrap_or_else(|end| panic!("walk {seed} over {grade}: {end}"));
        if sank > worst {
            println!("on walk {seed}, over a slope of {grade}, his hips sank {sank:.2} m");
            worst = sank;
        }
    }
    assert!(worst < 0.42, "his hips sank {worst:.2} m");
}

/// The same at places all over the real ground, with its stones, ruts,
/// ledges, bushes and walls. He may trip once in a hundred times.
#[test]
#[ignore = "requires a prepared Village and local fitted characters"]
fn fitted_men_roam_the_village_and_hardly_ever_trip() {
    let name = env::var_os("ENGLANDRPG_SITE")
        .map_or_else(|| PathBuf::from("out/holding/village.json"), PathBuf::from);
    let scene = crate::scene::Scene::load(&name).expect("load the actual playable export");
    let mut floor = Footing::new(&scene).unwrap();
    floor.prepare_camera(&scene);
    drop(scene);
    let mut places = vec![];
    for i in 0..60_000u32 {
        // An even spread over a square that holds the whole ground.
        let p = 800. * (Vec2::new(0.754_877_7, 0.569_840_3) * i as f32).fract() - 400.;
        let clear =
            |r: f32| (0..8).all(|k| floor.clear(p + Vec2::from_angle(k as f32 * 0.785) * r));
        if [0., 1.5, 4., 7.].into_iter().all(clear) {
            let rise = |d: Vec2| floor.ground_height(p + d) - floor.ground_height(p - d);
            if Vec2::new(rise(Vec2::X * 2.), rise(Vec2::Y * 2.)).length() < 4. * 0.5 {
                places.push(p);
            }
        }
    }
    let (mut duel, _) = fitted();
    let some = places.iter().step_by(places.len() / 200);
    let grief: Vec<_> = (0..)
        .zip(some)
        .filter_map(|(seed, &p)| roam(&mut duel, &floor, p, seed).err())
        .collect();
    println!("{} places, {} times he tripped", places.len(), grief.len());
    assert!(grief.len() <= 2, "{}", grief.join("\n"));
}

/// In a run nothing carries him for a tenth of a second in every stride. That
/// fall is in the stride already, so his knees hardly give when he lands.
#[test]
fn combat_a_run_is_no_fall() {
    let (mut duel, floor) = mannequins();
    duel.begin(false);
    let start = Vec3::new(6., 3., EYE);
    for speed in [3., 4., 5.] {
        let (mut aloft, mut deep) = (0f32, 0f32);
        let run = (start, Vec2::NEG_X, true);
        go(&mut duel, &floor, run, speed, 12. / speed, |duel, _| {
            let gauge = duel.fighters[0].support.gauge;
            aloft = aloft.max(gauge.airborne_s);
            deep = deep.max(gauge.sinking_m);
        });
        println!("{speed} m/s: {aloft:.3} s in the air, his knees give {deep:.3} m");
        assert!(aloft > 0.04 && deep < 0.02);
    }
}

/// He takes the steps of a stair one by one, up and down again, from wherever
/// he comes to them, and stands on them and not across their edges.
#[test]
fn combat_a_stair_fells_nobody() {
    let (mut duel, floor) = mannequins();
    for (high, long, up, down) in [(0.17, 0.32, 0.72, 0.85), (0.12, 0.34, 0.72, 0.85)] {
        let floor = floor.clone().stepped(high, long);
        let ground = |p| floor.ground_height(p);
        for start in 0..12 {
            let mut eye = Vec3::new(0., 1. + 0.03 * start as f32, EYE);
            duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
            duel.begin(false);
            duel.rival.eye = Vec3::new(-7., 7., EYE);
            let mut gait = Locomotion::new(eye - Vec3::Z * EYE, 0.);
            let (mut v, mut sank, mut landed) = (0f32, 0f32, vec![]);
            for i in 0..(14. / STEP) as usize {
                let dt = if i == 0 { 0. } else { STEP };
                let (far, half) = (-eye.y, 6. * long);
                let goal = match far {
                    f if f < -0.5 => 1.4,
                    f if f < half => up,
                    f if f < half + 2.5 => 1.4,
                    f if f < 2. * half + 3. => down,
                    _ => break,
                };
                v += (goal - v).clamp(-5. * dt, 5. * dt);
                gait.regard(None);
                eye = duel.constrain(&floor, eye, eye - Vec3::Y * v * dt, dt);
                let walk = duel.fighters[0].walk.clone();
                let step = gait.step(&walk, eye - Vec3::Z * EYE, dt, ground);
                duel.step(&floor, step.frame, eye, dt);
                if step.landing.is_some() && (0. ..half).contains(&far) {
                    landed.push(far / long);
                }
                let man = &duel.fighters[0];
                sank = sank.max(man.support.gauge.sinking_m);
                let at = format!("from {start}, {far:.2} m on, over steps of {high}");
                assert!(
                    !man.response.down() && man.response.wounds == 0,
                    "he fell {at}"
                );
            }
            println!("steps of {high}, start {start}: he sank {sank:.3} m, {landed:.1?}");
            assert!(-eye.y > 12. * long + 2.5 && sank < 0.12);
            assert!((4..=8).contains(&landed.len()), "{landed:?}");
        }
    }
}

#[test]
fn combat_roaming_at_peace_fells_nobody() {
    roams(mannequins);
}

#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_men_roam_without_a_fall() {
    roams(fitted);
}

/// Any full or quick swing at a walk and at a run, spread evenly and the
/// same every time. A wild one at a run may still turn out of his hand.
#[test]
#[ignore = "the two fitted residents, each with his own arm and body"]
fn fitted_swings_on_the_move_keep_the_sword() {
    const MANY: usize = 320;
    let rows: Vec<String> = std::thread::scope(|s| {
        let threads: Vec<_> = (0..8)
            .map(|k| {
                s.spawn(move || {
                    let (mut duel, floor) = fitted();
                    duel.skill(0.);
                    let mut lost = vec![];
                    for n in (k..MANY).step_by(8) {
                        let part = |step: f64| ((n + 1) as f64 * step).fract() as f32;
                        let to = Vec2::from_angle(part(0.618_034) * std::f32::consts::TAU);
                        let far = 100. + 460. * part(0.754_878);
                        let wait = 30 + 12 + (66. * part(0.569_84)) as usize;
                        let speed = [1.85, 4.][n / 8 % 2];
                        duel.fighters.rotate_left(n / 16 % 2);
                        duel.begin(true);
                        let start = Vec3::new(4., 6., EYE);
                        let mut held = true;
                        go(
                            &mut duel,
                            &floor,
                            (start, Vec2::NEG_Y, true),
                            speed,
                            1.9,
                            |duel, t| {
                                let hands = &mut duel.fighters[0].stroke;
                                let step = (t / STEP).round() as usize;
                                if step == 30 {
                                    assert!(hands.begin());
                                    hands.drag(to * -far);
                                } else if step == wait {
                                    hands.release();
                                }
                                held &= duel.fighters[0].sword.held();
                            },
                        );
                        duel.fighters.rotate_left(n / 16 % 2);
                        if !held {
                            lost.push(format!(
                                "man {} {speed} m/s {:.0} degrees pull {far:.0} wait {wait}",
                                n / 16 % 2,
                                to.to_angle().to_degrees().rem_euclid(360.)
                            ));
                        }
                    }
                    lost
                })
            })
            .collect();
        (threads.into_iter())
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    println!("{} of {MANY} swings on the move lose the sword", rows.len());
    assert!(rows.len() * 100 <= MANY, "{}", rows.join("\n"));
}

/// The other man sets out on a way of twelve metres along X. The player stands
/// still and `see` is asked after every step.
fn led(player: Vec3, seconds: u32, mut see: impl FnMut(&mut Duel, &Footing, f32)) {
    let (mut duel, floor) = mannequins();
    let start = Vec3::new(-6., 0., EYE);
    duel.agree(Some(Truce {
        eye: start,
        look: Vec2::X,
        armed: [false; 2],
        free: true,
    }));
    duel.reset(player, Vec3::NEG_Y, &floor).unwrap();
    let way = Ways::new(&floor, &[]).find(Vec2::X * -6., Vec2::X * 6.);
    let course = Course::new(Arc::new(way.unwrap()), 0., 1.25);
    duel.leads(1, Some(course), Vec2::NEG_Y);
    let feet = player - Vec3::Z * EYE;
    let mut gait = Locomotion::new(feet, 0.);
    for i in 0..seconds * RATE {
        let dt = if i == 0 { 0. } else { STEP };
        let frame = gait.step(&duel.walk(0), feet, dt, |_| 0.).frame;
        duel.step(&floor, frame, player, dt);
        see(&mut duel, &floor, i as f32 * STEP);
        assert!(!duel.other_down());
        // Nobody moves the player, even where he stands in the way.
        let kept = duel.constrain(&floor, player, player, STEP);
        assert!(kept.distance(player) < 1e-3, "he was pushed to {kept}");
    }
}

/// The step that ends nearest to this moment.
fn is(t: f32, moment: f32) -> bool {
    (t - moment).abs() < 0.5 * STEP
}

#[test]
fn the_other_man_is_led_past_the_player() {
    let player = Vec3::Z * EYE;
    let (mut near, mut fast, mut taken) = (f32::MAX, 0f32, 0f32);
    let mut last: Option<Vec3> = None;
    led(player, 15, |duel, floor, t| {
        let (at, front) = duel.other();
        near = near.min(at.truncate().length());
        if t < 14.95 {
            fast = fast.max(last.map_or(0., |last| at.distance(last) / STEP));
        }
        last = Some(at);
        if duel.way_of(1).is_some() {
            taken = t;
        }
        if is(t, 14.95) {
            assert!(duel.way_of(1).is_none());
            assert!(at.distance(Vec3::new(6., 0., EYE)) < 0.05, "he is at {at}");
            assert!(front.y < -0.98, "he faces {front}");
            // He can also be somewhere else at once.
            let time = duel.fighters[1].last.as_ref().unwrap().time;
            let there = Vec3::new(-3., 0., EYE);
            let (_, frame) = duel.puts(1, there, Vec2::Y, floor).unwrap();
            assert!(frame.time > time + 0.2 && duel.other().0 == there);
            assert!(frame.root.distance(there - Vec3::Z * EYE) < 0.05);
            assert!(duel.other().1.y > 0.99);
        }
    });
    assert!((9.0..12.).contains(&taken), "he took {taken} s");
    assert!((0.7..1.).contains(&near), "he passed at {near} m");
    assert!(fast < 1.4, "he went at {fast} m/s");
}

/// He is on guard for as long as there is a reason, and then goes on.
#[test]
fn a_fight_on_his_way_is_not_the_end_of_it() {
    let player = Vec3::new(0., 2.5, EYE);
    led(player, 26, |duel, _, t| {
        let (at, front) = duel.other();
        if is(t, 3.) {
            assert!(duel.at_peace() && at.x > -3.6 && front.x > 0.9);
            duel.rival.rouse(true);
        }
        if is(t, 5.) {
            let him = (player - at).truncate().normalize();
            assert!(!duel.at_peace() && duel.way_of(1).is_some());
            assert!(front.dot(him) > 0.95 && at.x < -0.5, "{at}, {front}");
            duel.rival.rouse(false);
        }
        if is(t, 25.95) {
            assert!(duel.at_peace() && duel.way_of(1).is_none());
            assert!(at.distance(Vec3::new(6., 0., EYE)) < 0.05, "he is at {at}");
        }
    });
}
