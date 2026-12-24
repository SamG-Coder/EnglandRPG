//! Device residency for immutable vertices. All addresses in the scene,
//! including those returned by a secondary ray, stay in source order.
//! A miss reads the identical host record. Only complete blocks may move.
use crate::{accel::Corner, scene::Scene};
use anyhow::{Context, Result, ensure};
use glam::{Vec3, Vec4};
use std::cmp::Reverse;

#[cfg(test)]
mod tests;

pub(super) const BLOCK_VERTICES: u32 = crate::accel::STREAM_BLOCK_VERTICES;
pub(super) const BLOCK_BYTES: u64 = BLOCK_VERTICES as u64 * size_of::<Corner>() as u64;
pub(super) const HOST: u32 = u32::MAX;
const _: () = assert!(BLOCK_BYTES == 36 << 10);
const MIN_DEMAND: u8 = 2;
const PROTECTED_FRAMES: u8 = 0b11;

/// Bytes relative to the immutable host slab and the device cache respectively.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct CopyRun {
    pub(super) src_offset: u64,
    pub(super) dst_offset: u64,
    pub(super) size: u64,
}

#[derive(Default)]
struct Stats {
    initial: u32,
    frames: u64,
    requests: u64,
    misses: u64,
    uploads: u64,
    evictions: u64,
}

/// One feedback bit per logical block. The last eight observations distinguish
/// sustained demand from occasional secondary rays and one-frame disocclusions.
pub(super) struct Plan {
    slots: u32,
    budget: u32,
    resident: u32,
    mapping: Vec<u32>,
    recent: Vec<u8>,
    copies: Vec<CopyRun>,
    requests: Vec<(Reverse<u8>, u32)>,
    victims: Vec<(u8, u32)>,
    stats: Stats,
}

impl Plan {
    pub(super) fn new(
        streamable_vertices: usize,
        capacity_blocks: u32,
        uploads_per_frame: u32,
    ) -> Result<Self> {
        let blocks = u32::try_from(streamable_vertices)? / BLOCK_VERTICES;
        let slots = capacity_blocks.min(blocks);
        let budget = uploads_per_frame.min(slots);
        ensure!(budget > 0, "empty vertex cache or upload budget");
        Ok(Self {
            slots,
            budget,
            resident: 0,
            mapping: vec![HOST; blocks as usize],
            recent: vec![0; blocks as usize],
            copies: Vec::with_capacity(slots as usize),
            requests: Vec::with_capacity(blocks as usize),
            victims: Vec::with_capacity(slots as usize),
            stats: Stats::default(),
        })
    }

    pub(super) fn prefix_vertices(&self) -> u32 {
        self.mapping.len() as u32 * BLOCK_VERTICES
    }

    pub(super) fn slots(&self) -> u32 {
        self.slots
    }

    /// Each entry is a zero-based device slot or HOST.
    pub(super) fn mapping(&self) -> &[u32] {
        &self.mapping
    }

    pub(super) fn feedback_words(&self) -> usize {
        self.mapping.len().div_ceil(32)
    }

    pub(super) fn copies(&self) -> &[CopyRun] {
        &self.copies
    }

    /// Upload the new mapping together with these copies before shading.
    pub(super) fn dirty(&self) -> bool {
        !self.copies.is_empty()
    }

    /// The initial upload can fill the cache. Coalesce adjacent source
    /// blocks even when distance priority lists them in a different order.
    pub(super) fn prime(&mut self, priority: &[u32]) -> Result<()> {
        ensure!(
            self.stats.frames == 0 && self.resident == 0,
            "cache already in use"
        );
        ensure!(
            priority.iter().all(|&b| (b as usize) < self.mapping.len()),
            "invalid prefetch block"
        );
        for &block in priority {
            let slot = &mut self.mapping[block as usize];
            if *slot == HOST {
                *slot = 0;
                self.requests.push((Reverse(0), block));
                if self.requests.len() == self.slots as usize {
                    break;
                }
            }
        }
        self.requests.sort_unstable();
        for i in 0..self.requests.len() {
            self.install(self.requests[i].1, i as u32);
        }
        self.resident = self.requests.len() as u32;
        self.stats.initial = self.resident;
        Ok(())
    }

    fn install(&mut self, block: u32, slot: u32) {
        self.mapping[block as usize] = slot;
        let src_offset = u64::from(block) * BLOCK_BYTES;
        let dst_offset = u64::from(slot) * BLOCK_BYTES;
        if let Some(last) = self.copies.last_mut()
            && last.src_offset + last.size == src_offset
            && last.dst_offset + last.size == dst_offset
        {
            last.size += BLOCK_BYTES;
        } else {
            self.copies.push(CopyRun {
                src_offset,
                dst_offset,
                size: BLOCK_BYTES,
            });
        }
    }

    /// Called after retirement of the frame that wrote the bitset. Spare
    /// slots are immediately useful. At capacity a promotion needs repeated
    /// demand and a less popular victim unseen for two consecutive frames.
    pub(super) fn advance(&mut self, feedback: &[u32]) -> Result<()> {
        ensure!(
            feedback.len() == self.feedback_words(),
            "invalid vertex feedback size"
        );
        self.copies.clear();
        self.requests.clear();
        self.stats.frames += 1;
        for (id, history) in self.recent.iter_mut().enumerate() {
            let bit = ((feedback[id / 32] >> (id % 32)) & 1) as u8;
            *history = (*history << 1) | bit;
            if bit != 0 {
                self.stats.requests += 1;
                if self.mapping[id] == HOST {
                    self.stats.misses += 1;
                    // Most frequent first, source index breaks ties.
                    self.requests
                        .push((Reverse(history.count_ones() as u8), id as u32));
                }
            }
        }
        let free = (self.slots - self.resident) as usize;
        let limit = self.requests.len().min(self.budget as usize);
        if limit == 0 {
            return Ok(());
        }
        retain_best(&mut self.requests, limit);
        self.victims.clear();
        if let Some(&(Reverse(hits), _)) = self.requests.get(free)
            && hits >= MIN_DEMAND
        {
            for (id, &history) in self.recent.iter().enumerate() {
                if history & PROTECTED_FRAMES == 0 && self.mapping[id] != HOST {
                    self.victims.push((history.count_ones() as u8, id as u32));
                }
            }
            retain_best(&mut self.victims, limit - free);
        }
        for i in 0..limit {
            let (Reverse(hits), block) = self.requests[i];
            let slot = if i < free {
                self.resident += 1;
                self.resident - 1
            } else {
                let Some(&(score, victim)) = self.victims.get(i - free) else {
                    break;
                };
                if hits < MIN_DEMAND || hits <= score {
                    break;
                }
                self.stats.evictions += 1;
                std::mem::replace(&mut self.mapping[victim as usize], HOST)
            };
            self.install(block, slot);
            self.stats.uploads += 1;
        }
        Ok(())
    }

    pub(super) fn report(&self) -> serde_json::Value {
        // Requests count distinct blocks per feedback frame, not ray hits.
        serde_json::json!({
            "block_bytes": BLOCK_BYTES,
            "source_blocks": self.mapping.len(),
            "source_bytes": self.mapping.len() as u64 * BLOCK_BYTES,
            "slots": self.slots(),
            "resident_blocks": self.resident,
            "device_cache_bytes": u64::from(self.slots) * BLOCK_BYTES,
            "mapping_bytes": size_of_val(self.mapping()),
            "feedback_bytes": self.feedback_words() * size_of::<u32>(),
            "uploads_per_frame": self.budget,
            "initial_blocks": self.stats.initial,
            "feedback_frames": self.stats.frames,
            "requested_blocks": self.stats.requests,
            "missed_blocks": self.stats.misses,
            "uploaded_blocks": self.stats.uploads,
            "streamed_bytes": self.stats.uploads * BLOCK_BYTES,
            "evicted_blocks": self.stats.evictions,
        })
    }
}

/// Bound the sorted portion to the copy budget, even at a full camera cut.
fn retain_best<T: Ord>(items: &mut Vec<T>, count: usize) {
    if items.len() > count {
        items.select_nth_unstable(count);
        items.truncate(count);
    }
    items.sort_unstable();
}

/// Rank blocks directly from the restored slab. A MeshMerge page can scatter
/// into many blocks and boundary vertices may recur across pages. Computing
/// per-block bounds here avoids a second pass over the packed file.
pub(super) fn prefetch(scene: &Scene, eye: Vec3, prefix_vertices: u32) -> Result<Vec<u32>> {
    ensure!(
        eye.is_finite()
            && prefix_vertices.is_multiple_of(BLOCK_VERTICES)
            && prefix_vertices as usize <= scene.vertices.len(),
        "invalid vertex prefetch range"
    );
    let mut shared = vec![false; (prefix_vertices / BLOCK_VERTICES) as usize];
    // A local prototype can shade rays anywhere in the scene. Ignore its
    // distance from local zero, and visit each prototype only once.
    if let Some(site) = &scene.site {
        let mut seen = vec![false; scene.parts.len()];
        for p in &site.instances {
            let id = p.prototype;
            let part = scene.parts.get(id).context("invalid prefetch prototype")?;
            if std::mem::replace(&mut seen[id], true) {
                continue;
            }
            let start = 3 * part.first as usize;
            let end = start + 3 * part.count as usize;
            for &v in scene
                .indices
                .get(start..end)
                .context("invalid prototype range")?
            {
                if v < prefix_vertices {
                    shared[(v / BLOCK_VERTICES) as usize] = true;
                }
            }
        }
    }
    let mut rank = Vec::with_capacity(shared.len());
    for (id, block) in scene.vertices[..prefix_vertices as usize]
        .chunks_exact(BLOCK_VERTICES as usize)
        .enumerate()
    {
        if shared[id] {
            rank.push((false, 0, id as u32));
            continue;
        }
        let mut lo = Vec4::splat(f32::INFINITY);
        let mut hi = Vec4::splat(f32::NEG_INFINITY);
        for vertex in block {
            lo = lo.min(vertex.position);
            hi = hi.max(vertex.position);
        }
        let distance = eye.distance_squared(eye.clamp(lo.truncate(), hi.truncate()));
        // Nonnegative float distances sort in the same order as their bits.
        rank.push((true, distance.to_bits(), id as u32));
    }
    rank.sort_unstable();
    Ok(rank.into_iter().map(|(_, _, id)| id).collect())
}
