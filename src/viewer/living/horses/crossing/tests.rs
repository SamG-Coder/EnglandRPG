//! He rides his own mare from York to Castle Urquhart and home again, without a
//! picture.
use super::{
    super::carrier::route::tests::{place, tuesday},
    *,
};
use crate::{
    parish::{Lock, Purse, Stage as Shows, Thing, money::PENNY},
    viewer::{input::Act, living::folk::tests::Stage},
};
use std::time::Duration;

const BROWN: usize = 1;
/// All that he goes through on the way north.
const ROAD: [Place; 8] = [
    Place::York,
    Place::Vale,
    Place::Wear,
    Place::Tweed,
    Place::Tay,
    Place::Mounth,
    Place::Ness,
    Place::Urquhart,
];

fn mare(it: &Stage) -> &Horse {
    &it.living.systems.horses.all[BROWN]
}

fn holds(it: &mut Stage, key: K, down: bool) {
    it.bout.hear(Act::Key(key, down), Duration::ZERO, 0.);
}

/// There is no second one, neither on the list nor in the picture, and she is
/// where he has her.
fn there_is_one(it: &Stage) {
    let parish = &it.living.parish;
    let left: Vec<_> = parish.left.iter().collect();
    assert_eq!(left.len(), 1, "{left:?}");
    assert!(left[0].0 == "brown" && left[0].1.place == parish.place);
    assert!(Vec2::from(left[0].1.at).distance(mare(it).at()) < 0.6);
    let brown = |it: &&Thing| it.kind == "brown";
    assert_eq!(parish.man.beasts.iter().filter(brown).count(), 1);
    let shown = it.living.systems.horses.all.iter();
    let shown = shown.filter(|it| it.own.id == "brown" && it.dress != GONE);
    assert_eq!(shown.count(), 1);
}

/// He is on her back there, as if he had come that far.
fn is_there(it: &mut Stage, at: Vec2, way: Vec2) {
    let own = Kept::of("brown").unwrap();
    let parish = &mut it.living.parish;
    parish.leaves(own, [at, way], None, true);
    (parish.mounted, parish.rope) = (Some(own.id.clone()), Some(own.id.clone()));
    parish.stood = Some([at.extend(0.), way.extend(-0.05)].map(Into::into));
    it.living.systems.horses.forget();
    it.view = it.living.stands(&it.floor);
    it.gets_up();
    it.draw(1. / 60.);
    it.view = chase::control(it.view.eye, way.extend(0.));
    it.run(60., 0.3);
    assert!(it.living.keeps_him() && it.living.parish.mounted.is_some());
}

/// He rides through the lock into the next place, and nothing jumps.
fn goes_over(it: &mut Stage, to: Place, hz: f32) {
    let from = it.living.parish.place;
    let lock = Lock::between(from, to).unwrap();
    let [first, last] = [-5., 5.].map(|by| lock.after(lock.over(), by));
    let way = (last - first).normalize();
    is_there(it, lock.over() - 9. * way, way);
    holds(it, K::KeyW, true);
    for _ in 0..(20. * hz) as usize {
        if lock.stage(it.view.eye.truncate()) == Shows::Open {
            break;
        }
        it.draw(1. / hz);
    }
    let mut there = place(to, Vec2::new(0., 1.));
    there.living.parish = it.living.waits_behind(lock);
    there.draw(0.);
    let (at, eye, speed) = (mare(it).at(), it.view.eye, mare(it).strider.speed());
    assert!(speed > 1.);
    let before = it.crosses(there, lock);
    let by = lock.shift();
    // Where he has been there is none any more.
    assert!(mare(&before).last.is_none() && mare(&before).stands.is_none());
    holds(it, K::KeyW, true);
    it.view = chase::control(it.view.eye, way.extend(0.));
    it.draw(1. / hz);
    assert_eq!(it.living.parish.place, to);
    assert!(mare(it).at().distance(at + by.truncate()) < 1.7 / hz + 0.01);
    assert!(it.view.eye.distance(eye + by) < 0.05 + 1.7 / hz);
    assert!((mare(it).strider.speed() - speed).abs() < 0.2);
    there_is_one(it);
    let at = mare(it).at();
    it.run(hz, 2.);
    assert!((mare(it).at() - at).dot(way) > 2.);
    holds(it, K::KeyW, false);
    there_is_one(it);
}

/// He gets off, and she stands there without anybody.
fn gets_off(it: &mut Stage) {
    holds(it, K::KeyS, true);
    it.run(60., 1.5);
    holds(it, K::KeyS, false);
    assert!(it.press(K::KeyX));
    it.run(60., 4.);
    assert!(it.living.parish.mounted.is_none() && it.living.parish.rope.is_some());
    it.press(K::KeyX);
    it.run(60., 0.5);
    assert!(it.living.parish.rope.is_none(), "{}", it.living.hint());
    there_is_one(it);
}

/// A night in a bed there, with all the days that lie behind him. He goes away
/// for it, and comes back to her.
fn sleeps(it: &mut Stage) -> [u32; 2] {
    let at = mare(it).at();
    let away = it.view.eye.truncate() + Vec2::new(60., 45.);
    it.moves(away);
    it.run(60., 0.5);
    let parish = &mut it.living.parish;
    let (days, day) = (parish.days_owed(), parish.now.day_number());
    let morning = parish.now.next(6.);
    let night = parish.sleeps_off(morning.since(parish.now));
    parish.pass(night, true);
    let paid = parish.has_come();
    let gone = parish.now.day_number() - day;
    assert_eq!(gone, i64::from(days) + 1);
    assert_eq!(parish.days_owed(), 0);
    it.living.systems.horses.forget();
    it.run(60., 0.5);
    assert!(mare(it).at().distance(at) < 0.05);
    there_is_one(it);
    [days, paid]
}

#[test]
fn he_rides_his_own_mare_to_the_castle_and_home_again() {
    let mut it = place(Place::York, Vec2::new(0., 1.));
    let parish = &mut it.living.parish;
    parish.now = tuesday(9.);
    parish.man.purse = Purse::of(1000 * PENNY);
    parish.man.beasts.push(Thing::new("brown"));
    assert!(parish.owns(Kept::of("brown").unwrap()));
    for (i, to) in ROAD.into_iter().enumerate().skip(1) {
        // The first and the last lock at other rates than the others.
        goes_over(&mut it, to, [60., 30., 144.][i % 3]);
        if to == Place::Tay {
            // Fifteen days with her, a bed for him and hay for her.
            gets_off(&mut it);
            assert_eq!(sleeps(&mut it), [15, 15 * 24 + 2 + 12]);
        }
        if to == Place::Mounth {
            // What he has saved goes on there.
            let saved = serde_json::to_string(&it.living.parish).unwrap();
            let at = mare(&it).at();
            it = place(to, Vec2::new(12., 12.));
            it.living.parish = serde_json::from_str(&saved).unwrap();
            it.living.systems.horses.forget();
            it.view = it.living.stands(&it.floor);
            it.gets_up();
            it.run(60., 0.1);
            assert!(mare(&it).at().distance(at) < 0.1);
            assert!(it.living.keeps_him());
            there_is_one(&it);
        }
    }
    assert_eq!(it.living.parish.days_owed(), 3 + 5);
    gets_off(&mut it);
    // He sleeps in the castle, and has paid for the days on the road alone.
    assert_eq!(sleeps(&mut it), [8, 8 * 24]);
    for (i, to) in ROAD.into_iter().rev().enumerate().skip(1) {
        goes_over(&mut it, to, [60., 30., 144.][i % 3]);
    }
    assert_eq!(it.living.parish.days_owed(), 23);
    gets_off(&mut it);
    assert_eq!(it.living.parish.place, Place::York);
}
