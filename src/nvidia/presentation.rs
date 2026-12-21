//! Optional NVIDIA presentation for live Vulkan windows only.
use super::{Capabilities, Generation, Presentation, Reflex};
use anyhow::{Result, ensure};

#[cfg(any(streamline, test))]
mod camera;
#[cfg(streamline)]
mod driver;
#[cfg(streamline)]
mod sync;
#[cfg(streamline)]
pub(crate) use driver::{Guide, Session, listen};

#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(u32)]
pub(crate) enum Marker {
    SimulationStart,
    SimulationEnd,
    RenderStart,
    RenderEnd,
    PresentStart,
    PresentEnd,
}

impl Presentation {
    /// Called only for interactive windows with no saved presentation choice.
    /// Captures, smoke tests and timing runs keep their rendered-only default.
    pub(crate) fn recommended(caps: Capabilities) -> Self {
        let mut p = Self::default();
        if caps.reflex {
            p.reflex = Reflex::On;
            p.generation = match caps.max_multiplier {
                6.. => Generation::X6,
                5 => Generation::X5,
                4 => Generation::X4,
                3 => Generation::X3,
                2 => Generation::X2,
                _ => Generation::Off,
            };
        }
        p
    }

    pub(crate) fn generated(self) -> bool {
        self.generation != Generation::Off
    }

    /// Validate explicit choices against the actual Vulkan adapter. A saved
    /// profile is allowed to outlive its driver, hardware or local libraries.
    pub(crate) fn resolve(self, caps: Capabilities, explicit: bool) -> Result<Self> {
        self.validate()?;
        let mut settings = self;
        if !caps.reflex && settings.reflex != Reflex::Off {
            ensure!(
                !explicit,
                "NVIDIA Reflex unavailable. Check the Streamline runtime and driver"
            );
            eprintln!("Reflex unavailable. Disabling saved Reflex and Frame Generation.");
            settings.reflex = Reflex::Off;
            settings.generation = Generation::Off;
        }
        if settings.generated()
            && (settings.generation as u32 > caps.max_multiplier
                || settings.generation == Generation::Dynamic && !caps.dynamic)
        {
            ensure!(
                !explicit,
                "Requested Frame Generation mode is unavailable on Vulkan (maximum fixed multiplier {}x)",
                caps.max_multiplier.max(1)
            );
            eprintln!("Saved Frame Generation mode unavailable. Using rendered frames only.");
            settings.generation = Generation::Off;
        }
        if settings.generated() && settings.vsync && !caps.sync_generation {
            ensure!(
                !explicit,
                "VSync with Frame Generation is unavailable on Vulkan"
            );
            settings.vsync = false;
        }
        Ok(settings)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn explicit_unsupported_modes_fail_without_breaking_unrelated_choices() {
        let mut opts = crate::nvidia::Overrides::default();
        let caps = Capabilities::default();
        opts.set("--vsync", "on").unwrap();
        assert!(opts.check_window(caps).is_ok());
        opts.set("--frame-generation", "off").unwrap();
        assert!(opts.check_window(caps).is_ok());
        opts.set("--dynamic-fps", "120").unwrap();
        assert!(opts.check_window(caps).is_err());
        let mut requested = crate::nvidia::Overrides::default();
        requested.set("--frame-generation", "6x").unwrap();
        assert!(requested.check_window(caps).is_err());
    }

    #[test]
    fn auto_uses_actual_multipliers_and_respects_manual_off() {
        let mut caps = Capabilities::default();
        assert_eq!(Presentation::recommended(caps), Presentation::default());
        caps.reflex = true;
        assert_eq!(Presentation::recommended(caps).reflex, Reflex::On);
        for limit in 2..=7 {
            caps.max_multiplier = limit;
            let p = Presentation::recommended(caps);
            assert!(!p.vsync);
            assert_eq!(p.generation as u32, limit.min(6));
            let mut manual = crate::nvidia::Overrides::default();
            manual.set("--frame-generation", "off").unwrap();
            let next = manual.presentation(p).unwrap();
            assert_eq!(next.generation, Generation::Off);
            assert_eq!(next.reflex, Reflex::On);
            manual.set("--reflex", "off").unwrap();
            assert_eq!(manual.presentation(p).unwrap(), Presentation::default());
        }
    }

    #[test]
    fn only_supported_fixed_multipliers_can_run() {
        let mut caps = Capabilities {
            reflex: true,
            max_multiplier: 4,
            ..Default::default()
        };
        let mut p = Presentation {
            reflex: Reflex::Boost,
            generation: Generation::X6,
            ..Default::default()
        };
        assert!(p.resolve(caps, true).is_err());
        let saved = p.resolve(caps, false).unwrap();
        assert_eq!(saved.generation, Generation::Off);
        assert_eq!(saved.reflex, Reflex::Boost);
        caps.max_multiplier = 6;
        assert_eq!(p.resolve(caps, true).unwrap(), p);
        p.vsync = true;
        assert!(p.resolve(caps, true).is_err());
        assert!(!p.resolve(caps, false).unwrap().vsync);
        p.vsync = false;
        p.generation = Generation::Dynamic;
        assert!(p.resolve(caps, true).is_err());
        caps.reflex = false;
        assert_eq!(p.resolve(caps, false).unwrap(), Presentation::default());
    }
}
