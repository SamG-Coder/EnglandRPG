//! What happens on the road to whoever comes by on foot, on a horse or on a cart,
//! without a picture.
use super::super::route::tests::{among, hauler, here, road_is, tuesday};
use super::*;
use crate::{
    parish::{
        Moment,
        meets::{MEETINGS, Meeting},
        money::PENNY,
        route::Route,
    },
    viewer::{input::Act, living::folk::tests::Stage},
};
use std::time::Duration;

const BROWN: usize = 1;
/// The second and the last of them in every cast here.
const FIRST: usize = 1;

fn meeting(what: Event, home: bool) -> &'static Meeting {
    let mut all = MEETINGS.iter();
    all.find(|it| (it.what, it.home) == (what, home)).unwrap()
}

/// Eight o'clock on the next day on which they are there, or are not.
fn day(of: &Meeting, there: bool) -> Moment {
    let mut now = tuesday(8.);
    while of.is_on(now.day_number()) != there {
        now = now.after(86_400.);
    }
    now
}

/// Those who come for it are there, and he is so many metres before it.
fn before(of: &Meeting, metres: f32, now: Moment) -> Stage {
    road_is("north");
    let [at, way] = of.begins();
    let first = of.who.first().map_or("road-forester", String::as_str);
    let more: Vec<_> = of.who.iter().skip(1).map(String::as_str).collect();
    let mut it = among(of.place, at - metres * way, first, &more);
    it.living.parish.now = now;
    it.living.parish.man.purse = parish::Purse::of(1000 * PENNY);
    it.view = chase::control(it.view.eye, way.extend(0.));
    it.draw(0.);
    it
}

/// The same, on the brown mare.
fn rides(of: &Meeting, metres: f32, now: Moment) -> Stage {
    let mut it = before(of, metres, now);
    let [at, way] = of.begins();
    let own = Kept::of("brown").unwrap();
    let parish = &mut it.living.parish;
    parish.leaves(own, [at - metres * way, way], None, true);
    (parish.mounted, parish.rope) = (Some(own.id.clone()), Some(own.id.clone()));
    it.draw(1. / 60.);
    it.view = chase::control(it.view.eye, way.extend(0.));
    it.run(60., 0.3);
    assert!(it.living.keeps_him());
    it
}

/// The same, beside Simon on his cart.
fn drives(of: &Meeting, metres: f32, now: Moment) -> Stage {
    let mut it = before(of, metres, now);
    let route = Route::of("north").unwrap();
    let parish = &mut it.living.parish;
    parish.arrives(Place::York);
    parish.pass(0., false);
    let leg = if of.place == Place::Vale { 0 } else { 2 };
    let haul = parish.haul("north").unwrap().clone();
    let [at, way] = haul.run().at(parish.place, haul.gone).unwrap();
    parish.stood = Some([(at + 1.5 * way.perp()).extend(1.6), Vec3::Y].map(Into::into));
    parish.pays_for_a_seat(route, false).unwrap();
    parish.paid.as_mut().unwrap().up = true;
    if leg == 2 {
        parish.hauls.iter_mut().for_each(|it| {
            if it.route == "north" {
                (it.leg, it.goes) = (2, true);
            }
        });
        parish.paid.as_mut().unwrap().leg = 2;
        parish.place = Place::Tweed;
    } else {
        parish.pass(60., false);
    }
    let gone = route.leg(leg).gone(of.place, of.begins()[0]).unwrap();
    let (then, _) = parish.rides_to(gone - metres, false).expect("he rides");
    assert_eq!(then.place, of.place);
    // It is still the same day.
    assert!(of.is_on(then.now.day_number()));
    it.living.parish = then;
    it.living.systems.horses.forget();
    it.view = it.living.stands(&it.floor);
    it.draw(0.);
    it.run(60., 0.5);
    assert!(hauler(&it).has_him());
    it
}

fn holds(it: &mut Stage, key: K, down: bool) {
    it.bout.hear(Act::Key(key, down), Duration::ZERO, 0.);
}

fn happens(it: &Stage) -> bool {
    it.living.systems.horses.wayside.happens.is_some()
}

/// Time goes by until something happens.
fn begins(it: &mut Stage) {
    for _ in 0..200 {
        if happens(it) {
            return;
        }
        it.run(60., 0.1);
    }
    panic!("nothing happens at {}", it.view.eye);
}

/// Time goes by until somebody has asked him this.
fn is_asked(it: &mut Stage, what: &str) {
    for _ in 0..80 {
        it.run(60., 0.5);
        if it.living.hint().contains(what) {
            return;
        }
    }
    panic!("nobody asks {what}, but {}", it.living.hint());
}

fn is_over(it: &mut Stage, seconds: usize) {
    for _ in 0..seconds {
        if !happens(it) {
            assert!(it.living.parish.errands.is_empty());
            return;
        }
        it.run(60., 1.);
    }
    panic!("it goes on for ever");
}

fn mare(it: &Stage) -> &Horse {
    &it.living.systems.horses.all[BROWN]
}

fn pence(it: &Stage) -> f32 {
    it.living.parish.man.purse.sum() as f32 / PENNY as f32
}

#[test]
fn they_stop_a_rider_and_have_him_swear_to_bring_his_horse_back() {
    let search = meeting(Event::Search, false);
    for swears in [true, false] {
        let mut it = rides(search, 10., day(search, true));
        holds(&mut it, K::KeyW, true);
        is_asked(&mut it, "Let him look");
        holds(&mut it, K::KeyW, false);
        // She stands, wherever he looks.
        let (at, bearing) = (mare(&it).at(), mare(&it).strider.bearing());
        it.view = chase::control(it.view.eye, Vec3::X);
        it.run(60., 2.);
        assert!(mare(&it).at().distance(at) < 0.05);
        assert!((mare(&it).strider.bearing() - bearing).abs() < 0.05);
        // One of them is beside him and the other one behind her.
        let far = [FIRST, 4].map(|who| it.at(who).distance(at));
        assert!(far.iter().all(|far| (0.7..2.9).contains(far)), "{far:?}");
        assert!(it.press(K::KeyX));
        assert_eq!(pence(&it), 80.);
        is_asked(&mut it, "Swear to bring it back");
        assert!(it.press(if swears { K::KeyX } else { K::KeyN }));
        let sworn = it.living.parish.sworn.clone();
        assert_eq!(sworn.as_deref(), swears.then_some("brown"));
        assert_eq!(pence(&it), if swears { 80. } else { 76. });
        is_over(&mut it, 20);
        // He rides on, and nobody comes for him again.
        it.view = chase::control(it.view.eye, search.begins()[1].extend(0.));
        holds(&mut it, K::KeyW, true);
        it.run(60., 6.);
        assert!(mare(&it).at().distance(at) > 4. && !happens(&it));
    }
}

#[test]
fn they_look_at_whoever_goes_on_his_own_feet() {
    let search = meeting(Event::Search, false);
    let mut it = before(search, 4., day(search, true));
    holds(&mut it, K::KeyW, true);
    begins(&mut it);
    holds(&mut it, K::KeyW, false);
    is_asked(&mut it, "Let him look");
    let him = it.view.eye.truncate();
    let far = [FIRST, 4].map(|who| it.at(who).distance(him));
    assert!(far.iter().all(|far| (0.8..2.).contains(far)), "{far:?}");
    assert!(it.press(K::KeyN));
    assert_eq!(pence(&it), 996.);
    is_over(&mut it, 20);
    // Nobody has asked him about a horse.
    assert!(it.living.parish.sworn.is_none());
    // Whoever goes home is not looked at.
    let [at, way] = search.begins();
    it.moves(at + 3. * way);
    it.run(60., 0.1);
    for step in 0..60 {
        it.moves(at + (3. - 0.1 * step as f32) * way);
        it.draw(1. / 60.);
    }
    assert!(!happens(&it));
}

#[test]
fn whoever_comes_home_without_the_horse_pays_for_her() {
    let oath = meeting(Event::Oath, true);
    for brings in [true, false] {
        let now = tuesday(9.);
        let mut it = if brings {
            rides(oath, 6., now)
        } else {
            before(oath, 4., now)
        };
        it.living.parish.sworn = Some("brown".into());
        holds(&mut it, K::KeyW, true);
        begins(&mut it);
        holds(&mut it, K::KeyW, false);
        is_over(&mut it, 60);
        assert!(it.living.parish.sworn.is_none());
        assert_eq!(pence(&it), if brings { 1000. } else { 940. });
    }
}

#[test]
fn the_cart_stands_until_they_have_looked_or_the_forester_has_his_toll() {
    let search = meeting(Event::Search, false);
    let toll = meeting(Event::Toll, false);
    for (of, asks, key, costs) in [
        (search, "Let him look", K::KeyN, 4.),
        (toll, "Give him two pence", K::KeyX, 2.),
    ] {
        let mut it = drives(of, 8., day(of, true));
        let had = pence(&it);
        is_asked(&mut it, asks);
        let stands = here(&it).gone;
        assert!(it.press(key));
        it.run(60., 1.);
        assert!((here(&it).gone - stands).abs() < 0.05);
        assert_eq!(pence(&it), had - costs);
        is_over(&mut it, 20);
        it.run(60., 6.);
        assert!(here(&it).gone > stands + 3. && hauler(&it).has_him());
    }
}

#[test]
fn a_wheel_of_simons_cart_comes_off_and_goes_on_again() {
    let wheel = meeting(Event::Wheel, false);
    for helps in [true, false] {
        let mut it = drives(wheel, 4., day(wheel, true));
        let had = pence(&it);
        begins(&mut it);
        it.run(60., 3.);
        assert!(here(&it).cart.off > 0.99);
        let stands = here(&it).gone;
        if helps {
            assert_eq!(it.living.hint(), "X   Get down       T   Sleep");
            assert!(it.press(K::KeyX));
            it.run(60., 14.);
            let [at, faces] = events::lifting(&here(&it).cart);
            it.moves(at - 0.8 * faces);
            it.view = chase::control(it.view.eye, faces.extend(-0.5));
            it.run(60., 0.3);
            assert_eq!(it.living.hint(), "X   Lift the cart");
            assert!(it.press(K::KeyX));
            it.run(60., 24.);
            assert_eq!(pence(&it), had + 1.);
            assert!(!happens(&it) && !it.living.keeps_him());
        } else {
            it.run(60., 100.);
            assert!(!happens(&it));
            it.run(60., 30.);
            assert!(here(&it).gone > stands + 3.);
        }
        assert_eq!(here(&it).cart.off, 0.);
    }
}

#[test]
fn robbers_come_out_of_the_wood_to_a_rider_and_a_man_on_foot() {
    let robbers = meeting(Event::Robbers, false);
    // On most days nobody is there.
    let mut it = before(robbers, 3., day(robbers, false));
    holds(&mut it, K::KeyW, true);
    it.run(60., 5.);
    assert!(!happens(&it) && it.living.parish.met.len() == 1);
    for up in [true, false] {
        let now = day(robbers, true);
        let mut it = if up {
            rides(robbers, 5., now)
        } else {
            before(robbers, 3., now)
        };
        holds(&mut it, K::KeyW, true);
        begins(&mut it);
        holds(&mut it, K::KeyW, false);
        is_asked(&mut it, "Give them what they want");
        if up {
            // He gives them half of what he has.
            assert!(it.press(K::KeyX));
            is_over(&mut it, 20);
            assert_eq!(pence(&it), 500.);
            assert!(it.living.keeps_him());
            continue;
        }
        assert!(it.press(K::KeyN));
        it.run(60., 1.);
        assert_eq!(it.living.parish.fight.foes.len(), 2);
        is_over(&mut it, 90);
        assert!(it.living.parish.fight.foes.is_empty());
    }
}

#[test]
fn a_rider_who_wants_to_fight_gets_off_first() {
    let robbers = meeting(Event::Robbers, false);
    let mut it = rides(robbers, 5., day(robbers, true));
    holds(&mut it, K::KeyW, true);
    begins(&mut it);
    holds(&mut it, K::KeyW, false);
    is_asked(&mut it, "Give them what they want");
    assert!(it.press(K::KeyN));
    it.run(60., 0.5);
    assert!(it.living.parish.fight.foes.is_empty());
    it.run(60., 5.);
    assert!(!it.living.keeps_him() && it.living.parish.mounted.is_none());
    is_over(&mut it, 90);
}
