//! John Carter on his way to York and home, without a picture.
use super::super::super::tests::herd;
use super::*;
use crate::{
    parish::{Date, Lock},
    viewer::living::folk::tests::Stage,
};
use std::cell::Cell;

const JOHN: usize = 2;
const SIMON: usize = 3;
const HORSES: [&str; 6] = ["bay", "brown", "grey", "carrier", "bethocs", "garron"];

thread_local! {
    /// Whose road a test is about.
    static ROAD: Cell<&'static str> = const { Cell::new("york") };
}

/// From now on this test is about that one.
pub fn road_is(road: &'static str) {
    ROAD.set(road);
}

fn road() -> &'static str {
    ROAD.get()
}

fn route() -> &'static Route {
    Route::of(road()).unwrap()
}

/// The number of the driver in every cast of these tests.
fn driver() -> usize {
    if road() == "york" { JOHN } else { SIMON }
}

/// Tuesday the 5th of September.
pub fn tuesday(hour: f64) -> Moment {
    let (year, month, day) = (1368, 9, 5);
    Moment::at(Date { year, month, day }, hour)
}

/// Everything of a place that the road needs, with him at this point.
pub fn place(place: Place, at: Vec2) -> Stage {
    let second = match place {
        Place::York => "york-peter-drax",
        _ => "nicholas",
    };
    among(place, at, second, &[])
}

/// The same with other people. He could have to fight with the second one.
pub fn among(place: Place, at: Vec2, second: &str, more: &[&str]) -> Stage {
    // Whoever drives through it comes along, whatever the cast says.
    let mut cast = vec!["william", second, "john-carter"];
    if !matches!(place, Place::Wharram | Place::Way) {
        cast.push("simon-tait");
    }
    if Route::of("mounth").is_some_and(|it| it.goes_through(place)) {
        cast.push("bethoc");
    }
    cast.extend(more);
    let mut it = Stage::real(&cast, place, at);
    let men = it.living.cast.len();
    let mut horses = herd(&HORSES, &mut it.floor);
    horses.walks = (0..men).map(|_| it.bout.duel.walk(0)).collect();
    horses.walk = horses.walks.first().cloned();
    horses.men = men;
    horses.hauls = Hauler::all(place, &it.living.cast, &mut it.floor);
    horses.droves = drove::Drover::all(place, &it.living.cast, &horses.all);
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

pub fn hauler(it: &Stage) -> &Hauler {
    let mut all = it.living.systems.horses.hauls.iter();
    all.find(|it| it.route.id == road())
        .expect("he drives here")
}

pub(in crate::viewer::living::horses::carrier) fn here(it: &Stage) -> &Here {
    hauler(it).here.as_ref().expect("no cart")
}

/// Where its axle is. The ground is level in all places here.
fn axle(it: &Stage) -> Vec2 {
    here(it).cart.solids()[0].centre
}

/// Nothing of note happens on the way until the cart is so far.
pub fn is_so_far(it: &mut Stage, gone: f32) {
    let parish = &mut it.living.parish;
    let left = gone - parish.haul(road()).unwrap().gone;
    parish.now = parish.now.after(f64::from(left / route().pace) * 15.);
    let haul = parish.haul(road()).unwrap().clone();
    let [at, way] = haul.run().at(parish.place, gone).unwrap();
    parish.stood = Some([at.extend(0.), way.extend(-0.05)].map(Into::into));
    parish.hauled(road(), gone);
    it.living.systems.horses.forget();
    it.view = it.living.stands(&it.floor);
    it.draw(0.);
    it.draw(1. / 60.);
    assert!(hauler(it).he.sits() && (here(it).gone - gone).abs() < 1.5);
}

pub fn looks_at_the_seat(it: &mut Stage) {
    let perch = here(it).cart.perch(false, |p| it.floor.ground_height(p));
    let beside = perch.from.truncate() - 0.9 * perch.faces;
    it.moves(beside);
    let look = perch.seat - it.view.eye;
    it.view = chase::control(it.view.eye, look);
    it.run(60., 0.3);
}

/// He pays and sits down, and they go.
pub fn sets_out(it: &mut Stage, hz: f32) {
    it.run(hz, 1.);
    looks_at_the_seat(it);
    let hint = it.living.hint();
    let who = parish::PEOPLE[&route().driver].known();
    let ends = format!(" with {who} for {}", written(route().fare()));
    assert!(
        hint.starts_with("X   Ride ") && hint.ends_with(&ends),
        "{hint}"
    );
    assert!(it.press(K::KeyX));
    it.run(hz, 16.);
    assert!(hauler(it).he.sits() && here(it).guide_up >= 1.);
    assert!(it.living.parish.sits_with(road()));
}

/// The cart goes on until it is over the next lock.
fn goes_over(it: &mut Stage, hz: f32) -> Stage {
    let from = it.living.parish.place;
    let haul = it.living.parish.haul(road()).unwrap();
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
    let frames = [0, driver()].map(|i| it.at(i));
    let axle = self::axle(it);
    let speed = here(it).speed;
    let before = it.crosses(there, lock);
    let by = lock.shift().truncate();
    // What they leave has neither of them any more.
    assert!(hauler(&before).here.is_none() && !hauler(&before).has_him());
    assert!(before.living.parish.hidden.contains(&route().driver));
    let horse = &before.living.systems.horses.all[here(it).horse];
    assert!(horse.last.is_none() && horse.stands.is_none());
    assert_eq!(it.living.parish.place, to);
    it.draw(1. / hz);
    // The next picture goes on from the last one.
    for (was, i) in frames.iter().zip([0, driver()]) {
        let step = it.at(i).distance(*was + by);
        assert!(step < 2.5 / hz + 0.01, "{i}: {step}");
    }
    let now = self::axle(it);
    assert!(now.distance(axle + by) < 2.5 / hz + 0.01);
    assert!((here(it).speed - speed).abs() < 0.2 && it.living.parish.sits_with(road()));
    before
}

/// Neither he nor any horse is in two places, and none of them stands about
/// where he should not.
fn everybody_is_once(it: &Stage) {
    let all = &it.living.systems.horses.all;
    let parish = &it.living.parish;
    for (i, horse) in all.iter().enumerate() {
        let drawn = it.living.systems.horses.theirs(parish).contains(&i);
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

/// What can be read at the foot of the picture, if it is one of his lines for
/// this case.
fn says(it: &mut Stage, case: &str) -> bool {
    let all = crate::parish::words::all(case, "john-carter");
    assert!(!all.is_empty(), "he has nothing to say for {case}");
    let line = it.living.cue().map_or("", |(line, _)| line);
    all.iter().any(|own| line.ends_with(own))
}

/// Whoever drives or leads has lines for every place at which his road wants him
/// to say something, and for what can always happen.
#[test]
fn they_have_words_for_every_stretch_of_their_roads() {
    let mut count = vec![];
    for route in ROUTES.iter() {
        let mut cases = vec!["cart-fare", "cart-work", "cart-poor"];
        if route.goes_through(Place::York) {
            cases.extend(["cart-horse", "cart-down", "cart-dark"]);
        }
        let always = cases.len();
        for leg in 0..route.legs() {
            let run = route.leg(leg);
            let marks = (0..run.long() as usize).map(|gone| gone as f32);
            cases.extend(marks.filter_map(|gone| run.says([gone, gone + 1.])));
        }
        count.push((route.id.as_str(), cases.len() - always));
        for case in cases {
            let all = crate::parish::words::all(case, &route.driver);
            assert!(!all.is_empty(), "{} has nothing for {case}", route.driver);
        }
    }
    count.sort();
    assert_eq!(count, [("mounth", 10), ("north", 13), ("york", 8)]);
}

/// He calls to him once, takes his penny with another word, and says on the way
/// what belongs there.
#[test]
fn he_calls_and_thanks_and_talks_on_the_way() {
    let mut it = village(7.3);
    it.run(30., 0.2);
    assert!(says(&mut it, "cart-ready"), "{:?}", it.living.cue());
    it.run(30., 12.);
    assert!(it.living.cue().is_none(), "he goes on calling");
    looks_at_the_seat(&mut it);
    assert!(it.press(K::KeyX));
    it.draw(1. / 30.);
    assert!(says(&mut it, "cart-fare"), "{:?}", it.living.cue());
    it.run(30., 16.);
    assert!(hauler(&it).he.sits());
    for (case, gone) in [("cart-village", 18.), ("cart-down", 60.)] {
        is_so_far(&mut it, gone);
        it.run(30., 8.);
        if case == "cart-down" {
            assert!(it.press(K::KeyX));
            it.draw(1. / 30.);
        }
        assert!(says(&mut it, case), "{case}: {:?}", it.living.cue());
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

/// He is on the road north, beside the cart of Simon or another one that waits
/// for a guest there, in this place at this hour.
pub fn north(road: &'static str, there: Place, hour: f64) -> Stage {
    ROAD.set(road);
    let route = route();
    let mut it = place(there, Vec2::new(0., 1.));
    it.living.parish.man.purse = parish::Purse::of(4000);
    it.living.parish.now = tuesday(hour);
    it.living.parish.pass(0., false);
    let haul = it.living.parish.haul(road).unwrap();
    assert_eq!(haul.place(), there);
    let [at, way] = route.leg(haul.leg).at(there, STANDS).unwrap();
    it.moves(at - 3. * way.perp());
    it.draw(0.);
    it
}

#[test]
fn simon_takes_him_from_york_to_the_yard_by_the_tay() {
    let mut it = north("north", Place::York, 8.);
    // The older journey does not wait for him any more.
    assert!(it.living.systems.horses.carrier.is_none());
    sets_out(&mut it, 60.);
    goes_over(&mut it, 60.);
    goes_over(&mut it, 60.);
    assert_eq!(
        (it.living.parish.place, it.living.parish.days_owed()),
        (Place::Wear, 5)
    );
    // At the cross they stand for a while, and then he goes on with him.
    is_so_far(&mut it, route().leg(0).long() - 6.);
    it.run(60., 12.);
    let haul = it.living.parish.haul("north").unwrap().clone();
    assert!(haul.leg == 1 && !haul.goes && here(&it).speed == 0.);
    assert!(hauler(&it).he.sits() && here(&it).guide_up >= 1.);
    let stands = axle(&it);
    it.run(60., 30.);
    assert!(it.living.parish.haul("north").unwrap().goes);
    assert!(here(&it).leg == 1 && axle(&it).distance(stands) > 3.);
    // The road goes on where it was, and nobody has turned round.
    assert!(hauler(&it).he.sits() && it.living.parish.sits_with("north"));
    goes_over(&mut it, 60.);
    is_so_far(&mut it, route().leg(1).long() - 4.);
    it.run(60., 8.);
    assert!(here(&it).leg == 2 && !it.living.parish.haul("north").unwrap().goes);
    // He gets down there, and they wait as long as he is near.
    assert!(it.press(K::KeyX));
    it.run(60., 8.);
    assert!(!it.living.keeps_him() && it.living.parish.paid.as_ref().unwrap().leg == 2);
    let stands = axle(&it);
    it.run(60., 40.);
    assert!(axle(&it).distance(stands) < 0.05);
    looks_at_the_seat(&mut it);
    assert_eq!(it.living.hint(), "X   Climb up");
    assert!(it.press(K::KeyX));
    it.run(60., 20.);
    assert!(hauler(&it).he.sits() && here(&it).speed > 1.);
    goes_over(&mut it, 60.);
    is_so_far(&mut it, route().leg(2).long() - 6.);
    it.run(60., 12.);
    // That is as far as a cart goes.
    assert_eq!(it.living.hint(), "X   Get down");
    assert!(it.press(K::KeyX));
    it.run(60., 8.);
    assert!(it.living.parish.paid.is_none() && !it.living.keeps_him());
    let away = it.view.eye.truncate() + 20. * here(&it).cart.way();
    it.moves(away);
    it.view = chase::control(it.view.eye, here(&it).cart.way().extend(0.));
    it.run(60., 10.);
    assert!(here(&it).leg == 3, "{}", here(&it).leg);
    assert_eq!(it.living.parish.days_owed(), 5 + 7 + 7);
}

#[test]
fn whoever_loads_a_game_in_york_finds_simon_before_the_bar() {
    let mut it = north("north", Place::York, 8.);
    let at = axle(&it);
    // A file does not say which places this start has.
    let text = serde_json::to_string(&it.living.parish).unwrap();
    it.living.parish = serde_json::from_str(&text).unwrap();
    assert!(!it.living.parish.has_the_road_north());
    it.run(60., 1.);
    assert!(it.living.parish.has_the_road_north());
    assert!(it.living.parish.haul("north").is_some() && axle(&it).distance(at) < 0.1);
}

#[test]
fn simon_takes_him_home_to_york() {
    let mut it = north("north", Place::Tay, 7.);
    sets_out(&mut it, 60.);
    goes_over(&mut it, 60.);
    is_so_far(&mut it, route().leg(3).long() - 6.);
    it.run(60., 12.);
    assert_eq!(here(&it).leg, 4);
    it.run(60., 30.);
    assert!(it.living.parish.haul("north").unwrap().goes);
    goes_over(&mut it, 60.);
    is_so_far(&mut it, route().leg(4).long() - 6.);
    it.run(60., 45.);
    assert!(here(&it).leg == 5 && it.living.parish.haul("north").unwrap().goes);
    goes_over(&mut it, 60.);
    goes_over(&mut it, 60.);
    assert_eq!(it.living.parish.place, Place::York);
    is_so_far(&mut it, route().leg(5).long() - 6.);
    it.run(60., 12.);
    assert_eq!(it.living.hint(), "X   Get down");
    assert!(it.press(K::KeyX));
    it.run(60., 8.);
    assert!(it.living.parish.paid.is_none() && !it.living.keeps_him());
    assert_eq!(it.living.parish.haul("north").unwrap().leg, 0);
    // Seven days to the Tweed, seven to the cross and five to York.
    assert_eq!(it.living.parish.days_owed(), 19);
}

#[test]
fn the_cart_comes_after_whoever_walks_ahead() {
    let mut it = north("north", Place::York, 8.);
    sets_out(&mut it, 60.);
    it.run(60., 5.);
    assert!(it.press(K::KeyX));
    it.run(60., 7.);
    let (stands, way) = (here(&it).gone, here(&it).cart.way());
    let horse = it.living.systems.horses.all[here(&it).horse].at();
    it.moves(horse + 6. * way + 1.5 * way.perp());
    it.run(60., 5.);
    assert!((here(&it).gone - stands).abs() < 0.1);
    // He goes on in steps, and stands between them.
    for step in 1..=8 {
        it.moves(horse + (6. + 2. * step as f32) * way + 1.5 * way.perp());
        it.run(60., 1.6);
    }
    it.run(60., 6.);
    let gone = here(&it).gone - stands;
    assert!(
        (14. ..18.5).contains(&gone) && here(&it).speed.abs() < 0.05,
        "{gone}"
    );
    assert!(it.living.parish.paid.is_some());
    looks_at_the_seat(&mut it);
    assert_eq!(it.living.hint(), "X   Climb up");
}
