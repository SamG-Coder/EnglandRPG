//! Buffers in which memory comes and goes. Whatever can lie in such a buffer
//! has its place there for good, so no address, no number and no program ever
//! changes. Only the pages under it are not always there. A thread behind the
//! pictures brings them, and fills them over a queue of its own.
use super::{Buffer, Gpu, Usage, gentle, vk};
use anyhow::{Context, Result, ensure};
use std::{
    ops::Range,
    panic::Location,
    sync::{Arc, atomic::Ordering},
};

/// Whatever comes and goes by itself begins and ends on one of these.
pub const PAGE: u64 = 64 << 10;

/// Some bytes of a buffer.
#[derive(Clone)]
pub struct Stretch {
    pub of: Arc<Buffer>,
    pub from: u64,
    pub bytes: u64,
}

impl Stretch {
    /// The memory that it takes.
    pub fn pages(&self) -> u64 {
        self.bytes.next_multiple_of(PAGE)
    }
}

/// What lies between these ranges, from 0 to `all`. They have an order and do
/// not overlap.
pub fn between(all: usize, ranges: &[Range<usize>]) -> Vec<Range<usize>> {
    let starts = ranges.iter().map(|it| it.start).chain([all]);
    let ends = [0].into_iter().chain(ranges.iter().map(|it| it.end));
    let gaps = ends.zip(starts).map(|(end, start)| end..start);
    gaps.filter(|it| !it.is_empty()).collect()
}

/// Memory that belongs to no buffer. It can lie under several of them at the
/// same time, as long as nobody writes there any more.
pub struct Land {
    g: Arc<Gpu>,
    pieces: Vec<vk::DeviceMemory>,
    bytes: u64,
    owner: &'static Location<'static>,
}

impl Land {
    /// Enough for these stretches, one after the other. It does not lie under
    /// them yet.
    #[track_caller]
    pub fn enough(under: &[Stretch]) -> Result<Self> {
        let first = under.first().context("land under nothing")?;
        let g = &first.of.gpu;
        let bits = under.iter().fold(!0, |bits, s| {
            let needs = unsafe { g.dev.get_buffer_memory_requirements(s.of.raw) };
            bits & needs.memory_type_bits
        });
        let mut land = Self {
            g: g.clone(),
            pieces: vec![],
            bytes: 0,
            owner: Location::caller(),
        };
        let mut flags =
            vk::MemoryAllocateFlagsInfo::default().flags(vk::MemoryAllocateFlags::DEVICE_ADDRESS);
        let info = vk::MemoryAllocateInfo::default()
            .memory_type_index(g.device_memory_index(bits)?)
            .push_next(&mut flags);
        let all: u64 = under.iter().map(Stretch::pages).sum();
        for at in (0..all).step_by(gentle::PIECE as usize) {
            let bytes = gentle::PIECE.min(all - at);
            let piece = unsafe { g.dev.allocate_memory(&info.allocation_size(bytes), None)? };
            land.pieces.push(piece);
            land.bytes += bytes;
            land.count(bytes as i64);
            gentle::rest(bytes);
        }
        Ok(land)
    }

    /// Put it under these stretches, one after the other.
    pub fn lay(&self, under: &[Stretch]) -> Result<()> {
        let sound = |s: &Stretch| s.of.paged && s.bytes > 0 && s.from.is_multiple_of(PAGE);
        ensure!(under.iter().all(sound), "pages for another buffer");
        let all: u64 = under.iter().map(Stretch::pages).sum();
        ensure!(all <= self.bytes, "land that is too small");
        let mut binds = Vec::with_capacity(under.len());
        let mut at = 0;
        for s in under {
            let mut done = 0;
            while done < s.pages() {
                let from = at % gentle::PIECE;
                let bytes = (s.pages() - done).min(gentle::PIECE - from);
                let bind = vk::SparseMemoryBind::default()
                    .resource_offset(s.from + done)
                    .size(bytes)
                    .memory(self.pieces[(at / gentle::PIECE) as usize])
                    .memory_offset(from);
                binds.push((s.of.raw, bind));
                done += bytes;
                at += bytes;
            }
        }
        self.g.joins(&binds)
    }

    fn count(&self, bytes: i64) {
        let all = &self.g.committed;
        let before = all.fetch_add(bytes as u64, Ordering::Relaxed);
        let now = before.wrapping_add(bytes as u64);
        self.g.peak.fetch_max(now, Ordering::Relaxed);
        let mut ledger = self.g.ledger();
        let entry = ledger.entry(self.owner).or_default();
        *entry = entry.wrapping_add(bytes as u64);
    }
}

impl Drop for Land {
    fn drop(&mut self) {
        for piece in self.pieces.drain(..) {
            unsafe { self.g.dev.free_memory(piece, None) };
            gentle::rest(gentle::PIECE.min(self.bytes));
        }
        self.count(-(self.bytes as i64));
    }
}

/// The memory under a few stretches. When it goes, they are empty again.
pub struct Pages {
    // The land goes last.
    under: Vec<Stretch>,
    land: Land,
}

impl Pages {
    #[track_caller]
    pub fn lay(under: Vec<Stretch>) -> Result<Self> {
        let land = Land::enough(&under)?;
        land.lay(&under)?;
        Ok(Self { under, land })
    }
}

impl Drop for Pages {
    fn drop(&mut self) {
        let nothing = self.under.iter().map(|s| {
            let bind = vk::SparseMemoryBind::default()
                .resource_offset(s.from)
                .size(s.pages());
            (s.of.raw, bind)
        });
        if let Err(err) = self.land.g.joins(&nothing.collect::<Vec<_>>()) {
            eprintln!("Pages stay under a buffer: {err:#}");
        }
    }
}

/// Bytes on their way, and where they go.
pub struct Freight<'a> {
    pub bytes: &'a [u8],
    pub to: &'a Buffer,
    pub at: u64,
}

/// It takes bytes to the card behind the pictures.
pub struct Ferry {
    g: Arc<Gpu>,
    pool: vk::CommandPool,
    cmd: vk::CommandBuffer,
    fence: vk::Fence,
    hold: Buffer,
}

/// Enough for nearly everybody in one go.
const HOLD: usize = 16 << 20;

impl Ferry {
    pub fn new(g: &Arc<Gpu>) -> Result<Self> {
        let joiner = g.joiner.as_ref().context("no queue for a ferry")?;
        let hold = Buffer::new(g, HOLD as u64, Usage::TRANSFER_SRC, true)?;
        let mut ferry = Self {
            g: g.clone(),
            pool: vk::CommandPool::null(),
            cmd: vk::CommandBuffer::null(),
            fence: vk::Fence::null(),
            hold,
        };
        unsafe {
            let pool = vk::CommandPoolCreateInfo::default().queue_family_index(joiner.family);
            ferry.pool = g.dev.create_command_pool(&pool, None)?;
            let one = vk::CommandBufferAllocateInfo::default()
                .command_pool(ferry.pool)
                .command_buffer_count(1);
            ferry.cmd = g.dev.allocate_command_buffers(&one)?[0];
            ferry.fence = g.dev.create_fence(&Default::default(), None)?;
        }
        Ok(ferry)
    }

    /// All of it has arrived when this returns.
    pub fn bring(&mut self, freight: &[Freight<'_>]) -> Result<()> {
        let mut free = HOLD;
        let mut aboard = vec![];
        for it in freight {
            let mut done = 0;
            while done < it.bytes.len() {
                if free == 0 {
                    self.cross(&aboard)?;
                    aboard.clear();
                    free = HOLD;
                }
                let now = &it.bytes[done..];
                let now = &now[..now.len().min(free)];
                let from = HOLD - free;
                self.hold.patch(|write| write(from, now))?;
                let region = vk::BufferCopy::default()
                    .src_offset(from as u64)
                    .dst_offset(it.at + done as u64)
                    .size(now.len() as u64);
                aboard.push((it.to.raw, region));
                done += now.len();
                free -= now.len();
            }
        }
        self.cross(&aboard)
    }

    fn cross(&mut self, aboard: &[(vk::Buffer, vk::BufferCopy)]) -> Result<()> {
        let d = &self.g.dev;
        let joiner = self.g.joiner.as_ref().context("no queue for a ferry")?;
        unsafe {
            d.reset_command_pool(self.pool, vk::CommandPoolResetFlags::empty())?;
            let once = vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT;
            let begin = vk::CommandBufferBeginInfo::default().flags(once);
            d.begin_command_buffer(self.cmd, &begin)?;
            for (to, region) in aboard {
                d.cmd_copy_buffer(self.cmd, self.hold.raw, *to, &[*region]);
            }
            d.end_command_buffer(self.cmd)?;
        }
        joiner.send(&self.g, self.cmd, self.fence)
    }
}

impl Drop for Ferry {
    fn drop(&mut self) {
        // Nothing is under way that has not been waited for.
        unsafe {
            self.g.dev.destroy_fence(self.fence, None);
            self.g.dev.destroy_command_pool(self.pool, None);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::gpu::{Queue, validation_errors};

    #[test]
    #[ignore = "requires Vulkan ray queries and validation"]
    fn what_goes_leaves_its_place_and_can_come_back() -> Result<()> {
        let g = Gpu::new(None, true, "")?;
        assert!(g.has_pages(), "this card has no such buffers");
        let before = g.committed.load(Ordering::Relaxed);
        // One page that stays, and room for eight that come and go.
        let usage = Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC | Usage::TRANSFER_DST;
        let of = Buffer::paged(&g, 9 * PAGE, 4, usage | Usage::SHADER_DEVICE_ADDRESS)?;
        let of = Arc::new(of);
        let address = of.address();
        let stretch = |page: u64, bytes| Stretch {
            of: of.clone(),
            from: page * PAGE,
            bytes,
        };
        assert!(Pages::lay(vec![]).is_err());
        let astray = Stretch {
            from: 8,
            ..stretch(0, 4)
        };
        assert!(Pages::lay(vec![astray]).is_err());
        let mut ferry = Ferry::new(&g)?;
        let mut q = Queue::new(&g)?;
        let near = Buffer::new(&g, 12, Usage::TRANSFER_DST, true)?;
        let mut look = |places: [u64; 3]| -> Result<Vec<u32>> {
            let cmd = q.begin()?;
            let regions = [0, 1, 2].map(|k| {
                vk::BufferCopy::default()
                    .src_offset(places[k])
                    .dst_offset(4 * k as u64)
                    .size(4)
            });
            unsafe { g.dev.cmd_copy_buffer(cmd, of.raw, near.raw, &regions) };
            q.finish(None)?;
            near.read::<u32>()
        };
        for round in 1..4_u32 {
            // They lie apart in the buffer and side by side in the memory.
            let pages = Pages::lay(vec![stretch(2, PAGE + 4), stretch(7, 64)])?;
            assert_eq!(pages.land.bytes, 3 * PAGE);
            let words = [round, 10 * round].map(u32::to_le_bytes);
            // Longer than the hold, so that it has to go twice.
            let long = vec![words[0]; HOLD / 4 + 1].concat();
            let freight = |bytes, at| Freight { bytes, to: &of, at };
            ferry.bring(&[
                freight(&long[long.len() - 4..], 0),
                freight(&words[0], 3 * PAGE),
                freight(&words[1], 7 * PAGE),
            ])?;
            let places = [0, 3 * PAGE, 7 * PAGE];
            assert_eq!(look(places)?, [round, round, 10 * round]);
            drop(pages);
            assert_eq!(look(places)?, [round, 0, 0]);
            assert_eq!(of.address(), address);
        }
        drop((ferry, q, near, of));
        assert_eq!(g.committed.load(Ordering::Relaxed), before);
        assert_eq!(validation_errors(), 0);
        Ok(())
    }
}
