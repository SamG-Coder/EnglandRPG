//! The next place is read and brought to the card while he still goes about in
//! this one. Two threads of low priority do that, one after the other. The
//! first one knows nothing of the card. What the second one has for the card
//! goes there in slices, one behind each picture. It also lets the people of
//! that place live there (`Grounds::lives`), and does so once more if too much
//! time has gone by until he comes.
use super::{
    grounds::{Grounds, Sky},
    priority::goes_last,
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
    renderer::{Place, Settings},
};
use std::{
    sync::Arc,
    thread::{self, JoinHandle},
};

/// So many cores of the pool help them. The clothes of every picture need the
/// others.
const HELP: usize = 6;

/// A place that can be shown at once.
pub(super) struct Ready {
    pub place: Place,
    pub grounds: Grounds,
}

/// Who comes there, and how it is then.
pub(super) struct Comes {
    pub parish: Parish,
    pub sky: Sky,
    /// His body moves on there with all that he has on.
    pub walk: Arc<Walk>,
}

/// What there is to say about a scene that has been read.
type Read = (Options, Scene);

enum Part {
    Reads(JoinHandle<Result<Read>>, Box<Comes>),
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
    let starts = || {
        goes_last();
        crate::heap::in_pieces();
    };
    let works = move || {
        starts();
        let pool = rayon_core::ThreadPoolBuilder::new().num_threads(HELP);
        pool.start_handler(move |_| starts()).build()?.install(work)
    };
    Ok(thread::Builder::new().name(name.into()).spawn(works)?)
}

fn ends<T>(work: JoinHandle<Result<T>>) -> Result<T> {
    work.join()
        .unwrap_or_else(|_| bail!("the thread for the other place has stopped"))
}

fn builds(g: &Arc<Gpu>, (o, mut scene): Read, comes: Comes, settings: Settings) -> Result<Part> {
    let (hatch, slices) = slice::hatch();
    let g = g.clone();
    let work = move || {
        let mut q = Queue::beside(&g, hatch)?;
        let him = scene.actors.first_mut().context("nobody comes there")?;
        him.walk = comes.walk;
        let mut place = gently(|| Place::new(&g, &mut q, &scene, settings))?;
        let mut grounds = Grounds::new(o, scene)?;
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
        comes: Comes,
    ) -> Result<Self> {
        let reads = beside("reads the other place", move || {
            let o = options()?;
            let scene = crate::read_beside_a_game(&o)?;
            Ok((o, scene))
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
            Part::Reads(work, comes) if work.is_finished() => ends(work).and_then(|read| {
                ensure!(room(), "the card has no room for the other place");
                builds(&r.g, read, *comes, r.settings)
            }),
            Part::Builds(slices, work) => {
                if let Some(slice) = slices.next() {
                    slice.send(&r.g)?;
                    crate::clock::lap("slice");
                    Ok(Part::Builds(slices, work))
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
