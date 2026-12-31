//! The next place is read and brought to the card while he still goes about in
//! this one. Two threads of low priority do that, one after the other. The
//! first one knows nothing of the card. What the second one has for the card
//! goes there in slices, one behind each picture. It also lets the people of
//! that place live there (`Grounds::lives`), and does so once more if too much
//! time has gone by until he comes.
use super::{
    grounds::{self, Grounds, Sky},
    *,
};
use crate::{
    gpu::{
        Gpu, Queue,
        gentle::gently,
        slice::{self, Slices},
    },
    parish::Parish,
    people::Walk,
    renderer::{Form, Place, Settings},
    scene::slim::Source,
};
use std::{
    sync::{Arc, Mutex, PoisonError, TryLockError},
    thread::{self, JoinHandle},
};

/// A place that can be shown at once.
pub(super) struct Ready {
    pub place: Place,
    pub grounds: Grounds,
}

/// Who comes there, and how it is then.
pub(super) struct Comes {
    pub parish: Parish,
    pub sky: Sky,
}

/// What there is to say about a scene that has been read.
pub(super) type Read = (Box<grounds::Plan>, Scene);
/// The thread that reads it.
pub(super) type Reads = JoinHandle<Result<Read>>;

enum Part {
    Reads(Reads, Box<Comes>),
    /// The card has no room for it beside this place.
    Waits(Box<Read>, Box<Comes>),
    Builds(Slices, JoinHandle<Result<Box<Ready>>>),
    There(Box<Ready>),
    /// It cannot be shown, and why.
    Fails(anyhow::Error),
}

pub(super) struct Stream {
    /// Nothing only while one part goes over into the next.
    part: Option<Part>,
}

/// Do this beside the game, with a pool of its own.
pub(super) fn beside<T: Send + 'static>(
    name: &str,
    work: impl FnOnce() -> Result<T> + Send + 'static,
) -> Result<JoinHandle<Result<T>>> {
    let works = move || crate::beside::alone(work)?;
    Ok(thread::Builder::new().name(name.into()).spawn(works)?)
}

fn ends<T>(work: JoinHandle<Result<T>>) -> Result<T> {
    work.join()
        .unwrap_or_else(|_| bail!("the thread for the other place has stopped"))
}

/// Reads a place and gets ready whatever asks for the whole of it, for on its way
/// to the card the scene lets go of the most. He has this body there.
pub(super) fn reads(
    o: Options,
    walk: Arc<Walk>,
    read: impl FnOnce(&Options) -> Result<Scene>,
) -> Result<Read> {
    let _one = READS.lock().unwrap_or_else(PoisonError::into_inner);
    let mut scene = read(&o)?;
    let him = scene.actors.first_mut().context("nobody comes there")?;
    him.walk = walk;
    Ok((Box::new(grounds::Plan::new(o, &scene)?), scene))
}

/// Somebody reads a place, or still reads one that nobody needs any more. Two
/// of them at once are more than the memory has room for.
static READS: Mutex<()> = Mutex::new(());

pub(super) fn is_reading() -> bool {
    matches!(READS.try_lock(), Err(TryLockError::WouldBlock))
}

fn builds(
    g: &Arc<Gpu>,
    (plan, mut scene): Read,
    comes: Comes,
    (settings, form): (Settings, Form),
) -> Result<Part> {
    let (hatch, slices) = slice::hatch();
    let g = g.clone();
    let work = move || {
        let mut q = Queue::beside(&g, hatch)?;
        let card = |when: &str| {
            let room = g.room().unwrap_or(0) >> 20;
            crate::load_mark(format_args!(
                "{room} MiB of the card left {when} the other place"
            ));
        };
        card("before");
        let source = Source::Goes(&mut scene);
        let mut place = gently(|| Place::new(&g, &mut q, source, settings))?;
        gently(|| place.suits(&g, settings, form))?;
        card("beside");
        let mut grounds = plan.goes_on(scene);
        gently(|| grounds.lives(comes.parish, comes.sky, &mut place, &mut q))?;
        Ok(Box::new(Ready { place, grounds }))
    };
    Ok(Part::Builds(
        slices,
        beside("builds the other place", work)?,
    ))
}

impl Stream {
    /// `options` gives those of the other place.
    pub fn begin(
        options: impl FnOnce() -> Result<Options> + Send + 'static,
        walk: Arc<Walk>,
        comes: Comes,
    ) -> Result<Self> {
        let reads = beside("reads the other place", move || {
            reads(options()?, walk, crate::read_beside_a_game)
        })?;
        Ok(Self {
            part: Some(Part::Reads(reads, Box::new(comes))),
        })
    }

    /// He has just come from there.
    pub fn there(ready: Box<Ready>) -> Self {
        Self {
            part: Some(Part::There(ready)),
        }
    }

    /// Behind each picture that has gone to the card. `room` says whether the
    /// card has enough of it for a place that has been read.
    pub fn goes_on(&mut self, r: &Renderer, room: impl FnOnce() -> bool) -> Result<()> {
        let part = self.part.take().context("a part")?;
        let next = match part {
            Part::Reads(work, comes) if work.is_finished() => {
                ends(work).map(|read| Part::Waits(Box::new(read), comes))
            }
            Part::Waits(read, comes) if room() => {
                builds(&r.g, *read, *comes, (r.settings, r.place.form))
            }
            Part::Builds(slices, work) => {
                if let Some(slice) = slices.next() {
                    let sent = slice.send(&r.g);
                    // The thread has to be waited for even if the card is lost.
                    self.part = Some(Part::Builds(slices, work));
                    crate::clock::lap("slice");
                    return sent;
                } else if work.is_finished() {
                    ends(work).map(Part::There)
                } else {
                    Ok(Part::Builds(slices, work))
                }
            }
            part => Ok(part),
        };
        self.part = Some(next.unwrap_or_else(Part::Fails));
        Ok(())
    }

    /// Everybody there is put where he belongs once more.
    pub fn renews(&mut self, g: &Arc<Gpu>, parish: Parish, sky: Sky) -> Result<()> {
        let part = self.part.take().context("a part")?;
        let Part::There(mut ready) = part else {
            self.part = Some(part);
            return Ok(());
        };
        let (hatch, slices) = slice::hatch();
        let g = g.clone();
        let work = move || {
            let mut q = Queue::beside(&g, hatch)?;
            let Ready { place, grounds } = &mut *ready;
            gently(|| grounds.lives(parish, sky, place, &mut q))?;
            Ok(ready)
        };
        let work = beside("lets time go by in the other place", work)?;
        self.part = Some(Part::Builds(slices, work));
        Ok(())
    }

    /// It is on its way to the card.
    pub fn builds(&self) -> bool {
        matches!(self.part, Some(Part::Builds(..)))
    }

    /// It has been read, and the card has no room for it.
    pub fn waits(&self) -> bool {
        matches!(self.part, Some(Part::Waits(..)))
    }

    /// What has been read or is being read, if none of it is on the card yet.
    pub fn read_ahead(mut self) -> Option<Reads> {
        match self.part.take() {
            Some(Part::Reads(work, _)) => Some(work),
            Some(Part::Waits(read, _)) => thread::Builder::new().spawn(move || Ok(*read)).ok(),
            part => {
                self.part = part;
                None
            }
        }
    }

    /// The place, if it can be shown, or why it never will.
    pub fn is_there(&self) -> Result<Option<&Ready>, &anyhow::Error> {
        match &self.part {
            Some(Part::There(ready)) => Ok(Some(ready)),
            Some(Part::Fails(reason)) => Err(reason),
            _ => Ok(None),
        }
    }

    pub fn take(mut self) -> Option<Box<Ready>> {
        match self.part.take() {
            Some(Part::There(ready)) => Some(ready),
            part => {
                self.part = part;
                None
            }
        }
    }
}

impl Drop for Stream {
    fn drop(&mut self) {
        // Whoever only reads holds nothing of the card and may go on until the
        // program ends. The other one must be gone before the card is.
        if let Some(Part::Builds(slices, work)) = self.part.take() {
            drop(slices);
            let _ = work.join();
        }
    }
}

#[cfg(all(test, windows))]
mod tests;
