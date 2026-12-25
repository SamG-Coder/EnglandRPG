//! What a man wears against a blade, and what of a blow still reaches him.
//!
//! A field beside the anatomy says which pieces lie in or over each cell. An
//! edge pushes them before it until the blow has spent enough on them to come
//! through. Hardly any arm can do that to mail, and none to a helmet. The
//! figures and where they come from stand in docs/history/armour.md.
use crate::sound::Blow;
use anyhow::{Context, Result};
use serde_json::Value;
use std::path::Path;

/// The pieces between a place and the outside, one bit for each.
pub(super) type Cover = u8;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Make {
    Padding,
    Mail,
    Plate,
}

/// Slot, make and what to say when it stops a blow, in the order of the bits
/// in the field. tools/combat/anatomy.py has the same order.
const PIECES: [(&str, Make, &str); 7] = [
    ("aketon", Make::Padding, "Stopped by the padding"),
    ("mail", Make::Mail, "Stopped by the mail"),
    ("plates", Make::Plate, "Stopped by the plates"),
    ("aventail", Make::Mail, "Stopped by the mail"),
    ("helmet", Make::Plate, "Stopped by the helmet"),
    ("gauntlet-right", Make::Plate, "Stopped by the gauntlet"),
    ("gauntlet-left", Make::Plate, "Stopped by the gauntlet"),
];

/// Joules of one blow that go through a piece, with the edge and with the
/// point. Two pieces take both.
const PADDING: [f32; 2] = [80., 50.];
const MAIL: [f32; 2] = [130., 170.];

/// How hard the wearer pushes back on a metre of blade, against bare flesh.
/// Quilting is soft until it lies flat. It takes about 4 J of a blow on an
/// arm. Links spread the same pressure over twice the width. A plate hardly
/// yields.
const QUILT: f32 = 0.1;
const SPREAD: f32 = 2.;
const STEEL: f32 = 40.;
/// Metres of the wearer beside the blade that a piece takes with it. Under a
/// point this is all there is.
pub(super) const DENT: f32 = 0.06;
/// A struck plate moves with what is behind it, and the rest of the blow
/// stays in the iron. Some 0.6 kg of a sword meet 6 kg of head and helmet.
const PASSED: f32 = 0.1;

fn pieces(cover: Cover) -> impl Iterator<Item = &'static (&'static str, Make, &'static str)> {
    PIECES
        .iter()
        .enumerate()
        .filter(move |(i, _)| cover & 1 << i != 0)
        .map(|(_, piece)| piece)
}

fn has(cover: Cover, make: Make) -> bool {
    pieces(cover).any(|piece| piece.1 == make)
}

/// Whether a blow comes through every piece here once it has spent this much
/// on them.
pub(super) fn opens(cover: Cover, joules: f32, point: bool) -> bool {
    let need = |make| match make {
        Make::Padding => PADDING[usize::from(point)],
        Make::Mail => MAIL[usize::from(point)],
        Make::Plate => f32::INFINITY,
    };
    joules >= pieces(cover).map(|piece| need(piece.1)).sum()
}

/// How hard a covered place pushes back, against bare flesh. `deep` is inside
/// the wearer, where the quilting has been pressed flat.
pub(super) fn push(cover: Cover, deep: bool) -> f32 {
    if has(cover, Make::Plate) {
        STEEL
    } else if !deep && has(cover, Make::Padding) {
        QUILT
    } else if has(cover, Make::Mail) {
        SPREAD
    } else {
        1.
    }
}

/// Share of the work done on a covered place that he feels.
pub(super) fn felt(cover: Cover, deep: bool) -> f32 {
    if has(cover, Make::Plate) {
        PASSED
    } else if !deep && has(cover, Make::Padding) {
        0.
    } else {
        1.
    }
}

/// What to tell the player about a blow that these have stopped. The outer
/// pieces stand last.
pub(super) fn cue(cover: Cover) -> Option<&'static str> {
    pieces(cover).last().map(|piece| piece.2)
}

/// What such a blow sounds like. Quilting takes it as softly as he does.
pub(super) fn sounds(cover: Cover) -> Blow {
    if has(cover, Make::Plate) {
        Blow::Plate
    } else if has(cover, Make::Mail) {
        Blow::Mail
    } else {
        Blow::Fist
    }
}

/// What somebody owns of all this.
#[derive(Clone, Default)]
pub(super) struct Suit {
    /// The piece that each of his items is, in the order of his manifest.
    /// Clothes are none.
    pub items: Vec<Cover>,
    /// What he has on, one bit for each of his items.
    pub dress: u32,
    /// The pieces among that.
    pub worn: Cover,
}

impl Suit {
    pub fn read(manifest: &Path) -> Result<Self> {
        let text: Value = serde_json::from_slice(&std::fs::read(manifest)?)?;
        Ok(Self::of(
            text["items"].as_array().context("resident items")?,
        ))
    }

    pub fn of(items: &[Value]) -> Self {
        let mut suit = Self::default();
        let mut dress = 0;
        for (k, item) in items.iter().enumerate() {
            let bit = PIECES.iter().position(|piece| item["slot"] == piece.0);
            suit.items.push(bit.map_or(0, |i| 1 << i));
            dress |= u32::from(item["worn"] != false) << k;
        }
        suit.put_on(dress);
        suit
    }

    /// Whether any of it is his.
    pub fn any(&self) -> bool {
        self.items.iter().any(|&piece| piece != 0)
    }

    /// He wears these items from now on, one bit for each.
    pub fn put_on(&mut self, dress: u32) {
        self.dress = dress;
        let on = self.items.iter().enumerate();
        self.worn = on
            .filter(|(i, _)| dress >> i & 1 != 0)
            .fold(0, |all, (_, piece)| all | piece);
    }
}
