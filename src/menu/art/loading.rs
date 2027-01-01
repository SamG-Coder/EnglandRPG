//! What he sees while the game loads: one sheet after the other, each of them
//! for some seconds and every start with another one first. Some are the maps of
//! the game, some show things of the time with what is known of them, and one
//! has the keys. assets/book/loading.json has them all, and
//! docs/history/loading.md says from where each line comes.
use super::{
    super::{chart, keys},
    Align, Canvas, Mark, Skin, Soft, Word, leaf, title,
};
use crate::legend::compass;
use anyhow::Result;
use serde::Deserialize;
use std::sync::{LazyLock, Mutex};

#[derive(Debug, Deserialize)]
#[serde(rename_all = "lowercase", deny_unknown_fields)]
enum Sheet {
    /// One of the maps, by its number.
    Map(usize),
    Things(Things),
    /// The keys of the game under this name.
    Keys(String),
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Things {
    title: String,
    /// The picture beside the title.
    sign: String,
    things: Vec<Thing>,
    /// One line for all of them.
    below: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Thing {
    sign: String,
    name: String,
    text: String,
    /// How large it is against the others.
    #[serde(default = "one")]
    size: f32,
}

fn one() -> f32 {
    1.
}

static SHEETS: LazyLock<Vec<Sheet>> = LazyLock::new(|| {
    let text = include_str!("../../../assets/book/loading.json");
    serde_json::from_str(text).expect("the sheets for loading")
});

/// The layout of a sheet has so many steps.
const WIDE: [f32; 2] = [1600., 900.];
/// So much of the window the sheet fills, and the line below it, in a window
/// that is 1440 pixels high.
const FILLS: [f32; 2] = [0.93, 0.89];
const FOOT: f32 = 58.;

/// The picture of the game, far back in the dark.
pub(super) fn dim(ground: &mut [[u8; 4]]) {
    for p in ground {
        for v in &mut p[..3] {
            *v = (u16::from(*v) * 52 / 255) as u8;
        }
    }
}

/// The window with one of the sheets, and below it how far the game has come.
/// Red first.
pub(super) fn paint(share: f32, turn: usize, size: [u32; 2]) -> Result<Vec<[u8; 4]>> {
    type Kept = Option<((usize, [u32; 2]), Vec<[u8; 4]>, [u32; 4])>;
    static KEPT: Mutex<Kept> = Mutex::new(None);
    let turn = turn % SHEETS.len();
    let mut kept = KEPT.lock().unwrap_or_else(|e| e.into_inner());
    if kept.as_ref().is_none_or(|it| it.0 != (turn, size)) {
        let mut ground = title::background(size)?;
        dim(&mut ground);
        let (sheet, own) = draw(&SHEETS[turn], room(size))?;
        let foot = (FOOT * size[1] as f32 / 1440.) as u32;
        let corner = [
            (size[0].saturating_sub(own[0])) / 2,
            (size[1].saturating_sub(own[1] + foot)) / 2,
        ];
        title::lay(&mut ground, size, &sheet, own[0], corner);
        let at = [corner[0], corner[1] + own[1], own[0], foot];
        *kept = Some(((turn, size), ground, at));
    }
    let (_, ground, at) = kept.as_ref().expect("the sheet");
    let mut pixels = ground.clone();
    foot(&mut pixels, size, *at, share);
    Ok(pixels)
}

fn room([w, h]: [u32; 2]) -> [f32; 2] {
    let foot = FOOT * h as f32 / 1440.;
    [w as f32 * FILLS[0], h as f32 * FILLS[1] - foot]
}

fn draw(sheet: &Sheet, room: [f32; 2]) -> Result<(Vec<[u8; 4]>, [u32; 2])> {
    if let Sheet::Map(number) = sheet {
        return chart::bare(*number, room);
    }
    let unit = (room[0] / WIDE[0]).min(room[1] / WIDE[1]);
    let size = WIDE.map(|n| (n * unit).round().max(1.) as u32);
    let write = |it: &mut Canvas| match sheet {
        Sheet::Map(_) => {}
        Sheet::Things(all) => things(it, all),
        Sheet::Keys(title) => all_keys(it, title),
    };
    Ok((leaf(Skin::Sheet, size, (unit, [0.; 2]), write), size))
}

fn head(it: &mut Canvas, sign: &str, title: &str) {
    it.picture(sign, [138., 128.], 92.);
    it.heading(title, [206, 152], 46., 1280.);
    it.rule([96, 1504], 196);
}

/// Some things side by side, each with its name and what is known of it.
fn things(it: &mut Canvas, all: &Things) {
    head(it, &all.sign, &all.title);
    let wide = 1400. / all.things.len() as f32;
    for (i, thing) in all.things.iter().enumerate() {
        let x = 100. + (i as f32 + 0.5) * wide;
        let high = 250_f32.min(0.86 * wide) * thing.size;
        it.picture(&thing.sign, [x, 372.], high);
        let x = x as i32;
        it.text(&thing.name, [x, 548], 42., Mark, Align::Center);
        for (k, row) in it.lines(&thing.text, 32., wide - 34.).iter().enumerate() {
            let y = 596 + 38 * k as i32;
            it.text(row, [x, y], 32., Word, Align::Center);
        }
    }
    it.rule([96, 1504], 780);
    it.text(&all.below, [800, 816], 31., Soft, Align::Center);
}

fn all_keys(it: &mut Canvas, title: &str) {
    head(it, "hand", title);
    // Two columns, the last group on the right.
    let [mut x, mut y] = [110, 236];
    for (i, group) in keys::GROUPS.iter().enumerate() {
        if i == 2 {
            (x, y) = (840, 236);
        }
        it.text(group.name, [x, y], 36., Mark, Align::Left);
        for [key, does] in group.keys {
            y += 44;
            if !it.prompt(key, [x, y], 27.) {
                it.text(key, [x, y], 29., Mark, Align::Left);
            }
            it.text(does, [x + 180, y], 30., Word, Align::Left);
        }
        y += 62;
    }
}

/// One word and a line of the pen that grows, in pale ink on the dark.
fn foot(pixels: &mut [[u8; 4]], [w, h]: [u32; 2], [x, y, wide, high]: [u32; 4], share: f32) {
    let unit = h as f32 / 1440.;
    let (word, feet) = compass::words("Loading", 24. * unit, compass::SKIN);
    let mut put = |x: i32, y: i32, over: glam::Vec4| {
        if over.w > 0. && (0..w as i32).contains(&x) && (0..h as i32).contains(&y) {
            let p = &mut pixels[(y as u32 * w + x as u32) as usize];
            for (v, c) in p.iter_mut().zip(over.to_array()).take(3) {
                *v = (f32::from(*v) * (1. - over.w) + 255. * c).min(255.) as u8;
            }
        }
    };
    let middle = y as f32 + 0.62 * high as f32;
    let line = (middle + 11. * unit) as i32;
    for (i, cell) in word.cells.iter().enumerate() {
        let [u, v] = [i % word.w, i / word.w].map(|n| n as i32);
        put(x as i32 + u, line - feet + v, *cell);
    }
    let from = x as f32 + word.w as f32 + 26. * unit;
    let to = (x + wide) as f32;
    let now = from + (to - from) * share.clamp(0., 1.);
    let [pale, red] = [[0.62, 0.59, 0.53], [0.80, 0.20, 0.13]];
    for (to, half, [r, g, b]) in [(to, 0.9, pale), (now, 2.6, red)] {
        let half = (half * unit).max(0.6);
        for v in (middle - half - 3.) as i32..=(middle + half + 3.) as i32 {
            for u in from as i32..to as i32 {
                // The hand that draws it is not quite still.
                let sway = 1.1 * unit * (0.021 * u as f32 / unit).sin();
                let off = (v as f32 + 0.5 - middle - sway).abs();
                let ink = (half - off + 0.5).clamp(0., 1.);
                put(u, v, glam::Vec4::new(r, g, b, 1.) * ink);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::menu::book::{Hand, Sign, advance};

    /// Everything on the sheets is drawn, and no text runs into another one.
    #[test]
    fn the_sheets_have_pictures_and_room() {
        let maps = SHEETS.iter().filter(|it| matches!(it, Sheet::Map(_)));
        assert!(maps.count() >= 3 && SHEETS.len() >= 10);
        let long = |text: &str, size: f32| -> f32 {
            let high = super::super::SMALL * size;
            (text.chars().map(|it| advance(Hand::Book, it, 0, high))).sum()
        };
        for sheet in SHEETS.iter() {
            let Sheet::Things(all) = sheet else { continue };
            assert!(Sign::of(&all.sign).is_some(), "{}", all.sign);
            assert!(long(&all.below, 31.) < 1390., "{}", all.below);
            let wide = 1400. / all.things.len() as f32;
            for thing in &all.things {
                assert!(Sign::of(&thing.sign).is_some(), "{}", thing.sign);
                assert!(long(&thing.name, 42.) < wide - 10., "{}", thing.name);
                let rows = crate::menu::book::Brush::lines(
                    Hand::Book,
                    &thing.text,
                    super::super::SMALL * 32.,
                    wide - 34.,
                );
                assert!(rows.len() <= 5, "{}: {} lines", thing.name, rows.len());
                for row in rows {
                    assert!(long(row, 32.) < wide - 10., "{row}");
                }
            }
        }
    }
}
