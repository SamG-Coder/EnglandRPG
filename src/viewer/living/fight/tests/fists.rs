//! With bare hands in the village.
use super::*;
use crate::parish::{Asked, Wants, What};
use serde_json::Value;

/// The button goes down and up at once.
fn click(stage: &mut Stage) {
    for down in [true, false] {
        (stage.bout).hear(Act::Strike(down), Duration::ZERO, 0.);
    }
}

/// The fists that have met somebody, by the number of the one who struck.
pub fn blows(stage: &Stage, by: usize) -> usize {
    let report = stage.bout.duel.report();
    let events: Vec<Value> = report["events"].as_array().unwrap().clone();
    let his = |it: &&Value| it["kind"] == "fist" && it["by"] == by;
    events.iter().filter(his).count()
}

/// He goes up to one of the two and looks at him.
fn before(at: Vec3, from: Vec2) -> Stage {
    let mut stage = stage();
    looks(&mut stage, LEFT);
    stage.run(60., 0.5);
    stage.moves(from);
    looks(&mut stage, at);
    stage
}

/// Nothing is drawn before, and nobody changes his place until he strikes.
/// Whoever he faces then has the blow, strikes back, and the village hears of
/// it.
#[test]
fn his_fists_reach_whoever_he_faces_and_the_law_hears_of_it() {
    for hz in [30., 60., 144.] {
        let mut stage = before(RIGHT, Vec2::new(5., -1.02));
        stage.run(hz, 0.6);
        assert_eq!(with(&stage), "nicholas");
        assert!(!stage.bout.duel.on_guard());
        click(&mut stage);
        stage.run(hz, 0.4);
        assert_eq!((with(&stage), blows(&stage, 0)), ("alan", 1), "{hz}");
        let deeds = &stage.living.parish.deeds;
        let struck = |it: &&crate::parish::Deed| it.what == What::Struck;
        let deed = deeds.iter().find(struck).unwrap();
        assert_eq!((deed.to.as_deref(), &deed.with), (Some("alan"), &None));
        stage.run(hz, 2.6);
        assert!(blows(&stage, 2) > 0, "he does not strike back at {hz}");
    }
}

/// Whoever has something else to do with his hands does not strike.
#[test]
fn whoever_has_his_hands_full_does_not_strike() {
    let bread = |stage: &mut Stage| stage.living.parish.man.held = Some(Thing::new("bread"));
    let rope = |stage: &mut Stage| {
        let behind = [Vec2::new(3.4, -1.02), Vec2::X];
        horses::tests::brings(stage, "brown", behind, false);
        stage.living.parish.rope = Some("brown".into());
    };
    let full: [fn(&mut Stage); 2] = [bread, rope];
    for full in full {
        let mut stage = before(RIGHT, Vec2::new(5., -1.02));
        full(&mut stage);
        stage.run(60., 0.6);
        click(&mut stage);
        stage.run(60., 0.6);
        assert_eq!((with(&stage), blows(&stage, 0)), ("nicholas", 0));
        assert!(!stage.bout.duel.on_guard());
    }
}

/// Whatever somebody asks him, he can answer with his fists. That is a no, and
/// a blow against whoever asks.
#[test]
fn a_blow_is_a_refusal() {
    for wants in [Wants::Back, Wants::Come] {
        let mut stage = before(RIGHT, Vec2::new(5., -1.02));
        let at = Vec3::new(5., -1., 0.);
        let parish = &mut stage.living.parish;
        parish.did(What::Took, Some("alan"), Some("bread"), at);
        let who = "alan".to_string();
        parish.asked = Some(Asked {
            who: who.clone(),
            deed: 0,
            wants,
        });
        click(&mut stage);
        stage.run(60., 0.5);
        assert_eq!((with(&stage), blows(&stage, 0)), ("alan", 1));
        let parish = &stage.living.parish;
        assert!(parish.asked.is_none() && parish.led.is_none());
        assert!(parish.deeds[0].refused.contains(&who));
        let struck = |it: &crate::parish::Deed| it.what == What::Struck;
        assert!(parish.deeds.iter().any(struck));
    }
}

/// With a torch in one hand he strikes with the other.
#[test]
fn the_hand_without_the_torch_strikes() {
    let mut stage = before(RIGHT, Vec2::new(5., -1.02));
    stage.living.parish.man.torch = Some(Thing::new("torch"));
    stage.run(60., 0.6);
    for _ in 0..3 {
        click(&mut stage);
        stage.run(60., 0.7);
    }
    assert!(blows(&stage, 0) >= 2);
}

/// He covers himself, and lets the button go while a page is open. Nobody
/// tells the game about that.
#[test]
fn he_does_not_cover_himself_after_a_page() {
    let mut stage = before(RIGHT, Vec2::new(5., -1.1));
    stage.run(60., 0.6);
    click(&mut stage);
    stage.run(60., 0.6);
    stage.bout.hear(Act::Guard(true), Duration::ZERO, 0.);
    stage.run(60., 0.5);
    assert!(stage.bout.duel.covers());
    for act in [Act::Release, Act::Lower] {
        stage.bout.hear(act, Duration::ZERO, 0.);
    }
    stage.run(60., 0.5);
    assert!(!stage.bout.duel.covers());
}
