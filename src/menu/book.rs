//! A few skins, folded and sewn, in which somebody has drawn all that is his:
//! one leaf for each page of the living game, in the hand of the maps. He
//! cannot read, so everything has its picture. `tools/book` draws them, and
//! docs/history/books-and-tallies.md says what they follow.
use super::{Action, PackView, Stock, scale::Size};
use anyhow::Result;
use glam::UVec4;

mod aside;
mod canvas;
mod hours;
mod money;
mod page;
mod store;
#[cfg(test)]
mod tests;
mod today;
pub(super) use canvas::Canvas as Brush;
pub use canvas::{Picture, Wears};
#[cfg(test)]
pub use page::LEVELS;
#[cfg(test)]
pub(super) use store::is_known;
pub use store::{Hand, Letter, PLAN, Sign, advance, written};
pub(super) use store::{Ink, Skin, ready};
pub use today::{Day, Entry, Heading, Matter, Today};

/// From the left edge of the picture to the leaf.
const BESIDE: f32 = 26.;
/// The leaf does not reach farther across the picture than this.
const ACROSS: f32 = 0.603;

/// Where the leaf lies in a picture, and how many pixels one step of its plan
/// has.
pub fn place([w, h]: [u32; 2]) -> ([u32; 2], [u32; 2], f32) {
    let [wide, high] = PLAN.size;
    let unit = (h as f32 / 1440.).min(ACROSS * w as f32 / (wide + BESIDE));
    let size = [wide, high].map(|v| (v * unit).round().max(1.) as u32);
    let origin = [(BESIDE * unit) as u32, h.saturating_sub(size[1]) / 2];
    (origin, size, unit)
}

fn cells(size: [u32; 2]) -> Size {
    size.map(|n| n as usize)
}

/// Unpacks everything for a picture of this size, so that the page opens at
/// once. It takes its time and belongs on a thread of its own.
pub fn warm(output: [u32; 2]) {
    let (_, size, _) = place(output);
    let mut kept = store::ready(Skin::Book, cells(size));
    if let Some(ready) = kept.as_mut() {
        page::warm(ready);
    }
}

pub fn raster(
    view: PackView,
    stock: Option<Stock>,
    hover: Option<Action>,
    output: [u32; 2],
) -> Result<(Vec<[u8; 4]>, UVec4)> {
    let ([x, y], size, _) = place(output);
    let mut kept = store::ready(Skin::Book, cells(size));
    let ready = kept.as_mut().expect("the leaf");
    let mut canvas = canvas::Canvas::new(ready);
    page::draw(&mut canvas, view, stock, hover);
    let what = crate::legend::PAGE | crate::legend::BOOK;
    let rect = UVec4::new(size[0], size[1], x | (y << 16), what);
    Ok((canvas.pixels, rect))
}

/// How wide a line about a thing is, where 482 is as much as there is room for
/// on two lines of the page, in the smaller letters that it takes if there is
/// much to say. Whoever writes such lines checks them with it.
#[cfg(test)]
pub fn width(text: &str, size: f32) -> Option<f32> {
    let unknown: String = text.chars().filter(|it| !store::is_known(*it)).collect();
    assert!(
        unknown.is_empty(),
        "nobody has drawn {unknown:?} of {text:?}"
    );
    let long = canvas::Canvas::length(store::Hand::Book, text, aside::SMALL);
    Some(long * size / 17. * 482. / (1.9 * aside::LONG))
}
