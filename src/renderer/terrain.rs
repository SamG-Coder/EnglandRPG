//! Hardware-filtered V01 ground pair. Both arrays have soil in layer zero
//! and turf in layer one. The base level also exposes the original codes
//! for close-range filtering without a second copy in the material buffer.
use super::{Access, Arc, Buffer, Gpu, Queue, Result, Scene, Stage, Usage, ensure, vk};
use crate::scene::Vertex;
use anyhow::Context;
use vk::{FormatFeatureFlags as Features, ImageLayout as Layout};

const SIDE: u32 = 2048;
const PIXELS: usize = SIDE as usize * SIDE as usize;
const RECORD: usize = 2 + 3 * PIXELS;
// Keep four unused words so the remaining records retain 16-word alignment.
const OMIT_WORDS: u32 = 6 * SIDE * SIDE;
const FORMATS: [vk::Format; 2] = [vk::Format::R8G8B8A8_SRGB, vk::Format::R8G8B8A8_UNORM];

#[derive(Default)]
struct Texture {
    image: vk::Image,
    memory: vk::DeviceMemory,
    view: vk::ImageView,
    bytes: u64,
    side: u32,
    levels: u32,
}

impl Texture {
    fn allocate(&mut self, g: &Gpu, info: vk::ImageCreateInfo<'_>) -> Result<()> {
        let d = &g.dev;
        self.side = info.extent.width;
        self.levels = info.mip_levels;
        unsafe {
            self.image = d.create_image(&info, None)?;
            let req = d.get_image_memory_requirements(self.image);
            self.bytes = req.size;
            let allocation = vk::MemoryAllocateInfo::default()
                .allocation_size(req.size)
                .memory_type_index(g.device_memory_index(req.memory_type_bits)?);
            self.memory = d.allocate_memory(&allocation, None)?;
            d.bind_image_memory(self.image, self.memory, 0)?;
            self.view = d.create_image_view(
                &view_info(self.image, info.format, self.levels, info.array_layers),
                None,
            )?;
        }
        Ok(())
    }
}

pub(super) struct Terrain {
    gpu: Arc<Gpu>,
    maps: [Texture; 2],
    raw_pigment: vk::ImageView,
    sampler: vk::Sampler,
    landscape: Texture,
    pub transform: glam::Vec4,
}

impl Drop for Terrain {
    fn drop(&mut self) {
        let d = &self.gpu.dev;
        unsafe {
            d.destroy_sampler(self.sampler, None);
            d.destroy_image_view(self.raw_pigment, None);
            for map in self.maps.iter().chain([&self.landscape]) {
                d.destroy_image_view(map.view, None);
                d.destroy_image(map.image, None);
                d.free_memory(map.memory, None);
            }
        }
    }
}

fn sampling_limit(graphics: bool, limit: f32, formats: [Features; 2]) -> f32 {
    // Generating the mip chain with vkCmdBlitImage requires a graphics queue.
    let required = Features::SAMPLED_IMAGE
        | Features::SAMPLED_IMAGE_FILTER_LINEAR
        | Features::TRANSFER_SRC
        | Features::TRANSFER_DST
        | Features::BLIT_SRC
        | Features::BLIT_DST;
    if graphics && limit.is_finite() && formats.iter().all(|f| f.contains(required)) {
        limit.clamp(1., 4.)
    } else {
        1.
    }
}

// sRGB images decode RGB only. Copy the linear roughness byte to alpha.
// The normal and its independent fourth channel can be staged verbatim.
fn pack<'a>(record: &'a [u32], side: u32, color: &mut [u32]) -> Result<&'a [u32]> {
    let n = color.len();
    ensure!(
        (1..=SIDE).contains(&side)
            && n == side as usize * side as usize
            && record.len() == 2 + 3 * n
            && record[..2] == [side; 2],
        "invalid ground map record"
    );
    let (albedo, rest) = record[2..].split_at(n);
    let (normal, orm) = rest.split_at(n);
    ensure!(
        albedo.iter().all(|&rgba| rgba >> 24 == 255),
        "ground maps require opaque albedo"
    );
    for ((out, &rgba), &material) in color.iter_mut().zip(albedo).zip(orm) {
        *out = (rgba & 0x00ff_ffff) | ((material & 0xff00) << 16);
    }
    Ok(normal)
}

fn range(layer: u32, count: u32, mip: u32, levels: u32) -> vk::ImageSubresourceRange {
    vk::ImageSubresourceRange::default()
        .aspect_mask(vk::ImageAspectFlags::COLOR)
        .base_array_layer(layer)
        .layer_count(count)
        .base_mip_level(mip)
        .level_count(levels)
}

fn image_info(format: vk::Format, side: u32) -> vk::ImageCreateInfo<'static> {
    let mut usage = vk::ImageUsageFlags::SAMPLED | vk::ImageUsageFlags::TRANSFER_DST;
    if side > 1 {
        usage |= vk::ImageUsageFlags::TRANSFER_SRC;
    }
    let mut info = vk::ImageCreateInfo::default()
        .image_type(vk::ImageType::TYPE_2D)
        .format(format)
        .extent(vk::Extent3D {
            width: side,
            height: side,
            depth: 1,
        })
        .mip_levels(side.ilog2() + 1)
        .array_layers(2)
        .samples(vk::SampleCountFlags::TYPE_1)
        .tiling(vk::ImageTiling::OPTIMAL)
        .usage(usage);
    if format == vk::Format::R8G8B8A8_SRGB {
        info.flags = vk::ImageCreateFlags::MUTABLE_FORMAT;
    }
    info
}

fn view_info(
    image: vk::Image,
    format: vk::Format,
    levels: u32,
    layers: u32,
) -> vk::ImageViewCreateInfo<'static> {
    vk::ImageViewCreateInfo::default()
        .image(image)
        .view_type(vk::ImageViewType::TYPE_2D_ARRAY)
        .format(format)
        .subresource_range(range(0, layers, 0, levels))
}

// The scene has validated every header and triangle. Only a negative-w
// blend at address zero is routed to the two image layers. A separate
// use of either record (including by a plant) needs the full buffer.
fn exclusive_pair(vertices: &[Vertex]) -> bool {
    vertices.iter().all(|v| {
        let offset = v.uv.z;
        offset < 0. || offset >= (2 * RECORD) as f32 || (offset == 0. && v.uv.w < 0.)
    })
}

/// Select a single ground filter before building the scene's map tables.
/// Allocate the images later, after the temporary geometry build buffers
/// have been released.
pub(super) struct Plan {
    limit: f32,
}

impl Plan {
    pub fn new(g: &Gpu, scene: &Scene, enabled: bool) -> Result<Self> {
        let fallback = Self { limit: 1. };
        if !enabled || !scene.paired_ground() {
            return Ok(fallback);
        }
        let limit = sampling_limit(
            g.graphics_queue,
            g.sampler_anisotropy,
            FORMATS.map(|f| g.format_features(f)),
        );
        if limit <= 1. {
            return Ok(fallback);
        }
        for format in FORMATS {
            if !g.supports_image(&image_info(format, SIDE))? {
                return Ok(fallback);
            }
        }
        if !exclusive_pair(&scene.vertices) {
            return Ok(fallback);
        }
        Ok(Self { limit })
    }

    pub fn map_bias(&self) -> u32 {
        if self.limit > 1. { OMIT_WORDS } else { 0 }
    }
}

impl Terrain {
    pub fn new(g: &Arc<Gpu>, q: &mut Queue, scene: &Scene, plan: Plan) -> Result<Self> {
        let active = plan.map_bias() != 0;
        let side = if active { SIDE } else { 1 };
        let levels = side.ilog2() + 1;
        // Own every Vulkan handle as soon as it is created, including if
        // allocation, binding, view creation or a later upload fails.
        let mut terrain = Self {
            gpu: g.clone(),
            maps: Default::default(),
            raw_pigment: vk::ImageView::null(),
            sampler: vk::Sampler::null(),
            landscape: Texture::default(),
            transform: glam::Vec4::ZERO,
        };
        if !active {
            ensure!(
                g.format_features(vk::Format::R8G8B8A8_UNORM)
                    .contains(Features::SAMPLED_IMAGE | Features::TRANSFER_DST),
                "missing support for a neutral ground texture"
            );
        }
        let d = &g.dev;
        for (map, format) in terrain.maps.iter_mut().zip(FORMATS) {
            let format = if active {
                format
            } else {
                vk::Format::R8G8B8A8_UNORM
            };
            let info = image_info(format, side);
            map.allocate(g, info)?;
        }
        if let Some(land) = &scene.landscape {
            let format = vk::Format::R8G8B8A8_UNORM;
            let features = g.format_features(format);
            ensure!(
                features.contains(
                    Features::SAMPLED_IMAGE
                        | Features::TRANSFER_DST
                        | Features::SAMPLED_IMAGE_FILTER_LINEAR
                ),
                "landscape requires linear RGBA8 sampling"
            );
            let mut info = image_info(format, land.side).array_layers(1);
            // Compute-only queues can still sample the original map. They
            // cannot generate its mip levels using vkCmdBlitImage.
            if !g.graphics_queue
                || !features
                    .contains(Features::BLIT_SRC | Features::BLIT_DST | Features::TRANSFER_SRC)
            {
                info = info
                    .mip_levels(1)
                    .usage(vk::ImageUsageFlags::SAMPLED | vk::ImageUsageFlags::TRANSFER_DST);
            }
            ensure!(g.supports_image(&info)?, "unsupported landscape texture");
            terrain.landscape.allocate(g, info)?;
            terrain.transform = land.transform;
            let staging = Buffer::new(g, land.pixels.len() as u64, Usage::TRANSFER_SRC, true)?;
            staging.write(&land.pixels)?;
            terrain.upload(q, &staging, std::array::from_ref(&terrain.landscape), 0, 1)?;
        }
        terrain.raw_pigment = unsafe {
            d.create_image_view(
                &view_info(terrain.maps[0].image, vk::Format::R8G8B8A8_UNORM, 1, 2),
                None,
            )?
        };
        let mut sampler = vk::SamplerCreateInfo::default()
            .address_mode_u(vk::SamplerAddressMode::REPEAT)
            .address_mode_v(vk::SamplerAddressMode::REPEAT)
            .address_mode_w(vk::SamplerAddressMode::REPEAT)
            .max_anisotropy(plan.limit)
            .max_lod((levels.max(terrain.landscape.levels) - 1) as f32);
        if active || scene.landscape.is_some() {
            sampler = sampler
                .min_filter(vk::Filter::LINEAR)
                .mag_filter(vk::Filter::LINEAR)
                .mipmap_mode(vk::SamplerMipmapMode::LINEAR)
                .anisotropy_enable(active);
        }
        terrain.sampler = unsafe { d.create_sampler(&sampler, None)? };

        if active {
            let pair = scene
                .maps
                .get(..2 * RECORD)
                .context("truncated paired ground maps")?;
            // Reuse one layer's staging space after each synchronous upload.
            let staging = Buffer::new(g, 8 * PIXELS as u64, Usage::TRANSFER_SRC, true)?;
            let mut color = vec![0u32; PIXELS];
            for (layer, record) in pair.chunks_exact(RECORD).enumerate() {
                let normal = pack(record, side, &mut color)?;
                staging.write_pair(&color, normal)?;
                terrain.upload(q, &staging, &terrain.maps, layer as u32, 1)?;
            }
        } else {
            // White, fully rough albedo and flat normals in both layers.
            // A single copy submission works on compute-only queues.
            let staging = Buffer::new(g, 16, Usage::TRANSFER_SRC, true)?;
            staging.write_pair(&[u32::MAX; 2], &[0xffff_8080; 2])?;
            terrain.upload(q, &staging, &terrain.maps, 0, 2)?;
        }
        Ok(terrain)
    }

    pub fn descriptors(&self) -> [vk::DescriptorImageInfo; 4] {
        // Keep the descriptor valid even for old scenes without a region.
        let land = if self.landscape.side == 0 {
            self.maps[1].view
        } else {
            self.landscape.view
        };
        [self.maps[0].view, self.maps[1].view, self.raw_pigment, land].map(|view| {
            vk::DescriptorImageInfo::default()
                .sampler(self.sampler)
                .image_view(view)
                .image_layout(Layout::SHADER_READ_ONLY_OPTIMAL)
        })
    }

    #[cfg(test)]
    pub fn active(&self) -> bool {
        self.maps[0].side > 1
    }

    pub fn allocated_bytes(&self) -> u64 {
        self.maps
            .iter()
            .chain([&self.landscape])
            .map(|map| map.bytes)
            .sum()
    }

    fn upload<const N: usize>(
        &self,
        q: &mut Queue,
        staging: &Buffer,
        maps: &[Texture; N],
        layer: u32,
        count: u32,
    ) -> Result<()> {
        let cmd = q.begin()?;
        let d = &self.gpu.dev;
        let side = maps[0].side;
        let levels = maps[0].levels;
        debug_assert_eq!(
            staging.size,
            4 * u64::from(side).pow(2) * u64::from(count) * N as u64
        );
        let dst = Layout::TRANSFER_DST_OPTIMAL;
        let src = Layout::TRANSFER_SRC_OPTIMAL;
        let read = Layout::SHADER_READ_ONLY_OPTIMAL;
        let transition = |mip, len, old, new| {
            let (from, before) = match old {
                Layout::UNDEFINED => (Stage::TOP_OF_PIPE, Access::empty()),
                Layout::TRANSFER_SRC_OPTIMAL => (
                    Stage::TRANSFER,
                    Access::TRANSFER_READ | Access::TRANSFER_WRITE,
                ),
                _ => (Stage::TRANSFER, Access::TRANSFER_WRITE),
            };
            let (to, after) = match new {
                Layout::SHADER_READ_ONLY_OPTIMAL => (Stage::COMPUTE_SHADER, Access::SHADER_READ),
                Layout::TRANSFER_SRC_OPTIMAL => (Stage::TRANSFER, Access::TRANSFER_READ),
                _ => (Stage::TRANSFER, Access::TRANSFER_WRITE),
            };
            let barriers = maps.each_ref().map(|map| {
                vk::ImageMemoryBarrier::default()
                    .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .image(map.image)
                    .old_layout(old)
                    .new_layout(new)
                    .src_access_mask(before)
                    .dst_access_mask(after)
                    .subresource_range(range(layer, count, mip, len))
            });
            unsafe {
                d.cmd_pipeline_barrier(
                    cmd,
                    from,
                    to,
                    vk::DependencyFlags::empty(),
                    &[],
                    &[],
                    &barriers,
                )
            };
        };
        let subresource = |mip| {
            vk::ImageSubresourceLayers::default()
                .aspect_mask(vk::ImageAspectFlags::COLOR)
                .base_array_layer(layer)
                .layer_count(count)
                .mip_level(mip)
        };
        transition(0, levels, Layout::UNDEFINED, dst);
        for (index, map) in maps.iter().enumerate() {
            let copy = vk::BufferImageCopy::default()
                .buffer_offset(index as u64 * (staging.size / N as u64))
                .image_subresource(subresource(0))
                .image_extent(vk::Extent3D {
                    width: side,
                    height: side,
                    depth: 1,
                });
            unsafe { d.cmd_copy_buffer_to_image(cmd, staging.raw, map.image, dst, &[copy]) };
        }

        let offsets = |mip: u32| {
            let n = (side >> mip) as i32;
            [vk::Offset3D::default(), vk::Offset3D { x: n, y: n, z: 1 }]
        };
        for mip in 1..levels {
            transition(mip - 1, 1, dst, src);
            let blit = vk::ImageBlit::default()
                .src_subresource(subresource(mip - 1))
                .src_offsets(offsets(mip - 1))
                .dst_subresource(subresource(mip))
                .dst_offsets(offsets(mip));
            for map in maps {
                unsafe {
                    d.cmd_blit_image(
                        cmd,
                        map.image,
                        src,
                        map.image,
                        dst,
                        &[blit],
                        vk::Filter::LINEAR,
                    )
                };
            }
        }
        if levels > 1 {
            transition(0, levels - 1, src, read);
        }
        transition(levels - 1, 1, dst, read);
        q.finish(None)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bytemuck::Zeroable;

    #[test]
    fn only_exclusive_ground_can_omit_source_records() {
        fn vertex(base: f32, coverage: f32) -> Vertex {
            let mut v = Vertex::zeroed();
            v.uv.z = base;
            v.uv.w = coverage;
            v
        }
        let pair = [vertex(0., -1.), vertex(0., -2.)];
        assert!(exclusive_pair(&pair));
        let next = (2 * RECORD).next_multiple_of(16);
        assert!(exclusive_pair(&[
            pair[0],
            vertex(-1., 0.),
            vertex(-2., 1.5),
            vertex(next as f32, 0.8)
        ]));
        // Neither an independent use of the first record nor any use
        // starting on the second can be redirected to the paired lookup.
        for other in [
            vertex(0., 0.),
            vertex(0., 0.8),
            vertex(0., 2.),
            vertex(RECORD as f32, 0.),
            vertex(RECORD as f32, -1.),
        ] {
            assert!(!exclusive_pair(&[pair[0], other]));
        }
        let bias = Plan { limit: 4. }.map_bias() as usize;
        assert_eq!(next - bias, 16);
        assert_eq!(2 * RECORD - bias, 4);
        assert_eq!(Plan { limit: 1. }.map_bias(), 0);
    }

    #[test]
    fn only_pigment_needs_a_mutable_view_and_fallback_needs_no_blit() {
        let pigment = image_info(FORMATS[0], SIDE);
        assert!(pigment.flags.contains(vk::ImageCreateFlags::MUTABLE_FORMAT));
        assert_eq!((pigment.mip_levels, pigment.array_layers), (12, 2));
        let normal = image_info(FORMATS[1], SIDE);
        assert!(normal.flags.is_empty());
        let fallback = image_info(FORMATS[1], 1);
        assert!(fallback.flags.is_empty());
        assert_eq!((fallback.mip_levels, fallback.array_layers), (1, 2));
        assert!(!fallback.usage.contains(vk::ImageUsageFlags::TRANSFER_SRC));
    }

    #[test]
    fn ground_records_keep_srgb_linear_roughness_and_normal_alpha() {
        let record = [
            2,
            2,
            0xff12_3456,
            0xff99_aabb,
            0xff00_00ff,
            0xffff_0000,
            0x00ff_8080,
            0x01fe_9080,
            0x7fee_7070,
            0xffdd_9090,
            0xaabb_00dd,
            0xaabb_01dd,
            0xaabb_7fdd,
            0xaabb_ffdd,
        ];
        let mut color = [0; 4];
        let normal = pack(&record, 2, &mut color).unwrap();
        assert_eq!(color, [0x0012_3456, 0x0199_aabb, 0x7f00_00ff, 0xffff_0000]);
        assert_eq!(normal, &record[6..10]);
    }

    #[test]
    fn rejects_truncated_misaligned_or_translucent_ground() {
        let mut color = [0; 1];
        assert!(pack(&[1, 1, u32::MAX, 0], 1, &mut color).is_err());
        assert!(pack(&[2, 1, u32::MAX, 0, 0], 1, &mut color).is_err());
        assert!(pack(&[1, 1, 0x7fff_ffff, 0, 0], 1, &mut color).is_err());
        assert!(pack(&[1, 1, u32::MAX, 0, 0], 1, &mut []).is_err());
    }

    #[test]
    fn full_filter_requires_both_formats_graphics_and_anisotropy() {
        let all = Features::from_raw(u32::MAX);
        assert_eq!(sampling_limit(true, 16., [all; 2]), 4.);
        assert_eq!(sampling_limit(true, 2., [all; 2]), 2.);
        assert_eq!(sampling_limit(true, 1., [all; 2]), 1.);
        assert_eq!(sampling_limit(false, 4., [all; 2]), 1.);
        assert_eq!(
            sampling_limit(true, 4., [all & !Features::BLIT_SRC, all]),
            1.
        );
        assert_eq!(
            sampling_limit(
                true,
                4.,
                [all, all & !Features::SAMPLED_IMAGE_FILTER_LINEAR]
            ),
            1.
        );
    }
}
