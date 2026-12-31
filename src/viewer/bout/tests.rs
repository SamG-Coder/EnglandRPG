//! The same gestures must end the same way on every display. These drive
//! the live path: timed acts, the clock, both gaits and the blades.
use super::{
    super::combat_review::{FULL, QUICK, Script},
    *,
};
use crate::combat::tests::{fitted, mannequins};
use glam::Vec2;
use std::{env, fs::File, io::BufWriter, path::PathBuf};
use winit::keyboard::KeyCode as K;

mod gaze;
mod gird;
mod peace;
mod stairs;
mod week;
mod yard;

struct Rig {
    bout: Bout,
    player: Player,
    floor: Footing,
    view: Camera,
    time: f64,
    /// Whether the opponent tries to parry.
    parries: bool,
}

/// Look along -Y at the opponent, as at the start of the movement room.
fn home() -> Camera {
    chase::control(Vec3::Z * crate::footing::EYE, Vec3::NEG_Y)
}

impl Rig {
    /// Both men stand on guard from the first step.
    fn new(stage: (Duel, Footing)) -> Self {
        let mut rig = Self::at_peace(stage);
        rig.bout.duel.begin(true);
        rig
    }

    fn at_peace((duel, floor): (Duel, Footing)) -> Self {
        Self {
            player: Player::standing(duel.walk(0), home()),
            bout: Bout::new(Box::new(duel), home()),
            floor,
            view: home(),
            time: 0.,
            parries: true,
        }
    }

    /// A new man as well. A relocated one breathes on from where he was.
    fn restart(&mut self) {
        self.begin(home());
    }

    fn begin(&mut self, place: Camera) {
        self.bout.restart(place, &self.floor).unwrap();
        if !self.parries {
            self.bout.duel.skill(0.);
        }
        self.player = Player::standing(self.bout.duel.walk(0), place);
        self.view = place;
        self.time = 0.;
    }

    /// Present one image at `time`, after hearing what happened before it.
    fn draw(&mut self, time: f64, acts: &mut std::slice::Iter<(f64, Act)>) -> Shown {
        let dt = (time - self.time) as f32;
        while let Some(&(at, act)) = acts.as_slice().first()
            && at <= time
        {
            acts.next();
            self.bout.hear(act, Duration::from_secs_f64(time - at), dt);
        }
        let world = World {
            player: &mut self.player,
            floor: &mut self.floor,
            gate: None,
            errand: None,
            kept: false,
            laden: false,
            way: None,
            tether: None,
            carried: None,
        };
        let shown = self.bout.advance(dt, self.view, Lead::Player, world);
        self.view = shown.control;
        self.time = time;
        shown
    }

    /// Everything that happened and the exact final pose of both men.
    fn outcome(&mut self, acts: &[(f64, Act)], displays: &[f64]) -> (serde_json::Value, String) {
        self.restart();
        let mut acts = acts.iter();
        for &time in displays {
            self.draw(time, &mut acts);
        }
        let mut pose = vec![];
        self.bout.duel.export_poses(&mut pose).unwrap();
        (self.bout.duel.report(), String::from_utf8(pose).unwrap())
    }
}

/// An encounter of the native replay in `combat_review`, as timed acts.
fn encounter(script: &Script) -> Vec<(f64, Act)> {
    (0..script.length)
        .flat_map(|i| script.acts(i).into_iter().map(move |act| (i, act)))
        .map(|(i, act)| (f64::from(i) / 60., act))
        .collect()
}

fn steady(hz: u32, seconds: u32) -> Vec<f64> {
    (1..=hz * seconds)
        .map(|i| f64::from(i) / f64::from(hz))
        .collect()
}

/// Intervals between 4 and 45 ms, as under a changing load.
fn uneven(mut seed: u32, seconds: f64) -> Vec<f64> {
    let mut times = vec![];
    let mut t = 0f64;
    while t < seconds {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        t = (t + 0.004 + 0.041 * f64::from(seed >> 8) / 16777216.).min(seconds);
        times.push(t);
    }
    times
}

fn same_on_every_display(stage: (Duel, Footing), script: &Script) {
    let mut rig = Rig::new(stage);
    let acts = encounter(script);
    let seconds = script.length / 60;
    let expected = rig.outcome(&acts, &steady(120, seconds));
    let [(swings, mine, _), (_, his, _)] = rig.bout.duel.tally();
    println!("swings {swings} contacts {mine} and {his}  {}", expected.0);
    // A blow taken early may cost the player one of his swings.
    assert!(
        swings >= 2 && mine + his >= 1,
        "too little happens to compare"
    );
    for hz in [30, 60, 75, 90, 144, 240] {
        assert!(
            rig.outcome(&acts, &steady(hz, seconds)) == expected,
            "{hz} Hz"
        );
    }
    for seed in 1..=3 {
        assert!(
            rig.outcome(&acts, &uneven(seed, f64::from(seconds))) == expected,
            "uneven {seed}"
        );
    }
}

fn sorted(values: &mut [f32], share: f32) -> f32 {
    values.sort_by(f32::total_cmp);
    values[((values.len() - 1) as f32 * share) as usize]
}

#[test]
fn combat_ends_the_same_on_every_display() {
    same_on_every_display(mannequins(), &QUICK);
}

#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn combat_ends_the_same_for_fitted_residents() {
    same_on_every_display(fitted(), &QUICK);
}

#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn combat_full_swings_end_the_same_for_fitted_residents() {
    same_on_every_display(fitted(), &FULL);
}

/// The same fight with every stroke moved by at most one step, or turned by
/// at most a degree. Nobody can control either.
fn nearly(seed: u32, late: bool, aside: bool) -> Vec<(f64, Act)> {
    let mut seed = seed.wrapping_mul(2654435761).wrapping_add(97);
    let mut chance = move || {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        (seed >> 8) as f32 / 16777216. * 2. - 1.
    };
    let (mut delay, mut turn) = (0., Vec2::X);
    let mut acts = encounter(&QUICK);
    for (time, act) in &mut acts {
        if matches!(act, Act::Strike(true)) {
            delay = if late { f64::from(chance()) / 120. } else { 0. };
            let angle = if aside { chance().to_radians() } else { 0. };
            turn = Vec2::from_angle(angle);
        }
        match act {
            Act::Strike(_) => *time += delay,
            Act::Point { motion, .. } => {
                *time += delay;
                *motion = turn.rotate(*motion);
            }
            _ => {}
        }
    }
    acts.sort_by(|a, b| a.0.total_cmp(&b.0));
    acts
}

#[test]
#[ignore = "hundreds of fights between the two fitted residents"]
fn combat_small_changes_make_small_differences() {
    let displays = steady(120, 9);
    // At the end of his reach one step or one degree can decide whether a cut
    // still touches or is parried.
    for (label, late, aside) in [("timing", true, false), ("aim", false, true)] {
        let runs: Vec<serde_json::Value> = std::thread::scope(|s| {
            let threads: Vec<_> = (0..8)
                .map(|k| {
                    let displays = &displays;
                    s.spawn(move || {
                        let mut rig = Rig::new(fitted());
                        rig.parries = false;
                        (0..25)
                            .map(|n| rig.outcome(&nearly(k * 25 + n, late, aside), displays).0)
                            .collect::<Vec<_>>()
                    })
                })
                .collect();
            threads
                .into_iter()
                .flat_map(|t| t.join().unwrap())
                .collect()
        });
        if let Some(dir) = env::var_os("ENGLANDRPG_ARM_DUMP") {
            std::fs::create_dir_all(&dir).unwrap();
            let file =
                File::create(PathBuf::from(dir).join(format!("nearly-{label}.json"))).unwrap();
            serde_json::to_writer(BufWriter::new(file), &runs).unwrap();
        }
        for man in 0..2 {
            let actors = runs.iter().map(|r| &r["actors"][man]);
            let mut left: Vec<f64> = (actors.clone())
                .map(|a| a["capacity"].as_f64().unwrap())
                .collect();
            left.sort_by(f64::total_cmp);
            // A blow on the blade may twist it out of his hand, and one that
            // a cut went a third through, or the forearm that closes it, may
            // drop it.
            let thrown = (runs.iter())
                .filter(|r| {
                    let events = r["events"].as_array().unwrap();
                    let time = |e: &serde_json::Value| e["time"].as_f64().unwrap();
                    let lost = |e: &&serde_json::Value| e["kind"] == "release" && e["by"] == man;
                    let cut = |i: usize| {
                        let limb = &r["actors"][man]["limbs"][i];
                        limb["muscle"].as_f64().unwrap()
                    };
                    let hurt = cut(3).max(cut(9)) > 0.3;
                    (events.iter().find(lost)).is_some_and(|lost| {
                        let struck = events.iter().any(|e| {
                            (e["kind"] == "parry" || e["kind"] == "contact")
                                && (0. ..0.25).contains(&(time(lost) - time(e)))
                        });
                        !struck && !hurt
                    })
                })
                .count();
            let standing = actors.filter(|a| a["state"] == "Standing").count();
            let middle = &left[left.len() / 20..left.len() * 19 / 20];
            let [low, high] = [middle[0], middle[middle.len() - 1]];
            println!(
                "{label}: man {man} keeps {low:.2} to {high:.2} of his strength, \
                 {standing} of {} stand, {thrown} threw their swords",
                runs.len()
            );
            // No more than one quick cut takes from him, which his guard stops
            // in one fight and not in the next.
            assert!(high - low < 0.32, "{label}: man {man}");
            assert_eq!(standing, runs.len(), "{label}: man {man} falls");
            assert!(
                thrown * 50 <= runs.len(),
                "{label}: man {man} throws his sword"
            );
        }
    }
}

fn look(x: f32, y: f32) -> Act {
    let turn = Vec2::new(x, y);
    Act::Point {
        motion: turn * 500.,
        turn,
    }
}

/// While the button is down the mouse belongs to the sword, even where he
/// is still busy with the last stroke. He then draws as soon as he can.
#[test]
fn combat_a_held_button_never_turns_the_view() {
    let mut rig = Rig::new(mannequins());
    let mut acts = vec![];
    for start in [0.1, 0.6] {
        acts.push((start, Act::Strike(true)));
        acts.extend((1..=14).map(|i| (start + 0.01 * f64::from(i), look(0.02, 0.004))));
    }
    acts.insert(15, (0.35, Act::Strike(false)));
    let mut left = acts.iter();
    // Between the two the view may go along with the other man.
    let mut before = None;
    for i in 1..=120 {
        let t = f64::from(i) / 60.;
        rig.draw(t, &mut left);
        if (0.12..0.35).contains(&t) || (0.62..2.).contains(&t) {
            let first = *before.get_or_insert(rig.view.forward);
            assert!(rig.view.forward == first, "turned at {i}");
        } else {
            before = None;
        }
    }
    let before = rig.view.forward;
    let last = [(2.001, Act::Strike(false)), (2.4, look(0.1, 0.))];
    let mut left = last.iter();
    for i in 121..=180 {
        rig.draw(f64::from(i) / 60., &mut left);
    }
    assert_eq!(rig.bout.duel.tally()[0].0, 2, "the second stroke was lost");
    assert!(rig.view.forward != before, "the view stays locked");
}

/// Locked on, he goes round the other man with his front to him, and the
/// mouse picks what he aims at. Without a lock it turns the view.
#[test]
fn combat_locks_on_and_lets_go() {
    let mut rig = Rig::new(mannequins());
    assert!(!rig.bout.duel.locks(), "nobody asked for a lock");
    rig.bout.duel.lock(true);
    let acts = [
        (0.2, Act::Key(K::KeyD, true)),
        (1.6, Act::Key(K::KeyD, false)),
        (2.0, look(0., 0.4)),
    ];
    let mut acts = acts.iter();
    let begin = rig.view.forward;
    let mut marks = vec![];
    for i in 1..=180 {
        let shown = rig.draw(f64::from(i) / 60., &mut acts);
        let [man, other] = [0, 1].map(|k| shown.frames[k].root.truncate());
        let ahead = shown.control.forward.truncate();
        let off = ahead.angle_to(other - man).abs().to_degrees();
        assert!(off < 8., "{off} degrees off at {i}");
        marks.push(rig.bout.mark().unwrap());
    }
    let round = begin.truncate().angle_to(rig.view.forward.truncate());
    assert!(round.abs() > 0.3, "he did not go round him: {round}");
    let (breast, head) = (marks[110].at, marks[179].at);
    assert!(marks.iter().all(|m| m.locked) && head.z > breast.z + 0.2);
    let before = rig.view.forward.truncate();
    let acts = [(3.01, Act::Lock), (3.1, look(0.3, 0.))];
    let mut acts = acts.iter();
    for i in 181..=200 {
        rig.draw(f64::from(i) / 60., &mut acts);
    }
    let turned = before.angle_to(rig.view.forward.truncate()).abs();
    assert!(turned > 0.3, "still locked on: {turned}");
    assert!(!rig.bout.mark().unwrap().locked);
}

/// Without a lock the man before him stays where he is in the picture as he
/// goes round him, but the view stands still while he holds the button.
#[test]
fn combat_the_view_goes_with_the_man_before_him() {
    for strikes in [false, true] {
        let mut rig = Rig::new(mannequins());
        let mut acts = vec![
            (0.2, Act::Key(K::KeyD, true)),
            (1.4, Act::Key(K::KeyD, false)),
        ];
        if strikes {
            acts.insert(0, (0.1, Act::Strike(true)));
        }
        let (mut acts, before) = (acts.iter(), rig.view.forward);
        let mut off = 0f32;
        for i in 1..=90 {
            let shown = rig.draw(f64::from(i) / 60., &mut acts);
            let [man, other] = [0, 1].map(|k| shown.frames[k].root.truncate());
            let ahead = shown.control.forward.truncate();
            off = off.max(ahead.angle_to(other - man).abs());
        }
        let turned = before.angle_between(rig.view.forward);
        println!("strikes {strikes}: turned {turned:.2}, {off:.2} off him");
        assert!(if strikes {
            turned == 0.
        } else {
            turned > 0.25 && off < 0.2
        });
    }
}

/// Set down somewhere else in the middle of a fight, both men begin again
/// there, each with his sword in his hand.
#[test]
fn combat_begins_again_wherever_he_is_set_down() {
    let mut rig = Rig::new(mannequins());
    // With no key held down, he then stays where he is put.
    let mut acts = encounter(&QUICK);
    acts.retain(|(_, act)| !matches!(act, Act::Key(..)));
    rig.outcome(&acts, &steady(60, 2));
    let eye = Vec3::new(3., -2., crate::footing::EYE);
    rig.begin(chase::control(eye, Vec3::NEG_X));
    for i in 1..=90 {
        let shown = rig.draw(f64::from(i) / 60., &mut [].iter());
        let [man, other] = [0, 1].map(|k| shown.frames[k].root.truncate());
        assert!(man.distance(eye.truncate()) < 0.1, "{man} at {i}");
        assert!((1. ..3.5).contains(&(man.x - other.x)), "{other} at {i}");
    }
    let report = rig.bout.duel.report();
    let events = report["events"].as_array().unwrap();
    assert!(events.iter().all(|e| e["kind"] != "release"), "{report}");
}

#[test]
fn controller_walks_on_the_same_clock_as_the_keys() {
    let mut rig = Rig::new(mannequins());
    let stick = [
        (0.021, Act::Stick(Vec2::Y, false)),
        (0.372, Act::Stick(Vec2::ZERO, false)),
    ];
    let keys = [
        (0.021, Act::Key(K::KeyW, true)),
        (0.372, Act::Key(K::KeyW, false)),
    ];
    let slow = rig.outcome(&stick, &steady(20, 1));
    assert!(rig.view.eye.y < -0.01);
    assert!(slow == rig.outcome(&keys, &steady(120, 1)));
}

#[test]
fn combat_hears_short_acts_between_two_draws() {
    let mut rig = Rig::new(mannequins());
    // One slow draw covers a whole press, drag and release.
    let acts = [
        (0.021, Act::Strike(true)),
        (
            0.034,
            Act::Point {
                motion: Vec2::new(90., 20.),
                turn: Vec2::ZERO,
            },
        ),
        (0.058, Act::Strike(false)),
        // Released again before the next step begins.
        (0.0601, Act::Key(K::KeyW, true)),
        (0.0612, Act::Key(K::KeyW, false)),
    ];
    let slow = rig.outcome(&acts, &[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]);
    assert_eq!(rig.bout.duel.tally()[0].0, 1);
    assert!(rig.view.eye.y < -0.0005, "a tap was lost {}", rig.view.eye);
    let mut times = steady(240, 1);
    times.truncate(192);
    assert!(rig.outcome(&acts, &times) == slow);
}

#[test]
fn combat_shows_motion_evenly_and_the_view_at_once() {
    let mut rig = Rig::new(mannequins());
    // Aside, for he slows down before he walks into the other man.
    let acts = [(0.1, Act::Key(K::KeyD, true))];
    let mut acts = acts.iter();
    let mut last = 0.;
    let mut speeds = vec![];
    // Three draws fall between two steps. None may repeat or jump.
    for i in 1..=360 {
        let shown = rig.draw(f64::from(i) / 360., &mut acts);
        let x = shown.control.eye.x;
        let root = shown.frames[0].root.x;
        assert!((root - x).abs() < 0.04, "body left its footing");
        if i > 180 {
            speeds.push((last - x) * 360.);
        }
        last = x;
    }
    let mean = speeds.iter().sum::<f32>() / speeds.len() as f32;
    assert!((0.9..1.4).contains(&mean), "{mean} m/s");
    let even = speeds.iter().all(|speed| (speed / mean - 1.).abs() < 0.14);
    assert!(even, "{speeds:.2?}");
    // A turn is visible before any step has used it, and counts once.
    let look = |x| Act::Point {
        motion: Vec2::X,
        turn: Vec2::new(x, 0.),
    };
    let before = rig.view.forward;
    let acts = [(1.0001, look(0.1))];
    let mut acts = acts.iter();
    let turned = rig.draw(1.0004, &mut acts).control.forward;
    let angle = before.truncate().angle_to(turned.truncate()).abs();
    assert!((0.12..0.14).contains(&angle), "{angle}");
    // The view goes a little along with the man he walks round.
    let later = rig.draw(1.03, &mut acts).control.forward;
    assert!(later.distance(turned) < 0.03, "{}", later.distance(turned));
    // Paused draws show the very same moment.
    let held = rig.draw(1.03, &mut acts);
    let again = rig.draw(1.03, &mut acts);
    assert_eq!(held.control, again.control);
    assert_eq!(held.frames[1].joints, again.frames[1].joints);
}

/// Export the encounter at 60 Hz for `tools/combat/loads.py`.
#[test]
#[ignore = "two fitted adult residents and their local anatomy fields"]
fn combat_showroom_replay() {
    let mut rig = Rig::new(fitted());
    let dir = env::var_os("ENGLANDRPG_ARM_DUMP").map(PathBuf::from);
    if let Some(dir) = &dir {
        std::fs::create_dir_all(dir).unwrap();
    }
    let script = encounter(&QUICK);
    // In the last one the opponent never sees a stroke coming.
    for (name, grip, parries) in [
        ("pair-60-100", 100, true),
        ("pair-60-25", 25, true),
        ("open-60-100", 100, false),
    ] {
        rig.bout.duel.grip(grip);
        rig.parries = parries;
        // Every run is the same fight, so the quickest time for each draw is
        // free of whatever else this computer was doing.
        let mut spent = [f32::MAX; 360];
        for _ in 0..5 {
            rig.restart();
            let mut acts = script.iter();
            for (i, least) in spent.iter_mut().enumerate() {
                let before = Instant::now();
                rig.draw((i + 1) as f64 / 60., &mut acts);
                *least = least.min(before.elapsed().as_secs_f32() * 1e6);
            }
        }
        rig.restart();
        let mut output = dir
            .as_ref()
            .map(|dir| BufWriter::new(File::create(dir.join(format!("{name}.ndjson"))).unwrap()));
        let mut acts = script.iter();
        let mut peak = [0f32; 2];
        for i in 1..=360 {
            rig.draw(f64::from(i) / 60., &mut acts);
            let duel = &rig.bout.duel;
            for (p, v) in peak.iter_mut().zip(duel.sound()) {
                *p = p.max(v);
            }
            if let Some(out) = &mut output {
                duel.export_poses(out).unwrap();
            }
        }
        println!(
            "{name} blade {:.2} m/s slip {:.1} mm  {:?}  {:.0} us a draw, 95% under {:.0}, worst {:.0}",
            peak[0],
            peak[1],
            rig.bout.duel.tally(),
            spent.iter().sum::<f32>() / 360.,
            sorted(&mut spent, 0.95),
            sorted(&mut spent, 1.),
        );
        if let Some(dir) = &dir {
            std::fs::write(
                dir.join(format!("{name}.json")),
                rig.bout.duel.report().to_string(),
            )
            .unwrap();
        }
    }
}
