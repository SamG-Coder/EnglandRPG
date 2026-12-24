//! What a fight leaves behind in the village.
use super::*;
use crate::{combat::tests::shells, parish::DAY};

/// The small village, and all three could fight.
fn morning() -> Stage {
    let edge = Vec2::splat(30.);
    let floor = Footing::level([-edge, edge], Vec2::splat(-19.)).unwrap();
    let rounds = Box::leak(Box::new(Rounds::of(PLACES, ROUNDS).unwrap()));
    let duel = shells(&[0.015, -0.035, 0.06]).0;
    let floor = floor.with_solids(&HOUSES);
    Stage::of(duel, &CAST, rounds, floor, Vec2::new(2., 0.))
}

/// The first in his place against the player and the second beside him, both
/// at their work, and the player near them.
fn stage() -> Stage {
    let mut stage = morning();
    stage.living.go_on_to(12.);
    stage.run(60., 0.5);
    stage
}

fn at_bed(stage: &Stage, i: usize) -> bool {
    let (place, does, right) = stage.state(i);
    place == ["bed", "bunk"][i - 1] && does == Some(Act::Sleep) && right
}

/// Both have a broken leg and lie where they fell as long as somebody could
/// see them. Hours later they are at home, stay there while others work, and
/// a week later they go to work again.
#[test]
fn whoever_cannot_walk_is_brought_home_and_comes_out_when_he_is_well() {
    let mut stage = stage();
    for man in [1, 2] {
        stage.bout.duel.maims(man, 0.5);
        stage.moves(stage.at(man) + Vec2::new(0., -2.5));
        stage.view.forward = Vec3::Y;
        stage.run(60., 5.);
        assert!(stage.bout.duel.lies(man));
        stage.haste = 100.;
        let there = stage.at(man);
        // In sight of him for hours.
        stage.run(60., 6.);
        stage.haste = 1.;
        assert!(stage.bout.duel.lies(man), "{man}");
        assert!(stage.at(man).distance(there) < 0.5, "{man}");
    }
    stage.moves(Vec2::new(18., -18.));
    stage.view.forward = Vec3::X;
    stage.haste = 100.;
    stage.run(60., 9.);
    stage.haste = 1.;
    stage.run(60., 1.);
    let who = ["nicholas", "alan"];
    for man in [1, 2] {
        assert!(
            !stage.bout.duel.lies(man) && at_bed(&stage, man),
            "{man}: {:?}",
            stage.state(man)
        );
        assert!(stage.living.parish.is_laid_up(who[man - 1]));
    }
    for day in 1..9 {
        stage.living.go_on_to(12.);
        stage.run(60., 0.5);
        for man in [1, 2] {
            let laid_up = stage.living.parish.is_laid_up(who[man - 1]);
            assert_eq!(at_bed(&stage, man), laid_up, "{man} on day {day}");
            assert!(!stage.bout.duel.lies(man));
        }
    }
    assert!(stage.living.parish.hurt.is_empty());
    assert_eq!(stage.state(1).0, "stand");
}

/// Time is skipped, and he is there at once.
#[test]
fn nobody_lies_in_the_lane_after_a_night() {
    let mut stage = stage();
    for man in [1, 2] {
        stage.bout.duel.maims(man, 0.3);
    }
    stage.run(60., 3.);
    assert!(stage.bout.duel.lies(1) && stage.bout.duel.lies(2));
    stage.living.go_on_to(10.);
    stage.run(60., 1.);
    for man in [1, 2] {
        assert!(!stage.bout.duel.lies(man) && at_bed(&stage, man), "{man}");
    }
}

/// The village is saved while he lies there and opened again. He is at home
/// then, with what he had.
#[test]
fn he_is_at_home_with_his_wounds_after_loading() {
    let mut stage = stage();
    for man in [1, 2] {
        stage.bout.duel.maims(man, 0.3);
    }
    stage.run(60., 3.);
    let text = serde_json::to_string(&stage.living.parish).unwrap();
    let mut again = morning();
    again.living.parish = serde_json::from_str(&text).unwrap();
    let before = again.living.parish.hurt.clone();
    assert_eq!(before.len(), 2);
    again.run(60., 2.);
    for man in [1, 2] {
        assert!(!again.bout.duel.lies(man) && at_bed(&again, man), "{man}");
    }
    for (who, was) in before {
        let is = again.living.parish.hurt[&who];
        assert_eq!(is.limbs[7].broken, was.limbs[7].broken);
        assert!((is.blood - was.blood).abs() < 0.01, "{was:?} {is:?}");
    }
}

/// The player falls. Whoever was only knocked out wakes the next morning, and
/// whoever is badly hurt when he can stand again.
#[test]
fn he_wakes_at_home_when_he_can_stand() {
    for (hurt, days) in [(false, 0.0..1.1), (true, 1.5..7.)] {
        let mut stage = stage();
        if hurt {
            stage.bout.duel.maims(0, 0.8);
        } else {
            stage.bout.duel.knocks_down(0, Vec2::X * 0.4, 1.);
        }
        stage.run(60., 1.);
        assert!(stage.bout.duel.down());
        let fell = stage.living.parish.now;
        stage.living.carried_home();
        stage.gets_up();
        stage.run(60., 3.);
        assert!(!stage.bout.duel.down(), "his legs do not carry him");
        let took = stage.living.parish.now.since(fell) / DAY;
        assert!(days.contains(&took), "{took} days");
        assert_eq!(stage.living.parish.hurt.contains_key("william"), hurt);
    }
}

/// He has lost his heart with his blood, and has it again when he is well.
#[test]
fn a_wounded_neighbour_fights_again_when_he_is_well() {
    let mut stage = stage();
    stage.bout.duel.bleeds(1, 0.5);
    stage.run(60., 0.5);
    let hurt = stage.living.parish.hurt["nicholas"];
    assert!(hurt.walks() && hurt.blood > 0.4, "{hurt:?}");
    assert!(stage.bout.duel.capacity(1) < 0.95);
    for _ in 0..8 {
        stage.living.go_on_to(12.);
        stage.run(60., 0.2);
    }
    assert!(stage.living.parish.hurt.is_empty());
    assert_eq!(stage.bout.duel.capacity(1), 1.);
}
