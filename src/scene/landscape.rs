//! A non-repeating, world-aligned modifier for the paired soil and turf.
//! RGB scales linear reflectance (96 = unity). Alpha removes turf and its tint.
//! The .land file contains uncompressed RGBA8 in order of increasing X then Y.
use anyhow::{Context, Result, ensure};
use glam::{Vec2, Vec4};
use serde::Deserialize;
use std::{fs::File, io::Read, path::Path};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Region {
    origin: [f32; 2],
    extent: [f32; 2],
    side: u32,
}

pub(crate) struct Landscape {
    pub transform: Vec4,
    pub side: u32,
    pub pixels: Vec<u8>,
}

impl Region {
    fn bounds(&self) -> Result<Vec4> {
        let a = Vec2::from(self.origin);
        let span = Vec2::from(self.extent);
        let end = a + span;
        ensure!(
            self.side.is_power_of_two() && (16..=4096).contains(&self.side),
            "landscape resolution must be a power of two from 16 to 4096"
        );
        ensure!(
            a.is_finite() && end.is_finite() && end.cmpgt(a).all() && span.recip().is_finite(),
            "invalid landscape bounds"
        );
        Ok(Vec4::new(a.x, a.y, 1. / span.x, 1. / span.y))
    }

    pub(super) fn load(self, path: &Path) -> Result<Landscape> {
        let transform = self.bounds()?;
        let path = path.with_extension("land");
        let mut file = File::open(&path).with_context(|| format!("opening {}", path.display()))?;
        let len = 4 * self.side as usize * self.side as usize;
        ensure!(
            file.metadata()?.len() == len as u64,
            "wrong size of {}",
            path.display()
        );
        let mut pixels = vec![0; len];
        (file.read_exact(&mut pixels)).with_context(|| format!("reading {}", path.display()))?;
        Ok(Landscape {
            transform,
            side: self.side,
            pixels,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn landscape_projection_uses_the_exported_rectangle() {
        let mut r = Region {
            origin: [-8., -64.],
            extent: [16., 128.],
            side: 2048,
        };
        assert_eq!(
            r.bounds().unwrap(),
            Vec4::new(-8., -64., 1. / 16., 1. / 128.)
        );
        for side in [0, 4, 511, 8192] {
            r.side = side;
            assert!(r.bounds().is_err());
        }
        r.side = 2048;
        for width in [-1., 0., f32::NAN, f32::INFINITY, f32::MIN_POSITIVE] {
            r.extent[0] = width;
            assert!(r.bounds().is_err());
        }
    }
}
