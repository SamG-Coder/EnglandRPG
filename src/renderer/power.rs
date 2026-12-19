//! Common emitter power in a linear light transport solver.
//!
//! Multiplying every source by g scales each path by g exactly once, even
//! after multiple reflections. Reconstruct at the authored power and apply
//! the multiplier before tone mapping. A dark frame still traces the current
//! scene, including any shutter, view or light motion. Independent sources
//! and geometry changes must never be inferred from this scalar.

pub(super) struct Scale {
    pub(super) trace: f32,
    gain: f32,
}

impl Scale {
    pub(super) fn new(power: f32, gain: f32, super_resolution: bool) -> Self {
        if super_resolution {
            Self { trace: power, gain }
        } else {
            // Offline captures and linear analysis measure the actual
            // source, including their explicit zero-radiance controls.
            Self {
                trace: power * gain,
                gain: 1.,
            }
        }
    }

    pub(super) fn display(&self, view: u32) -> f32 {
        // History length and motion vectors have no radiometric units.
        if matches!(view, 3 | 4) { 1. } else { self.gain }
    }

    pub(super) fn resolve(&self, pixels: &mut [[f32; 4]]) {
        if self.gain == 1. {
            return;
        }
        let gain = self.gain;
        // The fourth raw channel stores the second moment of luminance.
        for [r, g, b, y2] in pixels {
            *r *= gain;
            *g *= gain;
            *b *= gain;
            *y2 *= gain * gain;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn instantaneous_switch_preserves_transport_but_scales_radiance_and_variance() {
        for gain in [0., 0.03125, 1., 4., 0., 1.] {
            let live = Scale::new(2., gain, true);
            let reference = Scale::new(2., gain, false);
            assert_eq!(live.trace, 2.);
            assert_eq!(reference.trace, gain * 2.);
            for view in 0..=7 {
                let expected = if matches!(view, 3 | 4) { 1. } else { gain };
                assert_eq!(live.display(view), expected);
                assert_eq!(reference.display(view), 1.);
            }
            let mut film = [[3., 2., 1., 4.]];
            reference.resolve(&mut film);
            assert_eq!(film, [[3., 2., 1., 4.]]);
            live.resolve(&mut film);
            assert_eq!(film, [[3. * gain, 2. * gain, gain, 4. * gain * gain]]);
        }
    }
}
