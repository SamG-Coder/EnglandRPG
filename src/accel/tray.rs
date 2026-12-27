//! While a scene loads, all of it passes over one tray on its way to the
//! card. It never lies in main memory a second time.
use super::{Buffer, Gpu, Queue, Staging, Usage};
use crate::{bulk, gpu::slice::Portion};
use anyhow::Result;
use ash::vk;
use bytemuck::Pod;
use std::sync::Arc;

/// More room than this makes loading no faster.
const ROOM: u64 = 128 << 20;
/// Beside a game it goes to the card in portions. The first and the least of
/// them, and the room for the largest.
const FIRST: u64 = 8 << 20;
const LEAST: u64 = 2 << 20;
const BESIDE: u64 = 64 << 20;

pub(super) struct Tray<'a> {
    q: &'a mut Queue,
    room: Buffer,
    portion: Portion,
    used: u64,
    ms: f64,
}

impl Tray<'_> {
    pub(super) fn commands(&self) -> vk::CommandBuffer {
        self.q.cmd
    }

    /// Lay these bytes down one after the other. They go to this place in the
    /// buffer.
    pub(super) fn carry(&mut self, pieces: &[&[u8]], to: &Buffer, mut place: u64) -> Result<()> {
        for piece in pieces {
            let mut rest = *piece;
            while !rest.is_empty() {
                if self.used >= self.portion.now {
                    self.send()?;
                    self.q.begin()?;
                }
                let free = (self.portion.now - self.used) as usize;
                let (now, later) = rest.split_at(rest.len().min(free));
                self.room.patch(|write| write(self.used as usize, now))?;
                let region = vk::BufferCopy::default()
                    .src_offset(self.used)
                    .dst_offset(place)
                    .size(now.len() as u64);
                let dev = &self.room.gpu.dev;
                unsafe { dev.cmd_copy_buffer(self.q.cmd, self.room.raw, to.raw, &[region]) };
                self.used += now.len() as u64;
                place += now.len() as u64;
                rest = later;
            }
        }
        Ok(())
    }

    /// What lies on the tray has arrived when this returns.
    fn send(&mut self) -> Result<()> {
        self.q.stamp();
        let ms = self.q.finish(None)?.iter().sum::<f64>();
        self.portion.took(self.used, ms);
        self.ms += ms;
        self.used = 0;
        Ok(())
    }
}

impl<'a> Staging<'a> {
    pub(super) fn over_tray(g: &'a Arc<Gpu>, q: &'a mut Queue) -> Result<Self> {
        let mut stage = Staging::new(g, q.begin()?);
        let portion = if q.is_beside() {
            Portion::new(FIRST, LEAST, BESIDE)
        } else {
            Portion::whole(ROOM)
        };
        let room = if q.is_beside() { BESIDE } else { ROOM };
        stage.tray = Some(Tray {
            q,
            room: Buffer::new(g, room, Usage::TRANSFER_SRC, true)?,
            portion,
            used: 0,
            ms: 0.,
        });
        Ok(stage)
    }

    /// Send the last of it. Returns how long the card copied.
    pub(super) fn arrive(mut self) -> Result<f64> {
        let tray = self.tray.as_mut().expect("a scene on the tray");
        tray.send()?;
        self.g.shelf.put(&self.fresh);
        Ok(tray.ms)
    }

    /// Something made of every element, without a list of it on the host.
    #[track_caller]
    pub(super) fn upload_each<T: Sync, U: Pod + Send>(
        &mut self,
        of: &[T],
        make: impl Fn(&T) -> U + Sync,
        extra: Usage,
    ) -> Result<Buffer> {
        let to = self.room::<U>(of.len(), extra)?;
        self.carry_each(of, make, &to, 0)?;
        Ok(to)
    }

    /// The same with places for so many altogether. The memory of the others
    /// comes and goes.
    #[track_caller]
    pub(super) fn upload_open<T: Sync, U: Pod + Send>(
        &mut self,
        of: &[T],
        all: usize,
        make: impl Fn(&T) -> U + Sync,
        extra: Usage,
    ) -> Result<Arc<Buffer>> {
        let to = self.open_room::<U>(of.len(), all, extra)?;
        self.carry_each(of, make, &to, 0)?;
        Ok(to)
    }

    /// Two lists, one behind the other, with places for so many altogether.
    #[track_caller]
    pub(super) fn upload_pair_open<T: Pod>(
        &mut self,
        pair: [&[T]; 2],
        all: usize,
        extra: Usage,
    ) -> Result<Arc<Buffer>> {
        let to = self.open_room::<T>(pair[0].len() + pair[1].len(), all, extra)?;
        self.place_both(pair, &to, 0)?;
        Ok(to)
    }

    /// Two lists, one behind the other. They go to this place in the buffer.
    pub(super) fn place_both<T: Pod>(
        &mut self,
        pair: [&[T]; 2],
        to: &Buffer,
        at: u64,
    ) -> Result<()> {
        self.place(pair[0], to, at)?;
        self.place(pair[1], to, at + size_of_val(pair[0]) as u64)
    }

    /// An empty place for so many that stay, and for so many altogether.
    #[track_caller]
    pub(super) fn open_room<T>(
        &self,
        stay: usize,
        all: usize,
        extra: Usage,
    ) -> Result<Arc<Buffer>> {
        if all <= stay {
            return self.room::<T>(stay, extra).map(Arc::new);
        }
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        let [stay, all] = [stay, all].map(|n| (size_of::<T>() * n) as u64);
        Buffer::paged(self.g, all, stay.max(1), usage).map(Arc::new)
    }

    /// An empty place on the card for so many of them.
    #[track_caller]
    pub(super) fn room<T>(&self, count: usize, extra: Usage) -> Result<Buffer> {
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        Buffer::new(self.g, (size_of::<T>() * count) as u64, usage, false)
    }

    /// All cores make them together.
    pub(super) fn carry_each<T: Sync, U: Pod + Send>(
        &mut self,
        of: &[T],
        make: impl Fn(&T) -> U + Sync,
        to: &Buffer,
        mut place: u64,
    ) -> Result<()> {
        for some in of.chunks(1 << 20) {
            let mut made = vec![U::zeroed(); some.len()];
            bulk::each(&mut made, |first, piece| {
                for (new, old) in piece.iter_mut().zip(&some[first..]) {
                    *new = make(old);
                }
                Ok(())
            })?;
            self.place(&made, to, place)?;
            place += size_of_val(&made[..]) as u64;
        }
        Ok(())
    }
}
