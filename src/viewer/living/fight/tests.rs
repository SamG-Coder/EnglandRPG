//! The place against the player changes hands, without a picture.
mod fists;
mod ring;
use super::*;
use crate::{
    combat::tests::shells,
    parish::{Rounds, Thing},
    people::joint,
    viewer::input::Act,
};
use folk::tests::{CAST, Stage};
use std::time::Duration;

/// Two men work all day on either side of a lane, a few steps from each other.
const PLACES: &str = r#"{ "about": "", "lanes": [{ "name": "lane", "points": [[-20, 0], [20, 0]] }],
    "places": [
    { "id": "left", "at": [5, 2], "faces": [0, 1], "does": "work", "basis": "C" },
    { "id": "right", "at": [5, -2], "faces": [0, -1], "does": "work", "basis": "C" },
    { "id": "far", "at": [-24, 3], "faces": [0, 1], "does": "work", "basis": "C" }
] }"#;
const ROUNDS: &str = r#"{ "about": "", "days": [
    { "id": "one", "basis": "C", "legs": [
        { "from": 0, "to": "left" }, { "from": 13, "to": "far" }] },
    { "id": "other", "basis": "C", "legs": [
        { "from": 0, "to": "right" }, { "from": 13, "to": "far" }] }
], "rounds": [
    { "who": "nicholas", "pace": 1.25, "work": "one" },
    { "who": "alan", "pace": 1.35, "work": "other" }
] }"#;
const LEFT: Vec3 = Vec3::new(5., 2., 1.);
const RIGHT: Vec3 = Vec3::new(5., -2., 1.);

/// He stands in the lane between the two, at noon.
fn stage() -> Stage {
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
    let rounds = Box::leak(Box::new(Rounds::of(PLACES, ROUNDS).unwrap()));
    let duel = shells(&[0.015, -0.035, 0.06]).0;
    let mut stage = Stage::of(duel, &CAST, rounds, floor, Vec2::ZERO);
    stage.living.go_on_to(6.);
    stage
}

fn looks(stage: &mut Stage, at: Vec3) {
    let way = (at - stage.view.eye).truncate().normalize();
    stage.view.forward = way.extend(-0.1).normalize();
}

fn draws(stage: &mut Stage, drawn: bool) {
    stage.living.parish.man.drawn = drawn;
}

/// The key goes down or up from now on. Then it does what it does in the
/// village.
fn key(stage: &mut Stage, down: bool) {
    let act = Act::Key(K::KeyZ, down);
    stage.bout.hear(act, Duration::ZERO, 0.);
    if down {
        stage.press(K::KeyZ);
    }
}

fn with(stage: &Stage) -> &str {
    stage.living.parish.fight.with.as_deref().unwrap()
}

/// How far anybody of the two moves and how far a joint turns, at most, in
/// one picture. Eyes and lids are quicker than that by nature.
#[derive(Default)]
struct Leaps {
    last: Option<Vec<Frame>>,
    way: f32,
    turn: f32,
}

impl Leaps {
    fn follow(&mut self, stage: &Stage) {
        let now = &stage.frames;
        if let Some(old) = self.last.replace(now.clone()) {
            for (a, b) in old.iter().zip(now).skip(1) {
                self.way = self.way.max(a.root.distance(b.root));
                let still = 0..joint::finger(2, 0);
                for (a, b) in a.joints[still.clone()].iter().zip(&b.joints[still]) {
                    self.turn = self.turn.max(a.rotation.angle_between(b.rotation));
                }
            }
        }
    }
}

/// With his sword at his side nothing changes, whoever he looks at. With the
/// sword in his hand the one before him stands against him from the next
/// picture on, and nobody can see that anything has happened.
#[test]
fn whoever_he_faces_stands_against_him() {
    for hz in [30., 60., 144.] {
        let mut stage = stage();
        looks(&mut stage, RIGHT);
        stage.run(hz, 3.);
        assert_eq!((with(&stage), stage.bout.duel.second()), ("nicholas", 1));
        draws(&mut stage, true);
        looks(&mut stage, LEFT);
        stage.run(hz, 2.);
        assert_eq!((with(&stage), stage.bout.duel.second()), ("nicholas", 1));
        let before = [1, 2].map(|i| stage.at(i));
        let mut leaps = Leaps::default();
        for (at, who, second) in [
            (RIGHT, "alan", 2),
            (LEFT, "nicholas", 1),
            (RIGHT, "alan", 2),
        ] {
            leaps.follow(&stage);
            looks(&mut stage, at);
            for picture in 0..hz as usize {
                stage.draw(1. / hz);
                leaps.follow(&stage);
                if picture == 2 {
                    assert_eq!((with(&stage), stage.bout.duel.second()), (who, second));
                }
            }
        }
        println!(
            "{hz} pictures a second: {:.1} mm and {:.3} rad at most in one of them",
            1000. * leaps.way,
            leaps.turn
        );
        // They breathe and look at him, and stay where they are.
        assert!(leaps.way < 0.004 && leaps.turn < 3. / hz);
        for (i, was) in (1..).zip(before) {
            assert!(stage.at(i).distance(was) < 0.02);
        }
    }
}

/// Each has his own sword, and only whoever stands against him draws it. One
/// that somebody has lost is at his side again when nobody has seen it.
#[test]
fn everybody_has_his_own_sword() {
    let mut stage = stage();
    let swords = &mut stage.living.parish.swords;
    swords.insert("nicholas".into(), Thing::new("durham"));
    swords.insert("alan".into(), Thing::new("forfeit"));
    draws(&mut stage, true);
    looks(&mut stage, RIGHT);
    stage.run(60., 2.);
    let kinds = |stage: &Stage| [1, 2].map(|i| stage.bout.duel.sword(i));
    let side = |kind| (Some(kind), false);
    assert_eq!(kinds(&stage), [side("durham"), side("forfeit")]);
    stage.living.parish.fight.wants = Some("alan".into());
    stage.moves(Vec2::new(2.5, -2.));
    looks(&mut stage, RIGHT);
    stage.run(60., 2.5);
    assert!(stage.living.parish.fight.wants.is_none());
    assert_eq!(kinds(&stage), [side("durham"), (Some("forfeit"), true)]);
    // It falls out of his hand, and the player leaves.
    stage.bout.duel.lets_fall(2);
    stage.run(60., 1.);
    assert_eq!(kinds(&stage)[1], (Some("forfeit"), false));
    assert!(stage.bout.duel.lost_by(2).is_some());
    stage.moves(Vec2::new(-24., -2.));
    stage.run(60., 1.);
    assert!(stage.bout.duel.lost_by(2).is_none());
    assert_eq!(kinds(&stage)[1], side("forfeit"));
}

/// Whoever has neither eaten nor slept has less strength in a fight. Of the
/// first hours he feels nothing.
#[test]
fn hunger_and_a_sleepless_night_weaken_him() {
    let mut stage = stage();
    let mut left = |hunger, tired| {
        let body = &mut stage.living.parish.man.body;
        (body.hunger, body.tired) = (hunger, tired);
        stage.draw(1. / 60.);
        stage.bout.duel.vigour()
    };
    assert_eq!(left(0.3, 0.), 1.);
    assert!(left(1., 1.) < 0.7);
}

#[test]
fn the_cutlers_trade_puts_the_edge_back_on_a_dull_sword() {
    let mut stage = stage();
    draws(&mut stage, true);
    stage.run(60., 2.);
    let mut stroke = |worn| {
        stage.living.parish.man.sword.as_mut().unwrap().worn = worn;
        stage.draw(1. / 60.);
        stage.bout.duel.vigour()
    };
    assert!(stroke(0.6) < stroke(0.));
}

/// What he has practised is in his arm from then on.
#[test]
fn practice_goes_with_him_into_a_fight() {
    let mut stage = stage();
    let knows = |stage: &mut Stage| {
        stage.draw(1. / 60.);
        stage.bout.duel.trained()
    };
    assert_eq!(knows(&mut stage), Trained::default());
    for (skill, hours) in [(Skill::Strength, 40.), (Skill::Sword, 9000.)] {
        stage.living.parish.practise(skill, hours);
    }
    let now = knows(&mut stage);
    assert!(now.strength > 0. && now.strength < 0.5 && now.sword == 1. && now.fists == 0.);
}

/// Somebody has a reason to fight him. He gets the place and comes on guard
/// as soon as he is near. Nobody has to face him for that.
#[test]
fn whoever_wants_to_fight_him_does() {
    let mut stage = stage();
    looks(&mut stage, LEFT);
    stage.run(60., 1.);
    for who in ["nobody", "william", "john-carter"] {
        stage.living.parish.fight.wants = Some(who.into());
        stage.draw(1. / 60.);
        assert!(stage.living.parish.fight.wants.is_none(), "{who}");
    }
    stage.living.parish.fight.wants = Some("alan".into());
    stage.run(60., 1.);
    // He is too far away to begin.
    assert_eq!((with(&stage), stage.bout.duel.second()), ("alan", 2));
    assert!(stage.living.parish.fight.wants.is_some() && stage.bout.duel.at_peace());
    stage.moves(Vec2::new(2., -2.));
    stage.run(60., 0.5);
    assert!(stage.living.parish.fight.wants.is_none() && !stage.bout.duel.at_peace());
}

/// Both have their swords in their hands and are on guard.
fn before_nicholas(hz: f32) -> Stage {
    let mut stage = stage();
    let swords = &mut stage.living.parish.swords;
    swords.insert("nicholas".into(), Thing::new("forfeit"));
    draws(&mut stage, true);
    stage.moves(Vec2::new(2.6, 2.));
    looks(&mut stage, LEFT);
    stage.run(hz, 2.);
    stage.living.parish.fight.wants = Some("nicholas".into());
    stage.run(hz, 1.5);
    assert!(stage.bout.duel.on_guard() && stage.living.parish.man.drawn);
    stage
}

/// He holds the key while the other one stands before him with his sword in
/// his hand. His own falls, everybody can know that he has given up, and he
/// is not on guard any more. Then he takes it up again.
#[test]
fn he_gives_up_at_any_rate() {
    let mut ends = vec![];
    for hz in [30., 60., 144.] {
        let mut stage = before_nicholas(hz);
        key(&mut stage, true);
        stage.living.cue();
        let mut told = vec![];
        for _ in 0..hz as usize {
            stage.draw(1. / hz);
            let fight = &stage.living.parish.fight;
            told.extend(fight.news.iter().map(|it| (it.by.clone(), it.did)));
        }
        key(&mut stage, false);
        assert_eq!(told, [("william".to_owned(), Did::GaveUp)]);
        assert_eq!(stage.living.cue().map(|cue| cue.0), Some("You give up"));
        let gave_up = |stage: &Stage| stage.living.parish.fight.gave_up.contains("william");
        assert!(gave_up(&stage) && !stage.living.parish.man.drawn);
        stage.run(hz, 8.);
        // His hands are down again, and his sword lies there.
        assert!(gave_up(&stage) && !stage.bout.duel.gives_up(0));
        assert!(!stage.bout.duel.on_guard() && stage.bout.duel.at_peace());
        assert_eq!(stage.bout.duel.tally().map(|it| it.1), [0, 0]);
        let lies = stage.bout.duel.lost().expect("he still has it");
        ends.push(lies);
        // Another tap does not bring it back, but bending down for it does.
        key(&mut stage, true);
        stage.draw(1. / hz);
        key(&mut stage, false);
        assert!(!stage.living.parish.man.drawn);
        looks(&mut stage, lies);
        stage.run(hz, 0.5);
        stage.press(K::KeyX);
        stage.draw(1. / hz);
        assert!(!gave_up(&stage) && stage.bout.duel.lost().is_none());
    }
    println!("it lies at {ends:.3?}");
    for end in &ends[1..] {
        assert!(end.distance(ends[0]) < 0.25);
    }
}

/// As long as it has not fallen a tap of the key takes it all back. With
/// nobody before him the key only draws the sword and puts it away, however
/// long he holds it.
#[test]
fn he_can_think_better_of_it() {
    let mut stage = before_nicholas(60.);
    key(&mut stage, true);
    stage.run(60., 0.6);
    key(&mut stage, false);
    assert!(stage.bout.duel.gives_up(0) && stage.bout.duel.sword(0).1);
    key(&mut stage, true);
    stage.draw(1. / 60.);
    key(&mut stage, false);
    stage.run(60., 1.);
    let calm = |stage: &Stage| {
        let gives = stage.bout.duel.gives_up(0) || stage.bout.duel.lost().is_some();
        !gives && stage.living.parish.fight.gave_up.is_empty()
    };
    assert!(calm(&stage) && stage.bout.duel.sword(0).1);
    assert!(stage.living.parish.man.drawn);

    let mut stage = self::stage();
    stage.moves(Vec2::new(-24., -2.));
    for drawn in [true, false] {
        key(&mut stage, true);
        stage.run(60., 1.2);
        key(&mut stage, false);
        stage.run(60., 2.);
        assert!(calm(&stage) && stage.living.parish.man.drawn == drawn);
        assert_eq!(stage.bout.duel.sword(0).1, drawn);
    }
}

/// The man who has gone down needs a moment to come to. Meanwhile the player
/// turns to somebody else, who then stands against him.
#[test]
fn whoever_was_knocked_out_gets_up_though_the_player_has_turned_away() {
    for hz in [30., 60., 144., 240.] {
        for daze in [0.76, 1.] {
            let mut stage = stage();
            stage.moves(Vec2::new(3.9, 0.));
            looks(&mut stage, LEFT);
            stage.run(hz, 1.);
            stage.bout.duel.knocks_down(1, Vec2::X * 0.4, daze);
            stage.run(hz, 0.3);
            looks(&mut stage, RIGHT);
            draws(&mut stage, true);
            stage.run(hz, 9.);
            assert!(!stage.bout.duel.lies(1), "{hz} Hz, dazed by {daze}");
            assert_eq!(stage.bout.duel.second(), 2, "{hz} Hz, dazed by {daze}");
        }
    }
}

/// Draw so long and return how far this one goes at most in one picture, and
/// how far he is from where he was at the end.
fn goes(stage: &mut Stage, who: usize, hz: f32, seconds: f32) -> [f32; 2] {
    let at = |stage: &Stage| match who {
        0 => stage.view.eye.truncate(),
        _ => stage.at(who),
    };
    let from = at(stage);
    let (mut last, mut most) = (from, 0f32);
    for _ in 0..(seconds * hz) as usize {
        stage.draw(1. / hz);
        most = most.max(at(stage).distance(last));
        last = at(stage);
    }
    [most, last.distance(from)]
}

/// He falls beside somebody who stands there and does not move away. When he
/// gets up he finds a place beside that one, and so does whoever fights him.
#[test]
fn whoever_gets_up_beside_somebody_stays_there() {
    let quarter = std::f32::consts::FRAC_PI_2;
    for (far, side, turn) in [0.6, 0.9]
        .into_iter()
        .flat_map(|far| [1, 3].map(|side| (far, side)))
        .flat_map(|(far, side)| [0, 2, 5, 7].map(|turn| (far, side, turn)))
    {
        let from = Vec2::from_angle(side as f32 * quarter + 0.3);
        let way = 0.5 * Vec2::from_angle(turn as f32 * 0.5 * quarter).rotate(-from);
        let mut stage = stage();
        stage.moves(RIGHT.truncate() + far * from);
        looks(&mut stage, LEFT);
        stage.run(60., 0.5);
        stage.bout.duel.knocks_down(0, way, 0.);
        let [leap, away] = goes(&mut stage, 0, 60., 8.);
        assert!(
            leap < 0.25 && away < 2.3,
            "{far} {side} {turn}: {leap} {away}"
        );
        assert!(!stage.bout.duel.down() && stage.floor.clear(stage.view.eye.truncate()));
    }
    for (far, turn) in [0.6, 0.9]
        .into_iter()
        .flat_map(|far| [0, 1, 6].map(|turn| (far, turn)))
    {
        let from = Vec2::from_angle(2. * quarter + 0.3);
        let way = 0.5 * Vec2::from_angle(turn as f32 * 0.5 * quarter).rotate(-from);
        let mut stage = beside_each_other(far * from);
        stage.living.parish.fight.wants = Some("nicholas".into());
        stage.living.parish.fight.foes.insert("nicholas".into());
        stage.run(60., 0.5);
        stage.bout.duel.knocks_down(1, way, 0.);
        let [leap, _] = goes(&mut stage, 1, 60., 6.);
        assert!(leap < 0.25, "the other, {far} {turn}: {leap}");
        assert!(!stage.bout.duel.lies(1));
    }
}

/// The same two, and the second works so far beside the first.
fn beside_each_other(apart: Vec2) -> Stage {
    let at = LEFT.truncate() + apart;
    let places = PLACES.replace("[5, -2]", &format!("[{}, {}]", at.x, at.y));
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::ZERO).unwrap();
    let rounds = Box::leak(Box::new(Rounds::of(&places, ROUNDS).unwrap()));
    let duel = shells(&[0.015, -0.035, 0.06]).0;
    let mut stage = Stage::of(duel, &CAST, rounds, floor, Vec2::ZERO);
    stage.living.go_on_to(6.);
    stage.moves(Vec2::new(2.4, 2.));
    looks(&mut stage, LEFT);
    stage.run(60., 0.5);
    stage
}

/// Something solid is suddenly where somebody stands. He is beside it then,
/// and it gives him no speed.
#[test]
fn being_set_aside_is_no_speed() {
    for hz in [30., 60., 144.] {
        for who in [0, 1] {
            let mut stage = stage();
            stage.moves(Vec2::new(3., 0.));
            looks(&mut stage, LEFT);
            stage.run(hz, 0.5);
            let centre = stage.at(who);
            stage.floor.moving.push(crate::footing::Obstacle {
                centre,
                along: Vec2::X,
                half: Vec2::splat(0.2),
            });
            let [leap, away] = goes(&mut stage, who, hz, 2.);
            assert!(leap < 0.5 && away < 0.5, "{who} at {hz} Hz: {leap} {away}");
            assert!(stage.floor.clear(stage.at(who)));
        }
    }
}

/// The button goes down before the sword is out and stays down. As soon as it
/// is his to use he draws it back. A click before that means nothing.
#[test]
fn a_button_held_since_he_began_to_draw_begins_a_stroke() {
    for early in [0.1, 0.6, 1.] {
        for holds in [true, false] {
            let mut stage = stage();
            looks(&mut stage, LEFT);
            stage.run(60., 0.5);
            draws(&mut stage, true);
            stage.run(60., early);
            stage.bout.hear(Act::Strike(true), Duration::ZERO, 0.);
            stage.run(60., 0.1);
            if !holds {
                stage.bout.hear(Act::Strike(false), Duration::ZERO, 0.);
            }
            stage.run(60., 2.);
            assert_eq!(stage.bout.duel.aiming(), holds, "{early} s");
            stage.bout.hear(Act::Strike(false), Duration::ZERO, 0.);
            stage.run(60., 1.5);
            assert_eq!(stage.bout.duel.tally()[0].0, u32::from(holds), "{early} s");
        }
    }
    // Just out of the scabbard it still points behind him. A click then is
    // a cut as soon as it has come to the front.
    let mut stage = stage();
    looks(&mut stage, LEFT);
    stage.run(60., 0.5);
    draws(&mut stage, true);
    while !stage.bout.duel.armed() {
        stage.run(60., 1. / 60.);
    }
    stage.bout.hear(Act::Strike(true), Duration::ZERO, 0.);
    stage.run(60., 0.05);
    stage.bout.hear(Act::Strike(false), Duration::ZERO, 0.);
    stage.run(60., 1.5);
    assert_eq!(stage.bout.duel.tally()[0].0, 1);
}
