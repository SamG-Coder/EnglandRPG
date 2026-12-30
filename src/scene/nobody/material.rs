//! Nobody's two RGBA8 planes match a folded V01 record. Keep the chart and
//! vertex UVs intact, including the original orientation of the normal map.
use crate::scene::{fold::FOLDED, map_address, resident, surface_table};
use anyhow::{Context, Result, ensure};
use std::{fs::File, io::Read, path::Path};

pub(super) fn append(path: &Path, maps: &mut Vec<u32>) -> Result<f32> {
    let file = File::open(path).with_context(|| format!("opening {}", path.display()))?;
    let bytes = file.metadata()?.len();
    read(file, bytes, maps).with_context(|| format!("reading {}", path.display()))
}

fn read(mut file: impl Read, bytes: u64, maps: &mut Vec<u32>) -> Result<f32> {
    let mut header = [0; 16];
    file.read_exact(&mut header)?;
    ensure!(&header[..8] == b"NBSKIN01", "unknown Nobody skin format");
    let width = u32::from_le_bytes(header[8..12].try_into().unwrap());
    let height = u32::from_le_bytes(header[12..16].try_into().unwrap());
    ensure!(
        (1..=8192).contains(&width) && (1..=8192).contains(&height),
        "invalid Nobody skin dimensions"
    );
    // skin_surface.glsl recognises this layout even on smaller maps.
    ensure!(width == height, "Nobody skin must be a square chart");
    let words = 2 * width as usize * height as usize;
    ensure!(bytes == 16 + words as u64 * 4, "wrong Nobody skin size");
    ensure!(
        super::super::next_map(maps.len()) + 2 + words <= surface_table::MAX_WORDS,
        "Nobody skin exceeds material budget"
    );
    let at = resident::place_with(maps, |maps| {
        maps.try_reserve_exact(2 + words)?;
        maps.extend([width | FOLDED, height]);
        let start = maps.len();
        maps.resize(start + words, 0);
        // sRGB + perceptual roughness followed by tangent normal + film/oil,
        // with the first row at v=0. The renderer builds the mip chain.
        file.read_exact(bytemuck::cast_slice_mut(&mut maps[start..]))?;
        Ok(())
    })?;
    map_address(at)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn chart() -> Vec<u8> {
        let mut data = b"NBSKIN01".to_vec();
        data.extend(2u32.to_le_bytes());
        data.extend(2u32.to_le_bytes());
        data.extend([90, 8, 35, 110, 148, 144, 63, 210]);
        data.extend([90, 8, 35, 110, 148, 144, 63, 210]);
        data.extend([128, 128, 255, 25, 130, 126, 252, 150]);
        data.extend([128, 128, 255, 25, 130, 126, 252, 150]);
        data
    }

    #[test]
    fn keep_texels_and_share_aligned_records() {
        let data = chart();
        let mut maps = vec![0];
        let at = read(&data[..], data.len() as u64, &mut maps).unwrap();
        assert_eq!(at, 0.);
        assert_eq!(&maps[..2], &[2 | FOLDED, 2]);
        assert_eq!(bytemuck::cast_slice::<_, u8>(&maps[2..]), &data[16..]);
        let mut changed = data.clone();
        changed[47] = 210;
        let other = read(&changed[..], changed.len() as u64, &mut maps).unwrap();
        assert_eq!(other, 16.);
        let words = maps.len();
        assert_eq!(read(&data[..], data.len() as u64, &mut maps).unwrap(), at);
        assert_eq!(maps.len(), words);
        assert_eq!(maps.last().unwrap().to_le_bytes()[3], 210);
    }

    #[test]
    fn reject_bad_header_size_and_dimensions_before_allocating() {
        let data = chart();
        let mut maps = vec![0];
        for (offset, value) in [(0, 0u32), (8, 0), (12, 8193), (8, 3)] {
            let mut bad = data.clone();
            bad[offset..offset + 4].copy_from_slice(&value.to_le_bytes());
            assert!(read(&bad[..], bad.len() as u64, &mut maps).is_err());
        }
        for len in [0, 15, 47, 49] {
            assert!(read(&data[..], len, &mut maps).is_err());
        }
        assert_eq!(maps, [0]);
    }
}
