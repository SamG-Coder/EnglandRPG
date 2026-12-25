//! Outdoor light field. All weather data is generated on the local GPU.
//! A lookup covers the entire hemisphere, including directions behind
//! the camera. A separate ground projection attenuates the solar source.
use super::*;

#[cfg(test)]
mod tests;

const NOISE: u32 = 128;
pub(super) const AIR: [u32; 2] = [256, 96];
const DOME: [u32; 2] = [2048, 640];
const SHADOW: u32 = 512;

pub(super) struct Sky {
    gpu: Arc<Gpu>,
    pub table: Buffer,
    image: vk::Image,
    memory: vk::DeviceMemory,
    view: vk::ImageView,
    sampler: vk::Sampler,
    last: Option<[Vec4; 4]>,
    quarter: u32,
}

fn color() -> vk::ImageSubresourceRange {
    vk::ImageSubresourceRange::default()
        .aspect_mask(vk::ImageAspectFlags::COLOR)
        .level_count(1)
        .layer_count(1)
}

/// Whether sun and moon follow the hour, as in the living village.
fn by_hour(frame: &Frame) -> bool {
    frame.hours[5].x > 0.
}

impl Drop for Sky {
    fn drop(&mut self) {
        let d = &self.gpu.dev;
        unsafe {
            d.destroy_sampler(self.sampler, None);
            d.destroy_image_view(self.view, None);
            d.destroy_image(self.image, None);
            d.free_memory(self.memory, None);
        }
    }
}

impl Sky {
    pub fn new(g: &Arc<Gpu>, outdoor: bool) -> Result<Self> {
        let words = if outdoor {
            // The air comes once more at the end, as the moon lights it.
            2 * AIR[0] * AIR[1] + DOME[0] * DOME[1] + SHADOW * SHADOW + rain::CELLS
        } else {
            1
        };
        let table = Buffer::new(
            g,
            u64::from(words) * 16,
            Usage::STORAGE_BUFFER | Usage::TRANSFER_SRC,
            false,
        )?;
        let mut sky = Self {
            gpu: g.clone(),
            table,
            image: vk::Image::null(),
            memory: vk::DeviceMemory::null(),
            view: vk::ImageView::null(),
            sampler: vk::Sampler::null(),
            last: None,
            quarter: 0,
        };
        let n = if outdoor { NOISE } else { 1 };
        let format = vk::Format::R8G8B8A8_UNORM;
        let d = &g.dev;
        let desc = vk::ImageCreateInfo::default()
            .image_type(vk::ImageType::TYPE_3D)
            .extent(vk::Extent3D {
                width: n,
                height: n,
                depth: n,
            })
            .format(format)
            .tiling(vk::ImageTiling::OPTIMAL)
            .mip_levels(1)
            .array_layers(1)
            .samples(vk::SampleCountFlags::TYPE_1)
            .usage(vk::ImageUsageFlags::STORAGE | vk::ImageUsageFlags::SAMPLED);
        unsafe {
            sky.image = d.create_image(&desc, None)?;
            let req = d.get_image_memory_requirements(sky.image);
            sky.memory = d.allocate_memory(
                &vk::MemoryAllocateInfo::default()
                    .memory_type_index(g.device_memory_index(req.memory_type_bits)?)
                    .allocation_size(req.size),
                None,
            )?;
            d.bind_image_memory(sky.image, sky.memory, 0)?;
            sky.view = d.create_image_view(
                &vk::ImageViewCreateInfo::default()
                    .image(sky.image)
                    .view_type(vk::ImageViewType::TYPE_3D)
                    .format(format)
                    .subresource_range(color()),
                None,
            )?;
            sky.sampler = d.create_sampler(
                &vk::SamplerCreateInfo::default()
                    .mag_filter(vk::Filter::LINEAR)
                    .min_filter(vk::Filter::LINEAR)
                    .address_mode_u(vk::SamplerAddressMode::REPEAT)
                    .address_mode_v(vk::SamplerAddressMode::REPEAT)
                    .address_mode_w(vk::SamplerAddressMode::REPEAT),
                None,
            )?;
        }
        Ok(sky)
    }

    pub fn descriptor(&self) -> vk::DescriptorImageInfo {
        vk::DescriptorImageInfo::default()
            .image_layout(vk::ImageLayout::GENERAL)
            .image_view(self.view)
            .sampler(self.sampler)
    }

    pub fn initialize(&self, q: &mut Queue, p: &Programs, outdoor: bool) -> Result<()> {
        let d = &self.gpu.dev;
        let cmd = q.begin()?;
        let barrier = vk::ImageMemoryBarrier::default()
            .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
            .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
            .old_layout(vk::ImageLayout::UNDEFINED)
            .new_layout(vk::ImageLayout::GENERAL)
            .dst_access_mask(Access::SHADER_WRITE)
            .image(self.image)
            .subresource_range(color());
        unsafe {
            d.cmd_pipeline_barrier(
                cmd,
                Stage::TOP_OF_PIPE,
                Stage::COMPUTE_SHADER,
                vk::DependencyFlags::empty(),
                &[],
                &[],
                &[barrier],
            );
            if outdoor {
                d.cmd_bind_descriptor_sets(
                    cmd,
                    vk::PipelineBindPoint::COMPUTE,
                    p.layout,
                    0,
                    &[p.sets[0]],
                    &[],
                );
                d.cmd_bind_pipeline(cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[14]);
                d.cmd_dispatch(cmd, NOISE / 8, NOISE / 8, NOISE);
                sync(q);
            }
        }
        q.finish(None)?;
        Ok(())
    }

    fn key(frame: &Frame) -> [Vec4; 4] {
        [
            frame.light[0],
            // The same sky goes on where one place ends and the next begins.
            frame.camera[0] + frame.stands,
            Vec4::new(
                frame.climate.x,
                frame.storm.x,
                frame.stands.x,
                frame.stands.y,
            ),
            frame.hours[0],
        ]
    }

    // The low deck starts almost a kilometre up. During a continuous
    // walk it drifts by much less than an angular texel per frame. Trace
    // one of four interleaved sets of directions each update. Refill
    // every direction on a cut, sun change, wind jump or offline capture.
    // A sun that follows the hour creeps by far less than its own width.
    fn can_step(&self, frame: &Frame) -> bool {
        let Some([lamp, eye, time, sun]) = self.last else {
            return false;
        };
        let still = if by_hour(frame) {
            let now = frame.hours[0];
            sun.truncate().distance(now.truncate()) < 0.002 && (sun.w - now.w).abs() <= 0.03 * sun.w
        } else {
            lamp == frame.light[0] && sun == frame.hours[0]
        };
        frame.mode.x != 0
            && frame.mode.y != 0
            && (time.y - frame.storm.x).abs() < 0.005
            && still
            && (0.0..=0.045).contains(&(frame.climate.x - time.x))
            && eye.distance_squared(Self::key(frame)[1]) <= 0.04
    }

    pub fn phase(&self, frame: &Frame) -> f32 {
        if self.can_step(frame) {
            self.quarter as f32
        } else {
            -1.
        }
    }

    /// The shadow of the cloud deck on the ground. It follows from the
    /// weather and the sun alone. Trees can sway beside it on the card.
    pub fn shade(&self, q: &Queue, p: &Programs, frame: &Frame) {
        let [sun, _, weather, _] = Self::key(frame);
        if self
            .last
            .is_none_or(|old| old[0] != sun || old[2] != weather)
        {
            let d = &self.gpu.dev;
            unsafe {
                d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[17]);
                d.cmd_dispatch(q.cmd, SHADOW / 8, SHADOW / 8, 1);
            }
        }
    }

    /// Everything seen overhead. The caller separates the shadow before it
    /// and the first reader after it.
    pub fn update(&mut self, q: &Queue, p: &Programs, frame: &Frame) {
        // A camera turn changes neither the sky behind it nor the light
        // arriving on the opposite hillside. The cloud deck and wind
        // drive the lookup, independent of drops and residual wetness.
        let key = Self::key(frame);
        if self.last == Some(key) && (frame.mode.y != 0 || frame.mode.x == 0) {
            return;
        }
        let d = &self.gpu.dev;
        let draw = |i: usize, shape: [u32; 2]| unsafe {
            d.cmd_bind_pipeline(q.cmd, vk::PipelineBindPoint::COMPUTE, p.pipes[i]);
            d.cmd_dispatch(q.cmd, shape[0] / 8, shape[1] / 8, 1);
        };
        if self
            .last
            .is_none_or(|old| old[0] != key[0] || old[3] != key[3])
        {
            let lamps = if by_hour(frame) { 2 } else { 1 };
            draw(15, [AIR[0], lamps * AIR[1]]);
            sync(q);
        }
        if frame.weather.y >= 0. {
            draw(16, DOME.map(|n| n / 2));
            self.quarter = (self.quarter + 1) & 3;
        } else {
            draw(16, DOME);
            self.quarter = 0;
        }
        self.last = Some(key);
    }
}
fn sync(q: &Queue) {
    q.barrier(
        Stage::COMPUTE_SHADER,
        Stage::COMPUTE_SHADER,
        Access::SHADER_WRITE,
        Access::SHADER_READ | Access::SHADER_WRITE,
    );
}
