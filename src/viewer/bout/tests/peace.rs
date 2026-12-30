//! Into a fight and out of it again, by the same keys and pointer as in
//! play.
use super::*;
use crate::combat::Truce;

/// Turn the view by `angle` to the right over a third of a second.
fn sweep(from: f64, angle: f32) -> impl Iterator<Item = (f64, Act)> {
    (0..20).map(move |i| (from + f64::from(i) / 60., look(angle / 20., 0.)))
}

fn key(from: f64, key: K, down: bool) -> (f64, Act) {
    (from, Act::Key(key, down))
}

/// What one image shows of the player: his pace over the ground, how far
/// his hips point away from where he goes, how far the other man is from the
/// middle of the view, whether he is on guard and how high the point of his
/// sword is. Angles in degrees.
struct Seen {
    pace: f32,
    aside: f32,
    off: f32,
    guard: bool,
    tip: f32,
}

/// Play these acts at 60 images a second.
fn play(rig: &mut Rig, mut acts: Vec<(f64, Act)>, seconds: u32) -> Vec<Seen> {
    acts.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut acts = acts.iter();
    let mut last: Option<Vec2> = None;
    (steady(60, seconds).into_iter())
        .map(|t| {
            let shown = rig.draw(t, &mut acts);
            let [man, other] = [0, 1].map(|k| shown.frames[k].root.truncate());
            let moved = last.replace(man).map_or(Vec2::ZERO, |p| man - p) * 60.;
            let front = shown.frames[0].facing.unwrap() * Vec3::NEG_Y;
            let view = shown.control.forward.truncate();
            let turned = |a: Vec2, b: Vec2| {
                let b = b.normalize_or_zero();
                a.normalize_or_zero().angle_to(b).abs().to_degrees()
            };
            Seen {
                pace: moved.length(),
                aside: if moved.length() > 0.3 {
                    turned(front.truncate(), moved)
                } else {
                    0.
                },
                off: turned(view, other - man),
                guard: rig.bout.duel.on_guard(),
                tip: rig.bout.duel.stance().0,
            }
        })
        .collect()
}

/// He lets go of a man he is locked on to and turns the view away. He leaves
/// the fight at once, lowers the sword, and walks and runs where he looks.
#[test]
fn combat_he_turns_away_and_goes_his_way() {
    let mut rig = Rig::new(mannequins());
    rig.bout.duel.lock(true);
    let mut acts: Vec<_> = sweep(0.5, 2.6).collect();
    acts.extend([
        (0.47, Act::Lock),
        key(1.6, K::KeyW, true),
        key(3., K::ShiftLeft, true),
        key(4.6, K::ShiftLeft, false),
        key(4.6, K::KeyW, false),
    ]);
    let seen = play(&mut rig, acts, 6);
    assert!(seen[..29].iter().all(|s| s.guard && s.off < 5.));
    assert!(seen[55..].iter().all(|s| !s.guard), "he stays on guard");
    assert!(seen[55].off > 90., "the view turned {:.0}", seen[55].off);
    let (walk, run) = (&seen[130..175], &seen[215..270]);
    // At peace he walks at 1.6 m/s. His hips go ahead and fall back a little
    // with every step.
    for (seen, speed, sway) in [(walk, 1.6, 0.25), (run, 4., 0.45)] {
        let pace = seen.iter().map(|s| s.pace).sum::<f32>() / seen.len() as f32;
        assert!((pace - speed).abs() < 0.15, "he goes at {pace:.2} m/s");
        assert!(seen.iter().all(|s| (s.pace - pace).abs() < sway));
    }
    let aside = (walk.iter().chain(run)).fold(0f32, |m, s| m.max(s.aside));
    assert!(aside < 14., "he goes {aside:.0} degrees aside");
    let tip = (walk.iter().chain(run)).fold(0f32, |m, s| m.max(s.tip));
    assert!(tip < 0.75, "the point is still at {tip:.2} m");
}

/// Without a lock he only has to look somewhere else for a moment.
#[test]
fn combat_a_look_aside_ends_a_fight_without_a_lock() {
    let mut rig = Rig::new(mannequins());
    let seen = play(&mut rig, sweep(0.5, 0.6).collect(), 3);
    assert!(seen.iter().all(|s| s.guard), "a glance is no farewell");
    rig.restart();
    let seen = play(&mut rig, sweep(0.5, 1.6).collect(), 3);
    assert!(!seen[90].guard && !seen[179].guard);
}

/// However far he pushes the mouse, the view stays with the man he is locked on
/// to. It only goes to the arm that the mouse has picked, a little beside him.
#[test]
fn combat_no_push_lets_go_of_him() {
    for angle in [0.5, 2.6, -2.6] {
        let mut rig = Rig::new(mannequins());
        rig.bout.duel.lock(true);
        let seen = play(&mut rig, sweep(0.5, angle).collect(), 4);
        let most = seen.iter().fold(0f32, |m, s| m.max(s.off));
        println!("pushed by {angle}, the view is {most:.1} degrees off him");
        assert!(seen.iter().all(|s| s.guard) && most < 16., "{most:.0}");
        assert!(rig.bout.duel.foe().is_some());
    }
}

/// An enemy in front of him has him on guard again. One who is behind him
/// or whom he turns away from has not.
#[test]
fn combat_an_enemy_before_him_puts_him_on_guard() {
    let mut rig = Rig::at_peace(mannequins());
    let calm = play(&mut rig, vec![], 2);
    assert!(calm.iter().all(|s| !s.guard), "nobody threatens him");
    rig.restart();
    rig.bout.duel.skill(0.);
    let mut seen = vec![];
    let away: Vec<_> = sweep(1.5, 2.6).collect();
    let mut acts = away.iter();
    for (i, t) in steady(60, 5).into_iter().enumerate() {
        rig.bout.duel.rouse();
        // From the fourth second on he turns to where the enemy is now.
        let shown = rig.draw(t, &mut acts);
        if i >= 210 && !rig.bout.duel.on_guard() {
            let [man, other] = [0, 1].map(|k| shown.frames[k].root.truncate());
            let to = (other - man).normalize_or_zero();
            let off = to.angle_to(shown.control.forward.truncate());
            rig.bout
                .hear(look(off.clamp(-0.12, 0.12), 0.), Duration::ZERO, 0.);
        }
        seen.push(rig.bout.duel.on_guard());
    }
    assert!(!seen[5] && seen[80], "he does not see the enemy");
    assert!(!seen[125] && !seen[205], "the enemy draws him back");
    assert!(seen[290], "he looks at him again and stays at peace");
}

/// The button alone brings the sword up, and the cut comes.
#[test]
fn combat_a_cut_begins_a_fight() {
    let mut rig = Rig::at_peace(mannequins());
    let mut acts = vec![(1., Act::Strike(true)), (1.7, Act::Strike(false))];
    acts.extend((0..10).map(|i| {
        let motion = Vec2::new(14., 6.);
        let turn = Vec2::ZERO;
        (1.02 + 0.01 * f64::from(i), Act::Point { motion, turn })
    }));
    let seen = play(&mut rig, acts, 3);
    assert!(!seen[55].guard && seen[55].tip < 0.75);
    assert!(seen[70].guard && seen[95].tip > 1.);
    assert_eq!(rig.bout.duel.tally()[0].0, 1, "no cut");
}

/// Away from the fight, back at a run with a cut, on every display.
fn there_and_back() -> Vec<(f64, Act)> {
    let mut acts: Vec<_> = sweep(0.4, 2.2).chain(sweep(2.6, -2.2)).collect();
    acts.extend([
        (0.35, Act::Lock),
        key(0.9, K::KeyW, true),
        key(1.4, K::ShiftLeft, true),
        (2.9, Act::Strike(true)),
        (3.7, Act::Strike(false)),
        key(4.4, K::ShiftLeft, false),
        key(4.4, K::KeyW, false),
    ]);
    acts.extend((0..14).map(|i| (3.05 + 0.015 * f64::from(i), look(0.03, 0.02))));
    acts.sort_by(|a, b| a.0.total_cmp(&b.0));
    acts
}

#[test]
fn combat_leaving_and_coming_back_is_the_same_on_every_display() {
    let mut rig = Rig::new(mannequins());
    let acts = there_and_back();
    // He lets go of him each time, so he has to begin with a lock.
    rig.bout.duel.lock(true);
    let expected = rig.outcome(&acts, &steady(120, 6));
    assert_eq!(rig.bout.duel.tally()[0].0, 1, "{}", expected.0);
    for times in [steady(30, 6), steady(75, 6), steady(144, 6), uneven(5, 6.)] {
        rig.bout.duel.lock(true);
        assert!(rig.outcome(&acts, &times) == expected);
    }
}

/// Under a truce no key and no button starts a fight, whichever of the two
/// has a sword, and the other man stays where he was put. When it is over he
/// can go on guard as before.
#[test]
fn combat_a_truce_keeps_the_peace() {
    let mut rig = Rig::at_peace(mannequins());
    let eye = Vec3::new(0., -1.6, crate::footing::EYE);
    for armed in [[false, true], [true, false]] {
        rig.bout.duel.agree(Some(Truce {
            eye,
            look: Vec2::Y,
            armed,
            free: false,
        }));
        rig.restart();
        let mut acts = encounter(&QUICK);
        acts.retain(|(_, act)| !matches!(act, Act::Key(..)));
        acts.extend([(0.1, Act::Lock), (1.3, Act::Lock)]);
        let seen = play(&mut rig, acts, 5);
        assert!(seen.iter().all(|s| !s.guard), "he goes on guard: {armed:?}");
        let duel = &rig.bout.duel;
        for (swings, contacts, stands) in duel.tally() {
            assert!(swings == 0 && contacts == 0 && stands, "{armed:?}");
        }
        assert!(!duel.armed() && duel.hint().is_empty());
        assert_eq!(duel.bare(), !armed[0]);
        let (at, look) = duel.other();
        assert!(at.distance(eye) < 0.01 && look.angle_to(Vec2::Y).abs() < 0.1);
    }
    rig.bout.duel.agree(None);
    rig.restart();
    let seen = play(&mut rig, vec![(0.1, Act::Lock)], 2);
    assert!(seen[60..].iter().all(|s| s.guard), "no fight after a truce");
}

/// He turns the view by this much within a third of a second while he stands,
/// walks or runs, and strikes so long after he began to. How far the handle
/// was on its way out of his hand at most, up to one, and whether he stayed on
/// his feet.
fn turned_round(pace: usize, angle: f32, strikes: Option<f64>) -> (f64, bool) {
    let mut rig = Rig::new(mannequins());
    let from = 1.8;
    let mut acts: Vec<_> = sweep(0.3, 2.2).chain(sweep(from, angle)).collect();
    let keys = [key(0.8, K::KeyW, true), key(1., K::ShiftLeft, true)];
    acts.extend(keys.into_iter().take(pace));
    if let Some(after) = strikes {
        let at = from + after;
        acts.extend([(at, Act::Strike(true)), (at + 0.8, Act::Strike(false))]);
        acts.extend((0..14).map(|i| (at + 0.15 + 0.015 * f64::from(i), look(0.03, 0.02))));
    }
    acts.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut acts = acts.iter();
    let (mut most, mut stood) = (0f64, true);
    for t in steady(120, 4) {
        rig.draw(t, &mut acts);
        let his = &rig.bout.duel.report()["actors"][0];
        let grip = &his["grip"];
        let of = |name: &str| grip[name].as_f64().unwrap();
        most = most.max(of("slip_mm") / 26.).max(of("angle_deg") / 46.4);
        if grip["released"] == true {
            return (1., stood);
        }
        stood &= his["state"] == "Standing";
    }
    (most, stood)
}

#[test]
fn combat_a_quick_turn_costs_him_neither_his_sword_nor_his_feet() {
    let turns = [
        (0, 3., Some(0.1)),
        (0, -1.6, Some(0.1)),
        (1, 2.2, None),
        (1, -2.2, Some(0.3)),
        (2, -1.6, Some(0.3)),
        (2, 3., Some(0.1)),
        (2, -3., Some(0.5)),
        (2, 2.2, Some(0.3)),
    ];
    std::thread::scope(|scope| {
        for (pace, angle, strikes) in turns {
            scope.spawn(move || {
                let (most, stood) = turned_round(pace, angle, strikes);
                let said = format!(
                    "at pace {pace}, round by {angle}, striking after {strikes:?}: the handle is \
                     {most:.2} of the way out of his hand, on his feet {stood}"
                );
                println!("{said}");
                assert!(most < 0.9 && stood, "{said}");
            });
        }
    });
}
