//! Brings near forms from the file to the card, on a thread of its own.
use super::Sheets;
use crate::{
    accel::{Buffer, Gpu, bodies::Bodies, clerk::Clerk, corners::Faces, hair::Hair},
    crowd::{Book, Form, Kind, LOOK, Map, Sizes},
    gpu::pages::{Ferry, Freight, Pages, Stretch},
    scene::{crowd as cast, map_address},
};
use anyhow::{Context, Result};
use std::sync::{Arc, Weak};

/// Where everything of somebody goes.
pub(in crate::accel) struct Lands<'a> {
    pub bodies: &'a Bodies,
    pub hair: &'a Hair,
    pub faces: &'a Faces,
    pub maps: &'a Arc<Buffer>,
    pub sheets: &'a Sheets,
}

struct Landing {
    /// Where it lies in the form.
    from: usize,
    to: Stretch,
}

/// All about the near form of one guest.
pub(super) struct Plan {
    form: usize,
    lands: Vec<Landing>,
    /// The numbers from which his faces and the pieces of his hair count.
    corner: u32,
    ring: u32,
    /// Where each of his maps lies.
    maps: Vec<f32>,
    /// Those of them that come and go, by their place in `Sheets`.
    pub sheets: Vec<usize>,
}

impl Lands<'_> {
    /// Where the things of this kind go, by the number of the first of them.
    fn of(&self, kind: Kind, guest: &cast::Guest, ring: u32) -> Result<Vec<(&Arc<Buffer>, u64)>> {
        let first = guest.first;
        let at = |number: u32| u64::from(number) * kind.bytes() as u64;
        let [now, before] = &self.bodies.places.both;
        let [middles, past] = &self.hair.middles.both;
        Ok(match kind {
            Kind::Looks => vec![(&self.bodies.looks, at(first.corner))],
            Kind::Bounds => vec![(&self.bodies.bindings, at(first.corner))],
            Kind::Places => vec![(now, at(first.corner)), (before, at(first.corner))],
            Kind::Faces => vec![(&self.faces.buffer, self.faces.place(first.face)?)],
            Kind::Rests => vec![(&self.hair.rest, at(ring))],
            Kind::Bindings => vec![(&self.hair.binding, at(ring))],
            Kind::Shades => vec![(&self.hair.looks, at(ring))],
            Kind::Middles => vec![(middles, at(ring)), (past, at(ring))],
            Kind::Pieces => vec![(&self.hair.pieces, at(first.piece))],
        })
    }

    /// `ring` is the first one of his hair, and `used` are the numbers of the
    /// maps that come and go.
    pub(super) fn plan(
        &self,
        form: &Form,
        guest: &cast::Guest,
        ring: u32,
        used: &[usize],
    ) -> Result<Plan> {
        let (mut lands, mut from) = (vec![], 0);
        for (kind, bytes) in form.sizes.runs().into_iter().filter(|run| run.1 > 0) {
            for (of, at) in self.of(kind, guest, ring)? {
                let to = Stretch {
                    of: of.clone(),
                    from: at,
                    bytes: bytes as u64,
                };
                lands.push(Landing { from, to });
            }
            from += bytes;
        }
        let mut sheets = vec![];
        let maps = form.maps.iter().zip(&guest.maps).map(|(map, stays)| {
            map_address(match map {
                Map::Lent { sheet, .. } => {
                    let k = used.iter().position(|k| k == sheet);
                    let k = k.context("a map got lost")?;
                    sheets.push(k);
                    self.sheets.first[k]
                }
                Map::Stays(_) => stays.context("a map got lost")?,
            })
        });
        let maps = maps.collect::<Result<_>>()?;
        sheets.sort_unstable();
        sheets.dedup();
        Ok(Plan {
            form: guest.form,
            lands,
            corner: guest.first.corner,
            ring,
            maps,
            sheets,
        })
    }
}

impl Plan {
    pub fn bytes(&self) -> u64 {
        self.lands.iter().map(|it| it.to.pages()).sum()
    }

    /// A form counts from its own first corner and names its maps by number.
    /// Here it learns where it lies.
    fn settle(&self, sizes: Sizes, form: &mut [u8]) {
        let mut rest = form;
        for (kind, bytes) in sizes.runs() {
            let (own, next) = rest.split_at_mut(bytes);
            rest = next;
            let add = match kind {
                Kind::Looks => {
                    own.chunks_exact_mut(LOOK).for_each(|it| self.colours(it));
                    continue;
                }
                Kind::Faces => self.corner,
                Kind::Pieces => self.ring,
                _ => continue,
            };
            for word in own.as_chunks_mut::<4>().0 {
                *word = (u32::from_le_bytes(*word) + add).to_le_bytes();
            }
        }
    }

    /// The look of a corner names the map, unless it has none.
    fn colours(&self, look: &mut [u8]) {
        let map = &mut look[super::ready::MAP];
        let number = super::ready::FIRST_MAP - bytemuck::pod_read_unaligned::<f32>(map);
        if number >= 0. {
            map.copy_from_slice(&self.maps[number as usize].to_le_bytes());
        }
    }
}

/// The memory under somebody's near form. Maps can belong to several.
pub(super) struct Loan {
    _own: Pages,
    _maps: Vec<Arc<Pages>>,
}

pub(super) enum Errand {
    Bring(usize),
    Clear(Loan),
}

/// A map in the file, and where it goes.
pub(super) struct Sheet {
    pub number: usize,
    pub to: Stretch,
}

struct Porter {
    book: Arc<Book>,
    plans: Vec<Plan>,
    sheets: Vec<Sheet>,
    there: Vec<Weak<Pages>>,
    ferry: Ferry,
    form: Vec<u8>,
    words: Vec<u32>,
}

impl Porter {
    fn sheet(&mut self, k: usize) -> Result<Arc<Pages>> {
        if let Some(pages) = self.there[k].upgrade() {
            return Ok(pages);
        }
        let Sheet { number, to } = &self.sheets[k];
        self.book.read_sheet(*number, &mut self.words)?;
        let pages = Arc::new(Pages::lay(vec![to.clone()])?);
        self.ferry.bring(&[Freight {
            bytes: bytemuck::cast_slice(&self.words),
            to: &to.of,
            at: to.from,
        }])?;
        self.there[k] = Arc::downgrade(&pages);
        Ok(pages)
    }

    fn bring(&mut self, guest: usize) -> Result<Loan> {
        let sheets = self.plans[guest].sheets.clone();
        let maps = sheets.into_iter().map(|k| self.sheet(k));
        let maps = maps.collect::<Result<_>>()?;
        let plan = &self.plans[guest];
        self.book.read_form(plan.form, &mut self.form)?;
        plan.settle(self.book.form(plan.form).sizes, &mut self.form);
        let own = Pages::lay(plan.lands.iter().map(|it| it.to.clone()).collect())?;
        let freight = plan.lands.iter().map(|it| Freight {
            bytes: &self.form[it.from..][..it.to.bytes as usize],
            to: &it.to.of,
            at: it.to.from,
        });
        self.ferry.bring(&freight.collect::<Vec<_>>())?;
        Ok(Loan {
            _own: own,
            _maps: maps,
        })
    }
}

/// The end of it that the pictures hold.
pub(super) type Hand = Clerk<Errand, (usize, Result<Loan>)>;

pub(super) fn hand(
    g: &Arc<Gpu>,
    book: Arc<Book>,
    plans: Vec<Plan>,
    sheets: Vec<Sheet>,
) -> Result<Hand> {
    let mut porter = Porter {
        book,
        plans,
        there: sheets.iter().map(|_| Weak::new()).collect(),
        sheets,
        ferry: Ferry::new(g)?,
        form: vec![],
        words: vec![],
    };
    Clerk::new("crowd", move |errand| match errand {
        Errand::Bring(guest) => Some((guest, porter.bring(guest))),
        Errand::Clear(loan) => {
            drop(loan);
            None
        }
    })
}
