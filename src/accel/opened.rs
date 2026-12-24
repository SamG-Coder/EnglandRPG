//! Structures of opened bodies. The first wound of a layer builds one, each
//! further wound replaces it, and a frame without either costs nothing.
use super::*;
use crate::people::Spare;
use articulate::{Edit, Places};

#[derive(Default)]
struct Slot {
    /// Corners as the shared list numbers them. Hidden faces stay as zeros,
    /// because a primitive's number is its place in that list.
    words: Vec<u32>,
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
}

impl Openings {
    pub fn shapes(&mut self) -> impl Iterator<Item = &mut Structure> {
        self.slots.iter_mut().filter_map(|s| s.built.as_mut())
    }

    /// Men whose loose parts all came to rest since the last refit.
    pub fn landed(&mut self, falling: Crew, changed: Crew) -> Crew {
        let done = self.falling & !falling & changed;
        self.falling = (self.falling | falling) & !done;
        done
    }
}

/// Where the faces of each part begin, and who has room for wounds.
pub(super) struct Layout {
    pub rooms: Vec<Spare>,
    pub first: Vec<u32>,
}

impl Layout {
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
        let number = |ids: &[u32; 3]| ids.map(|id| bodies.own(&(id..id)).start);
        self.openings
            .slots
            .resize_with(self.kinds.len() - base, Slot::default);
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
            // Whoever had the room before has left nothing in it.
            let last = self.owners[spare.parts.start];
            if last != edit.actor {
                self.skin[last].leave(edit.room);
                self.owners[spare.parts.clone()].fill(edit.actor);
            }
            changes.actors |= 1 << edit.actor;
            if edit.reset {
                for part in spare.parts.clone() {
                    self.openings.slots[part - base].words.clear();
                    touched.push(part);
                }
            }
            let places = Places {
                bodies,
                hair: self.hair.as_ref(),
            };
            self.skin[edit.actor].open(&mut stage, spare, places, edit)?;
            let mut whole = vec![];
            let mut runs = vec![];
            for (part, first, faces) in &edit.faces {
                ensure!(spare.parts.contains(part), "opened surface without a part");
                let words = &mut self.openings.slots[part - base].words;
                let start = 3 * *first as usize;
                words.resize(words.len().max(start + 3 * faces.len()), 0);
                let at = self.faces.place(self.layout.first[*part] + first)?;
                runs.push((12 * whole.len() as u64, at, 12 * faces.len() as u64));
                let from = whole.len();
                whole.extend(faces.iter().map(number));
                let new = whole[from..].as_flattened();
                words[start..start + new.len()].copy_from_slice(new);
                touched.push(*part);
            }
            stage.scatter_runs(&whole, &runs, &self.faces.buffer)?;
            let mut own = vec![];
            let mut offsets = vec![];
            let mut torn = 0;
            for (part, face, ids) in &edit.replaced {
                let (part, face, ids) = (*part, *face, number(ids));
                if part >= base {
                    let words = &mut self.openings.slots[part - base].words;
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
        let mut bytes = 0;
        for part in touched {
            let slot = &mut self.openings.slots[part - base];
            self.openings
                .retired
                .push((slot.built.take(), slot.input.take(), None));
            let pose = &mut self.poses[part];
            pose.blas = 0;
            pose.triangle_and_mask &= 0x00ff_ffff;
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
            let pose = &mut self.poses[base + i];
            pose.blas = built.address();
            pose.triangle_and_mask |= 0x8000_0000;
            slot.built = Some(built);
        }
        if bytes != 0 {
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
