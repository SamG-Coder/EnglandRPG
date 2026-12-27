//! The near forms of a crowd on the card. Each has its numbers for good, but
//! memory only while the lens is close enough. Whoever comes near gets his
//! before he needs it. He keeps his far form until all of the other has
//! arrived, so nobody ever sees a gap.
use super::Gpu;
use crate::{
    crowd::GRAIN,
    gpu::pages::Stretch,
    motion::Pose,
    people,
    scene::{Scene, crowd::Crowd as Cast, surface_table},
};
use anyhow::Result;
use hand::{Errand, Hand, Lands, Loan, Sheet, hand};
use std::{
    sync::Arc,
    time::{Duration, Instant},
};

pub(super) mod hand;
mod ready;
#[cfg(test)]
mod tests;
pub(crate) use ready::ready;

/// So many metres away, as `Camera::away` counts them, somebody's near form
/// begins to come. That is early enough for a horse at a canter.
const COMES: f32 = 13.;
/// And so far away it goes again.
const GOES: f32 = 16.;
/// Whoever is not in the picture waits as if he were so many times as far
/// away. He could be in the next one, so he comes nevertheless.
const BEHIND: f32 = 2.;
/// All of them together get no more than this.
const MOST: u64 = 768 << 20;
/// So much of the card always stays free for others.
const FREE: u64 = 512 << 20;
/// So many pictures after it was last shown nothing on the card reads it.
const UNSEEN: u32 = 2;
/// So many come at a time. The next one is always the nearest.
const AT_ONCE: usize = 2;
/// How long to wait after the card had no room.
const PATIENCE: Duration = Duration::from_secs(2);

/// Where the maps of these people begin, in the order of `Cast::sheets`, and
/// one more than the last word of them all.
pub(super) struct Sheets {
    pub first: Vec<usize>,
    pub end: usize,
}

impl Sheets {
    /// `words` are those that stay, `bias` are those of them that the card
    /// does without, and `table` is the list of smaller maps.
    pub fn plan(
        cast: Option<&Cast>,
        words: usize,
        bias: usize,
        mut table: Option<&mut [u32]>,
    ) -> Result<Self> {
        let (mut first, mut end) = (vec![], words);
        for sheet in cast.iter().flat_map(|it| it.sheets()) {
            let sheet = cast.expect("a sheet of somebody").book.sheet(sheet);
            let base = surface_table::lend(sheet, end, bias, table.as_deref_mut())?;
            first.push(base);
            end = base + sheet.words;
        }
        Ok(Self { first, end })
    }
}

/// The first ring of each of them behind those that stay, and the end of all.
pub(super) fn rings(cast: Option<&Cast>, stay: usize) -> Result<(Vec<u32>, u32)> {
    let (mut first, mut end) = (vec![], u32::try_from(stay)?);
    if let Some(cast) = cast {
        for guest in &cast.guests {
            let own = end.next_multiple_of(GRAIN);
            first.push(own);
            end = own + cast.book.form(guest.form).sizes.rings;
        }
        end = end.next_multiple_of(GRAIN);
    }
    Ok((first, end))
}

enum State {
    Away,
    Coming,
    Here(Loan),
}

struct Guest {
    actor: usize,
    /// What he wears in either form.
    near: u32,
    far: u32,
    bytes: u64,
    sheets: Vec<usize>,
    state: State,
    /// How many pictures ago his near form was last shown.
    unseen: u32,
}

impl Guest {
    fn is_away(&self) -> bool {
        matches!(self.state, State::Away)
    }

    fn is_here(&self) -> bool {
        matches!(self.state, State::Here(_))
    }

    /// The card may still read it for the picture before.
    fn can_go(&self) -> bool {
        self.unseen >= UNSEEN && self.is_here()
    }
}

pub(super) struct Crowd {
    // It ends first. What it holds may lie under the others' things.
    hand: Hand,
    g: Arc<Gpu>,
    guests: Vec<Guest>,
    sheets: Vec<u64>,
    /// Nobody else comes before this.
    pause: Option<Instant>,
    /// Somebody has arrived since the last picture.
    arrived: bool,
}

impl Crowd {
    pub fn new(g: &Arc<Gpu>, s: &Scene, bias: usize, lands: Lands<'_>) -> Result<Option<Self>> {
        let Some(cast) = &s.crowd else {
            return Ok(None);
        };
        let used = cast.sheets();
        let sheets = used.iter().zip(&lands.sheets.first).map(|(&k, &at)| Sheet {
            number: k,
            to: Stretch {
                of: lands.maps.clone(),
                from: 4 * (at - bias) as u64,
                bytes: 4 * cast.book.sheet(k).words as u64,
            },
        });
        let sheets: Vec<_> = sheets.collect();
        let plans = (cast.guests.iter().zip(&lands.hair.near))
            .map(|(guest, &ring)| lands.plan(cast.book.form(guest.form), guest, ring, &used));
        let plans = plans.collect::<Result<Vec<_>>>()?;
        let guests = cast.guests.iter().zip(&plans).map(|(guest, plan)| Guest {
            actor: guest.actor,
            near: s.actors[guest.actor].near,
            far: s.actors[guest.actor].dress,
            bytes: plan.bytes(),
            sheets: plan.sheets.clone(),
            state: State::Away,
            unseen: UNSEEN,
        });
        Ok(Some(Self {
            guests: guests.collect(),
            sheets: sheets.iter().map(|it| it.to.pages()).collect(),
            hand: hand(g, cast.book.clone(), plans, sheets)?,
            g: g.clone(),
            pause: None,
            arrived: false,
        }))
    }

    /// What all that is there or on its way takes, each map once.
    fn bytes(&self) -> u64 {
        let mut maps = vec![false; self.sheets.len()];
        let mut all = 0;
        for guest in self.guests.iter().filter(|guest| !guest.is_away()) {
            all += guest.bytes;
            guest.sheets.iter().for_each(|&k| maps[k] = true);
        }
        let maps = maps.iter().zip(&self.sheets).filter(|(there, _)| **there);
        all + maps.map(|(_, bytes)| bytes).sum::<u64>()
    }

    /// Take in who has come.
    fn receive(&mut self) {
        while let Some((guest, loan)) = self.hand.done() {
            self.guests[guest].state = match loan {
                Ok(loan) => {
                    self.arrived = true;
                    State::Here(loan)
                }
                Err(err) => {
                    // The far form goes on, and later there may be room.
                    eprintln!("Somebody stays in his far form: {err:#}");
                    self.pause = Some(Instant::now() + PATIENCE);
                    State::Away
                }
            };
        }
    }

    /// Before each picture, once the last one is done. Whoever should show his
    /// near form but does not have it yet goes on in the far one. Returns
    /// whether somebody is on his way.
    pub fn turn(&mut self, pose: &mut Pose) -> Result<bool> {
        self.receive();
        let mut away = Vec::with_capacity(self.guests.len());
        for guest in &mut self.guests {
            let (frame, dress) = (&pose.actors[guest.actor], &mut pose.dress[guest.actor]);
            let there = *dress != people::GONE;
            let far = pose.camera.away(frame.root);
            away.push(if there { far } else { f32::INFINITY });
            let near = there && *dress & guest.near != 0;
            if near && !guest.is_here() {
                *dress = guest.far;
            }
            let shown = near && guest.is_here();
            guest.unseen = if shown { 0 } else { guest.unseen + 1 };
        }
        for (k, &far) in away.iter().enumerate() {
            if far > GOES {
                self.clear(k)?;
            }
        }
        let place = |k: usize| {
            let at = pose.actors[self.guests[k].actor].root;
            let seen = pose.camera.forward.dot(at - pose.camera.eye) > 0.;
            away[k] * if seen { 1. } else { BEHIND }
        };
        let missing = (0..away.len()).filter(|&k| self.guests[k].is_away() && away[k] < COMES);
        let mut missing: Vec<_> = missing.map(|k| (place(k), k)).collect();
        missing.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
        self.fetch(&missing, &away)
    }

    fn fetch(&mut self, missing: &[(f32, usize)], away: &[f32]) -> Result<bool> {
        let coming = |guest: &&Guest| matches!(guest.state, State::Coming);
        let mut coming = self.guests.iter().filter(coming).count();
        if self.pause.is_some_and(|until| Instant::now() < until) {
            return Ok(coming > 0);
        }
        for &(_, k) in missing {
            if coming >= AT_ONCE {
                break;
            }
            let needs = self.guests[k].bytes;
            let full = self.g.room().is_some_and(|room| room < needs + FREE);
            if full || self.bytes() + needs > MOST {
                // Somebody who is farther away makes room for him.
                let idle = (0..away.len()).filter(|&i| self.guests[i].can_go());
                let last = idle.max_by(|&a, &b| away[a].total_cmp(&away[b]));
                match last.filter(|&i| away[i] > away[k]) {
                    Some(last) => self.clear(last)?,
                    None => return Ok(coming > 0),
                }
                break;
            }
            self.hand.send(Errand::Bring(k))?;
            self.guests[k].state = State::Coming;
            coming += 1;
        }
        Ok(coming > 0 || !missing.is_empty())
    }

    /// Take somebody's near form away, unless a picture may still show it.
    fn clear(&mut self, k: usize) -> Result<()> {
        let guest = &mut self.guests[k];
        if guest.can_go()
            && let State::Here(loan) = std::mem::replace(&mut guest.state, State::Away)
        {
            self.hand.send(Errand::Clear(loan))?;
        }
        Ok(())
    }

    /// He has gone to another place, and no picture shows this one.
    pub fn leave(&mut self) -> Result<()> {
        self.receive();
        for k in 0..self.guests.len() {
            self.guests[k].unseen = UNSEEN;
            self.clear(k)?;
        }
        Ok(())
    }

    /// Whether the card has to make sure of what has come since the last time.
    pub fn arrived(&mut self) -> bool {
        std::mem::take(&mut self.arrived)
    }
}
