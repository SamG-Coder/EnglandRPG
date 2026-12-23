//! With bare hands in the village.
use super::*;
use crate::parish::What;
use serde_json::Value;

/// The button goes down and up at once.
fn click(stage: &mut Stage) {
    for down in [true, false] {
        (stage.bout).hear(Act::Strike(down), Duration::ZERO, 0.);
    }
}

/// The fists that have met somebody, by the place of the one who struck.
fn blows(stage: &Stage, by: usize) -> usize {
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
        assert!(blows(&stage, 1) > 0, "he does not strike back at {hz}");
    }
}

/// Whoever has something else to do with his hands does not strike.
#[test]
fn whoever_has_his_hands_full_does_not_strike() {
    let bread = |parish: &mut Parish| parish.man.held = Some(Thing::new("bread"));
    let rope = |parish: &mut Parish| parish.rope = Some("dun".into());
    let full: [fn(&mut Parish); 2] = [bread, rope];
    for full in full {
        let mut stage = before(RIGHT, Vec2::new(5., -1.02));
        full(&mut stage.living.parish);
        stage.run(60., 0.6);
        click(&mut stage);
        stage.run(60., 0.6);
        assert_eq!((with(&stage), blows(&stage, 0)), ("nicholas", 0));
        assert!(!stage.bout.duel.on_guard());
    }
}
