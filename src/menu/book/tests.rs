use super::{canvas::Canvas, store::Hand, *};
use crate::parish::Kinds;

#[test]
fn every_kind_of_thing_has_a_picture_of_its_own() {
    let kinds = Kinds::read().unwrap();
    let without: Vec<_> = kinds
        .iter()
        .filter(|it| Sign::of(&it.id).is_none())
        .collect();
    let names: Vec<_> = without.iter().map(|it| it.id.as_str()).collect();
    assert!(
        names.is_empty(),
        "nobody has drawn {names:?}: add them to tools/book/goods.py and run tools/book/bind.py"
    );
    // Whatever nobody knows is a sack, and nothing breaks.
    assert_eq!(
        Picture::named("no such thing"),
        Picture::plain(Sign::sack())
    );
}

#[test]
fn every_sign_of_a_trade_a_task_and_a_skill_is_drawn() {
    use crate::parish::{Calling, Skill};
    for calling in Calling::all() {
        assert!(Sign::of(&calling.id).is_some(), "{}", calling.id);
        for task in &calling.tasks {
            assert!(Sign::of(&task.id).is_some(), "{}", task.id);
        }
    }
    for skill in Skill::all() {
        let name = format!("{:?}", skill.id).to_lowercase();
        assert!(Sign::of(&name).is_some(), "{name}");
    }
}

#[test]
fn the_two_hands_know_every_letter_of_the_lists() {
    let kinds = Kinds::read().unwrap();
    let names = kinds.iter().map(|it| it.name.as_str());
    let people = crate::parish::PEOPLE.values().map(|it| it.name.as_str());
    for text in names
        .chain(people)
        .chain(["3s 4½d ¼ ¾ × 12 · \"I?\" (so) – £!"])
    {
        for sign in text.chars() {
            assert!(store::is_known(sign), "{sign:?} in {text:?}");
        }
    }
}

#[test]
fn a_text_breaks_between_words_and_no_line_is_too_long() {
    let text = "You can have it back for what he gave, and nobody has to know of it.";
    let lines = Canvas::lines(Hand::Book, text, 27., 400.);
    assert_eq!(lines.join(" "), text);
    assert!(lines.len() > 1);
    for line in lines {
        assert!(Canvas::length(Hand::Book, line, 27.) <= 400., "{line}");
    }
}

#[test]
fn the_longest_names_still_have_room() {
    let one = |hand, text: &str, high, wide| Canvas::lines(hand, text, high, wide).len();
    // Beside the widest price or weight there is so much left.
    let least = page::least_room();
    for kind in Kinds::read().unwrap().iter() {
        let name = format!("{} × 12", kind.name);
        let rows = one(Hand::Book, &name, page::SMALLER[1], least);
        assert!(rows <= 2, "{name} needs {rows} lines in the list");
        let rows = one(Hand::Text, &name, 0.88 * page::HEAD, aside::LONG + 10.);
        assert!(rows <= 2, "{name} needs {rows} lines beside it");
    }
    // Somebody's name and what he does stand over the list on one line, and one
    // can still read it.
    for it in crate::parish::PEOPLE.values() {
        let long = Canvas::length(Hand::Text, &it.name, page::HEAD);
        let high = page::HEAD * (page::NAMED / long).min(1.);
        assert!(high > page::LESS, "{} is {long} long", it.name);
    }
}

#[test]
fn as_much_as_can_be_said_about_a_thing_ends_above_the_foot() {
    // Each as long as `width` allows it, below a name on two lines.
    let mut note = String::new();
    while width(&note, 17.).unwrap() < 470. {
        note += "It is so. ";
    }
    let does = format!("X   {}", &note[..note.len() / 2]);
    let worth = "Henry Rogerson mends it for 1s 11¾d.";
    let y = 650. + 2. * 1.52 * 0.88 * page::HEAD + 5.;
    assert!(aside::fitting(&[&note, &note, worth, worth, &does], y).is_some());
    assert!(aside::fitting(&["In good repair."], y).unwrap() > aside::SMALL);
}

#[test]
fn the_leaf_lies_within_every_picture() {
    for size in [
        [1280, 720],
        [1920, 1200],
        [2560, 1440],
        [3440, 1440],
        [3840, 2160],
    ] {
        let ([x, y], [w, h], unit) = place(size);
        assert!(
            x + w < size[0] && y + h <= size[1] && unit > 0.4,
            "{size:?}"
        );
        assert!(4 * u64::from(w) * u64::from(h) <= crate::legend::bytes(size));
        // There is room for him beside it.
        assert!((x + w) as f32 <= 0.62 * size[0] as f32);
    }
}
