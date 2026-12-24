//! Two men without swords. How the blow goes is held against what was
//! measured on people (`docs/engineering/fists.md`).
use super::*;
use crate::people::joint::{CHEST, HEAD, PELVIS};

/// The two stand so far apart in the village, and nobody has a sword.
fn neighbours(apart: f32) -> (Duel, Footing, Vec3) {
    let (mut duel, floor) = mannequins();
    let eye = Vec3::new(0., apart, EYE);
    let truce = Truce {
        eye: Vec3::Z * EYE,
        look: Vec2::Y,
        armed: [false; 2],
        free: true,
    };
    duel.agree(Some(truce));
    duel.reset(eye, Vec3::NEG_Y, &floor).unwrap();
    (duel, floor, eye)
}

/// He looks at the other man, goes after him when he gets away, and does with
/// the button what `hand` does. `see` is asked after every step.
fn bout(
    duel: &mut Duel,
    floor: &Footing,
    mut eye: Vec3,
    seconds: f32,
    mut hand: impl FnMut(&mut Duel, usize),
    mut see: impl FnMut(&Duel, f32),
) {
    let mut gait = Locomotion::new(eye - Vec3::Z * EYE, 0.);
    for i in 0..(seconds / STEP) as usize {
        let dt = if i == 0 { 0. } else { STEP };
        hand(duel, i);
        let way = (duel.other().0 - eye).with_z(0.);
        let look = way.normalize();
        duel.look(look);
        if duel.on_guard() {
            gait.lead(duel.bare());
            gait.face(duel.front(eye, look).truncate());
        } else {
            gait.regard(None);
        }
        let pace = if way.length() > 1.3 { 1.2 } else { 0. };
        eye = duel.constrain(floor, eye, eye + look * pace * dt, dt);
        let feet = eye - Vec3::Z * EYE;
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, eye, dt);
        see(duel, i as f32 * STEP);
    }
}

fn click(duel: &mut Duel) {
    duel.press(true);
    duel.press(false);
}

fn events(duel: &Duel, kind: &str) -> Vec<serde_json::Value> {
    let his = |it: &&serde_json::Value| it["kind"] == kind;
    duel.history.iter().filter(his).cloned().collect()
}

/// What a blow was like: degrees a second of hips, chest, shoulder and elbow
/// and metres a second of the fist, each at its fastest and how many
/// milliseconds after the blow landed that was.
#[derive(Debug)]
struct Blow {
    lands: f32,
    elbow: f32,
    hit: serde_json::Value,
    peaks: [[f32; 2]; 5],
}

/// He stands so far away with his fists up and holds the button for so many
/// steps.
fn blow(apart: f32, held: usize) -> Blow {
    blow_of(apart, held, Trained::default())
}

fn blow_of(apart: f32, held: usize, trained: Trained) -> Blow {
    let (mut duel, floor, eye) = neighbours(apart);
    duel.knows(trained);
    let start = 60;
    let mut rows: Vec<[f32; 7]> = vec![];
    let mut last: Option<([f32; 4], Vec3)> = None;
    let hand = |duel: &mut Duel, i: usize| {
        if i == 5 {
            duel.cover(true);
        }
        if i == start {
            duel.press(true);
        }
        if i == start + held {
            duel.press(false);
        }
    };
    let time = start as f32 * STEP;
    bout(&mut duel, &floor, eye, 1.5, hand, |duel, t| {
        let man = &duel.fighters[0];
        let frame = man.last.as_ref().unwrap();
        let yaw = |joint: usize| {
            let ahead = frame.joints[joint].rotation * Vec3::NEG_Y;
            ahead.x.atan2(-ahead.y).to_degrees()
        };
        let [shoulder, middle, wrist] = man.walk.arm_joints(frame, 0);
        let upper = frame.joint(CHEST).rotation.conjugate() * (middle - shoulder);
        let raised = upper.angle_between(Vec3::NEG_Z).to_degrees();
        let open = (shoulder - middle)
            .angle_between(wrist - middle)
            .to_degrees();
        let now = [yaw(PELVIS), yaw(CHEST), raised, open];
        let at = man.walk.knuckles(frame, 0)[0];
        let mut row = [t - time, 0., 0., 0., 0., 0., open];
        if let Some((old, place)) = last.replace((now, at)) {
            for k in 0..4 {
                row[k + 1] = (now[k] - old[k]) / STEP;
            }
            row[5] = at.distance(place) / STEP;
        }
        rows.push(row);
    });
    let hit = events(&duel, "fist").first().expect("he misses").clone();
    let lands = hit["time"].as_f64().unwrap() as f32 - time;
    let near = |t: f32| (t - lands).abs();
    let landed = rows.iter().min_by(|a, b| near(a[0]).total_cmp(&near(b[0])));
    // From the moment that the button was let go.
    let from = held as f32 * STEP;
    let way: Vec<_> = (rows.iter())
        .filter(|row| (from..=lands).contains(&row[0]))
        .collect();
    let peaks = std::array::from_fn(|k| {
        let top = way
            .iter()
            .max_by(|a, b| a[k + 1].total_cmp(&b[k + 1]))
            .unwrap();
        [top[k + 1], 1000. * (top[0] - lands)]
    });
    Blow {
        lands,
        elbow: landed.unwrap()[6],
        hit,
        peaks,
    }
}

#[test]
fn a_blow_goes_like_the_measured_ones() {
    let [quick, heavy] = [blow(0.95, 0), blow(1.06, 60)];
    for (it, name) in [(&quick, "quick"), (&heavy, "heavy")] {
        println!("{name}: {it:.1?}");
        // Hips, chest, shoulder and elbow (Kim 2020). The hand is fastest
        // when the elbow is or just before, and still fast when it lands,
        // with 77 per cent of its best (Liu 2022).
        let order = it.peaks.map(|peak| peak[1]);
        assert!(order[..4].is_sorted(), "{order:?}");
        assert!((order[4] - order[3]).abs() < 35., "{order:?}");
        let left = it.hit["speed"].as_f64().unwrap() as f32 / it.peaks[4][0];
        assert!((0.60..0.95).contains(&left), "{left}");
        // The elbow still has some way to go (Cheraghi 2014: 137, give or
        // take 12).
        assert!((125. ..149.).contains(&it.elbow), "{}", it.elbow);
        assert_eq!(it.hit["joint"], HEAD);
    }
    // From the first movement 0.21 to 0.40 s (Cheraghi 2014).
    assert!((0.21..0.40).contains(&quick.lands), "{}", quick.lands);
    assert!((0.21..0.40).contains(&(heavy.lands - 0.5)));
    let fast = |it: &Blow| it.peaks[4][0];
    // 6.3 and 7.8 m/s, give or take 0.4 and 1.5 (Liu 2022, Cheraghi 2014).
    assert!((5.5..7.1).contains(&fast(&quick)), "{}", fast(&quick));
    assert!((6.3..9.3).contains(&fast(&heavy)), "{}", fast(&heavy));
    // From farther off he steps in first, and it lands as well.
    for apart in [1.2, 1.4, 1.6] {
        let far = blow(apart, 0);
        println!("from {apart}: {far:.2?}");
        assert!(far.lands < 0.75 && far.elbow < 160., "{apart}");
    }
}

/// A blow every so many steps against a man who has done nothing yet, until he
/// is down. When that was, how many blows each of the two has landed until
/// then, and the fight itself.
fn beaten(every: usize) -> (Option<f32>, [usize; 2], Duel) {
    let (mut duel, floor, eye) = neighbours(1.05);
    let mut fell = None;
    let hand = |duel: &mut Duel, i: usize| {
        if i % every == 20 && !duel.other_down() && !duel.gives_up(1) {
            click(duel);
        }
    };
    let until = |it: &serde_json::Value, end: Option<f32>| {
        end.is_none_or(|end| it["time"].as_f64().unwrap() as f32 <= end + STEP)
    };
    bout(&mut duel, &floor, eye, 20., hand, |duel, t| {
        if duel.other_down() && fell.is_none() {
            fell = Some(t);
        }
    });
    let mut hits = events(&duel, "fist");
    hits.retain(|it| until(it, fell));
    let by = [0, 1].map(|i| hits.iter().filter(|it| it["by"] == i).count());
    for it in hits {
        let number = |key: &str| it[key].as_f64().unwrap();
        let (time, speed, joules) = (number("time"), number("speed"), number("joules"));
        println!(
            "{time:.2} by {} joint {} {speed:.1} m/s {joules:.0} J seen {}",
            it["by"], it["joint"], it["seen"]
        );
    }
    let gives_up = duel.gives_up(1);
    println!("{every}: fell {fell:?}, gives up {gives_up}, {by:?}");
    (fell, by, duel)
}

#[test]
fn he_strikes_back_and_goes_down_after_enough() {
    let (fell, by, mut duel) = beaten(48);
    let news = duel.news();
    assert!(fell.is_some() && (4..=12).contains(&by[0]), "{by:?}");
    assert!(news.contains(&([0, 1], Did::Struck)) && news.contains(&([0, 1], Did::Felled)));
    // Whoever takes his time gets some of it back, and wins all the same.
    let (fell, by, mut duel) = beaten(108);
    let news = duel.news();
    let gives_up = news.contains(&([1, 0], Did::GaveUp));
    assert!(fell.is_some() || gives_up, "{by:?} {news:?}");
    assert!(
        by[1] > 0 && news.contains(&([1, 0], Did::Struck)),
        "{news:?}"
    );
}

/// Practice makes his fists faster. Whoever is used to blows feels less of
/// them, and what his forearms stop is counted.
#[test]
fn combat_a_trained_boxer_is_faster_and_bears_more() {
    let trained = |fists| Trained {
        fists,
        ..Trained::default()
    };
    let [new, able] = [0., 1.].map(|fists| blow_of(0.95, 0, trained(fists)));
    let speed = |it: &Blow| it.hit["speed"].as_f64().unwrap();
    let (later, faster) = (new.lands - able.lands, speed(&able) / speed(&new));
    println!("{later:.3} s sooner and {faster:.2} times as fast");
    assert!(later > 0.02 && faster > 1.1);

    // He angers the other one and then only holds his forearms up.
    let taken = [0., 1.].map(|fists| {
        let (mut duel, floor, eye) = neighbours(1.05);
        let hand = |duel: &mut Duel, i: usize| match i {
            20 | 80 => click(duel),
            140 => duel.knows(trained(fists)),
            i => duel.cover(i > 140),
        };
        bout(&mut duel, &floor, eye, 12., hand, |_, _| {});
        let all = events(&duel, "fist");
        let his: Vec<_> = all.iter().filter(|it| it["by"] == 1).collect();
        let sum = |key: &str| -> f64 { his.iter().map(|it| it[key].as_f64().unwrap()).sum() };
        println!("{} met him, {:?}", his.len(), duel.warded());
        assert!((1..=his.len()).contains(&(duel.warded()[1] as usize)));
        sum("felt") / sum("joules")
    });
    println!("he feels {taken:.2?} of them");
    assert!(taken[1] < 0.7 * taken[0]);
}
