//! Exact ray-hit attributes for scenes larger than the selected device cache.
//!
//! The acceleration structures and all animated positions are always resident.
//! A page table maps each immutable block to one of two identical records,
//! either in a device slot or in coherent backing memory. A missing block
//! costs bandwidth, never a missed hit or a different shading surface.
use super::residency::{BLOCK_BYTES, BLOCK_VERTICES, HOST, Plan, prefetch};
use crate::{
    accel::{Corner, Kinds, World},
    gpu::{Buffer, Gpu, Queue, Usage},
    scene::{Scene, Vertex},
};
use anyhow::{Result, ensure};
use ash::vk::{self, AccessFlags as Access, PipelineStageFlags as Stage};
use bytemuck::Zeroable;
use glam::UVec4;
use std::sync::Arc;

const MIB: u64 = 1 << 20;
const FRAME_BUDGET: u64 = 4 * MIB;
const ADDRESSABLE: Usage = Usage::SHADER_DEVICE_ADDRESS;

pub(super) struct Cache {
    plan: Plan,
    backing: Buffer,
    slots: Buffer,
    addresses: Buffer,
    demand: Buffer,
    readback: Buffer,
    issued: bool,
    pointers: Vec<u64>,
    copies: Vec<vk::BufferCopy>,
}

impl Cache {
    pub(super) fn new(
        g: &Arc<Gpu>,
        q: &mut Queue,
        scene: &Scene,
        threads: bool,
        limit_mib: u32,
    ) -> Result<Option<Self>> {
        // With several Full characters the combined vertex slab can cross
        // the signed byte range. The immutable split retains exact geometry.
        let max = g.max_storage.min(i32::MAX as u64);
        let threads = scene.hair.as_ref().filter(|_| threads);
        let vertices = scene.surfaces(threads);
        let bytes = |v: &[Vertex]| (v.len() * size_of::<Corner>()) as u64;
        let split = bytes(vertices) > max;
        if limit_mib == 0 && !split {
            return Ok(None);
        }
        let limit_mib = if split && limit_mib == 0 {
            768
        } else {
            limit_mib
        };
        let limit = World::stream_limit(scene, threads);
        let mut capacity = u32::try_from(u64::from(limit_mib) * MIB / BLOCK_BYTES)?;
        if split {
            capacity = capacity.min((limit / BLOCK_VERTICES as usize).saturating_sub(1) as u32);
            ensure!(
                capacity > 0 && bytes(&vertices[limit - limit % BLOCK_VERTICES as usize..]) <= max,
                "dynamic surfaces cannot fit a single storage buffer"
            );
        }
        // When the entire prefix fits, the normal direct buffer is cheaper.
        if limit / BLOCK_VERTICES as usize <= capacity as usize {
            return Ok(None);
        }
        let mut plan = Plan::new(limit, capacity, (FRAME_BUDGET / BLOCK_BYTES) as u32)?;
        plan.prime(&prefetch(scene, scene.camera.eye, plan.prefix_vertices())?)?;
        let count = plan.mapping().len();
        let source = &vertices[..plan.prefix_vertices() as usize];
        let backing = Buffer::new(g, bytes(source), ADDRESSABLE | Usage::TRANSFER_SRC, true)?;
        let kinds = Kinds::of(vertices)?;
        let mut packed = vec![Corner::zeroed(); source.len()];
        crate::bulk::each(&mut packed, |first, piece| {
            for (new, old) in piece.iter_mut().zip(&source[first..]) {
                *new = kinds.corner(old);
            }
            Ok(())
        })?;
        backing.write(&packed)?;
        drop(packed);
        let slots = Buffer::new(
            g,
            u64::from(plan.slots()) * BLOCK_BYTES,
            ADDRESSABLE | Usage::TRANSFER_DST,
            false,
        )?;
        let addresses = Buffer::new(
            g,
            (count * size_of::<u64>()) as u64,
            ADDRESSABLE | Usage::STORAGE_BUFFER,
            true,
        )?;
        let bytes = (plan.feedback_words() * size_of::<u32>()) as u64;
        let demand = Buffer::new(
            g,
            bytes,
            ADDRESSABLE | Usage::TRANSFER_SRC | Usage::TRANSFER_DST,
            false,
        )?;
        let readback = Buffer::new(g, bytes, Usage::TRANSFER_DST, true)?;
        for buffer in [&backing, &slots, &addresses, &demand] {
            ensure!(
                buffer.address() != 0 && buffer.address().is_multiple_of(16),
                "unaligned vertex cache address"
            );
        }
        let mut cache = Self {
            plan,
            backing,
            slots,
            addresses,
            demand,
            readback,
            issued: false,
            pointers: vec![0; count],
            copies: Vec::new(),
        };
        // Pay for the initial working set during scene setup. The first
        // presented frame then obeys the same upload bound as every other.
        cache.map_slots()?;
        q.begin()?;
        cache.upload(q);
        q.finish(None)?;
        cache.copies.clear();
        Ok(Some(cache))
    }

    pub(super) fn prefix(&self) -> u32 {
        self.plan.prefix_vertices()
    }

    pub(super) fn pointers(&self) -> UVec4 {
        let a = self.addresses.address();
        let b = self.demand.address();
        UVec4::new(a as u32, (a >> 32) as u32, b as u32, (b >> 32) as u32)
    }

    /// The caller retires the previous fence before changing any mapping.
    /// Cuts can reset the sampling sequence, but never the feedback clock.
    pub(super) fn prepare(&mut self) -> Result<()> {
        if !self.issued {
            return Ok(());
        }
        self.plan.advance(&self.readback.read::<u32>()?)?;
        self.issued = false;
        self.map_slots()
    }

    fn map_slots(&mut self) -> Result<()> {
        if !self.plan.dirty() {
            return Ok(());
        }
        let host = self.backing.address();
        let gpu = self.slots.address();
        for (k, &slot) in self.plan.mapping().iter().enumerate() {
            self.pointers[k] = if slot == HOST {
                host + k as u64 * BLOCK_BYTES
            } else {
                gpu + u64::from(slot) * BLOCK_BYTES
            };
        }
        self.addresses.write(&self.pointers)?;
        self.copies.extend(self.plan.copies().iter().map(|region| {
            vk::BufferCopy::default()
                .src_offset(region.src_offset)
                .dst_offset(region.dst_offset)
                .size(region.size)
        }));
        Ok(())
    }

    pub(super) fn upload(&self, q: &Queue) {
        let d = &self.slots.gpu.dev;
        // Copies are bounded, disjoint and complete before any pointer
        // can be dereferenced in this submission.
        unsafe {
            if !self.copies.is_empty() {
                d.cmd_copy_buffer(q.cmd, self.backing.raw, self.slots.raw, &self.copies);
            }
            d.cmd_fill_buffer(q.cmd, self.demand.raw, 0, self.demand.size, 0);
        }
        q.barrier(
            Stage::TRANSFER,
            Stage::COMPUTE_SHADER,
            Access::TRANSFER_WRITE,
            Access::SHADER_READ | Access::SHADER_WRITE,
        );
    }

    pub(super) fn collect(&self, q: &Queue) {
        q.barrier(
            Stage::TRANSFER | Stage::COMPUTE_SHADER,
            Stage::TRANSFER,
            Access::TRANSFER_WRITE | Access::SHADER_WRITE,
            Access::TRANSFER_READ,
        );
        self.demand.copy_to(q.cmd, &self.readback);
        q.barrier(
            Stage::TRANSFER,
            Stage::HOST,
            Access::TRANSFER_WRITE,
            Access::HOST_READ,
        );
    }

    pub(super) fn submitted(&mut self) {
        self.copies.clear();
        self.issued = true;
    }

    pub(super) fn report(&self) -> serde_json::Value {
        let mut report = self.plan.report();
        report["address_table_bytes"] = self.addresses.size.into();
        report["backing_on_device_heap"] = self.backing.device_local().into();
        report
    }
}
