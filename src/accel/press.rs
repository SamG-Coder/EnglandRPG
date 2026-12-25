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
/// Room for the structures of such a batch and for its scratch.
const BESIDE: [u64; 2] = [192 << 20, 64 << 20];
/// Structures that stand still share buffers of this size. A picture waits
/// each time that the card gives room or takes it back.
const YARD: u64 = 32 << 20;
/// Where a structure may begin.
const ALIGN: u64 = 256;

/// The shape of one that is not built yet.
struct Shape {
    part: usize,
    geometry: Vec<Geometry>,
    flags: Flags,
    size: vk::AccelerationStructureBuildSizesInfoKHR<'static>,
}

pub(super) struct Press {
    waiting: Vec<Shape>,
    scratch: u64,
    held: u64,
    shapes: u64,
    portion: Portion,
    /// Where each batch is built. The next one takes the same room.
    wide: Option<Berth>,
    room: Option<Scratch>,
    least: [u64; 2],
    /// The buffer that is filled at present, and how far.
    yard: Option<Berth>,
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
            wide: None,
            room: None,
            least: if beside { BESIDE } else { [0; 2] },
            yard: None,
            loose: 0,
            largest_scratch: 0,
            ms: 0.,
        }
    }

    /// Whether the batch has to go before it can take so many more.
    pub fn is_full_with(&self, more: u64) -> bool {
        !self.waiting.is_empty() && self.shapes + more > self.portion.now
    }

    /// Take the shape of a part. Returns whether the batch is full with it.
    pub fn add(
        &mut self,
        g: &Arc<Gpu>,
        part: usize,
        geometry: Vec<Geometry>,
        flags: Flags,
    ) -> bool {
        self.shapes += count(&geometry);
        let size = Structure::sizes(g, Level::BOTTOM_LEVEL, &geometry, flags);
        self.held += size.acceleration_structure_size.next_multiple_of(ALIGN);
        let scratch = size.build_scratch_size.max(size.update_scratch_size);
        self.scratch += scratch.next_multiple_of(g.scratch_alignment);
        self.waiting.push(Shape {
            part,
            geometry,
            flags,
            size,
        });
        self.held >= BATCH || self.scratch >= BATCH
    }

    /// Room for a copy of the true size.
    fn berth(&mut self, g: &Arc<Gpu>, flags: Flags, bytes: u64) -> Result<Berth> {
        // One that moves gets another structure sooner or later. The gap that
        // a small one leaves is worth less than all the calls.
        let most = if flags.contains(Flags::ALLOW_UPDATE) {
            YARD / 64
        } else {
            YARD / 4
        };
        if bytes > most {
            return Structure::berth(g, bytes);
        }
        let fits = |yard: &Berth| yard.1 + bytes <= YARD;
        if !self.yard.as_ref().is_some_and(fits) {
            self.yard = Some(Structure::berth(g, YARD)?);
        }
        let yard = self.yard.as_mut().context("a yard")?;
        let berth = yard.clone();
        yard.1 = (yard.1 + bytes).next_multiple_of(ALIGN);
        Ok(berth)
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
        if self.wide.as_ref().is_none_or(|w| w.0.size < self.held) {
            // The old room goes before the new one comes.
            self.wide = None;
            self.wide = Some(Structure::berth(g, self.held.max(self.least[0]))?);
        }
        if self.room.as_ref().is_none_or(|r| r.bytes < self.scratch) {
            self.room = None;
            self.room = Some(Scratch::new(g, self.scratch.max(self.least[1]))?);
        }
        let wide = &self.wide.as_ref().context("room for a batch")?.0;
        let scratch = self.room.as_ref().context("scratch for a batch")?.address;
        let (mut at, mut cursor) = (0, 0);
        let mut old = Vec::with_capacity(self.waiting.len());
        for it in self.waiting.drain(..) {
            let berth = (wide.clone(), at);
            at += (it.size.acceleration_structure_size).next_multiple_of(ALIGN);
            let level = Level::BOTTOM_LEVEL;
            let s = Structure::at(berth, level, it.geometry, it.flags, &it.size, &mut cursor)?;
            s.record(stage.cmd, scratch, Mode::BUILD);
            old.push((it.part, s));
        }
        q.barrier(BUILD, BUILD, AS_WRITE, AS_READ);
        let raws: Vec<_> = old.iter().map(|(_, s)| s.raw).collect();
        let sizes = Sizes::ask(g, stage.cmd, &raws)?;
        q.stamp();
        let ms = q.finish(None)?.iter().sum::<f64>();
        self.portion.took(self.shapes, ms);
        self.ms += ms;
        self.loose += old.iter().map(|(_, s)| s.bytes).sum::<u64>();
        self.largest_scratch = self.largest_scratch.max(self.scratch);
        let sizes = sizes.read()?;
        stage.uploads.clear();
        stage.cmd = q.begin()?;
        let mut copies = Vec::with_capacity(old.len());
        for ((part, s), size) in old.iter_mut().zip(sizes) {
            let berth = self.berth(g, s.flags, size)?;
            copies.push((*part, s.shrink(stage.cmd, size, berth)?));
        }
        q.stamp();
        self.ms += q.finish(None)?.iter().sum::<f64>();
        // The old ones go now that the copies are done.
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
