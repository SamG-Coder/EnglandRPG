//! Those of a scene whose near form lies in a file (src/crowd.rs). The scene
//! has their parts, but neither corners nor faces of them. All that belongs to
//! them gets numbers behind everything that is there for good: first their
//! hair, then their faces.
use super::{Scene, hair::SIDES};
use crate::crowd::{Book, GRAIN, Map};
use anyhow::{Context, Result};
use std::sync::Arc;

pub struct Crowd {
    pub(crate) book: Arc<Book>,
    pub(crate) guests: Vec<Guest>,
}

/// Somebody whose near form comes and goes.
pub(crate) struct Guest {
    pub actor: usize,
    /// His number in the file.
    pub form: usize,
    /// His parts, in the order of the form.
    pub parts: Vec<usize>,
    /// Where each map of the form lies, if the scene has it for good.
    pub maps: Vec<Option<usize>>,
    pub first: First,
}

/// The numbers of the first things that belong to a form.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(crate) struct First {
    /// Counted from the first corner of all people.
    pub corner: u32,
    pub face: u32,
    /// Counted from the first piece of hair.
    pub piece: u32,
}

impl Crowd {
    pub(super) fn new(book: Arc<Book>) -> Self {
        Self {
            book,
            guests: vec![],
        }
    }

    /// The large maps of these people, each of them once.
    pub(crate) fn sheets(&self) -> Vec<usize> {
        let forms = self.guests.iter().map(|guest| self.book.form(guest.form));
        let lent = forms
            .flat_map(|form| &form.maps)
            .filter_map(|map| match map {
                Map::Lent { sheet, .. } => Some(*sheet),
                Map::Stays(_) => None,
            });
        let mut sheets: Vec<_> = lent.collect();
        sheets.sort_unstable();
        sheets.dedup();
        sheets
    }

    /// One more than the last of their corners.
    pub(crate) fn corners(&self) -> Option<u32> {
        let ends = self.guests.iter().map(|guest| {
            let sizes = self.book.form(guest.form).sizes;
            (guest.first.corner + sizes.corners).next_multiple_of(GRAIN)
        });
        ends.max()
    }

    /// The same for the pieces of their hair.
    pub(crate) fn pieces(&self) -> Option<u32> {
        let ends = self.guests.iter().map(|guest| {
            let sizes = self.book.form(guest.form).sizes;
            (guest.first.piece + sizes.pieces).next_multiple_of(GRAIN)
        });
        ends.max()
    }
}

/// Faces come to the card in groups of so many.
pub(crate) const GROUP: u32 = 64;

/// Give all of them their numbers. The hair of everybody has been gathered.
pub(super) fn number(scene: &mut Scene) -> Result<()> {
    let Some(mut crowd) = scene.crowd.take().filter(|it| !it.guests.is_empty()) else {
        scene.crowd = None;
        return Ok(());
    };
    let people = scene.people().context("a crowd of nobody")?;
    let tail = scene.hair.as_mut().context("a crowd without hair")?;
    let sides = SIDES as u32;
    let faces = u32::try_from(scene.indices.len() / 3)?;
    let mut corner = (tail.vertex - people.vertex).next_multiple_of(GRAIN);
    let mut piece = ((faces - tail.triangle) / sides).next_multiple_of(GRAIN);
    for guest in &mut crowd.guests {
        let sizes = crowd.book.form(guest.form).sizes;
        (guest.first.corner, guest.first.piece) = (corner, piece);
        corner = (corner + sizes.corners).next_multiple_of(GRAIN);
        piece = (piece + sizes.pieces).next_multiple_of(GRAIN);
    }
    tail.end = tail.triangle + sides * piece;
    let mut face = tail.end.next_multiple_of(GROUP);
    for guest in &mut crowd.guests {
        let form = crowd.book.form(guest.form);
        guest.first.face = face;
        for (&part, shape) in guest.parts.iter().zip(&form.parts) {
            let part = &mut scene.parts[part];
            [part.first, part.count] = if shape.hair {
                let first = tail.triangle + sides * (guest.first.piece + shape.faces[0]);
                [first, sides * shape.faces[1]]
            } else {
                [face + shape.faces[0], shape.faces[1]]
            };
        }
        face = (face + form.sizes.faces).next_multiple_of(GROUP);
    }
    scene.crowd = Some(crowd);
    Ok(())
}
