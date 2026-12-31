//! Structures of opened bodies. The first wound of a layer builds one, each
//! further wound replaces it, and a frame without either costs nothing.
use super::*;
use crate::{people::Spare, scene::spare::PAGE};
use articulate::{Edit, Places, Ties};
use std::ops::Range;

#[derive(Default)]
struct Slot {
    /// Corners as the shared list numbers them. Hidden faces stay as zeros,
    /// because a primitive's number is its place in that list.
    words: Vec<u32>,
    /// The same with the hidden ones, as they lie in that list.
    whole: Vec<u32>,
    /// Bytes of it that are not there yet.
    fresh: Vec<Range<usize>>,
    input: Option<Buffer>,
    built: Option<Structure>,
}

#[derive(Default)]
pub(super) struct Openings {
    slots: Vec<Slot>,
    scratch: Option<Scratch>,
    /// Structures and buffers the last frame may still have been reading.
    retired: Vec<(Option<Structure>, Option<Buffer>, Option<Scratch>)>,
    uploads: Vec<Buffer>,
    /// The wearers' own parts that have lost faces, and who has a loose part
    /// that is still falling.
    pub cut: Vec<usize>,
    falling: Crew,
    ties: Option<Arc<Ties>>,
    /// Parts whose faces begin elsewhere now.
    moved: Vec<(usize, u32)>,
}

impl Slot {
    fn clear(&mut self) {
        self.words.clear();
        self.whole.clear();
        self.fresh.clear();
    }

    fn put(&mut self, face: u32, new: &[u32]) {
        let at = 3 * face as usize..3 * face as usize + new.len();
        for list in [&mut self.words, &mut self.whole] {
            list.resize(list.len().max(at.end), 0);
            list[at.clone()].copy_from_slice(new);
        }
        self.fresh.push(at);
    }

    /// What the shared list lacks, or all of it after a move, each word once.
    fn waits(&mut self, moved: bool) -> Vec<Range<usize>> {
        let mut fresh = std::mem::take(&mut self.fresh);
        if moved {
            return std::iter::once(0..self.whole.len()).collect();
        }
        fresh.sort_unstable_by_key(|run| run.start);
        let mut runs: Vec<Range<usize>> = vec![];
        for run in fresh {
            match runs.last_mut() {
                Some(last) if run.start <= last.end => last.end = last.end.max(run.end),
                _ => runs.push(run),
            }
        }
        runs
    }
}

impl Openings {
    pub fn shapes(&mut self) -> impl Iterator<Item = &mut Structure> {
        self.slots.iter_mut().filter_map(|s| s.built.as_mut())
    }

    /// What a blade has laid open in this part.
    pub fn built(&self, slot: usize) -> Option<&Structure> {
        self.slots.get(slot)?.built.as_ref()
    }

    /// Men whose loose parts all came to rest since the last refit.
    pub fn landed(&mut self, falling: Crew, changed: Crew) -> Crew {
        let done = self.falling & !falling & changed;
        self.falling = (self.falling | falling) & !done;
        done
    }
}

/// Where the faces of each part begin, and who has what of the common store
/// for wounds (scene/spare.rs).
pub(super) struct Layout {
    rooms: Vec<Spare>,
    first: Vec<u32>,
    /// Its corners as people count theirs, the pages of them that are free,
    /// and everybody's own ones.
    corners: Range<u32>,
    free: Vec<u32>,
    pages: Vec<Vec<u32>>,
    /// Its faces, and how many of them each part has.
    faces: Range<u32>,
    space: Vec<u32>,
}

/// How corners are counted here that a wound of one man names.
pub(super) struct Numbers<'a> {
    bodies: &'a Bodies,
    /// What he calls the new ones, and where those lie.
    room: Range<u32>,
    pages: &'a [u32],
    pub corners: Range<u32>,
}

impl Numbers<'_> {
    fn one(&self, id: u32) -> u32 {
        let Some(new) = id.checked_sub(self.room.start) else {
            return self.bodies.own(&(id..id)).start;
        };
        let page = self.pages.get((new / PAGE) as usize);
        page.map_or(self.corners.start, |page| page + new % PAGE)
    }

    /// Corners that follow each other may lie on several pages.
    pub fn runs(&self, first: u32, count: u32) -> Vec<(u32, u32)> {
        if first < self.room.start {
            return vec![(self.one(first), count)];
        }
        let mut runs: Vec<(u32, u32)> = vec![];
        let (mut id, end) = (first, first + count);
        while id < end {
            let left = PAGE - (id - self.room.start) % PAGE;
            let count = left.min(end - id);
            let at = self.one(id);
            match runs.last_mut() {
                Some(run) if run.0 + run.1 == at => run.1 += count,
                _ => runs.push((at, count)),
            }
            id += count;
        }
        runs
    }

    /// The new ones of a wound, by their place among all that he has.
    pub fn latest(&self, first: u32, count: u32) -> Vec<(u32, u32)> {
        self.runs(self.room.start + first, count)
    }
}

impl Layout {
    pub fn new(s: &Scene, bodies: Option<&Bodies>) -> Self {
        let corners = bodies.map_or(0..0, |b| b.own(&s.store));
        let base = s.parts.iter().position(|p| p.spare);
        let spare = &s.parts[base.unwrap_or(s.parts.len())..];
        let faces = match (spare.first(), spare.last()) {
            (Some(a), Some(b)) => a.first..b.first + b.count,
            _ => 0..0,
        };
        let pages = corners.len() as u32 / PAGE;
        Self {
            rooms: s.rooms.clone(),
            first: s.parts.iter().map(|p| p.first).collect(),
            free: (0..pages).rev().map(|k| corners.start + k * PAGE).collect(),
            corners,
            pages: vec![vec![]; s.rooms.len()],
            faces,
            space: vec![0; spare.len()],
        }
    }

    /// He has so many new corners now, or none any more.
    fn hold(&mut self, room: usize, count: u32) -> Result<()> {
        let pages = &mut self.pages[room];
        if count == 0 {
            self.free.append(pages);
            self.free.sort_unstable_by(|a, b| b.cmp(a));
        }
        while (pages.len() as u32) < count.div_ceil(PAGE) {
            let page = self.free.pop();
            pages.push(page.context("no corners left for wounds")?);
        }
        Ok(())
    }

    fn numbers<'a>(&'a self, room: usize, bodies: &'a Bodies) -> Numbers<'a> {
        Numbers {
            bodies,
            room: self.rooms[room].vertices.clone(),
            pages: &self.pages[room],
            corners: self.corners.clone(),
        }
    }

    /// The first place in the store with so many faces free.
    fn gap(&self, want: u32) -> Option<u32> {
        let begins = &self.first[self.first.len() - self.space.len()..];
        let taken = begins.iter().zip(&self.space).filter(|it| *it.1 != 0);
        let mut taken: Vec<_> = taken.map(|(a, n)| (*a, a + n)).collect();
        taken.sort_unstable();
        taken.push((self.faces.end, self.faces.end));
        let mut at = self.faces.start;
        for (start, end) in taken {
            if start - at >= want {
                return Some(at);
            }
            at = end;
        }
        None
    }

    /// Make room for so many faces of each spare part. Returns the parts that
    /// lie elsewhere now, by their place among these.
    fn make_room(&mut self, need: &[u32]) -> Result<Vec<usize>> {
        let base = self.first.len() - self.space.len();
        for (space, need) in self.space.iter_mut().zip(need) {
            *space *= u32::from(*need != 0);
        }
        let mut moved = vec![];
        for (i, &need) in need.iter().enumerate() {
            if need <= self.space[i] {
                continue;
            }
            self.space[i] = 0;
            // The next wound shall find room as well.
            let more = (need + need / 2).next_multiple_of(PAGE);
            let found = [more, need].into_iter();
            let found = found
                .filter_map(|want| Some((self.gap(want)?, want)))
                .next();
            let Some((first, space)) = found else {
                moved.clear();
                break;
            };
            (self.first[base + i], self.space[i]) = (first, space);
            moved.push(i);
        }
        let fits = |(need, space): (&u32, &u32)| need <= space;
        if need.iter().zip(&self.space).all(fits) {
            return Ok(moved);
        }
        // There are only small gaps left, so everything moves together.
        let sum = need.iter().sum::<u32>();
        let spare = self.faces.len() as u32;
        let spare = spare.checked_sub(sum).context("no faces left for wounds")?;
        let some: Vec<_> = (0..need.len()).filter(|&i| need[i] != 0).collect();
        let mut at = self.faces.start;
        for &i in &some {
            self.first[base + i] = at;
            self.space[i] = need[i] + spare / some.len() as u32;
            at += self.space[i];
        }
        Ok(some)
    }

    /// Whoever wounds him counts all faces of a surface from its first part
    /// on. Those that lie deep under his clothes are in the next one.
    fn holds(&self, part: usize, place: u32) -> usize {
        let begins = self.first[part];
        let next = self.first.get(part + 1);
        part + usize::from(next.is_some_and(|next| (begins + 1..=place).contains(next)))
    }
}

pub(super) struct Changes {
    /// Actors with new geometry, and parts whose faces changed.
    pub actors: Crew,
    pub parts: Vec<usize>,
}

/// From, to and size in bytes.
pub(super) type Region = (u64, u64, u64);

impl Staging<'_> {
    pub fn place<T: Pod>(&mut self, data: &[T], to: &Buffer, offset: u64) -> Result<()> {
        if let Some(tray) = &mut self.tray {
            tray.carry(&[bytemuck::cast_slice(data)], to, offset)?;
            self.cmd = tray.commands();
            return Ok(());
        }
        self.scatter_runs(data, &[(0, offset, size_of_val(data) as u64)], to)
    }

    /// One element to each byte offset.
    pub fn scatter<T: Pod>(&mut self, data: &[T], offsets: &[u64], to: &Buffer) -> Result<()> {
        let each = size_of::<T>() as u64;
        let mut runs: Vec<Region> = Vec::new();
        for (i, &at) in offsets.iter().enumerate() {
            match runs.last_mut() {
                Some(run) if run.1 + run.2 == at => run.2 += each,
                _ => runs.push((i as u64 * each, at, each)),
            }
        }
        self.scatter_runs(data, &runs, to)
    }

    fn scatter_runs<T: Pod>(&mut self, data: &[T], runs: &[Region], to: &Buffer) -> Result<()> {
        self.share(data, [(runs, to)])
    }

    /// One upload for several buffers.
    pub fn share<T: Pod, const N: usize>(
        &mut self,
        data: &[T],
        parts: [(&[Region], &Buffer); N],
    ) -> Result<()> {
        if data.is_empty() {
            return Ok(());
        }
        let size = size_of_val(data) as u64;
        let src = Buffer::new(self.g, size, Usage::TRANSFER_SRC, true)?;
        src.write(data)?;
        for (runs, to) in parts.into_iter().filter(|p| !p.0.is_empty()) {
            ensure!(
                runs.iter().all(|r| r.1 + r.2 <= to.size),
                "write outside the spare range"
            );
            let region = |&(from, at, size): &Region| {
                vk::BufferCopy::default()
                    .src_offset(from)
                    .dst_offset(at)
                    .size(size)
            };
            let regions: Vec<_> = runs.iter().map(region).collect();
            unsafe {
                self.g
                    .dev
                    .cmd_copy_buffer(self.cmd, src.raw, to.raw, &regions)
            };
        }
        self.uploads.push(src);
        Ok(())
    }
}

impl World {
    /// Record every waiting edit. The previous frame has retired, so nothing
    /// is reading what these replace.
    pub(super) fn open(&mut self, q: &Queue, edits: Vec<Edit>) -> Result<Changes> {
        self.openings.retired.clear();
        self.openings.uploads.clear();
        let mut changes = Changes {
            actors: 0,
            parts: vec![],
        };
        if edits.is_empty() {
            return Ok(changes);
        }
        let g = self.vertices.gpu.clone();
        let mut stage = Staging::new(&g, q.cmd);
        let base = self.bottom.len();
        let bodies = self.bodies.as_ref().context("nobody to open")?;
        let slots = &mut self.openings.slots;
        slots.resize_with(self.kinds.len() - base, Slot::default);
        if self.openings.ties.is_none() {
            let ties = Ties::new(&g, self.layout.corners.len() as u32)?;
            self.openings.ties = Some(Arc::new(ties));
        }
        let ties = self.openings.ties.as_ref().expect("made above");
        // Later writes to one place must land after earlier ones.
        let order = |q: &Queue| {
            let write = Access::TRANSFER_WRITE;
            q.barrier(Stage::TRANSFER, Stage::TRANSFER, write, write);
        };
        let mut touched = vec![];
        for (n, edit) in edits.iter().enumerate() {
            if n != 0 {
                order(q);
            }
            let spare = self.layout.rooms.get(edit.room);
            let spare = spare.context("no room to open this body")?;
            let parts = spare.parts.clone();
            changes.actors |= 1 << edit.actor;
            if edit.reset {
                self.layout.hold(edit.room, 0)?;
                for part in parts.clone() {
                    slots[part - base].clear();
                    touched.push(part);
                }
            }
            if !edit.vertices.is_empty() {
                let count = edit.first + edit.vertices.len() as u32;
                self.layout.hold(edit.room, count)?;
            }
            let numbers = self.layout.numbers(edit.room, bodies);
            let places = Places {
                bodies,
                hair: self.hair.as_ref(),
                numbers: &numbers,
                ties,
            };
            self.skin[edit.actor].open(&mut stage, places, edit)?;
            let number = |ids: &[u32; 3]| ids.map(|id| numbers.one(id));
            for (part, first, faces) in &edit.faces {
                ensure!(parts.contains(part), "opened surface without a part");
                let faces: Vec<_> = faces.iter().map(number).collect();
                slots[part - base].put(*first, faces.as_flattened());
                touched.push(*part);
            }
            let mut own = vec![];
            let mut offsets = vec![];
            let mut torn = 0;
            for (part, face, ids) in &edit.replaced {
                let (part, face, ids) = (*part, *face, number(ids));
                if part >= base {
                    let words = &mut slots[part - base].words;
                    words[3 * face as usize..][..3].copy_from_slice(&ids);
                    touched.push(part);
                } else {
                    let place = self.layout.first[part] + face;
                    own.push(ids);
                    offsets.push(self.faces.place(place)?);
                    let part = self.layout.holds(part, place);
                    torn |= self.wear[part].item;
                    if changes.parts.last() != Some(&part) {
                        changes.parts.push(part);
                    }
                }
            }
            stage.scatter(&own, &offsets, &self.faces.buffer)?;
            if !edit.reset {
                self.skin[edit.actor].tear(torn);
            }
        }
        changes.parts.sort_unstable();
        changes.parts.dedup();
        self.openings.cut.extend(&changes.parts);
        self.openings.cut.sort_unstable();
        self.openings.cut.dedup();
        touched.sort_unstable();
        touched.dedup();
        let need: Vec<_> = slots.iter().map(|s| s.whole.len() as u32 / 3).collect();
        let moved = self.layout.make_room(&need)?;
        for &i in &moved {
            let first = self.layout.first[base + i];
            let word = &mut self.poses[base + i].triangle_and_mask;
            *word = *word & RAYS | first.min(FIRST);
            self.openings.moved.push((base + i, first));
        }
        for (i, slot) in slots.iter_mut().enumerate() {
            let runs = slot.waits(moved.contains(&i));
            let runs = runs.iter().filter(|run| !run.is_empty()).map(|run| {
                let face = self.layout.first[base + i] + run.start as u32 / 3;
                let size = 4 * run.len() as u64;
                Ok((4 * run.start as u64, self.faces.place(face)?, size))
            });
            let runs = runs.collect::<Result<Vec<_>>>()?;
            if !runs.is_empty() {
                stage.scatter_runs(&slot.whole, &runs, &self.faces.buffer)?;
            }
        }
        let mut bytes = 0;
        for part in touched {
            let slot = &mut self.openings.slots[part - base];
            self.openings
                .retired
                .push((slot.built.take(), slot.input.take(), None));
            let pose = &mut self.poses[part];
            pose.blas = 0;
            pose.triangle_and_mask &= FIRST;
            if slot.words.is_empty() {
                continue;
            }
            let usage = Usage::SHADER_DEVICE_ADDRESS
                | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR;
            slot.input = Some(stage.upload(&slot.words, usage)?);
        }
        for (i, slot) in self.openings.slots.iter_mut().enumerate() {
            let Some(input) = &slot.input else { continue };
            if let Some(built) = &mut slot.built {
                // Keep its place in the shared scratch, which may move.
                built.scratch_offset = bytes;
                bytes += built.scratch_bytes;
                continue;
            }
            let triangles = bodies.triangles(input.address());
            let raw = vk::AccelerationStructureGeometryKHR::default()
                .geometry_type(vk::GeometryTypeKHR::TRIANGLES)
                .flags(vk::GeometryFlagsKHR::OPAQUE)
                .geometry(vk::AccelerationStructureGeometryDataKHR { triangles });
            let count = slot.words.len() as u32 / 3;
            let mut shape = Geometry {
                raw,
                mask: None,
                threads: None,
                body: true,
                count,
            };
            shape.follow(Some(bodies.points(self.turn)), None);
            let (shape, level) = (vec![shape], Level::BOTTOM_LEVEL);
            let flags = moving::flags(&shape);
            let built = Structure::new(&g, level, shape, flags, &mut bytes)?;
            // A late cut in somebody who is away shows once he is back.
            let owner = self.owners[base + i];
            let away = (self.moving.away.iter()).any(|it| self.owners[it.0] == owner);
            if !away {
                built.shows(&mut self.poses[base + i]);
            }
            slot.built = Some(built);
        }
        let room = self.openings.scratch.as_ref().map_or(0, |s| s.bytes);
        if bytes > room {
            let old = self.openings.scratch.replace(Scratch::new(&g, bytes)?);
            self.openings.retired.push((None, None, old));
        }
        self.openings.uploads = stage.uploads;
        q.barrier(
            Stage::TRANSFER,
            BUILD | COMPUTE,
            Access::TRANSFER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
        self.instances
            .write_prefix(&self.poses[..self.kinds.len()])?;
        Ok(changes)
    }

    /// Parts whose faces begin elsewhere since this was asked last, each with
    /// its first face.
    pub fn moved(&mut self) -> Vec<(usize, u32)> {
        std::mem::take(&mut self.openings.moved)
    }

    /// Refit the new surfaces of every wearer that moved, or build them.
    pub(super) fn refit_openings(&self, q: &Queue, moved: Crew, new: Crew, mode: Mode) {
        let Some(scratch) = &self.openings.scratch else {
            return;
        };
        for (slot, owner) in self
            .openings
            .slots
            .iter()
            .zip(&self.owners[self.bottom.len()..])
        {
            if let Some(built) = &slot.built
                && (moved | new) & (1 << owner) != 0
            {
                let mode = if new & (1 << owner) != 0 {
                    Mode::BUILD
                } else {
                    mode
                };
                built.record(q.cmd, scratch.address, mode);
            }
        }
    }
}
