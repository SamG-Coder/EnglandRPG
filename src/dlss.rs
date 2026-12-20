//! Every playable view uses Super Resolution Quality. The non-interactive
//! reference integrator and numerical exports retain raw film coordinates.
use crate::gpu::{Gpu, Queue};
use anyhow::{Result, bail};
use ash::vk;
use glam::Vec4;
use std::rc::Rc;

#[cfg(ngx)]
mod driver;
#[cfg(ngx)]
pub use driver::extensions;

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub enum Mode {
    #[default]
    Reference,
    Quality,
}
impl Mode {
    pub fn parse(s: &str) -> Result<Self> {
        if s != "quality" {
            bail!(
                "the only supported game mode is --dlss quality (DLSS 4.5 Super Resolution, preset M)"
            );
        }
        Ok(Self::Quality)
    }
    pub fn label(self) -> &'static str {
        match self {
            Self::Reference => "Offline reference",
            Self::Quality => "DLSS 4.5 Quality",
        }
    }
    pub(crate) fn resolution(self, output: [u32; 2]) -> [u32; 2] {
        match self {
            Self::Reference => output,
            Self::Quality => output.map(|n| ((2 * u64::from(n) + 1) / 3).max(1) as u32),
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
        g: &Rc<Gpu>,
        q: &mut Queue,
        layout: vk::DescriptorSetLayout,
        mode: Mode,
        output: [u32; 2],
        map_bias: u32,
    ) -> Result<Option<Self>> {
        if mode == Mode::Reference {
            return Ok(None);
        }
        let input = mode.resolution(output);
        #[cfg(ngx)]
        let initialize =
            driver::Driver::new(g, q, layout, input, output, map_bias).map(|driver| Self {
                driver,
                input,
                mode,
            });
        #[cfg(not(ngx))]
        let initialize: Result<Self> = {
            let _ = (g, q, layout, input, map_bias);
            Err(anyhow::anyhow!(
                "DLSS 4.5 Quality required for gameplay. Rebuild with the NVIDIA NGX SDK."
            ))
        };
        let dlss = initialize?;
        println!(
            "{}    {} x {} -> {} x {}    NGX Super Resolution, preset M requested",
            mode.label(),
            input[0],
            input[1],
            output[0],
            output[1]
        );
        Ok(Some(dlss))
    }
    pub fn evaluate(&self, q: &Queue, frame: Evaluation) -> Result<()> {
        #[cfg(ngx)]
        return self.driver.evaluate(q, frame);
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

    pub fn display(&self, q: &Queue, set: vk::DescriptorSet) {
        #[cfg(ngx)]
        self.driver.display(q, set);
        #[cfg(not(ngx))]
        let _ = (q, set);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn quality_is_two_thirds_on_each_axis() {
        assert_eq!(Mode::Quality.resolution([1920, 1080]), [1280, 720]);
        assert_eq!(Mode::Quality.resolution([2560, 1440]), [1707, 960]);
        assert_eq!(Mode::Quality.resolution([1600, 900]), [1067, 600]);
        for mode in ["off", "auto", "balanced", "performance", "dlaa", "5"] {
            assert!(Mode::parse(mode).is_err());
        }
    }
}
