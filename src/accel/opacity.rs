//! Immutable leaf coverage in barycentric space. The micromap itself, the
//! remap indices and the usage descriptor stay alive across BLAS refits.
//! Rebuild transient pNext chains locally. Never store a reference to one.
use super::{Scratch, Staging, mask};
use crate::{
    gpu::{Buffer, Usage},
    motion::Part,
    scene::Scene,
};
use anyhow::{Context, Result, ensure};
use ash::vk::{self, AccessFlags2 as Access, PipelineStageFlags2 as Stage};

pub(super) struct Map {
    raw: vk::MicromapEXT,
    storage: Buffer,
    indices: Buffer,
    usage: vk::MicromapUsageEXT,
    pub unique: u32,
}

impl Drop for Map {
    fn drop(&mut self) {
        let g = &self.storage.gpu;
        let ext = g.opacity.as_ref().expect("micromap device");
        unsafe {
            (ext.loader.fp().destroy_micromap_ext)(g.dev.handle(), self.raw, std::ptr::null());
        }
    }
}

fn addr(b: &Buffer) -> vk::DeviceOrHostAddressConstKHR {
    vk::DeviceOrHostAddressConstKHR {
        device_address: b.address(),
    }
}

impl Map {
    pub fn build(
        stage: &mut Staging<'_>,
        scene: &Scene,
        part: &Part,
        level: u32,
    ) -> Result<Option<Self>> {
        let Some(mask) = mask::prepare(scene, part, level)? else {
            return Ok(None);
        };
        let g = stage.g;
        let ext = g
            .opacity
            .as_ref()
            .context("requested VK_EXT_opacity_micromap unavailable")?;
        ensure!(
            mask.level <= ext.max_level,
            "unsupported four-state subdivision level"
        );
        let format = vk::OpacityMicromapFormatEXT::TYPE_4_STATE.as_raw() as u32;
        let stride = 1u32 << (2 * mask.level - 2);
        ensure!(
            mask.indices.len() == part.count as usize
                && mask.data.len() == mask.unique as usize * stride as usize
                && mask.indices.iter().all(|&k| k < mask.unique),
            "invalid opacity mask dimensions"
        );
        // VkMicromapTriangleEXT consists of the byte offset and two u16
        // fields. Scene loading already checks for a little-endian host.
        let offsets: Vec<_> = (0..mask.unique)
            .map(|i| [i * stride, mask.level | (format << 16)])
            .collect();
        let input = Usage::MICROMAP_BUILD_INPUT_READ_ONLY_EXT | Usage::SHADER_DEVICE_ADDRESS;
        let data = stage.upload(&mask.data, input)?;
        let tris = stage.upload(&offsets, input)?;
        let indices = stage.upload(
            &mask.indices,
            Usage::SHADER_DEVICE_ADDRESS | Usage::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR,
        )?;
        let usage = vk::MicromapUsageEXT::default()
            .count(mask.unique)
            .subdivision_level(mask.level)
            .format(format);
        let kind = vk::MicromapTypeEXT::OPACITY_MICROMAP;
        let info = vk::MicromapBuildInfoEXT::default()
            .ty(kind)
            .flags(vk::BuildMicromapFlagsEXT::PREFER_FAST_TRACE)
            .mode(vk::BuildMicromapModeEXT::BUILD)
            .usage_counts(std::slice::from_ref(&usage))
            .data(addr(&data))
            .triangle_array(addr(&tris))
            .triangle_array_stride(size_of::<vk::MicromapTriangleEXT>() as u64);
        let mut sizes = vk::MicromapBuildSizesInfoEXT::default();
        let fp = ext.loader.fp();
        unsafe {
            (fp.get_micromap_build_sizes_ext)(
                g.dev.handle(),
                vk::AccelerationStructureBuildTypeKHR::DEVICE,
                &info,
                &mut sizes,
            );
        }
        let scratch = Scratch::new(g, sizes.build_scratch_size)?;
        let storage = Buffer::new(
            g,
            sizes.micromap_size,
            Usage::MICROMAP_STORAGE_EXT | Usage::SHADER_DEVICE_ADDRESS,
            false,
        )?;
        let create = vk::MicromapCreateInfoEXT::default()
            .ty(kind)
            .buffer(storage.raw)
            .size(sizes.micromap_size);
        let mut raw = vk::MicromapEXT::null();
        unsafe {
            (fp.create_micromap_ext)(g.dev.handle(), &create, std::ptr::null(), &mut raw)
                .result()?;
        }
        let info = info
            .dst_micromap(raw)
            .scratch_data(vk::DeviceOrHostAddressKHR {
                device_address: scratch.address,
            });
        let barrier = |src, dst, from, to| {
            let memory = [vk::MemoryBarrier2::default()
                .src_stage_mask(src)
                .src_access_mask(from)
                .dst_stage_mask(dst)
                .dst_access_mask(to)];
            let dep = vk::DependencyInfo::default().memory_barriers(&memory);
            unsafe {
                ext.sync.cmd_pipeline_barrier2(stage.cmd, &dep);
            }
        };
        let build = Stage::ACCELERATION_STRUCTURE_BUILD_KHR;
        let micro = Stage::MICROMAP_BUILD_EXT;
        barrier(
            Stage::TRANSFER,
            micro | build,
            Access::TRANSFER_WRITE,
            Access::SHADER_READ,
        );
        unsafe {
            (fp.cmd_build_micromaps_ext)(stage.cmd, 1, &info);
        }
        barrier(
            micro,
            build,
            Access::MICROMAP_WRITE_EXT,
            Access::MICROMAP_READ_EXT,
        );
        // The stage owns all one-shot device inputs until the upload fence.
        stage.uploads.extend([data, tris, scratch._allocation]);
        // Size queries and builds of the attached geometry count triangles
        // *after* index expansion, counted once per original primitive.
        Ok(Some(Self {
            raw,
            storage,
            indices,
            usage: usage.count(part.count),
            unique: mask.unique,
        }))
    }

    pub fn attach(&self) -> vk::AccelerationStructureTrianglesOpacityMicromapEXT<'_> {
        vk::AccelerationStructureTrianglesOpacityMicromapEXT::default()
            .index_type(vk::IndexType::UINT32)
            .index_buffer(addr(&self.indices))
            .index_stride(4)
            .usage_counts(std::slice::from_ref(&self.usage))
            .micromap(self.raw)
    }

    pub fn bytes(&self) -> u64 {
        self.storage.size + self.indices.size
    }
}
