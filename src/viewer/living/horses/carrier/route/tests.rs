//! John Carter on his way to York and home, without a picture.
use super::super::super::tests::herd;
use super::*;
use crate::{
    parish::{Date, Lock},
    viewer::living::folk::tests::Stage,
};

const JOHN: usize = 2;
const HORSES: [&str; 3] = ["bay", "brown", "grey"];

fn route() -> &'static Route {
    Route::of("york").unwrap()
}

/// Tuesday the 5th of September.
fn tuesday(hour: f64) -> Moment {
    let (year, month, day) = (1368, 9, 5);
    Moment::at(Date { year, month, day }, hour)
}

/// Everything of a place that the road needs, with him at this point.
fn place(place: Place, at: Vec2) -> Stage {
    let second = match place {
        Place::York => "york-peter-drax",
        _ => "nicholas",
    };
    let mut it = Stage::real(&["william", second, "john-carter"], place, at);
    let men = it.living.cast.len();
    let mut horses = herd(&HORSES, &mut it.floor);
    horses.walks = (0..men).map(|_| it.bout.duel.walk(0)).collect();
    horses.walk = horses.walks.first().cloned();
    horses.men = men;
    horses.hauls = Hauler::all(place, &it.living.cast, &mut it.floor);
    it.living.systems.horses = horses;
    it.living.may_reach(Place::ALL.to_vec());
    it
}

/// He is in the village at this hour, near the halt of the cart.
fn village(hour: f64) -> Stage {
    let [at, way] = route().leg(0).at(Place::Wharram, STANDS).unwrap();
    let mut it = place(Place::Wharram, at - 3. * way.perp());
    it.living.parish.man.purse = parish::Purse::of(400);
    it.living.parish.now = tuesday(hour);
    it.living.parish.pass(0., false);
    it.draw(0.);
    it
}

fn hauler(it: &Stage) -> &Hauler {
    &it.living.systems.horses.hauls[0]
}

fn here(it: &Stage) -> &Here {
    hauler(it).here.as_ref().expect("no cart")
}

/// Where its axle is. The ground is level in all places here.
fn axle(it: &Stage) -> Vec2 {
    here(it).cart.solids()[0].centre
}

/// Nothing of note happens on the way until the cart is so far.
fn is_so_far(it: &mut Stage, gone: f32) {
    let parish = &mut it.living.parish;
    let left = gone - parish.haul("york").unwrap().gone;
    parish.now = parish.now.after(f64::from(left / route().pace) * 15.);
    let haul = parish.haul("york").unwrap().clone();
    let [at, way] = haul.run().at(parish.place, gone).unwrap();
    parish.stood = Some([at.extend(0.), way.extend(-0.05)].map(Into::into));
    parish.hauled("york", gone);
    it.living.systems.horses.forget();
    it.view = it.living.stands(&it.floor);
    it.draw(0.);
    it.draw(1. / 60.);
    assert!(hauler(it).he.sits() && (here(it).gone - gone).abs() < 1.5);
}

fn looks_at_the_seat(it: &mut Stage) {
    let perch = here(it).cart.perch(false, |p| it.floor.ground_height(p));
    let beside = perch.from.truncate() - 0.9 * perch.faces;
    it.moves(beside);
    let look = perch.seat - it.view.eye;
    it.view = chase::control(it.view.eye, look);
    it.run(60., 0.3);
}

/// He pays and sits down, and they go.
fn sets_out(it: &mut Stage, hz: f32) {
    it.run(hz, 1.);
    looks_at_the_seat(it);
    let hint = it.living.hint();
    assert!(
        hint.starts_with("X   Ride ") && hint.ends_with(" with John Carter for 1d"),
        "{hint}"
    );
    assert!(it.press(K::KeyX));
    it.run(hz, 16.);
    assert!(hauler(it).he.sits() && here(it).guide_up >= 1.);
    assert!(it.living.parish.sits_with("york"));
}

/// The cart goes on until it is over the next lock.
fn goes_over(it: &mut Stage, hz: f32) -> Stage {
    let from = it.living.parish.place;
    let haul = it.living.parish.haul("york").unwrap();
    let all: Vec<_> = haul.run().places().collect();
    let to = all[all.iter().position(|it| *it == from).unwrap() + 1];
    let lock = Lock::between(from, to).unwrap();
    // Some metres of it are enough.
    let over = haul.run().gone(from, lock.over()).unwrap();
    if over - here(it).gone > 40. {
        is_so_far(it, over - 14.);
    }
    let mut last = it.view.eye;
    for _ in 0..(1100. * hz) as usize {
        if lock.stage(it.view.eye.truncate()) == crate::parish::Stage::Open {
            break;
        }
        it.draw(1. / hz);
        let step = it.view.eye.distance(last);
        assert!(step < 2.2 / hz, "{step} at {last}");
        last = it.view.eye;
    }
    let mut there = place(to, Vec2::new(0., 1.));
    there.living.parish = it.living.waits_behind(lock);
    there.draw(0.);
    let frames = [0, JOHN].map(|i| it.at(i));
    let axle = self::axle(it);
    let speed = here(it).speed;
    let before = it.crosses(there, lock);
    let by = lock.shift().truncate();
    // What they leave has neither of them any more.
    assert!(hauler(&before).here.is_none() && !hauler(&before).has_him());
    assert!(before.living.parish.hidden.contains("john-carter"));
    let bay = &before.living.systems.horses.all[0];
    assert!(bay.last.is_none() && bay.stands.is_none());
    assert_eq!(it.living.parish.place, to);
    it.draw(1. / hz);
    // The next picture goes on from the last one.
    for (was, i) in frames.iter().zip([0, JOHN]) {
        let step = it.at(i).distance(*was + by);
        assert!(step < 2.5 / hz + 0.01, "{i}: {step}");
    }
    let now = self::axle(it);
    assert!(now.distance(axle + by) < 2.5 / hz + 0.01);
    assert!((here(it).speed - speed).abs() < 0.2 && it.living.parish.sits_with("york"));
    before
}

/// Neither he nor any horse is in two places, and none of them stands about
/// where he should not.
fn everybody_is_once(it: &Stage) {
    let all = &it.living.systems.horses.all;
    let parish = &it.living.parish;
    for (i, horse) in all.iter().enumerate() {
        let drawn = hauler(it).draws() == Some(i);
        if parish.is_hitched(&horse.own.id) {
            assert!(drawn || horse.dress == GONE, "{}", horse.own.id);
        }
    }
    let john = "john-carter";
    if parish.is_on_the_road(john) && hauler(it).here.is_none() {
        let away = parish.hidden.contains(john);
        assert!(away || parish.place == Place::Wharram, "he stands about");
    }
}

#[test]
fn he_pays_in_the_village_and_rides_over_both_locks_and_home_again() {
    for hz in [60., 30., 144.] {
        let mut it = village(7.3);
        assert_eq!(it.living.parish.haul("york").unwrap().horse, "bay");
        assert!(here(&it).guide_up == 0.);
        let purse = it.living.parish.man.purse.sum();
        sets_out(&mut it, hz);
        assert_eq!(it.living.parish.man.purse.sum(), purse - 4);
        assert!(it.living.parish.haul("york").unwrap().goes);
        everybody_is_once(&it);
        goes_over(&mut it, hz);
        everybody_is_once(&it);
        goes_over(&mut it, hz);
        assert_eq!(it.living.parish.place, Place::York);
        // They come to the halt before the gate, and both of them get down.
        is_so_far(&mut it, route().leg(0).long() - 12.);
        for _ in 0..400 {
            it.run(hz, 1.);
            if it.living.parish.haul("york").unwrap().leg == 1 {
                break;
            }
        }
        it.run(hz, 2.);
        let left = route().leg(0).long() - here(&it).gone;
        assert!((-0.4..0.6).contains(&left), "{left}");
        assert_eq!(it.living.hint(), "X   Get down");
        assert!(it.press(K::KeyX));
        it.run(hz, 8.);
        assert!(it.living.parish.paid.is_none() && !it.living.keeps_him());
        assert!(here(&it).guide_up == 0.);
        let hour = it.living.parish.now.hour();
        assert!((10.5..14.).contains(&hour), "{hour}");
        // While he looks away the cart is turned round, and John stands beside
        // it.
        let away = it.view.eye.truncate() + Vec2::new(-14., -14.);
        it.moves(away);
        it.view = chase::control(it.view.eye, Vec3::new(-1., -1., 0.));
        it.run(hz, 14.);
        assert!(here(&it).leg == 1);
        let horse = it.living.systems.horses.all[here(&it).horse].at();
        assert!(it.at(JOHN).distance(horse) < 1.6, "{}", it.at(JOHN));
        everybody_is_once(&it);
        sets_out(&mut it, hz);
        goes_over(&mut it, hz);
        goes_over(&mut it, hz);
        assert_eq!(it.living.parish.place, Place::Wharram);
        is_so_far(&mut it, route().leg(1).long() - 12.);
        for _ in 0..400 {
            it.run(hz, 1.);
            if it.living.parish.haul("york").is_none() {
                break;
            }
        }
        it.run(hz, 2.);
        assert!(it.press(K::KeyX));
        it.run(hz, 8.);
        assert!(!it.living.keeps_him() && it.living.parish.paid.is_none());
        // The same day, and John goes home. The bay is in his stall as soon as
        // nobody looks.
        assert_eq!(it.living.parish.now.date().day, 5);
        assert!(!it.living.parish.is_on_the_road("john-carter"));
        it.moves(Vec2::new(-100., 60.));
        it.view = chase::control(it.view.eye, Vec3::X);
        it.run(hz, 3.);
        assert!(hauler(&it).here.is_none());
        let bay = &it.living.systems.horses.all[0];
        assert!(bay.stands.is_some() && bay.at().distance(Vec2::ZERO) < 100.);
    }
}

#[test]
fn he_turns_with_the_road_and_can_still_look_round() {
    for hz in [30., 60., 144.] {
        let mut it = village(7.3);
        sets_out(&mut it, hz);
        let off = |it: &Stage| {
            let looks = it.view.forward.truncate();
            here(it).cart.way().angle_to(looks)
        };
        let (first, way) = (off(&it), here(&it).cart.way());
        it.run(hz, 42.);
        let turned = way.angle_to(here(&it).cart.way());
        assert!(turned.abs() > 0.5, "{turned}");
        assert!((off(&it) - first).abs() < 0.05, "{first} {}", off(&it));
    }
}

#[test]
fn he_gets_down_half_way_and_climbs_up_again() {
    let mut it = village(7.3);
    sets_out(&mut it, 60.);
    it.run(60., 10.);
    assert_eq!(it.living.hint(), "X   Get down       T   Sleep");
    assert!(it.press(K::KeyX));
    it.run(60., 7.);
    let stands = here(&it).gone;
    assert!(!it.living.keeps_him());
    it.run(60., 20.);
    // They wait for him, and the driver stays where he is.
    assert!((here(&it).gone - stands).abs() < 0.05 && here(&it).guide_up >= 1.);
    looks_at_the_seat(&mut it);
    assert_eq!(it.living.hint(), "X   Climb up");
    assert!(it.press(K::KeyX));
    it.run(60., 10.);
    assert!(hauler(&it).he.sits() && here(&it).speed > 1.2);
    // Whoever goes away is left behind.
    assert!(it.press(K::KeyX));
    it.run(60., 7.);
    let way = here(&it).cart.way();
    let far = it.view.eye.truncate() - 60. * way;
    it.moves(far);
    it.run(60., 5.);
    assert!(it.living.parish.paid.is_none() && here(&it).speed > 1.2);
}

#[test]
fn he_goes_without_him_and_comes_back_in_the_evening() {
    let mut it = village(7.3);
    // He stands on the lawn and looks on.
    let halt = axle(&it);
    it.moves(halt + Vec2::new(12., -20.));
    it.view = chase::control(it.view.eye, Vec3::new(-0.6, 1., 0.));
    let mut left = false;
    for _ in 0..460 {
        it.run(30., 1.);
        everybody_is_once(&it);
        left |= hauler(&it).here.as_ref().is_some_and(|it| it.speed > 1.);
        if left && hauler(&it).here.is_none() {
            break;
        }
    }
    assert!(left && hauler(&it).here.is_none());
    it.run(30., 1.);
    let parish = &mut it.living.parish;
    assert!(parish.hidden.contains("john-carter"));
    assert!(parish.haul("york").unwrap().goes);
    assert!(it.living.systems.horses.all[0].dress == GONE);
    // Hours go by, and he comes along the lane.
    it.living.parish.pass(3600. * 11., false);
    let mut came = false;
    for _ in 0..300 {
        it.run(30., 1.);
        everybody_is_once(&it);
        came |= hauler(&it)
            .here
            .as_ref()
            .is_some_and(|it| it.leg == 1 && it.speed > 1.);
        if it.living.parish.haul("york").is_none() {
            break;
        }
    }
    assert!(came && it.living.parish.haul("york").is_none());
}

#[test]
fn whoever_shuts_his_eyes_opens_them_shortly_before_the_end() {
    let mut it = village(7.3);
    sets_out(&mut it, 60.);
    assert!(it.press(K::KeyT));
    it.run(60., 1.);
    assert!(it.living.asks_way().is_none());
    // X opens them again.
    assert!(it.press(K::KeyX));
    it.run(60., 3.);
    assert!(it.living.asks_way().is_none() && hauler(&it).he.sits());
    assert!(it.press(K::KeyT));
    it.run(60., 3.5);
    assert_eq!(it.living.asks_way(), Some(Place::York));
    it.living.keep_file();
    it.living.may_go();
    it.run(60., 3.);
    let (to, parish) = it.living.sets_out().unwrap();
    assert_eq!((to, parish.place), (Place::York, Place::York));
    let mut there = place(Place::York, Vec2::new(60., 100.));
    there.living.parish = parish;
    there.view = there.living.stands(&there.floor);
    there.draw(0.);
    assert!(hauler(&there).he.sits() && here(&there).guide_up >= 1.);
    there.run(60., 20.);
    let left = route().leg(0).long() - here(&there).gone;
    assert!((30. ..60.).contains(&left), "{left}");
    // From here he is nearly there, and T does not help.
    there.press(K::KeyT);
    there.run(60., 4.);
    assert!(there.living.asks_way().is_none() && !there.living.parish.paid.clone().unwrap().sleeps);
}

#[test]
fn whoever_shuts_his_eyes_in_the_last_place_stays_in_it() {
    let mut it = village(7.3);
    sets_out(&mut it, 60.);
    // The same as on a leg that ends here.
    let to = 100.;
    let (then, seconds) = it.living.parish.rides_to(to, true).unwrap();
    assert_eq!(then.place, Place::Wharram);
    it.living.passage = Some(Passage {
        seconds,
        asleep: true,
        age: 0.,
        line: "",
    });
    it.run(60., 6.);
    assert!(it.living.passage.is_none() && it.living.asks_way().is_none());
    assert!(hauler(&it).he.sits() && it.living.parish.sits_with("york"));
    let gone = here(&it).gone;
    assert!((to - 1. ..to + 15.).contains(&gone), "{gone}");
    assert!(it.living.parish.now.since(then.now) < 120.);
}

#[test]
fn a_game_that_was_saved_on_the_way_goes_on_there() {
    let mut it = village(7.3);
    sets_out(&mut it, 60.);
    goes_over(&mut it, 60.);
    it.run(60., 30.);
    let text = serde_json::to_string(&it.living.parish).unwrap();
    let was = here(&it).gone;
    let mut again = place(Place::Way, Vec2::ZERO);
    again.living.parish = serde_json::from_str(&text).unwrap();
    again.view = again.living.stands(&again.floor);
    again.draw(0.);
    assert!(hauler(&again).he.sits());
    let now = here(&again).gone;
    assert!((now - was).abs() < 1., "{was} {now}");
    assert!(again.view.eye.distance(it.view.eye) < 1.2);
    again.run(60., 10.);
    assert!(here(&again).gone > was + 12.);
}

#[test]
fn where_the_next_place_is_not_there_in_time_he_goes_over_in_the_dark() {
    let mut it = village(7.3);
    sets_out(&mut it, 60.);
    let lock = Lock::between(Place::Wharram, Place::Way).unwrap();
    let ends = route()
        .leg(0)
        .gone(Place::Wharram, lock.at(lock.long()))
        .unwrap();
    is_so_far(&mut it, ends + 2.);
    it.living.goes_over_in_the_dark(lock);
    it.living.keep_file();
    it.living.may_go();
    it.run(60., 3.);
    let was = here(&it).gone;
    let (to, parish) = it.living.sets_out().unwrap();
    assert_eq!((to, parish.place), (Place::Way, Place::Way));
    let mut there = place(Place::Way, Vec2::ZERO);
    there.living.parish = parish;
    there.view = there.living.stands(&there.floor);
    there.draw(0.);
    assert!(hauler(&there).he.sits() && here(&there).guide_up >= 1.);
    assert!((here(&there).gone - was).abs() < 1.);
    there.run(60., 5.);
    assert!(here(&there).gone > was + 5. && there.living.parish.sits_with("york"));
}

#[test]
fn whoever_is_brought_elsewhere_does_not_stay_on_the_cart() {
    let mut it = village(7.3);
    sets_out(&mut it, 60.);
    it.run(60., 5.);
    let there = it.at(0) + Vec2::new(30., -60.);
    it.moves(there);
    it.run(60., 0.5);
    assert!(!hauler(&it).has_him() && it.living.parish.paid.is_none());
    assert!(it.at(0).distance(there) < 0.5);
    // John goes on without him.
    it.run(60., 3.);
    assert!(here(&it).speed > 1.2);
}

#[test]
fn he_walks_beside_the_cart_through_a_lock() {
    let mut it = village(7.3);
    // John is just before the middle of the lane when he is there as well.
    let lock = Lock::between(Place::Wharram, Place::Way).unwrap();
    let over = route().leg(0).gone(Place::Wharram, lock.over()).unwrap();
    let parish = &mut it.living.parish;
    parish.hauls[0].goes = true;
    parish.hauled("york", over - 6.);
    it.living.systems.horses.forget();
    it.moves(lock.over() + Vec2::new(3., 0.));
    it.draw(1. / 60.);
    assert!(!hauler(&it).has_him() && here(&it).speed > 1.);
    let mut there = place(Place::Way, Vec2::ZERO);
    there.living.parish = it.living.waits_behind(lock);
    there.draw(0.);
    let before = axle(&it);
    it.crosses(there, lock);
    it.draw(1. / 60.);
    let far = axle(&it).distance(before + lock.shift().truncate());
    assert!(far < 0.05, "{far}");
    assert!(here(&it).speed > 1. && it.living.parish.paid.is_none());
}
