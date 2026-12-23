use super::*;
use crate::parish::{Act, Date, Moment, folk::tests::parish};

/// A lane from south to north with a wall across the west side.
fn ground() -> Footing {
    let edge = Vec2::splat(300.);
    let floor = Footing::level([-edge, edge], Vec2::splat(-200.)).unwrap();
    floor.with_solids(&[[-20., 9.9, -1., 10.1]])
}

const NORTH: [f32; 2] = [0., 1.];
const SOUTH: [f32; 2] = [0., -1.];

/// Who sees a man in the middle at this hour, from where they stand.
fn seen(hour: f64, flame: f32, at: [f32; 2], faces: [f32; 2]) -> Option<Witness> {
    let work = Some(Act::Work);
    let it = parish(hour, &[("alan", at, faces, "cart", work)]);
    it.who_sees(&ground(), Vec2::ZERO, flame).pop()
}

#[test]
fn he_is_seen_as_far_as_the_light_reaches() {
    // At noon everybody knows him across the green and sees a man half a mile
    // away, but nobody farther.
    let noon = |far| seen(12., 0., [0., far], SOUTH);
    assert!(noon(30.).unwrap().knows && !noon(80.).unwrap().knows);
    assert!(noon(30.).unwrap().well > noon(80.).unwrap().well);
    let far = seen(12., 0., [0., 299.], SOUTH).unwrap();
    assert!((far.far - 299.).abs() < 0.1 && far.well > 0.2);
    // By night, with the young moon down, he is a shape at a few paces.
    let night = |far| seen(23., 0., [0., far], SOUTH);
    assert!(night(1.5).unwrap().knows);
    assert!(!night(10.).unwrap().knows && night(40.).is_none());
    // A torch in his hand gives him away.
    let torch = seen(23., 200., [0., 150.], SOUTH).unwrap();
    assert!(!torch.knows && seen(23., 200., [0., 25.], SOUTH).unwrap().knows);
}

#[test]
fn nobody_sees_through_a_wall_or_behind_his_back() {
    // Beside the end of the wall and behind it.
    assert!(seen(12., 0., [3., 20.], SOUTH).is_some());
    assert!(seen(12., 0., [-3., 20.], SOUTH).is_none());
    assert!(seen(12., 0., [0., 20.], NORTH).is_none());
    // Out of the corner of his eye less than before him.
    let straight = seen(12., 0., [0., 40.], SOUTH).unwrap();
    let aside = seen(12., 0., [0., 40.], [1., -0.2]).unwrap();
    assert!(straight.knows && !aside.knows && aside.well < straight.well);
}

#[test]
fn whoever_sleeps_or_is_away_sees_nothing_and_the_best_one_comes_first() {
    let work = Some(Act::Work);
    let it = parish(
        12.,
        &[
            ("alan", [0., 60.], SOUTH, "cart", work),
            ("avice", [0., 12.], SOUTH, "north-3-bed", Some(Act::Sleep)),
            ("hugh", [0., 15.], SOUTH, "green", None),
            ("john-carter", [0., 8.], SOUTH, "malton", Some(Act::Away)),
        ],
    );
    let names = |all: Vec<Witness>| all.into_iter().map(|w| w.who).collect::<Vec<_>>();
    let floor = ground();
    assert_eq!(names(it.who_sees(&floor, Vec2::ZERO, 0.)), ["hugh", "alan"]);
    // A shout wakes her, talking does not.
    let hears = |loud| names(it.who_hears(&floor, Vec2::ZERO, loud));
    assert_eq!(hears(SHOUT), ["hugh", "avice", "alan"]);
    assert_eq!(hears(TALK), ["hugh"]);
}

#[test]
fn a_shout_carries_over_the_village_and_talk_a_few_steps() {
    let hears = |far, loud| {
        let it = parish(12., &[("alan", [0., far], SOUTH, "cart", Some(Act::Work))]);
        it.who_hears(&ground(), Vec2::ZERO, loud).pop()
    };
    assert!(hears(200., SHOUT).is_some() && hears(260., SHOUT).is_none());
    assert!(hears(12., TALK).is_some() && hears(20., TALK).is_none());
    assert!(hears(1., SHOUT).unwrap().well > 0.99);
    assert!(!hears(1., SHOUT).unwrap().knows);
}

/// The examples that the circular prints, with whole degrees.
#[test]
fn the_sun_gives_the_light_that_the_circular_reckons() {
    assert!((sun(90.) - 123_786.).abs() < 20., "{}", sun(90.));
    for (high, lux) in [(0., 697.), (-10., 0.0278), (-19., 2.7e-6)] {
        let [least, most] = [-0.5, 0.5].map(|by| sun(high + by));
        assert!((least..most).contains(&lux), "{least} {lux} {most}");
    }
    // Beyond that nothing is left of it.
    let all = (-80..=90).map(|high| sun(high as f32));
    assert!(all.clone().zip(all.skip(1)).all(|(a, b)| 0. < a && a < b));
}

#[test]
fn the_light_falls_with_the_sun() {
    let lux = |day, hour| {
        let (year, month) = (1368, 9);
        daylight(&Moment::at(Date { year, month, day }, hour).heavens())
    };
    assert!((30_000.0..90_000.).contains(&lux(5, 12.)));
    // At sunset it is some hundred lux, and an hour later next to nothing.
    let set = Moment::at(
        Date {
            year: 1368,
            month: 9,
            day: 5,
        },
        12.,
    )
    .daylight()[1];
    assert!((200.0..900.).contains(&lux(5, set)), "{}", lux(5, set));
    assert!(lux(5, set + 1.) < 1., "{}", lux(5, set + 1.));
    let mut last = f32::MAX;
    for i in 0..35 {
        let now = lux(5, 12. + 0.2 * f64::from(i));
        assert!(now <= last && now >= NIGHT);
        last = now;
    }
    // The full moon of that month gives light, the stars alone hardly any.
    let nights = (1..30).map(|day| lux(day, 24.));
    let (dark, bright) = nights.fold((f32::MAX, 0f32), |(a, b), x| (a.min(x), b.max(x)));
    assert!(dark < 0.002 && bright > 0.08, "{dark} {bright}");
}
