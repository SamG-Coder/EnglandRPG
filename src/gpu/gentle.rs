//! Room on the card beside a game. The card cleans whatever it gives, and that
//! takes the longer the more it is. While the driver gives room or takes it
//! back, the picture has to wait for its own calls. So a thread beside the game
//! gets a large buffer in pieces, gives it back in pieces, and rests after each
//! of them.
use super::{Gpu, vk};
use anyhow::{Context, Result};
use std::{
    cell::Cell,
    sync::{Mutex, MutexGuard, PoisonError},
    thread,
    time::Duration,
};

/// The most in one go, in bytes, and the rest after it. It is about half a
/// picture, and a little even after a small one.
pub(super) const PIECE: u64 = 64 << 20;
const REST: Duration = Duration::from_millis(12);
const LEAST: Duration = Duration::from_millis(1);

thread_local! {
    static GENTLE: Cell<bool> = const { Cell::new(false) };
}

/// Whatever this does on the card, it leaves time for the pictures.
pub fn gently<T>(work: impl FnOnce() -> T) -> T {
    struct Was(bool);
    impl Drop for Was {
        fn drop(&mut self) {
            GENTLE.set(self.0);
        }
    }
    let _was = Was(GENTLE.replace(true));
    work()
}

pub fn is_on() -> bool {
    GENTLE.get()
}

pub(super) fn rest(bytes: u64) {
    if is_on() {
        thread::sleep(LEAST.max(REST.mul_f64(bytes as f64 / PIECE as f64)));
    }
}

/// A queue of its own that lays the pieces side by side.
pub(super) struct Joiner {
    pub family: u32,
    queue: vk::Queue,
    turn: Mutex<()>,
}

impl Joiner {
    /// Only one that shows no pictures, for others want something from those.
    /// The card has to do without some of the memory of a buffer.
    pub fn family(inst: &ash::Instance, card: vk::PhysicalDevice) -> Option<u32> {
        let does = unsafe { inst.get_physical_device_features(card) };
        if does.sparse_binding == 0
            || does.sparse_residency_buffer == 0
            || does.sparse_residency_aliased == 0
            || std::env::var_os("ENGLANDRPG_ONE_QUEUE").is_some()
        {
            return None;
        }
        let families = unsafe { inst.get_physical_device_queue_family_properties(card) };
        let fits = |flags: vk::QueueFlags| {
            flags.contains(vk::QueueFlags::SPARSE_BINDING | vk::QueueFlags::TRANSFER)
                && !flags.intersects(vk::QueueFlags::GRAPHICS | vk::QueueFlags::COMPUTE)
        };
        (families.iter().position(|it| fits(it.queue_flags))).map(|i| i as u32)
    }

    pub fn new(dev: &ash::Device, family: u32) -> Self {
        Self {
            family,
            queue: unsafe { dev.get_device_queue(family, 0) },
            turn: Mutex::new(()),
        }
    }

    /// Nobody else uses this queue for as long as somebody holds that.
    pub fn turn(&self) -> MutexGuard<'_, ()> {
        self.turn.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Put these stretches of memory under these places. Returns once that is
    /// so. What had been there before goes.
    pub fn join(&self, g: &Gpu, binds: &[(vk::Buffer, vk::SparseMemoryBind)]) -> Result<()> {
        let buffers = binds.iter().map(|(buffer, bind)| {
            vk::SparseBufferMemoryBindInfo::default()
                .buffer(*buffer)
                .binds(std::slice::from_ref(bind))
        });
        let buffers: Vec<_> = buffers.collect();
        let all = [vk::BindSparseInfo::default().buffer_binds(&buffers)];
        let _turn = self.turn();
        unsafe {
            let fence = g.dev.create_fence(&Default::default(), None)?;
            let sent = g.dev.queue_bind_sparse(self.queue, &all, fence);
            let done = sent.and_then(|()| g.dev.wait_for_fences(&[fence], true, u64::MAX));
            g.dev.destroy_fence(fence, None);
            Ok(done?)
        }
    }

    /// Returns once the card has done this.
    pub fn send(&self, g: &Gpu, cmd: vk::CommandBuffer, fence: vk::Fence) -> Result<()> {
        let one = [cmd];
        let info = [vk::SubmitInfo::default().command_buffers(&one)];
        let turn = self.turn();
        unsafe { g.dev.queue_submit(self.queue, &info, fence)? };
        drop(turn);
        unsafe {
            g.dev.wait_for_fences(&[fence], true, u64::MAX)?;
            g.dev.reset_fences(&[fence])?;
        }
        Ok(())
    }

    /// Give a buffer the memory for this many bytes from its beginning. What
    /// `pieces` holds in the end belongs to it, even if something has gone
    /// wrong.
    pub fn fill(
        &self,
        g: &Gpu,
        raw: vk::Buffer,
        info: &vk::MemoryAllocateInfo<'_>,
        pieces: &mut Vec<vk::DeviceMemory>,
    ) -> Result<()> {
        let whole = info.allocation_size;
        let mut lays = |at: u64| -> Result<()> {
            let size = PIECE.min(whole - at);
            let memory = unsafe { g.dev.allocate_memory(&info.allocation_size(size), None)? };
            pieces.push(memory);
            let bind = vk::SparseMemoryBind::default()
                .resource_offset(at)
                .size(size)
                .memory(memory);
            self.join(g, &[(raw, bind)])?;
            rest(size);
            Ok(())
        };
        let done = (0..whole).step_by(PIECE as usize).try_for_each(&mut lays);
        done.context("no room in pieces")
    }
}

impl Gpu {
    /// See `Joiner::join`.
    pub(super) fn joins(&self, binds: &[(vk::Buffer, vk::SparseMemoryBind)]) -> Result<()> {
        let joiner = self.joiner.as_ref().context("no queue for pages")?;
        joiner.join(self, binds)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::gpu::{Buffer, Queue, Usage, validation_errors};

    #[test]
    #[ignore = "requires Vulkan ray queries and validation"]
    fn a_large_buffer_beside_a_game_is_one_all_the_same() -> Result<()> {
        let g = Gpu::new(None, true, "")?;
        assert!(g.joiner.is_some(), "this card has no queue for it");
        let words = (5 * PIECE / 2 / 4) as u32;
        let size = 4 * u64::from(words);
        let usage = Usage::STORAGE_BUFFER
            | Usage::TRANSFER_DST
            | Usage::TRANSFER_SRC
            | Usage::SHADER_DEVICE_ADDRESS;
        let before = g.committed.load(std::sync::atomic::Ordering::Relaxed);
        let large = gently(|| Buffer::new(&g, size, usage, false))?;
        assert_eq!(large.pieces.len(), 3);
        assert_ne!(large.address(), 0);
        // A few words on each side of every seam.
        let seams = [0, PIECE - 8, 2 * PIECE - 8, size - 16];
        let mut q = Queue::new(&g)?;
        let near = Buffer::new(&g, 16 * 4, Usage::TRANSFER_DST, true)?;
        let cmd = q.begin()?;
        unsafe {
            for (i, at) in seams.into_iter().enumerate() {
                g.dev.cmd_fill_buffer(cmd, large.raw, at, 16, 7 + i as u32);
            }
            q.barrier(
                vk::PipelineStageFlags::TRANSFER,
                vk::PipelineStageFlags::TRANSFER,
                vk::AccessFlags::TRANSFER_WRITE,
                vk::AccessFlags::TRANSFER_READ,
            );
            let back = seams.iter().enumerate().map(|(i, at)| {
                vk::BufferCopy::default()
                    .src_offset(*at)
                    .dst_offset(16 * i as u64)
                    .size(16)
            });
            let back: Vec<_> = back.collect();
            g.dev.cmd_copy_buffer(cmd, large.raw, near.raw, &back);
        }
        q.finish(None)?;
        let words = near.read::<u32>()?;
        assert!(
            words
                .iter()
                .enumerate()
                .all(|(i, w)| *w == 7 + i as u32 / 4)
        );
        gently(|| drop(large));
        drop(near);
        assert_eq!(
            g.committed.load(std::sync::atomic::Ordering::Relaxed),
            before
        );
        assert_eq!(validation_errors(), 0);
        Ok(())
    }
}
