use super::*;
use crate::parish::{Date, Kinds};

fn at(day: i64, hour: f64) -> Moment {
    let (year, month) = (1368, 9);
    Moment::at(Date { year, month, day }, hour)
}

/// Tuesday the 5th of September, or another day of that month.
fn parish(day: i64, hour: f64) -> Parish {
    let kinds = Kinds::read().unwrap();
    let mut it = Parish::begin(&kinds, &[]);
    it.now = at(day, hour);
    it.pass(0., false);
    it
}

fn york() -> &'static Route {
    Route::of("york").unwrap()
}

/// So many hours go by, picture after picture.
fn goes_by(it: &mut Parish, hours: f64) {
    for _ in 0..(hours * 60.) as usize {
        it.pass(60., false);
    }
}

fn stands_beside(it: &mut Parish) {
    let haul = it.haul("york").unwrap();
    let [at, way] = haul.run().at(it.place, haul.gone).unwrap();
    it.stood = Some([(at + 1.5 * way.perp()).extend(1.6), Vec3::Y].map(Into::into));
}

#[test]
fn each_leg_goes_through_all_three_places_and_begins_where_the_last_one_ends() {
    let route = york();
    let places = [Place::Wharram, Place::Way, Place::York];
    for (leg, run) in route.legs.iter().enumerate() {
        let all: Vec<_> = run.stretches.iter().map(|it| it.place).collect();
        let mut wish = places.to_vec();
        if leg == 1 {
            wish.reverse();
        }
        assert_eq!(all, wish);
        assert!((1500. ..1700.).contains(&run.long()), "{}", run.long());
        // Whoever goes on in the next place is where he was.
        for places in all.windows(2) {
            let lock = Lock::between(places[0], places[1]).unwrap();
            let [_, last] = run.within(places[0]).unwrap();
            let [first, _] = run.within(places[1]).unwrap();
            assert!(last - first > lock.long() + 20., "{}", last - first);
            for i in 0..=40 {
                let gone = first + (last - first) * i as f32 / 40.;
                let [here, way] = run.at(places[0], gone).unwrap();
                let [there, leads] = run.at(places[1], gone).unwrap();
                let far = there.distance(here + lock.shift().truncate());
                assert!(far < 0.12 && way.dot(leads) > 0.98, "{gone}: {far}");
            }
            // Everybody goes over at the same point of it.
            let over = run.gone(places[0], lock.over()).unwrap();
            assert_eq!(run.place(over - 0.5), places[0]);
            assert_eq!(run.place(over + 0.5), places[1]);
        }
    }
    let [out, home] = [0, 1].map(|leg| &route.legs[leg]);
    for (last, first, place) in [(out, home, Place::York), (home, out, Place::Wharram)] {
        let end = last.at(place, last.long()).unwrap();
        let start = first.at(place, 0.).unwrap();
        assert!(end[0].distance(start[0]) < 8. && end[1].dot(start[1]) < -0.9);
    }
}

#[test]
fn he_drives_on_three_days_of_the_week_and_never_on_a_feast() {
    let days: Vec<_> = (4..=17)
        .filter(|day| york().drives_on(at(*day, 9.)))
        .collect();
    // The fourteenth is a feast.
    assert_eq!(days, [5, 7, 9, 12, 16]);
    for day in 0..400 {
        let now = at(1, 9.).after(f64::from(day) * 86_400.);
        let drives = york().drives_on(now);
        assert!(!drives || [1, 3, 5].contains(&now.weekday()));
        assert!(!drives || now.rest_day().is_none());
    }
}

#[test]
fn he_goes_by_the_clock_and_is_home_on_the_same_day() {
    // Not only in September, but also when the days are short.
    for (from, latest) in [(at(5, 0.), 21.), (at(5, 0.).after(98. * 86_400.), 22.5)] {
        let mut it = parish(5, 0.);
        it.now = from;
        let [rise, set] = it.now.daylight();
        assert!(york().drives_on(from) && it.haul("york").is_none());
        goes_by(&mut it, rise + 1.4);
        assert!(it.haul("york").is_none() && !it.is_on_the_road("john-carter"));
        goes_by(&mut it, 0.3);
        let haul = it.haul("york").unwrap();
        assert!(!haul.goes && haul.place() == Place::Wharram && haul.horse == "bay");
        assert!(it.is_hitched("bay") && it.is_on_the_road("john-carter"));
        goes_by(&mut it, 1.);
        let haul = it.haul("york").unwrap().clone();
        assert!(haul.goes && haul.gone > 5.);
        let mut seen = vec![haul.place()];
        let mut left = 0.;
        let mut before = haul.gone;
        while it.haul("york").is_some() {
            goes_by(&mut it, 0.1);
            let Some(haul) = it.haul("york") else { break };
            seen.push(haul.place());
            assert!(haul.leg == 1 || haul.gone > before || haul.gone == 0.);
            before = haul.gone;
            if haul.leg == 1 && haul.goes && left == 0. {
                left = it.now.hour();
            }
        }
        seen.dedup();
        let [way, york] = [Place::Way, Place::York];
        assert_eq!(seen, [Place::Wharram, way, york, way, Place::Wharram]);
        // Three hours before sunset, or once the horse has rested.
        assert!(left > set - 3.2, "{left}");
        assert!(it.now.hour() < latest && it.now.hour() > left + 3.5);
        assert!(!it.is_hitched("bay") && !it.is_on_the_road("john-carter"));
        // That was all for today.
        goes_by(&mut it, 1.);
        assert!(it.haul("york").is_none());
    }
}

#[test]
fn hours_that_nobody_has_seen_bring_him_to_the_same_place() {
    for hours in [2., 4.5, 8., 11., 15.] {
        let mut slow = parish(5, 5.);
        goes_by(&mut slow, hours);
        let mut fast = parish(5, 5.);
        fast.pass(hours * HOUR, true);
        let [slow, fast] = [&slow, &fast].map(|it| it.haul("york").cloned());
        assert_eq!(slow.is_some(), fast.is_some(), "{hours}");
        let Some((slow, fast)) = slow.zip(fast) else {
            continue;
        };
        assert_eq!((slow.leg, slow.goes), (fast.leg, fast.goes), "{hours}");
        assert!((slow.gone - fast.gone).abs() < 1., "{hours}");
    }
    // Whoever comes to the village in the afternoon does not see him leave.
    let mut it = parish(5, 4.);
    it.pass(9. * HOUR, false);
    assert_eq!(it.haul("york").unwrap().place(), Place::York);
}

#[test]
fn whoever_has_paid_is_waited_for_and_then_they_leave_at_once() {
    let mut it = parish(5, 7.5);
    let before = it.man.purse.sum();
    stands_beside(&mut it);
    it.pays_for_a_seat(york(), false).unwrap();
    assert_eq!(it.man.purse.sum(), before - money::PENNY);
    // The hour at which he would have left goes by.
    for _ in 0..90 {
        it.pass(60., false);
    }
    assert!(!it.haul("york").unwrap().goes && it.paid.is_some());
    it.paid.as_mut().unwrap().up = true;
    it.pass(1., false);
    assert!(it.haul("york").unwrap().goes && it.sits_with("york"));
    // He gets down on the way, and they stand until he is up again.
    it.hauled("york", 30.);
    stands_beside(&mut it);
    it.paid.as_mut().unwrap().up = false;
    it.pass(60., false);
    assert_eq!(it.haul("york").unwrap().gone, 30.);
    // But not if he goes away.
    it.stood = Some([[0., 0., 1.6], [0., 1., 0.]]);
    it.pass(60., false);
    assert!(it.paid.is_none());
    it.pass(60., false);
    assert!(it.haul("york").unwrap().gone > 33.);
}

/// The road from York to the castle is there, and he is at this point of it.
fn north(place: Place, hour: f64) -> Parish {
    let mut it = parish(5, hour);
    it.open = Place::ALL.into_iter().collect();
    it.man.purse = money::Purse::of(4000);
    it.arrives(place);
    it.pass(1., false);
    it
}

fn pays(it: &mut Parish, route: &str) {
    let haul = it.haul(route).unwrap();
    let [at, way] = haul.run().at(it.place, haul.gone).unwrap();
    it.stood = Some([(at + 1.5 * way.perp()).extend(1.6), Vec3::Y].map(Into::into));
    it.pays_for_a_seat(Route::of(route).unwrap(), false)
        .unwrap();
}

#[test]
fn whoever_goes_north_waits_at_the_nearer_end_of_his_road() {
    let north_of = |place| north(place, 8.);
    let ends = |it: &Parish| ["north", "mounth"].map(|id| it.haul(id).unwrap().place());
    let (york, tay, castle) = (Place::York, Place::Tay, Place::Urquhart);
    for (place, wish) in [
        (Place::Wharram, [york, tay]),
        (york, [york, tay]),
        (Place::Vale, [york, tay]),
        (Place::Tweed, [tay, tay]),
        (tay, [tay, tay]),
        (Place::Ness, [tay, castle]),
        (castle, [tay, castle]),
    ] {
        assert_eq!(ends(&north_of(place)), wish, "{place:?}");
    }
    // He goes about, and they are where he needs them. By themselves they do
    // not set out, and they live as on any other day.
    let mut it = north_of(york);
    goes_by(&mut it, 30.);
    assert_eq!(ends(&it), [york, tay]);
    assert!(!it.is_on_the_road("simon-tait") && it.is_hitched("carrier"));
    it.arrives(castle);
    it.pass(60., false);
    assert_eq!(ends(&it), [tay, castle]);
    // Without all pieces of the road there is only the older journey.
    let mut old = parish(5, 8.);
    old.arrives(york);
    old.pass(60., false);
    assert!(old.haul("north").is_none() && old.may_set_out().is_some());
    assert!(it.has_the_road_north() && it.may_set_out().is_none());
}

#[test]
fn whoever_has_paid_for_the_road_north_pays_once_and_comes_as_far_as_it_goes() {
    let mut it = north(Place::York, 7.);
    let before = it.man.purse.sum();
    pays(&mut it, "north");
    assert_eq!(before - it.man.purse.sum(), 36 * money::PENNY);
    assert!(it.is_on_the_road("simon-tait"));
    let route = Route::of("north").unwrap();
    assert_eq!(route.leads_to(0), "the Tay");
    assert_eq!(route.leads_to(3), "York");
    it.paid.as_mut().unwrap().up = true;
    let mut legs = vec![];
    let mut now = Place::York;
    for _ in 0..60 * 14 {
        it.pass(60., false);
        let haul = it.haul("north").unwrap().clone();
        legs.push(haul.leg);
        // The cart takes him along.
        if haul.place() != now {
            it.goes_a_stage(now, haul.place());
            now = haul.place();
            it.place = now;
        }
        let gone = haul.gone;
        let [at, way] = haul.run().at(it.place, gone).unwrap();
        it.stood = Some([at.extend(0.), way.extend(0.)].map(Into::into));
        if haul.leg == 3 {
            break;
        }
        assert_eq!(it.paid.as_ref().unwrap().leg, haul.leg);
    }
    legs.dedup();
    assert_eq!(legs, [0, 1, 2, 3]);
    // He owes the days of somebody who has no horse of his own.
    assert_eq!((it.place, it.days_owed()), (Place::Tay, 5 + 7 + 7));
    assert!(
        it.now.hour() > 14. && it.now.hour() < 20.,
        "{}",
        it.now.hour()
    );
    // Now he has to get down, and nobody drives on with him.
    goes_by(&mut it, 2.);
    assert_eq!(it.haul("north").unwrap().leg, 3);
    assert_eq!(it.paid.as_ref().unwrap().leg, 2);
}

#[test]
fn nobody_drives_in_the_dark() {
    let mut it = north(Place::York, 21.);
    pays(&mut it, "north");
    it.paid.as_mut().unwrap().up = true;
    goes_by(&mut it, 1.);
    assert!(!it.haul("north").unwrap().goes && it.waits_for_light("north"));
    goes_by(&mut it, 9.);
    assert!(it.haul("north").unwrap().goes && !it.waits_for_light("north"));
    let rise = Place::York.daylight(it.now)[0];
    let gone = it.haul("north").unwrap().gone;
    let since = f64::from(gone / 1.25 * CLOCK) / HOUR;
    assert!((it.now.hour() - since - (rise - 0.5)).abs() < 0.1);
}

#[test]
fn whoever_sleeps_on_the_way_north_owes_the_same_days() {
    let mut it = north(Place::York, 7.);
    pays(&mut it, "north");
    it.paid.as_mut().unwrap().up = true;
    it.pass(1., false);
    let (then, _) = it.sleeps_on_the_way().unwrap();
    assert_eq!((then.place, then.days_owed()), (Place::Wear, 5));
    assert!(then.sits_with("north") && then.haul("north").unwrap().goes);
}

#[test]
fn he_does_not_leave_while_somebody_speaks_to_him() {
    let mut it = parish(5, 8.);
    let john = crate::parish::Person {
        at: [-140., 91.],
        faces: [0., 1.],
        place: "route-york".into(),
        does: Some(crate::parish::Act::Work),
        called: None,
    };
    it.folk.insert("john-carter".into(), john);
    for _ in 0..30 {
        it.call("john-carter", Vec2::new(-140., 93.), 120.);
        it.pass(60., false);
    }
    assert!(!it.haul("york").unwrap().goes);
    it.folk.get_mut("john-carter").unwrap().called = None;
    it.pass(1., false);
    assert!(it.haul("york").unwrap().goes);
}

#[test]
fn nobody_rides_for_nothing_but_he_can_work_for_it() {
    let mut it = parish(5, 7.5);
    it.man.purse = money::Purse::of(3);
    stands_beside(&mut it);
    let no = it.pays_for_a_seat(york(), false).unwrap_err();
    assert!(no.contains("1d"), "{no}");
    assert!(it.paid.is_none());
    it.pays_for_a_seat(york(), true).unwrap();
    assert!(it.paid.as_ref().unwrap().works && it.man.purse.sum() == 3);
    let mut early = parish(5, 6.);
    assert!(early.pays_for_a_seat(york(), true).is_err());
}

#[test]
fn whoever_sleeps_on_the_way_wakes_up_shortly_before_its_end() {
    let mut it = parish(5, 7.5);
    stands_beside(&mut it);
    it.pays_for_a_seat(york(), false).unwrap();
    it.paid.as_mut().unwrap().up = true;
    it.pass(1., false);
    let (then, seconds) = it.sleeps_on_the_way().unwrap();
    assert!((3.5 * HOUR..5. * HOUR).contains(&seconds), "{seconds}");
    assert!((then.now.since(it.now) - seconds).abs() < 1.);
    assert_eq!(then.place, Place::York);
    let haul = then.haul("york").unwrap();
    assert!(haul.goes && haul.leg == 0 && then.sits_with("york"));
    assert!((haul.run().long() - haul.gone - WAKES).abs() < 0.1);
    assert!(then.sleeps_on_the_way().is_none());
    // The state is as good as any that is saved.
    let kinds = Kinds::read().unwrap();
    then.check(&kinds).unwrap();
    let text = serde_json::to_string(&then).unwrap();
    let again: Parish = serde_json::from_str(&text).unwrap();
    assert_eq!((again.hauls, again.paid), (then.hauls, then.paid));
}

#[test]
fn he_takes_a_horse_that_is_his_own_and_at_home() {
    let mut it = parish(5, 6.);
    let bay = Horse::of("bay").unwrap();
    it.leaves(bay, [Vec2::new(40., 0.), Vec2::X], None, false);
    it.now = at(5, 7.4);
    it.pass(0., false);
    assert_eq!(it.haul("york").unwrap().horse, "brown");
    assert!(it.stands(bay).is_some());
    assert!(it.stands(Horse::of("brown").unwrap()).is_none());
    // Without any horse there is no cart.
    let mut it = parish(5, 6.);
    for id in ["bay", "brown", "grey"] {
        it.leaves(Horse::of(id).unwrap(), [Vec2::ZERO, Vec2::X], None, false);
    }
    it.now = at(5, 7.4);
    it.pass(0., false);
    assert!(it.haul("york").is_none());
}
