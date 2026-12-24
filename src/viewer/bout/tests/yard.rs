//! The ground of the yard with the horses under his boots. He goes from place
//! to place by the same keys and pointer as in play, and stays on his feet.
use super::{super::super::understudy::Understudy, *};
use crate::{
    footing::yard_tests::{floor, men},
    ways::{Way, Ways},
};

const DT: f32 = 1. / 60.;
/// The lane before the yard.
const LANE: Vec2 = Vec2::new(-2.3, -68.);

fn begin(rig: &mut Rig) {
    let [here, there] = [LANE, Vec2::new(-9., -50.)].map(|p| p.extend(0.));
    let place = rig.floor.step(here, Vec3::ZERO);
    rig.begin(chase::control(place, Vec3::NEG_Y));
    // The other man is far away.
    let there = rig.floor.step(there, Vec3::ZERO);
    let smith = rig.bout.duel.second();
    rig.bout.puts(smith, there, Vec2::Y, &rig.floor);
}

/// Whether he gets to the end of this way on his feet.
fn goes(rig: &mut Rig, way: &Way, runs: bool) -> bool {
    let until = rig.time + 30. + f64::from(way.length());
    let mut ahead = 0.;
    // A runner looks farther ahead. He would run round a near point in a ring.
    let near = if runs { 0.6 } else { 0.25 };
    while ahead < way.length() {
        let here = rig.view.eye.truncate();
        while here.distance(way.at(ahead)) < near && ahead < way.length() {
            ahead += 0.02;
        }
        let level = (way.at(ahead) - here).normalize_or(Vec2::X);
        let mut acts = vec![];
        let off = Understudy::look(&rig.view, level.extend(-0.2), DT, &mut acts);
        let keys = [(K::KeyW, off < 0.5), (K::ShiftLeft, runs)];
        acts.extend(keys.map(|(key, down)| Act::Key(key, down)));
        let now = rig.time;
        let acts: Vec<_> = acts.into_iter().map(|act| (now, act)).collect();
        rig.draw(now + f64::from(DT), &mut acts.iter());
        if rig.bout.duel.down() {
            return false;
        }
        assert!(rig.time < until, "he does not get on at {}", rig.view.eye);
    }
    true
}

/// He visits all places where men work in several orders and runs on every
/// third long way.
fn nobody_falls(duel: Duel) {
    let floor = floor();
    let ways = Ways::new(&floor, &[]);
    let mut rig = Rig::at_peace((duel, floor));
    let men = men();
    let (mut fell, mut metres) = (vec![], 0.);
    begin(&mut rig);
    for (round, on) in [1, 5, 7, 11, 13].into_iter().enumerate() {
        for i in 0..men.len() {
            let from = rig.view.eye.truncate();
            let Some(way) = ways.find(from, men[(i * on + round) % men.len()]) else {
                continue;
            };
            metres += way.length();
            let runs = way.length() > 5. && i % 3 == 0;
            if !goes(&mut rig, &way, runs) {
                fell.push((rig.view.eye, runs));
                begin(&mut rig);
            }
        }
    }
    assert!(
        metres > 1200. && fell.is_empty(),
        "{metres} metres, {fell:#?}"
    );
}

#[test]
#[ignore = "needs the prepared village and the yard"]
fn nobody_falls_in_the_yard_with_the_horses() {
    nobody_falls(mannequins().0);
}

#[test]
#[ignore = "needs the prepared village, the yard and the two fitted residents"]
fn fitted_men_do_not_fall_in_the_yard_with_the_horses() {
    nobody_falls(fitted().0);
}
