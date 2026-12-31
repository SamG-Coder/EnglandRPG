//! The right side of a page: the chosen thing drawn large, with all that there
//! is to know about it and what he can do with it.
use super::{
    canvas::{Canvas, Picture},
    page::{HEAD, NOTE, frame},
    store::{Hand, Ink, PLAN},
};
use crate::menu::{PackRow, Shelf};

/// From one line to the next, against the height of a letter.
const LEADS: f32 = 1.7;
/// How long a line can be.
pub const LONG: f32 = 560.;
/// The thing in its frame.
pub const LARGE: f32 = 322.;
/// If there is much to say, all of it is written smaller.
const SIZES: [f32; 4] = [NOTE, 0.93 * NOTE, SMALL, 0.8 * NOTE];
pub const SMALL: f32 = 0.86 * NOTE;
/// Between a key and what it does.
const GAP: f32 = 16.;

fn left() -> f32 {
    PLAN.split + 32.
}

/// Lines below each other. Returns the place of the next one.
fn lines(canvas: &mut Canvas, text: &str, y: f32, high: f32, ink: Ink) -> f32 {
    indented(canvas, text, [0., y], high, ink)
}

fn indented(canvas: &mut Canvas, text: &str, [x, y]: [f32; 2], high: f32, ink: Ink) -> f32 {
    let mut line = y;
    for row in Canvas::lines(Hand::Book, text, high, LONG - x) {
        canvas.write(Hand::Book, row, [left() + x, line], high, ink);
        line += LEADS * high;
    }
    line + 0.14 * high
}

/// Whether the line begins with a key, and what it does then.
fn key(text: &str) -> Option<(&str, &str)> {
    text.split_once("   ").filter(|(key, _)| !key.is_empty())
}

/// How many lines a text needs.
fn count(text: &str, high: f32) -> f32 {
    let (words, wide) = match key(text) {
        Some((name, words)) if name.len() > 1 => (words, LONG - 6.6 * high - GAP),
        Some((_, words)) => (words, LONG - 2. * high - GAP),
        None => (text, LONG),
    };
    Canvas::lines(Hand::Book, words, high, wide).len() as f32
}

/// What a key does, from this place on.
fn does(canvas: &mut Canvas, name: &str, words: &str, y: f32, high: f32) -> f32 {
    match canvas.key(name, [left(), y], high) {
        Some(wide) => indented(canvas, words, [wide + GAP, y], high, Ink::Brown),
        None => lines(canvas, &format!("{name}   {words}"), y, high, Ink::Brown),
    }
}

/// The picture in its frame.
fn large(canvas: &mut Canvas, picture: Picture) {
    let ring = [PLAN.split + 62., 214., PLAN.right - 38., 588.];
    frame(canvas, ring, 1.8);
    for (x, y) in [(0, 1), (2, 1), (0, 3), (2, 3)] {
        canvas.dot([ring[x], ring[y]], 5.5, Ink::Red, 0.9);
    }
    let middle = [0.5 * (ring[0] + ring[2]), 0.5 * (ring[1] + ring[3])];
    canvas.picture(picture, middle, LARGE);
}

/// The largest letters in which all these notes end above the foot of the page.
pub fn fitting(notes: &[&str], y: f32) -> Option<f32> {
    let foot = PLAN.band[1] - 24.;
    let needs = |high: f32| {
        let rows: f32 = notes.iter().map(|note| count(note, high) + 0.1).sum();
        (rows - 1.) * LEADS * high
    };
    SIZES.into_iter().find(|high| y + needs(*high) <= foot)
}

pub fn about(canvas: &mut Canvas, row: PackRow) {
    large(canvas, row.picture);
    let middle = 0.5 * (PLAN.split + PLAN.right);
    let mut y = 650.;
    let names = Canvas::lines(Hand::Text, row.name, HEAD, LONG + 10.);
    let (high, names) = if names.len() > 1 {
        let high = 0.88 * HEAD;
        (high, Canvas::lines(Hand::Text, row.name, high, LONG + 10.))
    } else {
        (HEAD, names)
    };
    for name in names.into_iter().take(2) {
        canvas.write_at(Hand::Text, name, [middle, y], high, Ink::Brown);
        y += 1.52 * high;
    }
    y += 5.;
    let (acts, said): (Vec<_>, Vec<_>) = (row.notes.into_iter())
        .filter(|note| !note.is_empty())
        .partition(|note| key(note).is_some());
    let mut said: Vec<_> = said.into_iter().map(|note| (note, Ink::Brown)).collect();
    if !row.with.is_empty() {
        said.insert(0, (row.with, Ink::Red));
    }
    let worth = row.worth.into_iter().filter(|note| !note.is_empty());
    said.extend(worth.map(|note| (note, Ink::Red)));
    let foot = PLAN.band[1] - 24.;
    let all: Vec<_> = said
        .iter()
        .map(|(note, _)| *note)
        .chain(acts.clone())
        .collect();
    let high = fitting(&all, y).unwrap_or(SIZES[3]);
    for (note, ink) in &said {
        y = lines(canvas, note, y, high, *ink);
    }
    // What he can do stands at the foot, wherever the rest ends.
    let rows: f32 = acts.iter().map(|note| count(note, high) + 0.1).sum();
    y = y.max(foot - (rows - 1.) * LEADS * high);
    for (name, words) in acts.into_iter().filter_map(key) {
        y = does(canvas, name, words, y, high);
    }
}

/// What he can do here, while he looks at nothing yet.
pub fn hints(canvas: &mut Canvas, shelf: Shelf) {
    large(canvas, Picture::named(shelf.sign()));
    let mut y = 660.;
    for hint in shelf.hints().into_iter().filter(|hint| !hint.is_empty()) {
        y = 12.
            + match key(hint) {
                Some((name, words)) => does(canvas, name, words, y, NOTE),
                None => lines(canvas, hint, y, NOTE, Ink::Brown),
            };
    }
}
