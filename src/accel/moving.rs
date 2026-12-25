//! Structures of what changes its shape: trees, skin, clothes and hair. They
//! too are built with room for the worst case and then copied to a place of
//! their true size (press.rs), because a refit needs no more than that. A new
//! build does. A part gets a full structure again when it comes into view or
//! when a wound has changed its faces, and it shrinks once nothing of that
//! kind has happened for a while. A part that does not show has none.
use super::*;
#[cfg(test)]
mod tests;

/// How many updates a new structure stays as it is. Wounds come in quick
/// succession, and each needs a full one.
const REST: u32 = 60;

pub(super) struct Moving {
    /// Room for the refits of all parts at once, and the place of each.
    refits: Scratch,
    slots: Slots,
    /// Room for the builds of this update.
    builds: Option<Scratch>,
    /// The shapes of parts that do not show.
    idle: Vec<Vec<Geometry>>,
    /// Hair that comes back, and in how many updates.
    pub late: Vec<(usize, u32)>,
    /// What went away with its owner, and how it stood in the scene.
    pub away: Vec<(usize, Instance)>,
    /// Parts with a full structure, and how long they keep it.
    full: Vec<(usize, u32)>,
    /// Sizes that some of these will have, asked for at the end of an update.
    asked: Option<(Vec<usize>, press::Sizes)>,
    /// What the last frame may still have been reading.
    retired: Vec<Structure>,
    done: Option<Scratch>,
}

/// What each part needs for a refit, side by side.
#[derive(Default)]
pub(super) struct Slots {
    at: Vec<u64>,
    bytes: u64,
}

impl Slots {
    pub fn add(&mut self, g: &Arc<Gpu>, part: usize, shape: &[Geometry]) {
        let sizes = Structure::sizes(g, Level::BOTTOM_LEVEL, shape, flags(shape));
        self.at.resize(part + 1, 0);
        self.at[part] = self.bytes;
        self.bytes += (sizes.update_scratch_size).next_multiple_of(g.scratch_alignment);
    }
}

/// A body or tree is refitted in every frame it moves. The driver makes a
/// structure asked to build fast much cheaper to refit, and rays cross it
/// almost as quickly.
pub(super) fn flags(shape: &[Geometry]) -> Flags {
    let flags = Flags::PREFER_FAST_BUILD | Flags::ALLOW_UPDATE | Flags::ALLOW_COMPACTION;
    // Threads take less room for it, and rays meet them all the same.
    if shape.iter().any(|g| g.threads.is_some()) {
        flags | Flags::LOW_MEMORY
    } else {
        flags
    }
}

impl Moving {
    /// `top` is what the scene structure needs. It takes its turn in the same
    /// room as the refits.
    pub fn new(g: &Arc<Gpu>, slots: Slots, idle: Vec<Vec<Geometry>>, top: u64) -> Result<Self> {
        Ok(Self {
            refits: Scratch::new(g, slots.bytes.max(top))?,
            slots,
            builds: None,
            idle,
            late: vec![],
            away: vec![],
            full: vec![],
            asked: None,
            retired: vec![],
            done: None,
        })
    }

    /// Whether something is left to do even while everybody holds still.
    pub fn busy(&self) -> bool {
        !self.late.is_empty() || !self.full.is_empty() || self.asked.is_some()
    }

    pub fn room(&self) -> u64 {
        self.refits.address
    }

    pub fn bytes(&self) -> u64 {
        self.refits.bytes
    }

    /// The last frame is over.
    pub fn clear(&mut self) {
        self.retired.clear();
        self.done = None;
    }
}

impl World {
    /// Get ready for the builds of this update. Returns whether any part has
    /// another structure now. The scene has to be built again after that.
    pub(super) fn unfold(&mut self, q: &Queue, sort: &[usize]) -> Result<bool> {
        let build = |i: &usize| self.poses[*i].blas != 0 && sort.contains(i);
        let build: Vec<_> = (0..self.bottom.len()).filter(build).collect();
        let mut renewed = self.shrink(q, &build)?;
        let mut room = 0;
        for &i in &build {
            if self.bottom[i].as_ref().is_some_and(Structure::shrunk) {
                self.appear(i)?;
                renewed = true;
            }
            let b = self.bottom[i].as_mut().context("no structure to build")?;
            b.scratch_offset = room;
            room += b.scratch_bytes;
            self.moving.full.retain(|f| f.0 != i);
            self.moving.full.push((i, REST));
        }
        let moving = &mut self.moving;
        if moving.builds.as_ref().map_or(0, |b| b.bytes) < room {
            moving.done = moving
                .builds
                .replace(Scratch::new(&self.vertices.gpu, room)?);
        } else if moving.full.is_empty() {
            moving.done = moving.builds.take();
        }
        Ok(renewed)
    }

    /// Give a part a full structure, in place of what it has.
    pub(super) fn appear(&mut self, i: usize) -> Result<()> {
        self.vanish(i);
        let mut shape = std::mem::take(&mut self.moving.idle[i]);
        let places = self.bodies.as_ref().map(|b| b.points(self.turn));
        let middles = self.hair.as_ref().map(|h| h.points(self.turn));
        shape.iter_mut().for_each(|g| g.follow(places, middles));
        let (g, flags) = (&self.vertices.gpu, flags(&shape));
        let new = Structure::new(g, Level::BOTTOM_LEVEL, shape, flags, &mut 0)?;
        self.place(i, new)
    }

    /// Take the structure from a part. Its shape waits until it comes back.
    pub(super) fn vanish(&mut self, i: usize) {
        if let Some(mut old) = self.bottom[i].take() {
            self.moving.idle[i] = std::mem::take(&mut old.geometry);
            self.moving.retired.push(old);
        }
        self.moving.full.retain(|f| f.0 != i);
    }

    /// Let everything that was drawn with one structure use another.
    fn place(&mut self, i: usize, new: Structure) -> Result<()> {
        let (old, address) = (self.poses[i].blas, new.address());
        self.poses[i].blas = address;
        if self.kinds[i] == Kind::Foliage {
            let planted = self.kinds.len();
            let copies = self.poses.iter_mut().enumerate().skip(planted);
            let copies = copies.filter(|(_, p)| p.blas == old);
            // The wind moves them on the card, so nothing else is written.
            let word = std::mem::offset_of!(Instance, blas);
            self.instances.patch(|write| {
                for (k, p) in copies {
                    p.blas = address;
                    write(
                        k * size_of::<Instance>() + word,
                        bytemuck::bytes_of(&address),
                    );
                }
            })?;
        }
        self.moving.retired.extend(self.bottom[i].replace(new));
        Ok(())
    }

    /// Copy those that have rested to a place of their true size, unless they
    /// are built again anyway.
    fn shrink(&mut self, q: &Queue, build: &[usize]) -> Result<bool> {
        let Some((parts, sizes)) = self.moving.asked.take() else {
            return Ok(false);
        };
        let mut shrunk = false;
        for (i, size) in parts.into_iter().zip(sizes.read()?) {
            // Meanwhile it may have gone, or been built again.
            let rested = self.moving.full.iter().position(|f| *f == (i, 0));
            let (Some(k), false) = (rested, build.contains(&i)) else {
                continue;
            };
            self.moving.full.swap_remove(k);
            let old = self.bottom[i].as_mut().context("no structure to shrink")?;
            let berth = Structure::berth(&self.vertices.gpu, size)?;
            let new = old.shrink(q.cmd, size, berth)?;
            self.place(i, new)?;
            shrunk = true;
        }
        if shrunk {
            q.barrier(BUILD, BUILD, AS_WRITE, AS_READ | AS_WRITE);
        }
        Ok(shrunk)
    }

    /// All builds and refits of this update are recorded. Ask how small the
    /// structures can be that have rested for long enough.
    pub(super) fn rest(&mut self, q: &Queue) -> Result<()> {
        let moving = &mut self.moving;
        for (_, left) in &mut moving.full {
            *left = left.saturating_sub(1);
        }
        let rested = moving.full.iter().filter(|f| f.1 == 0).map(|f| f.0);
        let rested: Vec<_> = rested.collect();
        if moving.asked.is_some() || rested.is_empty() {
            return Ok(());
        }
        let raw = |&i: &usize| self.bottom[i].as_ref().map(|b| b.raw);
        let raws: Option<Vec<_>> = rested.iter().map(raw).collect();
        let raws = raws.context("no structure to shrink")?;
        q.barrier(BUILD, BUILD, AS_WRITE, AS_READ);
        let sizes = press::Sizes::ask(&self.vertices.gpu, q.cmd, &raws)?;
        moving.asked = Some((rested, sizes));
        Ok(())
    }

    /// Close some parts over their new vertices. Those in `sort` start afresh.
    pub(super) fn refit(&mut self, q: &Queue, sort: &[usize], part: impl Fn(&Self, usize) -> bool) {
        let mut count = 0;
        for i in (0..self.bottom.len()).filter(|&i| part(self, i)) {
            let afresh = sort.contains(&i);
            let mode = if afresh { Mode::BUILD } else { Mode::UPDATE };
            self.close(q.cmd, i, mode);
            count += 1;
        }
        self.updates[0] += count;
    }

    pub(super) fn close(&self, cmd: vk::CommandBuffer, i: usize, mode: Mode) {
        let b = self.bottom[i]
            .as_ref()
            .expect("no structure for a part that shows");
        if mode == Mode::BUILD {
            let room = self.moving.builds.as_ref().expect("no room for a build");
            b.record(cmd, room.address, mode);
        } else {
            b.record_at(cmd, self.moving.room() + self.moving.slots.at[i], mode);
        }
    }
}
