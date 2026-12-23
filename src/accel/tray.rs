//! While a scene loads, all of it passes over one tray on its way to the
//! card. It never lies in main memory a second time.
use super::{Buffer, Gpu, Queue, Staging, Usage};
use anyhow::Result;
use ash::vk;
use bytemuck::Pod;
use std::rc::Rc;

/// More room than this makes loading no faster.
const ROOM: u64 = 128 << 20;

pub(super) struct Tray<'a> {
    q: &'a mut Queue,
    room: Buffer,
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
                if self.used == self.room.size {
                    self.send()?;
                    self.q.begin()?;
                }
                let free = (self.room.size - self.used) as usize;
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
        self.ms += self.q.finish(None)?.iter().sum::<f64>();
        self.used = 0;
        Ok(())
    }
}

impl<'a> Staging<'a> {
    pub(super) fn over_tray(g: &'a Rc<Gpu>, q: &'a mut Queue) -> Result<Self> {
        let mut stage = Staging::new(g, q.begin()?);
        stage.tray = Some(Tray {
            q,
            room: Buffer::new(g, ROOM, Usage::TRANSFER_SRC, true)?,
            used: 0,
            ms: 0.,
        });
        Ok(stage)
    }

    /// Send the last of it. Returns how long the card copied.
    pub(super) fn arrive(mut self) -> Result<f64> {
        let tray = self.tray.as_mut().expect("a scene on the tray");
        tray.send()?;
        Ok(tray.ms)
    }

    /// Something made of every element, without a list of it on the host.
    #[track_caller]
    pub(super) fn upload_each<T, U: Pod>(
        &mut self,
        of: &[T],
        make: impl Fn(&T) -> U,
        extra: Usage,
    ) -> Result<Buffer> {
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        let to = Buffer::new(
            self.g,
            size_of::<U>() as u64 * of.len() as u64,
            usage,
            false,
        )?;
        self.carry_each(of, make, &to, 0)?;
        Ok(to)
    }

    /// A list that is made anew from its second half on.
    #[track_caller]
    pub(super) fn upload_then<T: Pod>(
        &mut self,
        same: &[T],
        other: &[T],
        make: impl Fn(&T) -> T,
        extra: Usage,
    ) -> Result<Buffer> {
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_DST | extra;
        let start = size_of_val(same) as u64;
        let to = Buffer::new(self.g, start + size_of_val(other) as u64, usage, false)?;
        self.place(same, &to, 0)?;
        self.carry_each(other, make, &to, start)?;
        Ok(to)
    }

    fn carry_each<T, U: Pod>(
        &mut self,
        of: &[T],
        make: impl Fn(&T) -> U,
        to: &Buffer,
        mut place: u64,
    ) -> Result<()> {
        for some in of.chunks(1 << 20) {
            let made: Vec<U> = some.iter().map(&make).collect();
            self.place(&made, to, place)?;
            place += size_of_val(&made[..]) as u64;
        }
        Ok(())
    }
}
