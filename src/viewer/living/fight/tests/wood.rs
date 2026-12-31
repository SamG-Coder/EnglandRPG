//! They have agreed on a bout with blades of wood.
use super::*;
use crate::{parish::story, scene::Scene};
use story::Bout as Agreed;

/// There are two such blades in the place, and he has agreed with Alan.
fn agreed(hard: f32) -> Stage {
    let mut stage = stage();
    let mut models = scene::objects::list().unwrap();
    models.retain(|model| model.name == WOOD);
    let room = "fixtures/room/room.json".as_ref();
    let room = Scene::load_for_view(room, None, &[], &[], &models).unwrap();
    stage.living.objects = Objects::new(&room);
    stage
        .living
        .parish
        .swords
        .insert("alan".into(), Thing::new("forfeit"));
    stage.moves(Vec2::new(5., -0.7));
    looks(&mut stage, RIGHT);
    stage.run(60., 0.5);
    stage.living.parish.story.bout = Some(Agreed {
        who: "alan".into(),
        id: "first-bout".into(),
        with: With::Wood,
        hard,
    });
    stage
}

fn ends(stage: &Stage) -> Option<&str> {
    let flag = stage.living.parish.story.flags.get("first-bout");
    flag.map(String::as_str)
}

/// He looks at the other one, and clicks every so many pictures if at all.
fn fights(stage: &mut Stage, seconds: f32, every: Option<usize>) {
    for i in 0..(seconds * 60.) as usize {
        let at = stage.at(2).extend(1.);
        looks(stage, at);
        if every.is_some_and(|every| i % every == 0) {
            for down in [true, false] {
                (stage.bout).hear(Act::Strike(down), Duration::ZERO, 0.);
            }
        }
        stage.draw(1. / 60.);
        if ends(stage).is_some() {
            return;
        }
    }
}

/// They have them as soon as they have done talking, without a key. One of
/// them has had enough in the end. Nobody has a wound, nobody runs to the
/// constable, and he has what he had before.
#[test]
fn a_bout_with_wood_leaves_nothing_behind() {
    for (every, how) in [(Some(60), "won"), (None, "lost")] {
        let mut stage = agreed(1.);
        let things = |stage: &Stage| serde_json::to_value(&stage.living.parish.man).unwrap();
        let before = things(&stage);
        // The first picture gives Alan the place, and then they have them.
        stage.run(60., 4. / 60.);
        assert!(stage.bout.duel.has_wood() && stage.bout.duel.armed());
        assert_eq!(
            (with(&stage), stage.living.systems.fight.wood.len()),
            ("alan", 2)
        );
        assert!(!stage.living.parish.man.drawn);
        // The key of his sword does nothing now.
        assert!(stage.press(K::KeyZ) && !stage.living.parish.man.drawn);
        fights(&mut stage, 60., every);
        assert_eq!(ends(&stage), Some(how));
        stage.run(60., 9.);
        let parish = &stage.living.parish;
        assert!(parish.hurt.is_empty() && parish.deeds.is_empty() && !parish.is_accused());
        assert!(parish.story.bout.is_none() && parish.fight.gave_up.is_empty());
        let mut after = things(&stage);
        // He is a little hungrier, and has learnt something.
        for grows in ["body", "skills"] {
            after[grows] = before[grows].clone();
        }
        assert_eq!(after, before, "{how}");
        let duel = &stage.bout.duel;
        assert!(!duel.has_wood() && duel.bare() && duel.at_peace());
        assert_eq!(duel.sword(2), (Some("forfeit"), false));
        // Both lie there until he has gone.
        assert_eq!(stage.living.systems.fight.wood.len(), 2);
        stage.moves(Vec2::new(-28., 5.));
        stage.run(60., 0.1);
        assert!(stage.living.systems.fight.wood.is_empty());
    }
}

/// Where there are none of wood they do it with their fists.
#[test]
fn without_blades_of_wood_it_is_a_bout_with_fists() {
    let mut stage = agreed(1.);
    stage.living.objects = Objects::default();
    stage.run(60., 1.);
    assert!(!stage.bout.duel.has_wood() && stage.bout.duel.bare());
    assert!(!stage.bout.duel.at_peace());
}
