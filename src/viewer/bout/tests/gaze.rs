//! How the view moves while he is locked on to a man. It starts and stops
//! softly, and it answers the mouse at once.
use super::*;

/// How the view is turned in each picture, in radians to the left and up.
fn turns(rig: &mut Rig, acts: Vec<(f64, Act)>, pictures: usize) -> Vec<[f32; 2]> {
    let mut acts = acts.iter();
    let start = rig.time;
    (1..=pictures)
        .map(|i| {
            let shown = rig.draw(start + i as f64 / 60., &mut acts).control.forward;
            [Vec2::NEG_Y.angle_to(shown.truncate()), shown.z.asin()]
        })
        .collect()
}

/// The hardest it is pushed, in radians a second a second.
fn push(seen: &[[f32; 2]]) -> f32 {
    let bend = |w: &[[f32; 2]], k: usize| (w[2][k] - 2. * w[1][k] + w[0][k]).abs() * 3600.;
    let all = seen.windows(3).flat_map(|w| [bend(w, 0), bend(w, 1)]);
    all.fold(0., f32::max)
}

#[test]
fn combat_the_view_comes_round_to_him_softly() {
    let mut rig = Rig::new(mannequins());
    turns(&mut rig, vec![(0.1, look(0.6, 0.))], 30);
    rig.bout.duel.lock(true);
    let seen = turns(&mut rig, vec![], 60);
    let last = seen[59][0].abs();
    println!("pushed {:.0} rad/s2, {last:.3} rad off", push(&seen));
    assert!(last < 0.03 && push(&seen) < 40.);
    // It does not swing past him.
    assert!(seen.iter().all(|it| it[0] < 0.04));
}

/// How fast the view turns at most, in radians a second.
fn most(seen: &[[f32; 2]]) -> f32 {
    let turns = seen.windows(2).map(|w| (w[1][0] - w[0][0]).abs() * 60.);
    turns.fold(0., f32::max)
}

/// The key takes hold of a man who stands at the edge of the picture and still
/// keeps the peace, and the next one lets go of him.
#[test]
fn combat_the_key_locks_on_to_a_man_at_peace() {
    let mut rig = Rig::at_peace(mannequins());
    turns(&mut rig, vec![(0.1, look(0.8, 0.))], 30);
    assert!(rig.bout.duel.foe().is_none());
    let seen = turns(&mut rig, vec![(0.51, Act::Lock)], 90);
    println!("{:.2} rad/s, pushed {:.0} rad/s2", most(&seen), push(&seen));
    assert!(rig.bout.duel.foe().is_some() && seen[89][0].abs() < 0.03);
    assert!(most(&seen) < 3.2 && push(&seen) < 40.);
    let at = rig.time;
    turns(&mut rig, vec![(at + 0.01, Act::Lock)], 3);
    assert!(rig.bout.duel.foe().is_none() && rig.bout.duel.on_guard());
    let before = turns(&mut rig, vec![], 1)[0];
    let at = rig.time;
    let seen = turns(&mut rig, vec![(at + 0.01, look(0.3, 0.))], 10);
    assert!((seen[9][0] - before[0]).abs() > 0.25, "{seen:?}");
}

/// The first stroke at somebody who stands beside his way does not tear the
/// view round to him.
#[test]
fn combat_the_view_stands_still_during_the_first_stroke() {
    let mut rig = Rig::at_peace(mannequins());
    rig.bout.duel.lock(true);
    let before = *turns(&mut rig, vec![(0.1, look(0.7, 0.))], 40)
        .last()
        .unwrap();
    let at = rig.time;
    let acts = vec![
        (at + 0.1, Act::Strike(true)),
        (at + 0.6, Act::Strike(false)),
    ];
    let seen = turns(&mut rig, acts, 45);
    assert!(rig.bout.duel.on_guard());
    let off = seen.iter().map(|it| (it[0] - before[0]).abs());
    assert!(off.fold(0., f32::max) < 0.02);
    let seen = turns(&mut rig, vec![], 120);
    println!("{:.2} rad/s, pushed {:.0} rad/s2", most(&seen), push(&seen));
    assert!(most(&seen) < 3.2 && push(&seen) < 40.);
}

#[test]
fn combat_the_view_follows_him_round_without_a_jerk() {
    let mut rig = Rig::new(mannequins());
    rig.bout.duel.lock(true);
    let keys = [(K::KeyD, 0.5, 1.6), (K::KeyA, 1.6, 2.7), (K::KeyW, 2.7, 3.)];
    let mut acts: Vec<(f64, Act)> = vec![];
    for (key, from, to) in keys {
        acts.push((from, Act::Key(key, true)));
        acts.push((to, Act::Key(key, false)));
    }
    acts.sort_by(|a, b| a.0.total_cmp(&b.0));
    let seen = turns(&mut rig, acts, 220);
    println!("pushed {:.1} rad/s2", push(&seen[2..]));
    assert!(push(&seen[2..]) < 30.);
}

#[test]
fn combat_the_view_answers_the_mouse_while_he_is_locked_on() {
    let mut rig = Rig::new(mannequins());
    rig.bout.duel.lock(true);
    let still = *turns(&mut rig, vec![], 40).last().unwrap();
    let at = rig.time;
    let sweep = |i: usize| (at + 0.01 + i as f64 / 60., look(0.015, 0.008));
    let seen = turns(&mut rig, (0..12).map(sweep).collect(), 40);
    // Within a tenth of a second it can be seen, and it stays with the choice.
    let (soon, last) = (seen[6], seen[39]);
    println!(
        "{still:?}, {soon:?} soon, {last:?} at last, {:.0}",
        push(&seen)
    );
    assert!(soon[0] < still[0] - 0.008 && last[0] < still[0] - 0.05);
    assert!(last[1] > still[1] + 0.02 && push(&seen) < 60.);
    assert!(rig.bout.duel.on_guard());
}
