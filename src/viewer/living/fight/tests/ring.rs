//! Everybody who is after him goes at him at once, in the village.
use super::{fists::blows, *};
use crate::parish::What;

const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[-20, 0], [20, 0]] }],
    "places": [
    { "id": "one", "at": [4, 1], "faces": [-1, 0], "does": "work", "basis": "C" },
    { "id": "two", "at": [-3.5, 3], "faces": [1, -1], "does": "work", "basis": "C" },
    { "id": "three", "at": [0.5, 5], "faces": [0, -1], "does": "work", "basis": "C" },
    { "id": "four", "at": [3, 4.5], "faces": [-1, -1], "does": "work", "basis": "C" },
    { "id": "five", "at": [-5, -1], "faces": [1, 0], "does": "work", "basis": "C" }
] }"#;
const CAST: [&str; 6] = [
    "william",
    "nicholas",
    "alan",
    "henry-rogerson",
    "john-carter",
    "john-adamson",
];
/// His mother and a boy are among these.
const OTHERS: [&str; 6] = [
    "william",
    "nicholas",
    "margaret",
    "hugh",
    "john-carter",
    "john-adamson",
];

/// These five stand round him, and nobody has a sword.
fn stage(cast: &[&'static str; 6]) -> Stage {
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
    let ids = ["one", "two", "three", "four", "five"];
    let days = ids.map(|id| {
        format!(
            r#"{{ "id": "{id}", "basis": "C", "legs": [
                {{ "from": 0, "to": "{id}" }}, {{ "from": 13, "to": "{id}" }}] }}"#
        )
    });
    let who = cast[1..].iter().zip(ids);
    let rounds: Vec<String> =
        (who.map(|(who, id)| format!(r#"{{ "who": "{who}", "pace": 1.3, "work": "{id}" }}"#)))
            .collect();
    let rounds = format!(
        r#"{{ "about": "", "days": [{}], "rounds": [{}] }}"#,
        days.join(","),
        rounds.join(",")
    );
    let rounds = Box::leak(Box::new(Rounds::of(PLACES, &rounds).unwrap()));
    let duel = shells(&[0.015, -0.035, 0.06, 0.02, -0.01, 0.04]).0;
    let mut it = Stage::of(duel, cast, rounds, floor, Vec2::ZERO);
    it.living.go_on_to(10.);
    it.living.parish.swords.clear();
    it.view.forward = Vec3::Y;
    it.run(60., 1.);
    it
}

/// He kills somebody who has no body here before the eyes of all of them.
fn kills(it: &mut Stage) {
    let at = it.view.eye - crate::footing::EYE * Vec3::Z;
    let parish = &mut it.living.parish;
    parish.did(What::Killed, Some("thomas-rede"), None, at);
}

fn foes(it: &Stage) -> usize {
    it.living.parish.fight.foes.len()
}

#[test]
fn everybody_who_is_after_him_strikes_at_him_until_he_gives_up() {
    for hz in [30f32, 60., 144.] {
        let mut it = stage(&CAST);
        kills(&mut it);
        let mut leaps = Leaps::default();
        let (mut apart, mut time) = (f32::MAX, 0.);
        while it.bout.duel.led().count() < 5 {
            it.draw(1. / hz);
            leaps.follow(&it);
            time += 1. / hz;
            assert!(time < 20., "only {} of them come", foes(&it));
        }
        let mut struck = 0;
        for _ in 0..(5. * hz) as usize {
            it.draw(1. / hz);
            leaps.follow(&it);
            for a in 1..CAST.len() {
                for b in 0..a {
                    apart = apart.min(it.at(a).distance(it.at(b)));
                }
            }
            struck = (1..CAST.len()).filter(|i| blows(&it, *i) > 0).count();
        }
        println!(
            "{hz} Hz: all there after {time:.1} s, {struck} have struck him, {apart:.2} m apart, \
             {:.3} m and {:.2} rad in one picture, he lies {}",
            leaps.way,
            leaps.turn,
            it.bout.duel.down()
        );
        assert!(struck >= 3 && apart > 0.5);
        assert!(leaps.way * hz < 6., "somebody leaps");
        // Once he has given up nobody strikes any more, and with nothing left
        // against him they go their way.
        it.bout.duel.give_up();
        it.living.parish.deeds.clear();
        it.draw(1. / hz);
        let hits = |it: &Stage| (1..CAST.len()).map(|i| blows(it, i)).sum::<usize>();
        it.run(hz, 0.4);
        let before = hits(&it);
        it.run(hz, 7.);
        assert_eq!(hits(&it), before, "{hz} Hz");
        assert_eq!(it.bout.duel.led().count(), 1, "{hz} Hz");
    }
}

/// Whoever has nothing against him keeps out of it, however near he is.
#[test]
fn nobody_else_takes_part() {
    let mut it = stage(&OTHERS);
    kills(&mut it);
    let mut most = 0;
    for _ in 0..300 {
        it.draw(1. / 60.);
        most = most.max(foes(&it));
    }
    assert_eq!(most, 3);
    assert!([2, 3].iter().all(|i| blows(&it, *i) == 0));
    assert!([1, 4, 5].iter().any(|i| blows(&it, *i) > 0));
}
