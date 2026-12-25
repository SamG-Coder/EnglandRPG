//! The path tracer as a ray generation shader. The card can then collect
//! paths on the same kind of surface before it shades them. Each path keeps
//! its pixel and its random numbers, so the picture does not depend on the
//! order. Cards without this run the compute form of the same source.
use super::*;
use crate::gpu::RaySupport;

pub(super) struct Launch {
    g: Arc<Gpu>,
    pipe: vk::Pipeline,
    _table: Buffer,
    entry: vk::StridedDeviceAddressRegionKHR,
}

impl Drop for Launch {
    fn drop(&mut self) {
        unsafe { self.g.dev.destroy_pipeline(self.pipe, None) }
    }
}

impl Launch {
    pub fn new(
        g: &Arc<Gpu>,
        rays: &RaySupport,
        layout: vk::PipelineLayout,
        constants: &vk::SpecializationInfo<'_>,
    ) -> Result<Self> {
        let code = include_bytes!(concat!(env!("OUT_DIR"), "/trace_rays.spv"));
        let spv = read_spv(&mut Cursor::new(code.as_slice()))?;
        let table = Buffer::new(
            g,
            2 * rays.base,
            Usage::SHADER_BINDING_TABLE_KHR | Usage::SHADER_DEVICE_ADDRESS,
            true,
        )?;
        let start = table.address();
        let skip = start.next_multiple_of(rays.base) - start;
        let mut out = Self {
            g: g.clone(),
            pipe: vk::Pipeline::null(),
            _table: table,
            entry: vk::StridedDeviceAddressRegionKHR::default()
                .device_address(start + skip)
                .stride(rays.base)
                .size(rays.base),
        };
        let mut bytes = vec![0u8; 2 * rays.base as usize];
        unsafe {
            let d = &g.dev;
            let module =
                d.create_shader_module(&vk::ShaderModuleCreateInfo::default().code(&spv), None)?;
            let stages = [vk::PipelineShaderStageCreateInfo::default()
                .stage(vk::ShaderStageFlags::RAYGEN_KHR)
                .module(module)
                .name(c"main")
                .specialization_info(constants)];
            let groups = [vk::RayTracingShaderGroupCreateInfoKHR::default()
                .ty(vk::RayTracingShaderGroupTypeKHR::GENERAL)
                .general_shader(0)
                .closest_hit_shader(vk::SHADER_UNUSED_KHR)
                .any_hit_shader(vk::SHADER_UNUSED_KHR)
                .intersection_shader(vk::SHADER_UNUSED_KHR)];
            let mut flags = vk::PipelineCreateFlags::empty();
            if g.opacity.is_some() {
                flags |= vk::PipelineCreateFlags::RAY_TRACING_OPACITY_MICROMAP_EXT;
            }
            // Every ray is a query inside this one shader. It calls no other.
            let info = vk::RayTracingPipelineCreateInfoKHR::default()
                .flags(flags)
                .stages(&stages)
                .groups(&groups)
                .max_pipeline_ray_recursion_depth(1)
                .layout(layout);
            let result = rays.loader.create_ray_tracing_pipelines(
                vk::DeferredOperationKHR::null(),
                vk::PipelineCache::null(),
                &[info],
                None,
            );
            d.destroy_shader_module(module, None);
            out.pipe = result.map_err(|(_, e)| e)?[0];
            let handle = rays.loader.get_ray_tracing_shader_group_handles(
                out.pipe,
                0,
                1,
                rays.handle as usize,
            )?;
            bytes[skip as usize..][..handle.len()].copy_from_slice(&handle);
        }
        out._table.write(&bytes)?;
        Ok(out)
    }

    pub fn record(
        &self,
        q: &Queue,
        layout: vk::PipelineLayout,
        set: vk::DescriptorSet,
        [w, h]: [u32; 2],
    ) {
        let point = vk::PipelineBindPoint::RAY_TRACING_KHR;
        let none = vk::StridedDeviceAddressRegionKHR::default();
        let rays = self.g.rays.as_ref().expect("a launch needs ray support");
        unsafe {
            let d = &self.g.dev;
            d.cmd_bind_descriptor_sets(q.cmd, point, layout, 0, &[set], &[]);
            d.cmd_bind_pipeline(q.cmd, point, self.pipe);
            rays.loader
                .cmd_trace_rays(q.cmd, &self.entry, &none, &none, &none, w, h, 1);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{gpu, room_test::settings};
    use std::path::Path;

    /// Leaves and wood sort paths into two groups here. Whatever the order,
    /// the first sample of a pixel sees the same surface, later samples find
    /// the same edges and all of them together gather the same light.
    #[test]
    #[ignore = "requires Vulkan ray queries and validation"]
    fn both_forms_draw_the_same_tree_gpu() -> Result<()> {
        const SIDE: u32 = 192;
        let device = Gpu::new(None, true, "")?;
        if device.rays.is_none() {
            eprintln!("this card does not regroup paths");
            return Ok(());
        }
        let scene = Scene::load(Path::new("fixtures/elder/V01.treegen"))?;
        let draw = |regroup| -> Result<_> {
            let s = Settings {
                regroup,
                depth: 4,
                ..settings()
            };
            let mut r = Renderer::new(&device, &scene, SIDE, SIDE, s)?;
            assert_eq!(r.programs.launch.is_some(), regroup);
            // Later batches compare with what the first one left behind.
            for _ in 0..4 {
                r.render(16, false, None)?;
            }
            let guide: Vec<Vec4> = read_field(&r.g, &mut r.q, &r.film.guide)?;
            let look: Vec<Vec4> = read_field(&r.g, &mut r.q, &r.film.albedo)?;
            let light = (r.capture()?.rgb.iter())
                .map(|p| f64::from(p[0] + p[1] + p[2]))
                .sum::<f64>();
            Ok((guide, look, light))
        };
        let (guide, look, light) = draw(false)?;
        let (sorted_guide, sorted_look, sorted_light) = draw(true)?;
        let edge = |p: &Vec4| p.w == 2.;
        let pixels = guide.len();
        let edges = look.iter().filter(|p| edge(p)).count();
        let moved = (guide.iter().zip(&sorted_guide))
            .filter(|(a, b)| !a.abs_diff_eq(**b, 1e-3))
            .count();
        let changed = (look.iter().zip(&sorted_look))
            .filter(|(a, b)| edge(a) != edge(b) || !a.abs_diff_eq(**b, 1e-3))
            .count();
        let more = sorted_light / light - 1.;
        eprintln!("{edges} edges, {moved} surfaces and {changed} looks of {pixels} differ");
        eprintln!("relative difference in light {more:+.2e}");
        assert!(edges > pixels / 10 && edges < pixels);
        assert!(moved <= pixels / 1000 && changed <= pixels / 1000);
        assert!(more.abs() < 1e-3);
        drop(device);
        assert_eq!(gpu::validation_errors(), 0);
        Ok(())
    }
}
