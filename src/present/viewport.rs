//! One integer destination rectangle for the presentation blit and pointer hits.
use anyhow::{Result, ensure};

#[derive(Clone, Copy, Debug)]
pub(super) struct Viewport {
    pub output: [u32; 2],
    pub origin: [u32; 2],
    pub size: [u32; 2],
}

impl Viewport {
    pub fn fit(surface: [u32; 2], output: [u32; 2]) -> Result<Self> {
        // Vulkan uses signed pixel offsets for both ends of a blit.
        ensure!(
            surface
                .into_iter()
                .chain(output)
                .all(|v| (1..=i32::MAX as u32).contains(&v)),
            "invalid display extents {output:?} to {surface:?}"
        );
        let [w, h] = surface.map(u64::from);
        let [x, y] = output.map(u64::from);
        // Round the shorter dimension to the nearest whole pixel. For an odd
        // border the extra pixel belongs to the right or bottom bar.
        let size = if w * y <= h * x {
            [w, ((w * y + x / 2) / x).max(1)]
        } else {
            [((h * x + y / 2) / y).max(1), h]
        };
        Ok(Self {
            output,
            origin: [((w - size[0]) / 2) as u32, ((h - size[1]) / 2) as u32],
            size: size.map(|v| v as u32),
        })
    }

    pub fn pixel(self, physical: [f64; 2]) -> Option<[u32; 2]> {
        let axis = |i: usize| {
            let start = self.origin[i];
            let end = start + self.size[i];
            if !(f64::from(start)..f64::from(end)).contains(&physical[i]) {
                return None;
            }
            // Map the centre of the physical pixel that the pointer covers,
            // matching vkCmdBlitImage's sample position even on downscales.
            let twice = 2 * u64::from(physical[i] as u32 - start) + 1;
            Some((twice * u64::from(self.output[i]) / (2 * u64::from(self.size[i]))) as u32)
        };
        Some([axis(0)?, axis(1)?])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn native_window_is_one_to_one_and_has_half_open_bounds() {
        let view = Viewport::fit([1600, 900], [1600, 900]).unwrap();
        assert_eq!(view.origin, [0, 0]);
        assert_eq!(view.size, view.output);
        assert_eq!(view.pixel([0., 0.]), Some([0, 0]));
        assert_eq!(view.pixel([1599.9, 899.9]), Some([1599, 899]));
        for xy in [
            [-0.1, 0.],
            [0., 900.],
            [1600., 0.],
            [f64::NAN, 0.],
            [0., f64::INFINITY],
        ] {
            assert_eq!(view.pixel(xy), None);
        }
    }

    #[test]
    fn fullscreen_scaling_uses_the_displayed_pixel_centre() {
        let view = Viewport::fit([3840, 2160], [1280, 720]).unwrap();
        assert_eq!(view.size, [3840, 2160]);
        assert_eq!(view.pixel([2.9, 3.]), Some([0, 1]));
        assert_eq!(view.pixel([3839., 2159.]), Some([1279, 719]));
        let down = Viewport::fit([1280, 720], [3840, 2160]).unwrap();
        assert_eq!(down.pixel([0., 0.]), Some([1, 1]));
        assert_eq!(down.pixel([1279., 719.]), Some([3838, 2158]));
    }

    #[test]
    fn ultrawide_surface_and_film_exclude_their_bars() {
        let wide = Viewport::fit([3440, 1440], [1920, 1080]).unwrap();
        assert_eq!(wide.size, [2560, 1440]);
        assert_eq!(wide.pixel([439.99, 0.]), None);
        assert_eq!(wide.pixel([440., 0.]), Some([0, 0]));
        assert_eq!(wide.pixel([2999., 1439.]), Some([1919, 1079]));
        assert_eq!(wide.pixel([3000., 1439.]), None);
        let film = Viewport::fit([1920, 1080], [3440, 1440]).unwrap();
        assert_eq!(film.size, [1920, 804]);
        assert_eq!(film.pixel([0., 137.99]), None);
        assert_eq!(film.pixel([0., 138.]), Some([0, 0]));
        assert_eq!(film.pixel([1919., 941.]), Some([3439, 1439]));
        assert_eq!(film.pixel([1919., 942.]), None);
    }

    #[test]
    fn odd_margins_and_transient_window_sizes_stay_bounded() {
        let odd = Viewport::fit([1921, 1080], [1600, 900]).unwrap();
        assert_eq!(odd.origin, [0, 0]);
        assert_eq!(odd.size, [1920, 1080]);
        assert_eq!(odd.pixel([1920., 540.]), None);
        let thin = Viewport::fit([1, 800], [3840, 2160]).unwrap();
        assert_eq!(thin.size, [1, 1]);
        assert_eq!(thin.pixel([0., 399.]), Some([1920, 1080]));
        assert!(Viewport::fit([0, 0], [1920, 1080]).is_err());
        assert!(Viewport::fit([1920, 1080], [0, 900]).is_err());
        assert!(Viewport::fit([1920, 1080], [u32::MAX, 900]).is_err());
    }
}
