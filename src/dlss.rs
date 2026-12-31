//! NVIDIA Super Resolution and Ray Reconstruction for displayed frames. The
//! reference integrator and numerical exports retain raw film coordinates.
use crate::gpu::{Gpu, Queue};
use crate::nvidia::{Reconstruction, ScaleMode};
use anyhow::Result;
#[cfg(not(ngx))]
use anyhow::bail;
use ash::vk;
use glam::Vec4;
use std::sync::Arc;

#[cfg(ngx)]
mod driver;
#[cfg(ngx)]
pub use driver::extensions;

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub struct Mode(Option<Reconstruction>);

impl Mode {
    pub const REFERENCE: Self = Self(None);
    pub const QUALITY: Self = Self::dlss(Reconstruction::DEFAULT);

    pub const fn dlss(profile: Reconstruction) -> Self {
        Self(Some(profile))
    }

    pub fn label(self) -> &'static str {
        match self.0 {
            None => "Offline reference",
            Some(r) => match r.quality {
                ScaleMode::Dlaa => "NVIDIA DLAA",
                ScaleMode::Quality => "DLSS 4.5 Quality",
                ScaleMode::Balanced => "DLSS 4.5 Balanced",
                ScaleMode::Performance => "DLSS 4.5 Performance",
                ScaleMode::UltraPerformance => "DLSS 4.5 Ultra Performance",
            },
        }
    }

    pub fn neural(self) -> Option<crate::nvidia::Neural> {
        match self.0 {
            Some(r) if r.neural.enabled => Some(r.neural),
            _ => None,
        }
    }

    pub fn mask(self) -> crate::nvidia::Mask {
        match self.0 {
            Some(r) if r.neural.enabled => r.neural.mask,
            _ => crate::nvidia::Mask::Full,
        }
    }

    // NGX retains both the preset and the resource bindings. Strength and
    // per-material changes are evaluation parameters on the existing pass.
    fn reusable_for(self, next: Self) -> bool {
        let (Some(a), Some(b)) = (self.0, next.0) else {
            return false;
        };
        let binding = |m: Self| m.neural().map(|n| (n.preset, n.uses_mask(), n.stage));
        Reconstruction {
            neural: b.neural,
            ..a
        } == b
            && binding(self) == binding(next)
    }

    pub fn denoises(self) -> bool {
        matches!(self.0, Some(r) if r.denoises())
    }

    pub(crate) fn resolution(self, output: [u32; 2]) -> [u32; 2] {
        match self.0 {
            None => output,
            Some(r) => r.quality.resolution(output),
        }
    }
}

pub struct Evaluation {
    pub set: vk::DescriptorSet,
    pub jitter: Vec4,
    pub reset: bool,
    pub milliseconds: f32,
}

pub struct Dlss {
    pub input: [u32; 2],
    pub mode: Mode,
    #[cfg(ngx)]
    driver: driver::Driver,
}

impl Dlss {
    pub fn create(
        g: &Arc<Gpu>,
        q: &mut Queue,
        layout: vk::DescriptorSetLayout,
        mode: Mode,
        output: [u32; 2],
        map_bias: u32,
    ) -> Result<Option<Self>> {
        let Some(profile) = mode.0 else {
            return Ok(None);
        };
        let input = mode.resolution(output);
        #[cfg(ngx)]
        let initialize =
            driver::Driver::new(g, q, layout, input, output, map_bias, profile).map(|driver| {
                Self {
                    driver,
                    input,
                    mode,
                }
            });
        #[cfg(not(ngx))]
        let initialize: Result<Self> = {
            let _ = (g, q, layout, input, map_bias);
            Err(anyhow::anyhow!(
                "DLSS is required for gameplay. Rebuild with the NVIDIA NGX SDK."
            ))
        };
        let dlss = initialize?;
        println!(
            "{}    {} x {} -> {} x {}    NGX {}",
            mode.label(),
            input[0],
            input[1],
            output[0],
            output[1],
            if profile.denoises() {
                format!("Ray Reconstruction, preset {:?} requested", profile.ray)
            } else {
                format!("Super Resolution, preset {:?} requested", profile.model)
            }
        );
        if profile.neural.enabled {
            let n = profile.neural;
            let (order, extent) = if profile.neural_first() {
                ("before", input)
            } else {
                ("after", output)
            };
            println!(
                "Neural Rendering   {order} reconstruction   {} x {}",
                extent[0], extent[1]
            );
            println!(
                "Neural Rendering   style {}   {}%   mask {:?}   layers {}",
                n.style, n.intensity, n.mask, n.layers.enabled
            );
        }
        Ok(Some(dlss))
    }
    pub fn retune(&mut self, next: Mode) -> Result<bool> {
        if !self.mode.reusable_for(next) {
            return Ok(false);
        }
        if let Some(n) = next.neural() {
            n.validate()?;
        }
        self.mode = next;
        Ok(true)
    }

    pub(crate) fn ray_available(&self) -> bool {
        #[cfg(ngx)]
        return self.driver.ray_available;
        #[cfg(not(ngx))]
        false
    }

    pub fn evaluate(&self, q: &Queue, frame: Evaluation) -> Result<()> {
        #[cfg(ngx)]
        return self.driver.evaluate(q, frame, self.mode.neural());
        #[cfg(not(ngx))]
        {
            let Evaluation {
                set,
                jitter,
                reset,
                milliseconds,
            } = frame;
            let _ = (q, set, jitter, reset, milliseconds);
            bail!("no NGX in this build")
        }
    }
    /// Input HDR, depth, motion and output HDR, in shader binding order.
    pub(crate) fn diagnostic_images(&self) -> Result<[vk::Image; 4]> {
        #[cfg(ngx)]
        return Ok(self.driver.diagnostic_images());
        #[cfg(not(ngx))]
        bail!("no NGX in this build")
    }
    #[cfg(streamline)]
    pub(crate) fn presentation_images(&self) -> [crate::nvidia::presentation::Guide; 4] {
        self.driver.presentation_images()
    }

    pub fn display(&self, q: &Queue, set: vk::DescriptorSet, soft: bool) {
        #[cfg(ngx)]
        self.driver.display(q, set, soft);
        #[cfg(not(ngx))]
        let _ = (q, set, soft);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_reuse_compatible_neural_bindings() {
        let mut a = Reconstruction::DEFAULT;
        a.neural.enabled = true;
        let old = Mode::dlss(a);
        let check = |n| old.reusable_for(Mode::dlss(n));
        a.neural.style = 2;
        a.neural.layers.mix[0].paths = 4;
        assert!(check(a));
        assert!(!old.reusable_for(Mode::QUALITY));
        assert!(!check(Reconstruction {
            quality: ScaleMode::Dlaa,
            ..a
        }));
        a.neural.stage = crate::nvidia::NeuralStage::Before;
        assert!(!check(a));
        a.neural.stage = crate::nvidia::NeuralStage::After;
        a.neural.preset = 1;
        assert!(!check(a));
        a.neural.preset = 0;
        a.neural.layers.enabled = false;
        assert!(!check(a));
    }

    #[test]
    fn quality_is_two_thirds_on_each_axis() {
        assert_eq!(Mode::QUALITY.resolution([1920, 1080]), [1280, 720]);
        assert_eq!(Mode::QUALITY.resolution([2560, 1440]), [1707, 960]);
        assert_eq!(Mode::QUALITY.resolution([1600, 900]), [1067, 600]);
        assert_eq!(ScaleMode::Dlaa.resolution([2560, 1440]), [2560, 1440]);
        assert_eq!(ScaleMode::Balanced.resolution([2560, 1440]), [1485, 835]);
        assert_eq!(ScaleMode::Performance.resolution([2560, 1440]), [1280, 720]);
        assert_eq!(
            ScaleMode::UltraPerformance.resolution([2560, 1440]),
            [853, 480]
        );
    }
}
