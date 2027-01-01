//! What tools/book has drawn: the leaf, the pictures of things and signs, the
//! letters of two hands and the marks of wear. It is unpacked once, and what
//! the page needs is kept in the size of the screen.
use crate::menu::scale::{Picture, Size, packed, scaled};
use serde::Deserialize;
use std::{
    collections::{BTreeMap, HashMap, VecDeque},
    sync::{Arc, LazyLock, Mutex, MutexGuard, PoisonError},
};

const LARGE: &[u8] = include_bytes!("../../../assets/book/large.bin");

macro_rules! drawn {
    ($name:literal) => {
        Picture::read(include_bytes!(concat!("../../../assets/book/", $name))).expect($name)
    };
}

/// Where everything lies on the leaf (assets/book/plan.json).
#[derive(Debug, Deserialize)]
pub struct Plan {
    pub size: [f32; 2],
    pub left: f32,
    pub right: f32,
    pub split: f32,
    pub band: [f32; 2],
    pub rows: f32,
    pub row: f32,
    pub count: usize,
}

pub static PLAN: LazyLock<Plan> = LazyLock::new(|| {
    let text = include_str!("../../../assets/book/plan.json");
    serde_json::from_str(text).expect("the plan of the page")
});

#[derive(Debug, Deserialize)]
struct Drawn {
    small: usize,
    large: [usize; 2],
    /// Places well inside of the thing, from its middle and its foot, and the
    /// room there is round each. All of them in shares of its height.
    #[serde(default)]
    spots: Vec<[f32; 3]>,
    /// Places on the edge of a blade, and which edge that is.
    #[serde(default)]
    nicks: Vec<[f32; 3]>,
}

#[derive(Debug, Deserialize)]
struct First {
    large: [usize; 2],
    /// Where its foot is in its picture, and how wide the letter itself is.
    at: [usize; 3],
}

/// How far apart small pictures lie on their sheet, and how high one is in its
/// own cell.
#[derive(Debug, Deserialize)]
struct Sheet {
    #[serde(default)]
    across: usize,
    cell: usize,
    size: f32,
}

#[derive(Debug, Deserialize)]
struct Marks {
    names: Vec<String>,
    cell: [usize; 2],
    size: [f32; 2],
}

#[derive(Debug, Deserialize)]
struct Letters {
    high: f32,
    inks: BTreeMap<String, [f32; 3]>,
}

/// One way to write a letter: where it lies on its sheet, how far it reaches
/// to the left of its place and above the line, and how far it leads on.
#[derive(Clone, Copy, Debug, Deserialize)]
struct Way(usize, usize, usize, usize, f32, f32, f32);

#[derive(Debug, Deserialize)]
struct Index {
    /// The byte for skin on which nothing lies, and how thick ink can be.
    one: f32,
    ink: f32,
    letter: Letters,
    first: BTreeMap<char, First>,
    small: Sheet,
    large: Sheet,
    pictures: BTreeMap<String, Drawn>,
    marks: Marks,
    book: BTreeMap<char, Vec<Way>>,
    text: BTreeMap<char, Vec<Way>>,
}

struct Store {
    index: Index,
    names: Vec<&'static str>,
    /// Other names for some of the pictures.
    signs: BTreeMap<String, String>,
    small: Picture,
    marks: [Picture; 2],
    letters: [Picture; 2],
}

static STORE: LazyLock<Store> = LazyLock::new(|| {
    let index = include_str!("../../../assets/book/book.json");
    let index: Index = serde_json::from_str(index).expect("the index of the book");
    let signs = include_str!("../../../assets/book/signs.json");
    let mut names = vec![""; index.pictures.len()];
    for (name, it) in &index.pictures {
        names[it.small] = crate::legend::kept(name.clone());
    }
    Store {
        index,
        names,
        signs: serde_json::from_str(signs).expect("the signs of the book"),
        small: drawn!("small.png"),
        marks: [drawn!("wear-small.png"), drawn!("wear-large.png")],
        letters: [drawn!("book.png"), drawn!("text.png")],
    }
});

/// Which of the pictures one is.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Sign(u16);

impl Sign {
    /// The picture of this name, or the one that stands for it.
    pub fn of(name: &str) -> Option<Self> {
        let store = &*STORE;
        let find = |name: &str| store.index.pictures.get(name);
        let own = find(name).or_else(|| find(store.signs.get(name)?));
        own.map(|it| Self(it.small as u16))
    }

    /// For what nobody has drawn: a sack, tied up.
    pub fn sack() -> Self {
        Self::of("sack").expect("the sack")
    }

    fn drawn(self) -> &'static Drawn {
        &STORE.index.pictures[STORE.names[usize::from(self.0)]]
    }

    /// The same thing with so much of it eaten or drunk, up to one.
    pub fn eaten(self, much: f32) -> Self {
        let part = match much {
            ..0.17 => return self,
            ..0.5 => 1,
            _ => 2,
        };
        let name = STORE.names[usize::from(self.0)];
        Self::of(&format!("{name}-{part}")).unwrap_or(self)
    }

    /// Places for the marks of wear, on its edges first if it has any.
    pub fn spots(self) -> &'static [[f32; 3]] {
        &self.drawn().spots
    }

    pub fn nicks(self) -> &'static [[f32; 3]] {
        &self.drawn().nicks
    }
}

/// The two ways to write.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Hand {
    /// Round and wide, for whatever has to be read.
    Book,
    /// That of the maps, for headings.
    Text,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Ink {
    Brown,
    Red,
}

impl Ink {
    /// What it takes from the light, in red, green and blue.
    pub fn takes(self) -> [f32; 3] {
        let name = match self {
            Self::Brown => "brown",
            Self::Red => "red",
        };
        STORE.index.letter.inks[name]
    }
}

/// How much ink lies in each cell, and where they belong.
pub struct Letter {
    pub size: Size,
    pub ink: Vec<f32>,
    pub left: i32,
    pub up: i32,
}

/// A picture, or a mark of wear that lets one see the skin below it.
pub struct Cut {
    pub size: Size,
    cells: Vec<[u8; 4]>,
}

impl Cut {
    /// What each cell takes from the light, or gives to it, and how much of
    /// whatever lies below it hides.
    pub fn cells(&self) -> impl Iterator<Item = ([i32; 2], [f32; 4])> {
        let one = 1. / STORE.index.one;
        self.cells.iter().enumerate().map(move |(i, cell)| {
            let [r, g, b, hides] = cell.map(f32::from);
            let at = [i % self.size[0], i / self.size[0]].map(|n| n as i32);
            (at, [r * one, g * one, b * one, hides / 255.])
        })
    }

    /// Whether there is paint in this cell.
    pub fn is_painted(&self, [x, y]: [i32; 2]) -> bool {
        let [w, h] = self.size.map(|n| n as i32);
        let there = (0..w).contains(&x) && (0..h).contains(&y);
        there && f32::from(self.cells[(y * w + x) as usize][0]) < 0.9 * STORE.index.one
    }
}

/// What stands on a page is found by this.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Key {
    Letter(Hand, char, u8, u32),
    Picture(Sign, u32),
    First(char, u32),
    Mark(u8, u32),
}

/// Everything in the size of the screen. It is made anew for another one.
#[derive(Default)]
pub struct Ready {
    pub size: Size,
    pub leaf: Vec<[u8; 4]>,
    letters: HashMap<Key, Arc<Letter>>,
    cuts: HashMap<Key, Arc<Cut>>,
    /// The large pictures that he has looked at last. All of them would take a
    /// hundred megabytes.
    large: VecDeque<(Key, Arc<Cut>)>,
}

/// So many of them.
const LAST: usize = 24;

/// On what somebody writes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Skin {
    /// The leaf of the book, with its lines.
    Book,
    /// One leaf with a frame, for the menus.
    Leaf,
    /// A wide sheet with a frame.
    Sheet,
}

static READY: [Mutex<Option<Ready>>; 3] = [const { Mutex::new(None) }; 3];

/// The skin in this size and whatever has been on it.
pub fn ready(skin: Skin, size: Size) -> MutexGuard<'static, Option<Ready>> {
    let kept = READY[skin as usize].lock();
    let mut kept = kept.unwrap_or_else(PoisonError::into_inner);
    if kept.as_ref().is_none_or(|it| it.size != size) {
        let leaf = match skin {
            Skin::Book => drawn!("leaf.png"),
            Skin::Leaf => drawn!("menu.png"),
            Skin::Sheet => drawn!("sheet.png"),
        };
        let cells = scaled(leaf.size, size, |x, y| leaf.at(x, y));
        *kept = Some(Ready {
            size,
            leaf: cells.into_iter().map(packed).collect(),
            ..Ready::default()
        });
    }
    kept
}

fn one(sign: char) -> char {
    match sign {
        '\u{2019}' | '\u{2018}' => '\'',
        '\u{201c}' | '\u{201d}' => '"',
        '\u{2014}' | '\u{2212}' => '\u{2013}',
        _ => sign,
    }
}

fn ways(hand: Hand, sign: char) -> Option<&'static [Way]> {
    let index = &STORE.index;
    let own = match hand {
        Hand::Book => index.book.get(&one(sign)),
        // Whatever the old hand does not know comes from the other one.
        Hand::Text => index.text.get(&sign),
    };
    own.map(Vec::as_slice)
}

/// How far a sign leads on, for letters of this height. Several ways to write
/// it take turns.
pub fn advance(hand: Hand, sign: char, turn: usize, high: f32) -> f32 {
    let share = high / STORE.index.letter.high;
    let hand = if ways(hand, sign).is_some() {
        hand
    } else {
        Hand::Book
    };
    match ways(hand, sign) {
        Some(all) => all[turn % all.len()].6 * share,
        None if sign == ' ' => 0.40 * high,
        None => strange(sign, high).map_or(0.40 * high, |(wide, _)| wide),
    }
}

/// A sign that no scribe here has drawn, such as one in the path of a file,
/// comes from a printed letter: how far it leads on, and the sign itself.
pub fn strange(sign: char, high: f32) -> Option<(f32, Letter)> {
    /// The height of its small letters, against its size.
    const SMALL: f32 = 0.48;
    let (it, ink) = crate::legend::face()?.rasterize(sign, high / SMALL);
    let letter = Letter {
        size: [it.width, it.height],
        ink: ink.into_iter().map(|v| f32::from(v) / 255.).collect(),
        left: it.xmin,
        up: it.ymin + it.height as i32,
    };
    Some((it.advance_width, letter))
}

#[cfg(test)]
pub fn is_known(sign: char) -> bool {
    sign == ' ' || ways(Hand::Book, sign).is_some()
}

/// One letter of a hand, so high, for whatever is not a page of the book.
pub fn written(hand: Hand, sign: char, turn: usize, high: f32) -> Option<Letter> {
    let all = ways(hand, sign)?;
    let share = high / STORE.index.letter.high;
    let Way(x, y, w, h, left, up, _) = all[turn % all.len()];
    let size = [w, h].map(|n| ((n as f32 * share).ceil() as usize).max(1));
    let sheet = &STORE.letters[hand as usize];
    // The cells begin on a whole pixel, and so does the letter.
    let cells = scaled([w, h], size, |i, j| {
        glam::Vec4::splat(sheet.at(x + i, y + j).x)
    });
    let thick = STORE.index.ink;
    Some(Letter {
        size,
        ink: cells.into_iter().map(|v| v.x * thick).collect(),
        left: (left * share).round() as i32,
        up: (up * share).round() as i32,
    })
}

impl Ready {
    pub fn letter(
        &mut self,
        hand: Hand,
        sign: char,
        turn: usize,
        high: f32,
    ) -> Option<Arc<Letter>> {
        let hand = if ways(hand, sign).is_some() {
            hand
        } else {
            Hand::Book
        };
        let turn = turn % ways(hand, sign)?.len();
        let key = Key::Letter(hand, one(sign), turn as u8, (high * 16.) as u32);
        let make = || Arc::new(written(hand, sign, turn, high).expect("a letter"));
        Some(self.letters.entry(key).or_insert_with(make).clone())
    }

    /// A picture so high that a thing in it is `high` pixels.
    pub fn picture(&mut self, sign: Sign, high: f32) -> Arc<Cut> {
        let key = Key::Picture(sign, (high * 4.) as u32);
        let index = &STORE.index;
        let small = high <= 1.15 * index.small.size;
        let mut looked = self.large.iter().filter(|_| !small);
        if let Some((_, own)) = looked.find(|(own, _)| *own == key) {
            return own.clone();
        }
        let make = || {
            let sheet = if small { &index.small } else { &index.large };
            let side = ((sheet.cell as f32 * high / sheet.size).round() as usize).max(1);
            let cell = [sheet.cell; 2];
            if small {
                let at = usize::from(sign.0);
                let [x, y] = [at % sheet.across, at / sheet.across].map(|n| n * sheet.cell);
                cut(
                    scaled(cell, [side; 2], |i, j| drawn(&STORE.small, x + i, y + j)),
                    side,
                )
            } else {
                let picture = large(sign.drawn().large);
                cut(scaled(cell, [side; 2], |i, j| drawn(&picture, i, j)), side)
            }
        };
        if small {
            return self.cuts.entry(key).or_insert_with(make).clone();
        }
        let made = make();
        self.large.truncate(LAST - 1);
        self.large.push_front((key, made.clone()));
        made
    }

    /// A large first letter, where its foot is in it, and how wide it is.
    pub fn first(&mut self, sign: char, high: f32) -> Option<(Arc<Cut>, [i32; 3])> {
        /// The height for which the first letters are drawn (tools/book/bind.py).
        const HIGH: f32 = 132.;
        let it = STORE.index.first.get(&sign)?;
        let share = high / HIGH;
        let key = Key::First(sign, (high * 4.) as u32);
        let make = || {
            let picture = large(it.large);
            let size = picture
                .size
                .map(|n| ((n as f32 * share).round() as usize).max(1));
            cut(
                scaled(picture.size, size, |i, j| drawn(&picture, i, j)),
                size[0],
            )
        };
        let made = self.cuts.entry(key).or_insert_with(make).clone();
        Some((made, it.at.map(|n| (n as f32 * share).round() as i32)))
    }

    /// One of the marks of wear for a picture of this height.
    pub fn mark(&mut self, name: &str, high: f32) -> Option<Arc<Cut>> {
        let index = &STORE.index;
        let at = index.marks.names.iter().position(|it| it == name)?;
        let k = usize::from(high > 1.15 * index.small.size);
        let drawn = [index.small.size, index.large.size][k];
        let cell = index.marks.cell[k];
        let side = ((cell as f32 * high / drawn).round() as usize).max(3);
        let key = Key::Mark(at as u8, (high * 4.) as u32);
        let make = || {
            let sheet = &STORE.marks[k];
            let own = |i: usize, j: usize| {
                let at = 4 * (j * sheet.size[0] + at * cell + i);
                let v = |n: usize| f32::from(sheet.cells[at + n]) / 255.;
                glam::Vec4::new(v(0), v(1), v(2), v(3))
            };
            cut(scaled([cell; 2], [side; 2], own), side)
        };
        Some(self.cuts.entry(key).or_insert_with(make).clone())
    }

    /// How high a mark is against the thing on which it lies.
    pub fn share_of_mark(high: f32) -> f32 {
        let index = &STORE.index;
        let k = usize::from(high > 1.15 * index.small.size);
        index.marks.size[k] / [index.small.size, index.large.size][k]
    }
}

fn large([from, long]: [usize; 2]) -> Picture {
    Picture::read(&LARGE[from..from + long]).expect("a large picture")
}

/// A cell of a picture that hides nothing.
fn drawn(of: &Picture, x: usize, y: usize) -> glam::Vec4 {
    of.at(x, y).with_w(0.)
}

fn cut(cells: Vec<glam::Vec4>, wide: usize) -> Arc<Cut> {
    Arc::new(Cut {
        size: [wide, cells.len() / wide],
        cells: cells.into_iter().map(packed).collect(),
    })
}

/// The pictures one after the other.
pub fn sign(i: usize) -> Option<Sign> {
    (i < STORE.names.len()).then_some(Sign(i as u16))
}
