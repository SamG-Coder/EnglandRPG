//! The next place is read and brought to the card while he still goes about in
//! this one. Two threads of low priority do that, one after the other. The
//! first one knows nothing of the card. What the second one has for the card
//! goes there in slices, one behind each picture.
use super::{priority::goes_last, *};
use crate::{
    gpu::{
        Gpu, Queue,
        gentle::gently,
        slice::{self, Slices},
    },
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
    pub footing: Option<Footing>,
    /// How it looks before anybody has moved.
    pub pose: motion::Pose,
}

enum Part {
    Reads(JoinHandle<Result<Scene>>),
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
fn beside<T: Send + 'static>(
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

fn builds(g: &Arc<Gpu>, scene: Scene, settings: Settings) -> Result<Part> {
    let (hatch, slices) = slice::hatch();
    let g = g.clone();
    let work = move || {
        let mut q = Queue::beside(&g, hatch)?;
        let place = gently(|| Place::new(&g, &mut q, &scene, settings))?;
        let footing = Footing::new(&scene);
        crate::load_mark("collision");
        let pose = scene.pose(Time::default())?;
        Ok(Box::new(Ready {
            place,
            footing,
            pose,
        }))
    };
    Ok(Part::Builds(
        slices,
        beside("builds the other place", work)?,
    ))
}

impl Stream {
    /// `options` gives those of the other place.
    pub fn begin(options: impl FnOnce() -> Result<Options> + Send + 'static) -> Result<Self> {
        let reads = beside("reads the other place", move || {
            crate::read_beside_a_game(&options()?)
        })?;
        Ok(Self {
            part: Some(Part::Reads(reads)),
        })
    }

    /// Behind each picture that has gone to the card.
    pub fn goes_on(&mut self, r: &Renderer) -> Result<()> {
        let part = self.part.take().context("a part")?;
        let next = match part {
            Part::Reads(work) if work.is_finished() => {
                ends(work).and_then(|scene| builds(&r.g, scene, r.settings))
            }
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

    /// Whether the place can be shown, or why it never will.
    pub fn is_there(&self) -> Result<bool, &anyhow::Error> {
        match &self.part {
            Some(Part::There(_)) => Ok(true),
            Some(Part::Fails(reason)) => Err(reason),
            _ => Ok(false),
        }
    }

    pub fn take(mut self) -> Option<Box<Ready>> {
        match self.part.take() {
            Some(Part::There(ready)) => Some(ready),
            _ => None,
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
