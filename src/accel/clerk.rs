//! Does for the card what takes a while, one errand after the other, on a
//! thread of its own. No picture waits for it.
use anyhow::{Context, Result};
use std::{sync::mpsc, thread::JoinHandle};

/// The end of it that the pictures hold.
pub(super) struct Clerk<E, D> {
    errands: Option<mpsc::Sender<E>>,
    done: mpsc::Receiver<D>,
    thread: Option<JoinHandle<()>>,
}

impl<E: Send + 'static, D: Send + 'static> Clerk<E, D> {
    /// Some errands have an answer.
    pub fn new(name: &str, mut does: impl FnMut(E) -> Option<D> + Send + 'static) -> Result<Self> {
        let (errands, asked) = mpsc::channel();
        let (tell, done) = mpsc::channel();
        let work = move || {
            for answer in asked.into_iter().filter_map(&mut does) {
                // Nobody listens any more once the place is closed.
                let _ = tell.send(answer);
            }
        };
        let thread = std::thread::Builder::new().name(name.into());
        Ok(Self {
            errands: Some(errands),
            done,
            thread: Some(thread.spawn(work)?),
        })
    }

    pub fn send(&self, errand: E) -> Result<()> {
        let errands = self.errands.as_ref().context("nobody runs errands")?;
        errands
            .send(errand)
            .ok()
            .context("an errand is left undone")
    }

    /// The next answer, if there is one by now.
    pub fn done(&self) -> Option<D> {
        self.done.try_recv().ok()
    }
}

impl<E, D> Drop for Clerk<E, D> {
    fn drop(&mut self) {
        drop(self.errands.take());
        if let Some(thread) = self.thread.take() {
            // If it has failed, it has said why.
            let _ = thread.join();
        }
    }
}
