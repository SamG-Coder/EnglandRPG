//! Playable reconstruction methods share the Quality input resolution.
//! Offline reference integration retains raw film coordinates.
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
    fn resolution(self, output: [u32; 2]) -> [u32; 2] {
        match self {
            Self::Reference => output,
            Self::Quality => output.map(|n| ((2 * u64::from(n) + 1) / 3).max(1) as u32),
        }
    }
}

/// The display reconstruction is independent of the input resolution policy.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Reconstruction {
    #[default]
    Dlss,
    Perspective,
    Adaptive,
    Orthographic,
    Camera,
}

impl Reconstruction {
    pub fn label(self) -> &'static str {
        match self {
            Self::Dlss => Mode::Quality.label(),
            Self::Perspective => "Perspective",
            Self::Adaptive => "Orthographic · adaptive edges",
            Self::Orthographic => "Orthographic · two layers",
            Self::Camera => "Orthographic + camera detail",
        }
    }

    #[cfg(any(ngx, test))]
    fn needs_sr_input(self) -> bool {
        matches!(self, Self::Dlss | Self::Perspective)
    }
}

impl std::str::FromStr for Reconstruction {
    type Err = serde::de::value::Error;

    fn from_str(name: &str) -> Result<Self, Self::Err> {
        use serde::{Deserialize, de::IntoDeserializer};
        Self::deserialize(name.into_deserializer())
    }
}

/// Cover the full grid exactly once in whole 8x8 workgroups. DispatchBase
/// preserves the global pixel coordinates, including the random path seeds.
#[cfg(any(ngx, test))]
fn perspective_tiles([w, h]: [u32; 2], mut record: impl FnMut(u32, u32, u32, u32)) {
    const WIDTH: u32 = 32;
    const HEIGHT: u32 = 16;
    for y in (0..h).step_by(HEIGHT as usize) {
        for x in (0..w).step_by(WIDTH as usize) {
            record(x, y, WIDTH.min(w - x), HEIGHT.min(h - y));
        }
    }
}

pub struct Evaluation {
    pub reconstruction: Reconstruction,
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
            "Initialized NGX Quality (preset M requested)    {} x {} -> {} x {}",
            input[0], input[1], output[0], output[1]
        );
        Ok(Some(dlss))
    }

    /// Prepare before recording a frame, after retiring any prior submission.
    /// On a method change, invalidate frame history before the next evaluation.
    pub fn prepare_reconstruction(
        &mut self,
        q: &mut Queue,
        reconstruction: Reconstruction,
    ) -> Result<()> {
        #[cfg(ngx)]
        return self.driver.prepare_reconstruction(q, reconstruction);
        #[cfg(not(ngx))]
        {
            let _ = (q, reconstruction);
            bail!("no NGX in this build")
        }
    }

    pub fn evaluate(&self, q: &Queue, frame: Evaluation) -> Result<()> {
        #[cfg(ngx)]
        return self.driver.evaluate(q, frame);
        #[cfg(not(ngx))]
        {
            let Evaluation {
                reconstruction,
                set,
                jitter,
                reset,
                milliseconds,
            } = frame;
            let _ = (q, reconstruction, set, jitter, reset, milliseconds);
            bail!("no NGX in this build")
        }
    }
    pub(crate) fn output_image(&self) -> Result<vk::Image> {
        #[cfg(ngx)]
        return Ok(self.driver.output_image());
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
    fn reconstruction_settings_and_input_dispatch() {
        use Reconstruction::*;
        assert_eq!(Reconstruction::default(), Dlss);
        assert_eq!(Dlss.label(), Mode::Quality.label());
        for (method, name, sr_input) in [
            (Dlss, "dlss", true),
            (Perspective, "perspective", true),
            (Adaptive, "adaptive", false),
            (Orthographic, "orthographic", false),
            (Camera, "camera", false),
        ] {
            assert_eq!(serde_json::to_value(method).unwrap(), name);
            assert_eq!(
                serde_json::from_value::<Reconstruction>(name.into()).unwrap(),
                method
            );
            assert_eq!(name.parse::<Reconstruction>().unwrap(), method);
            assert_eq!(method.needs_sr_input(), sr_input);
        }
        assert!("unknown".parse::<Reconstruction>().is_err());
    }

    #[test]
    fn perspective_tiles_keep_every_workgroup_exactly_once() {
        for [width, height] in [
            [1_u32, 1_u32],
            [256, 128],
            [257, 129],
            [1600, 900],
            [3840, 2160],
        ] {
            let [w, h] = [width.div_ceil(8), height.div_ceil(8)];
            let mut visited = vec![false; (w * h) as usize];
            perspective_tiles([w, h], |x, y, dx, dy| {
                assert!((1..=32).contains(&dx) && (1..=16).contains(&dy));
                assert!(x + dx <= w && y + dy <= h);
                for row in y..y + dy {
                    for column in x..x + dx {
                        let i = (row * w + column) as usize;
                        assert!(!visited[i]);
                        visited[i] = true;
                    }
                }
            });
            assert!(visited.into_iter().all(|v| v));
        }
    }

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
