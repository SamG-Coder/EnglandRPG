//! How a stroke feels to whoever clicks: when he first sees something move,
//! when the blade sets off, when it bites and how soon the next one does.
use super::*;
use crate::people::joint;

#[derive(Default, Debug, Clone, Copy)]
struct Beat {
    seen: f32,
    goes: f32,
    bites: f32,
    speed: f32,
    tip: f32,
    runs: f32,
    joules: f32,
    depth: f32,
    free: f32,
    again: f32,
    lost: bool,
    own: u32,
}

/// He clicks for so many steps while the mouse goes that way, and once more as
/// soon as the first stroke has bitten.
fn beat(duel: &mut Duel, floor: &Footing, make: &'static Make, pull: Vec2, hold: usize) -> Beat {
    duel.fighters[0].sword.make = make;
    let gap = env::var("GAP").map_or(1.28, |gap| gap.parse().unwrap());
    let far = gap + duel.fighters[0].farther();
    let feet = Vec3::NEG_Y * far;
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, floor).unwrap();
    duel.rival.skill = 0.;
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let mut it = Beat::default();
    let (first, mut from, mut second) = (60, Vec3::ZERO, None);
    let mut last = Vec3::ZERO;
    let (mut contacts, mut swings) = (0, 0);
    for i in 0..first + 330 {
        let dt = if i == 0 { 0. } else { STEP };
        duel.look(Vec3::new(0., -1., -0.2).normalize());
        if i == first {
            from = duel.fighters[0].sword.blade().tip;
            last = from;
            duel.press(true);
        }
        if (first..first + 8).contains(&i) {
            duel.drag(pull / 8.);
        }
        if i == first + hold {
            duel.press(false);
        }
        if let Some(at) = second {
            if i == at {
                duel.press(true);
            }
            if i == at + 8 {
                duel.press(false);
            }
        }
        duel.fighters[1].stroke.cancel_input();
        gait.lunge(duel.lunges());
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, dt);
        let t = (i as f32 - first as f32) * STEP;
        let man = &duel.fighters[0];
        if i > first {
            let tip = man.sword.blade().tip;
            if it.bites == 0. && it.goes > 0. {
                it.tip = it.tip.max(tip.distance(last) / STEP);
            } else if it.bites > 0. && it.again == 0. && second.is_some_and(|at| i < at + 24) {
                it.runs += tip.distance(last);
            }
            last = tip;
            if it.seen == 0. && tip.distance(from) > 0.06 {
                it.seen = t;
            }
            if it.goes == 0. && man.stroke.swinging() {
                it.goes = t;
            }
            if it.goes > 0. && it.free == 0. && !man.stroke.attacking() {
                it.free = t;
            }
        }
        let hits: Vec<_> = (duel.history.iter())
            .filter(|e| e["kind"] == "contact" && e["by"] == 0 && e["target"] == 1)
            .collect();
        if hits.len() > contacts {
            let hit = hits[contacts];
            contacts = hits.len();
            let f = |v: &serde_json::Value| v.as_f64().unwrap() as f32;
            if it.bites == 0. {
                it.bites = f(&hit["time"]) - first as f32 * STEP;
                it.joules = f(&hit["joules"]);
                it.speed =
                    Vec3::from_array(serde_json::from_value(hit["velocity"].clone()).unwrap())
                        .length();
                second = Some(i + 1);
                swings = duel.fighters[0].swings;
            } else if it.again == 0. && duel.fighters[0].swings > swings {
                it.again = f(&hit["time"]) - first as f32 * STEP - it.bites;
            }
        }
        // He never falls, so that the second stroke finds him.
        it.depth = it.depth.max(duel.fighters[0].touch[1].buried());
        duel.fighters[1].response = Default::default();
        it.lost |= !duel.fighters[0].sword.held();
        it.own = duel.fighters[0].response.wounds;
    }
    if env::var_os("BEATS_ALL").is_some() {
        for e in &duel.history {
            if e["kind"] == "contact" {
                let at = e["time"].as_f64().unwrap() as f32 - first as f32 * STEP;
                println!(
                    "    by {} on {} at {at:.2}: joint {}, {:.1} J, {:.1?}",
                    e["by"],
                    e["target"],
                    e["joint"],
                    e["joules"].as_f64().unwrap(),
                    serde_json::from_value::<[f32; 3]>(e["velocity"].clone()).unwrap()
                );
            }
        }
    }
    it
}

#[test]
#[ignore = "how long a click takes to bite, for changes to the strokes"]
fn beats() {
    let ids = env::var("BEATS").unwrap_or("castile,long".into());
    for id in ids.split(',') {
        let make = Make::of(id).unwrap();
        for (name, hold, far) in [("click", 8, 30.), ("held", 66, 60.)] {
            let mut all = vec![];
            for d in 0..8 {
                let (mut duel, floor) = mannequins();
                let way = Vec2::from_angle(d as f32 * std::f32::consts::FRAC_PI_4);
                let it = beat(&mut duel, &floor, make, way * far, hold);
                if env::var_os("BEATS_ALL").is_some() {
                    println!("  {id} {name} from {:3} {it:.2?}", d * 45);
                }
                all.push(it);
            }
            let bit: Vec<_> = all.iter().filter(|it| it.bites > 0.).collect();
            let mean = |f: fn(&Beat) -> f32| {
                let v: Vec<f32> = bit.iter().map(|it| f(it)).filter(|v| *v != 0.).collect();
                v.iter().sum::<f32>() / v.len().max(1) as f32
            };
            println!(
                "{id:8} {name:5} seen {:.2} goes {:.2} bites {:.2} ({}/8) at {:4.1} m/s (tip {:4.1}) {:3.0} J deep {:.3} runs on {:.2} m free {:.2} again {:.2} lost {} own {}",
                mean(|b| b.seen),
                mean(|b| b.goes),
                mean(|b| b.bites),
                bit.len(),
                mean(|b| b.speed),
                mean(|b| b.tip),
                mean(|b| b.joules),
                mean(|b| b.depth),
                mean(|b| b.runs),
                mean(|b| b.free),
                mean(|b| b.again),
                all.iter().filter(|b| b.lost).count(),
                all.iter().map(|b| b.own).sum::<u32>()
            );
        }
    }
}

/// Where his chest and his feet are in each step after the first second. Then
/// a cut of so many joules throws him, or none does.
fn stands(way: Vec3, joules: f32) -> Vec<[Vec3; 3]> {
    let (mut duel, floor) = mannequins();
    let feet = Vec3::NEG_Y * 3.;
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, &floor).unwrap();
    duel.rival.skill = 0.;
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let mut all = vec![];
    for i in 0..180 {
        let dt = if i == 0 { 0. } else { STEP };
        duel.look(Vec3::new(0., -1., -0.2).normalize());
        if i == 120 && joules > 0. {
            duel.fighters[1].gives(way * 9., joules);
        }
        duel.fighters[1].stroke.cancel_input();
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(&floor, frame, feet + Vec3::Z * EYE, dt);
        if i >= 120 {
            let him = duel.fighters[1].last.as_ref().unwrap();
            // A joint moves the points of an upright man.
            let ankle = |i: usize| {
                let side = [-0.087, 0.087][i];
                let foot = him.joint(joint::limb(i) + joint::FOOT);
                foot.point(Vec3::new(side, -0.03, 0.07))
            };
            let chest = him.joint(joint::CHEST).point(Vec3::Z * 1.35);
            all.push([chest, ankle(0), ankle(1)]);
        }
    }
    all
}

/// Whoever is cut shows it at once: his trunk goes with the blow, and he
/// gives ground.
#[test]
fn combat_a_struck_man_gives_way() {
    let still = stands(Vec3::ZERO, 0.);
    for way in [Vec3::X, Vec3::NEG_X, Vec3::Y, Vec3::NEG_Y] {
        let mut last = 0.;
        for joules in [8., 25.] {
            let all = stands(way, joules);
            let along = |k: usize, i: usize| (all[i][k] - still[i][k]).dot(way);
            let far: Vec<f32> = (0..36).map(|i| along(0, i)).collect();
            let most = far.iter().copied().fold(0., f32::max);
            println!(
                "{way:.0} {joules:2.0} J: chest {:.3} m after 0.1 s, {:.3} after 0.2 s, at most {most:.3}; feet {:.3} {:.3}",
                far[11],
                far[23],
                along(1, 35),
                along(2, 35)
            );
            assert!(most > last && most > 0.03 && most < 0.4);
            last = most;
        }
        assert!(last > 0.08, "{last}");
    }
}
