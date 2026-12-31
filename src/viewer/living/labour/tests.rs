//! Work at the forge, without a picture.
use super::*;
use crate::{
    parish::{Asked, Date, Moment, Thing, Wants},
    people::stroke::search::bends,
    viewer::{input, living::folk::tests::Stage},
};
use std::time::Duration;

const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[0, 12], [0, 45]] }],
    "places": [
    { "id": "smith-stand", "at": [-11.64, 29], "faces": [1, 0], "does": "work", "basis": "C" },
    { "id": "table", "at": [-10, 40], "faces": [1, 0], "does": "eat", "basis": "C" },
    { "id": "field", "at": [5, 20], "faces": [0, -1], "does": "work", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "smith", "basis": "C", "legs": [
        { "from": 0.2, "to": "smith-stand" }, { "from": 6, "to": "table" },
        { "from": 7, "to": "smith-stand" }, { "from": 11.6, "to": "table" }] },
    { "id": "out", "basis": "C", "legs": [
        { "from": 0.5, "to": "field" }, { "from": 12, "to": "field" }] }
], "rounds": [
    { "who": "nicholas", "pace": 1.25, "work": "smith" },
    { "who": "alan", "pace": 1.35, "work": "out" }
] }"#;

/// Two of them, and the player stands there. The first of them could fight.
pub(super) fn stage(cast: [&str; 3], eye: Vec2, hour: f64) -> Stage {
    let ends = [Vec2::new(-34., 8.), Vec2::new(20., 48.)];
    let floor = Footing::level(ends, eye).unwrap();
    let mut it = Stage::elsewhere(&cast, [PLACES, ROUNDS], floor, eye);
    let (year, month, day) = (1368, 9, 5);
    it.living.parish.now = Moment::at(Date { year, month, day }, hour);
    it.draw(0.);
    it
}

fn at(cast: &[&str; 3]) -> usize {
    cast.iter().position(|who| *who == MASTER).unwrap()
}

pub(super) const FIRST: [&str; 3] = ["william", "nicholas", "alan"];
pub(super) const LAST: [&str; 3] = ["william", "alan", "nicholas"];

/// How far somebody's hands were from what they held, and how far his wrists
/// and elbows were bent, by what was done at that time.
#[derive(Default)]
pub(super) struct Pains(std::collections::BTreeMap<String, [[[f32; 4]; 2]; 2]>);

impl Pains {
    pub fn feel(&mut self, it: &Stage, who: usize, missed: smithy::Missed, doing: String) {
        let walk = &it.living.systems.labour.walks[who];
        let worst = self.0.entry(doing).or_default();
        for i in [0, 1] {
            let [bend, roll, elbow] = bends(walk, &it.frames[who], i).map(f32::abs);
            let now = [missed[i].unwrap_or(0.), bend, roll, elbow];
            let worst = &mut worst[i][usize::from(missed[i].is_some())];
            *worst = std::array::from_fn(|k| worst[k].max(now[k]));
        }
    }

    /// Nothing of it hurts.
    pub fn judge(&self) {
        for (doing, hands) in &self.0 {
            println!("{doing:>12}: {hands:.3?}");
        }
        for (doing, hands) in &self.0 {
            for [free, holds] in hands {
                let within = |[missed, bend, roll, elbow]: [f32; 4], most: [f32; 3]| {
                    missed < 0.01 && bend < most[0] && roll < most[1] && elbow < most[2]
                };
                assert!(within(*holds, [40., 78., 136.]), "{doing}: {holds:?}");
                // On its way there an arm may be nearly straight for a moment.
                assert!(
                    within(*free, [50., 125., 130.]),
                    "{doing}: {free:?} before it"
                );
            }
        }
    }
}

#[test]
fn the_smith_makes_a_shoe_by_himself_and_it_never_hurts() {
    for (cast, hz, seen) in [(FIRST, 60., true), (LAST, 30., true), (LAST, 60., false)] {
        let eye = Vec2::new(-3., 24.);
        let mut it = stage(cast, eye, 8.);
        // The work goes on behind his back.
        let way = (HEARTH - eye).extend(0.) * if seen { 1. } else { -1. };
        it.view = chase::control(it.view.eye, way.normalize());
        let i = at(&cast);
        let (mut stages, mut pains, mut fast) = (vec![], Pains::default(), 0f32);
        let mut last: Option<[Vec3; 2]> = None;
        for k in 0..(260. * hz) as usize {
            it.draw(1. / hz);
            let labour = &it.living.systems.labour;
            let sight = &labour.sight;
            if stages.last() != Some(&sight.stage) {
                stages.push(sight.stage);
                println!("{:.1} s: stage {}", k as f32 / hz, sight.stage);
            }
            assert!(labour.works, "{} s", k as f32 / hz);
            // His hands are where they belong whenever he holds something.
            pains.feel(&it, i, sight.missed, labour.smithy.doing());
            let ends = [sight.tongs, sight.hammer].map(|m| m.transform_point3(Vec3::Z * 0.2));
            if let Some(last) = last.replace(ends) {
                for (a, b) in last.into_iter().zip(ends) {
                    fast = fast.max(a.distance(b) * hz);
                }
            }
        }
        println!("his tools go {fast:.1} m/s");
        if seen {
            pains.judge();
            assert!(fast < 9.);
        }
        // From a bar to a shoe, one stage after the other, and a new bar.
        let shoe = stages.iter().position(|it| *it == 8).expect("no shoe");
        assert!(stages[..=shoe].is_sorted() && stages.get(shoe + 1) == Some(&0));
    }
}

/// The player holds the button down, or lets it go.
fn pull(it: &mut Stage, down: bool) {
    it.bout.hear(input::Act::Strike(down), Duration::ZERO, 0.);
}

fn walk_away(it: &mut Stage) {
    it.press(K::KeyW);
    for _ in 0..600 {
        it.draw(1. / 60.);
        if !it.living.keeps_him() {
            return;
        }
    }
    panic!("he does not get away");
}

fn approach(it: &mut Stage, from: Vec2, post: Post) {
    it.moves(from);
    let [to, front] = post.place();
    let away = (to - from).normalize_or(front);
    it.view = chase::control(it.view.eye, away.extend(-0.1));
    it.draw(1. / 60.);
    it.draw(1. / 60.);
    assert!(it.press(K::KeyX), "nothing to take there");
    assert!(it.living.way().is_some(), "{}", it.living.hint());
}

/// He goes to this place of work and takes hold there.
fn take(it: &mut Stage, from: Vec2, post: Post) {
    approach(it, from, post);
    for _ in 0..1200 {
        it.draw(1. / 60.);
        if it.living.systems.labour.at.as_ref().is_some_and(At::has_it) {
            return;
        }
    }
    panic!("he does not get there: {}", it.living.hint());
}

#[test]
fn soles_at_each_post() {
    let mut it = stage(FIRST, Vec2::new(-15.8, 27.5), 7.5);
    let calling = Calling::of("smith").unwrap();
    assert_eq!(it.living.parish.serve(calling), Some(true));
    for _ in 0..calling.tasks[0].times {
        it.living.parish.did_task("coal");
    }
    for post in Post::ALL {
        let (from, limits) = match post {
            Post::Bellows => (Vec2::new(-15.6, 28.), [[4.1, 3.], [6.1, 13.]]),
            Post::Sledge => (Vec2::new(-9.4, 28.2), [[9.1, 6.], [11.9, 70.]]),
        };
        approach(&mut it, from, post);
        let mut feet = soles::Soles::new(&it, 0);
        feet.until(&mut it, |s| {
            s.living
                .systems
                .labour
                .at
                .as_ref()
                .is_some_and(|a| a.post == post && a.has_it())
        });
        pull(&mut it, true);
        feet.until(&mut it, |s| {
            let smithy = &s.living.systems.labour.smithy;
            match post {
                Post::Bellows => smithy.iron() >= heat::READY,
                Post::Sledge => smithy.is_striking(),
            }
        });
        feet.run(&mut it, 45);
        pull(&mut it, false);
        it.press(K::KeyW);
        feet.until(&mut it, |s| s.living.systems.labour.at.is_none());
        feet.check(&mut it, &format!("{post:?}"), limits);
    }
}

#[test]
fn whoever_asks_him_at_his_work_gets_his_answer_before_the_work() {
    let from = Vec2::new(-15.6, 28.);
    let mut it = stage(FIRST, Vec2::new(-15.8, 27.5), 7.5);
    let calling = Calling::of("smith").unwrap();
    assert_eq!(it.living.parish.serve(calling), Some(true));
    while (it.living.parish.next_task()).is_some_and(|task| task.id == "coal") {
        it.living.parish.did_task("coal");
    }
    take(&mut it, from, Post::Bellows);
    it.draw(1. / 60.);
    let blows = |it: &Stage| it.living.hint().starts_with("X   Hold to blow");
    assert!(blows(&it), "{}", it.living.hint());
    // The smith has seen his own whetstone with him.
    let parish = &mut it.living.parish;
    let stone = Thing {
        whose: Some(MASTER.into()),
        ..Thing::new("whetstone")
    };
    parish.lay(stone, from.extend(0.).into(), 0.);
    parish.take(parish.lying.len() - 1).unwrap();
    assert!(parish.man.put_away());
    let deed = parish.deeds.len() - 1;
    assert!(parish.finds(deed, MASTER, from));
    parish.asked = Some(Asked {
        who: MASTER.into(),
        deed,
        wants: Wants::Back,
    });
    for _ in 0..120 {
        it.draw(1. / 60.);
        assert!(!blows(&it) && it.living.parish.asked.is_some());
    }
    let line = "X   Give it back       N   Keep it       W   Let go";
    assert_eq!(it.living.hint(), line);
    assert!(it.press(K::KeyX) && it.living.parish.asked.is_none());
    assert!(!it.living.parish.deeds[deed].is_open());
    it.draw(1. / 60.);
    assert!(blows(&it), "{}", it.living.hint());
}

/// They lead him away from the bellows, and his hands do not stay there.
#[test]
fn whoever_is_led_away_lets_go_of_his_work() {
    let mut it = stage(FIRST, Vec2::new(-15.8, 27.5), 7.5);
    let calling = Calling::of("smith").unwrap();
    assert_eq!(it.living.parish.serve(calling), Some(true));
    while (it.living.parish.next_task()).is_some_and(|task| task.id == "coal") {
        it.living.parish.did_task("coal");
    }
    take(&mut it, Vec2::new(-15.6, 28.), Post::Bellows);
    it.draw(1. / 60.);
    assert!(it.living.systems.labour.at.is_some());
    it.living.parish.led = Some(crate::parish::Led {
        until: it.living.parish.now.next(5.),
        at: [[-15., 27.]; 2],
        line: String::new(),
        then: None,
    });
    it.draw(1. / 60.);
    assert!(it.living.systems.labour.at.is_none() && it.living.systems.labour.way().is_none());
}

#[test]
fn the_two_of_them_make_a_shoe_and_he_is_paid_for_the_day() {
    for cast in [FIRST, LAST] {
        let mut it = stage(cast, Vec2::new(-15.8, 27.5), 7.5);
        let calling = Calling::of("smith").unwrap();
        assert_eq!(it.living.parish.serve(calling), Some(true));
        while it
            .living
            .parish
            .next_task()
            .is_some_and(|task| task.id == "coal")
        {
            it.living.parish.did_task("coal");
        }
        let start = it.living.parish.now;
        let shoes = calling.tasks[1].times;
        let (mut seconds, mut pains) = (0., Pains::default());
        for _ in 0..2 * shoes {
            take(&mut it, Vec2::new(-15.6, 28.), Post::Bellows);
            pull(&mut it, true);
            while it.living.systems.labour.smithy.iron() < heat::READY {
                it.draw(1. / 60.);
                seconds += 1. / 60.;
                assert!(seconds < 600.);
                pains.feel(&it, 0, it.living.systems.labour.missed, "blows".into());
            }
            pull(&mut it, false);
            walk_away(&mut it);
            take(&mut it, Vec2::new(-9.4, 28.2), Post::Sledge);
            pull(&mut it, true);
            let done = it.living.systems.labour.sight.stage;
            let mut struck = false;
            loop {
                it.draw(1. / 60.);
                seconds += 1. / 60.;
                assert!(seconds < 600.);
                let labour = &it.living.systems.labour;
                struck |= labour.smithy.is_striking();
                if struck && !labour.smithy.is_busy() || it.living.parish.on_duty().is_err() {
                    break;
                }
                let doing = match labour.smithy.blow() {
                    Some(at) => format!("strikes {at:.1}"),
                    None => "waits".into(),
                };
                pains.feel(&it, 0, labour.missed, doing);
            }
            println!("{seconds:.0} s of work, stage {done} before it");
            pull(&mut it, false);
            walk_away(&mut it);
        }
        let hours = it.living.parish.now.since(start) / 3600.;
        println!("{shoes} shoes in {hours:.1} hours");
        assert!(
            it.living.parish.on_duty().is_err(),
            "{:?}",
            it.living.parish.service
        );
        pains.judge();
        assert!((1.0..6.).contains(&hours));
        assert!(it.living.parish.man.skills.way(parish::Skill::Smithing) > 0.);
    }
}
