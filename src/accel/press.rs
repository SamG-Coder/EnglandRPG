//! Structures of everything that stands still. The driver reserves room for
//! the worst case before it has seen a triangle. Once a structure is built,
//! the card knows how much it takes, and a copy of just that size holds the
//! same tree. A few of them wait for their copies at a time, so loading needs
//! less room as well.
use super::*;

/// The most that waits for its copies, in bytes of structures or of scratch.
/// A single structure may be larger. It then waits alone.
const BATCH: u64 = 512 << 20;

#[derive(Default)]
pub(super) struct Press {
    /// Structures with the part that each of them belongs to.
    waiting: Vec<(usize, Structure)>,
    scratch: u64,
    held: u64,
    /// Bytes of all structures before they were copied.
    pub loose: u64,
    pub largest_scratch: u64,
    pub ms: f64,
}

impl Press {
    /// Take a structure that can still be recorded in the current commands.
    /// Returns whether the batch is full with it.
    pub fn add(&mut self, g: &Rc<Gpu>, part: usize, shape: Vec<Geometry>) -> Result<bool> {
        let flags = Flags::PREFER_FAST_TRACE | Flags::ALLOW_COMPACTION;
        let level = Level::BOTTOM_LEVEL;
        let s = Structure::with(g, level, shape, flags, &mut self.scratch)?;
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
        let sizes = Sizes::ask(g, stage.cmd, &self.waiting)?;
        q.stamp();
        self.ms += q.finish(None)?.iter().sum::<f64>();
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
            let (backing, raw) = Structure::room(g, s.level, size)?;
            let info = vk::CopyAccelerationStructureInfoKHR::default()
                .src(s.raw)
                .dst(raw)
                .mode(vk::CopyAccelerationStructureModeKHR::COMPACT);
            unsafe { g.accel.cmd_copy_acceleration_structure(stage.cmd, &info) };
            copies.push((
                part,
                Structure {
                    raw,
                    backing,
                    geometry: std::mem::take(&mut s.geometry),
                    level: s.level,
                    flags: s.flags,
                    bytes: size,
                    scratch_offset: 0,
                    scratch_bytes: 0,
                },
            ));
            old.push(s);
        }
        q.stamp();
        self.ms += q.finish(None)?.iter().sum::<f64>();
        drop(old);
        (self.held, self.scratch) = (0, 0);
        for (part, s) in copies {
            place(part, s);
        }
        stage.cmd = q.begin()?;
        Ok(())
    }
}

/// The question how much the structures take, on its way to the card.
struct Sizes<'a> {
    g: &'a Rc<Gpu>,
    pool: vk::QueryPool,
    count: usize,
}

impl Drop for Sizes<'_> {
    fn drop(&mut self) {
        unsafe { self.g.dev.destroy_query_pool(self.pool, None) }
    }
}

impl<'a> Sizes<'a> {
    fn ask(g: &'a Rc<Gpu>, cmd: vk::CommandBuffer, of: &[(usize, Structure)]) -> Result<Self> {
        let ty = vk::QueryType::ACCELERATION_STRUCTURE_COMPACTED_SIZE_KHR;
        let raws: Vec<_> = of.iter().map(|(_, s)| s.raw).collect();
        let info = vk::QueryPoolCreateInfo::default()
            .query_type(ty)
            .query_count(raws.len() as u32);
        let pool = unsafe { g.dev.create_query_pool(&info, None)? };
        unsafe {
            g.dev.cmd_reset_query_pool(cmd, pool, 0, info.query_count);
            g.accel
                .cmd_write_acceleration_structures_properties(cmd, &raws, ty, pool, 0);
        }
        Ok(Self {
            g,
            pool,
            count: raws.len(),
        })
    }

    /// After the fence of that question.
    fn read(self) -> Result<Vec<u64>> {
        let mut sizes = vec![0u64; self.count];
        let flags = vk::QueryResultFlags::TYPE_64 | vk::QueryResultFlags::WAIT;
        unsafe {
            (self.g.dev).get_query_pool_results(self.pool, 0, &mut sizes, flags)?;
        }
        ensure!(sizes.iter().all(|&s| s > 0), "a structure without a size");
        Ok(sizes)
    }
}
