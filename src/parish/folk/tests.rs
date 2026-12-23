use super::*;
use crate::parish::{Date, Kinds};

/// Who he is, where, what he has before him, his place and what he does.
type Known<'a> = (&'a str, [f32; 2], [f32; 2], &'a str, Option<Act>);

/// A parish with these people in it. Nobody else is known.
pub fn parish(hour: f64, people: &[Known]) -> Parish {
    let mut it = Parish::begin(&Kinds::read().unwrap(), &[]);
    let (year, month, day) = (1368, 9, 5);
    it.now = Moment::at(Date { year, month, day }, hour);
    for &(who, at, faces, place, does) in people {
        let person = Person {
            at,
            faces,
            place: place.into(),
            does,
            called: None,
        };
        it.folk.insert(who.into(), person);
    }
    it
}

#[test]
fn others_can_ask_who_is_awake_at_work_at_home_and_near() {
    let south = [0., -1.];
    let mut it = parish(
        10.,
        &[
            (
                "nicholas",
                [-11., 31.],
                south,
                "smith-stand",
                Some(Act::Work),
            ),
            ("alan", [2., 12.], south, "corn-stack", None),
            ("avice", [77., 72.], south, "north-3-bed", Some(Act::Sleep)),
            (
                "john-carter",
                [-192., 114.],
                south,
                "malton",
                Some(Act::Away),
            ),
            (
                "juliana",
                [-10., 35.],
                south,
                "west-6-hall",
                Some(Act::Work),
            ),
            ("cecily", [-9., 33.], south, "west-6-hall", Some(Act::Work)),
        ],
    );
    let ask = |of: fn(&Parish, &str) -> bool, it: &Parish| {
        let all = ["nicholas", "alan", "avice", "john-carter", "nobody"];
        all.map(|who| of(it, who))
    };
    assert_eq!(ask(Parish::awake, &it), [true, true, false, false, false]);
    assert_eq!(
        ask(Parish::at_work, &it),
        [true, false, false, false, false]
    );
    // The yard belongs to the house where he lodges. Cecily is a guest there.
    assert_eq!(ask(Parish::at_home, &it), [true, false, true, false, false]);
    assert!(it.at_home("juliana") && !it.at_home("cecily"));

    let names = |metres| -> Vec<_> {
        let near = it.near(Vec2::new(-10., 34.), metres);
        assert!(near.is_sorted_by(|a, b| a.0 <= b.0));
        near.iter().map(|(_, who, _)| who.to_string()).collect()
    };
    assert_eq!(names(5.), ["juliana", "cecily", "nicholas"]);
    assert_eq!(names(1000.).len(), 5);

    // Somebody speaks to him. A sleeper does not hear it.
    it.call("nicholas", Vec2::new(-9., 30.), 60.);
    it.call("avice", Vec2::new(-9., 30.), 60.);
    let called = |who: &str| it.folk[who].called;
    assert_eq!(called("nicholas"), Some(([-9., 30.], it.now.after(60.))));
    assert_eq!(called("avice"), None);
}

#[test]
fn an_older_file_without_the_side_he_faces_still_opens() {
    let old = r#"{ "at": [1.0, 2.0], "place": "cart", "does": "work" }"#;
    let it: Person = serde_json::from_str(old).unwrap();
    assert_eq!((it.faces, it.called), ([0.; 2], None));
    let text = serde_json::to_string(&it).unwrap();
    assert!(!text.contains("called"));
}
