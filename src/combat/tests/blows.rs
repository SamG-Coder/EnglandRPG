//! Single measured blows. One man swings once in a given direction from a
//! given distance and the other stands in his guard.
use super::*;

pub(super) struct Blow {
    pub degrees: f32,
    pub gap: f32,
    /// Seconds from first touch until no part of the blade is left inside.
    pub lodged: f32,
    pub buried: f32,
    pub report: serde_json::Value,
}

/// Swing once and watch for `seconds` from the start. An alert man sees every
/// stroke coming and the other never does. `gap` is where he stands as the
/// arm is drawn back. He may still step away.
pub(super) fn swing(
    duel: &mut Duel,
    floor: &Footing,
    degrees: f32,
    gap: f32,
    seconds: f32,
    alert: bool,
    wait: usize,
) -> Blow {
    let feet = Vec3::NEG_Y * (2.02 - gap);
    duel.reset(Vec3::Z * EYE, Vec3::NEG_Y, floor).unwrap();
    duel.rival.skill = if alert { 9. } else { 0. };
    let mut gait = Locomotion::new(feet, 0.);
    gait.face(Vec2::NEG_Y);
    let (mut lodged, mut buried) = (0., 0f32);
    for (i, dt) in [0.]
        .into_iter()
        .chain([STEP].into_iter().cycle())
        .take(wait + (seconds * RATE as f32) as usize)
        .enumerate()
    {
        if i == wait + 24 {
            duel.press(true);
        }
        if (wait + 24..wait + 64).contains(&i) {
            duel.drag(Vec2::from_angle(degrees.to_radians()) * 3.5);
        }
        if i == wait + 64 {
            duel.press(false);
        }
        let frame = gait.step(&duel.fighters[0].walk, feet, dt, |_| 0.).frame;
        duel.step(floor, frame, feet + Vec3::Z * EYE, dt);
        let deep = duel.fighters[0].touch[1].buried();
        buried = buried.max(deep);
        if deep > 0. {
            lodged += dt;
        }
    }
    Blow {
        degrees,
        gap,
        lodged,
        buried,
        report: duel.report(),
    }
}

#[test]
#[ignore = "single blows on the two fitted residents"]
fn fitted_blows() {
    let start = std::time::Instant::now();
    let jobs: Vec<(f32, f32)> = (0..24)
        .flat_map(|d| [0.85, 1.0, 1.15].map(|g| (d as f32 * 15., g)))
        .collect();
    let rows: Vec<Blow> = std::thread::scope(|s| {
        let threads: Vec<_> = jobs
            .chunks(jobs.len().div_ceil(6))
            .map(|jobs| {
                s.spawn(move || {
                    let (mut duel, floor) = fitted();
                    jobs.iter()
                        .map(|&(d, gap)| swing(&mut duel, &floor, d, gap, 1.7, false, 0))
                        .collect::<Vec<_>>()
                })
            })
            .collect();
        threads
            .into_iter()
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    let mut out = String::new();
    for b in &rows {
        let r = &b.report;
        let hit = r["events"]
            .as_array()
            .unwrap()
            .iter()
            .find(|e| e["kind"] == "contact" && e["by"] == 0);
        let cut = r["actors"][1]["cuts"].get(0);
        out += &serde_json::json!({"degrees":b.degrees,"gap":b.gap,"lodged":b.lodged,"buried":b.buried,"report":r}).to_string();
        out.push('\n');
        let (Some(hit), Some(cut)) = (hit, cut) else {
            continue;
        };
        let f = |v: &serde_json::Value| v.as_f64().unwrap();
        let speed =
            Vec3::from_array(serde_json::from_value(hit["velocity"].clone()).unwrap()).length();
        let cm2 = |k: &str| f(&cut["area"][k]) * 1e4;
        if env::var_os("BLOWS_VERBOSE").is_some() {
            println!(
                "{:4} {:.2}  joint {:2} at {:.2} {:4.1} m/s {:4.1} J  open {:4.1} deep {:4.1} cm | cm2 cloth {:3.0} skin {:3.0} muscle {:3.0} vessel {:4.1} organ {:3.0} bone {:4.1} | {:3.0} ms, lodged {:.2} s up to {:4.1} cm | shock {:.2} flow {:.3} {}",
                b.degrees,
                b.gap,
                cut["joint"],
                f(&hit["blade_fraction"]),
                speed,
                f(&hit["joules"]),
                f(&cut["length"]) * 100.,
                f(&cut["depth"]) * 100.,
                cm2("cloth"),
                cm2("skin"),
                cm2("muscle"),
                cm2("vessels"),
                cm2("organs"),
                cm2("bone"),
                f(&hit["seconds"]) * 1000.,
                b.lodged,
                b.buried * 100.,
                f(&r["actors"][1]["shock"]),
                f(&r["actors"][1]["rate"]),
                r["actors"][1]["state"].as_str().unwrap()
            );
        }
    }
    if let Some(dir) = env::var_os("ENGLANDRPG_ARM_DUMP") {
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(PathBuf::from(dir).join("blows.ndjson"), out).unwrap();
    }
    println!(
        "{} blows in {:.1} s",
        rows.len(),
        start.elapsed().as_secs_f32()
    );
}

/// A guard raised in time has to meet the cut, whichever way it comes.
#[test]
#[ignore = "single blows on the two fitted residents"]
fn fitted_parries() {
    // They sway while they stand, so every cut comes at three moments.
    let jobs: Vec<(f32, f32, usize)> = (0..24)
        .flat_map(|d| [0.95, 1.05, 1.15].map(|g| (d as f32 * 15., g)))
        .flat_map(|(d, g)| [0, 130, 260].map(|wait| (d, g, wait)))
        .collect();
    let rows: Vec<Blow> = std::thread::scope(|s| {
        let threads: Vec<_> = jobs
            .chunks(jobs.len().div_ceil(6))
            .map(|jobs| {
                s.spawn(move || {
                    let (mut duel, floor) = fitted();
                    jobs.iter()
                        .map(|&(d, gap, wait)| swing(&mut duel, &floor, d, gap, 1.35, true, wait))
                        .collect::<Vec<_>>()
                })
            })
            .collect();
        threads
            .into_iter()
            .flat_map(|t| t.join().unwrap())
            .collect()
    });
    let mut total = [0; 4];
    for b in &rows {
        let events = b.report["events"].as_array().unwrap();
        let find = |kind: &str| events.iter().find(|e| e["kind"] == kind && e["by"] != 1);
        let (parry, hit) = (find("parry"), find("contact"));
        let joules = hit.map_or(0., |h| h["joules"].as_f64().unwrap());
        let word = match (parry, hit) {
            (Some(_), None) => "parried",
            (Some(_), Some(_)) => "parried, then struck",
            (None, Some(_)) => "struck",
            _ => "missed",
        };
        total[["parried", "parried, then struck", "struck", "missed"]
            .iter()
            .position(|w| *w == word)
            .unwrap()] += 1;
        if b.gap == 1.05 {
            println!("{:4} {word:22} {joules:4.1} J", b.degrees);
        }
    }
    println!("parried, parried then struck, struck, missed {total:?}");
    assert!(total[0] >= 140, "the guard let too much through");
}
