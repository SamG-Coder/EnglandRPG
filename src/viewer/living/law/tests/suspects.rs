//! He has killed somebody and nobody has seen it, without a picture.
use super::*;
use crate::{
    combat::tests::shells,
    parish::{Act, Days, How, Known, Reason, words as book},
};
use hunt::{ends_at_the_block, far, foes, hears, is_case, strides, waits};
use std::collections::BTreeSet;

/// Nicholas stands before him. Alan works near them and the constable far away,
/// both with their backs to them.
const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, -28], [0, 28]] }],
    "places": [
    { "id": "one", "at": [0, 2], "faces": [0, -1], "does": "work", "basis": "C" },
    { "id": "two", "at": [2, NEAR], "faces": [0, 1], "does": "work", "basis": "C" },
    { "id": "three", "at": [-1, -26], "faces": [0, -1], "does": "work", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "one", "basis": "C", "legs": [
        { "from": 0, "to": "one" }, { "from": 13, "to": "one" }] },
    { "id": "two", "basis": "C", "legs": [
        { "from": 0, "to": "two" }, { "from": 13, "to": "two" }] },
    { "id": "three", "basis": "C", "legs": [
        { "from": 0, "to": "three" }, { "from": 13, "to": "three" }] }
], "rounds": [
    { "who": "nicholas", "pace": 1.25, "work": "one" },
    { "who": "alan", "pace": 1.35, "work": "two" },
    { "who": "henry-rogerson", "pace": 1.3, "work": "three" }
] }"#;

/// A wall across the lane, between Alan and the others if he works near them.
const WALL: [f32; 4] = [-4., 6., 6., 6.3];

/// Alan works so many metres up the lane.
fn lane(near: f32, hour: f64) -> Stage {
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
    let floor = floor.with_solids(&[WALL]);
    let places = PLACES.replace("NEAR", &near.to_string());
    let rounds = Box::leak(Box::new(Rounds::of(&places, ROUNDS).unwrap()));
    let duel = shells(&[0.015, -0.035, 0.06, 0.02]).0;
    let cast = ["william", "nicholas", "alan", "henry-rogerson"];
    let mut it = Stage::of(duel, &cast, rounds, floor, Vec2::ZERO);
    it.living.go_on_to(hour);
    it.view.forward = Vec3::Y;
    it.run(60., 1.);
    it
}

/// He kills Nicholas.
fn kills(it: &mut Stage) {
    it.bout.duel.fells(1, 0, Did::Killed);
    it.run(60., 0.1);
    let parish = &it.living.parish;
    assert_eq!(parish.deeds.len(), 1);
    assert!(parish.deeds[0].what == What::Killed && parish.man.blood.is_some());
    assert!(parish.is_dead("nicholas") && !parish.buried.contains("nicholas"));
}

fn known<'a>(it: &'a Stage, who: &str) -> Option<&'a Known> {
    it.living.parish.deeds[0].known.get(who)
}

/// This one has found him, and that speaks against the player.
fn finds(it: &mut Stage, who: &str, why: &[Reason]) {
    let parish = &mut it.living.parish;
    assert!(parish.finds_dead(0, who));
    for why in why {
        parish.minds(0, who, *why);
    }
}

#[test]
fn whoever_is_near_hears_him_die_and_comes_to_look() {
    let mut all = vec![];
    for hz in [30f32, 60., 144.] {
        let mut it = lane(9., 10.);
        kills(&mut it);
        let alan = known(&it, "alan").expect("he has heard nothing");
        assert_eq!((&alan.how, alan.who), (&How::Heard, false));
        assert!(known(&it, "henry-rogerson").is_none());
        let said = hears(&mut it, hz, "a dead man");
        assert!(said.len() == 1 && said[0].starts_with("Alan: "), "{said:?}");
        assert!(said[0].contains("Nicholas"), "{said:?}");
        assert_eq!(known(&it, "alan").unwrap().how, How::Found);
        // The constable hears him call, and comes.
        assert!(known(&it, "henry-rogerson").is_some());
        let comes = waits(&mut it, hz, |it| {
            known(it, "henry-rogerson").unwrap().how != How::Heard
        });
        assert!(foes(&it).is_empty() && !it.living.parish.is_hunted());
        all.push(comes);
    }
    assert!(all.iter().all(|it| (it - all[0]).abs() < 1.), "{all:?}");
}

#[test]
fn a_dead_man_lies_there_until_somebody_comes_near() {
    let mut it = lane(27., 10.);
    kills(&mut it);
    // He goes away, and nobody has heard or seen anything.
    it.moves(Vec2::new(-20., -4.));
    it.run(30., 30.);
    let deed = &it.living.parish.deeds[0];
    assert!(deed.is_lost() && deed.known.is_empty());
    let place = deed.place();
    assert!(it.bout.duel.lies(1) && place.distance(Vec2::new(0., 2.)) < 1.5);
    // Alan goes that way.
    let on = minds::go(Vec2::new(9., -6.), 0.5, 1.4);
    for _ in 0..40 * 30 {
        if it.living.parish.deeds[0].found.is_some() {
            break;
        }
        it.living.parish.errands.insert("alan".into(), on);
        it.draw(1. / 30.);
    }
    assert_eq!(known(&it, "alan").unwrap().how, How::Found);
    assert!(it.at(2).distance(place) > 3., "he sees him from afar");
    // An hour later they have carried him to the church, but not before
    // somebody's eyes.
    let deed = &mut it.living.parish.deeds[0];
    deed.found = deed.found.map(|at| at.after(-3700.));
    it.view.forward = (place - it.view.eye.truncate()).extend(0.).normalize();
    it.run(30., 1.);
    assert!(!it.living.parish.buried.contains("nicholas"));
    it.view.forward = -it.view.forward;
    it.run(30., 0.2);
    assert!(it.living.parish.buried.contains("nicholas"));
}

#[test]
fn he_is_missed_at_table_and_they_look_for_him() {
    // The hour at which he sits at table.
    let all = Rounds::all();
    let smith = all.number("nicholas").unwrap();
    let eats = |hour: &f64| {
        let time = night::day(5, *hour);
        all.whereabouts(&Days::around(time), smith, time).1 == Some(Act::Eat)
    };
    let supper = (0..20).map(|i| 15. + 0.25 * f64::from(i)).find(eats);
    let mut it = lane(27., supper.expect("he never eats"));
    kills(&mut it);
    it.moves(Vec2::new(-20., -4.));
    it.run(30., 5.);
    let deed = &mut it.living.parish.deeds[0];
    assert!(deed.missed.is_none(), "he may still come");
    deed.when = deed.when.after(-1800.);
    it.run(30., 1.);
    let place = it.living.parish.deeds[0].place();
    let to = |it: &Stage| {
        it.living
            .parish
            .errands
            .get("henry-rogerson")
            .map(|it| it.to)
    };
    assert!(it.living.parish.deeds[0].missed.is_some());
    let first = Vec2::from(to(&it).expect("nobody looks for him"));
    assert!(
        first.distance(place) > 5.,
        "first where he should have been"
    );
    let deed = &mut it.living.parish.deeds[0];
    deed.missed = deed.missed.map(|at| at.after(-1000.));
    it.run(30., 1.);
    assert_eq!(to(&it), Some(place.to_array()));
    let said = hears(&mut it, 30., "a dead man");
    let calls = said.iter().any(|said| is_case(&it, said, "where is he"));
    assert!(calls, "{said:?}");
}

/// He stands beside him with blood on him when those come who have found him.
fn is_asked(hz: f32) -> Stage {
    let mut it = lane(27., 10.);
    kills(&mut it);
    let deed = &mut it.living.parish.deeds[0];
    deed.when = deed.when.after(-60.);
    finds(&mut it, "alan", &[Reason::With]);
    finds(&mut it, "henry-rogerson", &[Reason::With, Reason::Blood]);
    until(
        &mut it,
        hz,
        "Nicholas is dead. There's blood on you. Give me your sword and come with us.",
    );
    listen(&mut it, hz, 1.);
    assert_eq!(it.living.hint(), "X   Go with him       N   Refuse");
    // He finds no sleep and cannot wait until it is over.
    assert!(it.living.parish.is_accused());
    let sure = |who| known(&it, who).is_some_and(|it| it.is_sure() && !it.who);
    assert!(sure("alan") && sure("henry-rogerson"));
    assert!(foes(&it).is_empty() && it.living.parish.sought());
    it
}

#[test]
fn they_come_for_him_together_and_he_goes_with_them() {
    for hz in [30f32, 60., 144.] {
        let mut it = is_asked(hz);
        waits(&mut it, hz, |it| far(it, 2) < 5. && far(it, 3) < 2.5);
        assert!(it.press(K::KeyX));
        ends_at_the_block(&mut it, hz, "Nicholas");
    }
}

#[test]
fn whoever_does_not_go_with_them_has_them_against_him() {
    for (n, hz) in [(0, 30f32), (1, 60.), (2, 144.), (3, 30.), (3, 144.)] {
        let mut it = is_asked(hz);
        let mut all = vec!["alan", "henry-rogerson"];
        match n {
            0 => assert!(it.press(K::KeyN)),
            1 => it.living.parish.man.drawn = true,
            2 => strides(&mut it, hz, Vec2::new(-2.6, 0.), 6.),
            _ => {
                // Alan goes down from a blow with the fist.
                it.bout.duel.fells(2, 0, Did::Struck);
                all.remove(0);
            }
        }
        waits(&mut it, hz, |it| foes(it) == all);
        assert!(it.living.parish.is_hunted() && it.living.parish.sought());
        waits(&mut it, hz, |it| it.living.hint() == "X   Give up");
    }
}

#[test]
fn with_one_reason_the_constable_only_asks_what_he_knows() {
    for says in [true, false] {
        let mut it = lane(27., 10.);
        kills(&mut it);
        it.living.parish.man.blood = None;
        it.moves(Vec2::new(-20., -4.));
        it.living.parish.deeds[0].when = it.living.parish.now.after(-7200.);
        finds(&mut it, "henry-rogerson", &[Reason::With]);
        it.moves(Vec2::new(-1., -20.));
        it.living
            .parish
            .call("henry-rogerson", Vec2::new(-1., -20.), 60.);
        until(
            &mut it,
            60.,
            "Nicholas is dead. You were with him before it happened. What do you know about it?",
        );
        listen(&mut it, 60., 1.);
        let answers = "X   Say that you know nothing       N   Say nothing";
        assert_eq!(it.living.hint(), answers);
        assert!(it.press(if says { K::KeyX } else { K::KeyN }));
        let next = if says {
            "Then I'll have to ask the others. Stay in the village until I've done that."
        } else {
            "Give me your sword and come with us."
        };
        until(&mut it, 60., next);
        assert_eq!(it.living.parish.is_accused(), !says);
        if says {
            // He has asked him, and does not ask again.
            it.run(60., 20.);
            assert!(it.living.parish.asked.is_none());
        }
    }
}

#[test]
fn whoever_suspects_him_says_why_and_does_not_talk_to_him() {
    let mut it = lane(27., 10.);
    kills(&mut it);
    it.living.parish.man.blood = None;
    it.living.parish.deeds[0].when = it.living.parish.now.after(-7200.);
    finds(&mut it, "alan", &[Reason::Drew]);
    // He has been with the dead man and is back at his work.
    let now = it.living.parish.now;
    let known = it.living.parish.deeds[0].known.get_mut("alan").unwrap();
    known.lost = Some(now.after(-1000.));
    let by = it.at(2) + Vec2::new(0., -1.6);
    it.moves(by);
    it.living.parish.call("alan", by, 30.);
    let why = "Nicholas is dead. You had your sword out that day. You keep away from me.";
    until(&mut it, 60., why);
    listen(&mut it, 60., 6.);
    it.view.forward = (it.at(2) - by).extend(0.).normalize();
    waits(&mut it, 60., |it| it.living.hint() == "X   Talk to Alan");
    assert!(it.press(K::KeyX));
    it.draw(1. / 60.);
    let said = it.living.cue().unwrap().0;
    assert!(is_case(&it, said, "thinks that he has killed"), "{said}");
}

#[test]
fn whoever_sees_him_later_calls_the_others() {
    let mut it = lane(27., 10.);
    kills(&mut it);
    it.moves(Vec2::new(-1., 20.));
    finds(&mut it, "alan", &[Reason::Wounded]);
    finds(&mut it, "henry-rogerson", &[Reason::Wounded]);
    let parish = &mut it.living.parish;
    parish.convicts(0);
    let now = parish.now;
    for known in parish.deeds[0].known.values_mut() {
        known.lost = Some(now.after(-600.));
    }
    it.run(30., 2.);
    assert!(foes(&it).is_empty());
    // Alan turns round.
    let him = it.view.eye.truncate();
    it.living.parish.call("alan", him, 60.);
    hears(&mut it, 30., "there he is");
    let known = known(&it, "henry-rogerson").unwrap();
    assert!(known.lost.is_none() && Vec2::from(known.there).distance(him) < 0.5);
    waits(&mut it, 30., |it| foes(it).len() == 2);
}

/// With everybody who lives there: while nobody has found the smith, and when
/// everybody knows it and suspects him.
#[test]
#[ignore = "requires a prepared Village"]
fn the_whole_village_thinks_of_him() {
    let cast = ["william", "nicholas", "alan", "henry-rogerson"];
    let mut it = Stage::whole(&cast, Vec2::new(-10.75, 32.25));
    it.living.go_on_to(14.);
    it.draw(1. / 60.);
    costs(&mut it, "nothing has happened", None);
    it.living
        .parish
        .folk
        .values_mut()
        .for_each(|it| it.called = None);
    it.bout.duel.fells(1, 0, Did::Killed);
    it.draw(1. / 60.);
    // Nobody finds him for as long as this takes.
    let deed = &mut it.living.parish.deeds[0];
    deed.when = deed.when.after(-60.);
    costs(&mut it, "he lies there", None);
    let parish = &mut it.living.parish;
    for who in parish.folk.keys().cloned().collect::<Vec<_>>() {
        parish.finds_dead(0, &who);
        parish.minds(0, &who, Reason::With);
        parish.minds(0, &who, Reason::Drew);
    }
    costs(&mut it, "they come for him", None);
    let known = it.living.parish.deeds[0].known.len();
    println!("{known} know of it");
    assert!(known > 80 && it.living.parish.is_accused());
}

#[test]
fn every_line_about_a_death_is_short() {
    let all: BTreeSet<&str> = [
        "a dead man",
        "he lies there",
        "where is he",
        "there he is",
        "knows that he has killed",
        "thinks that he has killed",
    ]
    .into_iter()
    .flat_map(|case| book::all(case, "henry-rogerson"))
    .collect();
    assert!(all.len() > 12);
    for line in all {
        // The name of whoever says it, and that of the dead man.
        assert!(line.len() + 24 < 100, "{line}");
    }
}
