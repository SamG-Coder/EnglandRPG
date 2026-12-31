//! Bethoc and her ponies on the way over the Mounth, without a picture.
use super::super::route::tests::{place, tuesday};
use super::*;
use crate::{parish::Lock, viewer::living::folk::tests::Stage};

const BETHOC: usize = 4;
const FIRST_PONY: usize = 4;
const HIS: usize = 5;

/// He stands beside the grey one, with money in his purse.
fn beside(there: Place, hour: f64) -> Stage {
    let mut it = place(there, Vec2::new(0., 1.));
    it.living.parish.man.purse = parish::Purse::of(4000);
    it.living.parish.now = tuesday(hour);
    it.living.parish.pass(0., false);
    it.draw(0.);
    it.draw(1. / 60.);
    looks_at_her(&mut it);
    it
}

fn drover(it: &Stage) -> &Drover {
    &it.living.systems.horses.droves[0]
}

fn pony(it: &Stage, who: usize) -> &Horse {
    &it.living.systems.horses.all[who]
}

fn looks_at_her(it: &mut Stage) {
    let (at, way) = (pony(it, HIS).at(), ahead(pony(it, HIS).strider.bearing()));
    it.moves(at + 1.15 * way.perp());
    it.run(60., 0.1);
    let seat = pony(it, HIS).point("seat").unwrap();
    it.view = chase::control(it.view.eye, seat - it.view.eye);
    it.run(60., 0.2);
}

/// Nothing of note happens until she has come so far.
fn is_so_far(it: &mut Stage, gone: f32) {
    let (then, _) = it.living.parish.rides_to(gone, false).expect("he rides");
    assert_eq!(then.place, it.living.parish.place);
    it.living.parish = then;
    it.living.systems.horses.forget();
    it.living.systems.horses.ride = None;
    it.view = it.living.stands(&it.floor);
    it.draw(0.);
    it.run(60., 0.5);
    assert!(it.living.parish.mounted.is_some() && it.living.parish.paid.is_some());
}

/// They go on until he is over the next lock, and she goes on before him.
fn goes_over(it: &mut Stage, hz: f32) {
    let from = it.living.parish.place;
    let haul = it.living.parish.haul("mounth").unwrap();
    let all: Vec<_> = haul.run().places().collect();
    let to = all[all.iter().position(|it| *it == from).unwrap() + 1];
    let lock = Lock::between(from, to).unwrap();
    let over = haul.run().gone(from, lock.over()).unwrap();
    is_so_far(it, over - 20.);
    for _ in 0..(120. * hz) as usize {
        if lock.stage(it.view.eye.truncate()) == crate::parish::Stage::Open {
            break;
        }
        it.draw(1. / hz);
    }
    assert!(it.living.systems.horses.comes_along("bethoc", to));
    let mut there = place(to, Vec2::new(0., 1.));
    there.living.parish = it.living.waits_behind(lock);
    there.draw(0.);
    let was = [0, BETHOC].map(|i| it.at(i));
    let ponies = [FIRST_PONY, HIS].map(|who| pony(it, who).at());
    let before = it.crosses(there, lock);
    let by = lock.shift().truncate();
    assert!(before.living.parish.hidden.contains("bethoc"));
    assert!(drover(&before).here.is_none());
    for _ in 0..3 {
        it.draw(1. / hz);
    }
    for (was, i) in was.iter().zip([0, BETHOC]) {
        let step = it.at(i).distance(*was + by);
        assert!(step < 6. / hz + 0.03, "{i}: {step}");
    }
    for (was, who) in ponies.iter().zip([FIRST_PONY, HIS]) {
        let step = pony(it, who).at().distance(*was + by);
        assert!(step < 6. / hz + 0.02, "pony {who}: {step}");
    }
    // Nobody has stopped for it.
    it.run(hz, 3.);
    let far = it.at(BETHOC).distance(was[1] + by);
    assert!(far > 2., "{far}");
    assert!(it.living.parish.mounted.is_some() && it.living.parish.sits_with("mounth"));
}

fn follows(it: &Stage) {
    let far = pony(it, HIS).at().distance(it.at(BETHOC));
    assert!((3.5..14.).contains(&far), "{far}");
}

#[test]
fn she_takes_him_over_the_mounth_to_the_gate_of_the_castle() {
    let mut it = beside(Place::Tay, 8.);
    assert_eq!(
        it.living.hint(),
        "X   Ride to Castle Urquhart with Bethoc for 1s"
    );
    // Until then she goes about as on any other day.
    assert!(!it.living.parish.is_on_the_road("bethoc"));
    let purse = it.living.parish.man.purse.sum();
    assert!(it.press(K::KeyX));
    it.run(60., 45.);
    assert_eq!(it.living.parish.man.purse.sum(), purse - 48);
    assert_eq!(it.living.parish.mounted.as_deref(), Some("garron"));
    assert!(it.living.parish.haul("mounth").unwrap().goes && drover(&it).leads);
    follows(&it);
    goes_over(&mut it, 60.);
    follows(&it);
    // At the hut they stand for a while.
    let long = Route::of("mounth").unwrap().leg(0).long();
    is_so_far(&mut it, long - 16.);
    it.run(60., 14.);
    let haul = it.living.parish.haul("mounth").unwrap().clone();
    assert!(haul.leg == 1 && !haul.goes, "{haul:?}");
    it.run(60., 3.);
    let stands = it.at(BETHOC);
    it.run(60., 5.);
    assert!(it.at(BETHOC).distance(stands) < 0.2);
    // Then she goes on with him.
    it.run(60., 34.);
    assert!(it.living.parish.haul("mounth").unwrap().goes);
    assert!(it.at(BETHOC).distance(stands) > 6.);
    // He gets off and leads the grey one, and she still goes before him.
    assert!(it.press(K::KeyX));
    it.run(60., 5.);
    assert!(it.living.parish.mounted.is_none() && it.living.parish.rope.is_some());
    assert!(it.living.parish.sits_with("mounth"));
    looks_at_her(&mut it);
    assert!(it.living.hint().contains("Get on"), "{}", it.living.hint());
    assert!(it.press(K::KeyX));
    it.run(60., 8.);
    assert!(it.living.parish.mounted.is_some());
    goes_over(&mut it, 60.);
    goes_over(&mut it, 60.);
    assert_eq!(it.living.parish.place, Place::Urquhart);
    let long = Route::of("mounth").unwrap().leg(1).long();
    is_so_far(&mut it, long - 16.);
    it.run(60., 24.);
    assert_eq!(it.living.parish.haul("mounth").unwrap().leg, 2);
    // He gets off, and she takes the pony back.
    assert!(it.press(K::KeyX));
    it.run(60., 6.);
    let parish = &it.living.parish;
    assert!(parish.mounted.is_none() && parish.rope.is_none() && parish.paid.is_none());
    // Four days to the hut and seven to the castle.
    assert_eq!(parish.days_owed(), 11);
    let away = it.view.eye.truncate() + Vec2::splat(60.);
    it.moves(away);
    it.run(60., 3.);
    assert_eq!(drover(&it).here, Some(2));
    assert!(it.living.parish.left.is_empty());
}

#[test]
fn she_takes_him_home_over_the_mounth_to_the_tay() {
    let mut it = beside(Place::Urquhart, 8.);
    let hint = it.living.hint();
    assert_eq!(hint, "X   Ride to the Tay with Bethoc for 1s");
    assert!(it.press(K::KeyX));
    it.run(60., 45.);
    assert!(it.living.parish.haul("mounth").unwrap().goes);
    follows(&it);
    goes_over(&mut it, 60.);
    goes_over(&mut it, 60.);
    let long = Route::of("mounth").unwrap().leg(2).long();
    is_so_far(&mut it, long - 16.);
    it.run(60., 60.);
    let haul = it.living.parish.haul("mounth").unwrap();
    assert!(haul.leg == 3 && haul.goes, "{haul:?}");
    goes_over(&mut it, 60.);
    follows(&it);
    let long = Route::of("mounth").unwrap().leg(3).long();
    is_so_far(&mut it, long - 16.);
    it.run(60., 24.);
    assert!(it.press(K::KeyX));
    it.run(60., 6.);
    let parish = &it.living.parish;
    assert!(parish.mounted.is_none() && parish.rope.is_none() && parish.paid.is_none());
    assert_eq!((parish.place, parish.days_owed()), (Place::Tay, 11));
}

#[test]
fn he_sleeps_in_the_saddle_until_they_are_nearly_there() {
    let mut it = beside(Place::Tay, 8.);
    assert!(it.press(K::KeyX));
    it.run(60., 40.);
    assert!(
        it.living.hint().contains("T   Sleep"),
        "{}",
        it.living.hint()
    );
    assert!(it.press(K::KeyT));
    it.run(60., 4.);
    assert_eq!(it.living.asks_way(), Some(Place::Mounth));
    it.living.keep_file();
    it.living.may_go();
    it.run(60., 3.);
    let (to, parish) = it.living.sets_out().unwrap();
    let mut there = place(to, Vec2::new(0., 1.));
    there.living.parish = parish;
    there.view = there.living.stands(&there.floor);
    there.draw(0.);
    there.run(60., 8.);
    assert_eq!(there.living.parish.mounted.as_deref(), Some("garron"));
    assert_eq!(there.living.parish.days_owed(), 4);
    follows(&there);
    assert!(there.living.parish.haul("mounth").unwrap().goes);
}

#[test]
fn whoever_falls_asleep_on_the_pass_wakes_up_behind_her_at_the_hut() {
    let mut it = beside(Place::Tay, 8.);
    assert!(it.press(K::KeyX));
    it.run(60., 40.);
    goes_over(&mut it, 60.);
    let from = it.at(0);
    assert!(it.press(K::KeyT));
    it.run(60., 20.);
    let parish = &it.living.parish;
    assert!(parish.place == Place::Mounth && !parish.paid.as_ref().unwrap().sleeps);
    let left = Route::of("mounth").unwrap().leg(0).long() - parish.haul("mounth").unwrap().gone;
    assert!((10. ..60.).contains(&left), "{left}");
    assert!(it.at(0).distance(from) > 60.);
    let saddle = pony(&it, HIS).point("seat").unwrap().truncate();
    assert!(saddle.distance(it.at(0)) < 0.5);
    follows(&it);
}

#[test]
fn he_is_with_her_wherever_the_clock_has_them() {
    let mut it = beside(Place::Tay, 8.);
    assert!(it.press(K::KeyX));
    it.run(60., 40.);
    it.living.rides_on(200.).unwrap();
    it.run(60., 5.);
    let saddle = pony(&it, HIS).point("seat").unwrap().truncate();
    assert!(saddle.distance(it.at(0)) < 0.5);
    assert!(it.living.parish.sits_with("mounth"));
    assert!(it.living.parish.haul("mounth").unwrap().gone > 201.);
    follows(&it);
}

#[test]
fn nobody_takes_her_ponies_who_has_not_paid() {
    let mut it = beside(Place::Tay, 8.);
    let offers = |it: &Stage| it.living.hint().to_owned();
    assert!(!offers(&it).contains("Get on") && !offers(&it).contains("Lead"));
    // With nobody in the saddle they stay where they are.
    let at = [FIRST_PONY, HIS].map(|who| pony(&it, who).at());
    it.run(30., 60.);
    for (at, who) in at.iter().zip([FIRST_PONY, HIS]) {
        assert!(pony(&it, who).at().distance(*at) < 0.05);
    }
    assert!(!it.living.parish.haul("mounth").unwrap().goes);
}
