//! The first build of every structure. The driver reserves room for
//! the worst case before it has seen a triangle. Once a structure is built,
//! the card knows how much it takes, and a copy of just that size holds the
//! same tree. A few of them wait for their copies at a time, so loading needs
//! less room as well.
use super::*;
use crate::gpu::slice::Portion;

/// The most that waits for its copies, in bytes of structures or of scratch.
/// A single structure may be larger. It then waits alone.
const BATCH: u64 = 512 << 20;
/// Beside a game it goes by the triangles, or round threads, that the card
/// gets through in a slice: the first batch, the least and the largest.
const FIRST: u64 = 500_000;
const LEAST: u64 = 250_000;
const MOST: u64 = 4_000_000;

pub(super) struct Press {
    /// Structures with the part that each of them belongs to.
    waiting: Vec<(usize, Structure)>,
    scratch: u64,
    held: u64,
    shapes: u64,
    portion: Portion,
    /// Bytes of all structures before they were copied.
    pub loose: u64,
    pub largest_scratch: u64,
    pub ms: f64,
}

impl Press {
    pub fn new(beside: bool) -> Self {
        Self {
            waiting: vec![],
            scratch: 0,
            held: 0,
            shapes: 0,
            portion: if beside {
                Portion::new(FIRST, LEAST, MOST)
            } else {
                Portion::whole(u64::MAX / 4)
            },
            loose: 0,
            largest_scratch: 0,
            ms: 0.,
        }
    }

    /// Whether the batch has to go before it can take so many more.
    pub fn is_full_with(&self, more: u64) -> bool {
        !self.waiting.is_empty() && self.shapes + more > self.portion.now
    }

    /// Take a structure that can still be recorded in the current commands.
    /// Returns whether the batch is full with it.
    pub fn add(
        &mut self,
        g: &Arc<Gpu>,
        part: usize,
        shape: Vec<Geometry>,
        flags: Flags,
    ) -> Result<bool> {
        self.shapes += count(&shape);
        let s = Structure::new(g, Level::BOTTOM_LEVEL, shape, flags, &mut self.scratch)?;
        self.held += s.bytes;
        self.waiting.push((part, s));
        Ok(self.held >= BATCH || self.scratch >= BATCH)
    }

    /// Build what waits, then hand over a copy of each with its part. Leaves
    /// the stage with fresh commands.
    pub fn flush(
        &mut self,
        q: &mut Queue,
        stage: &mut Staging<'_>,
        mut place: impl FnMut(usize, Structure),
    ) -> Result<()> {
        if self.waiting.is_empty() {
            return Ok(());
        }
        let g = stage.g;
        let scratch = Scratch::new(g, self.scratch)?;
        for (_, s) in &self.waiting {
            s.record(stage.cmd, scratch.address, Mode::BUILD);
        }
        q.barrier(BUILD, BUILD, AS_WRITE, AS_READ);
        let raws: Vec<_> = self.waiting.iter().map(|(_, s)| s.raw).collect();
        let sizes = Sizes::ask(g, stage.cmd, &raws)?;
        q.stamp();
        let ms = q.finish(None)?.iter().sum::<f64>();
        self.portion.took(self.shapes, ms);
        self.ms += ms;
        self.loose += self.held;
        self.largest_scratch = self.largest_scratch.max(self.scratch);
        let sizes = sizes.read()?;
        drop(scratch);
        stage.uploads.clear();
        stage.cmd = q.begin()?;
        // The old ones go when the copies are done.
        let mut old = Vec::with_capacity(self.waiting.len());
        let mut copies = Vec::with_capacity(self.waiting.len());
        for ((part, mut s), size) in self.waiting.drain(..).zip(sizes) {
            copies.push((part, s.shrink(stage.cmd, size)?));
            old.push(s);
        }
        q.stamp();
        self.ms += q.finish(None)?.iter().sum::<f64>();
        drop(old);
        (self.held, self.scratch, self.shapes) = (0, 0, 0);
        for (part, s) in copies {
            place(part, s);
        }
        stage.cmd = q.begin()?;
        Ok(())
    }
}

pub(super) fn count(shape: &[Geometry]) -> u64 {
    shape.iter().map(|it| u64::from(it.count)).sum()
}

/// The question how much the structures take, on its way to the card.
pub(super) struct Sizes {
    g: Arc<Gpu>,
    pool: vk::QueryPool,
    count: usize,
}

impl Drop for Sizes {
    fn drop(&mut self) {
        unsafe { self.g.dev.destroy_query_pool(self.pool, None) }
    }
}

impl Sizes {
    pub fn ask(
        g: &Arc<Gpu>,
        cmd: vk::CommandBuffer,
        raws: &[vk::AccelerationStructureKHR],
    ) -> Result<Self> {
        let ty = vk::QueryType::ACCELERATION_STRUCTURE_COMPACTED_SIZE_KHR;
        let info = vk::QueryPoolCreateInfo::default()
            .query_type(ty)
            .query_count(raws.len() as u32);
        let pool = unsafe { g.dev.create_query_pool(&info, None)? };
        unsafe {
            g.dev.cmd_reset_query_pool(cmd, pool, 0, info.query_count);
            g.accel
                .cmd_write_acceleration_structures_properties(cmd, raws, ty, pool, 0);
        }
        Ok(Self {
            g: g.clone(),
            pool,
            count: raws.len(),
        })
    }

    /// After the fence of that question.
    pub fn read(self) -> Result<Vec<u64>> {
        let mut sizes = vec![0u64; self.count];
        let flags = vk::QueryResultFlags::TYPE_64 | vk::QueryResultFlags::WAIT;
        unsafe {
            (self.g.dev).get_query_pool_results(self.pool, 0, &mut sizes, flags)?;
        }
        ensure!(sizes.iter().all(|&s| s > 0), "a structure without a size");
        Ok(sizes)
    }
}
